# ConditionObject and Synchronizer Condition Support

## 1. What problem does ConditionObject solve?

An exclusive synchronizer often needs two queues for different purposes:

- **Synchronization queue:** threads contending to acquire the lock.
- **Condition queue:** threads that already acquired the lock but must temporarily wait on a predicate over shared state.

`AbstractQueuedSynchronizer` (AQS) provides the foundation for building synchronizers based on a state and a thread-queueing mechanism. AQS's `ConditionObject` class implements `Condition`, allowing an exclusive-mode synchronizer to create wait conditions bound to that synchronizer itself.

For example, a mutex protects the variable `ready`. A thread calls `await()` while `ready` is still false. Another thread acquires the mutex, changes `ready` to true, and then calls `signalAll()`. The waiting thread is transferred to the synchronization queue and must reacquire the mutex before continuing.

`ConditionObject` is not an independent wait utility and does not protect data by itself. It relies on the contract of the synchronizer that created it. If the synchronizer cannot completely release exclusive access and reacquire that exact state, `await()` cannot work properly.

## 2. AQS and the two synchronization modes

AQS manages synchronization state via an `int` value and acquire/release operations. Depending on design, a synchronizer can support:

| Mode | Meaning | API examples |
| --- | --- | --- |
| Exclusive | One thread holds access at a time | `ReentrantLock`, write lock of `ReentrantReadWriteLock` |
| Shared | Multiple threads can acquire access together | `Semaphore`, `CountDownLatch`, read lock |

AQS subclasses define the rules for acquiring and releasing access through hooks such as `tryAcquire`, `tryRelease`, `tryAcquireShared`, and `tryReleaseShared`.

`ConditionObject` supports **exclusive** mode. A condition needs to know whether the current thread exclusively owns the synchronizer, must release that access while waiting, and must reacquire it before continuing. A shared right can be held by multiple threads at once, so it does not satisfy this exclusive condition contract.

That does not mean every AQS subclass automatically has conditions. The synchronizer must provide the proper exclusive behaviors and expose conditions per its contract. Synchronizers that only use shared mode such as `Semaphore` and `CountDownLatch` do not provide `ConditionObject` in this way.

## 3. Contract that ConditionObject requires from the synchronizer

An AQS-based condition implementation requires the following behaviors:

1. **Identify exclusive ownership:** `isHeldExclusively()` must return true only when the current thread owns the synchronizer according to the proper rules.
2. **Completely release state while waiting:** `await()` saves the current synchronization state and then releases exclusive access so another thread can acquire access and modify the predicate.
3. **Reacquire the exact state before returning:** upon signal, timeout, or interruption, the waiter must reacquire the synchronizer with the saved state before the condition call finishes.
4. **Guard signal operations:** `signal()` and `signalAll()` may only be called when the current thread holds exclusive access.

In AQS, `ConditionObject` uses the synchronizer's acquire/release mechanisms. When waiting, it releases the saved state; when resuming, it reacquires that state. The concrete implementation of the queues is a JDK internal detail; application code should rely on the API contract, not depend on node structures or internal field names.

### 3.1. Role of each hook

| Hook or operation | Responsibility |
| --- | --- |
| `tryAcquire(int)` | Attempt to acquire exclusive access with the state argument |
| `tryRelease(int)` | Release access; return true when exclusive state has been released |
| `isHeldExclusively()` | Check whether the current thread currently holds exclusive access |
| `acquire(int)` | AQS mechanism that waits until access is acquired |
| `release(int)` | AQS mechanism that releases access and wakes the appropriate successor |
| `new ConditionObject()` | Create a wait set for a predicate |

For a reentrant synchronizer, the state argument saved when waiting can be the lock hold count. `tryRelease(savedState)` must release all current holds; after the waiter is woken up, `tryAcquire(savedState)` must restore that exact hold count. Releasing only once while the thread holds the lock multiple times will leave the waiter holding access and can block other writers.

## 4. Condition queue and synchronization queue

A waiter on a condition is not yet a thread contending for access in the synchronization queue. It is only transferred to the synchronization queue upon a signal or when waiting ends due to interruption/timeout.

```text
                 Thread giữ exclusive lock
                           |
                    kiểm tra predicate
                           |
             predicate chưa thỏa mãn
                           |
                      await()
                           |
             lưu state và nhả hoàn toàn
                           |
                 Condition wait queue
                           |
           signal() / signalAll() / timeout
                           |
             chuyển waiter sang sync queue
                           |
                 chờ acquire lại lock
                           |
                await() mới trả về
```

`signal()` does not hand synchronizer ownership immediately to the waiter. The signaling thread still holds the lock until it releases it itself. The waiter is moved to the synchronization queue and must contend to acquire the lock according to the synchronizer's policy.

Each `ConditionObject` has its own wait set. A synchronizer can create multiple conditions to group waiters by predicate, such as `notEmpty`, `notFull`, or `stateChanged`.

## 5. Example: a minimal AQS mutex with ConditionObject

This example illustrates the AQS contract, not to replace `ReentrantLock` in normal applications. The mutex is intentionally designed to be **non-reentrant**: a thread already holding the mutex that calls `lock()` again will not obtain the lock a second time.

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;
import java.util.concurrent.locks.Condition;

public final class SimpleMutex {
    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newCondition();
    }

    private static final class Sync extends AbstractQueuedSynchronizer {
        @Override
        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException("acquires must be 1");
            }

            Thread current = Thread.currentThread();
            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(current);
                return true;
            }
            return false;
        }

        @Override
        protected boolean tryRelease(int releases) {
            if (releases != 1
                    || getState() != 1
                    || getExclusiveOwnerThread() != Thread.currentThread()) {
                throw new IllegalMonitorStateException();
            }

            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        @Override
        protected boolean isHeldExclusively() {
            return getState() == 1
                    && getExclusiveOwnerThread() == Thread.currentThread();
        }

        Condition newCondition() {
            return new ConditionObject();
        }
    }
}
```

Key points:

- `tryAcquire(1)` succeeds only when CAS transitions state from 0 to 1.
- Upon acquiring the lock, the synchronizer records the exclusive owner thread.
- `tryRelease(1)` allows only the owner to release the lock and sets state back to 0.
- `isHeldExclusively()` enables `ConditionObject` to verify that the thread calling `await` or `signal` owns the mutex.
- `newCondition()` creates a condition bound to that `Sync` instance itself.

This minimal example does not handle fairness, reentrancy, serialization, or all production policies. If you need a general-purpose lock, use `ReentrantLock`; writing custom AQS only makes sense when building a synchronization abstraction with custom requirements that can be thoroughly verified.

## 6. Using ConditionObject through the Condition interface

Callers should work with the `Condition` interface, without depending directly on the `ConditionObject` implementation class.

```java
import java.util.concurrent.locks.Condition;

public final class ReadyGate {
    private final SimpleMutex lock = new SimpleMutex();
    private final Condition readyCondition = lock.newCondition();
    private boolean ready;

    public void awaitReady() throws InterruptedException {
        lock.lock();
        try {
            while (!ready) {
                readyCondition.await();
            }
            useReadyState();
        } finally {
            lock.unlock();
        }
    }

    public void markReady() {
        lock.lock();
        try {
            ready = true;
            readyCondition.signalAll();
        } finally {
            lock.unlock();
        }
    }

    private void useReadyState() {
        // Đọc trạng thái đã được bảo vệ bởi lock.
    }
}
```

`ready` is read and written under the same mutex. `await()` releases the mutex while waiting, allowing `markReady()` to acquire the lock, update state, and signal. When woken up, the waiter reacquires the mutex before exiting `await()`.

### 6.1. Why must the predicate be inside while?

You should not use `if (!ready) await()`. Condition permits spurious wakeups; in addition, a waiter may be signaled yet another thread changes the predicate before the waiter reacquires the lock. Therefore, after every wakeup, the waiter must re-check the condition:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyState();
} finally {
    lock.unlock();
}
```

A signal only indicates that state may have changed, not a guarantee that the predicate is definitely true.

## 7. Rules for signal and signalAll

`ConditionObject.signal()` moves one eligible waiter from the condition queue to the synchronization queue. `signalAll()` moves all current waiters of that condition.

| Operation | Behavior | How to choose |
| --- | --- | --- |
| `signal()` | Wakes one waiter | One waiter can make progress after the change |
| `signalAll()` | Wakes all waiters | Multiple waiters may become eligible or need to exit on close |

These operations require the calling thread to hold exclusive ownership of the synchronizer. Calling signal outside the lock or from a non-owner thread violates the contract and typically throws `IllegalMonitorStateException`.

After signaling, the signaling thread still holds the lock. Waiters can continue only after reacquiring the lock; therefore, update the predicate first and then signal within the same critical section.

Do not use `signal()` if waking only one waiter might not satisfy its predicate while another waiter was already eligible. In scenarios with multiple predicate groups, separate into multiple conditions or use `signalAll()` depending on the protocol.

## 8. await, interruption, and timeout

`Condition` provides several wait forms still applicable in modern Java:

| Method | Meaning |
| --- | --- |
| `await()` | Wait until signaled or a wait-ending event occurs; may throw `InterruptedException` |
| `awaitUninterruptibly()` | Continue waiting despite interrupts; interrupt status is preserved per the API contract |
| `awaitNanos(long)` | Wait up to a duration in nanoseconds and return the remaining time |
| `await(long, TimeUnit)` | Wait up to a duration with a specified unit and return a boolean indicating whether signaled or timed out |

With timed variants, the caller must still check the predicate in a `while` loop. Timing out only ends the wait time; it does not make the predicate true nor cancel external tasks.

When `await()` throws `InterruptedException`, Condition guarantees that the thread has reacquired the synchronizer before the exception is propagated. Therefore, the caller must still release the lock in `finally`:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyState();
} finally {
    lock.unlock();
}
```

If upper API layers can declare `throws InterruptedException`, propagate the cancellation signal. If the exception must be caught, restore the interrupt flag via `Thread.currentThread().interrupt()` and then exit or handle according to the task contract.

## 9. Mandatory requirements for a custom synchronizer to support Condition

A custom synchronizer wanting to provide `ConditionObject` needs to satisfy all of the following conditions:

1. Has an exclusive mode and clearly identifies the owner.
2. `isHeldExclusively()` accurately identifies the owning thread.
3. `tryRelease(savedState)` can release the entire exclusive state saved prior to waiting.
4. `tryAcquire(savedState)` can restore that state after the waiter is woken up.
5. Predicate updates and signaling use the same synchronizer.
6. All paths reading/writing the predicate follow the same synchronization rules.

If any condition is missing:

- `await()` may throw `IllegalMonitorStateException` because the thread does not own the lock.
- The waiting thread may fail to completely release exclusive access, preventing an updater from ever acquiring the lock.
- A woken thread may fail to reacquire the saved state.
- `signal()` may wake the wrong group or fail to produce progress.
- Data may suffer races if the predicate is read/written outside the locking protocol.

In particular, reentrant synchronizers must handle the hold count properly. Suppose a thread holds the lock three times; `await()` must release all three holds so an updater can acquire the lock. Upon resuming, it must reacquire all three holds. An implementation that releases only once will keep holding the lock while waiting and break semantics.

## 10. ConditionObject and standard synchronizers

Not every synchronizer in the JDK supports conditions:

| Synchronizer | Primary mode | Supports Condition? | Reason |
| --- | --- | --- | --- |
| `ReentrantLock` | Exclusive | Yes | Has an owner and supports full release/reacquire |
| `ReentrantReadWriteLock.WriteLock` | Exclusive | Yes | Write lock is exclusive access |
| `ReentrantReadWriteLock.ReadLock` | Shared | No | `newCondition()` is not supported |
| `Semaphore` | Shared permits | No | No exclusive ownership per the Condition contract |
| `CountDownLatch` | Shared wait | No | One-way countdown model, not an exclusive lock |

If an application needs multiple wait predicates on a mutex, `ReentrantLock.newCondition()` is usually the direct choice. There is no need to create an AQS subclass yourself just to have `ConditionObject`.

## 11. LockSupport sits at a lower layer

`LockSupport` provides low-level park/unpark operations:

- `park()` pauses the current thread until unparked, interrupted, or possibly woken without an explicit signal.
- `unpark(thread)` grants a permit to the target thread; the permit can be used to make one subsequent park non-blocking. Permits do not accumulate; multiple unparks before park still leave at most one permit.
- Overloads with blocker or timeout support diagnostics and bounded waiting.

`park()` can also return due to a spurious return. If the thread has been interrupted, park can return immediately without clearing the interrupt flag. Therefore, code using LockSupport directly must check the predicate, permit, and interrupt status in an appropriate loop.

AQS uses the park/unpark mechanism to manage threads waiting to acquire synchronization access. `ConditionObject` coordinates with AQS to manage condition wait sets and transfer waiters back to the sync queue.

You should not cobble together `park()`/`unpark()` to replace `Condition` when waiting on a predicate protected by a lock. `LockSupport` does not itself provide:

- Predicates and state-checking loops.
- Full-release/reacquire lock relationships.
- Condition waiter grouping.
- Owner contracts for signal.

If using `LockSupport` directly, the application must design the state protocol, permits, interrupts, spurious returns, and memory visibility itself. For most applications, `Lock`, `Condition`, `BlockingQueue`, `Semaphore`, or standard synchronizers are easier to verify.

## 12. Memory visibility and happens-before

Condition is not a data-publication mechanism independent of the synchronizer. Memory consistency comes from the lock protocol:

- A thread updates the predicate while holding the exclusive lock.
- The thread calls signal while still holding that lock.
- The waiter is woken up and must reacquire the same synchronizer.
- Changes made prior to releasing the lock are published to the thread that reacquires the lock.

Do not use a plain flag variable read/written outside the lock and expect `signal()` to make those accesses safe. If the predicate spans multiple fields, every field participating in the invariant must be protected by the same protocol or represented by appropriate immutable/atomic state.

## 13. Common mistakes when implementing ConditionObject

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Letting a shared-mode synchronizer create an exclusive condition | Lacks proper owner and full-release contract | Only provide conditions for exclusive mode |
| `isHeldExclusively()` returning true incorrectly | Non-owning thread can await/signal | Check owner and state accurately |
| `tryRelease` releasing only part of state | Updater cannot acquire lock while waiter waits | Completely release the saved state |
| `tryAcquire` failing to restore saved state | Waiter returns with wrong lock hold state | Reacquire the exact saved state |
| Using `if` around `await()` | Spurious wakeup or predicate changes after signal | Use `while` |
| Calling signal before updating predicate | Waiter wakes up yet condition is still false | Update predicate first, signal under the same lock |
| Thinking signal transfers lock ownership | Waiter proceeds before reacquiring | Remember signal only moves the waiter to the sync queue |
| Calling await/signal without holding the right synchronizer | Throws `IllegalMonitorStateException` | Hold the right exclusive lock |
| Using park/unpark like a Condition | Lacks predicate and lock contract | Use Condition or build a complete protocol only when truly needed |
| Writing custom AQS when standard APIs exist | Increases complexity and synchronization risk | Prefer ReentrantLock and JDK synchronizers |

## 14. When should you build a synchronizer on AQS?

Only consider when you need a synchronization primitive with custom semantics that standard APIs cannot clearly express, for example:

- An exclusive lock with a specialized access-granting policy.
- A synchronizer combining multiple states and custom acquire/release rules.
- A synchronization abstraction shared in an infrastructure library that can undergo deep concurrency testing.

Before building your own, consider `ReentrantLock`, `ReentrantReadWriteLock`, `Semaphore`, `CountDownLatch`, `CyclicBarrier`, `Phaser`, and `BlockingQueue`. AQS lets you reuse the wait queue and acquire/release mechanism, but does not prove the subclass's algorithm is correct.

For a custom synchronizer, you must test contention scenarios, interruption, timeouts, reentrancy if any, fairness if promised, serialization if supported, and memory visibility. Concurrency tests should focus on invariants and progress guarantees, not just testing a single sequential run.

## 15. Self-check exercises

### Exercise 1: Which mode does ConditionObject support?

A custom AQS synchronizer implements only shared acquire/release. Can `ConditionObject` be used to wait like an exclusive lock?

**Answer:** No. ConditionObject relies on exclusive ownership, full release, and reacquire of the synchronizer. Shared mode does not satisfy that contract.

### Exercise 2: isHeldExclusively

Why must `isHeldExclusively()` accurately identify the current thread?

**Answer:** `await`, `signal`, and `signalAll` are valid only when the calling thread owns the synchronizer. Incorrect owner checking can allow a thread not holding the lock to operate on the condition.

### Exercise 3: Full release

A reentrant lock is held three times. When `await()` is called, what does the synchronizer need to do?

**Answer:** Save the three-hold state, release all exclusive access so another thread can update the predicate, and then reacquire and restore all three holds before await returns.

### Exercise 4: Does signal hand off the lock immediately?

Thread A calls signal while holding the lock. Can thread B waiting on the condition immediately run inside the critical section?

**Answer:** No. B is moved to the synchronization queue and must wait to reacquire the lock after A releases.

### Exercise 5: Why is while needed?

A thread is signaled, but by the time it reacquires the lock the predicate is false. How to handle it?

**Answer:** Re-check in a while loop and continue awaiting if the predicate is not yet satisfied. Signal is not a guarantee that the predicate is true at the moment the waiter runs.

### Exercise 6: Condition and LockSupport

Why not replace `Condition.await()` with `LockSupport.park()` inside a locked region?

**Answer:** park does not release the lock, does not manage a condition wait set, and does not reacquire the synchronizer. If still holding the lock while parked, an updater may be unable to acquire the lock to change the predicate and unpark.

### Exercise 7: Standard synchronizers

Why does `ReentrantLock` have conditions while `Semaphore` does not?

**Answer:** ReentrantLock has exclusive ownership and supports full release/reacquire. Semaphore primarily manages shared permits and does not provide an exclusive ownership contract for ConditionObject.

### Exercise 8: When not to write custom AQS?

An application only needs a reentrant mutex and two conditions. Where should you start?

**Answer:** Use `ReentrantLock` and call `newCondition()` twice. Only write AQS when there are custom synchronization semantics that standard APIs do not satisfy.

## 16. Reference documentation

- [Java SE 25 API — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): framework for building synchronizers and ConditionObject.
- [Java SE 25 API — AbstractQueuedSynchronizer.ConditionObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.ConditionObject.html): AQS's condition contract.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, timeout, and interruption.
- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): low-level park/unpark.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): exclusive synchronizer with direct Condition support.

**Key takeaway:** ConditionObject is only suitable for exclusive synchronizers that can identify the owner, completely release state on await, and reacquire the exact state before returning. Signal transfers the waiter to the synchronization queue rather than handing off the lock immediately. In typical applications, prefer Condition through ReentrantLock; only build custom AQS when a dedicated synchronization primitive is truly needed.
