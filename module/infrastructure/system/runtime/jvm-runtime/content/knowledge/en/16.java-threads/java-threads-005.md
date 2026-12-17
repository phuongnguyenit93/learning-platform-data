# Monitors, `wait`/`notify`, and Thread Wakeup Mechanisms

In Java, `synchronized` uses an object's **intrinsic monitor** to protect shared data regions. When a thread cannot proceed because a business condition is not yet satisfied, it can call `wait()` on the very object serving as the monitor. That thread temporarily yields the monitor and enters the wait set. Another thread modifies the shared state and calls `notify()` or `notifyAll()` to inform waiters that the condition may have changed.

`wait/notify` is an inter-thread coordination mechanism based on a monitor and a condition stored in application data. Calling `notify()` does not immediately hand over monitor ownership; an awakened thread must reacquire the monitor before continuing. Therefore, correct code always checks the condition in a `while` loop, uses the same monitor to protect both the condition and wait/notify operations, and handles interruption intentionally.

## 1. What Is a Monitor?

### 1.1 Every Object Has an Intrinsic Monitor

Every Java object can be used as a monitor. A thread must own the monitor before executing a `synchronized` region associated with that object. If another thread currently owns the same monitor, the new thread must wait to acquire the lock.

```java
Object lock = new Object();

synchronized (lock) {
    // Only one thread at a time owns lock's monitor.
    updateSharedState();
}
```

A monitor is bound to the `lock` object, not to the variable name `lock`. If two reference variables point to the same object, they share the same monitor. If two objects are distinct, they have two distinct monitors even if they have the same type.

### 1.2 Reentrant Monitors

Intrinsic monitors are reentrant. A thread that already owns a monitor can enter another `synchronized` region using the same monitor without blocking itself. The JVM tracks nested ownership depth and only fully releases the monitor when the thread exits all synchronized nesting levels.

```java
final class Account {
    private int balance;

    synchronized void deposit(int amount) {
        updateBalance(amount); // Can re-enter this's monitor.
    }

    synchronized void updateBalance(int amount) {
        balance += amount;
    }
}
```

`deposit()` already owns the monitor of `this`; when calling `updateBalance()`, the same thread is allowed to reacquire that monitor. When `updateBalance()` finishes, the inner nesting count decreases, while the monitor remains held by `deposit()`.

### 1.3 Which Monitor Does a `synchronized` Method Use?

| Declaration style | Monitor used |
|---|---|
| Instance method `synchronized` | The receiving object, i.e., `this`. |
| Static method `synchronized` | The `Class` object of the declaring class, e.g., `Account.class`. |
| Block `synchronized (lock)` | The object referenced by the `lock` expression upon entering the block. |

A `static synchronized` method and an instance `synchronized` method of the same class do not mutually exclude each other because they lock two different objects: the class mirror and the instance.

## 2. States Related to Monitors

When multiple threads contend for a monitor, we can visualize the monitor as having an owner, threads waiting to enter the monitor, and threads waiting for a condition in the wait set.

```mermaid
flowchart TD
    A[Thread wants to enter synchronized] --> B{Does monitor have owner?}
    B -- No --> C[Thread acquires monitor and runs]
    B -- Yes --> D[Wait to acquire monitor / entry contention]
    D --> C
    C --> E{Call wait on same monitor?}
    E -- No --> F[Continue critical section]
    E -- Yes --> G[Release monitor and enter wait set]
    G --> H[Another thread acquires monitor]
    H --> I[Call notify or notifyAll]
    I --> J[Waiter moved to compete for monitor]
    J --> K[Waiter reacquires monitor]
    K --> F
    F --> L[Exit synchronized and release monitor]
```

Names like entry set/contention set are conceptual explanations. Specific JVM implementations may use different internal structures, though observable synchronization behavior must adhere to the Java specification.

### 2.1 `BLOCKED`, `WAITING`, and `TIMED_WAITING`

Thread states commonly seen in thread dumps:

| State | Typical situation |
|---|---|
| `BLOCKED` | Thread is waiting to acquire an intrinsic monitor owned by another thread. |
| `WAITING` | Thread called `Object.wait()` without timeout, `Thread.join()` without timeout, or another indefinite wait operation. |
| `TIMED_WAITING` | Thread called `wait(timeout)`, `sleep(timeout)`, `join(timeout)`, or a bounded wait operation. |
| `RUNNABLE` | Thread is executing or ready to run according to the JVM's state representation. |

A waiter after receiving `notify()` may still be unable to run. It must reacquire the monitor; if the monitor is still owned by the notifier or another thread, the waiter continues waiting to acquire the lock and may appear as `BLOCKED` in a thread dump.

## 3. What Does `wait()` Do?

### 3.1 Mandatory Requirement: The Thread Must Own the Monitor

The methods `wait()`, `wait(long)`, `wait(long, int)`, `notify()`, and `notifyAll()` belong to `Object`. The calling thread must currently own the intrinsic monitor of that exact object.

```java
Object lock = new Object();

synchronized (lock) {
    lock.wait();
}
```

If `lock.wait()` is called without owning `lock`'s monitor, the JVM throws `IllegalMonitorStateException`.

The same error occurs if a thread locks object A but calls `wait()` or `notify()` on object B. Monitor ownership is checked against the exact receiver of the method.

### 3.2 `wait()` Releases the Monitor and Enters the Wait Set

When a thread calls `lock.wait()` while owning `lock`'s monitor, the JVM semantically performs:

1. The thread is added to the wait set of object `lock`.
2. The thread releases all ownership of `lock`'s monitor, including reentrant nesting levels.
3. The thread does not proceed past `wait()` until awakened for one of the valid reasons.
4. Before `wait()` returns or throws `InterruptedException`, the thread must reacquire `lock`'s monitor.
5. Upon resuming, the thread restores the monitor ownership count it had prior to calling `wait()`.

Crucial point: `wait()` releases the monitor of the object it was called on; it does not automatically release any other monitors the thread may hold. Holding another monitor while waiting can create a deadlock if the notifying thread must acquire that other monitor.

### 3.3 Reasons `wait()` Can Return

A `wait()` call can terminate due to:

- Another thread calling `notify()` and selecting this thread.
- Another thread calling `notifyAll()` on the same object.
- Timeout expiration for timed `wait` overloads.
- The thread being interrupted.
- Spurious wakeup (waking up without a specific application notification).

Because spurious wakeups are permitted, `wait()` returning does not prove the business condition is true. Code must recheck the predicate after waking up.

## 4. What Do `notify()` and `notifyAll()` Do?

### 4.1 `notify()` Wakes One Waiter

A thread owning the monitor can call `lock.notify()`. The JVM selects an arbitrary thread from `lock`'s wait set to wake up. If no threads are waiting, the call does not store a signal for a future `wait()`.

`notify()` does not transfer monitor ownership immediately. The thread calling `notify()` continues holding the monitor until it exits the synchronized region or otherwise releases the monitor. The selected waiter can proceed only after reacquiring the monitor.

### 4.2 `notifyAll()` Wakes All Waiters

`lock.notifyAll()` makes all threads currently in `lock`'s wait set eligible to compete for the monitor again. They do not run simultaneously inside the critical section; each thread must acquire the monitor through normal synchronization.

`notifyAll()` is typically appropriate when multiple kinds of threads wait on different predicates on the same monitor, or when it cannot be guaranteed that `notify()` will pick the right waiter type needed to make progress. The downside is that many threads may wake up only to find the condition still unmet and go back to waiting, causing contention or wakeup storms.

### 4.3 Notifications Are Not Saved Permits

If there is no waiter at the moment `notify()` or `notifyAll()` is called, the notification is not retained to grant to a thread calling `wait()` later. Therefore, code must not rely on ordering like "send notify first, the other thread will receive it when it starts waiting."

Instead, store the condition state in a field protected by the monitor. The waiter checks the state before calling `wait()`. If the condition is already true, it does not need to wait; if not, it calls `wait()` and releases the monitor atomically per JVM rules.

## 5. Correct Pattern: Checking the Predicate in a `while` Loop

### 5.1 Why Not Use `if`?

Do not write:

```java
synchronized (lock) {
    if (!ready) {
        lock.wait();
    }
    useData();
}
```

This code assumes that whenever `wait()` returns, `ready` is `true`. That assumption is invalid because:

- A thread can wake up due to a spurious wakeup.
- `notifyAll()` can wake multiple waiters while only some threads satisfy the condition.
- Another thread can acquire the monitor first and alter state before the waiter reacquires the lock.
- `notify()` might pick a waiter other than the one whose predicate just became true.

### 5.2 Using `while` to Recheck the Condition

Correct pattern:

```java
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
    useData();
}
```

The loop guarantees the thread proceeds only when the predicate is verified true while it holds the monitor. If it wakes up and the condition is still false, the thread calls `wait()` again.

A predicate is a business condition such as `queue.isEmpty()`, `queue.size() < capacity`, `state == RUNNING`, or `result != null`. The predicate must be read and updated under the same monitor to avoid race conditions and lost wakeups.

### 5.3 Publisher and Waiter Must Use the Same Monitor

```java
final class OneShotSignal {
    private final Object lock = new Object();
    private boolean ready;
    private String data;

    void publish(String value) {
        synchronized (lock) {
            data = value;
            ready = true;
            lock.notifyAll();
        }
    }

    String await() throws InterruptedException {
        synchronized (lock) {
            while (!ready) {
                lock.wait();
            }
            return data;
        }
    }
}
```

In this example:

- `ready` and `data` are read/written only while holding `lock`.
- The publisher writes data and updates the predicate before notifying.
- The waiter checks the predicate in a `while` loop under the same monitor.
- If the publisher runs first, the waiter sees `ready == true` and does not need to wait; the signal is not lost because the state was stored.
- If the waiter runs first, it calls `wait()`, releases the monitor, and is awakened by the publisher after the publisher updates the state.

## 6. Lost Wakeup and How to Prevent It

### 6.1 A Broken Interleaving

If the predicate is checked outside the monitor, the following scenario can happen:

1. Thread A checks `ready == false`.
2. Thread B sets `ready = true` and calls `notify()` when there is no waiter yet.
3. Thread A calls `wait()` after the notification.
4. No more threads send a new notification; A can wait forever even though `ready` is already true.

This is a lost wakeup. The problem is not that `notify()` misbehaved, but that checking the predicate and transitioning to waiting were not coordinated atomically under the same monitor.

### 6.2 Protecting Both Predicate and `wait`/`notify` with One Monitor

Safe pattern:

```java
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
}
```

The updating thread must use the exact same `lock`:

```java
synchronized (lock) {
    ready = true;
    lock.notifyAll();
}
```

While the waiter checks `ready` and calls `wait()`, the publisher cannot enter the critical section on the same monitor. `wait()` adds the thread to the wait set and releases the monitor as a coordinated operation, so the publisher cannot interleave in the gap between checking and registering to wait.

## 7. Practical Example: Bounded Buffer for Producer/Consumer

A bounded buffer has a maximum element capacity. Producers must wait when the buffer is full; consumers must wait when the buffer is empty. Both types of threads share a monitor to protect the queue and predicates.

```java
final class BoundedBuffer<E> {
    private final Object[] items;
    private int head;
    private int tail;
    private int count;

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.items = new Object[capacity];
    }

    public synchronized void put(E item) throws InterruptedException {
        while (count == items.length) {
            wait(); // Buffer full: release monitor and wait.
        }

        items[tail] = item;
        tail = (tail + 1) % items.length;
        count++;
        notifyAll(); // There may be consumers waiting for non-empty buffer.
    }

    @SuppressWarnings("unchecked")
    public synchronized E take() throws InterruptedException {
        while (count == 0) {
            wait(); // Buffer empty: release monitor and wait.
        }

        E item = (E) items[head];
        items[head] = null;
        head = (head + 1) % items.length;
        count--;
        notifyAll(); // There may be producers waiting for buffer space.
        return item;
    }
}
```

### 7.1 Why Use `notifyAll()` in This Example?

Producers and consumers wait on the same `this` monitor, yet wait for two different predicates:

- Producers wait for `count < items.length`.
- Consumers wait for `count > 0`.

If `notify()` were used indiscriminately, the JVM could pick another producer instead of a consumer that needs waking up. The selected producer wakes up, sees the buffer is still full, and goes back to `wait`; consumers keep sleeping even though the buffer has data. With multiple producers/consumers, this can stall progress.

`notifyAll()` wakes both groups; each thread reacquires the monitor and checks its own predicate. Threads whose condition is not yet met return to waiting. This is the simple and correct approach for an example sharing a single wait set.

### 7.2 When Can `notify()` Be Used?

`notify()` can be appropriate if:

- There is only one waiter; or
- Every waiter waits on the same equivalent predicate; and
- Any chosen waiter can make progress after reacquiring the monitor; and
- The design does not depend on fair wakeup ordering.

If there are multiple independent wait conditions, `notifyAll()` is usually safer. With `ReentrantLock` and `Condition`, wait queues can be separated by condition such as `notEmpty` and `notFull`, thereby signaling the exact group of waiters.

## 8. `wait()` with Timeout

### 8.1 Overloads

`Object` provides:

```java
wait();
wait(long timeoutMillis);
wait(long timeoutMillis, int nanos);
```

- `wait()` waits without a timeout.
- `wait(timeoutMillis)` waits for at most the specified duration; a value of `0` means wait indefinitely.
- `wait(timeoutMillis, nanos)` allows adding nanosecond resolution to the timeout; `nanos` must be within the API's valid range.

A timeout does not guarantee the thread will run at the exact expiration instant. After timing out, the thread must still reacquire the monitor; scheduler delays and contention can postpone when it resumes.

### 8.2 Still Must Recheck the Predicate After Timeout

Do not treat a timeout as proof that the predicate is true. Basic pattern:

```java
synchronized (lock) {
    long deadline = System.nanoTime() + timeoutNanos;

    while (!ready) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            return false;
        }

        long millis = remaining / 1_000_000L;
        int nanos = (int) (remaining % 1_000_000L);
        lock.wait(millis, nanos);
    }

    return true;
}
```

This example assumes `timeoutNanos` is a valid positive value and does not overflow when computing the deadline. In production libraries, validate input timeouts and handle overflow if receiving very large durations. Use `System.nanoTime()` to measure elapsed time because it is suited for elapsed intervals rather than wall-clock time, which can jump.

The `while` loop both handles spurious wakeups and recalculates remaining time after each wakeup. Calling `wait(timeout)` repeatedly with the full initial timeout could cause total wait time to far exceed the intended limit.

## 9. Interruption While a Thread Is in `wait()`

### 9.1 `wait()` Throws `InterruptedException`

If a waiting thread is interrupted, `wait()` can terminate by throwing `InterruptedException`. When the exception is thrown, the thread's interrupt status is cleared per the API contract. The thread has already reacquired the monitor before the exception exits the `wait()` call.

Therefore, interruption-handling code is still inside the corresponding `synchronized` region if the exception is caught inside the block. Once the exception propagates out of the block, the monitor is released upon exiting the block.

### 9.2 Two Common Handling Approaches

If the method can propagate interruption to the caller:

```java
void awaitWork() throws InterruptedException {
    synchronized (lock) {
        while (!workAvailable) {
            lock.wait();
        }
        processAvailableWork();
    }
}
```

If the current layer cannot declare `throws InterruptedException`, you can restore the interrupt status and exit or follow an appropriate cancellation path:

```java
void awaitWorkSafely() {
    try {
        synchronized (lock) {
            while (!workAvailable) {
                lock.wait();
            }
            processAvailableWork();
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return; // Cancel work or propagate stop signal per design.
    }
}
```

Do not catch `InterruptedException` and ignore it. Doing so can prevent management layers from stopping workers properly. Only restore interrupt status when catching the exception without propagating it further to the caller.

## 10. `wait/notify` and the Java Memory Model

### 10.1 Monitors Provide Visibility

The JMM defines that an unlock of a monitor happens-before every subsequent lock on that same monitor. This guarantees that data written inside a critical section can be seen by another thread after it subsequently acquires the same monitor.

In the publisher/waiter example:

1. Publisher writes `data` and `ready` while holding `lock`.
2. Publisher calls `notifyAll()` while still holding the monitor.
3. Publisher exits `synchronized` and unlocks `lock`.
4. Waiter is awakened, competes, and relocks `lock`.
5. Writes before the unlock happen-before operations after the waiter's lock.

Visibility comes from the monitor's unlock/lock rule, not from calling `notifyAll()` in isolation. Thus, notifications and predicates must sit within a proper synchronization protocol.

### 10.2 Do Not Use `notify` as a Substitute for State Storage

A notification only indicates that the predicate may have changed. It carries no payload and does not count how many times an event occurred. If the application needs to count events or pass multiple items, store them in a protected queue/counter, then use `wait/notify` to signal that state may progress.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `wait()` outside `synchronized` on the right object | `IllegalMonitorStateException`. | Call while owning the receiver's monitor. |
| Calling `notify()` on a different object than the one waited on | Waiter is not woken by that notification; possible monitor ownership error. | Use the exact same lock object for predicate, wait, and notify. |
| Using `if` instead of `while` | Thread can continue even when predicate is still false. | Check predicate inside `while`. |
| Checking predicate outside the monitor | Possible lost wakeup or data race. | Read/write predicate under the same monitor. |
| Thinking `notify` releases the monitor | Waiter still must wait for notifier to exit critical section. | Keep critical sections short and understand `notify` does not transfer ownership. |
| Using only `notify()` with multiple waiter groups | Can wake the wrong group, leaving the group that needs progress asleep. | Use `notifyAll()` or separate `Condition`s. |
| Catching and ignoring `InterruptedException` | Worker may fail to stop on shutdown. | Propagate exception or restore interrupt status and exit. |
| Using `sleep()` to wait for a predicate | Polling adds latency, wastes CPU, and gives no automatic visibility. | Use `wait/notify` or an appropriate synchronization abstraction. |
| Holding another monitor while waiting | Can deadlock with a thread needing that monitor to notify. | Minimize lock nesting and design consistent lock ordering. |
| Assuming `notify` is fair | A waiter can wait long or starve. | Do not rely on order; use a fair construct if business rules require it. |

## 12. Comparison with Other Wait and Wakeup Mechanisms

| Mechanism | Requires monitor/lock? | Releases lock while waiting? | Characteristics |
|---|---|---|---|
| `Object.wait()` | Must own object's monitor. | Yes, releases receiver's monitor and reacquires before returning. | Wait set tied to each object; uses predicate loop. |
| `Object.notify/notifyAll()` | Must own object's monitor. | Does not release monitor immediately upon call. | Wakes one or all waiters on object. |
| `Thread.sleep()` | Does not require monitor. | Does not release held monitors. | Pauses thread for a duration; does not coordinate predicates. |
| `Thread.join()` | Does not require caller to own target thread's monitor. | Thread termination wait API; not a condition mechanism on an app monitor. | Waits for a thread to terminate. |
| `Lock` + `Condition` | Must hold associated lock during await/signal. | `await()` releases associated lock and reacquires before returning. | Can have multiple separate condition queues like `notEmpty`/`notFull`. |
| `LockSupport.park/unpark` | Does not require intrinsic monitor. | Does not automatically release held monitors/locks. | `unpark` grants at most one permit; `park` can return spuriously and needs predicate check. |
| `BlockingQueue` | User does not manage internal monitors manually. | Handled by the abstraction. | Often the simplest choice for producer/consumer. |

### 12.1 `wait()` vs. `sleep()`

```java
synchronized (lock) {
    Thread.sleep(1_000); // Still holds lock's monitor while sleeping.
}
```

`Thread.sleep()` does not release intrinsic monitors. Other threads wanting to enter `synchronized(lock)` must still wait. Conversely:

```java
synchronized (lock) {
    lock.wait(1_000); // Releases monitor during the wait.
}
```

`wait()` releases `lock`'s monitor so another thread can update the predicate and notify.

### 12.2 When to Use `Condition`?

If a lock has multiple independent waiting conditions, `ReentrantLock` with multiple `Condition`s can express it more clearly:

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

final class Buffer<E> {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();
    // Producers await on notFull, consumers await on notEmpty.
}
```

Producers can `signal()` waiters on `notEmpty` after adding an element; consumers can `signal()` waiters on `notFull` after removing an element. `Condition.await()` must also be inside a predicate loop and can throw `InterruptedException`.

### 12.3 When to Use `BlockingQueue`?

For standard producer/consumer scenarios, `ArrayBlockingQueue`, `LinkedBlockingQueue`, or an appropriate `BlockingQueue` implementation is usually safer and easier to maintain than hand-rolling `wait/notify`. Managing monitors directly is helpful when understanding underlying mechanics or coordinating state that built-in abstractions cannot express directly.

## 13. Fairness, Starvation, and Liveness

Intrinsic monitors do not promise fair lock acquisition order. `notify()` picks an arbitrary waiter per the specification; it does not promise to pick the longest-waiting thread. Even after `notifyAll()`, threads compete for the monitor and a thread can be delayed by contention or OS scheduling.

Liveness issues to watch for:

- **Deadlock:** threads waiting for resources/monitors in a cycle.
- **Starvation:** a thread repeatedly fails to acquire a monitor or be selected to make progress.
- **Livelock:** threads continually react and change state without completing work.
- **Missed/lost wakeup:** notification occurs when no waiter is registered yet because predicate and wait are not coordinated properly.
- **Wakeup storm:** `notifyAll()` wakes many threads, most of which cannot proceed.

If fairness is part of the application contract, consider `ReentrantLock(true)` or a concurrency abstraction with an appropriate policy. Fair locks can reduce throughput and still do not guarantee elimination of all starvation outside the lock.

## 14. Diagnosing `wait/notify` with Thread Dumps and JFR

### 14.1 Thread Dumps

On HotSpot, a thread dump can be taken with:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

When reading the output, notice:

- Which threads are in `Object.wait()` and which object monitor they are waiting on.
- Which threads are `BLOCKED` trying to acquire a monitor.
- Which thread currently holds the needed monitor.
- Whether many threads share the same stack trace waiting on one condition or one lock.
- Whether a deadlock cycle is detected by the JVM.

A thread inside `Object.wait()` has released that object's monitor. A `BLOCKED` thread is waiting to acquire a monitor; these two states have different meanings.

### 14.2 Java Flight Recorder

JFR can record monitor wait/contended events, thread parks, thread states, CPU samples, and other runtime events depending on the JDK/settings. A recording can be started with:

```bash
jcmd <pid> JFR.start name=threads settings=profile duration=60s filename=threads.jfr
```

Analyze with Java Mission Control to see which threads waited on monitors, wait durations, and related stack traces. JFR adds a timeline view; thread dumps are point-in-time snapshots.

### 14.3 Workflow for Investigating a Non-Progressing Waiter

1. Take at least one thread dump; if the issue is intermittent, take multiple dumps spaced over time.
2. Determine whether the thread is `WAITING`, `TIMED_WAITING`, or `BLOCKED`.
3. Identify the object monitor the thread is waiting on or trying to acquire.
4. Locate the thread owning the monitor and read its stack trace.
5. Check whether the predicate protected by the monitor is being updated properly.
6. Verify whether the notifier uses the exact same object/monitor and calls `notify` after updating state.
7. Check `while` loops, interruption, timeouts, and shutdown exit paths.
8. If needed, use JFR to quantify monitor contention/wait durations and correlate with application latency.

## 15. Design Principles for `wait/notify` Protocols

- Use an explicit lock object, typically `private final Object lock`, so external code cannot arbitrarily lock on it.
- All fields forming the predicate must be protected by the same monitor or a clearly defined synchronization protocol.
- Waiters always check the predicate inside `while`.
- Notifiers update state before calling `notify`/`notifyAll` and keep holding the monitor throughout the entire operation.
- Choose `notifyAll()` if multiple waiter groups share a wait set and you cannot prove `notify()` will wake the right group.
- Keep critical sections short; avoid I/O or uncontrolled external code while holding a monitor whenever avoidable.
- Handle `InterruptedException` as a meaningful cancellation/termination signal.
- With timeouts, compute a deadline using `System.nanoTime()` and recalculate remaining time after each wakeup.
- Do not rely on fairness or wakeup ordering of intrinsic monitors.
- Prefer `BlockingQueue`, `Semaphore`, `CountDownLatch`, `Condition`, or high-level APIs when they directly express the requirement.

## 16. Key Takeaways

- `synchronized` acquires an object's intrinsic monitor; monitors are reentrant for the owning thread.
- `wait()` can only be called while the thread owns the exact receiver's monitor; otherwise `IllegalMonitorStateException` is thrown.
- `wait()` adds the thread to the wait set and releases all ownership of the receiver's monitor; before returning or throwing `InterruptedException`, the thread must reacquire the monitor.
- `notify()` selects an arbitrary waiter; `notifyAll()` makes all waiters eligible to re-compete for the monitor.
- `notify()` does not release the monitor and does not save permits if there is no waiter yet.
- Waiters must check the predicate in a `while` loop, not `if`, because of spurious wakeups and state changes before monitor reacquisition.
- Predicate, wait, and notify must use the same monitor to avoid lost wakeups and data races.
- Visibility comes from the unlock/lock rule on the same monitor; a standalone `notify` call does not replace a synchronization protocol.
- `wait()` releases the monitor; `sleep()` does not release monitors. `join`, `Condition`, and `park/unpark` have distinct semantics.
- Interruption causes `wait()` to throw `InterruptedException` and clears the interrupt status; do not swallow this signal.
- Use `notifyAll()` when multiple waiter types share a wait set; consider separate `Condition`s or `BlockingQueue` for producer/consumer.
- Thread dumps and JFR help distinguish waiters waiting for a condition from threads waiting to acquire a monitor.

When designing a thread wakeup mechanism, start from the business predicate: what condition allows the thread to proceed, which data guarantees that condition, and which monitor protects that data. Then place the predicate check inside `while`, use `wait()` to release the right monitor, and notify after updating state. This organization avoids lost wakeups, handles spurious wakeups, and establishes proper visibility under the Java Memory Model.
