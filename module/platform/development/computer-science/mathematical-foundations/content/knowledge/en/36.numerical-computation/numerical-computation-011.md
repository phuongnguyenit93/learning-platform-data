# Numerical integration and step-size vs. error trade-offs

Definite integrals represent continuous cumulative sums, yet many functions in science and engineering do not have closed-form antiderivatives or are too difficult to integrate analytically. **Numerical integration** replaces the integral with a finite sum of function values at selected points. Accuracy depends on the sampling rule, grid step size, function smoothness, and machine computation error.

Reducing the grid step usually makes discretization error smaller, but increases the number of points to evaluate. As the number of operations grows, computational cost and accumulated rounding error can also increase. Therefore, choosing the smallest possible step does not always yield the best result. We must balance truncation error, rounding error, cost, and target accuracy.

In the COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS module, this topic connects limits, function approximation, Riemann sums, and error analysis. This lesson constructs the rectangle, midpoint, trapezoidal, and Simpson's rules; analyzes orders of convergence; estimates errors; explains the trade-off between grid step size and error; and then presents step-size selection, adaptive refinement, and result verification.

## 1. Definite integrals and the approximation idea

Given an integrable function \(f\) on the interval \([a,b]\). The definite integral:

\[
I=\int_a^b f(x)\,dx
\]

can be understood as the limit of Riemann sums as the maximum width of the subintervals approaches 0.

Partition the interval \([a,b]\) into \(n\) equal subintervals; the grid step size is:

\[
\boxed{h=\frac{b-a}{n}}
\]

Grid nodes:

\[
x_i=a+ih,\qquad i=0,1,\ldots,n
\]

A numerical integration rule has the form of a weighted sum:

\[
\boxed{
Q_h=\sum_{i=0}^{n}w_i f(x_i)
}
\]

where \(w_i\) are weights depending on the method and grid step. Some methods sample at the grid nodes; the midpoint method samples at the center of each subinterval.

The absolute error of the approximation:

\[
E=I-Q_h
\]

and the error magnitude:

\[
|E|=\left|I-Q_h\right|
\]

If \(I\ne0\), the relative error is:

\[
E_{rel}=\frac{|I-Q_h|}{|I|}
\]

When the integral is near 0 due to cancellation between positive and negative parts, the relative error can be very large even when the absolute error is small. In that case, report the absolute error or an appropriate reference scale.

## 2. Rectangle rules

The simplest idea is to replace the area under the graph on each subinterval with the area of a rectangle.

### 2.1. Left rectangle rule

Take the function value at the left endpoint of each subinterval:

\[
\boxed{
L_n=h\sum_{i=0}^{n-1}f(x_i)
}
\]

For increasing functions, left rectangles generally lie below the graph; for decreasing functions, they generally lie above the graph. This is an observation about the sign of the error under corresponding monotonicity conditions, not a conclusion for every function.

### 2.2. Right rectangle rule

Take the value at the right endpoint:

\[
\boxed{
R_n=h\sum_{i=1}^{n}f(x_i)
}
\]

For increasing functions, right rectangles generally lie above the graph; for decreasing functions, they generally lie below the graph.

### 2.3. Error order

If \(f\) has a bounded first derivative and is sufficiently smooth, the composite left/right rules have global error:

\[
|I-L_n|=O(h),\qquad |I-R_n|=O(h)
\]

The notation \(O(h)\) means there exists a constant \(C\), independent of sufficiently small \(h\), such that the error does not exceed \(Ch\).

To reduce the error by approximately 10 times by reducing the grid step, a first-order rule typically needs roughly 10 times as many subintervals.

## 3. Midpoint rule

On each subinterval \([x_i,x_{i+1}]\), the midpoint rule takes the value at:

\[
m_i=\frac{x_i+x_{i+1}}2
\]

Composite sum:

\[
\boxed{
M_n=h\sum_{i=0}^{n-1}f\left(x_i+\frac h2\right)
}
\]

The method uses one point in the middle of each subinterval. For sufficiently smooth functions, the error is second-order:

\[
|I-M_n|=O(h^2)
\]

If \(f''\) is continuous and:

\[
|f''(x)|\le M_2,\qquad a\le x\le b
\]

then we have the bound:

\[
\boxed{
|I-M_n|
\le
\frac{(b-a)h^2}{24}M_2
}
\]

Midpoint is usually more accurate than left/right rectangles with the same number of subintervals when the function is smooth, because first-order errors cancel in the symmetric approximation.

## 4. Trapezoidal rule

On each subinterval, the trapezoidal rule replaces the graph with the line segment connecting the two endpoints. The area of the trapezoid on the \(i\)-th subinterval:

\[
\frac h2[f(x_i)+f(x_{i+1})]
\]

Summing over the subintervals:

\[
\boxed{
T_n=
h\left[
\frac12f(x_0)
+\sum_{i=1}^{n-1}f(x_i)
+\frac12f(x_n)
\right]
}
\]

If \(f\) has a continuous second derivative and:

\[
|f''(x)|\le M_2
\]

then the global error satisfies:

\[
\boxed{
|I-T_n|
\le
\frac{(b-a)h^2}{12}M_2
}
\]

Hence:

\[
|I-T_n|=O(h^2)
\]

The trapezoidal rule is also a composite Newton–Cotes formula. For convex functions, the secant segment lies above the graph; for concave functions, it lies below, so the sign of the error can be deduced when the function is convex/concave on the entire interval.

## 5. Simpson's rule

Simpson's rule approximates the function using a quadratic polynomial passing through three consecutive points. On a pair of subintervals of width \(h\), the formula is:

\[
\int_{x_0}^{x_2}f(x)\,dx
\approx
\frac h3[f(x_0)+4f(x_1)+f(x_2)]
\]

For composite Simpson's rule, the number of subintervals \(n\) must be an even number. The formula:

\[
\boxed{
S_n=
\frac h3
\left[
f(x_0)+f(x_n)
+4\sum_{\substack{i=1\\i\text{ odd}}}^{n-1}f(x_i)
+2\sum_{\substack{i=2\\i\text{ even}}}^{n-2}f(x_i)
\right]
}
\]

If \(f\) has a continuous fourth derivative and:

\[
|f^{(4)}(x)|\le M_4
\]

then the composite error has the bound:

\[
\boxed{
|I-S_n|
\le
\frac{(b-a)h^4}{180}M_4
}
\]

Therefore:

\[
|I-S_n|=O(h^4)
\]

Simpson's rule has a higher order of convergence than the midpoint and trapezoidal rules when the function is sufficiently smooth. However, if the function has kinks, lacks higher derivatives, or has singularities, the fourth-order advantage can be lost.

### 5.1. Why is Simpson exact for cubic polynomials?

Simpson's rule on a pair of subintervals has algebraic degree of precision three: it computes the exact integral of every polynomial of degree at most 3. Even though the interpolating formula uses a quadratic polynomial, symmetry causes the error of the cubic component to cancel out.

This property explains why the leading error depends on the fourth derivative.

## 6. Example comparing the rules

Consider the integral:

\[
I=\int_0^1x^2\,dx=\frac13
\]

Choose \(n=2\) subintervals, so \(h=1/2\).

Function values:

\[
f(0)=0,\quad f(1/4)=1/16,\quad
f(1/2)=1/4,\quad f(3/4)=9/16,\quad f(1)=1
\]

With composite trapezoidal:

\[
T_2=\frac12
\left[
\frac12f(0)+f(1/2)+\frac12f(1)
\right]
=\frac38
\]

Absolute error:

\[
|I-T_2|=\left|\frac13-\frac38\right|=\frac1{24}
\]

With composite midpoint:

\[
M_2=\frac12
\left[
f(1/4)+f(3/4)
\right]
=\frac5{16}
\]

Absolute error:

\[
|I-M_2|=\left|\frac13-\frac5{16}\right|=\frac1{48}
\]

With Simpson, \(n=2\) is a valid even number of subintervals:

\[
S_2=\frac{1/2}{3}
\left[
f(0)+4f(1/2)+f(1)
\right]
=\frac13
\]

Simpson yields the exact result because \(x^2\) is a quadratic polynomial.

This example illustrates the order of accuracy of each method. It does not mean Simpson is always exact for every function or every grid.

## 7. Order of convergence and effect of grid step size

For sufficiently smooth functions, the global discretization error typically has the form:

\[
\boxed{|E_{disc}(h)|\approx C h^p}
\]

Where:

- \(h\) is the grid step size.
- \(p\) is the order of convergence of the method.
- \(C\) depends on the function, integration interval, and method.

Typical orders:

| Composite method | Global error order |
|---|---:|
| Left/right rectangle | \(O(h)\) |
| Midpoint | \(O(h^2)\) |
| Trapezoidal | \(O(h^2)\) |
| Composite Simpson | \(O(h^4)\) |

When halving \(h\), the discretization error is expected to decrease by roughly:

- One half for a 1st-order method.
- One quarter for a 2nd-order method.
- One sixteenth for a 4th-order method.

These ratios describe the asymptotic regime when \(h\) is sufficiently small and smoothness assumptions hold. On overly coarse grids, error may not yet follow the predicted ratio.

## 8. Decomposing sources of error

Numerical computation results do not suffer only from the error of the integration rule. Several sources can be distinguished:

### 8.1. Discretization or truncation error

This is the difference between the exact integral and the integration rule evaluated in exact arithmetic:

\[
E_{disc}=I-Q_h
\]

It arises because we replace a continuous integral with finitely many sample points. For a method of order \(p\), this error typically decreases as \(h^p\).

### 8.2. Rounding error

Computers represent real numbers with finitely many bits. Many operations cannot be represented exactly, so results are rounded.

If there are \(N\) sequential additions, accumulated error in the worst case can grow with the number of additions. Since \(N\approx(b-a)/h\), reducing \(h\) increases the number of operations.

### 8.3. Function evaluation error

Values \(f(x_i)\) may also be computed approximately. If the function is evaluated via a complex algorithm, errors in the function can propagate into the integral sum.

### 8.4. Data and model error

Input parameters, measured data, or the function model may be inaccurate. Reducing the grid step does not fix discrepancies in the data or model.

### 8.5. Total error

A conceptual model:

\[
\boxed{
E_{total}
=
E_{disc}+E_{round}+E_{eval}+E_{data}
}
\]

This is the signed sum of errors under the chosen decomposition. When only a magnitude bound is needed, the triangle inequality can be used:

\[
|E_{total}|
\le
|E_{disc}|+|E_{round}|+|E_{eval}|+|E_{data}|
\]

The components may interact and are not necessarily independent. This model serves to organize analysis and does not always yield a single exact formula.

## 9. Why is reducing grid step not always better?

With \(h=(b-a)/n\), reducing \(h\) increases the number of subintervals \(n\). This has two opposing effects:

1. Discretization error usually decreases because the rule approximates the graph by segments or polynomials over smaller intervals.
2. The number of function evaluations and additions increases, raising computation time, memory (if samples are stored), and the risk of accumulating rounding error.

In floating-point arithmetic, an approximate model for total error is sometimes expressed as:

\[
\boxed{
E(h)\approx C_1h^p+C_2\frac{\varepsilon_{mach}}h
}
\]

Where:

- \(C_1h^p\) represents discretization error.
- \(\varepsilon_{mach}\) is machine precision.
- \(C_2\varepsilon_{mach}/h\) is a conservative model for accumulated error when operation count scales as \(1/h\).

This is a simple analytical model, not a universal bound for every implementation. Summation method, weight calculation, function evaluation, and data structures can alter the rounding component. Compensated or pairwise summation usually reduces cumulative error compared to simple sequential summation.

The model shows that as \(h\) decreases, the first component goes down while the second component can go up. Therefore, a balanced grid step may exist that trades off the two error sources.

## 10. Estimating the balanced grid step

Consider the model:

\[
E(h)\approx C_1h^p+C_2\frac{\varepsilon_{mach}}h
\]

with \(C_1,C_2>0\), \(p>0\). To find the minimum of the model, differentiate with respect to \(h\):

\[
E'(h)=pC_1h^{p-1}
-C_2\varepsilon_{mach}h^{-2}
\]

Set \(E'(h)=0\):

\[
pC_1h^{p-1}
=
C_2\varepsilon_{mach}h^{-2}
\]

Hence:

\[
pC_1h^{p+1}=C_2\varepsilon_{mach}
\]

Therefore:

\[
\boxed{
h_{opt}
=
\left(
\frac{C_2\varepsilon_{mach}}{pC_1}
\right)^{1/(p+1)}
}
\]

The formula shows that the balanced step depends on the method order, machine precision, and problem error constants.

### 10.1. Interpretation by method order

Ignoring problem-dependent constants:

\[
h_{opt}=O\left(
\varepsilon_{mach}^{1/(p+1)}
\right)
\]

For example:

- 1st-order method: \(h_{opt}\) scales as \(\varepsilon_{mach}^{1/2}\).
- 2nd-order method: scales as \(\varepsilon_{mach}^{1/3}\).
- 4th-order method: scales as \(\varepsilon_{mach}^{1/5}\).

This is a scaling rule from a simple error model. In practice, do not take this formula as a fixed grid step without estimating \(C_1,C_2\) and checking actual error.

### 10.2. Why can higher-order methods use coarser grids?

For the same discretization error level, a higher-order method typically needs fewer subintervals when the function is sufficiently smooth. This reduces function evaluations and can lower cost.

However, higher-order methods usually require more function values per rule, stronger smoothness conditions, and can be more sensitive to singularities or oscillations. Method selection must be based on both function structure and evaluation cost.

## 11. Rounding error in integral sums

A composite integration rule typically has the form:

\[
Q_h=h\sum_{i=0}^{n}w_i f(x_i)
\]

with weights \(w_i\) of finite magnitude. When summing sequentially, each addition can introduce a rounding error. When the number of terms is large, errors can accumulate.

Standard floating-point arithmetic model for an operation:

\[
fl(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le\varepsilon_{mach}
\]

where \(\circ\) is a supported operation and ignoring overflow, underflow, or subnormal numbers.

For a sum \(s=\sum_{i=1}^{N}y_i\), the relative error bound for sequential summation typically has the factor:

\[
\gamma_{N-1}
=
\frac{(N-1)\varepsilon_{mach}}
{1-(N-1)\varepsilon_{mach}}
\]

when \((N-1)\varepsilon_{mach}<1\). The absolute error is bounded roughly by:

\[
|\widehat s-s|
\lesssim
\gamma_{N-1}\sum_{i=1}^{N}|y_i|
\]

With \(N\) proportional to \(1/h\), this factor can grow as \(1/h\). This provides a basis for the \(C_2\varepsilon_{mach}/h\) component in the trade-off model above.

If positive and negative terms cancel heavily, the sum is ill-conditioned: the sum of absolute values can be much larger than the absolute value of the sum. Then the relative error of the result can be large even when individual addition rounding errors are small.

### 11.1. Kahan compensated summation

Kahan compensated summation tracks a correction variable to retain the small part lost during addition:

~~~text
sum = 0
correction = 0

for each value y:
    adjusted = y - correction
    temporary = sum + adjusted
    correction = (temporary - sum) - adjusted
    sum = temporary
~~~

This method usually reduces accumulated error in long sums, though it does not eliminate all error sources and does not replace analyzing the conditioning of the problem.

### 11.2. Pairwise summation

Pairwise summation splits a sequence into two halves, sums each half, and adds the two results. Addition depth drops from \(O(N)\) to \(O(\log N)\), typically improving accuracy over sequential summation.

For numerical integration, compensated or pairwise summation can be used to control summation error when the number of grid points is large.

## 12. Estimating error via grid refinement

In many problems, we do not know the exact integral or higher derivatives to use theoretical bounds. Error can be estimated by computing on two grids of different resolutions.

Suppose a method has error expansion:

\[
Q_h=I+Ch^p+O(h^{p+1})
\]

and we also compute on a grid with step \(h/2\):

\[
Q_{h/2}=I+C(h/2)^p+O(h^{p+1})
\]

Taking the difference:

\[
Q_{h/2}-Q_h
\approx
Ch^p(2^{-p}-1)
\]

This yields an error estimate for the finer result:

\[
\boxed{
|I-Q_{h/2}|
\approx
\frac{|Q_{h/2}-Q_h|}{2^p-1}
}
\]

The formula holds in the asymptotic regime when the leading error term dominates and the convergence rate has stabilized.

### 12.1. Richardson extrapolation

From two approximations:

\[
Q_h=I+Ch^p+\cdots
\]

\[
Q_{h/2}=I+C\frac{h^p}{2^p}+\cdots
\]

we eliminate the leading error component to obtain:

\[
\boxed{
Q_{R}
=
\frac{2^pQ_{h/2}-Q_h}{2^p-1}
}
\]

Richardson extrapolation can achieve a higher order if the error expansion is sufficiently smooth and the assumptions are satisfied.

### 12.2. Trapezoidal rule example

For the composite trapezoidal rule, \(p=2\). Hence:

\[
|I-T_{h/2}|
\approx
\frac{|T_{h/2}-T_h|}{3}
\]

and:

\[
T_R=\frac{4T_{h/2}-T_h}{3}
\]

This method helps estimate error without needing to know the exact value of the integral.

## 13. Adaptive integration

A uniform grid uses the same step across the entire interval. However, there are regions where the function changes slowly and regions where it changes rapidly. Using a small step everywhere can be wasteful; using a large step in rapidly varying regions can create large errors.

**Adaptive integration** adjusts the step size according to local error estimates:

1. Compute an approximation on an interval.
2. Split the interval into smaller parts and recompute.
3. Estimate error from the difference between approximations.
4. If error exceeds the tolerance, continue splitting the interval.
5. If error is sufficiently small, accept the result.
6. Sum the results across all accepted intervals.

### 13.1. Adaptive bisection with Simpson

For an interval \([a,b]\), compute the Simpson approximation \(S\). Bisect at \(m=(a+b)/2\), compute Simpson on the two halves, and call their sum \(S_2\).

With fourth-order leading error, estimate:

\[
\boxed{
E_{local}\approx\frac{|S_2-S|}{15}
}
\]

A commonly used correction:

\[
S_{corrected}
=
S_2+\frac{S_2-S}{15}
\]

If the error estimate is smaller than the local tolerance, accept the result; otherwise, continue splitting both halves.

The factor 15 comes from the ratio \(2^4-1\) when halving the step. This estimate assumes the region is in the asymptotic convergence regime and the function is sufficiently smooth. If the function has singularities, discontinuities, or rapid oscillations, adjust the method or split the interval at special points.

### 13.2. Tolerance allocation

If the full interval is divided into subintervals \(I_j\), local tolerances \(\tau_j\) can be set such that:

\[
\sum_j\tau_j\le\tau
\]

where \(\tau\) is the desired global tolerance. Tolerance allocation should consider subinterval length, function magnitude, and error estimates per region.

## 14. Gauss quadrature and number of sample points

Newton–Cotes rules such as trapezoidal and Simpson use equally or nearly equally spaced points. Gauss quadrature chooses both node locations and weights to integrate polynomials of the highest possible degree exactly for a given number of points.

On the standard interval \([-1,1]\), \(n\)-point Gauss–Legendre quadrature has the form:

\[
\boxed{
\int_{-1}^{1}f(x)\,dx
\approx
\sum_{i=1}^{n}w_if(x_i)
}
\]

and is exact for all polynomials of degree at most \(2n-1\).

For an interval \([a,b]\), change variables:

\[
x=\frac{a+b}{2}+\frac{b-a}{2}t
\]

giving:

\[
\int_a^b f(x)\,dx
=
\frac{b-a}{2}
\int_{-1}^{1}
f\left(
\frac{a+b}{2}+\frac{b-a}{2}t
\right)dt
\]

Gauss quadrature usually achieves high accuracy with few function evaluations if the function is smooth. However, node locations are non-uniform and implementation is more complex; for functions with singularities or discontinuities, split the interval or apply suitable transformations.

## 15. Improper integrals and singularities

If the integration interval is infinite or the function is unbounded at an endpoint, a uniform-grid formula cannot be applied mechanically over the whole domain.

For example:

\[
\int_0^1\frac1{\sqrt{x}}\,dx
\]

is an improper integral yet converges. One can substitute \(x=t^2\), \(dx=2t\,dt\), obtaining:

\[
\int_0^1\frac1{\sqrt{x}}\,dx
=
\int_0^1 2\,dt=2
\]

The substitution removes the endpoint singularity in the new expression.

For integrals over infinite domains, a variable substitution can map the domain to a finite interval, or the domain can be split with the tail controlled. Before choosing a grid step, verify whether the integral converges and whether the function is sufficiently smooth on the intervals being integrated.

If the function has interior discontinuities or singularities, split the interval at those points and apply an appropriate rule on each piece.

## 16. How to choose a grid step in practice

There is no single optimal step \(h\) formula applicable to every function. A practical workflow:

1. **Identify tolerance:** what is the required absolute or relative error?
2. **Inspect smoothness:** what order derivatives does the function have, and are there singularities, discontinuities, or rapid oscillations?
3. **Choose a rule:** trapezoidal, midpoint, Simpson, Gauss, or adaptive.
4. **Estimate discretization error:** use derivative bounds if available or compare two grids.
5. **Check cost:** number of function evaluations, runtime, and memory.
6. **Check rounding error:** especially when the number of subintervals is very large, the sum has cancellation, or the function is evaluated unstably.
7. **Refine in a controlled way:** reduce \(h\) and observe whether estimated error decreases at the expected order.
8. **Stop when tolerance is met:** do not continue refining if error has hit a floor due to rounding or data noise.
9. **Report:** state the method, \(n\), \(h\), error estimate, and stopping criterion.

### 16.1. Method selection table

| Situation | Suggested method |
|---|---|
| Simple function, quick implementation needed | Composite trapezoidal |
| Smooth function needing 2nd-order accuracy | Midpoint or trapezoidal |
| Function with good 4th derivative | Composite Simpson |
| Smooth function needing many digits with few points | Gauss quadrature |
| Variation differs across regions | Adaptive integration |
| Singularities or discontinuities present | Split interval or change variables first |
| Very large number of points | Combine appropriate rule with compensated/pairwise summation |

## 17. Common mistakes

1. **Assuming reducing \(h\) always improves results:** discretization error decreases, yet rounding error and cost can increase.
2. **Confusing subinterval count with node count:** \(n\) uniform subintervals have \(n+1\) nodes.
3. **Using wrong endpoint weights in trapezoidal rule:** both endpoints have weight \(1/2\).
4. **Using Simpson with an odd number of subintervals:** standard composite Simpson requires \(n\) to be even.
5. **Confusing error orders:** left/right rectangles are typically 1st-order; midpoint and trapezoidal 2nd-order; Simpson 4th-order when sufficiently smooth.
6. **Applying derivative bounds when derivatives are unbounded:** check assumptions first.
7. **Using relative error when the integral is near 0:** a small denominator makes the metric unstable; inspect absolute error.
8. **Treating two-grid estimates as absolute guarantees:** Richardson and differences between two grids rely on asymptotic behavior, which can fail when the function is not smooth.
9. **Ignoring function evaluation error:** an integration rule cannot be arbitrarily more accurate than the function data.
10. **Summing a very long sum sequentially without considering rounding:** use compensated or pairwise summation when needed.
11. **Using a uniform grid for functions with singularities:** split the interval or change variables.
12. **Stopping solely because two approximations are close:** check convergence order, tolerance, and the possibility that both suffer from model error.
13. **Confusing theoretical accuracy with actual accuracy:** discretization error bounds do not include all machine and data errors.

## 18. Self-check exercises

**Exercise 1.** What is the uniform grid step on the interval \([a,b]\) with \(n\) subintervals?

**Answer:**

\[
h=\frac{b-a}{n}
\]

**Exercise 2.** What is the composite trapezoidal rule formula?

**Answer:**

\[
T_n=h\left[
\frac12f(x_0)+
\sum_{i=1}^{n-1}f(x_i)+
\frac12f(x_n)
\right]
\]

**Exercise 3.** What global error order do the midpoint and trapezoidal rules have when the function is sufficiently smooth?

**Answer:** Second-order, \(O(h^2)\).

**Exercise 4.** What property must the number of subintervals satisfy for composite Simpson's rule?

**Answer:** The number of subintervals must be even.

**Exercise 5.** When halving the step size \(h\), how does fourth-order discretization error typically change?

**Answer:** It decreases by approximately \(2^4=16\) times in the asymptotic regime.

**Exercise 6.** Why does the number of operations increase when reducing the grid step?

**Answer:** Because the number of subintervals \(n=(b-a)/h\) grows inversely proportional to \(h\).

**Exercise 7.** In the model \(E(h)\approx C_1h^p+C_2\varepsilon_{mach}/h\), what do the two components represent?

**Answer:** The first component describes discretization error; the second describes a conservative model for accumulated rounding error that grows with the number of operations.

**Exercise 8.** What is Richardson's formula for two grids with step sizes \(h\) and \(h/2\)?

**Answer:**

\[
Q_R=\frac{2^pQ_{h/2}-Q_h}{2^p-1}
\]

**Exercise 9.** When should adaptive integration be used?

**Answer:** When variation or local error changes significantly across the domain, so a fine grid is used in difficult regions and a coarse grid in easy regions.

**Exercise 10.** Why should Simpson's rule not be applied directly across a discontinuity?

**Answer:** The smoothness assumptions used to derive fourth-order error are not satisfied; split the domain at the discontinuity and handle each part separately.

**Exercise 11.** How does Kahan compensated summation help numerical integration?

**Answer:** It reduces accumulated error when summing many terms by tracking the adjustment lost due to rounding.

## Conclusion

Numerical integration replaces a definite integral with a weighted sum of function values. Left/right rectangle rules have first-order global error; midpoint and trapezoidal rules are second-order; composite Simpson's rule is fourth-order when the function is sufficiently smooth and the number of subintervals is even. Gauss quadrature and adaptive integration provide effective options in appropriate situations.

A small grid step reduces discretization error, yet increases function evaluations and additions. In floating-point arithmetic, rounding error can accumulate, so total error does not necessarily keep decreasing as \(h\) becomes too small. The trade-off model between \(C_1h^p\) and \(C_2\varepsilon_{mach}/h\) explains why an optimal grid step may exist, though constants in the model must be estimated for each problem.

When implementing, choose a rule matching function smoothness, estimate error via theoretical bounds or grid refinement, check cost and rounding error, and stop when practical tolerance is met. Balancing error sources makes integration results reliable without unnecessary computation.
