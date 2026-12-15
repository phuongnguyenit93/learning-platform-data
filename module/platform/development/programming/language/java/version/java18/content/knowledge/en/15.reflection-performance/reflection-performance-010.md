# Warmup, Multiple JVM Forks, Eliminating Unused Results, and Constant Folding Effects

> **Scope:** This lesson belongs to the **Reflection and Performance** chapter of module `JAVA_VERSION_JAVA18`. Java 18 introduced JEP 416, reimplementing core reflection on top of method handles. Public contracts of `Method.invoke`, `Constructor.newInstance`, and `Field.get/set` remain useful on modern JDKs, yet evaluating their cost requires proper measurement. This lesson focuses on four fundamental conditions of Java microbenchmarking: **warmup**, **multiple JVM forks**, **ensuring computed results are used**, and **avoiding false conclusions from constant folding**. Examples use JMH (Java Microbenchmark Harness), without relying on internal APIs or deprecated optimizations.

## 1. Why is a nanosecond timing loop misleading?

A tempting test is running `Method.invoke` millions of times, taking `System.nanoTime()` before and after, and dividing by the iteration count:

~~~java
long started = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    method.invoke(target, 42);
}
long average = (System.nanoTime() - started) / 1_000_000L;
~~~

This code is **insufficient** to determine how many nanoseconds a reflection call costs. Reasons include:

- The JVM may still be in **class loading**, interpretation, execution profiling, or JIT compilation when the loop begins.
- Within the same process, later measurements inherit compiled code, cached data, and heap state from earlier measurements.
- If the call's result has no observable effect, the optimizer may eliminate or simplify the work. Elimination depends on call semantics and what the JIT can prove; not every reflective call disappears automatically.
- Fixed arguments like `42` can let the compiler/JIT predict values and **constant-fold** or hoist pure computations.
- Costs of `Object...` array creation, boxing/unboxing, `Method` lookup, target invocation, and result recording easily get blended together.
- GC, thread scheduling, CPU frequency scaling, background load, and JDK initialization activity can heavily skew a single run.
- Integer division at the end truncates fractional nanoseconds; short-interval measurement error can also be large relative to the operation measured.

`System.nanoTime()` is useful for measuring appropriate time intervals, yet an accurate timer **does not by itself make a valid benchmark**. You must design execution, inputs, outputs, and interpretation together.

### 1.1. Define what you are measuring first

Different questions require different measurements:

| Question | Scope to measure |
|---|---|
| How long does it take to **look up a method** from metadata? | `Class.getMethod(...)` or `getDeclaredMethod(...)` |
| How long does it take to **invoke an already-resolved method**? | `Method.invoke` with a `Method` cached before measurement |
| How long does it take to instantiate an object via reflection? | `Constructor.newInstance` with a pre-resolved constructor |
| What is the cost for a real application task? | Includes lookup/cache, type conversion, business call, and result handling along the real path |
| How does reflection compare with direct calls or `MethodHandle`? | Identical behavior, identical inputs, explicitly documenting adapter and boxing differences |

A **lookup + invoke** measurement must not be labeled as the isolated cost of `Method.invoke`. Before interpreting any number, clarify which path the benchmark measures.

## 2. Warmup: letting the JVM observe load before collecting results

The HotSpot JVM typically starts running code in interpreted mode and JIT-compiles hot paths. This design lets the JIT leverage runtime execution profiles for optimizations such as inlining, specialization, and loop transformations.

Activities that can occur when a new benchmark starts:

1. Loading, linking, and initializing relevant classes.
2. Looking up and initializing reflection metadata or method-handle adapters if needed.
3. Recording receiver types and branch frequencies along the call path.
4. Transitioning from interpreted code to compiled machine code.
5. Running GC or resizing/adapting runtime resources under load.

**Warmup** consists of intentional runs that keep these initial activities from arbitrarily contaminating **steady-state** measurements.

~~~text
JVM fork starts
         |
         v
  Initialize benchmark/state
         |
         v
  Warmup iterations         (excluded from main score)
         |  -> JIT profile / compile / cache / GC
         v
  Measurement iterations    (collects primary metrics)
         |
         v
  Fork exits; another JVM fork may run
~~~

In JMH, you can configure:

~~~java
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
~~~

This tells JMH to run five warmup iterations (roughly one second each) followed by five measurement iterations (roughly one second each) per benchmark case. These durations are an **example configuration**, not mandatory counts or a guarantee that every method has reached steady state.

**Distinguish clearly:**

- **Warmup iteration:** a timed interval JMH runs to warm up the JVM without contributing to the final score.
- **Measurement iteration:** an interval during which JMH collects data used to compute the score.
- **Invocations inside an iteration:** JMH schedules calls according to its mode and throughput; it is not automatically a single method call.
- **JVM fork:** a separate JVM process with isolated JIT, heap, and class-loading state from other benchmark processes.

### How do you know warmup is sufficient?

No single iteration count fits every machine, JDK, and workload. Vary warmup length under identical conditions and inspect per-iteration stability and cross-fork variance. Complex code, lazily loaded classes, or multi-branch logic may take longer to stabilize. If performance keeps shifting over extended runs due to caches, GC, or workload dynamics, do not blindly treat an interval as steady state.

When you care about **cold-start latency**, initialization itself is the subject of study; never cite post-warmup scores as startup cost. Build a dedicated cold-start experiment instead.

## 3. Multiple JVM forks: isolating state across trials

If the same JVM executes `directCall`, then `reflectiveCall`, and then `methodHandleCall`, benchmarks can influence one another via JIT profiles, heap layout, caches, and initialized runtime structures. Changing execution order can alter outcomes.

A **Fork** in JMH launches an independent child JVM process per process-level repetition. For example:

~~~java
@Fork(value = 3, warmups = 1)
~~~

In this configuration:

- `value = 3`: three independent **measurement forks** for the benchmark.
- `warmups = 1`: one additional **warmup fork**, excluded from the primary statistics of the measurement forks.
- Inside each measurement fork, the **warmup iterations** configured via `@Warmup` still execute.

These are two distinct warmup levels: a **warmup fork** is a separate JVM process; a **warmup iteration** runs inside a fork. Do not confuse `@Fork(warmups = ...)` with `@Warmup(iterations = ...)`.

| Execution level | What gets reset? | Contributes to final score? |
|---|---|---|
| Warmup iteration within a fork | Keeps current JVM/process and JMH lifecycle state | No |
| Measurement iteration within a fork | Keeps current JVM/process; JMH records measurements | Yes |
| Next measurement fork | Starts a fresh JVM; prior fork's JIT profiles, heap, and runtime state do not carry over directly | Yes |
| Warmup fork (if enabled) | Separate JVM running warmup ahead of measurement forks | No |

Multiple forks reduce dependence on **one lucky or unlucky JVM state**. However, they do not eliminate OS or hardware noise: forks still run on the same host and can experience varying background load, thermals, or CPU frequencies.

### Use statistics appropriately

Reports should list fork counts, warmup/measurement iterations, thread counts, JDK details, JVM flags, hardware, and units. When variance is high, never cherry-pick the fastest fork and present it as representative. Examine dispersion, JMH error intervals, and outliers; extend test durations when needed before comparing small differences.

**Important:** Forks are appropriate for measuring post-warmup operation cost across independent JVMs. If your goal is understanding the impact of multiple concurrent processes in production, design an overall system workload separately; sequential JMH forks do not simulate concurrent multi-process production load.

## 4. Dead-code elimination: consume results to keep the work measured

Code producing no observable effect can be optimized away by the compiler or JIT if removal preserves program semantics. This is **dead-code elimination (DCE)**.

Unreliable example:

~~~java
@Benchmark
public void wrong() {
    int result = 10 * 20;
    // result is never used.
}
~~~

This benchmark can collapse into measuring almost nothing. Calling a pure, easily inlined method carries a similar risk:

~~~java
@Benchmark
public void alsoWrong() {
    pureCalculation(7); // Return value ignored.
}
~~~

If the JIT proves the call has no observable side effects, it may eliminate the computation. Conversely, for calls involving I/O, state mutation, or observable exceptions/initialization, you cannot assume the JIT is permitted to drop the call merely because its return value is unused.

### 4.1. Returning the result from `@Benchmark`

The simplest way to keep a single computed value:

~~~java
@Benchmark
public int better(Inputs state) {
    return pureCalculation(state.input);
}
~~~

JMH generates harness code that consumes the return value to curb DCE. That is why many JMH examples **return a value** rather than declaring `void` and discarding outputs.

### 4.2. Using `Blackhole`

When a benchmark computes multiple values or needs to consume data inside the method body, use `org.openjdk.jmh.infra.Blackhole`:

~~~java
@Benchmark
public void calculate(Inputs state, Blackhole blackhole) {
    int result = pureCalculation(state.input);
    blackhole.consume(result);
}
~~~

`Blackhole.consume` is engineered by JMH to consume benchmark values without turning I/O or growing collections into the dominant cost. Never insert `System.out.println`, file writes, or logging inside measurement loops solely to "force result usage"; such side effects will overwhelm the operation under study.

**Note:** Returning values or using `Blackhole` reduces DCE risk, yet **does not guarantee** the JIT performs no other optimizations. If the output is constant, the JIT can still **constant-fold** the computation before the value is consumed.

## 5. Constant folding: a benchmark may end up measuring only a constant

**Constant folding** is an optimization that precomputes expressions from inputs known to the compiler/JIT. For example:

~~~java
static int score(int x) {
    return x * 31 + 7;
}

@Benchmark
public int misleading() {
    return score(42);
}
~~~

If the JIT inlines `score`, it can compute `42 * 31 + 7` ahead of time. The benchmark then measures a collapsed path that does not reflect computing with varying runtime inputs.

With reflection, similar effects can happen when:

- The target method is pure and the target/inputs are stable enough for the JIT to deduce the result.
- `Method` or `MethodHandle` is cached and the JIT optimizes through adapter layers.
- An array or immutable structure holds values known at optimization time.
- A hand-written loop calls the same constant arguments repeatedly, enabling **loop-invariant code motion** (hoisting work outside the loop).

Even though `Method.invoke` can throw exceptions or perform type/access checks, **do not assume reflection APIs are reliable optimization barriers**. With JEP 416, optimizations involving method handles and frequently used member metadata must be measured empirically.

### 5.1. Preparing inputs that resist constant folding

A better pattern for measuring throughput of a pure method is preparing inputs in `@State` and reading them sequentially per invocation:

~~~java
@State(Scope.Thread)
public static class Inputs {
    @Param({"17", "41"})
    public int seed;

    private final int[] values = new int[1024];
    private int cursor;

    @Setup(Level.Trial)
    public void setup() {
        java.util.SplittableRandom random =
                new java.util.SplittableRandom(seed);
        for (int i = 0; i < values.length; i++) {
            values[i] = random.nextInt();
        }
    }

    public int next() {
        return values[(cursor++) & (values.length - 1)];
    }
}
~~~

Properties:

- Data is generated **at runtime** in `@Setup`, outside the timed region.
- Multiple distinct inputs keep the result from collapsing into a single expression on literal `42`.
- `cursor` advances across calls, requiring runtime reads.
- `@Param` creates **separate benchmark configurations** per seed; it does not vary inputs per invocation by itself.
- A power-of-two array length allows `& (length - 1)` wrap-around on the incrementing index; this is an illustrative choice, not a JMH requirement.

**Trade-off:** Reading the array and advancing the index has non-zero cost. When comparing direct calls, reflection, and method handles, use **the exact same input-supply strategy** across all variants and note that measurements include input delivery. Never blindly subtract `next()` time measured in another benchmark: subtracting noisy measurements easily yields unreliable conclusions.

No single technique defeats every optimization. If production workloads predominantly pass one fixed input, constant folding may mirror real behavior; if production handles continuously changing inputs, a benchmark using fixed literals is unrepresentative.

## 6. JMH example comparing direct call, reflection, and `MethodHandle`

This example demonstrates **identical target computation**, **identical runtime data flow**, and pre-cached metadata. Place `ReflectionPerformanceBenchmark.java` in the sources of a JMH project with annotation processing properly configured. JMH is an OpenJDK library outside Java SE; configure its dependencies and annotation processor to compile and run.

~~~java
package example.bench;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3, warmups = 1)
public class ReflectionPerformanceBenchmark {

    public static final class Worker {
        public int compute(int value) {
            return Integer.rotateLeft(value * 31, 5) ^ 0x4A3B;
        }
    }

    @State(Scope.Thread)
    public static class BenchState {
        @Param({"17", "41"})
        public int seed;

        public final Worker worker = new Worker();
        public Method reflectedMethod;
        public MethodHandle methodHandle;

        private final int[] arguments = new int[1024];
        private int cursor;

        @Setup(Level.Trial)
        public void setup() throws ReflectiveOperationException {
            reflectedMethod = Worker.class.getMethod(
                    "compute", int.class);

            methodHandle = MethodHandles.publicLookup().findVirtual(
                    Worker.class,
                    "compute",
                    MethodType.methodType(int.class, int.class)
            );

            SplittableRandom random = new SplittableRandom(seed);
            for (int i = 0; i < arguments.length; i++) {
                arguments[i] = random.nextInt();
            }
        }

        public int nextArgument() {
            return arguments[(cursor++) & (arguments.length - 1)];
        }
    }

    @Benchmark
    public int direct(BenchState state) {
        return state.worker.compute(state.nextArgument());
    }

    @Benchmark
    public int reflection(BenchState state) throws Throwable {
        // Method cached from @Setup: measures invocation after lookup.
        return (int) state.reflectedMethod.invoke(
                state.worker, state.nextArgument());
    }

    @Benchmark
    public int methodHandle(BenchState state) throws Throwable {
        // invokeExact call site: (Worker, int) -> int.
        return (int) state.methodHandle.invokeExact(
                state.worker, state.nextArgument());
    }
}
~~~

### 6.1. Why is the example structured this way?

| Detail | Role in measurement |
|---|---|
| `@State(Scope.Thread)` | Gives each benchmark thread isolated state, avoiding shared writes to `cursor` |
| `@Param({"17", "41"})` | Runs separately for each seed; makes data sensitivity easy to check |
| `@Setup(Level.Trial)` | Prepares metadata and inputs before timing invocations |
| Cached `reflectedMethod` | Separates `getMethod` lookup cost from reflective invocation |
| Cached `methodHandle` | Separates handle lookup from `invokeExact` |
| `nextArgument()` in all three benchmarks | Uses identical runtime data reads, limiting constant-input collapse |
| Returns `int` | JMH consumes the benchmark output, curbing DCE |
| `@Fork`, `@Warmup`, `@Measurement` | Isolates JVMs, warmup phase, and measurement phase |

**Note on argument types:** `Method.invoke` accepts `Object...`, so the `int` from `nextArgument()` is boxed to `Integer` at the call site and unboxed when passed to `compute(int)`. The target's `int` return value is also boxed before `invoke` returns `Object`. Meanwhile, `MethodHandle.invokeExact` checks the signature at the call site; this line uses `(Worker, int) -> int` directly. Because the three paths have different semantics and overhead, results **do not** reflect a single pure dispatch instruction.

**Note on data:** `Integer.rotateLeft` is a long-supported Java API. The calculation returns an `int` without mutating shared state. Inputs are generated in setup and read at runtime. JMH returns the result to the harness instead of calling `println` inside the timed path.

### 6.2. Running the measurement

After configuring and building a JMH project that produces an executable benchmark JAR (typically `target/benchmarks.jar` with the Maven JMH archetype), you can run:

~~~shell
java -jar target/benchmarks.jar ReflectionPerformanceBenchmark
~~~

This uses the default annotation settings in the source. To adjust parameters and examine stability:

~~~shell
java -jar target/benchmarks.jar ReflectionPerformanceBenchmark -f 3 -wi 5 -i 5 -w 1s -r 1s -t 1
~~~

Key flags:

| Flag | Meaning |
|---|---|
| `-f 3` | Three measurement forks; each fork is a separate JVM |
| `-wi 5` | Five warmup iterations per fork |
| `-i 5` | Five measurement iterations per fork |
| `-w 1s` | Duration of each warmup iteration |
| `-r 1s` | Duration of each measurement iteration |
| `-t 1` | One thread executing the benchmark |
| `-prof gc` | Optional flag to collect GC/allocation info when supported by JMH in the environment |

These commands are **instructions to run yourself** after setting up JMH and building the project; this lesson does not execute JMH/Gradle/Maven or claim pre-recorded measurements.

### 6.3. Reading the output

`AverageTime` in `NANOSECONDS` typically outputs lines like:

~~~text
Benchmark                                  (seed)  Mode  Cnt   Score    Error  Units
ReflectionPerformanceBenchmark.direct         17  avgt   ...    ...      ...  ns/op
ReflectionPerformanceBenchmark.reflection     17  avgt   ...    ...      ...  ns/op
ReflectionPerformanceBenchmark.methodHandle   17  avgt   ...    ...      ...  ns/op
~~~

The `...` entries are **placeholders**, not actual measured numbers. Inspect full logs, cross-fork statistics, and per-iteration trends. `ns/op` means the average reported time per benchmark operation under that configuration—it **does not** automatically mean every production call to the Java method takes that exact number of nanoseconds.

If `direct` spends most of its time reading the array and updating `cursor`, dispatch differences may be masked. If `reflection` includes boxing and adapter work, that represents the cost of **the real reflection invocation path in this example**. Never translate that delta into a claim that every application speeds up or slows down by the same ratio.

## 7. Where else can constant folding come from?

### 7.1. Literals, `static final`, and pure methods

~~~java
private static final int FIXED = 42;

@Benchmark
public int constantArgument() {
    return WorkerMath.compute(FIXED);
}
~~~

If `WorkerMath.compute` is pure and inlined, `FIXED` may let the compiler reduce most of the calculation to a constant. `final` and compile-time constants are not inherently wrong, yet can make a benchmark unrepresentative of real application input streams.

### 7.2. Hand-written loops can hoist work out of the loop

~~~java
long start = System.nanoTime();
int sum = 0;
for (int i = 0; i < 1_000_000; i++) {
    sum += pureCompute(5);
}
long elapsed = System.nanoTime() - start;
System.out.println(sum + " " + elapsed);
~~~

Even though `sum` is printed so it cannot vanish completely, the compiler/JIT may optimize away repeated `pureCompute(5)` work or transform the loop within language semantics. **Using the final sum does not mean every iteration executed the source-level cost.** In JMH, model a single operation properly or use explicit batching while validating measurement fidelity.

### 7.3. Where reflection metadata is cached can also matter

JEP 416 notes that some reflection patterns perform better when `Method`, `Constructor`, or `Field` objects reside where the JIT can recognize stability (such as `static final` fields). If a benchmark caches metadata in a mutable instance field, runtime optimization can differ from a `static final Method`.

Accordingly, **both scenarios are valid yet measure different usage patterns**:

- `Method` looked up once and held in framework state.
- `Method` declared `static final`, initialized once, and reused.

To compare the effect of cache placement, build **two separate benchmarks** with identical target, work, and inputs, and state assumptions clearly. Never extrapolate measurements from a single caching style to every reflection call on every JDK.

### 7.4. `@Param` alone does not solve constant input issues

`@Param({"17","41"})` produces multiple benchmark configurations. Within each configuration, the parameter stays constant throughout the trial. If the benchmark merely runs `compute(state.seed)` on a pure function, the JIT can still optimize for that stable input. That is why section 6 combines `@Param` to vary datasets with an array and runtime-advancing cursor.

## 8. Distinguishing lookup, invocation, and real workflow benchmarks

Another frequent mistake unrelated to warmup is using the same benchmark label for different scopes of work:

~~~java
// Includes Method lookup cost in every operation.
@Benchmark
public Object lookupAndInvoke(BenchState state)
        throws ReflectiveOperationException {
    Method method = Worker.class.getMethod("compute", int.class);
    return method.invoke(state.worker, state.nextArgument());
}
~~~

This case measures **lookup + invoke**. The `reflection` benchmark in section 6 measures **invoke with pre-cached metadata**. You cannot subtract the two numbers and declare the delta to be the exact standalone lookup cost under all conditions, because optimizations, allocations, and combined-operation effects can differ.

Suggested mapping to real scenarios:

| Application scenario | Suitable benchmark |
|---|---|
| Framework scans metadata at startup, then reuses the same method repeatedly | Cache metadata in `@Setup`, measure steady-state invocation; measure startup separately if needed |
| Tool processes new classes in a batch | Measure batch metadata lookup/validation using a realistic model |
| High-frequency route with rarely changing metadata | Measure cached dispatch with production-like argument types |
| Plugin initialization involving class loading and reflection | Measure end-to-end initialization or startup; do not infer from invocation microbenchmarks |
| Application with strict latency SLAs | Inspect latency percentiles, GC/tail behavior, and real load; average `ns/op` is insufficient |

Distinguish operations **inside** the timed loop from operations **inside** `@Setup`. If production looks up methods on every request, moving lookup into setup paints an overly optimistic picture; if production caches metadata once, putting lookup inside each invocation misrepresents the real path.

## 9. Noise remaining even when using JMH

JMH eliminates many common benchmarking bugs, yet cannot turn any result into a universal truth:

- **JDK/JVM flags:** tiered compilation, GC, heap sizing, access checks, and JIT heuristics vary across supported JDKs and configurations.
- **Hardware and OS:** core count, clock speed, power-saving policies, thermals, container CPU quotas, and background load.
- **Target characteristics:** public/private, static/instance, method size and inlinability, parameter count, primitive/reference types, boxing/varargs.
- **Metadata caching style:** per-call lookup, mutable field, final field, `static final` field.
- **Input variability:** runtime randomness, realistic payloads, branch predictability, and memory locality.
- **Allocation/GC:** `Method.invoke` uses an object-based path; actual allocation rates must be measured rather than guessed from source code.
- **Measurement duration:** too short invites noise; too long can still drift from thermals, GC, or other host activity.

A stable run does not guarantee a **representative workload**. Document experiment settings alongside every chart and table.

### 9.1. Do not log or run assertions inside benchmark loops

~~~java
@Benchmark
public int calculation(BenchState state) {
    int result = state.worker.compute(state.nextArgument());
    // No println/assert/logging on every invocation.
    return result;
}
~~~

Testing correctness of `Worker.compute` belongs in a separate verification step. During benchmarks, JMH consumes the return value; use `Blackhole` when multiple outputs exist. `assert` may be disabled by default and enabling it alters the workload. If invariant checks are added deliberately, record their cost and purpose.

### 9.2. Beware single-table ranking claims

Never assert "method handles are always faster than reflection" or "JEP 416 made reflection X times faster" from a single table. JEP 416 changed the underlying implementation, while actual speed depends on the target method, metadata storage, JIT state, JDK build, and environment. A benchmark result proves only what it actually measured under its reported configuration.

## 10. Workflow for designing verifiable experiments

These steps help answer "on our current JDK, which dynamic invocation style fits this application path better?":

1. **Define the question:** comparing cached invocation cost, lookup cost, or real workflow duration; pick a consistent unit.
2. **Preserve identical semantics:** direct, reflection, and method-handle variants must compute identical business results using valid receivers and argument types.
3. **Use runtime data:** use `@State`, `@Param`, or production-like datasets; audit literals and constants that let the JIT collapse work.
4. **Consume all outputs:** return results from `@Benchmark` or pass them to `Blackhole`. Never log inside timed paths.
5. **Separate setup from measurement:** prepare metadata in `@Setup` when testing cached invocation; measure startup/lookup in separate tests when needed.
6. **Warm up sufficiently:** choose warmup iterations and durations and verify stabilization.
7. **Run multiple JVM forks:** check dispersion across independent processes rather than trusting one fast fork.
8. **Keep the environment consistent:** record JDK, JVM flags, cores/threads, heap, OS, data placement, and JMH settings.
9. **Evaluate uncertainty:** inspect per-iteration and per-fork numbers, confidence bounds, and GC/allocation if relevant.
10. **Interpret within bounds:** report results for the defined workload, then validate end-to-end impact before changing architecture.

### Recommended report template

| Field | Information to fill in |
|---|---|
| Purpose | E.g. compare `direct`, cached `Method.invoke`, cached `MethodHandle.invokeExact` |
| JDK | Distribution, full version, JVM architecture, JVM flags |
| Host machine | CPU, RAM, OS, background load / container limits |
| Dataset size and source | Dataset, seed, generation/selection logic |
| JMH | JMH version, mode, unit, threads, time per iteration |
| Warmup | Iterations, duration, warmup forks (if any) |
| Measurement | Iterations, duration, measurement forks |
| Results | Score, uncertainty/variance, allocation/GC if measured |
| Interpretation | Exact operations measured and differences vs. production |
| Limitations | E.g. array-read overhead, boxing, `Method` caching style |

Never invent guessed throughput or latency numbers in a report. If JMH has not been executed, present it as a **benchmark design** with run commands rather than empirical data.

## 11. Self-check questions and exercises

1. Why is wrapping `System.nanoTime()` around a million-iteration loop and dividing insufficient to establish the cost of `Method.invoke`?
2. How does a warmup iteration differ from a warmup fork? How does each affect the JVM and reported metrics?
3. Why can two measurements in the same JVM fail to be independent even with separate `System.nanoTime()` blocks?
4. What can happen if a `@Benchmark` method computes a value and completely discards the return value?
5. How does JMH use `@Benchmark` return values to reduce DCE risk? When should `Blackhole` be used?
6. Why is returning a value from a benchmark **not enough** to prevent constant folding?
7. Does `@Param({"17","41"})` make inputs vary on every invocation? What is the role of `nextArgument()` in the example?
8. When comparing the three paths in section 6, which costs come from `Method.invoke`'s `Object...` signature?
9. Moving `getMethod(...)` from `@Setup` into `@Benchmark` changes the experimental question—how?
10. Why might you measure a `static final`-cached `Method` separately instead of benchmarking only a mutable field?
11. Why should you not pick the fastest fork or a single `ns/op` score to claim every JDK shares the same performance ratio?
12. Run the JMH benchmark in a properly configured project. Vary warmup and fork counts and inspect variance; then compare a version passing constant literal `42` against the runtime dataset version. Document what changes and avoid concluding when error bars are large.

**Key takeaway:** Reliable reflection measurements require clearly defining the workload, **warming up** before measuring steady state, collecting results across **multiple JVM forks**, **consuming outputs** to curb dead-code elimination, and **checking for constant folding** caused by overly static data or metadata. JMH helps structure these steps systematically, while the benchmark author remains responsible for matching the application's real invocation path. JEP 416 does not remove the need to verify on your actual JDK and configuration.

## Official references

- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [OpenJDK Java Microbenchmark Harness (JMH) — project and usage guide](https://github.com/openjdk/jmh).
- [Java SE 25: `Method.invoke` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html).
- [Java SE 25: `MethodHandle.invokeExact` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Java SE 25: `System.nanoTime` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()).
