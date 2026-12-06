# Choosing Appropriate Thresholds, Observation Windows, and Sample Sizes

After deploying a change, operations teams must decide whether to expand the rollout or pause, scale back, or roll back. A dashboard filled with charts cannot drive reliable decisions if metrics lack clear definitions, alert thresholds are disconnected from service objectives, observation windows are too short, or request counts are too sparse to draw conclusions.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, change observability is the process of comparing behavior before and after release, tracking impact on users and dependencies, and acting on evidence. Three interdependent elements are **thresholds**, **observation windows**, and **sample sizes**. They must be designed together: thresholds define what counts as abnormal, windows define the timeframe for evaluation, and sample sizes show whether enough data exists to separate signal from noise.

This lesson covers establishing baselines, selecting metrics and guardrails, choosing absolute and relative thresholds, sizing windows to traffic and business cycles, estimating sample sizes, handling low-traffic services, and structuring continue-or-rollback decisions.

## 1. What Questions Should Change Observation Answer?

A release can avoid process crashes while still causing serious harm:

- Error rate climbs on one endpoint while the overall service rate stays nearly flat.
- p99 latency spikes even while average latency looks good.
- Database connection pools saturate after replica counts scale up.
- Payment success drops even while API health checks stay green.
- One tenant group fails due to distinct data or configuration.
- Queue lag rises steadily without breaching limits in the first few minutes.
- CPU and memory start steady but climb once caches fill or batch jobs run.

Post-deployment observation must therefore answer:

1. Does the system continue meeting its SLOs?
2. Did behavior degrade compared to baseline or a control group?
3. Is impact concentrated in a version, region, tenant, or request type?
4. Is data representative enough to reach a conclusion?
5. Should we continue the rollout, hold the current share, investigate, or roll back?
6. Are there delayed effects requiring observation across a business cycle?

Do not watch only Pod statuses or deploy command results. Connect release events to technical metrics, business metrics, and cohorts receiving the new version.

## 2. Distinguishing Health Checks, SLIs, SLOs, and Guardrails

Each concept serves a specific purpose:

- **Health check:** confirms an instance can start and handle requests under basic technical conditions.
- **SLI (Service Level Indicator):** measures service quality or user experience, such as request success rate or latency.
- **SLO (Service Level Objective):** target set for an SLI over a time window, such as 99.9% valid requests succeeding over 30 days.
- **Guardrail:** risk-limiting boundary during deployment, such as error rate not exceeding a delta or payment success not dropping below a floor.

Passing health checks does not prove an SLO is met. Meeting a global SLO does not prove the new version isn't breaking a small cohort, because traffic on the old version can dilute aggregate figures.

### Metrics supporting rollout decisions

Choose a compact yet representative metric set:

| Category | Example metrics | Question |
|---|---|---|
| Reliability | Error rate, timeouts, availability | Are more requests failing? |
| Latency | p50, p95, p99 | Are users waiting longer? |
| Saturation | CPU, memory, throttling, connection wait | Are resources nearing saturation? |
| Dependency | DB latency, cache hits, queue lag | Are dependencies becoming bottlenecks? |
| Business | Payment success, order completion, conversion | Are business workflows impacted? |
| Data quality | Duplicates, missing records, invalid states | Is data wrong or incomplete? |
| Security | Authorization failures, policy denials | Did the change leak access or block valid calls? |

Metrics must map to meaningful behavior. Low CPU is not reassuring if workers are blocked waiting on dependencies; low error rate is misleading if critical requests are dropped or unrecorded.

## 3. Building a Pre-Deployment Baseline

A baseline provides reference data for evaluating changes. Without one, teams struggle to separate release regressions from normal traffic fluctuations.

### Choosing a baseline range

Baselines should represent:

- Relevant days of the week and peak hours.
- Request mix and endpoint proportions.
- Key regions, tenants, or customer segments.
- Batch jobs, schedulers, and periodic workloads.
- Load levels comparable to the rollout phase.

A baseline taken only 15 minutes before deployment may miss daily cycles. For seasonal systems, compare against matching hours or matching weekdays when history permits.

### Using medians and percentiles for skewed distributions

Latency and processing duration typically follow skewed distributions where a few very slow requests pull averages upward. Track medians and appropriate percentiles, particularly p95 or p99 for tail latency.

Never compare p99 across two datasets with vastly different sample sizes without considering uncertainty. At low request counts, high percentiles can swing widely from just a couple of observations.

### Keeping baseline definitions identical

Before and after release, preserve identical:

- Valid-request filters.
- Exclusions for health checks or synthetic traffic.
- Measurement units and aggregation intervals.
- Timezones and window boundaries.
- Version and cohort labels.
- Retry, timeout, and duplicate counting rules.

If metric definitions change alongside the release, observed deltas may reflect measurement shifts rather than service behavior.

## 4. Tagging Metrics with Release and Cohort

When multiple versions run concurrently, aggregate metrics hide defects in the new version. Tag telemetry with traceable labels:

- Service and environment.
- Release ID or version.
- Artifact digest or build revision where appropriate.
- Deployment slot, canary cohort, or rollout stage.
- Region/zone.
- Endpoint or operation.
- Tenant tier or authorized analytical segment.

Avoid putting user IDs, order IDs, or other ultra-high-cardinality values into metric labels. Use controlled traces/logs or standardized cohort IDs for deep inspection.

### Comparing matching traffic types

If the new version handles heavier requests, comparing aggregates misleads. Stratify by endpoint, request class, region, or tenant segment to ensure fair comparison.

Watch out for Simpson's paradox: overall rates can improve while every individual segment worsens—or vice versa—simply because traffic weights shifted across segments.

### Control groups

Whenever possible, keep a control group on the unchanged version during observation. Controls separate release impacts from external events such as traffic surges, slow providers, or marketing campaigns.

Controls must match on request mix and operating conditions. If the new group holds only large enterprise tenants while control holds small tenants, raw comparisons will skew.

## 5. Defining Metrics Before Selecting Thresholds

Every metric needs an unambiguous definition so two engineers compute identical numbers.

Error rate example:

~~~text
error_rate = failed_eligible_requests / total_eligible_requests
~~~

Clarify which failures count: 5xx, timeouts, business errors, exhausted retries, or 4xx? Does a request retried three times before succeeding count once or three times? Are health checks and bots excluded?

Payment success example:

~~~text
payment_success_rate = successful_payment_attempts / eligible_payment_attempts
~~~

Define eligible attempts, whether intentional user cancellations are excluded, and how pending payments without final results are handled.

### Metric definition template

| Attribute | Description needed |
|---|---|
| Name | Stable, meaningful identifier |
| Numerator | Count of successful or failed events |
| Denominator | Total eligible opportunities |
| Unit | Percentage, ms, count, bytes, or rate |
| Aggregation | Sum, ratio, percentile, max, or average |
| Dimensions | Version, endpoint, region, cohort |
| Exclusions | Health checks, test traffic, cancelled flows |
| Source | Application metrics, gateway, database, or business events |
| Freshness | Data propagation latency |
| Owner | Team accountable for the definition |

## 6. Choosing Absolute and Relative Thresholds

Two common approaches exist.

### Absolute thresholds

Absolute thresholds tie to service limits or business mandates. Examples:

- Error rate must not exceed 1%.
- p95 latency must not exceed 400 ms.
- Queue age must not exceed 2 minutes.
- Payment success must not drop below 97%.

The advantage is clarity and direct SLO alignment. The drawback is missing relative regressions: if baseline error rate is 0.05% and a release pushes it to 0.5%, the service stays under 1% despite errors jumping tenfold.

### Relative thresholds

Relative thresholds compare against baseline or a control group. Examples:

- Error rate increases more than 20% over baseline.
- p95 latency increases more than 15%.
- Transaction completion drops more than 2 percentage points.
- Queue lag rises across three consecutive windows.

Relative thresholds catch changes quickly, though they can misfire when baselines are already poor or near zero.

### Combining both threshold types

Using both together is usually best:

- Absolute thresholds protect SLOs and bound maximum risk.
- Relative thresholds catch regressions against pre-release state.
- Cohort thresholds isolate defects concentrated on the new version.
- Critical safety rules halt rollouts immediately without waiting for statistical sample thresholds.

For example: halt rollout if the new cohort's error rate exceeds 1% or exceeds control by more than 50% relative in a sufficiently sampled window. Exact thresholds depend on SLOs, baselines, severity, and fault tolerance.

## 7. Distinguishing Relative Percent vs. Percentage Points

Two expressions are frequently confused:

- Moving from 2% to 3% is an increase of **1 percentage point**.
- The relative increase is (3% - 2%) / 2% = **50%**.

If conversion falls from 10% to 9%, that is a 1 percentage point drop or a 10% relative drop.

When writing thresholds, specify whether they use relative change or percentage-point change. Ambiguity leads teams to misjudge severity—promoting prematurely or rolling back unnecessarily.

## 8. Thresholds Must Account for Baselines and Uncertainty

An observed difference is not automatically a real effect. With small samples, rates fluctuate widely. With huge samples, tiny differences can be statistically significant yet operationally irrelevant.

Consider:

- Baseline rate or distribution.
- Sample size per cohort.
- Uncertainty or confidence intervals.
- Minimum operationally meaningful change.
- Incident severity.
- Number of repeated checks performed.

Do not rely blindly on p-values or rigid threshold lines while ignoring practical impact.

### Confidence intervals for proportions

For success/failure proportions, confidence intervals express uncertainty around the estimate. When samples are small or rates sit near 0 or 1, simple Wald intervals break down; Wilson or exact intervals behave more reliably.

Observing zero errors across N independent requests does not prove a zero error probability. The "rule of three" approximates the 95% upper bound as roughly 3/N. Zero errors in 1,000 requests still allows an upper bound near 0.3%—insufficient to prove errors are rarer than 0.01%.

Independence assumptions can also fail when requests arrive in bursts or share tenants/sessions. Account for clustering and real distributions.

## 9. Selecting Observation Windows

An observation window is the timeframe evaluated for a decision. Too short a window reacts to noise; too long a window delays detection and extends exposure.

### Choosing by signal type

| Signal | Typical window considerations | Rationale |
|---|---|---|
| Crash/startup failure | Event-driven, near real time | Needs immediate detection |
| 5xx/timeouts | Short, continuous windows | Impact can escalate rapidly |
| CPU/memory saturation | Multiple short windows and trend | Separates spikes from sustained overload |
| p95/p99 latency | Enough requests per window | Percentiles need adequate sample counts |
| Queue lag | Trend and message age | Backlogs build gradually |
| Payment/order completion | Covers transaction completion time | Business outcomes arrive with delay |
| Refunds/chargebacks | Longer cycles | Events surface late |
| Batch/schedulers | Covers at least one scheduled cycle | Unrun tasks yield no data |

Durations like 5 minutes, 15 minutes, or 1 hour are illustrative examples—no universal window fits all services.

### Warm-up and startup periods

Post-deploy instances may warm caches, run JIT compilation, open connections, or sync state. Evaluating during warm-up risks rolling back over predictable startup spikes.

However, never ignore everything during startup. Crash loops, config errors, missing secrets, or unreachable dependencies need immediate detection. Separate startup gates from steady-state observation windows.

### Covering business cycles

A release touching daily reporting must be observed across the report run. Payment changes need enough time for callbacks and settlement. Scheduler changes require watching at least one scheduled execution.

Never approve a release purely on healthy interactive metrics during the first few minutes if the main risk sits in hourly or daily background tasks.

## 10. Rolling, Fixed, and Cumulative Windows

### Fixed windows

Split data into disjoint intervals, such as 5-minute blocks. Easy to report and compare, though incidents straddling boundaries split across two windows.

### Rolling windows

Sliding windows update continuously, such as always evaluating the last 10 minutes. Fast to react, though consecutive checks share overlapping data and are not independent.

### Cumulative windows

Accumulate from rollout start to present. Helpful for overall summaries, though newly emerging errors can be diluted by lots of clean earlier data.

Teams can combine them: rolling windows for real-time alerts, fixed windows for staged gates, and cumulative windows for release reports. Always label window types on charts so readers interpret them correctly.

## 11. Sizing Samples for Proportions

Sample size is the number of valid observations required to estimate a rate or detect a target difference within acceptable uncertainty.

For binary outcomes like success/failure, an approximate sample size to estimate a single proportion within margin of error E at a chosen confidence level is:

~~~text
n ≈ z² × p × (1 - p) / E²
~~~

Where:

- n is the required number of observations.
- z is the confidence multiplier, roughly 1.96 for two-sided 95% confidence.
- p is the expected proportion.
- E is the absolute margin of error (expressed as a decimal proportion).

For example, estimating an error rate around 2% within ±0.5 percentage points at 95% confidence:

~~~text
p = 0.02
E = 0.005
z = 1.96

n ≈ 1.96² × 0.02 × 0.98 / 0.005²
  ≈ 3,012 observations
~~~

This estimates a single proportion under simple assumptions. It does not automatically fit all rollout comparisons. When samples are clustered, multi-group, multi-metric, or extremely rare, adjust the statistical design.

### Choosing p when baseline is unknown

Without an estimate, p = 0.5 yields the largest sample size for the single-proportion formula. In operations, historical baselines usually provide a better estimate; avoid arbitrary guesses when real data exists.

## 12. Sizing Samples to Compare Two Proportions

When comparing conversion or error rates between a new cohort and control, sample size depends on:

- Baseline rate.
- Minimum detectable difference.
- Significance level (alpha).
- Statistical power.
- Allocation ratio between groups.
- Correlation or clustering by tenant/session.
- Number of metrics and repeated checks.

For two equal-sized groups, an approximate per-group formula is:

~~~text
n_per_group ≈
  [ z_(1-alpha/2) × sqrt(2 × p_bar × (1-p_bar))
    + z_(1-beta) × sqrt(p1 × (1-p1) + p2 × (1-p2)) ]²
  / (p2 - p1)²
~~~

Where p1 and p2 are the two expected rates, p_bar is their average, alpha is the false-positive target, and 1-beta is statistical power.

Illustrative example: 5% baseline conversion, 6% expected in treatment, 5% two-sided alpha, 80% power. This rough planning calculation requires roughly 8,000 observations per group. Use proper statistical tools for high-stakes experiments.

With only 500 observations per group, never claim "no difference" just because results aren't statistically significant. The test may simply lack power to detect a 1 percentage point shift.

### Minimum meaningful change

Tie sample sizes to changes that matter operationally. Detecting a 5 percentage point conversion drop requires far fewer samples than detecting a 0.2 percentage point drop.

Setting targets unnecessarily tiny inflates observation times and testing overhead without improving product decisions.

## 13. Sample Sizes for Latency Percentiles and Tail Behavior

Latency is typically assessed using p50, p95, and p99. Estimating upper percentiles requires far more requests than estimating averages.

Intuitive scale:

- Across 1,000 requests, only ~10 requests fall in the slowest 1%.
- Across 10,000 requests, ~100 requests fall in the slowest 1%.
- Across 100,000 requests, ~1,000 requests fall in the slowest 1%.

These are expected tail counts, not precision guarantees. Distribution shape, bursts, request correlation, and percentile estimators all influence accuracy.

### Avoiding percentile comparisons on tiny samples

When each cohort has only a few hundred requests, p99 can reflect one or two outlier requests. Practice:

- Enforce minimum request counts per window.
- Inspect p95, p99, and histograms together.
- Compare identical request classes.
- Check tail observation counts.
- Align histogram buckets with SLOs.
- Never substitute averages for tail latency when SLOs protect the slowest user experiences.

For low-traffic systems, supplement with synthetic tests or load tests while keeping test results distinct from live user traffic.

## 14. Sample Sizes for Rare Failures and Severe Events

Some bugs happen rarely yet carry massive impact—such as data loss, duplicate charges, or unauthorized access. Volume alone cannot dictate when to ignore them.

With zero failures in N independent observations, the rule of three estimates a 95% upper bound around 3/N. Bounding failure probability below 0.1% takes roughly 3,000 error-free observations; below 0.01% takes roughly 30,000.

Yet for severe safety failures, a single confirmed event justifies stopping rollout immediately. Sample-size math quantifies uncertainty; it is never an excuse to delay responding to data loss, security breaches, or financial inaccuracies.

### Count events alongside rates

For rare errors, track both raw counts and rates. One error in 10 requests is 10%; one error in 1 million requests is 0.0001%. Identical event counts carry very different meanings depending on denominator and severity.

Still, never downplay a critical defect merely because the aggregate rate is tiny. Classify by severity and impact.

## 15. Windows Must Satisfy Both Samples and Duration

Sample count and elapsed time are independent requirements:

- Peak traffic might deliver 10,000 requests in one minute without covering scheduled batch jobs.
- Observing an entire day might yield only dozens of eligible transactions.
- Nightly jobs will not trigger even in long daytime windows.

A gate can require all conditions simultaneously:

~~~text
window_duration >= minimum_duration
eligible_sample_count >= minimum_sample_size
data_freshness <= maximum_lag
all_required_segments_present == true
~~~

If any condition is unmet, the gate status should be **insufficient evidence** or **hold**, never pass.

### Traffic-adjusted windows

High-traffic APIs can use shorter windows while meeting minimum samples. Low-volume B2B services need longer windows or tenant-by-tenant rollouts to gather enough data.

Account for skewed traffic distribution too: a 5% cohort by account count can generate 40% of requests if selected accounts are heavy users.

## 16. Sequential Monitoring and Continuous Dashboard Peeking

During rollouts, teams inspect dashboards repeatedly. Checking p-values or confidence intervals continuously as if running a fixed-horizon test inflates false-positive rates through repeated peeking.

Controls:

- Predefine evaluation checkpoints or gates.
- Use sequential testing or alpha-spending when continuous statistical decisions are needed.
- Use control charts or operational alert rules suited for live monitoring.
- Separate real-time operational alerts from experimental conclusions.
- Record how many checks and metrics were inspected.
- Never lower thresholds after viewing results just to force a rollout through.

Not every operational decision needs a p-value. Error budget burn, SLO breaches, crash loops, and data corruption trigger immediate operational rules.

### Rolling windows are not independent observations

Two consecutive sliding windows share most of their requests. Never treat them as independent trials doubling your evidence. Statistical inference must account for sampling and temporal dependence.

## 17. SLO- and Error-Budget-Driven Thresholds

SLOs anchor guardrails. When error budgets run low, teams can adopt stricter rollout rules or demand stronger evidence.

For example:

- A 99.9% availability SLO grants a 0.1% error budget over the SLO window.
- If a release spikes errors and burns budget rapidly, pause the rollout.
- Burn rate tracks consumption speed across short and long windows.

Burn-rate alerts often pair a short window for fast incident detection with a long window to filter brief spikes. Exact values depend on SLOs and operational policy.

Never use a 30-day SLO as the sole threshold for a 5-minute canary. A release can severely break a small cohort long before moving the monthly service-wide SLO.

## 18. Selecting Thresholds by Severity and Recoverability

Not every metric deserves the same response policy.

### Severity 0: unacceptable failures

Examples:

- Unauthorized access or bypassed authorization.
- Data loss or wrong financial transactions.
- Duplicate writes causing irreversible side effects.
- Destructive data migrations.

A single confirmed event is enough to stop rollout immediately.

### Severity 1: severe service degradation

Examples:

- Sharp rise in error rates.
- Sustained p99 latency breaching SLOs.
- Substantial drop in payment/order completions.
- Queue lag growing beyond recoverable bounds within SLA.

May require a short, sufficiently sampled window or multi-signal confirmation, without delaying if impact spreads rapidly.

### Severity 2: mild degradation or unclear cause

Examples:

- Slight CPU increase without saturation.
- p95 latency hovering around baseline variance.
- Secondary metric shift while business guardrails hold steady.

Hold rollout at current share, gather additional data, and investigate before deciding.

### Severity 3: informational signals

Examples:

- Brief predicted spike from cache warm-up.
- Expected replica count churn during rollout.
- Minor shift in a metric unrelated to SLOs.

Record and monitor without necessarily halting the rollout.

## 19. Low Traffic: When Sample Size Cannot Be Reached

Internal or B2B services may see only a few transactions per hour. Waiting for statistical power could take days.

Options include:

- Rolling out tenant by tenant or across representative account groups.
- Running synthetic transactions to validate technical paths.
- Running load tests in equivalent staging environments.
- Using shadow traffic where side effects are prevented.
- Extending observation across full business cycles.
- Tracking leading indicators like validation errors, dependency failures, or queue lag.
- Maintaining fast rollback and small blast radius.
- Requiring manual sign-off from business owners on high-risk flows.

Synthetic traffic never fully replaces real user behavior—it may miss real production data, permissions, devices, or usage habits. Tag synthetic traffic separately and exclude it from business conversion metrics.

### Shifting to cohort-based evaluation

Under low overall volume, evaluate by tenant or account group. Because tenants vary in workload, pick representative cohorts and note limitations.

Never roll out globally just because one pilot tenant succeeded if that tenant has atypical configuration or data.

## 20. Combining Technical and Business Metrics

A release can improve one metric while harming another. Caching cuts latency yet can serve stale data; retries boost eventual success yet can increase duplicate side effects.

Categorize metrics clearly:

- **Primary metric:** main signal reflecting the change's goal.
- **Guardrail metrics:** signals that must not degrade past thresholds.
- **Diagnostic metrics:** signals helping pinpoint root causes.
- **Safety metrics:** data, permissions, and side effects requiring strict protection.

Example for a checkout change:

| Type | Metrics |
|---|---|
| Primary | Checkout completion rate |
| Guardrail | Payment success, duplicate charges, p95 latency |
| Diagnostic | Provider timeouts, DB connection wait, retry counts |
| Safety | Authorization failures, amount mismatches, duplicate orders |

Never optimize the primary metric by breaking guardrails. If checkout completion rises alongside duplicate charges, the release fails.

## 21. Rollout Decisions: Proceed, Hold, Roll Back

A clear workflow needs at least three distinct outcomes.

### Proceed

Expand rollout when:

- Minimum duration is met.
- Minimum sample size is met.
- Data passes freshness checks.
- Technical and business guardrails pass.
- Zero high-severity incidents exist.
- Cohorts and request mix are sufficiently representative.
- Dependencies retain capacity headroom.

### Hold

Keep current traffic share when:

- Samples remain insufficient.
- Telemetry is delayed or missing.
- Metrics conflict.
- A key segment remains unobserved.
- Unexplained anomalies need verification.
- Required batch or business cycles haven't run yet.

Hold is a deliberate state. Never advance a rollout merely because the pipeline has waited a long time.

### Roll back or disable

Roll back or disable when:

- Critical guardrails breach.
- Data loss, wrong transactions, or security bugs emerge.
- Error rates or latency breach limits with adequate samples.
- Failures cluster on the new version with clear temporal alignment.
- System capacity can no longer sustain traffic.
- Dependencies suffer cascading overload.

For critical failures, do not wait for sample targets. Contain impact first and investigate second.

~~~mermaid
flowchart TD
    A[Release starts receiving traffic] --> B[Collect metrics by version/cohort]
    B --> C{Severe safety incident?}
    C -->|Yes| R[Disable or roll back immediately]
    C -->|No| D{Sufficient duration, samples, and fresh data?}
    D -->|No| H[Hold current traffic share]
    H --> B
    D -->|Yes| E{Guardrails passing?}
    E -->|No| F[Pause and investigate]
    F --> G{Impact crosses rollback threshold?}
    G -->|Yes| R
    G -->|No| H
    E -->|Yes| I{Unobserved segments or cycles remaining?}
    I -->|Yes| H
    I -->|No| P[Proceed to next rollout stage]
~~~

## 22. Worked Example for checkout-service

Suppose `checkout-service` deploys a new version to a cohort. Baseline metrics:

- Payment success rate: 98%.
- Error rate: 0.4%.
- p95 latency: 320 ms.
- Duplicate charges: 0 in recent observation data.

The team aims to detect a payment success drop from 98% to 96% or lower while tolerating zero confirmed duplicate charges.

### Guardrail definitions

- Payment success: must not drop more than 2 percentage points from baseline.
- Error rate: must not exceed 1% and must not jump more than 50% relative over baseline once adequately sampled.
- p95 latency: must not exceed 450 ms in adequately sampled windows.
- Duplicate charges: any confirmed event triggers pause/disable for investigation.

These thresholds are illustrative examples, not universal standards.

### Sample size

To estimate a proportion near 98% within ±0.5 percentage points at 95% confidence, the single-proportion formula yields:

~~~text
p = 0.98
E = 0.005
z = 1.96

n ≈ 1.96² × 0.98 × 0.02 / 0.005²
  ≈ 3,012 eligible payment attempts
~~~

This sizes a single-rate estimate under assumed margin of error. Comparing two cohorts to detect a specific drop at defined power requires the two-proportion sample calculation, which is typically larger or substantially different.

### Observation window

If the cohort generates 3,000 payment attempts in 30 minutes, the rate-estimation sample target is met, yet teams must still verify callbacks, retries, and settlements if those flows lag.

At only 200 attempts per hour, extend the window and hold current traffic share. Never pass after 10 minutes just because zero errors appeared.

### Decision

- Zero duplicate charges, sufficient samples, and passing guardrails: advance to next step.
- Insufficient data or pending callbacks: hold.
- Confirmed duplicate charge: disable/roll back immediately and audit data.
- Error rate spikes in a single provider region only: hold rollout, stratify, and check that dependency before deciding.

## 23. Designing Decision Dashboards and Release Reports

Decision-focused dashboards must display:

- Deploy start time, rollout start time, and traffic-shift steps.
- Versions/digests currently serving traffic.
- Baseline and control groups.
- Metrics by cohort and segment.
- Thresholds, observed values, and gate statuses.
- Observation windows and sample counts.
- Data freshness and ingestion lag.
- SLO/error budget context.
- Fired alerts and recorded decisions.

### Clear status indicators

Gates can report:

- **PASS:** sufficient data and criteria met.
- **FAIL:** condition breached.
- **HOLD:** insufficient samples/duration or pending investigation.
- **NOT APPLICABLE:** metric does not apply to this release.
- **STALE:** data too old or telemetry pipeline degraded.

Never display green when metrics lack data. "Zero errors recorded" is not the same as "proven error-free."

### Release reports

Archive:

- Release ID and artifact digest.
- Cohorts and traffic weights.
- Baseline period and observation window.
- Metric definitions and threshold version.
- Actual sample sizes.
- Observed results and uncertainty bounds if computed.
- Guardrail statuses.
- Proceed/hold/rollback decision.
- Responsible human or automation identity.
- Links to dashboards, traces, and related incidents.

## 24. Pitfalls in Choosing Thresholds and Sample Sizes

- **Thresholds too loose:** user-impacting bugs fail to trigger alerts.
- **Thresholds too tight:** normal variance causes constant pauses.
- **Relative thresholds alone:** poor baselines allow serious degradations through.
- **Absolute thresholds alone:** large jumps relative to strong baselines miss detection below the SLO ceiling.
- **Confusing percentage points:** misinterpreting relative vs. absolute rate shifts.
- **Windows too short:** reacting to brief spikes or tiny samples.
- **Windows too long:** delaying detection and widening blast radius.
- **Ignoring data freshness:** dashboards haven't ingested recent events yet.
- **Using global aggregates:** new-cohort errors are drowned out by old traffic.
- **Skipping sample-size checks:** noisy small-sample rates are treated as real signals.
- **Watching only p-values:** ignoring practical impact and SLOs.
- **Continuous peeking:** inflating false positives through unadjusted repeated checks.
- **Mixing synthetic with live traffic:** distorting conversion and business metrics.
- **Ignoring business cycles:** delayed jobs or callbacks remain unobserved.
- **Missing HOLD state:** pipelines forced into binary pass/fail on incomplete data.
- **Waiting on sample sizes during critical incidents:** needlessly extending user harm.

## 25. Pre-Rollout Checklist

### Metrics and baselines

- [ ] Metrics have explicit numerators, denominators, units, and sources.
- [ ] Baselines represent relevant traffic and cycles.
- [ ] Metrics carry release/version/cohort tags.
- [ ] Endpoint, region, or tenant stratification is available where needed.
- [ ] Primary, diagnostic, and safety guardrail metrics are defined.
- [ ] Metric definitions stay identical between baseline and rollout.

### Thresholds

- [ ] Absolute thresholds tie to SLOs.
- [ ] Relative thresholds compare against baseline/control where appropriate.
- [ ] Relative percentage and percentage-point changes are clearly distinguished.
- [ ] Thresholds have owners and business rationale.
- [ ] High-severity safety rules trigger immediate halts.
- [ ] Dedicated thresholds exist for critical cohorts or dependencies.

### Observation windows and samples

- [ ] Windows cover warm-up and required business cycles.
- [ ] Minimum duration and minimum sample counts are enforced.
- [ ] Data freshness/ingestion lag gates are in place.
- [ ] Sample sizes match the smallest change teams need to detect.
- [ ] High percentiles have adequate observations.
- [ ] Handling plans exist for low traffic and small cohorts.
- [ ] Policies govern repeated monitoring and sequential decisions.

### Decisions and audit

- [ ] Proceed, hold, and rollback criteria are clearly defined.
- [ ] Critical safety incidents never wait for sample-size completion.
- [ ] Dashboards show version, cohort, baseline, and sample counts.
- [ ] Release reports record thresholds and observation windows.
- [ ] Decisions record an accountable owner or automation identity.
- [ ] Investigation and rollback plans exist prior to expansion.

## Conclusion

Thresholds, observation windows, and sample sizes form one unified design. Thresholds must reflect SLOs, baselines, and meaningful impact; observation windows must span sufficient duration, traffic, and business cycles; and sample sizes must reliably detect target changes within acceptable uncertainty.

During rollouts, measure by version and cohort, pair technical metrics with business guardrails, verify data freshness, and allow a HOLD state when evidence is incomplete. For severe failures like data loss, bad transactions, or security breaches, halt impact immediately rather than waiting on samples. Defining criteria upfront enables controlled expansion with clear, auditable explanations for advancing, holding, or rolling back.
