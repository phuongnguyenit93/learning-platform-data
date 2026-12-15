# JEP 460 in Java 22 and the Incubator Status to Check on the Target JDK

The Vector API lets you express computations over multiple elements at once in Java. When supported by the CPU and JIT compiler, the JVM can compile those computations into SIMD (Single Instruction, Multiple Data) instructions, processing multiple elements in a single hardware operation.

In Java 22, the Vector API continues in its seventh incubator round under JEP 460. This is not the API's first appearance: incubation began in JDK 16. A key point to keep in mind when studying this topic is that the API is still evolving. As of November 24, 2026, JDK 27 has reached the twelfth incubator round under JEP 537; JEP 548 for the thirteenth round is only in the Candidate state. Therefore, the examples below use the API present in JDK 22, and the final section clearly distinguishes released features from proposals still under development.

After this lesson, you will be able to:

- Explain SIMD and distinguish it from running multiple threads.
- Read and understand the roles of `Vector`, `VectorSpecies`, `VectorMask`, and `VectorShuffle`.
- Write an array-processing loop using `FloatVector`, including the trailing elements at the end of the array.
- Recognize the JEP 460 change concerning `MemorySegment`.
- Inspect the incubator module on the target JDK and evaluate when the Vector API is appropriate.

## 1. What Problem Does the Vector API Solve?

A typical loop usually processes one element at a time:

```java
for (int i = 0; i < values.length; i++) {
    result[i] = values[i] * scale + offset;
}
```

If the same computation is applied to thousands or millions of elements, the CPU may be able to process multiple values in a single vector instruction. That is how SIMD works: one instruction performs the same operation across multiple *lanes* of a vector.

For example, a vector with four `float` lanes can represent four values at once. Adding two vectors adds lane 0 to lane 0, lane 1 to lane 1, and likewise for the remaining lanes. When hardware supports it, these additions can be executed by a single SIMD instruction or a small group of them.

SIMD does not mean multithreading. The Vector API does not itself spawn additional Java threads or split work across multiple CPU cores. It expresses operations over groups of data so that the JVM can take advantage of the vector registers and instructions provided by the current CPU. An application can combine SIMD with multithreading, but those are two distinct ways of utilizing hardware.

The Vector API is most useful when a program performs the same operation over primitive-type data, such as:

- Image, audio, or signal filtering and transformations.
- Matrix operations, numerical linear algebra, and simulations.
- Encryption, decryption, data compression, and checksum verification.
- Computing distances, scores, or similarities across large numeric arrays.

The API does not make every loop faster. Short loops, unpredictable branches, scattered memory accesses, or loops that must call complex scalar functions may not see significant benefits.

## 2. What Did JEP 460 Change in Java 22?

JEP 460 brings the Vector API into its seventh incubator round in JDK 22. The API was slightly refined compared to JDK 21; the implementation also received bug fixes and performance improvements.

A notable API change is the ability to access vectors via a heap `MemorySegment` backed by an array of any primitive data type. Prior to JDK 22, this access path was limited to heap `MemorySegment` instances backed by `byte[]`. Starting in JDK 22, arrays such as `int[]`, `float[]`, or `double[]` can also serve as backing storage for a `MemorySegment` that the Vector API reads or writes.

This is useful when a program combines the Vector API with the Foreign Function & Memory API. Data can be represented as a `MemorySegment` and fed into vector operations without manually copying an entire primitive array into an intermediate `byte[]` just to work around the older limitation.

JEP 460 does not make the Vector API a standard Java SE API, does not add vector syntax to the Java language, and does not automatically turn loops into multithreaded work. The incubator status still applies.

## 3. Core Components of the Vector API

The Vector API resides in the `jdk.incubator.vector` module, package `jdk.incubator.vector`. Commonly used types include:

| Component | Role |
|---|---|
| `Vector<E>` | The base vector type, representing a sequence of lanes with the same element type. |
| `ByteVector`, `ShortVector`, `IntVector`, `LongVector`, `FloatVector`, `DoubleVector` | Specialized vector classes for each primitive type supported in the JDK 22 API. |
| `VectorSpecies<E>` | Describes the combination of element type and vector shape, thereby determining the lane count and vector size. |
| `VectorMask<E>` | Selects which lanes participate in an operation, read, or write. |
| `VectorShuffle<E>` | Describes how lanes are reordered or selected across vectors. |
| `VectorOperators` | Provides operators for lane-wise computations, comparisons, and certain general operations. |

### Lane, Shape, and Species

A vector contains a fixed number of lanes. Each lane holds a value of the same primitive type, such as `int` or `float`. The lane count depends on the element type and the *vector shape*.

`VectorSpecies<E>` bundles information about the element type and shape. Instead of assuming every machine has 256-bit or 512-bit vectors, source code should usually start with the platform-preferred species:

```java
private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` lets the implementation pick a shape suited to the current platform. The lane count can vary across machines; programs should use `SPECIES.length()` rather than hardcoding a fixed number.

### Lane-wise Operations, Masks, and Shuffles

Most common operations are *lane-wise*: a scalar operation is applied independently to each pair of corresponding lanes. For example, `a.add(b)` adds each pair of lanes at the same position and produces a result vector.

`VectorMask` lets you enable only specific lanes. Masks are especially useful when the trailing elements of an array do not fill a complete vector. `VectorShuffle` is used when an algorithm needs to swap, extract, or reorder lanes. These are tools for manipulating data within a vector; they are not synchronization mechanisms across threads.

## 4. Example: Transforming a `float` Array with the Vector API

The following example computes `output[i] = input[i] * scale + offset`. The vector loop processes full-lane chunks; the final scalar loop handles the remaining elements.

```java
import java.util.Arrays;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorScale {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void scaleAndShift(
            float[] input,
            float[] output,
            float scale,
            float offset) {

        if (input.length != output.length) {
            throw new IllegalArgumentException(
                    "input and output must have the same length");
        }

        int vectorLimit = SPECIES.loopBound(input.length);
        int i = 0;

        for (; i < vectorLimit; i += SPECIES.length()) {
            FloatVector values = FloatVector.fromArray(SPECIES, input, i);
            FloatVector result = values.mul(scale).add(offset);
            result.intoArray(output, i);
        }

        // Handle elements that do not fill a complete vector.
        for (; i < input.length; i++) {
            output[i] = input[i] * scale + offset;
        }
    }

    public static void main(String[] args) {
        float[] input = new float[1_000_003];
        for (int i = 0; i < input.length; i++) {
            input[i] = i;
        }

        float[] output = new float[input.length];
        scaleAndShift(input, output, 2.0f, 1.0f);

        System.out.println(Arrays.toString(Arrays.copyOf(output, 5)));
    }
}
```

The first five elements of the result are `[1.0, 3.0, 5.0, 7.0, 9.0]`.

The key points lie in three steps:

1. `FloatVector.SPECIES_PREFERRED` retrieves the species suited to the platform.
2. `SPECIES.loopBound(input.length)` returns the largest upper index at which enough lanes remain for a full vector. As a result, the vector loop never reads past the end of the array.
3. `FloatVector.fromArray(...)` loads a chunk of values, `mul` and `add` perform lane-wise operations, and `intoArray(...)` writes the result back to the array.

For arrays whose length is not divisible by the lane count, the remaining elements are handled by a scalar loop. This approach is simple, easy to verify, and well suited for getting started. The Vector API also provides overloads taking a `VectorMask` to load and store a final vector containing only the valid lanes.

### Compiling and Running

With a JDK that includes the Vector API module, save the code above to `VectorScale.java`, then run:

```bash
javac --add-modules jdk.incubator.vector VectorScale.java
java --add-modules jdk.incubator.vector VectorScale
```

The module must be added both when compiling and when running the application. Seeing a warning indicating that an incubating module is being used is normal. `--enable-preview` is for preview features and is not a substitute flag for `--add-modules jdk.incubator.vector`.

If the application uses a named module, declare the dependency in `module-info.java`:

```java
module example.app {
    requires jdk.incubator.vector;
}
```

## 5. Reading and Writing `MemorySegment` with the Vector API

In JDK 22, `MemorySegment.ofArray(...)` can create a heap segment from primitive arrays. The Vector API provides methods such as `FloatVector.fromMemorySegment(...)` and `intoMemorySegment(...)` to read or write a vector at a specified byte offset.

Example of reading the first vector from a segment created from `float[]`:

```java
import java.lang.foreign.MemorySegment;
import java.nio.ByteOrder;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static FloatVector loadFirstVector(float[] values) {
    VectorSpecies<Float> species = FloatVector.SPECIES_PREFERRED;
    if (values.length < species.length()) {
        throw new IllegalArgumentException("not enough values for one vector");
    }

    MemorySegment segment = MemorySegment.ofArray(values);
    return FloatVector.fromMemorySegment(
            species,
            segment,
            0,
            ByteOrder.nativeOrder());
}
```

The method checks that the array has enough elements for one vector of the selected species before reading. When processing shorter segments or trailing sections with fewer than a full vector of lanes, use the masked overload or check bounds prior to reading. The offset in `fromMemorySegment` and `intoMemorySegment` is measured in bytes; byte order is passed explicitly via `ByteOrder`.

What is new in JEP 460 is that the backing array of a heap `MemorySegment` is no longer restricted to `byte[]`. That makes the data path between primitive arrays, `MemorySegment`, and vector operations more flexible. All `MemorySegment` rules regarding bounds, lifetime scope, and access permissions still apply.

## 6. When Should You Use the Vector API?

The Vector API is worth considering when a hot piece of code performs a similar operation over many independent elements. Contiguous array-backed data, primitive types, and a sufficiently large workload are usually good starting points.

| Scenario | Assessment |
|---|---|
| Element-wise transformation of large numeric arrays | Suitable candidate for trying vectorization. |
| Computations over pixels, audio samples, or signals | Suitable if the per-element operations can be expressed with the API. |
| Very short loops or processing only a few elements | Gains may not offset processing and data-management overhead. |
| Complex branching control flow or cross-element dependencies | Harder to vectorize effectively. |
| Random data access or memory-bandwidth-bound workloads | Vectorization may not significantly improve runtime. |

The API is designed to run across many CPU architectures. On platforms without dedicated SIMD support, programs will still run correctly, though you should not expect special performance gains. Speedup also depends on the JDK, CPU, loop structure, data size, and machine code generated by the JIT.

Do not draw performance conclusions from a single run using `System.nanoTime()`. Measure using JMH or a benchmarking process with warmup, multiple iterations, and representative data. Compare against an equivalent scalar version, verify result correctness, test across multiple data sizes, and run on target hardware. The JIT can auto-vectorize some scalar loops, so you should measure both versions rather than assuming the Vector API is always faster.

## 7. Correctness and Portability Checklist

- **Do not hardcode the lane count:** use `SPECIES_PREFERRED`, `SPECIES.length()`, and `loopBound()` so code adapts to the platform.
- **Keep the same species across operands:** lane-wise operations generally require input vectors to have the same element type and shape.
- **Handle trailing elements:** use a scalar loop or a mask; never read or write a full vector when the array does not have enough elements remaining.
- **Be careful with floating-point reductions:** floating-point addition is not strictly associative due to rounding. `reduceLanes` may group additions differently from a scalar loop, so results can differ in the least-significant bits.
- **Do not assume fixed performance:** preferred species, emitted machine instructions, and speedup vary across JDKs and CPUs.
- **Do not conflate incubator with preview:** the Vector API is delivered via an incubator module. This status has its own lifecycle and usage rules; it should not be treated as a finalized Java SE API.

## 8. Incubator Status and Inspecting the Target JDK

Incubator rounds represent ongoing experimentation and refinement of the API. The JEP names and round numbers reflect development history; they do not mean the API has become a stable standard.

| Version | JEP | Vector API Status |
|---|---|---|
| JDK 22 | JEP 460 | Seventh incubator; this is the main scope of this lesson. |
| JDK 26 | JEP 529 | Eleventh incubator. |
| JDK 27 | JEP 537 | Twelfth incubator, integrated into JDK 27. |
| Next proposal | JEP 548 | Thirteenth incubator in Candidate state as of 24/11/2026; proposes adding `Float16` vectors with IEEE 754 `binary16` lanes. This is not yet a released feature in JDK 27. |

JEP 548 continues to state the condition that the Vector API will remain in incubation until the necessary features of Project Valhalla become available as preview features. After that, the development team expects to adapt the Vector API to use those features and promote the API to preview. Candidate is a proposal status, not a guarantee that the feature is present in a released JDK.

Before using the Vector API in a project, inspect the exact JDK used for compiling and running:

```bash
java -version
javac -version
java --describe-module jdk.incubator.vector
```

Then verify that the module is present in the runtime image and configure `--add-modules jdk.incubator.vector` at both compile time and runtime. When upgrading JDKs, read the JEP and API documentation for the new version, recompile, and run tests in the actual deployment environment. Do not assume that incubator code will keep an identical API simply because it has existed across multiple releases.

In applications that require long-term stability guarantees, weigh the cost of tracking API changes and maintaining fallback paths. If the Vector API only yields a minor speedup over scalar code, the incubator dependency may not be worthwhile. If it addresses a measured performance hotspot, the API can be a suitable choice when the team controls the JDK version and maintains regression tests.

## 9. Conclusion

JEP 460 continues to refine the Vector API in JDK 22, notably extending support to heap `MemorySegment` instances backed by any primitive array type. The Vector API provides a clear way to express SIMD in Java, yet performance depends on the JIT and hardware, while API stability depends on the incubator status in each JDK.

When applying it, choose a platform-appropriate species, handle trailing elements with loop bounds or masks, measure performance on realistic data, and verify the module in the exact target JDK. As of November 24, 2026, the Vector API remains in incubation: JDK 27 includes the twelfth round, and JEP 548 is only a Candidate proposal for the next round.

## References

- [JEP 460: Vector API (Seventh Incubator)](https://openjdk.org/jeps/460)
- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548)
- [Oracle: The Arrival of Java 22](https://blogs.oracle.com/java/the-arrival-of-java-22)
- [Java 22 API: `Vector`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [Java 22 API: `FloatVector`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [Java 22 API: `VectorSpecies`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [InfoQ: Java News Roundup, 23 November 2026](https://www.infoq.com/news/2026/11/java-news-roundup-nov16-2026/) — Candidate status of JEP 548 at the time of writing.
