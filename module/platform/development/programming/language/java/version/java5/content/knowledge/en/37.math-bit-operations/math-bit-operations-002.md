# Math.sinh, cosh, and tanh

## 1. Three Hyperbolic Functions in Java

Java provides three basic hyperbolic functions in the `Math` class:

- `Math.sinh(x)`: hyperbolic sine.
- `Math.cosh(x)`: hyperbolic cosine.
- `Math.tanh(x)`: hyperbolic tangent.

All three take a `double` and return a `double`. These methods were introduced in Java 5 and remain available in modern Java. They are useful in mathematics, physical modeling, geometry, signal processing, and some machine learning algorithms.

Their names look similar to `sin`, `cos`, and `tan`, but these are hyperbolic functions, not circular trigonometric functions. Their ranges, graphs, and identities are different.

## 2. Definition via Exponential Functions

The three functions are defined in terms of the exponential function:

[
\sinh(x)=\frac{e^x-e^{-x}}{2}
]

[
\cosh(x)=\frac{e^x+e^{-x}}{2}
]

[
\tanh(x)=\frac{\sinh(x)}{\cosh(x)}
=\frac{e^x-e^{-x}}{e^x+e^{-x}}
]

These formulas are useful for understanding the mathematics and deriving properties. In Java code, you should call the `Math` methods directly rather than manually assembling `Math.exp` according to the formulas. Direct calculation can suffer from precision loss due to cancellation of nearby numbers or overflow in large value ranges.

## 3. Calling the Math Methods

The methods are static, so call them directly through the `Math` class:

~~~java
double x = 1.25;

double sinh = Math.sinh(x);
double cosh = Math.cosh(x);
double tanh = Math.tanh(x);

System.out.println("sinh = " + sinh);
System.out.println("cosh = " + cosh);
System.out.println("tanh = " + tanh);
~~~

There is no need to create a `Math` object and no need for an import because `java.lang` is imported automatically.

If the input variable is `int`, `long`, or `float`, Java can perform a widening conversion to `double` when calling the method. The result is still double. These methods do not directly accept `BigDecimal`; if an application uses arbitrary-precision decimals, determine the conversion method and tolerance before calling double functions.

## 4. Graph and Properties of sinh(x)

The hyperbolic sine has the formula:

[
\sinh(x)=\frac{e^x-e^{-x}}{2}
]

Important properties:

- Odd function: `sinh(-x) = -sinh(x)`.
- `sinh(0) = 0`.
- Monotonically increasing over the entire real number line.
- Negative values when x is negative and positive when x is positive.
- As x grows large, sinh(x) grows very fast and can exceed the representation range of double.

Example:

~~~java
double positive = Math.sinh(2.0);
double negative = Math.sinh(-2.0);

System.out.println(positive > 0.0); // true
System.out.println(negative < 0.0); // true
double oddSymmetryError = Math.abs(negative + positive);
System.out.println(oddSymmetryError); // gần 0.0
~~~

The error calculation illustrates odd symmetry without assuming two double results must be strictly equal. In general floating-point testing, use a tolerance rather than relying on exact equality when a computation has multiple steps.

## 5. Graph and Properties of cosh(x)

The hyperbolic cosine has the formula:

[
\cosh(x)=\frac{e^x+e^{-x}}{2}
]

Properties:

- Even function: `cosh(-x) = cosh(x)`.
- `cosh(0) = 1`.
- Always not less than 1 in real mathematics.
- Has its minimum value at x = 0.
- Decreases as x goes from negative infinity toward 0 and increases as x goes from 0 to positive infinity.
- Grows very fast with the magnitude of x; for sufficiently large inputs, the result can overflow to positive infinity.

Example:

~~~java
double left = Math.cosh(-1.5);
double right = Math.cosh(1.5);

System.out.println(left);
System.out.println(right);
System.out.println(Math.cosh(0.0)); // 1.0
~~~

In floating-point arithmetic, values at x very close to 0 may be rounded to exactly 1.0. That matches the finite precision of double; do not expect every non-zero x to produce a double representation greater than 1.

## 6. Graph and Properties of tanh(x)

The hyperbolic tangent is the ratio of sinh to cosh:

[
\tanh(x)=\frac{\sinh(x)}{\cosh(x)}
]

Properties:

- Odd function: `tanh(-x) = -tanh(x)`.
- `tanh(0) = 0`.
- Monotonically increasing on the real line.
- Mathematically lies in the open interval (-1, 1) for finite inputs.
- Approaches -1 as x approaches negative infinity and approaches 1 as x approaches positive infinity.
- In double, for sufficiently large finite inputs, the result can be rounded to exactly -1.0 or 1.0.

~~~java
double small = Math.tanh(0.5);
double large = Math.tanh(10.0);

System.out.println(small); // khoảng 0.462...
System.out.println(large); // gần 1.0
~~~

Tanh is often used as a function that squashes values into a bounded range. When the input has a large magnitude, the derivative approaches 0, so small changes in input produce very small changes in output.

## 7. Domain and Range

All three functions accept any double value, including NaN and infinities; however, you must distinguish the mathematical real-number domain from IEEE 754 special values.

| Function | Mathematical Domain | Mathematical Range |
| --- | --- | --- |
| sinh(x) | All real numbers | All real numbers |
| cosh(x) | All real numbers | [1, +∞) |
| tanh(x) | All real numbers | (-1, 1) |

In Java, the input is a double. The result can be finite, infinite, or NaN depending on the input and magnitude. With tanh, values of ±1 can appear due to floating-point rounding even for finite inputs; do not use that to conclude the input was infinite.

## 8. Parity and Symmetry

Symmetry helps verify and simplify expressions:

| Function | Property | Consequence |
| --- | --- | --- |
| `sinh` | Odd | `sinh(-x) = -sinh(x)` |
| `cosh` | Even | `cosh(-x) = cosh(x)` |
| `tanh` | Odd | `tanh(-x) = -tanh(x)` |

Example:

~~~java
double x = 0.75;

double sinhError = Math.abs(Math.sinh(-x) + Math.sinh(x));
double coshError = Math.abs(Math.cosh(-x) - Math.cosh(x));
double tanhError = Math.abs(Math.tanh(-x) + Math.tanh(x));

System.out.println(sinhError);
System.out.println(coshError);
System.out.println(tanhError);
~~~

The error is not necessarily strictly 0 because results are rounded to double. You can check that the error stays below a chosen tolerance for the application's data domain.

## 9. Basic Hyperbolic Identities

Commonly used identities:

[
\cosh^2(x)-\sinh^2(x)=1
]

[
\tanh(x)=\frac{\sinh(x)}{\cosh(x)}
]

[
1-\tanh^2(x)=\frac{1}{\cosh^2(x)}
]

They are useful for transforming expressions and building tests. However, you should not verify them with exact equality on double.

~~~java
double x = 0.8;
double sinh = Math.sinh(x);
double cosh = Math.cosh(x);
double tanh = Math.tanh(x);

double identity1 = cosh * cosh - sinh * sinh;
double identity2 = sinh / cosh;

System.out.println(identity1); // gần 1.0
System.out.println(identity2); // gần tanh
~~~

For large x, squaring cosh or sinh can overflow; subtracting two large nearby values can also lose many significant digits. Choose an appropriate test range or use a more numerically stable expression for specific calculation purposes.

## 10. Derivatives and Computational Meaning

Basic derivatives:

[
\frac{d}{dx}\sinh(x)=\cosh(x)
]

[
\frac{d}{dx}\cosh(x)=\sinh(x)
]

[
\frac{d}{dx}\tanh(x)=\operatorname{sech}^2(x)
=1-\tanh^2(x)
]

In numerical optimization and machine learning, the derivative of tanh is often computed from the output:

~~~java
double z = 0.7;
double y = Math.tanh(z);
double derivative = 1.0 - y * y;
~~~

This formula is convenient when y has already been computed. For large inputs, y can round to ±1, causing the derivative computed by the expression above to become 0. That is a consequence of saturation in double; if the application is sensitive to very small gradients, examine numerical stability and the representation of the entire model.

## 11. Comparison with sin, cos, and tan

Circular trigonometric functions and hyperbolic functions share some formal relationships but have different behaviors:

| Circular Function | Hyperbolic Function | Notable Difference |
| --- | --- | --- |
| `sin(x)` | `sinh(x)` | sin is bounded in [-1,1], sinh is unbounded |
| `cos(x)` | `cosh(x)` | cos oscillates, cosh is always ≥ 1 |
| `tan(x)` | `tanh(x)` | tan has vertical asymptotes, tanh is bounded in (-1,1) |

The trigonometric identity is `cos²(x) + sin²(x) = 1`, whereas the hyperbolic identity is `cosh²(x) - sinh²(x) = 1`. The minus sign is the point to remember.

Do not replace `Math.sin` with `Math.sinh` just because the names look similar. They describe different mathematical models.

## 12. Special Values: Zero, Infinity, and NaN

The Math methods follow IEEE 754 rules for special values:

| Input x | `Math.sinh(x)` | `Math.cosh(x)` | `Math.tanh(x)` |
| --- | --- | --- | --- |
| +0.0 | +0.0 | 1.0 | +0.0 |
| -0.0 | -0.0 | 1.0 | -0.0 |
| +Infinity | +Infinity | +Infinity | 1.0 |
| -Infinity | -Infinity | +Infinity | -1.0 |
| NaN | NaN | NaN | NaN |

Signed zero can be important in some floating-point operations. For example, `Math.tanh(-0.0)` preserves the negative sign of zero. If the application only cares about the mathematical value 0, distinguishing them may not be necessary; if logic depends on sign, check explicitly.

## 13. Overflow with sinh and cosh

Sinh and cosh grow exponentially as the input magnitude increases. double has a finite range, so for sufficiently large inputs, the result cannot be represented finitely and becomes infinite.

~~~java
double x = 1000.0;

System.out.println(Math.sinh(x)); // Infinity
System.out.println(Math.cosh(x)); // Infinity
~~~

Do not rely on a hard-coded threshold without considering the data type and operation contract. If the result can be large, check `Double.isInfinite` or `Double.isFinite` (since Java 8) before using it further. On Java 5, you can combine `Double.isInfinite` and `Double.isNaN`.

Overflow does not necessarily mean the input is invalid. It can simply indicate that the mathematical result lies outside the double range. The application needs to decide whether to report an error, clamp the input domain, or use another numerical method.

## 14. Tanh Saturation Near ±1

Tanh is mathematically bounded. As |x| increases, the result approaches ±1. With double, a sufficiently large finite input can yield a result equal to ±1 after rounding.

~~~java
double positive = Math.tanh(100.0);
double negative = Math.tanh(-100.0);

System.out.println(positive); // 1.0 trên double
System.out.println(negative); // -1.0 trên double
~~~

This is not overflow. Tanh still returns a finite value within the double range; finite precision causes the difference from 1 to be smaller than what can be represented.

If tanh is used in a model needing gradients, saturation can cause the gradient computed via `1 - y*y` to become 0. Consider input normalization, activation function choice, and algorithm stability.

## 15. Why Not Compute Manually Using Math.exp?

One could write the formulas directly:

~~~java
double x = 2.0;
double sinh = (Math.exp(x) - Math.exp(-x)) / 2.0;
double cosh = (Math.exp(x) + Math.exp(-x)) / 2.0;
double tanh = (Math.exp(x) - Math.exp(-x))
        / (Math.exp(x) + Math.exp(-x));
~~~

However, this approach should not replace `Math.sinh`, `Math.cosh`, and `Math.tanh` in ordinary code:

- For x near 0, subtracting two nearby numbers can cause cancellation.
- For large x, `Math.exp(x)` can overflow before the subsequent division has a chance to bring the result back into the finite range.
- A hand-written tanh formula can hit Infinity/Infinity resulting in NaN even though mathematical tanh is bounded.
- Handling signed zero, infinities, and NaN easily fails to match the standard API contract.

Use the dedicated functions so the runtime can apply algorithms suited to the input range.

## 16. Cancellation at Inputs Near Zero

When x is very close to 0, exp(x) and exp(-x) are both close to 1. Subtracting two nearly equal values loses significant digits in the intermediate result. This is catastrophic cancellation.

Similarly, the formula cosh(x) - 1 can lose precision when x is small because cosh(x) is very close to 1. If you need to compute this expression for small x, do not assume direct subtraction always preserves the desired accuracy.

The APIs `Math.sinh`, `Math.cosh`, and `Math.tanh` are designed to compute their respective functions better than naive combined exp formulas. For special combined expressions like `cosh(x) - 1`, look for a stable formula for the input range or use a dedicated numerical library if high accuracy is required.

## 17. Math and StrictMath

Java has both `Math` and `StrictMath` for hyperbolic functions:

~~~java
double x = 1.25;

double fastChoice = Math.sinh(x);
double reproducibleChoice = StrictMath.sinh(x);
~~~

`Math` allows the runtime to use platform-appropriate optimized implementations, whereas `StrictMath` specifies results more strictly to increase consistency across Java implementations.

Choose `StrictMath` when cross-platform reproducibility of results is an important requirement. Choose `Math` for general computational needs when there is no bit-for-bit cross-platform requirement. Do not assume one API is always faster across all JVMs; if performance matters, benchmark on the actual runtime and workload.

## 18. Application: The Catenary Curve

A uniform flexible cable hanging between two points under gravity, in an idealized model with load distributed uniformly along horizontal length, forms a catenary:

[
y=a\cosh\left(\frac{x}{a}\right)
]

Where a is a positive parameter depending on tension and load. The cosh function describes the sagging shape of the cable.

~~~java
static double catenaryHeight(double x, double a) {
    if (!(a > 0.0)) {
        throw new IllegalArgumentException("a must be positive");
    }
    return a * Math.cosh(x / a);
}
~~~

This is an idealized model. Practical engineering problems also require boundary conditions, measurement units, load distribution, and numerical limits. If x/a is large, cosh can overflow; determine the valid physical domain before computing.

## 19. Application: tanh in Value-Squashing Models

Tanh maps real inputs to a bounded range, commonly used in some machine learning and signal processing models:

[
y=\tanh(x)
]

The output is symmetric around 0, convenient when needing a signal that has both negative and positive values while remaining bounded.

~~~java
static double activation(double weightedSum) {
    return Math.tanh(weightedSum);
}
~~~

Tanh is not statistical data normalization and does not by itself solve input scaling issues. For large |x|, the output saturates near ±1; this can make gradients small. Choose the function based on architecture and data characteristics, not merely because the output lies in a neat interval.

## 20. Testing and Comparing double Results

Transcendental functions return approximate doubles. Testing should focus on:

- Values 0, -0.0, and both sides near 0.
- Moderate positive/negative values to check parity (even/odd symmetry).
- Large inputs causing overflow for sinh/cosh.
- Large inputs causing tanh saturation.
- NaN and ±Infinity.
- Identities in ranges where intermediate calculations do not overflow.

Example test with tolerance:

~~~java
static boolean nearlyEqual(double actual,
                           double expected,
                           double tolerance) {
    return Math.abs(actual - expected) <= tolerance;
}

double x = 0.8;
double lhs = Math.cosh(x) * Math.cosh(x)
        - Math.sinh(x) * Math.sinh(x);

System.out.println(nearlyEqual(lhs, 1.0, 1.0e-12));
~~~

Tolerance must be based on the input domain, algorithm sensitivity, and accumulated error. For very large or very small results, relative or ULP-aware comparisons may be needed rather than a single absolute tolerance.

## 21. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Confusing sinh/cosh/tanh with sin/cos/tan | Using the wrong mathematical model | Distinguish circular and hyperbolic functions |
| Computing manually with exp(x) and exp(-x) | Early cancellation or overflow | Call Math.sinh/cosh/tanh |
| Thinking cosh is an odd function | Wrong sign and symmetry | cosh is an even function |
| Thinking sinh is always positive | Wrong for negative inputs | sinh is an odd function |
| Thinking tanh can exceed ±1 | Misinterpreting the range | Tanh is bounded; finite double may round to ±1 |
| Treating tanh equal to 1 as an infinite input | Confusing saturation with infinity | Check input separately with Double.isInfinite |
| Using cosh² - sinh² = 1 to test very large x | Intermediates can overflow/cancel | Choose a stable test range |
| Comparing doubles with == in all cases | Tests easily fail due to rounding error | Use appropriate tolerance |
| Forgetting signed zero | Loss of sign info in some algorithms | Test +0.0 and -0.0 if sign matters |
| Choosing Math/StrictMath by guessing speed | Decision without measurements | Choose based on reproducibility needs and benchmark |

## 22. Practice Exercises

**Exercise 1 — Compute all three functions.** Compute sinh, cosh, and tanh for -2, -1, 0, 1, and 2. Observe the sign and symmetry of each function.

**Exercise 2 — Check parity.** Write tests for `sinh(-x) = -sinh(x)`, `cosh(-x) = cosh(x)`, and `tanh(-x) = -tanh(x)` with a tolerance.

**Exercise 3 — Identities.** Verify `cosh²(x) - sinh²(x) ≈ 1` in a moderate x range. Increase x to observe overflow in the squaring operations.

**Exercise 4 — Special values.** Call all three functions with +0.0, -0.0, NaN, +Infinity, and -Infinity. Record the results and explain signed zero.

**Exercise 5 — Overflow and saturation.** Gradually increase the input magnitude. Identify when sinh/cosh return infinity and when tanh rounds to ±1 on the JDK in use.

**Exercise 6 — Compare exp formulas.** Compare hand-written exp formulas with Math.sinh/cosh/tanh near zero and at large inputs. Explain cancellation and overflow.

**Exercise 7 — Math and StrictMath.** Run both groups of methods on representative inputs. Identify application requirements for reproducibility and measure performance if it is a deciding factor.

**Exercise 8 — Catenary model.** Write a function to compute catenary height for positive a. Check symmetry around x = 0 and handle inputs that can cause cosh overflow.

**Exercise 9 — Tanh activation.** Compute the derivative `1 - tanh(x)^2` for small, moderate, and large inputs. Observe saturation and explain the impact on gradients.

## 23. Takeaways

- `Math.sinh`, `Math.cosh`, and `Math.tanh` are Java 5+ APIs that take double and return double.
- `sinh(x)` is an odd, monotonically increasing, unbounded function; `cosh(x)` is an even function with minimum value 1 at 0.
- `tanh(x)` is an odd, monotonically increasing function mathematically bounded in (-1, 1).
- The hyperbolic identity is `cosh²(x) - sinh²(x) = 1`; do not confuse the sign with the circular trigonometric identity.
- Signed zero, NaN, and infinities have defined results; test them if the application depends on special values.
- Sinh/cosh can overflow for large finite inputs; tanh can saturate to ±1 due to double rounding.
- Do not manually assemble formulas using Math.exp in ordinary code because cancellation and overflow can occur.
- Use Math for ordinary computations; use StrictMath when strict result consistency across Java implementations is required.
- Compare double results using tolerance or magnitude-appropriate methods, not exact equality by default.
- Choose functions according to the mathematical model and input domain policy; test at zero, near zero, large values, and special values.
