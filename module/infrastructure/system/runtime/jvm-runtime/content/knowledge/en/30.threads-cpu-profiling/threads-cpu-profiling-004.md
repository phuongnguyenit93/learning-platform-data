# Identifying `BLOCKED`, Park, Wait, and Lock Contention

An incomplete thread task might be waiting to enter a `synchronized` block, waiting on a condition via `Object.wait()`, parked by `LockSupport`/AQS, or waiting on an external resource. These states can look alike at the request-latency level, yet they differ in mechanism, lock ownership, and how the thread wakes up.

In Java, `BLOCKED` has a narrow meaning: the thread is waiting to acquire an intrinsic monitor to enter or re-enter a `synchronized` region. `WAITING` and `TIMED_WAITING` describe other waiting forms such as `Object.wait()`, `Thread.join()`, `LockSupport.park()`, or `sleep`. Explicit locks like `ReentrantLock` typically use AQS and `LockSupport.park()` to put threads to sleep; consequently, threads waiting on a `ReentrantLock` usually appear as `WAITING`/`TIMED_WAITING` rather than `BLOCKED`.

Accurately distinguishing these helps locate the lock owner, understand when monitors are released and reacquired, detect lock contention/deadlocks, and avoid confusing park/wait with I/O. Combine thread dumps, CPU time, JFR events, and application metrics within the same time window.

This lesson belongs to the **Threads and CPU Profiling** chapter of module RUNTIME_JVM_RUNTIME. It focuses on monitor mechanics, `wait`/`notify`, `park`/`unpark`, explicit locks, lock contention, stall types, and JVM diagnostic workflows.

## 1. Distinguishing Waiting States

### 1.1 `BLOCKED`

A thread is in `BLOCKED` state when waiting to acquire an intrinsic monitor lock to enter a `synchronized` method/block, or when reacquiring the monitor after being woken from `Object.wait()`.

Example:

~~~java
private final Object lock = new Object();

void update() {
    synchronized (lock) {
        updateSharedState();
    }
}
~~~

If thread A holds the monitor lock and thread B calls `update()`, B must wait for the monitor. Thread B can appear as `BLOCKED`. When A exits the `synchronized` region or releases the monitor, a waiting thread can acquire it.

`BLOCKED` does not mean a thread is blocked on every kind of I/O or lock implementation. It is specifically the Java state tied to intrinsic monitors.

### 1.2 `WAITING`

A thread is in `WAITING` when waiting on another action without a timeout. Common cases:

- `Object.wait()` without timeout.
- `Thread.join()` without timeout.
- `LockSupport.park()` without timeout.

A thread in `WAITING` does not necessarily hold CPU. With `Object.wait()`, the thread has released the monitor on which it called `wait`. With `LockSupport.park()`, the thread remains parked until given a permit, interrupted, or another condition causes `park` to return.

### 1.3 `TIMED_WAITING`

A thread is in `TIMED_WAITING` when waiting with a time limit. Examples:

- `Thread.sleep(duration)`.
- `Object.wait(timeout)`.
- `Thread.join(timeout)`.
- `LockSupport.parkNanos()` or `parkUntil()`.
- Certain timed acquire operations in concurrent utilities.

When the timeout expires, the thread becomes eligible to continue, yet still needs the scheduler to grant CPU and may have to reacquire a lock before proceeding.

### 1.4 `RUNNABLE` Does Not Mean Running

`RUNNABLE` can cover threads actively executing or ready to run. Some native I/O paths can also be represented as `RUNNABLE`. Therefore, never infer CPU utilization from `Thread.State` alone.

### 1.5 Comparison Table

| State/mechanism | Why does the thread stop progressing? | Does it keep the awaited monitor? | How does it resume? |
|---|---|---|---|
| `BLOCKED` | Waiting for intrinsic monitor | Does not own the contended monitor | Acquires monitor after owner releases |
| `Object.wait` | Waiting for `notify`/`notifyAll`, interrupt, or timeout | Releases the monitor it waited on | Woken, then must reacquire monitor |
| `LockSupport.park` | Waiting for permit, interrupt, or return condition | Does not automatically release other monitors | `unpark` grants permit; then scheduled |
| `Thread.sleep` | Waiting for duration to elapse or interrupt | Keeps any owned monitors | Time expires or interrupted |
| Blocking I/O | Waiting on OS/peer/device | Does not automatically release held Java monitors | I/O completes, times out, or errors |

A thread waiting on I/O inside a `synchronized` block can still hold the monitor and cause other threads to become `BLOCKED`. This is a common way slow external operations propagate contention throughout an application.

## 2. Intrinsic Monitors and `synchronized`

### 2.1 Every Object Has a Monitor

From the Java language perspective, every object can serve as a monitor for `synchronized`. When a thread enters a `synchronized` block on an object, it must own that monitor. A given monitor can have only one owner at a time.

~~~java
private final Object stateLock = new Object();
private int count;

void increment() {
    synchronized (stateLock) {
        count++;
    }
}
~~~

Threads calling `increment()` enter the critical section protected by `stateLock` one at a time. Code outside `synchronized` can run in parallel; the critical section on the same monitor is serialized.

### 2.2 `synchronized` Methods

A `synchronized` instance method locks the monitor of `this`:

~~~java
public synchronized void refresh() {
    // protected by the monitor of this
}
~~~

A `synchronized` static method locks the corresponding `Class` object:

~~~java
public static synchronized void reload() {
    // protected by the monitor of ReloadService.class
}
~~~

These two monitors are distinct. An instance `synchronized` method does not automatically lock the same monitor as a static `synchronized` method on the same class.

### 2.3 Reentrant Monitors

Intrinsic monitors are reentrant: a thread already owning a monitor can re-enter a `synchronized` region on the same monitor without deadlocking itself. Each nested entry increments the ownership count; the monitor is released when the matching exits complete.

~~~java
synchronized (stateLock) {
    updateInternal(); // updateInternal may also be synchronized on stateLock
}
~~~

Reentrancy does not allow another thread into the critical section concurrently. It only allows the current owner to re-enter the monitor.

### 2.4 Where Is a Monitor Released?

A monitor is released when the thread exits the corresponding `synchronized` method or block, whether normally or via an exception. A monitor is not automatically released when a thread:

- Calls `Thread.sleep()` inside `synchronized`.
- Performs blocking I/O inside `synchronized`.
- Calls a slow method that does not exit the `synchronized` region.

Holding a monitor during `sleep` or I/O can leave many other threads `BLOCKED` for the entire wait duration.

### 2.5 Critical Sections Should Be Short and Well-Scoped

~~~java
Result result;
synchronized (stateLock) {
    Snapshot snapshot = copyState();
    result = calculateSmallResult(snapshot);
}
sendToRemoteService(result);
~~~

This example moves the remote operation outside the monitor. Ensure the snapshot is sufficiently consistent per business requirements; code cannot be mechanically moved outside a lock if it relies on invariants that must remain protected.

## 3. `Object.wait()`, `notify()`, and `notifyAll()`

### 3.1 `wait` Must Be Called While Owning the Monitor

`Object.wait()` must be called by a thread owning the object's monitor. Otherwise, the JVM throws `IllegalMonitorStateException`.

~~~java
synchronized (queue) {
    while (queue.isEmpty()) {
        queue.wait();
    }
    return queue.remove();
}
~~~

When calling `wait()`, the thread places itself in the object's wait set and releases that monitor. Another thread can acquire the monitor, alter the condition, and call `notify`/`notifyAll`.

### 3.2 `notify` Does Not Transfer Monitor Ownership

~~~java
synchronized (queue) {
    queue.add(item);
    queue.notifyAll();
}
~~~

`notify()` wakes one waiting thread in the wait set; `notifyAll()` wakes all waiting threads. A woken thread does not own the monitor immediately. It must wait for the notifier to exit the `synchronized` region and then compete to reacquire the monitor.

Thus, `notify` is not a direct lock handoff. It only makes waiting threads eligible to contend for the monitor again.

### 3.3 Always Check the Condition in a `while` Loop

Use `while` instead of `if`:

~~~java
synchronized (queue) {
    while (queue.isEmpty()) {
        queue.wait();
    }
    Item item = queue.remove();
}
~~~

There are three reasons:

- Spurious wakeups: `wait` may return without a corresponding notification.
- `notifyAll` wakes multiple threads, yet only one thread can remove the first item.
- The condition may change before the woken thread reacquires the monitor.

The thread must re-verify the predicate after reacquiring the lock. This is a fundamental rule of condition waiting.

### 3.4 Interrupts and Timeouts

`wait()` can terminate due to `notify`/`notifyAll`, timeout, or interrupt. When `InterruptedException` is thrown, the thread's interrupt status is cleared. Code must decide whether to propagate the exception or restore interrupt status:

~~~java
try {
    synchronized (queue) {
        while (queue.isEmpty()) {
            queue.wait();
        }
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

The example illustrates restoring the interrupt flag; in real code, place exception handling in line with the task's lifecycle.

### 3.5 `notify` or `notifyAll`?

`notify()` can reduce the number of threads woken at once, but is safe only when the design guarantees an eligible thread wakes and wait conditions are not mixed in a way that causes starvation. `notifyAll()` ensures every waiter gets a chance to recheck its condition, though it can create wakeup contention if many threads compete for the monitor.

With multiple wait conditions or complex producer/consumer flows, `BlockingQueue`, `ReentrantLock` with multiple `Condition`s, or higher-level concurrency abstractions are usually easier to control.

## 4. `LockSupport.park()` and `unpark()`

### 4.1 `park` Puts a Thread into a Waiting State

`LockSupport.park()` makes the current thread wait until a permit is available, it is interrupted, or `park` returns for another reason. In thread dumps, the thread usually appears in `WAITING`. Overloads with timeouts typically result in `TIMED_WAITING`.

~~~java
LockSupport.park();
~~~

`park()` requires no monitor ownership and does not automatically release any monitors the thread holds. Therefore, never park while holding a lock that another thread needs to grant the permit or fulfill the condition.

### 4.2 `unpark` Grants One Permit

~~~java
LockSupport.unpark(worker);
~~~

`unpark(thread)` grants a permit to the target thread if one is not already present. Permits are binary, not unbounded counters: multiple `unpark` calls before `park` do not accumulate into multiple wakeups.

If `unpark` happens before `park`, the permit is retained so the next `park` can return immediately. This avoids certain races between a signal and the moment a thread begins waiting.

### 4.3 `park` Can Return Early

`park()` can return due to a permit, an interrupt, or a spurious return. Therefore, code must check its condition in a loop:

~~~java
while (!ready) {
    LockSupport.park(this);
}
~~~

If interruption is used for cancellation, define how interrupt status is handled so you do not inadvertently spin-call `park` while the interrupt flag remains set.

### 4.4 `park` Is Not Equivalent to `wait`

| Characteristic | `Object.wait()` | `LockSupport.park()` |
|---|---|---|
| Monitor requirement | Must own object's monitor | No monitor required |
| Monitor release | Releases awaited monitor | Does not release other monitors |
| Wakeup | `notify`/`notifyAll` on same object, timeout, interrupt | `unpark` thread, interrupt, or spurious return |
| Typical state | `WAITING`/`TIMED_WAITING` | `WAITING`/`TIMED_WAITING` |
| Condition check | Must recheck after reacquiring monitor | Must recheck after `park` returns |

`park` is a foundational primitive for many synchronizers. By itself it does not provide mutual exclusion, ownership, or full condition protocols.

## 5. Explicit Locks and AQS

### 5.1 `ReentrantLock`

`ReentrantLock` provides explicit lock/unlock operations:

~~~java
private final ReentrantLock lock = new ReentrantLock();

void update() {
    lock.lock();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

`unlock` must live in `finally` so the lock is released even if code inside the critical section throws an exception. Forgetting `unlock` can leave other threads waiting indefinitely.

### 5.2 Threads Waiting on `ReentrantLock` Can Show `WAITING`

`ReentrantLock` builds on `AbstractQueuedSynchronizer` (AQS) in standard JDK implementations. Threads failing to acquire the lock can be enqueued in the synchronizer queue and parked via `LockSupport`. Consequently, threads waiting on explicit locks usually show `WAITING`/`TIMED_WAITING` rather than `BLOCKED`.

This explains why a low `BLOCKED` count does not prove an application has no lock contention. Always inspect `WAITING`/`TIMED_WAITING` stacks and ownable synchronizers in thread dumps.

### 5.3 `tryLock` and Timed Acquisition

~~~java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    recordContention();
}
~~~

`tryLock()` returns immediately without waiting if the lock is unavailable. The `tryLock(timeout, unit)` overload waits up to the timeout and can throw `InterruptedException`. Timed acquisition helps bound wait time, but timeouts must be handled per business logic; do not silently drop important updates.

### 5.4 Fair and Non-Fair Locks

`ReentrantLock` can be constructed with a fairness policy. Fair locks attempt to grant locks in arrival order, reducing some long-wait starvation cases at the cost of potentially lower throughput. Non-fair locks may allow a newly arriving thread to barge ahead of queued threads, often improving throughput without guaranteeing FIFO order.

Fairness does not guarantee system-wide absence of starvation; the scheduler, timeouts, cancellations, and other locks still influence progress.

### 5.5 `ReadWriteLock` and `StampedLock`

`ReentrantReadWriteLock` allows multiple readers to hold the read lock concurrently while writers require exclusive access. It fits read-heavy, write-light workloads with appropriate critical section durations. Writer starvation/fairness depends on policy.

`StampedLock` supports optimistic reads and other lock modes, yet is not reentrant and requires careful stamp handling. It is a specialized tool; do not replace simple locks without measuring and understanding memory semantics.

### 5.6 `Semaphore` Is Not Typical Lock Ownership

`Semaphore` manages permits for a bounded resource. Threads acquire a permit and release it when finished, but semaphores do not tie ownership to a specific thread like `ReentrantLock`. Use semaphores to limit concurrency, not by default as a drop-in replacement for mutual exclusion protecting invariants.

## 6. Lock Contention

### 6.1 How Does Contention Form?

Contention occurs when multiple threads need the same lock over overlapping intervals. Only one thread can enter a critical section protected by an exclusive lock; remaining threads must wait.

~~~text
Thread A:  [ acquire ] [ critical section ] [ release ]
Thread B:       [ wait ................. ] [ acquire ]
Thread C:           [ wait ............. ] [ acquire ]
                         same lock
~~~

If the critical section is short and contention is low, the cost may be small. As waiter count, lock hold duration, or acquire frequency grows, throughput can become limited by this serialized code path.

### 6.2 Signs of Contention

- Many threads `BLOCKED` on the same monitor.
- Many threads `WAITING`/`TIMED_WAITING` with stacks in `ReentrantLock`/AQS/`LockSupport`.
- JFR records significant `JavaMonitorEnter` or `ThreadPark` durations.
- Rising blocked count/time or waited count/time.
- CPU is not necessarily high; threads waiting on locks usually do not run.
- Throughput drops as concurrency rises, while latency and queues grow.

One thread dump is just a snapshot. Capture multiple dumps and look for repeating lock identities/owners; use JFR to measure wait times across the entire window.

### 6.3 Long Critical Sections

Operations that lengthen critical sections include:

- Network, database, or file I/O.
- Invoking callbacks or uncontrolled external code.
- Heavy data computation.
- Waiting on another future, queue, or semaphore.
- Synchronous logging or serializing large payloads.

When possible, prepare data outside the lock and perform only minimal state updates inside. Preserving invariants comes first: shortening a lock must not allow inconsistent state updates.

### 6.4 Lock Convoys

A lock convoy occurs when many threads line up behind a lock guarding a serialized critical section. When the owner releases the lock, waiters are woken and contend for it; scheduler overhead and context switching can degrade throughput.

A lock convoy typically manifests as a long waiter queue, rising wait time, and a single serialization bottleneck. Adding threads usually lengthens the queue without speeding up the critical section.

### 6.5 Too Coarse or Too Fine Granularity

- Overly coarse locks guard unrelated state, forcing independent threads to wait on one another.
- Overly fine locks increase lock counts, coordination overhead, and risk of lock-order deadlocks.

Choose lock scope based on the invariants and data needing protection. Consider partitioning/sharding by key, immutable snapshots, or concurrent collections where suitable.

### 6.6 Lock Contention and CPU Saturation

Monitor contention usually leaves waiters consuming little CPU, though the owner can still use CPU inside the critical section. If the critical section contains a busy loop, contention and CPU saturation can appear together.

Do not assume low CPU means no lock bottleneck. Conversely, high CPU does not prove lock contention; find the owner and inspect the stack holding the lock.

## 7. Forms of Stalls and Prolonged Waiting

### 7.1 Deadlock

Deadlock occurs when threads form a circular resource-wait cycle in which no thread can advance.

Two-lock example:

~~~java
// Thread A
synchronized (lockA) {
    synchronized (lockB) {
        updateA();
    }
}

// Thread B
synchronized (lockB) {
    synchronized (lockA) {
        updateB();
    }
}
~~~

If A holds `lockA` and waits for `lockB` while B holds `lockB` and waits for `lockA`, neither can continue. This is lock-order inversion.

### 7.2 Preventing Deadlocks with Consistent Lock Ordering

If multiple locks must be acquired together, establish a global ordering and follow it across all code paths. Every path needing both locks must acquire `lockA` before `lockB`. Stable IDs can be used to order locks across multiple objects. Avoid invoking callbacks or uncontrolled external code while holding multiple locks.

### 7.3 Starvation

Starvation occurs when a thread repeatedly fails to obtain the resources or CPU required to make progress. It can happen due to:

- Non-fair locks continually favoring newly arriving threads.
- One thread holding a lock too long or repeatedly reacquiring it.
- Unsuitable thread priorities/scheduler behavior.
- A group of tasks monopolizing a worker pool or semaphore permits.

Starvation differs from deadlock: other threads can continue advancing, while a specific thread is starved.

### 7.4 Livelock

Livelock occurs when threads stay active and react to one another without making useful progress. For example, two workers repeatedly yield locks to each other and retry simultaneously in an endless loop.

Livelock can consume substantial CPU, unlike deadlock which usually blocks/waits. Randomized backoff, retry budgets, and asymmetric tie-breaking can break the loop.

### 7.5 Long Waits Are Not Always Deadlocks

Threads can wait long periods because of slow downstream services, empty queues, large timeouts, or conditions that are never signaled. To classify something as a deadlock, identify an unbreakable wait cycle rather than just seeing a thread `WAITING` for a long time.

## 8. Visibility and Happens-Before in Thread Coordination

### 8.1 Locks Are Not Only for Mutual Exclusion

`synchronized` and locks with memory semantics also establish visibility guarantees. An unlock/release operation on a lock happens-before a subsequent successful lock/acquire on the same lock per that mechanism's contract.

This ensures the thread acquiring the lock afterward observes updates published before the prior thread released the lock, under the Java Memory Model.

### 8.2 `synchronized` Protects Invariants

~~~java
final class Account {
    private int balance;

    synchronized void deposit(int amount) {
        balance += amount;
    }

    synchronized int balance() {
        return balance;
    }
}
~~~

Both reads and writes of `balance` use the same monitor. Beyond mutual exclusion, monitor release/acquire ensures cross-thread visibility of updates.

If a thread reads `balance` without using the same synchronization or another visibility mechanism, the code can suffer a data race. Hardware-level atomicity of an `int` does not automatically guarantee visibility or business invariant consistency.

### 8.3 Wait Conditions and State Variables

In `wait`/`notify`, updating and checking the predicate must be protected by the same monitor:

~~~java
private final Object monitor = new Object();
private boolean ready;

void signalReady() {
    synchronized (monitor) {
        ready = true;
        monitor.notifyAll();
    }
}

void awaitReady() throws InterruptedException {
    synchronized (monitor) {
        while (!ready) {
            monitor.wait();
        }
    }
}
~~~

The monitor guarantees visibility and coordinates checking the condition with waiting. `notify` does not replace updating the predicate; the waiter always rechecks `ready`.

### 8.4 `LockSupport` and Publication

`park`/`unpark` is a thread-coordination primitive, yet code must still design visibility properly per API memory effects and usage protocols. For shared state, use `volatile`, `Atomic*`, or appropriate locks; do not assume calling `unpark` makes every field safe unless the memory ordering relationship is established.

### 8.5 Interrupt Is a Signal, Not a Force-Stop

`Thread.interrupt()` sets the interrupt status or causes certain blocking methods to throw `InterruptedException`. It does not forcibly halt a thread at an arbitrary instruction.

Code needs a cancellation protocol:

- Check `Thread.currentThread().isInterrupted()` at suitable points.
- Propagate `InterruptedException` if the method can declare it.
- If catching without propagating, restore interrupt status when appropriate.
- Clean up resources in `finally`/`try-with-resources`.

Do not swallow `InterruptedException` and keep waiting indefinitely; that can prevent shutdown or cancellation from working.

## 9. Measuring Blocked and Waited Time with `ThreadMXBean`

### 9.1 Thread Contention Monitoring

`ThreadMXBean` can report blocked count/time and waited count/time per thread. Some runtimes require enabling contention monitoring:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean mx = ManagementFactory.getThreadMXBean();
if (mx.isThreadContentionMonitoringSupported()
        && !mx.isThreadContentionMonitoringEnabled()) {
    mx.setThreadContentionMonitoringEnabled(true);
}

long id = Thread.currentThread().threadId();
ThreadInfo info = mx.getThreadInfo(id);
if (info != null) {
    long blockedCount = info.getBlockedCount();
    long blockedMillis = info.getBlockedTime();
    long waitedCount = info.getWaitedCount();
    long waitedMillis = info.getWaitedTime();
}
~~~

`threadId()` was introduced in Java 19; older JDKs can use `getId()`. Time values may return `-1` if unsupported or monitoring is disabled. Verify behavior on your running JDK/vendor.

### 9.2 Meaning of the Metrics

- `blockedCount`: number of times the thread entered `BLOCKED` since thread start or the corresponding counter reset.
- `blockedTime`: total time the thread spent in `BLOCKED` in milliseconds when contention monitoring is supported.
- `waitedCount`: number of times the thread entered `WAITING`/`TIMED_WAITING` per the API definition.
- `waitedTime`: total time spent in those waiting states.

Waited time does not automatically mean lock contention. It can include `park`, `sleep`, `join`, and `wait`. To determine the cause, inspect stacks and event types.

### 9.3 Taking Deltas Over a Measurement Window

Record counters at the start and end of a window and compute deltas. Rapidly rising counters during high load can indicate growing contention/waiting, though they must be compared against request count and throughput. A daemon thread normally waiting on a queue can accumulate high waited time without being a bottleneck.

### 9.4 `ThreadInfo` and Lock Owner

`ThreadInfo` can provide lock name, lock owner name/ID, stack trace, and held monitors/synchronizers depending on the API and snapshot call. This forms the basis for linking waiters to owners, though snapshots can change right after being read.

Do not rely on cumulative counters since JVM startup to explain a recent incident without taking time-window deltas.

## 10. Reading Thread Dumps to Find the Lock Owner

### 10.1 Taking the Dump

~~~bash
jcmd <pid> Thread.print -l
~~~

The `-l` option requests extra lock information, including ownable synchronizers as supported by the JVM. Save files with timestamp, PID, JDK version, and load conditions.

### 10.2 Signs of Monitor Contention

Illustrative example:

~~~text
"worker-12" #84 ... BLOCKED
   at com.example.Cache.update(Cache.java:42)
   - waiting to lock <0x00000000abc123>

"worker-3" #75 ... RUNNABLE
   at com.example.Cache.rebuild(Cache.java:88)
   - locked <0x00000000abc123>
~~~

`worker-12` is waiting on the monitor matching the lock held by `worker-3`. Inspect what `worker-3` is doing inside the critical section and why it holds the lock so long.

### 10.3 Signs of Explicit Locks / AQS

Threads waiting on a `ReentrantLock` may show stack frames such as:

~~~text
java.util.concurrent.locks.LockSupport.park
java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire
java.util.concurrent.locks.ReentrantLock.lock
com.example.Cache.update
~~~

In the dump you may see the ownable synchronizer held by another thread. Filtering only for `BLOCKED` state will miss these waiters.

### 10.4 Finding the Owner and Critical Section

1. Pick a waiter whose stack relates to slow requests.
2. Record the lock identity and owner if provided by the dump.
3. Locate the owner thread and read its entire stack.
4. Determine whether the owner is computing, performing I/O, waiting on another lock, or running a callback.
5. Check whether many waiters share the same lock identity.
6. Repeat the dump after an interval to verify whether the owner/waiters persist.

If the owner changes continuously while the waiter queue stays long, it may be a lock convoy or a critical section serialized too frequently.

### 10.5 Deadlock Reports

HotSpot can print a Java-level deadlock detection section in thread dumps. Inspect the threads, monitors/synchronizers, and lock owners in the cycle. Even if no deadlock report appears, starvation, lock convoys, or unsignaled wait conditions can still exist.

The deadlock detector does not replace lock-lifecycle analysis; it only detects cycles that the runtime supports identifying.

## 11. Analyzing Lock Contention with Java Flight Recorder

### 11.1 Starting a Recording

~~~bash
jcmd <pid> JFR.start name=lock-contention settings=profile duration=5m filename=/var/tmp/lock-contention.jfr
~~~

Inspect the recording:

~~~bash
jcmd <pid> JFR.check
jfr summary /var/tmp/lock-contention.jfr
~~~

A `profile` recording can capture execution samples, monitor contention, parks, and other runtime events. Events, thresholds, and stack traces depend on the JDK/settings.

### 11.2 Events to Inspect

| JFR event | Diagnostic meaning |
|---|---|
| `jdk.JavaMonitorEnter` | Wait duration to enter an intrinsic monitor when contention is recorded. |
| `jdk.JavaMonitorWait` | Time spent in `Object.wait()` per supported event. |
| `jdk.ThreadPark` | Thread parking via `LockSupport` or park-based synchronizers. |
| `jdk.ExecutionSample` | Stacks of executing threads, useful to see what the owner is doing. |
| `jdk.ThreadCPULoad` | Per-thread CPU load on supported runtimes. |

Some duration events have thresholds. If wait times are shorter than the threshold, events may not be emitted. Absence of events does not prove absence of contention.

### 11.3 Printing Relevant Events

~~~bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.ExecutionSample /var/tmp/lock-contention.jfr
~~~

If your runtime does not recognize an event, inspect metadata via `jfr metadata` or open the recording in JDK Mission Control. Event names and fields can vary by version/vendor.

### 11.4 Reading `JavaMonitorEnter`

`JavaMonitorEnter` helps identify intrinsic monitor waits exceeding the event threshold. Inspect duration, stack trace, thread, and monitor class/object if provided by the recording. Group by call site or monitor to pinpoint the contended critical section.

### 11.5 Reading `JavaMonitorWait`

`JavaMonitorWait` reflects threads waiting inside `Object.wait()`. Distinguish:

- Long wait durations may indicate the condition has not occurred.
- Frequent short wait durations may indicate timed-wait polling.
- After notification, the thread must still reacquire the monitor; reacquisition time can appear as separate monitor contention.

### 11.6 Reading `ThreadPark`

`ThreadPark` exposes threads parked by `LockSupport` and synchronizers. If the stack passes through AQS/`ReentrantLock`, this may be explicit lock contention. If the stack passes through an executor, queue, or future, the thread may simply be waiting for tasks or completion normally.

Do not classify every `ThreadPark` as lock contention. Read the stack trace, blocker object, and application context.

## 12. Combining `ThreadMXBean`, Thread Dumps, and JFR

| Source | Primary question |
|---|---|
| `Thread.State` | Which state is the thread in at snapshot time? |
| `ThreadInfo` lock owner | Who holds the monitor or ownable synchronizer? |
| `blockedCount`/`blockedTime` | How often and how long was the thread `BLOCKED`? |
| `waitedCount`/`waitedTime` | How often and how long was the thread `WAITING`/`TIMED_WAITING`? |
| JFR `JavaMonitorEnter` | Which intrinsic monitors experience significant enter contention? |
| JFR `JavaMonitorWait` | Which condition waits are prolonged or repeated? |
| JFR `ThreadPark` | At which call sites and for how long are threads parking? |
| JFR `ExecutionSample` | Which methods is the owner executing when sampled? |
| Application metrics | How are request latency, queues, pools, and throughput changing? |

Place all data sources into the same incident window. Cumulative counters, thread dump snapshots, and JFR event timelines use different time semantics; record timestamps clearly and take appropriate deltas.

## 13. Practical Example: One Monitor Slowing an Entire Request Pool

A service has an endpoint that updates a cache. During peak traffic, p99 latency spikes and many worker threads are `BLOCKED`. Thread dumps show them waiting on the `CacheRegistry` monitor. The owner is inside `synchronized rebuild()`, calling a remote metadata service before exiting the monitor.

### 13.1 Hypothesis

The remote call inside the critical section forces the owner to hold the monitor for a network-dependent duration. Other workers must wait even when simply trying to read or update the cache.

### 13.2 Gathering Evidence

1. Take two or three thread dumps spaced briefly apart.
2. Confirm multiple waiters share the same lock identity.
3. Locate the owner and stack showing the remote call inside `synchronized`.
4. Enable JFR and inspect `JavaMonitorEnter` durations and stack traces.
5. Compare remote call p95/p99 against monitor wait durations.
6. Record request rate, cache update rate, and waiter counts.

### 13.3 Remediation

Fetch remote data outside the lock, then enter a brief critical section to check the version and publish the new snapshot:

~~~java
Metadata fresh = metadataClient.fetch();
CacheSnapshot replacement = buildSnapshot(fresh);

synchronized (cacheLock) {
    if (replacement.version() > current.version()) {
        current = replacement;
    }
}
~~~

This is an illustrative pattern. Real applications must handle concurrent refreshes, stale responses, failures, version ordering, and atomic publication. The goal is not holding the monitor while waiting on the network.

### 13.4 Verification

Re-run the same workload and compare:

- `JavaMonitorEnter` duration and waiter counts.
- p95/p99 latency.
- Remote call duration.
- Cache version correctness and refresh success rate.
- CPU/context switching and throughput.

If lock wait drops while stale-data errors rise, the change is incorrect. Optimizing contention must preserve business invariants.

## 14. Example Deadlock Between Two `ReentrantLock`s

~~~java
final ReentrantLock accountA = new ReentrantLock();
final ReentrantLock accountB = new ReentrantLock();

void transferAtoB() {
    accountA.lock();
    try {
        accountB.lock();
        try {
            transfer();
        } finally {
            accountB.unlock();
        }
    } finally {
        accountA.unlock();
    }
}
~~~

If another code path acquires `accountB` before `accountA`, two threads can create a wait cycle. Enforce the same lock order across all code paths:

~~~java
void transferInStableOrder(ReentrantLock first,
                           ReentrantLock second) {
    first.lock();
    try {
        second.lock();
        try {
            transfer();
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
~~~

Callers must sort `first`/`second` using a consistent, stable ordering key, such as a unique account ID. Do not rely on `identityHashCode` as a sole ordering key without handling collisions.

## 15. How to Reduce Lock Contention

### 15.1 Reduce Lock Hold Time

- Avoid network, database, or file I/O inside critical sections when possible.
- Avoid invoking callbacks or external code while holding locks.
- Prepare data and perform independent computation outside the lock.
- Only update protected state inside the locked region.
- Do not hold locks across future/queue waits.

### 15.2 Reduce the Number of Threads Contending for One Lock

- Partition state by key or shard.
- Use multiple independent locks if invariants allow.
- Use appropriate concurrent collections instead of a single global synchronized map.
- Use immutable snapshots and atomic reference publication where suitable.
- Batch small updates to lower acquire/release frequency if latency permits.

### 15.3 Choose the Right Abstraction

- `synchronized`: simple scope, clear lexical ownership, protecting short invariants.
- `ReentrantLock`: needed for timed/interruptible acquisition, `tryLock`, or multiple `Condition`s.
- `ReadWriteLock`: read-heavy, write-light workloads verified by benchmarks.
- `Semaphore`: limiting concurrent access to a resource.
- `BlockingQueue`: producer/consumer flows and data handoffs.
- `Atomic`/`volatile`: simple state with appropriate memory protocols; do not replace locks for multi-field invariants.

Do not replace every `synchronized` with `ReentrantLock` expecting automatic speedups. Costs depend on the JVM, workload, contention, and code structure.

### 15.4 Control Queues and Backpressure

If a lock or downstream resource is a bottleneck, limit the number of waiting tasks. Unbounded queues can turn contention into growing memory pressure and latency. Use bounded queues, timeouts, rejection policies, and admission control aligned with SLAs.

### 15.5 Be Careful with Timeouts and `tryLock`

Timeouts prevent requests from waiting forever, yet timeouts alone do not fix the lock owner or critical section. Define behavior when a lock cannot be acquired: backoff retry, retryable error, fallback, or dropping non-essential work.

Tight immediate retry loops can trigger livelock and CPU spikes. Use retry budgets, backoff, and jitter.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `BLOCKED` covers all wait types. | `BLOCKED` is intrinsic monitor waiting; explicit locks usually park threads. |
| `WAITING` is always `Object.wait()`. | It can be `park`, `join`, or many other synchronizers. |
| Calling `notify` immediately hands the lock to a waiter. | Waiters must wait for the notifier to release the monitor and reacquire it. |
| `wait()` keeps the monitor to protect the object. | `wait()` releases the monitor of the object waited on. |
| `sleep()` releases monitors. | `sleep()` does not release held monitors. |
| `park()` releases all held locks. | `park()` does not automatically release monitors or other explicit locks. |
| `unpark` accumulates multiple permits. | Permits are binary, not unbounded counters. |
| Low `BLOCKED` count means zero contention. | `ReentrantLock`/AQS waiters can be in `WAITING`/`TIMED_WAITING`. |
| Every `ThreadPark` is lock contention. | Threads may be waiting on queues, futures, executors, or other synchronizers. |
| Deadlock and starvation are the same. | Deadlock is an unbreakable wait cycle; starvation leaves one thread unserved while others run. |
| Fair locks are always fast and system-wide fair. | Fairness trades off throughput and does not eliminate every form of starvation. |
| Adding threads always boosts throughput. | It can grow waiter queues, context switching, and contention. |

## 17. Diagnostic Workflow

1. **Identify symptoms:** rising latency, exhausted worker pool, high `BLOCKED` count, or falling throughput?
2. **Choose incident window:** record timestamps, workload, request mix, and JDK.
3. **Capture thread dumps:** run `jcmd Thread.print -l` multiple times during the problem window.
4. **Group waiters:** intrinsic `BLOCKED` monitors, `WAITING` park/wait, `TIMED_WAITING`, or I/O.
5. **Identify owners:** match monitor identities, lock owners, and ownable synchronizers.
6. **Read owner stacks:** check whether critical sections perform I/O, callbacks, computation, or wait on other locks.
7. **Measure durations:** `ThreadMXBean` blocked/waited deltas and JFR monitor/park events.
8. **Check for cycles:** look for deadlocks, lock-order inversions, starvation, or unsignaled conditions.
9. **Correlate application metrics:** queue depth, pool pending counts, request latency, retries, and downstream metrics.
10. **Formulate hypothesis:** specify lock, call site, owner, and protected invariant.
11. **Make targeted change:** shorten critical sections, fix lock order, adjust primitives, or add backpressure.
12. **Verify:** run the same workload and compare lock wait, throughput, latency, and correctness.

## 18. Pre-Conclusion Checklist

- Is the thread `BLOCKED` or `WAITING`/`TIMED_WAITING`?
- Do stack traces point to `Object.wait`, `LockSupport.park`, `ReentrantLock`, or native I/O?
- Is the waiting thread holding other monitors?
- Which thread is the lock owner and what is it doing?
- Do multiple waiters share the same monitor identity or ownable synchronizer?
- Does the critical section call network, database, file I/O, callbacks, or wait on futures?
- Is there a lock-order inversion or deadlock cycle?
- Is a thread starved even while other threads progress?
- Is the condition predicate protected and rechecked inside `while`?
- Are `notify`/`interrupt`/`unpark` sent properly across the lifecycle?
- Could JFR thresholds hide short events?
- Were blocked/waited counters measured as deltas within the same window?
- Does the fix preserve invariants, visibility, and cancellation semantics?
- Have you re-benchmarked with the same workload and verified correctness?

## 19. Key Points to Remember

- `BLOCKED` means waiting on an intrinsic monitor; `WAITING`/`TIMED_WAITING` can be `Object.wait`, `park`, `join`, `sleep`, or a synchronizer.
- `Object.wait()` must be called while owning the monitor and releases that monitor; after `notify`/timeout/interrupt, the thread must reacquire it before continuing.
- `notify`/`notifyAll` do not transfer monitor ownership; always recheck conditions inside `while`.
- `Thread.sleep()` and `LockSupport.park()` do not automatically release other held monitors.
- `LockSupport` uses a binary permit; `unpark` can precede `park`, and `park` can return spuriously or on interrupt.
- `ReentrantLock`/AQS typically park waiters, so lock contention can appear as `WAITING`/`TIMED_WAITING` instead of `BLOCKED`.
- `synchronized` and locks carry memory semantics; release/acquire on the same lock establishes visibility under the Java Memory Model.
- Deadlock is a wait cycle; starvation is an unserved thread; livelock is active work with no forward progress.
- `ThreadMXBean` can measure blocked/waited counts and times when supported; waited time does not automatically mean lock contention.
- Thread dumps via `jcmd Thread.print -l` help locate lock identities, owners, and ownable synchronizers.
- JFR `JavaMonitorEnter`, `JavaMonitorWait`, and `ThreadPark` help measure contention/wait durations; events may be subject to thresholds.
- Reduce contention by shortening critical sections, enforcing consistent lock ordering, partitioning state, and applying backpressure.
- Validate changes under the same workload for latency, throughput, and invariant correctness.
