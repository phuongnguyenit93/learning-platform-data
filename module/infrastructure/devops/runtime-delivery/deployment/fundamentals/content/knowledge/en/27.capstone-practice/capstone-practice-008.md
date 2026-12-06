# Setting Observation Thresholds to Proceed or Halt a Canary

A canary release is only safe when the team knows upfront which signals allow traffic expansion, which require holding the current percentage, and which force a halt or rollback. Making gut decisions by glancing at a dashboard can create false confidence from a few successful requests; conversely, a brief warm-up spike might cause a team to roll back a healthy release.

This capstone puts learners in the role of the release team in **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. The task is to deploy a new version of a checkout service, observe by cohort, apply pre-defined thresholds, and make data-backed decisions. Learners will establish baselines, define metrics, choose sample sizes and observation windows, analyze traffic windows, and decide **proceed**, **hold**, or **rollback**.

The exercise uses illustrative numbers. These thresholds are not universal standards; in real environments, service owners must calibrate them to SLOs, severity, traffic, data contracts, and recoverability.

## 1. Capstone Context

A team is releasing `checkout-api` from version 3.8.4 to 3.9.0. The new version changes inventory check logic, optimizes order queries, and updates the payment provider call flow. The release passed unit tests, integration tests, staging smoke tests, and security scans.

Production is running steadily. The team selects canary to expose the new version to a small traffic share, observe real behavior, and then expand.

### System Scenario

| Attribute | Assumed Value |
|---|---|
| Service | checkout-api |
| Stable version | 3.8.4 |
| Canary version | 3.9.0 |
| Artifact | OCI image pinned by digest |
| Environment | Production |
| Region | region-a |
| Rollout strategy | Traffic-weighted canary |
| Data store | Current production database |
| Critical dependencies | Payment provider, inventory service, order database |
| Release owner | Checkout service team |
| Decision owner | Release/incident authority per policy |

Canary and control receive production traffic simultaneously over the same period. Canary runs 3.9.0; control continues running 3.8.4. Both groups must be compared on identical request types and time windows.

### Practice Objectives

By the end of this exercise, learners must be able to:

1. Establish an appropriate baseline and control group.
2. Define metrics with clear numerators, denominators, units, and data sources.
3. Choose absolute and relative thresholds.
4. Select observation windows and minimum sample sizes.
5. Distinguish **pass**, **hold**, and **fail** when data is insufficient.
6. Analyze technical metrics and business guardrails by version/cohort.
7. Make proceed, hold, or rollback decisions.
8. Record rationale, evidence, owners, and post-decision verification steps.

## 2. Practice Rules

In this capstone, learners must follow these rules:

- Thresholds and gates are locked before viewing canary results.
- Compare only eligible requests with identical definitions and traffic types.
- Never mix synthetic traffic into real-user business metrics.
- Never expand traffic when telemetry is stale or samples are insufficient.
- Never treat "no errors seen" as pass evidence when metrics lack data.
- Severe data, security, or transaction incidents are handled immediately without waiting for sample size.
- Every decision must cite metrics, window, sample count, and owner.
- Never change thresholds after seeing results solely to justify continuing a rollout.

Three operational outcomes are used in this practice:

| State | Meaning | Action |
|---|---|---|
| **PROCEED** | Sufficient data and all guardrails pass | Advance to the next traffic stage |
| **HOLD** | Insufficient evidence or warning requiring investigation | Keep current percentage, collect more data |
| **ROLLBACK** | Guardrail breached or severe incident occurred | Stop canary and restore stable version per runbook |

HOLD is a valid decision. Teams are not forced to pick pass or rollback when evidence is incomplete.

## 3. Designing Rollout Stages

The team uses the following traffic steps:

| Stage | Traffic to v3.9.0 | Objective |
|---|---:|---|
| Canary 1 | 5% | Detect startup errors, request failures, and obvious regressions |
| Canary 2 | 15% | Confirm behavior at higher traffic volume |
| Canary 3 | 30% | Test capacity and dependencies under heavier load |
| Canary 4 | 50% | Verify load balancing and business outcomes |
| Full rollout | 100% | Complete promotion and post-release monitoring |

Remaining traffic stays on version 3.8.4. Each stage expands only after the current stage's gates pass.

### Why Increase Incrementally?

As canary traffic grows, potential user impact also grows. Small steps catch bugs with bounded blast radius. However, traffic that is too low may not yield enough samples to evaluate rare metrics or business conversion.

Do not pick percentages as arbitrary fixed numbers. Factor in total traffic, transaction rates, cohort representativeness, capacity, and change risk.

### Stage Transition Conditions

A stage is eligible for PROCEED only when:

- Minimum observation duration is met.
- Minimum sample size is met for mandatory metrics.
- Telemetry is fresh and complete.
- No hard-stop event occurred.
- No sustained warning breaches policy.
- Business outcomes have had enough time to mature.
- Sites and dependencies retain capacity.
- Release owner confirms required checkpoints.

## 4. Establishing Baseline and Control Group

Before releasing, the team captures baseline data from version 3.8.4 during periods with comparable request mixes. While canary runs, the control group stays on 3.8.4 to reflect shared fluctuations such as traffic peaks or payment provider slowdowns.

### Illustrative Baseline

| Metric | Baseline v3.8.4 | Purpose |
|---|---:|---|
| 5xx error rate | 0.30% | Reliability |
| p95 latency | 280 ms | Tail latency experience |
| p99 latency | 650 ms | Slowest requests |
| Payment success rate | 98.5% | Business outcome |
| Duplicate charge | 0 verified | Data/financial safety |
| Startup failure | 0 | Runtime health |
| Inventory mismatch | 0 verified | Data integrity |

Baseline is a reference point, not the sole threshold. For example, an error rate rising from 0.30% to 0.80% might still sit below the system's overall SLO limit yet represent a major regression relative to control.

### Choosing the Baseline Period

Baseline should cover:

- Time windows with comparable traffic volume.
- Critical endpoints and request classes.
- Regions/tenants with distinct behavior.
- Related background tasks and callbacks.
- Days with similar business cycles if the service has seasonality.

Do not use an anomalous 5-minute snippet as a baseline. If traffic recently spiked or a dependency just had an incident, mark it and pick a cleaner reference period.

### Comparing Equivalent Cohorts

If canary receives more complex requests than control, its error rate may appear higher even without a code bug. Stratify by endpoint, payment method, region, or request class when groups behave differently.

Avoid putting user IDs, order IDs, or high-cardinality values into metric labels. Use controlled traces or logs for detailed investigation.

## 5. Defining Metrics Before Setting Thresholds

Every metric needs an explicit definition. Examples:

### Error Rate

~~~text
error_rate = failed_eligible_requests / total_eligible_requests * 100
~~~

Here, failed requests include requests ending in 5xx or timing out after the retry policy. Deliberately canceled client requests and internal health checks are excluded from the denominator.

### p95 Latency

p95 is the value at or below which 95% of requests fall. It is a percentile of the request distribution, not mean latency.

For fair comparison, canary and control must share the same:

- Measurement unit.
- Latency start/end boundaries.
- Request filters.
- Aggregation interval.
- Retry handling rules.
- Telemetry source and histogram buckets.

### Payment Success Rate

~~~text
payment_success_rate =
  successful_eligible_payment_attempts
  / matured_eligible_payment_attempts * 100
~~~

Count only payment attempts whose outcomes have matured. A pending payment is not yet a failure if the business flow allows delayed callbacks.

### Duplicate Charge

This is a safety event. Even a single verified duplicate charge is a severe incident, regardless of how large total transaction volume is or how small the overall ratio appears.

Never downplay a financial or data integrity failure simply because the denominator is large.

## 6. Setting Canary Thresholds

The team combines absolute thresholds, relative deltas against control, and immediate critical conditions.

### Hard-Stop Thresholds

The following conditions trigger immediate canary halt and rollback evaluation:

| Metric/Event | Hard-Stop Condition | Sample Requirement |
|---|---|---|
| Duplicate charge | At least one verified event | Do not wait for sample |
| Data corruption or unauthorized access | Credible evidence present | Do not wait for sample |
| 5xx error rate | 1.00% or higher in a 5-minute window | At least 5,000 eligible requests |
| p95 latency | Above 450 ms in a 5-minute window | At least 2,000 eligible requests |
| Payment success | Drop of 1.0 percentage point or more vs control | At least 3,500 matured attempts per group |

These thresholds are hypothetical policies for this exercise. On severe incidents, the team stops impact first and investigates afterward, without delaying for sample size.

### Warning Thresholds

A warning window requires moving the rollout to HOLD to investigate:

| Metric | Warning Condition |
|---|---|
| 5xx error rate | At least 0.30 percentage points higher than control, or > 50% relative increase |
| p95 latency | At least 20% higher than control |
| Payment success | At least 0.50 percentage points lower than control once samples mature |
| Telemetry freshness | Data delayed more than 2 minutes |
| Missing metric | A required metric lacks data or suffers ingestion failure |

If the same measurable warning on reliability, latency, or payments appears across two consecutive 5-minute windows, the team must stop the stage and roll back per the exercise policy. Stale or missing telemetry keeps the gate on HOLD and escalates until data recovers; never automatically treat missing data as a measured regression. If a warning clears yet sample size or the business window is incomplete, remain on HOLD until adequate evidence arrives.

### PROCEED Conditions

A stage can PROCEED when all hold simultaneously:

- Zero hard-stop events.
- No warning persisting across two consecutive windows.
- Error rate, latency, and payment outcomes remain within guardrails.
- Minimum duration and sample sizes are met.
- Telemetry freshness is within 2 minutes.
- All critical segments report data.
- No saturation signs in database, cache, or payment provider.
- Smoke tests and business verification pass.

Never average good metrics against bad metrics to hide a breached guardrail. A failing safety metric cannot be offset by low CPU or healthy mean latency.

## 7. Selecting Observation Windows and Minimum Sample Sizes

The team uses two window layers:

- **Technical window:** fixed 5-minute window monitoring error rate, latency, startup, and saturation.
- **Business window:** at least 30 minutes, or long enough for payment callbacks to mature.

Each stage requires at least 15 minutes of observation for technical gates. Business gates may run longer if callbacks or settlements arrive slowly.

In the datasets below, technical metrics reflect the most recent fixed 5-minute window. Payment success and matured payment attempts reflect the 30-minute business window ending at the respective checkpoint; do not interpret them as numbers generated solely within that 5-minute technical window.

### Minimum Sample Policy

| Metric | Minimum Sample for Decision |
|---|---:|
| 5xx error rate | 5,000 requests in a 5-minute window for hard-stop evaluation |
| Warning error-rate comparison | 2,000 requests per group per window |
| p95 latency | 2,000 requests per group per window |
| p99 latency | 10,000 requests per group during the stage |
| Payment success | 3,500 matured attempts per group |
| Duplicate charge | Verified event, no minimum sample required |

This is a minimum policy for the exercise, not a universal statistical guarantee. Actual sample sizes must be calibrated to baseline, minimum detectable effect, power, alpha, traffic clustering, and metric computation.

### Why Are Sufficient Samples Necessary?

At low error rates, a handful of requests can swing percentages wildly. For p99, with only 1,000 requests, just 10 requests sit in the slowest 1%; results become highly sensitive to a few outliers.

For a 98.5% baseline payment success rate, detecting a ~1 percentage point drop between two groups with alpha 5% and ~80% power roughly estimates to ~3,000 attempts per group. The exercise chooses 3,500 for headroom. This is a planning figure; real experiments should use statistical tools and reviewed assumptions.

### Sample Size and Duration Are Two Separate Conditions

Waiting 15 minutes does not guarantee enough requests. Reaching enough requests does not guarantee callbacks or batch jobs have finished.

The gate can be expressed as:

~~~text
duration >= minimum_duration
AND canary_requests >= minimum_request_count
AND control_requests >= minimum_request_count
AND matured_payment_attempts >= minimum_payment_sample
AND telemetry_lag <= 2 minutes
AND required_segments_present == true
~~~

If any condition fails, the result is HOLD / INSUFFICIENT_EVIDENCE.

## 8. Building the Gate Decision Table

A solid gate clearly defines inputs, conditions, and actions.

| Gate | Required Data | Pass | Hold | Fail |
|---|---|---|---|---|
| Startup | Pod state, restarts, readiness | All canary replicas Ready | Telemetry/state incomplete | Repeated startup failures |
| Reliability | 5xx, timeouts, request count | Within guardrails | One warning window | Hard stop or sustained warning |
| Latency | p95/p99, sample count | Within guardrails | Insufficient samples or one warning | Hard stop or sustained warning |
| Payment | Success rate, matured attempts | Within guardrails | Callbacks/samples insufficient | Hard stop or sustained warning |
| Data safety | Duplicates, mismatches, audits | Zero incidents | Incomplete reconciliation | Verified severe event |
| Capacity | CPU, memory, DB pool, queue | Headroom available | Stale metrics | Service-impacting saturation |

Never mark PASS when metrics lack data. UNKNOWN, STALE, and INSUFFICIENT_EVIDENCE must hold the stage.

### Priority Order When Gates Conflict

1. Safety/security/data integrity.
2. Reliability and availability.
3. Business outcomes.
4. Latency and capacity.
5. Diagnostic metrics.

A lower-priority metric can never override a hard stop in a higher-priority group.

## 9. Preparing Telemetry and Dashboards

Capstone dashboards must display at minimum:

- Release ID and artifact digest.
- Version and canary traffic percentage.
- Request counts for canary and control.
- Error count, error rate, and delta.
- p95/p99 latency by cohort.
- Matured payment attempts and success rate.
- Duplicate charge/data integrity events.
- Readiness, restarts, and startup duration.
- Database connection wait, provider timeouts, and queue lag.
- Telemetry freshness.
- Current observation window and gate status.

### Watch Out for Data Freshness

A dashboard might show green numbers while the latest data is 10 minutes stale. In that case, the stage lacks evidence to proceed.

Every panel must show timestamps or ingestion lag. If the metric pipeline breaks, hold the current traffic percentage and restore observability before expanding.

### Separating Real and Synthetic Metrics

Synthetic transactions help verify endpoints and technical paths, yet must never be added into real-user payment conversion or business success metrics. Label synthetic sources separately.

## 10. Practice: Locking Policy Before Viewing Data

Before reading canary results, learners must fill out a decision record containing:

| Field | Value to Define |
|---|---|
| Service/release | checkout-api / 3.9.0 |
| Control | 3.8.4 |
| Canary stages | 5%, 15%, 30%, 50%, 100% |
| Technical window | Fixed 5 minutes |
| Minimum stage duration | 15 minutes |
| Business window | At least 30 minutes and matured callbacks |
| Request sample | 5,000 for hard-stop; 2,000 per group for warning comparison |
| p95 sample | 2,000 requests per group |
| p99 sample | 10,000 requests per group per stage |
| Payment sample | 3,500 matured attempts per group |
| Data safety | One verified duplicate charge is a hard stop |
| Telemetry freshness | At most 2 minutes |
| Decision states | Proceed / Hold / Rollback |

Do not alter policy after viewing the dataset. If the initial policy proves flawed, document the issue, stop the stage, and create a reviewed policy revision.

## 11. Dataset A: Canary Shows Signs of Regression

The team begins the 5% stage. After the first 5 minutes, the dashboard shows:

| Metric | Canary v3.9.0 | Control v3.8.4 |
|---|---:|---:|
| Eligible requests | 5,000 | 95,000 |
| 5xx errors | 45 | 285 |
| Error rate | 0.90% | 0.30% |
| p95 latency | 390 ms | 280 ms |
| Payment success | 98.2% | 98.5% |
| Matured payment attempts | 3,600 | 3,600 |
| Verified duplicate charges | 0 | 0 |
| Telemetry lag | 45 seconds | 45 seconds |

### First-Window Calculations

Canary error rate:

~~~text
45 / 5,000 * 100 = 0.90%
~~~

Control error rate:

~~~text
285 / 95,000 * 100 = 0.30%
~~~

Absolute difference:

~~~text
0.90% - 0.30% = 0.60 percentage points
~~~

Relative increase vs control:

~~~text
(0.90 - 0.30) / 0.30 * 100 = 200%
~~~

Relative p95 increase:

~~~text
(390 - 280) / 280 * 100 ≈ 39.3%
~~~

Payment success dropped 0.3 percentage points vs control.

### Decision After First Window

- Error-rate delta exceeds the 0.30 percentage point warning threshold.
- p95 is more than 20% higher than control.
- Payment success dropped 0.3 percentage points, below the 0.50 warning threshold.
- Zero verified duplicate charges.
- Telemetry is fresh and technical window sample requirements are met.

**Decision: HOLD at 5%.**

Do not expand to 15%. Keep the current split, inspect traces, endpoints, and dependencies. Gather the next window per policy. Do not delete Pods or bulk-restart before saving evidence.

## 12. Dataset A: Second Window

While holding canary at 5%, the next 5-minute window records:

| Metric | Canary v3.9.0 | Control v3.8.4 |
|---|---:|---:|
| Eligible requests | 5,000 | 95,000 |
| 5xx errors | 44 | 295 |
| Error rate | 0.88% | 0.31% |
| p95 latency | 410 ms | 285 ms |
| Payment success | 97.9% | 98.5% |
| Matured payment attempts | 3,700 | 3,700 |
| Verified duplicate charges | 0 | 0 |
| Telemetry lag | 50 seconds | 50 seconds |

### Second-Window Calculations

Error-rate delta:

~~~text
0.88% - 0.31% = 0.57 percentage points
~~~

Relative increase:

~~~text
(0.88 - 0.31) / 0.31 * 100 ≈ 183.9%
~~~

Relative p95 increase:

~~~text
(410 - 285) / 285 * 100 ≈ 43.9%
~~~

Payment success dropped 0.6 percentage points vs control.

### Evaluating Two Consecutive Windows

Error-rate warning appeared in both windows:

- Window 1: delta +0.60 percentage points.
- Window 2: delta +0.57 percentage points.

p95 warning also appeared in both windows:

- Window 1: +39.3%.
- Window 2: +43.9%.

Payment success dropped 0.6 percentage points with matured samples exceeding the 3,500 per-group minimum. This drop is an additional warning.

Absolute hard stops of 1.00% error rate or p95 > 450 ms were not breached in this dataset. However, the pre-defined policy mandates rollback when technical warnings persist for two consecutive windows.

**Decision: ROLLBACK canary v3.9.0.**

Rationale: two technical guardrails degraded continuously relative to control and payment success also dropped. Do not wait until error rate tops 1% or p95 crosses 450 ms to stop.

### Immediate Actions

1. Keep rollout halted.
2. Save release ID, digest, dashboard snapshots, traces, and redacted logs.
3. Execute the verified rollback runbook.
4. Route canary traffic back to 3.8.4.
5. Verify runtime digest and readiness.
6. Run safe smoke tests.
7. Monitor error rate, latency, and payment success post-rollback.
8. Inspect payment attempts during the canary window and reconcile if needed.
9. Open an investigation into root causes in 3.9.0.

## 13. Post-Rollback Investigation

Rollback restores the stable version yet does not explain the regression. Keep hypotheses separate from evidence.

Hypotheses to test:

- New inventory query increased database wait times.
- Connection pool configured too low.
- Retry policy multiplied requests to payment provider.
- Specific payment method experiencing elevated failures.
- Canary cohort unbalanced in request mix.
- Serialization change increased CPU or payload size.
- Cache misses rose due to key/version changes.

### Segment Analysis

Compare across:

- Endpoints.
- Payment methods.
- Regions.
- Request classes.
- Provider response codes.
- Database query fingerprints.
- Release version/digest.

If regression only affects one payment provider, inspect provider latency and timeouts. If control degraded simultaneously, suspect a shared dependency incident. If only canary degraded, the release regression hypothesis is stronger, though traces and evidence are still required.

### Do Not Change Thresholds to Keep a Release

Post-rollback, the team might discover a warning threshold was overly sensitive or ignored traffic mix. Policy changes must be proposed, backtested on historical data, and reviewed separately. Never adjust thresholds retroactively to turn a failing stage into a pass.

## 14. Dataset B: Healthy Canary

Another run uses the same policy. The 5% stage yields these windows:

| Metric | Window 1 | Window 2 | Window 3 |
|---|---:|---:|---:|
| Canary requests | 5,000 | 5,000 | 5,000 |
| Canary 5xx | 14 | 16 | 15 |
| Canary error rate | 0.28% | 0.32% | 0.30% |
| Control error rate | 0.30% | 0.31% | 0.30% |
| Canary p95 | 275 ms | 285 ms | 278 ms |
| Control p95 | 280 ms | 282 ms | 281 ms |
| Canary payment success | 98.6% | 98.5% | 98.6% |
| Control payment success | 98.5% | 98.5% | 98.5% |

After 15 minutes:

- Canary request sample reached 15,000.
- Control request sample exceeded minimum.
- p95 sample met per-window minimums.
- Stage p99 sample reached 10,000 requests per group.
- Matured payment attempts reached 3,700 per group after the business window.
- Telemetry lag stayed under 2 minutes.
- Zero duplicate charges or data integrity events.
- Zero sustained warnings.

**Decision: PROCEED from 5% to 15%.**

Upon moving to 15%, start a fresh observation window. Do not carry 5% samples into the 15% stage if cohorts, request mixes, or load conditions changed in ways that break representativeness.

### Why Keep Monitoring After Reaching 15%?

Higher traffic can uncover bottlenecks hidden at 5%, such as database pools, caches, queues, or provider quotas. Passing an earlier stage only permits advancing; it does not guarantee later stages will pass.

## 15. Dataset C: Good Metrics Yet Insufficient Sample

A low-traffic service runs a 5% canary for 15 minutes:

| Metric | Canary | Control |
|---|---:|---:|
| Eligible requests | 1,800 | 34,000 |
| 5xx error rate | 0.22% | 0.29% |
| p95 latency | 270 ms | 278 ms |
| Matured payment attempts | 420 | 8,100 |
| Duplicate charges | 0 | 0 |
| Telemetry lag | 35 seconds | 35 seconds |

Observed metrics look good. However:

- Canary requests fell short of minimum sample for warning comparison.
- Payment attempts are far below 3,500.
- p99 lacks sufficient samples.
- Cannot conclude payment success matches control.

**Decision: HOLD / INSUFFICIENT_EVIDENCE.**

Actions:

1. Hold traffic at 5%.
2. Extend the observation window.
3. Verify traffic represents tenants/request classes.
4. Verify telemetry ingestion has no gaps.
5. Proceed only when duration, samples, and business outcomes suffice.

Never expand simply because numbers are green. Small samples can miss rare bugs or produce unstable estimates.

## 16. Dataset D: Critical Incident Without Waiting for Samples

Within a short window, the system detects one verified duplicate charge. Total requests stand at only 600; payment attempts are only 80.

Despite not reaching any minimum sample, a duplicate charge is a verified safety event.

**Decision: STOP CANARY IMMEDIATELY AND TRIGGER INCIDENT/ROLLBACK PROCESS.**

Rationale:

- High severity.
- Financial impact.
- Statistical rates are unnecessary to prove a transaction was billed twice.
- Waiting for more samples increases blast radius.

Sample sizes help quantify metric uncertainty; they are never an excuse to delay containment once severe incident evidence exists.

## 17. Pseudo-Policy for Gate Automation

The following policy illustrates expressing gates independently of any specific CI/CD vendor. It is not an apply-ready manifest.

~~~yaml
service: checkout-api
release:
  candidate: "3.9.0"
  control: "3.8.4"
  traffic_stages: [5, 15, 30, 50, 100]

observation:
  technical_window: 5m
  minimum_stage_duration: 15m
  business_window: 30m
  maximum_telemetry_lag: 2m

minimum_samples:
  hard_stop_error_requests: 5000
  warning_comparison_requests_per_group: 2000
  p95_requests_per_group: 2000
  p99_requests_per_group_per_stage: 10000
  matured_payment_attempts_per_group: 3500

hard_stop:
  duplicate_charge: 1
  confirmed_data_corruption: 1
  confirmed_unauthorized_access: 1
  error_rate_percent: 1.00
  p95_latency_ms: 450
  payment_success_drop_percentage_points: 1.00

warning:
  error_delta_percentage_points: 0.30
  error_relative_increase_percent: 50
  p95_relative_increase_percent: 20
  payment_success_drop_percentage_points: 0.50
  consecutive_windows: 2

actions:
  insufficient_evidence: HOLD
  one_warning_window: HOLD
  repeated_warning_windows: ROLLBACK
  hard_stop_event: ROLLBACK
  all_gates_passed: PROCEED
~~~

### Interpreting the Policy

- Gate must check sample count before evaluating rates.
- Hard-stop safety events do not wait for samples.
- One warning window holds the stage.
- Two consecutive warning windows trigger rollback per the exercise policy.
- Stale or missing telemetry holds the gate.
- Only when all mandatory gates pass is PROCEED permitted.

Automation must record rationale for every decision. Do not merely return a generic exit code like failed; include metric, observed value, threshold, window, sample count, and action.

## 18. Decision Pseudocode

The following expresses logic, not production code:

~~~text
if confirmed_safety_incident:
    decision = ROLLBACK
elif telemetry_is_stale or required_metrics_missing:
    decision = HOLD
elif sample_size_or_duration_not_met:
    decision = HOLD
elif any_hard_stop_threshold_breached:
    decision = ROLLBACK
elif warning_condition_in_two_consecutive_windows:
    decision = ROLLBACK
elif warning_condition_in_current_window:
    decision = HOLD
elif all_required_gates_pass:
    decision = PROCEED
else:
    decision = HOLD
~~~

Check ordering is critical. If sample size is evaluated before safety events, automation could delay stopping a canary causing duplicate charges. If missing metrics are treated as passes, the pipeline could expand while observability is broken.

### Minimum Decision Record

Each gate should record:

- Service and release ID.
- Artifact digest.
- Canary stage and traffic percentage.
- Control cohort.
- Observation window start/end.
- Metric definition/version.
- Observed value and threshold.
- Sample count.
- Telemetry freshness.
- Decision and reason code.
- Automation identity or human decision maker.
- Links to dashboards/traces/incidents.

## 19. Practicing Decisions Per Scenario

Read each scenario and choose a state before checking the suggested guidance.

### Scenario 1: Single Warning Window

- Canary error rate: 0.75%.
- Control error rate: 0.30%.
- Canary p95 up 25%.
- Window samples meet minimum.
- This is the first warning.
- No safety events.

Appropriate decision: **HOLD**. Do not expand. Inspect traces and wait for the next window per policy.

### Scenario 2: Sustained Warning

- Two consecutive 5-minute windows have error-rate delta > 0.30 percentage points.
- p95 up > 20% in both windows.
- Samples meet minimum.
- No absolute hard stops breached.

Appropriate decision per exercise policy: **ROLLBACK**. Two consecutive warnings breached the pre-defined stop condition.

### Scenario 3: Green Metrics Yet Stale Data

- Low error rate.
- Low p95.
- Telemetry lag is 8 minutes.
- Stage requires freshness within 2 minutes.

Decision: **HOLD**. Dashboards do not yet reflect sufficiently fresh data.

### Scenario 4: Insufficient Payment Sample

- Request sample sufficient.
- Matured payment attempts at only 1,000 per group.
- Payment success looks comparable.
- Zero duplicate charges.

Decision: **HOLD** until business samples meet minimum or the owner approves a pre-defined alternative evaluation method.

### Scenario 5: Hard-Stop Safety Event

- One verified duplicate charge.
- Only 200 payment attempts.
- Error rate and latency look good.

Decision: **Immediate ROLLBACK/CONTAINMENT**. Safety events take precedence over all other metrics.

### Scenario 6: All Gates Pass

- Observation duration sufficient.
- Request, p95/p99, and payment samples sufficient.
- Zero sustained warnings.
- Telemetry freshness met.
- Business smoke tests pass.
- Capacity retains headroom.

Decision: **PROCEED** to next traffic step, then start a new stage window.

## 20. Runbook When Canary Must HOLD

When a warning appears, operators should:

1. Hold current traffic percentage.
2. Do not promote artifacts or expand cohorts.
3. Record release ID, digest, and timestamp.
4. Check data freshness and sample counts.
5. Compare canary/control across identical endpoints and request classes.
6. Check dependency metrics and traces.
7. Determine whether warnings also appear on control.
8. Record hypotheses, evidence, and owner.
9. Wait for the next window if policy permits.
10. Switch to rollback if warnings persist or hard stops appear.

Never restart canary Pods simply to clear a warning state. Restarting can mask errors or destroy evidence.

### When Does HOLD Require Escalation?

- Root cause unidentified after the configured number of windows.
- A mandatory metric stays missing/stale.
- Shared dependencies are degrading.
- Warnings appear across multiple regions or cohorts.
- Unclear whether rollback is schema/message compatible.
- Signs of data integrity or security issues appear.

## 21. Canary Rollback Runbook

When gates require rollback:

1. Halt traffic expansion and pause promotion.
2. Confirm exact service, environment, region, and release.
3. Save dashboard snapshots, events, traces, and redacted logs.
4. Verify stable artifact 3.8.4 and its permitted digest.
5. Check schema, message, and side-effect compatibility.
6. Revert desired state to the stable artifact via the management mechanism.
7. Let the rollout controller reconcile.
8. Watch canary replicas terminate and stable replicas become Ready.
9. Verify actual runtime digest.
10. Run safe smoke tests and business verification.
11. Monitor post-rollback metrics through an observation window.
12. Reconcile payments/orders if side effects occurred.
13. Write the decision record and open an investigation for release 3.9.0.

Rollback does not automatically reverse database migrations or completed transactions. If migrations mutated data, execute a separate recovery/reconciliation plan.

## 22. Post-Rollback Verification

Rollback is complete only after both service and business paths are verified.

### Technical Verification

- Stable version receives expected traffic.
- Runtime digest matches the release record.
- Canary version no longer receives out-of-policy traffic.
- Replicas are Ready without abnormal restarts.
- Error rate returns to baseline/control range.
- p95/p99 remain within guardrails.
- Database connection pools and dependencies stabilize.
- Queue lag and background jobs are normal.

### Business Verification

- Safe checkout test succeeds.
- Payment test uses sandbox/test accounts per policy.
- Zero new duplicate charges occur.
- Pending payment attempts are handled.
- Order state and inventory state are consistent.
- Transactions needing reconciliation have owners.

### Closeout

Record:

- Rollback reason.
- Start and end timestamps.
- Traffic percentage before stopping.
- Metrics and sample counts driving the decision.
- Old/new artifact digests.
- User impact.
- Remaining data reconciliation.
- Investigation owner.
- Conditions for retrying the release.

## 23. Common Mistakes in Canary Gates

- **Using only absolute thresholds:** misses severe regressions relative to baseline.
- **Using only relative thresholds:** a poor baseline makes severe error rates look normal.
- **Not defining denominators:** teams calculate error rates differently.
- **Mixing dissimilar traffic:** request mixes produce spurious deltas.
- **Proceeding on small samples:** rates and percentiles are unstable.
- **Overly short windows:** misses delayed callbacks or async business tasks.
- **Stale data with green dashboards:** decisions rest on outdated state.
- **Having no HOLD state:** forces operators into pass or rollback without enough evidence.
- **Continuous peeking without policy:** inflates false-positive rates in statistical inference.
- **Using p-value as the sole criterion:** ignores effect size and safety events.
- **Letting good metrics offset bad metrics:** hides breached guardrails.
- **Changing thresholds after viewing results:** introduces decision bias.
- **Mixing synthetic and real traffic:** distorts business metrics.
- **Not verifying rollback:** controller might still run the new release or wrong runtime digest.
- **Skipping reconciliation:** transactions that caused side effects persist after rollback.

## 24. Capstone Deliverables

Learners must submit a concise, reviewable dossier:

### A. Canary Policy

- Service, release, and control versions.
- Traffic stages.
- Metric definitions.
- Absolute and relative thresholds.
- Hard-stop conditions.
- Warning conditions.
- Minimum sample sizes.
- Observation windows.
- Data freshness rule.
- Proceed/hold/rollback logic.

### B. Decision Analysis

For each dataset A, B, C, and D:

- Calculate error rates and deltas.
- Calculate relative changes.
- Compare latencies.
- Check payment samples.
- Evaluate safety events.
- State decision and rationale.
- Note missing data.

### C. Operational Runbook

- HOLD procedure.
- Rollback procedure.
- Post-rollback verification.
- Escalation and owners.
- Evidence/decision records.
- Conditions permitting retry.

### D. Retrospective

- Which metric detected regression earliest?
- Which guardrails may need calibration?
- Were any traffic segments missed?
- Did telemetry have adequate freshness and proper cardinality?
- Was rollback schema/message compatible?
- What tests or preflight checks should be added?

## 25. Evaluation Rubric

| Criterion | Max Points | Passing Evidence |
|---|---:|---|
| Metric definition | 15 | Clear numerators, denominators, filters, and sources |
| Threshold design | 15 | Combines absolute, relative, and safety conditions |
| Sample/window design | 15 | Includes minimum samples, durations, and freshness |
| Dataset analysis | 20 | Accurately calculates deltas, relative changes, and detects warnings |
| Decision quality | 15 | Correct policy-backed proceed/hold/rollback with rationale |
| Recovery verification | 10 | Includes runtime, business, and data verification |
| Evidence/documentation | 10 | Includes release ID, digest, windows, samples, owners, and records |
| **Total** | **100** | |

### Critical Failures Causing Non-Passing Score

- Proceeding when duplicate charges or data corruption are verified.
- Treating missing/stale telemetry as pass.
- Proceeding when minimum samples are unmet without noting limitations.
- Ignoring sustained warnings defined by policy as rollback triggers.
- Rolling back without verifying artifact/digest and schema compatibility.
- Failing to record decision rationale.

## 26. Checklist Before Expanding Canary

### Release and Cohort

- [ ] Release ID and artifact digest verified.
- [ ] Control and canary clearly labeled.
- [ ] Request mixes and critical segments monitored.
- [ ] Traffic stages and blast radius defined.

### Metrics and Gates

- [ ] Error rate specifies denominator and exclusions.
- [ ] p95/p99 have appropriate sample counts.
- [ ] Payment success counts only matured attempts.
- [ ] Duplicate/data integrity has a hard-stop policy.
- [ ] Absolute and relative thresholds reviewed.
- [ ] Warning persistence and hard-stop logic defined.
- [ ] Missing/stale telemetry leads to HOLD.

### Observation and Samples

- [ ] Fixed windows and minimum duration defined.
- [ ] Request samples met.
- [ ] Payment samples met.
- [ ] p99 samples met.
- [ ] Data freshness within limits.
- [ ] Business callbacks/settlements matured.

### Decision and Recovery

- [ ] Zero safety incidents.
- [ ] Zero sustained warnings.
- [ ] Capacity and dependencies retain headroom.
- [ ] Smoke/business verification passes.
- [ ] Rollback artifact and compatibility verified.
- [ ] Owner and decision record documented.

## 27. Post-Decision Checklist

### If PROCEED

- [ ] Record stage, traffic percentage, and gate results.
- [ ] Start a fresh observation window.
- [ ] Continue tracking metrics by cohort.
- [ ] Check capacity as traffic rises.
- [ ] Do not skip business windows in subsequent stages.

### If HOLD

- [ ] Keep traffic at current percentage.
- [ ] Record warnings and sample counts.
- [ ] Check telemetry freshness.
- [ ] Analyze by endpoint/dependency/segment.
- [ ] Assign owner and review deadline.
- [ ] Do not proceed until sufficient evidence arrives.

### If ROLLBACK

- [ ] Pause promotion.
- [ ] Save evidence.
- [ ] Verify rollback artifact and compatibility.
- [ ] Restore desired state.
- [ ] Verify runtime digest and readiness.
- [ ] Run business verification.
- [ ] Reconcile side effects/data.
- [ ] Document incident and follow-ups.

## Conclusion

Canary is not merely deploying to a slice of traffic; it is a decision-making process with pre-defined thresholds, windows, sample sizes, and recovery conditions. Baselines and controls separate release regressions from ambient fluctuations. Absolute thresholds protect service boundaries; relative thresholds catch degradation compared to stable state. Observation windows and sample sizes prevent jumping to conclusions on sparse or immature data.

In this capstone, Dataset A requires hold then rollback due to sustained technical warnings; Dataset B permits proceed because all gates pass; Dataset C must hold due to insufficient samples; Dataset D must halt immediately due to a verified duplicate charge. When decisions remain anchored to metrics, sample counts, durations, owners, and evidence, teams can expand canaries cleanly and recover decisively when releases regress.
