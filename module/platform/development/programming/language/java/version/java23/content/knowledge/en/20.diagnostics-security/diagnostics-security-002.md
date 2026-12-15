# Tracking CPU, Allocations, GC, and Queued Tasks

When a Java application is slow, the root cause may lie in CPU-consuming code, excessive object allocation rate, garbage collector (GC) pauses, monitor contention, slow I/O, or tasks queued waiting for workers. These symptoms often appear together. For example, a rising allocation rate can trigger more frequent GC; a saturated pool can make requests wait even while CPU remains low; monitor contention can leave many threads waiting while only one thread actually makes progress.

In JDK 27, an effective investigation combines **Java Flight Recorder (JFR)**, **jcmd**, **thread dumps**, **Unified GC Logging**, and executor metrics. Each tool observes a different part of the system. JFR records timestamped events and stack traces; GC logs reveal collection cycles and safepoints; thread dumps show thread states and call stacks at a point in time; executor metrics expose active task counts, queued tasks, and the time from submission to execution start.

## 1. Start by Identifying the Type of Time Lost

Before tuning GC, adding threads, or resizing pools, determine where the application is spending time. Common patterns include:

| Symptom | Possibilities to Check | Appropriate Data Sources |
|---|---|---|
| High JVM CPU, many stack samples concentrated in a few methods | CPU-bound loops, expensive algorithms, serialization, regex, data processing | JFR **jdk.CPULoad**, **jdk.ThreadCPULoad**, **jdk.ExecutionSample** |
| Low CPU but high response time | Waiting on I/O, monitors, semaphores, futures, or executor queues | JFR **jdk.SocketRead**, **jdk.FileRead**, **jdk.JavaMonitorEnter**, **jdk.ThreadPark**; thread dumps |
| Rising allocation rate alongside higher GC frequency | Temporary object churn, boxing, collection copying, intermediate strings | JFR allocation events, **jdk.ThreadAllocationStatistics**, GC log |
| Increasing total pause time or long individual pauses | GC pauses, Full GC, safepoints, or heap pressure | JFR **jdk.GCPhasePause**, GC log, **jdk.SafepointBegin** and **jdk.SafepointEnd** |
| Growing BLOCKED threads waiting on the same monitor | Overly long critical sections or shared locks | JFR **jdk.JavaMonitorEnter**, thread dumps with lock information |
| Worker pool constantly busy, queue growing, tasks starting late | Worker throughput below submission rate; pool or downstream saturated | **ThreadPoolExecutor** metrics, **ForkJoinPool** metrics, queue-wait metrics |
| Many WAITING or TIMED_WAITING threads | Idle workers, waiting on I/O, Future, semaphore, or condition | JFR **jdk.ThreadPark**, **jdk.ThreadSleep**, thread dumps, and application metrics |

Do not draw conclusions from a single snapshot. A `RUNNABLE` thread is not necessarily consuming CPU continuously; it might be executing native code or waiting on an OS operation. A `WAITING` thread in a pool might simply be idle waiting for a new task, which is completely normal. Correlate data across the same time window and compare normal operation against the incident period.

## 2. JFR: Recording JVM and Application Activity

JFR is the event recording system built into the HotSpot JVM. Each event can include a timestamp, duration, thread, stack trace, and payload fields such as object type, allocation size, or contended monitor. JFR fits performance investigations because it collects production data with low overhead.

JDK 27 ships two built-in configurations in **JAVA_HOME/lib/jfr**:

| Configuration | Purpose | Usage |
|---|---|---|
| **default.jfc** | Long-running continuous recording balancing detail and overhead | Used by default when starting a recording without specifying settings; overhead is typically under 1% |
| **profile.jfc** | Collects more events for profiling over a bounded window | Used when CPU stacks, allocations, and detailed events are needed; overhead is typically under 2% with standard profiling settings |

These overhead figures are typical, not guaranteed for every application. Events with stack traces, low duration thresholds, or high frequency can increase recording cost. When measuring latency-sensitive workloads, test on a comparable workload and monitor the overhead of the recording itself.

### Starting a Recording on a Running Application

First, find the JVM PID:

~~~bash
jcmd -l
~~~

Then start a 5-minute profiling recording:

~~~bash
jcmd 12345 JFR.start name=IncidentProfile settings=profile duration=5m filename=incident-profile.jfr
~~~

Replace `12345` with the actual PID. You can check active recordings:

~~~bash
jcmd 12345 JFR.check
~~~

To save buffered data before the recording ends:

~~~bash
jcmd 12345 JFR.dump name=IncidentProfile filename=incident-partial.jfr
~~~

When the recording is no longer needed:

~~~bash
jcmd 12345 JFR.stop name=IncidentProfile
~~~

**jcmd** must run on the same machine as the target JVM and under the same effective user/group that launched the JVM. Diagnostic commands and options can differ across VMs; run **jcmd <pid> help** or **jcmd <pid> help JFR.start** to check the syntax supported by that process.

You can also start a recording at application launch:

~~~bash
java -XX:StartFlightRecording=filename=application.jfr,settings=default,dumponexit=true -jar application.jar
~~~

**default** suits continuous recording; use **profile** for a time-bounded profiling session. There is no need to pass **-XX:+FlightRecorder** on modern JDKs. That flag is obsolete because JFR is built in.

### Reading Recordings with JMC and jfr

JDK Mission Control (JMC) organizes recordings into Code, Memory, Garbage Collections, Threads, Locks, and I/O views. The Automated Analysis Results page runs rules to highlight common symptoms. JMC is a separate analysis tool, not a mandatory part of the JDK.

Useful CLI commands:

~~~bash
jfr summary incident-profile.jfr
jfr view all-views incident-profile.jfr
jfr print --events jdk.CPULoad,jdk.ThreadCPULoad incident-profile.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark incident-profile.jfr
jfr print --events jdk.GCPhasePause,jdk.GCHeapSummary incident-profile.jfr
~~~

**jfr summary** shows event counts and recording size. **jfr view** aggregates events into tables; use **jfr view types** to list available views in the recording and **jfr view all-events** to list all events. **jfr print** filters specific events and can increase stack depth via **--stack-depth**.

Several Java Application events default to recording only when duration exceeds a threshold, typically 20 ms. Consequently, the absence of **JavaMonitorEnter**, **ThreadPark**, or I/O events does not mean there is no waiting; waits shorter than the threshold may simply not be recorded. You can create a custom JFR configuration with lower thresholds, but start with a short recording and watch overhead.

Note on memory analysis: Heap Statistics are disabled by default because they can trigger an old GC at the start and end of a recording. That alters the pauses and latency you are trying to measure. Enable Heap Statistics only when investigating live set or memory leaks and when two extra GCs are acceptable.

## 3. Tracking CPU and Finding Time-Consuming Methods

Key events:

| Event | Information | Interpretation |
|---|---|---|
| **jdk.CPULoad** | JVM and machine-wide CPU load over time | Low JVM load with high machine load suggests other processes are contending for CPU |
| **jdk.ThreadCPULoad** | Per-thread CPU load | Identifies threads consuming significant CPU |
| **jdk.ExecutionSample** | Stack samples of threads executing Java code | Finds methods and call paths appearing frequently in samples |

**ThreadCPULoad** and execution sampling are sampled data, not exact nanosecond timings of every method. Fewer samples mean higher variance. Threads waiting on I/O, sleeping, or blocked on locks are not sampled as running code; therefore, a thread with many execution samples is typically actively consuming CPU.

Workflow:

1. Open the JFR recording and examine CPU load over time.
2. If JVM CPU is high, inspect **ThreadCPULoad** to pinpoint the threads.
3. Review Hot Methods and Call Tree in JMC to locate methods with many samples.
4. Walk up from hot methods to callers to identify the code generating load.
5. Cross-check stack samples with allocation and lock events to avoid optimizing a method that is merely waiting or calling a slow dependency.

Example: overall machine CPU is near 100%, yet JVM CPU is only 25%. Adding Java workers in that situation can make things worse. Check other processes, container CPU throttling, or host CPU limits. If JVM CPU is high and **ThreadCPULoad** shows a few workers nearly saturated, inspect those workers' call trees for loops or costly computations.

Do not substitute `RUNNABLE` thread counts for CPU metrics. A thread dump is only a snapshot; JFR CPU sampling reveals which threads actually ran heavily throughout the observation window.

## 4. Tracking Allocation Rate and Memory Pressure

An application with plenty of free heap can still experience frequent GC if it allocates objects at a high rate. Distinguish carefully between:

- **Allocation rate:** bytes of objects allocated per unit of time.
- **Live set:** volume of objects remaining alive after GC completes.
- **Retained heap:** memory that would be freed if an object or group of objects became unreachable.

A high allocation rate does not automatically indicate a memory leak. If objects are short-lived and reclaimed quickly, the live set may remain flat despite massive allocation. Memory leaks typically manifest as a growing live set or retained heap across multiple GC cycles.

Events to watch:

| Event | Purpose |
|---|---|
| **jdk.ObjectAllocationSample** | Samples allocations to identify classes, threads, and stack traces driving allocation pressure |
| **jdk.ObjectAllocationInNewTLAB** | Records allocations associated with allocating a new TLAB |
| **jdk.ObjectAllocationOutsideTLAB** | Records allocations made outside a TLAB |
| **jdk.ThreadAllocationStatistics** | Statistics on bytes allocated per thread |
| **jdk.OldObjectSample** | Aids tracing old objects potentially involved in memory leaks when enabled and configured appropriately |

**ObjectAllocationSample** is a sampled event. Sample weights estimate allocation pressure by class or stack trace; do not treat each sample as a single unique object or an exact byte total. More detailed allocation events can produce large data volumes and higher overhead, so enable them only when deep analysis is required.

In JMC, open Memory or TLAB Allocations to see which classes, threads, and allocation sites account for most bytes. Look for stack traces allocating repeatedly, such as:

- Creating new collections or buffers inside every loop iteration.
- Repeatedly converting between Strings, byte arrays, and JSON objects.
- Boxing primitives or creating wrappers on hot paths.
- Copying lists/maps instead of reusing them or iterating over views.
- Creating temporary objects during logging or string formatting.

Measuring allocations per thread helps spot workers or request handlers allocating far more than peers. After code changes, record JFR again under the same workload and compare bytes/second, GC counts, total pause time, and response time. Reducing object count alone may not improve performance if the new code burns more CPU or keeps objects alive longer.

## 5. Reading GC Events and Measuring Actual Application Pause Time

Common JFR GC events:

| Event | Meaning |
|---|---|
| **jdk.GarbageCollection** | A GC cycle along with collector type and cause |
| **jdk.GCPhasePause** | A GC phase that pauses the application |
| **jdk.GCHeapSummary** | Heap summary at GC boundaries |
| **jdk.SafepointBegin**, **jdk.SafepointEnd** | Intervals where the JVM brings threads to a safepoint and completes the operation |
| **jdk.SystemGC** | Calls to `System.gc()` or related explicit GC requests |

Do not equate the duration of a GC cycle with the time the application is paused. Many collectors perform most of their work concurrently with the application. To assess latency impact, inspect the **sum of pauses** within the measurement window, maximum pause, and pause distribution. A multi-second GC cycle composed of short pauses may impact latency less than a cycle with a long pause.

Warning signs to watch for:

- Full GCs occurring under normal traffic.
- Large pauses coinciding with request latency spikes.
- Total pause time climbing over time or exceeding the latency budget.
- Allocation rate climbing just before GC runs more frequently.
- Post-GC heap rising across cycles, possibly indicating a growing live set.
- Safepoint duration increasing without a matching rise in GC pauses; check safepoint operations or time-to-safepoint.

### GC Logging via Unified Logging

In JDK 27, use Unified Logging with **-Xlog**, for example:

~~~bash
java -Xlog:gc*,safepoint=info:file=gc-%p.log:time,uptimemillis,level,tags:filecount=5,filesize=20M -jar application.jar
~~~

This logs messages tagged with `gc` and `safepoint`, along with wall-clock time, uptime, level, and tags; log files rotate according to the configured size and file count. You can start with **-Xlog:gc** for basic information and increase detail as needed.

If an application is already running and logging needs adjustment, use **jcmd <pid> VM.log** to check syntax and configure Unified Logging at runtime. You do not need to restart solely to inspect logs if the JVM and configuration allow enabling the tags dynamically.

Legacy flags such as **-Xloggc**, **-verbose:gc**, **PrintGCDetails**, and **PrintGCDateStamps** belong to the old logging system or are deprecated/obsolete depending on the flag. Use **-Xlog** and check **java -Xlog:help** for tags and levels supported by your running JDK.

Do not trigger **System.gc()** to "test GC" during performance measurements. A forced full collection introduces artificial pauses and skews results. Likewise, do not conclude you need a larger heap solely from GC count; inspect live set, allocation rate, post-GC heap occupancy, and process/container memory limits.

## 6. Tracking Monitor Contention, Sleep, and Park

Three events that are easily confused:

| Event | What Happens | Questions to Answer |
|---|---|---|
| **jdk.JavaMonitorEnter** | Thread waits to enter a monitor currently held by another thread | Which thread holds the lock? Where is the long critical section? |
| **jdk.JavaMonitorWait** | Thread calls **Object.wait()** and waits for notify/notifyAll or timeout | Which condition needs signaling? Did a thread miss a notify? |
| **jdk.ThreadPark** | Thread parks via **LockSupport.park()** or a mechanism built on it | Is the thread waiting on a Future, semaphore, queue, synchronizer, or executor? |

**JavaMonitorEnter** is the primary signal for contention when entering a `synchronized` block or method. **JavaMonitorWait** represents waiting on a monitor via **Object.wait**; it differs from being blocked trying to acquire the monitor. **ThreadPark** commonly appears in `java.util.concurrent` components, such as workers waiting for tasks or threads waiting on a Future or semaphore.

In JFR, examine duration, event thread, monitor class, previous owner, and stack trace. If the same monitor recurs with long wait durations, locate the code holding the monitor and shrink the work inside the critical section. Avoid network, database, file I/O, or heavy computation while holding a lock whenever possible.

Several Java Application events default to recording only when duration exceeds roughly 20 ms. If you suspect short but highly frequent contention, run a short recording with a lower threshold and compare overhead. A high volume of 1–2 ms waits can add up to substantial latency while remaining invisible under default thresholds.

## 7. Using Thread Dumps to Inspect Worker State

Thread dumps reveal thread states and stack traces at capture time. On JDK 27, prefer **jcmd**:

~~~bash
jcmd -l
jcmd 12345 Thread.print
jcmd 12345 Thread.print -l -e
~~~

**-l** prints additional information about `java.util.concurrent` locks; **-e** prints extended thread information. The impact of **Thread.print** depends on thread count. Capturing several dumps spaced a few seconds apart helps distinguish threads running continuously from those only briefly busy.

Common thread states:

| State | Meaning | Practical Reading |
|---|---|---|
| **RUNNABLE** | Thread may be executing in the JVM or native code | Compare multiple dumps and JFR CPU samples to verify if the thread is actually burning CPU |
| **BLOCKED** | Waiting for a monitor lock | Identify the contended monitor and the lock holder thread |
| **WAITING** | Waiting for another action without a timeout | Check `Object.wait`, `Future.get`, `LockSupport.park`, queues, or conditions |
| **TIMED_WAITING** | Waiting with a timeout | Check sleep, timed wait, poll, or synchronizer timeouts |
| **NEW / TERMINATED** | Not yet started / already finished | Typically not active request-processing workers |

Do not assume every `WAITING` thread is a bug. Worker pools routinely keep idle threads waiting on a queue when there is no work. Examine stack traces and queue metrics at the same time.

### Virtual Threads

HotSpot thread dumps from **Thread.print** include platform threads and mounted virtual threads. To view all platform and virtual threads, use:

~~~bash
jcmd 12345 Thread.dump_to_file -format=text threads.txt
jcmd 12345 Thread.dump_to_file -format=json threads.json
~~~

JSON suits automated analysis tools. File-based thread dumps include timestamps and lock information, though they are not stop-the-world consistent snapshots and do not run automatic deadlock detection. Use them to inspect large numbers of virtual threads, while using **Thread.print** when you need a HotSpot thread dump with mounted thread stack traces.

JDK 27 includes virtual-thread diagnostic commands:

~~~bash
jcmd 12345 Thread.vthread_pollers
jcmd 12345 Thread.vthread_scheduler
~~~

**Thread.vthread_pollers** provides details on virtual threads blocked in socket/network I/O. **Thread.vthread_scheduler** reports scheduler details and virtual thread activity/queue status.

The JFR event **jdk.VirtualThreadPinned** reports when a virtual thread is pinned to its carrier longer than the threshold. JDK 27 enables this event by default with a 20 ms threshold. Pinning can limit scalability when virtual threads execute native/foreign calls or hit certain monitor scenarios. Events **jdk.VirtualThreadStart** and **jdk.VirtualThreadEnd** may need to be enabled explicitly in a recording. Virtual threads suit large volumes of blocking I/O tasks; they do not make CPU-intensive code execute faster.

## 8. Tracking Executor Queues and Pre-Execution Wait Times

JFR captures CPU, lock, park, and I/O events, yet there is no single generic event for queue depth across all executors. Queue depth, active workers, and completed task counts must come from the executor or application metrics. This is essential if you want to distinguish busy workers from tasks waiting to be picked up.

### ThreadPoolExecutor

For **ThreadPoolExecutor**, you can observe:

| Metric | API | Meaning |
|---|---|---|
| Current workers | **getPoolSize()** | Number of threads currently in the pool |
| Active workers | **getActiveCount()** | Approximate number of threads actively executing tasks |
| Queued tasks | **getQueue().size()** | Current number of tasks in the work queue |
| Remaining queue capacity | **getQueue().remainingCapacity()** | Headroom before a bounded queue fills |
| Submitted tasks | **getTaskCount()** | Approximate total number of tasks scheduled |
| Completed tasks | **getCompletedTaskCount()** | Approximate total number of tasks completed |
| Peak pool size | **getLargestPoolSize()** | Highest number of concurrent workers reached |

Example logging a metric snapshot:

~~~java
import java.util.concurrent.ThreadPoolExecutor;

static void logPool(ThreadPoolExecutor pool) {
    System.out.printf(
            "pool=%d active=%d queued=%d remaining=%d submitted=%d completed=%d largest=%d%n",
            pool.getPoolSize(),
            pool.getActiveCount(),
            pool.getQueue().size(),
            pool.getQueue().remainingCapacity(),
            pool.getTaskCount(),
            pool.getCompletedTaskCount(),
            pool.getLargestPoolSize());
}
~~~

These values are approximations taken while the pool changes concurrently. Sample them periodically and watch trends rather than relying on a single reading. A continuously growing queue while active count hits its cap usually indicates submission rate exceeds processing rate.

Queue policy notes:

- Below `corePoolSize`, **ThreadPoolExecutor** prefers creating a worker over queueing a task.
- Once workers reach `corePoolSize`, the executor prefers queueing tasks.
- If the queue cannot accept more tasks, the executor can grow workers up to `maximumPoolSize`; if still unable to accept, the task is rejected via `RejectedExecutionHandler`.
- Unbounded queues can grow indefinitely whenever submission rate persistently outpaces completion; under that setup, `maximumPoolSize` typically never scales beyond core pool size.
- Bounded queues bound memory usage and provide backpressure, provided capacity and rejection policy are chosen appropriately.

Also track counts of **RejectedExecutionException**, discarded tasks, and tasks executed on the submitter thread when using **CallerRunsPolicy**. If a queue fills without recorded rejections, the policy may be running tasks on callers and shifting latency onto request threads.

### ForkJoinPool

For **ForkJoinPool**, useful metrics include:

- **getPoolSize()** and **getRunningThreadCount()**.
- **getQueuedSubmissionCount()** — tasks submitted to the pool that have not yet begun execution.
- **getQueuedTaskCount()** — approximate tasks held in worker queues.
- **getStealCount()** — tasks stolen by workers from other workers' queues.

The two queue counts represent different things. Do not blindly sum them into one combined queue figure without understanding the pool's work-stealing model.

### Measuring Queue Wait Time

Queue depth shows backlog, not directly how long an individual task waited. You can measure the interval from submission to execution start with a monotonic clock:

~~~java
import java.util.concurrent.atomic.LongAdder;

final class TaskTiming {
    private static final LongAdder queueWaitNanos = new LongAdder();
    private static final LongAdder startedTasks = new LongAdder();

    static Runnable measureQueueWait(Runnable task) {
        long submittedAt = System.nanoTime();
        return () -> {
            queueWaitNanos.add(System.nanoTime() - submittedAt);
            startedTasks.increment();
            task.run();
        };
    }

    static long totalQueueWaitNanos() {
        return queueWaitNanos.sum();
    }

    static long startedTasks() {
        return startedTasks.sum();
    }
}
~~~

Submission example:

~~~java
pool.execute(TaskTiming.measureQueueWait(() -> processOrder(order)));
~~~

Dividing total queue wait by started tasks yields mean queue wait over the interval. In production, use a histogram for p50, p95, and p99, and attach a request ID or task type to isolate slow-waiting task groups. If wrapping `Runnable`/`FutureTask` on shared executors, preserve cancellation, `remove`, and `purge` semantics expected by the application; the simple wrapper above illustrates measurement for `execute`.

### Virtual-Thread Executor

**Executors.newVirtualThreadPerTaskExecutor()** creates one virtual thread per task; it is not a thread pool with a work queue like **ThreadPoolExecutor**. Do not call **getQueue().size()** to monitor it. With virtual threads, track submitted task counts, tasks waiting on external resources such as connection pools or semaphores, downstream client queues, and scheduler metrics via **VirtualThreadSchedulerMXBean**.

JDK 27 provides **getQueuedVirtualThreadCount()** and **getMountedVirtualThreadCount()** on **VirtualThreadSchedulerMXBean**. These are approximate metrics useful for detecting scheduler backlog or carrier starvation. They do not replace metrics for database connection pools, HTTP clients, or business concurrency limits.

## 9. Combining JFR, GC Logs, Thread Dumps, and Executor Metrics

Incident investigation is far more effective when all telemetry shares the same time window:

1. Record incident start/end timestamps, latency, throughput, error rate, and incoming load.
2. Start a JFR recording long enough to cover both normal and degraded periods. Use **default** for continuous recording or **profile** for a short investigation.
3. Collect GC logs from the same JVM and window; inspect pauses, GC cause, post-GC heap, and safepoints.
4. During latency spikes, capture several thread dumps a few seconds apart. For virtual threads, include **Thread.dump_to_file**.
5. Collect executor, queue, connection pool, semaphore, and downstream client metrics on the same cadence.
6. Align all data on a single timeline and look for events that began before latency spiked, not merely events happening concurrently.

### Case A: High CPU and High Allocation

- **jdk.CPULoad** and **jdk.ThreadCPULoad** rise together.
- **ExecutionSample** clusters in a method constructing objects or serializing data.
- **ObjectAllocationSample** shows the same stack trace allocating heavily.
- Subsequently, GC frequency or total pause time rises.

A plausible hypothesis is a hot path consuming both CPU and allocations. Optimize the algorithm or reduce temporary objects, then re-measure under the same workload. Do not rush to increase heap if the live set is stable and the core issue is allocation churn.

### Case B: Low CPU, Slow Requests, Growing Queue

- JVM CPU is low.
- **ThreadPoolExecutor** workers are nearly all active.
- Queue depth and queue-wait p95 increase.
- JFR shows heavy **SocketRead**, **ThreadPark**, or downstream waiting events.

Workers are likely held by I/O or external resources. Increasing worker count could open more connections and overload downstream services. Inspect socket/database wait times, connection pool limits, timeouts, and backpressure.

### Case C: Monitor Contention

- **jdk.JavaMonitorEnter** exhibits long durations repeatedly on the same monitor class.
- Many threads in dumps sit in `BLOCKED` waiting on the same lock.
- Previous owner stack traces reveal a lengthy critical section.

Shorten the locked region, move I/O out of lock scopes, or change synchronization structure where appropriate. Afterward, compare total monitor contention time and p95/p99 latency.

### Case D: GC Pauses Coinciding with Latency Spikes

- GC logs and JFR **GCPhasePause** record pauses exactly when request latency spikes.
- **GCHeapSummary** reveals heap sizes before and after GC.
- Allocation events pinpoint threads or classes allocating heavily.
- Total pause or max pause grows with load.

Identify which collector phase causes the pauses—heap pressure or allocation bursts. If a GC cycle is long overall yet pauses are brief, latency may stem from something else. Always rely on sum of pauses and align with the request timeline.

## 10. A Practical Investigation Command Set

The following commands provide a starting point for a HotSpot JVM on JDK 27. Replace PIDs and paths with your environment's values:

~~~bash
# List attachable JVMs.
jcmd -l

# Inspect diagnostic commands available on the JVM.
jcmd 12345 help

# Record 5 minutes of profiling.
jcmd 12345 JFR.start name=Incident settings=profile duration=5m filename=incident.jfr

# Check running recordings.
jcmd 12345 JFR.check

# Capture a thread dump with lock and extended information.
jcmd 12345 Thread.print -l -e

# Generate a thread dump including virtual threads.
jcmd 12345 Thread.dump_to_file -format=json threads.json

# Once the JFR file is available.
jfr summary incident.jfr
jfr print --events jdk.CPULoad,jdk.ThreadCPULoad,jdk.ExecutionSample incident.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.ThreadAllocationStatistics incident.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark incident.jfr
~~~

To enable GC logging on the next startup:

~~~bash
java -Xlog:gc*,safepoint=info:file=gc-%p.log:time,uptimemillis,level,tags:filecount=5,filesize=20M -jar application.jar
~~~

**jcmd** can run high-impact commands such as heap dumps or class histograms. Invoke them only for specific diagnostic questions when the impact is acceptable. Avoid **GC.run** during performance measurements since it invokes **System.gc()** and distorts natural GC timelines.

## 11. Current Tools vs. Legacy Practices

| Need | JDK 27 Practice | What to Avoid |
|---|---|---|
| Profiling capture | JFR **default.jfc** or **profile.jfc**; controlled via **jcmd JFR.*** | Enabling obsolete Flight Recorder flags that are no longer needed |
| Reading recordings | **jfr summary**, **jfr view**, **jfr print**, JMC | Relying on unmaintained parser tools |
| Thread dumps | **jcmd Thread.print**, **Thread.dump_to_file** | Defaulting to **jstack** when JDK guidance recommends **jcmd** |
| GC logs | Unified Logging **-Xlog:gc*** and **safepoint** | **-Xloggc**, **-verbose:gc**, and legacy replaced/deprecated GC logging flags |
| Queue monitoring | Direct metrics from **ThreadPoolExecutor**, **ForkJoinPool**, scheduler, and application metrics | Assuming JFR provides one universal queue-depth event for every executor |
| CPU measurement | JFR CPU load and execution sampling paired with OS process metrics | Inferring CPU load solely from `RUNNABLE` thread counts |

JDK 27 may still ship certain legacy tools for compatibility, yet Oracle documentation recommends preferring **jcmd** for diagnostic commands. Use **jcmd <pid> help <command>** to check the exact capabilities of your VM rather than copying flags from older Java versions.

## 12. Performance Incident Investigation Checklist

- Record timestamps and symptoms: latency, throughput, error rate, CPU, heap, and queued task counts.
- Use continuous JFR recording with **default.jfc**; switch to **profile.jfc** for bounded profiling windows.
- Inspect **CPULoad**, **ThreadCPULoad**, and execution samples before optimizing code.
- Distinguish allocation rate from live set; use allocation samples to pinpoint hot allocation sites.
- Compare GC cycle duration, individual pauses, sum of pauses, and safepoint durations.
- Use **JavaMonitorEnter** for lock contention, **JavaMonitorWait** for **Object.wait**, and **ThreadPark** for parks/synchronizers.
- Capture multiple thread dumps to see which threads stay running, stay blocked, or wait on the same resource.
- Monitor queue depth, active workers, rejected tasks, and queue-wait p95/p99 on executors.
- For virtual threads, inspect scheduler queued/mounted counts, pinning, and downstream resource pools.
- Align JFR, GC logs, thread dumps, and application metrics on the same timeline.
- Enable lower event thresholds or heap statistics only when genuinely required and after assessing overhead.
- After changes, re-run the same workload and compare using the same metric suite.

## Conclusion

No single tool fully explains why a Java application is slow. JFR exposes CPU samples, allocations, GC phases, monitor contention, and wait intervals; GC logs reveal pauses and safepoints; thread dumps show worker states and stacks; executor metrics show queued tasks and pre-execution wait times. When these sources are synchronized on a common timeline, you can distinguish CPU bottlenecks, allocation churn, GC pauses, lock contention, I/O waits, and executor saturation. On JDK 27, prefer JFR, **jcmd**, Unified Logging, and metrics from current concurrency APIs; avoid relying on superseded GC flags or legacy diagnostic tools.

## References

- [Oracle Java SE 27 Troubleshooting Guide — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 27 Troubleshooting Guide — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 Core Libraries — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html)
- [Oracle Java SE 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Oracle Java SE 27 — The java Command and Unified Logging](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Java SE 27 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE 27 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Java SE 27 API — VirtualThreadSchedulerMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html)
- [Java SE 27 API — jdk.jfr package](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [Oracle Java SE 27 Flight Recorder API Guide — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html)
- [Oracle Java SE 27 Troubleshooting Guide — Troubleshoot Process Hangs and Loops](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshoot-process-hangs-loops.html)
