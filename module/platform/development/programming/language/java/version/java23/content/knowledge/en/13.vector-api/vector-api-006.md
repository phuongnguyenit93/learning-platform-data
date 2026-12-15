# Loading Data from Arrays and Storing Results Back to Arrays

The Vector API allows processing multiple primitive values in a single vector rather than processing elements one by one in a scalar loop. When working with arrays, the two basic operations are `fromArray()` to load lanes from an array into a vector and `intoArray()` to write a vector's lanes back to an array. Combining them with vector operations lets you build batched arithmetic loops, such as adding two arrays, multiplying each element by a factor, or normalizing data.

The Vector API helps express computations in SIMD (Single Instruction, Multiple Data) style. The JVM can compile vector operations into vector instructions suitable for the running CPU. The API does not guarantee every program will be faster; you must measure on real data and hardware.

## API and version status

The Vector API remains an incubator module, not yet a stable Java SE API:

| Java version | JEP | Status |
|---|---|---|
| Java 16 | JEP 338 | First Incubator |
| Java 17 | JEP 414 | Second Incubator |
| Java 18 | JEP 417 | Third Incubator |
| Java 19 | JEP 426 | Fourth Incubator |
| Java 20 | JEP 438 | Fifth Incubator |
| Java 21 | JEP 448 | Sixth Incubator |
| Java 22 | JEP 460 | Seventh Incubator |
| Java 23 | JEP 469 | Eighth Incubator |
| Java 24 | JEP 489 | Ninth Incubator |
| Java 25 | JEP 508 | Tenth Incubator |
| Java 26 | JEP 529 | Eleventh Incubator |
| Java 27 | JEP 537 | Twelfth Incubator |

As of November 29, 2026, JDK 27 is the latest GA release and the Vector API still resides in the `jdk.incubator.vector` module. Incubator APIs may change incompatibly or be removed in a future release; do not treat this as a stable API to depend on without an upgrade plan.

JEP 548 proposes the thirteenth incubator round for JDK 28 and adds vectors for the `Float16` type. As of November 29, 2026, this JEP is still in Candidate/Proposed to Target status, not yet a finalized API for a JDK 28 GA release. Therefore, the examples in this article follow the JDK 27 Javadoc.

The Vector API is an incubator module, not a preview feature. When compiling and running, you must add the module using `--add-modules jdk.incubator.vector`; `--enable-preview` is not needed solely for using the Vector API.

## Vector, lane, and species model

A vector holds multiple values of the same element type. Each position in a vector is called a *lane*. For instance, an `IntVector` can hold multiple `int` values; vector addition performs pairwise addition across corresponding lanes.

`VectorSpecies<E>` describes the shape of a vector: element type, lane count, and shape. Rather than assuming the CPU always handles 4, 8, or 16 elements, use the species appropriate for the data type:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` chooses the shape preferred by the runtime on the current platform. Obtain the actual lane count via `SPECIES.length()`; do not hard-code the lane count so the program can adapt to different CPU architectures.

Illustrative diagram:

```text
Input array A:   [10, 20, 30, 40, 50, 60, ...]
Input array B:   [ 1,  2,  3,  4,  5,  6, ...]

fromArray(A)  -> lanes [10, 20, 30, 40, ...]
fromArray(B)  -> lanes [ 1,  2,  3,  4, ...]
add()         -> lanes [11, 22, 33, 44, ...]
intoArray(C)  -> writes [11, 22, 33, 44, ...] to the result array
```

## Loading a vector from an array with `fromArray()`

For `IntVector`, the basic overload has the form:

```java
IntVector.fromArray(VectorSpecies<Integer> species, int[] array, int offset)
```

`offset` is an element index in the array, not a byte offset. For each lane `n`, the API loads `array[offset + n]` into lane `n` of the vector.

```java
int[] values = {10, 20, 30, 40, 50, 60};
IntVector vector = IntVector.fromArray(SPECIES, values, 0);
```

The vector is loaded from the start of the array in lane order. If the species has `L` lanes, the unmasked operation requires the data region from `offset` through `offset + L - 1` to lie completely within the array.

### Bounds-checking rules

`fromArray(species, array, offset)` throws `IndexOutOfBoundsException` if any lane requires an index outside the array. Consequently, you cannot call the unmasked overload at the end of an array when fewer remaining elements exist than the lane count.

For example, if a vector has 8 lanes but only 3 elements remain, an unmasked load at that offset would exceed bounds. There are two common ways to handle this:

- Use `species.loopBound(length)` to run vectors only over full-lane chunks, then handle the remainder with a scalar loop.
- Use an overload accepting `VectorMask` to load only the remaining valid lanes.

## Writing a vector back to an array with `intoArray()`

After computing, `intoArray()` writes lanes into an existing array:

```java
vector.intoArray(int[] array, int offset)
```

Lane `n` is written to `array[offset + n]`. The destination array must have enough room for all lanes; otherwise, the API throws `IndexOutOfBoundsException`.

```java
int[] output = new int[SPECIES.length()];
vector.intoArray(output, 0);
```

Unlike `toArray()`, `intoArray()` writes into an array provided by the application. `toArray()` allocates and returns a new array containing the vector's lanes. When processing large arrays block by block, `intoArray()` is usually preferable because you can reuse the destination array instead of allocating a new array per block.

## Complete example: adding two arrays with vectors

Suppose you need to compute `result[i] = left[i] + right[i]` for two arrays of equal length. Each vector iteration processes `SPECIES.length()` elements.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;
import java.util.Objects;

public class VectorArrayAdd {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void add(int[] left, int[] right, int[] result) {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
        Objects.requireNonNull(result);

        int length = left.length;
        if (right.length != length || result.length != length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int upperBound = SPECIES.loopBound(length);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);

            a.add(b).intoArray(result, i);
        }

        // Process remaining elements that do not fill a whole vector.
        for (; i < length; i++) {
            result[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        int[] left = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        int[] right = {10, 20, 30, 40, 50, 60, 70, 80, 90};
        int[] result = new int[left.length];

        add(left, right, result);

        System.out.println(java.util.Arrays.toString(result));
    }
}
```

Output:

```text
[11, 22, 33, 44, 55, 66, 77, 88, 99]
```

`SPECIES.loopBound(length)` returns the largest bound not exceeding `length` at which a full vector still fits inside the array. If the species has 4 lanes and the array has 9 elements, the vector loop processes offsets `0` and `4`; the scalar loop processes the element at offset `8`.

### Why is `loopBound()` needed?

Do not write:

```java
for (int i = 0; i < array.length; i += SPECIES.length()) {
    IntVector v = IntVector.fromArray(SPECIES, array, i);
    // ...
}
```

The loop above can load out of bounds on the final block when the element count is not divisible by the lane count. `loopBound()` identifies the region processable by unmasked vectors, while the remainder is handled separately.

## Handling the remainder with a mask

Instead of falling back to a scalar loop at the end, you can use `VectorMask` to load and store only lanes with valid indices.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;
import java.util.Objects;

public class VectorArrayAddMasked {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void add(int[] left, int[] right, int[] result) {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
        Objects.requireNonNull(result);

        int length = left.length;
        if (right.length != length || result.length != length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < length; i += SPECIES.length()) {
            VectorMask<Integer> mask = SPECIES.indexInRange(i, length);

            IntVector a = IntVector.fromArray(SPECIES, left, i, mask);
            IntVector b = IntVector.fromArray(SPECIES, right, i, mask);

            a.add(b).intoArray(result, i, mask);
        }
    }
}
```

`SPECIES.indexInRange(i, length)` creates a mask enabling lanes whose index `i + laneIndex` falls within `[0, length)`. For masked overloads:

- `fromArray(..., mask)` reads only enabled lanes; unset lanes are set to the element type's default value, here `0`.
- `intoArray(..., mask)` writes only enabled lanes; positions in the destination array corresponding to unset lanes remain untouched.
- Bounds checks apply only to lanes enabled in the mask.

Masks avoid a scalar branch for the remainder. However, neither tail strategy is universally faster: `loopBound()` plus a scalar tail and a masked tail should be benchmarked on real workloads.

## Another example: scaling elements by a factor

When there is only one input array, you can load a vector, multiply by a scalar, and write to the result array:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> FLOAT_SPECIES =
        FloatVector.SPECIES_PREFERRED;

static void scale(float[] input, float factor, float[] output) {
    if (output.length != input.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int upperBound = FLOAT_SPECIES.loopBound(input.length);
    int i = 0;

    for (; i < upperBound; i += FLOAT_SPECIES.length()) {
        FloatVector values = FloatVector.fromArray(FLOAT_SPECIES, input, i);
        values.mul(factor).intoArray(output, i);
    }

    for (; i < input.length; i++) {
        output[i] = input[i] * factor;
    }
}
```

The `mul(factor)` operation applies the factor to all lanes. The same structure can be used for normalization, adding offsets, clamping against thresholds, or other numeric calculations expressible with the Vector API.

## Common load and store overloads

In addition to contiguous unmasked and masked forms, the API provides overloads using an index map to load or store at non-contiguous positions:

| API | Purpose |
|---|---|
| `IntVector.fromArray(species, array, offset)` | Loads contiguous lanes from an `int[]` array |
| `IntVector.fromArray(species, array, offset, mask)` | Loads lanes enabled in the mask |
| `IntVector.fromArray(species, array, offset, indexMap, mapOffset)` | Loads at relative indices in an index map (gather) |
| `IntVector.fromArray(species, array, offset, indexMap, mapOffset, mask)` | Masked gather |
| `vector.intoArray(array, offset)` | Writes lanes contiguously to an array |
| `vector.intoArray(array, offset, mask)` | Writes lanes enabled in the mask |
| `vector.intoArray(array, offset, indexMap, mapOffset)` | Writes according to an index map (scatter) |
| `vector.intoArray(array, offset, indexMap, mapOffset, mask)` | Masked scatter |

Gather/scatter is useful when data sits at non-contiguous positions. You must validate both the index map and target indices: `offset + indexMap[mapOffset + lane]` must be valid for every accessed lane. For sequential processing over contiguous arrays, the basic overloads are typically easier to read and easier to optimize.

## Common mistakes when loading and storing arrays

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming a vector always has a fixed lane count | Incorrect on other CPUs or runtimes | Use `SPECIES_PREFERRED` and `SPECIES.length()` |
| Loading a full vector in an incomplete final block | `IndexOutOfBoundsException` | Use `loopBound()` or a masked load |
| Writing a full vector beyond the destination array size | `IndexOutOfBoundsException` | Check lengths or use a mask |
| Confusing `offset` with a byte offset | Reading/writing at wrong positions | Array API offsets are element indices |
| Using different species for vectors in the same operation | Incompatible shapes or errors | Use the same species for load, operation, and store |
| Forgetting to handle the remainder | Missing trailing elements | Scalar tail or masked tail |
| Thinking `intoArray()` creates a new array | Risk of overwriting an unintended buffer | `intoArray()` writes into the passed array; `toArray()` allocates a new array |
| Assuming the Vector API is always faster than scalar | Can complicate code without speeding it up | Benchmark and compare on real workloads |
| Using the Vector API while forgetting to add the module | Module/package not found at compile or runtime | Add `--add-modules jdk.incubator.vector` |

## Evaluating performance properly

The Vector API can improve throughput for repeated operations over large amounts of data, but effectiveness depends on:

- Which vector instruction sets the CPU supports and whether the JVM takes advantage of them.
- Whether the data volume is large enough to offset loop setup and remainder-handling costs.
- Whether data is contiguous, has good locality, and has minimal inter-element dependencies.
- Whether operations can be vectorized directly or require extra type conversions/memory writes.
- Whether allocation, memory reads/writes, and memory bandwidth become bottlenecks.

Benchmark both scalar and vector with representative data, warm up the JVM thoroughly, and use tools such as JMH. Do not draw conclusions from a short run or merely from the fact that code uses `IntVector`/`FloatVector`.

## Compiling and running

On JDK 27, the Vector API is an incubator module. Compile and run the example by adding the module at both steps:

```bash
javac --add-modules jdk.incubator.vector VectorArrayAdd.java
java --add-modules jdk.incubator.vector VectorArrayAdd
```

The compiler/runtime may display a warning that an incubator module is in use. This is the expected status of the API. `--enable-preview` is not required for the Vector API.

If the project uses a module descriptor, declare the dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

## References

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — status of the Vector API in JDK 27.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — vector operations, `toArray()`, and `intoArray()`.
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — `fromArray()` for `int[]` and mask/index map overloads.
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html) — loading and storing `float[]` data.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — species, preferred shape, lane count, `loopBound()`, and `indexInRange()`.
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — masks for vector operations.
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548) — proposed next incubator round for JDK 28, including `Float16` vectors.
