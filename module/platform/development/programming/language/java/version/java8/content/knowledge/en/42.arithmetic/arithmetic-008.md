# `nextDown` and Adjacent Floating-Point Values in Java 8

## 1. When "slightly smaller" does not mean subtracting an arbitrary epsilon

In floating-point computation, a seemingly simple question is: **"What is the largest `double` value that is still less than 1.0?"** Writing `1.0 - 0.000001` only finds some number smaller than 1.0—it does not prove you found the **closest representable value to 1.0**. Subtracting too small an amount can even leave the value unchanged due to floating-point rounding.

Java provides:

```java
double previous = Math.nextDown(1.0d);
// 0.9999999999999999

float previousFloat = Math.nextDown(1.0f);
// 0.99999994
```

`Math.nextDown(x)` returns the **floating-point value adjacent to `x` in the direction of negative infinity** (*negative infinity*), over the set of values representable by the **input type**. It is not a fixed-step subtraction, does not automatically widen `float` to `double` and return `double`, and is not a currency rounding tool.

The lesson **"nextDown and Adjacent Floating-Point Values"** belongs to the **Arithmetic** topic in the **Java 8** module and covers: floating-point representation, both overloads of `nextDown`, `nextUp`/`nextAfter`/`ulp`, asymmetry at powers of two, subnormal values, signed zeros, `NaN`/infinities, interval boundary checks, comparison/precision issues, common pitfalls, and exercises. **Seven standalone Java programs** in this lesson were compiled with `javac --release 8` and run to verify stdout. All APIs remain useful on modern JDKs, without relying on internal APIs or legacy workarounds.

**Core idea:** `nextDown(x)` takes **one step on the grid of representable `float` or `double` values** toward smaller numbers. Step size varies with the magnitude of `x`, and special values must follow Java's IEEE 754 semantics.

## 2. Two overloads of `Math.nextDown`

Java 8 has two methods with the same name:

```java
public static double nextDown(double d)
public static float  nextDown(float f)
```

Example:

```java
double d = Math.nextDown(1.0);  // double
float  f = Math.nextDown(1.0f); // float
```

What matters is the **literal suffix `f`**:

- `1.0` is a `double` literal; the call takes/returns `double`.
- `1.0f` is a `float` literal; the call takes/returns `float`.
- Casting `float` to `double` before calling `nextDown` steps on the **`double` grid**, not the `float` grid.
- You cannot take one `nextDown(double)` step, cast back to `float`, and assume you got `nextDown(float)`. The adjacent `double` may round back to the original `float` value.

This difference comes from **representation precision**:

| Type | Width | Significand precision | Example value immediately below 1 |
| --- | --- | --- | --- |
| `float` | 32 bits | 24 bits of binary precision (including hidden bit for normal numbers) | `0.99999994` |
| `double` | 64 bits | 53 bits of binary precision (including hidden bit for normal numbers) | `0.9999999999999999` |

For normal numbers of the same magnitude, `double` has vastly smaller steps than `float`.

### Representable value grid model

IEEE 754 binary32/binary64 represents only **a finite set of finite values** plus special values. Between two adjacent values there is no other representable value **of that same type**, even though infinitely many real numbers exist on the mathematical number line.

Visualization:

```text
... ---- previous ---- x ---- next ---- ...
         ^             ^       ^
      nextDown(x)       x    nextUp(x)
```

Spacings in the diagram are not always equal. Specifically at boundaries between binary exponent ranges, stepping left and stepping right can differ in length.

## 3. Exact contract of `nextDown`

Per the Java SE 8 API, `Math.nextDown(double d)` and `Math.nextDown(float f)` return **the adjacent representable value in the direction of negative infinity**. The semantics are equivalent to:

```java
Math.nextAfter(d, Double.NEGATIVE_INFINITY);
Math.nextAfter(f, Float.NEGATIVE_INFINITY);
```

However, the dedicated `nextDown` methods express direction more clearly and may be implemented more efficiently than the equivalent `nextAfter` calls.

Special cases:

| Input `double x` | `Math.nextDown(x)` |
| --- | --- |
| `1.0` | `0.9999999999999999` |
| `0.0` | `-Double.MIN_VALUE` |
| `-0.0` | `-Double.MIN_VALUE` |
| `Double.MIN_VALUE` | `+0.0` |
| `-Double.MIN_VALUE` | `-2.0 * Double.MIN_VALUE` |
| `Double.MIN_NORMAL` | Largest positive subnormal |
| `Double.POSITIVE_INFINITY` | `Double.MAX_VALUE` |
| `Double.NEGATIVE_INFINITY` | `Double.NEGATIVE_INFINITY` (no smaller value exists) |
| `-Double.MAX_VALUE` | `Double.NEGATIVE_INFINITY` |
| `Double.NaN` | `NaN` |

The table reflects Java's arithmetic semantics and special representations. The two signed zeros are examined separately because `==` comparison and bit representation behave differently.

**Do not add/subtract an arbitrary epsilon.** When you want the "highest `double` strictly below 1.0", `nextDown(1.0d)` is far more accurate than `1.0 - 1e-12` or `1.0 - Double.MIN_VALUE` (the latter is too small and subtraction rounds back to 1.0).

## 4. Java 8 Example 1 — one step below and above 1.0

**`NextDownBasicsDemo.java`** prints decimal values, binary-hex floating-point strings, and step sizes around 1.0. It also verifies adjacency via raw bits **specifically for positive numbers near 1.0**.

```java
public class NextDownBasicsDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        double one = 1.0;
        double down = Math.nextDown(one);
        double up = Math.nextUp(one);

        check(down < one && up > one, "ordering");
        check(Math.nextUp(down) == one, "adjacent below");
        check(Math.nextDown(up) == one, "adjacent above");

        check(Double.doubleToRawLongBits(one)
              - Double.doubleToRawLongBits(down) == 1L,
              "one raw representation step below");
        check(Double.doubleToRawLongBits(up)
              - Double.doubleToRawLongBits(one) == 1L,
              "one raw representation step above");

        System.out.println("down1=" + down);
        System.out.println("up1=" + up);
        System.out.println("hexDown=" + Double.toHexString(down));
        System.out.println("hexOne=" + Double.toHexString(one));
        System.out.println("hexUp=" + Double.toHexString(up));
        System.out.println("ulpOne=" + Math.ulp(one));
        System.out.println("deltaBelow=" + (one - down));
        System.out.println("deltaAbove=" + (up - one));
        System.out.println("adjacentRawBits=true");
        System.out.println("PASS");
    }
}
```

Compile and run on JDK 8:

```bash
javac -encoding UTF-8 NextDownBasicsDemo.java
java NextDownBasicsDemo
```

On a modern JDK, you can enforce Java 8 API level:

```bash
javac --release 8 -encoding UTF-8 NextDownBasicsDemo.java
java NextDownBasicsDemo
```

**Verified stdout:**

```text
down1=0.9999999999999999
up1=1.0000000000000002
hexDown=0x1.fffffffffffffp-1
hexOne=0x1.0p0
hexUp=0x1.0000000000001p0
ulpOne=2.220446049250313E-16
deltaBelow=1.1102230246251565E-16
deltaAbove=2.220446049250313E-16
adjacentRawBits=true
PASS
```

**Explanation:**

1. Immediately below 1.0 is `0.9999999999999999`; immediately above is `1.0000000000000002`.
2. `Double.toHexString` prints binary-base-16 form: `1.0` sits on an exponent boundary, so the value below it has a significand near 2 and an exponent one lower.
3. `Math.ulp(1.0)` returns one ULP of 1.0 by API definition, which here equals the step **above** 1.0.
4. `1.0 - nextDown(1.0)` is only **half** of `Math.ulp(1.0)` because 1.0 lies on the boundary between two binades.
5. Checking a raw-bit difference of 1 applies only to positive normal numbers near 1.0 in this example, **not** as a replacement for `nextDown` across all signs, zeros, infinities, or `NaN`.
6. `Math.nextUp(Math.nextDown(1.0)) == 1.0` and its inverse hold as invariants at this finite point.

## 5. ULP and why floating-point spacing is not constant

`ULP` stands for *unit in the last place*. In Java, `Math.ulp(x)` returns a positive step magnitude per the API specification for `x` (`NaN`/infinity have special rules). A common misconception is:

> "Just compute `x - Math.ulp(x)` and you always get `Math.nextDown(x)`."

**This is false for arbitrary `x`.** At `x = 1.0`, we just measured:

```text
Math.ulp(1.0)                    = 2.220446049250313E-16
1.0 - Math.nextDown(1.0)         = 1.1102230246251565E-16
Math.nextUp(1.0) - 1.0           = 2.220446049250313E-16
```

Stepping left is **half** of stepping right. Reason: exact powers of 2 are boundaries between binary exponent intervals. Within the interior of a single binade, spacing between adjacent normal numbers is uniform.

### Spacing scales with magnitude

Near large values, representable numbers sit much farther apart on the real line; near 0, tiny subnormal values fill the gap.

```text
Near 1.0:      step around 10^-16 for double
Near 10^16:    step around 1 unit or multiple units
Near 0:        subnormals exist, step Double.MIN_VALUE
```

These lines illustrate **order of magnitude only**, not an exact ULP table for every number. Each step size depends on exponent and normal vs. subnormal encoding.

Therefore:

- Do not pick a single fixed absolute epsilon to compare both tiny and huge values.
- When you need the exact **adjacent representable value**, use `nextDown`/`nextUp`.
- When you need a measure of local resolution, `Math.ulp` works if you account for asymmetry around powers of two.
- When exact decimal arithmetic is needed, choose `BigDecimal` constructed from strings with explicit rounding rules.

## 6. Signed zero: `+0.0` and `-0.0` have distinct bit patterns, yet compare equal with `==`

Java `double` and `float` have **two signed zeros** per IEEE 754:

```java
double plusZero = +0.0d;
double minusZero = -0.0d;

System.out.println(plusZero == minusZero); // true
System.out.println(Double.compare(minusZero, plusZero)); // -1
```

Although `==` treats them as numerically equal, their raw bits differ, and `Double.compare(-0.0,+0.0)` distinguishes them under the total order defined by `Double`.

### Does `nextDown(0.0)` return `-0.0`?

**No.** Per Java SE 8 `Math.nextDown`:

```text
Math.nextDown(+0.0d) -> -Double.MIN_VALUE
Math.nextDown(-0.0d) -> -Double.MIN_VALUE
```

Because `-Double.MIN_VALUE` is the **negative finite `double` smallest in magnitude**, i.e., the non-zero negative number closest to 0.

If you want a negative-signed zero from positive zero, negating or using `Math.copySign(0.0,-1.0)` has different semantics and is **not** `nextDown`. Note also that `Math.nextAfter(+0.0,-0.0)` returns `-0.0` because the two arguments compare equal and `nextAfter` returns **`direction`** in that special case. A dedicated example follows.

## 7. Subnormals: the region between 0 and the smallest positive normal number

Easily confused constants:

- `Double.MIN_VALUE` is the **smallest positive non-zero `double`**, a **subnormal** number around `4.9E-324`.
- `Double.MIN_NORMAL` is the **smallest positive normal `double`**, around `2.2250738585072014E-308`.
- `Double.MAX_VALUE` is the **largest finite positive `double`**, not infinity.
- `Double.NEGATIVE_INFINITY` and `Double.POSITIVE_INFINITY` are special values outside the finite numbers.

Specifically:

```text
Math.nextDown(Double.MIN_VALUE)    -> +0.0
Math.nextUp(-Double.MIN_VALUE)     -> -0.0
Math.nextDown(Double.MIN_NORMAL)   -> largest positive subnormal
Math.nextDown(-Double.MIN_VALUE)   -> -2 * Double.MIN_VALUE
```

**Never assume `MIN_VALUE` is the most negative value** just because in integer types (like `Integer.MIN_VALUE`) `MIN_VALUE` means the lowest signed number. For `Double.MIN_VALUE` and `Float.MIN_VALUE`, it is the **smallest positive non-zero** number.

### At the normal/subnormal boundary

`Double.toHexString(Math.nextDown(Double.MIN_NORMAL))` gives:

```text
0x0.fffffffffffffp-1022
```

This is the largest positive subnormal value. Calling `Math.nextUp` on it returns `Double.MIN_NORMAL`. Adjacency across this boundary follows the floating-point standard.

## 8. Java 8 Example 2 — signed zeros and subnormals

**`SignedZeroSubnormalDemo.java`** inspects raw bits to distinguish `+0.0` from `-0.0` and uses `toHexString` to verify the edge of the subnormal range.

```java
public class SignedZeroSubnormalDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        double downPlusZero = Math.nextDown(+0.0);
        double downMinusZero = Math.nextDown(-0.0);
        double downMinPositive =
            Math.nextDown(Double.MIN_VALUE);
        double upMinNegative =
            Math.nextUp(-Double.MIN_VALUE);
        double belowMinNormal =
            Math.nextDown(Double.MIN_NORMAL);

        check(downPlusZero == -Double.MIN_VALUE,
              "positive zero");
        check(downMinusZero == -Double.MIN_VALUE,
              "negative zero");
        check(Double.doubleToRawLongBits(downMinPositive)
              == Double.doubleToRawLongBits(+0.0),
              "positive zero result");
        check(Double.doubleToRawLongBits(upMinNegative)
              == Double.doubleToRawLongBits(-0.0),
              "negative zero result");
        check(Double.toHexString(belowMinNormal)
              .equals("0x0.fffffffffffffp-1022"),
              "last subnormal");
        check(-0.0 == +0.0,
              "== compares zeros equal");
        check(Double.doubleToRawLongBits(-0.0)
              != Double.doubleToRawLongBits(+0.0),
              "different signed zero representations");

        System.out.println("downPositiveZero=" + downPlusZero);
        System.out.println("downNegativeZero=" + downMinusZero);
        System.out.println("downSmallestPositive="
            + downMinPositive);
        System.out.println("upSmallestNegative="
            + upMinNegative);
        System.out.println("bothZeroCompareEqual=true");
        System.out.println("signedZeroDistinctBits=true");
        System.out.println("downMinNormalHex="
            + Double.toHexString(belowMinNormal));
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 SignedZeroSubnormalDemo.java
java SignedZeroSubnormalDemo
```

**Verified stdout:**

```text
downPositiveZero=-4.9E-324
downNegativeZero=-4.9E-324
downSmallestPositive=0.0
upSmallestNegative=-0.0
bothZeroCompareEqual=true
signedZeroDistinctBits=true
downMinNormalHex=0x0.fffffffffffffp-1022
PASS
```

**Explanation:**

1. Stepping downward from either zero moves to `-Double.MIN_VALUE`, not stopping at `-0.0`.
2. Stepping down from the smallest positive subnormal produces `+0.0`.
3. Stepping up from the negative subnormal closest to 0 produces `-0.0`.
4. `-0.0 == +0.0` evaluates to `true`; comparing raw bits reveals two distinct representations.
5. The value immediately below `Double.MIN_NORMAL` is the largest subnormal, shown in hex notation.
6. Avoid silently losing the sign of zero when exact bit checks, binary serialization, or sign-sensitive numerical algorithms require it.

## 9. `float` and `double`: same method name, different value grids

`float` has lower precision and a narrower exponent range than `double`. Hence:

```java
float f = Math.nextDown(1.0f);
double d = Math.nextDown(1.0d);
```

produce two different numbers:

```text
float  -> 0.99999994
double -> 0.9999999999999999
```

A common trap:

```java
float x = 1.0f;
float wrongIdea = (float) Math.nextDown((double) x);
```

The `double` immediately below 1.0 is too close to 1.0 for `float`'s resolution; casting back to `float` rounds right back to **`1.0f` itself**, whereas `Math.nextDown(1.0f)` genuinely steps down to `0.99999994f`.

**Rule:** when an algorithm needs the predecessor in `float`, call the `float` overload; when working in `double`, call the `double` overload. Never mix casts between the two types when "adjacency" must be exact.

## 10. Java 8 Example 3 — comparing `float` and `double` resolution

**`FloatAndDoubleDemo.java`** compares both overloads, ULP, and behavior near zero in `float`.

```java
public class FloatAndDoubleDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        float below = Math.nextDown(1.0f);
        float above = Math.nextUp(1.0f);
        double belowDouble = Math.nextDown(1.0d);
        float belowZero = Math.nextDown(0.0f);

        check(below < 1.0f && above > 1.0f,
              "float neighbors");
        check(Math.nextUp(below) == 1.0f,
              "float adjacent");
        check(Math.nextDown(above) == 1.0f,
              "float adjacent reverse");
        check(belowDouble < 1.0d,
              "double neighbor");
        check(belowZero == -Float.MIN_VALUE,
              "float zero");
        check(Float.isNaN(Math.nextDown(Float.NaN)),
              "float NaN");

        System.out.println("floatBelowOne=" + below);
        System.out.println("floatAboveOne=" + above);
        System.out.println("floatUlpOne=" + Math.ulp(1.0f));
        System.out.println("floatMinusBelow="
            + (1.0f - below));
        System.out.println("doubleBelowOne=" + belowDouble);
        System.out.println("floatBelowZero=" + belowZero);
        System.out.println("floatNaN=true");
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 FloatAndDoubleDemo.java
java FloatAndDoubleDemo
```

**Verified stdout:**

```text
floatBelowOne=0.99999994
floatAboveOne=1.0000001
floatUlpOne=1.1920929E-7
floatMinusBelow=5.9604645E-8
doubleBelowOne=0.9999999999999999
floatBelowZero=-1.4E-45
floatNaN=true
PASS
```

At `1.0f`, stepping down is also **half** an ULP of `1.0f`, matching the `double` pattern. Yet `float` steps are much coarser. `Float.MIN_VALUE` is the smallest positive subnormal `float`, while `Double.MIN_VALUE` is the smallest positive subnormal `double`: they differ in both magnitude and type.

### Do not use `float` to hold money expecting zero error

Binary floating-point types cannot represent many decimal fractions like `0.1` finitely and accurately. Choosing `float` merely to save memory without accounting for precision and range errors is risky. For business logic requiring exact decimals, prefer overflow-checked integers in minor units or `BigDecimal` per domain rules.

## 11. `NaN` and infinities: `nextDown` does not always return a smaller finite number

Imagine writing:

```java
double previous = Math.nextDown(value);
if (previous < value) {
    // Stepped to a smaller value.
}
```

For most finite numbers, the check holds. However:

- If `value=Double.NaN`, the result is `NaN`. Ordered comparisons such as `<` and `>` with `NaN` always evaluate to `false`.
- If `value=Double.NEGATIVE_INFINITY`, the result remains negative infinity. No smaller `double` exists.
- If `value=Double.POSITIVE_INFINITY`, stepping down yields `Double.MAX_VALUE`, the largest positive finite number.
- If `value=-Double.MAX_VALUE`, stepping down yields `Double.NEGATIVE_INFINITY`. The result is no longer finite.

Consequently, any algorithm requiring "the finite value immediately below" must **validate input preconditions** and boundary cases. Never assume `nextDown(x)` is finite whenever `x` is finite.

### Checking special values properly

Java 8 provides:

```java
Double.isNaN(x);
Double.isInfinite(x);
Double.isFinite(x);

Float.isNaN(f);
Float.isInfinite(f);
Float.isFinite(f);
```

Never test for `NaN` with `x == Double.NaN`: that expression is always `false`. Use `Double.isNaN(x)`. Do not use `Double.isFinite` if your domain intentionally treats infinity as a valid sentinel; define an explicit boundary contract instead.

## 12. Java 8 Example 4 — `NaN`, `±Infinity`, and finite limits

**`SpecialValuesDemo.java`** tests cases that cannot be guessed by "subtracting a tiny amount".

```java
public class SpecialValuesDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        double downPositiveInfinity =
            Math.nextDown(Double.POSITIVE_INFINITY);
        double downNegativeInfinity =
            Math.nextDown(Double.NEGATIVE_INFINITY);
        double downNegativeMax =
            Math.nextDown(-Double.MAX_VALUE);
        double upPositiveMax =
            Math.nextUp(Double.MAX_VALUE);

        boolean nanStaysNaN =
            Double.isNaN(Math.nextDown(Double.NaN));
        boolean finiteMax =
            Double.isFinite(downPositiveInfinity);

        check(downPositiveInfinity == Double.MAX_VALUE,
              "+infinity");
        check(downNegativeInfinity == Double.NEGATIVE_INFINITY,
              "-infinity");
        check(downNegativeMax == Double.NEGATIVE_INFINITY,
              "-max");
        check(upPositiveMax == Double.POSITIVE_INFINITY,
              "+max");
        check(nanStaysNaN && finiteMax,
              "special cases");

        System.out.println("nextDownPositiveInf="
            + downPositiveInfinity);
        System.out.println("nextDownNegativeInf="
            + downNegativeInfinity);
        System.out.println("nextDownNegMax="
            + downNegativeMax);
        System.out.println("nextUpPositiveMax="
            + upPositiveMax);
        System.out.println("nanStaysNaN=" + nanStaysNaN);
        System.out.println("finiteCheckMax=" + finiteMax);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 SpecialValuesDemo.java
java SpecialValuesDemo
```

**Verified stdout:**

```text
nextDownPositiveInf=1.7976931348623157E308
nextDownNegativeInf=-Infinity
nextDownNegMax=-Infinity
nextUpPositiveMax=Infinity
nanStaysNaN=true
finiteCheckMax=true
PASS
```

**Lesson:** at the positive extreme, stepping down from `+∞` produces the largest finite positive number; at the negative extreme, `nextDown(-Double.MAX_VALUE)` reaches `-∞`. From `-∞`, stepping down moves no further. For `NaN`, the result stays `NaN`. In particular, **`nextDown` is not a filter that guarantees a finite result**.

## 13. How `nextDown`, `nextUp`, and `nextAfter` differ

Java SE 8 supports three related APIs:

| API | Meaning |
| --- | --- |
| `Math.nextDown(x)` | Adjacent representable value toward `-∞` |
| `Math.nextUp(x)` | Adjacent representable value toward `+∞` |
| `Math.nextAfter(start, direction)` | Adjacent representable value from `start` toward `direction`, or `direction` when both arguments compare equal |

For ordinary values:

```java
Math.nextDown(x) ==
    Math.nextAfter(x, Double.NEGATIVE_INFINITY);
```

Under the API contract, they are semantically equivalent when called with matching overloads. `nextAfter` is more general when the target direction is arbitrary rather than `±∞`.

### `nextAfter` and signed zeros

An easily overlooked difference:

```text
Math.nextDown(+0.0)          -> -Double.MIN_VALUE
Math.nextAfter(+0.0, -0.0)   -> -0.0
```

Because `+0.0` and `-0.0` **compare equal** under floating-point operators, `nextAfter(start,direction)` specifically returns `direction` when both arguments compare equal. That reflects **different input intent**: a fixed `-∞` direction differs from aiming at `-0.0`.

Another relation:

```text
Math.nextAfter(-0.0, +0.0)   -> +0.0
Math.nextDown(-Double.MIN_VALUE) -> -2 * Double.MIN_VALUE
```

If you need to inspect the raw sign bit of zero, use `Double.doubleToRawLongBits`/`Double.compare`. Never rely on `==` to tell the two zeros apart.

## 14. Java 8 Example 5 — `nextAfter` and signed zeros

**`NextAfterDirectionDemo.java`** compares `nextDown` against `nextAfter` toward negative infinity, and tests `direction = ±0.0`.

```java
public class NextAfterDirectionDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        double one = 1.0;
        boolean equivalent =
            Math.nextDown(one)
            == Math.nextAfter(
                one, Double.NEGATIVE_INFINITY);

        long minusZeroBits =
            Double.doubleToRawLongBits(-0.0);
        long plusZeroBits =
            Double.doubleToRawLongBits(+0.0);

        boolean towardsMinusZero =
            Double.doubleToRawLongBits(
                Math.nextAfter(+0.0, -0.0))
            == minusZeroBits;
        boolean towardsPlusZero =
            Double.doubleToRawLongBits(
                Math.nextAfter(-0.0, +0.0))
            == plusZeroBits;

        boolean downZeroIsNegativeSubnormal =
            Math.nextDown(+0.0)
            == -Double.MIN_VALUE;
        boolean adjacentBelowNegMin =
            Math.nextDown(-Double.MIN_VALUE)
            == -2.0 * Double.MIN_VALUE;
        boolean sameStartDirection =
            Math.nextAfter(1.0, 1.0) == 1.0;

        check(equivalent, "nextDown versus nextAfter");
        check(towardsMinusZero && towardsPlusZero,
              "signed zero direction");
        check(downZeroIsNegativeSubnormal,
              "zero nextDown");
        check(adjacentBelowNegMin,
              "negative subnormal step");
        check(sameStartDirection,
              "nextAfter equal returns direction");

        System.out.println("downEqualsNextAfter="
            + equivalent);
        System.out.println(
            "nextAfterPosZeroToNegZeroIsNegZero="
            + towardsMinusZero);
        System.out.println(
            "nextAfterNegZeroToPosZeroIsPosZero="
            + towardsPlusZero);
        System.out.println("downOfPosZeroIsNegMin="
            + downZeroIsNegativeSubnormal);
        System.out.println("downOfNegMinIsTwiceNegMin="
            + adjacentBelowNegMin);
        System.out.println("equalDirectionReturnsSame="
            + sameStartDirection);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 NextAfterDirectionDemo.java
java NextAfterDirectionDemo
```

**Verified stdout:**

```text
downEqualsNextAfter=true
nextAfterPosZeroToNegZeroIsNegZero=true
nextAfterNegZeroToPosZeroIsPosZero=true
downOfPosZeroIsNegMin=true
downOfNegMinIsTwiceNegMin=true
equalDirectionReturnsSame=true
PASS
```

**Interpretation:** `nextDown(1.0)` matches `nextAfter(1.0, -∞)`. Yet when `direction` is a signed zero, `nextAfter` returns that target zero without stepping into subnormals. On the negative side, `nextDown(-Double.MIN_VALUE)` moves farther from 0 to `-2` times the smallest subnormal.

## 15. Why not manipulate raw bits manually instead of `nextDown`?

`double` uses a 64-bit representation, and bit ordering among positive normal numbers might tempt someone to "just subtract 1 from the raw bits". That approach is **not generally valid**:

- For positive numbers, stepping down corresponds to decreasing raw bits.
- For negative numbers, the mapping between raw bits and arithmetic order runs in the opposite direction; ad-hoc raw-bit arithmetic is error-prone.
- At `±0.0`, the sign bit creates a special transition point.
- For `NaN`, multiple payload bit patterns have no ordinary arithmetic ordering.
- At `±Infinity` or the normal/subnormal boundary, unguarded bit increments/decrements can produce unintended values.
- For `float`, the bit layout differs and requires `Float.floatToRawIntBits` for debugging rather than `double` logic.

**Solution:** use `Math.nextDown`/`Math.nextUp` in numerical algorithms; use `Double.doubleToRawLongBits` only for representation inspection, binary serialization, or bit-level debugging.

### Hex format for exact inspection

`Double.toHexString(x)` displays floating-point values in hex-exponent notation without guessing from short decimal strings:

```text
Math.nextDown(1.0) = 0x1.fffffffffffffp-1
1.0                = 0x1.0p0
Math.nextUp(1.0)   = 0x1.0000000000001p0
```

These are three consecutive values in `double`. Hex notation is great for exact tests, though not a format end users expect in a UI.

## 16. Using `nextDown` to find an *exclusive* upper bound when truly needed

One technical use of `nextDown` is finding the largest finite `double` strictly below a threshold `high` **that is already exactly represented as a `double`**.

For example, the interval:

```text
[0.0, 1.0)
```

includes `0.0` and numbers strictly less than `1.0`, **excluding `1.0`**. On the `double` grid, the largest value satisfying `x < 1.0` is:

```java
double high = 1.0;
double last = Math.nextDown(high);
// 0.9999999999999999
```

If you have a dataset of **finite `double`s** and need to display "the last `double` below 1", `nextDown` is the right tool.

However, in business logic:

```java
boolean allowed = x < high;
```

is usually **clearer and safer** than converting every exclusive bound to an inclusive check `x <= Math.nextDown(high)`, because of `NaN`, `±0.0`, infinity, non-`double` input sources, mixed types, and domain constraints. Use `<` directly to express a half-open interval when that is what you mean.

### When should you avoid applying `nextDown` blindly?

- If `high = Double.NaN`, `nextDown(high)` is still `NaN`, yielding no valid real upper bound.
- If `high = Double.NEGATIVE_INFINITY`, `nextDown(high)` is still `-∞`, yielding no finite number below the upper bound.
- If `high` belongs to a decimal domain, `nextDown` on the nearest `double` cannot yield a general "smallest decimal step".
- If data uses `BigDecimal`, enforce bounds using `BigDecimal.compareTo` and domain scale/precision rules.
- If working in `float`, find the adjacent lower bound via the `float` overload, not `double`.
- If the problem allows `±∞` as sentinels, specify those semantics explicitly instead of blindly enforcing a finite-only pattern.

## 17. Java 8 Example 6 — half-open intervals and the point just below the bound

**`ExclusiveUpperBoundDemo.java`** implements the `[low, high)` interval, intentionally accepting finite inputs and bounds only. This is an **example policy**, not an inherent restriction of `Math.nextDown`.

```java
public class ExclusiveUpperBoundDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static boolean inHalfOpenRange(
            double x, double low, double high) {
        return Double.isFinite(x)
            && Double.isFinite(low)
            && Double.isFinite(high)
            && low < high
            && low <= x && x < high;
    }

    public static void main(String[] args) {
        double high = 1.0d;
        double lastBelowHigh = Math.nextDown(high);

        boolean lastIsInside =
            inHalfOpenRange(lastBelowHigh, 0.0, high);
        boolean highExcluded =
            !inHalfOpenRange(high, 0.0, high);
        boolean nanExcluded =
            !inHalfOpenRange(Double.NaN, 0.0, high);
        boolean nextUpReachesHigh =
            Math.nextUp(lastBelowHigh) == high;
        boolean unsupportedBound =
            !inHalfOpenRange(
                Double.NEGATIVE_INFINITY,
                Double.NEGATIVE_INFINITY, 1.0);

        double sum = 0.1 + 0.2;
        boolean roundedSumAboveLiteral =
            sum > 0.3;

        check(lastIsInside && highExcluded && nanExcluded,
              "half-open interval");
        check(nextUpReachesHigh && unsupportedBound,
              "adjacency and invalid data");
        check(roundedSumAboveLiteral, "decimal rounding");

        System.out.println("lastBelowHigh="
            + lastBelowHigh);
        System.out.println("lastIsInside=" + lastIsInside);
        System.out.println("highExcluded=" + highExcluded);
        System.out.println("nanExcluded=" + nanExcluded);
        System.out.println("nextUpReachesHigh="
            + nextUpReachesHigh);
        System.out.println("nonFiniteRejected="
            + unsupportedBound);
        System.out.println("sumOfPointOneAndPointTwo=" + sum);
        System.out.println("sumAboveLiteralPointThree="
            + roundedSumAboveLiteral);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 ExclusiveUpperBoundDemo.java
java ExclusiveUpperBoundDemo
```

**Verified stdout:**

```text
lastBelowHigh=0.9999999999999999
lastIsInside=true
highExcluded=true
nanExcluded=true
nextUpReachesHigh=true
nonFiniteRejected=true
sumOfPointOneAndPointTwo=0.30000000000000004
sumAboveLiteralPointThree=true
PASS
```

**Explanation:**

- `lastBelowHigh` is the largest `double` value less than `1.0`.
- `inHalfOpenRange` defines an interval **excluding the upper bound**, returning `true` for `last` and `false` for `high`.
- `NaN` is actively rejected via `Double.isFinite`.
- Within this example's problem scope, all bounds must also be finite with `low < high`.
- `Math.nextUp(lastBelowHigh) == high` proves `last` is the immediate neighbor of `high`.
- `0.1 + 0.2` yields `0.30000000000000004`, showing that decimal arithmetic in `double` is not always exact. That difference **does not make `nextDown` a general fix for decimal rounding errors**.

## 18. `nextDown` is not a strategy for fixing floating-point rounding error

You may encounter:

```java
double sum = 0.1 + 0.2;
// 0.30000000000000004
```

Calling `Math.nextDown(sum)` once yields a `double` that prints as `0.3`. That can lead to the misconception:

> "If a `double` calculation has rounding error, just call `nextDown` on the result to fix it."

**This is bad advice.** Because:

1. Rounding error can go **up or down**; `nextDown` always moves toward `-∞`.
2. Error can exceed **one ULP**, or accumulate over many operations.
3. If the initial result was already exact, `nextDown` makes it too small.
4. `0.3` as a `double` is still not the exact mathematical decimal 0.3.
5. Currency or measurement rules may require round-to-nearest, `HALF_EVEN`, `HALF_UP`, or a specific decimal digit count—unrelated to "neighboring `double`".
6. `NaN`, infinity, and subnormal boundaries make a "single step down" even less suitable as a general error-correction mechanism.

For accounting, pricing, or exact decimal quantities, model from the start with `BigDecimal` or integer minor units and apply rounding at the appropriate business step. In scientific floating-point simulations, analyze error properly rather than masking it with `nextDown`.

## 19. Java 8 Example 7 — `double` results vs. exact decimal arithmetic

**`DecimalPrecisionDemo.java`** compares binary floating-point addition with `BigDecimal` addition from decimal strings. This illustrates the **difference between the two models**, not a recommendation to use `nextDown` for rounding money.

```java
import java.math.BigDecimal;

public class DecimalPrecisionDemo {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        double sum = 0.1d + 0.2d;
        double steppedDown = Math.nextDown(sum);

        BigDecimal exactSum =
            new BigDecimal("0.1")
                .add(new BigDecimal("0.2"));
        BigDecimal decimalRepresentation =
            BigDecimal.valueOf(sum);

        boolean nextDownHitsLiteral =
            steppedDown == 0.3d;
        boolean exactDecimal =
            exactSum.compareTo(
                new BigDecimal("0.3")) == 0;
        boolean roundedDoubleDiffers =
            decimalRepresentation.compareTo(exactSum) > 0;

        check(nextDownHitsLiteral,
              "adjacent representable value");
        check(exactDecimal && roundedDoubleDiffers,
              "decimal distinction");

        System.out.println("doubleSum=" + sum);
        System.out.println("downDoubleSum=" + steppedDown);
        System.out.println("decimalSum=" + exactSum);
        System.out.println("decimalOfDoubleSum="
            + decimalRepresentation);
        System.out.println("downHitsDoublePointThree="
            + nextDownHitsLiteral);
        System.out.println("exactDecimalIsPointThree="
            + exactDecimal);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 DecimalPrecisionDemo.java
java DecimalPrecisionDemo
```

**Verified stdout:**

```text
doubleSum=0.30000000000000004
downDoubleSum=0.3
decimalSum=0.3
decimalOfDoubleSum=0.30000000000000004
downHitsDoublePointThree=true
exactDecimalIsPointThree=true
PASS
```

**Analysis:** adding `double`s prints `0.30000000000000004`; `nextDown` moves to the preceding `double`, which prints as `0.3`; `BigDecimal` adding two string-constructed decimal literals gives **exact scale-1 decimal `0.3`**. `BigDecimal.valueOf(sum)` converts using the decimal string representation of the input `double`, so it differs from `BigDecimal` added directly from strings.

**Additional note:** to represent the exact *binary value* of `double 0.1`, `new BigDecimal(0.1)` produces a much longer decimal expansion; `BigDecimal.valueOf(0.1)` uses the `String` representation of the `double`. Distinguish business decimal inputs from numbers that have already undergone binary floating-point arithmetic.

## 20. Adjacent steps and arithmetic ordering

For finite, non-`NaN` `double` values outside a few edge points, key properties hold:

```text
Math.nextDown(x) < x
Math.nextUp(x) > x
Math.nextUp(Math.nextDown(x)) == x
Math.nextDown(Math.nextUp(x)) == x
```

**Do not copy these properties as unguarded universal laws.**

- At `x = Double.NEGATIVE_INFINITY`, `nextDown(x) == x`.
- At `x = Double.POSITIVE_INFINITY`, `nextUp(x) == x`.
- At `NaN`, ordering comparisons `<` or `>` do not behave like finite numbers.
- Near signed zeros, **numeric value** operations and **raw bit identity** checks can have different semantics.
- Casting results to `float` or an integer type can destroy `double` adjacency relationships.

### Risk of non-terminating loops

This is a risky design:

```java
// Pseudocode: DO NOT RUN to avoid long/infinite loops.
while (true) {
    x = Math.nextDown(x);
}
```

The number of steps can be astronomical, and at `-Infinity` the next step remains `-Infinity`. When iterating over a finite neighborhood, always use an **explicit step counter** and termination checks:

```java
// Illustrative snippet, not a standalone program.
for (int i = 0; i < 5; i++) {
    if (!Double.isFinite(x)) break;
    double down = Math.nextDown(x);
    if (down == x) break;
    x = down;
}
```

If your function requires `x` to stay finite, validate `down` as well before using it in the next iteration: `Math.nextDown(-Double.MAX_VALUE)` yields `-∞`.

### `NaN` with comparison operators

`Double.NaN < 1.0`, `Double.NaN > 1.0`, and `Double.NaN == 1.0` are all `false`. Methods like `Double.compare` define a total order for sorting with special rules for `NaN` and signed zeros. Consequently, sorting by `Double.compare` is not "ordinary real-line ordering" for special values.

If your application forbids `NaN` and infinity, **validate inputs** rather than expecting `nextDown` to filter them out.

## 21. Related utilities and when to use each

| Java 8 utility | Purpose | When to use |
| --- | --- | --- |
| `Math.nextDown(double/float)` | Adjacent representable value toward `-∞` | Finding the predecessor on the floating-point grid |
| `Math.nextUp(double/float)` | Adjacent representable value toward `+∞` | Finding the successor |
| `Math.nextAfter(start,direction)` | Step one representable value in any direction | Algorithms with dynamic target/direction |
| `Math.ulp(x)` | ULP step length per API | Analyzing resolution and local error |
| `Math.scalb(x,k)` | Multiply by power of 2 with proper rounding | Binary exponent scaling |
| `Double.toHexString(x)` | Exact hex representation | Debugging floating-point bits/values |
| `Double.doubleToRawLongBits(x)` | Extract raw 64-bit representation | Distinguishing signed zero, bit debugging |
| `Float.floatToRawIntBits(f)` | Extract raw 32-bit representation | Inspecting `float` bits |
| `Double.isFinite/isNaN/isInfinite` | Classify value kind | Input validation |
| `Double.compare(a,b)` | Total order for `Double` | Comparators/sorting (including `NaN`/signed zero) |
| `Math.copySign(magnitude,sign)` | Copy sign bit | Sign control, including `±0` per contract |
| `BigDecimal.compareTo` | Compare decimal values | Exact decimal domains |
| `StrictMath.nextDown/nextUp` | `StrictMath` neighbor variants | When arithmetic contracts specify `StrictMath` |

These APIs are **not directly interchangeable**. In particular, `ulp` is a **step length**, while `nextDown` is an **output coordinate**; confusing them breaks algorithms at exponent boundaries.

## 22. Wrong examples and fixes

### Mistake A: subtracting `Double.MIN_VALUE` to "step down by one"

```java
// Wrong for general predecessor semantics.
double predecessor = 1.0 - Double.MIN_VALUE;
```

Because `Double.MIN_VALUE` is tiny compared to the ULP around 1.0, subtraction rounds right back to **`1.0`**.

**Fix:**

```java
double predecessor = Math.nextDown(1.0);
```

### Mistake B: subtracting `Math.ulp(x)` for all values

```java
// Not equivalent to nextDown(x) for every x.
double predecessor = x - Math.ulp(x);
```

At 1.0, stepping left is only half of `Math.ulp(1.0)`.

**Fix:** use `Math.nextDown(x)` when you need the true predecessor.

### Mistake C: casting the `double` overload result to `float`

```java
float previous = (float) Math.nextDown((double) 1.0f);
```

The `double` predecessor near 1.0 is too close to 1.0 for `float` to distinguish; casting rounds back to `1.0f`.

**Fix:**

```java
float previous = Math.nextDown(1.0f);
```

### Mistake D: thinking `nextDown(0.0)` is `-0.0`

```java
double result = Math.nextDown(0.0);
// -Double.MIN_VALUE, not -0.0
```

**Clarification:** if signed zero is desired, use `-0.0`, `Math.copySign`, or `nextAfter(+0.0,-0.0)` per intent. Never call `nextDown` just to flip zero's sign.

### Mistake E: using `nextDown` to fix `0.1 + 0.2`

```java
// Wrong if treated as a general decimal rule.
double corrected = Math.nextDown(a + b);
```

It merely steps one value toward `-∞` rather than applying valid decimal rounding.

**Fix:** pick decimal representation and rounding per domain; or apply proper numerical error analysis in scientific/engineering code.

### Mistake F: using `Math.nextDown` for currency steps

A price just below 100 typically steps by **1** or **0.01 currency units**, not one `double` ULP around 100. `nextDown(100.0)` yields a binary floating-point value extremely close to 100, not 99.99 or 99.

**Fix:** use `BigDecimal` or integer minor units per business rules.

## 23. When inspecting exact bits matters, not just printed strings

`Double.toString` chooses a decimal string that round-trips back to the same `double`. That is helpful, yet it does not mean the printed decimal is the **exact mathematical decimal value of the bit pattern**.

For instance, `Math.nextDown(1.0)` prints as `0.9999999999999999`; hex notation pinpoints the exact binary position. If bit-level comparison is needed:

```java
long bits = Double.doubleToRawLongBits(value);
```

For **arithmetic conditions**, use `<`/`<=` or `Double.compare` matching your domain. Avoid abusing raw bit integers to prove inequalities, since `NaN` and signed zeros have special semantics.

### What to pay attention to in floating-point tests?

- Exact `==` comparison is appropriate when checking an exact IEEE-specified value, such as `Math.nextDown(1.0d)` against a known literal or raw bits for signed zero.
- For calculations involving approximation error, define an explicit tolerance, relative error, or ULP budget from the algorithm rather than blindly using `==`.
- For `NaN`, use `Double.isNaN`.
- For infinity, use `Double.isInfinite` or compare against infinity constants where appropriate.
- For signed zero, inspect raw bits or use `Double.compare` depending on goal.
- For `float`, test on the **`float` grid** rather than against `double` values assuming equal precision.
- For subnormals, `Double.toHexString` helps inspect exact values cleanly.

## 24. Test matrix for `nextDown`

| Case | Expectation |
| --- | --- |
| `nextDown(1.0d)` | `0.9999999999999999` |
| `nextUp(1.0d)` | `1.0000000000000002` |
| `nextUp(nextDown(1.0d))` | `1.0` |
| `nextDown(nextUp(1.0d))` | `1.0` |
| `Math.ulp(1.0)` | `2.220446049250313E-16` |
| `1.0 - nextDown(1.0)` | `1.1102230246251565E-16` |
| `Math.nextDown(1.0f)` | `0.99999994` |
| `Math.nextUp(1.0f)` | `1.0000001` |
| `Math.ulp(1.0f)` | `1.1920929E-7` |
| `nextDown(+0.0d)` | `-Double.MIN_VALUE` |
| `nextDown(-0.0d)` | `-Double.MIN_VALUE` |
| `nextDown(Double.MIN_VALUE)` | `+0.0` (verify raw bits) |
| `nextUp(-Double.MIN_VALUE)` | `-0.0` (verify raw bits) |
| `nextDown(Double.MIN_NORMAL)` | Largest positive subnormal |
| `nextDown(-Double.MIN_VALUE)` | `-2.0 * Double.MIN_VALUE` |
| `nextDown(Double.POSITIVE_INFINITY)` | `Double.MAX_VALUE` |
| `nextDown(Double.NEGATIVE_INFINITY)` | `Double.NEGATIVE_INFINITY` |
| `nextDown(-Double.MAX_VALUE)` | `Double.NEGATIVE_INFINITY` |
| `nextDown(Double.NaN)` | `NaN` |
| `nextAfter(+0.0,-0.0)` | `-0.0` |
| `nextAfter(-0.0,+0.0)` | `+0.0` |
| `nextAfter(1.0,1.0)` | `1.0` |
| `Math.nextDown(1.0d) == Math.nextAfter(1.0d,-∞)` | `true` |
| `Double.isFinite(nextDown(+∞))` | `true` |
| `Double.isFinite(nextDown(-Double.MAX_VALUE))` | `false` |
| `Math.nextDown(0.0f)` | `-Float.MIN_VALUE` |
| `Double.compare(-0.0,+0.0) < 0` | `true` |
| `-0.0 == +0.0` | `true` |
| `Math.nextDown(0.1+0.2) == 0.3d` | `true` in this specific check, not a decimal solution |
| `BigDecimal("0.1")+BigDecimal("0.2")` | Exact decimal `0.3` |

A sound test verifies **semantics** rather than assuming that a value "printing like 0.3" is the exact real number. When testing signed zero, compare raw bits; for `NaN`, use `isNaN`; for upper bounds, clarify whether infinities are permitted.

## 25. Common mistakes and fixes table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `nextDown = x - fixedEpsilon` | Wrong step size depending on exponent | Use `Math.nextDown` |
| Thinking `x - Double.MIN_VALUE` always decreases `x` | Subtraction can round back to `x` | Use `nextDown` |
| Thinking `x - Math.ulp(x)` is always the predecessor | Wrong at power-of-2 boundaries | Use `nextDown` |
| Passing literal `1.0` instead of `1.0f` | Invokes `double` overload | Pick the matching type |
| Casting `double` predecessor to `float` | Can round back to original `float` | Call `nextDown(float)` |
| Assuming `-0.0` is `nextDown(+0.0)` | Wrong special case | `-Double.MIN_VALUE` |
| Ignoring `±0` bit patterns | Broken tests/serialization | Raw bits or `Double.compare` |
| Thinking `Double.MIN_VALUE` is negative | Misunderstood constant name | It is the smallest positive subnormal |
| Assuming `Double.MIN_NORMAL == MIN_VALUE` | Misunderstands subnormal range | Distinguish both constants |
| Thinking `nextDown(-∞)` advances further | Potential infinite loop | Guard `-∞` |
| Thinking `nextDown(+∞)` stays `+∞` | Wrong result | `Double.MAX_VALUE` |
| Thinking `nextDown(-MAX_VALUE)` is finite | Wrong result | `-Infinity` |
| Ignoring `NaN` | Comparisons always return `false` | `isNaN`/validate |
| Reading `ulp(x)` as an element count | Wrong definition | ULP is a distance |
| Using `nextDown` to fix `0.1+0.2` | Not general, can corrupt values | `BigDecimal`/proper rounding |
| Using `nextDown` for currency steps | IEEE step is not a currency unit | Integer minor units/`BigDecimal` |
| Decrementing raw bits for all `double`s | Breaks on sign, zero, `NaN`, infinity | `Math.nextDown` |
| Treating `nextAfter(+0,-0)` like `nextDown(0)` | Different behavior | Understand equal-direction case |
| Unconditionally turning exclusive bounds inclusive via `nextDown` | Special values and domain differences | Keep `<` where appropriate |
| Thinking `String.format` alters underlying numbers | Changes text formatting only | Define actual rounding |
| Iterating `nextDown` without a step cap | Extremely long or infinite runtime | Bound steps, guard |
| Consuming output without checking finiteness | `Infinity`/`NaN` leaks into pipeline | `Double.isFinite` per policy |

## 26. Practice exercises with answers

### Exercise 1 — number immediately below 1

**Prompt:** What is the largest `double` value less than `1.0d`? Which method finds it accurately?

**Answer:** `Math.nextDown(1.0d)`, equal to `0.9999999999999999`.

### Exercise 2 — changing types

**Prompt:** Do `Math.nextDown(1.0f)` and `Math.nextDown(1.0d)` return the same value?

**Answer:** No. The `float` predecessor is `0.99999994`; the `double` predecessor is `0.9999999999999999`. The two types have different representable grids.

### Exercise 3 — subtracting `MIN_VALUE`

**Prompt:** Is `double y = 1.0 - Double.MIN_VALUE;` guaranteed to be the `double` immediately below 1.0?

**Answer:** No. The subtracted quantity is too small relative to the ULP around 1.0, so subtraction rounds back to 1.0.

### Exercise 4 — ULP

**Prompt:** Does `Math.ulp(1.0d)` equal `1.0 - Math.nextDown(1.0)`?

**Answer:** No. The ULP at 1.0 is the step size to the right, which is twice the step size immediately below 1.0 because 1.0 is a power of 2.

### Exercise 5 — zero

**Prompt:** Does `Math.nextDown(+0.0)` return `-0.0` or a non-zero negative number?

**Answer:** `-Double.MIN_VALUE`, the negative non-zero `double` closest to 0.

### Exercise 6 — minimum positive

**Prompt:** What does `Math.nextDown(Double.MIN_VALUE)` return?

**Answer:** `+0.0`. This steps from the smallest positive subnormal down to zero.

### Exercise 7 — opposite direction on the negative side

**Prompt:** What does `Math.nextUp(-Double.MIN_VALUE)` return? How do you verify its sign bit accurately?

**Answer:** `-0.0`. Use `Double.doubleToRawLongBits` to distinguish `-0.0` from `+0.0`.

### Exercise 8 — positive infinity

**Prompt:** Is the result of `Math.nextDown(Double.POSITIVE_INFINITY)` finite?

**Answer:** Yes, it equals `Double.MAX_VALUE`.

### Exercise 9 — negative infinity

**Prompt:** Can `Math.nextDown(Double.NEGATIVE_INFINITY)` step down any further?

**Answer:** No. It returns `Double.NEGATIVE_INFINITY`.

### Exercise 10 — `NaN`

**Prompt:** Is `Math.nextDown(Double.NaN) == Double.NaN` true or false?

**Answer:** False, because every `==` comparison involving `NaN` returns `false`. Use `Double.isNaN(Math.nextDown(Double.NaN))` to verify the result is `NaN`.

### Exercise 11 — `nextAfter` signed zero

**Prompt:** Is `Math.nextAfter(+0.0,-0.0)` the same as `Math.nextDown(+0.0)`?

**Answer:** No. `nextAfter` returns `-0.0` when `start` and `direction` compare equal; `nextDown` returns `-Double.MIN_VALUE`.

### Exercise 12 — half-open interval

**Prompt:** What is the largest finite `double` in `[0,1)`?

**Answer:** `Math.nextDown(1.0d)`. However, if you only need membership testing, `0.0 <= x && x < 1.0` with domain validation expresses intent more clearly.

### Exercise 13 — money

**Prompt:** To find the monetary amount immediately below 100 with minimum step 0.01, should you call `Math.nextDown(100.0)`?

**Answer:** No. Currency steps by decimal 0.01; use `BigDecimal("100.00").subtract(BigDecimal("0.01"))` or integer minor units.

### Exercise 14 — decimals

**Prompt:** `Math.nextDown(0.1 + 0.2)` prints `0.3`. Should you call `nextDown` after every addition?

**Answer:** No. Rounding errors can differ in direction and magnitude. Choose decimal arithmetic and rounding per requirements.

### Exercise 15 — `nextDown` loop

**Prompt:** Starting at `x=-Double.MAX_VALUE`, repeatedly calling `x=Math.nextDown(x)` until it stops decreasing. What happens?

**Answer:** The first step reaches `-Infinity`, and every subsequent step remains `-Infinity`. You need a stopping condition and non-finite handling.

### Exercise 16 — raw bits

**Prompt:** Can you always compute the predecessor via `Double.longBitsToDouble(Double.doubleToRawLongBits(x)-1)`?

**Answer:** No. Raw bits do not map monotonically to arithmetic order across signs, zeros, `NaN`, and infinities. Use `Math.nextDown`.

## 27. Self-check questions

**1. Which direction does `nextDown` move?** — Toward negative infinity.

**2. Which direction does `nextUp` move?** — Toward positive infinity.

**3. What parameter types do the two `nextDown` overloads accept?** — `double` and `float`.

**4. Does `nextDown` return an arbitrary mathematical real number or a representable one?** — The adjacent representable value in the input's type.

**5. What is `nextDown(1.0d)`?** — `0.9999999999999999`.

**6. What is `nextDown(1.0f)`?** — `0.99999994`.

**7. Does `nextDown(+0.0d)` return `-0.0`, true or false?** — False; it returns `-Double.MIN_VALUE`.

**8. Is `Double.MIN_VALUE` a negative number?** — No; it is the smallest positive subnormal number.

**9. How does `Double.MIN_NORMAL` differ?** — It is the smallest positive normal number.

**10. What does `nextDown(+Infinity)` return?** — `Double.MAX_VALUE`.

**11. What does `nextDown(-Infinity)` return?** — `-Infinity`.

**12. What does `nextDown(NaN)` return?** — `NaN`.

**13. Should you check `NaN` with `==`?** — No, use `Double.isNaN`.

**14. Do `ulp` and `nextDown` return the same kind of quantity?** — Both can return `double`, yet `ulp` is a step length while `nextDown` is the coordinate of the adjacent value.

**15. Why are steps on either side of 1.0 asymmetric?** — 1.0 is a binade / power-of-2 boundary.

**16. Can `nextAfter(start,direction)` return `direction` itself?** — Yes, when both compare equal, notably with signed zeros.

**17. For an interval `[a,b)`, which check should be preferred?** — `a <= x && x < b` with domain validation.

**18. Is `nextDown` a currency rounding tool?** — No.

**19. How do you display exact `double` bit values?** — `Double.toHexString` or raw bits when needed.

**20. Is `nextDown(-Double.MAX_VALUE)` finite?** — No; it is `-Infinity`.

**21. Is `nextUp(nextDown(x)) == x` always true including `NaN` and infinities?** — Do not apply it as an unguarded universal rule; handle special cases.

**22. Should you iterate `nextDown` across billions of values?** — Not without strict resource limits and termination conditions.

**23. Why is `BigDecimal("0.1")` better for decimals than `double 0.1`?** — A decimal string avoids binary representation error before creating the `BigDecimal`.

**24. What is the core purpose of `nextDown`?** — Finding an **adjacent neighbor in the IEEE floating-point type**, not fixing arbitrary errors.

## Official documentation

- [Java SE 8 — Math](https://docs.oracle.com/javase/8/docs/api/java/lang/Math.html): `nextDown`, `nextUp`, `nextAfter`, `ulp`, `scalb`, `copySign`.
- [Java SE 26 — Math](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): arithmetic APIs remaining supported in modern Java.
- [Java SE 8 — Double](https://docs.oracle.com/javase/8/docs/api/java/lang/Double.html): `MIN_VALUE`, `MIN_NORMAL`, `MAX_VALUE`, `isFinite`, `isNaN`, `toHexString`, raw bits.
- [Java SE 8 — Float](https://docs.oracle.com/javase/8/docs/api/java/lang/Float.html): binary32, constants, and special-value checks.
- [Java SE 8 — StrictMath](https://docs.oracle.com/javase/8/docs/api/java/lang/StrictMath.html): arithmetic operations with specified semantics.
- [Java SE 8 — BigDecimal](https://docs.oracle.com/javase/8/docs/api/java/math/BigDecimal.html): decimal arithmetic, `compareTo`, and context-appropriate rounding.
- [Java Language Specification — Floating-Point Types](https://docs.oracle.com/javase/specs/jls/se8/html/jls-4.html#jls-4.2.3): `float`/`double` types and representable values.
- [Java Language Specification — Numerical Comparison Operators](https://docs.oracle.com/javase/specs/jls/se8/html/jls-15.html#jls-15.20.1): comparison semantics, `NaN`, and special values.

**Final takeaway:** `Math.nextDown` returns the **adjacent `float`/`double` value toward `-∞`**, not the result of subtracting an arbitrary epsilon. At `1.0`, stepping down is smaller than stepping up because of the power-of-2 boundary; at `0.0`, stepping down gives `-MIN_VALUE`, not `-0.0`; at `+∞` it returns `MAX_VALUE`, at `-∞` it stays `-∞`, and at `NaN` it returns `NaN`. For finite bounds, use `nextDown` when you genuinely need the predecessor, yet prefer `<` and explicit validation for half-open intervals. Never use `nextDown` to fix arbitrary decimal errors or round currency: choose the numeric model and rounding rules matching your domain.
