# Distinguishing Time-to-Safepoint from Time-at-Safepoint

A safepoint is a coordinated state of the JVM at which the relevant Java threads have reached points where the runtime can perform an operation requiring a stable execution state. Many runtime management operations, such as certain phases of garbage collection, deoptimization, or metadata processing, require this state.

When the JVM requests a safepoint, the application does not stop instantaneously at the moment of the request. Threads running Java must reach a safe checkpoint and acknowledge their state. The interval from the request until all required threads have reached a safe state is called **time-to-safepoint (TTSP)**, or the time to reach safepoint. Only then does the JVM perform the work at the safepoint. The interval during which the runtime keeps threads stopped to execute this work is **time-at-safepoint**.

The two intervals answer two different questions:

- TTSP: Why did the JVM take a long time to bring threads to a safe state?
- Time-at-safepoint: Why did the work the JVM performed while threads were stopped take a long time?

Looking only at total pause time without separating the two parts makes it easy to optimize the wrong area. Long TTSP usually directs investigation toward threads that have not reached a poll, CPU scheduling, or execution paths that are hard to stop. Long time-at-safepoint directs investigation toward the VM operation itself, GC, cleanup, or runtime work executed inside the pause window.

This lesson focuses on the safepoint mechanism, how to read synchronization time and execution time at safepoint, differences from thread-local handshakes, how to collect logs/JFR, and a workflow to identify the right root cause before tuning.

## Learning Objectives

After this lesson, you can:

1. Explain what a safepoint is and why the JVM needs to bring threads to a safe state.
2. Distinguish TTSP from time-at-safepoint and total safepoint time.
3. Describe the safepoint request, polling, thread acknowledgement, and VM operation mechanism.
4. Identify factors that increase TTSP without confusing them with GC time.
5. Identify factors that increase time-at-safepoint after all threads have stopped.
6. Distinguish a global safepoint from a thread-local handshake.
7. Understand the limits of JNI/native code, critical sections, and special execution paths.
8. Collect and read safepoint logs, GC logs, thread dumps, and Java Flight Recorder data.
9. Build a data-driven diagnostic workflow instead of guessing.
10. Avoid wrong tuning choices such as increasing heap size or switching GC when the real issue is in TTSP.

## 1. What Is a Safepoint?

### 1.1. A Safe State for JVM Operations

A safepoint is a coordinated state where the JVM knows the relevant Java threads are at positions where the runtime can safely observe or modify execution state.

The JVM needs to know information such as:

- Stack frames and execution positions of threads.
- References held by threads that may serve as GC roots.
- State of compiled code, interpreter frames, and deoptimization.
- Internal invariants that must be maintained while the VM operation runs.

Once all required threads have reached a safe state, the JVM can perform operations that cannot proceed safely while threads are arbitrarily modifying Java state.

A safepoint is not a Java instruction that applications call to synchronize threads. It is an internal JVM mechanism.

### 1.2. When Are Safepoints Typically Used?

Examples that may require a global safepoint include:

- Certain garbage collection phases that need to stop the application to process roots or the heap.
- Certain deoptimization operations and compiled code state changes.
- Certain class unloading, class redefinition, or metadata processing operations.
- Certain VM operations requiring stable stack/thread state.
- Certain JVM diagnostic or administrative operations, depending on the command and version.

Not every GC operation is stop-the-world. Concurrent collectors can perform much of their work while the application keeps running, interleaved with short pause phases requiring safepoints. Likewise, not every VM operation requires a global safepoint.

### 1.3. Safepoint Is Not Synonymous with Garbage Collection

A safepoint can be requested for reasons unrelated to GC. Conversely, a GC cycle can contain concurrent phases running outside safepoints along with some stop-the-world phases.

Therefore, do not conclude "a long safepoint means a long GC" before reading the VM operation name and the time breakdown.

### 1.4. How Does a Global Safepoint Affect the Application?

During a global safepoint, the relevant Java threads are held in a safe state so the JVM can execute the operation. Application threads cannot continue normal Java code during that pause interval.

However, the process of bringing threads to a safepoint happens gradually. During TTSP, some threads may already be stopped or have reached a poll, while other threads are still running to reach a safe point. Thus, TTSP is not like an interval in which the entire application is completely motionless.

## 2. Lifecycle of a Safepoint Request

### 2.1. Step 1 — The JVM Requests a Safepoint

A VM thread or runtime coordination mechanism initiates a VM operation that requires a safepoint. The JVM signals Java threads to proceed to a safe state.

Conceptually:

~~~text
VM operation requires safepoint
          |
          v
JVM issues safepoint request
          |
          v
Threads detect request at checkpoints
~~~

### 2.2. Step 2 — Threads Proceed to the Safepoint

A thread executing Java needs to reach a safepoint poll or a state the JVM already knows is safe. When the thread detects the request, it performs the required coordination and does not continue normal Java code until permitted to run again.

~~~text
Thread A: running ----> poll ----> reached safepoint
Thread B: running ---------> poll ----> reached safepoint
Thread C: running -> poll ----------------> reached safepoint
                                      |
                                      v
                           All required threads ready
~~~

Threads arriving earlier may have to wait for threads arriving later. The wait time of this coordination process is a major component of TTSP.

### 2.3. Step 3 — The JVM Executes the VM Operation

Once the required threads have reached a safe state, the JVM executes the VM operation. The work may include GC processing, root scanning, cleanup, or runtime state changes.

~~~text
All required threads are safe
              |
              v
       VM operation runs
              |
              v
      Cleanup/work completion
~~~

The duration of this stage contributes to time-at-safepoint.

### 2.4. Step 4 — Threads Are Resumed

Once the VM operation completes and the JVM ends the safepoint, threads are allowed to continue executing. The application returns to normal operating state.

~~~text
Safepoint ends
       |
       v
Threads are released
       |
       v
Application resumes
~~~

### 2.5. Overview of the Two Intervals

~~~mermaid
flowchart LR
    A["Safepoint request"] --> B["TTSP: threads reach poll and acknowledge"]
    B --> C["All required threads are safe"]
    C --> D["Time-at-safepoint: VM operation and cleanup"]
    D --> E["Release threads"]
~~~

The key dividing point is the moment all required threads have reached a safe state. Before that point is the process of reaching the safepoint; after that point is the work performed while the safepoint is active.

## 3. TTSP — Time to Safepoint

### 3.1. Definition

TTSP is the interval from when the JVM initiates a safepoint request until the required threads have reached a safe state and synchronization is complete.

TTSP does not measure the time GC spends processing objects. It measures the cost of bringing threads to a state where the VM operation can begin.

### 3.2. Why Can TTSP Be Long?

Common factors:

1. **Thread has not reached a safepoint poll:** a thread is executing a code path that has not yet reached an appropriate checkpoint.
2. **CPU-bound execution:** the thread runs continuously and CPU scheduling slows its progress toward a poll.
3. **Scheduling delay:** the thread needs to coordinate but is not granted CPU by the OS in time.
4. **Large number of threads:** the JVM needs to coordinate with many relevant platform threads; coordination cost may increase.
5. **Long or special execution paths:** some compiled/native/runtime paths may delay the safe point depending on the JVM and thread state.
6. **JNI critical regions or resource constraints:** special APIs/execution paths may restrict which runtime operations are permitted.
7. **Overloaded machine:** CPU contention, throttling, host pauses, or VM/container scheduling prevent threads from progressing quickly.

These are directions for investigation, not default conclusions. You must correlate logs, stacks, and workloads to find the thread actually slowing down the process.

### 3.3. Safepoint Poll

HotSpot inserts checkpoints into Java execution paths. Compiled code can contain polls at locations such as method entries or loop backedges; the interpreter and runtime have corresponding check mechanisms.

When there is no safepoint request, a poll typically has low cost. When there is a request, the thread detects the signal and enters safepoint handling.

The poll implementation, poll locations, and code generation details are JVM internals that can vary by version and architecture. Do not rely on a specific machine layout when writing applications.

### 3.4. Do Long Loops Always Cause High TTSP?

No. Ordinary Java loops are designed by the JVM to have opportunities to check for safepoints. A loop with a large iteration count does not automatically prove that the thread cannot reach a safepoint.

However, special execution paths, compiled code with fewer checkpoints than expected, or native code that does not cooperate properly can lengthen request response time. Identify the specific thread and stack rather than looking only at iteration counts.

### 3.5. Thread Count and Scheduling

If an application creates too many platform threads, the operating system has to schedule many native threads. When the VM requests a safepoint, waiting for threads to be scheduled and acknowledge can contribute to higher TTSP.

With virtual threads, do not equate the number of virtual threads with the number of native carrier threads. Virtual threads are scheduled onto carrier platform threads; HotSpot's safepoint mechanism is not simply one separate native thread per virtual thread. Measure virtual thread, carrier, and platform thread counts rather than using a single number to explain TTSP.

### 3.6. Threads in Native or Blocked State

Not every thread in native code automatically blocks a global safepoint. The JVM tracks thread states and may treat certain native/blocked states as safe for VM operations.

However, JNI critical APIs such as critical array/string access regions have their own constraints and must be exited quickly per contract. Some native/foreign paths or transition states can affect other runtime activities. Do not blame every JNI call for TTSP; identify the exact thread state and API in use.

### 3.7. High TTSP Does Not Mean the Application Was Completely Stopped Throughout That Interval

While the JVM waits for the last thread to reach the safepoint, some threads may already be stopped while others are still making progress. Thus, TTSP can increase the latency of a VM operation and make application responsiveness uneven, but you should not mechanically add TTSP as an interval where "the entire application stood still" without determining how the metric is measured.

## 4. Time-at-Safepoint — Duration Stopped at Safepoint

### 4.1. Definition

Time-at-safepoint is the duration the JVM holds the relevant threads in a stopped state to execute the VM operation and accompanying work.

Once logs record that all required threads have reached the safepoint, the time of the VM operation, cleanup, and related phases contributes to this portion. The exact breakdown depends on the collector, VM operation, and JVM version.

### 4.2. Causes of Increased Time-at-Safepoint

- A GC pause must scan many roots or process many objects.
- A large heap, large live set, or complex heap layout increases the work of the stop-the-world phase.
- Class unloading, metadata cleanup, or code deoptimization takes time.
- The VM operation performs extensive synchronization/cleanup work.
- CPU is constrained or the machine suffers resource contention while the VM operation runs.
- A diagnostic or administrative operation needs to process a large amount of data.

Long time-at-safepoint should be tied to the VM operation name. If the operation is a GC pause, analyze GC. If it is deoptimization or another operation, investigate that specific subsystem.

### 4.3. Time-at-Safepoint Is Not the Entire Duration a Request Is Affected

A request can be affected by a thread not yet being scheduled, TTSP, the VM operation duration, and the time after release for the thread to resume running. Application-observed latency also depends on queueing, CPU contention, GC allocation pressure, and when the request is processed.

Therefore, safepoint duration and request latency are two different metrics. Correlate by timestamp rather than treating them as the same quantity.

## 5. Reading Safepoint Logs

### 5.1. Enabling Unified Logging

On JDKs using unified logging (JDK 9 and later), safepoint logging can be enabled at startup:

~~~bash
-Xlog:safepoint=info
~~~

To collect both GC and safepoint logs simultaneously:

~~~bash
-Xlog:gc*,safepoint=info:file=gc-safepoint.log:time,uptime,level,tags
~~~

When more detail is needed, consider:

~~~bash
-Xlog:safepoint*=debug
~~~

Debug logging can generate significantly more data and add overhead. Enable it only for an appropriate investigation window, especially in production.

### 5.2. Identifying Time Components

Depending on the version and logging level, safepoint logs may show fields such as:

| Component | Meaning |
|---|---|
| Safepoint/VM operation | Reason or name of the operation requiring a safepoint |
| Reaching safepoint | Time for threads to reach a safe state — TTSP |
| At safepoint | Time spent executing work once at the safepoint |
| Cleanup | Related cleanup work, if displayed separately |
| Total | Total time of the stages included by the log format |

Field names, ordering, and how `Total` is calculated may vary across JDKs/builds. Always read the complete log line alongside documentation for the running JVM version.

### 5.3. Illustrative Analysis Example

Suppose an illustrative log shows the breakdown:

~~~text
VM operation: G1CollectForAllocation
Reaching safepoint: 18.7 ms
At safepoint:       1.2 ms
Total:             19.9 ms
~~~

These are simulated numbers to explain how to read logs, not a fixed standard output across all JVMs.

Interpretation:

- Most of the time is in Reaching safepoint.
- Once all threads reached a safe state, the VM operation took only 1.2 ms at safepoint.
- Optimizing the GC pause in this case might not address the majority of the duration.
- You need to find the thread or scheduling condition pushing TTSP to 18.7 ms.

Conversely, if Reaching safepoint is only 0.5 ms but At safepoint is 80 ms, thread coordination is fast; most of the time is inside the VM operation or cleanup.

### 5.4. Do Not Infer from Total Alone

A long Total line does not indicate the cause. Always separate:

1. Is TTSP large?
2. Is At-safepoint large?
3. What is the VM operation name?
4. Is there separate cleanup?
5. What were CPU, GC, and application latency doing at the same timestamp?

If logs lack sufficient breakdown, raise logging level in a controlled manner or use JFR to supplement the data.

## 6. Safepoint and Thread-Local Handshake

### 6.1. Global Safepoint and Handshake Differ in Scope

A global safepoint requires the relevant Java threads to reach a safe state so a VM operation can run globally.

A thread-local handshake targets only a specific thread. The JVM asks the target thread to perform an internal callback operation when that thread reaches an appropriate state. Unrelated threads do not need to pause globally just to execute that operation.

### 6.2. Why Does the JVM Need Handshakes?

Some runtime operations only need to handle the state of a single thread, such as certain work related to stacks or thread-local runtime state. Using a global safepoint for every such operation forces the application to pay the cost of unnecessarily stopping all threads.

Thread-local handshakes allow the JVM to narrow the coordination scope when only one target thread is needed.

JEP 312 — Thread-Local Handshakes was introduced in HotSpot in JDK 10. This is an internal JVM mechanism, not a general-purpose synchronization API for applications.

### 6.3. Handshake Flow

~~~text
JVM sends handshake request to Thread A
                |
                v
Thread A reaches an appropriate handshake handling point
                |
                v
Thread A executes runtime callback
                |
                v
Handshake completes
~~~

Thread B and Thread C do not need to be globally paused just because a request targets Thread A. However, the target thread still must reach a point where it can process the request; a handshake does not allow the JVM to execute a callback arbitrarily in the middle of an unsafe instruction.

### 6.4. A Handshake Is Not a Java Happens-Before Primitive

Do not use the word "handshake" in the JVM to infer that two pieces of application code have a happens-before relationship.

A thread-local handshake is an internal mechanism for the JVM to coordinate operations on a thread. It does not replace `volatile`, monitors, locks, atomic variables, queues, or concurrency APIs with memory consistency guarantees.

### 6.5. Handshakes Do Not Eliminate All Safepoints

Handshakes can avoid global safepoints for suitable operations. However, VM operations requiring global state still require global coordination.

Therefore, the existence of thread-local handshakes does not mean all pauses disappear or all runtime operations run concurrently with the application.

### 6.6. Quick Comparison

| Criterion | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | Participating Java threads across the JVM | A single target thread |
| Goal | VM operation requiring global state | Operation requiring only one thread's state |
| Unrelated threads | May have to pause | Typically continue running |
| Coordination point | Threads reach a safepoint-safe state | Target thread handles the handshake request |
| Impact | Can create a stop-the-world interval | Avoids global pause if the operation is suitable |
| Usage scope | Global runtime operations | Per-thread runtime operations |

## 7. Safepoints, GC, and Application Latency

### 7.1. Distinguish Three Types of Time

When investigating a latency spike, distinguish:

1. **TTSP:** time from the request until the required threads are safe.
2. **Time-at-safepoint:** time the VM operation runs while threads are stopped.
3. **Application latency:** time the request actually experiences in the system.

Application latency can include queueing before the safepoint, impact while some threads are already stopped, stop-the-world duration, scheduling after release, and factors unrelated to safepoints.

### 7.2. Short GC Pause but Long Total Safepoint

A GC operation might take very little time once all threads have stopped, yet long TTSP causes the total time logged for the safepoint to rise.

Looking only at GC work duration misses the problem. Looking only at total can mistake TTSP for slow GC.

### 7.3. Concurrent Collectors Still Have Safepoints

Concurrent collectors reduce the amount of work that must be done while all application threads are stopped. Still, they may require short stop-the-world phases to set up or finalize work.

If a concurrent phase is prolonged, analyze the concurrent phase. If a safepoint is prolonged, separate TTSP and at-safepoint. The two issues may be related, but they are not identical.

### 7.4. Do Not Use Heap Expansion as a Cure for TTSP

Increasing `-Xmx` can change GC frequency or GC workload, but it does not by itself fix a thread that is slow to reach a safepoint. If TTSP dominates total time, increasing heap size may yield no significant improvement and can sometimes increase live set or GC work.

## 8. Diagnostic Workflow for High TTSP

### Step 1 — Confirm TTSP Is Truly High

Collect safepoint logs and separate Reaching safepoint from At safepoint. Do not start by changing the GC or increasing heap size.

### Step 2 — Identify the VM Operation

Read the operation name. Determine whether it is GC, deoptimization, a class operation, cleanup, or another operation.

### Step 3 — Find Threads Not Reaching a Safe Point

Use debug logging briefly if needed. Combine thread dumps/JFR to locate long-running threads or unusual stacks. A single thread dump might miss the exact TTSP window; take multiple snapshots in a controlled way if necessary.

### Step 4 — Check Scheduling and CPU

Inspect:

- CPU utilization and run queue.
- Container CPU quota/throttling.
- Host contention and virtual machine pauses.
- Number of platform threads.
- Threads that are RUNNABLE but rarely scheduled.
- CPU-bound or native-bound workloads.

If threads are not getting scheduled CPU time, changing Java code will not necessarily fix the root cause.

### Step 5 — Check Special Execution Paths

Look for JNI/foreign calls, JNI critical APIs, native transitions, and code segments with special runtime requirements. Do not assume all native methods block safepoints; identify the specific state.

### Step 6 — Correlate with Workload

Mark timestamps of safepoint spikes and correlate them with request rate, batch jobs, class loading, JIT/deoptimization, and GC activity. Determine whether events repeat along a specific code path or load window.

### Step 7 — Change One Factor at a Time

For example:

- Reduce excess platform threads.
- Fix CPU saturation or container throttling.
- Shorten native critical regions.
- Adjust CPU-bound workloads.
- Reduce activities triggering unnecessary VM operations.

After each change, re-measure TTSP distribution, p95/p99 latency, and throughput. Do not change multiple flags at once.

## 9. Diagnostic Workflow for High Time-at-Safepoint

### Step 1 — Confirm At-Safepoint Dominates

If Reaching safepoint is short but At safepoint is long, focus on the runtime work after all threads are safe.

### Step 2 — Read the VM Operation Name

If it is a GC operation, pivot to analyzing GC logs, collector phases, root scans, live set, and heap. If it is deoptimization or a class operation, investigate the corresponding subsystem.

### Step 3 — Read the Operation Breakdown

If logs include cleanup or phase breakdowns, identify which component takes the time. Do not lump everything together as "GC pause."

### Step 4 — Inspect Heap and Allocation

For GC operations, compare:

- Heap before/after collection.
- Live set and object count.
- Allocation rate.
- Root count and GC phases.
- Class unloading or metadata activity.
- Cleanup duration.

### Step 5 — Check CPU During the Operation

A VM operation can take time because of a large volume of work or because CPU is constrained. Check CPU quota, host load, and GC worker activity.

### Step 6 — Re-measure After Changes

Optimize the right phase: reduce allocation or live set if GC work dominates; reduce deoptimization churn if VM operations involve compiled code; address class metadata if class operations are the cause.

## 10. Observability Tools

### 10.1. Unified Safepoint and GC Logging

Sample configuration:

~~~bash
-Xlog:gc*,safepoint=info:file=gc-safepoint.log:time,uptime,level,tags
~~~

Use the log to:

- Identify when safepoints occur.
- Distinguish TTSP from time at safepoint.
- Identify the VM operation.
- Compare GC pauses and safepoint totals.
- Find recurring spikes.

Logging can increase I/O and file size. Configure rotation and retention appropriate to your environment.

### 10.2. JFR

You can record JFR for a short interval:

~~~bash
jcmd PID JFR.start name=safepoint settings=profile duration=60s filename=safepoint.jfr
jfr summary safepoint.jfr
~~~

On JDKs/JFR builds that support the corresponding events, inspect safepoint begin/end, state synchronization, cleanup, thread scheduling, and CPU load events. Event names, availability, and detail depend on the JDK, recording configuration, and vendor build.

JFR helps correlate events over time, though it does not always provide the complete list of threads delaying TTSP. Combine it with safepoint logs and thread dumps.

### 10.3. Thread Dumps

You can capture a thread dump:

~~~bash
jcmd PID Thread.print
~~~

Inspect RUNNABLE threads, stacks in loops, native methods, monitor contention, and wait states. If needed, take multiple snapshots to look for threads with recurring stacks.

A thread dump is a snapshot, not a complete timeline. It does not by itself prove which thread caused high TTSP, nor does it replace safepoint logs.

### 10.4. GC Logs

When the operation is GC, enable GC logs alongside safepoint logs to see:

- Which collector is running.
- Which stop-the-world phase occurred.
- Duration of each phase.
- Heap occupancy before and after.
- Allocation pressure and live set.

Do not use GC logs alone to draw conclusions about TTSP if the log does not separate time to reach safepoint.

### 10.5. OS/Container Metrics

Collect CPU usage, throttling, run queue, context switches, and host contention. Safepoint coordination involves threads and scheduling; an environment that fails to schedule CPU in time can lengthen coordination time.

## 11. Two Case Study Analyses

### 11.1. Case A — High TTSP, Low At-Safepoint

Suppose a VM operation shows:

~~~text
Reaching safepoint: 42 ms
At safepoint:        3 ms
Total:              45 ms
~~~

Analysis:

1. The VM took 42 ms to bring required threads to a safe state.
2. Once at the safepoint, the operation took only 3 ms.
3. Do not start by switching GC collectors if the operation does not show GC work dominating the time.
4. Look for threads slow to reach a poll, scheduling delays, CPU throttling, or special execution paths.
5. Re-measure TTSP after addressing the cause.

### 11.2. Case B — Low TTSP, High At-Safepoint

~~~text
Reaching safepoint: 0.8 ms
At safepoint:       95 ms
Total:              95.8 ms
~~~

Analysis:

1. Threads reached the safe state quickly.
2. The VM operation or cleanup took most of the time.
3. Read the operation name and phase breakdown.
4. If it is GC, analyze root scan, live set, collector phase, and heap.
5. If it is not GC, investigate the appropriate VM subsystem.
6. Tune only the part of the work consuming the time.

### 11.3. Case C — Both Are High

~~~text
Reaching safepoint: 35 ms
At safepoint:       80 ms
Total:             115 ms
~~~

This can be two issues occurring together: one or more threads were slow to reach a poll, and the subsequent VM operation also took a long time.

Investigate each part separately. Fixing TTSP does not automatically reduce GC work; reducing GC work does not automatically fix scheduling delays.

## 12. Misconceptions to Avoid

1. **Assuming TTSP is GC execution time.** TTSP measures the time to bring threads to a safe state.
2. **Assuming time-at-safepoint is the time threads take to reach polls.** It is the work performed after synchronization completes.
3. **Assuming total safepoint duration reveals the root cause.** You must separate TTSP, at-safepoint, cleanup, and VM operation.
4. **Assuming every safepoint is a GC pause.** Many other VM operations also require a safepoint.
5. **Assuming every GC phase is stop-the-world.** Concurrent collectors have phases running while the application is active.
6. **Assuming a long Java loop always blocks safepoints.** The JVM has polling mechanisms; you must inspect the actual stack and execution path.
7. **Assuming every JNI call increases TTSP.** Native state and JNI critical APIs have different contracts.
8. **Assuming blocked threads are always TTSP culprits.** Some blocked states are treated as safe by the JVM.
9. **Assuming many virtual threads mean many native threads.** Virtual threads are multiplexed onto carriers; measure the right thread type.
10. **Assuming a handshake is a small global safepoint.** A thread-local handshake targets a specific thread and does not require all threads to pause together.
11. **Assuming a JVM handshake creates Java happens-before for application data.** It is an internal mechanism and does not replace application synchronization.
12. **Assuming thread-local handshakes eliminate all stop-the-world pauses.** Global VM operations still require global safepoints.
13. **Assuming a single thread dump is enough to find the culprit.** It is only a snapshot; correlate multiple data sources.
14. **Assuming increasing `-Xmx` fixes TTSP.** Heap sizing does not by itself make threads reach safepoints faster.
15. **Assuming reducing TTSP definitely reduces time-at-safepoint.** The two components have distinct causes.
16. **Assuming logs share the exact same format across all JDKs.** Fields and breakdowns can change by version/build.
17. **Assuming continuous debug logging has no cost.** Detailed logging can introduce overhead and I/O.
18. **Assuming safepoint polling can be disabled to avoid pauses.** Polling is a critical part of the JVM safety mechanism; do not disable it via arbitrary tuning.

## 13. Operations Checklist

When a safepoint spike occurs, check in order:

- [ ] Collect the timestamp and VM operation name.
- [ ] Separate Reaching safepoint and At safepoint.
- [ ] Identify which part dominates.
- [ ] Check GC logs if the operation is GC-related.
- [ ] Capture a JFR recording of appropriate duration.
- [ ] Take thread dumps and look for recurring stacks or long-RUNNABLE threads.
- [ ] Check CPU quota, throttling, run queue, and host load.
- [ ] Inspect JNI/foreign/critical APIs if relevant evidence exists.
- [ ] Change one factor and re-measure.
- [ ] Compare p50/p95/p99 latency, throughput, TTSP, and at-safepoint after the change.

## Conclusion

A safepoint consists of two stages that must be analyzed separately. **Time-to-safepoint** is how long the JVM waits for required threads to reach a safe state; **time-at-safepoint** is how long the VM operation and related work run while threads are stopped. Total safepoint time is insufficient to pinpoint the cause without a breakdown.

When TTSP is high, look for threads slow to reach polls, scheduling delays, CPU throttling, and special execution paths. When time-at-safepoint is high, look at the VM operation and phase actually taking time — GC, deoptimization, cleanup, or another runtime operation. Do not switch GC or increase heap before identifying which portion dominates.

Thread-local handshake is a different mechanism: the JVM can ask a specific thread to execute a runtime callback without stopping all relevant threads. It narrows the coordination scope for certain operations, but does not replace global safepoints when a VM operation requires global state, nor is it a Java synchronization primitive for application code.

In operations, combine unified safepoint logging, GC logs, JFR, thread dumps, and OS/container metrics. Measure first, separate the two time components, identify the right subsystem, change one factor, and measure again. This prevents tuning GC by mistake when the issue lies in TTSP, or tuning scheduling when most of the time is actually spent in the VM operation.
