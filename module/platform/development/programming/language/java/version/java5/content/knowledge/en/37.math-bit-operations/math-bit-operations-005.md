# Math.ulp, signum, and Floating-Point Precision Limits

## 1. Why Understand ULP and signum?

Java provides `Math.ulp()` to observe the spacing between representable values of a floating-point type at a given magnitude, and `Math.signum()` to obtain the sign of a value. These two functions are useful when analyzing floating-point error, checking whether results are close, determining the direction of a value, or implementing numerical algorithms.

However, they do not eliminate the limits of floating-point numbers:

- `float` and `double` only represent a finite set of binary values exactly.
- The spacing between two consecutive representable values changes with the magnitude of the number.
- Operations can round, lose significant digits, or overflow/underflow.
- A familiar decimal number like 0.1 has no exact finite binary representation.

Understanding ULP helps quantify the local resolution of a numeric type. Understanding `signum()` helps handle signs, including special cases like negative zero and NaN. Both must be used in the context of the algorithm and data domain.

## 2. What Is ULP?

ULP stands for *unit in the last place*. For a floating-point value, `Math.ulp(x)` returns the size of one unit in the last significant bit position of that value. Practically, it can be understood as the local representation spacing between the value and the next floating-point value larger in magnitude.

Unlike a fixed epsilon, ULP depends on the exponent:

- The larger the number, the larger the absolute spacing between consecutive representable values usually is.
- The smaller the number, the smaller the absolute spacing usually is, down to the subnormal region.
- Within the same exponent interval, the representation spacing is constant.

Example with double:

```java
System.out.println(Math.ulp(1.0));
System.out.println(Math.ulp(2.0));
System.out.println(Math.ulp(0.5));
```

The corresponding values are:

- `Math.ulp(1.0)` = 2⁻⁵².
- `Math.ulp(2.0)` = 2⁻⁵¹.
- `Math.ulp(0.5)` = 2⁻⁵³.

When the magnitude doubles across an exponent boundary, the ULP also doubles. This is why an absolute error can be tiny at one scale yet no longer small at another scale.

## 3. Math.ulp with float and double

Java has overloads for both types:

| Method | Return Type | Input Type |
| --- | --- | --- |
| `Math.ulp(double x)` | `double` | `double` |
| `Math.ulp(float x)` | `float` | `float` |

Example:

```java
float floatUlp = Math.ulp(1.0f);
double doubleUlp = Math.ulp(1.0);

System.out.println(floatUlp);  // 2^-23
System.out.println(doubleUlp); // 2^-52
```

`float` has 24 bits of precision in the significand (including the implicit bit of a normal number); `double` has 53 bits. Therefore, the relative resolution of double is better than float in the same normal-number range.

Do not cast every result to double and assume the source precision increased. If the prior operation was performed in float, information already lost due to float rounding cannot be recovered by converting the result to double.

## 4. ULP Changes with the Exponent

For normal numbers, representation spacing increases with the exponent. An easy example to observe is around 1.0:

```java
double one = 1.0;
double above = Math.nextUp(one);
double below = Math.nextDown(one);

System.out.println(above - one); // 2^-52
System.out.println(one - below); // 2^-53
System.out.println(Math.ulp(one)); // 2^-52
System.out.println(Math.ulp(below)); // 2^-53
```

The spacing above and below 1.0 is not equal because 1.0 lies right on the boundary between two exponent regions. `Math.ulp(1.0)` describes the resolution toward the larger-magnitude side; it is not a symmetric radius around 1.0.

Therefore, when you need the next representable value, `Math.nextUp()` and `Math.nextDown()` can be more helpful than inferring both sides from a single ULP.

## 5. Subnormal Numbers, Zero, and Special Values

IEEE 754 has a subnormal region to represent very small positive numbers below the normal threshold. The spacing between adjacent subnormal values is the smallest positive constant of the corresponding type.

| Constant | Meaning |
| --- | --- |
| `Double.MIN_VALUE` | Smallest non-zero positive double, which is subnormal |
| `Double.MIN_NORMAL` | Smallest positive double in the normal range |
| `Float.MIN_VALUE` | Smallest non-zero positive float |
| `Float.MIN_NORMAL` | Smallest positive float in the normal range |

Note that `MIN_VALUE` is neither the smallest negative number nor the value with the largest magnitude. It is the smallest non-zero positive number.

Special cases of `Math.ulp(double)`:

| Input | Result |
| --- | --- |
| `+0.0` or `-0.0` | `Double.MIN_VALUE` |
| `Double.MIN_VALUE` | `Double.MIN_VALUE` |
| `Double.MIN_NORMAL` | `Double.MIN_VALUE` |
| `NaN` | `NaN` |
| `+Infinity` or `-Infinity` | `+Infinity` |

The float overload has corresponding behavior with `Float.MIN_VALUE` and float special values.

Example:

```java
System.out.println(Math.ulp(0.0)); // Double.MIN_VALUE
System.out.println(Math.ulp(-0.0)); // Double.MIN_VALUE
System.out.println(Math.ulp(Double.MIN_NORMAL)); // Double.MIN_VALUE
System.out.println(Math.ulp(Double.NaN)); // NaN
System.out.println(Math.ulp(Double.POSITIVE_INFINITY)); // Infinity
```

In the subnormal region, the absolute spacing does not keep decreasing with the exponent. It remains at the smallest positive representable step.

## 6. ULP Is Not the Error of an Entire Calculation

`Math.ulp(x)` describes the representation resolution around `x`. It does not directly indicate the error of an algorithm or how many digits of a result are guaranteed accurate.

For example, a calculation can:

- Round an ideal result to the nearest representable value.
- Accumulate error across many operations.
- Lose significant digits when subtracting two nearly equal numbers (catastrophic cancellation).
- Overflow to infinity or underflow to zero/subnormal.
- Amplify input error through a function sensitive to data.

A result being off by one ULP in a simple operation does not mean every algorithm is off by at most one ULP. Global error depends on the sequence of operations, the data, and the numerical stability of the algorithm.

When analyzing an algorithm, distinguish between:

- **Representation error:** the ideal value cannot be represented exactly.
- **Rounding error:** error caused by rounding during operations.
- **Cancellation:** loss of significant digits when combining nearby values.
- **Conditioning:** how sensitive the output is to small changes in the input.
- **Algorithmic stability:** whether the algorithm controls error amplification.

ULP is a local measurement tool, not a substitute for error analysis.

## 7. Precision Limits of float and double

`float` uses the binary32 format, which has 24 bits of significand precision. `double` uses binary64, which has 53 bits of significand precision. This limits the number of binary digits that can be held accurately.

For integers:

- float represents every consecutive integer in the range from −2²⁴ to 2²⁴ exactly.
- double represents every consecutive integer in the range from −2⁵³ to 2⁵³ exactly.

Beyond these thresholds, not every consecutive integer can still be represented:

```java
float f = 16_777_216f; // 2^24
System.out.println(f + 1f == f); // true

double d = 9_007_199_254_740_992d; // 2^53
System.out.println(d + 1.0 == d); // true
```

At those magnitudes, ULP is already greater than 1. Adding 1 does not necessarily change the value because the ideal result lies between representable values and is rounded to a neighboring representable value.

If exact large integers are needed, use `long` within the appropriate range or `BigInteger` when exceeding 64-bit limits; do not use double to store IDs, large counts, or keys requiring unit-level exactness.

## 8. Why Does 0.1 + 0.2 Not Equal Exactly 0.3?

Binary floating-point numbers represent fractions whose denominators are powers of 2 within precision limits exactly. The decimal fraction 0.1 has a repeating binary expansion, so it is rounded to the nearest double value.

```java
double result = 0.1 + 0.2;
System.out.println(result); // thường hiển thị 0.30000000000000004
System.out.println(result == 0.3); // false
```

The result is not a Java bug. It is a consequence of finite floating-point representation.

You should not fix this by always rounding to two decimal places after every calculation. The number of digits to keep depends on the business domain and calculation rules; rounding too early can accumulate error.

## 9. Comparing Floating-Point Numbers with Tolerance

Comparing with `==` is appropriate when checking whether two representable values are strictly equal per the type's semantics. For computed results, if the requirement is "close enough", define a tolerance according to the problem domain.

A common approach combines:

- **Absolute tolerance:** limits absolute difference near zero.
- **Relative tolerance:** limits difference according to the scale of the two values.

Example:

```java
static boolean nearlyEqual(
        double a,
        double b,
        double absoluteTolerance,
        double relativeTolerance) {

    if (!Double.isFinite(absoluteTolerance)
            || absoluteTolerance < 0.0
            || !Double.isFinite(relativeTolerance)
            || relativeTolerance < 0.0
            || relativeTolerance > 1.0) {
        throw new IllegalArgumentException("Invalid tolerance");
    }

    if (Double.isNaN(a) || Double.isNaN(b)) {
        return false;
    }
    if (a == b) {
        return true; // Bao gồm hai infinity cùng dấu và +0.0/-0.0.
    }
    if (!Double.isFinite(a) || !Double.isFinite(b)) {
        return false;
    }

    double difference = Math.abs(a - b);
    double scale = Math.max(Math.abs(a), Math.abs(b));
    double allowed = Math.max(
            absoluteTolerance,
            relativeTolerance * scale);
    return difference <= allowed;
}
```

This function illustrates a policy, not a universal tolerance. The application must choose both thresholds based on measurement units, input precision, and acceptable algorithm error.

Notes:

- Near zero, pure relative tolerance is usually too strict; absolute tolerance helps set a threshold in business units.
- For large values, relative tolerance scales the threshold with magnitude.
- NaN does not equal itself; the function above intentionally treats any comparison with NaN as false.
- Two infinities with the same sign are treated as equal by the `a == b` branch; infinities of opposite signs are not equal.
- `+0.0 == -0.0` is true. If you need to distinguish zero's sign, check raw bits or use `Double.compare`.

Do not choose a tolerance simply by taking `Math.ulp(1.0)` and applying it to all data. ULP changes with the exponent, and business units may not correspond to one ULP.

## 10. When to Use ULP-Based Tolerance?

In testing numerical algorithms, it is sometimes necessary to bound the difference by the number of representable steps (ULP distance). The idea is to measure how many representable floating-point values lie between two values.

ULP-based comparison is useful when:

- Evaluating the implementation of floating-point operations.
- Comparing results between two algorithms with similar numerical characteristics.
- Testing math libraries or optimized code.

However, you should not replace all business comparisons with a fixed ULP threshold:

- 1 ULP near zero differs vastly in absolute meaning from 1 ULP at very large values.
- Negative values, signed zero, subnormals, NaN, and infinity require explicit rules.
- ULP distance does not express acceptable error for a business domain.
- An ill-conditioned calculation can still be off by many ULPs even when the code uses the right types.

If ULP distance is truly needed, clearly define how bit patterns are ordered and how special values are handled; use a proven numerical testing library if available. For checking application results, absolute + relative tolerance is usually easier to interpret.

## 11. What Does Math.signum() Return?

`Math.signum(x)` returns the sign of the argument:

| Input | Result |
| --- | --- |
| Finite negative number | −1.0 |
| Finite positive number | +1.0 |
| `+0.0` | `+0.0` |
| `-0.0` | `-0.0` |
| `NaN` | `NaN` |
| `+Infinity` | +1.0 |
| `-Infinity` | −1.0 |

Java has float and double overloads:

```java
double direction = Math.signum(-42.5); // -1.0
float positive = Math.signum(3.0f);    // 1.0f
double zero = Math.signum(0.0);        // +0.0
double negativeZero = Math.signum(-0.0); // -0.0
```

Unlike writing a custom conditional that returns −1, 0, or +1, `Math.signum` preserves the sign of zero. This is an important detail in operations sensitive to signed zero.

## 12. Signed Zero and NaN with signum

In IEEE 754 there are two zero values: positive zero and negative zero. They compare equal with the `==` operator, but have different sign bits and can produce different results in subsequent operations:

```java
double positiveZero = Math.signum(0.0);
double negativeZero = Math.signum(-0.0);

System.out.println(positiveZero == negativeZero); // true
System.out.println(Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)); // false
System.out.println(1.0 / positiveZero); // +Infinity
System.out.println(1.0 / negativeZero); // -Infinity
```

If business logic wants to normalize both zeros to a single positive zero value, make that explicit in code:

```java
static double normalizeZero(double value) {
    return value == 0.0 ? 0.0 : value;
}
```

NaN is a not-a-number value. `Math.signum(Double.NaN)` returns NaN, not 0 or an arbitrary sign. If NaN must be handled, check separately with `Double.isNaN`.

Do not use `signum()` as a substitute for finite-number validation. Check `Double.isFinite(value)` when the business domain does not accept NaN or infinity.

## 13. Using signum Properly

`signum()` is useful when classifying the direction or sign of a value:

```java
static String classify(double value) {
    if (Double.isNaN(value)) {
        return "UNDEFINED";
    }
    if (value == 0.0) {
        return "ZERO";
    }
    return Math.signum(value) > 0.0 ? "POSITIVE" : "NEGATIVE";
}
```

If negative zero needs to be distinguished from positive zero, check the raw sign bit before the `value == 0.0` branch groups them together.

Do not write `Math.signum(a - b)` just to replace `a < b ? -1 : ...`:

- The difference `a - b` can overflow to infinity even though both inputs are finite.
- The difference can underflow to signed zero.
- NaN propagates into a NaN result.
- If ordering is needed, direct comparison or `Double.compare(a, b)` expresses it more clearly.

Example:

```java
int order = Double.compare(a, b);
if (order < 0) {
    // a đứng trước b theo thứ tự Double.compare
} else if (order > 0) {
    // a đứng sau b
} else {
    // Hai giá trị bằng nhau theo quy tắc Double.compare
}
```

Note that `Double.compare` has its own ordering rules for NaN and distinguishes `-0.0` from `+0.0`. If business logic has different semantics, define an appropriate comparator.

## 14. When Exact Decimal Numbers Are Needed

If a problem requires exact decimal digits, such as currency or measurements under accounting rules, `float`/`double` is usually not the appropriate storage type. Use `BigDecimal` with explicit scale and rounding rules.

Constructing from a string:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("0.10");
BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal total = price.multiply(BigDecimal.ONE.add(taxRate));

BigDecimal rounded = total.setScale(2, RoundingMode.HALF_UP);
System.out.println(rounded); // 0.11
```

If an input is originally a double and needs to be converted to BigDecimal according to the canonical decimal representation of that double, `BigDecimal.valueOf(double)` is usually more predictable than `new BigDecimal(double)`. For monetary data received from users or files, prefer parsing decimal strings directly.

`BigDecimal` does not choose business rounding rules on its own. The application must specify scale, rounding mode, and comparison method (`compareTo` if scale differences such as 1.0 and 1.00 should be ignored).

## 15. Common Mistakes

| Mistake / Misconception | Consequence | How to handle |
| --- | --- | --- |
| Treating `Math.ulp(1.0)` as epsilon for all numbers | Threshold wrong by scale and exponent | Use ULP at the relevant value or domain tolerance |
| Treating ULP as the error of the entire algorithm | Ignores error accumulation and conditioning | Analyze error of the operation sequence |
| Thinking `Double.MIN_VALUE` is the smallest negative number | Misunderstanding the constant | It is the smallest non-zero positive number |
| Thinking double holds all large integers exactly | IDs/counts may be rounded | Use long or BigInteger |
| Comparing computed results with `==` in all cases | Ignores valid rounding error | Choose appropriate absolute/relative tolerance |
| Using one absolute epsilon for all scales | Too loose at small numbers or too tight at large numbers | Combine absolute and relative tolerance |
| Assuming `signum(-0.0)` returns +0.0 | Loses zero's sign in algorithms | Remember signum preserves signed zero |
| Using signum to check for NaN | NaN does not belong to negative/zero/positive states | Check `Double.isNaN` |
| Using `signum(a - b)` as a comparator | Difference can overflow/underflow | Use direct comparison or `Double.compare` |
| Using double for currency | Binary error affects decimal calculations | Use BigDecimal and a rounding policy |

## 16. Self-Check Exercises

### Exercise 1: ULP Around 1.0

What is `Math.ulp(1.0)` for double as a power of 2?

**Answer:** 2⁻⁵². This is the local representation spacing above 1.0.

### Exercise 2: Scale-Dependent ULP

Why is `Math.ulp(2.0)` twice as large as `Math.ulp(1.0)`?

**Answer:** When the exponent increases by one, the spacing between adjacent binary64 values in that region doubles.

### Exercise 3: Zero and Subnormal

What does `Math.ulp(0.0)` return?

**Answer:** `Double.MIN_VALUE`, which is the smallest non-zero positive double.

### Exercise 4: Integer Limits

Why can `9_007_199_254_740_992d + 1.0 == 9_007_199_254_740_992d` be true?

**Answer:** That number is 2⁵³; at this magnitude, the double ULP is 2. The value 2⁵³ + 1 is not representable and addition rounds to an adjacent representable value.

### Exercise 5: Signed Zero

What does `Math.signum(-0.0)` return? How do you verify the sign?

**Answer:** Returns -0.0. You can check using `Double.doubleToRawLongBits` or observe that `1.0 / result` yields negative infinity.

### Exercise 6: NaN

Does `Math.signum(Double.NaN)` return 0.0?

**Answer:** No. The result is NaN. Use `Double.isNaN` to handle it separately.

### Exercise 7: Approximate Comparison

Why should tolerance combine absolute and relative parts?

**Answer:** Absolute tolerance handles the region near zero; relative tolerance scales with value magnitude so a single fixed threshold is not wrongly applied across all scales.

### Exercise 8: Currency

Why should you not rely on `Math.ulp()` to fix errors when calculating money?

**Answer:** ULP only describes local binary representation spacing. Currency typically requires decimal rules and business rounding; use BigDecimal with explicit scale/rounding.

## 17. Reference Materials

- [Java SE 25 API — Math.ulp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#ulp(double)): ULP size and special cases.
- [Java SE 25 API — Math.signum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#signum(double)): sign of float/double values, signed zero, and NaN.
- [Java SE 25 API — Math.nextUp / nextDown](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): next floating-point value in the increasing/decreasing direction.
- [Java SE 25 API — Double](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html): binary64 limits, MIN_VALUE, MIN_NORMAL, NaN, and infinity.
- [Java SE 25 API — Float](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Float.html): binary32 limits and special values.
- [Java SE 25 API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): exact decimal numbers by scale and rounding mode.

**Takeaway:** ULP describes local resolution, changes with the exponent, and has a subnormal region; it is not the total error of an algorithm. signum() returns the sign while preserving -0.0 and propagating NaN. When comparing computed results, choose tolerance by scale and business domain; when exact decimals are needed, use BigDecimal with explicit rounding rules.
