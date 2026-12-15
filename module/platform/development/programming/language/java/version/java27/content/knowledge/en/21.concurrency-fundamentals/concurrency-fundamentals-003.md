# Synchronized, Monitors, and Protecting Shared Invariants

> **Scope:** Java 27 — **Concurrency Fundamentals** chapter. This lesson explains intrinsic monitors, the `synchronized` keyword, the Java Memory Model, the *happens-before* relationship, and how to preserve **shared-state invariants** when accessed by multiple threads. Examples use current Java syntax and APIs, requiring no preview features. In particular, outdated recommendations about virtual-thread pinning are clearly distinguished for Java 27.

## 1. The problem: multiple threads mutating shared state

Suppose a counter is updated by multiple threads:

~~~java
public final class UnsafeCounter {
    private int value;

    public void increment() {
        value++;
    }

    public int get() {
        return value;
    }
}
~~~

`value++` is **not an atomic operation**. Logically, it consists of reading the current value, adding 1, and writing it back. Two threads can both read 10, both compute 11, and both write 11. One increment is lost even though both called `increment()`.

~~~text
Initially value = 10

Thread A                 Thread B
   |                        |
read 10                  read 10
compute 11               compute 11
write 11                 write 11
   |                        |
           value = 11
  (should be 12 after two increments)
~~~

This is a **lost update**, a form of race condition. Counters are not the only thing at risk: an account must always maintain a non-negative balance; an inventory must uphold `0 <= reserved <= total`; a collection must keep its internal structure consistent.

Two separate yet related problems need solving:

1. **Mutual exclusion:** preventing threads from concurrently executing a sequence of actions that must be atomic.
2. **Memory visibility / ordering:** ensuring one thread can properly observe values published by another thread under valid synchronization relationships.

`synchronized` provides both when all relevant accesses follow the same locking strategy.

## 2. What are monitors and intrinsic locks?

According to the Java Language Specification, **every object in Java has an associated monitor**. A thread can attempt to acquire the *lock* of that monitor to enter a `synchronized` region.

- At any given time, only **one thread** can own a specific object's monitor.
- If another thread tries to enter a region using **the same monitor** while the lock is held, it must wait.
- If two `synchronized` regions use **two different lock objects**, they do not block each other simply by appearing in the same program.
- Upon leaving a `synchronized` region, whether normally or by throwing an exception, the lock is released automatically.
- Intrinsic monitors are **reentrant**: a thread currently owning a monitor can re-acquire that same monitor in nested calls.

Example:

~~~java
public final class SafeCounter {
    private final Object lock = new Object();
    private int value;

    public void increment() {
        synchronized (lock) {
            value++;
        }
    }

    public int get() {
        synchronized (lock) {
            return value;
        }
    }
}
~~~

`lock` is a dedicated object serving solely for synchronization. Both methods must use **the same lock** so that reads and writes of `value` form a synchronization relationship. Locking only on writes while reading directly without locking or an appropriate memory-ordering mechanism fails to uphold the thread-safety contract.

### 2.1. Illustrating monitor ownership

~~~text
             Monitor of object "lock"
            ┌────────────────────────┐
Thread A ──▶│ enter synchronized(lock)│──▶ holds lock
            │    critical section    │
            └────────────────────────┘
                        ▲
                        │ must wait
Thread B ───────────────┘

When A exits synchronized(lock):
  unlock → another thread can acquire the lock
  (no guarantee that B is always chosen first)
~~~

There is no default rule guaranteeing FIFO order or *fairness* when multiple threads wait on a monitor. You should not rely on a specific ordering observed from a single test run.

### 2.2. Null cannot be a monitor

The lock expression in `synchronized(expression)` must evaluate to a **non-null object reference**. If it is null, the program throws `NullPointerException` before entering the critical section:

~~~java
Object lock = null;
// synchronized (lock) { } // NullPointerException at runtime
~~~

Therefore, when you need a private lock, use:

~~~java
private final Object lock = new Object();
~~~

Do not replace this field with a reference that can be reassigned during the object's lifetime.

## 3. Two common forms of synchronized

### 3.1. Synchronized statement

The block form uses the monitor of a specific object:

~~~java
private final Object lock = new Object();
private int value;

public void add(int amount) {
    synchronized (lock) {
        value += amount;
    }
}
~~~

The block only protects statements inside it. For state spanning multiple fields, the lock must be held across **the entire check and all related updates**; you cannot lock only the final write line.

### 3.2. Instance synchronized method

~~~java
public final class MethodCounter {
    private int count;

    public synchronized void increment() {
        count++;
    }

    public synchronized int get() {
        return count;
    }
}
~~~

`synchronized` on an **instance method** uses the monitor of `this`. In terms of locking semantics, it is equivalent to:

~~~java
public void increment() {
    synchronized (this) {
        count++;
    }
}
~~~

However, using `this` as a monitor means any code holding a reference to the instance can also lock on `synchronized(instance)`. This can create unexpected coupling or deadlocks. For libraries or objects with complex state, a `private final Object lock` often keeps lock ownership clearer.

### 3.3. Static synchronized method

~~~java
public final class GlobalCounter {
    private static int count;

    public static synchronized void increment() {
        count++;
    }

    public static synchronized int get() {
        return count;
    }
}
~~~

`static synchronized` uses the monitor of the corresponding **Class object**, meaning in locking terms it is equivalent to:

~~~java
synchronized (GlobalCounter.class) {
    // operations on static state of GlobalCounter
}
~~~

**Do not confuse the two monitors:**

- `instance.synchronizedMethod()` uses `instance`.
- `GlobalCounter.staticSynchronizedMethod()` uses `GlobalCounter.class`.
- Two distinct instances have **two distinct monitors**.
- An instance monitor and a Class monitor are also **distinct**.

Do not use an instance lock to protect a static field shared across all instances, unless an additional design genuinely ensures all accesses use the same lock.

## 4. Atomicity, visibility, and happens-before

### 4.1. What does mutual exclusion solve?

While one thread holds the monitor `lock`, no other thread can concurrently enter any block/method attempting to acquire **that same monitor**. This makes the sequence of statements inside the block behave as a single operation **uninterrupted by other threads following the same lock**.

Example:

~~~java
public void increment() {
    synchronized (lock) {
        value = Math.addExact(value, 1);
    }
}
~~~

`Math.addExact` also detects integer overflow instead of silently wrapping around. Locking and overflow checking solve **two different bugs**: synchronization protects concurrent access, while `addExact` protects the numeric representation range.

### 4.2. What does visibility solve?

A thread can run on a different CPU/core, and the compiler/JIT/hardware may optimize memory operations within the bounds of the Java Memory Model. Therefore, you must not assume that reading an ordinary field from another thread will immediately see the latest write without a proper synchronization relationship.

Core rule:

> An **unlock action on monitor M** *happens-before* every subsequent **lock action on monitor M** in synchronization order.

Consequence: operations that occurred in thread A before releasing the lock are guaranteed by the happens-before relationship to be observable by thread B after B acquires that same monitor.

~~~text
Thread A                         Thread B
    synchronized(lock) {            synchronized(lock) {
        x = 42;                         int seen = x;
    }                                  // sees matching write if A
     unlock(lock)                         // unlocked before B locked
          |                         }
          | happens-before
          └──────────────────────────▶ lock(lock)
~~~

The "**same monitor**" condition is essential. Locking object A to write and locking object B to read does not establish this edge merely because the variable name is `x` in both places.

### 4.3. Not every read is automatically protected

Buggy example:

~~~java
final class IncompleteCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    int get() {
        return value; // not synchronized, has a data race
    }
}
~~~

Simple fix:

~~~java
synchronized int get() {
    return value;
}
~~~

Some APIs can use `volatile` or atomics instead of locks where the model fits, but **do not mix mechanisms undisciplinedly** for the same invariant. Document clearly which lock protects which fields.

### 4.4. Thread.start and join also carry memory guarantees

The JLS further specifies:

- Actions before `thread.start()` *happen-before* actions inside the started thread.
- Actions inside a thread *happen-before* another thread detecting its termination via a successful `join()`.

Therefore, a single-threaded demo that initializes state, starts a worker, and joins may observe the right result thanks to `start/join`; this **does not prove** that shared variables updated concurrently are safe while multiple workers are actively running.

## 5. Protecting invariants: locks must cover both checks and updates

An **invariant** is a condition that must hold whenever state is observed at published boundaries. For an inventory:

`total >= 0`, `reserved >= 0`, `reserved <= total`.

A mistake is checking the condition outside the lock and locking only the write:

~~~java
// WRONG CODE: illustrates a race condition, do not use in real programs.
// if (requested <= total - reserved) {
//     synchronized (lock) {
//         reserved += requested;
//     }
// }
~~~

Two threads could both read the remaining quantity, both pass the check, and both add to `reserved`, making it exceed `total`.

### 5.1. An implementation protecting the full invariant

~~~java
public final class Inventory {
    private final Object lock = new Object();
    private int total;
    private int reserved;

    public Inventory(int initialTotal) {
        if (initialTotal < 0) {
            throw new IllegalArgumentException("Negative initial stock");
        }
        total = initialTotal;
    }

    public boolean reserve(int quantity) {
        requirePositive(quantity);

        synchronized (lock) {
            int available = total - reserved;
            if (quantity > available) {
                return false;
            }

            reserved = Math.addExact(reserved, quantity);
            return true;
        }
    }

    public void release(int quantity) {
        requirePositive(quantity);

        synchronized (lock) {
            if (quantity > reserved) {
                throw new IllegalArgumentException("Not reserved");
            }
            reserved -= quantity;
        }
    }

    public void restock(int quantity) {
        requirePositive(quantity);

        synchronized (lock) {
            total = Math.addExact(total, quantity);
        }
    }

    public Snapshot snapshot() {
        synchronized (lock) {
            return new Snapshot(total, reserved);
        }
    }

    private static void requirePositive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public record Snapshot(int total, int reserved) {
        public int available() {
            return total - reserved;
        }
    }
}
~~~

Usage example:

~~~java
Inventory inventory = new Inventory(10);

System.out.println(inventory.reserve(7));       // true
System.out.println(inventory.reserve(4));       // false
System.out.println(inventory.snapshot().available()); // 3
inventory.release(2);
System.out.println(inventory.snapshot().available()); // 5
~~~

**Why is this concurrently correct?**

1. Both `total` and `reserved` are `private`, exposing no mutable reference directly.
2. Every read/write **after initialization** on both fields occurs while holding **the same lock**.
3. `reserve()` checks available stock and updates `reserved` in **a single critical section**.
4. `restock()` checks overflow with `Math.addExact` before assigning the field; if an exception is thrown, the old value is preserved.
5. `snapshot()` reads `total` and `reserved` under the same lock and returns a record containing only primitives, giving the caller a consistent snapshot.

This example only manages state **within a single JVM**. It does not automatically provide transactions across databases, multiple processes, or multiple machines. Across multiple application instances, transactions/constraints/locking at the shared external data store are required.

### 5.2. Two separate getters do not form an atomic snapshot

Suppose an API exposes two methods:

~~~java
public int total() {
    synchronized (lock) {
        return total;
    }
}

public int reserved() {
    synchronized (lock) {
        return reserved;
    }
}
~~~

Each method **individually** is thread-safe, yet a caller may read `total()` at time T1 and `reserved()` at T2 while another thread updated state in between. The two values may come from **two different states**.

If business logic requires a consistent `total - reserved`, use `snapshot().available()` or a method computing the result under a single lock acquisition. **Per-method thread safety does not imply every combination of methods is atomic.**

### 5.3. Shared invariants spanning multiple objects

If an invariant spans two objects, locking each object separately at different times may be insufficient. For example, transferring money from account A to B requires an operation that **debits A and credits B** together or fails together. You need a locking strategy covering all involved state, or a storage-layer transaction if the data is managed outside the JVM.

## 6. Choosing the right lock object and locking scope

Common recommendation for classes managing their own state:

~~~java
public final class Settings {
    private final Object lock = new Object();
    private String mode = "normal";

    public String mode() {
        synchronized (lock) {
            return mode;
        }
    }

    public void setMode(String next) {
        java.util.Objects.requireNonNull(next, "next");
        synchronized (lock) {
            mode = next;
        }
    }
}
~~~

**Advantages of a private final lock:**

- Prevents callers from easily locking on the same monitor from outside.
- Does not depend on the identity of a `String`, boxed number wrapper, record, or value-based object.
- Eliminates any risk of the lock reference being reassigned between uses.
- Clearly documents "which monitor protects which state" inside the class.

### 6.1. Avoid locking on caller-owned objects

Avoid:

~~~java
// Do not use as a private instance lock:
synchronized (incomingRequest) { ... }
synchronized ("shared-key") { ... }
synchronized (Integer.valueOf(42)) { ... }
~~~

Reasons:

- Callers may use `incomingRequest` as a lock elsewhere.
- String literals are typically interned, so unrelated code may end up sharing **the exact same object**.
- Certain wrappers/value-based objects are unsuitable as monitors; compilers/JVMs may warn when value-based types are used for synchronization.
- When locks can be used by unintended code, risks of deadlock and unexpected contention increase.

Do not lock on `this` in library classes where external code has access to the object if you want to **completely encapsulate the synchronization mechanism**. A `synchronized method` remains a valid choice for small classes with clear contracts; this is an encapsulation trade-off, not a deprecated API.

### 6.2. Only hold locks around genuinely shared state

~~~java
public String report() {
    Snapshot data;
    synchronized (lock) {
        data = new Snapshot(total, reserved);
    }

    // Format outside the lock: no need to hold the monitor while building strings.
    return "total=" + data.total()
            + ", available=" + data.available();
}
~~~

`Snapshot` is the immutable record shown in the `Inventory` example. The goal is to copy state quickly and then perform time-consuming work outside the critical section.

Avoid holding a monitor while:

- Making network, database, file I/O, or potentially long-blocking API calls.
- Invoking caller-supplied callbacks that you do not control.
- Waiting for another task/thread to finish when that task may need the very lock currently held.
- Performing heavy computations that do not depend on shared mutable state.

Coarse locking can be simpler and more accurate initially. Narrow lock scope only after proving invariants remain protected, rather than optimizing prematurely and introducing race conditions.

## 7. Reentrancy: a thread can re-enter the same monitor

Intrinsic monitors are **reentrant**. When a thread already holds a monitor, it can invoke another method or block using the same monitor; the JVM tracks the matching lock/unlock count.

~~~java
public final class ReentrantCounter {
    private int count;

    public synchronized void addTwo() {
        increment();
        increment();
    }

    public synchronized void increment() {
        count++;
    }

    public synchronized int get() {
        return count;
    }
}
~~~

`addTwo()` holds the monitor on `this` and calls `increment()`, which also requires the same monitor. The thread **does not deadlock with itself** because intrinsic locks allow reentrancy.

Reentrancy does **not** mean all callbacks or mutual inheritance calls are safe: invoking methods can still cause infinite recursion, call external code that alters invariants, or create circular waits across **other monitors**.

### 7.1. Releasing the lock upon exiting a block

~~~java
synchronized (lock) {
    if (badInput) {
        throw new IllegalArgumentException("Invalid");
    }
    updateState();
}
// Java releases the lock even if the block exits via an exception.
~~~

Unlike `Lock.lock()` in `java.util.concurrent.locks`, intrinsic `synchronized` **does not require manual `unlock()` calls**. Writing a separate `try/finally` just to release a monitor is unnecessary.

## 8. Comparing synchronized, volatile, and AtomicInteger

These three tools all relate to concurrency but are not interchangeable:

| Mechanism | Visibility/Order | Guarantees Atomic Read-Modify-Write | Protects Multi-Field Invariants |
| --- | --- | --- | --- |
| `synchronized` using same monitor | Yes | Yes, for operations inside the critical section | Yes, if all relevant accesses follow the lock |
| `volatile` field | Carries volatile memory-ordering relationships | No for `count++` | Does not automatically protect multiple fields |
| `AtomicInteger`, `AtomicLong` | Carries memory semantics per API | Yes for `incrementAndGet`, `compareAndSet`, etc. | Does not automatically turn multi-field combinations into transactions |
| `ReentrantLock` | Yes, per Lock contract | Yes within the critical section | Yes, when used consistently with the same lock |

### 8.1. Volatile fits an independent status flag

~~~java
public final class StopSignal {
    private volatile boolean stopRequested;

    public void requestStop() {
        stopRequested = true;
    }

    public boolean isStopRequested() {
        return stopRequested;
    }
}
~~~

`volatile` fits when the unit of state is **a single flag** and reads/writes require clear visibility. However:

~~~java
private volatile int count;

// count++ is still not atomic:
// count++;
~~~

`volatile` does not merge the three steps of read–add–write into one atomic operation.

### 8.2. AtomicInteger for an independent counter

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int increment() {
        return count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
~~~

This is a simple choice when state is just an independent counter without multi-field invariants. Other atomic utilities have their own contracts: for example, `LongAdder` helps with high-contention counters, though `sum()` is **not an atomic snapshot** while updates are still occurring.

### 8.3. Why not use two atomics for a shared invariant?

~~~java
// Two atomic fields do not automatically protect the invariant reserved <= total.
AtomicInteger total = new AtomicInteger(10);
AtomicInteger reserved = new AtomicInteger(0);
~~~

If logic reads `total.get()`, compares, and then calls `reserved.addAndGet(...)`, threads can still see mismatched snapshots and approve too many requests.

You could build immutable state and use an `AtomicReference<State>` with a CAS loop, though the design becomes more complex. For state spanning multiple fields, **a private monitor and a proper critical section** are often easier to prove correct.

## 9. wait, notify, and notifyAll: condition coordination

Intrinsic monitors provide more than mutual exclusion. Every object also has a **wait set** supporting `Object.wait()`, `notify()`, and `notifyAll()`.

These three methods still exist in Java 27 and should be understood to read existing code or write low-level coordination. However, for queues, signals, and complex synchronization in new applications, generally prefer well-specified abstractions in `java.util.concurrent` such as `BlockingQueue`, `CountDownLatch`, or `Condition`.

| Operation | Important Behavior |
| --- | --- |
| `lock.wait()` | Thread must currently own `lock`'s monitor; temporarily releases monitor to wait, and must re-acquire it before returning |
| `lock.notify()` | Wakes one thread in the wait set; makes no guarantee which thread is chosen |
| `lock.notifyAll()` | Wakes all threads waiting on that monitor; they must contend to re-acquire the lock |
| `Thread.sleep(...)` | Pauses the thread but **does not release monitors** the thread holds |

`wait`, `notify`, and `notifyAll` must be called while the thread **owns the monitor of the receiver object**. Otherwise, `IllegalMonitorStateException` is thrown.

### 9.1. Use a while loop to check the condition

Do not write:

~~~java
// Do not use a single-check if statement:
// synchronized (lock) {
//     if (!ready) {
//         lock.wait();
//     }
//     consume();
// }
~~~

Java permits **spurious wakeups**, and the condition may have been altered by another thread before the waiting thread re-acquires the lock. Use `while`:

~~~java
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }

    consume();
}
~~~

All reads and writes of `ready` and the state `consume()` depends on must follow the same monitor, or an equivalent clearly proven synchronization contract.

### 9.2. Complete example: single-slot box

~~~java
import java.util.Objects;

public final class OneSlot<E> {
    private final Object lock = new Object();
    private E item;
    private boolean occupied;

    public void put(E value) throws InterruptedException {
        Objects.requireNonNull(value, "value");

        synchronized (lock) {
            while (occupied) {
                lock.wait();
            }

            item = value;
            occupied = true;
            lock.notifyAll();
        }
    }

    public E take() throws InterruptedException {
        synchronized (lock) {
            while (!occupied) {
                lock.wait();
            }

            E value = item;
            item = null;
            occupied = false;
            lock.notifyAll();
            return value;
        }
    }
}
~~~

Class invariant: `occupied == true` means an item is present, and no thread may insert a second item before the previous one is taken. Both methods mutate `item` and `occupied` under the same monitor.

Sequence:

1. `take()` finds an empty box → calls `wait()`, **releasing the monitor** for the producer.
2. Producer calls `put()`, updates both fields, calls `notifyAll()`, and exits the synchronized block.
3. Consumer is woken up, but **must re-acquire the monitor** before continuing.
4. Consumer re-checks the condition in the `while` loop and takes the item only when the condition holds.

`notifyAll()` **does not release the monitor immediately**. It wakes waiting threads; a thread can proceed only once it acquires the monitor. `InterruptedException` in the example is propagated to the caller, not swallowed.

In production code, if the requirement is simply a bounded queue, consider:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(1);
queue.put("task");
String task = queue.take();
~~~

`BlockingQueue` has built-in contracts for capacity, blocking, interruption, and thread safety; avoid maintaining manual `wait/notifyAll` unless a genuinely different abstraction is needed.

### 9.3. Avoid confusing sleep with wait

~~~java
synchronized (lock) {
    Thread.sleep(100);
}
~~~

During `sleep`, the thread **continues holding** monitor `lock`. The code above can force other threads to wait unnecessarily. If you need to wait on a condition, use an appropriate coordination primitive instead of sleeping while holding a monitor.

## 10. Deadlock: right locks, wrong order

**Deadlock** occurs when threads wait on one another in a cycle such that no thread can release the required resource.

Unsafe scenario example:

~~~text
Thread A: lock(accountA) → waits for accountB
Thread B: lock(accountB) → waits for accountA

                 accountA    accountB
                    ▲           ▲
                    │           │
                Thread A ─▶ Thread B
                    ▲           │
                    └───────────┘
                   deadlock cycle
~~~

Risky code snippet (illustrative only; **do not run** as a test):

~~~java
// Thread A may hold a and then wait for b.
// synchronized (a) {
//     synchronized (b) {
//         doWork();
//     }
// }

// Thread B may hold b and then wait for a.
// synchronized (b) {
//     synchronized (a) {
//         doWork();
//     }
// }
~~~

There is no guarantee that the Java runtime will automatically detect and abort a deadlock. Important preventive measures include **establishing a consistent lock ordering**, avoiding holding locks while waiting for work that might need those same locks, and minimizing the number of monitors held simultaneously.

### 10.1. Money transfer example with stable lock ordering

Assuming account IDs are **unique and immutable** in the system, the ID can determine lock order:

~~~java
import java.util.Objects;

public final class Account {
    private final long id;
    private final Object lock = new Object();
    private long balance;

    public Account(long id, long openingBalance) {
        if (id <= 0 || openingBalance < 0) {
            throw new IllegalArgumentException("Invalid account");
        }
        this.id = id;
        this.balance = openingBalance;
    }

    public long balance() {
        synchronized (lock) {
            return balance;
        }
    }

    public static void transfer(
            Account from, Account to, long amount) {

        Objects.requireNonNull(from, "from");
        Objects.requireNonNull(to, "to");

        if (amount <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        if (from == to) {
            return;
        }
        if (from.id == to.id) {
            throw new IllegalArgumentException(
                    "Account IDs must be unique");
        }

        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        synchronized (first.lock) {
            synchronized (second.lock) {
                if (from.balance < amount) {
                    throw new IllegalArgumentException(
                            "Insufficient balance");
                }

                // Compute first; avoid partial update on overflow.
                long credited = Math.addExact(to.balance, amount);
                from.balance -= amount;
                to.balance = credited;
            }
        }
    }
}
~~~

Example:

~~~java
Account a = new Account(1L, 1_000L);
Account b = new Account(2L, 500L);

Account.transfer(a, b, 200L);

System.out.println(a.balance()); // 800
System.out.println(b.balance()); // 700
~~~

**Conditions for safe reasoning:**

- IDs are unique across instances that may participate in the same transaction; this is a **precondition of the model**, not automatically enforced JVM-wide by the constructor.
- Every path modifying `balance` must follow the same private lock, with no hidden mutators writing outside the lock.
- Every operation needing to lock two accounts must use **the same ID-ordering rule**; another method locking in the opposite order can reintroduce deadlock.
- Addition to the destination is checked **before** modifying both fields. On overflow, the in-memory transaction is not half-updated.
- This is **in-memory atomicity within one JVM**; it does not replace database transactions, durability, auditing, or cross-process coordination.

If the application lacks unique, stable IDs, choose another locking strategy (such as ordering managed by an object-ownership layer or a shared transaction lock). Do not use `System.identityHashCode` as a unique sort key assuming collisions are impossible.

### 10.2. Do not invoke third parties while holding multiple locks

~~~java
// Risky:
// synchronized (accountLock) {
//     paymentGateway.charge(...); // network may be slow, time out, or call back
// }
~~~

Calling external services while holding a monitor makes lock duration unpredictable and raises deadlock risk if callbacks occur. Yet you must also not arbitrarily **move invariant checks/updates outside the lock** merely to reduce wait times. Redesign the workflow with proper transactions, snapshots, idempotency, or reservation mechanisms.

## 11. Exceptions do not roll back updated state

The lock is automatically released when a synchronized block throws an exception; however, Java **does not automatically restore modified fields**.

Consistency bug:

~~~java
// Unsafe code if the subsequent step can fail:
// synchronized (lock) {
//     sourceBalance -= amount;
//     targetBalance = Math.addExact(targetBalance, amount);
// }
~~~

If `Math.addExact` throws after deducting from the source, the transfer invariant is broken.

A better approach is computing new values before committing:

~~~java
synchronized (lock) {
    if (sourceBalance < amount) {
        throw new IllegalArgumentException("Insufficient balance");
    }

    long newTarget = Math.addExact(targetBalance, amount);
    long newSource = sourceBalance - amount;

    sourceBalance = newSource;
    targetBalance = newTarget;
}
~~~

This snippet assumes `lock`, `sourceBalance`, `targetBalance`, and `amount` are variables defined inside a class controlling **both** balances.

If multiple operations can throw exceptions after mutating state, design a rollback mechanism or ensure all potentially failing steps run before committing. **Mutual exclusion does not imply a transaction with rollback.**

## 12. Interruption, BLOCKED, and advanced locking alternatives

A thread can be blocked while waiting to acquire a `synchronized` monitor. Waiting to **acquire an intrinsic monitor** has no timeout API and cannot be immediately canceled via interruption the way `Lock.lockInterruptibly()` can.

| Need | Typically Suitable Tool |
| --- | --- |
| Protecting simple state with short critical sections | `synchronized` |
| Attempting to acquire a lock without waiting forever | `ReentrantLock.tryLock()` |
| Waiting for a lock with a timeout | `ReentrantLock.tryLock(timeout, unit)` |
| Waiting for a lock while responding to interruption | `ReentrantLock.lockInterruptibly()` |
| Multiple separate wait conditions on one lock | `Condition` on `ReentrantLock` |
| Read-heavy, write-light workloads where appropriate | `ReadWriteLock` or suitable concurrent structures |
| Tasks awaiting a completion signal | `CountDownLatch` |
| Producer/consumer queues | `BlockingQueue` |
| Concurrent shared maps | `ConcurrentHashMap` |

Example choosing `ReentrantLock`:

~~~java
import java.util.concurrent.locks.ReentrantLock;

public final class TimedResource {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public boolean tryIncrement() {
        if (!lock.tryLock()) {
            return false;
        }
        try {
            value++;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Unlike intrinsic monitors, when using `Lock` you must **ensure `unlock` is called in `finally`** after successfully acquiring the lock. Do not call `unlock()` if you do not actually own the lock.

`ReentrantLock` is not an "always better replacement" for `synchronized`. Use it when you need timeouts, interruptible acquisition, multiple conditions, or explicit lock control; for small critical sections, `synchronized` is often clearer and just as safe.

### 12.1. Waiting with wait can be interrupted

When a thread is executing `Object.wait()`, an interruption can cause it to throw `InterruptedException`. The thread must re-acquire the monitor per `wait` semantics before the exception is returned.

If the method declares `throws InterruptedException`, it is usually best to **propagate the exception**. If it cannot be propagated and the task is stopping:

~~~java
try {
    doInterruptibleWork();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

`doInterruptibleWork()` represents an interruptible task. Restoring the interrupt flag lets callers/orchestrators observe the cancellation request. Do not catch and ignore `InterruptedException` and keep waiting indefinitely unless that is an explicitly defined contract.

### 12.2. notify does not guarantee which thread is chosen or immediate execution

`notify()` may choose one thread from the wait set without guaranteeing which one. `notifyAll()` wakes all eligible threads, but they must still compete for the monitor and re-check the condition.

If an application needs fairness, timeouts, scheduling, or multiple independent wait queues, use concurrency utilities with appropriate contracts instead of relying on JVM notify ordering.

## 13. Virtual threads and synchronized in Java 27

**Important update:** JDK 21–23 documentation once warned that virtual threads could become **pinned to their carrier thread** when performing blocking operations inside `synchronized`. Starting in **JDK 24**, JEP 491 (*Synchronize Virtual Threads without Pinning*) changed the monitor implementation so virtual threads can block and unmount properly even while holding a synchronized monitor. Java 27 inherits this change.

Therefore, in Java 27 you should **not routinely advise migrating every synchronized block to ReentrantLock solely because of virtual-thread pinning**. That old recommendation no longer applies as-is.

However:

- `synchronized` remains a **mutual exclusion** mechanism with contention and deadlock potential.
- A lock held too long still forces **other threads to wait**; JEP 491 does not change this fact.
- Virtual threads still have other pinning cases, such as blocking within native/foreign-function frames.
- Performing heavy I/O inside a critical section can still reduce concurrency due to long lock hold times, even without pinning from `synchronized` itself.
- Virtual threads do not make mutable state thread-safe and do not make `value++` atomic.

An example updating a counter from multiple virtual threads still needs synchronization:

~~~java
SafeCounter counter = new SafeCounter();

try (var executor =
             java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    for (int i = 0; i < 1_000; i++) {
        executor.submit(counter::increment);
    }
}
// ExecutorService.close() waits for submitted tasks to finish.
System.out.println(counter.get()); // 1000 if every task completes normally
~~~

The snippet illustrates the idea, though when you need to verify tasks did not fail, keep the `Future` objects and call `get()` (full example in the testing section). `ExecutorService.close()` waits for tasks to finish; it does not mean exceptions from every task are automatically reported on the main thread.

## 14. Testing concurrency: passing once is not proof

Race conditions depend on execution scheduling and may not appear in a single run. Tests should spawn many tasks and **wait for all to finish** before asserting results.

### 14.1. Example test running many tasks on virtual threads

The code below uses `SafeCounter` from section 2:

~~~java
import java.util.ArrayList;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class CounterCheck {
    public static void main(String[] args) throws Exception {
        SafeCounter counter = new SafeCounter();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            var futures = new ArrayList<Future<?>>();

            for (int i = 0; i < 10_000; i++) {
                futures.add(executor.submit(counter::increment));
            }
            for (Future<?> task : futures) {
                task.get(); // verify task finished, propagate errors via Future
            }
        }

        if (counter.get() != 10_000) {
            throw new AssertionError("Lost increment: " + counter.get());
        }

        System.out.println("PASS: " + counter.get());
    }
}
~~~

This pattern ensures assertions run only after tasks complete. It is not a mathematical proof that the code is always correct; running tests repeatedly, stress testing, and reviewing lock discipline remain essential.

### 14.2. Testing multi-field invariants

For `Inventory`:

- Run multiple concurrent `reserve()` tasks against finite stock.
- Count how many return `true` and verify the total reserved does not exceed `total`.
- Concurrently call `snapshot()` and assert `0 <= reserved <= total` on every snapshot.
- Test negative inputs, 0, quantities exceeding stock, and `restock()` overflowing `int`.
- Test multiple threads calling `reserve()`/`release()` under well-defined business flows; do not issue invalid `release()` calls and misclassify the resulting exception as a data race.

A test can use `CountDownLatch` to start concurrently or `ExecutorService` to run many tasks. When a task throws an exception, capture it via `Future.get()` or an equivalent assertion mechanism rather than ignoring failures in background tasks.

### 14.3. Debugging with thread dumps and JFR

When suspecting deadlock or contention:

- Capture a **thread dump** with the appropriate JDK tool (e.g., `jcmd <pid> Thread.print`) to inspect `BLOCKED` threads and held monitors.
- Use **Java Flight Recorder (JFR)** when analyzing contention, block times, or production workloads.
- Inspect lock-order cycles and time spent in critical sections rather than only counting threads.
- Avoid excessive logging inside critical sections since logging itself can alter timing or introduce blocking.

When evaluating intermittent bugs, prioritize capturing stack traces, thread states, and specific lock statuses. **Never** treat "adding sleep so the test fails more reliably" as a concurrency fix.

## 15. What synchronized does not solve on its own

`synchronized` carries a strong contract, yet still has limits:

| Issue | Does Synchronized Solve It Automatically? | Appropriate Handling |
| --- | --- | --- |
| Lost updates on shared fields | Yes, if all updates use the same monitor | Keep check+update in one critical section |
| Cross-thread visibility | Yes, via happens-before on the same monitor | Read/write under the same lock discipline |
| Invariants spanning multiple fields | Yes, if the lock covers the entire state transition | Snapshots, state ownership, and atomic APIs |
| Arithmetic overflow/underflow | No | Range checks, `Math.*Exact` where appropriate |
| Rollback on exception midway through steps | No | Compute before committing or design transactions |
| Races across processes/JVMs | No | DB transactions, distributed coordination |
| Deadlocks across multiple monitors | No | Lock ordering, limiting lock nesting |
| Fairness among waiting threads | No guarantee | Use tools with fairness contracts if truly needed |
| Timeout while waiting to acquire monitor | No | `ReentrantLock.tryLock(timeout,...)` |
| Thread cancellation while waiting on monitor | Not like `lockInterruptibly()` | Choose interruptible locking or design task cancellation |
| I/O inside critical sections | Does not make I/O faster | Move slow work out; avoid holding locks long |
| Immutability of referenced objects | No | Defensive copies or immutable data |
| Safety when external callbacks mutate state | Not automatically guaranteed | Do not call untrusted callbacks under locks |

## 16. Publication, encapsulation, and protecting object graphs

Even when fields are `private`, an object can still leak state through a getter:

~~~java
public final class UnsafeRegistry {
    private final Object lock = new Object();
    private final java.util.List<String> names =
            new java.util.ArrayList<>();

    public java.util.List<String> names() {
        synchronized (lock) {
            return names; // DANGEROUS: leaks internal mutable list
        }
    }
}
~~~

Callers can call `registry.names().add("X")` **outside the lock**. When that happens, any invariant or collection structure protected by the monitor can be mutated without synchronization.

Fix:

~~~java
public java.util.List<String> snapshotNames() {
    synchronized (lock) {
        return java.util.List.copyOf(names);
    }
}
~~~

`List.copyOf` creates an unmodifiable list, decoupling its structure from the source list. Because `String` is immutable, this is a suitable snapshot. With mutable elements, a collection snapshot is only a **shallow copy**; consider deep copying or using immutable value objects.

### 16.1. Do not let this escape from constructors

Do not register `this` anywhere another thread could invoke it before the constructor finishes. Examples to avoid:

~~~java
// Anti-pattern inside constructor:
// SomeGlobalRegistry.register(this);
// workerThread.start();
~~~

When `this` escapes prematurely, another thread may observe a partially initialized object. Establish final state clearly inside the constructor and publish the object safely afterward. `final` fields carry special memory semantics when an object is properly constructed; however, **a final reference does not make a mutable child object immutable**.

### 16.2. Thread confinement and immutable state reduce locking needs

A better alternative to putting locks everywhere is **avoiding shared mutable state** when unnecessary:

- Request data belonging to a single task/thread can be processed without locks.
- Pass immutable records or snapshots between tasks.
- Use message passing/queues so a single exclusive owner updates state.
- Use `ConcurrentHashMap`, `BlockingQueue`, or other concurrent primitives when their contracts match.

This is a complementary design approach and does not negate the value of `synchronized`. When an object genuinely has a shared invariant, a consistently used private monitor remains a clear choice.

## 17. Common mistakes when using synchronized

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Synchronizing only the getter or only the setter | Data races/inconsistent views remain | All read/write paths of shared state use unified lock discipline |
| Using two different locks for the same invariant | Checks and updates get interleaved | Protect the full invariant with the same monitor |
| Assuming `volatile count++` is atomic | Lost updates | `synchronized` or `AtomicInteger.incrementAndGet` |
| Using `static synchronized` to protect arbitrary instance state | Lock does not match instance lock; wrong model | Choose the right monitor for the state's scope |
| Locking on String literals/boxed Integers | Unintended monitor sharing | Private final lock object |
| Returning a mutable field directly from a getter | Caller mutates state outside the monitor | Copy/snapshot/immutable representation |
| Locking single methods, then composing calls as a transaction | Snapshots can skew between calls | Single method executing the whole operation under one lock |
| Holding locks during network/DB calls or task waits | Contention, deadlock, latency | Shrink critical sections and design transactions |
| Reversing lock acquisition order across two code paths | Deadlock | Stable lock-ordering rules |
| Assuming exceptions roll back written values | Invariant left half-broken | Compute first then commit, or roll back explicitly |
| Calling `wait()` outside synchronized | `IllegalMonitorStateException` | Own the proper monitor before waiting |
| Using `if` instead of `while` when waiting on a condition | Spurious wakeups/condition changed | Check inside `while` |
| Thinking `notify()` releases the lock itself | Notified thread still cannot run immediately | Release lock by exiting synchronized |
| Using `sleep` to "wait for lock release" | Sleep does not release monitors | Appropriate wait conditions/BlockingQueue |
| Claiming Java 27 synchronized always pins virtual threads | Outdated recommendation | Reference JEP 491; still evaluate contention |
| Running once and concluding thread safety | Races may not appear in one test | Stress tests + review happens-before/invariants |

## 18. Checklist for designing and reviewing shared state

- [ ] Clearly identified which fields constitute shared invariants.
- [ ] Identified which threads can read and mutate shared state.
- [ ] Every invariant has a clear locking strategy or concurrency primitive.
- [ ] Both reads and writes within the contract use the appropriate monitor.
- [ ] Checks and updates are not split across two separate lock acquisitions when atomicity is required.
- [ ] Multi-field snapshots are captured under a single lock acquisition.
- [ ] Lock objects are `private final` when hiding the synchronization mechanism.
- [ ] No locking on String literals, boxed values, or caller-owned objects without reason.
- [ ] No internal mutable collections/arrays leaked through getters.
- [ ] Avoided callbacks, I/O, and external task waits inside critical sections where possible.
- [ ] When holding multiple locks, all code paths follow the same ordering rule.
- [ ] Checked for exceptions that could occur between multi-step updates.
- [ ] Distinguished `synchronized` from `volatile`, atomics, and `ReentrantLock`.
- [ ] Used `while` with `wait()` and handled interruption per contract.
- [ ] Not assuming fairness or interruptible acquisition from intrinsic monitors.
- [ ] Updated virtual-thread understanding per JDK 24+/JEP 491.
- [ ] Considered data managed outside the JVM (databases, distributed state), not just local locks.
- [ ] Tested sufficiently for contention, error paths, overflow, and concurrent snapshots.
- [ ] Able to explain correctness in terms of lock identity, mutual exclusion, and happens-before.

## 19. Official references

- [JLS Java SE 27 — §17.1 Synchronization](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.1) — monitors, lock/unlock, reentrancy, synchronized methods/blocks.
- [JLS Java SE 27 — §17.2 Wait Sets and Notification](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.2) — wait, notify, notifyAll, spurious wakeups, and interruption.
- [JLS Java SE 27 — §17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4) — data races, synchronization order, and happens-before.
- [JLS Java SE 27 — §14.19 synchronized statement](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.19) — entry/exit semantics of synchronized blocks.
- [JLS Java SE 27 — §8.4.3.6 synchronized methods](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.4.3.6) — instance monitors and Class monitors.
- [Java SE 27 API — Object](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html) — wait/notify, monitor ownership.
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html) — thread lifecycle, interruption, virtual threads.
- [Java SE 27 API — java.util.concurrent](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html) — memory-consistency properties and concurrency utilities.
- [Java SE 27 API — ReentrantLock](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — lockInterruptibly, tryLock, and lock policies.
- [Java SE 27 API — BlockingQueue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — producer/consumer coordination.
- [Java SE 27 API — AtomicInteger](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — atomic updates of a single variable.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor changes introduced in JDK 24.
- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — virtual-thread model, carrier scheduling, and remaining pinning cases.

**Conclusion:** `synchronized` protects shared invariants when threads use **the exact same monitor** across all check, read, and update steps. Alongside mutual exclusion, the Java Memory Model guarantees memory visibility via the *happens-before* relationship of unlock/lock. Choosing a clear lock identity, keeping critical sections properly scoped, never leaking mutable state, and controlling multi-lock ordering form the foundation for designing correct concurrent applications in Java 27.
