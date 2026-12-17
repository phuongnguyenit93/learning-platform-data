# Reading Safepoint Logs to Find Sources of Latency

An application pause in the JVM does not necessarily originate from garbage collection. HotSpot also performs many operations requiring Java threads to reach a **safepoint**: a point where the runtime can safely observe or modify execution state. If a thread takes a long time to reach the safepoint, synchronization wait time can be prolonged even when the VM work executed afterward is very short.

Reading safepoint logs helps separate two frequently confused questions:

1. How long did it take the JVM to bring application threads to a safe state?
2. After all threads stopped at the proper point, how long did the VM operation actually take?

The first question relates to **safepoint synchronization**; the second relates to work performed while at the safepoint, such as part of GC, deoptimization, class management operations, or another VM operation. Distinguishing these two intervals is the first step toward finding the true source of latency.

This lesson falls within the JVM runtime scope: from safepoints and handshakes to observing GC logs, threads, JFR, and performance. Examples focus on HotSpot; log formats, tags, and tools may vary across vendors or JDK versions.

## 1. What Is a Safepoint?

A safepoint is an execution state at which the JVM can pause or inspect Java threads in a manner ensuring the runtime sees a consistent state. When a JVM-wide operation requires a safepoint, HotSpot asks participating Java threads to pause at safe points. Once all relevant threads have reached an appropriate state, the VM operation can run.

Examples of tasks that may require a safepoint or some form of global synchronization include:

- Certain garbage collection phases.
- Certain deoptimization operations or runtime state installations.
- Certain class redefinition/retransformation operations and JVMTI tools.
- Certain thread, heap, or metadata management operations needing a consistent view of state.
- Certain diagnostic or administrative VM operations.

Not every GC phase, JVM operation, or administrative API has the same safepoint requirement. Concurrent collectors can perform most of their work alongside the application and need only short safepoints for specific phases.

### 1.1. Safepoint Is Not Synonymous with GC Pause

A GC pause is typically an application pause tied to a memory reclamation phase. A safepoint is the coordination mechanism enabling the JVM to execute work requiring safe thread state.

Consequently:

- Having a safepoint does not mean GC is necessarily running at that time.
- A GC cycle can have multiple concurrent phases and one or more phases requiring safepoints.
- Some short safepoints may serve only cleanup or VM operations not directly related to GC.
- Total safepoint time and GC pause time may be related or overlapping; do not add the two numbers mechanically without understanding how logs measure them.

The operation name in the log is an important clue. For example, an operation name tied to GC suggests collector activity; other operations may relate to cleanup, deoptimization, or another VM request.

### 1.2. Safepoints and Handshakes Are Different

Global safepoints require relevant Java threads to reach a safe state together. **Thread-local handshakes** allow the JVM to request an action or inspect state on a specific thread without stopping all Java threads.

Handshakes are used for certain operations that can be completed on a per-thread scope. Hence, not every task requiring thread coordination creates a global safepoint.

When analyzing logs, remember that a safepoint log is not a complete list of every handshake. A handshake operation may not appear as a global safepoint event.

## 2. Lifecycle of a Safepoint

Conceptually, a global safepoint typically involves these steps:

1. The VM thread requests starting a safepoint for a VM operation.
2. The JVM asks running Java threads to advance to a safe state.
3. Threads reach the safepoint or are in a state the JVM already knows is safe.
4. The JVM executes the work requiring the safepoint, which may include cleanup and the VM operation.
5. The JVM ends the safepoint and lets Java threads continue.

~~~mermaid
flowchart TD
    A["VM operation needs global safepoint"] --> B["Ask Java threads to pause safely"]
    B --> C["Threads move to safepoint poll / safe state"]
    C --> D{"All relevant threads safe?"}
    D -- "No" --> E["Continue waiting for sync"]
    E --> C
    D -- "Yes" --> F["Safepoint begins"]
    F --> G["Cleanup and VM operation"]
    G --> H["Safepoint ends"]
    H --> I["Allow application threads to resume"]
~~~

This is a general model. Coordination details, participating thread kinds, and how timings are recorded vary by HotSpot version and operation.

### 2.1. Safepoint Poll

HotSpot inserts or uses checkpoints in execution code so threads can detect safepoint requests. In compiled code, polls are typically placed at suitable locations such as method entries, loop backedges, or certain control transfer points. The interpreter has a corresponding coordination mechanism.

When a safepoint request is present, a thread reaching a poll can detect the request and transition into a safe paused state. Thus, a long loop can still respond to safepoints if compiled code has an appropriate poll.

Do not conclude that every long loop blocks safepoints. Examine the actual code, compiler, native transitions, thread state, and JVM version.

### 2.2. Threads Not in Running Java State

The JVM does not necessarily need to wait for every thread to hit the same poll in Java code. Some states such as threads blocked in JVM-managed operations or in native state can be considered safe for certain safepoint protocols. When a thread returns to Java, the runtime may require it to check state before resuming.

JNI critical sections and certain special native interactions have separate constraints, especially with GC. Do not lump all native threads into a single cause of safepoint delay; check specific thread states and native APIs.

## 3. Two Key Time Intervals in Logs

Modern HotSpot safepoint logs typically split timing into two major parts:

- **Reaching safepoint:** time from requesting the safepoint until relevant threads have safely paused.
- **At safepoint:** time the JVM spends inside the safepoint performing cleanup and the VM operation.

Total time is usually logged as the sum of parts according to that version's measurement method. Some versions or log levels may also print details on cleanup, VM operation, time since the previous safepoint, or thread statistics.

Illustrative example, not a fixed format for all JDKs:

~~~text
[info][safepoint] Safepoint "G1CollectForAllocation",
    Time since last: 125.000 ms,
    Reaching safepoint: 18.000 ms,
    At safepoint: 4.000 ms,
    Total: 22.000 ms
~~~

In this example:

- The operation name suggests the safepoint was requested for a G1 activity.
- Reaching safepoint took 18 ms.
- Work executed after reaching safepoint took 4 ms.
- Total logged pause interval is 22 ms.

If p99 latency spikes by nearly 22 ms around the same timestamp, the safepoint may be part of the cause. Still, correlate request timelines and other pauses before concluding.

### 3.1. High Reaching Safepoint

If reaching safepoint accounts for most of the total time, the primary question is: which thread took a long time to reach a safe state?

Hypotheses to check:

- A thread is running on CPU but slowed by CPU quota or OS scheduling.
- The machine or container is oversubscribed, giving a thread little CPU time.
- A thread is executing a long code path or special native transition delaying coordination.
- The workload has many concurrently active threads and synchronization time is prolonged.
- Certain JNI/JVMTI or runtime interactions alter when a thread can join the protocol.

High reaching time does not prove GC took a long time. The GC operation might even be very short once the JVM brings all threads to the safepoint.

### 3.2. High At Safepoint

If reaching is short yet at safepoint is long, threads reached a safe state relatively fast; the time-consuming part lies in the work the VM performed while the application was stopped.

Check:

- Safepoint operation name.
- GC logs at the same timestamp if the operation is GC-related.
- Cleanup tasks or VM operations with long durations.
- Heap size, live data, reference processing, and collector phases.
- Class unloading, deoptimization, or administrative operations executed at that time.
- JFR events in the same time window.

Do not call every at-safepoint duration "GC time." The operation name and related logs reveal the more specific work.

### 3.3. Both Parts Are High

If both reaching and at safepoint are high, there may be two independent issues in the same pause: threads took time to reach the safepoint, and then the VM operation also took time. Address each part separately to avoid changing GC tuning when thread synchronization makes up most of the latency.

## 4. Enabling Unified Logging for Safepoints

Starting in JDK 9, HotSpot uses unified logging. Basic way to log safepoint events:

~~~shell
java -Xlog:safepoint=info -jar service.jar
~~~

To write to a file and include timestamps, uptime, level, and tags:

~~~shell
java -Xlog:safepoint=info:file=safepoint.log:time,uptime,level,tags -jar service.jar
~~~

You can combine with GC logging for correlation:

~~~shell
java -Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags -jar service.jar
~~~

If more detail is needed, try debug level for relevant tags on your exact HotSpot build:

~~~shell
java -Xlog:safepoint*=debug:file=safepoint-debug.log:time,uptime,level,tags -jar service.jar
~~~

Supported tag syntax and levels may vary by version. Check valid selectors with:

~~~shell
java -Xlog:help
~~~

Debug/trace levels can generate large output and alter overhead. Start at info, increase verbosity only to answer a specific question, and bound the logging duration.

### 4.1. Using Uptime to Correlate Events

The `uptime` decorator logs time since JVM startup; `time` logs system wall-clock time. Uptime is useful when correlating safepoint logs with GC logs, JFR, or metrics recorded from the same process.

If wall-clock time is adjusted, differences between two `time` timestamps can mislead. When analyzing durations, prefer JVM-reported durations and correlate sources via uptime or recording timeline whenever possible.

### 4.2. Logging Without Restarting

On HotSpot builds supporting attach, you can dynamically change a running process's unified logging configuration with `jcmd`. Verify the exact syntax for your running JDK:

~~~shell
jcmd <pid> help VM.log
~~~

A common dynamic configuration example:

~~~shell
jcmd <pid> VM.log output=safepoint-live.log what=safepoint=info decorators=time,uptime,level,tags
~~~

Commands and selectors must be verified via `jcmd <pid> help VM.log` on the target runtime. Attach permissions, container policies, and security controls may prevent external process control. If attaching is not possible, configuring logging at startup is more reproducible.

## 5. Reading Operation Names and Timings in Logs

The operation name tells you what the VM was doing when requesting the safepoint. For example, names may relate to GC, cleanup, deoptimization, or a runtime operation. Exact names depend on HotSpot version and collector.

When reading a line, break the information into questions:

| Log field | Question to answer |
|---|---|
| Timestamp / uptime | When in the process lifecycle did the pause occur? |
| Safepoint operation name | What kind of work was the VM performing? |
| Time since last | Interval between safepoints as measured by the log; not the current pause duration |
| Reaching safepoint | How long did it take threads to reach a safe state? |
| At safepoint | How long did the VM operation and cleanup take while threads were stopped? |
| Total | What is the total logged duration for that safepoint? |
| Additional thread/statistics | Did any thread or thread group stand out during synchronization? |

Do not treat `Time since last` as pause duration. It is usually the interval between safepoints, i.e., an application activity window between two pauses.

### 5.1. Example A: Synchronization Delay Dominates

~~~text
Safepoint "SomeVMOperation",
    Time since last: 80.000 ms,
    Reaching safepoint: 45.000 ms,
    At safepoint: 2.000 ms,
    Total: 47.000 ms
~~~

Interpretation:

- Total time is 47 ms.
- Only 2 ms was inside the safepoint operation.
- 45 ms was spent bringing threads to a safe state.

The primary investigation direction is CPU scheduling, long-running threads, container throttling, and threads slow to respond to polls. Tuning GC pause targets will not directly fix those 45 ms if the VM operation is not a GC bottleneck.

### 5.2. Example B: VM Operation Dominates

~~~text
Safepoint "G1CollectForAllocation",
    Time since last: 60.000 ms,
    Reaching safepoint: 1.000 ms,
    At safepoint: 35.000 ms,
    Total: 36.000 ms
~~~

Interpretation:

- Threads reached the safepoint quickly.
- Most of the pause is inside the GC-related operation.
- Check GC phases, allocation pressure, live set, reference processing, and collector metrics.

In this situation, raising CPU quota may not be the main solution if the GC operation is bounded by the volume of data it must process or heap configuration.

### 5.3. Example C: Many Short Safepoints

~~~text
Safepoint "Cleanup", ... Total: 0.300 ms
Safepoint "Cleanup", ... Total: 0.250 ms
Safepoint "G1CollectForAllocation", ... Total: 4.800 ms
~~~

A large number of short safepoints does not automatically cause an issue. Calculate cumulative pause time, frequency, and impact on tail latency. A 5 ms pause occurring very frequently can matter more than a rare 40 ms pause, depending on SLAs and request distribution.

## 6. Finding Threads Slowing Down Reaching Safepoint

Safepoint logs report synchronization time, yet do not always identify the delaying thread. Combine multiple sources of evidence.

### 6.1. Thread Dumps

Capture a thread dump with:

~~~shell
jcmd <pid> Thread.print -l
~~~

Thread dumps show thread stacks and states at snapshot time. They can help identify:

- Threads running a hot loop or long method.
- Threads blocked in a native/JNI call.
- Threads waiting on a monitor or condition.
- Threads parked in a queue.
- Which pool a thread belongs to and what application work it is doing.

However, a thread dump is a snapshot and capturing it also interacts with the JVM. If safepoints are already being delayed, the diagnostic command itself may take time or fail to reflect the original pause moment. Do not assume a thread dump taken after a pause identifies the thread that slowed down the previous pause.

### 6.2. JFR Execution Samples and Thread CPU

Java Flight Recorder can record execution samples, thread CPU load, and safepoint-related events if supported by the JDK and recording settings. Stack samples around the pause window can reveal code paths consuming CPU.

Distinguish:

- **CPU-bound thread:** actively using CPU during that window.
- **Runnable but not scheduled CPU:** may suffer from throttling or CPU contention.
- **Blocked/waiting thread:** usually not consuming CPU, though may relate to application logic or runtime state.
- **Native thread:** requires understanding native state and the API being invoked.

JFR sampling is not a record of every instruction. If a pause is very short, sampling might miss relevant stacks; combine with logs and OS metrics.

### 6.3. CPU Quota and Scheduler

In containers, the JVM may see a different CPU count than what the workload is actually permitted to use. For instance, the host may have many cores while the container has a quota equivalent to one core.

When a safepoint request arrives, a thread starved of CPU can be slow to reach a poll. Metrics to check:

- Container CPU usage and throttling.
- Cgroup CPU quota/cpuset per container runtime.
- Run queue and CPU saturation on the host.
- Number of runnable application threads.
- Whether safepoint sync coincides with traffic bursts or compilation.

On Linux, tools like `pidstat`, `top -H`, cgroup metrics, and container metrics can be used. On Windows, use Performance Monitor, Resource Monitor, or Windows Performance Recorder/Analyzer to check CPU scheduling and thread activity.

A CPU spike alone does not prove safepoint sync is the cause. Verify whether the spike's timing matches reaching duration and which threads are consuming or waiting for CPU.

## 7. Handshakes and Limitations of Safepoint Logs

Some operations only need to coordinate with a single thread. HotSpot can use thread-local handshakes instead of requesting a global safepoint. This mechanism reduces pause scope and can avoid disrupting the entire application.

This has two consequences when reading logs:

1. Seeing no global safepoint does not mean the JVM performed no thread coordination operations.
2. A thread-local handshake operation should not be added into total safepoint pause time if the log measures global safepoints.

Handshakes also require the target thread to respond in an appropriate state, though scope and protocol differ from waiting for all Java threads. Implementation details and observability tools vary by JDK.

If a diagnostic or runtime operation is expected to use only handshakes, check the API/JDK documentation and corresponding JFR events. Do not infer a handshake from a safepoint line merely because both mechanisms involve thread coordination.

## 8. Correlating Safepoint Logs with GC Logs

If an operation is GC-related, correlate safepoint and GC events by timestamp/uptime.

Enable both log groups:

~~~shell
java -Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags -jar service.jar
~~~

Reading workflow:

1. Find safepoints with large total duration.
2. Read the operation name.
3. Locate the GC event with matching timestamp or uptime.
4. Determine which GC phase fell within the pause window.
5. Compare reaching duration with at-safepoint duration.
6. If at-safepoint is high, drill into GC phases and heap metrics.
7. If reaching is high, shift focus to thread coordination and CPU scheduling.

Some GC logs record pause duration separately. Safepoint logs may also record total related pause duration. The two numbers are not necessarily two independent intervals to add together; understand the semantics of each line in your specific JDK version.

### 8.1. Distinguishing Application Run Time and Pause Time

A log sequence can show:

- The application running for a long stretch.
- A safepoint starting and thread synchronization occurring.
- The VM operation performing GC.
- The application resuming.

`Time since last` helps show the interval between two safepoints, while `Total` describes the duration of the current pause. Do not confuse these two intervals when calculating the percentage of time the application was paused.

## 9. JFR: Viewing Safepoints on a Timeline

JFR helps place safepoints alongside other runtime events such as GC, thread CPU, compilation, and deoptimization. Exact events depend on the JDK and recording configuration. On supported HotSpot builds, you may see events such as:

- `jdk.SafepointBegin`
- `jdk.SafepointStateSynchronization`
- `jdk.SafepointCleanup`
- `jdk.SafepointEnd`
- GC phase, thread CPU load, and execution sample events.

Not all events exist in all versions or are enabled in all profiles. Inspect recording metadata before writing scripts based on an event name.

Start a recording:

~~~shell
jcmd <pid> JFR.start name=safepoint-analysis settings=profile duration=120s filename=safepoint-analysis.jfr
~~~

Once the recording completes:

~~~shell
jfr summary safepoint-analysis.jfr
jfr metadata safepoint-analysis.jfr
~~~

If the needed events exist in metadata, print specific events:

~~~shell
jfr print --events jdk.SafepointBegin,jdk.SafepointStateSynchronization,jdk.SafepointCleanup,jdk.SafepointEnd safepoint-analysis.jfr
~~~

If an event name is unsupported, use metadata to find equivalent events for your running JDK. Do not assume default profiles record full synchronization or cleanup detail.

### 9.1. Questions JFR Can Help Answer

- When did safepoints occur and how long did they last?
- Which events coincided with GC or deoptimization?
- How did process/thread CPU load change?
- Which threads consumed CPU in the period before the pause?
- Was there a compilation burst or GC activity near the latency spike?
- Was a long safepoint an isolated event or periodically recurring?

JFR provides timeline evidence, yet does not replace understanding safepoint logs and thread states. If an event only records total duration, additional logs or diagnostic details are needed to separate synchronization from the VM operation.

## 10. Common Causes of Safepoint Delay

There is no single cause for all reaching delays. Several cause groups worth checking:

| Group | Signs to look for | Verification direction |
|---|---|---|
| CPU saturation | Reaching increases alongside high CPU usage | Per-thread CPU, quota, scheduler, run queue |
| Container throttling | Runnable threads while process is throttled | Cgroup CPU throttling metrics and quota |
| Long-running threads | Certain stacks active long during sync | JFR samples, thread dumps near timestamp |
| Native/JNI interaction | Threads traversing native code or critical regions | Stacks, native libraries, JNI contract |
| Too many threads | Many threads needing coordination and high scheduler overhead | Thread count, pool sizing, thread dumps |
| Long VM operation | High at-safepoint | Operation name, GC phase, JFR, and runtime logs |
| Heavy GC workload | GC-tied operation, GC phases taking time | GC logs, live set, allocation, and reference processing |
| Tooling/agents | Safepoints coinciding with class redefine, heap inspection, or agent activity | Agent schedules, profilers, JVMTI, and admin operations |

These are hypotheses to test, not automatic conclusions from a single log line.

### 10.1. Safepoint Delay Is Not Necessarily Caused by Threads Holding Locks

A thread holding a monitor for a long time can put other threads into `BLOCKED` state, yet monitor ownership alone does not mean the owner thread will block a safepoint. Threads blocked on a monitor usually stop executing Java instructions and can be treated as safe by the JVM.

If reaching safepoint is high, do not look only for monitor contention. Inspect threads actually failing to reach safe states, CPU scheduling, and native transitions. If the at-safepoint operation is long, monitors may be completely unrelated.

### 10.2. Native Methods Are Not Always the Culprit

Threads in native state are generally handled by the runtime as a state able to coordinate with safepoints; upon returning to Java, the thread must obey the protocol. Still, native code can be involved if using JNI critical regions, holding special runtime resources, or behaving in ways that slow down a specific VM operation.

Identify the specific native API and thread state rather than concluding every native method hangs safepoints.

## 11. Analyzing a Realistic Example

Suppose a service runs in a container, and p99 rises from 40 ms to 110 ms as traffic increases. Logs show a safepoint:

~~~text
Safepoint "G1CollectForAllocation",
    Time since last: 210.000 ms,
    Reaching safepoint: 72.000 ms,
    At safepoint: 6.000 ms,
    Total: 78.000 ms
~~~

How to read it:

- The safepoint operation is related to G1.
- 72 ms was spent bringing threads to a safe state.
- GC/VM work inside the safepoint took 6 ms.
- Total pause is 78 ms.

Looking only at the name G1 might tempt someone to rush into increasing heap size or switching collectors. Yet most of the pause here is reaching safepoint, not GC work inside the safepoint.

A sensible investigation path:

1. Correlate log uptime with p99 latency and CPU throttling metrics.
2. Check whether the container was CPU-throttled during those 72 ms.
3. Inspect JFR execution samples and thread CPU load near the safepoint timestamp.
4. Capture thread dumps during a reproduction if possible, without assuming a post-event dump reconstructs the exact slow thread.
5. Check thread counts and whether the workload creates too many runnable threads.
6. If CPU quota is the bottleneck, test raising quota or lowering CPU demand in staging.
7. Re-run the same load and compare reaching duration, at-safepoint duration, and p99.

If after adjustment reaching drops from 72 ms to 5 ms while at-safepoint remains 6 ms, the data supports the hypothesis that CPU coordination was the main prior cause.

Conversely, if reaching is only 2 ms and at-safepoint is 76 ms, drill into the GC/VM operation instead of application thread CPU scheduling.

## 12. Reading Multiple Samples Rather Than One Outlier Line

A single long safepoint might coincide with a rare event, such as class redefinition or an administrative operation. To assess operational impact, aggregate:

- Number of safepoints in the observation window.
- Total pause time.
- p50, p95, p99, and max durations.
- Distribution of reaching vs. at-safepoint.
- Operation names commonly appearing in long pauses.
- Correlation with request latency, throughput, and CPU.
- Correlation with GC phases, allocation rate, and live set.

Example summary table:

| Operation | Count | p95 total | Max total | Dominant component |
|---|---:|---:|---:|---|
| GC allocation | 120 | 8 ms | 78 ms | Reaching |
| Cleanup | 900 | 0.5 ms | 2 ms | At safepoint |
| Deoptimization | 8 | 3 ms | 12 ms | At safepoint |

Numbers in the table only illustrate how to structure analysis. When reporting in practice, use figures extracted from the actual logs, with consistent time units and observation windows.

A system with many short safepoints may still meet its SLA. Conversely, a rare but long pause can cause request timeouts or consumer lag. Evaluate against latency distributions and service requirements, not just max pause.

## 13. A Repeatable Diagnostic Workflow

When suspecting safepoints are causing latency, follow this sequence:

1. **Record runtime details:** JDK vendor/version, build, collector, heap size, CPU quota, and thread count.
2. **Enable logs:** use `-Xlog:safepoint=info`; include GC logs if needed.
3. **Reproduce over a sufficiently long window:** collect logs alongside request latency and CPU metrics.
4. **Rank pauses:** find large total durations and occurrence frequency.
5. **Separate the two parts:** does reaching safepoint or at safepoint dominate?
6. **Read the operation name:** identify the VM operation type before choosing an investigation direction.
7. **If reaching is high:** inspect CPU scheduling, throttling, runnable threads, native/JNI states, and JFR samples.
8. **If at-safepoint is high:** inspect GC phases, cleanup, deoptimization, or the corresponding VM operation.
9. **Correlate with JFR:** verify timelines, thread CPU, and related events.
10. **Try a targeted change:** change CPU quota, workload, collector, or relevant configuration only when data supports the hypothesis.
11. **Re-measure:** compare under the same load, same JDK, and same observation window; verify p95/p99, total pause, and each component.
12. **Preserve evidence:** retain logs, JFR, JVM flags, and workload descriptions for reproducibility.

Do not leave trace logging enabled long-term in production without estimating overhead and log volume. Start with info level, capture a representative window, then increase detail as needed.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Every safepoint is a GC pause | Safepoints serve many types of VM operations, not just GC |
| Concurrent GC never has safepoints | Concurrent collectors can still require some short pause phases |
| Reaching safepoint is time GC spends working | It is time spent coordinating threads to reach a safe state |
| At safepoint is always GC time | It includes cleanup and VM operations, which may not be GC |
| Time since last is pause duration | It is the interval between safepoints as measured by the log |
| Safepoint logs show every handshake completely | Thread-local handshakes are not necessarily global safepoint events |
| BLOCKED threads holding monitors always slow down safepoints | You must identify threads not reaching safe states; monitor contention is a different issue |
| Native methods always block safepoints | Native state usually has its own protocol; JNI critical and special APIs need separate inspection |
| A thread dump after a pause pinpoints the delaying thread | A thread dump is a snapshot and may no longer reflect state at pause time |
| One long safepoint proves you must switch GC | You must separate reaching and at-safepoint, read the operation, and correlate data sources |
| Adding GC pause and safepoint total always yields true total pause | Measured intervals can overlap; understand each log's semantics |

## 15. Key Takeaways

- A safepoint is a coordinated state allowing the JVM to execute work requiring consistent thread state.
- Global safepoints and thread-local handshakes differ in scope; safepoint logs do not record every handshake.
- Safepoint is not synonymous with GC pause; many other VM operations can also require safepoints.
- Reaching safepoint measures time bringing threads to a safe state; at safepoint measures cleanup/VM operation time as logged by the runtime.
- If reaching is high, inspect CPU scheduling, quotas, runnable threads, and native/JNI protocols.
- If at-safepoint is high, inspect operation name, GC phases, cleanup, deoptimization, or VM operations.
- Time since last is not the current pause's duration.
- Use unified logging `-Xlog:safepoint=info`, combined with GC logs and JFR to build a timeline.
- Thread dumps are snapshots; capture close to reproductions and correlate multiple sources.
- Evaluate pauses by frequency, p95/p99, cumulative pause time, and SLA impact.
- Tune only after identifying the delaying component and verifying with before/after measurements.

When a safepoint slows down requests, separate the time waiting for threads to reach the safepoint from the time the VM executes the operation. These two parts lead to two different investigation paths; logs, JFR, thread dumps, and CPU metrics correlated along the same timeline will help find the true source of latency.
