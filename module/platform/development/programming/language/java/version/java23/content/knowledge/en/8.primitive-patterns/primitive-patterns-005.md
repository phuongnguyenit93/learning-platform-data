# `instanceof` between numeric types and exact representation

Java extended `instanceof` to test whether a primitive value can convert to another primitive type without losing information. This is a way to check whether a numeric conversion is safe for **the specific value under inspection**, before using the converted result.

**Current status: OpenJDK has stopped development of this feature.** JDK 27 (JEP 532, fifth preview) is the last release that shipped this feature. In an announcement on 2026-11-09, the OpenJDK team stated that draft JEP 8393282, intended as the sixth preview, will be withdrawn and Primitive Patterns will be removed from JDK 28, even with `--enable-preview`. Therefore, treat the syntax in this article as historical/experimental knowledge for reading or maintaining JDK 23–27 code; prefer the stable numeric checks and conversions presented in later sections for new code.

## Recommendations for new code

Do not build new code on primitive `instanceof` patterns. Use stable APIs and checks tailored to each pair of types:

- `int` to `byte`: check `Byte.MIN_VALUE` and `Byte.MAX_VALUE` before casting.
- `long` to `int`: use `Math.toIntExact(value)` to detect range overflow.
- `BigDecimal` to integral types: use `intValueExact()`, `longValueExact()`, or `byteValueExact()` to reject fractional parts and range overflows.
- Conversions involving `float`/`double`: explicitly define policies for precision, fractional parts, NaN, infinities, and negative zero; use tested helpers matching business requirements.

Concrete examples, including checks for `int` to `float`, `float` to `int`, and `long` to `double`, are in the **Stable alternatives for numeric conversions** section below.

## 1. Status across Java releases

| Release | JEP | Status and key points |
| --- | --- | --- |
| Java 23 | JEP 455 | First preview. Extended primitive type patterns, `instanceof`, and `switch` to primitive types. |
| Java 24 | JEP 488 | Second preview. |
| Java 25 | JEP 507 | Third preview. |
| Java 26 | JEP 530 | Fourth preview; refined the definition of unconditional exactness and dominance checks in `switch`. |
| Java 27 | JEP 532 | Fifth preview and also the final released preview. |
| 2026-11-09 | OpenJDK decision | Development stopped; draft JEP 8393282 for sixth preview withdrawn; feature will be removed from JDK 28, even when `--enable-preview` is enabled. |

No sixth preview was released. JDK 27 is the final release that can be used to reproduce this experiment; JDK 28 will no longer support Primitive Patterns syntax and the `--enable-preview` flag will not restore the feature. Source code relying on preview features from earlier JDK releases is not guaranteed to compile or run on newer JDK releases.

The following sections describe the semantics of the final preview on JDK 27 so readers can understand legacy code and design decisions. They are not a recommendation to adopt this feature in new projects.

## 2. What does `instanceof` check when both sides are numeric types?

In standard Java, `instanceof` is normally used to test relationships between reference types:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

In the final preview released in JDK 27, the syntax allowed testing convertibility between two primitive numeric types:

```java
int value = 42;

if (value instanceof byte) {
    System.out.println("Can be converted exactly to byte");
}

if (value instanceof byte smallValue) {
    System.out.println("byte value: " + smallValue);
}
```

The two forms serve different purposes:

- `value instanceof byte` is a **type comparison**. The result is a `boolean`; it only checks whether the conversion is exact and does not perform the conversion to produce a new value.
- `value instanceof byte smallValue` is **pattern matching**. If the conversion is exact, the expression evaluates to `true` and the pattern variable `smallValue` is initialized with the converted `byte` value.

Thus, `instanceof` in this case does not ask whether the original variable was declared as `byte`. It asks whether the current value can be represented exactly as a `byte`.

## 3. What makes a conversion exact?

A *testing conversion* is **exact** if the conversion produces a result without losing information and without throwing an exception. If information loss occurs or the conversion fails, it is *inexact* and the `instanceof` check evaluates to `false`.

Information loss can take one or more forms:

- **Magnitude:** the magnitude of the value changes.
- **Precision:** significant bits of the value are rounded or discarded.
- **Range:** the value falls outside the representable range of the target type.
- **Sign:** the sign of the value is changed or lost.

Crucially, the conversion is evaluated based on the actual value, not solely on the names or sizes of the two types. A narrowing conversion may be exact for a small value and inexact for a larger value.

| Check | Source value | Result | Reason |
| --- | --- | --- | --- |
| `int` to `byte` | `10` | `true` | `10` lies within the `byte` range and preserves its value. |
| `int` to `byte` | `1000` | `false` | Narrowing changes both magnitude and sign representation. |
| `int` to `float` | `16_777_216` | `true` | This value is exactly representable in `float`. |
| `int` to `float` | `16_777_217` | `false` | `float` cannot represent this integer exactly. |
| `float` to `int` | `2.0f` | `true` | No fractional part and the value lies within the `int` range. |
| `float` to `int` | `2.05f` | `false` | Converting to `int` drops the fractional part. |
| `float` to `int` | `Float.NaN` or infinity | `false` | Converting to an integral type loses information. |
| `float` to `int` | `-0.0f` | `false` | The negative sign of zero would be lost. |
| `float` to `double` | Any `float` value | `true` | This widening preserves the value, including zeros, infinities, and NaN. |

For `int` to `byte`, the range is `Byte.MIN_VALUE` through `Byte.MAX_VALUE`, i.e., `-128` to `127`. For `int` to `float`, checking the integer range alone is insufficient; the precision of the floating-point format must also be considered.

## 4. Example: checking narrowing from `int` to `byte`

Regular casting between primitives does not throw `ClassCastException` when a value overflows or loses precision. It still returns a converted value, which may differ from the input:

```java
int value = 2345323;
byte converted = (byte) value;

System.out.println(converted); // 107
```

With `instanceof`, you could check beforehand:

```java
static void printAsByteIfExact(int value) {
    if (value instanceof byte smallValue) {
        System.out.println(value + " is represented exactly as byte: " + smallValue);
    } else {
        System.out.println(value + " is not represented exactly as byte");
    }
}
```

Calling the method:

```java
printAsByteIfExact(42);
printAsByteIfExact(1000);
```

Output:

```text
42 is represented exactly as byte: 42
1000 is not represented exactly as byte
```

When the pattern matches, `smallValue` is already a `byte`; no second cast is needed. When it does not match, the `if` body does not execute and no overflowed value enters the handling branch.

## 5. Example: checking precision when converting between integers and floating-point numbers

### `int` to `float`

`float` has finite precision. Small integers can be represented exactly, but as values grow, the gap between two representable `float` values increases.

```java
static void printAsFloatIfExact(int value) {
    if (value instanceof float converted) {
        System.out.println(value + " -> exact float: " + converted);
    } else {
        System.out.println(value + " is not represented exactly as float");
    }
}

printAsFloatIfExact(16_777_216);
printAsFloatIfExact(16_777_217);
```

`16_777_216` is exactly representable in `float`; `16_777_217` is not. Even though every `int` value lies within the magnitude range `float` can hold, `float` lacks enough precision to represent every `int` integer.

### `float` to `int`

```java
static void printAsIntIfExact(float value) {
    if (value instanceof int wholeNumber) {
        System.out.println(value + " -> exact int: " + wholeNumber);
    } else {
        System.out.println(value + " is not represented exactly as int");
    }
}

printAsIntIfExact(2.0f);
printAsIntIfExact(2.05f);
printAsIntIfExact(Float.NaN);
printAsIntIfExact(Float.POSITIVE_INFINITY);
printAsIntIfExact(-0.0f);
```

Standard `float`-to-integer conversion drops the fractional part by rounding toward zero, and has special rules for NaN, infinities, and out-of-range values. Therefore, only values that can convert to `int` while retaining all information match the pattern. Positive zero converts exactly to `int` zero; negative zero does not match because the negative sign is lost.

## 6. `long` to `double`: being in range does not guarantee exactness

`double` has a very wide representable range, yet it cannot represent every `long` integer exactly. For example:

```java
static void printAsDoubleIfExact(long value) {
    if (value instanceof double converted) {
        System.out.println(value + " -> exact double: " + converted);
    } else {
        System.out.println(value + " is not represented exactly as double");
    }
}

printAsDoubleIfExact(9_007_199_254_740_992L);
printAsDoubleIfExact(9_007_199_254_740_993L);
```

`9_007_199_254_740_992` is \(2^{53}\), which is exactly representable in `double`. The next number cannot be represented exactly; when converted to `double`, it is rounded to an adjacent value. Some values larger than \(2^{53}\) can still be represented exactly if they land directly on a representable point, so you should not apply a naive rule such as "every number greater than \(2^{53}\) fails." `instanceof` checks the exact value being tested.

## 7. A combined program

The following methods can be placed in a single class to observe multiple cases:

```java
public class NumericInstanceofDemo {
    static void asByte(int value) {
        if (value instanceof byte converted) {
            System.out.println("int -> byte: " + value + " -> " + converted);
        } else {
            System.out.println("int -> byte: " + value + " is inexact");
        }
    }

    static void asFloat(int value) {
        if (value instanceof float converted) {
            System.out.println("int -> float: " + value + " -> " + converted);
        } else {
            System.out.println("int -> float: " + value + " is inexact");
        }
    }

    static void asInt(float value) {
        if (value instanceof int converted) {
            System.out.println("float -> int: " + value + " -> " + converted);
        } else {
            System.out.println("float -> int: " + value + " is inexact");
        }
    }

    static void asDouble(long value) {
        if (value instanceof double converted) {
            System.out.println("long -> double: " + value + " -> " + converted);
        } else {
            System.out.println("long -> double: " + value + " is inexact");
        }
    }

    public static void main(String[] args) {
        asByte(42);
        asByte(1000);
        asFloat(16_777_216);
        asFloat(16_777_217);
        asInt(2.0f);
        asInt(2.05f);
        asInt(Float.NaN);
        asInt(-0.0f);
        asDouble(9_007_199_254_740_992L);
        asDouble(9_007_199_254_740_993L);
    }
}
```

## 8. Do not use a naive round-trip to manually check all conversions

A commonly considered check is converting a value from the source type to the target type and casting back to the source type to compare. This approach does not always detect information loss.

For instance, `Integer.MAX_VALUE` (`2_147_483_647`) converts to `float` as `2_147_483_648.0f`. When this `float` value is cast back to `int`, the result is `Integer.MAX_VALUE` again due to conversion rules and the `int` range limit. Both ends of the round-trip are equal, yet the initial `int` to `float` conversion lost precision.

The JLS defines an *exactly promoted type* to compare the source value and the converted value in a type capable of representing both. This rule prevents loss in the first conversion from being masked by a lossy reverse conversion. When using `instanceof`, let the language perform the exactness check; do not replace it with a generic round-trip cast.

## 9. Exact and unconditionally exact are not the same concept

- **Exact:** converting a specific value loses no information and throws no exception. A narrowing conversion can be exact for one value and inexact for another.
- **Type-based unconditionally exact:** the conversion is always exact for every value of the source type. For example, converting `byte` to `int` or `float` to `double`.
- **Value-based unconditionally exact:** the conversion kind may lose information in general, but the compiler knows a specific constant expression will convert exactly. For example, the literal `42` to `byte`.

Unconditional exactness is used in compile-time checks such as dominance between patterns in `switch`. For `if (value instanceof TargetType)`, what matters first is the exactness of the actual value at runtime.

## 10. Withdrawal decision and status after JDK 27

On 2026-11-09, Angelos Bimpoudis announced on the Amber spec-experts mailing list that OpenJDK has decided to **stop development of Primitive Types in Patterns, `instanceof`, and `switch`**. Draft JEP [8393282](https://openjdk.org/jeps/8393282), which was intended to describe the sixth preview, will be withdrawn. The feature will be removed from JDK 28 and will no longer be available in that release, even when running with `--enable-preview`.

The stated reason is that Project Valhalla is researching a new direction for Java numerics, including the possibility of user-defined numeric types. Those new numeric types need to coordinate with exact numeric conversion rules; while this numeric design is still evolving, OpenJDK concluded it is premature to lock down the current definition of exact numeric conversion.

The announcement also mentioned plans to develop **Constant Patterns** as a separate feature. That design is expected to bring partial primitive support into `switch` and allow constant patterns nested inside record patterns. This is not a confirmation that exact numeric conversion checking in `instanceof` will be kept; Constant Patterns should not be viewed as an equivalent replacement for Primitive Patterns.

Practical consequences:

- JDK 27/JEP 532 is the final released preview; use it only to reproduce, study, or maintain legacy experiments.
- Do not start new features based on `value instanceof byte` or primitive type patterns.
- Do not plan an upgrade to JDK 28 assuming `--enable-preview` will continue supporting this syntax.
- For long-lived code, use stable range checks, precision checks, and conversion APIs.

## 11. Stable alternatives for numeric conversions

The alternatives below use stable Java and do not depend on Primitive Patterns. Choose checks based on the type pair and business requirements; no single generic cast guarantees all forms of exactness.

### `int` to `byte`: range check before casting

```java
static boolean fitsByte(int value) {
    return value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE;
}

static byte toByteExact(int value) {
    if (!fitsByte(value)) {
        throw new ArithmeticException("value does not fit in byte");
    }
    return (byte) value;
}
```

### `long` to `int`: use the built-in exact API

```java
long value = 123L;
int converted = Math.toIntExact(value);
```

`Math.toIntExact` returns an `int` if the value is within the `int` range; otherwise it throws `ArithmeticException`. With `BigDecimal`, use `intValueExact()`, `longValueExact()`, or `byteValueExact()` when converting to an integral type without accepting fractional parts or range overflow.

### `int` to `float`: re-check using a wider integer type

Every `int` value fits within the magnitude range of `float`, but not every `int` integer has enough precision bits in `float`. Because the post-cast value remains an integer and fits safely within the `long` range, you can check as follows:

```java
static boolean convertsIntToFloatExactly(int value) {
    float converted = (float) value;
    return (long) converted == value;
}
```

### `float` to `int`: check finiteness, range, fractional part, and zero sign

```java
import java.util.OptionalInt;

static OptionalInt toIntExactly(float value) {
    if (!Float.isFinite(value)) {
        return OptionalInt.empty();
    }

    // Converting -0.0f to int loses the negative sign.
    if (Float.floatToRawIntBits(value) == Float.floatToRawIntBits(-0.0f)) {
        return OptionalInt.empty();
    }

    double widened = value; // float -> double is an exact widening
    if (widened < Integer.MIN_VALUE || widened > Integer.MAX_VALUE) {
        return OptionalInt.empty();
    }
    if (widened != Math.rint(widened)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}
```

### `long` to `double`: compare exact binary values

```java
import java.math.BigDecimal;
import java.math.BigInteger;

static boolean convertsLongToDoubleExactly(long value) {
    double converted = (double) value;
    BigInteger exactInteger = new BigDecimal(converted).toBigIntegerExact();
    return exactInteger.equals(BigInteger.valueOf(value));
}
```

The `BigDecimal(double)` constructor creates the exact decimal value corresponding to the binary value of the `double`; `toBigIntegerExact()` verifies it has no fractional part. This approach avoids the naive round-trip trap, especially near `Long.MAX_VALUE`.

### Selection guidelines

- For pure integer conversions, check bounds or use `*Exact` APIs such as `Math.toIntExact` and `BigDecimal`'s exact methods.
- For floating-point numbers, explicitly decide whether rounding, fractional parts, NaN, infinities, and negative zero are accepted.
- If the requirement is preserving the exact value, check both range and precision; do not simply cast and compare back.
- Write helpers whose names reflect the business condition, such as `toIntExactly`, so the rules can be tested and reused.

## 12. Compiling and re-running the final preview on JDK 27

Use these commands only when reproducing historical experiments. Both `javac` and `java` must belong to JDK 27; the `--enable-preview` flag must be enabled in both phases:

```bash
javac --enable-preview --release 27 NumericInstanceofDemo.java
java --enable-preview NumericInstanceofDemo
```

You cannot use JDK 25 to compile Java 27 preview code. More importantly, **JDK 28 will remove Primitive Patterns per OpenJDK's decision**; the commands above are not upgrade instructions and will not restore the feature on JDK 28, even when `--enable-preview` is added.

## References

- [JEP 532 – Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532): the final preview released in Java 27.
- [OpenJDK announcement 2026-11-09 – Withdrawing the Primitive Patterns preview feature](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): decision halting development, withdrawing draft JEP 8393282, and removing the feature from JDK 28.
- [Draft JEP 8393282](https://openjdk.org/jeps/8393282): draft for the sixth preview, announced as withdrawn.
- [Oracle Java 27 – Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): history of JEP 455, 488, 507, 530, and 532.
- [Oracle Java 27 – Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): examples of testing whether a primitive conversion is safe.
- [Java Language Specification, Java SE 27 Preview – §5.7.1 Exactness of Testing Conversions](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html#jls-5.7.1): definition of exactness and how information loss is evaluated.
- [Java Language Specification, Java SE 27 Preview – §5.7.2 Unconditionally Exact Testing Conversions](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html#jls-5.7.2): type-based and value-based unconditional exactness.
- [Java Language Specification, Java SE 27 Preview – §15.20.2 The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html#jls-15.20.2): rules for type comparison and pattern matching.
- [Oracle Java 27 – Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): how to compile, run, and compatibility limits of preview features.
