# Confidence intervals and proper interpretation

In **Computer Science Mathematical Foundations**, data is often collected from a sample of runs, requests, users, or trials. We want to use the sample to estimate a quantity of the entire system, such as average response time, failed request rate, or server load variability. A single estimated number does not convey the degree of uncertainty from observing only one sample.

A **confidence interval** (CI) provides an interval of plausible values for a population parameter along with the confidence level of the interval-construction method. Confidence intervals combine a sample estimate with its standard error and a critical value from the sampling distribution. Proper interpretation requires distinguishing a fixed parameter from a random interval, understanding the method's assumptions, and not turning the confidence level into a posterior probability of the parameter.

This lesson presents the frequentist meaning of confidence level, how to construct intervals for means, proportions, differences, and variances, and introduces bootstrap, sample size selection, simultaneous intervals, and common interpretation mistakes.

## 1. Population parameter and sample estimate

A **population** is the entire set of objects or processes about which we want to draw conclusions. A **sample** is the set of observations drawn from the population via a sampling mechanism.

A **population parameter** is a fixed quantity describing the population, for example:

- \(\mu\): population mean.
- \(\sigma^2\): population variance.
- \(p\): population proportion having a characteristic.
- \(\mu_1-\mu_2\): difference between two population means.

The parameter is usually unknown. We use a **sample statistic** as an estimator:

- \(\bar X\) estimates \(\mu\).
- \(S^2\) estimates \(\sigma^2\).
- \(\hat p\) estimates \(p\).

Because the sample is random, the sample statistic varies across sampling runs. Hence, an estimate from a sample also varies and has sampling error.

## 2. What is a confidence interval?

A confidence interval has the form:

\[
\boxed{[L(X_1,\ldots,X_n),\ U(X_1,\ldots,X_n)]}
\]

where the two endpoints are computed from sample data. Before sampling, the two endpoints are random variables. After observing the data, they become two concrete numbers.

At confidence level \(1-\alpha\), an interval-construction method has **coverage probability** equal to \(1-\alpha\) if across many repeated samples under the model:

\[
P_\theta\bigl(L(X)\leq\theta\leq U(X)\bigr)=1-\alpha.
\]

Here \(\theta\) is the fixed population parameter. The probability is over the possible samples that could be drawn, while the parameter does not change across sampling runs.

For example, a method producing a 95% confidence interval means that if the sampling and interval-construction procedure were repeated very many times under the same conditions, approximately 95% of the resulting intervals would contain the true parameter.

## 3. Proper interpretation of the 95% confidence level

Suppose from a sample, we compute a 95% confidence interval for average response time as:

\[
[120,\ 145]\text{ ms}.
\]

The exact frequentist interpretation is: **the method used has 95% coverage in repeated sampling under the model's assumptions**. The concrete interval \([120,145]\) ms is an observed outcome.

One should not interpret that after observing the data, the probability that the fixed parameter lies in this particular interval is 95%. In the frequentist approach, the parameter is fixed; it is the interval that is the random quantity before sampling.

In practical communication, people often say "we are 95% confident that the parameter lies in the interval." This phrasing is shorthand for the method's coverage, not a posterior probability of the parameter.

A 95% confidence level also does not mean:

- 95% of observed data lies in the interval.
- 95% of future observations will lie in the interval.
- 95% of the population parameters lie in the interval.
- The interval contains 95% of the population.

Those goals require other concepts such as prediction intervals or tolerance intervals.

## 4. Confidence level, significance level, and critical value

The confidence level is usually denoted \(1-\alpha\), where \(\alpha\) is the target non-coverage probability in repeated sampling.

| Confidence level | \(\alpha\) | Probability in each tail for a two-sided interval |
|---:|---:|---:|
| 90% | 0.10 | 0.05 |
| 95% | 0.05 | 0.025 |
| 99% | 0.01 | 0.005 |

For an equal-tailed two-sided interval, we split \(\alpha\) equally between both tails of the reference distribution. The **critical value** \(z_{1-\alpha/2}\) or \(t_{1-\alpha/2,\nu}\) determines the width of the interval.

A higher confidence level usually yields a larger critical value, so the interval is wider if all other factors stay fixed. In exchange, the method aims to cover the parameter in a higher proportion of repetitions.

## 5. Point estimate, standard error, and margin of error

A confidence interval typically has the structure:

\[
\boxed{
\text{point estimate}
\ \pm\
\text{critical value}\times\text{standard error}
}.
\]

The **standard error** (SE) is the standard deviation of the sampling distribution of a statistic. It measures the variation of the estimator across samples, not the standard deviation of individual observations.

The **margin of error** (ME) is the half-width of a symmetric interval:

\[
ME=\text{critical value}\times SE.
\]

For an interval of the form \([\hat\theta-ME,\hat\theta+ME]\), the total width of the interval is \(2ME\).

Factors that typically make the standard error smaller:

- Increasing sample size, if observations are independent and the sampling mechanism is appropriate.
- Reducing population variability.
- Using a more efficient sampling design.

Larger sample sizes typically make intervals narrower, but do not automatically fix biases from unrepresentative sampling, systematic missing data, or faulty measurement.

## 6. Confidence interval for the mean when population standard deviation is known

Suppose \(X_1,\ldots,X_n\) is an independent sample from a population with mean \(\mu\) and known population standard deviation \(\sigma\). If the population is normal, or the normal approximation of the sample mean is sufficiently good, a two-sided confidence interval at level \(1-\alpha\) is:

\[
\boxed{
\bar x
\pm
z_{1-\alpha/2}\frac{\sigma}{\sqrt n}
}.
\]

Where:

- \(\bar x\) is the sample mean.
- \(\sigma/\sqrt n\) is the standard error of the sample mean.
- \(z_{1-\alpha/2}\) is the quantile of the standard normal distribution.

At the 95% confidence level, \(z_{0.975}\approx1.96\).

The case where \(\sigma\) is known exactly is uncommon in practice. This formula is important theoretically and is usually the basis for understanding other formulas.

## 7. Confidence interval for the mean when standard deviation is unknown

Usually, \(\sigma\) is unknown and replaced by the sample standard deviation \(s\). If the sample is drawn from a normal population, we use Student's distribution:

\[
\boxed{
\bar x
\pm
t_{1-\alpha/2,\ n-1}
\frac{s}{\sqrt n}
}.
\]

The degrees of freedom is \(n-1\). The \(t\) distribution has heavier tails than the normal distribution, reflecting the additional uncertainty from having to estimate \(\sigma\) from the sample.

For large samples, the \(t\) quantile approaches the normal quantile. For small samples, use the \(t\) distribution instead of automatically using 1.96.

The \(t\) formula for the mean confidence interval is exact if observations are independent from a normal population. When the population is non-normal, if the sample is large enough and there are no severe issues such as excessively heavy tails or dominating outliers, the approximation can be useful; data and sampling design must be examined.

## 8. Example of computing a confidence interval for response time

A team measures the response times of 25 independent runs. The sample mean is 72 ms and the sample standard deviation is 10 ms. We want to compute a 95% confidence interval for the population mean.

We have:

\[
n=25,\qquad \bar x=72,\qquad s=10.
\]

Standard error:

\[
SE=\frac{s}{\sqrt n}=\frac{10}{5}=2\text{ ms}.
\]

With 24 degrees of freedom:

\[
t_{0.975,24}\approx2.064.
\]

Margin of error:

\[
ME=2.064\times2=4.128\text{ ms}.
\]

Confidence interval:

\[
\begin{aligned}
72\pm4.128
&=[67.872,\ 76.128]\\
&\approx[67.87,\ 76.13]\text{ ms}.
\end{aligned}
\]

By the \(t\) method and suitable assumptions, this is a 95% confidence interval for the average response time. This interval estimates the population mean; it does not describe where 95% of individual run response times fall.

## 9. Confidence interval for a population proportion

Suppose each observation is a binary outcome: success/failure, error/no error, or having/not having a characteristic; the sample is drawn via a mechanism matching the binomial model, typically independent observations with the same success probability. Let \(p\) be the population proportion and:

\[
\hat p=\frac{x}{n}
\]

be the sample proportion, with \(x\) successes in \(n\) observations.

A simple formula is the Wald interval:

\[
\hat p\pm
z_{1-\alpha/2}
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

However, the Wald interval can perform poorly when sample size is small or the proportion is near 0 or 1; sometimes it produces endpoints outside \([0,1]\). Therefore, in practice one should prefer methods with better properties, such as the Wilson interval.

### Wilson interval

Set \(z=z_{1-\alpha/2}\). The center of the Wilson interval is:

\[
C=
\frac{
\hat p+\frac{z^2}{2n}
}{
1+\frac{z^2}{n}
}.
\]

The half-width is:

\[
H=
\frac{z}{
1+\frac{z^2}{n}
}
\sqrt{
\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}
}.
\]

Wilson interval:

\[
\boxed{[C-H,\ C+H]}.
\]

This construction usually yields more stable results than Wald, especially for small or large proportions and moderate sample sizes.

### Example

Out of 200 sampled requests, 24 requests failed:

\[
\hat p=\frac{24}{200}=0.12.
\]

At the 95% confidence level, \(z\approx1.96\). Substituting into the Wilson formula yields approximately:

\[
[0.082,\ 0.172].
\]

We can report an estimated failure rate of 12%, with a 95% Wilson confidence interval of approximately 8.2% to 17.2%. The interval reflects sampling uncertainty about the population proportion, not the error rate of 95% of requests.

## 10. Confidence interval for the difference of two independent means

When comparing two system configurations, we often want to estimate:

\[
\mu_1-\mu_2.
\]

For example, \(\mu_1\) and \(\mu_2\) could be the average response times of two service versions. With two independent samples, not necessarily having equal variances, the Welch interval with approximate degrees of freedom is a common choice:

\[
\boxed{
(\bar x_1-\bar x_2)
\pm
t_{1-\alpha/2,\nu}
\sqrt{\frac{s_1^2}{n_1}+\frac{s_2^2}{n_2}}
}.
\]

Degrees of freedom are approximated by the Welch–Satterthwaite formula. Set:

\[
a=\frac{s_1^2}{n_1},\qquad b=\frac{s_2^2}{n_2},
\]

then:

\[
\nu\approx
\frac{(a+b)^2}{
\frac{a^2}{n_1-1}+\frac{b^2}{n_2-1}
}.
\]

If the interval for \(\mu_1-\mu_2\) contains 0, the data does not yet show a clear difference at the corresponding level under this method. That does not prove the two configurations are equivalent; to conclude equivalence, an equivalence test design and a prespecified equivalence margin are needed.

## 11. Confidence interval for paired data

If each subject is measured twice or two methods are applied to the same unit, the two samples are not independent. We analyze **paired differences**:

\[
D_i=X_i-Y_i.
\]

Compute the mean difference \(\bar d\) and the standard deviation of the differences \(s_d\). If the differences are independent and normally distributed, or the sample size is large enough for the approximation to hold, a confidence interval for the mean difference is:

\[
\boxed{
\bar d\pm
t_{1-\alpha/2,n-1}\frac{s_d}{\sqrt n}
}.
\]

For example, measuring the same set of requests before and after optimization helps remove part of the variation across requests. Using the two-independent-samples formula in a paired setting ignores the dependence structure and can distort the standard error.

One must identify the design before choosing a formula: two independent groups or two measurements on the same unit.

## 12. Confidence interval for variance

If an independent sample is drawn from a normal population, we have:

\[
\frac{(n-1)S^2}{\sigma^2}
\sim\chi^2_{n-1}.
\]

Let \(\chi^2_{q,\nu}\) be the \(q\)-th quantile of the chi-squared distribution with \(\nu\) degrees of freedom. A \(1-\alpha\) confidence interval for the population variance is:

\[
\boxed{
\left[
\frac{(n-1)s^2}{\chi^2_{1-\alpha/2,n-1}},
\quad
\frac{(n-1)s^2}{\chi^2_{\alpha/2,n-1}}
\right]
}.
\]

This interval is usually asymmetric around \(s^2\). It relies strongly on the normal-population assumption; if the data has heavy tails or strong skewness, the chi-squared interval can be unreliable.

To obtain an interval for the standard deviation \(\sigma\), take the square root of both endpoints because square root is an increasing function on non-negative numbers.

## 13. Bootstrap confidence intervals

When theoretical formulas are hard to apply or the target statistic has a complex sampling distribution, **bootstrap** can be used.

Basic bootstrap procedure:

1. Start with an original sample of \(n\) observations.
2. Randomly draw \(n\) observations with replacement from the original sample to form a bootstrap sample.
3. Compute the statistic of interest on the bootstrap sample.
4. Repeat many times to obtain the bootstrap distribution of the statistic.
5. Use appropriate quantiles, such as \(\alpha/2\) and \(1-\alpha/2\), as endpoints of a percentile bootstrap interval.

With \(B\) repetitions, we obtain \(B\) bootstrap statistic values. A sufficiently large \(B\) helps stabilize simulated quantiles, but cannot fix an unrepresentative original sample or a flawed sampling design.

Variants like BCa (bias-corrected and accelerated) adjust for bias and acceleration of the bootstrap distribution. Bootstrap must be designed to match the data: time-series, clustered, or paired data requires resampling methods that preserve the dependence structure.

## 14. Interval width and sample size selection

For a confidence interval of the mean when \(\sigma\) is known, the margin of error is:

\[
E=z_{1-\alpha/2}\frac{\sigma}{\sqrt n}.
\]

If we want the margin of error not to exceed \(E\), the approximate required sample size is:

\[
\boxed{
n\geq
\left(\frac{z_{1-\alpha/2}\sigma}{E}\right)^2
}.
\]

After computing, round up to the next integer. If \(\sigma\) is unknown, an estimate from a pilot study or prior data can be used, while treating this as a planning sample size rather than an absolute guarantee.

For proportions, a commonly used planning formula is:

\[
n\geq
\frac{z_{1-\alpha/2}^2p(1-p)}{E^2}.
\]

If no estimate of \(p\) is available, choosing \(p=0.5\) maximizes \(p(1-p)\), producing a conservative sample size in this formula.

Three trends to remember:

- Higher confidence levels produce wider intervals when sample size stays fixed.
- Smaller target margins of error require larger sample sizes.
- Greater population variability requires larger sample sizes.

## 15. Assumptions and data quality

A confidence interval is only meaningful when the method matches how the data was generated. Check:

- **Sampling:** does the sample represent the target population?
- **Independence:** are observations truly independent, or from the same user, server, session, or cluster?
- **Distribution:** does the formula require a normal population or normal approximation?
- **Outliers:** do a few extreme values dominate the mean and standard error?
- **Measurement:** are units, clocks, logging, and event definitions consistent?
- **Missing data:** could missing observations be related to the value being measured?
- **Design:** was data collection stopped as soon as results reached a desired threshold?

A confidence interval quantifies uncertainty under the sampling model. It does not automatically account for systematic bias, sensor errors, selection bias, or environmental changes after collection.

## 16. Confidence interval, prediction interval, and tolerance interval

Three types of intervals answer three different questions.

| Type of interval | Question answered |
|---|---|
| Confidence interval | Which values are plausible for the population parameter under a method with the chosen coverage? |
| Prediction interval | Which range might a single future observation fall into? |
| Tolerance interval | Which interval contains at least a specified proportion of the population with the chosen confidence level? |

Prediction intervals are usually wider than confidence intervals for the mean because they must account for both uncertainty in the mean and variation of an individual observation.

For example, a confidence interval for average response time is not an interval containing 95% of individual request response times. If the question is "where will the response times of the next 95% of requests fall?", we need a prediction interval or an appropriate quantile model.

## 17. Confidence intervals and Bayesian credible intervals

In Bayesian inference, a **credible interval** is constructed from the posterior distribution of a parameter after combining data with a prior.

A 95% credible interval can be interpreted directly via the posterior distribution: the posterior probability that the parameter lies in the interval is 95%, given the chosen model and prior.

This differs from a 95% frequentist confidence interval, which is defined by its coverage property across repeated sampling. Both types of intervals can yield similar numerical results in some problems, but their interpretations and underlying assumptions differ.

When reporting, clearly state whether a frequentist or Bayesian method is being used.

## 18. Multiple confidence intervals and simultaneous comparison

If we construct one 95% confidence interval for a prespecified parameter, the 95% level describes the coverage of that procedure. But if very many intervals are constructed at once, the probability that all simultaneously contain their respective parameters can be lower than 95%.

For example, checking 20 performance metrics and building 20 individual 95% intervals does not guarantee that all 20 parameters are simultaneously covered at the 95% level.

A simple adjustment is **Bonferroni**. For \(m\) intervals and global error rate \(\alpha\), construct each interval at level:

\[
1-\frac{\alpha}{m}.
\]

By the union bound, the probability that at least one interval fails to cover does not exceed the sum of individual non-coverage probabilities, so simultaneous coverage is at least \(1-\alpha\). Bonferroni is easy to use but can be conservative; other methods can be more efficient when dependence structures or many hypotheses exist.

## 19. How to report a confidence interval

A clear report should state:

1. The parameter being estimated and its units.
2. The point estimate.
3. The confidence interval and confidence level.
4. The method used to construct the interval.
5. Sample size and sampling design.
6. Important assumptions or data limitations.

Example:

> Across 25 independent runs, the sample mean response time was 72 ms. The 95% Student t confidence interval for the population mean is [67.87, 76.13] ms (n = 25, df = 24). The interval assumes independent runs and a response-time distribution close enough to normal for the t method to be appropriate.

This way of reporting gives both the result and the conditions for readers to evaluate. One should not just write "the result is 95% significant" while omitting the parameter, units, method, and sample size.

## 20. Common mistakes

| Mistake | Proper understanding |
|---|---|
| Saying the probability that the fixed parameter lies in the computed interval is 95% | Frequentist 95% describes the coverage of the procedure across repeated sampling. |
| Thinking 95% of the data lies inside the confidence interval | Confidence intervals usually target a parameter, such as a mean or proportion. |
| Using a mean confidence interval to predict the next observation | Use a prediction interval for an individual future observation. |
| Using z when standard deviation is unknown and sample size is small | Typically use a t interval with \(s\) and \(n-1\) degrees of freedom when normality assumptions fit. |
| Using the two-independent-samples formula for paired data | Analyze differences within each pair. |
| Using the Wald interval for proportions in all cases | Wilson is usually more stable, especially for proportions near 0 or 1. |
| Assuming a narrow interval always means good data | A narrow interval does not fix bias, measurement error, or an unrepresentative sample. |
| Concluding two groups are equal because the difference interval contains 0 | Not seeing a clear difference is not the same as proving equivalence. |
| Creating many 95% intervals and claiming all are guaranteed 95% simultaneously | Adjustment or simultaneous interval methods are needed. |
| Treating bootstrap as a fix for all data issues | Bootstrap still depends on sample quality and resampling method. |
| Choosing sample size after peeking at results repeatedly without adjustment | Sequential peeking and stopping can distort nominal coverage. |

## 21. Self-check

**Question 1.** How is a frequentist 95% confidence interval interpreted?

**Hint:** Across repeated samples under the model, intervals built by that method contain the true parameter about 95% of the time.

**Question 2.** Does the population parameter change across sampling runs in the frequentist interpretation?

**Hint:** No. The parameter is fixed; the interval endpoints change with the sample.

**Question 3.** How does standard error differ from sample standard deviation?

**Hint:** Sample standard deviation describes dispersion of observations; standard error describes dispersion of a statistic across samples.

**Question 4.** When population standard deviation is unknown and the sample is from a normal population, which distribution is used for the mean interval?

**Hint:** Student's distribution with \(n-1\) degrees of freedom.

**Question 5.** Why is the Wilson interval usually preferred over Wald for proportions?

**Hint:** Wald can have poor coverage or endpoints outside [0,1], especially when the proportion is close to 0 or 1.

**Question 6.** When comparing before and after on the same set of subjects, how should the data be analyzed?

**Hint:** Compute the difference within each pair and construct an interval for the mean of the differences.

**Question 7.** Where does a confidence interval differ from a prediction interval?

**Hint:** One targets a population parameter; the other targets an individual future observation.

**Question 8.** If 20 separate 95% intervals are constructed, can we assert all cover simultaneously at the 95% level?

**Hint:** No. Simultaneous adjustment methods, such as Bonferroni, are needed.

**Question 9.** Does a narrow confidence interval eliminate selection bias?

**Hint:** No. Width reflects uncertainty under the model and does not automatically detect systematic biases.

## 22. Connection to upcoming topics

Confidence intervals turn a point estimate into a quantified description of sampling uncertainty. Proper use requires understanding sampling distributions, standard errors, critical values, and design assumptions. Choosing a formula depends on the target parameter, data type, and relationships among observations.

In computer science, confidence intervals help report system performance, error rates, differences between versions, and variability of randomized algorithms. Clearly state the parameter, sample size, method, and confidence level; and distinguish sampling uncertainty from data bias and from predicting a future observation.
