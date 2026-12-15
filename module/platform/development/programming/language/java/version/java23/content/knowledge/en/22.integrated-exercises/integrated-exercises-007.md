# Integrated Exercise

## Trying Vector on the JDK 27 Incubator API and Comparing with Scalar

In this exercise, implement the same numeric kernel in two ways: a scalar loop and the Vector API. The chosen kernel is SAXPY:

\[
out_i = \alpha \times x_i + y_i
\]

Each output element is independent, so multiple elements can be processed in a single vector. This exercise helps you configure the incubator module, choose an appropriate `VectorSpecies`, handle tail elements that do not fill a whole vector, verify correctness, recognize scalar fallback paths, and measure timing after warmup.

**API Status:** In JDK 27, the Vector API remains in its twelfth incubator under [JEP 537](https://openjdk.org/jeps/537), in module `jdk.incubator.vector`. This API is not yet a stable Java SE API and may change or be removed in a future release. You must add the module at both compile time and runtime; this is not a preview feature, so do not use `--enable-preview`.

### 1. Objectives and Completion Criteria

After this exercise, you need to:

1. Compile and run a program using `jdk.incubator.vector` on JDK 27.
2. Write two functions computing the same SAXPY formula: one scalar, one vector.
3. Use `FloatVector.SPECIES_PREFERRED` rather than assuming the CPU always supports a fixed vector width.
4. Use `loopBound()` to process full vectors and a scalar loop for tail lanes.
5. Compare results using absolute and relative tolerances.
6. Print the species, lane count, vectorized element count, and tail element count.
7. Run warmup rounds before timing; understand that `System.nanoTime()` in this exercise is an exploratory measurement, not a publishable benchmark.
8. Explain when the runtime may fall back to scalar execution and how to inspect machine code if needed.

### 2. Configuring the Incubator Module

The Vector API resides in module `jdk.incubator.vector`. For a standard classpath program, add the module when compiling and running:

```bash
javac --add-modules jdk.incubator.vector -d out VectorKernelExercise.java
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise
```

Run the commands using `javac` and `java` from JDK 27. Do not add `--enable-preview`. You may see a warning indicating an incubator module is in use; this is expected.

If you omit `--add-modules jdk.incubator.vector` at compile time, the compiler cannot resolve package `jdk.incubator.vector`. If compiled with the module but run without the module option, the JVM cannot resolve the required module at startup.

For modular projects, declare the dependency in `module-info.java`:

```java
module com.example.vectorlab {
    requires jdk.incubator.vector;
}
```

Then compile and run on the module path, ensuring the incubator module is resolved. The example here uses the classpath to focus on the computation without requiring `module-info.java`.

### 3. Choosing a Species and Handling Tail Lanes

A vector consists of multiple lanes of the same element type. For `FloatVector`, each lane holds a `float`. The lane count depends on the species:

```java
private static final VectorSpecies<Float> SPECIES =
    FloatVector.SPECIES_PREFERRED;

int lanes = SPECIES.length();
int vectorBits = SPECIES.vectorBitSize();
int vectorBound = SPECIES.loopBound(arrayLength);
int tailElements = arrayLength - vectorBound;
```

`SPECIES_PREFERRED` selects the shape preferred on the current platform. Do not hardcode `SPECIES_256` or `SPECIES_512` when you want the program to adapt across CPUs. `loopBound(n)` returns the largest multiple of the lane count not exceeding `n`; the vector loop processes `[0, vectorBound)`, and the remainder is handled by scalar code.

For example, if the species has 8 lanes and the array has 19 elements, the vector loop processes 16 elements across two iterations; the last 3 elements are handled by the scalar tail. If the array length is divisible by the lane count, the tail is 0. Using `loopBound()` is safer than manually computing bit masks under the assumption that lane counts are always powers of two.

### 4. Writing the Complete Scalar and Vector Program

Create `VectorKernelExercise.java` with the following content:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

import java.util.Locale;
import java.util.SplittableRandom;

public final class VectorKernelExercise {

    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    private static final float ABS_TOLERANCE = 1.0e-5f;
    private static final float REL_TOLERANCE = 1.0e-5f;

    private static final int WARMUP_ROUNDS = 5;
    private static final int MEASURE_ROUNDS = 6;
    private static final int REPETITIONS = 8;

    private VectorKernelExercise() { }

    private static void checkLengths(float[] x, float[] y, float[] out) {
        if (x.length != y.length || x.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    // Scalar version: processes each element sequentially.
    static void saxpyScalar(float[] x, float[] y, float alpha, float[] out) {
        checkLengths(x, y, out);

        for (int i = 0; i < x.length; i++) {
            out[i] = alpha * x[i] + y[i];
        }
    }

    // Vector version: processes full vector lanes, then handles tail elements with scalar code.
    static void saxpyVector(float[] x, float[] y, float alpha, float[] out) {
        checkLengths(x, y, out);

        int i = 0;
        int vectorBound = SPECIES.loopBound(x.length);

        for (; i < vectorBound; i += SPECIES.length()) {
            FloatVector vx = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vy = FloatVector.fromArray(SPECIES, y, i);

            // Preserve the same multiply-then-add order as the scalar version.
            FloatVector result = vx.mul(alpha).add(vy);
            result.intoArray(out, i);
        }

        // Remaining elements that do not fill a full vector.
        for (; i < x.length; i++) {
            out[i] = alpha * x[i] + y[i];
        }
    }

    private static void fillInputs(float[] x, float[] y) {
        SplittableRandom random = new SplittableRandom(0x5EEDL);
        for (int i = 0; i < x.length; i++) {
            x[i] = (float) random.nextDouble(-100.0, 100.0);
            y[i] = (float) random.nextDouble(-100.0, 100.0);
        }
    }

    private record Comparison(int mismatches, double maxAbsError) { }

    private static Comparison compare(float[] expected, float[] actual) {
        if (expected.length != actual.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int mismatches = 0;
        double maxAbsError = 0.0;

        for (int i = 0; i < expected.length; i++) {
            float e = expected[i];
            float a = actual[i];

            if (Float.isNaN(e) || Float.isNaN(a)) {
                if (!(Float.isNaN(e) && Float.isNaN(a))) {
                    mismatches++;
                }
                continue;
            }

            // Covers infinities with the same sign and +0.0/-0.0.
            if (e == a) {
                continue;
            }

            if (!Float.isFinite(e) || !Float.isFinite(a)) {
                mismatches++;
                continue;
            }

            double difference = Math.abs((double) e - (double) a);
            double scale = Math.max(Math.abs((double) e), Math.abs((double) a));
            double tolerance = ABS_TOLERANCE + REL_TOLERANCE * scale;

            maxAbsError = Math.max(maxAbsError, difference);
            if (difference > tolerance) {
                mismatches++;
            }
        }

        return new Comparison(mismatches, maxAbsError);
    }

    private static double checksum(float[] values) {
        double sum = 0.0;
        for (float value : values) {
            sum += value;
        }
        return sum;
    }

    private static long timeScalar(
            float[] x, float[] y, float alpha, float[] out, int repetitions) {
        long start = System.nanoTime();
        for (int r = 0; r < repetitions; r++) {
            saxpyScalar(x, y, alpha, out);
        }
        return System.nanoTime() - start;
    }

    private static long timeVector(
            float[] x, float[] y, float alpha, float[] out, int repetitions) {
        long start = System.nanoTime();
        for (int r = 0; r < repetitions; r++) {
            saxpyVector(x, y, alpha, out);
        }
        return System.nanoTime() - start;
    }

    public static void main(String[] args) {
        int length = args.length == 0 ? 1_000_003 : Integer.parseInt(args[0]);
        if (length <= 0) {
            throw new IllegalArgumentException("Length must be positive");
        }

        float[] x = new float[length];
        float[] y = new float[length];
        float[] scalarOut = new float[length];
        float[] vectorOut = new float[length];
        float alpha = 0.875f;

        fillInputs(x, y);

        // First verify that both implementations produce equivalent results.
        saxpyScalar(x, y, alpha, scalarOut);
        saxpyVector(x, y, alpha, vectorOut);
        Comparison comparison = compare(scalarOut, vectorOut);

        int vectorBound = SPECIES.loopBound(length);
        int tailElements = length - vectorBound;

        System.out.printf("JDK: %s%n", Runtime.version());
        System.out.printf(
            "species: %d bits, %d float lanes%n",
            SPECIES.vectorBitSize(), SPECIES.length()
        );
        System.out.printf(
            "elements=%d, vectorBound=%d, tail=%d%n",
            length, vectorBound, tailElements
        );
        System.out.printf(
            "correctness: %s, mismatches=%d, maxAbsError=%.9g%n",
            comparison.mismatches() == 0 ? "PASS" : "FAIL",
            comparison.mismatches(),
            comparison.maxAbsError()
        );

        if (comparison.mismatches() != 0) {
            throw new IllegalStateException("Scalar/vector results differ beyond tolerance");
        }

        // Warmup: give the JIT time to compile hot methods.
        for (int round = 0; round < WARMUP_ROUNDS; round++) {
            saxpyScalar(x, y, alpha, scalarOut);
            saxpyVector(x, y, alpha, vectorOut);
        }

        // Alternate order across rounds to reduce ordering bias.
        long scalarNanos = 0L;
        long vectorNanos = 0L;

        for (int round = 0; round < MEASURE_ROUNDS; round++) {
            if ((round & 1) == 0) {
                scalarNanos += timeScalar(x, y, alpha, scalarOut, REPETITIONS);
                vectorNanos += timeVector(x, y, alpha, vectorOut, REPETITIONS);
            } else {
                vectorNanos += timeVector(x, y, alpha, vectorOut, REPETITIONS);
                scalarNanos += timeScalar(x, y, alpha, scalarOut, REPETITIONS);
            }
        }

        // Read results after measurement so computed values remain observable.
        double scalarChecksum = checksum(scalarOut);
        double vectorChecksum = checksum(vectorOut);
        double measuredElements = (double) MEASURE_ROUNDS * REPETITIONS * length;
        double scalarNsPerElement = scalarNanos / measuredElements;
        double vectorNsPerElement = vectorNanos / measuredElements;

        System.out.printf(Locale.ROOT, "scalar: %.3f ns/element%n", scalarNsPerElement);
        System.out.printf(Locale.ROOT, "vector: %.3f ns/element%n", vectorNsPerElement);
        System.out.printf(
            Locale.ROOT,
            "checksum scalar=%.6f vector=%.6f%n",
            scalarChecksum,
            vectorChecksum
        );
    }
}
```

### 5. Compiling and Running

In the directory containing `VectorKernelExercise.java`, run:

```bash
javac --add-modules jdk.incubator.vector -d out VectorKernelExercise.java
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise
```

You can pass different array lengths to test tail handling:

```bash
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise 1000003
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise 16
java --add-modules jdk.incubator.vector -cp out VectorKernelExercise 1
```

Expected output looks like:

```text
JDK: 27...
species: 512 bits, 16 float lanes
elements=1000003, vectorBound=1000000, tail=3
correctness: PASS, mismatches=0, maxAbsError=0.00000000
scalar: <machine-dependent time> ns/element
vector: <machine-dependent time> ns/element
checksum scalar=<value> vector=<value>
```

Bit width and lane count depend on the platform; e.g., `512 bits, 16 float lanes` is just one case where 512-bit shapes are supported. `vectorBound` and `tail` are computed from the actual species. When using the same multiply-then-add order, results typically match element-by-element; the exercise still deliberately applies a tolerance check. The two checksums should match within a small tolerance.

When run with `length=1`, the full vector loop does not execute and all elements are processed by the scalar tail. This is a valid case, not a Vector API bug. When the length is divisible by the lane count, the tail is 0.

### 6. Interpreting Correctness Results

Both the scalar and vector versions compute `alpha * x[i] + y[i]`. In the vector loop, `vx.mul(alpha).add(vy)` performs lane-wise multiplication followed by lane-wise addition; the scalar tail uses the same expression. The exercise avoids FMA so it does not intentionally change rounding rules between the two implementations.

The `compare(...)` method checks:

\[
|actual - expected| \leq \varepsilon_{abs} + \varepsilon_{rel} \times \max(|actual|, |expected|)
\]

Absolute tolerance checks values near zero; relative tolerance scales with result magnitude. The tolerances in the example are values for this exercise, not universal thresholds for all applications. For financial computations, scientific simulations, or bit-for-bit requirements, choose appropriate algorithms and arithmetic rules instead of loosening tolerances arbitrarily.

When results fail:

1. Check whether all three arrays have the same length.
2. Check whether `vectorBound`, the `SPECIES.length()` stride, and the scalar tail skip or overwrite any elements.
3. Ensure vector loads and stores use the same offset `i` and do not read past the end of the array.
4. Verify both implementations use `float`, the same multiply-then-add order, and identical inputs.
5. Check NaN, infinity, signed zero, and extreme magnitudes if application data can contain them.

### 7. Trying Masked Tail Handling

Beyond a scalar tail, the Vector API can handle the final iteration using `VectorMask`. For example:

```java
static void saxpyVectorMasked(
        float[] x, float[] y, float alpha, float[] out) {

    if (x.length != y.length || x.length != out.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < x.length; i += SPECIES.length()) {
        var mask = SPECIES.indexInRange(i, x.length);
        FloatVector vx = FloatVector.fromArray(SPECIES, x, i, mask);
        FloatVector vy = FloatVector.fromArray(SPECIES, y, i, mask);
        vx.mul(alpha).add(vy).intoArray(out, i, mask);
    }
}
```

`indexInRange(i, length)` constructs a mask enabling only lanes within array bounds. This is concise and eliminates the scalar tail, but a mask is generated on every iteration; for large arrays, `loopBound()` plus a scalar tail can be faster. Benchmark on the target CPU instead of assuming one approach is always faster.

### 8. Recognizing Scalar Fallback and Inspecting SIMD

The Vector API expresses lane-wise computation; the runtime decides whether operations can be compiled into suitable vector instructions. According to JDK 27 package documentation:

- Every operation has a default scalar implementation used when the operation cannot be compiled to vector instructions.
- If code selects a shape unsupported by hardware, such as requesting 512-bit vectors on a platform supporting only 256-bit vectors, the runtime falls back to the scalar implementation.
- `SPECIES_PREFERRED` helps pick the platform-preferred shape, but it is not a guarantee that every operation was lowered to SIMD instructions.
- Programs must still produce correct results under scalar fallback; only performance changes.

The program prints `SPECIES.vectorBitSize()` and `SPECIES.length()` to observe the selected shape. The API does not provide a portable flag like `isHardwareVectorized()` to confirm actual machine code. To investigate deeper:

1. Identify the CPU architecture and instruction-set features of the host machine.
2. Test across multiple array sizes, including sizes larger than cache, comparing scalar vs. vector after warmup.
3. Inspect JIT compilation logs if you need to confirm the method was compiled.
4. On HotSpot, you can request printing machine code for a method using diagnostic options; this requires a matching `hsdis` disassembler and is JVM/platform-specific.

Optional HotSpot command example:

```bash
java --add-modules jdk.incubator.vector \
     -XX:+UnlockDiagnosticVMOptions \
     -XX:CompileCommand=print,VectorKernelExercise::saxpyVector \
     -cp out VectorKernelExercise
```

If `hsdis` is not installed or the JVM does not support the diagnostic command, assembly output may not appear. `-XX:+PrintCompilation` only indicates that a method was compiled, not that it contains SIMD instructions. Do not use these HotSpot diagnostic flags as production settings.

If the vector benchmark runs slower than scalar, do not immediately conclude the API failed to use SIMD. Also examine JIT warmup, data size, memory bandwidth, CPU throttling, vector shape, tail/mask overhead, and whether the benchmark is inadvertently timing allocation or initialization.

### 9. Evaluating Benchmarks and Warmup

The program performs 5 warmup rounds before measurement and 6 measurement rounds, each calling the kernel 8 times. Scalar/vector order alternates across rounds to reduce ordering bias from always measuring one implementation before the other. Elapsed time is normalized to nanoseconds per element.

This is an educational benchmark to observe JIT effects and obtain a rough comparison. `System.nanoTime()` does not replace a dedicated benchmark harness. Results can be affected by:

- Tiered compilation and when the JIT optimizes methods.
- CPU frequency scaling, thermal throttling, and other processes on the machine.
- Cache state, memory bandwidth, and array size.
- Garbage collection, operating system, and CPU microarchitecture.
- Execution order and insufficient iteration counts.

To draw reliable performance conclusions, write a dedicated benchmark using [JMH](https://github.com/openjdk/jmh):

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar VectorKernelBenchmark \
     -wi 5 -i 8 -f 3 -prof gc
```

`-wi 5` requests 5 warmup iterations, `-i 8` requests 8 measurement iterations, and `-f 3` runs 3 independent JVM forks. `-prof gc` helps observe allocation/GC behavior. JMH benchmarks should define separate benchmark methods for scalar and vector, share state and input sizes, avoid allocating inputs inside the measured region, and consume results via `Blackhole` or return values.

Never conclude the Vector API is faster from a single run or a single CPU. Compare throughput/latency across multiple forks and input sizes, verify correctness first, and only then consider deployment.

### 10. Extension Exercises

1. Run with lengths `1`, `SPECIES.length() - 1`, `SPECIES.length()`, `SPECIES.length() + 1`, and `1_000_003`; record `vectorBound` and `tail`.
2. Add a masked implementation and compare it against `loopBound()` + scalar tail.
3. Try `FloatVector.SPECIES_128`, `SPECIES_256`, and `SPECIES_512` if supported by your hardware; compare with `SPECIES_PREFERRED`. Do not force an unsupported shape in production configurations.
4. Replace the SAXPY kernel with `out[i] = x[i] * x[i] + y[i]`; keep the scalar and vector operation order identical and check against tolerances.
5. Scale array sizes from thousands to millions of elements to observe cache and memory-bandwidth effects.
6. Use JMH to compare across multiple forks and warmups; record CPU, JDK build, species, GC, and OS alongside results.
7. If `hsdis` is available, inspect the machine code of `saxpyVector` and check whether loads, multiplies, adds, and stores lower to SIMD instructions.

### 11. Common Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| `package jdk.incubator.vector does not exist` | Incubator module not resolved during compile | Add `--add-modules jdk.incubator.vector` when compiling. |
| Runtime reports unresolved module | Compiled with module, but runtime missing module option | Add `--add-modules jdk.incubator.vector` when running. |
| `ArrayIndexOutOfBoundsException` on final iteration | Vector loop loads/stores full lanes when fewer elements remain | Use `loopBound()` + scalar tail or masked loads/stores. |
| Scalar/vector mismatch | Different data types, operation order, or tail handling | Keep identical formula, types, and order; validate all elements. |
| Vector slower than scalar | Insufficient warmup, small data, fallback, memory-bound, or mask overhead | Measure after warmup, inspect species/CPU, test larger arrays and JMH. |
| Results vary across machines | Different species/ISA, JIT, and memory hierarchy | Record environment details and check correctness independently of timing. |

### 12. Incubator Status and Project Usage

The Vector API in JDK 27 is classified as an incubating feature under JEP 537. Module package documentation warns that the API may be removed in a future release. This differs from stable Java SE APIs as well as preview features:

| Mechanism | JDK 27 Vector API |
|---|---|
| Status | Twelfth Incubator, JEP 537. |
| Module | `jdk.incubator.vector`. |
| Compile | `--add-modules jdk.incubator.vector`. |
| Runtime | `--add-modules jdk.incubator.vector`. |
| `--enable-preview` | Not needed for the Vector API. |
| Stability | API may change or be removed; re-verify when upgrading JDKs. |

It is suitable for prototypes, benchmarks, and controlled optimization experiments. If adopted in an application, isolate Vector API usage inside a small module or package, retain a scalar implementation as a fallback path, and plan to update per the next JDK's JEP. Avoid exposing incubator types in public APIs of libraries requiring long-term compatibility.

### Official References

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Java Microbenchmark Harness (JMH) — OpenJDK](https://github.com/openjdk/jmh)
