# Semaphore Fairness Policies

## 1. Context and objectives

`Semaphore` is a synchronizer in `java.util.concurrent` used to manage a finite number of permits. A thread must obtain enough permits before entering a restricted section of work; when finished, it returns the permits so another thread can proceed.

Java 5 introduced `Semaphore` with selectable fairness policies. When fairness is enabled, threads waiting to acquire permits are served in FIFO order at the semaphore's internal queuing points. When fairness is disabled, a newly arriving thread can acquire a permit ahead of already-waiting threads.

This policy is useful when limiting concurrent requests, connections, or workers accessing a service or resource with fixed slots. However, fairness adds coordination overhead and does not guarantee strict absolute start or completion order for all work.

After this lesson, you can:

- Create fair and non-fair semaphores.
- Understand where FIFO applies to permit-granting order and what its limits are.
- Recognize barging behavior when using untimed `tryAcquire()`.
- Weigh throughput, latency, and starvation risks when choosing fairness.
- Distinguish semaphores from mutexes/locks regarding ownership and reentrancy.
- Manage permits, interrupts, and memory visibility properly.

## 2. How does Semaphore manage permits?

A semaphore maintains the number of permits available to grant. With a three-permit semaphore:

~~~text
Semaphore(3)

Permit:  [1] [2] [3]

Thread A acquire() -> lấy 1 permit -> tiếp tục
Thread B acquire() -> lấy 1 permit -> tiếp tục
Thread C acquire() -> lấy 1 permit -> tiếp tục
Thread D acquire() -> chưa có permit -> phải chờ

Một thread release() -> trả 1 permit
Thread D có thể được cấp permit và tiếp tục
~~~

Main operations:

| Method | Behavior |
| --- | --- |
| `acquire()` | Takes one permit; waits if unavailable and can be interrupted. |
| `acquire(int permits)` | Waits until the requested number of permits is obtained. |
| `release()` | Returns one permit, increasing available permits and potentially waking a waiter. |
| `release(int permits)` | Returns multiple permits. |
| `tryAcquire()` | Attempts to acquire immediately; returns `false` if no permit is available. |
| `tryAcquire(timeout, unit)` | Waits up to the specified time; returns `false` if expired. |
| `availablePermits()` | Observes the current number of permits at the moment of the call. |

Creating a semaphore:

~~~java
import java.util.concurrent.Semaphore;

Semaphore slots = new Semaphore(3);
Semaphore fairSlots = new Semaphore(3, true);
~~~

The second constructor parameter is `fair`:

- `false`: non-fair mode, which is also the default for the single-argument permit constructor.
- `true`: fair mode, favoring waiting threads in FIFO order at the queuing point of acquire operations.

## 3. What does fairness guarantee?

With a fair semaphore, threads calling acquire operations are selected to receive permits in FIFO order at the internal points where operations enter the queue. A thread that began waiting earlier is generally considered before a thread arriving later.

Suppose a single permit is currently held:

~~~text
Permit hiện tại: 0

Thread A gọi acquire() -> chờ trước
Thread B gọi acquire() -> chờ sau
Thread C gọi acquire() -> chờ cuối

Khi có release():
Fair semaphore: ưu tiên A, rồi B, rồi C
Non-fair semaphore: luồng đến sau có thể giành permit trước
~~~

This is waiter service order, not a guarantee that:

- The thread that called the method first always reaches the internal queuing point first.
- A thread granted a permit will immediately run on a CPU.
- That thread's work will complete before other threads.
- All activities across the application obey the same FIFO order.

Two threads can call `acquire()` in order A then B, yet B reaches the internal queuing point before A due to scheduling differences. Fairness is based on ordering at that synchronization point.

When a semaphore has multiple permits, multiple waiters can be granted permits and run concurrently. FIFO determines the order in which waiters are considered for permits; it does not turn the semaphore into a sequential processing queue.

## 4. Creating fair and non-fair semaphores

Example limiting at most four concurrent requests:

~~~java
import java.util.concurrent.Semaphore;

public class RequestGate {
    private final Semaphore permits;

    public RequestGate(boolean fair) {
        permits = new Semaphore(4, fair);
    }

    public void handleRequest() throws InterruptedException {
        permits.acquire();
        try {
            callRemoteService();
        } finally {
            permits.release();
        }
    }

    private void callRemoteService() {
        // Xử lý request.
    }
}
~~~

When creating `RequestGate(true)`, waiting requests are granted slots under the semaphore's FIFO policy. With `RequestGate(false)`, the system can let a newly arriving thread take a permit if it wins the race ahead of an older waiter.

Fairness is especially worth considering when:

- Many threads wait for long periods and you need to reduce the risk of starving a waiter.
- Wait times across requests need to be more predictable.
- Tasks have equal priority and new arrivals should not repeatedly cut ahead.

If peak throughput is prioritized and starvation is not a practical issue, a non-fair semaphore may fit better.

## 5. Barging: untimed tryAcquire bypasses fairness

An important detail in the API contract: untimed `tryAcquire()` does not follow the fairness policy. If a permit is available, the call can take it even if other threads are waiting in the queue.

A newly arriving thread taking a permit ahead of older waiters is called **barging**:

~~~text
Fair Semaphore, một permit vừa được release

Thread A: đã chờ acquire() từ trước
Thread B: vừa gọi tryAcquire()

tryAcquire() không timeout có thể lấy permit trước A.
~~~

If you need a non-waiting attempt that still honors fairness, use the zero-timeout overload:

~~~java
boolean acquired = semaphore.tryAcquire(
        0,
        java.util.concurrent.TimeUnit.SECONDS);
~~~

The timed overload honors the fairness policy, even with a timeout of 0. It can throw `InterruptedException`, so the caller must handle interruption.

Comparison:

| Call | Waits? | Honors fairness? |
| --- | --- | --- |
| `tryAcquire()` | No | No; can barge. |
| `tryAcquire(0, unit)` | Does not wait beyond 0 duration | Yes; still checks fairness ordering. |
| `tryAcquire(timeout, unit)` | Waits up to timeout | Yes. |
| `acquire()` | Waits until obtained or interrupted | Yes. |

Do not use `tryAcquire()` in a background path if the system's goal is ensuring older waiters get priority. A single call can break the FIFO expectation you enabled fairness to achieve.

## 6. Fairness and throughput

Fairness requires weighing both benefits and costs:

| Criterion | Fair semaphore | Non-fair semaphore |
| --- | --- | --- |
| Waiter order | FIFO preference at acquire queuing points. | No FIFO guarantee; can barge. |
| Starvation risk | Reduces risk of a waiter being repeatedly bypassed. | Can be higher under prolonged contention. |
| Throughput | May be lower due to queue coordination. | Often has opportunity for higher throughput. |
| Wait latency | More predictable ordering, though no deadline guarantee. | Can fluctuate; older waiters may wait longer. |
| Best suited for | Fairness and relatively consistent wait times matter. | Throughput prioritized and strict ordering not required. |

You cannot conclude that fair is always better or non-fair is always faster across every workload. Permit hold time, waiter count, CPU count, critical section cost, and scheduler behavior all affect results.

Measure metrics such as throughput, p95/p99 wait time, long-lived waiters, and permit hold time. If fairness is enabled while each critical section takes only a few nanoseconds or microseconds, queue coordination cost may outweigh its benefits.

### 6.1. Head-of-line blocking when requesting multiple permits

FIFO fairness can reduce permit utilization in one situation: the waiter at the head of the queue requests more permits than are currently free, while a waiter behind it only needs one permit.

Example:

~~~text
Semaphore còn 2 permit

Thread A đứng đầu, acquire(3) -> chưa đủ permit nên tiếp tục chờ
Thread B đứng sau, acquire(1) -> có thể dùng 1 permit đang rảnh

Fair mode giữ thứ tự A trước B -> B phải chờ A
~~~

This is head-of-line blocking: a large request at the front of the queue delays smaller requests behind it even though some of them could currently be served. Non-fair mode may let B acquire a permit first, trading off FIFO ordering guarantees. If workloads frequently request varying permit counts, consider separating resource pools, normalizing request sizes, or picking a policy aligned with priority and throughput goals.

## 7. Semaphore is not a mutex

A semaphore can limit the number of threads entering a work region, but it has no ownership semantics like `ReentrantLock`:

- Thread A can call `acquire()`.
- Thread B can still call `release()` to return a permit.
- The API does not record a permit as owned by thread A.
- Semaphore is not automatically reentrant; acquiring another permit can make the same thread wait on itself if no permits remain.

Example:

~~~java
Semaphore semaphore = new Semaphore(1);

semaphore.acquire(); // Thread A lấy permit
// Một thread khác có thể gọi:
semaphore.release(); // Thread B trả permit
~~~

Being able to release from another thread is useful in some producer-consumer or signaling protocols, though it also makes permit-counting bugs easier. If you need a mutex where only the owner may unlock and reentrancy is supported, use `synchronized` or `ReentrantLock`.

Semaphore does not protect data by itself. It only manages permits; all shared operations must still follow an appropriate synchronization protocol.

## 8. Managing permits accurately

A common bug is releasing more times than permits were acquired. Semaphore does not know which thread owns permits and does not block over-releases automatically:

~~~java
Semaphore semaphore = new Semaphore(2);
semaphore.release(); // Tăng permit khả dụng lên 3
~~~

If permits represent resource slots, over-releasing can allow concurrent operations to exceed the design limit. Clearly specify who is responsible for returning permits and ensure every successful acquire has the exact matching release.

Safe pattern:

~~~java
semaphore.acquire();
try {
    useResource();
} finally {
    semaphore.release();
}
~~~

If using `tryAcquire`, release only when the result is `true`:

~~~java
if (!semaphore.tryAcquire()) {
    return;
}
try {
    useResource();
} finally {
    semaphore.release();
}
~~~

Do not write `release()` in `finally` if acquisition has not succeeded. With `acquire(int n)`, release the exact number of permits acquired; multi-permit acquisition returns only after taking the entire requested count.

`availablePermits()` is only a point-in-time observational metric. Do not use a "read availablePermits and decide to acquire" pattern as a transaction; another thread can change the permit count immediately after the read.

## 9. Interruption and timeout when waiting for permits

`acquire()` and `acquire(int)` can be interrupted:

~~~java
try {
    semaphore.acquire();
    try {
        useResource();
    } finally {
        semaphore.release();
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

When `InterruptedException` is thrown, the acquire call did not obtain a permit; therefore, do not release a permit for that failed acquisition. The exception also clears the thread's interrupt status. If not propagating the exception to the caller, restore the flag with `Thread.currentThread().interrupt()` and exit or transition to cancellation.

If waiting is only allowed for a bounded time, use:

~~~java
boolean acquired = semaphore.tryAcquire(
        2,
        java.util.concurrent.TimeUnit.SECONDS);

if (!acquired) {
    // Hết thời hạn mà chưa có đủ permit.
    return;
}
try {
    useResource();
} finally {
    semaphore.release();
}
~~~

Timeouts prevent deadline-bound requests from waiting forever. When a permit cannot be acquired, the application can return a busy status, retry with backoff, or place work into a bounded queue.

## 10. Memory consistency

`Semaphore` not only manages permit counts but also provides memory synchronization effects. Actions in one thread prior to calling `release()` happen-before actions following a corresponding successful `acquire()` in another thread.

Example:

~~~java
final class SharedResult {
    String value;
}

final SharedResult result = new SharedResult();
final Semaphore ready = new Semaphore(0);

// Producer:
result.value = "completed";
ready.release();

// Consumer:
ready.acquire();
System.out.println(result.value); // completed
~~~

The producer writes data before releasing. The consumer successfully acquires and then reads the published data. In real applications, ensure the producer and consumer use the same semaphore and corresponding permit protocol.

Memory consistency does not make mutable objects safe for all subsequent modifications. If multiple threads keep mutating `result.value` without further synchronization, data races can still happen.

## 11. Example: limiting resource access with a fair semaphore

The following example limits concurrent jobs to at most two and enables fairness:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public class FairResourceLimiter {
    private final Semaphore permits = new Semaphore(2, true);

    public boolean execute() throws InterruptedException {
        boolean acquired = permits.tryAcquire(
                1,
                2,
                TimeUnit.SECONDS);

        if (!acquired) {
            return false;
        }

        try {
            performWork();
            return true;
        } finally {
            permits.release();
        }
    }

    private void performWork() {
        // Gọi dịch vụ hoặc sử dụng tài nguyên được giới hạn.
    }
}
~~~

Here:

- At most two `performWork` invocations can run concurrently through this limiter.
- Waiting threads are served according to the semaphore's fairness policy.
- If no permit is available within two seconds, the method returns `false`.
- The permit is always returned in `finally` after a successful acquire.
- `tryAcquire(timeout, unit)` honors fairness and can throw `InterruptedException`.

Fairness applies only to threads sharing the same semaphore instance. If an application creates multiple separate limiters for the same external resource, total activity can still exceed the global limit.

## 12. When should fairness be enabled?

| Scenario | Recommendation |
| --- | --- |
| All requests have equal priority and older waiters should not be repeatedly bypassed | Consider a fair semaphore. |
| System needs high throughput, critical sections are short, and no significant starvation occurs | Consider a non-fair semaphore. |
| Some requests have strict deadlines | Fairness does not replace deadlines; use timeouts and rejection policies. |
| Need to prioritize requests by business priority | FIFO semaphore is insufficient; use a dedicated scheduler/priority queue. |
| Need an exclusive lock with ownership | Use Lock or synchronized instead of Semaphore. |
| Need to limit concurrent resources by slot count | Semaphore fits; choose fair based on wait requirements. |

Do not use fairness to simulate business priority. FIFO does not know which request is more important, closer to its deadline, or on a higher service tier.

## 13. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| Fair semaphore guarantees the thread calling first always runs first. | FIFO is evaluated at internal queuing points; the scheduler still affects actual execution timing. |
| Fairness guarantees work finishes in order. | It only coordinates permit granting, not completion time. |
| Untimed `tryAcquire()` also honors fairness. | This overload bypasses fairness and can barge. |
| `tryAcquire(0, unit)` behaves like `tryAcquire()` regarding fairness. | The timed overload honors fairness, even with timeout 0. |
| Semaphore is an ownership-based mutex. | Another thread can release a permit; semaphore tracks no owner. |
| Every acquisition is automatically returned when a thread finishes. | The application must release the right permits after a successful acquire. |
| `availablePermits()` guarantees space for the next acquire. | It is only an instantaneous observation; another thread may take permits first. |
| Fairness always improves performance. | FIFO coordination can reduce throughput; measure your workload. |
| Semaphore automatically protects shared objects. | It manages permits; data still needs proper memory protocols and invariants. |

## 14. Self-check exercises

**Question 1.** Which constructor creates a semaphore with three permits and fairness enabled?

**Answer:** `new Semaphore(3, true)`.

**Question 2.** Does a fair semaphore guarantee the thread that called acquire first always finishes its work first?

**Answer:** No. Fairness coordinates the order in which waiters are granted permits at internal queuing points; scheduling and processing durations still affect run/completion order.

**Question 3.** Does untimed `tryAcquire()` honor fairness?

**Answer:** No. It can take a permit immediately and jump ahead of older waiters.

**Question 4.** How do you try without waiting while still honoring fairness?

**Answer:** Use `tryAcquire(0, TimeUnit.SECONDS)`; this overload can throw `InterruptedException`.

**Question 5.** Thread A acquires a permit, and thread B releases it. Is that valid?

**Answer:** Yes. Semaphore has no permit ownership concept like a Lock.

**Question 6.** Why must `release` be placed inside `finally`?

**Answer:** So the permit is returned even when the work throws an exception or returns early, preventing unintentional permit exhaustion.

**Question 7.** Is a fair semaphore suitable for prioritizing VIP requests over normal requests?

**Answer:** No. FIFO only orders by wait arrival, without understanding business priority; a separate priority scheduling mechanism is needed.

## Takeaways

A fair semaphore favors granting permits in FIFO order at the internal queuing points of acquire operations. It reduces the risk of waiters being repeatedly bypassed, but can reduce throughput and does not guarantee CPU execution or completion order. Untimed `tryAcquire()` bypasses fairness and can barge; `tryAcquire(timeout, unit)` honors fairness even when timeout is 0. Semaphore manages permit counts and lacks mutex ownership or reentrancy. Every successful acquire must be released the exact number of times in `finally`; handle interrupts, timeouts, and memory visibility according to the API contract.

### References

- [Java SE API — `Semaphore`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): fairness, acquire/release, tryAcquire, and memory consistency.
- [Java SE API — `TimeUnit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): time units for timed wait operations.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): comparing ownership semantics and exclusive locking.
