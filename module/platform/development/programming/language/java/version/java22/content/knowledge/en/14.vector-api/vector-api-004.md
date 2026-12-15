# VectorSpecies, Lane Count, and Choosing a Platform-Appropriate Species

## 1. Why Should You Not Assume a Vector Always Has 8 Elements?

When adding two `float` arrays, a vector operation can process multiple elements at corresponding positions. However, the number of elements processed in one vector is not fixed across all machines and data types. A 256-bit vector holds 8 `float` values, whereas the same width holds only 4 `double` values.

`VectorSpecies` describes the vector format an algorithm will use. From a species, the program knows the element type, total vector width, lane count, and how to split an array into suitable processing chunks.

This lesson belongs to the Java 22 module and focuses on concepts that still apply: choosing a platform-appropriate species, querying lane count via the API, and writing loops that do not rely on a hardcoded width. The core components covered exist in the [Java 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) and continue to be used in the [Java 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

**Modern reference baseline: JDK 27, November 25, 2026.** The Vector API still resides in the incubator module `jdk.incubator.vector`. Incubator is an API evolution status, distinct from preview. Examples in this lesson that only use the Vector API require adding the module at compile time and runtime; `--enable-preview` is not needed merely to use these operations. Package names and API contracts should be re-checked when switching JDKs because this is not yet a finalized Java SE API. See [module `jdk.incubator.vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

## 2. Species Is Formed from Element Type and Shape

### 2.1. Three Concepts to Keep Distinct

| Concept | Meaning | Example |
| --- | --- | --- |
| Element type | Primitive type of one value in a vector | `float`, `double`, `int` |
| Shape | Total width of the vector | `VectorShape.S_256_BIT` |
| Species | Combination of element type and shape | `float` with 256-bit shape |

A **lane** is a slot holding one element in a vector. Lane indices start at 0 and end at `species.length() - 1`.

For example, a 256-bit `float` vector can be visualized as:

```text
Full vector: 256 bits = 32 bytes

lane       0        1        2        3        4        5        6        7
       ┌────────┬────────┬────────┬────────┬────────┬────────┬────────┬────────┐
float  │ 32 bit │ 32 bit │ 32 bit │ 32 bit │ 32 bit │ 32 bit │ 32 bit │ 32 bit │
       └────────┴────────┴────────┴────────┴────────┴────────┴────────┴────────┘
```

A lane is a data slot in the SIMD model. It is not a Java thread, a CPU core, or a task submitted through an executor.

### 2.2. Formula for Computing Lane Count

For a chosen species:

```text
lane count = total vector bits / bits per element
```

In the API, the corresponding relationship is:

```text
species.length() = species.vectorBitSize() / species.elementSize()
```

| Vector width | Total vector bytes | `byte` lanes (8-bit) | `short` lanes (16-bit) | `int` or `float` lanes (32-bit) | `long` or `double` lanes (64-bit) |
| --- | --- | --- | --- | --- | --- |
| 64 bits | 8 | 8 | 4 | 2 | 1 |
| 128 bits | 16 | 16 | 8 | 4 | 2 |
| 256 bits | 32 | 32 | 16 | 8 | 4 |
| 512 bits | 64 | 64 | 32 | 16 | 8 |

This table shows the arithmetic of the formats; it does not assert that every combination is hardware-accelerated on your machine.

Do not compute the lane count manually at every usage site. Call `species.length()` so code works with the exact species selected. This also avoids mixing up bits and bytes.

### 2.3. `VectorSpecies<Float>` Still Represents Primitive Lanes

A common declaration:

```java
private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

The generic parameter is `Float` because Java generics require reference types. The lanes of `FloatVector` hold primitive `float` values; this declaration does not require allocating a `Float` object per lane.

When passing an element-type class to a factory, use the primitive class:

```java
VectorSpecies<Float> preferred = VectorSpecies.ofPreferred(float.class);
VectorSpecies<Float> fixed256 =
        VectorSpecies.of(float.class, VectorShape.S_256_BIT);
```

`float.class` and `Float.class` have different roles. These factories require a valid primitive element type, not a wrapper class. Details are in the [`VectorSpecies` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

## 3. Reading Species Properties Correctly

| Method | Returned quantity | Unit or result form |
| --- | --- | --- |
| `elementType()` | Primitive lane type | Such as `float.class` |
| `elementSize()` | Size of one lane | Bits |
| `length()` | Number of lanes in one vector | Element count |
| `vectorBitSize()` | Total vector size | Bits |
| `vectorByteSize()` | Total vector size | Bytes |
| `vectorShape()` | Shape of the species | A `VectorShape` value |

For a 256-bit `float` species:

```text
elementSize()    = 32
length()         = 8
vectorBitSize()  = 256
vectorByteSize() = 32
```

In a loop over `float[]`, array indices are counted in **elements**. Therefore, the step size is usually `length()`, not `vectorBitSize()` or `vectorByteSize()`.

Also distinguish between array element count and vector lane count:

```text
array.length     = total number of elements in the input data
species.length() = number of elements in one vector batch
```

A single species can be used to process arrays of varying lengths. A short array does not shrink the species width; the algorithm must handle cases that have fewer elements than a full vector.

## 4. Choosing a Species Based on Algorithm Goals

### 4.1. Start with `SPECIES_PREFERRED`

For computations on `float`, an appropriate starting point is:

```java
private static final VectorSpecies<Float> SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

This is the species selected by the platform as the preferred choice. When the same source code runs in an environment with a different preferred choice, `SPECIES.length()` may differ, while an algorithm using `length()` and `loopBound()` still adapts cleanly.

Do not tie the meaning of `PREFERRED` to a specific number such as 8 lanes or 256 bits. Nor is it a system that benchmarks all of your algorithms and picks the fastest result.

Per the contract of `VectorSpecies.ofPreferred`, preferred species across element types share a common shape. For instance, the preferred species for `float` and `double` have the same total bit width, but different lane counts because their element sizes differ. This property is useful when an algorithm needs to work with multiple element types. See the [`ofPreferred` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html#ofPreferred(java.lang.Class)).

Within a single run, a specific species describes a fixed format; it does not change its lane count per array or per loop. Adaptability comes from choosing the species for the execution environment and writing the algorithm in terms of that species' properties.

### 4.2. Fixed Species, `SPECIES_MAX`, and `ofLargestShape`

| Choice | Meaning | When to consider |
| --- | --- | --- |
| `FloatVector.SPECIES_PREFERRED` | Preferred species for `float` on the current platform | Algorithms needing portability and a baseline for performance measurement |
| `FloatVector.SPECIES_128`, `_256`, `_512` | Species with a fixed width by name | When a specific width is required or when comparing variants on a target environment |
| `FloatVector.SPECIES_MAX` | Species tied to `VectorShape.S_Max_BIT` | Understanding platform-dependent maximum shape; do not treat `MAX` as an alias for 512-bit |
| `VectorSpecies.ofLargestShape(float.class)` | Species with the largest shape chosen by the platform for that element type | Deliberate evaluation after understanding how it differs from the preferred species |
| `VectorSpecies.of(float.class, shape)` | Species for a specified element type and shape | Constructing a format from explicit shape information |

`ofLargestShape` considers the specific element type. The contract of `ofPreferred` selects a shape that can be shared across element types. On many platforms, the two choices may coincide; do not write algorithms assuming they always match.

Do not blindly pick the largest width on the assumption that processing more lanes is always faster. Speedup also depends on the operation, memory access pattern, and machine code generated by the runtime.

`VectorShape` also notes that choosing a specific shape can reduce portability or performance on other platforms. Consult the [`VectorShape` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html) and [`ofLargestShape` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html#ofLargestShape(java.lang.Class)).

## 5. Complete Example: Inspecting Species in the Running Environment

The `SpeciesInfoDemo.java` program prints properties instead of guessing lane counts from a CPU name:

```java
import jdk.incubator.vector.DoubleVector;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class SpeciesInfoDemo {
    private static final VectorSpecies<Float> FLOAT_SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        describe("float preferred", FLOAT_SPECIES);
        describe("double preferred", DoubleVector.SPECIES_PREFERRED);
        describe("float fixed 128", FloatVector.SPECIES_128);
        describe("float fixed 256", FloatVector.SPECIES_256);

        VectorSpecies<Float> fromFactory =
                VectorSpecies.ofPreferred(float.class);
        System.out.println("same preferred species = "
                + FLOAT_SPECIES.equals(fromFactory));
    }

    private static void describe(String label, VectorSpecies<?> species) {
        System.out.printf(
                "%s -> type=%s, shape=%s, vectorBits=%d, "
                        + "elementBits=%d, lanes=%d, vectorBytes=%d%n",
                label,
                species.elementType().getSimpleName(),
                species.vectorShape(),
                species.vectorBitSize(),
                species.elementSize(),
                species.length(),
                species.vectorByteSize());
    }
}
```

Compile and run with a JDK that has the Vector API module, such as JDK 27:

```shell
javac --add-modules jdk.incubator.vector -encoding UTF-8 SpeciesInfoDemo.java
java --add-modules jdk.incubator.vector SpeciesInfoDemo
```

A warning about using an incubator module conveys API status information, not evidence that the algorithm is wrong.

The output of the two preferred lines depends on the environment. If the platform chooses 256 bits, the key metrics will be:

```text
float preferred:  vectorBits=256, elementBits=32, lanes=8, vectorBytes=32
double preferred: vectorBits=256, elementBits=64, lanes=4, vectorBytes=32
```

This is a conditional example, not fixed output across all machines. The two fixed species in the program describe 4 and 8 `float` lanes respectively; being able to print their metadata does not prove that operations on them will be hardware-accelerated.

Use `equals` when comparing species by value. Do not rely on `==`, object identity, or synchronization locks on Vector API objects. These objects have value-based semantics; see the [Vector API package performance notes](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

## 6. Writing Loops Driven by Actual Lane Count

### 6.1. Splitting an Array into Full-Vector and Tail Parts

Suppose:

```text
n = number of array elements
L = species.length()
bound = species.loopBound(n)
```

For non-negative `n`, we can deduce:

```text
bound = floor(n / L) * L
full-vector range: [0, bound)
tail range:        [bound, n)
```

Example with `n = 23`:

| Lane count L | `loopBound(23)` | Full batches | Tail elements |
| --- | --- | --- | --- |
| 4 | 20 | 5 | 3 |
| 8 | 16 | 2 | 7 |
| 16 | 16 | 1 | 7 |
| 32 | 0 | 0 | 23 |

The table illustrates data partitioning by vector length, not a list of lane counts supported by the current machine.

When `L = 8`, the array is split as follows:

```text
Indices: 0..7        8..15       16..22
        ├───────────┼───────────┼───────────┤
        vector 1    vector 2    7-element tail
```

`loopBound` ensures unmasked loads only touch valid elements. It does not handle the tail for you.

### 6.2. Adding Two Arrays Without Hardcoding Width

Program `VectorAdditionDemo.java`:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class VectorAdditionDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        float[] left = new float[23];
        float[] right = new float[23];

        for (int i = 0; i < left.length; i++) {
            left[i] = i + 1;
            right[i] = 100.0f;
        }

        float[] result = add(left, right);

        System.out.println("lanes = " + SPECIES.length());
        System.out.println("vector bound = "
                + SPECIES.loopBound(left.length));
        System.out.println("first = " + result[0]);
        System.out.println("last = " + result[result.length - 1]);
    }

    public static float[] add(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("array lengths must match");
        }

        float[] result = new float[left.length];
        int lanes = SPECIES.length();
        int bound = SPECIES.loopBound(left.length);
        int i = 0;

        for (; i < bound; i += lanes) {
            FloatVector a = FloatVector.fromArray(SPECIES, left, i);
            FloatVector b = FloatVector.fromArray(SPECIES, right, i);
            a.add(b).intoArray(result, i);
        }

        for (; i < left.length; i++) {
            result[i] = left[i] + right[i];
        }

        return result;
    }
}
```

Compile and run:

```shell
javac --add-modules jdk.incubator.vector -encoding UTF-8 VectorAdditionDemo.java
java --add-modules jdk.incubator.vector VectorAdditionDemo
```

If the preferred species has 8 lanes, the expected output is:

```text
lanes = 8
vector bound = 16
first = 101.0
last = 123.0
```

The two species-related lines may differ in other environments. The first and last result values must still be `101.0` and `123.0` for the example data.

The same `add` method handles empty arrays and arrays shorter than one vector: the vector section does not execute when `bound = 0`, and the scalar loop processes the existing elements. The print statements in `main` use a 23-element array, so reading the first and last elements is valid.

A single species is used for loading data, adding, and advancing the index. Declaring the species `static final` also aligns with the storage pattern recommended by the API documentation to help optimization. That gives the runtime an opportunity to optimize; it does not replace benchmarking.

### 6.3. Do Not Replace `loopBound` with an Unconditional Bit Trick

A commonly seen formula is:

```java
int bound = n & ~(lanes - 1);
```

This formula only equals rounding down to a multiple of the lane count when `lanes` is a power of two. You should not turn that assumption into a hidden requirement of code using platform-dependent species.

For instance, considering a hypothetical species with 12 `float` lanes, corresponding to 384 bits, the largest multiple of 12 not exceeding 23 is 12. The bit trick above yields 20, which is not a valid multiple of 12. This is an arithmetic example illustrating the flawed assumption, not a claim that the current machine uses 384-bit vectors.

Using `species.loopBound(n)` expresses the intent directly and does not require assuming the lane count is a power of two. The package documentation also notes platform-dependent shapes with widths outside typical milestones. See the [Vector API loop guide](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

## 7. Masks Handle Valid Lanes Without Changing the Species

Another way to handle the tail is with a mask. After the full-vector loop in the example above, you can replace the scalar loop with:

```java
if (i < left.length) {
    var mask = SPECIES.indexInRange(i, left.length);
    var a = FloatVector.fromArray(SPECIES, left, i, mask);
    var b = FloatVector.fromArray(SPECIES, right, i, mask);
    a.add(b).intoArray(result, i, mask);
}
```

This replacement goes inside the `add` method, where `i`, `left`, `right`, and `result` are already declared as before.

If the species has 8 lanes and 3 elements remain:

```text
lane:        0 1 2 3 4 5 6 7
mask:        T T T F F F F F
lane count:  still 8
valid lanes: 3
```

The mask selects which lanes are read or written. It does not turn an 8-lane vector into a new 3-lane species. Masked loads and stores avoid accessing out-of-bounds elements in the tail.

Both the mask and the vectors must have compatible species. Creating the mask via `SPECIES.indexInRange(...)` from the exact species in use is how you keep them consistent. See the [`VectorMask` API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html).

For addition here, both the scalar-tail and masked-tail approaches are clear. Which is faster must be measured in the specific context; using a mask in every loop iteration is not automatically better than using one only for the tail.

## 8. Keep Species Consistent Within an Operation

Java's type system does not express all compatibility constraints. Two variables both typed as `FloatVector` can still belong to different species.

| Pair of formats | Point to recognize |
| --- | --- |
| 128-bit `float` and 256-bit `float` | Same lane type, different shape and lane count |
| 256-bit `float` and 256-bit `double` | Same total bit width, different element type and lane count |
| 256-bit `float` and 512-bit `double` | Same 8 lanes, different element type and shape |
| Two `float` vectors loaded with the same species | Share the same format for standard lane-wise addition |

Do not directly add two vectors of different species expecting the runtime to widen or narrow them automatically. If an algorithm requires changing element types or shapes, you must use the conversion or reinterpretation operations defined by the API and understand how the data maps.

Likewise, `VectorMask<Float>` indicates the relevant element type, not that masks of all shapes are interchangeable. A mask for a 128-bit species does not automatically become a mask for a 256-bit species.

A maintainable organization is to use the same `SPECIES` constant across an entire computational kernel: vector creation, mask creation, bound calculation, and index increments. When the species choice changes, all of those pieces update from a single source.

## 9. Choosing a Species Is a Portability and Performance Decision

### 9.1. More Lanes Is Not Enough to Conclude It Is Faster

The Vector API expresses computations so the runtime can compile them to SIMD instructions when hardware and runtime support are appropriate. A wider vector object in Java code does not prove a corresponding hardware instruction was used.

Factors to consider:

| Factor | Impact on choice |
| --- | --- |
| Hardware and runtime support | Determines whether the operation and shape are suitably accelerated |
| Array size | Short data may not fill one vector batch or may incur high orchestration overhead relative to computation |
| Memory access | Reads, writes, and memory bandwidth may dominate runtime |
| Operation type | A simple addition differs from operations needing conversions or lane rearrangements |
| Tail portion | Changing species alters how many elements are handled by scalar or masked code |
| How JIT optimizes code | Depends on kernel structure and species information available to the compiler |

Do not deduce that an 8-lane vector will make the entire application 8 times faster. The lane count describes the number of elements in the vector format; final performance includes many other costs.

### 9.2. A Practical Starting Approach

First, use `SPECIES_PREFERRED` and write the kernel correctly for whatever lane count that choice provides. Keep tail handling clear and verify the algorithm neither drops nor duplicates elements.

Only when there is a specific performance need should you compare fixed species or the largest choice on the target environment. Each variant must perform the exact same work, including the tail and any overhead needed in the real application.

When measuring, give the runtime adequate opportunity to optimize, use representative data sizes, and ensure computed results are consumed. Keep metadata printing separate from timing measurements; the programs in this lesson illustrate API behavior, not benchmarks.

If passing `VectorSpecies` as a parameter for convenient experimentation, also measure the call pattern the application actually uses. Do not assume a kernel receiving a varying species has the same optimization characteristics as a kernel using a `static final` constant.

### 9.3. Two Distinct Levels of Portability

**Algorithmic portability** means the same code executes correctly when lane count changes: step by `length()`, bound by `loopBound()`, and handle the tail completely.

**Performance portability** means the code maintains appropriate performance across target environments. `SPECIES_PREFERRED` helps start in that direction, yet you still must measure on the actual machines and runtimes you will deploy to. That a fixed shape runs correctly does not prove it is a good choice in every environment.

## 10. Common Pitfalls When Using Species

| Symptom or coding pattern | Problem | Fix |
| --- | --- | --- |
| Incrementing array index by `vectorBitSize()` | Confusing bit count with element count | Use `species.length()` |
| Using `vectorByteSize()` as the `float[]` element count | Confusing bytes with `float` lanes | Query lane count directly |
| Hardcoding `i += 8` with preferred species | Assuming preferred width is always 8 lanes | Increment by `species.length()` |
| Stopping right after `loopBound(n)` | Dropping trailing elements | Add a scalar loop or masked tail handling |
| Loading a full vector for every `i < n` | Final iteration may read past array bounds | Use unmasked loads only within the full-vector section |
| Using bit tricks for rounding without checking assumptions | Depends on lane count being a power of two | Use `loopBound(n)` |
| Adding two `FloatVector` instances from different species | Identical class type does not guarantee compatibility | Keep species consistent within the kernel |
| Passing `Float.class` to a factory requiring lane type | Wrapper is not the required primitive element type | Use `float.class` |
| Always picking 512-bit assuming it is fastest | Ignores platform, operations, and actual overhead | Start with preferred, then measure if needed |
| Running without the incubator module | JVM or compiler cannot see the required API | Add `--add-modules jdk.incubator.vector` at the right stages |

When implementing a new computation, determine the element type first, pick a species, and then let the species provide the batch length and processing bound. Keep data element count, vector lane count, and mask-enabled lane count clearly separated. Organizing code this way keeps the algorithm correct across platforms and ensures performance evaluation is grounded in a complete-loop kernel.
