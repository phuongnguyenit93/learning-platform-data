# Confidence intervals

## Confidence intervals in quantitative risk analysis

In quantitative risk analysis, many results are estimated from incomplete data: incident frequency, occurrence probability, average cost, annualized loss, or extreme loss percentiles. A single number can mask the degree of uncertainty in an estimate. A **confidence interval (CI)** helps express sampling uncertainty around an estimated parameter or quantity.

In the `SECURITY_GOVERNANCE_RISK` module, confidence intervals help decision-makers understand the quality of numbers used in risk assessment, option comparison, and resource allocation. For example, an organization estimates the average loss per incident at 200 million VND. If the data consists of only a few incidents with wide cost variation, reporting "200 million VND" without stating uncertainty can create overconfidence. An estimation interval shows that the result can still vary substantially depending on data and method.

Confidence intervals must be interpreted accurately. A 95% confidence interval for a parameter does not mean there is a 95% probability that the fixed parameter lies within the newly calculated interval under the classical frequentist interpretation. The meaning of the 95% level is: if the sampling and interval-construction procedure were repeated across many similar samples, roughly 95% of the generated intervals would cover the true parameter, provided the method's assumptions hold. Once data has been observed and a specific interval computed, the fixed parameter either lies in that interval or does not; the 95% level describes the long-run coverage of the procedure.

## 1. What is a confidence interval?

A confidence interval is a range of values calculated from sample data to estimate a population parameter, accompanied by a confidence level tied to the interval-construction method. Instead of reporting only a point estimate, such as a 4% incident rate, an organization can report an estimate of 4% with a 95% confidence interval from 2.5% to 6.2%.

In this example:

- **Point estimate:** the value computed from sample data, such as the 4% rate.
- **Lower bound:** the low end of the interval, such as 2.5%.
- **Upper bound:** the high end of the interval, such as 6.2%.
- **Confidence level:** the long-run coverage target of the method, such as 95%.

A narrower interval generally indicates greater precision under the method and data used. However, a narrow interval does not automatically mean the result is accurate or the model is appropriate. An interval can be narrow yet biased if the sample lacks representativeness, events are underrecorded, or model assumptions are wrong.

### Parameters and estimates

In statistics, a parameter is a quantity describing the population we want to know, for example:

- Proportion of accounts compromised in an account group during a period.
- Average frequency of incidents per year.
- Mean loss of a single incident.
- 95th percentile of a loss distribution.
- Proportion of systems failing to meet a control requirement.

Typically, an organization cannot observe the entire population or every possible situation. Therefore, it uses sample data, historical data, testing, or simulation to estimate parameters. A confidence interval describes part of the uncertainty arising from that estimation process.

## 2. Correctly interpreting 90%, 95%, and 99% confidence levels

The confidence level reflects a property of the interval-construction method when repeated under similar conditions. A higher confidence level generally produces a wider interval given the same data and method.

| Confidence level | Interpretation | Common characteristics |
|---|---|---|
| 90% | The interval procedure aims to cover the true parameter in 90% of repeated samples | Interval is usually narrower than at 95% |
| 95% | Long-run coverage target of the procedure is 95% | Commonly used in statistical reporting, though not a mandatory rule for all decisions |
| 99% | Long-run coverage target of the procedure is 99% | Interval is usually wider, reflecting higher coverage requirement |

Do not choose a confidence level simply to make an interval look favorable. The confidence level must be determined based on analytical purpose, consequences of wrong decisions, methodological requirements, and appropriate practice. For information security risks with very severe consequences, an organization may need conservative bounds or supplementary scenario analysis rather than merely changing the confidence level.

### How to explain a 95% interval

Suppose an organization samples recorded incidents and calculates a 95% confidence interval for mean loss of 80 to 140 million VND per incident. An appropriate explanation is: "Under the selected method and assumptions, the data supports estimating mean loss in the range of 80–140 million VND at a 95% confidence level."

Avoid interpreting this as:

- "There is a 95% probability that each incident will cause a loss between 80 and 140 million VND." This describes the loss distribution of individual incidents, not the CI of the mean.
- "There is a 95% probability that the fixed parameter lies inside this interval" in the classical frequentist sense. This confuses procedural coverage with posterior probability of the parameter.
- "95% of incidents will fall within this range." This is closer to a prediction interval or data coverage interval, depending on definition, not the CI of the mean.

## 3. Distinguishing confidence interval, prediction interval, and credible interval

These three concepts are frequently confused, yet they answer different questions.

| Interval type | Question | Interpretation |
|---|---|---|
| **Confidence interval** | In what range can a population parameter, such as a proportion or mean, be estimated? | Long-run coverage of the interval-construction procedure in the frequentist approach |
| **Prediction interval** | In what range might a single future observation or outcome fall? | Includes both variability across future observations and estimation uncertainty |
| **Credible interval (Bayesian)** | Given the data and chosen prior, what posterior probability does the parameter have of lying in the interval? | For example, a 95% credible interval contains 95% of the parameter's posterior probability |

For example, the 95% CI for mean loss might be 80–140 million VND. A single future incident could still cause a loss below 80 million or above 140 million; the CI for the mean does not bound the loss of individual incidents. To describe the outcome of the next incident, a prediction interval or loss distribution model is required.

In Bayesian analysis, a credible interval has a direct posterior probability interpretation for the parameter, though results depend on the model, data, and prior. When reporting, clearly specify whether a frequentist CI or a Bayesian credible interval is being used.

## 4. Which metrics use confidence intervals?

In information security risk governance, CIs can be constructed for many metrics. Choose a method suited to the data type and question.

| Metric | Example in risk governance | Possible methods |
|---|---|---|
| Proportion | Proportion of privileged accounts without MFA enabled in the sampled population | Wilson, exact binomial, or method matched to sampling design |
| Mean | Average loss of a single incident | t-interval when conditions fit; bootstrap when distribution is complex |
| Rate | Average number of incidents per year or per 10,000 transactions | Poisson interval or suitable count model |
| Median | Typical loss level when data is skewed | Bootstrap or appropriate nonparametric method |
| Quantile | Loss level that 95% of observations do not exceed | Quantile interval, bootstrap, or specialized method |
| Difference between two groups | Comparing incident rates before and after MFA deployment | CI for rate difference, regression model, or corresponding method |
| Model parameter | Coefficient for the impact of privileged account count on incident frequency | CI of coefficient in statistical model, with assumption checks |

A report must specify which metric the CI applies to. "Confidence interval of risk" is too vague; specify the exact parameter such as incident rate, frequency, average loss, or loss quantile.

## 5. Factors influencing confidence interval width

Confidence interval width is influenced by data, method, and confidence level. Common factors include:

### 5.1. Sample size

All else being equal, larger samples typically reduce standard error and yield narrower intervals. However, increasing record count does not fix biased or unrepresentative data. One million logs from a single misconfigured source are not necessarily better than a small, properly selected and quality-checked sample.

### 5.2. Degree of variability

If losses vary widely across incidents, the interval for the mean is usually wider than for low-variability data of the same sample size. Information security risks typically have right-skewed distributions: many small incidents and a few very large ones. Therefore, examine the distribution, outliers, and tails before using formulas based on normality assumptions.

### 5.3. Confidence level

Given the same data and method, a higher confidence level generally requires wider bounds to increase long-run coverage. Do not pick a low confidence level solely to obtain a narrow interval.

### 5.4. Sample quality and representativeness

Samples must represent the population or scope about which the organization wishes to infer. If data is drawn only from well-monitored systems while legacy systems lack logging, the calculated incident rate may be lower than reality. A properly calculated confidence interval on a biased sample still fails to reflect the true population.

### 5.5. Sampling design and dependence

Observations may not be independent. For example, thousands of alerts from the same attack campaign may be linked; multiple systems using the same vendor may experience a shared outage. Treating all observations as independent can underestimate standard error and make the CI too narrow. When clustering, time series, or dependence exists, use appropriate adjustment methods.

### 5.6. Data completeness

Missing data, changing incident definitions, or changing detection capabilities across periods can affect both point estimates and intervals. Document missing data, handling methods, and inference limitations.

## 6. Confidence intervals for proportions

Proportions frequently appear in compliance and information security reports, such as the proportion of privileged accounts with MFA enabled, servers meeting baselines, or incidents resolved within SLA.

Suppose an organization randomly samples 200 privileged accounts and finds 12 accounts without MFA enabled. The sample proportion is:

\[
\hat{p}=\frac{12}{200}=0.06=6\%
\]

The organization can construct a CI for the population proportion. For proportions, the Wilson method is generally more stable than the simple Wald interval, especially when the proportion is near 0 or 1 or the sample is not large.

The two-sided Wilson interval at confidence level (1-\alpha) can be written as:

\[
\frac{\hat p+\frac{z^2}{2n}\;\pm\;z\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}
\]

Where:

- \(\hat p\) is the sample proportion.
- \(n\) is the sample size.
- \(z\) is the standard normal quantile corresponding to the chosen two-sided confidence level.

If the 200 accounts were not randomly sampled—for example, picking easily accessible accounts or drawing from only one system—the CI from the formula above will not fix selection bias. Describe the sampling method and target population clearly.

### Zero-event case

If zero incidents are detected in a sample, one cannot conclude that incident probability or rate is 0. The confidence interval still has a non-zero upper bound. With small samples, zero observed events are usually insufficient to prove risk is negligible. Exact binomial or suitable methods can be used to estimate the upper bound.

## 7. Confidence intervals for incident frequency

Organizations can model incident counts per unit of time or exposure, such as incidents per year, per 1,000 endpoints, or per 10,000 transactions.

Assuming event counts follow a Poisson distribution with a stable rate, observed events within an exposure window can estimate the rate. With \(k\) events over exposure time \(T\), the rate estimate is:

\[
\hat{\lambda}=\frac{k}{T}
\]

Units of \(\hat{\lambda}\) must align with units of \(T\). For example, 8 incidents over 4 observation years correspond to 2 incidents per year within that data scope.

A two-sided exact Poisson interval for the rate can be expressed using chi-square quantiles:

\[
\lambda_L=\frac{1}{2T}\chi^2_{2k,\;\alpha/2},\qquad
\lambda_U=\frac{1}{2T}\chi^2_{2(k+1),\;1-\alpha/2}
\]

For \(k=0\), the lower bound is set to 0 by convention; the upper bound remains positive. This calculation relies on Poisson assumptions and the corresponding exact interval definition. If incidents exhibit seasonality, clustering, campaign dependence, or time-varying rates, a simple Poisson model may be inappropriate.

### Interpretation example

A group of systems recorded 8 security incidents over 4 years. The estimated rate is 2 incidents/year. The confidence interval for the rate reflects uncertainty from observing only 8 events. If a 95% confidence interval is used, do not interpret it as "a 95% chance that next year will have between the lower bound and upper bound incidents." That is a question about future incident counts and requires a prediction interval or predictive distribution.

## 8. Confidence intervals for mean loss

Mean loss can be used to estimate cost per incident or as an input for annual loss models. With independent samples from a population with finite variance, the t-interval for the mean typically has the form:

\[
\bar{x}\;\pm\;t_{n-1,\;1-\alpha/2}\frac{s}{\sqrt{n}}
\]

Where:

- \(\bar{x}\) is the sample mean.
- \(s\) is the sample standard deviation.
- \(n\) is the sample size.
- \(t_{n-1,\;1-\alpha/2}\) is the t-distribution quantile with \(n-1\) degrees of freedom.

This method is suitable when the conditions for inference about the mean are adequately met. With small samples and strongly skewed loss distributions, the t-interval may perform poorly. Consider bootstrap, data transformation, or an appropriate distributional model, and report limitations.

For example, an organization has cost data from closed incidents. Before calculating the mean and CI, verify whether costs share the same definition, whether indirect costs are included, whether incidents are independent, whether data omits unrecorded losses, and whether monetary values are normalized to a common time basis.

## 9. Bootstrap and confidence intervals for complex metrics

Bootstrap is a resampling method from observed data used to estimate the sampling distribution of a statistic. This method is useful when analytical formulas are difficult to apply, such as for medians, quantiles, differences between groups, or model statistics.

Basic bootstrap procedure:

1. Prepare a quality-checked data sample.
2. Draw a bootstrap sample by sampling with replacement from the original sample, keeping the same sample size.
3. Compute the statistic of interest on the bootstrap sample, such as mean, median, or 95th percentile.
4. Repeat many times to build the bootstrap distribution of the statistic.
5. Take appropriate quantiles of the bootstrap distribution to form the interval per the chosen method.
6. Check stability, assumptions, and method limitations.

Illustrative Python code for bootstrapping the mean:

```python
import numpy as np

# losses contains losses of independent and comparable incidents
losses = np.array([45, 60, 75, 80, 95, 110, 130, 160], dtype=float)

rng = np.random.default_rng(2026)
n_boot = 10000
boot_means = np.empty(n_boot)

for i in range(n_boot):
    sample = rng.choice(losses, size=len(losses), replace=True)
    boot_means[i] = sample.mean()

lower, upper = np.quantile(boot_means, [0.025, 0.975])
print(lower, upper)
```

This is a technical illustration; numerical results depend on input data and method. For clustered or time-series data, independent observation-level bootstrap can break dependence structures. In those cases, cluster bootstrap, block bootstrap, or another suitable method is needed.

Bootstrap cannot fix biased data, unrepresentative samples, or too few observations. For very heavy-tailed data, extreme events may not yet have appeared in the sample; bootstrap cannot recreate events never observed.

## 10. Confidence intervals in Monte Carlo simulation

Quantitative risk analysis can use Monte Carlo to simulate frequency and loss magnitude over many runs. Outputs typically include expected loss, loss percentiles, or threshold exceedance probabilities.

When using simulation, distinguish at least two sources of uncertainty:

- **Simulation uncertainty (Monte Carlo error):** error from running only a finite number of simulation iterations. Increasing the run count generally reduces this component.
- **Parameter/model uncertainty:** error from uncertain input data, assumed distributions, correlations, event modeling approaches, and assumptions. Simply increasing simulation iterations does not automatically eliminate this component.

For example, 100,000 simulations may produce a numerically stable expected loss estimate, but if incident frequency or input loss distributions were estimated from very sparse data, the result still carries high uncertainty. Reports must state both simulation stability and sensitivity to parameters and assumptions.

### CI for the simulated mean

If simulation runs are independent and have finite variance, the Monte Carlo standard error of the sample mean can be estimated by:

\[
SE_{MC}=\frac{s_{sim}}{\sqrt{N}}
\]

Where \(s_{sim}\) is the standard deviation of the simulation outputs and \(N\) is the number of iterations. Suitable approximations can form an interval for the simulated mean. If runs are not independent, such as using MCMC chains, standard error methods accounting for autocorrelation are required.

### CI for loss percentiles

The 95th or 99th percentile is often used to examine losses in the distribution tail. Estimating percentiles requires more simulations than estimating the mean to achieve similar stability, especially for very high percentiles. Bootstrap or order-statistics methods can evaluate percentile uncertainty. Check how many observations actually fall in the tail; running more simulations does not fix a flawed tail model.

## 11. Confidence intervals and loss metrics

A risk model may report multiple metrics. Each metric may require a different interval type and interpretation.

| Metric | Meaning | Interval to consider |
|---|---|---|
| Incident frequency | Expected events per unit of time/exposure | CI for rate or count-model parameter |
| Mean loss per incident | Average loss level per data definition | CI for mean |
| Expected Annual Loss | Expected loss in one year per model | CI for model parameter or expected mean; clarify uncertainty sources |
| VaR at 95% | 95th percentile of the loss distribution in the period | CI for quantile for estimate uncertainty; prediction distribution for future loss |
| Tail Value at Risk / Expected Shortfall | Average loss in the tail beyond a percentile threshold per chosen definition | Interval for tail quantity, typically needing suitable modeling or bootstrap |
| Exceedance probability | Likelihood that loss exceeds a defined level | CI for proportion/probability or model parameter interval |

For example, if an organization estimates Expected Annual Loss at 5 billion VND and the 95% CI for the model expectation is 3.5–7 billion VND, this does not mean actual loss next year is guaranteed to fall in that range. It describes uncertainty in estimating the expectation under the method used. To describe actual total loss next year, a predictive distribution or future-outcome simulation is required.

## 12. How to read and report confidence intervals

A good report presents numbers alongside units, scope, methods, and limitations. The following structure can be used:

- **Metric:** which parameter is being estimated?
- **Point estimate:** value computed from data.
- **Interval:** lower bound and upper bound.
- **Confidence level:** for example, 95%.
- **Data:** source, timeframe, scope, sample size, and sampling method.
- **Method:** Wilson, t-interval, exact Poisson, bootstrap, or other method.
- **Assumptions:** independence, distribution, stability, or model used.
- **Limitations:** missing data, bias, outliers, definition changes, or model uncertainty.
- **Governance implication:** which decision this interval informs and what supplemental information is needed?

Example wording:

> In a random sample of 200 privileged accounts audited in October, 12 accounts lacked MFA enabled, corresponding to a 6% sample rate. A 95% Wilson confidence interval is reported alongside this rate to reflect sampling uncertainty. The result applies only to the account population within the sampling scope and depends on the completeness of the account inventory.

Do not present charts or numerical intervals without stating units, timeframe, and definitions. Readers must know whether a rate is per account, per system, or per transaction; whether loss is direct cost or total cost; and whether the timeframe is one quarter or one year.

## 13. Using confidence intervals in governance decisions

Confidence intervals help assess estimate certainty and the degree of prudence required. Applications include:

- Comparing breach rates before and after control deployment, while examining the interval of the difference.
- Estimating incident frequency for SOC or operational resource planning.
- Evaluating average loss uncertainty to build budgets and scenarios.
- Assessing uncertainty in threshold exceedance probabilities or loss percentiles.
- Determining when additional data collection is needed before making hard-to-reverse decisions.
- Showing leadership which parts of a result are well supported by data and which remain uncertain.

CIs do not replace risk assessment, risk appetite, or governance judgment. If the upper bound of a metric exceeds an acceptable threshold, the organization may need scenario analysis, interim controls, or supplemental data. However, do not automatically treat the upper bound as the official risk level unless internal methodology specifies how to use it.

A wide interval may signal a need to improve data, event classification, or control design. Sometimes an organization should prioritize reducing uncertainty by improving monitoring quality, standardizing loss recording, or expanding inventory coverage rather than immediately altering technical controls.

## 14. Practical scenario: estimating the rate of privileged accounts lacking MFA

An organization wants to know MFA coverage for privileged accounts on a cloud platform. The IAM inventory lists 600 accounts, though some applications also maintain local accounts. The assessment team first verifies the population, then takes a random sample of 200 accounts within the defined scope. In the sample, 12 accounts fail to meet the MFA requirement.

### Step 1: Identify the metric

The metric to estimate is the proportion of privileged accounts in the defined population that do not have MFA enabled at the time of inspection. This is a state proportion, not the probability that an account will be compromised in the future.

### Step 2: Define sample and method

The sample proportion is 12/200 = 6%. The team uses a 95% Wilson interval for the population proportion. Sampling must fit the population; if the population is stratified by platform or account type, the sample design must reflect that.

### Step 3: Check limitations

The team verifies that the list includes cloud accounts, local application accounts, and vendor accounts within scope. If uninventoried account sources remain, the CI reflects only the known population and does not cover omitted accounts. The team also verifies the definition of "MFA compliant" and the state extraction timestamp.

### Step 4: Interpret and act

The report presents the sample rate alongside the confidence interval, data sources, sampling method, and limitations. The control owner verifies non-compliant accounts, handles exceptions, and plans remediation. The risk owner reviews residual risk. After remediation, the organization can take a new sample or inspect the entire population to evaluate improvement.

Here, the CI describes uncertainty of the proportion within the sampled population. It does not directly tell the probability of account attack and does not replace control effectiveness evaluation.

## 15. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Interpreting 95% CI as 95% probability the parameter lies in the interval in the frequentist sense | Confuses long-run coverage with posterior probability | Correctly state the meaning of the sampling procedure and method |
| Confusing CI of the mean with prediction interval of future incidents | Misjudges plausible range of future outcomes | Clarify whether a parameter or future observation is being described |
| Reporting only the point estimate | Obscures uncertainty | Report CI, sample size, and limitations |
| Assuming a narrow interval is always accurate | Ignores bias and wrong assumptions | Check representativeness, data quality, and model |
| Increasing sample size without examining dependence | Underestimates standard error | Use methods adjusted for clustering, time, or dependence |
| Using Wald interval for proportions near 0 or 1 with small samples | May produce unreasonable bounds | Consider Wilson or exact intervals |
| Concluding likelihood is 0 when zero incidents are observed | Underestimates rare risks | Report upper bound and observation limits |
| Treating many Monte Carlo runs as solving all uncertainty | Ignores parameter error and model error | Separate Monte Carlo error, parameter uncertainty, and model uncertainty |
| Bootstrapping unrepresentative data | Interval reflects biased sample | Fix data design and use structure-appropriate bootstrap |
| Choosing confidence level to get a favorable result | Distorts decisions | Set confidence level by objective and policy before analysis |
| Omitting timeframe, unit, or population | Cannot compare or reproduce | Clearly state scope, timeframe, units, and definitions |

## 16. Template for recording confidence intervals

A quantitative record can store the following fields:

| Field | Content to record |
|---|---|
| Risk/metric ID | Identifier of the risk or metric analyzed |
| Parameter | Parameter to estimate: proportion, rate, mean, quantile, or coefficient |
| Population/scope | Population, systems, units, and applicable timeframe |
| Sample design | Size, sampling method, stratification/clustering, and exclusion criteria |
| Data source | Source, extraction date, definitions, and accountable person |
| Point estimate | Point estimate and units |
| Interval bounds | Lower bound and upper bound |
| Confidence level | Chosen confidence level |
| Method | Wilson, t-interval, Poisson, bootstrap, or other method |
| Assumptions | Assumptions regarding independence, distribution, stability, and model |
| Data limitations | Missing data, bias, outliers, and definition changes |
| Interpretation | Correct interpretation of the interval |
| Decision impact | Governance decision supported and usage limits |
| Reviewer/owner | Analyst, reviewer, and owner |
| Review trigger | Conditions requiring update or recalculation |

Records should retain formulas, analysis code, or tool configurations sufficient to reproduce results when appropriate. If data contains sensitive information, control access permissions and store only what is necessary.

## Self-check

Before using confidence intervals in a risk report, ask yourself:

- Which parameter or quantity is being estimated?
- Have the population, scope, and timeframe been defined?
- Is the sample design representative and matched to data structure?
- Was the confidence level chosen before viewing results and is it justified?
- Is the method suitable for a proportion, rate, mean, or quantile?
- Are assumptions about independence, distribution, and stability reasonable?
- Have confidence intervals been distinguished from prediction intervals and credible intervals?
- Has simulation uncertainty been separated from parameter and model uncertainty?
- Are data limitations, biases, and zero-observation cases explained?
- Does the report state units, lower bound, upper bound, sample size, and interpretation?
- Does the decision consider uncertainty without turning the CI into an automatic threshold?

If these cannot yet be answered, document the limitations and verification steps. A confidence interval is only useful when readers understand what it describes, which method it relies on, and what conclusions it cannot support.

## Conclusion

Confidence intervals add information about the uncertainty of an estimate derived from data. In quantitative risk analysis, they can apply to proportions, frequencies, means, quantiles, and model parameters. Interval construction must suit the metric, sample design, data quality, and statistical assumptions.

Analysts must distinguish confidence intervals from prediction intervals and credible intervals, and separate simulation error from parameter uncertainty and model uncertainty. Reports should state point estimates, lower and upper bounds, confidence level, scope, method, and limitations. When interpreted properly, confidence intervals help leadership understand evidence certainty, identify needs for supplemental data, and make more transparent risk governance decisions.
