# NaN, Signed Zero, and min/max Bounds Checking in clamp

Java 21 adds **Math.clamp** overloads to clamp a value within the range from **min** to **max**. For integers, this operation is straightforward: a value smaller than the lower bound is raised to min, a value larger than the upper bound is lowered to max, and a value inside the range is preserved.

With **float** and **double**, two additional special cases of IEEE 754 floating-point numbers require attention: NaN (Not a Number) and signed zero (**+0.0**, **-0.0**). **Math.clamp** defines specific rules for them: NaN in the value position propagates to the result, NaN in a bound is rejected, and -0.0 is considered less than +0.0. Understanding these rules prevents bugs when validating measurements, coordinates, ratios, volume levels, or numeric values coming from external systems.

## 1. Math.clamp in Java 21

The official overloads:

```java
long Math.clamp(long value, long min, long max)
int Math.clamp(long value, int min, int max)
float Math.clamp(float value, float min, float max)
double Math.clamp(double value, double min, double max)
```

Java SE 21 does not declare a separate overload with three int parameters. When three int arguments are passed, the call resolves to the `clamp(long value, int min, int max)` overload by widening the value argument; the return type remains int.

The method clamps value to the closed interval [min, max]:

- If value is less than min, returns min.
- If value is greater than max, returns max.
- If value is within the interval, returns value itself.
- If min is greater than max, throws **IllegalArgumentException**.

Basic example:

```java
int pageSize = Math.clamp(250, 1, 100);   // 100
int retries = Math.clamp(-3, 0, 5);      // 0
int percentage = Math.clamp(75, 0, 100); // 75
```

Both bounds are considered inclusive. If value equals min or max, that value is preserved. If min equals max, every valid numeric value is clamped to that single bound.

**Math.clamp** was added in Java 21, so it can be used directly in Java 21 source code without external libraries.

## 2. Checking min and max Bounds

The two bounds must form a valid range before applying clamp. For integer types, the validity condition is that min is less than or equal to max.

```java
static int bounded(int value, int min, int max) {
    return Math.clamp(value, min, max);
}
```

If the caller passes min greater than max, the method throws **IllegalArgumentException**; it does not swap the two bounds automatically.

```java
int result = Math.clamp(10, 100, 0);
// IllegalArgumentException because min > max
```

You should not silently swap min and max if bound order reflects business configuration. For example, min greater than max may be a configuration error that should be detected early rather than hidden.

### 2.1. Validating a range before processing multiple values

If a range is used repeatedly, validate the bounds when constructing the configuration:

```java
record IntRange(int min, int max) {
    IntRange {
        if (min > max) {
            throw new IllegalArgumentException(
                    "min must be less than or equal to max");
        }
    }

    int clamp(int value) {
        return Math.clamp(value, min, max);
    }
}
```

This approach guarantees that an IntRange object always represents a valid range. Code using the range does not need to repeat the same configuration check.

For float and double, bound validation also requires the NaN and signed zero rules presented in the following sections.

## 3. What is NaN?

NaN is a floating-point value representing a result that is not an ordinary ordered real number. NaN can arise from operations that have no valid numeric result:

```java
double a = 0.0 / 0.0;
double b = Math.sqrt(-1.0);

System.out.println(Double.isNaN(a)); // true
System.out.println(Double.isNaN(b)); // true
```

NaN has several important characteristics:

- NaN == NaN evaluates to false.
- Comparisons `<`, `>`, `<=`, `>=` with NaN all evaluate to false.
- Double.isNaN(value) and Float.isNaN(value) are the explicit ways to check for it.
- NaN does not represent a value smaller or larger than other numbers; it has no ordinary arithmetic ordering.

Therefore, normal comparison operators cannot be used to test for NaN. For example:

```java
double value = Double.NaN;

if (value < 0.0) {
    // Does not execute
} else if (value > 1.0) {
    // Also does not execute
} else {
    // This branch executes, yet value is still NaN.
}
```

This is why you need to understand the specific NaN rules of Math.clamp rather than inferring behavior solely from comparison operators.

## 4. NaN in value vs. NaN in Bounds

For the Math.clamp(float, float, float) and Math.clamp(double, double, double) overloads, Java specifies two distinct cases:

| NaN position | Behavior |
|---|---|
| value is NaN | Result is NaN |
| min is NaN | Throws IllegalArgumentException |
| max is NaN | Throws IllegalArgumentException |

Example with NaN in value:

```java
double result = Math.clamp(Double.NaN, 0.0, 1.0);

System.out.println(Double.isNaN(result)); // true
```

The method does not replace NaN with min or max. If NaN means invalid or missing input data, the application must decide its own handling policy.

Example with NaN in a bound:

```java
double result = Math.clamp(0.5, Double.NaN, 1.0);
// IllegalArgumentException
```

A NaN bound cannot define a valid numeric interval, so it is rejected. Likewise, max = Double.NaN also throws IllegalArgumentException.

### 4.1. Check NaN beforehand or let clamp handle it?

If business logic wants to preserve the meaning "NaN is an undetermined result", you can let Math.clamp pass NaN through.

If business logic requires data to be a valid number, check beforehand:

```java
static double clampMeasurement(double value) {
    if (Double.isNaN(value)) {
        throw new IllegalArgumentException(
                "Measurement value must not be NaN");
    }

    return Math.clamp(value, 0.0, 100.0);
}
```

If you also need to exclude infinity, use Double.isFinite(value):

```java
if (!Double.isFinite(value)) {
    throw new IllegalArgumentException(
            "Value must be finite");
}
```

Math.clamp allows value to be infinite and will clamp it to the finite bound if the clamping range is finite. Whether to accept infinity is a business decision, not a default enforced by clamp.

## 5. Signed Zero: +0.0 and -0.0

IEEE 754 has two representations of zero:

- **+0.0**: zero with a positive sign.
- **-0.0**: zero with a negative sign.

These two values are equal under the `==` operator:

```java
System.out.println(+0.0 == -0.0); // true
```

However, they can produce different results in certain operations:

```java
System.out.println(1.0 / +0.0); // Infinity
System.out.println(1.0 / -0.0); // -Infinity
```

Therefore, you should not assume that the two signed zeros are always interchangeable. In floating-point processing, the sign of zero can carry information about direction or the result of an earlier calculation.

### 5.1. Comparing signed zeros

Basic arithmetic comparisons treat +0.0 and -0.0 as equal:

```java
System.out.println(-0.0 == +0.0); // true
System.out.println(-0.0 < +0.0);  // false
System.out.println(-0.0 > +0.0);  // false
```

However, Double.compare distinguishes their ordering:

```java
System.out.println(Double.compare(-0.0, +0.0) < 0); // true
```

Math.clamp also treats -0.0 as less than +0.0, following the rule stated in the Java 21 API. This is an important difference compared to writing clamp manually with `<` and `>` operators.

## 6. How Signed Zero Affects clamp Results

Example from the Java API:

```java
double result = Math.clamp(-0.0, 0.0, 1.0);

System.out.println(result); // 0.0
```

Even though `-0.0 == +0.0` is true, Math.clamp treats -0.0 as less than the lower bound +0.0, so it returns the lower bound +0.0.

Example in the opposite direction:

```java
double result = Math.clamp(+0.0, -1.0, -0.0);

System.out.println(result); // -0.0
```

Here +0.0 is greater than the upper bound -0.0, so the result is -0.0.

Some representative cases:

| Call | Result |
|---|---|
| Math.clamp(-0.0, -0.0, +0.0) | -0.0 |
| Math.clamp(+0.0, -0.0, +0.0) | +0.0 |
| Math.clamp(-0.0, +0.0, 1.0) | +0.0 |
| Math.clamp(+0.0, -1.0, -0.0) | -0.0 |
| Math.clamp(-0.0, -0.0, -0.0) | -0.0 |

If min = +0.0 and max = -0.0, the interval is inverted under Math.clamp's signed-zero ordering, so the method throws IllegalArgumentException. This can be surprising if you only check using `min > max`, because standard primitive comparison does not consider +0.0 greater than -0.0.

## 7. Checking the Sign of Zero in Code

Printing values with System.out.println may not be sufficient to verify every case accurately. You can use Double.doubleToRawLongBits to inspect the sign bit of a double.

```java
static void printZeroSign(double value) {
    long bits = Double.doubleToRawLongBits(value);

    if (value == 0.0) {
        System.out.println(
                bits < 0 ? "negative zero" : "positive zero");
    } else {
        System.out.println(value);
    }
}

public static void main(String[] args) {
    printZeroSign(Math.clamp(-0.0, 0.0, 1.0));
    printZeroSign(Math.clamp(+0.0, -1.0, -0.0));
}
```

The highest bit of a double representation is the sign bit. For zero:

- +0.0 has bit pattern 0x0000000000000000.
- -0.0 has bit pattern 0x8000000000000000.

For float, use Float.floatToRawIntBits to check the corresponding sign bit. Bit-level checking is appropriate when you need to verify zero-sign preservation in an algorithm or when writing tests for numerical libraries.

## 8. Infinity and Boundary Values

Math.clamp also handles Double.POSITIVE_INFINITY, Double.NEGATIVE_INFINITY, and float infinities.

If the clamping range is finite:

```java
double upper = Math.clamp(
        Double.POSITIVE_INFINITY, -10.0, 10.0); // 10.0

double lower = Math.clamp(
        Double.NEGATIVE_INFINITY, -10.0, 10.0); // -10.0
```

If the bounds are also infinite, they can still form a valid range:

```java
double value = Math.clamp(
        5.0,
        Double.NEGATIVE_INFINITY,
        Double.POSITIVE_INFINITY
); // 5.0
```

The distinction to keep in mind is that NaN has no arithmetic order to act as a bound, whereas infinity is an ordered value and can be used as a bound. If the application only accepts finite numbers, check Double.isFinite or Float.isFinite before clamping.

## 9. Special min/max Checks for float and double

For floating-point types, Math.clamp throws IllegalArgumentException if:

- min is NaN.
- max is NaN.
- min is greater than max according to the ordering applied by Math.clamp.
- min is +0.0 and max is -0.0.

Examples:

```java
Math.clamp(0.5, Double.NaN, 1.0); // IllegalArgumentException
Math.clamp(0.5, 0.0, Double.NaN); // IllegalArgumentException
Math.clamp(0.5, 2.0, 1.0);        // IllegalArgumentException
Math.clamp(0.0, +0.0, -0.0);      // IllegalArgumentException
```

Bounds min and max should be validated as soon as configuration is received. In particular, do not rely solely on `min > max` to catch a signed zero pair, because primitive comparison treats the two zeros as equal.

Example validation helper:

```java
static void validateBounds(double min, double max) {
    if (Double.isNaN(min) || Double.isNaN(max)) {
        throw new IllegalArgumentException(
                "Bounds must not be NaN");
    }

    if (Double.compare(min, max) > 0) {
        throw new IllegalArgumentException(
                "min must be less than or equal to max");
    }
}
```

Double.compare distinguishes -0.0 and +0.0, so it detects the case where min = +0.0, max = -0.0. Even so, if you only need to clamp values, prefer calling Math.clamp directly to rely on the exact API contract; a separate validation helper is useful when you want to report configuration errors early or attach business context to the error message.

## 10. Integer Clamping and MIN_VALUE, MAX_VALUE Bounds

For int and long, min/max bounds are checked using ordinary integer ordering. Applications often need to bring a long value into the representable range of int.

Direct casting can overflow and change the value:

```java
long raw = 5_000_000_000L;
int narrowed = (int) raw; // Overflows according to narrowing conversion rules
```

Java 21 provides the Math.clamp(long value, int min, int max) overload to safely clamp and return an int:

```java
long raw = 5_000_000_000L;

int safe = Math.clamp(
        raw,
        Integer.MIN_VALUE,
        Integer.MAX_VALUE
);

System.out.println(safe); // Integer.MAX_VALUE
```

If raw is less than Integer.MIN_VALUE, the result is Integer.MIN_VALUE. If it is greater than Integer.MAX_VALUE, the result is Integer.MAX_VALUE. If it lies within the int range, the value is preserved and converted to int without data loss.

This is a saturating conversion: out-of-range values are brought to the nearest boundary. It differs from a narrowing cast, which keeps the low-order bits and can produce a number far from the original value.

### 10.1. Clamp does not replace overflow checks in calculations

Math.clamp bounds an already computed result; it does not automatically detect overflow that happened before the call.

```java
int total = current + increment;
int bounded = Math.clamp(total, 0, 100);
```

If the addition `current + increment` has already overflowed, clamp only receives that overflowed int value and clamps it. When you need to detect overflow, use Math.addExact:

```java
int total = Math.addExact(current, increment);
int bounded = Math.clamp(total, 0, 100);
```

Keep the two responsibilities separate: addExact checks whether an arithmetic operation exceeds the representable range; clamp applies a business boundary to a valid value.

## 11. Why Not Write clamp Manually Using Comparison Operators?

A commonly seen pattern:

```java
static double clampManually(
        double value, double min, double max) {
    if (value < min) {
        return min;
    }
    if (value > max) {
        return max;
    }
    return value;
}
```

This implementation is not fully equivalent to Math.clamp:

- If value is NaN, both comparisons are false and the method returns NaN; this part appears to match.
- If min or max is NaN, the method does not report a configuration error like Math.clamp does.
- If min = +0.0 and max = -0.0, ordinary comparisons do not recognize the inverted range.
- When value is a signed zero, ordinary comparisons do not enforce the special ordering of Math.clamp.

If you replace it with `Math.max(min, Math.min(value, max))`, you still need to validate the bounds yourself. Math.min and Math.max have their own NaN/signed-zero rules, but they do not enforce the interval validation contract of Math.clamp.

Since Java 21 already provides a standard API for this operation, prefer Math.clamp so the code expresses intent clearly and obeys every edge case accurately.

## 12. Comprehensive Example: Normalizing Sensor Values

Suppose a sensor returns a temperature as a double. The application only displays values from -40 to 125 degrees Celsius. Finite or infinite values can be clamped into that range, but how NaN is handled must be decided explicitly:

```java
static double displayTemperature(double raw) {
    if (Double.isNaN(raw)) {
        throw new IllegalArgumentException(
                "Sensor did not return a valid temperature");
    }

    return Math.clamp(raw, -40.0, 125.0);
}
```

Here:

- Values below -40 are brought to -40.
- Values above 125 are brought to 125.
- Values within the range are preserved.
- NaN is rejected according to application policy.
- If infinity must also be rejected, add a Double.isFinite(raw) check.

Not every domain should clamp out-of-range data. In safety alert systems, an out-of-threshold value may be a fault signal that must be preserved or trigger an alert rather than being clamped to look like a normal value. Choose clamp according to your business goals.

## 13. Common Mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Assuming NaN is always clamped to min or max | NaN has no arithmetic ordering | Check your NaN policy; Math.clamp returns NaN if value is NaN |
| Passing NaN as min or max | A NaN bound cannot define a valid range | Validate bounds and reject NaN |
| Assuming -0.0 and +0.0 behave identically in all cases | Primitive equality does not distinguish zero signs, but Math.clamp has a specific ordering | Follow the API's signed zero rules; inspect bits if needed |
| Checking `min > max` only with the `>` operator | Misses the inverted `+0.0, -0.0` bound pair | Use Math.clamp or Double.compare when validating |
| Casting long to int before clamping | Narrowing conversion can overflow | Use Math.clamp(long, int, int) |
| Assuming clamp detects overflow in an earlier calculation | Clamp only receives the already computed value | Use Math.addExact, multiplyExact when overflow checking is needed |
| Using clamp to hide all out-of-range data | Can mask sensor faults or business errors | Decide clearly when to clamp vs. when to reject or alert |

## 14. Usage Guidelines in Java 21

When using Math.clamp, verify these points in order:

1. Choose the right overload for your input types and required return type.
2. Ensure min <= max; for float/double, remember the signed zero rules as well.
3. Define the policy for NaN in value: pass it through or reject it at the business layer.
4. Do not use NaN as a bound; the API throws IllegalArgumentException.
5. Decide whether to allow infinity or restrict to finite values only.
6. Use the clamp(long, int, int) overload when safely clamping before converting long to int.
7. Use Math.addExact or dedicated overflow-checking APIs if the expression producing value can overflow before clamping.
8. Inspect signed zero using Double.doubleToRawLongBits or Float.floatToRawIntBits when the sign of zero is significant.

Math.clamp clamps values consistently, but NaN, signed zero, and min/max bounds still must be understood properly. For integers, the focus is on valid intervals and overflow prior to clamping. For float/double, you also need a policy for NaN, infinity, and the `-0.0 < +0.0` ordering. Applying these rules properly ensures reliable numeric handling in Java 21 and current JDKs.

## References

- [Oracle Java SE 21 API — Math.clamp](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html#clamp(double,double,double))
- [Oracle Java SE 21 API — Double: Floating-point Equality, Equivalence, and Comparison](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Double.html)
- [Oracle Java SE 21 API — Float](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Float.html)
