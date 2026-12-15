# Math.nextUp and Precision-Based Error Limits

## 1. Floating-Point Numbers Are a Discrete Set

Between any two distinct real numbers, infinitely many real numbers remain. However, `float` and `double` can represent only a finite set of values. Thus, at any representable value, one can ask: **what is the adjacent representable value on the larger side?**

`Math.nextUp` answers that question. It does not add a fixed small decimal, does not add a digit of precision, and does not fix rounding error already accumulated in a computation.

Understanding adjacent values helps with numeric boundary testing and visualizing representation limits: a change that is too small may round back to the same value.

The API has existed since Java 6 and remains useful in modern Java. Examples in this lesson use Java 17+.

## 2. The Contract of `nextUp`

Two overloads:

```java
public static double nextUp(double value)
public static float nextUp(float value)
```

These are signatures for reference, not a standalone program.

For finite numbers, `nextUp` takes one step in the representable value set toward **positive infinity**. Examples:

```java
Math.nextUp(1.0);   // adjacent double greater than 1.0
Math.nextUp(1.0f);  // adjacent float greater than 1.0f
Math.nextUp(-1.0);  // greater than -1.0, i.e., closer to zero
```

"Up" refers to numerical ordering, not absolute value. For negative numbers, the result usually has a smaller magnitude.

There is no need to compute an epsilon yourself and add it to find the neighbor. For the contract, see [Math.nextUp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#nextUp(double)).

## 3. Special Values

| `double` input | `nextUp` result |
| --- | --- |
| `+0.0` or `-0.0` | `Double.MIN_VALUE`, the smallest nonzero positive number |
| `-Double.MIN_VALUE` | `-0.0` |
| `Double.MAX_VALUE` | Positive infinity |
| Positive infinity | Still positive infinity |
| Negative infinity | `-Double.MAX_VALUE` |
| NaN | NaN |

For the `float` overload, the corresponding cases use `Float.MIN_VALUE` and `Float.MAX_VALUE`.

Two consequences:

- Do not write a loop assuming `nextUp(x)` is always different from `x`: at positive infinity, it stops advancing.
- Do not use ordinary comparison operators to assert that a NaN result is "greater than" the input; NaN follows its own rules.

Signed zero must be recognized when inspecting bits or hex format, even though `+0.0 == -0.0` is `true`. Some operations still distinguish these two values.

## 4. Spacing Depends on Magnitude and Numeric Type

In the positive normal range of `double`, values in `[2^e, 2^(e+1))` have a spacing of `2^(e-52)` to the next finite neighbor. For `float`, the corresponding formula is `2^(e-23)`.

Reason: the significand of a normal number has 53 bits of precision for `double` and 24 bits for `float`, counting the implicit leading bit.

| Position | Upward spacing |
| --- | --- |
| Near `1.0` for `double` | `2^-52` |
| Near `1.0f` for `float` | `2^-23` |
| Near `2.0` for `double` | `2^-51` |
| In the `double` subnormal range | Fixed step `2^-1074` |

Larger numeric ranges do not preserve the same tiny absolute spacing as near zero. Therefore, a small constant may change a small value yet fail to change a very large value after rounding.

Do not blindly apply the normal-interval formula to NaN, infinity, or the step from the largest finite number to infinity. `float`/`double` categories and rounding behavior are specified in the [JLS on floating-point types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.3).

## 5. ULP Is a Local Measure, Not a Universal Epsilon

ULP stands for "unit in the last place", one unit at the representation's resolution at the scale under consideration. `Math.ulp(x)` provides the ULP size according to the method's contract.

Near `1.0`:

```text
Math.ulp(1.0) = 2^-52
```

However, do not conclude that:

```text
Math.nextUp(x) - x always equals Math.ulp(x)
```

At a power-of-2 boundary, the step on either side can differ:

```text
1.0 - nextDown(1.0) = 2^-53
nextUp(1.0) - 1.0   = 2^-52
```

For `x = -1.0`, the increasing direction moves toward zero, so:

```text
nextUp(-1.0) - (-1.0) = 2^-53
Math.ulp(-1.0)         = 2^-52
```

`Math.ulp` gives the same result for `x` and `-x`; it is not a measurement of every directional gap around `x`. If you need the exact upward or downward gap, compute it from the appropriate neighbor and handle special values.

The term "machine epsilon" commonly refers to the gap from 1 to the next larger number, namely `2^-52` in `double`. In error analysis, "unit roundoff" under round-to-nearest is usually `2^-53`. State the definition you are using rather than calling every threshold "epsilon".

See [Math.ulp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#ulp(double)).

## 6. From Representation Step to Error: What Is Guaranteed?

Suppose a real value lies between two adjacent finite floating-point values. If a computation step is **correctly rounded to the nearest value**, the error of that rounding step alone does not exceed half the gap between the two bracketing values; exact midpoints follow the tie-breaking rule.

This does not mean:

- Every result of every `Math` method shares the same 0.5 ULP bound.
- The total error of a chain of operations always stays under 0.5 ULP.
- The input data is mathematically exact to begin with.
- Incrementing a result with a single `nextUp` makes it more accurate.

The accuracy contract of each function must be read individually. Some math functions allow bounds looser than one correctly rounded step; whole-algorithm analysis must also account for error propagation, catastrophic cancellation when subtracting close numbers, and problem conditioning.

For example, a result might already be higher than the true value; calling `nextUp` only pushes it higher. A representable neighbor tells you about the number grid, not the error direction of the preceding computation.

### A Small Change Might Not Increase a Value

At `1.0`, half of the upward step is `2^-53`. Under round-to-nearest, ties-to-even:

```java
double halfStep = Math.ulp(1.0) / 2.0;
boolean unchanged = (1.0 + halfStep == 1.0);  // true
```

This is an illustrative snippet inside a method. `nextUp(1.0)` returns the exact upward neighbor instead of constructing an intermediate value that rounds back down.

## 7. Java 17+ Example: Observing in Hex Format

File `NextUpDemo.java`:

```java
public final class NextUpDemo {
    public static void main(String[] args) {
        show("nextUp(1.0)", Math.nextUp(1.0));
        show("nextUp(-1.0)", Math.nextUp(-1.0));
        show("nextUp(+0.0)", Math.nextUp(0.0));
        show("nextUp(-0.0)", Math.nextUp(-0.0));
        show("nextUp(-MIN_VALUE)", Math.nextUp(-Double.MIN_VALUE));
        show("nextUp(MAX_VALUE)", Math.nextUp(Double.MAX_VALUE));
        show("nextUp(+Infinity)", Math.nextUp(Double.POSITIVE_INFINITY));
        show("nextUp(-Infinity)", Math.nextUp(Double.NEGATIVE_INFINITY));
        show("nextUp(NaN)", Math.nextUp(Double.NaN));

        show("gap above 1.0", Math.nextUp(1.0) - 1.0);
        show("gap below 1.0", 1.0 - Math.nextDown(1.0));
        show("ulp(1.0)", Math.ulp(1.0));
        show("gap above -1.0", Math.nextUp(-1.0) + 1.0);
        show("ulp(-1.0)", Math.ulp(-1.0));
        show("float gap above 1.0",
                (double) (Math.nextUp(1.0f) - 1.0f));

        double halfStep = Math.ulp(1.0) / 2.0;
        System.out.println("1.0 + halfStep == 1.0: "
                + (1.0 + halfStep == 1.0));
        System.out.println("nextUp(1.0) > 1.0: " + (Math.nextUp(1.0) > 1.0));
    }

    private static void show(String label, double value) {
        System.out.println(label + " = " + Double.toHexString(value));
    }
}
```

Compile and run:

```shell
javac --release 17 NextUpDemo.java
java NextUpDemo
```

Stdout:

```text
nextUp(1.0) = 0x1.0000000000001p0
nextUp(-1.0) = -0x1.fffffffffffffp-1
nextUp(+0.0) = 0x0.0000000000001p-1022
nextUp(-0.0) = 0x0.0000000000001p-1022
nextUp(-MIN_VALUE) = -0x0.0p0
nextUp(MAX_VALUE) = Infinity
nextUp(+Infinity) = Infinity
nextUp(-Infinity) = -0x1.fffffffffffffp1023
nextUp(NaN) = NaN
gap above 1.0 = 0x1.0p-52
gap below 1.0 = 0x1.0p-53
ulp(1.0) = 0x1.0p-52
gap above -1.0 = 0x1.0p-53
ulp(-1.0) = 0x1.0p-52
float gap above 1.0 = 0x1.0p-23
1.0 + halfStep == 1.0: true
nextUp(1.0) > 1.0: true
```

Hex format uses `p` for a base-2 exponent: `0x1.0p-52` is `1 × 2^-52`. It makes binary steps much clearer than long decimal strings.

The zero, NaN, and infinity lines show why those domains must be separated. The `float gap` line uses `1.0f` to select the `float` overload; widening the gap result to `double` after subtraction is only to reuse the same print helper, not to turn the calculation into `double` precision.

## 8. Appropriate Applications

### Boundary Testing

If a function has a branch `x <= threshold`, test:

```java
double below = Math.nextDown(threshold);
double at = threshold;
double above = Math.nextUp(threshold);
```

This snippet assumes `threshold` is a finite `double` in the application's domain. The three values test the exact threshold and its two closest neighbors, rather than arbitrarily choosing `threshold ± 0.000001`.

This only checks the representation grid around the threshold. If business requirements involve measurement uncertainty or specific decimal rounding rules, add test cases for those requirements as well.

### Finding Representable Endpoints

For a finite threshold `a`, `nextUp(a)` is the smallest candidate in that format strictly greater than `a`. It is useful when an algorithm needs open/closed endpoints over the set of representable numbers.

However, if `a` is the largest finite number, the next endpoint is infinity. And `nextUp(f(x))` is not automatically a valid upper bound for the mathematical value of an arbitrary expression without rigorous error analysis.

### Observing Resolution

Comparing the step near `1.0`, `2.0`, and a large number helps illustrate why adding a small increment may cease to have any effect. This is a tool for verifying numerical hypotheses, not a substitute for proving the accuracy of an entire algorithm.

## 9. Choosing a Comparison Threshold Based on the Problem

A fixed absolute threshold may fit errors with clear physical units. A relative threshold may fit when magnitudes vary widely. A ULP bound may be useful when testing a numerical algorithm that specifies a ULP contract.

There is no single universal threshold for all `double` comparisons. Determine:

- Can inputs contain NaN/infinity?
- Do values near zero need an absolute threshold?
- Does the allowed error come from measurement, rounding, or algorithm analysis?
- Is the result used for a business branch, library testing, or ordering?
- Is `float` or `double` actually being used?

Do not replace every `==` with "differs by less than one ULP" simply because you know `nextUp`. For example, two business measurements can be adjacent on the grid yet still be meaningfully distinct, while an algebraic invariant in an algorithm requires a different check.

## 10. Common Mistakes and Exercises

| Flawed reasoning | Correction |
| --- | --- |
| `nextUp` increases absolute value | Remember the direction is positive infinity, including in the negative range |
| A fixed epsilon always reaches the neighbor | Use `nextUp`/`nextDown` for neighbors; step size varies by numeric range |
| `nextUp(x) - x` always equals `ulp(x)` | Account for directional step, sign, and power-of-2 boundaries |
| One ULP is always an acceptable error | Read the contract and requirements of the computation |
| Adding half a ULP always increases `x` | Consider rounding and tie-breaking rules |
| Iterating `nextUp` always terminates finitely under an ad-hoc condition | Account for NaN, infinity, and allowed value ranges |

Self-practice:

1. Replace `1.0` with `2.0`; predict the upward and downward steps, then run to verify.
2. Compare `Math.nextUp(1.0f)` with `Math.nextUp((double) 1.0f)`; explain why the two overloads produce different neighbors.
3. Test two values flanking the `Double.MIN_NORMAL` boundary; compare the step in the lowest normal range with the subnormal range.
4. State why calling `nextUp` after a math function does not automatically guarantee a true upper bound for the mathematical value.
5. Design three test cases for a threshold comparison branch using `nextDown`, the threshold value, and `nextUp`.
