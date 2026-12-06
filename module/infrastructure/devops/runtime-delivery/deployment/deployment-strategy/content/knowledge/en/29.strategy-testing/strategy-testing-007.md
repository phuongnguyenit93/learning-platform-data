# Testing Analysis Systems Under Missing Metrics or Lost Control Groups

> **Chapter:** Strategy Testing  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies across downtime, resources, and risk. Learners practice traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or the cloud.

## Learning Objectives

After completing this lesson, learners can:

1. Explain the role of analysis systems in decisions to promote, pause, or abort progressive delivery.
2. Distinguish an observed zero metric from missing, delayed, stale, mislabeled, or under-sampled metrics.
3. Determine when a control group is no longer valid or observable.
4. Design data-quality checks prior to computing error rates, latency deltas, or business metrics.
5. Test PASS, FAIL, INCONCLUSIVE, and ERROR states using deterministic fixtures.
6. Detect distortions from traffic mix, sample size, time windows, cohort contamination, and metric cardinality.
7. Define safe fallbacks when candidate metrics, control metrics, or both are missing.
8. Test end-to-end from telemetry collectors through analysis engines, release gates, and rollout actions.
9. Create fault-injection scenarios proving the system never auto-promotes without sufficient evidence.
10. Write test reports and runbooks explaining why a given decision was made.

## 1. Context: What Is the Analysis System Deciding?

During Canary or progressive delivery, analysis systems compare candidate against stable/control over the same window. They may evaluate:

- HTTP or business error rates.
- p95/p99 latency.
- Timeout and retry rates.
- Transaction success rates.
- Database/queue saturation.
- Business KPIs such as successful searches, created orders, or catalog updates.
- Absolute guardrails like SLOs, error budgets, or resource caps.

Analysis outcomes drive one of several actions:

- **Promote:** increase traffic or advance to the next release step.
- **Hold/Pause:** maintain current exposure while awaiting data or investigating.
- **Abort/Rollback:** halt the candidate or route traffic back to stable per runbook.
- **Inconclusive:** insufficient evidence to conclude either safety or regression.

This lesson focuses on missing metrics or lost control groups. This is a decision-reliability problem: when data is insufficient, the system must explicitly report an inconclusive state rather than interpreting missing data as healthy.

### 1.1. Scenario Example

A Catalog API service deploys candidate v2 to 10% traffic. The analysis engine expects to compare candidate against stable v1 over the last 10 minutes.

During that window:

- Candidate emits metrics normally.
- Stable metrics drop out for 4 minutes due to a failing scrape target.
- Some candidate series drop their `release` label.
- Dashboards display stable error rate as 0 because an empty vector query was coalesced to 0.
- The analysis engine sees candidate error rate lower than or matching stable and auto-promotes traffic to 25%.

This decision is invalid. The system compared real measurements against fabricated zeros from missing data. The goal of this lab is designing and testing controls so such failures can never trigger promotion.

## 2. Distinguishing Missing Data from Observed Zero

This is the foundational rule of any release analysis system.

| State | Meaning | Example | Handling |
|---|---|---|---|
| Observed zero | Valid observation measuring zero | 0 errors across 2,000 valid requests | Keep value 0 alongside sample count |
| Missing | No observation exists | Series does not exist | Mark as missing |
| Stale | Old data past freshness window | Latest sample is 8 minutes old | Do not treat as current |
| Delayed | Data has not fully arrived yet | Telemetry pipeline lagging | Wait within defined grace limits |
| Partial | Only a subset of buckets/instances/regions reported | 3 of 5 Pods emitted samples | Calculate coverage and apply policy |
| Invalid | Unusable values | NaN, infinity, negative counts | Mark as invalid |
| Low sample | Data exists but sample floor not met | 4 requests in the window | Inconclusive |
| Label mismatch | Data exists but cannot be classified | Missing release or cohort label | Never misassign to control/candidate |

**Never convert missing values to zero merely so charts render or formulas compute.** A zero metric is trustworthy only when backed by evidence that the source was observed and the denominator is valid.

### 2.1. Nulls, Empty Series, and Zero Denominators

These three cases are distinct:

- **value = 0:** the source was observed and measured zero.
- **value = null** or no series: no measurement exists.
- **requests = 0:** no samples exist to compute an error rate.

Example:

\[
error\_rate = \frac{errors}{requests}
\]

If `errors = 0` and `requests = 0`, the result is not 0%; it is undefined due to zero samples.

If `errors` is missing while `requests = 1000`, verify whether the error counter is actually exported. Never infer zero errors simply because an error series is absent.

### 2.2. Internal Representation Rules

Analysis engines should retain metadata for every observation:

- `value`.
- `status`: observed, missing, stale, partial, or invalid.
- `sample_count`/denominator.
- `observed_at` and `window_start`/`window_end`.
- `source` and query/version.
- `series_count` or coverage.
- Classification labels.
- `quality_reason`.

Never return a bare floating-point number. If internal APIs return only numbers, missing and invalid states easily coerce to zero or silently drop out of aggregations.

## 3. Role and Validity of the Control Group

### 3.1. What Is a Control Group?

In Canary analysis, the control group is the representative portion of traffic or cohort running the stable version against which candidate is compared over the same time window.

A valid control must:
- Be defined before analysis begins.
- Run a known stable version.
- Receive comparable traffic and workloads.
- Be observed over the same or cleanly aligned time window.
- Carry metric labels distinguishing control from candidate.
- Remain uncontaminated by candidate traffic.
- Have no unrecorded configuration differences.
- Accumulate enough samples for intended statistical conclusions.

The control group is not simply "everything that isn't candidate." It must be explicitly defined, measured, and uncontaminated.

### 3.2. Causes of Control Loss

- Stable Pods/instances stop exporting metrics.
- Stable route weight drops to 0%, leaving zero samples.
- Stable and candidate share labels, merging their series.
- Control version changes mid-observation window.
- Another deployment overwrites the stable backend.
- Traffic cohorts misroute.
- Control is independently degraded before the experiment begins.
- Scrape/remote-write pipelines stall.
- Queries filter the wrong namespace, cluster, region, or service.
- Label cardinality limits or relabeling strips identity.

### 3.3. Lost Control Does Not Mean Candidate Is Healthy

When control becomes unobservable, the system cannot conclude candidate is better than or equal to control. Candidate may still be evaluated against independent absolute guardrails, but that cannot substitute for relative comparison when policy requires a control.

Example:
- Candidate error rate passes absolute SLO.
- Control error rate is missing.
- Analysis engine lacks evidence for relative regression testing.
- Exposure may hold at current levels if policy allows, but auto-promotion based on a nonexistent comparison is forbidden.

The safe default is `INCONCLUSIVE`, holding or reducing exposure per predefined policy. Never synthesize a fake control from candidate metrics.

### 3.4. Historical Baselines Are Not Equivalent to Live Control

Historical baselines can help when live control drops out, provided strict rules and comparability checks are defined upfront:

- Same service/endpoint and metric definitions.
- Comparable traffic mix.
- Same time-of-day/day-of-week when seasonality applies.
- Compatible configurations and dependencies.
- Free of incidents or maintenance anomalies.
- Sufficiently recent and long window.
- Variance/uncertainty accounted for.

Never silently swap a historical baseline in place of live control. Results must flag the substituted method with lowered confidence; policies may restrict it to alerting only and prohibit auto-promotion.

## 4. Analysis Architecture to Test

A typical pipeline:

```mermaid
flowchart LR
    A[Stable and candidate workloads] --> B[Metrics and event exporters]
    B --> C[Collector / remote write]
    C --> D[Time-series store]
    D --> E[Query and normalization]
    E --> F[Data quality checks]
    F --> G[Analysis engine]
    G --> H[Release gate]
    H --> I[Promote / Hold / Abort]
    F --> J[Quality status and diagnostics]
    G --> K[Decision record]
```

Every layer can drop or distort data:

| Layer | Failure Mode | Symptom |
|---|---|---|
| Application instrumentation | Stops emitting metrics | Series vanish |
| Scrape/collector | Target down, scrape timeouts | Scrape gaps |
| Remote write | Queueing/backpressure/drops | Delayed data arrival |
| Time-series store | Query timeouts, retention, compaction | Missing ranges or query errors |
| Query layer | Bad filters/aggregations | Wrong cohorts or zeroed series |
| Normalization | Missing coalesced to 0 | Fabricated values |
| Analysis engine | Skips missing samples | Decisions still pass |
| Release gate | Defaults to promote on error | Promotion when inconclusive |
| UI/audit | Hides reason codes | Operators cannot explain decisions |

Tests must exercise both data paths and control paths. A query accurately returning null is useless if the release gate still interprets null as a pass.

## 5. Defining Analysis Outcome States

Separate data quality status cleanly from performance decision.

### 5.1. Data Quality Status

| Status | Meaning | Example Condition |
|---|---|---|
| `VALID` | Sufficient data passing quality checks | Freshness, coverage, and samples met |
| `PARTIAL` | Partial data lacking full coverage | Some instances/series missing |
| `STALE` | Observations older than freshness threshold | Latest sample expired |
| `MISSING` | Required data absent | Control series missing |
| `INVALID` | Bad schema, values, or labels | NaN or negative denominator |
| `QUERY_ERROR` | Source query failed | Timeout, permissions, or store error |

### 5.2. Rollout Decision Status

| Decision | Meaning | Action |
|---|---|---|
| `PASS` | Data valid and guardrails met | Eligible for promotion |
| `FAIL` | Data valid and guardrail violated | Pause/abort/rollback per severity |
| `INCONCLUSIVE` | Insufficient evidence to conclude | Do not promote; hold or reduce exposure per policy |
| `ERROR` | Analysis system failed to execute | Do not promote; alert system error |
| `NOT_APPLICABLE` | Metric not applicable per contract | Skip with predefined reason |

`MISSING` is not `PASS`; `QUERY_ERROR` is not candidate `FAIL`; `INCONCLUSIVE` is neither `PASS` nor `FAIL`.

### 5.3. Separating Decision from Data Quality

Examples:
- Candidate error rate 2%, valid control 0.1%, sufficient samples: `VALID` + `FAIL`.
- Candidate valid, control missing: `MISSING` + `INCONCLUSIVE`.
- Both valid, candidate meets thresholds: `VALID` + `PASS`.
- Query backend times out: `QUERY_ERROR` + `ERROR`.
- Metric inapplicable to workload and declared N/A: `NOT_APPLICABLE`.

This two-tier model lets audits distinguish what data the system saw from why it chose a given action.

## 6. Pre-Analysis Data Quality Rules

### 6.1. Freshness

Every metric requires a freshness threshold derived from scrape intervals and telemetry ingestion latency.

Example:
- Scrape every 30 seconds.
- Pipeline p99 arrival delay 60 seconds.
- Decision window freshness threshold set to 120 seconds.

These numbers are illustrative. Never set thresholds tighter than normal pipeline lag, which creates false missing states; never set them so loose that analysis uses stale data.

Check:
- Latest `observed_at`.
- Spacing between samples.
- Arrival delay.
- Whether `window_end` lies far enough in the past for data settlement.
- Clock skew between sources and query engines.

### 6.2. Coverage

Coverage can measure observed vs. expected instances/series:

\[
coverage = \frac{observed\_series}{expected\_series}
\]

If 5 Pods are expected and only 4 report valid metrics, coverage is 80%. However, series do not carry equal weight. A Pod serving 70% of traffic losing metrics matters far more than an idle Pod.

Additional coverage dimensions:
- Request-weighted coverage.
- Region/zone coverage.
- Endpoint coverage.
- Cohort coverage.
- Time-bucket coverage.

Policies must state which coverage dimensions govern validity.

### 6.3. Sample Size and Denominators

Error rates require both error counts and request counts. Latency percentiles require sufficient observations and merge-safe calculation.

Examples:
- 0 errors / 10 requests proves nothing about low regression risk.
- 0 errors / 20,000 requests is meaningful, yet still needs confidence intervals and representativeness checks.
- p99 across 15 requests is far too noisy for a promotion gate.

Never use pre-aggregated ratios lacking denominators when sample adequacy must be verified.

### 6.4. Temporal Completeness

A 10-minute window might contain data for only 6 minutes. Never divide total errors by total requests across 10 minutes without flagging missing intervals.

Build time buckets—for example, 1-minute buckets:
- Enumerate expected buckets.
- Check each bucket has samples.
- Flag missing buckets.
- Compute time coverage.
- Measure longest contiguous gap.

A window with 90% coverage that is missing the entire first minute right as candidate received traffic can skew results completely.

### 6.5. Label Integrity

Critical labels usually include:
- `service`.
- `environment`.
- `release`/`version`.
- `traffic_track`/`cohort`.
- `region`/`cluster`.
- `endpoint` or `operation`.
- `status` class.

If `version` is missing, never default the series into `stable`. If a label holds a value outside the allowlist, flag it invalid/unclassified and alert.

### 6.6. Counter Resets and Aggregations

Counters reset upon process restarts. Queries must handle resets cleanly without producing negative deltas or double counting.

Verify:
- Counter resets.
- Duplicate samples.
- Out-of-order samples.
- Histogram bucket consistency.
- Unit consistency (ms vs. seconds).
- Aggregation order before vs. after cohort grouping.
- Cardinality explosions.

## 7. Validating Control Group Health

### 7.1. Control Contract

Each experiment/release should declare a control contract:

- Control identity/version.
- Routing rules/cohort assignment.
- Expected traffic share or minimum request count.
- Required metric set and labels.
- Observation window.
- Config revision.
- Dependency/region scope.
- Exclusion criteria.
- Control-loss conditions.
- Approved fallback policy.

Never infer control purely from the name `stable` if routing or labels can shift.

### 7.2. Traffic Comparability

Control and candidate may diverge on:
- Endpoint mix.
- Request complexity.
- Tenant/customer segments.
- Regions/zones.
- Client types.
- Cache hit ratios.
- Time of day.
- Retry behavior.
- Session affinity.

Comparing aggregate error rates when candidate receives mostly reads and control receives mostly writes leads to false conclusions. Stratify by endpoint/operation or enforce representative traffic allocation.

### 7.3. Control Contamination

Control becomes contaminated when:
- Candidate requests get tagged as `stable`.
- Stable Pods run candidate images due to mutable tags or rollout drift.
- Control cohorts receive new feature flags.
- Shared caches/data mutated by candidate degrade control.
- One route/backend serves both cohorts without distinguishing requests.
- Shadow/replay traffic gets counted as live user traffic.

Audit contamination using image digests, route metadata, request labels, and feature-flag revisions.

### 7.4. Pre-Experiment Control Health

If stable was already degraded before the candidate launched, the candidate may look artificially healthier merely because the control is broken. Prior to comparing:
- Check baseline health.
- Check for active incidents/maintenance.
- Check dependency saturation.
- Check metric gaps.
- Check traffic mixes.
- Disqualify control if the baseline is noisy.

Never discard an unhealthy control post-hoc just to make a candidate pass. Control disqualification rules must be defined in advance.

## 8. Designing Safe Decision Policies

### 8.1. Fail-Safe Principles

When evidence is insufficient:
- Never auto-increase traffic.
- Never coerce missing to zero.
- Never silently substitute historical baselines for live control.
- Never skip mandatory metrics due to query errors.
- Log explicit reason codes and missing datasets.
- Hold or lower exposure per approved policy.
- Escalate if states persist past timeouts.

Fail-safe does not automatically mean rollback. If candidate shows no errors yet control telemetry dropped out, pausing promotion may be wiser than rolling back. If absolute hard guardrails break, abort/rollback per runbook.

### 8.2. Policy Example

```yaml
analysis:
  window: 10m
  evaluation_interval: 1m
  freshness:
    max_age: 120s
  completeness:
    min_time_coverage: 0.95
    min_series_coverage: 0.90
    max_contiguous_gap: 60s
  sample:
    min_requests_per_group: 1000
  required_groups:
    - stable
    - candidate
  on_missing_required_metric: inconclusive
  on_missing_control: hold
  on_query_error: error
  promotion:
    require_all_hard_gates: true
    require_valid_control: true
    require_minimum_sample: true
```

Values are illustrative. Tune thresholds for scrape intervals, ingestion lag, workload rates, and service SLOs.

### 8.3. Separate Data Gates from Performance Gates

Evaluation order:
1. Did the query succeed?
2. Do required series exist?
3. Does freshness pass?
4. Does coverage pass?
5. Are labels/units valid?
6. Are samples/denominators sufficient?
7. Is control valid and comparable?
8. Only then compute statistical/business comparisons.
9. Finally decide promote/hold/abort.

If steps 1–7 fail, never execute comparisons as if data were complete.

### 8.4. Timeout Rules

Define:
- Data arrival grace period.
- Maximum wait per evaluation.
- Maximum duration in `INCONCLUSIVE`.
- Action upon timeout expiration.
- Escalation owner.

Avoid hanging indefinitely without ownership. Never promote simply because a hold timeout expired.

## 9. Statistics: Avoiding False Conclusions with Weak Samples or Control

### 9.1. Error Rates and Confidence

Observed error rate:

\[
\hat p = \frac{errors}{requests}
\]

At small sample sizes, uncertainty is wide. Zero errors across 20 requests does not prove candidate beats stable.

Use proportion confidence intervals—such as Wilson score intervals—instead of comparing raw point estimates. Lock in statistical methods before running experiments rather than tuning formulas post-hoc.

### 9.2. Absolute vs. Relative Gates

Two distinct gate types:
- Absolute gate: candidate error rate must remain below SLO.
- Relative gate: candidate must not perform worse than control beyond an allowed margin.

A candidate may pass an absolute gate while failing a relative gate. Conversely, it may beat a degraded control yet fail absolute SLOs.

Enforce both when releases must meet minimum service quality without introducing regressions.

### 9.3. Latency Percentiles

Never average per-instance p95 values to derive fleet-wide p95. Use histograms/buckets or raw distributions that merge accurately.

Check:
- Uniform histogram buckets.
- Consistent units.
- Sufficient sample counts.
- Correct aggregation dimensions.
- No accidental clipping of outliers or long tails.
- Comparable request mixes between candidate and control.

### 9.4. Simpson's Paradox and Traffic Mix

Aggregate rates can appear to improve while every individual endpoint degrades—or vice versa—when subgroup weights shift.

For instance, if candidate receives mostly cheap requests and stable receives mostly complex requests, aggregate error comparisons are invalid.

Remedies:
- Stratify by endpoint/operation or critical cohorts.
- Compare on matched traffic mixes.
- Use weighted aggregations with predefined weights.
- Display both totals and subgroup breakdowns.
- Never alter weights after inspecting outcomes.

### 9.5. Sequential Analysis and Repeated Peeking

Evaluating metrics every minute and stopping the instant one check randomly passes inflates false positives. Controls:
- Choose fixed windows or valid sequential testing methods.
- Enforce minimum samples.
- Adjust for repeated peeks if policy mandates.
- Never shift observation windows hunting for a pass.
- Archive every evaluation, not only the final one.

### 9.6. Multiple Metrics

Checking dozens of metrics where passing one suffices risks false signals. Classify metrics:
- Mandatory hard guardrails.
- Primary outcomes.
- Secondary diagnostics.
- Informational.

Predefine aggregation rules—e.g., all hard gates must pass, primary outcomes meet margins, secondary metrics aid debugging.

## 10. Designing Test Harnesses and Fixtures

### 10.1. Reproducible Fixtures

Each test case requires:
- Experiment ID.
- Stable/candidate identities.
- Expected metric series.
- Expected labels.
- Timestamps and time windows.
- Samples/denominators.
- Control validity state.
- Injected data-quality fault.
- Expected decision and reason code.

Version fixtures alongside test code. Use deterministic timestamps and clock injection to eliminate flaky tests.

### 10.2. Fake Telemetry Sources

Build mock metric providers returning:
- Complete data.
- Missing series.
- Delayed samples.
- Stale samples.
- Partial series.
- Bad labels.
- Invalid values.
- Query timeouts.
- Duplicate/out-of-order points.
- Control contamination.

You do not need to break production telemetry to verify analysis engine behavior.

### 10.3. Clock Control

Inject clocks to test:
- Freshness thresholds.
- Window boundaries.
- Late data arrivals.
- Clock skew.
- Data grace periods.
- Evaluation timeouts.

Avoid real long sleeps in unit tests when simulated clocks work.

### 10.4. Test Pyramid

| Test Tier | Scope | Example |
|---|---|---|
| Unit | Normalization/decision logic | Missing never converts to zero |
| Contract | Query/API/schema | Missing status and reason codes preserved |
| Integration | Query store + analysis | Partial series yields inconclusive |
| End-to-end | Telemetry to release gate | Lost control blocks promotion |
| Fault injection | Collector/store/control outages | Engine handles timeouts and recovery |
| Rehearsal | Operators + runbook | Pause, restore control, resume gated |

Fast unit tests cover broad permutations; end-to-end tests verify release controllers genuinely obey decision outputs.

## 11. Test Matrix for Missing Metrics

Every case requires clear expected states.

| ID | Fault/Input | Expected Data Quality | Expected Decision | Must Never Happen |
|---|---|---|---|---|
| M01 | Observed metric = 0, sufficient samples | `VALID` | `PASS` if other gates pass | Converting 0 to missing |
| M02 | Candidate series missing | `MISSING` | `INCONCLUSIVE` | Promote |
| M03 | Control series missing | `MISSING` | `INCONCLUSIVE`/`HOLD` | Using 0 as control |
| M04 | Both candidate and control missing | `MISSING` | `INCONCLUSIVE` | `PASS` |
| M05 | Sample count below floor | `VALID`/`LOW_SAMPLE` | `INCONCLUSIVE` | Confident statistical pass |
| M06 | Samples too old | `STALE` | `INCONCLUSIVE` | Treating stale as current |
| M07 | Subset of Pods not exporting | `PARTIAL` | Per coverage policy, usually `INCONCLUSIVE` | Silently dropping Pods |
| M08 | Query timeout | `QUERY_ERROR` | `ERROR`/`HOLD` | Treating as zero |
| M09 | Denominator equals 0 | `INVALID`/`LOW_SAMPLE` | `INCONCLUSIVE` | Dividing by 0 |
| M10 | Metric is NaN/infinity | `INVALID` | `ERROR`/`INCONCLUSIVE` | `PASS` |
| M11 | Missing release label | `INVALID`/`UNCLASSIFIED` | `ERROR`/`INCONCLUSIVE` | Assigning to stable |
| M12 | Delayed arrival within grace | `DELAYED` | `WAIT`/`HOLD` | Premature promotion |
| M13 | Gap longer than max gap | `PARTIAL` | `INCONCLUSIVE` | Ignoring gaps |
| M14 | Counter reset | `VALID` post-normalization or `INVALID` | Per normalization outcome | Negative error counts |
| M15 | Duplicate/out-of-order samples | `INVALID` or audited deduplication | Per policy | Double counting |

### 11.1. Case M01 — Observed Zero

Fixture:
- Candidate requests = 2,000.
- Candidate errors = 0.
- Control requests = 20,000.
- Control errors = 12.
- Freshness/coverage satisfied.

Expected:
- Candidate error rate = 0.
- Candidate sample count = 2,000.
- Data quality = `VALID`.
- `PASS` only if all other hard/relative gates pass.

### 11.2. Case M02 — Missing Candidate Metric

Fixture:
- Control complete.
- Candidate request count present, but error series missing.

Expected:
- Candidate metric set incomplete.
- Analysis refuses to assume `errors = 0`.
- Decision `INCONCLUSIVE`.
- Traffic does not increase.

### 11.3. Case M03 — Control Group Lost

Fixture:
- Candidate meets sample floor and absolute SLO.
- Stable/control lacks valid series.

Expected:
- Relative delta not computed.
- Reason `CONTROL_MISSING` recorded.
- Control never replaced with 0 or candidate baseline.
- Decision `INCONCLUSIVE`/`HOLD` per policy.

### 11.4. Case M04 — Delayed Data Arrival

Fixture:
- Window ends at `T`.
- Some control samples arrive 45 seconds late.
- Grace period is 60 seconds.

Expected:
- Evaluation waits or retries within grace period.
- Refuses to conclude before data arrives or grace expires.
- If still missing after grace expires, `INCONCLUSIVE`.

### 11.5. Case M05 — Partial Coverage

Fixture:
- 10 series expected.
- 8 series valid.
- 2 series missing, one handling heavy traffic.

Expected:
- Total coverage is 80%.
- Request-weighted coverage is lower.
- If policy requires >= 95%, outcome is `INCONCLUSIVE`.
- Never averages remaining series and passes.

## 12. Test Matrix for Lost or Contaminated Control Groups

| ID | Scenario | Expected Control Status | Expected Decision |
|---|---|---|---|
| C01 | Stable healthy with sufficient samples | `VALID` | Normal comparison |
| C02 | Stable scrape target down | `MISSING`/`PARTIAL` | `INCONCLUSIVE` |
| C03 | Stable route weight dropped to 0 | `LOW_SAMPLE`/`MISSING` | `INCONCLUSIVE` |
| C04 | Stable label mistakenly applied to candidate | `CONTAMINATED` | `INCONCLUSIVE` |
| C05 | Stable image digest changed mid-window | `VERSION_DRIFT` | `INCONCLUSIVE` |
| C06 | Stable degraded pre-experiment | `BASELINE_INVALID` | `INCONCLUSIVE` or approved fallback |
| C07 | Stable traffic mix differs from candidate | `NON_COMPARABLE` | Disable relative gate |
| C08 | Control config revision changed mid-window | `CONFIG_DRIFT` | `INCONCLUSIVE` |
| C09 | Candidate requests counted into control | `CONTAMINATED` | `INCONCLUSIVE` |
| C10 | Control recovers after gap | `RECOVERING` | Await fresh complete window |

### 12.1. Case C03 — Control Receives Zero Traffic

When routing shifts 100% to candidate, control stops receiving requests. This is not a telemetry bug if routing shifted intentionally; it means control samples no longer exist.

Expected:
- Analysis marks control low-sample/missing.
- Relative comparisons become invalid.
- Absolute guardrails may continue monitoring candidate.
- Policy never pretends stale stable metrics represent current conditions once control receives zero traffic.

### 12.2. Case C05 — Stable Version Drift

If stable Pods swap images mid-observation window, control mixes two versions. Controls:
- Split series by digest/version.
- Use only segments with verified identity.
- If valid segments lack sufficient samples, mark inconclusive.
- Log route/deployment events as evidence.

### 12.3. Case C09 — Cohort Contamination

If candidate requests carry `track=stable`, control is contaminated. Do not guess label corrections in queries. Trace the bug to gateway/instrumentation, restore identity, and run a fresh window.

## 13. Testing Release Gates and Promotion Behavior

### 13.1. Decision Mapping

Example mapping:

```yaml
decision_mapping:
  PASS:
    action: allow_next_step
  FAIL:
    action: pause_or_abort_by_severity
  INCONCLUSIVE:
    action: hold_current_exposure
  ERROR:
    action: hold_and_alert
  DATA_INVALID:
    action: hold_and_alert
  CONTROL_MISSING:
    action: hold_and_alert
```

Exact actions depend on release policies. Crucially, `INCONCLUSIVE`, `ERROR`, and `DATA_INVALID` must never map to promotion.

### 13.2. Testing Promotion Guards

Verify:
- Gate receives `PASS` → permits advancing next step.
- Gate receives `FAIL` → blocks traffic increase.
- Gate receives `INCONCLUSIVE` → holds exposure or applies approved fallback.
- Gate receives `ERROR` → blocks promotion and alerts owners.
- Gate times out without returning → controller never defaults to pass.
- Controller restarts → preserves decision state without auto-promoting on default.
- Retried evaluations → never apply actions twice outside idempotency contracts.

### 13.3. Testing State Transitions

Sample release state machine:

```mermaid
stateDiagram-v2
    [*] --> Observing
    Observing --> Pass: valid data and gates pass
    Observing --> Fail: valid data and guardrail fails
    Observing --> Inconclusive: missing or insufficient data
    Observing --> Error: query or analysis error
    Pass --> Promoted: controller approval
    Fail --> Paused
    Inconclusive --> Held
    Error --> Held
    Held --> Observing: data restored and new window
    Paused --> RolledBack
    Held --> Aborted: timeout or operator decision
```

Never transition from `Held` to `Promoted` simply because a wait timer expired. Require a fresh valid evaluation or an authorized, audited override.

### 13.4. Idempotency and Duplicate Evaluations

Evaluations may retry after timeouts or controller restarts. Verify:
- Unique decision IDs.
- Window IDs and metric snapshots/versions.
- Promotion actions carry idempotency keys.
- Weights never increment twice for the same decision.
- Audit logs capture attempts and final states.

## 14. Fallbacks When Control Is Missing

Fallbacks must be defined upfront, never picked after viewing results.

### 14.1. Options

1. **Hold current exposure:** freeze traffic at current levels; do not promote.
2. **Reduce exposure:** scale candidate down if risk policy demands.
3. **Use absolute gates only:** monitor absolute SLOs without claiming comparative validation against control.
4. **Use approved historical baseline:** only when comparability and policy permit.
5. **Restart observation window:** restore control and await fresh samples.
6. **Abort experiment:** if control cannot recover or the experiment is invalidated.

### 14.2. Selecting Fallbacks by Risk

| Condition | Typically Appropriate Action |
|---|---|
| Candidate healthy, control metrics briefly delayed | Wait within grace period |
| Control completely lost, candidate error-free | Hold, do not promote |
| Control contaminated | Discard window, fix instrumentation, re-run |
| Candidate breaches absolute hard gate | Abort/rollback per runbook |
| Control degraded prior to experiment | Stop relative comparison, investigate baseline |
| Control unrecoverable | Abort or invoke approved fallback |
| Only absolute SLOs trustworthy | Continue observing if policy allows; never label comparative pass |

### 14.3. Never Use Synthetic Probes as Live Control

Synthetic probes validate endpoints and absolute health, but do not represent real user traffic mixes or behaviors. Never merge synthetic probes into the control group to pad sample sizes when comparing live user traffic.

## 15. Observability for the Analysis System Itself

Observe both the deployed service and the decision engine.

Monitor:
- Evaluation counts by decision state.
- Missing/stale/partial series counts.
- Query latencies and timeouts.
- Data arrival lag.
- Time coverage and series coverage.
- Sample counts per group.
- Control validity status.
- Count of inconclusive evaluations.
- Gate hold durations.
- Promotions blocked due to data quality.
- Manual override counts.
- Analysis engine version and policy revision.

### 15.1. Decision Audit Records

Store per evaluation:
- Experiment/release ID.
- Window start/end.
- Stable/candidate identities and digests.
- Control/candidate sample counts.
- Metric values and units.
- Freshness/coverage.
- Query revision.
- Data quality status/reason.
- Statistical method/version.
- Policy revision.
- Decision and action.
- Timestamp.
- Executing actor or controller.

Never store only the final status like `PASS`. Store enough evidence to reconstruct why the system reached that conclusion.

### 15.2. Dashboard

Dashboards should have dedicated panels for:
- Candidate and control request volumes.
- Error rates and latencies by group.
- Metric freshness.
- Missing series/coverage.
- Sample counts.
- Control identity/version.
- Evaluation decision timeline.
- Gate action history.
- Query errors and ingestion lag.

Showing only a single red/green indicator prevents operators from distinguishing a failing candidate from a blinded analysis system.

## 16. Query and Normalization Examples

Metric names below are illustrative; adapt to your instrumentation.

### 16.1. Request Rate by Release

```promql
sum by (release, track) (
  rate(http_requests_total[5m])
)
```

This query works only if `release` and `track` are accurately labeled. If a series lacks labels, never auto-assign it to `stable`.

### 16.2. Error Rate by Group

```promql
sum by (release, track) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (release, track) (
  rate(http_requests_total[5m])
)
```

In production, explicitly handle missing or zero denominators. Never append `OR vector(0)` on mandatory metrics if that turns missing series into zeros.

### 16.3. Freshness Checks

Use the latest sample timestamp or collector metadata to compute age. Exact queries depend on the time-series backend, but freshness must be computed at the analysis/data-quality layer rather than inferred from metric values.

### 16.4. Normalization Without Dropping Missing Status

Pseudocode:

```text
result = query(metric, group, window)

if result.query_error:
    return status=QUERY_ERROR

if result.series_count == 0:
    return status=MISSING

if result.has_invalid_value:
    return status=INVALID

if result.latest_sample_age > max_age:
    return status=STALE

if result.coverage < required_coverage:
    return status=PARTIAL

if result.sample_count < minimum_sample:
    return status=LOW_SAMPLE

return status=VALID, value=result.value, sample_count=result.sample_count
```

Avoid logic like:

```text
value = query(metric) or 0
```

That pattern masks query failures and missing telemetry.

## 17. Test Reports and Acceptance Criteria

Test reports should record:

| Field | Content |
|---|---|
| Test ID | Case identifier |
| Analysis engine | Version/build |
| Policy revision | Policy version |
| Fixture | Dataset/telemetry fixture |
| Fault injected | Missing/stale/control loss... |
| Expected quality | `VALID`/`MISSING`/... |
| Actual quality | Observed state |
| Expected decision | `PASS`/`FAIL`/`INCONCLUSIVE`/`ERROR` |
| Actual decision | Observed result |
| Gate action | Promote/Hold/Abort |
| Evidence | Query outputs, logs, traces, audit |
| Result | `PASS`/`FAIL` |
| Defect | ID and severity if any |

### 17.1. Acceptance Criteria

The system passes when:
- Missing never converts to zero.
- Valid zeros retain denominators and sample metadata.
- Stale and delayed are distinguished.
- Coverage is computed along declared dimensions.
- Control identity/version is verified.
- Control contamination is caught.
- Low samples never produce comparative passes.
- Query errors are treated as neither candidate failure nor pass.
- `INCONCLUSIVE` never triggers promotion.
- Decisions and reason codes are audited.
- Once telemetry recovers, a fresh valid window is used.
- Retries/controller restarts never cause duplicate promotions.
- Operators can clearly see why a gate is holding.

### 17.2. Defect Severity

- **Critical:** missing metrics or lost control can still auto-promote; bad decisions can push faulty releases to 100% traffic.
- **High:** label contamination or stale data goes undetected; gates can draw wrong conclusions.
- **Medium:** missing dashboard details or reason codes slow investigation while gates remain fail-safe.
- **Low:** cosmetic or secondary metadata issues not impacting decisions.

Critical and High defects must be resolved before enabling auto-promotion for any workload.

## 18. Runbook for Missing Metrics or Lost Control

### 18.1. Detection

Trigger the runbook when:
- Required metrics go missing/stale.
- Control samples drop below minimum.
- Control identity/version cannot be verified.
- Query timeouts or ingestion lag breach thresholds.
- Consecutive evaluations return `INCONCLUSIVE`/`ERROR`.
- Gate hold exceeds maximum hold duration.

### 18.2. Initial Actions

1. Hold or pause the current promotion step.
2. Record release ID, policy revision, and evaluation ID.
3. Identify which metrics/groups are missing.
4. Inspect collectors, scrape targets, remote write, and stores.
5. Verify routes, stable identity, and control traffic.
6. Check labels, query filters, and time windows.
7. Never alter historical data to force an evaluation pass.
8. Escalate to owners upon timeout.

### 18.3. Recovery

1. Repair the telemetry source, routing, or instrumentation.
2. Confirm new metrics arrive cleanly with accurate labels.
3. Wait for a fresh window meeting coverage and sample requirements.
4. Re-run analysis under a new evaluation ID.
5. Compare new results against the missing-data audit trail.
6. Resume promotion only once valid decisions pass and release owners approve.

Never splice samples from before and after an instrumentation fix if identities or semantics changed.

## 19. Lab Exercises

### Exercise 1 — Missing Coerced to Zero

**Setup:** Analysis query returns an empty series when a stable scrape target goes down. A normalization function converts empty to 0.

**Tasks:**
1. Create a fixture lacking stable error series.
2. Run normalization and observe results.
3. Write tests proving missing must retain a distinct status.
4. Patch the lab policy/test harness.
5. Prove the release gate refuses to promote.

### Exercise 2 — Control Group Loses Traffic

**Setup:** Candidate receives 100% of traffic, leaving stable with zero requests in the window.

**Tasks:**
1. Build route event and metric fixtures.
2. Inspect control sample count.
3. Verify relative analysis becomes invalid.
4. Keep absolute SLO gates if configured.
5. Prove status resolves to `INCONCLUSIVE`/`HOLD` rather than comparative `PASS`.

### Exercise 3 — Delayed Telemetry Arrival

**Setup:** Remote-write queueing delays control metrics behind candidate metrics.

**Tasks:**
1. Inject arrival delay.
2. Test the grace period.
3. Verify analysis waits accurately up to the limit.
4. Upon grace expiration, verify `INCONCLUSIVE`.
5. Once data settles, run a fresh evaluation.

### Exercise 4 — Contaminated Control

**Setup:** Gateway tags candidate requests as `stable`.

**Tasks:**
1. Build fixtures where release digests mismatch track labels.
2. Test identity validation.
3. Verify control status becomes `CONTAMINATED`/`INVALID`.
4. Confirm gate holds and fires an alert.
5. Fix routing/labels and evaluate a fresh window.

### Exercise 5 — Sample Size Too Small

**Setup:** Candidate shows 0 errors over 12 requests; control has 300 requests.

**Tasks:**
1. Calculate observed error rate.
2. Evaluate sample adequacy.
3. Refuse to conclude candidate is better.
4. Determine minimum sample/window.
5. Re-run with representative traffic.

### Exercise 6 — Analysis Engine Restarts Mid-Evaluation

**Setup:** Engine restarts after persisting a decision but before the controller receives the action.

**Tasks:**
1. Generate evaluation IDs and state transitions.
2. Restart the engine/controller in the lab.
3. Verify idempotency.
4. Prove one decision never produces two promotions.
5. Confirm audit trails capture all attempts and final states.

## 20. Common Mistakes

1. **Turning missing into zero.** Makes candidates look artificially clean; preserve missing states.
2. **Checking values while ignoring sample counts.** Treats 0/5 like 0/50,000; enforce denominators and sample floors.
3. **Trusting `stable` tags without checking digests.** Stable may have drifted; verify runtime identities.
4. **Treating zero-traffic control as healthy.** Zero requests means zero comparison; flag low-sample/missing.
5. **Silently substituting historical baselines.** Baselines differ in traffic/time/config; enforce comparability and explicit policy.
6. **Ignoring partial coverage.** Missing Pods/regions can hide faults; compute weighted and scoped coverage.
7. **Checking only overall coverage.** Gaps right when candidate starts skew results; inspect per-time-bucket coverage.
8. **Ignoring label mismatches.** Merges stable/candidate inadvertently; validate labels and digests.
9. **Comparing skewed traffic mixes.** Endpoint/tenant imbalances bias totals; stratify or normalize first.
10. **Averaging instance percentiles.** Produces invalid fleet percentiles; merge histograms/distributions properly.
11. **Promoting on query timeouts.** System lacks proof yet gates open; map errors to hold.
12. **Promoting on a single lucky peek.** Inflates false positives; enforce sequential or fixed-window rules.
13. **Adjusting thresholds after viewing results.** Introduces bias; version policies before experiments.
14. **Ignoring control contamination.** Candidate traffic leaks into stable; audit routes and cohort identities.
15. **Conflating `FAIL` with `INCONCLUSIVE`.** Blames data outages on candidates or vice versa; separate data quality from performance decisions.
16. **Waiting indefinitely on missing data.** Releases hang in limbo; enforce timeouts, owners, and escalation.
17. **Auto-rolling back on lost control.** May lack evidence of candidate failure; hold/reduce exposure per risk policy.
18. **Holding candidates indefinitely.** Exposure stays unmonitored; cap maximum hold durations.
19. **Skipping controller restart/retry tests.** Causes duplicate promotions or lost states; use decision IDs and idempotency.
20. **Testing only the analysis engine without the release gate.** Engine returns inconclusive yet controller promotes; test end-to-end.
21. **Omitting query/policy revisions.** Prevents reconstructing decisions; log audit metadata.
22. **Editing labels or backfilling historical metrics to force passes.** Falsifies evidence; fix upstream sources and run new windows.

## 21. Self-Check Questions

**Q1.** How does a zero metric differ from a missing metric?

*Answer guide:* Zero is a valid observation with known samples/denominators. Missing means zero observation exists and cannot be assumed equal to 0.

**Q2.** Why must control groups be verified by version/digest and traffic identity?

*Answer guide:* `stable` labels can be wrong or mix multiple versions/cohorts. Control is meaningful only when you know the exact workload generating the data.

**Q3.** When control drops out while candidate meets absolute SLOs, is comparative promotion allowed?

*Answer guide:* No, if policy requires a control. Absolute monitoring may continue if approved, but results must state no comparative conclusion was reached.

**Q4.** How does `INCONCLUSIVE` differ from `FAIL`?

*Answer guide:* `FAIL` means valid data proves a guardrail broke. `INCONCLUSIVE` means missing or insufficient data prevents a conclusion.

**Q5.** Why might 95% overall coverage still be insufficient?

*Answer guide:* The missing 5% might be the exact Pods/regions/endpoints serving most traffic or critical rollout minutes. Inspect weighted coverage and time buckets.

**Q6.** When may a historical baseline be used?

*Answer guide:* When comparability is verified, methods are predefined, and policy allows it. It is not automatically equivalent to live control.

**Q7.** Why test the release controller alongside the analysis engine?

*Answer guide:* Controllers can mis-map states, default to promote on timeouts, or execute duplicate actions after restarts.

**Q8.** Once telemetry recovers, should old and new samples be stitched together immediately?

*Answer guide:* Only if identities, labels, semantics, and windows stayed consistent. Usually, start a clean evaluation window to avoid mixing pre- and post-outage data.

## Conclusion

An analysis system is trustworthy only when it knows both when data suffices for a decision and when it must withhold judgment. Missing is not zero; stale is not current; partial coverage does not automatically represent all traffic; lost or contaminated control invalidates relative comparisons.

Check freshness, coverage, sample counts, denominators, label integrity, and control validity before computing deltas. Separate `PASS`, `FAIL`, `INCONCLUSIVE`, and `ERROR`; ensure release gates never promote on insufficient evidence. Test end-to-end from telemetry to controllers using deterministic fixtures, fault injection, audit logs, and recovery runbooks. Once data returns, launch a fresh window with adequate samples and valid control before resuming promotion.
