# SynchronousQueue and Direct Thread-to-Thread Handoff

## 1. What is SynchronousQueue?

`SynchronousQueue<E>` is an implementation of `BlockingQueue<E>` in `java.util.concurrent`, introduced in Java 5. It serves the **direct handoff** model between a sending thread and a receiving thread.

Special point: `SynchronousQueue` **has no storage capacity**, not even a capacity of one element. Each insertion operation must pair with a removal operation from another thread. The sender and receiver meet at a handoff point; the queue does not hold elements for later processing.

Example:

```java
BlockingQueue<String> handoff = new SynchronousQueue<String>();

// Luồng producer
handoff.put("job-42");

// Luồng consumer
String job = handoff.take();
```

`put` completes only when a consumer receives the element. Conversely, `take` must wait for a producer to transfer an element. Both sides synchronize directly with each other.

This differs from `ArrayBlockingQueue` or `LinkedBlockingQueue`, where a producer can place an element into a buffer and then continue its work while a consumer processes it later.

**SynchronousQueue is not a queue with capacity equal to 1.** It does not hold waiting elements; a transfer must have a corresponding receiving side.

## 2. The rendezvous model: both sides must meet

You can picture `SynchronousQueue` as a rendezvous point:

```text
Producer thread                    Consumer thread
---------------                    ---------------
put("job-42")  ---- chờ ghép ----> take()
                  BÀN GIAO
put() hoàn tất  <----------------- nhận "job-42"
Tiếp tục làm việc                  Xử lý job-42
```

Several consequences:

- If the producer calls `put` first, it waits until a consumer calls a matching retrieval operation.
- If the consumer calls `take` first, it waits until a producer transfers an element.
- After a successful match, the element is transferred to the receiver; the queue does not retain a copy to read again.
- There is no concept of “successfully enqueueing into the queue and processing later” like a buffered queue.

This mechanism fits when a system wants to force producers and consumers to coordinate in lockstep, avoiding accumulating a backlog in memory.

## 3. Insertion methods

Because there is no buffer, the insertion methods of `SynchronousQueue` have slightly different semantics compared to queues with capacity:

| Method | Behavior |
| --- | --- |
| `put(e)` | Waits until a consumer receives the element; can be interrupted |
| `offer(e)` | Attempts an immediate handoff; returns `true` if a consumer can receive it, otherwise returns `false` |
| `offer(e, timeout, unit)` | Waits at most the specified duration for a consumer to receive; returns `false` if timed out |
| `add(e)` | Attempts an immediate insertion; if immediate handoff is not possible, throws `IllegalStateException` |

Example using non-waiting `offer`:

```java
SynchronousQueue<String> queue = new SynchronousQueue<String>();

boolean accepted = queue.offer("event-1");
System.out.println(accepted); // false nếu chưa có consumer đang chờ nhận
```

A `false` result does not mean the queue is full in the usual sense. It means **there is no consumer ready to pair with the receive operation at the moment of the attempt**.

With `offer(e, timeout, unit)`, the producer can wait for a bounded duration:

```java
boolean transferred = queue.offer(
        "event-2",
        500,
        TimeUnit.MILLISECONDS
);
```

If there is no consumer within the deadline, the method returns `false`. The producer can record the failed handoff, retry according to policy, or return an error to the caller layer.

## 4. Retrieval methods

Retrieval operations also reflect the rendezvous model:

| Method | Behavior |
| --- | --- |
| `take()` | Waits until a producer transfers an element; can be interrupted |
| `poll()` | Attempts to receive immediately; returns the element if a producer is waiting, otherwise returns `null` |
| `poll(timeout, unit)` | Waits at most the specified duration for a producer to transfer an element; returns `null` on expiration |
| `remove()` | Attempts to retrieve immediately; if no element is being handed off, throws `NoSuchElementException` |

Example of a consumer that does not want to wait indefinitely:

```java
String item = queue.poll(2, TimeUnit.SECONDS);

if (item == null) {
    System.out.println("Không có producer chuyển dữ liệu trong 2 giây");
} else {
    process(item);
}
```

`poll(timeout, unit)` may return `null` when the timeout expires. Since `SynchronousQueue` does not allow null elements, the null value here indicates that no element was handed off within the time limit.

If the consumer must always wait for the next job, use `take()`. If you need to check for data immediately without waiting, use `poll()`.

## 5. SynchronousQueue does not store elements for inspection

Because it does not hold any element after a handoff operation, inspection methods behave differently from ordinary queues:

| Method | SynchronousQueue result |
| --- | --- |
| `size()` | Always returns `0` |
| `isEmpty()` | Always returns `true` |
| `remainingCapacity()` | Always returns `0` |
| `peek()` | Always returns `null` |
| `iterator()` | Empty iterator |
| `contains(x)` | Does not find the element |
| `toArray()` | Empty array |

Example:

```java
SynchronousQueue<Integer> queue = new SynchronousQueue<Integer>();

System.out.println(queue.size());               // 0
System.out.println(queue.isEmpty());            // true
System.out.println(queue.remainingCapacity());  // 0
System.out.println(queue.peek());               // null
System.out.println(queue.iterator().hasNext()); // false
```

Do not use `size()` or `isEmpty()` to check whether producers/consumers are waiting. Those methods describe the number of elements stored in the queue, and `SynchronousQueue` stores no elements.

Nor can an iterator be used to inspect “tasks about to be received”. If you need to monitor the number of waiting producers, handoff count, or wait duration, record metrics yourself at the application layer.

## 6. Null must not be inserted into the queue

Like other standard `BlockingQueue` implementations, `SynchronousQueue` does not accept `null` elements.

```java
SynchronousQueue<String> queue = new SynchronousQueue<String>();

queue.put(null); // Ném NullPointerException
```

This rule allows `null` to be used as the “no element” signal in methods such as `poll()` without ambiguity against a valid data value.

If the business logic needs to represent “no payload”, use a sentinel object with an explicit type or a result data type representing the state. Do not pass null into the queue.

With the poison pill pattern to signal consumers to stop, a separate sentinel must be sent for each consumer to be stopped, or another shutdown protocol must be used. One sentinel handoff is received by only one consumer.

## 7. Fairness: ordering of waiting threads

`SynchronousQueue` has two constructors:

```java
SynchronousQueue<String> nonFair =
        new SynchronousQueue<String>();

SynchronousQueue<String> fair =
        new SynchronousQueue<String>(true);
```

- The default constructor uses a non-fair policy.
- When passing `true`, the queue uses a fair policy, granting access to waiting threads in FIFO order.

Fairness matters when multiple producers or consumers wait together. It affects the order in which waiting threads are matched, helping avoid certain situations where a long-waiting thread is continually bypassed.

However:

- Fairness does not guarantee global task completion order in the application.
- It does not guarantee a maximum wait time.
- It does not replace load limiting or timeout handling.
- A fair policy can reduce throughput under some workloads due to maintaining the waiting order.

Choose the default non-fair mode if throughput is the priority and there is no specific wait-order requirement. Choose fair mode when the service order of waiting threads is an important part of the requirement.

## 8. Producer-consumer example with put and take

The following example illustrates a producer handing off each job directly to a consumer:

```java
// File: SynchronousHandoffDemo.java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.SynchronousQueue;

public class SynchronousHandoffDemo {
    public static void main(String[] args) throws InterruptedException {
        final BlockingQueue<String> queue =
                new SynchronousQueue<String>();

        Thread consumer = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    String job = queue.take();
                    System.out.println("Consumer nhận: " + job);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "consumer");

        consumer.start();

        // Producer có thể phải chờ consumer đi vào take().
        queue.put("job-100");

        consumer.join();
    }
}
```

The producer cannot place `job-100` into a buffer and exit immediately. It must wait until the consumer receives the element. After the handoff, the producer continues and the consumer processes the data.

In real applications, there are usually multiple producers/consumers and a processing loop. In that case, you need to determine:

- The number of consumers and how their lifecycle is managed.
- The stop condition for consumers.
- The policy when a consumer fails or is interrupted.
- How the producer handles the case where no consumer receives within the deadline.
- How to record that a task has been handed off and that a task has completed business processing.

**A successful handoff does not mean business processing succeeded.** The consumer may receive the task and then fail while processing it; if result confirmation is needed, a separate feedback protocol such as a Future, callback, or persisted state is required.

## 9. Timed offer/poll: avoiding indefinite waiting

In some systems, the producer cannot block forever just because there is no consumer. In that case, use timed offer:

```java
boolean accepted = queue.offer(
        event,
        200,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    recordDroppedOrRetry(event);
}
```

The consumer can also use timed poll:

```java
Event event = queue.poll(1, TimeUnit.SECONDS);

if (event == null) {
    checkShutdownOrIdleState();
} else {
    process(event);
}
```

The examples assume `event`, `recordDroppedOrRetry`, `checkShutdownOrIdleState`, and `process` are already defined.

The two timeouts have independent meanings:

- Timed `offer` limits how long the producer waits for a consumer to receive.
- Timed `poll` limits how long the consumer waits for a producer to send.

Timeout expiration does not mean the system has lost connectivity or that the queue is broken. It only indicates that no matching transfer occurred during that time interval.

Both timed methods can throw `InterruptedException`. If the current layer does not propagate the exception upward, restore the interrupt status or propagate the cancellation signal according to the application's contract.

## 10. Interrupts and canceling work waiting for handoff

Blocking operations such as `put`, `take`, `offer(timeout)`, and `poll(timeout)` can be interrupted. This is an important mechanism for stopping a producer or consumer while waiting.

Example of a consumer responding to an interrupt:

```java
Runnable consumerTask = new Runnable() {
    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException ex) {
            // take() đã nhận tín hiệu interrupt và xóa trạng thái cờ.
            Thread.currentThread().interrupt();
        }
    }
};
```

In the example, `process` is a hypothetical business function. When `take()` is interrupted, it throws `InterruptedException`; the task exits the wait loop and restores the interrupt flag before terminating.

Several principles:

- Do not catch `InterruptedException` and then continue an infinite loop as if nothing happened.
- If possible, propagate the exception upward so the thread management layer can decide.
- If caught and not propagated further, usually restore the flag with `Thread.currentThread().interrupt()`.
- A producer interrupted during `put` is not guaranteed to have handed off the element; the caller must handle the state according to the business contract.
- Canceling a Future with `cancel(true)` only sends an interrupt to the worker; the task must cooperate to stop.

## 11. Memory consistency: handoff is also safe publication

`BlockingQueue` defines a memory consistency guarantee: **actions in a thread prior to placing an object into a queue happen-before actions subsequent to the access or removal of that element from the queue in another thread**.

With `SynchronousQueue`, this means a producer can finish preparing data before the handoff operation; the consumer receiving the object through the queue will observe those initialization actions under JMM rules.

```java
final class WorkItem {
    final String id;
    int retryCount;

    WorkItem(String id) {
        this.id = id;
        this.retryCount = 0;
    }
}

WorkItem item = new WorkItem("W-42");
item.retryCount = 1;

queue.put(item);

// Consumer:
WorkItem received = queue.take();
System.out.println(received.id);
System.out.println(received.retryCount);
```

The example illustrates the publication relationship for operations before `put`. In real code, the consumer part runs on another thread and executes only after receiving the item.

This guarantee does not make `WorkItem` immutable. If the producer continues modifying `retryCount` after the handoff while the consumer reads or modifies that field, a separate synchronization protocol or explicit ownership transfer is still required.

## 12. SynchronousQueue and ThreadPoolExecutor: direct handoff

An important use of `SynchronousQueue` is as the work queue for `ThreadPoolExecutor`. When using this queue, the executor does not store waiting tasks; a task must be handed off directly to a ready worker or the executor must create a new worker within configured limits.

The processing model of `ThreadPoolExecutor.execute` can be understood as follows:

1. If the number of workers is less than core size, create a worker to run the task.
2. If core size has been reached, try handing off the task to a waiting worker via `SynchronousQueue.offer`.
3. If no worker receives immediately, try creating a new worker up to maximum size.
4. If maximum has been reached and handoff cannot occur, invoke the rejection handler.

Configuration example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        8,
        30,
        TimeUnit.SECONDS,
        new SynchronousQueue<Runnable>(),
        new ThreadPoolExecutor.AbortPolicy()
);
```

With core 2, maximum 8:

- The first two workers can be created to run tasks.
- When both are busy, the next task is not queued; the executor tries to create a third worker.
- When eight workers are busy and no worker receives directly, the new task is rejected.

This is true direct handoff: **there is no backlog sitting in the queue**. This surfaces load pressure early, but requires choosing an appropriate maximum and rejection policy.

## 13. Why does newCachedThreadPool use SynchronousQueue?

The `Executors.newCachedThreadPool()` factory in the JDK uses a thread pool model with `SynchronousQueue` to hand off tasks directly to an idle worker; if no worker is ready, the pool can create a new worker and reuse idle workers when possible.

Common characteristics of a cached thread pool:

- Core size is 0.
- Maximum pool size is very large by configuration.
- Idle workers are kept for a keep-alive interval and may then terminate.
- `SynchronousQueue` holds no backlog; new tasks are handed off to a waiting worker or lead to creating a worker.

The advantage is suitability for short, independent tasks that arrive irregularly and need fast response when a worker is idle.

The risk is that during traffic spikes or long-blocking tasks, the number of platform threads can grow very large. This can increase memory usage, context switching, and pressure on CPU or downstream services.

Do not use `newCachedThreadPool` for every workload just because it scales automatically. If you need to bound the number of concurrent tasks, configure `ThreadPoolExecutor` with a finite maximum, combined with a rejection policy and admission control.

## 14. When should you choose SynchronousQueue?

| Scenario | Potentially suitable? | Reason |
| --- | --- | --- |
| Want producer to proceed only when a consumer receives directly | Yes | Matches the rendezvous model |
| Do not want backlog accumulating in memory | Yes | Queue does not store waiting tasks |
| Need a buffer to absorb short load spikes | Not suitable | No capacity to hold elements |
| Consumer can be slower than producer and producer needs to wait | Yes, if blocking is acceptable | `put` waits for consumer |
| Producer must not block and needs to know there is no receiver | Yes | Use non-waiting `offer` and handle false |
| Need FIFO queuing for later processing | Not suitable | Choose `ArrayBlockingQueue` or bounded `LinkedBlockingQueue` |
| Want ThreadPoolExecutor to spawn workers instead of accumulating a queue | Yes | Direct handoff makes offer fail if no worker is waiting |
| Need durable delivery across restarts | Not suitable | In-memory queue does not persist durably |

SynchronousQueue is an intentional choice when **no buffer** is wanted. If the system needs to absorb bursts, use a bounded queue with an explicit backpressure policy.

## 15. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking SynchronousQueue has capacity 1 | Misunderstands that producer can send and continue | Remember the queue stores no elements |
| Calling `put` without a consumer and expecting immediate return | Producer blocks until a receiver arrives or it is interrupted | Use timed `offer` if a time bound is needed |
| Using `offer` and treating false as queue full | Fails to distinguish lack of an immediate receiving consumer | Interpret false as no immediate handoff available |
| Using `size()` to check for waiting producers/consumers | size is always 0 and does not reflect waiters | Use separate application-level metrics |
| Using `peek()` to inspect the next element to be received | peek always returns null | Use a separate observation protocol if needed |
| Using SynchronousQueue when a buffer is needed | Producer/consumer must pair directly, cannot absorb bursts | Choose a bounded queue with capacity |
| Ignoring InterruptedException | Thread may not stop when requested | Propagate or restore interrupt |
| Using cached thread pool for unbounded load | Thread count can grow very large | Bound maximum and design rejection/backpressure |
| Assuming put succeeding means business work is complete | Confirms handoff only, not processing completion | Use Future/acknowledgement or business state |
| Using a single poison pill for multiple consumers | Only one consumer receives the sentinel | Send a sentinel per consumer or use another shutdown protocol |
| Choosing fair mode thinking it provides fair deadlines | FIFO waiters do not guarantee maximum service time | Use separate timeouts and load limits |

## 16. Practice exercises

**Exercise 1 — Observing rendezvous.** Create a `SynchronousQueue<String>`. Call `put` on the producer thread before starting the consumer. Observe the producer waiting; then have the consumer call `take` and note the moment the producer resumes.

**Exercise 2 — Comparing put and offer.** Try `offer(item)` with no waiting consumer, then try `offer(item, 1, TimeUnit.SECONDS)` with a consumer started within the timeout. Explain the difference between false and a successful handoff.

**Exercise 3 — Observing inspection methods.** Print `size`, `isEmpty`, `remainingCapacity`, `peek`, and iterate over the iterator. Explain why these methods show the queue as always empty even though producers/consumers may be waiting for each other.

**Exercise 4 — Fairness.** Create `SynchronousQueue<Integer>(true)`, start multiple producers in a controlled order, and have one consumer receive multiple elements. Observe the order in which waiters are served; repeat with non-fair mode and do not assume an absolute OS scheduler order.

**Exercise 5 — Direct handoff in a thread pool.** Create a `ThreadPoolExecutor` with core 1, maximum 3, and a `SynchronousQueue`. Use a latch to keep workers busy, submit multiple tasks, and observe the pool creating new workers or rejecting tasks when reaching maximum.

**Exercise 6 — Timeout and interrupt.** Have a producer call timed `offer` when there is no consumer. Verify the false result on expiration; repeat by interrupting the producer and handling `InterruptedException`.

**Exercise 7 — Choosing a queue.** For three systems: handing off work directly to a worker, absorbing bursts of up to 100 tasks, and persisting work across restarts; choose `SynchronousQueue`, a bounded queue, and a durable broker respectively. Explain the limits of each choice.

## 17. Key takeaways

- `SynchronousQueue` is a `BlockingQueue` with **no storage capacity**, not a queue with one slot.
- `put` and `take` form a rendezvous point: a send operation must pair with a receive operation in another thread.
- `offer`/`poll` try immediately; overloads with a timeout allow bounded waiting. Without an immediate receiver, `offer` returns false.
- `size()` is always 0, `remainingCapacity()` is 0, `peek()` returns null, and the iterator is empty because elements are not retained in the queue.
- Fair mode serves waiting threads in FIFO order; it does not guarantee deadlines or business completion order.
- `SynchronousQueue` provides memory consistency upon object handoff, but does not make mutable objects thread-safe for subsequent modifications.
- In `ThreadPoolExecutor`, direct handoff can cause the pool to create additional workers or reject tasks rather than accumulating a backlog; cached thread pools use this model, though resource limits require attention.
- Choose SynchronousQueue when direct handoff with no buffer is desired; choose a bounded queue when bounded load absorption is needed, or a durable queue when durable persistence is required.
