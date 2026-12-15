# Vector API 11th Incubator in Java 26, 12th Incubator in Java 27

## Objectives

After this lesson, you can:

- Explain SIMD and how the Vector API expresses multiple operations across lanes in a vector.
- Distinguish the Vector API from scalar loops and JIT auto-vectorization.
- Understand the role of `VectorSpecies`, vector shape, lanes, masks, and lane-wise operations.
- Write a kernel to multiply two `float` arrays using the Vector API, properly handling trailing elements that do not fill a full vector.
- Compile and run applications with the incubator module on JDK 26 and JDK 27.
- Evaluate performance using benchmarks with a scalar baseline and determine when not to use the Vector API.
- Recognize that the Vector API remains an incubator feature in both releases and is not yet a stable Java SE API.

## 1. What problem does the Vector API solve?

Many workloads perform the same operation over large amounts of data: adding two numeric arrays, matrix multiplication, signal processing, image filtering, statistical calculations, encryption, or numerical inference. The traditional scalar approach processes one element at a time:

~~~java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] * b[i];
}
~~~

Modern CPUs have SIMD (Single Instruction, Multiple Data) instruction sets. A single SIMD instruction can perform the same operation on multiple values simultaneously. For example, instead of multiplying one pair of numbers, the CPU can multiply multiple pairs of `float` numbers in the lanes of a vector register.

The Vector API provides a way to express this operation in Java. The application describes data and operations in terms of vectors; the HotSpot JIT can compile them into SIMD instructions suited for the running CPU. The API abstracts away differences between hardware instruction sets such as AVX on x64 and NEON on AArch64.

The Vector API is useful when:

- Data can be processed element-independently or in lane groups.
- The same operation is repeated over large arrays or buffers.
- Most of the cost lies in arithmetic computation and data can be loaded/stored efficiently.
- Correctness and performance can be verified on the actual deployment CPUs.

It is not an automatic speedup solution for every loop. If the workload is bound by I/O, random memory access, complex branching, object allocation, or non-vectorizable method calls, SIMD may not yield significant improvement.

## 2. History and status in Java 26 and Java 27

The Vector API remains in incubator status across the two recent releases:

| JDK | JEP | Incubator Round | Status |
|---|---|---:|---|
| JDK 26 | JEP 529 – Vector API | 11th | Incubator module `jdk.incubator.vector` |
| JDK 27 | JEP 537 – Vector API | 12th | Continues as incubator module `jdk.incubator.vector` |

JDK 26 ships the Vector API in its 11th incubator round. JDK 27 continues with the 12th round; the API is still distributed in an incubator module and has not become a final Java SE API. The incubator round number merely indicates that this is the next experimental iteration of the same API; it does not mean the API has been standardized after 12 rounds.

Oracle JDK 26 and JDK 27 both mark the `jdk.incubator.vector` module as *Incubating Feature. Will be removed in a future release*. This means the API may change or be removed in a subsequent release. Do not treat source code, API signatures, or binaries depending on it as a long-term compatibility contract.

The Vector API continues to incubate while the necessary language and runtime foundations from Project Valhalla are being finalized. Vectors are data values that do not require ordinary identity semantics; integration with value classes and generic specialization may influence the long-term shape of the API. Therefore, continuing to incubate is a deliberate decision to avoid standardizing a design before its foundational dependencies are ready.

**Distinguishing incubator from preview:**

- The Vector API is an **incubator module**. The `jdk.incubator.vector` module must be added at compile/run time.
- Preview language/API features typically require `--enable-preview` at both compiler and runtime.
- Using the Vector API alone does not require `--enable-preview`. If the program simultaneously uses another preview feature, configure preview separately for that feature.

## 3. Core concepts

### Vector and lane

A `Vector` is an immutable sequence of a fixed number of lanes. Each lane holds a primitive value of the same type, such as `int`, `long`, `float`, or `double`.

For example, a 256-bit `float` vector contains 8 lanes, because each `float` occupies 32 bits:

~~~text
FloatVector 256 bit
+--------+--------+--------+--------+--------+--------+--------+--------+
| lane 0 | lane 1 | lane 2 | lane 3 | lane 4 | lane 5 | lane 6 | lane 7 |
|  1.0   |  2.0   |  3.0   |  4.0   |  5.0   |  6.0   |  7.0   |  8.0   |
+--------+--------+--------+--------+--------+--------+--------+--------+
             a single vector operation can process all lanes simultaneously
~~~

The operation `va.mul(vb)` multiplies the corresponding lanes of two vectors and produces a result vector of the same species. Vectors are not mutated in place; the method returns a new vector value.

### VectorSpecies and vector shape

`VectorSpecies<E>` describes a family of vectors with the same element type and shape. The shape represents the vector width, for example 128, 256, or 512 bits. The number of lanes depends on both the shape and the element type.

Constants such as `FloatVector.SPECIES_128`, `SPECIES_256`, and `SPECIES_512` select a specific shape. `FloatVector.SPECIES_PREFERRED` asks the runtime to choose the species best suited to the current platform.

In cross-platform code, prefer `SPECIES_PREFERRED` rather than assuming every CPU supports a fixed width. If a shape unsupported by the CPU is chosen, the API still has a default scalar implementation, but the code may not compile into the desired SIMD instructions.

### Lane-wise operations

A lane-wise operation applies the same scalar operation to each pair of corresponding lanes:

| Vector operation | Per-lane meaning |
|---|---|
| `va.add(vb)` | Add two values at the same position |
| `va.sub(vb)` | Subtract two values at the same position |
| `va.mul(vb)` | Multiply two values at the same position |
| `va.div(vb)` | Divide two values at the same position |
| `va.min(vb)`, `va.max(vb)` | Select lane-wise min/max |
| `va.compare(VectorOperators.LT, vb)` | Compare lane-wise and return a mask |

In addition to lane-wise operations, the API also has cross-lane operations such as shuffle, rearrange, compress, and reduction operations to combine multiple lanes into a single scalar value.

### Mask and conditions

`VectorMask<E>` holds one boolean bit per lane. A mask allows processing only the lanes that satisfy a condition or fall within the valid data range.

For example, if an array has 10 elements while a vector has 8 lanes, the first iteration processes 8 elements; the next iteration has only 2 elements left. A mask can mark the 2 valid lanes and prevent out-of-bounds loads/stores.

## 4. Example: multiplying two float arrays with the Vector API

The following example uses the platform's preferred species, processes full vector chunks first, and handles the tail in scalar code:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            FloatVector vr = va.mul(vb);
            vr.intoArray(result, i);
        }

        // Process the remaining elements that do not fill a full vector.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
        float[] b = {2, 2, 2, 2, 2, 2, 2, 2, 2, 2};
        float[] result = new float[a.length];

        multiply(a, b, result);

        for (float value : result) {
            System.out.print(value + " ");
        }
    }
}
~~~

Explanation:

1. `SPECIES_PREFERRED` selects the vector species suitable for the CPU.
2. `SPECIES.length()` indicates how many elements each vector holds.
3. `loopBound(a.length)` returns the largest bound not exceeding the array length that is divisible by the lane count.
4. `fromArray` loads lanes from the array.
5. `mul` multiplies corresponding lanes.
6. `intoArray` writes the result vector back to the array.
7. The final scalar loop handles the tail when the element count is not divisible by the lane count.

Do not compute the bound manually using a bitwise expression such as `length & ~(species.length() - 1)`. That assumes the lane count is a power of 2; the API does not require all future shapes to satisfy this assumption. Use `loopBound()` so the code stays correct for whichever species the runtime chooses.

## 5. Handling the tail with a mask

You can write the loop using only a mask for both full vectors and the trailing part:

~~~java
static void multiplyMasked(float[] a, float[] b, float[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        FloatVector vr = va.mul(vb);

        vr.intoArray(result, i, mask);
    }
}
~~~

`indexInRange(i, a.length)` creates a mask that enables only the lanes whose indices fall within the array. Unset lanes do not perform the corresponding load/store operations.

The mask approach is simple and easy to generalize to many cases. However, creating and applying a mask on every iteration can incur extra overhead. For large arrays, using `loopBound()` plus a scalar tail loop is usually the option to benchmark first. For data with complex boundaries or when multiple non-contiguous regions must be processed, masked operations can make the code clearer.

## 6. Comparisons and conditional processing with masks

Masks let you replace certain scalar branches with operations on selected lanes. For example, setting negative values to 0:

~~~java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;

static FloatVector clampToZero(FloatVector values) {
    FloatVector zero = FloatVector.zero(values.species());
    VectorMask<Float> negative = values.compare(VectorOperators.LT, zero);
    return values.blend(zero, negative);
}
~~~

Where:

- `compare(VectorOperators.LT, zero)` compares each lane against 0 and creates a mask.
- `blend(zero, negative)` selects values from the `zero` vector at lanes where the mask is set; the remaining lanes keep their original values.

This is an illustrative example of mask usage. For a specific kernel, verify the exact overload for the vector type and benchmark on the target JDK.

Masks are also useful for array access, conditional filtering, tail handling, and operations where some lanes are invalid. Do not assume a mask always makes an operation faster; performance depends on the CPU and the JIT's instruction lowering capabilities.

## 7. Species, shape, and portability

The Vector API lets you write an algorithm without hard-coding a specific lane count. A portable kernel should:

- Obtain the species from `SPECIES_PREFERRED` or query a species suited to the data type.
- Use `species.length()` to step across lanes.
- Use `loopBound()` or a mask to handle array bounds.
- Ensure vectors participating in a lane-wise operation share the same species.
- Not rely on vectors always being 128, 256, or 512 bits wide.
- Verify fallback behavior and correctness across all CPU architectures the application supports.

A vector with element type `float` and a 256-bit shape has 8 lanes; a `double` vector of the same shape has only 4 lanes. Therefore, do not use a single lane-count constant across multiple data types. Use `VectorSpecies` to obtain the corresponding shape and lane count.

## 8. Arithmetic correctness considerations

SIMD changes how operations are grouped. For integers, overflow must be considered according to the primitive type; Java integer addition or multiplication still follows target-type wrap-around overflow semantics. The Vector API does not automatically check overflow per lane.

For `float` and `double`, operation execution order can affect results due to IEEE 754. Reduction operations such as summing multiple lanes may group additions differently from a scalar loop. Floating-point numbers are not strictly associative:

~~~text
(a + b) + c can differ from a + (b + c)
~~~

Therefore:

- Do not require bit-for-bit equality if the algorithm changes operation order and the domain permits tolerance.
- Set an appropriate tolerance and test extreme values, NaN, infinity, subnormals, and zero signs.
- If results must be reproduced identically per business rules, check the semantics of each operation and avoid uncontrolled reductions.
- Check overflow, lane conversions, and masks for each data type.
- Compare vector results against a reference scalar implementation across multiple datasets.

## 9. Main classes and structures of the API

| Component | Role |
|---|---|
| `Vector<E>` | General vector type and common operations |
| `IntVector`, `LongVector`, `FloatVector`, `DoubleVector` | Specialized vectors for primitive types |
| `VectorSpecies<E>` | Describes element type and shape |
| `VectorShape` | Represents vector width |
| `VectorMask<E>` | Selects lanes participating in an operation |
| `VectorShuffle<E>` | Controls lane permutation/movement |
| `VectorOperators` | Tokens describing lane-wise operations |
| `VectorMath` | Mathematical helper functions supporting vector operations |

Vectors and supporting types such as `VectorMask`, `VectorShuffle`, and `VectorSpecies` have value-based semantics. Avoid relying on identity comparison with `==`; use `equals()` when comparing values. Do not synchronize on vector instances. The API is designed to be immutable: operations return new results without mutating input vectors.

Avoid storing vectors in fields or array elements unless performance has been measured. The API documentation recommends preferring local variables, parameters, and `static final` constants for species values; storing value-based objects in fields or arrays can introduce undesirable representation overhead.

## 10. Compiling and running on JDK 26 and JDK 27

The Vector API resides in the incubator module `jdk.incubator.vector`. For classpath applications, add the module at both compile time and runtime.

### JDK 26

~~~bash
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector VectorMultiply
~~~

### JDK 27

~~~bash
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector VectorMultiply
~~~

Ensure both commands use the same target JDK. JDK 26 contains the 11th incubator round; JDK 27 contains the 12th round. When upgrading, recompile and test on the exact new JDK; do not assume binary or source compatibility of an incubator module across releases.

If the application uses the module system, declare the dependency in `module-info.java`:

~~~java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
~~~

Then compile and run the application on the module path. `--enable-preview` is not needed solely for using the Vector API; `--add-modules` or `requires` is how the incubator module is enabled.

The compiler will emit a warning that the module is using an incubating API. Do not suppress the warning without documenting this dependency in the build and release notes.

## 11. Measuring performance properly

A vector kernel can be faster than scalar on CPUs supporting SIMD, but there is no fixed speedup ratio. Effectiveness depends on:

- CPU architecture and instruction sets (e.g., AVX on x64, NEON on AArch64).
- Chosen vector shape and lane count.
- Data size, cache locality, and memory bandwidth.
- Cost of loads/stores, alignment, masks, and tail handling.
- The JIT's ability to compile the kernel into vector instructions.
- Warmup, compilation tier, background load, and measurement methodology.

When benchmarking, compare at least:

1. A clear and correct scalar implementation.
2. A Vector API implementation using `SPECIES_PREFERRED`.
3. Both mask-tail and `loopBound`-plus-scalar-tail variants if both are applicable.
4. Multiple data sizes, including cases smaller than one vector and data larger than cache.
5. The actual JDKs and CPUs on which the application will be deployed.

Use JMH for microbenchmarks instead of a hand-written loop using `System.nanoTime()`. Include warmup, multiple forks, stable input data, and prevent dead-code elimination. Verify output to ensure the benchmarks perform the same work. Do not run heavy profilers or different logging between the baseline and candidate if they skew measurements.

Some small workloads may be slower due to setup cost, bounds checks, or data movement. If a kernel is bound by memory bandwidth, increasing the number of vector operations does not necessarily improve throughput. Also do not assume JIT auto-vectorization of a scalar loop is always inferior to the Vector API; benchmark on the current JDK to determine the better choice.

## 12. When to use and when to avoid?

| Situation | Recommendation |
|---|---|
| Processing large numeric arrays with repeated operations and independent lanes | Worth trying the Vector API |
| Image processing, signal processing, numerical kernels | May fit well if the kernel maps cleanly to SIMD |
| Small data, operations executed only a few times | Keep simple scalar code until benchmarks prove vectors are needed |
| Primarily I/O-bound workloads or random data access | Vector API usually does not solve the main bottleneck |
| Logic with complex branching and dependencies between elements | Redesign the kernel; do not force mechanical vectorization |
| Public libraries needing a stable API across multiple JDKs | Avoid exposing incubator types in the public contract |
| Projects that can pin the JDK and accept incubator status | Can experiment in an internal module with a scalar fallback |

If using the Vector API in experimental production code, encapsulate it behind an internal abstraction, keep a scalar implementation as a fallback or correctness baseline, test on deployment CPUs/JDKs, and plan for API changes during upgrades.

## 13. Pre-adoption checklist

- [ ] Confirmed the kernel has sufficient data and lane independence.
- [ ] Used the preferred species rather than assuming vector width.
- [ ] Handled the tail using `loopBound()` and a scalar loop or a mask.
- [ ] Verified vectors share the same species before combining them.
- [ ] Tested results on boundary data and compared against a scalar baseline.
- [ ] Measured on target CPUs/JDKs using JMH.
- [ ] Evaluated floating-point tolerance and integer overflow.
- [ ] Added the `jdk.incubator.vector` module in build/runtime or `requires` in the module descriptor.
- [ ] Documented clearly that JDK 26 is the 11th incubator and JDK 27 is the 12th incubator.
- [ ] Did not expose the Vector API as a final Java SE API or assume long-term compatibility.

## Conclusion

The Vector API enables Java to express SIMD operations using vectors, lanes, species, and masks. JDK 26 continues the API at its 11th incubator round under JEP 529; JDK 27 continues at the 12th round under JEP 537. Both use the `jdk.incubator.vector` module, are not yet a stable Java SE API, and must be enabled with `--add-modules` or a `requires` declaration in the module system. To use it effectively, select `SPECIES_PREFERRED`, handle the tail properly, verify arithmetic semantics, and benchmark against a scalar baseline on actual deployment CPUs. Keep the incubator API behind an internal abstraction layer and re-verify when upgrading the JDK.

## References

- [JEP 529: Vector API (Eleventh Incubator), JDK 26](https://openjdk.org/jeps/529)
- [JEP 537: Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [Java 26 API – Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/module-summary.html)
- [Java 26 API – Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java 26 API – Vector](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [Java 26 API – VectorSpecies](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [Java 27 API – Module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html)
- [Java 27 API – Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
