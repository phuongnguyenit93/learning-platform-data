# p-values, significance levels, and inferential limits

When an experiment shows that two algorithms have different running times, or a software change reduces the error rate, we need to evaluate whether the observed data provides sufficient evidence against the "no difference" hypothesis. The **p-value** is a quantity used in hypothesis testing to measure how unusual the data is if the null hypothesis and the statistical model under consideration are true.

The p-value is usually compared against a prespecified **significance level** `α`. If `p≤α`, the result is called statistically significant under that test and decision rule. However, the p-value is not the probability that the null hypothesis is true, does not measure the magnitude of the effect, and does not tell whether the effect matters in practice. A reliable conclusion also depends on study design, model assumptions, sample size, multiple testing, and how results are reported.

This lesson belongs to the **Statistics and Inference** chapter of the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module. Reading p-values properly helps evaluate algorithm experiments, compare systems, analyze bugs, and interpret data in computer science. The focus is on determining the p-value from the distribution under the null hypothesis, understanding the role of α, and stating limits of the conclusion.

After this lesson, you can:

- State accurately the meaning of a p-value in a test.
- Distinguish null hypothesis, alternative hypothesis, test statistic, and null distribution.
- Explain significance level α and Type I error.
- Make decisions according to the rule comparing p-value with α.
- Distinguish statistical significance from the magnitude and practical significance of an effect.
- Explain why `p>α` does not prove the null hypothesis is true.
- Recognize the impact of multiple testing, arbitrary stopping, and selective reporting.
- Report p-value alongside effect size, confidence interval, and study assumptions.

## 1. Hypothesis testing starts from a question

Hypothesis testing is a procedure using sample data to evaluate a claim about a population or data-generating mechanism. A test typically specifies:

- **Null hypothesis** `H₀`: describes the baseline state, such as no difference or no effect in the target parameter.
- **Alternative hypothesis** `H₁` or `Hₐ`: describes the kind of difference the study seeks to detect.
- **Test statistic** `T`: a quantity computed from sample data, chosen so it reflects incompatibility with H₀.
- **Null distribution**: the distribution of T when H₀ is true and test assumptions are satisfied.
- **Significance level** `α`: Type I error risk threshold specified before viewing results, within the chosen testing procedure.

For example, a development team wants to test whether version B has a different average processing time from version A. They may set:

\[
H_0:\mu_B-\mu_A=0,
\]

\[
H_1:\mu_B-\mu_A\ne0.
\]

The p-value is computed from the test statistic and its distribution under H₀. Therefore, the p-value depends on the question, choice of statistic, test direction, and model assumptions.

## 2. Definition of the p-value

The p-value is the probability, **assuming H₀ is true and the testing model applies**, of observing a test statistic at least as extreme as the actual result in the direction defined by the test.

For a right-tailed test, if the observed value is `t_obs` and larger values indicate evidence against H₀, we have:

\[
\boxed{p=P_{H_0}(T\ge t_{obs}).}
\]

For a left-tailed test:

\[
\boxed{p=P_{H_0}(T\le t_{obs}).}
\]

For a two-tailed test, we sum the probabilities of outcomes at least as extreme as the observed outcome on both sides, according to the test's definition of extremity. In the case of a symmetric distribution and a statistic standardized by distance from the null value, the formula typically takes the form:

\[
\boxed{p=2P_{H_0}(T\ge |t_{obs}|).}
\]

Not every two-tailed test uses this exact doubling formula; for discrete or asymmetric distributions, how both tails are defined must follow the test's method.

### What the p-value says and does not say

If `p=0,03`, the proper interpretation is: if H₀ and the test assumptions are true, the probability of obtaining a test statistic at least as extreme as observed under the testing rule is 3%.

A p-value does **not** mean:

- H₀ has a 3% probability of being true.
- There is a 97% chance H₁ is true.
- The result has a 3% chance of being due purely to randomness.
- The effect has a magnitude of 3%.
- The study has a 97% chance of replicating successfully.

To compute the probability of a hypothesis being true after observing data, we need a different inference framework, such as Bayesian analysis with prior probabilities and likelihood models for data under each hypothesis.

## 3. Example: flipping a coin ten times

Suppose we flip a coin 10 times and observe 7 heads. We want to test whether the coin deviates from a heads probability of `1/2`.

Let X be the number of heads. Under the fair-coin hypothesis and independent flips:

\[
H_0:p=0,5,\qquad X\sim Binomial(10,0,5).
\]

The probability of observing exactly k heads under H₀ is:

\[
P(X=k)=\binom{10}{k}(0,5)^{10}.
\]

### One-sided test

If the prespecified question is "does the coin tend to land heads more than 1/2 of the time?", we use a right-tailed test. With an observed result of 7 heads:

\[
\begin{aligned}
p&=P(X\ge7\mid H_0)\\
&=\sum_{k=7}^{10}\binom{10}{k}(0,5)^{10}\\
&=\frac{120+45+10+1}{1024}\\
&=\frac{176}{1024}\\
&=0,171875.
\end{aligned}
\]

### Two-sided test

If the question is "does the coin differ from fair in either direction?", outcomes at least as extreme as 7 heads include 7, 8, 9, 10 heads and the symmetric outcomes 3, 2, 1, 0 heads. Because the binomial distribution under H₀ is symmetric around 5:

\[
\begin{aligned}
p&=P(X\le3\text{ or }X\ge7\mid H_0)\\
&=2\cdot\frac{176}{1024}\\
&=0,34375.
\end{aligned}
\]

The two p-values differ because the two tests answer two different questions. The test direction should be chosen from the research question before viewing data, not by picking whichever side yields a smaller p-value after seeing the outcome.

If we set `α=0,05`, both p-values are greater than α. We do not reject H₀. This only says the data does not yet provide strong enough evidence under the chosen test; it does not prove the coin is definitely fair.

## 4. Significance level α and Type I error

The significance level `α` is a prespecified threshold to control the probability of rejecting H₀ when H₀ is actually true, under the test assumptions.

Commonly used values are:

\[
\alpha=0,10,\quad0,05,\quad0,01.
\]

If the test rule rejects H₀ when `p≤α`, then for a test at level α, the Type I error probability is controlled at no more than α when H₀ is true. For properly calibrated continuous tests, this probability usually equals α; for discrete tests, it can be smaller than α.

### Two types of error

| Decision | H₀ true | H₀ false |
|---|---|---|
| Reject H₀ | Type I error (false positive) | Correct decision |
| Do not reject H₀ | Correct decision | Type II error (false negative) |

- **Type I error:** concluding there is evidence against H₀ when H₀ is true.
- **Type II error:** failing to reject H₀ when H₀ is false.
- **Statistical power:** the probability of rejecting H₀ when a specific alternative hypothesis is true; it equals `1−β` where β is the Type II error probability at that alternative.

### Interpreting α via repetition

Suppose a team conducts very many independent studies, each using the same test at significance level 0.05 and all H₀ are true. In the long run, the false rejection rate is controlled at no more than roughly 5% under the design conditions. This does not mean a specific result has a 5% probability of being a false positive.

α is a property of the test rule before knowing the data. It is not a posterior probability that the current conclusion is wrong.

## 5. Decision rule using the p-value

After computing the p-value and having specified α, the standard rule is:

\[
\boxed{\begin{cases}
p\le\alpha &: \text{reject }H_0,\\
p>\alpha &: \text{do not reject }H_0.
\end{cases}}
\]

"Do not reject" is the accurate phrasing. One should not write "accept H₀" if the test only shows insufficient evidence to reject; the study may lack power or data may lack precision.

### Example comparing with α

Suppose `α=0,05`:

| p-value | Decision by rule | Interpretation |
|---:|---|---|
| 0.001 | Reject H₀ | Strong evidence against H₀ under the test model |
| 0.03 | Reject H₀ | p is smaller than the 0.05 threshold |
| 0.049 | Reject H₀ | Still lies below the chosen threshold |
| 0.051 | Do not reject H₀ | Has not reached the chosen threshold |
| 0.40 | Do not reject H₀ | Data is not unusual enough under H₀ per the test |

There is no sudden scientific change between `p=0,049` and `p=0,051`. They simply lie on opposite sides of a pre-agreed decision boundary. One should report the p-value and effect size instead of merely labeling "significant/not significant".

## 6. The p-value does not measure effect size

The p-value depends on at least three factors:

- How much the data differs from H₀.
- Variability of the data.
- Sample size and study design.

Therefore, a very small difference can produce a small p-value when sample size is large; conversely, a substantial difference might not achieve statistical significance if the sample is small or data is highly variable.

### Example: system latency

Suppose a large trial estimates that a new version reduces average latency by 0.2 milliseconds compared to the old version, with a very small p-value. If baseline latency is around 200 milliseconds and the operationally meaningful improvement threshold is 5 milliseconds, a 0.2-millisecond reduction may be practically unimportant even though the difference is statistically significant.

Conversely, a small trial might estimate a 10-millisecond reduction yet have a very wide confidence interval and a large p-value. We do not yet have enough precision to conclude, rather than being able to claim the effect is 0.

### What else should be reported?

To evaluate an effect, report:

- **Effect estimate:** mean difference, proportion, risk ratio, or appropriate quantity.
- **Units of measurement:** milliseconds, percentage, errors per million requests, etc.
- **Confidence interval:** expresses estimation uncertainty under the chosen method.
- **Practical significance:** comparison against a minimum improvement threshold or operational requirement.
- **Sample size and design:** indicates how data was collected.

The p-value answers a question about compatibility of data with H₀; the quantities above answer how large the effect is and how precisely it is estimated.

## 7. Relationship between tests and confidence intervals

In many problems, a two-sided test at significance level α and a `100(1−α)%` confidence interval are constructed from the same model and the same statistic.

For example, for the test:

\[
H_0:\theta=\theta_0
\quad\text{versus}\quad
H_1:\theta\ne\theta_0,
\]

if the test is formed from the corresponding two-sided confidence interval, then:

- If `θ₀` lies outside the 95% confidence interval, the 0.05-level test rejects H₀.
- If `θ₀` lies inside the 95% confidence interval, the 0.05-level test does not reject H₀.

This is a correspondence between a testing procedure and a compatibly constructed estimation procedure. It does not mean a 95% confidence interval gives a 95% probability that the fixed parameter lies in the specific computed interval. In the frequentist interpretation, 95% is the long-run coverage rate of the interval-generating procedure when assumptions hold.

Confidence intervals also show the direction and range of effect values compatible with the data; a p-value alone usually does not provide that information.

## 8. P-values depend on assumptions and design

A p-value is calculated under a model. If the model does not fit, the p-value may fail to reflect the true degree of evidence.

Common assumptions include:

- The sample was selected or allocated according to the described design.
- Observations are independent, or the dependence structure is modeled.
- The distribution of the test statistic under H₀ is computed accurately.
- Handling of missing data, outliers, and measurements is clearly defined.
- Test direction and primary statistic were chosen based on the research question.

### Example: dependent data

If measuring latencies of 100 requests sent through the same server within one interval, measurements may share the influence of server load. Treating 100 observations as independent can distort standard error and p-value estimates. Session-level sampling, grouped models, or appropriate dependence-handling methods may be needed.

### Example: choosing a test after viewing data

If an analyst tries multiple outlier-removal rules, multiple data transformations, and multiple statistics, and then reports only the method giving the smallest p, the final p-value no longer carries the meaning of a prespecified test's p-value. The selection process exploited the data and inflated the chance of a small outcome by trying many paths.

Therefore, one must describe the analysis pipeline, disclose key decisions, and distinguish confirmatory analysis from exploratory analysis.

## 9. The multiple testing problem

If multiple tests are conducted, the probability of having at least one false positive result can increase substantially.

Suppose m independent tests are conducted, all H₀ are true, and each test uses level `α`. The probability of no Type I error in a single test is `1−α`. The probability of no false positives across all m tests is:

\[
(1-\alpha)^m.
\]

Hence the probability of at least one false positive is:

\[
\boxed{1-(1-\alpha)^m.}
\]

With `α=0,05` and `m=20`:

\[
1-(0,95)^{20}\approx0,642.
\]

That is roughly 64.2% in this model of independent tests. If tests are dependent, the exact formula may differ; nevertheless, conducting multiple tests still needs to be accounted for.

### Bonferroni correction

One way to control the probability of at least one Type I error across the entire family of tests (family-wise error rate) is to use the threshold:

\[
\boxed{\alpha_{\text{per test}}=\frac{\alpha_{\text{family}}}{m}.}
\]

For example, to control the family-wise error rate at 0.05 across 20 tests, Bonferroni uses:

\[
\alpha_{\text{per test}}=\frac{0,05}{20}=0,0025.
\]

This method is simple and does not require tests to be independent, but it can be conservative and reduce power.

### Some other methods

- **Holm:** orders p-values from smallest to largest and applies ascending thresholds; usually more powerful than Bonferroni while still controlling family-wise error.
- **Benjamini–Hochberg:** controls the false discovery rate (FDR) under appropriate conditions; commonly used when exploring many hypotheses.
- **Planned analysis:** prespecifying the number and order of primary tests to limit searching for results after viewing data.

No single correction method suits every situation. One must decide whether the goal is to control the probability of at least one false positive or to control the false discovery rate among claimed results.

## 10. Stopping experiments and continuous data peeking

Suppose a team runs an A/B test, checks the p-value every hour, and stops immediately when `p<0,05`. If using a fixed-sample test while repeatedly peeking at results to decide when to stop, the Type I error probability can exceed the stated level.

This is the **optional stopping** problem. Standard test rules usually assume a sample size or stopping plan fixed in advance. If continuous data monitoring is desired, one must use a sequential design, alpha-spending, or a testing method designed for multiple looks at the data.

A good practice workflow:

1. Define the primary metric, hypotheses, and test direction.
2. Choose α and testing method before viewing final results.
3. Determine sample size or stopping rules.
4. If interim looks are needed, use a predesigned sequential method.
5. Report the number of peeks, stopping time, and any changes to the plan.

## 11. The 0.05 threshold is not a boundary of truth

The `0,05` level is a common convention, not a law of nature. In some applications, the consequences of a false positive are severe, so a smaller α may be chosen. In exploratory studies, another threshold may be used, provided the purpose and interpretation are stated clearly.

A p-value should also not be viewed as a linear measure of evidence. For example, `p=0,04` is not necessarily twice as strong evidence as `p=0,08`. Both values must be understood within the full design, model, sample size, and analytical choices.

Instead of splitting results into two absolute buckets "significant" and "not significant", p-values should be presented as a continuous quantity alongside effect estimates and confidence intervals.

## 12. Reporting test results

An auditable report should state:

- Research question and H₀/H₁.
- One-sided or two-sided test, with justification for direction.
- Test statistic, degrees of freedom if any, and p-value.
- Prespecified significance level α.
- Effect estimate and confidence interval.
- Sample size, sampling method, or group allocation.
- Key assumptions and how they were checked.
- Number of tests performed and correction method if applicable.
- Stopping rules and whether analyses were prespecified or post-hoc exploratory.

Example report:

> In a randomized trial of 240 sessions, version B reduced average processing time by 4.2 ms compared to A (estimated difference B−A = −4.2 ms; 95% confidence interval from −6.8 to −1.6 ms; two-sided test, p=0.002). The analysis used a prespecified test; assumptions about sampling unit and independence between sessions were examined. The result is statistically significant at the 0.05 level. Whether the improvement meets operational requirements needs further evaluation against practical system thresholds.

One should not report `p=0,000` because computed probabilities are not proved to equal 0; report appropriate precision, such as `p<0,001` when software rounds very small numbers.

## 13. Procedure for reading a p-value

When receiving a test result, ask in turn:

1. **What is H₀?** Identify the exact null hypothesis and tested parameter.
2. **Which test was used?** Check the statistic, null distribution, and assumptions.
3. **One-sided or two-sided?** Check whether direction was prespecified and how "extreme" is defined.
4. **What does the p-value say?** Interpret the probability of data as extreme as observed under H₀ and the model.
5. **What is α?** Check whether the threshold was chosen in advance.
6. **What is the decision?** Reject or do not reject H₀ per the rule.
7. **How large is the effect?** Inspect the estimate, units, and confidence interval.
8. **Were there multiple tests or repeated peeks?** Check corrections and stopping rules.
9. **What are the limits of the conclusion?** Distinguish statistical significance, practical significance, and generalizability.

| Quantity | Question it answers |
|---|---|
| P-value | How rare is such extreme data if H₀ and the model are true? |
| Significance level α | What long-run Type I error rate does the test rule permit? |
| Effect estimate | How large is the estimated difference or effect? |
| Confidence interval | Which parameter values remain compatible with the data under the chosen procedure? |
| Power | If a specific effect exists, what is the test's probability of detecting it? |

## 14. Common mistakes

- **Saying p-value is the probability H₀ is true:** p-value is computed conditioned on H₀ being true, not as the probability of H₀.
- **Saying p=0.03 means there is a 3% chance the result is due to randomness:** this is not the definition of a p-value.
- **Saying `p>α` proves there is no effect:** the result only indicates insufficient evidence to reject H₀ under the test.
- **Saying `p≤α` proves the effect is important:** statistical significance does not measure practical significance.
- **Choosing a one-sided test after viewing data:** picking direction based on outcomes alters the validity of the p-value.
- **Treating α as the probability the current conclusion is wrong:** α controls Type I error in repeated procedures under H₀ and assumptions.
- **Ignoring multiple testing:** testing many hypotheses inflates false positive risk without a control strategy.
- **Peeking at p-values continuously and stopping when small:** can distort the error rate of a fixed-sample test.
- **Reporting only the p-value:** omits effect estimate, confidence interval, and design information.
- **Reporting p=0.000:** this is usually a rounding artifact, not a probability equal to 0.
- **Equating failure to reject with accepting H₀:** the two phrasings are not equivalent inferentially.
- **Ignoring independence or distributional assumptions:** p-values can be wrong if the model does not reflect how data was generated.

## 15. Self-check exercises

**Exercise 1 – Interpretation.** A test gives `p=0,03`. Write an accurate sentence of interpretation, state the assumed conditions, and list two things the p-value does not tell.

**Exercise 2 – Significance level.** With `α=0,05`, give decisions when p equals 0.01, 0.05, 0.051, and 0.4 respectively. Why should one not say "accept H₀" in cases where p is greater than α?

**Exercise 3 – Coin test.** Flip a coin 10 times and get 7 heads. Under H₀: p=0.5, compute the right-tailed and two-sided p-values using the symmetric rule in the lesson. Explain why the two results differ.

**Exercise 4 – Type I error.** A test has level α=0.01. Interpret the meaning of α across a repeated procedure when H₀ is true. Why can we not conclude the current result has a 1% chance of being a false positive?

**Exercise 5 – Practical significance.** A very large trial yields a small p, yet the estimated improvement is only 0.1 ms. List additional information needed before deciding to deploy the change.

**Exercise 6 – Multiple testing.** Conduct 10 independent tests, each at level α=0.05 with all H₀ true. Compute the probability of at least one false positive. Name one correction to control family-wise error at 0.05.

**Exercise 7 – Stopping trials.** A team checks the p-value every hour and stops as soon as p is smaller than 0.05. Explain why this procedure can inflate Type I error and suggest a suitable design.

**Exercise 8 – Confidence interval.** For a two-sided 0.05-level test constructed compatibly with a 95% confidence interval, describe the relationship between whether the hypothesized value lies in the interval and the test decision.

**Exercise 9 – Reporting.** Write a short sample report comparing two algorithms, including running-time difference, confidence interval, p-value, α, sample size, and one limitation of the conclusion.

**Synthesis exercise:** An A/B test compares failed request rates. Version A has 120 errors out of 10,000 requests; version B has 95 errors out of 10,000 requests. A prespecified test gives p=0.08 at α=0.05. (a) Compute the error rate of each version and the difference in rates; (b) state the proper test decision; (c) explain why we cannot conclude the two versions are equivalent; (d) list additional information to inspect such as confidence interval, sampling design, and minimum operationally meaningful improvement; (e) explain what could change if the team had run many tests or continuously monitored the p-value before selecting this result.

The p-value measures how extreme the data is relative to the assumed distribution under H₀; the level α defines the test rule and controls Type I error in the long run. These two quantities do not replace effect estimates, confidence intervals, or assessment of practical significance. Clearly state hypotheses, test direction, assumptions, number of tests, and limits of conclusions when reporting results.
