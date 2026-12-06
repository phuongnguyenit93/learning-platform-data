# Parameters, statistics, and sampling distributions

When surveying an entire population is too costly or impossible, we usually select a sample and use sample data to learn about the population. For instance, instead of inspecting every request sent to a system, we take several time intervals to estimate the average response time; instead of inspecting every product, we take a number of products to estimate the defect rate.

To make inferences from a sample, three concepts must be distinguished. A **parameter** describes a characteristic of the population. A **statistic** is a quantity computed from a sample. A **sampling distribution** describes how a statistic varies across all possible samples drawn under the same rule. The sampling distribution is the foundation for quantifying the uncertainty of estimates.

In the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module, this lesson connects random variables, expectation, variance, and probability with how data is collected and statistical inference. The goal is to understand why two different samples can yield different results, and how to describe that fluctuation using the standard error.

## Learning objectives

After this lesson, learners can:

- Distinguish population, sample, parameter, and statistic.
- Identify parameters and statistics in problems involving means, variances, and proportions.
- Distinguish a statistic, an estimator, and an observed estimate.
- Explain a sampling distribution and distinguish it from the data distribution.
- Compute the expectation, variance, and standard error of the sample mean under basic conditions.
- Describe the sampling distribution of the sample proportion.
- Explain the role of the central limit theorem.
- Recognize when to use the normal distribution, t-distribution, or chi-squared distribution.
- Evaluate the effects of sampling method, sample size, and finite population correction.

## 1. Population and sample

A **population** is the entire collection of objects or units that we want to study. A population can be finite, such as all transactions in a day, or modeled as a very large or infinite set, such as all possible runs of an algorithm under specified conditions.

A **sample** is a subset of observations selected from the population according to a sampling rule.

Denote a sample of n observations:

\[
X_1,X_2,\ldots,X_n
\]

Before data collection, each \(X_i\) is treated as a random variable. After observing, we have specific values:

\[
x_1,x_2,\ldots,x_n
\]

Distinguishing uppercase X and lowercase x helps separate the random model from the recorded data.

### 1.1. Example of population and sample

An engineering team wants to know the average response time of an API over a month:

- Population: response times of all requests during the month within the defined scope.
- Sample: response times of 2,000 requests selected according to a sampling plan.
- Goal: use the sample to estimate the population average response time.

If only off-peak requests are taken, the sample may not represent the entire month. A large sample size does not automatically fix a biased sampling method.

### 1.2. Simple random sampling

In **simple random sampling**, every sample of the same size n from a finite population has an equal chance of being selected. A common modeling approach is random selection without replacement from N units.

In a population model viewed as a probability distribution, we often assume \(X_1,\ldots,X_n\) are independent and identically distributed (i.i.d.). This assumption is convenient for deriving sampling distributions; it must be examined against how the data was actually collected.

## 2. Population parameters

A **parameter** is a constant describing a characteristic of the population or data-generating distribution. A parameter may be unknown, but in the model it is treated as fixed.

Some commonly used parameters:

| Population characteristic | Symbol | Meaning |
|---|---|---|
| Mean | \(\mu\) | Average value of the variable in the population |
| Variance | \(\sigma^2\) | Degree of dispersion around the mean |
| Standard deviation | \(\sigma\) | Square root of the variance |
| Proportion | \(p\) | Proportion of units having an attribute |
| Population size | \(N\) | Number of units in a finite population |

### 2.1. Population mean

For a random variable X with finite expectation:

\[
\boxed{\mu=\mathbb E[X]}
\]

If a finite population consists of values \(x_1,\ldots,x_N\), the population mean is:

\[
\mu=\frac{1}{N}\sum_{i=1}^{N}x_i
\]

### 2.2. Population variance

Variance measures the dispersion of X around the mean:

\[
\boxed{\sigma^2=\mathbb E[(X-\mu)^2]}
\]

For a finite population:

\[
\sigma^2=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2
\]

The population standard deviation is:

\[
\sigma=\sqrt{\sigma^2}
\]

### 2.3. Population proportion

If each unit either has or does not have an attribute, we can encode an indicator variable:

\[
Y_i=
\begin{cases}
1,&\text{if unit } i \text{ has the attribute}\\
0,&\text{if unit } i \text{ does not have the attribute}
\end{cases}
\]

Then the population proportion is:

\[
p=\mathbb E[Y]
\]

For a finite population with M units having the attribute out of N units:

\[
p=\frac{M}{N}
\]

For example, if 3% of requests in the population fail, the error rate parameter is \(p=0,03\). We can use a sample to estimate p.

## 3. Sample statistics

A **statistic** is a quantity computed solely from sample data and does not depend on unknown parameters. Because the sample varies randomly, a statistic before observation is also a random variable.

### 3.1. Sample mean

With sample \(X_1,\ldots,X_n\), the sample mean is:

\[
\boxed{\bar X=\frac{1}{n}\sum_{i=1}^{n}X_i}
\]

After observing data \(x_1,\ldots,x_n\), the sample mean value is:

\[
\bar x=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

### 3.2. Sample variance

The corrected sample variance is defined as:

\[
\boxed{
S^2=\frac{1}{n-1}\sum_{i=1}^{n}(X_i-\bar X)^2
}
\]

The sample standard deviation is \(S=\sqrt{S^2}\).

The denominator n−1 is used so that the sample variance is an unbiased estimator of the population variance under an i.i.d. sampling model with finite variance:

\[
\mathbb E[S^2]=\sigma^2
\]

If divided by n, we obtain the uncorrected empirical variance. This quantity is useful for some data-description purposes, but generally has a lower expectation than \(\sigma^2\) when used to estimate population variance.

### 3.3. Sample proportion

If \(X_i\) is a 0/1 indicator variable, the sample proportion is:

\[
\boxed{\hat p=\bar X=\frac{1}{n}\sum_{i=1}^{n}X_i}
\]

If there are x units in the sample having the attribute, we also write:

\[
\hat p=\frac{x}{n}
\]

### 3.4. Example of computing statistics

Processing times of five tasks are recorded (in milliseconds):

\[
12,\ 15,\ 10,\ 13,\ 20
\]

Sample mean:

\[
\bar x=\frac{12+15+10+13+20}{5}=14
\]

Sum of squared deviations:

\[
(12-14)^2+(15-14)^2+(10-14)^2
+(13-14)^2+(20-14)^2=58
\]

Corrected sample variance:

\[
s^2=\frac{58}{5-1}=14,5
\]

Sample standard deviation:

\[
s=\sqrt{14,5}\approx3,808
\]

The numbers 14 and 14.5 are statistics computed from these five observations. They do not automatically equal the mean and variance of the entire population.

## 4. Parameter, statistic, and estimation

Three concepts are related but not identical:

- **Parameter:** fixed characteristic of the population, such as \(\mu\) or p.
- **Statistic:** rule computed from the sample, such as \(\bar X\) or \(\hat p\).
- **Estimation:** using a statistic to infer the value of a parameter.

We commonly use:

\[
\bar X\ \text{to estimate}\ \mu
\]

and:

\[
\hat p\ \text{to estimate}\ p
\]

### 4.1. Estimator and estimate

Before sampling, \(\bar X\) is a random variable because observations can vary. After drawing a specific sample, \(\bar x\) is an observed number.

For example, \(\bar X\) is an **estimator** of the population mean; if the current sample has a mean of 14 ms, then 14 ms is the **estimate** obtained from that sample.

### 4.2. Point estimation

Point estimation uses a single value to represent a parameter:

| Parameter to estimate | Common point estimator |
|---|---|
| \(\mu\) | \(\bar X\) |
| \(\sigma^2\) | \(S^2\) |
| p | \(\hat p\) |

Point estimates are compact and easy to interpret, but do not fully convey the uncertainty from observing only one sample.

### 4.3. Interval estimation

An interval estimate comes with a confidence level or a probabilistic rule, helping represent uncertainty. For example, a 95% confidence interval for \(\mu\) is constructed so that in repeated sampling under the same procedure, the generated interval contains \(\mu\) about 95% of the time.

This interpretation refers to the coverage of the repeated procedure. Once a specific interval is obtained, in the classical frequentist interpretation, the parameter \(\mu\) is viewed as fixed; the specific interval either contains \(\mu\) or does not.

## 5. Sampling distribution

The **sampling distribution** of a statistic is the probability distribution of that statistic across all possible samples that could be drawn under the same plan, with the same sample size.

For example, if we draw many different samples, each consisting of 100 requests, and compute the average response time of each sample, we obtain many sample mean values. The distribution of those values is the sampling distribution of \(\bar X\).

### 5.1. Visualizing via repeated sampling

Thought process:

1. Define the population and sampling plan.
2. Draw a sample of n observations.
3. Compute the statistic of interest, such as \(\bar X\).
4. Repeat the process many times under the same conditions.
5. Inspect the distribution of the obtained statistic values.

~~~text
Tổng thể với tham số μ, σ²
          |
          v
  Lấy mẫu kích thước n
          |
          v
    Tính thống kê X̄
          |
          v
  Lặp lại với các mẫu khác
          |
          v
Phân phối lấy mẫu của X̄
~~~

We do not usually need to actually list all possible samples. Probability theorems allow deriving or approximating the sampling distribution by formulas.

### 5.2. Distinguishing three types of distributions

| Type of distribution | Object described | Typical question |
|---|---|---|
| Population distribution | Value of a single observation X | How are response times of a single request distributed? |
| Sample data distribution | Values observed in the sample | What shape do the 100 measured requests have? |
| Sampling distribution | Value of a statistic across many samples | How does the mean of samples of 100 requests fluctuate? |

The sample data distribution is not the sampling distribution. A sample can have a skewed histogram, whereas the sampling distribution of the sample mean is close to normal when the sample size is sufficiently large.

## 6. Example of enumerating a sampling distribution

Consider a finite population consisting of four values:

\[
\{2,4,6,8\}
\]

Population mean:

\[
\mu=\frac{2+4+6+8}{4}=5
\]

Draw two units by simple random sampling without replacement. There are six unordered samples:

| Sample | Sample mean |
|---|---:|
| (2, 4) | 3 |
| (2, 6) | 4 |
| (2, 8) | 5 |
| (4, 6) | 5 |
| (4, 8) | 6 |
| (6, 8) | 7 |

Because the six samples have equal chance, the sampling distribution of \(\bar X\) is:

| Value of \(\bar X\) | Probability |
|---:|---:|
| 3 | \(1/6\) |
| 4 | \(1/6\) |
| 5 | \(2/6\) |
| 6 | \(1/6\) |
| 7 | \(1/6\) |

Expectation of the sample mean:

\[
\begin{aligned}
\mathbb E[\bar X]
&=3\cdot\frac16+4\cdot\frac16
+5\cdot\frac26+6\cdot\frac16+7\cdot\frac16\\
&=5
\end{aligned}
\]

Thus the mean of the sampling distribution equals the population mean:

\[
\boxed{\mathbb E[\bar X]=\mu}
\]

This is a concrete example of the unbiasedness of the sample mean in simple random sampling.

Variance of the sampling distribution in the example:

\[
\begin{aligned}
\operatorname{Var}(\bar X)
&=(3-5)^2\frac16+(4-5)^2\frac16\\
&\quad +(5-5)^2\frac26+(6-5)^2\frac16\\
&\quad +(7-5)^2\frac16\\
&=\frac{10}{6}=\frac53
\end{aligned}
\]

This result indicates that sample means fluctuate around 5, even though individual samples do not necessarily have a mean equal to 5.

## 7. Expectation and variance of the sample mean

Assume \(X_1,\ldots,X_n\) are independent and identically distributed, with:

\[
\mathbb E[X_i]=\mu,\qquad
\operatorname{Var}(X_i)=\sigma^2
\]

The sample mean is:

\[
\bar X=\frac{1}{n}\sum_{i=1}^{n}X_i
\]

### 7.1. Expectation of the sample mean

Using linearity of expectation:

\[
\begin{aligned}
\mathbb E[\bar X]
&=\mathbb E\left[\frac1n\sum_{i=1}^{n}X_i\right]\\
&=\frac1n\sum_{i=1}^{n}\mathbb E[X_i]\\
&=\frac1n(n\mu)\\
&=\mu
\end{aligned}
\]

Hence:

\[
\boxed{\mathbb E[\bar X]=\mu}
\]

The sample mean is an unbiased estimator of the population mean under the assumptions above.

### 7.2. Variance of the sample mean

Because observations are independent:

\[
\begin{aligned}
\operatorname{Var}(\bar X)
&=\operatorname{Var}\left(\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac{1}{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{1}{n^2}(n\sigma^2)\\
&=\frac{\sigma^2}{n}
\end{aligned}
\]

Thus:

\[
\boxed{\operatorname{Var}(\bar X)=\frac{\sigma^2}{n}}
\]

The standard deviation of the sampling distribution of \(\bar X\) is:

\[
\boxed{\sigma_{\bar X}=\frac{\sigma}{\sqrt n}}
\]

This quantity is called the **standard error** (SE) of the sample mean when \(\sigma\) is known.

### 7.3. Standard error and data standard deviation

- The standard deviation \(\sigma\) describes the dispersion of individual observations in the population.
- The standard error \(\sigma/\sqrt n\) describes the dispersion of the sample mean across repeated samples.

When the sample size increases, the standard deviation of population data does not automatically decrease. The standard error of the sample mean decreases because the average of many independent observations is more stable than a single observation.

If \(\sigma\) is unknown, we usually estimate the standard error by:

\[
\boxed{SE(\bar X)\approx\frac{S}{\sqrt n}}
\]

Where S is the corrected sample standard deviation.

### 7.4. Effect of sample size

If the sample size increases from n to 4n, the standard error of the sample mean decreases by half:

\[
\frac{\sigma}{\sqrt{4n}}
=\frac12\frac{\sigma}{\sqrt n}
\]

To cut the standard error in half, the sample size usually has to be quadrupled, if sampling conditions stay the same.

## 8. Finite population correction

When sampling without replacement from a finite population of N units, observations in the sample are not completely independent. If the sample size is not small compared to N, the variance of the sample mean is smaller than the independent sampling formula.

With simple random sampling without replacement and the population variance definition:

\[
\sigma^2=\frac1N\sum_{i=1}^{N}(x_i-\mu)^2
\]

we have:

\[
\boxed{
\operatorname{Var}(\bar X)
=\frac{\sigma^2}{n}\frac{N-n}{N-1}
}
\]

Therefore the standard error is:

\[
\boxed{
SE(\bar X)=
\frac{\sigma}{\sqrt n}
\sqrt{\frac{N-n}{N-1}}
}
\]

The factor:

\[
\sqrt{\frac{N-n}{N-1}}
\]

is called the **finite population correction** (FPC).

### 8.1. Meaning of FPC

- If n is very small compared to N, the factor is close to 1; the independent sampling approximation can be used.
- If n = N, the factor is 0; the entire population has been surveyed so no sampling error remains.
- If n/N increases, the factor decreases; sampling a large fraction of a finite population without replacement reduces uncertainty.

In the example in section 6, N = 4, n = 2 and \(\sigma^2=5\):

\[
\operatorname{Var}(\bar X)
=\frac52\cdot\frac{4-2}{4-1}
=\frac53
\]

which matches the variance computed directly from the six samples.

## 9. Sampling distribution of the sample proportion

Suppose each observation is an independent Bernoulli variable with success probability p:

\[
X_i\sim\operatorname{Bernoulli}(p)
\]

Total number of successes in the sample:

\[
K=\sum_{i=1}^{n}X_i
\]

follows a binomial distribution:

\[
K\sim\operatorname{Binomial}(n,p)
\]

The sample proportion is:

\[
\hat p=\frac{K}{n}
\]

### 9.1. Expectation and variance

Since \(\mathbb E[X_i]=p\) and \(\operatorname{Var}(X_i)=p(1-p)\):

\[
\boxed{\mathbb E[\hat p]=p}
\]

and:

\[
\boxed{\operatorname{Var}(\hat p)=\frac{p(1-p)}{n}}
\]

The standard error of the sample proportion is:

\[
\boxed{SE(\hat p)=\sqrt{\frac{p(1-p)}{n}}}
\]

When p is unknown, p can be replaced by \(\hat p\) to estimate the standard error:

\[
\widehat{SE}(\hat p)=
\sqrt{\frac{\hat p(1-\hat p)}{n}}
\]

### 9.2. Error rate example

A sample consists of 400 requests, of which 20 requests fail. Sample proportion:

\[
\hat p=\frac{20}{400}=0,05
\]

The estimated error rate is 5%.

Estimated standard error:

\[
\begin{aligned}
\widehat{SE}(\hat p)
&=\sqrt{\frac{0,05(1-0,05)}{400}}\\
&\approx0,0109
\end{aligned}
\]

That is, the standard error is about 1.09 percentage points. This is the typical fluctuation of the sample proportion across samples of the same size under the model; it is not a guaranteed bound on the error of the current sample.

### 9.3. Normal approximation for the sample proportion

When n is sufficiently large and both the expected number of successes and expected number of failures are sufficiently large, the distribution of \(\hat p\) can be approximated by a normal distribution:

\[
\hat p\ \dot\sim\
N\left(p,\frac{p(1-p)}{n}\right)
\]

A common rule of thumb is that \(np\) and \(n(1-p)\) are both at least about 10. This is an approximate guideline, not a theorem guaranteeing small error in every case.

If p is very close to 0 or 1, the normal approximation can be poor; in that case one should use confidence interval methods or probability calculations suited to the binomial distribution.

## 10. Central limit theorem

The Central Limit Theorem (CLT) explains why the sampling distribution of the mean is often close to normal, even when the distribution of individual observations is not normal.

Suppose \(X_1,\ldots,X_n\) are independent and identically distributed, with mean \(\mu\) and finite variance \(\sigma^2>0\). When n is sufficiently large:

\[
\boxed{
\frac{\bar X-\mu}{\sigma/\sqrt n}
\ \xrightarrow{d}\ N(0,1)
}
\]

The notation \(\xrightarrow{d}\) denotes convergence in distribution. In other words, the sampling distribution of \(\bar X\) is approximated by:

\[
\bar X\ \dot\sim\
N\left(\mu,\frac{\sigma^2}{n}\right)
\]

### 10.1. Conditions and meaning

- Observations must be independent or satisfy sufficiently weak dependence conditions according to the version of the theorem used.
- Observations are identically distributed in the basic version.
- The population variance must be finite.
- Sample size must be large enough for the approximation to be accurate; how large is enough depends on skewness and tails of the population distribution.

The CLT does not say the original data becomes normally distributed as n increases. It says the distribution of the standardized sample mean approaches the normal distribution.

### 10.2. If the population is already normally distributed

If:

\[
X_i\sim N(\mu,\sigma^2)
\]

independently, then for every n:

\[
\boxed{
\bar X\sim N\left(\mu,\frac{\sigma^2}{n}\right)
}
\]

In this case, the sampling distribution of the mean is exactly normal, without needing the CLT approximation.

### 10.3. Example using the CLT

Suppose the processing time of each request has mean \(\mu=200\) ms and standard deviation \(\sigma=40\) ms. Draw 64 independent requests randomly.

The sample mean has expectation:

\[
\mathbb E[\bar X]=200
\]

Standard error:

\[
SE(\bar X)=\frac{40}{\sqrt{64}}=5\text{ ms}
\]

If CLT conditions are suitable, the sampling distribution of \(\bar X\) is approximated by:

\[
\bar X\ \dot\sim N(200,5^2)
\]

The probability that the sample mean lies between 190 and 210 ms is approximated by:

\[
\begin{aligned}
P(190\leq\bar X\leq210)
&\approx P\left(
\frac{190-200}{5}\leq Z\leq
\frac{210-200}{5}\right)\\
&=P(-2\leq Z\leq2)\\
&\approx0,9545
\end{aligned}
\]

The result of about 95.45% is the probability for the sample mean across repeated samples under the model, not the proportion of individual observations lying in the 190–210 ms range.

### 10.4. Sample size and convergence rate

The CLT does not give a single sample size that works for every population. If the original distribution is nearly symmetric without heavy tails, the normal approximation can be good at a moderate sample size. If the data is strongly skewed or has very long tails, a larger sample or a different method is needed.

If the population has infinite variance, the basic standard CLT form above does not apply directly.

## 11. The t-distribution of the mean statistic

In practice, the population standard deviation \(\sigma\) is usually unknown. We replace \(\sigma\) with the sample standard deviation S. When the population is normal and observations are independent:

\[
\boxed{
T=\frac{\bar X-\mu}{S/\sqrt n}
\sim t_{n-1}
}
\]

Student's t-distribution has \(n-1\) degrees of freedom. It is symmetric around 0 and has heavier tails than the standard normal distribution. As degrees of freedom increase, the t-distribution approaches \(N(0,1)\).

### 11.1. Why does the t-distribution appear?

If \(\sigma\) is known, we standardize the mean by \(\sigma/\sqrt n\) and get a standard normal variable Z when the population is normal. When \(\sigma\) is unknown, we use S computed from the sample itself. S also fluctuates randomly; estimating the denominator introduces additional uncertainty, which is reflected by the t-distribution.

### 11.2. Confidence interval for the mean when \(\sigma\) is unknown

With a sample from a normal population, a two-sided confidence interval at level \(1-\alpha\) for \(\mu\) is:

\[
\boxed{
\bar x\pm t_{1-\alpha/2,n-1}
\frac{s}{\sqrt n}
}
\]

Where \(t_{1-\alpha/2,n-1}\) is the quantile of the t-distribution with n−1 degrees of freedom.

If the population is non-normal, the t-interval can be used as an approximation when the sample size is sufficiently large and necessary conditions are met. With small samples from heavily skewed populations or with large outliers, caution is needed.

### 11.3. Illustrative example

A sample of 16 measurements has \(\bar x=50\) and \(s=8\). Estimated standard error:

\[
SE=\frac{8}{\sqrt{16}}=2
\]

For a 95% confidence interval, degrees of freedom is 15 and the t-quantile is approximately 2.131. Interval:

\[
50\pm2,131\cdot2
=50\pm4,262
\]

or approximately:

\[
[45,738;\ 54,262]
\]

This interval relies on the assumption of independent sampling from a normal population or appropriate approximation conditions.

## 12. Sampling distribution of the variance

When data is drawn from a normal population \(N(\mu,\sigma^2)\), the corrected sample variance statistic is related to the chi-squared distribution:

\[
\boxed{
\frac{(n-1)S^2}{\sigma^2}
\sim\chi^2_{n-1}
}
\]

The chi-squared distribution takes non-negative values and is usually right-skewed, especially when degrees of freedom are small.

### 12.1. Meaning

The sample variance S² varies across samples. The formula above states that dividing \((n-1)S^2\) by the population variance yields a variable with a chi-squared distribution with n−1 degrees of freedom, if the population is normal and the sample is independent.

This distribution is used to make inferences about the population variance and construct confidence intervals for \(\sigma^2\). If the population is non-normal, this chi-squared result is generally no longer exact.

## 13. Quality of an estimator

A statistic can be used to estimate the same parameter in multiple ways. We need criteria to evaluate the quality of estimators.

### 13.1. Unbiasedness

An estimator \(\hat\theta\) of parameter \(\theta\) is **unbiased** if:

\[
\boxed{\mathbb E[\hat\theta]=\theta}
\]

The sample mean is an unbiased estimator of \(\mu\) under an i.i.d. sampling model with finite expectation. The corrected sample variance is an unbiased estimator of \(\sigma^2\) under finite variance.

### 13.2. Bias

The bias of an estimator is:

\[
\operatorname{Bias}(\hat\theta)
=\mathbb E[\hat\theta]-\theta
\]

If the expectation of the estimator is larger than the parameter, the bias is positive; if smaller, the bias is negative.

An estimator can be biased yet still useful if its variance is small and overall error is low. Unbiasedness is an important property, but not the only criterion.

### 13.3. Consistency

An estimator \(\hat\theta_n\) is **consistent** if as the sample size increases, the probability that the estimator lies close to the true parameter approaches 1:

\[
\hat\theta_n\xrightarrow{P}\theta
\]

The notation \(\xrightarrow{P}\) denotes convergence in probability. Intuitively, having more and more data concentrates the estimator increasingly around the parameter, if the model assumptions are satisfied.

### 13.4. Variance and efficiency

Among unbiased estimators for the same parameter, an estimator with smaller variance is usually considered more efficient because its results fluctuate less across samples.

When comparing both biased and unbiased estimators in general, the mean squared error can be used:

\[
\boxed{
MSE(\hat\theta)
=\mathbb E[(\hat\theta-\theta)^2]
=\operatorname{Var}(\hat\theta)
+\operatorname{Bias}(\hat\theta)^2
}
\]

MSE balances bias and variability.

## 14. Sampling method and impact on inference

The sampling distribution depends on the statistic, sample size, and **sampling plan**. If the sampling plan does not match, standard error formulas based on simple random sampling may no longer hold.

### 14.1. Simple random sampling

Every unit or every sample of size n has a chance of being selected according to a defined random rule. This method is the basis for many fundamental formulas in this lesson.

### 14.2. Stratified sampling

Divide the population into disjoint strata by important characteristics, then sample within each stratum. For example, API requests can be divided by server region or time slot and sampled within each group.

Stratified sampling helps ensure important groups all have representation. When computing the population mean, appropriate weights matching each stratum's share must be used if sampling fractions differ across strata.

### 14.3. Cluster sampling

Divide the population into natural clusters, select some clusters, and survey units within the selected clusters. For example, select several operating days and measure all requests on those days.

Observations within the same cluster can often be more similar to each other than observations in different clusters. Thus they can be correlated, making the standard error larger than assuming all observations are independent. Analysis must account for the cluster design.

### 14.4. Systematic sampling

Choose a random starting point and take every k-th unit in a list. This method is easy to implement, but can introduce bias if the list order contains periodicity matching the selection step.

### 14.5. Convenience and self-selected samples

Convenience sampling takes easily accessible units; self-selected sampling consists of people or units volunteering to participate. Both approaches carry high risk of selection bias.

For example, surveying only users who proactively submit bug reports may miss users who encountered bugs but did not submit reports. Increasing the number of responses does not automatically eliminate this bias.

## 15. Sampling error and non-sampling error

**Sampling error** arises because only a sample is observed instead of the entire population. It creates fluctuation across samples and is described by the sampling distribution, standard error, or interval estimates.

**Non-sampling error** can occur even when the sample is large:

- Incomplete coverage of the population.
- Some units do not respond.
- Inaccurate measurement instruments or changing measurement methods.
- Incorrectly entered, duplicated, or missing data.
- Misleading survey questions.
- Sampling procedure not executed according to design.

A small standard error only reflects fluctuation due to sampling under the model. It does not guarantee the data is free of measurement bias or selection bias.

## 16. Bootstrap and empirical sampling distribution

When there is no simple formula for the sampling distribution of a statistic, **bootstrap** can be used to approximate that distribution from the available data.

With an observed sample of n values:

\[
x_1,x_2,\ldots,x_n
\]

the basic bootstrap procedure is:

1. Treat the observed sample as an empirical distribution.
2. Randomly draw n observations with replacement from the original sample to form a bootstrap sample.
3. Compute the statistic of interest on the bootstrap sample.
4. Repeat B times to obtain \(T_1^*,\ldots,T_B^*\).
5. Use the distribution of the bootstrap statistics to evaluate variability or construct an appropriate interval estimate.

~~~text
Mẫu ban đầu (n quan sát)
          |
          v
Lấy n quan sát có hoàn lại
          |
          v
Tính thống kê bootstrap
          |
          v
Lặp lại B lần
          |
          v
Phân phối bootstrap của thống kê
~~~

### 16.1. Intuitive example

We have a sample of response times and want to assess the fluctuation of the sample median. Instead of deriving a theoretical formula for the median in a complex underlying distribution, we can draw many bootstrap samples with replacement, compute the median each time, and examine the histogram of those medians.

### 16.2. Limitations of bootstrap

Bootstrap does not generate information about groups completely absent from the original sample. If the original sample is biased or too small to represent the population, resampling from it does not fix the issue. For data with temporal or cluster structure, block or cluster bootstrap is needed instead of drawing individual observations independently.

## 17. Common mistakes

**Confusing parameter with statistic.** \(\mu\) is the population mean; \(\bar X\) is the sample mean. A parameter is treated as fixed in the model, whereas a statistic varies across samples.

**Confusing statistic with statistic value.** \(\bar X\) is a random variable before observation; \(\bar x\) is the value computed from a specific sample.

**Confusing data distribution with sampling distribution.** A histogram of observations in one sample describes the sample data; the sampling distribution describes a statistic across many possible samples.

**Confusing standard deviation with standard error.** Standard deviation describes dispersion of observations; standard error describes dispersion of a statistic across samples.

**Assuming a large sample size eliminates all bias.** Large samples reduce standard error under appropriate conditions, but do not automatically eliminate biased samples, missing data, or measurement errors.

**Using i.i.d. formulas for clustered samples.** Observations in the same cluster can be correlated; standard error formulas appropriate to the design are needed.

**Using denominator n when aiming for an unbiased variance estimate.** For corrected sample variance, the denominator is n−1.

**Using the CLT without checking conditions.** Distributions with very heavy tails, infinite variance, or strongly dependent observations can make the normal approximation unsuitable.

**Using the t-distribution while forgetting assumptions.** The t-distribution is exact for the mean statistic when the population is normal and observations are independent; for non-normal populations, one must rely on approximation and assess sample size.

**Treating a specific confidence interval as having a 95% probability of containing the parameter in the classical frequentist interpretation.** The 95% level describes the coverage rate of the procedure over repeated runs, while the parameter is treated as fixed.

**Ignoring finite population correction.** If sampling without replacement accounts for a large fraction of a finite population, FPC may be necessary.

**Thinking bootstrap fixes a biased sample.** Bootstrap resamples from existing data; it cannot add missing groups or fix a flawed collection procedure.

## 18. Procedure for inference from a sample

When solving a statistical problem, one can follow this procedure:

1. **Identify the population.** State the subject, measured variable, and time scope or conditions.
2. **Identify the parameter.** Choose the target quantity, such as \(\mu\), \(\sigma^2\), or p.
3. **Check the sampling design.** Determine whether it is simple random, stratified, cluster, or another method.
4. **Compute the statistic.** Compute \(\bar x\), \(s^2\), \(\hat p\), or the appropriate statistic.
5. **Choose the sampling distribution.** Base it on the population model, independence, sample size, and whether \(\sigma\) is known.
6. **Compute the standard error.** Use the formula suited to the statistic and sampling plan.
7. **Quantify uncertainty.** Use the normal, t, chi-squared distribution, or another appropriate method.
8. **Interpret in context.** State units, scope, and assumptions.
9. **Check non-sampling biases.** Examine coverage, nonresponse, measurement quality, and data processing.

## 19. Self-check exercises

### Exercise 1: Distinguish parameter and statistic

A population has average response time \(\mu\). From a sample of 100 requests, we compute \(\bar x=180\) ms. Which quantity is the parameter, which is the statistic, and which is the observed value?

**Answer:** \(\mu\) is the population parameter; \(\bar X\) is the sample mean statistic; 180 ms is the observed sample mean value.

### Exercise 2: Compute sample mean

A sample has values 4, 6, 8, 10. Compute \(\bar x\).

**Answer:**

\[
\bar x=\frac{4+6+8+10}{4}=7
\]

### Exercise 3: Compute corrected sample variance

With the sample 4, 6, 8, 10, compute \(s^2\).

**Answer:** The mean is 7; the sum of squared deviations is:

\[
(4-7)^2+(6-7)^2+(8-7)^2+(10-7)^2=20
\]

Therefore:

\[
s^2=\frac{20}{4-1}=\frac{20}{3}\approx6,667
\]

### Exercise 4: Expectation of the sample mean

A sample consists of n independent identically distributed observations with expectation \(\mu=12\). What is the expectation of \(\bar X\)?

**Answer:**

\[
\mathbb E[\bar X]=\mu=12
\]

### Exercise 5: Standard error of the mean

A population has standard deviation \(\sigma=18\). Take an independent random sample of size 36. Compute the standard error of the sample mean.

**Answer:**

\[
SE(\bar X)=\frac{18}{\sqrt{36}}=3
\]

### Exercise 6: Effect of sample size

If the sample size increases from 25 to 100 and \(\sigma\) stays unchanged, how does the standard error of the mean change?

**Answer:** The standard error is inversely proportional to the square root of sample size. It decreases by a factor of:

\[
\sqrt{\frac{25}{100}}=\frac12
\]

### Exercise 7: Sampling distribution of a proportion

In a sample of 200 independent units, the population success proportion is p = 0.1. Compute the expectation and standard error of the sample proportion.

**Answer:**

\[
\mathbb E[\hat p]=0,1
\]

\[
SE(\hat p)=\sqrt{\frac{0,1(0,9)}{200}}
\approx0,0212
\]

### Exercise 8: Finite population correction

A population has N = 100 units. Take a simple random sample without replacement of n = 50. What is the FPC factor?

**Answer:**

\[
\sqrt{\frac{N-n}{N-1}}
=\sqrt{\frac{50}{99}}
\approx0,711
\]

### Exercise 9: Distinguish CLT

A population is right-skewed but has finite variance. When drawing an independent sample of sufficiently large size, what does the CLT say?

**Answer:** The distribution of the standardized sample mean approaches the normal distribution. The CLT does not assert that the original data becomes normal.

### Exercise 10: Choosing the t-distribution

An independent sample from a normal population, with \(\sigma\) unknown. To standardize the sample mean using the sample standard deviation, which distribution is used?

**Answer:** Use Student's t-distribution with n−1 degrees of freedom:

\[
T=\frac{\bar X-\mu}{S/\sqrt n}\sim t_{n-1}
\]

### Exercise 11: Estimator quality

An estimator has expectation equal to the true parameter. What property does it have?

**Answer:** That estimator is unbiased.

### Exercise 12: Sampling error or measurement error

A sensor always adds 5 ms to every measurement. Does increasing the sample size eliminate this bias?

**Answer:** No. This is systematic measurement error; increasing sample size can reduce sampling error but does not eliminate the bias from the sensor.

## Conclusion

Parameters describe the population, statistics are computed from the sample, and the sampling distribution describes the variation of a statistic across possible samples. The sample mean is an unbiased estimator of the population mean in an i.i.d. sampling model; its variance is \(\sigma^2/n\), so the standard error is \(\sigma/\sqrt n\). The sample proportion has a distribution related to the binomial distribution, while the CLT explains the normal approximation of the mean when conditions are suitable. When \(\sigma\) is unknown and the population is normal, the sample mean standardized by S follows a t-distribution; standardized sample variance relates to chi-squared. Inference quality also depends on the sampling design, bias, consistency, and non-sampling error, so probability formulas must always be interpreted together with their assumptions.
