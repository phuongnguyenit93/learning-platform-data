# Designing Absolute Thresholds and Baseline-Relative Thresholds

> **Chapter:** Quality Gates  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practicing traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud.

A quality gate decides whether a release can proceed, ramp traffic, promote to the next region, or must pause. An absolute threshold answers: "Has the metric exceeded a defined safety limit?". A baseline-relative threshold answers: "Does the new release degrade the system significantly compared to normal state or a concurrent stable cohort?".

These two measurements complement each other. A service might be at a 0.8% error rate while the SLO limit is 1%; the absolute threshold is not yet breached, but if stable is only at 0.1% errors, the candidate may have introduced a major regression. Conversely, if the entire system already has high latency due to seasonal load, comparing the candidate against an unmatched historical baseline may trigger false alarms. A good gate combines safety limits, fair comparisons, minimum sample sizes, observation windows, and handling for insufficient data.

After this lesson, learners can:

- Distinguish between absolute thresholds, baseline-relative thresholds, and SLO/error-budget guardrails.
- Choose metrics, units, windows, and thresholds matched to each risk type.
- Build historical baselines and concurrent stable control groups.
- Properly compare error rate, latency, throughput, saturation, and business outcomes.
- Handle zero baselines, low traffic, small samples, seasonality, and missing telemetry.
- Combine hard limits, relative increases, absolute differences, and confidence.
- Design Pass, Hold, Fail, and Inconclusive states for quality gates.
- Apply gates at each Canary/Rolling Update/Blue-Green step and decide on rollback.

## 1. Two Different Questions of a Quality Gate

### 1.1. Absolute Thresholds

An absolute threshold is a limit defined by SLOs, system capacity, business requirements, security, or resource bounds. Examples:

- Error rate must not exceed 1% over a 5-minute window.
- Checkout API p99 latency must not exceed 800 ms.
- CPU utilization must not remain above 90% beyond a specified duration.
- Payment transaction success rate must not fall below the business floor.
- Zero tolerance for critical integrity violations or migration corruption.

Absolute limits protect minimum quality levels. They can apply to candidate, stable, or the entire service depending on intent. Thresholds must specify units, scope, sustained duration, and clear actions.

### 1.2. Baseline-Relative Thresholds

A baseline-relative threshold measures deviation from a reference state. Examples:

- Candidate p95 latency is 20% higher than stable.
- Candidate error rate increases by at least 0.3 percentage points over stable.
- Cache miss rate doubles compared to the median of the same time slot on equivalent days.
- Database calls per request increase by 30% compared to baseline.

Relative thresholds catch regressions even when metrics remain below absolute limits. They also detect abnormal changes across varying load contexts.

### 1.3. Comparison Table

| Criterion | Absolute Threshold | Baseline-Relative Threshold |
|---|---|---|
| Question | Does it breach a safety limit? | Has it degraded compared to a reference state? |
| Threshold source | SLO, policy, capacity, business | Stable cohort or equivalent history |
| Advantage | Easy to explain, protects hard limits | Sensitive to regressions and relative shifts |
| Limitation | May miss regressions before hitting the ceiling | Easily skewed if baseline is unmatched or already degraded |
| Example | Error rate ≤ 1% | Candidate error rate no more than 0.2 percentage points above stable |
| Action | Fail/stop when severe limit is breached | Hold/pause to investigate, or fail if regression is confident enough |

Do not pick one and discard the other. A reliable gate typically includes hard absolute guardrails to protect users and baseline-relative guardrails to detect release impact.

## 2. Types of Thresholds to Distinguish

Beyond the two main groups, release gates often involve related limits:

| Type | Meaning | Example |
|---|---|---|
| Hard limit | Must not be exceeded under defined conditions | Zero integrity errors; error rate below critical level |
| Warning threshold | Signals attention needed without immediate block | High CPU over a short window |
| Relative regression | Candidate performs worse than baseline/control | Candidate p95 rises 15% over stable |
| Minimum sample | Minimum observations before concluding | At least 1,000 requests or 200 transactions |
| Confidence requirement | Certainty level of the comparison | Confidence interval of the difference excludes acceptable regression |
| Recovery threshold | Condition to exit degraded/hold state | Multiple consecutive windows below recovery threshold |
| Capacity ceiling | Resource/throughput limit | Queue lag or connection pool within tested capacity |

Warnings and hard limits require different actions. If every warning triggers an automatic rollback, the system flaps easily; if a hard limit only sends a notification, the gate no longer protects the release.

## 3. Choosing Meaningful Metrics

Do not start by picking a nice-looking number. First, determine what a release could break and which metric captures that consequence.

### 3.1. Technical Metrics

- **Error rate:** proportion of requests failing, timing out, or returning tracked error codes.
- **Latency:** p50/p95/p99 by endpoint and request class.
- **Throughput:** requests/second, transactions/second, or messages processed/second.
- **Saturation:** CPU, memory, thread pools, connection pools, disk I/O, network, and queue capacity.
- **Dependency:** latency/errors of databases, caches, brokers, and external APIs.
- **Stability:** restarts, crash loops, OOMs, readiness flaps, and failed probes.
- **Async processing:** queue lag, retries, DLQ, consumer backlog, and job completion duration.

### 3.2. Business Metrics

Technical metrics can stay green while business behavior breaks. Include indicators such as:

- Checkout completion rate.
- Provider-confirmed payment rate.
- Rate of orders created exactly once.
- Login success rate.
- Job completion rate within SLA.
- Count of duplicate transactions, wrong totals, or invariant violations.

Business metrics are often stricter guardrails than CPU or HTTP 200. A 200 response does not prove a transaction was processed correctly.

### 3.3. Normalizing Denominators

Do not compare raw counts when traffic volumes differ. If the candidate gets 5% of traffic and stable gets 95%, the candidate's absolute error count may naturally be lower even with a higher error rate.

Example:

| Group | Requests | Errors | Error Rate |
|---|---:|---:|---:|
| Stable | 100,000 | 100 | 0.10% |
| Candidate | 5,000 | 25 | 0.50% |

The candidate has fewer absolute errors, yet its error rate is 5 times higher. Gates should compare rates or metrics normalized by opportunity.

For metrics like DB query count, use `queries/request` or `queries/transaction` instead of total queries. For throughput, account for offered load and instance count. For queue lag, examine both publish/consume rates and current backlog.

## 4. Designing Absolute Thresholds

### 4.1. Deriving Thresholds From SLOs and Business Requirements

Suppose a service has a 99.9% availability SLO over a 30-day window. The corresponding error budget is 0.1% failed requests under the agreed SLI definition. A release gate can use a tighter or looser short-term guardrail depending on early detection goals, but its relationship to the SLO must be explainable.

Do not blindly apply a 30-day SLO as the threshold for every 1-minute window. Define the duration, sample size, and error-budget burn rate the organization tolerates during rollout.

### 4.2. Thresholds by Endpoint and Request Class

Do not use one latency threshold across all endpoints. A cache-read API has a different SLO from a payment or report-export API. Segment metrics by:

- Endpoint or operation.
- Request class/priority.
- Region/zone.
- Tenant tier or workload class where valid.
- Business outcome.

Keep the number of groups controlled to avoid excessive cardinality and hard-to-interpret comparisons.

### 4.3. Absolute Thresholds Can Be Multi-Condition

A hard guardrail can include:

- Error rate exceeding the cap in two consecutive windows.
- p99 exceeding the ceiling in at least one window with sufficient samples.
- Payment failure rate exceeding critical limits.
- Any confirmed data corruption error.
- Pod restarts or OOMs exceeding rollout allowances.

Some failures—such as data corruption, authorization bypass, or wrong transactions—should not wait two windows. For verified critical events, the action can be an immediate stop.

### 4.4. Hard Guardrail Example

```yaml
absoluteGuardrails:
  - metric: http_server_error_ratio
    scope: checkout-api
    operator: "<="
    threshold: 0.01
    window: 5m
    minRequests: 1000
    severity: critical
    action: pause-rollout
  - metric: payment_integrity_violation_total
    scope: global
    operator: "=="
    threshold: 0
    window: event
    severity: critical
    action: abort-and-page
  - metric: container_oom_kills
    scope: candidate
    operator: "<="
    threshold: 0
    window: rollout-step
    severity: high
    action: pause-rollout
```

This is an illustrative policy, not a standard Kubernetes schema. The 1% threshold and sample counts must come from real SLOs, traffic, and risk tolerance. Event-count metrics like integrity violations should be handled per event/incident rather than applying an inappropriate ratio division.

## 5. Designing Baseline-Relative Thresholds

### 5.1. Baseline Sources

Three common reference types exist:

1. **Historical baseline:** past data from the same service, choosing time slots/days with similar characteristics.
2. **Concurrent stable control:** the stable version receiving traffic simultaneously with the candidate.
3. **Expected baseline/model:** expected levels from verified workload, capacity, or forecasting models.

Concurrent stable control is especially useful for Canary because it experiences the same load weather, marketing campaigns, dependency incidents, and external factors. Historical baselines reveal overall state and trends, but can drift if traffic or configs have changed.

### 5.2. Choosing a Fair Baseline

Baseline and candidate must match in:

- Region, zone, and tenant/workload mix.
- Endpoint, request class, and payload size.
- Time of day, peak/off-peak hours, and day of week.
- Feature flags, dependency versions, and relevant configs.
- Cache hit rate, retries, traffic sources, and concurrency.
- Metric scope and client-error exclusions.

If the candidate serves only enterprise tenants while stable serves mostly small tenants, aggregate comparison can mislead. Stratify by cohort or adjust by workload.

### 5.3. Historical Baseline Is Not a Single Number

Instead of taking yesterday's single number as truth, use:

- Median across multiple equivalent time periods.
- p50/p95 of hourly distributions.
- Normal operating bands.
- Median Absolute Deviation (MAD) or other robust methods to reduce outlier impact.
- Verified seasonal/day-of-week baselines.

Avoid simple averages when data has spikes or skewed distributions. For latency, percentiles are usually better than averages; for error rates, use counts and denominators to assess uncertainty.

### 5.4. Baselines Must Be Versioned and Time-Bounded

Store baseline metadata:

- Metric definition and query/version.
- Service, region, endpoint, and cohort scope.
- Source data time range.
- Sample count and excluded data.
- Release/config version active during baseline creation.
- Creation date, owner, and next review time.
- Trust status: valid, stale, contaminated, or insufficient-data.

Never automatically update the baseline from the candidate currently under evaluation. Doing so can let regressions gradually become the "new normal." After architectural or SLO changes, intentionally revalidate the baseline.

## 6. Computing Relative Deviation

### 6.1. Relative Change

For metrics where higher values are worse, percentage change relative to baseline is:

\[
\Delta_{rel}(\%) = \frac{candidate - baseline}{baseline} \times 100
\]

For example, p95 increases from 400 ms to 480 ms:

\[
\Delta_{rel} = \frac{480-400}{400}\times100 = 20\%
\]

### 6.2. Absolute Difference

For rates, differences in percentage points are often easier to interpret:

\[
\Delta_{pp} = (candidate\_rate - baseline\_rate) \times 100
\]

In this formula, rates are stored as fractions (e.g., 0.001 = 0.10%). For instance, an error rate rising from 0.10% to 0.35% is a 0.25 percentage point increase, and also 3.5× the baseline. Both numbers carry meaning.

### 6.3. Zero or Near-Zero Baselines

Do not divide by a zero baseline; the result is undefined. With tiny baselines, ratios amplify minor changes.

Solutions:

- Use absolute differences or absolute limits.
- Set a baseline floor so ratios are only evaluated when the denominator is large enough.
- Use confidence intervals for rates when sample counts allow.
- Combine minimum event counts with per-request rates.
- For rare critical errors, handle specific events rather than waiting for ratios to stabilize.

Example: stable has 0 errors in 10,000 requests; candidate has 2 errors in 500 requests. Do not conclude the candidate is "infinitely worse"; report candidate error rate 0.4%, error count 2, and high uncertainty. Apply absolute guardrails and expand samples or investigate based on severity.

### 6.4. Do Not Apply One Formula to Every Metric

- Latency: compare matching percentiles or distributions; do not derive overall percentiles from group percentiles.
- Error rate: compare rates with denominators, percentage-point deltas, and uncertainty.
- Throughput: normalize by offered load or capacity; higher throughput can be positive if latency/errors stay healthy.
- CPU: inspect utilization alongside request rate and saturation; higher CPU can sometimes mean better efficiency if more work completes.
- Queue lag: analyze upward/downward trends, arrival rate, and service rate.
- Business success: compute over eligible transactions, excluding valid cancellations per agreed definitions.

## 7. Combining Absolute and Relative Guardrails

### 7.1. Composition Rules

A pragmatic design:

1. **Critical absolute breach:** stop immediately or pause per incident policy.
2. **Relative regression with sufficient samples:** pause candidate to verify; if regression exceeds defined severe thresholds, rollback.
3. **Warning band:** continue observing, do not promote until data suffices or stabilizes.
4. **Insufficient sample/telemetry:** Inconclusive state; never treat as Pass simply because no errors were seen yet.
5. **Recovery:** require multiple windows meeting recovery thresholds before resuming.

### 7.2. AND and OR Logic

Do not use a single AND/OR across all metrics. Group guardrails by severity:

- Hard safety guardrails: any critical violation can trigger pause/abort (OR).
- Promotion gate: all mandatory metrics must pass (AND), or an approved disposition must exist.
- Relative regression: require both a sufficiently large delta **and** minimum samples/confidence to avoid reacting to noise.
- Warning: one or more signals can require holding or baking longer.

Example: pause if error rate breaches the absolute cap **OR** an integrity violation occurs; the relative gate triggers only when candidate increases >25% over stable **AND** has at least 1,000 requests with sufficient confidence.

### 7.3. Result States

| State | Meaning | Action |
|---|---|---|
| `PASS` | All mandatory guardrails pass, sufficient data | Allow next rollout step |
| `WARNING` | Negative signal present without breaching pause conditions | Hold current step, increase observation or bake time |
| `HOLD` | Need to stop promotion to wait for stability/investigation | Do not increase traffic; keep candidate at current share or reduce per policy |
| `FAIL` | Hard guardrail violated or severe regression confirmed | Abort/rollback per runbook |
| `INCONCLUSIVE` | Insufficient samples, telemetry, or valid baseline | Do not promote; gather more data or fix observability |

Do not conflate `HOLD` with `FAIL`. Hold maintains a safe state while collecting evidence; Fail concludes the release does not meet criteria.

## 8. Time Windows and Sample Sizes

### 8.1. Choosing Windows by Failure Emergence Speed

Windows that are too short overreact to noisy bursts; windows that are too long slow detection and expand blast radius. Choose windows by:

- Request/transaction rate.
- Metric pipeline latency.
- Time needed for failures to manifest.
- Time required to rollback or halt promotion.
- Severity and reversibility of the change.

Multiple windows can be combined: short windows to catch severe spikes, long windows to confirm trends. Never wait out a long window if critical data/security errors occur.

### 8.2. Minimum Sample Size

A rate computed over 20 requests lacks the reliability of one over 20,000 requests. Set minimum samples per metric and cohort. When samples are insufficient:

- Keep candidate traffic low or wait longer.
- Use synthetic tests or controlled test traffic where appropriate.
- Never treat zero errors on a handful of requests as proof of quality.
- Do not increase traffic solely to hit sample targets faster if risks are unverified.

### 8.3. Confidence Intervals

For success/failure proportions, use binomial confidence intervals such as the Wilson interval instead of point estimates alone. For latency, use bootstrapping or methods suited to the distribution and sampling approach.

A gate can require the candidate error rate's upper confidence bound not to exceed the hard cap, or the lower bound of business success not to drop below the floor. Choose confidence levels and methods based on risk, number of checks, and team statistical capability.

Do not interpret "no statistically significant difference" as "the two versions are equivalent." With small samples, the result may simply reflect insufficient data.

### 8.4. Multiple Metrics and False Alarms

Checking hundreds of metrics every minute increases the chance that at least one fluctuates abnormally. Reduce false alarms by:

- Choosing a small set of guardrails tied to real risks.
- Tiering into critical/warning/diagnostic.
- Combining related signals rather than demanding every single metric stay green.
- Using consecutive windows or hysteresis for noisy metrics.
- Evaluating metrics by causal relationship and release exposure.

Do not drop an important metric merely because it makes gates harder to pass. If a metric is unreliable or unowned, fix instrumentation before using it as a hard gate.

## 9. Building and Maintaining Baselines

### 9.1. Historical Baseline Workflow

1. Define the metric definition, unit, and cohort.
2. Select a representative data range covering weekdays/weekends and necessary seasonality.
3. Exclude known incidents, maintenance, and contaminating releases; document exclusion rules.
4. Compute appropriate medians/quantiles or normal bands.
5. Record sample counts, dispersion, and confidence.
6. Compare the baseline against SLOs and capacity limits; a baseline must not normalize a state already violating SLOs.
7. Review with the service owner and version the baseline.

### 9.2. Contaminated Baselines

Do not use as a baseline if:

- Unresolved incidents are active.
- The stable version is currently degraded.
- Metric definitions changed between periods.
- Traffic mix or routing shifted sharply.
- Unmatched marketing campaigns, batches, or maintenance occurred.
- Telemetry was lost or sampling was inconsistent.

If a baseline is contaminated, switch to another verified reference source or set the gate to Inconclusive/Hold. Never automatically adopt the candidate as the new baseline.

### 9.3. Concurrent Stable Control

In Canary deployments, a concurrently running stable cohort is usually a good control. For fair comparisons:

- Route traffic with proper stratification or randomization.
- Ensure candidate and stable receive similar request mixes.
- Compare within the same region/tenant class and time window.
- Watch for spillover from cache warm-up or shared dependencies.
- Do not let the candidate exhaust shared resources, degrade stable, and then conclude both groups look identical.

If candidate and stable share a database/cache, a regression can impact both. Use per-operation/per-version metrics, independent controls, or supplemental baselines to detect spillover.

### 9.4. Time-of-Day Baselines

For seasonal traffic, comparing Monday 09:00 with Sunday 03:00 is unfair. You can use hour-of-week baselines or the same time slot from prior weeks, but check long-term trends and product changes.

Time-based baselines are reference tools, not a guarantee that last week's state is desirable. Always cross-check against SLOs and capacity limits.

## 10. Applying Gates in Progressive Delivery

### 10.1. Before Deployment

Pre-deployment gates can verify:

- Artifact provenance, signature, scan, and version.
- Unit/integration/contract tests.
- Schema/API compatibility.
- Migration plan, backup, and rollback compatibility.
- Config/secret readiness and capacity.
- Baseline availability and telemetry freshness.

These are static or preflight gates; they do not replace runtime health gates.

### 10.2. At Each Canary Step

At each traffic level:

1. Wait for the candidate to receive enough sample requests/transactions.
2. Wait for the metric pipeline to finish ingestion and cover the full window.
3. Evaluate absolute guardrails.
4. Compare candidate against concurrent stable and appropriate historical baselines.
5. Check business metrics, dependency saturation, and side effects.
6. Decide Pass/Warning/Hold/Fail/Inconclusive.
7. Increase traffic only when the gate passes.

Do not promote merely because bake time expired if minimum samples have not been reached.

### 10.3. Rolling Update

Rolling Updates can run stable and candidate simultaneously inside one Deployment. Attach version labels to metrics and separate old/new Pods. Without version separation, aggregates can mask errors occurring only on new Pods.

Absolute gates can cover the entire service to protect SLOs; relative gates compare the new Pod cohort against the old cohort if traffic and workloads are comparable. Monitor capacity, because terminating old Pods too quickly can spike load on new Pods.

### 10.4. Blue-Green

Blue-Green can provide a clearer control group if Blue continues serving traffic while Green is validated. However, shared databases or dependencies can still cause spillover. Gates must separate Green-induced errors from shared dependency failures.

After cutover, maintain a rollback window and keep checking absolute SLOs. Do not treat a successful cutover as the end of observation.

### 10.5. Recreate

Recreate offers little overlap between stable and candidate, making direct baseline-relative comparison harder. Use historical baselines, synthetic checks, and absolute thresholds. Strengthen pre-deployment tests, backup/restore checks, and immediate smoke tests once the service returns.

### 10.6. Strategy and Baseline Summary Table

| Strategy | Suitable Baseline Source | Key Considerations |
|---|---|---|
| Recreate | Historical + absolute SLO | No concurrent control; requires pre/post comparison and downtime guardrails |
| Rolling Update | Old vs. new Pod cohort + SLO | Metrics must carry version labels; cohorts shift over time |
| Blue-Green | Blue as pre-cutover control + historical | Shared dependencies can affect both colors |
| Canary | Concurrent stable control + historical | Requires minimum samples, matching traffic mix, and spillover checks |

## 11. SLOs and Error-Budget Burn Rate

### 11.1. Calculating Burn Rate

If the availability SLO is \(S\), the allowed error rate is:

\[
E = 1 - S
\]

Burn rate is the observed error rate divided by the allowed error rate:

\[
BurnRate = \frac{ObservedErrorRate}{AllowedErrorRate}
\]

For example, a 99.9% SLO allows a 0.1% error rate. If an observation window sees a 1% error rate, the burn rate is 10× the normal budget consumption rate.

Burn rate helps compare error-budget consumption across windows, but does not by itself tell whether the cause is the release or an external dependency. Combine it with candidate/stable comparisons and release markers.

### 11.2. Using Multiple Windows

You can combine:

- Short windows to catch severe regressions fast.
- Long windows to avoid reacting to brief spikes and to assess sustained impact.
- Minimum request counts to avoid deciding on tiny samples.

Do not copy another service's multi-window alerts without adjusting for traffic, SLO, and detection delay. Payment APIs and batch workers have different profiles.

### 11.3. Error Budgets Do Not Replace Hard Safety Gates

An integrity or security incident might affect only a single transaction and consume very little availability budget. You must still stop the release immediately if data or security policies are breached. Error budgets measure one quality dimension, not all risks.

## 12. Worked Canary Gate Calculation Example

Suppose `checkout-api` deploys a candidate at 5% traffic for 10 minutes. The figures below are illustrative:

| Metric | Stable | Candidate | Absolute Limit | Relative Policy |
|---|---:|---:|---:|---|
| Request count | 80,000 | 4,500 | Minimum 1,000 candidate requests | Sufficient samples required before promotion |
| Error rate | 0.10% | 0.40% | ≤ 1.00% | Increase ≤ 0.20 percentage points and within ratio policy |
| p95 latency | 420 ms | 510 ms | ≤ 800 ms | Increase ≤ 20% |
| Payment success | 99.7% | 99.1% | ≥ 99.0% | Drop ≤ 0.3 percentage points |
| DB queries/request | 2.0 | 2.8 | DB capacity ceiling | Increase ≤ 25% |

Evaluation:

- Candidate error rate (0.40%) is still below the 1.00% absolute limit, yet it increased by 0.30 percentage points over stable (4×). Relative policy is violated.
- p95 increased by ~21.4%, breaching the 20% relative threshold while staying under the 800 ms absolute limit.
- Payment success dropped 0.6 percentage points and sits only 0.1 points above the absolute floor; check confidence and transaction count before concluding.
- DB queries/request jumped 40%, exceeding the 25% relative limit; this likely explains the latency increase.

The appropriate result is `HOLD` or `FAIL` depending on defined severity and confidence; do not promote merely because absolute limits have not been breached. Investigate query amplification, hold traffic at 5% or revert to stable per policy. If the relative regression is confirmed with user impact, roll back the candidate.

## 13. Example Combined Absolute and Baseline Policy

Conceptual YAML for a release orchestrator:

```yaml
qualityGate:
  evaluation:
    window: 10m
    consecutiveWindows: 2
    minimumCandidateRequests: 1000
    minimumStableRequests: 10000
    insufficientDataAction: hold
  absolute:
    errorRateMax: 0.01
    p99LatencyMaxMs: 800
    paymentSuccessMin: 0.99
    integrityViolationsMax: 0
  relative:
    compareAgainst: concurrent-stable
    errorRateMaxIncreasePercentagePoints: 0.20
    errorRateMaxRatio: 2.0
    ratioBaselineFloor: 0.0005
    errorRateCombine: any
    p95LatencyMaxIncreasePercent: 20
    dbQueriesPerRequestMaxIncreasePercent: 25
    paymentSuccessMaxDecreasePercentagePoints: 0.30
  decisions:
    criticalAbsoluteBreach: fail
    relativeBreach: hold
    allRequiredGatesPass: promote
    recoveryWindows: 3
```

This is an illustrative configuration, not a standard schema. `errorRateMax` and `paymentSuccessMin` are fractional ratios (0.01 = 1%); `errorRateMaxIncreasePercentagePoints` and `paymentSuccessMaxDecreasePercentagePoints` are percentage points (0.20 = 0.20 percentage points, equivalent to 0.002 as a fraction). `errorRateCombine: any` means exceeding either the percentage-point delta **or** the ratio threshold triggers a regression; ratio is evaluated only once stable reaches `ratioBaselineFloor`, below which percentage-point delta, absolute cap, and confidence apply. Confidence calculations, metric queries, and cohort scopes must be clearly defined. For integrity violations, production policies should stop immediately per event rather than waiting two windows.

### 13.1. Evaluation Logic Example

```text
evaluate(candidate, stable, baseline, policy):
    if critical_integrity_or_security_event(candidate):
        return FAIL

    if telemetry_missing_or_stale(candidate, stable):
        return INCONCLUSIVE

    if sample_count(candidate) < policy.minimumCandidateRequests:
        return INCONCLUSIVE

    if sample_count(stable) < policy.minimumStableRequests:
        return INCONCLUSIVE

    if violates_absolute_hard_limit(candidate, policy.absolute):
        return FAIL

    if baseline_is_invalid_or_unmatched(stable, baseline):
        return HOLD

    if relative_regression_exceeds_policy(candidate, stable, policy.relative):
        return HOLD

    if all_required_metrics_pass(candidate, stable, policy):
        return PASS

    return WARNING
```

This pseudocode only shows precedence. Production implementations must handle confidence intervals, multiple windows, metric direction, cohort matching, event deduplication, and decision audits.

## 14. Common Threshold Design Mistakes

### 14.1. Using Absolute Limits Only

Candidate error rate jumps from 0.05% to 0.8%, while the hard cap is 1%. The gate passes even though quality degraded 16×. Add relative comparisons to catch regressions early.

### 14.2. Using Relative Percentages Only

A zero or near-zero baseline error rate makes ratios undefined or exaggerated. Combine absolute differences, event counts, confidence, and hard caps.

### 14.3. Degraded Baselines

Matching stable does not mean the system is healthy. Absolute SLO/capacity gates must still protect users and prevent a release from "passing" just because stable is also failing.

### 14.4. Comparing Mismatched Cohorts

Candidate receives light traffic while stable receives heavy requests, or the candidate runs in a different region. Stratify by request class/region and check traffic mix.

### 14.5. Omitting Minimum Samples

A handful of successful requests does not prove safety. Return Inconclusive and hold the rollout at its current level.

### 14.6. Using Average Latency Instead of Percentiles

Averages hide tail latency. Track p95/p99 and distributions, and ensure histograms have adequate bucket resolution and sample counts.

### 14.7. Missing Recovery Hysteresis

Gates flip rapidly between Pass and Fail when metrics oscillate near a threshold. Use separate recovery thresholds, consecutive windows, and cooldowns.

### 14.8. Self-Updating Baselines From Candidates

If the system updates the baseline during rollout, a candidate can gradually worsen the baseline and pass itself. Freeze baselines during campaigns and review updates post-release.

### 14.9. Aggregates Masking Failing Cohorts

A small region or tenant may suffer a severe regression while the fleet-wide aggregate looks fine. Track critical cohorts/regions and enforce hard guardrails at the proper scope.

## 15. Operating Gates: Pause, Rollback, and Resume

### 15.1. Pause

Pause when:

- Relative regression exceeds thresholds with sufficient samples.
- Baseline or telemetry is no longer trustworthy.
- Warning metrics persist across multiple windows.
- Candidate drives saturation up rapidly without yet breaching hard limits.

Pausing halts promotion and stops blast-radius expansion during investigation. It does not necessarily require terminating running workloads.

### 15.2. Rollback

Rollback when:

- Hard absolute guardrails are breached.
- Severe regression is confirmed.
- Integrity/security or business invariant violations occur.
- Candidate consumes error budget beyond policy and traffic cannot be safely reduced.

Before rolling back, verify schema/data compatibility, side effects, and readability of emitted messages. Gate metrics do not replace a rollback plan.

### 15.3. Resume

Resume when:

- Root cause is identified or risk is proven resolved.
- Baselines and telemetry are valid.
- Metrics meet recovery thresholds across the required number of windows.
- Dependencies/capacity/backlogs have stabilized.
- Owner or release authority approves if required by policy.

Do not resume merely because a single data point returned to normal. Ramp traffic from a small step, re-bake, and keep evaluating.

### 15.4. Decision Audits

Each decision must record:

- Campaign/release ID, artifact digest, and rollout step.
- Metric/query version, window, sample count, and cohort.
- Absolute threshold, baseline value, and relative delta.
- Confidence/uncertainty or reason for insufficient samples.
- Decision, reason code, timestamp, and human/automated actor.
- Action taken: promote, hold, pause, rollback, or resume.

Audits explain why a release proceeded or stopped and help tune thresholds after incidents.

## 16. Hands-On Lab: Building a Canary Quality Gate

Perform in staging using a simulated service with stable and candidate. Do not apply experimental thresholds to production.

1. **Select SLIs/SLOs.** Pick error rate, p95/p99, business success, and one saturation metric; specify units, denominators, and SLOs.
2. **Create a historical baseline.** Pull data from multiple equivalent time slots, exclude known incidents/maintenance, and record sample counts.
3. **Set up stable control.** Route most traffic to stable and a small share to candidate concurrently; stratify by region/request class.
4. **Set absolute guardrails.** Define hard caps/floors from SLOs, business risk, and capacity.
5. **Set relative guardrails.** Choose maximum gain/drop relative to stable, combining percentage points and ratios where suitable.
6. **Set minimum samples.** Choose minimum requests/transactions and handling for insufficient data.
7. **Simulate zero baseline.** Give stable zero errors and candidate a few errors; verify the gate avoids infinite ratios and uses absolute rate/count/confidence.
8. **Simulate regression below hard cap.** Make candidate worse than stable yet under absolute limits; verify the relative gate produces Hold.
9. **Simulate hard breach.** Exceed an absolute cap or emit an integrity event; verify the gate Fails/Pauses per policy.
10. **Simulate missing telemetry.** Make metrics stale or drop samples below minimum; verify Inconclusive status and no promotion.
11. **Simulate recovery.** Restore metrics and verify sufficient recovery windows are required before resuming.
12. **Rehearse rollback.** Check app/schema/data compatibility, action audits, and post-rollback metrics.
13. **Report.** Record baseline version, thresholds, sample counts, decisions, detection time, and blast radius.

Results table:

| Metric | Baseline/Stable | Candidate | Threshold | Decision |
|---|---:|---:|---:|---|
| Error rate | … | … | Absolute + relative | … |
| p95/p99 latency | … | … | Absolute + relative | … |
| Business success | … | … | Floor + delta | … |
| Saturation | … | … | Capacity ceiling | … |
| Request/transaction sample | … | … | Minimum sample | … |
| Baseline age/validity | … | … | Freshness policy | … |
| Confidence/uncertainty | … | … | Confidence policy | … |
| Consecutive windows | … | … | Evaluation policy | … |
| Gate state | … | … | Pass/Hold/Fail/Inconclusive | … |
| Action and audit ID | … | … | Decision record | … |

**Completion criteria:** learners build a gate with hard absolute limits and baseline-relative comparisons; explain how to handle zero baselines, small samples, and degraded baselines; distinguish Hold from Fail; and prove rollouts promote only when metrics, cohorts, and telemetry are trustworthy.

## 17. Checklist for Designing Absolute and Baseline-Relative Thresholds

- [ ] Every metric has a definition, unit, denominator, direction, and owner.
- [ ] Hard absolute thresholds derive from SLOs, business risk, or capacity.
- [ ] Relative thresholds specify baseline source and matched cohorts.
- [ ] Historical baselines cover required seasonality and exclude known incidents.
- [ ] Baselines carry version, sample count, freshness, and validity status.
- [ ] Baselines are never updated from the candidate under evaluation.
- [ ] Error rates are normalized by requests/transactions; raw counts are not compared across unequal traffic.
- [ ] Zero/near-zero baselines have fallback policies using absolute difference/count/confidence.
- [ ] Latency uses appropriate percentiles/distributions, not just averages.
- [ ] Minimum samples and an Inconclusive state exist.
- [ ] Evaluation windows, consecutive windows, and recovery hysteresis exist.
- [ ] Critical hard breaches have clear actions; warnings do not automatically trigger rollbacks.
- [ ] Promotion requires all mandatory gates to pass.
- [ ] Relative regressions are evaluated alongside confidence and traffic mix.
- [ ] Gates track business metrics, dependencies, and saturation beyond HTTP health.
- [ ] Decision audits and release markers exist for investigation.
- [ ] Hold, Fail, Inconclusive, Rollback, and Resume have been rehearsed.

**Operational principle:** absolute thresholds protect minimum quality limits; baseline-relative thresholds detect release-induced degradation. Use both with fair cohorts, sufficient samples, and explicit Inconclusive states. Promote only when hard guardrails pass, regressions stay within limits, and observational data is trustworthy.
