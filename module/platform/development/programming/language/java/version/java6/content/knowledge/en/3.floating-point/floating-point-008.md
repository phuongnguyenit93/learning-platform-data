# Testing Overflow, Underflow, and Boundary Values

## 1. Why Test Beyond "Normal" Numbers?

An arithmetic function may return sensible results for `3.0` and `4.0`, yet fail when inputs are very large, very small, zero, or non-finite. For `float`/`double`, such cases usually produce **special values** rather than throwing an exception automatically.

For example, an overflowing multiplication can return infinity; a very small result can enter the subnormal range or round to zero. If a test checks only "no exception thrown", it can miss critical failures.

Two layers must be verified:

1. The operation's behavior according to Java rules.
2. The behavior the application function must provide when encountering that result: accept, report an error, change the computation method, or reject the input.

This lesson uses Java 17+, and the floating-point rules remain applicable in modern Java.

## 2. Classify Correctly Before Testing

| Phenomenon | Symptom | Do not confuse with |
| --- | --- | --- |
| Floating-point overflow | Result falls outside the finite range and rounds to infinity | Every addition to `MAX_VALUE` producing infinity |
| Subnormal result | Nonzero value smaller than `MIN_NORMAL` in magnitude | Automatically being an erroneous result |
| Underflow to zero | Nonzero real result is too small and rounds to zero | A valid product where an input was zero |
| NaN | Operation yields no numeric value under the corresponding rule | A very large number or a kind of infinity |
| Loss of precision | Result may be finite yet lose information that needed to be kept | Occurring only on overflow/underflow |

Examples:

```java
Double.MAX_VALUE * 2.0;     // +Infinity
Double.MIN_NORMAL / 2.0;    // subnormal number, still nonzero and exact
Double.MIN_VALUE / 2.0;     // +0.0 after rounding
0.0 / 0.0;                  // NaN
```

These are illustrative expressions, not a standalone program.

A result falling into the subnormal range does not automatically prove data loss. For example, `Double.MIN_NORMAL / 2.0` is an exactly representable power of 2. The term "underflow" in IEEE 754 analysis also involves tininess and inexactness; in Java testing, state clearly whether you are checking for "subnormal", "rounding to zero", or a specific error bound.

## 3. Milestones for Designing Test Data

| `double` milestone | Meaning |
| --- | --- |
| `Double.MAX_VALUE` | Largest finite positive number |
| `-Double.MAX_VALUE` | Finite negative number with the largest magnitude |
| `Double.MIN_NORMAL` | Smallest positive normal number, `2^-1022` |
| `Double.MIN_VALUE` | Smallest nonzero positive number, `2^-1074` |
| `+0.0`, `-0.0` | The two signed zeros |
| `Double.POSITIVE_INFINITY`, `NEGATIVE_INFINITY` | The two infinities |
| `Double.NaN` | Not a numeric value |

`MIN_VALUE` is not the smallest (most negative) number. When switching to `float`, use `Float` constants; its range and precision differ from `double`.

Generate neighbors of a milestone with `Math.nextDown`/`Math.nextUp` instead of subtracting or adding an arbitrary epsilon. For instance, `Math.nextDown(Double.MIN_NORMAL)` is the largest positive subnormal value, right below the normal range.

Constants and value rules follow [Double](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html) and the [JLS on float/double](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.3).

## 4. Choosing Assertions Appropriate to the Result Category

### Infinity and NaN

Use `Double.isFinite`, `Double.isInfinite`, or `Double.isNaN` according to intent. If the sign of infinity matters, compare against the infinity constant with the right sign.

Do not write:

```java
result == Double.NaN
```

to detect NaN. That expression evaluates to `false` even when `result` is NaN.

`Double.isFinite(result)` excludes both NaN and infinity, yet it does not detect every loss of precision or every underflow to zero. Zero and subnormal numbers are both finite.

### Signed Zero

`+0.0 == -0.0` is `true`, but the sign can affect subsequent operations:

```java
1.0 / 0.0;    // +Infinity
1.0 / -0.0;   // -Infinity
```

When tests need to distinguish sign, use bit representations or an appropriate check. The example program below uses `Double.doubleToRawLongBits`.

Do not treat `result == 0.0` as automatic proof of underflow: a formula may mathematically equal zero. You must understand the inputs and expected result.

### Approximate Finite Values

If the contract is approximate, pick an absolute, relative, or ULP threshold suited to the problem. Do not apply one fixed epsilon across all magnitude ranges.

If a test case is constructed from exact powers of 2, you can use exact comparison against the expected value. Do not add tolerance just to hide uncertainty in a case whose result is known exactly.

## 5. Test Intermediates Too, Not Only the Final Mathematical Result

The formula:

```java
Math.sqrt(x * x + y * y)
```

can overflow in the squaring steps even when the final Euclidean norm is finite. With `x = y = 1e200`, the squares exceed `double` range; taking the square root afterward cannot recover data that has already become infinity.

Conversely, `x = y = 1e-200` can cause the squares to underflow to zero, even though the final norm is nonzero.

`Math.hypot(x, y)` is designed to compute the norm while avoiding intermediate overflow and underflow per its contract. That does not mean it always returns a finite value for all inputs: a norm that is genuinely too large still cannot be represented finitely.

A good test suite needs cases where:

- The direct formula hits an intermediate range failure.
- A more appropriate formula avoids the intermediate failure.
- The final result genuinely exceeds the range, so the test does not promise that the algorithm prevents all overflow.

See [Math.hypot](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#hypot(double,double)).

## 6. Type Conversion Is Also a Numerical Boundary

A finite `double` result may no longer be finite when narrowed to `float`:

```java
float tooLarge = (float) Double.MAX_VALUE; // +Infinity
float tooSmall = (float) Double.MIN_VALUE; // +0.0f
```

Therefore, also test conversion points, storage boundaries, and interfaces with other libraries. Do not test only the type of intermediate expressions.

In particular, check literal suffixes:

```java
float f = 1.0f;
double d = 1.0;
```

If the goal is to test a `float` overload and you pass a `double` literal, the test targets the wrong format.

Narrowing floating-point conversion can round, overflow, or underflow; it does not automatically throw an exception simply for losing magnitude or precision. Rules follow the [JLS on narrowing primitive conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.3).

## 7. Java 17+ Verification Program with 18 Checks

File `FloatingBoundaryChecks.java`:

```java
public final class FloatingBoundaryChecks {
    private static int passed;

    public static void main(String[] args) {
        double positiveOverflow = Double.MAX_VALUE * 2.0;
        double negativeOverflow = -Double.MAX_VALUE * 2.0;
        check("positive overflow", positiveOverflow == Double.POSITIVE_INFINITY);
        check("negative overflow", negativeOverflow == Double.NEGATIVE_INFINITY);

        double subnormal = Double.MIN_NORMAL / 2.0;
        check("exact subnormal", subnormal == 0x0.8p-1022);
        check("below normal boundary",
                Math.nextDown(Double.MIN_NORMAL) > 0.0
                && Math.nextDown(Double.MIN_NORMAL) < Double.MIN_NORMAL);

        check("positive underflow to zero",
                Double.doubleToRawLongBits(Double.MIN_VALUE / 2.0) == 0L);
        check("negative underflow to zero",
                Double.doubleToRawLongBits(-Double.MIN_VALUE / 2.0)
                        == Double.doubleToRawLongBits(-0.0));
        check("signed zero division",
                1.0 / -0.0 == Double.NEGATIVE_INFINITY);

        check("zero divided by zero is NaN", Double.isNaN(0.0 / 0.0));
        check("infinity times zero is NaN",
                Double.isNaN(Double.POSITIVE_INFINITY * 0.0));
        check("negative square root is NaN", Double.isNaN(Math.sqrt(-1.0)));
        check("finite tiny value", Double.isFinite(Double.MIN_VALUE));

        check("narrowing overflow",
                (float) Double.MAX_VALUE == Float.POSITIVE_INFINITY);
        check("narrowing underflow", (float) Double.MIN_VALUE == 0.0f);

        double large = 1e200;
        check("naive norm overflows",
                Double.isInfinite(Math.sqrt(large * large + large * large)));
        check("hypot avoids intermediate overflow",
                Double.isFinite(Math.hypot(large, large)));
        check("tiny naive norm vanishes",
                Math.sqrt(1e-200 * 1e-200 + 1e-200 * 1e-200) == 0.0);
        check("hypot preserves tiny norm",
                Math.hypot(1e-200, 1e-200) > 0.0);

        double base = 1e16;
        check("finite does not mean exact", (base + 1.0) - base == 0.0);

        System.out.println("PASS " + passed + " checks");
    }

    private static void check(String name, boolean condition) {
        if (!condition) {
            throw new AssertionError(name);
        }
        passed++;
    }
}
```

Compile and run:

```shell
javac --release 17 FloatingBoundaryChecks.java
java FloatingBoundaryChecks
```

Stdout:

```text
PASS 18 checks
```

If a condition is false, the program throws `AssertionError` with the check name. The `check` method verifies the condition itself, so it does not depend on the `-ea` flag used by the `assert` statement.

### Why Were These Conditions Chosen?

- The first two checks test overflow of both signs.
- The `exact subnormal` check distinguishes an exact subnormal result from lost data.
- The neighbor below `MIN_NORMAL` checks right at the boundary.
- The two underflow-to-zero checks confirm both positive and negative signs.
- The three NaN operations are checked with `isNaN`, not equality.
- The two cast checks show that numeric type boundaries are a place where representable range can be lost.
- The Euclidean norm checks contrast the direct formula against `hypot` at both very large and very small magnitudes.
- The final check shows that a finite result does not imply an operation preserves every increment: in the scale of `1e16`, adding `1.0` rounds back to the old value before subtracting it back out.

The `hypot` checks in the example prove there is no intermediate failure in the two selected cases. They do not exhaustively verify the function's ULP error bound across the entire domain; that is a separate testing goal.

## 8. Defining How Application Functions Respond

A business method needs to state clearly what kinds of results are permitted. For example, if the contract requires a finite product and rejects a product of two nonzero numbers rounding to zero, you can use this check:

```java
static double multiplyChecked(double left, double right) {
    if (!Double.isFinite(left) || !Double.isFinite(right)) {
        throw new IllegalArgumentException("inputs must be finite");
    }

    double result = left * right;
    if (!Double.isFinite(result)) {
        throw new ArithmeticException("non-finite product");
    }
    if (left != 0.0 && right != 0.0 && result == 0.0) {
        throw new ArithmeticException("nonzero product rounded to zero");
    }
    return result;
}
```

This is an illustrative method meant to be placed in a class. The exceptions are thrown by **this checking method itself**, not automatically reported by default `double` multiplication.

Limitations of that contract:

- Permits zero if an input was already zero.
- Permits nonzero subnormal numbers.
- Does not detect every loss of precision or every rounded subnormal result.
- Does not prove that a finite product is accurate enough for the business requirement.

Do not name or describe it as "exact double multiplication". If the requirement differs—such as forbidding all subnormal results—state it explicitly and test against that requirement rather than conflating it with standard Java behavior.

## 9. Expanding Test Suites Structurally, Not Just Adding Random Numbers

A useful matrix for each arithmetic function:

| Category | Cases to include |
| --- | --- |
| Normal | Numbers with known results in a stable range |
| Sign | Positive, negative, two inputs of opposite signs when applicable |
| Upper boundary | Near `MAX_VALUE`, the next step, and cases where the true result exceeds the range |
| Lower boundary | `MIN_NORMAL`, its lower neighbor, `MIN_VALUE` |
| Zero | Both signs if sign affects the contract |
| Non-finite | NaN and both infinities, or cases confirming the function rejects them |
| Type conversion | Narrowing to `float` or converting to the actual storage type |
| Intermediate formulas | Valid final result while intermediates overflow/underflow |
| Error | Cases sensitive to rounding, digit loss, or error accumulation |

Generative testing can add coverage, but boundary samples should be included deliberately. Picking random numbers in a normal range rarely hits `MIN_VALUE`, neighbors of `MIN_NORMAL`, or signed zero.

For properties like "scaling and scaling back returns the original value", constrain the domain: the property can fail if intermediate steps overflow, underflow, or round. Do not turn a property that holds only over real numbers into an unconditional test assumption for `double`.

If you need a high-precision reference value, clarify whether you are comparing against an operation on the decimal input entered by a user or on the exact binary values of the inputs. The two goals can differ; do not use a formula containing the same bug as the source of expected results.

## 10. Conclusions to Avoid

| Observed result | Does not prove |
| --- | --- |
| No exception thrown | No overflow/underflow or no NaN |
| `isFinite` returns `true` | No numeric data lost |
| Result is subnormal | Calculation is wrong or should be replaced with zero |
| One near-zero case passes | Every near-zero case has the same relative error |
| Function is stable in `double` | Still stable after casting to `float` |
| All 18 checks in the example pass | Any given application's algorithm is sufficiently accurate |

Self-practice:

1. Add a `Math.hypot(Double.MAX_VALUE, Double.MAX_VALUE)` check; explain why the final result can be infinity even though the method avoids intermediate errors.
2. Test `Double.MAX_VALUE + 1.0`; point out the role of rounding instead of predicting that any addition triggers overflow.
3. Construct an exact nonzero subnormal case and a case that rounds to zero; write two separate checks.
4. Test `multiplyChecked` with zero, NaN, two large numbers, and two very small numbers.
5. For a real application function, clearly specify whether it accepts or rejects NaN, infinity, zero, and subnormal numbers.
