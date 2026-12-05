# Antiderivatives and definite integrals

## 1. From rate of change to accumulated quantity

The derivative describes the instantaneous rate of change of a quantity. The inverse problem frequently arises in science and engineering: knowing the rate of change over time, we want to recover the total change or the initial value of the quantity.

For example, if the velocity \(v(t)\) of an object is known, integrating the velocity with respect to time gives the displacement; if the request processing rate is known, integrating with respect to time gives the total amount of work completed in a continuous model; if the load density over time is known, integrating gives the accumulated load.

The two central concepts that solve these problems are:

- **Antiderivative**: a function whose derivative equals the given function.
- **Definite integral**: the limit of a sum of small contributions over an interval, measuring the signed accumulated quantity.

The Fundamental Theorem of Calculus connects the two concepts: a definite integral can be computed by finding an antiderivative at the two endpoints and taking their difference.

## 2. Antiderivatives

### 2.1. Definition

Let a function \(f\) be defined on an interval \(I\). A function \(F\) is called an **antiderivative** of \(f\) on \(I\) if

\[
\boxed{F'(x)=f(x)\quad\text{for all }x\in I.}
\]

In other words, finding an antiderivative means finding a function whose derivative yields the original function.

For example, since

\[
\frac{d}{dx}(x^3)=3x^2,
\]

\(x^3\) is an antiderivative of \(3x^2\). Similarly, \(x^3+5\), \(x^3-2\), and every function \(x^3+C\) are antiderivatives of \(3x^2\), where \(C\) is a constant.

### 2.2. Why is there a constant of integration?

The derivative of a constant is 0. Therefore, if \(F'(x)=f(x)\), then

\[
(F(x)+C)'=F'(x)+0=f(x).
\]

On a connected interval, if two functions \(F,G\) are both antiderivatives of the same function \(f\), then

\[
(F-G)'=F'-G'=f-f=0.
\]

A function whose derivative is 0 on an interval is constant on that interval. Therefore \(F-G=C\), or \(G=F-C\).

Conclusion: any two antiderivatives of the same continuous function on an interval differ only by a constant.

### 2.3. Indefinite integral notation

The family of all antiderivatives of \(f\) is written using the notation:

\[
\boxed{\int f(x)\,dx=F(x)+C,}
\]

where \(F'(x)=f(x)\), and \(C\) is an arbitrary constant. This expression is called an **indefinite integral**.

- \(f(x)\): the integrand, or the function whose antiderivative is sought.
- \(dx\): indicates that the variable of integration is \(x\).
- \(F(x)\): any chosen antiderivative.
- \(C\): the constant of integration.

An indefinite integral is a family of functions, not a number. Remember to include \(+C\) when writing the general result.

## 3. Basic antiderivative formulas

The formulas below are derived by checking the derivative of the right-hand side. In each formula, \(C\) is an arbitrary constant.

### 3.1. Power rule

For \(n\ne-1\):

\[
\boxed{\int x^n\,dx=\frac{x^{n+1}}{n+1}+C.}
\]

Specifically for the case \(n=-1\):

\[
\boxed{\int\frac1x\,dx=\ln|x|+C,}
\]

on any interval not containing \(0\). This formula cannot be replaced by the power rule when \(n=-1\), because then the denominator \(n+1\) equals 0.

Example:

\[
\int x^4\,dx=\frac{x^5}{5}+C,
\qquad
\int\frac1{x^3}\,dx=-\frac1{2x^2}+C.
\]

### 3.2. Exponential and logarithmic functions

\[
\int e^x\,dx=e^x+C,
\]

\[
\int a^x\,dx=\frac{a^x}{\ln a}+C
\quad(a>0,\ a\ne1),
\]

\[
\int\ln x\,dx=x\ln x-x+C
\quad(x>0).
\]

### 3.3. Trigonometric functions

\[
\int\sin x\,dx=-\cos x+C,
\]

\[
\int\cos x\,dx=\sin x+C,
\]

\[
\int\sec^2x\,dx=\tan x+C,
\]

\[
\int\csc^2x\,dx=-\cot x+C,
\]

\[
\int\sec x\tan x\,dx=\sec x+C,
\]

\[
\int\csc x\cot x\,dx=-\csc x+C.
\]

The formulas apply only on intervals where the integrand is defined and continuous.

### 3.4. Other commonly used formulas

\[
\int\frac{1}{1+x^2}\,dx=\arctan x+C,
\]

\[
\int\frac{1}{\sqrt{1-x^2}}\,dx=\arcsin x+C
\quad(-1<x<1).
\]

Basic formulas should be memorized along with their domains of definition. When an antiderivative is not immediately recognizable, one can try algebraic manipulation or substitution.

## 4. Linearity of the indefinite integral

For constants \(a,b\) and functions that have antiderivatives:

\[
\boxed{\int(af(x)+bg(x))\,dx
=a\int f(x)\,dx+b\int g(x)\,dx.}
\]

This property allows splitting a sum into individual integrals and pulling constants outside.

Example:

\[
\begin{aligned}
\int(3x^2-4x+5)\,dx
&=3\int x^2\,dx-4\int x\,dx+5\int1\,dx\\
&=x^3-2x^2+5x+C.
\end{aligned}
\]

Note: when combining constants of integration from multiple parts, only a single general constant \(C\) is needed.

## 5. Method of substitution

### 5.1. Idea

Substitution uses the chain rule in reverse. If the expression contains a composite function \(g(x)\) together with its derivative \(g'(x)\), set

\[
u=g(x),\qquad du=g'(x)\,dx.
\]

Then:

\[
\boxed{\int f(g(x))g'(x)\,dx
=\int f(u)\,du.}
\]

After integrating with respect to \(u\), substitute \(u=g(x)\) back.

### 5.2. Substitution example

Compute

\[
\int 2x\cos(x^2)\,dx.
\]

Set \(u=x^2\), so \(du=2x\,dx\). We obtain:

\[
\begin{aligned}
\int 2x\cos(x^2)\,dx
&=\int\cos u\,du\\
&=\sin u+C\\
&=\boxed{\sin(x^2)+C}.
\end{aligned}
\]

Check by differentiating:

\[
\frac{d}{dx}\sin(x^2)=2x\cos(x^2),
\]

which matches the original function.

### 5.3. Substitution with linear expressions

If \(a\ne0\), we have:

\[
\int f(ax+b)\,dx
=\frac1aF(ax+b)+C,
\]

where \(F'=f\). The factor \(1/a\) appears because the derivative of \(ax+b\) equals \(a\).

Example:

\[
\int e^{3x+1}\,dx=\frac13e^{3x+1}+C.
\]

## 6. Method of integration by parts

### 6.1. Formula

From the product rule for differentiation:

\[
(u(x)v(x))'=u'(x)v(x)+u(x)v'(x),
\]

rearranging terms and taking the antiderivative gives the **integration by parts** formula:

\[
\boxed{\int u\,dv=uv-\int v\,du.}
\]

Here \(du=u'(x)\,dx\), and \(v\) is an antiderivative of \(dv\).

This method is useful when the integrand is a product of two expressions, where one expression becomes simpler after differentiation and the other has an easily found antiderivative.

### 6.2. Example

Compute

\[
\int xe^x\,dx.
\]

Choose \(u=x\), \(dv=e^x\,dx\). Then \(du=dx\), \(v=e^x\). Applying the formula:

\[
\begin{aligned}
\int xe^x\,dx
&=xe^x-\int e^x\,dx\\
&=xe^x-e^x+C\\
&=\boxed{e^x(x-1)+C}.
\end{aligned}
\]

Check:

\[
\frac{d}{dx}[e^x(x-1)]
=e^x(x-1)+e^x=xe^x.
\]

### 6.3. Choosing \(u\) and \(dv\)

The choice of components affects the difficulty of the remaining integral. A practical guideline is to choose \(u\) so that its derivative is simpler, and \(dv\) so that its antiderivative is easy to find.

For example, for the integral \(\int x\ln x\,dx\), choosing \(u=\ln x\) and \(dv=x\,dx\) is usually convenient because \(du=dx/x\) and \(v=x^2/2\).

Then:

\[
\begin{aligned}
\int x\ln x\,dx
&=\frac{x^2}{2}\ln x-\frac12\int x\,dx\\
&=\boxed{\frac{x^2}{2}\ln x-\frac{x^2}{4}+C}
\end{aligned}
\]

on the domain \(x>0\).

## 7. Definite integrals and Riemann sums

### 7.1. Partitioning an interval into subintervals

Let \(f\) be a function defined on the closed interval \([a,b]\). Partition the interval into \(n\) subintervals:

\[
a=x_0<x_1<\cdots<x_n=b.
\]

The width of the \(i\)-th subinterval is

\[
\Delta x_i=x_i-x_{i-1}.
\]

Choose a sample point \(\xi_i\in[x_{i-1},x_i]\). The sum

\[
S_n=\sum_{i=1}^{n}f(\xi_i)\Delta x_i
\]

is called a Riemann sum. Each term approximates the contribution of the function on a small subinterval by the height \(f(\xi_i)\) multiplied by the width \(\Delta x_i\).

### 7.2. Definition of the definite integral

If the limit of the Riemann sums exists and does not depend on the choice of sample points as the maximum width of the subintervals approaches 0, that limit is called the **definite integral**:

\[
\boxed{
\int_a^b f(x)\,dx
=\lim_{\max_i\Delta x_i\to0}
\sum_{i=1}^{n}f(\xi_i)\Delta x_i.
}
\]

For a continuous function on the closed interval \([a,b]\), this Riemann integral always exists.

Notation:

- \(a\): lower limit of integration.
- \(b\): upper limit of integration.
- \(f(x)\): integrand.
- \(dx\): variable of integration.

Unlike an indefinite integral, a definite integral yields a real number when the integrability conditions are satisfied.

### 7.3. Geometric meaning

If \(f(x)\ge0\) on \([a,b]\), the integral

\[
\int_a^b f(x)\,dx
\]

equals the area of the region lying under the graph \(y=f(x)\), above the \(x\)-axis, and between the two vertical lines \(x=a\) and \(x=b\).

If \(f\) takes both positive and negative values, the integral is the **signed area**: the part above the \(x\)-axis contributes positively, and the part below the \(x\)-axis contributes negatively. Therefore, the integral does not necessarily equal the total geometric area.

The total geometric area between the graph and the \(x\)-axis is given by

\[
\boxed{\int_a^b|f(x)|\,dx.}
\]

### 7.4. Simple Riemann sum example

Consider \(f(x)=x\) on \([0,1]\), divide the interval into \(n\) equal parts, and choose the right endpoints \(\xi_i=i/n\). Then:

\[
\begin{aligned}
S_n
&=\sum_{i=1}^{n}\frac{i}{n}\frac1n\\
&=\frac1{n^2}\sum_{i=1}^{n}i\\
&=\frac1{n^2}\cdot\frac{n(n+1)}2\\
&=\frac12+\frac1{2n}.
\end{aligned}
\]

Letting \(n\to\infty\), we get:

\[
\int_0^1x\,dx
=\lim_{n\to\infty}S_n
=\boxed{\frac12}.
\]

This result is also the area of a triangle with base 1 and height 1.

## 8. Properties of definite integrals

For integrable functions \(f,g\), constants \(c\), and appropriate limits of integration:

### 8.1. Linearity

\[
\boxed{\int_a^b(cf(x)+g(x))\,dx
=c\int_a^bf(x)\,dx+\int_a^bg(x)\,dx.}
\]

### 8.2. Reversing the limits of integration

\[
\boxed{\int_a^bf(x)\,dx=-\int_b^af(x)\,dx.}
\]

If the two limits are equal:

\[
\int_a^af(x)\,dx=0.
\]

### 8.3. Additivity over intervals

For \(a\le c\le b\):

\[
\boxed{\int_a^bf(x)\,dx
=\int_a^cf(x)\,dx+\int_c^bf(x)\,dx.}
\]

This property allows splitting a complex interval into simpler subintervals.

### 8.4. Monotonicity

If \(f(x)\le g(x)\) on \([a,b]\), with \(a\le b\), then

\[
\int_a^bf(x)\,dx\le\int_a^bg(x)\,dx.
\]

In particular, if \(f(x)\ge0\), then \(\int_a^bf(x)\,dx\ge0\).

### 8.5. Absolute value inequality

\[
\boxed{
\left|\int_a^bf(x)\,dx\right|
\le\int_a^b|f(x)|\,dx.
}
\]

The absolute value of the signed integral does not exceed the total geometric area.

### 8.6. Symmetry

On a symmetric interval \([-a,a]\):

- If \(f\) is an odd function, \(f(-x)=-f(x)\), then

\[
\int_{-a}^{a}f(x)\,dx=0.
\]

- If \(f\) is an even function, \(f(-x)=f(x)\), then

\[
\int_{-a}^{a}f(x)\,dx=2\int_0^af(x)\,dx.
\]

Example:

\[
\int_{-2}^{2}x^3\,dx=0,\qquad
\int_{-2}^{2}x^2\,dx=2\int_0^2x^2\,dx=\frac{16}{3}.
\]

## 9. Fundamental Theorem of Calculus

The Fundamental Theorem of Calculus (FTC) states the relationship between differentiation and integration. There are two commonly used parts.

### 9.1. First part: derivative of the accumulation function

If \(f\) is continuous on \([a,b]\), define

\[
F(x)=\int_a^xf(t)\,dt.
\]

Then \(F\) is differentiable on \((a,b)\) and

\[
\boxed{F'(x)=f(x).}
\]

This means the rate of change of the accumulated quantity from \(a\) to \(x\) equals the instantaneous value of the function being accumulated.

For example, if

\[
G(x)=\int_1^x(t^2+1)\,dt,
\]

then by the theorem:

\[
G'(x)=x^2+1.
\]

There is no need to evaluate the integral first and then differentiate.

### 9.2. Second part: evaluating integrals via antiderivatives

If \(f\) is continuous on \([a,b]\) and \(F\) is an antiderivative of \(f\), i.e. \(F'=f\), then

\[
\boxed{\int_a^bf(x)\,dx=F(b)-F(a).}
\]

Notation:

\[
\int_a^bf(x)\,dx=\left[F(x)\right]_a^b.
\]

This is the most important tool for evaluating definite integrals in single-variable calculus.

### 9.3. Application example

Compute

\[
\int_0^2(3x^2+2x)\,dx.
\]

An antiderivative is \(F(x)=x^3+x^2\). By the second part of the theorem:

\[
\begin{aligned}
\int_0^2(3x^2+2x)\,dx
&=[x^3+x^2]_0^2\\
&=(8+4)-0\\
&=\boxed{12}.
\end{aligned}
\]

Do not add the constant \(C\) to the final result of a definite integral, because the difference \(F(b)-F(a)\) automatically cancels any constant.

## 10. Substitution in definite integrals

With the substitution \(u=g(x)\), if \(g\) is differentiable and the related functions are continuous, both limits of integration must also be changed:

\[
\boxed{
\int_a^bf(g(x))g'(x)\,dx
=\int_{g(a)}^{g(b)}f(u)\,du.
}
\]

Unlike indefinite integrals, here there is no need to substitute back to \(x\) once the limits have been properly changed.

### Example

Compute

\[
\int_0^1 2x\cos(x^2)\,dx.
\]

Set \(u=x^2\), \(du=2x\,dx\). When \(x=0\), \(u=0\); when \(x=1\), \(u=1\). Therefore:

\[
\begin{aligned}
\int_0^1 2x\cos(x^2)\,dx
&=\int_0^1\cos u\,du\\
&=[\sin u]_0^1\\
&=\boxed{\sin1}.
\end{aligned}
\]

A common mistake is changing the differential expression while forgetting to change the limits, leading to an inconsistent result in terms of the integration variable.

## 11. Definite integration by parts

From the integration by parts formula, for sufficiently smooth functions on \([a,b]\):

\[
\boxed{
\int_a^bu(x)v'(x)\,dx
=\left[u(x)v(x)\right]_a^b
-\int_a^bu'(x)v(x)\,dx.
}
\]

### Example

Compute

\[
\int_0^1xe^x\,dx.
\]

Choose \(u=x\), \(dv=e^x\,dx\), which gives \(du=dx\), \(v=e^x\). Then:

\[
\begin{aligned}
\int_0^1xe^x\,dx
&=[xe^x]_0^1-\int_0^1e^x\,dx\\
&=e-(e-1)\\
&=\boxed{1}.
\end{aligned}
\]

Integration by parts is often suitable when one factor simplifies after differentiation.

## 12. Average value of a function on an interval

If \(f\) is continuous on \([a,b]\) with \(a<b\), the **average value** of the function on the interval is

\[
\boxed{
f_{\mathrm{tb}}=\frac1{b-a}\int_a^bf(x)\,dx.
}
\]

This quantity equals the height of a rectangle with base \(b-a\) whose area equals the signed area under the graph of the function.

The Mean Value Theorem for Integrals states that there exists \(c\in[a,b]\) such that

\[
\int_a^bf(x)\,dx=f(c)(b-a).
\]

### Example

The average value of \(f(x)=x^2\) on \([0,3]\) is

\[
\begin{aligned}
f_{\mathrm{tb}}
&=\frac13\int_0^3x^2\,dx\\
&=\frac13\left[\frac{x^3}{3}\right]_0^3\\
&=\boxed{3}.
\end{aligned}
\]

The value \(3\) equals \(f(\sqrt3)\), consistent with the Mean Value Theorem.

## 13. Applications of definite integrals

### 13.1. Displacement from velocity

If \(v(t)\) is the velocity of an object over the time interval \([t_0,t_1]\), the displacement is

\[
\Delta s=\int_{t_0}^{t_1}v(t)\,dt.
\]

If the velocity is negative, the object moves in the negative direction and that portion contributes negatively to the displacement. The distance traveled, if the velocity is continuous, is

\[
D=\int_{t_0}^{t_1}|v(t)|\,dt.
\]

Displacement and distance differ when the object changes direction.

### 13.2. Accumulated quantity from rate

If \(r(t)\) is the rate of accumulation of a quantity and \(r(t)\ge0\), the accumulated quantity from \(t_0\) to \(t_1\) is

\[
Q=\int_{t_0}^{t_1}r(t)\,dt.
\]

For example, if the average processing rate is modeled as \(r(t)\) requests per second, integrating with respect to seconds gives the number of requests processed under the continuous model. The unit of the integral is the unit of \(r\) multiplied by the unit of the time variable.

### 13.3. Area between two graphs

If \(f(x)\ge g(x)\) on \([a,b]\), the area of the region lying between the two graphs is

\[
\boxed{A=\int_a^b(f(x)-g(x))\,dx.}
\]

If the two graphs switch positions on the interval, one must split the interval at the intersection points or use

\[
A=\int_a^b|f(x)-g(x)|\,dx.
\]

### 13.4. Accumulation function in systems

Suppose \(\lambda(t)\) is the arrival rate of requests to a system over time. The total number of requests arriving in the interval \([a,b]\) under the continuous model is

\[
N=\int_a^b\lambda(t)\,dt.
\]

If the arrival rate is constant \(\lambda(t)=\lambda_0\), then

\[
N=\lambda_0(b-a).
\]

For example, a rate of 120 requests per minute over 5 minutes corresponds to an accumulated quantity of 600 requests. When actual data are discrete counts, the integral serves as an approximation model or describes an average rate; it does not replace specifying a probabilistic model of the counting process.

## 14. Improper integrals: notes on infinite intervals and discontinuities

Some integrals have infinite limits or an unbounded integrand at an endpoint. They are defined using limits and are called **improper integrals**. For example:

\[
\int_a^\infty f(x)\,dx
=\lim_{b\to\infty}\int_a^bf(x)\,dx
\]

if the limit exists and is finite.

For a function with an infinite discontinuity at endpoint \(a\):

\[
\int_a^bf(x)\,dx
=\lim_{c\to a^+}\int_c^bf(x)\,dx.
\]

An improper integral converges if the limit is finite and diverges if a finite limit does not exist. For instance:

\[
\int_1^\infty\frac1{x^2}\,dx
=\lim_{b\to\infty}\left[-\frac1x\right]_1^b=1,
\]

so the integral converges.

Meanwhile:

\[
\int_1^\infty\frac1x\,dx
=\lim_{b\to\infty}[\ln x]_1^b=+\infty,
\]

so the integral diverges. One must not directly substitute infinity or apply the Newton–Leibniz formula mechanically across a discontinuity or an infinite limit without taking a limit.

## 15. Workflow for solving antiderivative and integral problems

When encountering a problem, follow this sequence:

1. Identify the variable of integration, the domain, and the points where the function is discontinuous.
2. If it is an indefinite integral, find an antiderivative and include \(+C\).
3. If it is a definite integral, clearly identify the lower and upper limits.
4. Recognize basic formulas, then consider linearity, substitution, or integration by parts.
5. For a definite integral, apply the Fundamental Theorem of Calculus if an antiderivative can be found.
6. When performing substitution in a definite integral, change both limits in terms of the new variable.
7. Check signs and units: a signed integral can be negative; geometric area is non-negative.
8. If the function has a discontinuity or an infinite limit, write a limit and check convergence.
9. Verify an antiderivative by differentiating the result.

## 16. Self-check exercises

**Exercise 1.** Find the general antiderivative:

\[
\int(6x^2-4x+3)\,dx.
\]

Applying linearity and the power rule:

\[
2x^3-2x^2+3x+C.
\]

**Exercise 2.** Compute:

\[
\int_1^2(2x+1)\,dx.
\]

An antiderivative is \(F(x)=x^2+x\), so

\[
[x^2+x]_1^2=(4+2)-(1+1)=4.
\]

**Exercise 3.** Compute:

\[
\int 3x^2e^{x^3}\,dx.
\]

Set \(u=x^3\), \(du=3x^2dx\). Result:

\[
\int e^u\,du=e^{x^3}+C.
\]

**Exercise 4.** Compute:

\[
\int_0^1xe^x\,dx.
\]

Use integration by parts with \(u=x\), \(dv=e^xdx\):

\[
[xe^x]_0^1-\int_0^1e^x\,dx
=e-(e-1)=1.
\]

**Exercise 5.** Compute the area of the plane region lying between \(y=2x\) and the \(x\)-axis on \([0,3]\).

Since \(2x\ge0\) on the interval:

\[
A=\int_0^32x\,dx=[x^2]_0^3=9.
\]

**Exercise 6.** A constant processing rate is 50 units per second. Compute the amount of work completed in 12 seconds under the continuous model.

\[
Q=\int_0^{12}50\,dt=50(12)=600
\]

units of work.

**Exercise 7.** Compute:

\[
\int_{-2}^{2}(x^3+2x^2)\,dx.
\]

The function \(x^3\) is odd, so its integral over the symmetric interval is 0. The function \(2x^2\) is even:

\[
\begin{aligned}
\int_{-2}^{2}(x^3+2x^2)\,dx
&=2\int_0^22x^2\,dx\\
&=4\left[\frac{x^3}{3}\right]_0^2\\
&=\frac{32}{3}.
\end{aligned}
\]

**Exercise 8.** Determine whether the following improper integral converges or diverges:

\[
\int_1^\infty\frac1{x^3}\,dx.
\]

We have:

\[
\begin{aligned}
\int_1^\infty x^{-3}\,dx
&=\lim_{b\to\infty}\left[-\frac1{2x^2}\right]_1^b\\
&=\lim_{b\to\infty}\left(\frac12-\frac1{2b^2}\right)\\
&=\frac12.
\end{aligned}
\]

The integral converges and has the value \(1/2\).

The exercises test basic antiderivatives, definite integrals, substitution, integration by parts, area, accumulated quantity, symmetry, and improper integrals.
