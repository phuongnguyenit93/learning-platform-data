# Testing NaN, Infinity, Signed Zero, and Boundary Values

## 1. Why Must Special Values Be Tested?

Java's `double` type follows IEEE 754 floating-point arithmetic. Besides ordinary finite numbers, it also represents NaN (Not-a-Number), positive infinity, negative infinity, +0.0, and -0.0. The finite domain also has important boundaries such as the smallest normal number, smallest subnormal number, and largest finite value.

These values frequently appear in scientific computing, signal processing, statistics, financial models, geometry, and optimization algorithms. They can also arise from division by zero, overflow, underflow, or input data.

A test suite using only ordinary positive numbers can miss severe bugs. You must explicitly test:

- NaN and how it propagates through operations.
- Positive/negative infinity and overflow.
- Signed zero and its effect on division and comparisons.
- Subnormal values and the normal/subnormal boundary.
- Values immediately before, at, and immediately after representation boundaries.
- Differences between arithmetic comparison, sort ordering, and wrapper equality.

## 2. Value Categories of double

A `double` is a 64-bit binary floating-point number. Main value categories:

| Category | Example/API | Meaning |
| --- | --- | --- |
| Normal finite number | `1.25`, `-42.0` | Has a finite value |
| Subnormal number | `Double.MIN_VALUE` | Smallest non-zero positive; relative precision decreases near zero |
| Positive zero | `+0.0` | Zero with positive sign bit |
| Negative zero | `-0.0` | Zero with negative sign bit |
| Positive infinity | `Double.POSITIVE_INFINITY` | Result exceeding limit in positive direction or corresponding division |
| Negative infinity | `Double.NEGATIVE_INFINITY` | Result exceeding limit in negative direction or corresponding division |
| NaN | `Double.NaN` | Not-a-number result, such as 0/0 |

Do not lump all "non-ordinary numbers" into one group. Signed zero, infinity, and NaN have different semantics; they require separate assertions and handling.

## 3. Producing and Detecting NaN

You can use the constant `Double.NaN` or produce NaN from an indeterminate operation:

~~~java
double nan1 = Double.NaN;
double nan2 = 0.0 / 0.0;

System.out.println(Double.isNaN(nan1)); // true
System.out.println(Double.isNaN(nan2)); // true
~~~

Use `Double.isNaN(value)` to check. Do not check using `value == Double.NaN`, because every equality comparison with NaN returns false, even comparing a NaN variable with itself.

~~~java
double value = Double.NaN;

System.out.println(value == Double.NaN); // false
System.out.println(value != Double.NaN); // true
System.out.println(value == value);      // false
~~~

This is an IEEE 754 rule and a common source of bugs when writing validation or assertions.

## 4. NaN Propagates Through Operations

Many arithmetic operations with NaN continue producing NaN:

~~~java
double nan = Double.NaN;

System.out.println(nan + 1.0);       // NaN
System.out.println(nan * 2.0);       // NaN
System.out.println(Math.sqrt(nan));  // NaN
System.out.println(Math.sin(nan));   // NaN
~~~

A single NaN value can corrupt a calculation chain if the application does not detect it early. When receiving external data or before storing important results, determine whether NaN is allowed.

Do not silently replace NaN with zero. NaN can indicate missing data, an undefined operation, or an input domain error; handling must follow the business contract.

## 5. Comparisons with NaN

With primitive comparison operators:

- `NaN == x` is always false, even when x is also NaN.
- `NaN != x` is always true.
- `NaN < x`, `NaN <= x`, `NaN > x`, `NaN >= x` are all false.

Example:

~~~java
double nan = Double.NaN;

System.out.println(nan < 0.0);   // false
System.out.println(nan > 0.0);   // false
System.out.println(nan <= 0.0);  // false
System.out.println(nan >= 0.0);  // false
System.out.println(nan != 0.0);  // true
~~~

Because all ordering comparisons are false, a condition like `if (value < 0) ... else ...` can route NaN into the else branch as if it were a non-negative number. If NaN is invalid, check `Double.isNaN` before branching.

## 6. Detecting Infinity and Finite Numbers

Java provides:

- `Double.isInfinite(value)`: true for positive or negative infinity.
- `Double.isNaN(value)`: true for NaN.
- `Double.isFinite(value)`: true when the value is neither NaN nor infinity; this API was added in Java 8.

~~~java
double[] values = {
    1.0,
    Double.NaN,
    Double.POSITIVE_INFINITY,
    Double.NEGATIVE_INFINITY
};

for (int i = 0; i < values.length; i++) {
    double value = values[i];
    boolean finite = !Double.isNaN(value)
            && !Double.isInfinite(value);
    System.out.println("finite=" + finite);
}
~~~

In Java 5-compatible code, finiteness can be checked with `!Double.isNaN(value) && !Double.isInfinite(value)`. On JDK 8+, `Double.isFinite(value)` expresses intent directly.

Do not confuse "finite" with "normal": subnormal numbers are still finite. Also do not confuse infinity with NaN; infinity has arithmetic ordering, whereas NaN has its own comparison rules.

## 7. Positive Infinity and Negative Infinity

Infinity can be obtained from Double constants or from operations:

~~~java
double positive = Double.POSITIVE_INFINITY;
double negative = Double.NEGATIVE_INFINITY;

System.out.println(Double.isInfinite(positive)); // true
System.out.println(Double.isInfinite(negative)); // true
System.out.println(positive > 1.0);               // true
System.out.println(negative < -1.0);              // true
~~~

Infinity is signed and participates in certain ordered comparisons:

- Positive infinity is greater than every finite number.
- Negative infinity is less than every finite number.
- Two infinities of the same sign are equal when using the `==` operator.
- Positive infinity differs from negative infinity.

An infinite value may be a valid result of an IEEE 754 operation yet unsuitable for the business data domain. The application needs to decide whether to accept, clamp, or report an error.

## 8. Operations That Produce Infinity or NaN

Some typical cases:

| Operation | Result |
| --- | --- |
| `1.0 / +0.0` | Positive infinity |
| `-1.0 / +0.0` | Negative infinity |
| `1.0 / -0.0` | Negative infinity |
| `0.0 / 0.0` | NaN |
| `Infinity / Infinity` | NaN |
| `Infinity - Infinity` | NaN |
| `0.0 * Infinity` | NaN |
| Very large finite number multiplied by a large factor | May overflow to infinity |

~~~java
System.out.println(1.0 / 0.0); // Infinity
System.out.println(1.0 / -0.0); // -Infinity
System.out.println(0.0 / 0.0); // NaN
System.out.println(Double.POSITIVE_INFINITY
        - Double.POSITIVE_INFINITY); // NaN
~~~

Unlike integer division, double division by zero does not throw `ArithmeticException`; it follows floating-point rules. Therefore, if the application does not want infinity or NaN, explicitly check denominators and results.

## 9. Signed Zero: +0.0 and -0.0

IEEE 754 has two zero representations differing in the sign bit. In Java, both compare equal using the `==` operator:

~~~java
double positiveZero = +0.0;
double negativeZero = -0.0;

System.out.println(positiveZero == negativeZero); // true
System.out.println(positiveZero < negativeZero);  // false
System.out.println(negativeZero < positiveZero);  // false
~~~

Although they compare equal, signed zero can produce different results when used as a denominator:

~~~java
System.out.println(1.0 / positiveZero); // Infinity
System.out.println(1.0 / negativeZero); // -Infinity
~~~

Therefore, do not assume +0.0 and -0.0 are interchangeable in every algorithm. If zero's sign carries meaning, check it via bit representation or an appropriate API.

## 10. Detecting Negative Zero

You can use `Double.doubleToRawLongBits` to read the raw bit pattern:

~~~java
double value = -0.0;

boolean negativeZero =
        Double.doubleToRawLongBits(value)
                == Double.doubleToRawLongBits(-0.0);

System.out.println(negativeZero); // true
~~~

You can use `Double.doubleToLongBits` for zero because this method still preserves the sign bit. The difference between the two APIs mainly matters for NaN: `doubleToLongBits` canonicalizes NaN, whereas `doubleToRawLongBits` attempts to preserve payload bits.

Another way is checking zero and the reciprocal, but taking a reciprocal may be undesirable if the algorithm wants to avoid division. Checking bits directly expresses the goal of detecting signed zero.

## 11. Primitive Comparison, Double.compare, and Double.equals

Three ways of comparing have different semantics:

| Case | Primitive `==` | `Double.compare(a,b)` | `Double.equals` |
| --- | --- | --- | --- |
| Two NaNs | false | 0 | true |
| +0.0 and -0.0 | true | different; -0.0 comes before +0.0 | false |
| Two finite numbers with the same value | true | 0 | true if same value representation per Double rules |
| Two infinities of the same sign | true | 0 | true |

`Double.compare` provides a total order for sorting: NaN is ordered after numeric values, and -0.0 is distinguished from +0.0. `Double.equals` matches wrapper equality, in which all NaNs are treated as equal while the two signed zeros differ.

Choose the comparison according to the goal. Arithmetic comparison, object equality, and sort ordering are not the same contract.

## 12. NaN in Collections and Sorting

When using `Double` as a key or collection element, wrapper semantics can differ from primitives:

~~~java
Double positiveZero = Double.valueOf(+0.0);
Double negativeZero = Double.valueOf(-0.0);
Double nanA = Double.valueOf(Double.NaN);
Double nanB = Double.valueOf(0.0 / 0.0);

System.out.println(positiveZero.equals(negativeZero)); // false
System.out.println(nanA.equals(nanB));                 // true
~~~

A `HashSet<Double>` can hold both +0.0 and -0.0 as two distinct keys, whereas multiple NaN representations are canonicalized in wrapper equality/hash and treated as the same key value.

When sorting with Double's natural ordering, the order follows `Double.compareTo`: negative infinity, finite numbers, -0.0, +0.0, positive infinity, then NaN. If business logic needs to exclude NaN or merge the two signed zeros, normalize data or provide a custom Comparator.

## 13. NaN Payloads and Raw Bit Patterns

IEEE 754 allows multiple NaN bit patterns. Java has two related conversions:

- `Double.doubleToLongBits(value)`: canonicalizes any NaN into a standard NaN representation.
- `Double.doubleToRawLongBits(value)`: returns the raw bit pattern, which may preserve an existing NaN payload.

~~~java
long bits = 0x7ff8000000000001L;
double nan = Double.longBitsToDouble(bits);

long raw = Double.doubleToRawLongBits(nan);
long canonical = Double.doubleToLongBits(nan);

System.out.printf("raw=%016X%n", raw);
System.out.printf("canonical=%016X%n", canonical);
~~~

Do not rely on NaN payloads to store business metadata across operations. The JVM or computations may quiet/canonicalize NaN; arithmetic operations are not guaranteed to preserve payloads as the application expects.

Raw bits are useful for diagnostics, special binary-format serialization, or representation testing. For ordinary application logic, use `Double.isNaN`.

## 14. Normal and Subnormal Boundaries

Double has normal numbers and subnormal numbers. Subnormals fill the gap between zero and the smallest positive normal number, allowing representation of very small values with gradually decreasing relative precision.

Important constants:

- `Double.MIN_VALUE`: smallest non-zero positive double; this is the smallest subnormal, not the smallest magnitude in the absolute-value sense.
- `Double.MIN_NORMAL`: smallest positive normal number; added in Java 6.
- `Double.MAX_VALUE`: largest finite positive number.

~~~java
System.out.println(Double.MIN_VALUE);
System.out.println(Double.MIN_NORMAL);
System.out.println(Double.MAX_VALUE);
~~~

In Java 5, `Double.MIN_NORMAL` did not exist yet; you could use the value per the specification or simply use `Double.MIN_VALUE` and available APIs. In modern code, `MIN_NORMAL` helps clearly distinguish the normal/subnormal boundary.

Do not confuse `Double.MIN_VALUE` with the smallest negative number. It is the non-zero positive number closest to zero; `-Double.MAX_VALUE` is the negative finite end with the largest magnitude.

## 15. Testing Values Near Boundaries with nextAfter

`Math.nextAfter(start, direction)` returns the next floating-point value from start toward direction. This API has existed since Java 6 (not in Java 5) and is useful for creating tests immediately before/after a representation boundary.

~~~java
double belowOne = Math.nextAfter(1.0, 0.0);
double aboveOne = Math.nextAfter(1.0, Double.POSITIVE_INFINITY);

System.out.println(belowOne < 1.0); // true
System.out.println(aboveOne > 1.0); // true
~~~

You can generate adjacent values on both sides of zero, MIN_NORMAL, or MAX_VALUE. This is more accurate than adding an arbitrary epsilon manually, because the spacing between doubles changes with magnitude.

`Math.nextAfter` helps test representation boundaries; it does not replace the epsilon rules of a business algorithm.

## 16. ULP and Precision Near a Value

ULP (unit in the last place) describes the spacing between consecutive floating-point values around a number. `Math.ulp(x)` returns the size of one ULP at x; the API dates from Java 5.

~~~java
double x = 1.0;

System.out.println(Math.ulp(x));
System.out.println(Math.ulp(1000000.0));
System.out.println(Math.ulp(0.0)); // Double.MIN_VALUE
~~~

Representation spacing generally increases with the magnitude of the number. Therefore, a fixed absolute epsilon may be too large near zero and too small at very large values.

When testing errors, choose tolerance based on data scale and algorithm requirements. You can use absolute tolerance near zero, relative tolerance in large value ranges, or ULP-based comparison when evaluating representation distance.

## 17. Overflow and Underflow

Overflow occurs when a result has magnitude exceeding the finite representable range of double; the result may become positive or negative infinity. Underflow occurs when a result is too small to maintain normal precision; it may become subnormal or zero.

~~~java
double overflow = Double.MAX_VALUE * 2.0;
double underflow = Double.MIN_VALUE / 2.0;

System.out.println(overflow);  // Infinity
System.out.println(underflow); // thường là 0.0 do làm tròn
~~~

Not every small result immediately becomes zero: subnormals allow representing a range of values below MIN_NORMAL. When smaller than half the smallest subnormal value, the result may round to zero.

Testing needs values right above/below boundaries to catch algorithms sensitive to overflow/underflow. Do not test only one arbitrary very large or very small number.

## 18. Math.min and Math.max with NaN and Signed Zero

`Math.min` and `Math.max` have special rules:

- If either argument is NaN, the result is NaN.
- If the arguments are +0.0 and -0.0, `Math.min` returns -0.0.
- For the same pair of zeros, `Math.max` returns +0.0.

~~~java
System.out.println(Math.min(Double.NaN, 1.0)); // NaN
System.out.println(Math.max(1.0, Double.NaN)); // NaN

double minZero = Math.min(+0.0, -0.0);
double maxZero = Math.max(+0.0, -0.0);

System.out.println(
        Double.doubleToRawLongBits(minZero)
        == Double.doubleToRawLongBits(-0.0)); // true
System.out.println(
        Double.doubleToRawLongBits(maxZero)
        == Double.doubleToRawLongBits(+0.0)); // true
~~~

If you want to ignore NaN or normalize signed zero, write an explicit policy rather than assuming min/max cleans data automatically.

## 19. Designing Assertions for Special Values

You should not use the same assertion for every kind of double. Choose assertions based on semantics:

| What to Verify | How to Check |
| --- | --- |
| Result must be NaN | `Double.isNaN(actual)` |
| Result must be infinity | `Double.isInfinite(actual)` and check sign |
| Result must be finite | `Double.isFinite(actual)` on Java 8+, or equivalent check |
| Result is +0.0 or -0.0 | Compare raw bits or use reciprocal when appropriate |
| Numeric result is close to expected | Absolute/relative tolerance |
| Bit representation must be identical | Compare `doubleToRawLongBits` per contract |

Example helper for finite values:

The helper below requires both tolerances to be finite and non-negative; relative tolerance is capped at 1.0 so the relative threshold does not exceed the comparison scale. This is the illustrative helper's contract; applications can choose other limits based on the data domain.

~~~java
static boolean nearlyEqual(double actual,
                           double expected,
                           double absoluteTolerance,
                           double relativeTolerance) {
    if (Double.isNaN(absoluteTolerance)
            || Double.isInfinite(absoluteTolerance)
            || absoluteTolerance < 0.0
            || Double.isNaN(relativeTolerance)
            || Double.isInfinite(relativeTolerance)
            || relativeTolerance < 0.0
            || relativeTolerance > 1.0) {
        throw new IllegalArgumentException("Invalid tolerance");
    }
    if (Double.isNaN(actual) || Double.isNaN(expected)) {
        return false;
    }
    if (actual == expected) {
        return true; // Bao gồm cùng infinity và hai signed zero theo số học.
    }
    if (Double.isInfinite(actual) || Double.isInfinite(expected)) {
        return false;
    }

    double scale = Math.max(Math.abs(actual), Math.abs(expected));
    double tolerance = Math.max(
            absoluteTolerance, relativeTolerance * scale);
    return Math.abs(actual - expected) <= tolerance;
}
~~~

This helper is meant for approximate comparison of finite numbers and treats both signed zeros as mathematically equal. If you need to distinguish zero's sign or require bitwise equality, use a separate assertion. Checking NaN/infinity first prevents tolerance from accidentally masking special values.

## 20. Double.isFinite and Java Version Compatibility

`Double.isFinite(double)` was added in Java 8. It returns true when the value is finite, including zero and subnormals.

~~~java
double[] values = {
    0.0,
    -0.0,
    Double.MIN_VALUE,
    Double.MAX_VALUE,
    Double.POSITIVE_INFINITY,
    Double.NaN
};

for (int i = 0; i < values.length; i++) {
    System.out.println(Double.isFinite(values[i]));
}
~~~

If the module needs Java 5 compatibility, replace the call above with:

~~~java
static boolean isFiniteCompat(double value) {
    return !Double.isNaN(value) && !Double.isInfinite(value);
}
~~~

This is an example of checking API versions when studying Java history. Document the project's JDK baseline; do not use Java 8+ APIs in code that must compile with Java 5.

## 21. What Groups Should a Boundary Test Suite Include?

A test suite for double algorithms should typically include:

| Group | Suggested Values | Goal |
| --- | --- | --- |
| Zero | +0.0, -0.0 | Distinguish sign and division |
| NaN | Double.NaN, 0.0/0.0 | Check propagation and validation |
| Infinity | ±Infinity | Check sign, ordering, and overflow |
| Small normal | Double.MIN_NORMAL (Java 6+) | Normal/subnormal boundary |
| Subnormal | Double.MIN_VALUE | Smallest non-zero positive value |
| Large finite | Double.MAX_VALUE | Overflow and precision |
| Next to a boundary | Math.nextAfter(x, direction) (Java 6+) | Test both sides of a value |
| Nearby values | x and x + Math.ulp(x) | Test tolerance/ULP |
| Out-of-domain input | Values making sqrt/log undefined | Check NaN and business errors |

Beyond fixed lists, generate tests from the algorithm's real data domain. For instance, vector normalization algorithms need zero-vector tests; division needs zero and near-zero denominator tests; square-root calculations need small negative tests caused by rounding error.

## 22. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Comparing NaN with == | Always false, even with itself | Use Double.isNaN |
| Thinking NaN is greater than every number | `<`, `>` operations are all false | Check NaN before ordering |
| Thinking infinity is NaN | Mishandling overflow values | Use isInfinite and check sign |
| Merging +0.0 and -0.0 in all contexts | Loses sign affecting division | Check raw bits if sign matters |
| Using Double.MIN_VALUE as smallest normal | Misunderstanding the subnormal region | Distinguish MIN_VALUE and MIN_NORMAL |
| Testing only ordinary finite numbers | Misses overflow/underflow and NaN | Add special and near-boundary tests |
| Using a fixed epsilon for all magnitudes | Tolerance too loose or too tight | Use absolute/relative or ULP per domain |
| Comparing Double wrappers like primitives | Wrong collection equality semantics | Distinguish ==, Double.compare, and equals |
| Relying on NaN payload after operations | Payload may be canonicalized/quieted | Only use raw bits when contract requires it |
| Using Double.isFinite in Java 5 code | Does not compile on older baseline | Use isNaN/isInfinite or raise baseline |
| Thinking double division by zero throws exception | Misses Infinity/NaN | Check results per IEEE 754 |
| Checking only the final result | Cannot find the first step producing a special value | Check invariants at calculation boundaries |

## 23. Practice Exercises

**Exercise 1 — NaN.** Create NaN from Double.NaN and 0.0/0.0. Test ==, !=, <, >, and Double.isNaN. Explain why == cannot be used to detect NaN.

**Exercise 2 — Infinity.** Compute 1.0/+0.0, 1.0/-0.0, -1.0/+0.0, and Double.MAX_VALUE*2.0. Check signs and distinguish infinity from NaN.

**Exercise 3 — Signed zero.** Compare +0.0 and -0.0 using ==, Double.compare, Double.equals, and raw bits. Check the reciprocal of each value.

**Exercise 4 — NaN payload.** Create NaN via Double.longBitsToDouble with a bit pattern, compare doubleToRawLongBits and doubleToLongBits. Do not assume subsequent operations preserve the payload.

**Exercise 5 — Normal and subnormal.** Print Double.MIN_VALUE, Double.MIN_NORMAL, and Double.MAX_VALUE. Use Math.nextAfter to test values adjacent to the normal/subnormal boundary.

**Exercise 6 — ULP.** Compute Math.ulp at 1.0, 1_000_000.0, and 0.0. Compare representation spacing and design an appropriate tolerance.

**Exercise 7 — Overflow/underflow.** Create a multiplication causing overflow and a division causing underflow. Distinguish subnormal from zero and check Double.isFinite.

**Exercise 8 — Collection semantics.** Insert +0.0, -0.0, and multiple NaNs into a HashSet<Double>. Explain wrapper equality/hash and natural ordering.

**Exercise 9 — Math.min/max.** Test min/max with NaN and both signed zeros. Verify the sign bit of the result.

**Exercise 10 — Test helper.** Write an absolute/relative tolerance helper for finite numbers; add separate assertions for NaN, infinity, and signed zero. Run tests with values near zero and very large values.

## 24. Takeaways

- `double` has finite numbers, subnormals, +0.0, -0.0, positive/negative infinity, and NaN.
- Use `Double.isNaN` to detect NaN; do not use the == operator because NaN does not equal itself.
- Use `Double.isInfinite` to detect infinity; distinguish sign and do not merge infinity with NaN.
- +0.0 and -0.0 are equal under `==` but have different sign bits and can yield different division results.
- `Double.compare`, `Double.equals`, and primitive comparison have different semantics with NaN and signed zero.
- `doubleToLongBits` canonicalizes NaN; `doubleToRawLongBits` is for inspecting raw representation.
- `Double.MIN_VALUE` is the smallest positive subnormal; `Double.MIN_NORMAL` is the smallest positive normal (Java 6+).
- `Math.nextAfter` (Java 6+) and `Math.ulp` (Java 5+) are useful for creating near-boundary tests and evaluating representation spacing.
- Overflow can produce infinity; underflow can produce subnormals or zero.
- Use separate assertions for NaN, infinity, signed zero, bit patterns, and approximate comparison; do not use a single tolerance for every value category.
- `Double.isFinite` is available since Java 8; for a Java 5 baseline, use `!Double.isNaN(x) && !Double.isInfinite(x)`.
- Design tests from the real data domain, including special values, near-boundary values, and operations at risk of producing NaN/infinity.
