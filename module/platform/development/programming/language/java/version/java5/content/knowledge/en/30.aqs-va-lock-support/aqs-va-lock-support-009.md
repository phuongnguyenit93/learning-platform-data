# Spurious Wakeups, Interrupts, and Re-Checking Conditions

## 1. Context and goals

In concurrent programming, a thread often has to wait until shared state satisfies a condition: a queue has an element, a resource is ready, a task is complete, or a buffer has space. Java provides several waiting and waking mechanisms, including `Object.wait/notify`, `Condition.await/signal`, and the low-level primitive `LockSupport.park/unpark`.

These mechanisms do not guarantee that every time a thread wakes up, the business condition is true. A thread can wake up due to a signal, timeout, interrupt, or a spurious wakeup. Therefore, **the condition needs to be re-checked after every wakeup; a `while` loop is the proper construct for waiting on a predicate**.

`AbstractQueuedSynchronizer` (AQS) is the foundation for building many of Java's synchronizers such as `ReentrantLock`, `Semaphore`, and `CountDownLatch`. AQS coordinates synchronization state, the waiter queue, and the park/unpark mechanism. Typical API users should work through `Lock`, `Condition`, and high-level synchronizers; do not rely on AQS internal details as an application contract.

After this lesson, you will be able to:

- Distinguish a wakeup signal from the business condition being waited on.
- Write proper wait loops using `while` for `Condition.await()` and `Object.wait()`.
- Understand interrupts, timeouts, and spurious wakeups.
- Know that `LockSupport.park()` can return spuriously and does not automatically clear the interrupt status.
- Distinguish the semantics of `Condition.await()` from `LockSupport.park()`.
- Understand the role of AQS without depending on internal implementation details.

## 2. The predicate is the source of truth

Suppose a consumer needs to wait until the queue is no longer empty. The condition to check is `queueNotEmpty`, not "received a signal once".

Signal only notifies that state may have changed. After waking up, the thread must reacquire synchronization access and check the predicate:

~~~text
Consumer                         Producer
   |                                |
   | lấy lock                       |
   | kiểm tra queue rỗng            |
   | await()                        |
   | nhả lock và chờ                |
   |                                | lấy lock
   |                                | thêm phần tử
   |                                | signal()
   | chờ lấy lại lock               | nhả lock
   | lấy lại lock                   |
   | kiểm tra queue                 |
   | predicate đúng -> tiếp tục     |
~~~

Even if a thread is signaled, another thread may grab the lock first and take the newly added element. When the first consumer reacquires the lock, the queue may be empty again. If the code uses `if` instead of `while`, the consumer may proceed as if data were available even though the predicate is false.

Principles:

1. The predicate is read and updated under the same synchronization mechanism.
2. The waiting thread checks the predicate before waiting.
3. If the predicate is still false, the thread waits.
4. After waking up and reacquiring the lock, the thread checks the predicate again.
5. Exit the loop only when the predicate is truly true or another exit condition such as timeout/interrupt occurs.

## 3. What is a spurious wakeup?

A spurious wakeup is a case where a wait operation returns even without a corresponding signal expected by the application. The contract of wait APIs permits this phenomenon; code must always remain safe if it occurs.

Mechanisms can return for many reasons:

- Condition is signaled via signal or signalAll.
- Object monitor is notified via notify or notifyAll.
- Timeout expires.
- Thread is interrupted.
- The park primitive returns spuriously per API contract.

You should not deduce that "the wait method returned" equals "the condition is true". The condition is true only when the predicate is checked and confirmed under the application's synchronization protocol.

## 4. Condition.await must be inside a while loop

A `Condition` is created from a `Lock`. A thread must hold the corresponding lock when calling `await()`. When waiting starts, await releases the lock; when woken up, it must reacquire the lock before returning normally or throwing `InterruptedException`.

Wrong example:

~~~java
lock.lock();
try {
    if (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
~~~

If await returns due to a spurious wakeup or because another waiter consumed the resource, `useResource()` can run while `ready` is still false.

Correct example:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class ReadinessGate {
    private final Lock lock = new ReentrantLock();
    private final Condition changed = lock.newCondition();
    private boolean ready;

    public void awaitReady() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!ready) {
                changed.await();
            }
            useReadyResource();
        } finally {
            lock.unlock();
        }
    }

    public void markReady() {
        lock.lock();
        try {
            ready = true;
            changed.signalAll();
        } finally {
            lock.unlock();
        }
    }

    private void useReadyResource() {
        // Chỉ chạy khi ready đã được xác nhận dưới lock.
    }
}
~~~

The producer updates `ready` while holding the same lock and then signals. The consumer checks `ready` in a while loop while holding the lock. If the signal arrives before the consumer calls await, the consumer will see `ready == true` and not wait; the signal does not need to be saved as a separate event because the predicate is the deciding state.

### Why must the predicate be updated under the lock?

If a writer updates `ready` outside the lock while a reader checks inside the lock, the synchronization protocol is no longer consistent. Updating the predicate and signaling should sit inside the region protected by the same lock so the reader does not miss a state transition between checking and starting to wait.

Typically `signal()` or `signalAll()` is called while holding the associated lock. Waiters can continue only after the signaler releases the lock and a waiter reacquires the lock.

## 5. Use signal or signalAll?

`signal()` wakes one waiter waiting on the Condition. `signalAll()` wakes all waiters; each thread must contend to reacquire the lock and then check the predicate.

| Method | Behavior | When to consider |
| --- | --- | --- |
| `signal()` | Selects one waiter to wake up. | One change can let one waiter proceed and waiters are equivalent. |
| `signalAll()` | Wakes all current waiters. | Multiple predicates can be satisfied or all waiters need to re-evaluate state. |

`signalAll()` can cause lock contention (thundering herd): many threads wake up yet only one acquires the lock at a time. However, `signal()` is not always better. If waiters wait on different conditions on the same Condition, signaling the wrong waiter can leave the eligible waiter asleep with no new signal coming. You can use multiple Conditions for separate predicates, or signalAll when all waiters need to re-evaluate.

Signal is not a cumulative permit. If there are no waiters, a signal call does not create a token for a later-arriving waiter to receive. Therefore, always update the predicate first; later waiters will check state and do not need to rely on an old signal.

## 6. Timeout: still must check the predicate

A timed wait can also return due to a signal, timeout, or spurious wakeup. Do not treat the return value of await as the sole proof of the predicate.

Example waiting up to a duration using `awaitNanos`:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

public boolean awaitReady(long timeout, TimeUnit unit)
        throws InterruptedException {
    long remaining = unit.toNanos(timeout);

    lock.lockInterruptibly();
    try {
        while (!ready) {
            if (remaining <= 0L) {
                return false;
            }
            remaining = condition.awaitNanos(remaining);
        }
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

`awaitNanos` returns an estimate of the remaining time. The loop uses that remaining value rather than restarting the full timeout after every wakeup. Reusing the full timeout after each spurious wakeup could cause total wait time to exceed the original deadline.

For multiple deadline computations, you can use `System.nanoTime()` because it is a monotonic clock suitable for measuring elapsed durations. Do not use `System.currentTimeMillis()` to measure relative timeouts if the system clock can be adjusted.

## 7. Interrupts when awaiting a Condition

`Condition.await()` is an interruptible operation:

- If the thread is interrupted while waiting, await throws `InterruptedException`.
- When the exception is thrown, the thread's interrupt status is cleared.
- Before throwing the exception, await reacquires the associated lock.
- Therefore, the outer finally block must still release the lock as usual.

Example propagating the interrupt to the caller:

~~~java
public void awaitReady() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            condition.await();
        }
    } finally {
        lock.unlock();
    }
}
~~~

If `InterruptedException` cannot be declared, catch the exception, restore the interrupt flag, and then exit:

~~~java
public boolean tryAwaitReady() {
    try {
        lock.lockInterruptibly();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return false;
    }

    try {
        while (!ready) {
            try {
                condition.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return false;
            }
        }
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

In the branch where await is interrupted, the thread has already reacquired the lock before the exception is thrown, so finally must call unlock. This differs from `lockInterruptibly()` throwing the exception before acquiring the lock: in that case, you must not unlock.

`awaitUninterruptibly()` continues waiting regardless of interrupts. When the method returns, the interrupt status is set again if the thread was interrupted during the wait. Use it only when business logic genuinely requires not cancelling the wait; do not choose it merely to avoid handling a checked exception.

## 8. Object.wait also needs a while loop

Intrinsic monitors follow the same predicate-checking principle:

~~~java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }
    useReadyResource();
}
~~~

`wait()` must be called while the thread owns the monitor. It releases the monitor while waiting and reacquires the monitor before returning or throwing `InterruptedException`. After reacquiring the monitor, the predicate must be checked again.

Comparison:

| Mechanism | Lock released while waiting? | Lock reacquired before continuing? | Can spurious wakeups occur? |
| --- | --- | --- | --- |
| `Object.wait()` | Corresponding monitor is released. | Yes. | Yes. |
| `Condition.await()` | Associated Lock is released. | Yes. | Yes. |
| `LockSupport.park()` | Does not release any monitor or Lock. | No automatic reacquire mechanism. | Yes. |

`Thread.sleep()` does not release any held monitor or Lock. Do not use sleep as a substitute for wait/await or to synchronize ordering between threads.

## 9. LockSupport.park and unpark

`LockSupport` provides low-level primitives to pause a thread and allow another thread to wake it:

- `park()` pauses the current thread until an unpark, interrupt, or spurious return occurs.
- `unpark(thread)` makes a park permit available for the target thread.
- The permit has binary state only: at most one permit is retained; multiple unparks before park do not accumulate into multiple permits.
- If unpark occurs before park, the next park can consume the permit and return immediately.
- park does not throw `InterruptedException` and does not clear interrupt status; if the thread is already interrupted, park may return immediately.

Example:

~~~java
import java.util.concurrent.locks.LockSupport;

public final class OneShotSignal {
    private final Thread waiter;
    private volatile boolean open;

    public OneShotSignal(Thread waiter) {
        this.waiter = waiter;
    }

    public boolean await() {
        while (!open) {
            if (Thread.currentThread().isInterrupted()) {
                return false;
            }
            LockSupport.park(this);
        }
        return true;
    }

    public void signal() {
        open = true;
        LockSupport.unpark(waiter);
    }
}
~~~

`open` is the predicate and is declared volatile to publish state. `unpark` is the wakeup signal; the while loop still checks `open` after every park. If an interrupt occurs, the method returns false and preserves the interrupt status for the caller.

This only illustrates a single predetermined waiter. If there are multiple waiters, you must manage a thread list, waiter lifecycles, races between registration/deregistration, and wakeup policies. Do not build complex synchronizers out of park/unpark if `Condition` or a standard synchronizer already meets the requirement.

### park is not like Condition.await

`Condition.await()` releases the associated lock and reacquires it before returning/throwing. `LockSupport.park()` only parks the thread; it does not release any lock the thread holds.

If a thread calls park while still holding a monitor or Lock needed by another thread to change the predicate, the system can deadlock. When waiting on a predicate under a lock, prefer Condition or Object.wait.

## 10. Interrupt status: checking and clearing

Java has two common ways to check interrupt status:

| API | Result | Clears the interrupt flag? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Returns the interrupt status of the current thread. | No. |
| `Thread.interrupted()` | Returns the interrupt status of the current thread. | Yes; reads and clears the flag. |

`InterruptedException` from interruptible wait operations is normally thrown after the interrupt status has been cleared. If you catch the exception and do not propagate it further, restore the status with:

~~~java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Do not write a loop that ignores interrupts:

~~~java
while (!ready) {
    try {
        condition.await();
    } catch (InterruptedException ignored) {
        // Sai: tiếp tục chờ và làm mất yêu cầu hủy.
    }
}
~~~

If the thread must continue waiting regardless of interrupts, intentionally use `awaitUninterruptibly()` or record the cancellation request to handle later; do not accidentally swallow the exception.

## 11. How does AQS relate to LockSupport?

`AbstractQueuedSynchronizer` is the foundational framework for building synchronizers with shared state and waiting thread queues. Many standard APIs are built on AQS, for example:

- `ReentrantLock`: ownership state and lock hold count.
- `Semaphore`: permit state.
- `CountDownLatch`: countdown state waiting to reach 0.
- `ReentrantReadWriteLock`: coordinating read and write access.

Conceptually, the synchronizer tries to modify state; if access cannot yet be granted, the thread is placed into a queue and can park. When state changes, one or more waiters are unparked to try again. A woken thread must still check the acquire condition; unpark does not mean it owns the lock or holds a permit.

Queue details, nodes, status flags, and how AQS coordinates park/unpark are implementation details. Do not rely on them to write application logic. Use the public APIs of Lock, Semaphore, CountDownLatch, Condition, or other high-level synchronizers.

## 12. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| await/wait returning means the predicate is true. | Can be due to signal, timeout, interrupt, or spurious wakeup; must re-check in while. |
| Using if is enough because there is only one signal. | Another thread can acquire the lock and change state before the waiter; use while. |
| signal saves an event for a later-arriving waiter. | Signal is not a cumulative permit; the predicate must store the observable state. |
| park only returns when there is an unpark. | park can also return due to an interrupt or spurious return. |
| park automatically clears interrupt status. | park does not throw InterruptedException and does not clear the interrupt flag. |
| park releases Locks like Condition.await. | park does not release any lock/monitor automatically. |
| unpark accumulates call counts. | The park permit is at most one; multiple unparks do not create a permit queue. |
| signal means the waiter runs immediately. | The waiter must reacquire the lock; the scheduler decides when it runs. |
| AQS internals are a stable contract for applications. | Rely on public APIs; queue and state details can change across JDK versions. |

## 13. Self-check exercises

**Question 1.** Why must `Condition.await()` be placed inside a `while` loop?

**Answer:** Because await can return due to a spurious wakeup or signal when the predicate is no longer true; a while loop forces re-checking state under the lock.

**Question 2.** Does `signal()` store a signal if there are currently no waiters?

**Answer:** No. Signals do not accumulate like permits; later-arriving waiters must check whether the predicate has been updated.

**Question 3.** When `Condition.await()` throws `InterruptedException`, is the thread holding the associated lock?

**Answer:** Yes. Await reacquires the lock before throwing the exception; finally needs to release the lock.

**Question 4.** Does `LockSupport.park()` clear the interrupt status?

**Answer:** No. Park may return immediately when the thread is interrupted, while keeping the flag intact.

**Question 5.** Why not use `if` around `Object.wait()`?

**Answer:** Wait can wake spuriously or the predicate can be modified by another thread before the waiter reacquires the monitor; use while.

**Question 6.** Is `unpark(thread)` called before `park()` completely lost?

**Answer:** Not necessarily. One permit is retained so the next park can return immediately; permits do not accumulate past one.

**Question 7.** Does AQS waking a thread mean that thread has acquired the lock?

**Answer:** Not yet. The thread is only woken to retry the acquire operation; it must win the synchronization state before continuing.

## Key takeaways

Signals and wakeups are only hints to re-check state; the predicate is the source of truth. Place `Condition.await()` and `Object.wait()` in a `while` loop, update the predicate under the same lock, and then signal. Await releases the lock while waiting and reacquires it before returning or throwing an exception. `LockSupport.park()` can return spuriously or due to interrupts, does not release locks, and does not clear interrupt status; `unpark` provides at most one permit. AQS uses these primitives to build synchronizers, yet applications should rely on high-level APIs rather than internal implementation details.

### References

- [Java SE API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, spurious wakeup, interrupt, timeout, and signal.
- [Java SE API — `LockSupport`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark, permit, and interrupt behavior.
- [Java SE API — `AbstractQueuedSynchronizer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): framework for building synchronizers and ConditionObject.
- [Java SE API — `Object.wait`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html#wait()): monitor wait, notify, and interrupt.
- [Java SE API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status and interrupt-checking methods.
