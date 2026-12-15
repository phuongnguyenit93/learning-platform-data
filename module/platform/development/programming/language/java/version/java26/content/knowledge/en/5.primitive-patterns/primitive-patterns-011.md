# Testing boundary values, NaN, infinity, and signed zero

## 1. Objectives

Primitive patterns allow using primitive types in pattern matching, including with the `instanceof` operator and `switch`. A point requiring thorough testing is whether a conversion between two numeric types preserves all information of the value.

This lab focuses on error-prone cases:

- Values lying right at the boundaries of `byte`, `int`, `long`, and `float`.
- Values immediately outside or right next to a boundary.
- Numbers with fractional parts and numbers not representable exactly in the target type.
- `NaN`, positive infinity, and negative infinity.
- `+0.0` and `-0.0`, which compare equal with `==` yet carry different signs.

The goal is to know how to construct test data, interpret pattern matching results, and distinguish exact conversion checks from ordinary casting.

## 2. Feature status and JDK to use for practice

Primitive Types in Patterns, `instanceof`, and `switch` is a preview feature:

| JDK | JEP | Status |
|---|---|---|
| JDK 23 | JEP 455 | First preview |
| JDK 24 | JEP 488 | Second preview |
| JDK 25 | JEP 507 | Third preview |
| JDK 26 | JEP 530 | Fourth preview |
| JDK 27 | JEP 532 | Fifth preview |

According to Java SE 27 documentation, the feature remains in its fifth preview with no significant changes compared to JDK 26. As of 2026-11-27, JDK 27 is the newer feature release. Under Oracle's roadmap, JDK 26 reached end-of-support in September 2026; use it only if your JDK vendor still supports it. For new experiments, use JDK 27 with its corresponding preview.

Primitive patterns are not yet stable Java syntax for production code requiring long-term compatibility. If an application does not accept preview dependencies, use range checks, `Double.isFinite`, `Double.isNaN`, comparisons, and explicit conversion handling.

## 3. Patterns check exact conversions

### 3.1. Patterns do not perform arbitrary casts

A testing conversion is considered exact if the conversion loses no information and raises no exception. A pattern matches only when the value can convert to the target type exactly.

Example:

~~~java
double value = 42.0d;

if (value instanceof int number) {
    System.out.println("Can use int: " + number);
}
~~~

The value `42.0d` matches the pattern `int number` because converting to `int` yields 42 without losing any information. The pattern variable `number` receives the converted value.

Conversely:

~~~java
double value = 42.5d;

if (value instanceof int number) {
    System.out.println("int value: " + number);
} else {
    System.out.println("Cannot convert exactly to int");
}
~~~

The pattern does not match because casting `42.5d` to `int` drops the fractional part. There is no `ClassCastException`; the `instanceof` expression simply returns `false`.

This differs from a cast:

~~~java
double value = 42.5d;
int truncated = (int) value; // 42
~~~

The cast still executes and silently loses the fractional part. Primitive patterns are designed to verify exactness before passing the converted value into a handling branch.

### 3.2. Information that can be lost

A conversion can lose one or more kinds of information:

| Loss kind | Example |
|---|---|
| Magnitude | `int 1000` converted to `byte` becomes `-24` |
| Precision | `double 0.1` converted to `float` |
| Range | `double 2147483648.0` converted to `int` |
| Sign | `-0.0d` converted to an integral type |

Therefore, checking only that a value falls within a numeric interval is not enough. For example, `0.1d` lies within the range of `float`, yet cannot be represented exactly as a `float`.

## 4. Boundary values of integral types

With a narrowing conversion from `int` to `byte`, the pattern matches only when the value lies in the range `-128..127`.

~~~java
static String asByte(int value) {
    if (value instanceof byte b) {
        return "exact byte: " + b;
    }
    return "outside byte range";
}
~~~

| Source value | `byte b` pattern result | Explanation |
|---:|---|---|
| `-129` | Does not match | Smaller than `Byte.MIN_VALUE` |
| `-128` | Matches | Exact lower boundary |
| `-1` | Matches | Within range |
| `0` | Matches | No information lost |
| `127` | Matches | Exact upper boundary |
| `128` | Does not match | Greater than `Byte.MAX_VALUE` |

The same checking approach applies to `short`, `char`, `int`, and `long`. Note that `char` is a 16-bit unsigned integer type ranging from 0 to 65,535; it has no negative range like `short`.

Example with `int` boundaries:

~~~java
static boolean fitsInt(double value) {
    return value instanceof int number;
}
~~~

| `double` value | Matches `int`? | Reason |
|---:|---|---|
| `-2147483649.0` | No | Smaller than `Integer.MIN_VALUE` |
| `-2147483648.0` | Yes | Exact lower boundary |
| `-2147483648.5` | No | Has fractional part and lies outside boundary |
| `0.0` | Yes | Converts exactly to 0 |
| `12.0` | Yes | Integer within range |
| `12.5` | No | Loses fractional part |
| `2147483647.0` | Yes | Exact upper boundary |
| `2147483648.0` | No | Exceeds `Integer.MAX_VALUE` |

A value right next to a boundary that has a fractional part still fails to match. For example, `Math.nextUp((double) Integer.MAX_VALUE)` is one `double` representation step above the upper boundary; casting to `int` may yield an in-range integer, yet that conversion is not exact.

## 5. NaN and infinity

### 5.1. NaN

`NaN` represents an invalid numeric result per IEEE 754, such as dividing zero by zero:

~~~java
double nan = 0.0d / 0.0d;

System.out.println(nan);                 // NaN
System.out.println(nan == nan);          // false
System.out.println(Double.isNaN(nan));   // true
~~~

Do not use `value == Double.NaN` to test for NaN. Under floating-point rules, NaN is not equal to itself. Use `Double.isNaN(value)` or `Float.isNaN(value)`.

When testing primitive patterns:

- Converting `NaN` to an integral type is not exact. For example, `NaN instanceof int i` does not match.
- Converting `NaN` to another floating-point type is considered exact under testing conversion rules. For example, `Double.NaN instanceof float f` matches.
- A cast `(int) Double.NaN` returns 0, yet the pattern does not match because that result loses the NaN information.

### 5.2. Positive infinity and negative infinity

Infinity can be created using constants or by dividing a non-zero number by zero:

~~~java
double positiveInfinity = Double.POSITIVE_INFINITY;
double negativeInfinity = Double.NEGATIVE_INFINITY;

System.out.println(Double.isInfinite(positiveInfinity)); // true
System.out.println(Double.isInfinite(negativeInfinity)); // true
~~~

Pattern rules:

| Conversion | Result |
|---|---|
| `+Infinity` to `int` or `long` | Inexact |
| `-Infinity` to `int` or `long` | Inexact |
| `+Infinity` to `float` or `double` | Exact |
| `-Infinity` to `float` or `double` | Exact |

Casting infinity to an integral type saturates to the limit of the target type. For instance, `(int) Double.POSITIVE_INFINITY` produces `Integer.MAX_VALUE`; that is not an equivalent value to infinity, so the primitive pattern rejects the conversion.

## 6. Signed zero: +0.0 and -0.0

IEEE 754 has two representations of zero:

- `+0.0`: positive zero.
- `-0.0`: negative zero.

These two values share the same arithmetic magnitude of 0, yet differ in their sign bit. That difference can affect division, math functions, ordering, and type conversions.

~~~java
double positiveZero = 0.0d;
double negativeZero = -0.0d;

System.out.println(positiveZero == negativeZero); // true
System.out.println(1.0d / positiveZero);           // Infinity
System.out.println(1.0d / negativeZero);           // -Infinity
~~~

### 6.1. Why does -0.0 not match integral types?

When converting `+0.0d` to `int`, the result is 0 and no sign information is lost. Hence, the conversion is exact.

When converting `-0.0d` to `int`, the result is also 0, yet the negative sign is lost. Hence, the conversion is considered inexact.

~~~java
double positiveZero = 0.0d;
double negativeZero = -0.0d;

System.out.println(positiveZero instanceof int p); // true
System.out.println(negativeZero instanceof int n); // false
~~~

This is an important edge case when testing boundary values: two values compare equal to 0 with `==`, yet primitive patterns give different results when converting to integral types.

### 6.2. Converting -0.0 to another floating-point type

Conversions between two floating-point types preserve signed zeros and are considered exact:

~~~java
double negativeZero = -0.0d;

if (negativeZero instanceof float f) {
    System.out.println(Float.floatToRawIntBits(f));
    System.out.println(Float.floatToRawIntBits(-0.0f));
}
~~~

Raw bits can be compared to verify the sign:

~~~java
static boolean isNegativeZero(double value) {
    return Double.doubleToRawLongBits(value)
            == Double.doubleToRawLongBits(-0.0d);
}
~~~

Do not use `value == 0.0d` alone if business logic needs to distinguish the two signs. That expression returns `true` for both `+0.0` and `-0.0`.

## 7. Testing zero, NaN, and infinity in switch

JDK 26 allows `switch` to accept selectors of types `float`, `double`, `long`, `boolean`, and their corresponding boxed types. This remains part of the JEP 530 preview.

`when` guards can be used to classify values:

~~~java
static String classify(double value) {
    return switch (value) {
        case double n when Double.isNaN(n) -> "NaN";
        case double n when n == Double.POSITIVE_INFINITY -> "+Infinity";
        case double n when n == Double.NEGATIVE_INFINITY -> "-Infinity";
        case double n when isNegativeZero(n) -> "-0.0";
        case double n when n == 0.0d -> "+0.0";
        case double n -> "finite non-zero";
    };
}
~~~

In this example, guarded branches are tested in order. The final branch `case double n` catches all remaining `double` values. The guard `isNegativeZero` uses the sign bit to separate `-0.0` from `+0.0`.

### 7.1. Constant cases distinguish the two zeros

For floating-point constant cases, `switch` uses representation equivalence. Thus, the following two cases are distinct:

~~~java
switch (value) {
    case -0.0d -> System.out.println("Negative zero (-0.0)");
    case  0.0d -> System.out.println("Positive zero (+0.0)");
    default -> System.out.println("Other value");
}
~~~

This differs from the `==` operator, which treats `-0.0d == 0.0d` as `true`.

NaN constant cases have a special rule: all NaN bit patterns are considered equivalent for case matching purposes. You can write:

~~~java
final double NAN = Double.NaN;

switch (value) {
    case NAN -> System.out.println("NaN");
    default -> System.out.println("Not NaN");
}
~~~

Multiple case labels cannot be used to distinguish different NaN payloads. If you need bit-level payload diagnostics, read `Double.doubleToRawLongBits(value)`; do not infer from that result that primitive patterns distinguish NaN payloads.

## 8. Complete lab example

Create the file `PrimitiveBoundaryLab.java`. The program tests exact conversions, boundary values, NaN, infinity, both zeros, and classification using switch.

~~~java
public class PrimitiveBoundaryLab {
    private static final long NEGATIVE_ZERO_BITS =
            Double.doubleToRawLongBits(-0.0d);

    private static boolean exactToByte(int value) {
        return value instanceof byte converted;
    }

    private static boolean exactToInt(double value) {
        return value instanceof int converted;
    }

    private static boolean exactToLong(double value) {
        return value instanceof long converted;
    }

    private static boolean exactToFloat(double value) {
        return value instanceof float converted;
    }

    private static boolean exactToDouble(float value) {
        return value instanceof double converted;
    }

    private static boolean negativeZeroPreserved(float value) {
        if (value instanceof double widened) {
            return Double.doubleToRawLongBits(widened)
                    == NEGATIVE_ZERO_BITS;
        }
        return false;
    }

    private static boolean negativeZeroPreserved(double value) {
        if (value instanceof float narrowed) {
            return Float.floatToRawIntBits(narrowed)
                    == Float.floatToRawIntBits(-0.0f);
        }
        return false;
    }

    private static boolean isNegativeZero(double value) {
        return Double.doubleToRawLongBits(value) == NEGATIVE_ZERO_BITS;
    }

    private static String classifyWithPatterns(double value) {
        return switch (value) {
            case double n when Double.isNaN(n) -> "NaN";
            case double n when n == Double.POSITIVE_INFINITY -> "+Infinity";
            case double n when n == Double.NEGATIVE_INFINITY -> "-Infinity";
            case double n when isNegativeZero(n) -> "-0.0";
            case double n when n == 0.0d -> "+0.0";
            case double n -> "finite non-zero";
        };
    }

    private static String classifyWithConstants(double value) {
        final double NEG_INF = Double.NEGATIVE_INFINITY;
        final double POS_INF = Double.POSITIVE_INFINITY;
        final double NAN = Double.NaN;

        return switch (value) {
            case NEG_INF -> "-Infinity";
            case -0.0d -> "-0.0";
            case 0.0d -> "+0.0";
            case POS_INF -> "+Infinity";
            case NAN -> "NaN";
            default -> "finite non-zero";
        };
    }

    private static void check(String name, boolean expected, boolean actual) {
        if (expected != actual) {
            throw new AssertionError(
                    name + ": expected " + expected + ", got " + actual
            );
        }
        System.out.println("PASS: " + name);
    }

    private static void check(
            String name,
            String expected,
            String actual
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    name + ": expected " + expected + ", got " + actual
            );
        }
        System.out.println("PASS: " + name);
    }

    public static void main(String[] args) {
        double positiveZero = 0.0d;
        double negativeZero = -0.0d;
        double nan = Double.NaN;
        double positiveInfinity = Double.POSITIVE_INFINITY;
        double negativeInfinity = Double.NEGATIVE_INFINITY;

        // Signed zero when converting to integral types.
        check("+0.0 -> int", true, exactToInt(positiveZero));
        check("-0.0 -> int", false, exactToInt(negativeZero));
        check("+0.0 == -0.0", true, positiveZero == negativeZero);

        // NaN and infinity cannot convert exactly to integral types.
        check("NaN -> int", false, exactToInt(nan));
        check("+Infinity -> int", false, exactToInt(positiveInfinity));
        check("-Infinity -> int", false, exactToInt(negativeInfinity));

        // Integral values and int boundaries.
        check("12.0 -> int", true, exactToInt(12.0d));
        check("12.5 -> int", false, exactToInt(12.5d));
        check("Integer.MIN_VALUE", true,
                exactToInt((double) Integer.MIN_VALUE));
        check("Integer.MAX_VALUE", true,
                exactToInt((double) Integer.MAX_VALUE));
        check("Above Integer.MAX_VALUE", false,
                exactToInt(2147483648.0d));
        check("Below Integer.MIN_VALUE", false,
                exactToInt(-2147483649.0d));

        // long boundaries within double range.
        check("Long.MIN_VALUE represented as double", true,
                exactToLong(-0x1.0p63));
        check("2^63 is outside long", false,
                exactToLong(0x1.0p63));
        check("Largest double below 2^63", true,
                exactToLong(Math.nextDown(0x1.0p63)));

        // byte boundaries.
        check("Byte.MIN_VALUE", true, exactToByte(-128));
        check("Byte.MAX_VALUE", true, exactToByte(127));
        check("Below byte range", false, exactToByte(-129));
        check("Above byte range", false, exactToByte(128));

        // Converting double to float.
        check("1.5 -> float", true, exactToFloat(1.5d));
        check("0.1 -> float", false, exactToFloat(0.1d));
        check("Float.MAX_VALUE -> float", true,
                exactToFloat((double) Float.MAX_VALUE));
        check("Next double above Float.MAX_VALUE", false,
                exactToFloat(Math.nextUp((double) Float.MAX_VALUE)));
        check("Float.MIN_VALUE -> float", true,
                exactToFloat((double) Float.MIN_VALUE));
        check("Double.MIN_VALUE -> float", false,
                exactToFloat(Double.MIN_VALUE));

        // Special values when converting between floating-point types.
        check("NaN -> float", true, exactToFloat(nan));
        check("+Infinity -> float", true,
                exactToFloat(positiveInfinity));
        check("-Infinity -> float", true,
                exactToFloat(negativeInfinity));
        check("-0.0 double -> float", true,
                exactToFloat(negativeZero));
        check("-0.0 double -> float preserves sign", true,
                negativeZeroPreserved(negativeZero));

        // Every float value converts exactly to double.
        check("-0.0 float -> double preserves sign", true,
                negativeZeroPreserved(-0.0f));
        check("NaN float -> double", true, exactToDouble(Float.NaN));
        check("+Infinity float -> double", true,
                exactToDouble(Float.POSITIVE_INFINITY));

        // Pattern switch and constant case switch.
        check("Pattern switch -0.0", "-0.0",
                classifyWithPatterns(negativeZero));
        check("Pattern switch +0.0", "+0.0",
                classifyWithPatterns(positiveZero));
        check("Constant switch -0.0", "-0.0",
                classifyWithConstants(negativeZero));
        check("Constant switch +0.0", "+0.0",
                classifyWithConstants(positiveZero));
        check("Pattern switch NaN", "NaN", classifyWithPatterns(nan));
        check("Constant switch NaN", "NaN", classifyWithConstants(nan));
        check("Pattern switch +Infinity", "+Infinity",
                classifyWithPatterns(positiveInfinity));
        check("Pattern switch -Infinity", "-Infinity",
                classifyWithPatterns(negativeInfinity));

        double nanWithPayload = Double.longBitsToDouble(
                0x7ff8000000000001L
        );
        check("NaN payload matches NaN case", "NaN",
                classifyWithConstants(nanWithPayload));

        System.out.println("All checks completed.");
    }
}
~~~

### 8.1. Compiling and running

JDK 26:

~~~bash
javac --release 26 --enable-preview -d out PrimitiveBoundaryLab.java
java --enable-preview -cp out PrimitiveBoundaryLab
~~~

JDK 27:

~~~bash
javac --release 27 --enable-preview -d out PrimitiveBoundaryLab.java
java --enable-preview -cp out PrimitiveBoundaryLab
~~~

Preview must be enabled at both compile and run steps. No incubator modules are required. If using an IDE, set the corresponding language level to `26 (Preview)` or `27 (Preview)`.

If the compiler reports errors on primitive patterns, first verify that the compiler and runtime are on the same version, then check the `--enable-preview` flag. Do not use `--release 25` for code containing primitive patterns.

## 9. Common testing mistakes

| Error-prone check | Problem | Proper approach |
|---|---|---|
| `value == Double.NaN` | Always returns false | Use `Double.isNaN(value)` |
| `positiveZero == negativeZero` | Returns true and fails to distinguish signs | Use `Double.doubleToRawLongBits` or switch constant cases |
| Checking only `value >= Integer.MIN_VALUE && value <= Integer.MAX_VALUE` | Fails to properly exclude fractional parts, NaN, or infinity | Use primitive patterns to test exact conversions |
| Casting and checking back via reverse cast | Can mask information loss | Use testing conversions via patterns |
| Using `Double.isInfinite` to catch all non-finite values | Misses NaN | Use `Double.isFinite` or combine `isNaN` and `isInfinite` |
| Testing only typical numbers like 0, 1, 10 | Fails to catch bugs at boundaries or special cases | Test MIN/MAX, adjacent values, NaN, ±Infinity, and ±0.0 |

In particular, do not test a `double -> float` conversion solely by checking whether it lies within `Float.MIN_VALUE..Float.MAX_VALUE`. A value within range can still lose precision when rounded.

## 10. Test suite design checklist

When testing primitive patterns for floating-point data, cover at minimum:

- Exact integers and numbers with fractional parts.
- Values right at the lower and upper boundaries of the target type.
- Values immediately outside boundaries using `Math.nextUp` or `Math.nextDown`.
- Positive zero and negative zero.
- Default NaN and NaN with distinct payloads if the application processes data at the bit level.
- Positive infinity and negative infinity.
- Very small finite values that may underflow when converted to `float`.
- Very large finite values that may overflow to infinity when converted to `float`.
- Pattern results, pattern variable values, and behavior of the corresponding cast.
- Compiling and running with the exact preview JDK being tested.

If data originates from JSON, databases, message brokers, or external APIs, create test fixtures for special values rather than assuming every serializer can represent NaN or Infinity. Standard JSON lacks NaN and Infinity literals; adapters may reject them, convert them to null, or encode them using custom conventions.

## 11. Conclusion

Primitive patterns test whether a conversion is exact before passing a value into a handling branch. For integral types, this prevents range overflow or sign flips. For floating-point numbers, attention must be paid to precision, NaN, infinity, and the sign of zero.

Cases worth remembering:

- `+0.0` converts to integral types exactly; `-0.0` does not because the sign is lost.
- NaN and infinity do not convert exactly to integral types, whereas conversions between floating-point types are considered exact under testing conversion rules.
- Converting `double` to `float` can lose precision or range even when the number is finite.
- Floating-point switch cases distinguish `-0.0` and `+0.0`; all NaN payloads are treated as equivalent for case matching.
- Primitive Types in Patterns remains preview in JDK 27. Use only in controlled experiments until the feature becomes permanent.

## Official references

- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530)
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532)
- [Primitive Types in Patterns, instanceof, and switch — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [Safe Casting with instanceof and switch — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html)
- [Switch Expressions and Statements — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html)
- [ExactConversionsSupport — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/runtime/ExactConversionsSupport.html)
- [Primitive Types in Patterns JLS Preview Specification — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
