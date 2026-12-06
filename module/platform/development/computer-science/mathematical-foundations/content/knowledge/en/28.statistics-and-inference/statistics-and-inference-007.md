# Null hypotheses, alternative hypotheses, and test statistics

In computer science, we often need to evaluate whether a change produces a reliable difference: does a new algorithm version reduce running time, does a new server configuration reduce latency, or is the error rate after deployment genuinely lower than before? Observed data always has random fluctuation, so a difference in a sample is not enough to conclude there is a change in the entire system.

**Hypothesis testing** provides a principled procedure to evaluate data against an assumption about the population. The procedure begins with a null hypothesis and an alternative hypothesis, selects a test statistic, determines the statistic's distribution when the null hypothesis is true, and compares the observed result against a predefined threshold of unusualness.

This lesson belongs to the **Statistics and Inference** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; learners develop the ability to reason about correctness, analyze algorithm growth, and model problems with mathematical notation and structures.

After this lesson, learners can:

- State the null hypothesis \(H_0\) and alternative hypothesis \(H_1\) as statements about population parameters.
- Distinguish left-tailed, right-tailed, and two-tailed tests.
- Choose a test statistic suited to the parameter and data assumptions.
- Determine the distribution of the test statistic when \(H_0\) is true.
- Explain significance level, rejection region, critical value, and \(p\)-value.
- Distinguish Type I error, Type II error, and statistical power.
- Perform a basic test for a mean or a proportion.
- Interpret results without equating statistical significance with practical significance or causality.

## 1. Why do we need hypothesis testing?

Suppose a development team claims that a new version of a service reduces average latency. After a trial deployment, the team measures that the average latency of the new version is 4 milliseconds lower than the old version.

There are at least two explanations:

1. The new version genuinely reduces average latency.
2. The 4-millisecond difference appeared due to random fluctuation of the sampled requests.

Hypothesis testing assesses how compatible the data is with a baseline assumption. It does not turn sample data into absolute certainty, but provides a decision rule with controlled error probability.

### 1.1. Population, sample, and parameter

- **Population** is the entire set of objects or processes about which we want to conclude, such as all requests sent to a service under defined operating conditions.
- **Sample** is the subset of data collected, such as latencies of 200 requests selected according to a sampling plan.
- **Population parameter** is a fixed but usually unknown quantity, such as mean \(\mu\), proportion \(p\), variance \(\sigma^2\), or difference between two means.
- **Sample statistic** is a quantity computed from the sample, such as sample mean \(\bar X\), sample proportion \(\hat p\), or sample variance \(S^2\).

Test hypotheses usually speak about population parameters. Sample data is used to evaluate those hypotheses.

### 1.2. Examples of testable questions

- Does the algorithm's average running time equal 100 milliseconds?
- Does the failed request rate exceed 2%?
- Do two software versions have different average latencies?
- Does the distribution of errors by type fit an assumed model?

The question must clearly define the population, parameter, data collection conditions, and direction of difference to detect.

## 2. Null hypothesis and alternative hypothesis

A statistical test typically starts with two mutually exclusive hypotheses within the scope of the question being examined.

- **Null hypothesis**, denoted \(H_0\), describes the baseline state or parameter value used as the testing reference.
- **Alternative hypothesis**, denoted \(H_1\) or \(H_a\), describes the difference or effect for which we seek supporting evidence.

For example, if \(\mu\) is the average latency of a service:

\[
H_0:\mu=100,
\qquad
H_1:\mu\ne100.
\]

The null hypothesis states that the population mean equals 100 milliseconds; the alternative hypothesis states that the mean differs from 100 milliseconds.

### 2.1. Hypotheses speak about parameters, not sample figures

A statement like:

\[
\bar x=100
\]

is a statistical description of the collected sample, not a hypothesis about a population parameter. Hypotheses are usually written in terms of parameters such as \(\mu,p,\sigma^2\), or differences between parameters.

Example:

\[
H_0:\mu_{\text{new}}-\mu_{\text{old}}=0.
\]

This is a hypothesis about the difference in population means between two versions.

### 2.2. Simple and composite hypotheses

A hypothesis is called **simple** if it fully specifies the relevant distribution or parameter value. Example:

\[
H_0:\mu=100
\]

is a simple hypothesis in a model where the distribution and remaining parameters are specified.

A **composite** hypothesis includes multiple parameter values. Example:

\[
H_1:\mu>100
\]

allows all mean values greater than 100.

In practice, the null hypothesis can also be composite, such as \(H_0:\mu\leq100\). When constructing a one-sided test, we usually calibrate at the boundary value \(\mu=100\) to control false rejection probability across the entire \(H_0\) region.

### 2.3. Example of choosing a hypothesis pair

Suppose we need to test whether a new algorithm reduces average running time relative to the 100-millisecond benchmark. Let \(\mu\) be the population average running time:

\[
H_0:\mu\geq100,
\qquad
H_1:\mu<100.
\]

The alternative hypothesis properly reflects the goal of "reducing". If the question is simply whether there is a difference, we use \(H_1:\mu\ne100\) instead of choosing a direction after seeing the data.

## 3. One-sided and two-sided tests

The form of the alternative hypothesis determines the region of outcomes treated as evidence against \(H_0\).

### 3.1. Right-tailed test

Used when the question asks whether the parameter is greater than a benchmark:

\[
H_0:\theta\leq\theta_0,
\qquad
H_1:\theta>\theta_0.
\]

Evidence against \(H_0\) lies on the right side of the test statistic's distribution.

Example: testing whether the error rate exceeds 2%.

### 3.2. Left-tailed test

Used when the question asks whether the parameter is smaller than a benchmark:

\[
H_0:\theta\geq\theta_0,
\qquad
H_1:\theta<\theta_0.
\]

Evidence against \(H_0\) lies on the left side.

Example: testing whether average processing time is below 100 milliseconds.

### 3.3. Two-tailed test

Used when differences in either direction matter:

\[
H_0:\theta=\theta_0,
\qquad
H_1:\theta\ne\theta_0.
\]

Evidence against \(H_0\) lies in both tails of the statistic's distribution.

Example: testing whether a new version changes average latency, whether latency increases or decreases.

### 3.4. Illustrating rejection regions

For a standardized statistic following the standard normal distribution \(Z\) under \(H_0\), at significance level \(\alpha=0.05\):

| Type of test | Rejection region |
|---|---|
| Right-tailed | \(Z>1.645\) |
| Left-tailed | \(Z<-1.645\) |
| Two-tailed | \(|Z|>1.96\) |

The critical values above are approximations for the standard normal distribution. For \(t\), \(\chi^2\), \(F\) distributions or exact tests, critical values depend on the distribution and degrees of freedom.

One should not choose one-sided or two-sided just to make rejection easier. The direction of the test must arise from the research question and be determined before viewing the results.

## 4. Test statistic

A **test statistic** is a function of sample data chosen so that its distribution when \(H_0\) is true is known or can be approximated.

General notation:

\[
T=T(X_1,\ldots,X_n).
\]

After collecting data, we compute the observed value \(t_{\text{obs}}\). This value shows where the data lies relative to what \(H_0\) predicts.

A good test statistic typically:

- Reflects the degree of difference between the data and the hypothesized value.
- Is standardized by variability and sample size.
- Has a well-defined reference distribution under \(H_0\).
- Matches the data type and sampling assumptions.

### 4.1. Why standardize?

A 5-millisecond difference can be huge if the standard error is only 1 millisecond, yet negligible if the standard error is 20 milliseconds.

Therefore, many test statistics take the form:

\[
\text{statistic}
=
\frac{\text{estimate}-\text{value under }H_0}
{\text{standard error}}.
\]

The numerator measures the observed discrepancy; the denominator measures the uncertainty of the estimate. A larger absolute value typically indicates data further from what \(H_0\) predicts.

### 4.2. Test statistic differs from parameter and estimator

- The parameter \(\mu\) is a population quantity.
- The estimator \(\bar X\) is a random quantity computed from the sample.
- The test statistic \(Z=(\bar X-\mu_0)/(\sigma/\sqrt n)\) is the standardized version used to compare against a reference distribution.

The three concepts are related but cannot be used interchangeably.

## 5. Distribution of the statistic under the null hypothesis

To know whether a statistic value is unusual, we need the distribution of the statistic when \(H_0\) is true. That distribution is called the **null distribution**.

For example, if observations are independent and normally distributed with known variance \(\sigma^2\), then under \(H_0:\mu=\mu_0\):

\[
Z=\frac{\bar X-\mu_0}{\sigma/\sqrt n}
\sim N(0,1).
\]

If the population variance is unknown and data satisfies the normality assumption, we usually use the statistic:

\[
T=\frac{\bar X-\mu_0}{S/\sqrt n}
\sim t_{n-1}
\]

under \(H_0\), where \(S\) is the sample standard deviation.

The null distribution depends on the hypothesis, sampling model, and assumptions. If assumptions do not fit, \(p\)-values and test decisions can be unreliable.

### 5.1. Common test distributions

| Statistic | Common reference distribution | Typical problem |
|---|---|---|
| \(Z\) | Standard normal \(N(0,1)\) | Mean with known \(\sigma\), proportions with suitable approximation |
| \(T\) | Student \(t\) | Mean with unknown \(\sigma\), especially for small samples and normal data |
| \(\chi^2\) | Chi-squared | Normal variance, goodness of fit, independence in contingency tables |
| \(F\) | Fisher \(F\) | Comparing variances in suitable models, ANOVA |

The distribution name alone does not guarantee a valid test. One must check usage conditions such as independence, distribution shape, sample size, and sampling method.

## 6. Significance level and rejection region

The **significance level**, denoted \(\alpha\), is the maximum controlled probability of rejecting \(H_0\) when \(H_0\) is true, under the chosen model and test rule.

Common levels:

\[
\alpha=0.10,\quad0.05,\quad0.01.
\]

Choosing \(\alpha=0.05\) means the test rule is designed so that the Type I error probability does not exceed 5% when the null hypothesis is true and test assumptions hold.

The significance level should be chosen before looking at the data. Choosing \(\alpha\) after knowing the result can undermine the intended error control.

### 6.1. Rejection region

The **rejection region** is the set of test statistic values extreme enough for us to reject \(H_0\).

For a right-tailed test using standard normal \(Z\):

\[
R=\{z:z>z_{1-\alpha}\}.
\]

For a left-tailed test:

\[
R=\{z:z<z_{\alpha}\}.
\]

For a two-tailed test:

\[
R=\{z:|z|>z_{1-\alpha/2}\}.
\]

The symbols \(z_q\) denote the \(q\)-th quantile of the standard normal distribution.

### 6.2. Critical values

Critical values are the boundaries of the rejection region. For example, for a standard normal two-tailed test at the 5% level, the two critical values are approximately \(-1.96\) and \(1.96\).

If the observed statistic lies outside \([-1.96,1.96]\), we reject \(H_0\) at the 5% significance level. If it lies inside the interval, we do not yet have enough evidence to reject \(H_0\) under this rule.

## 7. The p-value

The **\(p\)-value** is the probability, assuming \(H_0\) is true, of obtaining a test statistic at least as extreme as the observed result in the direction of the alternative hypothesis.

The \(p\)-value is computed under the assumption of \(H_0\), not as the probability that \(H_0\) is true.

### 7.1. Formulas by test type

If \(Z\sim N(0,1)\) under \(H_0\) and \(z_{\text{obs}}\) is observed:

- Right-tailed test:

\[
p\text{-value}=P(Z\geq z_{\text{obs}}\mid H_0).
\]

- Left-tailed test:

\[
p\text{-value}=P(Z\leq z_{\text{obs}}\mid H_0).
\]

- Symmetric two-tailed test:

\[
p\text{-value}
=2P(Z\geq|z_{\text{obs}}|\mid H_0).
\]

For asymmetric distributions, determining "at least as extreme" must rely on the specific statistic and two-sided rule; one cannot always automatically multiply the smaller tail by 2.

### 7.2. Decision rule using the p-value

Compare the \(p\)-value with the significance level \(\alpha\):

- If \(p\leq\alpha\), reject \(H_0\).
- If \(p>\alpha\), do not reject \(H_0\).

The \(p\)-value and rejection-region decision rules are equivalent if they use the same statistic, reference distribution, and significance level.

### 7.3. Proper interpretation of the p-value

A value \(p=0.03\) means: if \(H_0\) is true and the test assumptions hold, the probability of observing a result at least as extreme as the current one under the chosen rule is 3%.

It does **not** mean:

- The probability that \(H_0\) is true is 3%.
- The probability that our conclusion is wrong is 3%.
- There is a 97% chance that \(H_1\) is true.
- The observed effect has large magnitude or large practical significance.

The \(p\)-value measures incompatibility between the data and \(H_0\) within the testing model, rather than directly measuring the probabilities of hypotheses.

## 8. Type I error, Type II error, and power

Hypothesis testing can make wrong decisions. There are two fundamental types of error.

| Reality | Do not reject \(H_0\) | Reject \(H_0\) |
|---|---|---|
| \(H_0\) true | Correct decision | Type I error |
| \(H_0\) false | Type II error | Correct decision |

### 8.1. Type I error

A Type I error occurs when \(H_0\) is true yet we reject it.

The probability of Type I error is controlled by the significance level \(\alpha\):

\[
P(\text{reject }H_0\mid H_0\text{ true})\leq\alpha.
\]

In properly calibrated continuous tests, this probability usually equals \(\alpha\) at the boundary of \(H_0\).

### 8.2. Type II error

A Type II error occurs when \(H_0\) is false yet we fail to reject it. This probability is usually denoted \(\beta\), and depends on the true parameter value under the alternative hypothesis, sample size, and test design.

Failing to reject \(H_0\) does not prove \(H_0\) is true. The data may simply not be strong enough to detect a difference.

### 8.3. Statistical power

**Statistical power** is the probability of rejecting \(H_0\) when a specific value in \(H_1\) is true:

\[
\boxed{\text{Power}=1-\beta.}
\]

High power means the test has a better chance of detecting the effect under consideration.

### 8.4. Factors affecting power

Statistical power typically increases when:

- Sample size is larger.
- The true effect is larger.
- Data is less variable.
- Measurement design is more precise.
- The significance level \(\alpha\) is relaxed, holding other factors fixed.

However, increasing \(\alpha\) also increases the risk of Type I error. Test design must balance both types of error.

## 9. Complete example: testing a mean with known standard deviation

A system has an average latency benchmark of 100 milliseconds. We draw an independent random sample of 36 requests, obtaining:

\[
\bar x=104,\qquad \sigma=12.
\]

Suppose the population standard deviation \(\sigma=12\) is known and the normal model or appropriate approximation conditions hold. We want to test whether the mean differs from 100.

### 9.1. Step 1: State hypotheses

\[
H_0:\mu=100,
\qquad
H_1:\mu\ne100.
\]

This is a two-tailed test.

### 9.2. Step 2: Choose significance level

Prespecify:

\[
\alpha=0.05.
\]

### 9.3. Step 3: Compute test statistic

Since \(\sigma\) is known, use the \(Z\) statistic:

\[
Z=\frac{\bar X-\mu_0}{\sigma/\sqrt n}.
\]

Substitute numbers:

\[
\begin{aligned}
z_{\text{obs}}
&=\frac{104-100}{12/\sqrt{36}}\\
&=\frac4{2}\\
&=2.
\end{aligned}
\]

### 9.4. Step 4: Compute p-value

For a two-tailed test:

\[
p=2P(Z\geq2)\approx0.0455.
\]

### 9.5. Step 5: Make decision

Since:

\[
0.0455<0.05,
\]

we reject \(H_0\) at the 5% significance level.

### 9.6. Interpretation

The data provides statistical evidence at the 5% level that average latency differs from 100 milliseconds. The sample mean is higher than the benchmark, though a two-tailed test conclusion only states there is a difference in one of the two directions.

This result does not prove the effect has large operational significance. Whether a 4-millisecond difference matters depends on service requirements, costs, and actual variability.

## 10. Example of a one-sided test

A team wants to test whether a new version reduces average running time below 100 milliseconds. A sample of 25 independent runs is taken, with known population standard deviation 10 milliseconds and sample mean 96 milliseconds.

Statement:

\[
H_0:\mu\geq100,
\qquad
H_1:\mu<100.
\]

Choose \(\alpha=0.05\). Statistic at the boundary value \(\mu_0=100\):

\[
\begin{aligned}
z_{\text{obs}}
&=\frac{96-100}{10/\sqrt{25}}\\
&=\frac{-4}{2}\\
&=-2.
\end{aligned}
\]

Because this is a left-tailed test:

\[
p=P(Z\leq-2)\approx0.0228.
\]

We have \(0.0228<0.05\), so reject \(H_0\). The data provides evidence that average running time is less than 100 milliseconds, under the model's assumptions.

If the original goal was to test for reduced time, a left-tailed test is appropriate. One must not switch to a one-sided test after observing a sample mean below the benchmark.

## 11. Some common test statistics

### 11.1. The z-test for a mean

When population standard deviation \(\sigma\) is known, with an independent sample and suitable distributional conditions:

\[
Z=\frac{\bar X-\mu_0}{\sigma/\sqrt n}.
\]

Under \(H_0:\mu=\mu_0\), the statistic follows the standard normal distribution if the population is normal; in some large-sample cases, approximation via the central limit theorem can be used.

### 11.2. One-sample t-test

When \(\sigma\) is unknown, replace it with sample standard deviation \(S\):

\[
T=\frac{\bar X-\mu_0}{S/\sqrt n}.
\]

If the sample is independent from a normal population, under \(H_0\):

\[
T\sim t_{n-1}.
\]

The \(t\) distribution has heavier tails than the standard normal to reflect uncertainty from having to estimate standard deviation from the sample.

### 11.3. Test for a proportion

With Bernoulli data, the sample proportion is:

\[
\hat p=\frac Xn.
\]

To test \(H_0:p=p_0\), the approximate standardized statistic is:

\[
Z=
\frac{\hat p-p_0}
{\sqrt{p_0(1-p_0)/n}}.
\]

Normal approximation requires expected counts in both success and failure groups to be sufficiently large per applicable rules. With small samples or proportions very close to 0 or 1, an exact binomial test may be more appropriate.

### 11.4. Chi-squared test

The \(\chi^2\) statistic is commonly used for:

- Goodness-of-fit tests between observed and expected frequencies.
- Tests of independence between two categorical variables in contingency tables.
- Tests for the variance of a normal population in certain settings.

In frequency-table tests, pay attention to expected frequencies and approximation conditions. If cells have expected frequencies that are too small, exact methods or principled category merging may be needed.

## 12. Relationship between tests and confidence intervals

For a two-sided test at significance level \(\alpha\), there is an important relationship: if the hypothesized value \(\theta_0\) lies outside the corresponding \(100(1-\alpha)\%\) confidence interval, we typically reject \(H_0:\theta=\theta_0\) at level \(\alpha\), when both procedures use the same model and method.

For example, a two-sided test at the 5% level corresponds to a 95% confidence interval in standard setups.

Confidence intervals provide a set of parameter values still compatible with the data under the chosen procedure. Hypothesis testing evaluates a specific value or region. The two presentations complement each other.

## 13. Statistical significance and practical significance

A result with \(p<0.05\) is often called statistically significant at the 5% level. That does not automatically mean the effect is large or worth deploying.

For example, with a very large sample size, a latency difference of 0.1 milliseconds can give a small \(p\)-value, even though the improvement is negligible in operation.

When reporting, one should state:

- Effect estimate, such as mean difference.
- Confidence interval.
- \(p\)-value and chosen significance level.
- Sample size and description of sampling design.
- Practical importance of the effect.
- Assumptions and limitations of the test.

One should not merely report "significant" or "not significant" while omitting the effect magnitude.

## 14. Assumptions and limitations of tests

A test is only reliable when its assumptions match how the data was generated.

### 14.1. Independence

Many tests assume independent observations. If latency of the same server is measured continuously over time, nearby observations can be correlated due to load, caching, or system state.

Ignoring dependence can make standard errors too small and \(p\)-values no longer properly calibrated.

### 14.2. Sampling method

A convenience sample or one collected only when the system runs smoothly may not represent the target population. A test cannot automatically fix bias from the sampling design.

### 14.3. Distribution shape and outliers

The exact one-sample t-test relies on the normal population assumption. With small samples, strong outliers or skewed distributions can have substantial impact. With large samples, approximations can be more robust under some conditions, yet data structure still needs examination.

### 14.4. Multiple testing

If very many tests are run at the same \(\alpha\) level, the probability of at least one false positive can rise. When testing many metrics or groups, consider multiple-testing adjustments, such as Bonferroni or false discovery rate control, depending on the analysis goal.

### 14.5. Choosing hypotheses after viewing data

If one tries many grouping schemes, test directions, or metrics and only reports favorable results, the nominal significance level no longer reflects the true error probability of the overall process. Hypotheses, exclusion criteria, and analysis plans should be defined before viewing results whenever possible.

## 15. Procedure for conducting a test

The following procedure can be used to solve exercises or design analyses:

1. **Identify the question and population.** State the quantity about which to conclude.
2. **Select the parameter.** For example \(\mu\), \(p\), \(\mu_1-\mu_2\), or \(\sigma^2\).
3. **Write \(H_0\) and \(H_1\).** Ensure the alternative reflects a one-sided or two-sided question properly.
4. **Choose significance level \(\alpha\).** Prespecify before viewing data.
5. **Check assumptions.** Inspect sampling, independence, distribution, variance, and sample size.
6. **Choose test statistic.** Identify formula and null distribution.
7. **Compute observed statistic.** Plug in values from sample data.
8. **Compute p-value or determine rejection region.** Use the proper tail(s) according to \(H_1\).
9. **Make decision.** Reject or fail to reject \(H_0\) per the rule.
10. **Interpret in context.** Report effect size, uncertainty, practical significance, and limitations.

### 15.1. Template for presenting results

A brief report can be written as:

> Two-sided test of \(H_0:\mu=100\) versus \(H_1:\mu\ne100\), using significance level \(\alpha=0.05\). From sample \(n=36\), test statistic \(z=2.00\), \(p\text{-value}\approx0.0455\). Because \(p<0.05\), reject \(H_0\). The data provides evidence that the population mean differs from 100 under the test's assumptions.

The report must avoid saying "the probability that \(H_0\) is true is 4.55%".

## 16. Common mistakes

**Setting hypotheses about the sample mean instead of the population mean.** Hypotheses must speak about population parameters; the sample provides evidence to evaluate the hypothesis.

**Setting the alternative hypothesis after viewing data.** Choosing the test direction based on already observed results increases the risk of spurious favorable conclusions.

**Mistaking \(H_0\) as guaranteed true.** \(H_0\) is the assumption used to construct the reference distribution; the test assesses whether data has enough evidence against that assumption.

**Interpreting p-value as the probability that \(H_0\) is true.** The \(p\)-value is the probability of data as extreme as observed or more so, conditioned on \(H_0\) being true.

**Thinking \(p>\alpha\) proves \(H_0\) is true.** The proper conclusion is insufficient evidence to reject \(H_0\). The test may lack power to detect an effect.

**Confusing significance level with the error probability of a specific conclusion.** \(\alpha\) controls Type I error probability under the rule and assumptions, not the probability that the current conclusion is wrong after observing data.

**Choosing the wrong test tail.** If the question is "is there a difference", use a two-tailed test. If the prespecified question is "greater than" or "less than", choose the matching direction.

**Using an inappropriate test statistic.** For example, using a z-test with unknown population standard deviation without a suitable approximation basis, or using a t-test assuming independence when data is dependent.

**Ignoring sampling assumptions.** An algebraically valid formula does not ensure the reference distribution is right if data fails the conditions.

**Equating statistical significance with practical significance.** A small \(p\)-value does not indicate the effect is large enough to be worth deploying.

**Saying "accept \(H_0\)" when failing to reject.** This wording easily gives the impression that \(H_0\) has been proved. Say "do not reject \(H_0\)" or "insufficient evidence against \(H_0\)".

**Ignoring multiple testing.** Running many tests and picking only small-\(p\) results increases false positive risk unless adjusted or independently confirmed.

## 17. Self-check exercises

**Exercise 1 — Writing hypotheses.** A team wants to test whether average running time differs from 50 milliseconds. Write \(H_0,H_1\).

**Exercise 2 — Choosing tail.** A team wants to test whether the error rate exceeds 1%. Write an appropriate pair of hypotheses.

**Exercise 3 — Reduction test.** A new algorithm is expected to reduce average running time below 200 milliseconds. Write \(H_0,H_1\).

**Exercise 4 — z statistic.** Given \(\mu_0=100,\sigma=15,n=25,\bar x=106\). Compute the z statistic.

**Exercise 5 — Decision by p-value.** With \(\alpha=0.05\), if \(p=0.012\), what is the test decision?

**Exercise 6 — Failing to reject.** With \(\alpha=0.01\), if \(p=0.08\), can we conclude \(H_0\) is true? Explain.

**Exercise 7 — p-value.** State accurately the meaning of \(p=0.04\) in a specified test.

**Exercise 8 — Type I error.** Describe a Type I error in the context of testing whether a software version changes latency.

**Exercise 9 — Type II error and power.** If the probability of Type II error at a specific effect is \(\beta=0.20\), what is the statistical power?

**Exercise 10 — Two-tailed test.** With observed standard normal statistic \(z=2.2\), approximate the two-sided p-value. Given \(P(Z\geq2.2)\approx0.0139\).

**Exercise 11 — Practical significance.** A trial with millions of observations gives \(p<0.001\), but running time improvement is only 0.01%. State why further evaluation is needed before deployment.

**Exercise 12 — Checking assumptions.** Latency data is measured continuously on the same server, and consecutive measurements are strongly correlated. Why might a test assuming independent observations be inappropriate?

**Suggested answers:**

1. \(H_0:\mu=50\), \(H_1:\mu\ne50\).
2. \(H_0:p\leq0.01\), \(H_1:p>0.01\).
3. \(H_0:\mu\geq200\), \(H_1:\mu<200\).
4. \(z=(106-100)/(15/\sqrt{25})=6/3=2\).
5. Since \(0.012<0.05\), reject \(H_0\) at the 5% significance level.
6. No. One only concludes insufficient evidence to reject \(H_0\) at the 1% level; that does not prove \(H_0\) is true.
7. If \(H_0\) and assumptions are true, the probability of obtaining a statistic at least as extreme as observed under the chosen rule is 4%.
8. Concluding the version changes latency when in reality the latency parameter did not change per the definition of \(H_0\).
9. Power \(=1-\beta=1-0.20=0.80\), i.e., 80%.
10. \(p=2(0.0139)=0.0278\).
11. A small \(p\)-value does not show the effect is large enough to be operationally beneficial; one must examine effect size, cost, confidence intervals, and deployment risk.
12. Dependent observations alter the standard error and the distribution of the test statistic. One needs to model dependence, sample in blocks, or use methods suited to time-series data.

## 18. Learning conclusion

Hypothesis testing uses sample data to evaluate an assumption about a population parameter. \(H_0\) is the null hypothesis, and \(H_1\) is the alternative hypothesis. The shape of \(H_1\) determines a one-sided or two-sided test and the region of outcomes treated as evidence against \(H_0\).

The test statistic standardizes the deviation of data from the hypothesis by the uncertainty of the estimate. The distribution of the statistic when \(H_0\) is true enables determining critical values or \(p\)-values. Comparing the \(p\)-value against significance level \(\alpha\) yields a rule to reject or fail to reject \(H_0\).

Statistical conclusions always depend on the sampling design and assumptions. One must distinguish Type I error from Type II error, consider statistical power, report effect sizes and confidence intervals, and avoid interpreting \(p\)-values as probabilities of hypotheses being true. In computer science, this approach enables systematic evaluation of changes in performance, reliability, and system behavior.
