# What Is a Safepoint and Why Does the JVM Need Thread State Coordination?

## 1. Why Does the JVM Need a Safepoint?

A Java application typically has multiple threads simultaneously reading and mutating objects, invoking methods, holding references in registers or stack frames, and performing I/O and synchronization. While the application is running, the JVM occasionally needs to perform an operation that requires the state of Java threads to be consistent at the same point in time.

For example, certain phases of garbage collection need to know exactly which objects are being referenced. The JVM must identify references residing in stack frames, registers, and related memory regions. If a thread continues modifying references while the collector is scanning state, the result could be inconsistent.

A **safepoint** is a coordinated JVM state in which the relevant Java threads have paused at safe locations so the JVM can execute certain global operations. Once all participating threads have reached an appropriate state, the JVM can run the VM operation that requires such consistency.

Safepoints are often mentioned alongside the concept of *stop-the-world* (STW): during the period required by the operation, application threads do not continue normal Java code execution. However, a safepoint does not mean every process activity or every native thread is completely frozen; the scope of suspension depends on the type of operation and the state of each thread.

## 2. A Safepoint Is Not a Java Instruction

A safepoint is an internal JVM mechanism, not an API that an application invokes directly. The JVM coordinates threads so that they stop at positions where the runtime can understand and inspect their state.

A safepoint can be requested by a VM operation such as:

- A stop-the-world phase of a garbage collector.
- Certain operations that need to inspect or modify global runtime state.
- Certain operations related to class redefinition, deoptimization, or heap/thread state inspection, depending on the JVM and version.

Not every GC activity stops the entire application. Modern collectors can perform many concurrent phases while Java threads continue running; only phases that require a consistent global state require a safepoint or an appropriate synchronization mechanism.

Similarly, not every `System.gc()` call, object allocation, or class load automatically creates a safepoint right at that line of code. The runtime decides which operations require global coordination.

## 3. How Does the JVM Coordinate Threads to Reach a Safepoint?

In HotSpot, safepoints are typically implemented through a cooperative mechanism involving Java threads. When the VM thread requests a VM operation that needs a safepoint, the JVM asks threads executing Java to advance to a safepoint-safe state.

At a high level:

1. The VM thread initiates a request for a VM operation that requires a safepoint.
2. The JVM publishes the safepoint request via a polling/flag mechanism observable by threads.
3. Each Java thread reaches a safepoint poll or transitions into a state the JVM already knows to be safe.
4. A thread reaching the safepoint suspends normal Java execution and waits for the request to be cleared.
5. Once all participating threads are in a safe state, the VM operation is executed.
6. The JVM ends the safepoint, clears the request, and allows threads to resume.

This is a logical description. The actual mechanism involves many details regarding the compiler, interpreter, thread state, polling page, and HotSpot internal synchronization.

```mermaid
sequenceDiagram
    participant VM as VM thread
    participant T1 as Java thread A
    participant T2 as Java thread B
    participant T3 as Java thread C
    VM->>T1: Request safepoint
    VM->>T2: Request safepoint
    VM->>T3: Request safepoint
    T1->>VM: Reach safe state / park
    T2->>VM: Reach safe state / park
    Note over T3: Continues until next poll or safe transition
    T3->>VM: Reach safe state / park
    VM->>VM: Execute global VM operation
    VM-->>T1: Release
    VM-->>T2: Release
    VM-->>T3: Release
```

The time from when the request is issued until all required threads are ready is commonly called *safepoint synchronization time* or *time to reach safepoint*. This is an important part when investigating safepoint latency.

## 4. Safepoint Poll: How Does a Thread Know There Is a Stop Request?

The JVM needs checkpoints so running threads can detect a safepoint request. These points are commonly called **safepoint polls**.

In HotSpot, polls can be placed at locations such as:

- Loop back-edges.
- Certain method entry/exit points or positions designated by the compiler/runtime.
- Transition points between Java code and the runtime.
- Positions where the interpreter or JIT machine code can check the safepoint state.

For JIT-compiled machine code, HotSpot can use a polling page or an equivalent polling mechanism. When there is no safepoint request, the check typically has low overhead. When there is a request, the thread detects it and enters the suspension handling path.

Not every bytecode instruction has its own poll. The compiler selects poll locations so the JVM can collect valid thread state without excessively increasing checking overhead.

### 4.1. Why Can Long Loops Still Usually Reach a Safepoint?

A long-running Java loop does not necessarily prevent the JVM from reaching a safepoint. HotSpot typically inserts a poll at the back-edge so the thread has an opportunity to recognize requests while iterating.

However, a piece of code can prolong the time to reach a safepoint if it is in a region without an appropriate poll, executes native code for a long time, or is in a state where the runtime must wait for a special condition. When investigating, distinguish ordinary Java loops from native calls, critical sections, or special runtime regions.

## 5. How Are Blocked or Native-State Threads Handled?

Not every Java thread is executing bytecode when a safepoint is requested. Some threads may be:

- Waiting on a monitor or condition.
- Parked or sleeping.
- Waiting on I/O.
- Executing native code via JNI or a runtime library.
- Transitioning between Java and native state.

The JVM understands thread state and determines whether a thread is already safe for the VM operation or needs to participate further in synchronization. A thread blocked in a state where it cannot modify the relevant Java references can be considered safe. If a thread is in native state, when returning to Java execution, it must follow state transition rules and check for pending requests before resuming access to Java state in an unsafe manner.

JNI critical regions, such as when holding a pointer from `GetPrimitiveArrayCritical`, have special rules. They can restrict GC's ability to move data or slow down certain runtime operations. Therefore, native code must adhere to the JNI contract and not hold a critical region longer than necessary.

The key point is that the JVM does not need to wake up every sleeping thread and run it to a specific Java line. The runtime uses thread states and transition protocols to determine when a thread can be considered safe.

## 6. Safepoints and VM Operations

A **VM operation** is an internal operation performed by the JVM, typically coordinated by the VM thread. Some VM operations require a global safepoint; other operations can run without stopping all Java threads.

High-level examples:

| Task | May require a safepoint? | Reason |
|---|---|---|
| GC STW phase | Yes | Requires consistent object/reference state during the pause phase |
| Certain global deoptimization operations | Possibly | Needs to coordinate frames and related compiled code state |
| Certain class redefinition or runtime metadata changes | Possibly | Needs to synchronize class and thread state depending on implementation |
| Collector concurrent phase | Not necessarily | Collector can work alongside Java threads under its own protocol |
| Operation targeting only a single Java thread | Can use handshake | Does not necessarily require stopping all threads |

Do not label every VM operation as a safepoint. The implementation varies by HotSpot version, collector, and operation type.

## 7. A Safepoint Has Two Time Components to Distinguish

When reading logs, distinguish the time spent bringing threads to a safe state from the time spent performing the work after the safepoint is reached.

- **Time to reach safepoint / synchronization time:** the time the JVM waits for threads to reach a safe state.
- **Time at safepoint:** the time the VM operation actually runs while application threads are stopped as requested.
- **Total time:** the total duration of the process, typically comprising synchronization and operation portions.

Illustrative example:

| Component | Hypothetical duration | Meaning |
|---|---:|---|
| Reaching safepoint | 180 ms | One or more threads took time to reach a poll/safe state |
| At safepoint | 25 ms | The VM operation ran after reaching the required state |
| Total | 205 ms | Total observed duration for the event |

These are hypothetical numbers for illustration. Looking only at the 205 ms total time, one might mistakenly conclude that GC or the VM operation took 205 ms. In this example, most of the latency came from waiting for threads to reach the safepoint.

Conversely, if reaching time is very short but at-safepoint time is long, investigate the VM operation itself: for example, a GC STW phase, heap processing, or a specific runtime operation.

## 8. What Is a Handshake and How Does It Differ from a Safepoint?

A **thread-local handshake** is a mechanism that allows the JVM to request an operation to be executed on a target Java thread without bringing all Java threads in the process to a global safepoint.

Handshakes are typically used when the work only requires the consistent state of a single thread or a specific group of threads. The target thread receives the request at a safe point of its own, executes the callback/runtime action, and then resumes. Unrelated threads can continue running.

JEP 312 introduced thread-local handshakes in JDK 10. This mechanism allows the JVM to perform certain operations that previously might have required a global safepoint by coordinating only the relevant thread.

| Criterion | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | Participating Java threads across the JVM | A target thread or selected group of threads |
| Purpose | Create a globally consistent state | Perform an operation requiring consistent state of the target thread |
| Unrelated threads | Typically must pause during the safepoint | Can continue running |
| Coordination method | Multiple threads reach a safe state together | Target thread handles its handshake request |
| Example | STW GC phase | Certain stack inspections or thread-associated state updates, depending on JVM |

A handshake is not `synchronized`, not `Thread.suspend()`, and not an application API for stopping threads yourself. It is an internal runtime mechanism.

### 8.1. Why Do Handshakes Help Reduce Latency?

Suppose the JVM needs to read the stack state of one thread. With a global safepoint, all application threads might have to pause even though the operation only cares about one thread. With a handshake, the JVM can ask just that thread to reach a safe point and perform the operation on it.

This narrows the scope of coordination and avoids pausing unrelated threads. However, a handshake may still have to wait for the target thread to reach a request-handling point. It does not guarantee every operation completes instantaneously.

### 8.2. Handshakes Do Not Replace Safepoints

If an operation requires consistent state across multiple global structures or needs to ensure no Java thread is mutating the heap in an unsafe way, an individual handshake is insufficient. The JVM still needs a global safepoint or another synchronization protocol that meets the requirement.

You can think of it as:

- Safepoint: pauses the required threads to perform a global operation.
- Handshake: coordinates individually with a target thread to perform a local operation.

The two mechanisms complement each other; the choice depends on the scope of state the VM operation needs to observe or modify.

## 9. What Prolongs the Time to Reach a Safepoint?

Common causes to investigate:

- A thread is running in a native method for a long time and has not returned to an appropriate state transition point.
- A JNI critical region or native library holds resources in a way that restricts GC/runtime activity.
- A thread is in a code region with sparse polls or is delayed at a runtime transition point.
- A thread is executing lengthy work before reaching the next safepoint poll.
- High CPU load makes it difficult for the OS scheduler to grant the thread CPU time to run to a poll.
- Certain runtime activities or lock contention prolong the coordination process.

Do not conclude that every slow safepoint is caused by an "infinite loop." A normal Java loop typically has a back-edge poll. You need to locate the specific thread and its state in logs or thread dumps.

## 10. Impact of Safepoints on the Application

When application threads are stopped at a safepoint, the latency of in-flight requests can increase. Requests waiting at the network or database layer may not be directly affected if they do not yet need to run Java code, but when they need to continue, they may have to wait for the VM operation to finish.

Common impacts:

- STW phases increase pause time and can drive up p99/p999 latency.
- Slow safepoint synchronization can introduce latency even when the VM operation inside is short.
- Many short but frequent safepoints can reduce throughput.
- A long safepoint can cause client timeouts or create request queuing/bunching effects when the application resumes.

Safepoints are not always a problem. Some global operations are necessary to maintain runtime correctness. The goal of investigation is to determine frequency, duration, cause, and impact on SLOs.

## 11. Observing Safepoints with Unified Logging

On JDK 9 and later, unified logging provides safepoint logs. It can be enabled at startup:

```bash
java -Xlog:safepoint*=debug -jar app.jar
```

To write both GC and safepoint logs to a file:

```bash
java -Xlog:gc*,safepoint*=info:file=gc-safepoint.log:time,uptime,level,tags -jar app.jar
```

When reading logs, look for:

- The VM operation name or safepoint reason.
- Time from request to reaching safepoint.
- Time the operation ran at safepoint.
- Total time and timestamp/uptime.
- Whether events repeat periodically or coincide with latency spikes.

Tag names, log levels, and detailed formatting may vary by JDK/vendor. If deeper logging is needed, check `java -Xlog:help` on the exact runtime.

### 11.1. JDK 8 and Legacy Logging Flags

JDK 8 does not have unified logging. Some HotSpot builds provide diagnostic flags such as:

```bash
java -XX:+PrintGCApplicationStoppedTime \
     -XX:+PrintSafepointStatistics \
     -XX:PrintSafepointStatisticsCount=1 \
     -jar app.jar
```

Flags and formatting depend on the JDK 8 distribution. Check with `java -XX:+PrintFlagsFinal -version` or vendor documentation before using in production.

## 12. Combining Safepoint Logs with GC Logs and Thread Dumps

Safepoint logs answer *when* and *how long* it took the JVM to coordinate threads. GC logs explain what the collector was doing during the time at safepoint. Thread dumps or JFR help identify which threads were running, blocked, or slow to reach a safe point.

A practical workflow:

1. Record the timestamp of the latency spike from application metrics.
2. Correlate with `gc-safepoint.log` to find safepoints near that time.
3. Separate reaching time from at-safepoint time.
4. If reaching time is high, look for threads/native transitions or CPU load that could slow down reaching a safe state.
5. If at-safepoint time is high, identify the VM operation and correlate with GC logs or related runtime operations.
6. Use targeted JFR/thread dumps to inspect stacks and thread states; remember that some diagnostic tools can themselves generate additional runtime activity.
7. Compare multiple occurrences to distinguish an isolated incident from a recurring issue.

Do not use a thread dump captured after the event to assert which thread delayed a previous safepoint. Gather evidence close to the time of occurrence and correlate timestamps.

## 13. Distinguishing Safepoint, Handshake, Monitor, and Park

| Mechanism | Scope | Role |
|---|---|---|
| Safepoint | Whole JVM or threads participating in a VM operation | Coordinates thread states to safely execute a global operation |
| Handshake | Target thread or selected group of threads | Runs an internal operation on threads without stopping the entire JVM |
| `synchronized` monitor | Threads contending on the same monitor | Protects an application critical section |
| `LockSupport.park()` | Calling thread | Suspends the thread until unparked or the relevant condition occurs |
| `Thread.sleep()` | Calling thread | Waits for a duration; does not release held monitors |

A thread that is parked or waiting on a monitor may be considered by the JVM to be in a safe state for certain VM operations. However, park/monitor does not by itself create a global safepoint.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A safepoint is a Java instruction | It is an internal mechanism for the JVM to coordinate thread states |
| Every GC stops the entire application for the entire cycle | Collectors can have concurrent phases; only certain phases require safepoint/STW |
| Every thread must run to the exact same line of code | Each thread needs to reach a safe state; the exact location may differ |
| Sleeping threads always have to wake up to reach a safepoint | The JVM can use blocked/parked states already known to be safe |
| Safepoint synchronization time is GC time | It is the time to bring threads to a safe state; operation time is the work afterward |
| A long safepoint is always caused by slow GC | It can be caused by long reaching time, another VM operation, or multiple runtime factors |
| A handshake stops all threads just like a safepoint | A handshake targets a specific thread or selected group |
| Handshakes completely replace safepoints | Operations requiring global state may still need a safepoint |
| Uncommon blocking/native calls are unrelated to safepoints | Native transitions and JNI critical regions can affect runtime coordination capability |
| `synchronized` is a safepoint mechanism | Monitors protect application data; safepoints are an internal JVM coordination mechanism |

## 15. Knowledge Self-Check

1. What is a safepoint and what does the JVM need it to guarantee?
2. Why do certain GC phases need to coordinate the state of Java threads?
3. At a high level, how does the VM thread request a safepoint and how do Java threads respond?
4. Where do safepoint polls typically appear in execution code?
5. Why can an ordinary Java loop still usually reach a safepoint?
6. How are blocked or native-state threads handled by the JVM?
7. Distinguish reaching/synchronization time from at-safepoint time.
8. How does a thread-local handshake differ from a global safepoint in scope and purpose?
9. Why cannot handshakes replace safepoints for every global operation?
10. How should safepoint logs, GC logs, and thread dumps be combined when p99 latency increases?

## 16. Key Takeaways

A safepoint is a coordinated state allowing the JVM to execute VM operations that require consistent state across Java threads. The VM thread issues the request, threads proceed to a poll or safe state, and then the runtime executes the operation and releases them. When analyzing timing, separate the time reaching a safepoint from the time the operation runs at the safepoint. Thread-local handshakes allow the JVM to coordinate with an individual thread without stopping the entire JVM, but do not replace safepoints when an operation requires global state. Combine unified safepoint logs, GC logs, JFR, and thread dumps to identify the root cause rather than looking only at total pause time.
