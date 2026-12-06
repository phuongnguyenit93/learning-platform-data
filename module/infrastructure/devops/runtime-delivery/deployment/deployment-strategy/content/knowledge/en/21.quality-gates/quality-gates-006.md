# Combining Test Results, System Indicators, and Business Checks

A release should only expand when backed by evidence from three sides: **test results**, **system operational indicators**, and **business correctness checks**. A test suite can pass yet production hits timeouts under real traffic; error rates and latency can look good yet transactions record wrong monetary amounts; business checks on a few records can look right yet the candidate drives database load high enough to violate SLOs. Each evidence source answers a different question and must be combined before promotion.

In Canary, Blue-Green, or Rolling Update, every traffic increase is a release decision. Quality gates synthesize unit/integration/contract/e2e test results, error rates, latency, saturation, data correctness, and relevant business metrics. Gates need defined data sources, thresholds, scopes, sample sizes, observation windows, and actions. Low error rates on sparse traffic do not prove safety; good average latency can hide terrible p99; flat dashboards caused by broken telemetry are no signal to promote.

This lesson guides combining evidence before and during rollouts on Kubernetes or cloud: verifying code/artifacts were tested at the exact version, observing SLIs/SLOs and capacity under real traffic, and validating business invariants such as order correctness, monetary totals, inventory, access permissions, and workflow states. Numeric thresholds in examples only illustrate how to build policy; tune them to actual SLOs, baselines, service types, traffic, and impact.

## Learning Objectives

After this lesson, learners can:

1. Distinguish test results, system indicators, and business checks, and understand each evidence source's role.
2. Evaluate unit, integration, contract, end-to-end, security, performance, and migration tests against the exact released artifact.
3. Define error rate, latency, saturation, and business invariants with clear measurement scopes.
4. Combine absolute thresholds, relative regressions, minimum sample sizes, and observation durations.
5. Choose p50, p95, p99, error budgets, and burn rates suited to each service type.
6. Distinguish warning, hold, promotion block, and rollback triggers when a data source is missing or conflicting.
7. Design promotion gates across Canary/Blue-Green/Rolling Update stages and verify business logic after cutover.
8. Automate decisions while retaining audits, manual overrides, and safe stop conditions.

## Combining Three Layers of Evidence Before Promotion

### Test Results: Was the Version Verified Before Receiving Traffic?

Test results are the first layer of evidence. Know which commit, build, and image digest tests ran on; which test suites ran; which passed, failed, skipped, or flaked; and whether test environments and data are representative. At minimum, release gates typically check:

| Test Group | Evidence to Review | When to Block Release? |
| --- | --- | --- |
| Unit test | Module-level logic, critical branches, and exact commit results | Mandatory tests fail or did not run |
| Integration test | Database, cache, queue, and service dependency interactions | Critical contracts or integrations fail |
| Contract/API test | Producer-consumer compatibility, schemas, enums, and error behaviors | Supported consumers break compatibility |
| End-to-end/smoke test | Core user journeys on candidate artifact | Critical flows fail to complete |
| Security test | SAST/DAST, dependency scans, secret scans, and authorization checks | Findings exceed policy or critical vulnerabilities exist |
| Performance/load test | Throughput, latency, resource usage, and capacity limits | Misses performance budget or causes saturation |
| Migration test | Schema upgrades, backfills, rollback/forward-fix, and legacy data | Migration incompatible or corrupts data |

Never use line coverage alone as proof of quality. High coverage does not guarantee meaningful assertions, representative test data, or coverage of critical integrations. For flaky tests, separate product bugs from test infrastructure failures; unknown test states should result in `HOLD/UNKNOWN`, never auto-pass.

### System Indicators: How Does the New Version Behave Under Real Load?

Once the candidate receives traffic, monitor SLIs and operational guardrails:

- Error rate, timeouts, retries, and request success rate.
- p50/p95/p99 latency by route and version.
- CPU throttling, memory, connection pools, queue lag, and saturation.
- Dependency latency/errors, database query counts, and cache hit rate.
- Pod restarts, OOMKills, readiness failures, and rollout progress.
- Telemetry freshness/completeness to ensure observational data is trustworthy.

These indicators uncover problems pre-release tests cannot reproduce: real traffic mixes, large datasets, legacy clients, fluctuating dependencies, or region-specific behavior. Later sections detail how to define thresholds, sample floors, and observation windows for these indicators.

### Business Checks: Are the Produced Outcomes Correct?

HTTP 200 does not prove a transaction succeeded correctly. Identify key business invariants and check them over authorized observational data:

| Flow | Invariant/Check | Signal to Stop |
| --- | --- | --- |
| Order creation | Each business request creates exactly one order; valid state | Duplicate orders, missing orders, or invalid state transitions |
| Payment | Amount, currency, idempotency, and provider state match | Wrong amount, duplicate charge, or payment/order mismatch |
| Inventory | No overselling; reservations released properly | Negative stock, leaked reservations, or double updates |
| Authorization | Users/tenants read and modify only permitted resources | Cross-tenant access or authorization bypass |
| Event/workflow | Events reflect committed transactions; consumers apply exactly one business effect | Missing/duplicate events, stuck workflows, or repeated side effects |
| Reporting/reconciliation | Aggregates, totals, and counts match authoritative sources | Discrepancies beyond approved tolerance |

Select checks based on service risk. For sensitive data, use aggregates, synthetic records, or masked reconciliation; never put raw PII in metric labels. Critical invariants may demand stopping immediately on a single confirmed case without waiting for error rates to climb.

### Composition Rule: Never Average Scores to Hide a Severe Failure

Quality gates should enforce mandatory conditions per layer. For example: critical tests must pass; system guardrails must stay within thresholds with sufficient samples; business invariants must hold; telemetry must be fresh. Excellent results in one layer never offset violations in another.

| Test Results | System Indicators | Business Checks | Suggested Decision |
| --- | --- | --- | --- |
| Pass | Pass, sufficient samples | Pass | Eligible to promote by stage |
| Critical fail | Any | Any | Block/rollback per policy |
| Pass | Errors/latency exceed hard thresholds | Unknown | Hold or rollback; do not promote |
| Pass | Pass | Invariant broken | Stop immediately by severity, reconcile, and open incident |
| Pass | Insufficient samples/stale telemetry | Insufficient data | Hold, never auto-promote |
| Unknown due to test infra | Pass | Pass | Hold until trustworthy test results arrive |

Quality gates serve as safety and correctness gates; conversion/revenue metrics may need longer horizons to prove effectiveness. Never blend KPI growth goals with "do no harm" requirements into a single composite score.

## 1. Quality Gates in the Rollout Process

### 1.1. What Is a Quality Gate?

A quality gate is a condition that must be satisfied before advancing a release to the next step. For instance, a candidate starts at 5% traffic; after observing sufficient duration and samples, the system checks errors, latency, and saturation. If the gate passes, traffic rises to 10% or 25%. If not, the rollout holds, lowers weight, or stops.

A gate requires three parts:

- **Measurement:** what is measured, from which source, for which version/route/cohort.
- **Decision rule:** which conditions map to pass, warn, hold, or fail.
- **Action:** increase traffic, keep observing, stop rollout, disable feature, or rollback.

A dashboard with metrics but no thresholds or actions is not a quality gate. Saying "system looks fine on monitoring" is also unreviewable because the decision cannot be reproduced.

### 1.2. Quality Gates Differ From Health Checks

Health checks generally answer whether an instance has started and can accept traffic. Quality gates evaluate release quality under real traffic or representative test data.

| Mechanism | Question | Example |
| --- | --- | --- |
| Startup/readiness probe | Has the Pod initialized and can it take requests? | Listener, config, and local state ready |
| Liveness probe | Can the process keep running? | Event loop not deadlocked |
| Quality gate | Is the candidate safe enough to increase traffic? | Error rate and p95/p99 within limits long enough |
| Business acceptance | Does the change meet business goals? | Conversion or processing time improves |

Pod Ready does not mean the release passes quality gates. Conversely, an optional dependency might fail while the candidate still passes key gates for its served routes.

### 1.3. Gates at Each Rollout Step

A simple flow:

```mermaid
flowchart TD
    A[Deploy candidate, no traffic yet] --> B[Startup/readiness and smoke tests]
    B --> C[Canary 5%]
    C --> D[Observe sufficient samples and duration]
    D --> E{Quality gate}
    E -- Pass --> F[Increase to 10% / 25%]
    E -- Warn --> G[Hold percentage, investigate]
    E -- Fail --> H[Reduce traffic or rollback]
    F --> I[Re-observe with next gate]
    I --> J{Pass all gates?}
    J -- Yes --> K[Promote / complete rollout]
    J -- No --> G
```

Every traffic increase alters exposure and load; re-evaluate after each step. Never treat a single check at 5% as proof that 100% traffic is safe.

## 2. Selecting SLIs and Metrics for Quality Gates

### 2.1. Service Level Indicators (SLIs)

An SLI is a quantitative measure of an aspect of service quality. Examples:

- Availability: fraction of valid requests handled successfully.
- Error rate: fraction of failing requests per the chosen definition.
- Latency: response time, usually examined via percentiles.
- Correctness: fraction of accurate outputs or properly processed transactions.
- Freshness: data update lag.
- Queue processing: oldest message age or task completion time.

Not every metric is an SLI. CPU, memory, and queue depth are usually operational/saturation indicators explaining risk; they make useful guardrails but do not replace user-experience measures.

### 2.2. Defining Error Rate

A common formula:

\[
ErrorRate = \frac{FailedEligibleRequests}{TotalEligibleRequests} \times 100\%
\]

Explicitly define:

- Which requests enter the denominator?
- Which status codes count as errors?
- Are client/gateway timeouts included?
- Are retries counted per attempt or per logical request?
- Are client-canceled requests counted as errors?
- Are health checks, bots, or synthetic traffic excluded?

For example, API 4xx responses from invalid user input are not always system errors. Yet a release causing a spike in 400s due to changed validation may be a regression worth inspecting. Separate 5xx, timeouts, grouped 4xx, and business failures instead of lumping every non-2xx status into one error rate.

### 2.3. Defining Latency

Latency requires start and end boundaries. It can be measured at the gateway, server handler, client, or end-to-end workflow. These measurements are not equivalent.

Examples:

- Server latency: from when the server receives a request until it sends a response.
- End-to-end latency: from when the client sends a request until it receives the response.
- Workflow latency: from when a task is enqueued until completion.
- Dependency latency: time a service waits on a database or external API.

Quality gates should use SLIs close to user experience or service commitments. Traces help analyze root cause, while aggregated latency metrics suit trend and threshold evaluation.

### 2.4. Supplemental Guardrails

Depending on the service, beyond error rate and latency you may need:

| Guardrail | Why Needed |
| --- | --- |
| Saturation: CPU throttling, memory, connection pools | Candidate may increase per-request resource usage |
| Dependency errors/latency | Detects candidate overloading or breaking downstream services |
| Queue lag/oldest message age | Detects slower new workers or excessive retries |
| Restarts/OOM/Pod Pending | Detects runtime bugs, resource limits, or scheduling failures |
| Data correctness/duplicate rate | Detects business errors even when HTTP returns success |
| Security/authorization events | Stops early on unauthorized access or data leaks |
| Telemetry freshness/completeness | Ensures decisions rely on current, intact data |

Do not cram every metric into one overly complex expression. Pick a small set of guardrails covering the highest risks; use diagnostic metrics to support investigation.

## 3. Building Error Rate Thresholds

### 3.1. Absolute Thresholds

Absolute thresholds set a ceiling not to cross—for example, checkout endpoint error rate must not exceed its published SLO. This protects minimum service quality even when Stable has errors.

Illustrative example:

```text
Candidate 5xx rate <= 1.0% over a 10-minute window
```

1% is not a universal standard. A content-read endpoint has a different tolerance than a transaction-creation or balance-update endpoint. Derive thresholds from SLOs, baselines, and business consequences.

### 3.2. Relative Regression Thresholds vs. Stable

Relative thresholds catch candidates performing worse than the current version:

\[
RelativeRegression = CandidateMetric - StableMetric
\]

For error rates, you can compare percentage-point differences or relative ratios. Document which is used because their meanings differ.

Example:

- Stable 5xx = 0.2%.
- Candidate 5xx = 0.7%.
- Difference = 0.5 percentage points.
- Candidate/stable ratio = 3.5×.

A policy might require the candidate not to exceed Stable by more than 0.3 percentage points while also staying below the absolute limit. When Stable is near 0, relative ratios become huge and unstable; absolute differences are usually easier to interpret.

### 3.3. Combining Absolute and Relative Thresholds

Never rely on only one threshold type. Example:

```text
PASS when:
  candidate_5xx_rate <= absolute_limit
  AND candidate_5xx_rate - stable_5xx_rate <= allowed_regression

FAIL when:
  candidate_5xx_rate > critical_absolute_limit
  OR confirmed_critical_error_event
```

A candidate might pass relative to Stable while both breach SLO. Conversely, Stable may have a low background error rate and the candidate rises slightly yet stays within SLO; policy might allow holding or promoting if the regression fits within approved budgets. Decisions must consider both baseline and minimum service levels.

### 3.4. Distinguishing Warning, Hold, and Fail

| State | Meaning | Action |
| --- | --- | --- |
| Pass | All gates pass, sufficient data | Can advance rollout step |
| Warning | Negative signs without crossing stop thresholds | Hold share, investigate, and observe longer |
| Hold / Insufficient data | Insufficient samples, stale telemetry, or unstable results | Do not increase traffic; wait or restore data |
| Fail | Stop threshold breached or critical event | Reduce/disable candidate, rollback per runbook |

Never treat "insufficient data" as Pass. Never treat Warning as an automatic rollback trigger if policy only calls for holding and investigating.

## 4. Choosing Latency Thresholds and Percentiles

### 4.1. Why Not Use Averages Alone?

Average latency can look fine even when a small batch of requests is very slow. Suppose 99 requests take 100 ms and 1 request takes 10 seconds; the average is ~199 ms yet one user waited 10 seconds. Where tail latency matters, percentiles reveal the distribution tail.

| Metric | Interpretation | Use When |
| --- | --- | --- |
| p50 | Half of requests are faster than or equal to this | Tracking typical experience |
| p95 | 95% of requests are faster than or equal to this | Common latency guardrail |
| p99 | 99% of requests are faster than or equal to this | Catching severe tail latency when samples suffice |
| Max | Slowest request in window | Diagnostics; very sensitive to outliers and sample size |

No single percentile fits all services. An API with a p95 SLA can use p95 as its main gate; sensitive payment or interactive flows may need p99 alongside timeout/error rates.

### 4.2. Absolute Thresholds From SLOs

Illustrative example:

```text
POST /orders:
  p95 <= 500 ms
  p99 <= 1,200 ms
```

Thresholds must derive from SLOs and latency budgets. If the SLO specifies only p95, p99 can still serve as an internal guardrail with defined measurement and minimum samples. Avoid overly strict p99 caps at low request rates where a couple of outliers swing the metric wildly.

### 4.3. Latency Regression vs. Stable

Compare candidate against Stable on the same route, region, and request class. For example, candidate p95 must not increase >15% over Stable and must not exceed 500 ms. Combining relative and absolute thresholds avoids allowing an already-slow Stable to justify an even slower candidate.

### 4.4. Histograms and Percentile Aggregation

When using histograms, ensure buckets are granular enough around SLO thresholds. When aggregating across instances, compute percentiles from summed histogram buckets across the right dimensions—never average individual Pods' p95 values. The percentile of a combined distribution is not the average of per-instance percentiles.

Reference Prometheus histogram query:

```promql
histogram_quantile(
  0.95,
  sum by (le, service_version, http_route) (
    rate(http_server_duration_seconds_bucket[5m])
  )
)
```

Metric and label names depend on instrumentation. Verify histogram buckets, route templates, and version labels before automating gates with the query.

## 5. Observation Duration and Minimum Sample Sizes

### 5.1. Why Both Time and Sample Count Are Needed

Observing for 10 minutes may not suffice if the candidate sees only a few requests. Reaching 10,000 requests may also be insufficient if all arrived in a 20-second burst unrepresentative of normal cycles. Gates should combine:

- **Minimum sample count:** minimum requests/tasks per group.
- **Observation window:** minimum monitoring duration.
- **Coverage:** whether key peak hours, regions, or traffic types are represented.
- **Data freshness:** whether metrics are ingested completely and near real time.

Illustrative example: evaluate the gate only after the candidate has ≥1,000 valid requests and ≥10 minutes of continuous observation. This is not a universal rule; low-traffic endpoints may need longer windows or supplemental synthetic/load tests.

### 5.2. Choosing Sample Counts by Risk Level

Sample counts must factor in baseline error rates, regression magnitude to detect, and severity. For rare bugs, a few hundred requests cannot prove low error rates. For very high-traffic endpoints, a short window fills sample counts fast yet misses peak hours.

Do not apply one sample floor across all routes. Group by risk:

- Critical routes: dedicated sample floors and guardrails.
- Low-traffic routes: longer observation, synthetic tests, or no auto-promotion.
- Background jobs: completed task count, task duration, and oldest message age instead of HTTP request counts.
- Batch workloads: processed partitions/chunks and representative datasets.

### 5.3. Error Rate Uncertainty

At low request counts, a single error causes sharp rate swings. 1 error in 20 requests is 5%; 1 in 2,000 is 0.05%. The same error count carries very different statistical weight and risk.

For rare error rates, examine confidence intervals or upper bounds rather than point estimates alone. For rigorous statistical decisions, choose interval methods fit for binomial proportions and pre-registered sequential designs. Never treat 0 observed errors in a tiny sample as proof of a 0% error rate.

### 5.4. Observation Windows Must Cover Target Behaviors

Some bugs appear only:

- Under peak load.
- After cache TTL expiration or cold caches.
- When tokens/sessions expire.
- When batches or scheduled jobs run.
- During retries, redeliveries, or stale messages.
- When a major tenant or specific region sends traffic.

Observation windows should cover relevant triggers. If waiting for an entire business cycle is impractical, add targeted testing and keep rollout scope constrained until evidence arrives.

### 5.5. Do Not Let Overlapping Windows Create False Sample Confidence

Evaluating every minute over a rolling 10-minute window means two consecutive checks share 9 out of 10 minutes of data. They are not independent samples. When using statistical or sequential tests, account for repeated looks and window correlation. For simple operational gates, requiring persistence across multiple windows is valid, provided you do not treat them as independent trials.

## 6. Error Budgets and Burn Rate

### 6.1. Error Budget

With a 99.9% availability SLO over a period, the error budget is the maximum allowed errors corresponding to 0.1% of valid requests in that period. Releases spend error budget when they introduce errors. A rollout should not keep ramping traffic if it drives burn rate past policy limits.

### 6.2. Burn Rate

Burn rate compares the current error-budget consumption speed to the SLO-allowed speed. A burn rate of 1 consumes budget at the exact pace matching the SLO; a burn rate of 10 burns budget 10× faster.

Multi-window burn-rate alerts detect both sudden spikes and prolonged degradation. Quality gates can require the candidate not to push burn rate beyond approved thresholds.

### 6.3. Do Not Replace Version Comparison With Global SLOs

Service-wide SLOs can still look healthy when Stable takes 95% of traffic and Candidate takes 5%. Therefore, gates should include:

- Service-level SLO/error budget to protect the whole system.
- Candidate-vs-Stable regression to catch bugs specific to the new version.
- Absolute thresholds for critical failures.

At low candidate shares, global error budgets hide regressions. Analyze per version without losing sight of service-wide totals.

## 7. Fair Comparison Between Candidate and Stable

### 7.1. Proper Segmentation

Compare across dimensions that influence outcomes:

- Service version and image digest.
- Route/method or job type.
- Region/availability zone.
- Client version/platform.
- Tenant tier or approved cohort.
- Request size, item count, or workload class.
- Feature flag/config revision.

Never use near-unique IDs like trace ID, order ID, or raw user ID as metric labels. Keep label dimensions bounded in cardinality; per-request details belong in logs/traces.

### 7.2. Traffic Mix Can Skew Comparisons

The candidate might receive mostly simple requests, or conversely only large tenants. Raw error rates and latencies then compare unequal conditions. Compare per segment and weight appropriately, or use routing that distributes candidate/stable evenly across matching cohorts.

Do not change grouping logic mid-rollout without recording it. Sticky routing/session affinity keeps users on one version—good for consistency, yet important to account for when calculating traffic shares.

### 7.3. Checking Dependencies and Saturation

A candidate might show low error rates while doubling database queries, driving up shared load. Track dependency call rates, DB connections, queue lag, cache misses, and CPU throttling per version where possible. If shared dependencies strain, halt traffic expansion before failures spill over into Stable.

### 7.4. Attaching Release and Config Metadata

Record `service.version`, image digest, release ID, rollout revision, config revision, and feature variants. If a new version ships alongside a migration or flag change, separate timelines to isolate what caused any regression. Never rely on mutable image tags as sole proof.

## 8. Promotion Decision Rules

### 8.1. Staged Quality Gate Example

The table below is only a template for designing team policy:

| Stage | Candidate Traffic | Pre-Expansion Conditions | Action if Unmet |
| --- | ---: | --- | --- |
| Smoke | 0% user traffic | Startup/readiness, synthetic tests, and dependency checks pass | Do not open traffic |
| Canary 1 | 5% | ≥1,000 requests or ≥10m minimum; 5xx below absolute limit; p95 within SLO | Hold or rollback by severity |
| Canary 2 | 10–25% | Sufficient samples on critical routes; regression within budget; saturation stable | Hold share, investigate |
| Expansion | 50% | Broader region/cohort coverage; p95/p99 and dependency guardrails pass | Do not expand further |
| Full rollout | 100% | All gates pass, error budget burn within policy | Halt rollout/rollback |

Sample counts and durations must reflect real traffic. Critical or low-traffic routes require dedicated gates. Never ramp simply because time elapsed if sample floors are unmet.

### 8.2. A Readable Gate Expression

Illustrative policy:

```text
PROMOTE candidate when all are true:
  telemetry_freshness <= 2 minutes
  candidate_requests >= 1000
  observation_duration >= 10 minutes
  candidate_5xx_rate <= 1.0%
  candidate_5xx_rate - stable_5xx_rate <= 0.3 percentage points
  candidate_p95 <= 500 ms
  candidate_p95 / stable_p95 <= 1.15
  no critical safety event
  dependency_saturation within approved limits

HOLD when:
  sample floor not met OR telemetry stale OR metric uncertain

FAIL when:
  critical event OR hard SLO threshold breached
  OR sustained regression exceeds stop threshold
```

These values are examples, not production defaults. Real implementations must define behavior when Stable metrics equal 0, denominators equal 0, routes have zero traffic, or metrics do not exist.

### 8.3. Critical Events Can Override Aggregate Metrics

One verified instance of cross-tenant data exposure, wrong transaction amounts, data loss, or authorization bypass can warrant stopping immediately. Never wait for error rates or latency to cross thresholds. Critical events must be defined separately with explicit owners and incident policies.

### 8.4. Hold Does Not Mean Rollback

When samples are short or telemetry lags, the right action is usually holding the current share or pausing ramp-up. Rollback is warranted only when errors exceed stop conditions or unacceptable risk. Keeping this distinction prevents automation from rolling back simply over low traffic or un-ingested metrics.

## 9. Observation Windows and Continuous Evaluation

### 9.1. Rolling Windows

Rolling windows like 5 or 10 minutes help gates react to recent incidents. Short windows react fast but are sensitive to noise and small samples; long windows are steadier but detect slowly. Combine:

- Short windows to catch sudden spikes.
- Long windows to confirm sustained regressions.
- Minimum samples to avoid deciding on tiny traffic.

### 9.2. Consecutive Windows

A policy may require warning thresholds to persist for 2 or 3 consecutive windows before holding or failing, reducing flapping on brief spikes. For hard SLO breaches or critical events, do not wait across multiple windows.

### 9.3. Do Not Peek Arbitrarily for Statistical Significance

Operational quality gates use SLO and regression thresholds to protect systems. If a gate also uses repeated statistical testing to declare a variant better, design sequential testing/alpha spending or an appropriate method. Never stop early whenever a p-value briefly dips below 0.05 and treat it as final.

### 9.4. Telemetry Freshness and Completeness

Before computing gates, verify:

- Metric timestamps are recent.
- Ingestion pipelines are not dropping data.
- Version and route labels are present.
- Request counters and latency histograms cover matching scopes.
- No exporter/collector outage is creating artificially flat metrics.
- No sampling changes skew denominators.

If data is untrustworthy, gate state is `HOLD/UNKNOWN`, never `PASS`. Set dedicated alerts for the quality-gate evaluator and telemetry pipelines.

## 10. Automating Quality Gates

### 10.1. Components

An automated system typically includes:

1. Rollout controller creating candidates and adjusting traffic weights.
2. Metrics backend collecting requests/errors/latency/saturation.
3. Trace/log backend supporting investigation, not necessarily serving as denominators.
4. Gate evaluator querying metrics and evaluating policy.
5. Action controller promoting, pausing, or rolling back based on outcomes.
6. Audit store recording decisions, data, and actors.

The gate evaluator must have timeouts, bounded retries, and explicit `UNKNOWN` handling. Never default to pass when the metrics backend fails to respond.

### 10.2. Decision States

States you can use:

- `PASS`: sufficient data and all conditions pass.
- `WARN`: metrics show degradation without crossing stop thresholds.
- `HOLD`: insufficient samples, stale telemetry, or needs more observation.
- `FAIL`: hard threshold or safety condition breached.
- `ERROR`: evaluator failed to run or policy/query errored.

`ERROR` and `HOLD` must never become `PASS`. Define fail-safe behavior explicitly: halt traffic increases and notify on-call; holding candidate at its current small share briefly may be acceptable in some systems, but never auto-promote.

### 10.3. Decision Audits

Each evaluation should store:

- Release ID, application version, image digest, and rollout stage.
- Start/end timestamps of the observation window.
- Query/policy version and metric source.
- Numerator, denominator, percentiles, and threshold values.
- `PASS/WARN/HOLD/FAIL/ERROR` status.
- Action taken and before/after traffic weights.
- Overrider, reason, and ticket/incident ID if applicable.

Save metric snapshots or reproducible query links—never just a single line reading "promotion succeeded."

### 10.4. Manual Overrides

Manual overrides may be needed when business context or missing metric coverage applies. However, overrides must:

- Be performed by an authorized person.
- Include a reason and change/incident ID.
- Carry specific scope and expiration.
- Never bypass hard safety events such as data leaks or severe wrong transactions.
- Be audited and reviewed post-release.

Do not use overrides routinely to dodge poorly tuned gates. If a gate produces excessive false positives, fix the policy through review and versioning.

## 11. Promotion Policy Configuration Example

Illustrative YAML showing policy structure:

```yaml
qualityGate:
  name: orders-api-canary
  service: orders-api
  environment: production
  candidateVersion: "2.8.1"
  requiredTestSuites:
    - unit
    - integration
    - contract
    - e2e-smoke
    - migration-compatibility
  businessChecks:
    - name: duplicate_order_rate
      operator: eq
      threshold: 0
      severity: critical
    - name: payment_amount_mismatch_count
      operator: eq
      threshold: 0
      severity: critical
  stages:
    - trafficPercent: 5
      observation:
        minDuration: 10m
        minRequests: 1000
        telemetryMaxAge: 2m
      checks:
        - metric: http_5xx_rate
          operator: lte
          threshold: 0.01
        - metric: http_p95_latency_ms
          operator: lte
          threshold: 500
        - metric: candidate_vs_stable_5xx_delta
          operator: lte
          threshold: 0.003
      onInsufficientData: HOLD
      onFailure: ROLLBACK
    - trafficPercent: 25
      observation:
        minDuration: 15m
        minRequests: 5000
      checks:
        - metric: dependency_saturation
          operator: lte
          threshold: 0.8
      onInsufficientData: HOLD
      onFailure: PAUSE
```

This is an illustrative schema, not a drop-in config for Argo Rollouts, Flagger, or any specific controller. Define metric types, units, label selectors, delta calculations, stage precedence, and evaluator error actions. In real YAML, a ratio like `0.01` must consistently mean 1%, not 0.01 percentage points.

### 11.1. Applying Quality Gates by Deployment Strategy

| Strategy | Pre-Traffic Shift Gates | In/Post-Traffic Shift Gates |
| --- | --- | --- |
| Recreate | Verify artifact, migration compatibility, startup/readiness, smoke tests, and dependencies before stopping old version | Once new version gets traffic, track errors/latency with rollback thresholds; note potential downtime requires rapid verification of core flows |
| Rolling Update | Confirm new Pods Ready, contract compatibility with old Pods, and capacity for `maxSurge` | Segment metrics by ReplicaSet/version; maintain gates while both versions serve; never look only at aggregates |
| Blue-Green | Validate Green via smoke/synthetic tests, schemas, and dependencies; confirm Blue remains rollback-ready | Post-cutover, monitor Green under real traffic; keep rollback window and verify Blue can read data written by Green if reverting |
| Canary | Run smoke tests and pick controlled initial cohort/traffic | Apply sample floors, observation windows, and guardrails at each 1/5/10/25/50% step; ramp only when gates pass |

Quality gates must match the traffic-shifting mechanism. Recreate has no dual-ReplicaSet traffic split like Rolling Update; Blue-Green smoke tests on Green do not replace post-cutover observation; in Canary, every weight increase is a fresh promotion decision. In every case, check migrations, queues/workers, and shared side effects before permitting rollback or traffic increases.

## 12. Operational Scenarios

### Scenario A — Low Error Rate With Too Few Samples

Canary gets 5 requests in 10 minutes with 0 errors. The dashboard shows 0% error rate. The release team wants to jump to 50%.

**Handling:** gate returns `HOLD` because sample floor is unmet. A true 0% error rate cannot be inferred from 5 requests. Hold low traffic, extend observation, or add synthetic/load tests if appropriate.

### Scenario B — Candidate Beats Stable Yet Both Breach SLO

Stable 5xx is 2%, Candidate is 1.5%, while the hard SLO threshold is 1%.

**Handling:** candidate shows better relative performance than Stable yet still fails the absolute threshold. Do not auto-promote simply because the candidate has fewer errors. Investigate the underlying incident and decide per release policy.

### Scenario C — p95 Passes Yet p99 Spikes Hard

Candidate p95 is close to Stable, but p99 jumps from 900 ms to 4 seconds. Failures cluster on tenants with large datasets.

**Handling:** hold traffic share and segment by tenant/workload class. Inspect traces and dependency latency. If p99 is a predefined guardrail and exceeds its limit, do not promote even though p95 passes.

### Scenario D — Metrics Pipeline Goes Stale

The collector disconnects for 5 minutes; dashboards show flat 0% error rate. The gate evaluator keeps running.

**Handling:** telemetry freshness/completeness fails, so the gate returns `HOLD` or `ERROR`. Do not promote. Restore the pipeline, identify the missing interval, and re-evaluate on valid data.

### Scenario E — Regression Appears in Only One Region

Candidate has a low overall error rate, yet Region C sees 5xx jump 4× due to a regional dependency connection.

**Handling:** gates must segment by region for critical paths. Hold or drain traffic in Region C, inspect dependencies and routing. Never let healthy numbers in other regions mask a local outage.

### Scenario F — Increasing Traffic Overloads a Shared Dependency

Candidate shows zero errors at 5%, but at 25%, DB queries jump and the connection pool nearly exhausts.

**Handling:** enforce saturation/dependency guardrails alongside error/latency. Stop ramping traffic, check query counts and capacity. Optimize code or limit rollout; never wait until 5xx rises to react.

### Scenario G — Gate Flaps Between Pass and Fail

Error rate swings sharply across 1-minute windows due to low request volume.

**Handling:** apply sample floors, longer windows, hysteresis, or consecutive windows; critical events still stop immediately. Never ramp traffic on a single passing window.

### Scenario H — Metrics Look Good Yet Integration Tests Were Skipped

Candidate shows good error rate and latency at 5% Canary, but the pipeline skipped integration tests because the test environment was down.

**Handling:** never treat skipped as pass. Hold rollout at current level or dial to 0 per policy; restore the test environment and rerun mandatory suites on the exact image digest. If tests cannot run, obtain an authorized audited exception; never auto-promote.

### Scenario I — API Succeeds Yet Business Data Is Wrong

Candidate returns 201 for all order creation requests with a low error rate, yet reconciliation finds several orders whose totals disagree with the payment provider.

**Handling:** business invariants are violated, so stop the candidate by severity, preserve traces/logs, and reconcile orders/payments. Inspect currency, rounding, retries, and idempotency. Never use HTTP success to conclude release quality.

## 13. Runbook When Quality Gates Fail

| Step | Action | Evidence to Store |
| --- | --- | --- |
| 1. Identify stage | Candidate version, traffic weight, route, and region | Release ID, rollout stage |
| 2. Check data | Freshness, completeness, numerator/denominator, and sample count | Query snapshot and data timestamp |
| 3. Classify gate | Warning, Hold, Fail, or evaluator Error | Policy version and metric values |
| 4. Hold traffic | Prevent weight increases while evidence lacks | Before/after traffic weights |
| 5. Investigate | Compare Stable/Candidate, traces, logs, and dependencies | Trace/log links, hypotheses |
| 6. Containment | Pause, reduce candidate, toggle flag, or rollback by severity | Actor, timestamp, and action |
| 7. Verify | Re-measure errors, latency, saturation, and SLO | Post-containment dashboard |
| 8. Decide | Fix, retry, or terminate release | Owner, approver, and ticket |
| 9. Record audit | Store metrics, queries, thresholds, and overrides if any | Gate decision record |

Never tweak thresholds during a failing gate just to push a rollout forward. If a threshold is wrong, stop promotion, review policy, and publish a new approved revision.

## 14. Quality Gate Checklist

### Before Opening Candidate Traffic

- [ ] Primary SLIs defined for errors, latency, and saturation.
- [ ] Numerators, denominators, status/error classifications, and route scopes defined.
- [ ] Absolute thresholds and allowed regressions vs. Stable selected.
- [ ] p95/p99 or latency metric selected matching SLO.
- [ ] Minimum sample count and minimum observation duration set.
- [ ] Required hours/regions/cohorts/workloads to cover identified.
- [ ] Telemetry freshness/completeness gate exists.
- [ ] Critical safety triggers exist independent of aggregate metrics.
- [ ] Clear Pass/Warn/Hold/Fail/Error actions defined.
- [ ] Queries, units, labels, and policy evaluator tested before production.

### During Rollout

- [ ] Candidate and Stable compared on same routes/traffic classes where possible.
- [ ] Request counts displayed alongside error rates and percentiles.
- [ ] p95/p99, dependency saturation, and queue lag monitored.
- [ ] No promotion when samples are insufficient or telemetry is stale.
- [ ] Re-evaluated after every traffic increase.
- [ ] Release/config/flag revisions and traffic weights recorded.
- [ ] On-call responder and pause/rollback capability available.

### Post-Rollout or Post-Rollback

- [ ] Service-wide SLOs and guardrails verified.
- [ ] Confirmed candidate receives no unintended traffic outside scope.
- [ ] Metric snapshots, queries, policy versions, and decisions saved.
- [ ] False positives/false negatives logged and gates tuned via review.
- [ ] Observed long enough to catch delayed failures or batch/queue effects.

## 15. Practice Exercises

### Exercise 1 — Writing an Error Rate Gate

Stable has a 0.2% 5xx rate; Candidate has 0.6%. Policy allows a maximum 0.25 percentage point regression and sets a 1% hard limit. Candidate has 2,000 requests in 10 minutes. What state should the gate return?

**Hint:** Candidate increased 0.4 percentage points over Stable, exceeding the 0.25 allowed regression while remaining under the 1% hard limit. If policy defines exceeding regression as Fail, do not promote; return Hold/Fail per predefined severity/action. Never invent the status after seeing results.

### Exercise 2 — Combining p95, p99, and Sample Floor

Candidate has p95 420 ms, p99 2,100 ms; Stable has p95 400 ms, p99 900 ms. Candidate has only 80 requests so far. Explain why it should not promote and what data is still needed.

**Hint:** p95 rose 5%, p99 more than doubled; 80 samples may be too few for stable p99. Hold share, collect more samples, segment by route/tenant, and inspect slow traces. If a p99 hard limit is already breached, act per policy even before sample floors are met.

### Exercise 3 — Selecting an Observation Window

A service has peak traffic from 09:00–11:00 and a batch job at 02:00 AM. Rollout starts at 14:00. Is a 15-minute window enough to prove the release safe? Propose an observation plan.

**Hint:** neither peak nor batch is covered. Keep rollout at a small share across relevant cycles, run representative synthetic/load tests, and set a dedicated gate for the batch worker. Explicitly state which behaviors remain unobserved.

### Exercise 4 — Stale Telemetry

The gate evaluator sees a 0% error rate, yet the metric timestamp is 4 minutes old while policy allows at most 1 minute. Decide and explain.

**Hint:** status is `HOLD` or `ERROR`, not Pass. Stop ramping traffic, restore the pipeline, and verify completeness before re-evaluating.

### Exercise 5 — Designing Promotion Stages

Design 5% → 10% → 25% → 50% → 100% steps for an order creation API. Each step must specify sample floor, observation duration, error threshold, p95/p99, and dependency guardrails. Explain handling when one region lacks traffic.

**Hint:** vary policies by traffic volume while keeping the same SLO; never treat missing samples as Pass. For low-traffic regions, observe longer or add synthetic tests; never merge regions if merging masks local failures.

## Key Takeaways

- Quality gates are clear measurements, decision rules, and actions prior to ramping traffic.
- Readiness only confirms an instance can take traffic; it does not prove the release meets SLOs.
- Error rates require numerators, denominators, and error classifications; latency requires measurement boundaries and percentiles.
- Combine absolute thresholds with regressions relative to Stable so neither baseline incidents nor new regressions go unseen.
- Require sample floors, observation windows, coverage, and telemetry freshness together; missing data is Hold/Unknown, never Pass.
- p95/p99 and saturation/dependency guardrails surface problems hidden by averages or aggregate error rates.
- Re-evaluate after every traffic increase; stability at 5% does not guarantee stability at 100%.
- Automation needs Pass/Warn/Hold/Fail/Error states, audits, and fail-safe behavior.
- Critical safety events can stop immediately without waiting for sample floors or full observation windows.
- All example thresholds must be calibrated to each service's SLO, baseline, traffic, and business consequences.
