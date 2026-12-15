# Loading Data from Arrays and Storing Results

> **Updated as of: 27-11-2026.** The Vector API in JDK 27 remains the **12th Incubator** under JEP 537. The API resides in the `jdk.incubator.vector` module and is not yet a stable Java SE API. This lesson uses the JDK 27 contract for `VectorSpecies`, `FloatVector.fromArray(...)`, `intoArray(...)`, `VectorMask`, and handling trailing array elements.

## 1. Practice objectives

The Vector API expresses operations over multiple elements at once using the SIMD (Single Instruction, Multiple Data) model. Instead of reading one element, computing, and writing back in each scalar loop iteration, a program can load a group of elements into a vector, perform lane-wise operations, and store the result vector back into an array.

This lesson focuses on two foundational operations:

- **Load:** loading lanes from a primitive array into a vector with `fromArray(...)`.
- **Store:** writing a vector's lanes out to an array with `intoArray(...)`.

After this lesson, you can:

- Choose a `VectorSpecies` suited to the data type and current hardware.
- Understand `offset`, lane count, and valid array access conditions.
- Load and store vectors in blocks sized to the lane count.
- Handle trailing elements at the end of an array via a scalar tail or masked load/store.
- Prevent out-of-bounds reads or writes using `VectorMask`.
- Compile and run the JDK 27 incubator module properly.
- Measure performance on real workloads and compare against standard Java loops.

## 2. Current status and usage of the Vector API

JDK 27 brings the Vector API into its 12th incubator round under **JEP 537 — Vector API (Twelfth Incubator)**. This is an experimental API placed in a separate module; the package documentation explicitly notes its incubating status. The API may continue to change or be removed in a future release.

Vector types support six primitive types:

| Vector type | Array element type |
|---|---|
| `ByteVector` | `byte[]` |
| `ShortVector` | `short[]` |
| `IntVector` | `int[]` |
| `LongVector` | `long[]` |
| `FloatVector` | `float[]` |
| `DoubleVector` | `double[]` |

Each vector consists of a fixed number of lanes. Each lane holds a primitive value. For example, a `FloatVector` can have 4, 8, or another number of lanes depending on the chosen species and runtime platform.

The Vector API is not an API that spawns multiple Java threads. Lanes are elements processed in parallel via SIMD instructions if the CPU and JIT support them. It also does not replace all automatic HotSpot optimizations; the JIT can auto-vectorize certain scalar Java loops.

### 2.1. Incubator vs. Preview

| Status | How to enable |
|---|---|
| Preview API/language feature | Use `--enable-preview` at compile and run time. |
| Incubator module | Add the module with `--add-modules`. |

The Vector API requires:

```text
--add-modules jdk.incubator.vector
```

`--enable-preview` is not needed merely to use the Vector API. These two mechanisms are distinct.

Compile and run a program using JDK 27:

```text
javac --release 27 --add-modules jdk.incubator.vector VectorArrayIO.java
java --add-modules jdk.incubator.vector VectorArrayIO
```

If the application uses the module system, declare the dependency in `module-info.java`:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

If running on the classpath, `module-info.java` is not required; just add `--add-modules jdk.incubator.vector` for both compile and runtime.

## 3. VectorSpecies and lane count

A `VectorSpecies<E>` describes the element type and vector shape. The species defines the lane count, vector size, and properties needed to construct vectors of that kind.

Example with float:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` selects the species suited to the current platform. This is the recommended choice for portable code because the lane count may vary across CPUs or JVMs.

Several fixed species are also available, for example:

```java
FloatVector.SPECIES_128
FloatVector.SPECIES_256
FloatVector.SPECIES_512
```

Do not assume every CPU supports a 512-bit shape. If a shape is chosen that is not optimally supported by the platform, the code can still run through a scalar implementation, but will not achieve the expected SIMD benefits.

Commonly used properties:

| API | Meaning |
|---|---|
| `SPECIES.length()` | Number of lanes in a vector. |
| `SPECIES.vectorBitSize()` | Total bit width of the vector. |
| `SPECIES.vectorByteSize()` | Total byte size of the vector. |
| `SPECIES.elementType()` | Primitive type of each lane. |
| `SPECIES.loopBound(length)` | Largest bound not exceeding `length` that is a multiple of the lane count. |
| `SPECIES.indexInRange(offset, limit)` | Creates a mask for lanes whose indices fall within the valid range. |

Store the species in a `static final` field or a local/parameter when using it. The Javadoc recommends this so the runtime compiler can better optimize vector creation and usage.

## 4. Loading vectors from an array with fromArray

For `FloatVector`, the basic form is:

```java
FloatVector vector = FloatVector.fromArray(
        SPECIES,
        source,
        offset
);
```

Parameters:

- `SPECIES`: species of the vector to create.
- `source`: `float[]` array.
- `offset`: index of the first element loaded into lane 0.

Suppose the species has 4 lanes and the array is:

```text
source = [10, 20, 30, 40, 50, 60, 70, 80]
```

When calling:

```java
FloatVector vector = FloatVector.fromArray(SPECIES, source, 2);
```

the vector receives the values:

```text
lane 0 = source[2] = 30
lane 1 = source[3] = 40
lane 2 = source[4] = 50
lane 3 = source[5] = 60
```

`offset` is an element index in the array, not a byte offset. The API does not require the programmer to align offsets manually to the vector's byte width; however, performance can depend on the platform and memory access pattern.

### 4.1. Bounds conditions for unmasked loads

When loading a vector without a mask, every lane must read a valid element. For a species with `L` lanes, the conditions are:

```text
0 <= offset
offset + L <= source.length
```

If any lane falls outside the array, `fromArray(...)` throws `IndexOutOfBoundsException`.

Incorrect example when the species has 8 lanes:

```java
float[] source = new float[10];

// offset 4 needs to read indices 4..11, exceeding source.length - 1.
FloatVector vector = FloatVector.fromArray(SPECIES, source, 4);
```

Never assume the final load always has enough lanes. When the array length is not divisible by the lane count, you must handle the remainder.

## 5. Storing a vector into an array with intoArray

After computation, write the vector out to the destination array:

```java
vector.intoArray(destination, offset);
```

`intoArray` writes lane 0 to `destination[offset]`, lane 1 to `destination[offset + 1]`, and continues in lane order.

Example:

```java
float[] destination = new float[8];

FloatVector vector = FloatVector.fromArray(
        SPECIES,
        new float[] { 1, 2, 3, 4 },
        0
);

vector.intoArray(destination, 2);
```

Result:

```text
destination = [0, 0, 1, 2, 3, 4, 0, 0]
```

Without a mask, every lane must have a valid destination slot:

```text
0 <= offset
offset + SPECIES.length() <= destination.length
```

If the write region is insufficient, `intoArray(...)` throws `IndexOutOfBoundsException`.

### 5.1. Store directly or create a new array?

If writing into a pre-allocated result array, prefer:

```java
vector.intoArray(destination, offset);
```

If you need to create a new array containing the vector's lanes, you can use:

```java
float[] lanes = vector.toArray();
```

`toArray()` allocates a new array. Inside a loop over large data, calling `toArray()` for every block generally creates unnecessary allocations. `intoArray()` writes directly into the destination array and fits the load–compute–store pipeline better.

## 6. Complete example — multiplying two arrays and storing results

Problem: given two arrays `a` and `b` of equal size, populate `result` such that:

[
result[i] = a[i] \times b[i]
]

Use vectors to process multiple elements per loop iteration:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public final class VectorArrayIO {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private VectorArrayIO() {}

    public static void multiply(
            float[] a,
            float[] b,
            float[] result) {

        if (a == null || b == null || result == null) {
            throw new NullPointerException("Arrays must not be null");
        }

        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException(
                    "All arrays must have the same length"
            );
        }

        int i = 0;
        int upperBound = SPECIES.loopBound(a.length);

        // Process only blocks with a full complement of lanes.
        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);

            FloatVector product = va.mul(vb);

            product.intoArray(result, i);
        }

        // Handle the remainder with scalar code.
        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }

    public static void main(String[] args) {
        float[] a = { 1, 2, 3, 4, 5, 6, 7 };
        float[] b = { 10, 20, 30, 40, 50, 60, 70 };
        float[] result = new float[a.length];

        multiply(a, b, result);

        System.out.println(java.util.Arrays.toString(result));
    }
}
```

Output:

```text
[10.0, 40.0, 90.0, 160.0, 250.0, 360.0, 490.0]
```

### 6.1. Why use loopBound?

`SPECIES.loopBound(a.length)` returns the largest number of elements not exceeding the array length that is divisible by the lane count.

Example for a 4-lane species:

| Array length | loopBound | Vector loop | Scalar tail |
|---:|---:|---|---:|
| 0 | 0 | Does not run | 0 |
| 3 | 0 | Does not run | 3 |
| 4 | 4 | 1 block | 0 |
| 6 | 4 | 1 block | 2 |
| 8 | 8 | 2 blocks | 0 |
| 10 | 8 | 2 blocks | 2 |

This approach guarantees `fromArray` and `intoArray` never read/write out of bounds. Do not write a bitwise AND expression to compute the part divisible by the lane count, because you should not assume the lane count is always a power of 2.

## 7. Handling the remainder with VectorMask

Instead of separating out a scalar tail, you can use a mask to process the final block as well. The mask specifies which lanes are permitted to read or write.

### 7.1. Creating a mask with indexInRange

```java
VectorMask<Float> mask =
        SPECIES.indexInRange(offset, arrayLength);
```

The mask enables lanes whose index `offset + lane` falls within:

```text
[0, arrayLength - 1]
```

Lanes outside the range are disabled.

Example for a 4-lane species, an array of 6 elements, and offset 4:

```text
lane:       0     1     2     3
array idx:  4     5     6     7
in range:   yes   yes   no    no
mask:       true  true  false false
```

### 7.2. Masked load and masked store

`fromArray` has an overload accepting a mask:

```java
FloatVector vector =
        FloatVector.fromArray(SPECIES, source, offset, mask);
```

Enabled lanes read the corresponding element from the array. Disabled lanes are set to the lane type's default value, which for `float` is positive zero.

`intoArray` also has an overload accepting a mask:

```java
vector.intoArray(destination, offset, mask);
```

Only enabled lanes are written. Positions corresponding to disabled lanes retain their existing values in the destination array.

Complete example with a masked tail:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public final class MaskedVectorArrayIO {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void add(
            float[] a,
            float[] b,
            float[] result) {

        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException(
                    "All arrays must have the same length"
            );
        }

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask =
                    SPECIES.indexInRange(i, a.length);

            FloatVector va =
                    FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb =
                    FloatVector.fromArray(SPECIES, b, i, mask);

            FloatVector sum = va.add(vb);

            sum.intoArray(result, i, mask);
        }
    }
}
```

In the final iteration, masked load reads only valid lanes and masked store writes only valid lanes. No scalar tail is needed.

### 7.3. Choosing scalar tail or masked tail?

| Approach | Advantages | Considerations |
|---|---|---|
| Full vector loop + scalar tail | Main loop needs no mask; Javadoc notes this approach can achieve better performance on large arrays. | Has an extra short scalar loop. |
| Masked load/store | Single loop; clearly expresses valid lanes at the end of the array. | Mask is created and applied every iteration; may incur extra overhead. |

Neither approach is always faster. Measure on the real CPU, JDK, and data sizes.

## 8. Load/store exercises with other data types

The `fromArray` and `intoArray` pattern is consistent across vector subtypes. Just substitute the vector type, species, and array type.

### 8.1. IntVector

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> INT_SPECIES =
        IntVector.SPECIES_PREFERRED;

static void addInts(int[] a, int[] b, int[] result) {
    if (a.length != b.length || a.length != result.length) {
        throw new IllegalArgumentException("Length mismatch");
    }

    int i = 0;
    int upper = INT_SPECIES.loopBound(a.length);

    for (; i < upper; i += INT_SPECIES.length()) {
        IntVector va = IntVector.fromArray(INT_SPECIES, a, i);
        IntVector vb = IntVector.fromArray(INT_SPECIES, b, i);

        va.add(vb).intoArray(result, i);
    }

    for (; i < a.length; i++) {
        result[i] = a[i] + b[i];
    }
}
```

### 8.2. DoubleVector

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Double> DOUBLE_SPECIES =
        DoubleVector.SPECIES_PREFERRED;

static void scale(double[] source, double factor, double[] result) {
    if (source.length != result.length) {
        throw new IllegalArgumentException("Length mismatch");
    }

    int i = 0;
    int upper = DOUBLE_SPECIES.loopBound(source.length);
    DoubleVector factorVector =
            DoubleVector.broadcast(DOUBLE_SPECIES, factor);

    for (; i < upper; i += DOUBLE_SPECIES.length()) {
        DoubleVector values =
                DoubleVector.fromArray(DOUBLE_SPECIES, source, i);

        values.mul(factorVector).intoArray(result, i);
    }

    for (; i < source.length; i++) {
        result[i] = source[i] * factor;
    }
}
```

Try writing additional versions using `LongVector` for `long[]` arrays and `ByteVector` for `byte[]` arrays. For byte arithmetic, understand `byte` overflow rules and vector operations before comparing against scalar code.

## 9. Common errors when loading and storing

| Error | Cause | Fix |
|---|---|---|
| `IndexOutOfBoundsException` on load | Offset does not leave enough elements for all lanes. | Use `loopBound` + scalar tail or masked load. |
| `IndexOutOfBoundsException` on store | Destination array lacks space for the entire vector. | Check length or use masked store. |
| Wrong results at the end of the array | Vector loop skips remainder and scalar tail is forgotten. | Process every index from `upperBound` to `length`. |
| Unintended zeros in result | Masked load sets disabled lanes to zero, yet code stores the entire vector. | Use the same mask when storing so disabled lanes are not written. |
| Vector API fails to compile | Incubator module has not been added. | Add `--add-modules jdk.incubator.vector`. |
| Passed `--enable-preview` yet package still missing | Preview flag does not enable incubator modules. | Add the module flag; do not confuse the two mechanisms. |
| Code runs but is no faster | CPU/JIT lacks suitable SIMD support, workload is too small, or scalar loop was auto-vectorized. | Benchmark and inspect platform and workload. |
| Vector operation reports incompatible species | Input vectors have different species/shapes/lengths. | Create vectors from the same species. |

Do not use `SPECIES_512` just assuming wider vectors are always faster. Vector shape must match hardware and data. Prefer `SPECIES_PREFERRED` for general-purpose code.

## 10. Notes on offsets, masks, and arrays

### 10.1. Offset is an element index

For `float[]`, the offset is measured in `float` elements. Do not multiply offset by 4 to convert to a byte offset. `fromArray` and `intoArray` operate directly on array indices.

### 10.2. Masks must share the same species

A mask created from `SPECIES.indexInRange(...)` carries a species matching the vector. Using a mask with a vector of a different species can fail due to incompatibility. Create both the vector and the mask from the same species.

### 10.3. Masks do not change vector size

A masked load still produces a vector with the full lane count of the species. Disabled lanes are populated with default values; the vector does not become a shorter vector. The mask only controls which lanes participate in accesses or operations.

### 10.4. Avoid accidentally overwriting out-of-range elements

Masked store is essential when handling remainders. If trailing lanes are disabled, the corresponding destination elements are not written. This is especially useful when the destination array already contains data and only part of the final block belongs to the update range.

### 10.5. Watch for aliasing between source and destination arrays

If `result` is completely identical to `a` or `b`, element-wise operations at the same offset can generally be performed in-place because each block is loaded before that block's result is written. If arrays overlap at shifted offsets or data is shared via another view, analyze read/write ordering to avoid overwriting data before it is loaded.

## 11. Verifying correctness before benchmarking

Before measuring speed, compare vector results against the scalar version across multiple array lengths:

- Lengths 0 and 1.
- Lengths smaller than one vector.
- Length equal to exactly one vector.
- Length equal to one vector plus one element.
- Multiple full blocks plus a remainder.
- Non-zero starting offsets.
- Arrays with negative numbers, zero, large values, and small values.
- Pre-populated destination arrays to confirm masked stores preserve disabled lanes.

Verification example:

```java
static void verify(float[] a, float[] b) {
    float[] scalar = new float[a.length];
    float[] vector = new float[a.length];

    for (int i = 0; i < a.length; i++) {
        scalar[i] = a[i] * b[i];
    }

    VectorArrayIO.multiply(a, b, vector);

    if (!java.util.Arrays.equals(scalar, vector)) {
        throw new AssertionError("Vector result differs from scalar");
    }
}
```

For simple element-wise float operations such as multiplying pairs of elements, the operation order within each lane matches the corresponding scalar operation. For reductions such as summing multiple lanes, addition order can change and floating-point results may differ in the lowest bits due to rounding rules.

## 12. Evaluating performance properly

The Vector API is designed for the JIT to compile operations into suitable SIMD instructions when supported by the platform. If suitable vector hardware is absent or an operation is not optimized, the default scalar implementation still guarantees correct results, though it may not be faster.

Aspects to measure:

- Small, medium, and large array sizes.
- Result array allocation cost separated from computation cost.
- JIT warm-up before recording measurements.
- Iteration count and multiple JVM forks.
- Throughput (elements/second) and time per element.
- CPU model, JDK vendor/build, architecture, and JVM flags.
- Comparison of scalar loop, vector loop with scalar tail, and masked vector loop.

Use JMH or a reliable benchmark harness. Do not draw conclusions from a single `System.nanoTime()` measurement or a single run. HotSpot can auto-vectorize scalar loops; therefore the baseline must be reasonably optimized scalar code, not intentionally slow code written to make the Vector API look faster.

Do not assume every CPU has identical SIMD capabilities. JDK 27 documentation describes optimized implementations on Intel x64 supporting AVX2 through AVX-512 and ARM AArch64 with NEON; platforms without dedicated SIMD support still work correctly but may not receive performance gains. Check documentation and results on the actual deployment CPU rather than generalizing from a single development machine.

## 13. Comprehensive exercises

1. Write a function to multiply two `float[]` arrays using `FloatVector.fromArray` and `intoArray`.
2. Write a version using `loopBound` and a scalar tail.
3. Write a masked load/store version using `indexInRange`.
4. Test array lengths not divisible by `SPECIES.length()`; verify there are no out-of-bounds reads or writes.
5. Switch to `IntVector` and `DoubleVector`, keeping the same load–compute–store structure.
6. Use a non-zero starting offset and process a subarray slice.
7. Test with a pre-populated destination array; confirm masked stores leave disabled lanes unchanged.
8. Compare execution times of scalar, vector + scalar tail, and masked vector.
9. Run on two different CPU types or two JVM configurations; record species length and results.
10. Explain why `SPECIES_PREFERRED` is more portable than hard-coding `SPECIES_512`.

Recording table:

| Case | Length | Species length | Vector blocks | Tail | Correct result |
|---|---:|---:|---:|---:|---|
| Empty array | 0 | | 0 | 0 | |
| Smaller than one vector | 3 | | 0 | 3 | |
| Exactly one vector | | | | 0 | |
| One vector + 1 | | | | 1 | |
| Multiple vectors + remainder | | | | | |

## 14. Pre-use checklist

- [ ] Confirmed the Vector API is incubating, not stable or preview.
- [ ] Used JDK 27 and added the `jdk.incubator.vector` module at compile/runtime.
- [ ] Did not enable `--enable-preview` unless using another preview feature.
- [ ] Selected species via `SPECIES_PREFERRED` unless there is a clear hardware reason.
- [ ] All vectors participating in the same operation have compatible species.
- [ ] Verified offsets and read/write regions.
- [ ] Handled the remainder using a scalar tail or masked load/store.
- [ ] Did not write disabled mask lanes into the destination array.
- [ ] Tested length 0, smaller than a vector, divisible lengths, and lengths with remainders.
- [ ] Benchmarked against a scalar baseline with representative workloads.
- [ ] Did not expose incubator types in long-term public APIs unless accepting change risk.

## Official references

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [JDK 27 Release Notes — Vector API (Twelfth Incubator)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Vector API Package Summary — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [FloatVector API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [VectorSpecies API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
- [VectorMask API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html)
- [Vector API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [IntVector API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html)
- [Vector API User Guide — Java SE 27](https://docs.oracle.com/en/java/javase/27/core/vector-api.html)
