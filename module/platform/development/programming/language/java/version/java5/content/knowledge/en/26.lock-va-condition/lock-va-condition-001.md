# Lock vs. synchronized: Explicit Control Differences

## 1. Why does Java have Lock alongside synchronized?

When multiple threads modify state concurrently, an application needs to protect critical sections to avoid race conditions. Since Java 5, the `java.util.concurrent.locks` package provides the `Lock` interface and implementations such as `ReentrantLock`. They allow programmers to more explicitly control how locks are acquired, wait times, responsiveness to interruption, and wait conditions.

The `synchronized` keyword remains an important, concise, and safe tool for many ordinary critical sections. `Lock` adds capabilities that `synchronized` syntax does not express directly, such as non-blocking lock acquisition attempts, timed waiting, interruptible lock acquisition, and creating multiple wait condition groups on the same lock.

`Lock` is neither inherently faster than `synchronized` nor automatically makes a concurrent algorithm correct. It grants additional control and therefore requires the author to take responsibility for releasing the lock properly.

After this lesson, you can:

- Understand the `Lock` contract and how to use `ReentrantLock`.
- Choose between `lock`, `lockInterruptibly`, `tryLock`, and timed `tryLock`.
- Ensure `unlock` is always called in `finally`.
- Use `Condition` with `await`, `signal`, and `signalAll`.
- Understand why conditions must be checked inside a `while` loop.
- Compare `Lock` with `synchronized` and recognize when `ReadWriteLock` or `StampedLock` is needed.

## 2. Lock is an explicit locking contract

`Lock` is an interface describing lock acquisition and release operations. Key methods:

| Method | Meaning |
| --- | --- |
| `lock()` | Acquire the lock; wait if another thread is holding it |
| `lockInterruptibly()` | Wait to acquire the lock, but allow interruption to cancel waiting |
| `tryLock()` | Try to acquire the lock immediately; return `false` if not acquired |
| `tryLock(time, unit)` | Wait at most the specified time to acquire the lock |
| `unlock()` | Release the lock; only the thread owning the lock may call it |
| `newCondition()` | Create a `Condition` object bound to the lock |

Unlike `synchronized`, acquiring and releasing a `Lock` is written as API calls. Therefore, code must place `unlock()` in `finally` to ensure the lock is released even when the critical section body returns early or throws an exception.

## 3. ReentrantLock: the common implementation

`ReentrantLock` is a reentrant lock (*reentrant*): the thread currently owning the lock can acquire that same lock again. Each successful acquisition increments the hold count; `unlock()` must be called a matching number of times to actually release the lock for other threads.

Example of a thread-safe counter:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class SafeCounter {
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

    public int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Every read/write access path to `value` in the example acquires the same lock. If another method reads or modifies `value` without acquiring the lock, the thread-safety invariant is broken.

### 3.1. Why must unlock be inside finally?

Do not write:

```java
lock.lock();
updateSharedState();
lock.unlock();
```

If `updateSharedState()` throws an exception, the `unlock()` call is not executed and other threads may be blocked indefinitely.

Correct pattern:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Only the thread owning the lock may call `unlock()`. Calling it from another thread causes `IllegalMonitorStateException` with `ReentrantLock`. Do not transfer lock release to another thread as a way of completing asynchronous work.

### 3.2. Reentrant does not mean you can forget unlock

For example, a method that has already acquired the lock calls another method that also acquires the same lock:

```java
void update() {
    lock.lock();
    try {
        updatePart();
    } finally {
        lock.unlock();
    }
}

void updatePart() {
    lock.lock();
    try {
        // Có thể lấy lại cùng ReentrantLock từ cùng luồng.
    } finally {
        lock.unlock();
    }
}
```

This is valid because the lock is reentrant. Every successful `lock()` must have a corresponding `unlock()`. If one release is missing, the lock remains held after the outer method finishes.

## 4. Ways to acquire a lock and choosing appropriately

### 4.1. lock: wait until the lock is acquired

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

`lock()` is simple and appropriate when the thread must execute the critical section and there is no requirement for a timeout or cancelling the wait via interruption. If the thread is interrupted while waiting on `lock()`, the interrupt status is preserved, but the call does not terminate solely because of the interruption.

### 4.2. lockInterruptibly: waiting can be cancelled

```java
try {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

`lockInterruptibly()` allows a thread waiting to acquire the lock to respond to interruption with `InterruptedException`. This method is suitable when a task must be able to stop upon shutdown, cancellation, or caller deadline requests.

If `lockInterruptibly()` throws an exception before acquiring the lock, do not call `unlock()` for that lock. The inner `finally` block only begins after lock acquisition succeeds.

### 4.3. tryLock: try immediately without waiting

```java
if (!lock.tryLock()) {
    return false;
}
try {
    updateSharedState();
    return true;
} finally {
    lock.unlock();
}
```

`tryLock()` returns immediately. If the lock is being held by another thread, the caller can skip the work, retry later, use a fallback path, or return a busy signal. Do not write a retry loop without pause because it can create busy spinning and make it difficult for the lock-holding thread to make progress.

With a `ReentrantLock` configured with fairness, the untimed `tryLock()` call can still acquire the lock ahead of waiting threads. If you need to respect the fairness policy, use the overload with a 0 timeout (`tryLock(0, TimeUnit.SECONDS)`), while also handling `InterruptedException`.

### 4.4. tryLock with timeout

```java
if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    return false;
}
try {
    updateSharedState();
    return true;
} finally {
    lock.unlock();
}
```

The caller waits at most 200 ms to acquire the lock. This is a useful option when the system needs to bound lock wait time and respond to overload instead of holding requests indefinitely.

The timed overload declares `InterruptedException`. If interruption occurs while waiting, the caller can exit early. The lock acquisition timeout is also different from the timeout for processing the entire request: after acquiring the lock, code inside still needs its own deadline if it may wait on I/O or other resources.

### 4.5. Quick comparison

| Requirement | API |
| --- | --- |
| Must definitely enter the critical section | `lock()` |
| Wait, but must be cancellable on interrupt | `lockInterruptibly()` |
| Try once, do not wait | `tryLock()` |
| Wait at most a duration of time | `tryLock(timeout, unit)` |

Do not use `tryLock()` as a default replacement for `lock()`. Only choose it when the application has clear behavior if the lock cannot be acquired.

## 5. Fairness: fairness under lock contention

`ReentrantLock` can be created with a fairness option:

```java
Lock fairLock = new ReentrantLock(true);
Lock defaultLock = new ReentrantLock();
```

- Non-fair locks generally favor throughput and may allow a newly arriving thread to acquire the lock ahead of waiting threads.
- Fair locks attempt to favor threads that have been waiting longer under contention.
- Fairness can reduce throughput due to coordination overhead and reduced opportunity to take advantage of a currently running thread.
- Lock fairness does not guarantee that the operating system scheduler will run threads in exact order or that there will be no starvation on other resources.

Only enable fairness when business requirements or operational metrics show a need to reduce situations where some threads wait too long. Do not enable it just from thinking that fairness is always faster or always fairer across the entire system.

## 6. Memory visibility and happens-before of Lock

`Lock` does not only prevent multiple threads from entering a critical section at the same time. Its contract also specifies memory relationships:

- A successful `unlock()` on a lock *happens-before* a subsequent successful `lock()` on the same lock.
- Writes inside the critical section before releasing the lock are published to the thread that acquires the same lock afterward.

Example:

```java
final class SharedState {
    private final Lock lock = new ReentrantLock();
    private int value;

    void write(int newValue) {
        lock.lock();
        try {
            value = newValue;
        } finally {
            lock.unlock();
        }
    }

    int read() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

The writing thread releases the lock after updating. The reading thread acquires that exact lock before reading `value`, thus having visibility under the `Lock` contract.

The important condition is that all access paths needing coordination must use the same lock object. Using two different `ReentrantLock` instances to protect the same variable does not create a shared happens-before relationship between the two threads.

## 7. Condition: multiple wait groups on the same Lock

`Condition` provides wait/wake operations bound to a `Lock`. It is similar to a monitor's `wait`/`notify` mechanism, but allows a single lock to have multiple separate condition queues.

Create conditions from a lock:

```java
Lock lock = new ReentrantLock();
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

Example with two conditions:

- `notEmpty`: consumers wait when the buffer is empty.
- `notFull`: producers wait when the buffer is full.

When a producer adds an element, it can wake up a consumer waiting on `notEmpty`. When a consumer takes an element, it can wake up a producer waiting on `notFull`. The two wait groups are separated instead of waiting together on a single monitor.

### 7.1. Main methods

| Method | Meaning |
| --- | --- |
| `await()` | Wait; temporarily release the lock and reacquire it before continuing |
| `awaitUninterruptibly()` | Wait without terminating solely due to interruption; interrupt status is restored upon return per contract |
| `awaitNanos(nanos)` | Wait at most the duration in nanoseconds |
| `await(time, unit)` | Timed wait, returning a boolean indicating whether it may have been signaled before timeout |
| `awaitUntil(date)` | Wait until an absolute point in time or until signaled |
| `signal()` | Wake up one thread waiting on the condition |
| `signalAll()` | Wake up all threads waiting on the condition |

A thread must be holding the corresponding lock when calling `await`, `signal`, or `signalAll`. Otherwise, implementations like `ReentrantLock` throw `IllegalMonitorStateException`.

### 7.2. await releases and reacquires the lock

When calling `condition.await()`:

1. The thread must currently own the lock.
2. Condition records the waiting thread and releases the lock atomically with transitioning to the waiting state.
3. Another thread can acquire the lock and modify state.
4. When signaled, timed out, or interrupted, the waiting thread competes to reacquire the lock.
5. `await()` only returns or throws `InterruptedException` after the thread has reacquired the lock.

Therefore, the caller still needs to put `unlock()` in `finally` surrounding the locked region.

## 8. Why must while be used around await?

Do not write:

```java
lock.lock();
try {
    if (queue.isEmpty()) {
        notEmpty.await();
    }
    return queue.remove();
} finally {
    lock.unlock();
}
```

The condition must be checked with `while`:

```java
lock.lock();
try {
    while (queue.isEmpty()) {
        notEmpty.await();
    }
    return queue.remove();
} finally {
    lock.unlock();
}
```

There are three reasons:

1. **Spurious wakeup:** `await()` can return without a corresponding signal.
2. **Contention after signal:** another thread might take the element before the waiter reacquires the lock.
3. **Condition may change:** a signal only indicates that state may have changed; the caller must recheck the actual predicate.

General rule: always place `await()` inside a `while` loop checking the condition protected by the same lock. Do not treat `signal()` as proof that the condition is definitely true when the waiter resumes.

## 9. Complete example: bounded buffer with two Conditions

A fixed-capacity buffer needs two conditions:

- Producers only add when the buffer is not full.
- Consumers only take when the buffer is not empty.

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final Queue<E> queue = new ArrayDeque<>();
    private final int capacity;
    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        Objects.requireNonNull(item);
        lock.lockInterruptibly();
        try {
            while (queue.size() == capacity) {
                notFull.await();
            }
            queue.add(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (queue.isEmpty()) {
                notEmpty.await();
            }
            E item = queue.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return queue.size();
        } finally {
            lock.unlock();
        }
    }
}
```

### 9.1. Flow analysis

When a producer calls `put`:

1. Acquire the lock interruptibly.
2. If the buffer is full, wait on `notFull`; `await()` temporarily releases the lock.
3. When space becomes available, reacquire the lock and recheck the condition.
4. Add the element and then signal a consumer waiting on `notEmpty`.
5. Release the lock in `finally`.

When a consumer calls `take`, the flow is similar in reverse: wait on `notEmpty` if empty, take the element, and signal `notFull` so a producer can add more.

This example illustrates the condition mechanism; if you just need a producer-consumer queue in an application, `ArrayBlockingQueue` or `LinkedBlockingQueue` is usually a simpler choice since they already implement these rules.

### 9.2. When to use signal vs. signalAll?

- Use `signal()` when a state change typically allows only one waiter to make progress, such as adding one element for one consumer to take.
- Use `signalAll()` when a change can make the condition true for multiple waiters simultaneously, or when all need to wake up to re-evaluate the condition themselves.
- Using `signalAll()` can cause many threads to wake up and contend for the same lock (*thundering herd*), so do not call it indiscriminately.

The thread calling `signal` must hold the lock. Usually update state first and then signal within the same critical section so waiters, upon reacquiring the lock, can read the updated state.

## 10. Condition with timeout and interruption handling

If a consumer only wants to wait for data for at most 500 ms:

```java
import java.util.concurrent.TimeUnit;

lock.lockInterruptibly();
try {
    long remaining = TimeUnit.MILLISECONDS.toNanos(500);
    while (queue.isEmpty() && remaining > 0L) {
        remaining = notEmpty.awaitNanos(remaining);
    }

    if (queue.isEmpty()) {
        return null;
    }
    return queue.remove();
} finally {
    lock.unlock();
}
```

`awaitNanos` returns the remaining time after waiting. The loop continues checking the condition and the deadline, avoiding resetting the entire timeout after each wakeup.

`await()` and `awaitNanos()` can throw `InterruptedException`. If the current layer cannot handle interruption, propagate it or restore the interrupt flag after catching the exception. Do not swallow interruption and continue as if the task were never asked to stop.

## 11. Lock and synchronized: practical differences

| Criterion | `synchronized` | `Lock` / `ReentrantLock` |
| --- | --- | --- |
| How lock is acquired | Language syntax | Call `lock()` or corresponding method |
| Lock release | Automatic when exiting block/method, including on exception | Must call `unlock()`, typically in `finally` |
| Non-blocking lock attempt | No direct syntactic equivalent | Has `tryLock()` |
| Timed wait | No corresponding monitor syntax | Has `tryLock(timeout, unit)` |
| Interruptible lock wait | Not directly | Has `lockInterruptibly()` |
| Multiple wait condition groups | One monitor has one wait set | Can create multiple `Condition`s from one lock |
| Fairness | No fairness option in syntax | `ReentrantLock` has a constructor supporting fairness |
| Reentrancy | Yes | `ReentrantLock` has it |
| Visibility semantics | Has monitor happens-before rules | Has unlock/lock happens-before rules |

### 11.1. When is synchronized a better fit?

Prefer `synchronized` when:

- The critical section is short and simple.
- Only mutual exclusion and visibility are needed.
- Timeout, interruptible acquisition, or multiple conditions are not needed.
- You want to reduce the risk of forgetting to release the lock.

`synchronized` is a modern choice optimized by the JVM; do not replace every block with `ReentrantLock` just because the API has more methods.

### 11.2. When is Lock a better fit?

Consider `Lock` when:

- You need to try acquiring the lock and have a fallback branch if it fails.
- You need a timeout to bound wait time.
- The task must be cancellable when a thread is interrupted while waiting for the lock.
- You need multiple waiter groups with different conditions.
- You need fairness configuration or lock state observation in operations.

Choosing `Lock` must come with clear locking conventions, an acquisition order for multiple locks, and verification that every code path releases the lock.

## 12. Avoiding deadlock when using multiple Locks

Deadlock can occur when two threads acquire multiple locks in opposite orders:

```text
Thread A                 Thread B
--------                 --------
lock X                   lock Y
chờ lock Y               chờ lock X
```

A common prevention approach is defining a global lock acquisition order and ensuring every code path adheres to that order:

```text
Luôn lấy lock X trước lock Y
Không có đường code nào lấy Y rồi mới lấy X
```

If infinite waiting must be avoided, you can use `tryLock(timeout, unit)` for each lock and release already-acquired locks if the next lock cannot be acquired. However, timeouts do not automatically solve all design flaws; you must handle retries, fairness, and the risk of livelock when multiple threads repeatedly back off and retry at the same time.

## 13. Other Lock types in modern Java

### 13.1. ReentrantReadWriteLock

`ReentrantReadWriteLock` provides two locks:

- The read lock allows multiple readers to hold the lock concurrently if there is no conflicting writer.
- The write lock requires exclusive access to update state.

It can be useful when data is read frequently and updated rarely, though coordination overhead may not be worthwhile if critical sections are short or contention is low.

Do not assume that multiple readers always make an application faster. Benchmark and understand fairness policy, lock hold duration, and read/write ratio. Upgrading directly from a read lock to a write lock can cause deadlock; if an update is needed, you usually must release the read lock, acquire the write lock, and recheck the condition.

### 13.2. StampedLock

`StampedLock` provides write locks, read locks, and optimistic reads. Optimistic reads allow reading without acquiring a read lock; the caller must check the stamp with `validate()` and reread under a read lock if a writer intervened.

Characteristics to remember:

- Not reentrant; do not use like `ReentrantLock`.
- Does not implement the `Lock` interface and does not provide `Condition`.
- Optimistic read is only suitable when it is possible to validate and reread if data changed.
- Must strictly follow the stamp-based unlock protocol.

This is a specialized tool for read-heavy workloads; use `ReentrantLock` or `synchronized` if the requirement is simply an ordinary critical section.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Forgetting `unlock()` | Other threads may wait forever | Place `unlock()` inside `finally` |
| Calling `unlock()` from a non-owning thread | `IllegalMonitorStateException` | Only the thread that acquired the lock may release it |
| Using `if` instead of `while` around `await()` | May proceed while the condition is still false | Always recheck the predicate in `while` |
| Calling `signal()` without holding the lock | Violates the condition contract | Acquire the lock before updating and signaling |
| Thinking `signal()` immediately transfers the lock to the waiter | The waiter still has to compete to reacquire the lock | Base post-await logic on the condition, not on the signal |
| Using `tryLock()` and ignoring failure state | Work may not be performed | Clearly design fallback/retry/reject branches |
| Holding a lock during HTTP/database calls | Increases contention and deadlock risk | Do not hold locks during slow I/O |
| Mixing synchronized and Lock without a protocol | Access paths do not protect each other | All invariant accesses must use the same locking mechanism |
| Acquiring multiple locks out of order | Possible deadlock | Define a consistent lock ordering |
| Choosing fairness without measuring | Throughput may drop without solving the issue | Only enable when required and benchmarked |

## 15. Self-check exercises

### Exercise 1: unlock in finally

Why must `unlock()` be placed inside `finally`?

**Answer:** If the critical section body throws an exception or returns early, `finally` still runs and releases the lock. If omitted, other threads may be blocked indefinitely.

### Exercise 2: Choosing lock acquisition

A request is only allowed to wait for a lock for at most 100 ms. Which API should be used?

**Answer:** `tryLock(100, TimeUnit.MILLISECONDS)`. If it returns `false`, the caller must respond with overload or choose another behavior; if interrupted, handle `InterruptedException`.

### Exercise 3: Condition and while loop

Why does a consumer need `while (queue.isEmpty()) notEmpty.await()` instead of `if`?

**Answer:** Spurious wakeups may occur or another consumer may take the element before the waiter reacquires the lock. The condition must be rechecked after every wakeup.

### Exercise 4: signal or signalAll

A producer adds exactly one element to the buffer and multiple consumers are waiting. Which method should normally be used?

**Answer:** `signal()` is usually suitable because only one consumer can take the newly added element. If a state change can make the condition true for multiple waiters simultaneously, consider `signalAll()`.

### Exercise 5: Two Conditions

Why does a bounded buffer typically use `notEmpty` and `notFull` instead of a single condition?

**Answer:** Producers and consumers wait for opposite conditions. Two conditions help wake up the right group of waiters when the buffer changes, avoiding waking up the wrong group that cannot proceed.

### Exercise 6: Lock or synchronized

A method only needs to protect three short assignments and does not require timeout, interruptible acquisition, or separate conditions. What should you start with?

**Answer:** `synchronized` is usually simpler and less risky. Choose `Lock` when there are specific control requirements that monitors do not directly satisfy.

### Exercise 7: Two-lock deadlock

Two threads acquire X then Y and Y then X. What can happen?

**Answer:** Each thread may hold one lock and wait for the other, creating a deadlock. Define a consistent lock acquisition order and every code path must comply.

### Exercise 8: ReadWriteLock

A structure has very many reads, very few writes, and read durations long enough to cause significant contention. What can be considered?

**Answer:** You can benchmark `ReentrantReadWriteLock`. It allows multiple concurrent readers but has overhead and fairness policies; keep it only if measurements are better than an exclusive lock.

## 16. Reference materials

- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): lock acquire/release contract and memory synchronization.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): reentrancy, fairness, tryLock, and conditions.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, timeout, and interruption.
- [Java SE 25 API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): read lock and write lock.
- [Java SE 25 API — StampedLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): optimistic read and stamp-based locking.
- [Java Language Specification — Synchronization](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): monitor and happens-before relationships.

**Remember:** `synchronized` is suitable for simple critical sections and releases the monitor automatically. `Lock` is useful when timeouts, interruption, lock acquisition attempts, or multiple `Condition` groups are needed. When using `Lock`, always release in `finally`; when using `Condition`, always check the condition in `while` and only await/signal while holding the right lock.
