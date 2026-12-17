# Relationship Between Safepoints, GC, and Stack Inspection

The JVM needs to know what state threads are in before performing certain internal tasks. For example, the garbage collector (GC) must identify objects still referenced from stacks, registers, static fields, and JNI handles. The runtime may also need to walk stack frames to deoptimize JIT code, retrieve thread information, or execute a VM operation requiring stable thread state.

A **safepoint** is the coordination mechanism for Java threads to reach a state where the JVM can safely observe and operate on them. For a global safepoint, threads executing Java must pause at appropriate checkpoints; threads already in a safe state such as blocked or native under JVM rules can be considered as having reached the rendezvous. Once all relevant threads are safe, the JVM executes the VM operation and then lets the application resume.

Safepoints are especially important for GC and stack walking, yet a safepoint itself is not a Java synchronization instruction and does not by itself create a happens-before relationship for application code. Understanding this properly helps explain why a GC pause needs time for threads to reach a safepoint together, why the JVM must have metadata to locate references inside JIT-compiled frames, and why thread-local handshakes can execute certain operations per thread without pausing the entire application.

## 1. What Is a Safepoint?

### 1.1 A Safe State for the JVM to Execute VM Operations

A safepoint is a coordinated state of the JVM at which relevant threads have reached positions or states that the runtime can inspect and manipulate without corrupting Java execution state. When a global safepoint is requested, the JVM must ensure no Java thread continues running through a code region unsafe for that VM operation.

A safepoint is not necessarily a Java statement or a fixed line in source code. The compiler and runtime place checkpoints (polls/checks) at appropriate positions. When there is no safepoint request, threads pass through checkpoints with low overhead; when there is a request, threads participate in the pause protocol.

### 1.2 Why Does the JVM Need to Pause Threads?

Certain internal operations require stable thread state, such as:

- GC needing to accurately identify live object references in stacks and registers.
- Certain collector phases needing to pause the application to scan roots, finish marking, or perform evacuation/relocation per collector design.
- The runtime needing to deoptimize compiled frames or alter a thread's execution state.
- Certain class management, code cache, or runtime structure operations needing coordination across multiple threads.
- The JVM needing a consistent view of thread stacks for certain diagnostic or management activities.

Not all operations above always require a global safepoint in every JVM or every version. HotSpot may use handshakes, barriers, or other coordination mechanisms for certain smaller-scope tasks.

### 1.3 Safepoint Is Not Synonymous with GC

GC is a family of algorithms managing reachability and memory reclamation. A safepoint is the JVM's thread coordination mechanism. GC may request safepoints for certain phases, yet safepoints are also used for non-GC VM operations.

Conversely, a concurrent collector can perform much of its work while the application keeps running. It may still need short pauses at safepoints to start, finish, or synchronize a specific phase. Therefore:

- Having a safepoint does not mean a full GC is running.
- Having GC does not mean all GC work occurs while all threads are stopped.
- A stop-the-world pause is an interval during which the application does not execute normal Java while a VM operation requiring global coordination runs.

## 2. How Does a Global Safepoint Proceed?

### 2.1 Request, Poll, Rendezvous, and VM Operation

The high-level process consists of these steps:

1. The JVM or VM thread requests a global safepoint.
2. The runtime publishes the request so Java threads detect it at polls/checks or upon state transitions.
3. Threads executing Java proceed to a safepoint poll; threads already in a safe state count as having reached the rendezvous.
4. The JVM waits until all relevant threads are safe.
5. The VM thread executes the VM operation, such as a GC phase requiring stop-the-world.
6. The JVM ends the safepoint and lets Java threads resume.

```mermaid
sequenceDiagram
    participant VM as JVM / VM thread
    participant A as Java thread A
    participant B as Java thread B
    participant C as Java thread C
    VM->>A: Request global safepoint
    VM->>B: Request global safepoint
    VM->>C: Request global safepoint
    A->>VM: Reach poll / safe state
    C->>VM: Already in safe blocked/native state
    B->>VM: Reach poll / safe state
    Note over VM,C: All relevant threads are safe
    VM->>VM: Execute VM operation (for example GC root scan)
    VM-->>A: Resume application execution
    VM-->>B: Resume application execution
    VM-->>C: Resume application execution
```

The diagram illustrates the conceptual protocol. How the JVM sends requests, tracks threads, and implements polls depends on the implementation.

### 2.2 Safepoint Polls in Execution Code

Both the interpreter and JIT-generated code need opportunities to check for safepoint requests. In HotSpot, polls are typically placed at runtime-selected points, such as loop backedges and certain method/call transitions. The compiler may use a polling page or equivalent mechanism to check quickly when there is no request.

When there is no safepoint request, a poll usually has low cost. When a request is active, the thread detects it and enters the safepoint handling path. This is one reason long loops still need poll points: if a thread runs Java code without an opportunity to coordinate for a long time, global operations must wait.

Do not try calling `Thread.yield()`, `sleep()`, or adding a hypothetical Java "safepoint" API to fix this issue. Safepoint polls are managed by the JVM/compiler; application code does not directly control poll placement.

### 2.3 Threads Already Blocked or in Native

Threads waiting on a monitor, parked, or in certain safe runtime states may not need to run to an ordinary Java poll to count as having reached the rendezvous. Threads in native state are typically viewed by the JVM as not executing Java heap accesses the way compiled/interpreted Java code does; when returning to Java, they must pass through the appropriate state transition protocol.

There are important exceptions and constraints. Certain JNI critical regions or native operations holding special heap access can delay or restrict certain GC/VM operations. Do not conclude every native call is always harmless to safepoint latency; inspect the specific JNI API and runtime state.

## 3. A Safepoint Has Two Distinct Time Intervals

### 3.1 Time to Reach Safepoint

Once a request is sent, threads do not necessarily pause simultaneously. The JVM must wait for the slowest thread to reach a poll or transition to a safe state. This interval is commonly called **time to reach safepoint** or **safepoint synchronization time**.

A thread delayed by the scheduler, running a special native segment, or failing to reach a poll promptly can prolong this time. Therefore, total observed pause time does not depend solely on the GC algorithm.

### 3.2 Time Executed at Safepoint

Once all relevant threads are safe, the JVM executes the VM operation. This time may include:

- Runtime cleanup or bookkeeping work.
- GC root scanning and stop-the-world GC operations.
- Specific VM operation work.
- Synchronization and wrap-up before resuming threads.

This interval is commonly called **time at safepoint**. A VM operation can be short even if reaching the safepoint took a long time; conversely, threads can reach the safepoint quickly while the work inside the safepoint takes a long time.

### 3.3 Interpretation Example

Suppose a log shows:

```text
Reaching safepoint:  35 ms
At safepoint:        12 ms
Total stopped time:  47 ms
```

These are illustrative numbers, not a fixed format. It shows that waiting for threads to reach the safepoint took longer than the VM operation at the safepoint. Optimizing only the GC algorithm without investigating threads slow to reach polls may not significantly improve total pause time.

## 4. Why Does GC Need a Safepoint to Scan Roots?

### 4.1 GC Must Find Reachable Objects

GC cannot reclaim an object simply because the object is no longer used in source code according to a human reader's guess. It must determine whether the object is still reachable from the root set according to the collector's rules.

Common root groups include:

- Live object references on the Java stacks of threads.
- Object references held in registers or spill slots of compiled frames.
- Static fields and related class/runtime structures.
- JNI global/local handles and certain VM handles.
- Internal JVM roots such as threads, monitors, or runtime structures referencing objects.

The exact root set depends on the JVM and collector. The key point is that GC must have a way to accurately identify active references before marking or moving objects.

### 4.2 Why Can't Stack Just Be Read as an Array of Integers?

A stack frame can contain integers, floats, addresses, references, and temporary values. If GC treated every word on the stack as an object pointer, it could mistakenly retain dead objects or dereference invalid addresses. If it missed a genuine reference, GC could reclaim an object still in use by the program.

Therefore, the JVM needs metadata describing which positions in a frame/register hold object references at observable execution points. This is the foundation of precise stack scanning.

## 5. Inspecting Stacks of Interpreter and JIT Code

### 5.1 Interpreter Frames

The interpreter manages method state according to the JVM model: local variables, operand stack, constant pool references, and state needed to continue execution. Because the interpreter knows where bytecode execution is and how frames are organized, the runtime can locate references in frames using metadata and bytecode state.

Example:

```java
void process() {
    Customer customer = loadCustomer();
    int retryCount = 2;
    send(customer, retryCount);
}
```

In the frame, `customer` is a reference; `retryCount` is a primitive. GC must identify live references in the frame and must not treat primitive integers as object pointers.

### 5.2 Compiled Frames and Register Allocation

After JIT compilation, a local variable in source code does not necessarily reside in a fixed stack slot. The compiler may:

- Keep references in CPU registers.
- Spill references into native stack slots when registers are scarce.
- Eliminate dead variables that are no longer live.
- Inline methods so multiple logical Java frames merge into one compiled frame.
- Scalar-replace objects and eliminate object allocations when optimization conditions hold.

Therefore, scanning compiled code stacks is more complex than reading a list of local variables. The JVM needs metadata tied to safepoint points to know which registers or stack slots contain oops (ordinary object pointers) at the current program counter.

### 5.3 OopMap and Register Maps

In HotSpot, the compiler generates **OopMaps** for safepoints in compiled code. An OopMap describes the locations of object references that GC/the runtime must identify, such as registers or stack slots. When the stack walker traverses compiled frames, the JVM uses this metadata together with the program counter to locate references precisely.

Register maps assist in tracking register state across frames. Names and internal structures vary by implementation, yet the general principle is that the runtime must map physical storage locations of values to their corresponding Java data types.

An OopMap is not a list of every variable in source code. It describes only references still relevant at a point where machine execution can pause/be observed. A local variable that is dead according to liveness analysis may no longer be a root even if an old stack slot still holds a bit pattern resembling an address.

### 5.4 Distinguishing OopMap from StackMapTable

Two names easily confused:

| Metadata | Purpose | Primary usage site |
|---|---|---|
| `StackMapTable` in class files | Provides type state at basic blocks so the bytecode verifier can check bytecode validity. | Class loading/verification. |
| OopMap of compiled code | Describes object reference locations in registers/stack slots at safepoints in machine code. | GC, stack walking, and certain VM operations on compiled frames. |

`StackMapTable` does not replace OopMap for GC. One serves bytecode verification; the other lets the runtime identify references in compiled machine code.

## 6. What Is Stack Walking?

### 6.1 Traversing the Frame Chain

Stack walking is the process by which the runtime or a tool traverses a thread's call stack to identify active frames. Each frame may correspond to a Java method, a native method, or a special runtime state.

Stack walking is used for:

- Generating stack traces and thread dumps.
- GC root scanning.
- Deoptimization and reconstructing logical frames.
- Profilers, JFR, and diagnostic tools.
- Debuggers, JVMTI, and certain JVM management activities.

Different purposes have different requirements. GC needs exact identification of object references; profilers may accept sampling and approximate stack traces depending on mode; debuggers need source-level info and local variables when metadata is available.

### 6.2 Stack Walking at a Safepoint

Once all Java threads have reached a global safepoint, their frame state is stable under the JVM protocol. The runtime can traverse stacks and use metadata corresponding to the program counter to locate references or logical call chains.

This is especially important for GC: during root scanning requiring consistent state, Java threads must not continue altering stacks/registers in ways that break the accuracy of the root set.

### 6.3 Stack Walking Does Not Always Require a Global Safepoint

Not every stack trace requires pausing the entire application. The JVM can use a handshake on a target thread or asynchronous stack walking/profiling with appropriate metadata. Some tools capture stack traces of running threads without requiring a global stop-the-world pause.

However, capability and accuracy depend on the API, JVM, thread state, and observation goal. Do not assume every stack walk can read every register/local variable at every instruction as accurately as at a safepoint.

## 7. Inlining, Deoptimization, and Logical Stack Frames

### 7.1 One Compiled Frame Can Contain Multiple Java Methods

The JIT can inline a callee method into its caller. When it does, machine code may have only a single physical compiled frame for multiple logical Java methods. Example:

```java
int calculate(Order order) {
    return order.totalWithTax();
}

int totalWithTax() {
    return subtotal() + tax();
}
```

If the JIT inlines `totalWithTax()`, `subtotal()`, or `tax()`, the physical stack does not necessarily have separate native frames per method. The runtime still needs metadata to reconstruct logical inline frames for stack traces, exceptions, or deoptimization.

### 7.2 ScopeDesc and Debug Metadata in HotSpot

HotSpot stores metadata for compiled methods to map program counters back to method/BCI and logical frame state, including inlining information. When deoptimization is needed, the runtime can use this metadata to reconstruct the corresponding interpreter frames.

OopMap serves object reference identification; debug/deoptimization metadata serves logical Java state reconstruction. They are related, not the same thing.

### 7.3 Why Does Deoptimization Need Exact Stack State?

Compiled code may rely on speculative assumptions, such as a call site receiving only one receiver type. If the assumption no longer holds, the JVM can deoptimize. To resume execution in the interpreter or another compiled version, the JVM must reconstruct local variables, the operand stack, the method chain, and the bytecode position.

A safepoint is one of the points where the runtime can coordinate thread state to carry out such an operation. Not every deoptimization equals a global safepoint; details depend on the runtime path and implementation.

## 8. Relationship Between Safepoints and Different GC Types

### 8.1 Stop-the-World Collectors

For collectors that primarily perform collection while the application is paused, a global safepoint is a key step before scanning roots and executing collection phases. All Java threads must be in a safe state so the collector can work on the heap and reference graph under the algorithm's assumptions.

### 8.2 Concurrent Collectors

Concurrent collectors perform part of their work while Java threads continue running. To maintain correctness, collectors use barriers or mechanisms tracking reference mutations. Even so, collectors may still need short safepoints to:

- Start a concurrent phase with a consistent snapshot/root set.
- Finalize or verify marking.
- Perform certain relocation/forwarding or remapping operations depending on the algorithm.
- Synchronize metadata and thread states.

The number, duration, and purpose of pauses depend on the collector and JDK version. G1, ZGC, and Shenandoah have different strategies; do not infer solely from a collector's name that it never pauses threads.

### 8.3 GC Root Scanning and Concurrent Marking

A collector can pause threads to take a root snapshot and then continue concurrent marking. While the application runs, the reference graph may change; write barriers, SATB, or remembered sets depending on the collector help it handle those changes.

A safepoint guarantees the synchronization point needed for a specific phase. It does not mean the entire heap is scanned at that point.

## 9. JNI, Native Code, and Safepoint Latency

### 9.1 Native Transition

A Java thread can transition from Java state to native state when calling JNI or a native method. While in native state, the thread is not executing Java bytecode/compiled code as normal. The JVM may treat the thread as safe for certain global safepoints, yet the thread must follow state transition rules before returning to Java.

### 9.2 JNI Critical Regions

Certain JNI APIs such as `GetPrimitiveArrayCritical` and `GetStringCritical` have a special contract letting native code access data where the JVM may have to restrict corresponding relocation/reclamation during the critical duration. Native code must keep critical regions short and obey JNI constraints; blocking operations or disallowed JNI API calls must not occur inside that region.

If native code holds a critical region too long, it can put pressure on GC or delay certain VM operations. This is why JNI critical usage must be investigated when safepoint/GC latency is abnormal.

### 9.3 A Long-Running Native Method Does Not Always Block Safepoints

An ordinary native call can run for a long time while the thread is in native state and the JVM can treat it as safe for certain global safepoints. However, when native code calls back into the JVM/JNI to access the heap or transitions back to Java, it must participate in the appropriate runtime protocol. JNI critical regions and special states can change behavior.

Therefore, when seeing a long-running native thread, determine which JNI state it is in, whether it holds a critical array/string, and which VM operation is slowed down. Do not conclude based solely on native call duration.

## 10. Safepoints and Thread-Local Handshakes

### 10.1 Why Are Handshakes Needed?

A global safepoint stops all Java threads. Yet some tasks only need to execute on one thread or a small subset of threads. Stopping the entire application for such an operation can cause unnecessary pauses.

**Thread-local handshakes** allow the JVM to request a specific thread to execute a callback or runtime action when that thread reaches a safe coordination point. Other threads can keep running Java.

### 10.2 Handshakes Differ from Global Safepoints

| Characteristic | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | All Java threads relevant to the VM operation. | One thread or a selected group of threads. |
| Goal | Operation requiring stable JVM-wide state. | Operation executable independently per thread. |
| Application impact | Can create a stop-the-world pause. | Avoids stopping all threads; the target thread still needs to reach a coordination point. |
| High-level example | A GC phase requiring global root coordination. | A runtime action needing only to inspect/update the target thread's state. |

A handshake does not mean the JVM can modify a running thread's stack at any arbitrary instruction. The target thread must still participate at a point the runtime can safely observe and handle.

### 10.3 Thread-Local Handshakes in HotSpot

JEP 312 introduced Thread-Local Handshakes in JDK 10. This mechanism lets the VM execute a callback on a Java thread without bringing all Java threads to a global safepoint. It is a HotSpot/JDK implementation detail, not a normal Java API for applications to arbitrarily request handshakes.

Some runtime tasks can leverage handshakes to narrow coordination scope. Which tasks actually use handshakes instead of global safepoints depends on the JDK, collector, and implementation.

## 11. Why Can a Safepoint Arrive Slowly?

### 11.1 Thread Slow to Reach Poll

A thread running Java must reach a safepoint poll or an appropriate transition state. If the thread is delayed by the scheduler, running a special loop/native path, or in a code segment with long poll spacing, rendezvous time can increase.

### 11.2 Native/JNI Critical Operations

JNI critical regions or native code holding special states can impede certain VM operations. Check stack traces, JNI usage, and how long threads stay in native state.

### 11.3 Thread Count and Scheduling

Many threads do not mean pauses scale linearly, yet a large thread count increases coordination work and the probability of one thread being slow to reach a safepoint. Container CPU quotas, host oversubscription, and scheduler delays can also lengthen request-to-rendezvous time.

### 11.4 VM Operations and Cleanup

Sometimes the time for threads to reach the safepoint is short, yet the VM operation or cleanup at the safepoint is long. These two durations must be separated when reading logs.

## 12. Reading Safepoint Logs on HotSpot

### 12.1 Unified Logging

On JDK 9 and later, safepoint and GC logs can be enabled via Unified Logging:

```bash
java \
  -Xlog:safepoint*=debug,gc*=info:file=runtime-gc.log:time,uptime,level,tags \
  -jar app.jar
```

Tag names and detail levels can vary across builds. Check supported options with:

```bash
java -Xlog:help
```

Safepoint logs can show application running time between safepoints, reaching/synchronizing time, time at safepoint, VM operation type, and certain thread/cleanup details depending on log level.

### 12.2 How to Read

When seeing long pauses, categorize first:

| Symptom | Direction of investigation |
|---|---|
| High reaching/synchronizing time | Threads slow to reach poll, scheduling, native/JNI state, or thread count. |
| High at-safepoint time | VM operation, GC root scan, evacuation/cleanup, or runtime work at safepoint. |
| High GC pause but low safepoint sync | Focus on the GC phase at the safepoint. |
| Safepoint caused by non-GC VM operation | Identify operation type; do not blame every pause on GC. |
| Pause varies with CPU load | Check CPU quota, oversubscription, and scheduling delay. |

Do not take a single total pause duration line to conclude GC is slow. Correlate safepoint logs with GC logs, JFR, and thread states over the same time window.

## 13. Observing Stacks and Threads with Tools

### 13.1 Thread Dumps

On HotSpot, capture a thread dump with:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

Thread dumps show:

- Whether threads are `RUNNABLE`, `BLOCKED`, `WAITING`, or `TIMED_WAITING`.
- Java stack traces and displayed native frames.
- Monitors held or waited on by threads.
- States of thread pools, GC threads, and the VM thread at snapshot time.

A thread dump is a snapshot, not a continuous record. Taking multiple dumps spaced apart helps distinguish progressing threads from stuck threads.

### 13.2 JFR

Java Flight Recorder can record events related to GC pauses, safepoints/VM operations, thread states, CPU samples, and monitor contention depending on JDK/settings. Start a recording on a running process:

```bash
jcmd <pid> JFR.start name=runtime settings=profile duration=60s filename=runtime.jfr
```

Then view the event summary and metadata of the recording:

```bash
jfr summary runtime.jfr
jfr metadata runtime.jfr
```

Safepoint event names and fields can change by JDK version. Use the metadata of the recording itself to check available events; do not rely on a fixed event list across all runtimes.

### 13.3 StackWalker and JVMTI

`StackWalker` is a Java API for application code to inspect the current thread's stack under supported options. It is not an API to arbitrarily scan exact stacks/registers of all running threads.

JVMTI provides APIs for agents/debuggers/profilers to observe threads and stacks under the VM contract. Some operations have restrictions on thread state, ability to read local variables, or synchronization requirements. Tools must adhere to the API and not assume every local variable can be read at every moment.

### 13.4 Combining Evidence

| Tool | Appropriate question |
|---|---|
| Safepoint log | How long did threads take to reach safepoint and how long did the VM operation last? |
| GC log | Which GC phase did the pause belong to, and how did the heap change? |
| Thread dump | Which threads were running, waiting, blocked, or in native frames? |
| JFR | How did events unfold over time, and which stack traces were involved? |
| StackWalker/JVMTI | Under which API is a thread's or specific frame's stack being inspected? |

## 14. A Safepoint Is Not a Java Synchronization Action

A safepoint is an internal JVM protocol for thread coordination. A thread reaching a safepoint does not by itself establish a happens-before relationship for reads/writes of application Java variables.

For example, you cannot write code with a data race and rely on "GC occasionally pausing all threads" hoping another thread sees the new value. The JMM provides visibility/ordering only when the program uses proper synchronization actions such as `volatile`, monitors, thread start/join, locks, or concurrent APIs.

Safepoints also do not replace:

- `synchronized` or `Lock` to protect invariants.
- `volatile` or release/acquire to publish data.
- CAS/RMW for atomic updates.
- `wait/notify` or `Condition` for condition coordination.

Do not bring safepoints into application code reasoning as a programmer-controlled memory barrier.

## 15. Example Analysis of an Abnormal Pause

Suppose a service sees tail latency increase whenever the JVM executes a VM operation. The GC log shows high total pause time, yet time at safepoint is much shorter than time reaching safepoint.

Diagnostic workflow:

1. Enable safepoint logging and GC logging over the same representative load window.
2. Separate time to reach safepoint from VM operation execution time.
3. If reaching time is high, take thread dumps near the pause and look for threads running long Java/native code or delayed by the scheduler.
4. Check whether threads are in JNI critical regions or special native transitions.
5. Correlate JFR CPU samples, thread states, and container CPU throttling.
6. If at-safepoint time is high, inspect the VM operation type and corresponding GC phase; check root scanning, live set, object graph, and collector behavior.
7. Only change GC flags or heap after identifying which time component dominates.

The opposite case: reaching safepoint is very fast yet at-safepoint time is high. In that case, look for the cause inside the VM operation/GC phase; adding more polls or changing thread scheduling will not address work happening while all threads are already stopped.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A safepoint is part of GC. | A safepoint is a runtime coordination mechanism; GC is just one reason it is requested. |
| Every GC pauses the entire application for the entire time. | Concurrent collectors execute many phases while the application runs and pause only as needed by the algorithm. |
| Long-running native threads always block safepoints. | Native state can usually be treated as safe; JNI critical regions and special states require separate investigation. |
| Upon safepoint notification, all threads stop immediately. | The JVM must wait for threads to reach a poll or safe state. |
| OopMap is the same as StackMapTable. | OopMap describes references in compiled frames; StackMapTable serves bytecode verification. |
| Every local variable in source code is a GC root. | Only references still live at the observation point need identification; JIT can eliminate dead variables. |
| One compiled frame corresponds to one Java method. | Inlining can merge multiple logical methods into one physical frame; metadata enables reconstruction. |
| Thread dumps always require a global safepoint. | The runtime can use handshakes or other mechanisms; requirements depend on tool and implementation. |
| Safepoints create happens-before for application code. | Safepoints are not JMM synchronization actions. |
| Long pauses are definitely caused by the GC algorithm. | They can be due to threads taking long to reach safepoint, scheduling, or native/JNI state. |

## 17. Workflow for Reading Safepoint, GC, and Stack Relationships

1. Identify the VM operation causing the pause from the safepoint log.
2. Separate reaching/synchronizing time from at-safepoint time.
3. If reaching time is high, look for threads slow to reach polls, native/JNI states, and scheduling delays.
4. If at-safepoint time is high, identify the GC/runtime work running.
5. When understanding GC root scanning, remember the JVM must locate references in interpreter frames, compiled frames, registers, and native handles.
6. Distinguish compiled code's OopMap from class file's `StackMapTable`.
7. When stack traces have inlined methods, remember logical frames can be reconstructed from metadata rather than corresponding to separate physical frames.
8. Consider whether an operation needs a global safepoint or whether a thread-local handshake suffices.
9. Combine safepoint logs, GC logs, thread dumps, and JFR to build a timeline.
10. Do not use safepoints as an application synchronization mechanism; fix data races with appropriate JMM APIs.

## 18. Key Takeaways

- A safepoint is a coordinated state allowing the JVM to safely execute certain VM operations.
- A global safepoint requires relevant Java threads to reach a poll or safe state; the VM operation runs after rendezvous.
- Safepoint polls are managed by the JVM/compiler, typically placed at runtime-chosen points such as loop backedges and transition points.
- Time reaching safepoint differs from time at safepoint; these two intervals lead to different investigation directions.
- GC needs precise root scanning from stacks, registers, static fields, JNI handles, and related runtime structures.
- Interpreter frames have state following the JVM model; compiled frames need metadata like OopMaps to identify references in registers/stack slots.
- OopMap differs from `StackMapTable`: one serves runtime GC/stack walking, the other serves bytecode verification.
- Inlining can merge multiple logical Java methods into one compiled frame; metadata helps stack walking and deoptimization reconstruct state.
- Concurrent GC can still require short safepoints; a safepoint does not mean a full GC or that all GC work is stop-the-world.
- Native state can usually be treated as safe, yet JNI critical regions and special states can affect VM operations.
- Thread-local handshakes allow operations on a target thread without pausing all Java threads; JEP 312 introduced this mechanism in HotSpot from JDK 10.
- Safepoints are not Java synchronization actions and do not establish happens-before for application code.
- Use safepoint logs, GC logs, thread dumps, JFR, and stack inspection APIs to separate delays caused by rendezvous, VM operations, GC, or thread state.

When analyzing a GC pause or stack snapshot, ask two separate questions: how long did it take the JVM to bring threads to a safely observable state, and once that state was reached, how long did the VM operation take to finish? Then examine what metadata the JVM uses to locate references and reconstruct logical stacks. This separation prevents blaming all latency on GC while explaining the role of safepoints and handshakes in runtime management.
