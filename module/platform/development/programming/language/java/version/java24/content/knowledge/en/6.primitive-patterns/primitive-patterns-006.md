# Numeric precision, narrowing conversions, and boundary values

> **Chapter:** Primitive Patterns · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 2026-11-29.  
> This lesson studies the numeric conversion semantics of **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** on Java 24, how to recognize data loss, and how to replace it with standard Java in maintainable software. Primitive pattern examples are solely for **reproducing Java 24**; replacement examples use stable APIs/syntax.

## 1. Current status: primitive patterns are no longer suitable for new development

Primitive patterns were previewed across JDK 23 (JEP 455), JDK 24 (JEP 488), JDK 25 (JEP 507), JDK 26 (JEP 530), and **JDK 27 (JEP 532, fifth preview)**. However, on **2026-11-09**, the Java language team announced **halting development and planning removal of this entire preview from JDK 28**, even with `--enable-preview`. The stated reason is that the definition of exact numeric conversions needs to be reconsidered alongside Project Valhalla's numeric types design. Do not treat five preview iterations as proof that a feature is about to be standardized.

Update sources: [Inside Java, 2026-11-11 — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/), [Amber group announcement on 2026-11-09](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/), and [Oracle Java 27 — Primitive Types in Patterns](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html).

**Decisions when using this lesson:**

| Goal | Direction as of 11/2026 |
| --- | --- |
| Reading/re-testing Java 24 code using primitive `instanceof` or primitive `switch` | Use **JDK 24** and `--enable-preview` in an isolated test environment; understand JEP 488 rules accurately |
| Writing safe numeric conversion logic for new applications | Use **range checks, fractional checks, `Math.*Exact`, `BigDecimal`, or exact comparisons**, and cast only afterward |
| Upgrading an application from JDK 24/27 to JDK 28 when it releases | Plan to **replace preview syntax**, test, and recompile; per current announcements, the preview will not exist in JDK 28 |
| Wanting stable pattern matching | Use patterns and `instanceof`/`switch` standardized for your target JDK; withdrawing primitive patterns **does not mean all Java pattern matching is withdrawn** |

JDK 24 is a **non-LTS** branch and is not suitable as a long-term runtime as of 11/2026. The enduring value of this lesson is **not losing precision during type conversions**, rather than promoting preview syntax that has been announced for withdrawal.

## 2. Three frequently confused operations: widening, narrowing, and exact testing conversion

In Java, `byte`, `short`, `char`, `int`, and `long` are integer types; `float` and `double` are binary floating-point types. From **source S** to **target T**, distinguish:

- **Widening primitive conversion**: permitted by the language without an explicit cast in appropriate contexts. Yet **widening does not mean preserving every value**. `int → float`, `long → float`, and `long → double` can round.
- **Narrowing primitive conversion**: can overflow range, drop low/high bits, lose sign, truncate fractional parts, or saturate to boundary values. Casts usually **throw no exception**, allowing bugs to enter data silently.
- **Exact testing conversion** in JEP 488 (preview): a check returning *true* when converting the **specific value** to T loses no information. `instanceof T` checks; `instanceof T t` also binds the converted value to pattern variable `t` when the check succeeds.

Example in **Java 24 preview**:

```java
int amount = 127;

System.out.println(amount instanceof byte); // true: within [-128, 127]
if (amount instanceof byte b) {
    System.out.println("Convertible, b = " + b);
}

amount = 128;
System.out.println(amount instanceof byte); // false
System.out.println((byte) amount);           // -128: cast still runs, wrong value
```

If you use `instanceof byte` **without a pattern variable**, you still must cast after checking. If you use `instanceof byte b`, Java safely converts the value and binds variable `b`.

**Do not equate:** `(byte) x` is a cast that can lose data; JEP 488's `x instanceof byte b` is a **value-exact** conversion check. A variable declared as `int` does not necessarily hold a value suitable for `byte`.

## 3. Integer range limits

| Target type | Value range | Form of check before converting from `int` or `long` |
| --- | --- | --- |
| `byte` | −128 to 127 | `x >= Byte.MIN_VALUE && x <= Byte.MAX_VALUE` |
| `short` | −32,768 to 32,767 | `x >= Short.MIN_VALUE && x <= Short.MAX_VALUE` |
| `char` | 0 to 65,535 (16-bit unsigned) | `x >= Character.MIN_VALUE && x <= Character.MAX_VALUE` |
| `int` | −2³¹ to 2³¹−1 | `x >= Integer.MIN_VALUE && x <= Integer.MAX_VALUE` |
| `long` | −2⁶³ to 2⁶³−1 | If already `long`, keep as-is; when receiving floating-point, also check integrality and bounds |

`char` is a UTF-16 code unit type; using it as a numeric conversion target **does not mean the value is a valid Unicode code point for all text processing purposes**.

### Example at exact boundaries

```java
static void integerBoundaries() {
    int[] samples = {-129, -128, 0, 127, 128, 65_535, 65_536};

    for (int n : samples) {
        System.out.printf(
                "%7d -> byte=%s, short=%s, char=%s%n",
                n,
                n instanceof byte,
                n instanceof short,
                n instanceof char
        );
    }
}
```

Expected output under JEP 488 semantics:

| `n` | `n instanceof byte` | `n instanceof short` | `n instanceof char` |
| ---: | :---: | :---: | :---: |
| −129 | false | true | false |
| **−128** | **true** | true | false |
| 0 | true | true | true |
| **127** | **true** | true | true |
| 128 | false | true | true |
| **65,535** | false | false | **true** |
| **65,536** | false | false | false |

All checks above are **based on the specific value**. For example, `short → char` is not always true because `short` can be negative; `char → short` is not always true because `char` can exceed 32767.

### When integer casts corrupt data

```java
int n = 128;
byte truncated = (byte) n;       // -128: keeps only low 8 bits

char c = '\uffff';               // 65535
short signed = (short) c;        // -1: sign bit interpreted differently

long big = 2_147_483_648L;
int smaller = (int) big;         // -2147483648: overflows int boundary
```

Because narrowing casts from `int` or `long` to smaller integer types can keep only low bits, the post-cast value can *wrap around* and flip sign. Business logic should not rely on casts to validate inputs.

## 4. `float`/`double` precision: enough range, not necessarily enough bits

`float` has 24 bits of significand precision (including the implicit bit); `double` has 53 bits. Both have a **magnitude range** exceeding many integers, yet cannot represent every large integer accurately.

| Conversion | Preserves **every** source value? | Example |
| --- | :---: | --- |
| `byte/short/char → float/double` | Yes | `(float) Short.MAX_VALUE` |
| `int → long` | Yes | Any `int` |
| `int → double` | Yes | Any `int` |
| `float → double` | Yes for the **stored float value** | Stored `0.1f` value is preserved, though itself not equal to mathematical 0.1 |
| `int → float` | **No** | `16_777_217` becomes `16_777_216f` |
| `long → double` | **No** | `9_007_199_254_740_993L` becomes `9_007_199_254_740_992d` |
| `long → float` | **No** | Can round many low bits |
| `double → float` | **No** | Can round, overflow to infinity, or underflow to 0 |

Easy-to-verify thresholds:

- Every integer with magnitude at most **2²⁴ = 16,777,216** is exactly representable in `float`; **16,777,217** is not. Some integers above that threshold are still exactly representable if aligned with the quantization step.
- Every integer with magnitude at most **2⁵³ = 9,007,199,254,740,992** is exactly representable in `double`; **2⁵³+1** is not. Some larger values remain exact, so do not treat the threshold as a necessary and sufficient condition.
- `Float.MAX_VALUE` is unrelated to whether `float` can represent every `int` **exactly**: "value is within float range" differs from "float preserves the value".

Java 24 preview example:

```java
int exactFloat = 16_777_216;      // 2^24
int roundedFloat = 16_777_217;    // 2^24 + 1
System.out.println(exactFloat instanceof float);    // true
System.out.println(roundedFloat instanceof float);  // false

long exactDouble = 9_007_199_254_740_992L;        // 2^53
long roundedDouble = 9_007_199_254_740_993L;      // 2^53 + 1
System.out.println(exactDouble instanceof double);  // true
System.out.println(roundedDouble instanceof double);// false
```

When testing precision for `int → float`, you can compare `(double)(float) x` with `(double) x` because **every `int` is exactly representable in `double`**. For `long → double`, a similar comparison via `double` can be wrong; use exact numeric representations like `BigDecimal`/`BigInteger`.

## 5. Floating-point to integer: fractional parts, NaN, infinity, and the sign of zero

A Java cast from floating-point to integer **throws no exception** just because a number cannot be represented. Per the JLS, it truncates the fractional part toward zero, turns `NaN` into 0, and saturates at `MIN_VALUE`/`MAX_VALUE` when out of range.

```java
System.out.println((int) 3.75d);                    // 3
System.out.println((int) -3.75d);                   // -3
System.out.println((int) Double.NaN);               // 0
System.out.println((int) Double.POSITIVE_INFINITY); // 2147483647
System.out.println((int) Double.NEGATIVE_INFINITY); // -2147483648
```

**Exact testing** in JEP 488 validates exactness *before* letting a value pass:

| Source of type `double` | `x instanceof int` (Java 24 preview) | Explanation |
| --- | :---: | --- |
| `3.0d` | true | Integral and within `int` range |
| `3.75d` | false | Loses fractional part |
| `-3.75d` | false | Loses fractional part |
| `Integer.MAX_VALUE * 1.0d` | true | Fits positive boundary |
| `2_147_483_648.0d` | false | Exceeds positive `int` boundary |
| `Double.NaN` | false | `NaN` cannot convert to an exact integer |
| `Double.POSITIVE_INFINITY` | false | Infinity is not representable as an integer |
| `+0.0d` | true | Positive zero is represented accurately as int 0 |
| **`-0.0d`** | **false** | Integers **cannot store the negative sign of zero** |

### Why is `-0.0` a special case?

IEEE 754 has both `+0.0` and `-0.0`. Ordinary equality gives `-0.0d == 0.0d` as `true`, yet the two values have different sign bits:

```java
double positiveZero = +0.0d;
double negativeZero = -0.0d;

System.out.println(positiveZero == negativeZero); // true
System.out.println(
        Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)
); // false

System.out.println(positiveZero instanceof int); // true, JEP 488
System.out.println(negativeZero instanceof int); // false, JEP 488
```

Under JEP 488 rules, **floating-point → floating-point** for `NaN`, both signs of zero, and infinities is considered *exact* as defined by the specification; **floating-point → integer** for `NaN`, infinity, or `-0.0` is always *inexact*. Do not test `NaN` with `==`: under IEEE 754, `Double.NaN == Double.NaN` is false.

### Some boundary values when converting `double` to `float`

| `double x` | `x instanceof float` on Java 24 | Explanation |
| --- | :---: | --- |
| `0.5d` | true | Has exact binary representation in float |
| `0.1d` | false | 0.1 was already rounded when stored as double; converting to float rounds further |
| `Double.MAX_VALUE` | false | Converts to `+Infinity` in float |
| `Double.MIN_VALUE` | false | Smallest positive double underflows to `+0.0f` |
| `-0.0d` | true | Float preserves the sign of zero |
| `Double.POSITIVE_INFINITY` | true | Float also has the same infinity |
| `Double.NaN` | true | Specification treats NaN between floating-point types as exact |

**Do not assume "exact" means byte-for-byte:** `float` and `double` have different bit layouts; NaN payload bits are not a data-preservation contract of this check. Applications needing to preserve raw IEEE-754 payloads must work with `Float.floatToRawIntBits`, `Double.doubleToRawLongBits`, and dedicated storage designs.

## 6. Do not use a round-trip cast as an "exactness proof"

A check that looks plausible at first glance:

```java
// Buggy approach: converting back to source type may fail to detect data loss.
static boolean naiveByteToChar(byte x) {
    return (byte) (char) x == x;
}
```

With `x = -128`, `(char) x` becomes **65408**. Casting back to `byte` yields `-128` again, so `naiveByteToChar(-128)` returns **true**, even though the intermediate conversion completely altered the value. JEP 488 uses the concept of an **exactly promoted type**: promoting both the source value and target value to a type capable of lossless comparison before comparing.

```java
byte x = -128;
boolean wrong = (byte) (char) x == x; // true: wrong conclusion
boolean safe = (int) (char) x == (int) x; // false: detects data loss
```

Similarly, this check:

```java
long n = Long.MAX_VALUE;
double d = (double) n; // rounds to 2^63

boolean wrong = (long) d == n; // true because double->long cast saturates at MAX
```

Using standard Java, you can compare with **exact** decimal representation:

```java
import java.math.BigDecimal;

long n = Long.MAX_VALUE;
double d = (double) n;

boolean exact = BigDecimal.valueOf(n).compareTo(new BigDecimal(d)) == 0;
System.out.println(exact); // false
```

Note that `new BigDecimal(double)` represents the **exact binary value of the stored double**; `BigDecimal.valueOf(double)` prefers conversion via the shortest decimal string representation, so it is not equivalent when the goal is checking the exact stored floating-point bits.

Technical references: [Java 24 JEP 488 — JLS §5.7.1 Exact Testing Conversions](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html), [JLS 24 §5.1.2 and §5.1.3](https://docs.oracle.com/javase/specs/jls/se24/html/jls-5.html).

## 7. Java 24 preview practice with boundary value table

This is a **JDK 24** example to explore JEP 488, not a recommended pattern for new production code.

Create `PrimitiveBoundary24.java`:

```java
public class PrimitiveBoundary24 {
    private static void inspectInt(int value) {
        System.out.printf(
                "int=%d : byte=%s, char=%s, float=%s%n",
                value,
                value instanceof byte,
                value instanceof char,
                value instanceof float
        );
    }

    private static void inspectDouble(String name, double value) {
        System.out.printf(
                "%s : int=%s, float=%s%n",
                name,
                value instanceof int,
                value instanceof float
        );
    }

    public static void main(String[] args) {
        inspectInt(-128);
        inspectInt(127);
        inspectInt(128);
        inspectInt(16_777_216);
        inspectInt(16_777_217);

        inspectDouble("3.0", 3.0d);
        inspectDouble("3.75", 3.75d);
        inspectDouble("+0.0", +0.0d);
        inspectDouble("-0.0", -0.0d);
        inspectDouble("NaN", Double.NaN);
        inspectDouble("Infinity", Double.POSITIVE_INFINITY);
        inspectDouble("0.1", 0.1d);
    }
}
```

Compile and run with **JDK 24 itself**:

```text
javac -version
javac --enable-preview --release 24 -Xlint:preview PrimitiveBoundary24.java
java --enable-preview PrimitiveBoundary24
```

Use `--enable-preview` **both when compiling and when running** code that depends on preview features. `javac -version` must be Java 24; if you get `UnsupportedClassVersionError` mentioning minor version `65535`, verify that the runtime matches the compiler release. Java 24 preview class files are marked **major 68 / minor 65535**, so you cannot rely on another release's preview flag to load them.

The primitive `switch` example below illustrates combining exact conversion checks, yet **should not be relied on in code that must run on JDK 28**:

```java
static String sizeOf(long v) {
    return switch (v) {  // JEP 488: switch on long, primitive type patterns
        case byte b  -> "byte: " + b;
        case short s -> "short: " + s;
        case int i   -> "int: " + i;
        default      -> "long: " + v;
    };
}
```

Smaller branches must appear before larger ones; the compiler also enforces **dominance** and **exhaustiveness** rules, so do not treat `case` labels as a chain of forced casts. JDK 26 revised the definition of *unconditional exactness* to consider constant expressions and tightened dominance; therefore do not carry `switch` analysis rules from Java 24 to Java 26/27 without checking the target release specification.

Sources: [Oracle Java 24 — Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html), [Oracle Java 26 — Java Language Changes](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html).

## 8. Safe implementation in standard Java without primitive patterns

For systems requiring long-term upgradeability, replace preview checks with functions having explicit contracts: **if conversion would lose information, reject it**; cast only when valid.

```java
import java.math.BigDecimal;

public final class ExactNumbers {
    private ExactNumbers() {}

    public static byte toByteExact(int value) {
        if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
            throw new ArithmeticException("Outside byte range: " + value);
        }
        return (byte) value;
    }

    public static char toCharExact(int value) {
        if (value < Character.MIN_VALUE || value > Character.MAX_VALUE) {
            throw new ArithmeticException("Outside char range: " + value);
        }
        return (char) value;
    }

    public static int toIntExact(double value) {
        // Reject NaN, +/-Infinity, -0.0, fractional parts, and out-of-int-range values.
        if (!Double.isFinite(value)
                || Double.doubleToRawLongBits(value)
                        == Double.doubleToRawLongBits(-0.0d)
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            throw new ArithmeticException("Cannot convert double to int exactly");
        }
        return (int) value;
    }

    public static float toFloatExact(int value) {
        float target = (float) value;
        if ((double) target != (double) value) {
            throw new ArithmeticException("int -> float loses precision");
        }
        return target;
    }

    public static double toDoubleExact(long value) {
        double target = (double) value;
        if (BigDecimal.valueOf(value)
                .compareTo(new BigDecimal(target)) != 0) {
            throw new ArithmeticException("long -> double loses precision");
        }
        return target;
    }

    public static void main(String[] args) {
        System.out.println(toByteExact(127));        // 127
        System.out.println(toFloatExact(16_777_216)); // 1.6777216E7
        System.out.println(toIntExact(3.0d));         // 3
        System.out.println(toDoubleExact(1L << 53));  // 9.007199254740992E15

        // Each of the following should be rejected:
        // toByteExact(128);
        // toFloatExact(16_777_217);
        // toIntExact(-0.0d);
        // toIntExact(Double.NaN);
        // toDoubleExact(Long.MAX_VALUE);
    }
}
```

This is stable Java code that runs on modern JDKs without `--enable-preview`. These methods enforce a true **exact conversion contract** for each type pair; if an application wants *rounding per business policy*, state that policy explicitly (e.g., `RoundingMode.HALF_EVEN`, `HALF_UP`, or truncation toward 0) rather than calling it an "exact" conversion.

### Built-in APIs to prefer when appropriate

- `Math.toIntExact(long)` in standard Java: throws `ArithmeticException` if `long` is outside `int` range.
- `Math.addExact`, `Math.subtractExact`, `Math.multiplyExact`: detect **arithmetic overflow** for `int`/`long`; distinct from precision checks when casting to `float`.
- `Double.isFinite`/`Float.isFinite`: filter out `NaN` and infinities before converting to integers.
- `BigDecimal`/`BigInteger`: useful for financial calculations, large integers, and explicit precision and rounding policies; remember the distinction between `new BigDecimal(double)` and `BigDecimal.valueOf(double)` based on intent.
- `Byte/Short/Character/Integer.MIN_VALUE/MAX_VALUE` range checks and bit representations when `-0.0` preservation matters.

Business choice example: if a payment API receives monetary amounts from JSON as `double`, **do not cast directly to `int`**. Better yet, receive money as a decimal string/`BigDecimal` with specified units and scale; when data is already `double`, check finiteness, fractional part, value range, and sign of zero per contract before converting.

## 9. Mandatory test matrix for numeric inputs

When testing type conversions, a test suite must not use just a few "round" numbers. Select these boundary classes:

| Category | Values to test | Bug detected |
| --- | --- | --- |
| `byte` bounds | `-129, -128, 127, 128` | Sign wrap-around after narrowing |
| `short` bounds | `-32769, -32768, 32767, 32768` | Exceeding 16 bits |
| `char` bounds | `-1, 0, 65535, 65536` | Unsigned range confusion |
| `int` bounds | `(long) Integer.MIN_VALUE-1`, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `(long) Integer.MAX_VALUE+1` | Overflow during `long → int` |
| `float` precision | `2²⁴-1`, `2²⁴`, `2²⁴+1` | Widening `int → float` rounding |
| `double` precision | `2⁵³-1`, `2⁵³`, `2⁵³+1`, `Long.MAX_VALUE` | Widening `long → double` rounding, saturated reverse cast |
| Floating-point to integer | `3.0, 3.5, -3.5, -0.0, +0.0` | Loss of fractional part or zero sign |
| Special values | `NaN`, `+Infinity`, `-Infinity` | Coerced to 0 or bounds during cast |
| Floating-point bounds | `Float.MAX_VALUE`, `Double.MAX_VALUE`, `Double.MIN_VALUE` | Overflow/underflow when narrowing |

**Acceptance criteria:** For methods suffixed with `Exact`, every exact value must convert successfully and preserve its value per contract; every lossy value must be rejected **before casting**. For real-world data, add format tests, JSON/CSV parser tests, missing/null value tests, and business-range checks.

Do not treat `Double.compare`, `==`, or round-trip casts as universal "exact" checks across all type pairs. Specifically:

- With `-0.0`, `==` does not distinguish sign and can lead to wrong conclusions.
- With `NaN`, `==` evaluates to false even when comparing two NaNs.
- With large `long` values, casting floating-point back to `long` can saturate at bounds, creating **false positives**.
- With `byte ↔ char`, a two-way cast can return the same bits while losing sign information.

## 10. Decisions to document during upgrades

1. **Locate source code using primitive patterns:** find `instanceof byte`/`short`/`int`/`float`, primitive patterns in `switch`, and record patterns with primitive conversions. Do not confuse them with standardized `instanceof` on reference types.
2. **Replace with standard checks:** range, integrality, finiteness, `-0.0`, and floating-point precision, then cast; name methods after their contracts (`toByteExact`, `toIntExact`).
3. **Separate rounding policies from conversions:** if data loss is acceptable, explicitly document whether callers require `truncate`, `floor`, `ceil`, or `round` and how overflow is handled.
4. **Recompile for a supported JDK:** Java 24 preview classes have `major=68, minor=65535`; they cannot run on Java 25/26/27 JVMs even with `--enable-preview`, and JDK 28 plans to remove the feature syntax itself.
5. **Test realistically:** run boundary matrices for all numeric types used; for financial systems, large numbers, or device telemetry, compare against an independent higher-precision source to catch rounding/saturation.
6. **Track replacement features:** the Java language team mentioned researching *Constant Patterns*, yet as of 2026-11-29 that idea must not be treated as a finished API or syntax supported in JDK 24.

## Comprehension check questions

**1. Why is `int → float` a widening conversion yet `16_777_217 instanceof float` (on Java 24) returns false?** Widening classifies type convertibility; *exact testing* checks whether the specific value is preserved. `float` cannot represent 2²⁴+1 accurately.

**2. Is `-0.0d` equal to `0.0d`? And is converting it to `int` exact?** `==` yields true, yet their sign bits differ. Converting `-0.0d` to `int` loses the sign, so it is inexact under JEP 488.

**3. Can `(long)(double)n == n` tell whether `long → double` is exact?** No. `Long.MAX_VALUE` is a counterexample because the `double → long` cast saturates.

**4. Why does a negative `short` not convert exactly to `char`?** Because `char` represents only 0..65535; the bit pattern can be transferred, yet the numeric meaning changes.

**5. Should you start using `x instanceof byte b` in a new Java project in November 2026?** No: the feature remains preview in JDK 27 and has been announced for planned removal in JDK 28. Use standard Java range and precision checking functions.

## References

1. [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488) and [Java 24 JLS Supplement §5.7 — Testing Contexts](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): definitions of exact conversions, special values, exactly promoted types, and dominance.
2. [JLS Java 24 — Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se24/html/jls-5.html): widening, narrowing, overflow, floating-point to integer.
3. [Oracle Java 24 — Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html): primitive `instanceof` expressions, `switch` patterns, and conversion pitfalls.
4. [Oracle Java 27 — Primitive Types in Patterns (Fifth Preview)](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) and [Oracle Java 26 — Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): preview status and per-release changes.
5. [Inside Java — Withdrawing the Primitive Patterns Preview Feature (2026-11-11)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) and [official announcement on the Amber mailing list (2026-11-09)](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/): decision to halt development, planned removal from JDK 28.
6. [Java SE API — `Math.toIntExact(long)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html), [`BigDecimal`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html), and [`Double`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html): stable alternatives for controlling precision and boundary values.

> **Remember:** Rules about value ranges, signed zero, rounding, and overflow remain highly valuable in modern Java. Conversely, **primitive patterns syntax is a preview being withdrawn**, so use it only to read/test Java 24; for code that needs development or upgrades, express exact conversion contracts in standard Java and thoroughly test boundary values.
