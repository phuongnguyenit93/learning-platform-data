# Monte Carlo simulation in quantitative risk analysis

When assessing information security risks, a single number usually cannot fully describe the degree of uncertainty. The number of incidents in a year can vary; investigation, recovery, disruption, and legal obligation costs also differ for each incident. Relying solely on a "best estimate" value risks overlooking the possibility of low losses, very large losses, or conditions under which risk escalates sharply.

**Monte Carlo simulation** is a quantitative analysis method that uses random sampling from probability distributions of input variables to compute a model many times. The result is a set of possible outcomes, through which an organization estimates loss distributions, exceedance probabilities, percentiles, and the degree of risk uncertainty.

In the **SECURITY_GOVERNANCE_RISK** module, Monte Carlo helps transform risk scenarios, incident data, expert estimates, and control effectiveness into decision-support information. Results can be used to compare treatment options, examine residual risk, prioritize budgets, and explain why a risk needs escalation. Simulation does not replace defining objectives, scope, owners, risk appetite, and input evidence.

## 1. What problem does Monte Carlo solve?

Quantitative analysis often needs to estimate quantities that are not known precisely, such as:

- How many times a type of incident may occur in one year.
- The proportion of incidents leading to data loss or service disruption.
- Number of records, customers, or systems affected.
- Time to detect, contain, and recover.
- Investigation, legal, notification, compensation, and remediation costs.
- Reduction in frequency or loss magnitude achieved by controls.

A simple approach is to assign a single value to each variable and compute one result. This is easy to explain but fails to show input variability. Monte Carlo replaces each single value with an appropriate distribution, then samples repeatedly to observe how results vary.

For example, instead of assuming a ransomware incident always causes 2 billion VND in damage, the assessment team can model loss per incident using a distribution with small values, common values, and plausible large values. Instead of assuming one incident occurs every year, the team can model incident counts using a frequency distribution. The simulation combines both factors to produce an annualized loss distribution.

Monte Carlo is particularly useful when:

- Multiple input variables are uncertain and calculation relationships are clear enough to model.
- Outcomes depend on combinations of multiple factors.
- Knowing the probability of exceeding a loss threshold or recovery objective is needed.
- Comparing multiple control options within the same model is required.
- A single mean value is insufficient to capture tail risk in the distribution.

The method does not automatically make weak data reliable. If inputs are wrong, distributions are unsuitable, or the model omits a key mechanism, running millions of iterations can still produce wrong results that look highly precise.

## 2. Core idea of the simulation

A Monte Carlo model consists of three components:

1. **Uncertain input variables:** quantities described by probability distributions, such as incident frequency, downtime days, or recovery cost.
2. **Calculation model:** formulas or logic combining input variables to produce an outcome, such as total loss in one year.
3. **Repeated sampling process:** a computer draws a set of random values from the distributions, computes the outcome, stores it, and repeats many times.

Each run of the model is called a *simulation run* or *iteration*. One iteration represents one plausible state under the model's assumptions. The collection of outcomes across many iterations forms the output distribution.

```mermaid
flowchart TD
    A[Define scenario and scope] --> B[Select input variables and distributions]
    B --> C[Random sampling]
    C --> D[Calculate outcome per model]
    D --> E[Store result of one iteration]
    E --> F{Sufficient iterations?}
    F -->|No| C
    F -->|Yes| G[Analyze output distribution]
    G --> H[Compare thresholds, options, and sensitivity]
    H --> I[Decide and document assumptions]
```

Simple example: if recovery cost is sampled as 1.2 billion VND, downtime days is sampled as 3 days, and daily disruption cost is 400 million VND, the model can compute that iteration's loss as the sum of the two items. The next iteration may yield a different recovery cost and downtime duration.

## 3. Modeling cybersecurity risk

Before choosing distributions, clearly describe the scenario and the quantity to estimate. A model should not start with the question "which distribution should we use?" but rather "what event could occur, what losses does it generate, and what decision needs support?".

### Scenario statement

A scenario can be structured as:

> Due to **[threat source or condition]**, **[risk event]** may occur against **[asset/process]**, leading to **[consequences and impact on objectives]**.

Example: "Due to compromise of a vendor's administrator account, an attacker may access customer systems and exfiltrate personal data, leading to investigation, notification, remediation, legal obligations, and reputational loss."

The scenario needs clear boundaries: which assets, which incident types, which units, which timeframe, which loss types are included, and which losses lie outside the model.

### Separating frequency and severity

A loss model typically separates two factors:

- **Frequency:** number of times the event occurs within a time period.
- **Severity:** loss arising from each event.

Aggregate loss in one year can be expressed as:

\[
S = \sum_{i=1}^{N} L_i
\]

Where:

- \(N\) is the number of events in the year.
- \(L_i\) is the loss of the \(i\)-th event.
- \(S\) is the total loss in the year.

If average event frequency is \(\lambda\) times per year and per-event loss has expectation \(E[L]\), then in a simple model with independent frequency and severity:

\[
E[S] = \lambda \times E[L]
\]

This is the expected annual loss. It is useful for summarization, but does not fully describe the probability of a year with zero incidents, a year with multiple incidents, or a single incident causing massive loss.

### Expanding into a loss model

A model can break severity into components:

\[
L = C_{response} + C_{recovery} + C_{interruption} + C_{legal} + C_{customer} + C_{other}
\]

Components may include response, recovery, operational disruption, legal counsel, customer notification and support, compensation, or other costs. Avoid double counting. For instance, internal incident response staffing costs should not appear in response costs and also be added again to recovery costs for the same labor hours.

Not every consequence converts easily into money. Impacts on reputation, customer trust, human safety, or lost strategic opportunities may require separate indicators, qualitative scenarios, or supplementary analysis rather than forcing an unsubstantiated monetary number.

## 4. Choosing probability distributions for inputs

A probability distribution describes what values a variable can take and their relative likelihoods. Distribution selection should be based on the variable's meaning, data, and assumptions—not merely on what is convenient in software.

| Distribution or modeling approach | When it may be appropriate | Cybersecurity example |
|---|---|---|
| Bernoulli | An event has two states in a single trial | Whether a penetration test finds a successful exploit or not |
| Binomial | Number of successes in a fixed number of trials, with independent trials and equal success probability | Number of affected systems in a group of similar systems when independence holds |
| Poisson | Number of events in a time period, with a relatively stable average rate and appropriate assumptions | Number of incidents of a given type in one year |
| Triangular | Minimum, most likely, and maximum estimates exist, but data is limited | Incident handling cost based on three-point estimates |
| PERT/Beta-PERT | Three estimates exist like triangular, but greater weight is desired around the most likely value | Recovery time or number of downtime days |
| Lognormal | Variable is strictly positive and right-skewed, with some cases having a heavy tail | Loss costs or remediation duration |
| Empirical | Sufficient relevant observed data exists and an empirical distribution can be used | Costs from historical incidents of comparable scope |
| Discrete/categorical | Distinct scenarios exist with estimated probabilities or weights | Minor, moderate, and major impact tiers with corresponding costs |

### Poisson distribution for event counts

If the number of events in a time period can be modeled by a Poisson distribution with parameter \(\lambda\), the probability of exactly \(k\) events is:

\[
P(N=k)=\frac{e^{-\lambda}\lambda^k}{k!}
\]

In the basic Poisson model, both the mean and variance of event counts equal \(\lambda\). Standard assumptions include a stable average rate over the timeframe, independent event occurrences, and negligible probability of multiple events occurring in a very short interval. If incidents tend to cluster, vary seasonally, or depend on a shared event, homogeneous Poisson may be unsuitable.

### Triangular distribution

The triangular distribution is defined by three parameters:

- \(a\): minimum value.
- \(m\): most likely value (mode).
- \(b\): maximum value.

with \(a \leq m \leq b\). The expected value of the distribution is:

\[
E[X]=\frac{a+m+b}{3}
\]

This distribution is easy to explain when experts can provide three estimates despite lacking historical data. However, minimum and maximum bounds must be substantiated; do not treat them as absolute limits if real-world outcomes could exceed them.

### Lognormal distribution

Lognormal fits right-skewed positive variables when the logarithm of the variable can be modeled roughly as a normal distribution. Certain losses feature many small cases and a few very large ones, making lognormal a candidate to examine. Check data, distribution tails, and goodness of fit; do not assume all cybersecurity costs are lognormal by default.

### Using data and expert judgment

Input sources can include internal incident data, loss reports, insurance data, industry data, test results, ticket handling times, and expert estimates. When combining multiple sources, record scope, incident definitions, currency, price year, completeness, and differences across environments.

When using expert judgment, collect it systematically: plausible low value, most likely value, plausible high value, rationale for each estimate, and confidence level. Multiple experts can be consulted and discrepancies discussed rather than taking a mechanical average.

## 5. Modeling controls in quantitative analysis

Controls can affect event likelihood, event count, loss magnitude, or detection and recovery times. Do not convert a qualitative assessment such as "good control" into an arbitrary risk reduction percentage.

Examples:

- MFA and identity management can reduce the likelihood of certain account takeover methods.
- Least privilege can reduce blast radius if an account is compromised.
- Monitoring and response can reduce unauthorized dwell time and resulting costs.
- Isolated backups and recovery drills can reduce downtime or data loss extent.
- Vendor management can reduce unnecessary access and shorten access revocation times.

In the model, control impact can be represented by changing frequency parameters, severity distributions, or conditional variables. For instance, simulate before and after control deployment using two substantiated parameter sets. If data exists on control effectiveness, uncertainty in that effectiveness can also be incorporated into the model.

When comparing options, include deployment, operation, training, integration, and maintenance costs. Options that reduce expected loss but create very high operating costs or introduce other risks must be evaluated holistically.

## 6. Correlation and dependencies between variables

A critical modeling assumption is whether input variables are independent or related. Ignoring dependencies can cause the model to misestimate the probability of extreme combinations.

Examples:

- A severe incident may simultaneously increase the number of affected systems and prolong recovery time.
- A vendor outage can simultaneously impact multiple dependent services.
- An attack campaign may generate multiple events within a short period.
- Weak monitoring can increase both detection time and investigation costs.
- A widespread event can drive up response service fees at the same time recovery demand peaks.

If variables are sampled independently when in reality they are positively correlated, the model may underestimate the likelihood of multiple adverse conditions occurring together. Conversely, assigning correlation without evidence can also skew results.

Approaches to handle this include:

- Building conditional models where one variable depends on the state of another.
- Using historical data to estimate correlations when data is sufficiently relevant.
- Using joint distributions or copulas in advanced models when capability and evidence exist.
- Constructing shared scenarios such as vendor outages, regional disruptions, or multi-system events.
- Testing multiple correlation assumptions to see how sensitive outputs are.

For common-cause risks, examine the possibility of multiple systems or units being impacted simultaneously. Do not sum per-system losses as if events were always independent if they can stem from a single incident.

## 7. Steps to execute a Monte Carlo simulation

A practical workflow may include the following steps.

### Step 1: Define the decision to support

Clearly state what question the simulation is meant to answer. For example: "What is the probability that total annual ransomware loss exceeds 5 billion VND under current assumptions?" or "Which control option reduces the probability of exceeding the 3 billion VND threshold more?"

### Step 2: Define scenario and model boundaries

Describe assets, threat sources, events, consequences, timeframe, and organizational scope. Clearly define which loss items are included, which are excluded, and how double counting is prevented.

### Step 3: Identify input variables

List variables to model such as incident frequency, cost per incident, affected records, downtime days, daily cost, and control effectiveness. Do not include a variable just because it is measurable; each variable must have a clear link to the model and decision.

### Step 4: Collect data and choose distributions

Select internal data, external data, or expert judgment. Define parameters, distributions, units, timeframes, and rationales. Check whether the data represents the current scenario, scale, and environment.

### Step 5: Build calculation logic

Write out formulas or processing flow before simulating. Determine which variables are sampled once per year, which are sampled per event, and which depend on other variables. Verify units and avoid double counting.

### Step 6: Run the simulation

In each iteration, sample inputs, compute the event count, compute the loss for each event, and aggregate the result. Store outputs for analysis. Choose enough iterations so key metrics stabilize adequately.

### Step 7: Analyze results

Examine mean, median, percentiles, exceedance probabilities, loss exceedance curve, and sensitivity to inputs. Do not present only a single summary figure.

### Step 8: Verify and interpret

Check reasonableness, convergence, sensitivity, assumptions, data, and limitations. Compare against empirical information, expert judgment, and independent scenarios where possible.

### Step 9: Translate results into decisions

Compare against risk appetite, loss thresholds, control costs, and treatment options. Record the authorized decision-maker, decision, conditions, and review date.

## 8. Quantitative example: annual ransomware loss

Suppose an organization wants to estimate annual monetary loss from a category of ransomware incidents affecting business systems. The assessment team agrees on a loss scope covering response, recovery, and operational disruption; hard-to-quantify reputational losses are not yet included in the monetary model.

Illustrative assumptions:

- Annual incident count is modeled by a Poisson distribution with \(\lambda=0.4\) incidents/year.
- Loss per incident is modeled by a triangular distribution: minimum 0.5 billion VND, most likely 2 billion VND, and maximum 10 billion VND.
- Frequency and per-event loss are assumed independent in the basic example.
- Each iteration represents one year.

The expected loss per incident is:

\[
E[L]=\frac{0.5+2+10}{3}=4.167\text{ billion VND}
\]

With the Poisson frequency model, the annualized expected loss is:

\[
E[S]=0.4\times4.167\approx1.667\text{ billion VND/year}
\]

The figure of 1.667 billion VND is the expectation under the assumptions, not a guarantee that the organization will lose that exact amount each year. Many years may have zero incidents, some years may have one incident, and some years may have multiple incidents. Each incident's loss also varies.

With \(\lambda=0.4\), the probability of zero incidents in a year under the Poisson distribution is:

\[
P(N=0)=e^{-0.4}\approx0.6703
\]

That is, roughly 67% of simulated years have zero incidents in this scenario. If the model contains no other baseline losses, the median annual loss will be 0 even though expected annual loss remains 1.667 billion VND. This clearly illustrates how looking only at the mean misses the shape of the distribution.

### Illustrative simulation code

The following snippet illustrates generating 100,000 simulation iterations. Loss unit is billion VND. Parameters serve only as a learning example, not standard benchmarks for a specific industry or organization.

```python
import numpy as np

rng = np.random.default_rng(42)
iterations = 100_000
annual_frequency = 0.4

# Each element is the simulated number of incidents in one year.
event_counts = rng.poisson(annual_frequency, size=iterations)
annual_losses = np.zeros(iterations)

for year, count in enumerate(event_counts):
    if count > 0:
        event_losses = rng.triangular(
            left=0.5,
            mode=2.0,
            right=10.0,
            size=count,
        )
        annual_losses[year] = event_losses.sum()

expected_loss = annual_losses.mean()
median_loss = np.quantile(annual_losses, 0.50)
percentile_95 = np.quantile(annual_losses, 0.95)
probability_over_5 = np.mean(annual_losses > 5.0)

print(f"Expected annual loss: {expected_loss:.3f} billion VND")
print(f"Median annual loss: {median_loss:.3f} billion VND")
print(f"95th percentile: {percentile_95:.3f} billion VND")
print(f"P(annual loss > 5): {probability_over_5:.2%}")
```

Actual code output depends on the sampler and runtime environment version. The simulated expected value will fluctuate around the theoretical value of 1.667 billion VND when the iteration count is sufficiently large. Median, 95th percentile, and probability of exceeding 5 billion VND provide information distinct from the mean; they should not be inferred solely from expected loss.

### Interpreting results

If the median is significantly lower than the mean, this can reflect a right-skewed distribution: most years experience low or zero loss, while a few years with major losses pull the mean upward. The 95th percentile indicates the threshold that roughly 95% of simulated outcomes do not exceed according to the model. The probability of exceeding 5 billion VND supports answering questions about the likelihood of exceeding a governance threshold.

Results must be placed alongside risk appetite and the organization's financial and operational capacity. If the 5 billion VND threshold is an unacceptable loss level, the organization can examine options to reduce frequency, reduce loss magnitude, or strengthen resilience.

## 9. Key output metrics

Monte Carlo produces an outcome distribution, so multiple complementary metrics should be used.

| Metric | Meaning | Usage |
|---|---|---|
| Mean / Expected Loss | Average loss according to the model | Overall comparison, estimating expected loss |
| Median (P50) | Half of outcomes fall below and half above | Describing central outcome when distribution is skewed |
| Percentile (P90, P95, P99) | Threshold not exceeded by a given share of outcomes | Examining loss levels in adverse situations |
| Probability of Exceedance | Probability that outcome exceeds a defined threshold | Checking risk appetite thresholds or loss limits |
| Loss Exceedance Curve (LEC) | Relationship between loss threshold and exceedance probability | Comparing exposure across multiple thresholds |
| Standard Deviation | Dispersion around the mean | Referencing variability, especially when not heavily skewed |
| VaR | Loss percentile at a defined confidence level | Summarizing a loss threshold in the tail |
| CVaR/Expected Shortfall | Average loss in the tail beyond VaR per chosen definition | Viewing severity once inside the high-loss region |

### Percentiles and exceedance probability

If the 95th percentile of annual loss is 8 billion VND, it can be interpreted that roughly 95% of model outcomes do not exceed 8 billion VND and roughly 5% exceed that threshold, under the stated quantile estimation method. This is a probability conditional on the model and assumptions, not a guarantee that real-world losses will follow this exact ratio.

Exceedance probability can be calculated directly:

\[
P(S>x)\approx\frac{\text{number of iterations with }S>x}{\text{total number of iterations}}
\]

### VaR and CVaR

Value at Risk (VaR) at the 95% confidence level is commonly understood as the 95th percentile of the loss distribution. VaR indicates a threshold, but does not indicate the average loss or severity beyond that threshold.

Conditional Value at Risk (CVaR), also called Expected Shortfall under some conventions, describes the average loss in the tail exceeding the VaR threshold. The calculation convention must be explicitly stated, especially for discrete distributions or when probability mass sits exactly at the VaR threshold. Do not use VaR as an absolute maximum limit.

## 10. Loss Exceedance Curve (LEC)

A loss exceedance curve plots the probability of loss exceeding a threshold along the horizontal axis. The horizontal axis is the loss level; the vertical axis is the exceedance probability within the modeled timeframe.

For example, a curve can help answer:

- What is the probability of annual loss exceeding 1 billion VND?
- What is the probability of exceeding 5 billion VND?
- What loss level is exceeded in only about 1% of simulated outcomes?
- Which control option reduces exceedance probability the most?

The curve is more informative than a single mean when leadership needs to evaluate multiple loss thresholds. However, the curve is only as reliable as the supporting data and assumptions. If data is insufficient to model ultra-rare events, the tail of the curve can be highly uncertain.

## 11. Sensitivity analysis and identifying key drivers

After running a simulation, identify which input variables have the greatest influence on results. This helps the organization understand where to collect better data and which controls are most likely to make a difference.

Methods include:

- **One-way sensitivity analysis:** varying one input while holding others at assumed values to observe impact.
- **Rank correlation:** examining which inputs strongly correlate with simulation outputs; exercise caution when nonlinear relationships or dependencies exist.
- **Tornado chart:** ranking variables by impact magnitude across chosen ranges.
- **Variance-based or global sensitivity analysis:** attributing output variance to input variables and their interactions when appropriate.
- **Scenarios:** comparing baseline state, adverse state, and post-control state.

For example, results may be most sensitive to downtime duration, number of affected systems, or recovery cost. If downtime is the dominant driver, the organization may need to improve redundancy, recovery drills, and vendor dependencies rather than solely increasing budget for detection tools.

Sensitivity does not prove causality on its own. It shows how the model output changes when inputs vary as described. Real-world feasibility and the cost of altering that variable must be evaluated.

## 12. Comparing control options with simulation

Monte Carlo can run the same model structure under different assumption sets:

- **Baseline scenario:** current controls and current data.
- **Option A:** deploy MFA and privileged account management.
- **Option B:** add monitoring, response, and detection-time caps.
- **Option C:** combine preventive, detective, and recovery controls.

For each option, parameters must be adjusted based on evidence or substantiated assumptions. For example, MFA can reduce account compromise probability via certain vectors, but does not eliminate session hijacking or abuse of legitimate privileges. Better monitoring can shorten detection time, though it does not necessarily reduce initial attack attempts.

Comparison outputs may include:

- Change in expected annual loss.
- Change in probability of exceeding loss thresholds.
- Change in P95 or CVaR.
- Control implementation and operating costs.
- New risks or new dependencies introduced by the option.
- Time required for the control to become effective.

Expected loss reduction benefit per the model can be calculated as:

\[
\text{EAL Reduction}=E[S_{base}]-E[S_{control}]
\]

This is not net benefit. For economic comparison, also consider control costs over the same timeframe and other benefits or impacts. Do not conclude an option is superior solely because it reduces EAL if it fails to address extreme loss thresholds or mandatory obligations.

## 13. Number of iterations and convergence checking

More iterations generally reduce sampling error for certain statistics, but cannot fix model or data bias. There is no single iteration count suitable for every problem.

Organizations can:

- Run a small trial with few iterations to verify logic and units.
- Gradually increase iterations and monitor stability of key reported metrics.
- Re-run with different random seeds to see whether results fluctuate noticeably.
- Increase iterations when estimating very small probabilities or distribution tails.
- Check confidence intervals or Monte Carlo standard error for the mean, percentiles, and exceedance probabilities.

For example, estimating a 0.1% probability with 10,000 iterations yields only about 10 expected threshold exceedances; that count is usually too small for stable tail estimation. More iterations or advanced sampling methods are needed while still scrutinizing model quality.

Techniques such as Latin Hypercube Sampling, importance sampling, or quasi-Monte Carlo can improve sampling efficiency in certain problems. Use them only when the assessment team understands the method and can verify its effect on outputs.

## 14. Model verification and validation

A model can run without errors yet still fail to reflect reality. Logic, data, and outputs all need verification.

### Structure and logic checks

- Does each variable have a clear definition, unit, and plausible value range?
- Do formulas accurately reflect the loss-generating mechanism?
- Are any costs double-counted or key components omitted?
- Which variables are sampled annually versus per event?
- Are independence or correlation assumptions reasonable?
- Are boundary conditions and zero-incident years handled properly?

### Data and distribution checks

- Does the data represent current assets, scale, timeframe, and environment?
- Are incidents defined consistently across sources?
- Are there missing, duplicate, biased, or underreported records?
- Do distribution parameters align with data and expert judgment?
- Have extreme values been examined and explained?

### Output checks

- Is the simulated mean close to the theoretical value where analytically computable?
- Do outputs move logically when inputs increase or decrease?
- Does the distribution reflect scenario characteristics?
- Are results reasonable compared to history, industry data, or expert review?
- Do key metrics stabilize as iterations increase?

### Independent validation

For models influencing critical decisions, an appropriately qualified independent reviewer should examine formulas, data, assumptions, code, outputs, and limitations. The model builder should not be the sole person confirming model trustworthiness.

## 15. Uncertainty, limitations, and model risk

Monte Carlo represents uncertainty within the variables included in the model. It does not automatically detect omitted factors.

### Aleatory and epistemic uncertainty

- **Aleatory uncertainty:** inherent variability of events, such as loss magnitude differing from one incident to another.
- **Epistemic uncertainty:** lack of knowledge about parameters, mechanisms, or data, such as not knowing exact incident frequency due to incomplete historical logging.

Sampling from a fixed-parameter distribution typically represents assumed aleatory variability. If parameters themselves are uncertain, parameter uncertainty may need modeling—for example, sampling average frequency from another distribution or running multiple assumption sets.

### Common limitations

- Sparse, incomplete, or inconsistently recorded internal incident data.
- Rare events with huge losses are hard to estimate in the tail.
- Rapidly changing threat landscapes make historical data unrepresentative.
- Correlations and common causes are omitted from the model.
- Reputational, legal, or privacy damages are hard to convert into money.
- Control effectiveness is assumed too optimistically.
- Models cover only identified risks, missing novel scenarios.
- Users misinterpret simulated percentiles or probabilities as guaranteed commitments.

When limitations are large, report uncertainty intervals, supplemental scenarios, or qualitative conclusions in parallel. Do not add extra decimal places to make results look more accurate.

## 16. Model governance and record keeping

Quantitative models must be governed as decision-support assets. Records should allow others to understand, reproduce, and audit results.

Items to retain:

- Objective, scope, model owner, and approver.
- Scenario descriptions, loss definitions, and timeframes.
- Variable list, units, distributions, and parameters.
- Data sources, collection timestamps, cleaning rules, and limitations.
- Expert judgment, assumptions, and rationale for choosing distributions.
- Formulas, code, library versions, and run configuration.
- Random seed or information required to reproduce runs.
- Iteration count, results, metrics, and charts.
- Convergence checks, sensitivity analysis, and validation results.
- Model limitations, exceptions, changes, and approval history.
- Governance decisions based on results and re-evaluation conditions.

When data, parameters, formulas, or code change, record versions and assess impact on prior results. Models should be reviewed upon major incidents, technology shifts, vendor changes, or shifts in risk appetite.

## 17. Common mistakes when using Monte Carlo

- **Choosing a distribution simply because software offers it:** distributions must reflect variable meaning and data.
- **Treating expert estimates as certain facts:** record estimation ranges, rationale, and confidence.
- **Ignoring correlation:** can underestimate the likelihood of multiple adverse conditions coinciding.
- **Treating large iteration counts as proof of a valid model:** more iterations only reduce sampling error, not fix a flawed model.
- **Double-counting losses:** having the same cost appear across multiple components inflates results.
- **Omitting zero-incident years:** frequency models must allow zero events when appropriate.
- **Reporting only the mean:** can obscure skewed distributions and large-loss situations.
- **Interpreting P95 as maximum loss:** outcomes can still exceed P95.
- **Reducing frequency or loss by arbitrary percentages to represent controls:** requires data or justified assumptions.
- **Ignoring control costs:** reducing expected loss does not automatically mean net positive benefit.
- **Mixing event probability with loss probability:** an incident may generate no in-scope loss or produce multiple consequence components.
- **Failing to disclose limitations:** decision-makers may trust outputs beyond what data and model support.

## 18. Applied example: comparing controls before and after deployment

Suppose an organization is considering investing in a privileged account management program to reduce unauthorized access risk to systems holding customer data.

### Baseline scenario

Administrator accounts are currently managed across separate systems. Some accounts are shared or infrequently reviewed. The assessment team models account takeover event frequency and losses covering investigation, remediation, disruption, and customer impact handling.

### Control option

The proposed program includes individual named accounts, MFA, credential vaulting, just-in-time access provisioning, session recording, and periodic reviews. The team must identify which variable each component affects:

- MFA and secrets management can affect account takeover probability.
- Least privilege and time-bound access can reduce action scope.
- Session recording and monitoring can reduce detection and investigation time.
- Access reviews can reduce unnecessary dormant accounts.

### Comparing results

The team runs the model with baseline parameters and post-control parameters. The report compares EAL, P95, threshold exceedance probabilities, and implementation/operating costs. If results show the loss tail remains high, the organization should consider additional data controls, segmentation, monitoring, and recovery.

Do not claim the program reduces risk by a fixed percentage based solely on product descriptions. Parameter changes require rationales such as test results, operational data, technical documentation, expert judgment, or evidence from comparable environments. After deployment, measure actual variables and update the model.

## 19. Roles and responsibilities when using simulation results

Monte Carlo is an analytical tool; governance accountability remains with organizational roles.

| Role | Responsibility |
|---|---|
| Risk owner | Confirms scenario, objectives, impacts, and response decisions within authority |
| Data/asset owner | Provides scope information, asset values, dependencies, and business impacts |
| Information security specialist | Analyzes event mechanisms, controls, exploitability, and technical impacts |
| Quantitative specialist / modeler | Designs model, distributions, formulas, simulation, and explains technical limits |
| Risk governance function | Ensures appropriate methodology, aggregates results, and tracks against risk appetite |
| Finance/legal/compliance | Verifies cost estimation methods, obligations, and related constraints |
| Authorized leadership | Reviews results, approves resources, and decides risk acceptance within delegated scope |
| Internal audit or independent reviewer | Evaluates process adequacy, evidence, and model governance |

The modeler is not automatically authorized to accept risk. Decision-makers must understand key assumptions, uncertainty levels, and limitations before using results.

## 20. How to implement Monte Carlo in risk governance

An adoption program can follow this sequence:

1. **Choose the governance question:** define the decision, thresholds, and metrics to estimate.
2. **Describe the scenario:** specify assets, event, consequences, scope, and timeframe.
3. **Separate frequency and severity:** define event count and per-event loss; add loss components as needed.
4. **Define variables and data:** gather internal data, external data, and controlled expert judgment.
5. **Select distributions:** explain choices, parameters, units, and limitations.
6. **Model dependencies:** examine correlations, common causes, and conditional links between variables.
7. **Build and verify the model:** validate formulas, logic, units, data, and boundary conditions.
8. **Run and check convergence:** increase iterations until key metrics are sufficiently stable.
9. **Analyze results and sensitivity:** review EAL, percentiles, exceedance probabilities, LEC, and key drivers.
10. **Compare options:** evaluate risk reduction alongside costs and side effects.
11. **Report and approve:** present results, assumptions, limitations, accountable owners, and decision.
12. **Monitor and update:** update the model when new data, control changes, incidents, or context shifts occur.

Monte Carlo helps organizations view risk as a distribution of plausible outcomes rather than a single number. When scenarios, data, distributions, dependencies, and limits are clearly documented, simulation supports option comparison, threshold exceedance evaluation, and resource prioritization. The value of results depends on model quality and how the organization translates quantitative insights into accountable decisions.
