# lockInterruptibly and Interruptible Lock Waiting

## 1. Context and objectives

Java 5 introduced an explicit locking framework in `java.util.concurrent.locks`, including `Lock` and `ReentrantLock`. Unlike `synchronized`, the `Lock` API provides multiple ways to acquire a lock, including `lockInterruptibly()`: a thread can be interrupted while waiting to acquire the lock.

This capability is important in applications with background tasks, requests with deadlines, or workflows requiring cancellation. If a thread must wait too long for a lock, the interrupt mechanism allows the orchestration layer to ask the thread to stop waiting and handle cancellation according to the application's policy.

After this lesson, you can:

- Distinguish `lock()`, `lockInterruptibly()`, and `tryLock(timeout, unit)`.
- Understand behavior when an interrupt occurs before or during lock waiting.
- Handle `InterruptedException` without accidentally losing the cancellation signal.
- Only call `unlock()` when the thread has actually acquired the lock.
- Combine interrupts with `Future.cancel(true)` and task lifecycle.
- Distinguish an interrupt while waiting to acquire a lock from an interrupt while waiting on `Condition.await()`.

## 2. Lock and interruptible waiting

`Lock` defines explicit lock acquisition and release methods:

| Method | Behavior |
| --- | --- |
| `lock()` | Wait to acquire the lock; does not terminate waiting solely because the thread is interrupted. |
| `lockInterruptibly()` | Wait to acquire the lock, but allows an interrupt to terminate waiting with `InterruptedException`. |
| `tryLock()` | Try to acquire the lock immediately; returns `false` if not acquired. |
| `tryLock(timeout, unit)` | Wait to acquire the lock for at most the specified deadline; can be interrupted and returns `false` if timed out. |
| `unlock()` | Release one hold of the lock; only the lock owner may validly call it. |

`ReentrantLock` is a common implementation of `Lock`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

Lock lock = new ReentrantLock();
~~~

A reentrant lock allows the thread currently owning the lock to acquire that same lock again. Each successful acquisition increments the hold count; a matching number of `unlock()` calls is required for the lock to actually be released.

## 3. Why is lockInterruptibly needed?

Suppose thread A is holding a lock to update a resource. Thread B calls `lock()` and must wait. Meanwhile, the orchestration layer decides to cancel B's task.

With `lock()`, an interrupt does not terminate the lock-waiting operation; B keeps waiting until it acquires the lock. If the task has been cancelled yet remains stuck waiting, worker resources can be held for a long time and stopping the task is delayed.

With `lockInterruptibly()`, B can receive `InterruptedException` while waiting. The thread can exit the lock acquisition process without owning the lock, then terminate the task or propagate the cancellation signal up to the caller.

~~~text
Thread A                         Thread B
   |                                |
   | lock.lock()                    | lock.lockInterruptibly()
   | lấy khóa                       | bắt đầu chờ
   |                                |
   |                         interrupt từ caller
   |                                |
   |                         InterruptedException
   |                                |
   |                         kết thúc việc chờ
   |                                |
   | unlock()                       |
~~~

An interrupt does not automatically release the lock held by thread A. It only affects thread B waiting to acquire the lock; lock ownership still follows the rules of `Lock`.

## 4. Behavior of lockInterruptibly

Signature:

~~~java
void lockInterruptibly() throws InterruptedException;
~~~

Cases to understand:

1. **The lock is free:** the thread can acquire the lock and proceed.
2. **The lock is held by another thread:** the thread waits; if interrupted while waiting, the call throws `InterruptedException`.
3. **The thread already has the interrupt status set when starting acquisition:** an interruptible lock acquisition can terminate immediately with `InterruptedException`; the interrupt status is cleared when the exception is thrown.
4. **Lock acquisition succeeds:** the method returns normally; the thread must release the lock the matching number of times in `finally`.

With `ReentrantLock`, if the lock is free, a thread can acquire it immediately even if other threads are waiting, regardless of whether fairness is enabled. When the lock is busy, queueing and fairness policies affect the order in which waiting threads are served.

Important point: `InterruptedException` clears the thread's interrupt status. If the application does not handle cancellation here and wants the calling layer to continue seeing the signal, it must restore the interrupt flag with `Thread.currentThread().interrupt()`.

## 5. Safe usage pattern: only unlock when acquired

Example:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class AccountService {
    private final Lock lock = new ReentrantLock();
    private int balance;

    public void deposit(int amount) throws InterruptedException {
        lock.lockInterruptibly();
        try {
            balance += amount;
        } finally {
            lock.unlock();
        }
    }

    public int getBalance() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            return balance;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Here, if the thread is interrupted while waiting, `lockInterruptibly()` throws the exception before entering the `try` block. Consequently, `finally` does not call `unlock()` when the thread does not own the lock. If lock acquisition succeeds, every exit path from the critical section goes through `finally` and releases the lock.

This is why `lockInterruptibly()` should be placed right before `try`, and `unlock()` should only be called in `finally` after acquisition succeeds. Do not write the following pattern:

~~~java
try {
    lock.lockInterruptibly();
    updateState();
} finally {
    lock.unlock(); // Sai nếu lockInterruptibly ném InterruptedException
}
~~~

If `lockInterruptibly()` throws an exception, the `finally` block still runs even though the lock was not acquired; `unlock()` at that point can throw `IllegalMonitorStateException`.

## 6. Handling InterruptedException

There are two common ways to handle it, depending on the method's responsibility.

### 6.1. Propagate the interrupt to the calling layer

If your API can declare the checked exception, let `InterruptedException` propagate upward:

~~~java
public void refresh() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        refreshInternalState();
    } finally {
        lock.unlock();
    }
}
~~~

The caller decides whether to stop, retry, or restore the interrupt. This approach preserves the meaning of the cancellation signal and avoids hiding that the thread cannot proceed.

### 6.2. Restore the interrupt flag and exit

If the method signature cannot declare `InterruptedException`, catch the exception, restore the interrupt status, and exit or convey a cancelled state:

~~~java
public boolean tryRefresh() {
    try {
        lock.lockInterruptibly();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return false;
    }

    try {
        refreshInternalState();
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

Do not continue executing work as if no interrupt occurred after catching and ignoring the exception. Doing so erases the signal that the calling layer or framework may need to terminate the task.

### 6.3. Do not use the interrupt flag as a substitute for lock ownership

`Thread.currentThread().isInterrupted()` only reports the interrupt status. It does not prove the thread owns a lock. Only control flow following a successful lock acquisition decides whether `unlock()` may be called.

## 7. Comparing lock, lockInterruptibly, and tryLock

| Criterion | `lock()` | `lockInterruptibly()` | `tryLock(timeout, unit)` |
| --- | --- | --- | --- |
| Waits if lock is busy | Yes, unbounded time. | Yes, until acquired or interrupted. | Yes, at most the deadline. |
| Response to interrupt while waiting | Does not cancel waiting; interrupt flag is preserved. | Throws `InterruptedException` and clears interrupt flag. | Throws `InterruptedException` and clears interrupt flag. |
| May fail to acquire lock | Only if the thread does not proceed or the process stops outside this mechanism. | When interrupted before acquiring. | When timeout expires, returns `false`. |
| Return value | None. | None. | `boolean`. |
| Best suited for | Critical sections that must wait until the lock is available. | Tasks that can be cancelled while waiting for a lock. | Needing a lock wait deadline and a branch to handle acquisition failure. |

Example using timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

boolean acquired = false;
try {
    acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return;
    }
    updateState();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} finally {
    if (acquired) {
        lock.unlock();
    }
}
~~~

`tryLock(timeout, unit)` is useful when infinite waiting is unacceptable. On timeout, the caller can return a busy error, move the task to another queue, or retry according to policy. Do not automatically retry in a tight loop without backoff, as that can increase lock contention.

Note there is a parameterless `tryLock()` overload. With a fair `ReentrantLock`, the parameterless overload can acquire the lock even when other threads are waiting; the timed overload obeys the lock's fairness policy.

## 8. Combining interrupts with Future.cancel(true)

A practical use case is submitting a task to an `ExecutorService` and having the caller cancel it:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedTask implements Callable<String> {
    private final Lock lock;
    private final CountDownLatch enteringAcquire;

    LockedTask(Lock lock, CountDownLatch enteringAcquire) {
        this.lock = lock;
        this.enteringAcquire = enteringAcquire;
    }

    public String call() throws Exception {
        enteringAcquire.countDown();
        lock.lockInterruptibly();
        try {
            return "Đã lấy khóa và xử lý";
        } finally {
            lock.unlock();
        }
    }
}

public class CancelWhileWaitingDemo {
    public static void main(String[] args) throws Exception {
        final Lock lock = new ReentrantLock();
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch enteringAcquire = new CountDownLatch(1);

        lock.lock();
        try {
            Future<String> future = executor.submit(
                    new LockedTask(lock, enteringAcquire));

            // Chờ worker đi tới ngay trước thao tác lấy khóa.
            enteringAcquire.await();
            // Interrupt có thể đến ngay trước hoặc trong lúc chờ lấy khóa.
            future.cancel(true);
        } finally {
            lock.unlock();
            executor.shutdown();
        }
    }
}
~~~

In the example, the main thread holds the lock. `CountDownLatch` ensures the caller only sends the cancel request after the worker has reached just before the lock acquisition operation. Depending on scheduling, the interrupt may arrive right before `lockInterruptibly()` starts or while the call is waiting; either case causes the interruptible acquire operation to terminate with `InterruptedException`. The worker did not acquire the lock so it does not call `unlock()`.

`cancel(true)` is a cancellation request, not a forced thread termination. If the task has already acquired the lock and is running the critical section, it must check/respond to interrupts at safe cancellation points. Do not let a task write partial data and exit without restoring business invariants.

In real applications, avoid holding a lock on the coordinating thread longer than necessary. The example above holds the lock intentionally to illustrate a worker being cancelled while waiting.

## 9. Fairness and waiting order

`ReentrantLock` supports a fairness option:

~~~java
Lock fairLock = new ReentrantLock(true);
Lock nonFairLock = new ReentrantLock(false);
~~~

- A non-fair lock may allow a newly arriving thread to acquire the lock ahead of waiting threads, usually optimizing throughput.
- A fair lock prioritizes threads waiting longer in queue order, helping reduce the risk of some threads being starved.
- Fairness does not guarantee absolute application execution order or OS scheduler fairness.
- If the lock is free, `lockInterruptibly()` can acquire immediately even if fairness is enabled.

Do not enable fairness merely to get ordered log output. Fairness is a policy for serving threads waiting to acquire a lock; it does not replace business ordering or an application-level FIFO queue.

## 10. Distinguishing interrupts when acquiring a Lock vs. waiting on a Condition

`Condition` is bound to a `Lock` and allows threads to wait on a logical condition. Both operations can be interrupted, but they have different semantics:

| Operation | Precondition | When interrupted |
| --- | --- | --- |
| `lockInterruptibly()` | The thread does not own the lock yet and needs to acquire it. | Terminates waiting to acquire the lock with `InterruptedException`; the thread has not acquired the lock. |
| `Condition.await()` | The thread must currently own the associated lock. | Releases the lock when starting to wait; on interrupt, must reacquire the lock before throwing `InterruptedException`. |

Condition waiting example:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final Lock lock = new ReentrantLock();
final Condition changed = lock.newCondition();
boolean ready;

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
~~~

`await()` must be called while holding the corresponding lock. It releases the lock while waiting and reacquires it before returning or throwing an exception. Use a `while` loop to recheck the condition after waking up, because Condition allows spurious wakeups and a signal may have been meant for another thread.

If an interrupt occurs while `await()` is waiting, the method throws `InterruptedException` after reacquiring the lock. Consequently, the `finally` block still needs to call `unlock()`. This differs from `lockInterruptibly()` throwing an exception before acquiring, in which case `unlock()` must not be called.

## 11. Memory visibility and critical section scope

An unlock on a `Lock` object happens-before a subsequent successful lock on the same lock object. This helps publish changes made inside the critical section to threads that acquire the lock afterward.

Example:

~~~java
private final Lock lock = new ReentrantLock();
private int state;

public void update() {
    lock.lock();
    try {
        state = 42;
    } finally {
        lock.unlock();
    }
}

public int read() {
    lock.lock();
    try {
        return state;
    } finally {
        lock.unlock();
    }
}
~~~

When every access to `state` obeys the same lock, reads can see updates published by a prior unlock. If an access path reads or writes `state` without acquiring the same lock, this guarantee does not automatically apply to that path.

Do not hold a lock longer than necessary. Avoid calling network services, waiting on I/O, or executing uncontrolled callbacks inside a critical section; long lock hold times increase latency and contention for other threads.

## 12. Common mistakes

| False assumption | Reality |
| --- | --- |
| `lock()` automatically stops waiting when the thread is interrupted. | `lock()` is not interruptible; use `lockInterruptibly()` or `tryLock(timeout, unit)` when waiting must be cancellable. |
| Catching `InterruptedException` and ignoring it is safe. | The exception clears the interrupt flag; propagate it, restore the flag, or exit per cancellation policy. |
| `unlock()` can be called in every finally block. | Only unlock if lock acquisition succeeded and the thread owns the lock. |
| `cancel(true)` forcibly terminates the task. | It requests an interrupt; the task and blocking APIs must cooperate. |
| `lockInterruptibly()` and `Condition.await()` have the same lock state when throwing an exception. | When lockInterruptibly throws before acquire, the thread does not own the lock; await reacquires the lock before throwing. |
| A fair lock guarantees threads run in absolute order. | It prioritizes the lock wait queue, not the entire system execution schedule. |
| A lock automatically protects all accesses to data. | Only access paths following the locking protocol are protected. |

## 13. Self-check exercises

**Question 1.** When thread B is waiting for a lock using `lockInterruptibly()` and receives an interrupt, what happens?

**Answer:** The call throws `InterruptedException` and terminates waiting; B does not own the lock. The interrupt status is cleared when the exception is thrown.

**Question 2.** Does `lock()` throw `InterruptedException` when a waiting thread is interrupted?

**Answer:** No. `lock()` does not support cancelling waiting via interrupt; the interrupt flag is preserved while the thread continues waiting to acquire the lock.

**Question 3.** Why must `unlock()` be called in `finally` after acquiring a lock successfully?

**Answer:** To release the lock on all exit paths, including when the critical section throws an exception or returns early.

**Question 4.** If `lockInterruptibly()` throws an exception before acquiring the lock, may `unlock()` be called?

**Answer:** No. The thread does not own the lock; calling unlock can throw `IllegalMonitorStateException`.

**Question 5.** What does `tryLock(1, TimeUnit.SECONDS)` returning `false` mean?

**Answer:** The wait deadline expired without the thread acquiring the lock. The caller must handle the non-acquired branch.

**Question 6.** If `Condition.await()` is interrupted, does the thread own the lock when the exception is thrown?

**Answer:** Yes. Await releases the lock while waiting, but reacquires the lock before throwing `InterruptedException`.

**Question 7.** Does `Future.cancel(true)` guarantee that a running task stops immediately?

**Answer:** No. It requests an interrupt; the task needs to respond to the signal at safe cancellation points and must not ignore interrupts.

## Remember

`lockInterruptibly()` allows a thread to terminate waiting to acquire a lock when receiving an interrupt, making it suitable for cancellable tasks or tasks with deadlines. `lock()` is not interruptible; `tryLock(timeout, unit)` adds a wait time limit. If `lockInterruptibly()` throws `InterruptedException`, the thread does not own the lock and must not call `unlock()`; if catching the exception without propagating it, restore the interrupt flag or exit per cancellation policy. After successful acquisition, always unlock in `finally`. Distinguish this from `Condition.await()`: await releases the lock while waiting, but reacquires it before returning or throwing an exception.

### Reference materials

- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): lock contract, lockInterruptibly, tryLock, and memory synchronization effects.
- [Java SE API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): interruptible acquisition behavior, reentrancy, and fairness.
- [Java SE API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, and interrupt behavior while waiting on conditions.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): task cancellation request and interrupt.
- [Java SE API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status and methods to check/reset the interrupt flag.
