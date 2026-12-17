# `synchronized`, Monitors, and Entry/Exit Guarantees for Protected Sections

## Lesson Objectives

After this lesson, you will be able to:

- Explain that a monitor is a synchronization mechanism bound to an object and how `synchronized` uses that monitor.
- Distinguish synchronized instance methods, static methods, and synchronized blocks.
- Describe mutual exclusion, reentrancy, and the process of acquiring/releasing a monitor.
- Explain the happens-before relationship between an unlock operation and the subsequent lock on the same monitor.
- Identify why `synchronized` both protects the atomicity of a code region and guarantees visibility of shared data.
- Use `wait()`, `notify()`, and `notifyAll()` properly with guarded conditions and monitor ownership.
- Detect race conditions, lock contention, deadlocks, and bugs caused by choosing an inappropriate monitor.
- Read bytecode, thread dumps, and JFR to investigate synchronization issues in the JVM.

## 1. Why Are Protected Sections Needed?

When multiple threads concurrently access mutable data, an operation at the Java level may consist of multiple read, compute, and write steps. If those steps interleave across threads, the program can produce incorrect results even though each individual instruction is valid.

For example, `count++` typically needs to read the current value, add one, and write back. Two threads executing it concurrently can read the same value before either thread writes its result. One increment is lost:

```java
final class Counter {
    private int count;

    void increment() {
        count++;
    }

    int value() {
        return count;
    }
}
```

If two threads call `increment()` concurrently, the final result may be smaller than the number of calls. This is a race condition: the outcome depends on uncontrolled execution interleaving.

`synchronized` provides a monitor locking mechanism to restrict a code region so that only one thread owning the monitor executes it at a time. It also establishes a memory relationship so that threads synchronizing through the same monitor observe data writes published previously.

## 2. What Is a Monitor?

In Java, every object can be used as a monitor. A monitor has a concept of ownership: at any given time, at most one thread owns a monitor to execute a `synchronized` region protected by that monitor.

When a thread enters `synchronized (lock)`:

1. The thread must acquire the monitor of the `lock` object.
2. If the monitor is currently held by another thread, the current thread must wait.
3. Upon acquiring the monitor, the thread becomes the owner and executes the protected region.
4. Upon leaving the `synchronized` region, the monitor is released, even if the block exits due to an exception.

```mermaid
flowchart TD
    A[Thread wants to enter synchronized] --> B{Monitor currently has owner?}
    B -->|Yes| C[Wait for monitor to be released]
    C --> B
    B -->|No| D[Acquire monitor / become owner]
    D --> E[Execute protected region]
    E --> F[Exit block or method]
    F --> G[Release monitor]
    G --> H[Another thread can acquire monitor]
```

A monitor is tied to object identity. Two `synchronized` regions exclude each other only if they lock the same monitor object. Two different objects create two different monitors, even if `equals()` returns `true` for them.

## 3. Three Ways to Use `synchronized`

### 3.1. Synchronized Instance Method

Declaring `synchronized` on an instance method is equivalent to the method acquiring the monitor of `this` for the duration of its execution:

```java
final class Account {
    private long balance;

    public synchronized void deposit(long amount) {
        balance += amount;
    }

    public synchronized long balance() {
        return balance;
    }
}
```

Two threads calling synchronized methods on the same `Account` instance contend for the same `this` monitor. If called on two different instances, each instance has its own monitor and the calls can execute concurrently.

Key point: locking protects by object, not by class name or method name. A synchronized method and a synchronized block using `this` exclude each other because they share the same monitor.

### 3.2. Synchronized Static Method

A synchronized static method acquires the monitor of the corresponding `Class` object:

```java
final class Configuration {
    private static String endpoint;

    public static synchronized void setEndpoint(String value) {
        endpoint = value;
    }

    public static synchronized String endpoint() {
        return endpoint;
    }
}
```

The monitor here is equivalent to `Configuration.class`, not the monitor of an instance of `Configuration`. Two static synchronized methods in the same class use the same class monitor. An instance synchronized method locks `this`, so it does not automatically exclude a static synchronized method.

### 3.3. Synchronized Block

A synchronized block allows choosing the monitor and limiting the lock scope:

```java
final class Inventory {
    private final Object lock = new Object();
    private int available;

    void reserve(int quantity) {
        synchronized (lock) {
            if (available < quantity) {
                throw new IllegalStateException("Insufficient inventory");
            }
            available -= quantity;
        }
    }
}
```

Only the code inside the block holds the monitor. Independent operations can be placed outside the block to reduce lock hold time. A private, `private final` lock object usually helps prevent external code from accidentally locking on the same object.

### 3.4. Quick Comparison

| Declaration | Monitor Locked | Scope Holding Monitor |
|---|---|---|
| `synchronized` instance method | `this` | Entire method |
| `static synchronized` method | `SomeClass.class` | Entire method |
| `synchronized (lock)` block | Specified object | Only the block |

## 4. Mutual Exclusion and Reentrancy

### 4.1. Mutual Exclusion

Mutual exclusion ensures that only the current owner can execute code regions synchronized by the same monitor. Other threads wanting to enter that region must wait.

```java
final class SafeCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int value() {
        return count;
    }
}
```

Because both `increment()` and `value()` lock the same `this` monitor, a read operation cannot interleave into the middle of the protected update region. If every read/write path to mutable data uses the same monitor, the protected state remains consistent.

### 4.2. Monitors Are Reentrant

Java monitors are reentrant: a thread that already owns a monitor can re-acquire that same monitor when calling a nested synchronized method or block. It does not deadlock against itself when a thread calls another synchronized method on the same object.

```java
final class Tree {
    synchronized void visit() {
        update();
    }

    synchronized void update() {
        // The same thread already owns the monitor of this.
    }
}
```

The thread calling `visit()` already owns the `this` monitor. When calling `update()`, it can enter because it is the same owner. The JVM tracks the reentrancy count and only fully releases the monitor when the corresponding number of entries has been balanced by exits.

Reentrancy does not mean another thread can enter. It only allows the current owner to re-enter the monitor.

## 5. `synchronized` and the Java Memory Model

### 5.1. Mutual Exclusion Is Not the Whole Story

A concurrent program needs two kinds of guarantees:

- **Region-level atomicity:** the protected operation cannot be interleaved by other threads using the same monitor.
- **Visibility/ordering:** a thread, after acquiring the same monitor, observes writes published by the previous thread before releasing the monitor.

If you lock only when writing but read without using the same synchronization mechanism, the code can still have a data race and lack the necessary visibility guarantee.

### 5.2. Happens-Before Between Unlock and Lock

Under the Java Memory Model, an unlock action on a monitor happens-before every subsequent lock action on that exact same monitor.

Example:

```java
final class SharedState {
    private final Object lock = new Object();
    private int value;

    void write() {
        synchronized (lock) {
            value = 42;
        } // unlock
    }

    int read() {
        synchronized (lock) {
            return value;
        } // lock before reading
    }
}
```

If thread A writes `value = 42` inside the locked region and then releases `lock`, thread B acquiring the same `lock` afterward before reading will observe that write. The happens-before relationship provides visibility and ordering under the JMM.

```mermaid
flowchart LR
    A[Thread A: value = 42] --> B[Thread A: unlock lock]
    B -->|happens-before| C[Thread B: lock lock]
    C --> D[Thread B: read value]
```

This relationship requires the same monitor. If thread A writes under `lockA` while thread B reads under `lockB`, merely having the `synchronized` keyword in both blocks does not create a happens-before relationship between them.

### 5.3. All Access Paths Must Follow the Same Protocol

A common mistake is protecting only some methods:

```java
final class UnsafeState {
    private final Object lock = new Object();
    private int value;

    void write() {
        synchronized (lock) {
            value = 10;
        }
    }

    int read() {
        return value; // does not lock the same monitor
    }
}
```

`read()` does not participate in the synchronization protocol. There is no happens-before from the unlock of `write()` to this read operation merely because it ran later in real time in one observation. If shared data needs monitor protection, protect all reads and writes with the same monitor or choose another mechanism with clear semantics.

### 5.4. Synchronized Guarantees Visibility, Not Making All Operations Automatically Atomic

A synchronized region provides mutual exclusion with respect to threads using the same monitor. It does not automatically protect code outside that region, child objects shared through another path, or operations in native libraries that do not follow the protocol.

For example, returning a mutable object outward after releasing the lock can allow the caller to modify it without acquiring the monitor. To maintain invariants, preserve encapsulation, return snapshots/immutable values, or provide synchronized operation APIs.

## 6. Why `synchronized` Is More Than "Locking a Line of Code"

The compiler and JVM implement monitor semantics using bytecode and runtime mechanisms. For synchronized blocks, bytecode typically contains `monitorenter` and `monitorexit`. The compiler must ensure the monitor is released on every exit path, including when an exception is thrown, usually via appropriate exception-handling structures.

A synchronized method is marked with the `ACC_SYNCHRONIZED` flag in the method access flags of the class file. The JVM applies monitor semantics when the method is invoked; method bytecode does not necessarily contain explicit `monitorenter`/`monitorexit` pairs.

You can inspect bytecode using:

```bash
javac Example.java
javap -c -v Example
```

In the output, look for `monitorenter` and `monitorexit` for synchronized blocks, or `ACC_SYNCHRONIZED` on methods. This is how you observe the class file; how the JVM implements monitors at the native/runtime level is an implementation detail.

### 6.1. Monitor Implementation Can Change

The JVM can optimize locking using runtime techniques such as fast paths, lightweight locking, inflation, or internal monitor structures. Terms and details change across HotSpot versions, collectors, architectures, and configurations.

Applications should rely only on the Java contract: mutual exclusion, reentrancy, and happens-before. Do not depend on object headers, bit layouts, monitor byte counts, or assume every `synchronized` entry invokes a kernel mutex.

## 7. `wait()`, `notify()`, and the Monitor Wait Set

### 7.1. `wait()` Can Only Be Called When Owning the Monitor

`Object.wait()` must be called while the thread owns that object's monitor. Otherwise, the JVM throws `IllegalMonitorStateException`.

When calling `wait()`:

1. The thread must be holding the object's monitor.
2. The thread is placed into the object's wait set.
3. The thread releases its monitor holds on that object and waits.
4. When notified, timed out, or interrupted, the thread becomes a candidate to resume.
5. Before `wait()` returns or throws `InterruptedException`, the thread must re-acquire the monitor.

`wait()` does not release other monitors that the thread is holding. Therefore, waiting while holding multiple locks can cause deadlocks or block other threads.

### 7.2. `notify()` Does Not Transfer the Monitor Immediately

`notify()` wakes one thread waiting in the object's wait set; waiter selection is not guaranteed to be fair. `notifyAll()` wakes all waiters on that object. Awakened threads must contend to re-acquire the monitor before continuing.

The thread calling `notify()` still holds the monitor until it leaves the synchronized region. Thus, a waiter does not resume running immediately at the `notify()` line.

### 7.3. Always Check the Condition in a Loop

Correct pattern:

```java
final class Mailbox {
    private final Object lock = new Object();
    private Message message;

    void put(Message next) throws InterruptedException {
        synchronized (lock) {
            while (message != null) {
                lock.wait();
            }
            message = next;
            lock.notifyAll();
        }
    }

    Message take() throws InterruptedException {
        synchronized (lock) {
            while (message == null) {
                lock.wait();
            }
            Message result = message;
            message = null;
            lock.notifyAll();
            return result;
        }
    }
}
```

A `while` loop is required because:

- Java permits spurious wakeups: a thread can wake up without a corresponding notify.
- Another thread can change the condition before the waiter re-acquires the monitor.
- `notifyAll()` can wake multiple threads, while only some of them can proceed with the condition satisfied.

### 7.4. Choosing `notify()` or `notifyAll()`

`notify()` can be appropriate when there is only one kind of waiter or any awakened waiter can make progress. With multiple condition types or multiple groups of waiters, `notifyAll()` is usually safer because it avoids accidentally waking the wrong waiter that cannot handle the event.

`notifyAll()` can cause many threads to contend for the monitor and increase contention. Choose based on the predicate and producer/consumer structure; in newer systems, `BlockingQueue`, `Condition`, or dedicated concurrency primitives often express the protocol more clearly.

## 8. What Monitors Do Not Guarantee

### 8.1. No Fairness Guarantee

Java monitors provide no FIFO or fairness guarantee for waiting threads. When a monitor is released, which thread acquires it next depends on the runtime and scheduler. If fairness is an important requirement, consider `ReentrantLock(true)` and evaluate the cost of fairness.

### 8.2. No Direct Timeout or Interruptible Lock Acquisition

Threads waiting on an intrinsic monitor have no API equivalent to `tryLock(timeout)` or `lockInterruptibly()`. If you need timeouts, try-lock attempts, or cancellation on interrupt, a `Lock` such as `ReentrantLock` may be more suitable.

### 8.3. Does Not Automatically Resolve Deadlocks

If thread A holds lock X and waits for lock Y, while thread B holds lock Y and waits for lock X, the two threads can deadlock. `synchronized` does not automatically detect and break every lock cycle.

A common rule is to enforce a consistent lock acquisition order:

```java
void transfer(Account from, Account to, long amount) {
    Account first = from.id() < to.id() ? from : to;
    Account second = first == from ? to : from;

    synchronized (first) {
        synchronized (second) {
            from.withdraw(amount);
            to.deposit(amount);
        }
    }
}
```

The example uses ID ordering so that every thread acquires monitors in the same order. In production, handle the case where both references point to the same account and define appropriate business invariants; the main idea is that lock ordering must be consistent across all code paths.

## 9. Choosing Monitors and Limiting the Protected Region

### 9.1. Prefer Private, Final Lock Objects

```java
private final Object lock = new Object();
```

A private lock prevents external code from accidentally acquiring the same monitor. Avoid locking on:

- String literals or objects that can be interned/widely shared.
- Wrapper objects that may be cached.
- Public collections or objects held by callers.
- `this` in classes where many callers might synchronize directly, if that is not intended.

An instance synchronized method locks `this` by language semantics. This is suitable if the class controls instance sharing; otherwise, a private lock can provide better encapsulation.

### 9.2. Keep Critical Sections Short

Avoid performing network I/O, file I/O, sleeping, invoking untrusted callbacks, or running operations of unbounded duration while holding a monitor whenever avoidable. These activities prolong lock hold time and block other threads.

One design pattern is to take a snapshot under the lock, process outside the lock, and re-acquire the lock to update if invariants permit. Be careful with data that can change between the two phases; optimizing lock scope must not compromise correctness.

### 9.3. Do Not Split Locks Before Measuring

A single coarse lock may cause contention, yet keeps invariants simple. Splitting into multiple locks can increase concurrency while introducing lock ordering, deadlock risks, and complexity. Use thread dumps/JFR to identify truly hot monitors before making changes.

## 10. `synchronized` and Other Primitives

| Mechanism | Strengths | Considerations |
|---|---|---|
| `synchronized` | Simple syntax, automatically releases monitor on block/method exit, reentrant, provides happens-before | No timeout/try-lock/fairness API |
| `ReentrantLock` | `tryLock`, timeouts, interruptible acquisition, optional fairness, multiple `Condition`s | Must unlock in `finally`; explicit lock lifecycle management code |
| `ReadWriteLock` | Can allow concurrent readers and exclusive writers | Overhead, fairness, and read/write workload determine effectiveness |
| Atomic classes / `VarHandle` | CAS and atomic operations on specific variables | Does not automatically protect multi-variable invariants or complex multi-step logic |
| Concurrent collections | Provides concurrency semantics for collection operations | Must understand consistency and atomicity of each operation |

There is no rule that `ReentrantLock` is always faster than `synchronized`. HotSpot optimizes monitors heavily; choose based on required semantics and measure on real workloads.

## 11. Diagnosing Monitors with Thread Dumps

### 11.1. Capturing a Thread Dump

On HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

Thread dumps can display thread states, stack traces, monitors waited on/held, and ownable synchronizers depending on the tool/JDK.

### 11.2. Identifying Monitor Contention

Illustrative example:

```text
"worker-2" BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.acme.Cache.refresh(Cache.java:42)
    - waiting to lock <0x00000007aabbccdd>

"worker-1" RUNNABLE
   java.lang.Thread.State: RUNNABLE
    at com.acme.Cache.rebuild(Cache.java:88)
    - locked <0x00000007aabbccdd>
```

The two lock lines share the same monitor ID: `worker-2` is waiting for the monitor held by `worker-1`. This is evidence of contention, but not yet sufficient to conclude a deadlock. Look at what `worker-1` is doing inside the locked region and take subsequent dumps to determine whether it is making progress.

### 11.3. Distinguishing Contention and Deadlock

- **Contention:** multiple threads compete for the same monitor; the owner can still finish and release the lock.
- **Deadlock:** a resource-wait cycle exists; threads in the cycle cannot make progress without intervention.

If the dump shows `Found one Java-level deadlock`, the JVM has detected a Java deadlock cycle. Deadlocks involving native libraries or external resources may not be fully detected by this mechanism.

Taking multiple dumps a short interval apart helps determine whether monitor owners, stacks, and cycles remain unchanged.

## 12. Java Flight Recorder and Monitor Events

JFR can record monitor contention and wait activity. Common events to inspect, depending on JDK/settings:

| Event | Meaning |
|---|---|
| `jdk.JavaMonitorEnter` | Thread waiting to acquire an intrinsic monitor; events may be recorded based on thresholds/settings |
| `jdk.JavaMonitorWait` | `Object.wait()` activity and related wait duration |
| `jdk.ThreadPark` | Thread park, typically related to `LockSupport` and synchronizers |
| `jdk.ExecutionSample` | Stack samples helping identify CPU hot paths of threads holding monitors |

Start a short recording:

```bash
jcmd <pid> JFR.start name=monitor-diagnosis settings=profile duration=60s filename=monitor.jfr
```

Then open `monitor.jfr` in Java Mission Control and filter monitor events by class, thread, and stack trace. Event thresholds and fields depend on JDK/settings; seeing no events does not necessarily prove zero contention if recording was not enabled or thresholds filtered out short events.

JFR helps identify wait times and call paths; thread dumps provide snapshots of owners/waiters; both should be correlated with latency and throughput.

## 13. Common Design Mistakes

### 13.1. Unsynchronized Read, Synchronized Write

A field written under `synchronized` but read outside the lock can create a data race. Protect both reads and writes with the same monitor, or use `volatile`/atomics if the semantics are simple and appropriate.

### 13.2. Locking on an Object Controllable by External Code

If using `synchronized (publicObject)`, external code can lock that object and unexpectedly block the application. Use a private lock to retain control of the monitor.

### 13.3. Calling Callbacks While Holding a Monitor

Callbacks can call back into the component, acquire other locks, or perform I/O. This expands the lock graph and increases deadlock risk. If possible, capture necessary data under the lock and invoke callbacks after releasing the monitor.

### 13.4. Using `wait()` Without a Predicate Loop

If `if` is used instead of `while`, a thread can proceed even when the condition is no longer true or upon a spurious wakeup. Always re-check the predicate under the same monitor.

### 13.5. `notify()` Waking the Wrong Waiter Group

If multiple waiter types share one monitor wait set, `notify()` can wake a thread that cannot make progress while an appropriate waiter remains asleep. Consider `notifyAll()`, separating conditions, or using `Condition`/blocking abstractions.

## 14. Process for Designing and Verifying Protected Regions

1. **Identify invariants:** what data must always remain consistent when accessed by multiple threads?
2. **Choose the monitor:** identify a stable lock object with clear ownership that external code cannot arbitrarily lock.
3. **Cover all access paths:** reads, writes, and multi-step operations must use the same protocol.
4. **Limit the critical section:** hold locks only around what needs protection; avoid I/O and uncontrolled callbacks.
5. **Check nesting:** document multi-lock acquisition order and ensure consistent ordering.
6. **Use wait/notify with proper predicates:** wait inside a loop, notify after updating state under the monitor.
7. **Test concurrency:** use multiple threads, run long enough, and verify invariants; do not rely solely on sequential tests.
8. **Observe production:** use thread dumps/JFR to find monitor contention or deadlocks.
9. **Measure before/after:** compare throughput, tail latency, CPU, and wait time after changes.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `synchronized` locks a method per class regardless of instance | Instance methods lock `this`; static methods lock the `Class` object |
| Two synchronized blocks always exclude each other | They exclude each other only if they use the same monitor object |
| Monitors are not reentrant | The owning thread can re-acquire the same monitor in nested synchronized calls |
| `synchronized` only protects atomicity | It also creates happens-before and visibility when using the same monitor |
| Locking writes is enough; reads do not need locking | Reads outside the protocol can still be data races |
| `wait()` is like `sleep()` | `wait()` releases the object's monitor; `sleep()` does not release monitors |
| `notify()` immediately hands the monitor to the waiter | The waiter must contend and re-acquire the monitor after the notifier releases it |
| `notify()` always wakes the right thread | Waiter selection has no guarantee of matching an application predicate |
| A `BLOCKED` thread means deadlock | It may just be waiting for a normal critical section |
| Every `synchronized` invokes a kernel lock | The JVM can use fast paths and locking optimizations; details depend on implementation |
| `synchronized` is always slower than `ReentrantLock` | Performance depends on JVM, workload, and semantics; measurement is needed |

## 16. Post-Lesson Self-Check

1. Which objects do a synchronized instance method and a static synchronized method lock?
2. Why do two synchronized blocks on two different objects not exclude each other?
3. What does a reentrant monitor mean when one synchronized method calls another synchronized method on the same object?
4. State the happens-before relationship between unlock and lock on the same monitor.
5. Why can locking only write operations while reading without a lock still create a data race?
6. When `Object.wait()` is called, which monitor is released and what must the thread do before continuing?
7. Why should `while` be used instead of `if` around `wait()`?
8. How do `notify()` and `notifyAll()` differ? When is `notifyAll()` useful?
9. Distinguish monitor contention and deadlock in a thread dump.
10. When is `ReentrantLock` more appropriate than an intrinsic monitor?

## Key Takeaways

`synchronized` uses an object's monitor to guarantee mutual exclusion and establish happens-before between releasing a lock and the subsequent acquisition on the same monitor. Instance methods lock `this`, static methods lock the `Class` object, and synchronized blocks lock the specified object. Reentrant monitors allow the owner to call nested synchronized code; the JVM automatically releases the monitor on exiting the protected region, including via exceptions. `wait()` releases the object's monitor and must be used with a predicate loop; `notify()` only wakes a waiter and does not hand over the monitor immediately. Choose a private lock, protect all read/write paths under the same protocol, keep critical sections short, and use thread dumps/JFR to distinguish contention from deadlock before optimizing.
