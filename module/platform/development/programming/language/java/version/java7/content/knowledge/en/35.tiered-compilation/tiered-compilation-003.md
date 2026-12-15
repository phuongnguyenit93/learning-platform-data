# Tiered JIT: The Relationship Between Startup Time and Steady-State Performance

## 1. The Problem: Fast at Startup or Fast Over the Long Run?

A Java program can respond very fast after running for a while, yet its very first requests are slower. Conversely, a configuration that performs well right at startup may not yield the best throughput a few minutes later. That is one of the central problems solved by HotSpot's **tiered compilation** (tiered JIT compilation).

**Main idea:** instead of forcing all bytecode through an aggressive optimizer right from the start, HotSpot uses an **interpreter**, the faster **C1** compiler, and the deeply optimizing **C2** compiler (in HotSpot configurations using these compilers), along with profiling data collected while the program actually executes. In doing so, the JVM balances:

- **Startup:** time from process launch until the application becomes ready to work.
- **Warm-up:** time/work required for hot paths to be detected, compiled, and optimized.
- **Steady state:** the phase of relatively stable performance behavior under the same workload type, after activities such as class loading, JIT compilation, and primary cache population have settled.

Tiered compilation remains the current mechanism, **enabled by default in standard HotSpot Server VMs**. Although this topic is placed under Java 7 because tiered compilation emerged around that era, the material below focuses on **modern HotSpot/JDK (Java 17+)** and currently supported tools.

> **There is no guarantee that “running N iterations” promotes every method to C2 or yields stable performance.** A method might not be compiled, might be compiled multiple times, might be deoptimized, or might continue to vary in performance as data and runtime conditions change.

## 2. Distinguishing Three Milestones Commonly Lumped Together as “Startup”

| Milestone | What Is Measured | Examples and Notes |
| --- | --- | --- |
| **Process/JVM startup** | From process creation and JVM initialization to a milestone inside the program | VM initialization, class loading/linking, runtime, modules, static initializers; external wall clocks also include OS process creation overhead |
| **Application readiness / time to first response** | Until the application accepts requests or completes the first request | May include DI container, config, DB connections, HTTP listener, lazy initialization; not identical to JIT time |
| **Warm-up to stable service** | Until throughput, latency, and load behavior are relatively stable | JIT compilation, profiling, caches, connection pools, GC, and CPU scaling can all contribute |

**Example:** a service logs “Started” after 2 seconds, yet the first request takes 400 ms, while after 3 minutes p95 latency drops to 40 ms. You cannot attribute that entire difference to the JIT without separating factors such as reading configuration, TLS, I/O, pools, and caching.

**Low startup time** and **high steady-state throughput** are distinct objectives. Tiered compilation tries to avoid trading one away too heavily for the other, though each application must choose priorities based on its actual lifecycle.

## 3. What Does HotSpot Do Before Deeply Optimized Code Exists?

Java source is compiled by `javac` into **bytecode** in `.class` files. When the JVM runs, bytecode can initially be executed by the **interpreter**; the JVM records method invocation frequency, loop execution frequency, and profiles of branches/object types to guide compilation decisions.

HotSpot has two key compilers in the traditional tiered model:

1. **C1:** compiles quickly and produces native code early; certain C1 levels also include instrumentation to collect profiles.
2. **C2:** optimizes more deeply and generally takes more CPU/compilation time; can use collected profiles to optimize frequently taken paths.

High-level diagram:

```text
                         Java bytecode
                                |
                                v
                     Interpreter (starts)
                                |
               observes calls / loops / types
                                |
                   policy selects compile
                        /               \
                       v                 v
                   C1 code           direct to C2
                (faster to get     (policy-dependent,
                 early code)        certain cases)
                       |
           runs and collects more profile
                       |
                       v
                  C2 optimized code
                       |
               guard/assumption fails?
                       |
                       v
              deoptimization -> continue and possibly recompile
```

This is a **schematic**, not a requirement that every method follow a strict linear chain. Compilation policy can promote levels, compile at a particular tier, or skip compilation if a method is not hot enough. Inlining can also make a method “appear” inside the compiled code of its caller rather than having a distinct native code entry easily spotted in logs.

### Why Not Use C2 Immediately for Every Method?

C2 can produce high-quality native code, but it requires analysis and optimization work. Compiling all methods at startup consumes CPU, memory/code cache, and time, while many methods run only a few times. Actual runtime profiling data also tells C2 which branches and types are common so it can optimize more effectively.

C1 lets frequently called methods escape interpreter speed early while supplying data for deeper optimization decisions. Consequently, the application achieves useful performance early while preserving the ability to reach high throughput over long runs.

## 4. Compilation Levels in Tiered HotSpot

A **reference model for HotSpot C1/C2** commonly uses five execution levels:

| Level | Engine | Key Point |
| ---: | --- | --- |
| **0** | Interpreter | Executes bytecode; can collect runtime data |
| **1** | C1, basic optimizations, no extra profiling | Early native code when policy needs no further profile for that path |
| **2** | C1 with limited profiling | Invocation and backedge counts; lower profiling overhead than full level |
| **3** | C1 with fuller profiling | Collects profiles to support deep optimization |
| **4** | C2 | Deeply optimized native code; can leverage observed profiles |

**C1** handles levels 1–3, and **C2** handles level 4 in the traditional HotSpot model. A typical path can be **0 → 3 → 4**, though **it is not a mandatory rule**. When C1/C2 queues, runtime duration, and hotness vary, HotSpot can choose other paths. This describes a JVM implementation: it is not part of the Java Language Specification, and there is no Java SE API for an application to demand that every method reach level 4.

### Two Kinds of “Hotness” That Commonly Trigger Compilation

- **Method invocation:** a method is called many times.
- **Loop backedge:** a loop executes many iterations, even if the enclosing method is invoked very few times.

For long loops, HotSpot can use **on-stack replacement (OSR)** to transition execution of a running loop from the interpreter or older code to a compiled version at an appropriate point, rather than waiting for the method to return and be called again. Seeing an OSR entry in the compilation log does not mean the entire method has always run in C2 from method entry.

## 5. Relationship Between Startup, Warm-Up, and Steady-State Throughput

### 5.1. During the First Requests

A freshly started JVM must load/link classes, run static initializers, allocate objects, and build runtime metadata. Many paths are still executed by the interpreter or only have C1 code. Some profiles are not yet rich enough for the compiler to apply optimizations based on real behavior.

Hence the first requests may incur:

- framework initialization cost and external resources (database, DNS, TLS, disk);
- class loading and initialization work;
- interpreter/C1 execution time on hot code;
- CPU cost of JIT compilation running concurrently;
- caches and pools not yet populated.

**Conclusion:** C1 helps accelerate early execution, yet there is no fixed formula like “startup improves by X%” or “first request is Y times faster.” Ratios depend on workload, JDK version, CPU, deployment, and environment.

### 5.2. As the JVM Warms Up

As requests/loops repeat, the JVM gathers profiles, enqueues hot methods for compilation, and installs new code. Common optimizations seen in C2 include:

- **Inlining:** replacing a call with the callee body when judged beneficial.
- **Loop optimization:** improving loop structure and eliminating redundant checks when conditions allow.
- **Escape analysis:** analyzing object lifetime scope to enable scalar replacement and eliminate unnecessary allocations or synchronization when valid.
- **Speculative optimization:** exploiting common type/branch profiles paired with guards to preserve correctness if assumptions change.

The JIT can run on compiler threads while application threads continue serving requests. This helps ongoing responsiveness, though **CPU utilization during warm-up** can be higher than at steady state. If a container is CPU-throttled, compiler threads also compete with application threads for CPU and can temporarily increase request latency.

### 5.3. Once the System Is Relatively Stable

Once hot paths are appropriately compiled and caches and pools stabilize, the application can achieve **higher throughput** and **lower CPU cost per request** than during the initial phase.

However, **steady state does not mean the JVM has stopped compiling altogether**. New hot paths, new data, newly loaded classes, class unloading, deoptimization, or methods newly becoming hot can keep the JIT active.

A shift in request mix from 90% reads to 90% writes can invalidate previous assumptions about “warmed-up code” under the new workload. Thus steady-state throughput must be stated **relative to the measured workload distribution**, not as an immutable property of the entire JVM.

## 6. Trade-offs Between Early Compilation and Deep Optimization

| Strategy / Phenomenon | Startup and Warm-Up | Long Running | Costs / Risks |
| --- | --- | --- | --- |
| **Interpreting longer** | Little upfront JIT compilation cost | Hot methods are typically slower than optimized native code | Spends CPU interpreting bytecode |
| **Early C1 code** | Can speed up while the app is warming up | May not be as optimized as C2 | Requires compilation; incurs profiling overhead at corresponding levels |
| **C2 for hot methods** | May take time to gather profiles / wait for compiler | Potential for higher throughput and better hot-path latency | Higher compiler CPU and code cache footprint |
| **Default tiered** | Balances time-to-code, profile data, and compiler resources | Allows paths worth investing in to advance to C2 | Dynamic behavior; not every method passes through all levels |
| **C1-only in an experiment** | May shorten warm-up on some workloads | May lose deep C2 optimizations | Results depend on workload and JVM build |
| **Forcing interpreter-only as a control** | Avoids JIT compilation | Typically markedly slower on CPU-bound code | Not representative of normal production configuration |

Depending on the application, **time to first response** may matter more than throughput after 10 minutes. For instance, a CLI existing for 200 ms differs dramatically from a backend serving millions of requests over days.

### Three Application Contexts

**Short-lived CLI:** if a process lives only 1–2 seconds, it may exit before some deep optimizations can amortize JIT cost. Measure total *process completion time*, under appropriate cold/hot OS cache conditions.

**Long-lived API service:** startup may represent a tiny fraction of total runtime, while steady-state throughput, p95/p99 request latency, CPU, and GC dominate priorities. Still, rolling deployments and autoscaling introduce new demands: pods must become ready quickly, and initial requests after scale-out must not cause severe latency spikes.

**Serverless / scale-to-zero:** cold starts happen much more frequently; reducing class loading, initialization, and eager resource setup can help alongside JIT tuning. Measure time from trigger request to actual response, not just when the JVM prints “main started.”

## 7. Deoptimization: Why Can Fast Code Slow Down Again?

C2 can optimize based on profiles observed by the JVM. For instance, during one period an interface has only one implementation; the compiler can inline that common branch and insert a check to ensure correctness. When runtime encounters a case breaking that assumption, **deoptimization** can transfer execution back to a safer form, and the JVM may recompile later.

Example sequence:

```text
Warm-up: 99% of calls are type A
    -> C2 optimizes path A
    -> requests shift to 50% type B
    -> guard may fail, triggering deoptimization/recompile
    -> latency rises temporarily, then stabilizes again
```

This is an **illustrative scenario**, not a claim that the JVM deoptimizes on every change in type distribution. Compilation, OSR, and deoptimization are reasons why “stability” should not be interpreted as monotonically increasing performance forever.

## 8. Java 17+ Example: Observing Early to Late Batches

The standalone example below repeatedly calls a CPU-bound method, times each batch with `System.nanoTime()`, and stores the result in a `volatile` field so the JVM must preserve observable effects. It helps **observe changes over time**, though it is insufficient to pinpoint exact C2 transition times or serve as a scientific microbenchmark.

Save as **`TieredWarmupDemo.java`**:

```java
import java.util.Locale;

public class TieredWarmupDemo {
    private static volatile long observable;

    private static long calculate(int limit) {
        long sum = 0;
        for (int i = 1; i <= limit; i++) {
            sum += (long) i * i;
        }
        return sum;
    }

    public static void main(String[] args) {
        final int batches = 12;
        final int operationsPerBatch = 20_000;

        for (int batch = 1; batch <= batches; batch++) {
            long start = System.nanoTime();
            long checksum = 0;

            for (int op = 0; op < operationsPerBatch; op++) {
                checksum += calculate(100 + op % 25);
            }

            observable = checksum;
            double milliseconds =
                    (System.nanoTime() - start) / 1_000_000.0;

            System.out.printf(Locale.ROOT,
                    "Batch %02d: %.3f ms%n", batch, milliseconds);
        }

        System.out.println("Completed batches: " + batches);
        System.out.println("Result preserved: " + (observable != 0));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 TieredWarmupDemo.java
java TieredWarmupDemo
```

The stdout consists of 12 `Batch XX: ... ms` lines followed by these two **exact** final lines:

```text
Completed batches: 12
Result preserved: true
```

Per-batch timings vary with CPU, JDK, OS scheduler, compiler threads, system state, and which methods the JVM compiled. **Do not invent a fixed sequence of timings** for other machines. Later batches running faster than early ones can result from JIT compilation, CPU caches, and other factors; that alone is insufficient proof that only C2 caused the change.

### Comparing Three Execution Modes

To view actual compilation activity, run:

```bash
java -XX:+PrintCompilation TieredWarmupDemo
```

Logs contain lines describing compiled methods, sometimes including compiler level or OSR markers (depending on the HotSpot build). Line count and ordering are **not fixed**, because the JVM may compile standard library classes alongside the program itself.

Interpreter-only control:

```bash
java -Xint TieredWarmupDemo
```

`-Xint` disables the JIT to run bytecode in the interpreter, making it suitable as a **diagnostic baseline**. It generally slows down repetitive CPU work and should not be used by default in production.

Testing a policy capping compiler levels (on HotSpot builds supporting this flag):

```bash
java -XX:TieredStopAtLevel=1 TieredWarmupDemo
```

This configuration restricts promotion to higher compiler tiers in HotSpot builds supporting `TieredStopAtLevel`. It **may** reduce compilation cost for some short-lived apps, yet it **may** also reduce steady-state performance by preventing C2 optimizations. This is a **HotSpot implementation flag**, not guaranteed on every JVM; test and verify with `java -XX:+PrintFlagsFinal -version` for your exact runtime.

**Timing scope note:** the program prints batch timings only after `main` begins; it **does not measure process creation, JVM startup, or real service readiness time**. Therefore, do not use batch timings to claim “the JVM started in 3 ms.”

## 9. Separating JVM Startup Cost and JIT Warm-Up in Measurements

To evaluate the relationship between the two phases, design measurements that separate them.

### 9.1. Measuring Cold Start

Launch **multiple fresh processes**, each serving as one measurement. For real applications, the endpoint is a readiness signal or the first response. Record:

- time from launch to readiness;
- time from launch to first successful request;
- p50/p95 across multiple cold starts;
- OS page cache state, JDK version, CPU/memory limits, and image/heap size;
- number of loaded classes, analyzing when class loading/initialization takes significant time.

For CLI applications, external tools like `/usr/bin/time` on supporting OSes report total wall-clock time:

```bash
/usr/bin/time -p java TieredWarmupDemo
```

On Windows PowerShell, you can use:

```powershell
Measure-Command { java TieredWarmupDemo | Out-Null }
```

Both commands measure **the process duration of the demo program itself**; they do not synthesize a readiness API. They include executing all 12 batches, so the output should not be labeled “JVM initialization time only.” For backends, use an external harness waiting on readiness or actual requests.

### 9.2. Measuring Steady-State Throughput and Latency

To measure hot code, run a **controlled warm-up** with a representative workload before measuring. Measure at least:

- throughput (ops/s or requests/s);
- median and p95/p99 latency;
- CPU usage, quota throttling if applicable, and allocation/GC activity;
- compilation activity, code cache, and deoptimization if JIT effects are suspected;
- throughput once the service has sustained load long enough.

**Do not pick “warm up for 10,000 calls” by guesswork.** One method called 10,000 times may become hot, but a service has thousands of other code paths; very short methods, loop-free methods, or distinct request paths warm up differently.

### 9.3. Checking Whether Warm-Up Has Stabilized

For example, split load into 30-second or 1-minute windows and check:

1. Are throughput and latency in the later windows still shifting significantly?
2. Have compiler CPU usage and compile/deopt events subsided or are they still high?
3. Has GC reached a relatively representative cycle?
4. Have caches and connection pools reached production-like state?
5. When the workload shifts phases, do results still hold?

Charts do not have to be completely flat; noise is always present. The goal is to **compare alternatives under identical conditions**, across multiple independent runs, reporting variance.

## 10. Using JMH to Measure Warmed-Up Methods

Calling `System.nanoTime()` manually inside a loop is error-prone because the JIT can inline, eliminate unobservable computations, constant-fold, or change optimizations across iterations. **Java Microbenchmark Harness (JMH)** is the Java/JVM benchmarking tool maintained by OpenJDK; it provides warm-up iterations, measurement iterations, fresh process forks, and result consumption.

The snippet below is a **JMH benchmark class, not a standalone program you can run with `javac` without JMH dependencies**:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
public class TieredJmhBenchmark {
    @Param({"100", "500"})
    public int limit;

    @Benchmark
    public long sumSquares() {
        long sum = 0;
        for (int i = 1; i <= limit; i++) {
            sum += (long) i * i;
        }
        return sum;
    }
}
```

The JMH runner and dependencies (including the `jmh-generator-annprocess` annotation processor) must be configured according to the JMH version in use. The annotations mean:

- `@Warmup`: iterations run before measurement so the JVM has an opportunity to compile and stabilize.
- `@Measurement`: iterations from which primary metrics are collected.
- `@Fork(3)`: runs independent JVM forks to reduce dependence on a single process's history.
- `@Param`: tests multiple work sizes; results for each value should be read separately.
- The benchmark's return value is consumed by JMH to curb forms of dead-code elimination.

**Limitation:** JMH measures microbenchmarks at steady state as configured; it **does not inherently measure service startup**. To evaluate end-to-end startup, use an external harness spawning processes and monitoring readiness. Do not infer that “a method with low ns/op” implies the application will become ready faster.

## 11. Current JIT Observation Tools

| Tool / Flag | Purpose | Things to Remember |
| --- | --- | --- |
| `-XX:+PrintCompilation` | Prints method compilation events | Shows when/at what level methods compile; log is not a throughput metric |
| `-XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining` | Displays inlining decisions | Large output, can affect measurements; use during investigation |
| `-Xlog:class+load=info` | Tracks class loading | Helps separate class-loading startup cost from JIT warm-up |
| `-Xlog:gc=info` | Tracks GC | Latency/throughput are also affected by GC |
| `-XX:StartFlightRecording=filename=jit.jfr,settings=profile,dumponexit=true` | Captures Java Flight Recorder (JFR) on supporting JDKs | Analyze CPU, allocations, JIT, and available events with JDK Mission Control or JFR CLI tools |
| `-XX:+PrintFlagsFinal -version` | Prints current JVM flags and default/effective values | Verify flags before benchmarking, as JDK/vendors may differ |

Example launching the program with JFR:

```bash
java -XX:StartFlightRecording=filename=jit.jfr,settings=profile,dumponexit=true TieredWarmupDemo
```

This produces `jit.jfr` when the runtime supports JFR; recordings can contain sensitive data from real applications, so handle them according to internal policies. The `profile` configuration adds observation overhead; when comparing performance, use identical profiling settings or separate profile-capture runs from primary benchmark runs.

JFR, `PrintCompilation`, and GC logs are **complementary** sources: they describe system behavior within a run. Combine them with p95/p99, throughput, RSS, and CPU metrics before concluding whether a startup optimization degraded steady-state performance.

## 12. JIT Compilers and Memory: The Code Cache

Native code generated by the JIT lives in HotSpot's **code cache**. Tiered compilation can generate multiple machine-code versions of a method across tiers along with profiling data, incurring memory footprint and code-management work.

HotSpot supports a **segmented code cache** on appropriate configurations, separating non-method, profiled, and non-profiled code regions for better management. If the code cache is constrained and under pressure, the JVM may struggle to continue compiling; this degrades performance and must be diagnosed using live runtime data.

Do not blindly apply a `-XX:ReservedCodeCacheSize` value copied from an old blog post. Inspect defaults and actual usage on your running JDK/vendor/heap/workload. Increasing code cache can help applications with many hot methods, but it also consumes container memory budget.

**Compiler threads** consume CPU and native memory. In CPU-constrained environments, observing “slow requests right after deployment” may involve compilation contention, or JIT, GC, throttling, and cold caches occurring together; a timeline is needed to tell them apart.

## 13. Tuning: Changing Startup Can Change Steady State

### 13.1. Modes to Know

| HotSpot Mode | Purpose | Misconceptions to Avoid |
| --- | --- | --- |
| Default tiered | Balances startup/warm-up with long-term optimization | Does not guarantee every method reaches C2 |
| `-XX:-TieredCompilation` | Disables tiered compilation | Does not disable all JIT; completely different from `-Xint` |
| `-XX:TieredStopAtLevel=1` | Control experiment capping compiler level on supporting HotSpot builds | Can reduce compiler work, but hurts hot-code speed |
| `-Xint` | Interpreter-only execution | Used for analysis/comparison, not a default throughput optimization |
| `-XX:+PrintCompilation` | Diagnoses JIT compilation | Logging has overhead; do not enable casually in primary benchmarks |

Changing one flag can move **startup**, **warm-up duration**, **steady throughput**, **CPU**, and **memory** in different directions. Always compare multiple metrics across multiple runs while holding workload, Java version, hardware, and container limits constant.

### 13.2. When Should You Not Touch JIT Settings?

If measurements show startup is slow mainly due to running migrations, connecting to external services, loading config, warming DB caches, or disk I/O, adjusting `TieredStopAtLevel` will not fix the real bottleneck. Break down time by phase, identify the operations actually dominating cost, and only then experiment with flags.

If a long-running service has good latency and CPU behavior, **do not disable tiered compilation by default** just to shave a few hundred milliseconds off startup. You could pay for it over many hours of operation afterwards.

### 13.3. Current AOT Techniques Complementing Startup/Warm-Up

In modern JDKs, an **Ahead-of-Time (AOT) cache** has been introduced to store certain artifacts of class loading and linking before application execution; JDK 24 introduced AOT class loading and linking (JEP 483). JDK 25 added **AOT method profiling** (JEP 515) to reuse profiles from a training run, giving the JVM profiling information to optimize code earlier.

An AOT cache can reduce startup and warm-up in certain workloads, yet:

- **It does not mean every method is fully compiled to machine code ahead of startup.** The runtime JIT still optimizes based on actual execution behavior.
- The training run must represent production; caches carry compatibility constraints across application, JDK build, OS, and CPU.
- Features/flags and effectiveness vary by JDK version; do not apply modern AOT options to Java 17 if the runtime does not support them.
- Always benchmark **the exact same application build under identical conditions** with and without the cache; test both cold start and steady state.

The focus of this topic remains **tiered JIT**: AOT is a helpful complement when the goal is cutting initialization/profile-gathering overhead, not a default “replacement” for C1/C2.

## 14. Designing an Experiment Good Enough to Make Decisions

Suppose you operate a Java API that frequently scales from 0 to 4 instances. Your goal is “requests in the first 60 seconds do not exceed 300 ms p95, while throughput after 10 minutes remains high.”

Evaluation approach:

1. **Establish a baseline:** identical JDK, container image, CPU quota, heap, application, and workload.
2. **Define cold:** start a fresh process, measure readiness from the HTTP probe and the first request after readiness.
3. **Define warm:** run a workload with realistic mix of routes, payloads, connection pools, caches, and object types.
4. **Define steady:** pick a measurement window after metrics have largely stabilized; document warm-up duration rather than assuming one fixed number across releases.
5. **Record multiple dimensions:** startup p50/p95; request p50/p95/p99 over the first 1–2 minutes; steady throughput/latency; CPU and RSS; GC and compiler activity.
6. **Change one factor at a time:** e.g., default tiered vs. C1-only configuration, or with/without AOT cache on a supporting JDK.
7. **Repeat across multiple independent processes/forks:** separate OS/host variance from JIT effects; explicitly define cold-cache conditions.
8. **Decide against SLAs:** prefer configurations meeting both startup and steady-state targets, accepting data-backed trade-offs.

The table below is **only a template for recording your measurements**, not pre-measured Java figures:

| Option | Time to readiness | First-minute p95 | Steady p95 | Steady throughput | CPU / RSS |
| --- | --- | --- | --- | --- | --- |
| Default tiered | Measure | Measure | Measure | Measure | Measure |
| TieredStopAtLevel=1 | Measure | Measure | Measure | Measure | Measure |
| AOT cache (if JVM supports it) | Measure | Measure | Measure | Measure | Measure |

Do not optimize a single metric. A configuration that cuts time to readiness by 20% at the expense of 30% lower all-day throughput may not suit a long-lived service; for a job running only a few seconds, the priority order may reverse. These percentages are **hypothetical examples**, not performance guarantees.

## 15. Common Misconceptions and Measurement Mistakes

1. **“Startup time is warm-up time.”** Startup runs until readiness, whereas warm-up runs until relatively stable performance; the two intervals may overlap, but they are not identical.
2. **“Promoting to C2 is guaranteed faster than any C1 code.”** C2 usually has deeper optimization opportunities, though actual outcomes depend on workload, compiler assumptions, code size, and CPU.
3. **“All methods progress sequentially through levels 0, 1, 2, 3, 4.”** HotSpot policy chooses paths based on load and hotness; levels can be skipped.
4. **“You just need to call a method 10,000 times for the app to be warm.”** One method does not represent the entire service; thresholds are not immutable constants.
5. **“Early batches being slower/faster is solely due to tiered compilation.”** Class initialization, OS page cache, GC, frequency scaling, and scheduling are also involved.
6. **“Disabling tiered means disabling JIT.”** `-XX:-TieredCompilation` differs from `-Xint`.
7. **“Running with `-XX:+PrintCompilation` makes a more accurate benchmark.”** Logging can alter timing; use it for observation, not as a substitute for clean measurements.
8. **“JMH measures service startup.”** JMH typically runs microbenchmarks with warm-up; service startup requires a process/request-level harness.
9. **“A single run's nanosecond timing is enough to conclude.”** JIT, GC, OS, and CPU introduce variance; multiple forks/runs and statistics are required.
10. **“Steady state means code will never deoptimize.”** Workload shifts or invalidated assumptions can force the JVM to deopt/recompile.
11. **“Less compilation is always better.”** Lower JIT cost can come at the expense of high throughput from optimized code.
12. **“Every JVM has C1/C2, tiers 0–4, and the same flags.”** This is the HotSpot model; other runtimes can have different mechanisms and capabilities.
13. **“Modern AOT flags can be copied straight to Java 17.”** Check the version: newer AOT cache features belong to later JDKs.
14. **“High CPU during warm-up proves the app has bad logic.”** Compiler threads can legitimately consume CPU; separate JIT CPU from application CPU.

## 16. Practical Application Checklist

- [ ] Clearly identify whether the requirement is **startup/readiness**, **first-request latency**, **warm-up**, or **steady-state throughput**.
- [ ] Record JDK/vendor/build, JVM flags, heap, code cache, CPU quota, OS, and workload.
- [ ] Understand that C1 gives early native code and C2 uses profiles for deeper optimization; do not assume every method reaches level 4.
- [ ] Measure startup with fresh processes and real readiness; measure steady state once sufficiently stabilized.
- [ ] When investigating the JIT, use `PrintCompilation`/JFR, keeping profiling runs separate from high-precision benchmark runs.
- [ ] Use JMH with warm-up, measurement, and independent forks for microbenchmarks.
- [ ] Inspect deoptimization, GC, caches, class loading, CPU throttling, and traffic mix before blaming the JIT.
- [ ] Tune `TieredStopAtLevel`, `TieredCompilation`, or code cache only after measurements prove a benefit.
- [ ] On newer JDKs supporting AOT caches, test with representative training runs and verify compatibility.
- [ ] Evaluate **both initial speed and long-term operational cost** before choosing a configuration.

## 17. Self-Check Questions

1. Why doesn't HotSpot immediately use the deeply optimizing compiler for all bytecode at startup?
2. How does C1 help startup and the profile-collection phase, and how does C2 help long-term performance?
3. Why are `-Xint` and `-XX:-TieredCompilation` two different experimental controls?
4. Why can an un-warmed benchmark mistakenly measure interpreter/C1 speed as “steady-state Java performance”?
5. Under what circumstances can an already-optimized method still deoptimize and need recompilation?
6. Why must first-request p95, throughput after 10 minutes, and process initialization time be measured separately?
7. How can you tell whether an application is slow due to class loading/caching or database calls rather than the JIT?
8. When can modern AOT caches complement tiered compilation?

## Current References

- [Oracle Java SE 27 — Java HotSpot VM Performance Enhancements](https://docs.oracle.com/en/java/javase/27/vm/java-hotspot-virtual-machine-performance-enhancements.html): Tiered Compilation, the relationship between C1/C2, and startup/peak performance goals.
- [Oracle Java SE 27 — `java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:-TieredCompilation`, `-Xint`, `-XX:+PrintCompilation`, code cache, AOT, and JFR flags.
- [Microsoft for Java Developers — How Tiered Compilation Works in OpenJDK](https://devblogs.microsoft.com/java/how-tiered-compilation-works-in-openjdk/): explains levels 0–4 and compiler promotion policy.
- [OpenJDK — JMH project](https://github.com/openjdk/jmh): harness using warm-up, measurement, and JVM forks.
- [Inside Java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/): JEP 515 AOT method profiling and the startup/warm-up relationship.
- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache for startup optimization.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): using training-run profiles to shorten warm-up on supporting JDKs.
