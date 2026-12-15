# The problem of checking numeric conversions before casting

When working with numeric data, a cast can compile and run successfully while still altering the value. For example, casting a large `int` to `byte` can drop high bits; casting a `double` to `int` can discard the fractional part or clamp an out-of-range value to the limits of `int`. These changes typically do not throw an exception, so errors can propagate into downstream calculations and business logic.

Within the language enhancements introduced around Java 23, JEP 455 proposed using `instanceof` and pattern matching to check whether a primitive conversion is exact before receiving the converted value. However, this feature remained in preview through JDK 27, and OpenJDK announced that development has stopped, the next preview is withdrawn, and the feature will be removed from JDK 28. This lesson therefore focuses on how to check value ranges and precision using standard Java; primitive patterns are covered only for historical recognition and usage limits.

## 1. Why check before casting?

Java distinguishes between widening primitive conversions and narrowing primitive conversions. Widening conversions generally move a value to a type with a broader representation range, whereas narrowing conversions may discard information.

| Conversion | Example | Risks to watch out for |
| --- | --- | --- |
| `int` → `long` | `long n = value;` | Every `int` value is represented exactly in `long`. |
| `float` → `double` | `double n = value;` | The `float` value is preserved when represented as `double`. |
| `int` → `float` | `float n = value;` | Low-order significant bits may be lost because `float` has finite precision. |
| `long` → `float` or `double` | `double n = value;` | Precision may be lost even though this is a widening conversion. |
| `int` → `byte`, `short`, `char` | `(byte) value` | High bits may be lost, and sign or magnitude may change. |
| `long` → `int` | `(int) value` | High bits may be lost and the value's sign may flip. |
| `float` or `double` → integral type | `(int) value` | The fractional part is truncated; NaN, infinities, and out-of-range values follow special conversion rules. |
| `double` → `float` | `(float) value` | Precision may be lost, or values may overflow to infinity or underflow to 0. |

The name "widening" does not mean "always exact." For example, a large `int` integer may not be represented exactly as a `float`. When business requirements call for preserving the value, you must consider the exactness of each conversion, not just the target type's name.

### A cast can alter data without reporting an error

```java
int source = 2_345_323;
byte result = (byte) source;

System.out.println(result); // 107
```

`byte` only has a range from `-128` to `127`. When casting an integer to a narrower integer type, Java keeps the low-order bits matching the target type's size. The value `2_345_323` therefore becomes `107`; the program receives neither a `ClassCastException` nor an `ArithmeticException`.

Converting from floating-point to integer can also produce surprises:

```java
System.out.println((int) 2.95);             // 2: truncates toward 0
System.out.println((int) Double.NaN);      // 0
System.out.println((int) Double.POSITIVE_INFINITY); // 2147483647
```

When casting `float` or `double` to `int`/`long`, Java discards the fractional part toward zero; NaN converts to 0; values that are too large or too small saturate to the bounds of the intermediate integer type. If the final target is `byte`, `short`, or `char`, the result undergoes a further narrowing step. Because primitive casts do not automatically throw exceptions when information is lost, checks must happen before the cast.

## 2. What does "safe conversion" mean?

For the problem of checking before casting, you can use this criterion: a conversion is accepted only if the result preserves the information that needs to be retained and does not produce an out-of-range value.

Information can be lost in several ways:

- **Loss of magnitude:** the converted value is far from the original value, such as `1000` becoming `-24` when casting `int` to `byte`.
- **Loss of precision:** low-order significant bits are rounded, such as converting a large `int` to `float`.
- **Loss of range:** the value exceeds the target type's representable limits, potentially getting bit-truncated, saturated, or overflowing to infinity depending on the conversion.
- **Loss of sign:** the result may flip sign; some floating-point conversions must also account for `-0.0` and `+0.0`.
- **Loss of fractional part:** `2.95` converts to `int` as `2`, rather than rounding to the nearest integer.

The check conditions depend on the source and target types. For integer to narrower integer, check the range. For floating-point to integer, check finiteness, fractional part, and range. For decimal numbers that must be preserved exactly, keep data in `BigDecimal` until performing the final conversion.

## 3. Range checking before casting with stable Java

This approach applies across current Java versions without depending on preview features. For example, convert `int` to `byte` only when the value fits within the `byte` range:

```java
static byte toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new ArithmeticException("Value does not fit in byte: " + value);
    }
    return (byte) value;
}

public static void main(String[] args) {
    System.out.println(toByteExact(100));
    // toByteExact(200) throws ArithmeticException
}
```

Integral types provide built-in range constants, so you do not need to hardcode limit numbers:

| Type | Minimum value | Maximum value |
| --- | ---: | ---: |
| `byte` | `Byte.MIN_VALUE` (`-128`) | `Byte.MAX_VALUE` (`127`) |
| `short` | `Short.MIN_VALUE` (`-32768`) | `Short.MAX_VALUE` (`32767`) |
| `char` | `Character.MIN_VALUE` (`0`) | `Character.MAX_VALUE` (`65535`) |
| `int` | `Integer.MIN_VALUE` | `Integer.MAX_VALUE` |
| `long` | `Long.MIN_VALUE` | `Long.MAX_VALUE` |

`char` is a 16-bit unsigned integer type, so when converting from `int` to `char`, check `value >= Character.MIN_VALUE` and `value <= Character.MAX_VALUE`. This condition checks only range; if business logic imposes additional constraints like valid character code points, check those constraints separately.

### Using `Math.toIntExact` for `long` to `int`

The JDK has provided the stable `Math.toIntExact(long)` method since Java 8. The method returns an `int` if the value fits in range and throws `ArithmeticException` on overflow:

```java
long id = 2_000_000_000L;
int compactId = Math.toIntExact(id);

long tooLarge = 3_000_000_000L;
int invalid = Math.toIntExact(tooLarge); // ArithmeticException
```

Use this method instead of manually casting `(int) id` when the program contract requires rejecting unrepresentable values. The name `toIntExact` clearly expresses the intent to preserve the value.

### Checking `double` to `int`

To convert `double` to `int` without losing a fractional part or overflowing the range, check at least four conditions:

1. The value must be finite (`Double.isFinite`), excluding NaN and both infinities.
2. The value must lie within `Integer.MIN_VALUE` to `Integer.MAX_VALUE`.
3. The value must be an integer (`value == Math.rint(value)`).
4. If strict exactness also requires preserving the sign of zero, reject `-0.0`, because converting to an integer type drops the negative sign.

```java
static int toIntExactFromDouble(double value) {
    boolean negativeZero = Double.doubleToRawLongBits(value)
            == Double.doubleToRawLongBits(-0.0d);

    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)
            || negativeZero) {
        throw new ArithmeticException(
                "Value cannot be converted exactly to int: " + value);
    }

    return (int) value;
}

public static void main(String[] args) {
    System.out.println(toIntExactFromDouble(42.0));
    // toIntExactFromDouble(42.75) is rejected for having a fractional part
    // toIntExactFromDouble(1e20) is rejected for exceeding int range
    // toIntExactFromDouble(Double.NaN) is rejected
}
```

Checking `negativeZero` is a strict option when the sign of zero carries meaning in the data domain. If business logic defines `-0.0` as equivalent to `0`, you can omit that specific condition. Do not replace `Math.rint` with `(int) value == value`: casting to `int` inside the check expression can already drop the fractional part or saturate before the condition is evaluated.

## 4. Decimal data: using `Exact` conversions

When data comes from currency, measurements, rates, or decimal string inputs, `BigDecimal` preserves the decimal representation and checks conversions to integer types. The methods `intValueExact`, `longValueExact`, `shortValueExact`, and `byteValueExact` throw `ArithmeticException` if there is a non-zero fractional part or if the value overflows the target type's range.

```java
import java.math.BigDecimal;

BigDecimal quantity = new BigDecimal("125.00");
int count = quantity.intValueExact(); // 125

BigDecimal fractional = new BigDecimal("125.25");
int invalid = fractional.intValueExact(); // ArithmeticException
```

`125.00` is accepted because the numeric value has no non-zero fractional part; `125.25` is rejected because converting to `int` would lose the fractional part. Similarly, `new BigDecimal("3000000000").intValueExact()` is rejected because it exceeds the `int` range.

If the original data is a decimal string, construct `BigDecimal` directly from the string. Avoid calling `new BigDecimal(double)` when you need to preserve the exact decimal value entered by a user, because `double` already stores a binary approximation. If business rules allow rounding, specify the policy explicitly before converting, for example:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("12.75");
int rounded = price.setScale(0, RoundingMode.HALF_UP).intValueExact();
// rounded == 13
```

Rounding is a separate business rule; do not use it to mask a conversion that ought to be rejected.

## 5. When values must be clamped instead of rejected

Some business logic requires forcing a value into an allowed interval. For example, a progress bar always stays within `0..100`, or an audio volume level must lie within a defined range. This is *clamping* (bounding/saturation), which differs from exact conversion.

Since Java 21, `Math.clamp` provides a way to bound values:

```java
long requested = 3_000_000_000L;
int bounded = Math.clamp(requested, Integer.MIN_VALUE, Integer.MAX_VALUE);
// bounded == Integer.MAX_VALUE
```

`Math.clamp` deliberately replaces out-of-range values with the nearest bound. Use it when the business requirement is clamping, not to verify that the original value can convert exactly. If out-of-range data must be treated as an error, use `Math.toIntExact` or check the range and throw an exception.

## 6. Primitive patterns in Java 23 and current status

JEP 455 introduced *Primitive Types in Patterns, instanceof, and switch* as a preview in Java 23. The idea was to allow checking a primitive conversion for exactness directly inside `instanceof` or a `switch` pattern. This is historical/experimental preview syntax; it never became a stable Java feature and has been slated for removal from the JDK.

The following example only illustrates syntax that appeared in preview releases, not syntax to use in current source code:

```java
int input = 100;

if (input instanceof byte value) {
    System.out.println("Valid byte value: " + value);
} else {
    System.out.println("Cannot convert exactly to byte");
}
```

Under this mechanism, `input instanceof byte value` checks whether `input` can be converted to `byte` without losing information. If the check succeeds, the pattern variable `value` holds the converted value. For instance, `100` is accepted, while `200` and `2345323` are rejected. This check differs from casting `(byte) input`, which still produces a value after bit truncation.

### Feature preview lifecycle

| Release | JEP | Status |
| --- | --- | --- |
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| Java 25 | JEP 507 | Third preview |
| Java 26 | JEP 530 | Fourth preview |
| Java 27 | JEP 532 | Fifth preview and final released preview |
| Java 28 | Draft JEP 8393282 (withdrawn) | Sixth preview canceled; feature will be removed and no longer available in JDK 28, even with `--enable-preview` |

Under the OpenJDK decision announced on **09/11/2026**, JDK 27/JEP 532 is the last release containing Primitive Patterns as a preview. Draft JEP **8393282**, planned for a sixth preview, has been withdrawn. Primitive Patterns will be removed from JDK 28 and cannot be re-enabled with `--enable-preview`. Therefore, the commands below are only for reproducing or testing historical code on JDK 27, not setup instructions for JDK 28 or later:

```bash
javac --enable-preview --release 27 PrimitiveCastPreview.java
java --enable-preview PrimitiveCastPreview
```

The announcement also explained that stopping development relates to the evolving numerics design in Project Valhalla: locking down the current definition of exact numeric conversion could be premature while user-defined numeric types are still being researched. Accordingly, treat Primitive Patterns syntax as historical/experimental and do not include it in new source code or libraries that need to support JDK 28 or later. For applications needing numeric conversion checks, continue using the stable APIs and explicit range checks from earlier sections, such as `Math.toIntExact`, `BigDecimal.*ValueExact` methods, `Double.isFinite`, and comparisons against `MIN_VALUE`/`MAX_VALUE` before casting.

## 7. Distinguishing primitive patterns from object pattern matching

Pattern matching for reference types has been stable since Java 16. For example:

```java
Object input = Integer.valueOf(42);

if (input instanceof Integer value) {
    System.out.println(value + 1);
}
```

The snippet above checks whether the object is actually an `Integer` and extracts the underlying value. It does not check whether a `Long`, `Double`, or `Number` can be converted exactly to `int`. These are two different questions:

- `object instanceof Integer value`: checks the runtime type of the object and performs pattern matching for reference types.
- `input instanceof byte value` where `input` is a primitive variable: checks a primitive conversion under the Primitive Patterns preview feature; this syntax is not a stable Java feature.

If an API accepts `Number`, define a conversion policy per data type instead of calling `number.intValue()` by default. `Number.intValue()` can truncate fractions or overflow ranges depending on the implementation class. For `Long`, use `Math.toIntExact(longValue)`; for `BigDecimal`, use `intValueExact()`; for `Double`, check finiteness, fractional part, and range before casting.

## 8. Choosing the check based on business requirements

| Requirement | Suitable approach |
| --- | --- |
| `long` to `int`, must preserve value | `Math.toIntExact(value)` |
| `int` to `byte`, `short`, or `char` | Check `MIN_VALUE`/`MAX_VALUE` of the target type before casting |
| `double` to `int`, must be a whole number in range | Check `Double.isFinite`, fractional part, and range; then cast |
| `BigDecimal` to integral type, no fractional loss or range overflow | `intValueExact`, `longValueExact`, `shortValueExact`, or `byteValueExact` |
| Out-of-range values must be clamped to bounds | `Math.clamp` with business-specified bounds |
| Decimal numbers need rounding | Choose an explicit `RoundingMode` before performing an exact conversion |
| Only need to know if an object is a specific wrapper type | Pattern matching for reference types, such as `instanceof Integer value` |

Do not confuse three distinct behaviors: **exact checking** (rejecting if information is lost), **rounding** (changing the value according to a chosen rule), and **clamping** (bringing out-of-range values to a bound). Each behavior solves a different requirement; picking the wrong one alters business results even though the program runs normally.

Another note: check for overflow right at the operation that produces the value. If two `int` variables are multiplied together and overflow before being assigned to a `long`, casting the result to `long` afterward cannot recover the data:

```java
int a = 100_000;
int b = 100_000;

long wrong = (long) (a * b); // int multiplication already overflowed before casting to long
long correct = (long) a * b; // widen before multiplying
long checked = Math.multiplyExact((long) a, (long) b); // detects if product exceeds long range
```

Choose a sufficiently wide type before computing or use `Math.*Exact` operations when overflow detection is required. Checking casts at the end cannot fix a value that was already wrong from an earlier calculation step.

## 9. Workflow for applying this in code

When processing a numeric value from a file, API, database, or network message, you can apply the following sequence:

1. Identify the actual source type and required target type; distinguish primitives from wrapper objects.
2. Determine whether business logic requires preserving the exact value, rounding, or clamping to a range.
3. Choose the matching check: range check, finiteness and fractional check, or a JDK `Exact` method.
4. Perform the cast only after the conditions pass; if they fail, return an error or handle according to business policy.
5. Test boundary values, values just outside bounds, negative numbers, fractional values, NaN, and infinities if the source type is floating-point.
6. If a preceding calculation can overflow, check the calculation itself with `Math.addExact`, `subtractExact`, `multiplyExact`, or select a sufficiently wide storage type.

In production code, prioritize stable APIs and explicit expression of data policies. Primitive Patterns was an experimental direction to bring exact checking into pattern matching syntax, but development has been halted and the feature removed from JDK 28. The rules around type ranges, precision, `Math.toIntExact`, `BigDecimal.*ValueExact`, and explicit checks remain useful independently of that preview.

## 10. References

- [JEP 455: Primitive Types in Patterns, instanceof, and switch (Preview)](https://openjdk.org/jeps/455) — introduced the feature in Java 23.
- [JEP 488: Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — second preview in Java 24.
- [JEP 507: Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507) — third preview in Java 25.
- [JEP 530: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530) — fourth preview in Java 26.
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — fifth preview in JDK 27.
- [Withdrawing the Primitive Patterns preview feature — Amber Spec Experts email, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html) — confirms JEP 532/JDK 27 is the final released preview, draft JEP 8393282 is withdrawn, and the feature is removed from JDK 28 even with `--enable-preview`.
- [Java SE 27: Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html) — describes the exact conversion concept in the preview.
- [Java Language Specification, Chapter 5: Conversions and Contexts](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html) — widening, narrowing, and primitive casting rules.
- [Math (Java SE 27): `toIntExact` and `clamp`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — stable APIs for checking overflow or clamping ranges.
- [BigDecimal (Java SE 27): `intValueExact`, `longValueExact`, `shortValueExact`, `byteValueExact`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — decimal conversions with loss-of-information checks.
