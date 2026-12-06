# Distinguishing Signal Loss from Normal Operation

> **Chapter:** Incident Detection  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Practical Goal:** When charts go flat, requests drop to zero, alerts go silent, or data vanishes completely, determine whether it is **legitimately idle**, **loss of observability**, **users unable to reach the service**, or **service degradation**. Verification results must support impact classification, Incident Command, investigation, mitigation, communication, recovery, and runbook improvement.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **zero value**, **unincremented counter**, **no traffic**, **missing series**, **stale sample**, and **healthy system**—concepts frequently conflated by mistake.
2. Identify **when there is reason to expect signals** from business schedules, service inventories, heartbeats, event producers, and SLI contracts.
3. Design checks combining **measurement-path liveness**, **telemetry freshness**, **expected workload**, and **user journey outcomes**.
4. Use PromQL consciously with `up`, `absent_over_time`, `increase`, `rate`, `timestamp`, sparse data, and empty vectors; avoid turning empty queries into "0 errors."
5. Quickly triage user reports that contradict dashboard status; classify incidents by impact and risk rather than merely by missing metrics.
6. Build alert rules, runbooks, and drills for low-traffic services, legitimately idle event sources, stopped exporters, unreachable servers, and broken notification paths.
7. Verify recovery **separately** for service functionality, observability, and backlogged residual effects.

## 2. Root Question: What Does Seeing Zero Activity Mean?

A dashboard shows 0 requests per second, zero new error log lines, and a nearly flat CPU line. There are at least five explanations:

1. **Service is legitimately idle:** no users or due jobs; processes and telemetry work normally.
2. **Users cannot reach the service:** DNS, CDN, TLS, device, or frontend faults prevent requests from reaching metric instrumentation points.
3. **Recording path is broken:** exporters, collectors, scrapes, ingestion, queries, or dashboards lost data while the service may still be handling requests.
4. **Service stopped working:** process crashes, network partitions, or dependencies stop requests from arriving or completing.
5. **Measurement is no longer representative:** a deploy renamed metrics, labels, sampling, routes, or event classifiers, dropping key signals.

You cannot pick one explanation from a flat line alone. Verify **whether the data source is alive**, **whether work was expected**, **whether user journeys finish**, and **whether alert delivery works**.

### 2.1. Six Easily Confused States

| Phenomenon | Accurate Statement | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Gauge equals `0`, samples refresh steadily | At observation timestamps, the instrumented value was 0 | Service is healthy; user journeys succeed |
| Counter stays at `42`, exporter scrapes steadily | No increments occurred during that interval | No users exist, no errors occurred, or instrumented code path works |
| `rate(counter[5m]) = 0` with fresh samples | Counter did not increment over the window or rate estimates 0 | Whole system has zero traffic; no transactions were lost |
| No series matches filter | Query found no matching data | Value is zero or target truly does not exist |
| Series exists with stale timestamp/heartbeat | Source or telemetry transport likely stopped updating | Service itself is definitely dead |
| E2E synthetic passes while real traffic is 0 | Test flow works under tested conditions | All regions, versions, and tenants are healthy |

**Principle:** use "0" as a finding only when you know **what was measured, when, and on which cohort**. "No evidence of failure" differs from "evidence of no failure."

### 2.2. Four Questions for On-Call Shifts

1. **Expected:** Is there reason to expect data or activity right now?
2. **Observed:** Did we actually observe 0, a flat line, disappearance, or failure?
3. **Measurement health:** Are collection and alerting sufficiently fresh and comprehensive?
4. **User impact:** Is there independent evidence that users can still reach and finish critical tasks?

This reasoning framework runs through the entire lesson. Without proof, mark **UNKNOWN** and assign a verification owner instead of defaulting to green.

## 3. Distinguishing No Events from No Telemetry

### 3.1. Business Activity Can Legitimately Equal Zero

For example, an invoicing service runs **once at 02:00**, finishes by 02:20, and stays idle all day. At 14:00:

- `invoices_processed_total` remaining flat over 5 minutes is **normal**.
- Exporter `up` stays 1 with fresh samples.
- Scheduler heartbeat keeps updating.
- The 02:00 run passed reconciliation before deadline.
- Synthetics reading a finalized test invoice still pass.

An alert saying "`rate(invoices_processed_total[5m]) == 0` pages on-call" would false-alarm nearly all day.

### 3.2. Frozen Metrics Because Exporters Stopped Updating

Conversely, an exporter can keep serving cached old content over HTTP after a worker deadlocks; Prometheus scrapes still succeed. Then:

- `up == 1` because the scrape endpoint answers.
- Counters stay flat because the worker processes nothing.
- If the exporter exposes a "last successful business operation" gauge, an old timestamp alone cannot tell whether the worker died or had zero work.
- If an **independent heartbeat updated by a genuinely healthy work loop** exists, it reveals when a component stalls.
- If the heartbeat is updated solely by the HTTP exporter thread, it **proves only that the exporter thread runs**, not that consumers process work.

Heartbeat contracts must define **which component updates it** and what it proves. "Has heartbeat" does not guarantee every internal stage is healthy.

### 3.3. Missing Series Does Not Mean Counter Equals Zero

A Prometheus counter may be initialized **only when a code path first executes**. If zero errors ever occurred, `errors_total{type="timeout"}` may not exist at all. This instrumentation behavior can happen normally without indicating an outage.

Conversely, when a normally present series suddenly vanishes after a deploy, it may stem from renamed labels/metrics, lost scrapes, or targets dropped from discovery.

To tell them apart, know:

- Which series **must always exist** via pre-initialization (e.g., outcome counters with `result="good|bad"`).
- Which series **appear only on rare events** (e.g., rare error classes).
- Expected targets and cohorts.
- `up` status, heartbeats, and alternate sources.
- Deploy timelines or schema/label changes right before signal loss.

Dashboards using `or vector(0)` or zero-filling can **completely mask** missing series. Zero-filling is appropriate only when semantics strictly prove "absent series means zero events," and must always pair with separate telemetry-health checks.

## 4. "Expected Signal" Contracts Are a Prerequisite

You cannot separate normal idleness from signal loss without knowing what **should be happening**.

### 4.1. Four Contracts to Separate

| Contract | Specific Question | Example |
| --- | --- | --- |
| **Inventory** | Which services, exporters, workers, regions, probes must exist? | Every checkout region must have 4 worker targets |
| **Measurement** | Which signals must emit and refresh at what cadence? | Scrape every 30s, collector heartbeat every 60s |
| **Workload** | When do valid requests or jobs arrive for processing? | Daily 02:00 batch; webhooks may pause for hours |
| **User outcome** | When work exists, by when must good outcomes occur? | 99.9% of eligible jobs confirmed within 5-minute deadline |

A "signal loss" rule works only when it knows **expected entities** and **expected cadences**. A "failing to process jobs" rule also needs **proof that jobs fell due**.

### 4.2. Work Schedules and Legitimate Idle Windows

Systems fall into several patterns:

- **Continuous significant traffic:** public frontends, major APIs; sharp drops below baseline are strong signals.
- **Periodic:** cron, ETL, end-of-day batches; active only in scheduled windows.
- **On-demand and low-traffic:** rare reports, lightly used partner integrations; zero-request gaps may last hours.
- **Event-driven:** consumers react when brokers hold messages; zero new messages can be completely normal.
- **Provider-pushed:** partner webhooks arrive irregularly; zero webhooks do not prove your system broke.

Document schedules with **explicit timezones and calendars**, accounting for holidays, maintenance windows, short months, peak hours, and upstream producer status. Never use "business hours" to waive alerts on critical 24/7 functions if real users still depend on them overnight.

### 4.3. Example Contract for a Webhook Consumer

| Component | Expectation | How Measured |
| --- | --- | --- |
| Worker targets | 2 workers for provider B in production `region-a` | Inventory and service discovery |
| Exporter | Fresh scrape every 30s | `up`, scrape duration, expected target count |
| Process heartbeat | Timestamp updated every 60s | Heartbeat gauge driven by a clearly defined loop |
| Input | No fixed cadence; 0 valid events possible | Source event counter or broker offset; never alert solely on `rate=0` |
| Output | Every received event reaches final state within 3 minutes | Domain outcomes, pending age, DLQ, reconciliation |
| Probe | Non-destructive synthetic transaction every 5 minutes | E2E synthetic verifying output and idempotency |
| Notification | External watchdog verifies alert path on schedule | External receiver and backup on-call channel |

If upstream reports 200 callbacks sent while the consumer records 0, that **expectation–observation gap** differs sharply from upstream sending none.

## 5. Observability Status Needs More Than Green and Red

A practical operational state model includes:

| State | Typical Conditions | Handling |
| --- | --- | --- |
| **HEALTHY_ACTIVE** | Eligible operations present, telemetry trustworthy, outcome SLIs met | Routine monitoring |
| **HEALTHY_IDLE** | No due operations, sources and telemetry healthy, appropriate synthetics pass | Routine monitoring; do not page merely on 0 traffic |
| **DEGRADED** | Evidence of failed user outcomes or severe risk | Triage and declare incident per policy |
| **OBSERVABILITY_DEGRADED** | Missing or stale telemetry; independent checks show no impact yet | Repair monitoring, sustain alternate checks, assess risk |
| **UNKNOWN** | Insufficient evidence to separate idle from broken, or no independent check | Assign owner, verification deadline; escalate if risk is high |
| **NOT_APPLICABLE** | Scheduled calendar defines zero targets or SLI windows to evaluate | Do not force pass/fail arbitrarily; state exclusion condition |

Organizations need not display these exact six labels; what matters is **never coercing `UNKNOWN` and `NOT_APPLICABLE` into `HEALTHY`**.

### 5.1. Decision Flowchart

```mermaid
flowchart TD
    A[No New Requests, Events, or Metrics] --> B{Measurement Fresh and Inventory Complete?}
    B -- No --> C[OBSERVABILITY_DEGRADED / UNKNOWN]
    C --> D[Check Synthetics, RUM, Business Sources, Support]
    D --> E{Significant Impact or Risk?}
    E -- Yes --> F[DEGRADED: Escalate by Impact]
    E -- Unclear --> G[Owner Checks Telemetry, Deadlines, Independent Sources]
    B -- Yes --> H{Valid Work Already Due?}
    H -- No --> I[Check Source Heartbeat, Schedule, Probes]
    I --> J{Valid Idle Evidence?}
    J -- Yes --> K[HEALTHY_IDLE]
    J -- Unclear --> G
    H -- Yes --> L{Business Outcomes Met on Time?}
    L -- Yes --> M[HEALTHY_ACTIVE]
    L -- No --> F
    G --> B
```

This diagram guides triage rather than acting as rigid formal logic. For **wrong financial transactions, data loss, or broken permissions**, follow specialized urgent escalation immediately upon credible signs without waiting for every branch.

## 6. Difference Between "Service Receives No Traffic" and "No Users Exist"

A major blind spot: when connectivity from devices to servers breaks, **servers cannot count requests that never reach them**.

### 6.1. Example

A new mobile app release introduces a DNS config bug. Some users cannot load the login screen, so **zero requests reach the identity API**. Identity API HTTP 5xx drops, CPU drops, and throughput drops. Server-side views look calm and lightly loaded.

Sources that separate the two:

- **RUM / client telemetry**, if the app can still ship error beacons over an alternate path.
- **Synthetics from external networks/regions** executing the full flow from DNS/TLS through final state.
- **CDN, edge, gateway**, app launch counts, and journey-start counts.
- **Support / partners**, reports of users unable to connect.
- **Business outcome counts**, e.g., valid logins or completed orders compared against expected demand.

A synthetic running inside the data center can bypass the exact point breaking for real users. Place vantage points along **real user paths**, not only internal HTTP calls.

### 6.2. Caution with Traffic Baselines

Suppose traffic drops 40% compared to the same hour yesterday. Causes may be:

- Users unable to reach the service.
- Genuine demand drop from weekends, holidays, or product events.
- A marketing campaign ended or a feature was turned off as planned.
- One cohort/provider broke while others stayed normal.
- Instrumentation changed after a deploy.
- Clocks, filters, or ingestion skewed numbers.

**Traffic anomalies** should trigger **cause-and-impact investigation**, not automatic outage declarations. Compare same day-of-week, local hours, cohorts, funnel conversion, probe results, and telemetry health. For critical journeys, sudden drops still merit fast review even when HTTP 5xx is 0.

## 7. Understanding Prometheus: `up`, Absent Series, and Stale Samples

### 7.1. What Does `up` Tell Us?

In Prometheus, `up` is generated by Prometheus per scrape target:

- `up = 1`: target scrape succeeded per scrape rules.
- `up = 0`: target remains known in config/discovery, but scrape failed.
- **No `up` series for an expected target:** target dropped from discovery, selectors/labels changed, or storage/queries lost data.

`up = 1` **does not prove** user APIs, consumers, databases, or business outcomes work. Nor does it prove every needed metric is emitted: an exporter can return HTTP 200 while omitting a key metric.

### 7.2. How `absent_over_time` Works

`absent_over_time(v[10m])` emits a value when **zero samples** match the filter across the entire window. It does not automatically know which targets should exist, and will not catch 1 missing target out of 10 while 9 still report.

```promql
# Target still discovered, but scrape fails:
up{job="checkout-worker"} == 0
```

```promql
# Over 10 minutes, zero up series matched this job/region:
absent_over_time(
  up{job="checkout-worker", region="region-c"}[10m]
)
```

These two alerts solve different failures. If 2 targets remain when 4 are expected, both `up==0` and `absent_over_time` may stay silent because 2 targets respond cleanly. Use an **expected inventory** comparison alongside dedicated monitoring for missing inventory itself.

### 7.3. Actual Targets vs. Expected Targets

If a gauge `expected_scrape_targets{job="checkout-worker",region="region-c"} 4` is emitted from a reliable config/inventory source, compare it against live `up` counts per group.

```promql
# Live targets known in discovery, including up=0.
count by (job, region) (
  up{job="checkout-worker"}
)
```

A standalone `count` query can **return nothing** if an entire region disappears. Preserve the **expected inventory** side so total regional disappearance still triggers:

```promql
(
  expected_scrape_targets{job="checkout-worker"}
  -
  on (job, region)
  (
    count by (job, region) (
      up{job="checkout-worker"}
    )
    or on (job, region)
    (0 * expected_scrape_targets{job="checkout-worker"})
  )
) > 0
```

Here the `or` branch supplies 0 live targets **only for groups present in expected inventory that lack `up` data**. Still, if the **inventory source itself drops out**, this rule goes blind; pair it with an inventory watchdog and backend/query monitoring. Validate label alignment, service discovery, replicas, and rule semantics before production deployment. Never derive expected inventory solely from the disappearing targets themselves—otherwise expected counts shrink alongside live counts and hide the loss.

### 7.4. A Flat Counter Is Not a Missing Metric

Assume `webhook_messages_processed_total` is initialized and scraped continuously:

```promql
# Messages processed over 15 minutes.
sum by (provider, region) (
  increase(webhook_messages_processed_total[15m])
)
```

A result of 0 means only that **the counter recorded no additional messages** in the window; causes include upstream sending nothing, consumers not reading, dropped events, broken instrumentation, or prior backlog already drained. Distinguish these using **source emitted counts**, broker lag, and heartbeats/business outcomes.

Also, `increase` extrapolates counter samples to estimate totals and can yield fractional numbers when windows misalign with scrape intervals. Never treat it as an exact accounting total for financial reconciliation; use domain events/ledgers as the system of record.

### 7.5. Stale Timestamps and Staleness

In PromQL, `timestamp(metric)` returns the timestamp of the selected sample. On continuously refreshed series, `time() - timestamp(metric)` stays small. However, Prometheus **lookback and stale markers** can make old series **disappear from instant queries**; subtraction then returns no series instead of a large age.

```promql
# Illustrative: while a series is still matched by instant selector,
# inspect the age of the selected sample's timestamp.
time() - timestamp(
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker"
  }
)
```

Always combine `absent_over_time`, `up`, inventory checks, and contracted heartbeats rather than trusting a single timestamp query.

### 7.6. Traffic-Independent Heartbeats

Assume a gauge storing the **Unix timestamp when the monitored component completed its heartbeat loop**:

```promql
# Alert when heartbeat was last updated over 5 minutes ago.
(
  time() -
  component_heartbeat_timestamp_seconds{
    component="checkout-consumer"
  }
) > 300
```

If the process dies and the series disappears, subtraction returns nothing; pair with:

```promql
absent_over_time(
  component_heartbeat_timestamp_seconds{
    component="checkout-consumer",region="region-c"
  }[10m]
)
```

Heartbeat alerts must reflect **expected cadence**, **emitting component**, and **clock-skew bounds**. If an exporter sidecar updates the heartbeat even while the consumer hangs, it proves nothing about consumer health; monitor consumer loop progress or synthetics/domain outcomes.

## 8. No SLI Samples Differs from 100% SLI

For a ratio-based SLI:

\[
\text{SLI}=\frac{\text{valid operations meeting criteria}}{\text{total valid operations}}
\]

When the denominator is 0, the expression has **no meaningful success rate** for that window. Never report 100% from `0/0` or substitute zero failures.

### 8.1. An Easily Misread Example

| Window | Good | Bad | Valid Result |
| --- | ---: | ---: | --- |
| 10:00–10:05 | 200 | 0 | 100% SLI across 200 valid operations |
| 10:05–10:10 | 0 | 0 | Zero operations; event-ratio SLI is **undefined for that window** |
| 10:10–10:15 | 0 | 20 | 0% SLI if 20 eligible operations failed |
| 10:15–10:20 | Unmeasured | Unmeasured | **UNKNOWN**, neither 100% nor 0% SLI |

In a 30-day rolling event SLO, 5 minutes with zero operations **adds neither good nor bad events** to the ratio; this differs from availability-minute SLOs where each minute may carry its own contracted state. Reporting and math must strictly follow your SLO definition.

### 8.2. Low-Traffic Cases

An API serving 3 valid requests per day with 1 failure sees a 33.3% error rate—a real number on a small set, yet **not proof of a broad outage**. Consider:

- Value and risk of that operation (e.g., payments, data recovery, permission updates).
- Request count, cohort, timing, and repeatability.
- External synthetics, partner data, or domain reconciliation.
- Appropriate observation windows and deadlines.
- Alerting on **critical individual events** instead of ratios alone.

Never let a "must have 100 requests" rule suppress an irreversible corrupted transaction. Sample floors exist to **reduce statistical noise**, not silence high-risk escalation paths.

## 9. Detecting Silent Producers and Non-Receiving Targets in Event Pipelines

An asynchronous service must compare at least **expected input**, **recorded input**, **processing progress**, and **business output**.

```mermaid
flowchart LR
    A[Provider / Producer] -->|Events| B[Broker]
    B --> C[Consumer]
    C --> D[Domain State / Read Model]
    A --> E[Source Reconciliation]
    B --> F[Broker Offsets / Queue Age]
    C --> G[Heartbeat / Worker Progress]
    D --> H[Completion / Correctness / Freshness]
    E --> I[Cross-Check]
    F --> I
    G --> I
    H --> I
    I --> J[Healthy Idle / Missing Signal / Impact / Unknown]
```

### 9.1. Possible States

| Producer | Broker | Consumer | Business Output | Interpretation to Verify |
| --- | --- | --- | --- | --- |
| No **valid** new events | Empty | Healthy, fresh heartbeat | No due jobs | Likely **legitimately idle** |
| Confirms sending | Missing events | Idle | No output | Dropped on ingest or false producer ack |
| Has due messages | No progress | Backlog/queue age rising | No output | Consumer stuck or lacking assignment |
| Consumed completely | Reports finished | Missing/wrong results | Output fails | Erroneous ack, drop, logic bug, or write error |
| Consumer telemetry gone | Unknown | Unknown | Synthetics/outcomes unchecked | **UNKNOWN** until verified |
| Not sending | User traffic also down | Other telemetry normal | Journey blocked at client | Possible outage upstream of backend boundary |

### 9.2. Essential Metrics to Track

- `producer_events_accepted_total` or business-meaningful upstream proof.
- Broker message count, partition offsets, lag, and pending message age.
- Consumer processed/failed counts, heartbeat, and last-progress timestamp.
- DLQ, retry count, and age of tasks lacking final state.
- **Completion within deadline** SLI per logical operation.
- Gap between **due source events** and **confirmed target outcomes** using aligned cutoffs/cohorts.
- Telemetry health: expected consumer targets, scrapes/collectors/ingestion.

Never take `producer_count(10m) - consumer_count(10m)` as an exact count of lost events when processing spans windows, retries, or late arrivals. Reconcile strictly by **operation ID, partition/offset, cutoff, or aligned watermark**.

## 10. Silent Failures in Batch Schedules: Check Against Deadlines

### 10.1. Overnight Cron Example

A report runs 01:00–01:30 daily. During the afternoon shift, `batch_jobs_completed_total` stays flat normally. Yet if 01:40 passes with **no valid report for that day**, it may be an incident even while CPU and HTTP stay normal.

Track:

- `expected_run_at`: scheduled run per defined timezone/calendar.
- `run_started_at`: when the scheduler started.
- `run_completed_at`: when the job exited.
- `result_published_at`: when the report went live.
- `source_cutoff` and expected/observed record counts.
- `business_deadline`: when users need complete, accurate results.

A job returning `SUCCESS` proves only exit criteria; verifying the report requires **completeness, freshness, and correctness**.

### 10.2. When No Run Is Expected

If a report runs "every business day at 01:00," holidays have no run. Avoid paging simply for non-publication **when the contract specifies no run**. Conversely, never wave away failures assuming "today is a holiday" for 24/7 functions.

Expected schedules should be managed data tested for month-ends, DST/timezone shifts, and calendar edits. Skipped runs require documented reasons and owners, never indefinite silences.

## 11. Synthetics, Heartbeats, and Independent Evidence

### 11.1. Heartbeats Do Not Replace Synthetics

A heartbeat proves a **component or loop** is ticking on cadence. It does not prove:

- The API is reachable from user networks.
- Authentication works for valid accounts.
- Partner callbacks arrive and process properly.
- Queues are free of wrongly acked messages.
- Reports published accurately and freshly.

End-to-end synthetics traverse DNS/TLS, UI, APIs, and final states to validate a full journey. Yet synthetics have limits too: expired test credentials, stale fixtures, unrepresentative vantages, and side-effect risks if poorly designed.

### 11.2. Corroborating Checks and What They Prove

| Cross-Check | When Useful | Watchouts |
| --- | --- | --- |
| Probes outside primary region/cloud | Backend traffic vanishes; DNS/CDN suspected | Shared DNS or credentials can fail together |
| RUM / client errors | New frontend/app version stops reaching servers | Client crashes pre-telemetry, ad blockers, sampling |
| Ledger / domain events | API returns 202 or service metrics drop | Lag, cutoffs, authoritative source reconciliation |
| Support / partners | Real users fail while dashboards stay green | Duplicate tickets, reporting lag, reporter bias |
| Telemetry canary via ingestion | Exporter/backend/query suspected | Passing canary does not guarantee every cohort |
| Out-of-band alerting watchdog | Rules or paging pipeline goes silent | Watchdog can keep ticking while one exporter dies |

**Independence** must be evaluated by failure domains: network, region, provider, credentials, IAM, DNS, cluster, and source data. Two dashboards reading one Prometheus server are not two independent checks.

### 11.3. Dead-Man's Switch for the Alerting Pipeline

If routers/on-call stop receiving periodic heartbeats, an external receiver flags that **primary alerting lost delivery capability**. This catches cases where an internal "Prometheus down" rule stops evaluating precisely when Prometheus dies.

Still, periodic watchdogs keep ticking when only one service exporter dies. Combine:

1. **End-to-end canary** from emitter → collector/ingest → query → rule → router → receiver,
2. **Telemetry completeness checks** by expected inventory/cohort, and
3. **Real user-function checks** via synthetics or business outcomes.

Never rely on one watchdog to declare the whole observability stack healthy.

## 12. Designing Alerts Without Confusing "No Signal" with "Normal"

A practical design separates **three semantically distinct alert layers**:

| Layer | Trigger Examples | Handling Path |
| --- | --- | --- |
| **Service quality** | Checkout overdue, synthetics fail, data correctness wrong | Assess impact; page / Incident Command if severe |
| **Telemetry quality** | Missing expected target, stale heartbeat, collector drops, contract data missing | Restore visibility; use out-of-band checks, open monitoring incident if warranted |
| **Expected event absent** | Batch past deadline, producer confirms send while target shows zero, abnormal traffic drop | Check schedule and business source; escalate if impact exists |

### 12.1. Combined Logic Examples

```text
CASE 1 — Legitimately Idle
  source_events_due = 0
  telemetry_fresh = true
  expected_targets_present = true
  synthetic_or_business_check = pass
  => HEALTHY_IDLE (do not page merely because processed_rate = 0)

CASE 2 — Lost Telemetry
  telemetry_fresh = false OR expected_targets_present = false
  service_impact = not_yet_verified
  => OBSERVABILITY_DEGRADED / UNKNOWN
     run out-of-band checks with owner and verification deadline

CASE 3 — Work Exists Without Output
  source_events_due > 0
  deadline_passed = true
  completed_operations = 0 OR completion_below_objective
  => DEGRADED; assess impact and severity

CASE 4 — Users Cannot Reach API
  server_request_rate = 0
  expected_user_activity = significant
  external_synthetic = fail OR verified_user_reports = present
  => suspect DEGRADED; never treat request_rate=0 as healthy

CASE 5 — Lost Data Plus User Failure Proof
  telemetry_fresh = false
  independent_business_check = fail
  => run service and monitoring incidents in parallel
```

This is illustrative logic, not alert syntax. When a source is missing, the combined state should resolve to **UNKNOWN** rather than substituting `false` for missing data.

### 12.2. Thresholds Must Match Risk

- **Normal zero traffic** need not page, yet **missing telemetry on a critical service** blinds detection for subsequent outages.
- **One severe event**—wrong balance, duplicate charge, broken permissions—can demand immediate escalation despite low traffic.
- **Burn rate** is valid only with reliable SLI numerators/denominators; never compute error rates over zero denominators as real values.
- **Predictive capacity alerts** should fire before SLIs fail, routed distinctly from active user-impact pages.
- **Silences and maintenance windows** require scope, expiry, and owners; never mute real data loss indefinitely.

## 13. Practical Triage in the First 10 Minutes

> 10 minutes is a practice drill frame for ordered response; real timelines follow organizational incident policy. High-loss signs trigger urgent paths immediately.

```mermaid
flowchart TD
    A[No Signal / Flat Chart / Zero Traffic] --> B[Record Last Sample Time and Source Scope]
    B --> C{Expected Targets / Heartbeats Active?}
    C -- No --> D[Observability Loss: Check Collector, Scrape, Ingest, Query]
    C -- Yes --> E{Due Work or Expected User Demand?}
    E -- No --> F[Verify Schedule, Upstream Idle, and Probes]
    F --> G{Sufficient Legitimate Idle Proof?}
    G -- Yes --> H[Healthy Idle; Keep Monitoring]
    G -- No --> I[Unknown; Owner Verifies]
    E -- Yes --> J[Check Final Outcomes, Timeouts, Backlog, SLI]
    J --> K{Outcomes Met?}
    K -- No --> L[Incident per Impact/Risk]
    K -- Yes --> M[Healthy Active / Normal Operation]
    D --> N[Synthetics / RUM / Independent Source Reconciliation]
    N --> O{User Impact Observed?}
    O -- Yes --> L
    O -- Unclear --> I
```

### 13.1. Immediate Checklist

1. **Pinpoint the phenomenon:** which metric stopped incrementing or disappeared, since when, in which region/service?
2. **Check measurement state:** `up`, expected inventory, scrapes, collectors, sample timestamps, heartbeats, queries, permissions.
3. **Check upstream for work:** source events, broker offsets, batch schedules, journey starts, edge/CDN traffic.
4. **Check final outcomes:** on-time completion, correctness, freshness, pending counts, DLQ.
5. **Cross-check independently:** external synthetics, RUM, support/partners, domain reconciliation.
6. **Classify:** legitimately idle, monitoring degraded, service degraded, or unknown; separate certainty from hypotheses.
7. **Operational decision:** severity by impact/risk; assign owner and re-evaluation time.
8. **Safe actions:** restore collectors, roll back changes, halt rollouts, protect transactions from duplicate retries based on assessed cause.
9. **Update timeline:** signal loss time, impact start, verification, mitigation, visibility restored.
10. **Verify dual recovery:** service and telemetry, plus backlogged/residual impact.

Never wait for two red sources before acting on suspected data or payment corruption; one credible independent proof suffices to coordinate.

## 14. Decision Matrix and Incident Classification

| Scenario | Verified User Impact? | Monitoring Trustworthy? | Decision Guidance |
| --- | --- | --- | --- |
| Overnight low-traffic API; exporters & synthetics healthy | No impact; no due work | Yes | Legitimately idle; do not page on zero traffic |
| Critical region exporter missing; synthetics pass | Unverified service impact | Incomplete | Investigate observability incident per policy; keep external checks running |
| Gateway traffic down 90%, external probes fail, matching tickets | Strong or verified impact | Maybe intact at edge, blind in backend | Escalate service incident; inspect DNS/CDN/TLS/clients |
| Source has 100 due events; consumer processed 0 | High risk of late/missing output | Sufficient to reconcile | Triage backlog and impact; open incident on deadline/risk breach |
| Business outcomes wrong while exporter stays healthy | Yes | Telemetry healthy but measuring wrong thing | Correctness incident; fix SLI/instrumentation |
| Zero samples, zero external probes, partner unreachable | Undetermined | No | UNKNOWN; trigger backup verification, escalate by risk |
| Synthetics fail at one location while other paths look fine | Uncertain | Multiple sources available | Inspect fixture/network there; do not declare total outage |

Severity follows organizational policy and weighs **critical functions, users/operations affected, duration, spread risk, irreversible harm, and workarounds**. Never map "0 requests" or "missing metric" to fixed severity, nor treat clean SLIs from incomplete data as proof of safety.

## 15. Coordinating Incident Command Under Lost Observability

If monitoring fails while service degradation is possible, the Incident Commander assigns **two parallel investigation tracks**:

| Role | Responsibilities |
| --- | --- |
| **Initial on-call** | Intake signal, check expected contracts, provisionally classify state, summon right owners |
| **Service owner / investigator** | Gauge user impact via surviving sources, inspect dependencies, logs, traces, business data, mitigate |
| **Observability owner** | Restore exporters/collectors/ingest/queries/rules/notifications; verify inventory, completeness, freshness |
| **Incident Commander** | Align severity, priorities, dependencies, update cadence; stop team from fixing dashboards while ignoring user harm |
| **Support / partner liaison** | Gather reports, deduplicate, confirm upstream events, guide customers |
| **Communications lead** | State clearly what is known, unknown, and next update time; never call service healthy merely because dashboards are not red |

In small organizations, one person can hold multiple roles, yet **ownership of independent verification and monitoring restoration** must remain explicit.

### 15.1. Communicating with Incomplete Data

Never announce "service operating normally" while a region has lost telemetry without verification. Use:

```text
We observed that monitoring metrics for checkout in region-c stopped
updating around 10:10 UTC. We currently lack sufficient data to confirm
service quality across the full affected timeframe.

Operations is checking via external test transactions and business-outcome
reconciliation. We are also restoring telemetry collection and verifying
orders lacking final status.

Next update: [timestamp, timezone].
```

In user-facing notices, mention monitoring only when relevant to publishable facts; prioritize **symptoms, scope, safe workarounds, and update cadence**. Never share tokens, sensitive transaction details, or PII in public channels.

## 16. Case Study A: Silence Is Normal — Low-Traffic Webhook Consumer

### 16.1. Hypothetical Context

A system receives partner webhooks to update order progress. The partner emits events only on order changes, often staying quiet for 30–60 minutes overnight. On-call initially configured "`rate(webhook_processed_total[5m]) == 0` pages."

Hypothetical timeline:

| Time | Observation | Interpretation |
| --- | --- | --- |
| **23:50** | Consumer processed final 8 events, broker empty, statuses accurate | Normal output |
| **00:00** | Zero new webhooks, 5m processing rate hits 0 | Not proof of failure |
| **00:05** | `rate=0` alert fires | Rule ignored input schedule/demand |
| **00:08** | `up=1` for both workers; heartbeat fresh at 30s | Telemetry and components alive |
| **00:10** | Partner confirms no new events; broker has zero backlog | Valid idle proof |
| **00:15** | Synthetic intake→process→read check passes with safe fixture | Verifies live capability |
| **00:20** | On-call classifies `HEALTHY_IDLE`, updates alert condition | No service incident |

### 16.2. Lessons

The `rate=0` metric was **not wrong**; paging on it alone was wrong because input demand was ignored. Instead:

- Alert when **source/broker holds due events while outcomes remain unfinished**.
- Alert when heartbeats, expected targets, or synthetics fail.
- Model expected source idleness on business schedules/conditions; never infer outages automatically.
- If upstream cannot be verified, record `UNKNOWN` and assign a check rather than guessing certainty.
- Track pending message counts and age against deadlines to catch stuck consumers even when processing rate is 0.

A lightweight false-alarm postmortem reviews thresholds, ownership, and missing expected-signal contracts without blaming whoever created the rule when workload schedules were undocumented.

## 17. Case Study B: Missing Telemetry Hides a Real Checkout Incident

### 17.1. Hypothetical Context

A checkout service runs a gateway, API, queue, and payment callback consumer. Post-deploy, `region-c` consumer targets drop out of service discovery while provider B callbacks simultaneously fail deadlines. API HTTP 5xx dashboards remain normal. Numbers below are **hypothetical learning data**.

| Time | Facts | Sound Judgment |
| --- | --- | --- |
| **09:00** | Expected worker targets in `region-c`: 4; source & target metrics fresh | Baseline |
| **09:06** | Discovery/consumer change deployed | Change marker to inspect |
| **09:08** | Only 2 targets appear in discovery, both `up=1`; 2 vanished | `up=0` stays silent; inventory mismatch catches it |
| **09:10** | Cohort completion metric loses adequate samples; dashboard holds stale green | Mark monitoring degraded/unknown |
| **09:12** | API returns 202; provider B synthetic checkout fails 3/4 | Likely real impact; verify |
| **09:16** | Domain reconciliation finds 120/4,000 valid transactions overdue (3%) | Business evidence of impact confirmed |
| **09:19** | Support reports pending orders, some customers charged | Corroborates; block unsafe retries |
| **09:22** | IC opens incident, assigns service owner and observability owner | Two parallel workstreams |
| **09:30** | Discovery and telemetry restored for all 4 targets; canary ingest/query runs | Observability recovering; service not yet confirmed |
| **09:42** | Callbacks reprocessed safely; per-provider SLI climbs, synthetics pass | New failures drop; continue reconciling |
| **10:05** | Pending transactions reconciled; zero unowned residual impact in checked scope | Confirm recovery and communicate |

### 17.2. Reasoning Chain Needed

1. **`up=1` on 2 targets** hides 2 missing targets. Expected inventory exposes the gap.
2. **Under-sampled completion metrics** do not equal 100% success. Dashboards must show `UNKNOWN`/insufficient data.
3. **HTTP 202** measures intake, not order completion; synthetics/domain outcomes prove user impact.
4. **Failing synthetics** require fixture/region verification; independent reconciliation confirms impact.
5. **Telemetry recovery** does not drain pending transactions. IC sustains mitigation and reconciliation.
6. **Failed transaction counts and double-charge risk** drive escalation—not "50% worker targets missing" alone.

### 17.3. Post-Incident Improvements

- Maintain expected-target sources independent of live service discovery; alert on regional target shortages.
- Display no-data/freshness indicators on dashboards instead of freezing last green values.
- Instrument domain SLIs for final checkout outcomes by provider, sample count, and deadline.
- Keep E2E synthetics and reconciliation fallback paths ready when primary metrics fail.
- Validate discovery/collector configs in canaries with auto-halt if observability drops.
- Drill simultaneous **user incident + monitoring incident** with two owners, runbooks, and an IC.

## 18. Verifying Recovery: Separate Three Timestamps

An incident can have:

1. **Telemetry restored:** exporters/collectors/queries/rules/notifications working with fresh trustworthy data.
2. **Service impact ended:** user journeys back to acceptable quality, verified from the user side.
3. **Residual effects cleared:** backlogs, DLQs, stale data, pending transactions, or inconsistent states resolved or assigned per policy.

For example, telemetry recovers at 09:30, checkout SLI recovers at 09:42, and reconciliation finishes at 10:05. Never collapse all three into one "resolved" timestamp, which conflates observability downtime with user impact duration.

### 18.1. Post-Fix Verification Checklist

| Target | Required Evidence |
| --- | --- |
| **Sources/targets** | Target count matches expected inventory; zero missing critical regions/cohorts |
| **Telemetry freshness** | Fresh samples arriving on cadence; heartbeats have clear semantics; zero new blind spots |
| **Ingestion and query** | Collectors/remote write free of abnormal drops/rejects; backends query complete data |
| **Rules and paging** | Rules evaluating, canary reaches receiver, notification delivery to right on-call verified |
| **User journey** | Synthetics from affected vantages pass; cohort SLIs and business outcomes met |
| **Backlogged data** | Queues, pending jobs, callbacks, and bad transactions processed/reconciled |
| **Missing-sample history** | Unmeasured gaps, alternate sources, estimation limits, and SLO reporting rules documented |
| **Communication** | Support/partners updated; users notified of any residual effects |

Never fill missing telemetry minutes with "0 errors" in SLO reports. If results can be reconstructed from domain events, note source, unit, cutoff, and coverage differences. Where indeterminable, record **`UNKNOWN`** intervals per organizational reporting rules.

## 19. Hands-On Exercise: Three Different Silences

### 19.1. Prompt

A platform runs three service groups. All figures are **hypothetical**:

| Group | 30-Minute Signal | Expected Workload | Independent Observation |
| --- | --- | --- | --- |
| **A — Reporting cron** | `reports_completed_total` flat | Runs 02:00 daily; currently 14:00 | Morning report published accurately, reconciled, scheduler heartbeat fresh |
| **B — Payment consumer** | `processed_rate=0`, `up=1`, broker holds 250 overdue messages | Every callback must process within 3 minutes | Synthetic checkout fails, users have pending orders |
| **C — Public API** | RPS query returns zero series for `region-c`; `region-c` `up` also absent | 3 expected targets in `region-c` | `region-c` synthetic fails, other regions pass; collector config changed recently |

**Tasks:**

1. Classify A, B, and C as legitimately idle, service degradation, monitoring degradation, or UNKNOWN; state what still needs checking.
2. Why is `up=1` for B insufficient to conclude the consumer works properly?
3. Why should `up=0` not be used alone for C?
4. Design two actionable alerts for B and C—one comparing expected vs. actual workload, one monitoring inventory/telemetry.
5. Propose two independent checks, severity escalation paths, and Incident Commander duties.
6. Write recovery criteria for B and C covering both telemetry and user outcomes.
7. Pick three postmortem action items and one drill scenario.

### 19.2. Suggested Answers

**Group A:** *HEALTHY_IDLE* with strong evidence: no run currently due, scheduler and telemetry healthy, morning report complete and accurate. Do not page solely because the counter is flat.

**Group B:** *DEGRADED*. Broker holds 250 overdue messages and synthetic checkout fails; users are impacted. `up=1` proves only that the exporter scrape succeeded, not that the consumer processes messages. Triage assignments, worker progress, DLQ, logs/traces, retries/idempotency, and domain outcomes. Severity weighs payment criticality, pending orders, double-charge risk, and scale; escalate per policy.

**Group C:** *OBSERVABILITY_DEGRADED* plus signs of regional *DEGRADED* service in `region-c`. When targets vanish from discovery, `up=0` never fires; expected inventory and absent/no-data checks expose the blind spot. Failing outside-in synthetics indicate user impact; cross-check network/CDN/RUM/support. Both the regional service incident and telemetry outage may require parallel handling.

**Alert B:**

```text
source_messages_due > 0
AND oldest_pending_age > deadline
AND completed_operations_below_expected
=> Alert on user impact; include provider/region, message count, runbook.
```

**Alert C:**

```text
expected_target_count{region="region-c"} = 3
AND discovered_target_count{region="region-c"} < 3
=> Alert on partial loss of measurement source.
If all expected series vanish: require independent inventory/watchdog.
```

**Verification:** external E2E synthetics from outside the region and domain reconciliation; RUM/client reports, partner callback logs, or independent CDN metrics help if they share no failure points. Process-health queries alone never substitute for final outcomes.

**Incident Command:** IC assigns owners for B/C service recovery, C telemetry repair, impact tracking, support liaison, and update cadences. Never declare success just because collectors recovered while stuck transactions remain unprocessed.

**Recovery:** B requires idempotent draining of overdue messages, verified final transaction states, passing synthetics, and zero unowned pending callbacks. C requires full targets/heartbeats, collector ingest/query, passing regional synthetics, and working external paths; record recovery timestamps and missing-data windows separately.

**Action items:** add expected-target inventories, async-outcome SLI contracts, regional synthetics, and telemetry pipeline tests; drill "consumer hung while `up=1`" and "regional targets dropped from discovery."

## 20. Short Runbook: Flat Charts, Zero Events, or Missing Samples

```text
TRIGGER
- Counter flat / traffic drops to 0 / SLI lacks samples
- Expected target, exporter, heartbeat, or metric disappears
- Dashboard green while synthetics/support/partners report errors
- Batch misses deadline without output

NORMALIZE
1. Record metric, labels, cohort, window, last sample timestamp.
2. Separate valid 0, absent series, stale heartbeat, 0 denominator.
3. Identify inventory, scrape cadence, workload schedule, deadlines.
4. Check recent deploys, label/metric renames, rules/silences.

CORROBORATE
5. Targets in discovery? up=1, up=0, or up absent?
6. Collectors/ingestion/queries/rules running with fresh samples?
7. Upstream has due events/customers/jobs?
8. Broker offsets, queue age, domain outcomes, DLQs?
9. What do external synthetics, RUM, support/partners show?

DECIDE
10. Healthy idle if backed by schedule/source/telemetry and outcomes.
11. Monitoring degraded/unknown when observability is lacking.
12. Service degraded when user impact or significant risk exists.
13. Assign owner, policy-based severity, Incident Command as needed.

MITIGATE
14. Restore collection/discovery/rules/pagers and interim checks.
15. Mitigate service bugs independently: rollback, failover, controlled
    queue draining without blindly retrying payments.
16. Update symptoms, confirmed scope, and next check time.

RECOVER & IMPROVE
17. Verify inventory, heartbeats, freshness, notification canary.
18. Verify user journeys, correctness, and backlogs.
19. Log visibility restored / service recovered / residual cleared separately.
20. Blameless postmortem; update runbook; drill no-traffic vs no-data.
```

## 21. Organizational Adoption Checklist

- [ ] Critical SLIs define `good`/`bad`, units, denominators, and zero-operation handling.
- [ ] Expected inventories cover targets, collectors, regions, synthetics, and data sources.
- [ ] Heartbeat contracts specify cadences and which component actually updates them.
- [ ] Alerts distinguish **unincremented counters** from **unscraped samples**.
- [ ] Checks cover both `up=0` and **targets vanishing from discovery**.
- [ ] Dashboards never show green on empty queries or stale timestamps; `UNKNOWN` displays clearly.
- [ ] Batches/crons alert on business deadlines rather than paging during valid idleness.
- [ ] Consumers reconcile due source events against final outcomes, not just queue depth/rates.
- [ ] Synthetics/RUM catch failures occurring before requests reach backends.
- [ ] Out-of-band verification and alert-path watchdogs exist with mapped shared failure domains.
- [ ] Specialized escalation covers data loss, duplicate charges, wrong permissions, and irreversible harm.
- [ ] Alerts include sample counts, cohorts, timestamps, owners, dashboards, and runbooks.
- [ ] Runbooks include branches for **legitimate idle**, **monitoring degraded**, **service degraded**, and **unknown**.
- [ ] Incident Command assigns separate owners for user impact and observability restoration when both fail.
- [ ] Recovery criteria separate fresh telemetry, passing user journeys, and cleared residual effects.
- [ ] Postmortems and drills test both "no upstream work" and "upstream work with silent target telemetry."

## 22. Key Takeaways

**Signal loss, zero activity, and normal service operation are three distinct claims.** `0` is a valid reading only when measurements are trustworthy; a flat counter does not mean a dead exporter; an absent series does not mean 0 errors; and zero server requests do not prove users can reach the system. To conclude accurately, know **expected entities and activity**, verify telemetry **presence/freshness/completeness**, test user journeys with fitting sources, and reconcile business outcomes. Whenever evidence is insufficient, record **`UNKNOWN`** with an owner and verification deadline instead of defaulting to green. This forms the foundation for trustworthy detection, accurate impact classification, timely Incident Command, honest communication, and closing incidents only once the service, monitoring stack, and residual effects are all resolved.
