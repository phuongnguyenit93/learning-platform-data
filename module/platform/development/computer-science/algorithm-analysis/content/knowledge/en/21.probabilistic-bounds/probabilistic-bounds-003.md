# Chebyshev's inequality given finite variance

Chebyshev's inequality lets us bound the probability that a random variable deviates far from its mean using only its variance. The strength of this result is that we do not need to know whether the random variable is normal, uniform, or belongs to any specific family of distributions. As long as expectation and variance are finite, we already have a probability bound applicable to many models in algorithm analysis.

For a random variable \(X\) with expectation \(\mu=\mathbb E[X]\) and finite variance \(\sigma^2=\operatorname{Var}(X)\), for all \(a>0\):

\[
\boxed{
\Pr\bigl(|X-\mu|\geq a\bigr)
\leq
\frac{\sigma^2}{a^2}.
}
\]

If we express the threshold in multiples of the standard deviation, \(a=k\sigma\) with \(k>0\) and \(\sigma>0\), we obtain:

\[
\boxed{
\Pr\bigl(|X-\mu|\geq k\sigma\bigr)
\leq \frac1{k^2}.
}
\]

In algorithm analysis, \(X\) can be the running time of a randomized algorithm on a fixed input, the number of comparisons, the number of hash collisions, the number of sampled elements having a property, or the average of multiple runs. Chebyshev helps convert information about mean and variance into a guarantee on threshold exceedance probability.

This lesson belongs to the **Computer Science Algorithm Analysis** course, which studies algorithm correctness, time, and memory using asymptotic, amortized, and probabilistic analysis. We will build Chebyshev from Markov's inequality, prove its applicability conditions, interpret the bound in standard deviations, and then apply it to randomized running time, sample means, and the number of trials needed to achieve a given error level with high probability.

After this lesson, you can:

- Determine the expectation and variance of a random variable.
- State Chebyshev's inequality and state the finite-variance condition accurately.
- Prove Chebyshev by applying Markov to the squared deviation.
- Convert between an absolute threshold \(a\) and a \(k\sigma\) threshold.
- Use Chebyshev to bound the probability that running time deviates from expectation.
- Apply Chebyshev to the average of independent measurements.
- Derive the number of trials sufficient to guarantee a given error and failure probability.
- Distinguish a probability bound from an exact probability and recognize when a bound is too weak.
- Avoid using sample variance as if it were the known population variance.
- Explain Chebyshev's limitations when data is heavy-tailed or variance is infinite.

## 1. Random variables, expectation, and variance

A random variable \(X\) assigns a numerical value to each outcome of a random experiment. In algorithm analysis, this variable typically represents a cost quantity or outcome that can vary with random choices.

For example:

- \(T\): running time of a randomized algorithm.
- \(C\): number of comparisons performed.
- \(H\): number of collisions in a hash table.
- \(M\): number of elements with a property of interest in a sample.
- \(\bar X\): average of repeated measurements.

### Expectation

Expectation is the probability-weighted average value. For a discrete random variable:

\[
\mathbb E[X]=\sum_x x\Pr[X=x].
\]

For a continuous variable with probability density \(f_X\):

\[
\mathbb E[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx,
\]

if the integral exists in the required sense.

Expectation describes the central location of the distribution, but does not indicate whether values are widely or narrowly spread around the center.

### Variance

Variance measures the spread around the expectation:

\[
\boxed{
\operatorname{Var}(X)
=
\mathbb E[(X-\mu)^2]
}
\]

with \(\mu=\mathbb E[X]\).

We often denote:

\[
\sigma^2=\operatorname{Var}(X),
\qquad
\sigma=\sqrt{\operatorname{Var}(X)}.
\]

The quantity \(\sigma\) is called the standard deviation. Variance has the squared units of the original quantity; standard deviation has the same units as \(X\).

An equivalent formula often convenient for calculation is:

\[
\operatorname{Var}(X)=\mathbb E[X^2]-(\mathbb E[X])^2,
\]

provided the relevant expectations are finite.

### Example of computing expectation and variance

Suppose \(X\) takes values \(0,1,2,3,4\), each with probability \(1/5\).

Expectation:

\[
\mu=\mathbb E[X]
=\frac{0+1+2+3+4}{5}=2.
\]

Variance:

\[
\begin{aligned}
\sigma^2
&=\frac{(0-2)^2+(1-2)^2+(2-2)^2
 +(3-2)^2+(4-2)^2}{5}\\
&=\frac{4+1+0+1+4}{5}=2.
\end{aligned}
\]

Therefore, the standard deviation is \(\sigma=\sqrt2\). Once \(\mu\) and \(\sigma^2\) are known, we can use Chebyshev without listing the probability of each value in subsequent steps.

## 2. Markov's inequality: the foundational tool

Chebyshev can be proved directly from Markov's inequality.

**Markov's inequality.** If \(Y\) is a non-negative random variable and \(\mathbb E[Y]\) is finite, then for all \(t>0\):

\[
\boxed{
\Pr[Y\geq t]\leq\frac{\mathbb E[Y]}{t}.
}
\]

The intuition is that if \(Y\) is usually small, the probability of it reaching a large threshold cannot be too high. Each time \(Y\geq t\), the variable \(Y\) contributes at least \(t\) to the expectation.

### Proof of Markov

Since \(Y\geq0\), we have the pointwise inequality:

\[
Y\geq t\cdot\mathbf 1_{\{Y\geq t\}},
\]

where \(\mathbf 1_A\) is the indicator variable equal to \(1\) if event \(A\) occurs and \(0\) otherwise.

Taking expectations of both sides:

\[
\mathbb E[Y]
\geq
t\,\mathbb E[\mathbf 1_{\{Y\geq t\}}].
\]

The expectation of an indicator variable equals the probability of the event, so:

\[
\mathbb E[Y]\geq t\Pr[Y\geq t].
\]

Dividing by \(t>0\):

\[
\Pr[Y\geq t]\leq\frac{\mathbb E[Y]}{t}.
\]

That is Markov's inequality.

### Why does Markov fit Chebyshev?

The variable \(X\) can take negative values, so Markov cannot be applied directly to \(X-\mu\). However, the squared deviation is always non-negative:

\[
Y=(X-\mu)^2\geq0.
\]

The expectation of the new variable is precisely the variance:

\[
\mathbb E[Y]=\sigma^2.
\]

This transformation allows using Markov to bound the probability of the absolute deviation of \(X\).

## 3. Statement of Chebyshev's inequality

Let \(X\) be a random variable with finite expectation:

\[
\mu=\mathbb E[X]
\]

and finite variance:

\[
0\leq\sigma^2=\mathbb E[(X-\mu)^2]<\infty.
\]

Then, for all \(a>0\):

\[
\boxed{
\Pr(|X-\mu|\geq a)
\leq
\frac{\sigma^2}{a^2}.
}
\]

Equivalently, the probability that the random variable lies within distance less than \(a\) from the expectation has the lower bound:

\[
\boxed{
\Pr(|X-\mu|<a)
\geq
1-\frac{\sigma^2}{a^2}.
}
\]

If we want to write the event as an open interval, we can write:

\[
\Pr(|X-\mu|<a)
=
\Pr(\mu-a<X<\mu+a).
\]

When using an event with \(\leq\) instead of \(<\), one must remain consistent with the complementary event. The standard and safest form to use is the tail bound:

\[
\Pr(|X-\mu|\geq a)\leq\sigma^2/a^2.
\]

### Interpretation

Chebyshev says that the probability of deviating at least \(a\) units from the expectation is bounded by the variance divided by the square of the threshold. When the threshold doubles, the bound drops by a factor of four. When the variance halves while the threshold stays the same, the bound also halves.

This is an upper bound, not an exact probability formula. If the right-hand side equals \(0.2\), it means the probability does not exceed \(20\%\); the true probability may be much smaller.

Since every probability is at most \(1\), one can write a more useful bound in the small-threshold case:

\[
\Pr(|X-\mu|\geq a)
\leq
\min\left(1,\frac{\sigma^2}{a^2}\right).
\]

## 4. Proof of Chebyshev from Markov

Define the random variable:

\[
Y=(X-\mu)^2.
\]

We have \(Y\geq0\), so Markov can be applied. For \(a>0\):

\[
|X-\mu|\geq a
\quad\Longleftrightarrow\quad
(X-\mu)^2\geq a^2.
\]

Therefore:

\[
\Pr(|X-\mu|\geq a)
=
\Pr((X-\mu)^2\geq a^2).
\]

Applying Markov to \(Y\) at threshold \(a^2\):

\[
\Pr((X-\mu)^2\geq a^2)
\leq
\frac{\mathbb E[(X-\mu)^2]}{a^2}.
\]

By the definition of variance:

\[
\mathbb E[(X-\mu)^2]=\sigma^2.
\]

It follows that:

\[
\boxed{
\Pr(|X-\mu|\geq a)
\leq\frac{\sigma^2}{a^2}.
}
\]

The proof uses only the non-negativity of the squared deviation and finite variance. It does not require assuming the distribution of \(X\) is symmetric, continuous, normal, or independent of any other variable.

### What role does the finite-variance condition play?

Finite variance ensures \(\mathbb E[(X-\mu)^2]\) is a finite number so that Markov produces a meaningful bound. If the variance is infinite or does not exist, the expression \(\sigma^2/a^2\) does not provide a useful finite bound.

If \(\sigma^2=0\), then:

\[
\mathbb E[(X-\mu)^2]=0.
\]

Because the squared deviation is non-negative, this implies \(X=\mu\) almost surely. Then, for all \(a>0\):

\[
\Pr(|X-\mu|\geq a)=0.
\]

Chebyshev still holds and gives a bound of \(0\).

## 5. Standardized form in standard deviations

If \(\sigma>0\), set \(a=k\sigma\) with \(k>0\). Substituting into Chebyshev:

\[
\Pr(|X-\mu|\geq k\sigma)
\leq
\frac{\sigma^2}{k^2\sigma^2}
=
\boxed{\frac1{k^2}}.
\]

Some commonly used levels:

| Distance in standard deviations | Probability bound outside interval |
|---:|---:|
| \(2\sigma\) | \(1/4=25\%\) |
| \(3\sigma\) | \(1/9\approx11.11\%\) |
| \(4\sigma\) | \(1/16=6.25\%\) |
| \(5\sigma\) | \(1/25=4\%\) |
| \(10\sigma\) | \(1/100=1\%\) |

The table only shows general upper bounds. For a specific distribution, the true probability can be considerably smaller.

### Example with a discrete random variable

In the earlier example, \(X\) is uniform on \(\{0,1,2,3,4\}\), with \(\mu=2\) and \(\sigma^2=2\).

Choose \(a=2\):

\[
\Pr(|X-2|\geq2)
\leq
\frac2{2^2}
=\frac12.
\]

In fact, the event occurs when \(X=0\) or \(X=4\), which has probability:

\[
\Pr(|X-2|\geq2)=\frac25=0.4.
\]

Chebyshev gives \(0.5\), larger than the true probability \(0.4\), yet still a valid guarantee. We did not need to use the specific distribution to get this bound.

## 6. Finding a threshold from a desired probability level

Many problems do not give \(a\) upfront. Instead, we want the deviation probability to be at most \(\delta\), with \(0<\delta<1\).

Requirement:

\[
\Pr(|X-\mu|\geq a)\leq\delta.
\]

By Chebyshev, this is guaranteed if:

\[
\frac{\sigma^2}{a^2}\leq\delta.
\]

This implies:

\[
a^2\geq\frac{\sigma^2}{\delta}
\]

and since \(a>0\):

\[
\boxed{
a\geq\frac{\sigma}{\sqrt{\delta}}.
}
\]

Therefore:

\[
\Pr\left(
|X-\mu|<\frac{\sigma}{\sqrt{\delta}}
\right)
\geq1-\delta.
\]

This can be interpreted as: with probability at least \(1-\delta\), the value \(X\) lies within an interval of radius \(\sigma/\sqrt{\delta}\) around the expectation.

### Example

Suppose the standard deviation of the running time is \(12\) milliseconds. To make the probability that running time deviates from the mean by at least \(a\) no more than \(0.04\), choose:

\[
a\geq\frac{12}{\sqrt{0.04}}
=\frac{12}{0.2}
=60.
\]

Thus, Chebyshev guarantees:

\[
\Pr(|T-\mathbb E[T]|\geq60\text{ ms})
\leq0.04.
\]

This is a distribution-free guarantee. We do not need to assume that running time is normally distributed.

## 7. Two-sided bounds and one-sided bounds

Standard Chebyshev controls absolute deviation, meaning it combines both sides:

\[
|X-\mu|\geq a
\]

is equivalent to the union of two events:

\[
X-\mu\geq a
\quad\text{or}\quad
X-\mu\leq-a.
\]

Therefore:

\[
\Pr(|X-\mu|\geq a)
=
\Pr(X-\mu\geq a)+\Pr(X-\mu\leq-a),
\]

because the two events are disjoint.

From Chebyshev, each individual one-sided probability is also at most \(\sigma^2/a^2\), since each event is a subset of the absolute-deviation event. However, if a sharper one-sided bound is desired, one can use another inequality such as Cantelli's. This lesson focuses on two-sided Chebyshev.

### Do not automatically halve the bound

One cannot automatically conclude that each side has bound \(\sigma^2/(2a^2)\). That can only be inferred if there is appropriate additional symmetry of the distribution. Chebyshev does not assume symmetry.

## 8. Applying to the running time of a randomized algorithm

Suppose for a fixed input \(x\), the algorithm makes random choices \(R\), and the running time is:

\[
T=T(x,R).
\]

If expectation and variance with respect to \(R\) are finite, we have:

\[
\Pr_R\left(
|T-\mathbb E_R[T]|\geq a
\right)
\leq
\frac{\operatorname{Var}_R(T)}{a^2}.
\]

This bound speaks to the fluctuation of running time around the expectation when holding the input fixed. It is not a worst-case time bound; some runs can still be slower than average, but the probability of exceeding a threshold is bounded.

### Running time example

A randomized algorithm on a fixed input has:

\[
\mathbb E[T]=120\text{ ms},
\qquad
\operatorname{Var}(T)=400\text{ ms}^2.
\]

The standard deviation is \(20\) ms. We want to bound the probability that running time is at least \(40\) ms away from the mean:

\[
\Pr(|T-120|\geq40)
\leq
\frac{400}{40^2}
=
\frac14.
\]

Thus the probability that running time lies in the open interval \((80,160)\) ms is at least \(3/4\), according to Chebyshev's bound.

### When needing to bound running time exceeding an upper threshold

If the goal is:

\[
\Pr(T\geq t),
\]

and \(t>\mu\), then:

\[
\{T\geq t\}\subseteq\{|T-\mu|\geq t-\mu\}.
\]

Hence:

\[
\boxed{
\Pr(T\geq t)
\leq
\frac{\sigma^2}{(t-\mu)^2}.
}
\]

This is how Chebyshev is used to estimate the probability of exceeding a deadline or resource threshold. If \(t\leq\mu\), this bound provides no useful information about that exceedance event.

### Distinguishing from average time over inputs

If the input is also random, there can be two sources of fluctuation: the input distribution \(X\) and internal random choices \(R\). One must state clearly whether the variance under consideration is:

- \(\operatorname{Var}_R(T(x,R))\) with fixed input \(x\); or
- \(\operatorname{Var}_{X,R}(T(X,R))\) when both sources are random.

One must not take variance under one model and apply the bound to a different model.

## 9. Chebyshev for the average of multiple measurements

An important application is estimating expectation by running an experiment multiple times. Suppose:

\[
X_1,X_2,\ldots,X_n
\]

are independent, identically distributed random variables with:

\[
\mathbb E[X_i]=\mu,
\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Sample mean:

\[
\bar X=\frac1n\sum_{i=1}^{n}X_i.
\]

By linearity of expectation:

\[
\mathbb E[\bar X]
=
\frac1n\sum_{i=1}^{n}\mathbb E[X_i]
=\mu.
\]

Because the variables are independent, the variance of the sum equals the sum of variances:

\[
\operatorname{Var}(\bar X)
=
\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)
=
\frac{n\sigma^2}{n^2}
=
\frac{\sigma^2}{n}.
\]

Applying Chebyshev to \(\bar X\):

\[
\boxed{
\Pr(|\bar X-\mu|\geq\varepsilon)
\leq
\frac{\sigma^2}{n\varepsilon^2}.
}
\]

The bound decreases as \(1/n\). As the number of measurements increases, the variance of the sample mean decreases and the probability that the sample mean deviates far from the expectation is better bounded.

### Why is the independence assumption needed?

If measurements are dependent, the variance of the mean has additional covariance terms:

\[
\operatorname{Var}(\bar X)
=
\frac1{n^2}
\left(
\sum_i\operatorname{Var}(X_i)
+
2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Positive covariances can make the variance larger than \(\sigma^2/n\). Therefore, one cannot use the formula \(\sigma^2/n\) if runs are dependent without analyzing that dependence.

### Independent case with different variances

If the \(X_i\) are independent, have the same expectation \(\mu\), but different variances \(\sigma_i^2\), then:

\[
\operatorname{Var}(\bar X)
=
\frac1{n^2}\sum_{i=1}^{n}\sigma_i^2.
\]

Chebyshev still applies:

\[
\Pr(|\bar X-\mu|\geq\varepsilon)
\leq
\frac{\sum_i\sigma_i^2}{n^2\varepsilon^2}.
\]

The variables do not need to be identically distributed; what is required for this formula is independence, equal expectation, and finite variance.

## 10. Deriving the required number of trials

Suppose we want the sample mean to differ from the true expectation by at most \(\varepsilon\), except with maximum probability \(\delta\):

\[
\Pr(|\bar X-\mu|\geq\varepsilon)\leq\delta.
\]

From Chebyshev's bound for the sample mean:

\[
\frac{\sigma^2}{n\varepsilon^2}\leq\delta.
\]

This gives the sufficient condition:

\[
\boxed{
n\geq\frac{\sigma^2}{\delta\varepsilon^2}.
}
\]

Since \(n\) is an integer, choosing:

\[
n=
\left\lceil
\frac{\sigma^2}{\delta\varepsilon^2}
\right\rceil
\]

is sufficient by this bound.

### Example of determining the number of runs

Suppose running time in independent trials has variance:

\[
\sigma^2=25\text{ ms}^2.
\]

We want the error of the sample mean to be less than \(2\) ms with failure probability at most \(0.05\). Then:

\[
n\geq
\frac{25}{0.05\cdot2^2}
=
\frac{25}{0.2}
=125.
\]

Thus at least \(125\) measurements are needed for Chebyshev to guarantee:

\[
\Pr(|\bar X-\mu|\geq2\text{ ms})\leq0.05.
\]

This is a sufficient count according to a general bound. If the distribution has stronger structure or a sharper concentration inequality is used, the required number of measurements may be smaller.

### Impact of accuracy and confidence

The formula:

\[
n=O\left(\frac{\sigma^2}{\delta\varepsilon^2}\right)
\]

shows that:

- To halve the error \(\varepsilon\), the sample count quadruples.
- To halve the failure probability \(\delta\), the sample count doubles.
- Doubling the variance also doubles the sufficient sample count under the bound.

This is a useful relationship when planning measurements of running time, number of comparisons, or cost of a randomized algorithm.

## 11. Connection to the weak law of large numbers

The weak law of large numbers states that the sample mean converges in probability to the expectation as sample size grows, under appropriate conditions.

In the case of independent, identically distributed variables with finite variance:

\[
\Pr(|\bar X-\mu|\geq\varepsilon)
\leq
\frac{\sigma^2}{n\varepsilon^2}.
\]

With fixed \(\varepsilon>0\), as \(n\to\infty\):

\[
\frac{\sigma^2}{n\varepsilon^2}\to0.
\]

Therefore:

\[
\boxed{
\lim_{n\to\infty}
\Pr(|\bar X-\mu|\geq\varepsilon)=0.
}
\]

This is precisely convergence in probability of \(\bar X\) to \(\mu\). Chebyshev is therefore not only a tail bound; it also provides an elementary proof of the weak law of large numbers under finite variance and independence.

### Meaning in empirical measurement

When running the same algorithm many times with independent random choices, the measured average time tends to be closer to the expectation as the number of runs increases. However:

- This does not guarantee that each individual run is close to the average.
- One must clearly identify the source of randomness generating the measurements.
- System noise or dependent runs can violate the assumptions.
- If variance is infinite, the above proof does not apply.

## 12. Combining Chebyshev with a union of events

In a program, we may need to simultaneously guarantee that multiple quantities do not deviate far from their mean values. For example, we track the running times of multiple tasks or access counts of multiple data structures.

Suppose there are \(m\) random variables \(X_1,\ldots,X_m\), each with expectation \(\mu_i\) and finite variance \(\sigma_i^2\). For thresholds \(a_i>0\), Chebyshev gives:

\[
\Pr(|X_i-\mu_i|\geq a_i)
\leq
\frac{\sigma_i^2}{a_i^2}.
\]

By the union bound:

\[
\Pr\left(
\bigcup_{i=1}^{m}
\{|X_i-\mu_i|\geq a_i\}
\right)
\leq
\sum_{i=1}^{m}\frac{\sigma_i^2}{a_i^2}.
\]

Therefore:

\[
\boxed{
\Pr\left(
\forall i,\ |X_i-\mu_i|<a_i
\right)
\geq
1-\sum_{i=1}^{m}\frac{\sigma_i^2}{a_i^2}.
}
\]

This bound does not require the variables \(X_i\) to be independent. However, if the sum on the right-hand side exceeds \(1\), the lower bound becomes negative and provides no useful information. One can allocate probability budgets \(\delta_i\) such that:

\[
\sum_i\delta_i\leq\delta,
\qquad
a_i\geq\frac{\sigma_i}{\sqrt{\delta_i}}.
\]

Then the probability that all quantities simultaneously lie within their respective thresholds is at least \(1-\delta\).

### Example

A system has four tasks, each running time \(T_i\) having variance at most \(9\text{ ms}^2\). We want the probability that any task deviates from its expectation by at least \(6\) ms to be at most \(0.25\).

For each task:

\[
\Pr(|T_i-\mathbb E[T_i]|\geq6)
\leq\frac9{36}=\frac14.
\]

Summing four bounds gives \(1\), so the union bound does not prove the desired \(0.25\) level. If we allocate \(\delta_i=0.25/4=0.0625\) to each task, we need threshold:

\[
a_i\geq\frac3{\sqrt{0.0625}}=12\text{ ms}.
\]

With threshold \(12\) ms, the probability that at least one task deviates by that threshold or more does not exceed \(0.25\). The example shows that simultaneously guaranteeing multiple quantities usually requires wider thresholds than guaranteeing each quantity individually.

## 13. How strong is Chebyshev?

Chebyshev has the advantage of applying to every distribution with finite variance. In return, the bound is often quite loose.

### No need to know the distribution shape

We do not need to know whether \(X\) has a normal, binomial, Poisson, or specific distribution. We only need finite expectation and variance.

### No need to compute exact probabilities

Some distributions are difficult to compute tail probabilities for directly. Chebyshev gives a general bound from two quantities describing center and spread.

### Bound decreases with the square of the threshold

The bound has the form \(1/a^2\). As the threshold increases, the probability of a large deviation decreases at a polynomial rate. For bounded independent variables or stronger distributional conditions, inequalities such as Hoeffding or Chernoff can give exponentially decaying bounds.

### Comparison with a normal distribution

If \(X\) is actually known to have a normal distribution, tail probabilities can be computed more accurately using the normal distribution function. Chebyshev still holds but is usually not sharp. One must not infer \(X\) is normally distributed simply because mean and variance are known.

| Available information | Tools typically considered | Additional assumptions |
|---|---|---|
| Finite expectation, non-negative variable | Markov | Non-negativity |
| Finite expectation and variance | Chebyshev | Finite variance |
| Normal variable | Normal distribution function | Known normal distribution |
| Sum of bounded independent variables | Hoeffding | Independence and bounds |
| Sum of independent Bernoulli variables or suitable structure | Chernoff | Corresponding independence/distributional conditions |

One should not choose an inequality merely because its bound looks small. One must check whether the inequality's assumptions hold for the random variable in the problem.

## 14. When can Chebyshev not be used as desired?

### Unknown variance

If only expectation is known and variance cannot be known or bounded, Chebyshev does not yet give a specific numerical bound. We need more information about the distribution, range of values, or another moment quantity.

### Infinite variance

Some heavy-tailed distributions have finite expectation but infinite variance. In that case Chebyshev does not provide a finite bound. One needs a method suited to weaker assumptions, or to change the analyzed quantity.

### Variance estimated from data

Sample variance is a random variable. Plugging sample variance directly into Chebyshev's formula does not automatically yield a probabilistic guarantee with the same confidence level. To use an estimated variance, one must additionally analyze the estimation error or use an appropriate statistical inference method.

### Bound greater than 1

If \(\sigma^2/a^2>1\), the raw bound is not useful because probability never exceeds \(1\). One can write the bound \(\min(1,\sigma^2/a^2)\), or choose a larger threshold if the objective allows.

### Only a bound on variance is known

If we know \(\operatorname{Var}(X)\leq v\), we can still use:

\[
\Pr(|X-\mu|\geq a)\leq\frac{v}{a^2}.
\]

The bound using \(v\) may be weaker than using the true variance, yet it remains valid.

### Random variables with different units or scales

Variance has squared units. When computing \(\sigma^2/a^2\), the two units cancel so that probability is dimensionless. If milliseconds are used for one quantity and seconds for the other, units must be converted consistently before computing.

## 15. Procedure for applying Chebyshev in algorithm problems

When needing to bound the probability that a cost quantity deviates from expectation, follow this sequence:

1. **Define the random variable:** clearly identify the measured quantity, such as running time \(T\) or comparison count \(C\).
2. **Identify the source of randomness:** input, algorithm, or both are random.
3. **Find the expectation:** compute or use a bound for \(\mu=\mathbb E[X]\).
4. **Find the variance:** compute or prove \(\operatorname{Var}(X)\leq v<\infty\).
5. **Determine the threshold:** choose absolute deviation \(a\), or \(k\) times the standard deviation.
6. **Apply the formula:** use \(\Pr(|X-\mu|\geq a)\leq\sigma^2/a^2\).
7. **Check usefulness:** if the bound is greater than \(1\), it does not yet provide a useful guarantee.
8. **Interpret correctly:** this is the maximum guaranteed probability, not the exact probability.
9. **If there are multiple quantities:** use the union bound and allocate probability budgets.
10. **If it is a sample mean:** verify independence and use the variance of the mean, not the variance of a single measurement.

### Solution presentation template

"Let \(X\) be the number of comparisons of the algorithm on a fixed input, where randomness comes only from internal choices. We know \(\mathbb E[X]=\mu\) and \(\operatorname{Var}(X)=\sigma^2<\infty\). For threshold \(a>0\), by Chebyshev:

\[
\Pr(|X-\mu|\geq a)\leq\frac{\sigma^2}{a^2}.
\]

Therefore, the probability that the number of comparisons falls outside the interval \((\mu-a,\mu+a)\) does not exceed \(\sigma^2/a^2\). This conclusion does not require the distribution of \(X\) to be normal."

## 16. Common mistakes

**Using Chebyshev without defining the random variable.** One must state clearly whether \(X\) represents time, number of operations, or which quantity.

**Forgetting the finite-variance condition.** The formula requires \(\operatorname{Var}(X)<\infty\).

**Using standard deviation instead of variance in the numerator.** For absolute threshold \(a\), the numerator is \(\sigma^2\), not \(\sigma\).

**Forgetting to square the threshold.** The bound is \(\sigma^2/a^2\), not \(\sigma^2/a\).

**Confusing an upper bound with the exact probability.** Chebyshev only guarantees the probability does not exceed the bound.

**Assuming a normal distribution.** Chebyshev needs no normality assumption; conversely, knowing two moments is not enough to conclude normality.

**Arbitrarily splitting the bound between two sides.** Without symmetry, one cannot divide the bound evenly between upper and lower tails.

**Applying the mean-variance formula when runs are dependent.** When there is dependence, covariance terms must be included.

**Using sample variance as a known true variance.** Estimation error or a confidence bound for variance must be analyzed.

**Concluding worst-case time from a bound around expectation.** Chebyshev bounds the probability of large deviation, not eliminating all slow cases.

**Ignoring units of measurement.** Deviation and standard deviation must share the same units; variance has squared units.

## 17. Self-check exercises

### Exercise 1 — Stating Chebyshev

A random variable \(X\) has expectation \(\mu\) and finite variance \(\sigma^2\). Write the bound for \(\Pr(|X-\mu|\geq a)\).

**Answer:**

\[
\Pr(|X-\mu|\geq a)\leq\frac{\sigma^2}{a^2},
\qquad a>0.
\]

### Exercise 2 — Proof from Markov

Which non-negative variable should be chosen to apply Markov and prove Chebyshev?

**Answer:** Choose \(Y=(X-\mu)^2\). Then \(\mathbb E[Y]=\sigma^2\) and the event \(|X-\mu|\geq a\) is equivalent to \(Y\geq a^2\).

### Exercise 3 — Standard deviation form

By how much is the probability that a random variable deviates from its expectation by at least \(4\) standard deviations bounded?

**Answer:**

\[
\Pr(|X-\mu|\geq4\sigma)\leq\frac1{16}.
\]

### Exercise 4 — Computing a numerical bound

A quantity has variance \(36\). Bound the probability that it deviates from expectation by at least \(12\) units.

**Answer:**

\[
\Pr(|X-\mu|\geq12)\leq\frac{36}{144}=\frac14.
\]

### Exercise 5 — Finding a threshold

The standard deviation is \(5\). To keep the probability of deviating from the mean at most \(0.01\), how large must threshold \(a\) be chosen according to Chebyshev?

**Answer:**

\[
a\geq\frac5{\sqrt{0.01}}=50.
\]

### Exercise 6 — Zero variance

If \(\operatorname{Var}(X)=0\), what is true about \(X\)?

**Answer:** \(X=\mathbb E[X]\) almost surely. For all \(a>0\), the probability of deviating by at least \(a\) equals \(0\).

### Exercise 7 — Running time

An algorithm has randomized running time with expectation \(80\) ms and variance \(100\text{ ms}^2\). Bound the probability that running time deviates from expectation by at least \(20\) ms.

**Answer:**

\[
\Pr(|T-80|\geq20)\leq\frac{100}{400}=\frac14.
\]

### Exercise 8 — Sample mean

Independent measurements with common variance \(\sigma^2=9\). For \(n=100\), bound the probability that the sample mean deviates from expectation by at least \(0.3\).

**Answer:**

\[
\Pr(|\bar X-\mu|\geq0.3)
\leq
\frac9{100\cdot0.09}=1.
\]

This bound is not useful; more measurements or a sharper inequality are needed.

### Exercise 9 — Required number of samples

Given variance \(16\), we want the sample mean error to be at most \(1\) with maximum failure probability \(0.05\). At least how many samples are needed according to Chebyshev?

**Answer:**

\[
n\geq\frac{16}{0.05\cdot1^2}=320.
\]

### Exercise 10 — Dependence

Why cannot \(\operatorname{Var}(\bar X)=\sigma^2/n\) be used automatically when measurements are dependent?

**Answer:** The variance of the sum contains additional covariance terms. Without proving they equal \(0\), the formula \(\sigma^2/n\) is not guaranteed.

### Exercise 11 — Multiple quantities

There are three deviation events, each with probability at most \(0.02\). Using the union bound, the probability that at least one event occurs is at most what?

**Answer:** At most \(3\cdot0.02=0.06\), without assuming the events are independent.

### Exercise 12 — Limitation

Only finite expectation is known, while variance is infinite. Can Chebyshev be applied with a finite bound?

**Answer:** No. The finite-variance condition is not satisfied; additional assumptions or another tool are needed.

## 18. Lesson completion criteria

You have mastered Chebyshev's inequality when you can:

- Define expectation, variance, and standard deviation.
- State Markov for non-negative random variables.
- Prove Chebyshev using the squared-deviation variable.
- Clearly state the finite-variance condition and threshold \(a>0\).
- Convert between the absolute threshold form and the \(k\sigma\) form.
- Interpret Chebyshev as an upper bound rather than an exact probability.
- Apply the bound to running times and operation counts of randomized algorithms.
- Compute the variance of the sample mean when measurements are independent.
- Derive the required number of trials from \(\sigma^2\), \(\varepsilon\), and \(\delta\).
- Relate Chebyshev to the weak law of large numbers.
- Combine multiple bounds using the union bound.
- Recognize limitations when variance is unknown, infinite, or measurements are dependent.

Chebyshev is a general tool for turning variance information into a probabilistic guarantee. In algorithm analysis, it helps quantify the fluctuation level of running time, operation counts, or averages of measurements. The usage procedure always begins by correctly identifying the random variable and source of randomness, then proving finite expectation and variance, choosing an appropriate threshold, and interpreting the bound cautiously. The bound may not be sharp, but in exchange it applies broadly without needing to know the specific shape of the distribution.
