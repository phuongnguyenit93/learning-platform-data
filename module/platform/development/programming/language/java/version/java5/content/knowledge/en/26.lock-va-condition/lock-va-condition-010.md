# Spurious Wakeups and Checking Conditions in a Loop

## 1. Why must await be paired with a condition-checking loop?

When multiple threads coordinate via `Lock` and `Condition`, one thread often must wait until a shared condition becomes true. For example:

- A consumer waits for a buffer to have an element before taking.
- A producer waits for a buffer to have space before adding.
- A worker waits for a job state to transition to READY.
- A managing thread waits for the number of running tasks to drop to 0.

`Condition.await()` pauses the thread and yields the lock so another thread can modify state. When woken up, the thread must reacquire the lock before continuing. However, `await()` finishing **does not prove the business condition is true**.

A spurious wakeup (*spurious wakeup*) may occur, another thread may have changed the condition before the waiter reacquired the lock, or a signal may have been emitted to a group of waiters where only some threads can continue. Therefore, the correct pattern is checking the predicate inside `while`:

```java
lock.lock();
try {
    while (!conditionIsTrue()) {
        condition.await();
    }

    // Chỉ thực hiện công việc sau khi predicate đã được kiểm tra lại.
    doWork();
} finally {
    lock.unlock();
}
```

This lesson belongs to the **Lock and Condition** chapter of the `JAVA_VERSION_JAVA5` module. The `Lock`, `ReentrantLock`, and `Condition` APIs were introduced in Java 5 and remain the standard foundation in modern Java. The focus is on understanding spurious wakeups, shared conditions, `signal`/`signalAll`, interruption, and timeouts.

**Rule to remember:** `await()` only indicates that the thread stopped waiting for some reason and has reacquired the lock. Only the predicate checked under the lock determines whether the thread may proceed.

## 2. How is Condition bound to a Lock?

`Condition` provides wait and wake operations similar to `wait`/`notify`, but bound to a specific `Lock` object. One lock can create multiple conditions to represent multiple independent wait conditions.

For example, a bounded buffer typically needs two conditions:

- `notEmpty`: consumers wait when the buffer is empty.
- `notFull`: producers wait when the buffer is full.

```java
private final Lock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
private final Condition notFull = lock.newCondition();
```

All state used as predicates, such as `count`, `putIndex`, and `takeIndex`, must be read and modified inside the same critical section protected by the corresponding lock.

### 2.1. The wait condition must be a recheckable predicate

A predicate is a boolean expression describing the business state a thread needs before continuing.

| Role | Predicate that must be true | When predicate is false |
| --- | --- | --- |
| Consumer taking an element | `count > 0` | Wait on `notEmpty` |
| Producer adding an element | `count < capacity` | Wait on `notFull` |
| Worker running a job | `state == READY` | Wait on the state's condition |
| Coordinator finishing | `activeTasks == 0` | Wait on the condition reporting task count change |

The predicate must be checked while holding the lock. If state is read outside the lock, the thread may observe inconsistent values or create a race between checking and waiting.

### 2.2. await must be called while holding the lock

With `ReentrantLock`, calling `Condition.await()` when the thread does not hold the corresponding lock will result in `IllegalMonitorStateException`.

Standard pattern:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }

    useReadyResource();
} finally {
    lock.unlock();
}
```

`await()` releases the lock while putting the thread into a waiting state. When woken up, the thread must reacquire the lock before the method returns normally or throws `InterruptedException`. Consequently, code after `await()` resumes running inside the critical section.

This allows the thread to recheck the predicate without creating a gap between waking up and acquiring the lock.

## 3. What is a spurious wakeup?

A *spurious wakeup* is a case where a thread waiting on a condition is woken up even without a corresponding `signal()`/`signalAll()` signal that the application could rely on to conclude the predicate has changed.

The `Condition.await()` contract permits this phenomenon. Code must tolerate `await()` returning without the desired business event.

Incorrect example:

```java
lock.lock();
try {
    if (count == 0) {
        notEmpty.await();
    }

    // Sai: count vẫn có thể bằng 0.
    Job job = removeItem();
} finally {
    lock.unlock();
}
```

If `await()` returns due to a spurious wakeup, `count` is still 0 and `removeItem()` may access an invalid state.

Correct approach:

```java
lock.lock();
try {
    while (count == 0) {
        notEmpty.await();
    }

    Job job = removeItem();
} finally {
    lock.unlock();
}
```

Every time `await()` returns, the loop rechecks `count`. If the predicate is still false, the thread continues waiting.

### 3.1. Not only spurious wakeups require while

Even ignoring spurious wakeups, using `while` is still necessary because:

1. **One signal, multiple waiters:** `signalAll()` wakes multiple threads, but only some threads can consume the resource making the predicate true.
2. **Contention after signal:** a woken thread does not reacquire the lock immediately; another thread may acquire the lock first and make the predicate false again.
3. **Compound predicates:** the condition may depend on multiple fields; part of the state changes while the thread is waiting.
4. **A signal is not resource ownership:** `signal()` does not transfer the element or buffer slot directly to the waiter.

For example, two consumers both wait for `count > 0`. A producer adds one element and calls `signalAll()`. Both consumers wake up, but the consumer acquiring the lock first takes the element. The remaining consumer acquires the lock later and must wait again because `count` has returned to 0.

### 3.2. Signal does not mean the predicate is reserved for the waiter

Suppose the producer does:

```java
lock.lock();
try {
    count++;
    notEmpty.signal();
} finally {
    lock.unlock();
}
```

`signal()` wakes up one waiter waiting on `notEmpty`, but the waiter cannot proceed immediately while the producer still holds the lock. After the producer unlocks, the waiter and other threads compete to acquire the lock. Another thread may take the element first.

Therefore, the waiter must always recheck the predicate under the lock. Do not treat a single signal as a license to consume the resource.

## 4. Rules for updating state and signaling

A condition protocol typically has the sequence:

1. Acquire the lock.
2. Update the state that changes the predicate.
3. Call `signal()` or `signalAll()` on the relevant condition.
4. Release the lock in `finally`.

Example of a producer adding an element:

```java
lock.lock();
try {
    while (count == items.length) {
        notFull.await();
    }

    insertItem(item);
    count++;

    notEmpty.signal();
} finally {
    lock.unlock();
}
```

Consumer taking an element:

```java
lock.lock();
try {
    while (count == 0) {
        notEmpty.await();
    }

    E item = removeItem();
    count--;

    notFull.signal();
    return item;
} finally {
    lock.unlock();
}
```

Changing the predicate and signaling in the same critical section coordinates state with waiters. `signal()` requires the calling thread to hold the corresponding lock; with `ReentrantLock`, calling it without holding the lock typically throws `IllegalMonitorStateException`.

### 4.1. How do signal and signalAll differ?

| Method | Behavior | When usually suitable |
| --- | --- | --- |
| `signal()` | Wakes one selected waiter on the condition | A change usually allows only one waiter to proceed, such as adding one element |
| `signalAll()` | Wakes all waiters on the condition | Broad state change, shutdown, or multiple waiters may qualify simultaneously |

Neither hands the lock to the woken thread. A waiter only continues after reacquiring the lock and finding the predicate is still true.

### 4.2. Why does signalAll not eliminate while?

Suppose the buffer has 5 elements and 10 consumers are waiting. `signalAll()` wakes all 10. As they acquire the lock one by one:

- The first five consumers may take all five elements.
- The remaining five consumers see `count == 0`.
- The remaining consumers must go back to waiting.

If the code used `if`, later waiters might try to take an element even when the buffer is empty. `while` is a mandatory safety guard whether `signal()` or `signalAll()` is used.

### 4.3. Choosing the right condition

If a lock has multiple conditions, signal the condition bound to the predicate that just changed. For example:

- Adding an element: signal `notEmpty`.
- Taking an element: signal `notFull`.
- Transitioning a job state to READY: signal the condition of waiters waiting for READY.
- Closing a service: usually requires `signalAll()` on conditions where waiters must wake up to recognize the closed state.

Signaling the wrong condition can leave necessary waiters asleep while waking unrelated threads.

## 5. Full example: bounded buffer with two Conditions

The following example implements a bounded buffer using `ReentrantLock` and two `Condition` objects. All accesses to `count`, `putIndex`, `takeIndex`, and the array are protected by the same lock.

Create file `BoundedBufferCondition.java`:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class BoundedBufferCondition<E> {

    private final Object[] items;
    private int putIndex;
    private int takeIndex;
    private int count;

    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBufferCondition(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        items = new Object[capacity];
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (count == items.length) {
                notFull.await();
            }

            items[putIndex] = item;
            putIndex = (putIndex + 1) % items.length;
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

            E item = (E) items[takeIndex];
            items[takeIndex] = null;
            takeIndex = (takeIndex + 1) % items.length;
            count--;

            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public boolean offer(E item, long timeout, TimeUnit unit)
            throws InterruptedException {

        if (item == null) {
            throw new NullPointerException("item");
        }

        long nanos = unit.toNanos(timeout);
        lock.lockInterruptibly();
        try {
            while (count == items.length) {
                if (nanos <= 0L) {
                    return false;
                }
                nanos = notFull.awaitNanos(nanos);
            }

            items[putIndex] = item;
            putIndex = (putIndex + 1) % items.length;
            count++;

            notEmpty.signal();
            return true;
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public E poll(long timeout, TimeUnit unit)
            throws InterruptedException {

        long nanos = unit.toNanos(timeout);
        lock.lockInterruptibly();
        try {
            while (count == 0) {
                if (nanos <= 0L) {
                    return null;
                }
                nanos = notEmpty.awaitNanos(nanos);
            }

            E item = (E) items[takeIndex];
            items[takeIndex] = null;
            takeIndex = (takeIndex + 1) % items.length;
            count--;

            notFull.signal();
            return item;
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

Points to read carefully:

- `while (count == items.length)` ensures producers only write when slots remain.
- `while (count == 0)` ensures consumers only read when elements exist.
- `await()` releases the lock while waiting and reacquires the lock before continuing.
- After adding an element, the producer calls `notEmpty.signal()`.
- After taking an element, the consumer calls `notFull.signal()`.
- `offer` and `poll` use `awaitNanos` with the remaining time budget instead of resetting the full timeout after every wakeup.
- `finally` always releases the lock even on return or exception.

This is an example illustrating the condition mechanism, not intended to replace every feature of `ArrayBlockingQueue`. In ordinary applications, prefer using `BlockingQueue` unless there is a special requirement to define custom structures and conditions.

## 6. Timed await and non-resetting deadlines

`Condition` provides multiple ways to wait with a deadline:

| Method | Characteristics |
| --- | --- |
| `await()` | Waits until signaled, interrupted, or spuriously woken |
| `awaitNanos(nanosTimeout)` | Waits at most the duration in nanoseconds; returns estimated remaining time |
| `await(time, unit)` | Waits at most the specified time; returns boolean indicating whether signaled before timeout |
| `awaitUntil(Date deadline)` | Waits until an absolute point in time represented by `Date` |

Regardless of which overload is used, the predicate must still be checked in a loop. The return value from a timed wait does not replace the business condition.

### 6.1. awaitNanos with remaining time

Standard pattern:

```java
long nanos = unit.toNanos(timeout);

while (!conditionIsTrue()) {
    if (nanos <= 0L) {
        return false;
    }

    nanos = condition.awaitNanos(nanos);
}

return true;
```

`awaitNanos` returns an estimate of the remaining time. After a spurious wakeup or receiving a signal while the predicate is still false, the loop uses the remaining value to continue waiting.

Do not write:

```java
while (!conditionIsTrue()) {
    condition.await(timeout, unit);
}
```

This resets the full timeout after every wakeup. If the thread keeps waking up while the predicate remains false, total wait time can far exceed the original deadline.

### 6.2. Using a deadline with System.nanoTime

If a workflow has multiple wait steps, compute the deadline once using a monotonic clock:

```java
long budget = unit.toNanos(timeout);
long deadline = System.nanoTime() + budget;

while (!conditionIsTrue()) {
    long remaining = deadline - System.nanoTime();

    if (remaining <= 0L) {
        return false;
    }

    condition.awaitNanos(remaining);
}

return true;
```

Use `System.nanoTime()` to measure elapsed time intervals, not `System.currentTimeMillis()` for relative deadlines because the wall-clock can be adjusted.

If using `awaitNanos`, you can update the `remaining` variable directly from its return value. If multiple different operations consume a single time budget, a shared deadline ensures each step uses only the remaining time.

### 6.3. await(time, unit) returning true does not mean the predicate is definitely true

Example:

```java
boolean completedBeforeTimeout = condition.await(2, TimeUnit.SECONDS);

if (completedBeforeTimeout) {
    // Vẫn phải kiểm tra predicate; lần chờ có thể kết thúc do wakeup giả.
}
```

A `false` value indicates the wait time has expired. A `true` value only indicates that the wait time was not determined to have expired before the method returned; it does not prove the predicate is true or guarantee a business signal occurred, because spurious wakeups can still happen. The return value does not replace checking shared state under the lock.

### 6.4. awaitUntil and the wall clock

`awaitUntil(Date deadline)` accepts an absolute point in time. Because `Date` represents wall-clock time, waiting can be affected by system clock adjustments. For relative timeouts like “wait at most 500 ms”, `awaitNanos` and `System.nanoTime()` are usually easier to control.

Use `awaitUntil` when the requirement truly ties to a calendar point in time and the application has defined how to handle system clock changes.

## 7. Interruption during await

`await()` is an interruptible wait operation. If a waiting thread receives an interrupt, the method can throw `InterruptedException`.

When the exception is thrown, the interrupt status is typically cleared. With a `Condition` bound to a `Lock`, the thread must reacquire the lock before `await()` throws `InterruptedException`, so the `finally` block can still unlock properly.

Pattern propagating the exception up:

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

If the method cannot declare `throws InterruptedException`, restore the interrupt flag and exit or convert it into an appropriate exception:

```java
lock.lock();
try {
    while (!ready) {
        try {
            condition.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return;
        }
    }

    useResource();
} finally {
    lock.unlock();
}
```

Do not catch `InterruptedException` and ignore it. If you restore the flag yet keep calling `await()` in a loop without an exit condition, the next wait can throw the exception immediately and create a busy loop.

### 7.1. lock() and lockInterruptibly() differ

- `lock()` waits to acquire the lock under a non-interruptible contract; an interrupt does not cause this call to throw `InterruptedException`.
- `lockInterruptibly()` allows the thread to be interrupted while waiting to acquire the lock and throws `InterruptedException`.
- `Condition.await()` waits on a predicate after the thread already holds the lock; this wait operation can be interrupted.

If the API must respond to cancellation even while waiting for the lock, consider `lockInterruptibly()`.

## 8. Common mistakes when using if instead of while

| Incorrect pattern | Problem | Fix |
| --- | --- | --- |
| `if (count == 0) notEmpty.await()` | Spurious wakeup can cause consumer to read from empty queue | Use `while (count == 0)` |
| Thinking `signal()` transfers element to waiter | Another thread may take the element first | Recheck predicate after acquiring lock |
| Using `signalAll()` and omitting the loop | Multiple waiters contend for the same resource | Each waiter checks its own predicate |
| Reading predicate outside the lock | Race between checking and waiting | Read and update predicate under the same lock |
| Calling `await()` without holding the lock | May throw `IllegalMonitorStateException` | Lock before await |
| Updating state outside the lock then signaling | Waiter may see inconsistent state protocol | Update predicate and signal inside critical section |
| Resetting timeout after every wakeup | Total wait time can exceed deadline | Use remaining time/deadline |
| Catching interruption and continuing to wait | Worker may not stop or may spin busily | Propagate exception or restore flag then exit |
| Calling signal on an unrelated condition | Necessary waiters may stay asleep | Signal condition bound to the changed predicate |
| Thinking signalAll guarantees every waiter runs | Waiters still must compete for lock and check predicate | View signalAll as waking up, not granting permission |

## 9. signal or signalAll in practical design?

Choose `signal()` when a state change usually allows only one waiter to proceed. For example, adding one element to a buffer usually needs to wake only one consumer.

Choose `signalAll()` when:

- A global state changes and all waiters need to recheck.
- The service transitions to a closed state.
- A condition can allow multiple waiters to proceed.
- It is impossible to determine which specific waiter is suitable to wake up.

`signalAll()` can cause multiple wakeups and lock contention (*thundering herd*). Each thread still has to check the predicate in `while`; ineligible threads go back to waiting.

Do not use `signal()` solely for performance optimization if the protocol might leave an eligible waiter unwoken. Predicate correctness and progress conditions matter more than reducing the number of woken threads.

## 10. Condition and the lifecycle of the closed state

In a real buffer, a `closed` state may be needed. When closed, producers cannot add more elements and consumers need to know when no more data remains.

The consumer predicate can be:

`count > 0 || closed`

The consumer waits when both are false:

```java
while (count == 0 && !closed) {
    notEmpty.await();
}

if (count == 0 && closed) {
    return null; // Không còn dữ liệu và buffer đã đóng.
}

return removeItem();
```

When closing the buffer:

```java
lock.lock();
try {
    closed = true;
    notEmpty.signalAll();
    notFull.signalAll();
} finally {
    lock.unlock();
}
```

`signalAll()` wakes both producers waiting for space and consumers waiting for elements so they recheck the `closed` state. After waking up, producers must check `closed` and reject adding data.

Example of the producer-side predicate:

```java
while (count == items.length && !closed) {
    notFull.await();
}

if (closed) {
    throw new IllegalStateException("buffer is closed");
}

insertItem(item);
count++;
notEmpty.signal();
```

This is an example of a compound predicate spanning multiple fields. All involved fields (`count`, `closed`) must be protected by the same lock so every waiter reads a consistent state.

## 11. Self-check exercises

Given the code snippet:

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

Answer:

1. Why is using `if` here unsafe?
2. What situation can a spurious wakeup lead to?
3. Even with `signal()`, why can the predicate still be false when the waiter resumes?
4. At what point does `await()` release the lock and when does it reacquire the lock?
5. Why must `await()` be called while holding the lock?
6. Does `signal()` transfer lock ownership to the waiter?
7. When should `signalAll()` be used?
8. Why does `signalAll()` still require `while`?
9. What information does `awaitNanos()` return?
10. Why should the full timeout not be reset after every wakeup?
11. Why is using `System.nanoTime()` better than `currentTimeMillis()` for relative timeouts?
12. When `await()` throws `InterruptedException`, what should code do with the interrupt signal?
13. What is the difference between `lock()` and `lockInterruptibly()`?
14. If the buffer closes, what states should the consumer's predicate combine?

**Suggested answers:**

1. `await()` can return while the predicate is still false; `if` does not recheck.
2. The consumer wakes up while the queue is still empty and calls `remove()`, leading to an error or invalid state.
3. Another thread may take the element before the waiter reacquires the lock; signal does not exclusively allocate the resource.
4. `await()` releases the lock when starting to wait and reacquires the lock before returning or throwing `InterruptedException`.
5. Condition belongs to the lock; the await operation must release and reacquire the lock per contract.
6. No. The waiter must compete to reacquire the lock.
7. When all waiters need to know global state changed or multiple waiters may qualify.
8. Because each waiter must check the predicate itself after acquiring the lock.
9. An estimate of the remaining nanoseconds of the timeout.
10. Because spurious wakeups or signals that do not make the predicate true could extend total wait time indefinitely.
11. `nanoTime()` measures elapsed time and does not depend on wall-clock adjustments.
12. Propagate the exception up or restore the interrupt flag and exit according to policy.
13. `lockInterruptibly()` can be interrupted while waiting for the lock; `lock()` does not provide that interruptible waiting behavior.
14. `count > 0` or `closed`; the consumer only finishes when `count == 0 && closed`.

## 12. Reference materials

- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, spurious wakeup, timeout, and interruption contract.
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): lock, unlock, and memory synchronization contract.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): Lock implementation and Condition creation.
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): time unit conversion.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): happens-before and memory synchronization.

**Remember:** `Condition.await()` can wake up due to signal, interruption, timeout, or spurious wakeup. Regardless of the reason, the thread must reacquire the lock and check the predicate in `while` before proceeding. Update state and signal under the same lock; choose `signal` or `signalAll` based on the number of waiters that can proceed; use remaining time for deadlines and handle interruption according to the thread lifecycle policy.
