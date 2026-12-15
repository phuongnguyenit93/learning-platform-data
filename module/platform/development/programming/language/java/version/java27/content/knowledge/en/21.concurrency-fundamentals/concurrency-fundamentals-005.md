# ReentrantLock, Condition, and Read-Write Locks

In Java 27, the classes in `java.util.concurrent.locks` allow controlling access to shared state with mechanisms more flexible than the monitor locks of `synchronized`. Three concepts must be distinguished:

- **`ReentrantLock`** provides mutual exclusion, allowing a thread that already holds the lock to re-acquire that same lock.
- **`Condition`** provides a wait queue for a **state predicate** associated with a lock, such as "queue is not empty" or "queue has space."
- **`ReentrantReadWriteLock`** provides a read lock and a write lock: multiple readers can read concurrently when there is no writer; a writer requires exclusive access.

This lesson belongs to the **Concurrency Fundamentals** chapter of the **Java 27 and Related Knowledge** module. The APIs, examples, and notes below apply to current Java SE 27, require no Preview flags, and do not rely on outdated claims about runtime behavior from older Java versions.

**Foundational principle:** a lock can only protect an invariant when **every read/write path to the relevant state** follows the same synchronization protocol. Switching from `synchronized` to `ReentrantLock` does not automatically make code correct or faster.

## 1. Why are locks needed when multiple threads share data?

### 1.1. A seemingly simple increment

~~~java
final class UnsafeCounter {
    private int value;

    void increment() {
        value++; // not an atomic operation
    }

    int get() {
        return value;
    }
}
~~~

The expression `value++` consists of reading the current value, computing the new value, and writing it back. If two threads execute concurrently, they can both read a stale value and overwrite each other's result. Beyond *lost updates*, unsynchronized access also suffers from visibility issues under the Java Memory Model.

This is a **data race** if conflicting accesses to the same variable are not ordered by a *happens-before* relationship. Never assume that because `int` has atomic single reads/writes, the entire `++` operation is atomic as well.

### 1.2. Protecting a counter with ReentrantLock

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class SafeCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

In this example:

1. The same `lock` protects both incrementing and reading.
2. Only one thread at a time executes the critical section under that exclusive lock.
3. `unlock()` is placed inside `finally` so the lock does not remain held indefinitely if code inside the critical section throws an exception.
4. `lock` is a `final` field so the reference to the lock object cannot be reassigned during `SafeCounter`'s lifetime.

`final` does not itself make `value` thread-safe. Safety comes from **every operation on `value` consistently going through the same lock**, and from the memory synchronization guarantees of `Lock`.

### 1.3. Locks also protect multi-variable invariants

Suppose an account stores `balance` and `lastUpdated`. If one thread updates both fields as a single logical transaction, readers also need to see a consistent state.

~~~java
final class AccountState {
    private final ReentrantLock lock = new ReentrantLock();
    private long balance;
    private long updatedAt;

    void replace(long newBalance, long timestamp) {
        lock.lock();
        try {
            balance = newBalance;
            updatedAt = timestamp;
        } finally {
            lock.unlock();
        }
    }

    long[] snapshot() {
        lock.lock();
        try {
            return new long[] {balance, updatedAt};
        } finally {
            lock.unlock();
        }
    }
}
~~~

If you lock only on writes while readers read the two fields outside the lock, readers can observe an inconsistent combination. Identify the **invariant** first, and then determine the code regions to lock according to that invariant.

## 2. Lock, synchronized, and memory guarantees

### 2.1. Shared goal of protecting state

~~~java
final class MonitorCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

`synchronized` uses an object's monitor, providing mutual exclusion along with memory synchronization. `ReentrantLock` also provides mutual exclusion, while offering an explicit API to lock/unlock, interruptible waiting, timed lock attempts, and multiple `Condition` queues.

**There is no general rule that `ReentrantLock` is always faster than `synchronized`.** Cost depends on contention, critical-section length, workload, runtime, and JVM optimizations.

### 2.2. Memory visibility: lock/unlock creates happens-before

By the contract of `java.util.concurrent.locks.Lock`, a successful lock acquisition has the memory synchronization effect of a lock action; a successful unlock has the effect of an unlock action in the Java Memory Model.

For example, if thread A writes data inside a critical section and unlocks, thread B acquiring **the same lock** afterward is guaranteed to observe the corresponding writes published via the happens-before relationship.

~~~text
Thread A                        Thread B
lock.lock()
data = updated
lock.unlock() -- happens-before --> lock.lock()
                                 read data
                                 lock.unlock()
~~~

A lock does not enforce ordering across two **unrelated** lock objects. Nor can you rely on memory visibility if a thread reads state outside the established protocol.

### 2.3. When to use which mechanism?

| Mechanism | Characteristics | Suitable Scenarios |
|---|---|---|
| `synchronized` | Scope automatically releases the monitor on block/method exit | Short, simple critical sections without timed acquisition |
| `ReentrantLock` | Explicit lock management; offers `tryLock`, `lockInterruptibly`, `Condition` | Need timeouts, cancellation while waiting for a lock, or multiple condition queues |
| `ReentrantReadWriteLock` | Separates concurrent read access and exclusive write access | Read-heavy data with infrequent writes and non-trivial critical sections |
| `AtomicInteger`, `AtomicLong` | Atomic operations on a single appropriate state | Counters and small updates needing no multi-variable invariants |
| `ConcurrentHashMap`, `BlockingQueue` | Collections with built-in concurrency contracts | Prefer when the problem matches the API instead of hand-rolling lock protocols |

These choices are not mutually exclusive. A system can use `BlockingQueue` for task pipelines and `ReentrantLock` for a dedicated invariant.

## 3. ReentrantLock: an exclusive lock with reentrancy

### 3.1. What does reentrant mean?

A thread that already holds a `ReentrantLock` can acquire that same lock again without self-deadlocking on the second acquisition:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class ReentrantExample {
    private final ReentrantLock lock = new ReentrantLock();

    void outer() {
        lock.lock();
        try {
            inner();
        } finally {
            lock.unlock();
        }
    }

    private void inner() {
        lock.lock();
        try {
            System.out.println("Hold count: " + lock.getHoldCount());
        } finally {
            lock.unlock();
        }
    }
}
~~~

When `inner()` is called inside `outer()` by the same thread, `getHoldCount()` can print `2`. Every successful acquisition must have a matching `unlock`. After `inner` unlocks one hold level, `outer` still holds the lock until it releases the remaining level.

`getHoldCount()` returns the number of holds by **the current thread**; it is not the number of waiting threads. For diagnostic inspection, `isHeldByCurrentThread()`, `isLocked()`, and `getQueueLength()` are also available.

### 3.2. Mandatory try/finally pattern in practice

~~~java
lock.lock(); // Enter try only after acquiring the lock successfully.
try {
    updateProtectedState();
} finally {
    lock.unlock();
}
~~~

This snippet is a template: `lock` and `updateProtectedState()` are assumed to be defined in scope.

Place `lock.lock()` **before** `try` so that if acquisition fails and throws an exception, the program does not inadvertently execute `unlock()` on an unheld lock. With `lockInterruptibly()` or `tryLock(...)`, this is even more critical since they can throw `InterruptedException` or return `false` without acquiring the lock.

~~~java
// Wrong pattern:
try {
    lock.lockInterruptibly();
    // ...
} finally {
    lock.unlock(); // May unlock even when the lock was never acquired.
}
~~~

With `ReentrantLock`, a thread calling `unlock()` without owning the lock encounters `IllegalMonitorStateException`.

### 3.3. Forgetting finally leaves the lock held

An exception thrown inside the critical section does not automatically unlock `ReentrantLock` the way exiting `synchronized` does. Omitting `finally` can leave other threads blocked indefinitely.

Do not treat `ReentrantLock` as a resource automatically closed at the end of `try`-with-resources: `ReentrantLock` itself is not `AutoCloseable` under the standard contract. The idiomatic pattern is `try/finally`.

## 4. Acquisition modes: lock, lockInterruptibly, tryLock

### 4.1. lock(): wait until acquired

~~~java
lock.lock();
try {
    doWork();
} finally {
    lock.unlock();
}
~~~

`lock()` waits for lock ownership if another thread currently holds it. For `ReentrantLock`, this operation **does not return via `InterruptedException`**. If the thread is interrupted while waiting, `lock()` does not abort acquisition solely for that signal; the interrupt status still needs appropriate handling by the application once the lock is acquired.

A system that must abort waiting upon a cancellation request should not use `lock()` by default.

### 4.2. lockInterruptibly(): able to stop waiting

~~~java
static void updateInterruptibly(ReentrantLock lock)
        throws InterruptedException {

    lock.lockInterruptibly();
    try {
        System.out.println("Protected update");
    } finally {
        lock.unlock();
    }
}
~~~

`lockInterruptibly()` throws `InterruptedException` if the thread is interrupted while waiting or upon entry per contract; in that case it has not acquired the lock, so it must not unlock.

When the API allows, propagating `InterruptedException` to the caller is usually better than catching and ignoring it. If you cannot propagate it and decide to terminate the operation, consider restoring the interrupted status with `Thread.currentThread().interrupt()`.

### 4.3. tryLock(): try immediately without waiting

~~~java
static boolean tryUpdate(ReentrantLock lock) {
    if (!lock.tryLock()) {
        return false;
    }

    try {
        System.out.println("Updated");
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

`tryLock()` does not wait for the lock to be released; it tests availability at the moment of the call. Returning `false` once does not mean the lock will remain busy later.

### 4.4. tryLock(timeout, unit): bounding wait time

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

static boolean tryUpdateWithin(ReentrantLock lock)
        throws InterruptedException {

    if (!lock.tryLock(250, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        System.out.println("Updated within deadline");
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

The timed acquisition overload can throw `InterruptedException` and returns `false` if the time elapses. **Only unlock when `tryLock` returned `true`.**

The timeout only bounds the time spent **waiting for the lock**. If the critical section body itself can hang, a `tryLock` timeout does not automatically bound execution time after entering the lock.

### 4.5. Summary table

| Method | Waits? | Can throw `InterruptedException`? | Result |
|---|---|---|---|
| `lock()` | Yes, until acquired | No | `void` once acquired |
| `lockInterruptibly()` | Yes, but allows interruption | Yes | `void` once acquired |
| `tryLock()` | Does not wait | No | `true` if acquired, otherwise `false` |
| `tryLock(timeout, unit)` | Yes, up to the requested duration | Yes | `true`/`false` |

Different acquisition forms can carry different costs or ordering policies; do not extrapolate performance across all workloads from a single workload test.

## 5. Fairness, starvation, and contention

### 5.1. Non-fair by default

~~~java
ReentrantLock defaultLock = new ReentrantLock();
ReentrantLock fairLock = new ReentrantLock(true);
~~~

`new ReentrantLock()` creates a **non-fair lock** by default. `new ReentrantLock(true)` enables a fairness policy: when multiple threads contend, the lock favors granting access to the longest-waiting thread under the implementation's conditions.

Fairness can reduce large disparities in wait times or starvation risk, yet it typically reduces throughput by restricting a running thread's ability to barge in and acquire the lock quickly.

### 5.2. Fairness does not guarantee fair CPU scheduling for every thread

A fair lock only schedules lock-granting order under its own conditions. It does not guarantee fair OS/JVM thread scheduling, does not guarantee strict upper bounds on wait time, and does not mean work inside the critical section finishes quickly.

In particular, `ReentrantLock.tryLock()` **does not honor the fairness flag**: if the lock is available, the call can acquire it immediately even if other threads are waiting. If you need a non-waiting attempt that respects fairness under contention, consider `tryLock(0, TimeUnit.SECONDS)`, noting that the timed overload also checks interruption.

### 5.3. Observing contention

`ReentrantLock` provides methods such as `getQueueLength()`, `hasQueuedThreads()`, and `hasWaiters(condition)` for approximate measurement/observation.

These values are **time-varying estimates**, not a correctness protocol for deciding "it is definitely safe to write without a lock now." Do not write:

~~~java
// Unsafe: queued thread count does not replace mutual exclusion.
// if (!lock.hasQueuedThreads()) {
//     updateWithoutLock();
// }
~~~

If an update needs to happen under lock protection, actually acquire the lock.

## 6. Deadlocks when using multiple ReentrantLocks

### 6.1. Two locks acquired in opposite order

~~~text
Thread A                         Thread B
lock(X)                          lock(Y)
wait for lock(Y)                 wait for lock(X)
         \                       /
            neither thread can proceed
~~~

`ReentrantLock` does not prevent deadlocks across two distinct locks. Reentrancy only lets a thread re-acquire **the exact lock it already owns**, not break circular waits across different locks.

### 6.2. How to avoid deadlocks

Common measures:

1. Define a consistent **global lock ordering**, such as always locking the account with the smaller ID first.
2. Keep critical sections short; avoid slow I/O, arbitrary callbacks, or other locks of unknown order inside them.
3. Consider `tryLock(timeout)` with a give-up/recovery policy when waiting exceeds a threshold.
4. Do not hold one lock while waiting on a task that itself needs to acquire that held lock.

Timeouts do not automatically make operations deadlock-free if code ignores unlock rules or keeps waiting elsewhere.

### 6.3. Two-lock pattern with timed acquisition

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

static boolean doWithTwoLocks(ReentrantLock first,
                              ReentrantLock second)
        throws InterruptedException {

    if (first == second) {
        return withOneLock(first);
    }

    if (!first.tryLock(100, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        if (!second.tryLock(100, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            System.out.println("Both locks acquired");
            return true;
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}

static boolean withOneLock(ReentrantLock lock)
        throws InterruptedException {

    if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

This example handles the case where both parameters refer to the same lock, bounds wait time per acquisition, and uses nested `finally` blocks to release acquired locks. This is not a transaction mechanism or an all-purpose retry recipe; if code partially mutates state before acquiring the second lock, design explicit rollback logic.

## 7. Condition: waiting on a predicate, not an abstract "signal"

### 7.1. Condition bound to a specific Lock

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

final class Gate {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean isOpen;

    void open() {
        lock.lock();
        try {
            isOpen = true;
            opened.signalAll();
        } finally {
            lock.unlock();
        }
    }

    void awaitOpen() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!isOpen) {
                opened.await();
            }
        } finally {
            lock.unlock();
        }
    }
}
~~~

In `Gate`:

- `isOpen` is the **predicate** being awaited.
- `lock` protects `isOpen` and the associated `signalAll`/`await` calls on the condition.
- `opened` is a wait queue belonging to `lock`.
- `awaitOpen` returns normally only once predicate `isOpen` is true while holding the lock.

`Condition` is not an object holding a latched "already signaled" state. A `signal()` before any thread is waiting **does not store a signal for a future thread to consume**. The real state must live in an application-managed predicate, such as `isOpen`.

### 7.2. What does await() do to the lock?

When a thread holding the lock calls `condition.await()`:

1. It **atomically releases the lock associated with the condition and begins waiting**, allowing other threads to enter the critical section.
2. It waits until signaled, interrupted, or a *spurious wakeup* occurs.
3. Before `await()` returns normally or throws `InterruptedException` per implementation contract, the thread must **re-acquire the lock**.
4. Afterward, code re-checks the predicate in the `while` loop.

If `await()` did not release the lock, the gate-opening thread could never acquire the lock to set `isOpen` and all threads could get stuck.

### 7.3. Why is checking with while mandatory?

~~~java
// Correct: always re-check state.
while (!isOpen) {
    opened.await();
}
~~~

Do not write:

~~~java
// Wrong: may wake up while isOpen is still false.
if (!isOpen) {
    opened.await();
}
~~~

`while` is required because:

- **Spurious wakeups** are permitted by the API.
- `signal()` only notifies that the condition **may** have changed; it does not guarantee the predicate stays true until the waiting thread re-acquires the lock.
- Multiple threads may wake up together; another thread might consume the data/state first.

The predicate must be read under the same lock that protects updates to it. A `signal()` is not an independently transferable "ticket to use the resource."

### 7.4. signal() and signalAll()

- `signal()` wakes one thread waiting on **that Condition**, if any.
- `signalAll()` wakes all threads waiting on that Condition.

A woken thread does not immediately run inside the critical section. It must contend to **re-acquire the lock** after the signaling thread unlocks.

`signalAll()` is often simpler when multiple types of threads wait or a state change may allow several waiters to proceed, though it can cause many threads to wake up and go back to sleep (*thundering herd*). `signal()` is more economical when the application cleanly separates wait queues by predicate and one state change needs to wake only one waiter.

### 7.5. Must hold the matching lock when calling await/signal

For a `Condition` created via `ReentrantLock.newCondition()`, a thread calling `await`, `signal`, or `signalAll` must hold the associated lock. Otherwise, `IllegalMonitorStateException` may be thrown.

~~~java
// Wrong if thread does not yet hold lock:
// opened.signal();

// Correct:
lock.lock();
try {
    opened.signalAll();
} finally {
    lock.unlock();
}
~~~

Do not call `opened.wait()`, `opened.notify()`, or `synchronized(opened)` in place of `Condition.await()`/`signal()`. The intrinsic monitor of the `Condition` object itself **has no guaranteed synchronization protocol** with the `Lock` to which that condition is attached.

## 8. Multiple Conditions on one lock: bounded queue

A producer–consumer application with a bounded queue typically needs two predicates:

- `notFull`: producers may insert when the queue has space.
- `notEmpty`: consumers may take when the queue has elements.

This is where `Condition` shows its advantage over a single monitor wait-set: you can create multiple distinct wait queues attached to **one** `ReentrantLock`.

### 8.1. Self-contained runnable Java example

Save the following as `LockConditionDemo.java`. The example demonstrates a small-capacity blocking buffer and two virtual threads; these APIs are stable in Java 27.

~~~java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class LockConditionDemo {

    static final class BoundedBuffer<T> {
        private final ReentrantLock lock = new ReentrantLock();
        private final Condition notFull = lock.newCondition();
        private final Condition notEmpty = lock.newCondition();
        private final ArrayDeque<T> queue = new ArrayDeque<>();
        private final int capacity;

        BoundedBuffer(int capacity) {
            if (capacity <= 0) {
                throw new IllegalArgumentException("capacity must be > 0");
            }
            this.capacity = capacity;
        }

        void put(T item) throws InterruptedException {
            Objects.requireNonNull(item, "item");
            lock.lockInterruptibly();
            try {
                while (queue.size() == capacity) {
                    notFull.await();
                }

                queue.addLast(item);
                notEmpty.signal();
            } finally {
                lock.unlock();
            }
        }

        T take() throws InterruptedException {
            lock.lockInterruptibly();
            try {
                while (queue.isEmpty()) {
                    notEmpty.await();
                }

                T item = queue.removeFirst();
                notFull.signal();
                return item;
            } finally {
                lock.unlock();
            }
        }
    }

    public static void main(String[] args)
            throws InterruptedException {

        var buffer = new BoundedBuffer<Integer>(2);

        Thread producer = Thread.ofVirtual().name("producer").start(() -> {
            try {
                for (int i = 1; i <= 5; i++) {
                    buffer.put(i);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = Thread.ofVirtual().name("consumer").start(() -> {
            try {
                for (int i = 1; i <= 5; i++) {
                    System.out.println("Received " + buffer.take());
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.join();
        consumer.join();
    }
}
~~~

Compile and run:

~~~bash
javac LockConditionDemo.java
java LockConditionDemo
~~~

Without external interruption, the program prints `1` through `5` in FIFO order. Thread interleaving timing is decided by the scheduler; printed output still reflects the order items were inserted by the producer.

### 8.2. Why one lock yet two conditions?

~~~mermaid
flowchart LR
    P[Producer] -->|put| L[ReentrantLock]
    C[Consumer] -->|take| L
    L -->|queue full| F[Condition notFull]
    L -->|queue empty| E[Condition notEmpty]
    F -->|consumer takes item| P
    E -->|producer adds item| C
~~~

The queue and predicates `queue.size() == capacity` and `queue.isEmpty()` are all accessed under **one lock**. No second lock per condition is needed: separating the two wait groups lets producers/consumers be signaled selectively while still protecting the same buffer invariant.

### 8.3. await() does not forfeit queue protection

In `put`, when the queue is full, `notFull.await()` releases `lock` so the consumer can call `take`. After a consumer takes an item and calls `notFull.signal()`, the producer is allowed to contend to re-acquire the lock and check whether the queue is still full.

If the producer did not re-check `queue.size()` in `while` after waking up, multiple producers could exceed `capacity`.

### 8.4. Limitations of the production example

This illustrates the `Condition` mechanism, **not** a complete blocking queue for every case:

- It lacks `close()` or a system-wide cancellation protocol to wake remaining waiters if one thread fails.
- It does not distinguish "no more producers" from "queue temporarily empty."
- It lacks timed `put`/`take`, metrics, backpressure policies beyond capacity, or complete task error handling.
- If one thread is interrupted before finishing all five operations while the other thread still awaits the matching operation, the sample program can wait forever.

**In real applications, prefer `ArrayBlockingQueue` or a suitable `BlockingQueue`** when a standard blocking queue is needed. They already implement a widely tested concurrency protocol. Write custom `Condition` logic only when a special invariant or policy cannot be met by existing abstractions.

## 9. Waiting with timeout, interruption, and cancellation

### 9.1. Timed await must re-check the predicate

~~~java
import java.util.concurrent.TimeUnit;

boolean awaitOpenWithin(long timeout, TimeUnit unit)
        throws InterruptedException {

    long remaining = unit.toNanos(timeout);

    lock.lockInterruptibly();
    try {
        while (!isOpen) {
            if (remaining <= 0L) {
                return false;
            }
            remaining = opened.awaitNanos(remaining);
        }
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

This snippet is an **illustrative method placed inside the `Gate` class from section 7**, which has `lock`, `isOpen`, and `opened`. It recomputes the remaining time budget from the value returned by `awaitNanos`, rather than waiting the full timeout over again each time it wakes up with the predicate still false.

The `timeout` parameter needs a clear contract (e.g., non-negative); application code should validate early and consider very large values when converting time units.

### 9.2. Interrupts while awaiting

`Condition.await()` and `Condition.awaitNanos()` can throw `InterruptedException`. With `ReentrantLock`, the thread has re-acquired the lock before `await` finishes by throwing the exception, so the outer `finally` block can still safely unlock.

When a thread is interrupted while waiting, **do not** catch `InterruptedException` and pretend the predicate became true. If handling interruption at a boundary that does not declare checked exceptions, usually stop the operation and restore the interrupt flag where appropriate:

~~~java
try {
    buffer.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

### 9.3. awaitUninterruptibly is not the default choice

`awaitUninterruptibly()` does not throw `InterruptedException` outward to cancel waiting. A system requiring cancellation should generally avoid it unless mandated by contract with a dedicated interruption design.

Whichever wait variant you choose, the predicate still needs to be checked in a `while` loop.

## 10. Read-write locks: multiple readers, one writer

### 10.1. The ReadWriteLock interface

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock rw = new ReentrantReadWriteLock();
Lock read = rw.readLock();
Lock write = rw.writeLock();
~~~

`ReentrantReadWriteLock` implements `ReadWriteLock` and provides two types of access:

- **Read lock:** multiple threads can hold it concurrently if no writer holds the write lock.
- **Write lock:** only one writer may modify data, excluding other readers and writers while held, with the exception of reentrancy by the owning thread itself.

Never use a read lock to mutate shared state. Even though no writer can enter simultaneously, multiple readers can be inside the critical section concurrently, so writing under a read lock creates races among readers.

### 10.2. Lock compatibility table

| Thread A Holds | Thread B Requests | Can Both Proceed Together? |
|---|---|---|
| Read lock | Read lock | Yes, if fairness policy and wait queue conditions permit |
| Read lock | Write lock | No, B must wait |
| Write lock | Read lock | No, if B is a different thread |
| Write lock | Write lock | No, if B is a different thread |
| Write lock | Read lock, same thread A | Yes, downgrade is supported |
| Read lock | Write lock, same thread A | Direct upgrade is not possible under `ReentrantReadWriteLock`'s contract |

Note that the last column examines typical scenarios; reentrancy and fairness details can affect lock-granting order.

### 10.3. ReentrantReadWriteLock is reentrant

A thread holding the write lock can re-acquire the write lock and can also acquire **the read lock**. A reader can re-acquire the read lock. However, a reader **cannot directly upgrade** read access to write access by holding the read lock and calling `writeLock().lock()`.

There is no implicit "upgrade" in this API. Attempting an upgrade via normal waiting can cause the thread to block itself indefinitely, because the read lock it holds prevents the writer from gaining exclusive ownership.

## 11. Standalone example: read-heavy data cache

A snapshot store often has many querying threads and few updates. `ReentrantReadWriteLock` allows concurrent readers while preserving consistency across updates.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ReadWriteCatalogDemo {

    static final class Catalog {
        private final ReentrantReadWriteLock rw =
                new ReentrantReadWriteLock();
        private final Lock read = rw.readLock();
        private final Lock write = rw.writeLock();
        private final Map<String, String> records = new HashMap<>();

        void put(String key, String value) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(value, "value");

            write.lock();
            try {
                records.put(key, value);
            } finally {
                write.unlock();
            }
        }

        Optional<String> find(String key) {
            Objects.requireNonNull(key, "key");

            read.lock();
            try {
                return Optional.ofNullable(records.get(key));
            } finally {
                read.unlock();
            }
        }

        Map<String, String> snapshot() {
            read.lock();
            try {
                return Map.copyOf(records);
            } finally {
                read.unlock();
            }
        }
    }

    public static void main(String[] args) {
        var catalog = new Catalog();

        catalog.put("language", "Java 27");
        catalog.put("topic", "ReadWriteLock");

        System.out.println(catalog.find("language").orElse("missing"));
        System.out.println(catalog.snapshot());
    }
}
~~~

Save this as `ReadWriteCatalogDemo.java` and run:

~~~bash
javac ReadWriteCatalogDemo.java
java ReadWriteCatalogDemo
~~~

In `Catalog`, all operations on the mutable `HashMap` occur under the appropriate lock. `snapshot()` creates an unmodifiable copy via the `Map` API, so callers never hold a direct reference to the internal map.

Because the example keys/values are immutable `String` instances, `Map.copyOf` aligns with the goal of not leaking mutable map state. If values were mutable objects, the map copy could still hold **references to those objects**; a defensive copying plan or immutable value types would be needed.

### 11.1. Why are read locks useful?

If two threads call `find` concurrently, they can both hold the read lock when there is no writer, whereas an exclusive `ReentrantLock` allows only one thread into the critical section.

However, a read/write lock manages more complex internal state. If read operations are very short, thread counts are low, or write frequency is high, reader/writer coordination overhead can outweigh parallelism gains. Benchmark against realistic workloads.

### 11.2. Returning references can puncture the locking protocol

~~~java
// Dangerous if contents are mutable and caller can modify them:
List<String> internalList() {
    read.lock();
    try {
        return sharedList;
    } finally {
        read.unlock();
    }
}
~~~

In this snippet, `read` and `sharedList` are assumed members. The caller receives the `sharedList` reference after the lock is released; if the caller mutates the list outside the lock, the invariant is no longer protected.

Return an appropriate snapshot, a sufficiently safe immutable view, or build encapsulated operations under the lock rather than exposing internal mutable objects outward.

## 12. Read–write: fairness, starvation, and lock upgrades

### 12.1. Fairness policies

~~~java
ReentrantReadWriteLock nonFair = new ReentrantReadWriteLock();
ReentrantReadWriteLock fair = new ReentrantReadWriteLock(true);
~~~

- **Non-fair (default):** lock-granting order between readers and writers is unspecified; under continuous contention, some readers or writers may wait a long time.
- **Fair:** contending threads are served roughly in arrival order; on unlock, access may go to the longest-waiting writer or a group of readers that arrived ahead of waiting writers, depending on queue state.

Fairness can reduce starvation, yet does not guarantee peak speed or fair thread scheduling. Notably, `readLock().tryLock()` and `writeLock().tryLock()` **do not necessarily honor** the fairness setting when the lock is free; per the `ReentrantReadWriteLock` API, these untimed forms may barge and acquire immediately if possible.

### 12.2. Never upgrade a read lock to a write lock

~~~java
// Incorrect for ReentrantReadWriteLock:
read.lock();
try {
    write.lock(); // May block itself indefinitely (upgrade unsupported).
    try {
        modify();
    } finally {
        write.unlock();
    }
} finally {
    read.unlock();
}
~~~

To modify data after observing it under a read lock:

1. Release the read lock.
2. Acquire the write lock.
3. **Re-check the predicate/state** because another thread may have modified the data during the gap.
4. Modify only if the condition still holds.

~~~java
static void updateIfMissing(ReentrantReadWriteLock rw,
                            Map<String, String> map,
                            String key,
                            String value) {

    Lock readLock = rw.readLock();
    Lock writeLock = rw.writeLock();

    boolean missing;

    readLock.lock();
    try {
        missing = !map.containsKey(key);
    } finally {
        readLock.unlock();
    }

    if (!missing) {
        return;
    }

    writeLock.lock();
    try {
        if (!map.containsKey(key)) {
            map.put(key, value);
        }
    } finally {
        writeLock.unlock();
    }
}
~~~

This example assumes **every** access path to `map` obeys the same `rw`, and callers never mutate the map directly. Re-checking inside the write lock is mandatory to avoid *check-then-act* bugs.

### 12.3. Downgrading: from write lock to read lock

`ReentrantReadWriteLock` supports **downgrading**: a thread holding the write lock can acquire the read lock first, then release the write lock while retaining the read lock to observe the new state.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

static String writeThenRead(ReentrantReadWriteLock rw,
                            Map<String, String> map) {

    Lock read = rw.readLock();
    Lock write = rw.writeLock();

    write.lock();
    boolean readAcquired = false;
    try {
        map.put("state", "updated");
        read.lock(); // Same thread currently holding the write lock.
        readAcquired = true;
    } finally {
        write.unlock();
    }

    if (!readAcquired) {
        throw new IllegalStateException("Read lock not acquired");
    }

    try {
        return map.get("state");
    } finally {
        read.unlock();
    }
}
~~~

In practice, `read.lock()` inside the try block can make code harder to maintain if error paths are complex; the example focuses on illustrating the **write → read → unlock write → continue reading → unlock read** order. Here too, `map` must be uniformly protected by `rw` across all other access paths.

Use downgrading when you must transition from an update to a consistent read **without letting another writer slip in** between the two phases. If you only need the updated value immediately afterward, reading quickly while still holding the write lock before unlocking may be simpler.

## 13. Conditions on read/write locks

### 13.1. Condition is supported only by the write lock

With `ReentrantReadWriteLock`:

~~~java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();

Condition changed = rw.writeLock().newCondition(); // Valid.
~~~

The write lock supports `Condition` with behavior similar to conditions from `ReentrantLock`. When awaiting a `Condition`, the thread must hold the write lock per contract.

**The read lock does not support Condition:**

~~~java
// Throws UnsupportedOperationException when called:
Condition unsupported = rw.readLock().newCondition();
~~~

This is an official limitation of `ReentrantReadWriteLock.ReadLock`, not an accidental implementation quirk.

### 13.2. When is a write-lock Condition needed?

If shared state is updated only under the write lock and an operation must wait on a predicate modified by a writer, a condition bound to the write lock can fit.

However, do not combine read/write locks and conditions just because both exist in one API. For simple producer–consumer flows, `BlockingQueue` or a `ReentrantLock` with two `Condition` instances is usually easier to understand.

## 14. Comparison with StampedLock and virtual threads

### 14.1. StampedLock is not a drop-in replacement

Current `StampedLock` supports write locks, read locks, and optimistic reads using stamps. However, **it is not reentrant** the way `ReentrantReadWriteLock` is, and optimistic reads require stamp validation and tolerating transiently inconsistent reads.

~~~java
import java.util.concurrent.locks.StampedLock;

final class Coordinate {
    private final StampedLock lock = new StampedLock();
    private double x;
    private double y;

    double squaredDistance() {
        long stamp = lock.tryOptimisticRead();
        double localX = x;
        double localY = y;

        if (!lock.validate(stamp)) {
            stamp = lock.readLock();
            try {
                localX = x;
                localY = y;
            } finally {
                lock.unlockRead(stamp);
            }
        }

        return localX * localX + localY * localY;
    }

    void move(double dx, double dy) {
        long stamp = lock.writeLock();
        try {
            x += dx;
            y += dy;
        } finally {
            lock.unlockWrite(stamp);
        }
    }
}
~~~

This example only reads two primitive fields in the optimistic section before verifying with `validate`. Never mechanically apply the same pattern to object-tree traversal, mutable collections, or complex invariants: data read inside an optimistic section may be momentarily inconsistent and must not be used in a way that fails before validation.

`StampedLock` can help certain read-heavy workloads, but adds complexity in verification and stamp management. If you need reentrancy or `Condition`, `ReentrantReadWriteLock` is a better fit.

### 14.2. Do virtual threads change Lock rules?

`Thread.ofVirtual()` has been a stable API since Java 21 and continues working in Java 27. Virtual threads use `ReentrantLock` and `Condition` with the same ownership, interruption, and memory synchronization rules by contract.

Do not mechanically repeat warnings from older JVM eras claiming "every `synchronized` will pin virtual threads on blocking": monitor mechanics related to virtual threads have been improved in newer JDKs. Check the specific runtime documentation before deciding to convert all `synchronized` blocks to `ReentrantLock` solely for virtual threads.

Virtual threads also do **not** make data races vanish. You must reduce contention and protect invariants identically to platform threads.

## 15. Common mistakes with Lock and Condition

| Mistake | Consequence | Resolution |
|---|---|---|
| Omitting `finally` after `lock()` | Exceptions can leave the lock held forever | Always unlock in `finally` |
| Calling `unlock` when `tryLock` returned `false` | `IllegalMonitorStateException` or broken state | Only unlock after a successful acquisition |
| Acquiring two locks in inconsistent order | Deadlock | Standardize lock ordering or use bounded timeouts/cancellation |
| Holding a lock while performing slow I/O | Increases contention and latency | Keep critical sections short; move I/O out while preserving invariants |
| Using `await()` inside an `if` | Spurious wakeups or contention breaks the predicate | Wait inside a `while` loop |
| Calling `await`/`signal` outside the lock | Violates the condition protocol | Hold the matching lock during operations |
| Assuming `signal()` immediately transfers the lock | Wrong assumptions about execution order | Signaled thread must re-acquire the lock |
| Assuming `Condition` remembers signals itself | Lost notifications if predicate is unmanaged | Maintain explicit state under the lock |
| Using `readLock` to mutate a `HashMap` | Multiple readers can write concurrently | Write under the write lock |
| Holding read lock and calling `writeLock().lock()` | Upgrade unsupported; can self-deadlock | Release read, acquire write, re-check |
| Calling `readLock().newCondition()` | `UnsupportedOperationException` | Only use write-lock Condition or switch structures |
| Assuming `fair=true` guarantees strict order | Scheduler and untimed `tryLock` break assumptions | Never rely on fairness for algorithm correctness |
| Using `getQueueLength` as a correctness guard | Only a transient estimate | Rely on state protected under the lock |
| Exposing mutable objects after unlocking | Caller can mutate unsynchronized state | Return snapshots or immutable values |
| Assuming read/write locks are always faster than mutexes | Overhead may outweigh benefits | Benchmark by read/write ratio and contention |
| Using `StampedLock` as a reentrant lock | Self-deadlock or invalid stamps | Use only when understanding non-reentrant semantics |

## 16. Synchronization design checklist

Before introducing a class using `ReentrantLock`/`Condition`/`ReentrantReadWriteLock` into a system:

1. **Invariant:** what is the shared data, and which fields must be updated/read as one unit?
2. **Ownership:** which lock protects each field? Can any caller hold a mutable reference and mutate outside the lock?
3. **Acquisition:** do you need indefinite waiting, interruptible waiting, immediate try, or a timeout?
4. **Release:** do all success, exception, return, and timeout paths unlock the exact number of acquisitions?
5. **Ordering:** when using multiple locks, is there a consistent order to prevent deadlock?
6. **Predicate:** if using Condition, what state is awaited and is it updated under the same lock?
7. **Wait loop:** is `while` used around `await`, re-checking after wakeup?
8. **Signalling:** which state changes require `signal` vs. `signalAll`, and is the right condition queue notified?
9. **Cancellation:** are interruption and timeouts propagated/handled properly rather than swallowed?
10. **Fairness:** is it needed, and has its impact on throughput/long waits been measured?
11. **Read/write:** do read locks only read and write locks mutate, avoiding direct upgrades?
12. **Public API:** are proper snapshots returned instead of mutable state after unlocking?
13. **Alternatives:** would `AtomicLong`, `BlockingQueue`, `ConcurrentHashMap`, or `synchronized` be simpler?
14. **Testing:** are contention, predicate-recheck spurious wakeups, interruption, timeouts, snapshots, and deadlocks tested?
15. **Observability:** are contention metrics used strictly for observation rather than replacing lock protocols?

## 17. Self-check questions

1. Why is `value++` unsafe even though `value` has type `int`?
2. Why must both `increment()` and `get()` in `SafeCounter` follow the same lock?
3. What does it mean for `ReentrantLock` to be reentrant—how many times can one thread hold it, and what is required before another thread can acquire it?
4. Why is `lock.lock()` placed before `try` and `unlock` inside `finally`?
5. How does `lockInterruptibly()` differ from `lock()` regarding cancellation?
6. How do `tryLock()` and `tryLock(timeout, unit)` differ regarding waiting and interruption?
7. Does a fair lock guarantee a thread will never be starved by the scheduler?
8. Why must `Condition.await()` release the lock while waiting?
9. Why is a single `signal()` not enough to omit the `while` loop?
10. How many `ReentrantLock` instances are attached to `notFull` and `notEmpty` in the bounded buffer?
11. If the producer is canceled while the consumer is waiting indefinitely, what protocol is missing from `LockConditionDemo`?
12. Why can two threads run `find` together under a read lock, yet cannot run `put` together under a write lock?
13. Why must you not hold a read lock and call write lock to upgrade?
14. How does downgrading from a write lock to a read lock differ from upgrading from read to write?
15. Is `ReentrantReadWriteLock.readLock().newCondition()` supported?
16. When is `ConcurrentHashMap` or `BlockingQueue` a better choice than writing locks manually?
17. Why cannot `StampedLock` be used as a direct equivalent to `ReentrantReadWriteLock`?
18. Do virtual-thread improvements alter data-race rules or the requirement to unlock properly?

## 18. Official references for Java SE 27

- [Java SE 27 API — Lock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/Lock.html): lock API, interruptible/timed acquisition, and memory synchronization.
- [Java SE 27 API — ReentrantLock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): reentrancy, fair/non-fair, `lockInterruptibly`, `tryLock`, `newCondition`, and ownership management.
- [Java SE 27 API — Condition](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/Condition.html): `await`, `signal`, `signalAll`, spurious wakeups, and loop-based predicate checks.
- [Java SE 27 API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): read/write locking, fairness, downgrading, no direct upgrade, and Condition support.
- [Java SE 27 API — ReentrantReadWriteLock.ReadLock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.ReadLock.html): read-lock methods and unsupported `newCondition`.
- [Java SE 27 API — StampedLock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): optimistic reads, stamp validation, and non-reentrant semantics.
- [Java SE 27 API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): built-in bounded blocking queue as an alternative to hand-built buffers.
- [Java SE 27 API — BlockingQueue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/BlockingQueue.html): put/take contract, capacity bounds, and element waiting.
- [Java Language Specification, Java SE 27 — Chapter 17: Threads and Locks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html): data races, synchronization actions, and happens-before.
- [JLS Java SE 27 — §17.4.5 Happens-before Order](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.4.5): foundation for visibility and ordering between threads.
