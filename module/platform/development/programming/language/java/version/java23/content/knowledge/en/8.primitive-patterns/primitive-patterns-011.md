# Testing integer boundaries, floating-point values, NaN, and infinity

When testing numeric processing code, ordinary cases such as `10`, `20`, or `3.5` are not enough to uncover bugs. Bugs typically appear right at data type boundaries, when arithmetic overflows or underflows the representable range, when floating-point numbers hold special values, or when a cast silently loses information.

Primitive Patterns was previewed from Java 23 to Java 27 to check whether a numeric conversion preserves information. On 09/11/2026, the Java specification team announced stopping development, withdrawing the draft JEP for a sixth preview, and removing the feature from JDK 28, even with `--enable-preview`. Therefore, this lab focuses on Java numeric rules and testing conversion functions with stable APIs. The rules on integer boundaries, IEEE 754, `NaN`, and infinity apply independently of Primitive Patterns. <https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html>

## 1. Listing boundary values

A good test suite should include values right on the boundary, the closest value inside, and the closest value outside. For integers, adjacent boundary values can be expressed exactly by adding/subtracting 1. For floating-point numbers, use `Math.nextUp` and `Math.nextDown` to get the next representable value rather than picking an arbitrary epsilon.

| Category | Values to test | What to verify |
| --- | --- | --- |
| `byte` | `Byte.MIN_VALUE`, `Byte.MAX_VALUE`, `MIN_VALUE - 1`, `MAX_VALUE + 1` | Both endpoints valid; both out-of-bounds values rejected before casting |
| `int` | `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, numbers immediately below/above bounds | Converting `long` to `int` does not silently overflow |
| `float` | `Float.MIN_VALUE`, `Float.MIN_NORMAL`, `Float.MAX_VALUE` | Distinguish subnormal, normal, and largest finite value |
| `double` to `float` | Exactly representable values, values requiring rounding, underflow/overflow values | Check both precision and representable range |
| Special values | `NaN`, `POSITIVE_INFINITY`, `NEGATIVE_INFINITY` | Do not treat these values as finite numbers or valid integers |
| Zero values | `+0.0`, `-0.0` | Distinguish by bits when business rules require preserving the sign of zero |

## 2. Understanding cast behavior before writing tests

Narrowing casts between primitive types in Java do not automatically throw exceptions when data is lost. Therefore, if business rules require values to fit within the target range, check before casting.

### Integer to smaller integer

Casting `int` to `byte` discards high bits without checking range:

```java
System.out.println((byte) 127);  // 127
System.out.println((byte) 128);  // -128
System.out.println((byte) 255);  // -1
```

`128` and `255` are outside the `byte` range, yet the cast still returns a result. A checked conversion function can return an `Optional` to express invalid cases:

```java
import java.util.Optional;

static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}
```

For `long` to `int`, use `Math.toIntExact` if you want an `ArithmeticException` when the value exceeds the `int` range:

```java
int id = Math.toIntExact(longId);
```

This API checks range overflow. It does not replace other business validations such as ensuring an ID is positive or exists.

Addition, subtraction, multiplication, and negation on `int`/`long` can also overflow without automatically throwing an exception. When the result must remain within the type's range, use checked methods such as `Math.addExact`, `Math.subtractExact`, `Math.multiplyExact`, and `Math.negateExact`:

```java
int next = Math.addExact(current, 1);
long total = Math.multiplyExact(unitPrice, quantity);
```

These methods throw `ArithmeticException` when the result cannot be represented. Test both `MAX_VALUE + 1` and `MIN_VALUE - 1`; testing overflow in only one direction will miss bugs in the other direction.

### Floating-point to integer

Casting `double` or `float` to an integral type rounds toward 0, discarding the fractional part. Special values convert as follows:

| Source value | Cast to `int` |
| --- | ---: |
| `12.9d` | `12` |
| `-12.9d` | `-12` |
| `Double.NaN` | `0` |
| `Double.POSITIVE_INFINITY` | `Integer.MAX_VALUE` |
| `Double.NEGATIVE_INFINITY` | `Integer.MIN_VALUE` |
| Finite value greater than `Integer.MAX_VALUE` | `Integer.MAX_VALUE` |
| Finite value less than `Integer.MIN_VALUE` | `Integer.MIN_VALUE` |

This behavior is specified by the JLS for narrowing primitive conversions. Therefore, do not use `(int) value` to validate that a value is a valid integer; check finiteness, value range, and fractional part beforehand.

### `double` to `float`

Casting from `double` to `float` rounds according to IEEE 754 rules. The result can lose precision, become infinity on range overflow, or become 0 on underflow. `NaN` remains `NaN`, and infinities preserve their sign.

```java
float rounded = (float) 0.1d;
float overflow = (float) (Double.MAX_VALUE);
float underflow = (float) (Double.MIN_VALUE);

System.out.println(rounded);  // Nearest float value to 0.1d
System.out.println(overflow); // Infinity
System.out.println(underflow); // 0.0
```

If you need to check whether a value is exactly representable as `float`, convert back to `double` and compare representations rather than merely checking approximate closeness.

## 3. Recognizing `NaN`, infinity, subnormal, and signed zero

The `Float` and `Double` APIs provide stable checking methods:

```java
Double.isFinite(value);    // false for NaN and ±Infinity
Double.isNaN(value);       // true only for NaN
Double.isInfinite(value);  // true for +Infinity or -Infinity

Float.isFinite(value);
Float.isNaN(value);
Float.isInfinite(value);
```

`NaN` has properties that easily break conditional checks:

```java
double value = Double.NaN;

System.out.println(value == value); // false
System.out.println(value < 0.0d);   // false
System.out.println(value > 0.0d);   // false
System.out.println(value != value); // true
```

Do not detect `NaN` by comparing a value to itself in business code; use `Double.isNaN` or `Float.isNaN`. Comparisons `<`, `>`, `<=`, `>=` with `NaN` all evaluate to `false`, so an `if` chain checking ranges can accidentally fall through to the final branch without distinguishing `NaN`.

Infinity can appear when floating-point arithmetic overflows the range or divides a non-zero finite number by zero. Check `isFinite` if business input only accepts finite values. If sign distinction is needed, use `isInfinite` and compare with `Double.POSITIVE_INFINITY` or `Double.NEGATIVE_INFINITY`.

`Float.MIN_VALUE` and `Double.MIN_VALUE` are the smallest positive non-zero subnormal numbers, not the smallest normal numbers. The smallest normal values are `Float.MIN_NORMAL` and `Double.MIN_NORMAL`. Tests should cover both regions because relative precision and spacing between representable numbers change significantly near 0.

Java also has two signed zero values, positive and negative. They compare equal with `==`, yet have different sign bits:

```java
double positiveZero = +0.0d;
double negativeZero = -0.0d;

System.out.println(positiveZero == negativeZero); // true
System.out.println(Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)); // false
System.out.println(1.0d / positiveZero); // Infinity
System.out.println(1.0d / negativeZero); // -Infinity
```

If the system needs to preserve the sign of zero, inspect bits with `doubleToRawLongBits` or `floatToRawIntBits`. If business rules treat both zero values as equivalent, document that policy explicitly in the conversion function and tests.

## 4. Writing conversion functions with explicit contracts

The functions below use stable Java APIs and require no preview flags. The chosen contracts are as follows:

- Converting `int` to `byte`: accept only values within the `byte` range.
- Converting `double` to `int`: accept only finite whole numbers within the `int` range; reject `NaN`, infinities, fractional parts, and `-0.0` because `int` cannot preserve the negative sign of zero.
- Converting `double` to `float`: accept `NaN` and infinities if the result stays the same kind of special value; for other values, require converting back to `double` to recover the exact original bits. NaN payloads are not preserved by this example function.

```java
import java.util.Optional;
import java.util.OptionalInt;

static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}

static OptionalInt toIntExact(double value) {
    boolean negativeZero = value == 0.0d
            && Double.doubleToRawLongBits(value)
            == Double.doubleToRawLongBits(-0.0d);

    if (!Double.isFinite(value)
            || negativeZero
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}

static Optional<Float> toFloatExact(double value) {
    if (Double.isNaN(value)) {
        return Optional.of(Float.NaN);
    }

    float converted = (float) value;
    long originalBits = Double.doubleToRawLongBits(value);
    long roundTripBits = Double.doubleToRawLongBits((double) converted);

    if (originalBits != roundTripBits) {
        return Optional.empty();
    }
    return Optional.of(converted);
}
```

`Math.rint` returns the nearest integer as a `double`, picking the even number in ties. Comparing `value != Math.rint(value)` detects fractional parts without inventing an epsilon. Check `Double.isFinite` before casting so `NaN` or infinities are not mistakenly accepted as boundary integers. Rejecting `-0.0` is a strict policy to avoid losing the sign bit; if business logic treats `-0.0` and `+0.0` alike, you can remove the `negativeZero` check and add tests reflecting that policy.

## 5. Self-running boundary test suite without external libraries

Create a file named `NumericBoundaryTest.java`. Use Java `assert` to check boundary cases; the run command must include `-ea` to enable assertions.

```java
import java.util.Optional;
import java.util.OptionalInt;

public class NumericBoundaryTest {
    static Optional<Byte> toByteExact(int value) {
        if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
            return Optional.empty();
        }
        return Optional.of((byte) value);
    }

    static OptionalInt toIntExact(double value) {
        boolean negativeZero = value == 0.0d
                && Double.doubleToRawLongBits(value)
                == Double.doubleToRawLongBits(-0.0d);

        if (!Double.isFinite(value)
                || negativeZero
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            return OptionalInt.empty();
        }
        return OptionalInt.of((int) value);
    }

    static Optional<Float> toFloatExact(double value) {
        if (Double.isNaN(value)) {
            return Optional.of(Float.NaN);
        }
        float converted = (float) value;
        if (Double.doubleToRawLongBits(value)
                != Double.doubleToRawLongBits((double) converted)) {
            return Optional.empty();
        }
        return Optional.of(converted);
    }

    static void expectArithmeticException(Runnable operation) {
        try {
            operation.run();
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("Expected ArithmeticException");
    }

    public static void main(String[] args) {
        if (!NumericBoundaryTest.class.desiredAssertionStatus()) {
            throw new IllegalStateException("Run with -ea to enable assertions");
        }

        // int -> byte: both bounds valid, out of bounds rejected.
        assert toByteExact(Byte.MIN_VALUE).orElseThrow() == Byte.MIN_VALUE;
        assert toByteExact(Byte.MAX_VALUE).orElseThrow() == Byte.MAX_VALUE;
        assert toByteExact(Byte.MIN_VALUE - 1).isEmpty();
        assert toByteExact(Byte.MAX_VALUE + 1).isEmpty();

        // long -> int: Math.toIntExact preserves bounds and throws out of bounds.
        assert Math.toIntExact((long) Integer.MIN_VALUE) == Integer.MIN_VALUE;
        assert Math.toIntExact((long) Integer.MAX_VALUE) == Integer.MAX_VALUE;
        expectArithmeticException(() -> Math.toIntExact((long) Integer.MIN_VALUE - 1));
        expectArithmeticException(() -> Math.toIntExact((long) Integer.MAX_VALUE + 1));
        assert Integer.MAX_VALUE + 1 == Integer.MIN_VALUE; // regular addition wraps around
        expectArithmeticException(() -> Math.addExact(Integer.MAX_VALUE, 1));
        expectArithmeticException(() -> Math.addExact(Integer.MIN_VALUE, -1));
        expectArithmeticException(() -> Math.multiplyExact(Integer.MAX_VALUE, 2));

        // double -> int: bounds, adjacent values, fractions, and special numbers.
        assert toIntExact((double) Integer.MIN_VALUE).orElseThrow() == Integer.MIN_VALUE;
        assert toIntExact((double) Integer.MAX_VALUE).orElseThrow() == Integer.MAX_VALUE;
        assert toIntExact(Math.nextDown((double) Integer.MIN_VALUE)).isEmpty();
        assert toIntExact(Math.nextUp((double) Integer.MAX_VALUE)).isEmpty();
        assert toIntExact(123.0d).orElseThrow() == 123;
        assert toIntExact(-123.0d).orElseThrow() == -123;
        assert toIntExact(123.75d).isEmpty();
        assert toIntExact(-123.75d).isEmpty();
        assert toIntExact(Double.NaN).isEmpty();
        assert toIntExact(Double.POSITIVE_INFINITY).isEmpty();
        assert toIntExact(Double.NEGATIVE_INFINITY).isEmpty();
        assert toIntExact(+0.0d).orElseThrow() == 0;
        assert toIntExact(-0.0d).isEmpty();

        // double -> float: exact round-trip, rounding, underflow, and overflow.
        assert toFloatExact((double) Float.MAX_VALUE).orElseThrow() == Float.MAX_VALUE;
        assert toFloatExact(Math.nextUp((double) Float.MAX_VALUE)).isEmpty();
        assert toFloatExact((double) Float.MIN_VALUE).orElseThrow() == Float.MIN_VALUE;
        assert toFloatExact(Math.nextDown((double) Float.MIN_VALUE)).isEmpty();
        assert toFloatExact((double) 0.1f).orElseThrow() == 0.1f;
        assert toFloatExact(0.1d).isEmpty();
        assert Float.isNaN(toFloatExact(Double.NaN).orElseThrow());
        assert toFloatExact(Double.POSITIVE_INFINITY).orElseThrow()
                == Float.POSITIVE_INFINITY;
        assert toFloatExact(Double.NEGATIVE_INFINITY).orElseThrow()
                == Float.NEGATIVE_INFINITY;
        float negativeZero = toFloatExact(-0.0d).orElseThrow();
        assert Float.floatToRawIntBits(negativeZero)
                == Float.floatToRawIntBits(-0.0f);
        assert toFloatExact((double) Float.MAX_VALUE * 2.0d).isEmpty();
        assert toFloatExact((double) Float.MIN_VALUE / 2.0d).isEmpty();

        // IEEE 754: NaN, infinity, subnormal, and signed zero.
        double nan = Double.NaN;
        assert Double.isNaN(nan);
        assert !Double.isFinite(nan);
        assert !(nan == nan);
        assert !(nan < 0.0d);
        assert !(nan > 0.0d);
        assert Double.isInfinite(Double.POSITIVE_INFINITY);
        assert Double.isInfinite(Double.NEGATIVE_INFINITY);
        assert !Double.isFinite(Double.POSITIVE_INFINITY);
        assert Double.isFinite(Double.MIN_VALUE);
        assert Double.MIN_VALUE > 0.0d;
        assert Double.MIN_VALUE < Double.MIN_NORMAL;
        assert Float.MIN_VALUE > 0.0f;
        assert Float.MIN_VALUE < Float.MIN_NORMAL;
        assert Math.nextUp(0.0d) == Double.MIN_VALUE;
        assert Math.nextDown(0.0d) == -Double.MIN_VALUE;
        assert Float.MIN_VALUE / 2.0f == 0.0f;
        assert Double.MIN_VALUE / 2.0d == 0.0d;
        assert Float.isInfinite(Float.MAX_VALUE * 2.0f);
        assert Double.isInfinite(Double.MAX_VALUE * 2.0d);
        assert +0.0d == -0.0d;
        assert Double.doubleToRawLongBits(+0.0d)
                != Double.doubleToRawLongBits(-0.0d);

        // Regular casting is not data validation.
        assert (int) Double.NaN == 0;
        assert (int) Double.POSITIVE_INFINITY == Integer.MAX_VALUE;
        assert (int) Double.NEGATIVE_INFINITY == Integer.MIN_VALUE;
        assert (int) 12.9d == 12;
        assert (int) -12.9d == -12;
        assert (byte) 128 == -128;

        System.out.println("All numeric boundary checks passed.");
    }
}
```

Compile and run with a current JDK without preview flags:

```bash
javac -d out NumericBoundaryTest.java
java -ea -cp out NumericBoundaryTest
```

Expected output:

```text
All numeric boundary checks passed.
```

If a condition is false, the program stops at the corresponding assertion and points out the failing check line. You can translate these assertions into `assertEquals`, `assertTrue`, `assertFalse`, and `assertThrows` in JUnit if your project already uses JUnit; keep the boundary cases and conversion policies intact.

## 6. Common mistakes when testing floating-point numbers

- **Using `==` to detect NaN:** always use `Float.isNaN` or `Double.isNaN`.
- **Assuming infinity is the largest finite value:** `Float.MAX_VALUE` and `Double.MAX_VALUE` are finite; `POSITIVE_INFINITY` is larger than them and `isFinite` returns `false`.
- **Testing only the maximum value:** add values immediately below/above the boundary using `Math.nextDown` and `Math.nextUp`.
- **Using a fixed epsilon for all comparisons:** the size of one ULP scales with the magnitude of the number. Use `Math.ulp` or `nextUp`/`nextDown` when the goal is testing adjacent representations; use a tolerance only when the business contract allows error margins.
- **Ignoring subnormals:** `MIN_VALUE` is the smallest subnormal, whereas `MIN_NORMAL` is the smallest normal. Both groups have different precision behavior near 0.
- **Assuming casts will report errors:** narrowing conversions typically return a rounded, saturated, or bit-truncated value. Check beforehand if invalid data must be rejected.
- **Leaving policy for `-0.0` undefined:** numeric comparisons treat `-0.0` and `+0.0` as equal, yet some operations and bit representations distinguish them.
- **Testing only with happy-path examples:** always include valid, out-of-range, exact-boundary, just-outside-boundary, and special-value tests.

## 7. Relation to Primitive Patterns and current status

Primitive Patterns in JDK 27 once allowed writing exact conversion checks directly inside patterns, including converting from floating-point to integer and handling `NaN`, infinities, and signed zero. JEP 532 was the fifth preview. Following the 09/11/2026 withdrawal announcement, do not write new tests depending on that syntax for products that need to upgrade to JDK 28. If you need to maintain a JDK 27-only experimental branch, isolate preview code, pin the toolchain and runtime to JDK 27, and clearly mark them as historical compatibility tests.

For current code, test stable conversion functions such as the examples above. Tests must not only verify successful results; they must also verify that invalid data is rejected according to the contract. Whenever changing policies on signed zero, NaN payloads, or rounding, update both the functions and their corresponding test cases.

## References

- [Java Language Specification, Java SE 26 — Chapter 5: Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html): narrowing primitive conversions, integer and floating-point casting behavior.
- [Java Language Specification, Java SE 26 — Chapter 4: Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html): floating-point types, IEEE 754, NaN, infinities, and subnormals.
- [Float — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Float.html): `isFinite`, `isNaN`, `isInfinite`, `MIN_VALUE`, `MIN_NORMAL`, and bit conversions.
- [Double — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Double.html): special-value checks, `MIN_VALUE`, `MIN_NORMAL`, and raw bit representation.
- [Math — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html): `toIntExact`, `rint`, `nextUp`, `nextDown`, and `ulp`.
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): historical documentation on primitive patterns in Java 27.
- [Withdrawing the Primitive Patterns preview feature — Amber spec-experts, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): announcement halting development and removing the feature from JDK 28.
