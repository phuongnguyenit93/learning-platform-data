# Input, discretization, and roundoff errors

A numerical result is usually not exactly equal to the mathematical value we want to find. When measuring temperature, solving systems of equations, computing integrals, or simulating motion, discrepancies can arise from the initial data, from replacing a continuous problem with a discrete problem, or from arithmetic operations executed on a computer with finite precision.

These three sources of error must be distinguished:

- **Input data error** arises when the provided value already differs from the true or ideal value.
- **Discretization error** arises when a continuous model or an exact operation is replaced by a finite grid, time step, approximation formula, or finite system.
- **Computational (roundoff) error** arises due to finite number representation and rounding during algorithm execution.

A reliable algorithm needs to account for all three sources, along with the sensitivity of the problem to perturbations and the stability of the computational method. This lesson establishes how to measure error, decompose total error, analyze error propagation, examine examples of finite-difference and integration errors, study the floating-point arithmetic model, understand cancellation, and apply error-control principles.

## 1. Exact value and computed value

Suppose a problem requires computing a quantity:

\[
y=f(x)
\]

where \(x\) is the input data and \(f\) describes the exact computation or mathematical model. The computer receives measured data \(\widetilde{x}\), applies an approximation method, and returns a result \(\widehat{y}\).

We can distinguish:

- \(x\): ideal data or the exact input value according to the model.
- \(\widetilde{x}\): actual data measured, stored, or entered.
- \(y=f(x)\): exact result of the original mathematical problem.
- \(\widehat{y}\): final result computed by the algorithm.

The total error is:

\[
\boxed{e=\widehat{y}-y}
\]

For vector quantities, error can be measured using a norm:

\[
e=\widehat{y}-y,\qquad
\|e\|
\]

The exact value \(y\) is usually unknown in advance; therefore, in practice we use a high-precision reference solution, theoretical error bounds, convergence checks, or independent methods to evaluate the result.

## 2. Absolute error and relative error

Given the true value \(x\) and an approximate value \(\widetilde{x}\).

### Absolute error

Absolute error is defined as:

\[
\boxed{E_{\mathrm{abs}}=|\widetilde{x}-x|}
\]

It measures the difference in the same units as the quantity under consideration.

For example, the true value is \(10.0\) seconds and the measured value is \(10.2\) seconds:

\[
E_{\mathrm{abs}}=|10.2-10.0|=0.2\text{ seconds}
\]

### Relative error

If \(x\ne0\), relative error is:

\[
\boxed{
E_{\mathrm{rel}}=
\frac{|\widetilde{x}-x|}{|x|}
}
\]

Relative error is dimensionless and is often expressed as a percentage:

\[
E_{\mathrm{rel}}(\%)=100E_{\mathrm{rel}}
\]

With the example above:

\[
E_{\mathrm{rel}}=\frac{0.2}{10.0}=0.02=2\%
\]

Absolute error helps understand the discrepancy in practical units; relative error helps compare accuracy across quantities of different scales.

### When the true value is 0 or very close to 0

Relative error is undefined when \(x=0\), and can be very large when \(|x|\) is very small. In that case, one should use absolute error or another normalized scale meaningful to the problem.

### Signed error

Sometimes it is necessary to keep the sign:

\[
e=\widetilde{x}-x
\]

- \(e>0\): the approximate value is greater than the true value.
- \(e<0\): the approximate value is less than the true value.

The sign of the error helps analyze systematic bias, while the absolute value indicates the magnitude of the discrepancy.

## 3. Three main sources of error

### Input data error

Data may be inaccurate because:

- sensors have finite resolution;
- measurement devices have calibration bias;
- measurements suffer from environmental noise;
- data is rounded or has digits truncated;
- entered information is erroneous or incomplete.

For example, a sensor records a temperature of \(25.4^\circ C\), while the actual value at the time of measurement may be \(25.37^\circ C\). This discrepancy exists before the algorithm begins computing.

### Discretization error

Many continuous mathematical problems cannot be solved exactly in finitely many operations. We replace them with finite problems:

- replacing derivatives with finite differences;
- replacing integrals with weighted sums;
- replacing differential equations with time steps;
- replacing a continuous domain with a grid of points;
- replacing a continuous solution with a finite approximation space.

Error from this replacement is called discretization error or truncation error, depending on the context.

### Computational error

Computers represent only finitely many numbers. A real number such as \(0.1\) has no finite binary representation, so it must be stored as an approximate number. Addition, subtraction, multiplication, division, and functions can round intermediate results.

This error is called round-off error or arithmetic error.

### Distinguishing model error

Beyond the three sources above, the mathematical model may not completely describe the real system. For instance, a model may omit friction, latency, or hidden variables. This is model error, which must be analyzed separately; increasing arithmetic precision does not automatically fix a wrong model.

## 4. Decomposing total error

We can split the total error into three parts by examining intermediate results.

Let:

- \(y=f(x)\): exact solution with ideal data.
- \(\widetilde{x}\): perturbed input data.
- \(f(\widetilde{x})\): exact result if using perturbed data without discretization.
- \(f_h(\widetilde{x})\): exact result of the discrete problem with step size \(h\).
- \(\widehat{y}\): actual result computed with finite-precision arithmetic.

We have the identity:

\[
\begin{aligned}
\widehat{y}-y
={}&[f(\widetilde{x})-f(x)]\\
&+[f_h(\widetilde{x})-f(\widetilde{x})]\\
&+[\widehat{y}-f_h(\widetilde{x})]
\end{aligned}
\]

The three terms are respectively:

1. Error due to input data.
2. Error due to discretization.
3. Error due to computation.

Using the triangle inequality:

\[
\boxed{
|\widehat{y}-y|
\le E_{\mathrm{input}}
+E_{\mathrm{discretization}}
+E_{\mathrm{computation}}
}
\]

This is a way to construct an error budget. In vector problems, a corresponding norm can be used:

\[
\|\widehat{y}-y\|
\le E_{\mathrm{input}}
+E_{\mathrm{discretization}}
+E_{\mathrm{computation}}
\]

The components may interact and depend on one another; the decomposition above is a way to organize analysis across intermediate states, and does not imply the three sources are always statistically independent.

## 5. Data error and problem sensitivity

A problem can be very sensitive to small changes in the input. In that case, even if the data is off by only a small amount, the output can still be significantly off.

Consider:

\[
y=f(x)
\]

and perturbed input:

\[
\widetilde{x}=x+\Delta x
\]

If \(f\) is differentiable and \(\Delta x\) is small, first-order expansion gives:

\[
f(x+\Delta x)
\approx f(x)+f'(x)\Delta x
\]

Hence:

\[
\Delta y\approx f'(x)\Delta x
\]

Taking magnitudes:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|
\]

The magnitude of the derivative reflects local absolute sensitivity.

### Relative condition number

When \(x\ne0\) and \(f(x)\ne0\), the local relative condition number of a single-variable function is usually defined as:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x f'(x)}{f(x)}\right|
}
\]

For small perturbations:

\[
\frac{|\Delta y|}{|y|}
\approx
\kappa_{\mathrm{rel}}(x)
\frac{|\Delta x|}{|x|}
\]

If \(\kappa_{\mathrm{rel}}\) is large, a small relative error in the input can produce a large relative error in the output. The problem is called ill-conditioned in that region.

If \(\kappa_{\mathrm{rel}}\) is small or moderate, the problem is less sensitive to relative perturbations.

### Error amplification example

Consider:

\[
f(x)=\frac{1}{x}
\]

We have:

\[
f'(x)=-\frac{1}{x^2}
\]

and:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(-1/x^2)}{1/x}\right|=1
\]

Small relative noise in \(x\) produces a relative error of approximately the same order in \(1/x\), when \(x\ne0\) and the perturbation is sufficiently small.

Conversely, consider:

\[
f(x)=x-1
\]

when \(x\) is very close to 1. The output is very close to 0 while the absolute error of the input can still be significant relative to the output. The relative condition number:

\[
\kappa_{\mathrm{rel}}(x)=\left|\frac{x}{x-1}\right|
\]

grows very large as \(x\to1\). The problem of computing the difference \(x-1\) in terms of output relative error becomes sensitive near that point.

## 6. Conditioning of linear systems

Consider the system:

\[
Ax=b
\]

with \(A\) invertible. The exact solution is:

\[
x=A^{-1}b
\]

If \(b\) is perturbed to \(b+\Delta b\), the solution changes to \(x+\Delta x\). Then:

\[
A\Delta x=\Delta b
\]

Hence:

\[
\Delta x=A^{-1}\Delta b
\]

With a compatible matrix norm:

\[
\|\Delta x\|
\le\|A^{-1}\|\,\|\Delta b\|
\]

Combined with \(b=Ax\), we have:

\[
\|b\|\le\|A\|\,\|x\|
\]

Therefore:

\[
\boxed{
\frac{\|\Delta x\|}{\|x\|}
\le
\kappa(A)\frac{\|\Delta b\|}{\|b\|}
}
\]

where:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|}
\]

is the condition number of matrix \(A\).

A large condition number indicates that the solution is sensitive to relative perturbations in the data. It is a property of the problem and the matrix, not a metric evaluating the solving algorithm.

## 7. Discretization error and truncation error

Many quantities are defined using limits, integrals, or continuous equations. A computer needs a finite expression to execute, so we replace exact operations with approximations.

### Approximating derivatives with forward differences

The derivative:

\[
f'(x)=\lim_{h\to0}
\frac{f(x+h)-f(x)}{h}
\]

can be approximated by:

\[
\boxed{
D_h^+f(x)=\frac{f(x+h)-f(x)}{h}
}
\]

By Taylor expansion:

\[
f(x+h)=f(x)+hf'(x)+\frac{h^2}{2}f''(\xi)
\]

with \(\xi\) between \(x\) and \(x+h\), under appropriate smoothness conditions. It follows that:

\[
D_h^+f(x)-f'(x)
=\frac{h}{2}f''(\xi)
\]

If the second derivative is bounded, the truncation error is of order:

\[
\boxed{E_{\mathrm{trunc}}=O(h)}
\]

Reducing \(h\) decreases the discretization error linearly, in the region where the Taylor expansion applies.

### Approximating derivatives with central differences

A generally more accurate formula is:

\[
\boxed{
D_h^0f(x)=\frac{f(x+h)-f(x-h)}{2h}
}
\]

Two-sided Taylor expansion shows that the second-order terms cancel, and the leading error is typically of order \(h^2\):

\[
E_{\mathrm{trunc}}=O(h^2)
\]

If the function is sufficiently smooth, central differences can achieve higher accuracy than forward differences for the same step size \(h\).

### Example

For \(f(x)=x^2\), the exact derivative is \(2x\). Forward difference:

\[
\frac{(x+h)^2-x^2}{h}=2x+h
\]

The error equals \(h\), strictly of order \(O(h)\).

Central difference:

\[
\frac{(x+h)^2-(x-h)^2}{2h}=2x
\]

In this quadratic polynomial example, the central difference gives the exact result for any \(h\ne0\), because the third derivative is 0.

## 8. Discretization error in integration

Consider the integral:

\[
I=\int_a^b f(x)\,dx
\]

One way to approximate it is to partition the interval into small subintervals and sum the areas of rectangles or trapezoids.

### Composite trapezoidal rule

Partition \([a,b]\) into \(n\) equal subintervals, with:

\[
h=\frac{b-a}{n},\qquad x_i=a+ih
\]

Composite trapezoidal rule:

\[
\boxed{
T_n=h\left[
\frac{f(x_0)+f(x_n)}{2}
+\sum_{i=1}^{n-1}f(x_i)
\right]
}
\]

If \(f\) has a continuous second derivative and \(|f''(x)|\le M\) on \([a,b]\), the error satisfies:

\[
\boxed{
|I-T_n|\le\frac{(b-a)}{12}Mh^2
}
\]

Hence the error is of order \(O(h^2)\).

### Composite Simpson's rule

When the number of subintervals \(n\) is even and the function is sufficiently smooth, composite Simpson's rule approximates the integral using parabolas through consecutive points:

\[
S_n=\frac{h}{3}\left[
f(x_0)+f(x_n)
+4\sum_{\substack{i=1\\i\text{ odd}}}^{n-1}f(x_i)
+2\sum_{\substack{i=2\\i\text{ even}}}^{n-2}f(x_i)
\right]
\]

If \(f\) has a continuous fourth derivative and \(|f^{(4)}(x)|\le M\), the error has the bound:

\[
|I-S_n|\le\frac{(b-a)}{180}Mh^4
\]

Simpson's rule has error order \(O(h^4)\) under the stated conditions of applicability.

These bounds describe discretization error in exact arithmetic. When executed on a computer, additions and multiplications introduce additional computational error.

## 9. Error in numerical methods for differential equations

Consider the initial-value differential equation:

\[
y'(t)=F(t,y(t)),\qquad y(t_0)=y_0
\]

The forward Euler method uses time step \(h\):

\[
\boxed{
y_{k+1}=y_k+hF(t_k,y_k)
}
\]

The continuous change of the solution is simulated using discrete steps. The local error of forward Euler is typically of order \(O(h^2)\), whereas the global error over a finite time interval is typically of order \(O(h)\), under appropriate stability and smoothness assumptions.

This shows the need to distinguish:

- **Local error:** the discrepancy created in a single step, when starting from an exact value.
- **Global error:** the accumulated discrepancy at a time after many steps relative to the exact solution.

Reducing the time step usually reduces discretization error, but increases the number of computation steps and can cause more rounding error to accumulate.

## 10. Floating-point arithmetic model

Computers represent real numbers using a finite set of numbers. In normalized binary form, a number can be generally represented as:

\[
x=(-1)^s\times m\times2^e
\]

where \(s\) is the sign bit, \(m\) is the significand, and \(e\) is the exponent.

Due to finitely many bits, not every real number can be represented exactly. When a result does not lie directly in the set of machine numbers, it is rounded to a representable number.

### Rounding error model

For a basic operation \(\circ\), the commonly used model is:

\[
\boxed{
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),\qquad|\delta|\le u
}
\]

Where:

- \(\operatorname{fl}\) is the result stored by the computer after rounding.
- \(u\) is the unit roundoff of the number format.
- \(\delta\) is the specific relative error of the operation.

This model applies when the exact result lies in the normal representable range, without overflowing or falling into special situations such as underflow; exception-handling rules must be considered separately.

For a binary format with \(p\) bits of precision in the significand and round-to-nearest, the unit roundoff is typically:

\[
u=2^{-p}
\]

This is a bound for the relative error of a single rounding operation, not a bound for the total error of the entire program.

### Special situations

- **Overflow:** a result has a magnitude exceeding the finite representable range.
- **Underflow:** a result is too small compared to the normal number range; it may become subnormal or round to 0.
- **NaN:** represents a Not-a-Number result, such as certain undefined operations.
- **Infinity:** represents infinity in some floating-point formats.

An algorithm must check for the possibility of these situations, especially when computing powers, products of many numbers, or dividing by very small quantities.

## 11. Accumulated rounding error

A single operation usually creates only a small error, but an algorithm may perform millions of operations. Errors can add up, amplify, or cancel one another.

If each step creates a relative error of at most \(u\), after \(n\) consecutive multiplications under simple conditions, the deviation factor can be bounded by the product:

\[
(1+\delta_1)(1+\delta_2)\cdots(1+\delta_n)
\]

with \(|\delta_i|\le u\).

A commonly encountered bound when \(nu<1\) is:

\[
\gamma_n=\frac{nu}{1-nu}
\]

This bound appears in the error analysis of certain sequences of floating-point operations. It shows that accumulated error can grow with the number of operations, though the actual bound also depends on algorithm structure and data.

One should not conclude that every algorithm with \(n\) operations has an error of exactly \(nu\); this is merely the form of a bound under specific assumptions.

## 12. Numerical cancellation

**Cancellation** occurs when subtracting two nearly equal numbers. The leading significant digits can be eliminated, making the relative rounding error of the result large.

For example, if two numbers are stored close to:

\[
a=1.000001,\qquad b=1.000000
\]

then the difference:

\[
a-b=0.000001
\]

is much smaller than either original number. A small error in \(a\) or \(b\) can account for a large proportion of the difference.

### Unstable formula example

Consider:

\[
g(x)=\sqrt{1+x^2}-1
\]

When \(x\) is very small, \(\sqrt{1+x^2}\) is close to 1. Subtracting two nearly equal numbers can lose many significant digits.

We multiply numerator and denominator by the conjugate expression:

\[
\begin{aligned}
g(x)
&=\sqrt{1+x^2}-1\\
&=\frac{(\sqrt{1+x^2}-1)(\sqrt{1+x^2}+1)}
{\sqrt{1+x^2}+1}\\
&=\boxed{\frac{x^2}{\sqrt{1+x^2}+1}}
\end{aligned}
\]

The two expressions are mathematically equal, but the second form avoids direct subtraction of two close numbers and is usually more stable when \(x\) is small.

### Ways to reduce the impact of cancellation

- Transform algebraically into a more stable form.
- Use specialized formulas such as **log1p(x)** to compute \(\log(1+x)\) when \(x\) is small, if provided by the library.
- Avoid subtracting two close values when a better equivalent way to compute exists.
- Analyze the relative error of the final quantity, not just the error of each individual operation.

## 13. Error when summing many numbers

Suppose we need to compute:

\[
S=\sum_{i=1}^{n}x_i
\]

Sequential summation:

\[
s_1=x_1,\qquad
s_k=\operatorname{fl}(s_{k-1}+x_k)
\]

can accumulate error over many steps. If the numbers differ greatly in magnitude, a small term can be rounded away when added to a large term.

### Example

In finite-precision arithmetic, if \(a\) is very large and \(b\) is very small, adding \(a+b\) may round to \(a\). In that case, adding \(b\) first with another small number before adding \(a\) can yield a different result.

### Pairwise summation

Pairwise summation partitions the numbers into groups, sums pairs, and continues summing group totals. This usually reduces the depth of error accumulation compared to sequential summation, with corresponding organizational overhead.

### Kahan compensated summation

Another technique is compensated (Kahan) summation, tracking the small part lost due to rounding to add it back in the next step. This method can improve sum accuracy, though it does not eliminate all error sources and remains subject to number format limits.

## 14. Discretization error and rounding error can oppose each other

A small grid step \(h\) usually reduces discretization error. However, if a formula involves subtracting two close numbers and then dividing by \(h\), rounding error can increase when \(h\) is too small.

For forward differences:

\[
D_h^+f(x)=\frac{f(x+h)-f(x)}{h}
\]

a general error model typically has the form:

\[
\boxed{
E(h)\approx C_1h+\frac{C_2u}{h}
}
\]

Where:

- \(C_1h\) represents first-order truncation error.
- \(C_2u/h\) represents rounding error amplified by dividing by a small step.
- \(u\) is unit roundoff.

If \(h\) decreases, the first term decreases while the second term increases. Choosing \(h\) too small does not necessarily improve the result.

To find the optimal step under this model, take the derivative:

\[
E'(h)=C_1-\frac{C_2u}{h^2}
\]

Set \(E'(h)=0\):

\[
h_{\mathrm{opt}}=\sqrt{\frac{C_2u}{C_1}}
\]

Thus, the optimal order of magnitude is typically:

\[
\boxed{h_{\mathrm{opt}}=O(\sqrt{u})}
\]

if the coefficients \(C_1,C_2\) do not depend on \(u\).

For central differences, truncation error is typically \(O(h^2)\), so the model:

\[
E(h)\approx C_1h^2+\frac{C_2u}{h}
\]

gives an optimal step of order:

\[
\boxed{h_{\mathrm{opt}}=O(u^{1/3})}
\]

These formulas are guiding rules; the actual optimal step depends on function magnitudes, derivatives, arithmetic domain, and implementation details.

## 15. Algorithm stability

One must distinguish **problem conditioning** from **algorithm stability**.

- Conditioning describes how sensitive the problem is to data perturbations.
- Stability describes whether the algorithm controls errors during computation.

A problem can be very ill-conditioned even with a good algorithm. In that case, a tiny change in input data can still cause the solution to change sharply; no algorithm can eliminate the inherent sensitivity of the problem.

Conversely, a well-conditioned problem can still be solved using an unstable algorithm, causing computational error to be amplified unnecessarily.

### Backward stability

An algorithm is called backward stable if the computed result can be viewed as the exact solution of a problem slightly perturbed in the input data, with a small perturbation under an appropriate metric.

For example, a linear system solver returns \(\widehat{x}\). Consider the residual:

\[
r=b-A\widehat{x}
\]

If the residual is small relative to the scale of \(A,b,\widehat{x}\), then \(\widehat{x}\) may be the exact solution of a system close to the original one. However, a small residual does not always mean a small solution error if the matrix is very ill-conditioned.

### Relationship between forward error and backward error

- **Forward error:** the difference between the computed result and the exact solution.
- **Backward error:** the smallest perturbation to the data or problem for which the computed result becomes the exact solution of the perturbed problem.

In many problems, forward error is bounded by the product of conditioning and backward error, under suitable assumptions. Thus, a backward stable algorithm can still produce a large forward error if the problem is ill-conditioned.

## 16. Comprehensive example: solving a linear system

Consider:

\[
Ax=b
\]

There are three separate issues:

1. If \(b\) comes from measurements, it contains data error.
2. If \(A,b\) are generated from a grid or approximate model, they may carry discretization error.
3. If Gaussian elimination runs in floating-point, the operations introduce rounding error.

A good evaluation workflow includes:

- Checking the condition number \(\kappa(A)\) to understand solution sensitivity.
- Using a stable solver, such as LU decomposition with pivoting when appropriate.
- Computing the residual \(r=b-A\widehat{x}\).
- Estimating forward error from the residual and condition number if an appropriate bound exists.
- Varying numerical precision or method to check reliability when needed.

If the residual is small yet \(\kappa(A)\) is very large, the solution may still lack many accurate digits. The residual evaluates how well the system of equations is satisfied; the condition number evaluates the sensitivity of the solution to perturbations.

## 17. Significant digits and reporting precision

A computed result may contain many displayed digits, yet not all of them are reliable.

For example, if a measurement has an error of about \(0.1\), reporting:

\[
12.3456789
\]

can create a false sense of precision. One should report a number of digits consistent with input uncertainty and method error.

### Significant digits

Significant digits are those digits that contribute to expressing the precision of a value. Rounding rules depend on conventions and reporting formats, but the key principle is not to report more digits than the evidence supports.

### Precision and accuracy

- **Precision:** how close repeated results are to each other.
- **Accuracy:** how close the result is to the true value.

A sensor can produce very consistent repeated readings that are always shifted from the true value due to calibration bias. In that case, precision is high while accuracy is low.

## 18. Constructing an error budget

In a measurement or computation workflow, error limits should be allocated to each stage.

For example, the target total error must not exceed \(\varepsilon_{\mathrm{total}}\). We allocate:

\[
\varepsilon_{\mathrm{input}}
+\varepsilon_{\mathrm{discretization}}
+\varepsilon_{\mathrm{computation}}
\le\varepsilon_{\mathrm{total}}
\]

One way to organize this:

| Error source | How to control | How to evaluate |
|---|---|---|
| Input data | Calibration, repeated measurement, noise filtering, higher resolution | Measurement uncertainty, standard error |
| Discretization | Reduce grid step, increase method order, refine model | Theoretical bounds, convergence checks |
| Computation | Stable algorithm, appropriate precision, avoid cancellation | Error analysis, residual, precision comparison |
| Model | Add omitted mechanisms, validate against real data | Model residual analysis, independent validation |

If errors are signed quantities and statistically independent, some cases can be combined via root sum of squares. However, when independence is not assumed or a strict guarantee is needed, summing absolute bounds is the more conservative approach.

## 19. Convergence testing under grid refinement

When the exact solution is unknown, we can compute at multiple grid steps:

\[
h,\quad \frac h2,\quad \frac h4
\]

Let the corresponding results be:

\[
Q_h,\quad Q_{h/2},\quad Q_{h/4}
\]

If the method has global error of the form:

\[
Q_h=Q+Ch^p+o(h^p)
\]

then when halving the step size, the leading error decreases by approximately \(2^p\) times. From two consecutive results:

\[
Q_{h/2}-Q_h
\]

we can estimate the convergence trend and order \(p\), provided we are in the asymptotic regime and the method's assumptions are met.

### Richardson extrapolation

If the order \(p\) is known or estimated, two results can be combined to eliminate the leading error term:

\[
\boxed{
Q_{\mathrm{R}}
=\frac{2^pQ_{h/2}-Q_h}{2^p-1}
}
\]

This result often has higher-order error if the error expansion matches the assumed form. It is a technique to increase accuracy without necessarily refining the grid very deeply.

Convergence testing does not absolutely prove a result is correct; it is empirical evidence of the method's behavior in the tested step-size regime.

## 20. Error analysis workflow in a numerical problem

A practical workflow may consist of:

1. **Identify the target quantity:** state the mathematical value to compute and its units.
2. **Identify the input data:** record data sources, resolution, measurement error, and rounding method.
3. **Check sensitivity:** estimate the condition number or derivatives with respect to inputs.
4. **Choose a discrete model:** specify grid, time step, approximation formula, and error order.
5. **Estimate discretization error:** use Taylor expansion, theoretical bounds, or grid refinement.
6. **Choose arithmetic and algorithm:** examine floating-point precision, overflow/underflow potential, and stability.
7. **Monitor computational error:** inspect residuals, subtractions of close numbers, long sums, and sensitivity to evaluation order.
8. **Build an error budget:** combine bounds under appropriate assumptions.
9. **Verify independently:** compare with another method, higher precision, or cases with known solutions.
10. **Report results:** state reliable digits, assumptions, error bounds, and model limitations.

## 21. Common mistakes

- **Equating the three error sources:** measurement error, discretization error, and rounding error have different causes and remedies.
- **Only increasing floating-point precision:** this does not fix erroneous measurement data or a coarse discretization model.
- **Refining the grid step indefinitely:** overly small steps can increase rounding error, especially in formulas that subtract and divide by the step.
- **Confusing conditioning with stability:** conditioning belongs to the problem; stability belongs to the algorithm.
- **Using relative error when the true value is near 0:** a small denominator makes the metric meaningless or very large.
- **Assuming many displayed digits mean accuracy:** trailing digits may simply result from rounding.
- **Ignoring cancellation:** subtracting two nearly equal numbers can lose significant digits.
- **Treating a small residual as an exact solution:** an ill-conditioned system can have a large forward error despite a small residual.
- **Failing to distinguish local and global error:** one accurate step does not guarantee an accurate entire simulation.
- **Treating convergence checks as absolute proof:** stable results under grid refinement are useful evidence but still depend on assumptions and the asymptotic regime.
- **Combining errors by root sum of squares without independence assumptions:** choose a combination rule consistent with the uncertainty model.
- **Reporting too many digits:** reported precision must match the uncertainty of the data and method.

## 22. Self-check

**Exercise 1.** The true value is 50, and the approximate value is 49.5. What are the absolute error and relative error?

\[
E_{\mathrm{abs}}=|49.5-50|=0.5
\]

\[
E_{\mathrm{rel}}=\frac{0.5}{50}=0.01=1\%
\]

**Exercise 2.** What are the three main sources of error in numerical computation?

Input data error, discretization error, and computational/roundoff error.

**Exercise 3.** Why does reducing step size \(h\) not always yield a better result?

Because discretization error usually decreases as \(h\) gets smaller, while rounding error in subtracting close numbers and dividing by \(h\) can increase.

**Exercise 4.** What is the error of the forward difference for \(f(x)=x^2\)?

\[
\frac{(x+h)^2-x^2}{h}=2x+h
\]

The exact derivative is \(2x\), so the error equals \(h\), which is of order \(O(h)\).

**Exercise 5.** What does a large condition number indicate?

The problem is sensitive to input perturbations; small relative error in the data can produce a large relative error in the result.

**Exercise 6.** Distinguish between conditioning and algorithm stability.

Conditioning describes the inherent sensitivity of the problem; stability describes how the algorithm controls errors during computation.

**Exercise 7.** Why can the expression \(\sqrt{1+x^2}-1\) be inaccurate when \(x\) is small?

Because it subtracts two nearly equal numbers, causing cancellation of significant digits. One can use the equivalent form:

\[
\frac{x^2}{\sqrt{1+x^2}+1}
\]

**Exercise 8.** Does a small residual of the system \(Ax=b\) always guarantee the computed solution is close to the exact solution?

No. If \(A\) has a large condition number, the solution can be sensitive and the forward error can still be large.

**Exercise 9.** If a method has \(O(h^2)\) error, by approximately what factor does the leading error decrease when halving \(h\) in the asymptotic regime?

It decreases by approximately \(2^2=4\) times.

**Exercise 10.** When should absolute error be used instead of relative error?

When the true value is 0 or very close to 0, or when error in actual units is a more important criterion than proportion.

A reliable numerical result requires properly distinguishing error sources and evaluating them together. Input data determines initial precision, discretization determines how closely the continuous model is approximated, and finite arithmetic determines errors arising during computation. Conditioning tells how sensitive the problem is; stability tells whether the algorithm controls errors. Combining these concepts helps select grid steps, computation methods, precision, and reporting practices suited to real-world requirements.
