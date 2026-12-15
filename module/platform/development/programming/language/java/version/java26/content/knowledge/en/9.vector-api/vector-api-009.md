# Reductions, Type Conversions, and Floating-Point Rounding Error

> **Updated as of: 27-11-2026.** The Vector API in JDK 27 remains the **12th Incubator** under JEP 537, residing in the `jdk.incubator.vector` module. This practice lesson uses the current Java 27 API to reduce multiple lanes into a single value, convert lane types, and manage floating-point rounding error. This is an incubator API, not yet a stable Java SE API.

## 1. Objectives

A vector has multiple lanes. Lane-wise operations process each corresponding lane independently, whereas a **reduction** combines multiple lanes into a single scalar result—for example, the sum, product, minimum, or maximum of the elements in a vector.

In data processing, reductions and conversions frequently appear together:

- Computing the sum or extrema of a block of data.
- Accumulating multiple blocks into an array-wide total.
- Widening `int` to `long` before summing to avoid overflow.
- Converting `int` to `float`, `double` to `float`, or vice versa.
- Comparing vector results against scalar results when floating-point addition order differs.

After this lesson, you can:

- Use `reduceLanes()` and its `VectorMask` overload.
- Understand reduction identity values when no lanes are selected.
- Distinguish integer and floating-point reductions.
- Convert lanes with `convert()`, `convertShape()`, and `castShape()`.
- Understand the `part` parameter when lane width changes.
- Distinguish value conversion from bit reinterpretation.
- Choose an appropriate tolerance for verifying float/double results.
- Avoid overflow, precision loss, and flawed benchmark conclusions.

## 2. API status and usage flags

JDK 27 continues the Vector API in its 12th incubator round under JEP 537. The main types used in this lesson reside in package `jdk.incubator.vector`:

- `IntVector`, `LongVector`
- `FloatVector`, `DoubleVector`
- `VectorSpecies`, `VectorMask`
- `VectorOperators`

Compile and run with JDK 27:

```text
javac --release 27 --add-modules jdk.incubator.vector VectorReductionDemo.java
java --add-modules jdk.incubator.vector VectorReductionDemo
```

The Vector API is an incubator module, so `--add-modules jdk.incubator.vector` is required at compile and runtime. `--enable-preview` is not needed merely to use the Vector API. If the project concurrently uses another preview feature, configure preview separately for that feature.

## 3. Reduction: combining lanes into a single value

### 3.1. reduceLanes

Use `reduceLanes(VectorOperators.Associative)` to combine lanes inside a vector:

```java
float sum = vector.reduceLanes(VectorOperators.ADD);
float product = vector.reduceLanes(VectorOperators.MUL);
float minimum = vector.reduceLanes(VectorOperators.MIN);
float maximum = vector.reduceLanes(VectorOperators.MAX);
```

Common operators:

| Operator | Result |
|---|---|
| `ADD` | Sum of lanes. |
| `MUL` | Product of lanes. |
| `MIN` | Minimum value. |
| `MAX` | Maximum value. |
| `FIRST_NONZERO` | Non-zero value at the lowest lane index; returns zero if none exists per API rules. |
| `AND`, `OR`, `XOR` | Bitwise reductions on corresponding integer vectors. |

Example:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public class ReductionExample {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        float[] values = new float[SPECIES.length()];
        for (int i = 0; i < values.length; i++) {
            values[i] = i + 1.5f;
        }

        FloatVector vector =
                FloatVector.fromArray(SPECIES, values, 0);

        float sum = vector.reduceLanes(VectorOperators.ADD);
        float min = vector.reduceLanes(VectorOperators.MIN);
        float max = vector.reduceLanes(VectorOperators.MAX);

        System.out.println("sum = " + sum);
        System.out.println("min = " + min);
        System.out.println("max = " + max);
    }
}
```

The example above assumes the array has enough elements to fill the chosen species. When processing arrays of arbitrary length, use a full-vector loop with tail handling or masked loads/reductions as shown in the sections below.

### 3.2. Masked reduction

The mask-accepting overload combines only enabled lanes:

```java
float selectedSum = vector.reduceLanes(
        VectorOperators.ADD,
        mask
);
```

The mask must be compatible with the vector's species. If no lanes are selected, the API returns an operator-dependent identity value:

| Operator | Identity when mask selects no lanes |
|---|---:|
| `ADD` | `+0.0f` or `+0.0d` |
| `FIRST_NONZERO` | Positive zero |
| `MUL` | `1.0` |
| `MAX` | `Float.NEGATIVE_INFINITY` or `Double.NEGATIVE_INFINITY` |
| `MIN` | `Float.POSITIVE_INFINITY` or `Double.POSITIVE_INFINITY` |

Therefore, if you need to check whether at least one valid lane existed, do not inspect only the reduction result. For example, a sum of zero could be the sum of multiple valid elements, or a mask selecting no lanes at all. Check `mask.anyTrue()` or the selected element count separately when that distinction matters to business logic.

## 4. Exercise 1 — Summing a float array

An array is typically longer than one vector. You can use masked loads and masked reductions to handle the final block without reading out of bounds.

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public final class FloatArraySum {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    private FloatArraySum() {}

    public static float sum(float[] values) {
        float total = 0.0f;

        for (int i = 0; i < values.length; i += SPECIES.length()) {
            VectorMask<Float> mask =
                    SPECIES.indexInRange(i, values.length);

            FloatVector block =
                    FloatVector.fromArray(SPECIES, values, i, mask);

            float partial = block.reduceLanes(
                    VectorOperators.ADD,
                    mask
            );

            total += partial;
        }

        return total;
    }

    public static void main(String[] args) {
        float[] values = {
                1.25f, 2.5f, 3.75f, 4.0f, 5.5f, 6.0f, 7.25f
        };

        System.out.println(sum(values));
    }
}
```

The loop increments `i` by the lane count. In the final block, `indexInRange(i, values.length)` enables only lanes whose indices are less than the array length. `fromArray(..., mask)` loads only valid lanes, and `reduceLanes(ADD, mask)` sums only enabled lanes.

This illustrates a concise coding style. It does not guarantee bit-for-bit identical results to a sequential scalar loop, because float reduction may choose a different addition order.

### 4.1. Scalar baseline for comparison

```java
static double scalarReference(float[] values) {
    double total = 0.0;

    for (float value : values) {
        total += value;
    }

    return total;
}
```

Using `double` as a baseline typically reduces accumulated error compared to sequential `float` summation. However, it remains a floating-point computation rather than an exact mathematical sum. If an exact reference is needed for a specific data domain, establish an arithmetic model suited to the domain requirements.

## 5. Reduction order and floating-point rounding error

### 5.1. Why is floating-point addition non-associative?

IEEE 754 floating-point numbers have finite precision. After each addition, the result is rounded to a representable value. Therefore, in general:

[
(a+b)+c \ne a+(b+c)
]

Illustrative example:

```java
float a = 1.0e20f;
float b = 1.0f;
float c = -1.0e20f;
float d = 1.0f;

float leftToRight = ((a + b) + c) + d;
float grouped = (a + c) + (b + d);

System.out.println(leftToRight);
System.out.println(grouped);
```

Because of finite `float` precision, `a + b` may round back to `a`. The second grouping cancels `a` and `c` first, then adds the two small values. Both ways can yield different answers.

### 5.2. ADD and MUL in vector reductions

The JDK 27 Javadoc describes `ADD` and `MUL` as associative operators for reductions, yet `float` and `double` addition and multiplication are not strictly associative in floating-point arithmetic. The order of scalar operations combining the lanes is **unspecified** and may vary across runtimes or hardware.

The JVM is permitted to select vector instructions or machine instruction sequences optimized for the platform. If no suitable vector instruction sequence exists, the default implementation may sum lanes sequentially from start to end. Thus, identical inputs can yield different results across implementations.

Implications:

- Do not rely on bit-for-bit exactness from `reduceLanes(ADD)` or `reduceLanes(MUL)` for `float`/`double`.
- Do not assume results match a fixed-order scalar loop.
- Do not use `==` to compare two independent floating-point results when rounding error can occur.
- If business rules require bit-for-bit reproducible results, design a fixed summation order and control the algorithm; order-unspecified optimized reductions do not fit that requirement.

For `float` or `double` vectors, `reduceLanesToLong()` is also not a way to perform exact integer summation: the reduction still runs in the `float`/`double` lane type before the result is cast to `long`. The Javadoc warns that this operation may lose precision or range; if the desired result is `float`/`double`, prefer `reduceLanes()` returning the lane type.

Reductions such as `MIN` and `MAX` are associative/commutative under the API's contract, though NaN and signed zero require attention per the floating-point rules documented in the Javadoc. When inputs may contain NaN, decide on a NaN-filtering or propagation policy upfront.

### 5.3. Accumulated error with element count

Error tends to grow when:

- Summing many values with vastly different magnitudes.
- Adding a very small value to an already very large running sum.
- Using `float` instead of `double`.
- Using a reduction whose lane-grouping order differs from the baseline.
- Encountering values near representation limits causing overflow or underflow.

One option is using `double` for the baseline or accumulator if the domain permits. This reduces error relative to `float`, without making `double` mathematically exact.

For currency, never use `float`/`double` as exact monetary units. Store amounts in the smallest currency unit using integers (e.g., cents) or use `BigDecimal` with an explicit scale and rounding policy.

## 6. Masked reduction and identity values

Masked reduction is useful when the final block is incomplete or when aggregating only lanes satisfying a condition.

Example summing positive values:

```java
FloatVector vector =
        FloatVector.fromArray(SPECIES, values, offset, boundsMask);

VectorMask<Float> positiveMask =
        vector.compare(VectorOperators.GT, 0.0f)
                .and(boundsMask);

float positiveSum = vector.reduceLanes(
        VectorOperators.ADD,
        positiveMask
);
```

Here:

- `boundsMask` identifies which lanes belong to the array.
- `positiveMask` identifies which lanes hold values greater than zero.
- `and(boundsMask)` prevents the final mask from selecting out-of-range lanes.
- The reduction sums only positive, valid lanes.

For `MAX`/`MIN`, the masked reduction identity is negative/positive infinity respectively. This ensures a block with no valid lanes does not affect the combined result when aggregating with `MAX`/`MIN`. For `ADD`, an empty block contributes zero; for `MUL`, an empty block contributes one.

## 7. Integer reduction and overflow

For integer vectors, `reduceLanes(ADD)` adds in the lane type. `int` or `long` results can overflow according to Java integer rules.

Example:

```java
int[] values = { Integer.MAX_VALUE, 1 };

IntVector vector =
        IntVector.fromArray(IntVector.SPECIES_64, values, 0);

int sum = vector.reduceLanes(VectorOperators.ADD);
System.out.println(sum); // int overflow
```

An easy-to-miss detail: `reduceLanesToLong(ADD)` does not automatically widen each `int` lane prior to summing. For an `int` element-type vector, this method reduces in the vector's lane type (`int`) and only then casts the result to `long`. If the `int` sum already overflowed, casting afterward cannot recover the original value.

### 7.1. Widening int to long before reduction

To avoid `int` overflow, convert lanes to `long` before summing. When lane width doubles from 32 to 64 bits while keeping the vector shape fixed, the output lane count is halved. The `part` parameter selects which portion of the result to retrieve.

The following example processes both halves of each `IntVector`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.LongVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public final class ExactIntArraySum {
    private static final VectorSpecies<Integer> INT_SPECIES =
            IntVector.SPECIES_PREFERRED;

    private ExactIntArraySum() {}

    public static long sum(int[] values) {
        long total = 0L;
        int i = 0;
        int upper = INT_SPECIES.loopBound(values.length);

        for (; i < upper; i += INT_SPECIES.length()) {
            IntVector ints =
                    IntVector.fromArray(INT_SPECIES, values, i);

            // I2L widens int to long; shape remains unchanged.
            LongVector low = (LongVector)
                    ints.convert(VectorOperators.I2L, 0);

            LongVector high = (LongVector)
                    ints.convert(VectorOperators.I2L, 1);

            total += low.reduceLanes(VectorOperators.ADD);
            total += high.reduceLanes(VectorOperators.ADD);
        }

        // Accumulate tail directly into long.
        for (; i < values.length; i++) {
            total += values[i];
        }

        return total;
    }
}
```

With the `I2L` conversion, the `int` input has twice as many lanes as a `long` output of the same vector shape. `part=0` retrieves the first half of the converted lanes, and `part=1` retrieves the remaining half. Summing both reductions covers all original `int` values.

Summary:

- `IntVector.reduceLanes(ADD)`: can overflow within the `int` range.
- `IntVector.reduceLanesToLong(ADD)`: still reduces in `int` first, then casts to `long`.
- Convert with `I2L` first, then `LongVector.reduceLanes(ADD)`: accumulates blocks in the `long` domain.
- The array-wide sum can still overflow `long` if inputs exceed `long` range; apply domain bounds or another numeric type if necessary.

## 8. Converting lane types with convert

### 8.1. Value conversion vs. reinterpretation

`convert()` transforms **numeric values** according to a conversion operator. For instance, `I2F` converts an `int` value to a roughly equivalent `float` value following Java cast rules.

```java
IntVector ints = IntVector.fromArray(
        IntVector.SPECIES_128,
        new int[] { 1, 2, 3, 4 },
        0
);

FloatVector numbers = (FloatVector)
        ints.convert(VectorOperators.I2F, 0);
```

By contrast, `reinterpretAsFloats()` reinterprets the raw bits of an `int` vector as `float` bits without converting numeric values:

```java
IntVector bits = IntVector.broadcast(
        IntVector.SPECIES_128,
        0x3f800000
);

FloatVector one = bits.reinterpretAsFloats();
```

`0x3f800000` is the IEEE 754 bit pattern for `float` 1.0. Thus, reinterpretation returns lanes with value `1.0`, whereas numeric conversion from integer `1,065,353,216` to `float` returns numeric value `1,065,353,216.0`.

| API | Meaning |
|---|---|
| `convert(VectorOperators.I2F, part)` | Converts `int` values to `float`. |
| `convert(VectorOperators.D2F, part)` | Converts `double` values to `float`; may lose precision/range. |
| `convertShape(conversion, species, part)` | Converts values and may change vector shape. |
| `castShape(species, part)` | Convenience method using Java cast rules when changing lane type/shape. |
| `reinterpretAsFloats()`, `reinterpretAsInts()` | Preserves bit patterns, changing only lane interpretation. |

Do not substitute `reinterpretAs...` for `convert` when the goal is arithmetic type conversion.

### 8.2. Widening conversion

Several widening conversions:

| Conversion | Result |
|---|---|
| `I2L` | `int` → `long` |
| `I2D` | `int` → `double` |
| `F2D` | `float` → `double` |
| `S2I` | `short` → `int` |
| `B2I` | `byte` → `int` |

Widening is not always lossless for every pair of types. For example:

- `int → long` preserves every `int` value.
- `float → double` preserves every representable `float` value exactly.
- `int → float` can lose precision when absolute magnitude exceeds the range where `float` represents all consecutive integers.
- `long → double` can lose precision for integers larger than approximately (2^{53}).

For instance, `16_777_217` cannot be represented exactly in `float`; converting it to `float` may yield `16_777_216`. By contrast, every `int` converts cleanly to `long`.

### 8.3. Narrowing conversion

Several narrowing conversions:

| Conversion | Consequence |
|---|---|
| `D2F` | `double` → `float`; may lose precision and range. |
| `F2I` | `float` → `int`; truncates fractional part toward zero; `NaN` becomes 0 and out-of-range values saturate to `Integer.MIN_VALUE` or `Integer.MAX_VALUE` per Java cast rules. |
| `D2L` | `double` → `long`; truncates fractional part and may lose range/precision. |
| `I2S`, `I2B` | `int` → `short`/`byte`; retains low-order bits per narrowing integer cast rules. |

For example, a `double` larger than `Float.MAX_VALUE` becomes infinity when converted to `float`. Very small values may round to zero or subnormals. Never assume narrowing always yields a finite value.

## 9. The part parameter when lane width changes

Conversion operations generally preserve vector shape. If lane width changes, the output lane count may differ from the input; the `part` parameter specifies which slice of the logical result to select or where the logical result is inserted into the output.

### 9.1. Widening lanes: selection

For example, `I2L` turns 32-bit lanes into 64-bit lanes. Within the same vector shape, the output has half as many lanes. The logical result has more lanes than the output, so one part must be selected:

```java
LongVector lower = (LongVector)
        ints.convert(VectorOperators.I2L, 0);

LongVector upper = (LongVector)
        ints.convert(VectorOperators.I2L, 1);
```

These two results hold the first half and second half of the converted values, respectively. Using only `part=0` omits the second half from that result vector.

### 9.2. Narrowing lanes: insertion

For example, `D2F` turns 64-bit lanes into 32-bit lanes. Within the same vector shape, the output has twice as many lanes; the logical result is placed into one portion of the output while remaining lanes are zero-padded.

```java
DoubleVector doubles = DoubleVector.fromArray(
        DoubleVector.SPECIES_128,
        new double[] { 1.25, 2.5 },
        0
);

FloatVector floats = (FloatVector)
        doubles.convert(VectorOperators.D2F, 0);
```

With `part=0`, the `float` values are placed at the beginning of the vector; extra lanes are zero-padded. `part=-1` places the logical result at the end of the output vector. Do not confuse `part` with an array offset; it is a part index for vector conversion.

### 9.3. convertShape and castShape

`convert()` preserves the input vector's shape and is the straightforward choice for shape-invariant conversions. `convertShape()` lets you specify an output species with a different shape. When shapes differ, execution cost can vary and not every platform supports every shape efficiently.

`castShape()` is a convenience method equivalent to `convertShape()` with Java-cast conversion semantics. Use it when you intentionally want to change lane type/shape via cast rules. If you only need to reinterpret bits, use the reinterpretation APIs.

## 10. Tolerance and verifying float/double results

### 10.1. Do not blindly use exact equality

Avoid checking:

```java
if (actual == expected) {
    // exact
}
```

for `float`/`double` reduction results when evaluation order may differ. Use an appropriate tolerance:

[
|actual - expected|
\leq absoluteTolerance + relativeTolerance \times |expected|
]

Example:

```java
static boolean nearlyEqual(
        double actual,
        double expected,
        double absoluteTolerance,
        double relativeTolerance) {

    if (Double.isNaN(actual) || Double.isNaN(expected)) {
        return Double.isNaN(actual) && Double.isNaN(expected);
    }

    if (Double.isInfinite(actual) || Double.isInfinite(expected)) {
        return actual == expected;
    }

    double difference = Math.abs(actual - expected);
    double allowed = absoluteTolerance
            + relativeTolerance * Math.abs(expected);

    return difference <= allowed;
}
```

Choose tolerances based on the data domain, element count, and business accuracy requirements. No single epsilon fits all computations.

### 10.2. NaN, infinity, and signed zero

When verifying floating-point results:

- `NaN` is not equal to itself under `==`; check with `Float.isNaN` or `Double.isNaN`.
- `+Infinity` and `-Infinity` must be handled separately, not fed into ordinary tolerance comparisons.
- `+0.0` and `-0.0` compare equal under `==`, yet have different bit patterns and distinct mathematical behavior in certain operations.
- For `MIN`, `MAX`, and `FIRST_NONZERO`, the Vector API Javadoc specifies signed zero as distinct in certain cases. If signed zero matters to the domain, inspect with `Float.floatToRawIntBits` or `Double.doubleToRawLongBits`.

### 10.3. FMA and rounding differences

The Vector API includes fused multiply-add (FMA): computing (a \times b + c) with extended intermediate precision and rounding only at the final result. This can differ from performing multiplication followed by addition as two separate operations, which rounds after multiplication and again after addition.

When comparing vector code using `fma()` against scalar code using `a * b + c`, results can differ in the last bit. Define numerical accuracy requirements before choosing FMA versus separate operations.

## 11. Comprehensive exercises

Run on JDK 27 with the incubator module enabled:

1. Create a `FloatVector` and compute sum, product, min, and max using `reduceLanes()`.
2. Create a mask selecting positive lanes; use `reduceLanes(ADD, mask)` to compute the positive sum.
3. Test the case where the mask enables no lanes; record the identity values for `ADD`, `MUL`, `MIN`, and `MAX`.
4. Sum a `float` array via vector reduction and compare against a `double` baseline.
5. Use values spanning vastly different magnitudes to observe the impact of summation order.
6. Sum an `int` array containing values near `Integer.MAX_VALUE`; compare `reduceLanesToLong` against `I2L` conversion prior to reduction.
7. Convert `IntVector` to `FloatVector` with `I2F`; try integers larger than (2^{24}) to observe precision loss.
8. Convert `IntVector` to `LongVector` using both `part=0` and `part=1`.
9. Convert `DoubleVector` to `FloatVector` with `D2F`; observe zero-padding and differences from reinterpretation.
10. Compare vector FMA against separate multiply and add; explain the rounding difference.
11. Write a result comparison helper using absolute + relative tolerance; handle `NaN`, infinity, and signed zero separately.

Recording table:

| Test | Results to record | What to explain |
|---|---|---|
| Float ADD reduction | Vector and scalar results | Unspecified summation order. |
| Masked reduction | Mask and identity | An empty mask is not equivalent to data summing to zero. |
| Integer sum | `int` result, `long` result | Whether overflow occurs before or after widening. |
| `I2F` | `int` input and `float` output | `float` has limited precision. |
| `I2L` | Two output parts | Lane width increases, requiring two parts to be selected. |
| `D2F` | `part`, output lanes, zero padding | Lane width decreases, so logical result is inserted into output. |
| Reinterpretation | Bit pattern and displayed values | Not a numeric value conversion. |
| FMA | FMA vs. multiply-add results | Different number of rounding steps. |

## 12. Pre-use checklist

- [ ] Confirmed the Vector API remains incubating in JDK 27.
- [ ] Added `--add-modules jdk.incubator.vector` at compile and runtime.
- [ ] Chosen an appropriate species, typically starting with `SPECIES_PREFERRED`.
- [ ] Selected the right reduction operator and mask.
- [ ] Understood identity values when the mask is empty.
- [ ] Did not assume floating-point `ADD`/`MUL` reductions have a fixed order.
- [ ] Did not use `reduceLanesToLong` as a way to avoid `IntVector` overflow.
- [ ] Widened lanes before reduction when a wider accumulation range is needed.
- [ ] Selected the right conversion operator and understood narrowing loss.
- [ ] Did not confuse `convert()` with `reinterpretAs...`.
- [ ] Selected the proper `part` when lane width changes.
- [ ] Tested `NaN`, infinity, signed zero, and tolerances.
- [ ] Benchmarked and verified correctness on deployment JDKs/CPUs.

## Official references

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
- [JDK 27 Release Notes — Vector API](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Vector API Package Summary — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [Vector API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html)
- [FloatVector — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html)
- [IntVector — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html)
- [LongVector — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/LongVector.html)
- [DoubleVector — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/DoubleVector.html)
- [VectorOperators — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorOperators.html)
- [VectorSpecies — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html)
