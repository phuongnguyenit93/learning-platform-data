# Checking Boundary Values, Precision Loss, NaN, and Null Values with Boxing

## Lesson Objectives

Primitive type patterns extend pattern matching so a value can be safely checked and converted to a primitive type such as `byte`, `int`, `long`, `float`, or `double`. The key point is that a pattern does not accept a conversion merely because Java can perform that cast. A pattern matches only when the runtime conversion **loses no information and throws no exception**.

For example, an `int` can be cast to `byte`, yet values outside -128 to 127 will have bits truncated. A primitive type pattern rejects that lossy case:

~~~java
int value = 1000;

if (value instanceof byte b) {
    System.out.println("byte: " + b);
} else {
    System.out.println("Cannot convert exactly to byte");
}
~~~

The result enters the `else` branch, because a regular cast `(byte) 1000` yields `-24`, altering the value.

The lesson **Checking Boundary Values, Precision Loss, NaN, and Null Values with Boxing** belongs to the **Primitive Type Patterns** chapter of the **JAVA_VERSION_JAVA25** module. The content focuses on testing conversions, exactness, value ranges, floating-point behavior, and boxing/unboxing.

After this lesson, you will be able to:

1. Explain why a primitive type pattern matches only when the conversion is exact.
2. Check boundary-adjacent values when converting between `int`, `byte`, `short`, `char`, and `long`.
3. Recognize precision loss when converting between integers and `float`/`double`.
4. Handle `NaN`, infinities, `+0.0`, and `-0.0` according to IEEE 754 and JLS rules.
5. Distinguish boxing from primitive to wrapper vs. unboxing from wrapper to primitive in pattern matching.
6. Handle `null` wrappers without accidentally causing a `NullPointerException`.
7. Use `instanceof` and `switch` to test safe conversions without rounding, bit truncation, or silently altering values.
8. Compile and run the exact preview version corresponding to the active JDK.

> **Current Feature Status:** Primitive Types in Patterns, `instanceof`, and `switch` remains preview in JDK 27 under JEP 532 (Fifth Preview). In JDK 25, this feature is JEP 507 (Third Preview); JDK 26 is JEP 530 (Fourth Preview). It is not yet a permanent language feature. The main examples in this lesson follow current JDK 27; when testing on JDK 25, you must use JDK 25 itself and enable preview for that release.

## 1. Core Concept: Patterns Check Whether a Conversion Is Safe

In traditional Java, a primitive cast can alter a value without throwing an exception:

~~~java
int source = 1000;
byte result = (byte) source;

System.out.println(result); // -24
~~~

This is valid behavior for a narrowing primitive conversion. Java discards the high-order bits that cannot fit in the target type. This can alter both the magnitude and even the sign of the value.

Primitive type patterns use a different rule:

~~~java
int source = 1000;

if (source instanceof byte value) {
    System.out.println("byte value: " + value);
} else {
    System.out.println("Conversion would lose data");
}
~~~

The pattern matches only if the conversion from the source value to the target type is **exact**. If the conversion is not exact, the test evaluates to `false`; the pattern variable is not initialized and the branch body does not execute.

### 1.1. Testing Conversion Differs from Regular Casting

| Scenario | Regular Cast | Primitive Type Pattern |
|---|---|---|
| Convert `int 10` to `byte` | Result is 10 | Matches, pattern variable receives 10 |
| Convert `int 1000` to `byte` | Result is -24 | Does not match |
| Convert `double 12.5` to `int` | Result is 12 | Does not match |
| Convert `double NaN` to `int` | Result is 0 | Does not match |
| Unbox `Integer null` to `int` | Throws `NullPointerException` | Does not match, no exception escapes |

A testing conversion may be permitted at the type level yet still be inexact for a specific value. For example, an `int` can be tested against pattern `byte`, yet only values exactly representable as `byte` match.

### 1.2. Exactness Rules

Under the JLS, a testing conversion is exact when it produces a result with **no loss of information and no exception thrown**. If information is lost or an exception occurs, the conversion is inexact.

Common forms of information loss:

- **Loss of magnitude:** the converted value is closer to or farther from 0 than the original value.
- **Loss of precision:** low-order significant bits are rounded or discarded.
- **Loss of range:** the value exceeds `MIN_VALUE`/`MAX_VALUE` of the target type.
- **Loss of sign:** the value flips sign or loses sign, such as `-0.0` becoming integer 0.

If a testing conversion comprises multiple steps, every step must be exact. For instance, testing a wrapper with a primitive pattern may involve a reference type check, unboxing, and a widening primitive conversion.

**Consequence:** pattern matching is not shorthand syntax for casting. It is a validation check before allowing use of the converted value.

## 2. Boundary Checking When Narrowing Integer Types

Primitive types have distinct value ranges:

| Type | Value Range |
|---|---|
| `byte` | -128 to 127 |
| `short` | -32,768 to 32,767 |
| `char` | 0 to 65,535 |
| `int` | -2³¹ to 2³¹ - 1 |
| `long` | -2⁶³ to 2⁶³ - 1 |

When testing an `int` value with pattern `byte`, only values within the `byte` range convert exactly.

~~~java
public final class IntegerBoundaryDemo {

    static void checkByte(int value) {
        if (value instanceof byte b) {
            System.out.println(value + " -> byte " + b);
        } else {
            System.out.println(value + " is outside byte range");
        }
    }

    public static void main(String[] args) {
        checkByte(-129);
        checkByte(-128);
        checkByte(0);
        checkByte(127);
        checkByte(128);
    }
}
~~~

Expected output:

~~~text
-129 is outside byte range
-128 -> byte -128
0 -> byte 0
127 -> byte 127
128 is outside byte range
~~~

Values right at both boundaries still match because no information is lost. Values off by even one unit outside the bounds do not match.

### 2.1. Testing Other Target Types

The same approach works for `short`, `char`, and `int`:

~~~java
static void inspectInteger(int value) {
    if (value instanceof byte b) {
        System.out.println("byte: " + b);
    } else if (value instanceof short s) {
        System.out.println("short: " + s);
    } else if (value instanceof char c) {
        System.out.println("char code: " + (int) c);
    } else {
        System.out.println("Does not match byte, short, or char");
    }
}
~~~

The order above matters because a small value can be represented exactly by multiple target types. For example, `int 65` converts exactly to `byte`, `short`, and `char`; the first matching branch executes.

For `char`, remember it is an **unsigned** 16-bit integer type. Therefore:

- `int 0` and `int 65535` convert exactly to `char`.
- `int -1` cannot convert exactly to `char`.
- `int 65536` cannot convert exactly to `char`.

### 2.2. Do Not Confuse Exact Conversion with Round-Trip Cast Range Checks

An older technique often seen is casting to the smaller type and then casting back:

~~~java
int value = 1000;
boolean looksSafe = (int) (byte) value == value;
~~~

This is not a general rule for checking exactness. Certain double conversions can mask information loss in the first step.

A notable example is `Integer.MAX_VALUE` to `float`: this value cannot be represented exactly as a `float`. When casting back from the `float` result to `int`, the saturation rule of narrowing floating-to-integral conversion can yield `Integer.MAX_VALUE` again. A round-trip comparison can make it appear the value stayed unchanged even though the first step lost precision.

Primitive type patterns follow the JLS exactness rules rather than relying on hand-written round-trip casts.

## 3. Precision Loss When Converting Integers to float or double

A widening conversion does not always preserve every bit. The term "widening" describes a wider representation domain, yet does not guarantee that every integer value is represented exactly in a floating-point format.

### 3.1. int to float

`float` has 24 bits of significand precision (including the implicit bit). Thus, all consecutive integers are represented exactly only up to \(2^{24}\). Above that threshold, some integers are still exact, while values between representable points are rounded.

~~~java
public final class IntToFloatDemo {

    static void inspect(int value) {
        if (value instanceof float f) {
            System.out.println(value + " is represented exactly as float: " + f);
        } else {
            System.out.println(value + " loses precision when converted to float");
        }
    }

    public static void main(String[] args) {
        inspect(16_777_216);
        inspect(16_777_217);
        inspect(16_777_218);
    }
}
~~~

Expected output:

~~~text
16777216 is represented exactly as float: 1.6777216E7
16777217 loses precision when converted to float
16777218 is represented exactly as float: 1.6777218E7
~~~

Remember not to write a naive rule saying "all numbers greater than 16,777,216 lose precision." Above that threshold, the spacing between representable `float` values increases; numbers landing on representable steps remain exact.

### 3.2. long to double

`double` has 53 bits of significand precision. Every integer in the range \([-2^{53}, 2^{53}]\) is represented exactly. Outside that range, certain values remain exact, though not every consecutive integer.

~~~java
public final class LongToDoubleDemo {

    static void inspect(long value) {
        if (value instanceof double d) {
            System.out.println(value + " -> exact double: " + d);
        } else {
            System.out.println(value + " is not represented exactly as double");
        }
    }

    public static void main(String[] args) {
        inspect(9_007_199_254_740_992L);
        inspect(9_007_199_254_740_993L);
        inspect(9_007_199_254_740_994L);
    }
}
~~~

The value \(2^{53}+1\) is not represented exactly as `double`; the value \(2^{53}+2\) can be represented exactly because it lands directly on a representable point.

### 3.3. Widening Primitive Conversions That Are Always Exact

Certain widening conversions are exact for every value of the source type:

| Source Type | Target Type | Exact for All Values? |
|---|---|---|
| `byte` | `short`, `int`, `long` | Yes |
| `short` | `int`, `long` | Yes |
| `char` | `int`, `long` | Yes |
| `int` | `long` | Yes |
| `float` | `double` | Yes |
| `int` | `float` | No |
| `long` | `float` | No |
| `long` | `double` | No |

For example, `float` to `double` is always exact, yet the resulting `double` reflects the exact binary value stored by `float`, without restoring the original decimal literal.

~~~java
float f = 1000.01f;

if (f instanceof double d) {
    System.out.println(d);
}
~~~

Output is approximately:

~~~text
1000.010009765625
~~~

This is an exact widening conversion: `double` represents the exact binary value of `float`. The approximation occurred when the original decimal literal was rounded to `float` before the pattern ran.

## 4. Checking Floating-Point Narrowing Conversions

When converting `double` to `float`, three common situations arise:

- The value is represented exactly as `float`: the pattern matches.
- The value must be rounded or overflows/underflows the range: the pattern does not match.
- The value is NaN, infinity, or zero: dedicated exactness rules apply.

~~~java
public final class DoubleToFloatDemo {

    static void inspect(double value) {
        if (value instanceof float f) {
            System.out.println(value + " -> exact float: " + f);
        } else {
            System.out.println(value + " cannot convert exactly to float");
        }
    }

    public static void main(String[] args) {
        inspect(0.5d);
        inspect(0.1d);
        inspect(1.0e100);
        inspect(1.0e-100);
    }
}
~~~

Results in principle:

| Source Value | Matches `float`? | Reason |
|---|---|---|
| `0.5d` | Yes | Represented exactly in binary32 |
| `0.1d` | No | Double value is not equal to the rounded float value |
| `1.0e100` | No | Converts to positive infinity in float |
| `1.0e-100` | No | Underflows to 0 in float |

Do not judge exactness by counting printed decimal digits. Comparison must be based on actual binary values per JLS rules.

## 5. NaN, Infinity, and Signed Zero

IEEE 754 has special values that regular casts handle with special rules. Primitive type patterns apply exactness checks and therefore reject conversions that lose information.

### 5.1. NaN to Integer Types

When casting a NaN to an integral type, Java produces 0:

~~~java
int value = (int) Double.NaN;
System.out.println(value); // 0
~~~

However, `NaN` has no equivalent integer value. The pattern rejects the conversion:

~~~java
double value = Double.NaN;

if (value instanceof int i) {
    System.out.println("int: " + i);
} else {
    System.out.println("NaN cannot convert exactly to int");
}
~~~

The result enters the `else` branch.

### 5.2. NaN Between Two Floating-Point Types

When both source and target are floating-point types, the JLS considers converting NaN to be exact. Thus, `double NaN` can match pattern `float`:

~~~java
double value = Double.NaN;

if (value instanceof float f) {
    System.out.println(Float.isNaN(f)); // true
}
~~~

This does not mean NaN can be compared with the `==` operator. Per IEEE 754, `NaN == NaN` remains `false`. Use `Float.isNaN` or `Double.isNaN` to test for NaN.

### 5.3. Infinity

| Conversion | Exact? | Explanation |
|---|---|---|
| `double +Infinity` to `float` | Yes | Positive infinity remains positive infinity |
| `double -Infinity` to `float` | Yes | Negative infinity remains negative infinity |
| `double +Infinity` to `int` | No | Cast produces `Integer.MAX_VALUE`, losing information |
| `double -Infinity` to `long` | No | Cast produces `Long.MIN_VALUE`, losing information |

### 5.4. +0.0 and -0.0

Floating-point distinguishes positive zero from negative zero. They compare equal under `==`, yet have different bit representations and can produce different results in certain operations.

~~~java
static void inspectZero(double value) {
    if (value instanceof int i) {
        System.out.println("exact int zero: " + i);
    } else {
        System.out.println("Not exact when converting to int");
    }
}

public static void main(String[] args) {
    inspectZero(+0.0d);
    inspectZero(-0.0d);
}
~~~

- `+0.0d` to `int 0` is exact.
- `-0.0d` to `int 0` is inexact because the negative sign is lost.

If you need to distinguish signed zeros:

~~~java
static String describe(double value) {
    if (Double.isNaN(value)) {
        return "NaN";
    }
    if (value == 0.0d
            && Double.doubleToRawLongBits(value) == Long.MIN_VALUE) {
        return "negative zero";
    }
    if (value == 0.0d) {
        return "positive zero";
    }
    if (Double.isInfinite(value)) {
        return value > 0 ? "positive infinity" : "negative infinity";
    }
    return "finite non-zero";
}
~~~

Do not use `value == 0.0d` alone to conclude a value is positive zero, because both `+0.0` and `-0.0` evaluate to `true`.

## 6. Checking Null with Boxing and Unboxing

Primitive type patterns can participate in conversions between primitives and wrapper references. Distinguish the two directions:

- **Boxing:** converting a primitive to its corresponding wrapper, e.g., `int` to `Integer`.
- **Unboxing:** extracting a primitive from its wrapper, e.g., `Integer` to `int`.

### 6.1. Boxing from Primitive to Wrapper

A primitive can be boxed to its corresponding wrapper. For example:

~~~java
int value = 42;

if (value instanceof Integer boxed) {
    System.out.println(boxed); // 42
}

if (value instanceof Number number) {
    System.out.println(number.getClass().getSimpleName()); // Integer
}
~~~

Pattern `Integer boxed` matches because boxing `int` produces `Integer`. Pattern `Number number` also matches because after boxing, `Integer` undergoes a widening reference conversion to `Number`.

Boxing does not automatically convert `int` to `Long`. Changing the primitive type before boxing is a different conversion sequence; do not infer that `int` can match any wrapper holding a compatible numeric type.

### 6.2. Unboxing from Wrapper to Primitive

When testing a wrapper with a primitive pattern, the runtime can perform unboxing. For a wrapper with a valid value:

~~~java
Integer boxed = Integer.valueOf(42);

if (boxed instanceof int value) {
    System.out.println("int: " + value);
}
~~~

The pattern matches because unboxing `Integer` to `int` loses no information and throws no exception.

If the source is a general reference such as `Object` or `Number`, the testing conversion must also check whether the actual object is an appropriate wrapper:

~~~java
static void inspectNumber(Number value) {
    if (value instanceof int i) {
        System.out.println("Unboxed Integer: " + i);
    } else {
        System.out.println("Not an Integer that can unbox to int");
    }
}
~~~

With a `Number` referencing an `Integer`, pattern `int i` can match. If the actual object is a `Double` or `Long`, the corresponding wrapper type check fails. The pattern does not automatically convert any `Number` subtype into `int`.

### 6.3. Null Wrappers Do Not Cause Patterns to Throw NullPointerException

Directly unboxing a null wrapper throws `NullPointerException`:

~~~java
Integer boxed = null;
int value = boxed; // NullPointerException
~~~

In the testing context of pattern matching, if unboxing would throw an exception, the conversion is considered inexact and rejected. Therefore:

~~~java
Integer boxed = null;

if (boxed instanceof int value) {
    System.out.println("int: " + value);
} else {
    System.out.println("No Integer value to unbox");
}
~~~

The result enters the `else` branch; the pattern lets no `NullPointerException` escape.

This rule applies to pattern testing. It does not alter normal unboxing behavior in assignments, expressions, or method invocations.

### 6.4. null Is Not a Primitive Value

A `null` reference does not belong to the domain of any primitive type. Thus:

- `null instanceof int i` does not match.
- `null instanceof double d` does not match.
- `null instanceof Integer i` also does not match a normal type pattern.
- If null must be handled in a `switch` with a reference-type selector, `case null` must be declared.

Example:

~~~java
static String classify(Object value) {
    return switch (value) {
        case null -> "null";
        case int i -> "Exact unboxed Integer: " + i;
        default -> "Other value";
    };
}
~~~

If `case null` is omitted and the selector is null, the switch throws `NullPointerException` per current switch rules. Primitive type patterns do not replace the `case null` label.

## 7. Distinguishing Patterns from Conventional Wrapper Class Checks

A design mistake is assuming primitive patterns perform arithmetic conversions across wrappers. In reality, a pattern tests a JLS-permitted testing conversion.

| Runtime Value | Pattern | Result | Reason |
|---|---|---|---|
| `Integer.valueOf(42)` | `int i` | Matches | Unboxes Integer to int |
| `Integer.valueOf(42)` | `long l` | Can match when static source type permits unboxing then widening | int widens exactly to long |
| `Long.valueOf(42L)` | `int i` | Does not match via wrapper conversion | No Long unbox + narrowing to int in this testing conversion |
| `Double.valueOf(42.0)` | `int i` | Does not match via wrapper conversion | Does not automatically unbox double + narrow to int |
| `Integer.valueOf(1000)` | `byte b` | Does not match if primitive int source narrows out of range | 1000 is not representable as byte |
| `null` | `int i` | Does not match | Unboxing null is inexact |

When working with references whose static type is `Number` or `Object`, checking the conversion may also involve a checked narrowing reference conversion to the appropriate wrapper. Thus, consider both the **static type of the expression** and the **runtime class of the object**, not just the printed numeric value.

## 8. Using switch to Classify Values by Conversion Safety

Primitive type patterns can also be used in `switch`. The following example accepts a `double` and tests whether the value can be represented exactly as a `float`:

~~~java
static String classifyDoubleAsFloat(double value) {
    return switch (value) {
        case float f -> "Exactly representable as float: " + f;
        default -> "Converting to float would lose information";
    };
}
~~~

Pattern `float f` matches only if converting `double` to `float` is exact. Values such as `0.5d`, NaN, infinity, and signed zero can match according to their respective exactness rules; a value such as `0.1d` typically does not match because the double value is not represented identically as a float.

### 8.1. Guards to Classify NaN and Infinity

You can use `when` to inspect values after a primitive type pattern matches:

~~~java
static String describe(double value) {
    return switch (value) {
        case double d when Double.isNaN(d) -> "NaN";
        case double d when Double.isInfinite(d) ->
                d > 0 ? "positive infinity" : "negative infinity";
        case double d when d == 0.0d
                && Double.doubleToRawLongBits(d) == Long.MIN_VALUE ->
                "negative zero";
        case double d when d == 0.0d -> "positive zero";
        default -> "finite non-zero";
    };
}
~~~

This example uses pattern `double d` with guards to classify values. Pattern `double d` has the same type as the selector, so the conversion loses no information; the guard determines the specific branch.

### 8.2. Ordering and Dominance of switch Labels

The compiler checks whether a label is covered by a preceding label (dominance). A pattern can be unconditional with respect to another pattern's type if the conversion is always exact.

For example, with a `float` selector, every `float` value converts exactly to `double`. Thus, `case double d` can dominate subsequent patterns it always matches. Do not place a wide/unconditional pattern before labels requiring specialized handling.

In the JDK 26 and JDK 27 previews, unconditional exactness and dominance rules were refined. Compile with the exact target JDK and read compiler errors rather than copying case orderings from an older preview release.

## 9. How to Compile and Run by JDK Release

Primitive type patterns remain preview in JDK 27. Preview features must be enabled on both compiler and runtime.

### 9.1. Using Current JDK 27

~~~bash
javac --enable-preview --release 27 PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
~~~

### 9.2. Testing on JDK 25

JDK 25 uses JEP 507 (Third Preview). You must use the JDK 25 compiler and runtime:

~~~bash
javac --enable-preview --release 25 PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
~~~

Do not compile preview code with JDK 25 and assume the class file will run as a JDK 27 preview feature. Oracle specifies that preview code must be compiled and run with the corresponding release; a preview feature from an older release is not guaranteed to keep compiling/running on a newer release.

### 9.3. History of Preview Iterations

| Release | JEP | Status |
|---|---|---|
| JDK 23 | JEP 455 | First Preview |
| JDK 24 | JEP 488 | Second Preview |
| JDK 25 | JEP 507 | Third Preview |
| JDK 26 | JEP 530 | Fourth Preview; refined unconditional exactness and dominance |
| JDK 27 | JEP 532 | Fifth Preview; no significant semantic changes per release docs |

Do not write production documentation assuming the syntax is final. While a feature remains in preview, check the JEP and release notes of the JDK your project deploys on.

## 10. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `int instanceof byte b` fails to match 1000 | Narrowing conversion loses information | Validate `byte` range or handle non-matching branch |
| `int instanceof float f` fails to match certain large values | Widening to float can lose precision | Use the pattern to accept only exact values |
| `double instanceof int i` fails to match 12.5 | Fractional part would be dropped if cast | Do not cast if business logic requires preserving value |
| NaN fails to match `int` | NaN to integer yields 0 and loses information | Check NaN separately using `Double.isNaN` |
| NaN matches `float` from `double` | NaN between two floating-point types is treated as exact | Use `isNaN` to distinguish from finite numbers |
| `-0.0` fails to match `int` | Converting to 0 loses the negative sign | Use `doubleToRawLongBits` if distinguishing signed zeros |
| `Integer null` fails to match `int` | Unboxing null would throw an exception, so testing conversion is inexact | Check for null or use the non-matching branch |
| `switch(null)` throws NPE | Missing `case null` for reference selector | Add `case null` when null is a valid input |
| `Long` fails to match `int` despite small value | Wrappers do not auto-convert across other numeric wrappers | Check exact wrapper and permitted conversions |
| Compile error due to preview disabled | Preview not enabled on compiler/runtime | Use `--enable-preview` with matching JDK release |
| Switch reports dominated label | Earlier pattern is unconditional or covers later pattern | Reorder cases and verify exactness/dominance |
| Old preview code fails to compile on newer JDK | Preview rules changed | Update code to match target release's JEP |

## 11. Boundary Value Test Matrix

Use this matrix to test numeric processors, parsers, input-receiving APIs, and conversion layers:

| ID | Source Value | Target Pattern | Expected Result |
|---|---|---|---|
| P1 | `int -128` | `byte b` | Matches |
| P2 | `int 127` | `byte b` | Matches |
| P3 | `int -129` | `byte b` | Does not match |
| P4 | `int 128` | `byte b` | Does not match |
| P5 | `int 65535` | `char c` | Matches |
| P6 | `int -1` | `char c` | Does not match |
| P7 | `int 16_777_216` | `float f` | Matches |
| P8 | `int 16_777_217` | `float f` | Does not match |
| P9 | `long 2^53` | `double d` | Matches |
| P10 | `long 2^53 + 1` | `double d` | Does not match |
| P11 | `double 0.5` | `float f` | Matches |
| P12 | `double 0.1` | `float f` | Does not match |
| P13 | `double NaN` | `int i` | Does not match |
| P14 | `double NaN` | `float f` | Matches |
| P15 | `double +Infinity` | `float f` | Matches |
| P16 | `double +Infinity` | `int i` | Does not match |
| P17 | `double +0.0` | `int i` | Matches |
| P18 | `double -0.0` | `int i` | Does not match |
| P19 | `Integer.valueOf(42)` | `int i` | Matches |
| P20 | `Integer null` | `int i` | Does not match, does not throw NPE |

These results describe testing conversion exactness. For switches, you must also check exhaustiveness and dominance across the entire label set.

## 12. Comprehensive Lab

Build a `SafeNumericClassifier` class that accepts numeric data from an API that may contain primitives, wrappers, NaN, infinities, or null.

Tasks:

1. Write a method accepting `int` and test patterns `byte`, `short`, `char`.
2. Test boundary-adjacent values for each target type.
3. Write a method accepting `long` and test pattern `double`; test \(2^{53}-1\), \(2^{53}\), \(2^{53}+1\), \(2^{53}+2\).
4. Write a method accepting `double` and test patterns `float`, `int`, `long`.
5. Distinguish `NaN`, positive/negative infinity, and positive/negative zero.
6. Accept `Number` and test pattern `int`; pass `Integer`, `Long`, `Double`, and null in turn.
7. Accept `Object` and write a switch with `case null`, primitive patterns, and `default`.
8. Compare pattern results against regular casts to identify cases where casting loses data.
9. Compile and run with JDK 27 preview; if JDK 25 support is needed, run separately with JDK 25 preview.
10. Write tests for the entire P1–P20 matrix.

**Deliverables:** classifier source code, P1–P20 result table, compile/run commands per JDK, explanation of why each value matches or fails to match, and a short report on null/NaN/signed zero cases.

## 13. Checklist When Using Primitive Type Patterns

- Verify whether the feature is preview or permanent in the target JDK.
- Use matching compiler and runtime releases when enabling preview.
- Clearly understand the static type of the expression and the runtime type of wrappers.
- Check value bounds before narrowing types.
- Never assume widening to floating-point is always exact.
- Use primitive patterns instead of casts when checking safety before using a value.
- Remember NaN/infinity do not convert exactly to integers.
- Remember negative zero loses its sign when converted to an integer.
- Use `Double.isNaN`/`Float.isNaN`, never `==`, to detect NaN.
- Distinguish boxing from unboxing; null wrappers do not match primitive patterns.
- Add `case null` to switches with reference selectors if null is a valid input.
- Verify switch dominance and exhaustiveness using the target release compiler.
- Never treat preview behavior as a long-term compatibility commitment while not yet final.

## Official References

- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): current preview status in JDK 27.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): changes in JDK 26 regarding unconditional exactness and dominance.
- [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507): JDK 25 preview version.
- [JEP 455 — Primitive Types in Patterns, instanceof, and switch](https://openjdk.org/jeps/455): first preview in JDK 23.
- [Oracle Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): overview of pattern, instanceof, and switch contexts.
- [Oracle Java SE 27 — Type Patterns](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html): primitive type pattern examples and floating-point values.
- [Oracle Java SE 27 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): how to check safe conversions and boundary value examples.
- [Java Language Specification, Java SE 27 — Fifth Preview specification](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): testing contexts, exactness, NaN, signed zero, null, and pattern matching.
- [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): how to enable preview at compile and run time.
- [Oracle Java SE 25 — Type Patterns](https://docs.oracle.com/en/java/javase/25/language/type-patterns.html): examples and JEP 507 status in JDK 25.
- [Oracle Java SE 25 — Primitive Types in Patterns, instanceof, and switch (Third Preview JLS)](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): preview specification for the exact Java 25 release.
