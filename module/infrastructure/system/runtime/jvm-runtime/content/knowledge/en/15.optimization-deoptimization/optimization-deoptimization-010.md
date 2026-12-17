# Interpreting Measurement Results Without Inferring Directly from Source Shape

Two Java snippets with very different appearances can deliver nearly identical performance after JIT optimization. Conversely, two snippets that look almost the same can run very differently when input data, receiver types, concurrency levels, or runtime state change. Consequently, you cannot conclude whether code is fast or slow simply by counting lines, loops, method calls, or checking whether collections, lambdas, or streams are used.

When analyzing JVM performance, work from **observed behavior** to **runtime evidence**, and only then explain it using execution mechanisms. Evidence sources can include latency, throughput, CPU profiles, allocation profiles, GC logs, JFR, compilation logs, and properly designed benchmarks. Bytecode and machine code help explain what happened, yet they too must be interpreted within the right workload and JVM state.

This lesson presents an evidence-based approach to reading measurement results: separating hypotheses from conclusions, avoiding benchmark traps, understanding JIT and deoptimization effects, picking tools by question, and verifying changes through repeatable experiments.

## 1. Source-code shape is not a runtime cost model

Source code describes intent and logical structure. Runtime cost also depends on the compiler, JVM, data, CPU, memory, GC, thread scheduling, and deployment environment.

For example, an explicit loop:

~~~java
long total = 0;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
~~~

and an API call:

~~~java
long total = Arrays.stream(values).asLongStream().sum();
~~~

may have different costs in cold execution versus steady state. The JIT may inline certain methods, eliminate abstractions, or optimize loops; yet you should not assume every stream optimizes into the exact same machine code as an explicit loop. Outcomes must be measured on the target JDK and workload.

Common hasty inferences:

| Source observation | Hasty inference | Proper evaluation |
|---|---|---|
| Many method calls | Definitely high call overhead | The JIT may inline the methods |
| Creating objects with `new` | Definitely causes heap allocation | Escape analysis/scalar replacement may eliminate allocations |
| Using lambdas | Definitely allocates an object every time | Lambdas may be reused or optimized; measure actual allocations |
| Using streams | Always slower than loops | Depends on pipeline, data, JIT, and parallelism |
| Has `synchronized` | Always causes lock contention | The lock may be uncontended or optimized away |
| Has `if` branches | Branches always slow execution | CPU predicts branches; profiles and data distribution decide |
| Uses convenience collections | Definitely allocates heavily | Inspect implementation, escape, and call path |
| Shorter code | Definitely faster | Source length does not indicate instruction count or cache misses |

Principle: **source code generates hypotheses; runtime measurements test hypotheses**.

## 2. Distinguishing measurement questions

Before running a profiler or benchmark, define the exact question. "Measure performance" is too broad to pick a metric.

| Question | Suitable metric or evidence |
|---|---|
| How long does an operation take? | Latency, typically with p50/p95/p99 |
| How much work does the system process? | Throughput, e.g. requests/s or operations/s |
| Where is the CPU spending time? | CPU profile, execution samples, flame graph |
| Which methods allocate many objects? | Allocation profile, JFR allocation events |
| Which objects are alive and what retains them? | Heap dump, dominator tree, Path to GC Roots |
| How does GC affect pauses and CPU? | GC logs, JFR GC events |
| What are threads waiting on? | Thread dump, JFR monitor/park events |
| Which methods did the JIT compile? | Compilation log, JFR compilation events |
| Did a change genuinely improve things? | A/B benchmark or load test with baseline and repetitions |

Do not use one metric to answer a different question. For instance, a CPU profile shows where CPU is consumed, not directly which objects retain heap space. A heap histogram shows which classes have many instances, not which method allocated them.

## 3. From hypothesis to conclusion

A sound measurement starts with a testable hypothesis:

> "Creating intermediate strings on the request-processing path increases the allocation rate and triggers frequent young GCs."

This hypothesis can be tested by:

1. Measuring allocation bytes/s in a representative workload.
2. Using JFR or an allocation profiler to identify classes and call paths creating objects.
3. Checking GC logs to see collection frequency and pauses.
4. Changing only string creation.
5. Re-running the same workload and comparing allocations, GC, latency, and throughput.

If allocations drop while latency stays unchanged, the result is still valuable: allocation may not be the current bottleneck. If latency improves while CPU rises sharply, evaluate the trade-off rather than looking at a single number.

### 3.1. Distinguishing three levels of statements

- **Observation:** "p95 dropped from 42 ms to 35 ms in this run."
- **Explanation:** "The CPU profile shows time in the parser decreased, matching the change."
- **Conditional conclusion:** "Under the tested workload, JDK, and environment, the change lowered p95 across repeated runs; further validation under production load is needed."

Do not jump from an isolated observation to a causal conclusion. Two events occurring together do not prove one caused the other.

## 4. The JIT changes executed code relative to source

HotSpot typically begins executing bytecode via the interpreter, collects profiling data, and compiles hot methods through tiers. Machine code can differ significantly from how source was written.

Common optimizations:

- **Inlining:** inserting the called method body into the caller.
- **Constant folding:** precomputing expressions with constant values.
- **Dead code elimination:** removing computations that do not affect observable outcomes.
- **Loop optimizations:** transforming loops, removing redundant checks, or hoisting expressions.
- **Escape analysis:** analyzing whether objects escape the observable scope.
- **Scalar replacement:** replacing non-escaping objects with individual field values when conditions allow.
- **Register allocation:** holding values in CPU registers.
- **Devirtualization:** using profiles and guards to optimize polymorphic calls.

~~~mermaid
flowchart TD
    A["Java source"] --> B["Compiler produces bytecode"]
    B --> C["Interpreter and profiling"]
    C --> D["JIT optimizes using runtime data"]
    D --> E["Machine code"]
    E --> F["CPU execution"]
    F --> G{"Profile assumptions still valid?"}
    G -- "Yes" --> F
    G -- "No" --> H["Guard failure / deoptimization"]
    H --> C
~~~

The diagram illustrates the adaptive cycle. Exact details depend on the JVM implementation and JDK version.

### 4.1. Method calls can disappear from the execution path

~~~java
static int square(int value) {
    return value * value;
}

static int calculate(int input) {
    return square(input) + 1;
}
~~~

The JIT can inline `square` into `calculate`. Then the number of method calls in source no longer corresponds to call instructions executed in machine code. A profiler may display inlined stack frames or attribute time to methods via compiler metadata.

Do not conclude method-call overhead is the bottleneck just because source has many calls. Inspect compilation/inlining logs or profiles supporting inline frames.

### 4.2. Object allocations can be eliminated

~~~java
class Point {
    int x;
    int y;
}

static int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

If the JIT proves the object does not escape and no observable behavior requires it to exist as a separate object, the compiler can scalar-replace it. Do not count `new Point()` in source and conclude a heap allocation definitely occurs.

Conversely, if the object is returned, stored in a long-lived field, passed along an unanalyzable path, or crosses a native boundary, allocation may still be required.

## 5. Deoptimization and changing profiles

The JIT frequently optimizes using profile-based assumptions. For example, a call site initially receives only receivers of `FastParser`; the compiler can inline that implementation and insert a type-checking guard.

If the workload later passes `StrictParser`, the old assumption may cease to hold. The JVM can deoptimize the frame, resume in the interpreter or a lower tier, gather a new profile, and recompile.

Measurement implications:

- A method can be compiled multiple times across different tiers.
- Compiled code can become `not entrant` or be replaced.
- Performance can fluctuate as profiles shift.
- Warming up with a single data type may not represent production.

If a benchmark uses only a fixed input, the JIT can optimize very aggressively for that input. Fast results do not necessarily carry over to diverse data.

## 6. Common traps in microbenchmarks

### 6.1. Dead code elimination

If a computation's result is unused, the compiler can eliminate the entire computation.

~~~java
@Benchmark
public void wrongBenchmark() {
    calculate(100);
}
~~~

If `calculate` has no observable side effects, the benchmark risks measuring less work than intended. With JMH, return the result or consume it via `Blackhole` so the outcome is observed:

~~~java
@Benchmark
public int benchmark() {
    return calculate(input);
}
~~~

### 6.2. Constant folding and constant propagation

A benchmark always calling:

~~~java
int result = calculate(10);
~~~

can allow the compiler to precompute or optimize based on constants. That may be valid if production always passes `10`, but misrepresents workloads with varying inputs.

Supply inputs from benchmark state or parameters. Do not put a random number generator inside the measured method unless measuring random generation is the goal; it adds cost and noise.

### 6.3. Loop hoisting and wrong loop measurements

Timing a large loop can let the JIT hoist invariant computations out of the loop, unroll the loop, or eliminate unobserved work. The result is not necessarily the cost of one method invocation as the benchmark author assumed.

If measuring per-operation latency, use a dedicated harness and structure the benchmark around one clear operation. If measuring batch throughput, define batch size and report consistent units.

### 6.4. Insufficient or unrepresentative warm-up

Measuring from the very first request mixes class loading, initialization, interpreter execution, JIT compilation, cache misses, and connection setup. That can be a cold-start measurement, not a steady-state benchmark.

Conversely, an overly monotonous warm-up can create a profile unlike production. Choose representative payloads, receiver types, branches, and sizes.

### 6.5. Not forking processes

Running multiple variants in the same JVM can let compiled code, profiles, heap state, caches, and class loading from earlier variants bias later ones. JMH uses forks to spawn independent JVM processes; this is a key reason not to roll an ad-hoc harness.

### 6.6. Measuring with an unsuitable clock

To measure elapsed time in Java, normally use `System.nanoTime()`, not `System.currentTimeMillis()` for short durations. However, API resolution does not guarantee nanosecond accuracy; scheduling, timers, and overhead still affect readings.

## 7. Using JMH purposefully

JMH is a microbenchmark framework for the JVM. It handles warm-up, measurement iterations, forking, state, and result consumption to reduce common biases.

Example:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {
    @Param({"small", "medium", "large"})
    public String size;

    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = TestData.forSize(size);
    }

    @Benchmark
    public Object parse() {
        return Parser.parse(input);
    }
}
~~~

Explanation:

- `@State(Scope.Thread)` provides dedicated state per benchmark thread.
- `@Param` runs multiple input cases.
- `@Setup(Level.Trial)` prepares data outside the measured region.
- `@Warmup` defines warm-up iterations.
- `@Measurement` defines measurement iterations.
- `@Fork(3)` runs independent JVM processes.
- Returning the result avoids dead-code elimination when properly consumed.

These numbers are only examples. Choose fork and iteration counts based on warm-up duration, noise, and run cost.

### 7.1. Choosing benchmark modes

| Mode | Meaning |
|---|---|
| Throughput | Operations completed per unit time |
| AverageTime | Average time per operation |
| SampleTime | Samples operation time distribution |
| SingleShotTime | Measures a single run per iteration, useful for some cold-path problems |
| All | Runs all modes supported by JMH in the configuration |

Microbenchmarks usually do not model the full latency distribution of an HTTP service. For production tail latency, run load tests or request-level tracing.

### 7.2. Avoid benchmarking too many things at once

If a benchmark simultaneously parses JSON, allocates buffers, writes logs, and calls a mock DB, the result does not tell you which change caused the cost. Isolate benchmarks by question, then confirm with an integrated workload.

## 8. Reading benchmark results while accounting for variance

A result like "A is 3% faster than B" is not enough to conclude. You need to know:

- Number of forks and iterations.
- Result distribution across forks.
- Standard deviation or confidence interval if provided by the tool.
- CPU frequency, thermal throttling, and background load.
- JDK, JVM flags, GC, heap size, and hardware.
- Input distribution and concurrency.

Hypothetical example:

| Version | Mean | Error/variance |
|---|---:|---:|
| A | 120 ns/op | ±8 ns |
| B | 116 ns/op | ±9 ns |

A 4 ns difference is far smaller than the reported variance. Do not confidently claim B is faster when the measurement lacks the power to distinguish the two results.

For microbenchmarks, run multiple independent forks and inspect per-fork results. For services, run multiple trials under identical load, inspect percentiles, and use sufficiently long intervals.

## 9. Reading CPU profiles without confusing them with request time

CPU profiles typically sample stacks while threads are actively consuming CPU. A flame graph visualizes where CPU samples concentrate:

- Frame width represents the relative sample share within the graph's context.
- Height represents stack depth.
- A wide frame suggests heavy CPU time sampled along that path.

A CPU flame graph does not directly depict request elapsed time. A method waiting on a socket or lock can make requests very slow while consuming no CPU while waiting, so it may appear narrow or be absent from a CPU flame graph.

When latency is high yet CPU is low, check:

- Socket/file I/O waits.
- DB and downstream latency.
- Thread parking, lock contention, and queue waits.
- Thread pool starvation.
- GC pauses or safepoints.

When CPU is high, flame graphs help locate CPU-consuming methods or call paths; then inspect source and compilation to find the cause.

## 10. Reading allocation profiles and GC together

Allocation profiles answer which objects are created and which call paths create them. They do not by themselves answer which objects remain alive.

Example:

- JFR shows `byte[]` allocated heavily inside a serializer.
- GC logs show frequent young GCs.
- Post-GC heap remains stable.

This may indicate allocation churn: many temporary objects created and dying quickly.

Another case:

- Allocation rate is not high.
- Post-GC heap grows across comparable cycles.
- A heap dump shows a static map dominating many objects.

This may indicate retention or a leak. Use the dominator tree and Path to GC Roots to trace retention paths.

Do not infer a memory leak solely from an allocation profile; likewise, do not infer low allocation solely from a small heap dump.

## 11. JFR: correlating multiple kinds of evidence on the same timeline

Java Flight Recorder helps observe runtime activities in a single recording. Depending on the JDK and event settings, you can inspect:

- Execution samples and CPU load.
- Method compilation and compiler activity.
- Object allocation samples or allocation events.
- GC phases, heap summaries, and pauses.
- Thread parks, monitor contention, and I/O.
- Class loading and other runtime activities.

Capture a recording with `jcmd`:

~~~bash
jcmd <pid> JFR.start name=runtime-profile settings=profile duration=120s filename=runtime-profile.jfr
~~~

View summary:

~~~bash
jfr summary runtime-profile.jfr
~~~

Print an event group if present in the recording:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.ObjectAllocationSample runtime-profile.jfr
~~~

Event names and data presence depend on the JDK version, recording configuration, and event levels. Check event metadata before writing fixed parsing scripts.

JFR helps correlate phenomena over time. For instance, p99 rising alongside a compilation burst and high CPU load can suggest CPU contention during warm-up; p99 rising alongside socket read waits can steer investigation toward downstream services. Such correlation guides next steps without proving causation by itself.

## 12. Compilation logs: understanding JIT-processed code

On HotSpot, you can enable:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
~~~

Compilation logs help show which tiers compiled a method, whether OSR compilation occurred, and certain inlining decisions. They are helpful when hypotheses involve:

- Method call overhead.
- Methods failing to get compiled.
- Prolonged warm-up.
- Inlining not occurring as expected.
- Deoptimization or compiled code replacement.

Do not read logs as a complete record of every CPU instruction. Logs are evidence of compiler activity; understanding detailed native code requires appropriate tools and corresponding symbols/metadata.

## 13. Properly comparing source, bytecode, and machine code

Three layers provide three kinds of information:

| Layer | Answers the question | Tool |
|---|---|---|
| Source | How are logic and structure written? | Code review, profiler source view |
| Bytecode | Which JVM instructions did the Java compiler emit? | `javap -c -v` |
| JIT/native code | How did HotSpot compile and optimize the execution path? | Compilation logs, JIT disassembly tooling, symbol-aware profiler |

Example:

~~~bash
javap -c -p -classpath app.jar com.example.Parser
~~~

Bytecode reveals load/store, invoke, branch, and allocation opcodes. Yet bytecode does not show the full machine code after JIT compilation. A `new` opcode in bytecode may be eliminated; a method call may be inlined; a loop may be unrolled.

If inspecting HotSpot assembly is needed, some environments support `hsdis` or profiler tools capable of collecting JIT assembly. This depends on JVM build, architecture, and configuration; do not treat assembly from one machine as representative of every machine.

## 14. Example: streams and loops

Two ways of writing:

~~~java
static long sumLoop(int[] values) {
    long sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}

static long sumStream(int[] values) {
    return Arrays.stream(values)
            .asLongStream()
            .sum();
}
~~~

You cannot conclude streams are always slower merely because source has more method calls. Nor can you conclude the two forms always become identical after JIT compilation.

A sensible experiment:

1. Use the same array size and identical data.
2. Measure multiple input sizes, not just a single size.
3. Use JMH with warm-up and forks.
4. Return results to avoid dead-code elimination.
5. Measure throughput or time/op matching the objective.
6. Use an allocation profiler to see whether the pipeline allocates significantly.
7. Confirm with an integrated workload if this is a production code path.

If the stream incurs significant allocation or overhead on small inputs yet matches throughput on large inputs, report that exact scope instead of generalizing that "streams are slow."

## 15. Example: synchronized does not always mean contention

~~~java
class Counter {
    private int value;

    synchronized void increment() {
        value++;
    }
}
~~~

Source shows a synchronized method. Yet actual cost depends on:

- How many threads call it concurrently?
- Is there monitor contention?
- How long is the lock held?
- Can the JVM optimize the lock in that specific context?
- Do threads get parked or blocked?

If only one thread calls it, contention may not exist. If hundreds of threads call it on one instance, monitor contention can become a bottleneck.

To verify, use JFR monitor events, thread dumps, and throughput/latency across concurrency levels. Never strip synchronization solely upon seeing the `synchronized` keyword; first confirm actual cost and correctness requirements.

## 16. Example: boxing and allocation

~~~java
static long sumBoxed(List<Integer> values) {
    long sum = 0;
    for (Integer value : values) {
        sum += value;
    }
    return sum;
}
~~~

Do not conclude every read of `Integer` definitely allocates a new object. Boxing may happen elsewhere, some values may use wrapper caching rules, and the JIT can optimize certain allocations in suitable situations.

To check:

- Identify where the data is created.
- Use JFR/allocation profilers to observe actual allocations.
- Compare with primitive collections or primitive arrays if that is a viable option.
- Measure CPU, allocations, and latency together.

Replacing `List<Integer>` with `int[]` can lower object overhead while also changing APIs, flexibility, and data management. Decisions should rest on requirements and measurements.

## 17. Repeatable A/B experiments

When comparing two implementations:

1. Keep JDK, JVM flags, hardware, and GC settings identical.
2. Keep input distribution, concurrency, and data identical.
3. Run A and B in separate JVM forks or equivalently reset environments.
4. Apply warm-up under the same policy.
5. Measure long enough and repeat multiple times.
6. Record throughput, latency percentiles, CPU, allocations, GC, and error rates.
7. Compare per-run results, not only overall means.
8. Verify results are not distorted by dead-code elimination or constant inputs.

If algorithm, GC, heap size, and thread count all change simultaneously, it is very hard to tell which factor caused the difference. Change one primary factor at a time when isolating causes.

### 17.1. Baseline and environment

Record at minimum:

- JDK vendor and version.
- JVM flags, heap size, collector, and tiered compilation.
- CPU model, core count, memory, and container limits.
- OS, kernel, and container runtime.
- Application version and dependencies.
- Workload, input size, concurrency, and duration.
- Warm-up duration and measurement duration.

A benchmark can be repeatable on the same machine yet differ between a laptop and production due to CPU frequency, NUMA, container quotas, network, and storage.

## 18. Reading service load test results

Microbenchmarks do not replace load tests. For a service, measure:

- Offered and completed request rates.
- Actual throughput.
- p50/p95/p99 latency.
- Error rates and timeouts.
- Queue depth and concurrency.
- CPU, heap, allocations, GC, and thread pools.
- DB/downstream latency and connection pools.

A system can report higher throughput while error rates rise or p99 worsens. Metrics must be read together.

### 18.1. Open-loop and closed-loop load

- **Closed-loop:** clients send a new request after the previous request finishes. When the server slows down, the sending rate automatically drops.
- **Open-loop:** clients issue requests on an independent schedule regardless of prior request completion time. This exposes queueing and overload under offered load, though it must be controlled to avoid saturating the system beyond test goals.

Closed-loop testing can mask part of tail latency due to coordinated omission. When reporting, document the load model, offered rate, and how the tool accounts for delayed requests.

## 19. When measurements contradict intuition

If a change "looks faster" yet benchmarks slower, do not immediately dismiss the measurement. Check:

- Did the JIT compile the two variants at different tiers?
- Was one variant inlined or constant-folded more?
- Did input distribution or size differ?
- Did GC, compilation, or background tasks run inside the measurement window?
- Was the CPU throttled or did other processes compete for resources?
- Were results consumed as intended?
- Did allocation or cache behavior differ?
- Were there differences in locking, false sharing, or memory locality?

If measurements swing widely across runs, reduce noise and increase repetitions before explaining. You can run a profiler as well to locate bottlenecks, keeping in mind profilers also add overhead and can alter timing.

## 20. Avoid optimizing for a single metric

A change can improve one metric while degrading another:

| Change | May improve | May worsen |
|---|---|---|
| Caching more data | Latency, downstream load | Live set, eviction pressure |
| Object pooling | Certain allocations | Retention, contention, lifecycle complexity |
| Increasing concurrency | Throughput up to a point | Queueing, p99, downstream saturation |
| Increasing heap | GC frequency in some workloads | RSS, potential pauses, collection time |
| Parallel streams | Throughput on suitable workloads | Scheduling, contention, oversubscription |
| Reducing logging | CPU and allocations | Operational observability |
| Adding precomputation | Hot-path latency | Startup time, memory footprint |

Pick metrics aligned with service goals. For instance, interactive systems usually care about tail latency and error rates; batch jobs may prioritize throughput and total completion time. Do not optimize one isolated number while ignoring SLAs and operational costs.

## 21. End-to-end performance investigation workflow

### Step 1: Describe symptoms

Document which requests are slow, starting when, at what load level, and which metrics are affected. Distinguish startup, warm-up, and steady state.

### Step 2: Formulate hypotheses

Examples: CPU-bound, allocation churn, retention, lock contention, I/O wait, JIT warm-up, or downstream bottleneck.

### Step 3: Pick metrics that distinguish hypotheses

CPU profile to locate CPU hotspots; JFR allocations to find producers; heap dump to find retention; thread dump to inspect thread states; GC logs to examine pauses and live data.

### Step 4: Collect baseline

Use the same workload, configuration, and measurement duration. Record versions and JVM flags.

### Step 5: Inspect runtime evidence

Check compilation logs, profiles, GC, threads, allocations, and code cache when relevant. Cross-reference source with bytecode/machine code if needed.

### Step 6: Make small, targeted changes

Change one main factor while keeping others constant.

### Step 7: Re-measure and repeat

Run multiple times, inspect distributions and variance. Confirm improvements do not appear only on a single special input.

### Step 8: Verify on an integrated workload

Microbenchmarks isolate small costs; load tests and production telemetry confirm application-level impact.

~~~mermaid
flowchart TD
    A["Performance symptom"] --> B["Formulate hypothesis"]
    B --> C["Choose metrics and tools"]
    C --> D["Collect baseline"]
    D --> E["Analyze runtime evidence"]
    E --> F["Targeted change"]
    F --> G["Re-measure multiple times"]
    G --> H{"Results stable and meeting goals?"}
    H -- "No" --> B
    H -- "Yes" --> I["Verify with integrated workload"]
~~~

## 22. Checklist before concluding a snippet is faster

- [ ] Both variants perform the same functionality and same amount of work.
- [ ] Input distributions and data sizes are equivalent.
- [ ] JDK, JVM flags, and environment are identical.
- [ ] Appropriate warm-up and a clear measurement window are used.
- [ ] Results are not removed by dead-code elimination.
- [ ] Constant folding is not unintentionally benchmarked out of scope.
- [ ] Multiple forks/repetitions exist and variance was checked.
- [ ] Latency and throughput are distinguished.
- [ ] CPU, allocations, GC, or contention were checked where relevant.
- [ ] JIT tier, inlining, or deoptimization were verified if the hypothesis depends on the compiler.
- [ ] Integrated workload verified if the change affects production.
- [ ] Measurement limitations and scope of applicability are reported.

## 23. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Source with many method calls is definitely slow | The JIT can inline; check executed code and profiles. |
| Having `new` means a heap allocation always occurs | Escape analysis and scalar replacement can eliminate allocations. |
| Streams are always slower than loops | Depends on pipeline, input, JDK, and workload. |
| A CPU flame graph explains all latency | It primarily reflects CPU samples; I/O waits and queue waits need other metrics. |
| Allocation profiles show which objects leak | They show producers; heap dumps and GC roots find retention. |
| A single benchmark run suffices to conclude | Multiple forks/runs and variance checks are required. |
| Measuring right after startup represents steady state | That may be a cold-start/warm-up measurement. |
| The JIT always keeps a single compiled code version | Changing profiles can lead to deoptimization and recompilation. |
| Not seeing a method in compilation logs means it wasn't optimized | The method may have been inlined into its caller. |
| Mean latency suffices to evaluate a service | Percentiles, throughput, error rates, and offered load are required. |
| Higher throughput equals better user experience | p99 or error rates may worsen as queueing grows. |
| A 1–2% speedup is always a real improvement | The difference may lie within noise and measurement error. |

## Key Takeaways

Source-code shape does not directly indicate runtime cost. The JIT can inline methods, eliminate allocations, transform loops, and optimize based on profiling; when assumptions cease to hold, the JVM can deoptimize and recompile. Therefore, use source to form hypotheses, bytecode and compilation logs to understand the compiler, profilers/JFR to observe runtime behavior, and controlled benchmarks to measure impact.

A trustworthy conclusion must clearly state the workload, JDK, JVM flags, environment, metrics, repetition count, and variance. Distinguish latency from throughput, CPU time from wait time, allocation from retention, and cold start from steady state. Treat a change as an improvement only when results are repeatable, explainable by evidence, and still meet goals on integrated workloads.
