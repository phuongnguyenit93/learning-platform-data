# ArrayBlockingQueue and Fixed-Capacity Ring Buffers

## 1. Context and Objectives

`BlockingQueue` is a thread-safe queue in `java.util.concurrent`, supporting waiting operations when the queue is empty or full. `ArrayBlockingQueue` is a **fixed-capacity** implementation, storing elements in an array and processing them according to the FIFO (first-in, first-out) principle.

This is an API introduced in Java 5 and still useful in modern Java for the producer-consumer pattern, bounding pending work, throttling load, and building a bounded work queue for `ThreadPoolExecutor`.

The key point of a fixed capacity is that the application knows in advance the maximum number of elements that can reside in the queue. When the queue is full, the producer can wait, retry after a duration, or receive a rejection signal depending on the chosen operation.

After this lesson, you can:

- Create an `ArrayBlockingQueue` with an appropriate capacity and fairness policy.
- Distinguish `add`, `offer`, `put`, and the timeout overloads.
- Distinguish `remove`, `poll`, `take`, and how an empty queue is handled.
- Build a producer-consumer with a bounded buffer.
- Understand backpressure, interruption, and the memory limits of a queue.
- Use `ArrayBlockingQueue` as a work queue for `ThreadPoolExecutor`.

## 2. Characteristics of ArrayBlockingQueue

`ArrayBlockingQueue<E>` has the following main characteristics:

| Characteristic | Meaning |
| --- | --- |
| Bounded capacity | The number of elements cannot exceed the capacity passed when creating the queue. |
| FIFO | Elements are retrieved in the order they were added. |
| Thread-safe | Multiple producers and consumers can share the queue. |
| Blocking support | Producers can wait when the queue is full; consumers can wait when the queue is empty. |
| Does not accept `null` | `null` elements cannot be added. |
| Fixed capacity | Does not automatically grow or shrink capacity during the queue's lifetime. |
| Optional fairness | Can choose the serving order of waiting producer/consumer threads. |

The queue is created with a fixed-size array. When a consumer retrieves an element, that slot can be reused for a new element; the queue does not need to shift all remaining elements like some simple list implementations.

Example creating a queue holding at most three elements:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(3);

queue.add("A");
queue.add("B");
queue.add("C");

System.out.println(queue.size()); // 3
~~~

Capacity must be greater than 0. Passing a capacity of 0 or a negative number causes the constructor to throw `IllegalArgumentException`:

~~~java
// Không hợp lệ:
// BlockingQueue<String> queue = new ArrayBlockingQueue<String>(0);
~~~

You cannot call a resize method to increase capacity after creation. If capacity needs to change over time, choose another implementation or create a new queue and transfer data through an appropriate synchronized process.

## 3. Adding Elements: add, offer, and put

`BlockingQueue` provides several ways to add elements. They differ in behavior when the queue is already full:

| Method | When the queue has space | When the queue is full |
| --- | --- | --- |
| `add(e)` | Adds the element and returns `true`. | Throws `IllegalStateException`. |
| `offer(e)` | Adds the element and returns `true`. | Returns `false` immediately, without waiting. |
| `put(e)` | Adds the element. | Waits until space is available; can be interrupted. |
| `offer(e, timeout, unit)` | Adds the element if space is available. | Waits up to the specified time; returns `false` if still full when time expires. |

### 3.1. Using add When the Queue Must Have Space

~~~java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(2);

queue.add(10);
queue.add(20);

// Ném IllegalStateException vì queue đã đầy.
// queue.add(30);
~~~

`add` is suitable when a full queue is an abnormal condition that the caller wants to receive immediately as an exception.

### 3.2. Using offer to Try Adding Without Waiting

~~~java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(2);

boolean first = queue.offer(10);
boolean second = queue.offer(20);
boolean third = queue.offer(30);

System.out.println(first);  // true
System.out.println(second); // true
System.out.println(third);  // false
~~~

`offer` is useful when the submitting thread must not be blocked, for example a request-handling thread that needs to decide quickly whether to accept more work or return an overload status.

### 3.3. Using put to Create Backpressure

~~~java
BlockingQueue<Integer> queue = new ArrayBlockingQueue<Integer>(2);

queue.put(10);
queue.put(20);

// Luồng gọi sẽ chờ tại đây cho tới khi consumer lấy bớt phần tử.
queue.put(30);
~~~

`put` creates a natural backpressure mechanism: when the consumer cannot keep up, the producer is blocked and the rate of generating work decreases accordingly. This is useful in internal pipelines, but a latency-sensitive thread should not be blocked if the application needs fast responses.

### 3.4. Using offer with a Timeout

~~~java
boolean accepted = queue.offer(
        30,
        500,
        TimeUnit.MILLISECONDS);

if (!accepted) {
    System.out.println("Queue vẫn đầy sau 500 ms");
}
~~~

The timeout overload gives the producer a finite wait window. It avoids both extremes: waiting indefinitely like `put` or rejecting immediately like `offer(e)`.

Waiting methods such as `put` and `offer(e, timeout, unit)` can throw `InterruptedException`. If interruption cannot be handled locally, restore the interrupt flag before exiting or propagate the signal to the call layer:

~~~java
try {
    queue.put(item);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

## 4. Retrieving Elements: remove, poll, and take

Retrieval methods also have different policies when the queue is empty:

| Method | When the queue has elements | When the queue is empty |
| --- | --- | --- |
| `remove()` | Retrieves and removes the head of the queue. | Throws `NoSuchElementException`. |
| `poll()` | Retrieves and removes the head of the queue. | Returns `null` immediately. |
| `take()` | Retrieves and removes the head of the queue. | Waits until an element is available; can be interrupted. |
| `poll(timeout, unit)` | Retrieves an element if available. | Waits up to the duration; returns `null` if time expires. |

Example:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(3);

queue.put("first");
queue.put("second");

System.out.println(queue.take()); // first
System.out.println(queue.poll()); // second
System.out.println(queue.poll()); // null
~~~

`take` is suitable for consumers that need to wait for work. `poll` is suitable when the consumer wants to check immediately and continue with other work if the queue is empty. The timeout overload is useful when the consumer wants to wait for a finite duration and then perform fallback processing.

Do not use `null` as an end-of-stream marker in `BlockingQueue` because the queue does not allow `null`. Use a sentinel of a valid type, or an application-specific shutdown mechanism.

## 5. Inspecting an Element Without Removing It

Two methods inspect the head element of the queue:

| Method | Queue has elements | Queue is empty |
| --- | --- | --- |
| `element()` | Returns the head element without removing it. | Throws `NoSuchElementException`. |
| `peek()` | Returns the head element without removing it. | Returns `null`. |

Example:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(2);

queue.offer("A");
System.out.println(queue.peek()); // A
System.out.println(queue.size()); // 1
System.out.println(queue.poll()); // A
~~~

The result of `peek` is only a point-in-time observation. In a multithreaded environment, another consumer may retrieve the element right after `peek` returns. Therefore, do not use a `peek`-then-`poll` pair as a transaction; if you need to retrieve an element, call `take` or `poll` directly.

## 6. Fixed Capacity and Backpressure

Suppose the queue has a capacity of 100:

- At most 100 elements wait in the queue.
- When the queue has 100 elements, `offer` returns `false`.
- `put` waits until the consumer retrieves some elements.
- `offer` with a timeout waits within the set limit.

This is the load-throttling mechanism between producer and consumer:

~~~text
Producer(s)
    |
    | put(item)
    v
+---------------------------+
| ArrayBlockingQueue        |
| capacity = 3              |
| [A] [B] [C]               |
+---------------------------+
    |
    | take()
    v
Consumer(s)

Queue đầy -> producer chờ
Consumer lấy phần tử -> producer có thể thêm tiếp
~~~

A bounded queue prevents the number of waiting elements from growing without bound. However, capacity limits **the number of elements**, not directly the number of bytes. If each element holds a very large payload, a queue containing only a few elements can still consume significant heap. Consider data size, number of producers, number of consumers, and processing time together.

### 6.1. Choosing Capacity

There is no single optimal capacity for every system. When choosing, consider:

1. **Input rate:** the number of work items producers create per unit of time.
2. **Processing rate:** the number of work items consumers complete in the same unit of time.
3. **Burst:** the amount of work that may arrive in a sudden spike over a short period.
4. **Memory per element:** data the queue holds directly or indirectly.
5. **Acceptable latency:** the longer the queue, the greater the wait time before processing can become.
6. **Overload policy:** wait, reject, retry, or slow down intake.

A larger capacity absorbs bursts better, but can hold more work and increase latency. A small capacity detects overload early, but producers may be blocked or rejected more frequently.

### 6.2. remainingCapacity Is Not a Reservation

`remainingCapacity()` returns the number of elements that can be added without waiting at the time of the call:

~~~java
int available = queue.remainingCapacity();
System.out.println("Còn chỗ: " + available);
~~~

In a multithreaded system, the result is only a snapshot at the moment of observation. Another producer may add an element right afterward; a consumer may also retrieve an element concurrently. Do not write logic like “check that space is available and then assume add will definitely succeed” without handling contention. Call `offer` or `put` directly and handle the result/interrupt.

## 7. Producer-Consumer with ArrayBlockingQueue

The following example has one producer generating ten numbers and one consumer processing sequentially. The queue holds at most three elements, so the producer will have to wait when the consumer has not retrieved them fast enough.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class ProducerConsumerDemo {
    private static final int STOP = -1;

    public static void main(String[] args) {
        final BlockingQueue<Integer> queue =
                new ArrayBlockingQueue<Integer>(3);

        Thread producer = new Thread(new Runnable() {
            public void run() {
                try {
                    for (int i = 1; i <= 10; i++) {
                        queue.put(Integer.valueOf(i));
                        System.out.println("Produced " + i);
                    }
                    queue.put(Integer.valueOf(STOP));
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "producer");

        Thread consumer = new Thread(new Runnable() {
            public void run() {
                try {
                    while (true) {
                        int value = queue.take().intValue();
                        if (value == STOP) {
                            break;
                        }
                        System.out.println("Consumed " + value);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "consumer");

        producer.start();
        consumer.start();

        try {
            producer.join();
            consumer.join();
        } catch (InterruptedException e) {
            producer.interrupt();
            consumer.interrupt();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

`STOP` is a valid `Integer` sentinel, added after the producer has sent all data. The consumer exits when it retrieves the sentinel. In a real-world application with multiple consumers, enough termination signals must be sent for each consumer or another shutdown protocol must be used; a single sentinel only wakes up and terminates one consumer.

The example focuses on the normal execution flow. If the producer can be canceled or fail midway, the application needs a separate error/termination protocol so the consumer does not wait forever in `take()`.

## 8. Fairness: Fair Ordering Among Waiting Threads

Basic constructor:

~~~java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(10);
~~~

By default, fairness is `false`. Fairness can be enabled:

~~~java
BlockingQueue<String> fairQueue =
        new ArrayBlockingQueue<String>(10, true);
~~~

The `fair` parameter controls the serving order of producer/consumer threads waiting for the queue's lock:

- `false`: no guarantee of FIFO order among waiting threads; usually yields higher throughput.
- `true`: waiting threads are served in FIFO order, helping reduce wait-time variance and the risk of a thread being starved.

**Fairness among threads is different from FIFO of elements.** `ArrayBlockingQueue` always preserves FIFO element order. The fairness parameter determines how threads contending for an operation are served, not the order of data in the queue.

Fairness can reduce throughput due to stricter coordination. Enable it only when fairness or wait-time stability is important for the workload; if throughput is prioritized and there are no signs of starvation, the default is usually more appropriate.

## 9. Additional Operations: drainTo and iterator

### 9.1. Retrieving Multiple Elements with drainTo

`drainTo` transfers available elements from the queue to a target collection:

~~~java
BlockingQueue<Integer> queue =
        new ArrayBlockingQueue<Integer>(10);
queue.add(1);
queue.add(2);
queue.add(3);

List<Integer> batch = new ArrayList<Integer>();
int moved = queue.drainTo(batch, 2);

System.out.println(moved); // 2
System.out.println(batch); // [1, 2]
System.out.println(queue); // [3]
~~~

`drainTo(target, maxElements)` is useful when a consumer wants to process in batches to reduce API call or I/O overhead. The target collection must not be the source queue itself. If adding to the target collection throws an exception, the transfer may only be partially completed; do not treat this as a two-collection transaction.

### 9.2. Iterator Is Not a Synchronized Snapshot

The iterator of `ArrayBlockingQueue` is weakly consistent:

- Does not throw `ConcurrentModificationException` solely because the queue is concurrently modified.
- May reflect some changes that occur after the iterator is created.
- Does not represent an immutable snapshot of the entire queue at a single point in time.

Therefore, do not use the iterator to determine the exact remaining element count in the queue or to perform a sequence of operations requiring atomicity. Use dedicated queue operations such as `take`, `poll`, `drainTo` and handle their results.

## 10. Using ArrayBlockingQueue in ThreadPoolExecutor

`ThreadPoolExecutor` can use `ArrayBlockingQueue<Runnable>` as a bounded work queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,  // corePoolSize
        8,  // maximumPoolSize
        60L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.AbortPolicy());
~~~

When submitting a task, the general workflow of `ThreadPoolExecutor` is:

1. If the number of running workers is less than `corePoolSize`, the executor prioritizes creating a worker to run the task.
2. Once core size is reached, the executor tries to put the task into the queue.
3. If the queue is full, the executor tries to create new workers up to `maximumPoolSize`.
4. If maximum size is reached and the queue is still full, the task is rejected according to `RejectedExecutionHandler`.

In the example, the queue holds at most 200 waiting tasks. When the four core workers are busy and the queue is full, the executor can grow the worker count up to eight. If the task still cannot be accepted, `AbortPolicy` throws `RejectedExecutionException`.

Note: `ThreadPoolExecutor.execute()` does not automatically call `BlockingQueue.put()` to block the submitting thread until space is available. A bounded queue in an executor typically leads to policy-based rejection behavior when both the pool and the queue reach their limits. If throttling the submitting thread is required, design admission control or an appropriate rejection policy; do not assume that using `ArrayBlockingQueue` will make `submit` block automatically.

## 11. Thread-Safety and Memory Consistency

`ArrayBlockingQueue` synchronizes queue operations internally. Multiple producers can add and multiple consumers can retrieve without manually wrapping the queue in `synchronized`:

~~~java
BlockingQueue<Job> jobs = new ArrayBlockingQueue<Job>(50);
~~~

In addition to thread-safety, `BlockingQueue` defines memory consistency effects: actions in a thread prior to placing an object into a queue happen-before actions subsequent to another thread accessing or removing that object from the queue.

Example:

~~~java
final class Job {
    String payload;
}

Job job = new Job();
job.payload = "ready";
queue.put(job);

// Trong consumer:
Job received = queue.take();
System.out.println(received.payload); // ready
~~~

The consumer sees the data set before the producer placed `job` into the queue. This guarantee does not make the `Job` object immutable and does not automatically protect modifications made after placing it in the queue. If the producer continues modifying `job.payload` concurrently with the consumer, the application still needs data ownership rules or separate synchronization.

## 12. Common Mistakes

| Wrong Assumption | Reality |
| --- | --- |
| `ArrayBlockingQueue` automatically grows capacity when full. | Capacity is fixed; when the queue is full, `add` throws an error, `offer` returns `false`, and `put` waits. |
| `offer` waits until space is available. | `offer(e)` returns `false` immediately; only the timeout overload performs a bounded wait. |
| `poll` waits until an element is available. | `poll()` returns `null` immediately when empty; use `take()` or `poll(timeout, unit)` to wait. |
| `null` can be added as a sentinel. | `BlockingQueue` does not accept `null`; use a sentinel of a valid type or another shutdown protocol. |
| Fairness changes element order. | Element FIFO order is always preserved; fairness controls the serving order of waiting threads. |
| `remainingCapacity()` reserves space for the producer. | It is only an instantaneous observation; another thread may modify the queue immediately afterward. |
| Because the queue is thread-safe, elements inside the queue are also thread-safe. | The queue protects add/retrieve operations; mutable state inside elements still requires separate design. |
| A bounded queue in ThreadPoolExecutor makes submit wait automatically. | The executor usually rejects per the rejection handler when both workers and the queue reach their limits. |

## 13. Self-Check Exercises

**Question 1.** Create `ArrayBlockingQueue<Integer>(3)` and then add four elements using `add`. What happens?

**Answer:** The first three elements are added; the fourth `add` call throws `IllegalStateException` because the queue is full.

**Question 2.** With a full queue, what does `offer(item)` return?

**Answer:** `false`, without waiting.

**Question 3.** Which method should a consumer use if it needs to wait until an element is available?

**Answer:** `take()`. If it only wants a bounded wait, use `poll(timeout, unit)`.

**Question 4.** Why can `null` not be used as a sentinel in `BlockingQueue`?

**Answer:** The `BlockingQueue` contract prohibits `null` elements; `poll()` uses `null` to indicate an empty queue.

**Question 5.** Does a `true` fairness parameter change the FIFO order of elements?

**Answer:** No. It governs the serving order of waiting threads, while element order remains FIFO.

**Question 6.** `remainingCapacity()` returns 2. Can you guarantee that the next two `offer` calls will both succeed?

**Answer:** No if other threads operate concurrently; the result only reflects the moment of the query.

**Question 7.** A `ThreadPoolExecutor` has a full `ArrayBlockingQueue` and has reached maximum pool size. What happens to a new task?

**Answer:** The task is rejected according to `RejectedExecutionHandler`, for example `AbortPolicy` throws `RejectedExecutionException`.

## Takeaway

`ArrayBlockingQueue` is a thread-safe FIFO queue with fixed capacity that does not accept `null`. Use `add` to receive an exception when full, `offer` to try without waiting, `put` to create backpressure, and the timeout overload for bounded waiting. Consumers can choose `remove`, `poll`, `take`, or `poll(timeout, unit)` based on the empty-queue policy. Fairness controls the serving order of waiting threads without changing the FIFO order of elements. When integrated with `ThreadPoolExecutor`, a bounded queue helps limit backlog, though the pool will invoke the rejection handler when it cannot accept more tasks.

### References

- [Java SE API — `ArrayBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): constructors, capacity, fairness, FIFO, iterator, and queue operations.
- [Java SE API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): contract for blocking add/retrieve, timeouts, and memory consistency effects.
- [Java SE API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): work queue usage and task rejection policies.
- [Java SE API — `TimeUnit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units for timed waiting operations.
