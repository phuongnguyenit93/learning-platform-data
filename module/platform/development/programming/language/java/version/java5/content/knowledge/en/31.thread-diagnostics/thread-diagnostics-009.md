# Diagnosing Deadlocks, Contention, and Thread Starvation

## 1. Why is thread diagnostics needed?

A multithreaded application can still accept requests yet respond slowly, lose throughput, or stop making progress. The cause may be a deadlock, a group of threads waiting too long, a thread pool running out of workers, an ever-growing task queue, hung I/O, or tasks contending on the same lock.

Good diagnostics should answer three questions:

1. **Where is the thread?** Is it running CPU, waiting on a monitor, waiting on a condition, waiting on a Future, parked, or blocked in I/O?
2. **What is the thread waiting on?** Which lock, which thread holds the lock, which task needs to finish, or which queue or resource is full?
3. **Is there progress?** Does state change across multiple observations, or is the same group of threads stuck?

Java provides tools still applicable today such as thread dumps, ThreadMXBean, ThreadInfo, jcmd, Java Flight Recorder (JFR), ThreadPoolExecutor metrics, and synchronization APIs in java.util.concurrent. These tools help gather evidence before changing timeouts, pool sizes, or locking schemes.

## 2. Distinguishing thread states

Thread.State has six states. These are JVM-observable states, not the full state of the scheduler or operating system.

| State | Meaning | Common signs |
| --- | --- | --- |
| NEW | Thread has not been started | No running stack yet |
| RUNNABLE | Thread is executing in the JVM or may be waiting for OS-level resources | High CPU, loops, native calls, or I/O |
| BLOCKED | Thread waiting to acquire or reacquire an intrinsic monitor for a synchronized block/method | waiting to lock or blocked on a monitor |
| WAITING | Thread waiting indefinitely for an action from another thread | Object.wait(), Thread.join(), LockSupport.park() |
| TIMED_WAITING | Thread waiting with a time limit | sleep, wait(timeout), join(timeout), timed park |
| TERMINATED | Thread has finished | No running stack remaining |

### 2.1. BLOCKED vs. WAITING

BLOCKED usually indicates the thread is waiting on a synchronized monitor. The thread has not acquired the monitor yet and therefore cannot enter the critical section.

WAITING usually means the thread is deliberately waiting for an event, such as:

- Calling Object.wait() and waiting for another thread to call notify/notifyAll.
- Calling Thread.join() and waiting for the target thread to finish.
- Calling LockSupport.park() or a park-based API such as certain Lock/Condition operations.
- Calling Future.get() and waiting for a task to complete.

With ReentrantLock, threads contending for the lock usually appear in WAITING/park in thread dumps rather than BLOCKED, because this lock uses AQS and LockSupport, not an intrinsic monitor for queuing lock acquisition.

### 2.2. RUNNABLE does not mean currently using CPU

A thread in RUNNABLE may be running on CPU, ready to be granted CPU by the scheduler, or executing a native call that may wait on an underlying resource. Do not conclude a thread is consuming CPU solely from Thread.State.

To determine CPU usage, compare a thread's CPU time across multiple moments or use JFR/profilers. If the stack repeats in the same loop and CPU time rises rapidly, it may be a busy loop. If the stack is in native I/O while CPU time barely increases, the thread may be waiting outside the JVM.

### 2.3. wait, sleep, and locks

- Object.wait() requires the thread to hold the object's monitor; while waiting, it releases that monitor and reacquires it before returning.
- Thread.sleep() pauses the thread for a duration but **does not release any monitor or lock held by the thread**.
- Condition.await() releases the lock bound to the condition per the lock's contract and reacquires it before returning.
- Future.get() waits for a task result; it does not automatically release other locks held by the caller.

Holding a lock while sleeping, waiting on a Future, or calling I/O can prevent other threads from progressing and cause starvation or deadlock.

## 3. Distinguishing deadlock, livelock, starvation, and pool exhaustion

Symptoms can look similar on the surface, but their root causes differ.

| Phenomenon | Description | Evidence to look for |
| --- | --- | --- |
| Deadlock | A group of threads wait on each other in a cycle; no thread in the cycle can continue | Lock ownership cycle or dependency cycle |
| Livelock | Threads remain active, repeatedly yielding/retrying without completing work | Stacks and logs show repeated retries, state not progressing |
| Starvation | A thread or task group is repeatedly denied CPU/lock/resource opportunities | Some threads progress while others wait very long |
| Thread pool exhaustion | All available workers are busy or blocked; new tasks queue up or get rejected | Active count hits limit, queue grows, latency/rejections rise |
| Thread leak | Threads are created but do not terminate after work/lifecycle completes | Thread count climbs over time, many threads hold resources |
| I/O stall | Threads wait on external systems such as database, HTTP, file, or DNS | Stacks in client/native I/O, wait time rises, low CPU |

### 3.1. Deadlock from two locks

Classic example: thread A holds lockA then waits for lockB; thread B holds lockB then waits for lockA.

```text
Thread A                         Thread B
--------                         --------
giữ lockA                        giữ lockB
chờ lockB                        chờ lockA
     |                                |
     +---------- chu trình -----------+

Không thread nào có thể nhả lock đang giữ
vì mỗi thread chỉ nhả sau khi lấy được lock còn lại.
```

Deadlocks can occur with intrinsic monitors, ReentrantLock, and other ownable synchronizers. They can also occur between a lock and a callback, Future, or external resource outside the JVM.

### 3.2. Deadlock from waiting on a task in the same thread pool

Deadlock does not necessarily involve a monitor cycle. For example, a pool has only one worker; a parent task runs on that worker, submits a child task to the same pool, and waits on get(). The child task sits in the queue, but no worker is free to run it.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newFixedThreadPool(1);

Future<String> parent = executor.submit(() -> {
    Future<String> child = executor.submit(() -> "done");
    return child.get();
});
```

The single worker is waiting for child; child needs that exact worker. ThreadMXBean.findDeadlockedThreads() does not necessarily detect this kind of dependency because there is no monitor/ownable synchronizer cycle.

Solutions typically involve avoiding blocking dependencies within the same bounded pool: compose tasks with CompletableFuture, execute the child step directly when appropriate, separate executors by work type, or design concurrency bounds so parent tasks do not occupy all workers while waiting on child tasks.

## 4. Investigation workflow when an application is slow or hung

A repeatable workflow:

1. **Confirm scope:** is the entire application slow, one endpoint slow, one partition, or just one group of tasks?
2. **Collect metrics:** request rate, latency, CPU, heap/GC, thread count, active workers, queue depth, rejections, DB/HTTP wait times.
3. **Take multiple thread dumps:** capture several dumps spaced at a short interval, e.g., 5–10 seconds, to see if stacks and owners change.
4. **Find cycles and wait points:** inspect BLOCKED, WAITING, TIMED_WAITING, lock owners, stack frames, and Future dependencies.
5. **Cross-check metrics:** is the thread pool out of workers, is the queue growing, is downstream timing out?
6. **Isolate root cause:** lock ordering, overly long critical sections, blocking I/O, task dependencies, unbounded queues, missing cancellation, or thread leaks.
7. **Fix the cause and verify:** re-measure latency, throughput, queue, thread count, and thread dumps under the same workload.

Do not immediately increase pool size or timeouts upon seeing waiting threads. If the cause is deadlock, adding workers does not resolve a lock cycle. If downstream is already overloaded, adding workers can push even heavier load onto downstream.

## 5. Taking thread dumps with jcmd

jcmd is the modern JDK tool for sending diagnostic commands to a running JVM. On a machine with multiple JVMs, first list the processes:

```sh
jcmd -l
```

Capture a thread dump with lock information:

```sh
jcmd <pid> Thread.print -l
```

Replace <pid> with the process ID of the JVM under investigation. The command can run on Linux, macOS, or Windows from an appropriate JDK; the executing account needs permission to attach to the process.

To detect hangs rather than just capturing a single point in time, take several dumps 5–10 seconds apart and compare:

- Which threads are always at the same stack frame?
- Which threads wait on the same lock?
- Do lock owners change?
- Do queues and worker counts continue increasing?
- Which threads still have increasing CPU time?

A stack appearing once is not enough to conclude deadlock. A thread may be waiting legitimately, such as a consumer waiting for items on a queue or a worker waiting on a well-designed latch.

### 5.1. Reading a thread dump snippet

Illustrative example:

```text
"worker-A" #41 WAITING (parking)
   java.util.concurrent.locks.LockSupport.park(...)
   java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
   java.util.concurrent.locks.ReentrantLock.lock(...)
   com.example.Service.update(Service.java:82)

"worker-B" #42 BLOCKED
   - waiting to lock <0x...> (a java.lang.Object)
   - locked <0x...> (a java.lang.Object)
   com.example.Service.refresh(Service.java:115)
```

This is an illustrative format, not fixed output for all JDKs. Read the stack from top to bottom to identify the waiting API and trace down to the first frame belonging to application code. For monitors, look for waiting to lock and locked; for ReentrantLock, check ownable synchronizer/owner information when provided by the dump.

### 5.2. Thread dumps do not automatically tell the business task

A worker may have a generic name like pool-3-thread-7. The stack shows which method it is in, but does not necessarily tell which request, job, or tenant brought it there.

Name threads with ThreadFactory, attach correlation IDs to logs/tracing, and record task start/finish times. Do not put sensitive IDs or personal data into thread names because thread dumps are often shared during investigations.

## 6. Thread dumps for virtual threads

Virtual threads were introduced in Java 21. An application can create very large numbers of virtual threads, whereas ThreadMXBean and traditional thread observation tools focus on platform threads. Do not interpret the platform thread count as the total number of existing virtual threads.

On JDK 21 and above, you can create a virtual thread dump using:

```sh
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

This command is useful when needing to observe large numbers of virtual threads. Check jcmd <pid> help Thread.dump_to_file on the exact running JDK to confirm available options.

Java Flight Recorder can record events related to virtual threads, including jdk.VirtualThreadPinned on supported versions. Starting with JDK 24, waiting inside synchronized no longer causes monitor pinning as in JDK 21–23; native/foreign calls can still create pinning situations. When investigating, rely on the actual JDK version and JFR rather than inferring solely from the thread being inside synchronized.

## 7. Detecting deadlocks with ThreadMXBean

ThreadMXBean in java.lang.management provides APIs to observe JVM threads. Two methods have different scopes:

| Method | Scope |
| --- | --- |
| findMonitorDeadlockedThreads() | Finds deadlock cycles based on intrinsic object monitors |
| findDeadlockedThreads() | Finds cycles based on monitors and ownable synchronizers, e.g., ReentrantLock, if supported by the JVM |

Deadlock checking example:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockInspector {
    public static void printDeadlocks() {
        ThreadMXBean mxBean = ManagementFactory.getThreadMXBean();
        long[] ids = null;

        if (!mxBean.isSynchronizerUsageSupported()
                && !mxBean.isObjectMonitorUsageSupported()) {
            System.out.println("Deadlock detection is not supported by this JVM");
            return;
        }

        if (mxBean.isSynchronizerUsageSupported()) {
            ids = mxBean.findDeadlockedThreads();
        } else if (mxBean.isObjectMonitorUsageSupported()) {
            ids = mxBean.findMonitorDeadlockedThreads();
        }

        if (ids == null || ids.length == 0) {
            System.out.println("No deadlock found in the supported lock types");
            return;
        }

        boolean monitors = mxBean.isObjectMonitorUsageSupported();
        boolean synchronizers = mxBean.isSynchronizerUsageSupported();
        ThreadInfo[] infos = mxBean.getThreadInfo(ids, monitors, synchronizers);

        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }
            System.out.printf(
                    "Thread %s (%d), state=%s, waitsFor=%s, owner=%s (%d)%n",
                    info.getThreadName(),
                    info.getThreadId(),
                    info.getThreadState(),
                    info.getLockName(),
                    info.getLockOwnerName(),
                    info.getLockOwnerId());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }
        }
    }
}
```

If the JVM does not support ownable synchronizer usage, for example, it only checks monitors. A null result means no cycle within this API's scope was found; it **does not prove the entire application has no logical deadlock**.

findDeadlockedThreads() does not detect every dependency cycle such as a parent task waiting on a child task in the same pool, a queue with no consumer, waiting on an external service, or an application protocol forgetting to send a signal. Those cases require thread dumps, metrics, and traces for analysis.

### 7.1. Inspecting a thread's locks and stack

ThreadInfo provides useful information:

- getThreadState(): the thread's JVM state.
- getLockName(): name of the lock the thread is waiting on, if any.
- getLockOwnerName() and getLockOwnerId(): the thread owning the lock if determinable.
- getLockedMonitors(): monitors currently held by the thread, if supported by the JVM and requested.
- getLockedSynchronizers(): ownable synchronizers currently held by the thread.
- getStackTrace(): stack at the time info was retrieved.

This data is a snapshot at the moment of the call. Threads can change state immediately afterward; combine multiple dumps and metrics.

## 8. Diagnosing thread pool worker exhaustion

With ThreadPoolExecutor, useful metrics typically include:

| Metric | Meaning |
| --- | --- |
| getPoolSize() | Current number of workers |
| getActiveCount() | Approximate number of workers actively executing tasks |
| getLargestPoolSize() | Largest number of workers that have ever existed |
| getQueue().size() | Number of tasks waiting in the queue at read time |
| getTaskCount() | Approximate total number of tasks scheduled |
| getCompletedTaskCount() | Approximate number of completed tasks |

Example:

```java
import java.util.concurrent.ThreadPoolExecutor;

public final class PoolDiagnostics {
    public static void print(ThreadPoolExecutor pool) {
        System.out.printf(
                "pool=%d active=%d largest=%d queued=%d tasks=%d completed=%d%n",
                pool.getPoolSize(),
                pool.getActiveCount(),
                pool.getLargestPoolSize(),
                pool.getQueue().size(),
                pool.getTaskCount(),
                pool.getCompletedTaskCount());
    }
}
```

These values are estimates/snapshots and can change right while being read. Use them to track trends, not as an exact statistical transaction.

### 8.1. Signs of pool saturation

- activeCount stays near maximumPoolSize for a long time.
- Queue grows continuously or fails to drain after incoming load stabilizes.
- completedTaskCount grows slowly relative to submission rate.
- Task queue wait time increases.
- Rejected tasks appear when the queue is full or the executor is shut down.
- Thread dumps show most workers waiting on the same downstream or waiting on Futures.

A full pool is not always a bug. A busy pool with a stable queue and good throughput may be operating at full capacity properly. Problems appear when queue/latency grows uncontrollably, rejections rise, or workers stop progressing.

Note when reading configuration: pools created by Executors.newFixedThreadPool use an unbounded queue. Hence, a fixed worker count does not mean queued tasks are bounded; when submission rate exceeds processing rate for a long time, the queue can keep growing and cause memory pressure.

### 8.2. Distinguishing pool saturation from hung workers

If the queue grows while workers still show diverse stacks and high CPU/throughput, incoming load may exceed processing capacity.

If all workers repeat the same stack waiting on HTTP/database, check timeouts, connection pools, and downstream. If workers wait on Future.get() of another task in the same executor, check dependencies and worker count. If workers hold locks while waiting on I/O, check critical sections.

## 9. Thread contention and CPU time

ThreadMXBean can provide CPU time and contention time for platform threads, depending on JVM support and enabled features.

- getThreadCpuTime(id) gives cumulative CPU time of the thread.
- getThreadUserTime(id) gives user-mode CPU time.
- ThreadInfo.getBlockedTime() and getWaitedTime() are meaningful when contention monitoring is supported and enabled.

Contention monitoring can be enabled in diagnostic environments:

```java
ThreadMXBean mxBean = ManagementFactory.getThreadMXBean();
if (mxBean.isThreadContentionMonitoringSupported()) {
    mxBean.setThreadContentionMonitoringEnabled(true);
}
```

This feature can add overhead; enable intentionally, monitor for the needed window, and disable after investigation if the environment requires.

To evaluate thread CPU, take two samples spaced at an interval:

```java
if (!mxBean.isThreadCpuTimeSupported()) {
    return;
}
if (!mxBean.isThreadCpuTimeEnabled()) {
    mxBean.setThreadCpuTimeEnabled(true);
}

long before = mxBean.getThreadCpuTime(threadId);
// Chờ một khoảng thời gian trong bộ giám sát, không sleep trong critical section.
long after = mxBean.getThreadCpuTime(threadId);
long cpuDeltaNanos = (before >= 0 && after >= before)
        ? after - before
        : -1;
```

getThreadCpuTime can return -1 if the JVM does not support or could not collect CPU time. Enabling CPU-time monitoring can carry overhead, so enable only when needed. cpuDeltaNanos rising rapidly while wall-clock increases little may indicate a thread computing heavily. Wall-clock rising sharply while CPU time barely changes usually suggests the thread is waiting on a lock, queue, or I/O. Cross-check stacks because a single sample is insufficient for conclusions.

## 10. Recording traceable tasks and threads

Default executor thread names usually do not state their function. You can use ThreadFactory to assign names:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();
ThreadFactory factory = task -> {
    Thread thread = new Thread(task);
    thread.setName("catalog-worker-" + sequence.incrementAndGet());
    return thread;
};

ExecutorService executor = Executors.newFixedThreadPool(8, factory);
```

Besides thread names, each task should record:

- Task ID or correlation ID.
- Enqueue, start, and finish timestamps.
- Task type and owning executor.
- Queue wait time, execution time, and outcome.
- Exceptions, cancellation, and timeouts.

Do not log every thread state transition continuously in production without evaluating overhead. Use aggregated metrics and sampled tracing; enable detailed logging during investigation windows.

## 11. Using Java Flight Recorder to find bottlenecks

Java Flight Recorder (JFR) is a runtime event recording tool with low overhead when properly configured. It helps analyze:

- CPU hot methods and thread execution samples.
- Java monitor contention.
- Thread park, sleep, and wait.
- Socket/file I/O and wait durations.
- Garbage collection and allocation pressure.
- Virtual thread pinning on JDKs supporting the corresponding event.

You can start a recording using jcmd:

```sh
jcmd <pid> JFR.start name=thread-diagnostics settings=profile duration=60s filename=thread-diagnostics.jfr
```

Open the recording file with Java Mission Control (JMC) or a compatible JFR analysis tool. profile is a configuration capturing more detail than the default configuration; evaluate overhead and data policies before enabling for long periods in production.

JFR adds a time-series perspective, whereas thread dumps are snapshots. Combining both makes it easier to tell whether a thread is waiting transiently or stuck for a long period.

## 12. Common causes and remedies

| Cause | Signs | Remedy direction |
| --- | --- | --- |
| Locking in different orders | Multiple threads wait on lock owners forming a cycle | Enforce a consistent lock order; keep critical sections short |
| I/O while holding a lock | Other threads wait on lock while owner waits on network/file/database | Move I/O outside lock; lock only when reading/writing state |
| Waiting on Future in the same pool | Workers wait on child tasks sitting in the queue | Compose dependencies asynchronously or separate executors |
| Unbounded queue | Queue/heap grows, latency rises | Bounded queue, backpressure, and explicit rejection policy |
| Slow downstream | Many workers wait on client or connection | Timeouts, bulkheads, concurrency limits, and check downstream |
| Consumer stopped while producer continues | Queue fills, producer blocks or rejects | Lifecycle design, poison pill/cancel, and consumer monitoring |
| Livelock from concurrent retries | CPU active but tasks do not complete | Jittered backoff, retry limits, and arbitration mechanism |
| Starvation due to fairness | Some threads wait very long even though lock is released often | Shorten critical sections; consider fair locks when appropriate and measure performance |
| Thread leak | Thread count climbs across cycles | Manage executor lifecycle, close resources, check manually created threads |
| Connection pool exhausted | Workers wait for connections while requests hold connections too long | Measure borrow time, close connections properly, review pool size and transaction scope |

### 12.1. Acquisition order for multiple locks

If an operation requires two locks, all code paths should acquire them in the exact same order. For example, require always acquiring accountLock before ledgerLock; no code path should acquire ledgerLock and then accountLock.

If ordering cannot be unified, tryLock with a timeout and bounded rollback/retry can be used. Timed locks only help escape indefinite waiting; they do not fix invariants or guarantee retries will succeed.

A fair ReentrantLock can reduce new threads cutting ahead of threads that have waited long, but does not guarantee the scheduler grants CPU to every thread on time and can often reduce throughput. Enable fairness only when fairness requirements are clear and measured under real workloads.

### 12.2. Retries and livelock

Two threads can repeatedly detect conflict, back off together, retry, and collide again. Both stay running without making progress. Jittered backoff, priority arbitration, or a coordinator can reduce repeated collisions.

Do not rely on Thread.yield() as a guarantee that the scheduler will switch CPU to another thread. It is only a hint to the scheduler and behavior is platform-dependent.

## 13. Virtual threads and how to read waiting signs

Virtual threads are suited for many concurrent I/O tasks because creation and waiting cost less than platform threads in many workloads. However, a large number of virtual threads in WAITING does not automatically mean the thread pool is exhausted.

When investigating applications using virtual threads:

- Distinguish virtual thread count from carrier/platform thread count.
- Find which downstream, semaphore, or lock virtual threads are waiting on.
- Inspect JFR to identify pinning, blocking I/O, and wait durations.
- Use thread dumps supporting virtual threads on the corresponding JDK.
- Bound external resources using semaphores, connection pools, or bulkheads; do not flood downstream with requests just because virtual threads are cheap.

Virtual threads do not make database connections, file descriptors, CPU, or API quotas infinite. If thousands of virtual threads all wait on 20 connections, the bottleneck is still the connection pool.

## 14. Diagnostic checklist by symptom

| Symptom | First check |
| --- | --- |
| CPU near 100%, high latency | CPU profile/JFR, RUNNABLE stacks, loops, and allocations |
| Low CPU, requests hanging | Thread dumps, lock owners, Futures, queues, I/O timeouts |
| Many threads BLOCKED | Monitor owners, critical sections, and lock ordering |
| Many threads WAITING/parking | Locks/AQS, Conditions, Futures, queues, and predicates |
| Active workers equal max, queue growing | ThreadPoolExecutor metrics, task durations, and downstream |
| Thread count climbing continuously | ThreadFactory, executor lifecycle, non-terminating tasks |
| Only some requests slow | Correlation IDs, traces, per-endpoint pool/connection contention |
| Many virtual threads but few platform threads | Virtual thread dump/JFR, pinning, and resource limits |

## 15. Self-check exercises

### Exercise 1: BLOCKED or WAITING?

A thread waits to enter a synchronized method because another thread holds the monitor. Which state is typically seen?

**Answer:** BLOCKED. If waiting on an AQS-based ReentrantLock, the thread is usually parked and appears as WAITING or TIMED_WAITING.

### Exercise 2: Is RUNNABLE definitely using CPU?

A thread is in RUNNABLE but CPU time barely increases. Can we conclude it is computing?

**Answer:** No. It may be waiting on resources in a native call or the operating system. Cross-check stack, CPU time delta, and JFR.

### Exercise 3: Deadlock via Future

A pool has one worker. A task running on that worker submits a child task to the same pool and calls get(). Why can it hang?

**Answer:** The sole worker is occupied by the waiting parent task; the child task sits in the queue with no worker to run it. This is pool starvation/dependency deadlock, which may not be detected by findDeadlockedThreads().

### Exercise 4: Why are multiple thread dumps needed?

A thread is in WAITING in one dump. Is that enough evidence to conclude deadlock?

**Answer:** Not yet. It may be waiting legitimately. Take multiple dumps over time, check lock owners, predicates, whether stacks progress, and related metrics.

### Exercise 5: findDeadlockedThreads

findDeadlockedThreads() returns null. Can we assert the application has no deadlocks?

**Answer:** No. The API finds monitor/ownable synchronizer cycles within its supported scope. It does not detect all dependency cycles through Futures, queues, or external systems.

### Exercise 6: Continuously growing queue

ThreadPoolExecutor has active count equal to maximum and the queue grows for several minutes. Should we just increase maximum pool size?

**Answer:** Not yet. First inspect task duration, CPU, downstream, connection pools, and rejections. Adding workers can overload downstream further. Bound queues/apply backpressure and address the root cause.

### Exercise 7: Sleep inside synchronized

A thread calls Thread.sleep() inside a synchronized block. Can another thread acquire that monitor while the first thread sleeps?

**Answer:** No. Sleep does not release the monitor. If needing to wait on a condition, use wait() on the proper monitor or Condition.await() on the proper lock and always check the predicate in a while loop.

### Exercise 8: Waiting virtual threads

A system has many virtual threads in WAITING. Does that automatically prove the carrier pool is exhausted?

**Answer:** No. Virtual threads can park without occupying carriers. Inspect thread dumps/JFR, pinning, downstream, and actual resource limits.

## 16. Reference materials

- [Java SE 25 API — Thread.State](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html): thread states.
- [Java SE 25 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): CPU time, contention, and deadlock detection.
- [Java SE 25 API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): stack, lock owner, held monitors and synchronizers.
- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool sizing, queues, metrics, and rejection.
- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark.
- [JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): analyzing Java Flight Recorder recordings.
- [jcmd command documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): diagnostic commands for a running JVM.

**Key takeaway:** Read thread states together with stacks, lock owners, and metrics over time. Deadlock is a waiting cycle; pool exhaustion is lack of available workers; starvation is lack of progress opportunity; livelock is repeated activity without completion. Use thread dumps, ThreadMXBean, jcmd, JFR, and executor metrics to find root causes before changing configuration.
