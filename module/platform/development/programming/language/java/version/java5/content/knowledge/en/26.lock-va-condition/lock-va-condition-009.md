# Releasing the Lock on await and Reacquiring Before Resuming

## 1. What problem does Condition solve?

When multiple threads coordinate on the same state, one thread sometimes has to wait until a business condition becomes true. For example:

- A consumer waits until the buffer has an element to take.
- A producer waits until the buffer has space to add.
- A worker waits for a job to transition to the ready state.
- A thread waits for a resource to be released before continuing.

If a thread holds the lock while waiting, other threads cannot enter the code region needed to modify the state. That can create a deadlock: a thread waits for a condition, yet it is holding the lock, preventing the thread that could make the condition true from proceeding.

Java provides the **Condition** interface in the java.util.concurrent.locks package since Java 5. A Condition is bound to a Lock and allows a thread to:

1. Hold the Lock to check a condition.
2. Call await to release the Lock and wait.
3. Be woken up by signal, signalAll, interrupt, or timeout.
4. **Reacquire that exact Lock before await returns or throws InterruptedException.**
5. Recheck the condition while holding the Lock before continuing.

The core point of this lesson is the lock release and reacquisition contract. await is not an ordinary sleep operation; it coordinates waiting with Lock ownership.

## 2. Condition is created from a Lock

A Condition is created using the newCondition() method on Lock:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class Gate {
    private final Lock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean isOpen;

    // Các phương thức phối hợp dùng lock và opened.
}
~~~

A single Lock can create multiple different Conditions. Each Condition represents a group of threads waiting for a specific kind of condition.

For example, in a bounded buffer:

- notEmpty: consumers wait for the buffer to have elements.
- notFull: producers wait for the buffer to have space.

Both Conditions can share a single ReentrantLock. This protects the same buffer state while separating waiter groups by the condition they need.

Condition is not an independent lock. It does not replace Lock and does not automatically protect state variables. Every read/write of the condition must follow the same locking protocol.

## 3. Prerequisite: must own the Lock when calling await

A thread must be holding the Lock associated with the Condition when calling await or its variants. If it does not own the Lock, the operation may throw IllegalMonitorStateException.

Correct example:

~~~java
lock.lock();
try {
    while (!isOpen) {
        opened.await();
    }

    useResource();
} finally {
    lock.unlock();
}
~~~

Incorrect example:

~~~java
// Không acquire lock trước khi gọi await:
opened.await();
~~~

The Lock must be held when checking the predicate to avoid a race between checking the condition and starting to wait. Condition ensures releasing the lock and putting the thread into a waiting state are coordinated atomically per its contract, thereby avoiding missed signals in a properly designed protocol.

Do not call await outside a try/finally block managing the Lock. If an exception occurs after the thread has reacquired the lock, finally must still release the Lock.

## 4. await releases the Lock while waiting

When a thread calls await while owning the Lock, the Condition contract specifies:

- The thread is put into a waiting state.
- The associated Lock is released during the process of entering the wait.
- Another thread can acquire the Lock and update state.
- The waiting thread is woken up by signal, signalAll, interrupt, or other wait conditions depending on the overload.
- Before await returns normally, the thread must reacquire the associated Lock.

This can be visualized as:

~~~text
Thread A                         Thread B
--------                         --------
lock.lock()
kiểm tra predicate = false
await()
  |
  +-- nhả Lock -----------------> lock.lock()
                                  cập nhật trạng thái
                                  signal()
                                  unlock()
  |
  +<----------------------------- A được đánh thức
giành lại Lock
await() trả về
kiểm tra lại predicate
tiếp tục công việc
unlock()
~~~

If await did not release the Lock, Thread B could not acquire the Lock to update state. Therefore, releasing the Lock while waiting is an essential part of Condition.

Note that await does not guarantee the thread wakes up immediately after signal. The thread may have to wait for the scheduler and must compete to reacquire the Lock.

## 5. await only continues after reacquiring the Lock

A common misunderstanding: signal does not transfer Lock ownership directly to the waiting thread.

Suppose Thread A is awaiting. Thread B acquires the Lock, changes state, and calls signal. After signal, Thread B continues holding the Lock until it calls unlock itself. Thread A can only finish await after reacquiring the Lock.

~~~java
lock.lock();
try {
    isOpen = true;
    opened.signal();

    // Thread B vẫn đang giữ lock ở đây.
    finishCurrentUpdate();
} finally {
    lock.unlock();
}
~~~

Thread A may be moved from the Condition queue to waiting to acquire the Lock, but cannot read protected state until it reacquires the Lock.

Therefore:

- signal does not make the waiting thread run immediately.
- signal does not automatically unlock the Lock.
- The thread calling signal must release the Lock itself.
- The woken thread must reacquire the Lock before continuing after await.

If the Lock has a fairness policy, the order of reacquiring the Lock is influenced by that policy and other competing threads. Fairness does not equate to deadlines or maximum wait times.

## 6. Why must while be used instead of if?

Condition allows **spurious wakeups**: await can return even without a corresponding signal in the way the application expects. Furthermore, after a thread is signaled, state may be modified by another thread before the waiter reacquires the Lock.

Therefore, always recheck the predicate in a loop:

~~~java
lock.lock();
try {
    while (!isOpen) {
        opened.await();
    }

    useResource();
} finally {
    lock.unlock();
}
~~~

Do not write:

~~~java
lock.lock();
try {
    if (!isOpen) {
        opened.await();
    }

    // Có thể điều kiện vẫn chưa đúng.
    useResource();
} finally {
    lock.unlock();
}
~~~

With if, the thread may continue after a wakeup even though the condition is still false. With while, the thread only continues when the predicate is actually true under the Lock.

This rule applies both to untimed await and timed wait variants. **A signal only means recheck the condition**, not proof that the condition is already true.

## 7. signal and signalAll

Condition provides two wake-up methods:

| Method | Behavior |
| --- | --- |
| signal() | Wakes one waiter waiting on the Condition, if any |
| signalAll() | Wakes all waiters waiting on the Condition |

Typically, you must be holding the associated Lock when calling signal or signalAll. Updating the predicate and sending the signal should happen within the same locked region:

~~~java
lock.lock();
try {
    isOpen = true;
    opened.signalAll();
} finally {
    lock.unlock();
}
~~~

**signal does not make the predicate true by itself.** The application must update state before emitting the signal. If signal is called while the condition is still false, a woken waiter will recheck in while and continue waiting.

Choose signal when a state change allows only one waiter to make progress. Choose signalAll when a change can make the condition true for multiple waiters simultaneously, or when you want all waiters to recheck their own predicates.

signalAll can cause multiple threads to wake up simultaneously and contend for one Lock. If only one thread can acquire the resource, the remaining threads may go back to waiting. This phenomenon is sometimes called a thundering herd; use signalAll purposefully rather than calling it everywhere.

## 8. Condition gate example

The example below implements a gate that only allows workers to pass through after it is opened:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class StartGate {
    private final Lock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean open;

    public void awaitOpen() throws InterruptedException {
        lock.lock();
        try {
            while (!open) {
                opened.await();
            }
        } finally {
            lock.unlock();
        }
    }

    public void open() {
        lock.lock();
        try {
            open = true;
            opened.signalAll();
        } finally {
            lock.unlock();
        }
    }
}
~~~

Key points:

- open is read and written under the same Lock.
- awaitOpen checks the predicate in while.
- opened.await releases the Lock while waiting.
- open updates state before calling signalAll.
- awaitOpen only exits the loop after reacquiring the Lock and seeing open is true.

If open is called before a worker enters awaitOpen, the worker sees open is true and does not need to wait. The signal does not need to be saved because the predicate state is the source of truth.

This is why designs should be based on state and predicates, not on counting signals.

## 9. await can be interrupted

The await() method declares InterruptedException. When a waiting thread is interrupted, await can terminate by throwing the exception.

Crucial contract: **before throwing InterruptedException, Condition must reacquire the associated Lock**. Therefore, in catch or finally after await, the thread holds the Lock and must release it according to the normal protocol.

~~~java
lock.lock();
try {
    while (!ready) {
        try {
            readyCondition.await();
        } catch (InterruptedException ex) {
            // await đã giành lại lock trước khi ném ngoại lệ.
            recordInterruptedWait();
            throw ex;
        }
    }

    consumeReadyState();
} finally {
    lock.unlock();
}
~~~

When await throws InterruptedException, the thread's interrupt status is cleared per InterruptedException rules. If the current layer does not propagate the exception up and wants to preserve the interrupt request, restore the flag:

~~~java
try {
    condition.await();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Do not swallow an interrupt and continue waiting indefinitely. An interrupt usually indicates a request to cancel, shut down, or stop work.

## 10. awaitUninterruptibly

If the protocol requires the thread to continue waiting until the condition is satisfied regardless of being interrupted, awaitUninterruptibly() can be used:

~~~java
lock.lock();
try {
    while (!ready) {
        condition.awaitUninterruptibly();
    }

    consumeReadyState();
} finally {
    lock.unlock();
}
~~~

This method also releases the Lock while waiting and reacquires the Lock before returning. The difference is that it does not throw InterruptedException; if interrupted while waiting, it keeps waiting and the interrupt status is preserved when waiting ends per the API contract.

Only use it when uncancellable waiting semantics are genuinely required. If the system needs fast shutdown or tasks must respond to cancellation, await() is usually more appropriate.

Do not use awaitUninterruptibly just to avoid writing a catch block. It can delay application shutdown or task cancellation.

## 11. awaitNanos and managing wait deadlines

awaitNanos(long nanosTimeout) waits for a bounded duration in nanoseconds and returns an estimate of the remaining time upon waking up. A positive value generally indicates time remains in the budget; a non-positive value indicates the deadline has expired or passed.

Example:

~~~java
lock.lock();
try {
    long remaining = TimeUnit.SECONDS.toNanos(5);

    while (!ready && remaining > 0L) {
        remaining = readyCondition.awaitNanos(remaining);
    }

    if (ready) {
        consumeReadyState();
    } else {
        handleTimeout();
    }
} finally {
    lock.unlock();
}
~~~

This usage has the advantage of maintaining one overall time budget for the whole loop. If the waiter wakes up spuriously or due to a signal while the predicate is still false, it continues waiting with the remaining time instead of restarting the full five seconds.

Do not reset remaining to five seconds after each wakeup; doing so can extend wait time past the business limit.

To control complex multi-step deadlines, you can compute a deadline with System.nanoTime() and calculate remaining time before each await. nanoTime is suitable for measuring elapsed durations, not calendar wall-clock time.

## 12. await(timeout, unit) and awaitUntil

Condition provides additional bounded wait variants:

| Method | Deadline type | Result |
| --- | --- | --- |
| awaitNanos(nanos) | Duration in nanoseconds | Returns estimated remaining time |
| await(time, unit) | Duration and TimeUnit | Returns boolean indicating whether signaled before timeout per method contract |
| awaitUntil(Date deadline) | Deadline point in time as Date | Returns boolean indicating whether signaled before deadline |

Duration-based await example:

~~~java
lock.lock();
try {
    while (!ready) {
        boolean signalled =
                readyCondition.await(2, TimeUnit.SECONDS);

        if (!signalled && !ready) {
            handleTimeout();
            break;
        }
    }
} finally {
    lock.unlock();
}
~~~

awaitUntil example using Date:

~~~java
Date deadline = new Date(System.currentTimeMillis() + 2000L);

lock.lock();
try {
    while (!ready) {
        boolean signalled = readyCondition.awaitUntil(deadline);

        if (!signalled && !ready) {
            handleTimeout();
            break;
        }
    }
} finally {
    lock.unlock();
}
~~~

awaitUntil relies on calendar Date points in time, so it can be affected when the system clock changes. For duration-based timeouts in new code, awaitNanos or await(time, unit) is usually preferred as it expresses the relative wait budget more clearly.

Regardless of which overload is used, the predicate must still be rechecked. The signal boolean does not replace the business condition.

## 13. Bounded buffer example with two Conditions

A bounded buffer is a classic example for two groups of waiting threads:

- Producers wait when the buffer is full.
- Consumers wait when the buffer is empty.

~~~java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class BoundedBuffer<E> {
    private final Queue<E> queue = new ArrayDeque<E>();
    private final int capacity;

    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    BoundedBuffer(int capacity) {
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
}
~~~

When a producer adds an element, it signals one consumer waiting on notEmpty. When a consumer takes an element, it signals one producer waiting on notFull.

Both predicates are protected by the same Lock. The while loops ensure waiters recheck state after reacquiring the Lock.

This example illustrates Condition. In real applications, if you just need a producer-consumer queue, it is usually better to prefer a built-in BlockingQueue such as ArrayBlockingQueue or LinkedBlockingQueue to reduce hand-written synchronization code.

## 14. Why separate multiple Conditions?

If a single Condition is used for both producers and consumers, signal may wake the wrong type of waiter.

For example, when the buffer is full: a producer is waiting on notFull. A consumer takes an element making space in the buffer, yet a signal on a shared Condition might wake another consumer waiting for the buffer to be non-empty instead of the producer. The woken consumer sees the condition is still false and goes back to waiting; the producer remains asleep despite free space.

Using two Conditions:

- notEmpty is solely for consumers.
- notFull is solely for producers.

When a consumer takes an element, signaling notFull wakes the producer group specifically. When a producer adds an element, signaling notEmpty wakes the consumer group specifically.

Separating Conditions reduces unnecessary wakeups and clarifies predicates. However, it does not replace the while loop and does not automatically guarantee that every signal makes a business operation succeed.

## 15. Differences between Condition.await and Object.wait

Both Condition.await and Object.wait can release a lock while waiting, but they belong to two different synchronization models.

| Criterion | Condition.await | Object.wait |
| --- | --- | --- |
| Associated lock | Application-managed Lock | Object's monitor |
| Creating wait target | lock.newCondition() | Each object has its own wait set |
| Wait conditions | Can create multiple Conditions on one Lock | Usually uses the object monitor and corresponding predicate |
| Wakeup | signal / signalAll | notify / notifyAll |
| Call prerequisite | Must own the associated Lock | Must own the object's monitor |
| Upon waking | Reacquires Lock before returning | Reacquires monitor before returning |
| Timeout | Multiple overloads with TimeUnit/nanos | Millis/nanos overloads |

Do not mix the two protocols: do not call signal to wake a thread in Object.wait, and do not use notify to wake a thread in Condition.await.

In new code using ReentrantLock, use the Condition attached to that Lock. In code using intrinsic monitors, use wait/notify on the proper monitor and always check the predicate in while.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling await without holding Lock | IllegalMonitorStateException | Acquire Lock before waiting |
| Using if instead of while | Spurious wakeup or state change causes thread to run when predicate is false | Check predicate in while |
| Thinking await holds Lock while sleeping | Other threads cannot update state, possible deadlock | Rely on the contract that await releases Lock while waiting |
| Thinking signal transfers Lock to waiter | Misunderstanding execution order | Signaller keeps Lock until unlock; waiter must reacquire |
| Calling signal before updating predicate | Waiter wakes up while condition is still false | Update state then signal inside same locked region |
| Forgetting unlock in finally | Lock leak, other threads blocked | Use try/finally around every acquire |
| Catching InterruptedException and ignoring it | Loss of cancellation signal | Propagate or restore interrupt flag |
| Using awaitUninterruptibly everywhere | Shutdown/cancellation can be delayed | Only use when uncancellable during wait |
| Resetting full timeout after each wakeup | Total wait time exceeds deadline | Use awaitNanos and remaining budget |
| Using one shared Condition for different predicates | Wakes wrong waiter, increases unnecessary wakeups | Separate Conditions by condition group |
| Thinking signalAll lets all waiters proceed immediately | Waiters still must compete for Lock and check predicate | Design appropriate predicates and locked regions |
| Mixing Condition with wait/notify | The two waiter groups do not wake each other | Use the right mechanism with the right Lock/monitor |

## 17. Practice exercises

**Exercise 1 — Observing Lock release and reacquisition.** Create a Lock and Condition. Have Thread A acquire the Lock and call await. Have Thread B acquire the same Lock, update the predicate, call signal, and hold the Lock briefly before unlocking. Observe that Thread A only continues after B releases the Lock and A reacquires it.

**Exercise 2 — Spurious wakeup and while.** Write a method waiting for a predicate using while. Emit a signal that does not make the predicate true, then observe the waiter go back to waiting. Explain why if is insufficient.

**Exercise 3 — Interrupt.** Have a thread wait in await, interrupt it, and catch InterruptedException. In catch, verify that the thread has already reacquired the Lock before handling. Ensure it unlocks at the end.

**Exercise 4 — Overall timeout.** Use awaitNanos with a 3-second deadline. Emit several signals without changing the predicate. Verify total wait time does not reset after each signal.

**Exercise 5 — Two Conditions.** Complete a bounded buffer with notEmpty and notFull. Run multiple producers and consumers, verifying no reads from an empty buffer and no writes when full.

**Exercise 6 — signal and signalAll.** Create multiple waiters on the same predicate. Compare signal with signalAll, observing the number of woken threads and the number of threads that actually pass the condition check.

**Exercise 7 — Comparing Condition and wait/notify.** Write the same start gate using ReentrantLock/Condition and synchronized/wait/notifyAll. Compare how multiple condition groups and interrupts are managed.

## 18. Remember

- Condition is created from a Lock via newCondition(); it is not an independent lock.
- A thread must own the associated Lock when calling await, signal, or signalAll.
- await releases the Lock when starting to wait and **reacquires the Lock before returning or throwing InterruptedException**.
- signal only wakes a waiter; it does not transfer Lock ownership. The thread calling signal continues holding the lock until unlock.
- Always place the predicate in a while loop because spurious wakeups happen and state can change before the waiter reacquires the lock.
- Update state before signaling inside the same locked region; the waiter must recheck state after waking up.
- awaitNanos and timeout overloads help bound wait time; maintain one shared deadline instead of resetting the entire timeout after each wakeup.
- Separate multiple Conditions when there are different predicates or waiter groups; use signal or signalAll depending on how many waiters can make progress.
- Interrupt is a cancellation signal that must be handled intentionally; do not swallow InterruptedException.
- Use Condition for its corresponding Lock protocol and wait/notify for monitors; do not mix the two mechanisms.
