# Functions of random variables and derived distributions

In the **Random Variables** chapter, this lesson studies how a probability distribution changes when we apply a function to a random variable. If `X` describes an uncertain quantity and `Y=g(X)`, then `Y` is also a random variable; its distribution depends on the distribution of `X` and how the function `g` transforms values. We will construct the derived distribution using the cumulative distribution function, discrete probability formulas, and the change-of-variables formula for continuous variables.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds mathematical foundations for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; at the same time, it trains the ability to reason about correctness, analyze algorithm growth, and model problems using mathematical notation and structures. Transformations of random variables arise when converting processing time into throughput, latency into rate, measured data into scores, or random states into algorithm cost.

After the lesson, learners can:

- Describe a new random variable `Y=g(X)` from a random variable `X`.
- Write the cumulative distribution function of `Y` via the value set of `X`.
- Compute the probability mass function when `X` is discrete, including when multiple values of `X` yield the same result.
- Use the change-of-variables formula to find the density of a one-to-one function of a continuous variable.
- Handle non-monotonic transformations by summing contributions from all solutions.
- Find the distributions of affine, square, absolute value, and reciprocal transformations.
- Recognize cases where a transformation creates probability concentrated at a point.
- Compute the expectation and variance of a function of a random variable.
- Check the range of values, normalization, and applicability conditions of formulas.

## 1. From a random variable to a new random variable

A random variable `X` assigns a real value to each outcome of a random experiment. If `g` is a measurable function and we set:

\[
\boxed{Y=g(X),}
\]

then `Y` is also a random variable. In probability, this is called a **function of a random variable** or a transformation of a random variable.

Examples:

- `X` is the completion time of a task; `Y=1/X` is the average processing rate in units of tasks per time.
- `X` is measurement error; `Y=X²` is the squared error.
- `X` is a raw score; `Y=2X+5` is the score after a linear rescaling.
- `X` is the number of requests arriving at a server; `Y=min(X,100)` is the recorded number of requests after capping at 100.

A transformation may preserve information, rescale, or merge multiple initial values into the same result. Therefore, one cannot always derive the distribution of `Y` simply by substituting `x` into the distribution formula of `X`; one must determine the probability of the value sets mapped to each outcome.

## 2. Cumulative distribution function: general formula

For any real random variable `Y`, the cumulative distribution function (CDF) is:

\[
F_Y(y)=P(Y\le y).
\]

Because `Y=g(X)`, we have the foundational formula:

\[
\boxed{F_Y(y)=P(g(X)\le y).}
\]

If we denote:

\[
A_y=\{x\in\mathbb R:g(x)\le y\},
\]

then:

\[
F_Y(y)=P(X\in A_y).
\]

This is the general approach, usable for discrete variables, continuous variables, and mixed distributions alike. We find the set of values `x` making `g(x)≤y`, and then compute the probability that `X` falls into that set.

A CDF is always non-decreasing, right-continuous, and satisfies:

\[
\lim_{y\to-\infty}F_Y(y)=0,\qquad
\lim_{y\to+\infty}F_Y(y)=1.
\]

If `Y` has density `f_Y`, then:

\[
F_Y(y)=\int_{-\infty}^{y}f_Y(t)\,dt.
\]

If `Y` is discrete, the CDF is a step function and the jump at `y₀` equals `P(Y=y₀)`.

## 3. Discrete case: summing probabilities of preimages

Suppose `X` is a discrete random variable with probability mass function:

\[
p_X(x)=P(X=x).
\]

For `Y=g(X)`, the probability that `Y` takes the value `y` is the sum of the probabilities of all values `x` transformed into `y`:

\[
\boxed{
p_Y(y)=P(Y=y)
=\sum_{x:g(x)=y}p_X(x).
}
\]

The set `{x:g(x)=y}` is called the **preimage** of `y` under `g`. If only one `x` maps to `y`, the probability is kept at that value. If multiple values `x` map to `y`, all corresponding probabilities must be summed.

### Example: die roll and upper cap

Let `X` be the outcome of a fair die:

\[
P(X=x)=\frac16,\qquad x\in\{1,2,3,4,5,6\}.
\]

Set:

\[
Y=\min(X,4).
\]

We have:

- `Y=1` only when `X=1`, so `P(Y=1)=1/6`.
- `Y=2` only when `X=2`, so `P(Y=2)=1/6`.
- `Y=3` only when `X=3`, so `P(Y=3)=1/6`.
- `Y=4` when `X∈{4,5,6}`, so `P(Y=4)=3/6=1/2`.

| `y` | Values `x` producing `y` | `P(Y=y)` |
|---:|---|---:|
| 1 | `{1}` | `1/6` |
| 2 | `{2}` | `1/6` |
| 3 | `{3}` | `1/6` |
| 4 | `{4,5,6}` | `1/2` |

Check:

\[
\sum_y p_Y(y)=\frac16+\frac16+\frac16+\frac12=1.
\]

The upper cap merged three initial outcomes into one new outcome, so `Y` is no longer uniformly distributed.

## 4. Continuous case: using the CDF before finding the density

Suppose `X` has density `f_X`. For `Y=g(X)`, we still start from:

\[
F_Y(y)=P(g(X)\le y).
\]

If `g` is monotonic, the inequality `g(X)≤y` can be converted into a simple condition on `X`. If `g` is non-monotonic, the solution set may be a union of multiple intervals; in that case, one must compute the probability over all these intervals.

After finding `F_Y`, if this function is differentiable at the points under consideration, the density is obtained by differentiation:

\[
f_Y(y)=\frac{d}{dy}F_Y(y).
\]

The CDF is the safest method to start with because it does not require the transformation to be one-to-one or differentiable. The change-of-variables formula for densities in the following sections is a shortcut when sufficient conditions hold.

## 5. Change-of-variables formula when the function is monotonic

Suppose `X` is a continuous variable with density `f_X`, and `g` is differentiable and strictly monotonic on the support of `X`. Then `Y=g(X)` has an inverse function `x=g⁻¹(y)` on the corresponding range of values.

At points where the derivative of the inverse function exists, the density of `Y` is:

\[
\boxed{
f_Y(y)=f_X(g^{-1}(y))
\left|\frac{d}{dy}g^{-1}(y)\right|.
}
\]

The density equals 0 outside the range of `Y`. The absolute value ensures the density is non-negative, even when `g` is decreasing.

If `g'(x)\ne0` and using an expression in terms of `x`, the equivalent formula is:

\[
f_Y(g(x))=\frac{f_X(x)}{|g'(x)|}.
\]

### Increasing function case

If `g` is strictly increasing, set `x_y=g⁻¹(y)`. Then:

\[
F_Y(y)=P(X\le x_y)=F_X(x_y).
\]

Taking the derivative:

\[
f_Y(y)=f_X(x_y)\frac{dx_y}{dy}.
\]

Because `dx_y/dy>0`, the expression matches the general absolute-value formula.

### Decreasing function case

If `g` is strictly decreasing and `X` is continuous, we have:

\[
F_Y(y)=P(X\ge x_y)=1-F_X(x_y).
\]

Differentiating gives:

\[
f_Y(y)=-f_X(x_y)\frac{dx_y}{dy}.
\]

Because `dx_y/dy<0`, the density remains non-negative and equals:

\[
f_Y(y)=f_X(x_y)\left|\frac{dx_y}{dy}\right|.
\]

## 6. Example: affine transformation

Given:

\[
Y=aX+b,
\]

with `a≠0`. The inverse function is:

\[
x=\frac{y-b}{a},\qquad
\left|\frac{dx}{dy}\right|=\frac1{|a|}.
\]

Therefore:

\[
\boxed{
f_Y(y)=\frac1{|a|}
f_X\left(\frac{y-b}{a}\right).
}
\]

If `a=0`, then `Y=b` surely; the distribution of `Y` is a degenerate distribution at `b`, having no density in the usual sense.

### Example: standard normal transformation of a normal distribution

If:

\[
X\sim N(\mu,\sigma^2),
\]

and:

\[
Z=\frac{X-\mu}{\sigma},\qquad\sigma>0,
\]

then:

\[
Z\sim N(0,1).
\]

In general, if `Y=aX+b`, then:

\[
Y\sim N(a\mu+b,a^2\sigma^2).
\]

This is a transformation commonly used to standardize data, compare scores on the same scale, and compute probabilities using the standard normal distribution.

## 7. Example: squaring a random variable

Suppose `X` has density `f_X` and set:

\[
Y=X^2.
\]

The function `g(x)=x²` is not monotonic on the entire number line, so a single inverse branch cannot be used. For `y<0`, the probability `P(Y≤y)=0`. For `y≥0`:

\[
\begin{aligned}
F_Y(y)
&=P(X^2\le y)\\
&=P(-\sqrt y\le X\le\sqrt y)\\
&=F_X(\sqrt y)-F_X(-\sqrt y),
\end{aligned}
\]

in the case where `X` is continuous. Therefore:

\[
\boxed{
f_Y(y)=\frac{f_X(\sqrt y)+f_X(-\sqrt y)}{2\sqrt y},
\quad y>0.
}
\]

Two terms appear because both `x=√y` and `x=−√y` transform into the same value `y`.

### Concrete example: `X` uniform on `(-1,1)`

Given:

\[
f_X(x)=\begin{cases}
\frac12,&-1<x<1,\\
0,&\text{outside this interval}.
\end{cases}
\]

For `0≤y≤1`:

\[
\begin{aligned}
F_Y(y)
&=P(-\sqrt y\le X\le\sqrt y)\\
&=\frac12(2\sqrt y)=\sqrt y.
\end{aligned}
\]

Therefore:

\[
F_Y(y)=\begin{cases}
0,&y<0,\\
\sqrt y,&0\le y\le1,\\
1,&y>1,
\end{cases}
\]

and the density is:

\[
\boxed{
f_Y(y)=\begin{cases}
\frac1{2\sqrt y},&0<y<1,\\
0,&\text{outside the interval }(0,1).
\end{cases}}
\]

The density grows sharply as `y` approaches 0 yet remains integrable:

\[
\int_0^1\frac1{2\sqrt y}\,dy=1.
\]

The point `y=0` does not create a separate concentrated probability because `P(X=0)=0`.

## 8. Example: absolute value and folded distribution

Set:

\[
Y=|X|.
\]

For `y≥0`:

\[
F_Y(y)=P(-y\le X\le y).
\]

If `X` has a continuous density, then:

\[
\boxed{f_Y(y)=f_X(y)+f_X(-y),\quad y>0.}
\]

This is a **folded distribution**: probability from both the negative and positive sides is folded onto the same non-negative value.

If `X` has a normal distribution `N(0,σ²)`, `|X|` has a **half-normal** distribution. The density is:

\[
f_Y(y)=\begin{cases}
\sqrt{\frac{2}{\pi}}\frac1\sigma
\exp\left(-\frac{y^2}{2\sigma^2}\right),&y\ge0,\\
0,&y<0.
\end{cases}
\]

If `X` is not symmetric around 0, the formula adding the two densities is still used, but the result is not a half-normal distribution.

## 9. Example: reciprocal of an exponential variable

Let `X` have an exponential distribution with rate parameter `λ>0`:

\[
f_X(x)=\lambda e^{-\lambda x},\qquad x>0.
\]

Set:

\[
Y=\frac1X.
\]

The function `g(x)=1/x` is decreasing on `(0,∞)` and the inverse function is also `x=1/y`. Derivative:

\[
\left|\frac{dx}{dy}\right|=\frac1{y^2}.
\]

Therefore:

\[
\boxed{
f_Y(y)=\frac{\lambda}{y^2}
e^{-\lambda/y},\qquad y>0.
}
\]

The density equals 0 when `y≤0`. The result has a heavy right tail: values of `X` very close to 0 produce very large reciprocal values `Y`.

This example emphasizes that a nonlinear transformation can significantly change the shape of a distribution, even if the original variable has a simple distribution.

## 10. Non-monotonic functions: summing contributions from multiple solutions

If `g` is not monotonic but the domain of `X` can be partitioned into intervals on which `g` is monotonic, we apply the change-of-variables formula on each branch and then sum the contributions.

At a regular value `y`, suppose the equation:

\[
g(x)=y
\]

has distinct solutions `x₁,...,xₖ` in the support of `X`, and `g'(xᵢ)≠0`. Then:

\[
\boxed{
f_Y(y)=\sum_{i=1}^{k}
\frac{f_X(x_i)}{|g'(x_i)|}.
}
\]

Each solution is a source branch that can produce the same outcome `y`. We must sum the probability densities from all branches.

If the number of solutions varies with `y`, the number of terms in the sum also varies. At critical points where `g'(x)=0`, the formula may not apply directly; in that case, one should return to the CDF or take limits from neighboring intervals.

## 11. When a transformation creates probability concentrated at a point

A continuous variable `X` does not guarantee that every function `g(X)` is continuous. If a set with positive probability is mapped to the same value, `Y` can have a **point mass** (*atom*) at that value.

For example, let `X` be continuous and set:

\[
Y=\mathbf 1_{\{X>0\}}=
\begin{cases}
1,&X>0,\\
0,&X\le0.
\end{cases}
\]

Then `Y` only takes two values 0 and 1:

\[
P(Y=1)=P(X>0),
\]

\[
P(Y=0)=P(X\le0).
\]

If `X` has a distribution symmetric around 0 and no probability mass at 0, then:

\[
P(Y=0)=P(Y=1)=\frac12.
\]

Thus a function of a continuous variable can be a discrete variable. In this case, describing only with a continuous density will be incomplete; one must use the CDF or describe probabilities concentrated at points.

In general, if `P(g(X)=y₀)>0`, then `Y` has a probability mass at `y₀`, equal to:

\[
P(Y=y_0)=P(X\in g^{-1}(\{y_0\})).
\]

## 12. The distribution of a function depends only on the distribution of `X`

If two random variables `X₁` and `X₂` have the same distribution, and the same measurable function `g` is applied, then:

\[
g(X_1)\overset{d}=g(X_2),
\]

where `\overset{d}=` means equal in distribution.

This means the distribution of `Y=g(X)` depends only on the distribution of `X` and the function `g`, not on how we construct the original sample space.

However, if the joint distribution of `X` and `Y`, or of two functions `g(X)` and `h(X)`, is needed, then the dependence between the variables still matters. Knowing only the two marginal distributions separately is not enough to deduce the joint distribution.

## 13. Expectation of a function of a random variable

We can compute the expectation of `Y=g(X)` directly from the distribution of `X`, without necessarily finding the full distribution of `Y`. This is the formula often called the **law of the unconscious statistician** (*LOTUS*).

### Discrete case

If `X` is discrete:

\[
\boxed{E[g(X)]=\sum_x g(x)P(X=x),}
\]

provided the sum converges absolutely or the expectation exists in an appropriate sense.

### Continuous case

If `X` has density `f_X`:

\[
\boxed{E[g(X)]=\int_{-\infty}^{\infty}
g(x)f_X(x)\,dx,}
\]

when the expectation integral exists.

### Example: squaring a uniform variable

If `X∼Uniform(0,1)` and `Y=X²`, then:

\[
E[Y]=E[X^2]
=\int_0^1x^2\,dx=\frac13.
\]

We do not need to find the density of `Y` to compute this expectation.

## 14. Variance of a function of a random variable

Variance is computed from the first and second moments:

\[
\boxed{Var(g(X))=E[g(X)^2]-E[g(X)]^2.}
\]

If the expectations exist, we can use LOTUS twice:

\[
Var(g(X))=E[g(X)^2]-\bigl(E[g(X)]\bigr)^2.
\]

With `Y=X²` and `X∼Uniform(0,1)`:

\[
E[Y]=E[X^2]=\frac13,
\]

\[
E[Y^2]=E[X^4]=\int_0^1x^4\,dx=\frac15.
\]

Therefore:

\[
Var(Y)=\frac15-\left(\frac13\right)^2
=\boxed{\frac4{45}}.
\]

## 15. Quick rules for affine transformations

For `Y=aX+b`, expectation and variance transform as follows:

\[
E[Y]=aE[X]+b,
\]

\[
Var(Y)=a^2Var(X).
\]

The constant `b` shifts the entire distribution without changing the dispersion. The coefficient `a` scales the standard deviation by `|a|` and the variance by `a²`.

If `a<0`, the ordering of values is reversed; the density needs the absolute value in the change-of-variables formula. If `a=0`, the resulting variable is a constant and the variance equals 0.

For nonlinear functions, in general:

\[
E[g(X)]\ne g(E[X]).
\]

Example `X∼Uniform(0,1)`:

\[
E[X^2]=\frac13,
\qquad(E[X])^2=\left(\frac12\right)^2=\frac14.
\]

The two values are different. One must not pull a function outside the expectation unless a special property guarantees it.

## 16. Range and support of a distribution

If `X` only takes values in the set `S_X`, then `Y=g(X)` can only take values in the image of that set:

\[
S_Y\subseteq g(S_X)
=\{g(x):x\in S_X\}.
\]

For continuous variables, the *support* is usually understood as the set of points whose every neighborhood has positive probability. If `g` is continuous, the support of `Y` lies in the closure of the image of the support of `X`; boundary points and zero-probability regions need to be examined.

Examples:

- If `X∈[-1,1]`, then `X²∈[0,1]`.
- If `X>0`, then `1/X>0`.
- If `X` is an integer in `{1,...,6}` and `Y=min(X,4)`, then `Y∈{1,2,3,4}`.
- If `Y=|X|`, then `Y≥0`.

Checking the range before writing a CDF or density helps avoid assigning probability to values that cannot occur.

## 17. Simulating the distribution of a function of a random variable

If samples can be generated from `X`, we can generate samples of `Y=g(X)` by:

1. Independently generating samples `X₁,...,Xₙ` according to the distribution of `X`.
2. Computing `Yᵢ=g(Xᵢ)` for each sample.
3. Using the values `Yᵢ` to estimate the CDF, density, expectation, or quantiles of `Y`.

For example, to simulate the distribution of the square of a uniform variable on `(-1,1)`, generate `Xᵢ` uniformly in that interval and then store `Yᵢ=Xᵢ²`. The histogram of `Y` will concentrate more near 0, consistent with the density `1/(2√y)`.

Simulation does not replace a theoretical distribution proof, but is useful for checking intuition, evaluating models, and estimating quantities that are difficult to compute analytically.

## 18. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Simply replacing `x` with `g(x)` in the density | The density must also be rescaled by the derivative of the inverse function | Use the Jacobian factor `|d g⁻¹(y)/dy|` |
| Forgetting to sum multiple preimages | Multiple values `x` can produce the same `y` | Find all solutions `g(x)=y` and sum contributions |
| Using the one-to-one formula for a non-monotonic function | One output value can have multiple input branches | Split the domain into monotonic intervals or start from the CDF |
| Omitting the absolute value in the change-of-variables formula | The derivative of the inverse function can be negative | Use absolute value so the density is non-negative |
| Thinking a function of a continuous variable is always continuous | A function can collapse an entire region into a single point | Check `P(g(X)=y₀)` and probability masses |
| Ignoring the range of values | May assign density where the variable cannot take values | Determine the image of the support first |
| Confusing `E[g(X)]` with `g(E[X])` | Expectation does not commute arbitrarily with nonlinear functions | Use LOTUS or compute directly |
| Forgetting to square the coefficient in affine variance | Variance measures squared deviations | Use `Var(aX+b)=a²Var(X)` |
| Using point density to compute point probability | Continuous variables have `P(Y=y)=0` even when density may be positive | Compute probability by integrating over an interval |
| Thinking the density formula holds at all critical points | The derivative may be 0 or the formula may have a singularity | Use the CDF and examine separate intervals |

## 19. Procedure for finding the distribution of `Y=g(X)`

When encountering a transformation of a random variable, follow these steps:

1. **Identify the distribution of `X`:** discrete, continuous, or mixed; state the support clearly.
2. **Identify the function `g`:** find the domain, range, and intervals of monotonicity.
3. **Write the general CDF:**

   \[
   F_Y(y)=P(g(X)\le y).
   \]

4. **Find preimages:** solve the inequality `g(x)≤y` or the equation `g(x)=y`.
5. **Choose a method:** sum preimage probabilities if discrete; use the CDF or change-of-variables formula if continuous.
6. **Handle multiple branches:** sum the contributions of all solutions or source intervals.
7. **Check for point masses:** determine whether a set with positive probability is collapsed onto a single value.
8. **Determine the support:** eliminate output values that cannot occur.
9. **Verify the distribution:** the CDF is non-decreasing with correct limits; the sum of probabilities or integral of density equals 1.
10. **Compute moments if needed:** use LOTUS to find expectation and variance without necessarily constructing the entire distribution.

Before concluding, ask yourself:

- How many input values produce the same result?
- Is the function monotonic over the entire support?
- If changing variables, has the absolute value of the Jacobian been taken?
- Are there critical points or probability masses that need separate handling?
- Has the support of the result been determined correctly?
- Has the final distribution been normalized?

## 20. Key takeaways

- If `Y=g(X)`, then `F_Y(y)=P(g(X)≤y)` is the general formula for finding the derived distribution.
- For discrete `X`, `P(Y=y)=Σ_{x:g(x)=y}P(X=x)`; one must sum the probabilities of all preimages.
- For a differentiable monotonic transformation of a continuous variable, `f_Y(y)=f_X(g⁻¹(y))|d g⁻¹(y)/dy|` on the range of values.
- For non-monotonic functions, sum the contributions from all solutions `g(x)=y` at regular points.
- A transformation can concentrate probability into a mass at a point, so a function of a continuous variable is not guaranteed to remain continuous.
- The expectation of a function can be computed directly via `E[g(X)]` through a sum or integral with respect to the distribution of `X`.
- `Var(g(X))=E[g(X)²]−E[g(X)]²`; in general `E[g(X)]` does not equal `g(E[X])`.
- Always check the range of values, signs, Jacobian, critical points, and that the total probability equals 1.
