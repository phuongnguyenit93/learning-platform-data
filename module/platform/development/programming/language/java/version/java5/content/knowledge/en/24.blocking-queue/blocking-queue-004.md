# Interrupting Blocked Threads and Timeout Handling

## 1. Why Should BlockingQueue Be Understood Together with Interruption and Timeout?

In the producer/consumer pattern, a thread may have to wait because the queue is empty or full:

- The consumer calls `take()` when there are no elements yet and must wait for the producer to put work in.
- The producer calls `put()` when a bounded queue is full and must wait for the consumer to retrieve some elements.
- A request is only allowed to wait for at most a duration of time, after which it must return a timeout status.
- The application needs to stop workers during shutdown or when a task is canceled.

`BlockingQueue<E>` provides interruptible waiting operations and time-bounded waiting overloads. This is an important part of the `java.util.concurrent` API introduced in Java 5 and still used in modern Java.

This lesson belongs to the **BlockingQueue** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on understanding `InterruptedException`, the interrupt flag, the `put`/`take`/`offer(timeout)`/`poll(timeout)` methods, distinguishing timeout from interruption, and building deadlines with controlled total wait time.

Key point: **interrupt is a signal asking a thread to cooperatively stop or redirect; timeout is the wait time limit of an operation.** The two mechanisms are related but do not replace each other.

## 2. BlockingQueue Operations That Can Wait and Be Interrupted

`BlockingQueue` provides four commonly used methods when waiting is needed:

| Method | When does it wait? | When does it finish? | Exception |
| --- | --- | --- | --- |
| `put(e)` | Queue is full | Space is available to add the element | `InterruptedException` |
| `take()` | Queue is empty | An element is available to retrieve | `InterruptedException` |
| `offer(e, timeout, unit)` | Queue is full | The element is added or time expires | `InterruptedException` |
| `poll(timeout, unit)` | Queue is empty | An element is retrieved or time expires | `InterruptedException` |

Non-waiting methods have different behavior:

| Method | Behavior when unable to execute immediately |
| --- | --- |
| `offer(e)` | Returns `false` if there is no space |
| `poll()` | Returns `null` if the queue is empty |
| `peek()` | Returns `null` if the queue is empty |
| `add(e)` | Throws `IllegalStateException` if unable to add due to capacity limit |

Example with a bounded queue:

```java
BlockingQueue<String> queue =
        new ArrayBlockingQueue<String>(10);

queue.put("job-1");                  // Có thể chờ nếu queue đầy.
String job = queue.take();           // Có thể chờ nếu queue rỗng.

boolean accepted =
        queue.offer("job-2", 500, TimeUnit.MILLISECONDS);

String next =
        queue.poll(500, TimeUnit.MILLISECONDS);
```

`put` and `take` wait until the condition is satisfied or the thread is interrupted. The two timeout overloads wait for at most the specified duration and return an unsuccessful result if time expires.

### 2.1. Timeout Does Not Apply the Same Way to Bounded and Unbounded Queues

`ArrayBlockingQueue` has a fixed capacity. When full, `put` or `offer(timeout)` may have to wait for a consumer to retrieve elements.

`LinkedBlockingQueue` can be created with an explicit capacity:

```java
BlockingQueue<Job> bounded =
        new LinkedBlockingQueue<Job>(500);
```

If you create `new LinkedBlockingQueue<Job>()`, the default capacity is very large (limited by `Integer.MAX_VALUE`). Under normal conditions, `put` usually does not have to wait due to a full queue; however, the queue still consumes memory proportional to the number of accumulated elements and the application still risks running out of heap.

Therefore, if you want to use timeouts to throttle producers, choose an appropriately bounded queue. A virtually unbounded queue does not automatically create useful backpressure just because the producer calls `put`.

## 3. Interruption Is a Cooperative Signal

In Java, each thread has an interrupt status. Another thread can call:

```java
worker.interrupt();
```

This call **does not forcibly stop the thread**. It sets the interrupt signal so the target thread has an opportunity to recognize it and finish its work safely.

If the thread is waiting in `BlockingQueue.take()`, `put()`, `poll(timeout)`, or `offer(timeout)`, the wait operation may terminate with `InterruptedException`. When this exception is thrown, the thread's interrupt status is cleared.

Example:

```java
try {
    Job job = queue.take();
    process(job);
} catch (InterruptedException ex) {
    // Thread đã nhận yêu cầu interrupt trong lúc chờ.
    Thread.currentThread().interrupt();
    return;
}
```

In the example, restoring the interrupt flag before exiting helps higher call layers still recognize the stop request. If the current method can declare `throws InterruptedException`, it is usually better to propagate the exception so the caller decides the stop policy.

### 3.1. Distinguishing isInterrupted() and Thread.interrupted()

The two ways of checking the interrupt status have different behavior:

| API | Which thread does it check? | Clears the interrupt flag? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Current thread | No |
| `Thread.interrupted()` | Current thread | Yes |
| `someThread.isInterrupted()` | Referenced thread | No |

Example:

```java
if (Thread.currentThread().isInterrupted()) {
    // Cờ vẫn được giữ nguyên.
}

if (Thread.interrupted()) {
    // Phát hiện interrupt và đồng thời xóa cờ của thread hiện tại.
}
```

`Thread.interrupted()` is a static method and checks the current thread, not an arbitrary thread. Because it clears the interrupt status, do not call it casually if subsequent code still needs that signal.

### 3.2. Why Does InterruptedException Usually Cause the Interrupt Flag to Be Cleared?

Waiting methods can throw `InterruptedException` to report that the thread was interrupted while waiting. By the contract of this exception, the interrupt status is cleared when the exception is thrown.

That allows the code catching the exception to decide:

- Propagate the exception up to the call layer.
- Restore the flag with `Thread.currentThread().interrupt()` and then exit.
- Translate the interrupt request into an appropriate business cancellation state.

If you catch the exception and continue the loop without propagating or restoring the interrupt, the application has lost the original stop signal.

### 3.3. Do Not Swallow Interruption and Do Not Create a Faulty Loop

Incorrect approach:

```java
while (true) {
    try {
        Job job = queue.take();
        process(job);
    } catch (InterruptedException ex) {
        // Sai: bỏ qua tín hiệu interrupt rồi tiếp tục chờ.
    }
}
```

When the thread is interrupted, `take()` throws an exception and clears the flag. The loop goes back to calling `take()`, continuing to wait as if there were no stop request. The worker may fail to terminate when the executor is shutting down.

An even worse variant is restoring the flag without exiting the loop:

```java
while (true) {
    try {
        Job job = queue.take();
        process(job);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        // Sai nếu tiếp tục vòng lặp mà không có điều kiện thoát.
    }
}
```

Because the flag remains set, the next interruptible call may throw `InterruptedException` immediately; the loop risks spinning rapidly and consuming CPU.

The correct handling is usually to terminate the loop:

```java
while (!Thread.currentThread().isInterrupted()) {
    try {
        Job job = queue.take();
        process(job);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        break;
    }
}
```

If the task needs to clean up resources, use `finally` or an appropriate resource management construct before the thread finishes.

## 4. Three Distinct Outcomes: Element Available, Timeout, and Interruption

With `poll(timeout, unit)`, the caller needs to distinguish three situations:

1. **Element available:** the method returns a non-`null` element.
2. **Timeout:** the wait time expires without an element; the method returns `null`.
3. **Interruption:** the thread is interrupted while waiting; the method throws `InterruptedException`.

Example:

```java
try {
    Job job = queue.poll(2, TimeUnit.SECONDS);

    if (job == null) {
        System.out.println("Hết thời gian chờ, chưa có job");
    } else {
        process(job);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not use `null` to represent interruption. `BlockingQueue` does not allow adding `null` elements, so `null` from timed `poll` can clearly represent the case of no element within the wait time.

Similarly, with `offer(e, timeout, unit)`:

- `true`: the element was added to the queue.
- `false`: time expired without space to add.
- `InterruptedException`: the thread was interrupted while waiting for free space.

### 4.1. Distinguishing Operation Timeout from Business Deadline

A timeout for a single call only limits the wait time of that call. If the application performs multiple sequential steps, setting the full timeout on each step can cause the total time to far exceed the business deadline.

For example, two waits each with a 2-second timeout can consume nearly 4 seconds if each waits until expiration. If the entire process is only allowed to take at most 2 seconds, a shared deadline is needed and the remaining time must be computed before each wait step.

## 5. Using Timeout Properly with offer and poll

### 5.1. Producer Waiting with a Bound When the Queue Is Full

`offer(e, timeout, unit)` allows the producer to wait for free space for a duration of time:

```java
boolean accepted = queue.offer(
        job,
        300,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    recordQueueFull();
}
```

This approach is useful when the producer can wait briefly to absorb load spikes, but needs to reject or fall back if the queue remains full.

You should not write a loop calling `offer(e)` continuously yourself:

```java
// Không nên: busy spin khi queue đầy.
while (!queue.offer(job)) {
    // quay liên tục
}
```

Use timed `offer` or `put` so the thread waits using the queue's synchronization mechanism instead of burning CPU.

### 5.2. Consumer Waiting with a Bound When the Queue Is Empty

`poll(timeout, unit)` allows the consumer to perform a bounded wait:

```java
Job job = queue.poll(1, TimeUnit.SECONDS);

if (job == null) {
    checkWorkerIdlePolicy();
} else {
    process(job);
}
```

This is useful when a worker needs to periodically check other state after a period with no work. However, if it only needs to wait for work and has no periodic action, `take()` is simpler and more economical than waking up periodically.

### 5.3. Do Not Use sleep Instead of a Timed Queue Operation

Inefficient pattern:

```java
while (queue.isEmpty()) {
    Thread.sleep(100);
}

Job job = queue.poll();
```

Between `isEmpty()` and `poll()`, the queue state can change due to another thread. This code also introduces polling latency and separate interrupt management.

If you need to wait for an element, use `take()` or `poll(timeout, unit)`. These operations combine the queue condition with the waiting mechanism properly.

## 6. Managing a Total Deadline with System.nanoTime()

`System.currentTimeMillis()` represents wall-clock time, which can change due to clock synchronization, system configuration, or manual adjustment. To measure elapsed time and calculate the remaining time of a timeout, `System.nanoTime()` should be used.

Deadline calculation pattern:

```java
long timeoutNanos = unit.toNanos(timeout);
long deadline = System.nanoTime() + timeoutNanos;

long remaining = deadline - System.nanoTime();
if (remaining <= 0L) {
    // Deadline đã hết.
}
```

Use the subtraction `deadline - System.nanoTime()` to compute the remaining time. This is a common pattern for relative deadlines; do not compare `nanoTime()` directly with `currentTimeMillis()` and do not interpret nanoTime values as calendar date/time.

### 6.1. Example: Retrieving a Matching Message Within a Shared Deadline

Suppose a consumer receives multiple message types but only waits for a message of the type it needs to process. Non-matching messages are still retrieved from the queue and routed to another processing branch. Each wait must use **the remaining time of the same deadline**, without resetting the entire timeout.

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

interface MessageMatcher<E> {
    boolean matches(E message);
}

static <E> E pollUntilMatch(
        BlockingQueue<E> queue,
        MessageMatcher<E> matcher,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    long timeoutNanos = unit.toNanos(timeout);
    if (timeoutNanos <= 0L) {
        return null;
    }

    long deadline = System.nanoTime() + timeoutNanos;

    while (true) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0L) {
            return null;
        }

        E message = queue.poll(remaining, TimeUnit.NANOSECONDS);
        if (message == null) {
            return null;
        }

        if (matcher.matches(message)) {
            return message;
        }

        handleUnmatchedMessage(message);
        // Vòng kế tiếp dùng remaining mới, không reset timeout.
    }
}
```

The method above illustrates how to share a time budget across multiple waits. It embodies an important business decision: non-matching messages have already been removed from the queue and passed to `handleUnmatchedMessage`. If the application cannot consume messages of other types, a routing design or separate queues are needed instead of taking and discarding arbitrarily.

Notes:

- `timeoutNanos <= 0` is treated as no waiting.
- `poll(remaining, NANOSECONDS)` may return `null` when time expires.
- `InterruptedException` is propagated up; the caller is responsible for the interrupt policy.
- The deadline is relative time, not wall-clock time.
- This pattern fits realistic finite durations; do not use an extremely large timeout to represent an infinite schedule.

### 6.2. Why Not Reset the Timeout in Each Loop Iteration?

Incorrect:

```java
while (true) {
    Job job = queue.poll(5, TimeUnit.SECONDS);
    if (job == null) {
        return null;
    }
    if (isTarget(job)) {
        return job;
    }
}
```

If each iteration retrieves a non-matching element, the loop waits another 5 seconds again. The total time can far exceed the original 5-second limit.

Correct: compute the deadline once before the loop, then compute `remaining` before each wait. That way, all waits consume from the same time budget.

## 7. Combining BlockingQueue with Future Cancellation

When a task runs in an executor and is waiting on a queue, the caller can request cancellation via `Future.cancel(true)`. If the worker is inside `take()` or `put()`, the interrupt signal can cause the wait operation to throw `InterruptedException`.

Consumer worker example:

```java
Callable<Void> consumer = new Callable<Void>() {
    @Override
    public Void call() throws Exception {
        while (!Thread.currentThread().isInterrupted()) {
            Job job = queue.take();
            process(job);
        }
        return null;
    }
};

Future<Void> future = executor.submit(consumer);

// Khi ứng dụng cần dừng consumer:
future.cancel(true);
```

In a real-world example, ensure that the `Job` and `queue` types are already declared, and handle business exceptions from `process` according to its own contract.

`cancel(true)` requests interrupting the executing thread if the task is running. If the consumer is waiting on `take()`, it may receive `InterruptedException`; if it is running `process(job)`, the ability to stop depends on whether the processing logic cooperates with interruption.

`cancel(false)` does not request interrupting a running worker. Therefore, if the worker is waiting indefinitely in `take()`, `cancel(false)` is not a reliable mechanism to wake up the worker.

### 7.1. Pattern for a Properly Stopping Worker

With `Runnable`, `throws InterruptedException` cannot be declared on `run()`. A common pattern:

```java
final class QueueConsumer implements Runnable {
    private final BlockingQueue<Job> queue;

    QueueConsumer(BlockingQueue<Job> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            try {
                Job job = queue.take();
                process(job);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                break;
            }
        }

        cleanup();
    }
}
```

If `process(job)` can also be interrupted, it needs to handle interruption according to its own contract. If `process` throws other checked exceptions, the worker must catch or convert them according to the design.

Do not catch `InterruptedException` and keep retrieving elements as if nothing happened. Treat it as a worker lifecycle signal.

## 8. Interruption in Producer/Consumer and Shutdown

There are two common ways to terminate a consumer:

1. **Interrupt the worker:** useful when managing threads directly or using `Future.cancel(true)` to request stopping.
2. **Poison pill/sentinel:** the producer puts a special element into the queue to tell the consumer to finish after processing the preceding elements.

A poison pill is an application-level convention, not a built-in feature of `BlockingQueue`. You must ensure the sentinel can be inserted into the queue, does not collide with valid data, and there are enough sentinels for the number of consumers that need to stop.

### 8.1. Sentinel Example

```java
final class Job {
    final String name;
    final boolean stop;

    Job(String name, boolean stop) {
        this.name = name;
        this.stop = stop;
    }

    static Job stopSignal() {
        return new Job("STOP", true);
    }
}

while (true) {
    Job job = queue.take();

    if (job.stop) {
        break;
    }

    process(job);
}
```

With multiple consumers, one sentinel per consumer or an equivalent shutdown distribution mechanism is usually needed. If the queue is full, sending a sentinel with `put` may wait; if the producer has already been interrupted, the shutdown process also needs to handle interruption properly.

A poison pill allows termination in queue order: elements preceding the sentinel are retrieved first. However, it does not replace interruption when a worker is stuck in another operation outside the queue, nor does it automatically guarantee the worker stops if the sentinel is never sent.

### 8.2. Choosing Interrupt or Sentinel

| Need | Usually suitable approach |
| --- | --- |
| Cancel a worker currently waiting on the queue immediately | Interrupt or `Future.cancel(true)` |
| Stop in an orderly way after finishing all queued work | Sentinel/poison pill |
| Executor shuts down and workers must react to the stop request | Design tasks to cooperate with interruption |
| Multiple consumers and all must finish | Manage sentinel count or interrupt each worker |
| Need to stop by a deadline | Use timed wait, a shared deadline, and a cancel/shutdown policy |

There is no single right choice for every application. Determine whether you need to **drain received work** or **stop early**, then choose the appropriate shutdown protocol.

## 9. Memory Consistency When Passing Elements Through BlockingQueue

`BlockingQueue` has a memory-consistency guarantee: actions in one thread prior to placing an object into the queue happen-before actions subsequent to another thread accessing or removing that object from the queue.

Example:

```java
Job job = new Job();
job.setName("billing");
job.setPriority(3);

queue.put(job);

// Consumer:
Job received = queue.take();
process(received);
```

Writes before `put` are published to the consumer per the `BlockingQueue` contract when the consumer retrieves the element.

However, the queue does not protect any changes that occur after the object has been placed in:

```java
queue.put(job);

// Rủi ro nếu producer tiếp tục sửa trong khi consumer đọc:
job.setPriority(1);
```

If both producer and consumer access mutable fields after publication, separate synchronization or an immutable message design is required. Queue thread-safety protects coordinating the queue structure and transferring elements; it does not turn every contained object into a thread-safe one.

Interruption and timeouts do not change this rule either. They control wait durations and thread lifecycle; they do not automatically protect mutable message state.

## 10. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching `InterruptedException` and ignoring it | Worker does not stop when requested | Propagate or restore interrupt and exit |
| Restoring interrupt but continuing to call `take()` in an unconditional loop | Can spin fast because the wait operation keeps throwing exceptions | Exit the loop or check the interrupt flag |
| Using `Thread.interrupted()` as a side-effect-free read | The interrupt flag is cleared | Use `isInterrupted()` if you only want to check |
| Using `isEmpty()` then `take/remove` | Race between checking and retrieving | Use `take()` or `poll(timeout)` directly |
| Using `poll(timeout)` and treating `null` as interruption | Confusing two different outcomes | `null` is timeout expiration; interruption is an exception |
| Resetting the full timeout in every loop iteration | Total time exceeds the deadline | Compute the deadline once using `nanoTime` and use remaining |
| Using `currentTimeMillis()` to measure elapsed timeout | Wall clock may be adjusted | Use `System.nanoTime()` |
| Thinking timeout automatically cancels the worker | Task may keep running | Call cancel if needed and handle interruption |
| Using `cancel(false)` to wake up a worker in `take()` | Worker may keep waiting | Use interrupt/cancel(true) or a sentinel protocol |
| Using an unbounded queue and thinking `put` creates backpressure | Producer can accumulate data until out of memory | Choose a bounded queue and a timeout/rejection policy |
| Sending one poison pill for multiple consumers | Only one consumer receives the sentinel | Send enough sentinels or use another stop protocol |
| Treating a thread-safe queue as making mutable messages thread-safe | Race on message fields after enqueue | Use immutable messages or separate synchronization |

## 11. Comprehensive Example: Producer with Timeout and Consumer with Interruption

Create a file `QueueInterruptTimeoutDemo.java`. The example uses Java 5-compatible APIs, a bounded queue, and two threads:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class QueueInterruptTimeoutDemo {

    static final class Job {
        final String id;

        Job(String id) {
            this.id = id;
        }
    }

    static final class Consumer implements Runnable {
        private final BlockingQueue<Job> queue;
        private final AtomicBoolean stopped;

        Consumer(BlockingQueue<Job> queue, AtomicBoolean stopped) {
            this.queue = queue;
            this.stopped = stopped;
        }

        @Override
        public void run() {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    Job job = queue.take();
                    System.out.println("processing=" + job.id);
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.out.println("consumer interrupted");
            } finally {
                stopped.set(true);
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Job> queue =
                new ArrayBlockingQueue<Job>(1);
        AtomicBoolean stopped = new AtomicBoolean(false);

        Thread consumer = new Thread(
                new Consumer(queue, stopped),
                "queue-consumer"
        );

        consumer.start();

        boolean accepted = queue.offer(
                new Job("job-1"),
                500,
                TimeUnit.MILLISECONDS
        );

        System.out.println("accepted=" + accepted);

        // Yêu cầu consumer dừng; nếu đang chờ take(), nó nhận interrupt.
        consumer.interrupt();
        consumer.join(2000);

        System.out.println("consumerAlive=" + consumer.isAlive());
        System.out.println("stopped=" + stopped.get());
    }
}
```

Compile and run:

```bash
javac QueueInterruptTimeoutDemo.java
java QueueInterruptTimeoutDemo
```

The output order between the `processing` and `accepted` lines may vary because the consumer runs concurrently. Outcomes to observe:

- `accepted=true` if the producer can add the element within the wait duration.
- The consumer may process `job-1` before receiving the interrupt.
- If the consumer is waiting in `take()` when the interrupt arrives, the wait operation terminates with `InterruptedException`.
- `consumerAlive=false` after `join` if the consumer finished within the timeout.
- `stopped=true` when the consumer goes through the interruption handling branch.

This example illustrates that interrupt is a cooperative request. If `process` does not react to interruption and runs too long, the thread may still be alive after `join(2000)`; the program should not assume a call to `interrupt()` automatically terminates all work.

## 12. Self-Check Exercises

Answer the following questions:

1. When the queue is empty, does `take()` wait or return `null`?
2. When the queue is empty, what does `poll(500, MILLISECONDS)` return if time expires with no element?
3. If a thread waiting on `take()` is interrupted, how does the method terminate?
4. When `InterruptedException` is thrown, is the thread's interrupt flag still set?
5. What is the difference between `Thread.currentThread().isInterrupted()` and `Thread.interrupted()`?
6. Why can catching `InterruptedException` and continuing an unconditional loop prevent a worker from shutting down?
7. In what case does `offer(e, timeout, unit)` return `false`?
8. Is a timeout on a single `poll` enough to bound the total time of a multi-step process?
9. Why should `System.nanoTime()` be used to compute relative deadlines?
10. If a timeout expires, is a task previously placed into the queue automatically removed?
11. How does `Future.cancel(true)` affect a worker waiting on `queue.take()`?
12. Why does a thread-safe queue not make a mutable message thread-safe after enqueuing?
13. When needing to stop three consumers after processing all work in the queue, what should be noted regarding a poison pill?
14. When is using `take()` better than `poll(timeout)`?

**Answers:**

1. `take()` waits until an element is available or the thread is interrupted.
2. Returns `null`.
3. Throws `InterruptedException`.
4. No. When the exception is thrown, the interrupt status is cleared; code can restore it with `Thread.currentThread().interrupt()`.
5. `isInterrupted()` checks without clearing; `Thread.interrupted()` checks the current thread and clears the flag.
6. Because the stop signal is ignored; if the flag is restored without exiting, the next wait may throw an exception immediately and create a busy loop.
7. Time expires while the queue still has no space to add the element.
8. No. Each step can consume a separate timeout; a shared deadline and remaining time are needed.
9. Because `nanoTime()` measures elapsed time and does not depend on wall-clock adjustments.
10. No. The timeout only ends the wait; an already enqueued element stays in the queue or may have already been retrieved by a consumer.
11. `cancel(true)` requests interrupting the worker; `take()` can throw `InterruptedException` and the worker should exit per policy.
12. The queue only protects its structure and provides memory consistency when transferring elements; mutable changes after enqueue require separate synchronization.
13. Enough sentinels for three consumers or an equivalent shutdown distribution mechanism are needed; ensure the queue can accept the sentinels.
14. When the consumer only needs to wait for work and does not need to wake up periodically to do other work, `take()` is simpler and avoids polling.

## 13. References

- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): contract for put, take, timed offer/poll, and memory consistency.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): fixed-capacity queue and waiting operations.
- [Java SE API — LinkedBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingQueue.html): linked queue with configurable capacity.
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt, isInterrupted, and Thread.interrupted.
- [Java SE API — InterruptedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InterruptedException.html): exception contract when a thread is interrupted.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): cancellation and interrupt request when canceling a Future.

**Takeaway:** `put`/`take` wait indefinitely but can be interrupted; `offer(timeout)`/`poll(timeout)` wait with a bound, return `false`/`null` when time expires, and can also throw `InterruptedException`. This exception clears the interrupt flag, so propagate it or restore the flag and terminate properly. Use `System.nanoTime()` to maintain a total deadline, distinguish timeout from cancellation, and do not assume interrupt automatically stops running code.
