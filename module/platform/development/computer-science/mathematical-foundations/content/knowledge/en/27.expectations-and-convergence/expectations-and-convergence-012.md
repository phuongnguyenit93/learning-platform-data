# Law of large numbers and sample-mean behavior

When measuring the response time of a service, running a randomized simulation, or checking system reliability, each observation may yield a different result. One run takes 80 ms, another takes 110 ms; one trial may succeed, the next may fail. Although individual results fluctuate, the average of many observations typically becomes more stable and approaches the model's expected value.

The **law of large numbers** (LLN) describes this phenomenon. As the number of observations increases, the sample mean converges to the expectation of the random variable under suitable conditions. The law of large numbers is the foundation for using empirical data to estimate theoretical quantities, evaluating randomized algorithms, and explaining why simulations require sufficiently many runs.

## 1. From individual observations to the sample mean

Suppose we perform a random measurement multiple times. Let:

\[
X_1,X_2,\ldots,X_n
\]

be the values obtained. The **sample mean** after \(n\) observations is defined as:

\[
\boxed{
\overline X_n=\frac{X_1+X_2+\cdots+X_n}{n}
}
\]

For example, the response times (ms) of five requests are:

\[
80,\ 100,\ 90,\ 110,\ 120.
\]

The sample mean:

\[
\overline X_5
=\frac{80+100+90+110+120}{5}
=100\text{ ms}.
\]

The sample mean summarizes the central location of the observations. It does not convey the full dispersion: two datasets can have the same mean of 100 ms while one is concentrated around 100 ms and the other has many very small and very large values.

### 1.1. Expectation of each observation

Suppose each \(X_i\) has the same finite expectation:

\[
E[X_i]=\mu.
\]

The expectation \(\mu\) is the mean under the probability model. It is computed from the distribution of the random variable, not from a specific sample.

By linearity of expectation:

\[
\begin{aligned}
E[\overline X_n]
&=E\left[\frac1n\sum_{i=1}^nX_i\right]\\
&=\frac1n\sum_{i=1}^nE[X_i]\\
&=\frac1n(n\mu)\\
&=\mu.
\end{aligned}
\]

Therefore, the sample mean is an unbiased estimator of the expectation \(\mu\), provided the expectations exist and are equal. This result does not require the assumption of independence.

### 1.2. The sample mean is not a single individual result

Each observation \(X_i\) may lie far from \(\mu\). The sample mean combines many observations so fluctuations tend to cancel out under the conditions of the law of large numbers.

One should not think that:

- Every individual observation will approach \(\mu\).
- The sample mean always equals \(\mu\) after a fixed number of trials.
- The sample mean must get closer to \(\mu\) monotonically after every added data point.

The law of large numbers is a statement about the limiting behavior of the mean as the number of observations grows.

## 2. Common assumptions

A standard model for stating the law of large numbers is a sequence of independent and identically distributed (i.i.d.) random variables:

\[
X_1,X_2,\ldots
\]

The conditions include:

1. **Independence:** the outcome of one observation does not change the distribution of other observations.
2. **Identically distributed:** each \(X_i\) has the same probability distribution.
3. **Finite expectation:** \(\mu=E[X_i]\) exists.

Depending on the version of the law of large numbers, moment conditions may vary. The weak version with the Chebyshev proof below assumes finite variance. A standard form of the strong law requires \(E[|X_i|]<\infty\).

In applications, one must check the data collection mechanism. For instance, consecutive response-time measurements may be dependent due to system load, caching, network connections, or server state. In such cases the i.i.d. assumption may be inappropriate.

## 3. Weak law of large numbers

The **weak law of large numbers** (WLLN) states that the sample mean converges to the expectation in probability.

Suppose \(X_1,X_2,\ldots\) are independent, identically distributed, with:

\[
E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Then, for every \(\varepsilon>0\):

\[
\boxed{
\lim_{n\to\infty}
P\left(|\overline X_n-\mu|\ge\varepsilon\right)=0.
}
\]

Notation for convergence in probability:

\[
\boxed{\overline X_n\xrightarrow{P}\mu}.
\]

Meaning: for a fixed deviation \(\varepsilon\), the probability that the sample mean deviates from the expectation by at least \(\varepsilon\) tends to 0 as the number of observations increases.

### 3.1. Interpretation in plain language

If we collect more and more i.i.d. observations with finite expectation, the likelihood that the sample mean lies a noticeable distance away from the expectation becomes smaller and smaller.

For example, if the probability that a request succeeds is \(p\), the proportion of successes in \(n\) independent requests will tend to be close to \(p\) when \(n\) is large.

The law of large numbers does not predict exactly what the mean of a finite sample will be. It describes how the probability of large deviations decreases in the limit.

## 4. Proving the weak law of large numbers via Chebyshev's inequality

We have:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i.
\]

Since the \(X_i\) are independent and share variance \(\sigma^2\):

\[
\begin{aligned}
\operatorname{Var}(\overline X_n)
&=\operatorname{Var}\left(\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac1{n^2}\cdot n\sigma^2\\
&=\boxed{\frac{\sigma^2}{n}}.
\end{aligned}
\]

In the second step, the covariances are 0 because the variables are independent.

Chebyshev's inequality for a random variable with finite variance:

\[
P(|Y-E[Y]|\ge\varepsilon)
\le\frac{\operatorname{Var}(Y)}{\varepsilon^2}.
\]

Applying this with \(Y=\overline X_n\), along with \(E[\overline X_n]=\mu\):

\[
\begin{aligned}
P(|\overline X_n-\mu|\ge\varepsilon)
&\le
\frac{\operatorname{Var}(\overline X_n)}{\varepsilon^2}\\
&=\frac{\sigma^2}{n\varepsilon^2}.
\end{aligned}
\]

With \(\sigma^2\) and \(\varepsilon>0\) fixed:

\[
\lim_{n\to\infty}\frac{\sigma^2}{n\varepsilon^2}=0.
\]

Since probability is always nonnegative, we conclude:

\[
\boxed{
\lim_{n\to\infty}
P(|\overline X_n-\mu|\ge\varepsilon)=0.
}
\]

That is the weak law of large numbers in the i.i.d. case with finite variance.

## 5. Rate of decay of deviation under the Chebyshev bound

The bound just proved gives us:

\[
\boxed{
P(|\overline X_n-\mu|\ge\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2}.
}
\]

For a fixed allowable deviation \(\varepsilon\), the upper bound decreases as \(1/n\). If we want the probability bound of deviation to be at most \(\delta\), we can choose \(n\) satisfying:

\[
\frac{\sigma^2}{n\varepsilon^2}\le\delta.
\]

This yields the sufficient condition:

\[
\boxed{
n\ge\frac{\sigma^2}{\delta\varepsilon^2}.
}
\]

This is a conservative bound because Chebyshev's inequality is not always tight. It gives a general guarantee when variance is known, not necessarily the smallest sample size needed in practice.

### 5.1. Example of computing sample size from the bound

Suppose the standard deviation of a measurement is \(\sigma=10\), and we want:

\[
P(|\overline X_n-\mu|\ge2)\le0.05.
\]

By Chebyshev, we need:

\[
n\ge\frac{10^2}{0.05\cdot2^2}
=\frac{100}{0.2}=500.
\]

Thus \(n=500\) is a sufficient choice so that the Chebyshev bound does not exceed 0.05. This does not mean 500 is the minimum sample size, nor does it mean the actual probability is exactly 0.05.

## 6. Example: success proportion as a Bernoulli sample mean

Suppose a request has success probability \(p\). Set:

\[
X_i=
\begin{cases}
1,&\text{request }i\text{ succeeds},\\
0,&\text{request }i\text{ fails}.
\end{cases}
\]

If the trials are independent with the same success probability \(p\), then:

\[
X_i\sim\operatorname{Bernoulli}(p).
\]

The sample mean:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i
\]

is precisely the proportion of successful requests in \(n\) trials.

We have:

\[
E[X_i]=p,\qquad
\operatorname{Var}(X_i)=p(1-p).
\]

Therefore:

\[
E[\overline X_n]=p,
\qquad
\operatorname{Var}(\overline X_n)=\frac{p(1-p)}n.
\]

By the law of large numbers:

\[
\boxed{\overline X_n\xrightarrow{P}p}.
\]

The empirical success proportion approaches the success probability \(p\) as the number of trials increases.

### 6.1. Numerical example

Suppose the success probability is \(p=0.6\). With \(n=1000\) trials:

\[
E[\overline X_{1000}]=0.6,
\]

and:

\[
\operatorname{Var}(\overline X_{1000})
=\frac{0.6\cdot0.4}{1000}
=0.00024.
\]

The standard deviation of the sample proportion:

\[
\sqrt{0.00024}\approx0.0155.
\]

By Chebyshev:

\[
\begin{aligned}
P(|\overline X_{1000}-0.6|\ge0.05)
&\le\frac{0.00024}{0.05^2}\\
&=0.096.
\end{aligned}
\]

The bound 0.096 guarantees that the probability of a deviation of at least 0.05 does not exceed 9.6%. This is an upper bound, not the exact probability value.

## 7. Strong law of large numbers

The **strong law of large numbers** (SLLN) provides a stronger conclusion than the weak law. For a sequence \(X_1,X_2,\ldots\) that is independent, identically distributed, and has finite absolute expectation:

\[
E[|X_1|]<\infty,\qquad E[X_1]=\mu,
\]

then:

\[
\boxed{
P\left(
\lim_{n\to\infty}\overline X_n=\mu
\right)=1.
}
\]

Notation:

\[
\boxed{\overline X_n\xrightarrow{\text{a.s.}}\mu}.
\]

“Almost surely” (a.s.) means the set of outcome sequences where the sample mean fails to converge to \(\mu\) has probability 0.

### 7.1. Difference between convergence in probability and almost sure convergence

- **Convergence in probability:** for each fixed deviation \(\varepsilon>0\), the probability that the sample mean lies outside the interval \((\mu-\varepsilon,\mu+\varepsilon)\) tends to 0.
- **Almost sure convergence:** with probability 1, an infinite sequence of trials has a sample mean that actually converges to \(\mu\).

Almost sure convergence implies convergence in probability. The converse does not hold in general without additional conditions.

The strong law speaks about the behavior of almost every infinite sequence of observations; the weak law speaks about the probability of deviation at each sample size \(n\).

## 8. Why does the sample mean become more stable?

Suppose observations are independent with common finite variance \(\sigma^2\). The variance of the sample mean is:

\[
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}.
\]

As \(n\) increases, the variance decreases. The standard deviation of the sample mean is:

\[
\operatorname{SD}(\overline X_n)=\frac{\sigma}{\sqrt n}.
\]

This shows that:

- Increasing the sample size by 4x reduces the standard deviation of the mean by half.
- Increasing the sample size by 100x reduces the standard deviation to one-tenth.
- To halve the standard deviation, one typically needs to increase the sample size by 4x.

These relationships assume independent observations with the same finite variance. They describe the dispersion of the sample mean, and do not guarantee that each new sample will be closer to the expectation than the previous one.

## 9. Law of large numbers and the central limit theorem

The law of large numbers is often studied alongside the **central limit theorem** (CLT), but the two results answer different questions.

| Aspect | Law of large numbers | Central limit theorem |
|---|---|---|
| Question | Where does the sample mean tend to? | In what shape does the sample mean fluctuate around the expectation? |
| Typical conclusion | \(\overline X_n\to\mu\) | \(\frac{\overline X_n-\mu}{\sigma/\sqrt n}\) is approximately standard normal |
| Meaning | Guarantees stability as sample size grows | Describes the approximate distribution of the standardized error |
| Application | Estimating the mean from data | Approximating probabilities, standard errors, and confidence intervals |

For i.i.d. variables with expectation \(\mu\) and finite variance \(\sigma^2>0\), the classical CLT states:

\[
\frac{\sum_{i=1}^{n}X_i-n\mu}{\sigma\sqrt n}
\xrightarrow{d}N(0,1).
\]

Equivalently:

\[
\frac{\overline X_n-\mu}{\sigma/\sqrt n}
\xrightarrow{d}N(0,1).
\]

The law of large numbers states that the unstandardized deviation tends to 0; the CLT describes the approximate distribution of the deviation after dividing by the standard deviation \(\sigma/\sqrt n\).

## 10. Application in Monte Carlo simulation

The Monte Carlo method estimates a quantity using the average of random samples.

Suppose we need to compute:

\[
\mu=E[f(U)],
\]

where \(U\) is drawn from a known distribution. Generate independent samples:

\[
U_1,U_2,\ldots,U_n
\]

and compute:

\[
\boxed{
\widehat\mu_n=\frac1n\sum_{i=1}^{n}f(U_i).
}
\]

If \(f(U_i)\) has finite expectation and the samples are generated independently and identically distributed, the law of large numbers gives:

\[
\widehat\mu_n\xrightarrow{P}\mu
\]

(and under the conditions of the strong law, almost sure convergence).

For example, to estimate the probability that a random point falls into a region \(A\), set:

\[
X_i=\mathbf1_{\{U_i\in A\}}.
\]

Then:

\[
\widehat p_n=\frac1n\sum_{i=1}^{n}X_i
\]

is the sample proportion falling in \(A\), and converges to \(P(U\in A)\).

### 10.1. Monte Carlo pseudocode

~~~text
sum = 0
for i = 1 .. n:
    sample = draw_random_sample()
    sum += evaluate(sample)

estimate = sum / n
return estimate
~~~

The law of large numbers explains why this estimate can approach the expectation as the number of samples increases. It does not by itself tell what sample size is needed to achieve a specific error; obtaining finite-sample guarantees requires additional information about variance, bounds on the variable, or a concentration inequality.

## 11. Application in system performance measurement

Suppose we measure the response time of a service across many requests. Let \(X_i\) be the response time of the \(i\)-th request. If the observations share the same distribution and satisfy appropriate conditions, the sample mean:

\[
\overline X_n=\frac1n\sum_{i=1}^{n}X_i
\]

estimates the average response time of the model.

However, real-world performance data may be dependent:

- Requests arrive in bursts during a load spike.
- Caching changes the timing of subsequent requests.
- The server warms up or changes state.
- Background load changes over time.
- Measurements exhibit time-series trends.

If the data is strongly dependent, the variance formula \(\sigma^2/n\) no longer holds in general. The average may still converge under certain dependence conditions, but one must use a theorem suited to the data structure instead of mechanically applying the i.i.d. version.

## 12. What happens if the assumptions are not satisfied?

### 12.1. Dependent observations

If the \(X_i\) are dependent, we have:

\[
\operatorname{Var}(\overline X_n)
=\frac1{n^2}
\left(
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{i<j}\operatorname{Cov}(X_i,X_j)
\right).
\]

Covariances can cause the variance of the sample mean to decay slower than \(1/n\), or in some structures even prevent the mean from converging as expected.

### 12.2. Time-varying distributions

If \(E[X_i]\) varies with \(i\), the sample mean may approach the average of the expectations under an appropriate limit, rather than necessarily converging to a fixed value \(\mu\). For example, if a system changes configuration midway through measurement, data before and after the change are no longer identically distributed.

### 12.3. Non-finite expectation

Standard forms of the law of large numbers require suitable moment assumptions. If the expectation does not exist or is not finite, one cannot conclude that the sample mean converges to a finite expectation as in the statement above.

### 12.4. Rare outliers and heavy tails

Some distributions have very heavy tails. Finite data may not yet have observed extreme values, causing the sample mean to fluctuate strongly. Even though the strong law still applies when \(E[|X|]<\infty\), convergence can be slow and variance-based bounds cannot be used if the variance is infinite.

## 13. Finite-sample error guarantees for bounded data

If \(X_1,\ldots,X_n\) are independent, identically distributed, and always lie within the interval \([a,b]\), Hoeffding's inequality gives:

\[
P(|\overline X_n-\mu|\ge\varepsilon)
\le
2\exp\left(
-\frac{2n\varepsilon^2}{(b-a)^2}
\right).
\]

This bound decays exponentially in \(n\), stronger than Chebyshev's \(1/n\) bound in the case of bounded variables. It is useful when determining a sample size sufficient for the probability of exceeding an error threshold to be below a given level.

From:

\[
2\exp\left(
-\frac{2n\varepsilon^2}{(b-a)^2}
\right)\le\delta
\]

we can choose:

\[
\boxed{
n\ge\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac2\delta.
}
\]

This is a sufficient condition according to Hoeffding, not the minimum sample size. If variables are unbounded or data are not independent, this bound must not be applied without a replacement theorem.

## 14. How to read a sample-mean result

When reporting an average from data, one should state:

1. **Measured quantity:** what each \(X_i\) represents and in what unit.
2. **Sample size:** how many observations \(n\) there are.
3. **Sampling mechanism:** whether observations are independent and identically distributed.
4. **Sample mean:** the computed value \(\overline X_n\).
5. **Variability:** variance, standard deviation, or standard error if it can be reasonably estimated.
6. **Limitations:** assumptions, missing data, outliers, or changes over time.

Reporting only the mean without sample size and dispersion can cause readers to misjudge the reliability of the result.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming the sample mean equals the expectation for every sample | \(E[\overline X_n]=\mu\) is an identity for expectation, not for each observed value | Distinguish the expectation of an estimator from a sample value |
| Thinking every observation approaches the expectation | LLN is about the sample mean | Examine \(\overline X_n\), not individual \(X_i\) |
| Assuming the sample mean always gets closer steadily | Consecutive samples can still fluctuate | Understand convergence as a limiting property |
| Applying the \(\sigma^2/n\) bound when observations are dependent | The formula omits covariances | Check independence or compute covariances |
| Using the i.i.d. law for data with changing distributions | There is no longer a single fixed expectation | Model the change or split into phases |
| Confusing the law of large numbers with the central limit theorem | One theorem is about convergence to the expectation, the other about the distribution of standardized error | Identify the question being answered |
| Treating the Chebyshev bound as an exact probability | Chebyshev only gives an upper bound | Explicitly write \(\le\) and note its conservativeness |
| Assuming large sample size automatically removes all bias | Systematic bias or biased sampling does not disappear simply by increasing \(n\) | Design proper measurement and sampling |
| Using Hoeffding for unbounded data | The condition \(X_i\in[a,b]\) is not satisfied | Choose a bound suited to the distribution |
| Concluding every finite sample is close to the expectation | LLN is a limiting statement, not an absolute guarantee for each sample | Use probability bounds or confidence intervals for finite-sample assessment |

## 16. Self-check exercises

**Question 1.** Define the sample mean of \(X_1,\ldots,X_n\). If the variables share the same expectation \(\mu\), compute \(E[\overline X_n]\).

**Question 2.** State the weak law of large numbers using convergence in probability notation.

**Question 3.** If \(X_i\) are independent with common variance \(\sigma^2\), prove \(\operatorname{Var}(\overline X_n)=\sigma^2/n\).

**Question 4.** According to Chebyshev, what is the upper bound for \(P(|\overline X_n-\mu|\ge\varepsilon)\)?

**Question 5.** For Bernoulli variables with parameter \(p\), what quantity does the sample mean represent?

**Question 6.** State the difference between the weak law of large numbers and the strong law of large numbers.

**Question 7.** Why is independence across measurements important when using the variance formula \(\sigma^2/n\)?

**Question 8.** If observations are independent and lie in \([a,b]\), write the Hoeffding bound for the deviation of the sample mean.

### Suggested answers

1. \(\overline X_n=(1/n)\sum_{i=1}^nX_i\). By linearity, \(E[\overline X_n]=(1/n)\sum_i\mu=\mu\).
2. \(\overline X_n\xrightarrow{P}\mu\), meaning for every \(\varepsilon>0\), \(P(|\overline X_n-\mu|\ge\varepsilon)\to0\).
3. \(\operatorname{Var}(\overline X_n)=\operatorname{Var}((1/n)\sum_iX_i)=(1/n^2)\sum_i\sigma^2=\sigma^2/n\), since covariances equal 0.
4. \(P(|\overline X_n-\mu|\ge\varepsilon)\le\sigma^2/(n\varepsilon^2)\).
5. The proportion of successes in \(n\) Bernoulli trials.
6. The weak law is convergence in probability; the strong law is almost sure convergence.
7. Independence makes covariances equal to 0, allowing variances to be added directly.
8. \(P(|\overline X_n-\mu|\ge\varepsilon)\le2\exp(-2n\varepsilon^2/(b-a)^2)\).

## Conclusion

The sample mean \(\overline X_n\) is the average of \(n\) observations and has expectation \(\mu\) when the observations share the same finite expectation. The weak law of large numbers states that the sample mean converges to \(\mu\) in probability; the strong law states that convergence occurs almost surely under suitable conditions. For i.i.d. observations with finite variance, the variance of the sample mean decreases as \(\sigma^2/n\), and Chebyshev provides a bound on deviation probability. These results explain the basis of sample-based estimation and Monte Carlo simulation, while reminding us to verify independence, distribution stability, and dispersion before interpreting a mean value.
