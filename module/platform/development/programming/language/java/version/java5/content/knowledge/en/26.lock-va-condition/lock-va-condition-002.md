# ReentrantLock and Reentrancy Semantics

`ReentrantLock` is an exclusive lock in the `java.util.concurrent.locks` package, introduced in Java 5. It allows the thread currently owning the lock to acquire that same lock multiple times without deadlocking itself. Each successful acquisition increments the lock hold count; each `unlock()` decrements the count. Other threads can only enter the protected region after the hold count returns to 0.

Reentrancy is useful when a method holding the lock calls another method that also needs the same lock. However, it does not make a sequence of operations atomic outside the scope of the lock, does not allow another thread to unlock on behalf of the owner, and does not eliminate the requirement to call `unlock()` in `finally`.

This lesson focuses on the lock ownership lifecycle, hold count, memory visibility, fairness, interruptible or timed lock waiting, and coordinating threads using `Condition`.

## 1. What is ReentrantLock?

`ReentrantLock` implements the `Lock` interface and provides an exclusive locking mechanism with behavior similar to a `synchronized` monitor, while adding the ability to:

- Wait to acquire the lock in an interruptible manner using `lockInterruptibly()`.
- Try to acquire the lock immediately without waiting using `tryLock()`.
- Wait to acquire the lock with a timeout using `tryLock(time, unit)`.
- Choose a fairness mode when creating the lock.
- Create multiple different `Condition` instances associated with the same lock.
- Observe diagnostic information such as the hold count or the thread currently holding the lock.

`ReentrantLock` does not automatically protect data. Threads must follow a shared convention: all reads/writes of the protected state are performed while holding the same lock.

Declaration example:

```java
import java.util.concurrent.locks.ReentrantLock;

public class Counter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    public int getValue() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Both increment and getValue methods use the same lock, so read/write operations on value are serialized. If another method reads value without acquiring the lock or using an equivalent synchronization mechanism, this guarantee no longer applies to that read path.

## 2. Reentrancy and hold count

A lock is reentrant when the thread currently owning it can acquire the lock again without having to wait for itself to release it. With `ReentrantLock`, each successful `lock()` by the current owner increments the hold count by one.

Example:

```java
ReentrantLock lock = new ReentrantLock();

lock.lock();             // Hold count = 1
try {
    lock.lock();         // Cùng thread lấy lại: hold count = 2
    try {
        doWork();
    } finally {
        lock.unlock();   // Hold count = 1
    }
} finally {
    lock.unlock();       // Hold count = 0, lock được nhả
}
```

If the same thread calls `lock()` a second time on a non-reentrant lock, it would wait on itself and deadlock. `ReentrantLock` avoids that self-waiting situation.

### 2.1. Nested methods sharing the same lock

A natural case is a public method calling another method in the same class, where both protect state using the same lock:

```java
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    private final ReentrantLock lock = new ReentrantLock();
    private int balance;

    public void deposit(int amount) {
        lock.lock();
        try {
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            balance += amount;
        } finally {
            lock.unlock();
        }
    }

    public void depositAndRecord(int amount) {
        lock.lock();
        try {
            deposit(amount); // Lấy lại cùng lock: hợp lệ vì lock tái nhập.
            writeAuditRecord(amount);
        } finally {
            lock.unlock();
        }
    }

    private void writeAuditRecord(int amount) {
        // Ghi audit theo implementation của ứng dụng.
    }
}
```

When depositAndRecord acquires the lock, the hold count is 1. The call to deposit acquires the same lock again, making the hold count 2. When deposit finishes, the inner unlock decrements it to 1; the thread still holds the lock while writing the audit. Only the unlock in depositAndRecord brings the hold count back to 0.

This protects balance across both the deposit operation and writing the audit within the object scope. However, if writeAuditRecord calls an external system and holds the lock for a long time, other threads wanting to access account must wait. Keep critical sections short and consider separating slow side effects from the lock if business invariants allow.

Holding the same lock also does not turn updating balance and writing the audit into a transaction with rollback. If writing the audit fails after balance has been incremented, the balance state has still changed. If the two operations require atomicity at the business level, use a transaction/outbox or an appropriate durable protocol; an in-JVM lock only coordinates threads sharing the instance.

### 2.2. Reentrant does not mean you can unlock arbitrarily

Only the thread owning the lock may call `unlock()`. Calling `unlock()` when the current thread does not own the lock throws `IllegalMonitorStateException`.

Each successful lock acquisition must have a matching release. If acquired twice but released only once, the lock remains held and other threads may wait forever. If released more times than acquired, the extra release throws an exception.

`getHoldCount()` can help diagnose how many times the current thread is holding the lock; do not use it to replace structured `try/finally` management.

## 3. Always unlock in finally

Unlike `synchronized`, an explicit lock is not automatically released when exiting a block. If code throws an exception or returns early before `unlock()`, other threads may be blocked permanently.

Standard pattern:

```java
lock.lock();
try {
    updateSharedState();
    validateState();
} finally {
    lock.unlock();
}
```

Do not write:

```java
lock.lock();
updateSharedState(); // Nếu ném exception...
lock.unlock();       // ...dòng này có thể không chạy.
```

If the lock is acquired multiple times, each acquisition needs a corresponding `try/finally` block or an equivalent structure ensuring every exit path releases the exact number of times.

### 3.1. Early return must still go through finally

```java
lock.lock();
try {
    if (!isReady()) {
        return;
    }
    process();
} finally {
    lock.unlock();
}
```

In Java, `finally` still runs when a method returns from a `try` block. Thus early returns can be used inside a locked region if `unlock()` is inside `finally`.

### 3.2. Do not transfer unlock responsibility to another thread

`ReentrantLock` binds ownership to the thread that acquired the lock. Thread A cannot acquire the lock and then hand it off to thread B to call `unlock()` on its behalf. If work needs to be handed off to another thread, thread A must exit the lock ownership region before passing the data; thread B acquires the lock itself when needed.

## 4. ReentrantLock and the Java Memory Model

A lock does not only prevent two threads from entering a critical section simultaneously; it also establishes visibility relationships under the Java Memory Model.

A successful `unlock()` on a lock happens-before a subsequent successful `lock()` on the same lock. Therefore, data writes before releasing the lock are published to the thread that acquires the lock afterward.

```text
Thread A                         Thread B
--------                         --------
lock.lock()
write shared state
lock.unlock()
       |
       | happens-before
       v
                                 lock.lock()
                                 read shared state
                                 lock.unlock()
```

Example:

```java
final class Configuration {
    private final ReentrantLock lock = new ReentrantLock();
    private String endpoint;

    public void update(String value) {
        lock.lock();
        try {
            endpoint = value;
        } finally {
            lock.unlock();
        }
    }

    public String currentEndpoint() {
        lock.lock();
        try {
            return endpoint;
        } finally {
            lock.unlock();
        }
    }
}
```

If all accesses to endpoint obey the same lock, a reader acquiring the lock after the writer's unlock will observe the previously written value. There is no need to declare endpoint as volatile merely to replace this publication mechanism.

The visibility guarantee only applies to access paths that use the right lock. A method reading endpoint directly without acquiring the lock is not automatically protected just because the class has a ReentrantLock.

## 5. Fairness: fairness under lock contention

`ReentrantLock` has two modes:

```java
ReentrantLock nonFair = new ReentrantLock();
ReentrantLock fair = new ReentrantLock(true);
```

- The default lock is non-fair.
- A fair lock prioritizes the thread that has been waiting the longest when multiple threads contend according to the lock's queueing mechanism.
- Fairness can reduce the risk of a thread continuously being bypassed by newer threads, but typically lowers throughput in some workloads.
- A fair lock does not guarantee absolute fairness from the operating system scheduler; the thread granted the lock still needs CPU time to proceed.

### 5.1. Fairness does not replace proper design

Choosing a fair lock will not fix deadlocks, overly long critical sections, or inconsistent lock ordering. It only affects the lock-granting policy under contention.

One API detail to remember: the parameterless `tryLock()` can acquire the lock even when other threads are waiting, even when the lock is configured as fair. If you need an attempt that respects fairness, you can use the timeout overload with a duration of 0:

```java
boolean acquired = lock.tryLock(0, TimeUnit.SECONDS);
```

The timed overload can throw `InterruptedException`; the caller must handle the interrupt signal. Do not use fairness as an assumption about business completion order.

## 6. Ways of waiting to acquire a lock

`Lock` provides multiple ways to acquire a lock to match the application's cancellation and timeout policies.

| API | Behavior | Result |
| --- | --- | --- |
| `lock()` | Wait until the lock is acquired; does not cancel waiting solely due to interrupt | No return value |
| `lockInterruptibly()` | Wait, but allows an interrupted thread to exit waiting | May throw `InterruptedException` |
| `tryLock()` | Try immediately, without waiting | `true` if acquired, otherwise `false` |
| `tryLock(time, unit)` | Wait at most the specified time and can be interrupted | `true` if acquired, `false` if timed out |

### 6.1. lockInterruptibly for cancellable tasks

```java
try {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Không lấy được lock vì thread bị interrupt trong lúc chờ.
}
```

If `lockInterruptibly()` throws `InterruptedException`, the thread did not acquire the lock from that call, so do not call `unlock()` for this attempt. Once the lock is successfully acquired, `finally` is responsible for releasing it.

`lock()` has no behavior to cancel waiting on interrupt. If the application needs to stop a thread waiting for a lock, `lockInterruptibly()` usually expresses intent more clearly.

### 6.2. Non-blocking tryLock

```java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    // Bận: bỏ qua, thử lại sau hoặc trả trạng thái phù hợp.
}
```

`tryLock()` is useful when you do not want to wait indefinitely. However, a continuous retry loop without backoff consumes CPU and can create additional contention. Choose the busy behavior according to business logic: skip, enqueue, return a temporary error, or retry after a bounded pause.

### 6.3. tryLock with timeout

```java
boolean acquired = false;
try {
    acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return; // Không lấy được lock trong thời hạn.
    }

    updateSharedState();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
} finally {
    if (acquired) {
        lock.unlock();
    }
}
```

The acquired variable ensures the lock is only released if acquisition succeeded. The timeout limits wait time, but does not automatically cancel other work holding the lock.

## 7. Condition: waiting for a state condition

`Condition` allows a thread to wait until a predicate (state condition) may become true. One `ReentrantLock` can create multiple conditions to distinguish different groups of waiting threads.

```java
ReentrantLock lock = new ReentrantLock();
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

Bounded queue example:

- Producers wait on `notFull` when the queue is full.
- Consumers wait on `notEmpty` when the queue is empty.
- When a producer adds an element, it signals `notEmpty`.
- When a consumer takes an element, it signals `notFull`.

### 7.1. await must be inside a loop checking the predicate

Do not write:

```java
lock.lock();
try {
    if (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Use `while`:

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

Reasons:

- `await()` can experience spurious wakeups.
- A signaled thread may have to wait for the lock to be released and reacquired.
- Another thread may change the state before the waiting thread reacquires the lock.
- A signal only indicates that the condition can be rechecked; it does not prove the predicate is definitely still true when the thread resumes.

Therefore, always recheck the predicate under the same lock before using the state.

### 7.2. await releases and reacquires the lock

When calling `condition.await()` while holding the lock:

1. The thread must own the lock associated with the condition.
2. `await()` puts the thread into a waiting state and releases the lock so another thread can change the predicate.
3. When signaled, interrupted, or spuriously woken, the thread competes to reacquire the lock.
4. `await()` only returns after the thread has reacquired the lock.

With `ReentrantLock`, if the thread was holding the lock multiple times before calling `await()`, waiting releases the lock and reacquiring restores the corresponding hold count when `await()` returns. Nevertheless, the clearest design is to call `await()` in a region with single-level lock ownership and always maintain the `try/finally` structure.

If `await()` is interrupted, the condition reacquires the lock before throwing `InterruptedException` to the caller. Therefore, the `try/finally` structure around the locked region can still safely call `unlock()` when the exception exits.

`signal()` and `signalAll()` must be called while the thread holds the corresponding lock. They wake waiting threads; the woken thread still must reacquire the lock before proceeding.

## 8. Bounded buffer example with ReentrantLock and Condition

The following example illustrates two conditions for two different predicates. This is an educational implementation of a bounded buffer; in typical applications, `BlockingQueue` is usually a simpler choice if queue semantics meet the requirements.

```java
import java.util.LinkedList;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final LinkedList<E> items = new LinkedList<E>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();
            }
            items.addLast(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }
            E item = items.removeFirst();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
```

Key observations:

- `items` is only read/written while holding `lock`.
- `notFull` and `notEmpty` are bound to this exact lock.
- Producers wait in `while` when the buffer is full.
- Consumers wait in `while` when the buffer is empty.
- After adding an element, the producer signals a waiting consumer.
- After taking an element, the consumer signals a waiting producer.
- `lockInterruptibly()` allows the thread to stop while waiting to acquire the lock; `await()` can also throw `InterruptedException`.
- `finally` always releases the lock if acquisition succeeded.

In cases with multiple producers/consumers and multiple complex conditions, consider when to use `signal()` and when to use `signalAll()`. `signalAll()` wakes every thread waiting on the condition; they will take turns competing for the lock and rechecking the predicate. It can simplify correctness, but causes many unnecessary wakeups.

## 9. Deadlock and acquisition order of multiple locks

Reentrancy does not eliminate deadlocks between multiple locks. A classic situation:

```text
Thread A                         Thread B
--------                         --------
holds lock-1                     holds lock-2
waits for lock-2                 waits for lock-1

Không thread nào có thể tiếp tục.
```

Example:

```java
// Thread A
lock1.lock();
try {
    lock2.lock();
    try {
        transferA();
    } finally {
        lock2.unlock();
    }
} finally {
    lock1.unlock();
}

// Thread B có thể deadlock nếu lấy lock2 trước rồi chờ lock1.
```

### 9.1. Define a global lock ordering

If multiple code paths must acquire the same two locks, define a single order, for example always acquiring the lock of the account with the smaller ID first and then acquiring the lock of the account with the larger ID. Every code path must follow the same rule.

Do not let one method acquire `lockA` then `lockB` while another method acquires `lockB` then `lockA`.

### 9.2. Use tryLock timeout when needing to escape circular waiting

`tryLock(timeout, unit)` can help a thread back out if it cannot acquire the second lock within the deadline:

```java
boolean firstHeld = false;
boolean secondHeld = false;

try {
    firstHeld = firstLock.tryLock(1, TimeUnit.SECONDS);
    if (!firstHeld) {
        return false;
    }

    secondHeld = secondLock.tryLock(1, TimeUnit.SECONDS);
    if (!secondHeld) {
        return false;
    }

    performTransfer();
    return true;
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return false;
} finally {
    if (secondHeld) {
        secondLock.unlock();
    }
    if (firstHeld) {
        firstLock.unlock();
    }
}
```

Timeout prevents infinite waiting in this example, but does not automatically guarantee throughput or fairness. If multiple threads constantly contend and retry together, livelock or starvation can occur. Consistent lock ordering remains the preferred design measure.

## 10. ReentrantLock and synchronized

Both mechanisms can protect critical sections and establish visibility relationships. Choose according to practical needs:

| Criterion | `synchronized` | `ReentrantLock` |
| --- | --- | --- |
| Auto-release when exiting block | Yes | No; must call `unlock()` in `finally` |
| Reentrant | Yes | Yes |
| Interruptible lock wait | No corresponding API for monitor entry | Has `lockInterruptibly()` |
| Non-blocking lock attempt | No corresponding API | Has `tryLock()` |
| Timed lock wait | No corresponding API | Has `tryLock(time, unit)` |
| Multiple conditions per lock | `wait/notify` tied to monitor | Can create multiple `Condition`s |
| Configurable fairness | No fairness option for monitor | Has fair constructor |
| Management complexity | Low | Higher, must manage ownership and unlock |

Do not replace every `synchronized` with `ReentrantLock` just because the API has more features. For simple critical sections, `synchronized` is usually easier to read and manages monitor release automatically. Choose `ReentrantLock` when interruptible acquisition, timeouts, fairness, or multiple separate conditions are needed.

## 11. Observation methods and their limits

`ReentrantLock` provides several diagnostic methods:

- `isLocked()`: indicates whether the lock is currently held by a thread at the time of observation.
- `isHeldByCurrentThread()`: indicates whether the current thread is holding the lock.
- `getHoldCount()`: the number of times the current thread holds the lock.
- `isFair()`: whether the lock is configured as fair.
- `getQueueLength()`: an estimate of the number of threads waiting to acquire the lock.

These values are for observation/diagnostics only; the state may change immediately after reading. Do not use `getQueueLength()` to decide for certain that you can enter a critical section, and do not use `isLocked()` as a substitute for `tryLock()`.

If data needs protection, rely on actual locking operations and protected invariants, not on diagnostic state snapshots.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Forgetting `unlock()` when an exception occurs | Other threads may wait forever | Place `unlock()` inside `finally` |
| Acquiring lock twice but releasing once | Hold count remains greater than 0 | Balance each acquire/release |
| Thinking another thread can unlock on one's behalf | Throws `IllegalMonitorStateException` | The owner thread releases the lock itself |
| Assuming reentrancy prevents all deadlocks | Deadlocks between multiple locks still occur | Standardize lock acquisition order |
| Calling `tryLock()` in a continuous loop | Busy spinning, contention, or livelock | Timeout, backoff, and retry policy |
| Calling `await()` outside the corresponding lock | Throws `IllegalMonitorStateException` | Acquire the lock before waiting |
| Using `if` instead of `while` around await | May continue when the predicate is still false | Always check the predicate in a loop |
| Calling `signal()` outside the lock | Throws `IllegalMonitorStateException` | Signal while owning the lock |
| Thinking signal transfers lock ownership immediately | The woken thread still has to reacquire the lock | Follow predicate and lock workflow properly |
| Holding the lock while calling slow I/O | Increases wait times and cross-layer deadlock risk | Minimize critical sections; separate I/O when invariants allow |
| Thinking a fair lock guarantees the thread always runs | The scheduler can still delay the thread | Monitor latency and choose fairness by workload |
| Using diagnostic state as a reservation | State can change immediately after reading | Use `tryLock()` or actual synchronization operations |

## 13. Practice exercises

### Exercise 1 — Hold count after nested calls

A thread calls `lock.lock()`, then calls another method that also calls `lock.lock()` on the same `ReentrantLock` object. How does the hold count change?

**Answer:** it increases from 1 to 2. When the inner method calls `unlock()`, the hold count drops back to 1; the lock is only completely released after the corresponding `unlock()` in the outer method.

### Exercise 2 — Why must unlock be in finally?

A method calls `lock.lock()`, updates state, and then calls a function that may throw an exception. If `unlock()` is placed after that function call without `finally`, what happens?

**Answer:** if an exception escapes, `unlock()` does not run; the lock remains held by the current thread and other threads may be blocked. Place `unlock()` inside `finally`.

### Exercise 3 — When to use lockInterruptibly?

A worker may be asked to stop while waiting for a lock. Should `lock()` or `lockInterruptibly()` be used?

**Answer:** use `lockInterruptibly()` if policy requires the worker to be able to abandon waiting when interrupted. If the method throws `InterruptedException`, that lock acquisition did not succeed, so do not unlock; restore the interrupt if not propagating the exception.

### Exercise 4 — Predicate after signal

A consumer waits on `notEmpty`. A producer calls `signal()`. Why must the consumer still check `while (queue.isEmpty())` after `await()` returns?

**Answer:** spurious wakeups can occur, or another consumer may take the element before the signaled thread reacquires the lock. A signal only asks to recheck the predicate; it does not guarantee the predicate is still true.

### Exercise 5 — Fair lock and tryLock

A `ReentrantLock(true)` currently has waiting threads. A new thread calls the parameterless `tryLock()`. Is the longest-waiting thread guaranteed to be prioritized?

**Answer:** no. The parameterless `tryLock()` can acquire the lock immediately if the lock is free, even when threads are waiting. If fairness must be respected, use the overload `tryLock(0, TimeUnit.SECONDS)` and handle `InterruptedException`.

### Exercise 6 — Deadlock between two locks

Thread A acquires lock X then waits for Y; thread B acquires Y then waits for X. Does `ReentrantLock` prevent this situation?

**Answer:** no. Reentrancy only allows the owner to reacquire the same lock. You need to define a consistent lock acquisition order or use timeout/tryLock with an appropriate retry policy.

## Remember

- `ReentrantLock` allows the owner to reacquire the same lock; each acquisition increments the hold count and must have a corresponding unlock.
- Only the thread owning the lock may unlock; always place unlock inside `finally`.
- `unlock()` happens-before the next successful `lock()` on the same lock, providing visibility guarantees for properly protected data.
- A fair lock prioritizes longer-waiting threads under contention, but can reduce throughput and does not control CPU scheduler fairness.
- Use `lockInterruptibly()` when waiting must be cancellable via interrupt; use `tryLock` or timed `tryLock` when wait time must be bounded.
- `Condition.await()` releases the lock and reacquires it before returning; always check the predicate in `while`, and signal while holding the lock.
- Reentrancy does not prevent deadlocks across multiple locks; standardize lock acquisition order and keep critical sections short.
- `synchronized` remains suitable for simple protected regions; use `ReentrantLock` when additional control capabilities are needed.
