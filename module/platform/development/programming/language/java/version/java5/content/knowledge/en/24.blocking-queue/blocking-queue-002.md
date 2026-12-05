# Comparing add, offer, put, and Timed offer

`BlockingQueue<E>` is a thread-safe queue commonly used to pass work or messages between producers and consumers. The four primary ways to insert an element have different policies when the queue is full: **`add` throws an exception, `offer` returns a result immediately, `put` waits indefinitely, and `offer(timeout, unit)` waits only within the chosen timeout**.

Choosing the right method helps the application control backpressure, avoid unexpected producer blocking, and handle load spikes explicitly. This lesson focuses on the `BlockingQueue` API contract that still applies in modern Java, including return values, exceptions, interruption, bounded queues, and practical producer-consumer scenarios.

## 1. Four insertion methods with four different policies

`BlockingQueue` extends `Queue` and adds operations that can wait. Quick summary:

| Method | When space is available | When queue is full | Waits for capacity? |
| --- | --- | --- | --- |
| `add(e)` | Adds element, returns `true` | Throws `IllegalStateException` | No |
| `offer(e)` | Adds element, returns `true` | Returns `false` | No |
| `put(e)` | Adds element | Waits until space is available | Yes, unbounded time |
| `offer(e, timeout, unit)` | Adds element | Waits up to timeout; returns `false` on expiration | Yes, but bounded |

All of these operations reject `null`; passing `null` causes `NullPointerException`. `BlockingQueue` uses `null` as the signal for “no element available” in non-blocking retrieval operations like `poll()`, so `null` cannot be used as a message.

The difference lies in how each method **handles the case where immediate insertion is not possible**. If a queue is effectively unbounded, the full case may rarely occur, yet the policy still matters for bounded queues or handoff queues.

## 2. `add(E)`: insert immediately or throw an exception

`add(E)` is inherited from `Queue`. It attempts to insert the element immediately:

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(2);

queue.add("A");
queue.add("B");

queue.add("C"); // IllegalStateException vì queue đã đầy
```

With a bounded queue, if the element cannot be added immediately because capacity is exhausted, `add` throws `IllegalStateException`. If insertion succeeds, it returns `true`.

Suitable when:

- Failing to insert an element violates an expectation of the code.
- The caller wants an explicit failure rather than receiving `false`.
- The queue has sufficient capacity by design and becoming full should be treated as an error to handle.

Do not use `add` as the regular way to submit tasks to a bounded queue if a full queue is a plausible load condition. In that case, `offer` or `put` usually expresses the policy better.

## 3. `offer(E)`: attempt immediate insertion and receive a boolean result

`offer(E)` also attempts to insert an element without waiting for capacity:

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(2);

boolean first = queue.offer("A");  // true
boolean second = queue.offer("B"); // true
boolean third = queue.offer("C"); // false
```

When the queue is full, `offer` returns `false` instead of throwing `IllegalStateException`. The caller can choose the next action:

```java
if (!queue.offer(message)) {
    recordDroppedMessage(message);
}
```

Possible strategies include:

- Dropping the message if business requirements allow it.
- Recording metrics/logs and returning a rejection status to the caller.
- Persisting to another durable store.
- Retrying according to a bounded policy.
- Switching to another backpressure mechanism.

`offer(E)` does not wait for **queue capacity**. That does not mean the call can never wait briefly at the CPU or internal lock level; an implementation may still experience brief contention when multiple threads operate concurrently. The key contract is that the method does not wait until free space opens in the queue.

## 4. `put(E)`: wait indefinitely until space is available

`put(E)` belongs to the `BlockingQueue` contract:

```java
void put(E e) throws InterruptedException;
```

If the queue is full, the producer is blocked until a consumer removes an element and capacity is freed. Once space is available, the element is inserted.

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<String>(1);

queue.put("A");
queue.put("B"); // Chờ nếu "A" vẫn còn trong queue.
```

`put` does not return a boolean because the method returns normally only after the element has been added. If the producer thread is interrupted while waiting, the method throws `InterruptedException`.

Suitable when:

- The producer is not allowed to drop messages.
- The system wants to create backpressure by slowing down the producer.
- The producer can wait and has a clear stop/interrupt mechanism.

The risk is that the producer can wait a very long time or indefinitely if consumers stop running. Therefore, use `put` only when indefinite waiting fits the producer's lifecycle and architecture.

## 5. `offer(E, timeout, unit)`: bounded waiting

The timed overload:

```java
boolean offer(E e, long timeout, TimeUnit unit)
    throws InterruptedException;
```

The method attempts immediate insertion. If the queue is full, it waits for capacity for at most the specified duration:

- Returns `true` if the element was inserted.
- Returns `false` if the timeout expires with still no space.
- Throws `InterruptedException` if the waiting thread is interrupted.

Example:

```java
boolean accepted = queue.offer(
    message,
    500,
    TimeUnit.MILLISECONDS
);

if (!accepted) {
    handleQueueOverload(message);
}
```

This is a useful option when the producer can wait briefly to absorb load fluctuations, but cannot be blocked indefinitely. The timeout is the **wait time for capacity to enqueue the message**, not a deadline for the consumer to process the message.

If timeout is zero or negative, the method does not wait for capacity; in practice it only performs an immediate insertion attempt. Use `offer(E)` when you want to clearly express the intent not to wait.

## 6. Example comparing all four methods on the same queue

The following code shows the results when a bounded queue is already full:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public class QueueInsertPolicy {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<String>(1);
        queue.add("occupied");

        try {
            queue.add("add");
        } catch (IllegalStateException e) {
            System.out.println("add: queue đầy");
        }

        System.out.println("offer: " + queue.offer("offer"));

        boolean accepted = queue.offer(
            "timed-offer", 100, TimeUnit.MILLISECONDS
        );
        System.out.println("timed offer: " + accepted);

        // put sẽ chờ cho đến khi consumer lấy "occupied" ra.
        Thread consumer = new Thread(new Runnable() {
            public void run() {
                try {
                    Thread.sleep(300);
                    System.out.println("consumer lấy: " + queue.take());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        consumer.start();
        queue.put("put");
        System.out.println("put: đã thêm");
        consumer.join();
    }
}
```

Key takeaways from the output:

- `add` fails immediately with an exception when the queue is full.
- `offer` fails immediately with `false`.
- Timed `offer` waits up to 100 ms; if the consumer has not removed an element in that interval, it returns `false`.
- `put` keeps waiting until the consumer removes an element and capacity becomes available.

Log order across threads may vary depending on execution scheduling; what matters is observing the waiting contract and insertion outcome.

## 7. Producer-consumer: choosing operations by load policy

In the producer-consumer pattern, the queue is the work-exchange boundary:

```text
Producer(s)  ---- put/offer ---->  BlockingQueue  ---- take ---->  Consumer(s)
                                      |
                                      +-- capacity giới hạn
                                      +-- đồng bộ giữa các luồng
                                      +-- backpressure khi đầy
```

Example of a producer using `put` to avoid dropping messages:

```java
public final class Producer implements Runnable {
    private final BlockingQueue<String> queue;

    public Producer(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    public void run() {
        try {
            for (int i = 1; i <= 10; i++) {
                queue.put("message-" + i);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Dừng producer; tầng quản lý vòng đời quyết định xử lý phần còn lại.
        }
    }
}
```

Consumer taking messages with `take`:

```java
public final class Consumer implements Runnable {
    private final BlockingQueue<String> queue;

    public Consumer(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String message = queue.take();
                process(message);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Thoát vòng lặp và thực hiện cleanup nếu cần.
        }
    }
}
```

Both examples use anonymous/regular class syntax compatible with Java 5 style. In modern Java, tasks can be written as lambdas, while the `BlockingQueue` contract remains unchanged.

When a producer cannot block for long, `put` can be replaced with timed `offer` and the `false` outcome handled. This policy turns queue capacity into part of the load contract between producers and consumers.

## 8. How does a bounded queue create backpressure?

A bounded queue limits the number of waiting elements. When consumers process slower than producers:

1. The queue gradually fills up.
2. Producers using `put` are blocked, reducing work generation rate to match consumption rate.
3. Producers using `offer` receive `false` and must decide to drop, store, or reject the work.
4. Producers using timed `offer` wait within bounds and then receive a success/failure result.

This is **backpressure** at the queue level. It prevents the queue from growing uncontrollably and clarifies how the system responds when load exceeds consumption capacity.

Policy selection examples:

| Use case | Suitable insertion method | Behavior when full |
| --- | --- | --- |
| Auxiliary logs, droppable metrics | `offer` | Drop sample and increment dropped metric |
| Mandatory work to deliver, producer can wait | `put` | Block producer until space is available |
| API needing fast response with a wait budget | Timed `offer` | Wait briefly, then return overload |
| Full queue indicates programming bug / abnormal condition | `add` | Throw exception to expose violated assumption |

No single policy fits every system. Determine whether messages may be lost, whether producers may block, and whether callers can handle overload signals.

## 9. Choosing queue capacity and implementation

Common implementations have different characteristics:

| Implementation | Capacity | Characteristics |
| --- | --- | --- |
| `ArrayBlockingQueue` | Bounded, fixed capacity | Array-backed; optional fairness in constructor |
| `LinkedBlockingQueue` | Capacity can be specified; default constructor uses very large limit `Integer.MAX_VALUE` | Linked-node backed; set explicit capacity if finite backpressure is desired |
| `SynchronousQueue` | Stores no elements, capacity is 0 | Each insertion requires a consumer receiving directly |
| `PriorityBlockingQueue` | Unbounded by business capacity | Retrieves elements in priority order, not FIFO |

Queue creation examples:

```java
BlockingQueue<Job> bounded =
    new ArrayBlockingQueue<Job>(200);

BlockingQueue<Job> linkedBounded =
    new LinkedBlockingQueue<Job>(200);

BlockingQueue<Job> handoff =
    new SynchronousQueue<Job>();
```

The default `LinkedBlockingQueue` has a very large capacity rather than infinite memory. If the default is used in a system where producers outpace consumers, queued messages can accumulate massively before hitting the limit. Setting a finite capacity bounds memory and triggers backpressure sooner.

## 10. Behavior of the four methods on `SynchronousQueue`

`SynchronousQueue` does not store elements for consumers to pick up later. Every insertion must pair with a consumer receiving the element:

| Method | When no consumer is ready immediately |
| --- | --- |
| `add(e)` | Throws `IllegalStateException` |
| `offer(e)` | Returns `false` |
| `put(e)` | Waits until a consumer receives or the thread is interrupted |
| `offer(e, timeout, unit)` | Waits for a consumer within timeout; returns `false` on expiration |

This queue is useful for direct handoff, where a producer hands off work only when a worker can take it. It is not suitable if buffering is needed to absorb load bursts.

Example:

```java
BlockingQueue<String> handoff = new SynchronousQueue<String>();

boolean acceptedImmediately = handoff.offer("job-1");
// false nếu không có consumer đang sẵn sàng nhận.
```

Do not treat `offer` returning `false` here as a system error; it is the normal outcome when no consumer is ready to receive immediately at the moment of the attempt.

## 11. Queue fairness is not the same as element ordering

Some queues such as `ArrayBlockingQueue` allow choosing a fairness policy in the constructor:

```java
BlockingQueue<String> fairQueue =
    new ArrayBlockingQueue<String>(100, true);
```

Fairness controls the order in which waiting producer/consumer threads gain access to the queue under the implementation's fair policy. It is distinct from the order in which elements are retrieved:

- FIFO describes the order of elements in the queue.
- Fairness describes the order in which waiting threads are granted access.
- `PriorityBlockingQueue` retrieves by comparator/priority and does not guarantee FIFO among elements with equal priority.

Fairness can reduce the risk of starvation for a long-waiting thread, but it often reduces throughput or increases synchronization overhead. Enable it only when fairness among producers/consumers has business significance.

## 12. Interruption while waiting on `put` or timed `offer`

`put` and timed `offer` can throw `InterruptedException`. When a producer is interrupted while waiting for capacity:

- The waiting call terminates with an exception.
- The producer must decide to stop, retry, or hand off the message according to policy.
- If the exception is not propagated, restore the interrupt flag before exiting or returning control.

Example:

```java
try {
    queue.put(message);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

With timed `offer`:

```java
try {
    boolean accepted =
        queue.offer(message, 250, TimeUnit.MILLISECONDS);

    if (!accepted) {
        rejectOrPersist(message);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not catch `InterruptedException` and continue the wait loop without checking a stop policy. Doing so can prevent the producer from terminating during application shutdown.

## 13. Avoid check-then-act using `remainingCapacity()` or `size()`

Do not write:

```java
if (queue.remainingCapacity() > 0) {
    queue.add(message);
}
```

Between checking and adding, another producer can claim the last slot. This is a check-then-act race condition. Similarly, `size()` is only a snapshot at the moment of the call, not a guarantee that capacity will still be available on the next operation.

Call the operation that expresses your policy directly:

```java
if (!queue.offer(message)) {
    handleFullQueue(message);
}
```

Or:

```java
queue.put(message);
```

The queue's insertion methods coordinate with other producers/consumers under a thread-safe contract. There is no need to check capacity manually before adding.

## 14. Memory consistency and message ownership

`BlockingQueue` has a memory consistency effect: **actions in a thread prior to placing an object into a queue happen-before actions subsequent to accessing or removing that object from the queue in another thread**.

Example:

```java
final class Message {
    int value;
}

Message message = new Message();
message.value = 42;
queue.put(message);
```

Consumer retrieving the message:

```java
Message received = queue.take();
System.out.println(received.value); // Quan sát giá trị đã ghi trước khi enqueue.
```

This relationship publishes state established before enqueuing. However, the queue does not make a mutable object thread-safe:

- If the producer keeps modifying `message.value` after enqueuing, the consumer and producer can create a data race.
- If multiple consumers hold references to and modify the same object, separate synchronization is required.
- Prefer immutable messages or an ownership-transfer convention: after enqueuing, the producer does not modify the object anymore.

## 15. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using `add` on a bounded queue without catching full error | `IllegalStateException` escapes the producer thread | Use `offer`, timed `offer`, or handle the exception explicitly |
| Using `offer` while ignoring the boolean result | Messages can be rejected without the application knowing | Check the result and decide to drop/retry/persist |
| Using `put` for a producer that must not block | Request or worker hangs when queue is full | Use timed `offer` or reject early |
| Using timed `offer` and treating `false` as a task-execution error | Confuses capacity-wait timeout with task-run timeout | Handle as message not enqueued |
| Swallowing `InterruptedException` | Producer may fail to stop during shutdown | Propagate or restore interrupt status |
| Using a queue with very large default capacity | Backlog can grow and consume lots of memory | Specify an appropriate capacity |
| Checking `size` before adding | Race condition between check and insert | Call `offer` or `put` directly |
| Using `SynchronousQueue` as a buffer | Offer often fails when no consumer is ready immediately | Choose a bounded buffered queue if burst absorption is needed |
| Mutating message after enqueuing | Can cause a data race | Use immutable messages or transfer ownership |
| Placing mutually dependent producers and consumers in too small a pool | Producers can block on a full queue while consumers have no worker to run | Separate executors, increase consumer capacity, or use timed offer/backpressure |

## 16. Practice exercises

### Exercise 1: Predict the outcome

```java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(1);
queue.put(10);

System.out.println(queue.offer(20));
queue.add(30);
```

**Answer:** `offer(20)` returns `false`. Then `add(30)` throws `IllegalStateException` because the queue still contains element 10 and is full.

### Exercise 2: Choosing a method for the request path

An HTTP request submits work to a bounded queue. The API is allowed to wait at most 100 ms to avoid holding the request thread too long.

**Hint:** Use `offer(message, 100, TimeUnit.MILLISECONDS)`; if it returns `false`, respond with overload or fall back to durable storage. Handle `InterruptedException` properly.

### Exercise 3: No message loss allowed

A background producer must deliver every message to consumers. Waiting when consumers are slow is acceptable.

**Hint:** `put` expresses the policy of waiting until capacity is available. Ensure consumers have a stable lifecycle and the producer can be interrupted when the application stops.

### Exercise 4: Direct handoff

A pool wants to transfer tasks directly to workers without keeping a backlog in the queue.

**Hint:** `SynchronousQueue`. `offer` succeeds only when a consumer is ready immediately; `put` waits until a consumer receives.

### Exercise 5: Spotting check-then-act

```java
if (queue.remainingCapacity() > 0) {
    queue.add(message);
}
```

**Question:** Why does this check not guarantee successful insertion?

**Answer:** Another thread can insert an element after the check step and before the add step. Use `offer` directly and handle `false`, or `put` if waiting is desired.

## 17. Rules to apply in modern Java

1. Use `add(e)` when a full queue should raise an exception; use `offer(e)` when you want an immediate attempt and boolean handling.
2. Use `put(e)` when the producer is allowed to wait indefinitely for capacity; use `offer(e, timeout, unit)` when wait time must be bounded.
3. Remember `put` and timed `offer` can throw `InterruptedException`; do not swallow the interrupt signal.
4. Choose a bounded queue and capacity based on producer/consumer rates, memory, and desired backpressure level.
5. Understand `SynchronousQueue` as a direct handoff without backlog storage; understand `PriorityBlockingQueue` does not guarantee FIFO.
6. Do not check `size` or `remainingCapacity` before inserting; call the appropriate atomic operation directly.
7. Do not use `null` as a message; use a message type or non-null sentinel if the shutdown protocol needs a termination signal.
8. Prefer immutable messages or transfer ownership after enqueuing; a thread-safe queue does not protect subsequent object mutations.
9. Monitor queue depth, enqueue wait time, failed offer counts, and processing throughput to tune capacity/backpressure.

`add`, `offer`, `put`, and timed `offer` differ in more than syntax; they represent four policies when a queue cannot accept another element. Choosing the right policy helps the system control load, propagate overload signals clearly, and coordinate producers and consumers safely.