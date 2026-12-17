# Distinguishing GC Pauses from Other Runtime Pauses

## Lesson Objectives

When a Java application stalls for tens or hundreds of milliseconds, the cause is not necessarily garbage collection (GC). The JVM has global pauses to perform runtime work at safepoints; GC can use those pauses, yet many other operations also require safepoints. Furthermore, a process can slow down because the operating system fails to schedule CPU, a container is throttled, page faults occur, or I/O or contention happens without any JVM-wide pause at all.

To investigate latency properly, you need to separate three time components: the time threads take to reach a safepoint, the time the JVM spends executing a VM operation while the application is paused, and delays outside the safepoint mechanism. Looking only at a single GC log line or a latency spike makes it easy to misattribute the root cause.

This lesson explains safepoints, stop-the-world GC, non-GC VM operations, thread-local handshakes, and how to combine GC logs, safepoint logs, JFR, thread dumps, and application metrics.

After this lesson, you can:

- Explain safepoints and why the JVM needs to bring threads to a safe state.
- Distinguish safepoint synchronization time from time spent executing work at a safepoint.
- Identify GC pauses and non-GC safepoints.
- Distinguish global safepoints from thread-local handshakes.
- Identify delays caused by the OS, containers, I/O, and contention.
- Enable and read unified logging on JDK 9+ as well as diagnostic flags on JDK 8.
- Use JFR and timestamps to correlate GC, safepoints, and application latency.
- Build a workflow to pinpoint pause causes instead of relying on a single metric.

## 1. What Is a Safepoint?

A safepoint is a state at which the JVM can pause or coordinate Java threads to safely perform certain runtime operations. At this point, the JVM can determine thread execution state, locations of object references, and information needed to run GC, deoptimization, or other VM operations.

A safepoint is neither a special thread nor a memory region. It is a coordination mechanism between the JVM and running threads.

In HotSpot, many compiled code segments contain safepoint polls. The interpreter and runtime also have state-checking mechanisms. When the VM requests a safepoint, running Java threads pass through appropriate checkpoints and join the global coordination. Once the required threads are in a safe state, the VM thread can execute the VM operation.

You can picture the cycle as follows:

~~~mermaid
sequenceDiagram
    participant VM as JVM VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C
    VM->>A: Request safepoint
    VM->>B: Request safepoint
    VM->>C: Request safepoint
    A->>VM: Reach safepoint poll
    C->>VM: Reach safepoint poll
    B->>VM: Reach safe state
    Note over VM,C: Required threads are paused
    VM->>VM: Execute VM operation
    VM-->>A: Allow resume
    VM-->>B: Allow resume
    VM-->>C: Allow resume
~~~

The diagram illustrates the general idea. Threads in blocked or native states may be considered safe under runtime rules without needing to hit the exact same poll as threads running Java code. Certain special native regions, such as JNI critical sections, can complicate or delay reaching a safe state.

### 1.1. Why Does the JVM Need Safepoints?

Certain operations require consistent thread state across the JVM or across a broad set of threads. Examples:

- Moving or updating objects during GC requires knowing where references reside.
- Deoptimization requires reconstructing Java state from optimized machine code.
- Certain operations involving class metadata, class redefinition, or heap inspection need coordination with executing threads.
- The JVM needs to perform certain VM operations only when Java threads are not in the middle of a state the operation cannot safely observe.

Not every GC activity needs to stop the entire application throughout the cycle. Many collectors have concurrent phases running alongside application threads. Safepoints are typically tied to phases needing to pause the application, which does not mean all GC work is stop-the-world.

### 1.2. A Safepoint Is Not Every Instance of a Thread Being Blocked

A thread waiting on a monitor, waiting on a socket, or sleeping with `Thread.sleep` does not mean the entire JVM has entered a safepoint. That is the state of one thread or a group of threads. A safepoint is JVM-level coordination so runtime operations can proceed safely.

Conversely, when the JVM requests a safepoint, a thread may take time to reach an appropriate poll point. That interval contributes to latency before the VM operation actually begins.

## 2. Three Time Components to Separate

When reading safepoint logs, distinguish at least three parts:

1. **Time to reach safepoint (time to safepoint / synchronization time):** from when the JVM requests a pause until required threads have reached a safe state.
2. **VM operation execution time:** time the JVM spends doing work at the safepoint, such as a stop-the-world GC phase or another runtime operation.
3. **Cleanup and resume time:** preparation/wrap-up work at the safepoint and letting threads resume execution.

Field names and total time calculations vary across JVM versions and log formats. The key is not to merge the time threads take to reach a safepoint with VM operation time into one number and assume all of it is GC time.

### 2.1. Synchronization Time Can Be Long Even When the VM Operation Is Short

For instance, a VM operation may need only 3 ms, yet the JVM takes 45 ms for all threads to reach the safepoint. Users may observe a pause of nearly 48 ms, most of which is not GC work.

Causes that can make a thread slow to reach a safepoint:

- The thread is executing a long stretch of code before the next safepoint poll.
- A loop or native segment is not cooperating as the runtime expects.
- The thread is in a JNI critical region or a native transition with special constraints.
- The thread is descheduled by the OS or hit by container CPU throttling while the JVM waits.
- Busy CPUs force the thread to take longer to reach and execute a safepoint poll.

In HotSpot, the compiler typically inserts safepoint polls at appropriate locations such as loop backedges and method transitions. Do not infer that every bytecode instruction has a poll or that every native thread always blocks safepoints; exact behavior depends on thread state and implementation.

### 2.2. A VM Operation Can Be Long Even When Synchronization Is Very Fast

If all threads reach the safepoint quickly yet the VM operation performs expensive heap work or deoptimization, the main pause lies in the JVM's work.

Examples:

- Full GC or a stop-the-world GC phase.
- Heap inspection or heap dump in certain execution paths.
- Class redefinition or runtime operations requiring global synchronization.
- Large-scale deoptimization due to an invalidated dependency or optimization assumption.
- Other VM operations depending on HotSpot and version.

The VM operation name in the log helps categorize it, yet it should be correlated with GC logs, JFR, and runtime context.

### 2.3. Timing Reading Example

Suppose a log shows:

~~~text
Reaching safepoint: 42.0 ms
At safepoint: 5.0 ms
Total stopped interval: about 47.0 ms
~~~

Interpretation:

- Most of the pause comes from waiting for threads to reach a safe state.
- The VM operation at the safepoint takes only about 5 ms.
- If this is a GC pause, tuning only the collector may not resolve the 42 ms portion; you need to find the thread or condition slowing down synchronization.

The labels above are conceptual illustrations, not a fixed log format across all JDKs.

## 3. GC Pauses and Stop-the-World

Stop-the-world (STW) is an interval during which application threads are paused so the JVM can execute work requiring consistent state. Many GC operations have STW phases, yet a GC cycle can also include concurrent phases.

For example, a GC cycle might consist of:

~~~mermaid
flowchart TD
    A["Application running"] --> B["STW pause: initialization or marking"]
    B --> C["Concurrent GC work + application running"]
    C --> D["STW pause: finish marking / reference processing"]
    D --> E["Concurrent GC work"]
    E --> F["STW pause: evacuation / reclaim depending on collector"]
    F --> G["Application resumes"]
~~~

This is a general diagram. Phase counts, phase names, and organization differ across Serial, Parallel, G1, ZGC, Shenandoah, and JDK versions.

### 3.1. How Do GC Logs Represent Pauses?

On HotSpot JDK 9+, GC logs typically have lines like:

~~~text
[12.345s][info][gc] GC(17) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 8.7ms
~~~

The illustrative line contains:

- Relative timestamp since JVM startup.
- GC event ID.
- Pause type and cause.
- Heap occupancy before/after and heap capacity.
- Pause duration.

Actual formatting depends on the collector, JDK, and enabled log tags. A pause line indicates the GC event involved an application pause; it does not by itself explain synchronization time or delays outside the JVM.

### 3.2. Concurrent GC Does Not Mean Zero Pauses

ZGC and Shenandoah are designed so most collection work runs concurrently, yet they still have short phases requiring thread coordination or STW operations. G1 also has concurrent phases and STW pauses. Concurrent collectors should not be described as "never stopping the application."

### 3.3. GC Pauses and Safepoints

GC pauses are typically executed inside a VM operation requiring a safepoint. However:

- Not every safepoint is GC.
- Not all time in a GC cycle is a safepoint.
- Time to reach safepoint can exceed the GC operation time.
- Concurrent GC can cause CPU contention and increased latency even without stopping all application threads.

Therefore, correlate GC logs with safepoint logs by timestamp and VM operation name.

## 4. Non-GC Safepoints

The JVM has many VM operations not directly related to garbage collection that may still require a global safepoint.

Examples depending on HotSpot/JDK:

- **Deoptimization:** transitioning optimized code back to another execution state when optimization assumptions no longer hold.
- **Class redefinition/retransformation:** modifying class definitions via instrumentation.
- **Certain heap inspection/dump operations:** needing to coordinate threads to observe a consistent heap.
- **Certain class unloading or metadata operations:** depending on runtime and collector mechanisms.
- **Certain runtime or compiler synchronization operations:** depending on JVM version and state.
- **Biased locking revocation:** seen in older JDKs; biased locking changed and was removed in newer JDKs, so do not treat it as a universal cause today.

The specific VM operation name may appear in the safepoint log. Do not infer from an internal name without checking against the running HotSpot version.

### 4.1. Deoptimization Pauses

The JIT may optimize based on profiles and dependencies. When assumptions no longer hold, the JVM may invalidate nmethods and deoptimize running frames. Some bursts of deoptimization require coordinating multiple threads and can involve safepoints.

If an application performs heavy class loading, instrumentation, dynamic class generation, or experiences constantly shifting profiles, inspect compilation/deoptimization events and class loading logs alongside safepoint logs.

### 4.2. Class Redefinition and Instrumentation

Agents using the Instrumentation API can request class redefinition or retransformation. The JVM must update metadata and ensure running threads do not observe inconsistent class state. Depending on the operation and implementation, this can trigger a VM operation or safepoint.

If pauses appear simultaneously with agent attach, hot reload, or instrumentation tools, inspect agent logs and VM operations rather than looking only at GC.

### 4.3. Heap Dumps and Diagnostic Operations

Some diagnostic operations require runtime coordination and can cause significant pauses. For example, generating a heap dump can pause the process or spike I/O load depending on implementation, heap size, and approach.

Do not assume every `jcmd` command causes an identical global safepoint. Observe safepoint logs and command-specific documentation. When capturing a heap dump in production, evaluate latency impact, disk I/O, and file size beforehand.

## 5. Thread-Local Handshakes Differ from Global Safepoints

JDK 10 introduced thread-local handshakes in HotSpot via JEP 312. A handshake allows the JVM to request an operation on a specific thread without necessarily bringing all Java threads into a global safepoint.

A requested thread executes the callback/operation in a safe state of its own when reaching an appropriate checkpoint. Unrelated threads can continue running.

### 5.1. Comparison

| Characteristic | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | Global coordination with relevant Java threads | One thread or a selected group of threads |
| Application impact | Can stop application threads broadly | Limits impact to target thread(s) |
| Goal | VM operation requiring globally consistent state | Operation needing only the state of a specific thread |
| Synchronization | Waits for required threads to reach safe state | Waits for target thread to process handshake |
| Conceptual example | An STW GC phase or global VM operation | Certain runtime/thread-local operations in HotSpot |

Handshakes are not a replacement for every safepoint. If an operation needs the entire heap or all threads in a consistent state, a global safepoint may still be required.

### 5.2. Why Are Handshakes Useful?

Before this mechanism, some operations that only needed to coordinate with a single thread might have had to use a broader pause mechanism. Thread-local handshakes reduce the number of affected threads and avoid unnecessary global pauses for suitable operations.

However, do not conclude that every JFR sampling, stack inspection, or thread operation always uses handshakes. The execution path depends on the JDK, tool, and operation type.

## 6. Runtime Pauses That Are Not Safepoints

An application can stop making progress even when the JVM does not request a global safepoint. Common causes:

### 6.1. OS Scheduling and CPU Throttling

If a container exceeds its CPU quota, cgroups can throttle the process. Java threads receive no CPU during that interval. From a request's perspective this is a pause, yet it is neither a GC pause nor necessarily a safepoint.

Symptoms:

- CPU throttling metric increases.
- CPU usage is capped near the quota.
- Application latency rises while GC/safepoint logs show no matching pauses.
- Many threads do not run even though they are runnable.

Check cgroup CPU quota/throttling, host load, run queue, and CPU utilization.

### 6.2. Page Faults, Swapping, and Memory Pressure

Page faults can force threads to wait for the kernel to load memory pages. If the system is swapping heavily or under high memory pressure, latency can spike even when the JVM executes no GC pauses.

Check major page faults, swap-in/out, memory pressure, RSS, and kernel/host activity.

### 6.3. Blocking I/O and Network

A thread waiting on a socket, file, DNS, or database cannot make progress. Only that thread or related thread group waits; other threads can keep running.

If a worker pool becomes saturated by slow I/O operations, the whole application can appear frozen. This is thread pool exhaustion or resource wait, not a global safepoint.

### 6.4. Lock Contention and Monitor Wait

A thread blocked waiting for a monitor or synchronizer can slow down requests. If many requests need the same lock, tail latency rises. Still, this is localized contention, not a JVM-wide STW pause.

Use thread dumps and JFR monitor/park events to identify lock owners, waiters, and wait durations.

### 6.5. Concurrent GC and Compiler Contention

Concurrent GC, JIT compilers, and application threads can all compete for CPU, memory bandwidth, or cache. The application slows down even without corresponding global pauses.

For example, concurrent marking running alongside the application can consume significant CPU. When CPU quota is low, CPU left over for the application shrinks. This is concurrent work cost, not STW time.

## 7. Reading Safepoint Logs on JDK 9 and Later

JDK 9 introduced unified logging. HotSpot provides the `safepoint` tag to log details on reaching safepoints and VM operations.

Example enabling logging:

~~~bash
java -Xlog:safepoint*=debug,gc*=info -jar app.jar
~~~

You can write to a file with timestamps and uptime:

~~~bash
java -Xlog:safepoint*=debug,gc*=info:file=runtime-pause.log:time,uptime,level,tags -jar app.jar
~~~

Supported tag syntax and log levels depend on the version. Run:

~~~bash
java -Xlog:help
~~~

to see tags, levels, decorators, and output options for your running JVM.

### 7.1. Information to Look For

Depending on HotSpot version and log level, safepoint output can show:

- VM operation or reason requesting the safepoint.
- Start/end timestamps.
- Thread synchronization time.
- VM operation time.
- Cleanup time.
- Total time application threads were stopped.
- Related thread or state details if verbose log level is enabled.

Not every build prints every field at info level. When diagnosing, enable debug in a controlled manner and inspect the actual output.

### 7.2. Single-Line Analysis Example

An illustrative log may show:

~~~text
Safepoint "G1CollectForAllocation", Reaching safepoint: 4.2 ms, At safepoint: 7.8 ms
~~~

How to read it:

- The operation name suggests a GC operation triggered by allocation demand.
- The JVM took 4.2 ms for required threads to reach a safe state.
- The VM operation and work at the safepoint accounted for roughly 7.8 ms as measured by the log.
- Correlate with the GC log to see the GC phase, heap capacity, and trigger reason.

The line above is an illustrative example, not fixed standard output. VM operation names and log formatting vary by collector/JDK.

### 7.3. Correlating GC and Safepoint Logs

Suppose at the same timestamp there are:

~~~text
GC(42) Pause Young ... 9.1ms
Safepoint "G1CollectForAllocation" ... Reaching safepoint: 1.0ms, At safepoint: 9.0ms
~~~

You can infer the two logs describe the same GC pause activity or related parts of it. Confirm via timestamp, GC ID, VM operation, and duration; do not mechanically add the two durations because the logs may describe overlapping intervals.

If the safepoint log shows a non-GC VM operation with no corresponding GC pause, it suggests a non-GC runtime pause.

## 8. Diagnosing on JDK 8

JDK 8 lacks unified logging. HotSpot provides legacy flags that can aid investigation:

~~~bash
java ^
  -XX:+PrintGCDetails ^
  -XX:+PrintGCDateStamps ^
  -Xloggc:gc.log ^
  -XX:+PrintGCApplicationStoppedTime ^
  -XX:+PrintSafepointStatistics ^
  -XX:PrintSafepointStatisticsCount=1 ^
  -jar app.jar
~~~

High-level meaning:

- `PrintGCDetails`: logs GC details.
- `PrintGCDateStamps`: adds date/time stamps to GC logs.
- `Xloggc`: specifies the GC log file.
- `PrintGCApplicationStoppedTime`: logs how long application threads were stopped.
- `PrintSafepointStatistics`: logs safepoint statistics.
- `PrintSafepointStatisticsCount`: controls how often statistics are printed per HotSpot build behavior.

Flags may differ by vendor/build, and some JDK 8 builds include backported updates. Check flags with `java -XX:+PrintFlagsFinal -version` and documentation for your specific runtime build.

### 8.1. Reading Safepoint Statistics

Some legacy output includes information groups such as:

- VM operation name.
- Number of running threads and threads needing synchronization.
- Spin, block, and sync times.
- Cleanup and VM operation times.

Column names vary across HotSpot builds. Use the log header as your reference rather than copying interpretations from another version.

### 8.2. Comparing JDK 8 and JDK 9+

| Need | JDK 8 HotSpot | JDK 9+ HotSpot |
|---|---|---|
| GC log | `PrintGCDetails`, `Xloggc` | `-Xlog:gc*` |
| Application stopped time | `PrintGCApplicationStoppedTime` | Safepoint/unified logging and GC log |
| Safepoint statistics | `PrintSafepointStatistics` | `-Xlog:safepoint*=...` |
| Inspecting flags | `PrintFlagsFinal` | `PrintFlagsFinal`, `VM.flags -all` |
| JFR | Depends on JDK 8 distribution and Flight Recorder availability | JFR integrated into modern OpenJDK builds |

## 9. Java Flight Recorder for Pause Analysis

JFR records runtime events along a timeline, helping correlate safepoints, GC, threads, and latency.

Capture a short recording:

~~~bash
jcmd <pid> JFR.start name=pause-study settings=profile duration=120s filename=pause-study.jfr
~~~

Inspect overview:

~~~bash
jfr summary pause-study.jfr
jfr metadata pause-study.jfr
~~~

Depending on JDK version and recording settings, useful events may include:

- `jdk.GarbageCollection`: GC cycle information.
- `jdk.GCPhasePause`: GC phase that pauses the application.
- `jdk.SafepointBegin`: safepoint start.
- `jdk.SafepointStateSynchronization`: thread synchronization to safepoint.
- `jdk.SafepointCleanup`: cleanup at safepoint.
- `jdk.ExecuteVMOperation`: VM operation execution.

Event names, fields, and recording levels can vary by version. Check `jfr metadata` of the recording and do not assume events exist across all JDKs/profiles.

You can print events if they were recorded:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.SafepointBegin,jdk.SafepointStateSynchronization,jdk.SafepointCleanup,jdk.ExecuteVMOperation pause-study.jfr
~~~

### 9.1. What Does JFR Help Answer?

- Did any GC pause coincide with the latency spike?
- How long did safepoint synchronization take?
- Which VM operation was running at the pause timestamp?
- Were there many non-GC VM operations during the error window?
- Did concurrent GC or compiler activity contend for CPU?
- Which threads had stacks/call paths associated with prolonged activity?

JFR provides event and sampling data and does not always record every activity. If an event is disabled or sampled, not seeing an event does not prove the activity did not happen.

## 10. Using Thread Dumps to Find Threads Slowing Down Safepoints

When safepoint synchronization is prolonged, you must identify which thread has not reached a safe state or is in a special runtime state.

Capture a thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dumps can show:

- Which stack frame a thread is running Java code in.
- Whether a thread is blocked, waiting, or timed waiting.
- Whether a thread is in a native method.
- Which monitors or ownable synchronizers a thread holds.
- Whether any worker is running a long loop or handling an unusual task.

Ordinary thread dumps do not always point directly to "this thread slowed down the safepoint." Combine multiple snapshots, safepoint logs, and JFR. A thread with a native stack is not automatically the culprit; many native states are treated as safe by the JVM for certain operations.

### 10.1. Signs a Thread Is Slowing Down Synchronization

- Safepoint logs show repeatedly high synchronization time.
- Thread dumps/JFR show a thread with a persistent stack or state across multiple captures.
- That thread is in a JNI region or native operation with special constraints.
- The thread is not scheduled promptly due to CPU pressure or container throttling.
- Once the thread finishes or leaves the active region, synchronization time drops.

Do not kill threads automatically or use `Thread.stop()` to force a safepoint. Fix the code path so threads cooperate, bound native operations, or address CPU scheduling.

## 11. Realistic Scenario Analyses

### Scenario A: Short GC Pause, Much Longer Latency

Application metrics show request p99 spiked by 80 ms. The GC log shows one 7 ms young pause in the same window. The safepoint log shows synchronization took 60 ms and the VM operation took about 8 ms.

Interpretation:

- There was a GC pause, yet most of the pause occurred before the VM operation began.
- Increasing heap or switching collectors may not fix the 60 ms synchronization portion.
- You need to identify which thread reached the safepoint slowly and check CPU/OS/JNI state.

### Scenario B: Long Safepoint with No GC Event

The GC log records no matching pause, yet the safepoint log shows a long VM operation named in relation to deoptimization or class redefinition.

Interpretation:

- This may be a non-GC runtime safepoint.
- Check JIT compilation/deoptimization logs, instrumentation agents, class loading, and hot reload.
- Correlate with deployment timestamps or diagnostic tooling.

### Scenario C: No Long Safepoint, Yet Application Is Still Slow

Both GC logs and safepoint logs look normal. Thread dumps show many workers waiting on sockets or database connections.

Interpretation:

- This is not a global safepoint pause.
- Check I/O latency, connection pools, timeouts, and worker exhaustion.
- Increasing heap or changing GC will not address the root cause.

### Scenario D: Concurrent GC Increasing CPU

There are no long STW pauses, yet p99 rises while concurrent marking or relocation is running.

Interpretation:

- Concurrent GC is contending with the application for CPU/memory bandwidth.
- Check CPU quota, GC worker count, allocation rate, and collector configuration.
- Evaluate both throughput and latency; do not look only at STW pauses.

## 12. Systematic Pause Investigation Workflow

When the application stalls or experiences latency spikes:

1. **Locate the timestamp:** obtain timestamps from metrics/APM and identify affected requests.
2. **Check GC logs:** find pause events matching the timestamp, GC cause, collector phase, and duration.
3. **Check safepoint logs:** find VM operation, synchronization time, time at safepoint, and cleanup.
4. **Separate components:** determine the portion spent waiting for threads, the portion in the VM operation, and the portion outside the JVM.
5. **Correlate JFR:** inspect GC, safepoint, VM operation, thread, CPU, and allocation events.
6. **Take thread dumps:** if synchronization is slow or workers are blocked, capture multiple snapshots.
7. **Check OS/container:** CPU throttling, run queue, page faults, swapping, and host pauses.
8. **Check I/O and resource pools:** databases, sockets, files, queues, and lock contention.
9. **Form testable hypotheses:** each hypothesis must match timestamps and durations.
10. **Try one controlled change:** fix the right cause and compare under the same workload.
11. **Re-verify:** measure p95/p99, safepoint sync, VM operation duration, GC pauses, and CPU pressure.

### 12.1. Quick Triage Table

| Observation | Priority causes to check |
|---|---|
| GC pause and safepoint at the same time, long GC VM operation | GC work or heap pressure |
| Short GC pause yet long safepoint synchronization | Threads slow to reach safepoint, CPU scheduling, native/JNI state |
| Long safepoint, non-GC VM operation | Deoptimization, class redefinition, or another VM operation |
| No matching safepoint/GC, threads waiting on sockets/DB | Blocking I/O or resource pool |
| No global pause, many threads RUNNABLE and CPU throttling | OS scheduling/container quota |
| No global pause, many threads waiting on the same monitor | Lock contention |
| Concurrent GC coinciding with CPU pressure and latency | CPU/memory bandwidth contention between GC and application |

This table helps prioritize investigation; it does not replace confirmation via logs and timelines.

## 13. Misconceptions to Avoid

- **All safepoints are caused by GC.** Non-GC VM operations can also require safepoints.
- **A GC cycle is a single pause.** Many collectors have both concurrent phases and multiple short pauses.
- **Time to reach safepoint is GC time.** It is thread synchronization time and can differ markedly from VM operation time.
- **A BLOCKED thread means the JVM has paused globally.** That may just be one thread waiting on a monitor.
- **No GC log means no runtime pauses.** There may be non-GC safepoints or pauses outside the JVM.
- **Concurrent collectors never stop the application.** Concurrent collectors can still have short STW phases.
- **Thread-local handshakes are the same as global safepoints.** Handshakes target specific threads and do not necessarily stop all threads.
- **Every native thread blocks safepoints.** Some native states are safepoint-safe; only special regions create constraints.
- **Increasing heap fixes every latency spike.** Heap tuning does not address OS throttling, I/O, lock contention, or non-GC VM operations.
- **One thread dump is enough to find the root cause.** You must combine multiple snapshots and timelines of GC/safepoint/JFR.

## 14. Practice Exercises

### Exercise 1: Enable GC and Safepoint Logs

On JDK 17+ HotSpot, run a test application with:

~~~bash
java -Xlog:gc*=info,safepoint*=debug:file=pause.log:time,uptime,level,tags -jar app.jar
~~~

If a tag is unsupported on your specific runtime, check `java -Xlog:help` and adjust levels/tags.

Steps:

1. Run a workload with sufficient allocation to trigger GC.
2. Create a workload with class loading or instrumentation if supported by your environment.
3. Collect logs over a short window.
4. Locate GC pause and safepoint lines.
5. Distinguish synchronization time from VM operation duration.
6. Record operation names and timestamps.

### Exercise 2: JFR Correlation

1. Capture a JFR recording under the same workload.
2. Use `jfr summary` and `jfr metadata` to confirm available events.
3. Inspect GC, safepoint, and VM operation events.
4. Correlate timestamps with latency metrics.
5. Determine which pauses were caused by GC and which by other operations.

### Exercise 3: Separating JVM Pauses from External Pauses

1. Run a steady workload inside a container with a limited CPU quota in a test environment.
2. Collect GC/safepoint logs and throttling metrics.
3. Compare latency when quota is sufficient vs. when quota is throttled.
4. Identify cases where latency increases without corresponding GC/safepoint pauses.
5. Document evidence from OS/container metrics.

### Exercise 4: Analyzing a Synchronization Delay

1. Locate logs with high synchronization time.
2. Capture multiple thread dumps around the event if reproducible.
3. Inspect stacks, native states, CPU pressure, and JNI critical sections.
4. Identify the thread or condition slowing down reaching the safepoint.
5. Experiment with changing the workload or native code path in a test environment.
6. Compare synchronization times before and after.

## Key Takeaways

A safepoint is a thread coordination mechanism enabling the JVM to safely execute VM operations. When analyzing pauses, separate the time threads take to reach the safepoint from the time spent in the VM operation and cleanup. A GC pause is typically a safepoint operation, yet not every safepoint is caused by GC; deoptimization, class redefinition, and other runtime operations can also pause the application. Thread-local handshakes allow certain operations to target specific threads without a global safepoint. Latency spikes can also stem from OS scheduling, CPU throttling, page faults, I/O, lock contention, or concurrent GC CPU contention. Correlate GC logs, safepoint logs, JFR, thread dumps, and system metrics at matching timestamps before concluding on a root cause.
