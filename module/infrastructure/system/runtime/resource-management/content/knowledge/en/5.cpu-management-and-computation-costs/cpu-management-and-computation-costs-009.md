# Warm-Up, JIT Compilation, and Their Impact on CPU Measurements

## 1. Why Do JVM CPU Measurements Change Over Time?

A Java program rarely runs with the exact same machine code from its very first invocation. The JVM may start by interpreting bytecode, collecting profiling data on runtime behavior, and then compiling frequently executed paths into optimized machine code. This process is known as **Just-In-Time compilation (JIT)**.

Consequently, the exact same operation can consume different amounts of CPU and time across startup, warm-up, and steady-state phases. Measuring immediately after process launch captures class loading, initialization, interpretation, profile collection, and JIT compilation costs. Measuring only after a long warm-up can obscure cold-start costs that real users actually experience.

Within CPU and computation cost management in `RUNTIME_RESOURCE_MANAGEMENT`, clearly separate measurement goals:

- **Cold-start:** cost from process launch until the application is ready to serve.
- **Warm-up:** phase bringing the runtime and workload to a state representative of normal operation.
- **Steady-state:** state after hot execution paths have relatively stabilized.
- **Warm-up cost:** CPU and time spent by the application reaching steady state.
- **Steady-state cost:** CPU, throughput, and latency once the system runs steadily.

No fixed warm-up duration fits every application. Required time depends on workload, data, thread count, JVM, hardware, CPU quota, and deployment setup.

## 2. How Does the JVM Execute Bytecode and Perform JIT Compilation?

Java source compiles to bytecode inside class files. The JVM loads and executes bytecode; the JIT compiles hot segments into machine code tailored to the active platform.

```mermaid
flowchart TD
    A[Java source] --> B[Bytecode in class files]
    B --> C[Class loading, linking, and initialization]
    C --> D[Interpreter executes bytecode]
    D --> E[Collect profile and hotness]
    E --> F{Code hot enough?}
    F -->|Not yet| D
    F -->|Yes| G[JIT compiler emits machine code]
    G --> H[Execute compiled code]
    H --> I{Optimization assumptions still valid?}
    I -->|Yes| H
    I -->|No| J[Deoptimize and fall back to appropriate execution tier]
    J --> D
```

### 2.1. Interpreter

The interpreter executes bytecode without pre-compiling the whole program into native code. This lets the JVM start quickly and gather runtime behavior statistics. However, for heavily invoked code, interpretation typically burns more CPU than optimized machine code.

A measurement spanning only a handful of calls mostly measures interpretation and initialization. That fails to reflect steady state if production keeps processes long-lived and the JIT optimizes hot paths.

### 2.2. JIT Compiler and Tiered Compilation

The JIT compiler analyzes frequently run methods or loops and compiles them to native code. Optimizations can include inlining, redundant check elimination when proven safe, constant folding, escape analysis, scalar replacement, and branch optimizations.

HotSpot commonly uses tiered compilation: code can progress through the interpreter and C1 compilation tiers before deeper C2 optimization. Specific tiers, hotness thresholds, and compilation policies are implementation details that vary across JVM versions and flags; they are not universal contracts across all JVMs.

JIT compilation can run on background compiler threads. Thus, while the application serves requests, compiler threads also consume CPU. Whenever traffic shifts or new code paths turn hot, compilation activity can spike again.

### 2.3. Profile-Guided Optimization

The JIT collects profile data such as:

- Which methods or branches execute most frequently.
- Actual runtime object types observed at virtual call sites.
- Which conditional branches are typically taken.
- High-frequency loops.
- Type, branch, or call-path assumptions enabling faster machine code.

Profiles represent only observed workloads. If warm-up exercises only one data shape or branch, the JIT optimizes for that shape. When production sends different object types or branches, performance can shift.

### 2.4. Deoptimization and Recompilation

The JIT emits machine code based on observed assumptions, such as a call site seeing only a single object type. When an assumption breaks, the JVM can deoptimize: exit optimized code, reconstruct valid execution state, and continue at another tier. After gathering updated profiles, the JVM may recompile.

Deoptimization is normal, correct runtime behavior—not automatically a bug. However, constantly shifting workloads can induce compilation, deoptimization, and recompilation overhead during live serving. Benchmarks running only static inputs may miss this effect.

## 3. What Costs Are Included in Warm-Up?

Warm-up is more than "calling a method a few times." In a live application, many activities occur concurrently:

| Activity | Potential Costs | Measurement Impact |
|---|---|---|
| Class loading | Reading classes, building metadata, loading dependencies | Startup CPU, I/O, and delay |
| Verification, linking, and initialization | Checking bytecode, resolving symbols, running static initializers | Cost concentrated on first use |
| Interpreter | Executing bytecode before compilation | Higher initial CPU and latency |
| Profile collection | Recording invocation counts, types, and branches | Early-stage overhead |
| JIT compilation | Compiler threads analyzing and generating native code | Consumes CPU and code cache |
| Cache warm-up | Populating app caches, CPU caches, or OS page caches | Early latency differs from steady state |
| Connection/pool initialization | Creating connections, preparing statements, or starting workers | Resource cost and first-call latency |
| Garbage collection | Reclaiming objects allocated during warm-up | Can skew timing and CPU |

Some costs stem from the JVM, others from the application or environment. When reporting results, state explicitly whether the benchmark includes class loading, connection setup, cache population, and GC.

## 4. Why Does Warm-Up Affect CPU Measurements?

### 4.1. Measuring Too Early Captures Interpretation and Compilation

During initial iterations, methods may still run interpreted. As methods turn hot, the JVM triggers compilation. CPU simultaneously runs the workload and compiler threads. Treating this interval as steady-state cost overstates steady-state usage.

### 4.2. Measuring During Active JIT Creates Variance

Some iterations coincide with compilation, deoptimization, or profile shifts. Latency on those iterations can spike even with unchanged business logic. Averaging just a few runs is insufficient to draw conclusions.

### 4.3. Caches and Data Also Shift During Warm-Up

Initial calls may read from storage or populate caches; subsequent calls read from memory. Without controlling data state, benchmarks misattribute cache or I/O differences to the JIT.

### 4.4. Warm-Up Can Mutate Business State

Warm-up warms caches, increments counters, writes records, drains queues, or opens connections. If warm-up and measurement share mutable state, benchmarks measure an altered system. Reset or isolate state when iterations must start from equivalent conditions.

## 5. Distinguishing CPU Time and Elapsed Time

To understand warm-up, never measure only one kind of time.

- **Elapsed time (wall-clock time):** time elapsed from start to finish. Includes CPU execution, I/O waits, lock waits, scheduler delays, and other waits.
- **CPU time:** CPU execution time actually granted to a thread or process. Excludes time spent blocked or waiting for CPU.
- **Throughput:** operations completed per unit time.
- **Latency:** time taken by one operation from start to finish, usually inspected at p50, p95, and p99.

For example, a request with 100 ms elapsed time might consume only 12 ms of CPU. The remainder may be database, lock, or network waits. Optimizing CPU algorithms can shrink those 12 ms without eliminating the 88 ms wait.

### 5.1. Per-Thread CPU Time with ThreadMXBean

`ThreadMXBean` reports CPU time for the current thread on supporting JVMs:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class CpuTimeExample {
    public static long currentThreadCpuTime() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        if (!bean.isThreadCpuTimeSupported()) {
            throw new UnsupportedOperationException(
                "Thread CPU time is not supported");
        }
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }
        return bean.getCurrentThreadCpuTime(); // nanoseconds
    }
}
```

Read CPU time before and after a block to compute thread CPU usage. Note that enabling or polling this metric can carry overhead; permission to enable thread CPU time also depends on the JVM and environment. Check support before using.

### 5.2. Process CPU Time

Some JVMs provide the `com.sun.management.OperatingSystemMXBean` extension with `getProcessCpuTime()`. This API is not part of the core portable subset across every JVM implementation, so check bean type and return values. When supported, process CPU time deltas capture total CPU used across application, compiler, GC, and runtime threads during the interval.

### 5.3. Interpretation Formulas

For a measurement interval with elapsed time \(T_e\) and process CPU time \(T_c\):

\[
CPU_{cores} = \frac{T_c}{T_e}
\]

This represents average cores utilized over the window. For instance, 2 CPU seconds in 1 elapsed second equals an average of roughly 2 cores in use.

Expressed as a percentage of effective cores \(N\):

\[
CPU_{utilization} = \frac{T_c}{T_e \times N} \times 100\%
\]

Effective core count must reflect actual process/container limits, not host physical cores by default. With container quotas, processes can get throttled even when host CPUs sit idle.

CPU time per completed operation can be estimated as:

\[
CPU_{per\ operation} = \frac{\Delta T_c}{completed\ operations}
\]

When measured process-wide, this includes CPU spent on JIT, GC, background tasks, and runtime. It reflects the total CPU cost generated by the application during the interval, not strictly the isolated CPU time of the benchmarked method alone.

## 6. Designing Meaningful Warm-Ups

Warm-up must represent the workload under study. A sound workflow:

1. **Define the goal:** measure cold-start, warm-up cost, or steady-state CPU/throughput/latency.
2. **Select a representative workload:** match inputs, type distributions, branches, and concurrency to real operation.
3. **Initialize the runtime:** instantiate required objects, classes, and dependencies matching your measurement scope.
4. **Run warm-up:** repeat the workload long enough to observe stabilization trends rather than picking an arbitrary iteration count.
5. **Watch JIT state:** monitor compilation activity and CPU variance to confirm primary compilation has passed.
6. **Measure multiple iterations:** collect measurement data only after warm-up satisfies defined criteria.
7. **Repeat in fresh processes/forks:** check variance across independent JVM launches.

### 6.1. Criteria for Relative Stability

Do not declare warm-up complete merely after hitting a fixed loop count. Observe whether:

- Adjacent iterations show no large upward/downward trend in throughput or latency.
- CPU time per operation stays within an acceptable variance band.
- JIT compilation activity tapers off after hot paths compile.
- Caches and connection pools reach representative state.
- GC stops causing large pauses that skew samples.
- Critical paths and representative input shapes have executed.

Stability is relative to workload and SLOs, not a promise that the JVM will never compile or deoptimize again. When inputs shift, load rises, or new code paths trigger, the runtime continues adapting.

### 6.2. Warm-Up Must Cover Realistic Execution Paths

If production handles diverse requests, warming up a method with one input type produces a skewed profile. For instance, a call site normally sees multiple interface implementations while the benchmark passes only one. The JIT may aggressively apply monomorphic optimizations; when production sends multiple types, performance and compilation behavior can differ.

Include representative branches, data types, payload sizes, and concurrency in warm-up workloads. Avoid warming up on tiny or overly uniform data yielding near-100% cache hits if production distributions differ.

## 7. Using JMH for JVM Microbenchmarks

JMH (Java Microbenchmark Harness) is built for JVM microbenchmarking. It manages forks, warm-up, measurement iterations, and JIT optimization pitfalls that hand-rolled loops often miss.

Example:

```java
import java.util.Arrays;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
public class HashBenchmark {
    private byte[] input;

    @Setup
    public void setup() {
        input = new byte[4096];
        for (int i = 0; i < input.length; i++) {
            input[i] = (byte) (i * 31);
        }
    }

    @Benchmark
    public int hashBytes() {
        return Arrays.hashCode(input);
    }
}
```

In this example:

- `@State(Scope.Thread)` provides isolated state per benchmark thread.
- `@Setup` prepares input outside the measured benchmark method.
- `@Warmup` configures warm-up iterations and duration.
- `@Measurement` configures measured result iterations.
- `@Fork(3)` runs multiple independent JVM forks to reduce artifacts from a single launch's runtime state.
- Returning the value lets the harness consume it, preventing the compiler from eliminating the calculation as dead code.

Values like 5 iterations, 1 second, and 3 forks are purely illustrative. Adjust based on workload duration, stability, and benchmark time budget. JMH offers modes such as throughput, average time, and sample time; choose the mode matching your question.

Standard JMH scores represent throughput or wall-clock time per mode; do not label that `Score` as CPU time. If you need CPU time/op, collect thread/process CPU time over the same scope, divide by completed operations, and note explicitly whether compiler, GC, or background threads are included.

### 7.1. Avoid Hand-Rolled Loop Benchmarks

Timing a big loop with `System.nanoTime()` produces misleading numbers because:

- The JIT can optimize away or eliminate computations lacking observable side effects.
- Constant folding can replace computations with known constants.
- Loop unrolling or hoisting can alter actual executed work.
- Measurement and loop overhead can dominate tiny operations.
- Back-to-back runs share profiles, code caches, and heap state.
- Benchmarks can accidentally time allocation or setup instead of the target operation.

Do not wrap an internal loop inside a benchmark method merely to "stretch measurement time" when the harness already controls iterations. Use JMH and read scores per mode instead of inferring per-call cost from raw loops.

### 7.2. Dead Code Elimination and Blackhole

If computed results go unused, the JIT can eliminate the work. Return results from the benchmark method or pass intermediate values to `Blackhole`:

```java
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void calculate(Blackhole blackhole) {
    int first = computeFirst();
    long second = computeSecond();
    blackhole.consume(first);
    blackhole.consume(second);
}
```

Do not mechanically slap `volatile` on fields to block optimizations. `volatile` alters memory semantics and adds overhead absent in production. Ensure benchmarks reflect how results are actually consumed.

### 7.3. State and Setup Must Match Goals

`@Setup(Level.Trial)` prepares state for the whole trial; `@Setup(Level.Iteration)` runs before each iteration; `@Setup(Level.Invocation)` runs before every invocation. Choose carefully because invocation-level setup adds substantial overhead and alters cache or GC behavior.

If production includes object creation, input parsing, or client initialization, do not omit those costs silently. Run separate benchmarks for setup and operation to isolate each component.

## 8. Factors That Skew CPU Measurements

| Factor | Why It Introduces Noise | How to Control |
|---|---|---|
| JIT compilation | Compiler threads burn CPU and code paths shift | Separate warm-up from measurement; observe compilation |
| Deoptimization | Exits optimized code when assumptions fail | Use representative inputs; monitor profiles and variance |
| GC | Reclaims objects created during benchmarks | Track GC, allocation rate, and heap; keep workloads equal |
| Class loading/initialization | First class usage adds extra overhead | Define explicitly whether cold paths are in scope |
| CPU frequency/turbo | Clocks vary with thermals and load | Repeat runs; document hardware and run conditions |
| CPU contention | Other processes compete for cores | Run in low-noise environments; log CPU usage |
| Container throttling | Cgroup quotas cap CPU time | Monitor quota and throttling metrics |
| Cache/page cache | Prior runs leave data warm in memory | Normalize datasets and separate cold/warm caches |
| Background tasks | GC, JIT, schedulers, or telemetry use CPU | Observe whole process and threads |
| Instrumentation | Profilers, agents, or logging add overhead | Measure tool overhead and match configs when comparing |

Reliable benchmarks hold environment, JVM flags, JDK version, workload, and data comparable. Changing multiple factors at once obscures which change drove the difference.

## 9. Observing JIT Compilation and Runtime Activity

Use Java Flight Recorder (JFR) to inspect compilation, CPU, thread, allocation, and GC events. JFR helps determine how much JIT activity occurs during warm-up, how much CPU compiler threads consume, and when variance spikes.

Additional diagnostic options:

- `-XX:+PrintCompilation` prints compilation activity on some HotSpot JVMs; this is an implementation-dependent diagnostic flag that can produce verbose output.
- JFR compilation events correlate compile timestamps with latency and CPU.
- GC logs expose pauses or allocation pressure overlapping iterations.
- Thread dumps spot blocked or waiting threads; they do not replace CPU profiles.
- Sampling profilers pinpoint CPU-consuming methods during warm-up or steady state.

Avoid enabling every diagnostic tool simultaneously during official runs unless tool overhead is measured. Use a diagnostic run to understand runtime behavior, then a cleaner run for comparative numbers.

## 10. Warm-Up in Containers and CPU-Constrained Environments

In containers, the JVM can detect available CPUs from cgroups and runtime configs, though behavior depends on JDK version, container support, and flags. `Runtime.getRuntime().availableProcessors()` must not be treated as a full measure of quota and actual CPU capacity.

In low-quota containers, JIT compiler threads, GC threads, and application threads share the same CPU budget. Warm-up can take longer because compiler threads receive less CPU time. Under throttling, elapsed time stretches while actual CPU time does not scale proportionally.

With cgroup v2, `cpu.stat` exposes fields such as `usage_usec`, `nr_periods`, `nr_throttled`, and `throttled_usec`. These help spot CPU-constrained processes/containers. Exact names and collection methods vary by OS and container runtime.

When benchmarking in containers:

- Record CPU request/limit or quota, assigned cores, and JDK version.
- Monitor CPU usage and throttling alongside throughput/latency.
- Avoid running multiple parallel benchmark forks exceeding the CPU budget if measuring one standalone process.
- Use identical quota, memory limits, and node classes when comparing builds.
- Check whether warm-up must finish inside platform startup probes/timeouts.

## 11. Cold-Start and Steady-State Are Distinct Measurement Goals

A long-running server application prioritizes steady-state throughput and CPU cost. A function or short-lived per-request process is sensitive to cold-start. Never strip warm-up from measurements if end users pay that cost.

| Goal | What to Measure | Core Question |
|---|---|---|
| Cold-start | From process start to readiness and first request | How long until ready to serve? |
| First-request latency | First request or initial batch of requests | Do initial calls incur extra class loading, init, or JIT? |
| Warm-up cost | CPU time and elapsed time during warm-up | How many resources are needed to reach target state? |
| Steady-state | Throughput, CPU/op, p95/p99 post-warm-up | What is the cost at stable operation? |
| Recovery/re-warm | Post-deploy, scale-out, or workload shift | How fast does the system re-stabilize? |

If applications frequently scale from zero or stay short-lived, total warm-up cost can dominate. Evaluate startup optimizations, Class Data Sharing, ahead-of-time options, or native images depending on platform and trade-offs. Each technology carries distinct semantics and constraints; do not assume they eliminate all warm-up or runtime costs.

## 12. Example: Reading Benchmark Results

Suppose a benchmark measures the same calculation in one JVM fork and yields:

| Phase | Throughput | CPU time/op | p95 latency |
|---|---:|---:|---:|
| First iteration | 0.8M op/s | 1,250 ns | 1.8 µs |
| Mid warm-up | 2.1M op/s | 476 ns | 0.9 µs |
| Late warm-up | 3.0M op/s | 333 ns | 0.7 µs |
| Measurement 1 | 3.1M op/s | 323 ns | 0.68 µs |
| Measurement 2 | 3.0M op/s | 333 ns | 0.70 µs |

These illustrative numbers show throughput climbing and CPU time per operation falling as the runtime optimizes code paths. Close measurement iterations suggest relative stabilization. Yet this does not prove production representativeness unless inputs, concurrency, caches, and dependencies match.

If measurement iterations still swing widely, inspect JIT compilation, GC, CPU throttling, background tasks, input distribution, and contention before reporting a single mean.

A benchmark report should document:

- CPU model, core topology, quota, and execution environment.
- JDK vendor/version, JVM flags, and collector.
- Workload, data, concurrency, and state preparation.
- Warm-up iterations/duration, measurement iterations/duration, and fork count.
- Throughput, CPU time/op, latency percentiles, and error/rejection rates.
- GC, JIT compilation, and throttling observations if any.
- Outlier handling and cross-fork variance.

## 13. Repeatable CPU Measurement Workflow

1. **State the question:** clarify whether optimizing cold-start, warm-up, or steady state.
2. **Define the operation:** specify completed work units and code inside measurement boundaries.
3. **Choose representative workload:** data, branches, object types, concurrency, and dependencies.
4. **Standardize environment:** JDK, JVM flags, CPU quota, memory limit, node, and background processes.
5. **Run multiple independent forks:** curb artifacts from previous runs' profiles, code caches, and heap states.
6. **Warm up with criteria:** observe trends in throughput, CPU/op, latency, and compilation.
7. **Measure multiple iterations:** capture distributions, not a single average.
8. **Gather telemetry:** JFR, GC, process/thread CPU, container CPU, and throttling as needed.
9. **Validate soundness:** verify outputs are consumed, inputs are not constant-folded, and setup does not leak into or out of scope.
10. **Repeat and compare:** vary one factor at a time; report conditions alongside variance.

## 14. Common Mistakes When Measuring JVM CPU

- **Measuring the very first call and concluding:** may measure interpreter, class loading, and JIT compilation.
- **Warming up with overly simple input:** profiles fail to represent production branches and types.
- **Picking arbitrary loop counts:** warm-up may be insufficient or needlessly wasteful.
- **Looking only at elapsed time:** fails to separate CPU work from wait time.
- **Looking only at process CPU:** hides which method or thread causes cost.
- **Ignoring compiler threads and GC:** runtime CPU skews process-wide totals.
- **Hand-rolling microbenchmarks with `nanoTime()` and loops:** vulnerable to dead-code elimination, constant folding, and timing error.
- **Skipping independent forks:** earlier benchmarks warm profiles and code caches for later ones.
- **Benchmarking inside throttled containers without noting it:** results reflect quota and contention, not just code.
- **Reporting only steady state:** hides startup/warm-up costs for short-lived workloads.
- **Comparing two builds across different environments:** cannot attribute differences to code when CPU, JDK, or quota shifted.

## 15. Practical Principles

- JIT shifts performance and CPU cost over time; distinguish interpretation, compilation, and steady state.
- Warm-up must mirror inputs, branches, object types, and concurrency of the target workload.
- Treat cold-start, warm-up cost, and steady state as separate measurement targets.
- Use JMH for JVM microbenchmarks; use load tests or system-level benchmarks for production-like throughput and latency.
- Measure CPU time alongside elapsed time, throughput, and latency percentiles.
- Check JIT compilation, GC, background threads, and container throttling whenever results fluctuate.
- Run multiple forks and iterations, keep environments consistent, and document configs and data.
- Never omit warm-up costs from reports when end users bear them.

Warm-up and JIT compilation are integral to JVM runtime behavior. Understanding them prevents mistaking startup overhead for steady-state processing cost, guides meaningful benchmarks, and supports accurate CPU budgeting across both scale-out events and sustained operation.
