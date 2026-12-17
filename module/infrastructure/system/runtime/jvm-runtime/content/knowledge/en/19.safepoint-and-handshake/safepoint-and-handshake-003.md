# VM Activities That May Require Coordinating All Threads

The JVM does not merely execute bytecode for individual threads. The runtime must also perform process-wide management tasks such as garbage collection, deoptimization, class metadata updates, thread state inspection, and certain diagnostic operations. Some tasks require a moment when Java threads do not continue running application code so the VM can observe or modify state consistently. HotSpot calls that coordination point a **safepoint**.

Not every VM task requires stopping all Java threads. Some operations only need to coordinate with a specific thread, using a **handshake** mechanism. A handshake allows the VM to ask a thread to perform or acknowledge an operation at that thread's own safe point without necessarily putting the entire process into a global safepoint.

Understanding the difference between safepoints and handshakes helps explain why a small operation sometimes pauses the entire application, why waiting to reach a safepoint (time to safepoint) can be longer than the VM operation itself, and why some thread-local operations can avoid a global stop-the-world pause. This is foundational knowledge when reading GC logs, JFR, and thread dumps, and when investigating latency in the JVM.

## 1. Why Does the VM Need to Coordinate with Threads?

A Java thread may be executing bytecode, running JIT code, holding references in registers, updating objects on the heap, or crossing into a native code region. Meanwhile, the VM may need to:

- Move or inspect objects in the heap.
- Scan stacks to find GC roots.
- Change compiled code state or deoptimize frames.
- Update runtime structures associated with classes, methods, or threads.
- Perform a diagnostic operation requiring consistent thread state.
- Synchronize a VM-wide change so application threads do not observe a half-old, half-new state.

If the VM reads or modifies state while another thread is modifying the same data, the runtime could observe an inconsistent state. A coordination mechanism that determines when threads pause or execute callbacks helps the VM protect its internal invariants.

### 1.1 A Safepoint Is Not a Java Instruction

Safepoint is a JVM implementation concept. Applications do not call a safepoint method like a normal Java API. The runtime places checkpoints or equivalent mechanisms into execution paths so threads can recognize coordination requests and transition to a safe state.

In HotSpot, safepoint polling may appear at locations managed by the compiler/runtime, such as loop backedges, method entries, or certain transition points. Exact placement depends on the compiler, version, and architecture.

### 1.2 Safepoint Does Not Mean Every Thread Is Running

When the VM requests a global safepoint, Java threads must reach a state the VM can safely inspect. A thread might be:

- Running Java code and needing to reach a poll/safe point.
- Blocked or waiting in a state the VM already knows how to handle.
- In native code and managed according to the corresponding native/VM state transition rules.
- Stopped or not yet scheduled.

Therefore, "stopping all threads" is usually shorthand for coordinating all relevant Java threads. It does not mean every OS thread in the process, including native threads outside the scope of Java threads, must stop in the exact same way.

## 2. What Is a Safepoint?

A **safepoint** is a state or point in time at which the JVM can execute certain VM operations under the assumption that the relevant Java threads have stopped at safe locations. In HotSpot, when a global safepoint is requested, the VM coordinates Java threads to reach the safepoint and then performs the VM operation requiring that condition.

A global safepoint is commonly associated with stop-the-world (STW): application Java threads do not continue executing Java code while the VM requests and holds the safepoint. However, not all GC work or all VM activities occur inside a single STW pause. Many collectors perform most of their work concurrently, interleaved with short STW phases.

### 2.1 Global Safepoint Step by Step

High-level process:

1. A VM thread requests execution of a VM operation requiring a global safepoint.
2. The VM asks relevant Java threads to proceed to a safepoint.
3. Threads executing Java code detect the request at a safepoint poll or equivalent coordination point.
4. Blocked/native threads are handled according to their state and runtime protocol.
5. Once all required threads are safe, the VM begins the operation.
6. The VM completes the operation and releases the global safepoint.
7. Java threads resume execution.

~~~mermaid
sequenceDiagram
    participant VM as VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C

    VM->>A: Request to reach safepoint
    VM->>B: Request to reach safepoint
    VM->>C: Request to reach safepoint
    A->>VM: Reached safe point
    B->>VM: Reached safe point
    C->>VM: Already in safe state
    Note over VM: Execute global VM operation
    VM-->>A: Leave safepoint
    VM-->>B: Leave safepoint
    VM-->>C: Leave safepoint
~~~

The diagram illustrates the coordination concept; it does not claim the VM sends a network message or that each thread makes an explicit Java call. The actual protocol is an internal JVM detail.

### 2.2 Tasks That Typically Require a Global Safepoint

Some examples in HotSpot that may require a global safepoint:

- Certain phases of garbage collection, especially when roots must be scanned or heap state updated synchronously.
- Certain deoptimization operations or VM-wide dependency processing.
- Class redefinition/retransformation in situations requiring execution state coordination.
- Certain heap inspection or diagnostic operations requiring a consistent snapshot.
- Other runtime structure changes or VM-wide operations.

Do not treat this list as a fixed contract across every version or every VM. A specific operation may be optimized or moved to a handshake mechanism in newer builds. When you need to know exactly which commands trigger safepoints in your running runtime, check logs/JFR and version-specific documentation.

## 3. Safepoint Polling and Thread Responsiveness

### 3.1 What Is Polling?

A thread running Java code needs a way to detect that the VM is requesting a safepoint. In HotSpot, the compiler can emit polling points into machine code. When there is no request, the poll typically has small overhead; when the VM issues a request, the thread branches to a handling path to report that it has reached a safe state and waits for VM permission to continue.

A polling point does not necessarily correspond to a single bytecode instruction or source statement. The compiler may place polls at method entries, loop backedges, or locations appropriate to runtime requirements.

### 3.2 Why Can Long Loops Slow Down a Safepoint?

Suppose a thread executes a large loop or a very long native-like code path without an appropriate poll point. When the VM requests a safepoint, that thread may take time to reach the next coordination point. Other threads are already ready, yet the VM still has to wait for the slowest thread in the set that must stop.

This is one cause of increased **time to safepoint**. The VM operation does not have to be heavy; the wait time can come from one unresponsive thread.

### 3.3 Safepoint Polling in Loops

HotSpot typically includes a poll mechanism at loop backedges so hot loops still have an opportunity to respond to safepoint requests. However, do not rely on a specific polling frequency as a Java guarantee. The JIT, compiler flags, and loop structure affect poll placement.

An ordinary Java loop:

~~~java
long checksum = 0;
for (int i = 0; i < limit; i++) {
    checksum += transform(i);
}
~~~

The compiler may optimize, unroll, or partially vectorize the loop. The runtime must still preserve a mechanism for the thread to coordinate with the VM according to required invariants. If the loop contains long native methods or JNI code keeping the thread in native state, coordination rules may differ.

## 4. Time to Safepoint and Time at Safepoint

When reading safepoint logs, distinguish:

- **Time to safepoint (TTSP):** the time from when the VM initiates the request until required threads have reached a safe state.
- **Time at safepoint:** the time the VM holds the global safepoint to perform the work.
- **Total application impact time:** may include waiting to reach safepoint, time at safepoint, and surrounding overhead depending on how it is measured.

A very short VM operation can still cause a long pause if TTSP is large. Conversely, threads may reach the safepoint quickly while the work inside the safepoint takes a long time.

| Observation | Causes to check |
|---|---|
| High TTSP, low time-at-safepoint | One or a few threads slow to reach a poll; long loop, native transition, or thread scheduling. |
| Low TTSP, high time-at-safepoint | VM operation is genuinely time-consuming; GC phase, heap operation, or diagnostic. |
| Both high | Both slow coordination and a heavy VM operation may be occurring. |
| Many short safepoints | High VM operation frequency; examine operation types and workload. |

Do not lump all numbers together as "GC pause." Safepoints can be requested by non-GC tasks; some GC phases run concurrently outside safepoint intervals.

## 5. What Is a Handshake?

A **handshake** is a coordination mechanism targeting a specific Java thread. The VM asks that thread to perform an operation or pass through its own safe point, while other Java threads do not necessarily have to pause.

HotSpot introduced thread-local handshakes in JDK 10 via JEP 312. The goal is to allow some operations that previously might have required a global safepoint to be performed on a per-thread scope, reducing process-wide pause impact.

### 5.1 Handshake Step by Step

1. The VM identifies the target thread needing coordination.
2. The VM attaches the request/callback to that thread.
3. The target thread receives the request at an appropriate coordination point.
4. The thread executes the thread-local operation or acknowledges state.
5. The thread reports completion; the VM continues the calling work.
6. Unrelated Java threads continue running for the most part.

~~~mermaid
sequenceDiagram
    participant VM as VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C

    VM->>B: Request handshake
    Note over A,C: Continue running if no other request
    B->>B: Receive callback at safe point
    B-->>VM: Complete handshake
    VM->>VM: Continue operation
~~~

A handshake does not mean the VM can execute arbitrary code on another thread at any instruction. The callback must still obey runtime constraints, thread state, and invariants of the specific operation.

### 5.2 A Handshake Is Not a Scaled-Down Global Safepoint with the Same Semantics

A global safepoint requires coordinating the entire set of relevant Java threads. A handshake targets only one thread or a designated set of threads. An operation could use a handshake for each thread in turn, but that does not automatically produce a global snapshot like a global safepoint.

If the requirement needs all threads in the same consistent state, a single handshake may not suffice. The VM still needs a global safepoint or another protocol ensuring equivalent invariants.

### 5.3 Operations Suitable for Handshakes

Thread-local operations that may be implemented using handshakes, for example:

- Certain activities related to a single thread's stack.
- Certain operations updating or inspecting thread-local runtime state.
- Certain activities requiring the target thread itself to run a callback at a safe point.
- Certain diagnostic or runtime maintenance operations designed to run per thread.

The exact scope depends on HotSpot/JDK. Do not claim a specific API always uses handshakes; implementations may change across versions and execution conditions.

## 6. Comparing Global Safepoint and Handshake

| Characteristic | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | Relevant Java threads across the VM. | A single thread or selected set of threads. |
| Purpose | Enables VM operations requiring globally consistent state. | Executes/inspects operations tied to a specific thread. |
| Unrelated threads | Typically must stop Java execution during the safepoint. | Can continue running. |
| Coordination cost | May depend on the slowest thread in the stop set. | Usually bounded to the target thread, though still has send/receive and wait overhead. |
| Global snapshot | Can provide a common stop point for operations requiring VM-wide invariants. | Does not by itself create a global snapshot. |
| Example | Certain GC phases or global VM operations. | Certain stack/thread-local operations in HotSpot. |

The key point is not that a handshake is always faster. If the target thread is stuck in native code or does not reach a coordination point, that handshake can still wait. The benefit is avoiding stopping threads that do not need to participate.

## 7. Safepoint, Handshake, and JMM Are Three Distinct Concepts

Safepoints and handshakes are internal mechanisms for the VM to coordinate threads. The JMM defines memory relationships between Java operations. Do not use "having passed a safepoint" as a mechanism to publish business data between threads.

For example, if thread A writes a plain field and thread B reads that plain field, a global safepoint happening by chance between the two operations is not a way for an application to establish happens-before under the Java contract. To publish data, use `volatile`, monitors, atomics, thread lifecycle, or concurrent APIs with memory consistency effects.

| Mechanism | Question it answers |
|---|---|
| Safepoint | Can the VM pause relevant Java threads to perform a global VM operation yet? |
| Handshake | Has a specific thread executed the callback / reached the required state yet? |
| Happens-before | Are writes from this thread guaranteed to be visible and ordered with respect to another thread? |

An application should not rely on safepoint polling or handshake details to fix data races. Those mechanisms can change across JVM implementations and versions.

## 8. VM Tasks That May Require Coordination

### 8.1 Garbage Collection

Modern collectors typically combine STW phases with concurrent phases. For example, a collector may need to pause threads to initiate marking, handle remarking, or perform certain update/relocation steps; other phases run concurrently with the application.

Not every GC cycle has a single pause, and not every VM operation is GC. When reading logs, identify the operation type and separate TTSP from processing time at the safepoint.

### 8.2 Deoptimization and Compiled Code

The JIT may generate code based on profiling assumptions or dependencies. When an assumption no longer holds, the runtime may need to deoptimize frames running compiled code. Restoring frame state, updating dependencies, or performing a related operation may require thread coordination; the specific mechanism depends on the situation.

### 8.3 Class Redefinition and Instrumentation

Java instrumentation allows agents to redefine/retransform classes within JVMTI/API limits. The runtime must ensure threads do not observe inconsistent metadata/code state. Some operations may require a global safepoint or an internal synchronization protocol.

### 8.4 Thread Stack Inspection and Diagnostics

Some operations need to capture stack traces, inspect frames, or observe thread state. Depending on the API, JVM version, and consistency requirements, the VM may use handshakes, safepoints, or other mechanisms. Do not infer that every thread dump always triggers a global safepoint.

### 8.5 Runtime Maintenance

The VM has many internal tasks such as updating structures, processing dependencies, and managing code and thread states. Some tasks require global invariants; others need only thread-local cooperation. This is why HotSpot has multiple coordination mechanisms rather than a single stop command for all activities.

## 9. Native Code and Unresponsive Threads

Threads can transition between Java state, VM state, and native state. When the VM requests a safepoint or handshake, how a thread in native code is handled depends on its state and the JNI/JVM contract.

A long native method that does not call JNI or return to the JVM may affect coordination capability in some situations. JNI provides rules for native code, and certain functions may trigger a safepoint/GC or allow the VM to handle the thread. Native code must follow the JNI specification, avoid holding raw pointers to heap objects improperly, and avoid blocking required transitions.

If a thread is stuck in a native call:

- Identify the thread state and native stack in thread dumps.
- Check whether the native library is waiting on I/O, locks, or callbacks.
- Check the duration of the native call and the JNI APIs used.
- Verify whether the thread returns to the VM or goes through appropriate transitions.
- Use a profiler/OS tools to find native blocking if Java stacks lack sufficient information.

Not every native thread is a safepoint blocker. The JVM may treat certain native states as safe under the runtime protocol. Use logs and implementation-specific documentation to conclude which thread is delaying the operation.

## 10. Safepoint Latency and the Application

### 10.1 How Does Stop-the-World Affect Latency?

During a global safepoint, Java application threads do not continue processing requests. If a pause occurs while the service has traffic, waiting requests can see increased latency. Even a short pause can impact p99 if it coincides with time-sensitive requests or causes queues to build up.

TTSP can also lengthen the interval from when the VM initiates a request until the operation begins. Some logs record application pause time in a way that includes multiple components; read the format for your JVM version.

### 10.2 Safepoint Frequency and Pause Duration

Two metrics to distinguish:

- **Frequency:** how many times global safepoints occur within a time window.
- **Duration:** the time of each safepoint and their distribution.

An application with many very short safepoints can incur significant cumulative overhead. An application with few safepoints, each lasting a long time, can produce large tail latency.

### 10.3 Handshakes Also Have Cost

Handshakes avoid stopping the whole application when only one thread needs coordination, but they are not free. The VM must manage the request/callback, the target thread must receive the request, and it may have to wait for the thread to reach a poll. If many threads need handshakes sequentially, the total time can still be significant.

Do not optimize solely by reducing the number of global safepoints while ignoring handshake latency, thread scheduling, native blocking, or callback cost.

## 11. Reading Safepoint Logs in HotSpot

HotSpot unified logging provides the `safepoint` tag on modern JDKs. Logging can be enabled at an appropriate level:

~~~bash
java -Xlog:safepoint=info -jar service.jar
~~~

When more detail is needed, check available tags/levels:

~~~bash
java -Xlog:help
~~~

Some builds may support debug/trace levels or additional statistics tags:

~~~bash
java -Xlog:safepoint*=debug -jar service.jar
~~~

Not all tags exist in all JDKs. Detailed logging can produce high volume and impact performance, so enable it only during controlled investigation windows.

### 11.1 Reading Timestamps and Durations

HotSpot safepoint logs typically provide information about the VM operation reason, time to reach safepoint, time at safepoint, and synchronization/cleanup phases depending on the version.

When reading, look for:

1. Which operation/reason requested the safepoint?
2. Is TTSP large?
3. Is time-at-safepoint large?
4. Is any thread slowing down the process of reaching the safepoint?
5. Do events repeat in cycles tied to GC, class loading, deoptimization, or diagnostics?

Do not add or compare timing columns without understanding whether they include one another. Log formats change across JDKs.

### 11.2 Interpretation Example

Suppose a log shows:

~~~text
Safepoint "Cleanup", Reaching safepoint: 1200 us, At safepoint: 300 us
~~~

This illustrative example shows that waiting for threads to reach the safepoint took longer than the VM holding the safepoint. The first direction to investigate is threads not responding to polls/transitions, rather than assuming the cleanup VM operation itself is heavy.

Conversely, if Reaching safepoint is low but At safepoint is high, look at the work the VM performs during the pause, such as a GC phase or global operation.

The numbers above are only to illustrate how to read logs; they are not fixed output across all HotSpot builds.

## 12. Observing with JFR and Diagnostic Tools

Java Flight Recorder can provide safepoint-related events on some JDKs, such as safepoint begin/end or state synchronization events. Names, schemas, and level of detail depend on version.

Start a recording:

~~~bash
java -XX:StartFlightRecording=filename=safepoint.jfr,settings=profile,duration=120s -jar service.jar
~~~

Or attach to a running process:

~~~bash
jcmd <pid> JFR.start name=safepoint settings=profile duration=120s filename=safepoint.jfr
~~~

Then open the recording in Java Mission Control, locate available safepoint events, and correlate timestamps with GC, compilation, deoptimization, thread park, and application latency.

You can view a summary:

~~~bash
jfr summary safepoint.jfr
~~~

To check which events exist in the recording:

~~~bash
jfr metadata safepoint.jfr
~~~

Do not assume a given event name is available in every version. If JFR does not record the desired event, use unified logging or tools supported by the current JDK.

### 12.1 Combining with Thread Dumps

Thread dumps help identify:

- Which threads are RUNNABLE, BLOCKED, WAITING, or TIMED_WAITING.
- Which threads are in native methods or native frames.
- Threads with deep stacks in loops or waiting on I/O/locks.
- Related deadlocks or lock contention.

A thread dump is a point-in-time snapshot and does not by itself prove the cause of safepoint latency. Take multiple dumps spaced reasonably apart, correlate thread identities and stacks, and compare timestamps with safepoint logs/JFR.

### 12.2 The jcmd Tool

Useful commands depending on the JDK:

~~~bash
jcmd <pid> Thread.print
jcmd <pid> VM.info
jcmd <pid> JFR.check
~~~

Diagnostic commands can have varying impacts, and some operations may require VM coordination. Do not run them continuously at high frequency in production without assessing overhead.

## 13. Workflow for Investigating Slow Safepoints

When a service experiences abnormal pauses or tail latency, you can follow this workflow:

1. **Confirm the runtime:** record JDK vendor/version, VM implementation, collector, and flags.
2. **Enable safepoint logging:** use `-Xlog:safepoint=info`; increase verbosity in a controlled way if needed.
3. **Separate durations:** measure TTSP separately from time-at-safepoint.
4. **Identify the VM operation:** GC, cleanup, deoptimization, class redefinition, or diagnostic.
5. **If TTSP is high:** look for slow-responding threads, long loops, native calls, or thread scheduling delays.
6. **If time-at-safepoint is high:** investigate the VM operation phase, heap size/live set, GC roots, or related metadata work.
7. **Correlate with JFR:** compare safepoints with GC, compilation, deoptimization, allocation, and latency.
8. **Capture thread dumps when appropriate:** determine stacks/states of suspicious threads; do not conclude from a single snapshot.
9. **Change one factor:** fix a native call, reduce operation frequency, or adjust configuration based on evidence.
10. **Re-measure:** compare pause distribution, TTSP, p95/p99, throughput, and CPU on a representative workload.

### 13.1 Example: A Loop Increasing TTSP

Suppose a service has a worker thread executing a very long computation. The GC log shows a safepoint with high TTSP but short time-at-safepoint. Thread dumps/JFR show the worker running in a hot loop.

Questions:

- Does the thread pass through an appropriate polling point?
- Does the loop call a native method or keep the thread in a special state?
- Is CPU starvation preventing the scheduler from giving the thread CPU to respond?
- Is there JIT compilation or unusual code shape altering poll placement?

Do not arbitrarily insert `Thread.sleep()` to force a thread to respond. Sleep is not a safepoint mechanism and can alter the workload. Identify the execution path causing the delay, then apply an appropriate API/runtime pattern.

### 13.2 Example: Long VM Operation

If TTSP is low but time-at-safepoint is high and the reason is a GC operation, inspect the GC log for the specific phase, heap occupancy, number of roots, remembered sets, or related collector work. If the reason is class redefinition or heap inspection, check which tool/agent requested that operation and its frequency.

Do not assume every long safepoint is a GC issue; the operation reason is a critical clue.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A safepoint is a Java API that applications call. | It is an internal mechanism of the JVM implementation. |
| Every VM operation stops all threads. | Some operations can use handshakes or thread-local mechanisms. |
| A handshake is a smaller global safepoint. | A handshake targets specific threads and does not automatically create a global snapshot. |
| When the VM requests a safepoint, all threads stop immediately. | The VM must wait for relevant threads to reach a safe state. |
| Time-at-safepoint is TTSP. | TTSP is time to reach safepoint; time-at-safepoint is how long the VM holds the safepoint. |
| Safepoints are always caused by GC. | Deoptimization, class operations, diagnostics, and runtime maintenance can also require coordination. |
| Concurrent GC has no safepoints. | Concurrent collectors may still require short STW phases. |
| Threads in native always block safepoints. | Handling depends on native/VM state and runtime protocol; not every native thread is a blocker. |
| Passing a safepoint means plain fields are published between threads. | Safepoints do not replace JMM happens-before. |
| Handshakes never cause latency. | The target thread still must receive the request; native blocking or scheduling can delay it. |
| One thread dump is enough to find the thread slowing down safepoints. | Correlate multiple snapshots, safepoint logs, and JFR over time. |

## 15. Key Takeaways

- Safepoints allow the VM to coordinate relevant Java threads to execute operations requiring a globally safe state.
- Global safepoints usually create a stop-the-world interval for Java application threads, but do not mean every OS thread in the process stops identically.
- Safepoint polling allows threads executing Java code to receive requests; poll placement is a compiler/runtime detail.
- TTSP is the time waiting for threads to reach the safepoint; time-at-safepoint is the time the VM performs work while holding the safepoint.
- Handshakes target a specific thread or thread set, avoiding stopping unrelated threads when an operation only requires thread-local cooperation.
- Handshakes do not create a global snapshot and cannot replace global safepoints when a VM operation requires VM-wide invariants.
- Concurrent GC can still contain STW phases; not every safepoint is caused by GC.
- Safepoint/handshake are VM mechanisms, distinct from JMM happens-before; do not use them to publish business data.
- Native threads must be analyzed by JNI/VM state; do not assume every native call blocks safepoints.
- Use `-Xlog:safepoint`, JFR, thread dumps, and GC logs to separate causes of high TTSP from long VM operations.
- Only change configuration or code after identifying the operation reason, slow-responding threads, and latency impact on a real workload.
