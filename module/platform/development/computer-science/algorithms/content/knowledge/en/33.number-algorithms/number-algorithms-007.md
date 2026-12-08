# Iterative Methods and Convergence Checking

## 1. Iterative Methods in Numerical Algorithms

When no convenient closed-form formula exists or the exact solution cannot be represented by machine numbers, we compute a sequence x0,x1,x2,... from an update rule. Examples include solving f(x)=0, finding fixed points x=g(x), square roots, and iterative solvers for linear systems.

Three tasks must be separated: **designing the update rule**, **proving/assuming convergence**, and **deciding when to stop for a sufficiently reliable result**. A loop terminating because the new x equals the old x in double does not prove the true root was found.

For instance, x_new=x+1e-15 at x=1e12 can give x_new==x due to rounding, even though the equation x=x+1e-15 has no solution in real numbers. This is **stagnation** (numerical stall), not true convergence.

This lesson compares three techniques: **bisection** with brackets and error bounds, **Newton** which is locally fast yet carries derivative risks, and **contractive fixed-point iteration** with an a posteriori error bound.

## 2. Convergence, Residual, and Root Error

A sequence (x_k) converges to x* if for every epsilon>0 there exists index K such that all k>=K satisfy |x_k-x*|<epsilon. In code, x* is usually unknown for direct measurement.

| Quantity | Formula | Meaning |
|---|---|---|
| Forward error | |x_k-x*| | True solution error |
| Root-finding residual | |f(x_k)| | Degree of violation of f(x)=0 |
| Fixed-point residual | |g(x_k)-x_k| | Degree of violation of x=g(x) |
| Step difference | |x_k-x_(k-1)| | Change between two iterations |
| Error bound | B_k with |x_k-x*|<=B_k | Error certificate if proven |

A small residual **does not automatically** imply a small forward error. For example, f(x)=1e-12*(x-100) has root x*=100. At x=0, |f(0)|=1e-10 is small yet the forward error is 100. Inferring root error from residual requires problem-conditioning information, e.g., if |f'(t)|>=m>0 and hypotheses hold on the segment from x to x*, then |x-x*|<=|f(x)|/m.

A small step is also insufficient: iteration can stall due to double precision or a tiny damping factor causing overly slow progress. Prefer a **proven bound**, use residual/step for diagnostics, and explicitly record which stopping criterion was met.

### 2.1. Absolute and Relative Thresholds

A practical step check: |x_new-x_old| <= absTol+relTol*max(1,|x_new|). This is only a **change** threshold, not a root bound. The constant 1 implicitly assumes unit scaling; problems with physical units should use a domain-appropriate scale. Set tolX for x error and tolF for residual f(x); do not assume they share units.

## 3. Bisection: Convergence via Enclosing Interval

Suppose f is continuous on [a,b], and f(a) and f(b) have opposite signs. By the Intermediate Value Theorem, at least one root x* exists in [a,b]. Compute m=a+(b-a)/2:

1. If f(m)=0, return m.
2. If f(a) and f(m) have the same sign, set a=m.
3. If opposite signs, set b=m.

The endpoint pair always brackets at least one root. After each step, interval width halves. Returning the final midpoint m gives **|m-x*| <= (b-a)/2** for a bracketed root, under assumptions of continuity and reliable sign evaluation.

### 3.1. Square Root of 2 Example

Set f(x)=x*x-2; bracket [1,2] since f(1)=-1, f(2)=2. First iterations:

| Iteration | Prior interval | m | f(m) | Next interval |
|---:|---|---:|---:|---|
| 1 | [1,2] | 1.5 | +0.25 | [1,1.5] |
| 2 | [1,1.5] | 1.25 | -0.4375 | [1.25,1.5] |
| 3 | [1.25,1.5] | 1.375 | -0.109375 | [1.375,1.5] |
| 4 | [1.375,1.5] | 1.4375 | +0.06640625 | [1.375,1.4375] |

With initial width W0 and half-width threshold eps, roughly ceil(log2(W0/(2eps))) halvings suffice if a root is not hit early and floating-point still represents a new midpoint.

### 3.2. Proper Bracket Checking

Check f(a),f(b) finite separately, handle roots at endpoints, then compare signs. Never multiply f(a)*f(b) in double to test sign: it can overflow/underflow. Same-sign endpoints return status NO_BRACKET, **without concluding the equation has no root anywhere**.

If m rounds to an endpoint before tol is reached, return STAGNATED; continuing will not shrink the interval. If f is discontinuous, a sign change may come from a jump discontinuity, proving no root.

## 4. Newton–Raphson: Tangent Line and Local Convergence

For differentiable f, x_new=x-f(x)/f'(x). From f=x²−2, derivative f'=2x, giving x_new=(x+2/x)/2. From x0=1:

```text
x0=1
x1=1.5
x2=1.4166666666666667
x3=1.4142156862745099
x4=1.4142135623746899
x5=1.4142135623730951
```

If f is smooth enough, the root is simple (f'(x*) nonzero), and x0 is close enough, Newton typically converges quadratically: near the root, next-step error scales with the square of previous error. This is a **local** guarantee, not convergence from every x0.

With x0=0 and f=x²−2, f'(0)=0 so division is impossible. On other functions, a tiny derivative can cause huge jumps; arithmetic can yield NaN/Infinity or exit the domain. Use iteration limits, finite/derivative checks, and consider damping or a Newton–bisection hybrid.

The sample Java Newton function stops when |f(x)|<=tolF, so status CONVERGED for Newton means **residual met threshold**, without automatically providing a forward error bound. The errorBound field is left as NaN.

## 5. Fixed-Point Iteration

From x=g(x), run x_(k+1)=g(x_k). Not every g converges. For example, g(x)=2-x from x0≠1 alternates x0 and 2-x0, even though fixed point x*=1 exists.

### 5.1. Contraction Mapping Theorem

If I is a closed interval, g(I) lies inside I, and there is q in [0,1) such that all x,y in I satisfy |g(x)-g(y)|<=q*|x-y|, then a unique fixed point x* exists in I and iteration converges to x* from any x0 in I (Banach theorem).

If g is differentiable, a common sufficient condition is sup on I of |g'(x)|<=q<1. Then e_(k+1)<=q*e_k; moreover we have the **a posteriori** bound:

**|x_k-x*| <= q/(1-q)*|x_k-x_(k-1)|**, k>=1.

This is a case where **small step yields an error bound** thanks to a proven theorem, unlike checking step size arbitrarily.

### 5.2. Iterating x=cos(x)

Choose g(x)=cos(x), domain I=[0,1]. Cos maps I into [cos(1),1], inside I. |g'(x)|=sin(x)<=sin(1)≈0.84147. Pick q=0.85, a valid upper bound <1. From x0=1, iterate x_new=cos(x_old) and stop when q/(1-q)*|x_new-x_old|<=1e-10. The root is around 0.7390851332151607.

Do not apply the contraction bound above if initializing x0 outside I without proving another domain. The sample function rejects x0 outside [0,1].

### 5.3. Cycles and Stagnation

With g(x)=-x, x0=1, we get 1,-1,1,-1,..., a period-2 cycle, non-convergent. Comparing x_(k+1) with x_(k-1) detects exact 2-cycles on a machine; failing to detect one does not mean no other cycles exist.

## 6. Choosing Stopping Criteria and Status Codes

**CONVERGED** must come with interpretation: bisection met half-bracket bound; Newton met residual; fixed-point cos met contraction bound. Do not equate all three as the same forward-error guarantee.

**NO_BRACKET:** endpoints do not certify a bracketed root. **ZERO_DERIVATIVE:** Newton cannot divide safely. **NONFINITE:** NaN/Infinity encountered. **STAGNATED:** step does not change due to resolution or lost progress before goal is reached. **CYCLE:** cycle detected. **MAX_ITERATIONS:** iteration budget exhausted before criterion met.

Double near 1 has relative precision around 2.22e-16, while spacing between representable numbers grows with magnitude |x|. Too tight a threshold can stall the algorithm. Check Double.isFinite before stopping decisions; with NaN, ordinary greater/less comparisons return false.

## 7. Method Selection

| Method | Key requirements | Guarantees | Limitations |
|---|---|---|---|
| Bisection | Continuous f, opposite-sign bracket | Retains root, half-interval bound; O(log(W/eps)) | Needs bracket, linear contraction |
| Newton | Smooth f, simple root, close x0 | Local quadratic | Zero derivative, can diverge |
| Secant | Two points and nonzero diff denominator | Usually locally superlinear, no f' needed | Can be unstable when f values nearly match |
| Fixed point | g maps I into I, contraction q<1 | Converges on I, a posteriori bound | Hard to pick and prove g |
| Hybrid | Bracket + guarded Newton steps | Combines speed and safety | More complex |

For linear systems, Jacobi/Gauss–Seidel are also iterative methods. Convergence typically relates to iteration-matrix spectral radius <1; strict diagonal dominance is a common sufficient condition. Matrix conditioning affects how residual ||Ax-b|| relates to solution error.

## 8. Complexity and Cost

Bisection uses O(log(W0/eps)) f evaluations, O(1) memory. Contractive fixed point with factor q needs steps proportional to log(eps)/log(q) as error shrinks like q^k; if q is near 1, progress is slow. Newton near a simple root converges quadratically, yet each step needs f and f' (in multiple dimensions, solving a Jacobian system may be required). Fewer iterations do not mean less CPU time if each step is expensive.

## 9. Safe Implementation Workflow

1. Specify f(x)=0 or x=g(x), solution domain, and data units/scale.
2. Pick a provable convergence condition: bracket, derivative, or contraction.
3. Choose valid initialization/interval; reject unsatisfied preconditions.
4. Each iteration, compute function and update, checking finiteness and nonzero derivative/denominator.
5. Measure residual, step, and bound (if provable).
6. Check meaningful tolX and tolF with right units; add relative scaling if needed.
7. Enforce maxIterations, detect stagnation and diagnostic cycles.
8. Return status and iteration count; never label an error exit as success.
9. Use reference solutions or independent methods to test small and boundary cases.

## 10. Counterexamples You Must Understand

- Newton x0=0 with f=x²−2: zero derivative.
- Bisection f=x²−2 on [2,3]: no bracket, even though a root exists elsewhere.
- g(x)=-x from x0=1: period-2 cycle.
- f(x)=1e-12*(x-100) at x=0: residual=1e-10, forward error=100.
- g(x)=x+1e-15 with x=1e12: x_new can equal x in double even though no real fixed point exists.

Each counterexample shows why convergence checking cannot be just a lone `if` check devoid of mathematical assumptions.

## 11. Complete Java 17+ Program and Verification

The program implements three iterative methods, returning a record with x, iteration count, residual, errorBound, and status. For Newton, errorBound=NaN is intentional because no general root bound is proven. Runnable code in a single UTF-8 file named **IterativeConvergenceDemo.java**.

```java
import java.util.Locale;
import java.util.Random;
import java.util.function.DoubleUnaryOperator;

public final class IterativeConvergenceDemo {
    private IterativeConvergenceDemo() {}

    enum Status {
        CONVERGED, NO_BRACKET, ZERO_DERIVATIVE,
        STAGNATED, CYCLE, NONFINITE, MAX_ITERATIONS
    }

    record Result(double x, int iterations, double residual,
                  double errorBound, Status status) {}

    static void requireTolerance(double tol, int maxIterations) {
        if (!Double.isFinite(tol) || tol <= 0
                || maxIterations < 1) {
            throw new IllegalArgumentException(
                "positive finite tolerance and positive maxIterations"
            );
        }
    }

    // Bisection: requires continuous f and sign-changing bracket.
    static Result bisection(
            DoubleUnaryOperator f,
            double lo, double hi, double tolX,
            int maxIterations) {
        requireTolerance(tolX, maxIterations);
        if (!Double.isFinite(lo) || !Double.isFinite(hi)
                || !(lo < hi)) {
            throw new IllegalArgumentException("invalid interval");
        }

        double flo = f.applyAsDouble(lo);
        double fhi = f.applyAsDouble(hi);
        if (!Double.isFinite(flo) || !Double.isFinite(fhi)) {
            return new Result(Double.NaN, 0, Double.NaN,
                Double.NaN, Status.NONFINITE);
        }
        if (flo == 0) {
            return new Result(lo, 0, 0, 0, Status.CONVERGED);
        }
        if (fhi == 0) {
            return new Result(hi, 0, 0, 0, Status.CONVERGED);
        }
        if (Math.signum(flo) == Math.signum(fhi)) {
            return new Result(Double.NaN, 0, Double.NaN,
                Double.NaN, Status.NO_BRACKET);
        }

        for (int k = 0; k <= maxIterations; k++) {
            double mid = lo + 0.5 * (hi - lo);
            double fm = f.applyAsDouble(mid);
            double bound = 0.5 * (hi - lo);

            if (!Double.isFinite(mid)
                    || !Double.isFinite(fm)
                    || !Double.isFinite(bound)) {
                return new Result(mid, k, Double.NaN,
                    Double.NaN, Status.NONFINITE);
            }
            if (fm == 0 || bound <= tolX) {
                return new Result(mid, k, Math.abs(fm),
                    bound, Status.CONVERGED);
            }
            if (k == maxIterations) {
                return new Result(mid, k, Math.abs(fm),
                    bound, Status.MAX_ITERATIONS);
            }
            if (mid == lo || mid == hi) {
                return new Result(mid, k, Math.abs(fm),
                    bound, Status.STAGNATED);
            }

            if (Math.signum(fm) == Math.signum(flo)) {
                lo = mid;
                flo = fm;
            } else {
                hi = mid;
            }
        }
        throw new AssertionError("unreachable");
    }

    // CONVERGED here means residual meets tolF, not forward error.
    static Result newton(
            DoubleUnaryOperator f,
            DoubleUnaryOperator derivative,
            double x0, double tolF, int maxIterations) {
        requireTolerance(tolF, maxIterations);
        if (!Double.isFinite(x0)) {
            throw new IllegalArgumentException("nonfinite x0");
        }

        double x = x0;
        for (int k = 0; k <= maxIterations; k++) {
            double fx = f.applyAsDouble(x);
            if (!Double.isFinite(fx)) {
                return new Result(x, k, Double.NaN,
                    Double.NaN, Status.NONFINITE);
            }
            if (Math.abs(fx) <= tolF) {
                return new Result(x, k, Math.abs(fx),
                    Double.NaN, Status.CONVERGED);
            }
            if (k == maxIterations) {
                return new Result(x, k, Math.abs(fx),
                    Double.NaN, Status.MAX_ITERATIONS);
            }

            double dfx = derivative.applyAsDouble(x);
            if (!Double.isFinite(dfx)) {
                return new Result(x, k, Math.abs(fx),
                    Double.NaN, Status.NONFINITE);
            }
            if (dfx == 0) {
                return new Result(x, k, Math.abs(fx),
                    Double.NaN, Status.ZERO_DERIVATIVE);
            }

            double next = x - fx / dfx;
            if (!Double.isFinite(next)) {
                return new Result(x, k, Math.abs(fx),
                    Double.NaN, Status.NONFINITE);
            }
            if (next == x) {
                return new Result(x, k, Math.abs(fx),
                    Double.NaN, Status.STAGNATED);
            }
            x = next;
        }
        throw new AssertionError("unreachable");
    }

    // cos is a contraction with q=0.85 on [0,1].
    static Result fixedPointCos(
            double x0, double tolError, int maxIterations) {
        requireTolerance(tolError, maxIterations);
        if (!Double.isFinite(x0) || x0 < 0 || x0 > 1) {
            throw new IllegalArgumentException(
                "x0 must be in [0,1]"
            );
        }

        final double q = 0.85;
        double x = x0;

        for (int k = 1; k <= maxIterations; k++) {
            double next = Math.cos(x);
            if (!Double.isFinite(next)
                    || next < 0 || next > 1) {
                return new Result(x, k, Double.NaN,
                    Double.NaN, Status.NONFINITE);
            }

            double step = Math.abs(next - x);
            double bound = q / (1 - q) * step;
            double residual = Math.abs(Math.cos(next) - next);

            if (bound <= tolError) {
                return new Result(next, k, residual,
                    bound, Status.CONVERGED);
            }
            if (next == x) {
                return new Result(x, k, residual,
                    bound, Status.STAGNATED);
            }
            x = next;
        }
        return new Result(x, maxIterations,
            Math.abs(Math.cos(x) - x),
            Double.NaN, Status.MAX_ITERATIONS);
    }

    // Diagnostic for exact two-step periodicity in double.
    static Status detectTwoCycle(
            DoubleUnaryOperator update,
            double initial, int maxIterations) {
        if (!Double.isFinite(initial) || maxIterations < 2) {
            throw new IllegalArgumentException("invalid cycle test");
        }
        double previous = Double.NaN, x = initial;
        for (int k = 1; k <= maxIterations; k++) {
            double next = update.applyAsDouble(x);
            if (!Double.isFinite(next)) return Status.NONFINITE;
            if (next == x) return Status.CONVERGED;
            if (k >= 2 && next == previous) return Status.CYCLE;
            previous = x;
            x = next;
        }
        return Status.MAX_ITERATIONS;
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) {
        DoubleUnaryOperator f = x -> x * x - 2;
        DoubleUnaryOperator df = x -> 2 * x;

        Result bis = bisection(f, 1, 2, 1e-12, 200);
        Result newt = newton(f, df, 1, 1e-14, 100);
        Result fixed = fixedPointCos(1, 1e-10, 1000);

        System.out.printf(Locale.ROOT,
            "Bisection sqrt2: x=%.12f, iter=%d, boundOK=%s%n",
            bis.x(), bis.iterations(),
            bis.status() == Status.CONVERGED
                && bis.errorBound() <= 1e-12
        );
        System.out.printf(Locale.ROOT,
            "Newton sqrt2: x=%.12f, iter=%d, residualOK=%s%n",
            newt.x(), newt.iterations(),
            newt.status() == Status.CONVERGED
                && newt.residual() <= 1e-14
        );
        System.out.printf(Locale.ROOT,
            "Fixed cos: x=%.10f, iter=%d, boundOK=%s%n",
            fixed.x(), fixed.iterations(),
            fixed.status() == Status.CONVERGED
                && fixed.errorBound() <= 1e-10
        );

        System.out.println("No bracket: " +
            bisection(f, 2, 3, 1e-12, 100).status());
        System.out.println("Newton x0=0: " +
            newton(f, df, 0, 1e-14, 100).status());
        System.out.println("Two-cycle x->-x: " +
            detectTwoCycle(x -> -x, 1, 10));

        double referenceCos = 0.7390851332151607;
        check(Math.abs(bis.x() - Math.sqrt(2)) <= 1e-12,
            "bisection sample inaccurate");
        check(Math.abs(newt.x() - Math.sqrt(2)) <= 1e-12,
            "Newton sample inaccurate");
        check(Math.abs(fixed.x() - referenceCos)
                <= fixed.errorBound() + 1e-14,
            "fixed-point posterior bound invalid");

        Random random = new Random(439L);
        for (int t = 0; t < 1_200; t++) {
            double target = 1 + 99 * random.nextDouble();
            DoubleUnaryOperator ft = x -> x * x - target;

            Result rb = bisection(
                ft, 0, target + 1, 1e-10, 200);
            check(rb.status() == Status.CONVERGED
                && rb.errorBound() <= 1e-10
                && Math.abs(rb.x() - Math.sqrt(target))
                    <= 1.1e-10,
                "bisection trial=" + t);

            Result rn = newton(ft, df, 1, 1e-11, 100);
            check(rn.status() == Status.CONVERGED
                && rn.residual() <= 1e-11
                && Math.abs(rn.x() - Math.sqrt(target))
                    < 1e-8,
                "Newton trial=" + t);
        }

        for (int t = 0; t < 600; t++) {
            double start = random.nextDouble();
            Result r = fixedPointCos(start, 1e-10, 1000);
            check(r.status() == Status.CONVERGED
                && Math.abs(r.x() - referenceCos)
                    <= r.errorBound() + 1e-14,
                "fixed-point trial=" + t);
        }

        System.out.println("Random bisection: 1200 PASS");
        System.out.println("Random Newton: 1200 PASS");
        System.out.println("Random fixed-point: 600 PASS");
    }
}
```

### 11.1. Compilation

```bash
javac -encoding UTF-8 IterativeConvergenceDemo.java
java IterativeConvergenceDemo
```

**Deterministic output:**

```text
Bisection sqrt2: x=1.414213562372, iter=39, boundOK=true
Newton sqrt2: x=1.414213562373, iter=5, residualOK=true
Fixed cos: x=0.7390851332, iter=62, boundOK=true
No bracket: NO_BRACKET
Newton x0=0: ZERO_DERIVATIVE
Two-cycle x->-x: CYCLE
Random bisection: 1200 PASS
Random Newton: 1200 PASS
Random fixed-point: 600 PASS
```

### 11.2. Reading the Results

- Bisection CONVERGED with boundOK=true: proven at least one root is bracketed and half-width <=tolX, under assumptions of continuity/reliable sign evaluation.
- Newton CONVERGED with residualOK=true: |f(x)|<=tolF. Does not automatically imply |x-x*|<=tolF for every function.
- Fixed cos boundOK=true: contraction condition on [0,1] proves root error <=q/(1-q)*step.
- NO_BRACKET, ZERO_DERIVATIVE, STAGNATED, CYCLE, NONFINITE, MAX_ITERATIONS are all statuses requiring handling, not guaranteed roots.

### 11.3. Randomized Testing

Seed `Random(439L)` ensures reproducibility. 1,200 target values in [1,100) use f(x)=x²−target, checking bisection and Newton against Math.sqrt(target); 600 starts in [0,1] test the contraction bound of cos and reference root. Empirical tests do not replace convergence theorems, yet catch update bugs, stopping-condition bugs, and data-type issues.

## 12. Common Mistakes

| Mistake | Problem | Fix |
|---|---|---|
| Looking only at small step | May be stagnation | Need residual and bound if available |
| Small residual => close root | Ill-conditioned problem | Derivative/Jacobian bound or bracket |
| Shared epsilon for f and x | Different units | Use tolF, tolX on right scales |
| f(a)*f(b)<0 in double | Product overflow/underflow | Check endpoint signs separately |
| Forgetting f continuous in bisection | Sign change from discontinuity | Confirm assumptions |
| Not preserving bracket in bisection | Loses certificate | Keep opposite-sign half |
| Newton dividing by f'=0 | Division error | ZERO_DERIVATIVE status |
| Trusting Newton from arbitrary x0 | Only local guarantee | Pick start region / safeguard |
| Treating any fixed point as contractive | May cycle/diverge | Prove g(I) subset I and q<1 |
| Using q=1 in q/(1-q) | Zero denominator | q must be <1 |
| Skipping x0 in domain I check | Banach bound does not apply | Validate input domain |
| Forgetting Double.isFinite | NaN/Infinity corrupts decisions | Check all key values |
| Marking next==x as CONVERGED | May be stuck due to roundoff | STAGNATED status |
| No maxIterations | Infinite loop | Mandatory iteration budget |
| Demanding tol below machine precision | No progress | Reasonable tol or higher precision |
| Testing only sqrt2 once | Misses edge bugs | Test many targets, x0, error states |

## 13. Exercises with Answers

**Exercise 1.** What three components does an iterative algorithm need? *Answer:* update rule, convergence conditions, checking/stopping criteria.

**Exercise 2.** How does residual differ from forward error? *Answer:* residual is |f(x)|, forward error is |x-x*|.

**Exercise 3.** Is next==x in double enough to prove zero error? *Answer:* no, it could be stagnation.

**Exercise 4.** f=1e-12*(x-100), at x=0 residual/error? *Answer:* 1e-10 / 100.

**Exercise 5.** What does bisection require of f and the endpoints? *Answer:* continuous, finite values, and opposite signs (or an endpoint is a root).

**Exercise 6.** f=x²−2 on [1,2], first midpoint? *Answer:* 1.5.

**Exercise 7.** f(1.5)=0.25, which half is kept? *Answer:* [1,1.5].

**Exercise 8.** Interval of width 0.002, midpoint bound? *Answer:* 0.001.

**Exercise 9.** How many extra steps when halving tolX? *Answer:* typically one more bisection step.

**Exercise 10.** Newton formula? *Answer:* x_new=x−f(x)/f'(x).

**Exercise 11.** Newton sqrt2 from x0=1 gives x1? *Answer:* 1.5.

**Exercise 12.** Newton from x0=0 for f=x²−2? *Answer:* f'(0)=0, cannot divide.

**Exercise 13.** Does Newton have global quadratic convergence? *Answer:* no, it is a local property.

**Exercise 14.** What improves Newton's robustness? *Answer:* damping/line search or hybrid bisection.

**Exercise 15.** Contraction conditions? *Answer:* g(I) inside I and |g(x)-g(y)|<=q|x-y| with q<1.

**Exercise 16.** Why is cos contractive on [0,1]? *Answer:* |g'|<=sin(1)<0.85 and g(I) inside I.

**Exercise 17.** With q=.85, step=1e-12, a posteriori bound? *Answer:* approximately 5.667e-12.

**Exercise 18.** What sequence does g(x)=-x from x0=1 generate? *Answer:* 1,-1,1,-1,...

**Exercise 19.** Are tolX and tolF both equal to 1e-12 equivalent? *Answer:* no, two quantities with different scales/units.

**Exercise 20.** Why is Double.isFinite needed? *Answer:* prevent NaN/Infinity from slipping into stopping decisions.

**Exercise 21.** Does NO_BRACKET mean no root exists? *Answer:* no, only no two-sign bracket certificate.

**Exercise 22.** Newton met residual tol and errorBound=NaN? *Answer:* met residual criterion without a forward error bound.

**Exercise 23.** Roughly what is the root of x=cos(x)? *Answer:* 0.7390851332151607.

**Exercise 24.** Why are independent oracles/references needed? *Answer:* catch implementation bugs and avoid validating with the same buggy loop.

**Exercise 25.** What does quadratic convergence mean? *Answer:* near the root, next-step error scales with the square of previous error.

## 14. Checklist

1. Correctly state f(x)=0 or x=g(x), domain, and data scale.
2. Distinguish forward error, residual, step, and proven bound.
3. Bisection: check continuity, bracket, endpoint roots, signs, and progress.
4. Newton: check f', finiteness, suitable x0, step/iteration limits.
5. Fixed point: prove g(I) in I, q<1, x0 in I.
6. Set tolX, tolF with matching units; never stop on next==x alone.
7. Include maxIterations, detect stagnation/cycles/nonfinite.
8. Return statuses with clear meaning and test independently.

## Conclusion

**Small changes in an iterative sequence do not imply an accurate solution.** Bisection provides bounds from an enclosing interval; Newton is locally fast yet must handle derivatives and failures; contractive fixed-point iteration provides an a posteriori bound. A trustworthy numerical algorithm states convergence assumptions, stopping criteria, iteration count, and status.
