# Evaluating Sample Size, Observation Duration, and Group Allocation Bias

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, A/B testing compares two variants of a behavior or experience by assigning eligible subjects to a control group and a treatment group. Results are trustworthy only when the team selects an appropriate sample size, observes long enough to cover business cycles, and allocates users fairly across groups.

An experiment can show variant B having a higher conversion rate than A simply because group B received more users with high purchase intent, ran during a peak day, or captured data more reliably. Conversely, an experiment can miss a genuine improvement because the sample size was too small or it ended before users completed their journeys. Therefore, measurement methodology must be designed before enabling the flag, and rules must not be adjusted based on observed interim results.

This lesson covers defining the primary metric, baseline, minimum detectable effect (MDE), statistical significance level, and statistical power; estimating per-group sample size; converting sample size into observation duration; identifying sample ratio mismatch (SRM) and allocation bias sources; and designing experiments compatible with feature flags, Canary, and progressive delivery.

## 1. Defining the Experiment Question and Unit

Before calculating sample size, clearly define the question the experiment aims to answer. For example, "Does the new checkout version increase the successful payment rate?" is far more concrete than "Is the new version better?".

An A/B plan must specify:

- **Hypothesis:** what change is expected to produce what result and why?
- **Variant A (control):** the current experience or behavior serving as the comparison baseline.
- **Variant B (treatment):** the new experience or behavior under evaluation.
- **Eligible population:** which users, tenants, sessions, or requests are permitted to participate.
- **Randomization unit:** the unit assigned to a group, typically user ID, account ID, tenant ID, or session ID.
- **Analysis unit:** the unit used to calculate metrics; it must match the randomization unit or use methods handling correlation.
- **Primary metric:** one main outcome answering the hypothesis, such as conversion rate or payment success rate.
- **Guardrails:** protective indicators such as error rate, latency, refund rate, or complaint rate.
- **Outcome conversion window:** attribution window giving a subject enough time to complete the action after exposure.

The allocation unit should reflect how users experience the product. If a person logs in across multiple devices, session-level allocation can expose the same person to both A and B. If employees in the same tenant share workflows or data, user-level allocation can create cross-group contamination; tenant-level allocation may be more appropriate.

## 2. Choosing the Metric and Baseline

### 2.1. Primary Metric and Guardrails

The primary metric must directly measure the outcome of the hypothesis. Do not pick an indicator that is easy to inflate without reflecting real value. For instance, a checkout page change might increase button clicks without increasing completed transactions.

| Goal | Possible primary metric | Guardrails to monitor |
|---|---|---|
| Improve checkout | Successful payment rate among eligible users | Payment error rate, latency, refunds, duplicate orders |
| Improve search | Useful result rate or meaningful click rate | Search latency, zero-result rate, search backend load |
| Increase feature usage | Rate of users completing target action | Crash rate, error rate, abandonment rate, complaints |
| Change onboarding flow | Onboarding completion rate within pre-defined window | Completion time, authentication errors, drop-off rate |

Define one primary metric before running. Choosing multiple primary metrics and reporting only the favorable one increases false-positive risk. Secondary metrics remain useful for explaining mechanisms and tracking broader impact, provided their roles are clearly documented.

### 2.2. Baseline

The baseline is the current level of the metric on a similar population under comparable conditions. For a binary conversion metric, the baseline can be the proportion of users completing the action:

$$
p_0=\frac{\text{Users completing the action}}{\text{Eligible users}}
$$

For example, if 1,000 out of 10,000 eligible users complete payment successfully, the baseline conversion rate is 10%.

The baseline should come from recent, high-quality data reflecting the seasonality, segment, platform, and operating conditions of the experiment. If the baseline fluctuates sharply by day or campaign, use longer historical windows or stratify by pre-defined groups.

Do not use an overall baseline when the experiment population differs substantially from overall traffic. For example, if an experiment targets only new mobile users, the baseline should approximate new mobile users rather than all desktop and mobile users combined.

## 3. MDE, Significance Level, and Statistical Power

### 3.1. Minimum Detectable Effect (MDE)

MDE is the smallest change the team wants the experiment to be capable of detecting. MDE must have practical product or business significance, not merely be a convenient number chosen to shrink sample size.

With a 10% baseline:

- An absolute MDE of 1 percentage point means detecting a change from 10% to 11%.
- A relative MDE of 10% means detecting a change from 10% to 11% (a 10% relative lift).
- An absolute MDE of 0.5 percentage points means detecting a change from 10% to 10.5%.

Always state explicitly whether MDE is an absolute or relative difference. Confusing the two expressions is especially misleading when the baseline is small.

Smaller MDEs require larger samples. Do not choose an overly large MDE solely to finish quickly if smaller improvements would still be meaningfully valuable.

### 3.2. Significance Level (alpha)

Alpha is the probability of accepting a false-positive risk by test design when the null hypothesis of no true difference holds. A common choice is 0.05 for a two-sided test, though adjustments may be needed when testing multiple metrics, variants, or segments.

An alpha of 0.05 does not mean a result has a 95% probability of being true. It is a property of the testing procedure under statistical assumptions, not a direct probability that the product hypothesis is true.

### 3.3. Statistical Power (1 - beta)

Power is the probability of detecting an effect of the chosen MDE size if that effect truly exists. Typical levels are 80% or 90%. Low power increases the risk of missing real improvements (false negatives).

Higher power requires larger samples. When choosing power, weigh the cost of missing a true improvement, traffic collection duration, and experiment operating cost.

### 3.4. One-Sided vs. Two-Sided Tests

Two-sided tests are usually appropriate when both increases and decreases matter: a new version can be either better or worse. One-sided tests are appropriate only when the opposite direction is genuinely irrelevant to the question and the rule was specified upfront. Never switch from two-sided to one-sided after seeing the results just to shrink the p-value.

## 4. Estimating Sample Size for Conversion Metrics

For two independent groups comparing proportions, a common approximate formula for per-group sample size is:

$$
n\approx\frac{\left[z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}+z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}\right]^2}{(p_B-p_A)^2}
$$

Where:

- `p_A` is the expected conversion rate of the control group.
- `p_B` is the expected conversion rate of the treatment group at the MDE level.
- `p̄ = (p_A + p_B) / 2`.
- `α` is the statistical significance level; `β` is the probability of missing the effect.
- `z` is the standard normal quantile corresponding to alpha and power.
- `n` is the number of analysis units needed in each group.

This formula assumes two independent groups, roughly balanced allocation, and consistent observation of a binary metric. It is a planning estimate; in actual execution, use statistical tools suited to the design, test method, and adjustments for non-independent data or attrition.

### 4.1. Sample Size Calculation Example

Suppose checkout currently has a 10% baseline. The team wants to detect a 1 percentage point absolute increase, from 10% to 11%, with:

- Two-sided alpha: 0.05.
- Power: 80%.
- Allocation: 50% control, 50% treatment.

Approximate values: `z(1 - alpha/2) = 1.96` and `z(1 - beta) = 0.84`. Substituting into the formula yields roughly 14,700 eligible users per group.

| Component | Example value |
|---|---:|
| Control baseline | 10% |
| Treatment rate at MDE | 11% |
| Absolute MDE | 1 percentage point |
| Two-sided alpha | 0.05 |
| Power | 80% |
| Approximate sample size per group | 14,700 |
| Total sample size | 29,400 |

If 10% of subjects are expected to be excluded due to missing data or analysis ineligibility, increase enrollment accordingly. A simple adjustment is `14,700 / 0.90 ≈ 16,334` subjects per group. However, never exclude subjects post-assignment selectively based on outcomes; exclusion criteria must be pre-defined and reported transparently.

### 4.2. Continuous Metrics

For continuous metrics like average order value or processing time, an approximate formula for two groups with equal variance can be used:

$$
n\approx\frac{2\sigma^2(z_{1-\alpha/2}+z_{1-\beta})^2}{\delta^2}
$$

Where `σ` is the metric's standard deviation and `δ` is the minimum difference to detect. Metrics with heavily skewed distributions, extreme outliers, or many zeros may require alternative methods, data transformations, or bootstrapping. Do not apply continuous-metric formulas when their assumptions fail.

### 4.3. Unbalanced Allocation

A 50/50 split generally maximizes statistical efficiency when both groups have similar costs and variances. A 90/10 split reduces user exposure to a new variant—fitting Canary or higher-risk tests—but achieving the same power typically requires a larger total sample and longer duration.

If treatment receives share `r`, calculate sample size using the actual allocation ratio rather than using a 50/50 estimate and assuming power remains sufficient. For tenant- or cluster-based tests, also adjust for correlation among units within the same cluster.

## 5. Sample Size Must Match Allocation Unit and Correlation

If allocating by user while each user generates multiple sessions or requests, observations within the same user are usually not independent. Counting each request as an independent sample makes the sample size look artificially larger and underestimates standard error.

Common cases:

- **User-level allocation:** metrics should be aggregated by user or modeled to handle repeated observations per user.
- **Account/tenant-level allocation:** tenant count is the approximate independent unit count; thousands of users across a handful of tenants do not equal thousands of tenants.
- **Cluster-level allocation** such as stores, regions, or employee teams: intracluster correlation must be accounted for.
- **Session-level allocation:** the same user can land in both groups across different sessions; this can cause contamination if behavior carries across sessions.

For cluster designs, a common design effect used to adjust sample size is:

$$
DE=1+(m-1)\rho
$$

Where `m` is average cluster size and `ρ` is the intraclass correlation coefficient. Required sample size can be multiplied by `DE` to reflect reduced information from correlated observations within clusters. This is a simplified formula; uneven cluster sizes or complex designs require specialized calculation methods.

## 6. Calculating Observation Duration from Real Traffic

Sample size tells you how many units are needed; observation duration depends on how quickly eligible units accumulate in each group.

$$
T_{sample}=\frac{n_{per\ group}}{U_{per\ group\ per\ day}}
$$

Where `U` is the number of eligible units assigned to one group per day. Minimum test duration must satisfy both sample-size requirements and business-cycle coverage:

$$
T_{test}\geq\max(T_{sample},T_{business\ cycle})
$$

For example, 14,700 users are needed per group; the system gets 10,000 eligible users per day split 50/50, yielding about 5,000 users per group per day. Time to reach sample size is `14,700 / 5,000 ≈ 2.94 days`. However, if behavior varies by day of week, the team should run at least a full seven-day cycle, provided no guardrails are violated.

| Factor | Consideration |
|---|---|
| Eligible traffic | Use eligible users/tenants/sessions, not total system requests |
| Allocation ratio | Compute sample count separately per group using the actual split |
| Day of week | Cover both weekdays and weekends if behavior differs |
| Paydays, campaigns, seasonality | Avoid ending before periods with substantial behavioral impact |
| Attribution window | Wait long enough for actions to occur after user assignment |
| Data latency | Wait for analytics pipelines to catch up before concluding |
| Novelty | Monitor novelty effects when users first encounter new UI or behavior |

Do not extend an experiment just to wait for a favorable result, and do not stop early just because an interim dashboard shows a difference. Duration and ending criteria must be pre-defined.

## 7. Group Allocation Bias

Allocation bias occurs when control and treatment systematically differ prior to treatment impact, or when the assignment mechanism gives certain subjects different probabilities of entering a group than designed. Observed differences can then stem from group composition rather than the feature.

### 7.1. Improper or Unstable Randomization

Common bugs:

- Calling `random()` on every request, causing the same user to alternate between A and B.
- Using timestamp, IP, or request order as an unstable allocation key.
- Assigning groups after observing an outcome behavior, such as assigning only users who completed step one.
- Only some servers/regions having different flag configurations.
- Skewed hash key distributions or uneven bucketing.

Use reproducible randomization keyed by experiment ID and stable subject ID. For instance, hash `experiment_id + user_id` into buckets 0–9,999 and map buckets to control or treatment at the configured ratio. Keep assignment stable throughout the experiment and log experiment ID, variant, timestamp, and allocation unit.

### 7.2. Sample Ratio Mismatch (SRM)

SRM occurs when observed sample ratios differ significantly from the expected allocation ratio. For example, a 50/50 design records 56% control and 44% treatment. This is a warning sign of bugs in randomization, logging, eligibility, or exposure; do not ignore it and proceed to interpret lift as usual.

With two groups, a preliminary check can use a chi-square test:

$$
\chi^2=\sum_i\frac{(O_i-E_i)^2}{E_i}
$$

Where `O_i` is the observed count and `E_i` is the expected count from the allocation ratio. For multiple groups, degrees of freedom is typically the number of groups minus one. Use an appropriate test and pre-defined alert threshold rather than eyeballing percentages.

For example, a 50/50 design with 100,000 eligible users expects 50,000 per group. If 52,000 control and 48,000 treatment are observed:

$$
\chi^2=\frac{(52,000-50,000)^2}{50,000}+\frac{(48,000-50,000)^2}{50,000}=160
$$

This value indicates a very large deviation from the expected split in a one-degree-of-freedom chi-square test. The team must investigate before analyzing feature efficacy.

### 7.3. Assignment vs. Exposure

Assignment is when a unit is allocated to a variant. Exposure is when the unit actually sees or uses the behavior under test. These two events are distinct.

If exposure is recorded only when a user interacts with a feature, and the treatment UI makes interaction easier, analyzing only exposed users introduces selection bias. To evaluate impact under the initial allocation design, primary analysis generally uses **intention-to-treat (ITT)**: keeping subjects in their assigned groups regardless of whether they used the feature. Exposure-based analysis can be reported as secondary context, with its causal limitations explicitly noted.

Log assignment as soon as an eligible subject is allocated; log exposure separately when the display or usage condition actually occurs. Never record assignment only after a successful action.

## 8. Common Sources of Bias and Mitigations

| Bias source | Example | Mitigation |
|---|---|---|
| Platform differences | Treatment has more mobile users; control has more desktop users | Randomize across the full population or stratify by pre-defined platform |
| Geographic/time differences | One group gets more traffic from high-conversion regions | Randomize within strata and compare across identical time windows |
| Bots/internal traffic | One group contains more automation or internal staff | Define exclusion criteria pre-randomization and apply uniformly |
| Multi-device users | One person sees both A and B | Use stable account/user IDs or clear identity resolution rules |
| Shared tenants | Users in the same tenant communicate or share data | Randomize by tenant/cluster if interference exists |
| Asymmetric exposure logging | One variant logs complete events while the other drops events | Test symmetric instrumentation and compare assignment vs. exposure |
| Post-allocation eligibility | Counting only users who completed a step affected by treatment | Evaluate eligibility before assignment; run ITT analysis |
| Mid-test split changes | Changing 50/50 to 90/10 and pooling data without separating phases | Record allocation versions and analyze per pre-defined design |
| Cross-experiment contamination | Same user enters two mutually interfering experiments | Use mutual exclusion or intentional factorial design |

Stratification helps balance key characteristics like platform or region. However, avoid creating too many tiny strata where cells hold too few samples. Stratify only on pre-defined variables with clear justification.

## 9. Controlling Peeking, Multiple Testing, and Stopping Rules

### 9.1. Peeking — Checking Continuously and Stopping When Favorable

If a team checks p-values hourly and stops as soon as p < 0.05, the overall false-positive probability can exceed the chosen alpha. Standard hypothesis tests assume the analysis plan and end time are fixed upfront.

Safe practices:

- Pre-specify sample size or end time.
- Monitor operational guardrails continuously to protect users, without using standard p-values to arbitrarily declare early winners.
- If sequential decisions are needed, use pre-designed sequential testing or alpha-spending methods.
- Do not change primary metrics, MDE, or analysis cohorts after viewing results without labeling it exploratory analysis.

### 9.2. Multiple Testing

Testing multiple variants, metrics, or segments increases the chance of finding a seemingly significant result purely by chance. Adjustments such as Bonferroni for simple confirmatory tests, or methods suited to the experiment structure, can be applied. Distinguish pre-registered confirmatory analysis from exploratory analysis used to generate new hypotheses.

### 9.3. Safety Stopping Rules

Do not wait for full sample size if a severe incident occurs. Stop or disable a variant upon corrupted data, data leaks, erroneous transactions, error rates breaching hard guardrails, or latency violating SLOs. This is an operational protection decision, not a statistical conclusion refuting the hypothesis.

## 10. Group Allocation in Feature Flags and Progressive Delivery

Feature flags can allocate users into A/B groups. For valid results:

- Use stable assignment keyed by the appropriate user/account/tenant.
- Keep the same variant per unit throughout the experiment.
- Log assignment and exposure events separately.
- Ensure control and treatment traverse identical infrastructure, instrumentation, and eligibility conditions.
- Prevent traffic routing from inadvertently altering group composition by region or backend.
- Separate A/B goals from operational Canary goals.

Canary typically answers "Is the new version technically safe under real traffic?"; A/B answers "Which variant produces better product outcomes for the allocated population?". Canary can use small traffic shares to control risk; A/B requires proper randomization and enough sample size for causal inference. A single rollout can combine both, provided operational and product metrics remain separate.

In this module, Recreate, Rolling Update, Blue-Green, and Canary describe how versions are replaced or traffic shifted; A/B testing describes how subjects are allocated to measure variant impact. An A/B test can run on top of Rolling Update or Blue-Green as long as assignments remain stable across backend changes. Never use Canary Pod counts as an A/B allocation unit, since instance counts do not ensure random, balanced user groups.

## 11. Practice Example: A/B Test for a New Checkout Page

Suppose a team wants to test whether a new checkout UI increases successful payment rates.

**Design:**

- Population: new users eligible for checkout on web and mobile.
- Allocation unit: account ID so a user logged in across devices sees the same variant.
- Control A: current checkout.
- Treatment B: new checkout.
- Primary metric: proportion of eligible accounts with at least one successful payment within a 24-hour attribution window.
- Guardrails: payment error rate, p95 latency, refund rate, and duplicate order rate.
- Split: 50/50.

**Sample size:** 10% baseline, MDE increase to 11%, two-sided alpha 0.05, and 80% power. Estimated requirement is roughly 14,700 accounts per group.

**Duration:** 10,000 eligible accounts per day, about 5,000 per group. Nearly three days are needed to reach sample size; the team chooses at least seven days to cover both weekdays and weekends, then waits for the 24-hour attribution window plus pipeline latency before locking results.

**Allocation checks:** after allocation, with 100,000 total accounts the team expects nearly 50,000 control and 50,000 treatment accounts. Dashboards monitor SRM, assignment ratios by platform/region, exposure rates, missing events, and unique user counts.

**Analysis:** keep all accounts in their originally assigned groups (ITT), compare conversion rates and confidence intervals, and verify guardrails. If SRM appears, halt result interpretation and investigate assignment/logging first. If a severe guardrail is breached, disable treatment even before reaching target sample size.

## 12. Pre-Launch A/B Checklist

### Statistical Design

- [ ] Hypothesis, control, treatment, and primary metric are defined.
- [ ] Baseline comes from a comparable population and reliable data.
- [ ] MDE is explicitly specified in absolute percentage points or relative percentage.
- [ ] Alpha, power, and test type are chosen upfront.
- [ ] Sample size is calculated per group using the actual split.
- [ ] Adjusted for clusters, repeated measures, or unbalanced allocation when necessary.

### Duration and Data

- [ ] Daily eligible traffic is estimated per group.
- [ ] Run duration covers relevant weekly/seasonal cycles.
- [ ] Attribution window and pipeline latency are accounted for.
- [ ] Assignment and exposure are logged separately.
- [ ] Metrics use identical definitions and windows for both groups.

### Allocation and Operations

- [ ] Randomization key is stable and matches the experience unit.
- [ ] SRM checks and split-skew alerts are configured.
- [ ] Eligibility, bot/internal traffic, and exclusion criteria are pre-defined.
- [ ] Balance checks cover platform, region, and key segments.
- [ ] Split, metrics, and stopping rules are not altered based on interim results.
- [ ] Guardrails and a kill switch exist to stop harmful treatments.
- [ ] Experiment owner, analysis plan, and decision-recording process are in place.

A reliable A/B test requires enough samples to detect a meaningful improvement, enough duration to cover real behavior, and an allocation mechanism that introduces no systematic differences between groups. If sample ratio mismatch or unreliable instrumentation appears, fix the issue before interpreting lift; attractive numbers from a flawed allocation are not valid evidence for release decisions.
