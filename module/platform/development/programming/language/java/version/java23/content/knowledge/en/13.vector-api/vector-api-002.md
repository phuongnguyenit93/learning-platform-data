# Practical Guide to Using the Java 27 Incubator API with Module `jdk.incubator.vector`

The Vector API lets you express computations over multiple values of the same type within a single vector. The JVM can compile lane-wise operations into SIMD (Single Instruction, Multiple Data) instructions suited to supported hardware. The API is useful for processing numeric arrays, images, signals, simulations, data analytics, and certain computational steps in AI inference.

**Status to understand before using:** in JDK 27, the Vector API continues in its 12th incubator round under JEP 537 and is provided via the `jdk.incubator.vector` module. This is an experimental API, not yet a stable Java SE API; signatures or behavior may change, and the module may be replaced or removed in a later release. Use the examples in this guide only for experimentation, performance evaluation, or projects that actively accept depending on an incubator module. Do not expose `jdk.incubator.vector` types in public library APIs or long-term production application contracts.

## 1. Distinguishing the Vector API from thread-based parallelism

The Vector API exploits SIMD: a single operation is applied simultaneously across multiple lanes in the same vector. This is data-level parallelism, typically executed by the CPU using vector registers and vector instructions. It differs from creating multiple threads to run tasks across multiple cores.

| Concept | Meaning |
| --- | --- |
| Vector | A group of values of the same primitive type processed as a single unit |
| Lane | A position holding a single value in a vector |
| Species | A combination of lane type and vector shape/size, determining the lane count |
| Shape | The bit width of the vector, e.g., 128, 256, or 512 bits if supported by the platform |
| Mask | Selects which lanes participate in an operation or memory access |
| Shuffle | Controls rearranging/moving data between lanes |
| Reduction | Combines lanes into a single scalar value, such as a sum or maximum |

For example, a 256-bit `float` vector has eight lanes because each lane holds 32 bits. However, you should not assume every machine has the same lane count; query the platform-preferred species instead.

## 2. Preparing JDK 27 and enabling the incubator module

The Vector API is not a language preview feature. Therefore, do not use `--enable-preview`. You must add the incubator module when compiling and when running the program.

Check your JDK:

```bash
java -version
javac -version
```

Compile a classpath program:

```bash
javac --add-modules jdk.incubator.vector \
      -d out src/VectorScaleAdd.java
```

Run:

```bash
java --add-modules jdk.incubator.vector \
     -cp out VectorScaleAdd
```

At startup, the JDK may print a warning that an incubator module is being used. This is an API status notice, not a compilation error.

If the project uses named modules, declare the dependency in `module-info.java`:

```java
module vector.demo {
    requires jdk.incubator.vector;
}
```

The incubator module must still be present in the runtime image and module graph. When configuring a build tool or IDE, ensure the module is included in both compile and run/test configurations. The `--add-modules jdk.incubator.vector` flag does not replace the `requires` declaration of a named module.

## 3. Core types in the API

The `jdk.incubator.vector` package provides vector classes by primitive data type:

| Class | Lane type |
| --- | --- |
| `ByteVector` | `byte` |
| `ShortVector` | `short` |
| `IntVector` | `int` |
| `LongVector` | `long` |
| `FloatVector` | `float` |
| `DoubleVector` | `double` |

Several common supporting types:

- `VectorSpecies<E>` describes the element type and shape, from which the number of lanes in the vector is known.
- `VectorShape` describes the vector size in bits.
- `VectorMask<E>` represents selected or ignored lanes.
- `VectorShuffle<E>` represents how lanes are rearranged.
- `VectorOperators` contains operator tokens such as `ADD`, `MUL`, `MIN`, `MAX`, and comparison operators.

Vectors are immutable: operations such as `add`, `mul`, or `max` produce a new result vector without modifying the input vectors. Do not use `==` to compare vector values; if content comparison is needed, use `equals` or convert to arrays in tests.

## 4. Choosing a platform-appropriate species

Every vector has a fixed lane count determined by its species. Instead of hard-coding `SPECIES_128`, `SPECIES_256`, or `SPECIES_512`, start with the runtime-preferred species:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` chooses a shape suited to the current platform for that lane type. `SPECIES.length()` returns the lane count; `SPECIES.vectorBitSize()` returns the total vector size in bits. The API documentation recommends keeping the species in a `static final` field so the runtime compiler can optimize vector creation and usage.

Do not assume two different species can be mixed in a single lane-wise operation. Normally, input vectors must have the same species—that is, the same lane type and shape.

## 5. Complete example: computing `out[i] = alpha * a[i] + b[i]`

The following example processes two `float` arrays using a vector loop, then handles any remaining elements with a scalar loop. This is a common pattern when the array length is not divisible by the lane count.

Create `src/VectorScaleAdd.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorScaleAdd {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void scaleAdd(
            float[] a, float[] b, float alpha, float[] out) {

        if (a.length != b.length || out.length != a.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        // Process only elements belonging to full vectors.
        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);

            FloatVector result = va.mul(alpha).add(vb);
            result.intoArray(out, i);
        }

        // Process the trailing elements that do not fill a whole vector.
        for (; i < a.length; i++) {
            out[i] = alpha * a[i] + b[i];
        }
    }

    static void scaleAddScalar(
            float[] a, float[] b, float alpha, float[] out) {
        for (int i = 0; i < a.length; i++) {
            out[i] = alpha * a[i] + b[i];
        }
    }

    public static void main(String[] args) {
        int length = SPECIES.length() * 3 + 5;
        float[] a = new float[length];
        float[] b = new float[length];
        float[] vectorResult = new float[length];
        float[] scalarResult = new float[length];

        for (int i = 0; i < length; i++) {
            a[i] = i * 0.25f - 3.0f;
            b[i] = (i % 11) - 5.0f;
        }

        float alpha = 1.75f;
        scaleAdd(a, b, alpha, vectorResult);
        scaleAddScalar(a, b, alpha, scalarResult);

        float maxAbsoluteError = 0.0f;
        for (int i = 0; i < length; i++) {
            float error = Math.abs(vectorResult[i] - scalarResult[i]);
            maxAbsoluteError = Math.max(maxAbsoluteError, error);

            float tolerance = 1.0e-5f
                    * Math.max(1.0f, Math.abs(scalarResult[i]));
            if (error > tolerance) {
                throw new AssertionError(
                        "Mismatch at index " + i
                                + ": vector=" + vectorResult[i]
                                + ", scalar=" + scalarResult[i]);
            }
        }

        int vectorElements = SPECIES.loopBound(length);
        System.out.println("Species: " + SPECIES);
        System.out.println("Lanes per vector: " + SPECIES.length());
        System.out.println("Vectorized elements: " + vectorElements);
        System.out.println("Scalar tail elements: "
                + (length - vectorElements));
        System.out.println("Max absolute error: " + maxAbsoluteError);
        System.out.println("Vector result matches scalar reference.");
    }
}
```

Compile and run using the two commands from the preparation section. The array length is built from `SPECIES.length()` so the example always has several full vectors plus five scalar tail elements, regardless of how many lanes the machine's preferred species has.

### Reading the processing flow

1. `FloatVector.SPECIES_PREFERRED` selects the species for type `float` on the running platform.
2. `SPECIES.loopBound(length)` returns the largest bound such that the prefix length is a multiple of the lane count.
3. `FloatVector.fromArray(SPECIES, a, i)` loads a vector from the array starting at `i`.
4. `mul(alpha)` multiplies each lane by scalar `alpha`; the scalar is semantically broadcast across the lanes.
5. `add(vb)` adds corresponding lanes of the two vectors.
6. `intoArray(out, i)` writes the result back to the array.
7. The final scalar loop handles the remaining elements that do not fill a full vector, without reading past the array bounds.

## 6. Handling trailing elements with a mask

Besides using `loopBound` followed by a scalar tail loop, the Vector API can use `VectorMask` to process an incomplete final vector as well. The mask enables only lanes with valid indices:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

static void scaleAddMasked(
        float[] a, float[] b, float alpha, float[] out) {
    if (a.length != b.length || out.length != a.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int step = SPECIES.length();
    for (long offset = 0; offset < a.length; offset += step) {
        int i = (int) offset;
        VectorMask<Float> mask = SPECIES.indexInRange(offset, (long) a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.mul(alpha).add(vb).intoArray(out, i, mask);
    }
}
```

On the final iteration, out-of-range lanes are unset in the mask. `fromArray(..., mask)` reads only enabled lanes and fills unselected lanes with zero; `intoArray(..., mask)` writes only enabled lanes. As a result, no separate scalar loop is needed.

Both strategies are valid. Benchmark on real workloads to pick the right approach; masks are not inherently faster than a scalar tail on every CPU.

## 7. Comparing lanes and using masks for conditionals

Masks let you express per-lane conditionals. For example, create a new vector in which negative values are replaced by zero:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

// Assume SPECIES, input, output, and offset are already declared.
FloatVector values = FloatVector.fromArray(SPECIES, input, offset);
VectorMask<Float> negative =
        values.compare(VectorOperators.LT, 0.0f);

FloatVector nonNegative = values.blend(0.0f, negative);
nonNegative.intoArray(output, offset);
```

`compare` produces a per-lane mask. `blend` replaces selected lanes with the scalar value `0.0f`; unselected lanes keep their values from the original vector. When processing arrays with an incomplete tail, combine the conditional mask with the range mask so you do not read or write out of bounds.

Masks can also control overloads of `add`, `mul`, `div`, `fromArray`, and `intoArray`. Unset lanes do not perform the corresponding operation; this is how lane-wise conditional branching is expressed while staying within the SIMD model.

## 8. Reduction: combining lanes into a single value

Some operations need a scalar result, such as computing a sum or finding a maximum value. `reduceLanes` combines lanes using an associative operator:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

FloatVector values = FloatVector.fromArray(SPECIES, input, offset);
float partialSum = values.reduceLanes(VectorOperators.ADD);
```

For long arrays, accumulate vectors first and then reduce, or add the tail afterward:

```java
static float sum(float[] values) {
    int upperBound = SPECIES.loopBound(values.length);
    FloatVector vectorSum = FloatVector.zero(SPECIES);

    int i = 0;
    for (; i < upperBound; i += SPECIES.length()) {
        FloatVector v = FloatVector.fromArray(SPECIES, values, i);
        vectorSum = vectorSum.add(v);
    }

    float result = vectorSum.reduceLanes(VectorOperators.ADD);
    for (; i < values.length; i++) {
        result += values[i];
    }
    return result;
}
```

For `float` and `double`, the addition order in a reduction may differ from the sequential addition order of a scalar loop. Due to floating-point behavior, results may differ by a few ULPs or more depending on the data. If the problem requires bit-for-bit deterministic results, specify the summation rule explicitly and test against that contract; do not assume vector reduction yields identical results to scalar code.

For `int` and `long`, vector addition follows the overflow semantics of the corresponding primitive type. If the application needs overflow detection instead of wrap-around, design separate checks; do not treat lane-wise addition as `Math.addExact`.

## 9. FMA and commonly used operations

The Vector API provides familiar lane-wise operations such as `add`, `sub`, `mul`, `div`, `min`, `max`, `abs`, `neg`, `compare`, and general operators via `lanewise`. Several operations have mask-accepting overloads.

For multiply-then-add formulas, `fma` performs a lane-wise fused multiply-add:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;

// Assume a, b, and c are vectors of the same species.
FloatVector result = a.fma(b, c);
```

FMA computes `a * b + c` with extended intermediate precision and rounds once, so the result may differ from `a.mul(b).add(c)`. Use it only when FMA arithmetic semantics match the requirements; do not mechanically replace an operation chain if the program must preserve step-by-step rounding rules.

## 10. When does the Vector API actually help?

The Vector API suits computations with many independent elements of the same data type and minimal loop-carried dependencies. For example:

- Adding, multiplying, normalizing, or clamping numeric arrays.
- Computing sums, min/max, dot products, and certain reductions.
- Processing pixels, color channels, signals, or columnar data.
- Certain numeric kernels in simulations, data analytics, and inference.

The Vector API is usually less suitable when:

- Each element has complex branching and strong inter-element data dependencies.
- Work is primarily I/O-bound or time is dominated by non-contiguous memory access.
- Arrays are too small, making setup/load/store overhead larger than the computation itself.
- The algorithm depends on the exact order of floating-point addition.
- The target CPU/runtime lacks appropriate SIMD support; the API still runs correctly but may offer no speedup.

Java 27 documentation notes that the implementation is best optimized on Intel x64 with AVX2 through AVX-512 and ARM AArch64 with NEON. The API is designed to work on platforms without dedicated SIMD hardware, though special performance gains should not be expected there. Instruction set and mask support can vary across JDKs, CPUs, and updates; check the documentation for the exact target runtime.

## 11. Measuring performance and verifying correctness

Do not conclude the Vector API is faster from lane count alone. Actual performance depends on the CPU, JDK, data size, cache, memory bandwidth, loop structure, and JIT optimization level.

When evaluating:

1. Write a clear scalar implementation as a baseline.
2. Verify both implementations produce correct results on normal data, edge cases, and sizes not divisible by the lane count.
3. Use JMH or an appropriate benchmark harness with warm-up, multiple measurement iterations, and multiple forks.
4. Measure on the actual target deployment hardware and JDK; record the CPU, instruction set, JDK version, and chosen species.
5. Use sufficiently large data and enough repetitions to avoid measuring mostly startup, allocation, or system noise.
6. Measure both throughput and latency; check whether the kernel is CPU-bound or memory-bandwidth-bound.
7. Do not skip result verification just to make the benchmark faster.

Because the Vector API is an incubator, benchmarks also need to be re-run when upgrading the JDK: the implementation or API may change between releases.

## 12. Module configuration in Maven, Gradle, and IDEs

For Maven or Gradle, pass `--add-modules jdk.incubator.vector` to both the compiler and the JVM running tests/application. Exact configuration depends on plugins and build tool versions; confirm that both processes use JDK 27.

For an IDE, add `--add-modules jdk.incubator.vector` to the VM options of the run configuration and the corresponding compiler/module configuration. If the IDE reports that package `jdk.incubator.vector` cannot be found, check the Project SDK, language/runtime JDK, and module options before modifying source code.

## 13. Limitations and adoption recommendations

- The Vector API in JDK 27 is the 12th incubator under JEP 537, not a preview feature and not yet stable. Use `--add-modules`, not `--enable-preview`.
- The official module summary explicitly states that this is an incubating feature and may be removed in a future release. Do not expose `Vector`, `FloatVector`, or `VectorSpecies` in public APIs requiring long-term compatibility.
- Use `SPECIES_PREFERRED` rather than assuming a fixed vector width. Handle trailing elements with `loopBound`/scalar tail or a mask.
- Vectors are immutable and value-based; keep them primarily in local variables and avoid relying on object identity or storing them pervasively in fields/arrays.
- Check overflow, NaN, infinity, signed zero, and reduction accuracy against business requirements.
- Do not assume every operation has optimal SIMD instructions on every CPU. Specifically, JDK 27 documentation notes that floating-point transcendental operations such as `SIN` and `LOG` do not have optimized vector instructions in the current implementation.
- For production code requiring stability, prefer clear scalar Java and let the JIT optimize suitable loops; use the Vector API only when the organization accepts incubator status and benefits have been measured on target hardware. If stable SIMD across multiple JDKs is required, choose a library or native implementation with an explicit support contract.

## References

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): incubator status and goals in Java 27.
- [JDK 27 Release Notes — Vector API](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms the Vector API is in its 12th incubator round in JDK 27.
- [Module `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): module description and incubating status.
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): vector model, species, mask, shuffle, and operators.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): SIMD, lane-wise operations, shapes, species, and hardware limitations.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `SPECIES_PREFERRED`, `length`, `loopBound`, and `indexInRange`.
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html): array load/store, arithmetic, mask, FMA, and reduction for `float`.
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): representing and combining masks.
