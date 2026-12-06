# Connecting Deployment Thresholds to SLOs, Error Budgets, and Risk Tolerance

> **Chapter:** Observability and Analysis  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** translating SLIs/SLOs, error budgets, and burn rates into promotion, pause, or rollback criteria; comparing release candidates against stable versions; calibrating thresholds by change risk, blast radius, data quality, and recoverability across Recreate, Rolling Update, Blue-Green, and Canary.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish SLIs, SLOs, SLAs, and error budgets; identify which metrics fit release gates.
2. Calculate error budgets, budget consumption, and burn rates from observability data.
3. Combine absolute SLO thresholds with relative regression thresholds against Stable.
4. Select observation windows, sample sizes, and confidence levels suited to traffic volume.
5. Build promotion gates comprising hard gates, soft gates, and `INCONCLUSIVE` outcomes.
6. Adjust thresholds according to change risk, blast radius, and rollback feasibility.
7. Decide to continue, hold, stop, or rollback using both technical and business metrics.
8. Document bounded risk acceptance with approvers and expiration criteria.

## 2. Why Must Deployment Thresholds Connect to SLOs?

A release can deploy cleanly yet degrade service reliability. Pods can report Ready and smoke tests can pass, yet error rates, latency, or transaction failures may still climb under real traffic.

Deployment thresholds are measurable criteria governing whether a release may continue expanding. If thresholds rely on vague feelings like "the dashboard looks green" or arbitrary constants detached from service quality, operations teams cannot explain why a release was promoted or halted.

SLOs (Service Level Objectives) establish the reliability targets a service must uphold. Deployment thresholds should protect those targets while letting engineering teams ship changes at an appropriate pace.

Examples:

- Availability SLO of 99.9% over a 30-day window.
- Latency SLO: 95% of eligible requests complete under 300 ms.
- Order-processing SLO: 99.95% of valid transactions complete without system errors.
- Hard invariant: never create duplicate payment charges or record incorrect amounts.

A release gate must answer: does the new version push the service closer to breaching SLOs; do regressions cluster on a specific user segment or endpoint; and is remaining risk acceptable for the current rollout stage?

## 3. Distinguishing SLI, SLO, SLA, and Error Budget

| Concept | Meaning | Example |
| --- | --- | --- |
| SLI (Service Level Indicator) | Measurement of actual user experience or reliability | Successful request ratio, p95 latency |
| SLO (Service Level Objective) | Target set for an SLI over a window | 99.9% successful requests over 30 days |
| SLA (Service Level Agreement) | Contractual commitment to customers, potentially with remedies | Contractual availability guarantee |
| Error budget | Allowable failures or downtime under the SLO | 0.1% failed requests if success SLO is 99.9% |
| Burn rate | Rate of error budget consumption relative to target pace | A 4x burn rate consumes budget four times faster than sustainable pace |

SLOs are typically internal operational targets governing reliability. SLAs may use the same or separate SLIs/SLOs and carry legal/commercial scope. Never assume SLO equals SLA.

### 3.1. Choosing SLIs with Clear Denominators

A success ratio is meaningful only when total eligible events are clearly defined.

```text
SLI_success = good_requests / eligible_requests

error_ratio = bad_requests / eligible_requests

SLI_success = 1 - error_ratio
```

Specify:

- Which requests belong in the denominator.
- Which failures count as service errors.
- Whether client-canceled requests count.
- How health checks, synthetic probes, and internal traffic are treated.
- Whether retries count per attempt or per logical operation.
- Whether gateway timeouts where the backend still finishes count as errors.

Never exclude failed requests from denominators just to inflate SLIs. If excluding client errors or invalid inputs, define rules upfront and apply them identically across Stable and Candidate.

### 3.2. SLIs Should Span Multiple Dimensions

A release can preserve availability while hurting latency or breaking business logic. Define appropriate SLIs:

| Category | Reference SLI | Risks detected |
| --- | --- | --- |
| Availability | Successful request ratio | 5xx, timeouts, service unavailability |
| Latency | Ratio of requests under threshold or percentile | Slow requests, tail latency |
| Correctness | Ratio of results satisfying invariants | Wrong pricing, wrong states, calculation drift |
| Durability | Ratio of acknowledged data remaining readable/intact | Data loss or corruption |
| Freshness | Data/replication lag | Stale data, delayed event processing |
| Queue processing | Ratio of jobs finishing on time | Backlogs, retries, dead-letters |
| Business outcome | Ratio of valid payments/orders completed | Business regressions even when APIs return 200 |

Not every metric needs an SLO. Pick indicators reflecting user experience and service commitments; use other diagnostic metrics to explain root causes.

## 4. Calculating the Error Budget

The error budget is the allowable margin of SLO non-compliance within the SLO window.

```text
error_budget_ratio = 1 - SLO_target

allowed_bad_events =
  eligible_events × error_budget_ratio

budget_consumed =
  observed_bad_events / allowed_bad_events

budget_remaining =
  max(0, 1 - budget_consumed)
```

### 4.1. Request-Based SLO Example

Suppose a service has a 99.9% request success SLO over 30 days.

- Error budget ratio = 1 - 0.999 = 0.001 = 0.1%.
- Across 1,000,000 eligible requests, the error budget is 1,000 requests.
- With 400 failed requests observed, 40% of the budget is consumed.
- 600 failed requests remain in that window before breaching the SLO.

Budget calculations must share the exact same eligible request definition and window. If the SLO tracks transactions, do not substitute raw HTTP attempts.

### 4.2. Time-Based SLO Example

For a 99.9% availability SLO over 30 days:

```text
30 days = 43,200 minutes

downtime_budget =
  43,200 × (1 - 0.999)
  = 43.2 minutes
```

This applies to time-based SLOs. Under request-based SLOs, fluctuating traffic volumes mean equivalent downtime varies over time; never convert freely between time-based and request-based without explicit measurement models.

### 4.3. Remaining Error Budget Is Not Permission to Break Things

Error budgets balance release velocity against reliability. Plenty of remaining budget does not excuse data corruption, security bugs, or broken transactions. Hard invariants can mandate an immediate stop even while availability SLOs are met.

Conversely, when budgets run low or exhaust, teams can throttle high-risk changes, prioritize reliability fixes, and restrict changes to controlled emergencies per policy.

## 5. Burn Rate: Speed of Error Budget Consumption

Burn rate measures how fast observed errors consume the budget relative to the sustainable baseline pace.

```text
burn_rate = observed_error_ratio / allowed_error_ratio

allowed_error_ratio = 1 - SLO_target
```

For example, a 99.9% SLO permits a 0.1% error ratio. If a short window observes a 0.5% error ratio:

```text
burn_rate = 0.5% / 0.1% = 5x
```

Sustaining a 5x burn rate exhausts the entire budget five times faster than normal. Burn rate is a consumption speed multiplier, not the percentage of budget already spent.

### 5.1. Why Multiple Time Windows Matter

Very short windows detect outages fast yet suffer noise under low traffic. Longer windows are steadier yet react slower to regressions.

Observability policies can combine:

- Short windows to spot sudden faults right after traffic shifts.
- Medium windows to confirm sustained trends.
- Long windows to gauge impact on overall SLOs and error budgets.

For instance, an alert may require high burn rate concurrently across 5-minute and 1-hour windows, while a warning tracks lower burn rates persisting across several hours. Tune durations and thresholds to traffic volume, SLO windows, and required response speed.

### 5.2. Never Rollback on Burn Rate Alone

High burn rates can stem from:

- Candidate regressions.
- Shared dependency outages.
- Traffic mix shifts.
- Regional or provider incidents.
- Delayed or broken metric pipelines.
- Localized failures in one tenant/endpoint while everything else stays healthy.

To attribute failures to a release, compare Stable and Candidate concurrently, stratify by endpoint/region/tenant tier, and correlate logs/traces/deployment events.

### 5.3. Burn Rate in Release Gates

Define rules such as:

- If Candidate burn rate exceeds the hard threshold in a sufficient-sample window, halt traffic increases.
- If burn rate spikes concurrently on Stable too, inspect shared dependencies before blaming the release.
- If burn rate rises exclusively on Candidate right after raising weight, prioritize pausing/aborting Canary.
- If burn rate is low yet correctness invariants break, still stop the release.

## 6. Two Threshold Layers: Absolute SLO and Relative Regression

Effective release gates usually need at least two perspectives:

1. **Absolute threshold:** does the service remain inside SLO bounds or hard limits?
2. **Relative threshold:** is Candidate noticeably worse than Stable?

Absolute SLOs alone can miss regressions. Suppose Stable has a 0.02% error ratio and Candidate jumps to 0.08%; both sit below the 0.1% error budget ratio, yet Candidate is four times worse.

Relative comparisons alone can also mislead if both Stable and Candidate suffer high error rates from a shared dependency. Both look similar while breaching SLOs.

| Condition | Interpretation | Suggested action |
|---|---|---|
| Candidate meets SLO with no significant regression | Strong positive evidence | Safe to promote if other gates pass |
| Candidate meets SLO yet clearly worse than Stable | Regression present even within SLO | Hold or cap rollout, investigate |
| Candidate breaches SLO while Stable passes | Regression likely tied to release | Abort/rollback Candidate |
| Both Candidate and Stable breach SLO | Possible shared incident | Pause promotion, investigate dependencies/traffic |
| Candidate lacks data or telemetry is incomplete | Insufficient evidence | `INCONCLUSIVE`, no automatic promotion |

### 6.1. Comparing Under Equivalent Conditions

Compare Candidate and Stable across:

- Identical time windows.
- Identical endpoints or transaction types.
- Identical regions/zones where possible.
- Identical plan/tenant tiers or client versions.
- Identical eligible request definitions.
- Identical retry and timeout handling.

If Candidate gets lightweight requests while Stable gets complex payment requests, comparing aggregate error rates is unfair. Stratify or normalize traffic mix.

## 7. Calibrating Thresholds by Change Risk

No single promotion threshold fits every release. A low-impact UI tweak and a billing engine change cannot share the same risk tolerance.

### 7.1. Risk Classification

| Risk level | Change examples | Rollout and gate considerations |
|---|---|---|
| Low | Static content, UI with zero data impact | Smoke tests, health checks, basic SLOs |
| Medium | API logic, caching, queries, or new dependencies | Canary/rolling with Stable comparisons, latency and error budgets |
| High | Payments, pricing, authorization, schemas, or event contracts | Small rings, hard business gates, data reconciliation, explicit approvals |
| Very high | Changes risking data loss, broad transaction errors, or lost recoverability | Strict blast radius isolation, rehearsed rollback/recovery, tight promotion limits, specialized approval |

Classify risk by impact and recoverability, not lines of code or diff size.

### 7.2. Factors Determining Risk Level

Evaluate at least:

- **Blast radius:** how many users, tenants, regions, or workflows could be affected.
- **Severity:** consequences if something breaks.
- **Likelihood:** probability of bugs given novelty, complexity, and history.
- **Detectability:** how quickly metrics/tests surface failures.
- **Reversibility:** whether code, flags, traffic, and data roll back safely.
- **Dependency coupling:** impact on shared databases, queues, payments, or services.
- **Data compatibility:** whether old and new versions read/write cleanly during mixed-version windows.
- **Exposure duration:** how long bugs could persist before detection.

A likelihood × impact matrix works for initial triage, but always factor in blast radius and reversibility. Low-probability bugs carrying catastrophic data loss still demand hard gates.

### 7.3. Tighter Thresholds for Hard-to-Rollback Changes

When code rolls back cleanly with no data migrations, shorter staged windows may work once samples suffice. When a release writes new schemas unreadable by the old version, rollback is no longer trivial; enforce data-compatibility gates before expanding traffic.

For payment/pricing changes, never rely solely on HTTP error rates. Include correctness metrics such as amount mismatches, duplicate transactions, reconciliation diffs, and payment outcomes.

## 8. Designing Promotion Gates

A promotion gate is the set of conditions deciding whether traffic share may rise or a release may enter the next ring.

### 8.1. Hard Gates and Soft Gates

**Hard gates** are mandatory boundaries. Even one verified violation stops promotion, e.g.:

- Incorrect amounts, duplicate transactions, or data loss.
- Authorization breaches or cross-tenant data leaks.
- Crash loops or readiness failures across most Candidate replicas.
- Error rates crossing defined hard-stop limits.
- Replication lag exceeding RPO limits.
- Loss of safe rollback capability.

**Soft gates** evaluate trends or conditional acceptability:

- Slight p95 uptick still inside SLO.
- Rising CPU with remaining headroom.
- Temporary dip in cache hit ratio.
- Secondary metric fluctuations within historical variance.
- Low-sample traffic slices still gathering evidence.

Soft gates are not ignored; they require warning thresholds, observation durations, and accountable owners.

### 8.2. Promotion Criteria Matrix

| Gate category | Sample condition | If failed |
| --- | --- | --- |
| Workload health | Pods Ready/Available steady, no abnormal restart spikes | Hold rollout, inspect startup/readiness/liveness |
| Availability | Candidate error ratio within SLO and regression budget | Pause/abort Candidate |
| Latency | p95/p99 within SLO and regression margin | Hold or cut traffic |
| Error budget | Burn rate below hard threshold; remaining budget meets policy | Restrict high-risk promotions |
| Business correctness | Zero critical invariant violations | Stop immediately and handle incident |
| Data integrity | Reconciliation/replication within limits | Block cutover or rollback per runbook |
| Capacity | CPU, memory, connections, queues retain headroom | Block traffic expansion |
| Observability | Metrics/logs/traces complete, distinguishing release/track | `INCONCLUSIVE`, repair telemetry |
| Rollback readiness | Stable has capacity; old artifacts/configs intact | Block promotion |

### 8.3. `PASS`, `FAIL`, and `INCONCLUSIVE` Outcomes

- **PASS:** sufficient samples, valid telemetry, hard gates met, soft gates within bounds, and owner approval where required by policy.
- **FAIL:** hard gate breached or confirmed regression beyond threshold. Halt promotion and execute abort/rollback/incident response.
- **INCONCLUSIVE:** insufficient samples, lagging metrics, unrepresentative traffic, broken test runners, or Candidate indistinguishable from Stable. Hold current share and gather more evidence.

`INCONCLUSIVE` is never `PASS`. Never increase traffic merely because an observation timer expired.

## 9. Selecting Observation Windows and Sample Sizes

Even well-calibrated thresholds produce bad decisions on tiny samples. Conversely, long windows that fail to separate Candidate/Stable delay regression detection.

### 9.1. Estimating Canary Request Volume

```text
N_candidate =
  total_QPS × candidate_weight × observation_seconds
```

For example, if the system receives 500 requests/second, Canary gets 5% traffic, and you observe for 10 minutes:

```text
N_candidate = 500 × 0.05 × 600
            = 15,000 requests
```

This is expected request volume, not guaranteed 15,000 independent samples. Many requests may belong to one user, tenant, or transaction; tenant-specific bugs can hide inside aggregate totals.

### 9.2. Requiring Enough Samples per SLI

A Canary with 15,000 requests yet only 12 payment transactions lacks sufficient data to validate payment correctness. Set minimum samples per event type:

- Eligible requests.
- Completed transactions.
- Successfully processed jobs.
- Exposed tenants/accounts.
- Critical write paths.

Under low traffic, lengthen windows or supplement with controlled testing/synthetics. Never substitute synthetic data for production user behavior SLIs; each serves a distinct evidentiary role.

### 9.3. Confidence Intervals and Uncertainty

Error rates observed on small samples carry large uncertainty. 1 error in 100 requests is 1%; 1 error in 100,000 requests is 0.001%. Never compare percentages without denominators.

At low error rates, apply confidence intervals or appropriate statistical tests to compare Candidate against Stable. When samples are sparse, report `INCONCLUSIVE`. Avoid picking confidence levels or tests after viewing data just to force promotion.

### 9.4. Do Not Rely Solely on Averages

Stratify by:

- Endpoint or transaction type.
- Region/cluster.
- Tenant tier/plan.
- Client version/platform.
- Read paths vs. write paths.
- Synchronous requests vs. background jobs.

A severe regression affecting 1% of tenants may leave aggregate error rates within limits. Track stratified views while avoiding high-cardinality personal IDs as metric labels.

## 10. Example Threshold Calculation for Checkout API

**Context:** Checkout API has a 99.9% availability SLO over 30 days. Release v2 changes promotion calculation logic. Canary receives 10% traffic.

### 10.1. Calculating the Budget

- Allowed error ratio: 0.1%.
- Across 2,000,000 eligible requests in the SLO window, the error budget is 2,000 requests.
- With 1,200 errors observed, budget consumed is 60%.
- Budget remaining is 40%.

Release teams must factor in this consumption before expanding a high-risk change.

### 10.2. Comparing Stable and Candidate

Suppose within the same window and request group:

| Metric | Stable | Candidate | Assessment |
|---|---:|---:|---|
| Error ratio | 0.04% | 0.08% | Candidate is 2x higher |
| p95 latency | 220 ms | 255 ms | Candidate is 35 ms slower |
| Payment success | 99.96% | 99.95% | Slight dip, verify sample size |
| Amount mismatch | 0 | 1 | Hard gate if confirmed bug |
| Average CPU | 48% | 56% | Headroom remains, keep watching |

Both error ratios sit below 0.1%, yet Candidate shows relative regression. If policy permits regression up to an agreed margin, teams might hold Canary for more samples rather than promoting immediately.

If the amount mismatch is confirmed as a release bug, that trips a hard gate: stop promotion even though availability and latency pass. Never spend availability error budgets to excuse billing bugs.

### 10.3. Illustrative Policy Example

An internal policy might specify:

- Hard stop: any confirmed amount mismatch caused by Candidate.
- Hard stop: Candidate exceeds SLO error ratio across two consecutive sufficient-sample windows.
- Pause: Candidate error ratio exceeds 1.5x Stable without sufficient samples to conclude.
- Pause: p95 rises more than 10% while baseline remains stable.
- Inconclusive: payment transaction count below minimum sample.
- Promotion: hard gates met, regressions within margin, budget policy permits, and business owner/SRE sign-off.

The 1.5x and 10% figures merely illustrate policy structure. Production limits must reflect historical variance, SLOs, noise, traffic, and business impact.

## 11. Error Budgets and Release Governance Policy

Error budgets govern change velocity across the entire SLO period, not just individual Canaries.

### 11.1. When Budget Is Healthy

When ample budget remains and the service is steady:

- Continue releases per standard policy.
- Still enforce hard gates for correctness, security, and data integrity.
- Trial moderate-risk changes in small rings.
- Never ignore regressions merely because budget remains abundant.

### 11.2. When Budget Is Burning Rapidly

When burn rate climbs:

- Slow promotion rates or lengthen observation windows.
- Freeze non-essential changes with large blast radius.
- Prioritize error investigation and reliability hardening.
- Inspect shared dependencies and traffic shifts.
- Retain known-good artifacts and configs.

### 11.3. When Budget Is Exhausted or Breaching SLO

Policies can shift to reliability-first mode:

- Freeze high-risk releases.
- Allow only hotfixes, rollbacks, or changes directly restoring reliability.
- Require explicit approvals for exceptions.
- Track SLO and budget recovery in subsequent windows.
- Document root causes and criteria for resuming normal releases.

Never apply blind freezes to urgent security patches or outage recovery fixes. Exceptions require defined scope, accountable owners, minimum checks, and rollback plans.

### 11.4. Check Remaining Budget Across Multiple SLOs

A service might still have availability budget left while breaching latency SLOs or correctness invariants. Never collapse everything into one score. Each SLO owns its own budget; hard invariants carry zero acceptable budget.

## 12. Connecting Thresholds to Deployment Strategies

### 12.1. Recreate

Recreate stops the old version before starting the new version, creating downtime or degraded service windows. Gates focus on:

- Backup/restore and schema compatibility.
- Startup/readiness of the new version.
- Smoke tests prior to opening traffic.
- Actual downtime vs. availability error budget.
- Recovery plans if the new version fails to become Ready.

For high-availability SLO services, planned downtime must be budgeted and pre-approved.

### 12.2. Rolling Update

Rolling Update mixes old and new versions concurrently for a window. Gates verify:

- Mixed-version compatibility.
- Errors/latency by version.
- Readiness and capacity under `maxSurge`/`maxUnavailable`.
- Required two-way event/schema/API compatibility.
- Background workers and schedulers avoiding duplicate runs.
- Stable retaining capacity if rollback is needed.

Service-wide aggregate metrics can hide regressions on new Pods; tag metrics by version/track.

### 12.3. Blue-Green

Blue-Green maintains two environments with a cutover point. Gates verify:

- Green health and smoke tests over isolated routes.
- Shared data/schema compatibility.
- Accurate global routing switch.
- Green capacity sufficient for expected load.
- Ability to route back to Blue within rollback time bounds.
- Reconcilability of post-cutover side effects.

Never promote based solely on Green Pods reporting Ready; require end-to-end and traffic-manager verification.

### 12.4. Canary

Canary measures Candidate under live partial traffic. Gates require:

- Distinguishing labels for Stable/Candidate.
- Matching request slices or equivalent traffic mixes.
- Minimum samples and observation windows.
- Absolute SLOs, relative regressions, and business hard gates.
- Burn rate/error budget impact.
- Rules for weight escalation, pause, abort, and rollback.

Step weights incrementally; after each expansion, open a fresh evaluation window or apply defined analytical methods. Never pool pre- and post-weight-change data indiscriminately.

## 13. Instrumentation: Attributing Outcomes to Releases

Without version and deployment metadata, dashboards cannot separate Candidate regressions from shared incidents.

### 13.1. Useful Metric Labels

Slice metrics by:

- service.
- environment.
- `release_id` or version.
- track: stable/canary/blue/green.
- region/cluster.
- endpoint or operation.
- status/outcome.
- controlled tenant tier or cohort label.

Avoid high-cardinality labels like user ID, order ID, request ID, or raw tenant ID. Put those in access-controlled traces/logs/events.

### 13.2. Logs and Traces

Logs/traces should carry:

- release ID and version.
- trace ID/correlation ID.
- selected route/track.
- endpoint/operation.
- error class and dependency.
- region/cluster.
- experiment/flag variant if applicable.

Never log tokens, passwords, payment data, or sensitive payloads. Keep sampling high enough to catch rare errors without blowing telemetry budgets.

### 13.3. Deployment Events on Dashboards

Log timestamps for:

- Deploy start.
- New Pods/replicas Ready.
- Canary weight changes.
- Feature flag toggles.
- Promotion/abort.
- Rollback start/completion.
- Applied config/schema migrations.

Display these events beside metrics to spot which changes align with regressions.

### 13.4. Illustrative PromQL Example

Assuming request metrics expose `service`, `track`, and `code` labels:

```promql
sum(rate(http_requests_total{
  service="checkout-api",
  track="canary",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout-api",
  track="canary"
}[5m]))
```

This query estimates Canary's 5xx error ratio over a 5-minute window. Verify actual metric labels and semantics; never apply metric names blindly across apps.

Compare Stable by switching `track="canary"` to `track="stable"`. Under low traffic, widen windows and enforce minimum samples. If timed-out requests never generate response codes, ensure metrics still record them so error ratios are not artificially understated.

## 14. Post-Step Rollout Decision Workflow

Practical workflow:

1. Identify release ID, Candidate track, and current traffic share.
2. Verify telemetry completeness, valid denominators, and absence of metric pipeline outages.
3. Check hard invariants for correctness, security, and data integrity.
4. Evaluate availability/latency SLIs against absolute SLOs.
5. Compare Candidate against Stable in the same window and traffic mix.
6. Check burn rate and remaining error budget.
7. Verify sample sizes and uncertainty bounds.
8. Assess capacity, dependencies, and rollback readiness.
9. Classify as `PASS`, `FAIL`, or `INCONCLUSIVE`.
10. Record decision, approver, and next review timestamp.

### 14.1. Decision Matrix

| Outcome | Conditions | Action |
|---|---|---|
| `PASS` | Hard gates met, sufficient samples, SLO/regression within bounds | Stepwise promotion |
| `FAIL` | Hard invariant breached or regression past hard threshold | Abort/rollback and incident response |
| `INCONCLUSIVE` | Insufficient samples, broken telemetry, skewed traffic, or unclear cause | Pause, freeze weight, gather more evidence |
| `EXCEPTION APPROVED` | Known understood risk, accountable owner, and mitigations | Proceed strictly within approved scope/expiry |

Exceptions do not alter measured data. An exception is a recorded governance decision accepting a specific risk temporarily.

## 15. Bounded Risk Acceptance

Not every release meets every metric at every moment. Urgent hotfixes or minor secondary metric fluctuations may justify proceeding under structured risk acceptance.

An exception record should document:

- Release ID and specific change.
- Unmet SLI/SLO or gate.
- Known severity and blast radius.
- Missing evidence/assumptions.
- Justification for proceeding.
- Allowed traffic/tenant/region scope.
- Expiration time or auto-expiry condition.
- Mitigations and extra monitoring.
- Rollback/stop triggers.
- Authorized approver.
- On-call watcher and review timestamp.

Reject vague exceptions like "ship anyway to hit deadline." Without explicit scope, owner, stop triggers, and recovery plans, risk is not controlled.

### 15.1. Hard Gates That Must Not Convert to Soft Gates

Policy should keep certain conditions as non-negotiable hard stops:

- Confirmed incorrect transaction amounts or duplicate side effects.
- Cross-tenant data leaks or privilege escalation.
- Confirmed data loss.
- Core business integrity or constraint violations.
- Ambiguous writer/ownership during migrations/failovers.
- No rollback/recovery path for destructive data changes.

Authorized leaders may select incident/recovery strategies, yet must never obscure violations by altering metrics or denominators.

## 16. Lab: Building an SLO-Driven Deployment Policy

**Context:** Checkout API processes 1,000,000 eligible requests per day. Availability SLO is 99.9% over 30 days; latency SLO requires 95% of requests under 300 ms. Release v4 updates pricing and caching. Canary starts at 5%, stepping to 20%, 50%, and 100%.

### Tasks

1. Define eligible requests, good events, and bad events for the availability SLI.
2. Compute the request error budget if the 30-day window has 30 million requests.
3. Compute budget consumed if 18,000 failed requests occurred.
4. Compute burn rate if a short window shows a 0.4% error ratio.
5. Define the latency SLI and handling of incomplete requests.
6. Design metric labels separating Stable and Candidate.
7. Set hard gates for amount mismatches, duplicate transactions, and data integrity.
8. Set relative regression gates for error ratio and p95 against Stable.
9. Set separate minimum samples for requests and payment transactions.
10. Simulate Candidate error ratio staying below SLO yet multiple times higher than Stable.
11. Simulate low Candidate requests with delayed telemetry; classify `INCONCLUSIVE`.
12. Build a pause/abort policy when burn rate spikes on both Stable and Candidate.
13. Draft an exception record for an urgent release with scope, owner, expiry, and rollback condition.
14. Document required evidence before raising Canary weight.

### Sample Calculation Table

| Metric | Value | Formula/source |
|---|---:|---|
| Availability SLO | 99.9% | Target |
| Allowed error ratio | 0.1% | 1 - SLO |
| Eligible requests | 30,000,000 | SLO window |
| Allowed bad requests | 30,000 | Eligible × error ratio |
| Observed bad requests | 18,000 | Telemetry |
| Budget consumed | 60% | Observed / allowed |
| Budget remaining | 40% | 1 - consumed |
| Candidate error ratio | 0.4% | Release window |
| Burn rate | 4x | 0.4% / 0.1% |

Illustrative figures share a consistent denominator and window. In your solution, clarify whether 0.4% applies to Candidate or the whole service; burn rate release gates must evaluate the exact defined SLI and traffic scope.

### Self-Check Questions

1. **Why are absolute SLOs insufficient to evaluate Canary?**  
   *Candidate may stay below SLO while regressing sharply relative to Stable; both absolute and relative gates are required.*

2. **Does a 5x burn rate mean 5x the entire error budget has been spent?**  
   *No. It means budget is burning at five times the sustainable pace within the measured window.*

3. **Does 80% remaining budget allow accepting an amount mismatch?**  
   *No. Severe correctness invariants can be hard gates independent of availability budgets.*

4. **Why set separate minimum samples per transaction type?**  
   *High request volume does not guarantee enough payment/order transactions to evaluate correctness.*

5. **If both Stable and Candidate show high burn rates, should you immediately rollback Candidate?**  
   *Investigate shared dependencies or common-mode incidents; pause promotion first, establish causality, and act accordingly.*

6. **Can `INCONCLUSIVE` auto-promote once the wait timer expires?**  
   *No. Collect more data or repair telemetry; lacking evidence does not pass a gate.*

## 17. Checklist for Connecting Deployment Thresholds to SLOs

**SLI/SLO and Budgets**

- [ ] SLIs have clear numerators/denominators and eligibility rules.
- [ ] SLOs specify time windows and data sources.
- [ ] Error budgets are calculated appropriately for the SLO type.
- [ ] Burn rates are measured across suitable windows.
- [ ] Availability, latency, correctness, and durability are never merged into one metric.

**Release Gates**

- [ ] Absolute thresholds align with SLOs/hard limits.
- [ ] Relative thresholds compare against Stable.
- [ ] Candidate and Stable share identical traffic scopes/definitions.
- [ ] Minimum samples and observation windows are defined.
- [ ] Stratified by endpoint, region, tenant tier, or transaction type.
- [ ] Hard gates and soft gates are separated.
- [ ] `PASS`/`FAIL`/`INCONCLUSIVE` map to explicit actions.

**Risk Acceptance**

- [ ] Risk is classified by severity, likelihood, blast radius, and reversibility.
- [ ] Data/payment/authorization changes enforce business hard gates.
- [ ] Exceptions record rationale, scope, expiry, owner, and rollback condition.
- [ ] Severe correctness violations are never downgraded to soft gates.
- [ ] Exhausted error budgets trigger release throttling and emergency exception policies.

**Observability and Recovery**

- [ ] Metrics include release/version/track labels.
- [ ] Logs/traces carry correlation IDs and deployment events.
- [ ] High-cardinality labels and unnecessary PII are excluded.
- [ ] Stable holds sufficient capacity to absorb rollback traffic.
- [ ] Runbooks exist for pause, abort, rollback, and reconciliation.
- [ ] Promotion decisions carry audit trails and accountable owners.

**Conclusion:** deployment thresholds must reflect both SLO targets and release-specific impact. Error budgets quantify remaining tolerable failure within the objective window; burn rates reveal how fast that budget is disappearing. Promotion gates should combine absolute SLOs, relative regressions against Stable, sample sizes, business invariants, capacity, and rollback readiness. When evidence falls short, hold the rollout at `INCONCLUSIVE`; when hard gates fail, stop and mitigate. Risk acceptance is valid only when scope, expiry, owner, and recovery triggers are explicitly documented.
