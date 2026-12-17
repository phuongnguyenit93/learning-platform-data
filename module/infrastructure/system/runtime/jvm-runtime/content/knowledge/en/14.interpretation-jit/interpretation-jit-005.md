# On-Stack Replacement and Optimizing Executing Loops

A Java method can start running in the interpreter yet become hot enough while the thread is still inside that method. The most obvious case is a very long-running loop: the method is called only once, while the branch jumping back to the top of the loop executes millions of times. If the JVM waited for the method to finish before using compiled machine code, the current loop would not benefit from the JIT.

**On-Stack Replacement (OSR)** solves this situation. The JVM can compile a version of the method targeting the active execution point inside the loop, then transfer the execution state sitting on the stack into the compiled machine code without waiting for the method to return. OSR lets the remainder of the loop execute in optimized machine code within the current invocation itself.

OSR is commonly discussed in HotSpot and is a JIT implementation detail, not a requirement mandated by the JVM specification in the same way for every implementation. Understanding its benefits and limits requires grasping hotness profiling, loop backedges, OSR entry points, frame transition, deoptimization, and how to observe compilation at runtime.

## 1. Why is OSR needed?

### 1.1 Normal JIT and an active method

The JVM can execute bytecode using the interpreter first. While running, the runtime collects data such as method invocation counts, loop backedge counts, and type/call-site behavior. When a method becomes hot enough, the JIT compiler can compile it into machine code and install the result in the Code Cache.

For a method called many times, subsequent calls can enter the compiled version at its normal entry point. However, if a method is executing a long loop in the interpreter, compiling the method for future calls does not automatically switch the current call to machine code.

Example:

```java
static long sum(int limit) {
    long result = 0;
    for (int i = 0; i < limit; i++) {
        result += i;
    }
    return result;
}
```

If `sum(1_000_000_000)` is called only once, the method invocation counter may not be high. Nevertheless, the loop executes very many backward jumps to the start of the loop. HotSpot can recognize that the loop backedge is hot enough and request OSR compilation while the `sum` call is still active.

### 1.2 OSR transitions the running invocation

OSR lets the JVM transition from current execution state to compiled machine code at a safe transition point, typically tied to a loop backedge. The JVM must transfer the exact state needed by the invocation:

- Values of live parameters and local variables.
- Temporary values on the operand stack if present at the transition point.
- The bytecode index (BCI) corresponding to the continuation point.
- Monitor/lock state and required object reference information.
- Metadata so GC, exception handling, and deoptimization can interpret frame state.

Thus, the loop does not restart from the beginning and completed computations are not lost. The JVM resumes from the state corresponding to the transition point within the same logical method invocation.

### 1.3 OSR is not hot reload

OSR does not replace a loaded class, reload a JAR, or swap a method implementation at the application level. It is a mechanism for transitioning the execution state of an active frame to a compiled version of code.

OSR also does not mean every hot method needs OSR. A method can be compiled for normal entry before being invoked next. OSR is particularly valuable when a method runs for a long time and becomes hot inside a loop.

## 2. Loop backedges and how the JVM detects hot loops

### 2.1 What is a backedge?

In bytecode, a loop typically has a control-flow branch jumping back to a smaller offset than the current offset. This backward branch is called a **backedge**. It is a natural signal for the runtime to count how many loop iterations have executed.

Example:

```java
static int countPositive(int[] values) {
    int count = 0;
    for (int i = 0; i < values.length; i++) {
        if (values[i] > 0) {
            count++;
        }
    }
    return count;
}
```

Simplified bytecode may have the structure:

```text
iconst_0
istore_1             // count = 0
iconst_0
istore_2             // i = 0
loop:
    iload_2
    aload_0
    arraylength
    if_icmpge end
    ...               // read values[i], check and increment count
    iinc 2, 1
    goto loop         // backedge
end:
    iload_1
    ireturn
```

Actual offsets and opcodes depend on the compiler. The key feature to spot is the `goto loop` jump returning to an earlier part of the bytecode. In HotSpot, branch/backedge counters help estimate loop hotness.

### 2.2 Invocation counter and backedge counter

HotSpot can track multiple hotness signals, including:

- **Invocation count:** number of times the method is invoked.
- **Backedge count:** number of times control flow returns to a loop point.
- **Profiling data:** receiver types at call sites, which branches are usually taken, exception frequencies, and other runtime data.

Two methods with the same invocation count can have vastly different activity levels. Method A is called 100,000 times running only a few instructions each time; method B is called once but runs a billion-iteration loop. Backedge count helps the JVM detect that method B has a hot loop despite its low invocation count.

### 2.3 Compilation thresholds are not a fixed constant for all applications

HotSpot uses compilation thresholds and policies that depend on tiered compilation, profiles, method size, compiler load, JDK version, and JVM flags. Do not teach a `CompileThreshold` number as a universal rule across all runtimes.

Factors that can influence the decision include:

- Hotness level of the method or loop.
- Whether the method is too large or structurally difficult to optimize.
- Whether the compiler queue is busy.
- Whether profile data is sufficiently reliable.
- Which tier the code is already compiled at.
- Whether the Code Cache has enough space for a new nmethod.

When you need to understand actual decisions, enable compilation logs or record JFR rather than inferring from an internet default threshold.

## 3. OSR in tiered compilation

### 3.1 Interpreter, C1, and C2

In HotSpot with tiered compilation, the pipeline typically has multiple levels:

| Component | High-level role |
|---|---|
| Interpreter | Executes bytecode and collects initial counters/profiles. |
| C1 (client compiler) | Compiles faster; can generate code at profiling or lightly optimized tiers. |
| C2 (server compiler) | Uses profiles to perform stronger optimizations, typically at higher compilation cost. |
| Code Cache | Stores compiled machine-code versions (nmethods) and related metadata. |

Specific tier levels and usage vary across HotSpot versions and configurations. Not every application passes through the exact same tier sequence.

### 3.2 OSR compilation has a distinct entry

A method can have a normal compiled-entry version to accept new calls and an OSR version compiled to resume from a BCI inside the method. An OSR entry is bound to a specific bytecode offset, usually where a loop became hot enough.

This matters when reading compilation logs: a compilation line marked OSR does not necessarily mean the method is compiled for all entry paths. It shows the runtime produced a version able to accept state from an active frame at a specific bytecode offset.

### 3.3 Conceptual execution sequence

```mermaid
flowchart TD
    A[Thread starts executing method] --> B[Interpreter executes bytecode]
    B --> C[Count invocations and loop backedges]
    C --> D{Loop hot enough?}
    D -- Not yet --> B
    D -- Yes --> E[Request JIT OSR compilation at BCI]
    E --> F[Compiler builds OSR nmethod]
    F --> G[OSR code installed into Code Cache]
    G --> H[Reach safe transition point]
    H --> I[Transfer frame state to machine code]
    I --> J[Continue loop in compiled code]
```

In practice, the compiler can work asynchronously. The application thread may continue in the interpreter while compilation takes place; switching to OSR code occurs once the code is ready and the thread passes an appropriate transition point.

## 4. Frame state transfer during OSR

### 4.1 Why is frame transfer the hard part?

The interpreter and compiled machine code represent execution state differently. The interpreter may use a frame structure with explicit local variable slots and an operand stack. Machine code may keep variables in registers, spill some values onto the native stack, and eliminate intermediate variables no longer needed.

When transitioning from the interpreter to OSR code, the JVM must map live Java state to the locations expected by compiled code. The compiler must know which values must be preserved at the OSR entry and how each value is represented.

Example:

```java
static long checksum(byte[] data) {
    long sum = 0;
    int index = 0;

    while (index < data.length) {
        sum += data[index] & 0xff;
        index++;
    }
    return sum;
}
```

At a backedge, state may include `data`, `sum`, `index`, and temporary values. OSR code must continue with those exact values. If `index` is currently 500,000, the compiled loop resumes from the corresponding position; it does not re-process the 500,000 bytes already handled.

### 4.2 BCI and OSR entry

**Bytecode index (BCI)** is the instruction position in a method's bytecode. OSR compilation attaches to a resumable BCI, usually at a loop header/backedge. The compiler creates a special entry to receive the interpreter frame's state at that position.

A method with multiple loops or multiple hot spots may need separate compilation decisions. Do not view OSR as an arbitrary jump from the interpreter into the middle of random machine code; the transition point must have matching metadata and state mapping.

### 4.3 Safepoints and transition points

HotSpot uses safepoints to coordinate runtime operations requiring observable thread state, such as GC or certain execution transitions. Loop backedges are often places with polling/checks suitable for the runtime to inspect requests and perform necessary work.

OSR handoff occurs at a point where the JVM can safely transfer state. Do not assume a thread paused at any arbitrary bytecode offset can immediately transition to compiled code.

## 5. Example of observing OSR with HotSpot

### 5.1 Test program

```java
public class OsrDemo {
    static long sum(long limit) {
        long result = 0;
        for (long i = 0; i < limit; i++) {
            result += (i ^ (i >>> 3));
        }
        return result;
    }

    public static void main(String[] args) {
        long limit = args.length == 0
                ? 2_000_000_000L
                : Long.parseLong(args[0]);

        long start = System.nanoTime();
        long result = sum(limit);
        long elapsed = System.nanoTime() - start;

        System.out.println("result=" + result);
        System.out.println("elapsedMs=" + elapsed / 1_000_000.0);
    }
}
```

The `sum` method is called only once, yet the loop can run for a very long time. With HotSpot and appropriate JIT configuration, the backedge count can trigger OSR compilation while `sum` is still running.

This is a mechanism-demonstration program, not a reliable performance benchmark. Results depend on CPU, JDK, collector, tiered compilation, machine load, and JVM startup conditions.

### 5.2 Enable compilation logs

On HotSpot, you can use:

```bash
java -XX:+PrintCompilation OsrDemo
```

Or Unified Logging on JDKs supporting the corresponding tag:

```bash
java -Xlog:jit+compilation=debug OsrDemo
```

Log format changes across versions. In HotSpot's `PrintCompilation` output, the `%` symbol typically marks an OSR compilation. An illustrative line may look like:

```text
...  %  ...  OsrDemo::sum @ 4 (.. bytes)
```

The `@ 4` part is an illustrative BCI for the OSR entry. Do not rely on the exact column, tier, or offset in the example; read the logs of the JDK you are running.

### 5.3 Distinguishing OSR compilation and normal compilation

Compilation logs may show a method compiled for normal entry and a separate compilation marked OSR. That is not two copies of a class file. They are different machine-code/entry versions for the same method, managed by the runtime in the Code Cache.

If a method is called repeatedly with a short loop each time, normal compilation benefits subsequent calls. If a single call has a very long loop, OSR can help that exact call transition to compiled code.

## 6. Loop optimizations the JIT can apply

OSR moves a running loop into compiled code. Once in machine code, the JIT can leverage profiles and static analysis to optimize the loop. The optimizations below depend on compiler, CPU architecture, JDK, and bytecode shape; not every loop receives all optimizations.

### 6.1 Loop-invariant code motion

Expressions that do not change across loop iterations can be hoisted outside the loop if the compiler proves moving them preserves semantics:

```java
double calculate(double[] values, double factor) {
    double total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i] * Math.PI * factor;
    }
    return total;
}
```

`Math.PI` and `factor` remain constant inside the loop. The JIT can hoist invariant calculations outside or combine them, depending on representation and optimization capability.

### 6.2 Induction variables and strength reduction

Loop variables such as `i` typically advance steadily on each iteration. The compiler identifies induction variables to simplify address calculations, condition checks, and expressions depending on `i`.

For example, instead of recomputing an expensive multiplication on every iteration, the compiler may update an address or offset using addition if semantically equivalent and safe.

### 6.3 Bounds-check elimination and range-check elimination

Java array accesses require bounds checks. For loops with clear patterns:

```java
long sum(int[] values) {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
```

The JIT can prove `i` always stays within valid bounds and eliminate or coalesce bounds checks. If the loop mutates the index in complex ways, calls methods with side effects, or has hard-to-prove conditions, bounds checks may remain.

### 6.4 Loop unrolling

Loop unrolling duplicates the loop body so each iteration processes multiple elements, reducing branch and control-variable update overhead:

```java
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
```

A conceptual unrolled form might process `values[i]` through `values[i + 3]` in one pass. The compiler must handle remainder iterations (remainder loop) and prove accesses remain valid.

Unrolling can increase machine-code size and instruction cache pressure. Many loops are not unrolled because size, branches, or expected cost are unfavorable.

### 6.5 Vectorization

If a loop performs the same independent operation across multiple elements, the JIT can use SIMD/vector instructions to process multiple values in one machine instruction. Vectorization capability depends on data types, cross-iteration dependencies, alignment, CPU, and compiler version.

The Java Vector API provides explicit vector expression when applications need direct vectorization control; it is a separate API whose availability depends on the JDK. Do not assume every `for` loop is automatically vectorized.

### 6.6 Profile-guided optimization

The JIT can optimize using runtime data:

- Branches frequently going one way can be laid out to reduce branch overhead.
- Call sites with stable receiver types can be inlined speculatively.
- Rare paths can be treated as uncommon and routed to a slow path.
- Type profiles help select implementations or optimize dispatch.

Profile assumptions can become stale when workloads change. If an assumption breaks, the JVM can deoptimize to preserve semantics.

## 7. Deoptimization: returning to interpretable Java state

### 7.1 Why is deoptimization needed?

The JIT often optimizes based on assumptions checkable at runtime. For instance, a call site previously received only `FastParser`; the compiler inlined `FastParser.parse()`. Later, the application loads another implementation and the call site receives a new receiver type. The optimized machine code may no longer be valid under the old profile.

The JVM can use guards to verify assumptions. When a guard fails or an uncommon trap triggers, the JVM deoptimizes: reconstructing logical frames and local state to resume in the interpreter or another suitable compiled code level.

### 7.2 OSR and deoptimization are opposite transition directions

| Mechanism | Transition direction | Purpose |
|---|---|---|
| OSR | Interpreter/active frame → compiled OSR entry | Leverage machine code for a hot loop in the current invocation. |
| Deoptimization | Compiled frame → interpreter or less-optimized execution state | Restore exact semantics when optimization assumptions stop holding or runtime needs another state. |

OSR does not guarantee a method stays in compiled code forever. A frame transitioned via OSR can still be deoptimized later.

### 7.3 Recompilation and uncommon traps

After deoptimization, the runtime can continue collecting profiles, recompile with updated data, or change optimization levels. If an assumption repeatedly breaks, a method may undergo repeated deopt/recompile cycles, causing CPU overhead and fluctuating performance.

Not every deoptimization is a bug. It is a normal mechanism enabling the JIT to optimize aggressively while preserving accurate Java behavior when assumptions shift.

## 8. Safepoints, GC, and OSR

OSR and GC are related in that the JVM needs to know thread state and references at points where the runtime can coordinate. Compiled machine code must carry sufficient metadata for GC to locate object references (oop maps) and for the JVM to reconstruct frames when needed.

Inside compiled loops, the compiler usually emits safepoint polls or corresponding checks at appropriate places. If a loop lacks points where the JVM can pause/observe for a long period, JVM-wide operations can be delayed. HotSpot has specific mechanisms for loops and safepoints; exact details depend on version and loop structure.

Do not equate OSR with a GC pause. OSR is an execution-path transition; safepoints are thread-state coordination mechanisms for runtime operations. An OSR handoff may require a safe point, but OSR itself is not a garbage collection.

## 9. Factors that make loops hard to optimize

A loop with many iterations is not guaranteed to be heavily optimized by the JIT. Limiting factors include:

- Method or loop body being too large, increasing compile cost and code size.
- Complex branching or cross-iteration dependencies.
- Calls to non-inlinable methods, especially when call sites are polymorphic or implementations are large.
- Frequent exceptions or side effects making it hard for the compiler to hoist or eliminate operations.
- Irregular memory access, cache misses, or pointer chasing making the CPU memory-bound.
- Lock contention or I/O inside the loop; the JIT cannot optimize away external wait times.
- Continuously shifting profiles causing speculative optimizations to be frequently invalidated.
- Full Code Cache or loaded compiler queue delaying compilation.

When a loop is slow, identify whether the bottleneck is CPU instructions, memory bandwidth, cache misses, allocations/GC, lock contention, or I/O. OSR only solves transitioning to compiled code; it does not eliminate all causes of slowness on its own.

## 10. How to observe OSR and JIT optimizations

### 10.1 PrintCompilation

On HotSpot, compilation logs are the direct way to see which methods compile and whether a compilation is OSR:

```bash
java -XX:+PrintCompilation -XX:+PrintInlining OsrDemo
```

`PrintInlining` typically requires unlocking diagnostic options:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     OsrDemo
```

Output can show method name, compilation level, OSR marker, and BCI. Format varies across JDK versions. The `%` sign in HotSpot output typically denotes OSR compilation.

### 10.2 Unified Logging

On modern JDKs, you can try:

```bash
java -Xlog:jit+compilation=debug OsrDemo
```

To save logs with timestamps:

```bash
java -Xlog:jit+compilation=debug:file=jit.log:time,uptime,level,tags OsrDemo
```

Supported tags and log levels can vary across builds/JDKs; check `java -Xlog:help` on the target runtime. If a tag is unsupported, use `PrintCompilation` or JFR.

### 10.3 JFR

JFR can record compilation, deoptimization (if the event exists in your JDK/settings), CPU samples, thread states, and GC events:

```bash
jcmd <pid> JFR.start name=jit settings=profile duration=60s filename=jit.jfr
jfr summary jit.jfr
jfr print --events jdk.Compilation,jdk.Deoptimization jit.jfr
```

Available events and field names depend on the JDK. If `jdk.Deoptimization` does not exist in your runtime, check the event list via `jfr metadata` or `jfr help`; compilation logs remain an appropriate source to spot OSR markers.

JFR puts compilation events in timeline context: when a method compiled, where CPU samples land, and whether deoptimization appeared around performance shifts.

### 10.4 jcmd and Code Cache

On HotSpot, inspect available diagnostic commands:

```bash
jcmd <pid> help
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codecache
```

`Compiler.queue` and `Compiler.codecache` depend on the JDK/build. They help inspect the compilation queue or Code Cache usage when delayed compilation or code cache pressure is suspected.

## 11. Benchmarking loops properly

### 11.1 Do not measure a single run and draw conclusions about JIT

First-run timing can include class loading, interpreter execution, profiling, JIT compilation, and OSR. Subsequent runs can use compiled machine code. Measuring once easily conflates startup/warmup with steady-state performance.

### 11.2 Use JMH

Java Microbenchmark Harness (JMH) organizes warmup, measurement, forking, and result consumption to mitigate dead-code elimination:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class LoopBenchmark {
    private final int[] values = new int[100_000];

    @Benchmark
    public long sum() {
        long result = 0;
        for (int i = 0; i < values.length; i++) {
            result += values[i];
        }
        return result;
    }
}
```

JMH manages warmup/measurement cycles according to benchmark configuration. Use multiple forks, representative workloads, and verify results are consumed. Avoid writing manual `System.nanoTime()` timing loops and inferring OSR or JIT optimization from a single number.

### 11.3 Separate cold-start and steady-state

Command-line apps, serverless functions, or short-lived jobs may exit before the JIT reaches optimal state. For long-running server systems, steady state may matter more. Measure separately:

- Startup and time to first request.
- Warmup time until compilation stabilizes.
- Post-warmup throughput and tail latency.
- Compilation CPU and deoptimizations when workloads change.

OSR can improve a long loop inside a single invocation, yet compilation still carries cost. For very short tasks, profiling/compilation overhead can outweigh the gains.

## 12. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| OSR reloads a class while a loop runs. | OSR transitions a frame's execution state to compiled code; it does not reload classes. |
| A method must be called many times to be JIT-compiled. | Loop backedges can make a method hot even if invoked once. |
| OSR restarts the method from the beginning in machine code. | OSR resumes from the corresponding BCI/loop state, not re-running completed iterations. |
| An OSR compilation means normal entry is also compiled. | OSR entry and normal method entry can be separate compilations. |
| Once in compiled code, execution cannot return to the interpreter. | Deoptimization can reconstruct frames and resume in the interpreter or another execution level. |
| Every hot loop gets vectorized/unrolled. | Optimization depends on profiles, loop shape, compiler, JDK, and CPU. |
| OSR is a GC pause. | OSR is an execution-path transition; safepoints/GC are distinct runtime mechanisms. |
| Raising CompileThreshold always makes loops faster. | Thresholds affect warmup/compile cost and depend on runtime policy; measure before tuning. |

## 13. Investigation workflow for a slow loop

1. Identify hot methods and loops using CPU profiles or JFR execution samples.
2. Distinguish methods called many times from single calls with very high backedge counts.
3. Enable `PrintCompilation` or JIT compilation logs to inspect normal compilation and OSR compilation.
4. Inspect OSR markers and BCI to identify which loop was compiled.
5. Use JFR/profilers to view CPU time, allocations, GC, lock contention, and thread state in the same window.
6. If the loop is already compiled yet remains slow, check memory accesses, cache misses, branches, vectorization, bounds checks, allocations, and inner method calls.
7. If deoptimizations repeat, check shifting profiles, uncommon traps, and speculative assumptions.
8. Benchmark with JMH using warmup, forks, and representative workloads; compare both cold-start and steady-state.
9. Modify JVM flags or rewrite loops only with evidence showing the root cause, and re-verify via benchmarks.

## 14. Key points to remember

- OSR allows transitioning an active frame from the interpreter to compiled code when a method becomes hot inside a loop.
- Loop backedges are a key signal HotSpot uses to track loop hotness.
- A method called once can still become hot enough for OSR if its loop runs many iterations.
- OSR compilation produces a special entry at a BCI/continuation point; normal method entry may need separate compilation.
- During OSR, the JVM must preserve local state, operand stack, object references, and required state to resume at the exact position.
- Tiered compilation can use the interpreter, C1, and C2; policies/thresholds depend on JDK and runtime profiles.
- After OSR, the JIT can apply loop-invariant code motion, induction-variable optimization, range-check elimination, unrolling, vectorization, and profile-guided optimization where appropriate.
- Deoptimization can move a compiled frame back to interpreter state when optimization assumptions cease to be valid.
- OSR, safepoints, and GC are related mechanisms but not synonymous.
- Use `PrintCompilation`, Unified Logging, JFR, and `jcmd` to observe compilation; use JMH for performance measurements with warmup and forks.

When a Java loop runs for a long time, do not ask only how many times the method was called. Check whether loop backedges are hot enough for OSR, at which BCI the frame state transitions, whether the resulting machine code is effectively optimized, and whether any deoptimization occurs. This chain of evidence separates interpreter cost, compilation, loop optimization, and the program's real bottleneck.
