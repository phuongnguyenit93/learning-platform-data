# The Role of Compilation Tiers in HotSpot

**Tiered compilation** is the execution optimization mechanism used in modern HotSpot JVMs. Java is compiled into **bytecode** in `.class` files; at runtime, HotSpot can execute bytecode using an **interpreter** or compile frequently executed code into **native code** using a **JIT** (*Just-In-Time*) compiler. Using multiple tiers helps the JVM balance **fast startup**, **the cost of collecting behavioral profiles**, **CPU time spent compiling**, and **steady-state application performance**.

In common HotSpot builds shipped with current OpenJDK/Oracle JDK releases, there are **two main JIT compilers**: **C1** (compiles relatively fast and supports profiling) and **C2** (more expensive to compile, but performs strong optimizations). The JVM coordinates them using **execution levels 0–4**. Level 0 is interpretation, levels 1–3 belong to C1, and level 4 belongs to C2. These are **levels in HotSpot's execution policy**, not Java versions, not thread priorities, and not a requirement that every method pass through every level.

## 1. The Big Picture

```text
                 Bytecode of a method
                           |
                           v
                [Level 0: Interpreter]
                   collects hotness signals
                     /             \
         C1 needs fast run         C1 needs to collect profile
         little/no profiling            |
                 |                  v
        [Level 1: C1]         [Level 2: C1 limited profile]
                              [Level 3: C1 full profile]
                                         |
                       type/branch/frequency info useful enough
                                         v
                                  [Level 4: C2]
                              heavily optimized native code

  During execution, HotSpot may recompile, replace code,
  use OSR for hot loops, or deoptimize when assumptions change.
```

The arrows above depict **roles**, not a mandatory sequence. A common path is `0 → 3 → 4`; sometimes the JVM picks `0 → 1` or `0 → 2 → 3 → 4`, and many short or rarely executed methods stay at level 0. Available resources, compilation queues, and collected data influence HotSpot's decisions.

**Why not use C2 immediately for every method?** C2 compilation requires CPU and time. A method invoked only a few times may finish its work before compilation cost pays off. Conversely, a method called millions of times can benefit greatly from deep optimization. The C1 tier produces machine code faster and can gather profiles while the program continues processing.

## 2. Role of Each Level 0–4

| Execution Level | Execution Component | Primary Role | Trade-off |
| --- | --- | --- | --- |
| **Level 0** | **Interpreter** | Executes bytecode immediately without waiting for native compilation; collects basic statistics to detect hot code | Per-execution interpretation cost is generally higher than JIT-compiled native code |
| **Level 1** | **C1 — no profiling** | Produces native code relatively fast, optimized within C1's scope, avoiding extra profiling overhead | Does not gather the rich profile data that C2 uses on the normal path |
| **Level 2** | **C1 — limited profile** | Produces native code and maintains counters such as invocation count and loop *backedges* | Incurs counting overhead, though less than level 3; does not collect full profiles |
| **Level 3** | **C1 — full profile** | Runs native code while collecting detailed dynamic info (such as receiver types at call sites and branch distribution, per HotSpot mechanisms) to support later decisions/optimizations | Instrumented code is not necessarily as fast as C1 level 1/2 for every method |
| **Level 4** | **C2 — fully optimizing** | Uses profile data and static analysis to build deeply optimized native code for code worth optimizing | Heavier compilation; may rely on assumptions that must be guarded and reverted if they no longer hold |

### Level 0: The Interpreter Provides a Flexible Starting Point

The interpreter reads and executes bytecode according to Java semantics. For a method invoked once, this avoids unnecessary JIT work. During execution, HotSpot monitors signals such as **method invocation count** and **loop backedge count**; this information helps identify which code is worth compiling.

A key point to understand: the interpreter **is not an obsolete bytecode execution path**; it is a current, active component of the HotSpot execution model. Some newer JVM features can add preparation or preloading of code before execution, but they do not eliminate the role of the interpreter and tiered levels while the JIT operates.

### Level 1: C1 Without Profiling

Level 1 is commonly described as **C1 with no profiling**. It produces a native code version with C1's optimizations without adding instrumentation to gather data for the full C2 path. The main benefit is **faster compilation than C2** and faster execution than interpretation in many cases, with low profiling overhead.

Do not interpret “fully optimized” in internal descriptions of **C1 level 1** as being as aggressive as **C2 level 4**: it means the maximum optimization within **C1**'s capabilities. HotSpot may choose level 1 for paths that do not need or benefit from full profiling, or when configuration limits execution to lower tiers.

### Level 2: C1 With Limited Statistics

Level 2 provides **limited profiling**, typically invocation and backedge counters. This lets the JVM continue detecting hot methods/loops while avoiding some of level 3's instrumentation overhead. The tiered policy may choose level 2 when compilation queue state or data-collection progress makes level 3 less immediately advantageous.

This is a **strategic level**, not a “failed compilation,” a “mandatory intermediate step,” or evidence that the JVM lacks the C2 compiler.

### Level 3: C1 Collecting Rich Profiles

Level 3 produces native code generated by **C1** while maintaining richer runtime information in HotSpot profile structures such as **MethodData (MDO)**. Depending on the method, the data may cover:

- **Invocation count / loop backedges:** how frequently the method or loop executes;
- **Branch behavior:** which branches are taken more often;
- **Receiver types:** actual object types at virtual call sites, aiding prediction and inlining;
- **Other dynamic observations** usable by policy and the optimizer.

The goal is not solely immediate speedup; level 3 also **generates data so level 4 can optimize on solid evidence**. Collecting profiles has overhead, so level 3 code may not be faster than uninstrumented C1 code. HotSpot trades some short-term cost to improve the quality of later optimized code.

### Level 4: Deep C2 Optimization

C2 handles the **full optimization** compilation tier in standard C1/C2 HotSpot. Depending on the code and observed data, C2 can perform:

- **Inlining:** folding suitable callee bodies into callers, unlocking cross-method optimizations;
- **Speculative optimization:** optimizing around commonly observed types/paths and inserting appropriate guards;
- **Loop optimizations:** improving loops when transformations are safe;
- **Escape analysis / scalar replacement:** eliminating certain object allocations and intermediate accesses when analysis proves it safe;
- **Redundant computation elimination** and IR/machine-code generation optimizations.

Not every optimization applies to every method. C2 must preserve Java semantics and is constrained by code size, CPU, profiles, and what can be proven. **Level 4 is not a promise that every method reaches maximum speed**; an infrequently called method may never reach it.

## 3. How Does the JVM Decide to Promote Tiers?

### Detecting “Hot Code”

HotSpot does not count only method invocations. A **backedge** is a control-flow edge returning to an earlier point in code, typically associated with a loop; a method called once with a very long-running loop can still be worth JIT compiling. Conversely, a method called very frequently that does little work each time still requires weighing compilation cost.

The compilation policy combines:

1. **Execution counts** of methods and loops;
2. **Rate of increase** of counters (to distinguish still-hot code from cooled-down methods);
3. **Compile queue status** for C1/C2 and CPU resources;
4. **Available profile metrics**, method size, and compilation eligibility;
5. **Heuristics** specific to the HotSpot version.

Therefore, tiered compilation should not be explained as **a fixed call-count threshold** or a claim that “at 10,000 calls, C2 compiles it.” Thresholds and tier transitions are adjusted by the JVM according to runtime conditions.

### Typical Tier Transition Paths

```text
Common path:                   0 -> 3 -> 4
C1-preferred path:             0 -> 1
Reduced-profiling path:        0 -> 2 -> 3 -> 4
Rarely used method:            0 -> (not necessarily JIT-compiled)
When assumptions break:        4 -> deoptimize -> continue at an appropriate level
```

These are **possibilities**, not an API contract. Methods can skip levels, be recompiled multiple times, or reach different JIT levels depending on JVM configuration and measurement timing. Seeing level 4 in logs without seeing level 2 is normal behavior.

### Compiler Threads and Compile Queues

C1 and C2 perform compilation work on JVM threads. Calls to a hot method can continue executing the existing version while a new native version is being compiled. HotSpot does not need to pause the entire application to “wait for C2 on every method” whenever code gets hot.

Because compilations have **CPU and memory cost**, a large queue increases the time to reach optimized code. During startup of large applications, significant CPU may be spent by C1/C2; initial throughput differs from when the application has warmed up. When measuring performance, treat **warm-up** and **steady state** as distinct phases.

## 4. OSR: Optimizing a Running Loop

**On-Stack Replacement (OSR)** lets HotSpot switch a running loop inside a method to a compiled code version **without forcing the entire method to finish and be invoked again**.

Scenario:

```java
static long countItems(long limit) {
    long total = 0L;
    for (long i = 0; i < limit; i++) {
        total += i;
    }
    return total;
}
```

This is an **illustrative method snippet**, not a standalone program. If `countItems` is invoked once with a very large `limit`, the interpreter can see backedges rise rapidly and request compilation of an **OSR entry** for the appropriate loop position. Once the compiled code is ready, the JVM can transfer the running state into compiled machine code.

In `-XX:+PrintCompilation` output, the **`%`** symbol typically indicates an OSR compilation task; a bytecode index (BCI) number may accompany it. OSR differs from creating a compiled entry at the start of a method; a method can have both OSR and non-OSR compiled versions.

**Lesson:** “a method is only called once” is not enough to conclude “it cannot be JIT-compiled.” One must also consider loop iterations and OSR events.

## 5. Profiling, Speculative Optimization, and Deoptimization

Suppose during warm-up a virtual method call site almost always encounters instances of one specific class. Profiles from lower tiers can let C2 **inline** the common call path, alongside a **guard** when that optimization relies on an assumption that might not always hold.

When load or data changes, the actual receiver class may differ. **Deoptimization** allows HotSpot to exit a native code version whose assumption no longer holds and restore the execution state needed to preserve Java semantics, typically returning to the interpreter or an appropriate code version. Afterwards, the JVM can gather new data and recompile.

Distinctions:

- **Profile:** an observation of behavior that has occurred, not a guarantee of future behavior;
- **Speculative optimization:** guarded so correctness is still preserved;
- **Deoptimization:** normal behavior of an adaptive JIT, not equivalent to an exception in business code;
- **Recompilation/tier changes:** can cause the same method to appear multiple times in logs.

If profiling in a benchmark environment differs sharply from real traffic, resulting optimizations and real-world latency can also differ. Thus Java benchmarks require appropriate warm-up and a representative workload, rather than running once and recording the elapsed time.

## 6. Java 17+ Example: Observing Tiers via `PrintCompilation`

The following program invokes a sum-of-squares method repeatedly to create a **hot method**. The computed result can be verified independently of the JVM; **at which tier and when the method gets compiled** is a runtime decision and may vary by machine/JDK.

Create **`TieredRolesDemo.java`**:

```java
public final class TieredRolesDemo {
    static int sumSquares(int limit) {
        int sum = 0;
        for (int i = 1; i <= limit; i++) {
            sum += i * i;
        }
        return sum;
    }

    public static void main(String[] args) {
        long checksum = 0L;

        for (int i = 0; i < 100_000; i++) {
            checksum += sumSquares(i % 20 + 1);
        }

        System.out.println("checksum=" + checksum);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 TieredRolesDemo.java
java TieredRolesDemo
```

**Program-only stdout**, when run without extra logging enabled:

```text
checksum=80850000
```

Why the result is exact: `sumSquares(n)` computes `1² + 2² + ... + n²`. Over 100,000 iterations, each value `1...20` appears 5,000 times; the sum of those sums of squares from `n=1` to `20` equals `16170`, so `16170 × 5000 = 80850000`. This result does not depend on which tier executes it because the JIT must preserve Java semantics.

### 6.1. Observing JIT Compilation

```bash
java -XX:+PrintCompilation TieredRolesDemo
```

This command prints **compilation events across the entire JVM**, including JDK library code and your program; program lines may be interleaved with many log lines. Search for:

```text
TieredRolesDemo::sumSquares
TieredRolesDemo::main
```

A line typically has the general layout:

```text
<time> <compile-id> [flags] <level> <class>::<method> (<bytecode-size> bytes)
```

The line above is a **column schema**, not a guaranteed exact stdout format for a specific JDK version. Seeing `3` next to the method name on one line and `4` on another indicates the JVM compiled it at **C1 full profiling** and then **C2 optimizing**. If both levels do not appear in a single run, **do not** conclude the JVM or demo is broken: the program is short, the JIT uses heuristics, and it may inline, use OSR, or exit before printing every compilation.

Useful indicators:

- `%`: **OSR** compilation at a loop position;
- `made not entrant`: a compiled method version is no longer used for new invocations; possibly because another version replaced it or an assumption changed;
- `made zombie`: code is no longer in use and can be reclaimed by code cache management;
- `n` or other flags: describe compilation attributes such as native wrapper; not a tier level.

### 6.2. Capping at C1 to Observe the Difference

```bash
java -XX:TieredStopAtLevel=1 -XX:+PrintCompilation TieredRolesDemo
```

`-XX:TieredStopAtLevel=1` tells HotSpot to **stop at level 1** in this tiered configuration, so you typically observe compilations at C1 level 1 rather than C2 level 4. This is an experiment to understand tier roles; it can reduce performance under long-running hot load because C2's deep optimizations are disallowed.

To compare with interpreted mode:

```bash
java -Xint TieredRolesDemo
```

`-Xint` uses the interpreter to execute bytecode without normal JIT compilation. **The checksum must still be 80850000**; only execution time may differ. Do not take one short run as a benchmark or automatically conclude C2 is always faster than C1 in every test case.

### 6.3. Checking Whether the JVM Has Tiered Compilation Enabled

```bash
java -XX:+PrintFlagsFinal -version
```

Look for **`TieredCompilation`** and **`TieredStopAtLevel`** in the output. On standard HotSpot Server VMs, tiered compilation is usually enabled and the max stop level may be `4`. Actual values depend on **vendor, build, launch setup, and JVM flags**; therefore verify the exact JVM your production application runs on.

When you need to inspect **inlining** decisions during a deeper diagnostic session:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining TieredRolesDemo
```

`PrintInlining` produces extensive output and can affect runtime during logging. It helps show which call sites were inlined or rejected, though it is not an immutable optimization plan. For small programs, inlining `sumSquares` into `main` can change which compilations appear in the log.

## 7. Code Cache and JIT Resource Costs

Native code produced by C1/C2 resides in the JVM's **code cache**. Tiered compilation can create multiple compiled versions of the same method across stages; the code cache must be managed and reclaimed. In modern HotSpot, the **segmented code cache** separates regions containing code with different characteristics, such as profiled and non-profiled code.

This leads to two practical takeaways:

1. **JIT is not free:** it adds CPU usage for compiler threads, native/code cache memory, profile data, and warm-up time. Not all high CPU at startup comes from application business logic.
2. **Tiering offers net overall benefit:** it avoids paying upfront C2 cost for every method while progressively raising native code quality at genuinely hot spots.

An overly constrained code cache or compilation disabled due to resource pressure can hurt performance. When evaluating real applications, observe CPU, startup time, throughput, latency, and native memory alongside GC/heap metrics; GC logs **do not replace** JIT logs.

## 8. Performance Implications and Practical Application

### Startup, Warm-Up, and Steady State

- **Startup:** many classes are loaded and business code runs for the first time; interpreter/C1 helps the application make progress while hot code is identified.
- **Warm-up:** HotSpot gathers profiles, queues compilations, and replaces older versions with native code at other tiers; CPU, latency, and throughput can fluctuate.
- **Steady state:** several hot methods have suitable C2 code; new compilations can still appear when the workload shifts, new classes are loaded, or prior assumptions break.

Warm-up **has no fixed duration**, nor is it determined solely by main-method invocation counts. Many server applications must be tested at traffic levels, branch ratios, request shapes, and data representative of production.

### When Should Flags Be Tuned?

For typical applications, **prefer HotSpot defaults** and measure first. Flags such as `-XX:TieredStopAtLevel=1`, `-XX:-TieredCompilation`, or `-Xint` are useful for **controlled experiments**, not to be enabled casually in production just to see faster startup or fewer logs.

For example, a very short-lived task may prioritize startup time, whereas a service handling daily requests prioritizes post-warm-up throughput and tail latency. No single tier is optimal for every workload.

### How C1 and C2 Differ from `javac`

- `javac`: converts **Java source code to bytecode** ahead of execution.
- **Interpreter**: executes bytecode inside HotSpot.
- **C1/C2**: converts hot bytecode/code patterns into native code **while the JVM is running**, with the ability to use runtime data for optimization.
- **OSR**: switches mid-execution to compiled code for an active loop.
- **Deoptimization**: falls back to a safer execution mode when optimization assumptions no longer hold.

These stages serve distinct roles. Turning on `javac -O` does not replace the tiered JIT mechanism.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “The JVM must run 0 → 1 → 2 → 3 → 4 for every method.” | Tier transitions are policy-driven; `0 → 3 → 4` is common, and many methods skip tiers or are never JIT-compiled. |
| “Level 1 is full C1 optimization identical to C2.” | Level 1 optimizes within C1's scope without profiling; level 4 is deeper C2 optimization. |
| “Level 3 is always faster than level 2.” | Level 3 collects fuller profiles and thus has instrumentation; its goal also includes supplying data for C2. |
| “Not seeing level 4 means the JIT isn't working.” | C1 is also a JIT; compilation may happen at lower levels or there may not be enough hot work yet. |
| “A method called once can never be compiled.” | A loop inside the method can become hot via backedges and trigger OSR. |
| “C2 optimizations must remain forever.” | Guards and deoptimization allow the JVM to retract assumptions when runtime data changes. |
| “`PrintCompilation` only prints application code.” | Logs include library and JVM compilations; filter by class/method name. |
| “Level 4 is definitely fastest in every short test.” | Overall performance also includes compile time, CPU contention, warm-up, and specific code characteristics. |
| “`-XX:TieredStopAtLevel=1` is a recommended production setting.” | It involves trade-offs and should be tested with measurements; losing C2 optimization can hurt throughput. |
| “GC pauses and JIT compilation are the same thing.” | GC manages object memory, while the JIT optimizes bytecode execution; separate metrics/logs are needed. |

## 10. Self-Check Checklist

1. Can explain why HotSpot has **interpreter**, **C1**, and **C2** coexisting.
2. Correctly identify the roles of **level 0** (interpreter), **1** (C1 no profiling), **2** (C1 limited), **3** (C1 full), and **4** (C2).
3. Can explain the purpose of **profiles** covering types, branches, invocation counts, and loops in generating optimized code.
4. Understand that `0 → 3 → 4` is only common, and **there is no mandatory promotion path** for every method.
5. Distinguish **OSR** from method-entry compilation and understand the role of backedges.
6. Understand **speculation/deoptimization** as the mechanism preserving semantics when profiles change.
7. Run `TieredRolesDemo.java` with `-XX:+PrintCompilation`, filter by method name, and explain the levels shown in the log instead of guessing IDs or durations.
8. Compare the checksum **80850000** across default, `-XX:TieredStopAtLevel=1`, and `-Xint`; observe timing differences without using a tiny sample to draw production performance conclusions.
9. When optimizing real applications, measure **startup, warm-up time, throughput, p95/p99 latency, CPU, and code cache** before deciding whether to adjust flags.

## Conclusion

**The role of HotSpot's compilation tiers is to allocate optimization cost to the right code at the right time:** the interpreter enables immediate execution; **C1 levels 1–3** move code to native quickly and can collect profiles at varying depths; **C2 level 4** uses observed data to emit deeply optimized code. **OSR** handles already-running hot loops, **deoptimization** protects correctness when assumptions change, and compiler policy determines tier transitions based on load and resources. In modern HotSpot, observe real behavior using `-XX:+PrintCompilation` and benchmarks with representative warm-up instead of applying a rigid promotion rule.

## References

- [Oracle JDK 25 — Java HotSpot Virtual Machine Performance Enhancements](https://docs.oracle.com/en/java/javase/25/vm/java-hotspot-virtual-machine-performance-enhancements.html): concepts of tiered compilation and code cache, describing current HotSpot mechanisms.
- [Oracle JDK 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+PrintCompilation`, `-XX:TieredStopAtLevel`, `-Xint`, and related JIT flags.
- [Microsoft for Java Developers — How Tiered Compilation works in OpenJDK](https://devblogs.microsoft.com/java/how-tiered-compilation-works-in-openjdk/): level 0–4 table and explanations of thresholds, profiles, and transitions in OpenJDK.
- [OpenJDK — compilationPolicy.hpp (current source)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/compiler/compilationPolicy.hpp): how HotSpot coordinates compilation in actual implementation.
