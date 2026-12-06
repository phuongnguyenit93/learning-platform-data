# Correlating Thread States with Queue and Lock Metrics

## 1. Why read thread states alongside queues and locks?

When a Java system processes slowly, looking only at thread states or queue lengths is usually not enough to find the root cause. A thread in `WAITING` might simply be waiting normally for work; a long queue might be due to a temporary load spike; a lock with many waiters might be a bottleneck or just a long-running critical section.

Diagnostics become meaningful when combining three perspectives:

1. **Thread states and stacks:** is a thread running, waiting, blocked, or terminated; at which call is it stopped?
2. **Executor and queue metrics:** does the pool have enough workers, is the backlog growing or shrinking, at what rate are tasks completing?
3. **Lock metrics:** is a thread holding a lock, how many threads are queued waiting, and are writers/readers being delayed?

For example, if a `ThreadPoolExecutor` queue grows continuously, all workers are active, and stack traces show many workers waiting on a single lock, the cause may be the critical section or a dependency behind the lock. If the queue grows while workers are mostly `RUNNABLE` and CPU is high, the system may be CPU-bound or stuck in a computation loop. If the queue is empty and workers are `WAITING` on `LinkedBlockingQueue.take()`, that is usually a normal idle state.

This lesson belongs to the **Thread Diagnostics** chapter of the `JAVA_VERSION_JAVA5` module. The thread, executor, and lock management APIs introduced in Java 5 or evolved thereafter remain useful in modern Java. The focus is on correlating data from `ThreadMXBean`, `ThreadInfo`, `ThreadPoolExecutor`, and locks to explain behavior rather than concluding from a single metric.

## 2. Three layers of data to collect

| Observation layer | Data source | Questions answered |
| --- | --- | --- |
| Thread | `ThreadMXBean`, `ThreadInfo`, thread dump | Which state is the thread in, where is the stack stopped, who is the lock owner? |
| Executor/queue | `ThreadPoolExecutor`, `BlockingQueue` | Is the pool saturated, is backlog growing, how many tasks have completed? |
| Lock | `ReentrantLock`, `ReentrantReadWriteLock`, `ThreadInfo` | How many waiters, is the lock held, which thread owns the monitor? |

Each layer has its own limitations:

- A thread dump is a point-in-time snapshot, not a continuous history.
- Executor and queue counters are usually estimates or read at slightly different instants.
- Lock waiter counts are usually estimates, not exact lists for business decisions.
- A stack trace shows where a thread was when captured, but does not by itself explain why it was there.

Collect multiple timestamped snapshots and compare trends. One thread in `WAITING` in a single snapshot is not yet a bug; a group of threads repeating the same stack across multiple snapshots while queues grow and throughput drops is evidence worth investigating.

## 3. Reading Thread.State in context

`Thread.State` has six states. They describe the thread's state in the JVM, not the business state of a task.

| State | Meaning | Additional signs to check |
| --- | --- | --- |
| `NEW` | Thread created but not started | Was a thread created and forgotten? |
| `RUNNABLE` | Thread executing or eligible to be granted CPU by OS | Is CPU time rising, is the stack repeating in the same computation segment? |
| `BLOCKED` | Thread waiting to acquire or reacquire an intrinsic monitor (`synchronized`) | Which thread is the lock owner, which monitor is contended? |
| `WAITING` | Thread waiting indefinitely for an action from another thread | Is the stack at `Object.wait`, `Thread.join`, `LockSupport.park`, or `Condition.await`? |
| `TIMED_WAITING` | Thread waiting with a time limit | Is it `sleep`, timed wait, timed park, or timed condition? |
| `TERMINATED` | Thread has finished | Did the task finish or did the thread pool replace a worker? |

### 3.1. BLOCKED does not represent all types of lock contention

`BLOCKED` means the thread is waiting for an intrinsic monitor, usually due to entering a `synchronized` block or method held by another thread.

`ReentrantLock`, `ReentrantReadWriteLock`, `Semaphore`, and AQS-based constructs typically use a park/unpark mechanism. Threads waiting on these constructs usually appear in `WAITING` or `TIMED_WAITING`, with stack traces that may pass through `LockSupport.park()`.

Therefore:

- Many threads `BLOCKED` on the same monitor is a sign to inspect the monitor owner.
- Many threads `WAITING` in `AbstractQueuedSynchronizer` or `LockSupport.park` may be waiting on a `ReentrantLock`, semaphore, condition, or another primitive.
- Seeing no `BLOCKED` does not mean the system has no lock contention.

Read `ThreadInfo.getLockInfo()`, lock owner, and stack traces together. Do not classify lock contention solely by `Thread.State`.

### 3.2. WAITING does not automatically mean a hung thread

A worker in a pool usually calls `BlockingQueue.take()` when there are no tasks. It can stay in `WAITING` until a producer puts work into the queue. This is normal behavior.

Similarly, a thread waiting on `CountDownLatch.await()` or `Condition.await()` may be following the coordination protocol properly.

Ask:

- Is the thread waiting on the expected condition?
- Is there a thread responsible for changing that condition?
- Does the queue have items while consumers still do not wake up?
- Has the waiting thread exceeded a deadline or SLA?
- Do the stack and state repeat across multiple snapshots?

### 3.3. RUNNABLE does not necessarily mean currently using CPU

`RUNNABLE` includes running threads and threads eligible to run when granted CPU by the scheduler. Some threads may be in native calls or waiting on OS resources while still represented as `RUNNABLE` by the JVM.

To know whether a thread is actually consuming CPU, compare CPU time across measurement intervals, use a profiler, or use JFR. Do not conclude CPU-bound solely from the count of `RUNNABLE` threads.

## 4. Retrieving thread states, stack traces, and lock owners with ThreadMXBean

`ThreadMXBean` belongs to `java.lang.management` and provides a management view of threads in the JVM. You can obtain the bean via `ManagementFactory`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadBean =
        ManagementFactory.getThreadMXBean();

boolean includeMonitors =
        threadBean.isObjectMonitorUsageSupported();
boolean includeSynchronizers =
        threadBean.isSynchronizerUsageSupported();
ThreadInfo[] threadInfos = threadBean.dumpAllThreads(
        includeMonitors,
        includeSynchronizers
);

for (ThreadInfo info : threadInfos) {
    if (info == null) {
        continue;
    }

    System.out.println(
        info.getThreadName() + " " + info.getThreadState()
    );
    System.out.println("lock=" + info.getLockInfo());
    System.out.println(
        "owner=" + info.getLockOwnerName()
        + ", ownerId=" + info.getLockOwnerId()
    );

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("  at " + frame);
    }
}
```

`dumpAllThreads(true, true)` requests held monitors and held ownable synchronizers if supported by the JVM. Before enabling both options in a general tool, you can check:

```java
boolean monitorsSupported =
        threadBean.isObjectMonitorUsageSupported();

boolean synchronizersSupported =
        threadBean.isSynchronizerUsageSupported();

ThreadInfo[] infos = threadBean.dumpAllThreads(
        monitorsSupported,
        synchronizersSupported
);
```

If a lighter snapshot is needed, use the overload limiting stack depth or retrieve info by a list of thread IDs. Dump full stacks only when needed; a large thread count can produce substantial data.

### 4.1. Important fields in ThreadInfo

| Method | Meaning |
| --- | --- |
| `getThreadId()` | Thread ID in the JVM |
| `getThreadName()` | Thread name; workers should follow a naming convention |
| `getThreadState()` | State at capture time |
| `getStackTrace()` | Stack trace at capture time |
| `getLockInfo()` | Info about the lock the thread is waiting on, if any |
| `getLockOwnerId()` | ID of the thread holding the lock this thread is waiting on |
| `getLockOwnerName()` | Name of the lock owner |
| `getLockedMonitors()` | Monitors held by the thread, if supported and requested |
| `getLockedSynchronizers()` | Ownable synchronizers held by the thread, if supported |

When a thread is `BLOCKED`, the lock owner usually helps find the thread holding the monitor. For AQS-based locks, `getLockOwnerId()` and stack traces can help connect waiters with owners; exact visibility depends on the synchronizer type and JVM.

### 4.2. Do not print only state without stack trace

A report saying only `pool-1-thread-3: WAITING` is almost never enough to diagnose. The stack trace can reveal whether the thread is:

- Waiting on `LinkedBlockingQueue.take()` to receive a task.
- Waiting on `Condition.await()` because a predicate is not yet true.
- Waiting on `ReentrantLock.lock()` via `LockSupport.park()`.
- Waiting on `Future.get()` for another task's result.
- Waiting on `Object.wait()` on a monitor.
- Executing a repeating computation segment.

Thread names are meaningful when assigned by pool or role, such as `orders-worker-1`, `billing-writer-2`, rather than relying on indistinguishable default names.

## 5. Pairing ThreadPoolExecutor with queue metrics

`ThreadPoolExecutor` provides useful counters for monitoring:

| API | Information |
| --- | --- |
| `getPoolSize()` | Current number of workers in the pool |
| `getActiveCount()` | Approximate number of workers executing tasks |
| `getLargestPoolSize()` | Largest number of workers ever in the pool |
| `getTaskCount()` | Approximate total number of tasks scheduled for execution |
| `getCompletedTaskCount()` | Approximate number of completed tasks |
| `getQueue().size()` | Number of tasks sitting in the work queue when read |
| `getQueue().remainingCapacity()` | Remaining capacity if the queue is bounded |
| `isShutdown()` / `isTerminated()` | Executor lifecycle state |

Counters such as `getActiveCount`, `getTaskCount`, and `getCompletedTaskCount` are estimates. They are suited for trend tracking and dashboards, not exact synchronization numbers to drive business logic.

`ThreadPoolExecutor` does not provide a standard cumulative rejection counter. If you need this metric, record it in the application's `RejectedExecutionHandler` or at the task submission layer; preserve the rejection policy and do not retry infinitely inside the handler.

`getQueue()` returns the internal work queue. This API is for monitoring and debugging; do not manually remove, add, or manipulate tasks through this queue to control the executor.

Snapshot example:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;

static void reportPool(ThreadPoolExecutor executor) {
    BlockingQueue<Runnable> queue = executor.getQueue();

    System.out.println("poolSize=" + executor.getPoolSize());
    System.out.println("active~=" + executor.getActiveCount());
    System.out.println("largest=" + executor.getLargestPoolSize());
    System.out.println("tasks~=" + executor.getTaskCount());
    System.out.println("completed~=" + executor.getCompletedTaskCount());
    System.out.println("queueSize=" + queue.size());
    System.out.println(
        "remainingCapacity=" + queue.remainingCapacity()
    );
    System.out.println(
        "shutdown=" + executor.isShutdown()
        + ", terminated=" + executor.isTerminated()
    );
}
```

The values are read sequentially and therefore do not form an atomic snapshot at a single instant. When load changes rapidly, sums or differences between counters may not match exactly. Use timestamps and repeated reads to observe trends.

### 5.1. What does a long queue tell us?

A continuously growing queue usually indicates submission rate exceeds processing rate over a period. Possible causes:

- Workers have hit their limit and cannot accept more tasks.
- Tasks take longer than expected.
- Workers are blocked waiting on locks, other queues, Futures, or I/O.
- Too few workers for the workload.
- A slow downstream dependency makes workers hold slots too long.
- Tasks are submitted in bursts exceeding the pool's absorption capacity.

A large queue for a brief period is not enough to conclude the pool is broken. What matters is the queue growth rate, the age of the oldest waiting task, completion throughput, and request latency.

### 5.2. Queue size does not show task age

Two queues both holding 100 tasks can be in very different states:

- Queue A: new tasks arrive steadily, workers process fast, the oldest task only waited a few milliseconds.
- Queue B: the head task has waited many seconds and workers are barely completing any tasks.

Also measure queue wait time by recording the enqueue timestamp and the task start timestamp. You can wrap tasks with an object recording `System.nanoTime()` when created/enqueued, then record elapsed time when `run()` begins. With `submit`, preserve `FutureTask` semantics or wrap `Runnable`/`Callable` according to an appropriate design.

### 5.3. Distinguishing the executor work queue from business queues

A producer/consumer application may have two types of queues:

| Queue | What does it hold? | Monitoring meaning |
| --- | --- | --- |
| `ThreadPoolExecutor` work queue | `Runnable`/tasks waiting for a worker to execute | Shows task backlog in the executor |
| Business queue (`BlockingQueue<Job>`) | Messages/jobs waiting for consumers | Shows data backlog of the pipeline |

The business queue can grow while the executor work queue remains empty, for example if consumers are blocked or there are too few consumers. Conversely, the work queue can grow because tasks wait for workers even when the business queue has no items.

Name metrics clearly such as `executor_work_queue_depth` and `job_queue_depth`; do not merge them into a single "queue size" number.

## 6. Reading lock metrics

Current locks provide some information for observation. These are diagnostic APIs, not alternative locking mechanisms.

### 6.1. ReentrantLock

```java
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock lock = new ReentrantLock(true);

boolean locked = lock.isLocked();
boolean hasWaiters = lock.hasQueuedThreads();
int estimatedWaiters = lock.getQueueLength();
boolean fair = lock.isFair();
```

- `isLocked()` indicates whether the lock is currently held.
- `hasQueuedThreads()` indicates whether any threads are waiting for the lock.
- `getQueueLength()` returns an estimate of the number of waiting threads.
- `isFair()` indicates whether the lock is configured with a fairness policy.

These values can change immediately after being read. Do not use `getQueueLength()` as a business condition like "allow write if queue has room"; use actual lock operations or a semaphore to synchronize.

### 6.2. ReentrantReadWriteLock

With a read/write lock, metrics can help distinguish readers and writers:

```java
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

int readers = lock.getReadLockCount();
boolean writerActive = lock.isWriteLocked();
boolean queued = lock.hasQueuedThreads();
int estimatedWaiters = lock.getQueueLength();
```

`getReadLockCount()` is the number of existing read lock holds at the time of observation. Because the lock is reentrant, this value does not necessarily equal the number of reading threads, nor is it the cumulative number of reads. `isWriteLocked()` indicates whether the write lock is held. `getQueueLength()` is still only an estimate.

When writers wait long, combine these metrics with stack traces of readers holding the lock and critical section durations. Do not look only at the current reader count; a single reader holding the lock too long can drive up writer latency.

### 6.3. Not all locks provide the same metric set

`StampedLock` has stamp APIs and optimistic reads different from `ReentrantLock`; do not assume it shares the same queue metrics or semantics. For custom synchronizers, observability depends on the implementation's public API.

Prefer metrics guaranteed by public APIs. Do not rely on reflection to read internal AQS fields or private JDK state; those details can change across versions and be blocked by module encapsulation.

## 7. Correlating thread states, queues, and locks

There is no single formula, but certain combined patterns often help narrow down the cause:

| Combined observation | Hypothesis to test |
| --- | --- |
| Queue growing, active near pool size, many workers `BLOCKED` on same monitor | Monitor contention or owner holding synchronized section too long |
| Queue growing, active near pool size, many workers `WAITING` at `LockSupport.park`/AQS | Possibly waiting on `ReentrantLock`, semaphore, condition, or another synchronizer |
| Queue growing, workers `RUNNABLE`, high CPU | CPU-bound, retry/spin loop, or overly heavy processing |
| Queue growing, workers waiting on same `Future.get()` | Dependent task not finished; check awaited task and risk of pool starvation |
| Business queue growing, executor work queue empty | Too few consumers, consumers blocked, or downstream pipeline slow |
| Queue empty, workers `WAITING` inside queue `take()` | Possibly a normal idle pool |
| Writer latency rising, many readers holding read lock | Long read critical sections or continuous arrival of readers |
| Many threads waiting on one owner ID | Inspect owner thread, stack, and lock hold duration |
| Queue growing, completed count nearly flat | Workers hung, waiting long, or tasks not progressing |
| Many threads `RUNNABLE` yet low CPU time | Threads may be runnable without frequent CPU scheduling, or snapshot spans too short a time |

These patterns are investigative hypotheses. Confirm with multiple snapshots, CPU time, task latency, and stack traces before changing pool configuration or lock types.

## 8. Distinguishing deadlock, starvation, livelock, and saturation

### 8.1. Deadlock

Deadlock occurs when a group of threads forms a cycle waiting for resources. For example:

- Thread A holds lock X and waits for lock Y.
- Thread B holds lock Y and waits for lock X.

Threads in the cycle cannot progress without intervention. `ThreadMXBean.findDeadlockedThreads()` can detect deadlock cycles involving monitors and ownable synchronizers supported by the JVM for monitoring.

```java
long[] deadlockedIds = threadBean.findDeadlockedThreads();

if (deadlockedIds != null && deadlockedIds.length > 0) {
    ThreadInfo[] deadlocked = threadBean.getThreadInfo(
            deadlockedIds,
            true,
            true
    );

    for (ThreadInfo info : deadlocked) {
        if (info != null) {
            System.err.println(
                info.getThreadName() + " " + info.getThreadState()
            );
            for (StackTraceElement frame : info.getStackTrace()) {
                System.err.println("  at " + frame);
            }
        }
    }
}
```

`findDeadlockedThreads()` is more useful than `findMonitorDeadlockedThreads()` when needing to cover ownable synchronizers such as locks in `java.util.concurrent.locks`, if supported by the JVM. If the implementation does not support the required monitoring type, the API may not provide complete results.

### 8.2. Starvation

Starvation is a situation where a thread is not granted enough resources or CPU to make progress while other threads keep proceeding. It does not necessarily form a deadlock cycle, so deadlock detection tools may not detect it.

Signs to look for:

- A group of waiters has continuously increasing wait times.
- Other threads or thread groups continuously complete tasks.
- Fairness policy, thread priorities, or unbalanced load disadvantages one group.
- Writers wait long in a read-heavy workload.

### 8.3. Livelock

Livelock occurs when threads remain active and continually react to each other without completing useful work. Stacks may be `RUNNABLE`, CPU may be high, yet business throughput is low.

For example, two threads continually retry an operation or yield to each other in a protocol that makes no progress. Inspect state logs, retry counts, CPU profiles, and business outcomes.

### 8.4. Saturation

Saturation is when a pool or resource has reached its current processing capacity. Queues may grow and rejections may appear, without necessarily having a deadlock. Remedies may include backpressure, limiting submissions, tuning concurrency, or optimizing tasks; blindly adding threads can overload downstream further.

## 9. Tracking CPU time and contention time

`ThreadMXBean` can provide per-thread CPU time if supported by the JVM:

```java
if (threadBean.isThreadCpuTimeSupported()) {
    if (!threadBean.isThreadCpuTimeEnabled()) {
        threadBean.setThreadCpuTimeEnabled(true);
    }

    long[] ids = threadBean.getAllThreadIds();

    for (long id : ids) {
        long cpuNanos = threadBean.getThreadCpuTime(id);
        long userNanos = threadBean.getThreadUserTime(id);

        System.out.println(
            "threadId=" + id
            + ", cpuNs=" + cpuNanos
            + ", userNs=" + userNanos
        );
    }
}
```

CPU time is the total CPU time a thread has used, not wall-clock latency. To evaluate consumption over an interval, take two samples spaced apart and compute the difference for the same still-alive thread ID.

Do not directly compare cumulative CPU time between long-lived threads and newly created threads. Also handle the case where a thread terminates between two samples.

### 9.1. Enabling contention monitoring when needed

Some JVMs support measuring the time a thread spends blocked or waiting. You can check and enable it:

```java
if (threadBean.isThreadContentionMonitoringSupported()) {
    if (!threadBean.isThreadContentionMonitoringEnabled()) {
        threadBean.setThreadContentionMonitoringEnabled(true);
    }
}
```

Afterward, `ThreadInfo.getBlockedTime()` and `getWaitedTime()` can provide cumulative durations in milliseconds. If monitoring is not enabled or not supported, the value may be `-1`.

Contended time and waited time are not the latency of a specific request. They are thread-level diagnostic data and can carry overhead. Enable only when needed, check JVM support, and evaluate cost on the target environment.

### 9.2. Comparing CPU time with wall-clock time

| Observation pattern | Possible interpretation |
| --- | --- |
| High wall time, low CPU time increase | Thread spends much time waiting on locks, I/O, queues, or dependencies |
| High wall time, CPU time increases nearly proportionally | Thread is doing significant CPU work |
| High CPU, low throughput, high retry count | CAS/spin/retries may consume CPU with little progress |
| Blocked/waited time rises alongside queue backlog | Synchronization bottleneck may be slowing workers |

These are indicators to investigate, not sole proof. CPU time does not include every OS cost or time when the thread is not scheduled.

## 10. A diagnostic collector combining pool, threads, and deadlocks

The following example gathers metrics commonly needed when inspecting a pool. It uses modern JDK public APIs and only reads state for observation.

Create file `ThreadPoolDiagnostics.java`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;

public final class ThreadPoolDiagnostics {

    private final ThreadPoolExecutor executor;
    private final ThreadMXBean threadBean;

    public ThreadPoolDiagnostics(ThreadPoolExecutor executor) {
        if (executor == null) {
            throw new NullPointerException("executor");
        }
        this.executor = executor;
        this.threadBean = ManagementFactory.getThreadMXBean();
    }

    public void dump() {
        BlockingQueue<Runnable> queue = executor.getQueue();

        System.out.println("=== EXECUTOR ===");
        System.out.println("poolSize=" + executor.getPoolSize());
        System.out.println("active~=" + executor.getActiveCount());
        System.out.println("largest=" + executor.getLargestPoolSize());
        System.out.println("taskCount~=" + executor.getTaskCount());
        System.out.println(
            "completed~=" + executor.getCompletedTaskCount()
        );
        System.out.println("workQueueSize=" + queue.size());
        System.out.println(
            "remainingCapacity=" + queue.remainingCapacity()
        );

        boolean monitors =
                threadBean.isObjectMonitorUsageSupported();
        boolean synchronizers =
                threadBean.isSynchronizerUsageSupported();

        ThreadInfo[] infos =
                threadBean.dumpAllThreads(monitors, synchronizers);

        System.out.println("=== THREADS ===");
        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }

            // Quy ước tên worker được ứng dụng cấu hình.
            if (!info.getThreadName().startsWith("orders-worker-")) {
                continue;
            }

            System.out.println(
                info.getThreadName()
                + " state=" + info.getThreadState()
                + " lock=" + info.getLockInfo()
                + " owner=" + info.getLockOwnerName()
                + "/" + info.getLockOwnerId()
            );

            StackTraceElement[] stack = info.getStackTrace();
            int limit = Math.min(stack.length, 5);
            for (int i = 0; i < limit; i++) {
                System.out.println("  at " + stack[i]);
            }
        }

        System.out.println("=== DEADLOCKS ===");
        try {
            long[] ids = threadBean.findDeadlockedThreads();
            if (ids == null || ids.length == 0) {
                System.out.println("none detected");
            } else {
                ThreadInfo[] deadlocked =
                        threadBean.getThreadInfo(ids, monitors, synchronizers);

                for (ThreadInfo info : deadlocked) {
                    if (info != null) {
                        System.out.println(
                            info.getThreadName()
                            + " state=" + info.getThreadState()
                        );
                    }
                }
            }
        } catch (UnsupportedOperationException ex) {
            System.out.println(
                "deadlock detection for synchronizers is unsupported"
            );
        }
    }
}
```

The application should name workers consistently, e.g., via `ThreadFactory`, so the collector filters the right group of threads. Do not call `dump()` too frequently on request-handling paths; run it on a monitoring schedule or trigger upon alerts.

### 10.1. How to use the collector

```java
ThreadPoolDiagnostics diagnostics =
        new ThreadPoolDiagnostics(ordersExecutor);

// Gọi từ health/diagnostic endpoint có kiểm soát
// hoặc từ tác vụ giám sát định kỳ.
diagnostics.dump();
```

The example prints only the first five stack frames to keep reports concise. When deep investigation is needed, save full thread dumps and protect log data because stacks may contain class names, endpoints, or internal details.

## 11. Measuring queue wait time and task execution time

Queue depth is only a count. To understand how backlog affects requests, measure two intervals:

- **Queue wait:** from when the task is enqueued to when a worker starts running it.
- **Execution time:** from when the worker starts running it to when the task finishes.

An illustrative wrapper:

```java
final class TimedRunnable implements Runnable {
    private final Runnable delegate;
    private final long enqueuedAt;
    private final Metrics metrics;

    TimedRunnable(Runnable delegate, Metrics metrics) {
        this.delegate = delegate;
        this.metrics = metrics;
        this.enqueuedAt = System.nanoTime();
    }

    @Override
    public void run() {
        long startedAt = System.nanoTime();
        metrics.recordQueueWait(startedAt - enqueuedAt);

        try {
            delegate.run();
        } finally {
            metrics.recordExecutionTime(
                System.nanoTime() - startedAt
            );
        }
    }
}
```

`Metrics` here is an application abstraction for recording histograms or timers. Use histograms with appropriate percentiles, not just a single average. The wrapper must preserve exception policies, context propagation, and cancellation of the task system. With `submit(Callable)`, wrap Callable/FutureTask appropriately so the caller still receives the Future and exceptions as designed.

If the wrapper is created before the task actually enters the queue, wait time will include the interval from wrapper creation to enqueue. If accurate queue wait is needed, record the timestamp right at the submit/enqueue boundary consistently with the executor.

## 12. Evidence-chain diagnostics

A practical workflow can proceed as follows:

1. **Confirm impact:** have request latency, error rate, timeouts, and throughput changed?
2. **Capture executor metrics:** pool size, active count, queue depth, remaining capacity, completed task rate, and rejected task count.
3. **Capture multiple thread dumps:** take at least several snapshots spaced at a short suitable interval; do not conclude from a single dump.
4. **Group by stack/state:** check whether many workers wait on the same lock, Future, queue, or I/O.
5. **Trace lock owners:** inspect `lockOwnerId`, `lockOwnerName`, held monitors, and held synchronizers.
6. **Check CPU:** compare CPU time between two samples and inspect JFR/profiler if CPU is high.
7. **Check deadlocks:** call `findDeadlockedThreads()` and inspect cycles if any.
8. **Cross-check queue trend:** is the queue growing, flat, or shrinking; how long has the oldest task waited?
9. **Verify hypothesis:** make a controlled change to one factor and watch metrics recover.
10. **Record evidence:** timestamps, JDK, pool configuration, thread dumps, JFR recordings, and relevant metrics.

Do not immediately increase `maximumPoolSize` when the queue grows. If workers are waiting on database connections or a global lock, adding workers can worsen contention and push pressure onto dependencies.

## 13. Using jcmd and JFR for observation over time

`ThreadMXBean` is suited for capturing snapshots via code or JMX. When needing to investigate a running process, modern JDK tools add an external view outside the application.

### 13.1. Thread dumps with jcmd

You can ask the JVM to generate a thread dump:

```bash
jcmd <pid> Thread.print
```

Replace `<pid>` with the process ID of the JVM to inspect. Thread dumps show thread states, stacks, and monitor/lock info provided by the JVM. Take multiple spaced dumps to distinguish threads stationary at the same location from threads still progressing.

Do not take dumps continuously at overly short intervals on systems with tens of thousands of threads. Dump data can be large and diagnostic operations also carry overhead.

### 13.2. Recording Java Flight Recorder

Java Flight Recorder (JFR) is a modern JVM observability tool suited for viewing events over time such as CPU execution samples, monitor contention, thread parks, thread sleeps, allocations, and GC.

Sample command:

```bash
jcmd <pid> JFR.start name=ThreadDiag settings=profile duration=60s filename=thread-diagnostics.jfr
```

After the recording finishes, open the file with Java Mission Control or a compatible JFR reader. Choose recording profile and duration according to acceptable impact; profile recordings can produce substantial data and overhead.

JFR helps answer "what happened in the past 60 seconds?" which a single thread dump cannot answer. It supplements rather than replaces application metrics like queue depth, task latency, and rejection count.

### 13.3. Applications using virtual threads

Virtual threads are the current choice in modern Java for many tasks with I/O wait time. When an application uses virtual threads:

- Do not mechanically apply the "each task is a platform worker" assumption of traditional fixed thread pool models.
- Metrics of one `ThreadPoolExecutor` do not describe all existing virtual threads if the application does not use that executor.
- Use thread dump and JFR tools supporting virtual threads on the deployed JDK to see tasks and park points.
- Continue measuring business queues, dependency wait times, semaphores/connection pools, and request latency; large virtual thread counts do not eliminate external resource limits.

Check documentation for the deployed JDK because virtual thread observability and thread dump formats evolve across versions.

## 14. Limitations and mistakes when reading metrics

| Mistake | Why it is wrong | Solution |
| --- | --- | --- |
| Seeing `WAITING` and concluding the thread is hung | Idle workers or condition waits are normal | Read stacks and wait conditions |
| Looking only for `BLOCKED` to detect lock contention | AQS/`ReentrantLock` usually park and show `WAITING` | Check stacks, lock info, and synchronizers |
| Seeing `RUNNABLE` and concluding high CPU | RUNNABLE does not guarantee CPU consumption | Compare CPU time and profilers |
| Using `getQueueLength()` as a business condition | It is a point-in-time estimate | Use actual acquire/tryAcquire APIs |
| Treating executor counters as an atomic snapshot | Counters change while being read | Attach timestamps and analyze trends |
| Looking only at queue size | Doesn't tell how long tasks have waited | Measure queue wait and oldest task age |
| Merging executor queue and business queue | The two backlogs represent two different layers | Define separate metrics |
| Adding workers when queue grows before finding root cause | May worsen lock or downstream contention | Inspect stacks and dependencies first |
| Taking only one thread dump | One snapshot does not show progress over time | Take multiple spaced snapshots |
| Assuming no deadlock means no starvation | Deadlock detectors do not catch all lack-of-progress forms | Track per-group waiter latency and throughput |
| Enabling contention monitoring always without evaluation | Can introduce overhead | Check support, measure cost, enable purposefully |
| Reading internal AQS fields with reflection | Implementation-dependent and may be blocked by module encapsulation | Use public APIs and JFR |

## 15. Checklist when investigating a slow pool

- Are executor queue and business queue measured separately?
- Is queue depth growing continuously or only during bursts?
- Are active workers close to pool size?
- Is completed task rate dropping?
- Are rejected task count and timeout count rising?
- Are workers `BLOCKED`, `WAITING`, `TIMED_WAITING`, or `RUNNABLE`?
- Do worker stack traces converge on the same lock or dependency?
- Is the lock owner identifiable?
- Are ReentrantLock queue length/read lock count rising persistently?
- Is CPU time rising rapidly or are threads mostly waiting?
- Are there deadlock cycles detected by the JVM?
- Do writers or a task group show signs of starvation?
- How are queue wait time and execution time distributed?
- Do multiple thread dumps show the same group of threads not progressing?
- Does JFR point to monitor contention, thread parks, or CPU hot paths?
- If using virtual threads, do the tools being inspected cover that thread type properly?

## 16. Self-check exercises

1. Why can a `WAITING` thread in a worker pool be a normal state?
2. How does `BLOCKED` differ from `WAITING` when diagnosing locks?
3. Why might a thread waiting on `ReentrantLock` not appear in `BLOCKED`?
4. Does `RUNNABLE` guarantee the thread is using CPU?
5. What types of information does `ThreadMXBean.dumpAllThreads(true, true)` collect?
6. Why should `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` be checked?
7. Is `ThreadPoolExecutor.getActiveCount()` an exact counter at all times?
8. What does rising queue depth together with active count near pool size suggest?
9. Why distinguish the executor work queue from business queues?
10. Can `ReentrantLock.getQueueLength()` be used as a business condition?
11. What error types does `findDeadlockedThreads()` help detect and what does it miss?
12. Distinguish deadlock, starvation, livelock, and saturation.
13. How does CPU time differ from wall-clock latency?
14. Why can `ThreadInfo.getBlockedTime()` return `-1`?
15. What information does JFR add compared to a thread dump?
16. Why does adding workers not always solve queue backlogs?
17. When using virtual threads, why can't you rely solely on metrics of a fixed thread pool?

**Suggested answers:**

1. The worker may be waiting for the queue to receive a task; that is a normal idle state.
2. `BLOCKED` is waiting for an intrinsic monitor; `WAITING` is waiting indefinitely for an action via mechanisms such as park, wait, or join.
3. AQS usually parks threads via `LockSupport`, so the state is typically `WAITING` or `TIMED_WAITING`.
4. No. RUNNABLE also includes threads eligible to run when the scheduler grants CPU and some OS-resource wait situations.
5. Thread state, stack trace, waited lock, owner, and optionally held monitors/ownable synchronizers.
6. Because the JVM might not support one or both types of monitoring info.
7. No. It is an estimate and can change right after being read.
8. The pool may be saturated; inspect task durations, stacks, and dependencies to pinpoint the cause.
9. They hold different types of data and represent backlog at two different layers.
10. No. Queue length is a diagnostic estimate, not a synchronization mechanism.
11. Detects monitor/ownable synchronizer deadlock cycles supported by the JVM; does not detect every starvation, livelock, or external dependency stall.
12. Deadlock is a waiting cycle; starvation is prolonged delay of a thread; livelock is activity without progress; saturation is reaching processing capacity limits.
13. CPU time is the CPU time consumed by the thread; wall-clock latency includes both waiting and processing time.
14. Because contention monitoring is disabled or unsupported by the JVM.
15. JFR records time-series events such as CPU samples, monitor contention, thread parks, allocations, and GC.
16. Extra workers can increase contention on locks or overload downstream dependencies further.
17. Pool metrics only describe that pool; virtual threads and other queues/dependencies require separate tools and metrics.

## 17. References

- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread dumps, CPU time, contention monitoring, and deadlock detection.
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): state, stack trace, lock owner, and synchronizer info.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool metrics, work queue, and task management hooks.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): queue length and lock status for monitoring.
- [Java SE API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): reader count, write lock, and queue metrics.
- [Java SE API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): accessing platform management beans.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api.html): recording and analyzing JVM events.
- [JDK jcmd documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): diagnosing a running JVM process.

**Key takeaway:** Effective thread diagnostics require pairing thread states and stack traces with queue backlogs, task completion rates, and lock metrics. `BLOCKED` primarily indicates intrinsic monitors; AQS-based locks usually park and appear in `WAITING` or `TIMED_WAITING`. Executor counters and queue lengths are observational metrics, not atomic snapshots. Collect multiple timestamped samples, inspect CPU time and lock owners, use deadlock detection for waiting cycles, and verify with JFR or thread dumps before tuning pools.
