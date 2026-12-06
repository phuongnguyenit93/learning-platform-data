# Assess Limits of Telemetry, Sampling, and Missing Data

## Learning Objectives

After this lesson, learners will be able to:

- Explain that telemetry reflects **events successfully measured, transmitted, and stored**, not the totality of system activity; distinguish **zero errors**, **unobserved errors**, **no data**, and **delayed data**.
- Evaluate quality dimensions of metrics, logs, traces, and business events: **coverage, completeness, freshness, correctness, comparability, representativeness, and identifier/timestamp reliability**.
- Recognize distortions from **head/tail sampling, log sampling, missing spans, dropped records, counter resets, scrape gaps, metric staleness, missing labels, cardinality limits, and instrumentation changes**.
- Use independent evidence, logical bounds, and falsifiable hypotheses to judge user impact when telemetry is incomplete, avoiding false precision in error rates.
- Coordinate Incident Command under degraded observability: protect users, prioritize safe checks, communicate certainty accurately, and verify recovery of both **the service** and **observability**.
- Propose improvements in missing-data alerting, sampling tests, telemetry recovery runbooks, blameless postmortems, and "observability-blind" response drills.

## 1. When Dashboards Are Green Yet Users Still Fail

Imagine an order-intake service still returning HTTP `202 Accepted`, gateway 5xx charts near zero, and tracing showing zero error spans. Yet many users receive no order confirmations past SLA. Part of worker logs were dropped by the collector because telemetry export queues filled up, and trace sampling skipped most requests.

In that situation, these four statements are **not equivalent**:

- "No errors were found in the queried log source."
- "No logs arrived from this worker cohort for 10 minutes."
- "The system had zero errors for 10 minutes."
- "Users completed their journeys successfully."

Only the first describes the query result directly; the second calls for checking the pipeline; the last two **cannot be inferred** without business-outcome data.

Within **DEVOPS_INCIDENT_MANAGEMENT**, system diagnostics serves detection, impact classification, Incident Command, investigation, mitigation, and recovery verification. Poor-quality telemetry can simultaneously be:

1. **A detection barrier:** alerts stay silent even as user SLIs drop.
2. **A diagnostic trap:** dropped logs get mistaken for idle workers.
3. **An incident prolonger:** responders spend extra time reconstructing request paths.
4. **A secondary observability outage:** collectors or storage saturate right when the main service degrades.

> **Principle:** "Not seen" does not mean "did not happen." Before using a negative signal as counter-evidence, prove **the source was running, covered the right cohort, and could actually record the target phenomenon**.

## 2. What Does Telemetry Measure and Where Can It Be Lost?

### 2.1. Three Technical Signals and Business Outcome Data

| Source | Strengths | Limits to Understand |
| --- | --- | --- |
| **Metrics** | Overall trends, rates/counts/saturation, low-latency alerts when healthy | Aggregated over time/labels; loses per-request detail; missing series does not automatically equal 0 |
| **Structured logs** | Detailed events, error classes, config/versions, step outcomes | May not emit on failure paths, or be sampled, dropped, delayed, or lack correlation IDs |
| **Distributed traces** | Connects spans across services, reveals critical path, retries, wait times | Subject to sampling, lost propagation, partial spans, unsaved spans, new traces across queues/callbacks |
| **Business events / state** | Measures whether checkout/order/payment truly finished | Subject to eventual consistency, ingestion/reconciliation lag; reading production data needs bounds and permissions |
| **Synthetic / external checks** | Independent outside-in view detecting user-boundary failures | Covers only tested journeys/regions/credentials; does not represent all real users |
| **Support / customer reports** | Surfaces symptoms missed by instrumentation | Lagged and skewed toward vocal cohorts; not a representative statistical sample |

No single source is **absolute truth for every question**. HTTP 202 may accurately reflect intake while business failures occur downstream. A business ledger may reflect final states better, yet still requires checking freshness and source reliability.

### 2.2. Path of an Observation

```mermaid
flowchart LR
    A[Request / job / business event] --> B[Instrumentation SDK]
    B --> C[Agent / sidecar / exporter]
    C --> D[Collector / queue / processor]
    D --> E[Metrics logs traces backend]
    E --> F[Query / dashboard / alert]
    A --> G[Business state / audit]
    G --> H[Controlled reconciliation]
    F --> I[Investigation and decisions]
    H --> I
```

An error can **occur yet never become a queryable data point** because:

- The code path lacks instrumentation, or callbacks fail before logger initialization.
- Agents get killed, buffers never flush, or CPU/memory starves.
- Exporters time out, export queues fill up, collectors drop or sample records.
- Processors filter events by route/level/attribute, or schema mismatches drop fields.
- Backends lag on ingest, hit quotas, break indexes, or expire retention.
- Queries filter the wrong service/region/version/tenant/timezone, miss labels, or read immature windows.
- Alert rules require at least one series; **absent series** evaluate to "no data" rather than firing on error conditions.

Dashboards can show every data point **that arrived** is healthy while the worst failures never arrived. Always inspect **the health of the observation channel**, not just its contents.

### 2.3. Common Terminology

| Term | Practical Meaning | Example |
| --- | --- | --- |
| **Instrumentation coverage** | How many execution paths emit expected signals? | Workers trace happy paths yet omit logs on decode failures |
| **Sampling fraction** | Rate/policy selecting a subset of events to store | Head-based trace sampling at 5% |
| **Export / ingest lag** | Gap between event time and query availability | Logs appear 3 minutes late |
| **Dropped / refused records** | Records rejected or discarded before backend storage | Collector exporter queue hits limit |
| **Partial trace** | Trace missing spans or edges due to instrumentation/drops | Gateway span present, consumer span missing |
| **Missing series** | No metric time series exists for that label/window | No `status=500` series until an error occurs |
| **Staleness** | Latest sample is old; series no longer reflects live state | Collector stops scraping while dashboard shows last point |
| **Selection bias** | Recorded events have outcome-dependent retention probability | Error logs dropped more heavily during bursts |
| **Correlation / joinability** | Whether join keys/timestamps suffice to link sources | Consumer lacks event ID, unable to prove message receipt |

## 3. Signal Quality Assessment Matrix

### 3.1. Six Quality Dimensions to Check

| Dimension | Verification Question | Degradation Signs | Appropriate Action |
| --- | --- | --- | --- |
| **Coverage** | Which routes, regions, versions, and error paths are covered? | Cohort vanishes after canary rollout | Check labels, instrumentation, error paths |
| **Completeness** | Do recorded events match expected sources; are records dropped? | Gateway sees 10,000 requests while logs show 2,000 unexplained | Check sampling, drops, pipeline, source counters |
| **Freshness** | How old is the latest point; is there ingest lag? | Logs arrive 6 minutes late mid-incident | Compare event vs. ingest time, heartbeats, exporter queues |
| **Correctness / semantics** | Are units, types, numerator/denominator, and business meaning right? | `completed` metric counts retry attempts too | Verify definitions and reconcile against business state |
| **Representativeness** | Do samples represent errors, cohorts, and workload mix? | Successful traces kept more often than timeouts | Inspect sampling strategy and per-group rates |
| **Comparability / joinability** | Comparable to baseline; are keys and timestamps reliable? | Version label renamed, clock skew, correlation ID lost in queue | Normalize windows, cohorts, and context propagation |

Also consider **availability, integrity, and access control**: data that exists yet cannot be queried by responders cannot aid triage. However, access limits are no excuse for granting blanket privileges; use organization-approved safe query workflows.

### 3.2. Declaring "Confidence Level" per Statement

Quick status table during an incident:

| Claim | Source | Source Quality | What Can Be Concluded |
| --- | --- | --- | --- |
| Gateway still receives steady requests | Ingress counters + access logs with stable coverage | Relatively high | Intake phase has not halted completely |
| "Workers have no errors" | Log query while collector is dropping records | **Low** | Insufficient evidence to declare workers healthy |
| Trace omits payment step | Head sampling + missing propagation across webhook | Low specifically for webhook flow | Cannot claim payment did not execute |
| Order confirmations dropped | Business ledger with timestamps/cohorts, matured data | High once semantics verified | Real business impact requiring mitigation |
| DLQ growing | Native broker counters/queue depth | High when exporter healthy and semantics clear | Events failing normal processing; not all causes known |

Record **statement certainty**, not just "green/red" dashboard checks. One signal can be highly trustworthy for "did requests reach the gateway?" yet useless for "did users pay successfully?".

## 4. Sampling: When Samples Do Not Represent the Population

### 4.1. Head Sampling, Tail Sampling, and Log Sampling

**Head-based sampling** decides at path entry whether to trace, before knowing if the request succeeds or fails. With low sampling probabilities, rare errors can disappear entirely from stored traces even when failures occur. Consistent propagation also depends on cross-service context passing.

**Tail-based sampling** decides after collecting more spans and outcomes, allowing bias toward slow or errored traces. It helps error debugging, yet collectors need buffers, memory, and decision windows. Under overload or partial traces, critical records can still drop. A high ratio of error traces in a tail-sampled set **does not represent** the system-wide error rate.

**Log sampling** can filter by probability, severity, logger, tenant, version, route, or quota. If `INFO` logs keep 1/100 while `ERROR` logs keep 100% when healthy, the share of `ERROR` in logs **is not** the request failure rate. Conversely, during incidents `ERROR` logs may drop first when pipelines saturate, skewing samples the opposite way.

### 4.2. Example: Seeing Zero Errors in 100 Traces

Assume true failure rate is **1%** and 100 traces are sampled **independently at random**, with no outcome-biased dropping. The probability of **observing zero error traces** is:

```text
P(0 error traces | p = 1%, n = 100)
  = (1 - 0.01)^100
  ≈ 0.366 = 36.6%
```

Even with a real 1% error rate, "0/100 sampled traces failed" happens routinely. Therefore:

- "No errors in the sample" **does not prove** error rate is zero.
- The calculation above **holds only under independent, representative sampling**; with conditional sampling, tail policies, correlated retries, or overload-induced drops, simple formulas no longer apply directly.
- Units also matter: **100 traces** need not equal 100 users or 100 logical operations.

During response, focus on **coverage and observed failure paths**, avoiding statistical pronouncements from small span counts.

### 4.3. Metric Scraping Differs from Trace Sampling

Metrics like counters and histograms update locally across every event and are **scraped periodically**. Never misread `scrape_interval=30s` as "measuring only 1 in 30 requests." If instrumentation increments a counter on every request, one scrape reflects the cumulative total of thousands of requests since the prior scrape.

Still, scraping has limits:

- Short spikes can be **smoothed out** by `rate()[5m]`, which is distinct from skipping requests.
- When targets fail scrapes or exporters crash, updates never reach the backend.
- Counters reset on process restarts; **never subtract two raw counter values** as transaction volume.
- Histograms use finite buckets and yield **approximate** percentiles, not exact duration lists.
- Some systems emit **client-side sampled metrics**; check actual policies before assuming full coverage.

### 4.4. Missing at Random or Missing Precisely When Systems Fail?

Three conceptual patterns of missingness:

| Type | Simple Explanation | Observability Example | Consequence |
| --- | --- | --- | --- |
| **MCAR** – missing unrelated to data | Missing probability independent of outcomes or covariates | Independent random drop loses records uniformly | Valid statistical adjustment possible if assumption truly holds |
| **MAR** – missing depends on observed variables | Missingness varies by known attributes | Region B has lower sampling quota than A; region is recorded | Can adjust per region if probabilities and sources are known |
| **MNAR** – missing depends on the outcome itself | Error records drop more because error bursts flood collectors | Timed-out traces exported least often | Rates from surviving records are **biased and cannot be fixed by simple division** |

These are conceptual categories, not labels auto-detected by dashboards. When records disappear right during severe errors, treat **representativeness as unproven** rather than extrapolating from survivors.

### 4.5. When Can You Estimate Totals from Samples?

If each logical operation is selected with a **known**, well-behaved probability and not dropped outcome-dependently afterward, weighted estimates or confidence intervals can work. For example, if requests are uniformly sampled at 10%, **in expectation** multiplying sample counts by 10 estimates the total—but:

- Know **at which unit** sampling operates (request/trace/operation/event).
- Configured sample fraction **need not equal actual ingested fraction**.
- If sampling differs by cohort/error type, apply **per-group weights**, not one global multiplier.
- If collectors drop extra records unevenly, representativeness breaks and "divide by 10%" fails badly.
- Estimates still carry uncertainty; never use them to reconcile payments or individual order states.

During incidents, semantically verified business counts better quantify impact; traces primarily illuminate **mechanisms**.

## 5. Missing Data: Zero, Absent, Stale, Delayed, and Dropped

### 5.1. Four Questions to Explain a Gap

If an error chart drops to 0 after T0, ask:

1. **Is zero genuinely measured?** Are counters, request volumes, timestamps, and sources intact?
2. **Did the series vanish?** Error-code or version labels often appear only when events emit.
3. **Is data delayed?** Backends ingest minutes later, so recent event times are absent.
4. **Was data dropped?** Collector/exporter/processor/backend hit caps or altered filters during errors.

**Never auto-convert all no-data to 0** in error-rate formulas. If a 5xx series is absent while the denominator exists, either zero 5xx occurred **or** the pipeline broke for that label; check coverage. If both numerator and denominator vanish, division is meaningless.

### 5.2. Display Latency Skews Timelines

Standardize timezones and distinguish:

- **Event time:** when the event actually occurred in app/broker.
- **Observed/export time:** when exporter/collector received it.
- **Ingest/index time:** when backend made it queryable.
- **Alert evaluation time:** when alert rules evaluated and fired.

An error log with event time **14:02** ingested at **14:08** does not prove errors started at 14:08. When building T0 timelines, document which timestamp is used, clock accuracy, and ingest lag; avoid claiming "A preceded B" when clock skew exceeds their separation.

Use **heartbeats or periodic health probes** to measure freshness. A low-traffic service producing zero logs for 10 minutes might be fine; missing expected per-minute heartbeats warrants investigation.

### 5.3. Failure Paths That May Emit Zero Logs

A request can die:

- Before entering the gateway (DNS/TLS/connect failures).
- At the gateway before forwarding context downstream.
- Inside a crashed/OOM'd process before flushing logs/traces.
- After an async worker consumes a message but crashes pre-ack.
- At external providers that strip trace context.
- After committing a transaction while losing the response.

Therefore, **no logs in a service** never proves it received no requests; **logging "accepted"** never proves business completion. Require at least one independent verification source for high-consequence decisions.

## 6. Practical Queries and Checks When Observability Is Unreliable

PromQL queries below are **illustrative only** and assume matching metrics/labels. In production, confirm exporters, counter/gauge types, metric names, reset semantics, and alert rules. Never execute against live systems without proper authority/scope.

### 6.1. Count Total Requests, Not Only Error Rates

```promql
# Total ingress requests/sec by region
sum by (region) (
  rate(http_server_requests_total{
    service="orders-api", route="/orders"
  }[5m])
)
```

Read alongside error counters for the same region, version, and **denominator**. A 0% error rate across 0 requests differs from 0% across 100,000 requests. If failures happen upstream of the gateway, ingress counters drop: add client, synthetic, or edge telemetry.

### 6.2. Detect Missing Series

```promql
# Returns 1 if NO samples exist for this metric in the hypothetical window
absent_over_time(
  http_server_requests_total{
    service="orders-api", region="region-A"
  }[10m]
)
```

`absent_over_time` signals when **no series matches the filter and window**; it does not diagnose why. Wrong label filters also fire it; if a service genuinely has zero traffic and lazy-initialized counters, check instrumentation conventions. Pair with heartbeats, target-health checks, and expected-target inventories.

```promql
# 0 means target was scraped but failed to respond successfully
up{job="orders-api"} == 0
```

`up == 0` **differs** from `up` being completely absent. When service discovery misses targets or labels change, the expression may return nothing—monitor target presence too.

### 6.3. Inspect Exporter Drops and Ingest Lag

Assuming custom collector metrics exist:

```promql
# Rate of dropped/refused records by signal and region
sum by (signal, region) (
  rate(telemetry_records_dropped_total[5m])
)
```

```promql
# Seconds since last successful export (gauge holding Unix timestamp)
time() - max by (region, signal) (
  telemetry_last_successful_export_timestamp_seconds
)
```

These are **illustrative metric names**, not guaranteed defaults in every collector. Drop counters emitted by the failing collector can themselves vanish if the collector crashes, so **absent drop series do not prove zero drops**. Verify at collectors, backend ingress, queues/buffers, and independent synthetic heartbeats.

### 6.4. Business SLIs and Semantic Correctness

```promql
# Example counter of orders completed on time by cohort
sum by (region) (
  increase(order_operations_completed_total{
    result="on_time"
  }[10m])
)
```

Do not immediately divide this as a success rate if initiated vs. completed operations span different windows or retries emit duplicate events. For async workflows, measure **start-time cohorts** matured enough to evaluate final audited state. This query works only if `completed_total` fires once per logical operation with verified semantics.

### 6.5. Histograms, Quantiles, and Sample Counts

```promql
# Worker processing time p95 (classic histogram, seconds)
histogram_quantile(
  0.95,
  sum by (le, region) (
    rate(order_worker_duration_seconds_bucket[5m])
  )
)
```

Check request/job counts, bucket boundaries, and coverage; p95 across 10 samples swings wildly. Histogram quantiles approximate durations from buckets; never average separate p95s to compute a "system-wide p95." If instrumentation covers only the handler, it **omits queue wait**, requiring an end-to-end business latency metric.

## 7. Computing Logical Bounds When Outcomes Are Partially Unknown

A practical technique under incomplete telemetry is **reporting logical bounds instead of false point precision**.

Suppose within a cohort of **4,000 matured orders**:

- **3,400** verified completed on time;
- **400** verified failed/late;
- **200** indeterminate due to missing data/audit records.

Assuming the three buckets are **mutually exclusive** and sum to 4,000, true on-time completion lies within:

```text
Minimum rate = 3,400 / 4,000 = 85.0%
Maximum rate = (3,400 + 200) / 4,000 = 90.0%

Thus: success in [85%, 90%]
```

This interval is **not a statistical confidence interval**. It is a **logical bound** over unknown outcomes: pessimistic assumes all unknowns failed; optimistic assumes all unknowns succeeded. If the SLO target is 99%, even the 90% upper bound misses target—providing **solid grounds to treat impact as severe despite 200 missing records**.

Caveats:

- Total eligible operations must be independently verified without **counting retries as new operations**.
- An "unknown" might simply be lagged audit data rather than a user failure; do not coerce unknowns to pass or fail unless SLI policy specifies.
- If the denominator itself is incomplete, assess **denominator uncertainty** first; simple bounds no longer hold.
- For financial transactions, individual unknown operations may demand separate reconciliation even when aggregate bounds suffice for severity decisions.

This is far more honest than claiming "87.5% success" without knowing how the 200 missing cases behaved.

## 8. Diagnostic Workflow When Telemetry Is Missing or Skewed

### Step 1. Define the Question and User Impact

Start from the business journey, affected cohort, relevant SLI, estimated T0, and policy severity. Do not wait for complete traces before protecting users. Example question: "Checkouts were accepted yet order confirmations are delayed; are workers failing to process or are only worker traces missing?"

### Step 2. Map Signal Sources and Data Pipelines

Document where each signal originates, which agent/collector/backend it crosses, retention, and sampling policies. Highlight signals **sharing a single collector**: metrics, logs, and traces look like three signals, yet if all traverse one broken pipeline, they are **not three independent sources**.

### Step 3. Check Measurement Pipeline Health

Inspect ingest lag, heartbeats, exporter drops, agent/collector restarts, quotas, index lag, scrape health, target discovery, sampling configs, and cardinality limits. Compare **source** counts against **backend** counts when trustworthy counters exist.

Keep three hypotheses distinct: the service stopped working, instrumentation stopped emitting, or the pipeline dropped/failed to store telemetry. Never conclude from an empty dashboard alone.

### Step 4. Find Meaningful Independent Controls

Prefer business state/audits, native broker metrics, API ingress, synthetic probes, or external signals **with authorized access and bounded load**. Match region, route, version, timeframe, and logical operation; verify semantic differences.

Different signal formats are not automatically independent: broker exporters and app metrics may share a collector; business dashboards may compute from the same failing event stream.

### Step 5. Document Uncertainty Ranges and Falsifiable Hypotheses

Separate facts into **verified**, **estimated**, and **unknown**. Where partial numerators/denominators exist, compute logical bounds per Section 7. State competing predictions:

> **H1 – Workers are genuinely failing jobs:** if true, business completion drops, pending/queue age grows, broker shows delivery errors or falling consumer throughput.
>
> **H2 – Only observability is broken:** if true, log/trace coverage drops while business completion, queue age, and state transitions from independent sources stay normal.

Both hypotheses **can hold together**: overloaded workers generate error floods that simultaneously cause pipeline drops. Restoring telemetry in that case must never be mistaken for restoring the business service.

### Step 6. Pick Safe Checks and Owned Mitigations

Favor existing dashboards, narrow indexed queries, and config diffs. Production DB queries must be bounded without full scans; never enable global debug logging or 100% tracing mid-overload without evaluating cost.

The IC may authorize rolling back/isolating a faulty release per runbook **in parallel** with fixing collectors, recording timestamps and guardrails. Restoring telemetry never replaces ensuring transaction correctness.

### Step 7. Verify Recovery Along Two Axes

**Axis 1 – Service:** completion SLI, business errors, overdue pending items, consumer lag, DLQ, final states, and affected user cohorts.

**Axis 2 – Observability:** target scrapes/heartbeats, collector ingest/export, drops/refusals, index lag, coverage by region/version, trace propagation, and sample representativeness.

If either axis remains degraded, report accurately: "service recovering, observation data incomplete" or "telemetry restored while business impact persists." Close incidents only per organizational criteria with plans for remaining unknown states.

```mermaid
flowchart TD
    A[User SLI or reports show anomaly] --> B[Define impact, T0, and cohort]
    B --> C[Check freshness, coverage, and telemetry sources]
    C --> D{Sources reliable enough for question?}
    D -- Yes --> E[Compare metrics, logs, traces, business state]
    D -- No --> F[Flag blind spot, find independent source]
    F --> G[Estimate impact bounds and hypotheses]
    E --> G
    G --> H[IC chooses safe checks and mitigations]
    H --> I[Verify business recovery AND observability health]
    I --> J{Both axes and stuck states meet criteria?}
    J -- No --> C
    J -- Yes --> K[Blameless postmortem and runbook improvements]
```

## 9. Hypothetical Case Study: Order Processing Fails While Collectors Drop Data

> **All timestamps, metrics, and figures below are hypothetical for diagnostic practice.** They do not represent a real system or default SEV/SLO thresholds.

### 9.1. Architecture and Situation

An asynchronous order system:

```mermaid
flowchart LR
    U[User] --> G[API gateway]
    G --> A[orders-api returns 202]
    A --> Q[[orders-events]]
    Q --> W[fulfillment-worker]
    W --> D[(order state database)]
    G -. logs/metrics .-> C[Telemetry collector]
    A -. traces/logs .-> C
    W -. traces/logs .-> C
    C --> O[(Observability backend)]
    D --> R[Controlled business reconciliation]
```

**HTTP 202** reflects intake; **on-time confirmed orders** reflects user outcomes. Worker `v4.0` rolled out in region A at **14:00**. Around **14:01**, some transactions slowed as workers waited longer on database locks. Spiking error logs filled collector buffers starting around **14:05**; traces/logs dropped partially while the gateway dashboard stayed green.

### 9.2. Timeline and Evidence Quality

| Hypothetical Time | Event / Observation | Reliability Note |
| --- | --- | --- |
| 13:40–13:50 | Business completion near 99% baseline; healthy telemetry | Matured, comparable data |
| 14:00 | Worker v4.0 rolls out in region A | Change event; not assumed cause |
| 14:01–14:03 | Completion SLI drops and queue age climbs | T0 estimated via business/broker sources |
| 14:05 | Collector exporter queue fills; dropped traces/logs climb | Blind spot overlaps incident |
| 14:08 | Support reports pending orders; gateway 202 remains normal | Aggregate API alerts missed impact |
| 14:10 | IC opens coordination, assigns service and observability tracks | Protect users without waiting for telemetry fixes |
| 14:14 | Ledger reconciliation and broker confirm pending orders | Evidence independent of log collector |
| 14:18 | DB lock waits and v4.0 processing times elevated in reliable samples | Supports worker/transaction hypothesis |
| 14:21 | Worker rolled back per runbook after data-compatibility check | Mitigation, not final root cause |
| 14:24 | Successful throughput rises, queue age begins dropping | Recovering; backlog remains |
| 14:35–14:45 | Post-rollback cohort completion nears baseline | Allow enough observation time for outcomes |
| 14:50 | Collector normalizes and stuck records checked/reconciled | Both axes hypothetically recovered |

Absent error traces in the backend **do not prove workers never received jobs**. Broker deliveries, DB states, and reconciliation records show work arrived and stalled. Conversely, collector drops **do not explain** why users missed confirmations on time.

### 9.3. Impact Reconciliation Table Using Logical Bounds

Each row tracks **4,000 logical orders started in a 10-minute window**, matured long enough to evaluate completion criteria. Outcome buckets are mutually exclusive, with denominators verified from controlled intake records.

| Start Cohort | Verified On-Time | Verified Late/Failed | Unknown | On-Time Completion Range |
| --- | ---: | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 3,970 | 20 | 10 | **99.25%–99.50%** |
| Incident 14:04–14:14 | 3,400 | 400 | 200 | **85.00%–90.00%** |
| Post-mitigation 14:35–14:45 | 3,960 | 30 | 10 | **99.00%–99.25%** |

Each range spans `confirmed/4000` to `(confirmed+unknown)/4000`. Because **the incident upper bound is only 90%**, impact is unambiguous even without resolving the 200 unknowns. Post-mitigation reaches at least 99%, yet the 10 indeterminate operations, queue age, download/notification journeys if part of SLI, and stability still require checking before declaring full recovery.

**Do not confuse these bounds with confidence intervals.** They assume all 4,000 initiated operations were accurately captured. If intake records dropped too, verify denominators first.

### 9.4. Why Can Dashboards Mislead?

Suppose during the incident:

- Gateway reports over **99% HTTP 202**, because order intake still succeeds.
- Traces use **5% head sampling** at ingress, missing downstream async outcomes.
- Collectors drop **more records during error bursts**; actual drop rates vary by source and time.
- Worker v4.0 logs nearly vanish during peak failure minutes.

Seeing "zero error traces in backend" could stem from **unsampled requests**, **lost queue propagation**, or **collector drops**. Never multiply 5% by an unverified "collector retention rate" to assert an exact 2% error figure when drops depend on outcomes.

Stronger evidence here comes from bounded queries on the business ledger, reliable broker delivery/age counters, and effective change timestamps. They confirm the impact is real, not a dashboard illusion.

### 9.5. Test Hypotheses Instead of Overclaiming Early

| Hypothesis | Predicted If True | Weakening Evidence |
| --- | --- | --- |
| **H1 – Observability-only failure** | Business completion/queue age stay healthy; only logs/traces missing | Ledger shows incomplete orders; queue age climbs |
| **H2 – Worker v4.0 extends transactions/lock waits** | Processing time/lock waits rise in v4.0, less in old workers; rollback lifts throughput | Same behavior predated rollout or unchanged post-rollback |
| **H3 – Broker lost all messages** | Zero deliveries/acks or consumer activity for related events | Broker records deliveries; workers process slowly rather than dropping all events |
| **H4 – Collector saturation caused missing evidence** | Exporter queues/drops rise, backend under-receives; collector recovers as load eases | All source/ingest counts and heartbeats intact with zero gaps |

**H2 and H4 can hold simultaneously.** Here, surviving traces, lock metrics, config diffs, and post-rollback recovery support H2. Postmortem follow-up is still required to confirm v4.0's transaction mechanism without treating rollback as absolute causal proof.

### 9.6. Incident Command Actions and Communications

The IC assigns investigators to **business impact** and **telemetry pipelines**. The remediation lead rolls back the worker per runbook with guardrails, avoiding unbounded debug sampling. The team keeps one shared timeline, cites verified sources, and flags "possible missing data" on log/trace conclusions.

**Hypothetical update 14:16:**

> Since around 14:01, some accepted orders in region A have not been confirmed on time. Our log/trace system is partially dropping data, so HTTP 202 charts do not reflect full impact. Evidence from order states and queues confirms business impact; the team is investigating slow worker processing and preparing safe mitigation. No single root cause is concluded yet.

**Hypothetical update 14:38:**

> After rolling back the worker, completion speed and queue age are returning toward normal; reconciliation data shows the new cohort's on-time rate nearing baseline. Some indeterminate transactions remain and telemetry is still being monitored, so we continue verifying recovery before closing the incident.

At 14:50, only when business SLIs stabilize, stuck items have owners, and telemetry coverage/lag meet policy does the IC confirm recovery. If observation gaps remain, state those limits explicitly in updates and follow-up plans rather than publishing fake precision.

## 10. Safety and Operability of Observability Systems

During an incident, telemetry must never become a secondary outage amplifier. Principles:

- **Bound resource cost:** bounded buffers/queues, memory limiters, rate limits, and isolated collector resources so apps do not run out of CPU/memory.
- **Overload behavior:** explicit drop/sampling policies preserving vital signals and **counting dropped records** where possible; use independent sources if collectors fail outright.
- **Avoid high cardinality:** never put request IDs, trace IDs, order IDs, or emails into metric labels. Use logs/traces or controlled exemplars for per-item lookup.
- **Protect sensitive data:** keep payment payloads, tokens, PII, and sensitive trace baggage out of broadly accessible stores.
- **Consistency:** instrumentation/version/label contracts, NTP/clock sync, correlation IDs across queues/webhooks, and business-outcome SLIs.
- **Alert resilience:** alongside app alerts, monitor missing scrape targets, missed heartbeats, ingest lag, drop rates, collector restarts, and per-region/version coverage.
- **Access boundaries:** use incident-scoped roles, bounded queries, and avoid over-collecting or oversharing.
- **Graceful degradation:** if log/trace backends fail, retain independent business reconciliation or synthetic checks to detect user impact.

Never switch to logging full request bodies or 100% sampling "just to be sure" while pipelines are overloaded. When sampling boosts are genuinely needed, require an owner, narrow cohort/route scope, TTL, rollback plan, and monitoring of collector capacity and privacy.

## 11. Post-Incident Actions: Runbooks, Postmortems, and Drills

### 11.1. Blameless Postmortem

A thorough postmortem tracks **two parallel timelines**: business impact and our ability to observe it.

```text
User journey and success definition:
T0 / T_detect / T_mitigate / T_recover:
Affected cohorts and operations with unknown outcomes:
Impact sources deemed reliable and why:
Missing telemetry sources, coverage, and timeframes:
Sampling policy at T0; collector/backend versions and quotas:
Ingest/export lag, drops, sampling, and label changes:
Service hypothesis vs. pipeline hypothesis; counter-evidence:
Mitigation decisions, guardrails, side effects:
Before/during/after business outcomes and reconciliation plan:
Remaining observability limits at recovery declaration:
Owned improvements, verification criteria, and game days:
```

Never stop at "on-call read the wrong dashboard" or "engineer misconfigured collector." Ask **why dashboards didn't flag no-data, why business success didn't alert, why collectors overloaded right when error logs spiked, and why runbooks lacked fallback verification sources**.

### 11.2. Measurable Improvement Matrix

| Verified Gap | Action | Verification Method |
| --- | --- | --- |
| Collector drops during error bursts | Bound buffers/processors, capacity plan, independently monitored drop/error metrics | Safe burst-log drill measuring drops, ingest lag, and overhead |
| Silent alerts when series vanish | No-data/heartbeat alerts distinguishing 0 from absent | Kill a test telemetry source in game day and time detection |
| Head sampling misses rare failures | Outcome-biased sampling where appropriate with cost caps | Compare captured sample against known business failure sets |
| Context lost across workers/queues | Correlation/event IDs, trace links, integration tests | Drill retries, DLQ, callbacks and verify trace stitching |
| Measuring only HTTP 202 | Cohort business completion SLI and final-state tracking | Inject worker failure and confirm alerts fire properly |
| Dashboards break on label renames | Label contract tests, service/version mappings, rollout checks | Validate dashboards/alerts on canary releases |
| Unknown data-loss levels | Ingest/export counters, heartbeats, source-to-sink reconciliation | Collector-unavailable game day checking regional coverage metrics |
| Reconciliation queries strain DB | Safe indexes/summaries, access controls, rate limits | Drill querying a small cohort measuring latency and DB load |

### 11.3. Safe "Observability-Blind" Drills

A valuable game day injects not only service faults but also **controlled telemetry loss** inside guardrails:

1. Simulate slow workers / pending orders using test data.
2. Intentionally drop logs or traces in one region while keeping independent business state/metrics intact.
3. Require responders to determine impact **without relying on the missing dashboard**.
4. Measure time to identify T0, separate zero from no-data, and locate independent controls.
5. Practice safe mitigation and reconciling unknown operations.
6. Restore the pipeline; verify backfill, duplicates, timestamp ordering, and coverage.
7. Update runbooks, alerts, dashboards, and owners from empirical findings.

Never intentionally sever production observability or generate real customer transactions without explicit authorization, strict scope limits, and a rollback plan.

## 12. On-Call Checklist Under Incomplete Data

- [ ] Defined business outcome, user cohort, scope, and estimated T0.
- [ ] Distinguished "saw no errors" from "measured and confirmed zero errors."
- [ ] Checked whether metric/log/trace sources cover the **failure path** in question.
- [ ] Inspected **target health, heartbeats, freshness, scrape gaps, ingest lag, drops**, and sampling config.
- [ ] Recorded event time, ingest time, timezone, counter resets, and label/version changes.
- [ ] Checked sampling by request/trace/operation and risks of cohort/outcome bias.
- [ ] Checked numerators/denominators/counts; never coerced no-data to zero.
- [ ] Cross-checked independent business, broker, or synthetic sources with bounded production queries.
- [ ] Labeled which evidence is verified, estimated, or unknown, plus assumptions behind logical bounds.
- [ ] Formulated at least two competing hypotheses—real business fault vs. observation fault—with counter-evidence.
- [ ] Prioritized user mitigation; did not wait for full telemetry restoration when safe action existed.
- [ ] Established owners/guardrails for rollbacks, collector/sampling edits, and reconciliation.
- [ ] Post-mitigation, verified both **business completion** and **telemetry quality**, plus pending/unknown items.
- [ ] Captured blameless postmortem findings and improvements for runbooks/alerts/game days.

## 13. Self-Check Exercises

**Exercise 1 – Dashboard shows zero 5xx.** Starting at 10:00, region A's 5xx chart is blank; ingress metrics for the same region are also blank. Can we conclude region A has zero errors?

**Hint:** No. Scrapes may have failed, labels changed, or telemetry dropped for the entire region/service. Check target discovery/`up`, heartbeats, edge API metrics, synthetics, and business outcomes. Separate absent series from genuine zero.

**Exercise 2 – 5% sampling.** Out of 2,000 requests with 5% head sampling, stored traces show zero errors. What may you not conclude?

**Hint:** You may not conclude overall error rate is zero. Sampling can miss rare failures; sample size and representativeness need verification, alongside potential collector drops and untraced paths.

**Exercise 3 – 100 traces, 1% true error rate.** Assuming independent representative sampling, roughly what is the chance of seeing zero error traces in 100 samples?

**Hint:** `0.99^100 ≈ 36.6%`. Zero failing traces does not rule out a 1% failure rate. Note the formula does not apply directly if sampling is biased.

**Exercise 4 – Logical bounds.** Out of 1,000 matured orders, 820 completed on time, 100 are verified late/failed, and 80 are unknown. Compute the completion-rate bounds.

**Hint:** Lower bound `820/1000 = 82%`, upper bound `(820+80)/1000 = 90%`. This is a logical interval over unknowns, not a confidence interval, assuming an accurate denominator.

**Exercise 5 – Delayed logs.** Error event time is 09:02, ingest time is 09:09, and alert fired at 09:10. Should we record T0 = 09:09?

**Hint:** No. Base T0 on user impact and reliable event time, not ingest time by default. Check clock skew, audits, and SLIs; record an uncertainty interval if sources are sparse.

**Exercise 6 – Collector reports zero drops.** The collector failed scrapes from 11:05 to 11:10; the dropped-records dashboard shows 0. Can we trust zero log loss?

**Hint:** No. The collector's own drop counter may be absent or stale. Check targets/heartbeats, queues/exporters, backend ingress, and independent sources; never equate no-data with zero.

**Exercise 7 – Telemetry restored.** After fixing the collector, traces return yet on-time order completion remains 80%. Can the incident close?

**Hint:** Not yet. Restored visibility does not equal restored business service. Continue investigating root causes and mitigating; verify user SLIs, queues, pending items, DLQ, and reconciliation.

**Exercise 8 – Raising sampling during production overload.** A team proposes 100% tracing across every region. What must you evaluate?

**Hint:** Collector/backend headroom, buffers/drops, storage cost, sensitive data, CPU/network overhead, and authority limits. Prefer scoped sampling by route/cohort with clear TTLs, or rely on existing signals to avoid worsening overload.

**Exercise 9 – Blameless postmortem.** A canary renamed a metric, turning dashboards blank without alerting. Write two measurable improvement actions.

**Hint:** Add metric contract tests and canary/version dashboard checks; configure separate no-data/heartbeat alerts tested via series-drop drills. Assign owners, detection targets, and instrumentation rollback steps rather than blaming the metric author.

---

**Remember:** **Telemetry shows what was successfully recorded, not the entirety of system truth.** Sampling, missing propagation, collector drops, ingest lag, metric staleness, and label changes can keep dashboards "green" while users fail. Reliable diagnostics verifies **measurement quality**, leverages independent business evidence, states uncertainty transparently, and never infers "zero errors" from "no data." During Incident Command mitigation, restore and verify both **business state** and **observability**, then feed lessons into runbooks, no-data alerts, and blameless postmortems.
