# Variance and dispersion around the expectation

Expectation gives the average value that a random quantity tends toward, yet knowing only the expectation is not enough to describe the degree of variation. Two algorithms can have the same expected running time while having very different behaviors: the first algorithm almost always runs near the average, whereas the second is usually very fast yet occasionally much slower. **Variance** measures the degree of dispersion of a quantity around its expectation by taking the average of the squared deviations.

In algorithm analysis, we can view running time, number of comparisons, number of collisions, or amount of memory used as random variables. Expectation describes the average cost under a probability model; variance and standard deviation add information about the degree of fluctuation. Inequalities such as Markov and Chebyshev help convert information about expectation or variance into probability bounds for cases where cost deviates far from the mean.

This lesson defines variance, standard deviation, and moments; derives properties when adding a constant or multiplying a random variable by a scalar; analyzes the sum of multiple variables using covariance; and presents examples of Bernoulli, binomial, sums of indicator variables, and random variables describing running time. The goal is to know when expectation suffices to answer a question, when dispersion must be examined, and how to use probability bounds without making false independence assumptions.

## 1. Random variables and expectation

A random variable \(X\) assigns a numerical value to each outcome of a random experiment. In algorithm analysis, random outcomes can come from:

- The algorithm itself choosing a pivot or sampling randomly.
- Input data modeled by a probability distribution.
- A sequence of requests or events assumed to arise randomly.
- A hash function or random mechanism used in a data structure.

For a discrete random variable taking values \(x\) with probability \(P(X=x)\), the expectation is:

\[
\mathbb{E}[X]=\sum_x xP(X=x),
\]

provided the sum converges absolutely or the expectation is finitely defined under the model being considered.

For a continuous random variable with probability density \(f_X(x)\):

\[
\mathbb{E}[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx,
\]

if the integral exists.

Expectation is the probability-weighted average. It does not have to be a value the random variable can take. For example, if \(X\) equals 0 or 1 with equal probability, \(\mathbb{E}[X]=1/2\), even though \(X\) never takes the value \(1/2\).

## 2. Why does expectation not fully describe variation?

Consider two random variables:

- \(X\) always equals 10.
- \(Y\) equals 0 with probability \(1/2\) and equals 20 with probability \(1/2\).

Both have expectation:

\[
\mathbb{E}[X]=10,\qquad \mathbb{E}[Y]=10.
\]

Yet \(X\) does not vary, whereas \(Y\) always deviates by 10 units from the expectation. If \(X\) and \(Y\) describe the running times of two systems, the same average running time does not mean they provide the same level of stability.

We need a quantity measuring deviation from the mean. The average of signed deviations is unsuitable because positive and negative deviations can cancel out:

\[
\mathbb{E}[X-\mathbb{E}[X]]=0.
\]

Variance overcomes this by squaring the deviation before taking expectation.

## 3. Definition of variance

Let:

\[
\mu=\mathbb{E}[X].
\]

The variance of \(X\) is defined as:

\[
\boxed{\operatorname{Var}(X)
=\mathbb{E}\left[(X-\mu)^2\right].}
\]

Variance is also denoted \(\sigma_X^2\). Since squares are always non-negative:

\[
\operatorname{Var}(X)\ge0.
\]

For a discrete variable:

\[
\operatorname{Var}(X)
=\sum_x (x-\mu)^2P(X=x).
\]

For a continuous variable:

\[
\operatorname{Var}(X)
=\int_{-\infty}^{\infty}(x-\mu)^2f_X(x)\,dx.
\]

Variance measures the average squared distance from the actual value to the expectation. The unit of variance is the square of the unit of \(X\). If \(X\) measures time in milliseconds, variance has units of milliseconds squared.

## 4. Convenient formula for computing variance

Expanding the square:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\mathbb{E}[(X-\mu)^2]\\
&=\mathbb{E}[X^2-2\mu X+\mu^2]\\
&=\mathbb{E}[X^2]-2\mu\mathbb{E}[X]+\mu^2\\
&=\mathbb{E}[X^2]-2\mu^2+\mu^2.
\end{aligned}
\]

Since \(\mu=\mathbb{E}[X]\), we obtain:

\[
\boxed{\operatorname{Var}(X)
=\mathbb{E}[X^2]-(\mathbb{E}[X])^2.}
\]

This is often a faster formula when the distribution is known or the second moment can be computed.

Note:

\[
\mathbb{E}[X^2]\ne(\mathbb{E}[X])^2
\]

in the general case. The difference between these two quantities is precisely the variance.

## 5. Example of computing variance directly

Suppose \(X\) takes the values:

| Value \(x\) | Probability |
|---:|---:|
| 0 | \(1/4\) |
| 2 | \(1/2\) |
| 4 | \(1/4\) |

Expectation:

\[
\mu=0\cdot\frac14+2\cdot\frac12+4\cdot\frac14=2.
\]

Variance:

\[
\begin{aligned}
\operatorname{Var}(X)
&=(0-2)^2\cdot\frac14
+(2-2)^2\cdot\frac12
+(4-2)^2\cdot\frac14\\
&=4\cdot\frac14+0+4\cdot\frac14\\
&=2.
\end{aligned}
\]

Checking with the moment formula:

\[
\mathbb{E}[X^2]
=0^2\cdot\frac14+2^2\cdot\frac12+4^2\cdot\frac14
=6.
\]

Therefore:

\[
\operatorname{Var}(X)=6-2^2=2.
\]

Both calculations yield the same result.

## 6. Standard deviation

Because variance has squared units, we usually use the square root of variance to interpret dispersion:

\[
\boxed{\sigma_X=\sqrt{\operatorname{Var}(X)}.}
\]

The quantity \(\sigma_X\) is called the **standard deviation**. It has the same units as \(X\).

In the previous example:

\[
\sigma_X=\sqrt{2}\approx1.414.
\]

The larger the standard deviation, the larger the dispersion around the expectation tends to be. However, it does not describe the full shape of the distribution. Two distributions can have the same expectation and variance yet have different tail probabilities or multimodal structures.

Standard deviation should not be interpreted as an absolute bound. If the standard deviation is 5, that does not mean every value lies within 5 of the expectation. To state a probability bound, additional theorems or distributional assumptions are needed.

## 7. When is variance equal to 0?

We have:

\[
\operatorname{Var}(X)=0
\]

if and only if:

\[
P(X=\mu)=1
\]

for a random variable with finite variance. In other words, \(X\) equals a constant almost surely.

If an algorithm always performs exactly 100 comparisons on every run in the model, the comparison-count variable has variance 0. If the number of comparisons varies with random choices, the variance can be positive.

## 8. Properties when adding a constant and multiplying by a scalar

Let \(a,b\) be constants and let \(X\) have finite variance.

### 8.1. Adding a constant

Set \(Y=X+a\). Then:

\[
\begin{aligned}
\operatorname{Var}(X+a)
&=\mathbb{E}[(X+a-(\mathbb{E}[X]+a))^2]\\
&=\mathbb{E}[(X-\mathbb{E}[X])^2]\\
&=\operatorname{Var}(X).
\end{aligned}
\]

Therefore:

\[
\boxed{\operatorname{Var}(X+a)=\operatorname{Var}(X).}
\]

Shifting all values does not change the degree of dispersion.

### 8.2. Multiplying by a constant

Set \(Y=bX\). We have:

\[
\begin{aligned}
\operatorname{Var}(bX)
&=\mathbb{E}[(bX-b\mathbb{E}[X])^2]\\
&=b^2\mathbb{E}[(X-\mathbb{E}[X])^2]\\
&=b^2\operatorname{Var}(X).
\end{aligned}
\]

Therefore:

\[
\boxed{\operatorname{Var}(bX)=b^2\operatorname{Var}(X).}
\]

Standard deviation transforms by the absolute value:

\[
\sigma_{bX}=|b|\sigma_X.
\]

### 8.3. Linear transformation

Combining both properties:

\[
\boxed{\operatorname{Var}(a+bX)=b^2\operatorname{Var}(X).}
\]

For example, changing time units from seconds to milliseconds multiplies values by 1,000, so variance multiplies by \(1,000^2\), while standard deviation multiplies by 1,000.

## 9. Covariance

To compute the variance of the sum of two random variables, merely adding the variances of each variable is insufficient if they are related to each other. We need **covariance**.

For two variables \(X,Y\) with finite second moments, define:

\[
\boxed{
\operatorname{Cov}(X,Y)
=\mathbb{E}[(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])].
}
\]

Expanding:

\[
\operatorname{Cov}(X,Y)
=\mathbb{E}[XY]-\mathbb{E}[X]\mathbb{E}[Y].
\]

Interpretation:

- Positive covariance generally indicates the two variables tend to increase or decrease together.
- Negative covariance generally indicates one variable increases when the other decreases.
- Zero covariance means there is no linear relationship reflected by this quantity; it does not automatically prove the two variables are independent.

Covariance can be negative, zero, or positive. Unlike variance, it does not have to be non-negative.

## 10. Variance of the sum of two variables

We have:

\[
\operatorname{Var}(X+Y)
=\mathbb{E}\left[
((X-\mu_X)+(Y-\mu_Y))^2
\right].
\]

Expanding:

\[
\begin{aligned}
\operatorname{Var}(X+Y)
&=\mathbb{E}[(X-\mu_X)^2]\\
&\quad+\mathbb{E}[(Y-\mu_Y)^2]\\
&\quad+2\mathbb{E}[(X-\mu_X)(Y-\mu_Y)].
\end{aligned}
\]

Therefore:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
+2\operatorname{Cov}(X,Y).
}
\]

For the difference:

\[
\boxed{
\operatorname{Var}(X-Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
-2\operatorname{Cov}(X,Y).
}
\]

One must not drop the covariance term without a reason to conclude it equals 0.

## 11. Independent variables and variance of a sum

If \(X\) and \(Y\) are independent, we have:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y],
\]

so:

\[
\operatorname{Cov}(X,Y)=0.
\]

Therefore:

\[
\boxed{
\operatorname{Var}(X+Y)
=\operatorname{Var}(X)+\operatorname{Var}(Y)
}
\]

when \(X,Y\) are independent and have finite variance.

Independence is a sufficient condition for covariance to be 0, but not a necessary condition. Two variables can be dependent yet still linearly uncorrelated.

For example, if \(X\) is symmetric around 0 and \(Y=X^2\), we can have \(\operatorname{Cov}(X,Y)=0\) while \(Y\) is completely determined by \(X\), so the two variables are clearly not independent.

## 12. Variance of the sum of multiple variables

For \(X_1,\ldots,X_n\), the variance of the sum is:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j).
}
\]

If the variables are pairwise independent, every covariance between pairs equals 0:

\[
\boxed{
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\sum_{i=1}^{n}\operatorname{Var}(X_i).
}
\]

If the variables share the same variance \(\sigma^2\) and are independent, the total variance is \(n\sigma^2\), and the total standard deviation is \(\sqrt{n}\sigma\).

If the variables are strongly positively correlated, the total variance can be much larger. For example, if \(X_1=\cdots=X_n=X\), then:

\[
\operatorname{Var}\left(\sum_{i=1}^{n}X_i\right)
=\operatorname{Var}(nX)=n^2\operatorname{Var}(X).
\]

This is why one cannot assume variance adds simply when components of an algorithm depend on one another.

## 13. Indicator variables

The indicator variable of an event \(A\) is:

\[
I_A=
\begin{cases}
1,&\text{if }A\text{ occurs},\\
0,&\text{if }A\text{ does not occur.}
\end{cases}
\]

If \(P(A)=p\), the indicator variable has a Bernoulli distribution:

\[
\mathbb{E}[I_A]=p.
\]

Since \(I_A^2=I_A\), we have:

\[
\begin{aligned}
\operatorname{Var}(I_A)
&=\mathbb{E}[I_A^2]-(\mathbb{E}[I_A])^2\\
&=p-p^2\\
&=\boxed{p(1-p)}.
\end{aligned}
\]

Indicator variables are especially useful when a counting quantity is written as a sum of events:

\[
X=\sum_{i=1}^{n}I_i.
\]

The expectation of the sum always equals the sum of expectations:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[I_i],
\]

without needing an independence assumption. However, the variance of the sum also contains covariances:

\[
\operatorname{Var}(X)
=\sum_i\operatorname{Var}(I_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j).
\]

## 14. Example: number of successes in independent trials

Suppose \(n\) independent trials are performed, each trial succeeding with probability \(p\). Let \(I_i\) be the indicator variable that the \(i\)-th trial succeeds. Total number of successes:

\[
X=I_1+\cdots+I_n.
\]

Each variable has:

\[
\mathbb{E}[I_i]=p,\qquad
\operatorname{Var}(I_i)=p(1-p).
\]

Because the trials are independent:

\[
\mathbb{E}[X]=np
\]

and:

\[
\boxed{\operatorname{Var}(X)=np(1-p).}
\]

This is the binomial distribution \(X\sim\operatorname{Binomial}(n,p)\).

### 14.1. Numerical example

An algorithm samples independently 100 times, each time selecting an event with probability \(p=0.2\). The number of occurrences has:

\[
\mathbb{E}[X]=100\cdot0.2=20,
\]

\[
\operatorname{Var}(X)=100\cdot0.2\cdot0.8=16,
\]

and:

\[
\sigma_X=\sqrt{16}=4.
\]

The expectation 20 gives the average number of occurrences; the standard deviation 4 describes the typical scale of variation under the squared-deviation measure. It does not claim the outcome always lies between 16 and 24.

## 15. Variance of running time

Let \(T\) be the running time of a randomized algorithm on an input chosen under a probabilistic model. Then:

- \(\mathbb{E}[T]\) is the expected running time.
- \(\operatorname{Var}(T)\) is the running-time variance.
- \(\sigma_T\) is the running-time standard deviation.

Two algorithms can have the same \(\mathbb{E}[T]=100\) time units yet:

- Algorithm A has variance near 0, its time almost always around 100.
- Algorithm B has large variance, often running very fast yet occasionally very slow.

If a service requirement sets a time limit \(L\), expectation does not directly tell the probability of exceeding the limit. Variance helps build a bound for:

\[
P(|T-\mathbb{E}[T]|\ge t).
\]

Even so, Chebyshev's bound can be quite loose. If the specific distribution is known or suitable independence assumptions hold, stronger concentration inequalities can be used.

## 16. Markov's inequality

For a non-negative random variable \(X\) and \(a>0\), Markov's inequality gives:

\[
\boxed{
P(X\ge a)\le\frac{\mathbb{E}[X]}{a}.
}
\]

This is a tail bound requiring only expectation, not variance.

For example, if the operation count \(T\) is non-negative and \(\mathbb{E}[T]=1000\), then:

\[
P(T\ge10000)\le\frac{1000}{10000}=0.1.
\]

The bound tells us the probability of exceeding 10,000 is no greater than 10% under the model, though the actual probability may be much smaller.

Markov does not require independent trials. The key conditions are that the random variable is non-negative and has finite expectation.

## 17. Chebyshev's inequality

If \(X\) has expectation \(\mu\) and finite variance \(\sigma^2\), for every \(t>0\):

\[
\boxed{
P(|X-\mu|\ge t)
\le\frac{\sigma^2}{t^2}.
}
\]

This is Chebyshev's inequality. It gives a bound on the probability that \(X\) deviates from its expectation by at least \(t\) units.

Written in multiples of standard deviation, for \(k>0\):

\[
\boxed{
P(|X-\mu|\ge k\sigma)\le\frac{1}{k^2}.
}
\]

For example, the probability a variable deviates from its expectation by at least 3 standard deviations does not exceed \(1/9\), if the finite-variance assumptions are satisfied.

Chebyshev applies to any distribution with finite variance, including skewed or heavy-tailed distributions. In return, the bound is usually not as sharp as concentration bounds that require stronger assumptions.

## 18. Deriving Chebyshev from Markov

Consider the non-negative random variable:

\[
Y=(X-\mu)^2.
\]

We have:

\[
P(|X-\mu|\ge t)
=P((X-\mu)^2\ge t^2).
\]

Applying Markov to \(Y\):

\[
\begin{aligned}
P((X-\mu)^2\ge t^2)
&\le\frac{\mathbb{E}[(X-\mu)^2]}{t^2}\\
&=\frac{\operatorname{Var}(X)}{t^2}.
\end{aligned}
\]

It follows that:

\[
P(|X-\mu|\ge t)\le\frac{\sigma^2}{t^2}.
\]

The argument shows how variance can be used to turn information about dispersion into a probabilistic tail bound.

## 19. Example using Chebyshev to evaluate operation count

Suppose the running time \(T\) of a randomized algorithm satisfies:

\[
\mathbb{E}[T]=500,\qquad
\operatorname{Var}(T)=400.
\]

Standard deviation:

\[
\sigma_T=\sqrt{400}=20.
\]

We want to bound the probability that the running time deviates from the expectation by at least 60:

\[
\begin{aligned}
P(|T-500|\ge60)
&\le\frac{400}{60^2}\\
&=\frac{1}{9}.
\end{aligned}
\]

Therefore the probability that the running time lies in the open interval \((440,560)\) is at least \(8/9\), by Chebyshev's bound.

This is a guarantee under the probability model, not a commitment for every single run. If the requirement is only \(T\ge560\), this event is part of the event \(|T-500|\ge60\), so it also has upper bound \(1/9\), though a one-sided bound can improve this when additional information is available.

## 20. Cantelli's one-sided inequality

When caring only about the variable exceeding the expectation on one side, Cantelli's inequality gives the bound:

\[
\boxed{
P(X-\mu\ge t)
\le\frac{\sigma^2}{\sigma^2+t^2}
}
\]

for \(t>0\) and finite variance.

Similarly:

\[
P(\mu-X\ge t)
\le\frac{\sigma^2}{\sigma^2+t^2}.
\]

Cantelli is usually tighter than Chebyshev for one side because it considers only one direction of deviation. It still does not require a normal distribution or independence among components of \(X\); only finite variance is needed.

In running-time evaluation, if the only concern is the risk of exceeding a time threshold \(L=\mu+t\), a one-sided bound can be more appropriate than the two-sided Chebyshev bound.

## 21. Concentration inequalities for sums of independent variables

When a quantity is the sum of many independent and bounded variables, we can often use bounds stronger than Chebyshev. One example is the Chernoff inequality.

Suppose \(X_1,\ldots,X_n\) are independent Bernoulli variables, \(X=\sum_iX_i\), and \(\mu=\mathbb{E}[X]\). For \(0<\delta\le1\), one form of the Chernoff bound is:

\[
P(X\ge(1+\delta)\mu)
\le \exp\left(-\frac{\mu\delta^2}{3}\right).
\]

For \(0<\delta<1\), the lower-tail bound is usually written:

\[
P(X\le(1-\delta)\mu)
\le \exp\left(-\frac{\mu\delta^2}{2}\right).
\]

Specific constants depend on the theorem form and assumptions. What matters is that Chernoff exploits the structure of a sum of independent variables, so it can make large-deviation probabilities decay exponentially.

This formula cannot be applied merely because a quantity has known expectation and variance. One must identify the component variables accurately and check the independence or dependence conditions required by that version of the theorem.

## 22. Variance and sums of indicator variables in algorithms

Many algorithmic quantities can be expressed as sums of indicator variables:

- Number of elements chosen in a sample.
- Number of sampled edges.
- Number of keys landing in a hash region.
- Number of comparisons satisfying a condition.
- Number of tasks completed before a milestone.

Suppose:

\[
X=\sum_{i=1}^{n}I_i.
\]

We always have:

\[
\mathbb{E}[X]=\sum_i p_i,
\]

with \(p_i=P(I_i=1)\). Variance:

\[
\operatorname{Var}(X)
=\sum_i p_i(1-p_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j).
\]

If the events are pairwise independent, the covariance term equals 0. If events are mutually exclusive or tend to occur together, covariance can be negative or positive and alter the total variance.

For example, when sampling without replacement, indicator variables usually depend on one another: choosing one element reduces the chance of choosing another. One cannot use the variance formula of a sum of independent Bernoullis without adjusting for that dependence.

## 23. Example: number of collisions in a group of hashes

Suppose \(n\) keys are mapped independently and uniformly into \(M\) hash slots. For each pair of keys \(i<j\), set:

\[
I_{ij}=
\begin{cases}
1,&\text{if both keys hash to the same slot},\\
0,&\text{if different slots}.
\end{cases}
\]

Number of colliding pairs:

\[
X=\sum_{1\le i<j\le n}I_{ij}.
\]

For one pair of keys:

\[
P(I_{ij}=1)=\frac1M.
\]

By linearity of expectation:

\[
\boxed{
\mathbb{E}[X]=\binom{n}{2}\frac1M.
}
\]

To compute the variance, we must examine the covariance between indicator variables. For two disjoint pairs of keys, the collision events are independent if the hash positions of individual keys are independent. For two pairs sharing one key, such as \((i,j)\) and \((i,k)\), the probability both collide is:

\[
P(h(i)=h(j)=h(k))=\frac1{M^2}.
\]

In this model, the product of individual probabilities is also \(1/M^2\), so the covariance of two pair indicators sharing one key equals 0. Hence these collision indicators are pairwise uncorrelated, even though they are not all mutually independent in larger groups.

Since total variance requires only pairwise covariances, we have:

\[
\operatorname{Var}(X)
=\binom{n}{2}\frac1M\left(1-\frac1M\right).
\]

This example illustrates two points: the expectation of a sum is easy to compute using indicator variables; variance requires checking relationships between each pair of events rather than automatically assuming all variables are independent.

## 24. Variance can be large even when an event's probability is rare

A variable may usually take small values yet occasionally take a very large value. Then the expectation can be moderate while the variance is large due to squaring deviations.

For example, with \(0<p<1\), set:

\[
X=
\begin{cases}
0,&\text{with probability }1-p,\\
L,&\text{with probability }p.
\end{cases}
\]

We have:

\[
\mathbb{E}[X]=pL.
\]

Variance:

\[
\begin{aligned}
\operatorname{Var}(X)
&=pL^2-(pL)^2\\
&=p(1-p)L^2.
\end{aligned}
\]

When \(L\) is very large, variance can be large even when \(p\) is small. This is a simple model for an algorithm that usually runs fast yet occasionally hits a costly case.

In real systems, tail cases can matter more than the average value if they cause deadline misses or resource exhaustion. Therefore, when evaluating performance, also report quantiles or threshold-exceedance probabilities if data and models permit.

## 25. Distinguishing variance, second moment, and dispersion

The \(k\)-th moment about the origin is usually defined as:

\[
\mathbb{E}[X^k].
\]

The second moment about the expectation is:

\[
\mathbb{E}[(X-\mu)^2]=\operatorname{Var}(X).
\]

Related quantities:

| Quantity | Formula | Meaning |
|---|---|---|
| Expectation | \(\mathbb{E}[X]\) | Center location by mean |
| Second moment | \(\mathbb{E}[X^2]\) | Squared magnitude around 0 |
| Variance | \(\mathbb{E}[X^2]-\mathbb{E}[X]^2\) | Squared dispersion around expectation |
| Standard deviation | \(\sqrt{\operatorname{Var}(X)}\) | Dispersion scale in original units |
| Mean absolute deviation | \(\mathbb{E}[|X-\mu|]\) | Unsquared average deviation |

Variance emphasizes large deviations because they are squared. A very large outlier can strongly affect variance. Mean absolute deviation emphasizes large outliers less, though it has different algebraic properties.

## 26. Coefficient of variation

When wanting to compare relative dispersion between two quantities with different scales, one can use the coefficient of variation:

\[
\boxed{\operatorname{CV}(X)=\frac{\sigma_X}{|\mathbb{E}[X]|}}
\]

when the expectation is nonzero.

The coefficient of variation is dimensionless. For example, two algorithms have average running times of 10 ms and 100 ms respectively; corresponding standard deviations are 2 ms and 10 ms. Coefficients of variation:

\[
\operatorname{CV}_A=0.2,\qquad
\operatorname{CV}_B=0.1.
\]

Algorithm B is slower on average yet has lower relative variation. This metric is useful in some comparisons, though it is unstable when expectation is near 0 and does not replace tail analysis.

## 27. Variance of empirically measured data

When running an algorithm multiple times, we usually observe \(n\) values:

\[
x_1,x_2,\ldots,x_n.
\]

Sample mean:

\[
\bar{x}=\frac1n\sum_{i=1}^{n}x_i.
\]

If \(x_1,\ldots,x_n\) is an independent identically distributed sample from a population with finite variance, the unbiased sample variance commonly used is:

\[
\boxed{
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
}
\]

for \(n\ge2\). The denominator \(n-1\) corrects for using the data itself to estimate the population mean under the i.i.d. sampling assumption. If measurements are dependent or come from different distributions, this formula is not automatically an unbiased estimator. If merely describing the dispersion of the observed dataset itself and treating it as the entire population, denominator \(n\) may be used; state the convention clearly.

Sample standard deviation is:

\[
s=\sqrt{s^2}.
\]

In performance measurement:

- Repeat the same workload to observe variation due to the system or algorithm randomness.
- Keep measurement conditions fixed when the goal is comparing two versions.
- State clearly the number of runs, how warm-ups are excluded, and how outliers are handled.
- Do not treat runs as independent if they share state, cache, or resources with sequential effects.

Sample variance describes the collected measurements; it does not automatically prove probability bounds for all future runs. Statistical inference requires additional assumptions about sampling and distributions.

## 28. Numerical error when computing variance

The formula:

\[
\operatorname{Var}(X)=\mathbb{E}[X^2]-\mathbb{E}[X]^2
\]

is algebraically convenient yet can lose precision in floating-point arithmetic if the two terms are very large and close together. This is catastrophic cancellation.

For empirically measured data, directly computing the sum of squared deviations around the sample mean is usually easier to keep accurate:

\[
s^2=\frac{1}{n-1}\sum_i(x_i-\bar{x})^2.
\]

In large data streams, one can use an online algorithm updating the mean and sum of squared deviations per sample to avoid storing all data. Use a numerically stable formula; do not merely sum \(x_i^2\) and subtract the square of the sum when values have large magnitude and small dispersion.

## 29. When is variance finite?

The definition of variance requires a finite second moment:

\[
\mathbb{E}[X^2]<\infty.
\]

A variable can have finite expectation yet infinite variance. In that case:

- Expectation can still be used to describe the mean.
- Chebyshev cannot be applied with a finite variance.
- Conclusions based on standard deviation have no meaning under the usual definition.

In running-time models, tail distributions must be examined. If running time is very heavy-tailed, variance may be infinite or dominated by extremely rare events. In that case, median, quantiles, or other bounds may describe typical behavior more suitably.

## 30. Independence assumptions to check

Before adding component variances, determine:

1. Are the variables independent or only uncorrelated?
2. Do they have the same distribution or only the same expectation?
3. Are there conditions causing an earlier variable's outcome to affect a later one?
4. Is sampling with replacement or without replacement?
5. Does the algorithm use a shared random source for multiple decisions?

For example, accesses in a workload can be dependent because cache state changes after each access. Having accesses sent under the same marginal distribution is not enough to conclude the corresponding indicator variables are independent.

If independence cannot be proven, retain the covariance terms or use an inequality suitable for the known dependence structure.

## 31. Choosing an analysis tool

| Available information | Tool to consider | Conclusions that can be drawn |
|---|---|---|
| Only know non-negative variable and expectation | Markov | Bound on threshold-exceedance probability |
| Know expectation and finite variance | Chebyshev | Two-sided bound around expectation |
| Care only about one-sided deviation | Cantelli | One-sided probability bound |
| Sum of independent Bernoulli variables | Chernoff | Usually stronger concentration bound |
| Multiple dependent components | Covariance formula | Exact total variance or bound |
| Repeated-run data | Sample variance and quantiles | Description of observed variability |

No single inequality fits every situation. Choose the tool according to the information actually proven or measured.

## 32. Common mistakes

- **Confusing variance with standard deviation.** Variance has squared units; standard deviation is the square root and has original units.
- **Using \(\mathbb{E}[X^2]\) instead of variance.** One must subtract \((\mathbb{E}[X])^2\).
- **Thinking variance always adds.** For the sum of two variables, twice the covariance must be added.
- **Inferring independence from zero covariance.** Uncorrelatedness does not imply independence in general.
- **Using the binomial formula when trials are dependent.** Check the independence condition.
- **Interpreting standard deviation as an absolute limit.** Standard deviation does not guarantee every value lies within a fixed interval.
- **Using Chebyshev without finite variance.** The second-moment condition must be satisfied.
- **Applying Chernoff to any variable with an expectation.** Assumptions on a sum of independent variables or theorem-permitted dependence are required.
- **Ignoring variability when reporting only average time.** Two systems with the same mean can have very different threshold-exceedance risks.
- **Treating sample variance as a guarantee for all runs.** Empirical data requires a sampling model and statistical assumptions for inference.
- **Computing variance by subtracting two large nearly equal numbers without considering numerical error.** Significant precision loss can occur.
- **Forgetting units.** Scaling by factor \(a\) scales variance by \(a^2\) and standard deviation by \(|a|\).

## 33. Workflow for analyzing dispersion of an algorithmic quantity

When a cost quantity \(X\) is random, proceed in order:

1. Specify \(X\) accurately: time, number of comparisons, number of collisions, or memory amount.
2. State the source of randomness and probability model.
3. Compute expectation \(\mu=\mathbb{E}[X]\).
4. Compute the second moment or express \(X\) as a sum of indicator variables.
5. If \(X\) is a sum, compute each component's variance and all necessary covariances.
6. Drop covariance terms only after proving they equal 0.
7. Compute \(\sigma=\sqrt{\operatorname{Var}(X)}\) to interpret in original units.
8. Choose Markov, Chebyshev, Cantelli, or Chernoff according to available assumptions.
9. Distinguish expectation, dispersion, tail bounds, and worst-case results.
10. If using empirical data, state the number of runs, sampling method, and variance convention.

## 34. Self-check

**Question 1.** How is the variance of \(X\) defined?

**Answer:** \(\operatorname{Var}(X)=\mathbb{E}[(X-\mathbb{E}[X])^2]\), i.e., the expectation of the squared deviation from the expectation.

**Question 2.** What quantity does \(\mathbb{E}[X^2]-(\mathbb{E}[X])^2\) compute?

**Answer:** Variance. It equals the second moment about the origin minus the square of the expectation.

**Question 3.** What is the variance of \(a+bX\)?

**Answer:** \(b^2\operatorname{Var}(X)\). Adding a constant does not change variance; multiplying the variable by \(b\) multiplies variance by \(b^2\).

**Question 4.** When does the variance of the sum of two variables equal the sum of their variances?

**Answer:** When the covariance equals 0; independence is a sufficient condition for that to occur.

**Question 5.** What does Chebyshev's inequality state?

**Answer:** With finite variance, \(P(|X-\mu|\ge t)\le\operatorname{Var}(X)/t^2\), i.e., a bound on the probability that the variable deviates from its expectation by at least \(t\).

**Question 6.** Why can Chernoff not be used solely from information about expectation and variance?

**Answer:** The Chernoff forms presented in the lesson require the structure of a sum of independent variables and appropriate distributional conditions; knowing only two moments is insufficient to apply them.

**Question 7.** If time units are changed from seconds to milliseconds, how does variance change?

**Answer:** Time values multiply by 1,000, so variance multiplies by \(1,000^2\), while standard deviation multiplies by 1,000.

---

Expectation describes the central location of a random quantity, while variance measures squared dispersion around the expectation and standard deviation brings dispersion back to the original units. When analyzing a sum of multiple components, covariances must be included; only when variables are independent or have zero covariance can individual variances be summed directly. Markov uses expectation to bound threshold-exceedance probability, Chebyshev uses variance to bound two-sided deviations, while bounds like Cantelli and Chernoff must be chosen according to deviation direction and specific probability assumptions. In algorithm analysis, these quantities help distinguish average performance from stability and tail risk, while reminding us to state the random model clearly before drawing conclusions.
