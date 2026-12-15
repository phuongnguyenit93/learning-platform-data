# Floating-Point Errors, Overflow, and Range-Checked Operations

> Scope: Java 27 numeric semantics, current arithmetic APIs, and choosing suitable representations. Examples use Java without preview features.

## 1. Why care about numeric precision and limits?

Numeric calculations in a program can go wrong in several different ways:

- **Floating-point representation error**: a finite decimal such as `0.1` does not necessarily have a finite binary representation. The value is stored approximately.
- **Rounding error**: intermediate results are rounded after an operation; many consecutive operations can accumulate error.
- **Integer overflow**: the result exceeds the limits of `int` or `long`, yet primitive operations still return a value according to the type's bit rules.
- **Floating-point overflow or underflow**: results that are too large can become infinity; results that are too small can become subnormal numbers or 0.
- **Lossy type conversion**: narrowing casts can discard high-order bits or round floating-point values.

These issues arise in billing, statistics, measurement, image processing, memory size calculations, pagination, timing, and scientific algorithms. Choosing the right data type and explicitly defining how bounds are handled is part of domain design.

## 2. How Java represents floating-point numbers

Java has two primitive floating-point types:

| Type | Size | Format | Approximate decimal precision |
| --- | ---: | --- | ---: |
| `float` | 32 bits | IEEE 754 binary32 | about 6–7 significant digits |
| `double` | 64 bits | IEEE 754 binary64 | about 15–16 significant digits |

Each finite value is represented by a sign bit, exponent, and significand. Because the system uses base 2, many fractions written concisely in base 10 have infinite repeating representations in base 2. Machines store only a finite number of bits, so they must choose a nearest representable value according to the format's rounding rules.

Example:

~~~
double a = 0.1;
double b = 0.2;
double c = 0.3;

System.out.println(a + b);       // typically prints 0.30000000000000004
System.out.println(a + b == c);  // false
~~~

`0.1`, `0.2`, and `0.3` do not have exact binary64 representations. When adding two approximate values, the result is rounded once more; the result can differ from the standalone represented value `0.3`.

This is not a Java-specific bug. It is a consequence of finite binary floating-point representation. One should not conclude that `double` is always inaccurate: many values, operations, and results are represented exactly; what must be understood is finite precision and rounding rules.

### 2.1. Precision does not mean digits after the decimal point

`double` has about 15–16 significant digits, not always 15–16 exact fractional digits at every magnitude. As a number's magnitude grows, the gap between two consecutive `double` values also grows. Thus, adding a very small number to a very large number may not change the stored value:

~~~
double large = 1e16;
double small = 1.0;

System.out.println(large + small == large); // true
~~~

Applications must not assume that every integer in every range is represented exactly by `double`. Binary64 represents all integers in the range from \(-2^{53}\) to \(2^{53}\) exactly; outside that range, not every consecutive integer can be distinguished.

### 2.2. Floating-point rules in modern Java

Java uses floating-point semantics based on IEEE 754. Since Java 17, JEP 306 restored always-strict floating-point semantics across all platforms; code running on Java 27 does not need the `strictfp` modifier to obtain results under these semantics.

Older documentation often advised adding `strictfp` to avoid differences across architectures. That modifier no longer alters how floating-point expressions are evaluated in modern Java. When maintaining new code, rely on current Java semantics and the specification rather than copying guidance intended for Java prior to version 17.

## 3. Rounding error and error accumulation

Every floating-point operation can produce an approximate result. Errors can grow or shrink across subsequent operations.

### 3.1. Addition is not strictly associative

In mathematical real numbers, `(a + b) + c` and `a + (b + c)` yield the same result. With floating-point numbers, each grouping may round at a different point:

~~~
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // may be 0.0
~~~

Evaluation order can affect the result. This matters in summing millions of numbers, parallel processing, statistics, and numerical algorithms.

### 3.2. Cancellation of significant digits

When subtracting two nearly equal numbers, leading significant digits can cancel out. The relative error portion of the inputs can then dominate the result.

For example, mathematically equivalent expressions computed in different ways can have different numerical stability. For scientific algorithms, look for numerically stable formulas, analyze input domains, and test with data of representative magnitudes and offsets. Switching to `BigDecimal` does not automatically fix every algorithmic issue; exact types also require suitable formulas and precision.

### 3.3. Summing many values

When many floating-point numbers must be summed, summation order and the relative magnitudes of elements can alter the error. You can:

- Sum values in a controlled order, such as grouping numbers of similar magnitude.
- Use a compensated summation algorithm, such as Kahan summation, when accumulated error must be reduced.
- Choose a decimal type or fixed-scale integer if the problem requires exact decimal rules.
- Test with large datasets, alternating positive/negative values, and cancellation cases.

Java provides `Math.fma(a, b, c)` to compute the product `a * b` plus `c` with a single final rounding under fused multiply-add semantics. In some numerical formulas, `fma` reduces error compared to performing multiplication and addition separately. It does not replace analyzing algorithmic stability.

## 4. Special values: infinity, NaN, signed zero, and subnormal numbers

The `float` and `double` types have special values beyond ordinary finite numbers.

| Value | Meaning | How to check |
| --- | --- | --- |
| `Double.POSITIVE_INFINITY` | Positive infinity | `Double.isInfinite(value)` |
| `Double.NEGATIVE_INFINITY` | Negative infinity | `Double.isInfinite(value)` |
| `Double.NaN` | Not a Number, non-numeric result | `Double.isNaN(value)` |
| `+0.0`, `-0.0` | Two forms of signed zero differing at the bit level | `Double.doubleToRawLongBits(value)` when distinction is needed |
| Subnormal numbers | Finite numbers very close to 0 with gradually reduced precision | `Double.MIN_VALUE` is the smallest positive nonzero number; `Double.MIN_NORMAL` is the smallest positive normal number |

### 4.1. Division by 0 differs between integers and floating-point

~~~
int whole = 10;
// int result = whole / 0; // throws ArithmeticException

double decimal = 10.0;
System.out.println(decimal / 0.0);   // Infinity
System.out.println(0.0 / 0.0);       // NaN
System.out.println(-10.0 / 0.0);    // -Infinity
~~~

Integer division by 0 throws `ArithmeticException`. `float`/`double` division by 0 follows floating-point rules and can produce infinity or NaN.

### 4.2. NaN has special comparison rules

Every relational comparison involving NaN fails to evaluate true; even `NaN == NaN` is `false`. Use `Double.isNaN` or `Float.isNaN` to test for it:

~~~
double value = Math.sqrt(-1.0);

System.out.println(value == Double.NaN); // false
System.out.println(Double.isNaN(value)); // true
~~~

If input data is not allowed to contain NaN or infinity, validate immediately at system boundaries:

~~~
static double requireFinite(String name, double value) {
    if (!Double.isFinite(value)) {
        throw new IllegalArgumentException(
                name + " must be finite");
    }
    return value;
}
~~~

`Double.isFinite` returns `false` for NaN and both infinities. This check is useful before storing data, computing further, or returning results via an API.

### 4.3. Signed zero

`+0.0 == -0.0` returns `true`, but the two values have different sign bits. For example, their reciprocals are positive infinity and negative infinity, respectively. Most business logic does not need to distinguish the two zeros; numerical, graphics, or sign-sensitive algorithms might.

If exact bit patterns must be distinguished, use `Double.doubleToRawLongBits` or `Float.floatToRawIntBits`. Use bit comparison only when the algorithm's contract genuinely requires it, as it differs from numeric value comparison.

### 4.4. Underflow and subnormals

When a result is too small to be represented as a normal number, Java can represent it as a subnormal number. If even smaller than that limit, the result can round to `0.0` or `-0.0`. This can cause a small quantity to vanish in subsequent calculations. When an algorithm depends on values near 0, define input domains, acceptable thresholds, and underflow handling.

## 5. Comparing floating-point numbers

Do not use `==` to check whether two independently computed results are "nearly equal", unless the contract specifically requires exact equality. The comparison method must be based on the meaning of the quantity.

### 5.1. Absolute error

Absolute error is:

\(|a-b|\)

Two values can be accepted if the error does not exceed a defined absolute threshold:

\(|a-b| \leq \varepsilon\)

This works well when values are concentrated around a known magnitude. If data can range from very small to very large, a single absolute threshold is usually unsuitable.

### 5.2. Relative error combined with absolute error

A common check accepts two numbers if the absolute error is small or the relative error compared to the magnitude of the two numbers is small enough:

\(|a-b| \leq \max(\varepsilon_{abs},\varepsilon_{rel}\cdot\max(|a|,|b|))\)

Example:

~~~
static boolean nearlyEqual(
        double a,
        double b,
        double absoluteTolerance,
        double relativeTolerance) {

    if (absoluteTolerance < 0.0
            || relativeTolerance < 0.0
            || relativeTolerance > 1.0
            || !Double.isFinite(absoluteTolerance)
            || !Double.isFinite(relativeTolerance)) {
        throw new IllegalArgumentException("Invalid tolerance");
    }

    if (!Double.isFinite(a) || !Double.isFinite(b)) {
        return a == b; // handles infinities of the same sign; NaN stays false
    }

    if (a == b) {
        return true;
    }

    double difference = Math.abs(a - b);
    double scale = Math.max(Math.abs(a), Math.abs(b));
    double tolerance = Math.max(
            absoluteTolerance,
            relativeTolerance * scale);

    return difference <= tolerance;
}
~~~

Both thresholds must be chosen according to units, measurement precision, and problem requirements. The example constrains `relativeTolerance` between 0 and 1 so the relative threshold does not exceed the reference magnitude. No single epsilon constant fits every application. For algorithm testing, derive thresholds from the allowable error of the input domain, rather than picking a number commonly seen online.

## 6. Integer overflow in Java

Primitive integer types have finite representation ranges:

| Type | Value range |
| --- | --- |
| `byte` | -128 to 127 |
| `short` | -32,768 to 32,767 |
| `int` | -2,147,483,648 to 2,147,483,647 |
| `long` | -2^63 to 2^63 - 1 |

Addition, subtraction, and multiplication on `int`/`long` do not automatically throw exceptions on overflow. The result keeps the low-order bits matching the integer type width, equivalent to arithmetic modulo \(2^{32}\) or \(2^{64}\) interpreted as a signed type. Arithmetic operations on `byte`, `short`, and `char` are typically promoted to `int` before computation; when assigning back to a narrower type, use an explicit cast or compound assignment with awareness of the automatic narrowing step.

~~~
int max = Integer.MAX_VALUE;
System.out.println(max + 1); // -2147483648

int min = Integer.MIN_VALUE;
System.out.println(Math.abs(min)); // still negative

long wrapped = Long.MAX_VALUE + 1L;
System.out.println(wrapped); // -9223372036854775808
~~~

In particular, `Math.abs(Integer.MIN_VALUE)` and `Math.abs(Long.MIN_VALUE)` cannot produce the corresponding positive number because the type's range has no positive value large enough. The result remains the original negative value.

### 6.1. Easily overlooked overflow cases

- **Multiplying before casting**: `(long) (a * b)` still multiplies in `int` first, then converts the already-overflowed result to `long`. Cast one operand before multiplying: `(long) a * b`.
- **Size growth**: `capacity * 2`, `count + 1`, or `offset + length` can overflow before allocating or indexing an array.
- **Boundary case in division**: `Integer.MIN_VALUE / -1` returns `Integer.MIN_VALUE` due to overflow; this division does not throw an exception. Only division by 0 throws `ArithmeticException`.
- **Narrowing casts**: converting `long` to `int`, or `int` to `short`/`byte`, can lose high-order bits. Casting does not automatically check value bounds.
- **Signed addition**: adding a positive number to a value near `MAX_VALUE` or subtracting a negative number from a value near `MIN_VALUE` can overflow.

Example of casting too late:

~~~
int width = 100_000;
int height = 100_000;

long wrong = width * height;        // int overflows before assignment
long correct = (long) width * height;

System.out.println(wrong);   // wrong value due to int overflow
System.out.println(correct); // 10000000000
~~~

## 7. Using overflow-checked operations with Math

When the result must fit within the `int` or `long` range, prefer the built-in overflow-checking methods:

| Method | Effect |
| --- | --- |
| `Math.addExact(a, b)` | Adds and throws `ArithmeticException` on overflow |
| `Math.subtractExact(a, b)` | Subtracts and checks for overflow |
| `Math.multiplyExact(a, b)` | Multiplies and checks for overflow |
| `Math.incrementExact(a)` | Increments by 1 and checks for overflow |
| `Math.decrementExact(a)` | Decrements by 1 and checks for overflow |
| `Math.negateExact(a)` | Negates and checks the unrepresentable case |
| `Math.toIntExact(value)` | Converts `long` to `int`, throws exception if out of range |

These methods have appropriate overloads for `int` or `long` per the API. Example:

~~~
int quantity = 1_500_000;
int unitSize = 2_000;

try {
    int total = Math.multiplyExact(quantity, unitSize);
    System.out.println(total);
} catch (ArithmeticException ex) {
    System.out.println("Result exceeds int range");
}
~~~

If business rules allow values within `long` range, use the `long` overloads and still check for overflow. For example, computing an offset:

~~~
static long pageOffset(int page, int pageSize) {
    if (page < 0 || pageSize <= 0) {
        throw new IllegalArgumentException(
                "page must be >= 0 and pageSize must be > 0");
    }

    return Math.multiplyExact((long) page, (long) pageSize);
}
~~~

Do not catch `ArithmeticException` only to return an arbitrary default number. Decide explicitly whether business logic should reject the input, return an error, use a wider range, or use arbitrary-magnitude numeric types.

### 7.1. Checked type conversion

If receiving a `long` while a downstream API accepts only `int`, use:

~~~
long requestedId = 42L;
int id = Math.toIntExact(requestedId);
~~~

If `requestedId` lies outside the `int` range, the method throws `ArithmeticException`. For floating-point to integer conversions, casting discards the fractional part toward 0; NaN converts to 0; overly large or infinite values are clamped to the minimum/maximum bounds of the target type. Do not treat casting as a validation step. Check that the value is finite and within valid bounds before converting.

## 8. Choosing numeric types based on problem requirements

| Problem | Typically suitable type | Rationale and notes |
| --- | --- | --- |
| Measurements, simulations, graphics, statistics | `double` | Wide dynamic range, strong hardware support; accept rounding error and design tolerances |
| High-volume floating-point data needing lower memory | `float` | Saves memory but has lower precision; choose only after evaluating error |
| Counters, quantities, indices, sizes | `int` or `long` | Exact integers within range; use exact operations if overflow must be detected |
| Integers larger than `long` range | `BigInteger` | Arbitrary magnitude, higher memory and computation cost |
| Money, taxes, decimal rates under business rules | `BigDecimal` or integer in smallest unit | Avoids binary representation error; must define scale and rounding |
| IDs, identifiers | Integer types or dedicated identifier types | Do not use `float`/`double` because large integers may lose distinctness |

### 8.1. Currency and decimal numbers

Do not use `float` or `double` to represent money when business requirements demand deterministic decimal results. Use `BigDecimal`, or store integers in the smallest currency unit (e.g., cents) if the currency and domain scale rules allow it.

`BigDecimal` represents decimal numbers with arbitrary precision and explicit scale. When constructed from a string, the decimal value is preserved as written:

~~~
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("19.99");
BigDecimal quantity = new BigDecimal("3");
BigDecimal subtotal = price.multiply(quantity);

BigDecimal taxRate = new BigDecimal("0.08");
BigDecimal tax = subtotal.multiply(taxRate)
        .setScale(2, RoundingMode.HALF_UP);

BigDecimal total = subtotal.add(tax);
System.out.println(total); // 64.77
~~~

`RoundingMode.HALF_UP` is only an example. Rounding rules must come from the system's accounting, tax, currency, or contract requirements. Some domains require `HALF_EVEN`, `DOWN`, `CEILING`, or rounding per line item rather than on the invoice total.

### 8.2. Avoiding BigDecimal construction from double literals

~~~
BigDecimal wrong = new BigDecimal(0.1);
BigDecimal decimal = new BigDecimal("0.1");
BigDecimal fromValue = BigDecimal.valueOf(0.1);

System.out.println(wrong);   // exact representation of the double value near 0.1
System.out.println(decimal); // 0.1
System.out.println(fromValue); // 0.1
~~~

`new BigDecimal(double)` preserves the exact approximate binary value already stored in the `double`; therefore it can produce many unexpected decimal digits. Use the `String` constructor when the data source is a decimal number, or `BigDecimal.valueOf` when converting from the canonical representation of a `double`.

### 8.3. Scale, division, and comparing BigDecimal

Decimal division can produce repeating expansions, such as `1/3`. In that case, specify scale and `RoundingMode`:

~~~
BigDecimal third = BigDecimal.ONE.divide(
        BigDecimal.valueOf(3),
        6,
        RoundingMode.HALF_UP);
~~~

`BigDecimal.equals` considers both value and scale: `2.0` and `2.00` are not equal under `equals`. If you need to compare numeric values regardless of scale, use `compareTo`:

~~~
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));         // false
System.out.println(x.compareTo(y) == 0); // true
~~~

If using `BigDecimal` as a `HashMap` key or `HashSet` element, pay attention to the `equals`/`hashCode` contract and normalize scale when the business domain requires equivalent representations to be treated as the same key.

## 9. Using BigInteger when integer range is unbounded

`BigInteger` represents integers of arbitrary magnitude, unrestricted to 32 or 64 bits. It is suitable for huge counts, exact arithmetic, cryptography, or algorithms requiring ranges beyond `long`.

~~~
import java.math.BigInteger;

BigInteger a = new BigInteger("9223372036854775808");
BigInteger b = BigInteger.valueOf(2);

BigInteger result = a.multiply(b);
System.out.println(result);
~~~

Operations on `BigInteger` return new objects because the type is immutable. Computational cost grows with number size; do not use `BigInteger` by default for every counter if `long` already satisfies the business range. When converting back to primitives, use `intValueExact()` or `longValueExact()` to detect information loss; `intValue()`/`longValue()` can retain only low-order bits and are not checked conversions.

## 10. Designing safe computations at system boundaries

When receiving numbers from JSON, HTTP, databases, files, or users, explicitly define:

1. Data type and unit of measurement: bytes or kilobytes, seconds or milliseconds, dollars or cents.
2. Valid input domain: whether negative values are allowed, and what the maximum limit is.
3. Rounding policy: round at each step or only on the final result, and to what scale.
4. Out-of-range behavior: reject, report an error, use a wider type, or use arbitrary-magnitude arithmetic.
5. NaN/infinity behavior: reject, flag invalid data, or treat as having specialized meaning in the algorithm.
6. Post-calculation checks: whether the result remains finite, non-negative, and within business bounds.

For example, when computing a buffer size from element count and element size, check for negative numbers and use exact multiplication before allocating. When calculating money, distinguish amounts, rates, and quantities; specify rounding points. When computing percentages from measurements, check for a zero denominator and handle non-finite data.

Do not silently saturate or clamp results unless business rules specify it. Saturation may suit certain counters or signals, but for monetary amounts, account limits, or security metrics, turning an overflow error into a boundary value can mask critical bugs.

## 11. Comprehensive example: safe summation

The following example sums integers in a list while checking for `null` data and `long` overflow:

~~~
import java.util.List;
import java.util.Objects;

public final class SafeTotals {
    private SafeTotals() {
    }

    public static long sum(List<Long> values) {
        Objects.requireNonNull(values, "values");

        long total = 0L;
        for (Long value : values) {
            if (value == null) {
                throw new IllegalArgumentException(
                        "values must not contain null");
            }

            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        var values = List.of(10L, 20L, 30L);
        System.out.println(sum(values)); // 60
    }
}
~~~

If the sum exceeds the `long` range, `Math.addExact` throws `ArithmeticException` at the overflowing addition. The caller can translate the exception into an appropriate input or business error. If the application's valid domain can genuinely exceed `long`, change the contract to use `BigInteger` instead of catching the exception and continuing with a corrupted total.

## 12. Common errors and how to handle them

| Error | Consequence | How to handle |
| --- | --- | --- |
| Comparing `double` results with `==` despite coming from approximate calculations | Tests or conditional branches become unstable due to rounding error | Use a domain-appropriate tolerance or an exact representation |
| Using `double` to store money | Binary representation error and non-accounting rounding | Use `BigDecimal`/smallest unit and define rounding rules |
| Assuming `int`/`long` throws on overflow | Negative or wrong values continue propagating | Use `Math.*Exact`, bounds checks, or `BigInteger` |
| Casting `(long) (a * b)` after `int` multiplication | Result already overflowed before type conversion | Cast one operand to `long` before multiplying or use `multiplyExact` |
| Using `Math.abs` with `MIN_VALUE` | Result remains negative | Use `negateExact` when detection is needed, or design an appropriate data range |
| Not checking for NaN/infinity | Invalid data propagates through calculations or APIs | Use `Double.isFinite`/`Float.isFinite` at boundaries |
| Constructing `BigDecimal` with `new BigDecimal(0.1)` | Retains binary error of `double` | Use a decimal string or `BigDecimal.valueOf` |
| Dividing `BigDecimal` without specifying scale when result repeats | Throws `ArithmeticException` | Specify scale and `RoundingMode` |
| Using `intValue()`/`longValue()` to narrow `BigInteger` | Loses high-order bits | Use `intValueExact()`/`longValueExact()` |
| Using a single fixed epsilon for all magnitudes | May be too loose or too tight | Combine absolute/relative tolerance by domain and unit |

## 13. Checklist when designing and reviewing calculations

- [ ] Chosen `float`, `double`, `int`, `long`, `BigInteger`, or `BigDecimal` according to precision and range requirements.
- [ ] Defined units, scale, and valid limits for the data.
- [ ] Did not assume finite decimal numbers are always represented exactly by `float`/`double`.
- [ ] Did not use `==` for two approximate floating-point results when "nearly equal" is intended.
- [ ] Handled NaN, infinity, signed zero, or subnormals if the algorithm can encounter them.
- [ ] Accounted for error accumulation and operation order.
- [ ] Used `Math.addExact`, `subtractExact`, `multiplyExact`, or equivalent exact APIs when overflow must be detected.
- [ ] Avoided overflow before widening casts.
- [ ] Checked narrowing conversions and out-of-range values.
- [ ] For money, specified scale, rounding points, and how `BigDecimal` values are compared.
- [ ] For large integers, used exact conversion methods when converting back to primitive types.
- [ ] Tested boundary values: `MIN_VALUE`, `MAX_VALUE`, 0, very large/very small numbers, NaN, and infinity as appropriate.

## 14. Official references

- [Java Language Specification, Java SE 27 — Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html) — primitive types, floating-point types, representations, and conversions.
- [Java Language Specification, Java SE 27 — Numeric Types and Operations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.2) — value ranges and numeric semantics.
- [Java Language Specification, Java SE 27 — Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html) — expression and operator semantics.
- [Java SE 27 API — Math](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — `addExact`, `subtractExact`, `multiplyExact`, `toIntExact`, `fma`, and arithmetic functions.
- [Java SE 27 API — Double](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Double.html) — constants, NaN, infinity, finiteness checks, and bit conversions.
- [Java SE 27 API — BigDecimal](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — exact decimals, scale, rounding, and division.
- [Java SE 27 API — BigInteger](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigInteger.html) — arbitrary-magnitude integers and exact conversions.
- [JEP 306: Restore Always-Strict Floating-Point Semantics](https://openjdk.org/jeps/306) — uniform floating-point semantics since Java 17.

When deciding on a data type, document the precision, valid range, unit, and out-of-bounds handling in the component's contract. That helps maintainers understand why a calculation uses a particular type and when a result must be rejected.
