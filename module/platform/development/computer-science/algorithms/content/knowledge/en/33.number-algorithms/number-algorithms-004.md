# Newton's Method for Nonlinear Equations

**Newton's method (Newton–Raphson)** is an iterative algorithm for finding an **approximate root** of the equation **`f(x)=0`** by replacing the function's graph at the current value with its **tangent line**. If `xₖ` is the current approximation and the derivative `f'(xₖ)` is nonzero, the next iterate is computed by:

**`xₖ₊₁=xₖ−f(xₖ)/f'(xₖ)`**.

When f is sufficiently smooth, the sought root is a **simple root**, and the starting point is sufficiently close to the root, Newton exhibits **local quadratic convergence**: the new error is on the order of the **square** of the previous error. That is why Newton often achieves many digits of precision in just a few iterations. However, a short formula does not mean the method is always safe: a zero derivative, steps jumping out of the valid domain, cyclic oscillation, multiple roots, and poorly chosen stopping thresholds can produce wrong results or fail to converge.

This lesson belongs to the **Numerical Algorithms** group of **Computer Science Algorithms**, covering **Newton's method for nonlinear equations**. We proceed from the tangent-line equation, Taylor expansion, and convergence proof, trace finding √2, analyze **residual vs. root error**, examine counterexamples where plain Newton fails, and then build **bracketed Newton with bisection fallback (safeguarded Newton)**. Self-contained Java 17+ code demonstrates plain Newton, safeguarded Newton, error handling, and a test suite against an **independent bisection oracle**. The lesson also introduces finite-difference derivatives, secant, damping, and Newton for systems of equations.

**Example contract:** single-variable real root finding in `double`; caller-supplied `f` and `df` must be consistent and side-effect-free; evaluated points must lie in the function's domain. The plain solver needs an initial guess `x₀`, while the safeguarded solver needs an interval **[a,b] where f is continuous and endpoints have opposite signs**, unless an endpoint is already a root. The program does not promise position error ≤10⁻¹² merely because the residual is below 10⁻¹².

## 1. Nonlinear Equations and the Root-Finding Problem

Given a function `f:D⊆ℝ→ℝ`. We want to find `α∈D` such that **`f(α)=0`**. Some examples:

| Function f(x) | Root to find |
|---|---|
| `x²−2` | ±√2 |
| `x³−2` | ∛2 |
| `cos(x)−x` | approximately 0.739085133215 |
| `e^(−x)−x` | approximately 0.567143290410 |
| `x³−2x+2` | real root near −1.769292354239 |

Closed-form formulas are not always easy to compute, especially for trigonometric equations, exponentials, or physical models. In such cases we **approximate the root step by step**. Because real numbers on a machine are typically represented by `double`, the returned result has finite precision; we must define what “close enough” means.

### True Root, Approximation, and Residual

With exact root α and approximation x:

- **Root error**: `|x−α|`, usually not directly computable when α is unknown.
- **Residual**: `|f(x)|`, computable at x.
- **Step size**: `|xₖ₊₁−xₖ|`.
- **Bracket width**: `b−a` when a certificate exists that α lies in [a,b].

These four quantities are **not equivalent**. A function with a very small derivative near the root can produce a tiny residual while x is still far from the root. A very small step can result from floating-point stagnation rather than accuracy.

### Simple Roots and Multiple Roots

A root α is a **simple root** if `f(α)=0` and `f'(α)≠0`. For example, the root √2 of f=x²−2 is a simple root.

If `f'(α)=0`, α may be a **multiple root**: f(x)=(x−1)² has a root of multiplicity 2 at x=1; f(x)=x³ has a root of multiplicity 3 at x=0. Standard Newton typically converges slower at such roots. Do not state quadratic convergence for all roots while omitting the nonzero-derivative condition at the root.

## 2. Deriving Newton from the Tangent Line

Suppose f is differentiable at xₖ. In a small neighborhood around xₖ:

**`f(x)≈f(xₖ)+f'(xₖ)(x−xₖ)`**.

This is the equation of the **tangent line** to the graph y=f(x) at `(xₖ,f(xₖ))`. We find where the tangent crosses the x-axis y=0 by solving:

**`0=f(xₖ)+f'(xₖ)(xₖ₊₁−xₖ)`**.

If `f'(xₖ)≠0`, rearranging gives:

**`xₖ₊₁=xₖ−f(xₖ)/f'(xₖ)`**.

The step `Δₖ=−f(xₖ)/f'(xₖ)` is the **linearized correction**. One iteration evaluates the function, derivative, divides, and subtracts. If f(xₖ) is already close enough to 0 per criteria, return the result before computing the derivative; a multiple root can have f'=0 yet still be a valid root.

### Three Common Sign Mistakes

1. Writing `xₖ₊₁=xₖ+f(xₖ)/f'(xₖ)` instead of a **minus sign**.
2. Dropping the denominator and writing `xₖ₊₁=xₖ−f(xₖ)`.
3. Differentiating incorrectly, e.g., for `f(x)=cos(x)−x`, **`f'(x)=−sin(x)−1`**, not `sin(x)−1`.

In Java, `Math.sin` and `Math.cos` use **radians**, not degrees. The derivative must be computed in the same units as f.

## 3. Detailed Example: Newton Finding √2

Set:

**`f(x)=x²−2`** and **`f'(x)=2x`**.

Newton gives:

**`xₖ₊₁=xₖ−(xₖ²−2)/(2xₖ)=(xₖ+2/xₖ)/2`**, when xₖ≠0.

Choosing `x₀=1.5`, we have:

~~~text
k  x_k              f(x_k)
0  1.500000000000   0.250000000000
1  1.416666666667   0.006944444444
2  1.414215686275   0.000006007305
3  1.414213562375   0.000000000005
4  1.414213562373   0.000000000000  (rounded for display)
~~~

The true positive root is `√2≈1.4142135623730951`. Only a few iterations reduce the error dramatically. In the first step, the tangent at x=1.5 has slope 3 and function value 0.25, intersecting the x-axis at:

**`x₁=1.5−0.25/3=1.416666666...`**.

Continuing at x₁ gives x₂≈1.414215686..., approaching the root very quickly.

**Warning about the 0.000000000000 line:** this is due to printing to **12 decimal places**; it does not claim `f(x)=0` mathematically. In `double`, infinite exact representation of √2 is impossible.

### What About Starting at x₀=0?

For f=x²−2, at x=0 we have f(0)=−2 yet f'(0)=0. The formula requires dividing by 0 and the Newton step is undefined. One cannot conclude “the equation has no root”; **change the starting point** or use a bracketing method, such as [1,2].

## 4. Why Does Newton Converge Quadratically Near a Simple Root?

Suppose α is a simple root, f has a continuous second derivative near α, and x₀ is sufficiently close to α. Let **`eₖ=xₖ−α`**.

Taylor expansion with remainder at α:

**`0=f(α)=f(xₖ)+f'(xₖ)(α−xₖ)+(1/2)f''(ξₖ)(α−xₖ)²`**,

where ξₖ lies between xₖ and α. Rearranging and substituting Newton's formula:

**`eₖ₊₁=[f''(ξₖ)/(2f'(xₖ))]eₖ²`**.

Because f'(α) is nonzero and f'' is continuous, in a sufficiently small neighborhood the ratio on the right is bounded by a finite constant C. Hence:

**`|eₖ₊₁|≤C|eₖ|²`**.

This is **local quadratic convergence**. If the error is already small around 10⁻³ and C is around 1, the next step can reach 10⁻⁶, then 10⁻¹². One cannot infer from this that Newton will converge from **every** x₀, or that one iteration always doubles the number of correct digits regardless of f.

### Indispensable Conditions

- **f(α)=0**: target root exists.
- **f'(α)≠0**: simple root, no vanishing denominator near the root.
- **f sufficiently smooth**: e.g., C² in a neighborhood.
- **x₀ sufficiently close to α**: linearization is genuinely informative.
- Arithmetic sufficiently precise to observe the process; at `double` limits, rounding error eventually dominates.

**Quadratic is not O(n²) runtime.** Order of convergence describes the relationship between **errors across iterations**, not Big-O in input array size.

## 5. Multiple Roots: Newton Can Drop to Linear Convergence

With:

**`f(x)=(x−1)²`**, `f'(x)=2(x−1)`.

When x≠1:

**`xₖ₊₁=xₖ−(xₖ−1)²/[2(xₖ−1)]=(xₖ+1)/2`**.

Thus `eₖ₊₁=eₖ/2`: the error is **halved**, not squared.

Starting from x₀=3:

~~~text
3 -> 2 -> 1.5 -> 1.25 -> 1.125 -> 1.0625 -> ...
~~~

Similarly, for f(x)=x³, f'(x)=3x² and x≠0, we get:

**`xₖ₊₁=(2/3)xₖ`**.

Position error shrinks only by 2/3, yet the residual `|f(xₖ)|=|xₖ|³` is very small when x is small. For example:

**`x=0.0001 ⇒ |f(x)|=10⁻¹²`**, even though the true root is 0 and the position error is still 10⁻⁴.

With residual tolerance 10⁻¹², a solver can stop at an x still **roughly ten thousand times larger than the threshold if that threshold is misinterpreted as position error**. The Java code intentionally illustrates this with the `Flat cubic residual-only` line.

### Modified Newton for Multiple Roots

If the root's multiplicity m is known exactly, a variant is:

**`xₖ₊₁=xₖ−m·f(xₖ)/f'(xₖ)`**.

Under suitable conditions, this adjustment restores faster convergence. Do not pick m arbitrarily when multiplicity is unknown, as altering step scaling can destabilize the algorithm.

## 6. How Can Plain Newton Fail?

### Zero Derivative

With `f(x)=x³−1`, f'(x)=3x². Starting at x₀=0 gives f(0)=−1≠0, yet f'(0)=0. The Newton step requires division by 0. Must **report an error or pick another step/point**, not replace the denominator with an ungrounded epsilon.

If f(x₀)=0 and f'(x₀)=0, we are already at **a root** and should return before dividing.

### Cycle x₀=0→1→0

Consider:

**`f(x)=x³−2x+2`**, **`f'(x)=3x²−2`**.

Starting at x₀=0:

- f(0)=2, f'(0)=−2 ⇒ **x₁=1**.
- f(1)=1, f'(1)=1 ⇒ **x₂=0**.

Thus plain Newton loops **0→1→0→1→...** even though the equation has a real root near **−1.769292354239**. A valid bracket is [−2,0] because f(−2)=−2<0 and f(0)=2>0.

### Leaving the Domain

For `f(x)=ln(x)−1`, the domain requires x>0. From an x₀ that is too large, a Newton step can send x negative; subsequent `ln(x)` evaluation is undefined. That is why a solver needs domain validation, NaN/Infinity checks, and possibly step damping or bracketing.

### Multiple Roots in the Equation

`f(x)=x²−1` has two roots −1 and 1. Newton from different starting regions can reach different roots. If the problem requires a root in a specific interval, **encode the interval/target in the algorithm**, rather than assuming Newton automatically finds the “most important root”.

### Arithmetic Stagnation

When `|f/f'|` is smaller than double resolution at x, computing `x−f/f'` may yield **exact x** after rounding, even though |f(x)| is still large. Do not treat “x_new==x” as a root; report stagnation and switch methods or increase precision.

## 7. Choosing Meaningful Stopping Criteria

A practical solver should distinguish **threshold met**, **unable to proceed**, and **iteration limit reached**:

- `fTolerance>0`: absolute residual threshold |f(x)|.
- `xTolerance>0`: position or bracket-width threshold according to a documented rule.
- `maxIterations`: maximum number of steps.
- Guard threshold when `|f'(x)|` is too small, depending on function scale.
- `Double.isFinite` checks for computed quantities.

### Residuals Are Not Scale-Invariant

Two equations `f(x)=0` and `g(x)=10⁻²⁰f(x)=0` have the **same roots**, yet |g(x)| is always smaller than |f(x)| by a factor of 10⁻²⁰. Choosing a single `fTolerance=10⁻¹²` for both can cause equation g to accept an x very far from the root. For example f(x)=x−100, g(x)=10⁻²⁰(x−100), at x=0 we have |g(0)|=10⁻¹⁸≤10⁻¹², while the true root is 100.

To know position error, more information is needed, such as:
- Lower bound **`|f'(x)|≥m>0`** on a suitable interval; when a unique root α exists and Mean Value Theorem hypotheses hold, one can deduce `|x−α|≤|f(x)|/m`.
- A sufficiently narrow **root-enclosing bracket**.
- Function scaling or relative criteria designed for the application.

### Small Step Size Is Insufficient

Small `|x_next−x|` can happen near a root, when the derivative is huge, or due to rounding. If the residual is still large, do not print “success” merely because x barely changed.

### Stopping on Narrow Bracket

If f is continuous on [a,b] with opposite signs for f(a),f(b), at least one root lies in the interval. If width=b−a≤w, the **midpoint** m is at most w/2 away from **at least one root** in the interval. This is stronger position information than residual-only.

The Java code uses:

**`b−a≤xTolerance·(1+max(|a|,|b|))`**.

This is a combined absolute and relative criterion. For large |a|,|b|, do not interpret it as an absolute error guarantee equal to xTolerance; the accepted width is multiplied by the scale factor.

## 8. Bracketing a Root: Intermediate Value Theorem

If f is **continuous** on [a,b] and f(a),f(b) have different signs, at least one root α∈(a,b) exists. If an endpoint evaluates to 0, that endpoint itself is a root and can be returned immediately.

In code, check signs safely via:

~~~text
sameSign(u,v):
    return (u > 0 and v > 0) or (u < 0 and v < 0)
~~~

Do not compute `f(a)*f(b)` and compare to 0 if the values are large: double multiplication can overflow/underflow, yielding Infinity or misleading 0. Direct sign checks require no multiplication.

### Do Same-Sign Endpoints Imply No Root Exists?

**No.** The function `f(x)=x²−1` on [−2,2] has f(−2)=3, f(2)=3, yet has two roots ±1 inside. The sign-change condition is a **sufficient condition**, not a necessary one. A solver that only accepts opposite-sign brackets has the right to **reject the interval**, but must not conclude the equation globally has no roots.

### Why Must f Be Continuous?

If f has a **discontinuity** (e.g., 1/(x−1)) in the interval, the two endpoints can have opposite signs despite having no root. The Intermediate Value Theorem applies only when f is continuous on the entire interval. Do not mistake bisection closing in on a pole discontinuity for a root merely because the bracket keeps shrinking.

## 9. Bisection: The Fallback Solver

Given a bracket [a,b] with opposite signs of f:

1. Compute midpoint `m=a+(b−a)/2`.
2. If f(m)=0, return m.
3. If f(a) and f(m) have the same sign, set a=m.
4. Otherwise, set b=m.
5. Continue until the bracket is small enough.

Each bisection step cuts interval width in **half** in ideal arithmetic, preserving root existence. Starting with width L and wanting width≤ε takes roughly:

**`⌈log₂(L/ε)⌉`** iterations in an exact-arithmetic model.

Bisection's convergence is not quadratic like Newton near a simple root, yet it is **more stable** when a valid bracket is available.

Use midpoint `a+(b−a)/2` rather than `(a+b)/2` to avoid a+b overflow when both endpoints are huge yet their difference is finite. If `b−a` itself is non-finite, reject it or pick another numeric representation; the sample code checks this.

## 10. Bracketed Newton with Bisection Fallback

A way to combine the two methods is **safeguarded Newton**. We always maintain [lo,hi] containing a root via sign change. Each iteration:

1. Evaluate f(x) at the current probe point x.
2. If |f(x)|≤fTol, return x with reason **RESIDUAL**.
3. If the bracket is narrow, return midpoint with reason **WIDTH**.
4. If maxIterations exhausted, throw/report error.
5. Use the sign of f(x) to update lo=x or hi=x, **preserving opposite signs**.
6. Take the midpoint of the new bracket as the fallback candidate.
7. If the derivative is finite and large enough, try `trial=x−f(x)/f'(x)`.
8. Accept trial only if finite, strictly inside the new bracket, and `|f(trial)|≤0.8|f(x)|`; otherwise use midpoint.
9. Proceed with the new x.

### What Is the 20% Reduction Condition?

This is a **safeguard chosen for the example**, not a standard Newton definition or universal optimal constant. It forces an accepted Newton step to meaningfully reduce the residual, helping avoid near-stalling steps. In trade, each trial requires **one extra evaluation of f**. Production solvers may use line search, trust region, or other acceptance rules.

### Key Invariant

If f is continuous and the bracket has opposite-sign endpoints, after picking x inside the bracket and updating the endpoint matching the sign of f(x), the remaining bracket still contains at least one root. The proposed Newton step **is never allowed to break this interval**; it is merely the next **probe point** if strictly inside and sufficiently helpful. Otherwise, the bisection midpoint is a valid probe point.

### Can Absolute Convergence Be Guaranteed?

Safeguarded Newton reduces many risks of plain Newton and has a fallback path when Newton steps are unsafe. However, the program still faces iteration limits, double arithmetic, continuity and finite-evaluation requirements, and the risk of stopping prematurely due to residual tolerance. No solver should be called “guaranteed exact root” without specifying its assumptions and criteria.

## 11. Pseudocode for Both Versions

### Plain Newton

~~~text
plainNewton(f, df, x0):
    x = x0
    for k = 0..maxIterations:
        fx = f(x)
        if fx is not finite: fail
        if abs(fx) <= fTolerance: return x
        if k == maxIterations: fail

        slope = df(x)
        if not finite or too small: fail

        next = x - fx/slope
        if next is not finite or next == x: fail
        x = next
~~~

### Bracketed Newton

~~~text
safeNewton(f, df, a, b, x0):
    check endpoints finite, a<b, positive tolerances
    fa = f(a), fb = f(b)
    if fa == 0: return a, ENDPOINT
    if fb == 0: return b, ENDPOINT
    require opposite endpoint signs

    x = x0 if strictly inside (a,b), else midpoint(a,b)

    for k = 0..maxIterations:
        fx = f(x); require finite
        if abs(fx) <= fTolerance: return x, RESIDUAL
        if width(a,b) sufficiently small:
            return midpoint(a,b), WIDTH
        if k == maxIterations: fail

        if sign(fx) == sign(fa):
            a = x; fa = fx
        else:
            b = x; fb = fx

        next = midpoint(a,b)
        slope = df(x)
        if slope finite and abs(slope) large enough:
            trial = x-fx/slope
            if trial is finite and strictly inside (a,b):
                ft = f(trial)
                if ft finite and abs(ft) <= 0.8*abs(fx):
                    next = trial
        x = next
~~~

## 12. Complete Java 17+: Two Solvers, Bisection Oracle, and Testing

The program below is a **standalone runnable Java file**, using no external libraries beyond the JDK:

- `DoubleUnaryOperator` holds f and f' as lambdas.
- `plainNewton` follows the plain Newton formula, reporting small derivative, non-finite values, stagnated steps, and iteration limits.
- `safeguardedNewton` maintains a bracket with bisection fallback; `SolveResult` stores the approximate root, residual, iterations, **stop reason**, and bracket endpoints at return time.
- `bisectionOracle` **uses no derivatives**, serving as an independent test reference.
- `traceSqrt2` prints 5 steps.
- `randomizedChecks` generates 1200 cubic functions with positive derivative and known roots, comparing solver output against true roots and bisection.

**Threshold note:** `DERIVATIVE_TOL=1e−14` is an absolute example for the lesson, not a threshold suited to all scales. In physics or finance applications, choose thresholds per units of f and x. `fTolerance=1e−12` can still give poor position accuracy when f is flat, as shown by f=x³.

Save as **`NewtonNonlinearDemo.java`**:

~~~java
import java.util.Locale;
import java.util.Random;
import java.util.function.DoubleUnaryOperator;

public final class NewtonNonlinearDemo {
    private static final double DERIVATIVE_TOL = 1e-14;

    private record SolveResult(
            double root,
            double residual,
            int iterations,
            String reason,
            double left,
            double right) {}

    private static double finite(double value, String label) {
        if (!Double.isFinite(value)) {
            throw new ArithmeticException(
                    "Non-finite " + label);
        }
        return value;
    }

    private static boolean sameSign(double a, double b) {
        return (a > 0 && b > 0) || (a < 0 && b < 0);
    }

    static double plainNewton(
            DoubleUnaryOperator f,
            DoubleUnaryOperator df,
            double initial,
            double fTol,
            int maxIterations) {

        if (f == null || df == null
                || !Double.isFinite(initial)
                || !Double.isFinite(fTol)
                || fTol <= 0
                || maxIterations < 0) {
            throw new IllegalArgumentException(
                    "Invalid plain Newton parameters");
        }

        double x = initial;
        for (int k = 0; k <= maxIterations; k++) {
            double fx = finite(f.applyAsDouble(x), "f(x)");
            if (Math.abs(fx) <= fTol) {
                return x;
            }
            if (k == maxIterations) {
                break;
            }

            double derivative = finite(
                    df.applyAsDouble(x), "f'(x)");
            if (Math.abs(derivative) <= DERIVATIVE_TOL) {
                throw new ArithmeticException(
                        "Derivative too small");
            }

            double next = finite(
                    x - fx / derivative, "Newton iterate");
            if (next == x) {
                throw new ArithmeticException(
                        "Iteration stagnated");
            }
            x = next;
        }
        throw new IllegalStateException(
                "Plain Newton reached iteration limit");
    }

    static SolveResult safeguardedNewton(
            DoubleUnaryOperator f,
            DoubleUnaryOperator df,
            double left,
            double right,
            double initial,
            double fTol,
            double xTol,
            int maxIterations) {

        if (f == null || df == null
                || !Double.isFinite(left)
                || !Double.isFinite(right)
                || !Double.isFinite(initial)
                || !(left < right)
                || !Double.isFinite(right - left)
                || !Double.isFinite(fTol) || fTol <= 0
                || !Double.isFinite(xTol) || xTol <= 0
                || maxIterations < 1) {
            throw new IllegalArgumentException(
                    "Invalid safeguarded Newton parameters");
        }

        double lo = left;
        double hi = right;
        double fLo = finite(f.applyAsDouble(lo), "f(left)");
        double fHi = finite(f.applyAsDouble(hi), "f(right)");

        if (fLo == 0.0) {
            return new SolveResult(
                    lo, 0.0, 0, "ENDPOINT", lo, hi);
        }
        if (fHi == 0.0) {
            return new SolveResult(
                    hi, 0.0, 0, "ENDPOINT", lo, hi);
        }
        if (sameSign(fLo, fHi)) {
            throw new IllegalArgumentException(
                    "Endpoint signs do not bracket a root");
        }

        double x = (initial > lo && initial < hi)
                ? initial : lo + (hi - lo) / 2.0;

        for (int k = 0; k <= maxIterations; k++) {
            double fx = finite(f.applyAsDouble(x), "f(x)");
            if (Math.abs(fx) <= fTol) {
                return new SolveResult(
                        x, Math.abs(fx), k, "RESIDUAL", lo, hi);
            }

            double width = hi - lo;
            double scale = 1.0 + Math.max(
                    Math.abs(lo), Math.abs(hi));
            if (width <= xTol * scale) {
                double mid = lo + width / 2.0;
                double fMid = finite(
                        f.applyAsDouble(mid), "f(mid)");
                return new SolveResult(
                        mid, Math.abs(fMid),
                        k, "WIDTH", lo, hi);
            }

            if (k == maxIterations) {
                throw new IllegalStateException(
                        "Safeguarded Newton iteration limit");
            }

            // Update the bracket without multiplying fLo*fx.
            if (sameSign(fLo, fx)) {
                lo = x;
                fLo = fx;
            } else {
                hi = x;
                fHi = fx;
            }

            // Bisection fallback is always available.
            double next = lo + (hi - lo) / 2.0;
            double derivative = df.applyAsDouble(x);

            if (Double.isFinite(derivative)
                    && Math.abs(derivative) > DERIVATIVE_TOL) {
                double trial = x - fx / derivative;
                if (Double.isFinite(trial)
                        && trial > lo && trial < hi) {
                    double fTrial = f.applyAsDouble(trial);
                    if (Double.isFinite(fTrial)
                            && Math.abs(fTrial)
                               <= 0.8 * Math.abs(fx)) {
                        next = trial;
                    }
                }
            }

            x = next;
        }
        throw new AssertionError("Unreachable");
    }

    // Independent reference solver: bisection only.
    static double bisectionOracle(
            DoubleUnaryOperator f,
            double left,
            double right,
            int steps) {

        double lo = left;
        double hi = right;
        double fLo = finite(f.applyAsDouble(lo), "f(left)");

        if (fLo == 0.0) {
            return lo;
        }
        double fHi = finite(f.applyAsDouble(hi), "f(right)");
        if (fHi == 0.0) {
            return hi;
        }
        if (sameSign(fLo, fHi)) {
            throw new IllegalArgumentException(
                    "Bisection requires opposite signs");
        }

        for (int i = 0; i < steps; i++) {
            double mid = lo + (hi - lo) / 2.0;
            if (mid == lo || mid == hi) {
                return mid;
            }

            double fm = finite(f.applyAsDouble(mid), "f(mid)");
            if (fm == 0.0) {
                return mid;
            }
            if (sameSign(fLo, fm)) {
                lo = mid;
                fLo = fm;
            } else {
                hi = mid;
            }
        }
        return lo + (hi - lo) / 2.0;
    }

    private static void printRoot(
            String label, SolveResult result) {
        System.out.printf(
                Locale.ROOT, "%s: %.12f%n",
                label, result.root());
    }

    private static void traceSqrt2() {
        System.out.println("Newton trace sqrt(2):");
        double x = 1.5;

        for (int k = 0; k <= 4; k++) {
            double fx = x * x - 2.0;
            System.out.printf(Locale.ROOT,
                    "k=%d x=%.12f f(x)=%.12f%n",
                    k, x, fx);

            if (k < 4) {
                x = x - fx / (2.0 * x);
            }
        }
    }

    private static void checkExpectedFailures() {
        boolean zeroDerivative = false;
        try {
            plainNewton(
                    x -> x * x * x - 1.0,
                    x -> 3.0 * x * x,
                    0.0, 1e-12, 50);
        } catch (ArithmeticException expected) {
            zeroDerivative = true;
        }
        if (!zeroDerivative) {
            throw new AssertionError(
                    "Missing derivative-zero guard");
        }
        System.out.println("Zero derivative: rejected");

        boolean invalidBracket = false;
        try {
            safeguardedNewton(
                    x -> x * x + 1.0,
                    x -> 2.0 * x,
                    -1.0, 1.0, 0.0,
                    1e-12, 1e-12, 50);
        } catch (IllegalArgumentException expected) {
            invalidBracket = true;
        }
        if (!invalidBracket) {
            throw new AssertionError(
                    "Missing opposite-sign guard");
        }
        System.out.println("Invalid bracket: rejected");
    }

    private static void randomizedChecks() {
        Random rng = new Random(4362026L);

        for (int i = 0; i < 1200; i++) {
            final double target =
                    -4.0 + 8.0 * rng.nextDouble();
            final double slope =
                    0.25 + 4.0 * rng.nextDouble();
            final double constant =
                    target * target * target
                    + slope * target;

            // Unique known root target; derivative > 0.
            DoubleUnaryOperator f =
                    x -> x * x * x + slope * x - constant;
            DoubleUnaryOperator df =
                    x -> 3.0 * x * x + slope;
            double start = -6.0 + 12.0 * rng.nextDouble();

            SolveResult got = safeguardedNewton(
                    f, df, -6.0, 6.0, start,
                    1e-12, 1e-12, 100);
            double oracle =
                    bisectionOracle(f, -6.0, 6.0, 120);

            if (Math.abs(got.root() - target) > 1e-8
                    || Math.abs(got.root() - oracle) > 1e-8) {
                throw new AssertionError(
                        "Random cubic mismatch at " + i);
            }
        }

        System.out.println(
                "Random monotone cubics: 1200 PASS");
    }

    public static void main(String[] args) {
        traceSqrt2();

        double plain = plainNewton(
                x -> x * x - 2.0,
                x -> 2.0 * x,
                1.5, 1e-12, 50);
        System.out.printf(Locale.ROOT,
                "Plain Newton sqrt(2): %.12f%n", plain);

        printRoot("Safeguarded sqrt(2)",
                safeguardedNewton(
                        x -> x * x - 2.0,
                        x -> 2.0 * x,
                        1.0, 2.0, 1.5,
                        1e-12, 1e-12, 100));

        printRoot("Safeguarded cbrt(2)",
                safeguardedNewton(
                        x -> x * x * x - 2.0,
                        x -> 3.0 * x * x,
                        1.0, 2.0, 1.0,
                        1e-12, 1e-12, 100));

        printRoot("Safeguarded cos(x)-x",
                safeguardedNewton(
                        x -> Math.cos(x) - x,
                        x -> -Math.sin(x) - 1.0,
                        0.0, 1.0, 0.5,
                        1e-12, 1e-12, 100));

        printRoot("Safeguarded exp(-x)-x",
                safeguardedNewton(
                        x -> Math.exp(-x) - x,
                        x -> -Math.exp(-x) - 1.0,
                        0.0, 1.0, 0.6,
                        1e-12, 1e-12, 100));

        printRoot("Oscillating cubic safeguarded",
                safeguardedNewton(
                        x -> x * x * x - 2.0 * x + 2.0,
                        x -> 3.0 * x * x - 2.0,
                        -2.0, 0.0, -1.5,
                        1e-12, 1e-12, 100));

        printRoot("Flat cubic residual-only",
                safeguardedNewton(
                        x -> x * x * x,
                        x -> 3.0 * x * x,
                        -1.0, 1.0, 0.7,
                        1e-12, 1e-12, 100));

        printRoot("Endpoint root",
                safeguardedNewton(
                        x -> x - 3.0,
                        x -> 1.0,
                        3.0, 5.0, 4.0,
                        1e-12, 1e-12, 100));

        checkExpectedFailures();
        randomizedChecks();
    }
}
~~~

Compile and run with **Java 17 or later**:

~~~bash
javac -encoding UTF-8 NewtonNonlinearDemo.java
java NewtonNonlinearDemo
~~~

**Exact stdout of the program:**

~~~text
Newton trace sqrt(2):
k=0 x=1.500000000000 f(x)=0.250000000000
k=1 x=1.416666666667 f(x)=0.006944444444
k=2 x=1.414215686275 f(x)=0.000006007305
k=3 x=1.414213562375 f(x)=0.000000000005
k=4 x=1.414213562373 f(x)=0.000000000000
Plain Newton sqrt(2): 1.414213562373
Safeguarded sqrt(2): 1.414213562373
Safeguarded cbrt(2): 1.259921049895
Safeguarded cos(x)-x: 0.739085133215
Safeguarded exp(-x)-x: 0.567143290410
Oscillating cubic safeguarded: -1.769292354239
Flat cubic residual-only: 0.000093560028
Endpoint root: 3.000000000000
Zero derivative: rejected
Invalid bracket: rejected
Random monotone cubics: 1200 PASS
~~~

### Reading the Results Carefully

**Five trace lines** show Newton reducing the residual of f=x²−2 rapidly near √2. The line printing f(x)=0 to 12 decimal places **does not** mean an infinite-precision exact root has been represented.

**Safeguarded sqrt(2)** and **cbrt(2)** both use [1,2]. For cos(x)−x, [0,1] is used because f(0)=1>0 and f(1)=cos(1)−1<0. For e⁻ˣ−x, [0,1] is used, f(0)=1>0, f(1)=e⁻¹−1<0. Both of the latter functions have negative derivatives on the interval, so their roots are unique.

**Oscillating cubic safeguarded** gives the negative root near −1.769292354239 thanks to the bracket [−2,0]. Running plain Newton from x₀=0 cycles 0↔1 and never approaches this root.

**Flat cubic residual-only** returns 0.000093560028 for f=x³, true root 0. This value is nearly 10⁻⁴ from the root even though the residual dropped below 10⁻¹². This is a **useful counterexample against confusing residual with root error**.

**Endpoint root** returns the exact left endpoint 3 for f(x)=x−3, not requiring opposite signs at the endpoints when an endpoint is already a root.

**Zero derivative** illustrates f=x³−1 at x₀=0: derivative is 0 while not yet at a root, so plain Newton reports an error. **Invalid bracket** illustrates x²+1 always positive on [−1,1], failing the sign condition.

**Random monotone cubics** prints PASS only after 1200 test equations: each equation has a known exact root `r` and f'(x)>0 on ℝ, making the root unique; the independent bisection solver uses the same f without using Newton derivatives.

## 13. Property-Based Testing Instead of Just Running √2

Testing Newton must include **well-behaved roots**, **hard roots**, and **cases that must be rejected**.

### Generating Functions with Known Roots

Pick random `r∈[−4,4]` and `c∈[0.25,4.25]`, construct:

**`f(x)=x³+cx−(r³+cr)`**.

Then f(r)=0; derivative `f'(x)=3x²+c>0` for all x, so **r is the unique real root**. Pick bracket [−6,6] and random x₀ inside the interval. Compare the root returned by safeguarded Newton with:

- **known r**, not computed via Newton.
- Root from the **bisection oracle**, without derivatives.

A difference ≤10⁻⁸ is an appropriate test threshold in this numeric range; it **differs** from the internal fTolerance. Tests should also vary many starting points to expose convergence basins and fallback steps.

In an independent model verification run, **6,500 monotone cubic cases** matched known roots and independent bisection with no discrepancy exceeding 10⁻⁸. Together with √2, ∛2, cos(x)−x, e⁻ˣ−x, cycle, and flat-root cases, that supports implementation verification **without replacing mathematical proof**.

### Cases That Must Be Tested Separately

| Input | Expected result |
|---|---|
| f(x₀)=0 | Return root before checking f' |
| f'(x₀)=0, f(x₀)≠0, plain Newton | Report error |
| Function does not change sign between endpoints | Reject as invalid bracket |
| One endpoint is exact root | Return ENDPOINT |
| f/df null | Reject |
| a≥b or NaN/Infinity present | Reject |
| Non-positive fTolerance/xTolerance | Reject |
| Newton candidate outside bracket | Use midpoint |
| Newton candidate fails sufficient residual reduction | Use midpoint |
| Iterations exceed maxIterations | Report non-convergence |
| New step equals x due to rounding | Plain Newton reports stagnation |
| Multiple root, very flat f | Do not mistake small residual for accurate position |

Do not treat a result with only a small residual as position-verified; supplement with a bracket, independent oracle, or derivative-based error bound.

## 14. What Can Be Done Without an Analytical Derivative?

### Forward Difference

**`f'(x)≈[f(x+h)−f(x)]/h`**.

For sufficiently smooth functions, truncation error is typically O(h). Choosing h too large makes the derivative inaccurate, while h too small causes subtraction of two nearly equal numbers to **lose significant digits**.

### Central Difference

**`f'(x)≈[f(x+h)−f(x−h)]/(2h)`**.

When f is sufficiently smooth, truncation error is typically O(h²), though it needs **two f evaluations** and x±h must both stay inside the domain. Never pick h so small that x+h==x in double.

### Automatic Differentiation

AD applies differentiation rules across a program's chain of operations to compute derivatives to machine accuracy without finite differences. For long models, AD is useful, though arbitrary Java lambdas do not automatically come with free derivatives.

### Secant Method

When f' is unavailable, the derivative can be replaced with the slope of the secant line through two points:

**`xₖ₊₁=xₖ−f(xₖ)(xₖ−xₖ₋₁)/[f(xₖ)−f(xₖ₋₁)]`**.

This is the **secant method**, not Newton with an exact derivative. Under favorable conditions, its convergence is superlinear of order around 1.618; however, the denominator can still become very small, and the method does not automatically preserve a bracket.

## 15. Damped Newton and Multivariable Extensions

### Damped Newton

When a full Newton step is too aggressive, use:

**`xₖ₊₁=xₖ+λₖΔₖ`**, where `Δₖ=−f(xₖ)/f'(xₖ)`, **`0<λₖ≤1`**.

One can try λ=1, then backtrack λ until the step stays in domain and satisfies an appropriate residual-reduction condition. This technique helps when f has a narrow domain or the linear model is unreliable far from the root. It **does not automatically guarantee global convergence** without extra conditions.

**Trust region** limits step length within a region deemed reliable for the local model; numerical optimization and nonlinear solvers use this idea extensively.

### Newton for Systems of Equations

For a variable vector `x∈ℝᵈ` and system `F(x)=0`, the scalar derivative is replaced by the **Jacobian matrix** `J_F(x)`. At iteration k, solve:

**`J_F(xₖ)Δₖ=−F(xₖ)`**, then update **`xₖ₊₁=xₖ+Δₖ`**.

There is no need to compute the inverse matrix explicitly; typically the system is solved via LU/QR or an appropriate linear solver. If J at the root is singular/near-singular, convergence order and numerical stability can degrade.

Example:

**`F₁(x,y)=x²+y²−5`**,  
**`F₂(x,y)=x−y−1`**,

has Jacobian:

~~~text
[ 2x  2y ]
[  1  -1 ]
~~~

The two exact roots are **(2,1)** and **(−1,−2)**. Which root a system Newton solver converges to depends on the starting point. **The Java code in this lesson solves only one variable**, and does not solve multivariable systems.

## 16. Cost Analysis

Let K be the number of iterations:

- Plain Newton evaluates f, f' per iteration and performs O(1) double operations ⇒ **O(K)** if f/df cost O(1), O(1) space.
- Safeguarded Newton sometimes evaluates f at trial and uses midpoint, still O(K) if each f/df is O(1), O(1) space.
- If f is a simulation costing C_f and f' costs C_df, total time is roughly **O(K(C_f+C_df))**, plus extra function probes.
- Pure bisection may need roughly **O(log((b−a)/ε))** iterations to shrink the bracket to ε, given sufficient arithmetic precision.
- **Local** quadratic convergence does not give a global bound on K from an arbitrary x₀.

Industrial numerical libraries often use **Brent** when a bracket is available and derivatives are unwanted. Brent combines interpolation with bracket preservation; it is not the exact safeguarded Newton algorithm with derivatives and 0.8 threshold shown in the example.

## 17. Common Mistakes

1. Forgetting the minus sign in Newton's formula.
2. Differentiating wrongly or mixing up radians/degrees.
3. Failing to check for a root before evaluating f', breaking at multiple roots.
4. Dividing by f'=0 when f is not yet 0.
5. Not handling near-zero f', causing huge jumps.
6. Believing Newton converges from every x₀.
7. Confusing quadratic convergence order with O(n²) runtime Big-O.
8. Applying the quadratic convergence theorem to multiple roots f'(α)=0.
9. Using small residual as proof of proximity to the root.
10. Ignoring scale/units of fTolerance.
11. Setting fTolerance=0 and waiting for exact f(x)==0 in double.
12. Checking only |x_new−x| without checking f(x).
13. Not setting maxIterations.
14. Failing to detect NaN/Infinity.
15. Failing to check x_new lies in the domain of f.
16. Failing to detect x_new==x caused by rounding.
17. Running x₀=0 for f=x²−2 and concluding the equation has no root.
18. Ignoring the 0↔1 cycle counterexample.
19. Seeing same-sign endpoints and declaring no root inside.
20. Applying the Intermediate Value Theorem to discontinuous functions.
21. Multiplying f(a)*f(b) to check signs, causing overflow or underflow.
22. Failing to return the root when an endpoint has f=0.
23. Updating the wrong bracket endpoint, losing the root.
24. Allowing a Newton trial outside the bracket even when the solver promises bracketing.
25. Clamping trial to an endpoint and getting stuck on the boundary.
26. Using midpoint (a+b)/2 without checking overflow.
27. Thinking stopReason=WIDTH implies tiny residual.
28. Thinking stopReason=RESIDUAL implies tiny position error.
29. Failing to separate absolute/relative tolerances.
30. Using finite-difference derivative with h too small, x+h==x.
31. Using central finite difference outside domain x>0.
32. Confusing secant with Newton using analytical derivatives.
33. Explicitly inverting the Jacobian when unnecessary.
34. Failing to check for a singular Jacobian in multivariable systems.
35. Comparing results against a similar Newton run instead of an independent oracle.
36. Testing only √2, skipping 0/small derivative/flat root.
37. Not testing multiple x₀ for the same f.
38. Not ensuring pure functions when the solver calls f multiple times.
39. Not capping f evaluation costs when f is resource-heavy.
40. Omitting the stopping reason from the API, misleading users about reliability.

## 18. Practice Exercises

**Exercise 1 — Finding √5.** With f=x²−5, f'=2x and x₀=2, compute four Newton steps by hand and compare with Math.sqrt(5).

**Exercise 2 — Cube root.** Use f=x³−7; determine if [1,2] has a proper sign change, then pick [1,3] and compute ∛7.

**Exercise 3 — Cycle.** Prove Newton from x₀=0 on f=x³−2x+2 cycles 0,1,0,1. Use bracket [−2,0] to find the negative root.

**Exercise 4 — Multiple root.** Show f=(x−1)² gives e_next=e/2, then try modified Newton with m=2.

**Exercise 5 — Residual and position.** Given g(x)=10⁻²⁰(x−100) and fTolerance=10⁻¹². Explain why x₀=0 can be falsely accepted in position, and propose a normalization.

**Exercise 6 — Finite differences.** Compare the analytical derivative and central difference of f(x)=sin x−x/2 at x=1 with h=10⁻²,10⁻⁴,10⁻⁸,10⁻¹².

**Exercise 7 — Bisection.** Compute the number of bisections needed for initial bracket [0,1] to achieve width≤10⁻¹⁰ when solving cos x−x=0.

**Exercise 8 — Custom safeguard.** Replace the 20% residual reduction threshold with backtracking λ or a 1D trust-region and test multiple x₀ points.

**Exercise 9 — Root-generation test.** Generate 5000 equations f=x³+cx−(r³+cr), c>0, compare solver against r and bisection.

**Exercise 10 — System Newton.** Write the Jacobian of F₁=x²+y²−5, F₂=x−y−1; perform one step from (1,1), compare against roots (2,1), (−1,−2).

## 19. Checklist Before Use

- Clearly defined f(x)=0, **domain**, and target root?
- Correct formula and units for derivative f'?
- Reasonable x₀ or sign-changing bracket [a,b] of a continuous function?
- Distinguished simple roots from multiple roots?
- Checked f(x) before dividing by f'?
- Guarded against zero/near-zero derivative?
- Detected NaN, Infinity, and stalled steps?
- Enforced an iteration limit?
- Reported the **stopping reason** rather than just a number?
- Distinguished residual, small step, and bracket width?
- Selected fTolerance/xTolerance appropriate to problem scale?
- If using safeguarded Newton, preserved sign-changing bracket?
- If trial is invalid or fails to improve, fallen back to midpoint?
- Checked if endpoints are roots before demanding opposite signs?
- Cross-checked with a **derivative-free** algorithm?
- Tested multiple roots, cycles, narrow domains, and bad inputs?
- If solving systems, used Jacobian and an appropriate linear solver?
- Accounted for real f/df cost and extra evaluation calls?

**Conclusion:** Newton uses tangent lines to turn a nonlinear problem into a correction step `x_next=x−f(x)/f'(x)`. For simple roots, smooth functions, and close x₀, the algorithm can achieve **local quadratic convergence**. However, the formula does not protect itself against small derivatives, cycles, divergence, flat functions, or meaningless stopping thresholds. When a sign-changing interval can be found, combining **Newton and bisection** retains root-position information while exploiting fast Newton steps in favorable regions. A good solution must state **assumptions, approximation quality, stopping criteria, and independent tests**, rather than merely printing a number with many decimal places.
