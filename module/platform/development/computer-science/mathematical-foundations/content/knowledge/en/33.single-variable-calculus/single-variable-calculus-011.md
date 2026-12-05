# Improper integrals and convergence criteria

Ordinary definite integrals assume that the function is considered on a finite interval and is well-behaved enough for the integral to exist. In many problems, we need to compute the area over an infinitely extending interval, the total effect of a signal over unbounded time, or the integral of a function that grows without bound at a point. These cases are described by **improper integrals**.

An improper integral is defined through a limit. We replace an infinite bound with a finite bound and let that bound tend to infinity; or we replace a singular point with a point inside the domain and approach the singular point. The integral converges only when the corresponding limit exists and is finite. Therefore, having a nice-looking expression for an antiderivative is not sufficient to conclude that an improper integral converges.

This lesson belongs to the **Single-Variable Calculus** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners practice reasoning about correctness, analyzing algorithm growth, and modeling problems using mathematical notation and structures.

After this lesson, learners can:

- Distinguish ordinary definite integrals from improper integrals.
- Write the definitions of improper integrals of the first kind, the second kind, and combined cases using limits.
- Check each side separately when the interval of integration contains an interior singular point.
- Distinguish convergence, divergence, absolute convergence, and conditional convergence.
- Use standard \(p\)-type integrals to determine convergence thresholds at infinity and near a singular point.
- Apply the direct comparison test, the limit comparison test, and Dirichlet's test.
- Recognize the Cauchy principal value and distinguish it from the convergence of an ordinary improper integral.
- Analyze examples involving rational functions, logarithmic functions, and oscillating functions.
- Relate improper integrals to probability, expectation, signals, and modeling in computer science.

## 1. Why do we need improper integrals?

The definite integral:

\[
\int_a^b f(x)\,dx
\]

is usually constructed when \(a,b\) are finite and \(f\) is continuous or satisfies appropriate integrability conditions on \([a,b]\).

There are two situations where this notation needs to be extended:

1. The interval of integration is unbounded, for example \([a,\infty)\).
2. The function is unbounded at an interior point or at a boundary of the interval, for example \(f(x)=1/\sqrt{x}\) as \(x\to0^+\).

Examples:

\[
\int_1^\infty \frac1{x^2}\,dx
\]

has an infinite upper bound, while:

\[
\int_0^1 \frac1{\sqrt{x}}\,dx
\]

has a function that grows without bound as \(x\to0^+\).

We do not replace \(\infty\) with a number and treat the result as an ordinary integral. Instead, we define the integral via the limit of integrals on finite intervals.

### 1.1. Convergence and divergence

An improper integral **converges** if the limit used to define it exists and is a finite real number.

If the limit does not exist or has magnitude tending to infinity, the integral **diverges**.

Examples:

\[
\int_1^\infty\frac1{x^2}\,dx=1
\]

converges, whereas:

\[
\int_1^\infty\frac1x\,dx
\]

diverges.

Both functions have elementary antiderivatives, but their behavior at infinity differs. Convergence conditions must be checked using limits.

## 2. Improper integrals of the first kind: infinite intervals

An integral with at least one infinite bound is called an improper integral of the **first kind**.

### 2.1. Upper bound is infinity

Definition:

\[
\boxed{
\int_a^\infty f(x)\,dx
=
\lim_{R\to\infty}\int_a^R f(x)\,dx
}
\]

if the limit on the right exists and is finite.

If the limit equals \(L\), we say the integral converges and has value \(L\). If the limit is not finite or does not exist, the integral diverges.

**Example 1:**

\[
\int_1^\infty\frac1{x^2}\,dx.
\]

We compute on a finite interval:

\[
\begin{aligned}
\int_1^R x^{-2}\,dx
&=\left[-\frac1x\right]_1^R\\
&=1-\frac1R.
\end{aligned}
\]

Taking the limit:

\[
\int_1^\infty\frac1{x^2}\,dx
=\lim_{R\to\infty}\left(1-\frac1R\right)=1.
\]

Thus the integral converges.

**Example 2:**

\[
\int_1^\infty\frac1x\,dx.
\]

We have:

\[
\int_1^R\frac1x\,dx=\ln R.
\]

Since:

\[
\lim_{R\to\infty}\ln R=+\infty,
\]

the integral diverges.

### 2.2. Lower bound is negative infinity

Definition:

\[
\boxed{
\int_{-\infty}^{b}f(x)\,dx
=
\lim_{A\to-\infty}\int_A^b f(x)\,dx.
}
\]

The integral converges when the limit is finite.

Example:

\[
\int_{-\infty}^{0}e^x\,dx
=
\lim_{A\to-\infty}[e^x]_A^0
=
\lim_{A\to-\infty}(1-e^A)=1.
\]

### 2.3. Both bounds are infinite

For:

\[
\int_{-\infty}^{\infty}f(x)\,dx,
\]

we must choose a finite point \(c\) and split:

\[
\boxed{
\int_{-\infty}^{\infty}f(x)\,dx
=
\int_{-\infty}^{c}f(x)\,dx
+
\int_c^\infty f(x)\,dx.
}
\]

The integral over the entire line converges when **both one-sided integrals converge**.

One must not merely consider the symmetric limit:

\[
\lim_{R\to\infty}\int_{-R}^{R}f(x)\,dx
\]

and conclude that the ordinary improper integral converges. The two sides may diverge while canceling each other out in the symmetric limit.

**Example:**

\[
\int_{-\infty}^{\infty}\frac1{1+x^2}\,dx.
\]

Split at 0:

\[
\int_{-\infty}^{0}\frac1{1+x^2}\,dx
+
\int_0^\infty\frac1{1+x^2}\,dx.
\]

Since an antiderivative is \(\arctan x\), each side equals \(\pi/2\). Therefore:

\[
\boxed{
\int_{-\infty}^{\infty}\frac1{1+x^2}\,dx=\pi.
}
\]

## 3. Improper integrals of the second kind: unbounded functions

An improper integral of the **second kind** occurs when the function is unbounded at a finite point, even though the interval of integration may be finite.

### 3.1. Function unbounded at the right endpoint

If \(f\) is continuous on \([a,b)\) but unbounded as \(x\to b^-\), we define:

\[
\boxed{
\int_a^b f(x)\,dx
=
\lim_{t\to b^-}\int_a^t f(x)\,dx.
}
\]

**Example 1:**

\[
\int_0^1\frac1{\sqrt{x}}\,dx.
\]

We replace the singular lower bound with \(\varepsilon>0\):

\[
\begin{aligned}
\int_\varepsilon^1x^{-1/2}\,dx
&=[2\sqrt{x}]_\varepsilon^1\\
&=2-2\sqrt{\varepsilon}.
\end{aligned}
\]

Therefore:

\[
\boxed{
\int_0^1\frac1{\sqrt{x}}\,dx
=\lim_{\varepsilon\to0^+}(2-2\sqrt{\varepsilon})=2.
}
\]

The function grows without bound at 0, yet the integral still converges.

**Example 2:**

\[
\int_0^1\frac1x\,dx.
\]

We have:

\[
\int_\varepsilon^1\frac1x\,dx=-\ln\varepsilon.
\]

As \(\varepsilon\to0^+\), the result tends to \(+\infty\). Thus the integral diverges.

### 3.2. Function unbounded at the left endpoint

If the function is unbounded as \(x\to a^+\), we use:

\[
\boxed{
\int_a^b f(x)\,dx
=
\lim_{t\to a^+}\int_t^b f(x)\,dx.
}
\]

A singular point at the left endpoint must be handled by a right-hand limit.

### 3.3. Singular point inside the interval

If \(f\) is unbounded at \(c\in(a,b)\), we must split:

\[
\boxed{
\int_a^b f(x)\,dx
=
\int_a^c f(x)\,dx+\int_c^b f(x)\,dx
}
\]

in the improper sense, where:

\[
\int_a^c f(x)\,dx
=\lim_{t\to c^-}\int_a^t f(x)\,dx,
\]

\[
\int_c^b f(x)\,dx
=\lim_{t\to c^+}\int_t^b f(x)\,dx.
\]

Both limits must exist and be finite.

**Example:**

\[
\int_{-1}^{1}\frac1{x^2}\,dx.
\]

We split at \(0\). Each side contains an integral of the form \(\int_\varepsilon^1x^{-2}\,dx\), which has limit \(+\infty\). Thus the integral diverges.

### 3.4. Do not add two sides to hide divergence

For:

\[
\int_{-1}^{1}\frac1x\,dx,
\]

if computed separately:

\[
\int_{-1}^{0}\frac1x\,dx=-\infty,
\qquad
\int_0^1\frac1x\,dx=+\infty.
\]

Neither one-sided integral converges. Hence the ordinary improper integral does not exist.

Writing \(-\infty+\infty=0\) is invalid.

## 4. Combined cases

An integral can simultaneously have an infinite bound and a singular point. In that case, it must be split into parts and each limit handled separately.

Example:

\[
\int_0^\infty\frac1{\sqrt{x}(1+x)}\,dx.
\]

The function is unbounded at 0 and the interval extends to infinity. We split at a finite point, for example 1:

\[
\int_0^1\frac1{\sqrt{x}(1+x)}\,dx
+
\int_1^\infty\frac1{\sqrt{x}(1+x)}\,dx.
\]

- Near 0, the function has asymptotic order \(x^{-1/2}\); the integral converges because the exponent \(1/2<1\).
- As \(x\to\infty\), the function has asymptotic order \(x^{-3/2}\); the integral converges because the exponent \(3/2>1\).

Thus the combined integral converges. Splitting the domain helps determine the right condition at each end.

## 5. Standard benchmark: p-type integrals

Two families of power-type integrals provide basic thresholds for testing many other integrals.

### 5.1. Integral at infinity

Consider:

\[
\int_1^\infty\frac1{x^p}\,dx.
\]

For \(p\ne1\):

\[
\int_1^R x^{-p}\,dx
=
\frac{R^{1-p}-1}{1-p}.
\]

- If \(p>1\), \(R^{1-p}\to0\), the integral converges.
- If \(p<1\), \(R^{1-p}\to\infty\), the integral diverges.
- If \(p=1\), the integral equals \(\ln R\), which also diverges.

Therefore:

\[
\boxed{
\int_1^\infty\frac1{x^p}\,dx
\text{ converges if and only if }p>1.
}
\]

When \(p>1\), the value is:

\[
\int_1^\infty x^{-p}\,dx=\frac1{p-1}.
\]

### 5.2. Integral near a finite singular point

Consider:

\[
\int_0^1\frac1{x^p}\,dx.
\]

For \(p\ne1\):

\[
\int_\varepsilon^1x^{-p}\,dx
=
\frac{1-\varepsilon^{1-p}}{1-p}.
\]

- If \(p<1\), \(\varepsilon^{1-p}\to0\), the integral converges.
- If \(p>1\), \(\varepsilon^{1-p}\to\infty\), the integral diverges.
- If \(p=1\), the integral equals \(-\ln\varepsilon\), which diverges.

Therefore:

\[
\boxed{
\int_0^1\frac1{x^p}\,dx
\text{ converges if and only if }p<1.
}
\]

When \(p<1\), the value is:

\[
\int_0^1x^{-p}\,dx=\frac1{1-p}.
\]

### 5.3. Comparing the two thresholds

| Region under consideration | Standard integral | Convergence condition |
|---|---|---|
| As \(x\to\infty\) | \(\int_1^\infty x^{-p}\,dx\) | \(p>1\) |
| As \(x\to0^+\) | \(\int_0^1 x^{-p}\,dx\) | \(p<1\) |
| As \(x\to c\) | \(\int |x-c|^{-p}\,dx\) near \(c\) | \(p<1\) on each side |

A common mistake is applying the same threshold to both infinity and a finite singular point. At infinity we need \(p>1\), whereas near 0 we need \(p<1\).

## 6. Direct comparison test

The comparison test helps deduce convergence or divergence without computing an antiderivative.

Suppose \(f,g\) are continuous and nonnegative on an interval sufficiently far toward infinity.

### 6.1. Comparison to prove convergence

If:

\[
0\leq f(x)\leq g(x)
\]

and:

\[
\int_a^\infty g(x)\,dx
\]

converges, then:

\[
\boxed{\int_a^\infty f(x)\,dx\text{ converges}.}
\]

Reason: the area under \(f\) does not exceed the area under \(g\), and the latter area is finite.

**Example:**

\[
\int_1^\infty\frac1{x^2+1}\,dx.
\]

For \(x\geq1\):

\[
0\leq\frac1{x^2+1}\leq\frac1{x^2}.
\]

Since:

\[
\int_1^\infty\frac1{x^2}\,dx
\]

converges, it follows that the integral under consideration converges.

### 6.2. Comparison to prove divergence

If:

\[
0\leq g(x)\leq f(x)
\]

and:

\[
\int_a^\infty g(x)\,dx
\]

diverges, then:

\[
\boxed{\int_a^\infty f(x)\,dx\text{ diverges}.}
\]

**Example:**

\[
\int_1^\infty\frac1{x+1}\,dx.
\]

For \(x\geq1\):

\[
\frac1{x+1}\geq\frac1{2x}.
\]

Since:

\[
\int_1^\infty\frac1{2x}\,dx
\]

diverges, the original integral also diverges.

### 6.3. Comparison near a singular point

The same principle applies as \(x\to c\). For example, if for \(x\) sufficiently close to \(c\):

\[
0\leq f(x)\leq C|x-c|^{-p}
\]

with \(p<1\), then the integral of \(f\) near \(c\) converges.

If:

\[
f(x)\geq C|x-c|^{-p}
\]

with \(p\geq1\), \(C>0\), then the nonnegative integral of \(f\) near \(c\) diverges.

## 7. Limit comparison test

When two functions have the same rate of growth or decay, we can use their ratio.

Suppose \(f(x),g(x)>0\) when \(x\) is sufficiently large and:

\[
\lim_{x\to\infty}\frac{f(x)}{g(x)}=L,
\qquad 0<L<\infty.
\]

Then:

\[
\boxed{
\int_a^\infty f(x)\,dx
\text{ and }
\int_a^\infty g(x)\,dx
\text{ either both converge or both diverge}.
}
\]

The idea is that when \(x\) is sufficiently large, the ratio \(f/g\) is bounded above and below by positive constants. Therefore the two functions have the same convergence behavior.

### 7.1. Example

Consider:

\[
\int_1^\infty\frac{3x+2}{x^3+1}\,dx.
\]

Choose the comparison function:

\[
g(x)=\frac1{x^2}.
\]

We have:

\[
\lim_{x\to\infty}
\frac{(3x+2)/(x^3+1)}{1/x^2}
=
\lim_{x\to\infty}\frac{3x^3+2x^2}{x^3+1}=3.
\]

The limit lies in \((0,\infty)\). Since \(\int_1^\infty x^{-2}\,dx\) converges, the given integral converges.

### 7.2. Using asymptotic equivalence

If:

\[
f(x)\sim g(x)
\quad\text{as }x\to\infty,
\]

meaning \(f(x)/g(x)\to1\), then two positive functions have the same convergence behavior at infinity.

Example:

\[
\frac{2x^2+1}{x^3+4x}
\sim\frac2x.
\]

Since \(\int_1^\infty 2/x\,dx\) diverges, the integral of the function on the left also diverges.

Limit comparison must be applied to nonnegative or positive functions in the region under consideration. For sign-changing functions, one should examine the absolute value or use another appropriate test.

## 8. Integrals with logarithms

When a function contains a logarithm, we can use substitution to reduce it to a \(p\)-type integral.

Consider:

\[
\int_e^\infty\frac1{x(\ln x)^p}\,dx.
\]

Let:

\[
u=\ln x,\qquad du=\frac{dx}{x}.
\]

When \(x=e\), \(u=1\); as \(x\to\infty\), \(u\to\infty\). Therefore:

\[
\int_e^\infty\frac{dx}{x(\ln x)^p}
=
\int_1^\infty\frac{du}{u^p}.
\]

By the \(p\)-type integral test:

\[
\boxed{
\int_e^\infty\frac{dx}{x(\ln x)^p}
\text{ converges if and only if }p>1.
}
\]

Examples:

- \(p=2\): converges.
- \(p=1\): diverges.
- \(p=1/2\): diverges.

This example shows that logarithmic factors can decide convergence behavior when the decay rate of a function is right at the \(1/x\) threshold.

## 9. Absolute convergence and conditional convergence

For functions that can change sign, analyzing the integral has an extra layer of complexity.

The integral:

\[
\int_a^\infty f(x)\,dx
\]

**converges absolutely** if:

\[
\boxed{
\int_a^\infty |f(x)|\,dx<\infty.
}
\]

If the signed integral converges while:

\[
\int_a^\infty |f(x)|\,dx
\]

diverges, we call it **conditional convergence**.

### 9.1. Absolute convergence implies convergence

If \(\int_a^\infty|f(x)|\,dx\) converges, then \(\int_a^\infty f(x)\,dx\) also converges.

Reason:

\[
\left|\int_u^v f(x)\,dx\right|
\leq\int_u^v|f(x)|\,dx.
\]

Because the tail of the absolute-value integral can be made arbitrarily small, the signed tail can also be made arbitrarily small. By the Cauchy criterion, the signed integral converges.

The converse is false: a signed integral can converge thanks to cancellation between positive and negative regions, while the integral of the absolute value diverges.

### 9.2. Example of absolute convergence

Consider:

\[
\int_1^\infty\frac{\cos x}{x^2}\,dx.
\]

We have:

\[
\left|\frac{\cos x}{x^2}\right|
\leq\frac1{x^2}.
\]

Since:

\[
\int_1^\infty\frac1{x^2}\,dx
\]

converges, the comparison test tells us that:

\[
\int_1^\infty\frac{|\cos x|}{x^2}\,dx
\]

converges. Hence the original integral converges absolutely.

### 9.3. Example of conditional convergence: \(\sin x/x\)

Consider:

\[
\int_1^\infty\frac{\sin x}{x}\,dx.
\]

This integral converges by Dirichlet's test in the next section. However:

\[
\int_1^\infty\frac{|\sin x|}{x}\,dx
\]

diverges. Therefore the integral \(\int_1^\infty\sin x/x\,dx\) converges conditionally.

The cancellation between regions where \(\sin x>0\) and \(\sin x<0\) makes the signed integral converge, but is not enough to make the total absolute area finite.

## 10. Dirichlet's test for integrals

Dirichlet's test is an important tool for oscillating integrals.

Suppose:

1. \(F(x)=\int_a^x f(t)\,dt\) is bounded on \([a,\infty)\).
2. \(g(x)\) is monotonic and tends to 0 as \(x\to\infty\).

Then:

\[
\boxed{
\int_a^\infty f(x)g(x)\,dx
\text{ converges}.
}
\]

Intuition: the oscillations of \(f\) create cancellation, while \(g\) decreases steadily toward 0 so the amplitude of the contributions gets smaller and smaller.

### 10.1. Proof sketch using integration by parts

Let:

\[
F(x)=\int_a^x f(t)\,dt.
\]

We have \(F'(x)=f(x)\). For \(R>a\):

\[
\int_a^R f(x)g(x)\,dx
=
F(R)g(R)-\int_a^R F(x)g'(x)\,dx
\]

since \(F(a)=0\).

Because \(F\) is bounded, there exists \(M\) such that \(|F(x)|\leq M\). Since \(g\) is monotonic and tends to 0, the integral of \(|g'|\) on a tail:

\[
\int_A^\infty |g'(x)|\,dx
\]

equals the total decrease of \(g\), which is finite. At the same time, \(F(R)g(R)\to0\). Thus the tail of the integral has a finite limit, so the integral converges.

### 10.2. Application to \(\sin x/x\)

Choose:

\[
f(x)=\sin x,\qquad g(x)=\frac1x.
\]

We have:

\[
F(x)=\int_1^x\sin t\,dt
=\cos1-\cos x,
\]

so \(F\) is bounded. The function \(g(x)=1/x\) decreases monotonically and tends to 0.

By Dirichlet's test:

\[
\int_1^\infty\frac{\sin x}{x}\,dx
\]

converges.

As noted earlier, the absolute-value integral diverges. This is a classic example of conditional convergence.

## 11. Cauchy principal value does not mean convergence

For some integrals with an interior singular point or two infinite bounds, we can consider the **Cauchy principal value**. This is a symmetric limit defined by a specific rule.

Example:

\[
\operatorname{PV}\int_{-1}^{1}\frac1x\,dx
=
\lim_{\varepsilon\to0^+}
\left(
\int_{-1}^{-\varepsilon}\frac1x\,dx
+
\int_{\varepsilon}^{1}\frac1x\,dx
\right)=0.
\]

The two parts have opposite values and therefore cancel in the symmetric limit.

However, the ordinary improper integral:

\[
\int_{-1}^{1}\frac1x\,dx
\]

does not converge, because the two one-sided integrals diverge separately.

The Cauchy principal value is useful in areas such as the Hilbert transform and integral equations, but it must not be used in place of the ordinary definition of convergence.

## 12. Comprehensive examples

### 12.1. Rational function at infinity

Consider:

\[
\int_1^\infty\frac{2x+1}{x^3+2}\,dx.
\]

As \(x\to\infty\):

\[
\frac{2x+1}{x^3+2}\sim\frac2{x^2}.
\]

The standard integral \(\int_1^\infty 2/x^2\,dx\) converges. By limit comparison, the original integral converges.

### 12.2. Logarithmic function near 0

Consider:

\[
\int_0^1|\ln x|\,dx.
\]

Since \(\ln x\leq0\) on \((0,1]\), we have:

\[
\int_\varepsilon^1|\ln x|\,dx
=
\int_\varepsilon^1-\ln x\,dx.
\]

An antiderivative is:

\[
-x\ln x+x.
\]

Therefore:

\[
\begin{aligned}
\int_0^1|\ln x|\,dx
&=\lim_{\varepsilon\to0^+}
[-x\ln x+x]_\varepsilon^1\\
&=1-\lim_{\varepsilon\to0^+}(-\varepsilon\ln\varepsilon+\varepsilon)\\
&=1.
\end{aligned}
\]

The integral converges absolutely. Although \(|\ln x|\to\infty\) as \(x\to0^+\), this growth rate is slow enough that the area is finite.

### 12.3. An integral with both ends needing checks

Consider:

\[
\int_0^\infty\frac1{\sqrt{x}(1+x)}\,dx.
\]

Split at 1.

Near 0:

\[
0\leq\frac1{\sqrt{x}(1+x)}
\leq\frac1{\sqrt{x}},
\]

and \(\int_0^1x^{-1/2}\,dx\) converges.

At infinity, for \(x\geq1\):

\[
0\leq\frac1{\sqrt{x}(1+x)}
\leq\frac1{x^{3/2}},
\]

and \(\int_1^\infty x^{-3/2}\,dx\) converges.

Thus the original integral converges. This proof does not require finding an antiderivative.

### 12.4. Oscillating function with a decaying factor

Consider:

\[
\int_1^\infty\frac{\cos x}{x}\,dx.
\]

Its antiderivative cannot be expressed in terms of elementary functions. We use Dirichlet:

- An antiderivative of \(\cos x\) is \(\sin x\), which is bounded.
- \(1/x\) decreases monotonically to 0.

Hence the integral converges. However, \(\int_1^\infty|\cos x|/x\,dx\) diverges, so this is conditional convergence.

## 13. Cauchy criterion for improper integrals

An improper integral converges if and only if its tail can be made arbitrarily small.

For an integral at infinity, the Cauchy criterion states:

\[
\boxed{
\forall\varepsilon>0,\ \exists A
\text{ such that }
\left|\int_u^v f(x)\,dx\right|<\varepsilon
}
\]

for all \(v>u\geq A\).

Meaning: past a sufficiently large point, the integral over every subinterval in the tail is smaller than any given tolerance.

For a singular point at \(b\), we use an analogous condition: there exists \(\delta>0\) such that every segment sufficiently close to \(b\) has an integral with magnitude smaller than \(\varepsilon\), from the appropriate side.

The Cauchy criterion is the theoretical basis for proving convergence without knowing the value of the integral beforehand.

### 13.1. Case of a nonnegative function

If \(f(x)\geq0\), the function:

\[
F(R)=\int_a^R f(x)\,dx
\]

is nondecreasing in \(R\). Therefore the integral at infinity converges if and only if \(F(R)\) is bounded above.

If the total accumulated area does not grow without bound, a finite limit exists. If it grows without bound, the integral diverges to \(+\infty\).

For sign-changing functions, this monotonicity no longer holds; one must use the Cauchy criterion or tests designed for oscillations.

## 14. Applications in probability and computer science

### 14.1. Normalizing probability density functions

A continuous random variable with density \(f(x)\) must satisfy:

\[
f(x)\geq0,\qquad
\int_{-\infty}^{\infty}f(x)\,dx=1.
\]

The integral over the entire real line is an improper integral. We must check convergence and compute the normalization value accurately.

For example, the standard Cauchy density:

\[
f(x)=\frac1{\pi(1+x^2)}
\]

satisfies:

\[
\int_{-\infty}^{\infty}f(x)\,dx=1.
\]

### 14.2. Expectation can be infinite

For a continuous random variable with density \(f\), the expectation when it exists in the absolute sense is written:

\[
E[X]=\int_{-\infty}^{\infty}x f(x)\,dx.
\]

For the expectation to be finite in the ordinary sense, we need:

\[
\int_{-\infty}^{\infty}|x|f(x)\,dx<\infty.
\]

A density can integrate to 1 yet not have a finite expectation. For example, the standard Cauchy distribution has an integrable density, but its ordinary expectation does not exist because the positive and negative parts diverge separately. Having a symmetric principal value of 0 does not make the expectation exist.

This is very important when using theoretical averages to describe latency, waiting time, or data sizes with heavy tails.

### 14.3. Total effect of a signal over time

In signal processing, a quantity accumulated over an infinite time interval can be described by:

\[
\int_0^\infty |s(t)|\,dt.
\]

If this integral is finite, the signal is absolutely integrable. That condition is often convenient for analyzing transforms and system responses.

### 14.4. Laplace transform

The Laplace transform of \(f\) is defined by:

\[
\mathcal L\{f\}(s)
=
\int_0^\infty e^{-st}f(t)\,dt.
\]

This is an improper integral due to the infinite upper bound. The domain of values \(s\) for which the integral converges depends on the growth rate of \(f(t)\) and the decay factor \(e^{-st}\).

For example, with \(f(t)=1\) and \(s>0\):

\[
\mathcal L\{1\}(s)
=\int_0^\infty e^{-st}\,dt
=\frac1s.
\]

The integral converges because the exponential function decays fast enough.

### 14.5. Evaluating tails in computational models

In probabilistic models or simulations, we may need to evaluate the contribution of very large values. If the density or weight function decays as a power law, the \(p\)-test helps determine whether the expected total effect is finite.

For example, a tail of the form \(1/x^p\) has a finite integral at infinity when \(p>1\). If we need to compute the expectation, we must also account for the factor \(x\), which can change the convergence condition. One should not infer a finite expectation merely from the fact that the density can be normalized.

## 15. Procedure for testing convergence

When encountering an improper integral, proceed in order:

1. **Identify the cause of impropriety.** Infinite bound, unbounded function, or both?
2. **Separate the points to be checked.** Each infinite end or singular point must have its own limit.
3. **Write the definition using limits.** Do not substitute infinity or a singular point directly into an antiderivative.
4. **Try direct computation if convenient.** Find an antiderivative on a finite interval and then take the limit.
5. **If computation is hard, choose a comparison function.** Use \(1/x^p\), logarithmic functions, or exponential functions with similar behavior.
6. **For sign-changing functions, test the absolute value first.** If the absolute-value integral converges, then the original integral converges absolutely.
7. **If there is oscillation, consider Dirichlet.** Check whether an antiderivative of one factor is bounded and the other factor decreases to 0.
8. **Distinguish the Cauchy principal value.** Do not use a symmetric limit in place of one-sided limits.
9. **State the conclusion clearly.** Specify convergence, divergence, absolute convergence, or conditional convergence; if convergent, state the value when computable.

## 16. Common mistakes

**Substituting \(\infty\) directly into the bounds of integration.** Infinity is not a real number; the integral must be defined via limits.

**Using an antiderivative to conclude without taking a limit.** The existence of an antiderivative does not guarantee that the improper integral converges.

**Ignoring one side at an interior singular point.** Both the left-hand and right-hand limits must converge separately.

**Adding two divergent parts to obtain a finite result.** The expression \(+\infty-\infty\) is indeterminate; formal cancellation must not be used.

**Confusing the Cauchy principal value with an ordinary improper integral.** The principal value has its own symmetric limit rule and may exist even when the ordinary integral diverges.

**Using the wrong threshold for the \(p\)-integral.** At infinity we need \(p>1\); near a finite singular point with \(x^{-p}\) we need \(p<1\).

**Using the comparison test for sign-changing functions without taking the absolute value.** Basic direct comparison tests require nonnegative functions; for sign-changing functions, examine \(|f|\) or use an oscillation test.

**Assuming an unbounded function always gives a divergent integral.** For example, \(\int_0^1x^{-1/2}\,dx=2\) converges.

**Assuming that if a signed integral converges, its absolute-value integral also converges.** \(\int_1^\infty\sin x/x\,dx\) converges conditionally, but the absolute-value integral diverges.

**Using a comparison in the wrong direction.** To prove convergence, bound the function under study from above by a larger function whose integral converges. To prove divergence, bound it from below by a smaller function whose integral diverges.

**Checking only one point in a combined integral.** Every endpoint and every singular point must be checked; even one divergent part makes the whole integral diverge.

**Relying on numerical computation at a large bound to conclude convergence.** An integral can grow very slowly; nearly stable values on a finite segment cannot replace a limit proof.

## 17. Self-check exercises

**Exercise 1 — Infinite bound.** Compute and conclude whether it converges or diverges:

\[
\int_1^\infty\frac1{x^3}\,dx.
\]

**Exercise 2 — \(p\)-threshold at infinity.** For what values of \(p\) does the integral \(\int_1^\infty x^{-p}\,dx\) converge?

**Exercise 3 — Singular point at an endpoint.** Compute:

\[
\int_0^1\frac1{\sqrt[3]{x}}\,dx.
\]

**Exercise 4 — \(p\)-threshold near 0.** For what values of \(p\) does the integral \(\int_0^1x^{-p}\,dx\) converge?

**Exercise 5 — Direct comparison.** Prove that:

\[
\int_1^\infty\frac1{x^2+3}\,dx
\]

converges.

**Exercise 6 — Limit comparison.** Test the convergence of:

\[
\int_1^\infty\frac{5x^2+1}{x^3+2x}\,dx.
\]

**Exercise 7 — Logarithm.** For what values of \(p\) does the integral:

\[
\int_e^\infty\frac{dx}{x(\ln x)^p}
\]

converge?

**Exercise 8 — Log function near 0.** Compute:

\[
\int_0^1-\ln x\,dx.
\]

**Exercise 9 — Sign-changing function.** Explain why:

\[
\int_1^\infty\frac{\cos x}{x^2}\,dx
\]

converges absolutely.

**Exercise 10 — Dirichlet.** Use Dirichlet's test to draw a conclusion about:

\[
\int_1^\infty\frac{\sin(2x)}x\,dx.
\]

**Exercise 11 — Cauchy principal value.** Why does the Cauchy principal value of \(\int_{-1}^{1}1/x\,dx\) equal 0 while the ordinary improper integral diverges?

**Exercise 12 — Combined integral.** Test the convergence of:

\[
\int_0^\infty\frac1{\sqrt{x}(1+x)}\,dx
\]

by splitting at \(x=1\) and using comparison.

**Suggested answers:**

1. \(\int_1^R x^{-3}dx=\frac12-\frac1{2R^2}\), so the integral converges and equals \(1/2\).
2. Converges if and only if \(p>1\).
3. \(\int_0^1x^{-1/3}dx=\left[\frac32x^{2/3}\right]_0^1=3/2\), converges.
4. Converges if and only if \(p<1\).
5. For \(x\geq1\), \(0\leq1/(x^2+3)\leq1/x^2\); the comparison integral converges.
6. The ratio with \(1/x\) tends to 5. Since \(\int_1^\infty1/x\,dx\) diverges, the given integral diverges.
7. Substituting \(u=\ln x\) reduces it to \(\int_1^\infty u^{-p}du\); converges if and only if \(p>1\).
8. An antiderivative is \(-x\ln x+x\); the limit at 0 is 0, so the value of the integral is 1.
9. \(0\leq|\cos x|/x^2\leq1/x^2\), and the integral of \(1/x^2\) converges; hence it converges absolutely.
10. Choose \(f(x)=\sin(2x)\), which has bounded antiderivative \(-\cos(2x)/2\); \(g(x)=1/x\) decreases to 0. The integral converges by Dirichlet.
11. The two one-sided integrals diverge to \(-\infty\) and \(+\infty\), respectively. The symmetric limit cancels, but this does not make each one-sided limit finite.
12. On \((0,1]\), the function does not exceed \(x^{-1/2}\); on \([1,\infty)\), the function does not exceed \(x^{-3/2}\). Both comparison integrals converge, so the combined integral converges.

## 18. Learning conclusion

Improper integrals are defined via limits when the interval of integration extends to infinity or when the function is unbounded at a point. Each infinite bound and each singular point must be handled with a separate limit; the integral converges only if every required limit is finite.

The \(p\)-type integrals give two important thresholds:

\[
\int_1^\infty x^{-p}\,dx
\text{ converges when }p>1,
\]

\[
\int_0^1x^{-p}\,dx
\text{ converges when }p<1.
\]

The comparison and limit comparison tests help reduce difficult problems to standard forms. For sign-changing functions, absolute convergence guarantees convergence; when oscillation is present, Dirichlet's test can prove conditional convergence. The Cauchy principal value is a separate concept and does not replace ordinary convergence.

In probability, signal processing, and system modeling, improper integrals help check density normalization, the existence of expectation, total effects over infinite time, and the behavior of distribution tails. When solving problems, identify the exact points where limits are needed, choose an appropriate test, and clearly distinguish convergence from an antiderivative expression merely looking finite.
