# NaN, Infinity, and Signed Zero

`float` and `double` do not hold only finite numbers. They also include NaN, two infinities, and two signed zeros. These values allow floating-point computations to represent situations such as undefined results, range overflow, or approaching zero.

A program can keep running when special values appear. Therefore, "no exception thrown" is not enough to conclude that a result is meaningful to the algorithm.

## 1. Map of Values

| Category | `double` example | Key meaning to remember |
| --- | --- | --- |
| Finite nonzero | `1.5`, `-2.0` | Has a magnitude within the representable range |
| Positive zero | `+0.0` | Value zero with positive sign |
| Negative zero | `-0.0` | Value zero with negative sign |
| Infinity | `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY` | Signed infinite value in the floating-point model |
| NaN | `Double.NaN` | Not a Number; result is not an ordinary numeric value |

`float` has corresponding categories via the `Float` class. The rules in this lesson apply in the same spirit to both types; examples use `double` to keep the code concise.

NaN is not `null`. NaN is a floating-point value; `null` is a reference value and cannot be assigned directly to a `double` variable.

See [JLS: Floating-Point Types, Formats, and Values](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.3).

## 2. Operations That Can Produce Special Values

The following examples are floating-point operations:

| Operation | Result |
| --- | --- |
| `0.0 / 0.0` | NaN |
| `1.0 / +0.0` | `+Infinity` |
| `1.0 / -0.0` | `-Infinity` |
| `Double.MAX_VALUE * 2.0` | `+Infinity` |
| `Infinity - Infinity` (same sign) | NaN |
| `0.0 * Infinity` | NaN |

Floating-point overflow does not behave the same way as integer arithmetic. For instance, integer division by zero throws `ArithmeticException` at runtime, whereas floating-point division in the cases above yields special values.

See [JLS: Division Operator](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.17.2) and [Floating-Point Operations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.4).

Do not write an out-of-range decimal literal in source code as a way to test overflow and expect it to run: the compiler enforces literal range checks. Practical examples trigger overflow by multiplying valid values.

## 3. Complete Program

Create the file `SpecialFloatingPointDemo.java`:

```java
public class SpecialFloatingPointDemo {
    public static void main(String[] args) {
        double zero = 0.0;
        double nan = zero / zero;
        double positiveInfinity = 1.0 / zero;
        double negativeInfinity = -1.0 / zero;
        double negativeZero = -0.0;

        System.out.println("nan=" + nan);
        System.out.println("positive.infinity=" + positiveInfinity);
        System.out.println("negative.infinity=" + negativeInfinity);
        System.out.println("overflow=" + (Double.MAX_VALUE * 2.0));
        System.out.println("nan.equal=" + (nan == nan));
        System.out.println("nan.not-equal=" + (nan != nan));
        System.out.println("nan.less=" + (nan < 10.0));
        System.out.println("nan.greater-or-equal=" + (nan >= 10.0));
        System.out.println("nan.detected=" + Double.isNaN(nan));
        System.out.println("infinity.detected=" + Double.isInfinite(positiveInfinity));
        System.out.println("nan.finite=" + Double.isFinite(nan));
        System.out.println("infinity.finite=" + Double.isFinite(positiveInfinity));
        System.out.println("zero.finite=" + Double.isFinite(negativeZero));
        System.out.println("zeros.equal=" + (zero == negativeZero));
        System.out.println("negative-zero.less=" + (negativeZero < zero));
        System.out.println("positive-zero.reciprocal=" + (1.0 / zero));
        System.out.println("negative-zero.reciprocal=" + (1.0 / negativeZero));
        System.out.println("negative-underflow=" + (-Double.MIN_VALUE / 2.0));
        System.out.println("infinity-minus-itself=" + (positiveInfinity - positiveInfinity));
        System.out.println("zero-times-infinity=" + (zero * positiveInfinity));
        System.out.println("nan.wrapper-equal=" + Double.valueOf(nan).equals(Double.valueOf(Double.NaN)));
        System.out.println("zero.wrapper-equal=" + Double.valueOf(zero).equals(Double.valueOf(negativeZero)));
        System.out.println("compare.nan-infinity=" + Double.compare(nan, positiveInfinity));
        System.out.println("compare.negative-positive-zero=" + Double.compare(negativeZero, zero));

        int integerZero = 0;
        try {
            System.out.println(1 / integerZero);
        } catch (ArithmeticException e) {
            System.out.println("integer.divide-by-zero=ArithmeticException");
        }
    }
}
```

Compile and run on JDK 17 or later, from the directory containing the file:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out SpecialFloatingPointDemo.java
java -cp out SpecialFloatingPointDemo
```

Save source as UTF-8 without BOM. Stdout verified on Microsoft OpenJDK 21.0.9:

```text
nan=NaN
positive.infinity=Infinity
negative.infinity=-Infinity
overflow=Infinity
nan.equal=false
nan.not-equal=true
nan.less=false
nan.greater-or-equal=false
nan.detected=true
infinity.detected=true
nan.finite=false
infinity.finite=false
zero.finite=true
zeros.equal=true
negative-zero.less=false
positive-zero.reciprocal=Infinity
negative-zero.reciprocal=-Infinity
negative-underflow=-0.0
infinity-minus-itself=NaN
zero-times-infinity=NaN
nan.wrapper-equal=true
zero.wrapper-equal=false
compare.nan-infinity=1
compare.negative-positive-zero=-1
integer.divide-by-zero=ArithmeticException
```

`Double.isFinite` is a modern API added in Java 8; it is used here for clear practice on the JDK being used. The special-value concepts themselves did not all originate in Java 6.

## 4. NaN Breaks the Assumption "Must Be Less Than, Equal To, or Greater Than"

With `n` being NaN:

| Expression | Result |
| --- | --- |
| `n == n` | `false` |
| `n != n` | `true` |
| `n < x` | `false` |
| `n <= x` | `false` |
| `n > x` | `false` |
| `n >= x` | `false` |

The ordering relations above also return `false` when NaN is on the other side. NaN is not a "very large" number that operators place after infinity.

Consequently, this illustrative code has a bug if it must guarantee a finite input within the interval:

```java
if (value < 0.0 || value > 100.0) {
    throw new IllegalArgumentException("Out of range");
}
```

NaN makes both comparisons `false`, so it slips through.

If the contract is "finite, from 0 to 100", write it explicitly:

```java
if (!Double.isFinite(value) || value < 0.0 || value > 100.0) {
    throw new IllegalArgumentException("Expected a finite value in [0, 100]");
}
```

This snippet applies when a `value` variable is already present. Do not silently replace NaN with zero unless data rules explicitly define that behavior; replacing it can mask the root cause of an error.

Use `Double.isNaN(value)` to detect NaN. Writing `value == Double.NaN` is not a valid check.

## 5. Infinity Is Ordered, Yet Lacks Many Properties of Finite Numbers

For finite `x`:

```text
-Infinity < x < +Infinity
```

Two infinities of the same sign compare equal with `==`. They are useful in some algorithms as bounds or initial values, but you must consider the contract of subsequent operations.

For instance, subtracting an infinity from itself does not restore zero. The program outputs:

```text
infinity-minus-itself=NaN
```

Similarly, multiplying zero by infinity does not produce zero. NaN can appear after an intermediate step overflows, even when all initial inputs were finite.

Therefore, when investigating a chain of calculations, find the **first step** that produces infinity or NaN. Inspecting only the final result often makes root-cause analysis difficult.

## 6. Both Zeros Compare Equal with `==` Yet Still Differ

In the program:

```text
zeros.equal=true
negative-zero.less=false
```

`-0.0` is not less than `+0.0` under arithmetic ordering operators. However:

```text
positive-zero.reciprocal=Infinity
negative-zero.reciprocal=-Infinity
```

shows that the two zeros cannot be substituted arbitrarily in every expression.

`negative-underflow=-0.0` also shows that negative zero can arise when a very small negative number rounds to zero. It does not come solely from typing the literal `-0.0`.

If you need to check sign including `-0.0`, do not rely solely on `value < 0.0`. To copy signs, APIs like `Math.copySign` exist; to inspect representations, `Double.doubleToRawLongBits` exists. Choose the tool to match the question rather than forcing every check into a comparison with zero.

In the `[0,100]` range rule above, `-0.0` is accepted because it is finite and arithmetically equal to zero. If the data must distinguish zero's sign, add an explicitly stated condition.

## 7. `==`, `Double.equals`, and `Double.compare` Answer Different Questions

Primitive operators following arithmetic rules are not the only contract in Java. The wrapper class `Double` provides rules suitable for object comparison and total ordering.

| Question | NaN vs NaN | `-0.0` vs `+0.0` |
| --- | --- | --- |
| `double` via `==` | Not equal | Equal |
| `Double.equals` | Equal | Not equal |
| `Double.compare` | Equal in order | `-0.0` comes before `+0.0` |

`Double.compare` also orders NaN after `+Infinity`. That is the ordering contract of the method, not a change to how the `>` operator behaves on NaN.

Therefore, stdout:

```text
nan.wrapper-equal=true
zero.wrapper-equal=false
compare.nan-infinity=1
compare.negative-positive-zero=-1
```

does not contradict the earlier comparisons. We are asking questions under different contracts.

The [Double: equality, equivalence, and comparison](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html) documentation explains these rules. When values are used as keys or sorted via wrapper mechanisms, read the exact contract instead of applying `double ==` rules.

In addition, `==` between two `Double` reference variables can perform reference identity comparison. Do not use it in place of `equals` or an intentionally chosen numeric comparison.

## 8. Classifying Inputs Before Processing

An easy-to-read illustrative snippet:

```java
if (Double.isNaN(value)) {
    // Handle the non-numeric case.
} else if (Double.isInfinite(value)) {
    // Handle infinite bounds or reject per contract.
} else {
    // Finite value, including +0.0 and -0.0.
}
```

This snippet illustrates a classification structure, not a standalone program.

If an application permits only finite numbers, `Double.isFinite(value)` expresses that requirement directly. If an algorithm uses infinity as a valid bound, do not reject it merely because of an unrelated generic rule.

These classification checks also do not prove a value meets all requirements: a finite number can still have the wrong unit, be out of range, or be an inaccurate calculation result for the goal at hand.

If data boxed in `Double` can be `null`, handle a missing reference before unboxing to call methods taking `double`.

## 9. Common Mistakes

| Thinking / coding pattern | Problem |
| --- | --- |
| Using `x == Double.NaN` | Fails to detect NaN |
| Catching only `ArithmeticException` to detect floating-point errors | Many operations producing NaN/infinity still return normally |
| Treating NaN as positive infinity | Breaks comparison rules and semantics |
| Inferring from `+0.0 == -0.0` that all operations behave identically | Ignores sign effects |
| Using out-of-range checks without accounting for NaN | NaN can pass through the check branch |
| Applying `Double.compare` results to the `>` operator | Mixes two contracts |
| Replacing NaN with 0 as soon as it is seen | Can erase traces of calculation bugs |

## 10. Self-Check

1. Why is `NaN != NaN` `true`, yet two `Double` objects containing NaN can be `equals` to each other?
2. Why is checking `value <= 0` insufficient to reject all invalid inputs if NaN is disallowed?
3. Write a case that produces `-0.0` without assigning the literal directly.
4. Why is `Infinity - Infinity` not an ordinary subtraction yielding 0?
5. When is a finiteness check the right rule, and when might an algorithm intentionally accept infinity?

Read special values across three layers: **how it is produced, which comparison is being used, and whether the algorithm's contract accepts it**. Clarifying all three helps a program handle floating-point values correctly rather than merely continuing to run.
