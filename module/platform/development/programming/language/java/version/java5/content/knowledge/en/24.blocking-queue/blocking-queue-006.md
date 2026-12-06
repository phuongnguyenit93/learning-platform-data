# LinkedBlockingQueue and Capacity Bounding Choices

`BlockingQueue` is a thread-safe queue contract that supports waiting operations when the queue is full or empty. `LinkedBlockingQueue` is a FIFO implementation commonly used in the producer-consumer model and in `ThreadPoolExecutor`. When creating a queue, an important decision is whether to use the very large default capacity or to set an explicit bound.

An unbounded queue helps producers rarely get blocked, but if the long-term rate of work creation exceeds the processing rate, the number of waiting elements will grow and consume memory. A bounded queue creates a control point for the amount of pending work; producers can be blocked, receive a rejection result, or apply backpressure.

`LinkedBlockingQueue` was introduced in Java 5 and is still used in modern Java. This lesson focuses on constructors, blocking/non-blocking operations, choosing capacity, producer-consumer coordination, and the impact of the queue on `ThreadPoolExecutor`.

## 1. What Problem Does BlockingQueue Solve?

In the producer-consumer model, producers create work and consumers process work. If you manually manage a shared `LinkedList` or `ArrayList`, the application must manually synchronize adding/removing elements, handling the empty state, bounding capacity, and waking up waiting threads.

`BlockingQueue` provides built-in coordination operations:

- Producers can wait when the queue is full using `put()`.
- Consumers can wait when the queue is empty using `take()`.
- Producers/consumers can use non-blocking operations such as `offer()` and `poll()`.
- Queue operations are designed for safe concurrent use by multiple threads.

```text
Producer threads                     Consumer threads
----------------                     ----------------
create work
    |
    v
put(item) -----> BlockingQueue -----> take()
                   (FIFO)                |
                                          v
                                     process(item)

Queue đầy: producer put() chờ
Queue rỗng: consumer take() chờ
```

The queue decouples data creation from data processing. Producers do not need to know which consumer will take an element; consumers do not need to know which producer created the element.

## 2. LinkedBlockingQueue and Constructors

`LinkedBlockingQueue<E>` is a FIFO queue based on a linked structure. It implements `BlockingQueue<E>` and allows multiple threads to add/remove elements concurrently according to the collection's thread-safe contract.

Two common constructors:

```java
import java.util.concurrent.LinkedBlockingQueue;

// Capacity mặc định là Integer.MAX_VALUE.
LinkedBlockingQueue<String> unbounded =
        new LinkedBlockingQueue<String>();

// Capacity hữu hạn: tối đa 500 phần tử đang chờ.
LinkedBlockingQueue<String> bounded =
        new LinkedBlockingQueue<String>(500);
```

The no-argument constructor creates a queue with capacity equal to `Integer.MAX_VALUE`. This is commonly called an unbounded queue, but **it does not mean memory is infinite**. Each element still requires an object and a linked node; when the heap no longer has enough memory, the application can still encounter `OutOfMemoryError`.

The constructor that takes a capacity creates a bounded queue. The capacity must be greater than 0; passing 0 or a negative number will be rejected with `IllegalArgumentException`.

### 2.1. Unbounded Has No Capacity-Based Backpressure

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>();

queue.put("job-1");
queue.put("job-2");
queue.put("job-3");
```

Because the default capacity is very large, producers almost never have to wait due to a full queue in normal scenarios. If consumers process slower than producers over a long period, the number of waiting jobs can grow and occupy the heap.

An unbounded queue is suitable when the amount of pending work is naturally bounded by the source, input load is controlled at another layer, there is sufficient memory, and queue depth is monitored. You should not choose the default queue merely because producers do not want to be blocked. If the input is unbounded, the backlog can grow until latency becomes high or the process runs out of memory.

### 2.2. Bounded Queue Creates an Explicit Limit

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>(1000);
```

The queue holds at most 1,000 elements that have not yet been taken. When capacity is reached:

- `put(item)` waits until space is available or the thread is interrupted.
- `offer(item)` returns `false` immediately if there is no space left.
- `offer(item, timeout, unit)` waits up to the specified time and then returns `false` if still full.

A bounded queue does not decide business behavior on overload by itself. The application needs to choose to block producers, reject, retry, persist durably, or throttle the source.

## 3. Operation Groups of BlockingQueue

`BlockingQueue` has four operation groups corresponding to how the full/empty state is handled:

| Group | Insert | Remove | When unable to perform |
| --- | --- | --- | --- |
| Throws exception | `add(e)` | `remove()` | Throws `IllegalStateException` when queue is full; `NoSuchElementException` when empty |
| Special value | `offer(e)` | `poll()` | Returns `false` or `null` |
| Blocks indefinitely | `put(e)` | `take()` | Waits until possible; can be interrupted |
| Times out | `offer(e, time, unit)` | `poll(time, unit)` | Waits until timeout then returns `false` or `null` |

### 3.1. put and take: Waiting Until Possible

```java
final BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>(2);

queue.put("A");
queue.put("B");

Thread producer = new Thread(new Runnable() {
    public void run() {
        try {
            // Queue đang đầy; producer phải chờ consumer lấy phần tử.
            queue.put("C");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});
producer.start();

// Consumer lấy phần tử, giải phóng một vị trí cho producer.
String first = queue.take();
producer.join();
```

In real-world applications, you should not call `put()` on a request-handling thread if waiting can hold the request thread for too long; consider a timeout or rejection to keep latency bounded.

`put()` and `take()` throw `InterruptedException`. This is a thread coordination signal, not a full/empty queue error. If the current layer cannot propagate the exception up, restore the interrupt status and exit or transition to an appropriate stopped state.

### 3.2. offer and poll: Non-Blocking

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>(2);

boolean acceptedA = queue.offer("A");
boolean acceptedB = queue.offer("B");
boolean acceptedC = queue.offer("C"); // false nếu queue đã đầy.

String first = queue.poll(); // null nếu queue đang rỗng.
```

`offer()` and `poll()` are suitable when the caller needs an immediate decision:

- If `offer()` returns `false`, you can reject the request, return an overload error, or route the work to another storage location.
- If `poll()` returns `null`, there are currently no elements; the consumer can retry on its own schedule or end the processing loop.

Do not use a busy loop continuously calling `poll()` to wait for elements; that approach wastes CPU when the queue is empty. If you need to wait for data, use `take()` or `poll(timeout, unit)`.

### 3.3. offer/poll with Timeout

```java
boolean accepted = queue.offer(
        "job-42", 2, TimeUnit.SECONDS);

String item = queue.poll(
        5, TimeUnit.SECONDS);
```

The producer waits up to 2 seconds to insert; the consumer waits up to 5 seconds to take. Timeout helps bound waiting time and gives the calling layer a chance to respond.

Both methods can throw `InterruptedException`. If the thread is interrupted while waiting, you need to stop waiting and follow the application's interruption policy.

## 4. Complete Producer-Consumer Example

The example below uses a bounded queue, one producer, and one consumer. The producer uses `put()` to wait when the queue is full; the consumer uses `take()` to wait when the queue is empty.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class ProducerConsumerExample {
    private static final String STOP = "__STOP__";

    public static void main(String[] args) throws InterruptedException {
        final BlockingQueue<String> queue =
                new LinkedBlockingQueue<String>(3);

        Thread producer = new Thread(new Runnable() {
            public void run() {
                try {
                    for (int i = 1; i <= 5; i++) {
                        queue.put("job-" + i);
                        System.out.println("Produced job-" + i);
                    }
                    queue.put(STOP);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        Thread consumer = new Thread(new Runnable() {
            public void run() {
                try {
                    while (true) {
                        String item = queue.take();
                        if (STOP.equals(item)) {
                            break;
                        }
                        System.out.println("Processing " + item);
                        process(item);
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        producer.start();
        consumer.start();

        producer.join();
        consumer.join();
    }

    private static void process(String item) {
        // Thực hiện công việc.
    }
}
```

> The example illustrates a normal completion flow using one consumer, so a single `STOP` signal is enough. If there are multiple consumers, one termination signal per consumer or another shutdown protocol is needed. The sentinel value must not be confusable with valid business data. `BlockingQueue` does not allow `null`, so you still need to choose a sentinel with a distinct meaning. In real-world applications, if the producer is interrupted before sending the sentinel, the consumer must be signaled to stop by another mechanism; do not leave the consumer waiting indefinitely.

In applications using `ExecutorService`, it is usually better to manage worker lifecycle via executor shutdown. A sentinel is a useful application protocol when consumers run their own loop taking data from the queue; it does not replace executor shutdown.

## 5. How to Choose Capacity?

Capacity is the number of elements **waiting in the queue**, not the total amount of work the system can process concurrently. If there are `W` workers and each worker is processing at most one element, the total number of accepted but incomplete jobs can be approximately `capacity + W` (not counting work located at another source or waiting to be submitted).

An initial estimation approach:

- `λ`: rate at which producers create work (jobs/second).
- `μ`: average rate at which one worker processes (jobs/second).
- `W`: number of workers.
- `C`: queue capacity.

Overall processing capacity is approximately `W × μ` if the workers are independent and not bottlenecked on shared resources. If `λ` exceeds processing capacity over a long period, the queue will grow until full; a bounded queue makes overload observable and triggers backpressure/rejection.

### 5.1. Large Capacity Does Not Make the System Process Faster

Increasing capacity can absorb short bursts, but it does not increase the rate at which work is completed. If producers are consistently faster than consumers, a large queue only delays the point of overload and increases waiting time.

For example, if the system receives 200 jobs/second but only processes 100 jobs/second, the backlog grows by an average of 100 jobs per second during that period. Increasing the queue from 1,000 to 10,000 only extends the time before the queue fills up; it does not fix the capacity mismatch.

### 5.2. Small Capacity Also Has a Cost

Too small a capacity can cause producers to frequently block or be rejected even though the system could handle short bursts. This reduces throughput if producers run on important threads or if consumers can process quickly but have not yet been scheduled on CPU.

Choose capacity based on the average size and variance of each element, acceptable input burst level, maximum wait time, number of workers and processing speed, behavior when full, along with heap budget. There is no single fixed capacity number that is right for every system. Measure queue depth, oldest element age, wait time, and rejection rate under realistic load, then adjust.

## 6. remainingCapacity and size Are Not Reservations

`LinkedBlockingQueue` provides `size()` and `remainingCapacity()`:

```java
int waiting = queue.size();
int available = queue.remainingCapacity();
```

These values are useful for metrics and observing load, but they can become stale immediately after being read because other threads are still adding/removing elements.

Do not write logic like:

```java
if (queue.remainingCapacity() > 0) {
    queue.put(item);
}
```

Another producer can take the last slot after the check; therefore `put()` can still have to wait. If the goal is to try inserting immediately without waiting, call `offer(item)` directly and check the boolean.

Similarly, do not rely on `size() == 0` to conclude that another consumer cannot add data immediately afterward. Use queue operations as the source of truth: `take()` if you need to wait, `poll()` if you only want to try taking, `offer()` if you want to try adding, `put()` if you accept waiting until space is available.

## 7. LinkedBlockingQueue Compared to Common Alternatives

`LinkedBlockingQueue` is not the only choice for every problem:

| Queue | Capacity | Characteristics | When to consider |
| --- | --- | --- | --- |
| `LinkedBlockingQueue` | Very large by default; has bounded constructor | Linked-node based; supports blocking put/take | General-purpose producer-consumer, need optional capacity |
| `ArrayBlockingQueue` | Always bounded, fixed at creation | Array-based; constructor has fairness option | Need explicit bound, want array-based storage structure |
| `PriorityBlockingQueue` | Unbounded by capacity | Takes elements in priority order instead of FIFO | Work has priority; must manage memory growth |
| `SynchronousQueue` | Stores no elements | Each handoff requires producer and consumer to meet | Direct handoff, do not want queue backlog |

`LinkedBlockingQueue` does not have a fairness constructor like `ArrayBlockingQueue`. You should not assume waiting threads are served in FIFO order; FIFO here refers to **the order of elements in the queue**, not a fairness guarantee among contending producers/consumers.

### 7.1. Cost of the Linked Structure

`LinkedBlockingQueue` creates a node for each stored element. Therefore each element incurs additional object/reference overhead and allocation/GC pressure. `ArrayBlockingQueue` stores elements in a fixed-size array, avoiding a separate node per enqueue; in return, capacity must be determined up front.

Do not conclude which implementation is always faster. Throughput depends on the number of producers/consumers, element size, GC load, contention, and workload. If performance matters, measure with a representative workload instead of choosing based solely on class name.

## 8. Backpressure in Producer-Consumer

Backpressure is a way to slow down or limit the source when the processing side cannot keep up. A bounded `LinkedBlockingQueue` provides a point to apply backpressure:

### 8.1. Block Producer

```java
queue.put(job);
```

The producer waits until space is available. This approach is suitable when the producer can wait and keeping the thread in a waiting state is acceptable.

Risk: if the producer is a request-serving thread or an event loop with few threads, blocking for a long time can exhaust request-processing threads. Do not use `put()` unconditionally on latency-sensitive processing paths.

### 8.2. Reject Immediately

```java
if (!queue.offer(job)) {
    rejectOrPersist(job);
}
```

The producer is not blocked. The application can return an overload error, write the work to durable storage, or switch to another policy. Do not ignore a `false` result if the work must not be lost.

### 8.3. Wait with Timeout

```java
boolean accepted = queue.offer(
        job, 500, TimeUnit.MILLISECONDS);

if (!accepted) {
    reportOverload();
}
```

Timed waiting is a compromise between blocking indefinitely and rejecting immediately. The timeout should be tied to the request's SLA and the remaining time budget at the calling layer.

### 8.4. Do Not Busy-Retry When the Queue Is Full

The following pattern easily causes additional overload:

```java
while (!queue.offer(job)) {
    // Lặp liên tục không có delay hoặc backoff.
}
```

This is busy retry: the producer consumes CPU while the queue is still full and can make it harder for consumers to get CPU. Use `put()`, timed offer, or bounded backoff; for work that must be preserved, consider a durable queue.

## 9. LinkedBlockingQueue in ThreadPoolExecutor

`ThreadPoolExecutor` uses a `BlockingQueue<Runnable>` to hold pending tasks. Queue choice directly affects how the pool scales workers and when tasks are rejected.

With a common configuration:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                       // corePoolSize
        8,                       // maximumPoolSize
        60L,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
```

The task acceptance rules of `ThreadPoolExecutor` are basically:

1. If the number of running workers is less than `corePoolSize`, the executor prefers creating a new worker to run the task.
2. Once core size is reached, the executor tries to place the task into the queue using `offer()`.
3. If the queue cannot accept the task because it is full, the executor can create new workers up to `maximumPoolSize`.
4. If maximum pool size is reached or the executor is shut down, the task is rejected according to the rejection handler.

A bounded queue allows the pool to expand from core to maximum when the backlog is full. Both worker count and queue depth must be monitored to understand actual behavior.

### 9.1. Fixed Thread Pools Usually Use an Unbounded Queue

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
```

This factory method uses a fixed number of workers and a logically unbounded queue. Because the queue almost always accepts tasks, `maximumPoolSize` is not an expansion mechanism in a fixed pool configuration; the backlog can grow when producers submit faster than four workers process.

If you need to bound the backlog, create a `ThreadPoolExecutor` with a bounded `LinkedBlockingQueue` and an appropriate rejection policy instead of relying on the default fixed pool factory method.

### 9.2. A Full Queue in ThreadPoolExecutor Does Not Automatically Block execute

A common point of confusion: `LinkedBlockingQueue.put()` can block when full, but `ThreadPoolExecutor.execute()` normally tries the queue using `offer()`. If a bounded queue is full, the executor follows the logic of creating additional workers or rejection; it does not automatically call `put()` to block the caller.

If you want backpressure by running the task on the calling thread, you can consider `CallerRunsPolicy`:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 8, 60L, TimeUnit.SECONDS,
        new LinkedBlockingQueue<Runnable>(200),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
```

When the pool/queue cannot accept more tasks and the executor has not shut down, the caller runs the task instead of a worker. This creates backpressure because the task-submitting thread must process the work itself, but it can slow down the request thread or cause logic to run on a thread not originally expected to execute tasks. If the executor is already shut down, `CallerRunsPolicy` does not run the task. When using `submit()`, the created Future may never complete if this handler silently drops the task; therefore you must prevent submissions after shutdown starts or use a rejection handler that reports errors explicitly if callers need to know a task was rejected.

If explicit rejection is needed so callers can decide, use `AbortPolicy` and handle `RejectedExecutionException`.

## 10. Memory Consistency: The Queue Is Also a Data Publication Boundary

`BlockingQueue` is not only structurally safe. Its memory consistency contract specifies that actions in one thread prior to placing an object into a queue happen-before actions subsequent to the access or removal of that object from the queue in another thread.

Example:

```java
final class Job {
    int id;
    String type;
}

Job job = new Job();
job.id = 42;
job.type = "IMPORT";

queue.put(job);
```

Consumer takes the same object:

```java
Job job = queue.take();
System.out.println(job.id);   // 42
System.out.println(job.type); // IMPORT
```

Writes performed before putting `job` into the queue are published to the consumer that accesses that element through the queue. It is not necessary to declare every field `volatile` just to pass state that was set up before enqueue.

However, after enqueue, the producer should not continue modifying the object while the consumer reads it. The queue publishes actions before placing the element; it does not make a mutable object immutable and does not protect subsequent concurrent modifications.

### 10.1. Element Ownership After Enqueue

A simple convention:

- Before enqueue: the producer constructs and validates the object.
- After enqueue: the producer no longer modifies the object.
- After dequeue: the consumer is responsible for processing the object.
- If multiple consumers or components hold references simultaneously, use an immutable object or separate synchronization for subsequent modifications.

A transfer-of-ownership convention helps reduce data races and is easier to reason about than freely sharing mutable objects.

## 11. Operations and Limits to Know

### 11.1. The Queue Does Not Accept null

`LinkedBlockingQueue` does not allow `null` elements. This enables `poll()` to use `null` to indicate that the queue is empty:

```java
String item = queue.poll();
if (item == null) {
    // Không có phần tử tại thời điểm poll.
}
```

If you need to represent "no data", use a result object or an explicitly typed sentinel; do not enqueue `null`.

### 11.2. drainTo for Batch Retrieval

```java
List<Job> batch = new ArrayList<Job>();
int moved = queue.drainTo(batch, 100);

if (moved > 0) {
    processBatch(batch);
}
```

`drainTo` transfers at most the specified number of elements from the queue into the target collection. This approach can reduce the number of `take()` calls when processing in batches. The target collection must be an appropriate collection; do not pass the queue itself as the target.

After taking a batch, the consumer is responsible for the retrieved elements. If `processBatch` fails midway, the queue does not automatically put the elements back; a separate retry/acknowledgement policy is needed if work must not be lost.

### 11.3. remove and contains Are Not Head-of-Queue Operations

`remove(Object)` and `contains(Object)` may have to search through the nodes; they do not replace `take()`/`poll()` for normal FIFO processing flows. Use them for administrative operations or targeted removal, and do not call them repeatedly on a hot processing path if the queue is large.

## 12. Common Mistakes

| Misconception | What actually happens | How to handle |
| --- | --- | --- |
| Default constructor means infinite memory | Capacity is `Integer.MAX_VALUE`; heap is still finite | Set a bounded capacity if input can grow without bound |
| A larger queue makes processing faster | A larger queue only holds backlog longer | Increase consumer capacity or apply backpressure |
| `remainingCapacity() > 0` guarantees put will not block | Another thread can take/insert before the put operation | Call `offer()` directly if non-blocking attempt is needed |
| `size() == 0` means nobody can add immediately afterward | Another thread can enqueue concurrently | Use `take()` or `poll()` according to the contract |
| `offer()` always waits until space is available | `offer()` does not wait; returns false if full | Use `put()` or timed offer if waiting is needed |
| `poll()` waits when the queue is empty | `poll()` returns null immediately | Use `take()` or timed poll |
| `ThreadPoolExecutor.execute()` calls put | It normally uses offer then expands pool or rejects | Choose bounded queue and intentional rejection policy |
| `newFixedThreadPool` bounds the backlog itself | Default queue is logically unbounded | Use ThreadPoolExecutor with a bounded queue if needed |
| A bounded queue guarantees no work is lost | Rejection or shutdownNow can still prevent tasks from running | Define retry, persistence, and acknowledgement |
| A thread-safe queue makes elements thread-safe | Queue only protects queue operations and pre-enqueue publication | Use immutable objects or synchronize subsequent mutations |
| Using a continuous offer loop to wait | Busy retry wastes CPU | Use put, timed offer, or backoff |

## 13. Practice Exercises

### Exercise 1 — Default Capacity

```java
BlockingQueue<String> queue =
        new LinkedBlockingQueue<String>();
```

**Question:** Does this queue truly have unlimited memory?

**Answer:** No. The default logical capacity is `Integer.MAX_VALUE`, but heap and process memory are still finite. If producers outpace consumers for a long time, the queue can grow to the point of causing out-of-memory errors.

### Exercise 2 — Choosing an Operation When the Queue Is Full

A request handler is only allowed to wait at most 200 milliseconds when enqueueing work. Which operation should be used?

**Answer:** Use `offer(item, 200, TimeUnit.MILLISECONDS)` and handle the `false` result on timeout. Do not use `put()` if indefinite waiting is not allowed.

### Exercise 3 — Is remainingCapacity a Reservation?

Thread A observes `remainingCapacity() == 1`. Thread B enqueues an element before A. A calls `put(item)`. Is A guaranteed not to block?

**Answer:** No. `remainingCapacity()` is only an observation at the time of reading, not a reservation. B can take the last capacity; A's `put()` will still have to wait.

### Exercise 4 — Fixed Thread Pool and Backlog

An application uses `Executors.newFixedThreadPool(4)`, but producers submit tasks faster than workers process them. Why can the queue grow forever?

**Answer:** A fixed thread pool uses a logically unbounded queue. When all four workers are busy, new tasks continue to be accepted by the queue instead of triggering additional workers or creating backpressure. Use a bounded `ThreadPoolExecutor` and an appropriate rejection policy if you need to bound the backlog.

### Exercise 5 — execute with a Full Bounded Queue

A `ThreadPoolExecutor` has a bounded `LinkedBlockingQueue` that is full and has reached maximum pool size. Does `execute(task)` automatically block the caller like `queue.put(task)`?

**Answer:** No. `ThreadPoolExecutor` normally tries to enqueue with `offer()`. When the queue is full and the pool cannot expand further, the task is handled by the rejection handler. The caller only blocks if the rejection policy or custom logic actively does so.

### Exercise 6 — Mutable Element After Enqueue

The producer creates a `Job` object, sets `job.status = "READY"`, enqueues it, and then continues modifying `job.status = "RUNNING"` while the consumer takes the object and reads it.

**Question:** Does BlockingQueue guarantee the consumer will read the post-enqueue modification?

**Answer:** No. The queue publishes actions prior to enqueue to the consumer, but it does not synchronize modifications occurring after enqueue. Transfer ownership of the object after enqueue, use an immutable snapshot, or synchronize separately for subsequent mutations.

## Key Takeaways

- `LinkedBlockingQueue` is a FIFO BlockingQueue; the default constructor has capacity `Integer.MAX_VALUE`, not infinite memory.
- Bounded capacity helps limit backlog and creates a point to apply backpressure; choose based on producer/consumer rates, wait time, and memory budget.
- `put`/`take` wait; `offer`/`poll` do not wait; overloads with timeouts bound the waiting time.
- `remainingCapacity()` and `size()` are point-in-time observations, not reservations for the next operation.
- Producer/consumer runs are safe through the queue, and actions before enqueue happens-before actions after the consumer accesses the element retrieved from the queue.
- The queue does not make mutable objects thread-safe; avoid modifying elements after enqueue if consumers can read concurrently.
- `ThreadPoolExecutor` normally uses `offer()` to enqueue; a full queue can lead to scaling workers up to maximum or rejection, rather than automatically blocking the caller.
- Choose an explicit policy when full: block, timeout, reject, persist, or coalesce. Do not drop work if business requirements demand preservation.
