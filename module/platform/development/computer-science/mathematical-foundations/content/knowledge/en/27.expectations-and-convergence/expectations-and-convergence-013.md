# Central limit theorem and applicability conditions

A random variable may have a very skewed distribution, many outliers, or a shape completely different from a normal distribution. Nevertheless, when we add many independent random variables or take the average of many observations, the distribution of the standardized sum often approaches a normal distribution under appropriate conditions. This phenomenon is described by the **Central Limit Theorem** (CLT).

The CLT is the foundation of many statistical methods: approximating the probability of a sum, constructing confidence intervals for the mean, approximating the binomial distribution, and assessing the error of simulation computations. However, the theorem does not say that the original data must be normally distributed, nor does it claim that every large sample gives a good approximation. We must check the assumptions on independence, variance, sampling structure, and rate of convergence.

This lesson states the classical CLT for independent and identically distributed variables, explains how to standardize, distinguishes the CLT from the law of large numbers, and then presents common sufficient conditions for non-identically distributed variables such as the Lindeberg and Lyapunov conditions. Finally, we apply the theorem to the sample mean, the binomial distribution, and problems in computer science.

## 1. Context: sum and average of random variables

Let \(X_1,X_2,\ldots,X_n\) be random variables. Two commonly studied quantities are the sum:

\[
S_n=X_1+X_2+\cdots+X_n
\]

and the sample mean:

\[
\overline X_n=\frac{S_n}{n}
=\frac1n\sum_{i=1}^{n}X_i
\]

If the \(X_i\) are independent and have the same expectation \(\mu\) and variance \(\sigma^2\), then:

\[
E[S_n]=n\mu,\qquad
\operatorname{Var}(S_n)=n\sigma^2
\]

and:

\[
E[\overline X_n]=\mu,\qquad
\operatorname{Var}(\overline X_n)=\frac{\sigma^2}{n}
\]

As \(n\) grows, the sample mean tends to concentrate around \(\mu\). The law of large numbers describes that concentration. The CLT goes further: it describes the shape of the distribution of the standardized deviation.

## 2. Standardizing the sum and the sample mean

A random variable with expectation \(\mu\) and standard deviation \(\sigma>0\) is standardized by subtracting the expectation and dividing by the standard deviation:

\[
Z=\frac{X-\mu}{\sigma}
\]

The standardized variable has expectation 0 and variance 1.

For the sum \(S_n\) of \(n\) independent and identically distributed variables with expectation \(\mu\) and variance \(\sigma^2\), the expectation of the sum is \(n\mu\) and the standard deviation is \(\sigma\sqrt n\). Therefore, the sum is standardized as:

\[
\boxed{
Z_n=\frac{S_n-n\mu}{\sigma\sqrt n}
}
\]

For the sample mean, we have the equivalent expression:

\[
\boxed{
\frac{\sqrt n(\overline X_n-\mu)}{\sigma}
}
\]

Both expressions describe the same quantity because \(S_n=n\overline X_n\).

Standardization is an essential step. If we only consider \(S_n\), its center and spread change with \(n\). After subtracting the expectation and dividing by the standard deviation, we obtain a quantity with a stable scale to compare against the standard normal distribution.

## 3. Classical Central Limit Theorem

**Theorem (Lindeberg–Lévy).** Let \(X_1,X_2,\ldots\) be independent and identically distributed random variables satisfying:

\[
E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2
\]

where \(\mu\) is finite and \(0<\sigma^2<\infty\). As \(n\to\infty\):

\[
\boxed{
\frac{S_n-n\mu}{\sigma\sqrt n}
\xrightarrow{d}N(0,1)
}
\]

Equivalently:

\[
\boxed{
\frac{\sqrt n(\overline X_n-\mu)}{\sigma}
\xrightarrow{d}N(0,1)
}
\]

The notation \(\xrightarrow{d}\) means **convergence in distribution**. It states that the cumulative distribution function of the standardized variable converges to the cumulative distribution function of the standard normal at every continuity point of the limiting distribution function.

The standard normal distribution \(N(0,1)\) has expectation 0, variance 1, and density:

\[
\phi(z)=\frac1{\sqrt{2\pi}}e^{-z^2/2}
\]

Its cumulative distribution function is denoted \(\Phi(z)\).

### What does the CLT state?

When \(n\) is sufficiently large, the distribution of the standardized sum or sample mean can be approximated by \(N(0,1)\). Therefore:

\[
S_n\ \text{approximately}\ N(n\mu,n\sigma^2)
\]

and:

\[
\overline X_n\ \text{approximately}\
N\left(\mu,\frac{\sigma^2}{n}\right)
\]

This is an approximate notation for distributions at large sample sizes; it does not mean that the finite-sample distributions are exactly normal.

### What does the CLT not state?

- It does not claim that each \(X_i\) has a normal distribution.
- It does not claim that the finite sum \(S_n\) has an exact normal distribution.
- It does not say that every fixed \(n\), even if large, gives an equally good approximation.
- It does not automatically apply when the observations are dependent or the variance is infinite.
- It does not tell us \(\mu,\sigma\) if we do not yet have information about them or have not estimated them.

## 4. Intuition: why does the normal shape appear?

Each \(X_i\) contributes a part to the sum. When the contributions are independent, no single variable dominates the entire sum, and the variance is finite, the effects of many small components combine together. After centering and standardizing, the shape of the distribution of the sum gradually approaches the normal curve.

This can be visualized as:

~~~text
Phân phối của từng quan sát:       Phân phối của trung bình nhiều quan sát:

       ____                                  __
   ___/    \__                           ___/  \___
__/           \___                    __/          \__
   có thể lệch                           gần hình chuông
~~~

This is intuition, not a proof. How close it is to normal depends on the underlying distribution, the sample size, and the conditions of the theorem.

## 5. Example 1: sum of die rolls

Let \(X_i\) be the number of dots appearing on the \(i\)-th roll of a fair die. The rolls are independent and identically uniformly distributed on \(\{1,2,3,4,5,6\}\).

Expectation:

\[
\mu=E[X_i]=\frac{1+2+3+4+5+6}{6}=3.5
\]

Variance:

\[
\begin{aligned}
\sigma^2
&=E[X_i^2]-\mu^2\\
&=\frac{1^2+2^2+3^2+4^2+5^2+6^2}{6}-3.5^2\\
&=\frac{91}{6}-\frac{49}{4}\\
&=\frac{35}{12}
\end{aligned}
\]

With \(n\) rolls, the sum \(S_n\) has:

\[
E[S_n]=3.5n,\qquad
\operatorname{Var}(S_n)=\frac{35n}{12}
\]

By the CLT:

\[
\frac{S_n-3.5n}{\sqrt{35n/12}}
\xrightarrow{d}N(0,1)
\]

When \(n\) is sufficiently large, we can use the normal distribution to approximate the probability that the sum of dots lies in an interval.

A notable point: each roll takes only six discrete values, so \(X_i\) is not normally distributed. The nearly normal shape emerges in the standardized sum as the number of rolls increases.

## 6. Example 2: average processing time

Suppose the processing times \(X_i\) of requests are independent and identically distributed, with:

\[
E[X_i]=\mu=40\text{ ms}
\]

\[
\sigma=12\text{ ms}
\]

Take \(n=64\) requests. The sample mean has expectation 40 ms and standard error:

\[
\operatorname{SE}(\overline X)
=\frac{\sigma}{\sqrt n}
=\frac{12}{8}=1.5\text{ ms}
\]

By the CLT approximation:

\[
\overline X\approx N(40,1.5^2)
\]

We want to compute the probability that the sample mean lies between 37 and 43 ms:

\[
\begin{aligned}
P(37\le\overline X\le43)
&\approx P\left(
\frac{37-40}{1.5}\le Z\le
\frac{43-40}{1.5}\right)\\
&=P(-2\le Z\le2)\\
&=\Phi(2)-\Phi(-2)\\
&\approx\boxed{0.9545}
\end{aligned}
\]

Thus the probability is approximately 95.45%, under the stated model and assumptions.

The CLT applies to the average of 64 observations; it does not claim that the processing time of each individual request is normally distributed.

## 7. Assumptions of the classical CLT

To apply the Lindeberg–Lévy theorem, the following conditions must be checked.

### Independence

The variables \(X_1,\ldots,X_n\) must be independent. Knowing the outcome of one observation must not alter the conditional distribution of the other observations under the model assumptions.

Independence may be reasonable when trials are generated separately. However, time-series data, consecutive requests from the same user, or measurements on the same device often have dependence.

### Identical distribution

The variables must have the same distribution, hence the same expectation \(\mu\) and variance \(\sigma^2\). This is an assumption of the classical version.

If the data come from different groups, different times, or sources with different generating mechanisms, the identical-distribution condition may fail. In that case, a more general version of the CLT or a different model is needed.

### Finite expectation

\[
E[|X_i|]<\infty
\]

This condition ensures that the expectation is defined in the usual sense.

### Finite and positive variance

\[
0<\operatorname{Var}(X_i)=\sigma^2<\infty
\]

Finite variance is a crucial assumption. If a distribution has tails too heavy resulting in infinite variance, the classical CLT may not apply; the limit may belong to another family of stable distributions.

### Sufficiently large sample size

The CLT is a limiting result as \(n\to\infty\). For a finite sample, the approximation quality depends on the underlying distribution. There is no single threshold \(n\) that guarantees a good approximation for every distribution.

## 8. Non-identically distributed variables: the Lindeberg condition

In many applications, the variables are independent but not identically distributed. Let:

\[
E[X_i]=\mu_i,\qquad
\operatorname{Var}(X_i)=\sigma_i^2
\]

and set:

\[
s_n^2=\sum_{i=1}^{n}\sigma_i^2
\]

If \(s_n^2>0\), the standardized sum is:

\[
Z_n=\frac{\sum_{i=1}^{n}(X_i-\mu_i)}{s_n}
\]

A standard sufficient condition for \(Z_n\) to converge in distribution to \(N(0,1)\) is the **Lindeberg condition**:

\[
\boxed{
\forall\varepsilon>0:\quad
\frac1{s_n^2}
\sum_{i=1}^{n}
E\left[
(X_i-\mu_i)^2
\mathbf 1_{\{|X_i-\mu_i|>\varepsilon s_n\}}
\right]\longrightarrow0
}
\]

where \(\mathbf 1_A\) is the indicator function, equal to 1 if event \(A\) occurs and 0 otherwise.

### Meaning of the condition

The Lindeberg condition controls the contribution of deviations that are too large relative to the total standard deviation \(s_n\). The total variance must not be overly concentrated in rare events of extreme magnitude.

Intuitively, the sum must be formed from many sufficiently small contributions; a small number of observations must not be allowed to dominate the entire fluctuation of the sum.

In the framework of triangular arrays of independent variables under the condition that no single component dominates, the Lindeberg condition leads to the standard CLT. This is a more general version than the classical CLT.

## 9. Lyapunov condition

The **Lyapunov** condition is another sufficient condition, often easier to verify in problems with higher-order moments.

Suppose the \(X_i\) are independent with expectations \(\mu_i\), variances \(\sigma_i^2\), and there exists \(\delta>0\) such that the \((2+\delta)\)-th moment is finite. If:

\[
\boxed{
\frac1{s_n^{2+\delta}}
\sum_{i=1}^{n}
E[|X_i-\mu_i|^{2+\delta}]
\longrightarrow0
}
\]

then:

\[
\frac{\sum_{i=1}^{n}(X_i-\mu_i)}{s_n}
\xrightarrow{d}N(0,1)
\]

The Lyapunov condition is stronger than the Lindeberg condition in the sense that Lyapunov implies Lindeberg in the appropriate setting. Therefore, if Lyapunov can be verified, the corresponding CLT can be used; if Lyapunov does not hold, that does not automatically mean the CLT fails.

### Identically distributed case

If the \(X_i\) are independent and identically distributed and have a finite absolute \((2+\delta)\)-th moment, the Lyapunov condition is satisfied as \(n\) increases. This is one way to prove the CLT for a class of distributions with higher-order moments.

Not every distribution with finite variance has a finite \((2+\delta)\)-th moment. Therefore, Lyapunov does not completely replace the classical theorem.

## 10. When can the classical CLT not be applied?

### Infinite variance

A well-known example is the standard Cauchy distribution. This distribution does not have a finite expectation or variance in the usual sense. The average of independent and identically distributed Cauchy variables still has the standard Cauchy distribution and does not approach the standard normal as the sample size increases.

Therefore, increasing the sample size is not enough to guarantee the classical CLT if the moment conditions are not met.

### Strongly dependent observations

If the observations are repeated copies of the same random variable, then:

\[
\overline X_n=X_1
\]

and the average does not concentrate further as \(n\) increases. The independence assumption is severely violated.

For weakly dependent data, there are still central limit theorems for time series, mixing processes, martingales, or other dependence structures. However, specific conditions must be checked; the independent version cannot be used verbatim.

### One observation dominates the sum

Even when the variables are independent, if the total variance comes mainly from a few variables with very large variability, the normal approximation may fail to emerge in the way the general CLT requires. Conditions such as Lindeberg or Lyapunov help rule out this situation.

### Skewed distribution and small sample

For an underlying distribution that is strongly skewed or heavy-tailed while still having finite variance, the rate of convergence may be slow. A sample of 20 or 30 is not always enough. One must assess the distribution shape, outliers, and the target of approximation.

## 11. How do the CLT and the law of large numbers differ?

The two theorems are often used together but describe two different things.

| Aspect | Law of Large Numbers (LLN) | Central Limit Theorem (CLT) |
|---|---|---|
| Question | Where does the sample mean converge to? | What limiting shape does the standardized deviation have? |
| Typical result | \(\overline X_n\to\mu\) in probability or almost surely | \(\sqrt n(\overline X_n-\mu)/\sigma\xrightarrow{d}N(0,1)\) |
| Meaning | The sample mean is close to the expectation when the sample is large | Describes the scale and distribution of the mean's error |
| Application | Consistency of estimators | Approximating probabilities, standard errors, confidence intervals |

The LLN tells us that the sample mean approaches \(\mu\). The CLT tells us that when the deviation is magnified by \(\sqrt n\) and divided by \(\sigma\), the distribution of that deviation approaches the standard normal.

## 12. Normal approximation to the binomial distribution

If:

\[
X\sim\operatorname{Binomial}(n,p)
\]

then \(X\) can be written as the sum of \(n\) independent Bernoulli variables with the same parameter \(p\). Each variable has expectation \(p\) and variance \(p(1-p)\). Therefore:

\[
E[X]=np,\qquad
\operatorname{Var}(X)=np(1-p)
\]

When \(n\) is sufficiently large and \(p\) is not too close to 0 or 1 in a way that leaves too few successes or remaining outcomes, the CLT gives the approximation:

\[
\boxed{X\approx N(np,np(1-p))}
\]

A commonly used practical rule is to check that both \(np\) and \(n(1-p)\) are at least 5 or 10. This is only a rule of thumb; actual adequacy depends on tail probabilities and the required accuracy.

### Continuity correction

A binomial variable takes integer values, whereas the normal distribution is continuous. When approximating, the **continuity correction** shifts the boundary by 0.5 so that the area under the curve is closer to the sum of probabilities at the integers.

For example:

\[
P(X\le k)\approx
P(Y\le k+0.5)
\]

where \(Y\sim N(np,np(1-p))\).

Similarly:

\[
P(X\ge k)\approx P(Y\ge k-0.5)
\]

and:

\[
P(a\le X\le b)\approx P(a-0.5\le Y\le b+0.5)
\]

The continuity correction usually improves the approximation when using the normal distribution to compute probabilities of an integer-valued variable.

### Example of computing binomial probability

A system processes 200 independent requests. Each request has failure probability \(p=0.4\). Let \(X\) be the number of failed requests:

\[
X\sim\operatorname{Binomial}(200,0.4)
\]

Expectation and variance:

\[
E[X]=200(0.4)=80
\]

\[
\operatorname{Var}(X)=200(0.4)(0.6)=48
\]

Standard deviation:

\[
\sigma_X=\sqrt{48}\approx6.928
\]

To approximate \(P(X\le90)\), use the continuity correction:

\[
\begin{aligned}
P(X\le90)
&\approx P(Y\le90.5)\\
&=P\left(Z\le\frac{90.5-80}{\sqrt{48}}\right)\\
&=P(Z\le1.516)\\
&\approx0.935
\end{aligned}
\]

This is the approximate result from the normal distribution. If high accuracy is needed, one can compute the binomial probability directly or use an appropriate numerical method.

## 13. Sample mean approximation and confidence intervals

For independent and identically distributed observations with finite variance:

\[
\overline X_n\approx
N\left(\mu,\frac{\sigma^2}{n}\right)
\]

The standard error of the sample mean is:

\[
\boxed{\operatorname{SE}(\overline X_n)=\frac{\sigma}{\sqrt n}}
\]

If \(\sigma\) is unknown, in practice it is often replaced by the sample standard deviation \(s\). When the underlying data are normal and the variance is unknown, Student's \(t\) statistic plays the exact role in small-sample inference; when the sample is large, the CLT explains why the normal approximation is often useful in many situations.

An approximate confidence interval at level \(1-\alpha\) for \(\mu\), based on the CLT, has the form:

\[
\boxed{
\overline X_n\pm z_{1-\alpha/2}
\frac{s}{\sqrt n}
}
\]

where \(z_{1-\alpha/2}\) is the quantile of the standard normal. This formula requires appropriate sampling and approximation conditions; it should not be used mechanically when the data are strongly dependent, have severe outliers, or when the sample is not yet large enough.

### Meaning of the \(1/\sqrt n\) rate

The standard error decreases as the square root of the sample size:

| Sample size change | Relative standard error |
|---|---:|
| \(n\) | 1 |
| \(4n\) | \(1/2\) |
| \(9n\) | \(1/3\) |
| \(16n\) | \(1/4\) |

To cut the standard error in half, we need to increase the sample size by a factor of four, holding other conditions fixed.

## 14. Applications in computer science

### System performance measurement

The response time of each request is a random variable. When averaging over many independent or nearly independent requests, the CLT can help approximate the distribution of the mean and quantify the sampling error.

However, consecutive requests often have dependence due to caching, system load, queueing, or time-dependent effects. In that case, appropriate sampling design or methods for dependent data are needed.

### Monte Carlo simulation

Suppose we estimate a quantity \(\theta=E[g(U)]\) by the average of \(n\) independent simulation runs:

\[
\widehat\theta_n=\frac1n\sum_{i=1}^{n}g(U_i)
\]

If \(g(U_i)\) are independent and identically distributed with finite variance, the CLT gives:

\[
\frac{\sqrt n(\widehat\theta_n-\theta)}{\sigma_g}
\xrightarrow{d}N(0,1)
\]

with \(\sigma_g^2=\operatorname{Var}(g(U))\). This result helps estimate simulation error and construct uncertainty intervals for the Monte Carlo estimator.

### Load testing and error rates

If each independent request has failure probability \(p\), the total number of failures in \(n\) requests follows a binomial distribution. When the approximation conditions are suitable, the CLT helps estimate the probability that the number of failures exceeds a threshold.

If failures occur in bursts or due to a common incident, the independence assumption is violated; the binomial model and simple CLT approximation may underestimate the variability.

### Total cost of many tasks

If the costs of many independent tasks have finite variance, the standardized total cost may be close to normal when the number of tasks is sufficiently large. This is useful in analyzing aggregate load, resource budgets, or cumulative errors.

## 15. Factors affecting approximation quality

### Skewness and kurtosis of the underlying distribution

The more skewed or heavier-tailed the underlying distribution is, the more observations the normal approximation typically requires. With a finite absolute third moment, the Berry–Esseen inequality gives a quantitative bound:

\[
\sup_x\left|F_{Z_n}(x)-\Phi(x)\right|
\le
C\frac{E[|X-\mu|^3]}{\sigma^3\sqrt n}
\]

where \(C\) is a universal constant. The formula shows that the approximation error decreases as \(1/\sqrt n\) under the stated condition, while the factor also depends on the standardized skewness/third moment of the distribution.

### Outliers and heavy tails

A few extreme observations can strongly influence the sum or mean, especially when the distribution has heavy tails. Before using the CLT, one must understand the source of outliers and check whether the variance is finite.

### Sample size

The rule “\(n\ge30\) is enough” is only a very rough rule of thumb. For nearly normal data, a small sample may already give a good approximation; for strongly skewed or dependent distributions, a much larger sample may still be insufficient or the classical theorem may not apply.

### Target probability

The approximation in the central region is usually good before the far tail region. If the question focuses on an extremely small probability, the relative error can be substantial even if the absolute error looks small. One must choose a calculation method suited to the goal.

## 16. Checklist before applying the CLT

1. **Identify the quantity:** do we need to approximate a sum, a mean, or a number of successes?
2. **Identify the data structure:** are the variables independent; are they identically distributed?
3. **Check moments:** are the expectation and variance finite?
4. **Choose the theorem version:** classical CLT for i.i.d. variables; Lindeberg or Lyapunov for independent non-identically distributed variables; specialized versions if there is dependence.
5. **Standardize properly:** subtract the expectation of the sum and divide by the standard deviation of the sum, or use the standard error of the mean.
6. **Assess approximation quality:** inspect skewness, tails, outliers, sample size, and the tail probability to be computed.
7. **Continuity correction:** consider it when approximating an integer-valued variable such as a binomial with a normal distribution.
8. **Interpret the result:** clearly state that it is an approximation and list the assumptions used.

## 17. Common mistakes

- **Assuming the original data must be normal:** the CLT is about the standardized sum or mean, not requiring individual observations to be normal.
- **Forgetting to subtract the expectation:** the numerator must be centered before standardizing.
- **Dividing by the wrong standard deviation:** the sum uses \(\sigma\sqrt n\); the mean uses \(\sigma/\sqrt n\).
- **Confusing variance with standard deviation:** the variance of the sum is \(n\sigma^2\), and its standard deviation is \(\sigma\sqrt n\).
- **Applying when variance is infinite:** the classical CLT requires finite and positive variance.
- **Ignoring dependence:** correlated observations do not automatically satisfy the i.i.d. CLT.
- **Assuming \(n=30\) is always enough:** the rate of convergence depends on the distribution and the probability target.
- **Confusing convergence in distribution with value-by-value convergence:** the CLT does not say each individual sample approaches a fixed number.
- **Forgetting the continuity correction:** when approximating an integer variable with a continuous variable, the boundary \(k\) often needs to be shifted by 0.5.
- **Treating the Lyapunov condition as a necessary condition:** Lyapunov is a sufficient condition; failing it does not prove that the CLT fails.
- **Using the normal approximation for tail probabilities without checking:** the tail region may require a more accurate approximation.

## 18. Self-check

**Problem 1.** What moment assumptions are needed to state the classical CLT for independent and identically distributed random variables?

A finite expectation and a finite, positive variance are needed:

\[
E[X_i]=\mu,\qquad0<\operatorname{Var}(X_i)=\sigma^2<\infty
\]

**Problem 2.** If \(E[X_i]=5\), \(\operatorname{Var}(X_i)=9\), and the \(X_i\) are independent and identically distributed, what is the variance of the sample mean with \(n=36\)?

\[
\operatorname{Var}(\overline X)
=\frac9{36}=\boxed{0.25}
\]

The standard error equals \(0.5\).

**Problem 3.** What standardized expression is used for the sum \(S_n\)?

\[
Z_n=\frac{S_n-n\mu}{\sigma\sqrt n}
\]

**Problem 4.** Does the CLT require each variable \(X_i\) to have a normal distribution?

No. The variables can be Bernoulli, uniform, Poisson, or other distributions, as long as the assumptions of the CLT version being used are satisfied.

**Problem 5.** If \(X\sim\operatorname{Binomial}(100,0.5)\), what are its expectation and variance?

\[
E[X]=100(0.5)=50
\]

\[
\operatorname{Var}(X)=100(0.5)(0.5)=25
\]

The normal approximation is \(N(50,25)\), provided the approximation conditions are appropriate.

**Problem 6.** When approximating \(P(X\le20)\) for a binomial variable using the normal distribution, what continuous boundary is commonly used?

Use the continuity correction:

\[
P(X\le20)\approx P(Y\le20.5)
\]

**Problem 7.** Is the Lyapunov condition a necessary condition for the CLT to hold?

No. It is a convenient sufficient condition. The CLT can still hold even if the Lyapunov condition is not satisfied; in that case one needs to check another condition or an appropriate theorem.

**Problem 8.** Why cannot the classical CLT be automatically applied to consecutive timing measurements on the same server?

The measurements may be dependent due to load, caching, queueing, and system state. One must evaluate the dependence structure or use sampling methods and theorems designed for dependent data.

The central limit theorem explains why the sum or average of many random contributions can have a nearly normal distribution after centering and standardizing. The classical version requires independent and identically distributed variables with finite, positive variance; the Lindeberg and Lyapunov conditions extend the result to certain sequences of independent non-identically distributed variables. In applications, one must check independence, moments, sampling structure, and approximation quality before using the CLT to compute probabilities or quantify errors.
