# The Role of the Interpreter in Startup and Execution Profiling

In the JVM, Java source is typically compiled into bytecode before the program runs. When a method is called for the first time, HotSpot can execute the bytecode using the **interpreter** while the runtime continues observing the program's behavior. Methods or loops that execute frequently can be placed into the JIT compilation queue. The compiler uses the collected information to generate more optimized machine code for common execution paths.

The interpreter therefore has two important roles. First, it allows the application to start executing without waiting for the JIT to compile the entire program. Second, it contributes to collecting execution data such as method invocation frequency, loop iteration frequency, object types passing through call sites, and branch behavior. This data serves as feedback for the JIT, helping the compiler decide where to optimize and what assumptions can be used.

In modern HotSpot, the interpreter, C1 compilation levels, and the C2 optimizing compiler typically coordinate via **tiered compilation**. Cold code can continue running in the interpreter; hot code can be compiled across tiers; long-running loops can transition to compiled code via On-Stack Replacement (OSR). When an optimization assumption is no longer true, the JVM can deoptimize and return to the interpreter or another execution level.

This lesson explains the path from startup to JIT, the types of profiles collected, how profiles influence compilation decisions, and how to observe them using unified logging, JFR, `jcmd`, and controlled experiments.

## Learning Objectives

After this lesson, you can:

1. Distinguish bytecode execution by the interpreter from execution of JIT-generated machine code.
2. Explain why the interpreter is useful during startup and warm-up.
3. Describe invocation counters, backedge counters, and method data profiles at a high level.
4. Distinguish runtime profiling for the JIT from profiling for developer performance analysis.
5. Explain tiered compilation and the common execution levels in HotSpot.
6. Describe how the JIT uses type profiles, branch profiles, and call-site profiles.
7. Explain hot methods, hot loops, and On-Stack Replacement.
8. Recognize deoptimization and the impact of speculative optimization.
9. Observe compilation, the code cache, and JFR events using JDK tools.
10. Design measurements to separate startup latency, warm-up, and steady-state performance.

## 1. How does the interpreter execute bytecode?

### 1.1. The JVM does not directly interpret Java source

Typically, the Java development flow consists of:

~~~text
Java source (.java)
       |
       | javac
       v
Class file (.class)
       |
       | class loading / linking
       v
Bytecode and metadata in the JVM
       |
       +----------------------------+
       |                            |
       v                            v
Interpreter                    JIT compiler
executes bytecode              compiles method/loop
       |                            |
       v                            v
Program result                 Native machine code
                                    |
                                    v
                              CPU executes
~~~

The JVM's interpreter works with bytecode in loaded and linked class files. It does not read Java source syntax like an interpreter for a scripting language.

Bytecode is the JVM's abstract instruction set, for example `iload`, `iadd`, `invokevirtual`, `getfield`, `if_icmpge`, and `areturn`. The interpreter carries out the semantics of each bytecode using runtime routines appropriate for the implementation.

### 1.2. The interpreter in HotSpot

HotSpot has an interpreter implemented with internal routines, often described as a template interpreter on many platforms. Each bytecode has a corresponding handler path to fetch operands, update the operand stack, manipulate local variables, access fields, invoke methods, or transfer control.

Example:

~~~java
static int sum(int a, int b) {
    return a + b;
}
~~~

The method's bytecode may have the conceptual form:

~~~text
iload_0
iload_1
iadd
ireturn
~~~

The interpreter performs those operations sequentially according to the virtual machine model. The CPU still executes the machine code of the interpreter; the difference is that the interpreter dispatches bytecode execution rather than the CPU running a machine-code version compiled specifically by the JIT for the `sum` method.

### 1.3. The interpreter needs method frames

When a method is called, the JVM creates or sets up a frame for that invocation. The frame contains local variables, the operand stack, and data needed for returning or handling exceptions. The interpreter uses the frame to execute bytecode.

~~~text
Java Thread
+-----------------------------------+
| Frame: caller                     |
| - local variables                 |
| - operand stack                   |
+-----------------------------------+
| Frame: callee                     |
| - local variables                 |
| - operand stack                   |
| - bytecode execution state        |
+-----------------------------------+
~~~

Each thread has its own stack. The interpreter updates frame state when running bytecode, calling another method, or returning. When the method finishes, that invocation's frame is popped from the stack according to JVM rules.

JIT code must also adhere to JVM frame and stack semantics. When deoptimization is needed, the runtime can reconstruct an appropriate frame state to resume execution in the interpreter.

### 1.4. The interpreter and JIT execute the same program together

The interpreter and JIT do not produce two different Java semantics. Both must preserve results according to the language and JVM specifications.

The main difference lies in how execution occurs:

| Interpreter | JIT compiled code |
|---|---|
| Dispatches execution bytecode by bytecode | CPU executes machine code generated for a method or loop |
| Can run code immediately before the method is compiled | Requires time and resources to compile |
| Useful for cold code or newly started execution | Can optimize hot code based on profiles |
| Incurs dispatch and runtime check overhead per bytecode | Can reduce dispatch overhead and apply inter-method optimizations |
| Collects certain counters/profiles for the JIT | Can continue generating profiles or use profiles for further optimization decisions |

Do not assume the JIT compiles every method. Infrequently called methods may continue running in the interpreter because the compilation cost is not worth the expected benefit.

## 2. Why is the interpreter important during startup?

### 2.1. The application does not need to wait for full compilation

An application may have thousands of classes and tens of thousands of methods, yet an initial request or startup flow invokes only a small fraction of them.

If the JVM had to compile every method before executing, startup would pay compilation costs even for code that might never be used. The interpreter lets the runtime start executing bytecode early and invest JIT compilation only in code with evidence of heavy use.

~~~mermaid
flowchart TD
    A["JVM starts"] --> B["Load and link required classes"]
    B --> C["Application starts calling methods"]
    C --> D["Interpreter executes bytecode"]
    D --> E["Collect counters and profiles"]
    E --> F{"Code hot enough per policy?"}
    F -->|No| D
    F -->|Yes| G["Enqueue method/loop for JIT compilation"]
    G --> H["C1 or C2 compiles"]
    H --> I["Subsequent calls use compiled code"]
~~~

The diagram illustrates a common path in HotSpot with tiered compilation. Exact timing and compilation levels depend on runtime policy, method type, compiler queue, and profile state.

### 2.2. Startup latency and steady-state throughput are two different goals

The interpreter reduces wait time before the program begins doing useful work, but it generally does not achieve the maximum throughput of JIT-optimized code.

A service can have the following phases:

1. **Startup:** the JVM creates the runtime, loads classes, initializes frameworks, and executes initial methods.
2. **Warm-up:** code paths are used repeatedly, counters/profiles accumulate, and the JIT compiles hot code.
3. **Steady state:** the workload is more stable; hot code paths may already be running as optimized machine code.
4. **Workload shift:** data types or code paths change, making old profiles less representative and causing the JVM to recompile or deoptimize.

A benchmark that measures only after warm-up may give results far different from first-request response time. Conversely, a benchmark that measures only startup may not reflect throughput after the JIT has optimized.

### 2.3. The interpreter can run cold code throughout the application lifecycle

Not every method becomes hot. A method that runs only once at startup may not be worth compiling. A rarely hit error-handling branch may remain in the interpreter. A plugin invoked only a few times may also fail to reach compilation thresholds.

This is an economic choice by the runtime: JIT compilation consumes CPU, code cache memory, and compiler thread time. Compiling code without sufficient payoff can degrade overall performance.

### 2.4. Fast startup does not mean zero JIT overhead

In tiered compilation, compiler threads can run in the background concurrently with the application. This avoids blocking application threads in many cases, but it still uses CPU and memory resources.

If the startup workload is very heavy, JIT compilation can compete for CPU with requests or initialization. For serverless environments, command-line tools, or short-lived jobs, warm-up and compilation overhead can account for a large proportion of total runtime.

You should measure startup time, time to reach target throughput, and resource consumption during warm-up.

## 3. What execution profiles does the interpreter collect?

### 3.1. Counters and profiles are runtime feedback

HotSpot can maintain method-level counters and profile structures attached to bytecodes/call sites. Invocation/backedge counters and detailed profiling data may reside in different runtime structures; they work together to answer questions such as:

During the interpreter phase, the runtime can update counters and profiles as corresponding bytecodes execute. With tiered compilation, instrumented C1 levels also continue collecting or enriching profiles. Therefore, feedback data accumulates across execution stages; not all profiles should be attributed solely to the interpreter.

- How frequently is the method called?
- How many times does a loop execute?
- Which branch is usually taken?
- What object types does a call site usually receive?
- Does a method call frequently receive the same receiver type?
- Is the code hot enough to invest in compilation?

This information is used by compiler policies and the JIT optimizer. Internal structures and update mechanisms vary across HotSpot versions.

### 3.2. Invocation counter

The invocation counter tracks how many times a method is called or the level of invocation-related activity. Counters help the runtime identify high-frequency methods.

Example:

~~~java
static int normalize(int value) {
    return Math.max(0, value);
}

for (int i = 0; i < 1_000_000; i++) {
    normalize(i);
}
~~~

The `normalize` method is called repeatedly many times. The runtime can identify it as a compilation candidate based on invocation activity and current policy.

There is no single fixed invocation threshold that applies to every method, every JDK, and every tier. Tiered policies can combine multiple counters, feedback, and queue state.

### 3.3. Backedge counter

A backedge is a control-flow branch that jumps back to an earlier position in the bytecode, typically appearing in loops.

~~~java
for (int i = 0; i < limit; i++) {
    process(i);
}
~~~

After each iteration, control flow returns to the loop check or body. The backedge counter helps the JVM detect a hot loop even when the method is called only once but contains a long-running loop.

This is why the JIT can optimize a running loop before its first method invocation completes, via OSR.

### 3.4. MethodData and bytecode-level profiles

HotSpot has an internal profiling structure commonly called MethodData (MDO). The MDO stores data attached to bytecodes or call sites, for example:

- Taken/not-taken branch frequencies.
- Receiver types at virtual/interface call sites.
- Certain type check or cast states.
- Information about call sites and common execution paths.

Invocation counters and backedge counters are method activity counters; they should not be equated with the entire contents of the MDO. Not every bytecode has the same kind of profile. Profiles may not exist yet, may lack sufficient samples, may be capped, or may become less representative when the workload changes.

### 3.5. Branch profile

Example:

~~~java
static int classify(int value) {
    if (value >= 0) {
        return value;
    }
    return -value;
}
~~~

If most input values are non-negative, the runtime may record that the `value >= 0` branch is frequently taken.

The JIT can leverage branch probabilities to lay out machine code, optimizing the common path and placing the infrequent path in a less disruptive position. This is profile-guided optimization; it does not change the result for the rare branch.

If the input distribution changes significantly after compilation, the branch profile assumption may no longer fit. The runtime can adjust or deoptimize when necessary.

### 3.6. Type profile at a call site

Consider:

~~~java
interface Renderer {
    void render();
}

static void draw(Renderer renderer) {
    renderer.render();
}
~~~

A call site may receive multiple implementations:

~~~java
draw(new SvgRenderer());
draw(new SvgRenderer());
draw(new SvgRenderer());
~~~

If the profile shows the call site usually receives `SvgRenderer`, the JIT can optimize based on the dominant receiver type. For a call site receiving multiple implementation types, the compiler must preserve correct handling paths for other types.

Type profiles can support:

- Devirtualization: turning a virtual call into a direct-target call path when the assumption is guarded.
- Inlining: embedding the callee method body into the caller if policy and conditions permit.
- Type check optimization.
- Branch optimization and elimination of some redundant checks.

The compiler must still guarantee correctness when a different receiver type appears. Speculative optimizations typically come with a guard or uncommon trap to handle cases where the assumption no longer holds.

### 3.7. Profiles are not a complete log of every execution

JIT profiles are internal data for optimization, not an audit log. They do not record every input, every invocation, or every branch in a way that can reconstruct exact business history.

Some profiles use aggregated counters or per-bytecode statistics. A sampling profiler like JFR has a different goal: sampling CPU activity, allocations, or events to assist operators with analysis.

It is important to distinguish:

| Data | Purpose | Example |
|---|---|---|
| JIT runtime profile | Helps the JVM decide and optimize compilation | Invocation/backedge counters, type/branch profiles |
| Sampling profiler | Helps developers find where CPU or allocations are spent | Execution samples, allocation samples in JFR |
| Application log/trace | Records business events and requests | Request ID, latency, errors, business events |

Internal JIT profiles should not be used in place of application telemetry or a profiler.

## 4. Tiered compilation: interpreter, C1, and C2

### 4.1. Why are multiple tiers needed?

Heavily optimizing JIT compilers generally require time and good profiles. However, waiting too long for machine code forces the application to run in the interpreter longer. Compiling with maximum optimization from the start can cause the JVM to spend excessive CPU on code that is not hot enough or lacks representative profiles.

HotSpot uses tiered compilation to balance this:

- The interpreter starts execution quickly.
- C1 compiles faster and can add instrumentation to gather profiles.
- C2 targets hot code, applying deeper optimizations based on profiles.

~~~mermaid
flowchart TD
    A["Level 0: Interpreter"] --> B{"Activity hot enough?"}
    B -->|No| A
    B -->|Yes| C["C1 compile"]
    C --> D{"Need deeper profile?"}
    D -->|Yes| E["C1 with instrumentation/profile"]
    E --> F{"Code remains hot?"}
    F -->|No| E
    F -->|Yes| G["C2 optimizing compile"]
    D -->|No| G
    G --> H["Optimized machine code"]
~~~

This is a simplified view. Actual tiered policy can transition between different levels, recompile methods, and use multiple criteria rather than a single linear threshold.

### 4.2. Common HotSpot compilation levels

In HotSpot with tiered compilation, the levels are commonly described as:

| Level | Common name | High-level purpose |
|---:|---|---|
| 0 | Interpreter | Executes bytecode |
| 1 | Simple C1 | Fast compilation, little or no full profiling |
| 2 | Limited-profile C1 | C1 collecting partial profiles |
| 3 | Full-profile C1 | C1 with instrumentation to collect richer profiles |
| 4 | C2 | Deeply optimizing compiler based on profiles and policy |

Names and details can differ across versions or builds. Not every method passes through all levels. A method can transition from interpreter to C1 then C2, or be compiled at a different level depending on policy.

### 4.3. C1: fast compilation and profiling

C1 (Client Compiler) generally prioritizes compilation speed and reasonable machine code quality. In tiered compilation, some C1 levels add instrumentation to collect profiles while code runs.

This produces data for C2 or subsequent compilations. C1 enables hot code to run faster than the interpreter while the JVM continues observing behavior.

### 4.4. C2: feedback-directed optimization

C2 (Server Compiler) typically applies deeper optimizations to hot code. Optimizations may include:

- Method inlining.
- Devirtualization.
- Loop optimizations.
- Range check elimination.
- Escape analysis and scalar replacement.
- Dead code elimination.
- Constant folding and strength reduction.
- Profile-guided branch optimization.

Whether each optimization applies depends on the code, profiles, compiler flags, and version. C2 does not guarantee that every method is inlined or every object is scalar-replaced.

### 4.5. Tiered compilation has no single hotness threshold

A method is compiled when the policy judges the expected payoff to be large enough. The decision can depend on:

- Invocation counter.
- Backedge counter.
- The method's current tier.
- Collected profiles.
- Compiler queue and compiler thread resources.
- Method state and compilation type.
- Version-specific internal policies.

Therefore, one should not teach that "after 10,000 calls every method is compiled by C2." Actual thresholds vary by tiered policy, JDK, runtime flags, and workload.

## 5. Hot methods, hot loops, and On-Stack Replacement

### 5.1. Hot method

A hot method is a method executed frequently enough for the runtime to consider compilation. A method can become hot because it is called repeatedly across many requests or from an outer loop.

Example:

~~~java
for (Request request : requests) {
    validate(request);
    handle(request);
}
~~~

If `validate` or `handle` is called continuously, it can become a JIT candidate.

### 5.2. Hot loop

A method may be called only once while its inner loop runs for millions of iterations:

~~~java
static long calculate(int[] values) {
    long total = 0;

    for (int value : values) {
        total += transform(value);
    }

    return total;
}
~~~

The invocation counter of `calculate` may remain low, but the loop's backedge counter rises rapidly. The runtime may decide to compile the loop based on that activity.

### 5.3. What is OSR?

On-Stack Replacement (OSR) allows the JVM to transition a method currently running in the interpreter to a compiled machine-code version at a safe point within a loop, without waiting for the method to finish and be called again.

~~~text
Method starts
     |
     v
Interpreter executes loop
     |
     v
Backedge counter increments
     |
     v
Loop becomes hot
     |
     v
JIT compiles OSR version
     |
     v
At OSR entry point:
transfer running state to machine code
     |
     v
Loop continues in compiled code
~~~

OSR is especially useful for batch processing, large data processing, or algorithms with long loops. Without OSR, a very long-running loop might have to stay in the interpreter until the method returns before compiled code can be used.

### 5.4. OSR versions and normal entries are not the same

The JIT can generate an OSR version with an entry point corresponding to a position inside the loop. It is not necessarily identical to the version of the method compiled for fresh calls from the beginning of the method.

A method can have both normal-entry compiled code and OSR-compiled code. Compilation logs often display OSR markers or BCI (bytecode index) information to distinguish them.

### 5.5. Observing OSR

You can enable compilation logs:

~~~bash
java -Xlog:jit+compilation=debug -jar app.jar
~~~

The log can show the compiled method, tier, and OSR details depending on the version. Check available tags with:

~~~bash
java -Xlog:help
~~~

Do not rely on a specific log string as a stable API; format and detail levels vary by build.

## 6. How does the JIT use profiles to optimize?

### 6.1. Inlining based on call-site profiles

Inlining replaces a method call with the callee's body when the compiler judges it beneficial. This reduces call overhead and unlocks cross-method optimization opportunities.

~~~java
static int square(int x) {
    return x * x;
}

static int calculate(int x) {
    return square(x) + 1;
}
~~~

If `square` is small and the call site is hot enough, the compiler can inline `square` into `calculate`. The compiler can then further simplify the expression.

Inlining depends on method size, call-site frequency, profiles, complexity, and compiler budgets. Not every small method call is inlined.

### 6.2. Devirtualization

For virtual calls, the JVM normally determines the implementation based on the receiver's runtime type. If the profile indicates one dominant type, the JIT can emit a guard checking the receiver type and then directly invoke the known implementation.

If a different receiver type appears, the guard may fail and the runtime branches to an uncommon trap/deoptimization or a more general handling path.

### 6.3. Branch optimization

If a profile shows a branch is frequently taken, the compiler can arrange machine code so the common path runs more efficiently. The rare branch must still preserve exact semantics.

For example, in a parser, most inputs are valid. The compiler can optimize the valid parsing path and keep the error branch on a less favored path if profiles and other conditions allow.

### 6.4. Escape analysis and scalar replacement

Profiles by themselves do not prove whether an object escapes. The compiler analyzes reference flow and usage scope to determine whether an object's allocation can be eliminated or replaced by scalar values.

~~~java
final class Pair {
    final int x;
    final int y;

    Pair(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceLike(int x, int y) {
    Pair pair = new Pair(x, y);
    return pair.x * pair.x + pair.y * pair.y;
}
~~~

If the compiler proves `Pair` does not escape the method scope and requires no observable object identity, it can scalar-replace the object in some cases. Heap allocation may then be eliminated.

This optimization depends on the compiler and context; `new` in source code does not guarantee a physical heap object is always allocated after JIT compilation.

### 6.5. Profiles can diverge from a new workload

Suppose during warm-up a call site receives only `SvgRenderer`. The JIT optimizes based on that type profile. After deployment, traffic starts sending `PdfRenderer` and `HtmlRenderer` as well.

The old assumption may no longer fit. The JVM can:

- Execute the guard-failure path.
- Deoptimize the compiled code.
- Update the profile.
- Recompile with the new profile or a more general strategy.

This explains why warming up with non-representative data can produce poor profiles for production.

## 7. Deoptimization and returning to the interpreter

### 7.1. Why is deoptimization needed?

The JIT can optimize based on profile-supported assumptions. For example:

- A call site almost always receives one receiver type.
- A branch almost never occurs.
- A class hierarchy is assumed stable under a dependency mechanism.
- Certain runtime conditions can be verified with a guard.

When an assumption no longer holds or the runtime encounters an uncommon path, compiled code may no longer be an appropriate execution path.

Deoptimization allows the JVM to exit compiled code and reconstruct execution state suitable for the interpreter or another execution level.

### 7.2. Uncommon trap

An uncommon trap is a compiler/runtime mechanism used to divert rare cases out of the main optimized path. When a trap triggers, the JVM can deoptimize the frame and continue handling in the interpreter or recompile after collecting more profile data.

For example, a method optimized for one common receiver type receives a new type. A failed guard can trigger an uncommon trap path.

Not every guard failure triggers application-wide deoptimization. Scope and handling depend on location, compiler, and code state.

### 7.3. Deoptimization does not mean the JVM is broken

Deoptimization is a normal mechanism of adaptive optimization. The JVM prioritizes fast code when assumptions hold and retains the ability to fall back to a general path when needed.

A few deoptimizations can be normal. If deoptimization occurs repeatedly in a hot method, the profile may be unstable or the workload may be shifting frequently. Observe logs/JFR and measure impact rather than treating every deoptimization as a bug.

### 7.4. After deoptimization, a method can be recompiled

As the runtime gathers updated profiles or conditions stabilize, the method can become a compilation candidate again. The JIT is an adaptive system throughout the process lifetime, not a one-time immutable compilation step.

## 8. Interpreter, warm-up, and benchmarking

### 8.1. Why are Java benchmarks easy to get wrong?

If a benchmark starts measuring right after JVM launch, many methods may still be in the interpreter or C1. Results may reflect startup/warm-up instead of steady state.

If a benchmark runs for too long, the workload might produce a profile different from production. If a benchmark uses only one data type, the JIT may aggressively optimize solely for that type.

### 8.2. Warm-up should resemble the real workload

A good warm-up should represent:

- Realistic input kinds.
- Object type distribution.
- Branch ratios.
- Call paths and concurrency.
- Data sizes.
- Features used in production.

Warming up by calling a single method with one fixed input can produce an overly narrow profile.

### 8.3. Use JMH for microbenchmarks

For Java microbenchmarks, use the Java Microbenchmark Harness (JMH) instead of writing custom timing loops with `System.nanoTime()`.

Example skeleton:

~~~java
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
public class SumBenchmark {
    private int[] values;

    @Setup
    public void setup() {
        values = new int[1024];
        for (int i = 0; i < values.length; i++) {
            values[i] = i;
        }
    }

    @Benchmark
    public long sum() {
        long total = 0;
        for (int value : values) {
            total += value;
        }
        return total;
    }
}
~~~

JMH manages forks, warm-up iterations, measurement iterations, and benchmark details to reduce common biases.

Do not treat the result of a microbenchmark as a conclusion about the entire application. Integration benchmarks or production-like workloads are needed when questions involve startup, tail latency, GC, or contention.

### 8.4. Separate the quantities being measured

| Quantity | Meaning | How to observe |
|---|---|---|
| Startup time | From launch until the application is ready | Startup timestamp, readiness signal |
| First-request latency | Latency of the first request | Application trace/metrics |
| Warm-up duration | Time to reach stable performance | Throughput/latency over time |
| Compilation activity | Methods/loops compiled by the JIT | JIT logs, JFR compilation events |
| Steady-state throughput | Processing capacity after warm-up | Load test/JMH |
| Tail latency | p95/p99 across each phase | Metrics/tracing |

Do not use average throughput to mask first-request latency or p99 during compilation.

## 9. Observing the interpreter and JIT with JVM logging

### 9.1. Viewing compilation logs

On HotSpot with unified logging:

~~~bash
java -Xlog:jit+compilation=debug -jar app.jar
~~~

The log can show:

- Compiled methods.
- Compilation level.
- Normal-entry versus OSR compilation.
- Compiler task start/completion.
- Certain version-dependent compilation statuses.

If a tag or level is not supported, check:

~~~bash
java -Xlog:help
~~~

### 9.2. PrintCompilation

Some environments still use:

~~~bash
java -XX:+PrintCompilation -jar app.jar
~~~

`PrintCompilation` displays compilation information in HotSpot's format. It is useful output for learning and diagnostics, though the format can differ across JDKs and should not be parsed as a stable protocol.

### 9.3. Observing inlining

You can try:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining -jar app.jar
~~~

Depending on the HotSpot version, output indicates whether the compiler inlined or rejected inlining certain methods along with reasons. Diagnostic flags can change and generate large amounts of output; enable them only in environments needing analysis.

### 9.4. Detailed XML compilation logs

HotSpot may support:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation -XX:LogFile=hotspot-compilation.xml -jar app.jar
~~~

This log can contain detailed information about compilation, inlining, deoptimization, and dependencies. The file can grow large; limit recording duration and use appropriate analysis tools.

## 10. Observing with JFR and jcmd

### 10.1. JFR compilation events

Java Flight Recorder can record compilation-related events, such as `jdk.Compilation` and certain compiler phase/inlining events depending on the JDK.

Start a recording:

~~~bash
jcmd PID JFR.start name=jit-observation settings=profile duration=60s filename=jit.jfr
~~~

After the recording completes, view the summary:

~~~bash
jfr summary jit.jfr
~~~

You can print compilation events if the recording and JDK include them:

~~~bash
jfr print --events jdk.Compilation jit.jfr
~~~

Event names and detail levels depend on the JDK. Use recording metadata to confirm whether an event exists:

~~~bash
jfr metadata --input jit.jfr
~~~

JFR helps correlate compilation activity with time, threads, compilers, and workload. Not every default recording enables all compiler events; check the configuration.

### 10.2. Viewing the compiler queue and code cache

Some HotSpot builds provide diagnostic commands:

~~~bash
jcmd PID Compiler.codecache
jcmd PID Compiler.queue
~~~

- `Compiler.codecache` reports the status of the compiled machine-code storage area.
- `Compiler.queue` can display work waiting for a compiler.

Available commands can differ by version and VM. Before using them, check:

~~~bash
jcmd PID help
~~~

If a command is unavailable, use JIT logs/JFR and commands supported by the current runtime.

### 10.3. What is the code cache?

Machine code generated by the JIT must be stored in the code cache. The code cache has a bounded size and is managed by the JVM. When the code cache nears full or has partitioning issues, compilation can be throttled or stopped under certain conditions.

You can observe:

- Used and free code cache.
- Compilation activity over time.
- Number of compiled methods.
- Warnings related to the code cache.

Do not increase `ReservedCodeCacheSize` merely because a metric looks high. Check logs, compiler queue, workload, and JDK version before tuning.

## 11. Execution modes for experimentation

### 11.1. -Xint

~~~bash
java -Xint -jar app.jar
~~~

`-Xint` instructs the JVM to run in interpreted mode, disabling JIT compilation under this mode. It is useful for comparing interpreter cost or diagnosing JIT-dependent behavior.

Do not use `-Xint` results as representative of default production performance.

### 11.2. -Xmixed

~~~bash
java -Xmixed -jar app.jar
~~~

`-Xmixed` lets the JVM combine the interpreter and JIT. This is the common mode in HotSpot and is usually the default in modern server/client environments, though you should verify the specific runtime.

### 11.3. -Xcomp

~~~bash
java -Xcomp -jar app.jar
~~~

`-Xcomp` tells the JVM to prioritize compiling methods when they are invoked under this compilation mode. It does not mean every bytecode in every class is compiled before the application starts.

This mode can drastically change startup, profiles, and runtime behavior. It is primarily useful for certain experiments/diagnostics, not as a general optimization setting.

### 11.4. -Xbatch

~~~bash
java -Xbatch -jar app.jar
~~~

`-Xbatch` makes compilation run synchronously instead of relying on background compiler threads as in the default mode. It can be helpful for observing compilation more clearly, but it can increase application thread wait times and alter latency.

### 11.5. TieredStopAtLevel

HotSpot may allow limiting tiered compilation levels using a flag:

~~~bash
java -XX:TieredStopAtLevel=1 -jar app.jar
~~~

This example caps compilation at level 1 in HotSpot with tiered compilation. Valid values and meanings depend on the version/runtime. Check `PrintFlagsFinal` or `jcmd VM.flags` before using it.

Do not choose a level by name alone. Understand the trade-offs among compilation time, machine-code quality, profiling, and steady-state performance.

## 12. Practice: observing a method from interpreter to JIT

### 12.1. Create a program with a hot method and a long loop

~~~java
public class InterpreterJitDemo {
    static int transform(int value) {
        if ((value & 1) == 0) {
            return value * 3 + 1;
        }
        return value * 2 - 1;
    }

    static long run(int rounds) {
        long total = 0;

        for (int i = 0; i < rounds; i++) {
            total += transform(i);
        }

        return total;
    }

    public static void main(String[] args) {
        int rounds = args.length == 0
                ? 20_000_000
                : Integer.parseInt(args[0]);

        long started = System.nanoTime();
        long result = run(rounds);
        long elapsed = System.nanoTime() - started;

        System.out.println("result = " + result);
        System.out.println("elapsed ms = " + elapsed / 1_000_000.0);
    }
}
~~~

Compile:

~~~bash
javac InterpreterJitDemo.java
~~~

### 12.2. Run with compilation logging

~~~bash
java -Xlog:jit+compilation=debug InterpreterJitDemo
~~~

Observe whether `run` and `transform` are compiled, at which level, and whether there is an OSR compilation for the loop. The compiler may inline `transform` into `run`; in that case `transform` will not necessarily appear as a standalone compilation even though its body executes within `run`'s machine code.

Not every run produces identical logs because compilation policy, JDK, CPU, and runtime state may differ.

### 12.3. Compare interpreted and mixed mode

~~~bash
java -Xint InterpreterJitDemo
java -Xmixed InterpreterJitDemo
~~~

Run multiple times in comparable environments. Record:

- Time from launch to result.
- Method execution time.
- Compilation logs.
- CPU usage.
- Whether the computed results match.

`-Xint` is typically significantly slower on long repetitive arithmetic workloads, though the exact difference depends on the code and JVM. Do not draw conclusions from a single run.

### 12.4. Separate warm-up from measurement

Try splitting the workload into multiple batches and recording the time of each batch. If JIT compilation occurs during the initial batches, times may gradually decrease and then stabilize.

~~~java
for (int batch = 0; batch < 10; batch++) {
    long start = System.nanoTime();
    long result = run(rounds);
    long elapsed = System.nanoTime() - start;

    System.out.printf(
        "batch=%d result=%d elapsedMs=%.3f%n",
        batch,
        result,
        elapsed / 1_000_000.0
    );
}
~~~

This is an intuitive demonstration, not a scientific benchmark. Manual measurement can be affected by dead-code elimination, OS scheduling, GC, CPU frequency, and other factors. Use JMH for microbenchmarks requiring accurate comparisons.

### 12.5. Observe JFR

In another terminal, find the PID and start a recording:

~~~bash
jcmd -l
jcmd PID JFR.start name=jit settings=profile duration=60s filename=jit.jfr
~~~

After the recording completes:

~~~bash
jfr summary jit.jfr
jfr print --events jdk.Compilation jit.jfr
~~~

If events do not appear, check metadata and recording settings. Java Mission Control can be used to inspect compilation events along a timeline.

## 13. Reading results and interpreting them accurately

### 13.1. Method does not appear in the compilation log

This does not automatically mean the JIT is broken. Possibilities include:

- The method is not hot enough yet.
- The method was not invoked in the workload.
- The method was inlined into its caller and therefore has no separate compilation as expected.
- The method is ineligible for compilation or not chosen by compiler policy.
- Compilation logging does not have the right tag/level enabled.
- Recording started after compilation already took place.
- The runtime is in interpreted mode or tier-capped.

Check the workload, flags, logs from startup, and call paths before drawing conclusions.

### 13.2. Compilation occurs but throughput does not increase

Possible reasons:

- The method is not the primary bottleneck.
- Compilation level is low or optimizations are not deep enough.
- The workload is bound by I/O, locks, or memory bandwidth.
- Compilation increases CPU contention during warm-up.
- Code is deoptimized or the profile changes.
- GC/allocation overhead outweighs JIT gains.

The JIT improves only the code it optimizes. If the bottleneck is in the database, network, or lock contention, compiling a method faster may not noticeably improve request latency.

### 13.3. Compilation queue grows

If the compiler queue grows persistently, there may be more hot methods than compiler threads can handle, or the workload recently shifted. Check:

- Compilation rate.
- CPU allocated to compiler threads.
- Code cache.
- Number of hot methods.
- Warm-up workload.
- JIT logs and JFR compilation events.

Do not immediately increase compiler threads; compiler threads also compete for CPU with application threads.

### 13.4. Frequent deoptimizations

Check the method, trap reason, profile, and workload. The type profile may be unstable, the class hierarchy may be changing, a rare branch may occur more often than expected, or a speculative assumption may no longer fit.

A few deoptimizations are normal. Treat them as an issue only when they cause compilation churn, increased CPU, or measurable latency degradation.

## 14. Factors affecting profiles and warm-up

### 14.1. Input distribution

If warm-up uses data of only one type while production uses multiple types, the type profile may not be representative. Warm up with a data distribution close to reality.

### 14.2. Call-site polymorphism

A call site receiving one implementation is generally easier to optimize than one receiving multiple implementations. When new plugins or configurations are enabled, profiles can change.

### 14.3. Class loading and class hierarchy

The JIT can rely on class hierarchy information. When new classes are loaded or dependencies change at runtime, certain assumptions may need invalidation or deoptimization.

### 14.4. Thread count and concurrency

A single-threaded workload may produce a different profile from a multi-threaded workload. Contention, scheduling, and allocation rates can change method hotness and how much CPU the compiler gets.

### 14.5. Process lifetime

A job that runs for only 2 seconds may finish before the JIT reaches steady state. A server running for days has plenty of time to profile and optimize, though workload shifts over time can force profiles to adapt.

### 14.6. CPU and deployment environment

CPU model, instruction set, container CPU quota, frequency scaling, and thermal throttling all affect both execution and compilation speed. Do not compare warm-up across two environments without recording hardware and CPU limits.

## 15. Common misconceptions to avoid

1. **Assuming the interpreter directly runs Java source.** The interpreter executes bytecode loaded into the JVM.
2. **Assuming every method is compiled at startup.** The JIT generally focuses on sufficiently hot code; cold code can remain in the interpreter.
3. **Assuming the interpreter is only a fallback when JIT fails.** It is a normal component of the execution pipeline and helps applications start quickly.
4. **Assuming interpreter profiles are a complete developer profiler.** Internal profiles primarily serve compiler policies and optimization.
5. **Assuming the invocation counter is the sole criterion for compilation.** Backedges, tiers, profiles, queues, and policies also play a role.
6. **Assuming a fixed invocation threshold applies to every JDK.** Tiered policies and thresholds vary by runtime.
7. **Assuming C1 and C2 are mutually exclusive modes.** Tiered compilation can use multiple levels sequentially in the same process.
8. **Assuming a method must return before being JIT-compiled.** OSR allows transitioning a running loop to compiled code.
9. **Assuming OSR-compiled methods are always identical to normal-entry compiled methods.** OSR has an entry point and frame state matching a position inside the loop.
10. **Assuming JIT profiles record every input.** Profiles are statistical data, not a complete log.
11. **Assuming JIT-compiled code never returns to the interpreter.** Deoptimization can reconstruct state and resume execution in the interpreter.
12. **Assuming deoptimization is always a bug.** It is a normal mechanism for handling optimization assumptions that no longer hold.
13. **Assuming JIT compilation always makes an application faster immediately.** Compilation consumes CPU and can increase warm-up latency.
14. **Assuming a hand-written loop benchmark reflects production performance.** Warm-up, dead-code elimination, GC, and workload distribution can skew results.
15. **Assuming JFR always enables every compilation event.** Event availability and recording settings depend on the JDK.
16. **Assuming any method missing from PrintCompilation never ran.** The method may have been inlined, may not be hot enough, or the log may not have captured that time window.
17. **Assuming increasing compiler threads always improves startup.** Compiler threads also consume CPU and can contend with application threads.
18. **Assuming -Xint is a default performance comparison configuration.** It is a diagnostic/comparison mode, not representative of standard HotSpot configuration.
19. **Assuming -Xcomp compiles the entire program before running.** It changes compilation timing when methods are called, not an AOT build of the whole application.
20. **Assuming the code cache is just part of the Java heap.** The code cache is a separate machine-code management region in the JVM.

## Conclusion

The interpreter lets the JVM execute bytecode immediately when a method is invoked, helping applications start without waiting to compile the entire program. During execution, the runtime collects invocation/backedge counters and profiles such as branch or receiver types. This serves as feedback for compiler policies to identify hot code and for the JIT to select appropriate optimizations.

HotSpot can combine the interpreter with multiple C1/C2 levels through tiered compilation. Hot methods are compiled per policy; hot loops can transition mid-execution via OSR. When optimization assumptions no longer hold, deoptimization lets the JVM fall back to a general execution state and continue adapting.

When investigating startup or performance, separate startup latency, warm-up, compilation activity, and steady-state throughput. Use JIT logging to observe methods/OSR, JFR to correlate compilation alongside workload, `jcmd` to inspect the compiler queue/code cache, and JMH for controlled benchmarks. The interpreter is not merely an initial execution path; it is part of an adaptive execution system that helps the JVM balance startup time, compilation cost, and long-term performance.
