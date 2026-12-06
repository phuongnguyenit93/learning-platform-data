# Moment generating functions and bounding probabilities

When analyzing a random variable, we often want to know its expectation, variance, or the probability that a value exceeds a threshold. Computing directly from the probability mass function or density can be lengthy, especially when the random variable is the sum of many component variables. The **moment generating function** (MGF) packs information about the moments into a single function. It helps compute moments, identify the distribution of a sum of independent variables, and construct upper bounds for tail probabilities.

The MGF is defined as the expectation of the exponential function `e^(tX)`. When this function is finite in an open interval around 0, its derivatives at 0 give the moments of X. For a sum of independent variables, the MGF of the sum equals the product of the component MGFs. When we need to bound the probability that a sum exceeds a threshold, we combine the MGF with Markov's inequality to obtain the **Chernoff bound**.

This lesson belongs to the chapter **Expectation and Convergence** of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. These tools are used in the analysis of randomized algorithms, system reliability, load modeling, and bounding rare error probabilities. The focus is on understanding the existence condition of the MGF, deriving moments, and applying the exponential transformation with sound justification.

After this lesson, you will be able to:

- Define the MGF and determine the domain where the MGF is finite.
- Compute the MGF from a probability mass function or density.
- Find the expectation, higher-order moments, and variance by differentiating at 0.
- Use the MGF of linear transformations and sums of independent variables.
- Identify a distribution when its MGF exists around 0.
- Combine the MGF with Markov's inequality to bound tail probabilities.
- Optimize the parameter in the Chernoff bound for independent sums.
- Distinguish exact probabilities from probability bounds and state the assumptions of each result.

## 1. Moments of a random variable

Let X be a random variable. If the corresponding expectations exist, the k-th moment of X is:

\[
\boxed{\mu'_k=E[X^k].}
\]

The first few moments have familiar meanings:

- 0th moment: `E[X⁰]=1`.
- 1st moment: `E[X]`, which is the expectation.
- 2nd moment: `E[X²]`, used to compute the variance.
- 3rd, 4th, and higher moments: provide information about the shape and concentration of the distribution.

The variance is computed from the first two moments:

\[
\boxed{\operatorname{Var}(X)=E[X^2]-(E[X])^2.}
\]

Computing each moment using a sum or integral can be inconvenient. The MGF creates a single expression that we can differentiate to extract the moments.

## 2. Definition of the moment generating function

The **moment generating function** of X is defined as:

\[
\boxed{M_X(t)=E[e^{tX}]}
\]

at those real values t for which this expectation is finite.

The symbol `t` is a real parameter, not a random variable. The MGF may only be finite on a certain interval; one must not assume that it exists for all t.

### Discrete case

If X takes values `x₁,x₂,...` with corresponding probabilities `p₁,p₂,...`, then:

\[
\boxed{M_X(t)=\sum_i e^{tx_i}p_i.}
\]

The sum may be finite or infinite. For an infinite sum, one must check that the sum converges finitely at the t under consideration.

### Continuous case

If X has probability density `f_X(x)`, then:

\[
\boxed{M_X(t)=\int_{-\infty}^{\infty}e^{tx}f_X(x)\,dx,}
\]

provided the integral exists finitely.

### Value at 0

If the MGF is defined at t=0, we have:

\[
M_X(0)=E[e^0]=E[1]=1.
\]

This is a quick sanity check for the result of computing an MGF. If the resulting expression does not equal 1 at 0, there is usually an error in the calculation or in normalizing the distribution.

## 3. Why does the MGF generate moments?

Suppose the MGF of X is finite on an open interval containing 0. Then we can differentiate under the expectation sign in a neighborhood of 0:

\[
M'_X(t)=E[Xe^{tX}].
\]

At `t=0`:

\[
\boxed{M'_X(0)=E[X].}
\]

Taking the second derivative:

\[
M''_X(t)=E[X^2e^{tX}],
\]

and therefore:

\[
\boxed{M''_X(0)=E[X^2].}
\]

In general, for a non-negative integer k:

\[
\boxed{M_X^{(k)}(0)=E[X^k]}
\]

when the corresponding existence conditions are satisfied. Hence:

\[
\operatorname{Var}(X)=M''_X(0)-[M'_X(0)]^2.
\]

### Simple example

Given the MGF:

\[
M_X(t)=e^{3t+2t^2}.
\]

First derivative:

\[
M'_X(t)=(3+4t)e^{3t+2t^2}.
\]

Hence:

\[
E[X]=M'_X(0)=3.
\]

Second derivative:

\[
M''_X(t)=\left(4+(3+4t)^2\right)e^{3t+2t^2}.
\]

Therefore:

\[
E[X^2]=M''_X(0)=13,
\]

\[
\operatorname{Var}(X)=13-3^2=4.
\]

We have obtained the expectation and variance without needing to know the probability mass function or density of X directly.

## 4. Existence conditions and limitations of the MGF

The MGF does not always exist on the entire real line. The condition commonly used in theory is that the MGF is finite on an open interval containing 0. When this condition holds, all finite-order moments exist and the MGF uniquely determines the distribution.

### Bounded random variable

If `|X|≤c` for a finite constant c, then for every real t:

\[
0<e^{tX}\le e^{|t|c}.
\]

Therefore:

\[
M_X(t)=E[e^{tX}]\le e^{|t|c}<\infty.
\]

The MGF exists for all t. This is a favorable case often encountered when analyzing the number of successes in a finite number of trials.

### Example where the MGF exists only on an interval

If X has an exponential distribution with rate parameter `λ>0`, its density is:

\[
f_X(x)=\lambda e^{-\lambda x},\qquad x\ge0.
\]

We have:

\[
\begin{aligned}
M_X(t)
&=\int_0^\infty e^{tx}\lambda e^{-\lambda x}\,dx\\
&=\lambda\int_0^\infty e^{-(\lambda-t)x}\,dx\\
&=\frac{\lambda}{\lambda-t},\qquad t<\lambda.
\end{aligned}
\]

If `t≥λ`, the integral diverges, so the MGF is not finite. The domain of existence is `(-∞,λ)`; this interval contains 0.

### Distributions without an MGF around 0

The standard Cauchy distribution has density:

\[
f_X(x)=\frac1{\pi(1+x^2)}.
\]

Because the density decays at rate `1/x²`, the integral `E[e^{tX}]` diverges for every `t≠0` on at least one side of the real line: the positive side when `t>0`, and the negative side when `t<0`. Therefore the MGF does not exist on any open interval containing 0. This distribution also does not have a finite expectation.

When the MGF does not exist, we can still study the distribution using the cumulative distribution function, characteristic function, or other tools. The non-existence of the MGF does not mean the distribution is invalid.

## 5. Computing the MGF of some familiar distributions

### Bernoulli variable

Let X take 1 with probability p and 0 with probability `1−p`. Then:

\[
\begin{aligned}
M_X(t)
&=e^t p+e^0(1-p)\\
&=\boxed{1-p+pe^t}.
\end{aligned}
\]

Derivatives:

\[
M'_X(t)=pe^t\Rightarrow E[X]=p,
\]

\[
M''_X(t)=pe^t\Rightarrow E[X^2]=p.
\]

Since `X²=X` for a Bernoulli variable:

\[
\operatorname{Var}(X)=p-p^2=p(1-p).
\]

### Binomial distribution

Let `X∼Binomial(n,p)`, meaning X is the sum of n independent Bernoulli variables with the same parameter p. Using the MGF property for independent sums in a later section:

\[
\boxed{M_X(t)=(1-p+pe^t)^n.}
\]

From this we deduce:

\[
E[X]=np,\qquad \operatorname{Var}(X)=np(1-p).
\]

### Poisson distribution

Let `X∼Poisson(λ)`, with `λ>0` and:

\[
P(X=k)=e^{-\lambda}\frac{\lambda^k}{k!},
\qquad k=0,1,2,\ldots
\]

The MGF is:

\[
\begin{aligned}
M_X(t)
&=\sum_{k=0}^{\infty}e^{tk}e^{-\lambda}\frac{\lambda^k}{k!}\\
&=e^{-\lambda}\sum_{k=0}^{\infty}\frac{(\lambda e^t)^k}{k!}\\
&=e^{-\lambda}e^{\lambda e^t}\\
&=\boxed{e^{\lambda(e^t-1)}}.
\end{aligned}
\]

Hence:

\[
E[X]=\lambda,\qquad \operatorname{Var}(X)=\lambda.
\]

### Normal distribution

If `X∼N(μ,σ²)`, with `σ>0`, the MGF is:

\[
\boxed{M_X(t)=e^{\mu t+\frac12\sigma^2t^2}.}
\]

This MGF is finite for all real t. Differentiating at 0 gives:

\[
E[X]=\mu,\qquad \operatorname{Var}(X)=\sigma^2.
\]

| Distribution | MGF | Finite-t domain |
|---|---|---|
| Bernoulli(p) | `1−p+peᵗ` | All real t |
| Binomial(n,p) | `(1−p+peᵗ)ⁿ` | All real t |
| Poisson(λ) | `exp(λ(eᵗ−1))` | All real t |
| Normal `N(μ,σ²)` | `exp(μt+σ²t²/2)` | All real t |
| Exponential(λ) | `λ/(λ−t)` | `t<λ` |

## 6. MGF of a linear transformation

Let `Y=aX+b`, where a,b are constants. Then:

\[
\begin{aligned}
M_Y(t)
&=E[e^{t(aX+b)}]\\
&=e^{bt}E[e^{(at)X}]\\
&=\boxed{e^{bt}M_X(at)}.
\end{aligned}
\]

This formula allows deriving the MGF of a scaled and shifted variable without recomputing the sum or integral from scratch.

From this we also have:

\[
E[Y]=aE[X]+b,
\]

\[
\operatorname{Var}(Y)=a^2\operatorname{Var}(X).
\]

### Example

If `X∼N(0,1)` and `Y=2X+3`, then:

\[
\begin{aligned}
M_Y(t)
&=e^{3t}M_X(2t)\\
&=e^{3t}e^{(2t)^2/2}\\
&=e^{3t+2t^2}.
\end{aligned}
\]

This is the MGF of `N(3,4)`. Therefore `E[Y]=3` and `Var(Y)=4`.

## 7. MGF of a sum of independent random variables

Let X and Y be independent. Then:

\[
\begin{aligned}
M_{X+Y}(t)
&=E[e^{t(X+Y)}]\\
&=E[e^{tX}e^{tY}]\\
&=E[e^{tX}]E[e^{tY}]\\
&=M_X(t)M_Y(t).
\end{aligned}
\]

Therefore:

\[
\boxed{M_{X+Y}(t)=M_X(t)M_Y(t)}
\]

when X and Y are independent and the relevant expectations are finite.

In general, if `X₁,...,Xₙ` are independent:

\[
\boxed{M_{X_1+\cdots+X_n}(t)=\prod_{i=1}^{n}M_{X_i}(t).}
\]

This is one reason the MGF is useful in algorithms and systems: an aggregate quantity can be analyzed from independent components.

### Example: sum of Bernoulli variables

Let `X₁,...,Xₙ` be independent and identically distributed Bernoulli(p). Set:

\[
S_n=X_1+\cdots+X_n.
\]

Each variable has MGF `1−p+peᵗ`, so:

\[
M_{S_n}(t)=(1-p+pe^t)^n.
\]

This is the MGF of the binomial distribution `Binomial(n,p)`. Thus, the MGF helps recognize the distribution of the sum without enumerating every combination of successes and failures.

### If the variables are not independent

One must not automatically write the MGF of a sum as the product of the marginal MGFs. If X and Y are dependent, in general:

\[
M_{X+Y}(t)\ne M_X(t)M_Y(t).
\]

In that case, one needs the joint distribution or sufficient dependence structure to compute `E[e^{t(X+Y)}]`. Independence is a necessary assumption for the simple product rule.

## 8. The MGF helps identify distributions

If two random variables X and Y have finite MGFs on an open interval containing 0 and:

\[
M_X(t)=M_Y(t)
\]

on that interval, then X and Y have the same distribution.

This property is called the uniqueness theorem of the MGF. It turns comparing distributions into comparing two functions. However, the condition of existence around 0 is crucial; one cannot conclude equality merely from a few first moments being equal.

### Example: identifying a sum of normal variables

Let X and Y be independent, with:

\[
X\sim N(\mu_1,\sigma_1^2),\qquad
Y\sim N(\mu_2,\sigma_2^2).
\]

MGF of the sum:

\[
\begin{aligned}
M_{X+Y}(t)
&=e^{\mu_1t+\frac12\sigma_1^2t^2}
  e^{\mu_2t+\frac12\sigma_2^2t^2}\\
&=e^{(\mu_1+\mu_2)t+
\frac12(\sigma_1^2+\sigma_2^2)t^2}.
\end{aligned}
\]

This is the MGF of a normal distribution:

\[
\boxed{X+Y\sim N(\mu_1+\mu_2,\sigma_1^2+\sigma_2^2).}
\]

This conclusion relies on independence. If two normal variables have non-zero correlation, the variance of the sum also includes `2Cov(X,Y)` and the product MGF formula does not apply.

## 9. From MGF to tail probabilities: Markov's inequality

The MGF does not just generate moments. Since `e^{tX}` is always non-negative, we can apply Markov's inequality.

**Markov's inequality:** if Y is a non-negative random variable and `c>0`, then:

\[
\boxed{P(Y\ge c)\le\frac{E[Y]}c.}
\]

Choose `Y=e^{tX}` with `t>0` and `c=e^{ta}`. Because the exponential function is increasing, the event `X≥a` is equivalent to `e^{tX}≥e^{ta}`. Therefore:

\[
\begin{aligned}
P(X\ge a)
&=P(e^{tX}\ge e^{ta})\\
&\le\frac{E[e^{tX}]}{e^{ta}}\\
&=e^{-ta}M_X(t).
\end{aligned}
\]

Hence for all `t>0` where the MGF is finite:

\[
\boxed{P(X\ge a)\le e^{-ta}M_X(t).}
\]

Since the inequality holds for every positive t in the domain of existence, we can choose t to minimize the right-hand side:

\[
\boxed{P(X\ge a)\le
\inf_{t>0}e^{-ta}M_X(t).}
\]

This is the basic form of the Chernoff bound for the upper tail.

### Left-tail bound

If `t<0`, the function `e^{tx}` is decreasing in x. The event `X≤a` implies `e^{tX}≥e^{ta}`. Applying Markov:

\[
\boxed{P(X\le a)\le e^{-ta}M_X(t),\quad t<0.}
\]

We optimize the right-hand side over negative t where the MGF is finite to obtain the left-tail bound.

## 10. Chernoff bound for a sum of Bernoulli variables

Let `X₁,...,Xₙ` be independent Bernoulli(p) and `Sₙ=ΣXᵢ`. We know:

\[
M_{S_n}(t)=(1-p+pe^t)^n.
\]

For `a>np`, Markov's inequality gives:

\[
P(S_n\ge a)
\le e^{-ta}(1-p+pe^t)^n
\]

for all `t>0`. Choose t to minimize the right-hand side. Differentiating the logarithm:

\[
-a+n\frac{pe^t}{1-p+pe^t}=0.
\]

If we set `a=nq` with `p<q<1`, the optimal solution is:

\[
e^t=\frac{q(1-p)}{p(1-q)},
\]

and this solution is positive since `q>p`. Substituting into the bound expression yields:

\[
\boxed{
P(S_n\ge nq)\le
\exp\left[-nD(q\Vert p)\right],
}
\]

where:

\[
D(q\Vert p)=q\ln\frac qp+(1-q)\ln\frac{1-q}{1-p}
\]

is the binary relative entropy, with `0<p<1` and `p<q<1`.

### Example: at least 60 successes in 100 trials

Suppose there are 100 independent trials, each succeeding with probability `p=0,5`. Let S be the number of successes. We need to bound:

\[
P(S\ge60).
\]

Here `n=100`, `q=0,6`. Chernoff bound:

\[
P(S\ge60)\le e^{-100D(0,6\Vert0,5)}.
\]

We compute:

\[
D(0,6\Vert0,5)
=0,6\ln(1,2)+0,4\ln(0,8)
\approx0,02014.
\]

Therefore:

\[
\boxed{P(S\ge60)\lesssim0,134.}
\]

This is an upper bound, not the exact probability. The exact probability can be computed by summing the binomial probabilities from k=60 to 100; the Chernoff bound is often useful when that sum is hard to compute or when a simple guarantee is needed.

## 11. Example of a tail probability bound using the MGF of the normal distribution

Let `X∼N(μ,σ²)`. The MGF is:

\[
M_X(t)=e^{\mu t+\frac12\sigma^2t^2}.
\]

For `a>μ`, using the right-tail bound:

\[
P(X\ge a)\le
\inf_{t>0}\exp\left(-ta+\mu t+
\frac12\sigma^2t^2\right).
\]

Differentiating the exponent with respect to t:

\[
-(a-\mu)+\sigma^2t=0
\quad\Rightarrow\quad
t^*=\frac{a-\mu}{\sigma^2}.
\]

Substituting t* into the bound:

\[
\boxed{
P(X\ge a)\le
\exp\left(-\frac{(a-\mu)^2}{2\sigma^2}\right).
}
\]

This bound does not require integrating the normal density function. It may not be as sharp as the exact tail probability, but it generalizes easily to sums of independent variables.

## 12. Example of the Chernoff bound for the Poisson distribution

Let `X∼Poisson(λ)`, MGF:

\[
M_X(t)=e^{\lambda(e^t-1)}.
\]

For `a>λ`, we have:

\[
P(X\ge a)\le
\inf_{t>0}\exp\left(-ta+\lambda(e^t-1)\right).
\]

Differentiating the exponent:

\[
-a+\lambda e^t=0
\quad\Rightarrow\quad
t^*=\ln\frac a\lambda>0.
\]

Substituting back:

\[
\boxed{
P(X\ge a)\le
\exp\left(-a\ln\frac a\lambda+a-\lambda\right).
}
\]

If a is not an integer, the event `X≥a` is equivalent to `X≥ceil(a)`; when applying the counting formula, one can choose an integer threshold for direct interpretation.

## 13. Is the MGF used to compute exact probabilities or only to create bounds?

The MGF has two roles that must be distinguished.

**First role: determining distributions and moments.** If the full MGF is known and exists in an open interval around 0, we can uniquely identify the distribution. Once the distribution is known, we can use the PMF or CDF to compute exact probabilities. Derivatives of the MGF give the expectation, variance, and higher-order moments.

**Second role: bounding tail probabilities.** When we do not need or cannot compute the exact probability `P(X≥a)`, we use:

\[
P(X\ge a)\le e^{-ta}M_X(t),\quad t>0,
\]

and then optimize over t. The result is a guaranteed upper bound, not the true probability value.

The MGF is not a direct formula to obtain `P(X=a)` by plugging a into the MGF. Plugging t into the MGF gives the expectation `E[e^{tX}]`, not the probability at a value. To compute a specific probability, one needs to identify the distribution, use the CDF/PMF, or use an appropriate distribution-inference method.

## 14. Workflow for using the MGF in a problem

When encountering a random variable or a sum of variables, proceed as follows:

1. **Identify the variable and assumptions:** is the variable discrete or continuous, are the components independent, and which parameters are known.
2. **Write the definition:** `M_X(t)=E[e^(tX)]`.
3. **Compute the MGF:** use a PMF sum or PDF integral; clearly state the domain of t where the expression is finite.
4. **Check at 0:** verify `M_X(0)=1`.
5. **If moments are needed:** differentiate and substitute `t=0`; use `Var(X)=M''(0)−(M'(0))²`.
6. **If the variable is transformed:** use `M_(aX+b)(t)=e^(bt)M_X(at)`.
7. **If it is an independent sum:** multiply the component MGFs; if dependent, the joint distribution is needed.
8. **If identifying the distribution is needed:** compare with known standard MGFs and check the existence condition around 0.
9. **If tail bounds are needed:** choose positive t for the right tail or negative t for the left tail, apply Markov, and optimize the bound.
10. **Interpret the results:** distinguish moments, identified distributions, exact probabilities, and upper bounds.

| Goal | Tool from the MGF |
|---|---|
| Compute expectation | `M'_X(0)` |
| Compute k-th moment | `M_X^(k)(0)` |
| Compute variance | `M''_X(0)−(M'_X(0))²` |
| Transformation `aX+b` | `e^(bt)M_X(at)` |
| Sum of independent variables | Product of MGFs |
| Identify distribution | Uniqueness theorem of the MGF |
| Bound `P(X≥a)` | `inf_(t>0) e^(−ta)M_X(t)` |
| Bound `P(X≤a)` | `inf_(t<0) e^(−ta)M_X(t)` |

## 15. Common mistakes

- **Assuming the MGF exists for all t:** the MGF may only be finite on an interval; one must find the domain of existence.
- **Confusing the MGF with a distribution function:** the MGF does not directly return `P(X≤x)` or `P(X=x)`.
- **Forgetting to check `M_X(0)=1`:** this is a basic sanity-check condition.
- **Using the wrong derivative order:** `M'(0)` gives the expectation, `M''(0)` gives the second moment, not the variance directly.
- **Forgetting to square the expectation when computing variance:** `Var(X)=M''(0)−[M'(0)]²`.
- **Multiplying MGFs of two dependent variables:** the product rule requires independence.
- **Using the Chernoff bound with the wrong parameter sign:** right tail uses `t>0`, left tail uses `t<0`.
- **Not checking that the MGF is finite at the chosen t:** the inequality can only be used when `E[e^(tX)]` is finite.
- **Treating bounds as exact probabilities:** Markov/Chernoff produce upper bounds; bounds can be loose.
- **Optimizing outside the valid domain:** the optimal t must belong to the domain where the MGF is finite and have the required sign.
- **Using a few moments to conclude two distributions are identical:** equality of the first few moments is not enough; the uniqueness theorem uses the entire MGF in an interval around 0.
- **Forgetting the threshold condition in examples:** a positive solution t for the right tail typically requires a threshold greater than the expectation; if the threshold does not exceed the expectation, the exponential Markov bound may not be useful.

## 16. Self-check exercises

**Exercise 1 – Definition.** State the definition of the MGF and explain why `M_X(0)=1`.

**Exercise 2 – Bernoulli.** For `X∼Bernoulli(p)`, compute the MGF, its derivatives at 0, the expectation, and the variance.

**Exercise 3 – Poisson.** From the PMF of the Poisson(λ) distribution, derive `M_X(t)=exp(λ(e^t−1))`; use derivatives to find the expectation and variance.

**Exercise 4 – Linear transformation.** Given the MGF of X is `M_X(t)=exp(2t+3t²)`. If `Y=−2X+5`, write the MGF of Y and compute its expectation and variance.

**Exercise 5 – Independent sum.** Let X and Y be independent, identically distributed Bernoulli(p). Compute the MGF of `S=X+Y`, identify its distribution, and find its expectation and variance.

**Exercise 6 – Domain of existence.** For `X∼Exponential(λ)`, compute the MGF and state the domain of t where the MGF is finite.

**Exercise 7 – Exponential Markov.** From Markov's inequality, prove `P(X≥a)≤e^(−ta)M_X(t)` for `t>0`.

**Exercise 8 – Normal bound.** Let `X∼N(0,4)`. Use the MGF to find the Chernoff bound for `P(X≥4)`.

**Exercise 9 – Bernoulli sum.** There are 50 independent Bernoulli trials with success probability 0,4. Write the MGF of the sum and set up the Chernoff bound for the probability of having at least 25 successes. No decimal calculation is needed, but you must specify the domain of t and the equation to find the optimal t.

**Comprehensive exercise:** A system receives n independent requests. Each request produces a Bernoulli(q) error indicator variable. Let S be the total number of errors. (a) Write the MGF of S; (b) find the expectation and variance; (c) use exponential Markov to set up a bound for the probability `S≥a` with `a>nq`; (d) find the optimal t when `a=n r` and `q<r<1`; (e) explain why the result is an upper bound rather than an exact probability; (f) state what changes if the errors are dependent due to being affected by a common incident.

The MGF encodes moments via derivatives at 0 and turns addition of independent variables into function multiplication. When bounding tail probabilities is needed, we transform the event into a threshold on `e^(tX)`, apply Markov, and then choose t to minimize the bound. Always check the domain of existence, independence, and the sign of t, and clearly state whether the result is a moment, an identified distribution, or a probability bound.