# Thread-Local Handshakes and Operations Targeting Only Specific Threads

The JVM has tasks that require coordinating with running Java threads. Some tasks require all Java threads to pause at a safe state; that is the familiar **global safepoint** model. However, many operations only need to inspect or update the state of a specific thread. Stopping all threads for such a localized task introduces unnecessary overhead.

HotSpot provides the **thread-local handshake** mechanism to ask a thread to participate in performing an operation at a safe point, while unrelated Java threads can continue running. This mechanism lets the runtime coordinate per-thread tasks without always putting the entire VM into a global safepoint.

Handshakes do not replace safepoints. If an operation requires consistent state across the entire heap, class metadata, or the entire thread set, the JVM still needs a broader coordination mechanism. Nor is a handshake a public Java API for applications to invoke arbitrarily; it is an internal JVM mechanism, notably described in HotSpot starting in JDK 10 via JEP 312.

This lesson belongs to the **Safepoints and Handshakes** chapter of module RUNTIME_JVM_RUNTIME. The focus is on understanding why an operation targeting only certain threads can use a handshake, how request/acknowledgement is coordinated, limitations when a thread is running or in native code, and how to observe the runtime without confusing handshakes with global safepoints or context switches.

After this lesson, you can:

- Distinguish global safepoints, thread-local handshakes, and thread scheduling.
- Explain the purpose of handshakes and why they avoid stopping unrelated threads.
- Describe the conceptual lifecycle of request, poll/transition, callback, and acknowledgement.
- Identify cases where a thread is running Java, blocked, or in native state.
- Understand why a handshake still has latency and may have to wait for a target thread.
- Choose between a handshake and a global safepoint based on the scope of state an operation needs to observe/update.
- Use safepoint logs, JFR, thread dumps, and `jcmd` to investigate pause times and thread states.
- Avoid incorrect conclusions about pause time, stop-the-world, and performance based on a single log or thread dump.

## 1. Why Is a Per-Thread Mechanism Needed?

A JVM has many Java threads. Each thread has its own state such as PC, stack, thread-local runtime data, monitor state, and execution information. Meanwhile, some structures such as the Java heap are shared.

Suppose the runtime needs to read or update a piece of state belonging only to thread A. If every internal operation required stopping all Java threads, threads B, C, and D would also have to participate even though they are unrelated. A global safepoint may be necessary for global work, but it is overly broad for many per-thread operations.

Thread-local handshakes solve the narrower problem:

- Identify the target thread.
- Register an operation to be executed in the safe context of that thread.
- Wait for the target thread to receive and complete the operation under the handshake protocol.
- Allow other threads to continue executing if they do not need to participate.

This narrows the scope of coordination. It does not mean the operation is always instantaneous or completely free of performance impact: the target thread still must reach a point where it can handle the handshake, the requester may have to wait, and the callback may need to synchronize with other runtime data.

## 2. What Is a Global Safepoint?

A global safepoint is a coordinated state in which Java threads capable of executing Java code are brought to safe states so the JVM can perform a VM operation requiring global consistency. During this pause interval, Java threads do not continue running application Java code as normal.

Some tasks may require a global safepoint depending on implementation and collector:

- Certain phases of garbage collection requiring consistent thread/heap state.
- Certain operations related to class redefinition or global metadata.
- Certain runtime operations requiring synchronization across all Java threads.
- Certain VM or code management operations requiring global conditions.

Not every GC stops the entire application for the entire collection duration. Concurrent collectors can perform many phases while application threads keep running, yet may still have short phases requiring a global safepoint.

### 2.1. A Safepoint Does Not Mean Every Thread Stands at the Same Java Line

A safepoint is a state in which the JVM can safely pause or inspect a thread according to runtime rules. For compiled code, the JVM uses metadata and safepoint polls to know the required register/reference state. For the interpreter, the runtime has corresponding execution information.

Threads can reach a safepoint at different points in the program. All threads do not need to be in the same method or at the same bytecode index.

### 2.2. Stop-the-World Is a Pause of Application Threads

In a global safepoint, the VM operation runs once relevant Java threads have coordinated to reach a safe state. Observed pause time can include synchronization time for threads to reach the safepoint, VM operation execution time, and related cleanup/synchronization phases.

When reading logs, distinguish:

- **Time to safepoint / synchronization time:** time to bring threads to the required state.
- **VM operation time:** time spent executing the VM's work inside the safepoint.
- **Total pause:** duration the application is affected by the safepoint as reported by the log/runtime.

Field names and calculations depend on the JDK. A long pause can result from threads being slow to reach the safepoint, a long VM operation, or both.

## 3. What Is a Thread-Local Handshake?

A thread-local handshake is an internal HotSpot protocol for executing a callback or operation on a target thread without pausing all Java threads at a global safepoint.

JEP 312 introduced this mechanism in HotSpot starting in JDK 10. The core idea is to turn certain operations that once required a global safepoint into operations that can target individual Java threads. The JVM tracks the handshake state of a thread and coordinates so the callback runs in a safe state.

Conceptually, a handshake has these components:

1. **Requester:** the runtime component requesting the operation.
2. **Target thread:** the Java thread that must perform or participate in the operation.
3. **Handshake operation/closure:** the unit of work requested to be executed.
4. **Poll or state transition:** the opportunity for the target thread to recognize the request and handle it safely.
5. **Completion/acknowledgement:** the signal indicating the operation has finished under the protocol.

A handshake is not a Java message sent over an ordinary queue. It is an internal VM coordination mechanism with its own rules regarding thread state, synchronization, and callbacks.

### 3.1. Handshake Lifecycle Diagram

```mermaid
sequenceDiagram
    participant R as Runtime requester
    participant T as Target Java thread
    participant O as Other Java threads
    R->>T: Register handshake request
    Note over O: Unrelated threads continue running
    T->>T: Reach handshake poll / suitable state
    T->>T: Execute callback safely
    T-->>R: Acknowledge completion
    R->>R: Continue dependent work
```

This is a conceptual flow. The implementation may execute the callback on the target thread or handle it on the target's behalf in certain safe native states; a requester may also have to coordinate multiple targets if the operation targets a set of threads.

### 3.2. A Handshake Only Affects Target Threads Within the Request Scope

If an operation targets only thread A, threads B and C do not need to pause just because A is processing a handshake. This is a key difference from a global safepoint.

However, if a task needs to process each thread in the entire thread set, the runtime may run multiple individual handshakes or choose a global safepoint if the operation needs a simultaneously consistent state across the whole VM. Do not assume "handshake" always means only one thread is affected in every situation.

## 4. Request, Poll, and Acknowledgement Mechanism

HotSpot tracks handshake state at the thread level. The requester posts a request for the target; the target must recognize the request at a point where the runtime can safely execute the callback.

High-level flow:

1. The requester creates a handshake operation and identifies the target.
2. The JVM marks the target as having a pending handshake.
3. The target reaches an appropriate checkpoint, such as a handshake/safepoint poll or a state transition across the Java/native boundary.
4. The runtime dispatches the callback according to the protocol.
5. The target, or a runtime component acting on the target's behalf, completes the operation.
6. The request status is updated and the requester is notified/allowed to proceed.

Details of data structures, memory barriers, locks, and handshake states are HotSpot implementation details, not APIs that Java applications can depend on.

### 4.1. Why Are Polls Needed?

A thread executing Java code cannot have the runtime arbitrarily inject a callback between any two instructions without accounting for register state, stack state, and runtime invariants. A poll is the coordination point where the JVM recognizes requests when execution state can be safely handled.

Compiled code can contain polls at positions placed by the compiler/runtime. The interpreter also has a corresponding state-checking mechanism. Therefore, handshake latency can depend on when the target reaches an appropriate poll.

### 4.2. The Requester May Have to Wait

Thread-local does not mean non-blocking. The requester may have to wait for the target to acknowledge. If the target is running a long stretch of code with few polls, is held inside a native call, or is delayed by the scheduler, the handshake can take time.

Therefore, when investigating latency, ask:

- Which target thread is being requested?
- Is the target running Java, blocked, parked, or in native state?
- Does it reach a handshake handling point promptly?
- How long does the requester wait, and are there many targets at once?
- Does the callback perform lengthy work or wait on other resources?

## 5. Threads Running Java, Blocked, and in Native State

Ability to handle a handshake depends on the target's state. Distinguish these cases rather than assuming every thread receives requests identically.

### 5.1. Target Running Java Code

The target can receive the handshake at an appropriate poll point. When handling the callback, it performs the operation according to runtime rules and then resumes application code.

A long compiled loop still needs polling opportunities under compiler/JVM rules. If the target does not reach a handling point within the expected time, the requester has to wait longer.

### 5.2. Target Waiting or Parked

A thread may be waiting on a monitor, condition, queue, or another event. Depending on state and implementation, the VM may handle the handshake when the thread transitions state or when it wakes up / passes through an appropriate coordination point.

Do not claim every `WAITING` or `BLOCKED` thread completes handshakes immediately. Java-level state in a thread dump does not provide enough detail about the handshake protocol.

### 5.3. Target in Native Code

JNI or native/foreign code can keep a thread outside Java execution for a period of time. When a thread is in native state, the VM may have a way to process the handshake on behalf of the target if the native state and operation type allow it; otherwise it must wait for the target to return to a runtime region where it can coordinate.

This capability depends on the operation and implementation. Not every callback can run safely on the VM thread on behalf of the target, especially if the callback needs to access state valid only when the target is in Java state.

If a native call is prolonged, inspect native stacks, JNI transitions, and return time to Java. A handshake is not a mechanism to forcibly preempt an arbitrary native library at any instruction.

## 6. How Do Handshakes and Global Safepoints Differ?

| Criterion | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | Coordinates all Java threads relevant to the VM operation. | Targets a specific thread or a specific set of threads. |
| Goal | Achieve globally consistent state. | Execute a local per-thread operation without stopping the whole VM. |
| Unrelated application threads | Must reach safepoint state during the coordination window. | Can continue running. |
| Mechanism | Safepoint coordination and polls across threads. | Request/handshake state, target poll/transition, and acknowledgement. |
| Latency | Depends on the slowest thread to reach safepoint and the VM operation. | Depends on target thread(s), poll/transition, and callback. |
| Suitability | GC/global metadata or operations requiring global state. | Tasks that can be completed safely per individual thread. |
| Impact | Can create a stop-the-world pause. | Avoids a global pause for local tasks, though target/requester can still incur cost. |

A handshake can occur while other threads continue running application code. A global safepoint may still be necessary for a larger operation. The two mechanisms solve two different coordination scopes.

## 7. When Are Handshakes Useful?

Handshakes suit tasks where the runtime only needs the state of the target thread or can process each thread independently.

Conceptual examples include:

- Inspecting or processing a portion of state attached to one Java thread.
- Performing thread-local work in the runtime without stopping all threads.
- Certain stack inspection or thread state management operations implemented by HotSpot using handshakes.
- Coordinating metadata/state updates relevant only to the target thread when the operation permits.
- Runtime mechanisms requiring a response from a specific thread before the requester proceeds.

JEP 312 provided the foundational mechanism to reduce unnecessary global safepoints for certain operations. Exact use cases vary across HotSpot versions and runtime features; do not treat every example above as a guarantee that a specific public API will emit a directly observable handshake.

### 7.1. When Should a Handshake Not Replace a Safepoint?

If an operation needs to:

- Simultaneously observe the entire object graph or heap in a consistent state.
- Apply a global change with which all Java threads must coordinate.
- Guarantee no thread is accessing a shared structure throughout the operation.
- Execute a VM operation whose implementation requires a global safepoint.

then a single thread-local handshake is insufficient. The JVM must use an appropriate global coordination mechanism.

## 8. A Handshake Is Not a Java Synchronization Primitive

The mechanisms below can all relate to thread coordination, yet they are not equivalent:

| Mechanism | Who uses it? | Purpose |
|---|---|---|
| `synchronized` | Java applications and JVM | Protects critical sections and establishes happens-before via monitors. |
| `volatile` | Java applications and JVM | Guarantees JMM visibility/ordering for a field. |
| `LockSupport.park/unpark` | Applications and concurrent utilities | Parks/unparks threads using permits. |
| `Thread.interrupt()` | Java applications | Signals interruption under Java thread semantics. |
| Global safepoint | JVM runtime | Coordinates globally to execute VM operations safely. |
| Thread-local handshake | JVM runtime, notably HotSpot | Coordinates one thread or a set of threads for internal tasks. |
| OS context switch | Operating system | Switches CPU from one OS thread to another. |

Handshakes do not replace `volatile` or `synchronized` in application code. The JVM completing an internal handshake does not by itself create a publication contract for application Java variables beyond the semantics specified by public APIs/the JMM.

## 9. A Handshake Is Not a Context Switch

A handshake may ask a thread to execute a callback, yet that does not mean the OS scheduler must switch the CPU to another thread. The target can process the handshake within its own execution thread upon reaching a poll.

Conversely, the requester may block waiting for the target; the OS scheduler can switch the CPU to another thread during that time. That is a consequence of scheduling, not the definition of a handshake.

With virtual threads, mounting/unmounting onto a carrier is a different JVM mechanism. Do not count a handshake request, a Java method call, a virtual-thread mount, and an OS context switch as the same kind of event.

## 10. What Constraints Must a Handshake Callback Respect?

A handshake callback is internal VM code and must uphold runtime invariants. It is not a place to run arbitrary application logic or wait indefinitely.

Conceptual design principles:

- **Brief:** keep callbacks small so the target quickly resumes application work.
- **No unnecessary blocking:** avoid waiting on I/O, application locks, or other callbacks.
- **Respect thread affinity:** some state is valid only when operated on from the target thread.
- **Do not assume global quiescence:** other threads can still run and modify shared state.
- **Clearly identify data needing protection:** if a callback needs shared data, use appropriate synchronization outside the handshake protocol.
- **Handle completion explicitly:** the requester needs to know whether the operation completed, failed, or no longer applies.

Specific rules on allocation, locking, and Java/VM state depend on the closure type and implementation; internal callbacks cannot be generalized into a universal Java contract.

## 11. Handshakes and Multiple Target Threads

A request may need to affect multiple threads yet still be implemented as thread-local handshakes if the operation allows independent handling.

Conceptual example: the runtime needs to check a local state on each thread in a worker set. It can issue handshakes to each worker, wait for each worker to finish, and aggregate the results.

This differs from a global safepoint:

- Targets may process at different points in time.
- Threads outside the target set do not need to stop.
- The aggregated snapshot does not necessarily reflect a single global point in time.
- If simultaneous consistency across all threads is required, another protocol or a global safepoint must be used.

This is an important trade-off: handshakes reduce pause scope, yet do not automatically produce a VM-wide consistent snapshot.

## 12. Why Do Handshakes Still Have Latency?

Thread-local handshakes avoid stopping unrelated threads, yet remain subject to execution constraints:

1. **Target has not reached a poll:** the request must wait for an appropriate handling point.
2. **Target is delayed by the scheduler:** a thread not granted CPU cannot process callbacks in Java state on its own.
3. **Prolonged native call:** the target may be in native state and the operation needs to wait for a transition or appropriate proxy handling.
4. **Time-consuming callback:** the internal operation may need to walk stacks, update state, or synchronize with other structures.
5. **Multiple targets:** the requester must wait for the slowest target or gather results per protocol.
6. **Contention:** locks or other runtime resources can slow request/completion.

Therefore, high handshake latency is not synonymous with high global safepoint pauses. Identify the waiting mechanism type and the specific target thread.

## 13. Observing Safepoints and Handshakes in HotSpot

Not every JDK provides a simple public log listing every handshake request/ack. Some information may appear in diagnostic logging, JFR, or internal tools depending on the build. Start by checking the capabilities of the exact runtime.

### 13.1. Confirming JDK and Flags

```bash
java -version
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

Ensure `jcmd` attaches to the right process and is compatible with the target JDK. A service may use a different JDK than the default terminal.

### 13.2. Checking Unified Logging Tags

HotSpot supports unified logging starting in JDK 9. Before choosing tags, check the list on your runtime:

```bash
java -Xlog:help
```

To observe global safepoints:

```bash
java -Xlog:safepoint=info -jar app.jar
```

When more detail is needed and the tag exists on the build:

```bash
java -Xlog:safepoint*=debug -jar app.jar
```

Safepoint logs show global safepoints and related information per configuration. They should not be mistaken for a complete record of all thread-local handshakes. Tags, levels, and details vary across JDK builds; use `-Xlog:help` to confirm.

### 13.3. Reading Safepoint Logs

An illustrative log line may report synchronization time, VM operation time, and total pause time. When analyzing:

- Compare multiple events rather than just one pause.
- Separate time waiting for threads to reach safepoint from operation time.
- Check whether any thread has long native calls or loops with sparse polls.
- Correlate with GC logs to see whether the safepoint is tied to GC or another VM operation.
- Do not blame every pause on "slow GC."

### 13.4. Using JFR

Java Flight Recorder can record events related to safepoints, threads, parking, monitors, and runtime activity depending on the JDK/profile. Available events and field names may vary. Inspect metadata first:

```bash
jfr metadata recording.jfr
jfr summary recording.jfr
```

If the recording contains safepoint events, you can print them with:

```bash
jfr print --events jdk.SafepointBegin,jdk.SafepointEnd recording.jfr
```

Only use event names present in the metadata of the actual runtime/file. Do not assume every version records a separate event for every thread-local handshake. If no dedicated handshake event exists, use JFR to correlate thread state, parking, monitors, and global safepoints, and check your build's diagnostic logging.

### 13.5. Thread Dumps

Capture a thread dump:

```bash
jcmd <pid> Thread.print -l
```

Thread dumps show which threads are running, blocked, waiting, parked, or in native frames at snapshot time. They are not a handshake log and do not directly prove a target has a pending handshake request.

Taking multiple dumps spaced briefly apart can help detect a thread repeatedly stuck in a native call or a long loop. Combine results with JFR/logs to establish relationships.

## 14. Workflow When a Runtime Task Is Slow

Suppose an internal operation needs to process a thread's state but takes a long time. Investigate in order:

1. **Confirm the pause type:** is this a global safepoint, a handshake wait, or application-level blocking?
2. **Record the runtime:** JDK vendor/build, VM flags, collector, OS, and container limits.
3. **Collect global safepoint logs:** determine whether global pauses occurred in the same time window.
4. **Collect JFR:** record thread activity, parking, monitors, CPU samples, and available runtime events.
5. **Take multiple thread dumps:** determine whether the target is in Java code, native calls, monitor wait, or parked.
6. **Identify the target set:** does the operation target one thread or many? Do unrelated threads continue running?
7. **Check polls/transitions:** does the target have opportunities to receive requests, or is it delayed by the scheduler or in a prolonged native state?
8. **Assess the callback:** is the internal work long or waiting on locks/other resources?
9. **Correlate application metrics:** how do latency, throughput, CPU, and tail latency change?
10. **Reproduce under control:** hold the workload constant and change only one factor to test your hypothesis.

### 14.1. Symptoms and Hypotheses

| Observation | Hypothesis to check |
|---|---|
| Long global safepoint pause | Threads slow to reach safepoint or long VM operation. |
| No matching pause in safepoint log, yet an operation waits long | Could be handshake/thread-local coordination or other blocking; identify target and diagnostic evidence. |
| A thread in a native frame for a long time | Prolonged native call or slow transition back to Java. |
| A CPU-bound thread in a loop | Check poll placement, compiler/runtime behavior, and scheduling. |
| Many threads `BLOCKED` on the same monitor | Lock contention may be slowing the target or requester. |
| Thread dumps vary yet latency stays high | Need JFR/OS metrics to distinguish scheduling, CPU saturation, and I/O wait. |
| GC log shows a pause at the same time | Check whether that pause truly explains the latency or merely coincides with it. |

Observations only generate hypotheses. The absence of a global safepoint log entry does not prove a handshake definitely occurred; the operation may have been delayed by locks, native calls, the scheduler, or another mechanism.

## 15. Scenario Example: Inspecting Only One Worker

Suppose a runtime manages four worker Java threads: A, B, C, and D. A diagnostic operation only needs the local state of worker B.

With a global safepoint, A, B, C, and D must all participate in safe pause coordination, even though only B needs inspection. With a thread-local handshake, the runtime can ask B to execute a callback and wait for B's acknowledgement; A, C, and D keep running.

```mermaid
flowchart TB
    R[Runtime requests inspection of worker B]
    R --> H[Thread-local handshake to B]
    H --> B[Worker B handles callback at safe point]
    H --> A[Worker A continues running]
    H --> C[Worker C continues running]
    H --> D[Worker D continues running]
    B --> ACK[Worker B acknowledges]
    ACK --> R2[Requester continues]
```

Note: the aggregated state after B finishes is not a simultaneous snapshot of A, B, C, and D. While B was processing the callback, A/C/D could have changed state. If a consistent snapshot of the entire worker set is required, handshaking B alone is insufficient.

## 16. Handshakes, GC, and Stack Processing

GC needs to know which objects are reachable from roots, including references held in thread execution state. Collectors have different strategies for when and how to coordinate threads.

Global safepoints may be used in phases requiring consistent thread/heap state. Certain thread-local operations involving stacks or thread state can leverage handshakes to avoid stopping the whole application. However, do not conclude that every GC root scan is performed via handshakes or that every collector uses the exact same protocol.

Concepts to distinguish:

- **GC root processing:** identifying starting points of the object graph.
- **Stack walking:** traversing frame/reference state of a thread.
- **Handshake:** coordinating to operate on a target thread in a safe state.
- **Safepoint:** global coordination state for a VM operation.
- **Concurrent GC phase:** collector running concurrently with application threads under its own algorithm.

A runtime may use a combination of the above mechanisms. Details depend on the collector, JDK, and specific operation.

## 17. Limits and Risks When Interpreting

- Handshakes target only specific threads, yet the requester may still have to wait.
- An operation needing multiple targets may have total latency close to the slowest target or depending on how the runtime collects results.
- Handshakes do not automatically create a VM-wide consistent snapshot.
- Thread dumps do not directly reveal every internal request/ack.
- Safepoint logs do not necessarily record every handshake.
- The JFR event set changes by JDK and recording profile.
- Native code can slow transitions and restrict callback execution capability.
- Long callbacks or lock-dependent callbacks can create unexpected latency.
- Handshakes do not replace application synchronization.
- HotSpot implementation names and details are not guarantees across all JVM vendors.

## 18. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A handshake is a small global safepoint. | A handshake targets specific threads; unrelated threads can keep running. |
| A handshake is always instantaneous because it affects one thread. | The target still must reach an appropriate poll/transition; the requester may have to wait. |
| Handshakes completely replace safepoints. | Operations requiring globally consistent state may still need a global safepoint. |
| A handshake is `Thread.interrupt()`. | Interrupt is a Java-level signal; a handshake is an internal JVM coordination mechanism. |
| A handshake is `volatile` or `synchronized`. | Those have JMM semantics for applications; a handshake is a separate runtime protocol. |
| A handshake request means an OS context switch. | The target can process the callback within its own execution thread; context switching is a scheduler decision. |
| Thread dumps show pending handshake requests. | Thread dumps mainly show stacks/states, not a complete log of the handshake protocol. |
| No safepoint log means definitely no handshake. | Global safepoint logs and handshakes are not synonymous; other diagnostic evidence is needed. |
| A series of individual handshakes creates a consistent global snapshot. | Targets may be processed at different times; other threads keep running. |
| A handshake callback can run arbitrary application logic. | Internal callbacks must obey VM invariants and safe states. |
| Every thread in native code is handled immediately by the VM thread. | Handling depends on native state and operation type; some cases must wait for a transition. |

## 19. Diagnostic Checklist

When suspecting handshakes or safepoints are causing delays, verify:

1. Are the JDK vendor/build and HotSpot version recorded accurately?
2. Did any global safepoint occur in the exact latency window?
3. Was pause time mainly in synchronization or in the VM operation?
4. Is the runtime operation targeting one thread, a set of threads, or the whole VM?
5. Is the target thread running Java, native, blocked, or parked?
6. Are there multiple thread dumps to identify prolonged states?
7. Does JFR have the needed thread/park/monitor/CPU events?
8. Are event metadata and logging tags actually supported on this JDK?
9. Is the callback or target experiencing lock contention or scheduler delay?
10. Does the conclusion distinguish handshakes, safepoints, blocking, and OS context switches?
11. Are there application metrics confirming impact on latency/throughput?
12. If changing flags or workload, was one factor changed at a time with a recorded baseline?

## 20. Self-Check

**Scenario 1:** The runtime needs to inspect the private state of worker B. Why might a handshake be more suitable than a global safepoint?

**Hint:** Only B needs to participate; other Java threads can continue running, reducing VM-wide pause coordination scope.

**Scenario 2:** The requester sends a handshake to B, but B is running a long loop. Why might the requester have to wait?

**Hint:** B must reach a poll point or suitable state to receive and process the request; the scheduler may also delay B.

**Scenario 3:** B is in a prolonged native call. Can we assert the callback will run immediately on the VM thread?

**Hint:** No. Whether it can execute on behalf of the target depends on native state and operation type; some cases require waiting for a transition back to an appropriate state.

**Scenario 4:** The runtime handshakes A, B, and C sequentially to read each thread's counter. Is the result a simultaneous snapshot?

**Hint:** No. Other threads keep running between handshakes; values are captured at different points in time.

**Scenario 5:** The global safepoint log shows no pauses, yet a diagnostic operation still takes a long time. Can we conclude it is unrelated to JVM coordination?

**Hint:** No. It could be a thread-local handshake, lock contention, native transition, or scheduler delay; more evidence is needed.

**Scenario 6:** Does a handshake replace `volatile` when publishing data between two application threads?

**Hint:** No. Use public JMM mechanisms such as `volatile`, monitors, or concurrent utilities.

**Scenario 7:** Why might a global GC operation still need a safepoint even though HotSpot supports handshakes?

**Hint:** Handshakes only coordinate target threads; operations requiring consistent state across the entire heap/thread set have broader scope.

## Conclusion

Thread-local handshakes allow HotSpot to coordinate an operation with a specific thread or set of threads without always pausing all Java threads. The requester registers an operation, the target receives the request at an appropriate poll or transition, the callback runs in a safe state, and completion is acknowledged. This mechanism narrows coordination scope compared to global safepoints, yet still has latency due to targets not yet reaching polls, native calls, the scheduler, or callbacks. Handshakes do not create a VM-wide snapshot, do not replace safepoints for global operations, and are not an application synchronization primitive. During diagnosis, combine safepoint logs, JFR, thread dumps, runtime version, and OS/application metrics to identify the exact waiting mechanism.
