# Hardware Limits, the JIT, and Scalar Fallback Paths

The Vector API lets you write lane-wise computations so the JVM can compile them into SIMD instructions on supported CPUs. However, **using the Vector API does not mean every operation is guaranteed to execute with SIMD**. Vector size must suit the platform, the JIT must be able to lower the operation to corresponding machine instructions, and the workload must be suitable enough for gains to outweigh processing overhead.

Current status in JDK 27: the Vector API remains in its **twelfth incubator** under JEP 537, in the `jdk.incubator.vector` module. It is an incubator API, not a preview feature. Therefore, enable the module with `--add-modules jdk.incubator.vector`; do not use `--enable-preview`. An incubator API may still change substantially or be removed in a later JDK release, so introduce it into projects only when API change risks are acceptable.

## 1. Status across Java versions

| Version | JEP | Status |
| --- | --- | --- |
| Java 16 | JEP 338 | Vector API – first incubator. |
| Java 17 | JEP 414 | Second incubator. |
| Java 18 | JEP 417 | Third incubator. |
| Java 19 | JEP 426 | Fourth incubator. |
| Java 20 | JEP 438 | Fifth incubator. |
| Java 21 | JEP 448 | Sixth incubator. |
| Java 22 | JEP 460 | Seventh incubator. |
| Java 23 | JEP 469 | Eighth incubator. |
| Java 24 | JEP 489 | Ninth incubator. |
| Java 25 | JEP 508 | Tenth incubator. |
| Java 26 | JEP 529 | Eleventh incubator. |
| Java 27 | JEP 537 | Twelfth incubator. |

JEP 537 continues maintaining the Vector API in JDK 27. Java SE 27 documentation still marks package `jdk.incubator.vector` as an **Incubating Feature** and notes it may be removed in a future release. JEP 548 for JDK 28 is currently a proposal for the thirteenth incubator round, not yet a final API or released preview. Therefore, when developing against JDK 27, treat the JDK 27 Javadoc as the API contract.

### How does Incubator differ from Preview?

| Criterion | Incubator API | Preview feature |
| --- | --- | --- |
| Purpose | Experimenting with and developing a new API/module. | Gathering feedback on a language feature or API before stabilization. |
| How to enable | Usually requires adding a module, e.g., `--add-modules jdk.incubator.vector`. | Enable preview at both compile and run via `--enable-preview`; compilation typically requires `--release` for that JDK. |
| Scope | API packaged in a separate incubator module. | Preview feature provided per specific JDK version. |
| Stability | May change substantially or be removed between versions. | May change before finalization; usable only with the matching preview version. |

For the Vector API on JDK 27, the right flag is `--add-modules jdk.incubator.vector`. Do not add `--enable-preview` because the Vector API is not a preview feature.

## 2. Vector shape and species determine lane count

A vector holds multiple independent primitive values called *lanes*. `VectorShape` defines vector capacity in bits; `VectorSpecies<E>` combines the element type and shape to define a concrete vector, including its lane count.

For example, a `float` vector with a 256-bit shape contains 8 lanes because each `float` is 32 bits. With the same shape, an `int` vector also has 8 lanes. If the shape is 512 bits, each vector can hold 16 `float` lanes or 16 `int` lanes.

JDK 27 defines shapes such as `S_64_BIT`, `S_128_BIT`, `S_256_BIT`, `S_512_BIT`, and `S_Max_BIT`. Not every CPU supports all shapes. Some platforms support only one shape, while others support multiple shapes; lane count and SIMD instruction availability therefore depend on both hardware and runtime.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorShape;
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Float> preferredFloat = FloatVector.SPECIES_PREFERRED;
VectorSpecies<Integer> preferredInt = IntVector.SPECIES_PREFERRED;

System.out.println("Preferred shape: " + VectorShape.preferredShape());
System.out.println("Float species: " + preferredFloat);
System.out.println("Float lanes: " + preferredFloat.length());
System.out.println("Float vector bits: " + preferredFloat.vectorBitSize());
System.out.println("Largest float shape: " + VectorShape.largestShapeFor(float.class));
System.out.println("Int species: " + preferredInt);
```

`VectorSpecies` is the object describing a combination of element type and shape. Vectors participating in the same lane-wise operation normally must have the same species so corresponding lanes pair properly.

## 3. Why use preferred species?

For most algorithms, start from the platform-preferred species:

```java
private static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;
```

Or use the general factory:

```java
VectorSpecies<Float> species = VectorSpecies.ofPreferred(float.class);
```

Preferred species are chosen for the current platform. `VectorShape.preferredShape()` picks the largest-capacity shape within the range supporting all lane types from `byte` to `double`, so preferred species across element types share the same shape. This is a convenient choice for portable code, especially when an algorithm must convert or reinterpret across lane types.

`VectorSpecies.ofLargestShape(float.class)` can find the largest shape specifically for `float`, but the largest shape for one type does not necessarily support every other lane type on every platform. If an algorithm needs to change lane types or reinterpret vectors, preferred species are generally more portable.

Do not hard-code `SPECIES_512` or assume the lane count is always 8, 16, or 32. A shape might run well on a server supporting AVX-512 yet fail to emit corresponding SIMD instructions on a CPU supporting only 256-bit vectors.

The JDK 27 Javadoc does not provide a general `isSupported()` method on `VectorSpecies` to directly query all hardware capabilities. Use preferred/largest shapes to discover suitable configurations, and write algorithms independent of a fixed shape.

## 4. The JIT may take a scalar execution path

The Vector API expresses operations at the Java level. When code becomes hot and is compiled, the JIT can lower lane-wise operations into CPU vector instructions—such as AVX on x86 or NEON/SVE on ARM—when supported by the runtime and hardware.

The JDK 27 package documentation states clearly: every operation has a **default scalar implementation**. If an operation cannot be compiled into hardware vector instructions, the runtime uses the default scalar implementation.

For example, suppose a program creates an `IntVector` with shape 512-bit on a platform supporting only 256-bit vectors. The JIT does not generate 512-bit SIMD instructions for that operation; the default scalar implementation still executes the lanes according to the operation's semantics. Thus, results remain API-correct, but the program does not gain speedup from a single 512-bit SIMD instruction.

This creates two layers of execution to distinguish:

1. **Scalar fallback inside the Vector API:** the runtime executes vector operations using a scalar implementation when it cannot lower operations into hardware vector instructions.
2. **Scalar tail in the algorithm:** application code processing trailing elements that do not fill a whole vector after the main vector loop.

Scalar fallback does not require the application to check the CPU and maintain two algorithm versions. The scalar tail is the piece of application code typically written so trailing array elements are not missed.

## 5. Practical example: multiplying two arrays with preferred species and scalar tail

The following example multiplies elements of two `float` arrays. The vector loop processes a number of elements that is a multiple of the lane count; the scalar loop handles the remainder.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;
import java.util.Arrays;

public final class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;

    public static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        // Vector loop: every load/store has a full SPECIES.length() lanes.
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(vb).intoArray(result, i);
        }

        // Scalar tail: process remaining elements.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = new float[33];
        float[] b = new float[33];
        float[] result = new float[33];

        for (int i = 0; i < a.length; i++) {
            a[i] = i;
            b[i] = 2.0f;
        }

        multiply(a, b, result);
        System.out.println("Species: " + SPECIES);
        System.out.println(Arrays.toString(result));
    }
}
```

`loopBound(length)` returns the largest multiple of `SPECIES.length()` not exceeding `length`. For instance, with an 8-lane species and a 19-element array, `loopBound(19)` returns 16. The vector loop processes indices 0–15; the scalar tail processes 16–18.

Do not replace `loopBound()` with a bit-mask formula such as `length & ~(lanes - 1)` unless you have proven the lane count is a power of two. The Javadoc warns that `S_Max_BIT` can yield a non-power-of-two lane count; using the API helper avoids invalid assumptions.

## 6. Another option: a mask for the final vector

If you want to handle the tail with a masked vector operation, use `indexInRange(...)`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

private static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

static void multiplyMasked(float[] a, float[] b, float[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);
        va.mul(vb).intoArray(result, i, mask);
    }
}
```

Lanes unset by the mask do not read or write outside array bounds. A masked load does not access disabled lanes; a masked store preserves corresponding positions. This approach is concise and handles arrays of any length correctly, though using a mask in every iteration can reduce performance when most iterations have full lanes. Therefore, for large arrays, a `loopBound()` loop plus a scalar tail is typically a good starting point for benchmarking.

## 7. What happens when choosing a shape unsupported by the CPU?

The JDK 27 Javadoc gives a concrete case: if a program uses `IntVector` with shape `S_512_BIT` on a platform supporting only 256-bit vectors, that operation is not compiled into 512-bit hardware vector instructions. The runtime uses the default scalar implementation.

This has three consequences:

- **Correctness:** the operation still produces results conforming to the Vector API's lane-wise semantics. You do not need to write a separate algorithm just to stay correct when SIMD is absent.
- **Performance:** there is no speedup guarantee. The scalar path can match or run slower than a direct scalar loop due to abstraction, vector construction, load/store, and related check costs.
- **Portability:** hard-coding a shape causes performance to swing widely across CPUs; selecting a preferred species helps the runtime pick a better-fitting shape.

Fallback preserving per-operation semantics does not mean every vector algorithm always produces bit-for-bit identical results to an arbitrary scalar loop. For reductions, lane combination order may differ from sequential addition; floating-point numbers may differ in trailing bits due to rounding. If an application requires a specific accumulation order or bitwise-stable results, define the algorithm and test those numerical conditions separately.

## 8. Even with SIMD hardware, speedups are not guaranteed

Even when the preferred species matches a hardware-supported shape, SIMD does not guarantee a faster program. Several factors commonly limit speed:

| Factor | Impact |
| --- | --- |
| Array too short | Costs of vector operation calls, checks, and tail handling may outweigh lane-parallel gains. |
| Memory bandwidth | Operations reading/writing lots of data may be bottlenecked by memory bandwidth rather than compute capacity. |
| Operation lacks matching instructions | The JIT may have to emit multiple instructions or use the scalar implementation. |
| Complex cross-lane/shuffles | Moving data across lanes can incur significant overhead. |
| Mask on every iteration | Masks may require extra instructions or inhibit optimizations, depending on CPU and operation. |
| Code not hot enough | The JIT has not yet compiled the code into optimized machine instructions. |
| Register pressure | Too many temporary vectors can increase spills/reloads and hurt performance. |
| Unsuitable data patterns | Cache misses, branches, loop-carried dependencies, or scattered memory accesses reduce SIMD gains. |

The Vector API provides an explicit way to express vector computation for the runtime to optimize. It is neither a promise that every method call maps to a single SIMD instruction nor a guarantee of a speedup factor.

## 9. When does the JIT auto-vectorize scalar loops?

HotSpot can auto-vectorize certain scalar loops without the Vector API, though this capability depends on loop shape, dependencies, data types, target CPU, and compiler version. A simple loop may be optimized; a loop with dependencies or complex structure may not be vectorized.

The Vector API is useful when an algorithm needs to express lane-wise operations, masks, shuffles, reductions, or lane conversions explicitly. It gives developers control over vector structure at the Java level rather than hoping the auto-vectorizer recognizes the loop pattern.

Before converting a loop to the Vector API:

1. Measure the current scalar version on real workloads.
2. Determine whether the loop is actually a CPU hotspot.
3. Check whether the JIT may already be auto-vectorizing the loop.
4. Try the Vector API with the preferred species and an appropriate tail strategy.
5. Re-measure after warm-up, with sufficiently large data and a stable environment.
6. Verify correctness, numerical accuracy, and performance on target CPUs.

Do not conclude SIMD is faster purely from lane count. More lanes represent the potential to process more elements per operation; actual speed also depends on instructions, memory, and the compiler.

## 10. Notes on value-based vector objects

The JDK 27 Javadoc recommends treating `Vector`, its subtypes, `VectorMask`, `VectorShuffle`, and `VectorSpecies` as value-based classes. Avoid identity-sensitive operations such as `==` to compare two vectors; use `equals(...)` when value comparison is needed.

Keep species in `static final` fields or locals/parameters so the runtime compiler can optimize vector creation and usage. Avoid storing temporary vectors in fields or arrays without a specific reason; doing so is semantically valid but may reduce compiler optimization opportunities.

## 11. Compiling and running on JDK 27

The Vector API is an incubator module, so enable the module at both compile and run time:

```bash
javac --add-modules jdk.incubator.vector --release 27 -d out VectorMultiply.java
java --add-modules jdk.incubator.vector -cp out VectorMultiply
```

Do not add `--enable-preview`. If using a module descriptor for a modular application, declare the dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

The compiler/runtime may emit a warning that an incubating module is in use. This is an API status indicator, not a build error. Monitor JEP changes and re-verify code when upgrading JDKs.

## 12. When to use and when to avoid?

**Consider the Vector API when:**

- The software has heavy numeric workloads processing many elements of the same type.
- Profiling shows a scalar loop is a CPU hotspot.
- The algorithm can be expressed with lane-wise operations, masks, or shuffles.
- The project accepts depending on an incubator module and re-testing upon JDK upgrades.
- Benchmarks on target CPUs demonstrate real gains.

**Prefer scalar loops / stable APIs when:**

- Data volume is small or work is not compute-bound.
- Simple loops are already sufficiently optimized by the JIT.
- The project must depend on stable Java SE APIs and cannot accept incubator APIs.
- Performance has not been measured and proven to be a bottleneck.

The Vector API does not replace arrays, collections, or the Stream API in all scenarios. Use the simplest data structures and algorithms that meet requirements; introduce vectorization only when measurements prove a benefit.

## 13. Hardware and fallback checklist

- [ ] Confirm that the Vector API on JDK 27 is incubator, not preview.
- [ ] Use `--add-modules jdk.incubator.vector` at compile/run; do not use `--enable-preview` for this API.
- [ ] Prefer `SPECIES_PREFERRED` or `VectorSpecies.ofPreferred(...)` instead of hard-coding shapes.
- [ ] Do not assume a fixed lane count or that it is always a power of two.
- [ ] Use `loopBound()` and a scalar tail, or an `indexInRange()` mask, to handle trailing elements.
- [ ] Remember that shapes unsupported by hardware may go through a scalar implementation.
- [ ] Do not treat scalar fallback as an error; it is the execution path preserving semantics when no suitable vector instruction exists.
- [ ] Do not treat scalar fallback or preferred species as a performance guarantee.
- [ ] Benchmark after warm-up on real hardware and workloads.
- [ ] Test numerical accuracy, especially for floating-point reductions.
- [ ] Track subsequent incubator rounds before upgrading the JDK.

## References

- [JEP 537 – Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): JDK 27 incubator status.
- [Java SE 27 API – Package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): performance notes, scalar implementation, preferred species, `loopBound`, and scalar tail.
- [Java SE 27 API – `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): vector lanes, shapes, species, and semantics of lane-wise operations.
- [Java SE 27 API – `VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `ofPreferred`, `ofLargestShape`, `length`, `loopBound`, and `indexInRange`.
- [Java SE 27 API – `VectorShape`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html): preferred shape, largest shape, and defined shapes.
- [Oracle JDK 27 Release Notes – Vector API (Twelfth Incubator)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms the Vector API is an incubating API in JDK 27.
- [JEP 529 – Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): prior version history in JDK 26.
- [JEP 548 – Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548): proposed for JDK 28; not yet a final API or released preview at the time of writing.
