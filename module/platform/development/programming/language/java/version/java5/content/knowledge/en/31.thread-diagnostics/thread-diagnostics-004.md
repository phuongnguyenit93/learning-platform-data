# Reading Thread Stack Traces to Locate Blocking Points

## 1. What does a thread dump stack trace tell us?

When a thread is not making progress, a state name like BLOCKED, WAITING, or TIMED_WAITING only tells you the type of wait. The stack trace tells you **which call the thread is in, which methods it passed through, and the call path from application code to synchronization or I/O APIs**.

A thread dump is a snapshot of threads at a point in time. Each thread typically has:

- Thread name and thread ID.
- Observed state.
- Stack trace from the most recent frame down to callers.
- Information about the monitor or synchronizer being waited on, if provided by the JVM.
- Lock owner information where determinable.

Reading stack traces properly helps answer questions: which monitor is the thread waiting to acquire, which lock/condition/permit is it parked for, is it sleeping or waiting on another thread, or is it stuck in I/O? You can then trace back through the callers to find the application code causing the wait state.

A thread dump stack trace differs from an exception stack trace. An exception trace describes the call path at the time an exception was created; a thread dump describes where threads were active or waiting at the time the dump was taken.

## 2. Basic structure of a thread dump

A section of a HotSpot thread dump typically looks like:

```text
"request-worker-7" #42 prio=5 os_prio=0
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.cache.Cache.get(Cache.java:84)
        - waiting to lock <0x0000000712345678>
          (a java.util.HashMap)
        at com.example.service.ProfileService.load(ProfileService.java:51)
        at com.example.web.ProfileController.show(ProfileController.java:28)
        ...

   Locked ownable synchronizers:
        - <0x000000071234abcd>
          (a java.util.concurrent.locks.ReentrantLock$NonfairSync)
```

This is an illustrative format example; actual content varies by JVM, JDK version, and synchronizer type.

Parts to read:

1. The first line gives the thread name and JVM metadata.
2. The state line gives the observed state.
3. The `at ...` frames show the call stack.
4. Lines like `waiting to lock` or `parking to wait for` may indicate the lock being waited on.
5. `locked` lines or the `Locked ownable synchronizers` list may indicate locks the thread is holding.
6. Lower frames usually trace back to the caller in the application.

Do not just capture a single state line. A thread BLOCKED at `Cache.get` has a different meaning from a thread WAITING at `CountDownLatch.await` or a thread TIMED_WAITING at `Thread.sleep`.

## 3. Reading stack frames from top to bottom

In a thread dump, the first frame is usually the most recent location where the thread is executing or blocked. Subsequent frames are the callers that invoked the frame above.

Example:

```text
at java.lang.Object.wait(Native Method)
at com.example.queue.Worker.awaitNext(Worker.java:72)
at com.example.queue.Worker.run(Worker.java:41)
at java.lang.Thread.run(Thread.java:...)
```

How to read it:

- The thread is waiting inside `Object.wait()`.
- The direct call from application code is `Worker.awaitNext`, line 72.
- Worker was started via `Worker.run`, line 41.
- `Thread.run` is the entry point of the thread.

When finding the root cause, start at the top frame to identify the waiting operation, then move down to the first frame belonging to an application package. That frame is usually the first code location to inspect.

Do not assume the top frame is always a bug. It may be a properly designed waiting point; the real cause might lie in a caller holding a lock too long or failing to send a signal.

File and line number information depends on debug information retained in class files. If the dump only displays `Unknown Source`, lacks line numbers, or only shows `Native Method`, use a build with appropriate debug symbols and match the class/method name against source code. Do not guess code lines from a frame without a line number.

## 4. Identifying application frames vs. library frames

A stack trace usually mixes multiple layers:

| Frame group | Example | Meaning |
|---|---|---|
| JDK runtime | `java.lang.Object.wait`, `Thread.sleep` | Platform API performing the wait operation |
| Concurrent library | `LockSupport.park`, AQS, `FutureTask.get` | Synchronization mechanism or waiting for a result |
| Framework | Servlet container, HTTP client, database driver | Infrastructure layer executing requests |
| Application | `com.example.service...` | Where business code calls the API or holds locks |

Find the first frame belonging to your application's namespace. Then read the caller frames to understand the path from a request, message consumer, or scheduled task to the wait operation.

If the stack trace only contains framework/JDK frames, still trace the caller and thread name to identify the business work. You can use request IDs, trace IDs, or correlated logs to link a thread dump to a specific request.

## 5. Identifying waiting to acquire an intrinsic monitor

If a thread is BLOCKED trying to enter `synchronized`, the stack trace usually stops at the method or code line needing the monitor.

Example:

```java
public String get(String key) {
    synchronized (cache) {
        return cache.get(key);
    }
}
```

The thread dump may show:

```text
"request-worker-7" BLOCKED
    at com.example.Cache.get(Cache.java:84)
    - waiting to lock <0x...> (a java.util.HashMap)
    at com.example.ProfileService.load(ProfileService.java:51)
```

How to investigate:

1. Identify the object monitor in the `waiting to lock` line.
2. Find the thread holding that monitor in the dump.
3. Read the owner's stack trace to see where the owner holds the monitor.
4. Check whether the owner calls I/O, sleep, callbacks, or another lock inside the synchronized region.
5. Check multiple dumps to see whether the wait lasts long or is just brief contention.

A BLOCKED thread is not necessarily deadlocked. If the owner is executing a short critical section and then releases the monitor, the waiter can proceed normally.

## 6. Finding the monitor owner from lock info

In a HotSpot dump, a thread waiting to enter a monitor may display the lock object address. The owner thread may have a `locked <...>` line with the same object identifier.

Illustrative example:

```text
"worker-A" BLOCKED
    at com.example.Cache.refresh(Cache.java:90)
    - waiting to lock <0x0000000012345678>
      (a java.util.HashMap)

"worker-B" RUNNABLE
    at com.example.Cache.rebuild(Cache.java:130)
    - locked <0x0000000012345678>
      (a java.util.HashMap)
```

In the example, worker-B is the owner of the monitor that worker-A is waiting for. Read worker-B's stack to find why it holds the monitor.

Object identifiers in thread dumps depend on the tool/JVM; do not treat displayed addresses as stable identifiers across different dumps. Match within the same dump and rely on the lock owner information provided by the JVM.

## 7. Identifying Object.wait() and monitor waiting states

When the stack trace contains `Object.wait`, the thread is waiting on the wait set of an intrinsic monitor:

```text
"queue-consumer" WAITING (on object monitor)
    at java.lang.Object.wait(Native Method)
    at java.lang.Object.wait(Object.java:...)
    at com.example.Queue.awaitItem(Queue.java:64)
    - waiting on <0x...> (a java.lang.Object)
    at com.example.QueueConsumer.run(QueueConsumer.java:31)
```

Unlike BLOCKED when waiting to enter synchronized, `Object.wait()` releases the monitor while waiting. When notified or timed out, the thread must reacquire the monitor before continuing.

Points to investigate:

- Is the predicate the thread is waiting on being updated?
- Is there a code path calling `notify()` or `notifyAll()` on the exact same object?
- Does the notifying thread acquire the same monitor?
- Does any error or shutdown branch forget to wake up waiters?
- Does the waiter check the predicate in a `while` loop?

A waiter in WAITING may be completely normal if the queue is empty and the producer will add items later. It is suspicious when there is no progress path for the predicate to become true.

## 8. Identifying LockSupport.park and AQS

Modern synchronizers such as `ReentrantLock`, `Semaphore`, `CountDownLatch`, and some Futures use a park mechanism to wait. Stack traces typically contain frames such as:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
at java.util.concurrent.locks.ReentrantLock$Sync.lock(...)
at java.util.concurrent.locks.ReentrantLock.lock(...)
at com.example.service.OrderService.update(OrderService.java:108)
```

Internal frame names may differ across JDKs. The general meaning is that the thread is parked in a synchronization mechanism, not waiting on an intrinsic monitor.

Check further:

- Which lock/synchronizer is the thread waiting on?
- Who owns that synchronizer?
- Is there a corresponding owner thread in the dump?
- Is the thread parked due to a lock, condition, semaphore, or Future?
- Is there a timeout or interrupt path to exit?

Do not conclude there is no lock contention just because the state is not BLOCKED. `Thread.State.BLOCKED` only describes waiting for an intrinsic monitor; AQS/LockSupport is usually represented as WAITING or TIMED_WAITING.

## 9. Identifying ReentrantLock contention

When a thread calls `ReentrantLock.lock()` while the lock is already held by another thread, the waiter can park in AQS. The stack trace typically shows the call from application code passing through `ReentrantLock` and `LockSupport`.

```java
private final Lock lock = new ReentrantLock();

public void update() {
    lock.lock();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

If multiple threads stop at `OrderService.update` or the same helper, find the thread holding the ownable synchronizer. ThreadInfo or thread dumps can list held synchronizers and owner information.

Do not look only at the `LockSupport.park` frame and assume the bug is in the JDK. That frame is the waiting mechanism; the application caller frame and owner stack usually help find the root cause.

## 10. WAITING on Condition.await()

With `Condition.await()`, the thread usually parks via the synchronizer mechanism. The stack may contain:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionNode.block(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionObject.await(...)
at com.example.buffer.BoundedBuffer.take(BoundedBuffer.java:76)
```

How to investigate:

- Identify the corresponding Condition, e.g., `notEmpty` or `notFull`.
- Read the predicate in the `while` loop.
- Find all paths that update the predicate.
- Find the paths calling `signal()` or `signalAll()`.
- Check whether shutdown updates state and wakes up waiters.

During await, the thread releases the associated lock and reacquires the lock before returning or throwing an exception. The stack trace only shows the wait location; read the code to confirm the predicate and signal protocol are correct.

## 11. Identifying Semaphore.acquire()

A thread waiting for a Semaphore permit can park via AQS:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquireSharedInterruptibly(...)
at java.util.concurrent.Semaphore.acquire(...)
at com.example.gateway.RemoteGateway.call(RemoteGateway.java:55)
```

The application frame indicates the request is waiting for a permit before calling downstream.

Check:

- Does the initial permit count match the resource capacity?
- Is there any code path that acquires but forgets to release?
- Is the permit released in `finally` after a successful acquire?
- Do requests hold permits during overly long I/O?
- Is there a timeout or fast rejection when a permit cannot be obtained?
- Are too many threads queuing up for permits instead of using admission control?

A semaphore with a large queue of waiters may indicate a slow downstream or too few permits; cross-check permit hold duration and actual latency.

## 12. Identifying Future.get() and waiting for results

A thread calling `Future.get()` may wait for a task to complete. The stack trace may show:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.FutureTask.awaitDone(...)
at java.util.concurrent.FutureTask.get(...)
at com.example.service.ReportService.generate(ReportService.java:142)
```

Investigate from both sides:

- **Caller:** why must it wait for the result? Can a timed get, async composition, or returning an accepted/processing status be used?
- **Executing task:** which worker is running the task? Is the task blocked on I/O, a lock, or processing CPU?
- **Executor:** are there enough workers? Are tasks waiting in the queue? Is there a deadlock caused by a task in the pool waiting for another task when the pool has run out of workers?

If a task in a fixed-size thread pool submits a child task to the same pool and then calls `get()`, all workers may become occupied by parent tasks waiting on child tasks; child tasks have no worker left to run. Stack traces of both callers and executor workers help identify this type of thread starvation.

## 13. Identifying Thread.join()

A thread calling `join()` waits for the target thread to finish. The stack trace may stop at:

```text
at java.lang.Object.wait(Native Method)
at java.lang.Thread.join(Thread.java:...)
at com.example.service.BatchService.awaitWorker(BatchService.java:90)
```

In this case, the waiting thread is not necessarily deadlocked. It is waiting for the target thread to finish.

Determine:

- Which thread is the target thread?
- What state is the target thread in and where is its stack trace?
- Is the target thread waiting back on the caller or waiting on a lock held by the caller?
- Is the caller holding a monitor while calling join?

A common bug is calling join inside a synchronized block while the target thread needs the same monitor to complete. The caller holds the monitor and waits for the target thread; the target thread waits for the monitor held by the caller. This can create a deadlock.

## 14. Identifying Thread.sleep() and polling

A stack trace with `Thread.sleep` shows the thread is sleeping for a duration:

```text
at java.lang.Thread.sleep(Native Method)
at com.example.scheduler.Poller.run(Poller.java:48)
```

Sleep does not release monitors on its own. If the caller frame lies inside a synchronized method/block, the thread keeps holding the monitor throughout the sleep duration.

Check:

- Is sleep inside a critical section?
- Is this a continuous polling loop?
- Can BlockingQueue, Condition, events, or a scheduled task be used instead of polling?
- Does the interval cause unnecessary latency or high wakeup load?
- Is interrupt handled so the worker can shut down quickly?

A single thread TIMED_WAITING in sleep is usually not a problem. Many sleeping threads holding a monitor or polling too aggressively can cause stalls and latency.

## 15. Identifying I/O waits and native frames

A stack trace may stop in a socket, file, or database driver:

```text
at sun.nio.ch.Net.poll(Native Method)
at sun.nio.ch.SocketDispatcher.read(...)
at sun.nio.ch.NioSocketImpl.implRead(...)
at java.net.Socket$SocketInputStream.read(...)
at com.example.client.RemoteClient.fetch(RemoteClient.java:73)
```

Actual frame names depend on the JDK and library. The key point is that I/O waiting is not necessarily represented by `Thread.State.BLOCKED`. A thread can be RUNNABLE in the JVM state model even while waiting on a native or operating system operation.

When seeing an I/O frame:

- Identify the host/endpoint or resource involved from logs/traces.
- Check connect/read/request timeouts.
- Check the connection pool and how many threads are waiting for a connection.
- Check downstream latency and network.
- See whether the thread holds a monitor or permit throughout the I/O.
- Compare multiple dumps to see if threads are stuck at the same dependency.

Do not immediately enlarge the thread pool when seeing many threads in I/O. First check timeouts, pools, and downstream capacity; adding threads can increase concurrent requests and overload the dependency further.

## 16. Using Thread.getStackTrace() and Thread.getAllStackTraces()

For the current thread, you can retrieve the stack trace with:

```java
StackTraceElement[] frames =
        Thread.currentThread().getStackTrace();

for (StackTraceElement frame : frames) {
    System.out.println(frame);
}
```

To retrieve stacks of live threads in the JVM:

```java
import java.util.Map;

Map<Thread, StackTraceElement[]> all =
        Thread.getAllStackTraces();

for (Map.Entry<Thread, StackTraceElement[]> entry
        : all.entrySet()) {
    Thread thread = entry.getKey();

    System.out.println(
            thread.getName() + " " + thread.getState());

    for (StackTraceElement frame : entry.getValue()) {
        System.out.println("    at " + frame);
    }
}
```

This approach is useful for in-application diagnostics or tests. However, it only provides stack frames; it does not provide full monitor owner and ownable synchronizer metadata like ThreadMXBean/ThreadInfo.

Capturing stacks of all threads has overhead and the result is still a snapshot. Do not call it repeatedly on hot paths or use the result to control synchronization.

## 17. Using ThreadMXBean and ThreadInfo to retrieve stacks with lock metadata

JMX provides structured APIs to retrieve thread info:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.lang.management.MonitorInfo;
import java.lang.management.LockInfo;

public final class ThreadDumpReader {
    public static void printThreads() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        boolean monitors = bean.isObjectMonitorUsageSupported();
        boolean synchronizers = bean.isSynchronizerUsageSupported();

        ThreadInfo[] infos =
                bean.dumpAllThreads(monitors, synchronizers);

        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }

            System.out.println(info.getThreadName()
                    + " state=" + info.getThreadState());
            System.out.println("waiting lock=" + info.getLockInfo());
            System.out.println("owner="
                    + info.getLockOwnerName()
                    + " id=" + info.getLockOwnerId());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }

            for (MonitorInfo monitor : info.getLockedMonitors()) {
                System.out.println("    locked monitor=" + monitor);
            }

            for (LockInfo lock : info.getLockedSynchronizers()) {
                System.out.println("    locked synchronizer=" + lock);
            }
        }
    }
}
```

`ThreadInfo` combines the stack trace with state, lock being waited on, owner, held monitors, and held synchronizers (if supported by the JVM and requested).

Lock getters may return null or empty arrays when no corresponding data exists. Monitor/synchronizer usage may not be supported by the JVM; check capabilities before requesting.

This is a monitoring API, not a synchronization primitive. Results are not an atomic snapshot of the entire application and may already be stale by the time they are printed.

## 18. Reading lock owner and distinguishing waiting locks from held locks

In `ThreadInfo`, the concepts differ:

| API | Information |
|---|---|
| `getLockInfo()` | Lock the thread is waiting on or associated with the wait state |
| `getLockOwnerId()` | Thread ID of the owner if determinable; may be -1 |
| `getLockOwnerName()` | Name of the owner if determinable |
| `getLockedMonitors()` | Monitors the thread is holding |
| `getLockedSynchronizers()` | Ownable synchronizers the thread is holding |
| `getStackTrace()` | Stack frames at the time info was retrieved |

A thread waiting on `Object.wait()` has released the monitor while waiting; hence it does not necessarily have a lock owner like the case of BLOCKED waiting to enter a monitor. A thread parked on a Condition has also released the associated lock during await.

If `getLockOwnerId()` returns -1, do not infer there is no contention; that wait type may have no current owner or the JVM may not identify an owner for that synchronizer type.

## 19. Identifying deadlocks across multiple stack traces

Deadlock typically manifests as a chain of threads waiting for locks whose owners are in turn waiting for locks held by other threads. Example:

```text
Thread A:
    waiting to lock L2
    owns L1

Thread B:
    waiting to lock L1
    owns L2

Wait-for cycle:
    A -> L2 (owned by B)
    B -> L1 (owned by A)
```

When reading a dump:

1. Find BLOCKED threads or threads parked waiting on a synchronizer.
2. Identify the lock being waited on and its owner.
3. Find the owner's stack.
4. Repeat to build the wait chain.
5. If the chain cycles back to the starting thread, there is a wait cycle to investigate.

Not every group of BLOCKED threads is a deadlock. Deadlock requires a dependency cycle; a thread waiting on an owner that is running normally is not enough to conclude deadlock.

`ThreadMXBean.findDeadlockedThreads()` can be used to assist in detecting deadlocks on monitors and ownable synchronizers. Results still need stack traces and a lock graph to understand the root cause.

## 20. Taking thread dumps with jcmd

On modern JDKs, `jcmd` is the appropriate tool to request a running JVM to print a thread dump:

```text
jcmd <pid> Thread.print
```

To also request lock information:

```text
jcmd <pid> Thread.print -l
```

Workflow:

1. Identify the correct PID of the JVM.
2. Run the command from an environment with appropriate attach permissions.
3. Save the output with a timestamp.
4. Repeat a few times at an appropriate interval if observing progress is needed.
5. Compare thread names, states, stacks, and lock owners across dumps.

In production environments, follow access permissions and operational procedures. Thread dumps can contain class names, paths, SQL, or sensitive data in stacks/logs; store and share according to security policies.

## 21. Comparing multiple dumps to distinguish short waits from bottlenecks

One dump is only a single point in time. Taking multiple spaced dumps helps identify patterns:

| Observation across multiple dumps | Possibility to check |
|---|---|
| Same thread, same frame, same lock owner persists | Critical section held long or owner stuck |
| BLOCKED alternates, owner changes | High contention but making progress |
| Many threads waiting on the same Future | Background task slow or executor lacks workers |
| Many threads parked on Semaphore | Permits held too long or downstream slow |
| Many threads waiting on Condition while predicate unchanged | Missing signal or state transition bug |
| Many threads at the same I/O frame | Dependency/network/connection pool may be bottlenecked |
| Stack changes across dumps | Thread is progressing; check duration of each step |

Comparison should keep the same thread ID or thread name where possible, though thread IDs can be reused after a thread terminates. Correlate thread name, start time, application trace, and timestamp.

## 22. JFR complements stack trace snapshots

Java Flight Recorder (JFR) records events over time, helping supplement thread dumps when needing to understand wait frequency and duration.

Commonly useful events:

- `jdk.JavaMonitorEnter`: time spent waiting to enter an intrinsic monitor.
- `jdk.JavaMonitorWait`: wait time on a monitor.
- `jdk.ThreadPark`: time a thread is parked.
- `jdk.SocketRead` and `jdk.SocketWrite`: socket I/O operations.
- `jdk.FileRead` and `jdk.FileWrite`: file I/O operations.

Thread dumps answer "where is the thread right now?". JFR helps answer "how long did the thread wait, which events recur, and at what frequency?".

Not every event is recorded in every profile. Check recording configuration and event thresholds; do not infer there is no contention just because a recording lacks corresponding events.

## 23. Stack trace reading workflow when threads are not progressing

Follow in order:

1. Take a thread dump using `jcmd <pid> Thread.print -l`.
2. Group threads by state and thread name.
3. Read the top frame to identify the waiting or running API.
4. Go down to the first frame belonging to application code.
5. If there is a monitor/synchronizer, find the owner and read the owner's stack.
6. For `Object.wait`/Condition/latch/semaphore, find the predicate or signal needed for the waiter to proceed.
7. For Future.get/join, identify the target task/thread and check for reverse waiting.
8. For I/O, check timeouts, connection pools, and downstream.
9. Take more dumps to see if stacks/states progress.
10. Use ThreadMXBean/JFR when lock metadata or wait durations are needed.
11. Fix the cause in application code or resource configuration.
12. Re-measure latency, throughput, CPU, and waiting thread counts after changes.

Do not conclude from a single JDK frame. The JDK frame usually tells the waiting mechanism; the application caller, owner stack, and state over time explain why the thread got there.

## 24. Common mistakes when reading stack traces

| Mistake | Consequence | Correct reading |
|---|---|---|
| Looking only at the state line | Not knowing where the thread is waiting | Read stack from top frame down to caller |
| Looking only at JDK frames | Blaming the runtime | Find the first application frame and owner |
| Thinking all lock waits are BLOCKED | Missing AQS/park contention | Recognize LockSupport/AQS and lock metadata |
| Confusing Object.wait with monitor entry | Thinking the waiter still holds the monitor | wait releases monitor then reacquires |
| Thinking WAITING threads are always bugs | False alarms on normal workers/consumers | Identify predicate and wakeup path |
| Not finding the monitor owner | Not knowing which thread holds the lock long | Match lock identity within the same dump |
| Thinking a lock owner always exists for every wait | Misunderstanding Condition/park | Owner may be indeterminable or lock was released |
| Using getState/getStackTrace for control | Races due to snapshot changing | Use real coordination APIs |
| Concluding deadlock from many BLOCKED threads | Does not prove a cycle | Build wait-for graph or use ThreadMXBean |
| Taking only one dump | Cannot distinguish short wait from long bottleneck | Compare multiple dumps/JFR |
| Seeing I/O frames and enlarging thread pool | May overload downstream further | Check timeouts, pools, and dependency capacity |

## 25. Hands-on exercises

**Context:** An API service has a cache using synchronized, a worker using ReentrantLock, a consumer waiting on a queue, and a request waiting on a Future result. The task is to locate waiting points from thread dumps.

### Exercise A — Monitor contention

1. Create two threads sharing a monitor.
2. Have Thread A hold the monitor in a controlled code block.
3. Have Thread B enter synchronized on the same object.
4. Take a thread dump.
5. Find B's application frame and A's owner stack.

### Exercise B — Condition and LockSupport

1. Create a ReentrantLock and Condition.
2. Have a thread wait on await.
3. Take a dump and find the park/AQS/Condition frames.
4. Signal from another thread.
5. Take a subsequent dump and observe the waiting thread reacquiring the lock.

### Exercise C — Future starvation

1. Create a fixed-size executor with few workers.
2. Have each parent task submit a child task to the same executor and call get.
3. Take a thread dump when all workers are waiting on Futures.
4. Identify that child tasks have no worker to run.
5. Fix with async composition, an appropriate executor, or avoiding blocking workers on child tasks in the same pool.

### Exercise D — I/O wait

1. Create a client calling a test endpoint with latency.
2. Take a dump while the request is waiting to read the response.
3. Find the socket/client frame and the calling application frame.
4. Cross-check timeouts, connection pool, and request logs.
5. Try multiple dumps to determine whether the thread is making progress.

### Exercise E — ThreadMXBean and JFR

1. Retrieve ThreadInfo for all threads.
2. Print stack, state, lock owner, and held synchronizers if supported.
3. Record JFR with monitor enter/wait and thread park events.
4. Compare snapshots with time-series data.
5. Write a conclusion with wait location, owner/predicate, wait duration, and evidenced root cause.

**Completion criteria:** read top frames and application callers, distinguish monitor waits from parks, find owners when present, recognize I/O/Future waits, and use multiple dumps or JFR to verify progress.

## 26. Key takeaways

- Thread dumps contain state, stack trace, and lock information; the stack trace describes the thread's location at dump capture time.
- The top frame is usually the most recent location; lower frames are callers. Find the first application frame after JDK/framework APIs.
- `waiting to lock` usually indicates waiting to enter an intrinsic monitor; find the thread holding the same monitor.
- `Object.wait()` releases the monitor while waiting; the waiter must reacquire it before returning.
- `LockSupport.park`/AQS usually indicates a thread waiting on a synchronizer such as ReentrantLock, Condition, Semaphore, or Future.
- A thread waiting on ReentrantLock is usually not in BLOCKED; BLOCKED is reserved for intrinsic monitor entry.
- `Future.get()` and `Thread.join()` require investigating the target task/thread, especially for risks of thread starvation or reverse waiting.
- I/O frames do not necessarily correspond to BLOCKED; check timeouts, connection pools, and downstream.
- `Thread.getStackTrace()` and `Thread.getAllStackTraces()` are useful for observation; ThreadMXBean adds lock owner and synchronizer metadata.
- ThreadInfo lock owner may be indeterminable; Condition/park waiters may have already released the lock while waiting.
- A single dump is a snapshot; compare multiple dumps and use JFR to understand contention duration and frequency.
- Use stack traces to find wait points, then verify predicates, owners, and progress paths in application code.

### Standard references

- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java SE API — StackTraceElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackTraceElement.html)
- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [Java SE API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [JDK Tools — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder — JDK Mission Control](https://docs.oracle.com/en/java/java-components/jdk-mission-control/)
