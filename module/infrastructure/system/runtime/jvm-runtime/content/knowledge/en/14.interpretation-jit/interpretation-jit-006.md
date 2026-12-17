# Compilation Queues, Compiler Threads, and CPU Contention

The JVM typically begins executing bytecode using the interpreter. When a method or loop is called frequently enough, the runtime can request the JIT compiler to compile it into machine code for acceleration. Compilation generally runs concurrently with the application: the JVM places compile tasks into internal queues, and compiler threads dequeue and process them.

This mechanism creates a trade-off. If compilers process tasks faster than tasks are generated, queues stay short and hot methods receive optimized code early. If tasks arrive faster than processing capacity, queue backlog grows; the application continues running in the interpreter or lower tiers longer. Conversely, adding compiler threads can shorten compilation wait times, yet it also causes compilers to compete for CPU with request-serving threads.

Accurate investigation requires looking simultaneously at three factors: **compilation demand**, **compiler thread processing capacity**, and **actual process CPU budget**. Seeing high CPU or a long queue alone is insufficient to conclude whether to increase or decrease the compiler thread count.

## 1. Why does the JVM need compilation queues?

The interpreter can begin running methods quickly without waiting for the JIT. However, interpreting each bytecode is generally less efficient than CPU-optimized machine code. The JIT compiler compiles methods with high expected payoff based on invocation frequency, hot loops, and profiling data.

While the application runs, the runtime can detect:

- A method being called frequently.
- A loop whose backedge executes many times.
- A method compiled at a lower tier that has gathered enough profiles to optimize at a higher tier.
- A method needing OSR (On-Stack Replacement) to transition an active execution inside a loop to compiled code.

Rather than forcing application threads to compile directly on the execution path in default mode, HotSpot typically creates compile tasks and hands them off to background compiler threads. Queues decouple detecting hot methods from CPU-intensive compilation work.

~~~mermaid
flowchart TD
    A["Application runs bytecode"] --> B["Interpreter / compiled code"]
    B --> C["Counters and profiling record hotness"]
    C --> D{"Compilation requested?"}
    D -- "Not yet" --> B
    D -- "Yes" --> E["Create compile task"]
    E --> F["Compilation queue"]
    F --> G["Compiler thread dequeues task"]
    G --> H["C1 or C2 compiles"]
    H --> I["Machine code installed in code cache"]
    I --> J["Subsequent calls use compiled code"]
~~~

This is a conceptual model. Hotness detection policies, number of queues, task prioritization, and code installation depend on the JVM, compiler mode, and version.

## 2. Tiered compilation: multiple compilation levels

HotSpot typically uses tiered compilation to balance startup time and long-term performance. The interpreter can collect execution data; C1 compiles quickly and can insert profiling; C2 invests more effort in deep optimizations.

Common levels in HotSpot:

| Level | Typical execution mode | Goal |
|---:|---|---|
| 0 | Interpreter | Fast start, collect counters and profiling |
| 1 | C1, little or no profiling | Fast machine code with low compilation cost |
| 2 | C1 with limited profiling | Collect partial information |
| 3 | C1 with full profiling | Collect data for higher optimization |
| 4 | C2 optimizing compiler | Produce deeply optimized machine code from profiles |

These levels are how HotSpot describes tiered compilation; policy details and availability of each level depend on version, configuration, and compiler type.

### 2.1. C1 and C2 have different goals

**C1 (client compiler)** typically prioritizes compilation speed and can insert instrumentation to collect profiles. It helps methods obtain machine code early during warmup.

**C2 (server optimizing compiler)** typically performs more time-consuming optimizations, leveraging profiles such as common receiver types, frequently taken branches, and method call behavior. The resulting code can be faster on hot paths, though compilation cost is higher.

In tiered mode, a method may be compiled multiple times across tiers. Seeing the same method appear repeatedly in compilation logs is not necessarily an error; it may reflect progression from interpreter to C1 and then to C2.

### 2.2. Profiles influence optimization decisions

The JIT can use profiles to make advantageous assumptions for hot paths. For instance, if a call site usually receives objects of a specific class, the compiler can optimize the call path based on that observation. If a different class appears later, the assumption may stop holding and the JVM can deoptimize back to safe execution.

Thus, compilation queues do not hold only one-time compile requests. They can contain tasks for higher tiers, OSR, or recompilation after profiles and runtime state change.

## 3. How are compile tasks created and enqueued?

In HotSpot, `CompileBroker` coordinates compilation. When runtime policy decides a method needs compilation, the broker creates a task containing method information, compilation type, and related parameters. The task is placed in an appropriate queue for compiler threads to process.

A compile task can describe:

- The method to compile.
- Requested tier or compiler.
- Task type, such as normal method compilation or OSR.
- Bytecode index (BCI) if OSR.
- Other runtime scheduling state and metadata.

Internal structures such as `CompileBroker`, `CompileTask`, and `CompileQueue` are HotSpot details, not standard Java APIs. Other JVMs may organize queues and compiler threads differently.

### 3.1. The queue is a waiting area, not machine-code storage

Queues hold only pending requests. Compiler threads dequeue tasks, run analyses, and generate machine code. Compiled machine code is installed into the code cache if compilation succeeds and the runtime has suitable resources remaining.

Distinguish:

| Component | Role |
|---|---|
| Compilation queue | Holds unprocessed compile tasks |
| Compiler thread | Performs compilation work |
| Interpreter | Executes bytecode when no suitable machine code exists yet |
| Code cache | Stores compiled machine code in HotSpot |
| Method metadata | Describes classes and methods; neither queue nor machine code |

A long queue does not mean the code cache is full. A full code cache does not necessarily mean the queue has a backlog. These are two separate issues requiring different diagnostic data.

### 3.2. Queues and prioritization

HotSpot can classify and prioritize tasks by compiler, tier, OSR, or runtime state. Tasks more critical to current performance can be processed ahead of less urgent ones.

Do not assume queues operate as simple FIFO or infer completion order solely from the order methods appear in logs. Scheduling policies are internal details and can vary across JDK versions.

## 4. What do compiler threads do?

Compiler threads are internal JVM threads, not threads created by the application via `ExecutorService`. In HotSpot tiered mode, thread names may include `C1 CompilerThread` or `C2 CompilerThread`; exact names depend on version and configuration.

A compiler thread typically performs tasks such as:

1. Dequeuing a compile task from the queue.
2. Reading bytecode and related metadata.
3. Analyzing control flow, data types, and call paths.
4. Using profiles to select suitable optimizations.
5. Generating machine code and auxiliary metadata.
6. Installing the result into the runtime if the task remains valid.

Compiler threads consume CPU and may use native memory during compilation. Large methods, complex control flow, or deep optimizations can take longer than small methods.

### 4.1. Compiler threads and application threads share CPU

While compiler threads compile, application threads may still handle requests, messages, or background tasks. Both thread groups compete for CPU resources within the same process and the same container/host.

For example, right after a service starts:

- Initial requests warm up methods quickly.
- The JVM generates many compile tasks.
- C1/C2 compiler threads become very active.
- Application threads also need CPU to serve requests.
- If the CPU quota is low, runtime for both compiler and application threads can stretch out.

After the warmup phase, compiler queues may shrink and application threads benefit from better-optimized machine code. However, workloads with many dynamic classes, continuously shifting hot methods, or code cache issues can prolong compilation activity.

## 5. When does a queue backlog appear?

A backlog occurs when the rate of tasks entering the queue exceeds the rate compiler threads process them over a sustained period.

Common causes:

- Many methods become hot nearly simultaneously after startup or a traffic surge.
- Multiple threads execute new loops or call paths, generating additional OSR and compilation requests.
- Too few compiler threads relative to task volume and method complexity.
- CPU quota or CPU contention prevents compiler threads from getting enough run time.
- C2 tasks take longer than expected due to large methods or complex optimizations.
- The JVM is handling many classes, shifting profiles, or continuously changing workloads.

Brief queue growth during warmup can be normal. What matters is whether the queue stays elevated, tasks wait long, compilation falls behind load, and whether that causes measurable impact on latency or throughput.

### 5.1. Consequences of a queue backlog

If hot methods must wait for compilation:

- Methods may remain in the interpreter or lower tiers longer.
- CPU time spent in the interpreter can be higher.
- Hot loops may not yet transition to optimized OSR code.
- Warmup throughput may be lower than expected.
- Request latency can fluctuate as the workload continuously heats up new methods.

A backlog does not necessarily halt all requests. In background compilation mode, the application normally continues running while compiler threads drain the queue. Application threads waiting on compilation can happen in synchronous compilation mode or certain special paths.

## 6. On-Stack Replacement and tasks for hot loops

A method may execute for a long time in the interpreter, particularly when containing a large loop. If the method were compiled only when the next invocation began, the current loop would still have to interpret bytecode until completion.

**On-Stack Replacement (OSR)** allows the JVM to transition an invocation currently mid-method to a compiled machine-code version at a suitable point, typically a hot loop location.

Example:

~~~java
public long calculate(int limit) {
    long sum = 0;

    for (int i = 0; i < limit; i++) {
        sum += transform(i);
    }

    return sum;
}
~~~

If the loop iterates many times, the JVM can request an OSR compilation for the method at a BCI inside the loop. Once the task completes and transition conditions are met, the running execution can continue in compiled code.

OSR tasks also require compiler threads and can compete with normal method compilation tasks. Thus, when investigating a workload with long loops, examine both normal compilation and OSR.

## 7. CPU contention between compilers and the application

CPU contention occurs when more runnable threads need CPU than the CPU actually allocated. Compiler threads can raise CPU usage during warmup, yet active compiler threads alone do not mean the application is starved.

An example in a container with a quota equivalent to one CPU:

~~~text
Container CPU quota: 1 vCPU

Application threads:
  - receive requests
  - parse data
  - call dependencies
  - serialize responses

JIT compiler threads:
  - C1 compiles new methods
  - C2 optimizes hot methods
  - OSR compiles hot loops

Total CPU demand > 1 vCPU
  => threads must share CPU time
  => both requests and compilation may slow down
~~~

It is crucial to compare CPU demand against the actual CPU quota. A host with many physical cores where a container is granted only a fractional CPU behaves differently from running the JVM directly on the host.

### 7.1. Signs potentially linked to compiler contention

- Process CPU stays near the quota ceiling during warmup.
- Compiler threads show high CPU usage.
- Request latency rises alongside rising compilation activity.
- Compiler queue grows while compiler threads get little CPU time due to throttling.
- After warmup, compilation subsides and latency/throughput improve.
- Reducing load or raising CPU quota alters queue size and latency.

These are clues to form hypotheses, not standalone proof. High CPU can also stem from application hot loops, GC, serialization, crypto, or native libraries. Combine thread-level CPU, JFR, compilation logs, and GC logs.

## 8. Compiler thread count: too few vs. too many

HotSpot has the `CICompilerCount` flag to tune the number of compiler threads in certain configurations. The default is typically chosen by the JVM based on available CPUs, compiler mode, and runtime policy.

### 8.1. Too few compiler threads

Can lead to:

- Task queue growing during warmup.
- Hot methods waiting longer before compiling at higher tiers.
- C1/C2 failing to keep pace with workload generating new tasks.
- Prolonged time in the interpreter or lower tiers.
- Delayed JIT benefits.

However, if the CPU quota is already saturated by application threads, adding compiler threads may not reduce the queue because total CPU remains unchanged.

### 8.2. Too many compiler threads

Can lead to:

- Multiple compiler threads competing together for CPU against application threads.
- CPU quota consumed faster during warmup.
- Higher request latency even as the queue shrinks.
- Increased native memory and thread management overhead.
- Contending tasks failing to improve overall performance.

Increasing compiler threads helps only when compilers truly lack task-processing throughput and the system has spare CPU headroom.

### 8.3. No single optimal number fits all

Consider:

- Available CPUs visible to the JVM.
- Container CPU quota/cpuset.
- Application thread count and load level.
- Ratio of C1/C2 tasks and method complexity.
- Queue length and wait times.
- Acceptable warmup duration.
- Throughput, p95/p99 latency, and CPU throttling.

Do not copy a compiler thread count from one service to every JVM. Two apps on the same JDK with different workloads, hot method counts, and CPU quotas will need different settings.

## 9. HotSpot options related to compilation

Commonly encountered flags:

| Flag | General effect |
|---|---|
| `CICompilerCount` | Adjusts compiler thread count within JVM support and limits |
| `BackgroundCompilation` | Allows compilation to run in the background instead of forcing calling threads to wait |
| `TieredCompilation` | Enables/disables tiered compilation in HotSpot |
| `TieredStopAtLevel` | Caps the highest tier used in supported configurations |
| `CompileThreshold` | Threshold related to invocation counters in certain modes; semantics depend on tiered policy |
| `PrintCompilation` | Prints compilation information to output |
| `PrintInlining` | Prints inline decision details in supported diagnostic configurations |

Verify flags on the exact runtime:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

For a running process:

~~~shell
jcmd <pid> VM.flags -all
~~~

Flag names, mutability, defaults, and diagnostic status can differ across JDK vendors/versions. Some flags are solely for diagnostics or experimentation. Do not treat every flag in the table as a production tuning recommendation.

### 9.1. Background compilation and `-Xbatch`

In background compilation mode, compiler threads process tasks concurrently with the application. The `-Xbatch` option makes compilation more synchronous: application threads may wait on compilation work instead of continuing while tasks run in the background.

This can be useful in testing to observe compilation effects clearly or create consistent measurement conditions. However, using `-Xbatch` in production can increase request-path wait times and cause startup pauses.

Do not use `-Xbatch` as a default way to "clear the queue." It shifts where and when compilation cost is paid rather than eliminating compilation overhead.

### 9.2. Experimenting with tier limits

`TieredStopAtLevel` can be used in test environments to observe differences when the JVM stops at a lower tier. Example:

~~~shell
java -XX:TieredStopAtLevel=1 -jar service.jar
~~~

This is a comparative experiment, not a default optimal configuration. Capping tiers can cut high-level compiler cost while forfeiting optimizations C2 provides. Measure warmup, steady-state throughput, and latency on the same workload.

## 10. Reading compilation logs

HotSpot can print compilation events showing which methods compile, at which tier, and whether it is OSR.

Example:

~~~shell
java -XX:+PrintCompilation -jar service.jar
~~~

Illustrative output:

~~~text
  128   3       com.example.Parser::parse (72 bytes)
  131   4       com.example.Parser::parse (72 bytes)
  135   4 %     com.example.Parser::scan @ 24 (91 bytes)
~~~

Conceptual reading:

- First number is the compile ID in the log.
- Tier number shows compilation level in tiered mode.
- Class and method names identify the compiled method.
- OSR markers and BCI may appear on loop compilation lines.
- The same method can appear multiple times across tier transitions or recompilations.

Exact formatting can differ across JDK versions. Do not parse this output with a rigid regex without verifying the active runtime's format.

### 10.1. Unified logging

On HotSpot builds supporting the corresponding tags, unified logging can be used:

~~~shell
java -Xlog:jit+compilation=debug -jar service.jar
~~~

To check supported tags and levels:

~~~shell
java -Xlog:help
~~~

Some builds or versions may offer different detail levels. Keeping debug/trace logging enabled long-term can generate huge output and affect measurements; limit duration, write to file, and verify overhead.

### 10.2. PrintInlining

When you need to understand why the compiler inlined or did not inline a method:

~~~shell
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar service.jar
~~~

`PrintInlining` is useful for inspecting optimization decisions at call sites. Output can be massive, so enable it only on small workloads or for short periods. It is not a complete map of every optimization decision across all tiers.

## 11. Observing queues and compiler threads with jcmd

On HotSpot, several diagnostic commands help inspect compiler state:

~~~shell
jcmd <pid> help
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags -all
~~~

- `Compiler.queue` can show pending tasks in the queue if supported on that JDK.
- `Compiler.codecache` reports information on the code cache region.
- `VM.flags -all` shows VM flags and current values.

Not every JVM or JDK provides the same set of commands. Always check `help` on the process before running. Taking multiple snapshots spaced briefly apart helps distinguish temporary queue spikes from sustained backlogs.

### 11.1. Reading queue snapshots

A queue snapshot shows only the state at sampling time. When interpreting, ask:

- Does the queue have tasks?
- Which compiler/tier do the tasks belong to?
- Are there OSR tasks?
- Does the queue shrink after an interval?
- Are compiler threads being scheduled CPU time?
- Does the code cache have enough free space?

An empty queue does not prove the JIT has finished all necessary optimizations. There may simply be no new tasks yet, compilers may be disabled, methods may not be hot enough, or the code cache may have hit an issue. Cross-check compilation logs and code cache.

## 12. Using thread dumps and OS tools

Thread dumps show that compiler threads exist and their states, though they usually cannot measure exact CPU time. Compiler threads are internal threads; their stacks often reside mainly in JVM native code.

Capture a thread dump:

~~~shell
jcmd <pid> Thread.print
~~~

On Linux systems, view per-thread CPU:

~~~shell
top -H -p <pid>
pidstat -t -p <pid> 1
~~~

On Windows, use Task Manager or Resource Monitor to view process CPU; for deeper inspection, use Windows Performance Recorder/Analyzer or Performance Monitor to observe threads and CPU scheduling.

Compiler thread names may include `C1 CompilerThread` or `C2 CompilerThread` in HotSpot. If compiler threads show heavy activity, correlate with CPU quota and application threads. A `RUNNABLE` thread is not necessarily executing on a CPU at every instant; it may be waiting for scheduler time.

### 12.1. Separating compiler CPU from application CPU

A process can hit 100% CPU without revealing which thread group consumes most of the time. Break down by thread:

- Compiler threads using high CPU during warmup.
- Application workers using high CPU handling requests.
- GC workers using high CPU during collections.
- Native threads from libraries or runtime using high CPU.

If both compiler threads and application threads need CPU in a low-quota container, latency can increase even though neither group is malfunctioning on its own. Categorizing threads avoids tuning compiler counts when the real bottleneck is GC or application code.

## 13. Java Flight Recorder for compilation and CPU

JFR records runtime events over time, connecting compiler activity with CPU, threads, and latency.

Start a short recording:

~~~shell
jcmd <pid> JFR.start name=jit-diagnosis settings=profile duration=120s filename=jit-diagnosis.jfr
~~~

Once the recording finishes:

~~~shell
jfr summary jit-diagnosis.jfr
jfr metadata jit-diagnosis.jfr
~~~

Metadata identifies which events exist in the file. Depending on JDK and recording settings, compilation-related events may include:

- `jdk.Compilation`
- `jdk.CompilerPhase`
- `jdk.CompilerInlining`
- `jdk.Deoptimization`
- `jdk.CodeCacheFull`
- `jdk.ThreadCPULoad`

Print available events, for example:

~~~shell
jfr print --events jdk.Compilation,jdk.CompilerPhase,jdk.Deoptimization jit-diagnosis.jfr
~~~

If an event is absent from the recording or disabled, inspect metadata and settings for that exact JDK. Do not assume every profile records all compiler phases or every inline decision.

### 13.1. Correlating compilation with CPU and latency

When analyzing JFR:

1. Identify time windows where compilation events spike.
2. Inspect duration, compiler/tier, and method if provided by the event.
3. Correlate thread CPU load and process CPU quota.
4. Locate when request latency increased in the same interval.
5. Check deoptimization or code cache events if present.
6. Cross-reference with compilation logs and queue snapshots.

JFR compilation events indicate compiler activity; they do not by themselves prove compilation caused latency. Verify that compiler CPU contended with application threads or that queue backlogs kept hot methods in lower tiers longer.

## 14. Code cache full vs. queue backlog

Machine code generated by the JIT is stored in HotSpot's code cache. If the code cache reaches its limit or fails to allocate suitable space, the JVM may reduce or stop further compilation, depending on runtime state and policies.

Possible signs:

- Compilation logs report code cache full.
- JFR contains code-cache-related events if recorded.
- Queue fails to drain as expected even while compiler threads remain active.
- Compiled method count or code cache occupancy approaches the limit.

Inspect:

~~~shell
jcmd <pid> Compiler.codecache
jcmd <pid> VM.flags -all
~~~

A full code cache is a machine-code capacity and management issue; a queue backlog is a pending-task processing issue. Both can happen together, yet they are distinct.

Do not raise code cache or compiler threads based solely on high CPU. If the code cache is full, adding compiler threads creates no extra space for machine code. If a queue backlog stems from CPU quota, expanding the code cache will not make compilers process tasks faster.

## 15. Investigation example: latency spike during warmup

Suppose a Java service runs in a container with a low CPU quota. After deployment, p99 latency spikes during the first two minutes and then stabilizes.

An investigation workflow:

**Step 1 — Record runtime configuration.** Collect JDK vendor/version, tiered compilation, `CICompilerCount`, CPU quota, heap, and collector.

**Step 2 — Observe compilation.** Enable `PrintCompilation` or time-bounded unified logging; check compiled method count, tiers, and OSR.

**Step 3 — Check the queue.** Run `jcmd Compiler.queue` if supported by the JDK; take multiple snapshots to see if the queue stays elevated or shrinks after warmup.

**Step 4 — Check per-thread CPU.** Use OS tools to determine whether compiler threads, application workers, or GC workers are consuming CPU.

**Step 5 — Capture JFR.** Collect compilation events, thread CPU load, and relevant runtime events over the same period.

**Step 6 — Correlate latency.** Determine whether p95/p99 spikes coincide with compilation bursts, CPU throttling, or application hot paths.

**Step 7 — Run a controlled experiment.** If evidence shows compiler threads contending for CPU, test lowering compiler count or adjusting warmup strategy on staging. If a queue backlog is the main issue and CPU headroom remains, test increasing compiler capacity.

**Step 8 — Measure steady state.** Compare startup time, warmup duration, throughput, p99 latency, CPU, and queue after the change.

Do not draw conclusions merely because latency dropped after flipping one flag in a single run. Repeat with identical data, load, and CPU configuration to avoid mistaking environmental noise for tuning impact.

## 16. Strategies to reduce JIT impact in production

There are several ways to handle warmup and compiler contention, each carrying trade-offs:

| Strategy | Potential benefit | Cost or risk |
|---|---|---|
| Keep default tiered compilation | Balances startup and steady state across many workloads | Still incurs CPU bursts during warmup |
| Adjust `CICompilerCount` | Alters compile-task processing capacity | May raise contention or lengthen queues |
| Warmup before receiving traffic | Shifts part of compilation out of live serving phase | Requires time and a representative warmup workload |
| Cap tiers in testing | Lowers deep compilation cost for comparison | Loses high-tier optimizations |
| Use `-Xbatch` in testing | Makes synchronous compilation cost easier to observe | Can stall application threads longer |
| Reserve CPU headroom at startup | Gives compilers and app extra CPU time | Requires additional deployment resources |

### 16.1. Warmup before opening traffic

Some services can run warmup requests or internal exercises after startup before switching readiness to accept live traffic. The goal is heating critical call paths and giving the JIT time to compile before serving real load.

Warmup must represent production workloads. If warmup exercises only a simple endpoint, hot methods in other business flows remain uncompiled. Warmup can also trigger caches, connection pools, and business data; avoid causing side effects or unnecessary load on dependencies.

### 16.2. Do not optimize solely for a zero queue

An empty queue is not an independent operational goal. An application with few hot methods may have an empty queue while running fine. An application receiving new traffic may experience brief queue growth while still meeting latency targets.

The goal should be:

- Warmup fits within deployment budgets.
- Queues do not suffer sustained backlogs causing measurable impact.
- Compilers do not monopolize CPU to the detriment of request processing.
- Hot methods compile early enough for the target workload.
- Steady-state throughput and latency meet requirements.

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Compilation queue is an `ExecutorService` queue | It is an internal JVM/compiler queue, not an application queue |
| A long queue always means too little compiler CPU | CPU quota, complex methods, high task bursts, or code cache can also be involved |
| Adding compiler threads always makes things faster | Compiler threads can contend for CPU with application threads |
| JIT compilation halts the entire application | Background compilation usually lets the application keep running |
| Seeing the same method multiple times is a bug | It can reflect tier transitions, OSR, or recompilation |
| An empty queue means every method is optimized | There may be no tasks yet, methods may not be hot, or compilation may be capped |
| A `RUNNABLE` compiler thread is always using CPU | The thread may be waiting for the OS scheduler |
| Full code cache and queue backlog are the same error | One is machine-code capacity; the other is pending task backlog |
| `-Xbatch` eliminates compilation cost | It changes when and which thread pays the cost; it does not remove compilation |
| `CICompilerCount` has one optimal value for every app | The right count depends on CPU, quota, workload, and tiered policy |

## 18. Key takeaways

- HotSpot typically creates compile tasks and puts them in internal queues for background compiler threads to process.
- Tiered compilation uses the interpreter, C1, and C2 to balance startup, profiling, and optimization.
- A method may be compiled multiple times as it promotes tiers or undergoes OSR/recompilation.
- Compiler threads are internal JVM threads that compete for CPU with application threads, GC workers, and other threads.
- Queue backlogs occur when task arrival outpaces processing capacity; distinguish brief warmup backlogs from sustained ones.
- `CICompilerCount` can adjust compiler threads in HotSpot, but raising thread count helps only when spare CPU headroom exists.
- `-Xbatch` makes compilation more synchronous and can stall application threads; it is primarily a testing/diagnostic tool.
- `PrintCompilation`, unified logging, `jcmd Compiler.queue`, thread-level CPU tools, and JFR help observe compilation.
- A full code cache is a different issue from a queue backlog.
- Tuning requires measuring startup, warmup, steady-state throughput, p95/p99 latency, CPU, and GC on the same workload.

When JIT compilation coincides with CPU spikes or elevated latency, combine queue snapshots, compilation logs, compiler-thread CPU, and JFR within the same time window. Only after determining whether the limit lies in task-processing speed or CPU budget should you adjust compiler thread counts or warmup strategies.
