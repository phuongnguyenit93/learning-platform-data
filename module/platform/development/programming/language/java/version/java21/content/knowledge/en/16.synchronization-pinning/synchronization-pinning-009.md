# Conditions, Semaphores, and Virtual-Thread-Compatible Synchronization Primitives

Virtual threads in Java 21 can wait on many standard synchronization primitives without holding a platform thread for the entire wait duration. APIs such as `ReentrantLock` combined with `Condition`, `Semaphore`, `CountDownLatch`, and `BlockingQueue` are suitable for coordinating blocking tasks. When a virtual thread must wait, these primitives typically park the virtual thread so the carrier thread can run another virtual thread.

That does not mean every synchronization approach behaves identically. You need to understand which primitive fits the problem, how to release resources, how to handle interruption, and the pinning limits of the Java 21 runtime. In particular, do not hold a monitor or lock while performing long I/O, as doing so can reduce application scalability.

## 1. Virtual Threads Waiting Without Occupying a Carrier Thread

Virtual threads are scheduled on platform threads called carrier threads. When a virtual thread performs a JDK-supported blocking operation, the runtime can park the virtual thread and unmount it from its carrier. The carrier thread can then run another virtual thread.

Primitives in `java.util.concurrent` such as `Semaphore`, `CountDownLatch`, `BlockingQueue`, and locks based on `AbstractQueuedSynchronizer` use the park/unpark mechanism to wait and wake threads. Therefore, when a virtual thread waits for a permit, a latch, a queue, or a `Condition`, it can typically yield its carrier rather than holding the carrier in a waiting state.

For example, many virtual threads can wait on a semaphore simultaneously:

```java
Semaphore slots = new Semaphore(10);

void callService() throws InterruptedException {
    slots.acquire();
    try {
        invokeRemoteService();
    } finally {
        slots.release();
    }
}
```

If 10 tasks already hold permits, the next virtual thread waits at `acquire()`. When a task calls `release()`, a waiting thread can be woken up to continue. This wait does not mean a platform thread must sit idle waiting for a permit.

Even so, waiting virtual threads still exist and consume memory along with task state. If an application creates unbounded work, the number of waiting virtual threads can still grow too large. The ability to unmount does not replace concurrency limits, admission control, or backpressure.

## 2. Condition Coordinates Based on a Shared Condition

`Condition` belongs to `java.util.concurrent.locks` and is created from a `Lock` object. It allows a thread to pause until a condition on shared state can be satisfied.

One lock can create multiple separate conditions—for instance, one condition indicating the buffer is not empty and another indicating the buffer is not full. This models producer-consumer patterns more clearly than using a single shared signal for multiple states.

Important methods:

| Method | Meaning |
|---|---|
| `await()` | Releases the lock and waits to be signaled or interrupted |
| `awaitNanos(nanos)` | Waits with a time limit and returns the remaining time |
| `await(timeout, unit)` | Waits up to a duration, returning whether a signal arrived before timeout |
| `signal()` | Wakes one thread waiting on the condition |
| `signalAll()` | Wakes all threads waiting on the condition |

The thread must hold the corresponding lock when calling `await()`, `signal()`, or `signalAll()`. If it does not own the lock as required by the implementation, the operation may throw `IllegalMonitorStateException`.

### Single-Element Buffer Example

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class OneSlotBuffer<T> {
    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    private T value;
    private boolean occupied;

    void put(T item) throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (occupied) {
                notFull.await();
            }

            value = item;
            occupied = true;
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    T take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!occupied) {
                notEmpty.await();
            }

            T result = value;
            value = null;
            occupied = false;
            notFull.signal();
            return result;
        } finally {
            lock.unlock();
        }
    }
}
```

In this example:

- Producer calls `put()`. If the buffer currently holds data, the producer waits on `notFull`.
- Consumer calls `take()`. If the buffer is empty, the consumer waits on `notEmpty`.
- When the producer adds data, it calls `notEmpty.signal()` to wake a consumer.
- When the consumer removes data, it calls `notFull.signal()` to wake a producer.

The `while` loop is mandatory by design. A thread may wake up due to a spurious wakeup, because another thread altered the state before it reacquired the lock, or because multiple threads were woken up together. After waking and reacquiring the lock, the thread must check the condition again.

### await() Releases and Reacquires the Lock

When calling `await()`, the thread releases the lock associated with the condition and transitions to a waiting state. When signaled or interrupted, it must reacquire the lock before `await()` returns or throws `InterruptedException`.

With `ReentrantLock`, condition waiting relies on the park/unpark mechanism. Waiting virtual threads can unmount from their carriers. The code holding the lock before calling `await()` must still be short and must not hold extra unnecessary locks.

### signal() and signalAll()

`signal()` wakes one waiting thread; `signalAll()` wakes all threads waiting on that condition. Which method to choose depends on invariants and how many threads can proceed:

- Use `signal()` when a state change allows only one waiter to advance, and waking one waiter is enough to continue progress.
- Use `signalAll()` when multiple waiters may become eligible after a change or when all waiters need to recheck the condition themselves.

Waking a thread does not mean the condition is guaranteed to be true when that thread resumes. The thread must reacquire the lock and check the predicate in a loop.

## 3. Semaphore Limits the Number of Tasks Entering a Resource Region

`Semaphore` manages a number of permits. Tasks must acquire a permit before entering the restricted work region and release the permit upon completion. This is the right primitive for limiting concurrent operations to a database, HTTP service, or resource with finite capacity.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class RemoteServiceGate {
    private final Semaphore permits = new Semaphore(20);

    String invoke() throws Exception {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Service is busy");
        }

        try {
            return callRemoteService();
        } finally {
            permits.release();
        }
    }
}
```

At most 20 tasks can hold permits and call the service concurrently. Tasks unable to acquire a permit within 100 ms can be rejected or routed to a fallback according to application policy.

Commonly used methods:

- `acquire()`: waits until a permit is acquired or interrupted.
- `acquireUninterruptibly()`: waits without responding to interruption; use only when the task contract strictly requires it.
- `tryAcquire()`: attempts to acquire a permit immediately without waiting.
- `tryAcquire(timeout, unit)`: waits with a time limit.
- `release()`: returns a permit so another task can proceed.

`Semaphore` does not track permit ownership by thread. Another thread can still call `release()`. Therefore, the application must ensure each permit is returned the exact number of times; returning extra permits unexpectedly increases effective capacity.

A fair semaphore can be created with `new Semaphore(permits, true)`. Fair mode serves waiters in FIFO order at semaphore-guaranteed queue selection points, though typically at a throughput cost. Zero-timeout `tryAcquire()` does not honor fairness and can grab a permit even if another waiter is queued. Only enable fairness when waiting order is an actual requirement.

### Semaphore Is Not a Rate Limiter

A semaphore limits how many tasks hold permits at the same time. If each operation completes very quickly, a 10-permit semaphore can still allow thousands of requests to start in one second. To limit request rate over time, add a rate limiter or quota mechanism.

Do not hold permits while doing work that does not belong to the limited dependency. Acquire the permit right before the operation needing protection and release it as soon as that operation finishes.

## 4. CountDownLatch Waits for a Group of Tasks to Complete

`CountDownLatch` allows one or more threads to wait until a counter reaches 0. Each task calls `countDown()` upon completion; the coordinating thread calls `await()`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class BatchExample {
    public static void main(String[] args) throws InterruptedException {
        int taskCount = 3;
        CountDownLatch done = new CountDownLatch(taskCount);

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < taskCount; i++) {
                int taskId = i;
                executor.submit(() -> {
                    try {
                        process(taskId);
                    } finally {
                        done.countDown();
                    }
                });
            }

            done.await();
            System.out.println("All tasks reached completion");
        }
    }
}
```

`finally` ensures the counter decrements even if the task terminates with an exception. However, a latch only signals that tasks finished their wrapped processing; it does not automatically propagate exceptions from `Future`s to the waiting thread. If you need to collect errors, retain the `Future`s and call `get()`, or use an appropriate result-combining mechanism.

`CountDownLatch` is one-shot: once the count reaches 0, it cannot be reset for a new batch of work. If you need multi-round synchronization, consider `CyclicBarrier` or `Phaser`.

A virtual thread waiting at `await()` can park and yield its carrier. This allows the coordinating thread to wait without occupying a carrier just to sleep.

## 5. BlockingQueue and Capacity-Bounded Queues

`BlockingQueue` provides blocking operations when the queue is empty or full. With a bounded queue, producers block when no space remains and consumers block when no element is available. This is a straightforward way to create backpressure between two groups of tasks.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Job> queue = new ArrayBlockingQueue<>(100);

// Producer
void publish(Job job) throws InterruptedException {
    queue.put(job);
}

// Consumer
Job nextJob() throws InterruptedException {
    return queue.take();
}
```

`put()` waits until space is available; `take()` waits until an element is available. These waiting operations in standard JDK implementations are compatible with virtual threads. A queue bounded to 100 elements prevents queued work from growing without bound.

When you do not want to wait indefinitely, you can use:

- `offer(item)`: attempts to insert immediately, returning `false` if the queue is full.
- `offer(item, timeout, unit)`: waits with a time limit.
- `poll()`: retrieves immediately if an element is present, otherwise returns `null`.
- `poll(timeout, unit)`: waits with a time limit to retrieve an element.

Choose a policy for when the queue is full: reject the request, return an overload error, slow down the producer, or persist to durable storage. Do not switch to an unbounded queue just to avoid blocking producers, as that can turn overload into a memory issue.

## 6. CyclicBarrier and Phaser for Phase-Based Coordination

When multiple tasks must wait for one another to reach the same point before continuing, a barrier can be used instead of manually managing state flags.

`CyclicBarrier` allows a group of threads to wait at a barrier until the required number of parties arrive. The barrier can be reused for subsequent rounds.

```java
import java.util.concurrent.CyclicBarrier;

CyclicBarrier barrier = new CyclicBarrier(3);

void runPhase() throws Exception {
    loadPartition();
    barrier.await();
    calculateFromAllPartitions();
}
```

For example, three tasks load three independent data partitions. Each task waits at the barrier; only once all three arrive do they proceed to the next phase of calculation. If a waiting thread is interrupted, times out, or the barrier action fails, the barrier enters a broken state and waiting parties can receive `BrokenBarrierException`. If one task fails before calling `await()`, the barrier does not automatically know; remaining tasks may wait forever unless a timeout or coordinated cancellation mechanism is in place.

`Phaser` is more suitable when the number of participants changes over time or multiple phases are needed. Tasks register, finish a phase via `arrive()` or `arriveAndAwaitAdvance()`, and move to the next phase. Choose barriers according to the exact coordination structure; do not use them to replace a resource-limiting semaphore.

The wait methods of `CyclicBarrier` and `Phaser` rely on JDK synchronization mechanisms and can be used from virtual threads. You still must define timeouts, interruption handling, and how to handle a participant that never arrives at the barrier.

## 7. ReentrantLock and synchronized in Java 21

Both `synchronized` and `ReentrantLock` protect shared state regions, but they differ in API and behavior when a virtual thread blocks.

`ReentrantLock` provides:

- `lockInterruptibly()` to wait for the lock while responding to interrupts.
- `tryLock()` to try acquiring the lock immediately.
- `tryLock(timeout, unit)` to wait for the lock with a time limit.
- Multiple `Condition`s to wait on different predicates.
- Explicit `unlock()`, typically placed in `finally`.

Example:

```java
Lock lock = new ReentrantLock();

void update() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

In Java 21, a virtual thread is pinned to its carrier when executing inside a `synchronized` region or native method. Pinning becomes a scalability issue when the virtual thread performs a blocking operation while pinned: it cannot unmount from the carrier during that time. If a `synchronized` region contains blocking I/O or long waits, the carrier can be held.

Therefore, on the Java 21 runtime, keep `synchronized` regions short and do not perform I/O or wait on dependencies inside a monitor. When waiting on a potentially contended lock or waiting on a condition for a long time is required, `ReentrantLock` and `Condition` are typically better choices because park/unpark allows virtual threads to yield their carrier.

There is no need to replace all `synchronized` with `ReentrantLock`. Short, non-blocking `synchronized` regions remain simple and appropriate. Only choose another lock when timeouts, interruptible acquisition, multiple conditions, or avoiding pinning in Java 21 workloads are needed.

Version note: the pinning discussion here describes the Java 21 runtime. JDK 24 improved monitor synchronization so virtual threads are no longer pinned merely for blocking inside `synchronized` as in Java 21. When an application runs on a newer JDK, verify behavior against the actual runtime version instead of applying Java 21 pinning limits verbatim.

## 8. Practices to Avoid When Using Virtual Threads

Certain designs can negate the benefits of virtual threads or create contention:

- Holding a monitor or lock while calling HTTP, querying a database, or waiting on a remote service.
- Using a single global lock for all requests even though requests can be processed independently.
- Holding a semaphore permit for the entire request when only a short segment accesses the dependency.
- Using an unbounded queue and generating tasks faster than consumers can drain them.
- Calling `await()` without rechecking the predicate in a `while` loop.
- Swallowing `InterruptedException` or failing to release permits/unlock in `finally`.
- Using `CountDownLatch` as a reusable primitive across multiple rounds.
- Using `CyclicBarrier` or `Phaser` for problems that only require limiting concurrent operations.

A virtual thread can be parked without holding a carrier, but if it holds a lock, permit, connection, or transaction, that resource remains held. Optimizing synchronization is not just about freeing carriers; you must also shorten the hold duration of shared resources.

## 9. Observing Pinning and Bottlenecks

In Java 21, Java Flight Recorder includes the `jdk.VirtualThreadPinned` event to record cases where a virtual thread is pinned longer than a configured threshold. JFR can be used to identify the stack trace and code location causing pinning.

When investigating performance, monitor simultaneously:

| Metric | What to Observe |
|---|---|
| Running/waiting virtual thread count | Detect task accumulation |
| Carrier utilization | See whether carriers are held by blocking or pinning |
| Lock wait time | Identify lock contention |
| Semaphore permit usage | Check whether dependency limits frequently exhaust permits |
| Queue depth | Measure queued work |
| Request latency and timeouts | Detect user-facing impact |
| Connection pool usage | Identify saturation of external JVM resources |

Do not increase carrier thread count just to mask a code region with prolonged pinning. First locate the blocking segment, shorten the monitor hold region, or switch to an appropriate primitive. After changes, re-measure with a representative workload.

## 10. Choosing a Primitive by Problem

| Need | Appropriate Primitive |
|---|---|
| Waiting on a shared state condition | `ReentrantLock` + `Condition` |
| Limiting concurrent operations | `Semaphore` |
| Waiting once for a group of tasks to finish | `CountDownLatch` |
| Producer-consumer with bounded queue | `BlockingQueue` |
| Multiple tasks synchronizing at the same phase | `CyclicBarrier` |
| Multiple phases with changing participant count | `Phaser` |
| Protecting short, simple update regions | `synchronized` or `Lock` |

Choose primitives based on the invariants to protect, participant count, cancellation capability, timeouts, and reusability needs. Do not pick a primitive merely because it is "virtual-thread compatible"; what matters is that it models the coordination accurately and does not hold resources longer than necessary.

## Conclusion

In Java 21, `Condition`, `Semaphore`, `CountDownLatch`, `BlockingQueue`, `CyclicBarrier`, and `Phaser` are useful primitives for coordinating virtual threads. Waiting operations backed by the JDK's park/unpark mechanism typically let virtual threads yield their carriers while waiting. Use `Condition` with predicates in `while` loops, release semaphore permits and locks in `finally`, bound queues, and handle interruption explicitly. With Java 21, avoid long blocking inside `synchronized` regions as it can pin carriers; when long waits are needed, consider `ReentrantLock` and `Condition`.

## References

- [Java SE 21 API — Condition](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE 21 API — ReentrantLock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API — CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java SE 21 API — BlockingQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE 21 API — CyclicBarrier](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CyclicBarrier.html)
- [Java SE 21 API — Phaser](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Phaser.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
