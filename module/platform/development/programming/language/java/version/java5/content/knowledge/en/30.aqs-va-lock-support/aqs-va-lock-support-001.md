# Role of AbstractQueuedSynchronizer in Java Synchronizers

## 1. What is AQS?

`AbstractQueuedSynchronizer` (AQS) is a foundational framework in the `java.util.concurrent.locks` package for building synchronizers based on shared state and a queue of waiting threads. AQS was introduced in Java 5 and remains the foundation of many synchronizers in modern Java.

Instead of manually writing the entire mechanism for contention, queueing, blocking, and waking threads, a custom synchronizer class extends AQS and then defines the rules for granting and releasing access. AQS provides the execution framework for acquire/release operations and coordinates threads that cannot obtain access immediately.

Standard utilities such as `ReentrantLock`, `Semaphore`, and `CountDownLatch` are based on AQS. `ReentrantReadWriteLock` also uses AQS to manage read/write access. This makes AQS an important part of the concurrency architecture in the JDK.

In typical applications, you should directly use high-level abstractions such as `Lock`, `Semaphore`, `CountDownLatch`, or `BlockingQueue`. Extending AQS is more suitable for library authors or specialized synchronization primitives when the built-in abstractions do not meet the required semantics.

After this lesson, you will be able to:

- Explain the role of AQS in Java's synchronization framework.
- Understand state, acquire/release, and the wait queue.
- Distinguish exclusive mode from shared mode.
- Describe how AQS coordinates with `LockSupport.park()` and `unpark()`.
- Recognize the place of `ConditionObject` in an exclusive synchronizer.
- Read an AQS-based synchronizer at the design level without depending on implementation details of a particular JDK version.

## 2. Where does AQS sit in the synchronization architecture?

A synchronizer typically needs to handle the following tasks:

1. Store the current state, for example whether a lock is free or held, the number of remaining permits, or the remaining completion count.
2. Decide whether the current thread is allowed to acquire access.
3. If not yet allowed, place the thread into a wait queue.
4. When the state changes, decide whether waiting threads can be woken up.
5. Ensure state changes are published in the proper order across threads.

AQS provides the common mechanism for queueing and coordinating acquire/release steps. The subclass defines the meaning of state and the rules for success/failure when acquiring or releasing access.

```text
        API công khai của synchronizer
      Lock / Semaphore / CountDownLatch
                    |
                    v
       Lớp đồng bộ cụ thể trong JDK
       định nghĩa state và chính sách
                    |
                    v
       AbstractQueuedSynchronizer
       acquire / release / wait queue
                    |
                    v
          LockSupport.park/unpark
       chặn và đánh thức thread
```

The diagram illustrates the architectural relationship at a conceptual level. Not every synchronizer in the JDK must use AQS; some constructs use their own mechanisms suited to their semantics.

## 3. State: the state managed by the synchronizer

AQS provides an integer state field through protected methods:

- `getState()`: read the current state.
- `setState(int)`: write the state.
- `compareAndSetState(expected, update)`: update the state if it still equals the expected value.

The subclass decides what state represents. Some common models:

| Synchronizer | Conceptual meaning of state |
| --- | --- |
| Exclusive mutex | 0 means unheld, 1 means held |
| Reentrant lock | Number of times the owning thread has acquired the lock |
| Semaphore | Number of permits still available to grant |
| CountDownLatch | Number of completion counts remaining to wait for |
| Read/write lock | Combined state of read access and write access |

These are conceptual meanings. How state is specifically encoded is a decision of the subclass and may differ across implementations.

AQS's state is designed for concurrent access. Subclasses typically use CAS to transition state without creating a gap between checking and updating. You should not access or modify state by bypassing the synchronization methods provided by AQS.

### 3.1. State alone does not define the entire semantics

A state value only has meaning when paired with ownership and state-transition rules. For example, a state of 1 may mean a mutex is held. However, the subclass must also determine:

- Which thread is allowed to release the mutex?
- Is the same thread allowed to acquire the lock again?
- Should other threads wait or should the acquire operation return failure immediately?
- When state returns to 0, which waiter can proceed?

AQS does not infer these domain rules on its own. The subclass must define them consistently.

## 4. Acquire and release are the two halves of the protocol

In exclusive mode, AQS provides acquire/release operations such as:

- `acquire(int)`: non-interruptible acquisition; if not yet acquired, the thread is queued and waits.
- `acquireInterruptibly(int)`: acquires access while allowing the wait to be cancelled via interrupt.
- `tryAcquireNanos(int, long)`: attempts to acquire access within a timeout period.
- `release(int)`: releases access; if the state after release can allow waiters to make progress, AQS coordinates waking a waiter.

The subclass implements the hooks:

- `tryAcquire(int)`: attempt exclusive acquisition.
- `tryRelease(int)`: attempt exclusive release.

AQS's acquire/release methods orchestrate the general algorithm; the subclass hooks decide whether the state permits the operation.

Conceptual processing flow:

```text
Thread gọi acquire
       |
       v
Lớp con thử tryAcquire
       |
  +----+----+
  |         |
thành công  thất bại
  |         |
tiếp tục    vào hàng đợi chờ
            |
            v
        park thread
            |
     có tín hiệu / interrupt
            |
            v
       thử lấy lại quyền
```

When a thread calls release, the subclass updates state according to the synchronizer's rules. If releasing allows a waiter to make progress, AQS wakes an appropriate thread so it can retry acquisition. Being woken up does not guarantee obtaining access; the thread must still check the state.

## 5. Exclusive mode and shared mode

AQS supports two acquisition modes:

**Exclusive mode**: one thread holds access at a time. This model fits a mutex or write lock.

**Shared mode**: multiple threads can acquire access together if the state permits. This model fits a semaphore or read lock.

The subclass defines the corresponding hooks:

| Mode | Acquisition hook | Release hook |
| --- | --- | --- |
| Exclusive | `tryAcquire(int)` | `tryRelease(int)` |
| Shared | `tryAcquireShared(int)` | `tryReleaseShared(int)` |

In shared mode, `tryAcquireShared(int)` has a return-value convention:

- Negative value: acquisition failed.
- Zero: acquisition succeeded, but it does not signal that a subsequent shared acquire can definitely succeed.
- Positive value: acquisition succeeded and another shared acquire may still be permitted.

The return value helps AQS determine whether continuing to wake subsequent shared waiters could be useful. `tryReleaseShared(int)` returns a boolean to indicate whether releasing can allow waiters to make progress.

Shared mode should not be understood as "unlimited". For example, a semaphore still limits the number of permits; multiple threads can only enter concurrently while enough permits remain.

## 6. The wait queue and the role of AQS

When a thread cannot acquire access immediately, AQS can place it into the synchronization queue to wait. When the state changes, waiters are woken up and attempt to acquire again.

The queue avoids having each thread repeatedly check the state in a busy-waiting loop. Instead of burning CPU polling, threads can be parked until there is a reason to run again.

Several points to understand:

- The queue stores threads waiting to acquire, not a queue of business work items.
- A woken thread must try to acquire again; the state may have already been taken by another thread first.
- Contention may occur after unpark; not every waiter gets to run immediately.
- AQS supports a FIFO policy in the queue structure, but that does not automatically force every synchronizer to grant access in FIFO order.

For example, `ReentrantLock` has fair and non-fair modes. Fair mode takes previously waiting threads into account; non-fair mode may let a newly arriving thread take the lock ahead of older waiters in some situations. Fairness policy is a decision of the synchronizer, not an automatic consequence just because AQS has a queue.

### 6.1. A synchronization queue is not a data queue

Do not use AQS like a `BlockingQueue` to store tasks or messages. AQS's internal queue serves to coordinate threads waiting to acquire synchronization access. If you need to pass work between producers and consumers, use `BlockingQueue` or an appropriate abstraction.

## 7. Relationship with LockSupport

`LockSupport` provides two low-level primitives:

- `park()`: blocks the current thread until there is a reason to continue.
- `unpark(thread)`: grants a permit to the specified thread so that one park call can return.

AQS uses the park/unpark mechanism to put waiting threads to sleep and wake them when they need to retry acquisition. As a result, AQS does not need to build a low-level thread-blocking mechanism itself.

Several important characteristics of LockSupport:

- A permit accumulates to at most one unit; calling `unpark(thread)` multiple times before the thread parks does not create multiple permits.
- Calling `unpark(thread)` before `park()` can cause the next park to return immediately due to the granted permit.
- `park()` can return due to an interrupt or a spurious return, not only due to unpark.
- `park()` does not clear the interrupt flag; code must check and handle the interrupt state itself.
- After being unparked, a thread must still check the predicate or retry acquisition; it must not assume the business condition is definitely true.

Therefore, code that uses LockSupport directly usually has to place park inside a condition-checking loop. AQS encapsulates the more complex coordination so subclasses can focus on synchronization rules.

## 8. ConditionObject and condition wait queues

AQS provides `ConditionObject` for exclusive synchronizers that want to support `Condition`. It allows a thread holding exclusive access to wait on a predicate, yield access while waiting, and reacquire access before continuing.

A synchronizer class can provide conditions for groups of waiters with different goals. For example, a lock protecting a bounded buffer might have:

- `notEmpty`: consumers wait when the buffer is empty.
- `notFull`: producers wait when the buffer is full.

`ConditionObject` is bound to an AQS synchronizer. Operations `await()`, `signal()`, and `signalAll()` must obey the synchronizer's ownership rules. The predicate must still be checked in a `while` loop, because a woken waiter does not mean the condition is still true when it reacquires access.

Not every AQS synchronizer provides conditions. Conditions fit exclusive mode; shared synchronizers such as a semaphore do not inherently have lock-style condition semantics.

## 9. Minimal example: exclusive mutex based on AQS

The example below illustrates how a subclass defines state and the `tryAcquire/tryRelease` hooks. It is a non-reentrant mutex, with only one thread owning it at a time.

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

public final class SimpleMutex {
    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public void unlock() {
        sync.release(1);
    }

    public boolean isLocked() {
        return sync.isLocked();
    }

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException("acquires must be 1");
            }

            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(Thread.currentThread());
                return true;
            }
            return false;
        }

        protected boolean tryRelease(int releases) {
            if (releases != 1) {
                throw new IllegalArgumentException("releases must be 1");
            }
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

        boolean isLocked() {
            return getState() != 0;
        }
    }
}
```

In the example:

1. A state of 0 means the mutex is free; a state of 1 means the mutex is held.
2. `tryAcquire(1)` uses CAS to transition 0 to 1. Only one thread can succeed.
3. The thread that acquires access is recorded as the exclusive owner.
4. `tryRelease(1)` allows only the current owner to release the lock, then resets state to 0.
5. AQS's `acquire(1)` and `release(1)` handle waiter coordination during acquisition/release.

This is an instructional example to show the boundary between AQS's general mechanism and the policy defined by the subclass. It does not replace `ReentrantLock`: the example is non-reentrant, has no condition support, has no fair mode, and does not yet implement the full `Lock` API. In real applications, prefer standard JDK synchronizers.

## 10. Conceptual example of shared mode

`Semaphore` is a typical example of shared acquisition. If a semaphore has three permits, up to three acquisitions can succeed concurrently; the next acquisition must wait until a permit is released.

At the AQS level, a shared synchronizer defines:

```java
protected int tryAcquireShared(int acquires) {
    // Đọc số permit hiện tại.
    // Nếu không đủ permit, trả giá trị âm.
    // Nếu đủ, CAS giảm số permit và trả 0 hoặc số dương
    // theo việc còn có thể cấp shared access tiếp hay không.
}

protected boolean tryReleaseShared(int releases) {
    // Tăng số permit bằng thao tác nguyên tử.
    // Trả true nếu việc release có thể cho waiter tiến triển.
}
```

This is pseudocode describing the contract, not a complete implementation. In practice, you must handle overflow, invalid release counts, retries when CAS fails, and the semaphore's invariants. If you need a semaphore, use `java.util.concurrent.Semaphore` instead of writing your own.

## 11. Memory consistency and acquire/release

AQS is designed to support synchronization between threads. When one thread releases a synchronizer and another thread successfully acquires the same synchronizer, operations prior to the release can be published to operations after the acquire according to the memory consistency contract of the specific abstraction.

For example, with `Lock`, a successful unlock operation has a synchronization relationship with the next successful lock on the same lock. With `Semaphore`, a release operation has a happens-before relationship with a subsequent successful acquire according to the API contract.

Points to distinguish:

- AQS provides the foundation for implementing acquire/release.
- The concrete synchronizer class defines the meaning and state-transition rules.
- Users should rely on the contract of `Lock`, `Semaphore`, or the public synchronizer in use, not on AQS's internal field/queue details.

Do not treat standalone `park()` or `unpark()` as a transaction protecting business data. Use high-level primitives with clearly specified synchronization semantics.

## 12. JDK utilities based on AQS

| Utility | Synchronization model | Conceptual role of AQS |
| --- | --- | --- |
| `ReentrantLock` | Exclusive, reentrant | Manages ownership, hold count, and waiters |
| `Semaphore` | Shared, bounded permit count | Manages the number of permits available to grant |
| `CountDownLatch` | Shared by completion threshold | Blocks waiters until count reaches 0 |
| `ReentrantReadWriteLock` | Read shared, write exclusive | Manages coordination between readers and writers |

The classes above are the application APIs to prefer. AQS is a lower-level extension foundation; you do not need to know AQS details to use these classes properly.

You should not claim that every synchronization tool in the JDK uses AQS. For example, `CyclicBarrier` uses a lock/condition in its traditional implementation, while other constructs may use their own algorithms. Treat the public API documentation as the contract; implementations may change across JDK releases.

## 13. When should you extend AQS?

Only consider AQS when building a synchronizer with clear semantics that standard abstractions do not satisfy. Before extending it, determine:

- What does state represent and what is its valid range?
- Who is allowed to acquire and release?
- Is the synchronizer exclusive or shared?
- Is reentrancy supported?
- Are interruptible acquire or timed acquire needed?
- Is a condition wait set needed?
- Is fairness a business requirement?
- What invariants must always hold when multiple threads operate concurrently?

If you cannot answer these questions yet, you should not build your own synchronizer yet. A small bug in `tryAcquire`, `tryRelease`, or memory ordering can cause deadlock, starvation, lost updates, or ownership violations.

## 14. Common mistakes

| Mistake or assumption | Correct understanding |
| --- | --- |
| AQS is a queue for storing tasks | AQS's queue stores waiters waiting to acquire synchronization access |
| Declaring state alone is enough | Must accurately define acquire/release hooks and invariants |
| AQS automatically grants locks in FIFO order in all cases | Fair/non-fair policy depends on the specific synchronizer |
| An unparked thread is guaranteed to acquire the lock | It must retry acquisition; another thread may win |
| Shared mode has no limit | A synchronizer can still bound the number of shared permits |
| `park()` only returns after `unpark()` | It can also return due to interrupt or spurious return |
| One `unpark()` creates multiple permits | A LockSupport permit accumulates to at most one unit |
| Using AQS directly is always better than Lock | AQS is a low-level framework; standard APIs are usually safer and easier to maintain |
| Internal queue details are a stable contract | Rely only on public APIs and the JDK specification |

## 15. Self-check exercises

1. Explain why AQS separates state and the `tryAcquire/tryRelease` hooks from the waiter queueing mechanism.
2. For an exclusive mutex, what do states 0 and 1 represent? What bug does CAS prevent when two threads acquire at the same time?
3. Distinguish exclusive mode from shared mode. Give an example of a suitable synchronizer for each mode.
4. What do negative, 0, and positive return values from `tryAcquireShared()` mean?
5. Why must an unparked waiter still retry acquisition?
6. An AQS-based synchronizer uses a fair policy. What in the subclass decides whether a newly arriving thread can bypass older waiters?
7. Describe the role of `LockSupport.park()` and `unpark()` in the low-level waiting mechanism.
8. Why must code calling `park()` directly check the predicate in a loop?
9. How does `ConditionObject` relate to an exclusive synchronizer? Why do shared synchronizers not inherently have similar condition semantics?
10. When should you use the built-in `Semaphore` instead of extending AQS yourself?

## 16. Principles for applying in modern Java

- Understand AQS as a foundational framework for building synchronizers, not a work queue.
- Use JDK abstractions such as `ReentrantLock`, `Semaphore`, `CountDownLatch`, and `ReentrantReadWriteLock` in typical applications.
- Only extend AQS when you need a specialized synchronization primitive and have clearly defined state, ownership, fairness, and invariants.
- Distinguish exclusive acquisition from shared acquisition.
- Treat the acquisition result as the decision point for access; unpark only wakes a thread to retry.
- When using `LockSupport` directly, always check the predicate and handle interrupts/spurious returns.
- Do not rely on AQS internal implementation details across JDK versions.
- Use the memory consistency contract of public synchronization APIs to design visibility across threads.

## References

- [Java SE 25 API – AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html) — state, acquire/release, exclusive/shared modes, and ConditionObject.
- [Java SE 25 API – LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html) — park/unpark and thread permits.
- [Java SE 25 API – ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — reentrant exclusive lock.
- [Java SE 25 API – Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html) — synchronization using shared permits.
- [Java SE 25 API – CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html) — synchronization by completion counter.
- [Java SE 25 API – ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html) — coordinating shared read access and exclusive write access.
