# Semaphore and Resource Access Permits

## 1. What does Semaphore limit?

When multiple threads want to use a finite resource simultaneously, an application needs to limit how many operations may run concurrently. For example: at most 20 requests calling a downstream dependency, at most 8 tasks sharing a pool of connections, or at most 3 workers executing a heavy processing step.

`Semaphore` solves this problem using a number of **permits**. A thread must obtain enough permits before entering the restricted work region; when done, it returns the permits so other threads can proceed.

Conceptual example with 3 permits:

```text
Semaphore có 3 permit

Thread A acquire -> còn 2 permit
Thread B acquire -> còn 1 permit
Thread C acquire -> còn 0 permit
Thread D acquire -> phải chờ

Thread A hoàn tất và release
Thread D có thể lấy permit vừa được trả
```

Semaphore does not track which thread is doing work or any concrete resource object. It only coordinates the number of available permits. The application is responsible for tying permits to the work lifecycle and returning them at the right time.

`Semaphore` belongs to `java.util.concurrent`, was introduced in Java 5, and remains a standard modern API. It fits concurrency limiting, bulkheads, and quantity-based producer/consumer coordination; it does not create a per-second rate limit on its own.

## 2. Creating a Semaphore and the meaning of permit count

Initialize a semaphore with an initial permit count:

```java
import java.util.concurrent.Semaphore;

Semaphore semaphore = new Semaphore(5);
```

The number 5 means up to five acquisitions can be granted immediately if no thread is currently holding permits. A sixth thread must wait until a permit is released.

Fairness can be chosen:

```java
Semaphore nonFair = new Semaphore(5);
Semaphore fair = new Semaphore(5, true);
```

- `new Semaphore(permits)` defaults to non-fair.
- `new Semaphore(permits, true)` enables fairness, favoring threads that have waited longer in FIFO order at internal queuing points.
- Fairness affects permit-granting order, not whether the granted thread is scheduled onto the CPU immediately.
- Fairness can reduce throughput under high contention.

Permits are an abstract count of access rights. One permit does not necessarily correspond to a specific object or a specific thread.

## 3. acquire() and release(): the fundamental pair of operations

`acquire()` takes one permit. If no permit is available, the thread waits until one is granted or it is interrupted.

`release()` returns one permit, allowing another waiter to proceed if any exists.

```java
Semaphore permits = new Semaphore(3);

permits.acquire();
try {
    accessLimitedResource();
} finally {
    permits.release();
}
```

This is the fundamental and most important pattern:

1. Acquire before starting the restricted work.
2. Put the work inside `try`.
3. Release inside `finally` so the permit is returned even if the work throws an exception or returns early.

If you forget to release, permits are retained and the system can gradually run out of permits even though work finished. If you release more permits than acquired under the protocol, available permits can grow beyond the intended limit.

## 4. Example: limiting concurrent requests

A service can limit concurrent calls to a downstream dependency:

```java
import java.util.concurrent.Semaphore;

public final class RemoteGateway {
    private final Semaphore permits = new Semaphore(20);

    public Response call(Request request)
            throws InterruptedException {
        permits.acquire();
        try {
            return invokeRemoteService(request);
        } finally {
            permits.release();
        }
    }

    private Response invokeRemoteService(Request request) {
        // Gọi HTTP client hoặc SDK của ứng dụng.
        return new Response();
    }
}
```

With 20 permits, at most 20 threads that have acquired a permit can be inside the remote call section simultaneously. The 21st request must wait before calling downstream.

This creates a simple bulkhead: load against one dependency can be bounded to reduce the risk of exhausting all application resources.

In real systems, timeouts are still needed for HTTP requests and for waiting on permits. Otherwise, threads can wait too long for permits or hold permits during a hung request.

## 5. Why must acquire be placed before try/finally?

An easy mistake to make:

```java
try {
    permits.acquire();
    performWork();
} finally {
    permits.release();
}
```

If `acquire()` throws `InterruptedException` before obtaining a permit, the `finally` block still runs and releases a permit that was never acquired. The permit count can increase unintentionally.

The right way:

```java
permits.acquire();
try {
    performWork();
} finally {
    permits.release();
}
```

If `acquire` fails due to interruption, execution never enters `try` and therefore does not release. When `acquire` succeeds, `finally` guarantees returning exactly one permit.

For code that needs to catch interruption locally:

```java
try {
    permits.acquire();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}

try {
    performWork();
} finally {
    permits.release();
}
```

This is an essential control point to avoid permit leaks or permit inflation.

## 6. acquire(int permits): acquiring multiple permits at once

Semaphore supports acquiring multiple permits in a single call:

```java
semaphore.acquire(3);
try {
    processBatch();
} finally {
    semaphore.release(3);
}
```

If three permits are not available, the thread must wait; acquiring multiple permits is handled as a single request for the full count rather than granting a partial amount and returning.

Corresponding overloads:

- `acquire(int permits)`: waits until enough permits are obtained or interrupted.
- `release(int permits)`: returns the specified number of permits.
- `tryAcquire(int permits)`: tries immediately to obtain all specified permits.
- `tryAcquire(int permits, timeout, unit)`: waits up to a bounded time to obtain all specified permits.

Permit counts must not be negative; passing a negative value throws `IllegalArgumentException`. Zero requests no permits and does not reduce available permits. If business logic requires at least one permit, validate positivity at the application layer.

When acquiring multiple permits, fairness and waiter ordering can cause a large request to wait a long time while smaller requests behind it are also held back. Choose a permit unit suitable for the workload and avoid requesting unnecessarily large counts.

## 7. tryAcquire(): not waiting if no permit is available

`tryAcquire()` attempts to take a permit immediately. If none is available, it returns `false` instead of blocking.

```java
if (permits.tryAcquire()) {
    try {
        performOptionalWork();
    } finally {
        permits.release();
    }
} else {
    recordBusy();
}
```

This is useful when the application wants to fail fast, fall back, or enqueue the request elsewhere instead of tying up a thread waiting.

Do not write check-then-act using `availablePermits()` followed by `acquire`:

```java
// Không an toàn: số permit có thể đổi ngay sau khi đọc.
if (permits.availablePermits() > 0) {
    permits.acquire();
}
```

Another thread may take the permit between the two operations. Use `tryAcquire()` directly so testing and acquiring the permit is atomic.

## 8. tryAcquire(timeout, unit): bounded waiting

If the application allows waiting for a finite duration:

```java
boolean acquired = permits.tryAcquire(
        500,
        TimeUnit.MILLISECONDS);

if (!acquired) {
    return Response.busy();
}

try {
    return invokeRemoteService();
} finally {
    permits.release();
}
```

If no permit is obtained within the timeout, the method returns `false` and consumes no permit. The method can throw `InterruptedException` if the thread is interrupted while waiting.

Complete code should handle both branches:

```java
public Response callWithTimeout(Request request) {
    boolean acquired;

    try {
        acquired = permits.tryAcquire(
                500, TimeUnit.MILLISECONDS);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return Response.cancelled();
    }

    if (!acquired) {
        return Response.busy();
    }

    try {
        return invokeRemoteService(request);
    } finally {
        permits.release();
    }
}
```

The timeout here bounds the **permit wait time**, not the remote call duration after the permit is granted. Downstream still needs its own timeout.

## 9. acquire() can be interrupted

`acquire()` is an interruptible operation. If a thread is interrupted while waiting for a permit, it throws `InterruptedException` and does not obtain a permit.

Two common handling approaches:

- Propagate `InterruptedException` to the caller so upper layers decide cancellation.
- Catch the exception at an appropriate boundary, perform cleanup, and restore the interrupt status with `Thread.currentThread().interrupt()`.

```java
public void process() throws InterruptedException {
    permits.acquire();
    try {
        doWork();
    } finally {
        permits.release();
    }
}
```

Do not swallow the interrupt and loop waiting for a permit as if nothing happened. Interruption is typically a shutdown or cancellation signal.

## 10. acquireUninterruptibly(): use only when truly needed

`acquireUninterruptibly()` waits for a permit without terminating via `InterruptedException`. If the thread is interrupted while waiting, it keeps waiting; once the permit is acquired, the interrupt status is preserved.

```java
permits.acquireUninterruptibly();
try {
    performShortCriticalOperation();
} finally {
    permits.release();
}
```

This method can slow down shutdown because the thread will not leave the wait solely due to an interrupt. Use it only when the business contract requires obtaining the permit regardless of interruption; for ordinary workers and services, interruptible acquire makes lifecycle management easier.

## 11. A binary semaphore is not quite the same as a mutex

A semaphore initialized with one permit is often called a binary semaphore:

```java
Semaphore binary = new Semaphore(1);
```

It can limit access to one thread at a time inside a work region. However, a binary semaphore lacks thread ownership unlike a mutex or `ReentrantLock`:

- Thread A can acquire the permit.
- Thread B can release the permit even though B never acquired it.
- Semaphore does not check which thread owns the permit.
- Semaphore is not reentrant by thread.
- A thread holding the permit that calls `acquire` again will wait if no permit remains, potentially blocking itself.

Therefore, a binary semaphore is not a direct replacement for an ownership-based mutex. It suits permit-transfer or signaling protocols between threads. If you need mutual exclusion with ownership rules, reentrancy, and `Condition`, use `Lock` or `synchronized`.

## 12. release does not require the same thread that acquired

Unlike a lock, `Semaphore.release()` does not require the calling thread to be the thread that previously acquired the permit.

Example:

```java
Semaphore completion = new Semaphore(0);

Thread worker = new Thread(() -> {
    performWork();
    completion.release();
});

worker.start();

// Thread điều phối chờ worker báo hoàn tất.
completion.acquire();
```

The worker thread releases a permit; the coordinator thread acquires the permit. This is a valid signaling protocol.

This property is useful for producer-consumer, completion signals, or transferring rights between threads. However, it also means Semaphore cannot automatically catch wrong-thread releases or extra releases; the application must manage permit counts according to its protocol.

If the goal is merely waiting once for an event to happen, `CountDownLatch` may express intent more clearly. Semaphore fits when a pool of permits needs to be acquired and released repeatedly.

## 13. Semaphore is not reentrant

Semaphore does not track which thread owns a permit. With only one permit:

```java
Semaphore semaphore = new Semaphore(1);

semaphore.acquire();
try {
    semaphore.acquire(); // Thread tự chờ vì permit đã hết.
} finally {
    semaphore.release();
}
```

The second `acquire` call blocks and the thread can never reach `finally` to release the first acquisition. This is a self-deadlock.

If you need a reentrant lock, use `ReentrantLock`. If you need to limit concurrent operations, semaphore remains appropriate; avoid nested acquisitions along the same call path without an explicit permit design.

## 14. Fairness: FIFO at queuing points, not absolute execution order

A fair semaphore favors threads that have waited longer in FIFO order at internal points where `acquire` operations queue up. It reduces the chance that newly arriving threads repeatedly jump ahead of older waiters.

However:

- FIFO permit granting does not guarantee CPU execution order.
- A thread granted a permit may not be scheduled onto a CPU immediately.
- Fairness incurs queue management overhead and can lower throughput.
- Fairness does not apply uniformly to every method.

An important detail: untimed `tryAcquire()` **does not honor the fairness setting**; it may take an available permit even when other waiters are queued. If you want an immediate try that still honors fairness, use a timed overload such as `tryAcquire(0, TimeUnit.SECONDS)`; that overload obeys the fairness policy and can throw `InterruptedException`.

Choose fairness based on latency and starvation requirements, then measure under realistic load. Do not enable fair mode merely assuming it is always faster or strictly fair in absolute terms.

## 15. availablePermits(): observing available permits

`availablePermits()` returns the number of permits currently available at the moment of the call:

```java
int available = semaphore.availablePermits();
System.out.println("available permits = " + available);
```

This is an observational metric, not a reservation. The value can change right after reading because another thread may acquire or release.

Use it for monitoring, logging, or diagnostics; do not use it to decide that a subsequent `acquire` is guaranteed to succeed.

If you need a permit, call `acquire` or `tryAcquire`. Do not check the permit count and assume access has been reserved.

## 16. drainPermits(): reclaiming currently available permits

`drainPermits()` acquires all permits currently available and returns the number of permits taken. Permits currently held by other threads are not revoked.

```java
Semaphore semaphore = new Semaphore(5);

int drained = semaphore.drainPermits();
System.out.println("drained = " + drained);
```

After the operation, available permits drop to 0 as of the drain moment. This method can be useful when temporarily preventing new permits from being granted or implementing a special coordination protocol.

Do not use `drainPermits()` as a general shutdown operation without a clear protocol for threads already holding permits and waiters. Threads still holding permits can release them later, increasing available permits again.

## 17. Semaphore and memory visibility

`Semaphore` provides a memory consistency guarantee: actions in a thread prior to calling `release()` happen before actions following a corresponding successful `acquire()` in another thread.

Example where a producer publishes data and releases, and a consumer acquires before reading:

```java
import java.util.concurrent.Semaphore;

public final class SemaphoreVisibilityDemo {
    private static final class SharedResult {
        String value;
    }

    public static void main(String[] args) {
        final SharedResult result = new SharedResult();
        final Semaphore ready = new Semaphore(0);

        // Producer
        Thread producer = new Thread(() -> {
            result.value = "completed";
            ready.release();
        });

        // Consumer
        Thread consumer = new Thread(() -> {
            try {
                ready.acquire();
                System.out.println(result.value);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
    }
}
```

When the consumer successfully acquires the permit released by the producer, updates prior to `release` are published to the consumer under the memory consistency guarantee.

This is a single-permit signaling example. If there are multiple producers/consumers or multiple updates, clearly design which `release` corresponds to which `acquire` and avoid letting consumers read unpublished state.

Semaphore does not automatically protect all subsequent mutations of an object after publication; further updates still require an appropriate synchronization protocol.

## 18. Concurrency limiting vs. rate limiting

Semaphore limits how many operations are inside a protected region at the same time. It does not limit how many operations may start in one second.

For example:

- 10 permits mean at most 10 concurrent operations holding permits.
- If each operation completes in 1 ms, the system can still process thousands of operations per second.
- If each operation takes 10 seconds, throughput will be lower even with the same 10 permits.

To limit requests over time (for example, 100 requests/second), you need a rate limiter/token bucket or a timed token-issuing mechanism. You can combine a semaphore to bound concurrency and a rate limiter to bound rate.

Do not call a Semaphore a rate limiter if it only counts currently held permits.

## 19. Semaphore is not a thread pool or resource pool

Semaphore only coordinates permit counts. It does not:

- Create or manage threads.
- Store queued tasks like an executor queue.
- Create, borrow, or return connection objects.
- Automatically time out running work.
- Automatically cancel work when a caller times out.

For example, if you need at most 8 database connections, a dedicated connection pool normally manages connection lifecycles, validation, timeouts, and returning connections. A semaphore can add a concurrency limit at another layer, but does not replace a connection pool.

Similarly, `ThreadPoolExecutor` bounds workers and manages a task queue; Semaphore limits how many activities enter a code region. The two mechanisms can be combined when each has a clear responsibility, while avoiding redundant limits that force requests to wait in multiple unnecessary queues.

## 20. Choosing permit counts and avoiding downstream overload

Permit counts should be based on the capacity of the limited resource, not merely on the application's CPU or thread count.

Factors to consider:

- Actual number of available connections.
- Concurrency limits of the remote API.
- Downstream latency and timeouts.
- Number of requests queued at upper layers.
- Average and high-percentile permit hold time.
- Burst load and rejection/fallback capability.

If permits are too large, the semaphore fails to protect downstream. If too small, throughput can suffer and requests wait longer. Measure queueing delay, permit hold time, failed `tryAcquire` count, and timeout rate.

Do not increase permits merely because `availablePermits` hits 0; that can be a sign the system is properly enforcing its resource protection limit.

## 21. Monitoring a semaphore without using metrics as synchronization conditions

Observation methods:

```java
int available = semaphore.availablePermits();
boolean queued = semaphore.hasQueuedThreads();
int waiters = semaphore.getQueueLength();
```

- `availablePermits()`: estimates currently available permits.
- `hasQueuedThreads()`: indicates whether any threads are waiting at the moment of observation.
- `getQueueLength()`: estimates the number of waiting threads.

These are diagnostic indicators, not transactional snapshots. Values can change immediately as other threads acquire, release, or leave the queue.

Application-level gauges/counters you can export:

- Available permits.
- Estimated waiter count.
- Acquire timeout count.
- Permit wait duration.
- Permit hold duration.
- Fast-rejected request count.
- Release count per workflow.

Do not use `getQueueLength()` to make business logic decisions like "if there are no waiters, skip acquire"; call the appropriate `acquire`/`tryAcquire` operation instead.

## 22. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Acquiring and forgetting to release | Permit leak, system gradually runs out of permits | Release in finally |
| Placing acquire inside try with unconditional release | Interrupt before acquire still releases a permit | Acquire successfully before entering try/finally |
| Releasing more permits than acquired per protocol | Permits exceed intended limit | Manage logical ownership and test error paths |
| Checking availablePermits before acquiring | Check-then-act race | Use tryAcquire directly |
| Assuming binary semaphore is an ownership mutex | Another thread can release | Use Lock when ownership is needed |
| Assuming semaphore is reentrant | Thread can block itself on second acquire | Avoid nested acquires or use ReentrantLock |
| Using semaphore for rate limiting | Does not limit requests per second | Use a token bucket/rate limiter |
| Assuming semaphore manages connections/threads | Does not manage resource lifecycles | Use dedicated pools/executors |
| Ignoring InterruptedException | Workers are hard to shut down | Propagate or restore interrupt |
| Enabling fairness and assuming strict FIFO | Confusing permit granting with scheduling | Understand fairness at queuing points |
| Using untimed tryAcquire() expecting fairness | Can jump ahead of queued waiters | Use timed acquire if fairness must be honored |
| Draining permits without managing waiters/holders | Workflow can stall or permits come back later | Build an explicit coordination protocol |

## 23. Practice exercises

**Context:** An API gateway allows at most 10 concurrent requests to a reporting service. Requests that cannot obtain a permit within 300 ms must return an overload error.

### Exercise A — Concurrency limiting

1. Create a Semaphore with 10 permits.
2. Have multiple threads invoke simulated work taking 1 second.
3. Acquire before the work and release in `finally`.
4. Record the maximum concurrent tasks observed.
5. Verify it never exceeds 10 when all code paths follow the permit protocol.

### Exercise B — Timeout and interrupt

1. Use `tryAcquire(300, TimeUnit.MILLISECONDS)`.
2. On timeout, return a busy result.
3. Interrupt a thread waiting for a permit.
4. Verify `acquire` does not take a permit when throwing `InterruptedException`.
5. Ensure the interrupt status is propagated or restored at the appropriate layer.

### Exercise C — Fair and non-fair

1. Create two semaphores with the same permit count but different fairness settings.
2. Start multiple waiters in a deterministic order.
3. Use timed acquire and record when permits are granted.
4. Compare grant order, throughput, and latency.
5. Try untimed `tryAcquire()` while waiters exist to observe barging; compare with `tryAcquire(0, TimeUnit.SECONDS)` in fair mode.

### Exercise D — Binary semaphore and ownership

1. Create a single-permit semaphore.
2. Thread A acquires.
3. Thread B releases.
4. Explain why this is valid under Semaphore semantics yet differs from mutex ownership.
5. Compare with `ReentrantLock`.

### Exercise E — Concurrency limit vs. rate limit

1. Create 5 permits and run very short tasks.
2. Count completed requests per second.
3. Observe throughput can exceed 5 requests/second despite only 5 permits.
4. Design an additional token bucket or rate limiter.
5. Explain how the two limits can be combined.

**Completion criteria:** accurately explain permit lifecycle, ensure balanced acquire/release, distinguish semaphore from mutex and rate limiter, handle timeouts/interrupts/fairness, and size permit counts based on resource capacity.

## 24. Key takeaways

- Semaphore holds a permit count; `acquire` takes permits and `release` returns permits.
- Use `try/finally` to guarantee release after a successful acquire.
- Place `acquire` before `try/finally` so no permit is released when `acquire` is interrupted.
- `acquire(n)` requires all n permits; `release(n)` returns n permits.
- `tryAcquire` does not wait; timed `tryAcquire` bounds waiting time and can be interrupted.
- Semaphore has no thread ownership; a different thread can release a permit acquired by another thread.
- A binary semaphore is not quite a mutex; Semaphore is not reentrant.
- Fair mode favors waiters at queuing points but does not guarantee CPU execution order; untimed `tryAcquire` does not honor fairness.
- `availablePermits` and queue-length getters are for observation only, not substitutes for atomic acquisition.
- `release` before `acquire` establishes memory visibility under Semaphore's memory consistency guarantee.
- Semaphore limits concurrency, not requests per second; use a rate limiter for rate control.
- Semaphore does not manage threads, task queues, or connection lifecycles; combine with executors/resource pools as needed.
- Permit leaks reduce forward progress; extra releases inflate access beyond intended limits.

### Standard references

- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — java.util.concurrent package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Java Language Specification — Section 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
