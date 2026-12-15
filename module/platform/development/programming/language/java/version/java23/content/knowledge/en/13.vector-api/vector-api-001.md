# Vector API Status from Java 23 to Java 27

The Vector API is a JDK API for SIMD (Single Instruction, Multiple Data) computations: a single instruction can process multiple data elements simultaneously. This API lets developers express lane-wise operations in Java, which the JVM can then compile into vector instructions suited to the running CPU.

**As of November 29, 2026, the Vector API remains an incubator API.** Java 23 moved the API into its eighth incubator round via JEP 469; JDK 27, the latest GA release at this time, continues it in its twelfth round via JEP 537. The API has not become a stable part of Java SE and may still change or be removed in a future JDK.

## 1. What problem does the Vector API solve?

A scalar loop typically processes one element at a time:

```java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] * b[i];
}
```

With sufficiently large data and independent calculations, the CPU can process multiple elements in a single vector instruction. This is SIMD. For example, a 256-bit vector can hold eight 32-bit `float` values; a single vector multiplication can multiply eight pairs of values in the same hardware operation.

HotSpot can auto-vectorize certain loops, but this capability depends on the loop structure, data, JIT compiler, and CPU architecture. The Vector API provides an explicit way to express SIMD in Java so the JVM can map operations onto vector instruction sets supported by the CPU, such as AVX on x86-64 or NEON on AArch64. When an operation cannot be compiled into vector instructions on the current platform, the API has a fallback scalar implementation.

The Vector API is suitable for experimenting with or optimizing numeric computations that have many independent elements, such as image processing, signal processing, array transformations, and certain computational kernels in machine learning. It does not automatically make every program faster; benefits must be measured on real data and hardware.

## 2. Status across Java versions

The Vector API has evolved across multiple incubator rounds. Each round lets the development team continue refining the design and implementation, but appearing in a new JDK does not mean the API is stable.

| JDK | JEP | Status |
|---|---:|---|
| Java 23 | [JEP 469](https://openjdk.org/jeps/469) | Eighth Incubator |
| Java 24 | [JEP 489](https://openjdk.org/jeps/489) | Ninth Incubator |
| Java 25 | [JEP 508](https://openjdk.org/jeps/508) | Tenth Incubator |
| Java 26 | [JEP 529](https://openjdk.org/jeps/529) | Eleventh Incubator |
| Java 27 | [JEP 537](https://openjdk.org/jeps/537) | Twelfth Incubator |

JDK 27 was released on September 15, 2026. Oracle's Release Notes still classify the Vector API under **Twelfth Incubator** and call it an incubating API. Therefore, the description "eighth incubator in Java 23" was accurate at the time of Java 23, whereas when updated for the latest GA JDK, the status should be recorded as "twelfth incubator in Java 27".

In JDK 27, the API resides in the `jdk.incubator.vector` module. The currently available specialized vector types are `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector`, and `DoubleVector`. Commonly used components include:

- `Vector<E>` and specialized vector types: represent a sequence of lanes with the same element type.
- `VectorSpecies<E>`: describes the element type and vector shape, thereby determining the lane count.
- `VectorMask<E>`: determines which lanes participate in an operation or memory access.
- `VectorShuffle<E>`: controls rearranging or moving data between lanes.
- `VectorOperators`: provides operators used in lane-wise operations.

A vector has a fixed number of lanes according to its species. Vectors participating in the same lane-wise operation normally must have the same species so that corresponding lanes are paired accurately.

## 3. How does Incubator differ from Preview and Stable APIs?

These three statuses have different usage mechanisms and commitment levels:

| Status | Meaning | How to enable |
|---|---|---|
| Incubator | Experimental API in a `jdk.incubator.*` module; design may change significantly or be removed | Add the module with `--add-modules` or declare `requires` in the module descriptor |
| Preview | Feature/API gathering feedback before stabilization; may change across preview rounds | Enable with `--enable-preview` and use the corresponding JDK version |
| Stable Java SE API | API standardized in Java SE | No incubator or preview flags needed |

The Vector API is an **incubator** module, not a preview feature. Therefore, `--enable-preview` does not enable this module. When using it on JDK 27, an application running on the classpath must add the module at both compile time and runtime:

```bash
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector VectorMultiply
```

An application with named modules declares the dependency in `module-info.java`:

```java
module com.example.app {
    requires jdk.incubator.vector;
}
```

When compiling or running, the JDK may display a warning that the application is using an incubator module. This is a signal of the API's experimental status, not evidence that the program has enabled a Java preview feature.

## 4. Example using the existing API in JDK 27

The following example multiplies two `float` arrays. `SPECIES_PREFERRED` selects a species suited to the running platform; `indexInRange` creates a mask for the remaining elements at the end of the array, avoiding out-of-bounds access.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;
import java.util.Arrays;

public final class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private VectorMultiply() {
    }

    public static void multiply(float[] left, float[] right, float[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, left.length);
            FloatVector a = FloatVector.fromArray(SPECIES, left, i, mask);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i, mask);
            a.mul(b).intoArray(result, i, mask);
        }
    }

    public static void main(String[] args) {
        float[] left = {1.0f, 2.0f, 3.0f, 4.0f, 5.0f};
        float[] right = {2.0f, 3.0f, 4.0f, 5.0f, 6.0f};
        float[] result = new float[left.length];

        multiply(left, right, result);
        System.out.println(Arrays.toString(result));
    }
}
```

`SPECIES_PREFERRED` is important for portability. Not every CPU supports every vector width described by the API. Choosing a fixed width such as 512 bits may force the JVM to use a scalar execution path on a CPU that only supports 256-bit vectors. The platform-preferred species helps the algorithm adapt better to the current hardware.

Masks are also part of the design, not just a way to handle trailing elements. A mask allows conditional loading, computing, and storing per lane. In the example above, lanes beyond the array length are neither read nor written.

## 5. Limitations and how to evaluate performance

The Vector API describes operations in SIMD style, but does not guarantee that every call will produce vector instructions or run faster than a scalar loop. Effectiveness depends on the CPU, JDK, JIT compilation capabilities, data size, memory access patterns, and the amount of work per lane. If the platform does not support the corresponding vector operation, a scalar implementation may be used instead.

Before introducing the API into a piece of code, you should check the following points:

1. **Measure before optimizing.** Identify loops that actually take significant time; use JMH or a benchmark process with warm-up, multiple measurement iterations, and representative data.
2. **Compare the same work.** Contrast results and timings between the scalar version and the Vector API version on the exact target JDK and hardware.
3. **Prefer the platform species.** Use `SPECIES_PREFERRED` unless the algorithm has a clear reason to require a specific shape.
4. **Handle trailing elements with a mask.** Do not assume the array size is always divisible by the lane count.
5. **Test across multiple architectures.** A good result on an x86-64 CPU does not prove the same effectiveness on ARM or other CPUs.
6. **Keep the dependency scope small.** Isolate the implementation using the Vector API inside an internal module so it can be modified or replaced with a scalar version when upgrading the JDK.

The API is usually most useful for loops with contiguous data, many independent operations, and enough volume to offset processing overhead. Small loops, heavy branching, scattered memory access, or cross-iteration result dependencies may yield no benefit. SIMD also does not mean running across multiple threads: a vector instruction processes multiple lanes within a single thread of execution; it does not create additional threads on its own.

Because the API is still in incubator status, `Vector` types should not be treated as a stable Java SE contract for a library's public API. If an application has control over the JDK version and needs to optimize a measured kernel, it can experiment deliberately, pin the JDK version, and retest when upgrading. For code requiring long-term compatibility across multiple JDKs, keep a scalar implementation as the baseline fallback.

## 6. Future direction after JDK 27

At the time this article was updated, JEP 548 — **Vector API (Thirteenth Incubator)** — is proposed for JDK 28 and is not yet a feature of a JDK 28 GA release. This proposal adds vector support for 16-bit floating-point numbers following the IEEE 754 binary16 standard (`Float16` / `Float16Vector`). JDK 28 Early Access documentation already includes related types, but they do not belong to the JDK 27 baseline and should not be used as a stably released API.

The Vector API continues to depend on the progress of Project Valhalla. The current design direction is to wait for the necessary Valhalla value class capabilities to become available in preview, then adjust the API and implementation before transitioning the Vector API from incubator to preview. That means JEP 548 being proposed for JDK 28 still does not mean the Vector API has moved to preview or stable.

## 7. Practical conclusions

- For **JDK 27**, the accurate status is that the Vector API is in its twelfth incubator round, JEP 537, module `jdk.incubator.vector`.
- For **Java 23**, the historical status is the eighth incubator round, JEP 469.
- The current API can be used to study SIMD and experiment with optimizing compute kernels where benchmarks prove a benefit; the module must be explicitly enabled and the risk of API changes accepted.
- Do not enable `--enable-preview` for the Vector API, do not treat it as a stable Java SE API, and do not take JDK 28 Early Access changes as commitments for a GA JDK.

## References

- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
- [JEP 489 — Vector API (Ninth Incubator), JDK 24](https://openjdk.org/jeps/489)
- [JEP 508 — Vector API (Tenth Incubator), JDK 25](https://openjdk.org/jeps/508)
- [JEP 529 — Vector API (Eleventh Incubator), JDK 26](https://openjdk.org/jeps/529)
- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [JEP 548 — Vector API (Thirteenth Incubator), proposed for JDK 28](https://openjdk.org/jeps/548)
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java SE 27 API — package `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Java SE 27 API — class `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [JDK 28 Early Access API — class `Vector`](https://download.java.net/java/early_access/jdk28/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
