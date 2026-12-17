# Safepoint Polling in Interpreted Code and Compiled Code

The JVM needs to bring Java threads to states where the runtime can safely inspect and manipulate them. For example, certain garbage collection phases, deoptimization, class redefinition, or runtime management operations need to know exactly where a thread is executing and which object references are still alive. The coordination mechanism for threads to reach that state is called a **safepoint**.

A safepoint does not mean the JVM stops a thread at an arbitrary instruction. The runtime and compiler define checkpoints at which a thread's state can be fully described. **Safepoint polling** is how a thread checks whether the JVM is requesting it to join a safepoint.

How polling works depends on the execution path:

- **Interpreter:** the bytecode dispatch path has checkpoints for safepoint state; the interpreter can transfer the thread into the runtime to participate in the rendezvous.
- **Compiled code:** the compiler inserts polls at safe positions, especially loop backedges and appropriate transition points. Machine code checks the poll state before continuing.

The key point is that both the interpreter and compiled code must cooperate with the runtime. They have different frame representations and checking mechanisms, yet both serve the goal of letting the JVM know the thread is in a state where it can safely pause.

## 1. What Problem Does a Safepoint Solve?

A Java thread might be executing bytecode, running JIT machine code, waiting on a monitor, performing I/O, or calling a native method. The JVM cannot arbitrarily pause a thread at any location and assume stack state and object references can be interpreted accurately.

For certain runtime activities, the JVM needs to:

- Identify threads' stack frames and program counters.
- Locate object references in stacks, registers, and frames.
- Ensure no Java thread continues modifying heap structure during a phase requiring consistent state.
- Perform VM work requiring coordination across all or a group of threads.

A safepoint is a coordinated state in which the relevant Java threads have stopped at positions recognized as safe by the JVM, or are in a runtime state that the JVM can handle according to the corresponding rules.

A typical example is a GC stop-the-world phase. When scanning and updating object references, the collector needs a consistent view of roots and the heap. The JVM asks Java threads to proceed to a safepoint, then executes the phase of work requiring application pause.

### 1.1. Safepoints Are Not Always GC

Safepoints can be used for many runtime activities:

| Activity | Why it may need a safepoint |
|---|---|
| Stop-the-world GC phase | Needs consistent heap and root state |
| Deoptimization | Needs to transition running frames to interpreter representation or a lower tier |
| Certain class redefinition/retransformation operations | Needs to coordinate execution state of threads |
| Certain VM operations | Needs to apply runtime changes in a controlled state |
| Certain JVM inspection or management operations | Needs a snapshot or synchronized state as required by the operation |

Not every GC phase pauses the whole application, and not every runtime operation requires a global safepoint. Details depend on the collector, JDK, and VM operation type.

## 2. What Is Safepoint Polling?

A **safepoint poll** is a point where a thread checks whether a safepoint request is pending. If there is no request, the thread continues execution. If there is a request, the thread enters the JVM handling path, updates thread state, and waits or coordinates according to the protocol.

~~~mermaid
flowchart TD
    A["Thread executing Java"] --> B["Reach safepoint poll"]
    B --> C{"Safepoint request pending?"}
    C -- "No" --> D["Continue bytecode / machine code"]
    D --> B
    C -- "Yes" --> E["Enter runtime safepoint path"]
    E --> F["Publish state and root information"]
    F --> G["Wait for VM operation to complete"]
    G --> H["Resume Java execution"]
~~~

A poll is not an API call that developers must manually insert into every loop. The JVM and compiler manage poll sites per implementation. Ordinary Java applications do not need to call a "check safepoint" method in source code.

### 2.1. Polling Must Be Cheap When There Is No Request

Safepoint polls occur frequently in a program, especially in hot loops. If every poll had to invoke a heavy runtime function, the cost would noticeably affect throughput.

Therefore, the fast path is designed to check quickly when there is no safepoint request. Only when there is a request does the thread enter the slow path to coordinate with the VM.

Instruction details, memory loads, branches, traps, or polling state depend on the JVM implementation and CPU architecture. What matters at the JMM/runtime level is that a poll checks for a request at a safe location, not that every poll leads to pausing the thread.

## 3. Polling in Interpreted Code (Interpreter)

The interpreter executes bytecode via a dispatch loop: reading an opcode, handling the opcode, and moving to the next bytecode or jumping elsewhere.

The interpreter dispatch path can check the safepoint state at checkpoints defined by the JVM. When a request is present, the interpreter transitions to the runtime path so the thread joins the safepoint. Because the interpreter already manages frames and bytecode state, the JVM can determine the execution position and local/reference slots from interpreter metadata.

~~~mermaid
flowchart TD
    A["Interpreter dispatch"] --> B["Read and execute bytecode"]
    B --> C["Dispatch to next bytecode"]
    C --> D{"Safepoint state needs handling?"}
    D -- "No" --> A
    D -- "Yes" --> E["Interpreter safepoint check"]
    E --> F["Runtime updates thread state"]
    F --> G["Wait for VM operation if needed"]
    G --> A
~~~

The diagram illustrates the idea, not the exact templates or instructions of every interpreter. Check positions and frequencies depend on the JVM, version, and implementation.

### 3.1. Why Can the Interpreter Join a Safepoint?

The interpreter controls transitions from one bytecode to the next. The runtime can use dispatch/transition points to check requests without having to analyze optimized machine code as with compiled code.

When a thread joins a safepoint, the JVM needs to know:

- The current bytecode index or execution position.
- Active frames and local variables.
- Which slots hold object references.
- Operand stack and state needed to resume after the safepoint.

The interpreter has frame metadata following the JVM model, so describing state can rely on frame structure and bytecode information.

### 3.2. A Long Interpreter Loop

Example:

~~~java
static long sum(int[] values) {
    long total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

When the method is not yet compiled, the interpreter executes the loop's bytecode. Dispatch points allow the runtime to check safepoint requests during execution. If GC or a VM operation requests a safepoint, the thread has an opportunity to join within the interpreter execution path.

Once the method becomes hot and is compiled, checking is handled by compiled code and compiler-generated poll sites.

## 4. Polling in Compiled Code

The JIT compiler translates bytecode into machine code. Machine code runs directly on the CPU and no longer passes through the interpreter's bytecode dispatch loop. Consequently, the compiler must ensure compiled code also contains points where the thread can check for safepoint requests.

HotSpot typically places safepoint polls at locations determined to be safe. One important location is the **loop backedge** — the branch returning to the top of a loop. In addition, the compiler and runtime may use checkpoints at method entries, returns, or appropriate transition/call sites depending on code kind and version.

Do not assume every method has the exact same set of poll sites or that a poll appears every N instructions. The compiler chooses locations based on control flow structure, runtime requirements, and the ability to describe state at that point.

~~~mermaid
flowchart TD
    A["Compiled method entry"] --> B["Execute machine code"]
    B --> C{"At safepoint poll site?"}
    C -- "No" --> B
    C -- "Yes" --> D["Read polling state"]
    D --> E{"Request pending?"}
    E -- "No" --> B
    E -- "Yes" --> F["Safepoint slow path"]
    F --> G["Publish compiled frame state"]
    G --> H["Wait for VM operation"]
    H --> B
~~~

### 4.1. Loop Backedge Is an Important Poll Point

A method may be called once while its loop runs for a very long time:

~~~java
static long calculate(long limit) {
    long result = 0;
    for (long i = 0; i < limit; i++) {
        result += transform(i);
    }
    return result;
}
~~~

When the JIT compiles the method, the compiler needs to ensure long loops do not let a thread evade safepoints indefinitely. A poll at the loop backedge lets the thread check requests each time control flow loops back.

This is also why a hot loop can undergo OSR (On-Stack Replacement) and continue running in compiled code while still needing safepoint polls. OSR does not remove the obligation to cooperate with safepoints.

### 4.2. Not Every Iteration Has the Same Fixed Cost

A poll at the backedge does not mean a Java method call or a syscall is made on every iteration. On the fast path, the poll is typically a very small check operation. When there is no request, the thread continues running. Only when there is a request does the slow path perform synchronization work.

Actual poll cost depends on:

- Number of poll sites and how often they are traversed.
- How the JVM implements polling on the CPU.
- Branch prediction and cache behavior.
- Compiler optimization level.
- Whether the workload frequently requests safepoints.

Do not infer overhead solely from loop counts in source code; measure with benchmarks and profilers in the target environment.

## 5. Polling Page and HotSpot's Checking Mechanism

A common implementation in HotSpot uses a **polling page** or polling state that compiled code can check via a load operation at the poll site.

Conceptually:

1. When there is no safepoint request, the poll site reads a memory region in normal state and continues.
2. When the VM requests a safepoint, the runtime changes the poll state so threads will detect the request upon reaching a poll.
3. On configurations using a protected polling page, the VM can change page access permissions so a load at the poll site triggers a controlled page fault.
4. A trap/handler transfers the thread to the safepoint slow path.
5. After the VM operation completes, the poll state is restored and the thread resumes.

~~~mermaid
flowchart TD
    A["Compiled code performs poll load"] --> B{"Polling page/state normal?"}
    B -- "Yes" --> C["Continue machine code"]
    B -- "No / page protected" --> D["Trap or poll slow path"]
    D --> E["Thread joins safepoint"]
    E --> F["VM operation completes"]
    F --> G["Restore poll state"]
    G --> C
~~~

This model illustrates the polling-page mechanism. Different HotSpot builds and architectures may use different checks or polling addresses; do not assume a single implementation across all JVMs.

### 5.1. Why Use a Polling Page?

A polling page keeps the fast path in machine code relatively small. When there is no safepoint request, the load/check can proceed quickly. When there is a request, the VM can make the poll detect the condition requiring handling through memory mechanisms or traps.

The benefit of this design is avoiding inserting a heavy runtime call at every poll. The cost is that the JVM must manage page state, handlers, and thread state transition rules compatible with the OS/CPU.

### 5.2. The Polling Page Is Not Part of the Heap

The polling page is a runtime/OS detail serving the checking mechanism. It is not a Java object, does not belong to the application object graph, and is not counted as an object in a heap dump.

When analyzing the heap, do not look for the polling page as an object holding references. When analyzing safepoints, examine logs and runtime events rather than inferring from a heap histogram.

## 6. Stack Maps and Safe Stopping Capability in Compiled Code

A compiled method may hold object references in registers, stack slots, or locations optimized by the compiler. For GC and the runtime to operate safely, the JVM needs to know at a safepoint:

- Where the program counter is within the compiled method.
- Which registers/stack slots hold object references.
- Which frames are active and the caller/callee relationship.
- How frames can be deoptimized back to interpreter state if needed.

The compiler generates metadata such as **oop maps** and debug/deoptimization information corresponding to safepoints. An oop map indicates the locations of object references GC needs to examine at a specific point.

This explains why the compiler cannot place a poll at an arbitrary position between any two machine instructions. The poll site must be compatible with metadata and the ability to describe the frame.

### 6.1. Interpreter Frame and Compiled Frame

| Aspect | Interpreter | Compiled code |
|---|---|---|
| Execution unit | Bytecode dispatch | Machine instruction |
| Frame state | Interpreter frame and bytecode state | Compiled frame, register/stack state |
| Reference description | Local/operand slots and interpreter metadata | Oop maps at safepoints |
| Polling | Interpreter dispatch/transition checkpoints | Compiler-generated poll sites |
| State transition | Goes through interpreter/runtime path | May enter poll slow path; sometimes requires deoptimization |

The two execution paths have different representations, yet both must provide enough information for the runtime to handle stacks and object references.

## 7. Safepoint Poll and Thread State

When the VM requests a global safepoint, Java threads must reach a state accepted by the runtime. A thread executing interpreted or compiled Java code can check the request at a poll site and join.

Threads in other states follow separate rules:

- A thread waiting on a monitor or parked may already not be executing Java code and is handled by the runtime according to its state.
- A thread in native code may be considered safe for certain VM operations if the runtime can handle roots and transitions properly.
- When a thread transitions from native back to Java, it must undergo required checks/transitions before resuming Java code execution.
- Certain JNI critical regions or special native operations may restrict stopping ability and affect time to reach safepoint.

Do not conclude that every thread must run to the exact same poll instruction. Safepoint synchronization accounts for thread state and JVM protocols.

## 8. Safepoint Polling Differs from Thread-Local Handshake

Safepoints and handshakes are related but not synonymous:

- **Global safepoint:** the JVM coordinates relevant Java threads to reach a safe state together for a VM operation requiring global scope.
- **Thread-local handshake:** the JVM requests an operation on a specific thread without necessarily pausing all Java threads.

Thread-local handshakes can leverage thread polling/transition mechanisms to execute an operation when the thread reaches an appropriate point. This helps some runtime tasks avoid requiring a global safepoint.

| Characteristic | Global safepoint | Thread-local handshake |
|---|---|---|
| Scope | Many or all relevant Java threads | One target thread |
| Goal | VM operation requiring broad synchronized state | Runtime operation needing coordination only with a specific thread |
| Application impact | Can create an application-wide pause | Usually avoids a global pause, though the target thread still needs to coordinate |
| Participation mechanism | Threads reach safepoint or an accepted state | Target thread handles handshake at an appropriate poll/transition |

Not every handshake requires the same polling method as a global safepoint; details depend on HotSpot and the JDK. Read the right event/log types rather than calling every thread stop "Stop-The-World."

## 9. What Happens When a Safepoint Is Requested?

A global safepoint cycle can be described in steps:

1. The VM thread or runtime initiates a VM operation requiring a safepoint.
2. The runtime broadcasts the signal/request via the safepoint mechanism.
3. Running Java threads continue to a poll site or appropriate transition.
4. Each thread processes the request, publishes state, and waits.
5. Once required threads are safe, the VM operation performs its work.
6. The JVM ends the safepoint and releases the threads.
7. Threads resume Java execution.

~~~mermaid
sequenceDiagram
    participant VM as VM thread
    participant T1 as Java thread 1
    participant T2 as Java thread 2
    participant T3 as Java thread 3
    VM->>T1: Request safepoint
    VM->>T2: Request safepoint
    VM->>T3: Request safepoint
    T1->>T1: Reach poll site, join
    T2->>T2: Reach poll site, join
    T3->>T3: Reach safe transition/state
    Note over VM,T3: VM waits for required threads
    VM->>VM: Execute VM operation
    VM-->>T1: End safepoint
    VM-->>T2: End safepoint
    VM-->>T3: End safepoint
~~~

The diagram does not represent real-time durations or a fixed ordering between threads. One thread may reach the safepoint quickly while another takes much longer.

## 10. Safepoint Latency and Application Pause Duration

When reading GC/safepoint logs, distinguish:

- **Time to safepoint (TTSP):** time from when the safepoint request begins until required threads have reached a safe state.
- **Time at safepoint:** duration the VM holds threads at the safepoint to execute the operation and related work.
- **Total pause:** duration the application is stopped or affected as reported by the log; exact definition depends on the log/operation.

If TTSP is high, the issue may lie in one or a few threads taking a long time to reach a poll or transition to a safe state. If time-at-safepoint is high, the work performed while paused may dominate the time.

Example:

~~~text
Safepoint "Cleanup" 120.0 ms
  Reaching safepoint: 95.0 ms
  At safepoint:       25.0 ms
~~~

This is an illustrative log, not a fixed standard output. In this example, most of the time is spent waiting for threads to reach the safepoint. Optimizing only GC work inside the safepoint will not address the cause of high TTSP.

### 10.1. How Does Dense vs. Sparse Poll Site Placement Affect Timing?

If a loop has a poll at the backedge, the thread can check requests at loop cadence. A long stretch of code without corresponding poll sites can make request response time depend on the next checkpoint or runtime transition.

However, you cannot look at source code and count lines to deduce TTSP. The JIT can unroll loops, vectorize, inline methods, or create different control flow. The compiler must ensure required polls and metadata according to JVM implementation rules.

### 10.2. Poll Overhead and Safepoint Pause Are Two Different Things

- Poll overhead is the fast-path cost incurred when a thread checks for a request without needing to pause.
- Safepoint synchronization time is how long the VM waits for threads to reach a safe state.
- Time-at-safepoint is how long the VM operation executes while the application is at the safepoint.

An application having many poll sites does not mean it has many pauses. When there is no request, a poll typically performs only a fast-path check.

## 11. Long Loops, Native Code, and Cases Requiring Attention

### 11.1. Long-Running Java Loops

Long compiled loops typically have a safepoint poll at the backedge so threads are not kept in Java code indefinitely without checking requests. If a loop has multiple branches or complex optimizations, exact poll placement is decided by the compiler.

Do not manually add `Thread.sleep()` or `yield()` just to "give GC a chance to run." Those APIs do not replace safepoint polling and can alter application semantics/performance.

### 11.2. Long-Running Native Methods

When a Java thread executes a native method, the runtime needs to know the thread is in native state and manage JNI references according to rules. An ordinary native call does not necessarily block a global safepoint, though situations such as JNI critical sections or native code violating the protocol can cause delays or restrict certain activities.

If native code runs very long, examine JNI transitions, critical regions, and how the native library manages threads. Safepoint polls in compiled Java code cannot be arbitrarily inserted into C/C++ loops.

### 11.3. JNI Critical Sections

APIs like `GetPrimitiveArrayCritical` may require a critical region in which the JVM is restricted from certain operations related to moving or accessing arrays. Holding a critical section too long can affect GC or runtime coordination. Release properly and keep critical regions short per the JNI contract.

## 12. Observing Safepoints with Unified Logging

On HotSpot supporting unified logging, safepoint logs can be enabled:

~~~bash
java -Xlog:safepoint=info -jar app.jar
~~~

For more detail, you can try debug level on supported JDKs:

~~~bash
java -Xlog:safepoint*=debug -jar app.jar
~~~

Specific tags and log levels may differ by version. Check JVM help:

~~~bash
java -Xlog:help
~~~

To log GC with timing and safepoints:

~~~bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags -jar app.jar
~~~

When analyzing:

1. Find when the VM initiated the safepoint request.
2. Read reaching/synchronization time to see how long thread rendezvous took.
3. Read time-at-safepoint to see how long the VM operation lasted.
4. Correlate with GC phases, allocation spikes, deoptimization, or other runtime activities.
5. Compare multiple occurrences; do not conclude from a single event.

Log formats can vary between JDKs. Do not hard-code regex parsing without verifying the runtime version and actual format.

## 13. Using JFR to Analyze Pauses and Thread Behavior

Java Flight Recorder can record events related to safepoints, GC, threads, compilation, and runtime. Event names and detail levels depend on the JDK and recording configuration.

Capture a recording with `jcmd`:

~~~bash
jcmd <pid> JFR.start name=safepoint-observation settings=profile duration=120s filename=safepoint.jfr
~~~

Then view the summary:

~~~bash
jfr summary safepoint.jfr
~~~

Open the file in Java Mission Control to correlate:

- Safepoint begin/end or state synchronization events if present in the recording.
- GC pauses and GC phases.
- Thread execution samples and thread states.
- Monitor contention or thread parking.
- Compilation and deoptimization activity.

JFR helps identify timing and correlations, though it does not always record every poll instruction or every fast-path poll. Inspecting poll placement in compiled code requires appropriate compiler/JIT tooling.

## 14. How Do Thread Dumps Help When Safepoints Are Slow?

A thread dump is a snapshot of thread stacks at the moment it is taken. It does not display every poll site and does not directly prove a thread is "stuck at a safepoint poll," but it can help identify:

- Threads running long Java code.
- Threads in native methods.
- Threads in BLOCKED, WAITING, or TIMED_WAITING state.
- Stack traces of workers processing unusual tasks.
- Thread pools with many workers blocked on the same dependency.

Capture a thread dump on HotSpot:

~~~bash
jcmd <pid> Thread.print
~~~

Or:

~~~bash
jstack <pid>
~~~

If TTSP is high, collect multiple thread dumps while the issue occurs and correlate them with safepoint logs/JFR. A single dump may miss a thread that reached a poll right after the snapshot was taken.

## 15. Inspecting Runtime Activity with jcmd

Useful commands:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> Thread.print
~~~

To see commands supported by a specific JVM:

~~~bash
jcmd <pid> help
~~~

`jcmd` does not provide a universal command to list every poll site in compiled code. It helps retrieve related state and logs; analyzing poll placement requires compiler logs, disassembly, or specialized tools.

## 16. Experiment: Interpreter and Compiled Loops

You can observe the difference between the interpreter and compiled code in a test environment:

~~~java
public class SafepointLoopDemo {
    static volatile long sink;

    static long work(long limit) {
        long result = 0;
        for (long i = 0; i < limit; i++) {
            result += (i * 31) ^ (i >>> 2);
        }
        return result;
    }

    public static void main(String[] args) {
        long result = work(1_000_000_000L);
        sink = result;
        System.out.println(sink);
    }
}
~~~

The experiment can be run in two configurations:

- Interpreter-only or restricted JIT in the test process.
- Default HotSpot configuration with tiered compilation.

Example diagnostic option:

~~~bash
java -Xint SafepointLoopDemo
~~~

`-Xint` forces interpreter mode on HotSpot, which significantly alters performance and is not representative of production. Do not compare absolute timings between the two modes to infer polling overhead; the goal is to observe execution paths and logs.

To observe compilation:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation SafepointLoopDemo
~~~

To observe safepoints:

~~~bash
java -Xlog:safepoint=debug SafepointLoopDemo
~~~

Results depend on the JDK, loop duration, CPU, and compilation policy. A sufficiently long workload may be needed for the method to become hot. This experiment illustrates interpreter/compiled execution and logs; it does not directly measure the exact number of poll instructions.

## 17. Reading Safepoint Logs: Interpretation Example

Suppose a hypothetical log shows:

~~~text
[info][safepoint] Safepoint "G1CollectFull", Reaching safepoint: 18.4 ms, At safepoint: 42.7 ms
~~~

How to read it:

- The VM requested a safepoint for the logged operation name.
- Reaching safepoint took 18.4 ms: thread rendezvous time.
- At safepoint took 42.7 ms: duration of the operation/related work during the pause.

If reaching time spikes in some occurrences, look for threads arriving late at safepoints or unusual transition/native paths. If at-safepoint time is high, analyze the corresponding operation, such as GC work, cleanup, or deoptimization.

Operation names and log line formats are not fixed. Interpret according to the actual output of your running JDK.

## 18. Common Causes of Increased Time-to-Safepoint

Some directions to investigate:

| Symptom | Possibility to check |
|---|---|
| A Java thread running a long loop or CPU-bound workload | Poll sites and compiler-generated loop path; verify via logs/profile |
| Thread in a native method for a long time | JNI transition, native library, and thread state |
| Prolonged JNI critical section | Hold duration of the critical region and release protocol |
| Thread pool with workers stuck in native/I/O | Thread states, downstream services, and timeouts |
| Compilation/deoptimization at the same timestamp | Compiler activity and runtime transitions |
| TTSP high only during a specific workload | Input path, loop shape, branch behavior, and thread count |

These are investigative hypotheses, not guaranteed causes. Do not modify code by adding sleep/yield or disabling JIT before gathering evidence.

## 19. Optimizing When Safepoint Polling or Rendezvous Causes Issues

First determine which time component is high:

- Poll fast-path overhead per operation?
- Time-to-safepoint due to a late-arriving thread?
- Time-at-safepoint due to a prolonged VM operation?

Different remediation paths:

### If TTSP Is High

- Identify threads arriving late at the safepoint using logs/JFR/thread dumps.
- Inspect native methods, JNI critical regions, and thread states.
- Split or bound long CPU-bound workloads if proven to cause the issue.
- Check JDK version and relevant JVM bugfixes if matching evidence exists.

### If Time-at-Safepoint Is High

- Identify the specific VM operation.
- If GC-related, examine collector, live set, allocation rate, and heap configuration.
- If related to class unloading or deoptimization, analyze the corresponding activity.

### If Poll Overhead Is Significant

- Measure on a representative workload and target CPU.
- Use profilers/assembly tooling if poll instructions must be inspected.
- Compare JDKs or controlled configurations.
- Do not attempt to strip safepoint polls or alter JVM internals in application code.

Safepoint polls are part of the runtime contract so GC and VM operations function correctly. Disabling or weakening this mechanism is not a safe application optimization.

## 20. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A safepoint is a fixed instruction in Java source | It is a runtime state; poll sites are managed by the interpreter/compiler/runtime. |
| The JVM stops threads at any instruction | Threads must reach a safe point or an accepted runtime state. |
| Interpreter and compiled code poll identically | The interpreter checks via dispatch/transition; compiled code uses compiler-generated poll sites. |
| Every bytecode instruction must call a safepoint function | The fast-path poll is integrated into execution paths; it is not a heavy runtime call per instruction. |
| Every loop iteration performs a syscall | A poll is typically a fast check; the slow path runs only when there is a request. |
| A hot loop cannot be stopped while running | Compiled loops have safepoint polls, especially at backedges. |
| The polling page is an object on the Java heap | It is a runtime/OS detail, not an object in the heap graph. |
| Safepoints and handshakes are the same | Global safepoints have broad scope; handshakes can target a single thread. |
| Thread dumps show every poll site completely | Thread dumps are stack/state snapshots, not disassembly. |
| TTSP and time-at-safepoint are the same duration | TTSP is rendezvous wait time; at-safepoint is VM operation time once threads are safe. |
| Adding `Thread.sleep()` makes JVM safepoints faster | Sleep does not replace the poll protocol and can change application behavior. |
| Disabling JIT solves safepoint latency | It can alter workload behavior and slow down the application; diagnose the specific cause instead. |

## Key Takeaways

Safepoint polling allows the JVM to ask threads executing Java code to enter a safe state. The interpreter checks requests in its bytecode dispatch/transition path; compiled code relies on compiler-generated poll sites, among which loop backedges are a key location. When there is no request, polling typically takes a cheap fast path; when there is a request, the thread enters the slow path, publishes its state, and coordinates with the VM.

Compiled code requires metadata such as oop maps so the runtime can locate object references in frames and registers at a safepoint. Polling pages are a common implementation technique in HotSpot, though details depend on the JDK and architecture. Distinguish global safepoints from thread-local handshakes, time-to-safepoint from time-at-safepoint, and use unified safepoint logging, JFR, and thread dumps to gather evidence. Do not infer poll placement or pause causes solely from source code shape.
