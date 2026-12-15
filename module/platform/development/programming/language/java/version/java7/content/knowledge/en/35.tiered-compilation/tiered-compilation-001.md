# Interpretation, Profiling, and Runtime Compilation in the HotSpot JVM

## 1. Why Does Java Have Both Interpretation and Runtime Compilation?

A Java class is typically compiled by `javac` from `.java` source code into **bytecode** in a `.class` file. Bytecode consists of instructions for the JVM; it is not yet machine code specifically optimized for the CPU running the application. In the **HotSpot JVM**, methods can begin execution via an **interpreter**, be observed by the JVM at runtime, and then be converted into machine code by a **JIT (Just-In-Time)** compiler when doing so is beneficial.

The goal of this mechanism is not to compile every method as early as possible. The JVM must balance:

- **Startup time:** interpretation can begin executing early without paying the cost of compiling large amounts of machine code.
- **Compilation and observation overhead:** the JIT consumes CPU, memory, compiler queues, and **code cache** space.
- **Long-running performance:** heavily used methods and loops can benefit from optimizations based on observed behavior.
- **Correctness:** whether executing via the interpreter or JIT-compiled code, the program must preserve Java semantics; when an optimization assumption is no longer true, the JVM can fall back to a safe execution path.

Scope of this article: how **HotSpot** (the JVM used in many common OpenJDK distributions) performs **interpretation → profiling → runtime compilation** under **tiered compilation**. Tier details and diagnostic flags are HotSpot-specific and should not be assumed to apply verbatim to every JVM or alternative compiler. The concepts and APIs/tools in this article remain actively used on **JDK 17+**; no deprecated Java mechanisms are used.

### Distinguishing Commonly Confused Steps

| Step | Timing | Input → Output | Role |
| --- | --- | --- | --- |
| `javac` | Usually ahead of runtime | Java source → `.class` bytecode | Checks and compiles source code; does not replace HotSpot's JIT |
| Class loading/verification | When the JVM needs the class | Bytecode and metadata → executable class | Validates and prepares types, and links according to JVM mechanisms |
| Interpreter | At runtime | Bytecode → runtime actions | Executes a method when no suitable JIT version exists yet; may collect information |
| JIT compiler | At runtime | Bytecode + runtime info → machine code | Compiles selected code as decided by JVM policy |
| Deoptimization | At runtime, when needed | Optimized state → another valid execution state | Recovers when an assumption in optimized code no longer holds |

**Do not treat “Java is an interpreted language” or “Java is compiled once and runs directly on the machine” as complete descriptions.** A modern JVM can simultaneously interpret, compile multiple versions of the same method, and switch versions based on application behavior.

## 2. The Cycle: Interpretation → Recording Profiles → Compilation Decisions → Optimized Execution

One way to visualize a method's lifecycle is commonly represented as:

```text
Java source --javac--> bytecode (.class)
                              |
                              v
                  JVM loads/verifies class
                              |
                              v
                Interpreter (level 0)
                   |  counts invocations
                   |  records branches/types,
                   |  loops when appropriate
                   v
                  Profiling data
                   |
                   v
           Tiered JIT policy
        /            |              \
       /             |               \
 Fast C1          May continue     Deeply optimizing
 compile          interpreting     C2 compile
       \             |               /
        \            v              /
         --> execute suitable code <--
                    |
          did profile change?
                    |
          +---------+---------+
          |                   |
          no                  yes
          |                   |
      keep running     may discard optimized
                       code (deopt),
                       observe/recompile
```

This is a **logical diagram**, not a mandatory state machine: some methods remain interpreted for the lifetime of the program; some go from 0 → 3 → 4; some go through level 1 or 2; and some are recompiled or get a dedicated compiled version to continue an already running loop.

### Step A — Interpretation

The interpreter reads bytecode and performs operations, method calls, branches, and object accesses according to JVM semantics. It provides a fast startup path for newly invoked code. However, each execution incurs bytecode-dispatch overhead compared to optimized machine code, especially in hot sections that repeat many times.

In HotSpot, method counters and data are tracked incrementally as code runs, including in the interpreter when needed. One should not infer that a method invoked a few times is guaranteed to be JIT-compiled, or that the interpreter collects no information at all.

### Step B — Runtime Profiling

The JVM collects **information about actual runtime behavior** of code in order to guide compilation and optimization decisions. Useful forms of information include:

- **Invocation count:** how frequently a method is called.
- **Backedge/loop count:** how heavily loops execute repeatedly; a method called only **once** can still contain a very hot loop.
- **Conditional branches:** which branches are commonly taken, used to lay out and optimize the common execution path.
- **Object/receiver types:** at a virtual call site, the JVM may observe one or a few common receiver types; this can enable **devirtualization**, **inlining**, or eliminating conditional checks.
- **Other runtime information:** such as call-site state and characteristics, type ranges, and exception/code-block data, depending on the specific JVM version and optimizations.

**A profile is observed data, not a business contract.** If 99.9% of executions take branch A, the JVM can heavily optimize for A, yet **it must still handle branch B correctly**. Which optimizations apply depends on the profile, CPU, bytecode, compiler, and heuristics; there is no guarantee the JVM always records or uses every metric listed above.

### Step C — Policy Deciding When and at What Level to Compile

HotSpot does not rely solely on a single “invoked more than N times” threshold. Compilation policy considers runtime data, method kind, loops, C1/C2 queues, machine resources, JDK version, and JVM configuration. If a method is not hot enough, the cost of compiling it may outweigh the benefit, so the JVM may leave it in the interpreter.

This process can produce **multiple compiled versions of a single method** across levels. An older version may transition to *not entrant* or be reclaimed when no longer needed; this should not be treated as an application error.

## 3. HotSpot Tiered Compilation: Levels 0–4

HotSpot commonly pairs the interpreter with two compilers, **C1** and **C2**. C1 compiles quickly, making it suitable for reducing warm-up time; C2 spends more compilation time to produce deeply optimized machine code for hot paths.

| Level | Execution Engine | Profiling in That Phase | Typical Meaning |
| --- | --- | --- | --- |
| **0** | Interpreter | May create/maintain profiles and counters | Initial bytecode execution; behavior observation |
| **1** | C1 | Does not perform level 3 full profiling | C1 machine code with low compilation latency; useful for some simple methods or tier-limited configurations |
| **2** | C1 | Limited profiling, mainly invocation/backedge counters | An intermediate path when reducing profiling overhead or waiting for another compiler |
| **3** | C1 | Fuller profiling | Executes C1 machine code while collecting data for higher-tier optimization |
| **4** | C2 | Uses collected profile to optimize; this code typically does not maintain level 3-style full profiling itself | Deep optimization for code that benefits over long execution |

**The common transition path is 0 → 3 → 4**, but this is **not a strict linear rule**. A method can pass through 2, stop at 1 or 3, go directly to a suitable compilation state, or produce an OSR version. Tier names and policies are **current HotSpot implementation details**, not a tier defined in the Java Language Specification.

In many common HotSpot Server VM builds, `TieredCompilation` is enabled by default. Check **your own running VM**, because JVM choice, platform, container, launch flags, and JDK distribution can differ:

```bash
java -XX:+PrintFlagsFinal -version
```

In the output, look for `TieredCompilation` and `TieredStopAtLevel`. A common HotSpot configuration has `TieredCompilation = true` and `TieredStopAtLevel = 4`; **this is not a guarantee across all JVMs**. If you only want to inspect it from the terminal, you can filter:

```bash
# Linux/macOS
java -XX:+PrintFlagsFinal -version | grep -E 'TieredCompilation|TieredStopAtLevel'

# Windows PowerShell
java -XX:+PrintFlagsFinal -version | Select-String 'TieredCompilation|TieredStopAtLevel'
```

These flags are mainly for observation or controlled experiments. Do not change thresholds or tiers in production just because a small example runs faster.

## 4. How Do C1 and C2 Complement Each Other?

Scenario: a request-handling method runs very frequently right as an application starts up.

- **Initial phase:** the interpreter runs immediately. It tracks whether the method is called continuously, whether it has long loops, and certain runtime data patterns.
- **Warming-up phase:** C1 can generate machine code quickly. At level 3, C1 code still collects profiles to feed deeper optimizations later.
- **Steady-state phase:** C2 can generate higher-quality machine code guided by observed data: inlining a frequently taken call, removing redundant checks when proven safe, optimizing loops, laying out hot paths, and so on.
- **When workload changes:** a previously well-suited C2 version may encounter an unseen data type or situation. HotSpot must still preserve Java semantics, so it may have to deoptimize or produce a new compiled version.

C1 **does not mean “wrong” or “slow” code**, and C2 **does not guarantee every method runs faster**. Compilation cost, code size, code cache pressure, and workload size determine net benefit. For short-lived programs, startup time can matter more than steady-state throughput.

### Why Not C2-Compile Everything Right From the Start?

- CPU spent by compilers competes with CPU serving the application.
- Without profiles, C2 lacks information on common types or branches; code optimized on weak assumptions may be ineffective.
- Methods executed only a few times rarely pay back their compilation cost.
- Native code occupies the code cache; this resource is bounded and must be managed.
- Some small calls may be inlined into a caller; observing a method in logs must account for whether its code was folded into its caller.

Tiering solves an **execution economics problem**: spend little upfront cost on cold code and invest deep optimization where the payoff is large enough.

## 5. Hot Method vs. Hot Loop: Invocation vs. Backedge

Two forms of “hotness” must be distinguished:

1. **Hot method:** a method called repeatedly, for example `parseItem()` running millions of times during request processing.
2. **Hot loop:** a method that may be called only a few times yet contains a very long loop, for example processing a large dataset in a single call.

HotSpot tracks the **invocation counter** and **backedge counter** to decide whether to compile the method or produce an optimized version starting inside a loop. A *backedge* is a control-flow edge jumping back to the looping part of the bytecode.

### On-Stack Replacement (OSR)

Suppose a method is executing a loop millions of times **in the interpreter**. If the JVM waited for the method to return before using JIT code on the next invocation, the application might never benefit during the current loop.

**OSR** allows HotSpot to compile a version with an entry point corresponding to state **inside** the method/loop, and then transfer the in-progress execution to that compiled code when appropriate. OSR does not mean “recompiling the entire application”; it is a runtime state transition path for an active piece of code.

In `-XX:+PrintCompilation` logs, the **`%`** marker typically indicates an **OSR** compilation task, and `@ <bci>` indicates the associated bytecode entry index. Exact markers, column order, IDs, and OSR visibility can vary by JVM/JDK and workload.

**Note:** OSR code is not guaranteed to have the same performance as the same method compiled at its normal entry. When reading logs, distinguish between “compiling a method to be called from the start” and “compiling to continue an already running loop.”

## 6. Speculative Optimization, Deoptimization, and Recompilation

An advantage of JIT over optimizations based solely on static bytecode is its ability to leverage runtime information:

```java
interface Formatter {
    String format(String input);
}

final class UpperFormatter implements Formatter {
    public String format(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}

static String render(Formatter formatter, String text) {
    return formatter.format(text);
}
```

This is an **illustrative snippet**, not a standalone `.java` file. If at a call site the JVM mostly observes `UpperFormatter`, C2 *may* use the profile to optimize the interface call into a fast execution path, accompanied by a type check and an appropriate fallback path. It does not arbitrarily ignore other types; Java must still handle any valid `Formatter` correctly.

When a new type appears, an optimization condition may fail to hold. **Deoptimization** is the mechanism HotSpot uses to exit machine code whose assumptions are no longer valid and restore the corresponding execution state (such as in the interpreter), then continue observing or recompile when needed. This is normal JVM behavior, not evidence that the application is buggy or that the JIT produces unreliable results.

- **Inlining:** replacing a call with the callee body when beneficial; may rely on receiver type and hotness.
- **Speculative optimization:** optimizing for a condition that is usually true while preserving the ability to recover when the condition fails.
- **Deoptimization:** exiting an optimized compiled version or marking a version no longer suitable.
- **Recompilation:** the JVM can generate another compiled version after collecting updated profiles or observing workload changes.

A `made not entrant` line in compilation logs usually indicates that a previous compiled version is no longer a candidate for new entries; **do not conclude an error** from this line alone. Deoptimization can also occur due to class dependency changes, runtime assumptions, or factors other than input data changing.

## 7. Runnable Example: A Repeatedly Invoked Method

The following snippet creates purely CPU-bound work with a deterministic result. It helps observe compiler activity on a frequently called method; the program **does not try to force a specific tier**, because JIT policy is dynamic.

Save as **`TieredJitDemo.java`**:

```java
public final class TieredJitDemo {
    static long compute(int x) {
        long acc = 0;
        for (int i = 0; i < 16; i++) {
            acc += (x * 31L + i * i) % 97;
        }
        return acc;
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int i = 0; i < 1_000_000; i++) {
            checksum += compute(i & 255);
        }
        System.out.println("checksum=" + checksum);
    }
}
```

Compile and run on **JDK 17 or later**:

```bash
javac -encoding UTF-8 TieredJitDemo.java
java TieredJitDemo
```

**Exact stdout when run without VM logging:**

```text
checksum=768050782
```

The values are accumulated into `checksum` so the program produces an observable result. `compute` loops 16 arithmetic steps over input `i & 255` and is called 1,000,000 times; under normal HotSpot JIT it is an observable candidate. However, the JIT may **inline**, compile the method, create an OSR version, or optimize in other ways; whether the name `compute` appears in logs and the tier sequence are **not guaranteed**.

The same source code can run under the interpreter or compiled native code, but **the Java computed result must be identical**. This is an example explaining JIT behavior, **not a benchmark** or proof that one JVM variant is faster.

### Running and Observing Compilation Activity

```bash
java -XX:+PrintCompilation TieredJitDemo
```

HotSpot prints information about compilation tasks, which may include relative timestamp, compilation ID, level, class/method name, bytecode size, and status. **Look for `TieredJitDemo::compute` or `TieredJitDemo::main`**, inspect the level number, and if `%` / `@ ...` appears, recognize it as OSR information.

Logs may contain **dozens to hundreds of lines for JDK classes**, and compilation IDs, timestamps, and tier transitions vary across runs. **Do not treat JIT logs as fixed stdout**, and do not assume failure if level 4 does not appear during a short run.

When you want to inspect detailed inlining decisions in a test environment:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining TieredJitDemo
```

`PrintInlining` can produce large output; enable it only when diagnosing. Inlining output reflects compiler decisions in a specific context, not a promise that every run behaves identically.

### Running in Interpreted Mode to Verify Semantics

```bash
java -Xint TieredJitDemo
```

Stdout remains:

```text
checksum=768050782
```

`-Xint` instructs HotSpot to use interpreted execution mode (aside from JVM-specific runtime/native mechanisms) and not JIT-compile Java bytecode via the normal path. It is useful for **understanding/troubleshooting** during testing, not a configuration to apply automatically in production.

If you want to observe capping at C1 in a dedicated HotSpot experiment:

```bash
java -XX:TieredStopAtLevel=1 -XX:+PrintCompilation TieredJitDemo
```

This caps the maximum level used by HotSpot's tiering policy; it is **not equivalent to `-Xint`** and does not prove level 1 is better in real systems. `-XX:-TieredCompilation` also **does not mean** disabling all JIT compilation; to run interpreted-only, use `-Xint`.

Do not use `-Xcomp` as a realistic benchmarking approach: it forces compilation handling that differs from natural operation and can drastically alter startup and warm-up behavior.

## 8. Reading `PrintCompilation` Logs and Runtime Tools

Below is an illustration of the **meaningful structure** of the output (not a transcript of one specific run):

```text
...  3  ... TieredJitDemo::compute (...)
...  4  ... TieredJitDemo::compute (...)
...  %  ... TieredJitDemo::main @ ... (...)
...      ... made not entrant ...
```

How to read it:

- **3 or 4:** the corresponding HotSpot compiler level (C1 with profiling at 3, C2 at 4).
- **`%`:** an OSR task, typically accompanied by `@ ...` giving the bytecode index.
- **`made not entrant`:** a compiled version will no longer be used for new entries; this can happen due to replacement or deoptimization and does not by itself imply an error.
- **Other method names:** the JIT also compiles methods from the Java standard library and runtime, not only your code.
- **Short commands:** not seeing the full set of state transitions does not prove tiered JIT is disabled.

Note that `PrintCompilation` is diagnostic output; it can add logging overhead, alter timing, and should not be treated as a stable data API for building format-dependent parsers.

### `jcmd`: Inspecting Compiler State of a Running JVM

On a machine with a JDK and appropriate JVM access permissions:

```bash
jcmd -l
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codelist
jcmd <pid> Compiler.codecache
```

`<pid>` is the target process ID—replace it with an actual number (e.g., `12345`), without typing the angle brackets; some commands also subject to access/attach permissions. `jcmd` inspects a **running** JVM process, not an application that has already exited.

- `Compiler.queue`: methods currently waiting to be compiled at the time of inspection.
- `Compiler.codelist`: compiled methods currently present in the code cache.
- `Compiler.codecache`: layout and regions of the cache holding JIT native code.
- `VM.flags`: active VM flags, useful for confirming configuration.

If the queue is empty on one invocation, it may simply mean no compilation requests were pending at that moment. If the code cache is nearly full, application throughput or the JIT's ability to emit new code may be impacted; confirm against workload, logs, and measurements.

### Java Flight Recorder (JFR) for Longer-Term Observation

JFR is the current built-in diagnostic tool in the JDK. You can capture a recording and inspect compiler statistics/profiles instead of relying on thousands of lines of stdout:

```bash
java -XX:StartFlightRecording=filename=jit-demo.jfr,settings=profile,dumponexit=true TieredJitDemo
jfr summary jit-demo.jfr
jfr metadata --events jdk.Compilation
jfr print --events jdk.Compilation jit-demo.jfr
```

The number of visible events depends on the JDK version, event settings, runtime duration, and workload; a short demo program may exit too quickly to produce a rich recording. In long-running applications, JFR can be started and controlled via `jcmd ... JFR.start`, `JFR.dump`, and `JFR.stop` as appropriate. Check available events with `jfr metadata` rather than assuming every JVM records the same event set.

JFR is useful when correlating compilation timing with CPU, allocation, GC, thread activity, and application response times. Enabling JFR also adds overhead; choose the recording profile and scope intentionally.

## 9. Warm-Up: Why Do Early and Later Performance Differ?

On early runs, HotSpot still has to load classes, run class initialization, interpret bytecode, record profiles, and potentially compile code. After a number of iterations, hot code may have been optimized or inlined. Therefore:

- **Cold start** measures the time from process creation until the application can do work; it is affected by class loading, bootstrapping, I/O, GC, and JIT.
- **Warm-up** is the period during which the application's runtime state (including JIT) changes as it processes workload.
- **Steady state** is a relatively stable phase for measuring throughput/latency, though GC, deoptimization, profile changes, new compilations, or system resource dependencies can still occur.
- **Optimizing startup and optimizing throughput** are distinct goals; initial compilation cost may be traded for long-term speed.

**Do not use `System.nanoTime()` wrapping a tiny loop to draw conclusions about JIT performance.** The JVM can eliminate code with no observable effect, inline calls, constant-fold, alter profiles across runs, and interleave GC. If you genuinely want to compare Java microbenchmark performance, use **JMH (Java Microbenchmark Harness)** with proper warm-up, forks, measurement iterations, and result consumption. For business applications, measure on production-like workflows and data with matching JDK/CPU/GC/configuration, then observe throughput, tail latency, and compiler CPU.

To avoid confusing JIT effects with program design issues, ask:

1. Is the application actually slow only on cold start or also after running for a long time?
2. Is a single method hot, or is performance dominated by I/O, locks, or GC?
3. Is CPU busy with compiler threads during warm-up?
4. Do code cache, compile queue, or deoptimization activity show unusual signs?
5. Did the workload change (data types, branch distribution, traffic, dataset size) so that old profiles are no longer representative?

Do not conclude “the JIT definitely hasn't run yet” simply because response times haven't improved; when the bottleneck is the network or database, compiling to machine code cannot fix external system latency.

## 10. Common Misconceptions

| Incorrect Claim | Accurate Explanation |
| --- | --- |
| “`javac` already compiled it, so the JVM doesn't need a JIT” | `javac` produces bytecode; HotSpot can compile bytecode into machine code at runtime |
| “Every method must pass through 0 → 1 → 2 → 3 → 4” | Tier paths are not strictly linear; 0 → 3 → 4 is a common pattern with many exceptions |
| “Any frequently called method is automatically compiled at one fixed threshold” | Heuristics also consider loops/backedges, queues, hotness, JVM configuration, and cost |
| “Only frequently called methods become hot” | A long loop can trigger OSR even if the method is called only a few times |
| “C1 is always slow, C2 is always fast” | C1 has lower compiler cost; overall benefit depends on startup, runtime, code cache, and workload |
| “A profile is permanent truth” | Profiles reflect observed history; the JIT must still preserve semantics for unseen types/branches |
| “Deoptimization proves the JVM is buggy” | It is a normal mechanism for recovering when optimization assumptions no longer hold |
| “`-XX:-TieredCompilation` is equivalent to `-Xint`” | Disabling tiering does not disable all JIT compilation; `-Xint` is for interpreted-only mode |
| “Not seeing a method name in the log means it didn't run” | The method may run interpreted, be inlined into a caller, or a short log may not show everything |
| “A loop and a clock are enough for benchmarking” | You need controlled warm-up, forks, dead-code elimination prevention, and noise control, typically via JMH |
| “`-XX` flags are part of the standard Java contract” | They belong to the HotSpot implementation and may change or not exist in other JVMs |
| “With a JIT, every app automatically speeds up over time” | I/O, lock contention, GC, workload, and other limits can still dominate performance |

## 11. Applied Scenarios

### Scenario A — A Web Service Is Slow for a Few Seconds After Deployment

Separate framework startup, class loading, and configuration reading from JIT compilation during warm-up. Rely on real observation: CPU timeline, JFR, compilation activity, latency, and GC. Do not raise thresholds or warm up with synthetic traffic before understanding costs and goals. For applications requiring fast startup, optimize the overall startup flow rather than a single JIT flag.

### Scenario B — A Batch Job Runs a Single Giant Loop

Check OSR. The method may be called only once while loop backedges grow rapidly, leading the JVM to JIT-compile mid-run. `PrintCompilation` may show `%` for an OSR compilation; its absence in one run is not sufficient proof that OSR is unavailable.

### Scenario C — A Long-Running Application Suddenly Drops in Throughput

Check whether the workload changed; correlate deoptimization/recompilation with GC, network, database, code cache, and contention. A brief burst of recompilation can be normal. Do not forcibly disable C2 or cap tiers based on a single short observation window.

### Scenario D — Verifying Whether the JIT Is Enabled

On the exact target VM, inspect `PrintFlagsFinal` or `jcmd <pid> VM.flags`; use `-XX:+PrintCompilation` in a test environment and compare against `-Xint`. If running on OpenJ9 or another JVM/compiler, consult that implementation's documentation rather than assuming HotSpot's tier table.

## 12. Self-Check Questions

1. A method is called exactly **once** but contains a 10-million-iteration loop. Why can OSR still happen?  
   **Answer:** The JVM tracks loop backedges; if hot, it can compile an OSR entry and transfer the in-progress execution from the interpreter to machine code.
2. Why does HotSpot need C1 when it already has C2?  
   **Answer:** C1 generates code quickly and can support profiling in intermediate tiers, balancing warm-up cost against long-term performance.
3. What is the main difference between level 3 and level 4?  
   **Answer:** Level 3 uses C1 with fuller profiling; level 4 is C2 code optimized using profiles. Not every method necessarily passes through both.
4. The JVM observes mostly receiver type A, then encounters type B. Is the Java result allowed to be wrong?  
   **Answer:** No. Guards/fallbacks or deoptimization preserve semantics; the JVM may gather new profiles and recompile.
5. What does `made not entrant` in `PrintCompilation` mean?  
   **Answer:** A compiled version is marked as no longer used for new invocations; context is needed to interpret why, and it is not an error by default.
6. Why does `TieredJitDemo`'s checksum remain unchanged between normal execution and `-Xint`?  
   **Answer:** Both the interpreter and JIT-compiled code must preserve the same Java semantics; the JIT is only allowed to change how execution happens and its performance.
7. Why not use a single `System.nanoTime()` run to compare JIT/C1/C2?  
   **Answer:** Compilation, inlining, GC, initialization, optimizations, and the OS scheduler introduce noise; use proper benchmark design (JMH) or real workload measurement.

## 13. Current Reference Documentation

- [OpenJDK — HotSpot Compilation Policy (current source)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/compiler/compilationPolicy.hpp): describes levels 0–4, counters, profiles, and compilation dispatch mechanics.
- [OpenJDK Project Leyden — HotSpot Tiered Compilation primer](https://openjdk.org/projects/leyden/slides/leyden-jvmls-2023-08-08.pdf): explains tiers 0–4, profiling, speculation, and deoptimization.
- [Microsoft for Java — How Tiered Compilation Works in OpenJDK](https://devblogs.microsoft.com/java/how-tiered-compilation-works-in-openjdk/): illustrates tiering policy and state transitions.
- [Java SE 21 — `java` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xint`, `-XX:+PrintCompilation`, `-XX:+PrintInlining`, `-XX:-TieredCompilation`, and related JVM flags.
- [Java SE 21 — `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): `Compiler.queue`, `Compiler.codelist`, `Compiler.codecache`, `VM.flags`.
- [Java SE 21 — `jfr` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html): `jfr metadata`, `summary`, and filtering recording events.

**Key takeaway:** HotSpot **can execute immediately via the interpreter**, **learns runtime behavior through profiles**, and **spends C1/C2 compilation budget on code where it pays off**; when data assumptions change, it can **deoptimize and re-optimize** to always keep Java results correct. Optimization must be **observed on real workloads**, not inferred from an imagined tier progression path.
