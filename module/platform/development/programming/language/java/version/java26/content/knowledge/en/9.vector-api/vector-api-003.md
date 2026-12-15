# SIMD, Lanes, and Relationship to Scalar Computation

The Vector API lets you express computations over multiple elements of the same type using a single vector expression. Instead of describing one multiplication per pair of numbers as in a *scalar loop*, the program loads a group of elements into the **lanes** of a vector and applies the same multiplication to all lanes. When supported by the CPU and JIT, the JVM can compile that computation into SIMD (*Single Instruction, Multiple Data*) instructions so hardware processes multiple elements in a single operation.

The Vector API belongs to the `jdk.incubator.vector` module. In JDK 26, the API is in its **Eleventh Incubator — JEP 529** round; JDK 27 continues in its **Twelfth Incubator — JEP 537** round. It remains an incubator API that may change or be removed in future JDK releases. This lesson explains the SIMD model, lanes, and how it compares to scalar code using the JDK 26/27 API.

## 1. From scalar to SIMD

A scalar computation processes each value individually. For example, multiplying two arrays:

```java
static void scalarMultiply(float[] a, float[] b, float[] result) {
    for (int i = 0; i < a.length; i++) {
        result[i] = a[i] * b[i];
    }
}
```

Semantically, each loop iteration performs one multiplication `a[i] * b[i]` and writes one result. The CPU may overlap execution of different instructions via pipelining, yet the Java code still expresses the operation element by element.

SIMD changes how data and operations are expressed. A vector holds multiple values of the same type; a vector operation such as `va.mul(vb)` applies the corresponding scalar multiplication to each pair of lanes:

```text
Scalar:
  a[0] * b[0] -> result[0]
  a[1] * b[1] -> result[1]
  a[2] * b[2] -> result[2]
  a[3] * b[3] -> result[3]

SIMD with 4 lanes:
  [a0, a1, a2, a3]
        *
  [b0, b1, b2, b3]
        =
  [r0, r1, r2, r3]
```

With SIMD, the same instruction kind is applied across multiple independent elements. Lanes can be processed in parallel by the CPU's vector registers and vector instructions. This is **data-level parallelism**. It does not mean Java creates four extra threads or automatically distributes work across multiple cores. A single Java thread can issue SIMD instructions that process multiple lanes.

Do not interpret "one instruction processing multiple lanes" as always completing in exactly one CPU cycle. Actual cycle count, throughput, and speed depend on microarchitecture, operation type, data, and memory bandwidth.

## 2. Lanes, vector shape, and species

A vector is a sequence with a fixed number of elements of the same element type. Each element in the sequence is called a **lane**. Lanes are indexed from `0` to `length() - 1`.

Three concepts to distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Element type (`ETYPE`) | Primitive type of each lane | `float`, `int`, `double` |
| Vector shape (`VSHAPE`) | Vector capacity in bits | 128 bit, 256 bit, 512 bit |
| Vector length (`VLENGTH`) | Number of lanes in the vector | A 256-bit vector holds 8 32-bit `float` lanes |

Illustrative example: a `float` vector with a 256-bit shape contains `256 / 32 = 8` lanes. With the same shape where each lane is a 64-bit `double`, the vector has `256 / 64 = 4` lanes.

A **`VectorSpecies<E>`** represents a specific combination of element type and shape. Vectors participating in a lane-wise operation generally must have the same species so corresponding lanes align at matching positions.

Do not assume every CPU supports 256-bit or 512-bit shapes. Appropriate shapes depend on platform architecture and capabilities. Therefore, for portable code, use the platform-selected species:

```java
private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` chooses the species with the shape preferred by the runtime for that element type. The lane count can differ across development machines, CI, and production. Always obtain the lane count from `SPECIES.length()` rather than hard-coding `4`, `8`, or `16`.

## 3. A lane-wise operation is a scalar operation repeated per lane

Most Vector API operations are *lane-wise*: the same scalar operator is applied independently to corresponding lanes of the input vectors.

Example with two four-lane vectors:

```text
va = [1.0, 2.0, 3.0, 4.0]
vb = [10.0, 20.0, 30.0, 40.0]

va.mul(vb)
   = [1*10, 2*20, 3*30, 4*40]
   = [10.0, 40.0, 90.0, 160.0]
```

This is the most direct way to understand the relationship between scalar and SIMD: scalar multiplication remains the underlying operation; the vector operation distributes it across lanes.

The Vector API also includes other operation groups:

- **Comparison**: compares corresponding lanes and produces a `VectorMask`, e.g., which lanes are greater than 0.
- **Masked operation**: performs the operation only on lanes enabled in the mask.
- **Reduction**: combines multiple lanes into a single scalar value, e.g., summing all lanes with `reduceLanes`.
- **Cross-lane operation**: moves or rearranges data across lanes, e.g., `rearrange` with `VectorShuffle`.

Reduction operations are especially important when moving from SIMD back to scalar. For example, summing: first elements are added lane-wise, then lanes are combined into a single number. With floating-point operations, the order of addition can change and cause slight result differences due to rounding rules; do not assume a reduction always produces the exact same bit pattern as a sequential scalar loop.

## 4. Comparing the same algorithm in scalar and vector forms

The following example performs element-wise multiplication of two `float` arrays. Both methods produce the same mathematical result, but the main data-processing section is expressed differently.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class SimdMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private SimdMultiply() {}

    private static void checkLengths(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
    }

    static void scalarMultiply(float[] a, float[] b, float[] result) {
        checkLengths(a, b, result);

        for (int i = 0; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    static void vectorMultiply(float[] a, float[] b, float[] result) {
        checkLengths(a, b, result);

        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        // Each iteration processes a group of SPECIES.length() elements.
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            FloatVector vc = va.mul(vb);
            vc.intoArray(result, i);
        }

        // Process the remaining elements that do not fill a full vector.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = {1, 2, 3, 4, 5};
        float[] b = {10, 20, 30, 40, 50};
        float[] result = new float[a.length];

        vectorMultiply(a, b, result);
        System.out.println(java.util.Arrays.toString(result));
    }
}
```

Output:

```text
[10.0, 40.0, 90.0, 160.0, 250.0]
```

In this example:

1. `SPECIES_PREFERRED` picks the shape suited for the current platform.
2. `SPECIES.length()` indicates how many elements each vector processes.
3. `SPECIES.loopBound(a.length)` returns the largest bound not exceeding the array length that is divisible by the lane count.
4. The vector loop runs only over the region with complete vectors.
5. The final scalar loop handles the tail with fewer than `SPECIES.length()` elements.

If the preferred species has 8 lanes while the array has only 5 elements, `loopBound(5)` is `0`; the entire array is processed by the scalar tail. If the array has 19 elements and the species has 8 lanes, two vector iterations process 16 elements, and the scalar loop processes the last 3 elements. The same code still works when the lane count differs on another machine.

## 5. Why is a scalar tail or mask needed?

An arbitrary array length is often not divisible by the lane count. If you call `fromArray` or `intoArray` with a full vector at the trailing position, the operation could read or write past the array bounds.

There are two common ways to handle this:

**Approach 1 — vector loop and scalar tail:** use `loopBound()` for full vectors, then use a regular scalar loop for the remainder. This approach is often suitable when most iterations have full vectors and only a short tail needs handling.

**Approach 2 — masked vector operation:** create a `VectorMask` to enable only the lanes within array bounds. For example:

```java
static void vectorMultiplyWithMask(float[] a, float[] b, float[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        var mask = SPECIES.indexInRange(i, a.length);
        var va = FloatVector.fromArray(SPECIES, a, i, mask);
        var vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.mul(vb).intoArray(result, i, mask);
    }
}
```

`indexInRange(i, a.length)` builds a mask enabling lanes whose corresponding indices lie within the array. Unset lanes do not participate in the masked operation; thus the final pass neither reads nor writes out of bounds.

Masks are useful when an algorithm inherently has per-lane conditions or needs clean boundary handling in a single loop. However, using a mask in every iteration can incur extra overhead. The Vector API documentation illustrates that an unmasked vector loop plus a scalar tail can be more efficient on large arrays. Measure on real workloads rather than assuming one approach is always faster.

## 6. Scalar fallback and portability

The Vector API is designed so Java code can run correctly on platforms with or without dedicated vector instructions. When the JIT can compile a vector operation into suitable hardware instructions, the computation can be accelerated. When that shape or operation cannot be compiled to vector instructions, the implementation has a fallback scalar implementation.

This yields two distinct properties:

- **Correctness:** code can still execute properly when suitable SIMD hardware is unavailable.
- **Performance:** without dedicated SIMD, there is generally no special speedup benefit; the scalar fallback is not guaranteed to be faster than a directly written scalar loop.

For example, if code hard-codes `IntVector.SPECIES_512` while the CPU/JVM only supports 256-bit vector shapes, the operation will not necessarily map to 512-bit instructions. The implementation may use the scalar fallback. Using `SPECIES_PREFERRED` helps the runtime pick a more appropriate shape and avoids wrong assumptions about vector width.

Do not confuse scalar fallback with scalar tail:

| Concept | Purpose |
| --- | --- |
| Scalar fallback | The runtime executes a vector operation via a scalar implementation when it cannot emit suitable vector instructions |
| Scalar tail | Application code handles trailing elements that do not fill a complete vector |

Both mechanisms may appear in the same program, yet they solve two different problems.

## 7. SIMD is not multithreading

The Vector API and concurrency address two different dimensions of performance:

| SIMD / Vector API | Multithreading / concurrency |
| --- | --- |
| Data parallelism: one operation across multiple lanes | Task parallelism: multiple threads executing different tasks |
| Typically exploits vector registers and vector instructions of a single CPU core | Can distribute work across multiple cores |
| Well suited for arithmetic loops, image/signal processing, encryption, matrix math | Well suited for independent requests, concurrent I/O, multiple background tasks |
| Does not create threads itself | Involves thread management, scheduling, and synchronization |

The two approaches can be combined. An application can use Structured Concurrency to handle multiple independent requests, while within each task using the Vector API for arithmetic over large data arrays. However, SIMD should not be used merely as a substitute for splitting independent tasks across multiple threads.

## 8. When can the Vector API be useful?

The Vector API best fits workloads with many elements of the same type and the same operation, for example:

- Multiplying, adding, normalizing, or transforming numeric arrays.
- Computing dot products, reductions, and certain linear operations.
- Processing images, audio, and signals in groups of pixels/samples.
- Certain steps in cryptography, checksums, data filtering, and numerical analysis.
- Algorithms operating on regularly structured data with few branches that can be expressed via lane-wise operations.

The Vector API is usually less useful when:

- Each element follows a very different control flow or has heavy branching hard to express with masks.
- The workload is bound by I/O or non-contiguous memory access rather than computation.
- Arrays are too small, where data setup/loading overhead outweighs vectorization gains.
- The operation lacks good vector support on the target platform and the scalar fallback is used.

HotSpot can also auto-vectorize some simple scalar loops. Therefore, one cannot conclude that rewriting with the Vector API is always faster. Keep a scalar baseline and benchmark both on the actual deployment JDK, CPU, data sizes, and data types. For Java benchmarks, use JMH with warmup and multiple runs; avoid running once with `System.nanoTime()` and drawing conclusions.

## 9. Points to watch when optimizing

- **Keep species stable:** declare the species in `static final` so the runtime compiler can optimize vector creation and usage.
- **Do not hard-code lane counts:** use `SPECIES.length()` and `SPECIES.loopBound()`.
- **Same species for input vectors:** lane-wise operations generally require vectors with the same shape and lane count.
- **Minimize unnecessary conversions and lane movement:** conversions, shuffles, and cross-lane operations can increase overhead.
- **Consider memory bandwidth:** increasing SIMD operations helps little if the program is already limited by memory read/write speed.
- **Verify exact semantics:** for floating-point reductions, addition order can differ from a scalar loop and affect rounding error.
- **Avoid identity assumptions:** `Vector`, `VectorMask`, `VectorShuffle`, and `VectorSpecies` are value-based classes. Do not use `==` to compare vector values; use `equals()` when checking equality.
- **Do not keep vector objects in arbitrary data structures:** prefer local variables and parameters; storing them in fields/arrays can impair optimization.

## 10. Incubator status and enabling the module

The Vector API is not a stable Java SE API. In JDK 26, JEP 529 continues incubation at round 11; JDK 27 continues with JEP 537, round 12. JDK 27 still provides the `jdk.incubator.vector` module; the incubator rounds continue because the API still depends on Project Valhalla capabilities before its long-term design can be finalized.

To compile a classpath program on JDK 26 or JDK 27, add the module at compile time:

```bash
javac --add-modules jdk.incubator.vector -d out src/SimdMultiply.java
```

At runtime, also add the module to the module graph:

```bash
java --add-modules jdk.incubator.vector -cp out SimdMultiply
```

The Vector API is an **incubator module**, so `--add-modules jdk.incubator.vector` is required; `--enable-preview` is not needed merely to use the Vector API. If running on a custom runtime image built with `jlink`, the image must include the `jdk.incubator.vector` module.

Because the API is still incubating, avoid exposing `jdk.incubator.vector.*` types in the public API of long-lived libraries if you cannot control the JDK version of consumers. You can place vectorized computation behind an internal abstraction and keep a scalar implementation as a fallback. When upgrading the JDK, re-read the JEP and API Specification and recompile/retest on the target JDK.

## Key takeaways

- A scalar loop expresses an operation element by element; SIMD applies the same operation across multiple lanes.
- A lane is one element of a vector; `VectorSpecies` specifies element type and vector shape.
- `SPECIES_PREFERRED` helps code adapt to the platform's preferred shape; do not hard-code lane counts.
- `loopBound()` allows processing full vectors, followed by a scalar tail for the remainder.
- `VectorMask` handles conditional lanes or trailing elements that do not fill a full vector.
- Scalar fallback preserves correctness when the runtime cannot emit vector instructions, but does not guarantee speedup.
- SIMD is data parallelism, not creating extra Java threads.
- The Vector API remains incubating: JDK 26 JEP 529, JDK 27 JEP 537; add the module with `--add-modules jdk.incubator.vector`.

## References

- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529) — status and goals of the Vector API in JDK 26.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — subsequent incubator round in JDK 27.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — confirms JEP 529 as Eleventh Incubator.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — confirms JEP 537 as Twelfth Incubator.
- [Package `jdk.incubator.vector`, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) — lane model, array multiplication examples, masks, scalar tail, and performance notes.
- [Class `Vector`, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — SIMD, lane-wise operations, vector shape, species, and reductions.
- [Class `VectorSpecies`, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — preferred species, `length()`, `loopBound()`, and `indexInRange()`.
- [Class `VectorMask`, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — per-lane condition representation.
- [Java 26 in IntelliJ IDEA](https://blog.jetbrains.com/idea/2026/03/java-26-in-intellij-idea/) and [Java 27 in IntelliJ IDEA](https://blog.jetbrains.com/idea/2026/09/java-27-in-intellij-idea/) — how to add the incubator module when running and Vector API status across the two JDK releases.
