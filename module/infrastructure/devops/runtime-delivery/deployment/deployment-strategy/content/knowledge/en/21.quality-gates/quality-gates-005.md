# Handling Insufficient Data Without Defaulting to a Safe Deployment

**Chapter: Quality Gates**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, focusing on selecting and operating Recreate, Rolling Update, Blue-Green, and Canary strategies on Kubernetes or cloud. Before expanding a release, systems typically evaluate health checks, error rates, latency, business metrics, data compatibility, and infrastructure state. However, data sources can drop, lag, mislabel, lack samples, or fail to represent real traffic.

A quality gate is trustworthy only when its input data is fresh enough, complete enough, and properly scoped. **Absence of evidence of failure is not evidence of safety.** When data is insufficient, the right state is typically Unknown or Inconclusive; rollout expansion must be held until valid evidence arrives. Missing telemetry by itself does not prove the release is broken and does not automatically mandate immediate rollback. Separate the decision to halt expansion from the decision to shift traffic back to stable, based on risk level and remaining trustworthy safety signals.

## 1. Quality Gates Must Evaluate Evidence, Not Just Metric Values

A quality gate is a predefined set of conditions deciding whether a release can advance to the next step. A gate may use:

- Health/readiness and workload status.
- Error rate, latency, and saturation.
- Business invariants such as payment success rate or valid orders.
- Data/schema compatibility and replication lag.
- Security scans, artifact signatures, and policies.
- Infrastructure state, dependencies, and rollback readiness.
- Quality of the observability data used to evaluate those conditions.

If a dashboard has no error-rate data for the past 10 minutes, that cannot be interpreted as 0%. If synthetic checks stop running, service status does not automatically become Healthy. If the metrics pipeline lags, a flat line on a chart may just be stale retained samples.

Gates must answer two questions:

1. **Are the release conditions met?**
2. **Is the evidence used to conclude trustworthy enough?**

Only when both questions have valid answers should promotion be decided.

## 2. Distinguishing PASS, FAIL, and Insufficient-Evidence States

Avoid forcing every outcome into a Boolean. A practical model has these states:

| State | Meaning | Default Decision |
|---|---|---|
| PASS | Valid evidence and all mandatory conditions met | Eligible for promotion review |
| FAIL | Valid evidence shows a mandatory condition is violated | Halt gate; mitigate or rollback per policy |
| INCONCLUSIVE | Data exists but samples or certainty are insufficient | Hold rollout, collect more data |
| STALE | Data exists but exceeds freshness limit | Do not use for promotion; restore source |
| UNKNOWN | Missing data or unable to determine state | Do not promote; investigate |
| NOT_APPLICABLE | Gate does not apply per declared policy | Controlled skip with recorded reason |

These states are not interchangeable. Examples:

- 0% error rate with 0 requests is INCONCLUSIVE, not PASS.
- Metrics unscraped for 8 minutes are STALE or UNKNOWN, not PASS.
- 10 requests with no errors may fall short of minimum sample size.
- 10,000 requests with error rate exceeding a hard threshold is FAIL.
- A security gate declared inapplicable for a specific artifact type can be NOT_APPLICABLE, but only if authorized by policy.

### 2.1. Insufficient Data Differs From Unsafe Evidence

Distinguish three cases:

- **No bad evidence:** no errors observed yet, but data may be insufficient.
- **Good evidence:** complete, fresh, representative data with passing guardrails.
- **Bad evidence:** valid data confirming a violated condition.

Quality gates should only PASS in the second case. The first case must stay inconclusive. The third requires action proportional to severity.

## 3. Why Can Observability Data Be Insufficient?

Common causes:

| Issue | Symptom | Impact on Gate |
|---|---|---|
| Metrics scrape failure | Target down, series disappears | Unknown current metric |
| Pipeline ingestion lag | Old event timestamps, delayed data | Misjudges past state as present |
| Sampling | Only a fraction of traces/requests recorded | Unrepresentative sample or missed rare errors |
| Missing labels | Release ID/region/version empty | Cannot separate Candidate and Control |
| Cardinality/aggregation error | Series dropped or merged wrongly | Loses cohort distinction |
| Clock skew | Timestamps diverge across sources | Wrong event ordering/correlation |
| Low traffic | Few requests in window | Unreliable error/latency rates |
| Metric reset | Counter resets after restart | Rate miscalculated if query is unsuitable |
| Collector overload | Buffer drops, exporter queue full | Loses samples during high load |
| Dashboard stale cache | Chart not refreshed | Operators read old data as current |
| Schema change | Metric/label names change between releases | Queries return missing series |
| Region partition | One region stops sending telemetry | Aggregate misses an entire area |

Telemetry failures often strike during peak load or rollouts—precisely when evidence is needed most. Therefore, data quality must be an independent gate.

## 4. Defining an Evidence Contract for Every Gate

Each gate should explicitly declare what data it requires and how that data is verified.

An evidence contract should include:

| Attribute | Content |
|---|---|
| Gate ID | Stable identifier |
| Metric/Signal | Metric, event, or state to evaluate |
| Scope | Service, release, region, route, cohort, or workload |
| Source | Prometheus, tracing, log pipeline, Kubernetes API, synthetic monitor, or business system |
| Expected cadence | Expected update frequency |
| Freshness limit | Maximum accepted data age |
| Completeness | Required ratio of samples/targets/regions |
| Minimum sample | Minimum samples or data-sufficiency condition |
| Aggregation | Calculation method, percentiles, window, and denominator |
| Threshold | PASS/FAIL thresholds |
| Failure behavior | How to handle missing, stale, or failing sources |
| Owner | Accountable group |
| Policy revision | Version of the gate definition |

Do not let gate logic depend on unversioned dashboard queries. Queries, label schemas, aggregation windows, and thresholds must be reviewed as part of release policy.

## 5. Checking Freshness: Does the Data Still Reflect the Present?

Freshness is the recency of evidence. A numerically valid metric that is too old cannot confirm current state.

Example:

~~~text
now = 10:15:00
last_sample_timestamp = 10:08:00
freshness_limit = 2 minutes

sample_age = 7 minutes
result = STALE
~~~

Define freshness by signal type:

- Request-rate metrics may need updates every tens of seconds.
- Kubernetes workload status may need faster syncing than certain business reports.
- Business outcomes like refunds or chargebacks may have longer natural delays.
- Security scans apply to an artifact digest; they do not need continuous updates but must match the deployed artifact.
- Replication lag needs timestamps and state per region.

Do not apply one freshness limit to all data types. A metric with a 5-minute cadence cannot be marked stale after 30 seconds if the source emits no faster; conversely, a health check expected every 10 seconds that has been silent for 3 minutes is no longer current evidence.

### 5.1. Checking Timestamps and Clock Skew

When combining sources, know whether timestamps represent event time, scrape time, ingestion time, or query time.

Store separately:

- Event timestamp: when the event occurred.
- Observation timestamp: when the collector observed it.
- Ingestion timestamp: when data entered the pipeline.
- Evaluation timestamp: when the gate computed its result.

If node or service clocks drift, time comparisons can break. Use reliable time synchronization and track clock skew. For ordering-sensitive gates, never rely solely on timestamps from untrusted clients.

## 6. Checking Completeness and Coverage

Completeness is how much required data has been collected. A dashboard showing numbers while missing a region or critical route can still lead to wrong conclusions.

Example of a release across 4 regions:

| Region | Fresh Telemetry | Error Metric | Workload State | Gate Evidence |
|---|---|---|---|---|
| ap-southeast-1 | Yes | Yes | Yes | Sufficient |
| ap-northeast-1 | Yes | Yes | Yes | Sufficient |
| eu-west-1 | No | Missing | Yes | Insufficient |
| us-east-1 | Yes | Yes | Yes | Sufficient |

If all four regions are mandatory, completeness fails. Never compute coverage by silently dropping the region that lost telemetry from the denominator.

Illustrative formula:

~~~text
Evidence coverage =
Number of scopes with valid and fresh evidence
---------------------------------------------- × 100%
Total mandatory scopes per policy
~~~

Scopes can be regions, clusters, routes, partitions, or cohorts. The denominator must come from the approved release manifest/policy, not from active series counts, since missing sources shrink active counts automatically.

Distinguish:

- Missing source: source is not sending data.
- Missing scope: a region/route is unrepresented.
- Missing field: release ID or required label is missing.
- Missing sample: window contains no events.
- Legitimately zero: verified proof that zero events occurred in the window.

Zero and missing are not the same. If zero requests arrived, an error count of 0 may be accurate, yet the error rate still lacks a denominator to evaluate.

## 7. Denominators and Minimum Sample Size

A ratio is meaningful only when its denominator is valid.

Example:

~~~text
Error rate = failed requests / total requests
~~~

If total requests equal 0, the error rate is not 0%; it is undefined. If total requests equal 3, one failed request yields 33.3% but hardly reflects long-term behavior. If 100,000 requests pass with zero errors, evidence is stronger, though traffic mix and statistical independence still matter.

Each gate must specify:

- Minimum request/message count.
- Minimum duration or business cycles.
- Minimum regions/replicas/cohorts.
- Minimum traffic share to evaluate Candidate.
- Handling for very low traffic.
- How to count independent samples when requests from the same user/tenant correlate.

Do not extend rollouts indefinitely waiting for samples. Set a maximum observation window; if samples remain short at expiration, keep `INCONCLUSIVE` and escalate to choose a controlled path.

### 7.1. Wilson Interval Example for Error Rates

With small error rates and low sample counts, standard normal-approximation confidence intervals can mislead. Use Wilson intervals or other suitable methods to express uncertainty.

You do not need to turn quality gates into complex statistics, but avoid "no errors seen = PASS" rules on tiny request counts. Set minimum samples and practical thresholds upfront.

## 8. Sampling and Risk of Missing Failures

Tracing or log pipelines often sample to control cost. Sampling can miss bugs if:

- Only random low-percentage sampling is used.
- Errors are rare or isolated to one route.
- Candidate has a small traffic share.
- Error traces are not prioritized for retention.
- Sampling rates differ between Control and Candidate.

Mitigations:

- Retain 100% of structured error logs where cost allows.
- Use tail-based sampling to prioritize slow or failing traces.
- Keep sampling policies consistent across groups.
- Track retained trace counts and sampling rates per release.
- Use metric counters for total request/error counts instead of inferring rates from sampled traces.
- Never use sampled trace counts as the denominator for full traffic without calibration.

Aggregate metrics and traces serve different goals. Metrics measure global rates accurately; traces help debug individual request paths and root causes. Never replace metric denominators with sampled trace counts.

## 9. Detecting Sample Ratio Mismatch and Cohort Imbalance

In Canary or A/B-style rollouts, actual allocation can diverge from policy.

For instance, Candidate is configured at 10% and Control at 90%, yet data shows Candidate at 2%. Causes may include:

- Routing rules not applied.
- Missing release ID labels.
- Requests dropped prior to instrumentation.
- Candidate not Ready for part of the window.
- Gateway caching stale config.
- Shifted traffic targeting or tenant distribution.

Verify ratios using the right unit: request, user, tenant, message, or partition depending on design. If each user sends multiple requests, request counts do not equal independent randomization units.

If SRM remains unexplained, gates should not PASS. Hold the rollout or pause to verify assignment/routing. Never adjust thresholds after peeking just to make ratios pass.

## 10. Data Quality Gates Should Run Before Outcome Gates

A gate chain can split into two layers:

**Evidence/data gate**

- Data sources active.
- Timestamps fresh enough.
- Scope coverage complete.
- Labels and schemas accurate.
- Valid denominators.
- Sample size reached.
- Sampling and aggregation do not distort interpretation.

**Release outcome gate**

- Error rate within thresholds.
- Latency within SLO.
- Business metrics pass.
- Resources and saturation safe.
- Data compatibility passes.
- Security and health pass.

If the evidence/data gate fails, the outcome gate must return `UNKNOWN`/`STALE`/`INCONCLUSIVE` instead of `PASS`. Never substitute another healthy metric for a missing mandatory gate unless policy explicitly defines equivalent backup sources and usage rules.

## 11. Aggregating Multiple Gates Without Hiding Missing States

A release has multiple gates. Define precedence:

- Any hard safety gate `FAIL` makes the overall result `FAIL`.
- If no hard `FAIL` exists, any mandatory gate in `UNKNOWN`/`STALE`/`INCONCLUSIVE` prevents an overall `PASS`.
- Only when all mandatory gates are `PASS` or valid `NOT_APPLICABLE` can promotion be considered.
- Informational gates may warn without blocking if policy allows.
- `NOT_APPLICABLE` requires a reason and policy revision, never assigned arbitrarily to ignore data failures.

Example:

| Gate | Result | Composite Status |
|---|---|---|
| Artifact signature | PASS | |
| Workload readiness | PASS | |
| Candidate error rate | UNKNOWN (metrics missing) | |
| p95 latency | PASS | |
| Database compatibility | PASS | **Ineligible for promotion** |

Composite results must preserve per-gate status and reasons. Never return a bare "Blocked" string without showing which gate lacked data.

## 12. Fail Closed for Promotion, Choose Operational Action by Risk

"Fail closed" in quality gates means refusing promotion permission when evidence is missing. It does not mean every telemetry glitch must immediately shut down the whole system or roll back every region.

Distinguish actions:

| Action | When Appropriate |
|---|---|
| Hold | Keep rollout at exact current state, waiting briefly for data source recovery |
| Pause | Halt traffic expansion or next wave |
| Reduce exposure | Lower Candidate to a policy-approved level or stop accepting new traffic |
| Rollback | Return traffic/workload to stable when failure evidence, unacceptable risk, or policy demands it |
| Escalate | Hand off to authorized decision-makers on observation timeout or conflicting signals |
| Resume | Continue only after evidence gates validate and mandatory gates pass |

Practical rules:

- If Candidate receives no traffic yet and evidence sources drop: do not start rollout.
- If Canary is small and telemetry drops: pause expansion; assess current exposure and remaining independent signals.
- If Candidate has a confirmed hard safety violation: stop/rollback per incident policy without waiting for telemetry recovery.
- If telemetry remains down on a critical service and risk cannot be verified: apply predefined conservative policy, potentially draining Candidate traffic.
- If the observability pipeline failed while independent health/business signals stay reliable, still obey the evidence contract; use backup sources only if policy-approved.
- Never leave a Candidate unmonitored indefinitely.

Key point: never cite "no errors seen" as a reason to expand when data is not being collected.

## 13. Classifying Gates by Risk Tier

Not all gates carry equal severity.

| Tier | Examples | When Data Is Missing |
|---|---|---|
| Critical safety | Data loss, security boundary, payment correctness, destructive migration | Block promotion; apply incident/rollback policy if safety cannot be ensured |
| Availability/SLO | Error rate, latency, health, capacity | Pause promotion; assess independent signals and exposure |
| Business outcome | Conversion, transaction success, fulfillment | Inconclusive; hold cohort and collect more within predefined window |
| Operational advisory | CPU trend, cost trend, warning metrics | Alert/escalate per policy; never skip other mandatory gates |

A Critical gate cannot be "compensated" by several lower-tier PASS gates. For instance, passing image signature and healthy CPU do not offset uncertainty over whether a migration causes data loss.

## 14. Backup Sources and Cross-Verification

Backup evidence sources can be designed, provided you prove they measure the same thing.

Examples:

- Primary Prometheus metrics drop: use gateway telemetry if request/error definitions match and release labels exist.
- Kubernetes API shows Pod Ready, yet cannot replace external LB target health.
- Synthetic checks confirm basic paths, yet cannot replace full-traffic business metrics.
- Log-based error counts cross-check metrics, provided sampling/drop rates and schemas are known.
- Database audit/transaction counters verify business writes, yet cannot replace API latency.

Each backup source needs:

- Owner and health status.
- Freshness and completeness thresholds.
- Metric definition mapping.
- Region/route/release scope.
- Handling when primary and backup conflict.

Do not apply mechanical "majority voting" across sources measuring different concepts. When signals conflict, return Inconclusive and investigate.

## 15. Quality Gate Policy Example

Illustrative policy:

~~~yaml
apiVersion: delivery.example.io/v1
kind: QualityGatePolicy
metadata:
  name: catalog-canary
spec:
  release:
    service: catalog-api
    candidateExposure: 10
  evidence:
    freshness:
      metricsMaxAgeSeconds: 90
      workloadMaxAgeSeconds: 30
    coverage:
      requiredRegions:
        - ap-southeast-1
        - ap-northeast-1
      minimumRegionCoveragePercent: 100
    sample:
      minimumRequests: 5000
      minimumObservationSeconds: 600
  gates:
    - id: artifact-signature
      tier: critical
      required: true
      onMissing: block
    - id: candidate-error-rate
      tier: availability
      required: true
      thresholdPercent: 1
      onMissing: inconclusive
    - id: p95-latency
      tier: availability
      required: true
      maximumMs: 500
      onMissing: inconclusive
    - id: business-integrity
      tier: critical
      required: true
      onMissing: block
  decision:
    unknownAction: hold
    staleAction: pause
    inconclusiveAction: hold
    hardFailAction: stop-and-assess-rollback
    maximumHoldSeconds: 900
~~~

This is an example policy for a release orchestration system, not a standard Kubernetes schema. Thresholds and actions must tune to SLO, traffic, and service criticality.

Policies should separate `onMissing` from `hardFailAction`. Missing data is one outcome class; valid data showing failures is another. Rollback decisions can further depend on exposure, impact, and remaining safety signals.

## 16. Gate Evaluation Pseudocode

General logic example:

~~~text
function evaluateGate(evidence, policy, now):
    if evidence.sourceUnavailable:
        return UNKNOWN

    if evidence.sampleTimestamp is missing:
        return UNKNOWN

    if now - evidence.sampleTimestamp > policy.freshnessLimit:
        return STALE

    if evidence.schemaVersion != policy.expectedSchema:
        return UNKNOWN

    if evidence.criticalEventConfirmed and evidence.eventSourceValid:
        return FAIL

    if evidence.hardThresholdEvidenceValid and evidence.value violates policy.hardThreshold:
        return FAIL

    if evidence.scopeCoverage < policy.minimumCoverage:
        return INCONCLUSIVE

    if evidence.denominator is missing or evidence.denominator == 0:
        return INCONCLUSIVE

    if evidence.sampleCount < policy.minimumSample:
        return INCONCLUSIVE

    if evidence.confidenceRequirement is not satisfied:
        return INCONCLUSIVE

    return PASS
~~~

This is illustrative pseudocode. A verified hard safety event from a valid source can trigger FAIL even before statistical sample minimums are met; conversely, a rate from too few samples must not become a statistical conclusion. Production systems must handle data types, units, timestamps, counter resets, missing series, aggregation windows, and specific data sources.

Aggregation function:

~~~text
function aggregateRequiredGates(results):
    if any required gate == FAIL:
        return FAIL

    if any required gate in [UNKNOWN, STALE, INCONCLUSIVE]:
        return HOLD

    if every required gate in [PASS, approved NOT_APPLICABLE]:
        return PASS

    return HOLD
~~~

Never coerce null, NaN, or query errors to 0 before evaluation. If a query engine errors or returns no series, preserve the missing-data state.

## 17. Tracking Gates in Pipelines and Kubernetes

A release pipeline can structure steps as:

1. Validate artifact and policy.
2. Deploy Candidate to a small scope.
3. Wait for startup/readiness and workload stabilization.
4. Verify evidence pipelines are operational.
5. Collect metrics during the observation window.
6. Evaluate data quality.
7. Evaluate outcomes/guardrails.
8. Promote, hold, pause, or rollback.
9. Save results and audit records.

Example observation commands:

~~~bash
kubectl rollout status deployment/catalog-api -n production
kubectl get deployment catalog-api -n production
kubectl get pods -n production -l app=catalog-api
kubectl get events -n production --sort-by=.lastTimestamp
~~~

These commands only verify Kubernetes state. They do not prove metric pipelines, external LBs, business metrics, or data compatibility pass. Combine evidence sources per the contract.

In GitOps, desired state may keep reapplying Candidate configuration if pipelines only alter status elsewhere. When pausing or rolling back, update the control source or promotion mechanism so controllers do not revert the rollback.

## 18. Observing and Alerting on Data Quality

Dashboards should separate data status from release status.

| Category | Metric/Signal |
|---|---|
| Source health | Scrape success, exporter up, collector queue/drops |
| Freshness | Age of latest sample/event per source and scope |
| Completeness | Expected vs. observed targets/scopes |
| Sampling | Sample rate, dropped spans/logs, and error sampling |
| Schema | Missing labels, unknown metric version |
| Query health | Query errors, timeouts, no data, and evaluation duration |
| Gate result | PASS/FAIL/UNKNOWN/STALE/INCONCLUSIVE |
| Decision | Hold, pause, reduce exposure, rollback, or resume |
| Audit | Release ID, policy revision, evidence window, and actor |

Alerts must distinguish "metric exceeds threshold" from "cannot compute metric." If an alert only checks `error rate > threshold`, disappearing series will stay silent. Set dedicated alerts for no-data, scrape failure, and stale series.

Avoid treating no-data metrics as healthy by defaulting to 0 in dashboards or alert expressions. If 0 is needed for visual display, keep an explicit signal for missing data and never feed the fallback 0 into promotion gates.

## 19. Runbook for Handling Gates With Insufficient Data

**Step 1 – Identify the missing gate**

- Record gate ID, release ID, region, route, and observation window.
- Identify whether result is UNKNOWN, STALE, or INCONCLUSIVE.
- Check if it is a Critical, SLO, or business outcome gate.

**Step 2 – Inspect evidence sources**

- Verify scrape targets, exporters, collectors, and query engines.
- Check ingestion lag, dropped samples, and clock skew.
- Check whether labels/schemas changed in the release.
- Check if any mandatory scope is missing.

**Step 3 – Hold rollout state**

- Do not promote when mandatory gates have not passed.
- Pause wave or hold Candidate at current exposure per policy.
- Never coerce missing metrics to 0.
- Never shrink scopes or denominators to force coverage to pass.

**Step 4 – Assess remaining safety signals**

- Check independent hard safety signals.
- Inspect health, error logs, synthetic transactions, and business invariants.
- Determine current exposure and blast radius.
- If a hard failure is confirmed, stop/rollback per incident policy.
- If no hard failure exists yet evidence is lacking, hold and escalate.

**Step 5 – Restore and verify data**

- Restore collector/query/label pipelines.
- Confirm fresh data arrives with right release, scope, and timestamps.
- Verify completeness, freshness, denominators, and sample sizes.
- Re-evaluate the full observation window per policy; do not mix old and new samples if semantics differ.

**Step 6 – Decide**

- Resume when both evidence gates and outcome gates PASS.
- Continue holding if samples are still low within the maximum hold window.
- Escalate on timeout or unrecoverable sources.
- Rollback/reduce exposure if policy or risk assessment demands it.
- Record decision maker and rationale.

## 20. Hands-On Lab: Simulating Missing Metrics in Canary

Run in lab or staging with Stable and Candidate. Use synthetic traffic; never disable production telemetry or inject failures on real services.

**Step 1 – Configure policy**

- Pick one release and two cohorts: Control/Candidate.
- Define error rate, p95 latency, and a business invariant.
- Set freshness limits, coverage, minimum samples, and maximum hold.
- Classify Critical and Availability gates.

**Step 2 – Run normal Canary**

- Expose Candidate at a small percentage.
- Collect metrics tagged with release ID.
- Verify the data quality gate PASSes.
- Verify outcome gates evaluate samples and thresholds accurately.

**Step 3 – Simulate missing data**

- Stop sending one metric from Candidate in the lab.
- Drop samples from one region.
- Freeze dashboard display at the last reading to test stale detection.
- Confirm gates return UNKNOWN or STALE, never PASS.

**Step 4 – Simulate low samples**

- Reduce Candidate traffic below minimum samples.
- Confirm 0% error rate is not treated as sufficient evidence.
- Confirm INCONCLUSIVE state and maximum hold enforcement.

**Step 5 – Simulate hard failure**

- Inject simulated errors to breach the hard error-rate threshold.
- Confirm gate FAILs even while other metrics PASS.
- Verify stop/rollback action per policy.

**Step 6 – Restore evidence**

- Restore collectors and metric labels.
- Verify freshness, coverage, and denominators.
- Re-run the observation window per policy.
- Resume only when mandatory gates PASS.

### Recording Sheet

| Item | Result to Record |
|---|---|
| Release | Release ID, Candidate exposure, and wave |
| Gate | Gate ID, tier, and policy revision |
| Evidence source | Source, owner, and query/version |
| Freshness | Sample timestamp, age, and limit |
| Completeness | Mandatory scopes, observed scopes, and coverage |
| Sample | Denominator, sample count, and minimum |
| Data quality | Missing, stale, sampling, schema, or clock skew |
| Outcome | PASS / FAIL / UNKNOWN / STALE / INCONCLUSIVE |
| Decision | Hold / Pause / Reduce exposure / Rollback / Resume |
| Recovery | Restored sources and new data window |
| Conclusion | Pass / Fail / Inconclusive and remaining risks |

## 21. Completion Criteria

A quality gate handles insufficient data properly when operators can demonstrate:

- PASS, FAIL, UNKNOWN, STALE, INCONCLUSIVE, and NOT_APPLICABLE have distinct definitions.
- Every mandatory gate has an evidence contract, owner, scope, and policy revision.
- Freshness, completeness, timestamps, and schemas are checked before evaluating outcomes.
- Missing, null, NaN, no-series, and zero-denominator states are never coerced into safe values.
- Minimum samples, observation windows, and coverage are predefined.
- Sampling and SRM are factored into Canary evaluations.
- Data quality gates run ahead of outcome gates.
- Composite gates never turn UNKNOWN/STALE/INCONCLUSIVE into PASS.
- Missing evidence blocks promotion; hold/pause/reduce exposure/rollback match risk tiers.
- Backup sources are used only when policy defines equivalence and conflict handling.
- Maximum hold windows, escalation, and audit records exist.
- Resuming happens only when fresh, valid evidence exists and mandatory outcome gates pass.

Quality gates must never conclude safety simply because no errors have been seen. Data must be properly scoped, fresh enough, complete enough, and backed by valid denominators before evaluating a release. When evidence is lacking, withhold promotion and act according to risk; when clear violations are evidenced, stop or rollback per policy. This distinction avoids both mistakes: expanding blind to actual state, and rolling back blindly over a brief telemetry outage.
