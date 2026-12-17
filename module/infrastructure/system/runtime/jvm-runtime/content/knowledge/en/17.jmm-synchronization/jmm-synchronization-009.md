# Deadlock, Livelock, Starvation, and Resource Contention

## Lesson Objectives

A multithreaded program can fail to make progress even though the JVM process is still running and CPUs remain active. Some threads wait on locks forever, multiple threads repeatedly yield to one another without finishing work, one thread is continually overtaken by others, or many tasks compete for a single resource, causing latency to spike. These phenomena look similar at the application level, yet have different root causes and remedies.

Four concepts must be distinguished:

- **Deadlock:** threads wait on one another in a dependency cycle, leaving at least the threads in the cycle unable to continue.
- **Livelock:** threads remain active and change state, yet continually react to one another without completing useful work.
- **Starvation:** a thread or group of tasks does not receive sufficient CPU time, locks, or resources to make progress because other actors continually take precedence.
- **Resource contention:** multiple threads compete for the same resource such as monitors, locks, connections, CPU, I/O, or queues; the system can still make progress, but throughput and latency degrade.

This lesson explains the mechanisms, symptoms, Java examples, and diagnostic procedures on the JVM.

After this lesson, you will be able to:

- Distinguish deadlock, livelock, starvation, and contention.
- Explain the four necessary conditions for deadlock.
- Read wait-for graphs and thread dumps to locate lock cycles.
- Design consistent lock acquisition ordering and short critical sections.
- Use `ReentrantLock`, `tryLock`, timeouts, and interruption appropriately.
- Identify livelock caused by retries, backoff, or ineffective coordination.
- Detect starvation in locks, thread pools, and CPU scheduling.
- Measure contention with thread dumps, `ThreadMXBean`, JFR, and application metrics.
- Choose remedies based on root causes rather than merely increasing thread counts or timeouts.

## 1. Distinguishing the Four Phenomena

| Phenomenon | Thread state | Useful progress? | Common symptoms |
|---|---|---|---|
| Deadlock | A group of threads blocked or waiting in a cycle | No, for the threads in the cycle | Thread A holds lock 1 waiting for lock 2; thread B holds lock 2 waiting for lock 1 |
| Livelock | Threads keep running, changing state, retrying, or yielding | None or very little | CPU may be high, yet tasks never complete |
| Starvation | One thread continually fails to receive needed resources | Other threads continue making progress | One request/task waits very long while the system processes other work |
| Resource contention | Many threads competing for the same resource | Yes, but slower or with lower throughput | Lock/queue wait times rise; CPU or shared resources saturate |

A thread in the `WAITING` state does not automatically mean deadlock. It may be waiting on a `Future`, queue, condition, or normal event. Likewise, high CPU is not automatically livelock; you must confirm the program is continually executing without completing work.

A system can experience multiple phenomena simultaneously. For example, contention on a lock can slow many requests; if some threads hold locks while waiting on each other, part of the system can fall into deadlock. Identify the specific mechanism before choosing a remedy.

## 2. What Is Deadlock?

Deadlock occurs when a set of threads hold resources needed by other threads while waiting for resources held by those threads. The dependencies form a cycle so no thread in the cycle can proceed to release its resources.

Simple example:

- Thread A holds `lockA` and waits for `lockB`.
- Thread B holds `lockB` and waits for `lockA`.
- A releases `lockA` only after acquiring `lockB`.
- B releases `lockB` only after acquiring `lockA`.

Both wait indefinitely unless a mechanism breaks the cycle.

### 2.1. Four Necessary Conditions for Deadlock

The Coffman model describes four necessary conditions that may co-occur in a deadlock:

1. **Mutual exclusion:** at least one resource can be used by only one thread at a time.
2. **Hold and wait:** a thread holds one resource while continuing to wait for another resource.
3. **No preemption:** resources cannot be arbitrarily taken away from the holding thread; the thread must release them itself.
4. **Circular wait:** there exists a chain of threads where each thread waits for a resource held by the next thread in the chain, closing the loop.

To prevent deadlock, you can design so that at least one condition no longer holds. In Java code, practical approaches commonly enforce a global lock acquisition order, avoid holding multiple locks at once, or use timeouts so a thread can back off and release its locks.

### 2.2. Wait-For Graph

A wait-for graph represents waiting relationships:

- Nodes are threads.
- Edge `A -> B` means A is waiting for a resource that B currently holds.
- A cycle in the graph indicates deadlock in an appropriate single-instance resource model.

~~~mermaid
flowchart LR
    A["Thread A"] -->|"waits for lockB"| B["Thread B"]
    B -->|"waits for lockA"| A
~~~

With multiple instances of a resource type, merely spotting a cycle may require additional information about resource counts and allocation rules. However, for two specific monitors/locks as in the example above, the cycle directly depicts the deadlock relationship.

## 3. Reproducing Deadlock with `synchronized`

The following example has two locks and two threads acquiring them in opposite order:

~~~java
public class DeadlockDemo {
    private static final Object LOCK_A = new Object();
    private static final Object LOCK_B = new Object();

    public static void main(String[] args) {
        Thread first = new Thread(() -> {
            synchronized (LOCK_A) {
                sleepBriefly();
                synchronized (LOCK_B) {
                    System.out.println("first acquired both locks");
                }
            }
        }, "thread-first");

        Thread second = new Thread(() -> {
            synchronized (LOCK_B) {
                sleepBriefly();
                synchronized (LOCK_A) {
                    System.out.println("second acquired both locks");
                }
            }
        }, "thread-second");

        first.start();
        second.start();
    }

    private static void sleepBriefly() {
        try {
            Thread.sleep(100);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
~~~

If each thread acquires its first lock before the other thread acquires its second lock, the two threads can enter the state:

~~~text
thread-first:
  owns LOCK_A
  waiting to enter LOCK_B

thread-second:
  owns LOCK_B
  waiting to enter LOCK_A
~~~

`Thread.sleep()` in the example only increases the likelihood of reproducing the situation; it is not a required cause of deadlock. Deadlock can occur naturally whenever two execution paths interleave unfavorably.

This is a demo program that may never terminate. Do not run it in a production process or shared environment. Use an isolated test JVM to capture thread dumps.

### 3.1. Why Can `synchronized` Create Deadlock?

`synchronized` automatically acquires a monitor upon entering a block/method and releases the monitor upon exiting the block, even on exception. However, it provides no timeout for monitor acquisition. If a thread waits for a monitor held by another thread, it remains in the `BLOCKED` state until the monitor is released.

When code acquires multiple monitors, lock acquisition order matters. Two independent methods can be safe when run individually yet deadlock when called concurrently in opposite orders.

### 3.2. Deadlock Does Not Only Happen with `synchronized`

Deadlock can involve:

- `ReentrantLock`, `ReadWriteLock`, or other synchronizers.
- Two or more `Future`s waiting for each other's results.
- Thread pool worker exhaustion because every task waits on another task that must run on the same pool.
- Connection pools or semaphores held while waiting for another resource.
- Database locks combined with application-level monitors.
- Callbacks calling back into components currently holding locks.
- Dependencies between threads and I/O operations or external services.

Not every wait cycle is detected by the JVM as a monitor deadlock. For instance, two tasks can wait on each other's `Future` without any monitor cycle; thread dumps only show waiting stacks. You must understand application-layer dependencies.

## 4. Preventing Deadlock with Consistent Lock Ordering

A common measure is defining a global ordering for locks and requiring every code path to acquire them in that order.

If the order is `LOCK_A` before `LOCK_B`, all threads needing both locks must acquire A first and then B.

~~~java
public final class AccountPair {
    private final Object lockA = new Object();
    private final Object lockB = new Object();

    public void updateBoth() {
        synchronized (lockA) {
            synchronized (lockB) {
                updateState();
            }
        }
    }

    private void updateState() {
        // Update state requiring protection by both locks.
    }
}
~~~

When all lock acquisitions follow the same order, wait edges can only point in ascending order. A closed cycle would require pointing back to a smaller lock, violating the rule, so circular wait is eliminated.

If ordering must depend on runtime objects, define a stable ordering key, such as an immutable account ID. Do not use `System.identityHashCode` as the sole ordering key without handling collisions; identity hashes are not guaranteed unique.

### 4.1. Avoid Calling External Code While Holding a Lock

A `synchronized` region calling a callback, custom logger, listener, or external service cannot easily guarantee which locks that callback might acquire. This makes lock ordering difficult to control.

Risky pattern:

~~~java
synchronized (stateLock) {
    updateState();
    listener.onChanged(); // Callback may acquire another lock or call back in.
}
~~~

If possible, update state inside the lock, capture the data to emit, release the lock, and only then invoke the callback:

~~~java
ChangeEvent event;
synchronized (stateLock) {
    updateState();
    event = snapshotChange();
}
listener.onChanged(event);
~~~

Ensure the snapshot is consistent and the callback does not depend on state readable only while the lock remains held.

### 4.2. Reduce Lock Count and Ownership Complexity

Design measures:

- Use one lock for a clear invariant rather than multiple locks without a rule.
- Keep critical sections short.
- Avoid I/O, network calls, or waiting on `Future`s inside locks.
- Do not hold locks when calling uncontrolled code.
- Document lock owners and acquisition order in design documentation.
- Prefer immutable objects or message passing where appropriate.
- Do not arbitrarily use public objects, string literals, or `Class` objects as monitors because other components may synchronize on them too.

## 5. Using `ReentrantLock`, Timeouts, and Interruption

Unlike `synchronized`, `ReentrantLock` provides interruptible and timed lock acquisition operations.

Example of `tryLock` with timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class TimedResource {
    private final ReentrantLock lock = new ReentrantLock();

    public boolean update() throws InterruptedException {
        if (!lock.tryLock(500, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            updateState();
            return true;
        } finally {
            lock.unlock();
        }
    }

    private void updateState() {
        // Short critical section.
    }
}
~~~

If the lock is not acquired within 500 ms, the method returns `false` so the caller can decide to retry, report busy, or use a fallback. `unlock()` is always in `finally` so the lock is never left held on exceptions or early returns.

### 5.1. Timeouts Do Not Automatically Fix All Deadlocks

If every thread acquires locks with a timeout and retries immediately, they can convert a deadlock into a livelock. Timeouts must be paired with a retreat strategy, backoff, lock ordering, or rollbackable transactions.

### 5.2. Non-Waiting `tryLock`

~~~java
if (lock.tryLock()) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    handleBusyResource();
}
~~~

The no-argument form returns immediately. It suits cases where the application can handle a busy resource. Never ignore a `false` result and proceed to access data requiring the lock.

### 5.3. `lockInterruptibly`

`lockInterruptibly()` allows a thread waiting for a lock to respond to interrupts. This is useful when an operation must be cancelable by a deadline or when the application needs cooperative task shutdown.

~~~java
lock.lockInterruptibly();
try {
    performWork();
} finally {
    lock.unlock();
}
~~~

If interrupted while waiting, it throws `InterruptedException` without having acquired the lock. If it has already acquired the lock, `finally` must still unlock. Do not swallow interrupts; if you cannot propagate it, restore status via `Thread.currentThread().interrupt()`.

### 5.4. `ReentrantLock` Must Be Unlocked Manually

`ReentrantLock` does not automatically unlock when exiting a block like `synchronized`. Each successful lock must have a matching unlock on the owning thread.

Use `try/finally` immediately after a successful acquisition:

~~~java
lock.lock();
try {
    doWork();
} finally {
    lock.unlock();
}
~~~

Do not call `unlock()` if the thread has not acquired the lock; doing so throws `IllegalMonitorStateException`.

## 6. What Is Livelock?

Livelock occurs when threads are not permanently blocked, yet continually execute and react to one another in a way that makes no forward progress. CPU may be consumed, state variables may change, logs may keep printing, yet the core work never completes.

An everyday example is two people walking toward each other in a hallway. The first steps left, the second also steps left; both switch right at the same moment and yield again. They keep moving, yet neither passes.

### 6.1. Livelock from Symmetric Retries

Two tasks may simultaneously detect a conflict, roll back, wait the exact same duration, and retry concurrently. They collide again and repeat.

~~~mermaid
sequenceDiagram
    participant A as Task A
    participant B as Task B
    participant R as Shared resource
    A->>R: Attempt update
    B->>R: Attempt update
    R-->>A: Conflict
    R-->>B: Conflict
    A->>A: Roll back and wait 100 ms
    B->>B: Roll back and wait 100 ms
    A->>R: Retry simultaneously
    B->>R: Retry simultaneously
    R-->>A: Conflict
    R-->>B: Conflict
~~~

If all tasks use the same fixed retry interval, they can keep colliding in lockstep.

### 6.2. Fixing with Backoff and Jitter

Exponential backoff gradually increases the wait after each failure. Jitter adds randomness so tasks do not retry simultaneously.

~~~java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static void backoff(int attempt) throws InterruptedException {
    long baseMillis = 20;
    int exponent = Math.min(attempt, 6);
    long capMillis = Math.min(1_000, baseMillis << exponent);
    long delayMillis =
            ThreadLocalRandom.current().nextLong(capMillis + 1);

    TimeUnit.MILLISECONDS.sleep(delayMillis);
}
~~~

In real systems, add a maximum retry count or overall deadline. Backoff should not cause requests to wait forever. Once the retry budget is exhausted, return a handleable error, enqueue, or switch to another coordination mechanism.

### 6.3. Distinguishing Livelock from Deadlock

| Symptom | Deadlock | Livelock |
|---|---|---|
| Thread state | Typically `BLOCKED`, `WAITING`, or waiting on a synchronizer | Typically `RUNNABLE` or continuously transitioning states |
| CPU | Can be low | Can be high |
| Stack trace | Halted on a resource-waiting operation | Looping through retry, rollback, yield, or conflict handling |
| Progress | Wait cycle cannot break itself | Continuous activity without completing |
| Remedy | Break cycle, lock ordering, timeouts | Backoff/jitter, retry limits, break symmetric reactions |

A single thread dump snapshot is not enough to conclude livelock. Capture multiple dumps spaced apart and correlate stack traces, CPU, and work-completion metrics.

## 7. What Is Starvation?

Starvation occurs when a thread or task continually fails to obtain resources needed to make progress while other threads keep getting served. A starved thread can be waiting for locks, CPU, worker slots, connections, or any limited resource.

Unlike deadlock, the entire system does not necessarily halt. Overall throughput may still look good, while certain requests suffer extreme latency or never finish.

### 7.1. Starvation from Unfair Locks

A lock that does not enforce FIFO waiting order may let newly arriving threads acquire the lock ahead of a thread that has waited a long time. If this repeats, one thread can be starved.

`ReentrantLock` supports fairness mode:

~~~java
ReentrantLock fairLock = new ReentrantLock(true);
~~~

A fair lock attempts to favor the longest-waiting thread according to the synchronizer's queue policy. This can reduce starvation caused by lock acquisition, yet does not guarantee absolute fairness of the OS CPU scheduler or other resources.

Fair locks can reduce throughput due to higher scheduling overhead and restricting use of already-running threads. Enable fairness only when meaningful fairness is required and measured.

### 7.2. Starvation from Thread Pools

Suppose a pool has two workers. Two parent tasks occupy both workers and then submit child tasks to the same pool and wait on `Future.get()`. The child tasks sit in the queue with no idle worker available to run them.

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

Future<?> parentA = pool.submit(() -> {
    Future<?> child = pool.submit(() -> doChildWork());
    child.get(); // Worker A is held while waiting.
});

Future<?> parentB = pool.submit(() -> {
    Future<?> child = pool.submit(() -> doChildWork());
    child.get(); // Worker B is also held.
});
~~~

If both parents occupy workers and wait for children, no worker remains to run the children. This is thread-starvation deadlock in an executor model, without needing two monitors locking each other.

Remedies:

- Do not block waiting for child tasks on the same bounded pool if the structure can exhaust workers.
- Use asynchronous composition rather than nested `Future.get()` where appropriate.
- Separate executors for different work types when resource isolation is needed.
- Size pools, queues, and rejection policies according to workload.
- Use structured concurrency or task models suited to the JDK and framework in use.

### 7.3. Starvation from Thread Priorities

Java threads have `priority`, yet how the OS/JVM maps priorities depends on the implementation and operating system. Do not rely on thread priority as a mechanism to guarantee fairness or SLAs. A low-priority thread may receive less CPU when many high-priority threads are continually runnable.

### 7.4. Priority Inversion

Priority inversion occurs when a high-priority thread must wait for a lock held by a low-priority thread. If a medium-priority thread continually occupies the CPU, the low-priority thread cannot run fast enough to release the lock, delaying the high-priority thread.

Java `synchronized` and `ReentrantLock` do not provide a portable contract guaranteeing priority inheritance. Keep critical sections short, avoid I/O inside locks, isolate high-priority resources, and measure on the target OS.

## 8. What Is Resource Contention?

Resource contention is competition among multiple threads for the same limited resource. The resource may be a monitor, lock, CPU, memory bandwidth, database connection, file descriptor, socket, queue, or external service.

Contention does not necessarily cause deadlock. Threads still acquire the lock in turn and finish, yet wait times grow as contention rises.

### 8.1. Lock Contention

A lock protects a shared data structure. When too many threads need that lock, threads must wait on one another.

~~~java
private final Object lock = new Object();
private long total;

public void add(long value) {
    synchronized (lock) {
        total += value;
    }
}
~~~

If `add()` is called millions of times from many threads, the lock can become a bottleneck. One thread executes the update while other threads wait for the monitor.

Possible solutions include:

- Reducing time spent inside the critical section.
- Batching multiple updates into one.
- Partitioning data into multiple shards/stripes with separate locks.
- Using concurrent or atomic structures when appropriate.
- Using `LongAdder` for counters with many writers that do not require an instantaneous linearizable snapshot on every read.
- Avoiding a single global lock protecting unrelated states.

Do not replace `synchronized` with lock-free structures simply upon seeing the word "contention". Lock-free structures can be complex, increase allocations, or cause retries; measure first.

### 8.2. CPU Contention

When the number of runnable threads exceeds CPU capacity, threads compete for CPU time and trigger context switching. Adding more threads can worsen the situation if the work is primarily CPU-bound.

Symptoms:

- CPU near saturation.
- High OS run queue.
- Thread dumps showing many `RUNNABLE` threads.
- Throughput not increasing as workers increase.
- Rising context switching and latency.

For CPU-bound tasks, worker counts typically belong near available CPUs and should be tuned via benchmarks. For I/O-bound tasks, higher concurrency may be needed, yet external resources such as connections and queues must be bounded.

### 8.3. Connection Pools and External Resources

For example, many threads contend for a connection pool with only 10 connections. When 100 concurrent requests need the DB, most requests wait to acquire a connection.

Increasing the thread pool does not solve a connection limit; it may only create more waiting threads. Inspect:

- Pool active/idle/pending counts.
- Connection acquisition wait time.
- Connection hold time.
- Query latency and transaction duration.
- Leaked connections or unclosed transactions.
- Database load and limits.

Solutions may include reducing connection hold time, properly closing resources, optimizing queries, limiting concurrency, and sizing the pool to DB capacity. Do not grow the connection pool unboundedly because the database also has limits.

## 9. Designing to Reduce Contention

### 9.1. Shrink Critical Sections

Hold locks only around operations needed to protect invariants. Independent computations, I/O, heavy logging, and callbacks should sit outside the lock whenever possible.

~~~java
Result result;
synchronized (stateLock) {
    result = updateAndSnapshot();
}

publish(result);
~~~

If `publish` requires strict ordering relative to `update`, design an appropriate queue or sequence; never move code outside a lock in a way that breaks invariants.

### 9.2. Reduce Sharing of Mutable State

- Use immutable objects to reduce synchronization needs.
- Partition data by key or shard.
- Use thread confinement when data can belong solely to one worker.
- Pass messages through queues instead of having multiple threads mutate one object.
- Use atomics/adders suited to the read/write semantics.

### 9.3. Choose Data Structures Matching the Workload

| Requirement | Options to consider |
|---|---|
| Single value, atomic updates | `AtomicInteger`, `AtomicLong`, `AtomicReference` |
| Multi-writer counter, aggregate reads | `LongAdder` |
| Concurrently accessed map | `ConcurrentHashMap` |
| Producer/consumer queue | `BlockingQueue` |
| Many readers, few writers | `ReadWriteLock` or `StampedLock` after measuring |
| Thread-exclusive data | Thread confinement or `ThreadLocal` with cleanup |
| Tasks needing cancellation and timeout | Interruptible `Lock`, deadlines, and cancellation |

No structure is always fastest. For example, `ReadWriteLock` has overhead and can starve writers depending on fairness/patterns; `StampedLock` is not reentrant and requires proper optimistic-read handling. Choose semantics first, performance second.

### 9.4. Avoid Holding Resources While Waiting on Other Resources

A request holding a DB connection while waiting on an application lock, while another request holds the lock and waits for a DB connection, can form a dependency cycle. Good design establishes resource acquisition order, limits hold times, and avoids long waits while holding scarce resources.

## 10. Diagnosing with Thread Dumps

Thread dumps are an essential tool for identifying threads that are running, waiting on monitors, waiting on synchronizers, or blocked.

### 10.1. Capturing a Thread Dump with `jcmd`

On HotSpot:

~~~bash
jcmd <pid> Thread.print -l
~~~

Depending on JDK version, you can use:

~~~bash
jstack -l <pid>
~~~

`-l` requests additional lock information supported by the tool. Check `jcmd <pid> help Thread.print` on the actual runtime.

Thread dumps typically display:

- Thread name, ID, and state.
- Current stack trace.
- Monitors the thread is waiting for or holding.
- Ownable synchronizers where supported by the tool/runtime.
- A deadlock section if HotSpot detects an eligible monitor/ownable-synchronizer cycle.

### 10.2. Recognizing Thread States

| State | Common meaning | What to investigate? |
|---|---|---|
| `RUNNABLE` | Running or ready to run; may be executing native/I/O depending on context | CPU, stack trace, loops, OS scheduler |
| `BLOCKED` | Waiting for an intrinsic monitor to enter `synchronized` | Which thread holds the monitor and where |
| `WAITING` | Waiting indefinitely on a condition, e.g., `wait`, `join`, `park` | Who will wake it; which dependency must complete |
| `TIMED_WAITING` | Waiting with a timeout, e.g., `sleep`, timed wait, or park | Are timeouts reasonable; is there a retry loop |

You cannot conclude deadlock from a single `BLOCKED` thread. A thread can wait briefly for a lock and continue normally. Inspect the owner, the wait chain, and all related threads.

### 10.3. Reading the Deadlock Section in a Dump

HotSpot may print a section similar to:

~~~text
Found one Java-level deadlock:
=============================
"thread-first":
  waiting to lock monitor ... (object ...)
  which is held by "thread-second"

"thread-second":
  waiting to lock monitor ... (object ...)
  which is held by "thread-first"
~~~

Exact wording varies by version. Read in order:

1. Thread names in the cycle.
2. Monitors or synchronizers each thread is waiting for.
3. Threads currently owning those resources.
4. Stack frames at the lock acquisition sites.
5. Cross-reference threads to reconstruct lock acquisition order in code.

### 10.4. Capturing Multiple Thread Dumps

If starvation or contention is suspected, a single dump is usually insufficient. Capture several dumps a few seconds apart and compare:

- Are threads stuck at the exact same wait location?
- Are threads continually running a retry loop?
- Is the count of `BLOCKED` threads growing?
- Does the same lock have many waiters?
- Which thread holds the lock across multiple snapshots?
- Are queues and tasks still completing?

In a fixed deadlock, threads in the cycle generally retain identical wait states across multiple dumps. Under contention, owners and waiters change over time.

## 11. Detecting Deadlock with `ThreadMXBean`

The Java Management API can detect certain forms of deadlock inside the JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockCheck {
    public static void check() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null || ids.length == 0) {
            System.out.println("No monitor/ownable-synchronizer deadlock found");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            System.out.println(info);
        }
    }
}
~~~

`findDeadlockedThreads()` searches for cycles involving monitors and ownable synchronizers supported by JVM detection. `findMonitorDeadlockedThreads()` focuses only on monitors.

If the API returns `null`, it only means no deadlock within the scope checked by the API was found at the moment of the call. It does not prove the entire application has no logical deadlock, such as two tasks waiting on each other's `Future` or an external-service dependency cycle.

Periodic checks can run in diagnostic endpoints or health tooling, though avoid calling them too frequently on large systems without evaluating overhead.

## 12. Using Java Flight Recorder to Find Contention

JFR records runtime events over time and can help pinpoint where threads wait on monitors, park, or perform synchronization.

Start a recording on a running HotSpot process:

~~~bash
jcmd <pid> JFR.start name=contention-study settings=profile duration=120s filename=contention-study.jfr
~~~

Inspect summary and metadata:

~~~bash
jfr summary contention-study.jfr
jfr metadata contention-study.jfr
~~~

Useful events depending on JDK and recording settings:

- `jdk.JavaMonitorEnter`: wait/duration related to entering a Java monitor.
- `jdk.JavaMonitorWait`: `Object.wait` activity.
- `jdk.ThreadPark`: thread parking, often tied to synchronizers or blocking utilities.
- `jdk.ThreadCPULoad`: thread/process CPU load on supported releases.
- Allocation, socket, file, and execution sample events for correlating root causes.

Print specific events if present in the recording:

~~~bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark contention-study.jfr
~~~

Event names, fields, and recording thresholds depend on the JDK/profile. Check `jfr metadata` before concluding an event does not exist. The profile configuration may skip very brief waits to reduce overhead; for finer analysis, use an appropriate configuration in staging and watch file size.

JFR helps locate locks or call paths causing waits; it does not replace building a wait-for graph when confirming deadlock.

## 13. Measuring Contention at the Application Level

Beyond thread dumps/JFR, you need metrics reflecting work progress:

- Request throughput and latency percentiles (p50, p95, p99).
- Running task counts, waiting task counts, and queue depth.
- Lock or connection acquisition time.
- Lock/connection hold time.
- Counts of timeouts, retries, rollbacks, and cancellations.
- Busy/idle worker counts and task queue wait time.
- CPU utilization, run queue, and context switching.
- Counts of `BLOCKED`, `WAITING`, and `RUNNABLE` threads across snapshots.

A system with steady throughput yet spiking p99 may have starvation or localized contention. A system with high CPU yet flat completion rate may be livelocking or retrying excessively. A system with a group of threads waiting in a cycle may be deadlocked.

### 13.1. Lock Wait Time and Lock Hold Time

These two metrics have distinct meanings:

- **Wait time:** duration from when a thread wants the lock until it acquires it.
- **Hold time:** duration the thread holds the lock before releasing it.

High wait time can result from many waiters or an owner holding the lock too long. High hold time usually points to an overly broad critical section, I/O or callbacks inside the lock, or a thread paused while holding the lock.

Measuring these two metrics around critical locks helps pinpoint which lock is the bottleneck. Avoid adding synchronous logging inside the critical section itself because instrumentation can alter the very contention you are measuring.

## 14. Symptom-Driven Investigation Workflows

### 14.1. When Deadlock Is Suspected

1. Capture a thread dump with `jcmd <pid> Thread.print -l`.
2. Look for JVM-reported deadlocks or `BLOCKED`/synchronizer-waiting threads.
3. Record owners and waiters for each lock.
4. Build the wait-for graph.
5. Cross-reference stack traces with code paths acquiring multiple locks.
6. Check for callbacks, I/O, `Future`s, and external resources held inside locks.
7. Fix with consistent lock ordering, timeouts, interruption, or ownership redesign.
8. Create repeated concurrent tests to verify the cycle is gone.

### 14.2. When Livelock Is Suspected

1. Capture multiple thread dumps and JFR during the incident window.
2. Identify `RUNNABLE` threads looping over the same call path.
3. Track retries, conflicts, rollbacks, yields, and completion counts.
4. Check whether tasks share identical retry intervals or symmetric reactions.
5. Add backoff, jitter, retry limits, or tie-breaking so one side wins.
6. Verify completion rate rises and retry rate drops.

### 14.3. When Starvation Is Suspected

1. Identify which requests/tasks are waiting long and which resources they need.
2. Compare progressing threads/tasks with starved threads/tasks.
3. Check lock fairness, thread priorities, pool queues, and worker utilization.
4. Check whether some tasks occupy workers too long or block waiting on child tasks.
5. Isolate workload types, bound queues, avoid nested blocking, and adjust fairness where needed.
6. Verify p99 and per-task-group wait times after the fix.

### 14.4. When Contention Is Suspected

1. Measure throughput, latency, queue depth, and resource wait times.
2. Use JFR to pinpoint monitor/park events and call paths.
3. Use thread dumps to find lock owners and waiters.
4. Identify the actual limiting resource: CPU, monitor, connection, I/O, or queue.
5. Shrink critical sections, reduce sharing, partition data, or tune concurrency.
6. Benchmark on representative workloads and verify both throughput and tail latency.

## 15. Practice Exercises

### Exercise 1: Reproduce and Read a Deadlock

1. Compile `DeadlockDemo` from section 3.
2. Run it in an isolated test JVM.
3. Obtain the PID using `jcmd`.
4. Run `jcmd <pid> Thread.print -l`.
5. Identify the two threads, two monitors, and wait cycle.
6. Fix the code so all threads acquire `LOCK_A` before `LOCK_B`.
7. Re-run repeatedly and verify the program terminates.

### Exercise 2: Experiment with Timeouts on `ReentrantLock`

1. Create two `ReentrantLock` instances.
2. Create two threads acquiring the two locks in reverse order.
3. Use `tryLock(timeout, unit)` instead of unbounded `lock()`.
4. If the second lock cannot be acquired, release the first lock in `finally`.
5. Add jittered backoff before the next attempt.
6. Bound total retry attempts or set a deadline.
7. Measure successes, timeouts, and completion time.

This exercise demonstrates that timeouts break infinite waits, yet uncoordinated retries can still induce livelock.

### Exercise 3: Reproduce Thread-Pool Starvation

1. Create a fixed thread pool with two workers.
2. Submit two parent tasks; each submits a child task to the same pool and waits on `Future.get()`.
3. Observe both workers held while child tasks sit in the queue.
4. Capture a thread dump showing both workers waiting.
5. Fix using asynchronous composition or a separate executor for child work.
6. Confirm tasks complete and the queue is no longer stuck.

### Exercise 4: Measure Contention

1. Build a multi-threaded benchmark updating a single counter protected by one lock.
2. Measure throughput and latency as thread count increases.
3. Compare a single global lock against sharded counters or `LongAdder` where semantics allow.
4. Capture JFR and inspect monitor enter/park events.
5. Capture thread dumps under high load.
6. Explain the trade-offs among throughput, consistency, and read cost.

Do not compare data structures unless they provide matching semantics. For example, `LongAdder.sum()` is not a linearizable snapshot like `AtomicLong.get()` in all concurrent situations.

## 16. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| Every `BLOCKED` thread is deadlocked | `BLOCKED` only indicates waiting for a monitor; you must confirm a cycle |
| Deadlock always causes high CPU | Deadlocked threads normally wait and may consume very little CPU |
| High CPU means livelock | It can also be heavy computation, spinning, or legitimate load; check completion |
| Timeouts automatically fix deadlock | Synchronized retries can turn deadlock into livelock |
| Fair locks guarantee zero starvation | Lock fairness does not guarantee OS CPU scheduling or all resources |
| Increasing the thread pool always increases throughput | It can increase contention, queuing, and starvation |
| A single thread dump suffices to conclude starvation | Multiple snapshots and progress metrics are needed |
| `ThreadMXBean` detects every logical deadlock | It only detects lock cycles within JVM-supported scope |
| `ReentrantLock` automatically unlocks on exception | You must call `unlock` in `finally` |
| Holding locks during I/O is harmless | I/O prolongs lock hold time and can create dependency cycles |

## Key Takeaways

Deadlock is a resource-wait cycle; prevent it by breaking at least one necessary condition, usually by enforcing lock acquisition order and avoiding holding locks while calling external code. Livelock is continuous activity with no progress; backoff, jitter, and retry limits reduce repeated collisions. Starvation is a thread or task failing to receive enough resources while other tasks keep running; examine fairness, pools, and schedulers. Resource contention increases wait times and lowers throughput; identify the bottleneck resource before optimizing. Use thread dumps and `ThreadMXBean` to locate lock cycles, JFR to measure wait times, application metrics to track progress, and multiple snapshots to distinguish persistent incidents from normal transient waits.
