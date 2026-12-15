# Vector, Species, Lane, and Mask Model for Data-Parallel Processing

> **Chapter:** Vector API  
> **Scope:** Vector API in JDK 25, continuing to incubate in JDK 26 and JDK 27.  
> **Goal:** Understand the SIMD model, how `VectorSpecies` defines vector format, how data is divided into lanes, and how `VectorMask` controls per-lane computation.

## 1. What problem does the Vector API solve?

Many programs process a large number of independent elements using the same formula: adding two numeric arrays, multiplying each pixel, normalizing signals, computing scores for many records, or filtering numeric data. The traditional scalar approach processes one element at a time:

~~~java
for (int i = 0; i < a.length; i++) {
    result[i] = a[i] + b[i];
}
~~~

This loop is easy to read and is often optimized by the JIT compiler. However, if the hardware has SIMD (Single Instruction, Multiple Data) registers, the CPU can perform the same operation on multiple elements in a single vector instruction. The Vector API allows developers to explicitly express computations over groups of lanes so HotSpot has the opportunity to generate suitable SIMD code.

For example, a 256-bit vector containing `int` lanes can have 8 lanes, since each `int` occupies 32 bits. Vector addition applies the same addition operation to all 8 corresponding lane pairs.

~~~mermaid
flowchart LR
    A["A: [a0, a1, a2, a3]"] --> C["Vector add"]
    B["B: [b0, b1, b2, b3]"] --> C
    C --> D["R: [a0+b0, a1+b1, a2+b2, a3+b3]"]
~~~

The Vector API is suited for structured data and operations that can be performed independently across multiple elements. It does not automatically split work into multiple Java threads. SIMD is parallelism at the CPU instruction and register level; thread-level parallelism is a separate layer and can be combined independently when the problem requires it.

### Scenarios that can benefit

- Image, video, and pixel processing.
- Digital signals, audio, and data transformations.
- Matrix or numerical vector computations.
- Batch numerical data analysis.
- Encryption, checksums, or suitable buffer operations.
- Certain preprocessing steps in machine learning and simulations.

Not every loop is suitable. Algorithms with complex branching, loop-carried data dependencies, scattered memory access, or I/O bottlenecks may not benefit significantly.

## 2. Current status: Vector API remains an incubating module

The Vector API has evolved across multiple incubator rounds. According to current JEPs and release notes:

| JDK | JEP | Status |
|---|---|---|
| Java 25 | JEP 508 | Vector API — Tenth Incubator |
| Java 26 | JEP 529 | Vector API — Eleventh Incubator |
| Java 27 | JEP 537 | Vector API — Twelfth Incubator |

As of 27-11-2026, the Vector API is still an **incubating API**, not yet a stable Java SE API. JDK 27 continues placing the API into its twelfth incubator. The API may change or be removed in a future release.

This does not mean the API is unusable. You can experiment, build internal applications, and evaluate performance with a supporting JDK. However, projects need to:

- Explicitly pin the JDK vendor and release used for compilation and execution.
- Re-verify the API when upgrading JDKs.
- Not assume source or binary compatibility across incubator rounds.
- Weigh the risk when publishing public libraries that depend on an incubator module.
- Have a fallback scalar implementation if the application must run on runtimes that do not provide this module.

**Incubator is not the same as a preview feature.** The Vector API is provided via the `jdk.incubator.vector` module; when using it on the classpath, that module must be resolved. `--enable-preview` is not needed just to use the Vector API.

## 3. Core concepts: vector, lane, shape, species, and mask

These five concepts form the programming model of the Vector API.

| Concept | Meaning | Example |
|---|---|---|
| Vector | An immutable sequence of a fixed number of lanes with the same element type | `IntVector` |
| Lane | A single position holding one primitive value within a vector | Lane 0 holds `12`, lane 1 holds `25` |
| Shape | Vector format/width in bits | `S_128_BIT`, `S_256_BIT` |
| Species | Combines lane type and shape, determining lane count and vector type | `IntVector.SPECIES_PREFERRED` |
| Mask | A boolean sequence with the same lane count, enabling/disabling each lane during operations | `VectorMask<Integer>` |

Example of a 128-bit vector with `int` lanes:

~~~text
Shape: 128 bit
Element type: int (32 bit)
Lane count: 128 / 32 = 4

+---------+---------+---------+---------+
| lane 0  | lane 1  | lane 2  | lane 3  |
|   10    |   20    |   30    |   40    |
+---------+---------+---------+---------+
~~~

The Vector API supports six primitive lane types:

- `byte` — `ByteVector`
- `short` — `ShortVector`
- `int` — `IntVector`
- `long` — `LongVector`
- `float` — `FloatVector`
- `double` — `DoubleVector`

Even though the generic type appears as `Vector<Integer>`, internal lanes still hold primitive `int` values; the Vector API avoids boxing individual elements into `Integer`.

## 4. VectorSpecies: defining compatible vector formats

`VectorSpecies<E>` represents a unique combination of primitive lane type (ETYPE), vector shape (VSHAPE), and the corresponding lane count for that lane type and shape.

Example:

~~~java
VectorSpecies<Integer> species = IntVector.SPECIES_256;
~~~

This species represents a vector with `int` lanes and a 256-bit shape. On a suitable architecture, it has 8 lanes.

Queryable information:

~~~java
int lanes = species.length();
int vectorBits = species.vectorBitSize();
int elementBits = species.elementSize();
~~~

- `length()` returns the lane count.
- `vectorBitSize()` returns the total vector width.
- `elementSize()` returns the bit width of a single lane.

For a 256-bit `int` species, the respective results are 8 lanes, 256 total bits, and 32 bits per lane.

### Using SPECIES_PREFERRED for portable code

Do not assume every CPU supports a fixed shape. Use the species preferred by the runtime:

~~~java
static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
~~~

`SPECIES_PREFERRED` lets the runtime select a shape appropriate for the current platform. One machine might prefer 128 bits, while another might prefer 256 or 512 bits. The lane count changes accordingly.

Fixed species like `IntVector.SPECIES_128`, `SPECIES_256`, or `SPECIES_512` can be used when there is a specific reason, provided you understand the target platform. If a shape is not supported by hardware/runtime to emit optimal SIMD instructions, the implementation may fall back to scalar execution.

**Recommendation:** store the species in a `static final` field and write algorithms based on `species.length()` rather than hard-coding the lane count.

## 5. Lane-wise operation: same operation on corresponding lanes

Most vector operations are lane-wise. Each lane of the result is computed from the lanes at the same index in the input vectors.

Example:

~~~text
A = [10, 20, 30, 40]
B = [ 1,  2,  3,  4]

A.add(B)

R = [11, 22, 33, 44]
~~~

For two vectors of the same species, addition is applied independently to each pair of lanes. Common operations include:

| Group | Examples | Description |
|---|---|---|
| Arithmetic | `add`, `sub`, `mul`, `div` | Add, subtract, multiply, divide per lane |
| Comparison | `compare`, `lt`, `eq`, `gt` | Produce a mask from comparison results |
| Min/max | `min`, `max` | Select smaller/larger value per lane |
| Bitwise | `and`, `or`, `xor` | Bitwise logic operations for integral lanes |
| Reduction | `reduceLanes` | Combine multiple lanes into a single scalar |
| Reformat | `convert`, `reinterpretShape` | Convert lane type or reinterpret data representation |
| Cross-lane | `rearrange`, `slice`, `unslice` | Move data across lanes |

Input vectors of an operation generally must have the same species. Mixing different shapes or lane counts can cause the operation to throw a type/shape check error. You can call `check(species)` to explicitly verify that a vector or mask is compatible with the expected species.

## 6. First example: adding two arrays using IntVector

Create file `VectorApiDemo.java`:

~~~java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

import java.util.Arrays;

public class VectorApiDemo {

    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static void add(int[] a, int[] b, int[] result) {
        if (a.length != b.length || result.length < a.length) {
            throw new IllegalArgumentException("Array lengths are incompatible");
        }

        int upperBound = SPECIES.loopBound(a.length);
        int i = 0;

        // Process groups with enough lanes for a full vector.
        for (; i < upperBound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);
            IntVector vr = va.add(vb);
            vr.intoArray(result, i);
        }

        // Process the remaining tail elements using scalar code.
        for (; i < a.length; i++) {
            result[i] = a[i] + b[i];
        }
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
        int[] b = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100};
        int[] result = new int[a.length];

        add(a, b, result);

        System.out.println(Arrays.toString(result));
        System.out.println("Species: " + SPECIES);
        System.out.println("Lanes per vector: " + SPECIES.length());
    }
}
~~~

Output:

~~~text
[11, 22, 33, 44, 55, 66, 77, 88, 99, 110]
Species: Species[int, ..., ...]
Lanes per vector: ...
~~~

The `...` parts depend on the CPU/runtime. Do not hard-code the lane count in expected output because `SPECIES_PREFERRED` may vary across machines.

In each vector loop iteration:

1. `fromArray()` loads a group of lanes from the array.
2. `add()` adds the corresponding lanes.
3. `intoArray()` writes the resulting vector back to the array.

`loopBound(a.length)` returns the largest index that is a multiple of the lane count and does not exceed the array length. As a result, the vector loop only executes while a complete vector remains.

## 7. Mask: controlling computation per lane

`VectorMask<E>` is an immutable boolean sequence with the same lane count and a species compatible with the vector. Each bit of the mask determines whether the corresponding lane participates in the operation.

Example:

~~~text
Vector: [  5,  12,  -3,  20,   8,  -1,  30,   4]
Mask:   [  T,   T,   .,   T,   T,   .,   T,   T]
                T = selected lane
                . = unselected lane
~~~

A mask can be created from a comparison:

~~~java
IntVector values = IntVector.fromArray(SPECIES, data, 0);
VectorMask<Integer> positive =
        values.compare(VectorOperators.GT, 0);
~~~

`positive` has `true` bits in lanes where the value is greater than 0.

You can use a mask to select lanes in a computation or blend two vectors:

~~~java
IntVector increased = values.blend(
        values.add(10),
        positive);
~~~

With `blend(other, mask)`, lanes enabled in the mask take values from `other`; lanes not enabled retain values from the current vector. Here, the result adds 10 to positive numbers while leaving other lanes unchanged.

Masks can also be combined logically:

~~~java
VectorMask<Integer> greaterThanZero =
        values.compare(VectorOperators.GT, 0);

VectorMask<Integer> lessThanTwenty =
        values.compare(VectorOperators.LT, 20);

VectorMask<Integer> selected =
        greaterThanZero.and(lessThanTwenty);
~~~

`selected` picks lanes satisfying both conditions simultaneously. Common operations include `and`, `or`, `xor`, `not`, `allTrue()`, and `trueCount()`.

### Masked operation

Many methods accept a mask as the final parameter. Enabled lanes perform the operation; disabled lanes are skipped. With masked load/store, disabled lanes do not read or write the corresponding array elements. This is useful when handling array tails or conditional data regions.

A mask must be compatible with the vector in terms of species/lane count. Do not take a mask from one species and arbitrarily apply it to a vector of another species.

## 8. Handling array tails with indexInRange

Array lengths are often not divisible by the lane count. If a vector has 8 lanes and the array has 10 elements, 2 elements remain after one full iteration. There are two common approaches:

- Use `loopBound()` and then handle the tail with scalar code, as in the previous example.
- Use a mask for conditional load and store even on the final iteration.

`VectorSpecies.indexInRange(offset, limit)` creates a mask enabling only lanes whose indices fall within the valid range `[0, limit)`.

~~~java
static void addMasked(int[] a, int[] b, int[] result) {
    if (a.length != b.length || result.length < a.length) {
        throw new IllegalArgumentException("Array lengths are incompatible");
    }

    for (int i = 0; i < a.length; i += SPECIES.length()) {
        VectorMask<Integer> mask =
                SPECIES.indexInRange(i, a.length);

        IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
        IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);

        va.add(vb).intoArray(result, i, mask);
    }
}
~~~

On the final iteration, if only 2 elements remain, the mask enables only the first two lanes. Remaining lanes neither read from the arrays nor write to the result.

| Approach | Advantages | Considerations |
|---|---|---|
| `loopBound()` + scalar tail | Main vector loop needs no mask; usually a good starting point for optimization | Adds a separate scalar loop for the remainder |
| `indexInRange()` + masked load/store | Concise code, single loop; safe boundary handling | Mask is computed on every iteration; performance depends on CPU/JIT and workload |

Do not assume one approach is always faster. Measure on target data and hardware.

## 9. Species, shape, and hardware-dependent lane count

A species is not just a data type name. It binds both lane type and vector shape. Most standard lane-wise operations require input vectors to share the same shape and lane count so lanes pair up properly.

Examples:

| Species | Lane type | Vector width | Lane count |
|---|---|---:|---:|
| `IntVector.SPECIES_128` | `int` | 128 bit | 4 |
| `IntVector.SPECIES_256` | `int` | 256 bit | 8 |
| `IntVector.SPECIES_512` | `int` | 512 bit | 16 |
| `FloatVector.SPECIES_256` | `float` | 256 bit | 8 |
| `DoubleVector.SPECIES_256` | `double` | 256 bit | 4 |

This is a size relationship, not a promise that the CPU will actually execute a single corresponding hardware instruction. The ability to generate SIMD instructions also depends on the CPU, JDK build, JIT compiler, and specific operation.

`SPECIES_PREFERRED` helps code adapt to the platform:

~~~java
VectorSpecies<Float> floatSpecies =
        FloatVector.SPECIES_PREFERRED;

System.out.println(floatSpecies.vectorShape());
System.out.println(floatSpecies.vectorBitSize());
System.out.println(floatSpecies.length());
~~~

Do not assume `SPECIES_PREFERRED` is always 256 bits or that the lane count is always a power of two. Use `length()` and `loopBound()` instead of custom bit tricks based on a fixed lane count.

## 10. Reduction: combining lanes into a scalar value

Some problems need an aggregated result rather than keeping a vector, such as computing a sum or maximum value. The Vector API provides reduction operations like `reduceLanes()`.

Example of summing `int` elements:

~~~java
static long sum(int[] values) {
    int upperBound = SPECIES.loopBound(values.length);
    int i = 0;
    long total = 0;

    for (; i < upperBound; i += SPECIES.length()) {
        IntVector vector = IntVector.fromArray(SPECIES, values, i);
        total += vector.reduceLanes(VectorOperators.ADD);
    }

    for (; i < values.length; i++) {
        total += values[i];
    }

    return total;
}
~~~

In this example, each vector is summed within the `int` domain, and then the scalar result is added into the `long` variable. Because `IntVector`'s reduction still returns an `int`, if the sum of lanes in a single vector can exceed the `int` range, the reduction result may overflow before being added to `long`. When an accurate sum over a large range is needed, widen lanes to `long` before reduction or choose an appropriate algorithm.

For floating-point numbers, vector reduction may add lanes in a different order than a scalar loop. Because floating-point addition is not strictly associative due to rounding, results may differ in the last few bits. Scientific/financial applications need to define tolerance and reproducibility requirements before replacing scalar algorithms with vector reductions.

## 11. A mask is neither a Java branch nor a thread

A mask controls lanes within a vector operation. It does not spawn new threads, schedule tasks, or replace `ExecutorService`, virtual threads, or parallel streams.

Comparison:

| Mechanism | Unit of parallelism | Example |
|---|---|---|
| Vector API / SIMD | Multiple lanes in one vector instruction | Adding 8 pairs of `int` at once |
| Java threads | Independent execution threads | Handling multiple requests concurrently |
| Parallel stream | Splits a pipeline into parallel tasks | `parallelStream()` |
| Mask | Selects lanes participating in a vector operation | Updating only lanes with positive values |

Thread-level parallelism and SIMD can be combined, for example having each worker process a slice of an array using the Vector API. However, oversubscription, memory contention, and poor partitioning must be avoided. Start with a simple single-layer vectorization and benchmark before combining with multiple threads.

## 12. Performance and limitations to understand

The Vector API is designed so the JIT compiler can compile vector operations into optimal SIMD instructions on supported platforms. When the runtime cannot emit vector instructions for an operation/shape, the API provides default scalar fallbacks to preserve correctness.

Therefore:

- Code using the Vector API is not guaranteed to be faster than scalar on every CPU.
- A larger shape is not always faster; it may not be directly supported or may incur conversion overhead.
- For small datasets, method call overhead, bounds checks, or data preparation may outweigh SIMD benefits.
- If a workload is bound by memory bandwidth, increasing operations per instruction may not yield proportional throughput gains.
- Some floating-point or cross-lane operations may lack optimal hardware mappings.
- JIT requires warm-up and profiling; do not evaluate based only on the first run.

### Coding guidelines

1. Start with `SPECIES_PREFERRED`.
2. Store species in `static final` fields.
3. Keep computations within the same species when possible.
4. Use `loopBound()` or masks for tails.
5. Minimize temporary array creation inside vector loops.
6. Keep data contiguous and access sequentially when possible.
7. Do not use identity comparison `==` for vector/mask/species; these are value-based classes—use `equals()` when value comparison is needed.
8. Keep a scalar implementation for result verification and fallback.
9. Benchmark on target JDK, CPU, and data sizes.

## 13. When should and shouldn't you use the Vector API?

| Scenario | Assessment | Reason |
|---|---|---|
| Adding/multiplying two large numeric arrays | Good candidate to try | Operations are independent per element |
| Processing pixels or audio samples | Good candidate to try | Data is typically contiguous with uniform operations |
| Block checksums or transforms | Potentially suitable | Can process multiple lanes in one step |
| Loop with dependencies between previous and next elements | Hard to vectorize | One lane's result depends on another lane |
| Complex per-element branching | Needs careful evaluation | Masks can help, but not all branches are efficient |
| Work mostly waiting on database/network | Usually unsuitable | Bottleneck is not CPU computation |
| Very small arrays or single requests | Usually not worth it | Setup cost may exceed benefits |
| Library needing strictly stable Java SE APIs | Needs consideration | Vector API is still an incubating module |

Do not convert every loop in the application to the Vector API. Pick measured CPU hotspots where data and operations have suitable structure.

## 14. Compiling and running the Vector API on JDK 25

The Vector API lives in the `jdk.incubator.vector` module. When running an application on the classpath, this module must be resolved at compile and run time.

~~~bash
javac --add-modules jdk.incubator.vector \
      -d out VectorApiDemo.java

java --add-modules jdk.incubator.vector \
     -cp out VectorApiDemo
~~~

The JDK will emit a warning that the program is using an incubating module. This is expected behavior.

**Do not add `--enable-preview` just because the Vector API is incubating.** `--enable-preview` is for Java preview language/API features; the Vector API is enabled via the `jdk.incubator.vector` module.

### If the application uses named modules

In `module-info.java`:

~~~java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
~~~

Then compile and run the application on the module path according to the project setup. There is no need to also add `requires java.base`; it is always implicitly read.

### Checking JDK and module

~~~bash
java --version
javac --version
java --list-modules | grep jdk.incubator.vector
~~~

Ensure `java` and `javac` belong to the same JDK release. When upgrading from JDK 25 to 26 or 27, recompile and read the release notes/JEP for the corresponding Vector API.

## 15. Benchmarking: comparing scalar and vector fairly

Do not use a single `System.nanoTime()` run to conclude that the Vector API is faster. JIT compilation, warm-up, CPU frequency scaling, cache, memory bandwidth, and GC can all skew measurements.

A meaningful benchmark should:

1. Use the same input data and same expected results.
2. Compare the scalar implementation against the vector implementation.
3. Use JMH or an appropriate JVM benchmark harness.
4. Include warm-up iterations and measurement iterations.
5. Run multiple forks to reduce JVM state bias.
6. Test multiple data sizes: small, medium, and large.
7. Measure throughput/operations per second or time per element.
8. Verify outputs of both implementations match (or fall within tolerance for floating-point).
9. Run on CPUs and JDKs matching the deployment environment.
10. Record CPU model, full JDK version, OS, and selected species.

### Metrics to record

| Info | Example |
|---|---|
| JDK | Vendor, full version, and build |
| CPU | Model, ISA/vector extensions |
| Species | `IntVector.SPECIES_PREFERRED` and `length()` |
| Data size | 1K, 64K, 1M elements |
| Scalar throughput | Operations/s |
| Vector throughput | Operations/s |
| Speedup | Vector throughput / scalar throughput |
| Result | Exact match or allowable error |
| Notes | Warm-up, forks, memory bandwidth, CPU load |

If the scalar loop has already been auto-vectorized by HotSpot, the Vector API might not provide extra advantage. Benchmarks must compare against an optimized scalar implementation with the same semantics, not deliberately poorly written scalar code.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting `--add-modules jdk.incubator.vector` | Compiler/runtime cannot resolve the package | Add the module flag or declare `requires` |
| Confusing incubator with preview | Misusing `--enable-preview` | Use the module flag; preview flag is not needed for Vector API |
| Hard-coding lane count | Wrong behavior on CPUs with different species | Use `SPECIES.length()` |
| Hard-coding unsupported shape | May fall back to scalar or lose performance | Start with `SPECIES_PREFERRED` |
| Not handling the tail | Out-of-bounds read/write or skipped elements | Use `loopBound()` + scalar tail or masked operations |
| Using vectors of different species | Incompatible operation | Use the same species or verify with `check()` |
| Using mask of wrong species | Incompatible lane count/shape | Create masks from the vector's species |
| Assuming masks spawn threads | Misunderstanding parallelism model | Masks only control lanes |
| Comparing vectors with `==` | Compares identity instead of content | Use `equals()` |
| Assuming API always emits SIMD | Unrealistic performance expectations | Inspect JIT/hardware and benchmark |
| Ignoring overflow/reduction order | Numerical result discrepancies | Define data range and semantics |
| Using Vector API in every loop | Complex code with no speedup | Vectorize only measured hotspots |
| Upgrading JDK without checking API | Incompatibilities across incubator releases | Read JEPs/release notes and recompile |

## 17. Practice exercises and checklist

### Exercise A — Adding two arrays

Write two functions to add `int[]`:

- Scalar version using a standard loop.
- Vector version using `IntVector.SPECIES_PREFERRED`, `add()`, and `loopBound()`.

Test with an empty array, a single-element array, an array shorter than the species, and an array whose length is not divisible by the lane count.

### Exercise B — Using masks to select values

Given an array of scores. Use vector comparison to create a mask for elements greater than or equal to 80. Add 5 points to selected lanes and leave the rest unchanged. Verify the result against the scalar implementation.

### Exercise C — Handling the tail with masked load/store

Rewrite two-array addition using `SPECIES.indexInRange(i, length)`. Compare the result and execution time with the `loopBound()` + scalar tail version.

### Exercise D — Counting elements above a threshold

Use `VectorMask.trueCount()` to count lanes greater than a threshold. Handle the tail via scalar code or mask and verify the result.

### Checklist

- [ ] Distinguish SIMD lane parallelism from Java thread parallelism.
- [ ] Understand vector, lane, shape, and species.
- [ ] Use `SPECIES_PREFERRED` instead of assuming a fixed vector width.
- [ ] Understand `VectorMask` and how masks select lanes.
- [ ] Use `loopBound()` or `indexInRange()` to handle the tail.
- [ ] Know that input vectors must share the same species for lane-wise operations.
- [ ] Know that Vector API uses primitive lanes, avoiding per-element boxing.
- [ ] Know that the API has a scalar fallback and does not guarantee speedup.
- [ ] Compile/run properly with the `jdk.incubator.vector` module.
- [ ] Do not confuse an incubator module with a preview feature.
- [ ] Benchmark scalar/vector on the same workload and verify correctness.
- [ ] Check JEPs/release notes when upgrading JDK since the API is still incubating.

## 18. Official documentation

- [JEP 508 — Vector API (Tenth Incubator)](https://openjdk.org/jeps/508): status and changes of the Vector API in JDK 25.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator round in JDK 26.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): incubator round in JDK 27.
- [Java SE 25 — Package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): vector model, lane-wise operations, species, mask, and array processing examples.
- [Java SE 25 — VectorSpecies](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): shape, lane count, SPECIES_PREFERRED, loopBound(), and indexInRange().
- [Java SE 25 — VectorMask](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html): mask operations, lane selection, and reduction over masks.
- [Java SE 25 — IntVector](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html): vector operations for int lanes.
- [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): confirms the Vector API continues at Eleventh Incubator.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms the Vector API continues at Twelfth Incubator.
- [Java SE 27 — Vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): reference for the vector and species model in newer JDKs.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmark tool for measuring scalar and vector implementations.

> **Takeaway:** A vector is a sequence of lanes of the same primitive type; species determines lane type and shape; a mask selects lanes participating in computation. Use SPECIES_PREFERRED and handle the tail with loopBound() or indexInRange(). The Vector API remains an incubating module in JDK 27, so verify compatibility when upgrading JDKs and measure performance on real workloads.
