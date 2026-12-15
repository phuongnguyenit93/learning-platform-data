# Re-evaluating `synchronized` and `ReentrantLock` Based on Locking Needs

## 1. Objective and changes from Java 24

In request-handling applications, developers often need to protect a shared object: an account balance, a work queue, a cache, or state updated concurrently. Java provides two familiar tools:

- **`synchronized`**: a monitor lock bound to an object; concise syntax, automatically releases the lock upon exiting the synchronized region.
- **`ReentrantLock`**: an explicit lock in `java.util.concurrent.locks`; supports non-blocking lock attempts, timed waits, interruptible waits, independent `Condition`s, and a fairness option.

Before Java 24, a common recommendation when using **virtual threads** was to replace `synchronized` regions containing long blocking I/O with `ReentrantLock` to reduce **carrier-thread pinning**. That advice made sense in **JDK 21–23**, but needs to be updated.

**JEP 491 — Synchronize Virtual Threads without Pinning was integrated in JDK 24.** From this point onward, a virtual thread can use monitors, wait to acquire a monitor, and perform ordinary blocking operations while holding a monitor without pinning **solely because of `synchronized`**. `Object.wait()` was also updated so it can unmount while waiting. Therefore, when running on **JDK 24+**, do not bulk-convert `synchronized` to `ReentrantLock` *just to avoid monitor-related pinning*.

| JDK milestone | Meaning for locking decisions |
| --- | --- |
| **JDK 21–23** | Virtual threads already exist; monitors during blocking can hold carriers. When unable to upgrade the JDK, `ReentrantLock` is an option to reduce pinning at frequently blocking hotspots. |
| **JDK 24** | [JEP 491](https://openjdk.org/jeps/491) integrated: changes how HotSpot handles monitors in virtual threads. Choose `synchronized` or `ReentrantLock` based on **locking requirements**, not outdated pinning advice. |
| **JDK 25 LTS, 26–27** | JEP 491 improvements continue to apply. `ReentrantLock` retains its distinct benefits, while `synchronized` remains a valid way to protect state and is often simpler. |

**Update milestone: 29/11/2026.** This lesson belongs to the `JAVA_VERSION_JAVA24` module, though practical choices target JDKs currently in active use, especially **JDK 25 LTS**. Java 24 is a non-LTS release, so for long-term deployments verify vendor support policies. This is a **JVM implementation change**, not new Java SE syntax or a preview API; **no `--enable-preview` is needed** to use `synchronized`, virtual threads, or `ReentrantLock` on JDK 24+.

### After this lesson, you will be able to

1. Explain **monitor contention**, **carrier pinning**, **unmounting**, and what JEP 491 addressed.
2. Choose `synchronized` for short-scoped locks, and `ReentrantLock` when timeouts/interrupts/fairness/`Condition` are needed.
3. Write explicit locking code with `try/finally`, ensuring `unlock()` is never forgotten.
4. Separate **pinning** from **lock contention**, **long critical sections**, and **resource saturation**.
5. Test, observe using JFR/thread dumps, and plan upgrades without breaking correctness.

## 2. Pinning is not synonymous with lock contention

A **virtual thread** is a `Thread` scheduled by the Java runtime. When running, it is **mounted** onto a platform thread called a **carrier**. During many JDK-supported blocking operations, the virtual thread can **unmount** and free the carrier to run another virtual thread.

**Pinning** occurs if a virtual thread must block yet cannot unmount, so the carrier remains held. On JDK 21–23, a virtual thread holding a `synchronized` monitor could pin while blocking; JDK 24+ resolves this cause via JEP 491. However, pinning can still appear in other situations, such as **native/JNI/foreign calls**, certain execution paths in **class loading/class initialization**, or when the stack contains native/VM frames that cannot unmount. JEP 491 **does not promise to eliminate all pinning**.

**Lock contention**, by contrast, is multiple threads competing for **ownership of the same lock**. After JEP 491, a virtual thread waiting on a monitor may not occupy a carrier, yet it still must **wait for the monitor-holding thread to release the lock**. Hence the application can still be slow if one thread holds a lock for too long.

```mermaid
flowchart TD
    A["Virtual thread about to wait"] --> B{"Why must it wait?"}
    B -->|"Waiting on monitor/ReentrantLock"| C["Contended lock"]
    C --> D["JDK 24+: can unmount<br/>yet still waits for lock"]
    B -->|"Native/foreign call with unmountable frame"| E["May pin carrier"]
    B -->|"JDK-supported blocking I/O"| F["Usually can unmount"]
    D --> G["Optimize lock hold time, data design"]
    E --> H["Measure JFR, inspect native/class init"]
    F --> I["Limit resources via appropriate mechanisms"]
```

**Example:** A monitor protecting a counter update taking a few nanoseconds is very different from a monitor wrapping a 500 ms HTTP call. On JDK 24+, the HTTP call may not pin the carrier solely due to the monitor, yet other requests using the **same monitor** still have to wait around 500 ms. Replacing it with `ReentrantLock` while still holding the lock across the HTTP call **does not eliminate that serialization**.

## 3. Selection table: `synchronized` vs. `ReentrantLock`

| Requirement | `synchronized` | `ReentrantLock` |
| --- | --- | --- |
| Protecting a few fields/collections and class invariants | **Preferred** when advanced controls are unnecessary | Usable, though requires more management code |
| Automatic lock release when exiting block/method | **Yes**, even when an exception is thrown | **No automatic release**; requires `unlock()` in `finally` |
| Same thread entering lock multiple times | **Yes** (reentrant) | **Yes** (reentrant), tracked by `lock()`/`unlock()` count |
| Interruptible lock waiting | While **waiting to enter `synchronized`**: no | `lockInterruptibly()` supports it |
| Try acquiring immediately with fallback branch | No `tryLock` primitive on monitors | `tryLock()` returns `boolean` |
| Timed lock acquisition | No timed monitor-enter | `tryLock(time, unit)` |
| Fairness policy when granting lock | Not configurable | `new ReentrantLock(true)` favors longer-waiting threads under contention, with overhead |
| Multiple independent condition queues | `wait/notify/notifyAll` on a single monitor | `newCondition()` creates separate conditions |
| Observing queue/owner for diagnostics | Use thread dumps/JFR monitor events | Has `isLocked()`, `getQueueLength()`, `getHoldCount()`, etc. (for observation only) |
| Can cause deadlocks, contention, long critical sections | **Yes** | **Yes** |
| Monitor-related pinning on JDK 24+ | **Solved by JEP 491** | No special advantage solely for this pinning |

**Selection rule:** If you simply need “one thread modifies state at a time” with a clear scope, **`synchronized` is the easier option to audit**. Only add `ReentrantLock` when a specific requirement justifies the extra complexity: timeouts, interruptible acquisition, `Condition`, fairness, or advanced lock coordination.

Both lock types guarantee proper **mutual exclusion** and **memory visibility** when threads access the same data under a consistent locking protocol. An unlock/monitor exit *happens-before* a subsequent matching lock/monitor enter; using the proper lock is what establishes synchronization meaning.

## 4. Baseline case: keep `synchronized`, even with virtual threads

Consider a shared counter where many virtual threads concurrently call `increment()`. Locking on the **counter object itself** with a pair of `synchronized` methods is valid. No conversion to `ReentrantLock` is needed for JDK 24+.

Create **`MonitorCounterDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class MonitorCounterDemo {
    static final class Counter {
        private long value;

        synchronized void increment() {
            value++;
        }

        synchronized long current() {
            return value;
        }
    }

    public static void main(String[] args) throws Exception {
        Counter counter = new Counter();
        List<Future<?>> jobs = new ArrayList<>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 1_000; i++) {
                jobs.add(executor.submit(counter::increment));
            }
            // Future.get() both waits for completion and surfaces task errors to the caller.
            for (Future<?> job : jobs) {
                job.get();
            }
        }

        System.out.println("Expected = 1000");
        System.out.println("Actual = " + counter.current());
    }
}
```

Run with **JDK 24 or 25+**:

```bash
javac --release 24 MonitorCounterDemo.java
java MonitorCounterDemo
```

Consistent output:

```text
Expected = 1000
Actual = 1000
```

Reason: the same monitor protects both updates and reads. `value++` is **not atomic** without synchronization; removing `synchronized` creates a data race and results can be wrong, regardless of how many virtual threads are used.

**Note:** `synchronized` enables concise code like the example. Avoid using `synchronized(this)` in a class where external callers could arbitrarily lock the same object if that creates unwanted coupling. For internal methods, a private lock for the state is another option:

```java
final class AccountState {
    private final Object balanceLock = new Object();
    private long balance;

    void credit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        synchronized (balanceLock) {
            balance = Math.addExact(balance, amount);
        }
    }

    long balance() {
        synchronized (balanceLock) {
            return balance;
        }
    }
}
```

`balanceLock` is `private final` so external code cannot accidentally use the same monitor. `Math.addExact` detects `long` overflow; that is a business-correctness choice, independent of virtual threads.

## 5. When is `ReentrantLock` genuinely necessary?

### 5.1. Safe locking pattern: `try/finally`

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private long count;

    void increment() {
        lock.lock();
        try {
            count++;
        } finally {
            lock.unlock();
        }
    }

    long current() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
```

`lock.lock()` goes **before** `try`: if acquiring the lock fails and it is not owned, execution will not enter `finally` and mistakenly unlock. Once `lock()` succeeds, all normal/exception paths inside `try` release the lock in `finally`.

**Do not mix** `synchronized(monitorObject)` with `lock.lock()` thinking they protect the same resource. They are **two distinct lock ownership mechanisms**, even though the `lock` field is also an Object. If one path uses the monitor while another uses `ReentrantLock` to mutate the same state, the program can still have a data race.

### 5.2. Waiting for a lock with a timeout

Suppose a transaction-processing system wants to **wait at most 200 ms to enter a critical section**, then return a busy indication instead of waiting indefinitely.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class DeadlineAccount {
    private final ReentrantLock lock = new ReentrantLock();
    private long balance;

    public boolean tryCredit(long amount) throws InterruptedException {
        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }

        // Only bounds the time spent *waiting to acquire the lock*.
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            balance = Math.addExact(balance, amount);
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

`tryLock(time, unit)` returns `false` when the timeout elapses without acquiring the lock and can throw `InterruptedException` if the task is interrupted. **This timeout does not automatically bound execution time inside the critical section once the lock is acquired.** If code inside hangs on I/O, `tryLock(200, ...)` itself cannot cancel that I/O.

If there is no requirement to “give up after 200 ms,” `synchronized` is usually easier to understand.

### 5.3. Allowing cancellation while waiting to acquire a lock

`ReentrantLock.lockInterruptibly()` allows cancelling **waiting to acquire the lock** via an interrupt signal:

```java
void updateInterruptibly(ReentrantLock lock, Runnable action)
        throws InterruptedException {
    lock.lockInterruptibly();
    try {
        action.run();
    } finally {
        lock.unlock();
    }
}
```

Conversely, a thread stuck **waiting to enter `synchronized`** cannot terminate its monitor-enter wait merely via `Thread.interrupt()`. Note the distinction: **`Object.wait()` can be interrupted**, but that is *waiting on a condition after entering the monitor*, unlike waiting to **acquire entry to the monitor**.

With plain `lock()`, `ReentrantLock` likewise does not provide cancellation semantics like `lockInterruptibly()`. Choose the right method instead of assuming every `ReentrantLock` usage is interruptible.

### 5.4. Fairness: priority ordering, not a timing guarantee

`new ReentrantLock(true)` favors longer-waiting threads **under contention**, though it can reduce throughput. It **does not guarantee fair OS/JVM thread scheduling**, does not guarantee every task meets its deadline, and does not replace business-level queue scheduling.

An important detail: `tryLock()` **does not honor the fairness setting** if the lock is currently free (it can “barge”). By contrast, `tryLock(0, TimeUnit.SECONDS)` honors the fairness policy within timed-acquisition semantics and is interruptible. Only enable fair locks if benchmarks and product requirements show a benefit.

### 5.5. Reentrancy: both tools support it

A thread can enter multiple `synchronized` blocks on the **same monitor**; entry/exit counts must balance. `ReentrantLock` also tracks a hold count; each successful `lock()` needs a matching `unlock()`. `ReentrantLock.getHoldCount()` can assist diagnostics, not business logic design.

**Do not** lock on one virtual thread and ask another virtual thread to call `unlock()`: a `ReentrantLock` belongs to the holding thread, and a non-owner thread receives `IllegalMonitorStateException`. Choose an appropriate data-passing/queue design if work needs to be “handed off” between threads.

## 6. When is `Condition` needed instead of `wait/notify`?

`Object.wait()`/`notifyAll()` still work and are **not obsolete**; they belong to the monitor model. In complex producer/consumer designs, `ReentrantLock` can create **multiple separate `Condition`s**, such as `notEmpty` and `notFull`. That way, threads waiting for **space** and threads waiting for **data** sit on two distinct condition queues.

Fixed-capacity buffer example with `ReentrantLock` (create **`BoundedBuffer.java`**):

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<T> {
    private final ArrayDeque<T> items = new ArrayDeque<>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(T item) throws InterruptedException {
        Objects.requireNonNull(item, "item");
        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();    // releases lock while waiting and reacquires before returning
            }
            items.addLast(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public T take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }
            T value = items.removeFirst();
            notFull.signal();
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Why use `while` instead of `if`? `Condition.await()` **can wake up without the condition becoming true** (*spurious wakeup*), or another thread may have modified the buffer after `signal`. After reacquiring the lock, always recheck the “full/empty” invariant.

`await()` **releases the lock** while waiting, then **reacquires the lock before returning**. `signal()` only wakes a waiter; the waiter still must compete to reacquire the lock. Hence, never call `await()`/`signal()` without holding the corresponding lock; it throws `IllegalMonitorStateException`. Do not assume `signal()` makes the other thread run immediately.

In real applications, if you just need a bounded thread-safe queue, **prefer `ArrayBlockingQueue` or `LinkedBlockingQueue` as appropriate** rather than writing a custom `BoundedBuffer`. The goal of the example is to illustrate a **practical reason to choose `ReentrantLock`**, not to encourage reimplementing synchronization primitives already in the JDK.

### Comparison with `wait/notifyAll`

```java
final class MonitorGate {
    private boolean open;

    synchronized void awaitOpen() throws InterruptedException {
        while (!open) {
            wait(); // releases monitor and waits for condition
        }
    }

    synchronized void open() {
        open = true;
        notifyAll();
    }
}
```

This pattern remains valid on JDK 24+; JEP 491 addresses monitor-related pinning. If there is only a single simple condition, `synchronized` + `wait/notifyAll` may suffice. When there are multiple independent conditions or timeouts/interruptible acquisition are needed, `ReentrantLock` + `Condition` usually expresses intent more clearly.

## 7. Lock choice does not replace critical section design

A lock protects **invariants of shared state**, not a tool to speed up I/O. With virtual threads, a classic performance mistake is holding **a single global lock across a slow operation**.

### 7.1. Correct for mutual exclusion yet creates unnecessary queuing

```java
final class Catalog {
    private final Object lock = new Object();

    void updateAndCallRemote() {
        synchronized (lock) {
            // Update shared state...
            // Then make a 500 ms HTTP/JDBC call while still holding the lock.
        }
    }
}
```

On JDK 24+, virtual threads can unmount during I/O without pinning from `synchronized`. However, **every thread needing the same `lock` must wait**. Replacing the snippet above with `ReentrantLock` while keeping the entire critical section unchanged **does not remove that wait**.

If possible, split the work as follows:

1. Under the lock, read/update fields requiring invariants and **create a snapshot** of data to send externally.
2. Release the lock.
3. Perform HTTP/JDBC with the snapshot.
4. If the remote result must be applied back to state, re-enter the lock and **recheck version/invariants**. Do not treat two critical sections as one atomic transaction.

This is an architectural choice requiring semantics review: if the remote call and state update must be atomic together, merely splitting locks without a consistency protocol introduces races. For such requirements, consider optimistic versioning, transactions, or an actor/queue design.

### 7.2. Limiting connections: do not use a lock to protect an abstract resource

A **Semaphore** is appropriate when allowing **at most N concurrent operations** to an external API. A `ReentrantLock` allows only **one owner** at a time and is not a tool for expressing “at most 10 requests”:

```java
import java.util.concurrent.Semaphore;

final class RemoteQuota {
    private final Semaphore slots = new Semaphore(10);

    void callRemote() throws InterruptedException {
        slots.acquire();
        try {
            // Call external service (may block).
        } finally {
            slots.release();
        }
    }
}
```

The example limits at most 10 tasks inside the protected region. If a connection pool already limits to 10 connections, it enforces concurrency itself; avoid stacking redundant semaphores without a specific goal.

Similarly, **do not pool virtual threads** to limit concurrency. Use one virtual thread per task, and bound scarce resources using semaphores/connection pools/backpressure.

## 8. Mistakes to avoid when converting between lock types

| Wrong coding/thinking pattern | Consequence | Fix |
| --- | --- | --- |
| “JDK 24+ still requires replacing all `synchronized` with `ReentrantLock` to avoid pinning.” | Unnecessary refactoring, higher risk of missing `unlock`; ignores JEP 491. | Keep `synchronized` when it fits needs; measure before changing. |
| Calling `lock.lock()` without `finally` | When an exception is thrown, the lock stays held forever, causing hangs. | `lock(); try { ... } finally { unlock(); }`. |
| Calling `unlock()` when `tryLock()` returned `false` | Not owning the lock; may throw `IllegalMonitorStateException`. | Only unlock when lock acquisition succeeded. |
| Treating `tryLock(timeout)` as timeout for the **entire** operation | Code inside the critical section can still overrun the deadline. | Set separate deadlines for I/O/operations and explicit cancellation rules. |
| Treating `lock()` and `lockInterruptibly()` as identical | Systems needing task cancellation while waiting for locks cannot handle interrupts properly. | Choose lock method matching cancellation contract. |
| Converting one method to `ReentrantLock` while another stays `synchronized` on another object | Read/write paths for the same shared state are no longer synchronized with each other. | Establish one consistent locking protocol per invariant. |
| Using `synchronized(this)` in a public class where clients can also lock the object | Creates coupling or hard-to-explain deadlocks. | Consider `private final Object lock` if only protecting internal state. |
| Using `if` before `Condition.await()` | Spurious wakeups or races cause wrong buffer reads/writes. | Always use `while (predicate-not-satisfied) await()`. |
| Enabling fair locks by default “to be faster for sure” | Fair locks can significantly lower throughput. | Measure latency, starvation, and business needs. |
| Reading `getQueueLength()` to make exact locking decisions | Result is only an estimate, changing immediately after reading. | Use for observation only, not instead of `tryLock` or condition predicates. |
| Trying to fix a deadlock by changing `synchronized` to `ReentrantLock` | Deadlock still occurs if lock acquisition order forms a cycle. | Maintain consistent lock ordering; timeouts can aid recovery but do not replace design. |
| Assuming JEP 491 eliminates all pinning | Pinning remains via native/foreign calls and certain class initializations. | Monitor JFR `jdk.VirtualThreadPinned` on the target runtime. |

### Correctness matters more than benchmark numbers

When converting code from monitors to explicit locks, preserve:

- **Lock scope**: all paths reading/writing an invariant must go through the same mechanism.
- **Exception safety**: the lock is always released the exact number of times acquired.
- **Memory visibility**: never read shared data from an unsynchronized path.
- **Interrupt policy**: when `InterruptedException` occurs, propagate or handle per application protocol; never swallow cancellation signals.
- **Ordering/conditions**: when using `Condition`, wait conditions must be checked under the lock in a loop.
- **Ownership**: never transfer `ReentrantLock` ownership across threads.

## 9. Measuring pinning, contention, and performance on current JDKs

You cannot conclude one lock is better from a few demo runs or `System.nanoTime()` timings in a main method. Lock benchmarks require representative contention levels, thread counts, I/O frequencies, and load generation. With virtual threads, measure **throughput**, **p95/p99 latency**, lock wait times, CPU, carrier thread counts, memory, active virtual thread counts, and downstream resource limits.

### 9.1. JFR for remaining pinning

On JDK 24+, start JFR with:

```bash
java -XX:StartFlightRecording=filename=locks.jfr,dumponexit=true MyApplication
```

After the application exits:

```bash
jfr print --events jdk.VirtualThreadPinned locks.jfr
```

The `jdk.VirtualThreadPinned` event identifies situations where virtual threads **actually pin carriers**; per Oracle documentation, the default event threshold is **20 ms**. Event/threshold settings can be configured in JFR to match the workload. **Seeing no events does not prove zero contention**, because monitor/lock queuing is a separate issue, and pinning shorter than the threshold may go unrecorded.

In addition, check `jdk.JavaMonitorEnter`, `jdk.ThreadPark`, or thread dumps when analyzing lock contention. Text or JSON dumps can be generated via:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Replace `<PID>` with the actual process ID. When analyzing many virtual threads, tools such as **Java Mission Control** help filter events, wait times, and stack traces; specific JFR settings should fit the collected data volume.

**Do not mechanically apply `-Djdk.tracePinnedThreads=full` from older JDK 21 guides:** that property belonged to pre-JEP 491 diagnostics and was removed in JDK 24+. On current JDKs, use **JFR** and thread dumps.

### 9.2. Meaningful measurement checklist

| Question | Measurement or test needed |
| --- | --- |
| Is the monitor actually causing contention? | Compare monitor wait times and latency at low/medium/high load; JFR monitor events. |
| Is the carrier being pinned? | JFR `jdk.VirtualThreadPinned`, pinning reason, whether stack has native/class init. |
| Is switching to `ReentrantLock` beneficial? | Benchmark **same critical section/same load**, checking throughput and latency; note operational cost as well. |
| Does the system genuinely need timeouts? | Test multiple threads holding lock, `tryLock` timing out, and task interruption. |
| Does a fair lock reduce tail latency or starvation? | Inspect wait-time distribution under contention alongside overall throughput. |
| Are there resource limits? | Monitor connection pools, socket/file descriptors, request concurrency, downstream queues. |
| Do error paths release the lock? | Test throwing exceptions inside critical sections, task cancellation, timeouts, spurious condition wakeups. |

### 9.3. Experiment comparing both lock types

To avoid noisy benchmarks misleading conclusions, build two implementations with the same contract:

1. `CounterSync` using `synchronized` to protect `increment` and `current`.
2. `CounterLock` using `ReentrantLock` with `try/finally`.
3. Use identical data, virtual thread counts, and update counts; perform appropriate JVM warmup then measure multiple independent rounds.
4. Run on the exact deployment JDK/CPU/GC, save configuration and result distributions; do not draw conclusions from a few percent difference in a single run.
5. Add slow I/O scenarios **outside** and **inside** the critical section to distinguish pinning from lock contention. Do not equate “no pinning” with “no waiting.”

For microbenchmarking, use **JMH** and configure shared state properly. For real applications, end-to-end load tests are more reliable when making API and data-protection decisions.

## 10. Upgrade decisions from JDK 21 to JDK 25 LTS

Suppose a service currently runs on **JDK 21**, uses virtual threads for JDBC/HTTP operations, and the team previously converted many `synchronized` blocks to `ReentrantLock` to avoid carrier pinning. When upgrading the runtime to **JDK 25 LTS**, re-evaluate each site:

| Current state | Recommendation after JDK upgrade |
| --- | --- |
| Simple monitor protecting state, short critical section | **Keep `synchronized`**; JEP 491 resolved monitor-related pinning. |
| ReentrantLock used solely because JDK 21 docs advised avoiding monitors | **May consider** returning to `synchronized` if it reduces code without altering semantics; not mandatory to revert stable code. |
| ReentrantLock using timed `tryLock`, `lockInterruptibly`, or multiple `Condition`s | **Keep ReentrantLock** because those are specific requirements, still valid on newer JDKs. |
| ReentrantLock fairness enabled for fairness SLAs | **Keep if fairness is evidenced as needed**, measuring throughput and tail latency. |
| Threads pinning in JNI/FFM or class initialization | JEP 491 **does not solve all cases**; inspect stack traces/JFR and call path structure. |
| Many requests still wait on a large lock wrapping a remote call | Review critical section, transaction boundaries, and concurrency design; upgrading JDK alone does not remove lock queues. |

An appropriate change plan:

1. **Save baseline**: JDK/vendor, flags, throughput, pinning errors, and p95/p99 latency before upgrading.
2. **Upgrade runtime and dependencies**, run unit/integration/load tests. Ensure application/JDBC/HTTP clients support the target JDK.
3. **Analyze JFR and thread dumps** after upgrading. Determine whether remaining pinning is native/class init or contention.
4. **Keep existing lock types if there is no need to change**, limiting change scope. If simplifying ReentrantLock, verify code does not rely on timed/interrupt/fairness/Condition behavior.
5. **Tune resource limits** with connection pools and semaphores where appropriate; do not pool virtual threads.
6. **Protect correctness** with tests for races, deadlocks, exception release, interrupts, timeouts, condition predicates, and business-layer rollbacks.

JEP 491 is a **valuable runtime improvement**: it makes designs using `synchronized` and virtual threads easier to deploy without rewriting every synchronized region.

## 11. Exercises and self-assessment questions

1. Run `MonitorCounterDemo` with 1,000 and 20,000 tasks. Explain why all results remain accurate while throughput may vary with contention.
2. Rewrite `MonitorCounterDemo.Counter` using `ReentrantLock`. Ensure all update/read paths use the same lock and always `unlock()` in `finally`.
3. Create two virtual threads: one holding a lock for 1 second, the other calling `tryLock(100, TimeUnit.MILLISECONDS)`. Verify the second can give up, without concluding the first thread timed out.
4. Create a task waiting on `lockInterruptibly()` and interrupt it; compare its behavior with a thread waiting to enter `synchronized`.
5. Read `BoundedBuffer` and explain why there are two `Condition`s, why `while` is used, and why `signal()` does not mean the woken thread has finished running.
6. Suppose a REST endpoint wraps an HTTP call in `synchronized`. Analyze three independent issues: carrier pinning on JDK 21, carrier pinning on JDK 25, and contention even without pinning.
7. Compare `ReentrantLock(true)` with `ReentrantLock()` in a high-virtual-thread contention test, reporting both throughput and wait-time distribution; do not equate “fair” with “fast.”
8. Record JFR with `jdk.VirtualThreadPinned` on JDK 25/27. Test a blocking native/foreign path (if environment permits) and compare with `synchronized` containing `Thread.sleep`; explain the limits of observation.
9. Read an older article advising replacing all `synchronized` with `ReentrantLock`; rewrite the recommendation to align with JEP 491 and actual locking needs.

## 12. Official documentation and conclusion

- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): JDK 24 changes, previous pinning causes, and why changing `synchronized` to `ReentrantLock` solely to avoid pinning is no longer needed.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): origin of the virtual threads API and thread-per-task model.
- [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): carriers, pinning, `Executors.newVirtualThreadPerTaskExecutor`, JFR.
- [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): current adoption guidance, virtual-thread scheduler, `jdk.VirtualThreadPinned`, not pooling virtual threads, resource limits.
- [Oracle JDK 27 — ReentrantLock API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): `tryLock`, `lockInterruptibly`, fairness, conditions, and `try/finally` rules.
- [Oracle JDK 27 — Lock API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/Lock.html): semantics of lock methods, timed/interruptible acquisition.
- [Oracle JDK 27 — Condition API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/Condition.html): `await`, `signal`, spurious wakeups, and ownership conditions.
- [Java Language Specification — `17 Threads and Locks`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): monitor rules, synchronization order, and happens-before.
- [Oracle JDK 27 — Object API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html): `wait`, `notify`, and `notifyAll` contracts.

**Takeaway:** On **JDK 24+**, `synchronized` **no longer pins virtual threads solely due to holding or waiting on a monitor**, thanks to JEP 491. Therefore, choose `synchronized` for simple mutual exclusion and automatic lock release; choose `ReentrantLock` when you genuinely need `tryLock`, timeouts, interruptible acquisition, fairness, or multiple `Condition`s. Regardless of which lock you use, **contention, overly long critical sections, deadlocks, native-code pinning, and downstream limits** must still be designed for and measured separately.
