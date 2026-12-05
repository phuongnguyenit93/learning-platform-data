# Thread.getStackTrace and Thread.getAllStackTraces

## 1. Context and goals

When a Java application hangs, responds slowly, or has multiple workers not making progress, stack traces help determine which method each thread is executing and where it is waiting. Java provides two APIs in `java.lang.Thread`:

- `getStackTrace()` retrieves the stack trace of a specific thread.
- `getAllStackTraces()` retrieves a snapshot of stack traces for live platform threads in the JVM.

These two APIs were introduced in Java 5 and remain useful for diagnosing modern Java applications. However, they provide a point-in-time snapshot, do not lock threads to produce a consistent snapshot for the entire program, and are not a synchronization mechanism.

One limitation to remember when operating modern JDKs: since virtual threads (Java 21+), `getAllStackTraces()` only returns platform threads and **excludes virtual threads**. To observe virtual threads at scale, use thread dumps/JFR or appropriate observability tools.

After this lesson, you will be able to:

- Retrieve the stack trace of a known thread and interpret stack frame order.
- Collect a stack trace snapshot of live platform threads.
- Combine stack traces with `Thread.State` to locate blocked or waiting threads.
- Understand snapshot limitations, threads terminating during collection, and omitted stack frames.
- Distinguish stack trace diagnostics from deadlock detection and performance measurement.
- Choose appropriate tools when an application uses virtual threads.

## 2. What does a stack trace contain?

A stack trace is a sequence of stack frames describing a thread's method call path. Each frame is represented by `StackTraceElement`.

Information readable from a frame:

| Method | Meaning |
| --- | --- |
| `getClassName()` | Name of the class containing the method. |
| `getMethodName()` | Name of the method. |
| `getFileName()` | Source file name if the JVM has the info; may be `null`. |
| `getLineNumber()` | Source line if available; a negative value indicates no line info. |
| `isNativeMethod()` | Indicates whether the frame represents a native method. |
| `toString()` | String representation of the frame for logging. |

The first element of the array is the top frame, i.e., the method call closest to the time the stack trace was taken. Subsequent elements move toward the callers; the last element is the lowest frame provided.

Example call chain:

~~~text
Thread.run()
  -> Worker.run()
     -> OrderService.process()
        -> PaymentClient.call()
           -> SocketInputStream.read()

Stack trace (top -> bottom):
0 SocketInputStream.read()
1 PaymentClient.call()
2 OrderService.process()
3 Worker.run()
4 Thread.run()
~~~

A stack trace tells where the thread was in the call path at sampling time. It does not directly reveal the root cause of slowness; read frames together with thread state, logs, metrics, and lock information.

## 3. Retrieving a thread's stack trace with getStackTrace()

Signature:

~~~java
StackTraceElement[] getStackTrace()
~~~

This instance method returns the array of frames for the `Thread` object it is called on. It is useful when the application already holds a reference to a worker or monitored thread.

Example:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        performWork();
    }
}, "order-worker");

worker.start();

StackTraceElement[] trace = worker.getStackTrace();
for (int i = 0; i < trace.length; i++) {
    System.out.println("#" + i + " " + trace[i]);
}
~~~

In the example, the stack trace may reflect `performWork()` or a deeper frame if the worker is running at sampling time. Because the worker runs independently, the result depends on when `getStackTrace()` is called.

### 3.1. An empty stack trace does not always mean an error

Per the API contract:

- If the thread has not been started, an empty array is returned.
- If the thread has terminated, an empty array is returned.
- For a live thread, the JVM may not provide stack information in some situations and is permitted to return an empty array.
- Some JVMs may omit one or more frames.

Therefore, do not infer that a live thread must always have at least one frame. When receiving an empty array, check `getState()` and the thread lifecycle as well.

### 3.2. Retrieving the current thread's stack

You can call:

~~~java
StackTraceElement[] current =
        Thread.currentThread().getStackTrace();
~~~

This stack trace typically includes the stack-retrieval call itself and caller frames. If you only want to print the current thread's stack for quick diagnostics, `Thread.dumpStack()` can also print the stack to standard error; `getStackTrace()` is suited when processing frames in code.

Do not call `getStackTrace()` repeatedly on the request-handling path just to log every step. Stack collection has overhead and can generate huge logs; capture only under diagnostic conditions or controlled sampling.

## 4. Retrieving a snapshot of multiple platform threads with getAllStackTraces()

Signature:

~~~java
static Map<Thread, StackTraceElement[]> getAllStackTraces()
~~~

The static method returns a map:

- Keys are `Thread` objects.
- Values are the corresponding `StackTraceElement[]` arrays.
- The snapshot includes live platform threads at the time of collection.
- There is no guarantee on map iteration order.

Example:

~~~java
import java.util.Map;

public class ThreadDumpDemo {
    public static void printPlatformThreadStacks() {
        Map<Thread, StackTraceElement[]> all =
                Thread.getAllStackTraces();

        for (Map.Entry<Thread, StackTraceElement[]> entry
                : all.entrySet()) {
            Thread thread = entry.getKey();
            StackTraceElement[] trace = entry.getValue();

            System.out.println(
                    "Thread name=" + thread.getName()
                    + ", state=" + thread.getState()
                    + ", daemon=" + thread.isDaemon());

            for (int i = 0; i < trace.length; i++) {
                System.out.println("    at " + trace[i]);
            }
        }
    }
}
~~~

The example above uses Java 5 syntax and does not depend on entry ordering. When reading results, group by thread name or by the worker naming convention set by the application.

### 4.1. Do not assume thread names are unique

Thread names make logs easier to read, but they are not unique identifiers. A thread pool can reuse names or multiple threads can be created with the same name. Use clear naming conventions, such as `http-worker-1`, `http-worker-2`, `scheduler-refresh`, and combine with other application information when correlating.

Do not use `Thread.getId()` in new code solely for identification: this method is deprecated in modern JDKs. Since Java 19, use `Thread.threadId()` when a thread ID is needed; if Java 5 compatibility is required, rely on application-assigned thread names without treating names as unique.

## 5. Snapshots are not a synchronized JVM-wide state

`getAllStackTraces()` does not stop all threads to capture at the exact same instant. While the JVM is collecting:

- Threads may continue running and move to other frames.
- Each thread's stack trace may be captured at slightly different times.
- A thread may terminate after being placed in the map; the `Thread` object may still appear in the snapshot.
- A stack trace may have no frames or have frames omitted by the JVM.

Therefore, do not interpret a returned map as a consistent transactional snapshot of the entire application. It is a collection of snapshots useful for spotting signs, such as many workers waiting at the same point, but must be verified with additional samples or specialized tools.

`getStackTrace()` on a specific thread is also a snapshot. By the time you print frames to a log, the thread may have continued running or terminated. A stack trace does not pin the thread at that position.

## 6. Combining stack traces with Thread.State

`Thread.getState()` returns one of the `Thread.State` values. The state is also just a snapshot at the moment of the call:

| State | Practical meaning | Signs to look for in the stack |
| --- | --- | --- |
| `NEW` | Thread created but not started. | No work running yet. |
| `RUNNABLE` | Running in the JVM or waiting for OS resources. | Inspect top frame and CPU/I/O call path; does not guarantee active CPU usage. |
| `BLOCKED` | Waiting to acquire an intrinsic monitor to enter or re-enter a `synchronized` block. | Find the frame where the thread tries to enter a synchronized region. |
| `WAITING` | Waiting indefinitely for an action from another thread. | May be at `Object.wait()`, `Thread.join()`, or `LockSupport.park()`. |
| `TIMED_WAITING` | Waiting with a time limit. | May be at `Thread.sleep()`, timed wait/join, or timed park. |
| `TERMINATED` | Finished. | No executing stack remaining; `getStackTrace()` returns an empty array. |

### 6.1. BLOCKED does not mean every kind of lock shows BLOCKED

`BLOCKED` is the state of waiting for an intrinsic monitor, usually related to `synchronized`. When waiting on a `ReentrantLock` or a `LockSupport`-based synchronizer, the thread typically appears in `WAITING` or `TIMED_WAITING` with frames like `LockSupport.park()` and lock library frames.

Therefore:

- Do not conclude there is no lock contention just because you do not see `BLOCKED`.
- Do not conclude a `WAITING` thread is buggy; it may be waiting legitimately.
- Read stack frames to identify which API it is waiting at and correlate with the thread owning the resource if applicable.

### 6.2. Example grouping threads by state

~~~java
import java.util.Map;

public class ThreadStateSummary {
    public static void printSummary() {
        Map<Thread, StackTraceElement[]> all =
                Thread.getAllStackTraces();

        for (Map.Entry<Thread, StackTraceElement[]> entry
                : all.entrySet()) {
            Thread thread = entry.getKey();
            System.out.println(
                    thread.getName() + " -> " + thread.getState()
                    + ", frames=" + entry.getValue().length);
        }
    }
}
~~~

Do not use a recently read state as a condition to control another thread. For example, `getState() == WAITING` is not sufficient proof to interrupt a thread or restart a service; you must know whether that task is expected to wait.

## 7. Finding signs of a bottlenecked thread pool

When a service responds slowly, a snapshot of platform threads can help locate common patterns:

| Sign | Typical suggestive stack | Investigation direction |
| --- | --- | --- |
| Many workers `BLOCKED` at the same `synchronized` region | Intrinsic monitor contention. | Find the thread holding the monitor, shorten the critical section, and check lock order. |
| Many workers `WAITING` at `LockSupport.park()` | May be waiting on a lock, queue, or executor. | Read caller frames to identify the synchronizer or queue. |
| Many workers `TIMED_WAITING` at `Thread.sleep()` | Task sleeping or polling. | Check polling interval and wakeup mechanism. |
| Many workers all waiting on socket/database I/O | External resource responding slowly or pool exhausted. | Cross-check connection pool, timeouts, latency, and in-flight request count. |
| One worker `RUNNABLE` repeatedly at the same computation segment | Possible CPU-intensive loop or non-progressing algorithm. | Take multiple spaced samples and use profiler/JFR to confirm. |

A single stack trace is not enough to conclude high CPU or deadlock. Take multiple samples spaced at an appropriate interval. If the same thread is continuously at the same frame and CPU is high, that is a stronger sign of a loop or CPU-intensive processing.

## 8. Deadlock detection: use ThreadMXBean when needing conclusions

Stack traces can show that threads are waiting, but do not by themselves prove a deadlock cycle. For platform threads, the JVM management API provides `ThreadMXBean` to find deadlocks on monitors and ownable synchronizers.

Example using the `findDeadlockedThreads()` API (available since Java 6):

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class DeadlockCheck {
    public static void printDeadlocks() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findDeadlockedThreads();

        if (ids == null) {
            System.out.println("No platform-thread deadlock detected");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids);
        for (int i = 0; i < infos.length; i++) {
            if (infos[i] != null) {
                System.out.println(infos[i]);
            }
        }
    }
}
~~~

`findDeadlockedThreads()` detects cycles of threads waiting on monitors or ownable synchronizers; `findMonitorDeadlockedThreads()` only examines monitors. `ThreadMXBean` is a complementary tool when deadlock identification is needed, while `getAllStackTraces()` is useful for inspecting call paths of platform threads.

A JVM may not support certain monitor or ownable synchronizer monitoring capabilities; in that case the API may throw `UnsupportedOperationException`. You can check corresponding support via `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` before using diagnostics requiring that information.

Note: the thread statistics/identification methods of `ThreadMXBean` in modern JDKs also focus on platform threads; do not treat them as a way to enumerate all virtual threads.

## 9. Important limitation with virtual threads (Java 21+)

A virtual thread is a `Thread`, but the JVM can manage a very large number of virtual threads. In modern JDKs:

- `Thread.getStackTrace()` on a specific `Thread` reference can retrieve that thread's stack trace if the JVM provides the info.
- `Thread.getAllStackTraces()` only returns stack traces of live platform threads; virtual threads are absent from the map.
- `ThreadMXBean` likewise does not provide a list of all virtual threads.
- Default virtual thread names may be empty strings if the application does not assign names.

Therefore, when an application uses virtual threads, `getAllStackTraces()` results cannot represent all running work.

### 9.1. Using modern thread dumps to observe virtual threads

The JDK provides `jcmd` to write a thread dump to a file, including platform threads and virtual threads:

~~~text
jcmd <PID> Thread.dump_to_file -format=text thread-dump.txt
~~~

You can use `-format=json` if downstream analysis tools need structured data. Run the command with the PID of the JVM to diagnose and store the file where access permissions are appropriate.

### 9.2. Using JDK Flight Recorder

JDK Flight Recorder (JFR) provides events for observing virtual thread lifecycles and behavior, for example:

- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` to observe starts/ends.
- `jdk.VirtualThreadPinned` to detect a virtual thread pinned to a carrier thread longer than a configured threshold.
- `jdk.VirtualThreadSubmitFailed` to record failures when submitting/unparking a virtual thread.

These events help analyze applications with many virtual threads without relying on `getAllStackTraces()` as a complete listing.

## 10. Overhead and operational principles

Retrieving stack traces requires the JVM to collect stack info and allocate returned data. With `getAllStackTraces()`, cost grows with the number of platform threads and frames collected. Do not call it continuously at high frequency on business processing paths.

Recommendations:

1. Capture stacks only on abnormal signals, on a bounded sampling schedule, or on diagnostic demand.
2. When suspecting a bottleneck, take multiple spaced snapshots to distinguish valid waiting from non-progressing states.
3. Name workers consistently to make grouping stack traces easier.
4. Combine state, stack frames, logs, metrics, thread dumps, and profilers rather than concluding from a single frame.
5. Limit collection frequency and log volume; do not log every thread's stack on every request.
6. Control read and storage permissions for thread dumps because class names, method names, file paths, and internal structures can reveal operational details.

Stack traces do not normally contain local variable values or method arguments. They show call locations and frame information provided by the JVM; do not use them to infer sensitive data contents or unlogged business state.

## 11. Common mistakes

| False assumption | Reality |
| --- | --- |
| `getAllStackTraces()` captures every thread at the exact same instant. | Each stack is a snapshot and may be captured at a different moment; threads keep running. |
| `getAllStackTraces()` on modern JDKs includes virtual threads. | The API only returns live platform threads; virtual threads are excluded from the map. |
| An empty array always means the thread failed. | The thread might not have started, may have terminated, or the JVM did not provide stack information. |
| `RUNNABLE` definitely uses CPU. | It may also be waiting for OS resources. |
| `BLOCKED` includes all lock types. | `BLOCKED` describes waiting for an intrinsic monitor; `LockSupport`/explicit locks usually show WAITING or TIMED_WAITING. |
| A stack trace proves deadlock. | Wait-cycle analysis is needed; use `ThreadMXBean.findDeadlockedThreads()` for platform threads. |
| Thread names are unique. | Names can collide; establish naming conventions and cross-check context. |
| Stack traces can be used as a synchronization mechanism. | They are only diagnostic data and do not lock threads or protect state. |
| Continuously collecting all stacks has no impact on the application. | Sampling and array allocation have overhead; limit frequency. |

## 12. Self-check exercises

**Q1.** What position does the first element returned by `getStackTrace()` represent?

**Answer:** The top frame, i.e., the method called closest to the time the stack was captured.

**Q2.** What does `getStackTrace()` return for a thread that has not started or has terminated?

**Answer:** An empty `StackTraceElement` array.

**Q3.** What data type does `getAllStackTraces()` return?

**Answer:** `Map<Thread, StackTraceElement[]>`, with the thread as key and the corresponding frame array as value.

**Q4.** Why is the snapshot from `getAllStackTraces()` not a synchronized snapshot of the entire JVM?

**Answer:** Threads can keep running during collection and each thread's stack may be captured at different moments.

**Q5.** On a JDK with virtual threads, does `getAllStackTraces()` list them?

**Answer:** No. The API only returns live platform threads; use `jcmd` thread dumps or JFR to observe virtual threads.

**Q6.** Which situation does `Thread.State.BLOCKED` describe?

**Answer:** A thread waiting to acquire an intrinsic monitor to enter or re-enter a `synchronized` region; it does not represent all types of explicit locks.

**Q7.** Which API is more appropriate when checking for deadlocks on platform threads?

**Answer:** `ThreadMXBean.findDeadlockedThreads()`; stack traces help additionally inspect the call paths of the involved threads.

**Q8.** Why should `getAllStackTraces()` not be called on every request?

**Answer:** Collecting stacks and allocating arrays incurs overhead proportional to thread/frame counts, while producing huge logs and potentially hurting performance.

## Key takeaways

`Thread.getStackTrace()` captures a stack snapshot of a known thread; `Thread.getAllStackTraces()` returns a snapshot map for live platform threads. The first frame is the most recent location in the call path, but threads keep running during collection and the JVM may omit frames or return an empty array. Combine stacks with `Thread.State`, logs, and metrics to investigate; use `ThreadMXBean` when deadlock detection on platform threads is needed. On modern JDKs, `getAllStackTraces()` excludes virtual threads; use `jcmd` thread dumps or JFR for virtual-thread applications. Collect with restraint and do not treat stack snapshots as synchronization mechanisms.

### References

- [Java SE API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): `getStackTrace()`, `getAllStackTraces()`, `Thread.State`, and platform thread scope.
- [Java SE API — `StackTraceElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackTraceElement.html): information for each stack frame.
- [Java SE API — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): thread information and deadlock detection.
- [Oracle Java — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): observing virtual threads using JFR and `jcmd`.
