# Checking Residuals, Sensitivity, and Apparent False Convergence

> **Topic:** Computer Science Algorithms → **Numerical Algorithms**.  
> **Goal:** Do not conclude a numerical solution is accurate merely because the residual is small or the iteration step is zero. This lesson distinguishes **solution error**, **residual**, **backward error**, and **conditioning**; explains false convergence caused by multiple roots, digit-losing calculations, floating-point arithmetic, discontinuous equations, wrong branches, and ill-conditioned linear systems. Practice with diagnostics, bracketed bisection, safeguarded Newton, independent testing, and **four runnable Java 17 programs**.

## 1. Do Not Look Only at the Word “CONVERGED”

Consider a single-variable equation `f(x)=0` and a machine-returned result `xHat`. A log such as:

```text
iteration=100
residual=1.0e-9
step=0.0
status=CONVERGED
```

is **insufficient** to assert that xHat is close to a root required by the problem. Its residual may be small simply because f's coefficients are tiny; its step may be 0 simply because double cannot represent a smaller step; or f(xHat) may have rounded to 0 due to cancellation.

Before accepting a solution, answer:

1. Does **any root** exist in the domain considered, and did the machine pick the **right branch**?
2. Is the residual computed **stably** and in the right units?
3. Is the problem **sensitive** enough that a small residual still corresponds to a large error?
4. Are iterates approaching a root or merely **stagnating** due to floating point?
5. Is there an **invariant or theorem** bounding the solution error?
6. When inconclusive, does the API return `STAGNATED`, `NONFINITE`, `MAX_ITER` instead of “success”?

This lesson focuses on **postcondition verification** of numerical algorithms. It does not equate “program threw no exception” with “accurate solution”.

### 1.1. Notation

- x* — target mathematical root of `f(x*)=0`.
- x̂ — approximate solution returned by the machine.
- `r=f(x̂)` — mathematical residual; `rHat` — actual residual computed in floating point.
- `e=x̂−x*` — solution error (*forward error*).
- `tolX` — error threshold on variable x; `tolF` — magnitude threshold on f; they can have **different units**.
- For `Ax=b`, x*, x̂ are vectors; `r=b−Ax̂` using an appropriate norm.

In practice x* is usually **unknown**, so `|e|` cannot be computed directly. One needs **error bounds**, oracle solutions, or conditioning assessment to judge reliability.

## 2. Forward Error, Residual, Backward Error

### 2.1. Forward Error — Quality of the Sought Variable

For a scalar solution:

`eAbs=|x̂−x*|`.

If x* is nonzero:

`eRel=|x̂−x*|/|x*|`.

If x*=0, the denominator of eRel is 0 and **relative error by this definition does not exist**. When the root is near 0, absolute thresholds and scaleX must be considered.

### 2.2. Residual — How Well the Equation Is Satisfied

`residual=|f(x̂)|`.

It measures how closely x̂ satisfies **the equation**, not directly the distance to the root. The unit of residual is the output unit of f, not necessarily the unit of x.

If f is multiplied by 10^9, **the solution set does not change**, yet the residual multiplies by 10^9. Hence using an absolute `tolF=1e-10` for all equations regardless of scale is unsound.

### 2.3. Backward Error — Problem Perturbation

One simple interpretation: x̂ is the exact solution of an input problem perturbed by how much?

For `f(x)=0`, set:

`δ=−f(x̂)`.

Then x̂ exactly solves the perturbed equation:

`f(x)+δ=0`.

For a linear system `Ax=b`, residual r=b−Ax̂ gives:

`Ax̂=b−r`.

Thus x̂ is the exact solution of a system whose right-hand side was replaced by b−r. **A small problem perturbation** does not guarantee the solution changed little if the system is **ill-conditioned**.

### 2.4. Non-Interchangeable Metrics

| Metric | Question | Limitation |
|---|---|---|
| Forward error | How far is x̂ from x*? | x* is usually unknown |
| Relative forward error | Error relative to scale of x*? | Undefined when x*=0 |
| Residual | How close is f(x̂) to 0? | Can be small even when error is large |
| Backward error | How much must the problem change for x̂ to be exact? | Does not directly state error when problem is sensitive |
| Error bound | Can an error limit be proven? | Requires assumptions, e.g., bracket/derivative |

## 3. Solution Sensitivity Is a Problem Property

If f is differentiable near a simple root x*, `f'(x*)≠0`, linearization gives:

`f(x̂)≈f'(x*)·(x̂−x*)`.

Hence:

`|x̂−x*|≈|f(x̂)|/|f'(x*)|`.

The smaller the derivative, the more easily a small residual corresponds to a large error. When the derivative is huge, a large residual does not by itself prove large x error.

### 3.1. Error Bound from a Derivative Lower Bound

Suppose f is continuous on the segment joining x̂ and a root x*, and differentiable in its interior. If we know:

`|f'(x)|≥m>0`

for **all x on that segment**, the Mean Value Theorem gives:

`|x̂−x*| ≤ |f(x̂)|/m`.

This is a bound with **explicit assumptions**. Checking `|f'(x̂)|` at just one point does not guarantee it holds as a lower bound across the whole segment. At multiple roots, f' can be 0 right at the root so no m>0 exists on any segment containing it.

### 3.2. Very Flat Function Example

`f(x)=10^-15·(x−1,000,000)`.

Exact root x*=1,000,000. At x̂=0:

`|f(0)|=10^-9`,

yet `|0−1,000,000|=1,000,000`.

A system checking only `|f(x̂)|≤10^-8` will accept a solution **vastly off**. The derivative bound m=10^-15 likewise only gives `e≤10^6`, rightly offering no x precision guarantee.

### 3.3. Very Steep Function Example

`g(x)=10^12·(x−1)`.

At x̂≈1+10^-9, error in x is about 10^-9, while residual is about 10^3. A `tolF=10^-8` will reject it even though x accuracy may fit application requirements.

### 3.4. Condition Number and Scale

Conditioning is a property of the **mapping from data to solution**. Algorithm **stability** is a separate question: does it inflate error unreasonably beyond the problem's inherent sensitivity? One cannot blame “buggy algorithm” purely from large error on an ultra-sensitive problem; yet neither can conditioning excuse skipping postcondition checks.

## 4. Multiple Roots Make Residuals Shrink Faster Than Error

With:

`f(x)=(x−1)²`,

root x*=1 has multiplicity 2 and `f'(1)=0`.

If x̂=1.001, we have:

`|x̂−x*|≈10^-3`,

`|f(x̂)|≈10^-6`.

The residual is **three orders of magnitude** smaller than the error. If `tolF=10^-5` is used and x error <10^-5 is required, a residual-only check will **falsely pass**.

In general near a root of multiplicity m:

`f(x)≈c(x−x*)^m`

⇒ `|x−x*|≈(|f(x)|/|c|)^(1/m)`.

Do not use linear assumptions near a root when f' equals 0.

### 4.1. Even-Multiplicity Roots Need Not Change Sign

On [0,2], `f(x)=(x−1)²` has f(0)=f(2)=1>0 yet still has root 1. Standard bisection requiring **sign change** will reject this interval; that is **not a proof of no root**.

### 4.2. Newton Near a Multiple Root

For f=(x−1)², from x≠1:

`xNew=x−(x−1)²/[2(x−1)]=(x+1)/2`.

Error is only halved per iteration, i.e., linear convergence rather than quadratic. A solver assuming Newton always “doubles correct digits” will misconfigure stopping criteria and budgets.

### 4.3. Multiple Roots and Wrong Branches

`f(x)=(x−2)(x−5)` has two roots. An application requiring x in [4,6] must not accept x≈2 even though its residual is 0. Postconditions must check the **branch or physical domain**, not just f values.

## 5. Linear Systems: Small Residual and Large Error Coexist

Given:

`A=diag(1,10^-12)`,

`b=(1,10^-12)`.

Exact solution `x*=(1,1)`.

Take trial solution `x̂=(1,1000)`:

`Ax̂=(1,10^-9)`,

`r=b−Ax̂=(0,−9.99·10^-10)`.

In the infinity norm `||v||∞=max_i |v_i|`:

`||r||∞=9.99·10^-10`,

yet:

`||x̂−x*||∞=999`.

This is a clear example of **false confidence** from residual-only checks.

### 5.1. Matrix Condition Number

Infinity matrix norm:

`||A||∞=max_i Σ_j |a_ij|`.

For invertible A:

`κ∞(A)=||A||∞·||A^-1||∞`.

In the example, `||A||∞=1` and `A^-1=diag(1,10^12)`, so:

`κ∞(A)=10^12`.

In other words, the problem can amplify data perturbations dramatically along one direction.

### 5.2. Bounding Error from Residual

Since `Ax*=b`, `r=b−Ax̂`:

`A(x*−x̂)=r`,

so:

`||x*−x̂||≤||A^-1||·||r||`.

When b≠0, x*≠0:

`||x*−x̂||/||x*|| ≤ κ(A)·||r||/||b||`.

In the example, the right-hand side is:

`10^12·(9.99·10^-10)/1=999`.

The error bound is **not small**, matching the error of 999.

### 5.3. Normalized Backward Residual

A normwise backward error metric:

`η=||r||/(||A||·||x̂||+||b||)`,

when denominator is nonzero. At x̂=(1,1000):

`η=9.99·10^-10/(1000+1)≈9.980·10^-13`.

η is tiny yet error is huge (999): **backward accuracy** and **forward accuracy** are not the same when κ is large. Do not loosely state “κ·η is always a forward error bound” without specifying conditions and normalization; the bound in 5.2 uses relative residual `||r||/||b||`.

### 5.4. When Checking Ax≈b

A sound workflow:

1. Compute `r=b−Ax̂` stably; if needed, evaluate residual at higher precision than the solve.
2. Record `||r||`, relative residual when b≠0, and normwise backward eta.
3. Estimate or bound κ(A), check rank/invertibility.
4. Verify solution constraints (non-negativity, sum to 1, domain membership...).
5. If κ is large, raise precision or use a more stable method; never promise solution accuracy from residual alone.

For least squares, normal equations `AᵀA` can square κ₂(A) when A has full column rank; QR/SVD is worth considering.

## 6. Java 17 — Diagnosing Residuals and Conditioning

This program includes **known reference solutions** to compare forward errors in the demo. In real problems lacking a known true solution, forward error must be **bounded/estimated**, not computed from a nonexistent truth in code.

Save as **ResidualConditionNumberDemo.java**:

```java
import java.util.Locale;

public class ResidualConditionNumberDemo {
    public static void main(String[] args) {
        double exactRoot = 1_000_000.0;
        double approximation = 0.0;
        double residual = Math.abs(1e-15
                * (approximation - exactRoot));
        double forwardError = Math.abs(approximation - exactRoot);

        System.out.printf(Locale.ROOT,
                "flat |r|=%.3e, |error|=%.1f%n",
                residual, forwardError);
        System.out.println("flat residual pass: "
                + (residual <= 1e-8));
        System.out.println("flat root error pass: "
                + (forwardError <= 1e-8));

        double x1 = 1.0, x2 = 1000.0;
        double b1 = 1.0, b2 = 1e-12;
        double r1 = b1 - x1;
        double r2 = b2 - 1e-12 * x2;
        double rInf = Math.max(Math.abs(r1), Math.abs(r2));
        double eInf = Math.max(Math.abs(x1 - 1.0),
                               Math.abs(x2 - 1.0));

        double aInf = 1.0;
        double inverseInf = 1e12;
        double kappa = aInf * inverseInf;
        double xInf = Math.max(Math.abs(x1), Math.abs(x2));
        double bInf = Math.max(Math.abs(b1), Math.abs(b2));
        double eta = rInf / (aInf * xInf + bInf);
        double forwardBound = kappa * rInf / bInf;

        System.out.printf(Locale.ROOT,
                "linear residual infinity=%.3e%n", rInf);
        System.out.printf(Locale.ROOT,
                "linear forward error infinity=%.1f%n", eInf);
        System.out.printf(Locale.ROOT,
                "linear kappa infinity=%.3e%n", kappa);
        System.out.printf(Locale.ROOT,
                "linear backward eta=%.3e%n", eta);
        System.out.printf(Locale.ROOT,
                "linear forward bound=%.3e%n", forwardBound);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ResidualConditionNumberDemo.java
java ResidualConditionNumberDemo
```

Stdout:

```text
flat |r|=1.000e-09, |error|=1000000.0
flat residual pass: true
flat root error pass: false
linear residual infinity=9.990e-10
linear forward error infinity=999.0
linear kappa infinity=1.000e+12
linear backward eta=9.980e-13
linear forward bound=9.990e+02
```

**Reading the output:** The same small `r` tells us nothing about x error alone. Only by adding conditioning, error bounds, or oracle checks is quality information complete.

## 7. Machine-Computed Residuals Can Also Be Wrong

Same polynomial:

`p(x)=(x−1)²=x²−2x+1`.

Mathematically the two forms are equivalent. Yet in double for `x=1.0+1e-8`:

- Expanded form `x*x−2*x+1` can evaluate to **0.0**.
- Factored form `(x−1)*(x−1)` evaluates to roughly **10^-16**.

This is **catastrophic cancellation**: subtracting nearly equal numbers loses significant digits; small results can be wiped out completely by rounding in terms of magnitude ~1.

### 7.1. Why Is fHat(x)==0 Not Proof That f(x)==0?

A floating-point evaluation can return 0 due to cancellation even when the polynomial's value at the **stored double x** is nonzero. If the stopping condition is merely `f(x)==0.0`, it reports false success. Residual checking needs **stable formulas**, or even an independent computation or higher precision when necessary.

### 7.2. Is Horner Enough?

Horner reduces multiplications for polynomials and is often helpful. Yet near a multiple root, even Horner can suffer cancellation. If a factored product form is known and stable near the root, prefer the factored form for residual checks.

### 7.3. Note on Original Data

`1.0+1e-8` has already been rounded to a double. The factored form only preserves the residual **better at that double value**; it does not recover decimal input error lost prior to evaluation.

## 8. Stable Elementary Functions: expm1 and log1p

For tiny x:

`exp(x)−1` and `log(1+x)` easily lose digits when exp(x) or 1+x rounds too close to 1.

Java provides:

- `Math.expm1(x)`: evaluates `exp(x)−1` more stably near x≈0.
- `Math.log1p(x)`: evaluates `log(1+x)` more stably near x≈0.

With x=10^-12, naive expressions can produce:

`Math.exp(x)-1 ≈ 1.000089×10^-12`,

`Math.log(1+x) ≈ 1.000089×10^-12`.

Whereas the specialized near-zero functions yield around:

`Math.expm1(x) ≈ 1.000000×10^-12`,

`Math.log1p(x) ≈ 1.000000×10^-12`.

A solver using poorly evaluated f can take **wrong Newton steps** because `x−f/f'` directly depends on f's accuracy.

## 9. Java 17 — Checking Residuals via Two Independent Expressions

Save as **StableResidualEvaluationDemo.java**:

```java
import java.util.Locale;

public class StableResidualEvaluationDemo {
    static double expanded(double x) {
        return x * x - 2.0 * x + 1.0;
    }
    static double factored(double x) {
        double d = x - 1.0;
        return d * d;
    }

    public static void main(String[] args) {
        double x = 1.0 + 1e-8;
        double a = expanded(x);
        double b = factored(x);

        System.out.printf(Locale.ROOT,
                "expanded p(x)=%.6e%n", a);
        System.out.printf(Locale.ROOT,
                "factored p(x)=%.6e%n", b);
        System.out.println("expanded reports zero: " + (a == 0.0));
        System.out.println("factored is positive: " + (b > 0.0));

        double delta = 1e-12;
        System.out.printf(Locale.ROOT,
                "exp(delta)-1=%.6e%n", Math.exp(delta) - 1.0);
        System.out.printf(Locale.ROOT,
                "expm1(delta)=%.6e%n", Math.expm1(delta));
        System.out.printf(Locale.ROOT,
                "log(1+delta)=%.6e%n", Math.log(1.0 + delta));
        System.out.printf(Locale.ROOT,
                "log1p(delta)=%.6e%n", Math.log1p(delta));
    }
}
```

Run:

```bash
javac -encoding UTF-8 StableResidualEvaluationDemo.java
java StableResidualEvaluationDemo
```

Stdout:

```text
expanded p(x)=0.000000e+00
factored p(x)=1.000000e-16
expanded reports zero: true
factored is positive: true
exp(delta)-1=1.000089e-12
expm1(delta)=1.000000e-12
log(1+delta)=1.000089e-12
log1p(delta)=1.000000e-12
```

**Significance:** If an oracle uses the exact same expanded formula, it can reproduce the same bug and miss false convergence. Using two expressions with different numerical structures helps diagnose the issue.

## 10. Stopping Due to Floating-Point Stagnation

`double` is a finite format. At 1:

`Math.ulp(1.0)=2.220446049250313e-16`.

Hence:

`1.0+1e-20==1.0`

is true. The mathematical step is nonzero yet the machine cannot represent the new value.

If a solver writes:

```text
if (newX == oldX) return CONVERGED
```

it can call a non-root “converged”. The proper status is normally `STAGNATED` unless a valid error bound has been met.

### 10.1. What Is ULP?

**ULP** (*unit in the last place*) describes spacing between representable floating-point values near x. As |x| grows, spacing generally grows.

`Double.MIN_VALUE` **is not machine epsilon at 1**; it is the smallest positive subnormal number. Use `Math.ulp(x)` or `Math.nextUp(x)` to inspect resolution limits near x.

### 10.2. When Step Is 0 While Residual Remains Nonzero

For example, solving x−2=0 when x=1 is updated by a tiny step of 10^-20. Double returns x=1, residual stays 1. Checking `step==0` alone falsely reports success. Check **residual and step** together, distinguishing lack of progress from meeting the target.

### 10.3. Proper Stopping Is More Than Tolerance

An algorithm must also know when to return:

- `NONFINITE`: NaN/Infinity, invalid function domain.
- `SAME_SIGN`: no opposite-sign bracket, do not infer no root.
- `STAGNATED`: machine has no new representable value.
- `MAX_ITER`: allowed iterations exhausted.
- `WRONG_BRANCH`: x outside application domain.
- `BRACKET_WIDTH`: width bound meets threshold, under proper assumptions.
- `HEURISTIC_CONVERGED`: step and residual meet criteria, **x error not certified**.

## 11. Why Is a Bracket More Valuable Than Residual-Only?

If f is **continuous** on [a,b] and `f(a),f(b)` have opposite signs, the Intermediate Value Theorem guarantees at least one root inside. Bisecting and keeping the opposite-sign half preserves a root-containing bracket **in real arithmetic**.

For midpoint m and a root x* in [a,b]:

`|m−x*|≤(b−a)/2`.

This is a **bracket-based x error bound**, without needing to infer from the residual of a potentially very flat function.

### 11.1. Bisection Step Count

Initial width L0. After k ideal halvings:

`L_k=L0/2^k`.

To have midpoint error ≤ε:

`L_k/2≤ε`

⇒ `k≥ceil(log2(L0/(2ε)))` when L0>2ε.

For example, f(x)=x²−3 on [1,2], pick ε=10^-13. After **43 iterations**, double bisection in the demo attains half-width≤10^-13.

### 11.2. Bracket Must Satisfy Continuity

Counterexample:

`f(x)=1/(x−1)` on [0,2].

f(0)=-1, f(2)=1, opposite signs yet **no root exists** because f is undefined at 1. Midpoint 1 produces Infinity. A proper algorithm returns `NONFINITE` instead of treating this as a root.

### 11.3. SAME_SIGN Does Not Mean No Root

f(x)=(x−1)² on [0,2] has root 1 yet both endpoints are positive. Standard bisection rejects for lacking a **sign-change certificate**; it must not issue a no-root verdict.

### 11.4. Adjacent Midpoints

When a and b are adjacent doubles, `a+(b−a)/2` can round to a or b. If the bracket has not met tolerance, return `STAGNATED` or switch precision; never loop infinitely.

### 11.5. Note on Machine Certification

The bracket midpoint bound is a **mathematical theorem** when f is continuous and endpoint signs are accurate. If double evaluation of f produces a wrong sign, the stored “bracket” may no longer enclose a root. Strict certification requires controlled sign evaluation, such as directed-rounding interval arithmetic.

## 12. Java 17 — Bisection with Multiple Stopping Statuses

Save as **ResidualBracketValidationDemo.java**:

```java
import java.util.Locale;
import java.util.function.DoubleUnaryOperator;

public class ResidualBracketValidationDemo {
    enum Status {
        BRACKET_WIDTH, FLOATING_ZERO, SAME_SIGN,
        NONFINITE, STAGNATED, MAX_ITER
    }

    record Result(Status status, double x, double a, double b,
                  int iterations, double residual) {
        double halfWidth() {
            return (b - a) / 2.0;
        }
    }

    static Result solve(DoubleUnaryOperator f, double a, double b,
                        double tolerance, int maxIter) {
        if (!Double.isFinite(a) || !Double.isFinite(b)
                || !(a < b) || !Double.isFinite(b - a)
                || !Double.isFinite(tolerance) || tolerance <= 0
                || maxIter <= 0) {
            throw new IllegalArgumentException("Invalid parameters");
        }

        double fa = f.applyAsDouble(a);
        double fb = f.applyAsDouble(b);
        if (!Double.isFinite(fa) || !Double.isFinite(fb)) {
            return new Result(Status.NONFINITE, Double.NaN,
                              a, b, 0, Double.NaN);
        }
        if (fa == 0.0) {
            return new Result(Status.FLOATING_ZERO, a, a, a, 0, 0);
        }
        if (fb == 0.0) {
            return new Result(Status.FLOATING_ZERO, b, b, b, 0, 0);
        }
        if ((fa > 0) == (fb > 0)) {
            return new Result(Status.SAME_SIGN, Double.NaN,
                              a, b, 0, Double.NaN);
        }

        for (int i = 1; i <= maxIter; i++) {
            double mid = a + (b - a) / 2.0;
            if (mid == a || mid == b) {
                return new Result(Status.STAGNATED, mid,
                                  a, b, i, Math.abs(f.applyAsDouble(mid)));
            }
            double fm = f.applyAsDouble(mid);
            if (!Double.isFinite(fm)) {
                return new Result(Status.NONFINITE, mid,
                                  a, b, i, Double.NaN);
            }
            if (fm == 0.0) {
                return new Result(Status.FLOATING_ZERO, mid,
                                  mid, mid, i, 0.0);
            }
            if ((fa > 0) == (fm > 0)) {
                a = mid;
                fa = fm;
            } else {
                b = mid;
                fb = fm;
            }

            if ((b - a) / 2.0 <= tolerance) {
                double root = a + (b - a) / 2.0;
                return new Result(Status.BRACKET_WIDTH, root,
                        a, b, i, Math.abs(f.applyAsDouble(root)));
            }
        }
        double root = a + (b - a) / 2.0;
        return new Result(Status.MAX_ITER, root,
                a, b, maxIter, Math.abs(f.applyAsDouble(root)));
    }

    public static void main(String[] args) {
        DoubleUnaryOperator square = x -> x * x - 3.0;
        Result good = solve(square, 1.0, 2.0, 1e-13, 200);
        System.out.printf(Locale.ROOT,
                "sqrt3 estimate=%.12f%n", good.x());
        System.out.println("sqrt3 status=" + good.status());
        System.out.println("sqrt3 iterations=" + good.iterations());
        System.out.println("sqrt3 halfWidth pass="
                + (good.halfWidth() <= 1e-13));
        System.out.println("sqrt3 residual pass="
                + (good.residual() <= 1e-11));

        Result jump = solve(x -> 1.0 / (x - 1.0),
                            0.0, 2.0, 1e-13, 200);
        System.out.println("discontinuity status=" + jump.status());

        Result even = solve(x -> (x - 1.0) * (x - 1.0),
                            0.0, 2.0, 1e-13, 200);
        System.out.println("even root bracket status=" + even.status());

        double next = Math.nextUp(1.0);
        double halfUlp = Math.ulp(1.0) / 2.0;
        Result tiny = solve(x -> (x - 1.0) - halfUlp,
                            1.0, next, 1e-20, 200);
        System.out.println("adjacent doubles status=" + tiny.status());

        Result budget = solve(square, 1.0, 2.0, 1e-13, 2);
        System.out.println("short budget status=" + budget.status());
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 ResidualBracketValidationDemo.java
java ResidualBracketValidationDemo
```

Stdout:

```text
sqrt3 estimate=1.732050807569
sqrt3 status=BRACKET_WIDTH
sqrt3 iterations=43
sqrt3 halfWidth pass=true
sqrt3 residual pass=true
discontinuity status=NONFINITE
even root bracket status=SAME_SIGN
adjacent doubles status=STAGNATED
short budget status=MAX_ITER
```

**Important:** `FLOATING_ZERO` only guarantees that **double evaluation** equals 0, not a proof that mathematical f equals 0. `BRACKET_WIDTH` carries an error-bound meaning under **assumptions of continuous f and reliable bracket signs**.

## 13. Newton Can Loop Forever Without Reaching a Root

Newton updates:

`xNew=x−f(x)/f'(x)`.

Near a sufficiently smooth simple root with a good seed, it is very fast. Yet:

- If f'=0, division is impossible.
- If f' is near 0, the step can be huge and leave the domain.
- If the equation has multiple roots, the seed may lead to the wrong branch.
- If rounding makes xNew==x, that is no proof of an accurate root.
- If a cycle occurs, iterations climb without reducing error.

### 13.1. Cycle 0↔1

Consider:

`f(x)=x³−2x+2`, `f'(x)=3x²−2`.

From x0=0:

`f(0)=2`, f'(0)=-2 ⇒ x1=1.

From x1=1:

`f(1)=1`, f'(1)=1 ⇒ x2=0.

The sequence goes `0→1→0→1...`. Merely checking maxIter and labeling it `CONVERGED` would be false reporting.

### 13.2. Safeguarding with a Bracket

Given a valid sign-changing bracket [a,b], a safeguarded variant:

1. Compute fx, check finiteness.
2. Use the sign of fx to **update the bracket**.
3. Compute the Newton step if derivative is finite and nonzero.
4. If the step leaves the bracket, is non-finite, or does not change x, pick **midpoint**.
5. If no double candidate differs from both endpoints, return `STAGNATED`.
6. Practical success only when **both residual and step** meet reasonable thresholds.
7. If bracket width is narrow enough, return `BRACKET_WIDTH` with bisection's root-preservation assumptions.

Using `residualOK && stepOK` is safer than `residualOK || stepOK` as a heuristic check, yet **still does not prove** small forward error when f is ill-conditioned.

### 13.3. Thresholds Must Match Scale

An illustrative step check for dimensionless x:

`stepLimit=absXTol+relXTol·max(1,|x|)`.

This is not a mandatory rule for all quantities with units. Tol for f must be designed specifically around **f's units** and reference residual magnitude.

## 14. Java 17 — Oscillating Newton and Safeguarded Newton

The program below compares two algorithms: plain Newton from x0=0 on f=x³−2x+2 enters a cycle; safeguarded Newton finds the real root of x³−x−1 in [0,2] and forces one initial fallback because Newton's step from x0=0 jumps to -1, outside the bracket.

Save as **GuardedNewtonDiagnosticsDemo.java**:

```java
import java.util.Locale;
import java.util.function.DoubleUnaryOperator;

public class GuardedNewtonDiagnosticsDemo {
    enum Status {
        HEURISTIC_CONVERGED, FLOATING_ZERO, BRACKET_WIDTH,
        STAGNATED, MAX_ITER, NONFINITE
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
                || fa == 0.0 || fb == 0.0
                || ((fa > 0) == (fb > 0))) {
            throw new IllegalArgumentException("Need sign bracket");
        }

        int fallbacks = 0;
        for (int i = 1; i <= maxIter; i++) {
            double fx = f.applyAsDouble(x);
            if (!Double.isFinite(fx)) {
                return new Result(Status.NONFINITE, x, Double.NaN,
                                  i, fallbacks);
            }
            if (fx == 0.0) {
                return new Result(Status.FLOATING_ZERO, x, 0.0,
                                  i, fallbacks);
            }

            if ((fa > 0) == (fx > 0)) {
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
            if (candidate == a || candidate == b || candidate == x) {
                return new Result(Status.STAGNATED, x, Math.abs(fx),
                                  i, fallbacks);
            }

            double step = Math.abs(candidate - x);
            x = candidate;
            double newF = f.applyAsDouble(x);
            if (!Double.isFinite(newF)) {
                return new Result(Status.NONFINITE, x, Double.NaN,
                                  i, fallbacks);
            }

            double stepLimit = absXTol
                    + relXTol * Math.max(1.0, Math.abs(x));
            if (Math.abs(newF) <= fTol && step <= stepLimit) {
                return new Result(Status.HEURISTIC_CONVERGED, x,
                        Math.abs(newF), i, fallbacks);
            }
            if ((b - a) / 2.0 <= stepLimit) {
                double mid = a + (b - a) / 2.0;
                return new Result(Status.BRACKET_WIDTH, mid,
                        Math.abs(f.applyAsDouble(mid)), i, fallbacks);
            }
        }
        return new Result(Status.MAX_ITER, x,
                Math.abs(f.applyAsDouble(x)), maxIter, fallbacks);
    }

    public static void main(String[] args) {
        DoubleUnaryOperator badF = x -> x*x*x - 2.0*x + 2.0;
        DoubleUnaryOperator badDf = x -> 3.0*x*x - 2.0;
        double x0 = 0.0;
        double x1 = x0 - badF.applyAsDouble(x0)
                              / badDf.applyAsDouble(x0);
        double x2 = x1 - badF.applyAsDouble(x1)
                              / badDf.applyAsDouble(x1);
        System.out.printf(Locale.ROOT,
                "naive cycle: %.1f -> %.1f -> %.1f%n",
                x0, x1, x2);

        DoubleUnaryOperator f = x -> x*x*x - x - 1.0;
        DoubleUnaryOperator df = x -> 3.0*x*x - 1.0;
        Result result = solve(f, df, 0.0, 2.0, 0.0,
                              1e-12, 1e-12, 1e-12, 100);

        System.out.printf(Locale.ROOT,
                "guarded root=%.12f%n", result.x());
        System.out.println("guarded status=" + result.status());
        System.out.println("guarded iterations=" + result.iterations());
        System.out.println("guarded fallbacks=" + result.fallbacks());
        System.out.println("guarded residual pass="
                + (result.residual() <= 1e-12));

        double stopped = 1.0 + 1e-20;
        System.out.println("floating step stopped="
                + (stopped == 1.0));
        System.out.println("nonzero residual at 1 for x-2="
                + (Math.abs(1.0 - 2.0) == 1.0));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 GuardedNewtonDiagnosticsDemo.java
java GuardedNewtonDiagnosticsDemo
```

Stdout:

```text
naive cycle: 0.0 -> 1.0 -> 0.0
guarded root=1.324717957245
guarded status=HEURISTIC_CONVERGED
guarded iterations=7
guarded fallbacks=1
guarded residual pass=true
floating step stopped=true
nonzero residual at 1 for x-2=true
```

**Important:** `HEURISTIC_CONVERGED` reports a practical criterion; it does not mean a 12-digit exact root is certified. With other seeds, the solver may return `BRACKET_WIDTH`, `FLOATING_ZERO`, or `STAGNATED` near the root. **STAGNATED is not a PASS** unless an independent error check meets requirements.

## 15. Secant, Fixed-Point Iteration, and Iterative Linear Solvers

### 15.1. Secant

Secant needs no analytical derivative:

`x(k+1)=x_k−f(x_k)(x_k−x(k−1))/(f(x_k)−f(x(k−1)))`.

If the denominator is small due to two close f values, the step can blow up. Must check finiteness, valid domain, residual, and progress. Secant does not preserve a bracket without added safeguards.

### 15.2. Fixed Point

With `x_new=g(x_old)`, a small step is error evidence only under **special assumptions**. For instance, if g is a contraction on an invariant interval I with constant `q<1`, then in real arithmetic:

`|x_n−x*|≤q/(1−q)·|x_n−x(n−1)|`.

If q≥1, I is not invariant, or the step is 0 due to rounding, never use this bound to certify error.

### 15.3. Jacobi/Gauss–Seidel and Linear Systems

Iterative solvers for Ax=b can exhibit small iterate changes before residuals converge; or small residuals on ill-conditioned systems while error remains large. Beyond step norms, measure `||b−Ax̂||`, conditioning, and **preconditioning** goals per problem.

### 15.4. Iterative Refinement

An extra system `AΔx=r` can be solved to refine x̂. Effectiveness depends on κ(A), solve quality, and residual accuracy, typically computing residuals at higher precision. **Never** claim refinement always rescues a near-singular system.

## 16. How to Choose Scale-Appropriate Stopping Criteria

A common structure is:

`stepOK: |xNew−xOld|≤absXTol+relXTol·scaleX`;

`residualOK: |fHat(xNew)|≤absFTol+relFTol·scaleF`.

Scales must be meaningful:

- `scaleX` carries units of x; in dimensionless examples commonly `max(1,|x|)`.
- `scaleF` carries units of f; can come from input scale, expected output, or system norm.
- If the root is near 0, `absXTol` is required since relative-only breaks down.
- If f is scaled by a constant, `fTol` must adjust accordingly when scale invariance is desired.
- If measurement models carry noise, running more iterations cannot create precision absent from the data.

**OR conditions are dangerous:** `stepOK || residualOK` accepts false convergence if either check is fooled. Using AND is safer for **heuristics**; yet if f is very flat, both small step and small residual still fail to ensure small x error, so check conditioning/intervals when needed.

## 17. Decision Tree for Diagnosing a Suspicious Result

```text
Is target root/valid domain defined?
  No  -> identify branch, check domain first
  Yes -> is xHat inside domain?
           No  -> WRONG_BRANCH
           Yes -> is fHat(xHat) finite?
                    No  -> NONFINITE
                    Yes -> is residual stable and properly scaled?
                             No  -> UNRELIABLE_RESIDUAL
                             Yes -> is there a proven error bound?
                                      Yes and bound<=tolX -> CERTIFIED
                                      No  -> check condition, step, residual
                                               Both met -> HEURISTIC
                                               Step unchanged -> STAGNATED
                                               Over budget -> MAX_ITER
```

This is a **diagnostic** structure, not a universal solver. Depending on the algorithm, `SAME_SIGN`, `DIVERGED`, `INVALID_DOMAIN` also need distinct statuses.

### 17.1. What Data Should the Returned Status Include?

`Result {estimate, status, residual, step, iterations, bracket, errorBound, conditionEstimate, evaluations}`.

Not every field is needed in every algorithm, yet callers should know **why** it stopped. A lone `double` without status cannot distinguish success from budget exhaustion.

### 17.2. Distinguishing Certification from Testing

Testing 5,000 cases with reference roots catches implementation bugs, **without proving** a method always converges on all inputs. For discontinuous f or adversarial inputs, mathematical hypotheses may not hold.

## 18. Independent Oracles and Metamorphic Checks

### 18.1. Equations with Known Roots

Generate:

`f(x)=s(x−r)` with nonzero s.

The exact root is r. Use bracket `[r−3,r+2]`, check the solver keeps r bracketed and the midpoint stays near r within halfWidth. Vary positive s, negative s, and magnitudes.

### 18.2. Square Roots

Generate A>0, f(x)=x²−A. The double oracle is `Math.sqrt(A)`. Using bracket `[0,high]` with high above √A and continuous f, bisection must narrow onto the positive root.

### 18.3. Exponentials and Logs

Generate `T=exp(r)`, solve `exp(x)−T=0`, compare root with `log(T)`. Near T≈1 use `expm1/log1p` to reduce cancellation.

### 18.4. Testing Newton Solvers

Pick f=x³−x−1 with real root ≈1.324717957244746. Try many seeds in [0,2] while **not forcing every seed to return the exact same status**. Some seeds may hit `STAGNATED` right beside the root due to double limits; still label honestly, verify x and residual against an independent oracle for diagnostics. Never rewrite `STAGNATED` into `HEURISTIC_CONVERGED`.

### 18.5. Scale Transformation Checks

Multiplying f by c≠0 leaves roots unchanged. If scaling c flips a residual-only verdict, revisit tolF selection. For linear systems, test row scaling and normwise backward error.

### 18.6. Comparing Two Residual Formulations

For p(x)=(x−1)², compare:

- `(x−1)*(x−1)`;
- `x*x−2*x+1`.

If the two differ substantially in relative terms, warn of cancellation. BigDecimal/intervals with exact input preservation can supplement when needed.

## 19. Edge Cases Table

| Situation | Proper interpretation |
|---|---|
| f=10^-15(x−10^6), x̂=0 | Tiny residual, huge error |
| f=10^12(x−1), x̂≈1+10^-9 | Large residual, error can be small |
| f=(x−1)² near 1 | Quadratic residual, linear error |
| f=(x−1)² on [0,2] | SAME_SIGN yet root exists |
| f=(x−2)(x−5) | Two roots, must select right branch |
| p=x²−2x+1 near 1 | Expanded form can return false 0 |
| exp(x)−1, log(1+x) for tiny x | Use expm1/log1p |
| A=diag(1,10^-12), x̂=(1,1000) | Residual≈10^-9, error 999 |
| κ(A)≈10^12 | Small backward error insufficient for forward error |
| 1+1e-20 in double | Unchanged despite mathematical step |
| Adjacent doubles bracketing a real root | STAGNATED, not self-certified |
| f=1/(x−1) on [0,2] | Sign change across discontinuity, no root |
| f=x²−3 on [1,2] | Bisection has bracket-based bound |
| Newton x³−2x+2 seed 0 | Cycle 0↔1 |
| Newton derivative 0 | Do not divide; fallback |
| f/df returns NaN/Infinity | NONFINITE or invalid-domain |
| Very small maxIter | MAX_ITER |
| Root near 0 | Do not use relative-only |
| High data noise | Tiny residual does not improve physical accuracy |

## 20. Pitfalls Causing False Convergence

### Pitfall 1 — Looking Only at Small Residual

A flat function can give residual 10^-9 when x error is 10^6.

### Pitfall 2 — Looking Only at Small Step

The step can be small due to rounding or clamping.

### Pitfall 3 — Using residualOK OR stepOK

One fooled check still marks status as success.

### Pitfall 4 — Calling fHat(x)==0 a Mathematical Root

Floating-point evaluation can hit 0 due to cancellation.

### Pitfall 5 — Failing to Check Multiple Roots

Residuals shrink faster than error; derivative at the root can be 0.

### Pitfall 6 — Failing to Check the Right Branch

Another root still gives 0 residual yet lies outside the required domain.

### Pitfall 7 — Using Absolute fTol for Every Scale

Multiplying f by a factor leaves roots unchanged while shifting residuals.

### Pitfall 8 — Using Derivative at One Point as an Interval Bound

Error bounds need `|f'|≥m>0` across the whole relevant segment.

### Pitfall 9 — Failing to Check Condition Number κ(A)

High-κ systems can have tiny residuals and huge solution errors.

### Pitfall 10 — Treating Small Backward η as Small Forward Error

Two distinct concepts when inputs are sensitive.

### Pitfall 11 — Squaring κ via Normal Equations Unwittingly

Ill-conditioned least squares should consider QR/SVD.

### Pitfall 12 — Evaluating r=b−Ax with Insufficient Precision

Residual computation itself needs checks when large components cancel.

### Pitfall 13 — Using Only One Expression for f in Tests

An oracle sharing the same canceling formula can let bugs slip through.

### Pitfall 14 — Assuming Horner Fixes All Cancellation

Not true near multiple roots or near-singular data.

### Pitfall 15 — Failing to Use expm1/log1p When Appropriate

Can lose significant digits near 0.

### Pitfall 16 — Forgetting NaN/Infinity Checks

Comparisons with NaN usually yield false, silently skipping stop checks.

### Pitfall 17 — Treating Double.MIN_VALUE as Epsilon at 1

Wrong; use `Math.ulp(1.0)` for representable step spacing.

### Pitfall 18 — Continuing Loops When newX==oldX

Without a met bound, return STAGNATED instead of looping indefinitely.

### Pitfall 19 — Concluding Sign Change Always Means a Root

Lacks continuity assumption, e.g., 1/(x−1).

### Pitfall 20 — Concluding No Sign Change Means No Root

Even-multiplicity roots may not change sign.

### Pitfall 21 — Forgetting to Check f(a)==0 or f(b)==0

A root may sit at an endpoint per evaluation.

### Pitfall 22 — Midpoint `(a+b)/2` Overflowing

For finite b-a, use `a+(b-a)/2`; extreme inputs need dedicated guards.

### Pitfall 23 — Multiplying f(a)*f(b) to Check Sign Change

Can overflow/underflow; compare signs after checking finiteness.

### Pitfall 24 — Dividing by Zero Derivative in Newton

Must fall back or report an error.

### Pitfall 25 — Ignoring Newton Cycles

f=x³−2x+2, seed 0 produces 0→1→0.

### Pitfall 26 — Returning CONVERGED When maxIter Runs Out

Status must be MAX_ITER if criteria were not met.

### Pitfall 27 — Dividing Relative Error by x*=0

Invalid definition, requires absolute tolerance.

### Pitfall 28 — Choosing aTol Smaller Than Double Resolution

Can stagnate at current precision.

### Pitfall 29 — Failing to Separate Data Noise from Algorithm Error

More iterations cannot conjure precision beyond the input data.

### Pitfall 30 — Printing Many Digits as an Error Bound

Output formatting differs from error proof.

### Pitfall 31 — Omitting Status

A bare number x does not tell whether the solver certified, heuristically converged, or failed.

### Pitfall 32 — Failing to Check Whether Newton Steps Stay in Domain

Stepping out of domain can land on another root or make f undefined.

### Pitfall 33 — Confusing Randomized Tests with Universal Proof

Tests only verify exercised cases and implementation invariants.

### Pitfall 34 — Passing Already-Truncated Double into BigDecimal Thinking Data Is Recovered

Original data must be stored at exact precision from the outset.

### Pitfall 35 — Failing to Check Stability of Re-Evaluated Residuals

Errors can hide in both solving and postcondition checking.

### Pitfall 36 — Forgetting Resource Caps and Clear Error Handling

Need maxIterations/evaluations/time/precision and accurate messages.

## 21. Exercises with Answers

### Exercise 1 — Forward Error

x*=100, x̂=100.01, forward error?

**Answer:** 0.01.

### Exercise 2 — Relative Error

Same as Exercise 1, relative error?

**Answer:** 0.01/100=10^-4.

### Exercise 3 — Zero Root

Is relative error `|x̂−x*|/|x*|` meaningful when x*=0?

**Answer:** No; divides by 0.

### Exercise 4 — Flat Function

`f=10^-15(x−10^6)`, x̂=0, residual?

**Answer:** 10^-9.

### Exercise 5 — Flat Function Error

Same as Exercise 4, error in x?

**Answer:** 10^6.

### Exercise 6 — Scale Factor

Does multiplying f by 10^9 change the root?

**Answer:** No (for nonzero factor), yet residual scales by 10^9.

### Exercise 7 — Derivative Bound

|f'|≥2 on segment containing x̂,x*, residual≤10^-6, error≤?

**Answer:** 5×10^-7.

### Exercise 8 — Multiple Root

f=(x−1)², x̂=1.001, approximate residual?

**Answer:** 10^-6.

### Exercise 9 — Multiple Root Error

Same as Exercise 8, error in x?

**Answer:** 10^-3.

### Exercise 10 — Multiple Root Derivative

f'(1) of (x−1)²?

**Answer:** 0.

### Exercise 11 — Multiple Root Bracket

Does f=(x−1)² change sign on [0,2]?

**Answer:** No, even though root 1 exists.

### Exercise 12 — Matrix Condition Number

A=diag(1,10^-12), κ∞?

**Answer:** 10^12.

### Exercise 13 — System Residual

A from Exercise 12, x̂=(1,1000), b=(1,10^-12), ||r||∞?

**Answer:** 9.99×10^-10.

### Exercise 14 — System Error

Exact solution (1,1), x̂=(1,1000), infinity error?

**Answer:** 999.

### Exercise 15 — Backward Eta

`||r||=9.99e-10, ||A||=1, ||x̂||=1000, ||b||=1`, eta?

**Answer:** roughly 9.980×10^-13.

### Exercise 16 — Is Backward Accuracy Enough?

Do η≈10^-12 and κ≈10^12 guarantee small forward error?

**Answer:** No.

### Exercise 17 — Cancellation

Which form should p=(x−1)² be evaluated in near x=1?

**Answer:** factored form can be more stable than x²−2x+1.

### Exercise 18 — exp Near 0

Which function for exp(x)−1 near 0?

**Answer:** `Math.expm1(x)`.

### Exercise 19 — log Near 0

Which function for log(1+x) near 0?

**Answer:** `Math.log1p(x)`.

### Exercise 20 — ULP

Approximately how much is `Math.ulp(1.0)`?

**Answer:** 2.220446049250313×10^-16.

### Exercise 21 — Stagnation

Is `1.0+1e-20==1.0` true or false in double?

**Answer:** true, does not prove root reached.

### Exercise 22 — IVT

Does sign change guarantee a root if the function is discontinuous?

**Answer:** No.

### Exercise 23 — Sign Change Across Discontinuity

Does `1/(x−1)` have a root in [0,2]?

**Answer:** No, even though endpoints have opposite signs.

### Exercise 24 — Bracket Bound

Interval length 2×10^-5, midpoint error bound?

**Answer:** 10^-5 to a root enclosed in the bracket.

### Exercise 25 — Newton Cycle

f=x³−2x+2, seed 0, next two steps?

**Answer:** 1 then 0.

### Exercise 26 — Zero Derivative

Can Newton divide f/f' when f'=0?

**Answer:** No; needs fallback/failure return.

### Exercise 27 — AND/OR

Why is `residualOK || stepOK` dangerous?

**Answer:** a single fooled check can report false success.

### Exercise 28 — MAX_ITER

Iterations exhausted before meeting bound, which status?

**Answer:** MAX_ITER.

### Exercise 29 — Wrong Branch

f=(x−2)(x−5), needed domain [4,6]; accept x≈2 because residual is 0?

**Answer:** No; must select root 5.

### Exercise 30 — Model Accuracy

Data reliable only to 0.01; does residual 10^-15 increase physical accuracy?

**Answer:** No.

### Exercise 31 — Precision

Does BigDecimal given an already-wrong double recover the original data?

**Answer:** No, exact input is required from the start.

### Exercise 32 — STAGNATED Result Near Root

Should STAGNATED be rewritten as CONVERGED simply because x is close to an oracle in one test?

**Answer:** No; the test only verifies error on that case, while status still reflects why the solver stopped.

## 22. Diagnostic Checklist

1. Identified the root/branch required by the application?
2. Checked the function's domain?
3. Distinguished forward error, residual, and backward error?
4. Selected absolute tolerance when roots can be near 0?
5. Scaled residuals properly in the right units?
6. Evaluated f using a numerically stable formula?
7. Checked for cancellation/underflow/overflow?
8. Verified residuals with an independent expression?
9. Checked derivatives/sensitivity near the root?
10. Ensured bound |f|/m assumes |f'|≥m across the whole segment?
11. Checked for multiple roots with zero derivative?
12. Verified the right branch when multiple roots exist?
13. Required `step` and `residual` **simultaneously**?
14. Distinguished heuristics from mathematical certification?
15. Checked `Math.ulp(x)` when tolerances are tiny?
16. If newX==oldX, reported STAGNATED when bounds are unmet?
17. Checked for NaN/Infinity?
18. Capped maxIter, f call counts, and execution time?
19. Checked continuity/sign change in bisection?
20. Understood SAME_SIGN means only lack of a bracket?
21. Verified f at midpoint is finite in bisection?
22. Stopped cleanly when midpoint is adjacent to an endpoint?
23. Recorded bracket and halfWidth?
24. Guarded Newton against leaving domain and zero derivative?
25. Checked for cycles like 0→1→0?
26. For systems Ax=b, computed `||r||` and backward eta?
27. Estimated κ(A) to understand error?
28. Avoided promising forward accuracy from small residual alone?
29. Checked precision used when computing system residuals?
30. Compared against known-root oracles?
31. Tested expanded vs. factored polynomials?
32. Tested expm1/log1p near 0?
33. Tested sign brackets on discontinuous functions?
34. Tested overly tight tolerances, small maxIter, and adjacent doubles?
35. Reported status and non-convergence reasons?
36. Respected data/model noise limits before promising digit accuracy?

**Conclusion:** A numerical result that “appears converged” is trustworthy only when **the root branch is valid, the residual is computed stably and scaled properly, sensitivity has been checked, stopping status is interpreted accurately**, and — when the application demands it — there is a **root error bound**. Small residual, small backward error, or `xNew==xOld` **are none of them sufficient** to conclude small forward error. Brackets with valid continuity/sign assumptions provide width-based bounds; fast algorithms like Newton require safeguards and honest statuses; for ill-conditioned systems, always report quality limits instead of merely printing a pretty number.
