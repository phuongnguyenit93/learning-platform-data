# Benchmarking Performance After Warm-Up on Target Hardware

The Vector API only pays off when the JIT compiles operations into suitable vector instructions and the workload genuinely benefits from SIMD. You cannot conclude something is faster merely by counting lanes or running one `System.nanoTime()` loop around a piece of code. You must measure using a JVM benchmark harness, give the program enough warm-up time, repeat across multiple independent JVM processes, and run on the actual target deployment hardware.

In JDK 27, the Vector API remains in its 12th incubator under JEP 537, belonging to the `jdk.incubator.vector` module; the API is not yet stable and may change in a later release. The practical section uses JDK 27 with the incubator module enabled, without `--enable-preview`. The benchmark tool in this guide is the Java Microbenchmark Harness (JMH), a separate OpenJDK project.

## 1. Why must you warm up before measuring?

Java runs on a JVM with multiple optimization tiers. When a method is first called, the JVM may execute it via the interpreter or low-tier compiled code. After collecting profiling data, the JIT can recompile the method with higher optimizations. These decisions take time and depend on input data, branches, call sites, and method hotness.

Warm-up helps bring the benchmark closer to a steady state by running the exact workload to be measured before recording results. An adequate warm-up phase can:

- Load and link required classes.
- Gather profiles on data types, branches, and method call paths.
- Let the JIT compile and optimize hot methods.
- Stabilize allocator, GC, and frequently executed code path behavior.
- Bring caches and branch predictors close to the state of a repeating workload.

JVM warm-up does not guarantee the CPU has reached a fixed thermal or clock-frequency state. The CPU may boost or throttle frequency based on load, temperature, and power policy; the OS or hypervisor can also alter execution time. Therefore, perform proper warm-up while also controlling the measurement environment on target hardware.

## 2. Use JMH instead of manual timing

JMH (Java Microbenchmark Harness) is OpenJDK's harness for building, running, and analyzing JVM benchmarks at nano, micro, milli, or macro levels. JMH manages warm-up iterations, measurement iterations, JVM forks, benchmark parameters, and result consumption to reduce common measurement distortions.

Do not measure with hand-written code like this:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}
long elapsed = System.nanoTime() - start;
```

The code above is easily skewed by JIT warm-up, dead-code elimination, constant folding, loop transformations, timer overhead, GC, and background load. Running once also makes results heavily dependent on when the program happened to run.

JMH generates benchmark methods via an annotation processor and runs iterations inside separate JVM forks. The JMH project recommends using a standalone Maven project generated from the official archetype; running directly from an IDE or manually adding only `jmh-core` to a project is often trickier and can produce less reliable results.

## 3. Creating a benchmark project

The example below uses JMH 1.37. Check the currently released version on Maven Central when creating a new project; do not pin an old version if a newer compatible release exists.

Generate a project from the JMH archetype:

```bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=example.benchmark \
  -DartifactId=vector-benchmarks \
  -Dversion=1.0
```

The archetype sets up JMH core, the annotation processor, and packaging of the benchmark jar. Use JDK 27 as the JDK running Maven and the compiler. Because `jdk.incubator.vector` is not part of the standard Java SE API, do not use `--release 27` trying to access the incubator module; compile directly with JDK 27 and add the module via compiler arguments.

In `maven-compiler-plugin`, configure the module for the compiler:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <source>27</source>
        <target>27</target>
        <compilerArgs>
            <arg>--add-modules</arg>
            <arg>jdk.incubator.vector</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

If the benchmark project has a `module-info.java`, declare `requires jdk.incubator.vector;` and configure the module graph appropriately. With the default classpath archetype, the compiler arguments above are what you need to compile code referencing the Vector API.

## 4. Writing a benchmark comparing a scalar loop and the Vector API

We use the same array-processing kernel:

\[
out[i] = \alpha \times a[i] + b[i]
\]

Both implementations receive identical data, use the same array length, and write into a pre-allocated output array. Array allocation and data initialization live in `@Setup(Level.Trial)`, outside the measured region. The result is returned from the benchmark method for JMH to consume, preventing the JVM from eliminating unobserved writes.

Create `src/main/java/example/benchmark/VectorKernelBenchmark.java`:

```java
package example.benchmark;

import java.util.concurrent.TimeUnit;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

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

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3,
      jvmArgsAppend = {"--add-modules=jdk.incubator.vector"})
public class VectorKernelBenchmark {

    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    @Param({"1024", "16384", "1048576"})
    public int size;

    private float[] a;
    private float[] b;
    private float[] out;
    private float alpha;

    @Setup(Level.Trial)
    public void setup() {
        a = new float[size];
        b = new float[size];
        out = new float[size];
        alpha = 1.25f;

        for (int i = 0; i < size; i++) {
            a[i] = (i % 1009) * 0.125f - 40.0f;
            b[i] = (i % 257) * -0.0625f;
        }
    }

    // Baseline: ordinary Java loop; the JIT may still auto-vectorize this loop.
    @Benchmark
    public float[] scalarLoop() {
        for (int i = 0; i < size; i++) {
            out[i] = alpha * a[i] + b[i];
        }
        return out;
    }

    // Explicit SIMD: Vector API with the platform's preferred species.
    @Benchmark
    public float[] vectorApi() {
        int upperBound = SPECIES.loopBound(size);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(alpha).add(vb).intoArray(out, i);
        }

        // Remaining elements are handled using the same scalar formula.
        for (; i < size; i++) {
            out[i] = alpha * a[i] + b[i];
        }
        return out;
    }
}
```

The annotations configuring measurement:

| Annotation | Role in the example |
| --- | --- |
| `@State(Scope.Thread)` | Each benchmark thread gets its own arrays, avoiding multiple threads writing to one output array |
| `@Param` | Runs the same benchmark across multiple data sizes |
| `@Setup(Level.Trial)` | Allocates and initializes arrays once per trial, before warm-up and measurement |
| `@Warmup` | Runs 5 iterations of 1 second each to warm up the JVM |
| `@Measurement` | Records 8 iterations of 1 second each after warm-up |
| `@Fork(3)` | Runs 3 independent JVM forks to reduce dependence on a single process |
| `@BenchmarkMode(Mode.Throughput)` | Measures how many kernel executions complete per second |
| `@OutputTimeUnit` | Displays throughput per second |

`@Fork` appends `--add-modules=jdk.incubator.vector` to child JVMs spawned by JMH. The JVM running JMH itself also needs this module because the benchmark class references `FloatVector`.

The example chooses `Mode.Throughput` to observe kernel completions per second. If the question is average time per execution, switch to `Mode.AverageTime` and pick a unit such as microseconds or milliseconds. Define the metric before comparing and do not compare scores from two different benchmark modes as if they shared the same unit.

## 5. Compiling and running the benchmark on JDK 27

Ensure `java`, `javac`, and Maven all use JDK 27. Verify before building:

```bash
java -version
javac -version
mvn -version
```

Build the benchmark jar:

```bash
mvn clean verify
```

Run all benchmarks in the class across all three data sizes:

```bash
java --add-modules jdk.incubator.vector \
  -jar target/benchmarks.jar '.*VectorKernelBenchmark.*' \
  -p size=1024,16384,1048576 \
  -rf json \
  -rff target/vector-jdk27-results.json
```

JMH takes warm-up, measurement, and fork settings from the class annotations. You can override parameters at runtime, for example:

```bash
java --add-modules jdk.incubator.vector \
  -jar target/benchmarks.jar '.*VectorKernelBenchmark.*' \
  -wi 8 -w 2s -i 10 -r 2s -f 5 \
  -p size=1048576 \
  -rf json -rff target/vector-long-run.json
```

The second command increases warm-up to 8 iterations × 2 seconds, measurement to 10 iterations × 2 seconds, and runs 5 forks. This is a longer experimental configuration, not optimal settings for every kernel. Increase durations when results remain unstable or the workload needs longer to reach steady state.

## 6. Understanding warm-up, measurement, and fork

A JMH trial consists of setup, warm-up, measurement, and teardown. Warm-up iterations execute the benchmark method identically to measurement iterations without counting toward the final score. A fork is a separate JVM process, giving each run an independent JIT profile, heap, and runtime state.

| Phase | Goal | What to avoid |
| --- | --- | --- |
| Setup | Create data and allocate structures used in the benchmark | Placing expensive initialization inside the measured method |
| Warmup | Let the JIT gather profiles and optimize code paths | Measuring immediately after JVM startup |
| Measurement | Collect multiple samples after warm-up | Picking the single fastest run as the result |
| Fork | Repeat trials in independent JVMs | Using a single JVM and drawing broad conclusions |

Do not call the kernel millions of times in a manual loop inside a benchmark method to "reduce call overhead." The JIT may unroll, merge, or transform the loop in ways that distort the measurement unit. Let JMH invoke the benchmark method repeatedly and use data size parameters to vary the work per invocation.

Warm-up does not always reach steady state after exactly five iterations. Inspect per-iteration scores, try increasing warm-up and forks, and check whether the workload has startup phases or data mutations over time. If scores continue drifting up or down across iterations, investigate the root cause rather than blindly increasing iteration counts.

## 7. Running on the actual target hardware

A benchmark on a development laptop does not reliably represent a deployment server. The Vector API picks species based on the running platform; SIMD instruction execution depends on the CPU, OS, JDK build, and runtime configuration.

Before each measurement campaign, record at least:

- CPU model, architecture, core/vCPU count, and supported vector instruction sets (e.g., AVX2, AVX-512, or NEON).
- Operating system, kernel or build version, bare-metal/VM/container environment, and container CPU limits.
- Full JDK 27 version, vendor, build number, JVM flags, GC, and heap configuration.
- Selected species, lane count, and vector size in bits.
- Data sizes, thread count, warm-up/measurement/fork configuration, and benchmark code commit.
- Power/performance mode, thermal throttling state, and background load during measurement.

You can print runtime info before running benchmarks with a small diagnostic program:

```java
import jdk.incubator.vector.FloatVector;

public class VectorEnvironment {
    public static void main(String[] args) {
        var species = FloatVector.SPECIES_PREFERRED;

        System.out.println("Java runtime: " + Runtime.version());
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("OS: " + System.getProperty("os.name"));
        System.out.println("Architecture: " + System.getProperty("os.arch"));
        System.out.println("Available processors: "
                + Runtime.getRuntime().availableProcessors());
        System.out.println("Preferred species: " + species);
        System.out.println("Vector bits: " + species.vectorBitSize());
        System.out.println("Lanes: " + species.length());
    }
}
```

Run the diagnostic program with the incubator module:

```bash
javac --add-modules jdk.incubator.vector -d out \
  src/VectorEnvironment.java

java --add-modules jdk.incubator.vector \
  -cp out VectorEnvironment
```

`SPECIES_PREFERRED` is selected based on the current platform; do not hard-code results observed on one machine into general algorithms. The Vector API has a fallback scalar implementation if an operation cannot be compiled into suitable vector instructions. Thus, code can still run correctly without necessarily speeding up on every CPU.

When measuring on the target machine, avoid running heavy concurrent workloads. On machines with dynamic frequency scaling, record the power mode and temperature/frequency if monitoring tools are available. Do not pin affinity or disable power-saving features if the actual production environment does not do so; change them only when evaluating that specific operational configuration and document it.

The example uses `Scope.Thread` so each thread has its own inputs and output. Start with one benchmark thread to understand single-thread performance; if the real application runs multiple workers, also run `-t` matching the expected worker count. As thread count grows, total working set and memory bandwidth rise too; aggregate throughput may saturate even as per-thread throughput drops.

## 8. Choosing data sizes and understanding caches

The example uses three sizes:

| `size` | Size of one `float` array | Observation goal |
| ---: | ---: | --- |
| 1,024 | approx. 4 KiB | Small workload, data can fit in CPU-near cache |
| 16,384 | approx. 64 KiB | Medium workload, may exceed L1 depending on CPU |
| 1,048,576 | approx. 4 MiB | Large workload, may hit higher-level caches and memory bandwidth limits |

The benchmark uses two input arrays and one output array, so the total working set is roughly three times the size of one array, excluding object headers and other data. Cache sizes vary by CPU model; do not hard-code specific sizes to L1, L2, or LLC. Pick additional sizes matching your application's actual data distribution.

In this benchmark, each element reads two `float`s and writes one `float`, equaling at least about 12 bytes of logical data per element. Given measured throughput `opsPerSecond`, you can estimate logical bandwidth:

\[
\text{bytesPerSecond} \approx
\text{opsPerSecond} \times \text{size} \times 12
\]

This is only a logical data estimate. Actual bus/cache traffic can differ due to write-allocate, cache lines, prefetching, reuse, and memory mechanisms. Do not use this figure in place of hardware performance counters when analyzing physical bandwidth.

If production workloads reuse a small data region, a hot-cache benchmark can be representative. If workloads scan large datasets or constantly changing inputs, add large working-set or multi-dataset scenarios to avoid measuring only overly favorable cache hits.

## 9. Reading results and calculating speedup

JMH prints the score along with its error and unit. With `Mode.Throughput`, a higher score means more invocations per second. You can calculate the speedup of the Vector API over the Java loop:

\[
\text{speedup} =
\frac{\text{throughput}_{vector}}{\text{throughput}_{loop}}
\]

Hypothetical example:

| Implementation | Throughput |
| --- | ---: |
| Java loop | 8,000 ops/s |
| Vector API | 12,000 ops/s |

The speedup is `12,000 / 8,000 = 1.5x`. This is purely an illustrative calculation, not a measured result or performance promise for the Vector API.

When reading reports:

- Compare across the exact same `size`, JDK, CPU, flags, forks, and benchmark mode.
- Inspect both score and error/confidence interval; differences smaller than measurement noise may be meaningless.
- Check stability across forks. An outlier fork may reflect background load, thermal shifts, or GC events.
- Save JSON/CSV outputs for comparing future commits and JDKs; do not copy only the best number into a report.
- Re-measure multiple times on target hardware and document every environment change.
- Verify correctness independently before accepting an optimization.

Do not report only a speedup percentage. Include data sizes, absolute throughput or latency, error bounds, hardware, JDK, and benchmark configuration so others can interpret the results.

## 10. Scalar loops can also be JIT-vectorized

The benchmark name `scalarLoop` describes element-by-element source code; it does not assert that the CPU actually executes each operation as a scalar instruction. HotSpot can automatically vectorize certain ordinary Java loops. Thus, the comparison here answers a practical question: *is writing a kernel with the Vector API better than a Java loop that the JIT is allowed to optimize?*

Do not disable auto-vectorization in the main benchmark just to weaken the baseline. If the research goal is to inspect which instructions the JIT generated, use a profiler or examine assembly as a separate diagnostic step. On suitable Linux/JDK setups, JMH includes the `perfasm` profiler; the profiler requires `perf` permissions and corresponding system tools. Check available profilers with `-lprof` and read the profiler's documentation before using it.

The Vector API also does not guarantee every operation has optimal SIMD instructions on every CPU. Unsupported shapes may fall back to a scalar implementation; preferred species help pick a better-suited shape. Complex operations, non-contiguous data, unpredictable branches, or memory-bandwidth-bound kernels may not scale with lane count.

## 11. Mistakes that skew benchmarks

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring right after JVM startup | Measures startup overhead and unoptimized code | Use JMH warm-up iterations |
| Running only one fork | Results depend on a single JVM's profile and state | Use multiple independent forks |
| Computing and discarding the result | JIT may eliminate unobserved work | Return the result or use JMH `Blackhole` |
| Using easily deduced constant inputs | JIT may constant-fold or hoist calculations | Keep data in state, initialize in setup, verify representativeness |
| Allocating arrays inside the benchmark method | Measures allocator/GC instead of just the kernel | Allocate in `@Setup(Level.Trial)` unless production allocates every call |
| Manually looping millions of times inside the benchmark method | JIT may merge/transform loops and distort measurement units | Let JMH repeat benchmark invocations |
| Testing only one array size | Conclusions fail to represent other working sets | Use multiple `@Param` values spanning caches and large data |
| Running on a different machine than deployment | Species, CPU, cache, and clock frequencies differ | Measure on target hardware and record the environment |
| Machine is hot or under background load | CPU frequency and runtimes fluctuate | Let the machine stabilize, monitor thermals, reduce background load |
| Comparing two different JVM configurations | Cannot tell if difference came from code or flags | Keep JDK, GC, heap, and JVM options constant |
| Comparing floating-point numbers with `==` when operation order differs | May report false failures even within acceptable tolerance | Set tolerance per numerical requirements and test edge data |

Do not add `System.out.println`, logging, random generation, or unnecessary allocations inside the benchmark method. Such operations alter the workload and can dominate measured time.

## 12. Using profilers to find root causes

When the Vector API is slower or shows no improvement, identify where the kernel is bottlenecked before modifying code. Try appropriate JMH profilers:

- `-prof gc`: tracks allocation rate and GC activity; helpful when a benchmark accidentally allocates in the measured region.
- `-prof perfasm`: on Linux environments supporting `perf`, inspects assembly and related counters to verify whether vector instructions are emitted.
- Other profilers: list them with `-lprof`; availability depends on OS, permissions, and installed tools.

Profilers add overhead and can affect scores. Use profilers to explain behavior, then re-run benchmarks without profilers for primary performance reporting. Never compare scores from a profiled run against an unprofiled run.

## 13. When to adopt the Vector API in an application?

Consider introducing a Vector API kernel into an application only when all of the following conditions are met:

1. The kernel is a hotspot identified by profiling the real application, rather than optimizing code with little overall impact.
2. JMH benchmarks show repeatable gains on target hardware with representative data.
3. Numerical results satisfy contracts for precision, overflow, NaN, infinity, and reduction order.
4. A fallback or suitable deployment strategy exists for platforms lacking the required vector instructions.
5. The team accepts the compatibility risk of an incubator module and plans to re-verify when upgrading the JDK.

JDK 27 still marks `jdk.incubator.vector` as an incubating API under JEP 537. For software requiring long-term API stability, keep the Vector API boundary internal to the implementation and do not expose incubator types in public APIs. If gains are not yet proven, a plain Java loop is simpler and can still be optimized by the JIT.

## 14. Checklist for a reproducible benchmark report

- [ ] Use a properly configured JMH project with its annotation processor.
- [ ] Compiler and JVM forks all run on JDK 27 with the `jdk.incubator.vector` module added.
- [ ] Warm-up, measurement, forks, and benchmark mode are explicitly documented.
- [ ] Data is generated outside the measured region and represents real workloads.
- [ ] Both a baseline Java loop and a Vector API implementation with the same contract are included.
- [ ] The benchmark consumes results; no unintended dead-code elimination or constant folding occurs.
- [ ] Multiple data sizes are tested and trailing elements are handled properly.
- [ ] Executed on target hardware under recorded load/thermal conditions.
- [ ] JSON/CSV results and metadata (JDK, CPU, OS, species, JVM flags, commit) are saved.
- [ ] Correctness is verified independently; do not rely solely on benchmark scores.
- [ ] Re-measured without profilers after completing diagnostics.

## References

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): twelfth incubator status in JDK 27.
- [JDK 27 Release Notes — Vector API](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms the Vector API is an incubating API in JDK 27.
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): performance notes, fallback scalar implementation, and guidance on selecting preferred species.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): lanes, shapes, species, SIMD, and compatibility requirements between vectors.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `SPECIES_PREFERRED`, `length`, `vectorBitSize`, and `loopBound`.
- [OpenJDK JMH project](https://github.com/openjdk/jmh): setting up benchmark projects, archetypes, and JMH execution recommendations.
- [JMH Sample 08: Dead-Code Elimination](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java): consuming results to prevent computation elimination.
- [JMH Sample 10: Constant Folding](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java): avoiding benchmark inputs that may be constant-folded.
- [JMH Sample 11: Loops](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_11_Loops.java): reasons to avoid hand-rolling loops inside benchmark methods.
- [JMH Sample 35: Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java): using profilers and limitations when interpreting results.
- [Maven Central — `org.openjdk.jmh:jmh-core`](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core): checking released JMH versions.
