# Numerical Integration via Trapezoidal and Simpson's Rules

The **definite integral** of a function over an interval [a,b] represents signed area, accumulated quantity, or the continuous sum of a varying quantity. In many **Numerical Algorithms** problems in Computer Science Algorithms, we know how to **evaluate f(x)** without having a simple antiderivative, or data only provides measurements at specific x positions. In those cases, **numerical integration (quadrature)** estimates the integral via a finite machine-computable sum.

This lesson **“Numerical Integration via Trapezoidal and Simpson's Rules”** introduces two foundational methods:

- **Trapezoidal rule:** approximates the graph with straight line segments, having global error typically **O(h²)** when the function is sufficiently smooth.
- **Simpson's 1/3 rule:** approximates with parabolic arcs across every **two subintervals**, achieving global error typically **O(h⁴)** given a suitable fourth derivative.

The lesson also explains **composite Simpson's rule**, the **even subinterval count** requirement, error formulas and smoothness assumptions, step refinement, **adaptive Simpson's rule**, limitations for discontinuous or rapidly oscillating functions, floating-point stability, and a complete Java 17+ program. The program includes tests against analytical integrals, exactness checks for low-degree polynomials, convergence rate checks, and invalid-input handling.

## 1. Problem Statement

Given a real function f evaluable at points in an interval, and two integration limits a,b. Approximate:

~~~text
I = integral_a^b f(x) dx.
~~~

Integration is **oriented**:

~~~text
integral_b^a f(x) dx = -integral_a^b f(x) dx.
integral_a^a f(x) dx = 0.
~~~

The formulas below first assume **a<b**, sufficiently smooth f, and **uniformly** spaced sample nodes. The program handles b<a by swapping the limits, integrating over the increasing interval, and negating the result. If a=b, it returns 0 provided control parameters are valid.

Distinguish two situations:

1. **f given as a formula / callback:** can be evaluated at any x in domain, convenient for increasing panel count and adaptive Simpson.
2. **f given only at fixed sample points:** only rules using the actually available points apply; one cannot assume knowledge of f at midpoints or new nodes without measuring or validly interpolating.

In the Java lesson, f is a **DoubleUnaryOperator**, meaning `f.applyAsDouble(x)` can be called at any needed node.

## 2. Riemann Integration and the Sampling Idea

Divide [a,b] into n equal-length subintervals (panels):

~~~text
h = (b-a)/n.
x_i = a+i*h, i=0,1,...,n.

a=x_0 < x_1 < ... < x_n=b.
~~~

A Riemann sum samples f at one point in each subinterval and multiplies by width h. Higher-quality rules use more points/weights to capture local curvature of the graph.

Trapezoid treats f as roughly **linear** between two nodes. Simpson uses a **quadratic interpolating polynomial** through three consecutive nodes. Both are **closed Newton–Cotes** methods, meaning they use the endpoints of the approximated intervals.

Accuracy depends simultaneously on **step size h**, smoothness of f, and double arithmetic error. There is no universal rule that “increasing n always yields better accuracy” on real machines because rounding and sampling issues eventually dominate.

## 3. Trapezoidal Rule on a Single Interval

On [u,v], replace curve y=f(x) with the segment connecting (u,f(u)) and (v,f(v)). The signed area of the corresponding trapezoid is:

~~~text
T(u,v) = (v-u) * [f(u)+f(v)] / 2.
~~~

Example with f(x)=x² on [0,1], using one trapezoid:

~~~text
T(0,1) = 1 * (0²+1²)/2 = 1/2.
I = integral_0^1 x² dx = 1/3.
~~~

This error is rather large because f(x)=x² is not a straight line. Subdividing into many intervals lets piecewise linear segments hug the curve closer.

For any **affine** function f(x)=mx+c, the trapezoidal rule yields the **exact result in ideal arithmetic** on any interval, because the graph itself is a straight line. This property is worth testing in code.

## 4. Composite Trapezoidal Rule

Sum of trapezoids over n subintervals [x_i,x_{i+1}]:

~~~text
T_n = (h/2) * [
    f(x_0) + 2*f(x_1) + 2*f(x_2) + ...
           + 2*f(x_(n-1)) + f(x_n)
].

Equivalently:

T_n = h * [(f(a)+f(b))/2
           + sum_(i=1)^(n-1) f(x_i)].
~~~

**Weights:** the two endpoints carry coefficient 1 in the h/2 formula, while interior nodes carry coefficient 2. The reason is that each interior node is shared by **two adjacent trapezoids**.

If function evaluation is O(1), computational cost is **n+1 evaluations of f**, n panels, totaling O(n) time and O(1) auxiliary memory via streaming summation. If f is very expensive, the function call count dominates cost.

Even n is not required: **any integer n≥1** is valid for the composite trapezoidal formula.

## 5. Simpson's 1/3 Formula on Two Subintervals

Take three evenly spaced nodes:

~~~text
x_0=u, x_1=u+h, x_2=u+2h=v.
~~~

Interpolate f with a parabola through these three nodes and integrate the interpolating polynomial. Result:

~~~text
S(u,v) = (h/3) * [f(x_0)+4*f(x_1)+f(x_2)].

Since v-u=2h, also:
S(u,v) = (v-u)/6 *
         [f(u)+4*f((u+v)/2)+f(v)].
~~~

Weights **1–4–1** differ from trapezoid's 1–1. The middle node contributes more to capture the curve's curvature.

Simpson's 1/3 rule uses **two equal subintervals** at a time. Therefore when compositing across multiple segments with uniform step h, the panel count **n must be even and at least 2**. If n is odd, composite Simpson's 1/3 cannot be applied as-is without changing the rule on an end segment.

## 6. Why Is Simpson Exact Up to Cubic Polynomials?

Simpson is derived from quadratic interpolation, so it obviously integrates **polynomials of degree 0, 1, 2 exactly** in exact arithmetic. A stronger property holds: due to symmetry of nodes around the midpoint, error from the **odd cubic term around the midpoint** also cancels out.

Hence Simpson's 1/3 rule is **exact for all polynomials of degree at most three**:

~~~text
f(x)=c0+c1*x+c2*x²+c3*x³.
~~~

Exactness here means the quadrature formula equals the true antiderivative difference in **exact real arithmetic**. In machine double arithmetic, tiny rounding discrepancies remain, so tests use a **tolerance**, not exact `==`.

Degree-four polynomials are **no longer guaranteed exact**: the error has a predictable sign and magnitude from the fourth derivative. A concrete example appears below.

## 7. Composite Simpson's Rule: The Even-n Requirement

With n=2m equal subintervals, n even, x_i=a+i h and h=(b−a)/n:

~~~text
S_n = (h/3) * [
    f(x_0)
  + 4*f(x_1) + 2*f(x_2)
  + 4*f(x_3) + 2*f(x_4)
  + ...
  + 4*f(x_(n-1))
  + f(x_n)
].
~~~

Weights:

- **i=0 or i=n:** weight 1.
- **odd i and 0<i<n:** weight 4.
- **even i and 0<i<n:** weight 2.

Reason: each pair of intervals uses three nodes with weights 1–4–1; when two adjacent Simpson blocks meet, the shared boundary node gets 1+1=2, while each block's midpoint gets 4.

Do not confuse **n subintervals (panels)** with **n+1 sample points**. Composite Simpson with n=2 samples 3 points; n=4 samples 5 points. The Java code rejects n=3 rather than silently computing with an incomplete weight pattern.

## 8. Example x² on [0,1], n=2

Set f(x)=x², a=0,b=1, n=2:

~~~text
h = 1/2.
Nodes: x0=0, x1=0.5, x2=1.

Values:
f(x0)=0.
f(x1)=0.25.
f(x2)=1.
~~~

Composite trapezoid:

~~~text
T_2=(h/2)[f(x0)+2*f(x1)+f(x2)]
   =(0.5/2)[0+2*0.25+1]
   =0.25*1.5
   =0.375 = 3/8.
~~~

Composite Simpson:

~~~text
S_2=(h/3)[f(x0)+4*f(x1)+f(x2)]
   =(0.5/3)[0+4*0.25+1]
   =1/3.
~~~

Exact value:

~~~text
I = integral_0^1 x² dx
  = [x³/3]_0^1
  = 1/3.
~~~

Because f is a degree-2 polynomial, Simpson hits the exact value (up to double rounding), whereas trapezoid **overestimates** the true integral by 3/8−1/3=1/24≈0.0416667.

## 9. Example x⁴: Simpson Is Not Always Exact

Pick f(x)=x⁴ on [0,1]. Antiderivative x⁵/5 gives:

~~~text
I = integral_0^1 x⁴ dx = 1/5 = 0.2.
~~~

With n=2:

~~~text
h=0.5.
f(0)=0.
f(0.5)=0.0625=1/16.
f(1)=1.

S_2=(h/3)[0+4*(1/16)+1]
   =1/6*(1/4+1)
   =5/24
   =0.208333333333...
~~~

Error:

~~~text
S_2−I = 5/24−1/5 = 1/120.
~~~

Increasing n to 4, h=1/4 gives:

~~~text
S_4 = 0.200520833333...
S_4−I = 1/1920.
~~~

The error shrinks by a factor of **16** when h is halved, matching fourth-order convergence for this smooth function. Compare with trapezoid on x²: doubling n reduces error by a factor of **4** due to second-order convergence.

## 10. Trapezoidal Error: O(h²)

Suppose f has a continuous second derivative on [a,b], a<b, and n≥1, h=(b−a)/n. The global error formula for composite trapezoid is:

~~~text
I−T_n = −(b−a)*h²/12 * f''(ξ)
for some ξ in (a,b).
~~~

Thus if |f''(x)|≤M2 on [a,b], we have the bound:

~~~text
|I−T_n| <= (b−a)*h²*M2/12.
~~~

When n doubles, h halves, and the error shrinks by roughly a factor of **4** while the quadratic error term dominates and floating-point rounding has not taken over.

The sign is also informative: when f''>0 (convex, like x²), trapezoids lie **above** the curve so T_n>I; formula I−T_n is negative. When f''<0 (concave, like sin x on [0,π]), trapezoid typically **underestimates** the integral.

If f lacks bounded f'' (like sqrt(x) at 0), do not apply this bound mechanically.

## 11. Simpson's Error: O(h⁴)

For sufficiently smooth f, specifically continuous fourth derivative on [a,b], n even and h=(b−a)/n, composite Simpson error is:

~~~text
I−S_n = −(b−a)*h⁴/180 * f''''(ξ)
for some ξ in (a,b).
~~~

If |f''''(x)|≤M4:

~~~text
|I−S_n| <= (b−a)*h⁴*M4/180.
~~~

This is a fourth-order error bound; it does **not** mean Simpson is accurate to four decimal places. Order 4 describes the rate error shrinks as h→0 **under smoothness assumptions**.

For f(x)=x⁴, f''''(x)=24 and [a,b]=[0,1]. Substituting h=1/2 into the bound (here exact equality holds) yields:

~~~text
I−S_2 = −(1)*(1/2)^4*24/180
      = −1/120.
~~~

Matching the example. When h=1/4, error I−S_4=−1/1920.

## 12. Comparing Convergence Rates Under Step Refinement

When increasing n to 2n:

~~~text
h_new = h_old/2.

If error is dominated by C*h²:
    |error_new| ≈ |error_old|/4.

If error is dominated by D*h⁴:
    |error_new| ≈ |error_old|/16.
~~~

Test examples:

| Function and algorithm | Step | Expected error behavior |
| --- | --- | --- |
| x², composite trapezoid | n=16→32 | Error drops roughly 4× |
| x⁴, composite Simpson | n=8→16 | Error drops roughly 16× |
| Polynomial degree ≤1, trapezoid | Any valid n | Exact up to rounding |
| Polynomial degree ≤3, Simpson | Any valid even n | Exact up to rounding |

To measure the rate numerically, compute the **error ratio** |E_n/E_2n| with E_n=I−approximation_n when exact I is known. If errors are already tiny (near machine precision), the ratio can become noisy or divide near zero; avoid inferring convergence order from such values.

For functions with corners, discontinuities, or rapid oscillations undersampled by the grid, the 4/16 ratios are no longer guaranteed.

## 13. Choosing Panel Count n from Derivative Bounds

Suppose absolute error at most ε is needed and bound M2 on |f''| is known. From:

~~~text
|I−T_n| <= (b−a)*h²*M2/12,
h=(b−a)/n.
~~~

Sufficient condition:

~~~text
n >= sqrt(((b−a)^3*M2)/(12*ε)).
~~~

For Simpson, if bound M4 on |f''''| is known:

~~~text
|I−S_n| <= (b−a)*h⁴*M4/180.
~~~

Sufficient condition:

~~~text
n >= (((b−a)^5*M4)/(180*ε))^(1/4).
~~~

**Remember to round n up, and for Simpson round n to an even integer** with n≥2. These bounds are mathematical guarantees when smoothness/derivative bounds hold, **not** directly covering machine rounding error.

When M2 or M4 is unknown, choosing n can rely on empirical refinement and **a posteriori error estimation** (comparing results on two grid levels), though that is a conditional estimate, not an absolute certificate.

## 14. What Is Adaptive Simpson Used For?

When f varies sharply in a narrow region and stays relatively flat elsewhere, uniformly subdividing all of [a,b] wastes function evaluations. **Adaptive Simpson** automatically refines more where two approximation levels disagree, keeping the mesh coarse where smooth.

On an interval [l,r], let:

~~~text
S  = Simpson(l,r) using three points l,mid,r.

L = Simpson(l,mid) using l, (l+mid)/2, mid.
R = Simpson(mid,r) using mid, (mid+r)/2, r.

S2 = L+R.
delta = S2−S.
~~~

We use the difference between the two levels to estimate error. If acceptance is not met, recurse on both halves, dividing the **tolerance budget** between them.

Note this method requires **evaluating f at new midpoints**. With experimental data having fixed sample points only, it cannot be applied directly without extra measurements.

## 15. Why Use delta/15 in Adaptive Simpson?

Assume f is sufficiently smooth and Simpson's leading error scales as **h⁴** under step halving. Let I be the true integral:

~~~text
S  ≈ I + C*h⁴.
S2 ≈ I + C*(h/2)^4
   = I + C*h⁴/16.
~~~

Hence:

~~~text
S2−S ≈ −15*C*h⁴/16.

I−S2 ≈ (S2−S)/15
      = delta/15.
~~~

This gives two standard formulas:

~~~text
Error estimate |I−S2| ≈ |delta|/15.

Corrected value:
S_corrected = S2 + delta/15.
~~~

Adaptive Simpson typically **accepts** the segment if |delta|≤15·tol_local, then returns S_corrected. Otherwise, bisect and continue.

**This is an error-model estimate**, not an independent proof for every function. Discontinuous, noisy, sub-grid oscillating, or singular functions can fool the estimator. Do not describe tol_local as a strict absolute error guarantee under all conditions.

## 16. Tolerance Budget and Recursion Limits

If the current interval has budget tol_local, after bisecting we typically assign:

~~~text
tol_left = tol_local/2.
tol_right = tol_local/2.
~~~

Under the appropriate error model, the total budget of both halves sums to the initial budget. Code stops a branch only when:

~~~text
abs(S2−S) <= 15*tol_local.
~~~

and returns the corrected value S2+(S2−S)/15.

Yet recursion cannot go on forever: due to double representation limits, a midpoint can eventually **coincide with an endpoint** and the interval cannot be subdivided further. The Java code:

- Requires tolerance **finite and >0**.
- Requires maxDepth in **[0,30]**.
- Checks new midpoints lie **strictly between** endpoints.
- If the condition is unmet and depth runs out, throws **IllegalStateException** rather than silently returning an unverified estimate.
- If the function returns NaN/Infinity, throws **ArithmeticException**.

The limit 30 is not a mathematical theorem; it is a **program safeguard** against excessive recursion. When changing the limit, assess cost, floating-point precision, and the specific problem.

## 17. Integral Orientation and Zero-Length Intervals

Uniform-grid formulas are usually written for a<b. However, definite integrals follow the orientation rule:

~~~text
integral_b^a f(x) dx
    = −integral_a^b f(x) dx.
~~~

The code handles a>b by swapping limits and storing sign=−1; finally multiplying sign into the result. For sin(x):

~~~text
integral_0^pi sin(x) dx = 2.
integral_pi^0 sin(x) dx = −2.
~~~

These two lines are printed in the adaptive Simpson test stdout.

For a=b, the integral is 0; do not create h=0 and compare n coinciding nodes. The program returns 0 after validating the call parameters.

If a or b is NaN, Infinity, or b−a overflows to Infinity, the interval is not considered valid finite; the code rejects it with IllegalArgumentException.

## 18. Double Precision, Kahan Summation, and Collapsing Nodes

Even when the mathematical formula is exact, numerical computation has limits:

- **Rounding:** every f(x), weight product, and sum is represented in double.
- **Loss of digits in accumulation:** summing numbers of widely varying magnitudes can lose small terms.
- **Cancellation:** if the true integral is near 0 while large positive/negative regions cancel, relative error can be large.
- **Node resolution:** with huge a and tiny h, a+i·h can equal a+(i−1)·h after rounding; resampling the same x repeatedly does not improve the approximation as expected.
- **Missed features in sampling:** rapidly oscillating functions can equal 0 at every node even though the true integral is nonzero.

In the composite code, we use **KahanSum** to reduce accumulation error when summing weighted terms. This is a stability improvement, **not** a guarantee of zero floating-point error.

The code also verifies that **each node is strictly greater than the previous node**. When two nodes collapse due to double precision limits, it throws IllegalArgumentException instead of outputting a misleadingly precise-looking number. Sums and f(x) values must be finite; if weight multiplication or summation yields NaN/Infinity, it throws ArithmeticException.

## 19. Discontinuous and Singular Functions: No O(h⁴) Promise

The error formulas above assume smooth, bounded second/fourth derivatives. Notable cases:

1. **f(x)=sqrt(x) on [0,1]:** f is continuous yet higher derivatives near 0 are unbounded. One must not apply a finite M4 bound over the whole interval to claim Simpson's convergence order.
2. **f(x)=|x|:** has a corner at 0, non-differentiable there. Splitting at 0 and applying on each half makes each piece linear and exact.
3. **Step functions:** have jump discontinuities. Uniform grids or adaptive Simpson can sample past jumps; when jump locations are known, **split the integral there**.
4. **f(x)=1/sqrt(x) near x=0:** the improper integral converges, yet f(0)=Infinity, so closed Newton–Cotes cannot evaluate at the endpoint. Use variable substitution, singularity subtraction, or improper-integral quadrature.
5. **Poles inside the interval:** the integral may not exist or may require principal value interpretation; never let an algorithm return a number and assume it is an ordinary integral.

Learning to recognize **function characteristics** matters more than blindly increasing n.

## 20. Rapidly Oscillating Functions and Aliasing

Consider f(x)=sin(ωx) with high frequency ω. If step h is too large, nodes can fall on identical phases and miss oscillations.

For example, take [0,2π] and f(x)=cos(8x). With n=8 and x_i=i·2π/8:

~~~text
f(x_i)=cos(8*i*2π/8)
      =cos(2πi)
      =1 at every node.
~~~

Both trapezoid and Simpson on these exact nodes can return roughly **2π**, whereas:

~~~text
integral_0^(2π) cos(8x) dx = 0.
~~~

This is a counterexample of **sampling missing oscillations (aliasing)**, not a weight-implementation bug. Simpson with n=8 satisfies the even-panel requirement yet produces a huge error.

Adaptive Simpson can also be fooled if its probe points happen to land on phase-equivalent spots; a small difference S2−S does not prove accuracy. When frequency or oscillatory structure is known, pick adequate resolution, split periods, or use **specialized oscillatory quadrature**.

## 21. Function Call Counts and Computational Cost

Composite trapezoid and composite Simpson with n panels use **n+1 nodes**, as the program evaluates each node x_i once in a loop.

~~~text
T_trapezoid = O(n*C_f), if C_f is cost of calling f.
T_Simpson   = O(n*C_f), n even.
Auxiliary space: O(1) for streaming summation.
~~~

Adaptive Simpson reuses already-computed f values at endpoints and midpoints when subdividing. Each split of a three-point segment evaluates **two new quarter points**, rather than re-evaluating all nodes. Thus cost scales roughly with the **number of splits and f evaluations**, while recursion stack depth is at most maxDepth.

There is no simple O(log(1/tol)) bound for arbitrary f: difficult functions can trigger many splits or hit depth/budget limits. Pushing tolerance too low can spike cost dramatically without matching accuracy due to rounding.

For quick approximations on smooth f, composite Simpson is often effective. When curvature varies unevenly, adaptive Simpson is worth considering.

## 22. Java 17+: Three Integration Functions and Independent Tests

Save the code below as **NumericalQuadratureLesson.java**. APIs:

- **trapezoid(f,a,b,panels):** composite trapezoid; panels≥1.
- **simpson(f,a,b,panels):** composite Simpson's 1/3; panels≥2 and **must be even**.
- **adaptiveSimpson(f,a,b,tolerance,maxDepth):** adaptive splitting, S2−S difference, Richardson /15, halved tol, depth limit, and distinct sample nodes.
- **validateCommon:** checks non-null function, finite limits, non-overflowing span.
- **sample/finite:** rejects NaN and Infinity results.
- **KahanSum:** reduces accumulation error in the two composite sums.
- **verify:** tests polynomials with exact antiderivatives, sin with antiderivative −cos/ω, exp with antiderivative exp, 4/16 refinement rates, and invalid inputs/depths.

**Conventions:** when a>b, swap limits and negate. When a=b, return 0 if parameters are valid. Interval length must be finitely representable. `MAX_PANELS=2_000_000` is a demo resource guard, not a mathematical limitation of the rules.

The code accepts f via Java lambda or method reference like Math::sin; the callback must be well-defined at every node the algorithm evaluates.

~~~java
import java.util.*;
import java.util.function.DoubleUnaryOperator;

public final class NumericalQuadratureLesson {
    private static final int MAX_PANELS = 2_000_000;

    private NumericalQuadratureLesson() {}

    private static void validateCommon(DoubleUnaryOperator f,
                                       double a, double b) {
        if (f == null || !Double.isFinite(a) || !Double.isFinite(b)) {
            throw new IllegalArgumentException(
                    "function and endpoints must be valid");
        }
        if (!Double.isFinite(b - a)) {
            throw new IllegalArgumentException("interval width overflow");
        }
    }

    private static double sample(DoubleUnaryOperator f, double x) {
        double value = f.applyAsDouble(x);
        if (!Double.isFinite(value)) {
            throw new ArithmeticException(
                    "integrand is nonfinite at x=" + x);
        }
        return value;
    }

    private static double finite(double result) {
        if (!Double.isFinite(result)) {
            throw new ArithmeticException("nonfinite quadrature result");
        }
        return result;
    }

    private static final class KahanSum {
        private double sum;
        private double correction;
        void add(double value) {
            double y = value - correction;
            double next = sum + y;
            correction = (next - sum) - y;
            sum = next;
        }
        double value() { return sum; }
    }

    private static double composite(DoubleUnaryOperator f,
                                    double a, double b,
                                    int panels, boolean useSimpson) {
        validateCommon(f, a, b);
        if (panels < 1 || panels > MAX_PANELS
                || (useSimpson && (panels & 1) != 0)) {
            throw new IllegalArgumentException("invalid panel count");
        }
        if (a == b) return 0.0;
        double sign = 1.0;
        if (b < a) {
            double temp = a;
            a = b;
            b = temp;
            sign = -1.0;
        }
        double h = (b - a) / panels;
        if (!(h > 0.0) || !Double.isFinite(h)) {
            throw new IllegalArgumentException(
                    "panel width cannot be represented");
        }

        KahanSum accumulator = new KahanSum();
        double lastX = Double.NEGATIVE_INFINITY;
        for (int i = 0; i <= panels; i++) {
            double x = (i == 0) ? a : (i == panels ? b : a + i * h);
            if (i > 0 && !(x > lastX)) {
                throw new IllegalArgumentException(
                        "adjacent sample nodes collapse");
            }
            lastX = x;
            double weight = (i == 0 || i == panels)
                    ? 1.0
                    : (useSimpson ? ((i & 1) == 1 ? 4.0 : 2.0) : 2.0);
            accumulator.add(finite(weight * sample(f, x)));
        }
        double scale = useSimpson ? h / 3.0 : h / 2.0;
        return finite(sign * scale * finite(accumulator.value()));
    }

    public static double trapezoid(DoubleUnaryOperator f, double a,
                                   double b, int panels) {
        return composite(f, a, b, panels, false);
    }

    public static double simpson(DoubleUnaryOperator f, double a,
                                 double b, int panels) {
        return composite(f, a, b, panels, true);
    }

    private static double simpsonSegment(double a, double b,
                                         double fa, double fm, double fb) {
        return finite((b - a) / 6.0 * finite(fa + 4.0 * fm + fb));
    }

    private static double adapt(DoubleUnaryOperator f,
                                double a, double b,
                                double fa, double fm, double fb,
                                double whole, double tolerance,
                                int depthLeft) {
        double middle = a + (b - a) / 2.0;
        double lm = a + (middle - a) / 2.0;
        double rm = middle + (b - middle) / 2.0;
        if (!(a < lm && lm < middle && middle < rm && rm < b)) {
            throw new IllegalStateException(
                    "floating-point interval cannot be subdivided");
        }

        double flm = sample(f, lm);
        double frm = sample(f, rm);
        double left = simpsonSegment(a, middle, fa, flm, fm);
        double right = simpsonSegment(middle, b, fm, frm, fb);
        double combined = finite(left + right);
        double delta = finite(combined - whole);

        if (Math.abs(delta) <= 15.0 * tolerance) {
            return finite(combined + delta / 15.0);
        }
        if (depthLeft == 0) {
            throw new IllegalStateException(
                    "tolerance not met within depth limit");
        }
        return finite(adapt(f, a, middle, fa, flm, fm, left,
                            tolerance / 2.0, depthLeft - 1)
                    + adapt(f, middle, b, fm, frm, fb, right,
                            tolerance / 2.0, depthLeft - 1));
    }

    public static double adaptiveSimpson(DoubleUnaryOperator f,
                                         double a, double b,
                                         double tolerance, int maxDepth) {
        validateCommon(f, a, b);
        if (!(tolerance > 0.0) || !Double.isFinite(tolerance)
                || maxDepth < 0 || maxDepth > 30) {
            throw new IllegalArgumentException(
                    "tolerance must be positive and depth in [0,30]");
        }
        if (a == b) return 0.0;
        double sign = 1.0;
        if (b < a) {
            double temp = a;
            a = b;
            b = temp;
            sign = -1.0;
        }
        double mid = a + (b - a) / 2.0;
        if (!(a < mid && mid < b)) {
            throw new IllegalArgumentException(
                    "interval cannot be bisected");
        }
        double fa = sample(f, a);
        double fm = sample(f, mid);
        double fb = sample(f, b);
        double whole = simpsonSegment(a, b, fa, fm, fb);
        return finite(sign * adapt(f, a, b, fa, fm, fb,
                                   whole, tolerance, maxDepth));
    }

    private static void close(String label, double actual,
                              double expected, double tolerance) {
        if (!Double.isFinite(actual) ||
                Math.abs(actual - expected) > tolerance) {
            throw new AssertionError(label
                    + ": actual=" + actual + " expected=" + expected);
        }
    }

    private static void invalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("invalid input unexpectedly accepted");
    }

    private static void arithmeticError(Runnable operation) {
        try {
            operation.run();
        } catch (ArithmeticException expected) {
            return;
        }
        throw new AssertionError("nonfinite input not rejected");
    }

    private static void depthError(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalStateException expected) {
            return;
        }
        throw new AssertionError("unmet tolerance was silently accepted");
    }

    public static void verify() {
        int cubicCases = 0, affineCases = 0;
        double[][] intervals = {{-2, -1}, {-1, 1}, {0, 1},
                                {0, 2}, {-2, 2}};
        int[] panelCounts = {2, 4, 8, 16};
        for (int c0 = -2; c0 <= 2; c0++)
        for (int c1 = -2; c1 <= 2; c1++)
        for (int c2 = -2; c2 <= 2; c2++)
        for (int c3 = -2; c3 <= 2; c3++) {
            final double[] c = {c0, c1, c2, c3};
            DoubleUnaryOperator polynomial = x ->
                    ((c[3] * x + c[2]) * x + c[1]) * x + c[0];
            for (double[] interval : intervals) {
                double a = interval[0], b = interval[1];
                double exact = 0.0;
                for (int degree = 0; degree <= 3; degree++) {
                    exact += c[degree] *
                            (Math.pow(b, degree + 1)
                             - Math.pow(a, degree + 1)) / (degree + 1);
                }
                for (int panels : panelCounts) {
                    close("cubic Simpson", simpson(polynomial, a, b, panels),
                          exact, 1e-10);
                    cubicCases++;
                    if (c2 == 0 && c3 == 0) {
                        close("affine trapezoid",
                              trapezoid(polynomial, a, b, panels),
                              exact, 1e-10);
                        affineCases++;
                    }
                }
            }
        }

        Random random = new Random(4402026L);
        int analyticCases = 0;
        for (int trial = 0; trial < 1200; trial++) {
            double a = -1.0 + 2.0 * random.nextDouble();
            double b = a + 0.25 + 1.75 * random.nextDouble();
            final int frequency = 1 + random.nextInt(5);
            DoubleUnaryOperator f = x -> Math.sin(frequency * x);
            double exact = (Math.cos(frequency * a)
                           - Math.cos(frequency * b)) / frequency;
            int panels = 64 + 2 * random.nextInt(50);
            close("sine trapezoid", trapezoid(f, a, b, panels),
                  exact, 0.01);
            close("sine Simpson", simpson(f, a, b, panels),
                  exact, 2e-5);
            close("sine adaptive",
                  adaptiveSimpson(f, a, b, 1e-10, 25),
                  exact, 1e-8);
            analyticCases++;
        }

        DoubleUnaryOperator square = x -> x * x;
        DoubleUnaryOperator quartic = x -> x * x * x * x;
        double exactSquare = 1.0 / 3.0;
        double exactQuartic = 1.0 / 5.0;
        double trapRatio = (trapezoid(square, 0, 1, 16) - exactSquare)
                / (trapezoid(square, 0, 1, 32) - exactSquare);
        double simpsonRatio = (simpson(quartic, 0, 1, 8) - exactQuartic)
                / (simpson(quartic, 0, 1, 16) - exactQuartic);
        close("trapezoid refinement rate", trapRatio, 4.0, 1e-8);
        close("Simpson refinement rate", simpsonRatio, 16.0, 1e-6);

        close("adaptive exp",
              adaptiveSimpson(Math::exp, 0, 1, 1e-12, 30),
              Math.E - 1, 1e-11);
        close("adaptive sine", adaptiveSimpson(Math::sin, 0, Math.PI,
                                               1e-12, 30), 2.0, 1e-11);
        close("reversed integral",
              adaptiveSimpson(Math::sin, Math.PI, 0,
                              1e-12, 30), -2.0, 1e-11);
        close("zero width", simpson(Math::sin, 1, 1, 2), 0.0, 0.0);

        invalid(() -> trapezoid(null, 0, 1, 2));
        invalid(() -> simpson(x -> x, 0, 1, 3));
        invalid(() -> simpson(x -> x, 0, 1, 0));
        invalid(() -> trapezoid(x -> x, Double.NaN, 1, 2));
        invalid(() -> simpson(x -> x, 0, Double.POSITIVE_INFINITY, 2));
        invalid(() -> trapezoid(x -> x, 0, 1, MAX_PANELS + 1));
        invalid(() -> adaptiveSimpson(x -> x, 0, 1, 0, 20));
        invalid(() -> adaptiveSimpson(x -> x, 0, 1, 1e-6, 31));
        arithmeticError(() -> simpson(x -> Double.NaN, 0, 1, 2));
        arithmeticError(() -> adaptiveSimpson(
                x -> Double.POSITIVE_INFINITY, 0, 1, 1e-6, 20));
        depthError(() -> adaptiveSimpson(Math::exp, 0, 1, 1e-25, 0));

        System.out.println("Cubic Simpson exactness cases: "
                           + cubicCases + " PASS");
        System.out.println("Affine trapezoid exactness cases: "
                           + affineCases + " PASS");
        System.out.println("Seeded analytic sine cases: "
                           + analyticCases + " PASS");
        System.out.println("Refinement rates and adaptive smooth cases: PASS");
        System.out.println("Invalid, nonfinite and depth-limit cases: PASS");
    }

    public static void main(String[] args) {
        DoubleUnaryOperator square = x -> x * x;
        DoubleUnaryOperator quartic = x -> x * x * x * x;
        System.out.printf(Locale.ROOT,
                "Trapezoid x^2 [0,1], n=2: %.12f%n",
                trapezoid(square, 0, 1, 2));
        System.out.printf(Locale.ROOT,
                "Simpson x^2 [0,1], n=2: %.12f%n",
                simpson(square, 0, 1, 2));
        System.out.printf(Locale.ROOT,
                "Simpson x^4 [0,1], n=2: %.12f%n",
                simpson(quartic, 0, 1, 2));
        System.out.printf(Locale.ROOT,
                "Adaptive sin [0,pi]: %.12f%n",
                adaptiveSimpson(Math::sin, 0, Math.PI, 1e-12, 30));
        System.out.printf(Locale.ROOT,
                "Reversed adaptive sin [pi,0]: %.12f%n",
                adaptiveSimpson(Math::sin, Math.PI, 0, 1e-12, 30));
        verify();
    }
~~~

Compile/run with JDK 17 or newer:

~~~bash
javac NumericalQuadratureLesson.java
java NumericalQuadratureLesson
~~~

**Exact stdout observed during the Java verification run:**

~~~text
Trapezoid x^2 [0,1], n=2: 0.375000000000
Simpson x^2 [0,1], n=2: 0.333333333333
Simpson x^4 [0,1], n=2: 0.208333333333
Adaptive sin [0,pi]: 2.000000000000
Reversed adaptive sin [pi,0]: -2.000000000000
Cubic Simpson exactness cases: 12500 PASS
Affine trapezoid exactness cases: 500 PASS
Seeded analytic sine cases: 1200 PASS
Refinement rates and adaptive smooth cases: PASS
Invalid, nonfinite and depth-limit cases: PASS
~~~

Values are printed with **Locale.ROOT** and 12 digits after the decimal point so output does not depend on machine locale. PASS lines are printed only after their corresponding checks complete; if a discrepancy is found, the program throws AssertionError.

## 23. Testing 12,500 Cases of Simpson on Polynomials of Degree ≤3

The code tests every polynomial of degree at most three with integer coefficients:

~~~text
f(x)=c0+c1*x+c2*x²+c3*x³.

Each ck in {-2,-1,0,1,2}.
Number of coefficient tuples = 5^4 = 625.
~~~

For each polynomial, test **5 intervals**:

~~~text
[-2,-1], [-1,1], [0,1], [0,2], [-2,2].
~~~

And **4 even panel counts**:

~~~text
n in {2,4,8,16}.
~~~

Total:

~~~text
625 * 5 * 4 = 12500 Simpson checks.
~~~

The oracle does not use Simpson: it evaluates the polynomial antiderivative

~~~text
F(x)=c0*x+(c1/2)*x²+(c2/3)*x³+(c3/4)*x⁴,
I=F(b)-F(a).
~~~

The code compares Simpson's result against I within tolerance **1e−10** to allow double rounding. This is a strong test because Simpson must hold for all degree ≤3 polynomials, not just a few isolated examples.

## 24. Testing 500 Cases of Trapezoid on Affine Functions

Within the same polynomial set, when c2=c3=0, we have f(x)=c0+c1x, an affine function. Trapezoid must integrate it exactly up to rounding error.

With 5 choices each for c0,c1, there are 25 affine functions. Across 5 intervals and 4 panel counts:

~~~text
25 * 5 * 4 = 500 trapezoid checks.
~~~

The oracle remains integration via the antiderivative, never relying on Simpson to generate expectations. If the trapezoidal formula omits the 1/2 endpoint factor or double-counts a node, this test will catch it.

## 25. Testing 1,200 Sine Intervals and Adaptive Simpson

For f(x)=sin(ωx), the antiderivative is −cos(ωx)/ω when ω≠0. Exact integral:

~~~text
I = [cos(ωa)-cos(ωb)]/ω.
~~~

The code uses Random(4402026L) to generate **1,200** cases: a and b are reals with positive interval length, ω is an integer from 1 to 5; even n in 64..162 in steps of 2.

Each case is compared with the analytical value across three methods:

- Composite trapezoid, absolute tolerance 0.01 for the generated test domain.
- Composite Simpson, absolute tolerance 2e−5.
- Adaptive Simpson with tol 1e−10, checked against true value within 1e−8.

Tolerances here are **specific test thresholds** for the generated data domain, not general guarantees of each method for arbitrary ω or intervals.

In addition, tests cover adaptive sin on [0,π] and [π,0], integral of exp on [0,1] equaling e−1, and refinement ratios near 4 and 16 for x²/x⁴. All results passed the Java check.

## 26. Notes on Absolute and Relative Error

**Absolute error:**

~~~text
E_abs = |approximation - I|.
~~~

**Relative error:** usually |approximation−I|/|I| when I≠0. When I≈0, relative error can blow up or become meaningless, even when absolute error is tiny.

In adaptive Simpson, the code takes an **absolute tolerance**. If a problem has large-amplitude integrals, a combined absolute + relative criterion can be used, e.g.:

~~~text
tol_effective = max(absTol, relTol*abs(estimate)).
~~~

However, because estimate can suffer cancellation or undersampling, this too is only a **control strategy**, not a replacement for a mathematical error bound.

If the integral will be added/subtracted for probability, energy, or currency, check **measurement units and input magnitudes**. An absolute error of 1e−6 may be acceptable in meters yet unsuitable in a sensitive domain.

## 27. Coding Bugs and Method Misconceptions

1. **Using odd n with composite Simpson's 1/3** even though the formula requires even n.
2. **Confusing n panels with n points**, omitting endpoint b.
3. **Assigning Simpson weights 1–2–4–2–...** instead of the 1–4–2–4–...–1 pattern.
4. **Forgetting the h/3 factor** in Simpson or h/2 in trapezoid with 1–2–...–1 weights.
5. **Multiplying by h twice** when summing Simpson blocks that already include width scaling.
6. **Applying smooth-function error formulas to discontinuous functions**, then claiming O(h⁴).
7. **Assuming Simpson is exact for all polynomials**, when it is exact only up to degree three.
8. **Not handling reversed limits**, producing the wrong sign.
9. **Dividing by b−a when a=b** and getting unexpected 0 or NaN.
10. **Accepting NaN/Infinity returns from f**, corrupting the sum.
11. **Increasing n infinitely when results stop improving**, wasting time against rounding noise.
12. **Failing to notice collapsed nodes** when h is too small relative to a's magnitude.
13. **Comparing doubles with == to verify integrals**, ignoring legitimate rounding error.
14. **Confusing O(h⁴) accuracy with four decimal places**.
15. **Using adaptive Simpson's /15 as an absolute error bound for every function**, even though it is an estimate.
16. **Failing to halve tol across both halves**, breaking the intended total error budget.
17. **Returning results when depth runs out despite unmet criteria**, giving misleadingly confident-looking numbers.
18. **Undersampling peaks/oscillations**, especially on high-frequency periodic functions.
19. **Using closed Simpson on functions with endpoint singularities**, even though f(a)=Infinity.
20. **Not checking error sign by convexity/concavity**, easily flipping the I−T formula.
21. **Forgetting Kahan cannot fix a wrong model**, only reducing part of summation error.
22. **Believing comparing two grids always proves correctness**, even when both grids alias identically.
23. **Applying Simpson's even-n constraint to trapezoid**, unnecessarily restricting input.
24. **Not capping f call costs**, especially when f is expensive or stateful.
25. **Using a callback whose value changes across calls**, breaking consistency across shared nodes.
26. **Forgetting to check double overflow in b−a**, even when a and b individually are finite.
27. **Confusing Simpson's 1/3 with Simpson's 3/8:** the 3/8 rule uses three subintervals, has a different formula, and is not implemented in this demo.

## 28. Practice Exercises

**Exercise 1 — Trapezoid:** compute T_2 for f(x)=x² on [0,1], compare with 1/3, and explain the 1/24 error.

**Exercise 2 — Simpson:** compute S_2 for the same problem, explain why it equals 1/3.

**Exercise 3 — Quartic:** compute S_2 for f(x)=x⁴, compare with 1/5, confirm error 1/120; compute S_4 and verify the error ratio of 16.

**Exercise 4 — Weights:** for n=6, write the full weight sequence for trapezoid and Simpson; explain which nodes are counted twice across adjacent blocks.

**Exercise 5 — Signed error:** for f(x)=x² and a<b, use f''=2 to explain why trapezoid overestimates the true value.

**Exercise 6 — Choosing n:** for [a,b]=[0,1], M2=8, and ε=10^−4, compute the minimum n sufficient for the trapezoid bound; do the same for M4=24 and Simpson, remembering to round n up to even.

**Exercise 7 — Exact polynomials:** explain why Simpson is exact for all cubic polynomials and trapezoid is exact for all affine functions; try negative coefficients and asymmetric intervals.

**Exercise 8 — Adaptive:** build a table of S, S2, delta, delta/15 on [0,1] for f(x)=x⁴; note why Richardson correction helps.

**Exercise 9 — Corner function:** for f(x)=|x| on [−1,1], compare results when splitting the integral at 0 vs. not splitting.

**Exercise 10 — Sine/cosine aliasing:** evaluate f at nodes x_i=2πi/8 for cos(8x); why do the nodes fail to reflect the true integral?

**Exercise 11 — Cost:** measure f evaluation counts of trapezoid, Simpson, and adaptive on functions with uneven curvature.

**Exercise 12 — Tolerance:** try tol=1e−4,1e−8,1e−12 for adaptive Simpson on exp(x) over [0,1]; compare f call counts and true error against e−1.

**Exercise 13 — Hard nonlinearities:** examine sqrt(x) at 0 and 1/sqrt(x) at 0; see why one remains finite yet lacks bounded derivatives while the other cannot be evaluated at the endpoint.

**Exercise 14 — Sign preservation:** test combinations with f(x)=x, f(x)=sin x, reversed limits, and equal limits.

**Exercise 15 — Test suite:** reproduce the 12,500 Simpson polynomial cases and 500 affine trapezoid cases across coefficient/interval/n sets, using the antiderivative as oracle.

## 29. Quick Selection Table and Conclusion

| Need | Suitable rule | Notes |
| --- | --- | --- |
| Simple / near-linear function, moderate accuracy | Composite trapezoid | n≥1, O(n), error typically O(h²) |
| Smooth function, high accuracy with fewer samples | Composite Simpson's 1/3 | even n, error typically O(h⁴) |
| Curvature concentrated in a few regions | Adaptive Simpson | /15 estimate, depth cap, not guaranteed for all f |
| Discontinuous function with known jumps | Split integral at jumps | Do not apply smooth derivative bounds across jumps |
| Very rapidly oscillating function | Frequency analysis / specialized quadrature | Avoid aliasing on coarse meshes |
| Singularity at an endpoint | Change of variables / singularity subtraction / proper quadrature | Avoid closed rules evaluating at infinity |
| Fixed sample measurements only | Trapezoid or Simpson if mesh fits | Do not assume knowledge at unmeasured nodes |

**Core idea:** trapezoid replaces curves with straight segments; Simpson replaces them with parabolic arcs and requires an **even panel count**. For sufficiently smooth functions, global error typically shrinks like h² or h⁴. When the required resolution is unknown ahead of time, adaptive Simpson refines hard regions using two-level comparison and /15 correction, while still requiring recursion limits and understanding estimator assumptions. In Java, add input validation, finite f checks, distinct double node checks, and test suites against independent antiderivatives to turn mathematical formulas into reliable numerical computation.
