# Exclusive and Shared Acquisition Modes

## 1. What is AQS and why does it have two modes?

`AbstractQueuedSynchronizer` (AQS) is a framework in `java.util.concurrent.locks` for building synchronizers such as locks, semaphores, and latches. AQS manages synchronization state, a queue of threads that cannot proceed immediately, and the blocking/waking mechanism. Subclasses define the meaning of state and the rules for whether a thread is permitted to proceed.

AQS supports two main acquisition modes:

- **Exclusive mode:** at any given time only one thread has exclusive access to the protected resource.
- **Shared mode:** multiple threads can acquire access together if the synchronization state permits.

The two modes reflect two different kinds of problems. A mutex or write lock requires exclusivity; a semaphore with multiple permits or a read lock can allow multiple threads to enter together.

AQS was introduced in Java 5 and remains the foundation of many standard synchronizers today. When using the concurrency library, developers typically use high-level abstractions such as `ReentrantLock`, `Semaphore`, `CountDownLatch`, or `ReentrantReadWriteLock`. You should only extend AQS when you truly need to build a specialized synchronizer.

## 2. State is synchronization state defined by the synchronizer

AQS maintains an integer synchronization state field. The subclass decides what that value means.

Examples:

| Synchronizer | Typical meaning of state |
| --- | --- |
| Non-reentrant mutex | 0 = unacquired, 1 = acquired |
| Reentrant lock | Number of times the owning thread has re-entered the lock |
| Semaphore | Number of permits still available to grant |
| CountDownLatch | Number of events remaining to count down |
| Read-write lock | Combines reader and writer information per the implementation's convention |

In AQS, subclasses manipulate state through the provided methods:

- `getState()`: read state.
- `setState(value)`: set state.
- `compareAndSetState(expect, update)`: update state using CAS.

These methods are protected. The subclass must define valid state transition rules; there is no single universal meaning for the state number across all synchronizers.

For example, a state of 1 can mean a mutex is held, whereas in a semaphore a state of 1 can mean one permit remains. Do not infer state meaning from AQS alone.

## 3. Exclusive mode: only one thread holds access

In exclusive mode, an acquire succeeds only if the synchronizer allows one thread to become the owner. While one thread holds access, other threads must wait until the resource is released.

Main hooks:

~~~java
protected boolean tryAcquire(int arg);
protected boolean tryRelease(int arg);
~~~

Meaning:

- `tryAcquire(arg)` is implemented by the subclass and attempts to claim exclusive access immediately at call time.
- Returns `true` if acquired; returns `false` if it cannot be acquired yet.
- `tryRelease(arg)` attempts to release exclusive access.
- Returns `true` when the state has been completely released and can allow other waiters to make progress; returns `false` if holds still remain or the lock is not completely unlocked.

AQS provides orchestration methods such as `acquire(arg)`, `acquireInterruptibly(arg)`, `tryAcquireNanos(arg, nanos)`, and `release(arg)`. These methods invoke the subclass hooks, queue threads when needed, and manage blocking/waking.

## 4. Exclusive mode example: ReentrantLock

`ReentrantLock` is a practical example of an exclusive synchronizer. One thread can hold the lock; other threads must wait. The thread currently holding the lock can re-enter, meaning it can acquire the same lock multiple times.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class Inventory {
    private final Lock lock = new ReentrantLock();
    private int available;

    public void add(int quantity) {
        lock.lock();
        try {
            available += quantity;
        } finally {
            lock.unlock();
        }
    }

    public int available() {
        lock.lock();
        try {
            return available;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Each successful `lock()` call requires a corresponding `unlock()` call. If the thread holding the lock calls `lock()` again, the hold count increases; the lock is completely released only when the number of unlocks balances the number of acquires.

`ReentrantLock` uses AQS internally to implement the exclusive mechanism. Users do not need to write AQS themselves for this common case.

## 5. Shared mode: multiple threads can hold access together

In shared mode, a synchronizer can allow multiple threads to acquire concurrently. One acquire does not necessarily exclude other acquires.

Main hooks:

~~~java
protected int tryAcquireShared(int arg);
protected boolean tryReleaseShared(int arg);
~~~

`tryAcquireShared(arg)` returns an integer to describe the result:

| Result | Meaning |
| --- | --- |
| Negative number | Failed to acquire; the thread must wait |
| 0 | Acquire succeeded, but it cannot be concluded that the next shared acquire will also succeed |
| Positive number | Acquire succeeded and there may still be capacity for another shared acquire to proceed |

`tryReleaseShared(arg)` returns `true` if the release may allow waiting shared waiters to make progress. AQS uses this result to decide whether to propagate the signal in the shared queue.

Shared mode does not mean all threads are always allowed to enter. The subclass must still check resources, permits, or state conditions before returning success.

## 6. Shared mode example: Semaphore

`Semaphore` is a shared synchronizer. If a semaphore has 3 permits, up to three acquires can hold permits concurrently; the next acquire must wait until a permit is released.

~~~java
import java.util.concurrent.Semaphore;

public final class ConnectionLimiter {
    private final Semaphore permits = new Semaphore(3);

    public void executeRequest() throws InterruptedException {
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

Semaphore does not tie permits to a single owner thread in the way ReentrantLock does. One thread can release a permit that another thread acquired, if the application protocol allows it. Therefore, permit counts must be managed carefully; excess releases can push the permit count beyond the intended limit.

`Semaphore` uses AQS's shared mode. This is a clear example of shared acquisition: multiple threads are allowed to proceed together until permits run out.

## 7. CountDownLatch also uses shared acquisition

`CountDownLatch` shows that shared mode is not only for limiting permit counts. In a latch, threads calling `await()` all wait for an open state. When count reaches 0, multiple waiters can be released together.

~~~java
CountDownLatch done = new CountDownLatch(3);

// Ba worker gọi countDown() khi hoàn tất.
// Luồng điều phối:
done.await();
continueAfterWorkers();
~~~

CountDownLatch has a one-way closed/open state. A shared acquire succeeds only when the latch is open; once open, multiple waiters can proceed. `countDown()` modifies state and signals so that shared waiters make progress.

This is a semantic difference compared to Semaphore: a semaphore grants a number of permits that can be acquired/released repeatedly; a latch waits for a one-shot condition and does not reset.

## 8. Comparing exclusive and shared modes

| Criterion | Exclusive mode | Shared mode |
| --- | --- | --- |
| Threads acquiring together | Usually one owner | Potentially multiple waiters/owners |
| Acquire hook | `tryAcquire` | `tryAcquireShared` |
| Release hook | `tryRelease` | `tryReleaseShared` |
| Try-acquire result | boolean | negative, 0, or positive |
| Standard examples | ReentrantLock, write lock | Semaphore, CountDownLatch, read lock |
| Goal | Protect an exclusive critical section | Allow sharing based on a condition or permit count |

A synchronizer can support one or both modes. `ReentrantReadWriteLock` uses exclusive mode for the write lock and shared mode for the read lock. This allows multiple readers to read together, while a writer requires exclusive access.

Not every AQS class has to implement both groups of hooks. Only implement the mode(s) that the abstraction needs to support.

## 9. AQS combines state and a wait queue

When a thread cannot acquire, AQS provides the mechanism to place it into the wait queue and block until it has a chance to retry. When a release changes state, AQS can wake an appropriate waiter.

You can visualize the general processing flow:

~~~text
Thread gọi acquire
       |
       v
Synchronizer thử acquire
       |
   +---+---+
   |       |
 thành công thất bại
   |       |
 tiếp tục  vào hàng đợi
           |
        park/chờ
           |
      được unpark
           |
       thử lại acquire
           |
    +------+------+
    |             |
 thành công     tiếp tục chờ
~~~

AQS's queue is designed to manage waiting threads in order. However, **you must not conclude that every AQS synchronizer is strictly FIFO fair**. The subclass decides the acquire policy; a non-fair implementation may let a new thread claim access ahead of already waiting waiters.

AQS provides the queueing and blocking mechanism; fairness policy depends on the specific synchronizer.

## 10. A FIFO queue does not mean absolute fairness

AQS uses a synchronization queue to manage waiters, but having a queue does not guarantee there is no barging (new threads cutting ahead).

Example with `ReentrantLock`:

~~~java
Lock nonFair = new ReentrantLock();
Lock fair = new ReentrantLock(true);
~~~

- The default lock is non-fair; a new thread may grab the lock ahead of a queued waiter if the lock has just become free.
- A fair lock tries to prioritize the waiter that has been waiting longest according to queue order.
- Fairness generally reduces the risk of starvation but can reduce throughput.
- Fairness does not guarantee a maximum wait time because thread scheduling and lock hold duration still have an effect.

ReentrantLock's untimed `tryLock()` overload can grab the lock even when the lock is configured as fair. If you need to respect the fairness queue, use `tryLock(timeout, unit)` and handle interrupts.

Do not use the word "FIFO" to promise that every acquisition occurs in exact submission order in all situations.

## 11. Core acquire/release methods of AQS

AQS provides orchestration methods in both modes:

| Mode | Non-interruptible wait | Interruptible wait | Timed wait | Release |
| --- | --- | --- | --- | --- |
| Exclusive | `acquire(arg)` | `acquireInterruptibly(arg)` | `tryAcquireNanos(arg, nanos)` | `release(arg)` |
| Shared | `acquireShared(arg)` | `acquireSharedInterruptibly(arg)` | `tryAcquireSharedNanos(arg, nanos)` | `releaseShared(arg)` |

These acquire methods coordinate trying to obtain access, queueing, and waiting. Subclasses focus on hooks that define the acquire/release conditions.

Non-interruptible methods can still record interrupts while waiting and restore the interrupt status before completing according to the AQS contract. If business logic requires aborting immediately on interrupt, use the interruptible overload.

Timed methods allow the caller to bound wait time. Timing out does not automatically cancel other business work; it only ends the caller's acquire wait.

## 12. Hooks subclasses need to implement

AQS has protected methods for subclasses to define the synchronization protocol:

| Hook | Mode | Role |
| --- | --- | --- |
| `tryAcquire(int)` | Exclusive | Attempt exclusive acquisition |
| `tryRelease(int)` | Exclusive | Attempt exclusive release |
| `tryAcquireShared(int)` | Shared | Attempt shared acquisition |
| `tryReleaseShared(int)` | Shared | Attempt shared release |
| `isHeldExclusively()` | Condition | Determine whether the current thread holds exclusive access |

The default hooks do not provide useful business rules; subclasses must override the appropriate hooks. If a class only supports shared mode, there is no need to implement exclusive mode.

When designing a custom synchronizer, you must determine:

- What state represents.
- Success/failure conditions for acquire.
- Conditions under which release actually opens the resource.
- Whether reentrancy is supported.
- Which thread is permitted to release.
- Whether fairness is a requirement.
- How interrupts, timeouts, and cancellation are handled.

In particular, `tryRelease` must return `true` when exclusive access has been completely released so AQS can wake the next waiter. With a reentrant lock, a single unlock when hold count is still greater than 0 is not a complete release.

## 13. Custom shared synchronizer example: one-shot latch

The following example creates a simple latch using AQS shared mode. State 0 means not yet open; state 1 means open.

~~~java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

public final class OneShotLatch {
    private final Sync sync = new Sync();

    public void await() throws InterruptedException {
        sync.acquireSharedInterruptibly(1);
    }

    public void open() {
        sync.releaseShared(1);
    }

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        @Override
        protected int tryAcquireShared(int ignored) {
            return getState() == 1 ? 1 : -1;
        }

        @Override
        protected boolean tryReleaseShared(int ignored) {
            for (;;) {
                int current = getState();

                if (current == 1) {
                    return false;
                }

                if (compareAndSetState(0, 1)) {
                    return true;
                }
            }
        }
    }
}
~~~

Explanation:

- When state is 0, `tryAcquireShared` returns a negative number so waiters must wait.
- When state is 1, it returns a positive number to allow shared acquisition and propagate to other waiters.
- `open()` transitions state from 0 to 1 using CAS.
- The first release returns true, signaling that shared waiters can make progress.
- Subsequent `open()` calls do not change the already-open state.

This is a minimal one-shot latch to illustrate shared mode. In normal applications, use the standard `CountDownLatch` instead of writing your own unless there is a special requirement.

## 14. ConditionObject and exclusive mode

AQS provides `ConditionObject` to build wait conditions associated with exclusive synchronizers. It is used in locks such as ReentrantLock.

A Condition requires the thread to exclusively own the synchronizer when calling await, signal, or signalAll. When awaiting, the lock hold state is released per the Condition contract; before await returns or throws InterruptedException, the thread must reacquire exclusive access.

`ConditionObject` is not a general-purpose shared-mode waiting mechanism. ReentrantReadWriteLock's read lock does not support creating a Condition; only the write lock supports it.

If a custom synchronizer wants to provide Condition, it must properly implement `isHeldExclusively()` and ensure compatible release/reacquire semantics. Do not create a Condition for shared acquisition by assuming ConditionObject will manage shared access.

## 15. Memory relationships and visibility

AQS relies on volatile state, CAS, and synchronization mechanisms to coordinate state across threads. However, the memory consistency contract that users rely on must be defined by the specific synchronizer.

Examples:

- With Lock, a successful unlock operation has a happens-before relationship with the next successful lock on the same lock.
- With Semaphore, actions prior to releasing a permit are published to actions after acquiring a corresponding permit according to Semaphore's contract.
- With CountDownLatch, actions prior to countDown happen-before actions after a successful await once the latch opens.

When building a custom AQS subclass, you must design state transitions and memory effects properly so that releasing publishes data to acquiring threads. Merely extending AQS does not automatically make arbitrary data fields safe; business fields must be accessed through a proper synchronization protocol.

## 16. AQS and LockSupport

AQS uses `LockSupport`'s park/unpark mechanism to block and wake waiters. The two abstractions operate at different levels:

| Component | Role |
| --- | --- |
| LockSupport | Provides low-level park/unpark primitives for threads |
| AQS | Manages state, queues, acquire/release, and waiter coordination |
| ReentrantLock/Semaphore/CountDownLatch | High-level synchronization APIs for applications |

`LockSupport.park()` itself does not release a held Lock. Releasing state/lock and queueing must be performed properly by the synchronizer before parking.

Normal applications should not manually coordinate park/unpark when a Lock, Condition, Semaphore, or BlockingQueue already meets the requirement. Using low-level primitives in the wrong order can cause lost signals, hung threads, or visibility bugs.

## 17. When should you extend AQS?

AQS is useful when you need to build a new synchronizer with clear acquire/release rules that can be represented by state and one or both modes.

You may consider AQS when:

- You need a custom lock or gate with no equivalent standard abstraction.
- You need to limit acquisition count by permits or custom state.
- You need a specialized synchronization protocol and want to reuse an existing queueing/blocking protocol.
- You can specify and thoroughly test contention, interrupts, timeouts, and releases.

Do not extend AQS just to avoid using synchronized or because you assume a custom lock will automatically be faster. For most applications, prefer standard APIs:

| Need | Preferred API |
| --- | --- |
| Mutual exclusion | synchronized or ReentrantLock |
| Limit concurrent tasks | Semaphore |
| Wait once for a group of tasks to complete | CountDownLatch |
| Read/write access | ReentrantReadWriteLock |
| Wait on a condition inside a lock region | Condition |
| Producer-consumer | BlockingQueue |

Writing your own synchronizer increases responsibility for correctness, visibility, cancellation, and starvation. Choose it only when standard abstractions cannot express the requirement.

## 18. Common mistakes

| Mistake | Consequence | How to handle it |
| --- | --- | --- |
| Thinking AQS state has a fixed meaning | Incorrect acquire/release rules | Define state according to the synchronizer |
| Using exclusive hooks for a problem needing multiple readers | Only one thread can enter | Implement shared mode when semantics permit |
| Using shared mode without checking permits/state | Can grant access beyond limits | Update state with CAS or proper atomic mechanism |
| Returning 0 or positive incorrectly in tryAcquireShared | AQS propagates or blocks waiters improperly | Follow the negative/0/positive meaning of the hook |
| tryRelease returning true while the lock is still held | Waiters may be woken prematurely | Return true only when exclusive access is completely released |
| Thinking AQS guarantees fairness automatically | New threads may barge depending on subclass | Build fairness policy into acquire rules |
| Thinking a FIFO queue means FIFO execution | Thread scheduling and tryAcquire still affect order | Distinguish the queue from the fairness contract |
| Creating a Condition for shared mode | ConditionObject requires exclusive ownership | Only use Condition with conforming exclusive synchronizers |
| Using LockSupport.park without managing state/queue | Can lose signals or hang threads | Use AQS/standard APIs or design a complete protocol |
| Extending AQS when ReentrantLock/Semaphore suffices | Increases complexity and risk | Prefer standard abstractions |
| Not testing interrupts and timeouts | Waiters may fail to respond to cancellation or wait too long | Implement and thoroughly test all acquire paths |

## 19. Practice exercises

**Exercise 1 — Mode classification.** Classify ReentrantLock, Semaphore, CountDownLatch, and ReentrantReadWriteLock by exclusive/shared mode. Explain the state or acquire condition each abstraction needs.

**Exercise 2 — Hook interpretation.** For a mutex with state 0/1, write a description for `tryAcquire` and `tryRelease`. Identify the true/false return conditions and why release must confirm complete unlocking.

**Exercise 3 — Shared result.** Explain the three return categories—negative, 0, and positive—of `tryAcquireShared`. Use a three-permit semaphore to describe when acquire fails and when multiple waiters can proceed.

**Exercise 4 — OneShotLatch.** Read the AQS shared latch example, describe the state before/after open, and explain why the first release returns true while subsequent ones do not need to signal again.

**Exercise 5 — Fairness.** Compare the default ReentrantLock and a fair lock. Explain why the AQS queue does not by itself create an absolute FIFO guarantee for every acquisition.

**Exercise 6 — Condition.** Explain why ConditionObject is tied to exclusive mode and why ReentrantReadWriteLock's read lock does not support Condition.

**Exercise 7 — Choosing an abstraction.** For requirements including a mutex, permit limiting, waiting for a group of tasks to finish, read/write access, and a custom one-time gate, choose a standard API or an AQS subclass. State maintenance costs and cases that need testing.

## 20. Key takeaways

- AQS is a framework for building synchronizers, managing state and the waiter queue; subclasses define state meaning and acquire/release conditions.
- **Exclusive mode** grants ownership to one thread; **shared mode** allows multiple threads to acquire together when state permits.
- Exclusive hooks are `tryAcquire`/`tryRelease`; shared hooks are `tryAcquireShared`/`tryReleaseShared`.
- `tryAcquireShared` returns negative on failure, 0 on success without guaranteeing the next shared acquire will also succeed, and positive when other shared acquires may still proceed.
- ReentrantLock uses exclusive mode; Semaphore and CountDownLatch use shared mode; ReentrantReadWriteLock uses both for write/read locks.
- AQS provides the queue and blocking/waking mechanism, but fairness depends on the specific synchronizer; a FIFO queue does not automatically guarantee FIFO execution.
- ConditionObject is tied to exclusive ownership; do not use it as a general shared-mode waiting mechanism.
- LockSupport is a low-level primitive; park does not automatically release locks. AQS/standard APIs manage higher-level protocols.
- Custom AQS implementations must correctly define state, ownership, reentrancy, release, interrupts, timeouts, fairness, and memory effects.
- Prefer standard synchronizers; extend AQS only when a specialized synchronization protocol is needed and can be thoroughly verified.
