# Type I errors, Type II errors, and statistical power

Statistical hypothesis testing uses sample data to evaluate a claim about a population. Because only a random sample is observed, a test decision can be right or wrong. We might reject an incorrect hypothesis, yet we might also mistakenly reject a hypothesis that is actually true; conversely, we might fail to detect a difference that actually exists.

These two risks are described by **Type I error** and **Type II error**. **Statistical power** measures the ability to detect a specific effect when that effect actually exists. The three concepts relate directly to the significance threshold, sample size, variability, and effect magnitude. Understanding them helps design experiments capable of answering the question before data collection.

## 1. Hypothesis testing framework

### 1.1. Null hypothesis and alternative hypothesis

A test usually begins with two hypotheses:

- **Null hypothesis** \(H_0\): describes the baseline state, no difference, or no effect under the question being examined.
- **Alternative hypothesis** \(H_1\): describes the difference or effect for which we seek evidence.

For example, a system is thought to have an average response time of 200 ms. We want to test whether a new version changes the average time:

\[
H_0:\mu=200,\qquad H_1:\mu\ne200.
\]

If the question only cares whether the new version is faster:

\[
H_0:\mu\geq200,\qquad H_1:\mu<200.
\]

In practice, writing \(H_0:\mu=\mu_0\) is often used to specify the boundary distribution when constructing a one-sided test.

### 1.2. Test statistic

From sample data, we compute a test statistic \(T\), for example:

- Sample mean.
- Sample proportion.
- Difference between two means.
- z, t, chi-squared, or F statistic.

The distribution of T under \(H_0\) shows which values are unusual if the null hypothesis is true.

### 1.3. Decision rule

A test prespecifies a rejection region \(R\):

- If \(T\in R\), reject \(H_0\).
- If \(T\notin R\), do not reject \(H_0\).

The rule can also be expressed via the p-value: reject \(H_0\) if the p-value is no larger than the significance level \(\alpha\).

Failing to reject \(H_0\) does not mean \(H_0\) has been proved true. The result may simply mean there is not yet enough information to detect a difference.

## 2. Four possible outcomes of a test

A statistical decision has two possibilities: reject or do not reject \(H_0\). Reality also has two states: \(H_0\) true or \(H_1\) true. Combining these two dimensions yields the table:

| True state | Reject \(H_0\) | Do not reject \(H_0\) |
|---|---|---|
| \(H_0\) true | Type I error | Correct decision |
| \(H_1\) true | Correct decision | Type II error |

The two error types describe two different ways of making a wrong decision:

- Type I: reporting an effect when in reality there is no effect under \(H_0\).
- Type II: failing to detect an effect when an alternative under \(H_1\) is actually true.

## 3. Type I error and significance level \(\alpha\)

### 3.1. Definition

A Type I error occurs when the test rejects \(H_0\) even though \(H_0\) is true.

For a simple null hypothesis \(H_0\), the Type I error rate at parameter \(\theta\in H_0\) is:

\[
P_\theta(\text{reject }H_0).
\]

The significance level \(\alpha\) is the bound on Type I error probability controlled by the test design. For a general null hypothesis, an \(\alpha\)-level test usually requires:

\[
\sup_{\theta\in H_0}
P_\theta(\text{reject }H_0)\leq\alpha.
\]

For a simple null hypothesis, the condition is often written compactly as:

\[
\boxed{
P(\text{reject }H_0\mid H_0\text{ true})\leq\alpha.
}
\]

### 3.2. Meaning of \(\alpha=0.05\)

If a test is designed at the 5% significance level, that means: across repeated runs of the experiment when \(H_0\) is true and model assumptions hold, the probability of falsely rejecting \(H_0\) is controlled at no more than 5%.

This does **not** mean:

- The probability that \(H_0\) is true is 95%.
- After rejecting \(H_0\), the probability of a wrong conclusion is 5%.
- Each specific test result has a 5% chance of being wrong.

\(\alpha\) is a property of the test rule under \(H_0\), not a posterior probability of the hypothesis after looking at data.

### 3.3. Choosing the significance level

Common levels are 0.10, 0.05, and 0.01. Which level to choose depends on the consequences of false rejection:

- In initial exploratory trials, a wider threshold may be acceptable if results will be independently confirmed.
- In safety checks or high-consequence decisions, stricter Type I error control may be needed.
- In analyses of many hypotheses, the error rate across the whole family of tests must be considered.

The level \(\alpha\) should be determined before viewing results to avoid tuning the threshold to the data.

### 3.4. P-value and \(\alpha\)

The p-value is the probability, assuming \(H_0\) is true, of obtaining a test statistic at least as extreme as the observed data in the direction defined by the test.

Common rule:

\[
\text{Reject }H_0\quad\text{if}\quad p\text{-value}\leq\alpha.
\]

The p-value is not the probability that \(H_0\) is true, nor is it the probability that the observed result is due merely to chance in the casual sense. It is calculated under the assumption of \(H_0\), with the chosen model and testing rule.

## 4. Type II error and probability \(\beta\)

### 4.1. Definition

A Type II error occurs when \(H_0\) is not rejected even though the true parameter actually belongs to an alternative in \(H_1\).

For a specific parameter value \(\theta\in H_1\), the Type II error probability is:

\[
\boxed{
\beta(\theta)
=P_\theta(\text{do not reject }H_0).
}
\]

### 4.2. Why does \(\beta\) depend on the effect?

The alternative hypothesis usually encompasses many parameter values. A very small effect can be hard to detect, whereas a large effect is easier to detect. Thus, there is no single \(\beta\) value for all of \(H_1\) in every test.

We must specify at which alternative \(\beta\) is calculated, for example:

\[
\mu=\mu_0+\delta
\]

with \(\delta\) being the specific difference to detect.

### 4.3. Failure to reject does not equal acceptance

If a result is not statistically significant, we only conclude that the data has not provided sufficient evidence to reject \(H_0\) under the chosen test.

This may happen because:

- \(H_0\) is actually true.
- An effect exists but is small.
- Sample size is not yet large enough.
- Data has high variability.
- Measurement is imprecise.
- The model or test design is unsuitable.

Therefore, "not statistically significant" should not be interpreted as "no effect".

## 5. Statistical power

### 5.1. Definition

For a specific alternative \(\theta\in H_1\), statistical power is the probability of rejecting \(H_0\) when that alternative is actually true:

\[
\boxed{
\operatorname{Power}(\theta)
=1-\beta(\theta).
}
\]

If \(\beta(\theta)=0.20\), power at that alternative equals 0.80, or 80%.

### 5.2. Practical meaning

High power means that if an effect of the specified size actually exists, the test has a high probability of detecting it.

Low power increases the risk of missing an effect. This is especially concerning when a small difference still carries large practical consequences.

### 5.3. Power function

For parameter \(\theta\), let \(R\) be the rejection region. The power function is:

\[
\boxed{
\pi(\theta)=P_\theta(T\in R).
}
\]

When \(\theta\in H_0\), this function describes the false rejection probability. When \(\theta\in H_1\), it describes power at that alternative.

A power curve plots \(\pi(\theta)\) against effect magnitude. The curve usually increases as the effect moves further from the null value, though its exact shape depends on the test and model.

## 6. Relationship among \(\alpha\), \(\beta\), and power

### 6.1. Summary table

| Quantity | Meaning | Computed when |
|---|---|---|
| \(\alpha\) | Type I error probability or its control bound | \(H_0\) is true |
| \(\beta(\theta)\) | Type II error probability at alternative \(\theta\) | \(\theta\in H_1\) |
| \(1-\beta(\theta)\) | Statistical power at alternative \(\theta\) | \(\theta\in H_1\) |

### 6.2. Tradeoff when sample size is held fixed

With the same test statistic and sample size, lowering \(\alpha\) usually shrinks the rejection region. That makes Type I errors less likely, but also makes effects harder to detect and usually increases \(\beta\).

Conversely, increasing \(\alpha\) usually increases power while accepting a larger Type I error risk.

This is a tradeoff of the decision rule, not a reason to choose \(\alpha\) arbitrarily. We usually want to control \(\alpha\) at an acceptable level and then increase sample size or improve measurement to increase power.

### 6.3. Larger sample sizes can improve both

As sample size increases, standard error usually decreases. For the same practical effect, the test statistic tends to move further away from the null distribution under \(H_0\), so power can increase while keeping \(\alpha\) fixed.

However, increasing sample size raises cost and time, and can make very tiny differences statistically significant even if they are practically unimportant.

## 7. Factors determining statistical power

### 7.1. Sample size

In many models, increasing the number of observations reduces the standard error:

\[
\operatorname{SE}(\overline X)=\frac{\sigma}{\sqrt n}
\]

when observations are independent, identically distributed, and have variance \(\sigma^2\).

A smaller standard error makes it easier to distinguish an effect from noise, thereby typically increasing power.

### 7.2. Effect magnitude

The further an effect is from the null value, the easier it is to detect. In a test of a mean, the effect is often expressed as:

\[
\delta=|\mu_1-\mu_0|.
\]

With the same sample size and standard deviation, a larger effect usually gives higher power.

### 7.3. Variability

A large standard deviation makes the standard error larger, making signal harder to separate from noise. Reducing variability through stable measurement, suitable paired designs, or controlling confounding factors can improve power.

### 7.4. Significance level

Holding other factors fixed, increasing \(\alpha\) usually increases power; decreasing \(\alpha\) usually reduces power. When multiple tests are performed, significance-level adjustment makes this issue even more important.

### 7.5. One-sided or two-sided test

If the effect direction is prespecified and the question genuinely cares about only one direction, a one-sided test can concentrate the rejection region in that direction and achieve higher power at the same \(\alpha\) level.

However, one must not choose a one-sided test after seeing the data just because the result leans in a favorable direction. If an effect in the opposite direction also matters, a two-sided test is more appropriate.

### 7.6. Design and data quality

Good design helps reduce noise and errors:

- Consistent measurement.
- Proper random assignment.
- Limiting sample attrition.
- Prespecifying data exclusion criteria.
- Using models suited to repeated or paired structures.

Power computed from a wrong model may not reflect actual detection capability.

## 8. Example: testing a mean with a normal distribution

### 8.1. Model

Suppose \(X_1,\ldots,X_n\) are independent and identically distributed normally:

\[
X_i\sim N(\mu,\sigma^2),
\]

where \(\sigma\) is known. We run a one-sided test:

\[
H_0:\mu=\mu_0,\qquad H_1:\mu>\mu_0.
\]

The sample mean:

\[
\overline X=\frac1n\sum_{i=1}^{n}X_i
\]

follows the distribution:

\[
\overline X\sim N\left(\mu,\frac{\sigma^2}{n}\right).
\]

### 8.2. Test statistic

Set:

\[
Z=\frac{\overline X-\mu_0}{\sigma/\sqrt n}.
\]

Under \(H_0\):

\[
Z\sim N(0,1).
\]

For an \(\alpha\)-level test, reject \(H_0\) if:

\[
Z>z_{1-\alpha},
\]

where \(z_q\) is the \(q\)-th quantile of the standard normal distribution.

### 8.3. Computing power at a specific effect

Suppose the true value is:

\[
\mu_1=\mu_0+\delta,\qquad\delta>0.
\]

Under this alternative:

\[
Z\sim N(\lambda,1),\qquad
\lambda=\frac{\delta\sqrt n}{\sigma}.
\]

The Type II error is the probability of not falling in the rejection region:

\[
\begin{aligned}
\beta(\mu_1)
&=P_{\mu_1}(Z\leq z_{1-\alpha})\\
&=\Phi(z_{1-\alpha}-\lambda).
\end{aligned}
\]

Therefore:

\[
\boxed{
\operatorname{Power}(\mu_1)
=1-\Phi\left(
z_{1-\alpha}-\frac{\delta\sqrt n}{\sigma}
\right).
}
\]

Here \(\Phi\) is the cumulative distribution function of the standard normal.

### 8.4. Interpretation

The expression:

\[
\lambda=\frac{\delta\sqrt n}{\sigma}
\]

is the effect magnitude standardized by the standard error. It increases when:

- Effect \(\delta\) is larger.
- Sample size n is larger.
- Standard deviation \(\sigma\) is smaller.

Hence, power increases under these changes in the model considered.

### 8.5. Two-sided test

With:

\[
H_0:\mu=\mu_0,\qquad H_1:\mu\ne\mu_0,
\]

the rejection region is:

\[
|Z|>z_{1-\alpha/2}.
\]

With standardized effect \(\lambda=(\mu_1-\mu_0)\sqrt n/\sigma\), the probability of not rejecting is:

\[
\beta(\mu_1)
=\Phi(z_{1-\alpha/2}-\lambda)
-\Phi(-z_{1-\alpha/2}-\lambda).
\]

Power equals \(1-\beta(\mu_1)\). Both tails belong to the rejection region, so the formula differs from the one-sided test.

## 9. Determining sample size from desired power

### 9.1. Design goal

Rather than picking a sample size arbitrarily, we typically specify:

- Significance level \(\alpha\).
- Target power \(1-\beta\).
- Minimum practically meaningful effect \(\delta\).
- Expected standard deviation \(\sigma\).

Then we compute the sample size sufficient to achieve target power at effect \(\delta\).

### 9.2. Approximate formula for a one-sided test

For a one-sided normal mean test with known \(\sigma\), the approximate formula is:

\[
\boxed{
n\geq
\left(
\frac{\sigma(z_{1-\alpha}+z_{1-\beta})}{\delta}
\right)^2.
}
\]

Where:

- \(z_{1-\alpha}\) is the normal quantile corresponding to the rejection threshold.
- \(z_{1-\beta}\) is the quantile corresponding to target power.
- \(\delta\) is the effect to detect.

### 9.3. Approximate formula for a two-sided test

For a two-sided test at level \(\alpha\), the commonly used formula is:

\[
\boxed{
n\geq
\left(
\frac{\sigma(z_{1-\alpha/2}+z_{1-\beta})}{\delta}
\right)^2.
}
\]

This is a design approximation for an effect in one specified magnitude direction; exact power calculation needs to account for both tails of the distribution under the alternative.

### 9.4. Design example

A team wants to detect an average reduction of at least 5 ms, with expected standard deviation 12 ms, \(\alpha=0.05\), and target power 80%.

We set:

\[
\delta=5,\quad\sigma=12,\quad
\alpha=0.05,\quad1-\beta=0.80.
\]

For a one-sided test, substitute the corresponding normal quantiles:

\[
n\geq
\left(
\frac{12(z_{0.95}+z_{0.80})}{5}
\right)^2.
\]

After computing, round up to an integer and consider adding extra for attrition or invalid data. The final number should be rechecked with exact power or simulation if the normality assumption does not fit.

### 9.5. Why choose a practically meaningful effect?

If a very small \(\delta\) is chosen, the formula may require a very large sample size. Yet if that small effect would not change any practical decision, the design may be costly without being useful.

The effect used for power calculations should be the smallest difference the research team deems important, not merely a value easy to achieve high power for.

## 10. Power for binomial data

### 10.1. Defect rate model

Suppose n products are inspected and X is the number of defective products:

\[
X\sim\operatorname{Binomial}(n,p).
\]

We want to test whether the defect rate has increased relative to baseline \(p_0\):

\[
H_0:p=p_0,\qquad H_1:p>p_0.
\]

A test can reject \(H_0\) when:

\[
X\geq c,
\]

where c is an integer threshold chosen according to the significance level.

### 10.2. Type I error probability

Under \(H_0\), false rejection probability:

\[
\boxed{
\alpha_{\text{actual}}
=P_{p_0}(X\geq c)
=\sum_{k=c}^{n}
\binom nk p_0^k(1-p_0)^{n-k}.
}
\]

Because X is discrete, the actual significance level can be smaller than the nominal level \(\alpha\). We pick c so that:

\[
\alpha_{\text{actual}}\leq\alpha.
\]

### 10.3. Type II error and power

At a specific defect rate \(p_1>p_0\):

\[
\boxed{
\beta(p_1)=P_{p_1}(X<c)
=\sum_{k=0}^{c-1}
\binom nk p_1^k(1-p_1)^{n-k}.
}
\]

Statistical power:

\[
\boxed{
\operatorname{Power}(p_1)=P_{p_1}(X\geq c)=1-\beta(p_1).
}
\]

### 10.4. Code to compute exact probabilities

The Python example below computes binomial tail probabilities to evaluate a chosen cutoff c:

~~~python
from math import comb

def binomial_tail(n, p, cutoff):
    return sum(
        comb(n, k) * p**k * (1 - p)**(n - k)
        for k in range(cutoff, n + 1)
    )

def test_operating_characteristics(n, p0, p1, cutoff):
    alpha_actual = binomial_tail(n, p0, cutoff)
    power_at_p1 = binomial_tail(n, p1, cutoff)
    beta_at_p1 = 1 - power_at_p1
    return alpha_actual, beta_at_p1, power_at_p1
~~~

This function does not choose c automatically. During design, we can scan values of c to find a threshold with \(\alpha_{\text{actual}}\leq\alpha\), then check power at important values of \(p_1\).

## 11. Effect magnitude and practical significance

### 11.1. Statistical significance does not equal practical significance

A very small difference can reach statistical significance if sample size is large enough. Conversely, an operationally substantial difference may fail to reach statistical significance if sample size is too small or data is highly variable.

Therefore, we must distinguish:

- **Statistical significance:** data is sufficiently incompatible with \(H_0\) under the testing threshold.
- **Practical significance:** whether the effect magnitude is large enough to change decisions.

### 11.2. Effect size

Effect size expresses the magnitude of difference in original units or standardized units. For two means, a commonly used standardized measure is:

\[
d=\frac{\mu_1-\mu_0}{\sigma}.
\]

Effect size helps compare results across different scales and is an important input for power analysis.

### 11.3. Confidence intervals

In a two-sided test corresponding to a \(1-\alpha\) confidence interval, the null value lying outside the confidence interval usually corresponds to rejecting \(H_0\) at level \(\alpha\), under the same model and method.

Confidence intervals add information about effect magnitude and uncertainty. They are usually more informative than a binary conclusion of statistically significant or not.

## 12. Multiple testing and Type I error

### 12.1. The multiple testing problem

If multiple tests are conducted at the same level \(\alpha\), the probability of at least one Type I error across the group can exceed \(\alpha\).

For example, if m independent tests all have true \(H_0\) and each test has false rejection probability \(\alpha\), the probability of at least one false rejection is:

\[
\boxed{
1-(1-\alpha)^m.
}
\]

For large m, this probability can increase markedly.

### 12.2. Family-wise Type I error

Family-wise error rate (FWER) is the probability of at least one Type I error in a family of tests:

\[
\operatorname{FWER}
=P(\text{at least one true }H_0\text{ is rejected}).
\]

To control FWER at level \(\alpha\), a simple approach is the Bonferroni correction:

\[
\boxed{\alpha_{\text{per test}}=\frac{\alpha}{m}.}
\]

By the union bound, FWER does not exceed \(\alpha\), even when the tests are dependent.

### 12.3. Impact on power

Multiple-testing corrections make the threshold for each individual test stricter. With fixed sample size, the power of each individual test typically drops.

It may be necessary to:

- Increase sample size.
- Prespecify a few primary hypotheses.
- Use appropriate adjustment procedures like Holm.
- Distinguish confirmatory analysis from exploratory analysis.

### 12.4. FWER and FDR

False discovery rate (FDR) is the expected proportion of false discoveries among rejected hypotheses. FDR differs from FWER:

- FWER controls the probability of at least one false discovery.
- FDR controls the average proportion of false discoveries according to the procedure's definition.

FDR-controlling methods such as Benjamini–Hochberg are often useful in analyses of many features, but do not directly substitute for FWER in every context.

## 13. Planning power before data collection

A testing plan can follow this procedure:

1. **Define the question:** which quantity needs comparison or estimation?
2. **Set \(H_0,H_1\):** state clearly whether the test is one-sided or two-sided.
3. **Choose \(\alpha\):** weigh the consequences of a Type I error.
4. **Choose target effect:** define the smallest practically meaningful difference.
5. **Estimate variability:** use pilot data, prior studies, or reasoned domain knowledge.
6. **Choose target power:** often consider levels like 80% or 90%, depending on the cost of missing an effect.
7. **Compute sample size:** use formulas matching the model or validated software.
8. **Adjust for attrition:** increase initial recruitment if incomplete data is expected.
9. **Check assumptions:** distribution, independence, variance, sampling method, and test method.
10. **Preregister the plan:** record hypotheses, exclusion criteria, thresholds, and primary analyses before viewing results.

Power analysis can be conducted before an experiment to decide sample size, or after design to evaluate the detection ability of a specified test. Prior analysis usually has higher design value because it allows adjusting the study.

## 14. Example: A/B test for a feature

### 14.1. Question

A product has a user task completion rate of \(p_0\). The development team wants to know whether version B improves this rate over version A.

They can set:

\[
H_0:p_B-p_A=0,
\qquad
H_1:p_B-p_A>0.
\]

### 14.2. Types of error

- Type I: concluding version B improves completion rate when in reality there is no improvement under \(H_0\).
- Type II: missing a real improvement of version B.

Type I may lead the team to ship a useless or harmful change. Type II may cause the team to miss out on a valuable improvement.

### 14.3. Determining the target effect

The team can define the minimum lift needed to detect, for example:

\[
\delta=p_B-p_A.
\]

Power must be calculated at a specific \(\delta\). Without specifying the target effect, saying "80% power" is incomplete.

### 14.4. Sample allocation

The number of users per group affects the standard error of the difference in proportions. With unbalanced allocation, total sample size may need to be larger to achieve the same precision.

In addition, users may interact repeatedly or be influenced by another group. If observations are not independent, cluster or repeated structures must be modeled instead of mechanically using a two-independent-proportions formula.

### 14.5. Interpreting results

If the p-value is larger than \(\alpha\), we do not reject \(H_0\). That does not prove the two versions are equivalent. To conclude equivalence or non-inferiority, an equivalence/non-inferiority test design with a prespecified margin is required.

## 15. Post-analysis observed power

### 15.1. Caution with post-hoc power

After obtaining data, analysts sometimes compute "observed power" by plugging the observed effect into the power formula. This practice usually adds no information independent of the p-value and observed effect estimate.

If a result is not statistically significant, computing post-hoc power from the observed effect usually yields a low number without further explaining why the study did not detect an effect.

### 15.2. What should be reported?

After a test, report:

- Effect estimate.
- Confidence interval.
- Test statistic and p-value.
- Sample size and excluded data.
- Significance level and prespecified hypotheses.
- Sensitivity analysis or design power if helpful for interpretation.

If no difference is detected, inspect whether the confidence interval rules out practically large effects.

## 16. Common misconceptions

- **Treating \(\alpha\) as the probability \(H_0\) is true:** \(\alpha\) is the false rejection probability under \(H_0\).
- **Treating \(\beta\) as a constant for all \(H_1\):** \(\beta\) depends on a specific parameter value or effect magnitude.
- **Equating power with the probability of a significant result after viewing data:** power is the rejection probability under a specified true alternative.
- **Concluding \(H_0\) is true when failing to reject:** data may simply not be strong enough to detect the effect.
- **Choosing \(\alpha\) after viewing the p-value:** defeats the prespecified Type I error control.
- **Increasing power only by raising \(\alpha\):** increases Type I risk; increasing sample size or reducing variability is usually a better design direction.
- **Failing to specify the target effect:** power is not fully meaningful without stating the alternative.
- **Confusing statistical significance with practical significance:** a very small effect can still have a small p-value when sample size is large.
- **Using a one-sided test after seeing data direction:** test direction must be determined from the question before analysis.
- **Ignoring multiple testing:** many trials increase false discovery risk across the whole family of tests.
- **Using sample size formulas from the wrong model:** standard independent formulas may not suit clustered, paired, or repeated data.
- **Relying on post-hoc power to explain a negative result:** inspect the effect and confidence interval, while evaluating design and uncertainty.

## 17. Self-check

1. Under what situation does a Type I error occur?
2. Under what situation does a Type II error occur?
3. What quantity does the significance level \(\alpha\) control?
4. Why does \(\alpha=0.05\) not mean the probability \(H_0\) is true is 95%?
5. How does statistical power relate to \(\beta\)?
6. Why must \(\beta\) be specified at a particular alternative?
7. Name four factors that can change power.
8. Why does increasing sample size usually increase power?
9. What is the difference between a one-sided and a two-sided test?
10. Why should the smallest practically meaningful effect be defined before calculating sample size?
11. How does multiple testing change FWER?
12. Why does failing to reject \(H_0\) not prove two groups are equivalent?

**Suggested answers:**

1. Rejecting \(H_0\) when \(H_0\) is actually true.
2. Failing to reject \(H_0\) when an alternative in \(H_1\) is actually true.
3. The probability of falsely rejecting \(H_0\), or the upper bound of that probability for a composite null hypothesis.
4. Because \(\alpha\) is the probability of the rejection decision conditioned on \(H_0\) being true, not a posterior probability of \(H_0\).
5. \(\operatorname{Power}=1-\beta\).
6. Because small and large effects have different probabilities of being detected.
7. Sample size, effect size, variability, significance level, test direction, and design quality.
8. Larger sample sizes usually reduce standard error, helping separate effect from noise.
9. One-sided concentrates the rejection region in one direction; two-sided allocates the rejection region across both directions.
10. So the design can detect a genuinely important difference, avoiding arbitrary target choices.
11. The probability of at least one false rejection typically rises with the number of tests; appropriate FWER or FDR control is needed.
12. Power may be lacking; concluding equivalence requires an equivalence margin and a dedicated test design.

## 18. Connection to upcoming topics

Type I error describes the risk of falsely rejecting the null hypothesis; Type II error describes the risk of missing a genuinely different alternative. Statistical power equals \(1-\beta\), measuring the ability to detect a specific effect. These quantities depend on the test rule, significance level, sample size, effect magnitude, and data variability.

A good design prespecifies hypotheses, significance level, target effect, and desired power. When interpreting results, inspect both effect estimates and confidence intervals, distinguish statistical significance from practical significance, and control risks when running multiple tests. These principles form the foundation for experimental design, model comparison, and reliable statistical inference.
