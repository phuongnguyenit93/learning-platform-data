# acquire, tryAcquire, release, and Permit Balancing

## 1. Semaphore manages access rights via permits

In multithreaded applications, some resources only allow a certain number of concurrent operations. For example:

- An HTTP client should have at most 30 in-flight requests to a service.
- A group of workers may use at most 8 database connections at once.
- An image processor runs only 4 heavy tasks concurrently to keep CPU and memory stable.
- An external service limits the number of active sessions.

`Semaphore` represents that limit with a number of **permits**. A thread needing the resource must obtain a permit before using it; when done, it returns the permit. Semaphore allows at most the configured limit of operations holding acquired permits at the same time.

Unlike an ordinary lock, a semaphore can issue multiple permits and does not bind the right to release to the exact thread that acquired. Therefore, it fits limiting concurrent activities or representing a count of available resources.

Semaphore was introduced in Java 5 in `java.util.concurrent` and remains a standard API applied in modern Java. This lesson focuses on the three core operations `acquire()`, `tryAcquire()`, and `release()`, along with keeping permits balanced across all execution paths.

After this lesson, you can:

1. Explain permits and how a semaphore controls concurrency.
2. Use `acquire()`, `tryAcquire()`, `tryAcquire(timeout, unit)`, and `release()`.
3. Ensure permits are returned when tasks succeed or throw exceptions.
4. Understand the difference between fairness and barging.
5. Acquire or release multiple permits for weighted resources.
6. Manage permits when work moves across threads or completes asynchronously.
7. Distinguish semaphores from locks, blocking queues, and rate limiters.
8. Identify permit leaks, over-releases, starvation, and deadlocks caused by nested acquisitions.

## 2. Permit model and concurrency limits

A semaphore is created with an initial permit count:

```java
import java.util.concurrent.Semaphore;

Semaphore semaphore = new Semaphore(3);
```

Suppose the semaphore has 3 permits:

- Three threads can acquire successfully and enter the protected work region together.
- A fourth thread calling `acquire()` waits until a permit is released.
- When one thread releases a permit, a waiting thread can proceed.

Simple model:

```text
Tổng permit: 3

Thread A acquire -> còn 2 permit
Thread B acquire -> còn 1 permit
Thread C acquire -> còn 0 permit
Thread D acquire -> phải chờ

Thread B hoàn tất và release -> có 1 permit
Thread D có thể acquire -> còn 0 permit
```

If a semaphore is used solely to limit one resource type and every acquisition is balanced by a corresponding release, you can picture:

```text
permit khả dụng + permit đang được giữ = tổng sức chứa
```

This is a useful accounting invariant during code reviews. It assumes no independent permit-modifying operations like drain/reduce and no extra releases.

### 2.1. Counting semaphore and binary semaphore

- **Counting semaphore:** has multiple permits, such as `new Semaphore(10)` to limit at most 10 concurrent operations.
- **Binary semaphore:** has one permit, such as `new Semaphore(1)` to allow only one operation through at a time.

A binary semaphore can be used as a simple exclusion mechanism, though it is not completely equivalent to `ReentrantLock`:

- Semaphore does not track which thread owns the permit.
- Another thread can call `release`.
- Semaphore is not reentrant; the same thread acquiring the single permit again can block itself.
- Lock provides ownership, reentrancy, and capabilities such as `Condition`.

If the goal is protecting a critical section with thread ownership, `Lock` or `synchronized` usually expresses intent more accurately.

## 3. acquire(): waiting until a permit is obtained

`acquire()` obtains one permit. If no permit is available, the thread waits until one is released or the thread is interrupted.

```java
import java.util.concurrent.Semaphore;

Semaphore semaphore = new Semaphore(2);

semaphore.acquire();
try {
    accessLimitedResource();
} finally {
    semaphore.release();
}
```

`acquire()` is interruptible and declares `InterruptedException`. The caller must choose an interruption policy: propagate the exception, stop the task, or restore the interrupt status if it cannot propagate.

Example of a method propagating the exception:

```java
void process() throws InterruptedException {
    semaphore.acquire();
    try {
        doWork();
    } finally {
        semaphore.release();
    }
}
```

If checked exceptions cannot be declared, restore the interrupt status and exit:

```java
void processSafely() {
    boolean acquired = false;

    try {
        semaphore.acquire();
        acquired = true;
        doWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        if (acquired) {
            semaphore.release();
        }
    }
}
```

The `acquired` flag ensures `release` runs only when `acquire` actually succeeded. With the pattern placing `acquire()` before `try` as in the first example, execution enters `try` only after `acquire` returns normally.

### 3.1. acquireUninterruptibly()

`acquireUninterruptibly()` waits to obtain a permit without ending the wait solely because the thread is interrupted. If the thread is interrupted while waiting, it keeps waiting; the interrupt status is preserved when the method finishes.

Use it only when the task contract requires acquiring the permit and there is no appropriate way to cancel the wait. In request-handling services or deadline-driven shutdowns, interruptible operations make lifecycle coordination easier.

## 4. release(): returning the permit

`release()` returns one permit to the semaphore. If threads are waiting, one thread may be awakened to acquire that permit.

```java
semaphore.acquire();
try {
    callExternalService();
} finally {
    semaphore.release();
}
```

Place `release` in `finally` to ensure the permit is returned if the work throws an exception. If you forget to release, the permit stays held forever; after enough leaks, the semaphore runs out of permits and new threads can wait indefinitely.

### 4.1. Semaphore does not verify whether the releasing thread ever acquired

This is a key difference from `ReentrantLock`. Semaphore does not bind permits to specific threads. Any thread holding a reference to the semaphore can call `release()`.

This is useful when one thread receives work while another thread completes it and returns the permit, such as an asynchronous request completion callback. However, it also means the semaphore cannot automatically detect mistaken or duplicate releases.

Bug example:

```java
Semaphore semaphore = new Semaphore(1);

semaphore.acquire();
semaphore.release();
semaphore.release(); // Release thừa: số permit tăng lên 2.
```

An extra release unintentionally relaxes the original concurrency limit. If the semaphore represents at most one connection, the extra permit can let two callers simultaneously believe they are allowed to use a single resource.

### 4.2. Balancing permits is the application's responsibility

When using a semaphore to limit resources, clearly define:

- Which code path acquires the permit.
- Which event ends the resource usage period.
- Which component is responsible for releasing.
- Whether cancellation or timeout returns the permit.
- Whether callbacks can run more than once.
- Whether any exception branch skips release.

There should be one place responsible for releasing, guaranteed to run exactly once. With asynchronous APIs, an atomic completion state can prevent duplicate completion callbacks.

## 5. Standard pattern: if acquire succeeds, release exactly once

An easy-to-review pattern enters `try/finally` only after acquisition succeeds:

```java
Result execute(Semaphore semaphore) throws InterruptedException {
    semaphore.acquire();
    try {
        return performOperation();
    } finally {
        semaphore.release();
    }
}
```

If using `tryAcquire()`, check the boolean first:

```java
if (!semaphore.tryAcquire()) {
    return fallback();
}

try {
    return performOperation();
} finally {
    semaphore.release();
}
```

Do not write an unconditional release when acquisition might fail:

```java
try {
    if (!semaphore.tryAcquire()) {
        return fallback();
    }
    performOperation();
} finally {
    semaphore.release(); // Sai: vẫn chạy khi tryAcquire trả false.
}
```

This wrong pattern can create extra permits and break the concurrency limit.

### 5.1. Separating acquisition from permit usage

When code has multiple return or exception branches, keep the permit ownership region explicit. A boolean `acquired` variable helps when acquisition happens inside `try`:

```java
boolean acquired = false;

try {
    acquired = semaphore.tryAcquire(200, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return fallback();
    }

    return performOperation();
} finally {
    if (acquired) {
        semaphore.release();
    }
}
```

No flag is needed if code structure already guarantees every entry into `try` happens after a successful acquire. The goal is avoiding both permit leaks and over-releases.

## 6. tryAcquire(): try immediately without waiting

`tryAcquire()` attempts to take one permit at the moment of the call:

- Returns `true` if a permit was obtained.
- Returns `false` if no permit is currently available.
- Does not wait for a permit to be released.

Example:

```java
if (!semaphore.tryAcquire()) {
    return Response.busy();
}

try {
    return processRequest();
} finally {
    semaphore.release();
}
```

This fits when the caller has a clear fallback: returning a busy status, skipping a duplicate run, enqueueing the request elsewhere, or taking an alternative path.

`false` is not necessarily a system error. It only indicates this attempt did not obtain a permit; another thread may release one right afterward.

### 6.1. tryAcquire does not mean the work runs fast

`tryAcquire()` does not wait for a permit. However, once a permit is obtained, the work itself may run long or block on I/O, another lock, or an external service. If the entire operation needs a time limit, manage an explicit deadline separately.

### 6.2. tryAcquire(0, unit) differs from tryAcquire()

The timed overload with zero timeout can still throw `InterruptedException` and honors the semaphore's fairness policy. By contrast, `tryAcquire()` does not enter the fairness queue and can take a permit even if other threads are already waiting.

Therefore, when you need a non-waiting attempt that still honors fairness and observes interrupts, you can use:

```java
boolean acquired =
        semaphore.tryAcquire(0, TimeUnit.SECONDS);
```

This difference matters when the semaphore is created in fair mode.

## 7. tryAcquire(timeout, unit): bounded waiting

Timed `tryAcquire` waits up to a duration to obtain a permit:

```java
boolean acquired =
        semaphore.tryAcquire(300, TimeUnit.MILLISECONDS);

if (!acquired) {
    return fallback();
}

try {
    return callDownstream();
} finally {
    semaphore.release();
}
```

The method:

- Returns `true` if enough permits were obtained within the deadline.
- Returns `false` if time expired before obtaining them.
- Throws `InterruptedException` if the thread is interrupted while waiting.

The timeout limits only the **permit wait time**, not the execution time of `callDownstream()` after acquisition.

### 7.1. Using a shared deadline across multiple steps

If a request has a 500 ms deadline and must wait for a semaphore before calling a service, do not use a 500 ms timeout and then continue subsequent steps without accounting for elapsed time.

Use `System.nanoTime()` to build a monotonic deadline:

```java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(500);

long remaining = deadline - System.nanoTime();
if (remaining <= 0
        || !semaphore.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    return fallback();
}

try {
    return callDownstreamWithDeadline(deadline);
} finally {
    semaphore.release();
}
```

`nanoTime()` is suited for measuring elapsed time. Do not use `currentTimeMillis()` for elapsed-time deadlines because the wall clock can be adjusted.

## 8. Fairness: permit grant order for waiting threads

A semaphore can be created with a fair policy:

```java
Semaphore fairSemaphore = new Semaphore(5, true);
Semaphore nonFairSemaphore = new Semaphore(5, false);
```

- A fair semaphore favors waiting threads in FIFO order at internal queuing points.
- A non-fair semaphore can let newly arriving threads take permits ahead of waiting threads.
- Fairness can reduce contention starvation, though it typically has coordination and throughput costs.
- Fairness does not guarantee a thread is scheduled onto the CPU immediately after receiving a permit.

One important detail: `tryAcquire()` does not honor the fairness setting. It can barge, taking a newly released permit even when threads are queued. Timed `tryAcquire` overloads, including zero timeout, honor the fairness policy.

### 8.1. Fairness is not work completion order

FIFO here applies to contention order for acquiring permits. It does not guarantee that a thread granted a permit earlier finishes its work earlier, since processing time and CPU scheduling vary.

If business logic requires FIFO processing order, use a queue or an appropriate scheduling mechanism; do not infer completion order from a fair semaphore.

### 8.2. When to enable fairness?

Use a fair semaphore when waiting order and reducing the risk of starving a thread matter more than peak throughput. Use non-fair when throughput is prioritized and strict FIFO wait order is unnecessary.

Measure under a representative workload. Fairness does not fix permit leaks, over-releases, slow downstreams, or holding permits too long.

## 9. Acquiring and releasing multiple permits

Semaphore supports multi-permit operations:

- `acquire(n)` waits until n permits are available and acquires all of them.
- `tryAcquire(n)` tries to acquire all n permits immediately.
- `tryAcquire(n, timeout, unit)` waits up to the deadline to acquire all n permits.
- `release(n)` returns n permits.

Weighted resource example:

```java
Semaphore capacity = new Semaphore(10);

int required = 3;
capacity.acquire(required);
try {
    processBatchOfThreeUnits();
} finally {
    capacity.release(required);
}
```

If a batch requires three capacity units, acquire three permits before running. Avoid acquiring one permit at a time and holding partial permits while waiting for the rest whenever possible; that can cause hold-and-wait and reduce progress.

### 9.1. Multi-permit acquire is all-or-nothing, not partial

If you call `acquire(3)`, the operation completes only when all three permits are obtained. It does not return after taking one or two permits.

Similarly, `tryAcquire(3)` returns false if all three cannot be taken. There is no partial success state where the caller has to guess how many permits were taken.

### 9.2. Balancing the exact quantity

If acquiring three permits succeeds, the completion path must release three permits exactly once. Releasing one permit leaks two permits; releasing four permits creates an extra permit beyond the original capacity.

You can store the acquired permit count in a final variable or scope object to avoid mismatches between requested and actual counts.

## 10. Semaphore does not bind ownership to threads

Unlike `ReentrantLock`, a semaphore does not check which thread holds permits. One thread can acquire, and later another thread can release.

Valid example in an asynchronous protocol:

```java
Semaphore inFlight = new Semaphore(20);

void submitAsync(Request request) {
    if (!inFlight.tryAcquire()) {
        reject(request);
        return;
    }

    try {
        client.sendAsync(request)
                .whenComplete((response, failure) -> {
                    try {
                        completeRequest(request, response, failure);
                    } finally {
                        inFlight.release();
                    }
                });
    } catch (RuntimeException submissionFailure) {
        inFlight.release();
        throw submissionFailure;
    }
}
```

The request-receiving thread acquires the permit; the callback may execute on another thread and release when the request completes. This is valid with a semaphore.

However, the example must ensure the callback completes only once per the API contract. If both the callback and the submission error branch release for one request, the permit will be returned twice. Real designs should have a single owner for completion and release, even when cancellation or timeout races with the callback.

### 10.1. Semaphore is not a reentrant lock

With a single-permit semaphore, if the same thread acquires and then acquires again without releasing the first one, the thread waits like any other thread. Semaphore has no concept of reentrancy.

If code has nested calls, avoid repeatedly acquiring the same semaphore without an explicit permit budget.

## 11. Memory consistency: release publishes data to a subsequent acquire

Semaphore does more than count permits. Its API also specifies a memory consistency effect:

> Actions in a thread prior to calling `release()` happen-before actions following a successful `acquire()` by another thread.

This allows using release/acquire as a synchronization edge when transferring state between threads.

Example:

```java
final class ResultBox {
    int value;
}

Semaphore ready = new Semaphore(0);
ResultBox result = new ResultBox();

// Producer
result.value = 42;
ready.release();

// Consumer
ready.acquire();
System.out.println(result.value); // 42
```

The producer writes `value` before releasing. The consumer successfully acquires afterward, so the read after acquire sees the write published under the happens-before relationship.

In this example, the semaphore starts with zero permits. The producer releases one permit to signal the result is ready; the consumer acquires the permit before reading.

### 11.1. Publication does not make mutable objects thread-safe

The release/acquire edge publishes actions that happened prior to `release`. If the producer keeps modifying `result.value` after `release` while the consumer reads it, those later writes are not protected by the initial publication edge.

Transfer complete state before `release`, use immutable messages, or synchronize separately for any subsequent updates.

### 11.2. Permits and data must follow the same protocol

If a semaphore is only used to limit concurrency, do not assume each permit represents a specific object or message. Semaphore stores no payload and does not tie permits to specific threads or resources.

If you need to exchange messages, use a queue. A semaphore can coordinate counts or signals, whereas a queue expresses data and ordering more clearly.

## 12. Semaphore, Lock, BlockingQueue, and rate limiters

These abstractions solve different problems:

| Abstraction | Managed resource | Primary behavior |
| --- | --- | --- |
| Semaphore | Permit/capacity count | Limits concurrent operations; can acquire multiple permits |
| ReentrantLock | Critical section ownership | One thread owns the lock, with ownership unlock, reentrancy, and Condition |
| BlockingQueue | Queued items waiting for processing | Exchanges data; can block when queue is empty or full |
| Rate limiter | Event rate over time | Limits call count within a time window |

Semaphore limits **concurrency**, not **rate** directly. For example, a semaphore of 10 allows at most 10 concurrent running requests; if each request finishes very quickly, the system can still send thousands of requests in one second.

If you need a quota of 100 requests per minute, you need a rate limiter or an appropriate time-window counter/token bucket. Do not use a semaphore as a rate limiter just because both involve a limit number.

### 12.1. Combining Semaphore and BlockingQueue

A system can use a queue to hold work and a semaphore to bound downstream resources. However, clearly define who waits in the queue, who holds permits, and when permits are released. Do not acquire a permit and then sit long in a queue if the permit's goal is limiting actively executing requests.

### 12.2. When is a semaphore unnecessary?

If only a single counter variable needs atomic increment/decrement, use an atomic scalar. If you need to protect multiple fields sharing an invariant, use a lock. If you need to pass data between producer and consumer, use a queue. Semaphore fits when the number of concurrent access rights is the central concept.

## 13. Permit leaks, over-releases, and failure paths

The two most common bugs are:

- **Permit leak:** acquisition succeeds, but release is missed on an exception, return, cancellation, or timeout branch.
- **Over-release:** releasing more times than permits were acquired, inflating capacity unintentionally.

Permit leak example:

```java
semaphore.acquire();
validateRequest(); // Ném exception.
performWork();
semaphore.release(); // Không chạy nếu validateRequest ném exception.
```

Fix with `finally`:

```java
semaphore.acquire();
try {
    validateRequest();
    performWork();
} finally {
    semaphore.release();
}
```

Over-release example from releasing in both callback and catch:

```java
semaphore.acquire();
try {
    submitAsync(() -> semaphore.release());
} catch (RuntimeException failure) {
    semaphore.release();
    throw failure;
}
```

If `submitAsync` already registered the callback and then still throws an exception, both callback and catch may release. The API contract and submission state must be designed so only one side completes the permit.

### 13.1. Using completion state to guarantee single release

When callbacks can race with cancellation and completion, an `AtomicBoolean` can act as a completion gate:

```java
AtomicBoolean released = new AtomicBoolean();

Runnable releaseOnce = () -> {
    if (released.compareAndSet(false, true)) {
        semaphore.release();
    }
};
```

Every completion path calls `releaseOnce.run()`. Only one path wins the CAS and returns the permit. This mechanism works only if `released` belongs to exactly one acquisition/request and is shared across all relevant completion paths.

Never reuse the same flag across multiple independent requests.

## 14. Deadlock and starvation when coordinating permits

A semaphore can participate in a deadlock if a thread holds one permit while waiting for another permit or another resource.

Example where semaphores A and B each have one permit:

```text
Thread 1: acquire A -> chờ B
Thread 2: acquire B -> chờ A
```

Both hold one permit and wait for the permit held by the other thread. Resource ordering rules, acquiring all needed permits upfront, or timed acquisition can reduce this risk.

Guidelines:

- Avoid acquiring multiple semaphores in reverse orders.
- Do not hold permits while waiting on I/O or a Future if permits are meant to bound active execution.
- Do not acquire a permit and wait on a queue that can only be drained by threads that also need that permit.
- If multiple permit types must be acquired, define a global ordering.
- Use timeouts/deadlines and fallbacks when enough permits cannot be obtained.
- Do not retry continuously without backoff.

A fair semaphore reduces certain forms of starvation caused by permit granting order, but does not guarantee every thread finishes; threads can still be delayed by CPU, I/O, or other resources.

## 15. Observing and operating semaphores

Common observation methods:

- `availablePermits()` returns the currently available permit count.
- `hasQueuedThreads()` indicates whether threads are waiting.
- `getQueueLength()` returns an estimate of waiting threads.
- `isFair()` indicates whether the semaphore is configured as fair.

Queue and permit values are point-in-time observations, not locks for check-then-act decisions. State can change right after reading.

Useful production metrics:

- Successful acquisitions count.
- Failed `tryAcquire` count.
- Permit wait duration.
- Permit hold duration.
- In-flight request count.
- Wait timeout or interrupt count.
- Cancellation and completion count.
- Available permits over time.

If `availablePermits()` is frequently zero and the wait queue grows, downstream may be slow or the concurrency limit too low. If permits grow beyond expected capacity, investigate over-releases or unbalanced lifecycles.

### 15.1. Do not use availablePermits to check then acquire

Wrong pattern:

```java
if (semaphore.availablePermits() > 0) {
    semaphore.acquire();
}
```

Between the check and acquire, another thread can take the last permit. Call `tryAcquire()` directly to try immediately or `acquire()` to wait.

## 16. Self-assessment exercises

### Exercise 1. Three-permit semaphore

Three threads have already acquired all three permits. A fourth thread calls `acquire()`. What happens?

**Answer:** The fourth thread waits until a permit is released or it is interrupted.

### Exercise 2. tryAcquire

The semaphore has no permits left. What does `tryAcquire()` return, and does it wait?

**Answer:** Returns false immediately without waiting.

### Exercise 3. Permit leak

A method acquires a permit and then calls a function that may throw an exception. Why must `release` be in `finally`?

**Answer:** If an exception exits before `release`, the permit stays held forever. `finally` ensures the permit is returned when the stack leaves the usage block after a successful acquire.

### Exercise 4. Over-release

A semaphore starts with one permit. A thread acquires and then releases twice. What can the permit count become?

**Answer:** It can become two. Semaphore does not tie ownership to threads and does not automatically detect extra releases; the application must balance permits.

### Exercise 5. Another thread releasing

Thread A acquires a permit, and a callback runs on thread B and releases it. Is this valid?

**Answer:** Yes. Semaphore has no thread ownership. However, the callback and all error/cancellation branches must ensure releasing happens exactly once.

### Exercise 6. Fairness and tryAcquire

A semaphore is created with `fair = true`. A new thread calls `tryAcquire()` right when a permit is released while another thread is waiting. Can the new thread take the permit?

**Answer:** Yes. `tryAcquire()` does not honor fairness and can barge. Timed `tryAcquire`, including zero timeout, honors the fairness policy.

### Exercise 7. Multiple permits

A batch needs three resource units. Can `acquire(3)` succeed after obtaining only one permit?

**Answer:** No. The operation waits until all three permits are obtained; it does not complete partially.

### Exercise 8. Concurrency vs. rate

Does a semaphore with 10 permits guarantee sending at most 100 requests per minute?

**Answer:** No. It only limits at most 10 requests holding permits simultaneously. Time-based rate requires a rate limiter or time-window quota mechanism.

### Exercise 9. Memory consistency

A producer writes data and then releases; a consumer successfully acquires and then reads. Which memory relationship applies?

**Answer:** Actions before `release` happen-before actions after a successful `acquire` in another thread. Updates subsequent to `release` still require separate synchronization.

## 17. Production permit-balancing checklist

1. What exact resource or limit does a permit represent?
2. Does the initial permit count match actual capacity?
3. Does every successful acquire path have exactly one release path?
4. Is release inside `finally` or a single completion handler?
5. Are exceptions, timeouts, interrupts, and cancellations handled?
6. If callbacks run on another thread, are ownership and release-once clear?
7. Is there a risk of both callback and catch releasing?
8. Are multiple permits acquired? Do acquire/release counts match?
9. Are there nested acquisitions or permits held while waiting on other resources?
10. Is fairness needed for latency/starvation requirements?
11. Is semaphore concurrency limiting being confused with rate limiting?
12. Is `availablePermits()` being used for check-then-act?
13. Are there metrics for wait time, hold time, timeouts, rejections, and in-flight count?
14. Are over-releases, permit leaks, and cancellation races tested?

## 18. References

- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): acquire, tryAcquire, release, fairness, multiple permits, and memory consistency.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): comparing lock ownership and semantics.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): item exchange and backpressure.
- [Java SE 25 API — AtomicBoolean](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): coordinating completion/release-once state.
- [Java SE 25 API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): representing timeouts and time units.
- [Java SE 25 API — java.util.concurrent package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): concurrency abstractions and memory consistency effects.

**Takeaway:** Semaphore manages available permit counts. When acquisition succeeds, the application must ensure releasing the exact count exactly once, even upon exceptions, cancellations, or callbacks running on another thread. `tryAcquire()` tries immediately; timed `tryAcquire()` limits wait duration; fairness adjusts contention order. Semaphore limits concurrent operations, does not limit time-based rate on its own, and provides no transactions for business state.
