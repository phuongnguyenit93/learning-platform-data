# LockSupport.park, unpark, and Per-Thread Permits

## 1. LockSupport handles thread waiting and waking

In concurrent programs, a thread sometimes needs to pause until another thread signals that it can proceed. Examples:

- A worker waits for data or a ready state.
- A thread waits for permission to continue in a synchronization protocol.
- A synchronizer needs to pause threads queued waiting for a lock.
- A coordinator needs to wake the right waiting thread.

`LockSupport` provides two foundational operations:

- `park()`: pauses the current thread until a condition allows it to continue.
- `unpark(thread)`: grants a permit so the target thread can exit a waiting `park()` call or have its next `park()` call return immediately.

The most important point is that `LockSupport`'s permit is stored per thread and there is at most one unconsumed permit. Therefore, an `unpark(thread)` call can happen **before** the corresponding `park()` call without losing the wakeup signal. This property helps build synchronizers without relying on exact ordering between the two calls.

`LockSupport` was introduced in Java 5 alongside concurrency foundations such as `java.util.concurrent`, atomic variables, and AbstractQueuedSynchronizer (AQS). These APIs are still used in modern Java. This lesson focuses on the permit mechanism, how to write proper wait loops, interruption, timeouts, and the relationship between `LockSupport` and AQS.

## 2. How does a per-thread permit work?

You can picture each thread as having a binary permit:

- Initially, the permit is absent.
- `unpark(thread)` makes the permit available.
- If the thread is in `park()`, it can proceed.
- If the thread has not yet called `park()`, the permit is retained for the next `park()` call.
- When `park()` consumes the permit, the permit returns to the absent state.
- Calling `unpark()` multiple times when the permit is already available does not accumulate additional permits.

```text
Trạng thái permit của thread T

        unpark(T)
   [Không có permit] ----------> [Có một permit]
          ^                            |
          |                            | park() tiêu thụ
          +----------------------------+

park() khi chưa có permit:
   [Không có permit] ----------> Thread có thể bị park

unpark(T) trong lúc T đang park:
   [T đang chờ] ----------------> T được phép tiếp tục
```

This is a single-permit model, not a semaphore counter. Five consecutive `unpark(thread)` calls do not produce five skipped `park()` calls.

### 2.1. unpark before park does not lose the signal

Example:

```java
Thread worker = ...;

// Cấp permit trước.
LockSupport.unpark(worker);

// Worker gọi park sau đó.
LockSupport.park();
```

If `worker` has already been started and the permit is granted before it calls `park()`, that `park()` call can return immediately and consume the permit. If the thread has not been started yet, do not rely on `unpark` to hold the signal; design a state predicate for the thread to check when it starts running.

The permit-retention property helps prevent the situation where a signaling thread fires too early and the receiving thread sleeps indefinitely because it missed the signal.

### 2.2. Multiple unparks coalesce into one permit

Example:

```java
LockSupport.unpark(worker);
LockSupport.unpark(worker);
LockSupport.unpark(worker);
```

If worker has not yet consumed the permit, the calls above do not create three independent permits. One `park()` call can consume the available permit; a subsequent `park()` call can still wait if no new signal arrives.

Therefore, `LockSupport` does not replace `Semaphore` when an application needs to count resources or permission grants. It is a primitive that grants permission to wake a single thread.

## 3. park can return without unpark

Do not write code assuming that `park()` only returns when another thread calls `unpark()`.

`park()` can return for several reasons:

- The thread already had a permit from an earlier `unpark()` call.
- The thread received an interrupt.
- The JVM or OS produced a spurious wakeup (*spurious return*).
- For timed park variants, the wait duration expired.

`park()` does not throw `InterruptedException`. If a thread is interrupted, `park()` returns and the interrupt status remains set. The caller must check the predicate and interruption policy itself.

Therefore, the proper pattern always takes the form of a condition-checking loop:

```java
while (!conditionIsSatisfied()) {
    LockSupport.park();
}
```

Do not use a single `park()` return as proof that the condition is true. Also do not use the number of times `park()` returns to infer how many signals were sent.

### 3.1. Why must the predicate be checked?

Suppose thread A waits for an item, and thread B adds an item and unparks A. Before A runs again, thread C may take that item first. When A resumes, the queue is empty again.

If A only called `park()` once and then took the item, it would operate on an invalid state. The loop forces A to re-check the shared state before doing work.

### 3.2. Permit and predicate are two different things

- **Permit** determines whether a park call has to wait or can return.
- **Predicate** determines whether the thread is allowed to perform the business operation.

A permit may already have been granted while the predicate is still false. Conversely, the predicate may already be true before the thread calls park. Therefore, business logic must rely on a safely read predicate; the permit only keeps the thread from waiting when it needs to check again.

## 4. Safe one-shot wait and wakeup pattern

The following example illustrates a one-shot gate with a single waiter. The waiting thread records itself, checks the `released` state variable, and only then parks. The signaling thread writes state before calling unpark.

Create file `OneShotGate.java`:

```java
import java.util.concurrent.locks.LockSupport;

public final class OneShotGate {

    private volatile boolean released;
    private volatile Thread waiter;

    public void await() throws InterruptedException {
        Thread current = Thread.currentThread();
        waiter = current;

        try {
            while (!released) {
                if (Thread.interrupted()) {
                    throw new InterruptedException();
                }

                LockSupport.park();
            }
        } finally {
            waiter = null;
        }
    }

    public void release() {
        released = true;

        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

Usage:

```java
final OneShotGate gate = new OneShotGate();

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        try {
            gate.await();
            System.out.println("worker continues");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});

worker.start();

// Một thread khác có thể gọi release().
gate.release();
```

### 4.1. Analyzing possible orderings

| Ordering | Outcome |
| --- | --- |
| `release()` runs before the waiter registers | `released` is already `true`; waiter checks, sees the condition is true, and does not park |
| Waiter registers, checks `released == false`, then `release()` calls unpark before park | Permit is retained; the subsequent park returns |
| Waiter is already parked, then `release()` runs | unpark wakes the waiter |
| park returns spuriously while `released == false` | Loop re-checks and parks again |
| Waiter is interrupted while parked | park returns; loop detects interrupt and throws `InterruptedException` |

Both `released` and `waiter` fields are `volatile` so the signaling thread and waiting thread see updated state. `LockSupport` coordinates pausing/waking; it does not replace shared-state publication mechanisms.

This example only supports one waiter and a one-time opening. Do not use this prototype as a multi-waiter gate, a permit-counting semaphore, or a general lock. If multiple threads need to wait on a condition, consider `CountDownLatch`, `Condition`, or `BlockingQueue` as appropriate.

### 4.2. Why write state before unpark?

The sequence in `release()` is:

1. Write `released = true`.
2. Read the waiting thread.
3. Call `unpark(thread)`.

The woken receiving thread will re-check `released`. The `volatile` variable guarantees state publication between the two threads. If you only called `unpark` without updating the predicate, the waiter could wake up, see the condition is still false, and park again.

In protocols with multiple states, clearly identify which state is the predicate, who owns updates, and which operation publishes changes.

## 5. Handling interruption properly

`LockSupport.park()` does not throw `InterruptedException`. When a thread is interrupted:

- `park()` returns.
- The interrupt flag remains set.
- A subsequent `park()` call may also return immediately while the flag is still set.

If code only writes:

```java
while (!ready) {
    LockSupport.park();
}
```

and does not check for interrupts, the thread can spin continuously because every park call returns immediately.

### 5.1. Interruptible waiting pattern

If your API needs to support cancellation via interrupt, check the interrupt flag inside the loop:

```java
while (!ready) {
    if (Thread.interrupted()) {
        throw new InterruptedException();
    }

    LockSupport.park(this);
}
```

`Thread.interrupted()` reads and clears the interrupt flag. In the example, clearing the flag is intentional because the method converts the signal into `InterruptedException`. The caller receives the exception and can decide to restore the flag if it does not propagate the exception upward.

If you only need to observe without clearing the flag, use `Thread.currentThread().isInterrupted()`. However, if you keep parking while the flag is still set, park can return immediately; there must be an exit path or a clear handling policy.

### 5.2. Do not swallow interruption

Example handling at the caller layer:

```java
try {
    gate.await();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Restoring the flag when a method cannot propagate the exception upward ensures higher layers still recognize the interrupt request. Do not catch the exception and continue the wait loop as if nothing happened.

### 5.3. Interruption and permit are two independent signals

A thread can simultaneously have a permit and be interrupted. When park returns, code should not infer the reason merely from the method returning. Check the predicate and interrupt status according to the API's policy.

A permit does not clear the interrupt flag; checking interrupts is also not an operation that consumes a permit.

## 6. Timed waiting with parkNanos

`LockSupport.parkNanos(long nanos)` pauses the thread for at most the specified duration in nanoseconds. The method can return early due to unpark, interrupt, or spurious wakeup; therefore, the predicate must still be checked in a loop.

Timeout pattern:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(2);
long startedAt = System.nanoTime();

while (!ready) {
    if (Thread.interrupted()) {
        throw new InterruptedException();
    }

    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;

    if (remaining <= 0L) {
        return false;
    }

    LockSupport.parkNanos(remaining);
}

return true;
```

Use the difference of two `System.nanoTime()` calls to compute elapsed time. Do not use `System.currentTimeMillis()` for relative timeouts because wall-clock time can be adjusted.

### 6.1. Do not reset the full timeout after each wakeup

Wrong approach:

```java
while (!ready) {
    LockSupport.parkNanos(TimeUnit.SECONDS.toNanos(2));
}
```

If the thread wakes spuriously repeatedly or receives unpark while the predicate is still false, each loop iteration starts a fresh two-second timeout. Total wait time can far exceed the initial budget.

The right approach is to keep `startedAt` and `timeoutNanos` and compute `remaining` after each wakeup as in the example above.

### 6.2. parkUntil uses an absolute timestamp

`LockSupport.parkUntil(long deadline)` takes an absolute timestamp in milliseconds, typically expressed from the epoch like `System.currentTimeMillis()`. It fits when the requirement is tied to a calendar point in time.

For relative timeouts like "wait at most 500 ms", `parkNanos` combined with `System.nanoTime()` is usually better suited because it does not depend on wall-clock adjustments.

Regardless of which variant is used, park can still return before the business condition is true. The predicate must be re-checked.

## 7. Blocker helps observe parked threads

Overloads accepting a blocker such as `park(Object blocker)` and `parkNanos(Object blocker, long nanos)` allow attaching an object describing why the thread is waiting. The blocker API and `LockSupport.getBlocker(Thread)` have existed since Java 6; they remain useful in modern JDKs for thread diagnostics.

Example:

```java
LockSupport.park(this);
```

While a thread is parked, diagnostic tools can query the blocker:

```java
Object blocker = LockSupport.getBlocker(worker);
```

The blocker can be the synchronizer object or a wait-state description. It helps thread dumps and monitoring tools explain what the thread is waiting on.

A blocker is strictly for diagnostics:

- It is not a predicate.
- It does not lock resources.
- It does not grant permits.
- It does not guarantee the thread will be woken.
- It does not replace logs or task lifecycle metrics.

If code genuinely needs to run on Java 5, use the basic overloads `park()`, `parkNanos(long)`, and `parkUntil(long)`. In modern JDKs, blocker overloads provide better observability.

## 8. How does LockSupport relate to AbstractQueuedSynchronizer?

`AbstractQueuedSynchronizer` (AQS) is the foundation for building many synchronizers in `java.util.concurrent.locks` and `java.util.concurrent`. Constructs such as `ReentrantLock`, `Semaphore`, and `CountDownLatch` rely on a synchronization protocol with a queue and shared state.

Conceptually, AQS coordinates several tasks:

1. Manage state representing ownership or permit count.
2. Determine whether a thread can acquire or must wait.
3. Place threads that could not acquire into the synchronization queue.
4. Park waiting threads so they do not continuously busy-wait.
5. When state changes, unpark one or more appropriate waiters so they can retry acquisition.

`LockSupport` provides the park/unpark primitive in the waiting and waking steps. It does not itself manage state, queues, fairness, reentrancy, or acquire/release rules.

```text
Caller
  |
  v
AQS acquire
  |
  +---- acquire thành công ----> tiếp tục
  |
  +---- chưa acquire được
            |
            v
       Đưa vào wait queue
            |
            v
       LockSupport.park()
            |
            | trạng thái thay đổi / waiter được đánh thức
            v
       LockSupport.unpark(thread)
            |
            v
       Thử acquire và kiểm tra state lại
```

The diagram is a conceptual model. Queue details and unpark conditions depend on the specific synchronizer.

### 8.1. Why doesn't AQS just call park once?

An unparked thread only gets a chance to run again and retry acquisition. When it runs, another thread may have already taken state first. Therefore, the waiter must retry acquisition per the AQS protocol; if it still fails, it continues waiting.

This follows the same principle as predicate loops: waking up does not mean resource ownership has been obtained.

### 8.2. When should you use LockSupport directly?

Most application code should use higher-level abstractions:

- `ReentrantLock` and `Condition` for mutual exclusion and wait conditions.
- `CountDownLatch` for waiting on a group to complete.
- `Semaphore` for limiting resource access count.
- `BlockingQueue` for producer/consumer.
- `Future` for asynchronous results and cancellation.

Using `LockSupport` directly is appropriate when building a low-level synchronizer or scheduler and you already have a clear protocol for state, waiter ownership, interruption, timeouts, and cleanup.

Do not write your own lock just to replace a simple `ReentrantLock`. A custom synchronizer must solve many contention and progress scenarios and is very easy to get wrong without a complete protocol.

## 9. Guarantees and limits to distinguish

| Property | Provided by LockSupport? |
| --- | --- |
| Park the current thread | Yes |
| Unpark a specific thread | Yes |
| Hold at most one permit per thread | Yes |
| Unpark before park can still be recorded | Yes, for a thread already started |
| Multiple permits accumulate like Semaphore | No |
| FIFO waiter queue | No |
| Mutual exclusion | No |
| Lock ownership | No |
| Business predicate | No |
| Automatically convert interruption to exception | No |
| Automatically guarantee timeout for unbounded park | No |
| Automatically cancel running tasks | No |

Do not confuse `unpark` with `signalAll`: `unpark` targets one specific thread. If multiple waiters need to be woken, the synchronizer must manage a waiter list and call unpark per its protocol, or use an existing abstraction.

## 10. Common mistakes

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Calling `park()` once and assuming the predicate is true | Spurious return or another thread takes the resource first | Check the predicate in `while` |
| Thinking unpark before park is lost | Creates unnecessary extra handshakes or races | Use LockSupport's permit and still check the predicate |
| Thinking multiple unparks accumulate multiple permits | Wrong expectations on how many parks are skipped | Treat the permit as single-bit |
| Using LockSupport like Semaphore | Cannot count/bound permit quantity | Use Semaphore when counting is needed |
| Not checking interrupts | park may return immediately and cause a busy loop | Check the interrupt flag, exit or convert to exception |
| Using park to publish mutable data | Threads may read unsafely published state | Use volatile, atomic, or a lock for predicate/data |
| Thinking unpark transfers lock ownership | Another thread can still win the state race | After waking, retry acquire and check state |
| Not managing waiter references | Can unpark the wrong thread or retain references too long | Manage waiter lifecycle and synchronize state |
| Resetting full timeout on every park return | Total wait time exceeds budget | Use deadline/remaining with nanoTime |
| Using blocker as a synchronization condition | Blocker is only for diagnostics | Separate blocker from predicate |
| Using park/unpark for multiple waiters without a queue | Waiters may fail to be woken properly | Use high-level synchronizers or manage a full queue |
| Writing custom locks without handling contention and cancellation | Deadlocks, lost progress, or stuck waiters | Prefer standard synchronizers; only build custom with a verified protocol |

## 11. Checklist when reviewing park/unpark code

When reviewing a synchronizer using `LockSupport`, check:

1. Which predicate decides whether the thread can proceed?
2. Is the predicate properly read and written using `volatile`, atomic, or a lock?
3. Has the target thread been started before relying on permits?
4. If unpark occurs before park, does the protocol handle it properly?
5. If park returns spuriously, does the thread re-check the predicate?
6. If the thread is interrupted, does it exit or propagate the signal properly?
7. Does timeout use a single total budget and remaining time?
8. Are waiter references and thread lifecycle managed properly?
9. Can a thread be unparked from multiple sources? Could a leftover permit affect a subsequent park?
10. Does one waiter or multiple waiters need to be woken?
11. Does the code accidentally assume FIFO, fairness, or ownership after unpark?
12. Can `ReentrantLock`, `Condition`, `Semaphore`, `CountDownLatch`, or `BlockingQueue` be used instead of a custom protocol?

If you cannot answer the questions about predicate, waiter ownership, and interruption, you should not use park/unpark directly in application code.

## 12. Self-check exercises

1. What state is a LockSupport permit initially in?
2. What happens if `unpark(thread)` is called before the thread calls `park()`?
3. Do multiple consecutive `unpark(thread)` calls create multiple permits?
4. Why can `park()` return even without a new unpark call?
5. Does `park()` throw `InterruptedException`?
6. When a thread is interrupted during park, how is the interrupt flag handled?
7. Why is checking the predicate in a loop necessary?
8. How do a permit and a predicate differ?
9. Why does the shared state in the example need `volatile`?
10. In what kind of timestamp does `parkNanos()` differ from `parkUntil()`?
11. Why should `System.nanoTime()` be used for relative timeouts?
12. What is the role of the blocker in `park(Object)`?
13. At which stage of the waiting protocol does AQS use LockSupport?
14. Why does unpark not mean a thread has acquired the lock?
15. When should `Semaphore` be used instead of LockSupport?

**Suggested answers:**

1. No permit.
2. The permit is retained for the next park if the thread has started; park can return immediately and consume the permit.
3. No. Each thread has at most one unconsumed permit.
4. Due to an available permit, interruption, or spurious return; timed park can also return when time expires.
5. No. `park()` returns and preserves the interrupt flag.
6. The interrupt flag remains set; waiting code must check and handle it itself.
7. Because waking up does not prove the business condition is still true.
8. The permit controls whether park must wait; the predicate decides whether work may proceed.
9. To publish state between the signaling thread and waiting thread; park/unpark does not replace the data protocol.
10. `parkNanos` uses a relative duration; `parkUntil` uses an absolute timestamp in milliseconds.
11. Because `nanoTime` measures elapsed time and does not depend on wall-clock adjustments.
12. Provides diagnostic information about why the thread is parked; does not participate in synchronization.
13. AQS parks a queued thread when acquire has not succeeded and unparks the waiter when there is an opportunity to retry.
14. The thread is only woken up; it must still run and check/acquire state per the synchronizer.
15. When counting permits and limiting the number of threads concurrently accessing a resource is needed.

## 13. References

- [Java SE API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): per-thread permit, park/unpark, timed park, and blocker.
- [Java SE API — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): foundation for building queued synchronizers.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): example of a high-level lock abstraction built on a synchronizer.
- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): synchronization by permit count.
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating waits for a group of tasks.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): volatile, happens-before, and synchronizing shared data.

**Key takeaway:** `LockSupport` grants at most one permit per thread. `unpark` can arrive before `park`, yet `park` can still return spuriously or due to interrupts. Always check the predicate in a loop, handle interrupts explicitly, and use volatile/atomic/locks to publish data state. AQS uses park/unpark as the foundation for waiting and waking; in typical applications, prefer high-level synchronizers rather than managing waiters and permits yourself.
