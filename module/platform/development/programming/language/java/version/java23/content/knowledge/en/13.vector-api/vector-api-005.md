# Choosing a Platform-Appropriate Species

> Updated November 29, 2026. The Vector API remains an incubating API in JDK 27 (12th incubator, JEP 537); it is not yet a stable Java SE API. Examples use the JDK 27 API and require adding the `jdk.incubator.vector` module when compiling and running. This is not a preview feature, so `--enable-preview` is not required.

When writing programs with the Vector API, you need to choose a `VectorSpecies` to specify the element type, vector size, and lane count. Species selection affects how data is partitioned into batches for processing, the ability to leverage SIMD, and adaptability across different CPUs.

For applications running across multiple platforms, the safe starting choice is typically the platform-preferred species, such as `IntVector.SPECIES_PREFERRED`. Choose a fixed size or the largest species only when there is a specific requirement and performance has been measured on target hardware.

## 1. What does a species determine?

`VectorSpecies<E>` describes a vector with lane type `E` and a specific `VectorShape`. Each combination of element type and shape corresponds to a species. For example, `IntVector.SPECIES_256` is the species for `int` vectors with a total size of 256 bits.

Three pieces of information tied to a species must be distinguished:

- **Element type:** the primitive type of each lane, such as `int`, `long`, `float`, or `double`.
- **Vector shape:** the total vector size in bits, e.g., 128, 256, or 512 bits.
- **Lane count:** the number of elements the vector holds. The lane count equals the total bit count divided by the bit count of one element.

Examples with fixed shapes:

| Vector type | 128-bit | 256-bit | 512-bit |
| --- | ---: | ---: | ---: |
| `IntVector` / `FloatVector` | 4 lanes | 8 lanes | 16 lanes |
| `LongVector` / `DoubleVector` | 2 lanes | 4 lanes | 8 lanes |
| `ShortVector` | 8 lanes | 16 lanes | 32 lanes |
| `ByteVector` | 16 lanes | 32 lanes | 64 lanes |

Therefore, you cannot say a 256-bit vector always holds eight lanes: that is true for `int` and `float`, whereas a 256-bit `double` vector has only four lanes.

You can query this information directly:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class SpeciesInfo {
    static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void print() {
        System.out.println("Shape: " + SPECIES.vectorShape());
        System.out.println("Bits: " + SPECIES.vectorBitSize());
        System.out.println("Bytes: " + SPECIES.vectorByteSize());
        System.out.println("Lane size: " + SPECIES.elementSize());
        System.out.println("Lane count: " + SPECIES.length());
    }
}
```

## 2. Available species

Specialized vector classes provide common species constants:

| Constant | Meaning | When to consider |
| --- | --- | --- |
| `SPECIES_64` | Fixed 64-bit shape | When an algorithm or protocol requires small fixed-size data groups |
| `SPECIES_128` | Fixed 128-bit shape | When explicit vector size control or comparison of a specific configuration is needed |
| `SPECIES_256` | Fixed 256-bit shape | When target hardware and benchmarks confirm this size is suitable |
| `SPECIES_512` | Fixed 512-bit shape | When experimenting with wide vectors and performance has been verified on target machines |
| `SPECIES_MAX` | Largest supported shape for that lane type | When the algorithm works with a single lane type and gains from the maximum size have been measured |
| `SPECIES_PREFERRED` | Platform-preferred shape for that lane type | Default choice for most portable algorithms |

Example:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class SpeciesChoices {
    static final VectorSpecies<Integer> PREFERRED = IntVector.SPECIES_PREFERRED;
    static final VectorSpecies<Integer> FIXED_128 = IntVector.SPECIES_128;
    static final VectorSpecies<Integer> FIXED_256 = IntVector.SPECIES_256;
    static final VectorSpecies<Integer> MAX = IntVector.SPECIES_MAX;
}
```

Not every platform has dedicated SIMD hardware for every shape. A fixed shape still describes the vector size in the API, but if the current hardware/JIT does not optimally support that shape, operations may run using a default scalar implementation. Using `SPECIES_512` therefore does not guarantee the program will run faster than `SPECIES_256` or `SPECIES_PREFERRED`.

## 3. Why start with `SPECIES_PREFERRED`?

`SPECIES_PREFERRED` is the species with the platform-preferred shape for the corresponding lane type. The runtime selects a shape suited to the platform's capabilities that supports all Vector API lane types. On the same platform, the preferred species of `byte`, `short`, `int`, `long`, `float`, and `double` share the same vector shape and bit capacity.

This provides several benefits:

- **Platform adaptability:** the program does not assume the CPU has 128-, 256-, or 512-bit vectors.
- **Consistent code style:** loops increment by `SPECIES.length()`, automatically adapting to the actual lane count.
- **Supports data reinterpretation:** preferred species share the same total bit size, so reinterpreting between preferred lane types neither drops lanes nor pads default lanes due to differing vector sizes.
- **Easier maintenance:** when running on another CPU, the runtime can select its preferred shape without writing separate branches per architecture.

Example declaring a species in a `static final` field:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

class FloatKernel {
    private static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;

    static int lanesPerVector() {
        return SPECIES.length();
    }
}
```

The Javadoc recommends keeping species in local variables, parameters, or `static final` fields. Avoid storing them in ordinary instance fields or array elements unnecessarily, as this can introduce overhead for the runtime compiler.

## 4. Distinguishing `SPECIES_PREFERRED` and `SPECIES_MAX`

These two options are related but do not share the same contract:

- `SPECIES_PREFERRED` uses the platform's common preferred shape, which supports all lane types. Preferred species share the same bit width.
- `SPECIES_MAX` selects the largest shape supported by the platform for a specific lane type. The largest shape for one type might not support all other lane types.

For example, a platform might support a larger shape for `byte` or `int` than the common preferred shape. Using `SPECIES_MAX` for an algorithm that processes only `int` can be worth testing, but if the algorithm must reinterpret vectors across multiple lane types, individual largest shapes can break size compatibility.

The Vector API also provides corresponding factory methods:

```java
import jdk.incubator.vector.VectorSpecies;

VectorSpecies<Integer> preferred = VectorSpecies.ofPreferred(Integer.class);
VectorSpecies<Integer> largest = VectorSpecies.ofLargestShape(Integer.class);
```

`ofPreferred(Integer.class)` is equivalent to obtaining the preferred species for type `int`. `ofLargestShape(Integer.class)` obtains the largest shape for that type. These two generic calls are helpful when the lane type is selected in generic code or when you prefer not to reference a specialized vector class constant directly.

For most general-purpose algorithms, choose `SPECIES_PREFERRED`. Choose `SPECIES_MAX`/`ofLargestShape` only when you have determined the algorithm needs no common shape across lane types and benchmarks show real gains.

## 5. When to use fixed-size species?

Fixed species such as `SPECIES_128`, `SPECIES_256`, and `SPECIES_512` are useful when vector size is part of the algorithm design. For example:

- An algorithm must match block size with a data format or another kernel.
- You want to compare performance across shapes on the same machine to understand workload limits.
- The application deploys to a controlled hardware set and each configuration has been benchmarked.
- You need to process vectors of a strictly specified shape when interfacing with other APIs or data.

Do not pick a fixed shape just because a benchmark on a developer's CPU looked good. When deployed on another CPU, that shape may lack optimal support and fall back to a scalar implementation.

If you need to inspect the shape and lane count in diagnostic logs, record runtime information rather than assuming:

```java
static void logSpecies(VectorSpecies<Integer> species) {
    System.out.printf(
            "shape=%s, bits=%d, lanes=%d%n",
            species.vectorShape(),
            species.vectorBitSize(),
            species.length());
}
```

This helps compare behavior across machines running the same binary.

## 6. Writing loops independent of lane count

When choosing a species dynamically based on the platform, never write loops that assume a vector always has a fixed lane count. Use `species.length()` to advance the index and `species.loopBound(length)` to find the boundary processable by full vectors.

Example adding two `int` arrays:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAdd {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void add(int[] left, int[] right, int[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(left.length);

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        // Process remaining elements that do not form a full vector.
        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        int[] left = {1, 2, 3, 4, 5, 6, 7};
        int[] right = {10, 20, 30, 40, 50, 60, 70};
        int[] result = new int[left.length];

        add(left, right, result);
        System.out.println(java.util.Arrays.toString(result));
    }
}
```

The result is `[11, 22, 33, 44, 55, 66, 77]`. The vector loop processes the prefix whose length is a multiple of `SPECIES.length()`. The scalar loop processes the remaining tail. Both parts are correct regardless of how many lanes the preferred species has.

Do not manually replace `loopBound` with a bit expression such as:

```java
int upperBound = length & ~(SPECIES.length() - 1);
```

This expression is equivalent only when the lane count is a power of two. The Vector API Javadoc notes that a platform's largest shape can have a non-power-of-two size, such as 384 bits; with `int` lanes, the lane count would be 12. `loopBound` handles that case properly as well.

## 7. Handling the tail with a mask

Another option is using `species.indexInRange(offset, limit)` to build a mask for lanes with valid indices. This is useful when you want to keep all processing inside vector operations and avoid a separate scalar loop:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

class MaskedVectorAdd {
    private static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;

    static void add(int[] left, int[] right, int[] result) {
        if (left.length != right.length || left.length != result.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }

        for (int i = 0; i < left.length; i += SPECIES.length()) {
            VectorMask<Integer> valid = SPECIES.indexInRange(i, left.length);
            IntVector a = IntVector.fromArray(SPECIES, left, i, valid);
            IntVector b = IntVector.fromArray(SPECIES, right, i, valid);
            a.add(b).intoArray(result, i, valid);
        }
    }
}
```

On the last iteration, lanes outside the array are unset, so the masked load does not read out of bounds and the masked store does not write out of bounds. However, using a mask for every iteration can be less optimal because even full iterations must carry a mask. For large arrays, `loopBound` plus a scalar tail is usually a good starting point; benchmark both if performance matters.

## 8. When an algorithm works with multiple lane types

If an algorithm needs to reinterpret vectors across multiple primitive types, choose preferred species to preserve a shared vector shape:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

class ReinterpretationSetup {
    static final VectorSpecies<Integer> INT_SPECIES = IntVector.SPECIES_PREFERRED;
    static final VectorSpecies<Float> FLOAT_SPECIES = FloatVector.SPECIES_PREFERRED;

    static void printShapes() {
        System.out.println(INT_SPECIES.vectorBitSize());
        System.out.println(FLOAT_SPECIES.vectorBitSize());
    }
}
```

These two preferred species share the same shape and total bit count on the same platform. Because `int` and `float` both have 32-bit lanes, this example also has the same lane count. If you switch one side to `long` or `double`, the lane count of the 64-bit type halves while the total vector capacity remains unchanged.

If you use `SPECIES_MAX` for each type individually, the shapes may differ. In that case, reinterpretation or conversion operations must be examined carefully because they can change the lane count or require handling added/dropped data.

## 9. Benchmarking to validate your choice

Preferred species are a portable choice and usually a good starting point, though not a guarantee that every algorithm reaches peak performance with that shape. Performance depends on:

- The CPU and the SIMD instruction sets it supports.
- The JDK version and the JIT compiler's vectorization capabilities.
- Data size, alignment, and memory access patterns.
- The ratio of tail elements to vectorized elements.
- Number of operations per load/store and the degree of memory bandwidth saturation.
- Scalar fallback overhead if the chosen shape lacks optimal hardware support.

When comparing preferred against fixed shapes or largest shapes:

1. Use the same input data and verify identical results.
2. Warm up the JVM before taking measurements so the JIT has time to compile hot code.
3. Measure multiple iterations and compare steady-state throughput/latency rather than taking a single run.
4. Test small, medium, and large data sizes to see the effects of overhead and tails.
5. Run on the actual target CPU/JDK, and inspect logs or assembly when needed to verify the JIT emitted vector instructions.

Do not deduce that wider vectors are always faster. Wider vectors can process more elements per iteration, but may increase register pressure, reduce clock frequency, or lack matching instructions on the running CPU.

## 10. Vector API status and how to enable the module

The Vector API began in incubator form in JDK 16. As of November 29, 2026, the relevant milestones are:

| JDK | JEP | Status |
| --- | --- | --- |
| 23 | [JEP 469](https://openjdk.org/jeps/469) | 8th Incubator |
| 24 | [JEP 489](https://openjdk.org/jeps/489) | 9th Incubator |
| 25 | [JEP 508](https://openjdk.org/jeps/508) | 10th Incubator |
| 26 | [JEP 529](https://openjdk.org/jeps/529) | 11th Incubator |
| 27 | [JEP 537](https://openjdk.org/jeps/537) | 12th Incubator; latest GA JDK at update date |
| 28 Early Access | — | Package `jdk.incubator.vector` remains marked incubating; not yet a stable API |

The Vector API is not a preview feature. For a classpath program, add the module in both steps:

```bash
javac --add-modules jdk.incubator.vector VectorAdd.java
java --add-modules jdk.incubator.vector VectorAdd
```

For a modular application, declare it in `module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Because the API is still incubating, changes can occur across JDKs. Compile and test with the exact target JDK version; do not rely on examples or API signatures from older incubator rounds.

## Selection summary

| Need | Recommended starting choice |
| --- | --- |
| Application running across multiple CPUs | `SPECIES_PREFERRED` |
| Algorithm processing one lane type and wanting to try the largest shape | Benchmark `SPECIES_MAX` / `ofLargestShape` |
| Vector size is a fixed algorithmic requirement | `SPECIES_64`, `SPECIES_128`, `SPECIES_256`, or `SPECIES_512` after verifying support |
| Reinterpreting across multiple lane types | Preferred species to maintain a common vector shape |
| Handling arrays with trailing elements | `loopBound` + scalar tail or `indexInRange` + masked load/store |

## References

- [JEP 537 — Vector API (Twelfth Incubator), JDK 27](https://openjdk.org/jeps/537)
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [VectorShape — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html)
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html)
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [JEP 469 — Vector API (Eighth Incubator), JDK 23](https://openjdk.org/jeps/469)
