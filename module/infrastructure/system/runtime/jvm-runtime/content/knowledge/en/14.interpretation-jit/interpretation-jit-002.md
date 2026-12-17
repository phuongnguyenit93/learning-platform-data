# Method Hotness Thresholds, Loops, and Compilation Decisions

The JVM typically begins executing bytecode using the interpreter. When a method or loop is used frequently enough, the runtime may decide to compile the bytecode into machine code using the Just-In-Time (JIT) compiler. Whether a method becomes "hot" is not determined solely by invocation count: the JVM also observes loop backedge counts, profiling data, current optimization levels, compiler load, and capacity to store machine code in the code cache.

Two types of activity must be distinguished: **method invocation** and **loop backedge**. A small method called millions of times can become hot due to invocation count. A method called only once that contains a loop running billions of iterations can still become hot due to backedge count and be compiled via **On-Stack Replacement (OSR)**. Understanding these counters and decisions helps explain warm-up time, compilation logs, and why machine code does not appear immediately when a program starts running.

## 1. From bytecode to machine code

In HotSpot's common execution model:

1. Classes are loaded, linked, and ready for execution.
2. Method bytecode is executed by the interpreter as needed.
3. The runtime collects information about call frequency, loops, branches, and actual data types.
4. When the hotness policy is satisfied, the JVM submits a compilation request to the compiler queue.
5. C1 or C2 compiles the method or an OSR version into machine code.
6. Subsequent executions can enter the compiled machine code.

~~~mermaid
flowchart TD
    A["Call method / enter loop"] --> B["Interpreter executes bytecode"]
    B --> C["Update invocation and backedge counters"]
    C --> D["Collect profiling"]
    D --> E{"Hotness policy requests compile?"}
    E -- "Not yet" --> B
    E -- "Yes" --> F["Submit request to compiler queue"]
    F --> G["C1 or C2 compiles"]
    G --> H["Machine code in code cache"]
    H --> I["Execute compiled code"]
~~~

This is a conceptual model. Policies and compilation tiers depend on the JVM implementation, JDK version, architecture, and startup options. The JVM specification does not mandate a specific hotness algorithm or exact threshold number.

## 2. What is hotness?

**Hotness** is the runtime's assessment of how worthwhile it is to compile a method or execution region. HotSpot uses counters and profiling information to estimate the payoff of compilation.

Important signals:

- **Invocation count:** the number of times a method is called or entered.
- **Backedge count:** the number of times control flow jumps back to an earlier position in bytecode, typically a loop.
- **Profiling data:** actual receiver types, frequently taken branches, method call behavior, and other execution details.
- **Compilation state:** which tier the method is already compiled at, and whether an OSR version exists.
- **Compiler load:** number of pending requests and capacity of compiler threads.
- **Code cache state:** remaining space to store compiled machine code.

There is no simple rule like "call it exactly N times and it will definitely be compiled." Thresholds are adjusted by runtime policies and can shift with the workload.

## 3. Invocation counter: frequently called methods

The invocation counter reflects how frequently a method is invoked. A method called repeatedly from multiple locations can accumulate hotness even if each execution performs little work.

Example:

~~~java
static int normalize(int value) {
    return Math.max(0, value);
}

static long process(int[] values) {
    long total = 0;
    for (int value : values) {
        total += normalize(value);
    }
    return total;
}
~~~

Each element causes `normalize` to be called. If the application processes many arrays or large arrays, the invocation count of `normalize` rises quickly. The runtime may decide to compile this method after observing sufficient activity.

The invocation counter is commonly used to detect frequently called methods. It does not capture the full cost of a method: a method may be called many times while being very cheap, or called rarely while each run takes a long time.

### 3.1. A method can be hot without any loops

~~~java
static int parseFlag(String value) {
    return switch (value) {
        case "on" -> 1;
        case "off" -> 0;
        default -> -1;
    };
}
~~~

If many requests call `parseFlag`, the invocation count can make the method hot enough. A large loop inside the method is not required for the JIT to consider compilation.

## 4. Backedge counter: loops running many iterations

In bytecode, loops typically have a branch jumping back to an earlier position. This backward branch is called a **backedge**. HotSpot can count how many times a backedge executes to identify a hot loop.

Example:

~~~java
static long sum(long limit) {
    long total = 0;
    for (long i = 0; i < limit; i++) {
        total += i;
    }
    return total;
}
~~~

The method might be called only once, yet the loop takes the backward branch many times. The backedge counter can rise sharply even though `sum`'s invocation counter remains low.

~~~mermaid
flowchart TD
    A["Enter sum()"] --> B["i < limit?"]
    B -- "Yes" --> C["total += i; i++"]
    C --> D["Backedge to condition"]
    D --> B
    B -- "No" --> E["return total"]
~~~

The backedge counter helps the runtime spot a bytecode region spending significant time within a single invocation. This is a key signal for OSR.

### 4.1. Hot methods and hot loops are not the same

| Scenario | Invocation count | Backedge count | Likely consideration |
|---|---:|---:|---|
| Small method called millions of times, no loop | High | Low or 0 | Compiled based on method hotness |
| Method called once, very long-running loop | Low | High | OSR for the active loop |
| Method called many times, each with a small loop | High | Increasing | Method compilation and/or OSR depending on profiling |
| Method run once with few operations | Low | Low | Usually continues executing in the interpreter |

A method can simultaneously have invocation hotness and loop hotness. The runtime evaluates these signals according to compiler policy.

## 5. Compilation thresholds are not a fixed number

Articles or examples may mention a threshold like 10,000 invocations. That number should not be treated as a universal rule for every JVM.

Actual thresholds depend on:

- JVM implementation, such as HotSpot versus another JVM.
- JDK version and how tiered compilation is configured.
- Method size and bytecode characteristics.
- Number of methods currently being profiled or compiled.
- Compiler queue load.
- Runtime flags, compiler directives, and profiling policies.
- Separate thresholds for invocation and backedge at each tier.

HotSpot can adjust thresholds based on runtime state. When compilers are busy, the policy may defer some requests; when the workload stabilizes, profiling can alter optimization decisions.

Therefore, when reading about "compile threshold," always ask: threshold for which tier, is it invocation or backedge, is tiered compilation enabled, and which JDK is being used?

## 6. HotSpot tiered compilation

HotSpot typically uses tiered compilation to combine the interpreter, C1, and C2:

- **Interpreter (Level 0):** executes bytecode and collects initial information.
- **C1 Level 1:** fast compilation with little or no full profiling.
- **C1 Level 2:** C1 compilation with limited profiling.
- **C1 Level 3:** C1 compilation with fuller profiling to supply data for subsequent optimization.
- **C2 Level 4:** deeper optimizing compilation using profiling and stronger transformations.

| HotSpot Level | Typical component | Purpose |
|---:|---|---|
| 0 | Interpreter | Start execution and collect data |
| 1 | C1 | Obtain fast machine code with low compilation cost |
| 2 | C1 | Collect partial profiling |
| 3 | C1 | Collect profiling to support optimization |
| 4 | C2 | Deeper optimization for sufficiently hot code |

Levels are HotSpot details, not mandatory concepts for all JVMs. Some configurations may cap the highest tier or disable tiered compilation.

### 6.1. Why not compile every method with C2 from the start?

Optimizing compilation has costs:

- The compiler needs CPU and time to analyze bytecode.
- Profiling is valuable because it reflects real types and branches.
- Some methods run too few times to amortize compilation cost.
- Compiling everything at startup can increase startup time and consume code cache.

C1 can produce fast machine code at lower cost while collecting profiling so C2 has better optimization data. C2 is reserved for code regions where policy judges it worthwhile.

### 6.2. Profile first, optimize later

The runtime can record:

- A call site usually sees one receiver type (monomorphic).
- A branch is almost always taken.
- A specific data type dominates.
- Which callers frequently invoke a method.

The JIT can use this data to inline calls, eliminate rare branches, speculate on types, or optimize computations. Assumption-based optimizations may require deoptimization if assumptions cease to hold.

## 7. On-Stack Replacement (OSR) for hot loops

**On-Stack Replacement** allows the JVM to transition a running execution from the interpreter or lower-tier code to a compiled machine-code version without waiting for the method to finish and be invoked again.

OSR is especially useful for methods with long loops:

~~~java
static long compute(long count) {
    long result = 0;
    for (long i = 0; i < count; i++) {
        result += transform(i);
    }
    return result;
}
~~~

Suppose `compute` is called only once with a very large `count`. The invocation count does not increase while the loop runs, but the backedge counter keeps rising. When policy decides to compile, the JVM can produce an OSR version and transfer execution into machine code at a corresponding point inside the loop.

~~~mermaid
flowchart TD
    A["Call compute() once"] --> B["Interpreter runs loop"]
    B --> C["Backedge counter increments"]
    C --> D{"Hot enough for OSR?"}
    D -- "Not yet" --> B
    D -- "Enough" --> E["Compiler builds OSR nmethod"]
    E --> F["OSR entry point"]
    F --> G["Continue loop in machine code"]
    G --> H["Exit loop and return"]
~~~

OSR is not a new method invocation from the beginning. It transfers the existing execution state into compiled code. The JVM must map local values and operand states to the representation required by machine code.

### 7.1. OSR entry and normal entry

A method can have:

- **Normal entry:** the entry point when the method is called normally.
- **OSR entry:** an entry point generated to resume an already-running frame, usually at a loop location.

Consequently, a method may have one compilation record for OSR and another compilation for normal entry. In HotSpot logs, the `%` symbol typically marks OSR-style compilation; check the log format of the JDK in use.

### 7.2. OSR is not just for a `for` construct

Backedges can appear in `for`, `while`, `do-while`, or other bytecode control flows that branch back to an earlier location. What matters is that the bytecode has a backedge and the runtime observes it executing frequently.

## 8. Example comparing method hotness and loop hotness

~~~java
public class HotnessDemo {
    static int calls;

    static int smallMethod(int value) {
        return value * 31 + 7;
    }

    static long oneLongLoop(int limit) {
        long total = 0;
        for (int i = 0; i < limit; i++) {
            total += i;
        }
        return total;
    }

    public static void main(String[] args) {
        // Many calls: invocation hotness
        for (int i = 0; i < 2_000_000; i++) {
            calls += smallMethod(i);
        }

        // One call, but loop has many backedges
        long result = oneLongLoop(200_000_000);
        System.out.println(calls + result);
    }
}
~~~

The two numbers in the example merely create an illustrative workload, not recommended compilation thresholds. Compilation outcomes also depend on the JDK, CPU, tiered policy, and system load.

Expected observations:

- `smallMethod` sees its invocation count rise rapidly.
- `oneLongLoop` may be called only once.
- The backedges of the loop in `oneLongLoop` rise sharply.
- Compilation logs may show an OSR compilation for the loop.

To prevent dead-code elimination from skewing benchmark intent, results must be consumed. For real benchmarks, use JMH rather than writing timing loops manually.

## 9. Compiler queue and latency before machine code is ready

Reaching a hotness threshold does not mean machine code appears instantaneously. The JVM typically submits a request to the compilation queue, and compiler threads process it asynchronously.

During the wait:

- The interpreter or lower-tier code may continue running.
- Other requests may be queued ahead for compiler threads.
- A request may be delayed, superseded, or become unnecessary if the method's state changes.
- Once compilation completes, the runtime updates the appropriate entry point so subsequent executions use machine code.

The compiler queue can become a bottleneck if the application creates too many hot methods simultaneously—for instance, after a new workload activates or many classes load at once.

Do not conclude "the threshold is too high" solely because a method lacks machine code yet. Inspect the queue, compiler activity, tier, and code cache.

## 10. Code cache and capacity to store machine code

Compiled machine code must be stored in the **code cache**. HotSpot manages this region separately from the Java heap.

If the code cache is nearly full or full:

- The JVM may struggle to install additional compiled code.
- Some compilations may be delayed or rejected.
- The runtime may perform sweeping to reclaim unused code.
- Logs may report code cache full or compiler disabled in some situations.

Thus, a hot method may still fail to compile as expected if the compiler cannot complete or store the result.

On HotSpot, you can inspect the code cache with:

~~~bash
jcmd <pid> Compiler.codecache
~~~

The command and output details depend on the JDK version. Check the list of supported commands:

~~~bash
jcmd <pid> help
~~~

## 11. Why might a method not be compiled?

Some common causes:

| Cause | Explanation |
|---|---|
| Insufficient hotness | Invocation/backedge count has not satisfied the tier's policy. |
| Method runs rarely | Compilation cost may outweigh expected benefit. |
| Compiler queue busy | Request is waiting or delayed. |
| Code cache lacks space | Not enough suitable space remains to store machine code. |
| Compilation disabled/capped | JVM flags or runtime policy restricts compiler/tiers. |
| Compiler directive exclusion | A method/class may be excluded from compilation or inlining. |
| Method lacks normal bytecode | Abstract methods have no body; native methods are handled via another mechanism. |
| Method was inlined | There need not be a standalone compiled method if the body was embedded into the caller. |
| Workload changed | A previously hot method may no longer be called often; old code may be removed or replaced. |

A common pitfall: **not seeing a method in the compiled list does not prove the JIT failed to optimize it**. The JIT may have inlined the method into its caller. In that case, inspect the inlining log or compiler profile instead of just searching for the method name in the list.

## 12. Inlining and compilation decisions

Inlining is when the compiler inserts the body of a called method into the caller's code. It typically reduces call overhead and unlocks inter-method optimization opportunities.

~~~java
static int square(int x) {
    return x * x;
}

static int calculate(int value) {
    return square(value) + 1;
}
~~~

The compiler can inline `square` into `calculate` and optimize the expression into an equivalent computation. In that case, `square` may not appear as a separate compiled method in logs at the time of observation.

Inlining also depends on method size, call-site frequency, profiling, and compiler policy. Small methods are not unconditionally inlined; large methods are not unconditionally barred from inlining.

If a call site predominantly invokes one specific implementation, the compiler can speculatively inline based on the profile. When another runtime type appears, the JVM can deoptimize or take a suitable check path to preserve semantics.

## 13. Deoptimization: when optimization assumptions no longer hold

The JIT can rely on profiling data to generate optimized machine code. For example, if a call site usually receives only `FastParser`, the compiler can inline that implementation and place a type-check guard.

If the call site later receives a different type, the old assumption may no longer hold. The JVM can:

- Invalidate compiled code or part of its dependencies.
- Deoptimize the active frame back to interpreter state or a lower tier.
- Continue collecting updated profiling.
- Recompile with more suitable assumptions.

This explains why compiled code can be marked `made not entrant` or why multiple compilations appear for the same method. That is not necessarily a bug; it can be normal adaptive optimization behavior.

## 14. Observing compilation with PrintCompilation

On HotSpot, compilation logging can be enabled:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -jar app.jar
~~~

To see inlining decisions as well:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
~~~

Output may look like this illustrative example:

~~~text
  120   3       com.example.HotnessDemo::smallMethod (8 bytes)
  148 %  3       com.example.HotnessDemo::oneLongLoop @ 12 (32 bytes)
  173   4       com.example.HotnessDemo::smallMethod (8 bytes)
~~~

General meaning:

- The first number is usually the compilation ID.
- Tier numbers such as 3 or 4 indicate the compilation level in HotSpot tiered compilation.
- The `%` symbol typically marks an OSR compilation.
- `@ 12` denotes the bytecode index associated with the OSR point in the illustrative output.
- The class/method name and byte count describe the compiled method.

Formatting can change across JDK versions and logging flags. Read the actual output of the running runtime rather than hardcoding assumptions about a column or symbol.

## 15. Unified logging and JFR

On JDKs supporting unified logging, you can try:

~~~bash
java -Xlog:jit+compilation=debug -jar app.jar
~~~

To view available tags and log levels:

~~~bash
java -Xlog:help
~~~

Tag names and detail levels may differ across HotSpot versions. If a tag is unsupported, use `-XX:+PrintCompilation` or check documentation for the specific JDK.

Java Flight Recorder can provide compilation and compiler phase events depending on the JDK, recording configuration, and event settings. A recording can help correlate:

- When methods were compiled.
- Which compiler and tier performed the compilation.
- Compilation duration.
- Deoptimization activity.
- Code cache statistics.
- CPU, threads, and GC during the same window.

Example starting a recording with `jcmd`:

~~~bash
jcmd <pid> JFR.start name=jit-observation settings=profile duration=120s filename=jit-observation.jfr
~~~

Open the file with Java Mission Control and inspect compilation/compiler events present in the recording. Default event sets and detail levels vary by JDK; if specific data is needed, verify JFR settings before re-running the measurement.

## 16. Checking compilation flags of the running JVM

Do not take threshold values from another article and apply them to every JDK. First inspect the actual runtime flags.

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

On PowerShell, you can filter relevant flags:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'Tiered|CompileThreshold|InvocationThreshold|BackEdgeThreshold|CodeCache'
~~~

For a running process:

~~~bash
jcmd <pid> VM.flags -all
~~~

Some HotSpot flags you may encounter:

- `TieredCompilation`: enables/disables tiered compilation.
- `TieredStopAtLevel`: limits the highest tier.
- `CompileThreshold`: compilation threshold in certain modes.
- `Tier3InvocationThreshold`, `Tier3BackEdgeThreshold`: tier-3-related thresholds on supported builds.
- `Tier4InvocationThreshold`, `Tier4BackEdgeThreshold`: tier-4-related thresholds on supported builds.

Not every flag exists or has the same meaning across all JDKs. With tiered compilation, a single global threshold does not fully describe the policy; the runtime also uses per-tier thresholds, profiling, and dynamic adjustments.

## 17. Warm-up and benchmarks

Java applications may run slower initially because of:

- Class loading, verification, linking, and initialization.
- Interpreter execution before methods become hot enough.
- C1/C2 needing time to compile.
- The runtime needing to collect profiling.
- The code cache and compiler queue filling up.

After warm-up, some code paths may run faster due to compiled code and inlining. However, not every application has a long warm-up or the same performance curve.

### 17.1. Avoid measuring manually with a simple loop

The following example is easily misleading:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 10_000_000; i++) {
    work(i);
}
long elapsed = System.nanoTime() - start;
~~~

Such a measurement can mix interpreter time, compilation, GC, class loading, and other workloads. The JIT may also eliminate the computation if the result is not observed.

### 17.2. Use JMH

JMH (Java Microbenchmark Harness) supports warm-up iterations, measurement iterations, process forking, and result consumption to reduce common biases.

Example benchmark skeleton:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class NormalizeBenchmark {
    private int value = 42;

    @Benchmark
    public int normalize() {
        return Math.max(0, value);
    }
}
~~~

JMH manages warm-up and measurement cycles per configuration. Choose appropriate fork, warm-up, and measurement counts for the workload; do not interpret a small benchmark as a direct forecast for the whole application.

## 18. Controlled observation experiments

To understand hotness signals, you can create three separate workloads:

1. **Call-heavy:** call a small method many times with no long loop in the method body.
2. **Loop-heavy:** call a method once but let a loop run for a long time.
3. **Mixed:** call a method many times where each call has a small loop.

Run each workload in a separate process with compilation logging to prevent metrics from an earlier experiment from influencing the next.

Record:

| Data | Purpose |
|---|---|
| Relative invocation count | Identify which methods are called frequently |
| Backedge/OSR compilation | Identify which loops become hot |
| Tier compilation | Observe transitions from interpreter/C1 to C2 |
| Compilation duration | Estimate compiler cost |
| Compiler queue/code cache | Detect compilation resource limits |
| Warm-up and steady-state throughput | Distinguish initial performance from steady state |

You do not need to alter thresholds to demonstrate every concept. Observe defaults first; only change flags in a test environment if the goal is to understand the effect of each policy.

## 19. When should compilation thresholds be changed?

Adjusting thresholds can change warm-up duration and compilation overhead, but it is not a default performance fix.

Lowering thresholds can:

- Submit methods to the compiler earlier.
- Increase CPU used for compilation.
- Increase the number of compiled methods and code cache pressure.
- Compile based on limited profiling, leading to suboptimal optimization or more deoptimizations.

Raising thresholds can:

- Reduce early compilation and lower compiler overhead.
- Extend the time spent running in the interpreter or lower tiers.
- Delay when steady-state performance is reached.

Before tuning:

1. Confirm whether the bottleneck is in warm-up or steady state.
2. Read compilation logs and JFR to see actual methods/tiers.
3. Check the compiler queue and code cache.
4. Measure with representative workloads across multiple runs.
5. Change one flag at a time, keeping a baseline for comparison.

For long-running servers, default tiered compilation is usually a sensible choice. For short-lived command-line tools, startup and AOT/CDS or native image may matter more than lowering thresholds.

## 20. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Only method invocation count determines JIT | Loop backedge counts and profiling also play a role. |
| A method must be called many times before compiling | A hot loop can be OSR-compiled during a single long call. |
| Reaching the threshold produces machine code immediately | Compilation typically goes through queues and compiler threads; the code cache can also constrain it. |
| There is one fixed compile threshold for all JDKs | Thresholds depend on JVM, tier, flags, workload, and dynamic policy. |
| C1 and C2 are the same | C1 prioritizes fast compilation/profiling; C2 typically performs deeper optimization. |
| Not seeing a method in the compiled list means it was not optimized | The method may have been inlined into its caller. |
| OSR means calling the method again from the start | OSR transfers an active frame into machine code at a point inside the method. |
| Compiled code is always used forever | Deoptimization, invalidation, and state changes can make compiled code not entrant. |
| Lowering thresholds always makes the app faster | It can raise compilation overhead, increase code cache pressure, and yield less representative profiles. |
| A hand-written loop benchmark reflects steady-state JIT | The benchmark may mix warm-up, compilation, GC, and dead-code elimination; use JMH. |

## Key takeaways

HotSpot evaluates hotness using multiple signals. The invocation counter indicates how many times a method is called; the backedge counter indicates how many times a loop jumps backward. A frequently called method can be compiled due to invocation hotness, while a method called only once with a long loop can still be compiled mid-execution via On-Stack Replacement.

Tiered compilation typically routes code through the interpreter, C1 levels, and C2. Thresholds are not fixed numbers: they depend on JDK, tier, profiling, compiler queue, and code cache. When investigating, combine compilation logs, JFR, `jcmd`, and actual JVM flags; use JMH to measure warm-up and steady state. Adjust thresholds only after identifying the bottleneck with data.
