# Condition Objects and Per-Condition Wait Queues

## 1. What problem does Condition solve?

In multithreaded programs, a thread often can only continue when a state condition becomes true. For example:

- A consumer only takes data when the buffer is not empty.
- A producer only adds data when the buffer has space.
- A worker only processes when the resource is ready.
- A thread only proceeds when the previous task has completed.

`java.util.concurrent.locks.Condition` provides a mechanism for a thread holding a `Lock` to temporarily yield the lock and wait for a condition. When another thread changes the state, it can notify using `signal()` or `signalAll()`.

`Condition` was introduced alongside the `Lock` framework in Java 5 and remains a standard API in modern Java. It is especially useful when one lock needs multiple wait queues for different conditions, such as one queue for consumers waiting for data and one queue for producers waiting for free space.

After this lesson, you can:

- Create a `Condition` from `Lock.newCondition()`.
- Explain how `await()` yields the lock and reacquires it before continuing.
- Write wait loops using `while` to handle spurious wakeups and condition changes.
- Distinguish `signal()` from `signalAll()`.
- Avoid lost signals by checking the predicate and waiting under the same lock.
- Use timed waits and handle interrupts properly.
- Build a bounded buffer with two independent conditions.

## 2. Creating a Condition from a Lock

A `Condition` is bound to a `Lock` object. Typically, an application creates the lock and condition together:

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class ConditionSetup {
    private final Lock lock = new ReentrantLock();
    private final Condition changed = lock.newCondition();
}
```

A `Condition` is not an independent lock. It represents a wait queue bound to the lock that created it. A thread must hold that exact lock when calling `await()`, `signal()`, or `signalAll()`.

If `await()` or `signal()` is called without holding the corresponding lock, implementations like `ReentrantLock` will throw `IllegalMonitorStateException`.

### 2.1. One lock can have multiple conditions

One lock can create multiple `Condition` objects, each representing a group of threads waiting for its own predicate:

```java
private final Lock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
private final Condition notFull = lock.newCondition();
```

- `notEmpty`: consumers wait when there are no elements.
- `notFull`: producers wait when the buffer is full.

When a producer adds an element, it signals `notEmpty`. When a consumer takes an element, it signals `notFull`. The two groups of threads do not need to wake each other up when the other group's predicate has not changed.

This is an important difference from having a single wait set on an intrinsic monitor: `Condition` allows one lock to have multiple wait queues named after business conditions.

## 3. await(): yielding the lock and waiting

`await()` performs a coordinated sequence of actions:

1. The thread holding the lock calls `await()`.
2. The lock is released atomically as the thread enters the condition's waiting state.
3. The thread is woken up by `signal()`, `signalAll()`, an interrupt, or an unexpected wakeup.
4. Before `await()` returns or throws `InterruptedException`, the thread must reacquire the lock.
5. The thread resumes execution while still holding the lock.

This allows another thread to acquire the same lock, modify shared state, and signal. If `await()` merely paused without releasing the lock, producers would be unable to acquire the lock to make the awaited condition true.

Minimal example:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }

    useReadyResource();
} finally {
    lock.unlock();
}
```

`await()` declares `throws InterruptedException`. The thread may be asked to stop while waiting; the caller needs to propagate the exception or handle it according to the application's interrupt protocol.

## 4. Always check the predicate in a while loop

Do not write:

```java
lock.lock();
try {
    if (!itemsAvailable) {
        notEmpty.await();
    }
    consumeItem();
} finally {
    lock.unlock();
}
```

Use:

```java
lock.lock();
try {
    while (!itemsAvailable) {
        notEmpty.await();
    }
    consumeItem();
} finally {
    lock.unlock();
}
```

There are three main reasons:

1. **Spurious wakeup:** `await()` can return even without a corresponding signal. The thread must recheck the actual condition.
2. **Multiple waiters woken together:** after `signalAll()`, multiple threads compete for the lock. A thread acquiring the lock first may consume the resource, making the predicate false again before the next waiter runs.
3. **Condition may change before the thread reacquires the lock:** a signal only makes the waiter eligible to compete for the lock; it does not guarantee the predicate is still true when the waiter resumes.

`Condition` does not store a “permission ticket” so that any future signal automatically causes the next await to skip waiting. The shared predicate is the source of truth; the signal only helps the waiter recheck the predicate.

## 5. signal() and signalAll()

Both signaling methods must be called while holding the associated lock:

- `signal()`: wakes up one thread waiting on the condition, if any.
- `signalAll()`: wakes up all threads waiting on the condition.

The signaled thread does not continue running immediately. It must compete to reacquire the lock; only after acquiring the lock does `await()` complete and the thread continue.

| Criterion | `signal()` | `signalAll()` |
| --- | --- | --- |
| Number of waiters moved out of condition queue | One waiter if present | All currently waiting waiters |
| When suitable | A state change usually allows only one waiter to proceed | A state change may affect all waiters |
| Wakeup cost | Usually lower | Can create significant lock contention |
| Guarantees waiter runs immediately? | No | No |
| Guarantees waiter order? | Do not assume order unless specified by the implementation contract | Do not assume order |

### 5.1. Call signal after updating state

Common pattern:

```java
lock.lock();
try {
    ready = true;
    readyCondition.signal();
} finally {
    lock.unlock();
}
```

The waiting thread checks `ready` and calls `await()` under the same lock. The signaling thread updates `ready` and calls `signal()` while holding that lock. As a result, checking the predicate, yielding the lock, and updating state are coordinated, avoiding a gap where a signal could be lost between the check and starting to wait.

### 5.2. When is signalAll needed?

Use `signalAll()` when a state change can qualify multiple waiters, or when closing a resource and wanting all waiters to wake up to observe the closed state.

For example, when a buffer transitions to the `closed` state, both producers waiting for buffer space and consumers waiting for data need to be woken up. In this case, `signalAll()` can be called on each relevant condition.

Do not mechanically use `signalAll()` after every single-element addition to a buffer. If there is only one new element, waking one consumer is usually enough; other waiters will continue waiting.

## 6. Avoiding lost signals

A signal sent when there is no waiter yet is not saved for a later `await()`. Therefore, code that checks the predicate outside the lock and only then waits can lose signals:

```java
// Sai: kiểm tra trạng thái ngoài lock
if (!ready) {
    lock.lock();
    try {
        readyCondition.await();
    } finally {
        lock.unlock();
    }
}
```

An execution schedule can occur as follows:

1. The consumer checks `ready == false`.
2. The producer sets `ready = true` and calls `signal()` when there are no waiters yet.
3. The consumer acquires the lock and calls `await()`.
4. There are no other signals; the consumer may wait forever even though `ready` is already true.

The correct pattern is checking the predicate and calling await within the same lock-holding region:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyResource();
} finally {
    lock.unlock();
}
```

The producer must also update the predicate and signal under the same lock:

```java
lock.lock();
try {
    ready = true;
    readyCondition.signalAll();
} finally {
    lock.unlock();
}
```

`await()` releases the lock atomically when starting to wait, so the producer cannot squeeze between the predicate check inside the locked region and yielding the lock to cause a lost signal.

## 7. Complete example: bounded buffer with two Conditions

A bounded buffer is a classic example:

- Producers wait when the buffer is full.
- Consumers wait when the buffer is empty.
- When a producer adds an element, it signals the `notEmpty` condition.
- When a consumer takes an element, it signals the `notFull` condition.

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final Object[] elements;
    private int putIndex;
    private int takeIndex;
    private int count;

    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        elements = new Object[capacity];
    }

    public void put(E element) throws InterruptedException {
        if (element == null) {
            throw new NullPointerException("element");
        }

        lock.lockInterruptibly();
        try {
            while (count == elements.length) {
                notFull.await();
            }

            elements[putIndex] = element;
            putIndex = (putIndex + 1) % elements.length;
            count++;

            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (count == 0) {
                notEmpty.await();
            }

            E element = (E) elements[takeIndex];
            elements[takeIndex] = null;
            takeIndex = (takeIndex + 1) % elements.length;
            count--;

            notFull.signal();
            return element;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
```

### 7.1. Analyzing put()

`put()` acquires the lock interruptibly, then checks `count == elements.length` in a `while` loop. If the buffer is full, the producer calls `notFull.await()`:

1. The producer yields the lock and waits.
2. A consumer takes an element, decrementing `count`.
3. The consumer calls `notFull.signal()`.
4. The producer is woken up and reacquires the lock.
5. The producer rechecks `count`; only adds the element when the buffer actually has space.

### 7.2. Analyzing take()

`take()` also uses a `while` loop, but waits on `notEmpty` when `count == 0`. After taking an element, the consumer decrements `count` and calls `notFull.signal()` so a waiting producer can proceed.

Two separate conditions allow adding to wake a consumer, and taking to wake a producer. If a single condition were used and only `signal()` were called, the implementation might wake the wrong type of waiter: a producer could be woken even though the buffer is still full, while an eligible consumer stays asleep. Progress could then stall.

### 7.3. Why do count and indices not need volatile?

The fields `count`, `putIndex`, `takeIndex`, and the `elements` array are only read/written while holding the same `lock`. `ReentrantLock` provides synchronization relationships between unlock and the next successful lock, so these fields do not need to be declared `volatile`.

Do not access those fields directly outside the locked region. If methods to observe or update state are added, they must continue following the same protection rule.

## 8. Timed waiting

Threads should not always wait indefinitely. `Condition` provides timed wait APIs:

- `awaitNanos(long nanosTimeout)`: waits for a nanosecond duration and returns an estimate of the remaining time.
- `await(long time, TimeUnit unit)`: waits for a duration and returns `true` if signaled before timeout, `false` if the deadline expired.
- `awaitUntil(Date deadline)`: waits until an absolute point in time represented by `Date`.

For duration-based timeouts, `awaitNanos()` is often convenient because the remaining time can be passed across multiple predicate-check iterations:

```java
public boolean awaitReady(long timeout, TimeUnit unit)
        throws InterruptedException {
    long nanos = unit.toNanos(timeout);

    lock.lockInterruptibly();
    try {
        while (!ready) {
            if (nanos <= 0L) {
                return false;
            }
            nanos = readyCondition.awaitNanos(nanos);
        }
        return true;
    } finally {
        lock.unlock();
    }
}
```

Do not reset the full timeout after every wakeup. Doing so allows multiple spurious wakeups or signals that do not make the predicate true to extend total wait time beyond the caller's requested deadline.

`awaitNanos()` can return a negative number if the deadline has already passed. After waking up, you must still check the predicate in `while`; being signaled does not mean the condition is already true.

### 8.1. Using awaitUninterruptibly()

`awaitUninterruptibly()` waits until signaled without throwing `InterruptedException`. If the thread is interrupted while waiting, the interrupt status is preserved and can be observed after the method returns.

Only use this method when the business contract requires the thread to keep waiting despite interrupts. It is unsuitable for workers that must respond quickly to executor or application stop requests.

## 9. Handling InterruptedException

`await()`, `awaitNanos()`, and timed `await(...)` can throw `InterruptedException`. When the exception is thrown, the thread has already reacquired the lock before exiting the wait method; the `finally` block must still unlock as normal.

In methods that can propagate checked exceptions:

```java
public void waitUntilReady() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            readyCondition.await();
        }
        useReadyResource();
    } finally {
        lock.unlock();
    }
}
```

In callbacks that cannot declare checked exceptions, you can restore the interrupt flag and exit:

```java
try {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            readyCondition.await();
        }
        useReadyResource();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not catch `InterruptedException` and continue the wait loop without recording the signal. That makes the thread hard to stop and can prolong executor shutdown.

## 10. Condition compared to wait/notify

`Condition` and `Object.wait()/notify()` both solve waiting for a condition, but have different locking models:

| Criterion | `Object.wait()/notify()` | `Condition.await()/signal()` |
| --- | --- | --- |
| Locking mechanism | Object's intrinsic monitor | An explicit `Lock` |
| Call requirement | Must own the corresponding monitor | Must hold the lock bound to the condition |
| Waiting | `wait()` releases monitor and reacquires before returning | `await()` releases lock and reacquires before returning |
| Signaling | `notify()` or `notifyAll()` | `signal()` or `signalAll()` |
| Multiple wait sets per lock | One wait set per object monitor | Can create multiple Conditions on one Lock |
| Timed wait | `wait(long, int)` | `awaitNanos`, `await(time, unit)`, `awaitUntil` |
| Interruptible waiting | Yes | Yes |

`wait/notify` remains a valid Java API. When an application already uses `Lock` and needs multiple predicate-based wait queues, `Condition` expresses the structure more clearly. Do not mix an object's monitor with a condition's lock: calling `synchronized(lock)` does not replace calling `lock.lock()`.

## 11. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Calling `await()` without holding the bound lock | `IllegalMonitorStateException` | Hold the right Lock before await |
| Using `if` instead of `while` | Spurious wakeups or another waiter consuming the resource can make the predicate false | Always recheck the predicate in a while loop |
| Updating the predicate outside the lock | Data race or lost signal | Protect both predicate and signal with the same lock |
| Thinking signal makes the waiter run immediately | Waiter still has to reacquire the lock | Release the lock after updating and signaling |
| Using `signal()` for multiple waiter groups on the same condition | Can wake an ineligible waiter while a suitable waiter sleeps | Use separate conditions per predicate or signalAll when appropriate |
| Calling `signal()` before updating state | Waiter may wake up while predicate is still false | Update state then signal inside the locked region |
| Using `signalAll()` every time | Many waiters contend for the lock even when only one can proceed | Choose signal or signalAll based on the predicate change |
| Resetting timeout after every wakeup | Total wait time can exceed the limit | Use remaining time from awaitNanos |
| Swallowing `InterruptedException` | Worker may not stop on request | Propagate exception or restore interrupt and exit |
| Thinking Condition automatically protects shared objects | Fields outside the lock can still race | Protect all predicate accesses with the same lock |

## 12. Self-check exercises

1. Create a `ReentrantLock` and two conditions `notEmpty`, `notFull`. Explain why they belong to the same lock yet have different wait queues.
2. Write one thread waiting on `readyCondition.await()` and one thread setting `ready = true` then calling `signal()`. Point out the required locked regions in both threads.
3. Why must `while (!ready)` be used instead of `if (!ready)` before `await()`?
4. Create two waiters on the same condition, then call `signal()`. What is guaranteed and what is not guaranteed about which waiter is chosen?
5. When is `signalAll()` more suitable than `signal()`? Give an example when closing a buffer.
6. Use `awaitNanos()` to wait for a predicate for up to two seconds. Why must the remaining time value be used instead of resetting to two seconds after every wakeup?
7. If the producer signals before the consumer calls await, why might the consumer wait forever? Fix it using the same lock.
8. In a bounded buffer, why does put signal `notEmpty`, while take signals `notFull`?
9. A consumer is interrupted during await. Describe how the lock is reacquired and how the caller handles the exception.
10. Compare an intrinsic monitor's single wait set with multiple Conditions on one Lock.

## 13. Principles for applying in modern Java

- Create `Condition` from the same `Lock` that protects the predicate.
- Check the predicate and call `await()` under the same lock.
- Update the predicate and call `signal()`/`signalAll()` under the same lock.
- Always place `await()` in a `while` loop; do not rely on a single wakeup.
- Use separate conditions for waiter groups with different predicates.
- Use `signal()` when a change usually allows only one waiter to proceed; use `signalAll()` when all waiters need to re-evaluate state.
- Choose timed waits when time limits are needed and use remaining time to avoid extending the timeout.
- Handle interrupts as part of the stop protocol.
- Do not treat signals as stored data; the predicate determines whether a thread can continue.
- Protect all accesses to shared state with the same lock or a clearly designed synchronization mechanism.

## Reference materials

- [Java SE 25 API – Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html) — await, signal, timed wait, and spurious wakeup contract.
- [Java SE 25 API – Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html) — explicit synchronization and memory relationships of locks.
- [Java SE 25 API – ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — Lock implementation supporting Condition.
- [Java SE 25 API – TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html) — time unit conversion for timed waits.
- [Java Language Specification, Java SE 25 – §17.2 Wait Sets and Notification](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.2) — wait sets and notification of intrinsic monitors for comparison.
