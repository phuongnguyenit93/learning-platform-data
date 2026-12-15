# Reductions, Type Conversions, and Rearranging Lanes per Algorithm Requirements

A vector algorithm often starts with independent lane-wise computations, yet the results do not always stay in the same type and position. Summing requires combining multiple lanes into one value; adding large integers requires widening the type before overflow; processing paired data requires moving related elements into the right positions.

This lesson explains how to combine these three operations according to the algorithm's semantics. The goal is to get the data, numeric types, and index relationships right before evaluating performance gains.

The foundational concepts and APIs from Java 22 remain present in modern Java documentation. API contracts are cross-checked against **JDK 27**; at this point `jdk.incubator.vector` is still an incubator module, not a stable API across all JDK releases. See [Java 22 `IntVector`](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) and [the current Vector API module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html).

## 1. What Do the Three Operations Change?

| Operation | Data example | Output considerations |
| --- | --- | --- |
| Reduction | `[3, 5, 7, 9]` into sum `24` | Reduction operator type, initial/identity value, and evaluation order |
| Numeric conversion | Four `int` values represented as `long` values | Whether values are preserved accurately and how many result parts are needed |
| Lane rearrangement | `[3, 5, 7, 9]` into `[5, 3, 9, 7]` | Which source lane each destination lane reads from |

Adding two vectors lane by lane still produces a vector. A reduction crosses lane boundaries to produce a scalar. A shuffle moves data positions according to an index map. These operation families are distinguished in the [Vector model](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

For example, lanes might represent study minutes, interaction counts, or feature pairs. That representation dictates when to reduce, convert types, or rearrange layout.

## 2. Reduction: From Multiple Lanes to One Result

### Choosing a Reduction Operator with the Right Semantics

For an `IntVector v`, familiar calls are:

```java
int sum = v.reduceLanes(VectorOperators.ADD);
int minimum = v.reduceLanes(VectorOperators.MIN);
int maximum = v.reduceLanes(VectorOperators.MAX);
```

Short snippets in this lesson assume the used types from `jdk.incubator.vector` are imported. The complete example later provides full imports and run commands.

Reduction takes an operator belonging to `VectorOperators.Associative`, not an arbitrary lambda. Sequential subtraction cannot be directly replaced by an additive reduction while preserving meaning. Operator contracts are in [`VectorOperators`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

For integer summation, a useful pattern is accumulating lane-wise across multiple chunks and reducing once at the end:

```text
Chunk 0:     [a0, a1, a2, a3]
Chunk 1:     [a4, a5, a6, a7]
                    ↓ lane-wise add
Accumulator: [a0+a4, a1+a5, a2+a6, a3+a7]
                    ↓ reduction
Sum of elements
```

This structure reduces the number of transitions from vector results to scalars compared to reducing every chunk. It is a design option to benchmark on real algorithms, not a guarantee that every machine runs faster.

### Identity Value Depends on the Reduction Operator

When a mask selects no lanes, reduction returns the operator's identity value. For `IntVector`:

| Operator | Value when no lanes are selected |
| --- | --- |
| `ADD`, `OR`, `XOR` | `0` |
| `MUL` | `1` |
| `MIN` | `Integer.MAX_VALUE` |
| `MAX` | `Integer.MIN_VALUE` |
| `AND` | `-1`, i.e. all bits set to 1 |

These values are specified in [`IntVector.reduceLanes`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html). They do not replace business decisions for empty datasets. For example, a method finding a minimum score might return `OptionalInt.empty()` when no scores exist rather than exposing `Integer.MAX_VALUE` as a real score.

### The Array Tail Needs the Right Reduction Mask

A tail-reading snippet can be written as:

```java
var valid = species.indexInRange(offset, data.length);
var tail = IntVector.fromArray(species, data, offset, valid);
int minimum = tail.reduceLanes(VectorOperators.MIN, valid);
```

Here `species` is `VectorSpecies<Integer>` and `offset` lies between 0 and the array length. Masked loading prevents out-of-bounds elements from becoming real algorithm inputs.

Unloaded lanes take the value 0. If all valid inputs are positive and the mask is omitted on the `MIN` step, those padded zeros can corrupt the result. For addition, 0 happens to be the identity value; do not generalize that to every operator.

## 3. Choose the Accumulation Type Before Overflow Occurs

Suppose you need to add two values of `2_000_000_000`. The mathematical sum is `4_000_000_000`, which exceeds `int` range yet fits in `long`.

The following snippet does not prevent overflow during reduction:

```java
long total = v.reduceLanes(VectorOperators.ADD);
```

An `IntVector` reduction produces an `int` result, and only then does assignment widen the result to `long`. If the `int` already overflowed, widening does not recover the mathematical sum.

The following method name is also easy to misread:

```java
long total = v.reduceLanesToLong(VectorOperators.ADD);
```

The contract of `reduceLanesToLong` is equivalent to reducing in the lane type and then casting the result to `long`. It does not widen individual lanes to `long` prior to adding. See [`Vector.reduceLanesToLong`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

When an exact sum of `int` values is required, widen the data to `long` lanes before adding, and then reduce on `LongVector`. Similarly, for products that may exceed `int`, conversion to `long` must happen before the multiplication that could overflow.

Type choice is part of the algorithm's contract. If `int` arithmetic with Java wrap-around overflow is intentional, that computation may fit; if a wider mathematical sum is required, choose the corresponding accumulation type.

## 4. Type Conversion Must Account for Both Values and Lane Counts

### Same Shape Does Not Mean Same Element Count

A 128-bit shape holds four `int` lanes or two `long` lanes. Converting four `int` values to `long` logically requires 256 bits. A single 128-bit `long` vector holds only half of that result:

```text
128-bit int source:    [10, 20, 30, 40]
Logical long result:   [10L, 20L, 30L, 40L]

convert(I2L, 0):       [10L, 20L]
convert(I2L, 1):       [30L, 40L]
```

An example of this exact conversion:

```java
var ints = IntVector.fromArray(
        IntVector.SPECIES_128, new int[] {10, 20, 30, 40}, 0);

LongVector first = (LongVector) ints.convert(VectorOperators.I2L, 0);
LongVector second = (LongVector) ints.convert(VectorOperators.I2L, 1);
```

`part` selects which portion of the result to take when lane counts differ; it is not an array start index. Using only `part = 0` in this example drops the last two elements if the algorithm needs all of the data.

`convert` preserves the shape and infers the target species from the operator's types. `convertShape` allows specifying a target species; when changing shape, lane-count ratios and part selection must also be recalculated. The contract is in [`Vector.convert` and `convertShape`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

The complete example below uses `convert(I2L, 0)` and `convert(I2L, 1)`. The `long` species of the same shape is obtained via `intSpecies.withLanes(long.class)`, per [`VectorSpecies.withLanes`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

### Converting Numeric Values Differs from Reinterpreting Bits

Given `float` lanes such as `[1.0f, -2.0f, 3.5f, 0.0f]`:

```java
IntVector numbers = (IntVector) floats.convert(VectorOperators.F2I, 0);
IntVector bits = floats.reinterpretAsInts();
```

Here `floats` is a shape-compatible `FloatVector`. `numbers` contains integer values after casting, namely `[1, -2, 3, 0]`. `bits` contains the bit patterns of the `float` values interpreted as `int`; the lane for `1.0f` holds the pattern `0x3f800000`, not the integer 1.

Choose value conversion when the algorithm needs numbers in the new type. Choose reinterpretation when manipulating binary representations, such as bitwise inspection of data. Using reinterpret in place of a numeric cast changes the input's meaning.

### Narrowing Conversions Do Not Apply Business Rounding Rules

The `F2I` operator corresponds to the `(int) floatValue` cast. For finite values in range, the fractional part is truncated toward zero: `3.9f` becomes `3`, `-3.9f` becomes `-3`. `NaN` becomes 0; out-of-range values follow Java's integer narrowing cast rules. See [JLS §5.1.3](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.3).

If an algorithm requires round-to-nearest, throwing on out-of-range values, or clamping within a business interval, implement that policy explicitly. Do not assume all conversions round or check overflow in the same way.

## 5. Floating Point: Changing Addition Order Can Change Results

Floating-point addition is not strictly associative like addition on mathematical real numbers. The two groupings `((a + b) + c)` and `(a + (b + c))` can round differently.

`ADD` or `MUL` reductions on floating-point vectors may pick a reduction order suited to hardware. Do not assume it matches a left-to-right scalar loop or produces identical bits across every execution and platform. See [`FloatVector.reduceLanes`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html).

For example, the three values `1e20f`, `-1e20f`, and `3.0f` can yield different results depending on how additions are grouped. This is a consequence of representation and rounding, not proof that the vector implementation is broken.

Before vectorizing a floating-point summation, determine acceptable error bounds, handling of `NaN` and infinities, and reproducibility requirements. If results must match bit-for-bit with a specific evaluation order, do not switch to an unspecified-order reduction while keeping the same strict comparison expectation.

## 6. Shuffle: Describing Where Each Destination Lane Reads From

Given vector `[10, 20, 30, 40]` and shuffle `[1, 0, 3, 2]`:

```text
Destination lane:    0   1   2   3
Source lane fetched: 1   0   3   2
Result:             20  10  40  30
```

The rule to remember is:

```text
result[destination] = input[sourceIndex[destination]]
```

A shuffle specifies the source index for each destination lane. The same source index can be selected multiple times; it need not be a one-to-one permutation. `VectorShuffle` stores indices, not the data values being processed. See [`VectorShuffle`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShuffle.html).

To swap adjacent lane pairs in the current `int` species:

```java
var swapPairs = VectorShuffle.fromOp(species, lane -> lane ^ 1);
var swapped = vector.rearrange(swapPairs);
```

This maps `0 → 1`, `1 → 0`, `2 → 3`, `3 → 2`. The `int` species in common shapes used by the examples have even lane counts, so this mapping stays within valid bounds. Create fixed shuffles outside the loop and reuse them across chunks of the same species.

A within-chunk reversal shuffle can use `lane -> species.length() - 1 - lane`. Reversing each chunk does not reverse the entire array: an algorithm reversing an entire array must also reverse the order of chunks when storing results.

### Interleaving Two Sources According to Algorithm Layout

Given two vectors `a = [a0, a1, a2, a3]` and `b = [b0, b1, b2, b3]`, `makeZip` can help build an interleaved layout:

```text
Part 0: [a0, b0, a1, b1]
Part 1: [a2, b2, a3, b3]
```

Two parts are needed because the logical result has eight lanes while each output vector holds four lanes. `VectorShuffle.makeZip` and `makeUnzip` describe this organization in the [`VectorShuffle` documentation](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorShuffle.html).

Choose layouts according to the next computation step. For example, two-component pairs may need to be interleaved when stored yet separated during computation. Each layout change has a cost, so do not add shuffles merely to make code look more vectorized.

## 7. Masks Must Track Data Positions After a Shuffle

There are two distinct concerns: safe memory reading and knowing which lanes hold real data after rearrangement.

Suppose a four-lane final chunk has only two valid elements:

```text
Data after masked load:  [4, 8, 0, 0]
Initial valid mask:      [T, T, F, F]

After reversing chunk:   [0, 0, 8, 4]
Corresponding mask:      [F, F, T, T]
```

If you keep the old mask and reduce over the first two lanes, the algorithm selects the zero-padded slots instead of the two real values. When shuffling data that has a semantic mask, recompute destination-lane validity based on the selected source lanes.

The `rearrange(shuffle, mask)` overload uses the mask to select **output lanes** and sets unselected lanes to 0. It does not automatically know which mask marked real data in the original layout. See [`IntVector.rearrange`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html).

When conversion changes lane count, the old mask likewise cannot be applied mechanically to the new species. The complete example below uses a scalar loop for the tail to keep index tracking straightforward.

## 8. Complete Example: Widened Sum and Adjacent Pair Swap

The following program contains two independent algorithms:

- `sumAsLong` widens `int` lanes to `long`, accumulates them, and reduces once at the end.
- `swapAdjacent` swaps adjacent pairs of elements, keeping the last element unchanged if the count is odd.

Both use `SPECIES_PREFERRED` for the full-chunk path and scalar code for the remainder. Arrays are assumed non-`null`.

Save to `VectorLaneOpsDemo.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorShuffle;
import jdk.incubator.vector.VectorSpecies;

public class VectorLaneOpsDemo {
    private static final VectorSpecies<Integer> INTS = IntVector.SPECIES_PREFERRED;
    private static final VectorSpecies<Long> LONGS = INTS.withLanes(long.class);
    private static final VectorShuffle<Integer> SWAP_PAIRS =
            VectorShuffle.fromOp(INTS, lane -> lane ^ 1);

    static long sumAsLong(int[] input) {
        LongVector firstAcc = LongVector.zero(LONGS);
        LongVector secondAcc = LongVector.zero(LONGS);
        int limit = INTS.loopBound(input.length);
        int i = 0;

        for (; i < limit; i += INTS.length()) {
            IntVector values = IntVector.fromArray(INTS, input, i);
            LongVector first = (LongVector) values.convert(VectorOperators.I2L, 0);
            LongVector second = (LongVector) values.convert(VectorOperators.I2L, 1);
            firstAcc = firstAcc.add(first);
            secondAcc = secondAcc.add(second);
        }

        long total = firstAcc.add(secondAcc).reduceLanes(VectorOperators.ADD);
        for (; i < input.length; i++) {
            total += input[i];
        }
        return total;
    }

    static int[] swapAdjacent(int[] input) {
        int[] output = new int[input.length];
        int limit = INTS.loopBound(input.length);
        int i = 0;

        for (; i < limit; i += INTS.length()) {
            IntVector values = IntVector.fromArray(INTS, input, i);
            values.rearrange(SWAP_PAIRS).intoArray(output, i);
        }

        for (; i + 1 < input.length; i += 2) {
            output[i] = input[i + 1];
            output[i + 1] = input[i];
        }
        if (i < input.length) {
            output[i] = input[i];
        }
        return output;
    }

    public static void main(String[] args) {
        int[] input = new int[INTS.length() + 3];
        Arrays.setAll(input, i -> i + 1);
        input[0] = 2_000_000_000;
        input[1] = 2_000_000_000;

        long expectedSum = 0;
        for (int value : input) {
            expectedSum += value;
        }
        System.out.println("sumMatches=" + (sumAsLong(input) == expectedSum));

        int[] swapped = swapAdjacent(input);
        boolean swapMatches = true;
        for (int i = 0; i < input.length; i++) {
            int source = i ^ 1;
            if (source >= input.length) {
                source = i;
            }
            swapMatches &= swapped[i] == input[source];
        }
        System.out.println("swapMatches=" + swapMatches);
    }
}
```

Compile and run on a JDK with the corresponding Vector API module; the example is verified against the JDK 27 API:

```shell
javac --add-modules jdk.incubator.vector VectorLaneOpsDemo.java
java --add-modules jdk.incubator.vector VectorLaneOpsDemo
```

Expected application output, aside from any incubator warning:

```text
sumMatches=true
swapMatches=true
```

Input length is derived from the species so there is always at least one full chunk and a tail, rather than accidentally running only the scalar path on wide-vector machines. Two large values ensure the sum example requires a wider range than `int`.

### Why Doesn't Widening Drop the Second Half?

Each `int` source vector has twice as many lanes as the same-shape `long` species. Two `convert` calls extract the first half and second half respectively. Two accumulator vectors preserve all contributions, and are then added and reduced via [`LongVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/LongVector.html).

For any Java array of `int`s, the sum of all elements fits in `long`; this approach prevents overflow from adding inside `int` lanes. Do not generalize that conclusion to products or sums across multiple datasets that could overflow even `long`.

### Why Does Swapping Pairs Within Each Chunk Stay Correct Across the Whole Array?

The `int` species lane count in this example is even, so chunk boundaries align with pair boundaries. The scalar tail continues from an even index and leaves the final element untouched if needed. If an algorithm uses groups of three or another layout, verify the relationship between group size and chunk boundaries.

The check in `main` demonstrates verification against the scalar definition. It does not measure throughput, conversion cost, or shuffle cost.

## 9. Choosing Operation Order Based on Algorithm Requirements

| Need | Ordering to consider |
| --- | --- |
| Sum of `int`s that may exceed `int` | Widen values → `long` lane addition → reduction |
| Conditional sum | Build validity condition → accumulate/reduce with layout-aligned mask |
| Bit-level inspection of `float` values | Reinterpret representation → bitwise operations |
| Converting floating-point values to integer indices | Define range and rounding policy → conversion |
| Pairwise processing or feature layout change | Define source-to-destination mapping → shuffle → next computation |
| Rearranging an incomplete final chunk | Track valid data after mapping or handle via scalar code |

Do not swap conversion and computation order arbitrarily. For example, "add two `int`s then convert result to `long`" differs from "convert two `int`s to `long` then add" when overflow occurs. Similarly, floating-point conversion and reduction order can alter rounding.

Before optimizing, identify the result type, value range, number of conversion output parts, and meaning of each lane. Once these are clear, choosing `reduceLanes`, `convert`, or `rearrange` becomes a principled algorithmic decision rather than trial-and-error API stitching.

## 10. Cases to Cross-Check When Applying

A real implementation should be verified against its scalar definition using inputs that expose discrepancies:

- Empty arrays, single elements, full chunks, and lengths not divisible by lane count.
- Negative values and sums exceeding `int`, to catch late conversions.
- Inputs with distinct values in the first and second halves, to catch omitted `part` indices.
- Shuffles with asymmetric index maps or repeated indices, to catch inverted source/destination direction.
- Floating-point numbers with wide magnitude differences, along with clear error and special-value policies.

Only after semantic correctness is established should you compare performance on the target JDK and CPU using representative application data. Keep shuffles constant outside loops and avoid unnecessary back-and-forth conversions between types and layouts. Evaluate these choices over the whole algorithm, because an isolated vector operation does not reflect the cost of the entire pipeline.
