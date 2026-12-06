# Handling Conflicting Indicators or Missing Data Within a Stage

## 1. Why does progressive delivery need rules for ambiguous signals?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary in terms of downtime, resources, and risk level; and practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud. With progressive delivery, a new version expands gradually across multiple stages. At each stage, operations must decide whether to increase traffic, hold exposure for further observation, or stop and roll back.

This decision relies on indicators such as error rate, latency, throughput, resources, business outcomes, databases, caches, and queues. However, signals are not always consistent or complete. For example:

- HTTP 5xx drops, yet payment success rate also drops.
- CPU and memory are stable, yet p99 latency spikes sharply.
- Dashboards report zero errors because telemetry data was lost.
- Canary receives only a few dozen requests, providing too few samples to conclude.
- Aggregate metrics look good, yet one tenant or region is experiencing severe errors.

Automatically ramping traffic in such situations risks expanding an unsafe release. Rolling back immediately on a single noisy metric risks halting a healthy release. Therefore, you need a process that distinguishes **bad signals**, **good signals**, **conflicting signals**, and **insufficient data to conclude**.

After this lesson, you can inspect observability data quality, prioritize indicators, handle conflicting metrics or insufficient samples, design stage decision gates, and record evidence for promote, hold, or rollback decisions.

## 2. Four signal evaluation states

Do not force every outcome into two states (PASS/FAIL). In progressive delivery, classify each signal group into four states:

| State | Meaning | Typical action |
| --- | --- | --- |
| **Healthy** | Valid data, sufficient samples, and conditions within thresholds | Eligible to consider promotion if all mandatory gates pass |
| **Unhealthy** | Reliable evidence of guardrail violation or severe fault | Stop increasing traffic; roll back or shed traffic per runbook |
| **Inconclusive** | Valid data, but insufficient samples, observation window, or confidence to conclude | Hold current stage, continue bounded data collection |
| **Invalid / Missing** | Missing, stale, mislabeled data, query errors, or unreliable telemetry pipeline | Do not promote; restore observability or shift to a safe operational state |

The last two states do not equal Healthy. **No error data does not mean no errors.** If dashboards receive no metrics, displayed zeros or blank charts cannot serve as evidence of safety.

A release may promote only when all mandatory guardrails are Healthy, data is valid with sufficient samples, and no unresolved Unhealthy signals exist. Inconclusive or Invalid/Missing states must block traffic expansion by default. Exceptions may only be granted when an authorized person explicitly documents scope, rationale, expiration, and mitigations per organizational procedure.

## 3. Classifying indicators before reading dashboards

Not every metric plays the same role. Identify what question a metric answers and how severe its degradation is.

### 3.1. Guardrails and target indicators

**Guardrails** protect the system or users. Examples: 5xx rate within threshold, p99 within allowed increase, zero monetary discrepancies, no dead-letter queue growth, or no SLO breaches. When a critical guardrail is violated, the release must stop even if other metrics look good.

**Target indicators** measure the benefit or behavior the release aims to improve, such as payment success rate, order completion time, workflow completion rate, or processing cost per transaction. Target indicators show whether the release achieves desired outcomes, but they do not replace safety guardrails.

### 3.2. Leading and lagging indicators

- **Leading indicators** appear early: startup failures, readiness, restarts, CPU throttling, connection pool waits, 5xx, timeouts, queue lag.
- **Lagging indicators** appear after a delay: refunds, chargebacks, canceled orders, reconciliation mismatches, batch errors, support tickets, or churn.

A Canary might show clean infrastructure metrics during the first 5 minutes while business errors only emerge when a queue worker processes jobs 20 minutes later. Choose an observation window long enough to cover business cycles and dependency delays.

### 3.3. Direct indicators and shared indicators

Separate v2 metrics from service-wide metrics:

- Per-version/release metrics: requests, errors, latency, restarts, and business outcomes for v2.
- Per-cohort/tenant/region/route metrics: the user segments actually exposed to Canary.
- Shared metrics: databases, caches, queues, payment providers, nodes, networks, and quotas.
- v1 metrics: detect spillover impact from v2 onto the version serving the remaining traffic.

Looking solely at a v2 dashboard can miss v2 overloading a shared database and causing v1 timeouts. Looking solely at service-wide totals can let v1's large traffic hide Canary-specific failures.

## 4. Verifying data quality before drawing conclusions

Before interpreting metric values, verify that data is trustworthy. This is mandatory whenever an indicator drops abnormally to zero, vanishes suddenly, or contradicts logs/traces.

### 4.1. Check freshness and time windows

- Is the metric's latest timestamp within acceptable ingestion latency limits?
- Is the dashboard using the exact time window of the current Canary stage?
- Is the query cached, downsampled, or delayed relative to raw data?
- Are logs, traces, and metrics time-synchronized for cross-checking?
- Did the observation window cover peak hours, background jobs, or required business cycles?

Stale metrics can make dashboards appear steady even during an outage. Record the latest data timestamp and pipeline lag, not just a snapshot number.

### 4.2. Check denominators and classification labels

Error rates require accurate denominators. For instance, `5xx / total requests` can be wrong if total requests are undercounted, retries are counted inconsistently, or v2 metrics lack the `release` label. Check:

- Do successful + failed requests roughly match total requests recorded at the gateway?
- Do all v2 Pods emit metrics with identical names and labels?
- Does the query accidentally merge v1 and v2, drop a region, or omit a route?
- How are retries, timeouts, canceled requests, and client disconnects counted?
- Does actual traffic match the configured percentage or cohort?

If the 5xx rate is 0 but v2 total requests are also 0 while the gateway logs traffic, the problem likely lies in telemetry or the query. Never treat this as Healthy.

### 4.3. Check dropped samples and sampling

Metrics can be lost due to scrape failures, exporter crashes, label mismatches, cardinality limits, remote-write errors, or malformed dashboard queries. Traces are often sampled, so trace counts rarely equal request counts. Logs may be sampled or dropped when buffers fill.

Cross-check multiple independent sources:

| Source | What to check |
| --- | --- |
| Gateway/load balancer | Total requests and actual routing ratios |
| Application metrics | Request count, error count, latency by release |
| Pod/container | Restarts, readiness, CPU/memory, and events |
| Logs/traces | Error samples, request IDs, routes, versions, and timestamps |
| Dependencies | Whether DB, cache, queues, and external APIs show matching signs |

Exact numeric identity across sources is not required since counting methods differ. What must be verified is that trends, scale, and discrepancies are explainable.

### 4.4. Check cardinality and cohorts

Adding labels like `user_id` or `order_id` to metrics can cause excessive cardinality and break telemetry pipelines. Typically, use bounded-domain labels such as `service`, `version`, `route`, `region`, or controlled cohorts; use access-controlled traces/logs for fine-grained investigation.

If a single large tenant dominates traffic, aggregate metrics can mask failures in smaller tenants or vice versa. Choose representative cohorts based on business risk rather than traffic share alone. For changes impacting specific account types, regions, or client versions, monitor those segments separately.

## 5. Handling conflicting indicators

When two or more metrics lead to different conclusions, do not average them intuitively or cherry-pick the prettiest chart. Follow this order:

1. Verify timestamps, queries, denominators, release labels, and data quality.
2. Determine whether the metrics measure the same scope or different cohorts/routes/versions.
3. Distinguish guardrails from target indicators; check whether any metric represents an unacceptable severe failure.
4. Trace causal links across logs, traces, dependencies, and business data.
5. Hold current traffic while investigating if immediate rollback evidence is absent; never promote in an unexplained state.
6. Document hypotheses, supporting data, contradicting data, accountable owner, and re-evaluation deadline.

### 5.1. HTTP 5xx improves, yet payment success rate drops

v2 might catch exceptions and return HTTP 200 with a business failure status, or change a checkout flow so transactions decline without generating 5xxs. Here, the business metric is the critical guardrail. Never promote just because HTTP 5xx decreased.

Inspect transaction IDs, payment provider responses, order states, retries, and reconciliations. If success rate drops beyond thresholds or mischarging is possible, stop Canary and follow the runbook.

### 5.2. p50 is stable, yet p99 rises

Median latency can hide a slow request tail. Rising p99 may affect a low-volume route, distant region, large tenant, or requests calling a slow dependency. Compare percentiles by route, region, version, and transaction type; inspect timeouts, queueing, connection pools, and sample traces.

If p99 breaches SLOs or causes severe timeouts, treat it as a guardrail violation even if p50 looks fine. If p99 fluctuates due to small sample sizes, classify as Inconclusive and collect more data before promoting.

### 5.3. CPU/memory look good, yet the database errors

v2 Pods may use little CPU while issuing slow queries, causing lock contention, or triggering connection storms. Healthy app CPU does not prove database safety. Monitor DB connections, query latency, lock waits, deadlocks, replication lag, and errors for both v1 and v2.

If a shared database exceeds thresholds, shed/set v2 traffic to 0 per runbook; protect the live service before optimizing queries.

### 5.4. Overall metrics look good, yet one cohort fails

For example, 99% of requests succeed while 100% of requests from an older mobile version fail. Aggregate metrics may stay green. Split metrics by `client_version`, tenant, region, and route; evaluate the criticality of the affected cohort. If the cohort falls under supported commitments, this is a real bug requiring halting or scoping down the release.

### 5.5. A metric alerts, yet logs show no errors

Do not assume a metric is wrong just because logs appear clean. Logs may be sampled, dropped, or missing release labels. Check the log pipeline, trace sampling, request IDs, and metric definitions. If a reliable guardrail is breached, act according to severity while investigating logging.

## 6. Handling missing data and small sample sizes

A small Canary may not generate enough requests to evaluate error rates. For instance, 1% traffic on a low-volume service yields only 12 requests in 10 minutes. Observing zero errors in 12 requests does not prove the true error rate is 0.

### 6.1. Distinguish zero errors from zero samples

Always record simultaneously:

- Observed request count (denominator).
- Error request count (numerator) under a clear definition.
- Error rate and measurement interval.
- Actual Canary traffic share.
- Independent users/tenants or sessions if that is the proper unit.

For example, `0/12 errors` differs vastly from `0/120,000 errors`. Both show an observed rate of 0%, yet their uncertainty differs dramatically. Never decide based on percentages alone.

### 6.2. Set minimum sample sizes before running

Predefine minimum requests, business transactions, or independent cohorts to observe. Thresholds depend on baseline rates, detectable effect size, variance, severity, and wait tolerance. No single minimum number fits every service.

For rare error rates, a few dozen requests rarely prove safety. Detecting small increases may require thousands or more samples depending on baseline and confidence targets. Analysts should select appropriate statistical methods and document assumptions rather than choosing sample sizes post hoc after peeking at results.

### 6.3. Use confidence intervals and proper baselines

An observed error rate is a sample estimate. With small samples, confidence intervals remain wide even with zero observed errors. A Wilson interval or appropriate binomial method can express rate uncertainty.

Do not compare Canary only against a single generic baseline number. Compare equivalent routes, times of day, regions, client versions, and cohorts. Weekday baselines may not fit peak hours or campaign days.

When running sequential statistical tests or continuously watching dashboards, use methods that control false positives/negatives. Avoid repeatedly checking standard p-values and stopping as soon as results look favorable.

### 6.4. Time-bounded observation extensions

If samples are insufficient without bad guardrails, you may hold Canary weight to gather more data. Predefine maximum observation time, target minimum samples, immediate-stop triggers, review time, owner, and the cost of running two versions concurrently.

If time expires with insufficient data remaining, the outcome is still Inconclusive. Never auto-promote just because the timer ran out. You may need to carefully expand participants, select more representative cohorts, or run supplemental staging tests.

### 6.5. Do not increase traffic solely to get samples if risk is unclear

Raising Canary percentage increases exposure and potential side effects. Only raise traffic for samples when safety guardrails pass, telemetry is trustworthy, and the step is plan-approved. If missing data stems from a broken exporter, raising traffic will not fix telemetry.

## 7. Stage-by-stage decisions in progressive delivery

Each stage has a distinct goal and exposure. Promotion criteria must be defined pre-release; percentages below are illustrative only.

| Stage | Goal | Checks before advancing | When data is missing |
| --- | --- | --- | --- |
| Internal / smoke | Verify startup and basic flows work | Startup/readiness, auth, smoke tests, no severe errors | Keep in test scope; fix telemetry or tests before opening real traffic |
| 1% | Catch coarse bugs at low exposure | 5xx, crashes, latency, critical business flows, dependencies | Hold at 1% within set limit; do not promote just because no errors appeared |
| 5% | Collect larger samples and observe cohorts | Actual ratio, sufficient requests/transactions, v1 unaffected | Hold 5%; expand cohort carefully if more samples needed |
| 20% | Confirm behavior under broader load and data diversity | SLOs, p95/p99, DB/cache/queue, per-route/tenant metrics | Investigate cohort-level missing samples; do not substitute aggregate totals |
| 50% | Confirm near-normal production load | Capacity, dependencies, business flows, v1/v2 errors, rollback readiness | Hold; check discrepancies from traffic mix and real load |
| 100% / completion | Complete traffic shift and confirm stability | No guardrail breaches; delayed jobs and data verified | Do not close release while critical metrics lack data |

Not every system needs 1/5/20/50/100% milestones. Choose stage counts based on traffic, risk, routing capability, and response capacity. An internal release may use cohorts; a high-volume API may use weighted routing; a batch job must wait at least one complete processing cycle.

## 8. Decision matrix: promote, hold, or roll back

Use the following matrix as an initial operating rule:

| Data quality | Guardrails | Target indicators | Decision |
| --- | --- | --- | --- |
| Valid, sufficient samples | Healthy | Good or no significant drop | Eligible to promote if all other mandatory gates pass |
| Valid, sufficient samples | Unhealthy | Any | Stop ramping traffic; roll back/reduce traffic per severity |
| Valid, sufficient samples | Healthy | Bad or conflicting | Hold; investigate business behavior and do not promote unexplained issues |
| Valid, insufficient samples | No breaches seen | Unclear | Inconclusive; hold stage and collect more bounded samples |
| Invalid/Missing or stale | Unverifiable | Any | Do not promote; restore telemetry or move to safe state |
| Reliable critical signal | Critical guardrail violated | May still look good | Stop immediately per runbook; do not wait for sample counts on obvious faults |

Priority order:

1. Protect users, data, and transaction integrity.
2. Protect service SLOs/guardrails and shared dependencies.
3. Ensure observability data is valid with sufficient samples.
4. Evaluate the release's target improvement goals.
5. Promote only when all mandatory gates pass.

A clearly evidenced critical indicator does not wait for minimum sample counts before action. Detecting double-charged transactions or corrupted writes is enough to halt immediately, even from a single confirmed case.

## 9. Stage troubleshooting workflow

When dashboards show conflicting or missing data, follow this sequence:

1. **Freeze traffic expansion:** hold current ratio; if severe signals exist, route traffic to a safe level per runbook.
2. **Verify telemetry:** check freshness, scrapes, denominators, labels, queries, sampling, and actual routing share.
3. **Classify indicators:** guardrail vs. target; leading vs. lagging; v2, v1, cohort, or shared dependency metrics.
4. **Cross-check independently:** compare gateway, application metrics, logs/traces, Pod events, and dependencies.
5. **Form hypotheses:** document what could explain the conflict and what data confirms or refutes it.
6. **Timebox investigation:** set duration, sample target, owner, and immediate-stop triggers.
7. **Decide:** promote, hold, reduce exposure, or roll back; record evidence and sign-off.
8. **Re-evaluate:** advance only when data is valid, guardrails pass, and blockers are resolved.

```mermaid
flowchart TD
    A[Stage evaluation point] --> B[Freeze traffic expansion]
    B --> C[Check freshness, samples, labels, and routing]
    C --> D{Data valid?}
    D -->|No| E[Invalid/Missing: hold or reduce exposure]
    E --> F[Restore telemetry and re-evaluate]
    D -->|Yes| G{Critical guardrail violated?}
    G -->|Yes| H[Unhealthy: halt and roll back per runbook]
    G -->|No| I{Sufficient samples and observation window?}
    I -->|No| J[Inconclusive: time-bounded hold]
    J --> F
    I -->|Yes| K{Conflicting indicators?}
    K -->|Yes| L[Cross-check cohort, business, and dependencies]
    L --> M{Explained and all gates pass?}
    M -->|No| J
    M -->|Yes| N[Promote next stage]
    K -->|No| O{All mandatory gates Healthy?}
    O -->|Yes| N
    O -->|No| J
```

## 10. Kubernetes inspection example

The commands below illustrate checking rollouts and telemetry. Replace namespaces, workload names, and metrics per environment. Confirm the right context before running commands on live clusters.

```bash
# Verify cluster context and rollout progress.
kubectl config current-context
kubectl -n demo rollout status deployment/checkout --timeout=180s
kubectl -n demo get deployments,replicasets,pods -l app=checkout -L version

# Inspect Pod status and recent events.
kubectl -n demo describe deployment checkout
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# Inspect Service and endpoints.
kubectl -n demo get service checkout -o yaml
kubectl -n demo get endpointslices -l kubernetes.io/service-name=checkout

# View specific Pod logs; pick exact container and timeframe.
kubectl -n demo logs <pod-name> --since=15m
```

`rollout status` reflects only Deployment status, not business metrics. Combine it with dashboards/metrics backends and release-labeled logs.

Conceptual PromQL example for 5xx rate by release:

```promql
sum by (release) (rate(http_requests_total{service="checkout",status=~"5.."}[5m])) / sum by (release) (rate(http_requests_total{service="checkout"}[5m]))
```

Queries only work if metrics carry matching labels and counters are instrumented consistently. If no series exists for release v2, empty results might render as 0 depending on dashboard settings. Display "no data" explicitly and verify request counts and scrape health before evaluating.

Example query for request count by release:

```promql
sum by (release) (increase(http_requests_total{service="checkout"}[15m]))
```

If v2 shows 0 requests while the Gateway routes traffic, inspect routes, labels, exporters, and queries. If v2 genuinely received no requests, there is no basis to evaluate its performance or error rate.

## 11. Recording evidence for decisions

Every stage evaluation needs a record so others understand why the team advanced, held, or stopped the release.

| Field | What to record |
| --- | --- |
| Release/stage | Release ID, version, current traffic ratio/cohort |
| Observation window | Start/end, timezone, and data latency |
| Traffic/samples | Request count, user/tenant count, error count, and denominator |
| Guardrails | Values, thresholds, baseline, and status |
| Target indicators | Business outcomes and delta vs. baseline/control |
| Data quality | Freshness, missing series, scrape health, label/query validation |
| Conflicts | Disagreeing metrics and explanatory hypotheses |
| Decision | Promote, hold, reduce exposure, or roll back |
| Sign-off | Release owner, observer, and stop authority |
| Next actions | Owner, deadline, and re-evaluation criteria |

Example record:

```yaml
release: checkout-v42
stage: canary-5-percent
window: "2026-11-30T14:00:00+07:00/2026-11-30T14:20:00+07:00"
traffic:
  observed_requests: 84
  expected_share: "5%"
  observed_share: "4.7%"
signals:
  http_5xx: healthy
  payment_success: inconclusive
  p99_latency: healthy
  database_connections: healthy
  telemetry_freshness: healthy
decision: hold
reason: "Insufficient payment transactions to evaluate business indicator"
next_review: "2026-11-30T14:35:00+07:00"
owner: checkout-release-owner
```

Numbers are illustrative only. Here, HTTP and p99 are steady, yet only 84 requests arrived and payment transactions are insufficient. The right call is hold, not promote. Document the predefined minimum sample target.

Never place tokens, passwords, personal data, or sensitive payloads in records, shared dashboard screenshots, or logs. Use controlled IDs and links to properly access-controlled sources.

## 12. Hands-on lab: handling conflicting data at Canary 5%

A checkout service is releasing v42. The Gateway routes 5% of requests to v42 and 95% to v41. After 15 minutes, the dashboard reports:

| Indicator | v41 | v42 | Threshold/notes |
| --- | ---: | ---: | --- |
| HTTP 5xx | 0.4% | 0.2% | Not exceeding 1% |
| p99 latency | 420 ms | 780 ms | SLO p99 under 700 ms |
| Payment success | 98.8% | 94.0% | Drop no more than 1 percentage point vs. control |
| CPU | 62% | 48% | No alerts |
| Database connection wait | 12 ms | 95 ms | Alert at 80 ms |
| Request count | 18,000 | 84 | v42 sample still small |
| Telemetry freshness | 30s | 30s | Fresh data |

Perform the following:

1. Identify which metrics are guardrails and which are target indicators.
2. Explain why lower 5xx on v42 is insufficient to promote.
3. Evaluate p99 and database wait against the given thresholds.
4. Determine whether the 94% payment result has enough samples; what extra info on succeeded/failed transaction counts is needed?
5. Decide whether to hold, reduce traffic, or roll back. State exact criteria for your decision.
6. Write a record including release, stage, sample size, freshness, conflicting signals, owner, and next review time.
7. List investigation steps for traces, DB queries, and the payment provider before reopening Canary.

### Reference approach

Do not promote. v42 p99 is 780 ms, breaching the 700 ms SLO; database connection wait is 95 ms, exceeding the 80 ms alert threshold. These performance signals require investigation and may act as guardrails depending on service policy. Payment success dropped 4.8 percentage points versus v41, exceeding the 1-percentage-point limit, though with only 84 requests you must verify exact transaction counts and uncertainty. Low HTTP 5xx does not rule out business errors.

Hold or reduce exposure based on impact severity; if p99/DB/payment thresholds are predefined hard guardrails, halt Canary and roll back per runbook. Investigate slow-transaction queries/connection pools, traces, payment provider retries, route types, and cohorts. Verify whether dashboards count all transactions and share identical denominators across v41/v42. Retry only after fixing the root cause, verifying trustworthy telemetry, and passing guardrails across a sufficiently sampled observation window.

## 13. Pre-promotion stage checklist

- [ ] Correct release, stage, traffic share, and observation window.
- [ ] Metrics are fresh; scrapes/exporters/queries work with no critical missing series.
- [ ] Denominators, numerators, release labels, routes, and cohorts verified.
- [ ] Sufficient requests/transactions per predefined minimum sample size.
- [ ] Observation window covers business delays and relevant background tasks.
- [ ] Critical guardrails unbreached on v2, v1, or shared dependencies.
- [ ] No failing critical cohort masked by aggregate metrics.
- [ ] Conflicting indicators explained with evidence or held as Inconclusive.
- [ ] Target indicators met or any drops evaluated and accepted by authorized owners.
- [ ] Promote/hold/rollback decision, sign-off, and next review timestamp recorded.
- [ ] Mechanism ready to stop or shed traffic quickly and handle side effects if rollback is needed.

## 14. Operational principles to remember

Progressive delivery is an evidence-driven decision chain. When indicators conflict, verify data quality, classify guardrails, and find root causes before promoting. When samples are lacking, hold the stage within defined time limits and collect data purposefully. When a critical guardrail is reliably breached, act immediately to protect users even if total samples are small. When telemetry is unreliable, never interpret missing data as safety.

A stage should advance only when data is valid, samples are sufficient, guardrails pass, and major discrepancies are explained. This rule helps teams avoid both errors: expanding a release on flattering yet unsubstantiated signals, and rolling back prematurely on unverified metric noise.
