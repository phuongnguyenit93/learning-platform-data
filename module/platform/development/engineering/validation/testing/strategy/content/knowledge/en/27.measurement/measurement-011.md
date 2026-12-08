# Presenting Uncertainty, Gaps, and Inference Limits

## Lesson Objectives

Testing metrics are frequently used to evaluate quality, compare builds, make release decisions, and identify where to invest in improvements. However, a number does not by itself explain how data was collected, what remains untested, or how certain a conclusion is. A report stating “99% pass rate” may feel reassuring, yet its meaning shifts drastically if only ten tests exist, many tests were skipped, results depend on environment state, or critical risks went unmeasured.

Within `VALIDATION_TESTING_STRATEGY`, presenting measurement results requires clarifying **uncertainty, gaps, and inference limits**. Uncertainty indicates how much results can fluctuate or skew. Gaps identify which subjects, behaviors, data, or conditions went unobserved. Inference limits define what can and cannot be concluded from current evidence. Together, these three elements help readers gauge true confidence levels and make decisions proportional to risk.

After this lesson, learners will be able to:

- Distinguish measurements, estimates, inferences, and decisions.
- Identify random error, systematic bias, sampling error, and tooling limitations.
- Present variance, sample sizes, confidence intervals, and measurement assumptions.
- Identify gaps across coverage, data, environments, platforms, and user segments.
- Distinguish zero data, missing data, unmeasured items, and non-applicable items.
- Avoid over-inferring from rates, trends, correlations, or single runs.
- Document limits on comparisons and extrapolations to production.
- Write balanced measurement reports covering results, reliability, unknowns, and follow-up actions.

## 1. Why present what is uncertain?

Measurement underpins decision-making, yet measurements always carry conditions and limits. A passing test suite does not mean every behavior is right; a strong performance run does not prove the system handles load at all times; finding zero defects in a test sample does not prove zero bugs exist.

Presenting only favorable results leads readers to assume broader protection than reality warrants. Examples:

- 100% pass rate yet 20% of tests were skipped.
- Zero severe defects in a short test cycle, yet checkout was never tested with concurrent transactions.
- P95 latency dropped 15%, yet the new build ran on a faster CPU runner with warmed caches.
- Zero security flaws in automated scan scope, yet no manual authorization checks or threat-based testing occurred.
- Error rates dropped post-deploy, yet traffic volume and user mix changed too.

A responsible report states which conclusions the data supports, which are mere hypotheses, and what remains untested. Stating limits does not diminish results; it prevents decisions built on false certainty.

## 2. Distinguish measurement, estimate, inference, and decision

These layers are connected yet not synonymous:

| Layer | Meaning | Example |
|---|---|---|
| Measurement | Value recorded under a specific rule and tool. | 1,240 requests sent during one run. |
| Descriptive statistic | Summary of observed data. | P95 latency of that run was 420 ms. |
| Estimate | Value representing a broader population or process. | Estimated request error rate under chosen load conditions. |
| Inference | Conclusion about populations, causes, or unobserved behavior. | The build likely achieves lower error rates under similar conditions. |
| Decision | Action chosen based on evidence, risk, and acceptance thresholds. | Authorize controlled rollout with added monitoring. |

A measurement can be recorded accurately yet fail to represent the target of inference. For instance, a tool accurately logs 1,240 requests, yet the synthetic workload fails to reflect real user behavior. Tool precision does not guarantee conclusion validity.

### 2.1. Describe observations before inferring

Present in sequence:

1. Collection conditions and scope.
2. Actual recorded data.
3. Summary or analysis method.
4. Conclusions supported by the data.
5. Assumptions and limitations.
6. Decisions or next verification steps.

Example:

- Observation: Across three runs with 500 virtual users, P95 latencies were 410, 438, and 421 ms.
- Description: Values ranged from 410–438 ms; median across the three runs was 421 ms.
- Scoped conclusion: Results under the tested configuration and workload stayed below the 500 ms threshold.
- Limitations: Spike loads, multi-region deployment, and production-scale data were not tested.
- Action: Run a peak-load test and check autoscaling config before concluding on production capacity.

Do not write “the system always responds under 500 ms” from a handful of conditional runs.

## 3. Sources of uncertainty in testing measurement

Uncertainty can stem from sampling, the system itself, tooling, environments, and metric definitions. Identify which sources likely affect conclusions.

### 3.1. Random variation

Random variation is natural fluctuation across observations even when conditions stay relatively similar. Examples:

- Response times shift with CPU scheduling.
- Requests encounter varying network latency.
- Background jobs trigger at varying times.
- Randomized tests generate differing inputs.
- Concurrent load shifts slightly between runs.

Remedies typically include repeated runs, describing distributions rather than single values, and controlling controllable conditions. Never discard unfavorable results merely because they worsen averages.

### 3.2. Systematic bias

Systematic bias skews measurements structurally in one direction. Examples:

- Machine clocks drift or differ in time zones.
- Measurement tools drop failed requests.
- Test data contains only easy happy-path cases.
- An endpoint is measured with warm caches while production runs cold.
- Counters record successful tests while omitting timeouts.
- Runner hardware is consistently faster than target environments.

Repeating runs does not eliminate systematic bias. Audit tooling, metric definitions, sampling design, and execution conditions.

### 3.3. Sampling error

When observing only a subset of a population, the sample may be unrepresentative. For instance, testing a few large tenants misses small-tenant behavior; testing one browser group misses all supported devices.

State:

- What target population you aim to represent.
- How the sample was chosen.
- Sample size and observation units.
- Which groups were included or excluded.
- Where the sample might skew.

Even a large sample can be biased if selected improperly. Increasing observation counts does not fix selection bias.

### 3.4. Tooling and definition error

Tools have resolution limits, tolerances, sampling rules, or collection gaps. Metrics may also be defined differently across systems.

For instance, one dashboard computes pass rate over executed tests; another computes it over all tests including skipped ones. The two rates cannot be compared directly with differing denominators.

Document tool versions, configurations, units, rounding rules, filters, and formulas. For multi-source metrics, define the authoritative source and handling for duplicates or missing records.

### 3.5. Model and assumption uncertainty

Some outputs rely on models or assumptions, such as forecasting throughput when scaling instances, load modeling, or estimating defect escape rates.

Assumptions can fail when:

- System operating regimes shift under heavy load.
- Bottlenecks migrate from CPU to database or network.
- Requests are not independent.
- Data distributions are skewed.
- User behavior evolves over time.
- Autoscaling exhibits lag or hard caps.

Record models, assumptions, and the range where models were validated. Never present forecasts as measured actuals.

### 3.6. Environmental and operational uncertainty

Measurements can be affected by:

- Runtime, database, broker, or library versions.
- Runner resources and container specs.
- Caches, background data, and scheduled jobs.
- Networks, DNS, TLS, and external dependencies.
- Feature flags, tenant plans, and access permissions.
- Pre-run system state.
- Time of day or shared-system load.

When conditions fluctuate, reports must distinguish product-driven changes from environment-driven shifts. If causes cannot be isolated, limit conclusions to describing correlations.

## 4. Design measurements before collecting data

Report reliability begins with measurement design. If questions, units, and denominators are unclear, post-hoc analysis cannot easily fix them.

### 4.1. Define measurement questions

Questions should be specific, verifiable, and tied to decisions. Examples:

- Is search API P95 latency under 500 ms at 300 requests/second?
- How did unstable regression test rates change after fixing fixtures?
- How many high-risk requirements have at least one verifying test?
- Does failed transaction rate under a specific workload exceed threshold?

Avoid vague questions like “is the system good?” or “did quality improve?” without defining quality and measurement methods.

### 4.2. Define observation units and denominators

Every rate needs an explicit numerator and denominator. Examples:

- Pass rate = passed tests / tests with valid conclusive outcomes.
- Flaky rate = tests confirmed unstable / tests observed in the period.
- Defect density = defects per defined unit of size or scope.
- Requirement coverage = requirements verified against criteria / total in-scope requirements.

Specify how skipped, blocked, inconclusive, rerun, and canceled tests are handled. Do not shift denominators across periods without announcing it.

### 4.3. Define population and scope

State clearly:

- Which product, service, or component.
- Which version or timeframe.
- Which user types, tenants, or datasets.
- Which platforms, browsers, and devices.
- Which environment and topology.
- Which test suites or risk groups.
- Exclusion rules and rationale.

The clearer the measurement scope, the easier readers can judge whether conclusions apply to their decisions.

### 4.4. Set thresholds and rules before viewing results

Where possible, set pass/fail thresholds, alert levels, and analysis rules prior to collection. This lowers the risk of choosing thresholds after seeing data to make results look good.

Thresholds should trace to requirements, SLAs/SLOs, risk appetite, or approved decisions. If thresholds change, log timestamps and reasons to avoid miscomparing periods.

## 5. Present dispersion and distributions, not a single number

Averages can hide very slow cases or errors clustered in a small segment. Choose statistics matching the distribution and question.

### 5.1. Mean, median, and percentiles

- **Mean:** sum of values divided by observation count; sensitive to extreme outliers.
- **Median:** middle sorted value; less affected by a few large outliers.
- **Percentile:** threshold at or below which a percentage of observations fall. P95 is the value exceeded by roughly 5% of measured samples.

For latency, typically report median and P90/P95/P99 alongside request counts and error rates. P99 swings sharply on small samples; state observation counts and avoid overconfident claims.

### 5.2. Range and dispersion

You can present:

- Min/max.
- Interquartile range (IQR).
- Standard deviation where appropriate.
- Histograms or box plots.
- Per-run individual results.

Avoid reporting only min, which usually reflects best-case runs. Max also needs context, as it could be a lone outlier or a sign of tail latency.

### 5.3. Compare individual runs

For example, a performance test with three runs:

| Run | P95 latency | Error rate |
|---|---:|---:|
| 1 | 410 ms | 0.20% |
| 2 | 438 ms | 0.25% |
| 3 | 421 ms | 0.22% |

You can state observed P95 ranged from 410–438 ms and error rate ranged from 0.20–0.25% across three runs. That is insufficient to claim the system always achieves those figures under all conditions. Check workload, request counts, cache state, and environment stability.

### 5.4. Do not merge distinct groups

If latency differs markedly by endpoint, tenant, region, or request type, report groups separately when meaningful. Pooled averages can hide severe degradation in one group.

However, do not slice groups arbitrarily after seeing bad numbers. State segmentation criteria and rationale; if an analysis was exploratory post-hoc, label it as a finding needing verification.

## 6. Sample size and confidence intervals

Inferring from samples to populations requires examining observation counts and sampling methods. A rate from 10 runs carries higher uncertainty than one from thousands of independent runs, yet large size alone does not guarantee representativeness.

### 6.1. Proportions and standard error

For a sample proportion \(\hat p\) computed from \(n\) binary observations, approximate standard error under independent sampling is:

\[
SE(\hat p) \approx \sqrt{\frac{\hat p(1-\hat p)}{n}}
\]

Where \(\hat p\) is the observed proportion. This formula is an approximation and may fail when samples are small, proportions approach 0 or 1, or observations are dependent.

For small rates or small samples, use appropriate confidence interval methods like Wilson or exact binomial rather than mechanically relying on normal approximations.

### 6.2. What is a confidence interval?

A confidence interval describes an estimate's uncertainty under chosen statistical methods and assumptions. For instance, a 95% confidence interval in frequentist interpretation means that if sampling and interval calculation were repeated many times under identical conditions, roughly 95% of resulting intervals would cover the true parameter.

Do not interpret a 95% confidence interval as “a 95% probability the true parameter lies inside this interval” in classical frequentist terms once computed. Exact interpretation depends on the statistical framework and model used.

### 6.3. Error rate example

Suppose 2,000 requests in a test produce 10 failed requests. Observed error rate is 0.5%. Reports should state:

- Request count: 2,000.
- Failed requests: 10.
- Observed error rate: 0.5%.
- Workload selection and run duration.
- Confidence interval if estimating rates under similar conditions.
- Limitations such as non-independent requests, endpoint mix, or shared environments.

Do not conclude production error rate is 0.5% solely from this test if workload and conditions are unrepresentative.

### 6.4. When zero errors are observed

Zero errors in a sample does not mean risk is zero. For \(n\) independent Bernoulli trials with zero observed failures, the rough “3/n” rule is often used as an approximate 95% upper bound on failure probability under appropriate assumptions. For example, zero failures across 1,000 trials does not prove zero failure probability; the approximate upper bound under this rule is 0.3%.

This rule cannot be applied mechanically to dependent requests, unrepresentative data, non-independent tests, or multi-regime systems. Document assumptions and apply methods suited to test design.

### 6.5. Sample size does not replace sound design

Increasing \(n\) shrinks certain sampling uncertainties, yet it cannot fix:

- Samples containing only easy users or data.
- Broken measurement tools or dropped results.
- Unrepresentative environment conditions.
- Dependent runs.
- Metrics failing to measure the intended concept.

A small, purposefully chosen sample helps exploratory checks; a massive yet biased sample still drives wrong conclusions.

## 7. Present coverage gaps

Coverage is often expressed as a percentage, yet denominators and meanings must be clarified. Many coverage types exist:

- Requirement coverage.
- Risk coverage.
- Code coverage.
- Test execution coverage.
- API/contract coverage.
- Platform/browser coverage.
- Tenant, role, and permission coverage.
- Data state and boundary coverage.
- Performance workload coverage.

Never use one coverage metric to stand for all of them.

### 7.1. Distinguish checked from covered

A requirement linked to a test does not mean the test ran or can catch bugs. Distinguish:

1. Test designed.
2. Test executed.
3. Test yielded valid result.
4. Assertions actually verify behavior.
5. Evidence shows risk is controlled at required levels.

A dashboard counting requirement-test links may report 100% coverage even while many tests are skipped or check only trivial statuses.

### 7.2. Document specific gaps

A coverage report should explicitly state:

- Checked: API reading orders across two tenants with Admin and Viewer roles.
- Unchecked: large-data tenants, multi-tenant users, asynchronous exports.
- Not applicable: offline flows because the product does not support offline mode.
- Blocked: SSO checks on staging because the test identity provider was unavailable.

This format is far more useful than a bare 85% summary without explaining the remaining 15%.

### 7.3. Classify gaps

| Status | Meaning | How to report |
|---|---|---|
| Tested and passed | Checked and passed. | Record test, build, environment, and result. |
| Tested and failed | Checked and failed. | Link defect and evidence. |
| Not tested | Not yet executed. | State reason, risk, and plan. |
| Blocked | Cannot run due to dependencies or environment. | Record blocker, owner, and resume criteria. |
| Skipped | Bypassed by config or decision. | State reason, approver, and coverage impact. |
| Inconclusive | Ran yet insufficient to conclude. | Explain issue and recollection plan. |
| Not applicable | Out of scope or inapplicable by design. | State exclusion rationale. |

Never collapse Not tested, Blocked, and Not applicable into one “N/A” status. Each carries distinct meaning and risk.

## 8. Data gaps and bias

Incomplete data skews reports. Before analyzing, understand what data is missing and why.

### 8.1. Distinguish data states

- **Zero:** measured value is genuinely 0.
- **Missing:** no data was recorded.
- **Not measured:** metric was never collected.
- **Not applicable:** concept does not apply to the subject.
- **Filtered out:** data excluded by analysis rules.
- **Unknown:** status undetermined.

For instance, an error rate of 0 differs from missing error rate due to dropped telemetry agents. Replacing missing with 0 makes systems appear healthier than reality.

### 8.2. Common forms of bias

**Selection bias:** picking easy or favorable cases, making samples unrepresentative.

**Survivorship bias:** analyzing only surviving tests or requests after failing cases dropped out of the dataset.

**Measurement bias:** tools or procedures systematically skew results.

**Reporting bias:** publishing only favorable metrics or cherry-picked time windows.

**Confirmation bias:** emphasizing evidence backing initial hypotheses while ignoring contradictory findings.

**Missing data bias:** missingness correlates with outcomes—e.g., slow requests time out before telemetry flushes.

### 8.3. Audit missing data

Reports should disclose:

- Missing record rates by field.
- Groups or periods with missing data.
- Known and unknown causes.
- How missingness is handled in analysis.
- How conclusions might shift if missing data differs from assumptions.

Never delete unfavorable records merely because they are incomplete. If excluding data, state criteria and excluded counts.

## 9. Limits when comparing builds or periods

Before/after comparisons can help, yet they are reliable only when conditions match or differences are analyzed.

### 9.1. Confounding factors

- Differing runners or hardware resources.
- Differing datasets and request distributions.
- Differing test counts or suite versions.
- Differing cache, timeout, or retry configs.
- Differing environments, regions, and instance counts.
- Differing feature flags or tenant plans.
- Differing run times and background load.
- Differing measurement tools or metric formulas.

If P95 latency drops from 500 ms to 430 ms while the new build ran on faster hardware, you cannot conclude code changes sped up the system.

### 9.2. Standardize comparison conditions

Where possible:

- Match workloads and datasets.
- Match runner types and resource caps.
- Pin configurations and dependency versions.
- Follow identical warm-up procedures.
- Repeat runs enough to observe variance.
- Document changes that cannot be held constant.
- Compare identical percentiles, units, and denominators.

If standardization is impossible, report differences and avoid interpreting gaps as causal impacts of the build.

### 9.3. Compare changing rates

When reporting rates, include absolute counts. For instance, an error rate dropping from 2% to 1% sounds like halving errors, yet you must know whether the denominator is 100 requests or 1 million requests. Also, shifting request mix can move aggregate rates even when individual groups did not improve.

Break down by endpoint, tenant, or transaction type to catch composition shifts. If group mixes differ between periods, normalize or compare groups separately.

## 10. Limits on causal inference

Correlation does not prove causation. Two metrics moving together cannot prove one caused the other without ruling out competing explanations.

For instance, after adding automated tests, detected defects climb. This may stem from:

- New tests catching previously missed bugs.
- More product changes shipped.
- Expanded exploratory testing.
- Improved bug reporting workflows.
- A high-risk module entering scope.

Do not conclude product quality dropped solely from rising defect counts. Analyze test scope, change volume, usage levels, and detection methods.

### 10.1. Stronger evidence for causality

To assess a change's impact:

- Define hypotheses up front.
- Use control groups or matching baselines where feasible.
- Hold other conditions equivalent.
- Change one factor deliberately.
- Measure before and after under identical definitions.
- Repeat or verify across multiple periods.
- Analyze confounding factors.
- Check the mechanism explaining outcomes.

In software systems, A/B tests, canaries, or cohort rollouts yield stronger evidence than naive before/after comparisons, yet group assignment and confounders still require control.

### 10.2. Appropriate conclusion phrasing

| Evidence strength | Appropriate phrasing |
|---|---|
| Direct description | “In this run, P95 was 430 ms.” |
| Trend observation | “P95 declined across the last three runs.” |
| Conditional association | “The drop appeared after caching changes under the same measurement config.” |
| Limited causal evidence | “Results align with the hypothesis that caching helped cut latency; verify further under multi-region load.” |
| Stronger experimental evidence | “In a controlled experiment with equivalent workload and resources, the cache change reduced P95 within the measured scope.” |

Avoid absolutes like “certainly,” “always,” or “completely eliminated” when data cannot support that scope.

## 11. Limits on extrapolating results to production

Test environments rarely mirror production completely. An outcome valid in staging may not hold directly under production load, data, permissions, or topology.

Before extrapolating, examine:

- Architecture and instance counts.
- Runtime, database, and dependency versions.
- Data size, skew, and quality.
- Load profiles and concurrency.
- Networks, regions, and latency.
- Caches, autoscaling, and resource limits.
- Feature flags and configurations.
- External service behaviors.
- Telemetry collection and sampling rules.

### 11.1. State applicability scope clearly

Example:

“Tests confirm the API meets the 500 ms P95 threshold at 300 requests/second on staging with two app instances and 2 million synthetic records. Results do not yet prove compliance at 1,000 req/s burst loads, cross-region failover, or production tenant skew.”

This phrasing states clearly what is proven and what remains unproven.

### 11.2. Combine pre- and post-deploy evidence

When residual risks are only observable in production, use:

- Limited, safe smoke tests.
- Synthetic monitoring.
- Canary or progressive rollouts.
- Monitoring error rates, latency, and business metrics.
- Comparing canary cohorts to matching baselines.
- Feature flags and rollback readiness.
- Post-migration data reconciliation.

These act as supplemental controls; they do not turn staging results into complete production proof. Set stop thresholds and owners in case metrics breach limits.

## 12. Present uncertainty for common testing metrics

Every metric carries unique uncertainty sources and limits. Avoid applying one boilerplate interpretation to every metric.

### 12.1. Pass rate

Pass rate depends on denominators, skipped/blocked statuses, retries, and flaky handling.

State:

- Passed, failed, skipped, blocked, and inconclusive counts.
- Total planned tests vs. actually executed tests.
- First-attempt results vs. post-retry results.
- Suite scope, build, and environment.
- Which tests did not run and why.

A 100% pass rate across 80 executed tests does not mean all 100 suite tests passed if 20 were skipped.

### 12.2. Flaky rate

Flaky rate must define units: unstable test count, anomalous failing runs, or tests passing on retry. Differing definitions produce differing figures.

Preserve per-test, time-ordered result histories, run counts, retry counts, and environment conditions. A test run once lacks data to evaluate stability.

### 12.3. Defect detection and defect escape

Detected defects depend on scope, testing time, test quality, usage levels, and reporting workflows. Production escapes also depend on classification rules and post-release observability.

When comparing, state:

- Defect and severity definitions.
- Observation window.
- Denominators such as releases, changes, users, or transactions if used.
- Version attribution rules.
- Lag from introduction to detection.
- Unclassified or disputed issues.

Never compare raw defect counts across teams with different scales, scopes, and logging habits without normalization.

### 12.4. Coverage

Coverage must specify coverage type and scope. High code coverage does not prove all requirements or risks were checked. High requirement coverage does not prove assertions are strong. State what coverage measures and what is excluded.

### 12.5. Execution time

Execution duration fluctuates with runners, background load, caches, and concurrency. Report medians or percentiles across multiple runs with conditions and sample sizes. For a single run, label it as that run's observed duration.

### 12.6. Performance

Read latency, throughput, and error rate together. Boosting throughput by accepting higher error rates is not an overall improvement. Report workload, request counts, warm-up, steady-state duration, resources, and percentiles. Note untested load regimes.

## 13. Present uncertainty and gaps on dashboards

Dashboards should help readers grasp status rapidly without masking limits.

### 13.1. Display denominators and statuses

Instead of showing only “98% Pass rate,” present:

- 980/1,000 tests with valid results passed.
- 10 tests failed.
- 6 tests skipped.
- 4 tests blocked.
- 12 tests with flaky history over 30 days.
- 3 high-risk groups lacking automated checks.

These figures are examples. Define counting rules so categories do not overlap or double-count.

### 13.2. Display timing and versions

Every widget or table should show:

- Timeframe.
- Build/release.
- Environment.
- Last data update timestamp.
- Active filters.
- Data source and metric version if applicable.

A number lacking a timestamp can be mistaken for current state even when stale.

### 13.3. Display confidence levels and unmeasured items

Use explicit labels:

- Verified.
- Estimated.
- Insufficient sample.
- Missing data.
- Blocked.
- Not tested.
- Not applicable.

Avoid coloring every error-free state green. “Not tested” is not “passed”; “no data” is not “no problems.”

## 14. How to write a balanced measurement report

A strong report helps readers make decisions rather than merely listing numbers.

### 14.1. Suggested report structure

1. **Question and decision supported:** why measure and who uses the outcome?
2. **Scope:** product, build, environment, timeframe, datasets, and tests.
3. **Methodology:** tools, sampling, metric definitions, and run conditions.
4. **Results:** metrics, distributions, denominators, and trends.
5. **Uncertainty:** dispersion, confidence intervals, errors, and assumptions.
6. **Gaps:** unmeasured, blocked, skipped, or unrepresentative items.
7. **Inference limits:** which conclusions cannot yet be drawn.
8. **Residual risk:** consequences and acceptance status.
9. **Next actions:** supplemental checks, owners, and deadlines.

### 14.2. Poor vs. better phrasing examples

**Poor:**

“Performance improved by 20%. System is production-ready.”

This omits metrics, conditions, run counts, scope, and limitations.

**Better:**

“Across four staging runs with identical 250 req/s workloads and identical runner types, median P95 latency dropped from 500 ms to 400 ms after the change. Error rates did not rise during observed runs. Results support that the change cuts latency in this config. Burst loads, failovers, and production topology remain untested; complete those checks and monitor canary cohorts before concluding production readiness.”

### 14.3. Separate results from recommendations

Results describe evidence. Recommendations blend evidence with risk levels and acceptance thresholds. Two people may agree on the numbers yet disagree on acceptable risk.

Reports should distinguish:

- What data shows.
- Data limits.
- Residual risks.
- Authorized decision-maker.
- Criteria that would alter the decision.

## 15. Comprehensive example: pre-release regression report

A release candidate runs 1,200 regression tests. Raw counts show 1,176 passed, 8 failed, 10 skipped, and 6 blocked.

### 15.1. State denominators accurately

Over 1,190 tests with pass/fail results, pass rate is 1,176/1,190, roughly 98.82%. Over all 1,200 planned tests, pass rate is 98%. Both calculations answer distinct questions.

Reports should retain all statuses and denominators instead of cherry-picking the favorable percentage. Six blocked and ten skipped tests remain gaps needing evaluation.

### 15.2. Risk-based breakdown

Suppose among the eight failures:

- Three involve minor UI display issues.
- Two involve tenant access permissions.
- One involves data migration.
- Two are uninvestigated flaky tests.

Release readiness cannot be concluded from a 98.82% pass rate. Two tenant-access failures and one migration bug carry high impact despite small counts. Assess severity, requirements, and corresponding risks.

### 15.3. State untested portions

Ten skipped tests belong to an uncommon browser; six blocked tests depend on an unavailable partner sandbox. Reports must name the affected browser, whether users actively use it, which partner integration went unverified, and what compensating measures exist.

### 15.4. Conditional conclusion

A balanced conclusion can read:

“The release candidate passed 1,176/1,190 tests with valid results. Eight failing tests are being triaged; among them, tenant isolation and migration checks must be resolved before deciding release. Ten skipped and six blocked tests leave compatibility and partner-integration gaps. Pass rate alone is insufficient to declare release readiness. Verify high-risk failures, evaluate mitigations for unrun tests, and let the release owner decide based on risk acceptance.”

## 16. Common pitfalls

- **Reporting averages alone:** hides tail latency and poorly performing groups.
- **Omitting denominators:** renders rates uninterpretable or incomparable.
- **Equating zero errors with zero risk:** ignores sample and coverage limits.
- **Equating missing with zero:** makes outcomes look healthier than reality.
- **Growing sample size while keeping flawed selection:** bias persists.
- **Treating confidence intervals as guarantees:** ignores assumptions and sampling methods.
- **Inferring causality from before/after:** leaves confounders uncontrolled.
- **Extrapolating staging to production:** ignores topology, load, and data differences.
- **Pooling distinct groups:** masks failures in specific tenants, endpoints, or platforms.
- **Showing only pass/fail:** hides blocked, skipped, and inconclusive items.
- **Changing thresholds after viewing data:** compromises objectivity.
- **Reporting only favorable metrics:** blinds decision-makers to gaps.
- **Using overly certain wording:** stretches conclusions past available evidence.
- **Omitting assumptions and limits:** causes readers to apply results out of scope.

## 17. Checklist for presenting uncertainty, gaps, and limits

- [ ] Measurement question and supported decision are clearly stated.
- [ ] Observation units, populations, and denominators are defined.
- [ ] Product scope, build, environment, and timeframe are documented.
- [ ] Sampling methods and collection conditions are described.
- [ ] Sources of random error, systematic bias, and tooling error are examined.
- [ ] Observation counts and run counts are presented.
- [ ] Statistics match distributions and questions.
- [ ] Confidence intervals or uncertainty ranges are used where fitting with explicit assumptions.
- [ ] Zero, missing, not-measured, and not-applicable data are distinguished.
- [ ] Skipped, blocked, failed, and inconclusive tests display separately.
- [ ] Coverage gaps are described across requirements, risks, platforms, and conditions.
- [ ] Differences across builds or environments are analyzed.
- [ ] Causality is not inferred from correlation or before/after alone.
- [ ] Extrapolation limits to production are documented.
- [ ] Evidence and data sources are traceable.
- [ ] Conclusions do not exceed evidence.
- [ ] Residual risks, owners, and next actions are recorded.
- [ ] Dashboards show timestamps, builds, environments, and filters.
- [ ] Thresholds and metric calculation rules have clear origins.

## Conclusion

Presenting uncertainty, gaps, and inference limits is an essential part of testing measurement. Explicitly state conditions, denominators, sample sizes, variance, errors, and data sources; separate tested items from skipped, blocked, or unmeasured ones; and bound conclusions within evidence scope. Confidence intervals and descriptive statistics only hold when assumptions fit. Build comparisons, causal inferences, and production extrapolations require controlling confounders. A strong report does not merely tell what the numbers are—it helps readers understand what those numbers prove, what they leave unproven, and what must happen next.
