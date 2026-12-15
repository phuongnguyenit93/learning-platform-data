# Loading, Computing, and Storing Data with Integer and Floating-Point Vector Types

## 1. Objectives and Version Used

An array processing pass typically has three steps: reading data, computing, and storing results. The Vector API preserves that structure while operating each time on a group of elements called **lanes**.

Within the **Vector API** chapter of the Java 22 module, this lesson focuses on the manipulation pattern that remains useful in modern Java: **load → compute → store**, picking the right numeric type, and safely handling the end of an array.

The examples use **JDK 27**. In this release, the Vector API remains an incubating API in the `jdk.incubator.vector` module, recorded as **Twelfth Incubator**. When practicing, include this module at both compile time and runtime. See [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

After this lesson, you will be able to:

- Select the vector type corresponding to an integer or floating-point array.
- Load a chunk of data from a primitive array into a vector.
- Perform lane-wise operations and write back the results.
- Use a scalar loop or a mask for trailing elements.
- Preserve arithmetic semantics when replacing scalar code with vector code.

## 2. Selecting Vector Types and Species

### Element Type Determines the Vector Type

| Data in array | Vector class | Bits per lane |
| --- | --- | --- |
| `byte[]` | `ByteVector` | 8 |
| `short[]` | `ShortVector` | 16 |
| `int[]` | `IntVector` | 32 |
| `long[]` | `LongVector` | 64 |
| `float[]` | `FloatVector` | 32 |
| `double[]` | `DoubleVector` | 64 |

These are the specialized classes provided in [package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

For example, processing `int[]` with `IntVector` keeps the lanes in `int`. Choosing `FloatVector` is a decision to use floating-point arithmetic, not merely another way of writing the same data type.

### Species Describes the Vector Format

A `VectorSpecies` specifies the element type and vector shape. The lane count is obtained with `length()`; total bit width is obtained with `vectorBitSize()`. See [`VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

Starter declarations:

```java
private static final VectorSpecies<Integer> INT_SPECIES =
        IntVector.SPECIES_PREFERRED;

private static final VectorSpecies<Float> FLOAT_SPECIES =
        FloatVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` selects the platform's preferred species. Obtain the lane count from the species when writing loops instead of hardcoding that every machine processes eight elements per pass.

At the same 256-bit width, an `int` vector holds eight lanes, whereas a `double` vector holds four lanes. Therefore, when changing element types, also revisit how many elements are processed in each step.

The type arguments `Integer` and `Float` in `VectorSpecies<Integer>` and `VectorSpecies<Float>` are how the API represents types. The arrays being loaded are still `int[]` and `float[]`.

## 3. Reading the Load → Compute → Store Pattern

Suppose you want to add two arrays:

```java
result[i] = a[i] + b[i];
```

If a vector has four lanes, one iteration can be visualized as:

```text
a:       ... |  1 |  2 |  3 |  4 | ...
b:       ... | 10 | 20 | 30 | 40 | ...
                   load matching block
                         ↓
vA:          [ 1,  2,  3,  4]
vB:          [10, 20, 30, 40]
                         ↓ lane-wise addition
vResult:     [11, 22, 33, 44]
                         ↓ write back
result:  ... | 11 | 22 | 33 | 44 | ...
```

Code corresponding to one full-lane chunk:

```java
var va = IntVector.fromArray(INT_SPECIES, a, i);
var vb = IntVector.fromArray(INT_SPECIES, b, i);
var vr = va.add(vb);
vr.intoArray(result, i);
```

`fromArray(species, array, offset)` loads lane `k` from element `array[offset + k]`. `intoArray(array, offset)` writes lane `k` back to that element of the destination array. Offsets in these array operations are measured in **elements**, not bytes. See [`IntVector.fromArray` and `intoArray`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html).

Operations such as `add` produce a result vector value; they do not mutate `va` in place. The destination array is only updated when a store operation like `intoArray` is called. The vector model and lane-wise operations are described in [`Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

This computation expresses the same operation across multiple elements via SIMD. The code itself does not spawn one Java thread per lane.

## 4. Complete Program with int and float

The following program performs two operations:

- Element-wise addition of two `int` arrays.
- Transforming a `float` array using `output[i] = input[i] * scale + bias`.

The integer function uses a scalar tail. The floating-point function uses a masked tail to demonstrate two ways of solving the same problem.

Save as `NumericVectors.java`:

```java
import java.util.Arrays;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class NumericVectors {
    private static final VectorSpecies<Integer> INT_SPECIES =
            IntVector.SPECIES_PREFERRED;

    private static final VectorSpecies<Float> FLOAT_SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void addInts(int[] a, int[] b, int[] output) {
        int n = a.length;

        if (b.length != n || output.length != n) {
            throw new IllegalArgumentException(
                    "Arrays must have the same length");
        }

        int upper = INT_SPECIES.loopBound(n);
        int i = 0;

        for (; i < upper; i += INT_SPECIES.length()) {
            var va = IntVector.fromArray(INT_SPECIES, a, i);
            var vb = IntVector.fromArray(INT_SPECIES, b, i);
            var sum = va.add(vb);

            sum.intoArray(output, i);
        }

        for (; i < n; i++) {
            output[i] = a[i] + b[i];
        }
    }

    static void affineFloats(
            float[] input,
            float scale,
            float bias,
            float[] output) {

        int n = input.length;

        if (output.length != n) {
            throw new IllegalArgumentException(
                    "Both arrays must have the same length");
        }

        var scaleVector = FloatVector.broadcast(FLOAT_SPECIES, scale);
        var biasVector = FloatVector.broadcast(FLOAT_SPECIES, bias);

        int upper = FLOAT_SPECIES.loopBound(n);
        int i = 0;

        for (; i < upper; i += FLOAT_SPECIES.length()) {
            var values = FloatVector.fromArray(FLOAT_SPECIES, input, i);
            var transformed = values.mul(scaleVector).add(biasVector);

            transformed.intoArray(output, i);
        }

        if (i < n) {
            var mask = FLOAT_SPECIES.indexInRange(i, n);
            var values =
                    FloatVector.fromArray(FLOAT_SPECIES, input, i, mask);
            var transformed = values.mul(scaleVector).add(biasVector);

            transformed.intoArray(output, i, mask);
        }
    }

    public static void main(String[] args) {
        int n = 2 * Math.max(
                INT_SPECIES.length(),
                FLOAT_SPECIES.length()) + 3;

        int[] a = new int[n];
        int[] b = new int[n];
        int[] sums = new int[n];

        float[] input = new float[n];
        float[] output = new float[n];

        for (int i = 0; i < n; i++) {
            a[i] = i + 1;
            b[i] = 10 * (i + 1);
            input[i] = i * 0.5f;
        }

        addInts(a, b, sums);
        affineFloats(input, 2.0f, 1.0f, output);

        System.out.println("int lane count: " + INT_SPECIES.length());
        System.out.println("float lane count: " + FLOAT_SPECIES.length());
        System.out.println(Arrays.toString(Arrays.copyOf(sums, 5)));
        System.out.println(Arrays.toString(Arrays.copyOf(output, 5)));
    }
}
```

### Compiling and Running

Use JDK 27 for both tools, from the directory containing the file:

```powershell
javac --add-modules jdk.incubator.vector -encoding UTF-8 NumericVectors.java
if ($LASTEXITCODE -ne 0) {
    throw 'Compilation failed.'
}
java --add-modules jdk.incubator.vector NumericVectors
```

`jdk.incubator.vector` is the module name required during compilation and execution. See the [module description](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

The two lane-count lines depend on the platform. The two data output lines are expected to be:

```text
[11, 22, 33, 44, 55]
[1.0, 2.0, 3.0, 4.0, 5.0]
```

The program prints the first five elements to keep output readable. The array size is computed from the species to generate data spanning multiple vector chunks; a fixed element count is not used as an assumption about hardware width.

### What Is Broadcast Used For?

`FloatVector.broadcast(species, scale)` creates a vector whose every lane carries the same value `scale`. Similarly, `biasVector` holds the same `bias` value across all lanes.

For example, with four lanes:

```text
values:       [0.0, 0.5, 1.0, 1.5]
scaleVector:  [2.0, 2.0, 2.0, 2.0]
biasVector:   [1.0, 1.0, 1.0, 1.0]

values * scaleVector + biasVector
           = [1.0, 2.0, 3.0, 4.0]
```

Constant vectors are prepared before the loop because the coefficients do not change across chunks. Overloads accepting a scalar, such as `values.mul(scale).add(bias)`, also express applying the same coefficient across all lanes.

## 5. Keeping Loads and Stores Within Array Bounds

### Why Is `i < n` Not Enough?

An unmasked load requires enough data for every lane. If an array has ten elements and a vector has four lanes, full chunks begin at `i = 0` and `i = 4`. At `i = 8`, only two elements remain.

```text
Indices:       0 1 2 3 | 4 5 6 7 | 8 9
Vector chunk:  full 4  | full 4  | 2 left
```

Therefore, a loop checking `i < n` while loading all four lanes on the final pass can go out of array bounds.

### `loopBound` Splits the Array into Two Parts

`species.loopBound(n)` returns the largest multiple of the lane count not exceeding `n`. With `n = 10` and four lanes, the result is `8`. See [`VectorSpecies.loopBound`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html#loopBound(int)).

The condition for the main vector loop is:

```java
int upper = INT_SPECIES.loopBound(n);

for (; i < upper; i += INT_SPECIES.length()) {
    // Load, compute, and store one full chunk.
}
```

After the loop, `i` marks the start of the remaining elements. `addInts` processes these elements with a scalar loop.

This partition covers all cases:

| Length `n` | Full vector chunks | Remaining elements |
| --- | --- | --- |
| `0` | None | None |
| `n < L` | None | Entire array |
| `n = L` | One chunk | None |
| `n = L + 1` | One chunk | One element |
| `n = 2L` | Two chunks | None |

`L` is `species.length()` for the vector type in use.

### Length Constraints Are Part of the Method Contract

In `addInts`, checking that all three arrays have the same length makes it explicit that every input element has a corresponding output slot. In `affineFloats`, input and output array lengths must also match.

A mask does not replace enforcing this contract. A mask created from the length of array `a` does not automatically protect a shorter array `b` on lanes that remain enabled.

## 6. Handling the Tail with a Mask

In `affineFloats`, after the full chunks, the following block handles at most one trailing chunk:

```java
if (i < n) {
    var mask = FLOAT_SPECIES.indexInRange(i, n);
    var values =
            FloatVector.fromArray(FLOAT_SPECIES, input, i, mask);
    var transformed = values.mul(scaleVector).add(biasVector);

    transformed.intoArray(output, i, mask);
}
```

`indexInRange(i, n)` enables the lanes whose corresponding indices fall within the array. This mask is used in both the load and the store.

For `FloatVector`'s masked load, disabled lanes are filled with `+0.0f`. For masked store, disabled lanes are not written to the destination array. These rules are described in [`FloatVector.fromArray` and `intoArray`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html).

Suppose `n = 10`, there are four lanes, and `i = 8`:

```text
remaining input:  [4.0, 4.5, out of bounds, out of bounds]
mask:             [true, true, false, false]
after load:       [4.0, 4.5, 0.0, 0.0]
mul 2, add 1:     [9.0, 10.0, 1.0, 1.0]
masked store:     output[8] = 9.0
                  output[9] = 10.0
```

Disabled lanes can still hold non-zero intermediate values after arithmetic operations. They do not become valid array data. Keeping the mask on the store ensures only the two real elements are updated.

### Masking the Computation Does Not Replace Masking Array Access

If an unmasked load runs at a position with only two remaining elements, an out-of-bounds error can happen right at load time. Adding a mask to a subsequent addition does not undo that earlier access.

Conversely, a masked load followed by an unmasked store can still write past the end of the destination array. When handling the tail, trace the entire path of a chunk: load positions, valid lanes, and store positions.

### Masks Can Also Be Used for the `int` Tail

In `addInts`, you can replace just the trailing scalar loop with the snippet below:

```java
if (i < n) {
    var mask = INT_SPECIES.indexInRange(i, n);

    var va = IntVector.fromArray(INT_SPECIES, a, i, mask);
    var vb = IntVector.fromArray(INT_SPECIES, b, i, mask);

    va.add(vb).intoArray(output, i, mask);
}
```

The arrays must still satisfy the length check at the start of the method.

The two tail approaches have different trade-offs:

| Approach | Characteristic |
| --- | --- |
| Scalar tail | Easy to cross-check against the per-element formula |
| Masked tail | Continues expressing processing via vectors and masks |

Performance choice should be measured on the specific workload and platform. A short tail does not by itself prove that using a mask will be faster.

## 7. Applying the Same Pattern to `double` and Other Integer Types

When data requires `double`, change the array type, vector class, and species consistently. Add the import:

```java
import jdk.incubator.vector.DoubleVector;
```

The example below processes exactly one chunk and can be placed in a method of `NumericVectors`:

```java
VectorSpecies<Double> species = DoubleVector.SPECIES_PREFERRED;

double[] input = new double[species.length()];
double[] output = new double[input.length];

Arrays.fill(input, 4.0);

var values = DoubleVector.fromArray(species, input, 0);
var scaled = values.mul(0.5);
scaled.intoArray(output, 0);

System.out.println(Arrays.toString(output));
```

Every output element in this chunk is `2.0`. The array is sized to match the lane count, so this snippet has no tail. For arrays of arbitrary length, reuse the chunk-splitting and tail-handling logic from earlier sections. See [`DoubleVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html).

Comparison table when switching types:

| Component | `int` version | `long` version | `double` version |
| --- | --- | --- | --- |
| Array | `int[]` | `long[]` | `double[]` |
| Vector | `IntVector` | `LongVector` | `DoubleVector` |
| Species | `VectorSpecies<Integer>` | `VectorSpecies<Long>` | `VectorSpecies<Double>` |
| Typical scalar constant | `2` | `2L` | `2.0` |
| Loop step | `int` species | `long` species | `double` species |

For `byte` and `short`, likewise choose the matching types. Verify that the value range and operations of that type satisfy the data requirements.

Converting a vector holding integers into floating-point numbers is a separate conversion operation. Do not treat reinterpreting the same bits under another type as a numeric value conversion. In this lesson, each method loads directly from an array matching the data type to compute on.

## 8. Preserving Arithmetic Semantics

### `int` Addition Can Still Overflow

An `int` lane still has a 32-bit range. Using vectors does not automatically widen addition results to `long`.

Scalar example:

```java
int result = Integer.MAX_VALUE + 1;
// result is Integer.MIN_VALUE
```

Standard `int` addition does not throw on overflow. When vectorizing the corresponding addition, preserve the application's arithmetic requirements. Integer operation rules are described in [JLS 4.2.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.2.2); vector operator specifications are given in [`VectorOperators`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

If business logic requires results beyond the `int` range, design inputs, computations, and outputs with appropriate types. If overflow detection is needed, it must be an explicit part of the algorithm; do not assume `IntVector.add` behaves like `Math.addExact`.

### `mul` Then `add` vs. Fused Multiply-Add Are Two Different Choices

In `affineFloats`, the current operation chain is:

```java
var transformed = values.mul(scaleVector).add(biasVector);
```

The Vector API also provides `fma` to express fused multiply-add:

```java
var transformed = values.fma(scaleVector, biasVector);
```

FMA computes the product plus the addend and rounds once according to the fused operation's contract. Because its rounding differs from separate multiplication and addition, results can differ on precision-sensitive inputs. See [`Math.fma`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html#fma(float,float,float)).

When choosing FMA, the reference scalar tail should use the corresponding formula, such as:

```java
output[i] = Math.fma(input[i], scale, bias);
```

Do not treat the output of one formula as proof that a different formula must always match bit-for-bit.

### Floating-Point Data Needs Appropriate Comparison Criteria

The example uses coefficients `2.0f` and `1.0f` for readability. With real data, clearly specify:

- Whether to use `float` or `double`.
- Whether absolute or relative error tolerance is permitted.
- How `NaN`, infinities, and signed zeros are handled.
- Whether the reference implementation's operation sequence matches the vector version.

This lesson processes elements independently. If extending to multi-lane accumulation, addition order is a separate numerical consideration that must be evaluated on its own.

## 9. Common Pitfalls When Loading, Computing, and Storing

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Compiler cannot find vector package | Incubator module omitted at compile time | Add `--add-modules jdk.incubator.vector` |
| Program fails to load vector classes at runtime | Run step missing the module | Pass the same module option to `java` |
| Out-of-bounds error on the last chunk | Loading or storing all lanes when fewer elements remain | Use `loopBound` and handle the tail |
| End of array retains old values | Only full chunks were processed | Add a scalar tail or masked tail |
| Result still matches initial input | Ignoring the return value of an operation | Store the result vector rather than the input vector |
| Correct only on one machine configuration | Loop step or lane count hardcoded | Obtain lane count from the species |
| Mask incompatible with vector | Mask belongs to a different type or format | Create the mask from the species in use |
| Output array wrong after changing numeric type | Only part of array, vector, species, or formula updated | Switch consistently and re-verify arithmetic |

### Distinguish Immutable Vectors from Mutable Arrays

`values.mul(...)` represents a new result value. `intoArray(...)` mutates the passed array. When designing methods, keep clear which arrays are inputs and which receive results.

Both methods in this lesson can write in place if the output array is the same as one of the input arrays:

```java
addInts(a, b, a);
affineFloats(input, 2.0f, 1.0f, input);
```

This works for the methods as written because each output element only uses inputs at the same index, and the chunk's inputs are loaded before the chunk is written.

Do not generalize that property to algorithms using neighboring elements or overlapping read/write regions with shifted offsets. When introducing such dependencies, re-analyze load and store ordering.

## 10. Practice and Evaluating Effectiveness

### Cross-Checking Against a Scalar Baseline

A simple reference for both formulas is:

```java
for (int i = 0; i < a.length; i++) {
    expectedInts[i] = a[i] + b[i];
}

for (int i = 0; i < input.length; i++) {
    expectedFloats[i] = input[i] * scale + bias;
}
```

`expectedInts` and `expectedFloats` must be allocated with the right lengths beforehand. During practice, run both the reference and vector versions on the same inputs and verify every position.

Sizes to test, where `L` is the lane count for each type:

| Size | Purpose |
| --- | --- |
| `0` | No chunks loaded or stored |
| `1` | Very short input handling |
| `L - 1` | Tail spans the entire array, if `L > 1` |
| `L` | Exactly one full chunk |
| `L + 1` | One chunk and one trailing element |
| `2L + 3` | Multiple chunks and a possible tail |
| Large array with length not divisible by `L` | Verify tail handling across many chunks |

For integers, include values near type bounds. For floating-point numbers, include negative numbers, fractions, and special values as required by the application.

### Extension Exercises

1. Replace the scalar tail in `addInts` with a masked tail, then compare results across the sizes listed above.
2. Write a method for `double[]` computing `output[i] = input[i] * factor`, supporting arbitrary array lengths.
3. Allow `affineFloats` to write into the input array itself and explain why this is valid for the current formula.
4. Create an FMA-based version and specify the matching reference scalar baseline.

### Measuring Performance on Real Workloads

Lane count is not a guaranteed speedup multiplier. Memory read/write overhead, data size, JVM optimization behavior, and CPU instruction sets all affect results. The module documentation notes compilation to SIMD on suitable platforms, such as AVX on x64 and NEON on AArch64. See the [Vector API module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

Once correctness is verified, benchmark the scalar and vector versions using [OpenJDK JMH](https://github.com/openjdk/jmh). Include warmup, keep data generation and logging outside the measured region, and ensure computation results are actually consumed.
