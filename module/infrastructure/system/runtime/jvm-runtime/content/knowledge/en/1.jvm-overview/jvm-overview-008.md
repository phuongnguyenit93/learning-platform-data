# Prerequisites and Learning Sequence from Execution to Runtime Diagnostics

To understand the JVM and troubleshoot incidents while a Java application is running, you need to build knowledge in a connected sequence. First, you must understand how a Java program turns into bytecode and enters the JVM. Next is how the JVM loads classes, executes methods, optimizes code, and manages memory. Only then should you dive into threads, synchronization, and resource lifecycles. Once you grasp these mechanisms, you can read GC logs, thread dumps, heap dumps, and Java Flight Recorder (JFR) recordings to explain a runtime issue based on evidence.

This roadmap belongs to the **RUNTIME_JVM_RUNTIME** module: exploring JVM internals from class loading, bytecode execution, JIT, memory models, and GC through threading mechanisms and resource management. The goal is not to memorize dozens of JVM component names, but to understand how a program request flows through the runtime, how data and execution threads change, and how to pick the right tool to observe when actual behavior diverges from expectations.

After this lesson, you will be able to:

- Identify the Java, operating system, and program structure prerequisites needed before studying JVM internals.
- Explain the sequence from compilation, class loading, linking, and initialization to bytecode execution and JIT.
- Connect execution behavior with stacks, heap, native memory areas, and GC activity.
- Understand why the Java Memory Model, threading, and resource management matter for performance and stability.
- Choose GC logs, thread dumps, heap dumps, JFR, and diagnostic commands suited to each symptom.
- Build an investigation workflow grounded in hypotheses, observational data, and verification steps.

## 1. Start from a Running Java Program Model

Before studying internal JVM components, grasp the basic path of a program:

```mermaid
flowchart TD
    A[Java source code .java] --> B[javac compiler]
    B --> C[Bytecode in .class]
    C --> D[JVM starts and loads classes]
    D --> E[Class linking and initialization]
    E --> F[Bytecode execution]
    F --> G[Interpreter and JIT]
    G --> H[CPU, memory, and operating system]
    H --> I[Observe with logs, dumps, and JFR]
```

Java source code is normally compiled by `javac` into bytecode inside `.class` files. Bytecode is an intermediate format executable by a compatible JVM. When running an application, the JVM loads required classes, links and initializes them on demand, and then executes methods. Depending on the JVM and runtime state, bytecode may be interpreted or compiled into machine code. Throughout that process, the JVM uses memory, creates and coordinates threads, interacts with the operating system, and manages resources requested by the application.

This is a general model. Not all classes are loaded immediately when the process starts, and not all methods are JIT-compiled. Certain actions take place only when the application touches the corresponding class, method, or feature.

### Distinguishing JDK, JVM, and Java Applications

- **JVM (Java Virtual Machine):** the virtual machine that executes bytecode and provides runtime services such as memory management, class loading, execution, and thread support.
- **JDK (Java Development Kit):** the development toolkit containing the compiler and tools for building, running, observing, or diagnosing Java. A JDK distribution typically bundles a JVM.
- **Java application:** the program code and libraries loaded by the JVM for execution.

JRE is a term commonly used for the environment needed to run Java applications. Runtime packaging has changed across JDK releases; therefore, when working in a specific environment, check the distribution structure and version in use rather than assuming every machine has a separate JRE directory.

Basic commands to identify the environment:

```bash
java -version
javac -version
jcmd -l
```

`java -version` shows the runtime invoked from PATH; `javac -version` shows the compiler; `jcmd -l` lists JVM processes visible to the tool within current access permissions.

## 2. Foundational Prerequisites

You do not need to be a compiler or OS expert before learning the JVM. However, certain fundamentals help accurately interpret what you observe.

### 2.1. Java at the Language Level

Make sure you understand:

- Primitive types and reference types; whether a variable stores a value or an object reference.
- Classes, objects, interfaces, inheritance, method dispatch, and constructors.
- Variable scope and lifetimes of local variables, parameters, instance fields, and `static` fields.
- Exceptions, `try`/`catch`/`finally`, try-with-resources, and error control flow.
- Generics, lambdas, reflection, and annotations at the level of knowing how they affect compiled code or runtime behavior.
- Collections, iterators, streams, and common data structures to recognize allocation or reference-retention patterns.

For example, without distinguishing a reference variable from an object, it is easy to conclude mistakenly that when a method returns, the object it used vanishes as well. Without understanding exception propagation, it is hard to explain why multiple frames unwind when an exception propagates.

### 2.2. Compilation and Class File Structure

You should know the `javac` workflow, classpath/module path, packages, dependencies, and the basic structure of `.class` files. In particular, learn to recognize bytecode, method descriptors, the constant pool, the exception table, and method attributes.

You can start with:

```bash
javac Demo.java
javap -c -p Demo
javap -v Demo
```

`javap -c` prints bytecode; `-p` includes non-public members; `-v` displays additional metadata such as the constant pool and class file attributes. The initial goal is not to read an entire raw class file manually, but to map a Java construct to its corresponding bytecode.

### 2.3. Operating System Fundamentals

The JVM runs as an operating system process. Therefore, you need to understand these concepts:

- Processes and threads; running, waiting, blocked, and terminated states.
- Virtual memory, address space, stack, process-level heap, and native resources.
- CPU, context switches, CPU utilization, and the difference between CPU time and wait time.
- File descriptors/handles, sockets, files, process limits, and thread count limits.
- Environment variables, command-line arguments, signals, and user permissions when inspecting processes.

These concepts help distinguish GC-managed heap memory from native memory used by the JVM or native libraries, and explain why an application can fail to spawn new threads even when the heap still has capacity.

### 2.4. Command-Line Tools and Reading Metrics

You should be comfortable using a terminal, reading command exit codes, locating log files, filtering text, and recording incident timestamps. When reviewing metrics, distinguish bytes, KiB, MiB, and GiB; percentage utilization; instantaneous snapshots; and trends over time.

Do not compare two measurements captured at different times, loads, or configurations without noting those differences. A post-GC heap figure, a process RSS value, and total host memory are three distinct quantities.

## 3. Recommended Learning Sequence

The roadmap consists of seven stages. Each stage builds the foundation for the next and ends with a hands-on exercise to verify comprehension.

1. **Path from Java code to bytecode:** understand the compiler, class files, bytecode, and basic execution instructions.
2. **Class loading, linking, and initialization:** understand class loaders, class namespaces, verification, preparation, resolution, and initialization.
3. **Execution engine and JIT:** understand the interpreter, profiling, optimizing compilation, inlining, and deoptimization.
4. **Memory model and GC:** understand stacks, heap, native memory areas, object reachability, GC roots, and collectors.
5. **Threads, synchronization, and resources:** understand the Java Memory Model, monitors, executors, thread lifecycles, and closing resources.
6. **Reading diagnostic data:** practice with GC logs, thread dumps, heap dumps, and JFR.
7. **Hypothesis-driven incident investigation:** combine evidence sources, isolate root causes, and verify the impact of changes.

### Stage 1: From Java Code to Bytecode

**What to study:** how the compiler produces `.class` files; what bytecode is; operand stack and local variables; method invocation and return; exception table; constant pool.

**Questions to answer:** Which bytecode instructions does a Java expression compile into? How are arguments passed into a method? Where do return values go? How are exceptions represented and handled?

**Hands-on:** Write a class with instance methods, `static` methods, nested calls, arithmetic, and `try`/`catch`. Compile it and use `javap -c -v` to inspect `aload`, `iload`, `invokevirtual`, `invokestatic`, `ireturn`, `athrow`, and the exception table. Map bytecode back to each line of source code.

**Stage complete when:** you can read a short bytecode sequence and explain how data flows through the operand stack, local variables, and method invocations.

### Stage 2: Class Loading, Linking, and Initialization

**What to study:** class loading lifecycle; bootstrap, platform, and application class loaders in modern Java environments; delegation; class identity; linking consisting of verification, preparation, and resolution; initialization and initialization order.

**Questions to answer:** When is a class loaded? Why can two classes with the same name loaded by two different class loaders be two distinct types? When does a `static` block run? What issues do `ClassNotFoundException`, `NoClassDefFoundError`, `ClassCastException`, or `LinkageError` suggest?

**Hands-on:** Create two classes with `static` blocks printing messages on initialization; observe when those messages appear. Use `-Xlog:class+load=info` on HotSpot to watch class loading. If a dependency conflict occurs, identify which class loader loaded each class and inspect the classpath/module path.

**Stage complete when:** you distinguish class loading from class initialization, and can explain why class loading failures can surface at runtime rather than solely at compile time.

### Stage 3: Execution Engine and JIT

**What to study:** interpreter executing bytecode; JIT compiler compiling code deemed frequently executed; profiling and tiered compilation; inlining; speculative optimizations; deoptimization; code cache.

**Questions to answer:** Why can a method run faster after some time? Why do benchmark results shift after warm-up? Why can the JIT eliminate certain calls via inlining? When an optimization assumption stops holding, what does the runtime do to continue executing accurately?

**Hands-on:** Write a repeatable data-processing loop. Measure warm-up time separately from subsequent iterations. Use JFR or HotSpot logging options compatible with your JDK version to observe compilation activity. Compare results against a short un-warmed run.

**Stage complete when:** you no longer treat the timing of a first invocation as representative of steady-state performance, and can explain the roles of the interpreter, JIT, and warm-up.

### Stage 4: Memory Model and GC

**What to study:** JVM stack and stack frames; heap; object allocation; references and reachability; GC roots; young/old or regions depending on collector; metaspace; code cache; direct buffers and native memory; safepoints; collector goals and characteristics.

**Questions to answer:** How are objects allocated and how do they become unreachable? How does GC determine which objects can be reclaimed? Why can a process still consume heavy native memory while the heap has free space? What trade-offs do pause time, throughput, and footprint represent?

**Hands-on:** Write a program that allocates many short-lived objects alongside a structure retaining long-lived references. Enable GC logging, run with fixed input data, and record pre/post-GC heap, pause times, and collection frequency. Compare a collector supported in your JDK. Do not assume every JVM or collector partitions the heap identically.

**Stage complete when:** you distinguish heap occupancy from process memory, understand reachability, and can read the core metrics of a GC cycle.

### Stage 5: Threads, Synchronization, and Resource Management

**What to study:** platform threads and virtual threads (if supported by your JDK version); Java Memory Model; happens-before; `synchronized`, `volatile`, locks, and atomics; executors and thread pools; deadlocks, contention; interruption and cancellation; try-with-resources; lifecycles of sockets, files, buffers, and connections.

**Questions to answer:** Why can one thread observe stale data? What establishes a happens-before relationship? Why can growing thread counts exhaust system resources? Why might an object not be reclaimed by GC even after work finishes? When must `close()` be called?

**Hands-on:** Write a multithreaded program updating shared data, then fix it with proper synchronization. Create a reproducible deadlock or monitor-wait scenario to inspect in a thread dump. Create a task using files/sockets inside try-with-resources and verify the closing path when an exception occurs.

**Stage complete when:** you can explain the differences among data races, lock contention, and deadlocks, and identify who owns a resource and when it is released.

### Stage 6: Reading Diagnostic Tools

**What to study:** GC logs for garbage collection activity; thread dumps for thread states and stacks; heap dumps for objects and reference paths; JFR for runtime events and stack traces; `jcmd`, `jstack`, `jmap`, `jstat`, `jfr`, and Java Mission Control within supported versions.

**Questions to answer:** Which symptom requires which type of data? What can a snapshot prove and what can it not prove? How do you correlate events with stack traces and timestamps?

**Hands-on:** Run a sample application with a waiting thread, an object-retaining structure, and a repetitive allocation loop. Capture a thread dump, generate a heap dump when needed, enable GC logs, and record JFR. For each file, note the timestamp, PID, JDK version, configuration, and symptom under investigation.

**Stage complete when:** you can select the right tool for an investigative question and state the limitations of the collected data.

### Stage 7: Investigation and Verification

**What to study:** forming hypotheses from symptoms; establishing baseline metrics; reproducing or capturing data; before/after comparison; separating correlation from causation; checking for regressions after changes.

**Questions to answer:** (Proceed directly to practical scenarios as outlined below.)

**Hands-on:** Pick a scenario such as high CPU, prolonged GC pauses, steadily growing heap, inability to create threads, deadlock, or slow responses. Record symptoms and timestamps; collect relevant data; locate the involved call paths, objects, or threads; propose a small change; re-measure under comparable load.

**Stage complete when:** you can write a concise investigation report covering symptom, hypothesis, evidence, root cause, change, and verification results.

## 4. Choosing Tools by the Question to Answer

No single tool exposes the entire state of the JVM. Start with the question, then select the data that can answer it.

| Question or symptom | Data to inspect first | What to look for |
|---|---|---|
| Increasing GC pauses or overly frequent GC | GC log | GC frequency, event types, pause durations, pre/post-GC heap sizes, and trends over time. |
| A hung thread, lock wait, or deadlock | Thread dump | Thread states, stack traces, held/awaited monitors, and lock chains. |
| Steadily growing heap or suspected memory leak | Heap dump | Dominator tree, retained size, histogram, and reference paths from GC roots. |
| High CPU or a hot expensive call path | JFR or profiler | Execution samples, stack traces, allocations, lock contention, and time-series events. |
| Unable to create new threads | Thread dump, process info, and native memory | Thread count, stack size, OS limits, native memory, and thread creation errors. |
| Class loading or initialization failure | Class loading logs, stack traces, and classpath/module path config | Class loader, actual loaded class, class origin, and linking/initialization errors. |
| Objects living longer than expected | Heap dump and GC info | Reference paths keeping objects alive, collections holding elements, unreleased caches or listeners. |

### 4.1. GC Logs

GC logs let you inspect garbage collection events, pause times, memory usage before and after events, and details about the heap and collector. On modern HotSpot Java releases, enable unified logging with an option such as:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

Read the log as a sequence of events rather than focusing on a single line. Identify when the application began slowing down, correlate with GC pauses, and check whether post-GC heap trends upward. A single long pause is not enough to blame the collector; examine load, event type, heap sizing, and recurring patterns.

### 4.2. Thread Dumps

A thread dump is a point-in-time snapshot of thread stacks and states. For a running Java process, you can use:

```bash
jcmd <pid> Thread.print
```

or:

```bash
jstack <pid>
```

Look for threads in `BLOCKED`, `WAITING`, `TIMED_WAITING`, or long-running active states; read stack traces and monitor info. If you suspect a deadlock or hang, capture another dump after an interval to see if states progress. A `WAITING` thread is not automatically a bug: waiting for tasks in an executor or awaiting a condition can be normal behavior.

### 4.3. Heap Dumps

A heap dump records heap objects and reference relationships at capture time. Request a dump from the JVM with:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Then open the file in a heap analysis tool such as Eclipse Memory Analyzer (MAT) or a compatible viewer. Look for classes with high instance counts or large retained size, dominators, and reference paths from GC roots. An object with a small *shallow size* can still retain a large object graph; hence retained size is typically helpful when hunting memory retention causes.

Heap dumps focus on the heap. They are not allocation history logs, do not show every method invocation, and do not replace thread dumps. When investigating a leak, locate the reference path keeping objects alive and determine why that reference path persists.

### 4.4. Java Flight Recorder

JFR captures runtime events such as execution sampling, allocations, monitor contention, thread activity, and select GC events. Recording settings control which events are captured and at what granularity. Start a time-bounded profile recording with:

```bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=runtime-check.jfr
```

Open the `.jfr` file in Java Mission Control to filter events by time, thread, stack trace, and event type. JFR is effective when linking a symptom to call paths and timestamps. Execution sampling is statistical sampling; it does not record every exact instruction or every method call.

### 4.5. Supporting Tools

| Tool | Common purpose |
|---|---|
| `jcmd` | Sends diagnostic commands to a running JVM; usually a versatile starting point. |
| `jstack` | Captures thread dumps. |
| `jmap` | Performs select heap and heap dump operations; supported options depend on the JDK. |
| `jstat` | Periodically polls select GC and class loading statistics. |
| `jfr` | Inspects and processes JFR recording files from the command line. |
| Java Mission Control | Analyzes JFR files via a graphical interface. |
| Native Memory Tracking (NMT) | Tracks select native memory categories managed by HotSpot when appropriately enabled. |

Commands and options can change across JDK versions and JVM vendors. Before running in production environments, verify `jcmd <pid> help`, documentation for that exact version, and access permissions on the target process.

## 5. A Repeatable Runtime Investigation Workflow

A structured workflow prevents collecting lots of dumps without answering any questions.

```mermaid
flowchart TD
    A[Identify symptom] --> B[Determine timing and impact scope]
    B --> C[Form testable hypothesis]
    C --> D[Select appropriate tool and data]
    D --> E[Collect timestamped data]
    E --> F[Correlate stacks, objects, GC, and load]
    F --> G{Evidence supports hypothesis?}
    G -- No --> C
    G -- Yes --> H[Propose small change]
    H --> I[Re-measure under equivalent conditions]
    I --> J{Symptom improved?}
    J -- No --> C
    J -- Yes --> K[Document root cause and outcome]
```

Follow these steps:

1. **Describe symptoms with facts.** Record timestamps, affected endpoints or tasks, impact severity, app/JDK version, configuration, and current load.
2. **Separate hypotheses.** For example, slow response may stem from busy CPU, GC pauses, lock waits, slow I/O, or external dependencies. Do not assume all slowness is GC.
3. **Select matching data.** High CPU usually requires JFR/profiler; lock waits require thread dumps; growing heap requires heap dumps; GC pauses require GC logs. Multiple sources may be needed when hypotheses overlap.
4. **Attach timestamps and context.** Record PID, hostname/environment, time, time zone, JDK version, JVM arguments, and load. If clocks are out of sync, note the skew.
5. **Look for confirming or refuting evidence.** A sound hypothesis predicts what will show up in the data. If data disagrees, revise the hypothesis rather than stretching interpretations to defend an initial guess.
6. **Change one factor under control.** When possible, change one variable at a time so you know where the effect came from.
7. **Re-measure and document results.** Use equivalent load and measurement methodology; compare before/after metrics, check for side effects, and archive the evidence.

A concise investigation report should include: symptom, scope, hypothesis, collected data, key evidence, root cause, change made, verification outcome, and remaining uncertainties.

## 6. Comprehensive Hands-On Lab

You can use a small application to connect the learning stages into a single exercise. The app exhibits three behaviors: creating many short-lived objects, retaining a long-lived set of objects, and running a concurrent task capable of waiting on a lock. Each behavior creates a distinct runtime signature for you to observe.

### Part A: Observing the Execution Path

1. Write methods that generate data, process data, and return results.
2. Compile with `javac` and read bytecode using `javap -c -v`.
3. Highlight method invocation instructions, return instructions, local variable operations, and operand stack operations.
4. Observe class loading via HotSpot unified logging if supported in your environment.

Expected output: a short diagram from source code to bytecode and the runtime points to observe.

### Part B: Observing Memory and GC

1. Run the program with fixed-size input data.
2. Enable GC logging and record collector configuration, initial/max heap, and execution time.
3. Increase short-lived allocations and compare GC frequency and pauses.
4. Retain references to a group of objects and observe post-GC heap.

Expected output: an explanation of the difference between high short-lived allocation rates and long-lived object retention. Do not conclude a memory leak just from heap rising briefly; inspect trends across multiple GC cycles and reference paths.

### Part C: Observing Threads and Resources

1. Create a task with multiple threads accessing a shared resource.
2. Create a reproducible monitor wait scenario.
3. Capture two thread dumps at different points in time.
4. Inspect stack traces, thread states, and involved monitors.
5. Use try-with-resources for closeable resources and verify the closing path when tasks finish or throw exceptions.

Expected output: identification of which threads are running, waiting, or blocked, and an explanation of which component owns each resource and when it is released.

### Part D: Combining JFR and Writing Conclusions

1. Record JFR during a run with steady load.
2. Inspect relevant execution samples, allocations, and monitor contention events.
3. Relate stack traces inside events to methods and behaviors observed in earlier parts.
4. Write a report stating initial hypotheses, confirming/refuting evidence, and next verification steps.

Expected output: a testable conclusion, not vague remarks like "lots of GC" or "looks locked."

## 7. Common Pitfalls When Learning and Diagnosing

| Pitfall | Better approach |
|---|---|
| Studying JVM components as isolated topics. | Trace a single execution from class loading through bytecode, JIT, memory, and observability tools. |
| Assuming every method gets JIT-compiled. | Distinguish interpreter, compilation tiers, and optimization status over runtime duration. |
| Assuming heap is the entire memory of a Java process. | Also inspect thread stacks, metaspace, code cache, direct buffers, and native memory. |
| Assuming GC logs explain every memory issue. | Combine heap dumps, reference graphs, and native memory metrics based on your hypothesis. |
| Assuming a waiting thread is always a bug. | Inspect stack traces, wait conditions, wait durations, and states across multiple points in time. |
| Assuming a heap dump shows allocation history. | Use JFR or a profiler with appropriate allocation settings when time-series data is needed. |
| Changing multiple JVM parameters at once. | Record a baseline, change one factor at a time, and measure under equivalent load. |
| Reading results without recording JDK version and config. | Record vendor, version, collector, heap settings, flags, and environment. |
| Concluding from a single snapshot. | Combine time series, multiple dumps or events, and application-level indicators. |

## 8. Using Documentation and Specifications for Deep Study

When moving from concepts to details, separate three kinds of information:

1. **Specified semantics:** Java and JVM behaviors a program can rely on, such as bytecode rules, class loading, or the Java Memory Model.
2. **Implementation details:** how a concrete JVM organizes the heap, selects collectors, compiles code, or writes logs. HotSpot is common but does not represent every JVM.
3. **Environmental observations:** data from your actual running application, JDK, operating system, container, and configuration.

When a detail is version-dependent, note the JDK version before consulting documentation. The JVM Specification and Java Language Specification are suited for foundational rules; JDK vendor documentation is suited for concrete flags, collectors, and tools. Measurements in your own environment form the basis for evaluating that application's performance and incidents.

## 9. Readiness Self-Assessment

You are ready to move from learning concepts to runtime investigation when you can answer these questions without guessing:

- Can I explain the path from `.java` to bytecode and how a method is executed?
- Can I distinguish class loading, linking, and initialization?
- Can I describe why both the interpreter and JIT participate in execution?
- Can I distinguish JVM stack, heap, and native memory?
- Can I explain reachability, GC roots, and why an object remains alive?
- Can I explain a synchronization issue using happens-before, monitors, or thread states?
- Can I choose GC logs, thread dumps, heap dumps, or JFR based on symptoms?
- Can I state the limitations of the data I am using and propose how to verify a conclusion?

If you cannot answer a question yet, revisit the corresponding stage and redo the hands-on exercise. You do not need to learn every collector detail or every JVM flag before diagnosing simple issues. Expand your knowledge driven by real questions and verify every conclusion with data.

## Conclusion

An effective learning order starts from how Java is compiled and executed, passes through class loading, execution engine, JIT, memory, GC, threads, and resource management, and then moves into reading diagnostic data. Each stage should pair with a hands-on exercise and a testable question. Once you understand how these mechanisms connect, you will know whether to inspect GC logs, thread dumps, heap dumps, or JFR, recognize the boundaries of each source, and build evidence-based runtime conclusions.
