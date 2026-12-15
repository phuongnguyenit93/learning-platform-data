# Vector API

## Comparing Floating-Point Results and Evaluating Memory Overhead

The Vector API allows applying an operation across multiple lanes within a single vector. With floating-point data, SIMD optimization must be evaluated on two fronts: **whether results meet the application's accuracy requirements**, and **whether data/memory overhead is low enough to offset additional processing**.

In JDK 27, the Vector API remains in its **12th incubator** under [JEP 537](https://openjdk.org/jeps/537). This is an experimental API in the `jdk.incubator.vector` module, not yet a stable Java SE API. JDK 27 does not require a preview flag for the Vector API, though the program must add the module when compiling and running. Because the API is still incubating, signatures and behavior may continue to change before finalization.

### 1. Why can floating-point results differ?

`float` and `double` represent real numbers using a finite number of bits. Many decimal values cannot be represented exactly, so each operation may round the result to the nearest representable value. Rounding error from an earlier operation becomes an input to the next operation.

Example:

```java
double a = 0.1;
double b = 0.2;
double c = a + b;

System.out.println(c); // 0.30000000000000004
System.out.println(c == 0.3); // false
```

The values of `0.1` and `0.2` are binary values close to their respective decimal numbers. Their sum is rounded once more. Therefore, when comparing floating-point results, distinguish:

- **Bitwise equality:** two values share the exact same bit representation. This is necessary when data formats, protocols, or algorithms demand exact results.
- **Value equality:** two values are equal under the `==` operator; `+0.0` and `-0.0` are considered equal, whereas `NaN` is not equal to itself.
- **Approximate equality within tolerance:** differences fall within a business-acceptable threshold. This is usually the right approach when comparing two floating-point calculations that have different operation orders.

### 2. Lane-wise operations and reductions have different semantics

This is the most important point when contrasting scalar code with the Vector API:

| Operation type | Computation | Expected result |
|---|---|---|
| Lane-wise operation | Each lane performs the same scalar operation on corresponding values | Given the same type, operation, and order, each lane's result follows Java floating-point rules. |
| Cross-lane reduction | Combines multiple lanes into a single scalar value | For `ADD` and `MUL` on `float`/`double`, combination order is unspecified; results may vary across runtimes, CPUs, or runs. |
| Fused multiply-add (FMA) | Computes `a * b + c` with extended intermediate precision and rounds only once | May differ from ordinary multiply-then-add because ordinary operations round after both steps. |

Lane-wise operations on floating-point vectors follow the accuracy and monotonicity specification of the corresponding Java operation, unless the API documentation states otherwise. However, `FloatVector.reduceLanes(ADD)` and `DoubleVector.reduceLanes(ADD)` are special reductions: the order of additions is intentionally left unspecified so the JVM can choose vector instructions suited to the CPU. The `MUL` reduction follows similar rules.

### 3. Comparing scalar and vector on element-wise transformations

For independent element-wise transformations such as `out[i] = x[i] * alpha + y[i]`, you can write both versions with the exact same operation order:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class FloatVectorCompare {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void scalarAffine(
            float[] x, float[] y, float alpha, float[] out) {
        if (x.length != y.length || x.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < x.length; i++) {
            out[i] = x[i] * alpha + y[i];
        }
    }

    static void vectorAffine(
            float[] x, float[] y, float alpha, float[] out) {
        if (x.length != y.length || x.length != out.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int bound = SPECIES.loopBound(x.length);

        for (; i < bound; i += SPECIES.length()) {
            FloatVector vx = FloatVector.fromArray(SPECIES, x, i);
            FloatVector vy = FloatVector.fromArray(SPECIES, y, i);

            // Two separate steps: multiply first, add second.
            vx.mul(alpha).add(vy).intoArray(out, i);
        }

        // Process remaining elements that do not fill a whole vector.
        for (; i < x.length; i++) {
            out[i] = x[i] * alpha + y[i];
        }
    }

    public static void main(String[] args) {
        float[] x = { 0.1f, 0.2f, 0.3f, 0.4f, 0.5f, 0.6f, 0.7f };
        float[] y = { 1, 2, 3, 4, 5, 6, 7 };
        float[] scalar = new float[x.length];
        float[] vector = new float[x.length];

        scalarAffine(x, y, 2.0f, scalar);
        vectorAffine(x, y, 2.0f, vector);

        System.out.println(java.util.Arrays.toString(scalar));
        System.out.println(java.util.Arrays.toString(vector));
    }
}
```

Both versions use the same `float` type and the same multiply-then-add order. Thus, each element is calculated under identical Java floating-point semantics. This is an appropriate case for checking bit-level equality between scalar and vector on the same JDK, provided neither version is replaced with FMA or a different algorithm.

`SPECIES_PREFERRED` picks a vector species suited to the current platform. Do not assume vectors are always 256 or 512 bits. `loopBound()` returns the loop limit processable by full vectors; the trailing scalar loop handles the tail. This avoids creating masks on every iteration when a mask is only needed for the tail.

### 4. Floating-point reductions: addition order can change results

Floating-point addition is not strictly associative. For instance, with values `1.0e20f`, `-1.0e20f`, and `3.0f`:

```java
float leftToRight = (1.0e20f + -1.0e20f) + 3.0f;
float groupedOtherWay = 1.0e20f + (-1.0e20f + 3.0f);

System.out.println(leftToRight);      // 3.0
System.out.println(groupedOtherWay);  // may be 0.0
```

In the second grouping, `-1.0e20f + 3.0f` rounds back to `-1.0e20f`; adding `1.0e20f` produces `0.0f`. In the first grouping, the two large numbers cancel out first, leaving `3.0f`.

`reduceLanes(VectorOperators.ADD)` allows the JVM to choose the lane combination order. This is intentional in the API so efficient vector reduction instructions can be used per CPU. Consequently, never assume a reduction result will be bit-identical to a scalar loop or remain constant across architectures.

Dot product example:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class FloatDotProduct {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static float scalarDot(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        float sum = 0.0f;
        for (int i = 0; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }

    static float vectorDot(float[] a, float[] b) {
        if (a.length != b.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        FloatVector partials = FloatVector.zero(SPECIES);
        int i = 0;
        int bound = SPECIES.loopBound(a.length);

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            partials = partials.add(va.mul(vb));
        }

        // The lane combination order of ADD is unspecified.
        float sum = partials.reduceLanes(VectorOperators.ADD);

        // Add the scalar tail.
        for (; i < a.length; i++) {
            sum += a[i] * b[i];
        }
        return sum;
    }
}
```

In `vectorDot`, each lane maintains a separate partial sum for elements spaced `SPECIES.length()` apart. Then `reduceLanes(ADD)` combines the lane sums. This grouping of additions differs from a scalar loop summing elements left to right, so floating-point discrepancies are normal.

If higher reproducibility is required, clarify the exact requirement:

- If errors only need to stay within business bounds, use tolerance checks and test across multiple CPUs/JDKs.
- If the exact same result is needed for the same data order on every machine, use a reduction algorithm with a fixed order and grouping structure; do not rely on the unspecified order of `reduceLanes(ADD)`.
- If higher precision is needed, consider accumulating in `double`, pairwise summation, or compensated summation such as Kahan/Neumaier. These have their own overhead and are not automatically equivalent to ordinary vector reductions.
- If bit-for-bit results are required, define the intermediate types, operation order, and handling of NaN, infinity, and signed zero; merely widening tolerance will not satisfy this requirement.

### 5. FMA and differences due to single rounding

FMA computes `a * b + c` using extended intermediate precision and rounds the result once. Ordinary multiply-then-add rounds after multiplication and rounds again after addition. Thus, the two approaches can yield different results.

The following example illustrates an observable difference with `float`:

```java
float a = Math.nextUp(1.0f);          // 1 + 2^-23
float b = 1.0f - 0x1.0p-23f;         // 1 - 2^-23
float c = -1.0f;

float separate = a * b + c;
float fused = Math.fma(a, b, c);

System.out.println(separate); // 0.0
System.out.println(fused);    // -0x1.0p-46 (approx. -1.4210855E-14)
```

The exact product of `a` and `b` is `1 - 2^-46`. When storing the multiplication result in `float`, it rounds to `1.0f`; adding `-1.0f` yields `0.0f`. `Math.fma` preserves intermediate precision until `c` is added, returning `-2^-46`.

The Vector API provides `FloatVector.fma(...)` and the `VectorOperators.FMA` token:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class FmaCompare {
    public static void main(String[] args) {
        VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
        float a = Math.nextUp(1.0f);
        float b = 1.0f - 0x1.0p-23f;
        float c = -1.0f;

        FloatVector va = FloatVector.broadcast(species, a);
        FloatVector vb = FloatVector.broadcast(species, b);
        FloatVector vc = FloatVector.broadcast(species, c);

        float vectorSeparate = va.mul(vb).add(vc).lane(0);
        float vectorFused = va.fma(vb, vc).lane(0);
        System.out.println(vectorSeparate);
        System.out.println(vectorFused);
    }
}
```

`vectorSeparate` corresponds to multiply-then-add; `vectorFused` corresponds to `Math.fma` per lane. If you want scalar and vector to share FMA semantics, use `Math.fma` in scalar code and `FloatVector.fma` in vector code. Do not compare one side using FMA with the other using two separate operations and conclude the Vector API computes inaccurately.

### 6. Comparing results with an error tolerance

For problems permitting tolerance, you can combine absolute tolerance and relative tolerance. Absolute tolerance is helpful near zero; relative tolerance is helpful when result magnitudes span many orders of magnitude.

```java
static boolean nearlyEqual(
        double actual,
        double expected,
        double absoluteTolerance,
        double relativeTolerance) {

    if (Double.isNaN(actual) || Double.isNaN(expected)) {
        return Double.isNaN(actual) && Double.isNaN(expected);
    }

    // Covers two infinities of the same sign and +0.0/-0.0.
    if (actual == expected) {
        return true;
    }

    if (!Double.isFinite(actual) || !Double.isFinite(expected)) {
        return false;
    }

    double difference = Math.abs(actual - expected);
    double scale = Math.max(Math.abs(actual), Math.abs(expected));
    double tolerance = Math.max(
        absoluteTolerance,
        relativeTolerance * scale
    );

    return difference <= tolerance;
}
```

There is no single tolerance valid for all problems. Derive thresholds from measurement units, input value domains, number of accumulation steps, and acceptable business error. When comparing results near zero, do not rely solely on relative tolerance because the denominator/reference magnitude may be tiny. If `+0.0` and `-0.0` must be distinguished, also check `Float.floatToRawIntBits` or `Double.doubleToRawLongBits`; the `==` comparison treats them as equal.

### 7. `strictfp` does not resolve reduction differences

Since Java 17, Java always requires strict floating-point evaluation. `strictfp` no longer changes expression evaluation, and compilers are advised to warn about this modifier's obsolete status.

That does not mean all floating-point summation algorithms produce the same result: scalar operations preserve language-defined order, while the Vector API permits `ADD`/`MUL` cross-lane reductions to pick the combination order. This is a difference stemming from the reduction's contract, not from a missing `strictfp`.

Therefore:

- Do not add `strictfp` trying to force `reduceLanes(ADD)` into scalar order.
- Do not use `==` to check approximate equality of `float`/`double` results.
- Do not assume `Math.fma(a,b,c)` equals `a*b+c` for all inputs.
- Always specify clearly whether the application requires bitwise equality, absolute tolerance, relative tolerance, or ULP tolerance.

### 8. Memory overhead: vectors do not shrink source data

A vector is a logical value composed of multiple lanes, not a compressed format of the source array. `FloatVector.fromArray(...)` loads contiguous `float` elements into a vector; `intoArray(...)` writes lanes back into an array. The source array retains its original size.

For `N` elements, basic payload sizes:

| Data | Element size | Data array size |
|---|---:|---:|
| `float[N]` | 4 bytes | approx. `4 × N` bytes |
| `double[N]` | 8 bytes | approx. `8 × N` bytes |
| 128-bit `float` vector | 4 bytes/lane | 4 lanes, 16-byte logical payload |
| 256-bit `float` vector | 4 bytes/lane | 8 lanes, 32-byte logical payload |
| 512-bit `float` vector | 4 bytes/lane | 16 lanes, 64-byte logical payload |

Vector sizes in the table are logical payloads by shape, not a guarantee of Java heap object size or a specific physical register. `Vector.byteSize()` and `Vector.bitSize()` describe vector size in API terms; they are not tools for measuring heap object size.

A simple example `out[i] = x[i] * alpha + y[i]` reads one element from `x`, one element from `y`, and writes one element to `out`. Ignoring cache lines, write-allocate, and array metadata, the minimum logical data traffic is:

| Type | Reading two arrays | Writing one array | Total logical data per element |
|---|---:|---:|---:|
| `float` | 8 bytes | 4 bytes | 12 bytes |
| `double` | 16 bytes | 8 bytes | 24 bytes |

Each element performs one multiplication and one addition, or roughly 2 FLOPs. For `float`, arithmetic intensity is roughly `2 / 12 = 0.167 FLOP/byte`. With such a simple kernel, the program may be bottlenecked by memory bandwidth rather than operation count. SIMD increases operations per instruction, yet does not reduce the bytes that must be read/written.

If data already resides in cache, bytes traveling to RAM may be lower; if data exceeds cache, memory traffic and bandwidth become the dominant factors. Benchmark multiple data sizes rather than inferring performance purely from lane count.

### 9. Vector objects, boxing, and allocation

`Vector`, subtypes such as `FloatVector`, `VectorMask`, and `VectorShuffle` are value-based immutable classes. Each operation returns a new vector under value semantics; programs must not rely on vector object identity.

Practical guidelines:

- Keep intermediate vectors in local variables and method parameters within hot computation regions.
- Keep `VectorSpecies` in a `static final` field so the runtime compiler can optimize vector creation and usage.
- Avoid storing vectors in object fields or array elements inside hot loops unnecessarily; the API docs warn this can pose performance risks.
- Do not use `==` to compare vector identity; use `equals` when value comparison is needed.
- Do not call `toArray()` on every iteration just to extract lanes; that method allocates a new array containing the lanes. Use `intoArray()` when writing results into a target array.
- Although the Java type is `Vector<Float>` or `Vector<Integer>`, lanes still hold primitive `float` or `int`; the Vector API avoids per-lane boxing.

Do not conclude that every vector operation performs zero heap allocation. The API defines value semantics; concrete representation as registers, scalar replacement, or allocation depends on the JIT, code shape, and runtime. Measure actual allocations rather than guessing from the number of `add`, `mul`, or `fma` calls.

### 10. Optimizing array access and trailing elements

For large arrays, sequential and contiguous access is usually friendly to caches and vector loads/stores. Use `SPECIES_PREFERRED` with `loopBound()` so the main loop processes full vectors, then handle the tail with a scalar loop as in the `vectorAffine` example.

Another option is using a mask with `SPECIES.indexInRange(...)` to handle the tail with vectors as well. However, creating and using a mask in every iteration may perform worse on large arrays than an unmasked loop plus a scalar tail. The JDK 27 package docs present both approaches and note that per-iteration masking may not be optimal.

Factors affecting memory traffic:

- Prefer primitive arrays or contiguous `MemorySegment` when suited to the data layout.
- Avoid copying entire datasets into intermediate arrays merely to feed vectors.
- Fuse read/write passes if multiple operations can run on the same data before writing back.
- Ensure outputs do not allocate another temporary array for each intermediate step.
- Measure both cache-resident data and data larger than LLC to observe real limits.

### 11. Selecting species and checking hardware

The Vector API can run correctly even when the platform lacks dedicated SIMD hardware, but when operations cannot be compiled into vector instructions, the implementation has a default scalar path and may yield no performance benefit.

JDK 27 documentation describes the implementation as optimized for Intel x64 with AVX2 through AVX-512 and ARM AArch64 with NEON. Although the API is designed to support ARM SVE, current docs note there is no SVE implementation yet. Shapes unsupported by hardware may run via the scalar implementation instead of vector instructions.

The package docs also note that floating-point transcendental operations such as `SIN` and `LOG` do not currently have optimized vector instruction implementations. If a kernel primarily uses these operations, benchmark on the target CPU; do not infer SIMD gains from simple lane-wise additions/multiplications.

Therefore:

- Use `FloatVector.SPECIES_PREFERRED` or the corresponding preferred species for the lane type.
- Do not force `SPECIES_512` just assuming wider vectors are always faster.
- Check `SPECIES.vectorBitSize()`, `SPECIES.length()`, and the CPU environment when analyzing benchmarks.
- Do not infer performance purely from lane count; measure on actual deployment CPUs and JDKs.

### 12. Measuring cost with JMH

Do not measure performance with a single `System.nanoTime()` call around a loop. The JIT needs warm-up, and benchmarks must prevent dead-code elimination, constant folding, overly tiny inputs, or setup mistakenly placed inside the measured region. [JMH](https://github.com/openjdk/jmh) is OpenJDK's harness for JVM benchmarks; create a dedicated benchmark project following JMH's guide and samples.

A helpful scalar/vector comparison workflow:

1. **Same semantics:** compare scalar `x * alpha + y` with vector `mul(alpha).add(y)`; if evaluating FMA, build a separate benchmark comparing `Math.fma` with `FloatVector.fma`.
2. **Same data:** use the same array sizes, data distribution, and cache state when comparing.
3. **Multiple sizes:** test arrays smaller than L1, fitting in L2/L3, and larger than LLC to observe fixed overhead, caching, and memory bandwidth.
4. **Warm-up and forks:** configure warm-up iterations, measurement iterations, and multiple forks; do not draw conclusions from a single result.
5. **Prevent result elimination:** return a checksum or pass results to a `Blackhole`; never benchmark an operation whose output is unobserved.
6. **Measure allocations:** run JMH with `-prof gc` to inspect allocation rate and bytes/op; compare both throughput and allocations.
7. **Record environment:** log CPU, architecture, JDK build, vector species, JVM flags, and GC. Minimize noise from other processes.
8. **Verify correctness:** the benchmark should validate results bitwise or within chosen tolerance, not merely report execution time.

Example command to run a built JMH benchmark jar:

```bash
java --add-modules jdk.incubator.vector \
     -jar target/benchmarks.jar FloatKernelBenchmark -prof gc
```

If running the benchmark on Windows, put the command on one line or use the corresponding shell's line-continuation syntax. The JMH GC profiler shows allocation rates; evaluating cache misses and memory bandwidth requires profilers/hardware counters suited to the OS and CPU.

Do not look solely at average execution time. Examine variance across forks, throughput, time per element, allocations/op, cache misses, and bandwidth utilization. For kernels with only a few operations per element, if the Vector API yields no significant improvement, the cause may be memory bandwidth limits, load/store costs, tail/mask overhead, or missing vector instructions on hardware.

### 13. Current status and compilation

| JDK | Vector API status |
|---|---|
| Java 22–26 | Earlier incubator rounds; API may change between releases. |
| Java 27 | 12th Incubator, JEP 537; still part of the `jdk.incubator.vector` module. |
| Future JDKs | Not considered a stable API until a finalized JEP and corresponding Java SE API exist. |

Compile and run example on JDK 27:

```bash
javac --add-modules jdk.incubator.vector \
      -d out FloatVectorCompare.java

java --add-modules jdk.incubator.vector \
     -cp out FloatVectorCompare
```

`--enable-preview` is not needed; this is an incubator module, not a preview feature. When upgrading the JDK, re-read the JEP and Javadoc of the target version because an incubator API may change or be removed prior to stabilization. Do not place Vector API signatures in public library APIs if the library requires long-term binary compatibility across multiple JDKs.

### 14. Checklist before adopting the Vector API

- [ ] Scalar and vector implement the same numeric type, operation order, and FMA policy.
- [ ] `ADD`/`MUL` reductions are verified with tolerances or deterministic algorithms matching requirements.
- [ ] NaN, infinity, signed zero, overflow, and underflow are included in test datasets.
- [ ] Data is read/written contiguously without unnecessary intermediate arrays.
- [ ] Loops use preferred species, `loopBound()`, and an appropriate scalar tail or mask.
- [ ] Vector values are kept in local variables; `toArray()` is not called inside hot loops.
- [ ] Allocations, throughput, and memory bandwidth have been measured on target hardware.
- [ ] Incubator status and an upgrade plan for JDK changes are accepted.

### Official references

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [Significant Changes in JDK 27 Release — Vector API (Twelfth Incubator)](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [DoubleVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html)
- [VectorOperators — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html)
- [Java Language Specification, Java SE 27 — §15.4 Floating-Point Expressions and §15.7.3 Evaluation Respects Parentheses and Precedence](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html)
- [Java Microbenchmark Harness (JMH) — OpenJDK](https://github.com/openjdk/jmh)
