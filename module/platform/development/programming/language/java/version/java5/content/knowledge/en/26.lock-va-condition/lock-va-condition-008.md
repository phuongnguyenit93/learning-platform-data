# await, signal, and signalAll

## 1. For what conditions is Condition used to coordinate threads?

When multiple threads share state, one thread may need to wait until a condition becomes true: a queue has elements, a buffer has free space, a resource is ready, or a service transitions to a closed state. The waiting mechanism must yield the lock while waiting so another thread can modify the state.

In Java, the `Condition` interface combined with `Lock` provides three core operations:

- `await()`: the thread holding the lock checks the condition; if not true yet, it atomically releases the lock and waits.
- `signal()`: wakes up one thread waiting on that Condition.
- `signalAll()`: wakes up all threads waiting on that Condition.

After being woken up, the waiting thread must reacquire the lock before `await()` returns. Therefore, the thread always rechecks the condition under the same lock protecting the state.

`Condition` was introduced in Java 5 along with the `java.util.concurrent.locks` framework and remains a modern standard API. It is especially useful when one lock needs to manage multiple wait condition groups, for instance producers waiting for buffer space and consumers waiting for data in the buffer.

## 2. Creating a Condition from a Lock

A `Condition` is created from a `Lock` object:

```java
Lock lock = new ReentrantLock();

Condition condition = lock.newCondition();
```

A Condition is bound to the lock that created it. To call `await()`, `signal()`, or `signalAll()`, the thread must be holding the corresponding lock. Otherwise, implementations typically throw `IllegalMonitorStateException`.

Example:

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

In practice, if you want the thread to be able to stop when interrupted even while waiting for the lock, use `lockInterruptibly()`:

```java
lock.lockInterruptibly();
try {
    while (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

If `lockInterruptibly()` throws `InterruptedException`, the lock has not been acquired and the `try` block has not started. If `await()` throws an exception, Condition has already reacquired the lock before throwing; the `finally` block still releases the lock properly.

## 3. await(): releasing the lock while waiting and reacquiring before returning

When a thread calls `condition.await()`, the key contract is:

1. The thread must be holding the lock associated with the Condition.
2. The thread is placed into a waiting state on the Condition.
3. The lock is released atomically with the operation of entering the wait.
4. The thread continues waiting until signaled, interrupted, or encountering a permitted wakeup situation.
5. Before `await()` returns or throws `InterruptedException`, the thread must reacquire the lock.

Diagram:

```text
Thread A                         Thread B
--------                         --------
lock.lock()
kiểm tra predicate = false
condition.await()
  | nhả lock atomically
  |----------------------------> lock.lock()
                                 cập nhật state
                                 condition.signal()
                                 lock.unlock()
  <----------------------------- được đánh thức
reacquire lock
kiểm tra predicate lần nữa
tiếp tục hoặc await lại
lock.unlock()
```

If `await()` did not release the lock, another thread could not enter the critical section to make the awaited condition become true. This is why await must be bound to a Lock and perform lock release/acquisition according to the protocol.

**Signal does not transfer lock ownership immediately.** The thread calling signal keeps holding the lock until it unlocks. The woken thread only proceeds after successfully reacquiring the lock.

## 4. Always check the predicate in a while loop

The correct pattern is:

```java
lock.lock();
try {
    while (!conditionIsTrue()) {
        condition.await();
    }

    performAction();
} finally {
    lock.unlock();
}
```

Do not use `if`:

```java
lock.lock();
try {
    if (!conditionIsTrue()) {
        condition.await();
    }

    performAction(); // Có thể chạy khi điều kiện vẫn false.
} finally {
    lock.unlock();
}
```

There are three reasons `while` must be used:

- **Spurious wakeup:** a thread may wake up even without receiving a signal corresponding to a business condition.
- **Predicate may change before the thread reacquires the lock:** another thread may consume the resource before the newly signaled thread reacquires the lock.
- **signalAll wakes multiple threads:** all compete for the lock, yet only some threads can satisfy the condition; the remaining threads must keep waiting.

Therefore, a signal is only a reminder to “recheck the state”. The predicate protected by the lock is the source of truth.

## 5. signal(): waking up one waiter

`signal()` wakes up one thread waiting on the Condition. If no thread is waiting at the time of call, the signal is not saved for a waiter arriving later.

```java
lock.lock();
try {
    ready = true;
    condition.signal();
} finally {
    lock.unlock();
}
```

Some key points:

- The caller must be holding the lock associated with the Condition.
- If there are multiple waiters, the Condition API should not be interpreted as guaranteeing selection of a specific waiter in a particular business order; ordering behavior may depend on the implementation.
- The woken thread does not run immediately; it must wait for the signaler to release the lock and then reacquire the lock.
- If there are no waiters, signal does not create a “token” for future threads to skip await.

With a producer adding exactly one element to a buffer, `signal()` on the “not empty” Condition is usually appropriate because one consumer can take that element.

## 6. signalAll(): waking up all current waiters

`signalAll()` wakes up all threads waiting on the Condition at the time of call:

```java
lock.lock();
try {
    configurationReady = true;
    condition.signalAll();
} finally {
    lock.unlock();
}
```

The waiters are moved to compete to reacquire the lock. They do not run concurrently inside the region protected by the same lock; each thread acquires the lock according to the implementation's mechanism and rechecks the predicate.

Situations where `signalAll()` is commonly considered:

- A global state changes from “not ready” to “ready” and all waiters can proceed.
- A service closes, requiring both waiting producers and waiting consumers to be woken so they can exit.
- A change can make predicates for multiple waiter groups true simultaneously.
- It is impossible to determine which specific waiter needs to be woken and waking only one thread could stall progress.

The trade-off is that many threads may wake up and discover one after another that the predicate is still false. The phenomenon of many threads contending for a lock after a broadcast is often called a thundering herd.

## 7. Signal must accompany state change under the same lock

A common mistake is calling signal while changing the predicate outside the lock:

```java
// Không nên: state không được bảo vệ cùng giao thức với Condition.
ready = true;

lock.lock();
try {
    condition.signal();
} finally {
    lock.unlock();
}
```

The right way is to change state and signal within the same critical section:

```java
lock.lock();
try {
    ready = true;
    condition.signalAll();
} finally {
    lock.unlock();
}
```

This creates a clear protocol:

- The waiter checks the predicate while holding the lock.
- If the predicate is false, the waiter calls await; releasing the lock and waiting is atomic per the Condition contract.
- The signaler acquires the same lock, updates the predicate, and signals.
- The woken waiter reacquires the same lock and checks the new predicate.

If the predicate is not protected by the same lock, lost notifications or visibility bugs can occur. Do not rely on a standalone signal to publish unsynchronized state.

## 8. Why is a signal before await not remembered?

Condition is not a semaphore. Signals are not stored as permits if there is no waiter yet.

Example:

```java
lock.lock();
try {
    condition.signal(); // Hiện chưa có waiter.
} finally {
    lock.unlock();
}

// Thread khác gọi await sau đó vẫn có thể chờ.
```

This does not cause a bug if the program is properly designed around predicates:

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

If the signaler already set `ready = true` under the same lock before the waiter entered, the waiter will see the predicate is true and will not call await. The signal does not need to be saved because the state already represents the required condition.

**Do not write logic to “wait for a signal” if the true meaning is “wait for a state condition”.** Store the state/predicate and check it under the lock.

## 9. Multiple Conditions on the same Lock

One benefit of `Condition` is that a single lock can create multiple separate condition queues. For example, a bounded buffer has two waiter groups:

- Consumers wait for the buffer to be **not empty**.
- Producers wait for the buffer to be **not full**.

```java
final Lock lock = new ReentrantLock();
final Condition notEmpty = lock.newCondition();
final Condition notFull = lock.newCondition();
```

If only one Condition is used and `signal()` is called, the wrong waiter group could be woken up: a producer might be woken while the buffer is still full, while a consumer needing data stays asleep. With two separate Conditions, producers only signal the consumer group after adding an element; consumers only signal the producer group after taking an element.

Diagram:

```text
                    cùng một Lock
                         |
             +-----------+-----------+
             |                       |
          notEmpty                 notFull
             |                       |
       Consumer chờ             Producer chờ
       buffer có dữ liệu        buffer có chỗ
```

The Conditions have separate wait sets yet still share the same lock to protect state. This is a readable organization and avoids waking unrelated groups.

## 10. Complete example: bounded buffer using notEmpty and notFull

The example below uses `LinkedList` as a buffer, one `ReentrantLock`, and two Conditions. Each operation checks the predicate in while, updates state, and signals the appropriate waiter group while still holding the lock.

```java
import java.util.LinkedList;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final LinkedList<E> items = new LinkedList<E>();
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

Explanation:

- A producer calls `put`; if the buffer is full, it waits on `notFull`.
- A consumer calls `take`; if the buffer is empty, it waits on `notEmpty`.
- When a producer adds an element, it calls `notEmpty.signal()` to wake up one consumer.
- When a consumer takes an element, it calls `notFull.signal()` to wake up one producer.
- All accesses to `items` are inside the same lock.
- If a thread is interrupted during await, the exception is propagated out and finally releases the lock.

This is an example illustrating Condition. In real applications, if you just need a bounded producer-consumer queue, `ArrayBlockingQueue` or an appropriate `BlockingQueue` implementation is usually simpler and less error-prone. Writing a custom buffer is only justified when custom semantics are needed.

## 11. When to use signal vs. signalAll in a buffer?

With a single-element-at-a-time buffer:

- After `put`, there is one more element, usually needing to wake only one consumer: `notEmpty.signal()`.
- After `take`, there is one more free slot, usually needing to wake only one producer: `notFull.signal()`.

If an operation adds multiple elements at once, multiple consumers may need to be woken up. Options include calling signal multiple times corresponding to the number of added elements, or `signalAll()` so all check the predicate themselves. The appropriate choice depends on waiter count, batch size, and unnecessary wakeup cost.

When the buffer closes, all producers waiting for space and consumers waiting for data need to know the new state to exit. In that case, `signalAll()` on both Conditions is usually better suited than a single signal.

Do not use `signalAll()` as the default for every put/take in high-load systems; it can wake many threads that cannot make progress.

## 12. awaitUninterruptibly(): waiting without throwing InterruptedException

`awaitUninterruptibly()` waits until signaled, without terminating the call with `InterruptedException`. If the thread is interrupted while waiting, it keeps waiting; upon return, the interrupt status is preserved.

```java
lock.lock();
try {
    while (!ready) {
        condition.awaitUninterruptibly();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Only use it when the operation's contract truly requires not exiting due to interrupts. If the system needs fast shutdown or task cancellation, this method can make threads hard to stop.

In most worker/service code, interruptible `await()` is usually easier to coordinate with lifecycle. If using awaitUninterruptibly, you still need a predicate mechanism indicating shutdown and signalAll so threads exit.

## 13. awaitNanos(): waiting with a remaining time budget

`awaitNanos(long nanosTimeout)` waits at most the specified number of nanoseconds and returns an estimate of the remaining time. A positive value indicates there may still be budget left; a value less than or equal to 0 indicates the wait time has expired.

The proper usage pattern still checks the predicate in a while loop:

```java
public boolean awaitReady(long timeout, TimeUnit unit)
        throws InterruptedException {
    long remaining = unit.toNanos(timeout);

    lock.lockInterruptibly();
    try {
        while (!ready) {
            if (remaining <= 0L) {
                return false;
            }
            remaining = condition.awaitNanos(remaining);
        }
        return true;
    } finally {
        lock.unlock();
    }
}
```

`ready`, `condition`, and `lock` must be declared in the same class; the snippet above illustrates one method of a state-managing class.

`awaitNanos` is suitable when needing to keep one wait-time budget across multiple wakeups. If using a loop and calling a full timeout again after every wakeup, total wait time can exceed the initial deadline.

## 14. await(time, unit): boolean result does not replace the predicate

Condition also has a timed wait method:

```java
boolean signalled = condition.await(2, TimeUnit.SECONDS);
```

The return value indicates whether the call was signaled before the wait time expired per the API contract. However, even when it returns true, the business predicate must still be rechecked under the lock. Another thread may have changed the state before this thread reacquired the lock.

Pattern:

```java
lock.lockInterruptibly();
try {
    long remaining = TimeUnit.SECONDS.toNanos(2);

    while (!ready) {
        if (remaining <= 0L) {
            return false;
        }
        remaining = condition.awaitNanos(remaining);
    }

    return true;
} finally {
    lock.unlock();
}
```

In the example, the final outcome relies on `ready`, not solely on whether a single await was signaled. `awaitNanos` also helps preserve the budget when the loop wakes up multiple times.

## 15. await() and InterruptedException

`await()` is interruptible. If the thread is interrupted while waiting, it can throw `InterruptedException`. Per the Condition contract, the lock is reacquired before the exception is thrown; the thread's interrupt status is cleared when the exception is thrown.

If the current method can propagate the exception to the caller, declaring `throws InterruptedException` is usually best:

```java
public void waitUntilReady() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            condition.await();
        }
    } finally {
        lock.unlock();
    }
}
```

If catching the exception at a boundary that cannot propagate it, restore the interrupt status after performing cleanup:

```java
try {
    worker.waitUntilReady();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not swallow the exception and continue looping as if nothing happened. An interrupt is usually a cancellation or shutdown signal.

## 16. Visibility and happens-before when using Lock/Condition

`Condition` does not replace Lock; it works with the lock protecting the predicate. When the signaler updates state and unlocks, the woken thread must reacquire the same lock before await returns.

Unlock operations on a Lock and subsequent successful locks on the same lock establish memory visibility relationships per the locks framework contract. Therefore, the waiter can see the state updated by the signaler inside the critical section.

Example:

```java
lock.lock();
try {
    result = computedResult;
    ready = true;
    condition.signal();
} finally {
    lock.unlock();
}
```

After await returns, the waiting thread has reacquired the lock, then reads `ready` and `result` under the same lock. There is no need to mark the two fields as volatile merely to pass data through this lock protocol.

If another thread reads `result` without acquiring the lock, the visibility protocol is broken. Every thread accessing shared state must adhere to the same synchronization mechanism.

## 17. Condition differs from Object.wait/notify/notifyAll

Both monitors and Conditions support predicate-based waiting, but attach differently:

| Characteristic | Object.wait/notify | Lock/Condition |
|---|---|---|
| Synchronization mechanism | Object's intrinsic monitor | Explicit Lock object |
| Wait set | One wait set per monitor | Can create multiple Conditions on one Lock |
| Release while waiting | wait releases monitor | await releases associated lock |
| Reacquire before returning | Yes | Yes |
| Interruptible wait | wait throws InterruptedException | await throws InterruptedException |
| Timed wait | wait with timeout | awaitNanos/await(time, unit) |
| Lock acquisition | synchronized | lock/tryLock/lockInterruptibly |

Condition is useful when needing multiple separate waiter groups or `Lock` features such as tryLock, fairness policies, or interruptibility while waiting for the lock.

Do not mix `synchronized` on an object with `Condition.await()` of a ReentrantLock expecting them to coordinate. They are two different locking mechanisms; the thread must hold the exact lock to which the Condition is bound.

## 18. signalAll and thundering herd

`signalAll()` wakes up all current waiters on the Condition. When many threads compete for one lock, they reacquire the lock one by one; each thread rechecks the predicate. Only threads whose condition matches can proceed; the remaining threads may return to await.

For example, a buffer gets one new element while 50 consumers are waiting. If signalAll is called, all 50 consumers wake up; one consumer takes the element, and the others reacquire the lock, see the buffer is empty, and go back to waiting.

Costs can include:

- Many context switches.
- Lock contention.
- Cache-line contention.
- Threads waking up and going right back to sleep without doing useful work.

Use signal when a change can allow only one waiter to proceed. Use signalAll when multiple waiters need to know global state or when shutdown must wake all waiting groups. If a batch allows multiple waiters to work, emit multiple signals or broadcast depending on workload and measurements.

## 19. Multiple predicates and Condition selection rules

One lock can manage multiple predicates. For example, a pipeline system has states:

- `notEmpty`: queue has elements.
- `notFull`: queue has space.
- `started`: worker is allowed to process.
- `terminated`: service has closed.

Creating a separate Condition for each corresponding waiter group helps signal the right group and reduces unnecessary wakeups. However, all predicates must still be read/written under the same lock if they are protected by that lock.

Do not create a Condition per element or per request if the count grows unboundedly; Conditions have waiter management and lifecycle costs. Only split when there are waiter groups with clearly distinct predicates.

## 20. Closing a service: waking both producers and consumers

A buffer may need a closed state so waiting threads can exit. When closing, update the `closed` predicate and call signalAll on both Conditions:

```java
public void close() {
    lock.lock();
    try {
        closed = true;
        notEmpty.signalAll();
        notFull.signalAll();
    } finally {
        lock.unlock();
    }
}
```

Wait loops must include the closed state in the predicate:

```java
while (items.isEmpty() && !closed) {
    notEmpty.await();
}

if (items.isEmpty() && closed) {
    return null; // Quy ước báo hết dữ liệu sau khi đã drain.
}
```

For producers:

```java
while (items.size() == capacity && !closed) {
    notFull.await();
}

if (closed) {
    throw new IllegalStateException("buffer is closed");
}
```

The example assumes the buffer does not contain null, so `null` can be used as an end-of-data signal for consumers. In a real API, a dedicated result type or sentinel object can be chosen to represent the closed state clearly.

Calling signalAll without updating `closed` causes woken waiters to see the old predicate is still false and go back to await.

## 21. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling await outside the lock | IllegalMonitorStateException | Hold the right Lock before await |
| Calling signal outside the lock | IllegalMonitorStateException | Update predicate and signal under the same lock |
| Using if instead of while | Spurious wakeup or another waiter consuming resource causes incorrect processing | Check predicate in while |
| Signaling without updating state | Waiter wakes up while predicate is still false | Change state before signaling |
| Thinking signal is saved if no waiter yet | Later-arriving thread still waits | Store predicate in state |
| Thinking signal immediately hands lock to waiter | Signaler still holds lock until unlock | Let waiter reacquire after signaler releases lock |
| Using one Condition for multiple predicate groups | signal may wake the wrong group | Create separate Conditions per predicate |
| signalAll every time | Thundering herd and lock contention | Only broadcast when multiple waiters need to wake up |
| Swallowing InterruptedException | Loss of cancel/shutdown signal | Propagate exception or restore interrupt |
| Checking only isSignalled | Predicate may no longer be true upon reacquiring lock | Check state under the lock |
| Using Condition with another monitor | The two mechanisms do not coordinate | Do not mix synchronized/wait with Lock/Condition |
| Forgetting signalAll on close | Threads may get stuck in await | Update closed and wake all waiting groups |

## 22. Practice exercises

**Context:** Build a bounded buffer for producers to send events and consumers to process them. The system must stop safely when the service closes.

### Exercise A — await and signal

1. Create a buffer class with one Lock and one Condition `notEmpty`.
2. Consumer calls take; when the queue is empty, await.
3. Producer adds an element, updates state, and signals.
4. Verify the consumer gets the element after reacquiring the lock.
5. Explain why await must be inside while.

### Exercise B — Two Conditions

1. Add Condition `notFull`.
2. Producer waits when the buffer is full.
3. Consumer takes an element then signals notFull.
4. Run multiple producers and consumers.
5. Explain why separating notEmpty/notFull reduces waking the wrong group.

### Exercise C — signal and signalAll

1. Create multiple consumers waiting on an empty buffer.
2. Add one element then call signal.
3. Repeat with signalAll.
4. Measure the number of woken threads, times returning to await, and context switches.
5. Choose the appropriate policy for single-element batches and multi-element batches.

### Exercise D — Interrupt and timeout

1. Have a thread wait in await.
2. Interrupt that thread and verify InterruptedException.
3. Restore the interrupt at the appropriate handling layer.
4. Replace with awaitNanos using a finite deadline.
5. Verify the predicate is still re-evaluated after timeout or wakeup.

### Exercise E — Shutdown

1. Add a closed state.
2. When closing, update state under the lock and signalAll both notEmpty/notFull.
3. Ensure consumers drain remaining data and then exit.
4. Ensure waiting producers wake up and receive a buffer-closed error.
5. Verify no threads remain stuck after shutdown.

**Completion criteria:** correctly explain await releasing and reacquiring the lock, distinguish signal/signalAll, use predicate loops, handle interrupts and timeouts, and build a shutdown protocol waking all waiters.

## 23. Core takeaways

- `Condition` is created from `Lock.newCondition()`; a thread must hold the right lock when calling await, signal, or signalAll.
- `await()` atomically releases the lock and waits; before returning or throwing InterruptedException, the thread reacquires the lock.
- Always check the predicate in `while`, because spurious wakeups happen and state can change before the waiter reacquires the lock.
- `signal()` wakes one current waiter; if there is no waiter, the signal is not stored.
- `signalAll()` wakes all current waiters on the Condition; they still must reacquire the lock and check the predicate.
- Signal does not transfer the lock immediately to the waiter; the signaler holds the lock until unlock.
- Update the predicate and signal under the same lock to avoid lost notifications and ensure visibility.
- A Lock can have multiple separate Conditions, such as `notEmpty` and `notFull`, helping wake the right waiter group.
- `awaitUninterruptibly()` does not throw InterruptedException and preserves interrupt status upon return; only use when policy truly requires it.
- `awaitNanos()` and `await(time, unit)` support timed waits; the predicate must still be checked.
- Use `signalAll()` for global changes/shutdown; overusing it can cause a thundering herd.
- Condition is not a semaphore and does not store signals before a waiter appears.
- Do not mix monitor `wait/notify` with Lock/Condition as if they shared the same lock.
- For ordinary producer-consumer scenarios, prefer BlockingQueue; build custom Conditions when a custom state protocol is needed.

### Standard reference materials

- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [Java SE API — Object.wait/notify](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [Java Language Specification — §17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
