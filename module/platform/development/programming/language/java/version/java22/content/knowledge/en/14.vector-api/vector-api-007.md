# Arithmetic Operations, Comparisons, Element Selection, and Combining Masks

## 1. Scope and Version Used

Within the **Vector API** chapter of module `JAVA_VERSION_JAVA22`, this lesson focuses on operations that remain practical when writing SIMD code in modern Java: lane-wise computation, creating conditions via comparisons, combining masks, and selecting output values.

These concepts existed in Java 22's Vector API and continue to appear in current APIs. This lesson references **JDK 27**; at this documentation milestone, the Vector API remains an **incubator**, evolving under JEP 537, not yet a finalized Java SE API. [Java 22 Vector API Javadoc](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html), [Oracle: Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

The Vector API expresses SIMD computation over data lanes. It does not automatically spawn multiple Java tasks to handle elements. Actual speedup depends on hardware, JVM, and generated code. [Javadoc: package jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

## 2. Three Value Categories to Distinguish

| Component | Role in `float` examples |
| --- | --- |
| `FloatVector` | Holds numeric values for computation |
| `VectorMask<Float>` | Holds one boolean condition per lane |
| `VectorSpecies<Float>` | Describes compatible element type and vector shape |

A vector comparison returns a mask; a vector addition returns a numeric vector. You cannot use a mask directly as the `boolean` condition of an `if` statement.

Vectors and masks participating in the same operation must have compatible species. Use the platform's preferred species and obtain the lane count from it:

```java
static final VectorSpecies<Float> SPECIES = FloatVector.SPECIES_PREFERRED;
```

`SPECIES.length()` is the lane count, not the bit count. Do not hardcode loop strides of `4`, `8`, or `16` after selecting `SPECIES_PREFERRED`. [Javadoc: VectorSpecies](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html).

The four-lane tables below are only for illustrating computations; they do not assume the execution machine always uses four lanes.

## 3. Arithmetic Operations Work Lane by Lane

Given two vectors `a` and `b`, basic operations correspond to arithmetic on each pair of elements:

| Vector expression | Value at lane `k` |
| --- | --- |
| `a.add(b)` | `a[k] + b[k]` |
| `a.sub(b)` | `a[k] - b[k]` |
| `a.mul(b)` | `a[k] * b[k]` |
| `a.div(b)` | `a[k] / b[k]` |

Worked example:

| Data or operation | Lane 0 | Lane 1 | Lane 2 | Lane 3 |
| --- | ---: | ---: | ---: | ---: |
| `a` | -2 | 0 | 3 | 8 |
| `b` | 1 | 2 | 4 | 2 |
| `a.add(b)` | -1 | 2 | 7 | 10 |
| `a.sub(b)` | -3 | -2 | -1 | 6 |
| `a.mul(b)` | -2 | 0 | 12 | 16 |
| `a.div(b)` | -2 | 0 | 0.75 | 4 |

`VectorOperators` provides tokens such as `ADD`, `SUB`, `MUL`, and `DIV` for `lanewise` calls. For instance, `a.lanewise(VectorOperators.ADD, b)` expresses lane-wise addition. [Javadoc: VectorOperators](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

### Combining a Vector with a Scalar Value

```java
FloatVector transformed = x.mul(2.0f).add(1.0f);
```

This corresponds to `x[k] * 2.0f + 1.0f` in each lane. Scalar-accepting overloads apply the same value across lanes; you can also construct an explicit constant vector with `FloatVector.broadcast(SPECIES, value)`.

`FloatVector` is immutable. Calling `x.add(y)` does not modify `x`; to use the result, keep the returned value or chain further operations. [Javadoc: FloatVector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html).

## 4. Comparisons Produce One Condition per Lane

```java
VectorMask<Float> nonNegative = x.compare(VectorOperators.GE, 0.0f);
VectorMask<Float> notTooLarge = x.compare(VectorOperators.LE, 10.0f);
```

Common comparison tokens:

| Token | Per-lane condition |
| --- | --- |
| `EQ` | Equal |
| `NE` | Not equal |
| `LT` | Less than |
| `LE` | Less than or equal |
| `GT` | Greater than |
| `GE` | Greater than or equal |

You can compare against a scalar or against another vector. The result is still a mask holding the condition at each corresponding position. [Javadoc: VectorOperators.Comparison](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.Comparison.html), [Javadoc: comparison tokens](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html#GE).

With `x = [-2, 0, 3, 8]`:

```text
x >= 0       → [false, true, true, true]
x <= 10      → [true,  true, true, true]
```

Each lane retains its own decision. To express `0 <= x[k] && x[k] <= 10`, combine the two masks instead of writing a single `if` for the whole vector.

## 5. Combining Masks with Boolean Logic

```java
VectorMask<Float> accepted = nonNegative.and(notTooLarge);
```

Combination operations apply lane by lane:

| Method | Equivalent boolean expression |
| --- | --- |
| `a.and(b)` | `a[k] & b[k]` |
| `a.or(b)` | `a[k] \| b[k]` |
| `a.xor(b)` | `a[k] ^ b[k]` |
| `a.not()` | `!a[k]` |
| `a.andNot(b)` | `a[k] & !b[k]` |

`andNot` is order-sensitive: it excludes from `a` the lanes selected in `b`. These operations return a new mask without mutating the input masks. [Javadoc: VectorMask](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html).

Truth table to clarify the cases:

| A | B | A AND B | A OR B | A XOR B | A AND NOT B |
| --- | --- | --- | --- | --- | --- |
| false | false | false | false | false | false |
| false | true | false | true | true | false |
| true | false | false | true | true | true |
| true | true | true | true | false | false |

Business example: data is accepted when it falls within a range or belongs to an exempted group. Writing separate masks for each condition and then combining them makes the formula easy to verify.

### Summarizing a Mask to a Scalar Value

`anyTrue()` asks whether any lane is selected, `allTrue()` asks whether all lanes are selected, and `trueCount()` counts how many lanes are selected.

```java
int count = accepted.trueCount();
```

`if (accepted.anyTrue())` only chooses a single control-flow branch for the whole code block. It does not automatically restrict subsequent operations to only the `true` lanes; that requires masked operations or `blend`.

## 6. Selecting Values with `blend`: Remember the Direction

Key contract:

```java
FloatVector result = base.blend(replacement, mask);
```

- Mask `false`: takes the lane from `base`.
- Mask `true`: takes the lane from `replacement`.

At each lane, this corresponds to `mask[k] ? replacement[k] : base[k]`. [Javadoc: FloatVector.blend](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html#blend(jdk.incubator.vector.Vector,jdk.incubator.vector.VectorMask)).

With the acceptance condition `0 <= x <= 10`, output is `2*x+1` when accepted and `-1` otherwise:

| Component | Lane 0 | Lane 1 | Lane 2 | Lane 3 |
| --- | ---: | ---: | ---: | ---: |
| `x` | -2 | 0 | 3 | 8 |
| Replacement value `2*x+1` | -3 | 1 | 7 | 17 |
| Base value | -1 | -1 | -1 | -1 |
| `accepted` | false | true | true | true |
| Result | -1 | 1 | 7 | 17 |

```java
FloatVector base = FloatVector.broadcast(SPECIES, -1.0f);
FloatVector candidate = x.mul(2.0f).add(1.0f);
FloatVector result = base.blend(candidate, accepted);
```

Swapping `base` and `candidate` inverts the condition's meaning. `blend` preserves lane positions here; it does not compact selected elements into a shorter array.

Java still evaluates arguments before invoking the method. In `base.blend(makeCandidate(), accepted)`, `makeCandidate()` is still called even if the mask selects no lanes. The mask passed to `blend` does not turn that call into a conditionally evaluated scalar branch. [JLS 27, §15.12.4.2](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.12.4.2).

## 7. What Values Do Unselected Lanes Receive?

There is no single rule that `false` lanes always equal zero:

| Operation | Effect at mask `false` lane |
| --- | --- |
| `x.add(y, mask)` | Retains lane from `x` |
| `x.compare(op, y, mask)` | Resulting mask at that lane is `false` |
| Masked array load | Vector lane is filled with zero |
| Masked array store | Corresponding array position is not written |

These are distinct contracts for masked arithmetic, comparisons, loads, and stores. [Javadoc: masked operations](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html#masking).

For instance, if out-of-range elements must return `-1`, calling `x.mul(2.0f, accepted)` alone is insufficient: excluded lanes retain their original values from `x`. You must explicitly supply the fallback value, such as creating a base vector and blending as in section 6.

## 8. Condition Masks and Array-Bounds Masks

Suppose only three real elements remain, while the vector has four lanes. Create the bounds mask with:

```java
VectorMask<Float> inBounds = SPECIES.indexInRange(i, input.length);
```

The mask selects lane `k` when index `i+k` is valid. [Javadoc: VectorSpecies.indexInRange](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html#indexInRange(int,int)).

Load and store the tail using this mask:

```java
FloatVector x = FloatVector.fromArray(SPECIES, input, i, inBounds);
result.intoArray(output, i, inBounds);
```

Unselected lanes on load receive zero. The store writes only `true` lanes, so out-of-bounds indices are never accessed. [Javadoc: FloatVector load/store](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html).

### Zero in Padded Lanes Can Satisfy a Business Condition

If the condition is `x >= 0`, zero-padded lanes also pass the comparison. Therefore, the mask selecting real matching data should be formed as:

```java
VectorMask<Float> selected = inBounds
        .and(x.compare(VectorOperators.GE, low))
        .and(x.compare(VectorOperators.LE, high));
```

If you need the real elements that did not match:

```java
VectorMask<Float> rejected = inBounds.andNot(selected);
```

Using `selected.not()` alone enables padded lanes as well. This mistake easily surfaces in counting or all-match checks, even when the store step uses a bounds mask.

Another consequence: `selected.allTrue()` can return `false` on the last chunk even if every real element matched the condition. To ask that question, compare `selected.trueCount() == inBounds.trueCount()`, provided `selected` is already constrained by `inBounds`.

## 9. Complete Example: Transforming Selected Data

Requirement at each real element:

```java
output[j] = input[j] >= low && input[j] <= high
        ? input[j] * gain + bias
        : fallback;
```

Also return the count of elements falling within the interval. The example assumes both arrays are non-null and have equal length; `low` and `high` are finite with `low <= high`. Output calculations follow Java `float` arithmetic.

Save as `VectorMaskDemo.java`:

```java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class VectorMaskDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static int transform(float[] input, float[] output,
                         float low, float high,
                         float gain, float bias, float fallback) {
        if (input.length != output.length) {
            throw new IllegalArgumentException("Array lengths must match");
        }
        if (!Float.isFinite(low) || !Float.isFinite(high) || low > high) {
            throw new IllegalArgumentException("Invalid interval");
        }

        FloatVector base = FloatVector.broadcast(SPECIES, fallback);
        int matched = 0;

        for (int i = 0; i < input.length; ) {
            int chunkLength = Math.min(SPECIES.length(), input.length - i);
            VectorMask<Float> inBounds = SPECIES.indexInRange(i, input.length);
            FloatVector x = FloatVector.fromArray(SPECIES, input, i, inBounds);

            VectorMask<Float> selected = inBounds
                    .and(x.compare(VectorOperators.GE, low))
                    .and(x.compare(VectorOperators.LE, high));

            FloatVector candidate = x.mul(gain).add(bias);
            FloatVector result = base.blend(candidate, selected);

            result.intoArray(output, i, inBounds);
            matched += selected.trueCount();
            i += chunkLength;
        }

        return matched;
    }

    public static void main(String[] args) {
        float[] input = {
                -5.0f, 0.0f, 10.0f, 100.0f, 101.0f,
                Float.NaN, Float.POSITIVE_INFINITY,
                Float.NEGATIVE_INFINITY, -0.0f
        };
        float[] output = new float[input.length];

        int matched = transform(input, output,
                0.0f, 100.0f, 2.0f, 1.0f, -1.0f);

        System.out.println(Arrays.toString(output));
        System.out.println("matched=" + matched);
    }
}
```

On JDK 27 with the Vector API module, compile and run:

```powershell
javac --add-modules jdk.incubator.vector -d out VectorMaskDemo.java
java --add-modules jdk.incubator.vector -cp out VectorMaskDemo
```

Because the example uses an incubator module, `jdk.incubator.vector` must be resolved in both steps. `--enable-preview` is not needed specifically for this sample code. [Javadoc: module jdk.incubator.vector](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html), [Oracle: javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), [Oracle: java](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

Expected program output:

```text
[-1.0, 1.0, 21.0, 201.0, -1.0, -1.0, -1.0, -1.0, 1.0]
matched=4
```

Points to read together in the example:

1. `inBounds` guards array indices, including an incomplete final chunk.
2. `selected` intersects array bounds with the two arithmetic conditions.
3. `candidate` computes the formula; `base.blend(...)` determines which value appears in the output.
4. The store uses `inBounds`, so every real element is written, including `fallback` for rejected elements.
5. `selected.trueCount()` counts only real elements satisfying the condition.

If the store used `selected` instead, rejected elements would retain whatever old values were in `output` rather than receiving `fallback`. This bug can stay hidden if initial array contents happen to match the desired fallback.

`chunkLength` advances the index by the number of real elements processed. When the array is empty, the loop does not execute and returns zero.

## 10. Floating Point: NaN, Infinity, and Signed Zero

Floating-point comparisons must preserve Java semantics:

| Value | Consequence to remember |
| --- | --- |
| `NaN` | Ordering comparisons and `EQ` yield `false`; `NE` yields `true` |
| `+Infinity`, `-Infinity` | Ordered relative to finite numbers |
| `+0.0f`, `-0.0f` | Equal in numeric comparisons |

Therefore, do not arbitrarily rewrite `!(x < limit)` into `x >= limit`: the two expressions differ when `x` is NaN. [JLS 27, §15.20.1 and §15.21.1](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.20.1).

In the example, NaN is outside the interval; both infinities are excluded because the bounds are finite. `-0.0f` falls within `[0, 100]`, so it is counted and produces `1.0f`.

When business logic needs explicit checks, you can use:

```java
VectorMask<Float> finite = inBounds.and(x.test(VectorOperators.IS_FINITE));
VectorMask<Float> nan = inBounds.and(x.test(VectorOperators.IS_NAN));
```

These two tokens test finiteness and NaN per lane. [Javadoc: VectorOperators](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html#IS_FINITE).

Masks do not turn `float` arithmetic into infinite-precision real numbers. When changing formulas or error requirements, re-verify against the corresponding scalar result.

## 11. Troubleshooting by Contract

| Common bug | What to fix |
| --- | --- |
| Matching lanes receive the base value | Check argument order in `base.blend(replacement, mask)` |
| Operation called yet original vector unchanged | Capture the return value of immutable operations |
| Count exceeds actual element count | Intersect condition mask with `inBounds` before counting |
| Negating mask selects padded lanes too | Use `inBounds.andNot(selected)` |
| Output retains values from previous run | Check whether store uses the bounds mask or only the condition mask |
| Last chunk exceeds array bounds | Use bounds-masked load and store |
| `anyTrue()` causes all elements to be transformed | Move per-lane decisions to masked operations or `blend` |
| NaN enters an unexpected branch | Keep exact numeric predicates; avoid logic rewrites invalid for NaN |
| Incompatible vector and mask | Use the same species for related operands |

To compare an implementation against a scalar formula, include boundary inputs, empty arrays, lengths shorter than the lane count, lengths not divisible by lane count, all-matching or none-matching inputs, and special floating-point values. With `L = SPECIES.length()`, lengths such as `0`, `1`, `L-1`, `L`, and `L+1` help expose these boundaries.

## 12. Keep Semantics Clear Before Optimizing

The pattern using masks on every iteration presents computation and tail handling uniformly. It is not guaranteed to be the fastest approach for every CPU or array size; the API documentation also notes the overhead of using masks throughout a loop. When optimizing, consider splitting into a full-vector loop and a separate tail, then measure on the target JDK and hardware. [Javadoc: Vector API loop example](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html).

For any conditional expression, identify in order: the value formula, the lane-selection predicate, the value when the predicate is false, and the valid index range. When these four pieces are clear, you can combine arithmetic operations, masks, and `blend` while still explaining every element's result.
