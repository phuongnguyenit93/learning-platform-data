# Expectation in discrete and continuous cases

The expectation of a random variable is the weighted average of the values that the variable can take, where the weights are the corresponding probabilities. For a discrete random variable, we compute it by summing the values multiplied by their probabilities; for a continuous random variable with a density, we compute it by integrating the value multiplied by the density. Expectation describes the center of balance of a distribution in the sense of an average, though it is not necessarily a value that the random variable can take.

Expectation is used to describe average running time, average number of requests, expected number of errors, system load, and many quantities in computer science. This lesson belongs to the **Expectation and Convergence** chapter of the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, where probabilistic models support the analysis of discrete structures and system behavior. We will build the formulas for discrete and continuous cases, clarify existence conditions, and then apply key properties to examples.

## 1. Meaning of expectation

The notation for the expectation of a random variable `X` is:

\[
\mathbb E[X]\quad\text{or}\quad E[X].
\]

If `X` only takes a finite number of values `x₁,...,xₙ` with corresponding probabilities `p₁,...,pₙ`, the expectation is:

\[
\boxed{E[X]=\sum_{i=1}^{n}x_ip_i.}
\]

The probabilities satisfy:

\[
p_i\ge0,\qquad \sum_{i=1}^{n}p_i=1.
\]

Therefore, expectation is a weighted average: values with larger probabilities contribute more to the result.

### Intuitive example

A game pays 0 points with probability `1/2` and 10 points with probability `1/2`. The expected score is:

\[
E[X]=0\cdot\frac12+10\cdot\frac12=5.
\]

No play receives exactly 5 points, yet 5 is still the theoretical average of the outcome over many independent plays under the same model. Expectation is not always a value that can appear in a single trial.

## 2. Expectation of a discrete random variable

A random variable `X` is **discrete** if the set of values it can take is finite or countable. The probability mass function (PMF) is defined as:

\[
p_X(x)=P(X=x).
\]

For every value `x`:

\[
p_X(x)\ge0,\qquad \sum_xp_X(x)=1.
\]

If the sum converges absolutely, the expectation is:

\[
\boxed{E[X]=\sum_x xp_X(x).}
\]

If the range is `{x₁,x₂,...}`, we also write:

\[
E[X]=\sum_{i}x_iP(X=x_i).
\]

For a random variable that only takes non-negative integer values:

\[
E[X]=\sum_{k=0}^{\infty}kP(X=k),
\]

when the sum is finite-valued.

### Example: rolling a fair die

Let `X` be the number of dots appearing when rolling a fair die. We have:

\[
P(X=k)=\frac16,\qquad k=1,2,3,4,5,6.
\]

Expectation:

\[
\begin{aligned}
E[X]
&=1\cdot\frac16+2\cdot\frac16+\cdots+6\cdot\frac16\\
&=\frac{1+2+3+4+5+6}{6}\\
&=\boxed{3.5}.
\end{aligned}
\]

The value 3.5 cannot appear on a face of the die, but it is the long-run average of the number of dots in this model.

## 3. Distribution table and how to compute expectation

When a discrete random variable is given by a table, we multiply each value by its probability and then sum them.

Example:

| Value `x` | 0 | 1 | 2 | 5 |
|---:|---:|---:|---:|---:|
| `P(X=x)` | 0.1 | 0.4 | 0.3 | 0.2 |
| `x·P(X=x)` | 0 | 0.4 | 0.6 | 1.0 |

We have:

\[
E[X]=0+0.4+0.6+1.0=2.
\]

Before computing, check the sum of probabilities:

\[
0.1+0.4+0.3+0.2=1.
\]

If the sum of probabilities differs from 1, the table may be missing values or the data is not yet a valid probability distribution.

## 4. Existence condition for discrete expectation

For a discrete variable that can take both negative and positive values, the standard condition for a finite expectation to exist is:

\[
\boxed{E[|X|]=\sum_x|x|p_X(x)<\infty.}
\]

When the sum of absolute values is finite, we can add the terms in an appropriate order without changing the result.

If `X≥0`, the sum:

\[
\sum_xxp_X(x)
\]

is always well-defined in `[0,+∞]`. The result can be a finite number or `+∞`.

For a variable with both positive and negative parts, if the sum of the positive part and the sum of the magnitude of the negative part are both infinite, the expression has the form `+∞-∞` and the expectation is undefined. One must not arbitrarily group or reorder the terms to produce a value.

### Example of an infinite sum where the expectation is still finite

Let `P(X=n)=2^{-n}` for `n=1,2,...`. Since:

\[
\sum_{n=1}^{\infty}2^{-n}=1,
\]

this is a valid probability distribution. The expectation is:

\[
E[X]=\sum_{n=1}^{\infty}\frac{n}{2^n}=2.
\]

The range is infinite, yet the expectation is still finite because the sum converges.

## 5. Expectation of a continuous random variable

A random variable `X` is continuous if its distribution can be described by a probability density `f_X(x)` in the sense that:

\[
P(a\le X\le b)=\int_a^bf_X(x)\,dx.
\]

The density satisfies:

\[
f_X(x)\ge0,\qquad
\int_{-\infty}^{\infty}f_X(x)\,dx=1.
\]

The expectation of `X`, if the integral exists finitely, is:

\[
\boxed{E[X]=\int_{-\infty}^{\infty}xf_X(x)\,dx.}
\]

If the range lies only within `[a,b]`, we can write:

\[
E[X]=\int_a^bxf_X(x)\,dx.
\]

The integral plays a role analogous to the sum in the discrete case. Instead of summing individual values, we continuously sum the contributions `x f_X(x)` over the entire domain.

### A single point has probability 0

For a continuous random variable:

\[
P(X=x)=0
\]

for every single value `x`. Probability is assigned to intervals, not to a single point. The density `f_X(x)` is not the probability at point `x`; it describes the probability density around that point.

## 6. Existence condition for continuous expectation

For a finite expectation to be stably well-defined, we require:

\[
\boxed{E[|X|]
=\int_{-\infty}^{\infty}|x|f_X(x)\,dx<\infty.}
\]

If `X≥0`, the integral:

\[
\int_0^{\infty}xf_X(x)\,dx
\]

can be finite or equal to `+∞`.

If `X` takes both negative and positive values, absolute integrability must be checked. Having both the positive part and the negative part yield infinite integrals creates the indeterminate form `+∞-∞`.

### Example: uniform density on an interval

Let `X~Uniform(a,b)` with `a<b`. Density:

\[
f_X(x)=\begin{cases}
\frac1{b-a},&a\le x\le b,\\
0,&\text{otherwise}.
\end{cases}
\]

Expectation:

\[
\begin{aligned}
E[X]
&=\int_a^b x\frac1{b-a}\,dx\\
&=\frac1{b-a}\left[\frac{x^2}{2}\right]_a^b\\
&=\frac{b^2-a^2}{2(b-a)}\\
&=\boxed{\frac{a+b}{2}}.
\end{aligned}
\]

The expectation lies at the midpoint of the interval, because the density is uniform and symmetric around the midpoint.

## 7. Example: uniform distribution on [0,1]

If `X~Uniform(0,1)`, the density is:

\[
f_X(x)=\begin{cases}
1,&0\le x\le1,\\
0,&\text{otherwise}.
\end{cases}
\]

Expectation:

\[
E[X]=\int_0^1x\,dx
=\left[\frac{x^2}{2}\right]_0^1
=\boxed{\frac12}.
\]

The probability of an individual point is 0, yet the expectation is 1/2. This again is an example showing that expectation is not a single outcome of a trial.

## 8. Example: exponential distribution

A random variable `X` has an exponential distribution with rate parameter `λ>0`, denoted `X~Exp(λ)`, if it has density:

\[
f_X(x)=\begin{cases}
\lambda e^{-\lambda x},&x\ge0,\\
0,&x<0.
\end{cases}
\]

Expectation:

\[
E[X]=\int_0^{\infty}x\lambda e^{-\lambda x}\,dx.
\]

Using integration by parts, set `u=x`, `dv=λe^{-λx}dx`; then `du=dx`, `v=-e^{-λx}`:

\[
\begin{aligned}
E[X]
&=\left[-xe^{-\lambda x}\right]_0^{\infty}
+\int_0^{\infty}e^{-\lambda x}\,dx\\
&=0+\left[-\frac1\lambda e^{-\lambda x}\right]_0^{\infty}\\
&=\boxed{\frac1\lambda}.
\end{aligned}
\]

If `X` is the waiting time between Poisson events with an average rate of `λ` events per unit time, the expected waiting time is `1/λ`.

## 9. Example: normal distribution

If `X~N(μ,σ²)` with `σ>0`, the density is:

\[
f_X(x)=\frac1{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(x-\mu)^2}{2\sigma^2}\right).
\]

The normal distribution is symmetric around `μ`, so the expectation equals:

\[
\boxed{E[X]=\mu.}
\]

This can be proved using the change of variable `z=(x-μ)/σ`. The deviation part around `μ` has integral equal to 0 because the standard normal density function is symmetric around 0:

\[
E[X]
=\mu+\sigma\int_{-\infty}^{\infty}z\phi(z)\,dz
=\mu.
\]

Here `φ(z)` is the standard normal density. The second integral equals 0 because the integrand is an odd function over a symmetric domain.

## 10. Comparison of discrete and continuous formulas

| Item | Discrete | Continuous with density |
|---|---|---|
| Distribution | `p_X(x)=P(X=x)` | `f_X(x)` |
| Normalization | `Σₓ p_X(x)=1` | `∫ f_X(x)dx=1` |
| Expectation | `Σₓ x p_X(x)` | `∫ x f_X(x)dx` |
| Absolute value | `Σₓ |x|p_X(x)` | `∫ |x|f_X(x)dx` |
| Probability at a point | Can be positive | Equals 0 |
| Contribution to expectation | `x·p_X(x)` | `x·f_X(x)dx` |

Both formulas share the same idea: multiply each value by its probability weight and accumulate over the entire domain. The difference lies in how probability is distributed: probability masses at points for discrete variables, and density over a domain for continuous variables.

## 11. Expectation formula for a function of a random variable

If `Y=g(X)`, we can compute the expectation directly from the distribution of `X`, without needing to find the distribution of `Y` separately. This is commonly called **LOTUS** (*Law of the Unconscious Statistician*).

### Discrete case

\[
\boxed{E[g(X)]=\sum_xg(x)p_X(x),}
\]

if the sum is well-defined.

### Continuous case

\[
\boxed{E[g(X)]=\int_{-\infty}^{\infty}g(x)f_X(x)\,dx,}
\]

if the integral is well-defined.

### Example computing E[X²]

For `X~Uniform(0,1)`:

\[
E[X^2]=\int_0^1x^2\,dx
=\left[\frac{x^3}{3}\right]_0^1
=\frac13.
\]

There is no need to find the density of the new variable `Y=X²`.

### Discrete example

If `X` takes `0,1,2` with probabilities `0.2,0.5,0.3` respectively, then:

\[
E[X^2]=0^2(0.2)+1^2(0.5)+2^2(0.3)=1.7.
\]

## 12. Expectation of an indicator variable

For an event `A`, the indicator variable of A is defined as:

\[
\mathbf1_A=\begin{cases}
1,&\text{if A occurs},\\
0,&\text{if A does not occur}.
\end{cases}
\]

Expectation of the indicator variable:

\[
\boxed{E[\mathbf1_A]=P(A).}
\]

Indeed, the indicator variable only takes 1 with probability `P(A)` and 0 with probability `1-P(A)`, so:

\[
E[\mathbf1_A]=1\cdot P(A)+0\cdot(1-P(A))=P(A).
\]

This is a powerful tool for counting expectations. If `X` counts the number of events across `n` positions and can be written:

\[
X=\mathbf1_{A_1}+\cdots+\mathbf1_{A_n},
\]

then:

\[
E[X]=\sum_{i=1}^{n}P(A_i).
\]

It is not necessary to assume that the events are independent. We only use linearity of expectation.

## 13. Linearity of expectation

For random variables with finite expectations and constants `a,b`:

\[
\boxed{E[aX+b]=aE[X]+b.}
\]

In general, for `X₁,...,Xₙ` with finite expectations:

\[
\boxed{E\left[\sum_{i=1}^{n}a_iX_i\right]
=\sum_{i=1}^{n}a_iE[X_i].}
\]

This property **does not require the random variables to be independent**.

### Proof in the discrete case

For two variables `X,Y` with a joint distribution:

\[
\begin{aligned}
E[X+Y]
&=\sum_{x,y}(x+y)P(X=x,Y=y)\\
&=\sum_{x,y}xP(X=x,Y=y)
+\sum_{x,y}yP(X=x,Y=y)\\
&=E[X]+E[Y].
\end{aligned}
\]

The transformation uses only the distributivity of summation; it does not use the independence assumption. A similar argument applies to integrals in the continuous case when the relevant expectations exist.

### Example: number of errors across multiple services

Let `Xᵢ` be the number of errors of the `i`-th service in a time interval, and the total number of errors is:

\[
T=X_1+X_2+\cdots+X_n.
\]

If each service has expected errors `2, 1.5, 0.5` respectively, then:

\[
E[T]=2+1.5+0.5=4.
\]

The result holds even if the numbers of errors between services are dependent on each other.

## 14. Expectation of Bernoulli and binomial distributions

### Bernoulli

A Bernoulli random variable `X~Bernoulli(p)` takes:

\[
P(X=1)=p,\qquad P(X=0)=1-p.
\]

Therefore:

\[
\boxed{E[X]=1\cdot p+0\cdot(1-p)=p.}
\]

An indicator variable is a Bernoulli case.

### Binomial

If `X~Binomial(n,p)`, `X` can be viewed as the sum of `n` Bernoulli indicator variables:

\[
X=I_1+\cdots+I_n,
\qquad E[I_i]=p.
\]

By linearity:

\[
\boxed{E[X]=np.}
\]

This argument does not require expanding the entire binomial probability mass function. In the standard binomial model, trials are independent with the same success probability `p`, but to compute the expectation of the sum, linearity suffices if each indicator variable has expectation `p`.

## 15. Expectation of the geometric distribution

Suppose `X` is the number of trials until the first success, where each trial is independent with success probability `p`, `0<p≤1`. Then:

\[
P(X=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
\]

The expectation is:

\[
E[X]=\sum_{k=1}^{\infty}k(1-p)^{k-1}p.
\]

Set `q=1-p`. Using the geometric series and differentiation:

\[
\sum_{k=1}^{\infty}kq^{k-1}
=\frac1{(1-q)^2},\qquad |q|<1.
\]

Since `1-q=p`, we have:

\[
\boxed{E[X]=p\cdot\frac1{p^2}=\frac1p.}
\]

For example, if each request has probability `0.2` of being processed successfully independently, the average number of attempts until the first success is `1/0.2=5`.

## 16. Tail formula for non-negative random variables

For a non-negative integer-valued random variable `X`:

\[
\boxed{E[X]=\sum_{k=1}^{\infty}P(X\ge k).}
\]

Idea: if `X=m`, then exactly `m` indicator variables `1_{X≥k}` equal 1, for `k=1,...,m`. Therefore:

\[
X=\sum_{k=1}^{\infty}\mathbf1_{\{X\ge k\}},
\]

and taking expectation gives the formula above. With non-negative terms, one can interchange the order of summation by the monotone convergence theorem/Tonelli's theorem.

For a non-negative real-valued random variable:

\[
\boxed{E[X]=\int_0^{\infty}P(X>t)\,dt.}
\]

These two tail formulas are useful when the survival probability `P(X≥k)` or `P(X>t)` is easier to compute than the mass function or density.

### Example: geometric distribution via the tail formula

With `X` being the number of trials until the first success:

\[
P(X\ge k)=(1-p)^{k-1}.
\]

Therefore:

\[
E[X]=\sum_{k=1}^{\infty}(1-p)^{k-1}
=\frac1p.
\]

The result matches the direct calculation in the previous section.

## 17. Expectation of a mixture of discrete and continuous distributions

Not every random variable is purely discrete or purely continuous. A variable can have probability mass at some points and simultaneously have a continuous part.

For example, a system has probability `0.1` of being completely shut down with processing time equal to 0; if not shut down, the processing time has a continuous distribution. Then the distribution has a point mass at 0 and a density part on the positive domain.

If a distribution consists of point masses at `x_i` with probabilities `p_i` and a part with density `f_c(x)`, the expectation (when finite) is:

\[
\boxed{E[X]=\sum_i x_ip_i+\int_{-\infty}^{\infty}xf_c(x)\,dx.}
\]

Here, the sum of the point masses plus the integral of the density must equal 1. If the distribution also has a singular component that has no density with respect to length, one must use the general definition with respect to the probability distribution rather than only this simple mixture formula.

The unified general definition for all types of random variables is the integral of the identity function `x` with respect to the distribution of `X`:

\[
E[X]=\int_{\mathbb R}x\,dF_X(x),
\]

under appropriate integrability conditions. The sum and integral formulas in previous sections are specific cases of this expression.

## 18. Expectation can differ from median and mode

Expectation, median, and mode describe different aspects of a distribution.

- **Expectation:** weighted average by probability.
- **Median:** a value such that the probability on each side does not exceed one half according to the appropriate definition of median.
- **Mode:** the value or region with the largest probability mass (discrete) or where the density reaches its maximum (continuous, when mode is defined).

For a symmetric distribution with finite expectation, the expectation usually lies at the center of symmetry; however, for a skewed or heavy-tailed distribution, the expectation can be pulled toward the tail.

For example, a discrete variable taking 0 with probability 0.99 and 100 with probability 0.01 has:

\[
E[X]=0(0.99)+100(0.01)=1.
\]

The mode is 0, while the expectation is 1. Expectation also reflects rare outcomes with large values.

## 19. Expectation in algorithm analysis

In randomized algorithm analysis, running time `T` or number of comparisons can be a random variable. Expectation gives the average cost under the distribution model of inputs or the algorithm's random choices.

For example, if running time `T` has the distribution table:

| Time (ms) | 1 | 2 | 5 | 10 |
|---:|---:|---:|---:|---:|
| Probability | 0.2 | 0.4 | 0.3 | 0.1 |

then:

\[
E[T]=1(0.2)+2(0.4)+5(0.3)+10(0.1)=3.5\text{ ms}.
\]

Expectation is useful, but it does not describe all of performance. Two algorithms with the same expected running time can still differ in variance, probability of exceeding a time threshold, or worst-case behavior. When evaluating a system, one should also inspect the distribution, quantiles, and tail probabilities if they matter.

## 20. Python code for computing expectation

### Discrete distribution

```python
def discrete_expectation(distribution):
    """distribution maps values to probabilities."""
    total_probability = sum(distribution.values())
    if abs(total_probability - 1.0) > 1e-12:
        raise ValueError("Probabilities must sum to 1")
    return sum(x * p for x, p in distribution.items())

die = {1: 1/6, 2: 1/6, 3: 1/6,
       4: 1/6, 5: 1/6, 6: 1/6}
print(discrete_expectation(die))  # 3.5
```

The function above assumes the distribution has finitely many values and valid probabilities. For distributions with infinitely many values, one must compute the sum using an appropriate method and check convergence.

### Continuous distribution

With a known density, numerical integration can be used:

```python
import math
from scipy.integrate import quad

def exponential_pdf(x, rate):
    return rate * math.exp(-rate * x) if x >= 0 else 0.0

rate = 2.0
mean, estimated_error = quad(
    lambda x: x * exponential_pdf(x, rate),
    0,
    float("inf")
)
print(mean)  # approximately 0.5
```

The snippet requires `math` and `scipy.integrate.quad` to be installed beforehand. Numerical integration returns an approximate value along with an error estimate; for distributions with analytical formulas, exact results should be used to verify.

## 21. Common mistakes

**Confusing expectation with the most likely value.** Expectation is a weighted average; it may not belong to the range or may differ from the mode.

**Forgetting to multiply by probabilities.** For discrete variables, do not take a simple arithmetic mean unless all values have equal probability.

**Treating density as probability at a point.** For continuous variables, the probability of a single point is 0; density must be integrated over an interval.

**Forgetting to check the total probability.** A PMF must sum to 1; a PDF must integrate to 1 over the entire axis.

**Assuming every random variable has a finite expectation.** A distribution may have infinite expectation or undefined expectation; `E[|X|]` must be checked when there are both negative and positive values.

**Splitting `E[X+Y]` into `E[X]+E[Y]` and thinking independence is required.** Linearity does not require independence, provided the relevant expectations exist under appropriate conditions.

**Using `E[g(X)]=g(E[X])` arbitrarily.** In general this formula is false. For example, `E[X²]` does not necessarily equal `(E[X])²`.

**Forgetting the probability mass part of a mixed distribution.** If a variable has positive probability at individual points, integrating the density alone is not enough.

**Equating expectation with guaranteed performance.** Expected running time is not a time bound for every run; one also needs to look at the tail of the distribution and the worst case.

## 22. Procedure for computing expectation

1. **Identify the type of distribution:** discrete, continuous, or mixed.
2. **Write the PMF or PDF:** determine the range and the probabilities/densities.
3. **Check normalization:** the sum of probabilities or the integral of the density must equal 1.
4. **Check existence:** for signed variables, check `E[|X|]<∞`; for non-negative variables, note the possibility that the expectation equals `+∞`.
5. **Choose the formula:** use summation for discrete, integration for continuous, or the general/mixture formula.
6. **Look for simplifications:** use LOTUS, indicator variables, linearity, or the tail formula when appropriate.
7. **Compute and check:** the result must have the right units and lie within a reasonable range if the domain is bounded.
8. **Interpret:** state clearly that this is the average under the probability model, not necessarily the outcome of a single trial.

## 23. Self-check

1. A random variable `X` takes 0 and 10 with probability `1/2` each. Compute `E[X]`.
2. What is the expectation of a fair die?
3. Given the table `P(X=0)=0.2`, `P(X=1)=0.5`, `P(X=3)=0.3`. Compute `E[X]`.
4. If `X~Uniform(2,8)`, compute the expectation.
5. If `X~Exp(λ)`, what is the expectation?
6. What is the absolute integrability condition for a finite expectation?
7. If `Y=3X+4` and `E[X]=2`, compute `E[Y]`.
8. What is the expectation of an indicator variable `I_A`?
9. If `X=I_1+...+I_n` and each `P(A_i)=p_i`, compute `E[X]`.
10. Compute `E[X²]` when `X~Uniform(0,1)`.
11. For a geometric distribution counting the number of trials until the first success, the success probability each time is `p`. What is the expectation?
12. Why does linearity of expectation not require the variables to be independent?

**Answer hints:**

1. `0·1/2+10·1/2=5`.
2. `3.5`.
3. `0·0.2+1·0.5+3·0.3=1.4`.
4. `(2+8)/2=5`.
5. `1/λ` with `λ>0`.
6. `E[|X|]<∞`; for discrete it is `Σ|x|p_X(x)<∞`, for continuous it is `∫|x|f_X(x)dx<∞`.
7. `E[Y]=3·2+4=10`.
8. `P(A)`.
9. `E[X]=Σ_i p_i`.
10. `∫₀¹x²dx=1/3`.
11. `1/p`.
12. Because the proof only uses distributivity of summation and that total probability equals 1, without using the independence assumption.

## Conclusion

Expectation is the weighted average of a distribution. For a discrete random variable, `E[X]=Σₓxp_X(x)`; for a continuous variable with a density, `E[X]=∫xf_X(x)dx`. The condition `E[|X|]<∞` ensures a finite expectation is well-defined; non-negative variables can have infinite expectation. LOTUS allows computing the expectation of `g(X)` directly from the distribution of `X`; indicator variables turn probabilities into expectations; linearity allows computing the expectation of a sum without requiring independence. Tail formulas, Bernoulli, binomial, geometric, uniform, exponential, and normal distributions provide common calculation patterns. When using expectation in data or algorithm analysis, one must distinguish the theoretical average from the outcome of a single run and also examine dispersion or tail probabilities when risk assessment is needed.
