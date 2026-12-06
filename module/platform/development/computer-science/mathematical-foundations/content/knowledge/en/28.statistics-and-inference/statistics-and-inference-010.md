# Sample size, effect size, and practical significance

When evaluating a software change, we can measure response time before and after optimization, error rate between two versions, or the proportion of users completing a workflow. A result can be statistically significant yet too small for users to notice; conversely, an operationally substantial improvement may not yet reach statistical significance if data is too scarce or too variable.

Three concepts that must be considered together are **sample size**, **effect size**, and **practical significance**. Sample size indicates how many units are observed; effect size describes the magnitude of a difference or relationship; practical significance evaluates whether that magnitude is important enough to change decisions. They help design experiments, read A/B testing results, and avoid drawing conclusions based solely on a single p-value.

## 1. What is sample size?

**Sample size**, usually denoted \(n\), is the number of units observed or included in the analysis. A unit can be a user, HTTP request, transaction, server, algorithm run, or another object depending on study design.

Examples:

- Measuring response times of 500 requests: sample size is 500 requests.
- Comparing two interfaces with 1,000 users per group: total sample size is 2,000 users, each group having \(n=1,000\).
- Running a randomized algorithm 200 times: sample size is 200 runs if each run is an independent observation unit by design.

One must distinguish **number of data rows** from the number of independent units. If one user generates 100 events, those 100 events are not necessarily equivalent to 100 independent users. Repeated or clustered structures affect the actual amount of information in the sample.

## 2. Why does sample size matter?

When observations are independent and have the same finite variance \(\sigma^2\), the variance of the sample mean is:

\[
\operatorname{Var}(\overline X)=\frac{\sigma^2}{n}.
\]

Standard error of the sample mean:

\[
\boxed{SE(\overline X)=\frac{\sigma}{\sqrt n}}.
\]

Hence:

- Increasing sample size decreases standard error.
- To cut standard error in half, sample size usually needs to be quadrupled.
- Increasing sample size enables more precise estimates when the design and model fit.

However, large samples do not automatically fix selection bias, measurement errors, systematic missing data, or wrong analytical models. One million biased observations can still lead to a biased conclusion.

## 3. Effect size

**Effect size** describes the magnitude of the difference, impact, or relationship of interest to a study. It answers the question "how big is the effect?", while hypothesis testing usually focuses on "does the data provide enough evidence against the no-effect hypothesis?".

There are two common groups of measures:

1. **Measures in original units:** a 10 ms difference, a 2-percentage-point drop in error rate, an increase of 5 transactions per second.
2. **Standardized measures:** dividing the effect by a measure of variability or using a unitless metric, enabling comparisons across scales.

When making engineering decisions, report both the magnitude in original units and an appropriate standardized measure. Original units are usually easier to interpret operationally.

### 3.1. Mean difference

If the treatment group has mean \(\overline X_1\) and the control group has mean \(\overline X_0\), the sample mean difference is:

\[
\boxed{\widehat\Delta=\overline X_1-\overline X_0}.
\]

For example, average response time drops from 200 ms to 190 ms:

\[
\widehat\Delta=190-200=-10\text{ ms}.
\]

The negative sign indicates reduced time. The improvement can be reported in magnitude as 10 ms, provided the comparison direction and effect definition are clearly stated to avoid sign confusion.

### 3.2. Cohen's \(d\)

For two independent groups with roughly comparable standard deviations, the standardized effect size Cohen's \(d\) is commonly computed as:

\[
\boxed{d=\frac{\mu_1-\mu_0}{\sigma}},
\]

where \(\sigma\) is the common standard deviation or pooled standard deviation estimated from both groups.

With pooled sample standard deviation:

\[
s_p=
\sqrt{
\frac{(n_1-1)s_1^2+(n_0-1)s_0^2}
{n_1+n_0-2}
}.
\]

Estimated Cohen's \(d\):

\[
\widehat d=\frac{\overline X_1-\overline X_0}{s_p}.
\]

Some reference conventions often treat \(d\approx0.2\) as small, \(d\approx0.5\) as medium, and \(d\approx0.8\) as large. These are only general descriptive benchmarks, not universal standards. In a system with millions of transactions, a very small improvement per transaction can generate large benefits; in safety systems, a small change in severe error rate can be critical.

### 3.3. Effect size for proportions

For two proportions \(p_1,p_0\), the absolute effect is:

\[
\Delta_p=p_1-p_0.
\]

Relative effects can be expressed by a ratio:

\[
RR=\frac{p_1}{p_0},
\]

or relative reduction:

\[
\text{Relative reduction}
=\frac{p_0-p_1}{p_0}.
\]

For example, the error rate drops from 4% to 3%:

- Absolute difference: a decrease of 1 percentage point.
- Relative reduction: \((4\%-3\%)/4\%=25\%\).

Both descriptions are accurate but emphasize different aspects. Avoid calling a drop from 4% to 3% a "1% decrease" because that phrasing easily confuses 1 percentage point with 1 percent relative.

### 3.4. Some other measures

Depending on data type and question, one may use:

| Outcome type | Common effect measures |
|---|---|
| Two means | Mean difference, Cohen's \(d\), Hedges' \(g\) |
| Two proportions | Proportion difference, risk ratio, odds ratio |
| Two continuous variables | Correlation coefficient \(r\) |
| Contingency table | Cramér's \(V\), odds ratio |
| Time to event | Hazard ratio or survival time difference |

No single effect measure fits all data. Choose a measure matching the design and analytical objective.

## 4. Statistical significance and practical significance

**Statistical significance** is a conclusion under a chosen testing rule, usually based on significance level \(\alpha\) and the p-value. If \(p\text{-value}<\alpha\), we reject the null hypothesis under that test.

**Practical significance** asks whether the effect is large enough to make a difference worth caring about in the application context.

The two concepts are not identical:

- Very large samples can make a very small effect statistically significant.
- Small samples may fail to detect an operationally substantial effect.
- A small p-value does not tell whether an effect is large or important.
- A large p-value does not prove the effect is 0.

For example, a change that reduces average response time by 0.2 ms in a system with low variability and millions of measurements can yield a very small \(p\text{-value}\). Yet if operational thresholds only care about improvements of 5 ms or more, that change may lack practical significance.

## 5. Practically meaningful effect threshold

Before collecting data, one should define the **minimum practically important effect** (sometimes called minimum relevant effect). Denote the magnitude of this threshold as \(\Delta_{\min}\).

Examples:

- Reducing response time by at least 5 ms to justify deployment cost.
- Reducing error rate by at least 0.5 percentage points to warrant changing procedures.
- Increasing task completion rate by at least 2 percentage points to improve experience clearly enough.

The threshold must come from product requirements, costs, risks, or operational goals; it must not be picked after viewing results just to make conclusions favorable.

A useful interpretation is to inspect the effect's confidence interval:

- If the entire confidence interval lies beyond the negligible-effect region in the beneficial direction, the data supports both a difference and a practical level of improvement.
- If the confidence interval contains both 0 and important effects, the result remains uncertain.
- If the confidence interval is very narrow and lies entirely within the region of effects smaller than \(\Delta_{\min}\), one can conclude that any effect, if present, is smaller than the threshold of interest under the model.

## 6. Confidence intervals and precision

A confidence interval (CI) provides a range of values compatible with the data and estimation method at the chosen confidence level.

For a sample mean from independent data with finite variance and appropriate normal approximation conditions, an approximate \(1-\alpha\) confidence interval is:

\[
\overline X\pm z_{1-\alpha/2}\frac{s}{\sqrt n}.
\]

Where:

- \(\overline X\): sample mean.
- \(s\): sample standard deviation.
- \(n\): sample size.
- \(z_{1-\alpha/2}\): quantile of the standard normal.

Confidence interval width decreases at rate \(1/\sqrt n\), if other factors stay constant. To cut the margin of error in half, roughly four times as many observations are usually needed.

For the difference between two means of two independent groups, the approximate standard error is:

\[
SE(\overline X_1-\overline X_0)
=\sqrt{\frac{s_1^2}{n_1}+\frac{s_0^2}{n_0}}.
\]

Approximate confidence interval:

\[
(\overline X_1-\overline X_0)
\pm z_{1-\alpha/2}
SE(\overline X_1-\overline X_0).
\]

When sample size is small or distributional assumptions do not hold, other confidence interval methods are needed, such as the \(t\) distribution, bootstrap, or data-specific methods.

## 7. Statistical power

**Statistical power** is the probability of rejecting the null hypothesis when a specific effect actually exists under the model:

\[
\boxed{\text{Power}=1-\beta},
\]

where \(\beta\) is the probability of Type II error (failing to reject the null hypothesis even though the alternative hypothesis is true).

Factors affecting power:

- Sample size \(n\): increasing sample size usually increases power.
- Effect size: larger effects are easier to detect.
- Significance level \(\alpha\): increasing \(\alpha\) usually raises power but also increases Type I error risk.
- Variability: large variance makes effects harder to detect.
- Design and analysis method: pairing, stratification, or repeated measures can change the standard error.

In practice, 80% or 90% power is often used as a design target. This is a contextual convention, not a guarantee that study results are certainly right.

## 8. Sample size calculation for two independent means

Suppose a design compares two independent groups with equal sample sizes, roughly equal variances \(\sigma^2\), a two-sided test at significance level \(\alpha\), target power \(1-\beta\), and aims to detect a minimum difference \(\Delta\).

Approximate sample size formula **per group**:

\[
\boxed{
n\approx
\frac{2\sigma^2\left(z_{1-\alpha/2}+z_{1-\beta}\right)^2}
{\Delta^2}
}
\]

This is a normal-based approximation used for two groups with equal allocation and roughly common variance. Real designs may require adjusted formulas.

If using the standardized effect size \(d=\Delta/\sigma\):

\[
\boxed{
n\approx
\frac{2\left(z_{1-\alpha/2}+z_{1-\beta}\right)^2}{d^2}
}.
\]

### 8.1. Sample size calculation example

Suppose:

- Two-sided significance level: \(\alpha=0.05\), so \(z_{1-\alpha/2}\approx1.96\).
- Target power: 80%, so \(z_{1-\beta}\approx0.84\).
- Standardized effect size to detect: \(d=0.5\).

Then:

\[
\begin{aligned}
n
&\approx\frac{2(1.96+0.84)^2}{0.5^2}\\
&=\frac{2(2.8)^2}{0.25}\\
&=\frac{15.68}{0.25}\\
&=62.72.
\end{aligned}
\]

Rounding up, about 63 units per group are needed, totaling 126 units. This is an approximate result for planning; formal analysis should use power tools matching the specific test, distribution, and design.

## 9. Sample size calculation for a proportion

To estimate a proportion \(p\) with absolute margin of error \(E\) at approximate confidence level \(1-\alpha\), the approximate formula is:

\[
\boxed{
n\approx\frac{z_{1-\alpha/2}^2p(1-p)}{E^2}.
}
\]

If \(p\) is unknown, choose \(p=0.5\) for a conservative sample size because \(p(1-p)\) achieves its maximum at 0.5.

For example, to estimate a proportion with 95% confidence and a 0.05 margin of error:

\[
n\approx
\frac{1.96^2\cdot0.5\cdot0.5}{0.05^2}
\approx384.16.
\]

Rounding up requires at least about 385 observations under this approximation. The formula assumes suitable sampling and independent observations; for finite populations or clustered designs, adjustment is needed.

## 10. Practical adjustments to sample size

Sample sizes calculated from ideal formulas usually need adjustment for design and data quality.

### 10.1. Provision for missing or invalid data

If the expected data-loss rate is \(r\), the initial sample size to recruit or collect is:

\[
\boxed{n_{\text{planned}}=\frac{n_{\text{required}}}{1-r}}.
\]

For example, needing 126 analysis units and expecting 10% loss:

\[
n_{\text{planned}}=\frac{126}{0.9}=140.
\]

### 10.2. Clustered design

If observations lie in clusters, for instance many requests coming from the same user or many users belonging to the same organization, observations within a cluster can be correlated.

With average cluster size \(m\) and intracluster correlation coefficient \(\rho\), the approximate design effect is:

\[
\boxed{DE=1+(m-1)\rho}.
\]

The required sample size can be multiplied by \(DE\) to compensate for reduced information:

\[
n_{\text{cluster}}\approx n_{\text{simple}}\cdot DE.
\]

This is an approximate formula for simple cluster designs with relatively uniform cluster sizes. Complex designs require dedicated calculation methods.

### 10.3. Unequal allocation between groups

If two groups have different sample sizes, the standard error of the mean difference is:

\[
SE=\sqrt{\frac{\sigma_1^2}{n_1}+\frac{\sigma_0^2}{n_0}}.
\]

Equal allocation is usually efficient when costs and variances of both groups are similar. If one group is more expensive or has different variance, optimal allocation may be unequal.

### 10.4. Finite population

When sampling randomly without replacement from a finite population of size \(N\), a large sampling fraction can make the standard error smaller than in a very large population model. For estimating a mean, the finite population correction factor usually takes the form:

\[
\sqrt{\frac{N-n}{N-1}}.
\]

Use this factor only when the sampling mechanism and design fit; do not apply it mechanically to streaming data or convenience samples.

## 11. A/B testing example: statistical and practical

A product team tests a new interface. Average task completion time:

| Group | Users | Mean | Standard deviation |
|---|---:|---:|---:|
| Control | 1,000 | 50 seconds | 20 seconds |
| Treatment | 1,000 | 48 seconds | 20 seconds |

Difference:

\[
\widehat\Delta=48-50=-2\text{ seconds}.
\]

Pooled standard deviation is approximately 20 seconds, so:

\[
\widehat d=\frac{-2}{20}=-0.1.
\]

The standardized effect is small. If the organization prespecified that at least a 5-second reduction is needed to be worth deploying, the observed 2-second drop does not meet that practical threshold.

However, to draw a full conclusion one needs to check the confidence interval of the difference, analysis method, and secondary metrics. One cannot rely solely on \(d=-0.1\) to conclude the change has no value; a small improvement can still be worthwhile if applied across a huge user base or with negligible deployment cost.

## 12. Reading results when sample size is large or small

### 12.1. Large sample and small effect

When \(n\) is very large, standard error can be tiny. A small difference can be estimated precisely enough for a test to reject the null hypothesis.

That does not equate to an important effect. One must compare the estimate and confidence interval with the defined practical effect threshold.

### 12.2. Small sample and large effect

A large effect in a small sample can have a wide confidence interval. The result may suggest a substantial improvement yet still carry high uncertainty about the true magnitude.

One should not treat "not statistically significant" as evidence that two options are equivalent. To prove equivalence or non-inferiority, a corresponding test design and a prespecified equivalence margin are needed.

### 12.3. Confidence intervals matter more than a single threshold

The p-value only summarizes the compatibility of data with the null hypothesis under the test model. Confidence intervals help show:

- Effect direction.
- Estimated magnitude.
- Degree of uncertainty.
- Effect values still consistent with the data.

Effect estimates and confidence intervals should be reported alongside the p-value, rather than writing only "significant" or "not significant".

## 13. Factors that distort sample size planning

A sample size calculation is only reliable when inputs and design accurately reflect the study:

- **Unsuitable variance estimate:** using small pilot data can underestimate variability.
- **Choosing too large a target effect:** leads to low sample size and insufficient power to detect smaller yet still important effects.
- **Multiple primary metrics:** testing many hypotheses increases false positive probability unless adjusted.
- **Subgroup analyses:** splitting data after collection makes each subgroup smaller than planned.
- **Dependent observations:** the number of data rows can far exceed the number of independent units.
- **Optional stopping:** checking results continuously and stopping as soon as p is small can distort Type I error unless an appropriate sequential design is used.
- **Changing metric definitions:** altering the outcome variable after viewing data weakens confirmatory interpretation.

One should prespecify the primary outcome, minimum effect of interest, significance level, power, stopping rules, and missing-data handling.

## 14. Study design procedure

A practical procedure:

1. **Define the question:** what is being compared, on which observation unit?
2. **Choose primary metric:** time, rate, error count, or another quantity.
3. **Define minimum effect of interest:** what improvement is enough to change decisions?
4. **Estimate variability:** use historical data, pilot studies, or well-founded assumptions.
5. **Choose significance level and power:** for example \(\alpha=0.05\), power \(=0.8\), depending on Type I and II error costs.
6. **Compute sample size:** use formulas or tools suited to the design.
7. **Adjust design:** missing data, clustering, unequal allocation, finite sampling.
8. **Preregister analysis:** state clearly the primary metric, hypotheses, and stopping rules.
9. **Report effect and uncertainty:** estimate in original units, standardized measure if useful, confidence interval, and p-value.
10. **Assess practical value:** compare against product thresholds, cost, risk, and deployment scale.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Assuming larger samples always mean true conclusions | Large samples do not remove bias and measurement error | Check sampling method and data quality |
| Confusing statistical significance with practical significance | p-values do not measure magnitude or business value | Report effect in original units and practical thresholds |
| Reporting only the p-value | Does not convey magnitude and uncertainty of the effect | Report estimate and confidence interval |
| Not defining target effect in advance | Threshold might be picked after seeing data | Set \(\Delta_{\min}\) before collection |
| Counting sample size by rows instead of independent units | Repeated/clustered data yields lower information | Identify unit of analysis and design effect |
| Forgetting allowance for missing data | Final analysis sample size falls below requirement | Adjust by expected loss rate |
| Using Cohen's \(d\) for every data type | Measure does not suit all outcome variables | Choose effect size matching data type |
| Interpreting non-significance as no effect | May stem from small sample or large uncertainty | Inspect confidence interval and power |
| Increasing sample size after viewing p-value without a plan | Can distort test error rates | Use sequential designs and valid stopping rules |
| Ignoring deployment cost and risk | A significant effect may not be worth shipping | Evaluate net benefit and operational thresholds |

## 16. Self-check exercises

**Question 1.** What is sample size? Why does the number of recorded events not necessarily equal the number of independent units?

**Question 2.** Distinguish effect size in original units from standardized effect size.

**Question 3.** Two groups have means 100 and 94, pooled standard deviation 20. Compute Cohen's \(d\).

**Question 4.** Why can a very small effect be statistically significant when sample size is very large?

**Question 5.** To cut the standard error of the sample mean in half, how must sample size change?

**Question 6.** With \(\alpha=0.05\), 80% power, and \(d=0.5\), what is the approximate formula for sample size per group for two independent means?

**Question 7.** If 180 analysis units are needed and 10% loss is expected, roughly how many units must be collected initially?

**Question 8.** A result has \(p\text{-value}=0.001\) yet an effect much smaller than operational thresholds. What can be concluded?

### Suggested answers

1. It is the number of observation/analysis units. Multiple events from the same user or cluster can be dependent, and thus do not carry the same information as independent units.
2. Original measures retain units like ms or percentage points; standardized measures divide by variability or use unitless ratios.
3. \(d=(94-100)/20=-0.3\); magnitude is 0.3.
4. Because standard error shrinks as \(1/\sqrt n\), even a small effect can be estimated precisely enough to reject the null hypothesis.
5. Increase sample size roughly fourfold.
6. \(n\approx2(1.96+0.84)^2/0.5^2\approx63\) per group under the normal approximation.
7. \(n_{\text{planned}}=180/0.9=200\) units.
8. There is statistical evidence of a difference under the test model, yet the effect may lack practical significance; check confidence interval, cost, and operational thresholds.

## Conclusion

Sample size governs precision and analytical power, while effect size describes the magnitude of a difference or relationship. Statistical significance does not automatically imply practical significance: one must compare the effect and confidence interval against meaningful thresholds in the application context. Sample size planning should rely on the minimum effect of interest, variability, significance level, power, and sampling structure; then adjust for missing data or clustering. In system evaluation and A/B testing, reporting sample size, effect in original units, an appropriate standardized measure, and confidence intervals simultaneously makes decisions more transparent.
