# Reading RUNNABLE, BLOCKED, WAITING, and TIMED_WAITING States

When a Java application slows down, a thread dump is often one of the first artifacts inspected. Each thread reports a state such as RUNNABLE, BLOCKED, WAITING, or TIMED_WAITING, along with a stack trace showing where the thread is in the code. These states help reveal whether a thread is executing, waiting on a lock, or waiting on another event.

However, looking only at the state name is not enough to determine the root cause. A RUNNABLE thread may be actively running on a CPU or ready to run but waiting for the OS scheduler to grant CPU time. A WAITING thread might simply be an idle executor worker waiting normally for new tasks. A BLOCKED thread may be contending for a monitor, yet a high count of BLOCKED threads does not automatically prove a deadlock.

This lesson belongs to **RUNTIME_RESOURCE_MANAGEMENT**: monitoring and controlling CPU, threads, heap/off-heap memory, files, sockets, connection pools, and buffers to detect bottlenecks or leaks. The focus is on accurately interpreting Java thread states and combining them with stack traces and CPU metrics to pinpoint bottlenecks.

## 1. Thread States in Java

Java defines thread states in the Thread.State enum:

| State | Meaning | Common scenarios |
|---|---|---|
| NEW | Thread has been created but start() has not been called yet | Instantiating a Thread object |
| RUNNABLE | Thread is executing in the JVM or ready to be scheduled CPU by the OS | Running code, computing, processing data |
| BLOCKED | Thread is waiting to acquire an intrinsic lock/monitor to enter or re-enter a synchronized block | Contention on synchronized blocks |
| WAITING | Thread is waiting indefinitely for another thread or a wake-up condition | Object.wait(), Thread.join(), LockSupport.park() |
| TIMED_WAITING | Thread is waiting for a specified duration or until a timeout | Thread.sleep(), wait(timeout), join(timeout), parkNanos() |
| TERMINATED | Thread has finished execution | run() completed or exited via an uncaught exception |

A thread transitions between states many times over its lifecycle. A thread dump captures state only at a single instant; states can change immediately after the snapshot is taken. Therefore, interpret states alongside stack traces, lock information, CPU time, and consecutive snapshots.

These states are JVM-reported states. They are not a 1:1 mirror of every operating-system scheduling state. In particular, RUNNABLE does not prove a thread is actively consuming CPU at the exact moment of sampling.

## 2. RUNNABLE: Running or Ready to Run

RUNNABLE is the most frequently misinterpreted state. Under the Java thread model, a RUNNABLE thread may either be executing on a CPU or waiting for the OS to schedule it onto a CPU. The JVM does not split these two situations into separate Thread.State values.

A RUNNABLE thread may be:

- Running computational loops, compression, encryption, or collection processing.
- Executing application logic, framework code, or library code.
- Inside a native or I/O call that Thread.State does not represent as a dedicated wait state; inspect the stack trace and OS metrics to understand what it is waiting on.
- Ready to run but waiting for the scheduler to assign CPU because the process has too many runnable threads or the CPU quota is saturated.

Consequently, you cannot conclude CPU saturation solely from the number of RUNNABLE threads. You must correlate with per-thread CPU time or process/container CPU utilization.

### 2.1. RUNNABLE and CPU-Bound Work

If a thread remains RUNNABLE across multiple consecutive thread dumps with a nearly unchanged stack trace and rapidly increasing CPU time, that indicates CPU-consuming work. Common examples include:

- Loops lacking proper termination conditions.
- Heavy calculations or algorithms with high time complexity.
- Retries or polling without backoff.
- Parsing, serializing, compressing, or encrypting large payloads.
- Excessive object creation and data processing, driving allocation and GC pressure.

Identify methods appearing repeatedly in stack traces, then use a profiler or Java Flight Recorder (JFR) to confirm hotspots. A single stack trace shows where a thread was at one instant, not how much CPU that method consumed over an interval.

### 2.2. RUNNABLE with Low CPU

Some RUNNABLE threads may not consume significant CPU. They may be waiting on I/O operations or waiting for scheduler CPU time. Examine the stack trace to identify the API or library being called, then compare against CPU quota and container health.

If CPU usage is low while latency is high, also check:

- Whether threads are waiting on network, disk, or external dependencies.
- Whether connection pools are exhausted or acquire wait times are rising.
- Whether executor queues have growing backlogs.
- Whether lock contention or long-held resources are blocking progress.
- Whether threads are starved of CPU time due to too many runnable threads relative to CPU quota.

Do not immediately add more workers when requests slow down. Increasing threads when CPU is already saturated increases context switching and can worsen latency.

## 3. BLOCKED: Waiting for an Intrinsic Lock

BLOCKED has a specific meaning: the thread is waiting to acquire a monitor lock to enter a synchronized block or method, or to re-enter after calling wait().

Example:

~~~java
final class SharedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int currentValue() {
        return value;
    }
}
~~~

If one thread holds the SharedCounter monitor while performing a slow operation, other threads calling increment() or currentValue() on the same instance must wait. Those threads waiting for the monitor can appear in the BLOCKED state.

### 3.1. Reading Lock Details in a Thread Dump

Thread dumps typically display entries such as:

- locked: which monitor the thread currently holds.
- waiting to lock: which monitor the thread is waiting to acquire.
- Monitor identifier: match the monitor a thread is waiting on against the thread holding locked on that same monitor (or the lock owner if reported by the dump).
- Stack trace: the call path leading to the lock wait site.

If multiple BLOCKED threads are waiting on the same monitor and pointing to one lock-holding thread, inspect the holder's stack trace. It may be performing I/O, calling an external service, processing large data, or holding the lock across too broad a scope.

### 3.2. BLOCKED Does Not Equal Deadlock

A BLOCKED thread may simply be waiting for another thread to finish its work and release the monitor. That is contention, not necessarily a deadlock. A deadlock occurs when threads hold resources needed by other threads, forming an unbreakable wait cycle.

Example of two locks acquired in opposite orders:

~~~java
final Object lockA = new Object();
final Object lockB = new Object();

void operationOne() {
    synchronized (lockA) {
        synchronized (lockB) {
            work();
        }
    }
}

void operationTwo() {
    synchronized (lockB) {
        synchronized (lockA) {
            work();
        }
    }
}
~~~

If thread one holds lockA and waits for lockB while thread two holds lockB and waits for lockA, both can wait indefinitely. To reduce this risk, acquire multiple locks in a consistent global order, shrink synchronized regions, and avoid invoking external code while holding monitors.

### 3.3. ReentrantLock Does Not Necessarily Appear as BLOCKED

BLOCKED describes waiting on a synchronized intrinsic monitor only. Threads waiting on ReentrantLock or other AbstractQueuedSynchronizer-based synchronizers are typically parked and appear in WAITING or TIMED_WAITING depending on how they wait.

Therefore, never conclude there is no lock contention merely because a thread dump contains zero BLOCKED threads. Inspect stack traces for methods such as LockSupport.park(), AbstractQueuedSynchronizer.acquire(), or ReentrantLock methods, and enable ownable synchronizer reporting when capturing dumps if supported by your tooling.

## 4. WAITING: Waiting Indefinitely

WAITING means a thread is waiting for an action from another thread or a wake-up condition, with no timeout specified in the wait operation.

Common scenarios:

- Calling Object.wait() and waiting for another thread to call notify() or notifyAll().
- Calling Thread.join() without a timeout to wait for another thread to finish.
- Calling LockSupport.park() to wait to be unparked or interrupted.
- Waiting inside a synchronizer or queue via parking.

WAITING is not inherently abnormal. Worker threads in an executor sit in WAITING when the pool is idle and waiting for new tasks. A thread waiting on a queue condition may also be behaving exactly as designed.

### 4.1. Object.wait() and Monitors

When calling Object.wait(), the thread must own that object's monitor. The JVM moves the thread into a waiting state and releases the monitor so other threads can enter synchronized blocks on the same object. Upon notify, notifyAll, or interrupt, the thread becomes eligible to resume but must re-acquire the monitor before returning from wait().

Example:

~~~java
final class Signal {
    private boolean ready;

    synchronized void awaitReady() throws InterruptedException {
        while (!ready) {
            wait();
        }
    }

    synchronized void markReady() {
        ready = true;
        notifyAll();
    }
}
~~~

The condition is checked inside a loop because a thread can wake up before the condition holds, or multiple threads can wake up with only one handling the condition first. Calling notify does not immediately hand the monitor to the waiting thread; that thread must compete to re-acquire it.

Never call wait() on an object not guarded by the same synchronization protocol. Avoid reusing a single shared monitor object for unrelated purposes, as doing so creates hard-to-control contention.

### 4.2. WAITING in Executors and Queues

Thread pools commonly have workers waiting for work. Their stack traces may pass through BlockingQueue.take(), LockSupport.park(), or internal executor methods. When the queue is empty and workers are waiting, that is typically normal.

If the queue has a backlog while many workers remain WAITING, check:

- Whether workers are waiting on the wrong queue or a different executor.
- Whether tasks sharing the same pool are deadlocked with each other.
- Whether parent tasks are waiting on subtasks submitted to the same pool with no free workers left.
- Whether a configuration or logic bug prevents signaling/notifying new work.

A classic bottleneck occurs when all workers in a pool block waiting for results from subtasks submitted to that very same pool. The subtasks sit in the queue with no idle worker available to run them. This is thread starvation deadlock; thread dumps typically show many workers WAITING in Future.get() or join() while the queue holds pending tasks.

## 5. TIMED_WAITING: Waiting with a Timeout

TIMED_WAITING occurs when a thread waits for a bounded duration or until a timeout expires. Common APIs include:

- Thread.sleep(duration).
- Object.wait(timeout).
- Thread.join(timeout).
- LockSupport.parkNanos() or parkUntil().
- Queues, synchronizers, and libraries using timed wait/park.

TIMED_WAITING is often intentional behavior: periodic polling, retry backoff, timed condition waits, or idle workers waiting briefly for new work. However, a large number of TIMED_WAITING threads can also indicate excessive thread creation, overly aggressive polling, or timeouts set too high.

### 5.1. How sleep() Differs from wait()

Thread.sleep() pauses the thread for the specified duration without releasing any monitors the thread holds. Conversely, Object.wait() releases the monitor of the object the thread owns and resumes only after being awakened, re-acquiring the monitor, and satisfying the wait condition.

This is a critical distinction. If a thread calls sleep() inside a synchronized block, other threads remain unable to acquire that monitor for the entire sleep duration.

~~~java
synchronized (sharedLock) {
    Thread.sleep(1000); // Still holds sharedLock while sleeping.
    updateSharedState();
}
~~~

Never use sleep() as a thread synchronization mechanism. Use wait/notify, Condition, BlockingQueue, CountDownLatch, or an appropriate synchronization primitive matching the coordination pattern.

### 5.2. Timeouts and Polling

If threads frequently appear in TIMED_WAITING at Thread.sleep(), check whether polling is happening. Polling with too short an interval triggers constant wake-ups, increasing CPU usage and context switching. Intervals that are too long increase latency in detecting new work.

Prefer event-driven mechanisms or blocking queues whenever possible. When polling is necessary, use bounded backoff, add jitter when multiple clients retry concurrently, and align timeouts with SLAs. Timeouts should account for both resource acquisition wait time and execution time when business requirements specify an end-to-end deadline.

## 6. Comparing WAITING, TIMED_WAITING, and BLOCKED

All three states appear when a thread is not executing application work, but their causes differ:

| Criterion | BLOCKED | WAITING | TIMED_WAITING |
|---|---|---|---|
| What is it waiting for? | Acquiring an intrinsic monitor | An event or wake-up signal | An event or timeout expiration |
| Does the wait include a timeout? | No | No | Yes |
| Example APIs | Entering synchronized | wait(), join(), park() | sleep(), wait(timeout), join(timeout), parkNanos() |
| Can it be normal? | Yes, during brief contention | Yes, idle worker or condition wait | Yes, sleep/backoff/timeout |
| What to investigate | Lock-holding thread and hold duration | Wake-up condition, queue, synchronizer, deadlock | Timeout values, polling interval, backoff, thread count |

A BLOCKED thread specifically needs a monitor lock. WAITING and TIMED_WAITING usually reveal the wait API or synchronizer in their stack traces. Still, always inspect the full stack trace and lock details rather than categorizing purely by state name.

## 7. Reading Thread Dumps Properly

A thread dump is a point-in-time snapshot of all threads and their stack traces. It can be captured with tools like jcmd or jstack depending on your environment and process permissions.

Example commands:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid>
~~~

Syntax and permissions may vary across JDK versions and deployment environments. Run the tool on the correct host/container and target the exact JVM being diagnosed.

### 7.1. Capture Multiple Snapshots

A single thread dump can catch a transient state. When investigating contention or deadlocks, capture several snapshots spaced closely apart and compare:

1. Which threads retain the same state and stack across multiple captures?
2. Which threads repeatedly flip between RUNNABLE and WAITING?
3. Which monitor has multiple threads waiting on it?
4. Is the lock-holding thread performing lengthy work or waiting on I/O?
5. Do queues, executors, or connection pools grow backlogs over the same period?

Avoid capturing thread dumps too frequently on an already overloaded system. Taking dumps itself carries overhead and can add operational pressure.

### 7.2. Read Stack Traces Bottom-Up

Stack traces show the call chain. Frames near the top indicate where the thread is currently paused or executing; deeper frames trace the path from application code down into libraries and the runtime.

Look for:

- Application methods invoked right before entering wait/park/sleep.
- Synchronization APIs such as synchronized, wait, ReentrantLock, Condition, or Future.get().
- I/O, JDBC, HTTP client, or queue APIs.
- Methods repeated across many threads, pointing to a shared contention spot.

If many threads wait on one lock, locate the lock-holding thread and read its entire call path. If the lock holder is making an HTTP call or querying a database, the lock scope may be wrapping a slow operation.

### 7.3. Read Owner and Synchronizer Information

Detailed thread dumps report which thread holds a monitor, which monitor a thread waits on, and ownable synchronizers such as ReentrantLock. When multiple threads wait on the same lock, owner/waiter relationships let you trace dependency chains.

Do not infer a deadlock merely from seeing many BLOCKED threads. Confirm an actual wait cycle: thread A holds resource X and waits for Y, while another thread holds Y and waits for X (or an analogous multi-thread cycle).

## 8. Combining Thread States with CPU Metrics

Thread states describe waiting mode or runnability; CPU time measures how much processing time a thread actually used. These two signals complement each other.

| Observation | Possible interpretation | Next diagnostic step |
|---|---|---|
| Many RUNNABLE threads, high process CPU | Likely CPU-bound work or hot loops | Capture CPU profile/JFR and locate hotspots |
| Steady RUNNABLE threads, low process CPU | Threads may be waiting on I/O or starved of CPU scheduling | Read stacks, inspect OS scheduling and container quota |
| Many BLOCKED threads waiting on one monitor | Contention on synchronized | Find owner, hold duration, and locked code region |
| Many WAITING at Future.get()/join() | Threads waiting on other tasks' results | Check task dependencies and executor starvation |
| WAITING at BlockingQueue.take() with empty queue | Workers waiting for work | Usually normal; check producers if throughput is low |
| TIMED_WAITING in sleep() or parkNanos() | Backoff, polling, or intentional delay | Check intervals, worker count, and wake-up frequency |
| High CPU, many WAITING/BLOCKED threads | One group of threads may be hot while others are blocked | Identify CPU-consuming threads and resources they hold |
| Low CPU, high latency, rising pending connections | Requests waiting on connections or dependencies | Check pool sizing, acquire timeouts, and connection hold time |

### 8.1. Measuring CPU Time with ThreadMXBean

ThreadMXBean can report per-thread CPU time if supported and enabled by the JVM. An increase in CPU time between two samples proves the thread actually executed on a CPU during that interval.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
if (bean.isThreadCpuTimeSupported() && bean.isThreadCpuTimeEnabled()) {
    long threadId = Thread.currentThread().getId();
    long cpuNanos = bean.getThreadCpuTime(threadId);
    System.out.println("CPU time (ns): " + cpuNanos);
}
~~~

To compare consumption, take two samples over an interval and compute the CPU time delta. Never compare cumulative CPU time across threads of different ages without normalizing over the same measurement window.

Thread CPU time excludes waiting time. A thread with long wall time but minimal CPU time growth spends most of its time waiting or delayed. When work crosses multiple threads, aggregate via traces or profilers rather than measuring only the initial request-receiving thread.

### 8.2. Correlating with Operating System CPU

When a process consumes high CPU, identify which native threads use CPU via OS tools. On Linux, tools like top -H or pidstat show per-thread usage. Some OS thread IDs are printed in decimal, whereas JVM thread dumps typically display native IDs in hex (nid); convert formats properly before matching.

Do not compare JVM thread IDs directly against OS PID/TID values without confirming which ID field corresponds to which. On Windows, use suitable diagnostic tools to view process threads and correlate using native thread IDs where available.

## 9. Using ThreadMXBean to Inspect States

Applications can query thread info to aid diagnostics, but use this carefully because scanning all threads and capturing stack traces carries overhead.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.getAllThreadIds();
boolean monitorsSupported = bean.isObjectMonitorUsageSupported();
boolean synchronizersSupported = bean.isSynchronizerUsageSupported();
ThreadInfo[] infos = bean.getThreadInfo(
        ids, monitorsSupported, synchronizersSupported);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue;
    }
    System.out.printf(
            "%s state=%s lock=%s owner=%s%n",
            info.getThreadName(),
            info.getThreadState(),
            info.getLockName(),
            info.getLockOwnerName()
    );
}
~~~

The getThreadInfo(ids, lockedMonitors, lockedSynchronizers) overload retrieves monitor and synchronizer details. The snippet checks both capability flags before requesting the data, as some JVMs may not provide full details.

ThreadMXBean also provides deadlock detection via findMonitorDeadlockedThreads() or findDeadlockedThreads(). The latter detects deadlocks involving both monitors and ownable synchronizers on supporting JVMs. A null result means that check found no deadlock cycles within the API's scope; it does not prove the absence of starvation or indefinite waiting.

## 10. Common Thread State Patterns in Systems

### 10.1. Idle Worker Pool

Many workers WAITING at BlockingQueue.take() or an internal park method, empty queue, low CPU. This is generally healthy: workers are awaiting new work. Do not try to keep these threads artificially busy.

### 10.2. Starved Worker Pool

All workers are waiting at Future.get() or join() while subtasks sit in the same executor's queue. The queue is non-empty, yet no workers remain to run the subtasks. Avoid submitting subtasks to the same pool and synchronously blocking on their results; separate executors, use asynchronous composition, or redesign dependencies.

### 10.3. Synchronized Contention

Many BLOCKED threads waiting on one monitor while one thread holds it inside a slow application method. Shrink the synchronized region, keep I/O outside lock scopes, reduce work on shared data, or switch to a more suitable concurrency structure.

### 10.4. Overly Frequent Polling

Many threads TIMED_WAITING in Thread.sleep() with short intervals, waking repeatedly to check status. This causes unnecessary wake-ups and CPU churn. Consider BlockingQueue, condition signals, event-driven notifications, or backoff.

### 10.5. CPU-Bound Workers

Several RUNNABLE threads consistently appearing in the same computational methods with rapidly rising CPU time and high process CPU. Use a profiler or JFR to locate hot methods, and inspect algorithms, input data, allocations, and parallelizability. If container CPU is already throttled, adding workers can make matters worse.

### 10.6. Deadlock

Threads form a lock wait cycle; thread dumps may explicitly report deadlock detected. Verify owners, waiters, and lock acquisition order. After fixing, establish lock-ordering conventions and concurrency tests to prevent regressions.

## 11. Diagnostic Workflow When an Application Slows Down

Follow a structured sequence to tie thread states to system symptoms:

1. **Define scope:** record timestamps, affected instances/containers, requests or jobs impacted, and latency/throughput metrics.
2. **Check CPU and container metrics:** inspect CPU usage, throttling, quota, memory pressure, and total thread count.
3. **Capture multiple thread dumps:** take snapshots at reasonable intervals, record timestamps, and avoid excessive frequency.
4. **Group by state:** count RUNNABLE, BLOCKED, WAITING, and TIMED_WAITING threads; inspect thread names and owning executors.
5. **Inspect stacks and locks:** identify repeated methods, monitor owners, synchronizers, Future.get(), I/O calls, or pool acquisitions.
6. **Correlate CPU time:** find threads actually consuming CPU and distinguish CPU-bound work from waiting threads.
7. **Check pools and queues:** review active workers, queue depth, rejected tasks, pending connections, and acquisition wait times.
8. **Form and test hypotheses:** use JFR/profilers or controlled load tests to verify root cause, then change one variable at a time and re-measure.

A diagnostic report should clearly state both evidence and its limits: which states dominate, which stacks repeat, which locks have owners, how CPU time changed, whether queues/pools saturated, and exact snapshot timestamps.

## 12. Mistakes When Reading Thread States

1. **Equating RUNNABLE with actively using CPU:** the state also includes threads ready to run; verify with CPU time or OS-level CPU metrics.
2. **Assuming BLOCKED always means deadlock:** it may simply be transient contention; confirm lock owners and wait cycles.
3. **Assuming WAITING means hung threads:** idle worker pools normally sit in WAITING awaiting tasks.
4. **Assuming zero BLOCKED means zero lock contention:** ReentrantLock and other synchronizers park threads in WAITING/TIMED_WAITING.
5. **Confusing sleep() with wait():** sleep does not release monitors, whereas wait releases the object's monitor and must re-acquire it before continuing.
6. **Taking only a single thread dump:** a snapshot can catch transient activity; compare multiple snapshots.
7. **Reading states without stack traces:** the same state can originate from vastly different APIs and root causes.
8. **Adding threads when many threads are waiting:** if dependencies or CPU are already saturated, higher concurrency increases backlogs and memory usage.
9. **Overlooking executor thread starvation:** workers may block on subtasks that have no free workers to execute them.
10. **Mixing up Java thread IDs and native thread IDs:** mis-mapping IDs leads to investigating the wrong thread.

## 13. Checklist for Reading a Thread Dump

| Question | Evidence to look for |
|---|---|
| Is the thread actually consuming CPU? | CPU time delta, OS thread CPU, JFR/profile |
| Are RUNNABLE threads delayed by the scheduler? | CPU quota/throttling, runnable count, CPU saturation |
| Which monitor is a BLOCKED thread waiting on? | waiting to lock, lock owner, stack trace |
| What event is a WAITING thread waiting for? | wait(), join(), park(), Future.get(), queue operation |
| Does TIMED_WAITING have an appropriate timeout? | sleep/wait/park timeout, retry/backoff, wait duration |
| Is there a deadlock? | Owner/waiter cycle or ThreadMXBean deadlock detection results |
| Is there starvation? | Workers waiting on subtasks, queue backlog, zero available workers |
| Is a pool or dependency saturated? | Queue depth, active/pending connections, acquire wait, timeouts |
| Is the state stable over time? | Multiple timestamped snapshots and matching stacks |

## 14. Completion Criteria

An operator can reliably interpret thread states when they can:

- Distinguish RUNNABLE, BLOCKED, WAITING, and TIMED_WAITING per Java's definitions.
- Recognize that RUNNABLE does not guarantee a thread is consuming CPU.
- Know that BLOCKED pertains to intrinsic monitors and does not cover all forms of lock contention.
- Distinguish wait(), sleep(), join(), and park() by wait behavior and monitor impact.
- Read stack traces, lock owners, and synchronizers in thread dumps.
- Compare multiple snapshots alongside CPU time, queues, executors, connection pools, and container metrics.
- Distinguish contention, deadlock, starvation, and idle worker pools.
- Propose evidence-based next diagnostic steps rather than guessing from state names alone.

Thread states are signals that help ask the right questions about what is happening inside the JVM. When combined with stack traces, lock information, CPU time, and executor/pool metrics, teams can separate CPU-bound work, resource waits, contention, deadlocks, and starvation—resolving bottlenecks without inadvertently adding pressure to the runtime.
