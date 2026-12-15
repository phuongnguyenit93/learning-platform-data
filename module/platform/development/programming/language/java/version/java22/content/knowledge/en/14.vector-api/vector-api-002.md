# The SIMD Model, Lanes, Vectors, and Problems Suited to Data-Parallel Processing

## Scope and Version Used

This lesson belongs to the **Vector API** chapter of module **JAVA_VERSION_JAVA22**, focused on learning features available in Java 22 that remain useful in modern Java. The emphasis is on understanding how one operation processes multiple data elements of the same type, interpreting the concepts of lane and vector, and identifying computations worth considering for SIMD.

The Vector API was already present in Java 22 as the incubator module `jdk.incubator.vector`; Java 22 was not the first release to introduce the API. You can cross-check this baseline in the [Java 22 Vector API module](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/module-summary.html).

**The reference baseline for this lesson is November 25, 2026, with examples using JDK 27.** The Vector API remains an incubating feature, in its twelfth incubation in Java 27. Therefore, this lesson uses the model and core APIs documented in the current release while keeping the module's non-finalized status clear. Version information is confirmed in [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

## 1. What Kind of Parallelism Does SIMD Solve?

SIMD stands for **Single Instruction, Multiple Data**: one instruction applies the same kind of operation to multiple data elements. For example, suppose you need to add two numeric arrays element by element:

```java
for (int i = 0; i < a.length; i++) {
    out[i] = a[i] + b[i];
}
```

At the source-code level, the loop describes one addition per element. With a SIMD representation, we group a batch of elements into a vector and perform the addition position by position across the entire batch.

Suppose the batch has four elements:

```text
Position in batch       0       1       2       3

Vector a             [  3  |    7  |    2  |    9  ]
                        +       +       +       +
Vector b             [ 10  |   20  |   30  |   40  ]
                        ↓       ↓       ↓       ↓
Result vector        [ 13  |   27  |   32  |   49  ]
```

These four positions are four **lanes**. All of them perform addition, but each lane operates on the pair of data values at its corresponding position.

A single Java thread can execute SIMD operations on a supporting CPU. A program does not need to create four threads just because there are four lanes. When applied to a long array, that thread still iterates through batches; each batch simply contains more elements than in a scalar description.

The definitions of vector, lane, and lane-wise operations are presented in [Java 27 `Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

### SIMD vs. Splitting Work Across Multiple Threads

These mechanisms address different levels of parallelism:

| Mechanism | Unit split or processed together | Example |
| --- | --- | --- |
| SIMD | Multiple elements of the same type in one vector operation | Simultaneously adding corresponding pairs of numbers. |
| Multiple threads on CPU | Chunks of work scheduled across multiple threads | Splitting a large image into regions for processing. |
| Concurrency for I/O-bound work | Tasks making progress while other tasks wait | Calling multiple services and aggregating responses. |

SIMD can be combined with multiple threads: each thread processes its own slice of data and uses vectors within that slice. However, thread count and lane count are two separate quantities; increasing them does not guarantee performance scales by the product of the two numbers.

The Vector API covered here targets vector operations on the CPU. CPU architectures cited as examples in the documentation include x64 with AVX and AArch64 with NEON; driving computation on a GPU requires a different execution mechanism. See the description of the [jdk.incubator.vector module in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

## 2. Lane, Element Type, Shape, and Species

### 2.1. A Lane Is a Position Holding One Value

A vector has a fixed number of lanes for its species. All lanes within the same vector share the same element type, such as `int` or `float`. For `IntVector`, each lane holds one `int` value.

Lane indices typically run from `0` to `L - 1`, where `L` is the lane count. When loading data from an array at offset `i`, lane `k` receives element `a[i + k]`.

Example with four lanes:

```text
Array a:      ... a[i]   a[i+1]   a[i+2]   a[i+3] ...
                    │       │        │        │
Vector:         lane 0   lane 1   lane 2   lane 3
```

A lane is a data slot in the vector model; it does not have its own lifecycle, scheduler, or call stack like a thread.

### 2.2. Shape Represents Bit Capacity

**Shape** corresponds to the bit width of a vector. Knowing that width and the size of one element allows computing the lane count:

```text
Lane count = Vector size in bits / Element size in bits
```

Illustrative examples for fixed shapes:

| Element type | Bits per element | Lanes in 128 bits | Lanes in 256 bits |
| --- | --- | --- | --- |
| `byte` | 8 | 16 | 32 |
| `short` | 16 | 8 | 16 |
| `int` | 32 | 4 | 8 |
| `long` | 64 | 2 | 4 |
| `float` | 32 | 4 | 8 |
| `double` | 64 | 2 | 4 |

This table shows size arithmetic, not a guarantee that your machine supports every shape or every operation with equal performance. The [`VectorShape`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShape.html) documentation encourages writing code that does not hardcode a specific shape because platform support varies.

### 2.3. Species Combines Element Type and Shape

**Species** specifies the combination of element type and shape, thereby determining the vector's lane count. For example:

```java
private static final VectorSpecies<Integer> SPECIES =
        IntVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` selects the species preferred by the current Java platform for that element type. Standard lane-wise additions require input vectors of the same species so that corresponding lane pairs are well-defined.

Common queries:

| Call | Meaning |
| --- | --- |
| `SPECIES.length()` | Number of lanes. |
| `SPECIES.elementSize()` | Number of bits per element. |
| `SPECIES.vectorBitSize()` | Total bit width of the vector. |
| `SPECIES.loopBound(n)` | Largest multiple of the lane count not exceeding `n`. |
| `SPECIES.indexInRange(i, n)` | Mask marking lanes with valid array indices at offset `i`. |

The contracts of these methods are specified in [Java 27 `VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

The generic type `Integer` in `VectorSpecies<Integer>` describes the element type of the species; the lanes of `IntVector` still hold primitive `int` values. You do not need to convert input arrays to `Integer[]` to use the API.

## 3. The Load, Compute, and Store Model

A basic vector computation typically has three steps:

1. **Load:** load a batch of elements from memory into a vector value.
2. **Compute:** perform one or more vector operations.
3. **Store:** write the resulting lanes back to memory.

Example of adding one batch of elements:

```java
IntVector va = IntVector.fromArray(SPECIES, a, i);
IntVector vb = IntVector.fromArray(SPECIES, b, i);
IntVector sum = va.add(vb);
sum.intoArray(out, i);
```

With `L = SPECIES.length()`, this code corresponds to:

```text
out[i + k] = a[i + k] + b[i + k], for k from 0 to L - 1
```

`IntVector` represents an immutable sequence of values. `va.add(vb)` returns a result vector value; that call does not mutate array `a` or change `va` into the sum. Writing to the array only occurs when calling a store operation such as `intoArray`. See the [`IntVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) documentation.

One API call does not necessarily map one-to-one to a single machine instruction. The JIT and platform decide how it is executed; when an operation cannot be compiled to suitable vector instructions, the API provides a default scalar implementation. Therefore, distinguish the data model in Java code from the actual instruction count or CPU cycles.

## 4. Complete Example: Adding Two Arrays on One Java Thread

Save the following code as `SimdAdditionDemo.java` in a learning environment with JDK 27. The method takes three non-`null` arrays of equal length. The output array is allocated outside the computation.

```java
import java.util.Arrays;
import java.util.Objects;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class SimdAdditionDemo {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static void add(int[] a, int[] b, int[] out) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(out, "out");

        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }

        int n = a.length;
        int bound = SPECIES.loopBound(n);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            IntVector va = IntVector.fromArray(SPECIES, a, i);
            IntVector vb = IntVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(out, i);
        }

        // Handle remaining elements when length is not divisible by lane count.
        for (; i < n; i++) {
            out[i] = a[i] + b[i];
        }
    }

    public static void main(String[] args) {
        int n = 2 * SPECIES.length() + 1;
        int[] a = new int[n];
        int[] b = new int[n];
        int[] out = new int[n];

        Arrays.fill(a, 7);
        Arrays.fill(b, 11);
        add(a, b, out);

        System.out.println("bits=" + SPECIES.vectorBitSize());
        System.out.println("lanes=" + SPECIES.length());
        System.out.println("length=" + n);
        System.out.println("first=" + out[0] + ", last=" + out[n - 1]);
    }
}
```

Compile and run using the tools from the same JDK 27 installation:

```shell
javac --add-modules jdk.incubator.vector SimdAdditionDemo.java
java --add-modules jdk.incubator.vector SimdAdditionDemo
```

`--add-modules` adds the incubator module to the set of resolved modules. This example only uses the Vector API with arrays, so `--enable-preview` is not needed specifically for that API. Incubator and preview are two separate mechanisms; if a program also uses another preview feature, that feature must be configured separately. The module options are described in [`javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [the `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

If the runtime selects a 256-bit species for `int`, an illustrative output is:

```text
bits=256
lanes=8
length=17
first=18, last=18
```

The first three lines may differ across platforms. With the input initialization in this example, every result element equals `18`, regardless of the lane count chosen.

The program calls `add` directly from `main`; it does not spawn additional tasks or threads. Processing multiple lanes occurs inside the vector operations when supported by the runtime and hardware. This is an illustration of the execution model, not a performance benchmark.

## 5. Why Must the Array Tail Be Handled?

For illustration, suppose we have `n = 10` elements and `L = 4` lanes:

```text
Array indices:    0  1  2  3 | 4  5  6  7 | 8  9
Processing unit:  1st vector | 2nd vector | tail
```

`SPECIES.loopBound(10)` returns `8` in this case. The vector loop processes two full-lane batches; the scalar loop processes the remaining two elements.

If you simply incremented `i` by the lane count and loaded a full vector at offset `8`, the program would attempt to read elements that do not exist. Skipping the end would leave missing data in the result. Splitting the loop as shown in the example ensures the following cases all have clear handling:

- Empty array: neither loop runs.
- Array shorter than one vector: the scalar part handles everything.
- Length divisible by lane count: no tail exists.
- Length not divisible: the tail contains fewer than `L` elements.

Do not assume the lane count is always `4`, `8`, `16`, or always a power of two in order to write bit-mask rounding formulas manually. `loopBound` already provides that exact functionality for the species in use.

### Using a Mask for the Final Batch

A mask is a sequence of flags selecting lanes. You can replace the final scalar loop in `add` with a masked vector batch. The following snippet goes right after the full-batch loop and reuses `i`, `n`, `a`, `b`, and `out` from the method:

```java
if (i < n) {
    var mask = SPECIES.indexInRange(i, n);
    IntVector va = IntVector.fromArray(SPECIES, a, i, mask);
    IntVector vb = IntVector.fromArray(SPECIES, b, i, mask);
    va.add(vb).intoArray(out, i, mask);
}
```

With two remaining elements in a four-lane group, the mask looks like:

```text
Lane:           0      1      2      3
Array index:    8      9     10     11
Mask:         true   true  false  false
```

Disabled lanes do not read out-of-bounds positions in a masked load and do not write to them in a masked store. The mask must be applied to the memory access operations themselves; passing a mask only to the addition after performing an unmasked full load does not prevent out-of-bounds access errors.

Lane selection rules are described in [`VectorMask`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html). Both tail-handling approaches and the performance impact of masks are illustrated in the [Vector API package overview](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

There is no rule that using a mask is always faster than a trailing scalar loop. The choice depends on data size, operations, and platform capabilities. For operations other than addition, you also need to consider the meaning of inactive lanes; do not assume the default loaded value is the identity element for every operation or reduction.

## 6. Lane-wise Operations, Reductions, and Moving Between Lanes

### 6.1. Lane-wise: Same Operation, Independent Positions

Lane-wise operations apply the same formula to each position. Typical examples include:

```text
Addition:               out[k] = a[k] + b[k]
Scale by factor:        out[k] = a[k] * scale
Linear transform:       out[k] = a[k] * scale + bias
Comparison:             mask[k] = a[k] > threshold
```

A scalar value such as `scale` can be broadcast, meaning used as the same value across all lanes. Conditional value selection can be expressed with masks and `blend` operations. Operators and operator groups are defined in [`VectorOperators`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

Conceptual example for keeping positive numbers and setting others to `0`:

```text
Data:              [ -3 |  5 | -1 |  8 ]
Condition > 0:     [  F |  T |  F |  T ]
Selected result:   [  0 |  5 |  0 |  8 ]
```

Masks let you express per-lane conditions, but they do not turn each lane into an independent task running a long, divergent control flow. Complex branches with many method calls and side effects are usually hard to turn into efficient sequences of vector operations.

### 6.2. Reduction: Combining Multiple Lanes into One Result

If you want the sum of all elements, the result must combine data across lanes:

```text
Vector:        [ 3 | 7 | 2 | 9 ]
                   sum across
                       ↓
Scalar:               21
```

A reduction needs to combine values, so it has different costs and constraints from adding two vectors element-wise. In a summation algorithm, you can accumulate multiple batches into a vector and reduce to a scalar only at the end, instead of extracting lanes and adding them on every iteration.

For `float` and `double`, changing addition order can alter rounding results. A vector sum does not by default guarantee bit-for-bit identity with a left-to-right scalar loop. The [`FloatVector.reduceLanes`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html) documentation states that the application order of `ADD` and `MUL` in reductions may vary.

### 6.3. Shuffle: Rearranging Positions

Some algorithms need to move data from one lane to another:

```text
Before:  [ 10 | 20 | 30 | 40 ]
After:   [ 30 | 10 | 40 | 20 ]
```

The Vector API provides mechanisms such as `VectorShuffle` to describe source lane selection. These operations are useful for reorganizing data, though the number of steps and cost depend on the hardware. The source-lane selection contract is defined in [`VectorShuffle`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShuffle.html).

An algorithm that shuffles constantly or accesses scattered data may spend more effort moving data than the arithmetic work that SIMD saves.

## 7. Problems Well Suited to SIMD

Favorable candidates typically have uniform-type data, sufficiently large counts, and a formula repeated across many elements. Sequential access to primitive arrays gives the computation a regular structure.

| Problem category | Where SIMD can apply | Considerations |
| --- | --- | --- |
| Signal or numeric sample stream transforms | Multiplying by coefficients, adding offsets, mixing two sample sources | Precision and potential memory-access bottlenecks. |
| Image processing in pixel buffers | Applying formulas across many pixels or channels | Channel layout, value ranges, and type conversions. |
| Computing distances between numeric sequences | Pairwise subtraction and squaring followed by reduction | Reduction overhead and floating-point error. |
| Dot product of numeric vectors | Multiplying element pairs and summing | Addition order and algorithm accuracy requirements. |
| Threshold scanning | Comparing multiple elements and counting matching lanes | Counting differs from building a variable-length output list. |
| Matrix processing kernels | Many multiplications and additions over data blocks | Requires blocking and data reuse, not just line-by-line API translation. |
| Bitwise or integer data transforms | Regular repeated bitwise and arithmetic operations | Signed types, overflow, and CPU-supported operations. |

These are candidates to analyze and measure, not a list of guaranteed speedups. For example, adding two arrays is very regular yet may be memory-bandwidth bound; a more arithmetic-heavy kernel has a better chance of utilizing extra compute capacity.

In image processing, 8-bit channel values are often interpreted in the `0..255` range, whereas Java's `byte` is signed. If an algorithm needs to add and then clamp to a range, you must choose appropriate interpretation, widening, and narrowing types; adding everything directly in `ByteVector` does not automatically provide color-range saturation.

## 8. Cases Requiring Different Algorithms or Less Suited to SIMD

### 8.1. Dependency on the Result Just Computed for the Previous Element

The following loop has a sequential dependency:

```java
for (int i = 1; i < values.length; i++) {
    values[i] = values[i - 1] + input[i];
}
```

`values[i]` needs the newly computed value of `values[i - 1]`. It cannot be replaced by a simple lane-wise vector addition while preserving that dependency.

Some problems like prefix sum have dedicated parallel or vectorized algorithms. Exploiting them requires reorganizing the computation and handling cross-batch dependencies rather than merely changing variable types in the original loop.

### 8.2. Scattered Data and Object-Heavy Structures

A linked list or object graph involves pointer-chasing steps. The next element to read may depend on data just fetched; assembling full-lane batches is therefore harder than iterating over contiguous arrays.

For 2D point data, if a kernel only needs the `x` coordinate, two arrays `float[] x` and `float[] y` may be more convenient for loading consecutive `x` values. However, converting an existing object model into array layouts also carries a cost. Only change the layout when computation and data-reuse gains outweigh that conversion cost.

### 8.3. Small Data Volumes, I/O-Bound Work, or Side Effects

If the input has only a few elements, setup and tail handling may dominate runtime. If a task mostly waits on the network or a database, speeding up a few additions will not noticeably affect total wait time.

A loop that sends emails, writes logs, or executes transactions per element has its own side effects and contracts. The Vector API does not provide a general way to turn those business calls into SIMD lanes. When evaluating, look for pure data kernels inside the processing flow, if any exist.

### 8.4. Filtering or Writing Outputs at Variable Positions

Comparing multiple elements to produce a mask is regular work. Building an array containing only the matching elements from that mask requires an additional data-compaction step and output-position tracking. Thus, a `filter` loop does not always equate to a single vector comparison.

Similarly, multiple lanes trying to update the same output location can create data conflicts. Choosing scatter operations or an alternative algorithm must be based on the specific contract; do not infer from input independence that all writes are independent.

## 9. Data Correctness Still Drives the Design

**Integers still have finite value ranges.** `int` addition in the example does not automatically widen to `long` when the sum overflows `int`. If business requirements demand larger sums, you must design appropriate data types and operations for both the vector and scalar parts.

**Floating-point numbers require an accuracy contract.** Reductions may change evaluation order; using fused multiply-add instead of separate multiply then add may also alter rounding. You need to define what error tolerance the application accepts and how `NaN`, infinities, or signed zero are handled when relevant to the data.

**Array layout and ownership must be clear.** The full example has no offsets, and each position depends only on the two corresponding input positions. If extending to overlapping slices, or if one batch writes into data that a later batch reads, memory dependencies must be re-examined before applying the same computation pattern.

**Lanes and threads are separate responsibilities.** SIMD does not protect an array from concurrent modification by another thread. When combining multiple threads, partition output regions and clearly identify which input data is read-only during computation.

## 10. Evaluate Performance Before Choosing an Implementation

### 10.1. More Lanes Does Not Mean That Many Times Faster

An eight-lane vector can express eight positional operations, yet the total work still includes:

- Loading two input data batches.
- Executing the operation.
- Storing the result batch.
- Loop control and tail handling.
- Type conversions, shuffles, or reductions if required by the algorithm.

With two `int` input arrays and one `int` output array, each output element logically corresponds to two 4-byte reads and one 4-byte write. Actual traffic through caches and RAM also depends on the memory subsystem. When feeding data to the CPU is the primary bottleneck, adding lanes may not yield proportional speedups.

Kernel speedup also differs from end-to-end request speedup. For instance, assume a kernel takes `20%` of initial time, the rest remains unchanged, and the kernel becomes `4` times faster:

```text
New relative time = 0.80 + 0.20 / 4 = 0.85
Overall speedup   = 1 / 0.85 ≈ 1.18x
```

This is an illustrative calculation under the stated assumptions, not a Vector API benchmark result.

### 10.2. Compare Against a Quality Scalar Loop

HotSpot can auto-vectorize some scalar loops. As a result, a regular `for` loop may also be compiled to SIMD. The Vector API lets you express vector computation more directly, but actual effectiveness must be compared against a good scalar implementation on the same runtime. Both approaches are discussed in the Oracle engineers' talk [SIMD Vectors in the HotSpot JVM](https://inside.java/2026/07/02/simd-vectors-hotspot-jvm/).

Choosing `SPECIES_PREFERRED` is a platform-adaptive coding practice, not a replacement for measuring the specific kernel. There is no single percentage speedup that applies across all CPUs, JDKs, data types, and operations.

### 10.3. Measure Computation Under Comparable Conditions

When making optimization decisions, you can use [OpenJDK JMH](https://github.com/openjdk/jmh) to build JVM benchmarks. Conditions to make explicit include:

| Condition | Purpose |
| --- | --- |
| Identical inputs and result contract | Compare the same unit of work. |
| Warmup phase and multiple measurement iterations | Observe behavior after the runtime has had a chance to optimize. |
| Results properly consumed | Avoid measuring work eliminated by the compiler because nothing uses it. |
| Separate setup, console output, and I/O from the kernel when needed | Isolate the actual cost being measured. |
| Multiple realistic data sizes | Observe effects of tails, caches, and memory bandwidth. |
| Record JDK, CPU, configuration, and lane count | Help others understand the scope and limits of the results. |

A single `System.nanoTime()` call around a short sample program is insufficient to draw conclusions about SIMD speed. The examples in this lesson primarily help you observe species, full-lane batches, and tails; implementation decisions should be based on kernels that play a clear role in real processing time.
