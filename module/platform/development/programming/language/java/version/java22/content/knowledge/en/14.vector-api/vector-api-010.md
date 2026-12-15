# Evaluating Hardware Support, JIT Compilation, and Fallback Execution Paths

## 1. Scope and Objectives

This lesson belongs to the **Vector API** chapter in the Java 22 module. The objective is to evaluate whether a vector computation runs correctly on the target deployment environment, gets compiled by the JIT into SIMD instructions, and delivers practical benefits.

Java 22 provides the seventh incubator round of the Vector API under JEP 460; the API had already appeared in earlier Java releases. As of the reference date **November 25, 2026**, JDK 27 release notes still record the Vector API in its twelfth incubator round, JEP 537. Consequently, the principles regarding SIMD, species selection, JIT compilation, and fallbacks remain useful in modern Java; this API should not be described as a finalized standard API. Sources: [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html), [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

The examples use APIs available in JDK 22: `FloatVector`, `VectorSpecies`, `SPECIES_PREFERRED`, `loopBound`, and lane-wise operations. When moving to a newer JDK, recompile and re-verify API contracts on the target version since it remains an incubator module.

After this lesson, you will be able to:

- Distinguish correctness, SIMD instruction generation, and application performance.
- Explain the impact of CPU, execution environment, and the JIT compiler.
- Design loops without hardcoding lane counts and safely handle trailing elements.
- Distinguish library-level fallback from application-managed algorithmic selection.
- Gather evidence from compilation logs, machine code, and controlled measurements.

## 2. What Questions Are Involved in "Vector API Support"?

SIMD, short for *Single Instruction, Multiple Data*, allows a single instruction to perform the same operation across multiple data elements. For example, a vector of eight `float` lanes can express eight independent multiplications. Lanes are not eight Java threads or eight CPU cores; nor does the Vector API automatically offload computation to a GPU.

To evaluate an environment, separate the following four questions:

| Question | What to check | Conclusion you can draw |
| --- | --- | --- |
| Can the program load the API? | Runtime includes `jdk.incubator.vector` and the module is resolved | API classes can be used |
| Is the computation correct? | Inputs, array bounds, element types, arithmetic rules | Algorithm satisfies output requirements |
| Is the kernel executed with SIMD? | Operations, species, compiler, generated machine code | Vector instructions are used in the code section of interest |
| Is the application faster? | Representative benchmarks and end-to-end measurement | Performance gain exists under measured conditions |

**Kernel** here refers to a small computational routine invoked repeatedly, such as transforming elements in an array.

For example, a JVM can load the Vector API and compute all results accurately while using a scalar implementation for an operation. Conversely, a kernel might emit SIMD instructions while total request latency barely changes if the request spends most of its time waiting on a database.

The API is designed to execute correctly even when the platform lacks dedicated SIMD hardware; you cannot deduce from correctness alone that the platform will see performance gains. Source: [Vector — Hardware Platform Dependencies](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html#hardware-platform-dependencies-and-limitations).

## 3. Evaluating Hardware and Deployment Environments

### 3.1. Evaluate the Combination, Not Just the CPU Name

The unit to evaluate is a combination:

`CPU + OS or VM + JDK build + JVM flags + data type + operation + species`.

Instruction families such as AVX on x64 and NEON on AArch64 are typical examples of SIMD hardware targeted by the Vector API. However, having a SIMD feature in a CPU's name does not prove every API operation maps directly to hardware. Source: [jdk.incubator.vector module description in JDK 22](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/module-summary.html).

When documenting a deployment profile, record:

| Information | Reason to record |
| --- | --- |
| CPU model and architecture | Two machines of the same architecture can differ in features and execution behavior |
| OS, hypervisor, and container environment | Guest environments may expose a different CPU feature set or resource limits |
| JDK vendor, version, and build | Identical source code can optimize differently across builds |
| JVM mode and startup flags | Flags restricting compilation or altering features can affect the kernel |
| Element count, data type, and data layout | Actual cost depends on data volume and access patterns |
| Thread count, CPU quotas, and concurrent load | Isolated run results can differ from service load |

This profile enables reproducible measurements. It does not replace inspecting machine code or running benchmarks.

### 3.2. Choosing an Appropriate Species

A `VectorSpecies<Float>` describes element type and vector shape. The common starting point is:

```java
private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` represents the platform's preferred choice. `VectorSpecies.ofPreferred` selects a shared shape supporting the lane types; the API also defines the largest shape for a specific element type. Thus, "preferred" does not mean larger shapes do not exist. Source: [VectorSpecies.ofPreferred in JDK 22](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html#ofPreferred(java.lang.Class)).

With 32-bit `float` lanes, the size relationship is:

| Logical vector size | Number of `float` lanes |
| ---: | ---: |
| 128 bits | 4 |
| 256 bits | 8 |
| 512 bits | 16 |

This table shows only the relationship between bit width and lane count. It does not indicate which size your machine selects or how many times faster execution will be.

Practical consequences:

- Use `SPECIES.length()` as the loop step.
- Use `SPECIES.loopBound(n)` to identify the full-vector data range.
- Do not hardcode a stride of 8 or 16 just because your current development machine returns that value.
- Keep the species constant within a kernel; `static final` makes that choice explicit.

Do not assume that picking `SPECIES_512` on a machine optimized only for 256-bit vectors will automatically split into two 256-bit instructions. The API's performance notes describe cases where unsuitable shapes fall back to scalar execution. Using the preferred species is an appropriate starting point for code targeting multiple platforms. Source: [Vector API Performance Notes JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html#performance-notes).

### 3.3. Species Metadata Is Not a Performance Certificate

These diagnostic expressions are useful:

```java
System.out.println("VM: " + System.getProperty("java.vm.name"));
System.out.println("JDK: " + Runtime.version());
System.out.println("Arch: " + System.getProperty("os.arch"));
System.out.println("Shape: " + SPECIES.vectorShape());
System.out.println("Bits: " + SPECIES.vectorBitSize());
System.out.println("Lanes: " + SPECIES.length());
```

Seeing `Lanes: 8` tells you how arrays are partitioned for that species. It does not tell you whether a specific operation is intrinsified, whether the kernel is hot enough, or whether memory access dominates execution time.

Similarly, checking `os.arch` as a string only reveals the architecture reported by the JVM. It should not be used as the sole condition for deciding whether to run a performance-critical kernel.

## 4. How Does the JIT Turn Vector Computations into Machine Code?

### 4.1. Roles of `javac` and the JIT

`javac` compiles Java source code into bytecode. Writing `va.mul(scale).add(vb)` does not mean the `.class` file already contains fixed AVX or NEON instructions.

In standard HotSpot, code may pass through interpretation and profiling compilation tiers before reaching higher optimization levels. Tiered compilation combines fast startup with deep optimization of frequently executed code. Source: [HotSpot — Tiered Compilation](https://docs.oracle.com/en/java/javase/22/vm/java-hotspot-virtual-machine-performance-enhancements.html#GUID-95603844-3F33-444C-AF3E-22868D3C97F9).

In the HotSpot implementation in JDK 22, Vector API intrinsics reside in the C2 optimizing compiler branch. The source checks the combination of operation, element count, and lane type before generating the corresponding vector representation. That is why you must examine specific kernels rather than relying on a single global "machine supports vectors" flag. Source: [OpenJDK 22 — vectorIntrinsics.cpp](https://raw.githubusercontent.com/openjdk/jdk/jdk-22-ga/src/hotspot/share/opto/vectorIntrinsics.cpp).

One way to visualize the pipeline is:

```text
Java code using Vector API
             |
             v
          Bytecode
             |
             v
Interpreter / profiled compiled code
             |
             v
JIT optimizes kernel when eligible
             |
             +--> Maps supported operations to SIMD
             |
             +--> Keeps or uses fallback implementation
```

This is a conceptual diagram. Not every method strictly passes through every box in the same sequence; the JVM can recompile or continue executing a loop in already-optimized code.

### 4.2. Cold Start vs. Steady State

Two different performance questions are:

- **Cold start:** how quickly does a task finish right after the JVM starts?
- **Steady state:** what speed does the kernel achieve after the JVM has gathered profiles and optimized it?

A CLI tool running once over a few kilobytes of data may finish before optimization costs are amortized. A service processing millions of arrays may see clear benefits from the same kernel.

Running once and timing with `System.nanoTime()` struggles to separate class loading, initialization, compilation, and computation costs. Choose measurements matching real usage patterns; long warmups only answer steady-state questions.

With HotSpot C1/C2, flags like `-Xint` or `-XX:TieredStopAtLevel=1` alter conditions for JIT optimization. You can use custom flags for investigation, yet their numbers do not represent a service running under default settings.

### 4.3. Code Structure That Helps the JIT

Keep computation loops tight, use concrete vector types, and hoist input validation outside the loop. Store primary data in primitive arrays; keep intermediate vector values in local variables.

Example:

```java
var input = FloatVector.fromArray(SPECIES, values, offset);
var result = input.mul(scale);
result.intoArray(output, offset);
```

With a chain like this, the JIT has an opportunity to optimize intermediate values within the kernel. If vectors are passed across many abstraction layers, stored in `List<FloatVector>`, or held in object fields, re-evaluate boxing/materialization overhead and optimization behavior. The API notes warn that storing vectors in fields or array elements can incur performance risks. Source: [Vector API Performance Notes JDK 22](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html#performance-notes).

This is guidance for designing measurable, observable kernels. It does not guarantee the JIT will eliminate every allocation in every scenario.

## 5. Three Kinds of Fallback Execution Paths

### 5.1. API Implementation Fallback

When an operation is not compiled into vector instructions, the default implementation can execute the operation in scalar code. This mechanism sits beneath the API call, preserving program execution. The package documentation states that default scalar implementations exist for every operation. Source: [Vector API Performance Notes](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html#performance-notes).

Understand the exact scope:

- A kernel with multiple operations may have different parts optimized differently.
- One API call does not always correspond to one machine instruction.
- The fallback preserves operation semantics per the API contract; it does not guarantee identical cost to a hand-written scalar loop.
- Input errors such as invalid arrays or out-of-bounds accesses remain bugs to fix.

A well-optimized `mul` does not prove that a shuffle, conversion, or math function has the same mapping quality.

### 5.2. Algorithmic Scalar Tail

Suppose a species has eight lanes and an array has 19 elements:

```text
Indices:        0 ... 7 | 8 ... 15 | 16 17 18
Processing:     vector  | vector   | scalar tail
```

The last three elements do not fill a full vector. Processing them with scalar code is an algorithmic design choice, even when hardware SIMD support is strong. It is not a sign of hardware failure.

Another option is using a mask for the final chunk. In that case, the mask must be applied to the loads and stores requiring bounds protection; masking only the store does not make an out-of-bounds read valid.

There is no rule that every platform prefers a masked tail. For simple kernels, an unmasked main loop with a scalar tail is easy to start with; compare against a masked variant if needed. The package documentation illustrates both approaches and notes the cost of using masks in every iteration. Source: [Loops and Tail Elements in Vector API JDK 22](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

### 5.3. Application-Selected Fallback

An application can maintain two implementations and select one before entering the loop:

- Use scalar when the array is smaller than a measured threshold.
- Use vector when the workload and environment are suitable.
- Allow disabling the vector branch via operational configuration for investigation or rollback.

This threshold is an **application performance policy**. It is not hardware detection, and there is no fixed constant valid across all CPUs.

For instance, `minVectorLength = 256` is meaningful only when measurements on the target workload support that choice. Do not copy a number from another machine and treat it as a property of the Vector API.

### 5.4. Missing Module Is Not an Arithmetic Fallback

Distinguish failing to emit SIMD instructions from a runtime lacking the `jdk.incubator.vector` module.

If the JVM cannot resolve a required module, the program may fail to start. If a class directly references vector types that cannot be loaded, an `if` branch inside that class cannot materialize the missing module.

To ship an application that runs on runtimes both with and without the vector module, keep the scalar path independent of Vector API types and isolate the vector implementation as an optional component. Component selection must occur before loading vector-dependent classes. This is a packaging and class-loading concern, separate from choosing a kernel by array size.

## 6. Complete Example: Transforming Two `float` Arrays

Consider the element-wise computation:

```text
out[i] = a[i] * scale + b[i]
```

The example below provides three entry points:

1. `affineScalar`: reference implementation using a standard loop.
2. `affineVector`: main loop using Vector API, scalar tail.
3. `affine`: dispatches based on configuration and caller-supplied threshold.

Save the learning example as `VectorReadinessDemo.java`:

```java
package demo;

import java.util.Arrays;
import java.util.Objects;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorReadinessDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private VectorReadinessDemo() {
    }

    private static void validate(float[] a, float[] b, float[] out) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(out, "out");
        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException(
                    "a, b and out must have equal lengths");
        }
    }

    public static void affineScalar(
            float[] a, float[] b, float[] out, float scale) {
        validate(a, b, out);

        for (int index = 0; index < a.length; index++) {
            out[index] = a[index] * scale + b[index];
        }
    }

    public static void affineVector(
            float[] a, float[] b, float[] out, float scale) {
        validate(a, b, out);

        int index = 0;
        int bound = SPECIES.loopBound(a.length);
        int step = SPECIES.length();

        for (; index < bound; index += step) {
            var left = FloatVector.fromArray(SPECIES, a, index);
            var right = FloatVector.fromArray(SPECIES, b, index);
            var transformed = left.mul(scale).add(right);
            transformed.intoArray(out, index);
        }

        for (; index < a.length; index++) {
            out[index] = a[index] * scale + b[index];
        }
    }

    public static void affine(
            float[] a, float[] b, float[] out, float scale,
            boolean vectorEnabled, int minVectorLength) {
        if (minVectorLength < 0) {
            throw new IllegalArgumentException(
                    "minVectorLength must be non-negative");
        }
        Objects.requireNonNull(a, "a");

        if (vectorEnabled && a.length >= minVectorLength) {
            affineVector(a, b, out, scale);
        } else {
            affineScalar(a, b, out, scale);
        }
    }

    public static void main(String[] args) {
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("JDK: " + Runtime.version());
        System.out.println("Arch: " + System.getProperty("os.arch"));
        System.out.println("Shape: " + SPECIES.vectorShape());
        System.out.println("Bits: " + SPECIES.vectorBitSize());
        System.out.println("Lanes: " + SPECIES.length());

        int count = SPECIES.length() * 3 + 1;
        float[] a = new float[count];
        float[] b = new float[count];
        float[] expected = new float[count];
        float[] actual = new float[count];

        for (int index = 0; index < count; index++) {
            a[index] = (index % 31) - 15.25f;
            b[index] = (index % 19) - 9.5f;
        }

        float scale = 1.25f;
        affineScalar(a, b, expected, scale);
        affineVector(a, b, actual, scale);

        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Vector result differs from scalar");
        }

        // Threshold 0 illustrates branch selection, not a tuning recommendation.
        affine(a, b, actual, scale, true, 0);
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Selected vector result differs");
        }

        affine(a, b, actual, scale, false, 0);
        if (!Arrays.equals(expected, actual)) {
            throw new AssertionError("Selected scalar result differs");
        }

        System.out.println("Result check: OK");
        System.out.println("Elements: " + count);
        System.out.println("Scalar tail: " + (count % SPECIES.length()));
    }
}
```

Compile and run with the JDK being evaluated:

```powershell
javac --add-modules jdk.incubator.vector -d out VectorReadinessDemo.java
java --add-modules jdk.incubator.vector -cp out demo.VectorReadinessDemo
```

These commands are for running the example in a practice directory. Using the incubating Vector API alone does not require `--enable-preview`; the key flag here is `--add-modules`. If the program uses other preview features, configure them accordingly.

For applications using the Java Module System, declare the corresponding dependency in the module descriptor:

```java
requires jdk.incubator.vector;
```

### 6.1. Key Takeaways from the Example

`loopBound` partitions the range into full-vector chunks and remaining elements. The code assumes no fixed lane count. For an empty array, neither loop executes; for an array shorter than one vector, all work falls in the scalar tail.

The example deliberately uses `3 * lanes + 1` elements to exercise tail data. This small size demonstrates correctness; it is not suitable for drawing speed conclusions.

`vectorEnabled` illustrates an operational toggle. Even when `false` is passed, the example class still depends on the Vector API via the `SPECIES` field; it is not an implementation for runtimes lacking the module.

Checking with `Arrays.equals` verifies only these specific finite examples. It does not prove every input of a numeric algorithm yields bit-identical results.

### 6.2. Keep the Arithmetic Contract Explicit

The example uses `mul(...).add(...)` to mirror the multiply-then-add sequence of the scalar implementation. Do not arbitrarily substitute `fma` if the requirement is preserving the rounding of two separate operations.

For other algorithms, before comparing performance, determine:

- Must results match bit-for-bit or stay within an error tolerance?
- Is special handling needed for `NaN`, infinities, and signed zeros?
- Is there a reduction that changes addition grouping?

For instance, accumulating across vector lanes can have a different association order from a scalar loop. When tolerance is allowed, state the acceptance criteria explicitly; when bit-exactness is required, that requirement constrains algorithm selection.

## 7. Measuring Performance with JMH

### 7.1. Comparing Equal Workloads

A "scalar" baseline in Java code merely means not writing the Vector API directly. The JIT can still auto-vectorize a suitable loop. Therefore, the practical question is:

> Does writing the Vector API explicitly improve results over the ordinary implementation on the same JVM and deployment configuration?

Do not disable baseline optimizations and use those numbers to claim operational gains.

To make measurements meaningful, draw data from benchmark state, include warmup, run multiple independent JVM forks, and ensure outputs are observed. Official JMH samples explain the hazards of dead-code elimination, constant folding, and profile pollution across benchmarks sharing a JVM. Sources: [JMH — DeadCode](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java), [JMH — ConstantFold](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java), [JMH — Forking](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java).

### 7.2. Illustrative Benchmark

In a JMH project configured with `jmh-core` and the `jmh-generator-annprocess` annotation processor, add the class below. The project needs `demo.VectorReadinessDemo` from the previous section and the vector module enabled at compile time.

```java
package bench;

import demo.VectorReadinessDemo;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(value = 3, jvmArgsAppend = {
        "--add-modules=jdk.incubator.vector"
})
public class VectorKernelBenchmark {
    @Param({"15", "16", "17", "1024", "1048576"})
    public int size;

    private float[] a;
    private float[] b;
    private float[] out;
    private float scale;

    @Setup(Level.Trial)
    public void prepare() {
        a = new float[size];
        b = new float[size];
        out = new float[size];
        scale = 1.25f;

        Random source = new Random(2026);
        for (int index = 0; index < size; index++) {
            a[index] = source.nextFloat() * 2.0f - 1.0f;
            b[index] = source.nextFloat() * 2.0f - 1.0f;
        }
    }

    @Benchmark
    public void scalar(Blackhole sink) {
        VectorReadinessDemo.affineScalar(a, b, out, scale);
        sink.consume(out);
    }

    @Benchmark
    public void vector(Blackhole sink) {
        VectorReadinessDemo.affineVector(a, b, out, scale);
        sink.consume(out);
    }
}
```

The output array resides in benchmark state and is passed to `Blackhole`. Allocation and data generation sit outside the measured path. Output verification should be performed separately beforehand, not by comparing entire arrays inside every benchmark invocation.

The sizes 15, 16, and 17 are merely an illustrative dataset. On the target machine, include lengths `L - 1`, `L`, `L + 1`, `3L + 1` with `L = SPECIES.length()`, along with actual application sizes.

If the project packages the benchmark into `target/benchmarks.jar`, run:

```powershell
java --add-modules jdk.incubator.vector -jar target/benchmarks.jar "bench.VectorKernelBenchmark.*"
```

`@Fork` passes the module to the child measurement JVMs. Do not configure only the outer launcher JVM and forget the forked processes.

This benchmark invokes a kernel over the whole array. The `ns/op` figure is the time per full-array invocation, not per element. To convert to time per element, divide by the corresponding `size`.

Do not wrap the kernel in thousands of inner loop iterations inside the benchmark method just to shrink numbers. JMH already manages invocation loops; manual loops can alter how the JIT optimizes the work. Source: [JMH — Loops](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_11_Loops.java).

### 7.3. What Should the Measurement Matrix Cover?

| Evaluation dimension | Cases to consider |
| --- | --- |
| Size | Small arrays, lane-count boundaries, common sizes, large arrays |
| Execution phase | Newly started JVM vs. warmed-up steady state |
| Environment | CPU classes and JDKs actually used in deployment |
| Thread count | Single thread and representative concurrent load |
| Memory | Reusing the same data vs. processing many distinct memory regions |
| Implementation | Standard loop, vector version, dispatch policy if any |
| Stability | Multiple forks, variance, and error bounds of results |

Reusing the exact same array may reflect cache-resident data. Production workloads streaming new arrays continuously can behave substantially differently; design corresponding measurements rather than extrapolating from a single case.

For throughput benchmarks, inspect operations per second. For latency, compare durations and appropriate distributions. Never mix two different metrics to compute a speedup ratio.

## 8. Gathering Evidence on JIT and Machine Code

### 8.1. Compilation Logs Are the Initial Observation Step

You can run a separate diagnostic pass of the benchmark and pass flags to the measurement JVMs:

```powershell
java --add-modules jdk.incubator.vector -jar target/benchmarks.jar "bench.VectorKernelBenchmark.vector" -p size=1048576 -jvmArgsAppend "--add-modules=jdk.incubator.vector -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining"
```

In HotSpot:

- `PrintCompilation` prints method compilation activity.
- `PrintInlining` reports inlining decisions.
- `UnlockDiagnosticVMOptions` enables diagnostic options that require it.

These options are described in the [JDK 22 `java` command documentation](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html).

Look for the kernel or the benchmark method containing the kernel after inlining. When using HotSpot C1/C2 with tiered compilation, tier 4 indicates C2 optimizing compilation; however, seeing a method compiled is not sufficient proof that the loop used SIMD.

These logs guide investigation. Run final performance measurements separately with clean logging settings so log-printing overhead does not taint results.

### 8.2. Machine Code Shows What the Loop Actually Does

To inspect further, ask HotSpot to print assembly for the method of interest, for example:

```text
-XX:+UnlockDiagnosticVMOptions
-XX:CompileCommand=print,demo.VectorReadinessDemo::affineVector
```

When using JMH, pass these flags to the forked JVMs as shown above. Printing readable assembly requires a disassembler compatible with the JVM and architecture, usually the `hsdis` library; on Windows x64, the documentation names `hsdis-amd64.dll`. Source: [java — PrintAssembly and CompileCommand](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html).

If the kernel is inlined, the optimized code may reside inside its caller. Therefore, not seeing a standalone compilation of `affineVector` does not mean the kernel was unoptimized.

When reading machine code, inspect how many elements the loop processes per step, vector load/store instructions, vector multiply/add instructions, and the tail path. A few SIMD instructions in setup or copying do not prove the main computation loop was vectorized.

Do not use `javap -c` to prove AVX or NEON usage: that tool displays bytecode, whereas JIT machine code is generated at runtime.

### 8.3. Strength of Evidence

| Evidence | What it confirms | What it does not yet confirm |
| --- | --- | --- |
| Program loads and runs | Module, classes, and tested inputs work | Whether SIMD was used or speed improved |
| Output matches baseline | Tested cases satisfy criteria | Correctness across the entire input domain |
| Species has multiple lanes | Vector data-partitioning configuration | Whether every operator uses hardware instructions |
| JIT log includes kernel or caller | Code section was compiled | Whether the main loop has optimal SIMD |
| Assembly shows SIMD loop | Vector instructions present in target kernel | How much faster the application will be |
| Representative benchmark | Gains and stability under measured conditions | Identical results on all machines and loads |

## 9. When SIMD Is Emitted Yet Performance Remains Low

### 9.1. The Kernel May Be Memory-Bound

For `out[i] = a[i] * scale + b[i]`, each element requires reading two `float` values and writing one `float` value. That is at least **12 bytes of logical data** per single multiplication and single addition, before accounting for cache and memory-bus traffic.

From the computation's own structure: if a kernel is already limited by data delivery speed, reducing arithmetic instructions does not guarantee proportional runtime reduction.

Reasonable experiments include fusing consecutive steps into a single pass, avoiding unnecessary intermediate arrays, and organizing data for favorable access patterns. Apply these only when preserving the algorithm contract and when measurements confirm a gain.

### 9.2. Lane Count Does Not Equal Speedup Factor

Suppose a kernel accounts for 20% of request time and that kernel speeds up fourfold. If everything else remains unchanged, the new time ratio is:

```text
0.80 + 0.20 / 4 = 0.85
```

The whole-request speedup factor is only about:

```text
1 / 0.85 ≈ 1.18x
```

This is a back-of-the-envelope illustration, not a Vector API measurement. It highlights the need to quantify the improvable share of work before investing in kernel optimization.

### 9.3. Investigation Guide

| Symptom | Hypothesis to check | Next step |
| --- | --- | --- |
| Slow on initial run | Class loading, initialization, or JIT dominates | Separate cold-start and steady-state measurements |
| Small arrays slower than baseline | Fixed overhead and tail are large relative to work | Measure threshold for scalar branch selection |
| Slow on only one CPU group | Different JDK build, available features, or CPU behavior | Record environment and inspect assembly on that group |
| One operator sharply slows down execution | Unfavorable mapping or fallback for that operator | Benchmark a smaller kernel isolating the suspect operation |
| SIMD emitted yet little speedup | Memory or other application components dominate | Profile the end-to-end processing flow |
| High variance across forks | System load or fluctuating resource conditions | Stabilize the environment and re-measure |
| Vector output differs from scalar | Arithmetic reordering, FMA, or bounds error | Clarify result contract before tuning |
| Module not found | Runtime or module-resolution configuration mismatch | Inspect packaging and launch commands |

Rows represent hypotheses to test, not definitive diagnoses from a single symptom.

## 10. Workflow for Adopting a Kernel in an Application

A practical workflow can follow this order:

1. **Define correctness.** Specify inputs, arithmetic, error tolerances, and write permissions.
2. **Maintain a clear baseline.** Keep a standard implementation to verify results and compare performance.
3. **Write a lane-count-adaptive kernel.** Use preferred species, a clean main loop, and a safe tail.
4. **Evaluate on target environments.** Record JDK build, CPU, JVM flags, and representative data.
5. **Measure in isolation and end-to-end.** Confirm kernel gains translate into application gains.
6. **Choose an operational policy.** Add size thresholds or scalar toggles only when warranted by data.
7. **Re-evaluate when environments change.** Changing JDKs, CPUs, or data-size distributions can shift the best choice.

For example, a batch-processing service runs across two server classes. If the kernel clearly improves only one class, policy can be configured per measured class instead of guessing from architecture names. When upgrading JDKs, re-verify both correctness and performance across those classes.

## 11. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| Vector API was first introduced in Java 22 | Java 22 provides the seventh incubator round |
| A CPU with AVX makes every operation fast | Evaluate lane type, operator, species, and JIT together |
| Preferred species is optimal for every algorithm | It is a useful platform-adaptive starting point; workloads still need measurement |
| 512-bit vectors are always better than 256-bit vectors | Benefit depends on environment, kernel, and bottlenecks |
| Lane count equals speedup multiplier | Memory costs, tails, and non-vector work still exist |
| A scalar tail shows the machine lacks SIMD support | It is simply how elements fewer than a full vector are handled |
| Disabling the vector branch lets code run without the module | Module dependency and class loading must be isolated separately |
| One correct run proves SIMD execution | Requires evidence from JIT logs or machine code |
| A `for`-loop baseline is guaranteed to be scalar-only | The JIT can auto-vectorize such loops |
| Incubator means the knowledge is obsolete | Distinguish API stability status from the value of the technique |

## 12. Consolidation Practice

Use the lesson's examples to carry out the following activities in a learning environment:

1. Record the JDK build, VM, architecture, bit width, and lane count of the preferred species.
2. Test empty arrays, arrays shorter than one vector, exact single-vector arrays, and arrays with tails; determine how many elements each loop processes.
3. Compare scalar against vector using JMH at sizes typical for a specific application.
4. Collect compilation logs and, when appropriate tools are available, inspect the loop in machine code.
5. Explain results across three layers: correctness, executed instructions, and performance.
6. Recommend either keeping a single implementation or adding a branch-selection policy, backing the argument with measurements from that environment.

A useful outcome of this exercise is an environment-and-measurement table accompanied by a clearly scoped conclusion, such as: "On this JDK build, this CPU class, and these array sizes, the vector kernel improves steady-state mean time; small arrays continue using the baseline per the measured threshold."
