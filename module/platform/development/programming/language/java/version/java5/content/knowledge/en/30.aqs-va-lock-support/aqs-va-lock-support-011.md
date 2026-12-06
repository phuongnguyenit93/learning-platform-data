# Verifying Memory Contracts, Liveness, and Wait Cancellation

`AbstractQueuedSynchronizer` (AQS) and `LockSupport` are the foundation of many synchronization mechanisms in Java. AQS manages synchronization state and the queue of waiting threads; LockSupport provides low-level `park`/`unpark` operations to pause and wake threads. When using these mechanisms, you must understand three distinct contracts: **how data is published between threads, how a thread can make progress, and how waiting is cancelled via interrupt or timeout**.

You cannot infer that because a thread was woken up data is automatically safe, that a FIFO wait queue guarantees threads run in exact order, or that an interrupt will stop a task immediately. This lesson explains those limits and how to use current APIs in modern Java.

This lesson belongs to the **AQS and LockSupport** chapter of module `JAVA_VERSION_JAVA5`. The content focuses on the public contracts of AQS, LockSupport, Lock/Condition, and thread-coordination primitives. There is no need to build low-level synchronizers yourself if `Lock`, `Semaphore`, `CountDownLatch`, or `BlockingQueue` already meets requirements.

## 1. Roles of AQS and LockSupport

The two components have different responsibilities:

| Component | Responsibility |
| --- | --- |
| `AbstractQueuedSynchronizer` | Framework for building locks and synchronizers based on atomic state and a waiting thread queue |
| `LockSupport` | `park`/`unpark` primitive to block and wake a single thread |
| `ReentrantLock`, `Semaphore`, `CountDownLatch` | High-level abstractions that already implement specific synchronization policies |

AQS supports **exclusive** mode (one thread owns synchronization access) and **shared** mode (multiple threads can be granted access together depending on state). Subclasses define the meaning of state and acquire/release conditions; AQS handles queue management and waiting mechanisms.

LockSupport is not a lock or a work queue. It does not check business conditions itself, does not protect a data structure, and does not replace `volatile`, atomic variables, or locks.

## 2. Memory contract: waking a thread does not mean publishing data

When one thread writes data and wakes another thread, the receiving thread needs an appropriate memory ordering relationship to observe the new data. Merely calling `unpark(thread)` and then calling `park()` is not a substitute for a synchronization variable.

The `LockSupport` Javadoc requires using a `volatile` or atomic variable to control when park/unpark happens. Ordering between park/unpark calls is preserved with respect to volatile accesses, though not necessarily with respect to plain variable accesses. Therefore, publish the predicate using volatile or atomic:

```java
import java.util.concurrent.locks.LockSupport;

final class Gate {
    private volatile boolean open;
    private volatile Thread waiter;

    void awaitOpen() throws InterruptedException {
        Thread current = Thread.currentThread();
        waiter = current;
        try {
            while (!open) {
                if (Thread.interrupted()) {
                    throw new InterruptedException();
                }
                LockSupport.park(this);
            }
        } finally {
            waiter = null;
        }
    }

    void open() {
        open = true;
        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

In this single-waiter example, `open` is a volatile predicate. If `open()` runs before the thread calls `park`, the waiter reads `open == true` and does not park. If `open()` runs after the waiter checks the predicate yet before the waiter parks, the permit from `unpark` is retained and the next park returns. The example supports only one waiter; a multi-waiter registry needs an appropriate waiter-management mechanism.

If data is written to a plain field and only `unpark` is used to notify, there is no corresponding memory visibility guarantee. Use a volatile/atomic predicate, or use lock/unlock with a clear synchronization contract.

## 3. Memory semantics of AQS state

AQS uses an atomic `int` state value as its core synchronization state. Subclasses access state via:

- `getState()`
- `setState(int)`
- `compareAndSetState(int, int)`

These state operations have atomic/volatile synchronization semantics. However, AQS only tracks that `int` state in its synchronization mechanism. If the subclass has additional fields, the subclass must ensure reads/writes of those fields are safe using an appropriate synchronization protocol.

Example illustrating the state idea of an exclusive synchronizer:

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

final class SimpleMutex extends AbstractQueuedSynchronizer {
    @Override
    protected boolean tryAcquire(int ignored) {
        if (compareAndSetState(0, 1)) {
            setExclusiveOwnerThread(Thread.currentThread());
            return true;
        }
        return false;
    }

    @Override
    protected boolean tryRelease(int ignored) {
        if (getState() == 0
                || getExclusiveOwnerThread() != Thread.currentThread()) {
            throw new IllegalMonitorStateException();
        }
        setExclusiveOwnerThread(null);
        setState(0);
        return true;
    }

    void lock() {
        acquire(1);
    }

    void unlock() {
        release(1);
    }
}
```

This is a non-reentrant synchronizer sketch to illustrate state's role; normal applications should use `ReentrantLock`. The example shows state `0/1` updated via CAS and release. Additional fields such as owner must be updated consistently with ownership rules; do not expand the example into a production synchronizer without thoroughly specifying reentrancy, fairness, interrupts, serialization, and contention cases.

## 4. Memory consistency of Lock and high-level synchronizers

The `Lock` API specifies that successful lock/unlock operations have the same memory synchronization effects as monitor lock/unlock. Changes made before a thread releases a lock are published to a thread that acquires the same lock afterward.

Several similar contracts in `java.util.concurrent`:

| Mechanism | Data publication relationship |
| --- | --- |
| `Lock` | A successful unlock happens-before the next successful lock on the same lock |
| `Semaphore` | Actions before `release()` happen-before actions after a corresponding successful `acquire()` |
| `CountDownLatch` | Actions before `countDown()` happen-before actions after `await()` returns successfully |
| `BlockingQueue` | Actions before placing an element into the queue happen-before actions after another thread accesses or removes that element |
| `volatile` | A write to a volatile field happens-before a subsequent corresponding volatile read |

Use high-level abstractions to obtain documented memory contracts. Do not invent data-publication protocols based on assumptions about CPU ordering or JVM implementation details.

## 5. Permit of `LockSupport`

Each thread has at most one permit for `LockSupport`:

- `unpark(thread)` makes that thread's permit available if not already present.
- If the thread is parked, it is woken up.
- If the thread is not yet parked, the next `park` can return immediately and consume the permit.
- Multiple `unpark` calls before the permit is consumed do not accumulate into multiple permits.

This is not a `Semaphore` with an incrementing permit count. A single `unpark` does not correspond to a message stored in a queue.

Example:

```java
Thread worker = new Thread(() -> {
    LockSupport.park();
    System.out.println("park đã trở về");
});

worker.start();
LockSupport.unpark(worker);
```

If `unpark` occurs before worker calls `park`, the permit is retained so that `park` call does not block. However, do not use the permit as an event counter; if counting is needed, store the predicate/count in an atomic or use a suitable `Semaphore`/queue.

## 6. `park()` can return for many reasons

`park()` does not indicate the reason it returned. The reasons include:

1. Another thread called `unpark` for the current thread.
2. The current thread was interrupted.
3. A spurious return occurred.

With `parkNanos`, there is also the case where the wait duration expired. With `parkUntil`, the deadline arriving also causes the call to return.

Therefore, always call park in a loop that re-checks the predicate:

```java
while (!canProceed()) {
    LockSupport.park(this);
}
```

Do not write logic like "park returned, meaning a signal was received and we can proceed". The thread may proceed only when the shared condition actually allows it.

## 7. Using blocker to aid diagnostics

Overloads accepting a blocker are recommended:

- `park(Object blocker)`
- `parkNanos(Object blocker, long nanos)`
- `parkUntil(Object blocker, long deadline)`

The blocker describes the synchronization object causing the thread to wait. Monitoring tools can read the blocker via `LockSupport.getBlocker(thread)` to help diagnose why a thread is parked.

```java
LockSupport.park(this);
```

Here `this` is typically the synchronizer managing the waiting thread. The blocker is strictly for observation; it is not a lock, does not protect state, and does not alter permit semantics.

## 8. Cancelling waiting via interrupt

`LockSupport.park()` does not throw `InterruptedException`. If a thread is interrupted, park returns and the interrupt status remains set. The caller must check the status or use `Thread.interrupted()` if it wants to read and clear the status to convert it into `InterruptedException`.

```java
while (!condition.get()) {
    LockSupport.park(this);
    if (Thread.currentThread().isInterrupted()) {
        return; // Hợp đồng của phương thức chọn dừng khi bị interrupt.
    }
}
```

If your API declares `throws InterruptedException`, you can turn the signal into an exception:

```java
while (!condition.get()) {
    LockSupport.park(this);
    if (Thread.interrupted()) {
        throw new InterruptedException();
    }
}
```

`Thread.interrupted()` checks and clears the current thread's interrupt flag. Use this only when the method is converting the signal into an exception or intentionally handling the interrupt. If only exiting the method without throwing an exception, normally preserve status via `isInterrupted()` and let the caller decide.

## 9. Timed waiting with `parkNanos`

`parkNanos(blocker, nanos)` bounds the block time of a single call, yet it can still return early due to unpark, interrupt, or spurious return. Therefore, callers need to compute a deadline and re-check the predicate:

```java
boolean awaitDone(AtomicBoolean done, long timeoutNanos)
        throws InterruptedException {
    long deadline = System.nanoTime() + timeoutNanos;

    while (!done.get()) {
        if (Thread.interrupted()) {
            throw new InterruptedException();
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            return false;
        }

        LockSupport.parkNanos(this, remaining);
    }
    return true;
}
```

The example assumes the method is inside a synchronizer whose blocker is `this`. The deadline is based on `System.nanoTime()` to measure elapsed duration; do not use a wall-clock such as `System.currentTimeMillis()` for relative timeouts because the wall-clock can be adjusted.

`parkUntil(blocker, deadlineMillis)` uses an absolute deadline in milliseconds since the Epoch. Choose it when the business requirement truly has an absolute timestamp; for relative timeouts, normally use `parkNanos` and `System.nanoTime()`.

A park timeout only bounds the wait time as measured by the thread. It does not guarantee the scheduler will run the thread immediately when the timeout expires, nor does it bound processing time after the thread wakes up.

## 10. Avoiding lost signals: predicate is the source of truth

A proper protocol does not rely on the count of park/unpark calls, but on shared state:

```text
Waiter                                Signaller
  |                                      |
  | công bố waiter                       |
  | đọc predicate = false                |
  |                                      | ghi predicate = true
  |                                      | unpark(waiter)
  | park()                               |
  |                                      |
  | thức dậy hoặc trở về giả              |
  | đọc lại predicate                    |
  | predicate = true -> tiếp tục          |
```

If the signaler publishes the predicate first and only then unparks, the waiter does not depend on whether the unpark call occurs before or after park: either the waiter sees the predicate is already true, or the permit causes park to return. The volatile/atomic predicate is the source of truth; the permit is only the wakeup mechanism.

Do not place another unrelated park operation between the unpark call and the park expecting that permit. There is only one permit and it can be consumed by an intervening park. The Javadoc also warns that using an intermediate park, including indirectly via class loading, can cause an unpark to be consumed unexpectedly.

## 11. Wait cancellation when using `Lock`

The `Lock` API has acquire forms with different interrupt contracts:

| Method | Behavior when thread is interrupted while waiting |
| --- | --- |
| `lock()` | Does not cancel waiting merely due to interrupt; thread keeps waiting to acquire the lock |
| `lockInterruptibly()` | Cancels waiting and throws `InterruptedException` |
| `tryLock()` | Tries immediately, does not wait |
| `tryLock(timeout, unit)` | Waits up to timeout and can throw `InterruptedException` |

Example using cancellable acquire:

```java
lock.lockInterruptibly();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

If the thread is interrupted before or while waiting for the lock, `lockInterruptibly()` throws an exception and does not enter the `try` block protecting the critical section. If the lock was acquired, the `finally` block ensures release.

Choose `lock()` when policy requires waiting until the lock is acquired regardless of interrupts during the wait. Choose `lockInterruptibly()` when shutdown, cancellation, or deadlines must be able to cancel the wait.

## 12. `Condition.await()` is also a wait cancellation point

`Condition.await()` releases the associated lock while waiting. When signaled or interrupted, the thread must reacquire the lock before the method returns or throws an exception:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    consumeReadyState();
} catch (InterruptedException e) {
    // await đã reacquire lock trước khi ném exception.
    Thread.currentThread().interrupt();
    return;
} finally {
    lock.unlock();
}
```

The predicate must sit inside a `while` loop because the thread can wake spuriously or the condition may have changed before it reacquires the lock. If an interrupt occurs during await, the exception is thrown and the interrupt status is cleared; the example restores the status before leaving the method.

Do not call `Condition.signal()` as a substitute for updating the predicate. Update state under the lock, then signal the appropriate waiter.

## 13. AQS has a FIFO queue but does not guarantee FIFO execution

AQS manages waiting threads in a FIFO queue. However, three things must be separated:

1. **Queue entry order:** threads that fail to acquire can be placed into the queue.
2. **Acquire eligibility:** the subclass decides success conditions in `tryAcquire` or `tryAcquireShared`; a non-fair policy may let new threads barge ahead of waiters.
3. **CPU scheduling:** after acquire succeeds, the scheduler still decides which thread runs and for how long.

Therefore, a FIFO wait queue does not mean:

- Every thread acquires successfully in strict FIFO order.
- Every thread runs immediately upon reaching the head of the queue.
- There is an upper bound on wait time.
- Work completion order matches arrival order.

If fair acquisition is needed, use a synchronizer that supports fairness such as `new ReentrantLock(true)` or `new Semaphore(permits, true)`. Even fair mode does not create deadlines or scheduler guarantees.

## 14. Progress: blocking, lock-free, and wait-free

Three concepts describe progress properties of concurrent algorithms:

| Property | Meaning |
| --- | --- |
| Blocking | A thread stalled inside a critical section can prevent other threads from making progress |
| Lock-free | Under contention, at least one operation continues to complete; an individual thread may still retry or starve |
| Wait-free | Every operation completes within a bounded finite number of steps, regardless of what other threads do |

AQS-based locks are typically blocking mechanisms: waiting threads are parked until they have a chance to reacquire. CAS inside AQS does not turn the entire lock into a lock-free construct; the external abstraction can still block.

A simple CAS loop can be lock-free yet not wait-free. One thread can repeatedly lose CAS against other threads. You must not infer that every thread finishes within a bounded number of attempts merely because an algorithm does not use monitors.

## 15. Timeout only bounds waiting, not execution timing

APIs such as `tryLock(timeout, unit)`, `Condition.await(timeout, unit)`, `parkNanos`, and `Semaphore.tryAcquire(timeout, unit)` bound wait duration per the API contract. They do not guarantee:

- That the thread is scheduled to run at the exact moment timeout expires.
- That post-acquire work completes before the deadline.
- That an entire phase or request ends within the same timeout.
- That another thread will release the lock before a specific point in time.

For business deadlines, use one shared deadline based on `System.nanoTime()` across consecutive wait steps. Do not reset the full timeout on each retry, because total time can exceed the original budget.

## 16. Task-level cancellation does not forcibly stop code

`Future.cancel(true)` requests task cancellation and, if the task is running, requests interrupting the executing thread. This is a cooperative signal; the task must check interrupts or call blocking APIs that respond to interrupts.

```java
Future<?> future = executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneBoundedUnitOfWork();
    }
});

// Tầng điều phối yêu cầu task dừng.
future.cancel(true);
```

If the task is waiting in `lockInterruptibly()`, `Condition.await()`, or `BlockingQueue.take()`, an interrupt can terminate the call with `InterruptedException`. If the task is running a computation loop that never checks interrupts, it can continue even after the future is cancelled.

Cancellation does not roll back side effects that already occurred and does not automatically release resources that the task does not manage via `finally`/`try-with-resources`. Design explicit cancellation checkpoints, cleanup, and result states.

## 17. When should you extend AQS yourself?

`AbstractQueuedSynchronizer` is a low-level framework for implementing new synchronizers. Only consider it when standard abstractions do not meet the required contract and you can clearly specify:

- What state is represented by the atomic value?
- What are the acquire/release conditions in exclusive or shared mode?
- When does a release allow waiters to resume trying to acquire?
- Is fairness necessary?
- Are waits interruptible and timed?
- Are condition queues needed?
- How are auxiliary fields published and protected?

For normal needs, prefer `ReentrantLock`, `ReentrantReadWriteLock`, `Semaphore`, `CountDownLatch`, `CyclicBarrier`, `Phaser`, and `BlockingQueue`. They already provide widely tested synchronization contracts.

If you truly create a custom synchronizer, you must test race conditions, interrupts, timeouts, cancellation, reentrancy if any, fairness, and memory visibility. Do not copy a short AQS snippet and treat it as a complete production lock.

## 18. Common mistakes

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Thinking `unpark` automatically publishes all plain fields | Woken thread may not see data under the desired contract | Use volatile/atomic predicates or locks |
| Treating `park()` returning as having been signaled | Ignores spurious returns or interrupts | Re-check the predicate in a loop |
| Treating permit as a counter | Multiple unparks do not accumulate into multiple permits | Use Semaphore or queue if counting is needed |
| Parking without passing a blocker | Hard to observe why a thread is waiting | Use overloads with a blocker |
| Using `lock()` when cancellation is needed | Thread keeps waiting even when interrupted | Use `lockInterruptibly()` or timed `tryLock` |
| Catching `InterruptedException` and ignoring it | Task no longer respects stop requests | Propagate it, or restore status and exit |
| Thinking AQS's FIFO queue is FIFO execution | Confuses queue order with acquire policy and CPU scheduling | Check synchronizer fairness and scheduler limits |
| Thinking CAS inside AQS makes the lock lock-free | Threads can still block while waiting for the lock | Distinguish internal algorithm from external progress contract |
| Retrying timeouts with unlimited fresh budgets | Total time exceeds deadline | Use a shared deadline and compute remaining time |
| Calling `Future.cancel(true)` and assuming the task stopped | Task may ignore interrupts | Write interrupt-aware tasks and clean up properly |
| Using AQS for needs with standard abstractions | Increases synchronization bug and maintenance risk | Prefer Lock, Semaphore, Latch, Phaser, or Queue |

## 19. Practice exercises

### Exercise 1: Is data published by unpark?

Thread A writes `int result = 42` to a plain field and calls `LockSupport.unpark(threadB)`. Thread B returns from `park()` and reads `result`.

**Question:** Relying solely on unpark/park, can you conclude thread B sees 42?

**Answer:** No. Use a volatile/atomic variable to publish the predicate or a lock with a memory consistency contract; park/unpark does not replace plain-field publication mechanisms.

### Exercise 2: Unpark occurs before park

Thread A calls `unpark(B)` before B calls `park()`.

**Answer:** B's permit is retained; the next park call can return immediately and consume the permit. There is only one permit; it does not accumulate into a counter.

### Exercise 3: Park returns yet the predicate is still false

Thread B calls `park()` and returns even though no thread called unpark.

**Answer:** This can be a spurious return or an interrupt. B must re-check the predicate and interruption policy before continuing or parking again.

### Exercise 4: Choosing an acquire API

A request waiting for a lock must be cancelled when the caller times out or shuts down.

**Hint:** Use `lockInterruptibly()` or `tryLock(timeout, unit)`; design the caller to propagate interrupts/cancellation and clean up.

### Exercise 5: Future cancelled yet task keeps running

A task runs a computation loop without checking interrupts. The caller calls `future.cancel(true)`.

**Answer:** Cancel requests an interrupt but does not forcibly stop code. The task must check interrupts or use interruptible blocking operations, then terminate itself and clean up.

## 20. Rules for applying in modern Java

1. Use AQS to understand synchronizer foundations or build custom primitives when truly needed; prefer high-level APIs for applications.
2. Use volatile/atomic predicates to coordinate with `LockSupport`; do not rely on unpark to publish plain fields.
3. Treat the permit as a binary state of at most one, not an event counter.
4. Always park inside a predicate-checking loop because park can return due to unpark, interrupt, timeout, or spurious return.
5. Use park overloads with a blocker to support diagnostics.
6. Distinguish park preserving interrupt status from interruptible APIs that throw `InterruptedException` and typically clear status when throwing.
7. Choose `lockInterruptibly()` or timed `tryLock` when waiting must be cancellable; `lock()` does not respond to interrupts while waiting.
8. Do not confuse AQS's FIFO wait queue with FIFO acquire, CPU scheduling, or deadlines.
9. Distinguish blocking, lock-free, and wait-free; CAS in an implementation does not automatically change the abstraction's progress contract.
10. Treat `Future.cancel(true)` as a cooperative cancellation request; tasks must respond to interrupts and clean up.

## API reference documentation

- [LockSupport — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [AbstractQueuedSynchronizer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html)
- [Lock — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [java.util.concurrent — Memory Consistency Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)

Properly verifying memory contracts, liveness, and wait cancellation avoids dangerous assumptions when building multithreaded synchronization. Use volatile/atomic predicates as the source of truth, choose acquire APIs with interrupts/timeouts matching requirements, and only use AQS/LockSupport directly when high-level abstractions cannot adequately express the required policy.
