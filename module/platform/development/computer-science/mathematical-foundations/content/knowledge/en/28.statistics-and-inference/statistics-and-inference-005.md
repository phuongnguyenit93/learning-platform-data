# Standard error vs. standard deviation

## 1. Two different statistical questions

When measuring the response time of a service, individual requests usually do not have the same processing time. The standard deviation describes the dispersion of response times among requests. However, if we draw multiple samples of requests and compute the mean for each sample, the sample mean values also vary from one sample to another. The **standard error** describes the fluctuation of a statistic such as the sample mean across repeated samples.

The two quantities are related but answer two different questions:

- **Standard deviation (SD)** describes the dispersion of data values or of a random variable around its expectation.
- **Standard error (SE)** is the standard deviation of the sampling distribution of an estimating statistic, such as the sample mean or sample proportion.

SD speaks to the variability of the data. SE speaks to the sampling uncertainty of the statistic used to estimate a population quantity.

## 2. Sampling distribution and definition of standard error

### 2.1. A statistic is a random variable

Suppose a population has a fixed probability distribution. We draw a random sample and compute a quantity from the sample, for example the mean:

\[
\overline X=\frac{X_1+\cdots+X_n}{n}.
\]

Because the observations \(X_1,\ldots,X_n\) are random, the sample mean \(\overline X\) is also a random variable. If we repeat the sampling process many times with the same size \(n\), we obtain many different sample mean values.

The distribution of a statistic across all possible samples drawn under the sampling design is called the **sampling distribution**. This distribution shows how the statistic varies from one sample to another.

### 2.2. Definition

For an estimating statistic \(\widehat\theta\), its standard error is the standard deviation in its sampling distribution:

\[
\boxed{\operatorname{SE}(\widehat\theta)
=\sqrt{\operatorname{Var}(\widehat\theta)}.}
\]

This definition applies to many different statistics. Standard error is always tied to a specific statistic and a specific sampling model or design. Therefore, saying "standard error equals 2" without specifying which statistic the standard error belongs to is usually insufficient information.

In practice, the population variance is usually unknown. We use sample data to estimate the standard error; the computed value is the **estimated standard error**.

## 3. Standard error of the sample mean

### 3.1. Formula when population variance is known

Suppose \(X_1,\ldots,X_n\) are independent and identically distributed, with

\[
E[X_i]=\mu,\qquad \operatorname{Var}(X_i)=\sigma^2<\infty.
\]

The sample mean is

\[
\overline X=\frac1n\sum_{i=1}^{n}X_i.
\]

By linearity of expectation:

\[
E[\overline X]
=\frac1n\sum_{i=1}^{n}E[X_i]
=\mu.
\]

Because observations are independent, the variance of a sum equals the sum of variances:

\[
\begin{aligned}
\operatorname{Var}(\overline X)
&=\operatorname{Var}\left(\frac1n\sum_{i=1}^{n}X_i\right)\\
&=\frac1{n^2}\sum_{i=1}^{n}\operatorname{Var}(X_i)\\
&=\frac{n\sigma^2}{n^2}\\
&=\frac{\sigma^2}{n}.
\end{aligned}
\]

Hence the standard error of the sample mean is

\[
\boxed{\operatorname{SE}(\overline X)=\frac{\sigma}{\sqrt n}.}
\]

Here \(\sigma\) is the population standard deviation, and \(n\) is the sample size. The formula shows that the sample mean fluctuates less than individual observations as \(n\) increases.

### 3.2. Estimating standard error when population standard deviation is unknown

Usually we do not know \(\sigma\), so we replace it with the sample standard deviation:

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(X_i-\overline X)^2}.
\]

The estimated standard error of the sample mean is

\[
\boxed{\widehat{\operatorname{SE}}(\overline X)=\frac{s}{\sqrt n}.}
\]

This is the formula commonly seen in statistical reports. Remember that \(s\) measures the dispersion of observations within the sample; \(s/\sqrt n\) estimates the dispersion of the sample mean across repeated samples.

### 3.3. Example: response time

A testing team samples 25 independent requests from a service. Response times in the sample have standard deviation \(s=10\) ms. The estimated standard error of the sample mean is

\[
\widehat{\operatorname{SE}}(\overline X)
=\frac{10}{\sqrt{25}}
=\frac{10}{5}
=2\text{ ms}.
\]

Interpretation: if the process of sampling 25 requests is repeated many times under the same conditions, the sample means have a standard deviation of approximately 2 ms according to this estimate. That does not mean each request deviates from the mean by only 2 ms; the standard deviation of the sample data is still 10 ms.

## 4. Why does standard error decrease when sample size increases?

With independent observations having common variance \(\sigma^2\):

\[
\operatorname{SE}(\overline X)=\frac{\sigma}{\sqrt n}.
\]

The population standard deviation \(\sigma\) is held fixed, so the standard error decreases proportionally to the square root of the sample size.

| Sample size \(n\) | Standard error if \(\sigma=10\) |
|---:|---:|
| 1 | 10 |
| 4 | 5 |
| 25 | 2 |
| 100 | 1 |
| 400 | 0.5 |

To cut the standard error in half, the sample size must be quadrupled. To reduce it to one third, the sample size must be increased ninefold.

Increasing sample size makes the mean estimate more stable, but does not automatically remove bias from unrepresentative sampling, faulty measurement tools, or selective data. A very large sample can still produce wrong conclusions if the sampling design is flawed.

## 5. How do SD and SE differ?

| Criterion | Standard deviation (SD) | Standard error (SE) |
|---|---|---|
| Measures | Dispersion of data or a random variable | Dispersion of a statistic across repeated samples |
| Object | Observation \(X_i\) | Statistic such as \(\overline X\), sample proportion, or estimated coefficient |
| Formula with sample mean | \(s\) describes sample data dispersion | \(s/\sqrt n\) estimates dispersion of the sample mean |
| When increasing \(n\) | Sample SD does not necessarily decrease | SE of the mean typically decreases as \(1/\sqrt n\) under i.i.d. assumptions |
| Units | Same units as the data | Same units as the estimated statistic |
| Used to | Describe variation within data | Assess sampling precision and construct confidence intervals, tests |

For example, a dataset with standard deviation 10 ms and 100 observations will have an estimated standard error of the mean of \(10/\sqrt{100}=1\) ms, if the observations meet the independent and identically distributed assumptions. The two numbers do not contradict each other because they describe two different kinds of variation.

## 6. Standard error of the sample proportion

Standard error is not used only for the mean. Consider \(n\) independent Bernoulli trials, each with success probability \(p\). Set \(X_i=1\) if the \(i\)-th trial succeeds and \(X_i=0\) if it fails. The sample success proportion is

\[
\widehat p=\frac1n\sum_{i=1}^{n}X_i.
\]

For a Bernoulli variable:

\[
E[X_i]=p,\qquad \operatorname{Var}(X_i)=p(1-p).
\]

By the variance formula for the mean of independent variables:

\[
\operatorname{Var}(\widehat p)=\frac{p(1-p)}{n}.
\]

Therefore the theoretical standard error of the sample proportion is

\[
\boxed{\operatorname{SE}(\widehat p)
=\sqrt{\frac{p(1-p)}{n}}.}
\]

Because \(p\) is usually unknown, we estimate it using the sample proportion \(\widehat p\):

\[
\boxed{\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}{n}}.}
\]

For example, among 400 independently selected requests, 80 requests fail. The sample failure proportion is

\[
\widehat p=\frac{80}{400}=0,2.
\]

Estimated standard error:

\[
\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{0,2(0,8)}{400}}
=\sqrt{0,0004}
=0,02.
\]

The standard error of the proportion is 0.02, or 2 percentage points. It is not the failure rate; the observed rate is still 20%.

## 7. Standard error of the difference between two means

Suppose there are two independent samples:

- Group 1 has size \(n_1\), sample standard deviation \(s_1\).
- Group 2 has size \(n_2\), sample standard deviation \(s_2\).

If the two groups are independent, the variance of the difference of the two sample means is the sum of the variances of each mean:

\[
\operatorname{Var}(\overline X_1-\overline X_2)
=\frac{\sigma_1^2}{n_1}+\frac{\sigma_2^2}{n_2}.
\]

Substituting the sample standard deviations to estimate, we obtain

\[
\boxed{
\widehat{\operatorname{SE}}(\overline X_1-\overline X_2)
=\sqrt{\frac{s_1^2}{n_1}+\frac{s_2^2}{n_2}}.
}
\]

For example, group A has \(n_1=100\), \(s_1=8\) ms; group B has \(n_2=64\), \(s_2=6\) ms. The estimated standard error of the difference of the two means is

\[
\sqrt{\frac{8^2}{100}+\frac{6^2}{64}}
=\sqrt{0,64+0,5625}
\approx1,096\text{ ms}.
\]

The formula above relies on independence between the two samples. If the two measurements are paired on the same subjects, one must analyze the within-pair differences and compute the standard error of the differences; one must not default to the two-independent-samples formula.

## 8. Standard error and confidence intervals

Standard error is usually the main component for constructing confidence intervals. With a large sample and suitable normal approximation conditions, an approximate 95% confidence interval for the mean has the form

\[
\overline x\ \pm\ 1,96\cdot
\widehat{\operatorname{SE}}(\overline X).
\]

The coefficient 1.96 comes from the standard normal distribution. When the population is normal and variance is unknown, with an independent identically distributed sample, the exact confidence interval usually uses Student's \(t\) distribution:

\[
\overline x\ \pm\ t_{n-1,\,0,975}\frac{s}{\sqrt n},
\]

where \(t_{n-1,\,0,975}\) is the 97.5% quantile of the \(t\) distribution with \(n-1\) degrees of freedom.

For example, if \(\overline x=100\) ms and the estimated standard error is 2 ms, the approximate 95% normal-based interval is

\[
100\pm1,96(2)=[96,08;\ 103,92]\text{ ms}.
\]

A confidence interval does not state that 95% of individual observations lie in this interval. It describes the uncertainty of the estimation method: assuming the assumptions hold, if the sampling and interval-construction procedure is repeated very many times in the same way, about 95% of the resulting intervals will contain the fixed population parameter.

A small SE usually yields a narrower confidence interval if the critical value and other conditions remain unchanged. However, a narrow confidence interval does not guarantee the absence of systematic bias.

## 9. When observations are dependent

The formula \(\sigma/\sqrt n\) relies on the assumption that observations are independent and have equal variance. If the data has dependence, the variance of the mean is

\[
\operatorname{Var}(\overline X)
=\frac1{n^2}
\left(
\sum_{i=1}^{n}\operatorname{Var}(X_i)
+2\sum_{1\le i<j\le n}\operatorname{Cov}(X_i,X_j)
\right).
\]

Covariances can make the standard error larger or smaller than the independent formula. In time-series data, consecutive requests may share system load; in clustered data, observations within the same cluster may be more similar to each other than observations in different clusters.

With a simple random sample without replacement from a finite population of size \(N\), the finite population correction may appear. If \(s\) is the sample standard deviation under the \(n-1\) denominator convention, the estimated standard error of the mean takes the form

\[
\widehat{\operatorname{SE}}(\overline X)
=\frac{s}{\sqrt n}\sqrt{\frac{N-n}{N-1}}.
\]

The second square-root factor reduces the standard error when sampling a substantial fraction of a finite population. Do not use this correction for sampling with replacement or when the sampling model does not satisfy the corresponding assumptions.

## 10. Common confusions

1. **Treating SD and SE as the same.** SD describes data dispersion; SE describes variation of a statistic across samples.
2. **Thinking SE is the error of a single observation.** SE does not tell how far a specific observation deviates from the mean.
3. **Thinking increasing sample size necessarily reduces SD.** Data may remain just as dispersed; what decreases is the standard error of the mean statistic under appropriate assumptions.
4. **Using \(\sigma/\sqrt n\) when data is dependent.** One must include covariances or use methods suited to the sampling design.
5. **Confusing small SE with overall accuracy.** SE only reflects sampling variation under the model; it does not automatically measure bias from bad sampling, mismeasurement, or wrong models.
6. **Failing to state which statistic SE is measuring.** Standard error of the mean, proportion, and difference of two means have different formulas.

## 11. Applications in computer science

### 11.1. Comparing response times

When comparing the average response times of two service versions, SD shows how the times of individual requests are dispersed. SE of the mean shows how stable the sample mean would be if the measurement were repeated with new samples. A version with a large SD can still have a small SE if there are enough independent observations.

### 11.2. Estimating error rates

If \(n\) requests are randomly selected and failed ones are recorded, the sample error rate is an estimate of the population error rate. The standard error of the proportion indicates the sampling fluctuation of that estimate, supporting confidence interval construction and assessment of report precision.

### 11.3. Evaluating A/B tests

In A/B testing, we often compare means or conversion rates between two groups. The standard error of the difference between two estimates helps quantify sampling uncertainty. One must ensure appropriate group assignment, independence, sample size, and handling of multiple comparisons before interpreting results.

## 12. Procedure for computing and interpreting standard error

When solving a problem, perform the following:

1. Identify the statistic to study: mean, proportion, difference of two means, or another estimator.
2. Identify the sampling design: independent, paired, clustered, with replacement, or without replacement.
3. Write the variance formula of the statistic from the sampling model.
4. Take the square root to obtain the standard error; if population parameters are unknown, substitute sample estimates using the appropriate formula.
5. Check the independence assumption and conditions for using the formula.
6. Interpret SE in the units of the statistic, not in squared units.
7. If building a confidence interval or test, choose the appropriate distribution and critical value.
8. Report SD and SE separately when both data dispersion and precision of the mean matter.

## 13. Self-check exercises

**Exercise 1.** An independent sample has size \(n=36\) and sample standard deviation \(s=12\). Compute the estimated standard error of the mean.

\[
\widehat{\operatorname{SE}}(\overline X)
=\frac{12}{\sqrt{36}}=\frac{12}{6}=2.
\]

**Exercise 2.** A sample has standard deviation 15. If sample size increases from 25 to 100, how does the standard error of the mean change?

Initially \(SE=15/\sqrt{25}=3\). After increasing the sample, \(SE=15/\sqrt{100}=1.5\). The standard error is cut in half; data standard deviation is assumed unchanged.

**Exercise 3.** Out of 500 requests, 50 requests fail. Compute the sample error rate and estimated standard error.

\[
\widehat p=\frac{50}{500}=0,1,
\]

\[
\widehat{\operatorname{SE}}(\widehat p)
=\sqrt{\frac{0,1(0,9)}{500}}
\approx0,0134.
\]

The sample error rate is 10%, and the standard error is about 1.34 percentage points.

**Exercise 4.** Two independent groups have \(n_1=100,s_1=5\) and \(n_2=100,s_2=5\). Compute the estimated standard error of the difference of the two means.

\[
\widehat{\operatorname{SE}}(\overline X_1-\overline X_2)
=\sqrt{\frac{25}{100}+\frac{25}{100}}
=\sqrt{0,5}
\approx0,707.
\]

**Exercise 5.** Why can a very large sample still produce a wrong estimate?

Large sample size can reduce sampling variation, i.e., reduce SE, but does not automatically fix systematic bias. If the sample does not represent the population, the measurement tool is biased, or data is selected in a biased manner, the estimate can still be wrong despite a small SE.

The exercises check the SE formula for the mean, the scaling law with sample size, SE of a proportion, SE of the difference of two means, and the limitations of increasing sample size.
