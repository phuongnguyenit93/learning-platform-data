# Monitor Lock happens-before Guarantees

## 1. Why Are Monitor Locks Related to Data Visibility?

In multithreaded Java, two threads may access the same object concurrently. One thread writes data, another reads data. If we rely solely on the order of statements in source code, we might assume the reading thread always sees the value the writing thread placed earlier. However, the compiler, JIT, and CPU are permitted to optimize execution order within the limits of the Java Memory Model (JMM). Without an appropriate synchronization relationship, a program can have a *data race* and the reading thread is not guaranteed to observe the expected state.

Since Java 5, the JMM explicitly defines the **happens-before** relationship to express memory ordering that can be relied upon. For monitor locks of the `synchronized` keyword, the central rule is:

> An *unlock* operation on monitor `m` *synchronizes-with* every subsequent *lock* operation on that same monitor `m`.

Combining this relationship with program order within each thread and transitivity, operations before releasing the lock can *happen-before* operations after another thread acquires the same lock. Consequently, data written before releasing the monitor will be visible after another thread acquires that monitor.

This is foundational knowledge of the `JAVA_VERSION_JAVA5` module and remains practical in modern Java. The `synchronized` keyword, monitors, JMM, `wait/notify`, and synchronization APIs remain supported; this lesson focuses on the current semantics rather than old assumptions like “flushing caches to RAM.”

After this lesson, you will be able to:

- Accurately state the rule for monitor unlock and subsequent lock on the same object.
- Derive `happens-before` from `synchronizes-with` using program order and transitivity.
- Distinguish locking on the same monitor from locking on two different objects.
- Explain the visibility, ordering, and atomicity provided by `synchronized`.
- Use monitors properly in synchronized blocks/methods and coordinate `wait/notifyAll`.
- Identify bugs such as unlocked reads, different locks, relying on `Thread.sleep()`, or inconsistent data modification.
- Distinguish monitors from `volatile`, `Lock`, and modern synchronization utilities.

## 2. Three Concepts to Distinguish: program order, synchronizes-with, and happens-before

The JMM uses ordering relationships to determine whether one operation is guaranteed to occur before another in terms of memory semantics.

| Relationship | Meaning | Scope |
| --- | --- | --- |
| **Program order** | Operations within the same thread have an order following the program's execution rules | Within one thread |
| **Synchronizes-with** | Certain synchronization operations create an ordering edge between threads | Across threads |
| **Happens-before (HB)** | An ordering relationship built from program order, synchronizes-with, and transitivity | Can span multiple threads and multiple operations |

The monitor rule creates a `synchronizes-with` edge:

~~~text
Thread A                         Thread B
--------                         --------
lock(m)
write shared state
unlock(m)  --------------------> lock(m)
                                  read shared state
                                  unlock(m)
~~~

The edge from `unlock(m)` to `lock(m)` is a direct synchronization relationship. Because write operations precede unlock in program order and read operations follow lock in program order, we have:

~~~text
write shared state
       |
       | program order
       v
unlock(m)
       |
       | synchronizes-with
       v
lock(m)
       |
       | program order
       v
read shared state

=> write shared state happens-before read shared state
~~~

This rule does not mean all operations across the entire system are arranged into a single global line. `Happens-before` is a **partial order relationship**: only operations connected by JMM rules carry the corresponding guarantees. Two operations without an HB relationship are not automatically ordered merely because a specific run observed them in a particular sequence.

## 3. Exact Monitor Rule: It Must Be the Same Object

The most important thing is **monitor identity**, meaning both threads must lock the same monitor object. Variable names do not determine the relationship; their references must point to the same object.

~~~java
private final Object lock = new Object();

// Thread A
synchronized (lock) {
    sharedValue = 42;
}

// Thread B
synchronized (lock) {
    System.out.println(sharedValue);
}
~~~

If A's write occurs inside the locked region and A exits the `synchronized` block, and B subsequently acquires the same `lock` and reads, the write happens-before the read. B is guaranteed to see the published value, provided no later ordered write overwrites that value.

Conversely, two separate lock objects do not create a monitor edge between them:

~~~java
private final Object writeLock = new Object();
private final Object readLock = new Object();

// Thread A
synchronized (writeLock) {
    sharedValue = 42;
}

// Thread B
synchronized (readLock) {
    System.out.println(sharedValue);
}
~~~

If `writeLock` and `readLock` are two different objects, an unlock on `writeLock` does not synchronize-with a lock on `readLock`. Both blocks have the `synchronized` keyword, yet **there is no monitor-based HB relationship between this write and this read**.

| Case | Monitor unlock → lock Relationship? |
| --- | --- |
| A unlocks `lock`, B later locks the exact same `lock` object | Yes |
| A unlocks `lockA`, B locks a different object `lockB` | No |
| A writes inside `synchronized(this)`, B reads inside a synchronized method on the same instance | Yes, because it is the same `this` monitor |
| A writes inside a synchronized method of instance X, B reads inside a synchronized method of instance Y | No, if X and Y are two different objects |
| A uses `synchronized(SomeClass.class)`, B locks the same `SomeClass.class` | Yes |
| A locks `SomeClass.class`, B locks an instance `new SomeClass()` | No |

Use a stable lock field such as `private final Object lock = new Object();`. Do not create a new object as a lock on every call, because each new object is a different monitor. Also avoid locking on public objects, string literals, or an object that external components might lock arbitrarily, as that makes synchronization ownership hard to control.

## 4. Which Monitor Do Synchronized Blocks and Synchronized Methods Lock?

Java provides both block and method syntax. Both rely on monitors, but the object being locked differs depending on how it is declared.

### 4.1. Synchronized Instance Method

~~~java
public synchronized void update() {
    value++;
}
~~~

This is syntax for synchronizing on the monitor of the **current object**, equivalent in locking semantics to:

~~~java
public void update() {
    synchronized (this) {
        value++;
    }
}
~~~

Another synchronized instance method on the same instance also uses the `this` monitor. Therefore, they can exclude each other and create an unlock/lock relationship when one call finishes and another call acquires the lock.

### 4.2. Synchronized Static Method

~~~java
public static synchronized void reload() {
    // cập nhật trạng thái static
}
~~~

A static method has no `this`; the monitor used is the **Class object of the class declaring the method**, equivalent to:

~~~java
public static void reload() {
    synchronized (CacheManager.class) {
        // cập nhật trạng thái static
    }
}
~~~

Locking the class object is not locking individual instances. A synchronized static method and a synchronized instance method on the same class can run concurrently because they lock two different monitors.

### 4.3. Synchronized Block

~~~java
synchronized (accountLock) {
    balance -= amount;
}
~~~

The block locks the object evaluated by the expression inside the parentheses. Only the thread currently owning that monitor may enter the block until the monitor is released. This allows choosing a narrower locking scope than an entire method and makes it clear when multiple operations share the same lock.

| Syntax | Monitor |
| --- | --- |
| `synchronized` instance method | `this` of the instance |
| `static synchronized` method | `DeclaringClass.class` |
| `synchronized (lockObject)` | Object referenced by the expression `lockObject` |

When you want two methods to protect the same state, make sure they use the same monitor. Having the `synchronized` keyword on one method does not automatically protect all fields of the class from every thread; it only coordinates with other operations using that exact monitor.

## 5. Runnable Example: Publishing Data Using a Monitor

The following example illustrates one thread publishing a message and another thread waiting for the message. The `message` field and `ready` flag are not declared `volatile`; all reads and writes to them are protected by the same `monitor` monitor.

~~~java
public final class MonitorHappensBeforeDemo {

    private static final class SharedMessage {
        private final Object monitor = new Object();
        private String message;
        private boolean ready;

        public void publish(String value) {
            synchronized (monitor) {
                message = value;
                ready = true;
                monitor.notifyAll();
            }
        }

        public String awaitMessage() throws InterruptedException {
            synchronized (monitor) {
                while (!ready) {
                    monitor.wait();
                }
                return message;
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        final SharedMessage shared = new SharedMessage();

        Thread reader = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    System.out.println(shared.awaitMessage());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        Thread writer = new Thread(new Runnable() {
            @Override
            public void run() {
                shared.publish("message is visible");
            }
        });

        reader.start();
        writer.start();

        reader.join();
        writer.join();
    }
}
~~~

Output when the reading thread receives the message:

~~~text
message is visible
~~~

Important sequence of events:

1. The writer acquires `monitor`, writes `message`, writes `ready = true`, and then calls `notifyAll()`.
2. When the writer exits the synchronized block, the monitor is unlocked.
3. The reader is either waiting via `wait()`, or will acquire the monitor after the writer releases the lock.
4. If the reader was waiting, `wait()` released the monitor; when woken up, the reader must reacquire the monitor before continuing after `wait()`.
5. The reader rechecks `ready` in the `while` loop. When the condition is true, the reader reads `message` inside the same locked region.

The HB relationship is created by the writer unlocking and the reader reacquiring the same monitor. Writes to `message` and `ready` precede the unlock; reads of them follow the lock acquisition. Consequently, the reader observes the published state according to JMM rules.

In the example, `Thread.start()` also creates a separate HB relationship from actions before calling `start()` to the first actions of the new thread. However, the guarantee that the writer publishes data for the reader to receive in this example comes from **the monitor and wait/reacquire rules**, without relying on arbitrary waiting times.

## 6. Why Must `wait()` Be Paired with a Condition Loop?

`Object.wait()` has special semantics with a monitor:

- The thread calling `wait()` must currently own that object's monitor.
- While waiting, the thread releases the monitor so other threads can enter the synchronized region and change the condition.
- Before `wait()` returns (or throws `InterruptedException`), the thread must reacquire the monitor.
- `wait()` can terminate due to notify/notifyAll, interrupt, timeout, or a *spurious wakeup*.

Therefore, the proper way to write it is:

~~~java
synchronized (monitor) {
    while (!condition) {
        monitor.wait();
    }
    // Tiếp tục chỉ khi điều kiện được kiểm tra lại dưới cùng monitor.
}
~~~

Do not use `if`:

~~~java
synchronized (monitor) {
    if (!condition) {
        monitor.wait(); // Không đủ an toàn nếu thức dậy giả hoặc điều kiện đã đổi.
    }
    useSharedState();
}
~~~

When a thread is woken up, another thread may have already changed the condition before it reacquires the monitor. The `while` loop checks the condition after every reacquire and only proceeds when the condition is truly satisfied.

`notify()` and `notifyAll()` **do not automatically release the monitor**. The thread calling notify keeps holding the monitor until it leaves the synchronized block/method. The waiting thread can only continue after reacquiring that same monitor. It is the unlock → subsequent lock sequence that establishes the memory relationship; a standalone `notifyAll()` call should not be treated as a data-publishing operation.

`wait`, `notify`, and `notifyAll` are still valid Java APIs. In new applications, higher-level utilities such as `BlockingQueue`, `CountDownLatch`, `Semaphore`, `Condition`, or appropriate concurrency APIs often help avoid manually managing wait/notify protocols. Whichever tool you use, you still need to understand its synchronization contract.

## 7. Happens-before Guarantees Visibility and Ordering, Not Just Mutual Exclusion

`synchronized` is often introduced as a mechanism allowing only one thread into a critical section at a time. That is **mutual exclusion**, but it is not the only benefit.

| Guarantee | Meaning |
| --- | --- |
| Mutual exclusion | Two threads do not hold the same monitor simultaneously |
| Visibility | Writes before unlock are published to a thread acquiring the same monitor afterward |
| Ordering | The JMM does not allow observing results that violate established happens-before relationships |
| Atomicity of the critical section | Threads contending for the same monitor do not interleave operations inside the protected region |

Visibility should not be described as “the JVM always flushes data to RAM on unlock” or “locking always clears CPU caches.” Those are overly simplistic physical explanations and are not Java's contract. The JMM defines **what observations a program is allowed to make**; the JVM/CPU may perform many optimizations as long as those guarantees are upheld.

Happens-before is also not a promise that every thread will run immediately, does not guarantee monitor fairness, and does not solve deadlocks. It is a rule about memory ordering, not a thread scheduler.

## 8. Visibility Does Not Automatically Solve Every Atomicity Problem

Incrementing a counter:

~~~java
count++;
~~~

is not a single atomic operation. Semantically, it consists of reading the value, adding one, and writing back. If two threads execute it concurrently without proper protection, both may read the same value and write the same result, losing one increment.

Protect both reads and writes with the same monitor:

~~~java
public final class SafeCounter {
    private final Object lock = new Object();
    private long count;

    public void increment() {
        synchronized (lock) {
            count++;
        }
    }

    public long value() {
        synchronized (lock) {
            return count;
        }
    }
}
~~~

In the example, all accesses to `count` use the same `lock`. In addition to preventing two increments from interleaving, unlock/lock also establishes HB so that `value()` sees the published update.

If only writes are locked while reads occur outside the lock:

~~~java
synchronized (lock) {
    count++;
}

// Một thread khác đọc count ở đây mà không khóa:
long current = count;
~~~

then the read operation has no monitor relationship with the write. The writer using `synchronized` does not automatically protect a reader that does not participate in the same protocol.

For a simple counter, `AtomicLong` or `LongAdder` may be suitable depending on requirements. For invariants involving multiple fields that must be updated together, a critical section using the same monitor usually expresses the intent more clearly than merely using an atomic variable.

## 9. Reads and Writes Must Follow the Same Locking Protocol

A practical design rule is: **every potentially conflicting access to shared state must follow a single unified synchronization protocol**. If a field is protected by monitor `lock`, protect both write paths and read paths with that monitor.

~~~java
final class Account {
    private final Object lock = new Object();
    private long balance;

    public void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        synchronized (lock) {
            balance = Math.addExact(balance, amount);
        }
    }

    public boolean withdraw(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        synchronized (lock) {
            if (balance < amount) {
                return false;
            }
            balance -= amount;
            return true;
        }
    }

    public long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

`balance` does not need `volatile` because all read/write paths in the example lock the same monitor. Condition checks and updates are performed within the same critical section, so two concurrent withdrawals cannot both rely on a stale balance to withdraw more than the remaining funds.

If an unsynchronized getter is added, or an update method uses a different monitor, the state protection contract will be broken. When a codebase grows large, document which monitor protects which group of fields and avoid exposing mutable state to direct external access.

## 10. Other happens-before Relationships That Are Not Monitors

Monitors are one of the mechanisms that create synchronizes-with. The JMM specifies other relationships as well. Do not attribute all memory guarantees solely to `synchronized`.

| Mechanism | Primary Synchronization Relationship |
| --- | --- |
| Monitor | Unlock on monitor `m` synchronizes-with subsequent locks on the same `m` |
| `volatile` | Writing a volatile variable synchronizes-with subsequent volatile reads of that same variable |
| `Thread.start()` | A call to `start()` happens-before operations in the started thread |
| `Thread.join()` | All actions in a thread happen-before another thread successfully returns from `join()` on it |
| `Lock` API | Successful lock/unlock operations have memory synchronization effects equivalent to monitors per the `Lock` contract |

For example, `volatile` can be used to publish a simple flag:

~~~java
private volatile boolean stopped;

// Thread điều khiển
stopped = true;

// Thread làm việc
if (stopped) {
    // Có thể quan sát lần ghi volatile đã được công bố.
}
~~~

This is a volatile relationship, not a monitor relationship. It does not provide mutual exclusion for a read-modify-write sequence such as `count++`.

With `ReentrantLock`, the usage pattern must ensure the lock is released in `finally`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedValue {
    private final Lock lock = new ReentrantLock();
    private int value;

    public void set(int next) {
        lock.lock();
        try {
            value = next;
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
~~~

When two threads use the same `Lock` object, a successful lock acquisition after an actual lock release creates memory synchronization effects per the `Lock` contract, corresponding to a monitor. With a reentrant lock, nested calls only increment/decrement the hold count; ownership is not released to another thread until the final hold is released. Do not mix two protocols—for instance, a writer locking a `ReentrantLock` while a reader uses `synchronized` on a different object and expecting them to synchronize with each other.

## 11. Reentrancy, Exiting a synchronized Region, and Exceptions

Java monitors are **reentrant**: a thread currently owning a monitor can reacquire that same monitor without deadlocking with itself.

~~~java
final class ReentrantExample {
    public synchronized void outer() {
        inner();
    }

    public synchronized void inner() {
        System.out.println("same instance monitor");
    }
}
~~~

`outer()` and `inner()` both lock `this`. The thread calling `outer()` already holds the monitor, so it can enter `inner()`. When `inner()` finishes, the monitor remains held by the `outer()` call until `outer()` exits the synchronized region. Another thread can only acquire the monitor after ownership is completely released.

Java automatically releases the monitor when a synchronized block/method exits, even when exiting due to an exception:

~~~java
synchronized (lock) {
    updateState();
    throw new IllegalStateException("failure");
}
// Monitor vẫn được nhả khi luồng điều khiển rời block.
~~~

This differs from the explicit `Lock` API, where the programmer must place `unlock()` inside `finally`. Do not try to call `wait()`/`notify()` on an object whose monitor the thread does not own; if the proper monitor is not held, the JVM throws `IllegalMonitorStateException`.

Reentrancy does not mean multiple locks can be used carelessly. If two threads acquire multiple monitors in opposite orders, deadlock can still occur. Establish a consistent lock ordering and keep critical sections short.

## 12. Cases That Do Not Create the Expected Monitor Relationship

| Practice | Why It Is Insufficient | Fix |
| --- | --- | --- |
| Writer locks `lockA`, reader locks a different object `lockB` | No unlock/lock on the same monitor | Share a single monitor or another synchronization mechanism |
| Writer locks, but reader reads outside the lock | Reader does not participate in the monitor relationship | Protect both sides under the same protocol |
| Using `Thread.sleep()` to “wait for data to stabilize” | Sleep does not create a synchronizes-with edge | Use a monitor, volatile, latch, or appropriate synchronization mechanism |
| Calling `notifyAll()`, keeping the monitor held, and thinking the waiter can read immediately | The waiter has not yet reacquired the monitor | Exit the locked region; the waiter proceeds after reacquiring |
| Using `if` before `wait()` | Spurious wakeups or changed conditions can happen | Use `while` and check the predicate under the monitor |
| Creating `new Object()` as the lock on every call | Each object is a different monitor | Keep a stable lock, typically `private final` |
| Synchronizing a getter that returns a mutable reference | Caller can modify the internal object outside the monitor | Return an immutable snapshot/copy or provide controlled mutation APIs |
| Letting `this` escape in a constructor before initialization completes | Another thread may observe an incomplete object | Complete initialization first, then safe-publish the object |
| Locking multiple monitors in inconsistent orders | Can create a wait cycle and deadlock | Enforce a global lock acquisition order |

In particular, `Thread.sleep()`, `Thread.yield()`, and “it worked when I ran it” do not replace HB relationships. They are not data publication mechanisms across threads under the JMM contract.

## 13. Data Races and Safe Publication

A **data race** occurs when two threads have conflicting accesses to the same variable (at least one access is a write) and those accesses are not ordered by an appropriate happens-before relationship. A program with a data race is not guaranteed to see values according to intuitive source code order.

A monitor can eliminate data races when all conflicting accesses use the same monitor. However, to use a monitor correctly, threads must actually share the same lock object. The reference to the object holding the monitor must itself be safely published.

In `MonitorHappensBeforeDemo`, the `SharedMessage` object is created before calling `Thread.start()`. The start rule creates an HB relationship from actions before `start` to the new thread's execution, allowing the threads to receive the initialized reference. Thereafter, the monitor protects updates and reads of `message`/`ready`.

Common ways to safe-publish an object in modern Java include:

- Initialize the object and pass it to the thread before calling `start()`.
- Store the reference in a `volatile` field or an appropriate atomic field and read it through the same protocol.
- Put the object into a concurrent collection with defined memory consistency effects.
- Use a shared lock to publish the reference and read the reference back under the same lock.

Do not let `this` escape from a constructor via callbacks or another thread before the constructor completes, unless the design has special rules ensuring safety. Monitors protect state after an object is properly shared; they do not fix earlier publication bugs.

## 14. Testing and Observation: Do Not Infer the JMM from a Single Run

Visibility bugs often do not reproduce consistently on every machine or every run. An unsynchronized example may “always work” on a development machine, then behave differently when the JIT optimizes, on a different CPU, or when system load changes. Therefore:

- Do not use a single successful run as proof of no data race.
- Do not add `sleep()` to tests to simulate an HB relationship.
- Explicitly identify which operations create synchronizes-with edges and inspect all read/write paths.
- Use concurrency tests to verify application behavior, but rely on the JMM and API contracts to prove correctness.
- For complex concurrency algorithms, specialized tools such as JCStress can be used in projects needing to verify JMM-level outcomes; this is a complementary testing tool, not a substitute for memory relationship analysis.

A test can check invariants such as a non-negative balance or a counter not losing increments, but if the test does not cover all schedules it still does not prove every valid execution. Correct design must start from synchronization rules, then use testing to catch implementation bugs.

## 15. happens-before Reasoning Exercises

Suppose two threads share a common `lock` object:

~~~java
final Object lock = new Object();
int data = 0;
boolean ready = false;

// Thread A
synchronized (lock) {
    data = 100;
    ready = true;
}

// Thread B
synchronized (lock) {
    if (ready) {
        System.out.println(data);
    }
}
~~~

**Questions:**

1. If B enters the synchronized block after A has exited the block, could B read `ready == true` yet still read `data == 0` due to visibility?
2. If B's block is changed to `synchronized (new Object())`, does the monitor relationship still exist?
3. If B reads `ready` and `data` completely outside the lock, is A's use of synchronized enough to protect B?
4. If A calls `lock.notifyAll()` before leaving the block, can B run immediately while A still holds the monitor?
5. If B uses `while (!ready) lock.wait()` inside the synchronized block, why is a loop needed?

### Guided Answers

1. No, provided B acquires the exact same monitor after A's unlock and no other write intervenes in order. A's writes to `data` and `ready` happen-before B's corresponding reads.
2. No. `new Object()` is a different monitor; there is no synchronizes-with edge between A's unlock and B's lock.
3. No. The reader must participate in the appropriate synchronization protocol; a writer locking does not automatically create HB to an unlocked read.
4. No. `notifyAll()` does not release the monitor; B can only proceed when A releases the lock and B reacquires the monitor.
5. `wait()` can have spurious wakeups, and another thread may change the condition before B reacquires the monitor. The `while` loop rechecks the predicate after every wakeup.

## 16. Synchronized Region Design Checklist

When reviewing code that uses `synchronized`, check:

1. **One clear monitor:** Do the threads lock the exact same object?
2. **Both reads and writes:** Do all conflicting accesses participate in the same protocol?
3. **HB ordering:** Do write operations precede unlock and read operations follow subsequent lock?
4. **Stable lock:** Is the monitor a stable object, typically `private final`?
5. **Lock scope:** Does the critical section adequately protect the invariant without holding the lock for too long?
6. **Wait/notify:** Is the predicate checked in `while`, and do wait/notify use the exact same monitor?
7. **Multiple locks:** Is there a consistent lock acquisition order to reduce deadlock risk?
8. **Publication:** Is the object reference safely shared before other threads use it?
9. **Other APIs:** Is there a good reason to use `volatile`, `Atomic*`, `Lock`, `BlockingQueue`, or a latch instead of a manually managed monitor?
10. **Testing:** Do tests check real invariants without relying on `sleep()` or accidental ordering?

The core relationship to remember is: **unlocking a monitor happens-before the subsequent lock on the same monitor** through the synchronizes-with edge and JMM transitivity. When all threads follow a consistent locking protocol, `synchronized` provides both mutual exclusion and visibility/ordering for the protected state. This remains an essential foundation for reading, designing, and maintaining multithreaded programs in modern Java.
