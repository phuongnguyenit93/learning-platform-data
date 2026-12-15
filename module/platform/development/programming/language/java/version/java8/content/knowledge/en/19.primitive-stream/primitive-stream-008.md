# NaN, Infinity, Overflow, and Precision Errors in Primitive Streams (Java 8+)

`IntStream`, `LongStream`, and `DoubleStream` are the three **primitive streams** introduced in Java 8 and still supported in current Java. They let you process `int`, `long`, and `double` without boxing every element into `Integer`, `Long`, or `Double`. However, using Streams **does not change Java's arithmetic rules**: integers can overflow, floating-point values can become `NaN` or infinity, and `double` operations suffer representation and rounding errors.

These situations are critical when computing sums, averages, min/max, statistics, type conversions, and processing external system data. Wrong results can still look valid if an application merely calls `sum()` without checking value bounds.

## 1. Distinguishing Arithmetic Issues

| Issue | Example | Common consequence |
|---|---|---|
| `NaN` (*Not a Number*) | `0.0 / 0.0`, `Math.sqrt(-1.0)` | Result does not represent a finite number; many comparisons return false |
| Positive/negative infinity | `1.0 / 0.0`, `-1.0 / 0.0` | `double` exceeds finite range or comes from division by 0.0 |
| `int`/`long` overflow | `Integer.MAX_VALUE + 1` | Integer wraps around in two's complement; no exception thrown automatically |
| `double` overflow | `Double.MAX_VALUE * 2` | Becomes `Infinity`, throws no arithmetic error |
| `double` underflow | `Double.MIN_VALUE / 2` | Magnitude too small, rounds to 0.0; sometimes becomes subnormal |
| Floating-point error | `0.1 + 0.2` | Result may be `0.30000000000000004` instead of exact 0.3 |
| Large integer precision loss | Converting large `long` to `double` | Two distinct integers can map to the same `double` |

**Do not confuse:** `NaN` and `Infinity` are special values of `float`/`double`. `int` and `long` **have no** `NaN` or infinity values. There is no dedicated `FloatStream` in the Java Stream API; if the source is `float`, you typically choose an appropriate conversion, such as to `DoubleStream`, and follow `double` arithmetic rules.

## 2. NaN: Origin, Propagation, and Checking

### 2.1. What Is NaN?

`Double.NaN` represents a floating-point result with no defined numeric value per IEEE 754, such as:

~~~java
double a = 0.0 / 0.0;       // NaN
double b = Math.sqrt(-1.0); // NaN
double c = Double.NaN;
~~~

This is a **snippet placed inside a method**, not a standalone program. `NaN` **is not null**, not 0, and not synonymous with missing data. It can arise from undefined operations or already exist in source data.

Do not check for NaN using `value == Double.NaN`:

~~~java
double value = Double.NaN;

System.out.println(value == Double.NaN); // false
System.out.println(value != Double.NaN); // true
System.out.println(Double.isNaN(value));  // true
~~~

This snippet goes inside `main`. Under Java's numeric comparison rules, **NaN is not equal to itself with `==`**; numeric comparisons like `<`, `>`, `<=`, and `>=` with NaN all return `false`. Use `Double.isNaN(value)` to test for it. `Double.compare` defines its own total ordering: two NaNs are considered equal by this method, and NaN orders after all other values, even `+Infinity`.

### 2.2. NaN in DoubleStream

~~~java
double total = java.util.stream.DoubleStream
        .of(2.0, Double.NaN, 4.0)
        .sum();

boolean invalid = Double.isNaN(total); // true
~~~

This is a standalone snippet when placed inside a method. Under the current contract, if input to `DoubleStream.sum()` contains NaN, the sum returns NaN. `DoubleStream.min()` and `max()` also return an `OptionalDouble` containing NaN when any element is NaN; `OptionalDouble` is empty only when **there are no elements**, rather than automatically filtering out NaN.

`DoubleStream.summaryStatistics()` aggregates count, sum, min, max, and average. When NaN is present, the affected statistics can become NaN. **Do not confuse a valid `count` with valid numeric values**: elements are still counted even when their value is NaN.

### 2.3. Checking for NaN and Finite Numbers

Applicable APIs:

~~~java
Double.isNaN(value);       // NaN only.
Double.isInfinite(value);  // Positive or negative infinity only.
Double.isFinite(value);    // Finite values only.
~~~

These are illustrative calls given a `double value` variable.

Non-finite values can be filtered in a pipeline:

~~~java
double validOnlySum = java.util.stream.DoubleStream
        .of(1.5, Double.NaN, Double.POSITIVE_INFINITY, 2.5)
        .filter(Double::isFinite)
        .sum(); // 4.0
~~~

**Only filter if business rules allow discarding such elements.** If financial, measurement, billing, or signal inputs must all be valid, silently dropping NaN/Infinity causes statistics to misrepresent the source. A better policy is usually to **detect and reject invalid data**, while recording the offending position/source.

## 3. Positive and Negative Infinity

### 3.1. Origins and Difference from Integer Division

~~~java
System.out.println(1.0 / 0.0);  // Infinity
System.out.println(-1.0 / 0.0); // -Infinity
System.out.println(0.0 / 0.0);  // NaN
~~~

In floating-point arithmetic, dividing by `0.0` can yield infinity or NaN per IEEE 754 rules. By contrast, dividing an **integer** by 0—such as `int denominator = 0; int n = 1 / denominator;`—throws `ArithmeticException` at runtime.

`Double.POSITIVE_INFINITY` and `Double.NEGATIVE_INFINITY` are ordered under numeric comparisons and are not equal to NaN. `Double.isInfinite(x)` detects both signs. `Double.isFinite(x)` returns `false` for NaN or either infinity.

### 3.2. Sum, Average, Min, and Max Can Be Non-Finite

~~~java
double total = java.util.stream.DoubleStream
        .of(Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY)
        .sum();

System.out.println(Double.isNaN(total)); // true
~~~

Adding infinities of **opposite signs** yields NaN. When a sum contains one or more infinities of the same sign, the result is typically infinity of that sign; with complex datasets, `DoubleStream.sum()`'s contract also permits NaN if intermediate sums overflow during reduction.

Notably, **even when every element is finite**, the sum of very large numbers can overflow to infinity, or certain intermediate groupings can lead to NaN. Do not merely check `anyMatch(Double::isNaN)` on the input and assume the sum is always finite.

`DoubleStream.average()` returns `OptionalDouble.empty()` if the Stream is empty; if non-empty, the `double` average is likewise subject to floating-point limits. When finite results are required, check both **the inputs** and **the computed result**.

### 3.3. Signed Zeros and How to Compare Them

IEEE 754 distinguishes `+0.0` from `-0.0` at the bit level. `-0.0 == +0.0` evaluates to true, yet the sign can affect division: `1.0 / -0.0` is `-Infinity`.

`DoubleStream.min()` treats `-0.0` as less than `+0.0`; `max()` chooses `+0.0` if both are present. To check the exact sign, use:

~~~java
double result = java.util.stream.DoubleStream
        .of(-0.0, +0.0)
        .min().orElseThrow();

boolean negativeZero = Double.doubleToRawLongBits(result)
        == Double.doubleToRawLongBits(-0.0);
~~~

This snippet uses `OptionalDouble.orElseThrow()` and runs in `main` on JDK 17+. Do not use `result == -0.0` to test the sign, because both zeros compare equal under `==`.

## 4. Integer Overflow in IntStream and LongStream

### 4.1. `sum()` Still Obeys Java Integer Arithmetic

~~~java
int wrapped = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .sum(); // -2147483648
~~~

`IntStream.sum()` is semantically equivalent to `reduce(0, Integer::sum)`. `Integer.MAX_VALUE` is `2_147_483_647`; adding 1 cannot fit in `int`, so it wraps around to `Integer.MIN_VALUE`, i.e., `-2_147_483_648`. **There is no automatic `ArithmeticException`.**

Similarly:

~~~java
long wrappedLong = java.util.stream.LongStream
        .of(Long.MAX_VALUE, 1L)
        .sum(); // -9223372036854775808
~~~

`LongStream.sum()` can also overflow within 64 bits. This is especially hazardous when summing money in minor units, transaction counts, or high-volume counters.

### 4.2. Widening Types Before Summing

If each element is an `int` but the sum can exceed `Integer.MAX_VALUE`, convert to `LongStream` **before** calling `sum()`:

~~~java
long total = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .asLongStream()
        .sum(); // 2147483648
~~~

The key is order: `.asLongStream().sum()` adds using `long`; calling `.sum()` first and then casting to `long` **already overflowed before changing types**.

The same applies to multiplication:

~~~java
long correct = java.util.stream.IntStream.of(50_000)
        .mapToLong(n -> (long) n * n)
        .sum(); // 2500000000
~~~

You must cast **at least one operand before multiplication**. `mapToLong(n -> n * n)` performs `int` multiplication first, which can overflow, and only then passes the corrupted value to `long`.

Widening to `long` only helps when **the true sum still fits in `long`**. If it can also exceed `Long.MAX_VALUE`, use a larger numeric model such as `BigInteger`, or detect the error and reject the computation.

### 4.3. Detecting Overflow Explicitly

`Math.addExact(int, int)` and `Math.addExact(long, long)` throw `ArithmeticException` when the sum cannot be represented in the corresponding type. They can be used with `reduce`:

~~~java
try {
    int total = java.util.stream.IntStream
            .of(Integer.MAX_VALUE, 1)
            .reduce(0, Math::addExact);
    System.out.println(total);
} catch (ArithmeticException expected) {
    System.out.println("Overflow detected");
}
~~~

This snippet runs inside `main`. If the result must fit in `int`, this is clearer than silently receiving a negative number after wraparound. When using parallel reduction, exact addition can detect overflow in an intermediate branch even if other positive/negative numbers would later cancel out; choose validation rules suited to the actual data domain. When **exact mathematical sums** are required, accumulate with `BigInteger` rather than relying on intermediate reductions in a narrower type.

**Note:** `IntSummaryStatistics.getSum()` returns `long` and therefore has a wider range than `IntStream.sum()`, yet it is still not immune to `long` overflow on huge sums. `LongSummaryStatistics` also uses `long` for its sum.

## 5. Representation and Rounding Errors in double

### 5.1. Why Isn't 0.1 + 0.2 Exactly 0.3?

IEEE 754 binary64 `double` has finite precision, roughly 15–17 significant decimal digits. Most decimal fractions such as `0.1` and `0.2` **cannot be represented exactly in finite binary**. Rounding during storage and addition leads to:

~~~java
System.out.println(0.1 + 0.2);
// 0.30000000000000004
~~~

Streams do not create this issue themselves. `DoubleStream` operates on existing `double` values and therefore inherits the same error behavior.

### 5.2. `DoubleStream.sum()` Does Not Guarantee Bit-Identical Results Across Strategies

Floating-point addition is generally **not strictly associative** because of rounding. Changing summation order or splitting data for a parallel Stream can slightly alter the sum.

Example of precision loss when adding huge and small numbers:

~~~java
double a = 1e16;
double b = 1.0;
double c = -1e16;

double leftGrouped = (a + b) + c;
double rightGrouped = a + (b + c);
~~~

This example illustrates how **associative grouping of addition** can yield different results, not a promise that two calculations will always exhibit the same error on every input. Per current documentation, `DoubleStream.sum()` **does not specify a fixed summation order or reduction algorithm**; implementations may use compensated summation to improve accuracy. Therefore, **never test `DoubleStream.sum()` by assuming it is always a `total += value` loop in a fixed order**.

One way to reduce error in some scenarios is summing values from smallest to largest by **absolute magnitude**, though this is not a guarantee of an exact result. If an application requires bit-for-bit reproducibility or auditability, specify the algorithm, ordering, and numeric type explicitly instead of merely calling `sum()`.

### 5.3. Underflow and Integer Precision Loss When Converting to double

`Double.MAX_VALUE` is the largest finite positive `double`. `Double.MIN_VALUE` **is not the most negative number**; it is the smallest positive nonzero representable value (subnormal). Dividing further by 2:

~~~java
double tiny = Double.MIN_VALUE / 2.0;
System.out.println(tiny); // 0.0
~~~

This is **underflow** (magnitude too small for the representable range), as opposed to overflow to infinity.

`double` has a 53-bit significand. Sufficiently large integers can no longer be represented distinctly unit by unit:

~~~java
double value = 9_007_199_254_740_992d; // 2^53
System.out.println(value + 1.0 == value); // true
~~~

That explains why **you must not convert large `long` values to `double` for ID reconciliation or exact sums**. Converting `LongStream` to `DoubleStream` to use statistics can lose precision on very large integers; determine acceptable precision before converting.

### 5.4. Comparing Floating-Point Numbers with a Tolerance Policy

To approximately compare two finite results, an application can use an absolute threshold or a combined relative threshold:

~~~java
static boolean nearlyEqual(double a, double b,
                           double absoluteTolerance) {
    return Double.isFinite(a)
            && Double.isFinite(b)
            && absoluteTolerance >= 0.0
            && Math.abs(a - b) <= absoluteTolerance;
}
~~~

This is a **method template** to place inside a class, not a standalone program. The threshold must be chosen based on **units and domain rules**; no single epsilon fits every quantity. For very large numbers or numbers near 0, combining absolute and relative tolerances is often needed, accounting for overflow in `a - b`. Do not use approximate comparison to ignore NaN/Infinity or turn invalid data into valid data.

### 5.5. When Exact Decimal Values Are Needed

For currency and decimal rounding rules, it is usually better to use `BigDecimal` or integers representing minor units (e.g., cents/dong) rather than trusting `double`.

~~~java
java.math.BigDecimal exact = java.util.stream.Stream
        .of("0.1", "0.2")
        .map(java.math.BigDecimal::new)
        .reduce(java.math.BigDecimal.ZERO,
                java.math.BigDecimal::add);

System.out.println(exact.toPlainString()); // 0.3
~~~

This snippet runs when placed inside `main`. `BigDecimal` belongs to **object Streams**; there is no primitive `BigDecimalStream`. When starting from decimal values represented as strings, `new BigDecimal(String)` preserves the supplied decimal digits. If given a finite `double`, `BigDecimal.valueOf(double)` is usually preferable to `new BigDecimal(double)` for decimal round-trip representation, though it cannot recover precision already lost in earlier `double` arithmetic. `BigDecimal.valueOf(Double.NaN)` or infinite arguments cannot form a valid decimal number; validate before converting.

When results require a fixed number of decimal places, choose `setScale(scale, RoundingMode)` according to **business policy**; do not assume all applications round identically.

## 6. Runnable Program: Important Edge Cases

Create the file `PrimitiveStreamEdgeDemo.java`. The program uses current APIs and runs on **JDK 17+**; the Stream APIs and `Double.isFinite` involved have existed since Java 8. The program intentionally prints deterministic edge-case results rather than predicting non-deterministic parallel sum output.

~~~java
public class PrimitiveStreamEdgeDemo {
    public static void main(String[] args) {
        int wrapped = java.util.stream.IntStream
                .of(Integer.MAX_VALUE, 1).sum();
        long widened = java.util.stream.IntStream
                .of(Integer.MAX_VALUE, 1).asLongStream().sum();

        System.out.println("IntStream sum: " + wrapped);
        System.out.println("As LongStream sum: " + widened);

        try {
            java.util.stream.IntStream.of(Integer.MAX_VALUE, 1)
                    .reduce(0, Math::addExact);
            System.out.println("No overflow");
        } catch (ArithmeticException expected) {
            System.out.println("Math.addExact: overflow detected");
        }

        long longWrapped = java.util.stream.LongStream
                .of(Long.MAX_VALUE, 1L).sum();
        System.out.println("LongStream sum: " + longWrapped);

        System.out.println("0.1 + 0.2 = " + (0.1 + 0.2));

        double nanSum = java.util.stream.DoubleStream
                .of(1.0, Double.NaN, 3.0).sum();
        System.out.println("NaN sum? " + Double.isNaN(nanSum));

        double oppositeInfinities = java.util.stream.DoubleStream
                .of(Double.POSITIVE_INFINITY,
                        Double.NEGATIVE_INFINITY).sum();
        System.out.println("Opposite infinities NaN? "
                + Double.isNaN(oppositeInfinities));

        double hugeSum = java.util.stream.DoubleStream
                .of(Double.MAX_VALUE, Double.MAX_VALUE).sum();
        System.out.println("Double overflow infinite? "
                + Double.isInfinite(hugeSum));

        long finiteCount = java.util.stream.DoubleStream
                .of(1.5, Double.NaN,
                        Double.POSITIVE_INFINITY, 2.5)
                .filter(Double::isFinite).count();
        System.out.println("Finite count: " + finiteCount);

        boolean maxIsNaN = Double.isNaN(
                java.util.stream.DoubleStream
                        .of(2.0, Double.NaN, 4.0)
                        .max().orElseThrow());
        System.out.println("Max propagates NaN? " + maxIsNaN);

        double minZero = java.util.stream.DoubleStream
                .of(-0.0, +0.0).min().orElseThrow();
        System.out.println("Min signed zero: " + minZero);

        System.out.println("Empty average: "
                + java.util.stream.DoubleStream.empty().average());
        System.out.println("Underflow to zero? "
                + (Double.MIN_VALUE / 2.0 == 0.0));

        double twoTo53 = 9_007_199_254_740_992d;
        System.out.println("2^53 + 1 indistinguishable? "
                + (twoTo53 + 1.0 == twoTo53));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 PrimitiveStreamEdgeDemo.java
java PrimitiveStreamEdgeDemo
~~~

Stdout:

~~~text
IntStream sum: -2147483648
As LongStream sum: 2147483648
Math.addExact: overflow detected
LongStream sum: -9223372036854775808
0.1 + 0.2 = 0.30000000000000004
NaN sum? true
Opposite infinities NaN? true
Double overflow infinite? true
Finite count: 2
Max propagates NaN? true
Min signed zero: -0.0
Empty average: OptionalDouble.empty
Underflow to zero? true
2^53 + 1 indistinguishable? true
~~~

Reading the results:

1. `IntStream.sum()` of `Integer.MAX_VALUE + 1` wraps to `Integer.MIN_VALUE`; converting via `asLongStream()` **before summing** yields the exact sum `2147483648`.
2. `reduce(0, Math::addExact)` catches `int` overflow and signals it with an exception; `LongStream.sum()` can likewise wrap if it exceeds `long`.
3. `0.1 + 0.2` reveals binary representation error; a sum containing NaN returns NaN, and two opposite infinities produce NaN.
4. Summing two `Double.MAX_VALUE` values is no longer finite. `filter(Double::isFinite)` keeps only `1.5` and `2.5` among the four tested elements.
5. `DoubleStream.max()` returns NaN when NaN is present; `min(-0.0, +0.0)` returns `-0.0`.
6. `average()` of an empty Stream is `OptionalDouble.empty`; underflow can return `0.0`; at `2^53`, adding `1.0` leaves the `double` value unchanged.

**Do not write tests relying on `DoubleStream.sum()` invoking callbacks or combining in the exact same order on every run.** The program above asserts only properties with explicit Java contracts and concrete printed expressions.

## 7. Data Validation Workflow in Production Pipelines

A safe workflow typically looks like:

1. **Define input domain bounds**: are missing data, NaN, Infinity, negative numbers, zero, or extreme values allowed?
2. **Choose accumulator type**: is `int` enough, or do you need `long`, `BigInteger`, `BigDecimal`, or `double` with acceptable tolerance?
3. **Validate before aggregating**: if business rules disallow non-finite values, reject them upon detection. Do not assume `filter(Double::isFinite)` is always the right fix.
4. **Aggregate and check the result**: a set of entirely finite numbers can still produce an infinite sum; if the result must be finite, check `Double.isFinite(result)` after computing.
5. **Define empty-Stream policy**: `sum()` returns the appropriate numeric zero, whereas `average()`, `min()`, and `max()` use `Optional...` types to represent no elements.
6. **Write boundary tests**: max/min values, sums just at/past limits, NaN, same-sign and opposite-sign infinities, signed zeros, empty input, near-zero values, and very large numbers.
7. **Verify parallel results**: do not assume a fixed summation order or identical low-order bits if the floating-point contract does not guarantee them; separate tests for *valid domain* and *numeric tolerance*.

Example of **rejecting invalid input** (snippet inside a method):

~~~java
double[] measurements = {1.2, 3.4, 5.6};

boolean validInput = java.util.Arrays.stream(measurements)
        .allMatch(Double::isFinite);

if (!validInput) {
    throw new IllegalArgumentException(
            "Measurements must be finite");
}

double total = java.util.Arrays.stream(measurements).sum();
if (!Double.isFinite(total)) {
    throw new ArithmeticException(
            "Sum is not finite");
}
~~~

The snippet creates a **new Stream** on each pass over the array: a Stream consumed by a terminal operation cannot be reused. For unbounded data or single-pass sources, design a validation/computation mechanism that avoids reading the source twice.

## 8. Common Mistakes

**Mistake 1 — Assuming primitive stream sums cannot overflow.** `IntStream.sum()` and `LongStream.sum()` still use primitive arithmetic. Pick a wide-enough type or use `Math.addExact` / `BigInteger` as required.

**Mistake 2 — Casting after addition or multiplication.** `(long) IntStream.sum()` cannot rescue an already-overflowed `int` sum. Likewise, `(long) (a * b)` can still overflow during `int` multiplication; cast before the operation.

**Mistake 3 — Writing `x == Double.NaN` or `x != Double.NaN` to filter.** Both are broken checks; use `Double.isNaN` or `Double.isFinite` depending on intent.

**Mistake 4 — Assuming finite inputs guarantee a finite sum.** Adding finite numbers can still overflow to Infinity or yield NaN in intermediate sums; check both input and output.

**Mistake 5 — Treating Infinity as a very large number that can be combined normally.** Opposite infinities yield NaN; average/min/max can all be affected. Define how infinities are handled before using results.

**Mistake 6 — Exact equality between double calculations.** `0.1 + 0.2 == 0.3` is false. Use justified tolerances for measurements, or `BigDecimal` when exact decimals are required.

**Mistake 7 — Assuming `DoubleStream.sum()` always sums left-to-right.** The API contract makes no guarantee on summation order and allows error-compensating algorithms. Parallel runs can yield slightly different results on the same data.

**Mistake 8 — Misunderstanding `Double.MIN_VALUE`.** It is the smallest representable positive nonzero value, **not** the negative number with largest magnitude.

**Mistake 9 — Checking only sum without checking Optionals and empty data.** `DoubleStream.empty().sum()` returns `0.0`; `DoubleStream.empty().average()` returns `OptionalDouble.empty()`. Never call `getAsDouble()` on an empty Optional.

**Mistake 10 — Stripping NaN/Infinity without a policy.** Dropping elements alters sample counts and statistics; in some systems you must throw an error, log the incident, or track error rates rather than silently ignoring them.

## 9. Practice Exercises

1. Predict whether `IntStream.of(Integer.MAX_VALUE, 10).sum()` throws an exception. Show how to write it to return the exact `long` sum.
2. Why can `DoubleStream.of(Double.MAX_VALUE, Double.MAX_VALUE).sum()` be non-finite even though every element is finite?
3. Why is `Double.NaN == Double.NaN` false while `Double.isNaN(Double.NaN)` is true?
4. Given inputs `1.0, Double.NaN, 2.0`, when should NaN be filtered out and when must the entire dataset be rejected?
5. Why should currency generally not be accumulated using `DoubleStream.sum()` if the system requires exactness down to the smallest unit?
6. For values `-0.0` and `+0.0`, why does `==` fail to verify that `DoubleStream.min()` preserved the right sign?

**Suggested answers:** (1) Does not throw, wraps in `int`; widen via `asLongStream().sum()` before adding. (2) Mathematical sum exceeds `double` range and rounds to infinity. (3) That is IEEE 754's NaN comparison rule; use `isNaN` to classify. (4) Must follow business data rules rather than arbitrarily discarding records. (5) Binary floating-point error can affect reconciliation; use `BigDecimal` or `long` minor units if overflow cannot occur. (6) `-0.0 == +0.0` is true; check raw bits or inspect per `min()`'s contract.

## Key Takeaways

- `IntStream`, `LongStream`, and `DoubleStream` are currently supported. They **do not change primitive arithmetic rules**.
- `NaN` must not be tested with `==`; use `Double.isNaN`. To keep only finite numbers, `Double.isFinite` is the standard tool, paired with an explicit data policy.
- `IntStream.sum()`/`LongStream.sum()` can **overflow and wrap**. Widen types before operations or use `Math.addExact`/big-number types when exactness is required.
- `DoubleStream.sum()` can yield Infinity/NaN and suffers **rounding error**, even when all inputs are finite. Do not assume a fixed summation order.
- When exact decimals or auditable results are required, choose `BigDecimal` or sufficiently wide integer representations; do not pick `double` merely because it has a wide range.

### Current Java API References and Language Rules

- [Oracle Java SE 26 — DoubleStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/DoubleStream.html)
- [Oracle Java SE 26 — IntStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html)
- [Oracle Java SE 26 — LongStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/LongStream.html)
- [Oracle Java SE 26 — Double.isFinite, isNaN, isInfinite](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Double.html)
- [Oracle Java SE 26 — Math.addExact](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html)
- [Oracle Java SE 26 — BigDecimal](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html)
- [Java Language Specification 26 — Numerical arithmetic](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html)
