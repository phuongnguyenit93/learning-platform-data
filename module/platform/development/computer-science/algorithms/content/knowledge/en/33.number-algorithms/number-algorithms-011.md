# Distinguishing Method Error from Floating-Point Error

In **numerical algorithms**, an approximate result can be wrong because **the method itself is an approximation** or because **the computer rounds when representing, adding, subtracting, multiplying, and dividing**. These two causes differ and must be diagnosed separately.

- **Method error** (truncation/discretization/iteration error): error that would still exist if every arithmetic operation were carried out in exact real arithmetic, because we use an approximate formula, finite step size, or finitely many iterations.
- **Floating-point error** (representation/roundoff error): error because real numbers cannot always be represented in finitely many bits, and operations must round to machine-representable values.
- **Data and model error**: measured inputs or physical models are already imprecise, independent of the two error types above.
- **Conditioning**: sensitivity of the mathematical output when inputs undergo small perturbations; distinct from code stability.

The most important practical takeaway is that **shrinking step h does not always improve the answer**. As h shrinks, method error may decrease while rounding error **increases** due to subtracting nearly equal numbers and dividing by h.

This lesson belongs to **Numerical Algorithms**, introducing a quantitative error decomposition model, finite-difference derivatives, trapezoidal integration, root-finding bisection, ULP, cancellation, compensated summation, stable quadratic formulas, BigDecimal/BigInteger, a standalone **Java 17+** program, independent QA methodology, and limits of error conclusions.

## 1. A Wrong Result Can Have Multiple Causes

Suppose a program approximates a derivative at a point. There are four distinct questions:

1. **Does the underlying problem accurately model reality?** E.g., measurement data was flawed or the model ignored friction.
2. **Does the method replace the original problem with an approximation?** E.g., taking a forward finite difference with h>0.
3. **Do machine operations preserve exact arithmetic values?** E.g., 0.1 has no finite binary expansion in double.
4. **Are the problem and computation sensitive to perturbations?** E.g., taking the difference of two nearly equal numbers or solving a near-singular system.

Do not lump all these discrepancies under “floating-point bug”.

| Source | Example | How can it be addressed? |
| --- | --- | --- |
| Model | Choosing an unsuitable physical equation | Build the right model |
| Data | Measurement off by 1 mm | Measure/calibrate better |
| Method | Finite difference h=0.1 instead of derivative | Reduce h prudently, switch to higher-order method |
| Roundoff | Subtracting close double values | Stable formulas, appropriate precision |
| Conditioning | Output shifts drastically on tiny input change | Sensitivity analysis, improve data/problem formulation |

A stable algorithm cannot fix a flawed model. Likewise, evaluating doubles at higher precision cannot turn an inherently finite approximation method into an exact mathematical formula.

## 2. Precise Definition of Three Quantities

To separate the two error types, define:

- **u**: exact mathematical solution.
- **u_h**: result of the method with step h (or iteration count k), assuming operations within the method are executed in **exact real arithmetic**.
- **û_h**: result actually computed in floating point when implementing the method on a machine.

When the same data and algorithm define these quantities, we have:

**û_h−u = (u_h−u) + (û_h−u_h)**.

Hence:

**Total error = method error + machine arithmetic error**.

Specifically:

**e_method=u_h−u**.

**e_float=û_h−u_h**.

And:

**|û_h−u|≤|e_method|+|e_float|**.

This is a **signed** decomposition: the two components can coincidentally cancel each other out. Do not simply add absolute values and claim that is the exact realized error.

### When Inputs Are Also Imprecise

If the true input is d while the program receives d̃, add a **F(d̃)−F(d)** component or another appropriate decomposition. Never hide input error under “roundoff” if the data was already inaccurate before reaching the computer.

### When Exact u Is Unknown

Many real problems lack simple analytical solutions. We need:

- A higher-precision reference solution.
- A mathematical error bound.
- An independent oracle.
- Or theoretically grounded convergence and invariant checks.

You cannot look at a single double output and measure each error component without reference information.

## 3. Absolute Error, Relative Error, and Residual

Given true value u and computed result x:

**Absolute error:** E_abs=|x−u|.

**Relative error:** E_rel=|x−u|/|u|, when u≠0.

Examples:

- u=1000, x=999 ⇒ E_abs=1, E_rel=0.001.
- u=0.001, x=0.002 ⇒ E_abs=0.001, E_rel=1.

When u=0, E_rel by this formula is **undefined**. If u is tiny, E_rel can also be huge even when E_abs is small.

### Combined Tolerance

When testing floating-point results, a commonly useful criterion is:

**|actual−expected|≤atol+rtol·|expected|**.

Where:

- **atol**: absolute error threshold in problem units.
- **rtol**: relative error threshold.
- Both must derive from accuracy requirements and data scale, not mechanically copying a single EPS constant for every problem.

### Residual Differs from Solution Error

In root finding f(x)=0, **residual=|f(x)|**. A small residual does not automatically guarantee x is close to the root if f is very flat or the problem is ill-conditioned.

For example, f(x)=10^−12(x−1) has exact root x=1. Yet at x=2, the residual is only 10^−12, while the error in x is **1**.

## 4. Method Error Exists Even with Perfect Arithmetic

Typical cases:

1. **Finite-difference derivative:** using [f(x+h)−f(x)]/h instead of f'(x).
2. **Numerical integration:** replacing an integral with a sum of trapezoids.
3. **Stopping iteration:** returning midpoint after 20 bisections instead of the exact root.
4. **Truncating an infinite series:** using a few terms of a Taylor expansion.
5. **Discretizing differential equations:** using a finite mesh instead of a continuous domain.
6. **Polynomial interpolation/approximation:** replacing a function with a bounded-degree polynomial.

In all these cases, the approximation formula itself is the error source. It needs neither a CPU nor `double` to appear.

### Truncation Error Does Not Mean Type Casting

In numerical analysis, **truncation error** usually refers to cutting off a series or limiting method order/step. In programming, “truncate” can also mean **dropping the fractional part when casting**, which is number-representation behavior. The two concepts share a name yet play different roles.

## 5. Forward Difference and O(h) Error Order

For a sufficiently smooth function, define:

**D⁺_h f(x)=[f(x+h)−f(x)]/h**, h>0.

Taylor expansion:

**f(x+h)=f(x)+h f'(x)+(h²/2)f''(x)+O(h³)**.

Hence:

**D⁺_h f(x)=f'(x)+(h/2)f''(x)+O(h²)**.

Method error is typically of order:

**O(h)**.

### Fully Analytical Example

Take **f(x)=x³** and **x=2**.

True derivative:

**f'(2)=3·2²=12**.

Forward difference formula in exact real arithmetic:

**[(2+h)³−8]/h = 12+6h+h²**.

Thus:

**e_method=6h+h²**.

With h=0.1:

**D⁺_0.1=12.61** and **e_method=0.61**.

No double arithmetic is needed to produce the 0.61 error: it is a consequence of the forward difference formula at finite h.

### Why Does Increasing Precision Not Solve This?

If exact decimal arithmetic is used with h=0.1, we still get **12.61**, because that is the **exact result of the approximation formula**, not the true derivative 12.

## 6. Central Difference and O(h²) Order

Central difference:

**D⁰_h f(x)=[f(x+h)−f(x−h)]/(2h)**.

If f is sufficiently smooth near x, Taylor expansion gives:

**D⁰_h f(x)=f'(x)+(h²/6)f'''(x)+O(h⁴)**.

Method error is typically of order **O(h²)**.

For the same f(x)=x³ at x=2:

**[(2+h)³−(2−h)³]/(2h) = 12+h²**.

So:

**e_method=h²**.

With h=0.1:

- Forward difference: **12.61**, method error 0.61.
- Central difference: **12.01**, method error 0.01.
- True derivative: **12**.

Switching from an O(h) formula to an O(h²) formula cuts method error **without replacing double with another numeric type**.

### Smoothness Assumptions Are Required

Central difference does not automatically guarantee O(h²) for every function. For instance, |x| lacks an ordinary derivative at x=0. If f is not sufficiently differentiable or higher derivatives are unbounded in the region, the approximation formula may fail to achieve the stated error order.

## 7. As h Shrinks, Method Error Drops While Roundoff Can Rise

Numerical differentiation formulas subtract **two very close values**:

**f(x+h)−f(x)** or **f(x+h)−f(x−h)**.

When h is small, the numerator is small while operands can have ordinary magnitudes. Rounding/representation errors in them get **divided by h** and amplified.

A common qualitative model is:

**E(h) ≲ C₁h^p + C₂u/h**.

Where p=1 for standard forward difference, p=2 for central difference, u is unit roundoff, and C₁,C₂ depend on the function and evaluation method.

- Term **C₁h^p** shrinks as h shrinks.
- Term **C₂u/h** can grow as h shrinks.

Hence total error usually has a sweet spot where **h is small enough without being too small**.

### Rough Balancing Rule of Thumb

After normalizing scale, an ideal balance suggests:

- Forward difference: **h around sqrt(u)**.
- Central difference: **h around u^(1/3)**.

This is not an exact optimal threshold for every function. If higher derivatives are unusually small/large, inputs are near 0, |x| varies, or f is evaluated unstably, optimal h shifts.

### When h Is Too Small

If x+h and x−h both round to x, the numerator in both formulas becomes 0. The machine result can be **0** even though the true derivative is far from 0.

Shrinking h unconditionally is a numerical algorithm design mistake, not an “increase precision” step.

## 8. Exact Experiment with f(x)=x³ at x=2

The “ideal” column is the **algebraic formula of the method in exact real arithmetic**, printed via double to 9 decimal places. The “double” column evaluates **f(x±h) and subtracts directly on the machine**.

| h | Ideal forward | Double forward | Ideal central | Double central |
| --- | ---: | ---: | ---: | ---: |
| 0.1 | 12.610000000 | 12.610000000 | 12.010000000 | 12.010000000 |
| 10^−8 | 12.000000060 | 11.999999927 | 12.000000000 | 11.999999927 |
| 10^−12 | 12.000000000 | 12.001066807 | 12.000000000 | 12.001066807 |
| 10^−16 | 12.000000000 | 0.000000000 | 12.000000000 | 0.000000000 |

### Interpretation

**h=0.1:** the large gap comes mainly from the method, so changing the formula yields clear gains.

**h=10^−8:** the ideal formula is already very close to 12, yet double evaluation from two close values is off by roughly 7.3×10^−8.

**h=10^−12:** double error grows to roughly 0.0010668, vastly exceeding ideal method error.

**h=10^−16:** 2±h rounds to 2 in double, so both difference formulas return **0**.

Printing 9 digits does not mean method error is truly 0 at tiny h: e.g., central has e_method=h², yet 10^−24 is below display resolution.

### Caution When Using “Ideal Values” in Code

Literal 1e-8 is represented as a binary64 close to the ideal decimal value. In the illustration, formulas **12+6h+h² and 12+h²** serve as explanatory references, though when evaluated in Java double they also undergo rounding. A certified roundoff decomposition requires higher-precision references and exact definitions of true inputs.

## 9. Binary Representation Error: 0.1+0.2

IEEE-754 binary floating point represents numbers of the form **m·2^k** within the allotted mantissa/exponent range. Most decimal fractions like 0.1 lack finite binary representations.

Hence:

~~~java
System.out.println(0.1 + 0.2);
System.out.println((0.1 + 0.2) == 0.3);
~~~

outputs:

~~~text
0.30000000000000004
false
~~~

Real-number addition **0.1+0.2=0.3** is not broken. The discrepancy comes from **binary input approximation and rounding on addition**.

### BigDecimal Does Not Turn Approximate Methods into Exact Ones

~~~java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
System.out.println(a.add(b));
~~~

outputs **0.3** because decimal strings are stored exactly for this addition. Yet computing forward difference with h=0.1 using BigDecimal still yields 12.61; that **method error** is untouched.

Do not construct BigDecimal from an **already-rounded double** if the goal is preserving exact user-entered decimal strings. BigDecimal also requires a rounding policy for divisions without finite decimal expansions like 1/3.

## 10. ULP, Machine Epsilon, and Unit Roundoff

For Java double (IEEE-754 binary64):

- Significand precision is **53 bits**.
- **Math.ulp(1.0)=2^−52≈2.220446049250313×10^−16**.
- **Unit roundoff u≈2^−53≈1.1102230246251565×10^−16** under standard round-to-nearest in the normal number range.

**ULP** relates to spacing between representable numbers around a given magnitude. Spacing scales with the exponent.

Do not assume:

- Every number's ULP equals Math.ulp(1.0).
- Machine epsilon and unit roundoff are the same number.
- Every operation has relative error ≤u under underflow, overflow, NaN, or division by 0.

### Experiment 2^53+1

**2^53=9007199254740992**.

**2^53+1=9007199254740993** is not exactly representable in double. Thus in double:

~~~java
double x = 9007199254740992.0;
System.out.println(x + 1.0 == x);
~~~

prints **true**.

Mathematically 1 was added, yet the machine value stays unchanged. This is **roundoff/representation**, not method error.

If exact large integers must be preserved, use **BigInteger**, not double merely because it has a wide exponent range.

## 11. Non-Associativity and Cancellation When Summing Numbers

In real arithmetic, addition is associative. In floating point, each addition can round so:

**fl(fl(a+b)+c)** can differ from **fl(a+fl(b+c))**.

Example sequence:

**[10^16,1,−10^16]**.

Exact mathematical sum is **1**.

If summed sequentially in double:

1. 10^16+1 rounds to 10^16.
2. 10^16−10^16=0.

Naive result is **0**.

If 10^16−10^16 is summed first and then +1, the result is **1**.

### Cancellation and Errors Already Present Before Subtraction

Do not claim “subtracting two nearly equal numbers always creates large error on its own”. Sometimes subtracting two already-represented floating-point numbers is exact (cf. **Sterbenz's lemma**).

Usually the problem is that the two operands **already contain prior errors**; taking their small difference makes those prior errors huge relative to the target difference.

For example, (10^16+1)−10^16 ought to equal 1, yet the first operand was already rounded to 10^16. The final subtraction 10^16−10^16 is **exact** yet still returns the wrong answer relative to the original problem.

## 12. Conditioning of Subtraction and Numerical Stability

For y=a−b with y≠0, a relative condition number for relative perturbations of both inputs is roughly:

**κ≈(|a|+|b|)/|a−b|**.

When a≈b, the denominator is tiny so κ is huge. A tiny relative perturbation in the operands can cause a large relative error in the difference.

### Conditioning and Stability Are Different Properties

**Conditioning:** is the mathematical problem sensitive to input changes?

**Numerical stability:** does the algorithm avoid unreasonable amplification of machine arithmetic errors?

A backward-stable algorithm yields the exact result for a **slightly perturbed input dataset**. Yet if the problem is ill-conditioned, the output can still differ noticeably from the original data's solution.

Conversely, a well-conditioned problem can still be solved poorly by a numerically unstable formula.

### Forward Error and Backward Error

- **Forward error**: distance from machine result to true answer.
- **Backward error**: smallest input change (in an appropriate norm) making the machine result the exact solution of the perturbed problem.

Do not judge stability just by seeing one test print several seemingly accurate digits. Near-singular cases are what usually expose bugs.

## 13. Quadratic Formula: Algebraically Equivalent, Numerically Different

For:

**a x²+b x+c=0**, a≠0,

the formula:

**x=(-b±sqrt(b²−4ac))/(2a)**

is valid over reals when the discriminant is non-negative. Yet when -b is close to sqrt(discriminant), the small root is computed by **subtracting two nearly equal numbers**, risking loss of many significant bits.

### Example a=1, b=−10^16, c=1

Equation:

**x²−10^16x+1=0**.

Large root is around 10^16; small root is around **10^−16**.

In double, sqrt(b²−4) can round to 10^16. Thus:

**(-b−sqrt(...))/2**

rounds to **0**.

### More Stable Formulation

Compute:

**q=−0.5(b+sign(b)·sqrt(b²−4ac))**.

Then use Vieta's formulas:

**x_large=q/a**.

**x_small=c/q**.

For the coefficients above, dividing c/q yields the small root around **1.0E−16**, instead of 0.

### Boundary Conditions

If q=0, discriminant negative, b²−4ac overflows, underflows, or coefficients are wildly scaled, extra handling is needed. This is an example of **reforming calculation to curb roundoff**, not a complete solver for every edge case.

An **algebraically valid** expression is not necessarily **numerically stable in double**.

## 14. Compensated Summation: Neumaier

To sum many numbers of varying magnitudes, one improvement is **compensated summation**.

Neumaier's algorithm maintains two variables **sum** and **compensation**:

~~~text
sum = 0
compensation = 0

for x in values:
    next = sum + x

    if abs(sum) >= abs(x):
        compensation += (sum - next) + x
    else:
        compensation += (x - next) + sum

    sum = next

return sum + compensation
~~~

On **[10^16,1,−10^16]**:

- Exact real sum: 1.
- Naive double sum: **0**.
- Neumaier sum: **1**.

### Not Magic

Neumaier still runs in double; compensation itself can round. If original inputs were already misconverted to double, no lost integer or decimal digits can be reconstructed from absent information.

**Kahan summation** is also a compensated technique, though not identical to Neumaier. Kahan does not guarantee recovering 1 on every severe cancellation ordering like the example above. Do not conflate the two variants or promise absolute exactness.

### Pairwise Summation

Another technique sums via a balanced binary tree instead of left-to-right. It can reduce roundoff accumulation depth across many datasets, though without universal accuracy guarantees in all situations.

## 15. Trapezoidal Integration: Method Error Independent of Roundoff

Consider the integral:

**I=∫₀¹ x² dx = 1/3**.

Composite trapezoidal rule with n equal panels, h=1/n:

**T_n=h[(f(0)+f(1))/2+Σ from i=1 to n−1 f(ih)]**.

For f(x)=x², we have the exact algebraic formula:

**T_n=1/3+1/(6n²)**.

Hence:

**e_method=T_n−I=1/(6n²)**.

### Example n=4

**T₄=0.34375**.

**I=1/3≈0.33333333**.

Method error:

**1/96≈0.01041667**.

This error persists even if summed with exact rationals. It comes from **replacing a curve with straight line segments** in the trapezoidal rule.

### Convergence Order

As n grows, h=1/n shrinks and method error here decreases as **O(h²)**.

However, increasing n also increases addition count and function evaluations. At huge n, roundoff, time, and memory can become limiting factors. If high accuracy is needed, a higher-order quadrature rule or analytical transformation can beat unboundedly increasing n.

## 16. Root-Finding Bisection: Error from Stopping Iteration

Solve:

**f(x)=x²−2=0** on [1,2].

Exact positive root is **sqrt(2)**.

Bisection repeatedly keeps the half-interval whose endpoints have opposite signs of f.

If sign checks are accurate, after k halvings:

**R_k−L_k=(R₀−L₀)/2^k**.

Returning the midpoint:

**|x_k−x*|≤(R_k−L_k)/2**.

### After 12 Iterations

With [1,2]:

**Width=1/4096=0.000244140625**.

**Midpoint=1.4141845703125**.

**Interval-based root error bound=0.0001220703125**.

Error from stopping at 12 iterations is **method/iteration error**. Even in exact real arithmetic, there is no reason a finite dyadic midpoint should equal sqrt(2).

### Machine Error Can Break the Invariant Too

- Midpoint can round to L or R when endpoints are very close.
- f(mid) can get the wrong sign from unstable evaluation.
- `(L+R)/2` can overflow if L,R are huge.
- Bisection must **keep the root in the interval**; if sign evaluation fails, the width-based error bound is no longer guaranteed.

Do not simply increase iteration count to “be safer”; check **stagnation** and the conditioning of evaluating f.

## 17. Small Residual Does Not Guarantee Small Root Error

Given:

**f(x)=10^−12(x−1)**.

Exact root x*=1. At x=2:

**|f(2)|=10^−12**,

even though:

**|x−x*|=1**.

Using only the rule “stop when residual<10^−9” accepts x=2 with a huge error.

Inferring distance to the root from residual typically requires:

- A lower bound on |f'| near the root.
- A proof of monotonicity/injectivity.
- A certified root-enclosing interval.
- Or suitable conditioning bounds.

### Role of Conditioning

A function can change very little when x changes a lot, so small residual lacks sufficient information about x. This is a **sensitivity/scaling issue**, not necessarily roundoff.

## 18. Representation and Arithmetic in Java 17+

**double** has a 53-bit significand and finite exponent. It is fast and fits many real calculations with reasonable tolerances.

**BigInteger** stores exact integers beyond int/long, given sufficient resources.

**BigDecimal** stores decimal numbers as unscaled integer + scale; handy when inputs and outputs have decimal semantics such as money or quantized measurements. Yet BigDecimal.divide may require a rounding mode and precision, since numbers like 1/3 lack finite decimal expansions.

### Constructing BigDecimal from the Right Source

To preserve exact user-entered decimals:

~~~java
BigDecimal exactDecimal = new BigDecimal("0.1");
~~~

Do not confuse with:

~~~java
BigDecimal exactBinaryValue = new BigDecimal(0.1);
~~~

The second converts the **already-approximated double 0.1** into the exact decimal representation of that binary value. It does not recover decimal 1/10 from already-rounded data.

### BigDecimal Does Not Erase Method Error

Using BigDecimal to evaluate forward difference at h=0.1 still gives roughly 12.61. It only changes how arithmetic is carried out, not the mathematical method.

### Math.fma

In an expression of the form **a*b+c**, Math.fma performs fused multiply-add with a **single final rounding**, useful in certain stable algorithms. Yet it does not turn arbitrary operation sequences into exact reals, and cannot fix method error.

### Java 17 Strict Floating-Point

Java 17 applies strict floating-point semantics to floating-point expressions; this makes language behavior better defined, **not** rounding-free in double operations.

## 19. Complete Java 17+: Demonstration Program

The program below **reads no stdin** because exercises vary in format. It runs fixed scenarios and prints cross-checkable stdout:

- 0.1+0.2 and ULP.
- Losing one unit at 2^53.
- Finite differences at 4 h levels alongside ideal method formulas.
- Bisection for sqrt(2) in 12 iterations.
- Trapezoidal integration n=4.
- Naive sum vs. Neumaier.
- Direct vs. stable computation of the small quadratic root.
- BigDecimal subtracting two large decimal numbers.

**Filename: NumericalErrorSourcesDemo.java**

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.Locale;

public class NumericalErrorSourcesDemo {

    static double cubic(double x) {
        return x * x * x;
    }

    static double forwardDifference(double x, double h) {
        return (cubic(x + h) - cubic(x)) / h;
    }

    static double centralDifference(double x, double h) {
        return (cubic(x + h) - cubic(x - h)) / (2.0 * h);
    }

    // Exact algebraic formulas at x=2 in real arithmetic,
    // evaluated as double only for comparison and display.
    static double idealForwardAtTwo(double h) {
        return 12.0 + 6.0 * h + h * h;
    }

    static double idealCentralAtTwo(double h) {
        return 12.0 + h * h;
    }

    record Bracket(double left, double right) {
        double middle() {
            return left + (right - left) / 2.0;
        }

        double halfWidth() {
            return (right - left) / 2.0;
        }
    }

    static Bracket bisectionSqrtTwo(int steps) {
        if (steps < 0) {
            throw new IllegalArgumentException(
                    "steps must be nonnegative");
        }

        double left = 1.0;
        double right = 2.0;

        for (int i = 0; i < steps; i++) {
            double mid = left + (right - left) / 2.0;

            // Stop if midpoint can no longer move.
            if (mid == left || mid == right) break;

            double value = mid * mid - 2.0;

            if (value == 0.0) {
                return new Bracket(mid, mid);
            } else if (value < 0.0) {
                left = mid;
            } else {
                right = mid;
            }
        }

        return new Bracket(left, right);
    }

    static double trapezoidSquare(int pieces) {
        if (pieces <= 0) {
            throw new IllegalArgumentException(
                    "pieces must be positive");
        }

        double h = 1.0 / pieces;
        double sum = 0.5; // (f(0)+f(1))/2 for f(x)=x^2.

        for (int i = 1; i < pieces; i++) {
            double x = i * h;
            sum += x * x;
        }

        return h * sum;
    }

    static double naiveSum(double[] values) {
        double sum = 0.0;
        for (double value : values) {
            sum += value;
        }
        return sum;
    }

    static double neumaierSum(double[] values) {
        double sum = 0.0;
        double compensation = 0.0;

        for (double value : values) {
            double next = sum + value;

            if (Math.abs(sum) >= Math.abs(value)) {
                compensation += (sum - next) + value;
            } else {
                compensation += (value - next) + sum;
            }

            sum = next;
        }

        return sum + compensation;
    }

    public static void main(String[] args) {

        System.out.println("Double 0.1+0.2: "
                + (0.1 + 0.2));

        System.out.println("Double sum equals 0.3: "
                + ((0.1 + 0.2) == 0.3));

        BigDecimal decimalSum =
                new BigDecimal("0.1")
                .add(new BigDecimal("0.2"));

        System.out.println("Decimal 0.1+0.2: "
                + decimalSum);

        System.out.println("ULP(1.0): "
                + Math.ulp(1.0));

        double two53 = 9007199254740992.0;

        System.out.println("2^53+1 equals 2^53 in double: "
                + (two53 + 1.0 == two53));

        System.out.println("Exact integer 2^53+1: "
                + BigInteger.ONE.shiftLeft(53)
                        .add(BigInteger.ONE));

        String[] labels = {
                "0.1", "1e-8", "1e-12", "1e-16"
        };
        double[] steps = {
                0.1, 1e-8, 1e-12, 1e-16
        };

        for (int i = 0; i < steps.length; i++) {
            double h = steps[i];

            System.out.printf(Locale.ROOT,
                    "Derivative h=%s: forward=%.9f, "
                    + "central=%.9f, idealForward=%.9f, "
                    + "idealCentral=%.9f%n",
                    labels[i],
                    forwardDifference(2.0, h),
                    centralDifference(2.0, h),
                    idealForwardAtTwo(h),
                    idealCentralAtTwo(h));
        }

        Bracket bracket = bisectionSqrtTwo(12);

        System.out.printf(Locale.ROOT,
                "Bisection 12: x=%.8f, width=%.8f, "
                + "halfBound=%.8f%n",
                bracket.middle(),
                bracket.right() - bracket.left(),
                bracket.halfWidth());

        double integral = trapezoidSquare(4);

        System.out.printf(Locale.ROOT,
                "Trapezoid x^2 n=4: value=%.8f, "
                + "methodError=%.8f%n",
                integral, integral - 1.0 / 3.0);

        double[] values = { 1e16, 1.0, -1e16 };

        System.out.println("Sum [1e16,1,-1e16]: naive="
                + naiveSum(values)
                + ", neumaier=" + neumaierSum(values));

        double a = 1.0;
        double b = -1e16;
        double c = 1.0;

        double sqrtDiscriminant =
                Math.sqrt(b * b - 4 * a * c);

        double naiveSmall =
                (-b - sqrtDiscriminant) / (2.0 * a);

        double q = -0.5 * (
                b + Math.copySign(sqrtDiscriminant, b));
        double stableSmall = c / q;

        System.out.println("Quadratic small root: naive="
                + naiveSmall + ", stable=" + stableSmall);

        System.out.println("Exact decimal difference: "
                + new BigDecimal("10000000000000001")
                .subtract(new BigDecimal(
                        "10000000000000000")));
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 NumericalErrorSourcesDemo.java
java NumericalErrorSourcesDemo
~~~

**Sample output:**

~~~text
Double 0.1+0.2: 0.30000000000000004
Double sum equals 0.3: false
Decimal 0.1+0.2: 0.3
ULP(1.0): 2.220446049250313E-16
2^53+1 equals 2^53 in double: true
Exact integer 2^53+1: 9007199254740993
Derivative h=0.1: forward=12.610000000, central=12.010000000, idealForward=12.610000000, idealCentral=12.010000000
Derivative h=1e-8: forward=11.999999927, central=11.999999927, idealForward=12.000000060, idealCentral=12.000000000
Derivative h=1e-12: forward=12.001066807, central=12.001066807, idealForward=12.000000000, idealCentral=12.000000000
Derivative h=1e-16: forward=0.000000000, central=0.000000000, idealForward=12.000000000, idealCentral=12.000000000
Bisection 12: x=1.41418457, width=0.00024414, halfBound=0.00012207
Trapezoid x^2 n=4: value=0.34375000, methodError=0.01041667
Sum [1e16,1,-1e16]: naive=0.0, neumaier=1.0
Quadratic small root: naive=0.0, stable=1.0E-16
Exact decimal difference: 1
~~~

### Reading the Results by Error Source

- **Double 0.1+0.2:** representation/roundoff.
- **Decimal sum:** same addition, appropriate numeric type preserves decimal string exactly.
- **Difference h=0.1:** method error is large.
- **Difference tiny h:** roundoff and cancellation dominate.
- **Bisection 12:** early-stopping error measured via interval width.
- **Trapezoid n=4:** error from numerical integration approximation method.
- **Naive vs Neumaier:** two summation implementations on identical input differ due to roundoff.
- **Quadratic root:** algebraically equivalent formulas with different numerical stability.
- **BigDecimal difference:** preserves exact difference of two large decimal integers.

### Program Limitations

The program demonstrates fixed cases, not an error-bound certification engine for all problems. “Ideal” formulas are presented algebraically yet printed via double, so printed output itself involves rounding. Bisection step counts and f assumptions were chosen to clearly illustrate both error sources; there is no guarantee those settings automatically fit an arbitrary black-box function.

## 20. QA Separating Causes via Independent Oracles

Perform QA in three layers:

### Layer 1 — Mathematical Solution or Bound

Whenever possible, write the analytical solution:

- f(x)=x³ ⇒ f'(2)=12.
- ∫₀¹x² dx=1/3.
- f(x)=x²−2 ⇒ positive root sqrt(2).
- Sum [10^16,1,−10^16]=1.

This is the ultimate comparison target.

### Layer 2 — Method in Ideal Arithmetic

Compute separately:

- Forward difference at 2: **12+6h+h²**.
- Central difference at 2: **12+h²**.
- Trapezoid n panels for x²: **1/3+1/(6n²)**.
- Bisection after k iterations: **width≤(R₀−L₀)/2^k** if signs are preserved.

This distinguishes **method error** from **machine error**.

### Layer 3 — Floating-Point Implementation Results

Compare actual code output against **ideal method results** on the same input, while varying h, n, precision, and cancellation cases.

If a result matches mathematics yet not the method, check how the oracle is defined. If the method already has large method error, never label that gap as roundoff.

## 21. Testing Method Convergence Order

### Finite-Difference Error Ratios

For forward difference:

**E_method(h)=6h+h² ≈6h** when h is small.

Thus:

**E_method(h)/E_method(h/2)≈2**.

For central difference:

**E_method(h)=h²**,

so:

**E_method(h)/E_method(h/2)=4** algebraically exact.

In the tiny-h regime, double results can break these ratios due to roundoff. That signals we have left the method-error-dominated regime.

### Trapezoidal Integration Error Ratio

Since:

**E_method(n)=1/(6n²)**,

we have:

**E_method(n)/E_method(2n)=4**.

This is an independent oracle without comparing two identical trapezoid implementations.

### Do Not Rely Only on Ratios

A ratio observed accurately at a few points does not prove convergence for all data. Proof still requires mathematical assumptions on smoothness, domain, and method.

## 22. Testing Bisection, Residual, and Guarantee Scope

For bisection, verify each iteration:

1. L≤R.
2. Reference root remains in [L,R] for tests with known roots.
3. Interval length is non-increasing.
4. If midpoint does not coincide with an endpoint, width halves approximately.
5. Upon stopping, midpoint error does not exceed **width/2** when the root was retained.
6. When mid==L or mid==R, the program stops or applies a stagnation strategy.

Never verify bisection by **comparing residual alone**. If f is flat or unstably evaluated, residual gives insufficient information about root error.

### Sign Evaluation Can Be Wrong

If f(mid) is computed with heavy cancellation, comparing against 0 can get the wrong sign. Then the root-enclosing invariant is broken; the width/2 midpoint bound loses its proof validity.

Problems demanding strict root certification may require **interval arithmetic**, exact-arithmetic sign analysis, or specialized standards.

## 23. Automated Experiments to Include

A good test suite includes:

1. **Derivatives:** generate multiple h from 0.001 to 0.5, compare both double difference formulas against 12+6h+h² and 12+h² within suitable tolerances.
2. **Tiny h:** test 10^−8, 10^−12, 10^−16 and observe why error shifts.
3. **Integration:** test multiple n, compare trapezoid against 1/3+1/(6n²).
4. **Bisection:** generate many x²−c equations on intervals containing sqrt(c), verify interval and error bound.
5. **Cancellation:** test multiple [10^16,a,−10^16] tuples, compare naive and Neumaier against exact integer sum a.
6. **Quadratic roots:** test large |b| and tiny c, verify the stable formula avoids returning 0 when the true root is small positive.
7. **Integer roundtrip:** test 2^53−1, 2^53, 2^53+1 in double and BigInteger.
8. **Decimal:** compare semantics of new BigDecimal("0.1") vs. new BigDecimal(0.1).
9. **Scale:** multiply all data by a constant, observe how relative/absolute error behave.
10. **Loop termination:** verify no infinite loops when midpoint stops changing.

Testing only 0.1+0.2 and blaming double for all errors is insufficient. A suite needs **isolated controls for each mechanism**.

## 24. When to Change Method vs. When to Change Precision?

| Observation | Reasonable action |
| --- | --- |
| Error matches O(h) or O(h²) | Consider upgrading formula or shrinking h in safe regime |
| Shrinking h makes result worse | Suspect roundoff/cancellation; change formulation or raise precision |
| Quadratic formula loses small root | More stable algebraic rearrangement, use Vieta |
| Sum of widely varying magnitudes | Try Neumaier, pairwise, appropriate ordering |
| Input is exact decimal | BigDecimal(String) and explicit rounding policy |
| Input is integer beyond double/long | BigInteger; do not route through double |
| Small residual yet wrong x | Check condition number, scale, and root bounds |
| Fails to converge as iterations grow | Revisit method hypotheses, overflow, stagnation, and stability |

**Recommended order:** define problem and model → prove method → analyze error/conditioning → stable implementation → pick numeric type/tolerance → adversarial testing.

Never start by cranking up precision indefinitely when the real cause is a wrong model or non-convergent method.

## 25. Common Mistakes

1. **Blaming floating point for every error** without accounting for method error.
2. **Believing BigDecimal turns h=0.1 forward difference into exact 12**, when the formula itself approximates.
3. **Shrinking h indefinitely**, letting cancellation blow up error.
4. **Assuming central difference is always O(h²)** even when f lacks smoothness.
5. **Failing to distinguish roundoff from measurement data error**, misdiagnosing sources.
6. **Failing to distinguish absolute/relative error**, especially near zero roots.
7. **Using relative error dividing by expected=0**, producing NaN/Infinity.
8. **Comparing two doubles with == to verify approximate solutions**, omitting tolerance.
9. **Hardcoding one EPS for all units and scales**, breaking tests.
10. **Treating small residual as x near root**, ignoring conditioning.
11. **Confusing ULP at 1.0 with ULP of every number**, misjudging resolution.
12. **Confusing unit roundoff 2^−53 with Math.ulp(1.0)=2^−52**.
13. **Storing 2^53+1 in double assuming unit exactness**, losing integer precision.
14. **Believing double addition is associative**, letting reordering change output.
15. **Believing compensated summation is always exact**, ignoring remaining roundoff.
16. **Failing to distinguish Kahan and Neumaier**, misstating properties.
17. **Blaming the final subtraction for all subtraction error**, ignoring operands rounded beforehand.
18. **Solving quadratics via subtracting nearly equal numbers**, losing the small root.
19. **Using a more stable formula without checking q=0/overflow**, leaving edge bugs.
20. **Using BigDecimal(double) when exact original decimals are needed**, keeping prior representation error.
21. **Assuming BigDecimal dividing 1/3 yields a finite exact decimal**, omitting rounding policy.
22. **Increasing bisection iterations when midpoint stops changing**, failing to detect stagnation.
23. **Reporting bisection bounds even when f(mid) got the wrong sign**, violating invariant.
24. **Using (L+R)/2 on huge numbers without checking overflow**.
25. **Assuming O(h^p) gives concrete error numbers**, ignoring function-dependent constants.
26. **Confusing computational cost with accuracy**, as many iterations need not mean accurate.
27. **Ignoring underflow, subnormals, overflow, and NaN**, breaking arithmetic models.
28. **Believing Math.fma makes all arithmetic exact**, when it only aids a multiply-add pattern.
29. **Changing numeric type while keeping an unstable algorithm**, leaving large errors.
30. **Using an oracle with the same unstable double formula**, lacking independent verification.
31. **Not checking smoothness when invoking Taylor**, making baseless error-order claims.
32. **Not checking decimal vs. binary semantics**, asserting wrong equalities.
33. **Confusing ideal method output with machine output**, breaking error decomposition.
34. **Forgetting sign checks in bisection**, corrupting the interval.
35. **Assuming accuracy improves smoothly as precision rises**, ignoring model and conditioning limits.
36. **Testing only small numbers without cancellation tests**, missing real-world failures.

## 26. Exercises and Self-Study Questions

**Exercise 1.** For f(x)=x³ at x=2, find the method error of forward difference.  
**Answer:** 6h+h².

**Exercise 2.** Same function, method error of central difference?  
**Answer:** h².

**Exercise 3.** With h=0.1, why does BigDecimal not turn 12.61 into 12?  
**Answer:** 12.61 is the ideal result of the forward formula with finite h.

**Exercise 4.** With h=10^−16 at x=2, why can double return 0?  
**Answer:** x±h rounds to x, making the numerator 0.

**Exercise 5.** 0.1+0.2 differing from 0.3 in double is which kind of error?  
**Answer:** Binary floating-point representation/rounding.

**Exercise 6.** What is Math.ulp(1.0)?  
**Answer:** 2^−52≈2.220446049250313×10^−16.

**Exercise 7.** Why does 2^53+1 round to 2^53 in double?  
**Answer:** Binary64 cannot represent every integer above 2^53.

**Exercise 8.** Compute the mathematical sum of [10^16,1,−10^16] and naive double result.  
**Answer:** True sum 1, naive can give 0.

**Exercise 9.** Trapezoidal integral n=4 of x² on [0,1] equals what?  
**Answer:** 0.34375, method error 1/96.

**Exercise 10.** After 12 bisections of [1,2] finding sqrt2, midpoint error bound?  
**Answer:** 1/8192≈0.0001220703125.

**Exercise 11.** Residual at x=2 of f(x)=10^−12(x−1) is how much?  
**Answer:** 10^−12, even though x is 1 away from the root.

**Exercise 12.** How do conditioning and numerical stability differ?  
**Answer:** Conditioning belongs to the problem; stability belongs to the algorithm.

**Exercise 13.** More stable way to compute the small quadratic root in the large-b example?  
**Answer:** Compute q=−0.5(b+sign(b)sqrtΔ), then small root c/q.

**Exercise 14.** When use BigInteger instead of double?  
**Answer:** When exact integers beyond double's contiguous integer range are needed, such as 2^53+1.

**Exercise 15.** When use BigDecimal(String)?  
**Answer:** When preserving exact decimal values entered as strings.

**Exercise 16.** A method has error order O(h²) yet double gives large error, why?  
**Answer:** Roundoff/cancellation can dominate at too small an h.

**Exercise 17.** If h is halved to h/2, what is the central-difference method error ratio for x³ at x=2?  
**Answer:** E(h)/E(h/2)=4.

**Exercise 18.** Why does small residual not imply small forward error?  
**Answer:** Missing sensitivity/derivative conditions or root-enclosing interval.

**Exercise 19.** Why not rely on a single double oracle?  
**Answer:** The oracle can share the same roundoff and stability flaws as the tested program.

**Exercise 20.** Describe a QA procedure separating method error and floating-point error.  
**Hint:** Compare true value, ideal method formula, and double computation on the same input.

## 27. Summary and Application Checklist

Before concluding why an approximate result is off:

1. **Write down the target mathematical solution**, or a trustworthy reference.
2. **Check whether the model and data are flawed** before analyzing arithmetic.
3. **Identify what the method approximates**: grid step h, integration panels n, iteration count k.
4. **Analyze method error in ideal real arithmetic**, without lumping it into roundoff.
5. **Check if inputs are accurately represented** in the chosen numeric type.
6. **Inspect ULP, roundoff, cancellation**, and operations prone to losing significant digits.
7. **Vary h in a controlled test**, observing if error drops then climbs back up.
8. **If roots can be near 0**, combine absolute and relative tolerances.
9. **Check conditioning**; small input perturbations can cause huge output changes.
10. **Check if formulas are numerically stable**, reformulating when needed.
11. **If low precision is the bottleneck**, use compensated arithmetic, stable formulas, BigDecimal, or multiprecision libraries.
12. **If method error is the bottleneck**, raise method order, refine h/mesh prudently, or increase iterations per mathematical bounds.
13. **For bisection**, preserve the interval invariant and check stagnation.
14. **For mixed large-and-small sums**, try compensated/pairwise summation.
15. **For widely scaled terms**, avoid subtracting nearly equal values when a more stable expression exists.
16. **Never treat real-arithmetic convergence as sufficient** to guarantee floating-point convergence.
17. **Use independent oracles and adversarial tests** before declaring QA PASS.
18. **Separate machine arithmetic, method arithmetic, and data** in explanations.

**Conclusion:** Method error answers **“How accurate is the approximation formula itself?”**, while floating-point error answers **“How did the computer distort executing that formula?”**. Analyze both — alongside conditioning and data error — to pick the right fix: **changing method/resolution** or **changing formulation/arithmetic precision**.
