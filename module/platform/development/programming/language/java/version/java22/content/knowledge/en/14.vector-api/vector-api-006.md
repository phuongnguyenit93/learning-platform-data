# VectorMask and Handling the Tail When Data Length Is Not Divisible by Lane Count

## 1. Context and Objectives

The Vector API processes data in groups of elements called **lanes**. When the element count is not divisible by the lane count, the final iteration has only partial data left. Reading or writing a full vector anyway can exceed array bounds or overwrite elements outside the intended range.

`VectorMask` lets you select the valid lanes in the final chunk. The goal of this lesson is to build a loop that processes all data while respecting read and write bounds.

In Java 22, the Vector API is in its **seventh incubator**. At the reference point of November 25, 2026, Java 27 still provides the Vector API as the **twelfth incubator**. Do not treat it as a finalized standard API. See the [Java 22 release notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) and [Java 27 release notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

This lesson uses `FloatVector`, `VectorSpecies`, `loopBound`, `indexInRange`, and masked load/store operations present in Java 22 and still applicable in modern Java.

## 2. Why Does a Tail Occur?

Notation:

- `n`: number of elements to process.
- `L`: lane count of the species, obtained via `SPECIES.length()`.
- `bound`: number of elements processable using full vectors.
- `r`: number of remaining elements in the tail.

For `n >= 0`:

```text
bound = n - n % L
r     = n - bound
0 <= r < L
```

Use the API instead of hardcoding a fixed width:

```java
int bound = SPECIES.loopBound(n);
```

Illustrative example with `L = 8`, `n = 19`:

| Start position | Data indices | Handling |
| --- | --- | --- |
| 0 | 0 to 7 | One full vector |
| 8 | 8 to 15 | One full vector |
| 16 | 16 to 18 | Three valid lanes in the final vector |

```text
data: [0 1 2 3 4 5 6 7] [8 9 10 11 12 13 14 15] [16 17 18]
                                                    tail
```

`loopBound(n)` returns the largest multiple of the lane count not exceeding `n`. `indexInRange(offset, limit)` creates a mask based on index bounds, where `limit` is an exclusive upper bound. See [`VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

Lane count depends on the species. For example, a 256-bit `float` vector has eight lanes because each `float` occupies 32 bits. However, do not assume every machine uses eight lanes.

## 3. VectorMask Selects Lanes Without Shortening the Vector

`VectorMask<E>` is an immutable sequence of booleans whose length equals the lane count of the corresponding species. Masks and vectors must be compatible in element type and shape.

For the tail in the example above:

```java
VectorMask<Float> tail = SPECIES.indexInRange(16, 19);
```

Lane-by-lane meaning:

| Lane | Corresponding array index | Mask |
| --- | --- | --- |
| 0 | 16 | true |
| 1 | 17 | true |
| 2 | 18 | true |
| 3 | 19 | false |
| 4 | 20 | false |
| 5 | 21 | false |
| 6 | 22 | false |
| 7 | 23 | false |

```text
lane:      0 1 2 3 4 5 6 7
tail mask: T T T F F F F F
```

The vector still has eight lanes in this illustration. The mask only controls the effect of operations that accept a mask; it does not alter the vector length or array length.

Methods such as `trueCount()`, `anyTrue()`, and `allTrue()` let you inspect a mask. For instance, `tail.trueCount()` is 3 here. See [`VectorMask`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html).

## 4. Masked Loads, Operations, and Masked Stores Have Distinct Semantics

Do not assume that "a false lane is always set to 0" for every operation.

| Operation | When lane is active | When lane is inactive |
| --- | --- | --- |
| `FloatVector.fromArray(species, a, i, mask)` | Reads element `a[i + lane]` | Result lane receives `+0.0f` |
| `va.add(vb, mask)` | Adds corresponding lanes | Keeps `va`'s lane value |
| `result.intoArray(out, i, mask)` | Writes to `out[i + lane]` | Does not write to corresponding element |
| `reduceLanes(op, mask)` | Includes lane in reduction | Excludes lane from reduction |

For masked loads and stores, array bounds checking applies only to active lanes. Inactive lanes do not need to correspond to existing elements in the array. A mask does not waive the requirement that the array must be non-`null`.

These are contracts of individual operations in [`FloatVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html), not an automatic guard applied to every instruction following mask creation.

A key point: **creating a mask does not make an unmasked read safe**. To constrain a memory operation, pass the mask to that exact operation.

## 5. Complete Example: Full Batches and One Masked Tail

The task is pairwise addition:

```text
out[k] = a[k] + b[k]
```

Contract for the example:

- All three arrays are non-`null` and have equal length.
- Every element of both inputs is processed exactly once.
- The tail never reads or writes past the end of the array.

Save the code as `TailMaskDemo.java` to practice:

```java
import java.util.Arrays;
import java.util.Objects;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class TailMaskDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void add(float[] a, float[] b, float[] out) {
        checkLengths(a, b, out);

        int n = a.length;
        int bound = SPECIES.loopBound(n);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.add(vb).intoArray(out, i);
        }

        if (i < n) {
            VectorMask<Float> tail = SPECIES.indexInRange(i, n);
            FloatVector va = FloatVector.fromArray(SPECIES, a, i, tail);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, tail);
            va.add(vb).intoArray(out, i, tail);
        }
    }

    private static void checkLengths(float[] a, float[] b, float[] out) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        Objects.requireNonNull(out, "out");

        if (a.length != b.length || a.length != out.length) {
            throw new IllegalArgumentException(
                    "a, b and out must have equal lengths");
        }
    }

    public static void main(String[] args) {
        int lanes = SPECIES.length();
        int n = 2 * lanes + 1;
        float[] a = new float[n];
        float[] b = new float[n];
        float[] out = new float[n];

        for (int i = 0; i < n; i++) {
            a[i] = i;
            b[i] = 100.0f + i;
        }

        add(a, b, out);

        System.out.printf("lanes=%d, n=%d, tail=%d%n",
                lanes, n, n % lanes);
        System.out.println(Arrays.toString(out));
    }
}
```

`SPECIES_PREFERRED` selects the preferred species of the current Java platform. The code derives both the loop stride and the mask from the same species, avoiding assumptions about eight or sixteen lanes. Lanes and species are described in [`Vector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html).

If the platform selects eight lanes, the sample data has 17 elements and a 1-element tail. Expected output:

```text
lanes=8, n=17, tail=1
[100.0, 102.0, 104.0, 106.0, 108.0, 110.0, 112.0, 114.0, 116.0, 118.0, 120.0, 122.0, 124.0, 126.0, 128.0, 130.0, 132.0]
```

The printed lane count and array length may differ on other machines.

### 5.1. Compiling and Running

Use the JDK toolchain matching the environment you want to practice on, such as JDK 22 or JDK 27:

```shell
javac --add-modules jdk.incubator.vector TailMaskDemo.java
java --add-modules jdk.incubator.vector TailMaskDemo
```

The example uses only the incubating Vector API, so `jdk.incubator.vector` must be added at both compile time and runtime. These operations alone do not require `--enable-preview`. Warnings about using an incubator module are normal.

Compare with the [Java 22 Vector API module](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/module-summary.html), [Java 27 module](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html), and the `--add-modules` option in the [`java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

## 6. Why Does This Loop Neither Miss Elements Nor Go Out of Bounds?

You can verify this using index intervals.

### 6.1. Full-Vector Section

`bound` is a multiple of `L`. Each iteration processes the range:

```text
[i, i + L)
```

The last full iteration begins at `bound - L`, so the highest index read or written is `bound - 1`. Since `bound <= n`, unmasked operations in this section are valid.

After the loop, `i == bound`.

### 6.2. Tail Section

If `i < n`, the remaining element count is `n - i`, which is strictly less than `L`. The mask enables exactly the lanes satisfying:

```text
0 <= i + lane < n
```

Both loads and the store use this mask. Because all three arrays have equal length, an enabled lane has a valid index across all three.

This pattern processes the tail once. There is no need to allocate auxiliary arrays, pad elements, or copy data into temporary buffers.

### 6.3. Cases Without a Tail

- `n == 0`: neither the loop nor the tail block runs.
- `n < L`: there are no full chunks; the entire dataset is handled as the tail.
- `n % L == 0`: the full loop processes everything; `i < n` is false.

The condition for the full-vector loop is `i < bound`, not `i <= bound`.

## 7. Three Ways to Structure the Tail

| Structure | Characteristics | Considerations |
| --- | --- | --- |
| Full vectors then scalar tail | Trailing elements processed one by one | Easy to compare against a scalar loop |
| Full vectors then masked tail | One mask for the incomplete final chunk | Primary pattern in this lesson |
| Masked in every iteration | Each chunk computes a mask against the limit | Uniform code, but may incur extra overhead |

If you choose a scalar tail, keep the full-vector loop and replace the `if` block with:

```java
for (; i < n; i++) {
    out[i] = a[i] + b[i];
}
```

Both scalar tail and masked tail remain valid patterns. You cannot conclude one is always faster across all CPUs, data sizes, and JDKs.

The [Vector API package documentation](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html) illustrates using a mask in every iteration and notes that approach can be suboptimal for large arrays. SIMD instruction emission also depends on runtime and hardware capabilities; an API with vector semantics is not proof of actual whole-algorithm speed.

## 8. Processing a Subrange: Distinguish Array Bounds from Business Bounds

Suppose an array has 100 elements, but only the range `[from, to)` should be modified. If you build the mask using `a.length`, lanes after `to` could still be enabled because they lie within the array.

Avoidance of physical out-of-bounds reads is not enough; writes must also respect the range requested by the caller.

The method below can be added to `TailMaskDemo`, reusing `SPECIES` and `checkLengths`:

```java
public static void addRange(
        float[] a, float[] b, float[] out, int from, int to) {
    checkLengths(a, b, out);
    Objects.checkFromToIndex(from, to, a.length);

    int fullEnd = from + SPECIES.loopBound(to - from);
    int i = from;

    for (; i < fullEnd; i += SPECIES.length()) {
        FloatVector va = FloatVector.fromArray(SPECIES, a, i);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
        va.add(vb).intoArray(out, i);
    }

    if (i < to) {
        VectorMask<Float> tail = SPECIES.indexInRange(i, to);
        FloatVector va = FloatVector.fromArray(SPECIES, a, i, tail);
        FloatVector vb = FloatVector.fromArray(SPECIES, b, i, tail);
        va.add(vb).intoArray(out, i, tail);
    }
}
```

Here:

- `to - from` is the number of elements to process, used to compute full chunks.
- `i` is an absolute index in the array, so the mask uses the absolute upper bound `to`.
- Elements of `out` before `from` and from `to` onward remain untouched.

For example, with `from = 3`, `to = 14`, `L = 8`, the full chunk begins at 3, and the tail chunk begins at 11 and enables only indices 11, 12, and 13.

Do not replace `indexInRange(i, to)` with `indexInRange(i, to - from)` while `i` remains an absolute index. Both arguments to the mask factory must be in the same coordinate space.

## 9. Combining Bounds Masks and Data-Condition Masks

A tail mask answers "does this lane belong to the data range?". A condition mask answers "does this lane's value satisfy the condition?". Those are two different questions.

The condition and reduction snippets below add the import:

```java
import jdk.incubator.vector.VectorOperators;
```

Suppose we are at position `i` within `[0, n)`, and `input` and `out` are long enough. To write only non-negative elements:

```java
VectorMask<Float> inRange = SPECIES.indexInRange(i, n);
FloatVector value = FloatVector.fromArray(SPECIES, input, i, inRange);

VectorMask<Float> nonNegative =
        value.compare(VectorOperators.GE, 0.0f);

VectorMask<Float> selected = inRange.and(nonNegative);
value.intoArray(out, i, selected);
```

The `GE` comparison checks greater than or equal to; comparison operators are defined in [`VectorOperators`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

Because a masked load fills disabled lanes with `+0.0f`, lanes without real data can also pass the "non-negative" condition. Intersecting with `and(inRange)` filters them out before writing.

Using `nonNegative` alone as the store mask could re-enable out-of-range lanes. Likewise, when negating a condition with `not()`, you must still intersect with the bounds mask.

The snippet above leaves destination elements unchanged when the input fails the condition. It does not produce a compacted list or pack selected elements toward the start of the array.

## 10. Reductions: Zero-Filled Lanes Can Still Corrupt Results

For the pairwise addition in the main example, unmasked `va.add(vb)` works after two masked loads because:

- Each lane is computed independently.
- Invalid lanes are not written out thanks to the masked store.
- No operation mixes invalid lanes into valid lanes.

Do not apply that reasoning mechanically to reductions or cross-lane operations.

### 10.1. Example: Finding the Minimum of a Tail

Suppose an eight-lane vector is loaded from three positive values:

```text
real data:    [5, 7, 9]
masked load:  [5, 7, 9, 0, 0, 0, 0, 0]
valid mask:   [T, T, T, F, F, F, F, F]
```

If you reduce all lanes with `MIN`, the zero-padded lanes make the result 0, whereas the true minimum of the real data is 5.

In the tail chunk, use a masked reduction:

```java
VectorMask<Float> tail = SPECIES.indexInRange(i, n);
FloatVector value = FloatVector.fromArray(SPECIES, input, i, tail);

float tailMinimum = value.reduceLanes(VectorOperators.MIN, tail);
```

This snippet computes only the tail chunk's minimum; the caller still needs to combine it with the results of prior chunks according to the algorithm.

See [masked `reduceLanes`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#reduceLanes(jdk.incubator.vector.VectorOperators.Associative,jdk.incubator.vector.VectorMask)).

### 10.2. Do Not Treat 0 as the Identity Value for Every Operation

For ordinary finite values:

| Associative operation | Mathematical identity value | Risk if padding 0s are included |
| --- | --- | --- |
| Addition | 0 | Still need to check floating-point rules of the algorithm |
| Multiplication | 1 | Can turn the product into 0 |
| Min | Positive infinity | Can falsely lower the min of positive data |
| Max | Negative infinity | Can falsely raise the max of negative data |

Using the masked reduction overload explicitly states which lanes are evaluated. When a mask has no active lanes, the API returns the identity value for the reduction operator; the caller still needs to define the business meaning of an empty input.

When adding or multiplying floating-point numbers via reduction, evaluation order can differ from a scalar loop. Appropriate error tolerances and rules for `NaN`, infinities, and signed zero are required; see the reduction section of `FloatVector`.

### 10.3. Operations with Their Own Validity Preconditions

For instance, when switching to `IntVector` division, lanes filled with 0 by a masked load can cause an error if an unmasked division is later run across the whole vector.

Choose masked division to exclude invalid lanes from the operation while still handling real zero denominators according to the application contract. See [`IntVector.div`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html).

A mask on the store cannot repair an error already triggered in an earlier computation.

## 11. Common Pitfalls

| Wrong or incomplete pattern | Consequence | Proper organization |
| --- | --- | --- |
| Running full load whenever `i < n` without checking remaining lanes | Out-of-bounds read on the last chunk | Bound full section with `loopBound` or use masked loads |
| Masked load with unmasked store | Can write past bounds or outside the target subrange | Pass the bounds mask to the store |
| Masking only the arithmetic operation, leaving load unmasked | Read error happens before computation | Guard every memory operation |
| Using `i <= bound` for the full-vector loop | Adds an invalid iteration | Use `i < bound` |
| Hardcoding stride as 8 | Breaks correctness on other species | Take stride from `SPECIES.length()` |
| Creating mask from one input's length when another array is shorter | Active lanes invalid for the other array | Enforce length contract or establish an explicit shared range |
| Using array length as bound when processing a subrange | Modifies data outside caller-requested bounds | Use the subrange's logical bound |
| Using only the condition mask after a masked load | May select padded zero lanes | Combine condition mask with bounds mask |
| Reducing all lanes after a masked load | Padded values enter the result | Use masked reduction or design proper identity values |

Do not take `Math.min` of array lengths just to avoid exceptions if the contract requires the three arrays to have equal length. That can silently mask missing input data or dropped results.

## 12. Edge Cases to Verify When Applying

With `L = SPECIES.length()`, these lengths exercise both processing paths:

| Length | What to check |
| --- | --- |
| 0 | No data accesses |
| 1 | Very short input handling |
| `L - 1` if positive | Entire input is a tail |
| `L` | One full chunk, no tail |
| `L + 1` | One full chunk and one tail lane |
| `2 * L - 1` | Final chunk missing one lane |
| `2 * L` | Multiple full chunks, no tail |
| `2 * L + 3` | Multiple chunks and a remainder matching real species |

For `addRange`, also include empty ranges, non-zero start indices, and end indices before the end of the array. You can pre-fill `out` with a sentinel value and check that elements before `from` and from `to` onward remain unchanged.

Cross-check against a scalar loop with the same contract. For pairwise addition, small integers exactly representable in `float` make expected values easy to verify. For more complex floating-point algorithms, establish comparison criteria tailored to the algorithm.

When reading tail-handling code, trace each lane's path: which indices exist, which instructions actually receive a mask, what values fill disabled lanes, and whether those values can enter the final result.
