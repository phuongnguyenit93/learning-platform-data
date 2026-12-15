# Measuring After Warmup, Verifying Correctness, and Memory Cost

The Vector API can express SIMD computations, yet writing vector code alone is not enough to conclude a program is faster. HotSpot needs runtime execution to gather profiles and compile hot code; performance also depends on data size, caches, memory bandwidth, CPU, and tail handling. Therefore, you must measure after warmup, verify correctness before benchmarking, and separate computation cost from memory allocation cost.

In JDK 26, the Vector API is **JEP 529 — Eleventh Incubator**; JDK 27 continues as **JEP 537 — Twelfth Incubator**. The API remains in the `jdk.incubator.vector` module. This lesson uses JMH to compare a scalar loop against the Vector API, verify results, and observe allocation/GC. This measurement methodology applies across current JDKs while preserving the Vector API's incubator status.

## 1. Why warm up before measuring?

Java executes on the JVM across multiple tiers. When an application first starts, part of the code is interpreted or runs at lower optimization levels. Once a method is invoked frequently enough, the JVM gathers profile data and can compile that method into more optimized machine code via the JIT compiler.

Measuring immediately from the first invocations can reflect startup, interpretation, and compilation costs rather than steady-state computation performance. A proper benchmark separates:

1. **Setup:** allocating arrays, generating input data, verifying results. These generally do not belong in the measured region.
2. **Warmup:** invoking the benchmark repeatedly so the JVM reaches a steadier execution state.
3. **Measurement:** collecting timing or throughput after warmup.
4. **Fork:** running benchmarks in independent JVM processes to reduce interference from profiles, JIT state, and prior benchmark order.

Warmup has no single fixed iteration count suited to every program. More complex code or code with multiple branches/data types requires inspecting scores across iterations. If scores still fluctuate widely between iterations, investigate the cause before drawing conclusions.

## 2. Using JMH instead of hand-rolled timing loops

**JMH (Java Microbenchmark Harness)** is a framework dedicated to benchmarking on the JVM. JMH manages warmup, measurement, forks, threads, result consumption, and statistical reporting. Avoid writing a manual `System.nanoTime()` loop and averaging elapsed times to judge small computations.

Common annotations:

| Annotation | Role |
| --- | --- |
| `@Benchmark` | Marks a method to be measured |
| `@State(Scope.Thread)` | Provides separate state per benchmark thread |
| `@Param` | Runs the same benchmark across multiple input sizes/values |
| `@Setup(Level.Trial)` | Prepares data once per trial, before warmup and measurement |
| `@Warmup` | Configures warmup iterations |
| `@Measurement` | Configures measurement iterations |
| `@Fork` | Runs the benchmark in separate JVM processes |
| `@BenchmarkMode` | Selects measurement mode such as throughput or average time |
| `@OutputTimeUnit` | Selects the display time unit for results |

JMH should live in a separate benchmark source set or benchmark module rather than mixing JMH annotations and dependencies into production code. The project needs `jmh-core` along with the `jmh-generator-annprocess` annotation processor; use a JMH version compatible with the project's JDK and build tool. JMH documentation provides official samples for configuring Maven/Gradle and building an executable benchmark JAR.

## 3. Building a benchmark comparing scalar and the Vector API

The following example measures element-wise multiplication of two `float` arrays. Both versions use identical inputs, output buffers, and element counts. `@Param` tests from small arrays to large arrays to reveal cache and memory bandwidth effects.

```java
package benchmarks;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Threads;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@Threads(1)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3, jvmArgsAppend = {"--add-modules=jdk.incubator.vector"})
public class MultiplyBenchmark {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    @Param({"128", "4096", "65536", "1048576"})
    public int size;

    private float[] a;
    private float[] b;
    private float[] result;

    @Setup(Level.Trial)
    public void setup() {
        a = new float[size];
        b = new float[size];
        result = new float[size];

        for (int i = 0; i < size; i++) {
            a[i] = (i % 1000) * 0.25f - 100.0f;
            b[i] = (i % 97) * 0.5f + 1.0f;
        }

        // Verify correctness before JMH begins warmup/measurement.
        float[] scalarResult = new float[size];
        float[] vectorResult = new float[size];
        scalarKernel(a, b, scalarResult);
        vectorKernel(a, b, vectorResult);

        for (int i = 0; i < size; i++) {
            if (Float.floatToIntBits(scalarResult[i])
                    != Float.floatToIntBits(vectorResult[i])) {
                throw new IllegalStateException("Mismatch at index " + i);
            }
        }
    }

    private static void scalarKernel(float[] a, float[] b, float[] out) {
        for (int i = 0; i < a.length; i++) {
            out[i] = a[i] * b[i];
        }
    }

    private static void vectorKernel(float[] a, float[] b, float[] out) {
        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(out, i);
        }

        // Scalar tail for elements that do not fill a full vector.
        for (; i < a.length; i++) {
            out[i] = a[i] * b[i];
        }
    }

    @Benchmark
    public float[] scalarReuseOutput() {
        scalarKernel(a, b, result);
        return result;
    }

    @Benchmark
    public float[] vectorReuseOutput() {
        vectorKernel(a, b, result);
        return result;
    }

    @Benchmark
    public float[] scalarAllocateOutput() {
        float[] out = new float[size];
        scalarKernel(a, b, out);
        return out;
    }

    @Benchmark
    public float[] vectorAllocateOutput() {
        float[] out = new float[size];
        vectorKernel(a, b, out);
        return out;
    }
}
```

In this example:

- `@State(Scope.Thread)` provides isolated inputs and outputs per benchmark thread; multiple threads never write to the same result array.
- `@Threads(1)` keeps the comparison on a single benchmark thread. The goal is measuring SIMD, not scaling throughput by adding threads.
- `@Setup(Level.Trial)` initializes data and validates both kernels before measurement. Setup time is excluded from benchmark method scores.
- `@Warmup` gives the JVM five warmup iterations; `@Measurement` collects scores across eight measurement iterations.
- `@Fork(3)` launches three independent JVMs. The `--add-modules` flag is appended to each forked JVM.
- Benchmark methods return the output array so JMH consumes the result, preventing dead-code elimination of the computation.
- `scalarReuseOutput` and `vectorReuseOutput` reuse the result array, focusing on the kernel itself.
- `scalarAllocateOutput` and `vectorAllocateOutput` allocate a fresh array on every invocation, measuring allocation and output write costs as well.

The `@Param` values are examples. Add sizes representative of production data while avoiding excessive parameter combinations that needlessly lengthen benchmark runtime.

## 4. Verifying correctness before comparing speed

Benchmarks are meaningful only when both versions perform the same work and produce valid outputs. Never inspect scores while ignoring output correctness.

In `setup()` above, both kernels run on identical data and results are compared before warmup. Element-wise `float` multiplication executes identical scalar arithmetic in both paths, so the example checks bit patterns using `Float.floatToIntBits`.

For other algorithms, verification may need adjustment:

- For integers or operations with exact deterministic results, compare element by element or use `Arrays.equals`.
- For floating-point reductions, summation order between scalar and vector may differ; use absolute/relative tolerances suited to the data domain and business requirements.
- With random data, use a fixed seed for reproducibility; include boundary cases such as empty arrays, arrays shorter than one vector, divisible lengths, and non-divisible lengths.
- Check `NaN`, infinities, signed zero, and overflow if the algorithm can encounter them.
- Verify neither inputs nor outputs are mutated unexpectedly.

Do not place full-output validation loops inside the `@Benchmark` method when the goal is measuring only the kernel; checking cost can exceed the computation itself. Use setup, unit tests, or a separate validation step before running JMH.

## 5. Why measure across multiple data sizes?

Benchmarking a single array size can yield misleading conclusions. Small data may fit completely inside caches close to the CPU; large data can hit memory bandwidth limits. SIMD increases operations per instruction, yet does not make RAM transfer bytes faster.

For multiplying two `float` arrays and storing one result array, the minimum logical data volume per element is:

- Read `a[i]`: 4 bytes.
- Read `b[i]`: 4 bytes.
- Write `out[i]`: 4 bytes.

That totals roughly **12 bytes per element** before accounting for cache lines, write-allocate, prefetching, and memory subsystem details. At 1,048,576 elements, the three arrays occupy approximately 12 MiB of data memory.

| `size` value | Memory of 3 `float` arrays | What to observe |
| ---: | ---: | --- |
| 128 | 1.5 KiB | Method call, loop, and vector setup overhead can be significant |
| 4,096 | 48 KiB | May fit inside CPU-near caches depending on hardware |
| 65,536 | 768 KiB | May exceed L1/L2 and depend on higher-level caches |
| 1,048,576 | 12 MiB | Large-cache and memory-bandwidth effects become apparent |

These thresholds are illustrative; cache sizes vary by CPU. Do not label a size as L1/L2/L3 without inspecting actual hardware. Run across multiple sizes and observe where vector advantage emerges or diminishes.

## 6. Running JMH properly

Because the benchmark references `jdk.incubator.vector`, the module must be resolved at compile time. Example with the Maven Compiler Plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <compilerArgs>
            <arg>--add-modules</arg>
            <arg>jdk.incubator.vector</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

At the same time, JMH requires the `jmh-generator-annprocess` annotation processor to generate the benchmark harness. Build configuration must include both the benchmark source set and the annotation processor during compilation.

Once the executable benchmark JAR is built, run it on JDK 26 or 27:

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar '.*MultiplyBenchmark.*' \
     -p size=128,4096,65536,1048576
```

In the example, `@Warmup`, `@Measurement`, and `@Fork` are configured on the class. `java --add-modules` enables the JMH parent JVM to resolve the module; `jvmArgsAppend` in `@Fork` adds the module to the forked child JVMs executing the benchmark. If overriding fork options via command line, JMH supports `-jvmArgs` and `-jvmArgsAppend`; ensure the module flag remains present on forked JVMs.

Because the Vector API is an incubator module, `--add-modules jdk.incubator.vector` is required; `--enable-preview` is not needed solely for using the Vector API. When switching JDKs, use the matching JDK for the compiler, JMH parent, and forked JVMs. JDK 26 is the Eleventh Incubator and JDK 27 is the Twelfth Incubator; recompile on the target JDK before comparing.

## 7. Reading scores: AverageTime, Throughput, and error

JMH offers several benchmark modes. Two commonly used modes:

| Mode | Result | Interpretation |
| --- | --- | --- |
| `Mode.AverageTime` | Average time per invocation | Lower numbers are generally better |
| `Mode.Throughput` | Invocations completed per unit time | Higher numbers are generally better |
| `Mode.SampleTime` | Distribution of sampled invocation times | Useful when tail latency matters |

The example above uses `AverageTime` in microseconds. Each invocation processes one array; the score represents the time for the whole array, not per element. When comparing across sizes, read the `size` column together with the score.

JMH prints the sample count (`Cnt`), score, and error margin. Never compare two averages alone and declare vectors faster. Inspect variance, error bounds, consistency across forks, and whether the difference is practically meaningful. If scalar and vector scores overlap within measurement noise, there is no clear evidence that the Vector API improves that workload.

You can switch modes at runtime:

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar '.*MultiplyBenchmark.*' \
     -bm thrpt -p size=65536,1048576
```

Throughput in this benchmark measures arrays processed per unit time. To derive elements/second, multiply throughput by `size` and clearly note the size under evaluation. Do not compare throughput between two benchmarks if they perform different amounts of work.

## 8. Measuring allocation and GC cost

Vector computations do not necessarily allocate a Java object per vector operation; vector values are often represented by the JIT in vector registers or scalar values depending on implementation. Nevertheless, the program may still allocate result arrays, wrappers, intermediate objects, or other data structures.

In the benchmark above, the two `*ReuseOutput` methods reuse `result`, whereas the two `*AllocateOutput` methods allocate `new float[size]` on each invocation. Run the GC profiler:

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar '.*MultiplyBenchmark.*AllocateOutput' \
     -prof gc
```

Metrics to inspect:

| Metric | Meaning |
| --- | --- |
| `gc.alloc.rate` | Allocation rate, typically shown in MB/sec |
| `gc.alloc.rate.norm` | Normalized allocation per operation, typically B/op |
| `gc.count` | Number of GC events during measurement |
| `gc.time` | Total time spent in GC |

`gc.alloc.rate.norm` is especially helpful when comparing two implementations because it reports bytes allocated per invocation. `gc.alloc.rate` also depends on benchmark speed: with the same bytes/op, a faster benchmark shows a higher MB/s rate.

If the goal is measuring computation cost alone, use the reuse-output methods. If measuring the end-to-end cost of a realistic operation that allocates its result, use the allocate-output methods. Do not conflate both questions into a single score.

## 9. Separating computation, allocation, and memory bandwidth costs

A vector benchmark may run faster on small arrays yet show little improvement on large arrays. Possible causes:

- **Compute-bound:** arithmetic accounts for most runtime; SIMD can increase operations per instruction.
- **Memory-bound:** time is dominated by loading/storing data; wider vectors do not proportionally increase memory bandwidth.
- **Allocation-bound:** array/object allocation and GC represent a major portion; optimizing multiplication may barely alter total time.
- **Cache-bound:** data staying resident in cache behaves differently from data fetched from RAM.
- **JIT/code-shape-bound:** the JIT may auto-vectorize the scalar loop or fail to emit vector instructions for a specific shape/operation.

To isolate the cause, run at least the following measurements:

1. Reuse output to measure the kernel without output allocation.
2. Allocate output to measure both allocation and computation.
3. Use `-prof gc` to inspect allocation and GC.
4. Run multiple data sizes to observe cache and memory bandwidth effects.
5. When deeper understanding of executed code is needed, use an appropriate profiler or inspect JIT-generated assembly on the exact CPU/JDK rather than guessing from source code.

Do not force GC between iterations just to stabilize scores. JMH's `-gc` option can perturb natural GC behavior and skew results. Use it only to test a specific hypothesis, then cross-check against default runs.

## 10. Common benchmarking mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Measuring from the first call | Includes interpreter/JIT warmup | Use sufficient warmup iterations and inspect per-iteration scores |
| Running without forks | Benchmark is biased by prior JIT/profile state or earlier benchmarks | Use multiple independent JVM forks |
| Not consuming results | JIT may eliminate unobservable computations | Return results or use `Blackhole` per JMH guidelines |
| Generating data inside the benchmark method | Measures setup/RNG alongside the kernel | Prepare data in `@Setup(Level.Trial)` |
| Scalar and vector process different data | Unfair comparison | Use identical inputs, sizes, and output semantics |
| Benchmarking only one size | Misses cache/memory effects | Use `@Param` with multiple representative sizes |
| Skipping result validation | May benchmark an incorrect algorithm or missed tail elements | Validate before benchmarking and maintain unit tests |
| Looking only at one score | Ignores error margins and cross-fork variance | Inspect score, error, `Cnt`, and repeatability |
| Mixing allocation with the kernel | Unclear whether gains come from math or allocation | Measure reuse-output and allocate-output separately |
| Increasing benchmark threads to measure SIMD | Conflates SIMD effectiveness with concurrency and memory contention | Start with one thread; measure scaling separately if needed |
| Using `System.nanoTime()` in a manual loop | Timers, JIT, and dead-code elimination skew results | Use JMH and follow official samples |

## 11. Drawing conclusions from a measurement

A benchmark report should record at minimum:

- JDK version, vendor/build, and JVM flags.
- CPU model, architecture, core count, operating system, and power profile if it affects clock frequency.
- Data size, element type, bytes read/written, and initialization pattern.
- JMH version, benchmark mode, warmup, measurement, fork count, and thread count.
- Scalar baseline, Vector API variant, chosen species, and tail-handling strategy.
- Score with error margin, allocation B/op, and GC count/time if profiling memory.
- Correctness results and verification method.

Example of a sound conclusion: "On JDK 26 and CPU X, for 65,536-element arrays, the Vector API reduced average time compared to the scalar baseline across three forks; 128-element arrays showed no clear gain. `gc.alloc.rate.norm` was equivalent when reusing output. These results apply only to the recorded workload and configuration." Do not conclude that the Vector API is universally faster across all CPUs or data sizes.

## 12. Status and stability of the Vector API

The Vector API is an incubator module, not a preview feature. In JDK 26, the module is JEP 529 — Eleventh Incubator; in JDK 27, it is JEP 537 — Twelfth Incubator. Therefore:

- Add the module with `--add-modules jdk.incubator.vector` at compile time and runtime.
- `--enable-preview` is not needed solely for using the Vector API.
- Use the exact same JDK for compilation, the JMH parent, and forked JVMs.
- When upgrading JDKs, re-read the JEP/API Specification, recompile, and re-run correctness tests and benchmarks.
- Avoid exposing incubator types as the public contract of long-lived libraries if you cannot control the JDK version.

## Key takeaways

- Warmup gives the JVM time to gather profiles and JIT-compile; measurement iterations are what determine the score.
- Use JMH, multiple forks, and multiple iterations; avoid manual microbenchmarking with `System.nanoTime()`.
- Verify correctness before benchmarking, keeping identical inputs and semantics for scalar and vector versions.
- Measure across multiple sizes to reveal cache, memory bandwidth, and overhead effects.
- Separate reuse-output benchmarks from allocate-output benchmarks to distinguish kernel cost from allocation cost.
- Use `-prof gc` and inspect `gc.alloc.rate.norm` to measure bytes allocated per operation.
- Return results or use `Blackhole` to avoid dead-code elimination.
- The Vector API remains incubating: JDK 26 JEP 529, JDK 27 JEP 537; requires `--add-modules`, not the preview flag.

## References

- [OpenJDK JMH project](https://openjdk.org/projects/code-tools/jmh/) — benchmark framework and usage guide.
- [JMH Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples) — official examples for warmup, state, forks, blackholes, and profilers.
- [JMH Sample 09 — Blackholes](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_09_Blackholes.java) — preventing benchmark results from being eliminated.
- [JMH Sample 35 — Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java) — reading `gc.alloc.rate.norm`, allocation, and GC metrics.
- [JMH Command Line Options, JMH Core API](https://javadoc.io/doc/org.openjdk.jmh/jmh-core/latest/org/openjdk/jmh/runner/options/CommandLineOptions.html) — `-wi`, `-i`, `-f`, `-jvmArgs`, and `-jvmArgsAppend`.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529) and [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — incubator status in JDK 26/27.
- [Package `jdk.incubator.vector`, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — scalar tail, preferred species, and performance notes.
- [Vector, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — SIMD capabilities and hardware limitations.
