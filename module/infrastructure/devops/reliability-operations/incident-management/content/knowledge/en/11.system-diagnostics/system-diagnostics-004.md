# Compare State Before and After the Incident Start Time

## Learning Objectives

After this lesson, learners will be able to:

- Identify the **incident start time (T0)** from user-facing signals and explicitly state uncertainty caused by late detection, clock skew, or telemetry ingestion lag.
- Design **before – during – after incident** comparisons using comparable baselines, time windows, units of measurement, and equivalent user cohorts or services.
- Combine business SLIs, request rates, errors, latency, saturation, logs, traces, and change history to locate a verifiable **divergence point**.
- Recognize traps such as time-of-day variations, traffic shifts, sampling, low-sample error rates, inaccurate version labels, and mistaking **temporal correlation** for **causation**.
- Turn comparison findings into diagnostic decisions, mitigations, status updates, recovery verification, and inputs for blameless postmortems, runbooks, and drills.

## 1. Purpose of Before-and-After Incident Comparison

A graph showing an API p95 of 4 seconds does not by itself tell us whether that is an anomaly or the system's normal behavior. If p95 was previously steady at 0.7 seconds, jumping to 4 seconds is a strong signal; if the same operation normally takes 3–5 seconds during that hour, further analysis is needed. System diagnostics must answer **what changed, when the change began, and which change correlates with user impact**.

In service incident management (DEVOPS_INCIDENT_MANAGEMENT), this comparison serves three goals:

1. **Identify impact:** which step are users failing, how many transactions, and since when?
2. **Narrow probable causes:** which metric, trace, log, configuration, or dependency changed before or around symptom onset?
3. **Evaluate mitigation:** after an agreed action, are users completing the journey again; have queues and business states returned to normal?

These three goals do not overlap completely. A technical metric returning to baseline is good evidence of improvement, yet insufficient to confirm that all transactions completed or that a single root cause has been identified.

> **Core mindset:** Compare the same quantity, across comparable cohorts and conditions, across clear timestamps. Use differences to form and test hypotheses; never automatically treat a change near T0 as the cause.

## 2. Defining T0, Detection Time, and Change Time

### 2.1. Incident Start Time Is Not Necessarily Alert Time

In a real incident, multiple milestones typically exist:

| Symbol | Meaning | Hypothetical Example |
| --- | --- | --- |
| `T_change` | Time of deployment, config change, traffic shift, or related event | 10:55 retry policy changed |
| `T0` | Time when **user-impacting deviation** begins according to available data | Around 11:02 checkout success drops |
| `T_detect` | Time when alert fires or on-call notices | 11:08 alert recorded |
| `T_ack` | Time when team responds and opens coordination | 11:10 |
| `T_mitigate` | Time when mitigation action takes effect | 11:20 |
| `T_recover` | Time when business outcomes meet recovery criteria | 11:33 |

If you look at the 11:08 alert and assume "the incident started at 11:08," the pre-incident window may accidentally include 6 minutes of errors. Likewise, the 10:55 deployment is only an **investigation candidate**; it does not replace evidence for `T0`.

Incidents can start gradually: error rate climbs from 1% to 3%, then 10%. Without a sharp breakpoint, record an **estimated range** such as "T0 in [10:59, 11:03], per completion SLI"; avoid false precision down to the exact second.

### 2.2. Align Timestamps and Account for Telemetry Lag

Different sources often use or display different timestamps:

- **Event time:** when the event occurred at the client, service, or broker.
- **Ingest time:** when the log/metric/trace was recorded by the observability platform.
- **Alert time:** when the detector met conditions to fire an alert.
- **Deploy effective time:** when most or a specific cohort of instances began serving the new version, which may be after the deployment job started.

Standardize on one timezone—typically UTC in technical timelines—and display local time in stakeholder communications if helpful. Check whether host clocks are synchronized; even tens of seconds of skew weaken "A happened before B" inferences when events sit close together.

For asynchronously shipped logs, a log arriving later does not mean the operation started later. With rolling-window metrics, a data point at 11:05 reflects requests from several preceding minutes. Explicitly record **window width**, **resolution**, **sampling**, and **collection lag** when establishing T0.

### 2.3. Build a Transparent Timeline

Maintain a shared table in the incident channel or coordination tool:

```text
10:55  Retry policy changed in checkout v3 group; causality unconfirmed
11:02  Completion SLI begins deviating from baseline on web / region A
11:03  Checkout p95 rises sharply, error rate begins climbing
11:08  Alert triggered
11:10  IC confirms impact level and assigns investigations
11:16  Trace comparison identifies outbound attempts/order elevated on v3
11:20  Policy rolled back in region A
11:25  Attempts/order and HTTP errors drop; pending transactions remain
11:33  Completion SLI recovered, backlog and stuck transactions reconciled
```

**This is a hypothetical timeline.** In practice, each line should include an evidence link, author, update timestamp, and "verified / unverified" status. This helps the Incident Commander communicate accurate confidence and supports the post-incident postmortem.

## 3. Choosing Meaningful Baselines and Comparison Windows

### 3.1. Three Observation Intervals to Distinguish

Avoid simplistic "before" and "after" single snapshots. Depending on the incident, inspect:

- **Pre-incident (baseline):** a normal operating window close enough to T0 to match configuration and traffic, without containing error onset.
- **During incident (incident window):** from initial SLI deviation until mitigation takes effect; split further if impact shifts.
- **Post-mitigation (recovery window):** an observation interval long enough to verify technical metrics and user journeys recover, including queues, retries, and final states.

```mermaid
flowchart LR
  A[Normal baseline] --> B[T0: Initial SLI deviation]
  B --> C[During incident: impact and diagnostics]
  C --> D[Mitigation takes effect]
  D --> E[Verifying recovery]
  E --> F[Recovered per business criteria]
```

If a canary or per-region rollout just occurred, windows must also be defined **per cohort**. Region A's T0 may differ from region B's.

### 3.2. What Counts as "Equivalent" Conditions?

The table below highlights comparisons that easily mislead:

| Factor | Appropriate Comparison | Trap If Ignored |
| --- | --- | --- |
| Time of day, day of week | Same type of time slot, similar traffic day, accounting for seasonality | Comparing peak hour to off-peak and calling load growth a bug |
| Route and journey | Same endpoint, method, business step, and success definition | Mixing login with checkout makes latency meaningless |
| Region and channel | Same region, mobile/web, payment method, or affected group | Small-cohort failure masked by aggregate |
| Version and config | Separate pre/post rollout and versions when labels are accurate | Mixing canary and stable distorts distributions |
| Traffic and request size | Compare RPS, concurrency, payload, fan-out, and task-type mix | Legitimate load growth mistaken for regression |
| Sampling and telemetry | Same measurement source, sampling rate, unit, and calculation | Instrumentation change makes numbers "jump" |
| Data quality | Account for ingest lag, sample size, clocks, and missing data | Drawing conclusions from an incomplete window |

If the baseline right before T0 was already affected by a silent degradation, compare with the previous week at the **same time of day** or an unaffected cohort. Historical baselines also have limits if product behavior, configuration, or customer mix has shifted.

**A baseline is a conditional reference standard**, not a permanent constant. With sparse data, say "insufficient evidence" instead of inventing exact thresholds.

### 3.3. Do Not Let Aggregate Rates Hide Affected Cohorts

Hypothetical example: before the incident, web represents 50% of transactions at 99% completion, and mobile represents 50% at 97%; overall rate is 98%. Later, web drops to 80% success while shrinking to 5% of transactions, whereas mobile rises to 99% success and grows to 95%; the overall rate remains roughly 98.05%. The aggregate barely moves, yet web is experiencing a severe incident. This illustrates how **sample composition shifts** can hide degradation in a subgroup; aggregate rates cannot prove all groups are healthy.

Therefore, inspect **both totals and meaningful segments**, without adding excessive label dimensions that explode cardinality or leak personal data. Pick technically meaningful dimensions: region, version, route, channel, payment method. Check request/transaction counts in each group to avoid interpreting rates from tiny samples.

## 4. Signals to Cross-Check on Both Sides of T0

### 4.1. Start with User Outcome Metrics

| Signal Group | Comparison Question | Example |
| --- | --- | --- |
| **Journey completion rate** | How many fewer users succeed, and which cohort dropped? | Checkouts completing within business deadline |
| **Error rate** | Which error types rose? Are there errors not reflected as 5xx? | HTTP 5xx, client timeouts, business failures |
| **Latency** | How did p50, p95, p99 shift by route/cohort? | `POST /checkout` p95 from 0.8 s to 5.2 s |
| **Throughput/concurrency** | Did RPS, concurrent sessions, or abandoned requests change? | Frontend request rate flat while downstream attempts rise |
| **Backlog and final state** | Did pending transactions, queue depth, consumer lag, or DLQ grow? | API returns `202` but orders stay unconfirmed |

**HTTP 200/202 does not guarantee business success.** An order may be accepted and later fail in a consumer; measure final state and end-to-end latency if that is the user-expected outcome.

Distinguish **absolute counts** from **rates**: a 50% error rate across 2 requests has different reliability than 5% across 10,000 requests. Inspect denominators, traffic volume, and window duration alongside every rate.

### 4.2. Dependencies, Saturation, and Limiting Factors

Cross-check both upstream and downstream of the failing step:

- **Application:** request rate, categorized errors, concurrency, queues/thread pools, retries and timeouts, connection wait time.
- **Database:** query latency by operation type, pool acquire time, active connections, lock waits, replication lag where relevant.
- **Cache:** hits/misses, evictions, TTL, latency, fallthrough load pushed to DB.
- **Broker/worker:** enqueue, successful consume, retries/requeues, message age, DLQ, active consumer count.
- **Network/partners:** DNS/TLS/connect times, retransmissions if observable, path-specific latency and errors; separate local timeouts from partner-returned errors.
- **Resources:** CPU, memory, GC, I/O, resource limits, autoscaling, and throttling.

If checkout slows down after T0, that does not mean `checkout-api` generated the latency itself. It may be waiting on a database, queue, network call, or receiving extra load from upstream retries. Look for the **earliest evidenced divergence point** between healthy and failing requests.

### 4.3. Compare Traces and Logs Over Time

Distributed traces can show that before T0 a request called inventory once, whereas after T0 an equivalent operation has three client spans due to retries. Note, however:

- A parent span may include wait periods; do not sum all child spans, especially with parallel calls.
- Sampling may omit failing requests or low-traffic cohorts; check sampling rates and policies before generalizing.
- Requests timing out before logging often do not appear in server-side telemetry.
- A shared `trace_id` helps only when context propagation is intact; queue processing may use a separate correlation ID.
- Logs need event time, service, version, instance, and error type; tokens, payment details, and sensitive data must be masked.

Illustrative log with UTC timestamp:

```json
{
  "timestamp": "2026-11-30T04:03:12Z",
  "service": "checkout-api",
  "version": "v3",
  "region": "region-A",
  "operation": "inventory-reserve",
  "trace_id": "7c9ab1...",
  "attempt": 3,
  "outcome": "timeout",
  "duration_ms": 1200
}
```

Do not blame retries for the entire incident from a single log. Cross-check attempts/request across the full dataset, change timeline, downstream latency, and cohorts without the new retry policy.

## 5. Repeatable Comparison Procedure During an Incident

### Step 1. Record Decision Question and Milestones

Example: "After T0, is checkout slow because user traffic grew, because of the retry change, or because of the payment provider?" Set a provisional T0 from the completion SLI and note uncertainty. Keep deployment, alert, and mitigation timestamps separate.

### Step 2. Choose Measurements and Cohorts

Select at least one **user SLI**, one entry-point metric, one metric for the suspected dependency, and one change-event source. Specify route, version, region, and time window; verify sample counts are sufficient to interpret.

### Step 3. Normalize and Check Data Quality

Verify units (seconds/milliseconds), metric types (counter/gauge/histogram), labels, clock skew, scraping intervals, missing series, counter resets, sampling, and ingest lag. With Prometheus, **counters** normally require `rate()` or `increase()` over a reasonable window; never subtract raw counter values across two timestamps because counters reset on process restarts.

### Step 4. Read Changes Across Multiple Layers

Move from business success → API boundary → dependency calls → saturation / retries / queues → deploys and config. Answer separately:

1. **What changed?** Magnitude and direction of change, affected cohort.
2. **Since when?** Estimated T0 and event ordering within telemetry limits.
3. **Where did it change?** One route, region, version, or system-wide?
4. **What changed at the same time that may be unrelated?** Traffic, autoscaler, provider, cache, feature flags.
5. **What did not change?** Comparable control cohort or other journey steps.

### Step 5. Write Hypotheses and Refutation Signals

Example:

> **Hypothesis H1:** The v3 retry policy amplifies inventory calls per checkout after T0, causing queueing and timeouts. **If true**, outbound attempts/checkout and inventory p95 rise in the v3 cohort while the stable cohort changes little. **Weakening evidence:** inbound checkout RPS rises proportionally; attempts/checkout stay unchanged despite reliable telemetry; or symptoms started before v3 received traffic.

If only temporal coincidence is visible, keep status as "testing." Multiple causes can hold simultaneously: a timeout change causes initial failures, and retries then amplify load.

### Step 6. Pick Safe Checks and Coordinate Mitigation

Prefer dashboards, filtered logs, traces, and config diffs before injecting load or mutating state. In severe incidents, the Incident Commander may authorize a vetted safe rollback to cut impact **while** investigation continues. Ensure every production change has an owner, guardrails, rollback path, and scribe record.

### Step 7. Compare Post-Mitigation and Verify Recovery

Repeat the same measurements and cohorts over a representative window:

- Did business SLIs/SLOs recover?
- Are error rate, p95, and throughput in the affected cohort back within acceptable bounds?
- Did outbound retries, queue lag, and saturation drop as predicted?
- Were pending transactions, duplicate-processed items, or indeterminate states resolved?
- Do any user segments, regions, or versions still have errors?

Never declare "fully recovered" based solely on a green HTTP chart.

## 6. Illustrative PromQL Queries for Comparison

The examples below assume the application exports Prometheus metrics with corresponding names and labels; **adjust to actual instrumentation**. They assist in reading time points on dashboards and do not automatically prove causation.

### 6.1. HTTP 5xx Rate by Region and Version

```promql
sum by (region, version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Read alongside **absolute RPS** and sample counts per version/region. If no error series exists for a group, division may return no series rather than zero; distinguish **no data** from **zero errors**. The metric tracks only HTTP 5xx, not all business failures.

### 6.2. Cohort p95 Latency with Classic Histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, region, version) (
    rate(http_server_duration_seconds_bucket{
      service="checkout-api",
      route="/checkout"
    }[5m])
  )
)
```

Results are in **seconds** if metric naming matches assumptions. Histograms need adequate sample counts and bucket boundaries. Do not average multiple p95s to compute an "overall p95"; aggregate buckets properly first and then compute the quantile. Compare p50 and p99 to see distribution skew, always alongside request counts.

### 6.3. Outbound Inventory Calls per Checkout

```promql
sum by (region, version) (
  rate(http_client_requests_total{
    service="checkout-api",
    peer_service="inventory-service"
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

This ratio approximates **attempts per checkout** only when each valid checkout performs one logical inventory operation. If flows have legitimate fan-out or asynchronous retries, instrument by `logical_operation_id` or equivalent. Ensure labels and sample counts align after grouping.

### 6.4. Request Volume in a Window

```promql
sum by (region, version) (
  increase(http_server_requests_total{
    service="checkout-api", route="/checkout"
  }[10m])
)
```

`increase()` estimates counter growth over a window and can return decimals due to extrapolation; do not treat it as an exact business transaction ledger. For high-volume windows, rate/increase metrics allow relative comparison; for transaction reconciliation, use proper business data sources.

## 7. Case Study: A Retry Change and a Checkout Incident

> **All timestamps, system names, and metrics in this section are hypothetical** to illustrate the comparison process.

### 7.1. Context

A web service handles checkout, calls inventory and payment, then persists order state. The journey counts as successful when the transaction reaches a confirmed business state, not merely when HTTP responds.

```mermaid
flowchart LR
  U[Checkout user] --> A[checkout-api]
  A --> I[inventory-service]
  A --> P[payment-adapter]
  A --> D[(order-db)]
  A --> Q[[order-events]]
  Q --> W[order-worker confirms state]
```

At **10:55**, checkout v3 rolled out in **region A**, changing inventory retries from max 1 attempt to 3 attempts per logical operation. At **11:08**, an alert reported elevated checkout errors, yet according to the business SLI, completion rate had already dropped starting around **11:02**. T0 was recorded as **11:01–11:03** (estimated), rather than alert time.

The team compared the same route, region A, same payment method group, and adjacent windows. To rule out global traffic shifts, they also checked the stable cohort serving similar requests in region B, while explicitly noting user distributions between the two regions may differ.

### 7.2. Three-Window Comparison

| Hypothetical Metric | 10:40–10:50 (baseline) | 11:03–11:13 (incident) | 11:25–11:35 (post-mitigation) |
| --- | ---: | ---: | ---: |
| Checkout inbound requests/min, region A | 400 | 405 | 398 |
| Checkout HTTP 5xx | 0.4% | 10.5% | 0.6% |
| Checkout p95 | 0.8 s | 5.6 s | 0.9 s |
| Inventory attempts per logical checkout | 1.0 | 2.6 | 1.0 |
| Inventory p95 | 0.20 s | 1.65 s | 0.24 s |
| Checkout completion SLI | 99.1% | 85.0% | 98.9% |
| Orders pending past business threshold | 7 | 260 | 12 |

Initial observations:

- **Real user impact:** completion SLI dropped, not only HTTP 5xx rising.
- **Inbound traffic nearly unchanged:** no sign that raw user traffic growth explains elevated attempts.
- **Divergence point at inventory calls:** attempts per logical operation rose alongside inventory and checkout latency.
- **Improved post-mitigation:** all metrics returned near baseline, though pending orders still require reconciliation.

Comparing the table alone does not prove v3 is the sole cause. Observation conditions, when config took effect, and factors like autoscaling or initial timeouts still require verification.

### 7.3. Evidence from Traces and Configuration Changes

The team sampled successful and failing requests with matching route, version, region, and conditions. Before T0, the inventory span showed one attempt. After T0, many v3 requests showed 2–3 client spans to inventory before timing out; stable region B still typically showed one attempt. Inventory saturation metrics in region A grew alongside queue depth while inbound user request rate stayed flat.

Version v3 logs and config diffs confirmed the retry policy took effect before the completion SLI dropped. These findings strengthen the **retry amplification** hypothesis because mechanism, scope, chronological order, and independent telemetry sources align.

At the same time, the team noted a follow-up item: investigate why inventory initially timed out on certain requests—whether timeout settings were too tight or pre-existing saturation existed. Retries may be an **amplifying factor** rather than the **initial trigger**.

### 7.4. Mitigation and Post-Change Comparison

Because impact was large, the Incident Commander decided to roll back the retry policy per runbook at **11:20**. Operations verified reversibility and transaction state compatibility; the change was logged in the timeline. Others continued monitoring completion SLI and pending transactions.

From **11:25 to 11:35**, attempts/checkout dropped back near one, p95 and errors fell, and completion SLI neared baseline. The shift **matches predictions** of the retry amplification hypothesis and shows mitigation was effective. However, concurrent factors like traffic shifting or autoscaling could exist; the team must check their timelines before asserting causation.

The team inspected order-worker, backlogs, pending transactions, and idempotency to ensure no duplicate confirmations or double charges occurred. If any cohort still fails, the incident cannot be considered fully recovered even if HTTP dashboards look fine.

### 7.5. Evidence-Grounded Status Updates

**Example update at 11:15:**

> We observed checkout completion rates in region A declining since around 11:02; the alert triggered at 11:08. Inbound checkout volume has not risen significantly, while inventory calls per checkout are above baseline. The team is inspecting the impact of the new retry policy and preparing mitigation per procedure. Root cause is not yet confirmed.

**Example update at 11:36:**

> Following rollback of the retry policy, checkout completion rate and latency have returned near pre-incident levels; repeated inventory calls also dropped. We are reconciling remaining pending orders and monitoring stability before declaring full recovery. Current data supports retry amplification as a significant contributing factor, while the initial failure trigger requires further investigation.

This communication separates **what was observed**, **what was done**, and **what remains unknown**, avoiding turning hypotheses into public conclusions before evidence suffices.

## 8. Common Traps in Time-Based Comparisons

| Trap | Consequence | Prevention |
| --- | --- | --- |
| Using alert time as T0 | The "before" window may already contain errors | Find when SLI first deviated from baseline; note uncertainty |
| Mixing event time with ingest time | Reverses before/after ordering, inverted conclusions | Standardize timezone; account for clock skew and ingest lag |
| Comparing peak hour with off-peak | False regression from load and request-mix shifts | Compare same time slot/cohort; inspect RPS and concurrency |
| Reading only aggregate graphs | Errors affecting a small region/version are masked | Segment meaningfully and verify sample sizes |
| Reading p95 from very few requests | Unstable percentiles lead to over-claiming | Inspect counts, bucket sizes, and measurement window |
| Averaging multiple p95s | Statistically invalid, hides tail latency | Merge histogram buckets properly to compute aggregate p95 |
| Assuming "no logs" means no errors | Logging pipeline may drop, lag, or sample | Check source quality and cross-check independent sources |
| Trusting raw counters across restarts | Counter drop looks like a system drop | Use `rate`/`increase` appropriately and watch for resets |
| Blaming the closest deploy | Confuses temporal correlation with causation | Verify cohort, mechanism, predictions, and counter-evidence |
| Assuming rollback proves root cause | Misses initial triggers or concurrent changes | Record confidence levels and keep post-recovery investigation |
| Verifying only green HTTP status | Misses backlogs, pending payments, async failures | Verify user journey and final business state |

## 9. Embedding Comparisons into Incident Command and Postmortems

During an active incident, responsibilities can be assigned as:

| Role | Responsibility |
| --- | --- |
| **Incident Commander** | Use impact and time-based evidence to classify severity, coordinate mitigation, decide when recovery is confirmed |
| **Investigator** | Establish provisional T0, select cohorts, compare metrics/traces/logs, update hypotheses and evidence limits |
| **Remediation lead** | Check changes, authority, compatibility, rollback, and guardrails; announce when actions actually take effect |
| **Communications lead** | Consistently communicate impact, onset time, actions, status, and certainty |
| **Scribe** | Maintain sourced timeline, before/during/after table, T0 revisions, and decisions |

A small team may combine roles, but should maintain **one clear timeline**, marking inaccuracies as corrected with reasons rather than deleting them. Moving T0 back from 11:08 to 11:02 can change both impact assessment and alert evaluation.

Post-incident, use the before/during/after table to write a blameless postmortem:

```text
User journey and impact:
Estimated T0, derivation method, and uncertainty:
Baseline and comparison windows (with cohorts and sources):
Earliest proven divergence point:
Related changes and hypothesized mechanisms:
Supporting / weakening evidence per hypothesis:
Mitigation interventions and guardrails:
Before / during / after results and business checks:
Telemetry, timestamp, or sampling gaps:
Initial trigger and amplifying factors (if verified):
Improvements to alerts, dashboards, runbooks, and drills; owners:
```

The goal is to understand mechanisms, observability limits, and decisions in context at the time. Avoid blaming individuals just because a deployment occurred near T0; systems must be designed to detect, limit blast radius, roll back, and recover safely.

## 10. Direct Application Checklist

- [ ] Identified the **user journey** and definition of business success.
- [ ] Separately recorded **T0 (with uncertainty)**, alert, acknowledgement, system changes, mitigation, and recovery verification.
- [ ] Standardized timezone, event time vs. ingest time; accounted for clock skew and telemetry lag if present.
- [ ] Selected baseline, incident window, and recovery window with sound logic.
- [ ] Compared identical route, region, channel, version, and task type; verified traffic and sample counts.
- [ ] Measured user SLI, error rate, latency, throughput, and backlog/final state where relevant.
- [ ] Checked dependencies, retries, queues, resource saturation, and change history around T0.
- [ ] Used metrics, logs, and traces to pinpoint the **divergence point**, noting source limitations.
- [ ] Stated hypotheses with predictions/refutations; did not equate temporal coincidence with causation.
- [ ] Coordinated mitigation with owner, guardrails, authority, and timeline; prioritized user safety.
- [ ] Post-action, compared the same metrics/cohorts and verified **end-to-end business outcomes**, backlog, and stuck data.
- [ ] Fed evidence and interpretations into a blameless postmortem, proposing runbook and drill improvements.

## 11. Self-Check Questions and Exercises

**Exercise 1 — T0 or alert?** An alert fires at 15:12, yet the payment funnel shows success began dropping at 15:05. A deploy occurred at 15:00. Which timestamp should be T0? Can we conclude the deploy caused the failure?

**Hint:** Provisional T0 is around 15:05, subject to data resolution and lag. Alert is `T_detect`, deploy is `T_change`. Linking the deploy to failure requires proving cohort exposure, mechanism, and matching signals, not relying on chronological order alone.

**Exercise 2 — Non-equivalent baseline.** An on-call compares checkout p95 at 02:00 vs. 12:00 and concludes the system slowed down threefold. What is missing?

**Hint:** Compare the same route, region/version, transaction type, and equivalent time-of-day/load conditions; inspect RPS, concurrency, sample size, distribution, and appropriate historical baselines. Latency rising with load does not by itself prove a software bug.

**Exercise 3 — Failure masked by aggregate.** System-wide HTTP 5xx is unchanged, yet 20% of checkouts in region A fail. Why inspect cohorts?

**Hint:** Aggregates can mask localized impact; compute numerators/denominators by region, version, and journey, ensuring segments have enough requests. An incident severely impacting a smaller group still warrants classification based on actual impact.

**Exercise 4 — No error logs before T0.** You see the first error log three minutes after T0; can you conclude failing requests only started then?

**Hint:** No. Check sampling, ingest lag, logging level, event time, logging service, and pre-instrumentation failure paths. Use SLIs, traces, and metrics from independent sources.

**Exercise 5 — HTTP recovered but orders remain stuck.** After rollback, p95 and 5xx return to baseline; thousands of orders stay `pending`. Can the incident be closed?

**Hint:** Not yet. Check queues/workers, retry/idempotency, final-state reconciliation, duplicate-processing risks, and journey completion rate. Set `T_recover` per agreed business criteria.

---

**Remember:** Comparing state before and after incident onset establishes **what actually changed**, **where**, **when**, and **how users were affected**. Measure T0 accurately, pick equivalent baselines and cohorts, correlate multiple evidence sources, guard against temporal coincidence, and re-verify after mitigation. This enables Incident Command to make data-driven decisions, communicate carefully, and improve the system via blameless postmortems.
