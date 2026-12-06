# Template Methods: tryAcquire, tryRelease, and Shared Variants

## 1. What problem does AQS solve?

`AbstractQueuedSynchronizer` (AQS) is a framework in `java.util.concurrent.locks` for building synchronizers based on an integer state and a queue of waiting threads. Instead of manually writing the entire mechanism for queueing, waking, and coordinating multiple threads, a subclass defines how an operation **tries to acquire** or **tries to release** a resource; AQS provides the acquire/release loops to manage waiting.

Standard classes such as `ReentrantLock`, `Semaphore`, `CountDownLatch`, and `ReentrantReadWriteLock` use AQS's ideas. This is an important implementation foundation of the Java concurrency library and remains applicable in modern Java.

AQS is not a specific lock, nor does it decide the meaning of state on its own. The subclass specifies what `state` represents, when a thread is permitted to enter, and when releasing the resource can wake a waiter.

This lesson belongs to the **AQS and LockSupport** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on the extension points:

- `tryAcquire(int)` and `tryRelease(int)` for exclusive mode.
- `tryAcquireShared(int)` and `tryReleaseShared(int)` for shared mode.
- `isHeldExclusively()` to describe exclusive ownership.
- `getState()`, `setState(int)`, and `compareAndSetState(int, int)` for managing state.
- The `acquire`, `release`, and shared variant template methods provided by AQS.

The examples use Java 5 syntax. The goal is to understand the extension-point contract in order to read and evaluate synchronizers, not to encourage writing custom AQS when standard primitives already meet requirements.

## 2. AQS manages state and a wait queue

An AQS subclass typically uses state to describe synchronization state. AQS provides protected methods:

| Method | Role |
|---|---|
| `getState()` | Read current state |
| `setState(int)` | Write state |
| `compareAndSetState(expect, update)` | Update state using CAS |

State is an integer with volatile semantics. The methods above are designed for subclasses to implement safe state transitions when multiple threads contend.

The meaning of state is decided entirely by the synchronizer. For example:

- Simple mutex: `0` is free, `1` is held.
- Reentrant lock: state can be the lock hold count.
- Semaphore: state is the number of available permits.
- CountDownLatch: state is the remaining count.

AQS also manages the queue of threads that cannot acquire immediately. When a try operation fails, AQS's template method places the thread into the queue and coordinates waiting/waking. Subclasses do not need to create their own queue or manually coordinate individual waiters.

The AQS queue supports both exclusive and shared modes. Do not rely on node structures, field names, or specific internal algorithms of a particular JDK version; rely on the protected API contract and Java documentation.

## 3. Two mode groups: exclusive and shared

AQS has two acquisition styles:

**Exclusive mode**: at a given time only one thread acquires successfully. This is the model for mutexes and write locks.

**Shared mode**: multiple threads can acquire at the same time if state permits. This is the model for semaphores with multiple permits, read locks, or latches that allow multiple waiters to proceed when a condition is met.

| Characteristic | Exclusive | Shared |
|---|---|---|
| Try-acquire point | `tryAcquire(int)` | `tryAcquireShared(int)` |
| Try-release point | `tryRelease(int)` | `tryReleaseShared(int)` |
| Acquire template | `acquire(int)` | `acquireShared(int)` |
| Release template | `release(int)` | `releaseShared(int)` |
| Acquire result | boolean in hook | negative, 0, or positive |
| Holding threads | Usually one owner | Potentially multiple threads |

A synchronizer may support only exclusive, only shared, or combine both. Only override the extension points that the subclass's abstraction actually needs.

Do not mix the two modes arbitrarily. For example, do not use `acquireShared` for an exclusive mutex just because you want multiple threads to wait together; permission to enter the protected region must accurately reflect the data invariants.

## 4. tryAcquire: attempting to acquire exclusive access

`tryAcquire(int arg)` is the extension point for a subclass to decide whether a thread can obtain exclusive access right now.

Basic contract:

- Return `true` if the current thread has acquired access.
- Return `false` if access cannot be acquired yet; AQS will manage queueing/waiting via the acquire template.
- The hook must be a non-blocking attempt; do not call `park()` or wait on another thread inside the hook.
- The meaning of `arg` is defined by the subclass, such as the number of units or mode to acquire.

AQS provides the `acquire(arg)` template. The template calls `tryAcquire(arg)`; on failure, AQS queues the thread and waits until it has a chance to retry.

Mutex example using state `0`/`1`:

~~~java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

final class MutexSync extends AbstractQueuedSynchronizer {

    protected boolean tryAcquire(int acquires) {
        if (acquires != 1) {
            throw new IllegalArgumentException("acquires phải bằng 1");
        }

        if (compareAndSetState(0, 1)) {
            setExclusiveOwnerThread(
                Thread.currentThread()
            );
            return true;
        }

        return false;
    }
}
~~~

CAS allows only one thread to transition state from `0` to `1`. Other threads see that state is no longer `0`, return `false`, and let AQS enqueue them.

This example is a non-reentrant mutex. If the owner calls acquire again, CAS fails and the owner can block waiting on itself. To support reentrancy, the subclass must recognize the current owner and increment a hold count instead of using only state `0`/`1`.

## 5. tryRelease: attempting to release exclusive access

`tryRelease(int arg)` decides whether a release operation transitions the synchronizer into a state that allows other waiters to acquire.

Contract:

- Return `true` when exclusive access has been completely released and waiters can be woken.
- Return `false` if the resource is still held, for example a reentrant lock whose hold count is still greater than 0.
- If the calling thread does not have release permission per the synchronizer's rules, the hook typically throws `IllegalMonitorStateException`.
- Updates to state and owner must strictly follow the subclass's protocol.

For a simple mutex:

~~~java
protected boolean tryRelease(int releases) {
    if (releases != 1) {
        throw new IllegalArgumentException("releases phải bằng 1");
    }

    if (!isHeldExclusively()) {
        throw new IllegalMonitorStateException();
    }

    setExclusiveOwnerThread(null);
    setState(0);
    return true;
}
~~~

The `release(arg)` template calls the hook. When the hook returns `true`, AQS performs the step of waking/propagating the acquire opportunity to an appropriate waiter.

Do not return `true` if state is still held. If the synchronizer is reentrant and hold count decreases from 3 to 2, other waiters are not yet permitted to acquire; the hook needs to return `false`. Only the final release, when hold count reaches 0, should return `true`.

## 6. isHeldExclusively: identifying the current owner

`isHeldExclusively()` indicates whether the current thread exclusively owns the synchronizer.

For the example mutex:

~~~java
protected boolean isHeldExclusively() {
    return getState() == 1
        && getExclusiveOwnerThread() == Thread.currentThread();
}
~~~

This method is useful when a subclass needs to check ownership during operations such as release or when using `ConditionObject`.

Do not infer the owner solely from state if state does not encode thread identity. State `1` indicates the mutex is held, but the owner thread is needed to determine which thread is permitted to release.

For shared synchronizers like a semaphore, there is usually no single owner; `isHeldExclusively()` is not a suitable check for shared acquisition.

## 7. AQS acquire and release templates

After defining the hooks, subclasses normally call the template methods instead of managing the queue themselves.

| Template method | Behavior |
|---|---|
| `acquire(arg)` | Exclusive acquire; non-interruptible wait |
| `acquireInterruptibly(arg)` | Exclusive acquire; wait can be cancelled by interruption |
| `tryAcquireNanos(arg, nanos)` | Exclusive acquire with timeout |
| `release(arg)` | Exclusive release and wakes waiter when hook indicates full release |
| `acquireShared(arg)` | Shared acquire; non-interruptible wait |
| `acquireSharedInterruptibly(arg)` | Shared acquire; wait can be cancelled |
| `tryAcquireSharedNanos(arg, nanos)` | Shared acquire with timeout |
| `releaseShared(arg)` | Shared release and propagates wakeup if hook requests |

The template methods contain the logic for coordinating the queue, retries, and waiting. Subclasses only describe state-transition rules through the hooks.

The following snippet illustrates a wrapper calling AQS's template methods. It pairs with the `MutexSync` hooks from previous sections; the complete `SimpleMutex` example is shown in section 19:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

final class Mutex {
    private final MutexSync sync = new MutexSync();

    public void lock() {
        sync.acquire(1);
    }

    public void lockInterruptibly()
            throws InterruptedException {
        sync.acquireInterruptibly(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public boolean tryLock(long timeout, TimeUnit unit)
            throws InterruptedException {
        return sync.tryAcquireNanos(
            1,
            unit.toNanos(timeout)
        );
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newCondition();
    }
}
~~~

To let the wrapper perform an immediate try, the subclass can provide a small helper method:

~~~java
boolean tryAcquireOnce() {
    return tryAcquire(1);
}
~~~

This method must live inside `MutexSync`, where the protected hook can be called. The wrapper simply forwards requests to the synchronizer; it does not access state directly.

## 8. Shared mode: the special contract of tryAcquireShared

`tryAcquireShared(int arg)` returns an integer instead of a boolean. The three result ranges have distinct meanings:

| Result | Meaning |
|---|---|
| Negative number | Acquire failed; not yet permitted to enter |
| `0` | Acquire succeeded, but no additional shared acquisition can currently be granted |
| Positive number | Acquire succeeded and there may still be capacity to grant additional shared acquisitions |

AQS uses this result to decide whether the thread needs to be placed into the queue or whether shared acquisition can continue propagating to other waiters.

Example of a semaphore with permits:

- If there are not enough permits, return a negative number.
- If taking the exact remaining permits leaves none, return `0`.
- If permits still remain after taking, return a positive number.

The hook must still be a non-blocking attempt. If there are not enough permits, return a negative number so the `acquireShared` template manages waiting; do not call `sleep()` or `park()` inside the hook.

## 9. tryReleaseShared: releasing and propagating shared acquisition

`tryReleaseShared(int arg)` updates state when a thread releases a shared resource.

Contract:

- Return `true` if the release may allow one or more shared waiters to make progress and AQS should perform propagation.
- Return `false` if no wakeup propagation step is needed.
- The hook is responsible for updating state safely when multiple threads release concurrently.

With a semaphore, increasing the permit count is a release that may allow waiters to proceed. Therefore, after CAS successfully increases state, the hook usually returns `true`.

Unlike exclusive release, there is no single owner to clear. Multiple threads can release permits according to the synchronizer's policy.

Do not use `tryReleaseShared` to represent an exclusive release operation. The two hooks have different contracts and AQS uses them in two different modes.

## 10. Shared synchronizer example: minimal permit gate

The following example illustrates state as the number of remaining permits. It is only meant to explain shared hooks; in real applications, prefer standard `Semaphore` if you need a semaphore.

~~~java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

final class PermitSync extends AbstractQueuedSynchronizer {

    PermitSync(int permits) {
        if (permits < 0) {
            throw new IllegalArgumentException("permits âm");
        }
        setState(permits);
    }

    protected int tryAcquireShared(int acquires) {
        if (acquires <= 0) {
            throw new IllegalArgumentException("acquires phải dương");
        }

        for (;;) {
            int available = getState();
            int remaining = available - acquires;

            if (remaining < 0) {
                return -1;
            }

            if (compareAndSetState(available, remaining)) {
                return remaining;
            }
        }
    }

    protected boolean tryReleaseShared(int releases) {
        if (releases <= 0) {
            throw new IllegalArgumentException("releases phải dương");
        }

        for (;;) {
            int current = getState();
            int next = current + releases;

            if (next < current) {
                throw new Error("Vượt miền permit");
            }

            if (compareAndSetState(current, next)) {
                return true;
            }
        }
    }

    boolean tryAcquireSharedOnce(int acquires) {
        return tryAcquireShared(acquires) >= 0;
    }
}

final class PermitGate {
    private final PermitSync sync;

    PermitGate(int permits) {
        sync = new PermitSync(permits);
    }

    void acquire() throws InterruptedException {
        sync.acquireSharedInterruptibly(1);
    }

    boolean tryAcquire() {
        return sync.tryAcquireSharedOnce(1);
    }

    void release() {
        sync.releaseShared(1);
    }
}
~~~

A result of `0` is still a successful acquire; therefore the check is `>= 0`, not `> 0`.

This example does not implement fairness and does not replace `Semaphore`. It only clarifies how state, CAS, and the three result ranges of `tryAcquireShared` work with the shared acquire template.

## 11. Distinguishing a mutex and a semaphore through state

Two synchronizers can both use a single `int state`, yet have different meanings and hooks:

| Element | Exclusive mutex | Shared semaphore |
|---|---|---|
| State | `0` free, `1` held | Remaining permits |
| Acquire hook | `tryAcquire` | `tryAcquireShared` |
| Success | `true` | `0` or positive |
| Failure | `false` | Negative |
| Release hook | `tryRelease` | `tryReleaseShared` |
| Successful release | Returns `true` when fully released | Returns `true` when waiters may be woken |
| Concurrent threads | One owner | Up to permit count |

There is no convention that state equal to 0 always means free. For a semaphore, state equal to 0 means no permits remain; for a latch, state equal to 0 can mean the condition has completed. The subclass defines the semantics.

## 12. ConditionObject and the requirements of an exclusive synchronizer

AQS provides `ConditionObject` for exclusive synchronizers. A subclass can create a condition:

~~~java
final class MutexSync extends AbstractQueuedSynchronizer {
    // tryAcquire, tryRelease, isHeldExclusively...

    Condition newCondition() {
        return new ConditionObject();
    }
}
~~~

Condition allows a thread to wait on a predicate while temporarily releasing exclusive access, then reacquiring access before continuing. The `await`, `signal`, and `signalAll` operations must obey lock ownership.

For condition to work properly:

- `isHeldExclusively()` must accurately identify the current owner.
- `tryRelease(savedState)` must completely release the synchronizer when condition waiting begins.
- When signaled, the waiting thread is transferred back to the acquire mechanism and must reacquire ownership state before `await()` returns.
- Code calling condition must check the predicate in a `while` loop.

Usage example:

~~~java
lock.lock();
try {
    while (!conditionIsTrue()) {
        condition.await();
    }
    consumeCondition();
} finally {
    lock.unlock();
}
~~~

Do not use `ConditionObject` for a shared semaphore as if it were a mutex's condition. Condition is tied to exclusive ownership and depends on the synchronizer's release/reacquire contract.

## 13. How does AQS coordinate with LockSupport?

`LockSupport` provides low-level primitives to pause and wake a thread:

- `park()`: pauses the current thread until a permit, interrupt, or another wakeup occurs per contract.
- `unpark(thread)`: grants a permit to the specified thread.
- `parkNanos(nanos)`: waits up to a relative duration.
- `parkUntil(deadline)`: waits until an absolute time in milliseconds since the epoch, typically computed using `System.currentTimeMillis()`.

AQS uses the park/unpark mechanism to manage waiters after they have been placed into the queue. Subclasses generally do not need to call `LockSupport` directly; let AQS handle the coordination.

If building a brand-new synchronizer from scratch, you must understand these characteristics:

- Each thread has at most one pending park permit; multiple `unpark` calls do not accumulate into multiple permits.
- `unpark(thread)` before `park()` can leave a permit behind, so the next `park()` does not necessarily block.
- `park()` can return spuriously; always re-check the condition in a loop.
- An interrupt causes `park()` to return, but does not automatically clear the interrupt status.
- `park()` does not release a monitor held from a `synchronized` block.

`park/unpark` only provides the waiting and waking mechanism. Do not use the fact that a thread just woke up as proof that the business condition is true; you must re-read state through an appropriate synchronization mechanism.

## 14. Why must tryAcquire not call park itself?

One design error is putting waiting logic inside the hook:

~~~java
protected boolean tryAcquire(int arg) {
    while (getState() != 0) {
        LockSupport.park();
    }

    return compareAndSetState(0, 1);
}
~~~

This breaks the AQS model:

- The thread is not properly registered in AQS's queue.
- Signals can be missed or the thread can wake up without proper queueing/retry mechanisms.
- It does not coordinate properly with interruption and timeouts of the template methods.
- It can create busy-wait loops or hard-to-diagnose deadlocks.
- AQS cannot orchestrate waiters according to its contract.

`tryAcquire` must only attempt to transition state and return the result immediately. On failure, the `acquire` template is what places the thread into the queue, parks, and retries according to the AQS protocol.

Similarly, `tryAcquireShared` must return a negative number when conditions are insufficient. Do not call `sleep`, `wait`, or `park` inside the hook.

## 15. Visibility and memory ordering

AQS uses volatile state along with CAS to synchronize state transitions. The synchronizer's acquire/release contract creates a memory consistency relationship between a successful release operation and a subsequent corresponding acquire.

This allows data updated before release to be observed by the next thread that acquires successfully according to the synchronization protocol.

However, subclasses must design state transitions properly:

- Write data to be published before releasing state.
- Only report release completion once invariants have been restored.
- Do not access protected data outside the acquire/release protocol.
- Do not treat `park/unpark` as a substitute for volatile/CAS state.
- Do not publish a mutable object and then continue modifying it without synchronization.

If a synchronizer returns `true` too early from `tryRelease`, waiters may be woken while invariants are not yet ready. If it incorrectly returns `false`, waiters may never be woken even though the resource is available. Hook return values are part of correctness, not just a performance optimization.

## 16. Observing the queue is only for monitoring

AQS provides several observation methods such as:

| Method | Meaning |
|---|---|
| `hasQueuedThreads()` | Whether threads are waiting in the queue |
| `getQueueLength()` | Estimate of the number of waiting threads |
| `hasQueuedThread(thread)` | Whether a specific thread is waiting |
| `getFirstQueuedThread()` | Estimate of the thread at the head of the queue |

These methods serve diagnostics, monitoring, or status display. Results can change immediately after being called because threads are constantly enqueueing, dequeueing, or waking up.

Do not use `getQueueLength()` to make correctness decisions such as "if there is only one waiter, allow bypassing the lock". Checking the queue and updating state do not form an atomic operation.

Subclasses can provide their own metrics, but monitoring methods should be kept from interfering with synchronization state.

## 17. When should you extend AQS yourself?

AQS is a tool for library authors or specialized synchronization primitives. In normal applications, prefer built-in APIs:

| Requirement | Standard API to consider |
|---|---|
| Mutual exclusion | `ReentrantLock` or `synchronized` |
| Concurrent reads, exclusive writes | `ReentrantReadWriteLock` |
| Limit concurrent operations | `Semaphore` |
| Wait for a number of tasks to complete | `CountDownLatch` |
| Synchronize multiple phases and dynamic parties | `Phaser` |
| Synchronize a fixed group across multiple rounds | `CyclicBarrier` |

Only consider writing custom AQS when you have a new abstraction with clear invariants, standard APIs cannot express the requirement, and the development team can test concurrency rigorously.

Writing a custom synchronizer requires considering interruption, timeouts, reentrancy, fairness, shared propagation, conditions, serialization, and memory visibility. A small bug in a hook can cause lost signals, deadlocks, or hard-to-reproduce data corruption.

Do not access JDK internal classes or copy queue implementation details from a specific version. Only extend through documented public/protected APIs.

## 18. Common mistakes

| Mistake | Consequence | How to handle it |
|---|---|---|
| Letting `tryAcquire` wait or park itself | Bypasses AQS's queue and policies | Hooks only attempt state and return immediately |
| Returning `true` from `tryRelease` while an owner still remains | Waiters may enter the exclusive region prematurely | Return true only when fully released |
| Returning `false` after fully releasing | Waiters may never be woken | Return the proper release signal per invariants |
| Mistaking `0` in shared acquire for failure | Rejecting an acquire that succeeded | Remember only negative values indicate failure |
| Returning a positive number when permits are insufficient | Allows exceeding resource limits | CAS state and return negative when remaining is negative |
| Forgetting to check owner in exclusive release | Another thread can release the lock | Verify `isHeldExclusively()` |
| Using state without clear rules | Inconsistent state transitions | Define the state machine before coding |
| Using `ConditionObject` with a shared synchronizer | Violates exclusive ownership assumptions | Only use conditions with suitable exclusive synchronizers |
| Believing park/unpark confirms the predicate | Proceeds while condition is still false | Re-check the predicate in a loop |
| Using queue length as a synchronization condition | Race between observation and action | Use acquire/release state transitions |
| Writing a custom synchronizer when standard APIs suffice | Increases concurrency risk | Prefer Lock, Semaphore, Latch, Barrier, Phaser |

## 19. Practice example: minimal mutex wrapper

The complete example below pairs AQS exclusive hooks with the `Lock` interface. It illustrates the mechanism; in real applications, use `ReentrantLock` when you need a reentrant mutex, fairness, and widely tested behavior.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.AbstractQueuedSynchronizer;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

public final class SimpleMutex implements Lock {

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException();
            }

            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(
                    Thread.currentThread()
                );
                return true;
            }

            return false;
        }

        protected boolean tryRelease(int releases) {
            if (releases != 1) {
                throw new IllegalArgumentException();
            }

            if (!isHeldExclusively()) {
                throw new IllegalMonitorStateException();
            }

            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        protected boolean isHeldExclusively() {
            return getState() == 1
                && getExclusiveOwnerThread()
                    == Thread.currentThread();
        }

        boolean tryAcquireOnce() {
            return tryAcquire(1);
        }

        Condition newCondition() {
            return new ConditionObject();
        }

        boolean isLocked() {
            return getState() != 0;
        }
    }

    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public void lockInterruptibly()
            throws InterruptedException {
        sync.acquireInterruptibly(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public boolean tryLock(long time, TimeUnit unit)
            throws InterruptedException {
        return sync.tryAcquireNanos(
            1,
            unit.toNanos(time)
        );
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newCondition();
    }
}
~~~

Intentional characteristics of the example:

- State `0` is unlocked, `1` is locked.
- `tryAcquire` only runs CAS and returns the result, without waiting itself.
- `tryRelease` allows only the current owner to release the lock.
- AQS's `release` wakes waiters when the hook returns true.
- The wrapper uses template methods for acquire, timeout, and interruption.
- The mutex is non-reentrant; an owner calling `lock()` again will block on itself. Do not use it in place of `ReentrantLock` in production code.
- `ConditionObject` relies on the exclusive ownership contract; callers must still wait on the predicate in a `while` loop.

The example is a minimal synchronizer for reading and understanding extension points. It is not a production library tested for every scenario such as fairness, serialization, extreme load, or complex integrations.

## 20. Self-check exercises

### Exercise 1 — tryAcquire

An exclusive synchronizer returns `false` from `tryAcquire(arg)`. What happens next when the caller uses `acquire(arg)`?

**Answer:** AQS manages placing the thread into the queue, waiting, and retrying acquisition. The hook should not block itself.

### Exercise 2 — tryRelease

A reentrant lock has its hold count decrease from 2 to 1. Should `tryRelease` return `true` or `false`?

**Answer:** `false`, because the lock is still held. Only when hold count reaches 0 is it completely released, giving other waiters a chance to acquire.

### Exercise 3 — Shared acquire

`tryAcquireShared(arg)` returns `0`. Did the acquire succeed or fail?

**Answer:** It succeeded, though there is currently no capacity to grant further shared acquisitions based on the state just checked. Only a negative number indicates failure.

### Exercise 4 — Shared release

A semaphore successfully increases permits via CAS. What does `tryReleaseShared` usually return?

**Answer:** `true`, so AQS can propagate wakeups to shared waiters if any exist.

### Exercise 5 — Owner

Why does a mutex need to check `getExclusiveOwnerThread()` during release?

**Answer:** State indicates the lock is held, but does not by itself identify which thread is permitted to release. Only the valid owner may release.

### Exercise 6 — LockSupport

`unpark(thread)` is called before the thread calls `park()`. Is the permit lost?

**Answer:** No. A permit is recorded for the thread; the next park call can consume the permit and not block. Permits do not accumulate to an unlimited count.

### Exercise 7 — Spurious return

`park()` returns, yet the acquire condition is still false. What should the thread do?

**Answer:** Re-check the predicate/state in a loop. Do not treat `park` returning as proof that the resource has been acquired.

### Exercise 8 — Choosing an API

An application only needs a semaphore limiting concurrent requests to at most eight. Should you write a custom AQS shared synchronizer?

**Answer:** No need. Use standard `Semaphore(8)`; only extend AQS yourself when you have specialized semantics that standard APIs do not satisfy.

## 21. Takeaways for applying in modern Java

**AQS provides the queue and acquire/release framework; subclasses only define state-transition rules through hooks.** In exclusive mode, `tryAcquire` returns boolean and `tryRelease` returns true only when exclusive access has been completely released. In shared mode, `tryAcquireShared` returns negative on failure, 0 on success when no more can be granted immediately, and positive on success while more can still be granted; `tryReleaseShared` returns true when waiter wakeup opportunities need to propagate.

Hooks must test state quickly without waiting or parking themselves. Use AQS's acquire/release templates to manage queues, interruption, and timeouts. `LockSupport` is the low-level primitive underneath; `park` can wake spuriously and `unpark` grants at most one permit, so always re-check conditions.

AQS is suitable when building a specialized synchronizer with a clear state machine and invariants. For common needs, prefer `ReentrantLock`, `Semaphore`, `CountDownLatch`, `ReentrantReadWriteLock`, `CyclicBarrier`, or `Phaser`. Understanding the `tryAcquire`, `tryRelease`, and shared variants contract helps you read concurrency libraries, evaluate behavior, and avoid implementing a complex synchronization mechanism unnecessarily.
