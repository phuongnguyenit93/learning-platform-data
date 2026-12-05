# Safe Locking and Unlocking with try-finally

## 1. Why must unlocking happen in finally?

When multiple threads access shared data concurrently, one thread needs exclusive access while reading or updating protected state. The `Lock` interface in `java.util.concurrent.locks` provides an explicit mechanism to acquire and release locks. A common implementation is `ReentrantLock`.

The most important point when using `Lock` is that **every successful lock acquisition must have a corresponding unlock**. If code throws an exception or exits early before calling `unlock()`, other threads may have to wait forever. Therefore, after acquiring the lock, place the protected code inside a `try` block and call `unlock()` in `finally`.

Standard pattern:

~~~java
lock.lock();
try {
    // Truy cập hoặc cập nhật trạng thái được bảo vệ bởi lock.
} finally {
    lock.unlock();
}
~~~

This pattern has been the foundational rule when using `Lock` since Java 5 and remains valid in modern Java. `finally` runs when the `try` block finishes normally, executes `return`, or throws an exception, ensuring the lock is released properly even on abnormal exit paths.

This lesson belongs to the **Lock and Condition** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on lock lifecycle, safe usage with `try/finally`, conditional acquisition methods, lock ownership, reentrancy, visibility, `Condition` coordination, and mistakes that easily cause deadlocks or hang the system.

## 2. Lock and ReentrantLock

`Lock` is an interface describing lock acquisition and release operations. Some key methods:

| Method | Meaning |
|---|---|
| `lock()` | Acquire the lock; wait if another thread holds the lock |
| `lockInterruptibly()` | Wait to acquire the lock, but allow cancelling the wait via interruption |
| `tryLock()` | Try to acquire the lock immediately; return `true` if acquired |
| `tryLock(timeout, unit)` | Wait to acquire the lock for at most the specified duration |
| `unlock()` | Release the lock currently owned by the current thread |
| `newCondition()` | Create a `Condition` object bound to the lock |

`ReentrantLock` is a common implementation of `Lock`. The term “reentrant” means that a thread owning the lock can acquire that same lock again without blocking itself. Each successful lock acquisition increments the hold count; each `unlock()` decrements it once. The lock is only actually released when the hold count returns to 0.

Example:

~~~java
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock lock = new ReentrantLock();

lock.lock();
try {
    lock.lock();
    try {
        updatePart();
    } finally {
        lock.unlock();
    }
} finally {
    lock.unlock();
}
~~~

In the example, the current thread acquires the same lock twice and releases it twice. If it only releases once, the lock remains held by that thread; other threads cannot acquire the lock yet.

### A Lock must be shared properly

A lock only coordinates threads that use **the same Lock object**. If each method creates its own `new ReentrantLock()`, those methods do not protect a shared state:

~~~java
void updateA() {
    ReentrantLock lock = new ReentrantLock();
    // Khóa này không đồng bộ với lock trong updateB.
}
~~~

Typically, the lock is stored as a field of the object owning the data:

~~~java
final class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int quantity;
}
~~~

Every access path needing coordination must adhere to the same locking protocol. A thread reading or writing the field directly without acquiring the lock can still create a race condition.

## 3. The lock - try - finally - unlock pattern

The basic pattern should be written in order:

1. Acquire the lock.
2. Only enter `try` after acquisition succeeds.
3. Execute the code that needs protection.
4. Release the lock in `finally`.

Example of a thread-safe counter:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class SafeCounter {
    private final Lock lock = new ReentrantLock();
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
~~~

Both the increment and read operations acquire the same lock. `return value` is inside `try`; before the method actually returns, `finally` still runs and releases the lock.

### Why must lock acquisition be confirmed before unlocking?

The following snippet can be wrong:

~~~java
try {
    if (lock.tryLock()) {
        updateSharedState();
    }
} finally {
    lock.unlock(); // Sai nếu tryLock() trả false.
}
~~~

If `tryLock()` returns `false`, the thread does not own the lock yet `finally` still calls `unlock()`. `unlock()` can throw `IllegalMonitorStateException`. Check the result before entering `try/finally`:

~~~java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

With regular `lock()`, the call waits until the lock is acquired; the standard pattern is calling `lock.lock()` before the `try` block, then entering the `try/finally` region.

### Do not place unlock after business code

~~~java
lock.lock();
updateSharedState();
lock.unlock();
~~~

If `updateSharedState()` throws an exception or has an early `return`, `unlock()` does not run. The lock remains held and threads needing the lock may be blocked indefinitely.

Use `finally` instead of trying to remember to put `unlock()` in every branch.

## 4. Lock ownership and IllegalMonitorStateException

With `ReentrantLock`, the thread that successfully acquires the lock is the thread owning the lock. Only the owning thread may call `unlock()`.

Incorrect example:

~~~java
// Thread A
lock.lock();

// Thread B
lock.unlock(); // Không được phép.
~~~

Thread B cannot release a lock held by thread A. The call may throw `IllegalMonitorStateException`.

Do not move releasing a `ReentrantLock` into a callback or another background thread with the intention of “releasing on its behalf”. Keep the acquire/release pair in the same thread and same control flow:

~~~java
lock.lock();
try {
    doWork();
} finally {
    lock.unlock();
}
~~~

### finally must correspond to a successful acquire

If using `tryLock()`, only call `unlock()` when the result is `true`:

~~~java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    handleBusyResource();
}
~~~

Do not write:

~~~java
try {
    if (lock.tryLock()) {
        updateSharedState();
    }
} finally {
    lock.unlock(); // Sai nếu tryLock trả false.
}
~~~

When `tryLock()` returns `false`, the thread does not own the lock. `finally` must not call `unlock()` in that case.

## 5. Using tryLock to avoid waiting indefinitely

`tryLock()` attempts to acquire the lock immediately. It returns `true` if acquired and `false` if the lock is currently held by another thread at the time of the attempt.

Example:

~~~java
if (!lock.tryLock()) {
    return;
}

try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

This approach is suitable when the caller can skip or defer the operation if the resource is busy. Do not use it if business logic requires the operation to be executed and the caller has no retry or error-reporting mechanism.

### tryLock with timeout

If waiting for a finite duration is acceptable, use the timed overload:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

boolean updateWithTimeout(Lock lock)
        throws InterruptedException {

    if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        updateSharedState();
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

This method:

- Returns `true` when the lock is acquired and the operation has run.
- Returns `false` if the wait time expires without acquiring the lock.
- Can throw `InterruptedException` if the thread is interrupted while waiting.

The timed overload allows the caller to respond to interruption and avoid infinite waiting. When catching `InterruptedException` at a layer that cannot propagate it, restore the interrupt status and exit according to the application's policy.

### Fairness and tryLock

`ReentrantLock` can be created with a fairness mode:

~~~java
ReentrantLock fairLock = new ReentrantLock(true);
~~~

A fair lock tries to prioritize the thread that has waited longest according to the lock's wait queue, but does not guarantee absolute fairness across the entire OS scheduling and usually incurs throughput overhead.

One detail to remember: an untimed `tryLock()` call can acquire the lock even if another thread is waiting, even on a fair lock. If fairness must be respected while waiting, use the `tryLock(timeout, unit)` overload.

Do not enable fairness by default for every lock. Choose based on latency requirements, starvation, and actual load measurement results.

## 6. Using lockInterruptibly when waiting for a lock can be cancelled

`lock()` does not provide an exit point via `InterruptedException` while a thread is waiting to acquire the lock. If the thread receives an interrupt while waiting, it keeps waiting; when it acquires the lock, the interrupt status is preserved. If you want to cancel waiting via interruption, use `lockInterruptibly()`:

~~~java
void updateInterruptibly(Lock lock)
        throws InterruptedException {

    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

If the thread is interrupted before or while waiting, the method can throw `InterruptedException` instead of continuing to wait to acquire the lock. Because the exception is thrown before acquiring the lock, the `try/finally` block protecting the processing only begins after acquisition succeeds.

This is a suitable choice in cancellable background tasks, executor workers, or requests with deadlines. If the method cannot propagate checked exceptions, catch it, restore the interrupt status, and exit according to policy.

### Distinguishing lock acquisition methods

| Acquisition method | Waits? | Has timeout? | Responds to interruption while waiting? |
|---|---|---|---|
| `lock()` | Yes | No | Does not throw `InterruptedException` to cancel waiting |
| `lockInterruptibly()` | Yes | No | Yes |
| `tryLock()` | No | No | Does not wait so there is no lock-waiting phase |
| `tryLock(timeout, unit)` | Yes, bounded | Yes | Yes |

Choose the method based on the task's contract: must wait, can skip, has a deadline, or needs cancellation support.

## 7. How do locks protect data?

A lock does not only prevent two threads from updating at the same time. Releasing and reacquiring the same lock also creates visibility relationships under the Java Memory Model.

When a thread successfully releases a `Lock`, preceding actions in the protected region happen-before a subsequent successful acquisition of that same lock by another thread (happens-before).

Example:

~~~java
final class SharedState {
    private final Lock lock = new ReentrantLock();
    private int value;

    void setValue(int newValue) {
        lock.lock();
        try {
            value = newValue;
        } finally {
            lock.unlock();
        }
    }

    int getValue() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

When both `setValue` and `getValue` use the same lock, the reader's lock acquisition can observe the update published through the previous unlock.

If a code path reads `value` without acquiring the lock, that read path does not automatically receive the same guarantee just because another path uses the lock. The protection protocol must be followed by all access paths to shared data.

### Do not return mutable references outside the locked region arbitrarily

Example:

~~~java
List<String> getItems() {
    lock.lock();
    try {
        return items;
    } finally {
        lock.unlock();
    }
}
~~~

The lock only protects obtaining the reference. After returning, the caller can modify the list without holding the lock. If a snapshot is needed, create a copy inside the locked region:

~~~java
List<String> getItemsSnapshot() {
    lock.lock();
    try {
        return new ArrayList<String>(items);
    } finally {
        lock.unlock();
    }
}
~~~

This copy is only a shallow snapshot. If elements inside are also mutable and shared, immutability or an appropriate synchronization mechanism is needed for those elements themselves.

## 8. Keep locked regions short and avoid calling external code

The longer a lock is held, the longer other threads must wait. Place only operations that need protection inside the locked region:

~~~java
lock.lock();
try {
    updateInMemoryState();
} finally {
    lock.unlock();
}

publishEvent();
~~~

If possible, perform I/O, network calls, database queries, slow logging, or external callbacks after releasing the lock. Such operations can wait a long time or call back into the component holding the lock, increasing deadlock risk and latency.

However, do not split operations out of the locked region if doing so breaks invariants. Identify exactly which state must be updated atomically, then shrink the locked region around that part.

### Do not wait on a Future while holding a lock if the task needs the same lock

A common mistake:

~~~java
lock.lock();
try {
    Future<?> future = executor.submit(task);
    future.get();
} finally {
    lock.unlock();
}
~~~

If `task` needs the same lock to complete, the current thread holds the lock and waits for the future; the worker needs the lock to proceed. Both wait for each other and the system deadlocks.

Submit the task and wait for the result outside the locked region unless there is a special synchronization reason. If the task must read protected data, capture the necessary snapshot inside the locked region and pass the snapshot to the task.

## 9. Locking multiple resources and lock acquisition order

If an operation needs two locks, all code paths should acquire them in the same global order. If thread A acquires lock X then waits for Y, while thread B acquires Y then waits for X, both can deadlock.

Diagram:

~~~text
Thread A                 Thread B
--------                 --------
lock(X)                  lock(Y)
wait for Y               wait for X
   |                        |
   +------ deadlock --------+
~~~

A simple way is to establish a fixed order, e.g. always acquire X before Y:

~~~java
lockX.lock();
try {
    lockY.lock();
    try {
        transferBetweenResources();
    } finally {
        lockY.unlock();
    }
} finally {
    lockX.unlock();
}
~~~

Both threads must obey this order. Nesting `try/finally` ensures each lock is released in reverse order when exiting.

If a global order cannot be applied, consider `tryLock` for both locks and releasing the already-acquired lock if the other cannot be acquired, then retrying with backoff. This approach needs bounded retries and must avoid continuous busy loops.

## 10. Condition: waiting for a condition while releasing the lock

`Condition` works with `Lock` so a thread waits until a business condition becomes true. It replaces monitor-bound wait/wake operations in situations requiring multiple conditions on the same lock.

Create a condition from a lock:

~~~java
private final Lock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
~~~

Consumer thread waiting for data:

~~~java
String take() throws InterruptedException {
    lock.lock();
    try {
        while (items.isEmpty()) {
            notEmpty.await();
        }

        return items.remove(0);
    } finally {
        lock.unlock();
    }
}
~~~

When calling `await()`:

1. The thread must own the lock associated with the condition.
2. `await()` temporarily releases the lock and puts the thread into a waiting state.
3. Another thread can acquire the lock, update the condition, and call `signal` or `signalAll`.
4. The waiting thread is woken up and must reacquire the lock before `await()` returns normally or throws an exception per contract.

You must still use `while`, not `if`, because a condition can experience spurious wakeups or the condition may have changed before the thread reacquires the lock.

Producer thread:

~~~java
void put(String item) {
    lock.lock();
    try {
        items.add(item);
        notEmpty.signal();
    } finally {
        lock.unlock();
    }
}
~~~

`signal()` wakes up one thread waiting on the condition; `signalAll()` wakes up all waiting threads. Woken threads still must reacquire the lock before continuing. Choose signal or signalAll based on the condition and the number of consumers that can make progress.

### await also needs try/finally

`await()` can throw `InterruptedException`. If an exception occurs, `finally` still ensures the lock is released since the current thread owns it according to the `Condition` contract. Do not catch the exception and proceed using unchecked state.

## 11. Lock is not AutoCloseable

`Lock` does not implement `AutoCloseable`, so try-with-resources cannot be used directly like a file or stream:

~~~java
// Không hợp lệ: Lock không phải AutoCloseable.
try (Lock ignored = lock) {
    updateSharedState();
}
~~~

With `Lock`, the standard pattern remains:

~~~java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Do not create a custom wrapper just to make syntax shorter if the wrapper cannot guarantee thread ownership and proper lock release. `try/finally` expresses the acquire/release relationship most clearly.

## 12. When to use synchronized, when to use Lock?

Both `synchronized` and `Lock` can protect shared data regions. `synchronized` is usually simpler when only lexical-scope monitor locking is needed. `Lock` is useful when flexible lock acquisition control is required.

| Need | Usually suitable choice |
|---|---|
| Protect a simple code region | `synchronized` |
| Need non-blocking lock attempt | `tryLock()` |
| Need timeout when waiting for a lock | `tryLock(timeout, unit)` |
| Need to cancel lock waiting via interruption | `lockInterruptibly()` |
| Need multiple conditions on one lock | `Lock` and `Condition` |
| Need configurable fairness | `ReentrantLock(true)` |
| Want concise code, automatic monitor release on block exit | `synchronized` |

Do not replace `synchronized` with `ReentrantLock` just because the API is newer. Choose the simplest abstraction that meets the requirements and ensure all access paths to shared state follow the same protocol.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting unlock on exception | Lock stays held, other threads wait forever | Place `unlock()` in `finally` |
| Calling unlock even though lock was not acquired | `IllegalMonitorStateException` | Only enter `try/finally` after successful acquire |
| Calling unlock from another thread | Ownership violation | Acquire and release in the same thread |
| Unlocking only in the success branch | Error or early return branches leak the lock | Use `finally` |
| Creating a new lock inside each method | Methods do not synchronize with each other | Share a single lock bound to the state |
| Using `if` before `Condition.await()` | May continue when the condition is not yet true | Check the condition in `while` |
| Holding the lock while calling I/O or waiting on Future | Increases latency, possible deadlock | Shrink locked region and wait outside |
| Acquiring multiple locks in different orders | Circular deadlock | Define a global lock acquisition order |
| Thinking `tryLock()` respects fairness | Can acquire the lock ahead of waiting threads | Use timed `tryLock` if fairness is needed |
| Thinking a lock also protects unlocked accesses | Race condition and visibility are not guaranteed | All shared access paths use the same protocol |
| Using Lock in try-with-resources | Does not compile because Lock is not AutoCloseable | Use `try/finally` |

## 14. Complete example: transferring money between two accounts

The following example protects balances with each account's own lock. To avoid deadlock when two threads transfer money in opposite directions, the two locks are acquired in a fixed ID order:

In the example, account IDs must be unique and immutable. If two different accounts share the same ID, the lock ordering rule is no longer consistently determined and deadlock can still occur.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    private final long id;
    private final Lock lock = new ReentrantLock();
    private long balance;

    Account(long id, long initialBalance) {
        this.id = id;
        this.balance = initialBalance;
    }

    long getBalance() {
        lock.lock();
        try {
            return balance;
        } finally {
            lock.unlock();
        }
    }

    private void subtract(long amount) {
        balance -= amount;
    }

    private void add(long amount) {
        balance += amount;
    }

    static boolean transfer(Account from, Account to, long amount) {
        if (from == null || to == null || amount <= 0) {
            throw new IllegalArgumentException("Tham số không hợp lệ");
        }

        if (from == to) {
            return true;
        }

        Account first = from.id < to.id ? from : to;
        Account second = first == from ? to : from;

        first.lock.lock();
        try {
            second.lock.lock();
            try {
                if (from.balance < amount) {
                    return false;
                }

                from.subtract(amount);
                to.add(amount);
                return true;
            } finally {
                second.lock.unlock();
            }
        } finally {
            first.lock.unlock();
        }
    }
}
~~~

Key points:

- Both locks are always acquired in ascending ID order.
- If there is an exception or early return, `finally` releases the second lock and then the first lock.
- Balance checking and updating both accounts are inside the same protected region.
- All external balance reads must acquire the account's proper lock.
- Internal update methods are only called when the caller already holds the corresponding account lock.

This is an example of multi-resource locking structure; in real systems you need to check for amount overflow, use appropriate numeric types, and prevent internal operations from being called improperly from outside.

## 15. Self-check exercises

### Exercise 1 — Does finally run on return?

~~~java
lock.lock();
try {
    return readValue();
} finally {
    lock.unlock();
}
~~~

Is `unlock()` called before the method returns?

**Answer:** Yes. The `finally` block runs before control leaves the method, even when `try` contains `return`.

### Exercise 2 — tryLock returns false

`lock.tryLock()` returns `false`. Can `lock.unlock()` be called in `finally`?

**Answer:** No. The thread has not acquired the lock so it does not own the lock. Only call unlock when acquisition succeeds.

### Exercise 3 — Exception inside locked region

A method acquires a lock, then code inside `try` throws `RuntimeException`. What happens if `unlock()` is inside `finally`?

**Answer:** `finally` runs and releases the lock; the original exception continues to propagate to the caller if `unlock()` completes normally.

### Exercise 4 — ReentrantLock

A thread calls `lock.lock()` twice on the same `ReentrantLock`. How many times must `unlock()` be called so another thread can acquire the lock?

**Answer:** Twice. Each successful acquire must have a corresponding release.

### Exercise 5 — lockInterruptibly

A worker is waiting for a lock and receives an interrupt. Which method allows waiting to be cancelled with `InterruptedException`?

**Answer:** `lock.lockInterruptibly()`. Regular `lock()` does not provide waiting cancellation in that way.

### Exercise 6 — Condition

Why does the condition before `await()` need to be checked in a `while` loop?

**Answer:** Because spurious wakeups can occur or the condition can change before the thread reacquires the lock. The loop forces rechecking the predicate after every wakeup.

### Exercise 7 — Deadlock due to lock ordering

Thread A acquires X then Y; thread B acquires Y then X. What is the risk and the simple prevention method?

**Answer:** Circular deadlock can occur. Define a global lock acquisition order and ensure every thread acquires locks in the same order.

### Exercise 8 — Does Lock protect visibility?

One thread writes a field while holding a lock. Another thread reads the field without acquiring the same lock. Does that read path receive the happens-before guarantee from the lock?

**Answer:** No. The visibility guarantee relies on the pair of unlock and the subsequent successful lock of the same lock. All access paths to the data must adhere to the same synchronization protocol.

## 16. Takeaways for applying in modern Java

**With `Lock`, acquire the lock first, put protected code inside `try`, and release the lock in `finally`.** Only release the lock after a successful acquire and within the owning thread. `ReentrantLock` allows the same thread to reacquire the lock, but each successful acquisition still needs a matching `unlock()`.

Choose `lock()` when waiting is required, `lockInterruptibly()` when waiting must be cancellable via interruption, `tryLock()` when the operation can be skipped if the lock is busy, and `tryLock(timeout, unit)` when there is a time limit. Use the same lock for all access paths to protected state; keep locked regions short, avoid I/O or waiting on Futures inside, and acquire multiple locks in a consistent order.

`Condition.await()` releases the lock while waiting and reacquires it before continuing; always check the predicate in a `while` loop. `Lock` is not `AutoCloseable`, so the `try/finally` pattern remains the clear way to manage lock lifecycle in modern Java.
