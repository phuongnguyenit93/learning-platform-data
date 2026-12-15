# Interpreter, JIT, tiered compilation, and deoptimization in Java 27

Within the **JVM, memory, and garbage collection** chapter, Java performance depends not only on heap size or garbage collector (GC) selection. **How the JVM executes bytecode and optimizes code at runtime** also directly impacts startup time, throughput, latency, and CPU/memory consumption.

On the **Java 27 HotSpot JVM**, a program can begin in the **bytecode interpreter**, after which frequently executed methods or loops are compiled into machine code by the **Just-In-Time compiler (JIT)**. **Tiered compilation** combines the interpreter, the fast **C1** compiler, and the aggressively optimizing **C2** compiler. When an assumption the JIT relied upon no longer holds, the JVM can **deoptimize**: fall back to a safer execution form, continue gathering profile data, and re-optimize.

That is neither a programming bug nor evidence that the JVM executed incorrectly: **deoptimization is the mechanism that lets speculative optimizations preserve Java semantics**.

> **Scope:** this article primarily describes **HotSpot/OpenJDK Java 27**; C1/C2 levels, JIT flags, and the code cache are implementation details, **not general guarantees of the Java Language Specification/JVM Specification for every JVM**. Examples use current APIs and tools; tuning recipes from older JDKs or setting arbitrary compilation thresholds are discouraged.

## 1. From Java source to CPU execution

When you write:

```java
public class SumDemo {
    static int sum(int a, int b) {
        return a + b;
    }

    public static void main(String[] args) {
        System.out.println(sum(20, 22));
    }
}
```

the simplified flow is:

```text
SumDemo.java
   |
   | javac SumDemo.java
   v
SumDemo.class (JVM bytecode)
   |
   | class loading + verification + linking
   v
HotSpot JVM
   +-------------------------+
   | Interpreter             |  Executes bytecode, gathers profile
   +-------------------------+
               |
               | Method/loop sufficiently "hot",
               | per runtime heuristics
               v
   +-------------------------+
   | JIT C1 / C2             |  Generates native machine code
   +-------------------------+
               |
               v
      CPU runs machine code
```

`javac` is **not** a JIT: `javac` is an ahead-of-time compiler that turns Java source into `.class` bytecode before the app runs. The JIT is a **runtime compiler** that uses information collected while the application runs to emit code tailored to real behavior.

**Not every method is JIT-compiled.** A method invoked only a few times may execute via the interpreter for the life of the process. Compilation itself consumes CPU and memory; the JVM prioritizes compiling when it expects the cost to pay off.

### 1.1. The JVM Specification does not mandate a specific JIT

Bytecode defines the behavior to execute but does not force an implementation to have exactly C1, C2, or five levels. Another JVM may use different compilation strategies. Even within HotSpot, heuristics, thresholds, and compiled-code management can vary across JDKs/platforms/builds.

Therefore, when discussing "tier 3" or "C2," understand them as **the HotSpot model**, not a required feature of the Java language.

## 2. What does the interpreter actually do?

The **bytecode interpreter** reads and executes JVM instructions, managing the operand stack, local variables, and method call/return steps per the JVM model. It allows a program to start without waiting to compile the entire application to machine code.

For example, viewing bytecode with JDK tools:

```text
javac SumDemo.java
javap -c -p SumDemo
```

The output for `sum(int,int)` may look like:

```text
static int sum(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iadd
     3: ireturn
```

Meaning:

- `iload_0`, `iload_1`: push `int` values from local variables onto the operand stack.
- `iadd`: add the two `int` values.
- `ireturn`: return the result.

This is **bytecode**, not x86/ARM machine code, and a different JDK/compiler build could emit a different instruction sequence with equivalent semantics.

### 2.1. Why not compile every method immediately?

JIT-compiling every class at startup can increase:

- Time before the application is ready.
- CPU consumed by compiler threads.
- Amount of machine code stored in the code cache.
- Memory needed for profiling and compilation data.

In very large applications, many methods are **never called** under a given workload. The interpreter allows less-used paths to run without paying heavy upfront optimization costs.

### 2.2. Interpreter does not mean "nothing is optimized"

Even while a method runs interpreted, the runtime can still use metadata, resolution/caching, and HotSpot support mechanisms to execute far more efficiently than a naive "read bytecode file from disk per instruction" picture. Still, interpreter performance is typically lower than compiled code for sufficiently hot CPU-bound loops.

## 3. What is the JIT and why does the runtime profile matter?

The JIT tracks **frequently executed code paths** (*hot spots*) to decide where to invest compilation effort. Runtime information can include:

- Method invocation counts.
- Loop backedge counts (*backedges*).
- Actual classes observed at a call site.
- Which branches are commonly taken.
- Receiver or runtime context useful for optimization.
- Other implementation-collected statistics.

Suppose:

```java
interface PriceRule {
    int apply(int price);
}

final class StandardRule implements PriceRule {
    public int apply(int price) {
        return price - 5;
    }
}
```

If a call site `rule.apply(price)` almost always sees `StandardRule`, HotSpot can emit machine code specialized for that common case rather than dispatching across arbitrary interface implementations on every call.

**This is safe only when there is a way to check or handle cases where the assumption fails.** If another `PriceRule` appears later, the program must still produce the right answer.

### 3.1. Hot does not mean "called exactly 10,000 times"

Do not memorize a threshold like "after 10,000 calls, a method is guaranteed to be C2-compiled." HotSpot's policy depends on tiered compilation, loop counts, event rates, compiler queues, method size, JVM configuration, and many other factors.

A method may be compiled in multiple versions; a loop may be compiled via **OSR** before the method entry itself is fully optimized.

## 4. Tiered compilation: combining interpreter, C1, and C2

**Tiered compilation is enabled by default in standard Java 27 HotSpot configurations**, using both C1 (client compiler) and C2 (server compiler), per the Java SE 27 GC Ergonomics Guide.

- **Interpreter**: starts executing bytecode and can collect basic information.
- **C1**: compiles quickly to move methods into machine code early; supports varying levels of profile collection.
- **C2**: uses rich runtime profile data to optimize deeply; may take more time/CPU per compilation.

The goal is not only maximizing long-term throughput, but balancing **startup, warm-up, footprint, and peak performance**.

### 4.1. Five execution levels in HotSpot

| Level | Execution form | Typical purpose |
| --- | --- | --- |
| **0** | Interpreter | Executes bytecode, begins profiling |
| **1** | C1 without profiling | Fast machine code with low profiling overhead |
| **2** | C1 limited profiling | Machine code plus limited invocation/backedge counters |
| **3** | C1 fuller profiling | Collects richer profiles for subsequent compilation |
| **4** | C2 heavily optimized | Profile-guided machine code aimed at steady-state performance |

These are **HotSpot levels**, not five "JIT generations" or five stages that **every method must pass through**.

A common transition path:

```text
Level 0 (Interpreter)
       |
       v
Level 3 (C1 + profiling)
       |
       v
Level 4 (C2 optimized)
```

But other paths exist:

```text
Level 0 --> Level 2 --> Level 3 --> Level 4
       \--> Level 1
       \--> Level 4 (under certain conditions)
```

Heuristics can skip unnecessary levels, adjust compilation plans based on compiler queue length, or keep a method at a lower level if further investment is not worthwhile.

### 4.2. Why do C1 and C2 coexist?

C1 typically yields **early machine code** at low compilation cost; C2 typically delivers **deeper optimizations** once enough profile data exists. A long-running hot method benefits from C2. A very short, rarely used, or startup-only method may never need to reach level 4.

Do not conclude "level 4 is the right standard and other levels are performance bugs." Each level serves a different trade-off.

### 4.3. Compiler threads and compilation queues

C1/C2 normally run on HotSpot **compiler threads**; while a new version is being compiled, older compiled code or the interpreter can keep serving the application.

If the compiler queue grows long or compiler CPU usage is high, warm-up may slow down. Also understand that increasing compiler thread counts does not guarantee a faster app: they consume CPU/memory and can contend with worker threads/GC.

## 5. Compilation does not mean all code becomes machine code once

At least three states are worth distinguishing:

1. A method has no compiled entry yet and executes via the interpreter.
2. A method has a C1-compiled version and continues collecting profile data.
3. A method has a C2-optimized version, yet certain paths or guards can still route execution back to runtime/interpreter.

Compiled code can be **replaced, marked not-entrant/unused, swept from the code cache, or deoptimized** when conditions change. Seeing "method compiled" in logs does not guarantee every future invocation runs that same machine-code version.

### 5.1. What is the code cache?

The **code cache** stores JIT-generated native code and other runtime code components. It **is not the Java heap holding business objects**.

```text
JVM Process Memory (simplified)
+----------------------------------------+
| Java Heap                              |
|  Objects, arrays, application data     |
+----------------------------------------+
| Metaspace / class metadata             |
+----------------------------------------+
| Code cache                             |
|  JIT compiled machine code             |
|  Interpreter/runtime stubs             |
+----------------------------------------+
| Thread stacks, GC/JIT native memory... |
+----------------------------------------+
```

This diagram is only for orientation. Detailed layout depends on JVM, OS, and allocation policies.

**Do not assume `-Xmx` caps the entire process memory.** The heap is only one part; code cache, metaspace, thread stacks, direct buffers, and native allocations each have their own footprint.

## 6. Common JIT optimizations

HotSpot can apply many optimizations consistent with program semantics and profiles. Actual applicability depends on the compiler and target platform.

| Optimization | Idea | Conditions/limits |
| --- | --- | --- |
| Method inlining | Embed callee code into caller | Size heuristics, profile, call-site shape |
| Devirtualization | Specialize virtual call for actual target type | Guard/fallback path if profile changes |
| Constant folding | Precompute expressions with known values | Must not change observable side effects |
| Dead-code elimination | Remove work that cannot affect results | Must not drop valid side effects |
| Loop optimization | Optimize loops, hoisting, or conditional unrolling | Must preserve effect ordering and checks |
| Escape analysis | Determine if an object escapes analysis scope | Enables scalar replacement/lock elimination |
| Range-check elimination | Avoid redundant bounds checks when proven safe | Must preserve exception behavior on violation |
| Intrinsics | Replace certain operations with specialized code | Depends on JDK, CPU, flags, and API |

These names describe **capabilities**, not a guarantee that "every loop you write will be vectorized by the JIT."

### 6.1. Inlining and devirtualization

Example:

```java
interface FeeRule {
    int apply(int cents);
}

static int calculate(FeeRule rule, int cents) {
    return rule.apply(cents);
}
```

If the call site mostly receives one type, the JIT may guard on the receiver type and inline the common branch. If another type later appears, the guard can route to an appropriate branch or trigger deoptimization.

Crucial point: **Java must still support every valid implementation of `FeeRule`**. The profile creates an optimization opportunity; it never changes the interface contract.

### 6.2. Escape analysis and object allocation

```java
record Point(int x, int y) { }

static int distanceLike(Point point) {
    return point.x() * point.x() + point.y() * point.y();
}

static int compute(int x, int y) {
    return distanceLike(new Point(x, y));
}
```

If C2 proves the `Point` object does not need to exist as an observable heap object, it **may** eliminate the allocation via **scalar replacement**. However:

- There is no guarantee the code above is always optimized to zero allocations.
- `record` does not automatically mean "the object lives on the stack."
- You should not replace clean API design with heavy manual object reuse based purely on programmer guesswork.

**Java 27 HotSpot documentation explains that escape analysis can eliminate allocations and locks; it does not promise to replace every heap allocation with stack allocation.**

## 7. OSR: optimizing a currently running loop

**On-Stack Replacement (OSR)** lets HotSpot transition **mid-execution** of a loop from interpreted/C1 code into an appropriate compiled version, typically at a *backedge*.

```java
static long longLoop(int iterations) {
    long sum = 0L;
    for (int i = 0; i < iterations; i++) {
        sum += (i * 31L) ^ (i >>> 3);
    }
    return sum;
}
```

Even if `longLoop` is called **only once**, a loop running many iterations can be considered hot. The JVM does not have to wait for the method to return and be called thousands more times before compiling.

```text
longLoop() enter
      |
      v
Interpreter runs loop, counts backedges
      |
      +---- OSR compile request ----> compiled OSR entry
      |                                 |
      +----------- transition at suitable point
                                        |
                                        v
                            run remainder in machine code
```

**OSR is not deoptimization.** OSR is the process of *moving execution into compiled code* for an active execution; deoptimization is the process of *leaving optimized compiled code* when needed to preserve behavior.

### 7.1. Recognizing OSR in compilation logs

With `-XX:+PrintCompilation`, some lines show a `%` symbol indicating the compilation is **OSR**. Actual log formatting and tier levels vary across versions/runtimes/workloads; do not assume every loop exceeding a fixed iteration count will produce `%`.

## 8. Speculative optimization: controlled assumption-based optimization

The JIT does not optimize solely what can be proven statically from bytecode. It can also use profiles to "bet" on the common case, while retaining a **correct execution path** if conditions change.

Example:

```java
interface Parser {
    int parse(String input);
}

static int useParser(Parser parser, String input) {
    return parser.parse(input);
}
```

If `useParser` sees only one implementation during warm-up, the JIT can:
1. Rely on type profile data or class hierarchy analysis to optimize the virtual call.
2. Inline code from the common implementation.
3. Keep the guards or dependencies needed to detect when the assumption becomes invalid.

If a new implementation later appears, HotSpot can **deoptimize** or take an alternate path.

### 8.1. Profiles are observed data, not laws of the future

Suppose the first 100,000 requests carry the same payload type, while the 100,001st request comes from a tenant with a different data type. The JVM must still behave correctly, even though earlier profiles favored the first type.

This is why C2 can optimize aggressively without turning runtime conditions into unconditional assumptions.

## 9. What is deoptimization?

**Deoptimization** is the mechanism by which HotSpot **abandons an optimized version of compiled code** when its assumptions no longer hold or execution must transition to another state, restoring program state to continue with exact semantics.

```text
Compiled C2 code
      |
      | Guard/uncommon trap or compiled-code dependency invalidated
      v
Deoptimization
      |
      | Reconstruct corresponding Java-level state
      | (locals, operand stacks, inlined frames if needed)
      v
Interpreter / safe code path
      |
      | New profile, heuristics decide
      v
May recompile
```

Deoptimization is often associated with **speculation**, though you should not claim it has only a single cause.

Illustrative categories of causes:

- Type profile changes at a call site.
- Class hierarchy changes as new classes load, invalidating assumptions.
- A "rare" path unoptimized in compiled code gets executed.
- A runtime condition or dependency makes the current compiled version unsuitable.

**Deoptimization does not mean the JVM discards side effects that already occurred** or restarts the entire request from scratch. The runtime reconstructs the appropriate execution state to continue with correct semantics.

### 9.1. What does "uncommon trap" mean?

The JIT can optimize the common branch and place an **uncommon trap** on a case predicted to be rare. When that rare branch actually executes, the trap transfers control back to the runtime, potentially triggering deoptimization.

Conceptual example:

```java
static int score(Object value) {
    if (value instanceof String s) {
        return s.length();
    }
    return 0;
}
```

If most runs pass a `String`, the JIT may optimize for that branch. When an `Integer` suddenly appears, the program must still return `0`, possibly via a guard or less-common path. **You must not assert that an `Integer` invocation is guaranteed to hit an uncommon trap**; C2 might have emitted full fallback branches or used another strategy.

### 9.2. Deopt is not an application exception

| Phenomenon | Meaning |
| --- | --- |
| `NullPointerException` | Exception under Java semantics; app should handle/fix if unintended |
| Deoptimization | JVM switches how compiled code executes to preserve semantics |
| Compilation failure | Runtime failed to produce a specific compiled version; can continue via other code |
| Code cache full | Capacity pressure on native code area; may restrict new compilations |
| `OutOfMemoryError` | Allocation failure or resource limit hit; distinct from deopt |

Applications should not catch or treat deoptimization as an ordinary exception; it is an internal runtime mechanism.

## 10. Why does deoptimization need to reconstruct frames?

C2 can inline multiple methods together, eliminate allocations, or optimize intermediate values. As a result, physical stack frames in compiled code may **not match individual Java method frames** as in the interpreter.

During deoptimization, the JVM uses metadata/debug information attached to the compiled code to reconstruct the state corresponding to bytecode execution, including inlined frames, local values, and the continuation point.

**The ability to reconstruct state is what makes speculative optimization safe.** If the JVM cannot restore valid state at a potential deopt point, that optimization cannot be applied in that manner.

### 10.1. How do escape analysis and deopt coexist?

If the JIT scalar-replaced an object and later must fall back to the interpreter at a point requiring a real object reference, the runtime may have to **materialize the object** while reconstructing state.

Do not interpret "no allocations seen on the benchmark hot path" as meaning the JVM altered Java object identity or erased observable program semantics.

### 10.2. Does deoptimization have a performance impact?

It can. State transitions, invalidating compiled versions, or recompiling consume CPU and can cause latency variance. However:
- A few deopts during warm-up are normal.
- Not every deopt noticeably affects p99.
- Only frequent deopts on a hot path or accompanying compile churn warrant deep investigation.

## 11. Hands-on example: observing compilation, warm-up, and type profile changes

The program below deliberately invokes an interface method many times and then swaps the implementation. It **does not guarantee** triggering a deopt on every machine/JDK—it is an example for observing the JIT and verifying correctness when the profile changes.

```java
public final class TieredCompilationDemo {
    interface FeeRule {
        int apply(int amount);
    }

    static final class StandardRule implements FeeRule {
        @Override
        public int apply(int amount) {
            return amount - 5;
        }
    }

    static final class PremiumRule implements FeeRule {
        @Override
        public int apply(int amount) {
            return amount - 7;
        }
    }

    private static volatile long sink;

    static long calculate(FeeRule rule, int rounds) {
        long total = 0;

        for (int i = 0; i < rounds; i++) {
            total += rule.apply(i & 1_023);
        }

        return total;
    }

    public static void main(String[] args) {
        FeeRule standard = new StandardRule();

        // Warm-up phase: call site mostly sees StandardRule.
        for (int i = 0; i < 40_000; i++) {
            sink = calculate(standard, 1_024);
        }

        FeeRule premium = new PremiumRule();

        // Now calculate's call site receives an additional type.
        long afterChange = calculate(premium, 1_024);
        sink = afterChange;

        System.out.println("Result: " + sink);
        // Result must be correct regardless of interpreter/C1/C2 choice.
    }
}
```

Compile:

```text
javac TieredCompilationDemo.java
```

Run normally while printing compilation activity:

```text
java -XX:+PrintCompilation TieredCompilationDemo
```

Log lines will interleave with application output. You may see tiers and methods compiled or marked not-entrant, yet **you should not predict line counts, exact timing, or a specific deopt event** because runs and configurations vary.

This example uses enough iterations to make JIT activity observable across environments, though you should still avoid running it on shared/heavily loaded systems; do not deploy sample benchmarks as uncontrolled production load.

### 11.1. Comparing against interpreter-only

```text
java -Xint TieredCompilationDemo
```

`-Xint` instructs HotSpot to run bytecode using only the interpreter, disabling JIT compilation. This run can be **much slower** for the CPU-bound example above.

Run with default settings again:

```text
java TieredCompilationDemo
```

Timing differences reflect **many factors** including interpreter, warm-up, compilation, CPU scheduling, and JVM setup. Do not treat two raw measurements as a publishable benchmark.

### 11.2. Points to observe

- The result must be identical between `-Xint` and normal mode.
- Compiler and application CPU usage vary by phase.
- Code is not compiled only after a method is called many times; OSR can occur.
- A new type does not necessarily trigger a deopt every time.
- Performance across two runs can differ due to background JIT scheduling and environment conditions.

## 12. Java 27 flags for observing the JIT

The options below remain available in **Java 27 HotSpot**. They are intended for **controlled learning/diagnostics**, not recommended production defaults.

| Flag / command | Purpose |
| --- | --- |
| `-Xint` | Run interpreter-only; disable JIT |
| `-Xmixed` | Mix interpreter and compiled hot methods (default) |
| `-Xcomp` | Testing mode to force heavy compilation; **do not use in production** |
| `-XX:+PrintCompilation` | Print compilation events to the console |
| `-XX:-TieredCompilation` | Disable tiered compilation; does **not** disable the JIT |
| `-XX:ReservedCodeCacheSize=<size>` | Change the code cache limit (when backed by measurements) |
| `-XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation` | Write detailed XML compilation log |
| `-XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining` | Print inlining decisions |
| `-XX:CompileCommand=...` | Compiler directives for specific methods; use cautiously |

Examples:

```text
java -XX:+PrintCompilation TieredCompilationDemo

java -XX:+UnlockDiagnosticVMOptions -XX:+LogCompilation TieredCompilationDemo

java -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining TieredCompilationDemo
```

By default, `LogCompilation` can write `hotspot.log` in the working directory (or the path set via `-XX:LogFile`). The log can grow large, add overhead, and include class/method metadata; do not leave it enabled long-term in production indiscriminately.

### 12.1. Sample `PrintCompilation` output

A simplified line may look like:

```text
  100  123       3       TieredCompilationDemo::calculate (40 bytes)
```

This is purely a **format illustration**, not guaranteed program output. In many HotSpot builds, numbers like `3` or `4` indicate the compilation tier; `%` denotes OSR, `!` denotes a method with exception handlers in some formats, and status flags can vary across versions.

Do not label a line "deopted" solely upon seeing a special symbol without checking the exact format of your HotSpot build. Use tool documentation and detailed logs when proving root cause.

### 12.2. Why not enable `-Xcomp` to make an app "run fast"?

Java 27 `java` documentation describes `-Xcomp` as a mode for **testing JIT compilers**, not recommended for production. Forcing compilation increases startup cost, compilation pressure, and deprives the compiler of useful runtime profiles.

Letting the application decide when to compile is usually better. If startup needs optimization, measure with your workload and consider modern JDK-supported startup/runtime mechanisms rather than forcing JIT compilation of everything.

## 13. `jcmd`: inspecting compiler state and code cache

`jcmd` is a JDK diagnostic tool; exact commands depend on the JVM and supported diagnostic commands.

First list attachable JVMs:

```text
jcmd -l
```

Check commands supported by the target JVM:

```text
jcmd <pid> help
```

Useful HotSpot commands:

```text
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.queue
jcmd <pid> Compiler.codelist
```

Meaning:

- `Compiler.codecache`: status/layout of the code cache area.
- `Compiler.queue`: methods awaiting compilation.
- `Compiler.codelist`: list of compiled methods currently in the code cache (can be large).

**Do not treat an empty queue in a snapshot as meaning the JIT is inactive.** Compilations may have finished, the queue may be momentarily empty, or the app may have few hot methods.

### 13.1. When does the code cache warrant investigation?

- Logs/metrics show the code cache nearing full.
- The JVM warns about JIT/code cache or disabled compilation.
- Throughput/latency shifts after load increases or deploying many new code paths.
- Compiled code volume grows with class loading/hot-reload activity.

Code cache memory does **not** grow like the Java object heap. With tiered compilation, HotSpot can use a **segmented code cache** with non-method, profiled, and non-profiled regions; utilization of each region is also worth observing.

Avoid immediately raising `ReservedCodeCacheSize` just because numbers look large: first identify compilation causes, code scope, and process native memory pressure.

## 14. Java Flight Recorder: viewing JIT on a timeline

**Java Flight Recorder (JFR)** can record events related to compilation and runtime performance, depending on the profile/event settings. This is a good way to correlate:

- Compiler thread CPU.
- Compile events and compilation durations.
- Code cache pressure.
- Startup/warm-up times.
- GC pauses and allocations.
- Request latency over the same interval.

Start a short recording when authorized:

```text
jcmd <pid> JFR.start name=JitStudy settings=profile duration=60s filename=jit-study.jfr
```

Check status:

```text
jcmd <pid> JFR.check
```

Open `.jfr` files in Java Mission Control or supported JFR tools. **Do not assume `settings=profile` enables every deoptimization or compiler phase event at the needed granularity by default.** Check the event configuration on your actual JDK before concluding "no events = no deopts."

### 14.1. Timeline analysis pattern

```text
Application starts
    |
    +-- compiler CPU rises, many methods compiled
    |
    +-- request latency drops gradually after warm-up
    |
    +-- load changes, new type profiles appear
    |
    +-- JIT/deopt activity rises if assumptions break
    |
    +-- latency/throughput reaches new steady state
```

This is an investigative hypothesis, **not a rule**. CPU can be busy with GC, JSON parsing, TLS networking, class loading, or other work; correlate events rather than blaming every latency shift on the JIT.

## 15. Tiered compilation and GC: related, not identical

This article belongs in the JVM, memory, and GC chapter because the JIT affects object creation and CPU allocation; however, **GC and JIT have distinct responsibilities**:

- **JIT:** optimizes bytecode execution and produces compiled machine code.
- **GC:** identifies live objects and reclaims reusable heap space.
- **Runtime memory manager:** manages multiple memory regions, not just the heap.

For instance, if escape analysis eliminates an allocation, the GC may have fewer objects to process. If the JIT compiles CPU-intensive methods, compiler threads can contend with GC and application threads. Yet **there is no direct rule that "when GC runs, the JIT deopts" in every case**.

### 15.1. The code cache is not inside the GC-managed heap

Do not respond to a code cache warning by arbitrarily increasing `-Xmx` and expecting heap size to solve everything. Measure each area separately:

| Symptom | Where to look |
| --- | --- |
| Post-GC heap used climbs steadily | Object retention, allocation, GC |
| High compiler CPU during warm-up | Compilation events, code hotness, compiler queues |
| Code cache nearly full | `Compiler.codecache`, `ReservedCodeCacheSize`, compiled code profile |
| RSS grows while heap is stable | Metaspace, code cache, threads, direct/native memory |
| Latency rises when classpath/traffic shifts | Class loading, JIT activity, GC, concurrent workload |

Native Memory Tracking (NMT) can help inspect some JVM native memory regions, but it must be enabled per JVM guidance and does not guarantee tracking all allocations from external native libraries.

### 15.2. Do not tune GC when the problem is cold code

If a benchmark runs for only a few seconds and spends most of its time on class loading/JIT compilation, changing the GC may not address the goal. Conversely, a long-warmed-up service suffering long GC pauses needs heap/liveness analysis rather than assuming "not enough JIT."

## 16. Warm-up: startup latency differs from steady-state throughput

Two goals often conflict:

- **Time to first response / startup:** critical for CLIs, serverless, and short batch jobs.
- **Steady-state throughput:** critical for long-running services.
- **Tail latency:** critical for p95/p99/p99.9 response times.
- **Memory footprint:** critical in containers or RAM-constrained devices.

The JIT can improve throughput after warm-up while consuming resources during compilation. Thus, a setting suitable for a multi-day server may not fit a sub-second CLI command.

### 16.1. Tiered compilation already balances the default

Per Java 27 docs, HotSpot enables tiered compilation by default. Before changing it:
- Measure a representative workload.
- Define the metric to improve.
- Compare JDK build, heap, container/cgroup, and CPU budget.
- Observe compiler threads, code cache, and GC.
- Change flags only in rollback-capable experiments.

Do not apply old advice requiring `-server`, fixed `CompileThreshold`, or disabling tiered compilation from years-old blog posts without verifying against Java 27 docs.

### 16.2. AOT cache does not mean disabling the JIT

Modern JDKs offer **ahead-of-time cache** mechanisms for certain runtime preparation data/activities to improve startup. These mechanisms **complement** runtime compilation; do not claim "with AOT, the JVM no longer needs a JIT."

If a project uses an AOT cache/CDS, test startup, profile quality, and deployment environments using the same JDK and supported configuration. This lesson's focus remains the interpreter, JIT, and deoptimization.

## 17. Benchmarking properly: do not "benchmark the JIT" with an arbitrary loop

Unreliable example:

```java
long start = System.nanoTime();

for (int i = 0; i < 10_000; i++) {
    Math.abs(i);
}

System.out.println(System.nanoTime() - start);
```

The compiler can eliminate work with no observable result; measured time also mixes class loading, compilation, OS scheduling, and CPU thermals. A low number does not prove `Math.abs` is fast under every workload.

### 17.1. Better benchmarking practices

For microbenchmarks needing trustworthy numbers, use **JMH (Java Microbenchmark Harness)** and design an appropriate workload, including:

1. Proper warm-up, tracking when steady state is reached.
2. Multiple measurement iterations and multiple forked processes when needed.
3. Controlled varying inputs so the compiler cannot eliminate the entire computation.
4. No allocations, logging, or I/O in places outside the intended measurement.
5. Reporting JVM version, CPU, OS, flags, container limits, and GC.
6. Separating throughput, latency, allocation rate, and compilation effort.
7. Not generalizing microbenchmarks to an entire architecture without testing a real workload.

**A good Java benchmark measures a task rather than trying to force "deopts" by breaking program semantics.** Studying internal events requires JVM tooling and controlled tests.

### 17.2. Why "10 seconds of warm-up" is not a universal rule

An app with few classes and tight CPU loops may warm up quickly; a system with many dependencies, rare endpoints, and many dynamic types may take significantly longer to warm up under **real traffic**. Track compilation rates and actual results rather than relying on a fixed number of seconds.

## 18. When should you intervene in compilation policy?

In many applications, **keep defaults**. Consider flags only with concrete evidence:

| Context | Steps before changing flags |
| --- | --- |
| Startup too slow | Analyze class loading, dependency initialization, JFR startup, and JIT CPU |
| High compile CPU during warm-up | Check hot methods, core count, compiler queues |
| Low steady-state throughput | Profile application hot paths, allocations, locking, I/O |
| Code cache pressure | Inspect `Compiler.codecache`, class loading/code churn |
| Repeated deoptimization | Inspect type profiles, dynamic class changes, uncommon traps, and hot spots |
| Unstable benchmark results | Redesign measurement/warm-up and add multiple forks |

Do not use `-Xint` or `-XX:-TieredCompilation` as a production optimization simply because a short test showed faster startup. Each change affects multiple goals and can degrade long-term throughput.

### 18.1. Compiler directives and `CompileCommand`

HotSpot provides compiler directives/`-XX:CompileCommand` for deep diagnostic scenarios, such as restricting compilation or observing a specific method.

This is a **compiler intervention tool**, not a public API guaranteeing faster application performance. For example, excluding a method from compilation can help isolate a specific HotSpot bug, but can also slow the service down dramatically. Do not alter compiler policy in production "to try your luck."

## 19. Common misconceptions and errors

| Misconception | Reality |
| --- | --- |
| "`javac` is the JIT" | `javac` generates bytecode ahead of time; the JIT produces native code at runtime |
| "Java always interprets every line" | HotSpot can compile hot methods/loops to machine code |
| "Every method goes through level 0 → 1 → 2 → 3 → 4" | Tier policy chooses multiple paths and can skip levels |
| "C1 is an obsolete JIT no longer used" | C1 still participates in HotSpot Java 27's default tiered compilation |
| "C2 always compiles right at startup" | The compiler relies on heuristics/profiles and queues |
| "After exactly N calls it will compile" | Thresholds are dynamic, factoring in backedges, size, and runtime state |
| "OSR and deoptimization are the same" | OSR moves an active loop into compiled code; deopt leaves unsuitable compiled code |
| "Deopt = application bug" | Deopt is usually a valid fallback for speculative optimization |
| "The JVM restarts the request from the beginning on deopt" | The runtime reconstructs execution state at the right continuation point |
| "Once C2 inlines a method, other types will be mishandled" | Guards/deoptimization preserve Java semantics |
| "Records are guaranteed by the JIT to allocate on the stack" | Escape analysis can eliminate allocations; no universal guarantee |
| "Switching GC will erase all JIT latency" | GC and JIT have separate responsibilities; measure the source |
| "Increasing `-Xmx` fixes code cache full" | The code cache is a separate memory area from the Java heap |
| "`-Xcomp` is a production performance flag" | It is a JIT testing mode, not recommended for production |
| "If `-Xint` starts fast, disabling JIT permanently is good" | Startup and steady-state throughput are different goals |
| "A single `PrintCompilation` run captures all deopts" | Output depends on settings and is not a complete trace of all runtime events |
| "With JIT, benchmarking a loop once is enough" | Warm-up, compiler optimizations, and environment skew single-shot numbers |
| "Java 27 forces every JVM to use C1/C2" | C1/C2 are HotSpot details, not a JVM Specification requirement |

## 20. JIT investigation checklist in Java 27

Before concluding performance is impacted by the JIT, answer:

1. Is the JVM truly **HotSpot/OpenJDK Java 27**?
2. Is the workload a short CLI or a long-running service? Is the goal startup, throughput, or p99?
3. Is tiered compilation enabled by default as expected?
4. Is there evidence from JFR, compiler logs, or `jcmd` about the compile queue/code cache?
5. Have hot methods and call/backedge counts reached levels where JIT applies?
6. Did the event occur during warm-up or steady state?
7. Do type profiles vary across endpoints, tenants, or data distributions?
8. Are there actual deopt events, or merely guesses from latency?
9. Are code cache, heap, metaspace, and native memory measured separately?
10. Is JIT activity correlated with GC, class loading, threads, and I/O?
11. Does the benchmark use proper warm-up/forks/repeated runs and guard against dead-code elimination?
12. Are tuning changes rollback-safe and tested against real load?
13. Are any obsolete flags from older JDK guides being used?
14. After every optimization, does the application remain functionally correct and thread-safe?

**Remember:** The interpreter lets Java start immediately; C1 produces early compiled code and can gather profiles; C2 uses profiles for deep optimization; OSR accelerates active loops; deoptimization lets HotSpot exit invalid assumptions **while preserving Java semantics**. Reliable optimization starts with profiling and measurement, not changing a random JVM flag.

## Official references

- [Java SE 27 — Java Virtual Machine Guide](https://docs.oracle.com/en/java/javase/27/vm/index.html): overview of HotSpot JVM and compilation.
- [Java SE 27 — HotSpot Virtual Machine Performance Enhancements](https://docs.oracle.com/en/java/javase/27/vm/java-hotspot-virtual-machine-performance-enhancements.html): tiered compilation, segmented code cache, and escape analysis.
- [Java SE 27 — Garbage Collection Ergonomics](https://docs.oracle.com/en/java/javase/27/gctuning/ergonomics.html): default C1/C2 tiered compilation state and tuning principles.
- [Java SE 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xint`, `-Xcomp`, `-Xmixed`, JIT/compiler flags, code cache, and diagnostic options.
- [Java SE 27 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): compiler commands, code cache, and JFR.
- [Java SE 27 — The `javap` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): inspecting bytecode with `-c`.
- [Java SE 27 — Java Virtual Machine Specification](https://docs.oracle.com/javase/specs/jvms/se27/html/index.html): bytecode model, frames, runtime data areas, and execution semantics.
- [OpenJDK — HotSpot Tiered Compilation Policy](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/compiler/compilationPolicy.hpp): interpreter/C1/C2 level descriptions in HotSpot source (implementation detail, subject to change).
- [OpenJDK — Deoptimization Implementation](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/deoptimization.cpp): mechanism for reconstructing interpreter state from compiled frames (implementation detail).
- [OpenJDK — JMH](https://openjdk.org/projects/code-tools/jmh/): Java microbenchmark harness.
