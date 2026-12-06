# Defining Hypotheses, Primary Metrics, and Guardrail Metrics

## 1. Why Define a Hypothesis Before Running an A/B Test?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners explore Recreate, Rolling Update, Blue-Green, and Canary release methods, while practicing traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or in the cloud. When a new version changes product behavior, the team must answer an additional question: **does that change actually improve an outcome that users or the business care about?**

An A/B test answers this causal question by allocating eligible units into two groups:

- **Control (A):** continues using the current experience or behavior.
- **Treatment (B):** is exposed to the change under evaluation.

The two groups are randomly assigned using a pre-defined unit and then compared over the same time window. When properly designed, differences between the two groups can be attributed to the experimental change within the defined population and conditions.

Before splitting traffic, the team must write down a clear hypothesis, choose one primary metric to measure the outcome, and select guardrail metrics to detect side effects. Choosing metrics only after inspecting the data makes it easy to unintentionally cherry-pick a number that looks positive without reflecting the original goal.

After this lesson, learners can:

1. Turn a feature idea into a testable hypothesis.
2. Write null and alternative hypotheses and specify the expected direction of impact.
3. Choose the randomization unit, eligible audience, and exposure logging point.
4. Define a primary metric with an explicit numerator, denominator, measurement window, and data source.
5. Select guardrail metrics covering reliability, performance, data safety, and business outcomes.
6. Determine MDE, sample size, duration, and stopping rules before launch.
7. Distinguish statistical significance, practical significance, and release safety conditions.
8. Combine A/B testing with Canary and progressive delivery without conflating their goals.

## 2. From a Product Idea to a Testable Hypothesis

A good hypothesis describes the change, the affected group, the expected outcome, and why that outcome should occur. Avoid vague goals such as "the new version is better" or "user experience is improved."

A useful template:

> For **[target audience]**, when we **[specific change]**, **[outcome metric]** will **[increase/decrease by a meaningful amount]**, because **[mechanism or rationale]**, within **[measurement window]**.

Example for a catalog service:

> For eligible users searching for products, when the results page displays personalized product ranking, the add-to-cart rate within the same session will increase by at least 1 percentage point, because results better match search intent. Search error rate and p95 latency must remain within defined limits.

This hypothesis specifies:

- Target audience: eligible users searching for products.
- Change: personalized ranking algorithm.
- Primary outcome: add-to-cart rate during the search session.
- Minimum improvement: 1 percentage point absolute.
- Expected mechanism: results match user intent better.
- Guardrail conditions: search errors and latency stay below thresholds.

### 2.1. Distinguishing Percentage Points from Relative Percentage Change

If the add-to-cart rate rises from 10% to 11%, the increase is:

- **1 percentage point (absolute lift):** 11% − 10% = 1 percentage point.
- **10% relative increase (relative lift):** (11% − 10%) / 10% = 10%.

These two expressions are different. When writing hypotheses and MDEs, explicitly state whether you mean an absolute or relative difference.

### 2.2. Null Hypothesis and Alternative Hypothesis

In statistical hypothesis testing, you typically start with two hypotheses:

- **H0 (null hypothesis):** there is no difference in the primary metric between treatment and control within the defined population.
- **H1 (alternative hypothesis):** there is a difference in the direction or range being tested.

Example for a conversion rate:

~~~text
H0: p_B - p_A = 0
H1: p_B - p_A != 0
~~~

If the question concerns only whether treatment improves the metric, a one-sided test may be used when the test direction is fixed upfront with sound justification. Never switch to a one-sided test after seeing the data.

For guardrails, the question is usually whether treatment degrades a metric beyond an acceptable margin. A non-inferiority margin can be defined prior to the experiment. For example, treatment's p95 latency must not increase by more than 10% compared to control. Choose the corresponding statistical test and confidence interval; never conclude "safe" merely because a difference is not yet statistically significant.

## 3. Defining Target, Population, and Allocation Unit

### 3.1. Defining the Eligible Population

Before running the experiment, define who is included and who is excluded. Criteria may include:

- Users with a valid logged-in session.
- Regions or markets where the feature is supported.
- Compatible app versions or devices.
- Excluding test staff, bots, or internal traffic.
- Not currently enrolled in a conflicting experiment.
- Having the required input events to measure the primary metric.

The eligible population must be defined upfront. If treatment and control apply different filtering criteria, the comparison becomes biased.

### 3.2. Choosing the Randomization Unit

The randomization unit is the entity assigned to A or B. Picking the wrong unit can cause contamination or violate the analysis independence assumption.

| Unit | When appropriate | Risks to consider |
|---|---|---|
| User/account | Individual experiences needing consistency across sessions | One person having multiple accounts or switching devices |
| Tenant/organization | Users within the same org share data or workflows | Small number of tenants; uneven tenant sizes |
| Session | Behavioral tests within a single independent session | Same user may see both A and B in different sessions |
| Request | Stateless technical tests with no cross-request state | One user may receive both variants; cross-contaminated results |
| Cluster/region | Infrastructure or regional policy changes | Few clusters, regional and traffic differences |
| Time block | Switchback tests when users cannot be split concurrently | Seasonality and carryover effects across blocks |

For user experiences, user/account is usually suitable because the same person should see a stable variant throughout the experiment window. For B2B, tenant may be better when members share configurations, data, or behaviors.

Do not pick request as the unit merely because a gateway makes 50/50 splitting easy. If a user builds a cart in A and checks out in B, results can be contaminated. The allocation unit must match how the change affects state and behavior.

### 3.3. Assignment vs. Exposure

Two events must be distinguished:

- **Assignment:** the system allocates a unit to A or B.
- **Exposure:** the unit actually encounters the change.

For instance, a user is assigned to B upon login but never opens the search page. The user has been assigned, yet has not seen personalized results. Primary analysis generally follows the intention-to-treat (ITT) principle: analyze by initially assigned group even if some units never use the feature. Analyzing exposed users can provide helpful supplementary insight, but introduces selection bias because exposure behavior is non-random.

Record both assignment and exposure with timestamp, experiment ID, variant, and allocation unit. Do not place sensitive data in metric labels.

### 3.4. Allocation Must Be Stable and Random

An assignment system typically uses a stable hash of experiment ID and user/tenant key so a unit consistently receives the same variant during the experiment. Ensure:

- The same unit does not switch between A and B across sessions or linked devices.
- Allocation ratios are pre-configured, e.g., 50/50.
- No routing rule inadvertently favors one user group.
- Concurrent experiments do not introduce uncontrolled interactions.
- Assignment decisions are reproducible from metadata and algorithm versions.

With hash bucketing, changing the salt or key normalization mid-experiment can shift users between groups. Record the assignment logic version and salt ID in the experiment record, without exposing the hash secret publicly.

## 4. Choosing the Primary Metric

The primary metric is the main indicator used to evaluate the hypothesis. Each experiment should have one pre-defined primary metric with a definition reproducible from source data.

A good metric must:

1. Directly measure the outcome tied to the hypothesis.
2. Have a clear definition consistent across A and B.
3. Be reliably collectible within the experiment timeframe.
4. Have appropriate sensitivity for the change magnitude the team wants to detect.
5. Not be overly distorted by logging bugs or instrumentation changes.
6. Have a measurement window suited to the behavioral cycle.

### 4.1. Common Types of Primary Metrics

| Type | Example | When appropriate |
|---|---|---|
| Conversion rate | Users adding to cart / eligible users who viewed search page | Change aims to improve completion behavior |
| Revenue per user | Total eligible revenue / assigned users | Change affects business value |
| Task success rate | Successfully completed tasks / total started tasks | Operational flow or API changes |
| Time to complete | Time from task start to completion | Change aims to reduce interaction time |
| Retention | Users returning within defined window / eligible users | Change aims to improve long-term usage |
| Error-free session | Sessions without defined errors / eligible sessions | Experience stability changes |

Not every easy-to-measure metric is a good metric. For example, click count might rise because a confusing UI forces users to click more often. Choose a metric reflecting the true outcome rather than a superficial action.

### 4.2. Defining a Metric as a Data Contract

Each metric should specify:

| Attribute | Details to define |
|---|---|
| Name | Unique, understandable name |
| Goal | Which hypothesis it measures |
| Numerator | Events or units counted as success |
| Denominator | Set of eligible units |
| Analysis unit | User, tenant, session, request, or transaction |
| Measurement window | In-session, 24 hours, 7 days, or business cycle |
| Attribution | Which assignment/exposure the outcome is attributed to |
| Exclusions | Bots, test accounts, duplicate events, corrupted data |
| Source | Event, data table, log, or pipeline |
| Owner | Person accountable for the metric |
| Data guardrail | How missing or duplicate events are detected |

Example:

~~~text
Primary metric: Search-to-cart conversion
Numerator: Assigned users with at least one add_to_cart
           within 24 hours of their first eligible search
Denominator: Eligible users assigned to A or B
Unit: User
Window: 24 hours from first eligible search
Analysis: Intention-to-treat
~~~

Decide upfront how to handle users who have not yet completed the full 24-hour observation window at the end of the test. You can stop admitting new units and wait for the final cohort to finish its attribution window before analyzing. Never compare control users with a full 24 hours against treatment users assigned just minutes ago.

### 4.3. Rate Metrics and Average Metrics

For conversion rates, each user is typically counted once with a yes/no outcome. Do not treat individual click events as independent observations if multiple clicks come from the same user.

For revenue per user, distributions can be heavily skewed by a few large transactions. Choose an analysis method suited to the distribution and randomization unit—such as user/tenant-level bootstrapping or a pre-defined robust method. Never arbitrarily strip outliers after viewing results.

For latency, define the percentile and the request population included in the analysis. Candidate p95 must be calculated under the same request conditions and time window as control. Comparing two groups with different route mixes can yield misleading conclusions.

## 5. Choosing Guardrail Metrics to Protect the System and Users

Guardrail metrics measure negative side effects that can occur even when the primary metric improves. A change might boost conversion while increasing latency, payment failures, order cancellations, or database overload.

Guardrails are not decorative metrics. Every guardrail must map to a concrete risk and an explicit action.

### 5.1. Technical Guardrail Categories

| Risk category | Example guardrails | Action if threshold breached |
|---|---|---|
| Reliability | HTTP 5xx, gRPC errors, timeout rate | Pause or drain candidate traffic |
| Latency | p95/p99 latency | Halt expansion; inspect dependencies and saturation |
| Resources | CPU throttling, memory, OOM, file descriptors | Stop increasing load; check capacity |
| Database | Query latency, connection pool saturation, deadlocks | Reduce exposure and investigate queries |
| Queue | Consumer lag, retries, dead-letter rate | Hold rollout; inspect consumers and messages |
| Correctness | Duplicate transactions, invalid records, data loss | Abort immediately per incident policy |
| Security | Authorization failures, unusual access denials | Stop exposure and investigate permissions |
| Realtime | WebSocket abnormal closes, gRPC stream resets | Pause; check drain and timeouts |

### 5.2. Business Guardrail Categories

- Failed payment or reversed transaction rate.
- Order cancellation or refund rate.
- Complaint or support ticket rate.
- Missing or malformed data rate.
- Drop-off rate in critical flows.
- Rate of tasks missing SLA deadlines.

For example, a ranking change might raise add-to-cart while also increasing out-of-stock items added to carts. An increase in the primary metric is insufficient to declare a release successful if cart-validity guardrails are breached.

### 5.3. Hard Guardrails and Statistical Guardrails

Guardrails can be divided into two groups:

- **Hard operational guardrail:** operational safety limits, such as error rates exceeding SLO limits over a window, data loss, authorization failures, or widespread OOMs. Breaches can trigger an immediate abort.
- **Statistical guardrail:** comparing treatment and control to verify acceptable degradation limits, e.g., p95 latency does not increase by more than 10% or secondary conversion does not drop by more than 0.5 percentage points.

For "lower is better" metrics, specify the direction clearly: higher p95 latency is worse; higher error rate is worse. For "higher is better" metrics like task success rate, degradation means a drop.

### 5.4. Choosing Guardrail Margins Before the Experiment

Example policy:

~~~text
Primary:
  Search-to-cart conversion

Guardrails:
  p95 search latency: no more than 10% increase vs. control
  Search 5xx rate: must not exceed 0.5%
  Invalid add-to-cart rate: no more than 0.2 percentage point increase
  Database connection saturation: must not exceed operational limit
~~~

These numbers are illustrative. Production thresholds must come from SLOs, baselines, load profiles, and business risk. Never apply one universal threshold across all services.

Do not conclude a guardrail "passed" simply because its p-value is greater than 0.05. The data may simply lack enough power to detect degradation. To prove treatment is no worse than control beyond a margin, use a non-inferiority design and appropriate confidence intervals.

## 6. Distinguishing Guardrail, Primary, and Diagnostic Metrics

Three metric types serve three distinct purposes:

| Type | Role | Decision supported |
|---|---|---|
| Primary | Tests the main hypothesis | Does treatment deliver the target improvement? |
| Guardrail | Protects safety or non-inferiority limits | Are there unacceptable side effects? |
| Diagnostic | Explains mechanisms and finds root causes | Why did primary/guardrail metrics change? |

Example for a search feature:

- Primary: search-to-cart rate.
- Guardrails: search 5xx, p95 latency, invalid cart rate.
- Diagnostics: number of displayed items, top-3 click-through rate, zero-result queries, cache hit rate.

Diagnostic metrics help investigate causes but must not be promoted into primary metrics after seeing results. If an unexpected diagnostic metric stands out, treat it as a new hypothesis and validate it in a follow-up test or properly adjusted analysis.

## 7. Determining MDE, Sample Size, and Experiment Duration

### 7.1. Minimum Detectable Effect (MDE)

MDE is the smallest effect the experiment design can detect with the chosen probability. MDE is not a guaranteed real-world improvement.

MDE must balance:

- Business value of the change magnitude.
- Available traffic and eligible units.
- Variance of the metric.
- Statistical significance level (alpha).
- Statistical power (1 − beta).
- Acceptable experiment duration.

Setting MDE too small requires huge sample sizes and long runtimes. Setting it too large risks missing smaller improvements that still carry real value.

### 7.2. Alpha, Power, and Confidence Intervals

- **Alpha:** probability of accepting false-positive risk under the test design, commonly 0.05 for a single primary metric in basic examples.
- **Power:** probability of detecting an effect of size MDE if it truly exists; typically designed at 80% or 90%.
- **Beta:** probability of missing an effect of size MDE, equal to 1 − power.
- **Confidence interval:** range of values compatible with the data and analysis method at the chosen confidence level.

Statistical significance does not equal business significance. A tiny improvement can achieve a low p-value with a massive sample size yet not justify deployment cost. Conversely, a favorable point estimate with a wide confidence interval may lack sufficient evidence for broad rollout.

### 7.3. Sample Size Estimation Example for Conversion Rate

Suppose:

- Current control conversion is 10%.
- The team wants to detect an absolute lift from 10% to 11%.
- MDE is 1 percentage point.
- Two-sided alpha is 0.05.
- Power is 80%.
- 50/50 split, independent observations at user level, no clustering, and no multiple-testing adjustments.

Approximate formula for per-group sample size when comparing two proportions:

~~~text
n ≈ 2 × (z_(1-alpha/2) + z_(1-beta))^2
     × p_bar × (1 - p_bar) / delta^2

p_bar ≈ (p_A + p_B) / 2
delta = p_B - p_A
~~~

With p_A = 0.10, p_B = 0.11, p_bar = 0.105, delta = 0.01, approximate z values 1.96 and 0.84:

~~~text
n ≈ 2 × (1.96 + 0.84)^2 × 0.105 × 0.895 / 0.01^2
  ≈ 14,700 users per group
~~~

Approximately 14,700 eligible users per group—nearly 29,400 total—are needed under these simplified assumptions. This is a planning estimate, not a replacement for power calculation tools or statistician review. With tenant/cluster randomization, adjust for intracluster correlation and cluster count. With splits other than 50/50, total required sample size generally increases.

### 7.4. Duration Is Not Simply Sample Size Divided by Traffic

Experiment duration also depends on:

- Day-of-week cycles and seasonality.
- Time from exposure to outcome.
- Billing, return, or renewal cycles.
- Data ingestion and processing latency.
- Holidays, marketing campaigns, or special events.
- Time needed for cohorts to finish the attribution window.

If user behavior differs between weekdays and weekends, cover the appropriate full cycles. Do not end an experiment as soon as sample count is reached if cohorts are still completing attribution or only part of a cycle has been observed.

## 8. Avoiding Statistical Pitfalls and Data Bias

### 8.1. Sample Ratio Mismatch (SRM)

If configured at 50/50 but assignment data shows 60/40, investigate before reading results. This is Sample Ratio Mismatch (SRM).

Possible causes:

- Unstable assignment or changed hash keys.
- One group dropped disproportionately from logging pipelines.
- Exposure events logged for only one variant.
- Different eligibility conditions between A and B.
- Caching, retries, or client versions dropping events.
- One group erroring out before users reach the exposure logging step.

SRM is a warning signal about randomization or data quality. Do not simply adjust numbers to force equal group sizes. Identify the root cause, assess impact scope, and pause or restart the experiment if necessary.

### 8.2. Peeking and Arbitrary Stopping

Checking p-values repeatedly and stopping as soon as significance appears pushes the actual false-positive probability above the chosen alpha. This is peeking/optional stopping.

How to handle it:

- Pre-specify sample size and duration.
- Inspect official efficacy results only at scheduled milestones.
- For continuous safety monitoring, use separate hard operational guardrails.
- If sequential statistical decisions are required, use pre-designed sequential testing or alpha-spending methods.
- Do not use daily monitoring dashboards to declare winners prematurely.

Emergency stops triggered by data loss, security bugs, or SLO breaches are operational decisions, not statistical conclusions about the product hypothesis.

### 8.3. Multiple Comparisons and Metric Fishing

Testing many primary metrics, segments, and calculation variants while reporting only the best-looking number raises false-positive risk.

Mitigations:

- Pick one primary metric.
- Pre-register secondary and guardrail metrics.
- Pre-specify key segments.
- Apply multiple-testing corrections when testing multiple confirmatory hypotheses.
- Document all exploratory analyses and label them clearly as exploratory.

### 8.4. Contamination and Interference

A single user may see both A and B due to multiple devices, multiple accounts, or unstable routing. One tenant might share data with or influence another tenant. A treatment group might overload a shared database and degrade control too.

These are forms of cross-contamination or interference. Choose the right randomization unit, keep assignment stable, and monitor shared dependencies. Sometimes randomization must be done by tenant, region, or time block rather than user.

### 8.5. Novelty and Seasonality

Users may react strongly during the first few days due to novelty before returning to normal behavior. Traffic also fluctuates by day, hour, campaign, and event. Choose a measurement window long enough to distinguish true effects from novelty or seasonality.

Do not run treatment during a major promotional week while comparing against control from a normal week without proper experimental controls.

## 9. Combining A/B Testing with Canary and Progressive Delivery

Canary and A/B testing can share the same routing mechanism while answering two different questions.

| Aspect | Canary / progressive delivery | A/B testing |
|---|---|---|
| Goal | Reduce release risk and detect regressions | Estimate the causal impact of a change |
| Allocation | Can be by request, Pod, region, or cohort | Randomized by unit matching the hypothesis |
| Primary metrics | Errors, latency, saturation, health | Primary outcome and guardrails |
| Decision | Continue, pause, abort, rollback | Is there sufficient evidence of efficacy and safety? |
| Duration | Operational windows with sufficient signal samples | Sample size, power, and outcome windows |
| Conclusion | Is the release stable enough to expand? | Does the change improve outcomes in the study population? |

A combined workflow might look like:

1. Deploy candidate in staging and run smoke tests.
2. Run a small Canary to confirm no critical technical failures.
3. Once operational guardrails pass, randomize users/tenants into A/B.
4. Keep stable and treatment running long enough to collect primary outcomes.
5. Stop admitting new units and wait for the attribution window to finish.
6. Analyze primary metrics, guardrails, and data quality.
7. If both product and operational criteria pass, expand rollout.
8. If technical failures occur, roll back immediately per runbook; do not wait for statistical sample size.

Never use a 50/50 request-level split as a substitute for user-level randomization when outcomes are measured at the user level. One user seeing both versions breaks treatment consistency.

## 10. Example of Designing an A/B Test

### 10.1. Context

The catalog team wants to test a personalized ranking algorithm on the search results page. Current version is A; new version is B.

### 10.2. Hypothesis

> For eligible logged-in users, personalized ranking will increase search-to-cart conversion by at least 1 percentage point within 24 hours of the first eligible search, because results better match user preferences and recent behavior.

H0: conversion difference B − A equals 0.

H1: conversion difference B − A is non-zero under a two-sided test; release requires the estimated effect to meet the pre-defined practical improvement threshold with no guardrail breaches.

### 10.3. Design

| Component | Decision |
|---|---|
| Population | Logged-in users, supported markets, valid search event |
| Exclusion | Bots, test staff, internal accounts, users in conflicting tests |
| Randomization unit | Stable User ID |
| Allocation | 50% A, 50% B |
| Assignment persistence | Keep variant for user throughout experiment |
| Exposure | When search results page renders the assigned variant |
| Primary metric | Search-to-cart conversion within 24 hours |
| Guardrails | Search 5xx, p95 latency, invalid cart rate, database saturation |
| Diagnostics | Top-3 click-through, zero-result rate, cache hit |
| MDE | +1 percentage point absolute |
| Alpha / Power | 0.05 two-sided / 80% |
| Stopping rule | Target sample size reached, attribution window complete, and at least one full weekly cycle |
| Operational abort | Hard guardrail breach or data/security incident |

### 10.4. Illustrative Sample Data

Suppose after completing the measurement window and SRM check, the results are:

| Metric | A: Control | B: Treatment | Interpretation |
|---|---:|---:|---|
| Assigned users | 15,000 | 15,000 | Exact 50/50 allocation |
| Search-to-cart conversion | 10.0% | 11.1% | B is 1.1 percentage points higher |
| Search 5xx rate | 0.12% | 0.13% | Small difference, within operational limit |
| p95 search latency | 220 ms | 232 ms | ~5.5% increase, below hypothetical 10% margin |
| Invalid cart rate | 0.10% | 0.11% | Check confidence interval and guardrail margin |

These numbers merely illustrate reporting format, not results from a real system. You cannot declare a winner from a rate table alone. You must compute confidence intervals and verify the analysis method, sample size, traffic distribution, SRM, and pre-registered conditions.

If the primary metric achieves statistical and practical significance and guardrails are proven within acceptable margins, the team can recommend promotion. If confidence intervals remain too wide or guardrails lack sufficient data, stay paused and collect additional data per plan.

## 11. Pre-Defined Decision Rules

A release decision should rely on multiple conditions simultaneously:

~~~text
PROMOTE when:
  - Primary metric meets pre-registered criteria
  - Confidence interval and effect size meet requirements
  - Guardrails do not exceed degradation margins
  - No unexplained SRM or data errors
  - Sufficient sample size and complete attribution window
  - Operational health remains green

PAUSE when:
  - Sample size or attribution window is incomplete
  - Telemetry is missing or SRM is unexplained
  - Results are unclear and require investigation
  - Statistical guardrails lack sufficient precision

ABORT / ROLLBACK when:
  - Hard operational guardrail is breached
  - Security breach, data loss, or transaction corruption
  - Candidate causes severe errors or overload
  - Clear evidence of harmful impact
~~~

An improved primary metric does not automatically justify release. If latency exceeds SLOs or security error rates rise, stop based on guardrails. Conversely, lack of statistical significance does not prove the two versions are identical; the test may simply have been underpowered.

### 11.1. Statistical Significance vs. Practical Significance

Evaluate together:

- Effect size estimate: how much better is treatment?
- Confidence interval: how wide is the uncertainty range?
- MDE and worthwhile lift: is the benefit large enough to outweigh costs?
- Guardrails: are any side effects beyond margins?
- Data reliability: are assignment, exposure, and outcome records complete?

For example, a 0.1 percentage point conversion lift may be statistically significant at huge scale yet not cover operational costs. A 2 percentage point lift with a very wide confidence interval also lacks solid grounds for a confident decision.

## 12. Experiment Logging and Version Management

Every experiment should have a reproducible record:

| Field | Content |
|---|---|
| Experiment ID | Unique identifier |
| Owner | Accountable person |
| Hypothesis | Registered hypothesis |
| Control/Treatment | Differences between A and B |
| Artifact | Image digest or release ID |
| Feature flag | Key, variants, and configuration |
| Population | Eligibility/exclusion criteria |
| Randomization | Unit, algorithm, and allocation |
| Metrics | Primary, guardrail, diagnostic |
| MDE/sample size | Target effect size and planned sample size |
| Analysis plan | Statistical tests, confidence intervals, segments |
| Start/end criteria | Launch, stop, and promote conditions |
| Rollback | Procedure and owner |
| Data compatibility | APIs, schemas, sessions, events, and messages |

Record image digests to identify the exact artifact serving treatment. If code or configuration changes mid-flight, log a new version; never merge data from materially different treatments under the same Experiment ID if the change affects the hypothesis.

## 13. Practice: Writing an A/B Plan Before Splitting Traffic

### Objective

Design an A/B test for a personalized search ranking feature. Learners must write a hypothesis, define the primary metric, choose guardrails, select the randomization unit, and establish decision rules before implementation.

### Tasks

1. Describe the user problem or business objective the change aims to solve.
2. Write a hypothesis structured with audience, change, outcome, effect magnitude, rationale, and window.
3. Write H0 and H1, specifying a one-sided or two-sided test with rationale.
4. Define population, eligibility, and exclusions.
5. Choose the randomization unit: user, tenant, session, request, cluster, or time block; explain why.
6. Define the assignment event and exposure event; clarify how assigned-but-unexposed users are handled.
7. Choose one primary metric and specify numerator, denominator, unit, attribution window, and data source.
8. Select at least three guardrails: one for reliability, one for performance/resources, and one for business outcome or correctness.
9. Choose diagnostic metrics to help explain results.
10. Specify MDE, alpha, power, sample size, and expected duration.
11. Define promote, pause, abort, and rollback conditions.
12. Check API, database, session, and message compatibility while A and B coexist.
13. Write an analysis plan including pre-registered segments.
14. List the evidence to store in the Experiment ID/release record.

### Experiment Plan Template

| Item | Response |
|---|---|
| Experiment ID / Owner |  |
| Problem to solve |  |
| Hypothesis |  |
| H0 / H1 |  |
| Population / Eligibility |  |
| Exclusions |  |
| Randomization unit |  |
| Allocation |  |
| Assignment / Exposure event |  |
| Primary metric |  |
| Numerator / Denominator |  |
| Attribution window |  |
| Guardrail 1 |  |
| Guardrail 2 |  |
| Guardrail 3 |  |
| Diagnostic metrics |  |
| MDE / Alpha / Power |  |
| Sample size / Duration |  |
| Promote criteria |  |
| Pause criteria |  |
| Abort / Rollback criteria |  |
| Compatibility plan |  |
| Analysis plan |  |

### Analysis Questions

- Why must the primary metric be defined before inspecting results?
- If one user has multiple sessions and devices, which randomization unit is appropriate?
- If a user is assigned to B but never sees the feature, how should ITT handle them?
- Why might rising conversion still require rollback if p95 latency breaches thresholds?
- If observed A/B split is 60/40 despite a 50/50 configuration, what must happen before analysis?
- When should you randomize by tenant or cluster instead of user?
- Why should you not stop an experiment the first time p-value drops below 0.05?
- If a result is statistically significant but smaller than minimum business value, what should the decision be?

### Completion Criteria

- Hypothesis is testable and states impact direction clearly.
- One primary metric is defined with numerator, denominator, and measurement window.
- Guardrails tie to specific risks with thresholds and actions.
- Randomization unit and assignment/exposure events are defined.
- MDE, alpha, power, sample size, and duration have clear rationale.
- Plans exist to detect SRM, contamination, and missing data.
- Promote/pause/abort/rollback rules are defined.
- Data compatibility plan and release metadata logging are included.

## 14. Pre-Launch A/B Experiment Checklist

- [ ] Hypothesis describes audience, change, outcome, and expected mechanism.
- [ ] H0/H1 and test direction are pre-specified.
- [ ] Population, eligibility, and exclusions are clear.
- [ ] Randomization unit fits user behavior and shared state.
- [ ] Assignment remains stable throughout the experiment.
- [ ] Assignment events and exposure events are distinguished.
- [ ] Exactly one pre-registered primary metric is defined.
- [ ] Primary metric includes numerator, denominator, measurement window, and data source.
- [ ] Technical and business guardrails reflect key risks.
- [ ] Non-inferiority margins or abort thresholds are pre-defined.
- [ ] MDE, alpha, power, and sample size are calculated upfront.
- [ ] Duration covers behavioral cycles and the attribution window.
- [ ] Checks cover SRM, missing events, duplicate events, and contamination.
- [ ] Plans handle peeking and multiple comparisons.
- [ ] Stable and treatment are compatible across APIs, databases, sessions, and messages.
- [ ] Release ID, image digest, experiment ID, and owner are recorded.
- [ ] Runbooks exist for pause, abort, rollback, and recovery criteria.

## 15. Self-Assessment

Learners complete this lesson when they can turn a product change into a testable hypothesis, define a primary metric with a clear data contract, and pick guardrails protecting both users and systems. Learners must explain why choosing the right randomization unit matters, why assignment differs from exposure, and why promoting without sufficient sample size or verified guardrails is unwarranted.

**Mistakes to avoid:** changing the primary metric after seeing data; using request-level grouping for user-level outcomes without controlling contamination; claiming a non-significant metric proves two groups are equal; ignoring SRM; arbitrarily stopping during peeking; and assuming positive A/B metrics mean the artifact is operationally safe.

The end result is an A/B plan with a hypothesis, primary metric, guardrails, allocation unit, MDE, sample size, duration, and decision rules. That plan enables evaluating product impact reproducibly while maintaining safety boundaries when releasing new versions.
