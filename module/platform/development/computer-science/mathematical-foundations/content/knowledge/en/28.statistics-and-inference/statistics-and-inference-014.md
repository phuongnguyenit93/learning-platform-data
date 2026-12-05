# Selection bias, multiple testing, and reproducibility

A statistical result can be calculated accurately yet still lead to wrong conclusions if data is collected with bias, if we test too many hypotheses without adjustment, or if others cannot reproduce the analysis workflow. These three issues often appear together in empirical research, product analytics, and algorithm evaluation.

**Selection bias** causes observations entering the analysis to no longer represent the population or form a fair comparison. **Multiple testing** increases the chance of finding results that appear significant merely by randomness. **Reproducibility** requires data, methods, and workflows to be described clearly enough for others to inspect or repeat the results. Understanding and controlling all three makes statistical inference more trustworthy.

## 1. Population, sample, and sampling mechanism

Before analyzing, distinguish:

- **Target population**: the entire collection of subjects about which we want to draw conclusions.
- **Sampling frame**: the practical list or mechanism used to reach subjects in the population.
- **Sample**: the subjects actually observed and included in the data.
- **Sampling mechanism**: the rule deciding who or what has a chance of being selected.

For example, to estimate satisfaction of all users of a service, the target population is all users during a defined period. If a survey is sent only to users still active in the final week, the sampling frame excluded those who left the service earlier. Even with hundreds of thousands of responses, the sample may still fail to represent the target population.

With simple random sampling, every unit in the population has the same probability of being selected. Other probability designs may give unequal selection probabilities, yet those probabilities must be known or controlled for proper inference. A large sample is not automatically a representative sample.

## 2. What is selection bias?

**Selection bias** occurs when the mechanism bringing observations into the sample relates to the characteristic under study, the outcome to be measured, or both, causing the sample distribution to differ systematically from the target population.

Suppose \(Y\) is the outcome of interest and \(S=1\) denotes a unit being included in the sample. We usually observe:

\[
P(Y\mid S=1),
\]

whereas the scientific question may require inference about:

\[
P(Y).
\]

These two distributions match only under suitable sampling conditions. If selection probability varies with \(Y\) or variables related to \(Y\), sample results can be biased.

### Example: Voluntary survey

A website displays the question "Are you satisfied with the service?" and records only people who voluntarily answer. People with very good or very bad experiences may have higher motivation to respond than people with ordinary experiences. Satisfaction rate among respondents therefore does not necessarily reflect satisfaction across all users.

Increasing response counts from the same voluntary mechanism can make estimates of people willing to respond more precise, yet does not remove bias when inferring about all users.

### Example: Survivorship bias

If performance is analyzed only on software projects still maintained, we omit projects that were canceled or failed. Surviving projects may have better resources, design, or favorable conditions. Conclusions drawn from them can overestimate the success probability of a new project.

This is **survivorship bias**, a form of selection bias in which being observed depends on surviving or passing an earlier condition.

## 3. Common forms of selection bias

| Type of bias | Bias-creating mechanism | Example |
|---|---|---|
| Convenience sampling | Selecting easily reachable subjects | Surveying only people present at the office |
| Self-selection | Participants decide themselves whether to respond | Voluntary online survey |
| Nonresponse | Some groups answer less often than others | Users encountering severe bugs fail to finish survey |
| Survivorship bias | Observing only still-surviving subjects | Analyzing only products still on the market |
| Post-hoc exclusion | Dropping observations because outcomes miss expectations | Deleting slow algorithm runs without a prespecified rule |
| Attrition bias | People leaving the study differ systematically from remaining ones | Struggling users drop out of a long-term trial |

Not every imbalanced sample is a biased sample. A sample can intentionally draw more observations from a small group to analyze that group, provided design and weights are handled properly. What matters is whether the selection mechanism is described and reflected in the inference method.

## 4. Why does selection bias distort conclusions?

The goal of statistical inference is to use a sample to understand a population or data-generating mechanism. If the sample contains only a subset of subjects with distinct traits, quantities like means, proportions, correlations, or intervention effects can cease to be representative.

### Bias in proportion estimation

Suppose a population has two groups:

- Group A makes up 80%, success rate 60%.
- Group B makes up 20%, success rate 20%.

The success rate of the whole population is:

\[
P(Y=1)=0.8(0.6)+0.2(0.2)=0.52.
\]

If the collected sample has 50% group A and 50% group B, the sample success rate is:

\[
0.5(0.6)+0.5(0.2)=0.40.
\]

The sample gives 40%, lower than the population rate of 52%. If group shares in the population and rates within each group are known, one can re-standardize with appropriate weights. However, if the sampling mechanism is unknown or missing groups are unobserved, correcting the bias may be infeasible.

### Bias and precision are two different issues

Random error usually decreases as sample size grows. Systematic bias does not necessarily decrease that way. A voluntary survey with one million responses can still be biased if respondents differ from nonrespondents.

Hence one must distinguish:

- **Precision:** how much an estimate fluctuates across repeated samples.
- **Bias:** systematic discrepancy between the expectation of an estimator and the population quantity to estimate.

An estimator can be very stable yet still biased.

## 5. Selection bias in experiments and causality

In experiments, participant selection, group assignment, observation exclusion, or analyzing only completers can destroy initial comparability.

For example, a randomized A/B test splits users into groups A and B. After running, group B has more dropouts. If comparing only users still active at the end of the trial, the remaining two groups may no longer be equivalent. Conditioning on the "still active" status can create post-assignment bias.

A conceptual diagram:

~~~text
Đặc điểm người dùng ───► Còn được quan sát
       │                       ▲
       ▼                       │
    Kết quả ◄──────────────────┘
~~~

If both user characteristics and outcomes influence remaining observed, analyzing only retained observations can create a spurious association between characteristics and outcomes.

In randomized trials, analyzing according to initial random assignment (intention-to-treat) usually preserves the benefits of randomization better than analyzing only completers. Still, missing outcome data must be described and handled with suitable assumptions; no single imputation method is always right in every situation.

## 6. Mitigating selection bias

Measures should be considered right during study design:

1. **Define the target population:** state subjects, time window, and conditions for applying conclusions.
2. **Build a suitable sampling frame:** check which groups are missing or hard to reach.
3. **Use probability sampling designs when possible:** simple random, stratified, or cluster depending on goals.
4. **Track nonresponse rates:** compare traits of respondents and nonrespondents when information is available.
5. **Document exclusion rules:** set criteria before viewing results and report excluded counts and reasons.
6. **Use weights when justified:** inverse probability weighting or post-stratification weights can adjust measured differences.
7. **Run sensitivity analyses:** check how conclusions change under plausible assumptions about missing data or unobserved groups.

### Inverse probability weighting

Suppose each unit \(i\) has selection probability \(\pi_i>0\). One adjustment is assigning weight:

\[
w_i=\frac{1}{\pi_i}.
\]

Units with lower selection probability receive larger weight. A ratio-form weighted mean estimator is:

\[
\widehat{\mu}_{w}
=\frac{\sum_{i\in s}w_i y_i}{\sum_{i\in s}w_i}.
\]

Weights only help adjust when selection probabilities are modeled well enough and necessary variables are observed. If a group has zero selection probability, its information cannot be recovered merely by increasing weights on remaining groups.

## 7. Hypothesis testing and significance level

Statistical hypothesis testing usually begins with:

- **Null hypothesis** \(H_0\): model or no-effect baseline to test.
- **Alternative hypothesis** \(H_1\): a specifically described effect or difference.
- **Significance level** \(\alpha\): maximum Type I error probability by test design, under the null hypothesis and test conditions.

Type I error is rejecting \(H_0\) when \(H_0\) is true. Using \(\alpha=0.05\), a test is designed to have a false rejection probability no greater than 5% under the condition that the testing model is true.

The \(p\)-value is the probability, assuming \(H_0\) and model assumptions are true, of obtaining a test statistic at least as extreme as observed per the test's definition. The p-value is not the probability \(H_0\) is true, nor does it directly measure the magnitude or practical importance of the effect.

## 8. Why does multiple testing increase false positives?

Suppose we conduct \(m\) independent tests, all null hypotheses are true, and each test uses the same significance level \(\alpha\). The probability a single test does not falsely reject is \(1-\alpha\).

The probability of having no false positives across all \(m\) tests is:

\[
(1-\alpha)^m.
\]

Therefore, the probability of at least one false positive, called the **family-wise error rate** (FWER), is:

\[
\boxed{
\operatorname{FWER}=1-(1-\alpha)^m
}
\]

in the case where tests are independent and all null hypotheses are true.

### Example: Testing 20 hypotheses

If 20 independent tests are run, each using \(\alpha=0.05\), then:

\[
\begin{aligned}
\operatorname{FWER}
&=1-(1-0.05)^{20}\\
&=1-0.95^{20}\\
&\approx0.642.
\end{aligned}
\]

That is, the probability of at least one false positive result is roughly 64.2% under this illustrative assumption.

In practice tests can be dependent, so the formula above does not always apply exactly. Still, it shows why using a separate 0.05 threshold for each test can produce many false discoveries as the number of tests grows.

## 9. Bonferroni correction

A simple way to control FWER is the **Bonferroni correction**. If there are \(m\) tests and we want FWER not to exceed \(\alpha\), use significance level per test:

\[
\boxed{\alpha_{\text{per test}}=\frac{\alpha}{m}}.
\]

Equivalently, with p-value \(p_i\), reject the \(i\)-th hypothesis if:

\[
p_i\leq\frac{\alpha}{m}.
\]

Bonferroni controls FWER not to exceed \(\alpha\) without requiring independence among tests. In return, the method can be conservative, especially when there are many tests or strongly correlated tests.

### Example

With \(m=20\) tests and target FWER \(\alpha=0.05\):

\[
\alpha_{\text{per test}}=\frac{0.05}{20}=0.0025.
\]

A p-value of 0.01 will not pass the Bonferroni threshold, even though it is smaller than 0.05.

## 10. Holm correction

The **Holm** method is a sequential procedure usually more powerful than Bonferroni while still controlling FWER under general test assumptions.

Steps:

1. Sort p-values in ascending order:

\[
p_{(1)}\leq p_{(2)}\leq\cdots\leq p_{(m)}.
\]

2. Compare the smallest p-value against \(\alpha/m\).
3. If \(p_{(1)}\leq\alpha/m\), reject the corresponding hypothesis and compare \(p_{(2)}\) against \(\alpha/(m-1)\).
4. Continue with \(p_{(i)}\) and threshold \(\alpha/(m-i+1)\).
5. Stop at the first failure to meet the threshold; do not reject that hypothesis or the remaining hypotheses in the sorted order.

For example, suppose four sorted p-values are:

\[
0.004,\quad0.012,\quad0.018,\quad0.040.
\]

With \(\alpha=0.05\), the thresholds are respectively:

\[
0.0125,\quad0.0167,\quad0.025,\quad0.05.
\]

All four p-values meet their respective thresholds, so all four hypotheses are rejected under the Holm procedure. With Bonferroni, the fixed threshold is 0.0125; the last two p-values do not meet this threshold.

## 11. Controlling the false discovery rate

When analyzing thousands of features, genes, product metrics, or model configurations, controlling the probability of at least one false positive can be overly strict. Another goal is controlling the **false discovery rate** (FDR).

Let:

- \(V\): number of true null hypotheses rejected (false discoveries).
- \(R\): total number of hypotheses rejected.

FDR is defined as:

\[
\boxed{
\operatorname{FDR}
=\mathbb{E}\left[\frac{V}{\max(R,1)}\right]
}.
\]

FDR is the expected proportion of false discoveries among discoveries, differing from FWER which is the probability of at least one false discovery.

### Benjamini–Hochberg procedure

With \(m\) p-values and target FDR level \(q\):

1. Sort \(p_{(1)}\leq\cdots\leq p_{(m)}\).
2. Find the largest index \(k\) satisfying:

\[
p_{(k)}\leq\frac{k}{m}q.
\]

3. Reject hypotheses with p-values from \(p_{(1)}\) through \(p_{(k)}\).

The Benjamini–Hochberg procedure controls FDR under independence of tests or certain suitable positive dependence conditions. Under arbitrary dependence structures, a more appropriate adjustment method such as the Benjamini–Yekutieli procedure or another inference strategy is needed.

### When to use FWER vs. when to use FDR?

| Goal | Controlled quantity | Common situation |
|---|---|---|
| FWER | Probability of at least one false discovery | A small number of high-consequence conclusions requiring strict control |
| FDR | Expected proportion of false discoveries among discoveries | Exploring many features, generating candidate lists for follow-up study |

No single adjustment method fits every goal. One must choose the controlled quantity before analysis and clearly explain what it guarantees.

## 12. Multiple testing, p-hacking, and optional stopping

**P-hacking** is trying many analysis paths, variable choices, subgroups, thresholds, or stopping times and then reporting only results with favorable p-values. Even without fraudulent intent, this process increases the chance of finding a seemingly significant result by chance.

Behaviors that can create problems:

- Running many tests yet reporting only significant ones.
- Trying many outcome definitions and keeping the one yielding the largest effect.
- Splitting data into subgroups after seeing results and reporting only standout subgroups.
- Collecting observations in batches and stopping as soon as the p-value drops below 0.05, while using an unadjusted fixed-sample test.
- Trying many models or hyperparameters on the same test set and reporting the best model as if the test set had never been used for model selection.

Exploring data is necessary and valuable. Problems arise when exploratory findings are presented as a single confirmatory test without disclosing the number of choices tried.

### Optional stopping of data collection

In standard fixed-sample-size testing, the significance level is calibrated for that design. Continuously peeking at the p-value and stopping once a threshold is met can make the error probability higher than the design level.

This can be addressed by:

- Specifying sample size and stopping rules before data collection.
- Using sequential testing methods or adaptive designs calibrated for multiple looks at data.
- Reporting the number of data looks and actual stopping rules.

Not every sequential analysis is wrong; one must use statistical methods built for sequential designs rather than mechanically applying fixed thresholds.

## 13. Practices to reduce multiple-testing risks

An analysis workflow can apply:

1. **Define primary questions:** specify primary hypotheses, outcome variables, and tests before viewing outcome data.
2. **Separate confirmatory from exploratory:** confirmatory results test prespecified hypotheses; exploratory results generate hypotheses for future study.
3. **Define test families:** list tests that jointly serve one conclusion or one inference goal.
4. **Choose adjustment method:** FWER, FDR, or a method matching the testing structure.
5. **Report all relevant analyses:** state number of tests, model-selection criteria, subgrouping, and analyses tried.
6. **Use independent validation data when possible:** evaluate findings on a dataset not involved in selecting hypotheses or models.
7. **Report effect sizes and confidence intervals:** do not report only p-values.

A small p-value after adjustment still does not automatically prove the result is practically important. One must examine effect magnitude, uncertainty, data quality, and applicability to the target population.

## 14. Reproducibility and replicability

The English terms *reproducibility* and *replicability* are used differently across disciplines and organizations. In this lesson, we use the following practical convention:

- **Computational reproducibility:** others can rerun the same data, source code, preprocessing pipeline, and computing environment to obtain corresponding results.
- **Replication:** a new study collects new data to test whether the conclusion is supported in an independent run.

Some fields use these two words in reverse or with finer definitions. Therefore, when publishing results, state clearly which capability you are referring to.

### Computational reproducibility

An analysis can be hard to reproduce if:

- Source code is not saved or only final outputs are saved.
- Library, compiler, or environment versions are not recorded.
- Data cleaning and transformation steps are not described.
- Time-varying input data is used without saving a snapshot.
- Random seeds are not recorded when algorithms require randomness.
- The workflow depends on undocumented manual actions.

Reproducibility does not necessarily mean bit-for-bit identical results across all hardware. With parallel algorithms, floating-point arithmetic, or stochastic models, small differences can occur. In such cases define equivalence criteria, acceptable tolerances, and environment conditions.

### Replication on new data

A result that is computationally reproducible on the same data is not guaranteed to replicate on another population or time period. New data may differ because:

- User composition changes.
- Software systems or operational procedures are updated.
- Data collection environments change.
- The original effect was random or occurred only in a specific group.

Therefore, replication needs to consider consistency of question, population, measurement, and design, while allowing reasonable variation across samples.

## 15. Practices to make results reproducible

A trustworthy analysis report should save and share, within privacy and licensing bounds:

| Component | Information to record |
|---|---|
| Research question | Goal, primary hypotheses, quantities to estimate |
| Data | Source, timestamp, version, inclusion and exclusion criteria |
| Sampling design | Target population, frame, selection method, nonresponse rate |
| Preprocessing | Cleaning rules, missing-data handling, encoding, and transformations |
| Analysis | Models, assumptions, tests, multiple-testing adjustments |
| Software | Language, library versions, operating system or container |
| Randomness | Seed, random number generator, and related configuration |
| Results | Estimates, effect sizes, confidence intervals, p-values, and limitations |

### Random seeds

When an algorithm uses a pseudorandom number generator, setting a seed helps recreate the generated sequence under the same conditions and same generator:

~~~python
import random

random.seed(2026)
sample = [random.random() for _ in range(5)]
print(sample)
~~~

A seed does not guarantee identical results if generator versions, libraries, call order, thread counts, or environments change. Therefore record all relevant configurations, not just a single seed number.

### Managing data and source code

Useful practices:

- Store analysis code in a version control system.
- Record data versions or hash codes to identify exact data snapshots.
- Separate raw data, processed data, and generated outputs.
- Automate pipelines to reduce manual steps.
- Use reproducible or packaged environments, such as dependency lockfiles or containers.
- Provide end-to-end rerun instructions and state expected outputs.
- Protect personal data; when data cannot be shared, provide synthetic data, analysis code, access-controlled procedures, or an appropriate substitute dataset.

## 16. Distinguishing reproducibility, replicability, and robustness

The following three questions are not the same:

| Question | What is being tested |
|---|---|
| Can others rerun the analysis on the same data? | Computational reproducibility |
| Does collecting new data under a similar design support the conclusion? | Study replication |
| Does the conclusion hold under reasonable changes in assumptions or analysis methods? | Robustness |

A result can be computationally reproducible yet fail to replicate on new data. A result can replicate yet still depend on an unsuitable model assumption. Robustness analysis complements this by testing predefined reasonable alternatives and reporting their impact.

Sensitivity analysis should not turn into trying very many ways and picking only the nicest result. State the alternatives and why they are reasonable.

## 17. Combined example: Evaluating a new feature

A development team wants to know whether a new notification feature increases the 7-day app return rate.

### Selection bias risks

If analyzing only users who opened the app at least once after being assigned the feature, the team has conditioned on a behavior potentially influenced by the feature itself. Non-returning users are dropped from the data, potentially inflating apparent effectiveness.

A better design is defining the eligible population beforehand, randomly assigning users to treatment and control groups, and measuring the outcome under the same definition for all assigned users.

### Multiple-testing risks

The team might test many metrics: 1-day, 7-day, and 30-day retention; session duration; purchase count; notification click count; and then report only the metric with the smallest p-value. Without specifying a primary metric and adjusting secondary tests, the likelihood of false positive discoveries rises.

Specify one primary metric before analysis, classify remaining metrics as secondary or exploratory, and choose suitable adjustments for each test family.

### Reproducibility risks

For others to verify results, the team must save assignment logic, trial dates, definition of "return", data query code, exclusion rules, code versions, and confidence interval methods. If the experiment is rerun in another period, record changes in users and the system.

This example shows that conclusion quality depends simultaneously on observation selection, testing discipline, and workflow auditability.

## 18. Common mistakes

- **Equating large sample size with representativeness:** large sample size reduces some random errors, without fixing biased selection mechanisms.
- **Reporting only completers:** dropping post-assignment dropouts can break initial comparability.
- **Using a 0.05 threshold for every test:** as test count rises, family-wise false positive risk also rises.
- **Treating a small p-value as a large effect:** statistical significance does not equal practical significance.
- **Adjusting only published tests:** all analytical choices tied to the same conclusion can affect error rates.
- **Confusing FWER with FDR:** FWER controls the probability of at least one false discovery; FDR controls the expected proportion of false discoveries among discoveries.
- **Viewing reproduction on the same data as sufficient proof:** new data is needed to test replicability of a conclusion.
- **Saving only final outputs:** missing data, code, configuration, and workflow prevent others from verifying how results were produced.
- **Using seed as the sole guarantee:** generator version, environment, and execution order must be recorded.
- **Hiding exploratory analysis:** exploratory findings are valuable but must be labeled properly and independently confirmed when needed.

## 19. Self-check exercises

**Exercise 1.** A satisfaction survey receives answers only from users who voluntarily participate. State one selection bias risk and explain why increasing the number of responses may not fix it.

**Answer:** Users with very good or very bad experiences may participate with higher probability. Increasing response counts can reduce random error within the voluntary group, yet does not eliminate systematic differences between respondents and the whole population.

**Exercise 2.** A study runs 10 independent tests, all null hypotheses true, with \(\alpha=0.05\) for each test. Compute the probability of at least one false positive.

**Answer:**

\[
\operatorname{FWER}=1-(1-0.05)^{10}
=1-0.95^{10}\approx0.4013.
\]

The probability is approximately 40.13% under the stated assumptions.

**Exercise 3.** There are 25 tests and we want to control FWER at 0.05 using Bonferroni. What is the p-value threshold for each test?

**Answer:**

\[
\alpha_{\text{per test}}=\frac{0.05}{25}=0.002.
\]

**Exercise 4.** A team sorts four p-values: \(0.004,0.012,0.018,0.040\). With Holm at level \(\alpha=0.05\), state how many hypotheses are rejected.

**Answer:** The sequential thresholds are \(0.0125,0.0167,0.025,0.05\). Each p-value is less than or equal to its corresponding threshold, so all four hypotheses are rejected.

**Exercise 5.** Distinguish FWER and FDR.

**Answer:** FWER is the probability of at least one false discovery across the whole family of tests. FDR is the expectation of the proportion of false discoveries among total discoveries, with the proportion defined as 0 when there are no discoveries.

**Exercise 6.** An analysis has full source code and data, and others rerun it to get matching results. Does that prove the result will replicate on a new population?

**Answer:** No. That supports computational reproducibility on the same data and conditions. To test replicability, a new study with new data and appropriate design is needed.

**Exercise 7.** Why is recording a random seed insufficient to guarantee complete reproducibility?

**Answer:** Results also depend on RNG version, libraries, environment, thread counts, and call order of random functions. Related configurations must be recorded.

**Exercise 8.** An A/B test analyzes only users still active on day 7. Why can this approach introduce bias?

**Answer:** Still-active status can be influenced by treatment group and user traits. Conditioning on a post-assignment status can make the two compared groups no longer comparable as they were initially.

Reliable statistical conclusions must start from an appropriate sampling mechanism, control risks from multiple testing, and record workflows in enough detail to audit. By clearly reporting assumptions, all analytical choices, and data limitations, readers can accurately judge the strength of evidence the results genuinely provide.
