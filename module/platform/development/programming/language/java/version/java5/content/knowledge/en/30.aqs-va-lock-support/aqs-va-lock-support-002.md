# Synchronization State and FIFO Wait Queues

`AbstractQueuedSynchronizer` (AQS) and `LockSupport` are two low-level foundations in `java.util.concurrent`. AQS provides a framework for managing synchronization state, a queue of waiting threads, and acquire/release rules. `LockSupport` provides park/unpark operations to pause and wake threads without having to build a busy-waiting loop yourself.

Many familiar concurrency utilities such as `ReentrantLock`, `Semaphore`, `CountDownLatch`, and `ReentrantReadWriteLock` are built on AQS or related mechanisms. When using these classes, applications usually do not need to interact with AQS or LockSupport directly. Understanding the underlying model helps with reading stack traces, analyzing contention, understanding fairness, and designing custom synchronizers when truly needed.

## 1. Why is a synchronization and wait-queue framework needed?

An exclusive lock must solve two different tasks:

1. Decide which thread is allowed to enter the critical section.
2. Manage threads not yet allowed to enter: where to wait, when to be woken up, and how to retry acquiring access.

If every synchronization construct wrote both parts itself, logic for handling state, contention, and waiting would easily be duplicated. AQS separates the common framework from the specific synchronization policy:

- AQS manages an integer state, a synchronization queue, and the acquire/release flow.
- Subclasses define the meaning of state and the conditions for acquiring/releasing access through hooks such as `tryAcquire`, `tryRelease`, `tryAcquireShared`, and `tryReleaseShared`.
- When access cannot be acquired immediately, AQS places the thread into a queue and coordinates waiting/waking.
- `LockSupport` provides the park/unpark mechanism used during that wait.

```text
                 API đồng bộ mức cao
       ReentrantLock / Semaphore / CountDownLatch
                            |
                            v
              AbstractQueuedSynchronizer
              +--------------------------+
              | state                    |
              | acquire / release        |
              | synchronization queue    |
              | condition support        |
              +--------------------------+
                            |
                            v
                       LockSupport
                    park / unpark
                            |
                            v
                         Threads
```

The diagram describes the conceptual relationship. Not every synchronizer in the JDK is required to use AQS, and AQS's internal details may change between JDK versions.

## 2. How does AQS manage state?

`AbstractQueuedSynchronizer` is a public abstract class in `java.util.concurrent.locks`. It provides an `int` synchronization state variable along with read, write, and compare-and-set operations:

- `getState()` reads the current state.
- `setState(value)` writes the state.
- `compareAndSetState(expect, update)` updates the state if the current value equals the expected value.

State is data whose meaning is defined by the subclass. AQS does not inherently know that `1` means a lock is held or `5` means five permits remain. Each synchronizer designs how to interpret state to fit its contract.

Examples of state encoding:

| Synchronizer | Possible meaning of state |
| --- | --- |
| Exclusive mutex | `0` = free, `1` = held |
| Semaphore | Remaining permit count |
| CountDownLatch | Remaining signal count to receive |
| Read-write synchronizer | Bits or bit fields representing readers/writers |

These are conceptual interpretations; the specific encoding belongs to each class's implementation.

### 2.1. Hooks defined by subclasses

For exclusive mode, subclasses typically implement:

- `tryAcquire(int arg)`: attempt to acquire access; return `true` if successful.
- `tryRelease(int arg)`: attempt to release access; return `true` when the synchronizer has been completely released so a waiter can proceed.
- `isHeldExclusively()`: indicates whether the current thread exclusively owns the synchronizer, especially useful with Condition.

For shared mode:

- `tryAcquireShared(int arg)`: return a negative number on failure; return 0 on success when it does not mean a subsequent shared acquire will necessarily succeed; return a positive number on success when additional shared waiters may still be able to proceed.
- `tryReleaseShared(int arg)`: return `true` if the release may allow waiting shared acquires to proceed.

These hooks only attempt state transitions. AQS provides the orchestration loop, queue handling, and thread waiting when the hook cannot yet grant access.

## 3. Exclusive and shared modes

AQS supports two main acquisition styles:

**Exclusive mode**: one thread holds access at a time. This is the model commonly used for mutexes and write locks.

**Shared mode**: multiple threads can receive access together if state allows. This is the model suited for semaphores with multiple permits or read locks.

| Characteristic | Exclusive | Shared |
| --- | --- | --- |
| Threads that can be granted access | One thread at a time | Potentially multiple threads |
| Main hooks | `tryAcquire` / `tryRelease` | `tryAcquireShared` / `tryReleaseShared` |
| High-level API examples | `ReentrantLock` | `Semaphore`, read lock |
| On release | May wake the next waiter | May propagate access granting to multiple waiters |

Not every class using AQS uses both modes. A subclass chooses the mode suited to the semantics promised by its public API.

## 4. Synchronization queue: threads waiting in a controlled way

When a thread calls acquire and cannot obtain access immediately, AQS places it into the synchronization queue. This queue is typically described as a FIFO queue based on a CLH-style structure with nodes representing waiters.

A generalized flow:

1. A thread calls acquire.
2. AQS calls the `tryAcquire` or `tryAcquireShared` hook.
3. If the hook fails, the thread is placed into the synchronization queue.
4. The thread checks whether it can retry; if not yet possible, it parks.
5. When the holding thread releases, AQS wakes an appropriate waiter.
6. The woken waiter returns to the acquire loop and tries the hook again.

```text
Thread A                  Synchronizer                Thread B
--------                  ------------                --------
acquire()
  tryAcquire -> true
      |                       state = held
      |
release()
  tryRelease -> true
      |
      +--------------------> unpark waiter
                                                       acquire()
                                                         tryAcquire
                                                         -> success
```

Contention case:

```text
Thread A giữ quyền
       |
       v
Thread B gọi acquire -> thất bại -> enqueue -> park
Thread C gọi acquire -> thất bại -> enqueue -> park
       |
Thread A release
       |
       v
Waiter được đánh thức -> thử acquire lại
       |
       v
Một thread lấy được quyền; thread còn lại tiếp tục chờ
```

The synchronization queue does not mean every thread is always granted access in strict absolute order. Some synchronizers allow barging: a new thread tries to acquire access directly and may succeed ahead of queued waiters. Fairness depends on the policy of the specific synchronizer class.

## 5. Why must a waiter retry acquisition after being woken up?

Unpark only gives a thread a chance to continue running. It does not grant synchronization access by itself, nor does it prove that state is in the condition the thread expects.

Upon waking, the thread must go back and check the acquire condition:

- The waiter may have lost its chance because another thread took access first.
- A single release may only be enough for one waiter.
- Shared mode may allow some waiters to proceed, but not all.
- The thread may wake due to an interrupt, timeout, or a signal unrelated to being granted access.

Therefore, do not write logic assuming "being unparked means the lock is already owned". Consider acquisition complete only when the acquire API returns according to the synchronizer's contract.

## 6. LockSupport: park and unpark

`LockSupport` is a public utility class providing low-level thread blocking and waking:

- `park()`: blocks the current thread if no permit is available.
- `unpark(thread)`: grants a permit to the target thread; if that thread is parked, helps it continue.
- `parkNanos(nanos)`: parks for at most the specified duration in nanoseconds.
- `parkUntil(deadline)`: parks until the deadline measured by the system clock.
- `park(blocker)` and corresponding overloads: attach a blocker object so diagnostic tools have additional information.

Basic example:

```java
import java.util.concurrent.locks.LockSupport;

Thread worker = new Thread(new Runnable() {
    public void run() {
        System.out.println("Worker is waiting");
        LockSupport.park();
        System.out.println("Worker resumed");
    }
});

worker.start();

// Sau khi ứng dụng quyết định worker có thể tiếp tục:
LockSupport.unpark(worker);
```

The example illustrates the permit mechanism, but real applications must use a predicate protected by volatile, atomic, or a lock. Do not use park/unpark alone to protect shared data.

### 6.1. A permit is a binary signal

Each thread has at most one LockSupport permit:

- If `unpark(thread)` happens before `park()`, the permit is retained; the next park call can return immediately.
- If the thread is parked, unpark grants the permit and helps it continue.
- Calling unpark multiple times when a permit is already present does not accumulate into a queue of permits; signals coalesce at one permit.
- The permit is consumed by a single park call that returns due to the permit.

This is an important difference from `notify()` on a monitor: unpark can grant a permit before the thread calls park, avoiding simple lost-signal bugs when call order changes.

### 6.2. park can return spuriously

`park()` and its timed variants can return without a corresponding permit. This is a spurious return. A thread can also resume because it was interrupted.

Therefore, park must sit inside a predicate-checking loop:

```java
while (!ready) {
    LockSupport.park(this);
}
useResource();
```

The predicate `ready` must be safely published using atomic, volatile, or an appropriate synchronization mechanism. When the thread is unparked, it loops back to check `ready`; if the predicate is still false, it continues parking.

### 6.3. Interrupts and park

If a thread is interrupted, `park()` can return immediately. `park()` does not clear the interrupt status. Therefore, a loop that only checks the predicate can keep parking/returning immediately in a tight loop if interrupts are not handled.

Choose a clear policy:

- If interruption means cancelling the wait, check `Thread.currentThread().isInterrupted()` and exit per contract.
- If the API wants to propagate `InterruptedException`, restore or consume the interrupt flag according to the caller's convention.
- If interruption does not change the predicate, do not assume park will wait again as before.

`Thread.interrupted()` reads and clears the current thread's interrupt status; `isInterrupted()` only reads without clearing. Use the right method for your interruption policy.

## 7. Using park/unpark properly with a predicate

A minimal illustration of a wait gate with a volatile predicate:

```java
import java.util.concurrent.locks.LockSupport;

final class OneShotGate {
    private volatile boolean open;
    private volatile Thread waiter;

    public void awaitOpen() {
        waiter = Thread.currentThread();
        while (!open) {
            LockSupport.park(this);
            if (Thread.currentThread().isInterrupted()) {
                return; // Chính sách ví dụ: caller tự xử lý trạng thái dừng.
            }
        }
    }

    public void open() {
        open = true;
        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

The example illustrates only a single waiter and a one-time gate opening; it is not a general production implementation. If there are multiple waiters, a waiter list must be managed safely. If `open()` runs before `waiter` is assigned, the volatile predicate still ensures the waiter sees the open state and does not park indefinitely; if `open` and waiter registration are more complex, a fully synchronized registration/wakeup protocol is needed.

Do not write a synchronizer based on a simple single-waiter field for multi-threaded workloads. Use AQS or built-in high-level APIs if you need a waiter queue, cancellation, timeouts, and fairness.

## 8. How AQS and LockSupport coordinate during acquire/release

AQS uses the park/unpark mechanism to avoid threads continuously polling state and wasting CPU while waiting. A typical acquire loop can be understood as follows:

1. Attempt to acquire access using an atomic state transition.
2. On failure, register a node in the synchronization queue.
3. Only a thread in an appropriate position continues attempting to acquire.
4. If it still fails, park.
5. When release signals that progress may be possible, unpark the appropriate waiter.
6. The waiter runs the state-check loop again.

This is a conceptual model. AQS also handles cancellation, interrupts, timeouts, shared propagation, and many other contention scenarios; you should not deduce every scheduling detail from this simplified diagram.

### 8.1. Non-interruptible and interruptible acquire

AQS provides acquire forms with different semantics:

- `acquire(arg)`: waits to acquire access in a mode that does not abort the acquire merely due to an interrupt; the interrupt status is preserved/restored according to the method's contract.
- `acquireInterruptibly(arg)`: allows the caller to exit with `InterruptedException` if interrupted while waiting.
- `tryAcquireNanos(arg, nanos)`: interruptible wait with a time limit.
- Corresponding shared forms: `acquireShared`, `acquireSharedInterruptibly`, and `tryAcquireSharedNanos`.

Higher-level APIs typically wrap these methods with easier-to-use semantics, such as `Lock.lockInterruptibly()`, `Semaphore.acquire()`, or timed `tryLock()`.

### 8.2. Release and waking waiters

The subclass decides when state is actually released. In exclusive mode, `tryRelease` returns true when exclusive access has been fully released; AQS can then wake a waiter. In shared mode, `tryReleaseShared` indicates whether the release can clear the path for subsequent shared acquires.

Do not call unpark arbitrarily to "grant a lock". Ownership must be determined by an atomic state transition inside the synchronizer; unpark only gives a waiting thread the chance to retry.

## 9. Condition queues differ from the synchronization queue

A `Condition` associated with a lock allows a thread to wait on a business predicate. With AQS, `ConditionObject` manages a separate condition queue:

- A thread holding an exclusive lock calls `await()`.
- The thread is placed into the condition queue and the lock is released according to the synchronizer's protocol.
- Another thread modifies the predicate and calls `signal()` or `signalAll()` while holding the lock.
- The waiter is transferred from the condition queue to the synchronization queue.
- The waiter must contend to reacquire the lock before `await()` returns.

```text
Condition queue                         Synchronization queue
---------------                         ---------------------
Thread gọi await()
       |
       v
   Chờ predicate
       |
       | signal / signalAll
       v
  Chuyển waiter ----------------------> Xếp hàng lấy lại lock
                                                |
                                                v
                                      Acquire thành công
                                                |
                                                v
                                        await() trả về
```

Because the waiter must reacquire the lock before continuing, always check the predicate in a `while` loop, not an `if`:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

AQS's `ConditionObject` is designed for exclusive synchronizers. Do not assume all shared synchronizers support Condition. With `ReentrantLock`, `newCondition()` creates an appropriate condition; with `ReentrantReadWriteLock`, conditions are only supported from the write lock.

## 10. Example of AQS hooks for a simple mutex

Normally you should use `ReentrantLock` instead of writing your own lock. The snippet below illustrates how an exclusive synchronizer can define state meaning; it is a learning example, not intended to replace the JDK's standard implementation.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.AbstractQueuedSynchronizer;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

public final class SimpleMutex implements Lock {
    private final Sync sync = new Sync();

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int ignored) {
            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(Thread.currentThread());
                return true;
            }
            return false;
        }

        protected boolean tryRelease(int ignored) {
            if (getState() == 0
                    || getExclusiveOwnerThread() != Thread.currentThread()) {
                throw new IllegalMonitorStateException();
            }
            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        protected boolean isHeldExclusively() {
            return getState() == 1
                    && getExclusiveOwnerThread() == Thread.currentThread();
        }

        boolean tryAcquireOnce() {
            return tryAcquire(1);
        }

        Condition newConditionObject() {
            return new ConditionObject();
        }
    }

    public void lock() {
        sync.acquire(1);
    }

    public void lockInterruptibly() throws InterruptedException {
        sync.acquireInterruptibly(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public boolean tryLock(long time, TimeUnit unit)
            throws InterruptedException {
        return sync.tryAcquireNanos(1, unit.toNanos(time));
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newConditionObject();
    }
}
```

In the example:

- State `0` indicates free; state `1` indicates held.
- `tryAcquire` uses CAS so only one thread transitions state from 0 to 1.
- The owner thread is recorded to validate release permission.
- `tryRelease` allows only the owner to release the lock and resets state to 0.
- `acquire`, `acquireInterruptibly`, and `tryAcquireNanos` are provided by AQS for queueing/waiting.
- `ConditionObject` uses `isHeldExclusively()` and the synchronizer's release/reacquire protocol.

This is a non-reentrant mutex: if the owner calls `lock()` again, `tryAcquire` returns false and the owner can block waiting on itself. To support reentrancy, you must encode a hold count and handle the current owner in `tryAcquire`/`tryRelease`, similar to the design of `ReentrantLock`.

A production implementation must also consider fairness, serialization, overflow/argument contracts, cancellation, contention testing, and other API details. Do not use this short example as a drop-in lock replacement in production systems.

## 11. Fairness, barging, and waiter ordering

AQS provides a waiter queue, but does not automatically impose the same fairness policy on every subclass.

- A non-fair synchronizer may let newly arriving threads try to acquire directly before queueing.
- A fair synchronizer may check whether a preceding waiter exists before letting a new thread take access.
- An unparked waiter must still contend for state again; being woken up does not mean access is guaranteed.
- The scheduler can delay a thread that has already been woken up.

For example, `ReentrantLock(true)` uses a fair policy close to wait order; `ReentrantLock()` defaults to non-fair. The no-argument `tryLock()` may bypass fairness. Read the contract of the specific API rather than assuming AQS guarantees strict FIFO.

## 12. Memory visibility and state transitions

AQS is designed around atomic state transitions and Java's memory ordering rules. For a synchronizer that follows the acquire/release contract properly, actions before release are published to a thread that subsequently acquires successfully according to the synchronizer's semantics.

API-level example: one thread updates data inside a critical section and unlocks; another thread that subsequently locks successfully can observe the published updates:

```java
lock.lock();
try {
    sharedConfig = newConfig;
} finally {
    lock.unlock();
}

// Thread khác
lock.lock();
try {
    use(sharedConfig);
} finally {
    lock.unlock();
}
```

Do not infer that calling `unpark()` alone is enough to protect all shared data. `LockSupport` handles park/unpark; predicates and application data still require proper publication/synchronization. When using high-level APIs like `Lock`, `Semaphore`, or latches, rely on the documented memory consistency contract of that API.

## 13. When should you use AQS or LockSupport directly?

In typical application code, prefer high-level APIs:

| Need | API to consider |
| --- | --- |
| Exclusive mutex with reentrancy, interruptible wait, timeout | `ReentrantLock` |
| Multiple readers and one writer | `ReentrantReadWriteLock` |
| Limit concurrent operations | `Semaphore` |
| Wait once for a group of events to complete | `CountDownLatch` |
| Coordinate multiple threads across phases | `CyclicBarrier` or `Phaser` |
| Wait for/compose asynchronous results | `Future` or `CompletableFuture` |

Only consider subclassing AQS when building a reusable synchronization primitive with clear semantics that existing standard APIs do not meet. You need to determine:

- What state represents and what its value bounds are.
- Whether acquire/release is exclusive or shared.
- When a waiter is permitted to proceed.
- Whether there is fairness or barging is allowed.
- How cancellation, interruption, and timeouts behave.
- Whether Condition is supported and how predicates are protected.
- How memory visibility is guaranteed.

Only use `LockSupport` directly when you truly need to build a low-level park/unpark mechanism and can verify the protocol for waiter registration, predicates, lost wakeups, spurious returns, interruption, and cancellation. Do not use it as a replacement for `Thread.sleep()` or a standard lock.

## 14. Common mistakes

| Mistake | Why it is wrong | How to handle it |
| --- | --- | --- |
| Thinking AQS defines state meaning itself | State is interpreted by the subclass | Design a clear state machine and invariants |
| Thinking enqueue means access was granted | The queue only manages waiting order | Only treat a successful acquire as having access |
| Thinking unpark grants the lock | Unpark only helps the waiter resume running | The waiter must retry acquire via state transition |
| Thinking waiters are always served in strict FIFO order | Synchronizers can be non-fair or allow barging | Read the fairness contract of the specific API |
| Parking once and immediately using data | Park can return spuriously or due to interrupt | Check the predicate in a loop |
| Using park/unpark without a safe predicate | May read stale state or hit lost wakeups | Use volatile/atomic/lock and a waiter registration protocol |
| Thinking multiple unparks create multiple permits | A thread has at most one permit | Design signaling around predicates, do not count unparks |
| Ignoring interrupts when parking | Park may return immediately repeatedly | Check and handle interrupt status |
| Using getState() outside the subclass protocol | Observing state does not replace acquire | Use public synchronization APIs |
| Calling signal outside an exclusive lock | Condition requires the owner to hold the associated lock | Hold the lock, then update the predicate and signal |
| Writing custom AQS just to replace ReentrantLock | Increases risk of concurrency and lifecycle bugs | Use standard synchronizers when requirements are met |
| Relying on LockSupport for data publication | Park/unpark does not replace application-state protection protocols | Use acquire/release, volatile, or appropriate atomics |

## 15. Practice exercises

### Exercise 1 — Mutex state

A custom mutex uses state `0` as free and `1` as held. Why must `tryAcquire` use compare-and-set from 0 to 1 instead of `if (getState() == 0) setState(1)`?

**Answer:** Two threads could both read state 0 before either writes 1, and then both think they acquired the lock. CAS combines checking and updating into a single atomic operation.

### Exercise 2 — Exclusive and shared

A semaphore has 3 permits remaining. Can multiple threads acquire successfully at the same time if each thread takes one permit?

**Answer:** Yes, as long as the permit state allows it. This is shared mode; each acquire changes the permit count and only fails when not enough permits remain.

### Exercise 3 — Unpark before park

Thread A calls `unpark(threadB)` before B calls `park()`. Can B block forever on that park call?

**Answer:** No, because the permit is retained; the next park call can return immediately and consume the permit. Permits do not accumulate multiple times.

### Exercise 4 — Spurious return

A thread calls `park()` and returns even though there was no unpark. Can the code immediately proceed to use the resource?

**Answer:** No. Park can return spuriously; the thread must check the predicate in a loop and continue only when the business condition is true.

### Exercise 5 — Condition queue

A thread calls `Condition.await()`, and is later signaled. Does it continue immediately when signal is called?

**Answer:** No. The waiter is moved to the synchronization queue and must successfully reacquire the lock before `await()` returns.

### Exercise 6 — Fairness

A new thread calls untimed `tryLock()` on a non-fair lock while waiters are queued. Can the new thread take the lock ahead of the waiters?

**Answer:** Yes, it can. Non-fair locks allow barging; do not assume the queue provides strict FIFO fairness.

### Exercise 7 — Choosing an API

An application needs to limit concurrent requests to at most 20. Should you subclass AQS yourself to manage permit state?

**Answer:** Usually no. `Semaphore(20)` already provides permit semantics, acquire/release, interrupts, and timeouts. Only write a custom synchronizer when there is a specific requirement that standard APIs do not meet.

## Key takeaways

- AQS provides a framework for state, acquire/release, a synchronization queue, and Condition support; subclasses define state meaning through hooks.
- Exclusive mode grants exclusive access; shared mode can allow multiple threads to proceed together if state permits.
- Queued threads must still retry acquisition after being woken up; unpark does not mean the lock is owned.
- LockSupport uses at most one permit per thread; unpark before park is still recorded, and multiple unparks do not accumulate into multiple permits.
- Park can return spuriously or due to interrupts; always check the predicate in a loop and handle interrupts per contract.
- Condition queues are separate from the synchronization queue; signal moves the waiter to the synchronization queue, and the waiter must reacquire the lock before continuing.
- Fairness is a policy of the specific synchronizer; AQS does not automatically guarantee strict FIFO for all subclasses.
- Prefer ReentrantLock, Semaphore, CountDownLatch, and other standard APIs; only subclass AQS or use LockSupport directly when truly building a new synchronization primitive.
