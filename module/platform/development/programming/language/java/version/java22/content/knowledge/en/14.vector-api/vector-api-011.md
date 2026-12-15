# Exercise: Dot Product, Data Filtering, and Performance Comparison with Scalar Loops

## 1. Objectives and Version Scope

This hands-on exercise belongs to the **Vector API** chapter of module **JAVA_VERSION_JAVA22 — Learning features introduced in Java 22 that remain useful in modern Java**. You will implement two algorithms in both scalar and SIMD forms, verify correctness, and measure whether vectorization brings benefits on your machine.

In Java 22, the Vector API entered its seventh incubator round under JEP 460; the API had already appeared before Java 22. Therefore, do not treat every method in this exercise as a new feature added specifically in version 22. See the Vector API section in [Oracle's Java 22 release announcement](https://blogs.oracle.com/java/the-arrival-of-java-22).

**Reference date: November 25, 2026.** Java 27 still provides the Vector API in incubator status, in its twelfth round under JEP 537. The array, mask, and reduction techniques in this exercise remain relevant, yet the API is not yet a stable Java SE API. When changing JDKs, recompile, re-verify, and re-benchmark. See [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

Deliverables to achieve:

- Compute the dot product of two `float[]` arrays using a vector accumulator.
- Filter an array by `x > threshold`, packing results contiguously while preserving order.
- Correctly handle empty arrays, arrays shorter than one vector, and tails smaller than a full vector.
- Compare execution times using JMH and explain results based on actual measured data.

This is single-threaded SIMD: one operation acts on multiple data lanes. You do not need to spawn extra threads to use the kernels in this exercise. Speedup depends on hardware, the JVM, and the specific operations; see the [execution model in modern Vector API docs](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

## 2. Problem Statements and Input Contracts

### 2.1. Task A — Dot Product

Given two arrays of the same length `n`, compute:

```text
dot(a, b) = a[0] * b[0] + a[1] * b[1] + ... + a[n-1] * b[n-1]
```

Example:

```text
a = [1, 2, 3]
b = [4, 5, 6]

dot(a, b) = 32
```

Write two methods `dotScalar` and `dotVector` sharing the same contract:

| Condition | Requirement |
|---|---|
| Either array is `null` | Throw `NullPointerException` |
| Arrays have different lengths | Throw `IllegalArgumentException` |
| Both arrays are empty | Return `0.0f` |
| Data used in numerical checks | Finite, with controlled magnitude to avoid overflow |
| Precision | Checked against a stated error tolerance, not required to match bit-for-bit |

Do not scan every element for finiteness inside the kernel. The exercise datasets must satisfy this precondition; if a real application accepts arbitrary inputs, design explicit policies for `NaN`, infinities, and overflow separately.

### 2.2. Task B — Data Filtering and Output Compaction

Given an `input` array, `threshold`, and `output` buffer, keep every element satisfying `input[i] > threshold` in its original order.

```text
input     = [3, -1, 0, 5, 2]
threshold = 1

output[0..count) = [3, 5, 2]
count            = 3
```

Both `filterScalar` and `filterVector` must:

- Return the number of elements written, called `count`.
- Treat only `output[0..count)` as valid results.
- Leave the remainder `output[count..output.length)` untouched.
- Allocate no result array inside the kernel.
- Require `output.length >= input.length` and `input != output`.

Requiring capacity at least equal to the input length is a deliberate simplification for this exercise. It guarantees sufficient space even when all elements match. Identical array references are rejected to keep the contract clear; in-place filtering is not implemented here.

The `>` condition preserves Java semantics: values equal to the threshold are excluded; `NaN > threshold` is `false`; a `NaN` threshold makes all comparisons `false`. With threshold `0.0f`, both `+0.0f` and `-0.0f` are excluded. The Vector API's `GT` comparison expresses the same condition; see [Java 22 `VectorOperators`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

### 2.3. Task C — Performance Measurement

Design a benchmark to answer three questions:

1. Starting at what size does the vector version begin to show an advantage on your machine?
2. How does filtering behave when retaining 0%, 50%, or 100% of elements?
3. As array size grows, does speed continue to scale with SIMD or become memory-access bound?

Do not treat "SIMD must be faster" as a mandatory goal. A slower result that is measured accurately and explained soundly still completes the exercise.

## 3. Sketching the Algorithms Before Writing Code

### 3.1. Vector Width and Tail

Let `L` be the lane count of `FloatVector.SPECIES_PREFERRED`. Each vector iteration processes `L` `float` values.

```text
n = 2 * L + 3

[ L elements ][ L elements ][ 3 elements ]
     SIMD          SIMD         scalar
```

Use `SPECIES.loopBound(n)` to find the boundary where full vectors can be safely read. Once the vector loop ends, process the remaining indices with a scalar loop. Do not assume every machine has the same `L`, and do not replace `loopBound` with bit tricks requiring the lane count to be a power of two. See [`VectorSpecies.loopBound` and `indexInRange`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html#loopBound(int)).

### 3.2. Accumulate Lane-by-Lane, Then Reduce Once

The dot-product version follows three steps:

1. Load two data chunks.
2. Multiply lane-by-lane and add into a vector accumulator.
3. After the loop, reduce lanes to one number and add the scalar tail.

With `L = 4` for illustration only:

```text
acc[0] accumulates products at indices 0, 4, 8, ...
acc[1] accumulates products at indices 1, 5, 9, ...
acc[2] accumulates products at indices 2, 6, 10, ...
acc[3] accumulates products at indices 3, 7, 11, ...

result = sum of lanes in acc + tail sum
```

Do not extract lanes and sum them in Java on every iteration. In this exercise, keep data in vector registers until the end of the loop to avoid repeatedly switching between vector processing and element-by-element processing.

### 3.3. Compare, Compress, Then Store the Prefix

For filtering, a mask identifies which lanes meet the condition:

```text
Data:                  [3, -1, 5, 0]
Condition x > 1:       [T,  F, T, F]
After compress:        [3,  5, 0, 0]
Valid element count:    2
Mask used for store:   [T,  T, F, F]
```

`compress` shifts selected elements to the front of the vector in lane order. Remaining lanes are filled with zero; they are not filter results. Because element positions changed after compression, the store mask must select the **first `count` lanes** rather than reusing the original comparison mask. See [`FloatVector.compress`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#compress(jdk.incubator.vector.VectorMask)).

`selected.trueCount()` reports how many lanes were kept. That is the amount by which to advance the output pointer, not `L`. See [`VectorMask.trueCount`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html#trueCount()).

## 4. Reference Solution for Both Kernels

Save the following class as `src/main/java/lab/VectorKernels.java` in your practice project. Paths in the code sections are suggested locations within the project you create for this lesson.

```java
package lab;

import java.util.Objects;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public final class VectorKernels {
    public static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private VectorKernels() {
    }

    private static void checkDot(float[] a, float[] b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (a.length != b.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    private static void checkFilter(float[] input, float[] output) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(output, "output");
        if (input == output) {
            throw new IllegalArgumentException("Distinct arrays required");
        }
        if (output.length < input.length) {
            throw new IllegalArgumentException("Output buffer too small");
        }
    }

    public static float dotScalar(float[] a, float[] b) {
        checkDot(a, b);
        float sum = 0.0f;
        for (int i = 0; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }

    public static float dotVector(float[] a, float[] b) {
        checkDot(a, b);
        int bound = SPECIES.loopBound(a.length);
        int i = 0;
        FloatVector acc = FloatVector.zero(SPECIES);

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            acc = acc.add(va.mul(vb));
        }

        float sum = acc.reduceLanes(VectorOperators.ADD);
        for (; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }

    public static int filterScalar(
            float[] input, float threshold, float[] output) {
        checkFilter(input, output);
        int written = 0;

        for (int i = 0; i < input.length; i++) {
            float value = input[i];
            if (value > threshold) {
                output[written++] = value;
            }
        }
        return written;
    }

    public static int filterVector(
            float[] input, float threshold, float[] output) {
        checkFilter(input, output);
        int bound = SPECIES.loopBound(input.length);
        int i = 0;
        int written = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector values =
                    FloatVector.fromArray(SPECIES, input, i);
            VectorMask<Float> selected =
                    values.compare(VectorOperators.GT, threshold);
            int count = selected.trueCount();

            if (count != 0) {
                FloatVector packed = values.compress(selected);
                VectorMask<Float> prefix =
                        SPECIES.indexInRange(0, count);
                packed.intoArray(output, written, prefix);
                written += count;
            }
        }

        for (; i < input.length; i++) {
            float value = input[i];
            if (value > threshold) {
                output[written++] = value;
            }
        }
        return written;
    }
}
```

Input validation sits outside the data loops and is present in both versions. Neither side sneaks in full-array copies, stream creation, or result allocations.

### 4.1. Why Doesn't Filtering Overflow the Output Buffer?

Before each chunk, `written` equals the number of elements kept from the already-scanned prefix, so `written <= i`.

Within any full chunk:

```text
0 <= count <= L
written + count <= i + L <= input.length <= output.length
```

Only the first `count` lanes are written, so every accessed position stays within the buffer. Masked `intoArray` writes and bounds-checks only enabled lanes; disabled lanes leave destination elements unchanged. This also preserves the suffix of `output`. See [`FloatVector` masked store rules](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#intoArray(float%5B%5D,int,jdk.incubator.vector.VectorMask)).

Order preservation comes from two properties: `compress` preserves order within each chunk, and chunks are appended to the output in traversal order.

### 4.2. Why Can the Dot Product Differ from the Scalar Result?

The scalar version sums products left-to-right. The vector version accumulates lanes separately and combines them afterward. Floating-point numbers involve rounding, so changing addition grouping can change the result.

Mathematical example:

```text
16_777_216 + 1 - 16_777_216 = 1
```

Yet if summed sequentially in `float`, `1` can be lost on the very first addition. Therefore, scalar is not automatically the exact mathematical answer.

The reduction order of `ADD` on floating-point values is left unspecified by the API so the JVM can choose a suitable execution strategy. Do not use `dotScalar(a, b) == dotVector(a, b)` as a general assertion. See [Vector API floating-point operator rules](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

The solution uses `mul` then `add`. If you try switching to `fma`, you also change rounding because fused multiply-add rounds only once. Treat that as a separate variant with its own baseline and error criteria; do not silently change only one side of a benchmark.

## 5. Verifying Correctness Before Benchmarking

### 5.1. Required Case Matrix

With `L = SPECIES.length()`, test lengths:

```text
0, 1, L - 1, L, L + 1, 2 * L + 3, 16_387
```

If `L = 1`, then `L - 1` is the empty case. This test matrix must be computed from the active species rather than assuming eight or sixteen lanes.

| Category | Cases to cover |
|---|---|
| Dot product | Example yielding 32; empty arrays; finite data generated from a fixed seed |
| Lengths | Shorter than one vector, exact single vector, multiple chunks with tail |
| Filtering | Keep none, keep some, keep all |
| Threshold boundaries | Equal to threshold, `+0.0f`, `-0.0f` |
| Special values in filtering | `NaN`, positive infinity, negative infinity, `NaN` threshold |
| Buffer integrity | Verify valid prefix and untouched sentinel suffix |
| Contracts | `null`, mismatched dot lengths, output too small, aliased input and output |

### 5.2. Standalone Verification Program

Save as `src/main/java/lab/VectorSelfTest.java`. This program does not use JMH and does not measure time.

```java
package lab;

import java.util.Arrays;
import java.util.Random;

public final class VectorSelfTest {
    private static final float SENTINEL = -9999.0f;

    public static void main(String[] args) {
        float[] a = {1.0f, 2.0f, 3.0f};
        float[] b = {4.0f, 5.0f, 6.0f};
        if (VectorKernels.dotScalar(a, b) != 32.0f
                || VectorKernels.dotVector(a, b) != 32.0f) {
            throw new AssertionError("Known dot example failed");
        }

        float[] example = {3.0f, -1.0f, 0.0f, 5.0f, 2.0f};
        float[] output = new float[example.length];
        int count = VectorKernels.filterVector(example, 1.0f, output);
        if (count != 3 || output[0] != 3.0f
                || output[1] != 5.0f || output[2] != 2.0f) {
            throw new AssertionError("Known filter example failed");
        }

        int lanes = VectorKernels.SPECIES.length();
        int[] sizes = {0, 1, lanes - 1, lanes,
                lanes + 1, 2 * lanes + 3, 16_387};
        Random random = new Random(20261125L);

        for (int size : sizes) {
            float[] x = new float[size];
            float[] y = new float[size];
            for (int i = 0; i < size; i++) {
                x[i] = random.nextFloat() * 2.0f - 1.0f;
                y[i] = random.nextFloat() * 2.0f - 1.0f;
            }

            checkDot(x, y);
            checkFilter(x, -2.0f);
            checkFilter(x, 0.0f);
            checkFilter(x, 2.0f);
            checkFilter(x, Float.NaN);
        }

        float[] specialValues = {
                Float.NaN, Float.NEGATIVE_INFINITY, -2.0f,
                -0.0f, 0.0f, 2.0f, Float.POSITIVE_INFINITY
        };
        float[] specialInput = new float[2 * lanes + 3];
        for (int i = 0; i < specialInput.length; i++) {
            specialInput[i] = specialValues[i % specialValues.length];
        }
        checkFilter(specialInput, -1.0f);
        checkFilter(specialInput, 0.0f);
        checkFilter(specialInput, Float.NaN);

        expect(NullPointerException.class,
                () -> VectorKernels.dotScalar(null, new float[0]));
        expect(NullPointerException.class,
                () -> VectorKernels.dotVector(new float[0], null));
        expect(IllegalArgumentException.class,
                () -> VectorKernels.dotScalar(new float[1], new float[2]));
        expect(IllegalArgumentException.class,
                () -> VectorKernels.dotVector(new float[1], new float[2]));
        expect(NullPointerException.class,
                () -> VectorKernels.filterScalar(null, 0.0f, new float[0]));
        expect(NullPointerException.class,
                () -> VectorKernels.filterVector(new float[0], 0.0f, null));
        expect(IllegalArgumentException.class,
                () -> VectorKernels.filterScalar(
                        new float[2], 0.0f, new float[1]));
        expect(IllegalArgumentException.class,
                () -> VectorKernels.filterVector(
                        new float[2], 0.0f, new float[1]));

        float[] same = new float[4];
        expect(IllegalArgumentException.class,
                () -> VectorKernels.filterScalar(same, 0.0f, same));
        expect(IllegalArgumentException.class,
                () -> VectorKernels.filterVector(same, 0.0f, same));

        System.out.println("PASS; species = " + VectorKernels.SPECIES);
    }

    private static void checkDot(float[] x, float[] y) {
        double reference = 0.0;
        double scale = 0.0;
        for (int i = 0; i < x.length; i++) {
            double product = (double) x[i] * (double) y[i];
            reference += product;
            scale += Math.abs(product);
        }

        double tolerance = 1.0e-6 + 1.0e-4 * scale;
        checkNear(reference, VectorKernels.dotScalar(x, y), tolerance);
        checkNear(reference, VectorKernels.dotVector(x, y), tolerance);
    }

    private static void checkNear(
            double reference, float actual, double tolerance) {
        if (!Float.isFinite(actual)
                || Math.abs(reference - actual) > tolerance) {
            throw new AssertionError(
                    "reference=" + reference + ", actual=" + actual
                            + ", tolerance=" + tolerance);
        }
    }

    private static void checkFilter(float[] input, float threshold) {
        float[] scalar = new float[input.length + 3];
        float[] vector = new float[input.length + 3];
        Arrays.fill(scalar, SENTINEL);
        Arrays.fill(vector, SENTINEL);

        int expected = VectorKernels.filterScalar(input, threshold, scalar);
        int actual = VectorKernels.filterVector(input, threshold, vector);
        if (expected != actual) {
            throw new AssertionError("Filter counts differ");
        }
        for (int i = 0; i < expected; i++) {
            if (Float.floatToRawIntBits(scalar[i])
                    != Float.floatToRawIntBits(vector[i])) {
                throw new AssertionError("Filter value differs at " + i);
            }
        }
        for (int i = expected; i < vector.length; i++) {
            if (scalar[i] != SENTINEL || vector[i] != SENTINEL) {
                throw new AssertionError("Output suffix was modified");
            }
        }
    }

    private static void expect(
            Class<? extends Throwable> type, Runnable operation) {
        try {
            operation.run();
        } catch (Throwable failure) {
            if (type.isInstance(failure)) {
                return;
            }
            throw new AssertionError("Unexpected exception", failure);
        }
        throw new AssertionError("Missing exception: " + type.getName());
    }
}
```

The `double` reference here reduces rounding loss compared to computing everything in `float`; it is still floating-point arithmetic, not arbitrary-precision arithmetic.

The tolerance `1e-6 + 1e-4 * sum(abs(a[i] * b[i]))` is an illustrative policy for the finite, size-bounded datasets in this exercise. It avoids dividing error solely by a sum that might be near zero due to cancellation. This is not a universal error guarantee for all lengths or input domains. For applications with stricter requirements, construct tailored error bounds and reference evaluators.

Filtering only selects and moves data, so output elements can be compared bit-for-bit. Verify both count and order: checking only the sum of elements would miss out-of-order or missing elements.

### 5.3. Compiling and Running with the Incubator Module

From the root directory of the practice project:

```powershell
javac --add-modules jdk.incubator.vector -encoding UTF-8 -d out src/main/java/lab/VectorKernels.java src/main/java/lab/VectorSelfTest.java
java --add-modules jdk.incubator.vector -cp out lab.VectorSelfTest
```

`--add-modules jdk.incubator.vector` is used at both compile time and runtime. This exercise uses no preview language features, so `--enable-preview` is not needed. The module to load is described in [JDK 22 `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/module-summary.html).

Use `java -version` and `javac -version` to ensure you compile and run with the exact JDK version you intend to test. Do not infer from passing correctness checks that the program is already accelerated.

## 6. Creating the JMH Benchmark

### 6.1. Setting Up the Project

JMH requires benchmark harness code generated by an annotation processor. The starting point here is generating a project from the official archetype, then adding the classes above. See the [JMH usage guide](https://github.com/openjdk/jmh#usage).

Run from a practice directory without an existing Maven project:

```powershell
mvn archetype:generate "-DinteractiveMode=false" "-DarchetypeGroupId=org.openjdk.jmh" "-DarchetypeArtifactId=jmh-java-benchmark-archetype" "-DgroupId=lab" "-DartifactId=vector-lab" "-Dversion=1.0"
Set-Location vector-lab
```

The command resolves the archetype version via Maven. When writing your report, record the actual JMH version from `pom.xml` and keep that file alongside the benchmark source so others can reproduce the setup.

Add `VectorKernels.java` and `VectorSelfTest.java` under `src/main/java/lab/`. In `maven-compiler-plugin` within the generated `pom.xml`, replace the `configuration` section with the following when using JDK 27:

```xml
<configuration>
    <source>27</source>
    <target>27</target>
    <encoding>UTF-8</encoding>
    <compilerArgs>
        <arg>--add-modules</arg>
        <arg>jdk.incubator.vector</arg>
    </compilerArgs>
    <annotationProcessors>
        <annotationProcessor>
            org.openjdk.jmh.generators.BenchmarkProcessor
        </annotationProcessor>
    </annotationProcessors>
</configuration>
```

If practicing on JDK 22, change both `source` and `target` to `22`; for another JDK, use the exact version under test. Keep the JMH dependencies and executable JAR packaging configuration from the archetype. Declaring the annotation processor explicitly prevents benchmark generation from relying on JDK processor auto-discovery. See the [official sample project structure](https://github.com/openjdk/jmh/blob/master/jmh-archetypes/jmh-java-benchmark-archetype/src/main/resources/archetype-resources/pom.xml).

### 6.2. Benchmark Code

Save as `src/main/java/lab/VectorBenchmark.java`:

```java
package lab;

import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(value = 2,
        jvmArgsAppend = {"--add-modules=jdk.incubator.vector"})
@Threads(1)
public class VectorBenchmark {

    @State(Scope.Thread)
    public static class DotState {
        @Param({"31", "1024", "1048579"})
        public int size;

        public float[] a;
        public float[] b;

        @Setup(Level.Trial)
        public void setup() {
            Random random = new Random(42L);
            a = new float[size];
            b = new float[size];
            for (int i = 0; i < size; i++) {
                a[i] = random.nextFloat();
                b[i] = random.nextFloat();
            }
        }
    }

    @State(Scope.Thread)
    public static class FilterState {
        @Param({"31", "1024", "1048579"})
        public int size;

        @Param({"0", "50", "100"})
        public int selectedPercent;

        public float[] input;
        public float[] scalarOutput;
        public float[] vectorOutput;
        public float threshold = 0.0f;

        @Setup(Level.Trial)
        public void setup() {
            Random random = new Random(43L);
            input = new float[size];
            scalarOutput = new float[size];
            vectorOutput = new float[size];
            int kept = (int) ((long) size * selectedPercent / 100);

            for (int i = 0; i < size; i++) {
                input[i] = i < kept
                        ? 1.0f + random.nextFloat()
                        : -1.0f - random.nextFloat();
            }
            for (int i = input.length - 1; i > 0; i--) {
                int other = random.nextInt(i + 1);
                float temporary = input[i];
                input[i] = input[other];
                input[other] = temporary;
            }
        }
    }

    @Benchmark
    public float dotScalar(DotState data) {
        return VectorKernels.dotScalar(data.a, data.b);
    }

    @Benchmark
    public float dotVector(DotState data) {
        return VectorKernels.dotVector(data.a, data.b);
    }

    @Benchmark
    public int filterScalar(FilterState data, Blackhole blackhole) {
        int count = VectorKernels.filterScalar(
                data.input, data.threshold, data.scalarOutput);
        blackhole.consume(data.scalarOutput);
        return count;
    }

    @Benchmark
    public int filterVector(FilterState data, Blackhole blackhole) {
        int count = VectorKernels.filterVector(
                data.input, data.threshold, data.vectorOutput);
        blackhole.consume(data.vectorOutput);
        return count;
    }
}
```

These benchmark sizes are a starting point for exploration. In your report, also record `size % L` because whether a given length has a tail depends on the species. The correctness matrix earlier covered cases around `L` independently.

For odd sizes, the `50` label generates `floor(size / 2)` matching elements, so the actual ratio is approximately 50%. The `0` and `100` labels are exact.

### 6.3. Details That Keep the Comparison Meaningful

Data and buffers are created in `@Setup(Level.Trial)`. Each benchmark invocation calls only one kernel across the entire array. Random generation, console printing, result verification, and array copying are kept out of the measured path.

Dot methods return their result. Filter methods return the count and pass the written buffer reference to `Blackhole`. This keeps results observable to the harness, reducing the risk of the JIT eliminating unused computations. It does not replace verifying output contents before measuring. See the [JMH sample on dead-code elimination](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java).

Warmup gives the JVM time to gather profiles and compile hot code. Two forks spawn two separate JVM processes, limiting profile cross-contamination between runs. The iteration counts in this example are a starting configuration, not a guarantee that every benchmark has reached steady state. See the [JMH sample on forking](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java).

`@Fork(... jvmArgsAppend = ...)` passes the module flag to child JVMs. Pay attention to both the harness JVM and the forked JVMs; see [JMH's Fork annotation](https://github.com/openjdk/jmh/blob/master/jmh-core/src/main/java/org/openjdk/jmh/annotations/Fork.java).

### 6.4. Run Verification Before Running Benchmarks

```powershell
mvn clean verify
java --add-modules jdk.incubator.vector -cp target/classes lab.VectorSelfTest
java --add-modules jdk.incubator.vector -jar target/benchmarks.jar "lab.VectorBenchmark.dot.*" -prof gc -rf json -rff dot-results.json
java --add-modules jdk.incubator.vector -jar target/benchmarks.jar "lab.VectorBenchmark.filter.*" -prof gc -rf json -rff filter-results.json
```

The second command runs this lesson's manual verification program; `mvn verify` alone does not automatically turn `VectorSelfTest` into a test suite execution.

To further investigate the crossover point for dot product:

```powershell
java --add-modules jdk.incubator.vector -jar target/benchmarks.jar "lab.VectorBenchmark.dot.*" -p size=16,32,64,128,256,512,1024,4096
```

Running the full matrix with warmups and multiple forks can take several minutes. If you shorten runs just to verify the setup works, do not use those quick-run numbers for final performance conclusions.

## 7. Reading and Interpreting Results

### 7.1. One Operation Processes the Whole Array

The benchmark uses `AverageTime` in `ns/op`. Here, one operation processes the **entire array**, not one element or one lane.

Compute speedup as:

```text
speedup = scalar time / vector time
```

- `speedup > 1`: vector is faster in that measured case.
- `speedup < 1`: scalar is faster in that measured case.
- When the difference is small relative to variance, there is not enough basis to conclude a clear gain.

Build a table from real JMH data:

| Kernel | n | Keep rate | n % L | Scalar ns/op | Vector ns/op | Speedup |
|---|---:|---:|---:|---:|---:|---:|
| Dot | 31 | N/A | Fill in | Fill in | Fill in | Compute |
| Dot | 1024 | N/A | Fill in | Fill in | Fill in | Compute |
| Dot | 1048579 | N/A | Fill in | Fill in | Fill in | Compute |
| Filter | 1048579 | 0% | Fill in | Fill in | Fill in | Compute |
| Filter | 1048579 | ~50% | Fill in | Fill in | Fill in | Compute |
| Filter | 1048579 | 100% | Fill in | Fill in | Fill in | Compute |

Do not populate predicted speedup ratios into the table as measurements. This lesson does not supply pre-run benchmark numbers.

### 7.2. Hypotheses to Test

**Small arrays:** call overhead, input validation, lane reduction, and tail handling can dominate runtime. `L` lanes do not imply an `L`-fold speedup.

**Dot product:** the vector version breaks one sequential addition chain into multiple lane-wise chains. Still, a single vector accumulator retains dependencies between successive additions. Multiple independent accumulators are a next experiment to try, which also alters rounding order.

**Filtering 0% or 100%:** scalar branches can be highly predictable. The 0%-kept case also avoids all output writes in both kernels.

**Filtering ~50%:** shuffled data makes branch outcomes interleaved and harder to predict. The vector version can benefit from lane-wise comparisons, yet still pays for mask counting, compression, and prefix stores.

**Large arrays:** the volume of data read and written can become the bottleneck. Estimated useful data traffic per invocation:

```text
Dot:     8 * n bytes                   // read two float arrays
Filter:  4 * n + 4 * count bytes       // read input, write retained elements
```

This is the algorithmic data estimate, excluding cache traffic, write allocations, or system management overhead. Do not treat it as direct readings from a memory controller.

These points are analytical hypotheses, not confirmed findings for your machine.

### 7.3. Scalar Code in Source Can Be Optimized by the JIT

The names `dotScalar` and `filterScalar` describe how they are written in Java. They do not guarantee the machine code contains no vector instructions: the JIT can optimize or auto-vectorize suitable patterns.

The primary comparison should keep standard JVM flags to answer the practical question: does writing explicit Vector API code outperform the ordinary loop in this environment? Do not artificially handicap the scalar version to inflate speedup ratios.

If deeper explanation is needed, inspect machine code with a profiler appropriate for your OS and JDK build. `ns/op` numbers alone do not prove the CPU executed a specific instruction set.

### 7.4. Caches, Allocation, and Noise

The benchmark reuses the same arrays across invocations. When the dataset is small enough, many accesses may be served from cache. Conclusions must specify that this measures kernels on reused buffers; if the application constantly receives fresh data, add measurements reflecting that pattern.

Neither filter kernel allocates arrays inside the measured path. If the real goal is returning a new array of exact length, write a separate benchmark where **both** approaches pay the exact same allocation and trimming cost. Record allocation metrics from `-prof gc` rather than guessing that every vector expression is allocation-free on every JVM.

When reading `Score` and `Error`, inspect variance across iterations and forks. Overlapping error margins or tiny differences warrant further investigation; do not interpret a single short run as firm statistical proof.

Your report should record:

- CPU, OS, full JDK version, and JVM vendor.
- JMH version, JVM flags, thread count, warmup, measurement, and fork counts.
- `SPECIES`, lane count `L`, array sizes, actual keep rates, and data distribution.
- Timings, variance, speedup, allocation stats, and the JSON result files.
- Environmental conditions with noticeable effects, such as power mode, background load, or resource limits.

## 8. Common Mistakes During the Exercise

| Symptom or coding pattern | Cause to check |
|---|---|
| Wrong when length is `L + 1` | Forgot the tail |
| Filter outputs many extra zeros | Stored all lanes after `compress` instead of writing only the valid prefix |
| Missing elements or holes in output | Used the old comparison mask to store the compressed vector |
| Wrong start offset for the next output block | Incremented `written` by `L` instead of the selected lane count |
| Dot differs by a few bits yet error is small | Changed addition order and rounding |
| Unusually fast benchmark times | Result went unused, data was trivial, or benchmark was misconfigured |
| Only one side pays array creation cost | The two benchmarks are performing unequal work |
| Child JVM cannot load Vector API | Module flag was not passed to forks |
| Only comparing filtered element counts | Missed ordering or content bugs |
| Claiming SIMD is always faster | Ignored size, compression cost, cache effects, and actual JIT output |

## 9. Extension Exercises

Attempt these only after the basic solution is verified correct and measured.

### 9.1. Using a Mask for the Filter Tail

Replace the scalar tail with a masked load. Key steps:

```java
// Place after the full-chunk loop, at position i.
if (i < input.length) {
    VectorMask<Float> valid =
            SPECIES.indexInRange(i, input.length);
    FloatVector values =
            FloatVector.fromArray(SPECIES, input, i, valid);
    VectorMask<Float> selected =
            values.compare(VectorOperators.GT, threshold).and(valid);
    int count = selected.trueCount();

    if (count != 0) {
        values.compress(selected).intoArray(
                output, written, SPECIES.indexInRange(0, count));
        written += count;
    }
}
```

This snippet replaces the tail loop in `filterVector` and uses existing local variables. Do not execute both tail handlers.

The `.and(valid)` intersection is logically mandatory. Unloaded lanes hold zero; if the threshold is negative, zero would pass the comparison even though it does not correspond to a real element. Add a test case `n = L + 1` with a negative threshold to catch this bug.

### 9.2. Using Multiple Accumulators for Dot Product

Try two or four independent vector accumulators. Compute the new loop bound according to the number of vectors per iteration, then handle remaining full chunks and the tail.

Evaluate both runtime and error. Changing addition grouping can alter results, so do not skip numerical checks merely because the single-accumulator version passed.

### 9.3. Varying the Filter Data Distribution

Keep the keep rate unchanged, but test:

- Randomly shuffled data as in the reference benchmark.
- Grouping all matching elements into a contiguous region.
- Alternating strictly between one matching and one non-matching element.

If timing changes despite identical keep rates, analyze the impact of data placement and branch prediction rather than looking solely at output write volume.

### 9.4. Distinguishing Filtering from Counting

Write an additional method that only counts matching elements using `trueCount`, without producing output. Compare scalar counting against vector counting to isolate the cost of condition evaluation.

Do not place the counting-only method into the table as a faster solution for the filtering requirement: two methods must accomplish the same work to form a valid comparison.

## 10. Deliverables to Submit

Submit the code for both dot versions, both filter versions, the verification program, the JMH benchmark, and measurement results from your machine. Your commentary should address:

1. How the tail is handled and why filtered output preserves exact order.
2. The error tolerance policy for dot product and boundary test cases.
3. At least one case where vectorization helps or hurts, backed by actual measurements.
4. Scope of conclusions: JDK, CPU, sizes, keep rates, and data-reuse conditions.

A complete submission must demonstrate both contract correctness and an apples-to-apples performance comparison. The speedup factor is a finding to investigate, not a predetermined target number.
