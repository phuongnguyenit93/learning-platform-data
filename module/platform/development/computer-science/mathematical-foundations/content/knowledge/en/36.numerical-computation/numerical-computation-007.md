# Numerical stability and error propagation

Computers perform operations on a finite set of representable numbers. Many real numbers, such as \(1/10\), do not have a finite binary representation and therefore must be rounded. A small error at one step can be amplified through subsequent operations; a mathematically correct formula therefore does not automatically produce a reliable numerical algorithm.

To evaluate a computational method, one must distinguish **problem sensitivity** from **algorithm stability**. Sensitivity describes how the solution changes when the input data is perturbed. Stability describes how the algorithm handles approximate computations and rounding errors. An inherently sensitive problem cannot be made entirely insensitive simply by changing the algorithm, whereas a stable algorithm can avoid unnecessarily amplifying errors.

In the Numerical Computation chapter of COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, this topic connects error bounds, functions, linear algebra, and algorithm analysis. Learners will be able to estimate output error, recognize numerical cancellation, choose stable formulas, and evaluate results using residuals and condition numbers.

## Learning objectives

After this lesson, learners can:

- Distinguish between absolute error, relative error, forward error, and backward error.
- Explain the rounding model of floating-point arithmetic.
- Distinguish problem conditioning from algorithm stability.
- Estimate error propagation through single-variable and multivariable functions.
- Recognize numerical cancellation and loss of significant digits.
- Explain why summation order can change the result.
- Compare stable and poorly stable computational formulas.
- Evaluate errors in iterative algorithms and linear system solvers.
- Use residuals, condition numbers, and sensitivity checks to evaluate results.
- Propose ways to reduce rounding error in a computational workflow.

## 1. Approximate numbers and errors

### 1.1. Exact value and computed value

Suppose the true quantity to compute is x, but the computer can only store an approximate value \(\hat x\). The signed error is:

\[
e=\hat x-x
\]

If \(\hat x>x\), the error is positive; if \(\hat x<x\), the error is negative.

In practice, the exact value may be unknown. We can still construct error bounds, compare two methods, or use a higher-precision reference solution for evaluation.

### 1.2. Absolute error

Absolute error:

\[
\boxed{E_{\mathrm{abs}}=|\hat x-x|}
\]

It measures the discrepancy in the units of the quantity.

For example, the exact value is 2.5 seconds and the computed result is 2.48 seconds:

\[
E_{\mathrm{abs}}=|2.48-2.5|=0.02\text{ seconds}
\]

### 1.3. Relative error

When \(x\ne0\), relative error:

\[
\boxed{E_{\mathrm{rel}}=\frac{|\hat x-x|}{|x|}}
\]

Relative error is dimensionless. It indicates whether the absolute error is large or small compared to the scale of the true value.

With the example above:

\[
E_{\mathrm{rel}}=\frac{0.02}{2.5}=0.008=0.8\%
\]

If the true value is 0, relative error by this formula is undefined; in that case use absolute error or another normalized scale.

### 1.4. Error bounds

If we know:

\[
|\hat x-x|\leq\varepsilon
\]

then \(\varepsilon\) is an upper bound on the absolute error.

If we know \(x\ne0\) and:

\[
\frac{|\hat x-x|}{|x|}\leq\eta
\]

then \(\eta\) is an upper bound on the relative error.

An error bound is useful when it is derived from clear assumptions. One should not report the number of decimal digits of a result as though it were proven accuracy.

## 2. Forward error and backward error

These two concepts help evaluate algorithm quality, especially when the exact solution is difficult to compute directly.

### 2.1. Forward error

Suppose a problem requires computing \(y=F(x)\), while the algorithm returns \(\hat y\). **Forward error** measures the difference between the computed result and the true result:

\[
\boxed{E_{\mathrm{forward}}=\|\hat y-y\|}
\]

For scalar problems, absolute or relative error can be used.

Forward error answers the question: how far is the final result from the true answer?

### 2.2. Backward error

**Backward error** measures the smallest change that must be applied to the input data for the result produced by the algorithm to become the exact solution of the perturbed problem.

If the algorithm returns \(\hat y\), we seek a perturbation \(\Delta x\) such that:

\[
\hat y=F(x+\Delta x)
\]

The smallest possible magnitude of \(\|\Delta x\|\), under a chosen norm or metric, is the backward error.

Intuition: instead of asking whether the result is close to the solution for the original data, we ask whether that result is the exact solution of a problem very close to the original problem.

### 2.3. Backward stable algorithms

An algorithm is called **backward stable** if for every input, the computed result can be viewed as the exact solution of a problem with a very small perturbation. The perturbation level is typically bounded by a quantity on the same order as machine rounding error, possibly depending on problem size.

Backward stability is a strong and useful criterion, but does not mean forward error is always small. If the problem is very sensitive, an extremely small input perturbation can still cause the solution to change significantly.

### 2.4. Relationship between forward error, backward error, and conditioning

In a differentiable model and for sufficiently small perturbations, we generally have the qualitative relationship:

\[
\boxed{
\text{forward error}
\ \lesssim\
\text{condition number}\times\text{backward error}
}
\]

Therefore, a backward stable algorithm typically produces a small forward error when the problem is well-conditioned. If the problem is ill-conditioned, forward error can still be large despite a small backward error.

## 3. Floating-point arithmetic

### 3.1. Why must we round?

Computers represent numbers using a finite number of bits. In binary, a number has the normalized form:

\[
x=(-1)^s(1.b_1b_2\ldots b_{p-1})_2\,2^e
\]

where s is the sign bit, the bits \(b_i\) form the significand, and e is the exponent.

Only finitely many numbers can be represented exactly. Numbers such as \(1/10\) have infinite repeating binary expansions, so when stored they must be rounded.

### 3.2. Rounding error model

For a basic operation \(\circ\), the commonly used model is:

\[
\boxed{
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\leq u
}
\]

Where:

- \(\operatorname{fl}\) is the result rounded to the machine format.
- u is the **unit roundoff**.
- \(\delta\) is the relative error of the specific operation.

This model applies when the exact result lies in the representable normal number region, no overflow occurs, and the operation is rounded according to the assumed rule. It does not fully describe cases where the result is 0, subnormal, NaN, or infinity.

### 3.3. Unit roundoff and machine epsilon

For a binary format with p bits of precision in the significand and round-to-nearest:

\[
u=2^{-p}
\]

In IEEE 754 binary64, p = 53 so:

\[
u=2^{-53}\approx1.11\times10^{-16}
\]

The distance from 1 to the next larger floating-point number is:

\[
\varepsilon_{\mathrm{machine}}=2^{-52}
\approx2.22\times10^{-16}
\]

Some texts use the term "machine epsilon" under a different convention; when computing error bounds, clearly specify whether you are using u or the distance between 1 and the next machine number.

### 3.4. Rounding error across multiple operations

If each multiplication or addition introduces a rounding factor \(1+\delta_i\), the final result can contain a product of many factors:

\[
\prod_{i=1}^{k}(1+\delta_i)
\]

When \(ku<1\), a commonly used bound is:

\[
\boxed{
\left|\prod_{i=1}^{k}(1+\delta_i)-1\right|
\leq
\gamma_k,\qquad
\gamma_k=\frac{ku}{1-ku}
}
\]

This bound helps quantify accumulated error over k steps in standard analyses. It requires assumptions of a suitable rounding model and no overflow; additions with cancellation also require examining the conditioning of the addition itself.

### 3.5. Overflow and underflow

- **Overflow:** a result has a magnitude exceeding the representable range, potentially becoming infinity or raising an exception depending on the environment.
- **Underflow:** a nonzero result is too small, potentially represented as a subnormal number with reduced relative precision, or rounded to 0.
- **NaN:** Not-a-Number value, arising from certain invalid operations such as \(0/0\).
- **Infinity:** can arise when dividing a finite number by 0 under IEEE rules or from overflow.

An algebraically stable algorithm can still fail if the representable range and arithmetic exceptions are not considered.

## 4. Problem conditioning

### 4.1. Sensitivity to input data

A problem can be described by the mapping:

\[
y=F(x)
\]

If the input changes from x to \(x+\Delta x\), the output changes by:

\[
\Delta y=F(x+\Delta x)-F(x)
\]

**Conditioning** describes how sensitive the output is to input perturbations. A problem is well-conditioned if small relative perturbations in the data usually cause only small relative changes in the result. A problem is ill-conditioned if very small perturbations can cause large changes.

Conditioning is a property of the problem and data at the point under consideration, not a property specific to one algorithm.

### 4.2. Absolute condition number

For a single-variable differentiable function \(y=F(x)\), for small perturbations:

\[
\Delta y\approx F'(x)\Delta x
\]

Hence:

\[
\boxed{\kappa_{\mathrm{abs}}(x)=|F'(x)|}
\]

measures the local absolute sensitivity of the output with respect to the input.

### 4.3. Relative condition number

When x and F(x) are nonzero, we define the local relative condition number:

\[
\boxed{
\kappa_{\mathrm{rel}}(x)
=\left|\frac{xF'(x)}{F(x)}\right|
}
\]

From the differential approximation:

\[
\frac{|\Delta y|}{|y|}
\approx
\kappa_{\mathrm{rel}}(x)
\frac{|\Delta x|}{|x|}
\]

The condition number gives the approximate amplification factor from input relative error to output relative error.

If \(F(x)=x^2\) with nonzero x:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x(2x)}{x^2}\right|=2
\]

Thus, a small relative error in x causes a relative error in \(x^2\) of roughly twice that size.

### 4.4. Example of an ill-conditioned problem

Consider:

\[
F(x)=\frac1{1-x}
\]

For \(x\ne1\):

\[
F'(x)=\frac1{(1-x)^2}
\]

Relative condition number:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x}{1-x}\right|
\]

At \(x=0.99\):

\[
\kappa_{\mathrm{rel}}(0.99)=99
\]

A relative perturbation of about 0.01% in the input can cause a relative change of roughly 0.99% in the output under the linear approximation. As x approaches 1, the condition number grows very large; the problem becomes increasingly sensitive.

### 4.5. Condition number is not algorithm error

A large condition number does not mean every algorithm gives a wrong result. It says that the problem is sensitive to data. A stable algorithm can still return the exact solution for a very slightly perturbed input, yet that solution may differ significantly from the solution for the original data.

Conversely, a well-conditioned problem can still be solved using a poorly stable algorithm, causing computational error to increase unnecessarily.

## 5. Algorithm stability

### 5.1. Stable and poorly stable algorithms

A numerical algorithm is considered stable if errors arising during computation are controlled and not amplified excessively relative to the inherent sensitivity of the problem.

A poorly stable algorithm can lose many significant digits, amplify rounding errors, or produce very different results when changing the order of operations despite mathematically equivalent expressions.

### 5.2. Distinguishing three concepts

| Concept | Question answered | Depends primarily on |
|---|---|---|
| Conditioning | How much does perturbed data change the solution? | The problem itself and the input |
| Stability | Does the algorithm amplify computational errors? | The computational method and arithmetic used |
| Accuracy | How close is the actual result to the true value? | The problem, algorithm, and data together |

A good result usually requires a sufficiently well-conditioned problem, a stable algorithm, and sufficiently reliable input data.

### 5.3. Backward stability and forward accuracy

A backward stable algorithm returns the exact result for a problem that differs from the original input by only a small amount. If the problem's condition number is moderate, the result usually has a small forward error.

Qualitative relationship:

\[
\text{Forward error}
\lesssim
\kappa_{\mathrm{rel}}\times
\text{Relative backward error}
\]

This is an important perspective in numerical analysis: instead of asking only whether an algorithm has rounding error, we ask which nearby problem it solves exactly.

### 5.4. Stability does not mean absolute exactness

No finite floating-point algorithm eliminates all errors for every input. A stable algorithm may still have errors at the level allowed by the arithmetic model. The practical goal is to keep errors predictable, consistent with problem sensitivity and application requirements.

## 6. Error propagation through a function

### 6.1. Differential approximation

Suppose input x has a small error \(\Delta x\), and the output is:

\[
y=f(x)
\]

If f is differentiable at x:

\[
f(x+\Delta x)
=f(x)+f'(x)\Delta x+O((\Delta x)^2)
\]

Hence the output error is approximately:

\[
\boxed{\Delta y\approx f'(x)\Delta x}
\]

Taking the absolute value:

\[
|\Delta y|\approx|f'(x)|\,|\Delta x|
\]

This is the fundamental formula for estimating first-order error propagation.

### 6.2. Square root example

Suppose x = 4 has an absolute error of at most 0.01. We compute:

\[
y=\sqrt{x}
\]

Derivative:

\[
f'(x)=\frac1{2\sqrt{x}}
\]

At x = 4:

\[
f'(4)=\frac14
\]

Therefore, the output error is approximately:

\[
|\Delta y|\approx\frac14(0.01)=0.0025
\]

The output value is near 2, so the relative error is approximately 0.125%. The result is a first-order estimate; if a strict bound is needed, one must use the mean value theorem or evaluate directly over the input interval.

### 6.3. Relative error of a power

For \(y=x^p\), nonzero x:

\[
\frac{\Delta y}{y}
\approx p\frac{\Delta x}{x}
\]

Hence the relative condition number has magnitude \(|p|\). For the square root, p = 1/2 so the relative error of the result is approximately half the relative error of the input.

## 7. Error propagation across multiple variables

### 7.1. Jacobian matrix

For a function:

\[
\mathbf y=F(\mathbf x)
\]

where \(\mathbf x\in\mathbb R^n\) and \(\mathbf y\in\mathbb R^m\), when input perturbations are small:

\[
\boxed{
\Delta\mathbf y
\approx
J_F(\mathbf x)\Delta\mathbf x
}
\]

The Jacobian matrix:

\[
J_F(\mathbf x)=
\begin{bmatrix}
\frac{\partial F_1}{\partial x_1}&\cdots&
\frac{\partial F_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\frac{\partial F_m}{\partial x_1}&\cdots&
\frac{\partial F_m}{\partial x_n}
\end{bmatrix}
\]

indicates how sensitive each output is to each input.

### 7.2. Normwise error bound

With a vector norm and a compatible matrix norm:

\[
\|\Delta\mathbf y\|
\lesssim
\|J_F(\mathbf x)\|\,\|\Delta\mathbf x\|
\]

This is a first-order bound. It is useful for evaluating the worst case when only the magnitude of input perturbation is known.

### 7.3. Weighted sum example

Given:

\[
y=3x_1-2x_2+5x_3
\]

If each input has an absolute error not exceeding \(\varepsilon\), then:

\[
\begin{aligned}
|\Delta y|
&\leq3|\Delta x_1|
+2|\Delta x_2|+5|\Delta x_3|\\
&\leq10\varepsilon
\end{aligned}
\]

This bound does not assume errors cancel one another; it is a worst-case bound.

### 7.4. Random errors and covariance

If input perturbations are random variables with zero mean vector and covariance matrix \(\Sigma_x\), the linear approximation for the output covariance matrix is:

\[
\boxed{
\Sigma_y\approx
J_F(\mathbf x)\Sigma_xJ_F(\mathbf x)^T
}
\]

For a scalar output \(y=f(\mathbf x)\):

\[
\operatorname{Var}(y)
\approx
\nabla f(\mathbf x)^T
\Sigma_x
\nabla f(\mathbf x)
\]

If the input errors are independent, \(\Sigma_x\) is a diagonal matrix. If they are correlated, off-diagonal entries also contribute to the output variance.

## 8. Error propagation through basic arithmetic operations

Suppose a and b have small errors \(\Delta a,\Delta b\). The formulas below are first-order approximations.

### 8.1. Addition

For:

\[
y=a+b
\]

we have:

\[
\Delta y\approx\Delta a+\Delta b
\]

Hence:

\[
|\Delta y|\leq|\Delta a|+|\Delta b|
\]

Absolute errors can add up. The relative error of the sum also depends on the magnitude of the sum relative to each term.

### 8.2. Subtraction

For:

\[
y=a-b
\]

we have:

\[
\Delta y\approx\Delta a-\Delta b
\]

and:

\[
|\Delta y|\leq|\Delta a|+|\Delta b|
\]

If a and b are close, the difference \(a-b\) is small. Then the relative error of the difference can be very large even if the relative error of each input is small.

### 8.3. Multiplication

For:

\[
y=ab
\]

differential:

\[
\Delta y\approx b\Delta a+a\Delta b
\]

If a and b are nonzero:

\[
\boxed{
\frac{\Delta y}{y}
\approx
\frac{\Delta a}{a}+\frac{\Delta b}{b}
}
\]

The relative error of a product is nearly equal to the sum of the signed relative errors of the two factors; a worst-case bound uses the sum of absolute values.

### 8.4. Division

For \(y=a/b\), \(a\ne0\) and \(b\ne0\):

\[
\frac{\Delta y}{y}
\approx
\frac{\Delta a}{a}-\frac{\Delta b}{b}
\]

When b is near 0, the division problem can be very sensitive. If b equals 0, the expression is undefined.

### 8.5. Powers and exponential functions

For \(y=a^p\), \(a>0\):

\[
\frac{\Delta y}{y}
\approx p\frac{\Delta a}{a}
\]

For \(y=e^a\):

\[
\Delta y\approx e^a\Delta a
\quad\Longrightarrow\quad
\frac{\Delta y}{y}\approx\Delta a
\]

For \(y=\ln a\), \(a>0\):

\[
\Delta y\approx\frac{\Delta a}{a}
\]

Differential formulas are reliable only when perturbations are small enough that higher-order terms can be neglected.

## 9. Numerical cancellation and loss of significant digits

### 9.1. Cancellation phenomenon

**Cancellation** occurs when adding or subtracting nearly equal values, making the result much smaller than the participating numbers. Leading digits of two close numbers are eliminated; errors already present in the inputs become large relative to the difference.

For example, two numbers:

\[
a=1.234567,\qquad b=1.234566
\]

have the difference:

\[
a-b=0.000001
\]

If each input already has an error on the order of \(10^{-6}\), that error can be as large as or larger than the difference itself.

### 9.2. Condition number of subtraction

Consider \(y=a-b\), with a and b close. A measure of relative sensitivity to independent relative perturbations of the inputs is:

\[
\boxed{
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}
}
\]

When a and b are close, the denominator is very small so the condition number is large. This indicates that subtraction is sensitive to input error.

A correctly rounded subtraction can still produce a result with poor relative accuracy if the inputs were already perturbed. Therefore, one should not blame only the final subtraction; the root cause may be the sensitivity of the expression.

### 9.3. Example \(1-\cos x\)

For small x, Taylor expansion gives:

\[
1-\cos x
=\frac{x^2}{2}-\frac{x^4}{24}+O(x^6)
\]

If \(1-\cos x\) is computed directly, \(\cos x\) is very close to 1. Upon rounding, \(\cos x\) may be stored as exactly 1, making the computed difference 0 even though the true value is nonzero.

Using the trigonometric identity:

\[
\boxed{
1-\cos x=2\sin^2\left(\frac x2\right)
}
\]

we avoid subtracting two nearly equal numbers. For small x, the expression on the right usually preserves many more significant digits.

### 9.4. Practical rules

When encountering a difference of two nearly equal quantities:

- Look for an equivalent algebraic or trigonometric identity.
- Use series expansions in regions where the series converges with a suitable remainder bound.
- Avoid computing two large numbers and subtracting if there is a way to compute the small quantity directly.
- Check the condition number of the expression, not just the number of operations.

## 10. Algorithm example: roots of a quadratic equation

Consider the equation:

\[
ax^2+bx+c=0,\qquad a\ne0
\]

Discriminant:

\[
D=b^2-4ac
\]

When \(D\geq0\), the usual root formula is:

\[
x_{1,2}=\frac{-b\pm\sqrt D}{2a}
\]

### 10.1. Why can one root be inaccurate?

If b and \(\sqrt D\) are nearly equal, one of the two numerators \(-b+\sqrt D\) or \(-b-\sqrt D\) is the difference of two nearly equal numbers. Subtraction can lose many significant digits of the small root.

Example:

\[
x^2-10^8x+1=0
\]

The two roots have product 1, with one root approximately \(10^8\) and the other approximately \(10^{-8}\). The usual formula computes the small root via the difference between two numbers of size \(10^8\); the significant digits of the small root are easily lost.

### 10.2. A more stable formula

Set:

\[
q=-\frac12\left(b+\operatorname{sign}(b)\sqrt D\right)
\]

with \(b\ne0\) and \(D\geq0\). Then compute:

\[
\boxed{
x_1=\frac qa,\qquad x_2=\frac cq
}
\]

We choose the sign so that the addition inside q combines two numbers of the same sign, avoiding cancellation. The remaining root is computed from the product of the roots \(x_1x_2=c/a\), instead of using risky subtraction.

For the example \(a=1,b=-10^8,c=1\), we have:

\[
q=-\frac12(-10^8-\sqrt D)
\]

q has magnitude approximately \(10^8\). The two roots are computed as q/a and c/q, giving values approximately \(10^8\) and \(10^{-8}\).

If b = 0 or q = 0, handle them separately to avoid division by 0; when b = 0 and D > 0, the two roots \(\pm\sqrt D/(2a)\) can be computed directly. If D = 0, the equation has a double root \(x=-b/(2a)\). In a general implementation, one must also compute D in a way that reduces overflow or underflow risks when coefficients vary widely in magnitude.

When D is very close to 0, the two roots are close together and the problem of finding individual roots itself can be sensitive to coefficient perturbations. The more stable formula helps avoid unnecessary cancellation, but cannot remove the inherent sensitivity of the problem.

### 10.3. Takeaway

Two algebraically equivalent formulas can have different numerical stability. When designing algorithms, examine intermediate operations and how close numbers are combined, rather than merely checking whether the expression is symbolically correct.

## 11. Error when summing many numbers

### 11.1. Summation order affects results

Real number addition is associative:

\[
(a+b)+c=a+(b+c)
\]

However, floating-point addition is not always strictly associative because each step may round.

For example, in a finite-precision floating-point format:

\[
(10^{16}+1)-10^{16}
\]

may yield 0, because \(10^{16}+1\) rounds to \(10^{16}\) before subtraction. Meanwhile:

\[
(10^{16}-10^{16})+1=1
\]

Different evaluation orders yield different results even though the mathematical expressions have the same exact sum.

### 11.2. Accumulated error bound

For sequential addition of n real numbers in the standard rounding model, a commonly used bound for absolute error is:

\[
|\operatorname{fl}(\sum_{i=1}^{n}x_i)-\sum_{i=1}^{n}x_i|
\leq
\gamma_{n-1}\sum_{i=1}^{n}|x_i|
\]

where:

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1
\]

This bound shows that error grows with the number of additions and the sum of the magnitudes of the terms. Relative error also depends on:

\[
\frac{\sum_i|x_i|}{|\sum_i x_i|}
\]

If the true sum is near 0 due to terms canceling each other, relative error can be very large.

### 11.3. Pairwise summation

Instead of adding sequentially from left to right, one can add adjacent pairs and then add results level by level. For data of comparable magnitude, pairwise summation typically reduces the number of rounding levels from order n to order \(\log_2 n\).

This method generally improves accumulated error, though effectiveness depends on the distribution of magnitudes and signs of the terms.

### 11.4. Neumaier compensated summation

A compensated summation technique saves the part lost in each addition. The correction variable accumulates the adjustment to add into the final result.

~~~text
neumaierSum(values):
    sum = 0
    correction = 0

    for x in values:
        t = sum + x

        if abs(sum) >= abs(x):
            correction += (sum - t) + x
        else:
            correction += (x - t) + sum

        sum = t

    return sum + correction
~~~

Compensated summation usually improves accuracy when terms vary widely in magnitude. It does not recover information lost before data was supplied, does not prevent all forms of overflow, and does not guarantee exact results in every case.

## 12. Error in iterative algorithms

### 12.1. Fixed-point iteration model

An iterative algorithm can have the form:

\[
x_{k+1}=\Phi(x_k)
\]

A fixed point \(x^*\) satisfies:

\[
x^*=\Phi(x^*)
\]

Let \(e_k=x_k-x^*\) be the error at step k. If \(\Phi\) is differentiable and the error is sufficiently small:

\[
e_{k+1}\approx\Phi'(x^*)e_k
\]

### 12.2. Error amplification or decay

Let \(q=|\Phi'(x^*)|\):

- If \(q<1\), small errors typically decay across iterations near the root.
- If \(q>1\), small errors can be amplified.
- If \(q\) is near 1, convergence can be slow and error decreases little per step.

In multiple dimensions, a similar role is played by the norm of the Jacobian or the spectral radius of the derivative matrix near the fixed point.

### 12.3. Rounding error added at each step

Suppose each step also has computational noise \(\eta_k\):

\[
|e_{k+1}|\leq q|e_k|+|\eta_k|
\]

If \(q<1\) and \(|\eta_k|\leq\eta\), we deduce:

\[
|e_k|
\leq q^k|e_0|
+\eta\sum_{j=0}^{k-1}q^j
\]

By the geometric sum:

\[
\boxed{
|e_k|
\leq q^k|e_0|
+\eta\frac{1-q^k}{1-q}
}
\]

As k increases, the initial error component decays, while rounding error can create a floor of approximately \(\eta/(1-q)\). Thus, iterating forever does not necessarily make the result better.

### 12.4. Stopping criteria

An iterative algorithm usually stops when one of the following conditions is met:

- The difference between two consecutive steps is smaller than a tolerance.
- The residual of the equation is smaller than a tolerance.
- A proven error bound is smaller than the required threshold.
- The maximum number of iterations is reached.

Using only small \(|x_{k+1}-x_k|\) is insufficient to guarantee an approximate solution if the method lacks an appropriate convergence bound. An algorithm can stop because updates are very small while still far from the solution.

## 13. Stability when solving linear systems

### 13.1. Matrix condition number

Consider the system:

\[
A\mathbf x=\mathbf b
\]

with A invertible. The condition number in a matrix norm is defined as:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|}
\]

The condition number is never less than 1 for an induced matrix norm. A large value indicates that the system is sensitive to perturbations in A or b.

### 13.2. Residual

If the algorithm returns \(\hat{\mathbf x}\), the **residual** is:

\[
\boxed{\mathbf r=\mathbf b-A\hat{\mathbf x}}
\]

The residual measures how much the approximate solution fails to satisfy the original system. If r is small, \(\hat{\mathbf x}\) nearly satisfies the equations under the chosen scale.

However, a small residual does not automatically guarantee a small solution error. When A is ill-conditioned, a small residual can still correspond to a large solution error.

### 13.3. Relationship between residual and solution error

Let \(\mathbf x\) be the exact solution and:

\[
\mathbf e=\hat{\mathbf x}-\mathbf x
\]

Since \(A\mathbf x=\mathbf b\):

\[
A\mathbf e=A\hat{\mathbf x}-\mathbf b=-\mathbf r
\]

Because A is invertible:

\[
\mathbf e=-A^{-1}\mathbf r
\]

It follows that:

\[
\|\mathbf e\|
\leq\|A^{-1}\|\,\|\mathbf r\|
\]

Dividing by \(\|\mathbf x\|\) and using \(\|\mathbf b\|\leq\|A\|\|\mathbf x\|\), we obtain the bound:

\[
\boxed{
\frac{\|\hat{\mathbf x}-\mathbf x\|}{\|\mathbf x\|}
\leq
\kappa(A)\frac{\|\mathbf r\|}{\|\mathbf b\|}
}
\]

with \(\mathbf b\ne\mathbf0\). This bound explains why both the residual and the condition number of the matrix must be examined.

### 13.4. Intuitive example

If \(\kappa(A)\) is approximately \(10^8\) and the relative residual is approximately \(10^{-12}\), a rough upper bound for the relative error of the solution can be on the order of:

\[
10^8\cdot10^{-12}=10^{-4}
\]

A very small residual can still accompany a significant solution error because the system is sensitive.

### 13.5. Gaussian elimination and pivoting

In Gaussian elimination, dividing by a very small pivot can amplify rounding errors. **Partial pivoting** swaps rows to select the entry with the largest absolute value in the current column among the remaining rows before eliminating.

This strategy generally improves practical stability by avoiding division by excessively small pivots. It does not make the original matrix less ill-conditioned and is not an absolute guarantee for every matrix.

When solving systems in floating-point arithmetic, one must distinguish:

- Ill-conditioned matrix A: the solution itself is sensitive to data.
- Poorly stable elimination: the algorithm introduces large additional errors.
- Small residual: the computed solution nearly satisfies the system.

These three observations complement each other; they do not replace one another.

## 14. Evaluating the stability of a formula

When comparing two equivalent formulas, one can follow these steps:

1. Identify how much the inputs may be perturbed.
2. Look for subtractions between nearly equal numbers.
3. Check divisions by very small numbers and powers prone to overflow/underflow.
4. Estimate the condition number of the problem and of intermediate expressions.
5. Seek equivalent formulas that avoid cancellation or overly large/small intermediates.
6. Analyze accumulated rounding error by operation count.
7. Compare results against an independent calculation or higher precision.
8. Check residuals, error bounds, and edge cases.

### 14.1. Stability is not just counting operations

A formula with fewer operations is not necessarily more stable. A longer formula may avoid dangerous subtractions or keep quantities at appropriate scales. Conversely, more operations can also accumulate additional error if poorly organized.

The crucial criterion is how errors propagate through the steps and how the expression reacts to input perturbations.

## 15. Numerical differentiation and error trade-off

### 15.1. Forward difference

The derivative can be approximated by:

\[
f'(x)\approx\frac{f(x+h)-f(x)}{h}
\]

For sufficiently smooth f, the truncation error of forward difference is of order \(O(h)\). When h is too small, \(f(x+h)\) and f(x) are close, making subtraction prone to cancellation; rounding error after dividing by h can grow.

### 15.2. Error trade-off model

A simple model for total error is:

\[
E(h)\approx C_1h+C_2\frac{u}{h}
\]

Where:

- \(C_1h\) represents truncation error.
- \(C_2u/h\) represents rounding error amplified upon dividing by h.

If the constants have appropriate scales, balancing the two components gives an optimal h of order:

\[
h\sim\sqrt u
\]

Therefore, reducing h indefinitely does not make the derivative approximation better.

### 15.3. Central difference

If f has sufficient derivatives, central difference:

\[
f'(x)\approx
\frac{f(x+h)-f(x-h)}{2h}
\]

has truncation error of order \(O(h^2)\). Rounding error still increases when h is too small, typically modeled as:

\[
E(h)\approx C_1h^2+C_2\frac{u}{h}
\]

From this, the balanced step h is of order:

\[
h\sim u^{1/3}
\]

This is an order-of-magnitude rule, not a universal optimal value of h; the scale of x, magnitude of f, and derivatives also affect the practical choice.

## 16. Evaluating and testing numerical results

### 16.1. Checking with identities or invariants

If a result must satisfy a mathematical relation, compute the residual of that relation. For example:

- An equation root should make the left-hand side close to 0.
- An eigenvector should make \(\|A\mathbf v-\lambda\mathbf v\|\) small.
- A linear system solution should have a small residual \(\|\mathbf b-A\hat{\mathbf x}\|\).
- Probabilities must lie in [0,1] and the sum of probabilities of a distribution must equal 1 within allowable tolerance.

### 16.2. Checking with multiple computation methods

Compute the same quantity using two formulas with different numerical structures. If results differ significantly, investigate sensitivity, cancellation, overflow/underflow, and operation order.

Two calculation methods yielding the same result is not absolute proof of correctness, as both may share the same bias.

### 16.3. Testing with difficult inputs

Do not test only ordinary values. One should test:

- Two nearly equal numbers.
- Very large or very small values.
- Inputs near points that make a denominator 0.
- Inputs causing two large terms to cancel.
- Double roots or multiple closely spaced roots.
- Data with vastly different scales.

### 16.4. Using higher precision as reference

One can compute selected cases using a higher-precision number type, arbitrary-precision arithmetic, or an independent method to serve as a reference value. When comparing, remember that the reference also has error and must be sufficiently accurate relative to the result being evaluated.

## 17. Common mistakes

**Confusing absolute error with relative error.** Absolute error has units; relative error is normalized by the magnitude of the true value and is undefined when the true value is 0.

**Confusing conditioning with stability.** Conditioning is the inherent sensitivity of the problem; stability is how the algorithm handles errors.

**Assuming rounding error is always smaller than data error.** Errors can be amplified by sensitive expressions or chains of operations.

**Assuming an algebraically valid computation will be stable on a computer.** Equivalent formulas can exhibit very different numerical behaviors.

**Subtracting two nearly equal numbers without analysis.** A small result can allow input error to dominate proportionally; look for alternative formulas.

**Summing real numbers in arbitrary order.** Floating-point addition is not strictly associative; order and summation technique can affect the result.

**Increasing iterations indefinitely expecting higher accuracy.** Rounding error added at each step can create a floor or cause the algorithm to lose stability.

**Looking only at residuals while ignoring condition numbers.** A small residual does not guarantee small solution error when the matrix is ill-conditioned.

**Using small pivots in Gaussian elimination without control.** Dividing by very small numbers can amplify error; partial pivoting generally helps improve this.

**Reducing finite-difference step h indefinitely.** Excessively small h increases rounding error; truncation error and rounding error must be balanced.

**Treating the result of one calculation as the sole evidence.** Combine error bounds, residuals, testing of difficult cases, and independent methods.

## 18. Workflow for stability and error analysis

When designing or evaluating a computational method, follow these steps:

1. **Describe the quantity to compute.** Identify inputs, outputs, and units.
2. **Identify error sources.** Distinguish measurement error, model error, truncation error, and rounding error.
3. **Assess conditioning.** Estimate output sensitivity to data perturbations.
4. **Analyze expressions.** Look for cancellation, division by small numbers, risky powers, and scale changes.
5. **Select an algorithm.** Prefer computation methods with small backward error and avoid unnecessary amplification.
6. **Propagate error bounds.** Use derivatives, Jacobians, norms, or suitable probabilistic models.
7. **Check machine arithmetic.** Examine precision, overflow, underflow, and rounding rules.
8. **Evaluate results.** Compute residuals, check invariants, and test difficult inputs.
9. **Report reliability.** State reliable digits, error bounds, or method limitations.

## 19. Self-check exercises

### Exercise 1: Absolute and relative error

The true value is 50, and the computed result is 49.9. Compute the absolute error and relative error.

**Answer:**

\[
E_{\mathrm{abs}}=0.1,\qquad
E_{\mathrm{rel}}=\frac{0.1}{50}=0.002=0.2\%
\]

### Exercise 2: Condition number of squaring

For \(f(x)=x^2\), \(x\ne0\), what is the local relative condition number?

**Answer:**

\[
\kappa_{\mathrm{rel}}
=\left|\frac{x(2x)}{x^2}\right|=2
\]

### Exercise 3: Error propagation through square root

Input x = 9 has a small absolute error not exceeding 0.03. Estimate the absolute error of \(\sqrt{x}\) using differentials.

**Answer:** \(f'(x)=1/(2\sqrt{x})\), so \(f'(9)=1/6\). Output error is approximately at most \(0.03/6=0.005\).

### Exercise 4: Sensitivity near a singularity

For \(F(x)=1/(1-x)\), compute the relative condition number at x = 0.9.

**Answer:**

\[
\kappa_{\mathrm{rel}}(0.9)
=\left|\frac{0.9}{1-0.9}\right|=9
\]

### Exercise 5: Cancellation

Why can computing \(1-\cos(10^{-8})\) give an inaccurate result?

**Answer:** \(\cos(10^{-8})\) is very close to 1. Subtracting two nearly equal numbers can lose significant digits. Using \(2\sin^2(5\times10^{-9})\) is usually more stable.

### Exercise 6: Summation order

Explain why \((10^{16}+1)-10^{16}\) can differ from \((10^{16}-10^{16})+1\) in floating-point arithmetic.

**Answer:** Adding \(10^{16}+1\) may round to \(10^{16}\), losing the 1 before subtraction. In the other order, the two large numbers cancel first and the 1 is preserved.

### Exercise 7: Iteration error

An iteration has contraction factor q = 0.5 and adds error at most \(\eta=10^{-6}\) per step. Roughly what bounds the error floor due to iteration noise?

**Answer:**

\[
\frac{\eta}{1-q}
=\frac{10^{-6}}{0.5}=2\times10^{-6}
\]

### Exercise 8: Linear system residual

For an approximate solution \(\hat{\mathbf x}\), how is the residual of \(A\mathbf x=\mathbf b\) defined?

**Answer:**

\[
\mathbf r=\mathbf b-A\hat{\mathbf x}
\]

### Exercise 9: Matrix conditioning

A matrix A has a very large condition number. What does that say about the solution of \(A\mathbf x=\mathbf b\)?

**Answer:** The solution is sensitive to perturbations in A or b. A small residual can still accompany a large solution error.

### Exercise 10: Backward stability

Does a backward stable algorithm guarantee a small forward error in every problem?

**Answer:** No. If the problem is ill-conditioned, a very small input perturbation corresponding to a small backward error can still cause a large forward error.

### Exercise 11: Pivoting

Why does Gaussian elimination typically use partial pivoting?

**Answer:** Swapping rows to select the entry with largest absolute value in the current column helps avoid dividing by an excessively small pivot and generally reduces amplification of rounding error.

### Exercise 12: Finite-difference step

Why does reducing h indefinitely in the forward difference formula not make the derivative approximation better?

**Answer:** Truncation error decreases with h, but rounding error is amplified by roughly \(u/h\). When h is too small, the rounding component dominates.

## Conclusion

Errors in numerical computation come from data, models, approximations, and finite arithmetic. Conditioning describes the inherent sensitivity of the problem; stability describes how the algorithm controls errors that arise. Differential and Jacobian formulas help estimate error propagation, while backward error analysis explains why a stable algorithm can yield reliable results when the problem is well-conditioned. Numerical cancellation, summation order, division by small numbers, and accumulated error in loops can all degrade precision. When evaluating a result, examine sensitivity, residuals, error bounds, arithmetic implementation, and difficult input cases together.
