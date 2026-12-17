# Tiered Compilation and the Path to Steady-State Execution

A Java method is not necessarily compiled into optimized machine code as soon as the application starts. On HotSpot, code typically starts executing in the interpreter. While running, the JVM collects information on invocation frequency, loops, object types, and common branches. When a method or loop becomes hot enough, the JVM can compile it with the JIT compiler. With **tiered compilation**, this process moves through multiple compilation levels to balance startup time, profiling cost, and long-term performance.

Consequently, a Java application usually goes through a warmup phase before its performance behavior approaches steady state. During this time, classes may still be loading, code is compiled, profiles are updated, machine code is replaced, and some methods may be deoptimized and recompiled. Understanding this cycle helps design accurate benchmarks, explain why initial latency differs from post-warmup latency, and diagnose cases where the JIT has not optimized code as expected.

## Objectives

After this lesson, you can:

- Describe the path from the interpreter to JIT-compiled machine code.
- Explain the role of tiers in HotSpot and the differences between C1 and C2.
- Recognize profiling, compilation thresholds, and factors that make a method hot.
- Explain On-Stack Replacement (OSR), speculative optimization, and deoptimization.
- Distinguish warmup from steady-state execution and understand why there is no fixed warmup time for all applications.
- Use compilation logs, JFR, and HotSpot diagnostic tools to observe JIT activity.
- Design Java benchmarks with reliable warmup and measurement.

## 1. From bytecode to machine code

The Java compiler typically translates source code into bytecode in class files. When the application runs, the JVM loads and links classes, then executes bytecode. On HotSpot, the interpreter can start executing a method immediately without waiting for the entire method to be compiled to machine code.

As the program runs, the JVM observes actual behavior. If a method is called frequently or a loop runs many times, the JVM may decide to compile that code region. Generated machine code can run faster than the interpreter because the JVM has additional information about types and common paths.

High-level flow:

~~~text
Java source
    |
    v
javac -> class file / bytecode
    |
    v
Class loading and linking
    |
    v
Interpreter executes bytecode
    |
    +--> collect runtime profiles
    |
    v
Hot method / hot loop
    |
    v
JIT compilation (C1 / C2)
    |
    v
Compiled machine code in code cache
    |
    v
Faster execution, with possible deoptimization/recompilation
~~~

Not every method is compiled. A rarely called method may continue running in the interpreter because the cost of compilation and storing machine code is not justified by its usage count.

JIT is dynamic compilation while the program is running. It differs from `javac`: `javac` produces CPU-architecture-independent bytecode, whereas the JIT produces machine code tailored to the executing runtime and architecture.

## 2. Why does HotSpot use tiered compilation?

HotSpot typically uses two main compilers:

- **C1 (Client Compiler):** compiles relatively quickly, producing better machine code than the interpreter at low compilation cost. C1 can also insert instrumentation to collect profiles.
- **C2 (Server Compiler):** invests more effort in optimization, using runtime profiles to generate high-performance machine code for hot code segments.

Waiting only for C2 compilation could make the application take longer to reach good performance. Using only C1 lowers compilation cost but can miss deep optimizations that C2 can perform.

Tiered compilation combines compilation levels: code starts in the interpreter, can be compiled quickly by C1, and can then be compiled at a more optimized level once the JVM has sufficient profiles. Thus, the JVM can improve performance early while reserving heavy optimization effort for truly important methods.

This is a HotSpot mechanism. Other JVMs may use different compilers, tiers, or profiling policies; the tier levels below should not be treated as rules of the Java specification.

## 3. Common HotSpot tier levels

In HotSpot's traditional tiered compilation model, the following levels may be encountered:

| Tier | Execution/compilation mode | Characteristics |
|---:|---|---|
| 0 | Interpreter | Executes bytecode and collects certain runtime counters |
| 1 | C1, simple | Fast compilation, little or no detailed profile collection |
| 2 | C1, limited profiling | C1 compilation with limited profiling |
| 3 | C1, full profiling | C1 compilation with richer instrumentation/profiles |
| 4 | C2 | Optimizing compilation based on profiles and runtime assumptions |

Levels 1, 2, and 3 are all C1-generated machine code, differing in the amount of profiling data collected and their intended purpose. Tier 4 is typically C2-generated machine code. A method is not required to pass through every level in a fixed order; decisions depend on compilation policy, profile state, compiler queue, and JVM flags.

### 3.1. Tier 0: interpreter

The interpreter reads and executes bytecode. This provides a fast start because the JVM does not wait for a compiler to generate machine code before the method runs.

During execution, the JVM can update invocation and backedge counters. This data helps identify frequently called methods or loops running many iterations.

### 3.2. Tier 1: fast C1 compilation

Tier 1 generates machine code using C1 with the goal of minimizing compilation cost. This level is useful for methods that need to leave the interpreter early without needing detailed profiles for deep optimization.

### 3.3. Tier 2 and tier 3: C1 with profiling

At these levels, C1 can insert instrumentation to collect data about receiver types at call sites, frequently taken branches, and loop behavior. Tier 3 generally provides fuller profiles than tier 2.

Profiles show higher-tier compilers which paths are common and which types appear frequently. This data is not a promise that future behavior will exactly match the past; the JIT must still handle cases where assumptions break.

### 3.4. Tier 4: C2 optimization

When a method is hot enough and profiles are suitable, C2 can compile it at tier 4. C2 can apply optimizations such as inlining, constant folding, dead-code elimination, escape analysis, redundant check elimination, and loop optimizations.

C2 code can be substantially faster for suitable workloads, though compilation cost and code cache memory usage are higher. Not every method benefits from being compiled to tier 4.

## 4. When is a method considered hot?

HotSpot does not look at just a single counter. Compilation policies may use:

- **Invocation counter:** how many times a method is called.
- **Backedge counter:** how many times control flow jumps backward in bytecode, usually tied to loops.
- **Profiling data:** receiver types, branches, call sites, and observed execution behavior.
- **Compilation state:** which tier the method is currently at, whether it is in the compiler queue, or whether machine code already exists.

When counters or policy conditions cross thresholds, the JVM can enqueue the method for compilation. Compiler threads process the task asynchronously while application threads continue executing in the interpreter or an existing machine-code version.

### 4.1. Compilation thresholds are not a single constant for every method

Thresholds depend on tier, profile, method kind, compiler load, and the JVM's adaptive policies. Flags like `CompileThreshold` may exist in HotSpot, but a single value should not be treated as the exact invocation count every method must reach before compiling.

With tiered compilation, thresholds and policies can adapt to runtime data. One method may compile at a lower tier first and later be promoted when more profile data is available. Another method may never meet conditions to compile.

### 4.2. Hot methods and hot loops are two distinct cases

One method may be called very many times even if each execution is short. Another method may be called once yet contain a long loop. Both invocation count and backedge count matter.

This leads to a dedicated technique called On-Stack Replacement, which moves an actively running loop from the interpreter to compiled machine code without waiting for the next method call.

## 5. On-Stack Replacement (OSR)

**OSR** allows the JVM to replace ongoing execution inside a stack frame with a compiled code version at a corresponding transition point. This mechanism is particularly useful when a method has a long loop: if the JVM only compiled for the next invocation, the current loop might run for a very long time before the method is called again.

Example:

~~~java
public long calculate(long limit) {
    long total = 0;
    for (long i = 0; i < limit; i++) {
        total += (i * 31) % 17;
    }
    return total;
}
~~~

If `calculate` is called once with a very large `limit`, the backedge counter can make the loop hot. The JVM can compile an OSR entry point and transfer the running thread into machine code at the corresponding loop position.

### 5.1. OSR differs from normal compilation

| Normal compilation | OSR |
|---|---|
| Machine code is used when the method is called in the future | Machine code can take over an active stack frame |
| Entered from the method's normal entry point | Entered at an OSR entry point corresponding to a bytecode offset |
| Useful for repeatedly called methods | Useful for long loops within a single invocation |

OSR does not mean the JVM recompiles the entire program. It creates a code version with an appropriate entry point and transfers the current frame's execution state to that version.

### 5.2. OSR can also occur at multiple tiers

The JVM may compile OSR at one tier and later upgrade it when profiles are fuller. Therefore, when reading compilation logs, distinguish normal compilation from OSR compilation; the same method can appear on multiple lines at different tiers or entry points.

## 6. Profiling helps the JIT understand program behavior

Source code shows only the possibilities a program could take. Runtime profiles show which possibilities actually occur frequently in the running workload.

Types of information that can be collected include:

- Actual runtime types of objects at call sites.
- Which conditional branches are frequently taken.
- Which methods are commonly called from a site.
- Whether loops iterate many times.
- Certain code paths that rarely occur.

Example:

~~~java
interface Formatter {
    String format(Object value);
}

String render(Formatter formatter, Object value) {
    return formatter.format(value);
}
~~~

If the call site in a workload almost always receives the same `Formatter` class, the JIT can use the profile to optimize the call. If many new `Formatter` classes appear later, the initial assumption may cease to hold.

## 7. Common JIT optimizations

### 7.1. Inlining

Inlining replaces a method call with the body of the called method when the compiler judges it beneficial and conditions are met.

~~~java
int square(int value) {
    return value * value;
}

int score(int value) {
    return square(value) + 10;
}
~~~

If `square` is inlined into `score`, the compiler can optimize the expression into direct multiplication and addition. Inlining also lets the compiler see more code together to apply constant folding, dead-code elimination, and other optimizations.

Inlining does not always occur. Method size, call tree depth, profiles, compiler limits, and code cache state can all affect the decision.

### 7.2. Type speculation and guarded optimization

If a profile shows a call site almost always receives one specific type, the JIT can generate optimized code based on that assumption and place a guard to check the assumption at runtime.

For example, an interface call can be optimized for the common receiver type. If a different receiver appears, the guard can fail and the JVM enters an uncommon trap or suitable handling path.

This is speculative optimization. The JIT does not assume observed past behavior is guaranteed forever; it generates fast code for the common case and retains a recovery mechanism when encountering rare cases.

### 7.3. Escape analysis and scalar replacement

Escape analysis analyzes whether an object escapes its local usage scope. If the compiler proves the object does not need to exist as an independent heap object, optimizations can eliminate allocation or replace the object with individual fields (scalar replacement).

Example:

~~~java
class Point {
    int x;
    int y;
}

int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

If `Point` does not escape the method and optimization conditions fit, the JIT may avoid allocating an actual `Point` object on the heap. However, this optimization capability depends on the compiler and context; do not assume every local object is eliminated.

### 7.4. Other optimizations

The JIT can also perform:

- Constant folding: precomputing expressions with constant values.
- Dead-code elimination: removing results or branches that cannot affect observable behavior.
- Loop optimizations: optimizing loops, conditions, and array accesses.
- Range-check elimination: removing certain bounds checks when the compiler proves they are unnecessary.
- Lock elimination or lock coarsening in cases provably safe.
- Intrinsics: replacing certain library calls with machine-code sequences specially optimized by the JVM.

Specific optimizations depend on version, architecture, compiler, and runtime profiles.

## 8. Deoptimization: when optimization assumptions no longer hold

The JIT can generate machine code based on assumptions backed by profiles. When an assumption stops holding, the JVM can **deoptimize**: leave optimized machine code and fall back to the interpreter or a more suitable code version.

For example, a call site previously saw only one receiver type. The JIT inlined the method based on that type. Later, another receiver type appears and the guard no longer holds. The JVM must restore execution state to continue along a more general code path.

### 8.1. Deoptimization does not mean the application is broken

Deoptimization is a valid runtime mechanism. The JVM can:

1. Detect that a guard or optimization assumption no longer holds.
2. Transfer to a deoptimization point.
3. Reconstruct interpreter state from the state of the compiled machine code.
4. Continue executing bytecode or a less-optimized code version.
5. Collect updated profiles and potentially recompile later.

This process allows the JIT to optimize aggressively for common cases while preserving exact Java semantics when behavior shifts.

### 8.2. Common causes of deoptimization

- A new receiver type appears and invalidates a monomorphic assumption.
- A new subclass is loaded, invalidating a class hierarchy assumption.
- A rare branch executes and hits an uncommon trap.
- A guard or condition used by the compiler to optimize is no longer satisfied.
- Certain runtime state changes render the old machine code unsuitable.

Not every deoptimization leads to bad performance. A single deopt can be a normal event when profiles shift. What matters is frequency, cause, and impact on the workload.

### 8.3. Recompilation after deoptimization

After returning to the interpreter, the JVM can gather updated profiles. If the method remains hot, the compiler can produce a new code version better suited to observed behavior.

Therefore, a method may be compiled multiple times during a process's lifetime. When reading logs, do not assume a method has only one single machine-code version.

## 9. The code cache stores compiled machine code

Machine code generated by the JIT is stored in the JVM's **code cache**. This is a native memory region dedicated to compiled code and related structures.

The code cache has finite capacity. If the code cache becomes nearly full or full, the JVM may struggle to store additional compiled code. On HotSpot, logs may report code cache full messages and compilers being paused or disabled depending on runtime conditions.

Consequences may include:

- Hot methods not being compiled or promoted in time.
- Some compiled code being evicted to free space, depending on policy.
- Performance degrading or fluctuating when the workload generates too much machine code.

Do not blindly increase the code cache. First check compiled code count, code cache size, utilization, and why so many code versions are being generated. On HotSpot, code cache information can be inspected with diagnostic tools supported by your JDK version, such as `jcmd`'s `Compiler.codecache` command.

## 10. Warmup and steady-state execution

**Warmup** is the initial phase of a workload while the JVM and application accumulate the state needed to run more efficiently. During this phase, the following can occur:

- Class loading, linking, and initialization.
- Interpreter executing methods for the first time.
- Runtime counters and profiles being collected.
- C1 and C2 compiling hot methods.
- OSR transitioning running loops into machine code.
- JIT inlining and optimizing based on profiles.
- Some code being deoptimized and recompiled as profiles shift.
- Application data caches, connections, and internal structures warming up.

Therefore, first-request latency generally does not represent latency after the application is running steadily.

### 10.1. There is no fixed warmup duration

Warmup duration depends on:

- Application size and structure.
- Number of classes and methods used.
- Whether the workload repeats steadily or shifts continuously.
- Call frequency and loop length.
- Number of compiler threads and CPU load.
- Code cache and available memory.
- GC, I/O, application caches, and background tasks.

One service may reach steady state after a set number of requests; another workload may take minutes or longer. Some workloads never reach a clear steady state because traffic and data shift continuously.

### 10.2. What is steady-state execution?

In benchmarking practice, steady state is the phase where metrics of interest such as throughput, latency, allocation rate, and compilation activity no longer fluctuate sharply due solely to initial warmup.

Not every method has necessarily reached tier 4. An application can run steadily with many methods still in the interpreter or C1 because they are not hot enough to warrant C2.

Steady state also does not mean completely invariant performance. GC, system load, data changes, cache misses, deoptimizations, and background tasks can still cause latency variation.

### 10.3. Warmup workload must match measured workload

If warmup invokes only one branch or uses one data type, JIT profiles may optimize for that behavior. When measurement uses another branch or type, the profile is no longer representative and can cause deoptimizations or skewed benchmark results.

Use data, type distributions, and code paths close to the real workload. If the application serves multiple distinct request groups, benchmarks should represent the important groups rather than repeating only one favorable case.

## 11. Benchmarking Java properly with JMH

Timing with hand-written loops and `System.nanoTime` is error-prone because the JIT can eliminate dead code, constant-fold expressions, inline methods, or optimize away the entire loop. Furthermore, initial measurements are affected by warmup, GC, CPU frequency scaling, and background activities.

**Java Microbenchmark Harness (JMH)** is the appropriate tool for writing Java microbenchmarks. JMH manages warmup, measurement, forking, and mechanisms to avoid unintended optimizations.

### 11.1. Benchmark example

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class CalculationBenchmark {
    private long input = 1234567L;

    @Benchmark
    public long calculate() {
        return work(input);
    }

    private long work(long value) {
        long result = 0;
        for (int i = 0; i < 100; i++) {
            result += (value + i) % 97;
        }
        return result;
    }
}
~~~

This is a structural example. In a real project, add JMH dependencies and proper build configuration. JMH runs separate JVM forks, executes warmup iterations, and only then collects measurement iterations.

### 11.2. Why fork?

Forking spawns a separate JVM process for each trial. This limits interference from profiles, code cache, and JIT state carried over from previous benchmarks. It also reflects variance across independent launches.

### 11.3. Pitfalls to avoid

- Do not measure once and draw conclusions from the first run.
- Do not benchmark a loop whose result is unused; the JIT may eliminate the work.
- Do not warm up with only one fixed input if production has diverse data types or branches.
- Do not compare two runs with different JDKs, heap settings, or CPU environments without noting them.
- Do not run benchmarks concurrently with other heavy workloads if the goal is measuring a code segment in isolation.
- Do not treat a microbenchmark as fully representative of whole-service performance.

## 12. Observing JIT activity on HotSpot

When performance is anomalous, determine whether the method compiled, at which tier, and whether OSR or deoptimization occurred.

### 12.1. PrintCompilation

HotSpot has the flag:

~~~bash
java -XX:+PrintCompilation -jar service.jar
~~~

This flag prints compilation events at runtime. Output can show the method, tier, compilation timestamp, OSR status, or indicators of code replacement.

Output format depends on JDK version. Use it to guide investigation and cross-check against documentation for your exact version; do not parse logs assuming a fixed format without verifying it.

### 12.2. PrintInlining

To see inlining decisions on HotSpot, use the diagnostic flag:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar service.jar
~~~

Output helps identify which methods were inlined and why certain calls were not inlined. This log is detailed and can be very large; restrict it to a specific workload or investigation window.

### 12.3. jcmd and compiler commands

On a HotSpot process, first view commands supported by the runtime:

~~~bash
jcmd <pid> help
~~~

Some HotSpot versions provide related commands:

~~~bash
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
~~~

`Compiler.queue` helps inspect tasks awaiting compilation; `Compiler.codecache` provides details on machine-code storage. Names and support depend on JDK, so always check the running process's command list.

### 12.4. Java Flight Recorder

JFR can record compiler and runtime events depending on profile and JDK version. On HotSpot with JFR:

~~~bash
jcmd <pid> JFR.start name=jit settings=profile duration=60s filename=jit-recording.jfr
~~~

Once the recording completes, open the file in JDK Mission Control. Depending on the version, you may see events such as:

- `jdk.Compilation`: information about compilation activity.
- `jdk.CompilerPhase`: certain compiler phases if the recording enables the corresponding event.
- `jdk.Deoptimization`: deoptimization events if the runtime and recording settings provide them.

JFR puts JIT events in the application's timeline context, such as CPU load, thread activity, allocations, and GC. Event names, fields, and detail levels vary by JDK; verify which events actually appear in the recording.

## 13. Tuning tiered compilation for experimentation

HotSpot provides several flags to inspect compilation behavior:

| Flag | Purpose |
|---|---|
| `-XX:+TieredCompilation` | Enables tiered compilation if supported by the runtime |
| `-XX:-TieredCompilation` | Disables tiered compilation |
| `-XX:TieredStopAtLevel=n` | Caps the highest tier the tiered policy is allowed to use |
| `-Xint` | Runs in interpreter mode without standard JIT compilation |
| `-Xcomp` | Instructs the JVM to compile methods before execution in HotSpot's experimental mode |

Exploration examples:

~~~bash
java -XX:TieredStopAtLevel=1 -jar service.jar
java -XX:TieredStopAtLevel=4 -jar service.jar
java -Xint -jar service.jar
~~~

These flags are useful for comparison or diagnostics, not for casual use in production. `-Xint` and `-Xcomp` markedly change how programs run; their results do not represent default configuration.

`TieredStopAtLevel` is a HotSpot flag whose level semantics depend on the active version's tiered policy. Do not treat these values as a portable API across JVMs.

## 14. Investigation workflow when an application fails to reach steady performance

When a service exhibits high initial latency or fluctuating performance after warmup, proceed as follows:

1. **Record runtime details:** JDK, JVM vendor/name/version, architecture, heap settings, GC, and compiler flags.
2. **Define the workload:** which requests run in warmup, which in measurement, and whether data/type distributions are representative.
3. **Observe compilation:** use `PrintCompilation` or JFR to identify hot methods, tiers, and compilation timing.
4. **Inspect profiling and inlining:** use `PrintInlining` or compiler events to understand why a code path was or was not optimized.
5. **Check for OSR and deoptimization:** see whether methods were compiled while loops were active or whether optimization assumptions frequently break.
6. **Check the code cache:** determine if the machine-code area is full or shows signs of compiler throttling.
7. **Measure with JMH or service workload:** separate warmup from measurement and use multiple forks for microbenchmarks.
8. **Cross-check GC and system:** JIT is not the sole cause of latency; GC, I/O, lock contention, CPU throttling, and background load can also contribute.
9. **Change one factor at a time:** adjust flags only with evidence and compare in the same environment.

An uncompiled method is not necessarily a bug. It may not be hot enough, may not benefit from compilation, may be constrained by compiler policy, or may not lie on a critical code path.

## 15. Common misconceptions

1. **"The JVM compiles the whole application at startup."** False. Many methods begin in the interpreter; only qualifying segments are JIT-compiled.
2. **"Every method must reach tier 4."** False. Infrequently used methods may not need C2.
3. **"Tiers 1, 2, 3, and 4 are `javac` optimization levels."** False. They are levels in HotSpot runtime tiered compilation.
4. **"A method is compiled only once."** False. It can be compiled across multiple tiers, have an OSR version, deoptimize, and be recompiled.
5. **"Deoptimization means the program has an error."** False. It is a valid recovery mechanism when optimization assumptions stop holding.
6. **"10 seconds of warmup stabilizes every application."** There is no universal duration. Warmup depends on workload, code, JDK, and environment.
7. **"The JIT optimizes solely from source code."** False. Runtime profiles of types, branches, and execution frequencies play a major role.
8. **"Inlining always makes programs faster."** Not always. Inlining has limits and can increase code cache or instruction footprint.
9. **"Disabling JIT measures interpreter speed in production."** Appropriate only for controlled experiments; that configuration differs greatly from standard runtime.
10. **"A faster microbenchmark means a faster service."** Not necessarily. Service performance also depends on allocations, GC, I/O, concurrency, caches, and request distribution.

## Conclusion

Tiered compilation allows HotSpot to start executing rapidly with the interpreter, use C1 for early compilation and profile collection, and use C2 to optimize genuinely hot methods. Invocation counters, backedge counters, and runtime profiles help the JVM decide when to compile. OSR moves active loops into machine code; speculative optimization accelerates common paths, while deoptimization lets the JVM return to a safe execution state when assumptions cease to hold.

Warmup is a process of accumulating profiles, compiling code, and stabilizing runtime state—not a fixed time interval. To evaluate performance, use representative workloads, separate warmup from measurement, use JMH for microbenchmarks, and observe the compiler via logs or JFR. Combining JIT data with GC, thread, and system metrics explains more accurately why an application has or has not reached steady-state execution.
