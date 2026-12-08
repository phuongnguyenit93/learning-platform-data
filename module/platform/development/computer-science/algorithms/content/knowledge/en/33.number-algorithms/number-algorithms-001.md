# Choosing an Approximate Root, Precision, and Stopping Criteria

> **Topic:** Computer Science Algorithms → **Numerical Algorithms**.  
> **Focus:** How to choose the right root or root branch for a numerical problem, determine the meaning of an approximate root, evaluate **root error** and **equation residual**, control sensitivity (*conditioning*), choose **absolute/relative error**, set reliable stopping conditions, and detect false convergence. Illustrated methods include **bisection**, **safeguarded Newton–Raphson**, **secant**, and **fixed-point iteration**. Includes four standalone **Java 17** programs, stdout examples, independent verification checks, and a set of exercises with solutions.

## 1. Exact Root, Approximate Root, and Practical Objectives

In a single-variable problem, we often need to solve:

`f(x)=0`.

A **mathematically exact root** x* satisfies `f(x*)=0` in real arithmetic. In a computer, we can usually only store a finite value x̂ (*x-hat*) near x*. For example:

`f(x)=x²−2`.

The exact positive root is `x*=√2`, an irrational number that cannot be stored exactly as a `double`. The machine returns an x̂ such as `1.414213562373...`.

However, asking “is x̂ good?” is not specific enough. We must know:

1. **Which root is needed?** Positive, negative, near an initial value, within a given interval, or satisfying physical conditions?
2. **Is accuracy required in the variable x or in the value f(x)?** These are two different objectives.
3. **In what units is the error measured?** Meters, seconds, degrees, ratios, or dimensionless quantities?
4. **Can the error be proven, or only estimated heuristically?**
5. **When must we stop without claiming “converged”?** Iteration limit reached, zero derivative, NaN, stagnation, no valid bracket.

This lesson distinguishes three important outcomes:

- **With an error certificate:** for example, the root lies in a sign-changing interval whose width is already small.
- **Practical stopping criterion met:** for example, Newton has a small step and a small residual, but no absolute exactness certificate yet.
- **Inconclusive:** the algorithm loses progress, exceeds budget, or encounters abnormal numerical data.

### 1.1. Equations and Systems of Equations

For `f:ℝ→ℝ`, a root is a point on the number line. For a system `F(x)=0`, `x∈ℝ^n`, we replace `|f(x)|` with a norm of the residual vector `||F(x)||`; the Jacobian matrix replaces the derivative. Many principles regarding **sensitivity, error, stopping conditions, and safeguards** are similar, but this lesson builds them carefully for **one variable** first.

### 1.2. An Approximate Root Is Not Necessarily an Exact Root Under Rounding

In `double`, even when `f(x̂)` evaluates to **exact 0.0**, that only says the **floating-point** evaluation at x̂ yields 0.0. It is not by itself a proof that `f(x̂)=0` in real arithmetic: rounding errors or numerical cancellation may have occurred.

## 2. Choosing the Right Root When an Equation Has Multiple Roots

Consider:

`f(x)=(x−1)(x−3)`.

The equation has **two real roots**: 1 and 3. A program cannot know which root you want if the specification only says “find a root”.

We can specify:

- Root in the interval `(0,1.5)` ⇒ select root 1.
- Root in the interval `(2.2,4)` ⇒ select root 3.
- Root near a reference value `x_ref=2.8` ⇒ candidate 3 is usually more appropriate, **if the problem's criterion is truly proximity to the reference**.
- Non-negative root, not exceeding power/operating limits, satisfying side conditions.

### 2.1. Sign-Changing Intervals Help Select the Branch

For **continuous** f, if `f(a)·f(b)<0` then by the Intermediate Value Theorem there exists **at least one root** in `(a,b)`.

In code, you should not compute the product of two `double`s just to check opposite signs; the product can underflow/overflow. Instead, compare the **signs** of `f(a),f(b)` after checking finiteness.

For the f above:

- `[0,1.5]`: f(0)=3>0, f(1.5)=-0.75<0 ⇒ there is a root, specifically 1.
- `[2.2,4]`: f(2.2)<0, f(4)=3>0 ⇒ there is a root, specifically 3.
- `[0,4]`: f(0)=3 and f(4)=3, **no sign change** even though it contains **two roots**.

**No sign change does not mean no root.** There may be an even number of roots, an even-multiplicity root, or roots in the middle where the function does not change sign.

### 2.2. When Does an Interval Contain Only One Root?

A sign change guarantees **existence**, not **uniqueness** by itself. If f is continuous and **strictly monotonic** on [a,b], together with a sign change, the root in the interval is **unique**.

For example, f(x)=x²−2 on [1,2] has derivative `f'(x)=2x>0` ⇒ strictly increasing; there is exactly one root in this interval.

If f oscillates, a sign-changing interval may contain multiple roots. Bisection converges to **one** root in the interval, but lacks enough information to label it “root #1” in a desired order if the branch has not been identified.

### 2.3. Root Selection Rules in Applications

When there are multiple roots x1,x2,...:

1. Filter by **domain**: do not take square roots of negative numbers, logs of non-positive numbers, or divide by 0.
2. Filter by problem constraints: non-negative pressure/time, angle within a specified period, root inside operating region.
3. Select branch by bracket, previous root of a continuous model, or declared secondary objective.
4. If two roots are both valid and nearly equal within the current error, **increase precision before ranking**.
5. Do not pick the root with the smallest `|f(x)|` and automatically treat it as the right branch: multiple roots all have f near 0.

### 2.4. Some Traps When Selecting Roots

- `f(x)=x²`: the root 0 has **even multiplicity**, both endpoints -1 and 1 have f=1 ⇒ bisection requiring a sign change will **reject the bracket**, even though the root exists.
- `f(x)=sin(x)`: has infinitely many roots `kπ`; must specify the interval or branch k.
- `f(x)=(x−1)²`: near x=1, the derivative is very small; `|f(x)|` may be small while x still has considerable relative error.
- Newton with two different seeds can converge to two different roots, or oscillate; **the seed is an algorithmic choice**, not a proof of selecting the right branch.

## 3. Three Distinct Quality Concepts

Let the exact root be x*, and the approximate root be x̂.

### 3.1. Absolute Error of the Root (*forward error*)

`e_abs = |x̂−x*|`.

The unit is the same as the unit of x. If x is measured in meters, e_abs is also in meters.

Example: x*=1000, x̂=1000.001 ⇒ absolute error 0.001.

Problem: in practice, x* is unknown; therefore **we cannot directly compute e_abs**. We need an upper bound, estimate, or test oracle.

### 3.2. Relative Error of the Root

For x*≠0:

`e_rel=|x̂−x*|/|x*|`.

Example: x*=1000, x̂=1000.001 ⇒ e_rel=10^-6.

**When x*=0**, the formula above is **undefined**. Do not divide by 0 or substitute an `Infinity` result and call it an accuracy level. When the root may be near 0, use an **absolute threshold** combined with a **scaled relative threshold**.

### 3.3. Residual of the Equation (*residual*)

`r = f(x̂)`; residual magnitude `|r|=|f(x̂)|`.

It measures how well x̂ satisfies **the equation**, not directly the **distance to the root**.

Example: x̂=1.4 for f(x)=x²−2:

`f(1.4)=1.96−2=−0.04`; residual=0.04.

But the same residual of 0.04 in another equation may correspond to a much larger or much smaller x error, depending on **the slope of the function**.

### 3.4. Backward Error

One interpretation: x̂ is the exact root of a **perturbed problem** by how much? For `f(x)=0`, we can view x̂ as the exact root of `f(x)+δ=0` with `δ=−f(x̂)`. Then |δ| equals the residual.

This is useful because the residual is easy to compute, but how the problem is perturbed and the unit/norm of δ must be defined; **small backward error does not mean small root error** when the problem is ill-conditioned.

## 4. Sensitivity and Why Small Residual Is Not Enough

Suppose f is differentiable and has a root x*, with `f'(x*)≠0`. Linearizing:

`f(x̂)≈f'(x*)·(x̂−x*)`.

Hence, when x̂ is sufficiently close:

`|x̂−x*|≈|f(x̂)|/|f'(x*)|`.

If the derivative is very small, the same residual corresponds to a **large root error**.

### 4.1. “Flat” Function Example

Consider:

`f_flat(x)=10^-12·(x−1000)`.

Exact root x*=1000. Choose x̂=0:

`|f_flat(0)|=10^-9`.

If the stopping criterion is only `|f(x)|≤10^-8`, the algorithm will report “satisfied” immediately at 0 — whereas:

`|x̂−x*|=1000`.

**Very small residual yet the root is completely wrong against the x error requirement.** Reason: `f'(x)=10^-12`.

### 4.2. “Steep” Function Example

Consider:

`f_steep(x)=10^12·(x−1)`.

Root x*=1. At `x̂≈1+10^-9`, the root error is about 10^-9, yet the residual is about 10^3. If we only require residual<10^-8, the algorithm may run unnecessarily because f is multiplied by a very large factor.

### 4.3. Error Bound from the Derivative (*a posteriori bound*)

Suppose f is continuous on [a,b], differentiable in the interior, **has a root x*** and we know:

`|f'(x)|≥m>0`

for all x on the segment connecting x̂ and x*. By the Mean Value Theorem:

`|f(x̂)−f(x*)| = |f'(ξ)|·|x̂−x*|`

for some ξ between x̂ and x*. Since f(x*)=0:

`|x̂−x*|≤|f(x̂)|/m`.

This is a **conditional upper bound**, stronger than a heuristic when m is proven, such as when f is monotonic and its derivative is bounded below.

For f(x)=x²−2 on [1,2]:

`f'(x)=2x≥2`.

So, if x̂ and the positive root both lie in [1,2]:

`|x̂−√2|≤|x̂²−2|/2`.

Conversely, with the flat function m=10^-12, a residual of 10^-9 only gives a bound of 1000, completely insufficient.

### 4.4. Multiple Roots and Ill-Conditioning

For `f(x)=(x−1)²`, the root is x*=1 but `f'(1)=0`.

At x̂=1.001:

`|f(x̂)|≈10^-6` while `|x̂−1|=10^-3`.

The residual is smaller than the root error by **three orders of magnitude**. A bound m>0 cannot be applied on an interval containing the root because the derivative is 0 at 1.

### 4.5. Function Evaluation Can Also Have Error

If `f(x)` is computed using double, the computed value `f̂(x)` differs from the mathematical f(x) due to rounding. A rigorous error bound must account for **function evaluation error**. For example, subtracting two nearly equal numbers causes loss of significant digits (*catastrophic cancellation*). Do not call a mathematical inequality an **absolute machine certificate** without verifying the correctness of signs and the evaluation of f.

## 5. Absolute, Relative, and Mixed Precision

A common criterion for the x step is:

`|x_new−x_old|≤aTol + rTol·scaleX`,

where:

- `aTol` is the **absolute threshold**, with the same units as x.
- `rTol` is the **relative threshold**, dimensionless.
- `scaleX` represents an appropriate scale, such as `max(xScale,|x_new|)` with `xScale>0` specified by the problem.

### 5.1. Why Not Use Relative Only?

If the root is near 0, `rTol·|x|` can be too small, or even 0, making the stopping condition absurd. Conversely, using `max(1,|x|)` is a **scaling convention** easy to implement for dimensionless problems, not always suitable for quantities with units and magnitude around 10^-12.

### 5.2. Why Not Use Absolute Only?

If the root is around 10^12, aTol=10^-8 may be much smaller than double resolution at that scale. If the root is around 10^-12, aTol=10^-8 is too loose.

Choose tolerances based on **application purpose**, not just on the number of decimal digits you want to print.

### 5.3. How to Choose fTol

`fTol` should be based on the units of **f**, data magnitude, and model error. A condition like:

`|f(x)|≤fTol_abs + fTol_rel·scaleF`

requires `scaleF` to have physical/algorithmic meaning.

If the entire equation f is multiplied by 10^12, the solution set **does not change** but the residual changes by a factor of 10^12. Therefore using the same absolute fTol for every function can lead to meaningless conclusions.

### 5.4. Printed Digits Are Not Error

Printing `1.414213562373` with 12 digits after the decimal point **does not prove** the root is accurate to 12 digits; the important information is the **error bound** or verification criterion used. Conversely, a root that has achieved 10^-13 error might be displayed with fewer digits due to `%.3f` formatting.

## 6. Bisection: A Bracketing Method

Suppose f is continuous on [a,b] and `f(a),f(b)` have opposite signs. By the Intermediate Value Theorem, there exists **at least one root** in the interval.

Each iteration:

1. Compute midpoint `m=a+(b−a)/2`.
2. If f(m) evaluates to 0, may return `ZERO_RESIDUAL` according to floating-point evaluation.
3. If the sign of f(m) matches f(a), set `a=m`; otherwise set `b=m`.
4. The new interval still has a sign change, so it continues to contain at least one root.
5. If the interval is narrow enough, return the midpoint along with a **width-based error bound**.

### 6.1. Interval Error Bound

With a root x* inside [a,b], midpoint m=(a+b)/2:

`|m−x*|≤(b−a)/2`.

This is the strength of bisection: **no need to know the derivative or how small the residual is** to have an error bound on x, provided the bracket assumptions are preserved.

When [a,b] contains multiple roots, the inequality guarantees the midpoint is close to **some root in the bracket**, without by itself identifying a pre-numbered root.

### 6.2. Expected Step Count

Bracket length after k halvings:

`L_k=(b0−a0)/2^k`

in real arithmetic.

To guarantee midpoint error bound `≤ε`, we need:

`L_k/2≤ε`

⇒ `k≥ceil(log2((b0−a0)/(2ε)))`, if the inner expression >1. This is a mathematical estimate; double may **stop making progress** before that k because no representable value lies between the two endpoints.

### 6.3. Do Not Unconditionally Compute Midpoint via `(a+b)/2`

If a and b are both positive and very large, the sum a+b can overflow to Infinity even though each endpoint is finite.

For a bracket with finite b−a, we usually use:

`a + (b−a)/2`.

If b−a can overflow (e.g., a≈−1e308, b≈1e308), a more safely designed midpoint formula is needed and precision limits must be considered. The demo code below **rejects brackets of non-finite width** for a clear input contract.

### 6.4. `mid==a` or `mid==b`

When the two endpoints are very close, there may be no double value between them. Then the midpoint rounds to one endpoint, and the loop fails to advance. Must return **STAGNATED** status (or a certificate based on the known interval if sufficient), not loop forever.

### 6.5. Even-Multiplicity Roots

For f(x)=(x−1)² on [0,2], f(0)=1 and f(2)=1, there are no opposite signs. **Standard bisection will reject this bracket**, even though x=1 is a root.

Even-multiplicity roots can be found by derivative analysis, minimizing |f|, or other algorithms; however, a minimizer of |f| might merely be a positive local minimum that is **not a true root**, so verification is still required.

## 7. Java 17 — Bisection with Bracket-Width Certification

The following standalone program demonstrates three distinct statuses:

- `BRACKET_CERTIFIED`: the bracket still changes sign, and half-width is smaller than threshold xTol.
- `ZERO_RESIDUAL`: f at the evaluated point equals 0.0; this is **not a real-arithmetic certificate** if f is evaluated in double.
- `STAGNATED`/`MAX_ITERATIONS`: desired bound not reached within budget; does not report false convergence.

All inputs must be finite, a<b, finite b−a, valid tolerances. Do not infer “no root exists” from a sign-change failure.

Save as **BracketBisectionDemo.java**:

```java
import java.util.Locale;
import java.util.function.DoubleUnaryOperator;

public class BracketBisectionDemo {
    enum Status {
        BRACKET_CERTIFIED, ZERO_RESIDUAL, STAGNATED, MAX_ITERATIONS
    }

    record Result(Status status, double x, double lo, double hi,
                  double residual, int iterations) {
        double halfWidth() {
            return (hi - lo) / 2.0;
        }
    }

    static Result solve(DoubleUnaryOperator f, double a, double b,
                        double absTol, double relTol, int maxIter) {
        if (!Double.isFinite(a) || !Double.isFinite(b)
                || !(a < b) || !Double.isFinite(b - a)
                || !Double.isFinite(absTol) || absTol <= 0
                || !Double.isFinite(relTol) || relTol < 0
                || maxIter <= 0) {
            throw new IllegalArgumentException("Invalid parameters");
        }

        double fa = f.applyAsDouble(a);
        double fb = f.applyAsDouble(b);
        if (!Double.isFinite(fa) || !Double.isFinite(fb)) {
            throw new IllegalArgumentException("Nonfinite endpoint value");
        }
        if (fa == 0.0) {
            return new Result(Status.ZERO_RESIDUAL, a, a, a, 0.0, 0);
        }
        if (fb == 0.0) {
            return new Result(Status.ZERO_RESIDUAL, b, b, b, 0.0, 0);
        }
        if ((fa > 0) == (fb > 0)) {
            throw new IllegalArgumentException("No sign-change bracket");
        }

        for (int i = 1; i <= maxIter; i++) {
            double m = a + (b - a) / 2.0;
            if (m == a || m == b) {
                return new Result(Status.STAGNATED, m, a, b,
                                  Math.abs(f.applyAsDouble(m)), i);
            }

            double fm = f.applyAsDouble(m);
            if (!Double.isFinite(fm)) {
                throw new IllegalArgumentException("Nonfinite f(mid)");
            }
            if (fm == 0.0) {
                return new Result(Status.ZERO_RESIDUAL, m, m, m, 0, i);
            }

            if ((fa > 0) == (fm > 0)) {
                a = m;
                fa = fm;
            } else {
                b = m;
                fb = fm;
            }

            double half = (b - a) / 2.0;
            double xTol = absTol + relTol
                    * Math.max(Math.abs(a), Math.abs(b));
            if (half <= xTol) {
                double estimate = a + (b - a) / 2.0;
                double residual = Math.abs(f.applyAsDouble(estimate));
                return new Result(Status.BRACKET_CERTIFIED, estimate,
                                  a, b, residual, i);
            }
        }

        double estimate = a + (b - a) / 2.0;
        return new Result(Status.MAX_ITERATIONS, estimate, a, b,
                Math.abs(f.applyAsDouble(estimate)), maxIter);
    }

    public static void main(String[] args) {
        DoubleUnaryOperator squareRootTwo = x -> x * x - 2.0;
        Result root = solve(squareRootTwo, 1.0, 2.0,
                            1e-13, 0.0, 200);

        System.out.printf(Locale.ROOT,
                "sqrt2 x=%.12f%n", root.x());
        System.out.println("sqrt2 status=" + root.status());
        System.out.println("sqrt2 iterations=" + root.iterations());
        System.out.println("sqrt2 halfWidth <= 1e-13: "
                + (root.halfWidth() <= 1e-13));
        System.out.println("sqrt2 residual <= 1e-11: "
                + (root.residual() <= 1e-11));

        DoubleUnaryOperator twoRoots =
                x -> (x - 1.0) * (x - 3.0);
        Result left = solve(twoRoots, 0.0, 1.5,
                            1e-12, 0.0, 200);
        Result right = solve(twoRoots, 2.2, 4.0,
                             1e-12, 0.0, 200);
        System.out.printf(Locale.ROOT,
                "left root=%.8f%n", left.x());
        System.out.printf(Locale.ROOT,
                "right root=%.8f%n", right.x());

        boolean rejected = false;
        try {
            solve(twoRoots, 0.0, 4.0, 1e-12, 0.0, 200);
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        System.out.println("[0,4] no sign bracket: " + rejected);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 BracketBisectionDemo.java
java BracketBisectionDemo
```

Expected stdout:

```text
sqrt2 x=1.414213562373
sqrt2 status=BRACKET_CERTIFIED
sqrt2 iterations=43
sqrt2 halfWidth <= 1e-13: true
sqrt2 residual <= 1e-11: true
left root=1.00000000
right root=3.00000000
[0,4] no sign bracket: true
```

### 7.1. Do Not Overinterpret `BRACKET_CERTIFIED` Beyond Its Assumptions

The width gives a **mathematical error bound** if f is continuous, the bracket has accurate signs, and updates keep the root inside. When running in double, sign evaluation must be reliable; an f overly sensitive to rounding can invalidate absolute certification. For a strict machine certificate, **interval arithmetic with directed rounding** or appropriate robust evaluation is required.

### 7.2. Why Does Sign Change Not Guarantee Uniqueness?

The same bracket can contain three roots. Bisection will still find **one root**, but does not guarantee it is the desired root by ordinal index if the problem has not specified it. Monotonicity checks or root-interval separation must be added.

### 7.3. Why Are Both residual and halfWidth Printed?

Residual checks the equation; halfWidth checks **uncertainty in x** from the bracket. They do not measure the same thing. In the output above, the strong conclusion about x comes from the **bracket**, not just from the residual.

## 8. Newton–Raphson: Fast Convergence, Yet Can Pick the Wrong Branch

Newton applies a linear expansion at x_k:

`f(x)≈f(x_k)+f'(x_k)(x−x_k)`.

Setting the tangent line to 0:

`x(k+1)=x_k−f(x_k)/f'(x_k)`.

If f is smooth, the root is simple (`f'(x*)≠0`), and the seed is close enough to x*, Newton usually has **quadratic convergence**:

`|e(k+1)|≈C·|e(k)|²`.

This is very fast once inside the basin of convergence, but **not** guaranteed for every seed.

### 8.1. Square Root of Two Example

Given `f(x)=x²−2`, `f'(x)=2x`:

`x(k+1)=x_k−(x_k²−2)/(2x_k)`

`= (x_k+2/x_k)/2`.

Starting at x0=1:

- x1=1.5.
- x2=1.4166666666666667.
- x3≈1.4142156862745099.
- x4≈1.4142135623746899.
- x5≈1.4142135623730951.

The correct digits grow very rapidly.

### 8.2. When the Derivative Is 0 or Too Small

If `f'(x_k)=0`, Newton division cannot be used. If the derivative is very small, the step can be **huge**, exiting the domain or jumping away from the desired root branch.

We can:

- Use a bracket to keep the root inside the allowed domain.
- If the Newton step goes outside the bracket or is non-finite, replace it with the **midpoint**.
- Stop with an error/stagnation status if no new double value can be produced.
- Do not rely on a unit-invariant `|f'|<EPS` threshold for all problems.

### 8.3. Oscillating Newton Example

With `f(x)=x³−2x+2`, `f'(x)=3x²−2`:

- x0=0 ⇒ x1=1.
- x1=1 ⇒ x2=0.

Newton **cycles 0↔1** instead of moving toward the negative real root. A stopping condition that only counts iterations or only looks at x changing will not solve this fundamental issue; progress evaluation and/or maintaining a valid bracket is needed.

### 8.4. Multiple Roots

For `f(x)=(x−1)²`, Newton from x≠1 gives:

`x_new = x−(x−1)²/[2(x−1)] = (x+1)/2`.

The error decreases by **half per iteration**, only linear convergence instead of quadratic. Since `f'(1)=0`, the quadratic guarantee for simple roots does not apply.

## 9. Combining Newton with a Bracket and Stopping Criteria

A practical approach is **safeguarded Newton**:

1. Have a bracket [a,b] with opposite endpoint signs.
2. Choose x in the bracket; evaluate f(x).
3. Update a bracket endpoint using the sign of f(x), keeping the bracket enclosing a root.
4. Generate Newton step `x−f(x)/f'(x)`.
5. If derivative is 0, candidate is non-finite, or candidate is outside the bracket, fall back to midpoint.
6. Evaluate stopping criteria for x **and** f, or the bracket bound.
7. Include maxIter and a status label when no progress is made.

### 9.1. Do Not Confuse the Two Types of Convergence

- `BRACKET_CERTIFIED`: based on a sufficiently narrow bracket, giving an error bound on x under accurate-sign assumptions.
- `HEURISTIC_CONVERGED`: small step **and** small residual; useful, but not by itself an x error certificate.
- `ZERO_RESIDUAL`: f evaluates to 0.0 in double; not by itself a proof of an exact root in real arithmetic.
- `STAGNATED`: update cannot change the double number or the step no longer stays inside the bracket.
- `MAX_ITERATIONS`: budget exhausted.

### 9.2. Why Check Both Step and Residual?

If checking residual only, a flat function for example may stop at an x that is very far off.

If checking step only, the algorithm may stop because:

- derivative too small leading to mishandling,
- step rounded to 0,
- repeated clamping/truncating of steps,
- small oscillation around a non-root point.

Using **both conditions** avoids many common failures, though it still does not replace an error bound or conditioning analysis.

### 9.3. Rule for Choosing xTol

The demo uses:

`xTol = 10^-12 + 10^-12·max(1,|x|)`.

This is an **illustrative choice for dimensionless x**, not a universal standard. If x has units and a different scale, aTol/rTol/scaleX must be designed for the problem.

## 10. Java 17 — Safeguarded Newton, Fallback, and Stopping Checks

The program below solves for the positive square root of two on [0,2], **choosing x0=0** which makes f'(0)=0 and forces **one bisection fallback**. Thereafter Newton converges rapidly; the final status is **HEURISTIC_CONVERGED**, not mislabeled as an absolute mathematical certification.

Save as **SafeguardedNewtonDemo.java**:

```java
import java.util.Locale;
import java.util.function.DoubleUnaryOperator;

public class SafeguardedNewtonDemo {
    enum Status {
        HEURISTIC_CONVERGED, BRACKET_CERTIFIED, ZERO_RESIDUAL,
        STAGNATED, MAX_ITERATIONS
    }
    record Result(Status status, double x, double residual,
                  int iterations, int fallbacks) {}

    static Result solve(DoubleUnaryOperator f,
                        DoubleUnaryOperator derivative,
                        double a, double b, double x,
                        double absXTol, double relXTol, double fTol,
                        int maxIter) {
        if (!Double.isFinite(a) || !Double.isFinite(b)
                || !(a < b) || !Double.isFinite(b - a)
                || !Double.isFinite(x) || x < a || x > b
                || !Double.isFinite(absXTol) || absXTol <= 0
                || !Double.isFinite(relXTol) || relXTol < 0
                || !Double.isFinite(fTol) || fTol < 0
                || maxIter <= 0) {
            throw new IllegalArgumentException("Invalid parameters");
        }

        double fa = f.applyAsDouble(a);
        double fb = f.applyAsDouble(b);
        if (!Double.isFinite(fa) || !Double.isFinite(fb)
                || (fa != 0.0 && fb != 0.0
                    && ((fa > 0) == (fb > 0)))) {
            throw new IllegalArgumentException("No valid bracket");
        }

        int fallbacks = 0;
        for (int i = 1; i <= maxIter; i++) {
            double fx = f.applyAsDouble(x);
            if (!Double.isFinite(fx)) {
                throw new IllegalArgumentException("Nonfinite f(x)");
            }
            if (fx == 0.0) {
                return new Result(Status.ZERO_RESIDUAL, x, 0.0,
                                  i, fallbacks);
            }

            if ((fx > 0) == (fa > 0)) {
                a = x;
                fa = fx;
            } else {
                b = x;
                fb = fx;
            }

            double df = derivative.applyAsDouble(x);
            double candidate = Double.NaN;
            if (Double.isFinite(df) && df != 0.0) {
                candidate = x - fx / df;
            }
            if (!Double.isFinite(candidate)
                    || candidate <= a || candidate >= b
                    || candidate == x) {
                candidate = a + (b - a) / 2.0;
                fallbacks++;
            }
            if (candidate == x || candidate == a || candidate == b) {
                return new Result(Status.STAGNATED, x, Math.abs(fx),
                                  i, fallbacks);
            }

            double step = Math.abs(candidate - x);
            x = candidate;
            double newFx = f.applyAsDouble(x);
            if (!Double.isFinite(newFx)) {
                throw new IllegalArgumentException("Nonfinite f(new x)");
            }

            double xTol = absXTol
                    + relXTol * Math.max(1.0, Math.abs(x));
            if (Math.abs(newFx) <= fTol && step <= xTol) {
                return new Result(Status.HEURISTIC_CONVERGED, x,
                        Math.abs(newFx), i, fallbacks);
            }
            if ((b - a) / 2.0 <= xTol) {
                double mid = a + (b - a) / 2.0;
                return new Result(Status.BRACKET_CERTIFIED, mid,
                        Math.abs(f.applyAsDouble(mid)), i, fallbacks);
            }
        }
        return new Result(Status.MAX_ITERATIONS, x,
                Math.abs(f.applyAsDouble(x)), maxIter, fallbacks);
    }

    public static void main(String[] args) {
        DoubleUnaryOperator f = x -> x * x - 2.0;
        DoubleUnaryOperator df = x -> 2.0 * x;

        Result r = solve(f, df, 0.0, 2.0, 0.0,
                         1e-12, 1e-12, 1e-12, 100);
        System.out.printf(Locale.ROOT,
                "safeguarded root=%.12f%n", r.x());
        System.out.println("status=" + r.status());
        System.out.println("iterations=" + r.iterations());
        System.out.println("fallbacks=" + r.fallbacks());
        System.out.println("residual <= 1e-12: "
                + (r.residual() <= 1e-12));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 SafeguardedNewtonDemo.java
java SafeguardedNewtonDemo
```

Expected stdout:

```text
safeguarded root=1.414213562373
status=HEURISTIC_CONVERGED
iterations=6
fallbacks=1
residual <= 1e-12: true
```

### 10.1. Why Does the Fallback Work?

Initially x0=0 so `df=0`; division is forbidden. The midpoint of [0,2] is 1, so one safe step puts x into a region with nonzero derivative. Subsequent Newton steps approach √2.

### 10.2. Limitations of the Demo

The `HEURISTIC_CONVERGED` case is a practical criterion: small step and small residual. To assert a tight error bound on x, additional proof from bracket/derivative or interval arithmetic is needed. If one f evaluation gets rounded to the wrong sign, the bracket may no longer retain an intact mathematical proof.

A production solver should also:

- Track monotonic progress or **guarded bracket** carefully.
- Check endpoints f(a)=0 or f(b)=0 right at the start (the demo uses data where endpoints are not roots).
- Enforce time limits and function evaluation budgets to avoid overly expensive f evaluations.
- Store the bracket/error estimate when returning results rather than only x.
- Use scaled derivative criteria instead of arbitrary absolute thresholds.

## 11. Secant, Regula Falsi, and Brent–Dekker

It is not always possible to compute f'(x). In that case, **secant** uses two consecutive points:

`x(k+1)=x_k − f(x_k)·(x_k−x(k−1)) / [f(x_k)−f(x(k−1))]`.

It approximates the derivative by the slope of the secant line.

### 11.1. Pros and Cons of Secant

- Does not require analytical derivative computation.
- On simple roots with good seeds, can achieve **superlinear convergence**, order around φ=(1+√5)/2≈1.618.
- No automatic guarantee of keeping the root inside a bracket.
- If `f(x_k)≈f(x(k−1))`, a small denominator can produce huge or infinite steps.
- Can oscillate, divide by 0, or enter out-of-domain regions.

Must check denominator, candidate finiteness, x step, and residual; set a budget.

### 11.2. Regula Falsi and Sign Preservation

**False position / regula falsi** uses the x-intercept of the secant line, but always updates one endpoint of the bracket by sign to preserve root existence.

In return, one endpoint can **remain stuck for a very long time**, causing bracket width to shrink slowly even when the residual at the new point looks good. Illinois/Pegasus variants mitigate this phenomenon.

### 11.3. Brent–Dekker

A widely used practical method is **Brent–Dekker**, combining safe bisection with interpolation steps (secant or inverse quadratic interpolation) when appropriate. The goal is to leverage fast convergence while protecting the bracket.

Do not confuse Brent–Dekker 1D root-finding with **Brent's cycle detection** in Pollard's rho: the two algorithms have different purposes.

### 11.4. Method Selection

| Problem condition | Reasonable method |
|---|---|
| Known sign-changing bracket, clear x error bound needed | Bisection / Brent–Dekker |
| Derivative available, seed near simple root, want speed | Newton |
| Bracket and derivative available, must guard against bad steps | Safeguarded Newton |
| No derivative, two suitable seeds | Guarded Secant |
| Contraction mapping on an invariant interval | Fixed-point iteration with error bound |
| Even-multiplicity root without sign change | Do not blindly apply standard bisection |
| Multiple roots requiring the right branch | Isolate root/bracket per application conditions first |

## 12. Fixed-Point Iteration

Rewrite the equation as:

`x=g(x)`.

Starting from x0, generate:

`x(k+1)=g(x_k)`.

One form to solve `x²=2` for x>0:

`g(x)=(x+2/x)/2`.

This is also the Newton update for √2.

### 12.1. Contraction and Uniqueness Conditions

Suppose g maps the closed interval I=[a,b] into itself, and there exists `0≤q<1` such that:

`|g(x)−g(y)|≤q·|x−y|`

for all x,y∈I. Then by the Banach Fixed-Point Theorem:

- There is a **unique** fixed point x* in I.
- Iteration from any x0∈I converges to x*.
- The error can be bounded by the distance between consecutive iterates.

The condition `g(I)⊆I` is crucial. You cannot simply observe `|g'(x*)|<1` right at the root and conclude all seeds in ℝ converge.

### 12.2. A Posteriori Bound from Step

In real arithmetic and under contraction assumption q:

`|x*−x_n| ≤ [q/(1−q)]·|x_n−x(n−1)|`.

This is a **root** error bound derived from the iteration step, **but only because a proven contraction assumption exists**, not because every small step is good.

We can stop when:

`q/(1−q)·|x_n−x(n−1)| ≤ xTol`.

### 12.3. Example Proof for q=1/2

With:

`g(x)=(x+2/x)/2`, I=[1,2],

we have:

`g'(x)=1/2−1/x²`.

For x∈[1,2], `g'(x)` lies in [-1/2,1/4], so:

`|g'(x)|≤1/2`.

Also `g(I)⊆[√2,1.5]⊂[1,2]`. Thus g is a contraction with q=1/2, having a unique root in I.

The a posteriori bound simplifies to:

`|x*−x_n|≤|x_n−x(n−1)|`.

### 12.4. Special Note for double

The upper bound is a theorem in **real arithmetic**. In double, it can happen that:

`next == current`

simply due to **rounding**, even though the mathematical error has not been proven 0. Do not evaluate the bound to 0 and call it an absolute certificate. On stagnation, return a distinct status or use interval/higher-precision evaluation.

## 13. Java 17 — Fixed Point with Bound and Stagnation Detection

In the example, with threshold `2e-12`, the theoretical step bound is already small after 5 iterations; with a very tight threshold `1e-14`, double stops changing at iteration 6 and the program returns **STAGNATED**, rather than printing a bound of 0 as if an exact root were proven.

Save as **FixedPointErrorEstimateDemo.java**:

```java
import java.util.Locale;
import java.util.function.DoubleUnaryOperator;

public class FixedPointErrorEstimateDemo {
    enum Status { BOUND_ESTIMATE, STAGNATED, ESCAPED, MAX_ITERATIONS }

    record Result(Status status, double x, double estimatedBound,
                  int iterations) {}

    static Result solve(DoubleUnaryOperator g,
                        double initial, double lo, double hi,
                        double q, double tolerance, int maxIter) {
        if (!(lo < hi) || initial < lo || initial > hi
                || q < 0.0 || q >= 1.0
                || !Double.isFinite(q)
                || tolerance <= 0.0 || !Double.isFinite(tolerance)
                || maxIter <= 0) {
            throw new IllegalArgumentException("Invalid inputs");
        }

        double x = initial;
        double lastBound = Double.POSITIVE_INFINITY;
        for (int i = 1; i <= maxIter; i++) {
            double next = g.applyAsDouble(x);
            if (!Double.isFinite(next) || next < lo || next > hi) {
                return new Result(Status.ESCAPED, x, lastBound, i);
            }
            if (next == x) {
                // Do not claim zero error solely due to double stagnation.
                return new Result(Status.STAGNATED, x, lastBound, i);
            }

            double step = Math.abs(next - x);
            double bound = q / (1.0 - q) * step;
            x = next;
            lastBound = bound;
            if (bound <= tolerance) {
                return new Result(Status.BOUND_ESTIMATE, x, bound, i);
            }
        }

        return new Result(Status.MAX_ITERATIONS, x,
                          lastBound, maxIter);
    }

    public static void main(String[] args) {
        DoubleUnaryOperator g = x -> (x + 2.0 / x) / 2.0;

        Result ok = solve(g, 1.0, 1.0, 2.0,
                          0.5, 2e-12, 100);
        System.out.printf(Locale.ROOT,
                "fixed point=%.12f%n", ok.x());
        System.out.printf(Locale.ROOT,
                "estimated bound=%.3e%n", ok.estimatedBound());
        System.out.println("iterations=" + ok.iterations());
        System.out.println("status=" + ok.status());

        Result strict = solve(g, 1.0, 1.0, 2.0,
                              0.5, 1e-14, 100);
        System.out.println("strict status=" + strict.status());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 FixedPointErrorEstimateDemo.java
java FixedPointErrorEstimateDemo
```

Expected stdout:

```text
fixed point=1.414213562373
estimated bound=1.595e-12
iterations=5
status=BOUND_ESTIMATE
strict status=STAGNATED
```

### 13.1. Is `BOUND_ESTIMATE` an Absolute Machine-Arithmetic Certificate?

No. The bound formula is a mathematical result **when g and iterations are exact**. With double, this is an **estimate based on contraction theory**, subject to rounding; if true certification is required, g evaluation errors must also be bounded using interval or certified arithmetic methods.

### 13.2. Common Error: Choosing Non-Contractive g

The same equation can be rearranged into many forms x=g(x). One form g with |g'|<1 near the root will be stable, whereas another form with |g'|>1 causes iteration to diverge. Therefore **choosing the iteration function** is a design decision; you cannot pick an arbitrary algebraic rearrangement and assume convergence.

### 13.3. When Is a Step-Based Bound Meaningful?

Only when all prerequisites hold: invariant interval I, Lipschitz q<1, and iterates remain in I. If q is unknown, checking only small steps is a **heuristic**, risking false convergence.

## 14. Floating-Point Numbers, Machine Epsilon, and ULP

Java `double` uses IEEE 754 binary64: roughly 15–17 significant decimal digits depending on context. Double numbers are not uniformly spaced along the real line; the spacing between representable numbers near x is called **ULP** (*unit in the last place*).

At x=1:

`Math.ulp(1.0)=2.220446049250313e−16`.

A step of `1e−20` is too small compared to this ULP:

`1.0 + 1e−20 == 1.0` ⇒ true.

This is **stagnation due to rounding**, not zero root error.

### 14.1. Why Do “Correct” Digits Not Increase Forever?

Double precision is finite. When x is near an unrepresentable root like √2, several final updates yield the exact same x because the new mathematical value lies between two adjacent doubles.

If the stopping criterion is tighter than the ULP at the root's scale, the solver may fail to satisfy it despite being very close to the root.

### 14.2. `Double.MIN_VALUE` Differs from Machine Epsilon

`Double.MIN_VALUE` is the **smallest positive subnormal** double, not the typical relative rounding error near x≈1.

To understand the spacing of two doubles near x, use `Math.ulp(x)` or `Math.nextUp(x)` when needed. Do not use `Double.MIN_VALUE` as a general tolerance because it is far too small for most computations.

### 14.3. Overflow, Underflow, NaN

A solver must check:

- `Double.isFinite(x)`, `Double.isFinite(fx)` and derivative where applicable.
- A Newton step can become `Infinity` when dividing by a very small number.
- Values of f can overflow or underflow leading to meaningless residuals.
- `NaN` comparisons `<`, `>`, `==` behave in ways that can silently skip branches, so validate beforehand.

### 14.4. Stagnation Differs from Convergence

If `x_new==x_old`, one of several possibilities holds:

- Reached the best representable double near the root.
- Step too small due to rounding.
- Incorrect function/derivative computation.
- Algorithm stuck at a **non-root** point.

Must inspect residual, bracket, precision limits, and status category, not just an equality check.

## 15. Java 17 — Small Residual Yet Wrong Root, and Stagnation

The following program intentionally uses two equations with the same linear root form but vastly different scaling factors. It proves one should not use **only an absolute fTol** to determine root accuracy.

Save as **ResidualConditioningDemo.java**:

```java
import java.util.Locale;

public class ResidualConditioningDemo {
    public static void main(String[] args) {
        // Exact root of f_flat(x)=0 is x*=1000.
        double flatApprox = 0.0;
        double flatResidual = Math.abs(1e-12
                * (flatApprox - 1000.0));
        double flatError = Math.abs(flatApprox - 1000.0);

        System.out.printf(Locale.ROOT,
                "flat residual=%.3e, true error=%.1f%n",
                flatResidual, flatError);
        System.out.println("flat residual <= 1e-8: "
                + (flatResidual <= 1e-8));
        System.out.println("flat error <= 1e-8: "
                + (flatError <= 1e-8));

        // Exact root of f_steep(x)=0 is x*=1.
        double steepApprox = 1.0 + 1e-9;
        double steepResidual = Math.abs(1e12
                * (steepApprox - 1.0));
        double steepError = Math.abs(steepApprox - 1.0);
        System.out.printf(Locale.ROOT,
                "steep residual=%.3e, true error=%.3e%n",
                steepResidual, steepError);

        System.out.printf(Locale.ROOT,
                "ulp(1.0)=%.3e%n", Math.ulp(1.0));
        System.out.println("1.0+1e-20==1.0: "
                + ((1.0 + 1e-20) == 1.0));

        double left = Math.pow(-1.0 - 1.0, 2);
        double right = Math.pow(3.0 - 1.0, 2);
        System.out.println("even root, same endpoint sign: "
                + (left > 0 && right > 0));

        double exactZeroRoot = 0.0;
        System.out.println("relative error at zero defined: "
                + (exactZeroRoot != 0.0));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ResidualConditioningDemo.java
java ResidualConditioningDemo
```

Expected stdout:

```text
flat residual=1.000e-09, true error=1000.0
flat residual <= 1e-8: true
flat error <= 1e-8: false
steep residual=1.000e+03, true error=1.000e-09
ulp(1.0)=2.220e-16
1.0+1e-20==1.0: true
even root, same endpoint sign: true
relative error at zero defined: false
```

**Significance:** A small residual can accompany a large root error; a large residual can accompany a small root error; no sign change in a bracket does not prove no root exists; and double numbers have finite step resolution.

## 16. Convergence Models and Rates of Convergence

Let `e_k=|x_k−x*|`.

### 16.1. Linear Convergence

If near the root:

`e(k+1)≈C·e_k`, with 0<C<1,

then the error decreases by a constant factor, e.g., halved each iteration. Bisection halves **bracket length** exactly in real arithmetic; Newton near a multiple root is typically only linear.

### 16.2. Superlinear and Quadratic Convergence

- **Secant** on a simple root under smoothness and close seed: order approximately 1.618.
- **Newton** on a simple root, sufficiently smooth, close seed: quadratic, `e(k+1)≈C e_k²`.

Do not compare raw iteration counts while forgetting the evaluation cost of f, f', and large numerical operations. One Newton step can be more expensive than bisection, and a method fast on one example may not be robust on other data.

### 16.3. Small Steps Do Not Prove Proper Convergence

If x_k is near a point where the derivative is small, a method can produce small steps while the residual fails to meet a proper threshold, or f is scaled so the residual misleads. Even **convergence of a sequence** to a limit does not guarantee that limit is a root of the equation.

### 16.4. Choose Algorithms by Guarantees Rather Than Speed Alone

If **interval evidence** is prioritized, use a bracketing method. If speed is prioritized with a derivative and good seed, use safeguarded Newton. If a contraction mapping is known, an error bound can be derived from the step. Without any guarantee, results must be clearly reported as **estimates/heuristics**.

## 17. Designing Status-Based Stopping Criteria

A good solver API should not return just `double x`. It should return a structure:

`Result { x, status, iterations, residual, step, bracket?, errorEstimate?, evaluations }`.

Example statuses:

| Status | When used? | Can it be called “solved”? |
|---|---|---|
| `BRACKET_CERTIFIED` | Valid bracket and width-based error meets tol | Yes, **under bracket-preservation assumptions** |
| `BOUND_ESTIMATE` | A posteriori contraction bound meets tol | Yes, under contraction/arithmetic assumptions |
| `HEURISTIC_CONVERGED` | Both step x and residual are small | Practical criterion met, **not a certificate by itself** |
| `ZERO_RESIDUAL` | f(x) returns 0.0 in floating point | Only guarantees the current evaluation yields 0 |
| `STAGNATED` | No new double update possible | Target not necessarily met |
| `MAX_ITERATIONS` | Allowed iterations exhausted | Inconclusive |
| `INVALID_BRACKET` | Endpoints do not have opposite signs | Do not infer “no root” |
| `NONFINITE` | NaN/Infinity/invalid domain | Arithmetic/input error |
| `DIVERGED` or `ESCAPED` | No longer inside allowed domain | Not achieved |

### 17.1. Safe Stopping Loop Design

```text
validate inputs and domain
initialize bracket / initial guesses
for k=1..maxIterations:
    calculate candidate with finite checks
    if invariant broken: try a safe fallback or return failure
    evaluate residual and candidate step
    if certified interval / proven error bound holds:
        return CERTIFIED with bound
    if practical step AND properly scaled residual hold:
        return HEURISTIC_CONVERGED
    if candidate == current in floating:
        return STAGNATED
return MAX_ITERATIONS
```

The order of checks can be adapted to a specific method, but invariant correctness must **never** be bypassed just to return a flattering `CONVERGED` label.

### 17.2. Error and Budget Are Orthogonal Axes

`maxIterations=100` is merely a **resource limit**, not an accuracy level. Running out of iterations must return `MAX_ITERATIONS`, never a success status just because 100 steps ran.

A system may also limit:

- Total number of function/derivative evaluations.
- Execution time.
- Number of fallbacks.
- Input size, memory, precision.

### 17.3. Do Not Mask Overflow Situations

If f(x) returns NaN/Infinity, the solver must return an error or use valid mathematical transformations to avoid overflow. Do not compare NaN with fTol and silently proceed; any comparison with NaN can corrupt control conditions.

## 18. Choosing Precision by Application

### 18.1. Threshold-Crossing Time Example

Suppose x is **time in seconds**, needing an answer accurate to under 1 millisecond:

`aTol=0.001 s`.

If operating time spans millions of seconds, adding a small rTol may be reasonable depending on requirements, but rTol should not inadvertently relax error beyond the 1ms business threshold.

### 18.2. Dimensionless Ratio Example

If x is a probability in [0,1], `aTol=1e-8` already has clear meaning; rTol may add little since |x|≤1. If the root is near 0, relative-only will fail.

### 18.3. Very Large Unit Root Example

If x is a geographic distance around 10^9 meters, `aTol=1e-12 m` may exceed both double reliability and measurement model precision. Check **data precision** before imposing ultra-tiny tolerances.

### 18.4. Noisy Data Example

A model f derived from measurements with input error might only determine a root to 0.01. A solver returning `residual≈1e-15` does not improve physical information; **algorithmic precision** differs from **model/data accuracy**.

### 18.5. Choosing a Root by x_ref Under Uncertainty

If two roots are isolated by brackets I1,I2 and we want the root closest to x_ref, we can bound the minimum/maximum distances from x_ref to each bracket. If those distance intervals **overlap**, it is uncertain which root is closer; narrow the brackets further or report indeterminacy instead of choosing from rounded midpoints alone.

## 19. Independent Testing and Postcondition Verification

Do not just look at pretty stdout from a few examples. Independent checks are needed:

### 19.1. Known-Root Oracle

Generate linear equations:

`f(x)=s·(x−r)` with `s≠0`.

The **exact root in ideal arithmetic** is r. Choose bracket `[r−1,r+2]`; bisection must keep the root in the bracket and bound the final error by at most half the width.

Test both s>0 and s<0 to catch sign-update bugs.

### 19.2. Square Root Oracle

Given `f(x)=x²−A`, with A>0 and a sufficiently wide bracket [0,b]. Compare x̂ against `Math.sqrt(A)` **as a floating-point oracle**, while verifying the bracket contains the root and the residual is finite.

Remember that `Math.sqrt` is also computed in double, not an absolute mathematical certificate. Small A values can suffer from underflow and scaling issues.

### 19.3. Exponential Oracle

Given `f(x)=exp(x)−T` with T>0, root x*=ln(T). Use a sign bracket, compare against `Math.log(T)`, and check the sign invariant after each step. Exponential/log operations near boundaries have their own arithmetic limits, so choose moderate values in the test suite.

### 19.4. Independent Cross-Checking Methods

- Compare bisection with safeguarded Newton on the same simple root.
- Compare f(x̂) with a re-evaluated residual using a less precision-losing formulation if available.
- If certification is required, use interval arithmetic or sign checks with proper directed rounding.
- For fixed point, verify invariant I, q<1, and stagnation detection before claiming a zero bound.
- For multi-root functions, test **different brackets** to ensure the right branch is selected.

### 19.5. Invariants That Must Never Break

In bisection:

- `a≤b`, b−a finite.
- f(a),f(b) remain opposite signs unless a root evaluating to 0 is hit.
- New width is **non-increasing**, normally halved in real arithmetic.
- Before returning `BRACKET_CERTIFIED`, `halfWidth≤xTol`.

In safeguarded Newton:

- Candidate always lies inside the bracket or fallback is explained.
- Never divide by derivative 0.
- Never update with NaN/Infinity.
- Never report `HEURISTIC_CONVERGED` if either the step or residual check fails.

## 20. Edge Cases to Test

| Case | Expected outcome |
|---|---|
| f(a)=0 | Return ZERO_RESIDUAL at endpoint (per f evaluation) |
| f(b)=0 | Same |
| f(a),f(b) opposite signs, continuous | At least one root in bracket |
| f(a),f(b) same sign, two roots inside | Standard bisection rejects bracket, does not conclude no root |
| Even-multiplicity root | May not change sign |
| Root near 0 | Use aTol, not relative-only |
| Root around 10^12 | Account for ULP/scale when setting aTol |
| f scaled by 10^12 | Root unchanged, residual scales strongly |
| Very small f' | Residual poorly bounds root error |
| f'=0 | Do not divide in Newton; fallback or error |
| Newton steps outside bracket | Bisection fallback |
| Newton seed 0 on f=x²−2 | Derivative 0, needs fallback |
| Newton f=x³−2x+2, seed 0 | Cycles 0↔1 if unguarded |
| f/f' returns NaN or Infinity | Stop / report arithmetic error |
| Bracket exhausts double resolution | STAGNATED or return achieved certificate |
| maxIter too small | MAX_ITERATIONS, not CONVERGED |
| fixed point q≥1 | Do not apply contraction bound |
| fixed point I not invariant | Do not apply contraction theorem on I |
| step==0 due to rounding | Do not claim absolute zero bound |
| f(x)=x²−2 | Use bracket [1,2] for positive root |
| f(x)=(x−1)(x−3) | Separate brackets per root |
| f(x)=(x−1)² | No sign change despite root |
| Printing 12 digits | Does not imply error smaller than 10^-12 |

## 21. Common Mistakes and How to Avoid Them

### Mistake 1 — Failing to specify which root to pick

An equation can have multiple roots; choose a bracket or branch constraint first.

### Mistake 2 — Treating a sign-changing bracket as a uniqueness guarantee

Sign change with continuous f guarantees at least **one** root. For uniqueness, add monotonicity or isolate each root.

### Mistake 3 — Treating a non-sign-changing bracket as no root

Two roots or an even-multiplicity root can give endpoints the same sign.

### Mistake 4 — Stopping solely on a small residual

A flat function can yield a small residual while x error is huge.

### Mistake 5 — Stopping solely on a small step

The step can be small due to stagnation, clamping, or converging toward a non-root point.

### Mistake 6 — Using the same absolute fTol for every equation

Scaling f changes the residual without changing roots; an appropriate scaleF is needed.

### Mistake 7 — Confusing forward error with residual

`|x̂−x*|` measures variable error; `|f(x̂)|` measures equation residual.

### Mistake 8 — Calling residual a root error certificate unconditionally

Bounding from residual requires a derivative lower bound or another theorem.

### Mistake 9 — Dividing relative error by a zero root

Relative error is undefined when x*=0. Use a scaled mixed tolerance.

### Mistake 10 — Choosing aTol smaller than double resolution

This can leave the solver stagnated. Check `Math.ulp(x)` and scale.

### Mistake 11 — Using Double.MIN_VALUE as machine epsilon

That is the smallest subnormal number, not the ULP at x≈1.

### Mistake 12 — Failing to cap maxIterations

Loops can run infinitely when failing to converge or making no progress.

### Mistake 13 — Returning CONVERGED when iterations run out

Return MAX_ITERATIONS / Inconclusive per the API contract.

### Mistake 14 — Failing to check NaN/Infinity

Comparisons with NaN can bypass stopping logic. Validate before each step.

### Mistake 15 — Computing midpoint `(a+b)/2` causing overflow

Use a formulation guarded for width and input domain.

### Mistake 16 — `mid==a` or `mid==b` yet continuing bisection

Arithmetic progress is lost; must stop or increase precision.

### Mistake 17 — Multiplying f(a)*f(b) to check sign change

Can overflow/underflow. Compare signs directly.

### Mistake 18 — Failing to ensure f is continuous in the bracket

A sign change across a **discontinuity** does not prove a root. For example `f(x)=1/x` on [-1,1] has opposite signs but no root; it is undefined at 0.

### Mistake 19 — Failing to check the domain

Log, sqrt, and rational functions have valid domains. Do not let Newton leave the domain and treat NaN as convergence.

### Mistake 20 — Dividing by zero derivative in Newton

Must fall back or report that this step cannot be used.

### Mistake 21 — Newton step too large, leaving the bracket

The tangent step does not inherently guarantee keeping the root. Safeguard with bracket/trust region/line search.

### Mistake 22 — Undetected Newton oscillation

Example 0↔1 for f=x³−2x+2. Monitor residual, step, cycles, or maintain a bracket.

### Mistake 23 — Promising quadratic convergence for multiple roots

For f=(x−1)², Newton is only linear from valid seeds.

### Mistake 24 — Secant dividing by a near-zero denominator

Small `f(x_k)−f(x(k−1))` causes massive steps. Add guards and fallback.

### Mistake 25 — Using the fixed-point bound when q≥1

The formula q/(1−q) is only meaningful under contraction assumption q<1.

### Mistake 26 — Forgetting g(I) stays inside I

The contraction theorem cannot be applied on an interval if g escapes it.

### Mistake 27 — Assigning error bound=0 on double stagnation

`x_new==x_old` may be due to rounding; do not infer an exact solution.

### Mistake 28 — Confusing model accuracy with algorithmic accuracy

1% noisy measurement data does not become 10^-12 accurate by running more iterations.

### Mistake 29 — Counting iterations instead of measuring quality

10 Newton steps are not always better than 40 bisection steps; check residual, root error bound, resources, and correct branch.

### Mistake 30 — Testing only a single square root example

Must test different seeds, flat/steep functions, zero roots, multiple roots, multiple-root equations, discontinuities, and stagnation.

### Mistake 31 — Printing many digits and calling it accurate

Output formatting differs from error proof.

### Mistake 32 — Not returning a specific error status

If only a number x is returned, the caller cannot distinguish success, budget exhaustion, or NaN.

### Mistake 33 — Selecting a root by lowest residual while ignoring constraints

Two roots both have 0 residual; selection requires physical branch or reference criteria.

### Mistake 34 — Ignoring error when comparing distances between roots

If two candidates are closer to x_ref by less than the current error, a stable decision cannot be made yet.

### Mistake 35 — Applying the derivative error bound when f' crosses 0

The bound |f'|≥m>0 must hold across the **entire relevant interval**, not just at one point.

### Mistake 36 — Calling `ZERO_RESIDUAL` in double a certified exact root

f̂(x) can be 0 due to rounding or cancellation; if absolute certification is required, use appropriate arithmetic methods.

## 22. Practice Exercises with Answers

### Exercise 1 — Forward Error

x*=1000, x̂=1000.001. Absolute error?

**Answer:** 0.001.

### Exercise 2 — Relative Error

With the numbers in Exercise 1, relative error?

**Answer:** 0.001/1000=10^-6.

### Exercise 3 — Zero Root

Can `|x̂−x*|/|x*|` be computed when x*=0?

**Answer:** no; denominator 0. Use aTol / mixed tolerance.

### Exercise 4 — Residual

f(x)=x²−2, x̂=1.4, compute f(x̂).

**Answer:** -0.04, residual 0.04.

### Exercise 5 — Branch Selection

f=(x−1)(x−3), root in [0,1.5]?

**Answer:** 1.

### Exercise 6 — Another Branch Selection

Same f, root in [2.2,4]?

**Answer:** 3.

### Exercise 7 — Same-Sign Endpoints

Why is [0,4] not a sign bracket for f in Exercise 5?

**Answer:** f(0)=3, f(4)=3; there are two roots between them, yet the endpoints have the same sign.

### Exercise 8 — Even Multiplicity

f=(x−1)², do endpoints 0 and 2 change sign?

**Answer:** no; f(0)=f(2)=1 even though root 1 exists.

### Exercise 9 — IVT

What basic condition ensures a sign change guarantees root existence?

**Answer:** f is **continuous** on the bracket and the two endpoints have opposite signs.

### Exercise 10 — Unique Root

What additional condition can guarantee uniqueness?

**Answer:** f is strictly monotonic on the bracket.

### Exercise 11 — Bisection Bound

Bracket [1,2] has remaining width 0.001. Maximum midpoint error per the bracket?

**Answer:** 0.0005.

### Exercise 12 — Half-Interval

After k ideal bisection steps from initial width L0, remaining width?

**Answer:** L0/2^k.

### Exercise 13 — Residual and Derivative

If `|f(x̂)|≤10^-6`, `|f'|≥2` on the appropriate segment, bound the error?

**Answer:** ≤5·10^-7.

### Exercise 14 — Flat Function

f=10^-12(x−1000), x̂=0, residual?

**Answer:** 10^-9, yet root error is 1000.

### Exercise 15 — Steep Function

f=10^12(x−1), x̂≈1+10^-9, residual?

**Answer:** about 10^3.

### Exercise 16 — Newton Update

f=x²−2, x0=1, x1?

**Answer:** 1.5.

### Exercise 17 — Next Newton Step

From x1=1.5, Newton update for √2?

**Answer:** 1.4166666666666667.

### Exercise 18 — Zero Derivative

At x0=0, f=x²−2 has f'(0)=?

**Answer:** 0; cannot divide in Newton, fallback required.

### Exercise 19 — Oscillating Newton

f=x³−2x+2, seed 0 gives the next two x values?

**Answer:** x1=1, x2=0, cycle.

### Exercise 20 — Multiple Root

What formula does Newton give for f=(x−1)² from x≠1?

**Answer:** x_new=(x+1)/2, linear convergence.

### Exercise 21 — Secant

Does Secant require an analytical derivative?

**Answer:** no, it estimates the derivative using two f values.

### Exercise 22 — Secant Denominator

If f(x_k)=f(x(k−1)), what is the danger?

**Answer:** zero denominator in the formula; must fall back / change pair.

### Exercise 23 — Fixed Point

What is the Lipschitz condition q for a contraction mapping?

**Answer:** 0≤q<1 on an invariant interval I.

### Exercise 24 — Bound q=1/2

If |x_n−x(n−1)|=10^-5, a posteriori bound?

**Answer:** ≤[0.5/(1−0.5)]10^-5=10^-5 in real arithmetic.

### Exercise 25 — Stagnation

Is `1.0+1e-20==1.0` true in double?

**Answer:** true, because the step is too small compared to ULP at 1.

### Exercise 26 — ULP

Approximately how much is `Math.ulp(1.0)`?

**Answer:** 2.220446049250313e-16.

### Exercise 27 — Relative-Only

Why is relative-only unstable when the root is near 0?

**Answer:** threshold becomes too small or exact 0; aTol and scale are needed.

### Exercise 28 — maxIter

maxIter exhausted without meeting tol; which status?

**Answer:** MAX_ITERATIONS, not CONVERGED.

### Exercise 29 — Wrong Branch

Newton returns a root with residual≈0 but outside the allowed physical domain. Is it valid?

**Answer:** no for the applied problem; branch constraints must be checked.

### Exercise 30 — Assessing Accuracy

Why does printing 12 digits not prove error smaller than 10^-12?

**Answer:** formatting only displays rounded digits; a separate error bound / stopping condition is needed.

### Exercise 31 — When is `|f(x)|/m` an error bound?

**Answer:** when a root exists and |f'|≥m>0 across the entire segment between x and the root, under appropriate differentiability assumptions.

### Exercise 32 — Discontinuity

f(x)=1/x on [-1,1] changes sign. Does a root exist?

**Answer:** no; f is undefined/discontinuous at 0, so IVT does not apply.

### Exercise 33 — Precision and Data

If measurement data is only accurate to 0.01, does running Newton to residual 10^-15 improve data accuracy?

**Answer:** no; that is a limit of the model/measurements.

### Exercise 34 — Zero Result in double

Does f̂(x)=0.0 necessarily mean f(x)=0 mathematically?

**Answer:** no; it could be due to rounding/cancellation.

### Exercise 35 — Choosing a Method

Given a sign-changing bracket and needing a verifiable x error; which method should be preferred?

**Answer:** bisection or Brent–Dekker with preserved bracket and width-based error.

## 23. Practice Checklist

1. Identified the **equation to solve**, domain, and units?
2. Known **which root** is needed when multiple roots exist?
3. Isolated the root using a bracket or physical conditions?
4. Verified f is continuous if using the Intermediate Value Theorem?
5. Added a uniqueness condition if exactly one branch is needed?
6. Distinguished forward error, relative error, and residual?
7. Handled zero roots without dividing relative error by 0?
8. Do tolerances have appropriate units and scale?
9. Considered data/model accuracy before choosing tol?
10. Understood that a small residual does not by itself imply small error?
11. If using the residual/m bound, proven m>0?
12. Checked for multiple roots or near-zero derivatives?
13. Does bisection keep opposite endpoint signs after each step?
14. Explicitly checked for f(endpoint)=0?
15. Avoided multiplying f(a)*f(b) that could overflow/underflow?
16. Does midpoint avoid overflow and check for stagnation?
17. Stopped on **bracket half-width**, not confusing it with full width?
18. Checked max iterations and error statuses?
19. Does Newton check for zero derivative and NaN/Infinity?
20. Does Newton have a fallback when stepping outside the bracket?
21. Does Secant check denominator `f_k−f_(k−1)`?
22. Avoided reporting convergence based only on a small step?
23. Avoided reporting convergence based only on a small residual?
24. Does fixed point have invariant I and q<1?
25. Does the fixed-point bound state real-arithmetic assumptions?
26. If `x_new==x_old`, returned STAGNATED when uncertified?
27. Checked ULP at the scale of the root?
28. Returned x, residual, iterations, status, and error estimate?
29. Verified the right branch after the algorithm finishes?
30. Tested NaN, Infinity, and invalid-domain inputs?
31. Compared against known-root oracles (linear/quadratic)?
32. Tested flat and steep functions to expose residual-only flaws?
33. Tested multiple roots, multiple-root multiplicities, and zero roots?
34. Tested oscillating Newton and zero derivative?
35. Tested small maxIter, overly tight tolerances, and same-sign brackets?
36. Distinguished `HEURISTIC_CONVERGED` from bracket certification?
37. If absolute guarantees are required, used interval/robust evaluation?
38. Benchmarked f/df evaluation counts rather than only iteration counts?

**Conclusion:** “Finding an approximate root” is not just iterating until a number is small. One must **choose the right root branch**, identify **which error to control** (x or f), understand the **sensitivity** of the equation, and use **scale-meaningful stopping criteria**. Bisection provides an error bound from the bracket; Newton/secant offer high speed but need safeguards; fixed point provides an a posteriori bound when a contraction is proven. Small residual, small step, or `f(x)==0.0` in floating point **are none of them automatically a certificate of an exact mathematical root**. Always return a clear convergence status, error bound, or stopping reason.
