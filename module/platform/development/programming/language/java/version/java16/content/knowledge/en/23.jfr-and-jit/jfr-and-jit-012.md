# Designing Measurements with Warmup and Representative Inputs to Avoid False Conclusions

The JVM's JIT compiler needs time to observe a program before generating optimized machine code. A benchmark that is too short, uses overly simple data, or runs only once may accidentally measure the startup phase, include data preparation costs, or allow the compiler to eliminate unused computations.

To evaluate a performance change in modern Java, design measurements that match the exact question being asked: whether you are measuring cold-start or steady-state, a single method or a full request, and whether the test data resembles the real input distribution. JMH helps control warmup, measurement, forks, and inputs; JFR helps observe JVM behavior in integrated workloads.

This lesson explains how to build repeatable benchmarks, select representative inputs, avoid common JIT-induced pitfalls, and interpret results with appropriate caveats.

## 1. Why Do Java Benchmarks Easily Produce Misleading Results?

A simple timing measurement often looks like:

~~~java
long start = System.nanoTime();
runTask();
long elapsed = System.nanoTime() - start;
~~~

This approach is useful for timing an interval inside an application, but insufficient for building a reliable microbenchmark. Results can be skewed by:

- The JVM running in the interpreter or a low compilation tier when measurement starts.
- The JIT not yet having collected enough profile data to optimize the method.
- Class loading, linking, and static initialization happening inside the measured interval.
- Garbage collection or compiler threads running concurrently.
- Changes in CPU frequency, scheduler, caches, and background load.
- The compiler eliminating computations because results are unobserved.
- Overly simple test data causing the compiler to optimize for an unrepresentative case.
- Running the benchmark once, making it impossible to separate real effects from noise.

For example, timing a method over a few microseconds right after launching the JVM may reflect interpreter execution, class loading, and JIT compilation rather than the method's steady-state cost. Conversely, measuring only after warmup with identical data can create an overly favorable profile compared to production.

Before writing a benchmark, clearly define the quantity to measure and the application phase of interest.

## 2. Distinguishing Cold-Start from Steady-State

These two goals require two different measurement approaches.

| Goal | What to measure | Approach |
| --- | --- | --- |
| Cold-start | Time from process launch until the application is ready | Launch a new JVM for each measurement; measure from outside the process or via startup instrumentation |
| Warm-up | Time and execution count needed for code to reach stable behavior | Track multiple iterations and compilation profiles |
| Steady-state | Performance after the JVM has loaded classes, collected profiles, and optimized hot code | JMH with warmup, measurement, and multiple forks |
| End-to-end request | Request processing time through framework, network, and dependencies | Load tests or application-level tracing |

JMH is designed primarily for microbenchmarks and uses warmup to measure code after the startup phase. If the goal is application startup time, do not use steady-state scores from JMH as a proxy.

Cold-start can depend on classpath, module loading, dependency injection, database connections, cache initialization, and startup tasks. Measure the full process using a harness that launches fresh JVMs repeatedly and clearly defines the application's "ready" milestone.

## 3. Warmup Allows the JIT to Observe and Optimize Code

HotSpot typically executes methods initially in the interpreter and can compile them through compiler tiers. With tiered compilation, the JVM gathers execution information, compiles at an appropriate tier, and can promote hot methods to higher optimization levels.

During warmup, the JVM gets to:

- Load and initialize classes used in the workload.
- Collect call-site profiles and branch profiles.
- Compile hot methods.
- Inline eligible calls.
- Optimize based on commonly encountered data types and execution paths.
- Stabilize part of the cache and runtime state.

Warmup is not a fixed number guaranteeing all methods are optimized. If a workload has multiple code paths, warming up only one branch may not represent the remaining branches. Rare methods may not become hot enough to be compiled.

Therefore, warmup must run the same workload type and input distribution as the measurement phase. If production has multiple request types, warming up with only one request type can create an inappropriate profile.

### Choosing warmup iterations and duration

JMH lets you declare warmup via annotations:

~~~java
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
~~~

This example runs five warmup iterations of one second each. This is an illustrative setting, not an optimal value for every benchmark.

Considerations:

- Very short methods may need more iterations to accumulate enough invocations.
- Heavy methods may need longer iteration times to reduce harness impact.
- Workloads with multiple branches need warmup covering key branches.
- Benchmarks with significant allocations or GC need enough time to observe stable behavior.
- If scores still shift strongly across iterations, find the cause rather than blindly increasing warmup indefinitely.

You can inspect JMH logs and separate compilation logs when suspecting insufficient warmup. Do not assume steady state solely because a fixed number of iterations has run.

## 4. What Roles Do Measurement and Forks Play?

After warmup, JMH runs measurement iterations to collect results. You can declare:

~~~java
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
~~~

In this example, JMH measures eight one-second iterations and runs the benchmark across three separate JVM forks.

**Measurement iterations** provide multiple observations to assess variance. **Forks** launch fresh JVM processes, reducing carry-over effects from compiler state, profiles, heap, and class loading of earlier runs.

Without forks, a benchmark may be affected by benchmark methods that ran earlier in the same JVM. Forks isolate runtime state better, at the cost of increasing total benchmark time.

Guidelines:

- Use multiple forks to verify repeatability across JVMs.
- Do not cherry-pick only the fork with the best score.
- Review score, error, and variance across runs.
- If results differ widely across forks, investigate causes such as CPU noise, differing profiles, or unstable inputs.
- Do not increase iteration count to mask a poorly designed benchmark.

## 5. Inputs Must Represent the Real Workload

The JIT optimizes for what the JVM observes at runtime. If a benchmark always uses one value, one branch, or one object type, the compiler may build a profile very different from production.

Representative inputs must account for multiple characteristics:

| Characteristic | Examples to consider |
| --- | --- |
| Size | Lists of 10, 1,000, or 100,000 elements |
| Value distribution | Nearly uniform, heavily skewed, many repeated values |
| Branch ratio | 50/50, 95/5, or almost always one branch |
| Cache hit/miss ratio | Warm cache, cold cache, new keys |
| Data types | One implementation or multiple implementations |
| String length | Short, long, Unicode, and mixed data |
| Collections | Size, load factor, resize frequency |
| Validity | Valid data, missing fields, boundary and error cases |
| Concurrency | Single-threaded, multithreaded, resource contention |

If production sees 90% successful reads and 10% not-found requests, a benchmark using only successful cases will not fully represent the workload. Similarly, if a call site receives multiple implementations in production, benchmarking with only one implementation can lead the JIT to optimize for a monomorphic profile.

Inputs do not need to copy sensitive production data. You can synthesize data with matching sizes, distributions, hit/miss ratios, and structures; document how it is generated so others can reproduce the measurement.

## 6. Preparing Data Outside the Measured Region

If the question is the cost of processing an existing array, create the array in setup rather than creating it inside the benchmark method. This focuses measurement on data processing.

JMH provides setup levels such as:

- **Level.Trial:** runs once per trial, suited for preparing shared data across the trial.
- **Level.Iteration:** runs before each measurement or warmup iteration.
- **Level.Invocation:** runs before each benchmark invocation; use only when per-invocation state reset is genuinely required, as it can alter caches and increase harness overhead.

Do not move setup cost outside the measurement if the real goal is measuring the entire operation including data preparation. For instance, if production requests must parse JSON before processing, an end-to-end benchmark should include parsing. You can create two separate benchmarks: one measuring core processing, one measuring the full pipeline.

### Example generating data with a controlled distribution

The code below creates integer arrays with three different sign distributions. Data is prepared before measurement begins:

~~~java
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class BranchBenchmark {
    @Param({"1024", "65536"})
    public int size;

    @Param({"mostly-positive", "balanced", "mostly-negative"})
    public String distribution;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        SplittableRandom random = new SplittableRandom(0x5EEDL);

        int negativePercent;
        switch (distribution) {
            case "mostly-positive" -> negativePercent = 5;
            case "balanced" -> negativePercent = 50;
            case "mostly-negative" -> negativePercent = 95;
            default -> throw new IllegalArgumentException(distribution);
        }

        for (int i = 0; i < values.length; i++) {
            int magnitude = random.nextInt(1, 1001);
            boolean negative = random.nextInt(100) < negativePercent;
            values[i] = negative ? -magnitude : magnitude;
        }
    }

    @Benchmark
    public long branchBased() {
        long sum = 0;
        for (int value : values) {
            sum += value >= 0 ? value : -value;
        }
        return sum;
    }

    @Benchmark
    public long mathAbs() {
        long sum = 0;
        for (int value : values) {
            sum += Math.abs(value);
        }
        return sum;
    }
}
~~~

Both methods perform the same calculation on the same array. Input values lie between -1000 and 1000, avoiding the Integer.MIN_VALUE case where Math.abs(int) remains negative. Each result is returned for JMH to consume, preventing the entire calculation from being eliminated as dead code.

Parameters create multiple trials with different sizes and distributions. This setup checks whether results change when branch ratios or working sets shift. This is an illustrative example of benchmark design; do not assume Math.abs is always faster or slower than a conditional expression.

## 7. Avoiding Dead-Code Elimination and Constant Folding

The JIT is allowed to eliminate computations that do not affect observable results. Benchmarks must therefore ensure the work's output is consumed.

Poor example:

~~~java
@Benchmark
public void badBenchmark() {
    int result = 100 * 200;
}
~~~

The result is unused and the operands are constants. The compiler can precompute or eliminate most of the work.

A better approach is returning the result:

~~~java
@Benchmark
public int calculate() {
    return calculateFrom(input);
}
~~~

If a benchmark produces multiple intermediate results, use **Blackhole**:

~~~java
@Benchmark
public void consumeResults(Blackhole blackhole) {
    blackhole.consume(calculateFrom(inputA));
    blackhole.consume(calculateFrom(inputB));
}
~~~

JMH provides built-in protection against dead-code elimination in its harness. Prefer returning results or using Blackhole over inventing tricks like writing to static fields or printing to the console.

Constant folding is not always an error. If production truly processes a compile-time known constant, that may be the scenario to measure. But if the goal is measuring an algorithm over dynamic data, provide sufficiently varied inputs and do not let the entire result be determined from constants.

## 8. Avoiding Improper Loop Benchmarks

A common mistake is calling the measured method thousands of times inside a single benchmark invocation to "reduce overhead":

~~~java
@Benchmark
public int badLoopBenchmark() {
    int result = 0;
    for (int i = 0; i < 10000; i++) {
        result += calculate(10);
    }
    return result;
}
~~~

If every call uses the same value, the JIT can inline, merge, or optimize the entire loop in ways unlike an actual invocation. Self-looping also alters profiles and can cause the compiler to unroll the loop.

That does not mean all loops inside benchmarks are wrong. If business logic actually processes an array or collection, looping over the data is part of the operation under test, as in BranchBenchmark above.

Distinguish clearly:

- **Business loop:** iterates over full input as in the real application; keep it in the benchmark.
- **Artificial loop:** repeats the same small operation solely to amortize harness overhead; can alter compiler behavior and skew measurements.

If a method is too tiny to measure stably, benchmark a meaningful unit of work or use JMH-supported techniques rather than arbitrarily multiplying call counts.

## 9. Data Distribution Affects JIT and CPU

A branch taken 99% of the time can be handled differently by the CPU branch predictor than a 50/50 branch. A call site seeing one implementation can be optimized differently by the JIT than a polymorphic call site. An array fitting in cache can behave differently from a working set exceeding cache.

Cases requiring tailored inputs:

### Branch distribution

Compare 95/5, 50/50, and 5/95 if production exhibits different branch ratios. Do not rely solely on uniform random data when real data is heavily skewed.

### Polymorphic call sites

If production passes multiple implementations to an interface, the benchmark must also reflect the mix of implementations. Running each implementation in a separate trial can produce monomorphic profiles and fail to capture polymorphic call sites in the application.

### Cache hits/misses

When benchmarking caches, clarify whether you are measuring warm cache, cold cache, or realistic hit/miss ratios. Setup can unintentionally warm caches; overly small datasets may sit entirely inside CPU caches.

### Working set size

Test multiple input sizes to spot inflection points where data exceeds L1, L2, LLC, or increases heap pressure. Do not extrapolate results from small arrays to large-data processing.

### Error and boundary data

Parsers, validators, and mappers should include invalid inputs, long strings, nulls, or boundary values matching real workloads if those cases affect execution paths.

## 10. Choosing Scope to Simulate Concurrency Levels

JMH uses state scopes to define how state is shared:

| Scope | How shared | When appropriate |
| --- | --- | --- |
| **Scope.Thread** | Each benchmark thread gets its own state | Measuring independent algorithms, avoiding state contention |
| **Scope.Benchmark** | Benchmark threads share the same state | Measuring shared data structures or shared resources |
| **Scope.Group** | State shared among threads in the same group | Simulating reader/writer groups or distinct roles |

If production has concurrent requests accessing the same cache, a benchmark using only Scope.Thread can miss contention. Conversely, using shared state when production gives each request its own state can introduce contention that does not exist in the application.

Choose scope based on actual ownership and sharing. For concurrency benchmarks, specify thread counts and groups explicitly; do not arbitrarily increase threads and treat the result as production performance.

## 11. Running JMH and Reading Results

Once the project is configured with JMH, run the benchmark:

~~~bash
java -jar target/benchmarks.jar ".*BranchBenchmark.*"
~~~

Warmup, measurement, and fork parameters from annotations will apply. You can override them from the command line:

~~~bash
java -jar target/benchmarks.jar ".*BranchBenchmark.*" -f 3 -wi 5 -w 1s -i 8 -r 1s
~~~

To inspect allocations per operation:

~~~bash
java -jar target/benchmarks.jar ".*BranchBenchmark.*" -prof gc
~~~

The GC profiler can provide metrics like **gc.alloc.rate.norm**, typically expressed in B/op. This helps compare normalized allocation per operation in a benchmark. It does not replace analyzing allocation sites with JFR.

You can save results in JSON format for comparison and archiving:

~~~bash
java -jar target/benchmarks.jar ".*BranchBenchmark.*" -rf json -rff results.json
~~~

When reading output, pay attention to:

- **Score:** measured value according to benchmark mode and output unit.
- **Error:** error margin reported by JMH.
- **Units:** units of the score; AverageTime and Throughput are interpreted differently.
- **Parameters:** input sizes and distributions being measured.
- **Forks:** whether results are stable across independent JVMs.
- **GC profiler:** whether allocations and GC change across options.

Do not pick only the single best score row. Inspect results across all parameters, iterations, and forks, along with variance. If two options differ by less than natural noise, there is insufficient evidence to declare one faster.

## 12. Combining JMH and JFR for Their Proper Purposes

JMH and JFR complement one another:

| Tool | Role |
| --- | --- |
| JMH | Measure time, throughput, or allocations per operation in a controlled benchmark environment |
| JFR | Find relevant classes, methods, threads, GC, and events in a runtime workload |
| GC log | Observe GC cycles, pauses, and heap changes |
| Application metrics/tracing | Measure latency and throughput of real requests |

A sound workflow:

1. Use JFR or production profiles to identify the hot path to investigate.
2. Create a JMH benchmark representing that logic.
3. Prepare inputs with matching sizes and distributions.
4. Run warmup, measurement, and multiple forks.
5. Use the GC profiler when measuring allocations/op is needed.
6. If stack traces and allocation sites are needed, run JFR in a separate investigation run.
7. Re-verify changes with load tests or application metrics.

Do not enable JFR with the profile configuration by default in every JMH run and treat the result as a clean benchmark. Collecting extra events can alter overhead. Use JMH profilers for appropriate measurements and run JFR separately to understand call sites, then cross-check with integrated workloads.

## 13. Common Benchmarking Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| No warmup | Measures interpreter, class loading, or compilation | Use sufficiently long warmup iterations and a representative workload |
| Running only one fork | Results depend on one JVM's state | Run multiple independent forks |
| Constant inputs | Constant folding and unrepresentative profiles | Generate dynamic inputs with controlled distributions |
| Unused results | Dead-code elimination | Return results or use Blackhole |
| Creating data inside method without intending to measure setup | Mistakenly measures input creation cost | Prepare in Setup Level.Trial |
| Setup too frequent | Alters cache state and skews workload | Choose the right Level.Trial/Iteration/Invocation |
| Benchmarking a single branch | JIT and CPU predictors see overly favorable profiles | Use production-like distributions |
| Benchmarking one implementation when production is polymorphic | Call-site profile differs from reality | Simulate the mix of implementations at the same call site |
| Manually looping a small method thousands of times | JIT unrolls/merges and alters the unit of work | Benchmark a reasonable operation, let JMH drive iterations |
| Relying on a single score | Ignores noise and error margins | Check error, forks, iterations, and repeat |
| Using a microbenchmark to conclude service latency | Ignores network, queues, databases, and concurrency | Verify with load tests/tracing |

## 14. Measurement Design Checklist

Before trusting a benchmark, verify:

- Have you determined whether you are measuring cold-start, steady-state, or end-to-end?
- Does warmup exercise the exact code paths and input distributions to be measured?
- Are there multiple measurement iterations and independent forks?
- Do inputs match the target workload in size, skew, hit/miss ratio, and error rate?
- Is data prepared outside the measured region or included according to your goal?
- Are results returned or consumed to prevent dead-code elimination?
- Are you inadvertently benchmarking a constant or a single implementation?
- Do state scope and thread count reflect data sharing in production?
- Have you recorded the JDK, JVM flags, GC, CPU, heap, and benchmark version?
- Did you check error margins and variance across forks?
- Have you re-verified with JFR, GC logs, or load tests when needed?

## 15. Conclusion

A reliable Java benchmark requires warmup so the JIT can observe the workload, sufficiently long measurements, and multiple forks to verify repeatability. Inputs must reflect the application's sizes, distributions, branch ratios, cache hit/miss behavior, and degree of polymorphism. Data must be prepared appropriately for the measurement goal, outputs must be consumed to avoid dead-code elimination, and benchmarks should not arbitrarily multiply loops.

Use JMH to measure operations under controlled conditions, JFR to locate allocation and method hot spots, and verify with integrated workloads alongside response-time metrics. Distinguish cold-start from steady-state, document the test environment, and avoid concluding from a single score. These steps keep measurements reproducible and prevent turning a favorable benchmark score into a false assumption about production.

## References

- [OpenJDK JMH — Project and Documentation](https://openjdk.org/projects/code-tools/jmh/)
- [OpenJDK JMH Samples — Source Repository](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples)
- [JMH Sample 08 — Dead Code](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java)
- [JMH Sample 09 — Blackholes](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_09_Blackholes.java)
- [JMH Sample 12 — Forking](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java)
- [JMH Sample 13 — Run to Run](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_13_RunToRun.java)
- [JMH Sample 27 — Params](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_27_Params.java)
- [JMH Sample 35 — Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java)
- [JDK Mission Control 9 — Using JDK Flight Recorder](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
