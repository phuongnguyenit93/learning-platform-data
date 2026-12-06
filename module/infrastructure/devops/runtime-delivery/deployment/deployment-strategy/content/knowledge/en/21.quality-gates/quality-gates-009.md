# Preventing Continuous Auto-Rollback Loops When Indicators Fluctuate

## 1. Problem: Rollouts Flapping Between Deployment and Rollback

Automated quality gates typically read metrics and decide whether to advance, hold, or roll back a rollout. If decisions rely on a single measurement or a single threshold, the system can oscillate continuously whenever metrics fluctuate around that boundary.

For example, Canary p95 latency measures 298 ms, 305 ms, 297 ms, 309 ms while the rollback threshold is 300 ms. If every crossing triggers an immediate rollback, a brief spike aborts the rollout. After rollback, traffic and caches change so metrics recover; the pipeline automatically retries the exact same candidate and hits the exact same oscillation.

This phenomenon is called **flapping**. It erodes trust in automation, adds restart/cutover load, wastes investigation time, and causes alert fatigue so operators start ignoring warnings.

A quality gate's goal is to distinguish meaningful degradation from measurement noise while still reacting immediately to severe risks. This requires stability bands, multi-level decisions, sufficient samples, multiple independent signals, and caps on automated actions.

## 2. Understanding Noise, False Positives, and Hysteresis

### 2.1. Sources of Fluctuation

Metrics can oscillate even when a release introduces no real regression:

- Low request volume lets a few slow requests swing p95/p99 sharply.
- Traffic mix shifts between windows: heavy routes, large tenants, or cache misses rise.
- Scrape intervals, scrape gaps, counter resets, or delayed telemetry.
- Post-startup Pod warm-up: cold caches, JIT, connection pools, or unstabilized DNS.
- Autoscaling and rebalancing redistributing traffic.
- Background jobs, batches, GC pauses, or noisy neighbors creating brief spikes.
- Canary and Stable serving different populations.
- Metrics aggregated across instances with mismatched buckets or labels.

A single threshold breach does not prove the candidate caused a failure. Yet multiple good measurements do not prove safety either if samples are tiny or metrics are missing.

### 2.2. False Positives and False Negatives

- **False positive:** the gate concludes a release is bad and rolls back when fluctuations were mere noise or unrelated events.
- **False negative:** the gate misses a real regression because windows are too long, thresholds too loose, samples unrepresentative, or metrics measure the wrong impact.

Reducing flapping does not mean delaying every rollback. The goal is matching response strength to the severity and certainty of evidence.

### 2.3. What Is Hysteresis?

Hysteresis applies different thresholds or conditions to transitions in opposite directions. Examples:

- Promote only when p95 stays below 300 ms across consecutive observation windows.
- Abort only when p95 exceeds 450 ms across multiple consecutive checks.
- The 300–450 ms band in between triggers `HOLD` to keep observing.

Using one 300 ms threshold for both promotion and rollback makes the gate flip repeatedly whenever metrics hover near 300 ms. The `HOLD` band creates a buffer so minor variations do not trigger overreactions.

~~~mermaid
flowchart TD
    M[Read metrics and check samples] --> C{Severe error?}
    C -->|Yes| A[ABORT immediately]
    C -->|No| H{Sufficient samples and fresh telemetry?}
    H -->|No| W[HOLD, wait for data]
    H -->|Yes| G{Meets promotion threshold?}
    G -->|Yes, enough consecutive passes| P[PASS / advance rollout]
    G -->|Not yet| F{Sustained abort breach?}
    F -->|Yes| A
    F -->|No| W
    W --> M
~~~

## 3. Designing Three Zones: PASS, HOLD, and ABORT

### 3.1. Do Not Force Every Signal Into True/False

Quality gates should produce at least three outcomes:

| Outcome | Meaning | Action |
| --- | --- | --- |
| **PASS** | Sufficient samples, valid telemetry, and indicators in healthy zone | Permit next rollout step |
| **HOLD** | Insufficient evidence or indicators oscillating in ambiguous zone | Hold current traffic/replicas, keep measuring or investigating |
| **ABORT** | Evidence of severe regression or safety violation | Halt promotion and trigger rollback/mitigation per runbook |

HOLD is not failure. It is the right decision when traffic is low, metrics are stale, Canary is warming up, or metrics sit between promotion and abort thresholds.

### 3.2. Latency Zone Example

Suppose an API's SLO and baseline justify an illustrative gate:

| Canary p95 | Interpretation | Decision |
| --- | --- | --- |
| ≤ 350 ms | Healthy zone | Eligible to PASS if samples suffice and other gates pass |
| > 350 ms to < 500 ms | Oscillating/ambiguous zone | HOLD, keep traffic unchanged |
| ≥ 500 ms sustained | Significant regression | ABORT if samples suffice and measurement glitches ruled out |

Thresholds must derive from SLOs, per-route baselines, and business impact. Never apply 350/500 ms universally across all services.

### 3.3. Combining Absolute Thresholds and Regression vs. Stable

A candidate can breach absolute SLOs even when Stable is also slow. Conversely, a candidate can lag Stable significantly while staying under SLO.

Check both:

- **Absolute threshold:** does the candidate still meet SLO?
- **Relative regression:** how much worse is the candidate than Stable on the same population?
- **Business invariants:** any corrupted data, duplicate transactions, or business errors?

Example: Canary p95 must stay under 400 ms and no more than 15% above Stable p95. If Stable also breaches SLO, do not treat Canary as passing merely because the gap is small; return `HOLD` or follow incident policy.

## 4. Stabilization Windows, Breach Counts, and Cooldowns

When ramping Canary from 1% to 5%, systems need time for traffic, caches, connection pools, autoscaling, and telemetry to settle. This observation period is the stabilization window. Duration should account for warm-up, scrape intervals, telemetry lag, sample sizes, and business cycles. After 5 minutes with only 12 requests, p99 remains unreliable.

Instead of aborting on a single breach, require breaches across N consecutive checks or K of the last M checks. Example: evaluate every minute; abort when p95 breaches severe thresholds 3 consecutive times or ≥4 out of 5 checks; promote after 3 consecutive checks in the PASS zone. These parameters are illustrative; metrics exhibit strong autocorrelation so consecutive windows are not independent trials.

Use short windows to detect spikes and long windows to confirm sustained regressions. For non-emergency issues, require both to breach before auto-rollback. Critical invariants or safety bugs bypass debouncing and abort immediately.

After `HOLD`, promotion, or rollback, do not re-trigger the same action on every poll. Wait for telemetry/traffic to settle, record release ID and action ID. Never automatically redeploy the same artifact after rollback without investigation and approval. Cooldowns prevent repeated actions from controller retries, yet must never suppress critical alerts.

## 5. Sufficient Samples and Telemetry Quality Checks

For p99, ~1% of samples sit above the percentile. With only a few dozen Canary requests, a single request swings p99 dramatically. Before deciding, check request counts per route/cohort, display counts beside p95/p99, confirm traffic representativeness, and wait for sufficient samples. If short, return `HOLD` rather than PASS or ABORT from noisy percentiles.

Telemetry is invalid when metrics lack recent samples, scrapes fail on some Pods, counters reset, series disappear, histogram buckets mismatch across versions, version/route/region labels are missing, or queries return NaN/Inf/empty vectors. Missing data is never 0 latency or 0 error rate; gates must return `HOLD/INCONCLUSIVE` and alert on telemetry health.

Compare Stable and Canary on matching routes/methods, regions, tenant tiers, payload classes, cache hit/miss profiles, bucket boundaries, and comparable traffic-mix windows. Never average per-Pod p95/p99 values; aggregate compatible histogram buckets before computing quantiles. Segment by route/version/region so high-traffic routes do not mask low-traffic critical routes.

## 6. Using Multiple Signals Instead of a Single Metric

| Group | Indicators | What to Detect |
| --- | --- | --- |
| Latency | p50, p95, p99, threshold exceedance rate | Performance and tail latency regressions |
| Reliability | 5xx, timeouts, retries, connection errors | Failing requests |
| Saturation | CPU, memory, throttling, pool usage, queue lag | Candidate or dependency nearing overload |
| Business | Payment success, order completion, duplicates, invariants | Business impact |
| Health | Readiness, restarts, crash loops, unavailable replicas | Unhealthy serving instances |
| Telemetry | Sample count, scrape success, metric freshness | Trustworthiness of evidence |

Never use weighted scoring where good latency offsets double charges or corrupt data. Separate hard safety gates (data corruption, security exposure, duplicate payments, authorization bypass), performance/reliability gates (latency, error rate, saturation, retries), and evidence gates (sample size, telemetry freshness, population comparability). Hard safety gates can ABORT immediately; performance gates use hysteresis; missing evidence triggers HOLD.

Evaluate regression against Stable without forgetting SLOs: candidate must not breach absolute SLOs, exceed allowed regressions, spike error-budget burn dangerously, or degrade business KPIs beyond bounds. During system-wide incidents, gates can `HOLD` promotion. Do not auto-rollback a candidate if a shared dependency outage caused the issue and the candidate did not worsen it; define explicit policy.

## 7. Anti-Flapping State Machine

| State | Purpose | Permitted Actions |
| --- | --- | --- |
| PRECHECK | Verify artifact, config, telemetry, and rollback target | No traffic shifted yet |
| WARMUP | Candidate just started receiving traffic | Wait for initialization and warm-up |
| OBSERVE | Collect samples and evaluate gates | Hold current traffic |
| PASS | Conditions met to proceed | Step traffic up once |
| HOLD | Insufficient samples or ambiguous metrics | Do not auto-ramp or reduce traffic |
| ABORT | Sufficiently severe regression | Stop promotion |
| ROLLBACK | Execute action returning to stable | One rollback action per release attempt |
| COOLDOWN | Wait for system stabilization post-action | Do not auto-retry the same artifact |
| MANUAL_REVIEW | Requires human decision | Await confirmation/investigation |
| COMPLETE | Rollout finished | Post-release monitoring |

~~~mermaid
stateDiagram-v2
    [*] --> PRECHECK
    PRECHECK --> WARMUP: precheck pass
    PRECHECK --> HOLD: telemetry/config not ready
    WARMUP --> OBSERVE: warm-up complete
    OBSERVE --> PASS: enough samples and consecutive passes
    OBSERVE --> HOLD: insufficient samples or ambiguous zone
    OBSERVE --> ABORT: sustained regression
    OBSERVE --> ABORT: critical safety violation
    HOLD --> OBSERVE: fresh valid data arrives
    PASS --> WARMUP: step traffic up
    PASS --> COMPLETE: full rollout reached
    ABORT --> ROLLBACK: policy allows
    ABORT --> MANUAL_REVIEW: cause unclear
    ROLLBACK --> COOLDOWN: action finished
    COOLDOWN --> MANUAL_REVIEW: investigation needed before retry
    MANUAL_REVIEW --> PRECHECK: new approved release attempt
    COMPLETE --> [*]
~~~

Controllers must persist release ID, artifact digest, rollout attempt ID, current state and entry timestamp, consecutive pass/breach counts, sample counts, query results, telemetry freshness, action ID, and decision rationale. On controller restart, reload persisted state; never reset failure counters or auto-start a fresh rollout.

Rollback can include shifting traffic, scaling down candidate, restoring stable revision, and recording events. Use a unique action ID per release attempt; check whether actions are completed or in-flight before retrying. Each release attempt may auto-rollback at most once, then move to `COOLDOWN`/`MANUAL_REVIEW`.

## 8. Threshold Design and Policy Example

Suppose the orders API has an SLO of p95 < 400 ms and error rate < 1%. Illustrative policy:

| Condition | PASS | HOLD | ABORT |
| --- | --- | --- | --- |
| Request count in 5m | ≥ 1,000 | < 1,000 | Do not ABORT on low counts alone |
| p95 latency | ≤ 350 ms | > 350 and < 500 ms | ≥ 500 ms in 3/5 checks |
| 5xx rate | ≤ 0.5% | > 0.5% and < 2% | ≥ 2% in 2 consecutive windows |
| Relative p95 regression | ≤ 10% vs. Stable | > 10% and < 30% | ≥ 30% and sustained |
| Business invariants | No violations | Insufficient telemetry | Severe violation: abort immediately |
| Telemetry freshness | Fresh data, full series | Stale/missing | Do not auto-ABORT on no-data alone; alert telemetry |

Values illustrate how to build threshold bands. Actual SLOs, traffic, criticality, and baselines must determine final numbers.

~~~yaml
qualityGate:
  evaluationInterval: 1m
  stabilizationWindow: 5m
  minimumSamples:
    requests: 1000
  promotion:
    consecutivePasses: 3
    p95MaxMs: 350
    errorRateMax: 0.005
    relativeP95RegressionMax: 0.10
  hold:
    p95BelowAbortMs: 500
    onInsufficientSamples: true
    onStaleTelemetry: true
  abort:
    p95MinMs: 500
    requiredBreaches: 3
    evaluationCount: 5
    errorRateMin: 0.02
    consecutiveErrorWindows: 2
    immediateOn:
      - data_integrity_violation
      - security_exposure
      - duplicate_payment
  rollback:
    maxAutomaticActionsPerAttempt: 1
    cooldown: 15m
    requireNewAttemptForRetry: true
~~~

This is an illustrative policy, not a standard Kubernetes schema. Controllers must validate data types, compare thresholds, and persist state per release attempt. Never copy numbers verbatim without SLOs and baselines.

With a 1-minute evaluation interval and abort requiring 3 breaches in 5 checks, reaction takes a few minutes plus query/telemetry lag and rollback execution. For severe bugs, never wait for multiple windows; use critical overrides to stop traffic or disable features immediately.

## 9. PromQL Supporting Quality Gates

### 9.1. p95 by Version and Route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, version, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Ensure histogram buckets match across Pods and versions. Never average per-Pod p95 values.

### 9.2. Sample Count

~~~promql
sum by (version, route) (
  increase(http_request_duration_seconds_count[5m])
)
~~~

Gates must verify counts before interpreting percentiles. If queries return no series, distinguish zero traffic from scrape failures and missing telemetry.

### 9.3. Error Rate

~~~promql
sum by (version, route) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (version, route) (
  rate(http_requests_total[5m])
)
~~~

Metric labels must match instrumentation. Treat zero denominators/empty series as `INCONCLUSIVE`, never turning them into a 0 error rate.

### 9.4. Relative Regression and Telemetry Freshness

You can fetch p95 per version and compare candidate against stable within the same route/region. Handle zero stable values or missing series safely without blind division. If traffic mixes differ, relative comparisons mislead. Track latest sample timestamps and scrape health; stale metrics must not count as current results.

## 10. Applying by Recreate, Rolling Update, Blue-Green, and Canary

### 10.1. Recreate

Recreate involves downtime or reduced capacity while swapping Pods. If gates flap and repeatedly rollback/recreate, downtime and cache warm-ups repeat needlessly.

Pre-check schemas, readiness, and rollback artifacts before stopping the old version. Use startup/warm-up gates before opening requests. Never auto-restart Recreate after rollback simply because metrics recovered; cap at one attempt and require review before retrying.

### 10.2. Rolling Update

Readiness and Deployment controllers hold old Pods if new Pods stay unready. Quality gates must distinguish Pod readiness from business quality. Track errors/latency by version, tune `maxUnavailable`/`maxSurge` to capacity, and apply stabilization plus consecutive failures for promotion/abort. Avoid flapping liveness/readiness probes that cause continuous Pod restarts.

### 10.3. Blue-Green

Blue-Green performs route switches; rollback is also a route switch. If thresholds oscillate near the cutover point, routes can ping-pong between environments. Cut over only after warm-up and synthetic tests; use separate threshold zones for cutover vs. rollback; keep Blue scaled with capacity during the rollback window; post-rollback, lock auto-cutover for that attempt and require investigation.

### 10.4. Canary

Canary steps through multiple traffic increments. Each step needs its own stabilization window and sample gate. Do not increase shares when samples lag; hold weights during `HOLD`; abort on sustained regressions or critical violations; never auto-retry the same candidate post-rollback without a new attempt; compare matching routes/regions/workloads and compatible histogram schemas.

## 11. Argo Rollouts and Kubernetes Progressive Delivery

### 11.1. AnalysisTemplate

Argo Rollouts offers `AnalysisTemplate`/`AnalysisRun` to evaluate metrics during rollouts, configuring intervals, run counts, success/failure conditions, and consecutive failure limits.

Illustrative example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: orders-canary-gate
  namespace: prod
spec:
  metrics:
    - name: canary-error-rate
      interval: 1m
      count: 5
      successCondition: result[0] < 0.005
      failureCondition: result[0] >= 0.02
      failureLimit: 2
      consecutiveErrorLimit: 2
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{
              version="canary",
              status=~"5.."
            }[5m]))
            /
            sum(rate(http_requests_total{
              version="canary"
            }[5m]))
~~~

Adapt examples to your actual Argo Rollouts version and real metrics. Verify exact behavior of `failureLimit`, `consecutiveErrorLimit`, `count`, and no-data outcomes in your installed version. A single `AnalysisTemplate` does not cover an entire hysteresis policy: sample counts, post-step stabilization, critical overrides, cooldowns, and retry caps may require extra metrics or controller logic.

### 11.2. Do Not Mistake Inconclusive Analysis for Success

If Prometheus returns an empty vector or stale metrics, queries may fail to evaluate. Configure conditions so those results resolve to `Inconclusive`/`Hold` per policy; never coerce empty vectors to 0 and pass them.

### 11.3. Abort Does Not Automatically Roll Back Databases

Argo Rollouts can abort rollouts and shift traffic back to stable per strategy configuration. That does not undo schema migrations, emitted messages, or external side effects. Runbooks must separately address application, routes, feature flags, and data.

## 12. Critical Override: When Not to Wait for Stabilization

Hysteresis fits noisy performance metrics, never delaying reactions to severe safety bugs:

- Data loss or corruption detected.
- Duplicate payments or wrong transaction amounts.
- Authorization bypass or cross-tenant data leaks.
- Corrupted invariants that cannot self-heal.
- Candidate crash-looping all replicas or losing serving capacity.
- Violations breaching legal or safety boundaries.

In these cases, gates must provide an immediate `ABORT` path, record evidence, and execute mitigation without waiting 3/5 windows.

Critical overrides must avoid false triggers from untrustworthy metrics. For instance, duplicate payments should rely on verified ledger/events rather than a single log line prone to duplicate emission. Specify authoritative data sources and exact trigger conditions.

## 13. Rollbacks Can Introduce New Risks

Rollback is not free:

- Shifting traffic back to stable can create bursts.
- Stable Pods may lack warmed capacity.
- Caches and connection pools must re-warm.
- In-flight queue messages may continue generating side effects.
- New database schemas may be incompatible with old code.
- Other regions may already hold data written by the candidate.

Before auto-rolling back, confirm stable still has capacity, stable artifacts/configs are available, schemas and data match stable, no destructive migrations are mid-flight, and rollback actions execute idempotently.

If application rollback is unsafe, disable feature flags, isolate routes, pause consumers, or roll forward. Never auto-run destructive down migrations simply because a quality gate failed.

## 14. Runbook for Handling Oscillating Gates

### Step 1 – Hold Rollout

1. Put rollout into `HOLD` state.
2. Keep traffic weight unchanged and halt promotion.
3. Confirm no rollback action is already running.
4. Log release ID, version, region, and oscillation timestamps.

### Step 2 – Inspect Evidence

1. Check sample counts, metric freshness, and scrape health.
2. Inspect p50/p95/p99, errors/timeouts, and throughput.
3. Segment by route, region, tenant tier, and version.
4. Check traffic mix, warm-up, autoscaling, and dependencies.
5. Verify histogram buckets and aggregation logic.

### Step 3 – Choose Decision

- `PASS` if samples suffice, consecutive healthy windows pass, and all hard gates pass.
- `HOLD` if metrics sit in the ambiguous zone, samples are low, or telemetry is untrustworthy.
- `ABORT` if regression is sustained or a critical override triggers.

### Step 4 – If Rolling Back

1. Execute exactly one rollback action for the release attempt.
2. Confirm routes/feature flags reverted to stable.
3. Monitor stable capacity, cache warm-up, and business KPIs.
4. Reconcile data/side effects generated by the candidate.
5. Transition to `COOLDOWN` then `MANUAL_REVIEW`; never auto-retry the same artifact.

### Step 5 – Conclude Investigation

1. Determine whether root cause was regression, traffic shift, or telemetry noise.
2. Tune instrumentation or gates if needed.
3. Create a new release attempt with explicit revision/approval.
4. Record decision logs and post-rollout lessons.

## 15. Hands-On Lab: Preventing Rollback Loops When p95 Fluctuates

**Context:** the orders API deploys Canary v2. p95 oscillates around the promotion threshold; some windows lack requests. The system auto-rolls back as soon as p95 crosses the limit and auto-redeploys when metrics recover.

### Part A – Reproduce Flapping

1. Generate a p95 metric series oscillating around the threshold.
2. Simulate a controller rolling back on a single breach.
3. Let metrics recover post-rollback.
4. Watch the pipeline auto-retry the same artifact.
5. Record cutover/rollback counts and availability impact.

**Output to record:** flapping timeline and root cause.

### Part B – Add Hysteresis and HOLD

1. Set separate promotion and abort thresholds.
2. Add a `HOLD` band between both thresholds.
3. Add a stabilization window after each traffic increase.
4. Require sufficient samples and fresh telemetry.
5. Require multiple consecutive `PASS` checks to promote and multiple breaches to abort.

**Output to record:** policy thresholds, sample rules, and decision timeline.

### Part C – Cap Automated Actions

1. Persist state per release attempt.
2. Add an action ID for idempotent rollbacks.
3. Limit auto-rollback to one per attempt.
4. Add cooldown and require an approved new attempt.
5. Simulate controller restarts to verify state persists without resetting.

**Output to record:** state transition log and duplicate action count.

### Part D – Verify Critical Override

1. Simulate a brief latency spike and verify `HOLD` instead of immediate rollback.
2. Simulate a duplicate payment or data invariant breach.
3. Verify critical override triggers immediate `ABORT` without waiting for stabilization.
4. Check stable capacity and rollback compatibility.
5. Re-evaluate guardrails with samples and business evidence.

**Completion criteria:** learners distinguish noise from sustained regressions; design `PASS`/`HOLD`/`ABORT` with hysteresis; control samples and telemetry; prevent repeated rollback actions; and still react immediately to severe safety bugs.

## 16. Anti-Rollback-Loop Checklist

### Thresholds and Evidence

- [ ] Separate promotion and abort thresholds exist, with a `HOLD` band between.
- [ ] Both absolute SLOs and relative comparisons against Stable exist.
- [ ] Minimum sample counts exist per route/cohort.
- [ ] Stale, missing, or no-data telemetry never resolves to `PASS`.
- [ ] Histograms aggregate properly with compatible buckets.
- [ ] Stable and Canary compare across matching populations.

### Timing and Hysteresis

- [ ] Stabilization windows follow every traffic step.
- [ ] Consecutive passes/failures or K-of-M evaluation exist.
- [ ] Short and long windows exist for appropriate metrics.
- [ ] Cooldowns follow `HOLD`/rollback without silencing critical alerts.
- [ ] Reaction times match risk severity.

### State and Actions

- [ ] State machine includes `PRECHECK`/`WARMUP`/`OBSERVE`/`PASS`/`HOLD`/`ABORT`/`ROLLBACK`.
- [ ] State persists per release attempt.
- [ ] Rollback actions carry IDs and idempotency.
- [ ] Automatic rollbacks are capped per attempt.
- [ ] Same artifact never auto-redeploys post-rollback.
- [ ] `MANUAL_REVIEW` and decision logs exist.

### Safety and Recovery

- [ ] Critical overrides exist for data/security/payment/invariants.
- [ ] Stable holds enough capacity to absorb rollback traffic.
- [ ] Schemas/data remain compatible with stable.
- [ ] Route, application, feature-flag, and database rollbacks are separated.
- [ ] Runbooks exist for `HOLD`, `ABORT`, rollback, and investigation.

**Key takeaway:** metrics oscillating around a threshold must never cause rollouts to flip continuously. Use hysteresis with `PASS`/`HOLD`/`ABORT` bands, require sufficient samples and fresh telemetry, wait through stabilization, combine multiple signals, and persist state per release attempt. Cap automatic rollbacks and never auto-retry the same artifact after rollback, while keeping critical overrides to stop immediately whenever data, security, or core business workflows are threatened.
