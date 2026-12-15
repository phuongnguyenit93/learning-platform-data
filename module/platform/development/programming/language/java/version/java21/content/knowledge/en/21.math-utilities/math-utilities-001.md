# Math.clamp and StrictMath.clamp for Clamping Values Within a Range

Java 21 adds **Math.clamp()** and **StrictMath.clamp()** to clamp a value within a range from a lower bound to an upper bound. If the value is less than the lower bound, the method returns the lower bound; if it is greater than the upper bound, the method returns the upper bound; if it is already within the range, the method preserves the value.

These two APIs are useful when clamping percentages, volume levels, page sizes, scores, or when performing a saturating conversion from a **long** value to an **int**. It is important to understand the exact overload types and edge cases such as invalid ranges, NaN, and signed zero.

## 1. Syntax and Behavior

The methods take three parameters:

- **value**: the value to clamp.
- **min**: the allowed lower bound.
- **max**: the allowed upper bound.

The range is inclusive of both endpoints. The result can be described by the following rules:

- If value is less than min, the result is min.
- If value is greater than max, the result is max.
- If value is within the range from min to max, the result is value.

Example:

~~~java
class ClampBasics {
    public static void main(String[] args) {
        int low = Math.clamp(-5, 0, 100);
        int normal = Math.clamp(42, 0, 100);
        int high = Math.clamp(150, 0, 100);

        System.out.println(low);    // 0
        System.out.println(normal); // 42
        System.out.println(high);   // 100
    }
}
~~~

A value equal to min or max is preserved. If min and max are equal, every valid value produces a result equal to that bound.

## 2. Overloads in Java 21

Both Math and StrictMath provide the same four signatures:

| Signature | Return type | Purpose |
|---|---|---|
| **clamp(long value, int min, int max)** | int | Clamps a long within a range with int bounds; can be used to safely convert long to int |
| **clamp(long value, long min, long max)** | long | Clamps a long value within a long range |
| **clamp(float value, float min, float max)** | float | Clamps a float value |
| **clamp(double value, double min, double max)** | double | Clamps a double value |

All of the overloads above were added in Java 21. There is no separate **clamp(int value, int min, int max)** signature. When three int arguments are passed, Java widens the value argument to long and selects the overload that returns int.

~~~java
class ClampOverloads {
    static int clampInt(int value) {
        // Selects clamp(long, int, int); the result is int.
        return Math.clamp(value, 0, 100);
    }

    static long clampLong(long value) {
        return Math.clamp(value, -1_000L, 1_000L);
    }

    static float clampFloat(float value) {
        return Math.clamp(value, 0.0f, 1.0f);
    }

    static double clampDouble(double value) {
        return Math.clamp(value, 0.0, 1.0);
    }
}
~~~

Keep the bound data types consistent. The L suffix makes a literal have type long; the f suffix makes a literal have type float. If you need a long result, use long bounds so the compiler selects the long-long-long overload.

## 3. Using clamp(long, int, int) for Safe long-to-int Conversion

The **clamp(long value, int min, int max)** overload is especially useful when input data is of type long but the target API only accepts int. The result is always within the int range provided by the caller, so overflow does not occur during type narrowing.

~~~java
class SaturatingConversion {
    static int toIntSaturated(long value) {
        return Math.clamp(
                value,
                Integer.MIN_VALUE,
                Integer.MAX_VALUE
        );
    }

    public static void main(String[] args) {
        long importedValue = 3_500_000_000L;

        int safeValue = toIntSaturated(importedValue);
        System.out.println(safeValue); // 2147483647
    }
}
~~~

If the long value exceeds Integer.MAX_VALUE, the result equals Integer.MAX_VALUE; if it is less than Integer.MIN_VALUE, the result equals Integer.MIN_VALUE. Values within the int range are preserved.

Do not cast first and clamp afterward:

~~~java
long value = 3_500_000_000L;

int truncated = (int) value; // High bits are lost; the result is not a saturating clamp.
int safe = Math.clamp(value, Integer.MIN_VALUE, Integer.MAX_VALUE);
~~~

Narrowing cast from long to int does not automatically saturate at the two int bounds. Call clamp on the original long value to avoid data loss before checking the range.

## 4. Application with UI and Configuration Data

A common use case is clamping a percentage or volume value within the range 0 to 100:

~~~java
class PlayerSettings {
    private int volume;

    void setVolume(int requestedVolume) {
        volume = Math.clamp(requestedVolume, 0, 100);
    }

    int volume() {
        return volume;
    }
}
~~~

If the UI sends -10, the volume is set to 0. If it sends 130, the volume is set to 100. If it sends 65, the value 65 is preserved.

Clamp only restricts a value by an arithmetic range. It does not check access permissions, does not validate other business data, and does not replace validation for conditions such as whether an order exists or whether a user has permission to change configuration.

## 5. Clamping float and double Floating-Point Numbers

For floating-point numbers, use the corresponding overload to preserve the data type:

~~~java
class FloatingPointClamp {
    static float normalizeOpacity(float opacity) {
        return Math.clamp(opacity, 0.0f, 1.0f);
    }

    static double normalizeProgress(double progress) {
        return Math.clamp(progress, 0.0, 1.0);
    }

    public static void main(String[] args) {
        System.out.println(normalizeOpacity(-0.2f)); // 0.0
        System.out.println(normalizeOpacity(0.6f));  // 0.6
        System.out.println(normalizeProgress(1.4));  // 1.0
    }
}
~~~

Negative infinity and positive infinity are compared against bounds like ordinary numeric values. With finite bounds, negative infinity is clamped to min and positive infinity is clamped to max.

Clamp does not round numbers, does not convert units, and does not replace NaN with a default value. If you only need to reject NaN, check with **Float.isNaN()** or **Double.isNaN()**. If you only accept finite numbers, use **Float.isFinite()** or **Double.isFinite()** to exclude both NaN and the two infinity values.

## 6. NaN and Signed Zero Cases

The float and double overloads have rules to remember:

| Input or bound | Behavior |
|---|---|
| value is NaN | Result is NaN |
| min is NaN | Throws IllegalArgumentException |
| max is NaN | Throws IllegalArgumentException |
| min is greater than max | Throws IllegalArgumentException |
| min is +0.0 and max is -0.0 | Throws IllegalArgumentException |
| value is -0.0, lower bound is +0.0 | Returns +0.0 |

Java treats **-0.0** as less than **+0.0** in clamp comparisons. This differs from the standard arithmetic equality operator where **-0.0 == +0.0** evaluates to true.

~~~java
class ClampFloatingPointEdges {
    public static void main(String[] args) {
        double value = Math.clamp(-0.0, 0.0, 1.0);

        System.out.println(value); // 0.0
        System.out.println(
                Double.doubleToRawLongBits(value)
                        == Double.doubleToRawLongBits(0.0)
        ); // true: the result is positive zero

        double notANumber = Math.clamp(Double.NaN, 0.0, 1.0);
        System.out.println(Double.isNaN(notANumber)); // true
    }
}
~~~

If data comes from a computation that can produce NaN, do not assume clamp will bring it to min or max. A NaN result can continue propagating into subsequent calculations.

## 7. Invalid Ranges Throw an Exception

The validity condition is **min <= max** according to the rules of the corresponding overload. Clamp does not automatically swap the two bounds when the caller passes them in the wrong order.

~~~java
class InvalidClampRange {
    static int limit(int value, int min, int max) {
        return Math.clamp(value, min, max);
    }

    public static void main(String[] args) {
        limit(50, 100, 0); // Throws IllegalArgumentException
    }
}
~~~

For float and double, in addition to the condition that min is not greater than max, neither bound may be NaN. The bound pair **min = +0.0** and **max = -0.0** is also invalid.

If bounds are configured from a file or request, validate them at the input boundary and report a clear configuration error. You should not catch IllegalArgumentException and silently swap the bound order, as that behavior can hide configuration bugs.

## 8. Math.clamp and StrictMath.clamp

Both **Math** and **StrictMath** have the same four clamp overloads in Java 21 and the same rules for range clamping, NaN handling, signed zero, and invalid bounds.

- Use **Math.clamp()** in ordinary application code; it is the direct and recognizable choice for arithmetic operations.
- Use **StrictMath.clamp()** if the codebase follows a consistent convention of using StrictMath for arithmetic operations.

StrictMath has requirements for bit-for-bit identical results across implementations for certain specified mathematical functions. Clamp simply selects one of the input values based on comparison conditions, and both classes publish the same contract for this operation. There is no need to convert an entire codebase from Math to StrictMath just to clamp a value.

~~~java
class CompareClampApis {
    public static void main(String[] args) {
        double value = 125.0;

        double mathResult = Math.clamp(value, 0.0, 100.0);
        double strictResult = StrictMath.clamp(value, 0.0, 100.0);

        System.out.println(mathResult);   // 100.0
        System.out.println(strictResult); // 100.0
    }
}
~~~

## 9. When Should You Not Use clamp?

Clamp is suitable when you want to keep a value within a closed range. It is not a normalization operation for every kind of data:

| Need | Approach |
|---|---|
| Clamping a percentage within 0..100 | Math.clamp(value, 0, 100) |
| Converting long to int with saturation | Math.clamp(value, Integer.MIN_VALUE, Integer.MAX_VALUE) |
| Checking whether input is a finite number | Double.isFinite(value) or Float.isFinite(value) |
| Normalizing an angle in a 360-degree cycle | Use an appropriate modulo operation; clamp keeps the largest angle at 360 instead of wrapping to 0 |
| Rounding to an integer | Use Math.round(), Math.floor(), or Math.ceil() as required |
| Clamping BigDecimal values | Compare and select bounds using the BigDecimal API; Math.clamp has no BigDecimal overload |

Do not use clamp to mask invalid data. For example, a negative quantity might need to be rejected according to business rules instead of automatically turning into 0.

## 10. Checklist for Using clamp

- [ ] Clearly define the lower and upper bounds of the valid value domain.
- [ ] Use the correct overload for the data type.
- [ ] Remember that the clamp(long, int, int) overload returns int and supports saturating conversion from long to int.
- [ ] Do not cast long to int before clamping.
- [ ] Ensure min <= max.
- [ ] For float/double, handle NaN separately if business rules do not accept it.
- [ ] Understand the signed zero rules of the floating-point overloads.
- [ ] Choose Math or StrictMath according to your codebase convention.
- [ ] Do not confuse clamp with rounding, modulo, or business validation.

## References

- [Java SE 21 API: Math](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html)
- [Java SE 21 API: StrictMath](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StrictMath.html)
- [Java SE 21 API: Float](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Float.html)
- [Java SE 21 API: Double](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Double.html)
