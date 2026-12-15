# Floating-Point Result Differences and Error Tolerance Requirements When Vectorizing

## Scope and Version Used

This lesson belongs to the **Vector API** chapter of module **JAVA_VERSION_JAVA22**, focused on learning features present in Java 22 that remain useful in modern Java. The focus is on determining when floating-point results can change after vectorization, how to define acceptable error, and how to preserve the application's arithmetic contract.

The Vector API was already present in Java 22 as the incubator module `jdk.incubator.vector`; this was not the API's first appearance. Context is described in the [Java 22 Vector API module](https://docs.oracle.com/en/java/javase/22/docs/api/jdk.incubator.vector/module-summary.html).

**The reference baseline for this lesson is November 25, 2026. Examples use JDK 27**, where the Vector API remains in incubator status, in its twelfth incubation. The lesson uses operations documented in the current release, without relying on legacy API variants or obsolete JVM options. Version status is confirmed in [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

## 1. Define Correct Results Before Optimizing

A vectorized version may produce results differing from the scalar version in the least-significant bits, or even significantly on data with heavy cancellation. To evaluate properly, first define what the application requires.

| Requirement type | What must be preserved |
| --- | --- |
| Bit-exact match with a specified algorithm | Keep exact intermediate types, rounding mode, associativity order, and special-value rules. |
| Numerical accuracy within a tolerance | Error relative to a reference value must stay within defined bounds. |
| Application output quality | Beyond numerical error, results must satisfy criteria such as decision thresholds or signal quality. |

"Close to legacy code" and "closer to the mathematical value" are two distinct criteria. If scalar code already loses information due to rounding, forcing the vector version to match it bit-for-bit may preserve that error. Conversely, when a contract mandates bit-for-bit compatibility, a result closer to the mathematical value may still violate the contract.

Also distinguish two quantities:

- **Cross-version discrepancy:** difference between the vector result and the scalar result.
- **Error relative to reference:** difference between the computed result and a reference value accurate enough for the problem.

A simple scalar loop is often a readable baseline, yet it does not automatically become an exact mathematical reference.

## 2. Why Is Floating-Point Addition Not Associative?

`float` uses a 32-bit binary format with 24 bits of significand precision; `double` uses a 64-bit format with 53 bits of precision. Not every real number is representable. After operations, results must be rounded to the representable set of that type. Type specifications are defined in the [JLS on floating-point types](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.2.3).

The following example uses inputs exactly representable as `float`:

```java
float a = 16_777_216f; // 2^24
float b = 1f;
float c = -16_777_216f;

System.out.println((a + b) + c); // 0.0
System.out.println(a + (b + c)); // 1.0
```

At `2^24`, the gap to the next larger `float` is `2`. The sum `a + b` falls halfway between two representable values and rounds to `a`, so adding `c` afterward yields `0`.

In the other expression, `b + c` is `-16_777_215`, which is exactly representable. Adding `a` yields `1`.

```text
First grouping:        (16_777_216 + 1) + (-16_777_216)
                               ↓ round
                           16_777_216 + (-16_777_216) = 0

Second grouping:        16_777_216 + (1 + (-16_777_216))
                                          ↓
                       16_777_216 + (-16_777_215) = 1
```

In exact real arithmetic, both equal `1`. In floating-point arithmetic, parenthesization dictates intermediate roundings.

Java does not permit the compiler to arbitrarily apply floating-point associativity to rewrite a scalar expression into one with an observably different result. Rules preserving parenthesization and evaluation order are stated in the [JLS on evaluation order](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.7.3). When rewriting an algorithm to use multiple accumulators or reductions, the new code itself chooses a different grouping of operations.

## 3. Lane-wise Operations and Reductions Have Different Contracts

### 3.1. Lane-wise Operations

In a two-vector addition, each lane performs the addition of its corresponding pair of values. If an algorithm keeps the same data type and the same per-element operation sequence, grouping independent elements into vectors does not by itself alter results.

Example:

```text
Scalar per position:           out[i] = a[i] + b[i]
Vector lane-wise:              result[k] = a[k] + b[k]
```

The `VectorOperators` specification requires lane-wise floating-point operations to adhere to the precision and monotonicity of the corresponding Java operations, unless explicitly documented otherwise. There is no license to round arbitrarily simply because an operation executes via SIMD.

### 3.2. Cross-Lane Reductions

A vector sum must combine multiple lanes into a single value. For `ADD` and `MUL` in floating-point reductions, the association order is **unspecified**. This allows the runtime to choose an implementation suited to the platform.

That contract does not guarantee sequential addition from lane `0` to the last lane. Do not rely on a current JDK or CPU happening to use a particular order. The rule is stated directly in [`VectorOperators`: operations on floating point vectors](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html).

Beyond the final reduction, a lane-wise accumulator loop itself regroups data. With `L` lanes, lane `0` may accumulate elements `0, L, 2L, ...`, while lane `1` accumulates `1, L+1, 2L+1, ...`. That is already a different evaluation order from a single sum variable traversing the array from start to end.

## 4. Complete Example: Scalar Sum Equals 0, Vector Sum Equals 1

This example deliberately places two large opposite-signed numbers into the same lane across two iterations. The value `1` sits in a different lane. All remaining elements are `0`.

Save as `VectorRoundingDemo.java` in a learning environment with JDK 27:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class VectorRoundingDemo {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static float sumScalar(float[] values) {
        float sum = 0f;
        for (float value : values) {
            sum += value;
        }
        return sum;
    }

    static float sumVector(float[] values) {
        FloatVector accumulator = FloatVector.zero(SPECIES);
        int bound = SPECIES.loopBound(values.length);
        int i = 0;

        for (; i < bound; i += SPECIES.length()) {
            FloatVector current = FloatVector.fromArray(SPECIES, values, i);
            accumulator = accumulator.add(current);
        }

        float sum = accumulator.reduceLanes(VectorOperators.ADD);
        for (; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    static double sumWider(float[] values) {
        double sum = 0.0;
        for (float value : values) {
            sum += value;
        }
        return sum;
    }

    public static void main(String[] args) {
        int lanes = SPECIES.length();
        if (lanes < 2) {
            throw new IllegalStateException("Example requires at least two lanes");
        }

        float[] values = new float[2 * lanes + 1];
        values[0] = 0x1.0p24f;
        values[1] = 1f;
        values[lanes] = -0x1.0p24f;

        System.out.println("lanes=" + lanes);
        System.out.println("scalar=" + sumScalar(values));
        System.out.println("vector=" + sumVector(values));
        System.out.println("wider=" + sumWider(values));
    }
}
```

Compile and run using tools from the same JDK 27:

```shell
javac --add-modules jdk.incubator.vector VectorRoundingDemo.java
java --add-modules jdk.incubator.vector VectorRoundingDemo
```

Example output when the species has eight lanes:

```text
lanes=8
scalar=0.0
vector=1.0
wider=1.0
```

Lane count depends on the platform; the data construction adapts to the selected lane count. The `scalar`, `vector`, and `wider` values here are explained by the dataset itself, not benchmark numbers.

In the vector version, the two large numbers cancel in lane `0` to `0`, while lane `1` preserves `1`. The final reduction merely combines one `1` with zeros, so this example does not depend on which reduction tree order is chosen. The tail contains a single `0`.

In the scalar version, `1` was rounded away immediately after the first large number. In this example, accumulating in `double` preserves the exact result `1`. That does not make `double` summation an exact reference for every possible input array.

`SPECIES_PREFERRED`, lane count, and loop bounds are documented in [`VectorSpecies`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html). Module resolution during compile and run is documented in [`javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [the `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html). This array-based Vector API example does not require `--enable-preview`.

## 5. FMA vs. Double Rounding of Multiply Then Add

FMA, or fused multiply-add, computes `a * b + c` as a single operation with an exact intermediate product, rounded once to the result type. Separate multiply then add rounds after the multiplication and rounds again after the addition.

The two approaches can therefore differ even on a single element, before any reduction occurs.

Place the following snippet in a method of the example class where `SPECIES` is defined:

```java
float delta = 0x1.0p-23f;
float a = 1.0f + delta;
float b = 1.0f - delta;

float separate = a * b + (-1.0f);
float fused = Math.fma(a, b, -1.0f);

float vectorSeparate = FloatVector.broadcast(SPECIES, a)
        .mul(b).add(-1.0f).lane(0);
float vectorFused = FloatVector.broadcast(SPECIES, a)
        .fma(b, -1.0f).lane(0);

System.out.println(Float.toHexString(separate));
System.out.println(Float.toHexString(fused));
System.out.println(Float.toHexString(vectorSeparate));
System.out.println(Float.toHexString(vectorFused));
```

Expected output:

```text
0x0.0p0
-0x1.0p-46
0x0.0p0
-0x1.0p-46
```

The exact product of the two inputs is `(1 + 2^-23) * (1 - 2^-23) = 1 - 2^-46`. Separate multiplication rounds the product to `1`, and subtracting `1` produces `0`. FMA retains the `-2^-46` term until the single final rounding.

FMA is closer to the mathematical value in this case, yet switching from separate multiply-add to FMA is still a change in rounding semantics that the contract must allow. Vector FMA methods are described in [`FloatVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html) and [`DoubleVector`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html).

When using FMA in the vector portion of an element-wise kernel, the scalar tail should also use the same semantics if consistency is required:

```java
out[i] = Math.fma(a[i], b[i], c[i]);
```

If the vector section uses `.fma(...)` while the tail uses `a[i] * b[i] + c[i]`, the same input values can undergo two different roundings depending on their position relative to the lane-group boundary.

## 6. Other Sources of Result Differences

### 6.1. Changing Lane Count or Accumulator Count

Changing species, CPU, blocking strategy, or accumulator count changes which numbers are added first. For sums or dot products, this affects intermediate values and cancellation behavior.

Selecting a fixed species fixes only part of the structure. It does not force `reduceLanes(ADD)` to follow an ordering that the specification does not guarantee. Even on the same platform, an observed reduction result should not be treated as an immutable contract across runtime changes.

### 6.2. Timing of `float` to `double` Conversion

These two lines do not have the same precision semantics:

```java
double productAfterRounding = (double) (a * b);
double productInDouble = (double) a * (double) b;
```

Assuming `a` and `b` are `float`: the first line multiplies and rounds in `float` before widening. The second widens the inputs first and multiplies in `double`. Widening afterward does not recover precision already lost.

Widening a finite `float` to `double` preserves the exact stored binary value; narrowing from `double` to `float` can lose precision or overflow range. Conversion rules are defined in the [JLS on primitive conversions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.2).

### 6.3. Math Functions Have Their Own Error Contracts

Functions such as `sin`, `exp`, or `log` have individual accuracy specifications. Valid implementations may differ by a few bits within spec bounds. You cannot apply a blanket rule that every vector math function must match an arbitrary scalar function bit-for-bit.

If the baseline calls a `StrictMath` method, check its exact contract against the vector operator you plan to use. Some `StrictMath` methods mandate results per a specific algorithm, and that requirement does not carry over to a different vector call. See [Java 27 `StrictMath`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/StrictMath.html).

### 6.4. Overflow, Underflow, and Cancellation

Reordering operations can also push an intermediate result out of representable range or make it too small and lose information. Differences are therefore not always bounded to a few trailing ULPs.

Cancellation happens when summing or subtracting large nearly-opposite values leaving a small remainder. Existing errors in the terms can become large relative to that remainder. For such data, a criterion relying solely on relative error of the final sum is often insufficient.

## 7. Choosing an Appropriate Error Metric

### 7.1. Absolute Error

Given reference value `r` and computed result `x`:

```text
absoluteError = |x - r|
```

Absolute error has the same units as the data. It is especially useful when the result is near `0`, where dividing by the reference magnitude easily causes relative error to blow up or become undefined.

An absolute bound should come from the meaning of the output. For example, a signal-processing pipeline should evaluate acceptable noise in signal units rather than picking an arbitrary number of decimal digits.

### 7.2. Relative Error

When `r` is non-zero, a common definition is:

```text
relativeError = |x - r| / |r|
```

It measures deviation relative to the scale of the result. An absolute error of `1` means something very different when outputs are on the scale of `10^9` versus `10^-9`.

If using a symmetric comparison criterion, scale can be taken from both values. This lesson uses the following combined rule for finite values:

```text
|x - r| <= absTol + relTol * max(|x|, |r|)
```

`absTol` has the same units as the output; `relTol` is dimensionless. This is a specific comparison policy. Any system choosing a rule based solely on reference magnitude or `max` of two thresholds should state and apply its policy consistently.

### 7.3. ULP

ULP is the unit tied to the spacing between representable floating-point values at a given scale. It helps express deviation at the representation level rather than a fixed number of decimal places.

For instance, in `float`, `Math.ulp(1.0f)` equals `2^-23`; at `0`, the result is the smallest positive `float`, `Float.MIN_VALUE`. Definitions and edge cases are in [`Math.ulp`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html).

ULP thresholds suit certain operations with local precision contracts. For a long sum with cancellation, requiring results within a small number of ULPs of a baseline may not reflect the problem properly. If counting representation steps between two values, handle signs, zeros, and NaNs separately; do not subtract two signed bit patterns directly.

### 7.4. There Is No Universal Epsilon for All Kernels

Type precision is only one part of the requirement. Acceptable thresholds also depend on:

- Number of operations and reduction structure.
- Input value range and cancellation severity.
- Types used for intermediates, accumulators, and outputs.
- Whether FMA or math functions with separate tolerances are used.
- Error tolerance of downstream processing steps.

Do not widen tolerances merely because a new version failed validation. First diagnose the cause: valid computation reordering, mask bug, dropped tail, wrong conversion, or inherent numerical instability of the algorithm.

## 8. A `float` Comparison Helper with an Explicit Policy

The helper below applies the combined rule from the previous section. It takes two `float` results, computes differences in `double`, and explicitly specifies:

- Reject NaN on either side.
- Accept infinity when both sides have the same sign.
- Treat `+0.0f` and `-0.0f` as equivalent in value.
- Require `absTol` finite and non-negative; `relTol` finite within `[0, 1]`.

This utility can be placed in the example class; tolerances must come from the application's contract:

```java
static boolean closeFloat(
        float expected,
        float actual,
        double absTol,
        double relTol) {
    if (!Double.isFinite(absTol) || absTol < 0.0
            || !Double.isFinite(relTol) || relTol < 0.0 || relTol > 1.0) {
        throw new IllegalArgumentException("Invalid tolerances");
    }

    if (Float.isNaN(expected) || Float.isNaN(actual)) {
        return false;
    }

    // Covers same-sign infinities and signed zeros of different signs.
    if (expected == actual) {
        return true;
    }

    if (!Float.isFinite(expected) || !Float.isFinite(actual)) {
        return false;
    }

    double reference = expected;
    double observed = actual;
    double difference = Math.abs(observed - reference);
    double scale = Math.max(Math.abs(reference), Math.abs(observed));

    return difference <= absTol + relTol * scale;
}
```

The method widens both finite `float` inputs to `double` before subtracting, avoiding subtraction overflow for large opposite-sign `float` values. This choice is tailored to the `float` input range; do not copy it mechanically and switch the parameters to `double` without accounting for subtraction overflow or comparison-threshold overflow.

Checking NaN, finiteness, and bit representations is documented in [`Float`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Float.html) and [`Double`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Double.html).

The rules in this helper are choices of this lesson, not a mandatory standard for every application. If NaN is a valid output for a domain, separate NaN checking from tolerance comparison. If signed zero must be distinguished, inspect the sign of zero before the `expected == actual` branch.

Tolerance-based "closeness" is also not guaranteed to be transitive. Do not use this method as a general `equals` definition for `Map` keys or `Set` elements.

## 9. NaN, Infinity, Signed Zero, and Tails

### 9.1. Special Values Need Explicit Policies

| Value or scenario | Decision needed |
| --- | --- |
| NaN | Whether it is permitted; whether both sides must be NaN or such inputs should be rejected. |
| Infinity | Whether it is a valid output for the input domain; signs must match when comparing. |
| `+0.0` and `-0.0` | Whether they are considered equivalent, especially if results later feed into reciprocals. |
| Subnormal numbers | Whether the algorithm must preserve tiny values and sensitivity near underflow. |
| Intermediate overflow | Whether it turns the result into infinity or NaN even when a different grouping yields a finite value. |

`+0.0f == -0.0f` is `true`, yet `1.0f / +0.0f` and `1.0f / -0.0f` yield opposite-sign infinities. Meanwhile, NaN does not equal itself under `==`. Looking only at an equality check or formatted decimal output can miss what the contract actually requires.

When bit-level matching is required, specify whether NaNs are canonicalized or raw bit patterns are preserved. Floating-point operations do not provide a general guarantee that input NaN payloads are preserved across all computations.

### 9.2. Bounds Masks Do Not Automatically Protect Every Arithmetic Operation

Masked loads typically place `0` into inactive lanes. Those zeros are not always harmless inputs to subsequent steps.

For example, a kernel computing reciprocals in the final chunk may load `0` into out-of-bounds lanes. Computing `1 / 0` in those lanes followed by an unmasked reduction lets infinities from invalid lanes leak into the sum. Or multiplying by infinity in a zero-padded lane can produce NaN.

Propagate the validity mask to operations and reductions whose contracts support lane selection, or use a scalar tail to keep invalid lanes out of the result. Masking only the array store is not enough if a reduction has already consumed out-of-range lanes.

Even when filling `0` does not affect a normal sum, adding `0` still warrants checking if the application has strict signed-zero rules. For products, min, or max, the identity elements differ. Masked reduction contracts and return values when no lanes are selected are described in [`DoubleVector.reduceLanes`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html).

## 10. Constructing an Appropriate Reference Value

### 10.1. Distinguish Stored Inputs from Intended Decimal Numbers

A `float` array contains binary values already rounded on input. If the goal is to measure a kernel's error on that array, the reference must start from those exact stored binary values.

Converting them to short decimal strings and re-evaluating can alter the reference problem: printed strings guarantee round-tripping back to the `float`, yet the decimal number a string represents is not necessarily equal to the exact original binary value.

### 10.2. Exact Reference for Sums of Finite `float`s

For a moderately sized reference dataset, arbitrary-precision decimal arithmetic can compute the exact sum of stored finite binary values. Import `java.math.BigDecimal` for the following method:

```java
static BigDecimal exactSumOfStoredFloats(float[] values) {
    BigDecimal sum = BigDecimal.ZERO;

    for (float value : values) {
        if (!Float.isFinite(value)) {
            throw new IllegalArgumentException("Only finite floats accepted");
        }

        // float -> double preserves the exact stored binary value.
        // This constructor converts that exact double value to decimal.
        BigDecimal exactValue = new BigDecimal((double) value);
        sum = sum.add(exactValue);
    }

    return sum;
}
```

This method specifies no `MathContext`, so additions here are exact. The purpose is generating an offline reference outside the optimized kernel, not placing `BigDecimal` inside a performance-critical SIMD loop.

Here, choosing `new BigDecimal((double) value)` is deliberate: the constructor preserves the exact binary value of the input. `BigDecimal.valueOf(double)` goes through the canonical string representation, which has a different meaning. The two conversions are contrasted in the [`BigDecimal` documentation](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html).

If the output requires a `float` rounded from the exact sum, that is a separate contract from reproducing step-by-step `float` additions. For dot products or multi-stage algorithms, likewise define whether the reference evaluates the exact product of inputs, `float`-rounded products, or a specific FMA sequence.

The `closeFloat` helper takes a reference that is already a `float`. If you need to measure error directly against a high-precision reference, retain that precision during error calculation rather than casting it to `float` prematurely.

## 11. Reducing Error and Maintaining Reproducibility

You can adjust the algorithm to improve accuracy rather than merely loosening comparison thresholds:

| Technique | Potential benefit | Limitations to keep in mind |
| --- | --- | --- |
| Accumulate in a wider type | Reduces information loss in intermediate additions | Does not recover error incurred before widening. |
| Tree or structured block summation | Can reduce certain forms of error accumulation | Changes evaluation order; evaluate per data and contract. |
| Compensated summation algorithms | Tracks part of the rounding loss | Adds overhead and needs dedicated design across lanes. |
| Use FMA when contract permits | Eliminates one rounding in multiply-add | Can differ from legacy separate multiply-then-add results. |
| Normalize or reformulate stably | Mitigates unnecessary overflow, underflow, or cancellation | Requires re-analyzing the formula and input domain. |

The [`DoubleStream.sum`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/DoubleStream.html#sum()) documentation also discusses compensated summation and the impact of addition order. That provides context on algorithmic options; it is not a promise that calling another summation API will match your vector algorithm.

If bit-for-bit reproducibility across environments is required, fully specify operation structure, data types, FMA policy, math functions, and special-value handling. A reduction with unspecified order cannot satisfy this requirement, even with a fixed lane count.

You can maintain a controlled-order path for outputs demanding strict compatibility while using vectors for element-wise stages permitted by the contract. This decision must be evaluated alongside performance and accuracy requirements for each output.

## 12. Document the Error Contract When Deploying a Kernel

A description sufficient for maintainers should state:

1. Input domain: sizes, value ranges, and whether NaN, infinities, and subnormals are permitted.
2. Arithmetic formula: intermediate types, accumulator types, ordering or reordering permission, and FMA policy.
3. Reference: reproducing legacy code or measuring mathematical accuracy of stored inputs.
4. Criterion: bit-exact match, absolute error, relative error, ULP, or specific output quality metric.
5. Scope of guarantee: JDK, CPU, species configurations, and data domains to which the requirement applies.

Datasets that expose a kernel's limits include same-sign values, alternating large and small magnitudes, near-canceling pairs, values near decision thresholds, permitted edge cases, and lengths around lane-group boundaries. Relying solely on moderate random inputs can miss the exact cases sensitive to evaluation order.

| Symptom | Analysis direction |
| --- | --- |
| Results change when lane count changes | Review accumulator grouping, reduction, and tail integration. |
| Only the tail differs from the vector section | Compare FMA, type conversions, and masks across both paths. |
| Huge relative error near 0 | Check cancellation severity and absolute error criteria in output units. |
| Sudden NaN or infinity outputs | Inspect intermediates, out-of-bounds lanes, and operation domains. |
| Vector differs from baseline yet is closer to reference | Clarify whether the contract requires accuracy or baseline compatibility. |
| Printed digits match yet bit-match fails | Inspect bit representations, signed zero, and NaN canonicalization rules. |
| Larger tolerances needed after every code edit | Identify the root cause and re-evaluate the algorithm before relaxing thresholds. |
