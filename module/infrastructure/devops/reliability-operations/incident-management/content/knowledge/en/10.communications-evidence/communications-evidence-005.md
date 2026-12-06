# Saving Queries, Charts, Logs, and Traces Related to Symptoms

When a production service starts failing, the response team may face dozens of charts, thousands of log lines, and disparate distributed traces. Saying "HTTP 5xx is rising" is not enough for an incoming shift to continue investigating: which service, route, region, and version are affected; in which time window; by what formula is the metric calculated; and can the query and its results still be reopened later? An axis-less screenshot or a dashboard link defaulting to `"Last 1 hour"` can become useless a few hours later, even if it looked convincing when sent.

This lesson belongs to the **Communications and Evidence** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds capabilities in detection, impact classification, Incident Command organization, investigation, mitigation, and recovery verification, alongside emergency communications, blameless postmortems, runbook improvements, and response drills. Saving **re-verifiable queries, charts, logs, and traces** connects incident decisions to observable facts, helping incoming responders trust the data and postmortem reviewers reconstruct what happened.

> **Principle:** A solid evidence entry always includes **source + query/filters + fixed UTC time window + measurement method/units + capture timestamp + interpretation limits + access permissions**. Evidence tests claims; a correlation or a single failing trace does not prove root cause on its own.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish primary source data, reproducible queries, aggregate results, chart snapshots, log excerpts, and distributed traces.
2. Create an **evidence manifest** with consistent evidence IDs, describing symptoms, timestamps, sources, measurement methods, and owners.
3. Accurately record a metric query with time range, labels/filters, aggregation, step, numerator/denominator, and baseline.
4. Capture charts with axes, units, legend, timezone, and system-change annotations to prevent misinterpretation.
5. Select representative logs and traces, preserving correlation IDs and sampling policies without exposing sensitive data.
6. Cross-check metrics–logs–traces–deployments–synthetics to verify symptoms and mitigation effectiveness.
7. Preserve evidence when sources change or retention expires, and hand it off cleanly to the next shift and blameless postmortem.

## 2. What Does "Saving Evidence" Actually Mean?

During an incident, evidence is source-backed information used to test a statement such as "checkout is returning errors," "rollback completed," "a request timed out at a dependency," or "the payment flow has recovered." Observational evidence does not automatically mean the cause is confirmed.

| Source | Primary question answered | Information to retain |
| --- | --- | --- |
| **Metric/query** | How did errors, latency, throughput, or saturation change? | Metric, formula, labels, UTC window, step/aggregation, units, and denominator |
| **Dashboard/chart** | What was the trend before/during/after the incident? | Panel link, query, display range, axes, legend, timezone, snapshot |
| **Log** | Which requests/jobs reported what error and where? | Query, event time, error type, service/version, correlation ID, sample/limit |
| **Distributed trace** | Which components did the request traverse, and which span failed/slowed? | Trace ID, span, start/duration, service, relevant attributes, sampling |
| **Alert** | When did the alert condition trigger and get delivered? | Rule/alert ID, trigger window, triggered/sent/acknowledged timestamps |
| **Deployment/change** | Which version was deployed, and what configuration changed? | Change ID, version, rollout scope, started/completed times, and audit link |
| **Synthetic/business check** | Can users complete key journeys? | Test run ID, region, assertions, outcome, timestamp, and transaction sample |
| **Customer report** | What symptoms are users encountering? | Ticket ID, confirmer, scope/time; access-controlled link |
| **Decision/action** | Who decided and executed which operation? | Decision/action ID, owner, timestamp, pre/post outcomes |

For example, a 5xx dashboard can confirm elevated HTTP errors on a route; a trace confirms a specific request timed out on a payment call. Do not conclude "all errors come from the provider" from that trace alone. Equally, do not infer "19% of users failed" from "19% of requests returned 5xx," because a single user can send multiple requests or trigger retries.

### 2.1. Four Layers to Manage Separately

1. **Source of record:** metrics in the monitoring backend, logs in the log store, traces in the tracing backend, jobs in the deploy system. These have their own access controls and retention.
2. **Reproducible query:** syntax or URL containing filters, resolved panel variable values, absolute time window, units, and sampling step.
3. **Permitted snapshot/export:** an image or result set noting creation time, scope, and sensitive-data handling; helpful when sources expire or dashboards are edited.
4. **Evidence manifest in the incident document:** an index using IDs `E01`, `E02`… pointing to sources and snapshots, cross-linked to the timeline, decision log, and action tracker.

The central incident document acts as a **coordination index**, not a replacement for log/trace storage systems. If evidence is sensitive, keep originals in appropriately permissioned storage and store only safe references in the document.

### 2.2. Three Easily Confused Timestamps

- **Event time:** when the request failed, alert condition occurred, or deployment completed.
- **Captured at:** when the engineer actually ran the query, inspected the trace, or took the screenshot.
- **Recorded at:** when the Scribe added the evidence to the incident document.

Logs of a request at 14:04 UTC might be found at 14:12 and recorded in the document at 14:14. All three milestones are valid. Never write "14:12 errors started" just because the logs were seen then. Use date-times with offsets, preferring ISO 8601 UTC such as `2026-10-14T14:04:13Z`.

## 3. Why Keeping Only a URL or Screenshot Is Not Enough

Suppose an On-call SRE sends "checkout errors 20%" with a dashboard URL defaulting to `Last 1 hour`. Three hours later, the incoming responder opens the link and sees a completely different time slice because the chart always shows the trailing hour. Some dashboards also inherit region from the viewer's session, convert timezones to the browser's local time, or alter queries when panel definitions update.

Other risks include:

- Queries containing variables like `$service`, `$region` without saving the values active at capture time.
- Time windows shifted from UTC to local time; incidents crossing midnight or DST get misread.
- Dashboards downsampling resolution over longer ranges, hiding brief spikes.
- Retention purging detailed logs, traces, or metric buckets before the postmortem.
- Panels changing data sources, formulas, or aggregations post-incident.
- Expiring signed URLs/tokens; links accessible to the sender fail for the next shift.
- Screenshots cropped without Y-axis, units, legend, timestamps, or filters.

A better record reads:

> **E04 — Singapore checkout HTTP 5xx rate:** window `2026-10-14T14:08:00Z` to `2026-10-14T14:13:00Z`; scope `env=prod, service=checkout-api, region=sg, route=/checkout`; query Q01 computes 5xx/total requests via 5-minute counter increase; illustrative reading ~19% across 25,000 requests. Captured at `14:13:30Z`. Retained full query, absolute-time permalink, and snapshot S01 with axes and legend. Unique affected user rate and root cause remain unknown.

Timestamps and figures in this example are **hypothetical for learning**, not production data.

## 4. Designing an Auditable Evidence ID and Manifest

An evidence entry should contain the following fields:

| Field | What to record | Example |
| --- | --- | --- |
| `incident_id`, `evidence_id` | Unique, stable identifier | `INC-20261014-031 / E04` |
| `type` | Metric, chart, log, trace, alert, deploy, synthetic… | `METRIC_QUERY` |
| `question` | Question being checked | "How much did sg checkout 5xx rise?" |
| `finding` | What the source actually displays | "5xx ~19% of requests over 5 minutes" |
| `scope` | Env, service, route, region, version, tenant if relevant | `prod/checkout-api/sg//checkout` |
| `event_window_utc` | Event time span | 14:08–14:13 UTC on 2026-10-14 |
| `captured_at_utc` | When query was run / snapshot taken | `2026-10-14T14:13:30Z` |
| `recorded_at_utc` | When entered into manifest | `2026-10-14T14:14:15Z` |
| `source_ref` | Data source, link/query ID | Dashboard with fixed range + Q01 |
| `query_and_filters` | Verbatim query, resolved panel variables | PromQL, labels, and time range |
| `measurement` | Unit, aggregation, sample, denominator, step | %, 4,750/25,000 requests, 5 min |
| `confidence_limits` | Confidence and limitations | "Metric confirmed in scope; does not measure unique users" |
| `owner` | Collector / verifier | On-call SRE |
| `storage_and_access` | Storage location, permissions, retention | Observability backend, internal snapshot |
| `related_ids` | Cross-references to timeline, hypotheses, decisions/actions | `T07, H01, D02, A03` |

Some systems expose `source_recorded_at` or `ingested_at`. If data experiences lag, retain those two timestamps as well to avoid misordering. An "event time" from a metric bucket only has window-level resolution and cannot be treated as millisecond-exact.

### 4.1. When Exact Data Is Unavailable

A report from Support can be logged as:

> "E07 — Support reports users failing checkout around 14:05–14:12 UTC. Exact scope and timing not yet cross-checked against transaction logs. Status: `REPORTED`; owner Payments SME; ticket T-114 resides in restricted system, next update due 14:30 UTC."

Keep `REPORTED` distinct from `CONFIRMED_BY_TELEMETRY`. Once cross-checked, log an update/correction entry with basis; never fill in numbers or timestamps from responder memory.

## 5. Collection Workflow from Symptom to Postmortem

~~~mermaid
flowchart TD
    A["Detect symptom, open Incident ID"] --> B["Define service, scope, UTC window"]
    B --> C["Save queries and metric, log, trace, alert, deploy sources"]
    C --> D["Assign Evidence ID, captured_at, owner, permissions"]
    D --> E["Investigate and choose mitigation"]
    E --> F["Measure before, during, after with same method"]
    F --> G["Correlate telemetry and user experience"]
    G --> H{"Enough evidence to confirm recovery?"}
    H -- "No" --> I["Record unknowns, collect more evidence"]
    I --> F
    H -- "Yes" --> J["IC confirms status, communicates, hands off"]
    J --> K["Preserve evidence package for postmortem"]
~~~

### 5.1. Immediately Upon Incident Declaration

The Scribe and owners must record the **scope** and **UTC time window** under investigation. Save pre-incident baselines, current incident state, alert rules, recent deployment changes, representative error logs, and correlated traces—while also recording which sources are **unavailable**.

When errors cause severe impact, system recovery must not pause to capture every log. The IC can assign the Scribe/SME to collect in parallel or backfill retrospectively with clear timestamps. Avoid letting mitigation steps destroy ephemeral traces before anyone captures them.

### 5.2. Before and After Mitigation Decisions

For rollbacks, failovers, traffic shifts, or rate-limit changes:

1. Record decision, approver, action owner, `started_at`, and `completed_at` separately.
2. Keep the **same query, filters, aggregation, and units** before and after; if scope changes, state it explicitly.
3. Measure SLIs, latency, throughput/request counts, synthetics, and queue backlogs.
4. Observe an adequate stability window per SLO/runbook; never treat job completion as service recovery.
5. Version the query if formulas must be modified; never silently alter only one side of a comparison.
6. Link Evidence IDs to decisions/actions so incoming shifts understand why the team pivoted.

If an action fails to reduce errors, keep the evidence that **contradicts** the initial hypothesis. Never delete unfavorable data to make the postmortem look neat.

### 5.3. At Closure or Handoff

Verify links open with the recipient's permissions, flag sources nearing retention expiry, save **permitted** snapshots/exports into appropriate storage, and update owners for open items. Explicitly note lost or unconfirmed evidence rather than relying on memory. Postmortems depend on the manifest alongside the timeline, decision log, and point-in-time awareness.

## 6. Saving Metric Queries So They Are Truly Reproducible

### 6.1. PromQL Example: Checkout 5xx Rate

Suppose the application emits counter `http_requests_total` with labels `service`, `env`, `region`, `route`, `status`. Sample query computing the percentage of 5xx responses out of all checkout route responses in a 5-minute window:

~~~promql
100 *
sum(
  increase(
    http_requests_total{
      service="checkout-api",
      env="prod",
      region="sg",
      route="/checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  increase(
    http_requests_total{
      service="checkout-api",
      env="prod",
      region="sg",
      route="/checkout"
    }[5m]
  )
)
~~~

For Q01, record the evaluation timestamp `2026-10-14T14:13:00Z`; the query inspects the 14:08–14:13 UTC window. In the hypothetical data, roughly **4,750 error responses / 25,000 requests = 19%**. Real PromQL queries can return slightly different estimates depending on scrape intervals, counter resets, and available samples; do not round numbers and present them as exact counts.

Always save these caveats:

- Metric/label names are examples; actual names depend on instrumentation.
- **HTTP request** rate is not **failed user or payment transaction** rate.
- Retries can make one transaction generate multiple requests.
- If the denominator is 0 or metrics are missing, the rate is undefined; never force it to `"0% errors"`.
- If status labels format `5xx` differently, adjust the expression accordingly.
- Dashboard range and evaluation timestamp can differ: running the same `[5m]` query at another timestamp evaluates a different window.

### 6.2. Example Measuring p95 Latency

For a **classic histogram** with buckets in seconds:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api",
        env="prod",
        region="sg",
        route="/checkout"
      }[5m]
    )
  )
)
~~~

The result is in **seconds**. Explicitly note this is an estimated p95 from histogram buckets, not the latency every request experiences; if the system uses native histograms or different metric names, syntax changes. Maintain identical scope and window when comparing pre/post-rollback.

### 6.3. Baseline, During Incident, Post-Mitigation

| Example UTC window | Purpose | Additional comparisons needed |
| --- | --- | --- |
| 13:45–13:55 | Normal level prior to error increase | Request count, traffic pattern, route/region |
| 14:08–14:13 | Error level immediately prior to decision | 5xx numerator/denominator, p95, business success |
| 14:24–14:34 | Error level and stability post-mitigation | Identical query, synthetics, queue/backlog |

When failover shifts traffic from sg to jp, sg 5xx dropping might only mean traffic left sg. Check **destination region, total requests, transaction success rate**, and new risks. A low error rate over a handful of requests carries very different practical weight than over tens of thousands of requests.

### 6.4. Saving Queries and Links Together

- **Permalink with absolute time range:** convenient for quick access while data persists and the link holds no sensitive tokens.
- **Saved query text:** enables reconstruction if panels or datasources change; record time range, datasource, label filters, step/interval, aggregation, and resolved variables.
- **Annotated snapshot:** preserves displayed results at a point in time, supporting postmortems after retention purges detailed data.

A dynamic `"Last 1 hour"` link alone is insufficient; an axis-less screenshot alone is also insufficient. Save both query and snapshot when data is critical and policy allows.

## 7. Charts: Capturing Proper Context and Avoiding Visual Misleading

A chart image should let others see what it measures without asking the person who took it:

| Element | Must display |
| --- | --- |
| Title | Metric and scope: "HTTP 5xx / total requests, checkout, prod, sg" |
| Time axis | Date, absolute start/end, explicit UTC or offset |
| Value axis | %, requests/s, ms, seconds, items… and Y scale |
| Legend | Service, route, region, version, traffic cohort |
| Filters | Datasource, panel variables, aggregation, query version |
| Resolution | Step, bucket, smoothing/downsampling |
| Event markers | Deploy, rollback, failover with source and timestamp |
| Metadata | Captured_at, capturer, source link, and snapshot ID |

Common mistakes:

- Y-axis starting at 18% instead of 0%, making an 18–21% shift look doubled.
- Aggregated chart hiding an outage in one route or small region.
- Downsampling smoothing away sub-minute spikes.
- Metric dropping to 0 because traffic fell near 0, misread as "system healthy."
- Annotation `"rollback 14:18"` interpreted as proof rollback **caused** recovery.
- Identical line colors while dashboard alters legends or session-based region variables.

Good charts accompany **request volume, error rate, and latency**, segmented by relevant scope. When missing data is suspected, mark **NO DATA / verifying** rather than interpolating lines or substituting zero without explanation.

## 8. Saving Logs: Queries, Error Breakdowns, and Representative Examples

Logs reveal error codes, exceptions, retries, instances, versions, and correlation IDs. Yet logs quickly grow huge and can contain tokens, cookies, request bodies, emails, phone numbers, financial data, or customer details. Therefore, keep **reproducible queries** and access-controlled storage—do not paste raw log blocks onto broadly shared pages.

### 8.1. Scoped Log Query Example

An illustrative SQL syntax (adapt to your actual backend):

~~~sql
SELECT
  event_time_utc,
  service,
  region,
  route,
  status_code,
  error_type,
  trace_id
FROM application_logs
WHERE event_time_utc >= TIMESTAMP '2026-10-14 14:04:00+00:00'
  AND event_time_utc <  TIMESTAMP '2026-10-14 14:25:00+00:00'
  AND service = 'checkout-api'
  AND region = 'sg'
  AND route = '/checkout'
  AND status_code >= 500
ORDER BY event_time_utc ASC
LIMIT 200;
~~~

When saving a log entry, note the source/table/index, whether the filtered timestamp is **event time** or **ingestion time**, timezone, scope, error types, sort order, return limit, total match count, and sampling. `LIMIT 200` fetches only the first 200 ordered rows, not a random representative sample of all errors. When sampling, document selection method and rationale.

### 8.2. Selecting Logs That Answer a Specific Question

Instead of saving tens of thousands of lines:

1. View error distribution by `error_type`, status code, service/version/instance.
2. Pick a few representative errors for **each symptom cluster**.
3. Also pick **successful requests from the same window** for comparison.
4. Use request/trace/correlation IDs to trace the request path in tracing tools.
5. Note source and sample limits to avoid extrapolating one case to the whole incident.

Example comparison table:

| Perspective | Pre-mitigation | Post-mitigation | Check needed |
| --- | --- | --- | --- |
| Error type | Timeout from payment dependency | Timeouts still present or reduced? | Did it shift to another error type? |
| Service/version | Gateway v4.8.2 | Gateway v4.8.1 | Is old version running on all target instances? |
| Retry count | Retries on failed requests | Retries after change | Any retry storm or duplicate transactions? |
| Correlation ID | Failed request E05 | Successful/failed request E06 | Can the corresponding trace be opened? |

### 8.3. Seeing No Logs Does Not Mean No Errors

An empty log query can stem from low log levels, collector congestion, wrong index, wrong time range, log sampling/dropping, retention expiry, or requests failing before reaching the app. Check collector health, metrics, edge logs, tracing, and ingestion lag before concluding "service has no errors." Record observability gaps with an assigned owner to check.

### 8.4. Protecting Sensitive Data in Logs

Never place tokens, cookies, passwords, private keys, or request/response bodies with PII or payment data into broad-access incident documents. For data needed during investigation, use storage with access control, redaction/masking, and proper retention. Never treat a hashed customer identifier as fully anonymous if it can still be linked back to an individual.

## 9. Saving Distributed Traces and Linking Symptoms

**Distributed tracing** follows a request across gateways, applications, dependent services, and synchronous or asynchronous tasks. A trace typically contains multiple spans with start times, durations, statuses, and context attributes. It is invaluable for locating where a request spent time or which step threw an error.

### 9.1. Fields to Retain for a Trace

| Field | Purpose |
| --- | --- |
| `trace_id` | Identifies a request's path across spans |
| `span_id` / parent-child | Pinpoints failing spans and caller–callee relationships |
| Service, operation | Service name and execution step |
| Start/end/duration | Measures latency location, verifies ordering and clock skew |
| Span status, error | Shows which component returned an error code, timeout, or exception |
| Environment, region, version | Compares requests across environments/configs |
| Sampling policy | Reveals potential missing traces or error-biased sampling |
| Correlation/request ID | Finds matching logs, stitches multi-source telemetry |
| Tracing backend link | Opens trace to inspect full spans while retention lasts |

If an outbound call span is missing, it may be due to broken context propagation, incomplete instrumentation, sampling, or an uninstrumented dependency; **never conclude the call did not happen**.

### 9.2. Illustrative Trace

~~~text
trace_id: 7f2c...ab91     (truncated ID, illustrative only)
time:     2026-10-14T14:10:12.000Z
route:    POST /checkout
region:   sg
version:  checkout-api v4.8.2

gateway.receive          0 - 860 ms   OK
  checkout.validate     12 -  38 ms   OK
  inventory.reserve     45 - 110 ms   OK
  payments.authorize   120 - 842 ms   ERROR (timeout)
gateway.respond        842 - 860 ms   HTTP 503
~~~

The conclusion **supported within the trace's scope** is: "The sample request returned 503 after span `payments.authorize` timed out." One cannot yet conclude the payment provider itself has the root bug. Timeouts can also stem from DNS, networking, client connection pools, retries, resource limits, or timeout configuration.

### 9.3. Purposeful Trace Sampling

To reduce sampling bias, keep:

- Several failed traces **of the same type** to check repeatability.
- Failed traces **of different types** if errors fall into multiple clusters.
- **Successful traces from the same window** to compare paths.
- Traces **before and after** mitigation on the same route/region if data permits.
- **High-latency yet successful** traces to distinguish slowness from errors.
- Tracing backend sampling policy, sample percentage if known, and representativeness limits.

If the system uses tail-based sampling biased toward failed requests, the share of failing traces does not match the real-world failure rate. Never turn "80% of sampled traces failed" into "80% of users are impacted" without proper measurement design.

### 9.4. Connecting Charts to Traces and Logs

An investigation flow might look like:

> E04 metric shows `/checkout` 5xx rising in `region=sg` → pick failed traces in 14:08–14:13 UTC → observe `payments.authorize` span timing out → query logs by `trace_id` for error code and version → compare successful traces under the same conditions → cross-check release jobs and per-version metrics.

Each step adds context to the previous one. If traces and logs conflict on timestamps, check **clock skew**, timezones, event vs. ingestion time, and instrumentation completeness. Never "adjust" timestamps to fit a hypothesis without measured skew evidence.

## 10. Cross-Checking Multiple Sources Without Turning Speculation Into Cause

During response, keep three questions distinct:

1. **Is the symptom real and how severe is it?** Metrics, synthetics, and user reports measure impact.
2. **How does the symptom manifest in the system?** Logs, traces, alerts, and saturation metrics reveal failing steps, distribution, and candidate mechanisms.
3. **Why did it happen?** Requires linking causal evidence, testing alternative hypotheses, and understanding contributing factors.

| Claim | Supporting evidence | Limit to maintain |
| --- | --- | --- |
| "5xx rose in checkout" | Counter metric with formula and time range; logs by error code | Applies only to measured requests/routes/regions |
| "Some requests timed out on payment call" | Traces and logs with correlation IDs | Does not mean every request or the provider itself is failing |
| "Errors appeared after deploy" | Release event time + UTC-normalized error data | Temporal order does not prove causation |
| "Rollback completed" | Deployment job, version on target instances | Does not mean service recovered |
| "Mitigation reduced errors" | Pre/post SLI and business success in same scope, synthetics | Check concurrent shifts like traffic, failover, autoscaling |
| "Recovered per runbook" | 5xx, latency, throughput, synthetics, backlog, and confirmer | Does not automatically mean root cause is known |

### 10.1. Preserving Refuting Evidence

Suppose the IC chose rollback because errors rose after deploy. Once the rollback job completes, 5xx remains high. This evidence weakens the hypothesis "only the new version caused errors." Keep the post-rollback metric link across the same window and update the hypothesis log. Never delete unfavorable results to make the postmortem read like a straight line.

Example entry:

> "E09 — Post-rollback to v4.8.1, in 14:18–14:22 UTC, 5xx rate remains elevated per query Q01. Status: confirmed within observed scope; insufficient to conclude rollback is unrelated to all mechanisms. H01 moved from OPEN to WEAKENED. Owner: Technical Lead."

Even if metrics later improve, still check dependencies, load, concurrent changes, and where traffic was shifted.

### 10.2. Writing Responsible Statements

**Avoid:**

> "Evidence clearly shows provider P crashed checkout; deploy happened nearby."

**Prefer:**

> "Metric E04 confirms sg checkout 5xx increased in 14:08–14:13 UTC. Sample failed trace E05 shows timeout on span calling provider P. Release job E01 shows v4.8.2 deployed at 14:02 UTC. Team is testing H01 (version change), H02 (dependency call path), and H03 (saturation); root cause unconfirmed."

This phrasing is clear enough for the IC to assign checks and take mitigation decisions without turning correlation into a conclusion.

## 11. End-to-End Scenario: Evidence Package for Checkout 5xx

The following scenario is **entirely hypothetical for learning**. The Checkout API in Singapore sees elevated errors on 2026-10-14. The team opens `INC-20261014-031`, assigning Incident Commander, Scribe, On-call SRE, and Payments SME.

### 11.1. Timeline Linked with Evidence IDs

| Event time UTC | Event/observation | Evidence to save | What must not be inferred |
| --- | --- | --- | --- |
| 14:02 | Gateway v4.8.2 deploy completed | **E01**: job ID, version, instance/region scope | Deploy is root cause |
| ~14:05 | Metric records 5xx starting to rise | **E02**: 1-min bucket chart query, time range | Impact start time accurate to the second |
| 14:08 | Alert condition triggers | **E03**: alert ID, rule, triggered/sent timestamps | Alert time = impact start |
| 14:10 | IC declares provisional SEV-2 | **D01**, timeline, and E02 | Severity expresses causal certainty |
| 14:13 | Checkout 5xx ~19% over 5 minutes | **E04**: Q01, ~4,750/25,000 requests, snapshot S01 | 19% of unique customers affected |
| 14:14 | SME opens sample trace with timeout | **E05**: trace ID/span, sampling, log correlation | Provider P is definitely faulty on their side |
| 14:16 | Log query by route and version | **E06**: query, match count, representative samples | All error types investigated |
| 14:18 | Rollback from v4.8.2 completes | **E07**: deploy job and target version | Service has recovered |
| 14:24 | Metrics begin returning to target threshold | **E08**: query with identical scope to E04 | Completely stabilized |
| 14:34 | Held verification threshold 10 min, synthetic checkout passed | **E09**: metric, test run, backlog | Root cause confirmed |
| 14:37 | IC closes active response | **D03** with E08–E09 | All follow-ups finished |

In reality, trace E05's event time might be 14:10:12 yet the SME only **found it at 14:14**. Keep those two timestamps distinct so the postmortem does not think the team knew that data at 14:10.

### 11.2. Three Comparable Metric Windows

| UTC window | Illustrative metrics | Proper interpretation |
| --- | --- | --- |
| 13:45–13:55 | 5xx ~0.5%, normal traffic | Comparable baseline |
| 14:08–14:13 | 5xx ~19% across 25,000 requests | Confirmed elevated failed-request symptom |
| 14:24–14:34 | 5xx ~0.8%; synthetics green, adequate traffic | Recovery metrics under hypothetical criteria; check backlog before closing |

These percentages are **not universal SLOs**. In practice, apply organizational thresholds/runbooks and record actual sample counts. Rollback completion at 14:18 must not replace stability-window start at 14:24 or IC confirmation at 14:37.

### 11.3. E04 Record in YAML Format

Templates can sit directly in the incident document or be exported from an incident platform. Strings like `SOURCE_LINK` are placeholders to replace with verified values in real systems.

~~~yaml
incident_id: INC-20261014-031
evidence_id: E04
type: METRIC_QUERY
question: "Checkout HTTP 5xx rate before mitigation?"
finding: "5xx approximately 19% of HTTP requests in 5-minute window"
scope:
  env: prod
  service: checkout-api
  region: sg
  route: /checkout
event_window_utc:
  from: "2026-10-14T14:08:00Z"
  to_exclusive: "2026-10-14T14:13:00Z"
evaluated_at_utc: "2026-10-14T14:13:00Z"
captured_at_utc: "2026-10-14T14:13:30Z"
recorded_at_utc: "2026-10-14T14:14:15Z"
source:
  system: "Internal metrics backend"
  query_id: Q01
  query_text_ref: "PromQL in section 6.1"
  dashboard_permalink: SOURCE_LINK_WITH_ABSOLUTE_RANGE
snapshot:
  id: S01
  location: INTERNAL_ACCESS_CONTROLLED_STORAGE
measurement:
  numerator: "Approximately 4750 HTTP 5xx responses"
  denominator: "Approximately 25000 total HTTP responses"
  unit: percent
  aggregation: "increase(counter[5m])"
confidence: CONFIRMED_IN_SOURCE
limitations:
  - "Calculated per request, does not measure unique users"
  - "Scrape interval/counter resets may make counts approximate"
  - "Does not prove causation"
owner_role: On-call SRE
related:
  timeline_ids: [T06]
  decision_ids: [D02]
  hypothesis_ids: [H01, H02]
access: INTERNAL_ONLY
~~~

This record intentionally separates **query text** (Q01), **snapshot** (S01), and **evidence entry** (E04). If the panel loses granular data due to retention, the snapshot and query still explain the measurement used, provided the snapshot is stored with proper permissions.

### 11.4. Evidence Cross-Check Table

| ID | Supported claim | What remains unproven |
| --- | --- | --- |
| E01 | Deploy job applied version within reported scope | New version caused errors |
| E04 | sg checkout request 5xx rose in measured window | 19% of users failed, all regions failing |
| E05 | Sample trace timed out at `payments.authorize` | Bug at provider P is root cause |
| E06 | Logs queried for error cluster in defined window | No other error types exist; sample represents all errors |
| E07 | Rollback deployment completed | Users recovered immediately |
| E08/E09 | Metrics and synthetics met simulation criteria | All lingering fallout resolved if backlog unchecked |

When transitioning from `MITIGATING` to `MONITORING` or `RESOLVED`, the IC must review **E08/E09 and business checks**, not just E07. Remaining root cause questions continue into the postmortem with documented evidence limits.

## 12. Reusable Evidence Manifest Template

Short Markdown template for an evidence item:

~~~markdown
### E<NN> — <symptom / question>
- **Type:** METRIC / CHART / LOG / TRACE / ALERT / DEPLOY / SYNTHETIC
- **Status:** CONFIRMED_IN_SOURCE / REPORTED / PROVISIONAL / DISPUTED
- **Source:** <backend + project/index + verified link>
- **Verbatim query:** <PromQL, SQL, LogQL, or query ID/version>
- **Filter/scope:** <env, service, route, region, version, tags>
- **Event window (UTC):** <YYYY-MM-DDTHH:mm:ssZ → ...>
- **Captured at (UTC):** <time query run/captured>
- **Recorded at (UTC):** <time added to incident document>
- **Result:** <value with unit + numerator/denominator + step>
- **Snapshot/export:** <restricted internal storage link if any>
- **Limitations:** <sampling, missing data, clock skew, causality unclear>
- **Owner:** <verifier, remaining check deadline>
- **References:** <T01, H02, D01, A03>
~~~

Do not demand every field before emergency coordination. In the first minute, an entry only needs the question, source, time window, and owner; fill in sampling, snapshots, and limits once data arrives. However, **never fabricate links, numbers, owners, or timestamps** just to fill out the template.

### 12.1. Summary Table for IC and Incoming Shift

| ID | Source | Question | Verified finding | Owner |
| --- | --- | --- | --- | --- |
| E04 | Dashboard + PromQL Q01 | What is 5xx rate? | ~19% of requests in 14:08–14:13 UTC | SRE |
| E05 | Distributed trace | Which step failed? | One trace timed out in payment span | Payments SME |
| E06 | Log store | Are timeouts across many instances? | Aggregating, unconcluded | Technical Lead |
| E07 | Deployment history | Is rollback complete? | Completed 14:18 UTC | Gateway Lead |
| E09 | Metric + synthetic | Is it stable yet? | Met example criteria by 14:34 UTC | Verification Owner |

Keep the summary table brief for rapid IC scanning, while pointing every conclusion to the detailed entry. If E06 has no results yet, write **checking**—never turn a log-viewer's hunch into "most instances failing."

## 13. Access Permissions, Retention, and Integrity

An evidence package is useful only when authorized people **can actually open it**, yet keeping more is not automatically safer. Access controls, retention periods, and redaction must obey organizational policy and data classification.

### 13.1. Information Requiring Protection

Never put the following onto a broadly shared page:

- Tokens, API keys, passwords, session cookies, private keys, connection strings with secrets.
- Raw requests/responses containing emails, phone numbers, addresses, card/payment info, or personal data.
- Query links containing URL credentials, overly broad signed URLs, or expiring links without fallback.
- Unreviewed trace attributes containing customer details.
- Lists of affected users/transactions when aggregate statistics and restricted links suffice.

If sensitive evidence is genuinely needed for investigation, keep it in storage with appropriate access controls and audit trails; place only metadata or controlled links in the manifest. When creating redacted copies, document which copy was sanitized and what was removed; never claim full anonymization if re-identification remains possible.

### 13.2. Things That Break Re-Verifiability

| Risk | Handling |
| --- | --- |
| Hot retention expires for logs/traces | Identify TTL; extract/export needed subset **when permitted**, noting scope and timestamp |
| Metrics get downsampled | Save step, bucket, aggregation, and snapshot if original resolution is needed |
| Dashboards/queries get edited | Save verbatim query and version; keep chart with filters |
| Links depend on login session | Test links under incoming shift's permissions; never share accounts |
| Signed URLs expire | Keep evidence ID and restricted storage path; regenerate links per procedure |
| Exports altered during PII scrubbing | Record raw/redacted copies, creator, timestamp, and method |
| Need to verify file integrity | Save version/checksum/audit if required; do not claim legal chain-of-custody automatically |
| Retention policies differ across systems | Record how long each source lasts; do not arbitrarily extend sensitive data storage |

Keeping all logs indefinitely increases security risk and cost; a solid manifest preserves **just enough valuable evidence** and links back to primary sources within valid retention limits. For specialized security/legal evidence demands, follow dedicated procedures; a screenshot alone does not constitute a complete controlled chain of custody.

## 14. Roles and Handing Off the Evidence Package

| Role | Responsibility for factual data |
| --- | --- |
| **Incident Commander (IC)** | Identifies key questions, verification criteria, demands reliable sources before locking status/comms |
| **Scribe** | Assigns Evidence IDs, event/captured/recorded times, owners, links, assumptions, and limits; links to timeline/decision log |
| **On-call SRE / Observability Owner** | Maintains queries/dashboards, confirms scope, aggregation, sample size, time range, ingestion delay, and retention |
| **Technical Lead / SME** | Investigates logs/traces, correlation IDs, tests competing hypotheses and refuting evidence |
| **Action Owner** | Logs release/job/change IDs, execution timestamps, and pre/post effectiveness evidence |
| **Verification Owner** | Cross-checks SLIs, synthetics, business success, and backlog to verify recovery |
| **Communications Lead** | Uses confirmed facts suited to target audience; logs official sent content and timestamps |
| **Security/Privacy/Data Owner as needed** | Confirms access controls, redaction, retention, or handling of sensitive evidence |

Roles can be combined in small incidents, yet each critical evidence item should have **one single-point owner**. The outgoing responder must flag which items are verified, which are merely reported, which sources risk expiring, and who owns remaining gaps.

An adequate handoff package includes:

1. Incident ID and canonical document link.
2. Current status/impact with **latest evidence** and UTC timestamps.
3. Three to five key Evidence IDs: symptom metric, one key log/trace, mitigation action evidence, and recovery verification.
4. Open hypotheses table and refuting evidence; owners and report-back times.
5. Warnings on access permissions, retention, missing data, or clock skew.
6. Contact channels, next update time, and confirmer.

When the Communications Lead drafts an update, pull **IC-confirmed outcomes and scope**, e.g., "The checkout system is experiencing elevated error rates in one region; the team has deployed a mitigation and continues monitoring." Never announce a cause simply because a dashboard carries a `"deploy before error"` annotation.

## 15. Common Pitfalls

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Sending `"Last 1 hour"` link | Next shift sees a different window | Use absolute range and save query |
| Capturing charts without axes, units, legend | Cannot determine what is measured | Capture with full context and metadata |
| Changing query aggregation pre/post | Invalid impact comparison | Keep query version, formula, and scope fixed |
| Reporting error rate without denominator | Low traffic mistaken for recovery | Record numerator/denominator and RPS |
| Treating one failing trace as the whole incident | Concludes mechanism prematurely | Sample failed/successful traces, note sampling |
| Treating `LIMIT 100` logs as everything | Misses other error clusters | Record total matches, sampling, selection method |
| Seeing no logs and saying "no errors" | Misses lost telemetry | Check collector, ingest, index, and other sources |
| Screenshot contains tokens/PII | Data leak | Redact and use access-controlled storage |
| Failing to separate event/captured/recorded times | Builds wrong timeline | Record each milestone explicitly |
| Failing to link release/job IDs | Unknown which build was applied | Save change ID, version, and scope |
| 5xx drops after failover | Traffic may have shifted away or dropped | Measure source/destination, request count, business success |
| Deleting evidence contradicting hypothesis | Biased postmortem | Retain both supporting and refuting data |
| Links expire or TTL deletes traces | Cannot re-verify in postmortem | Check permissions, retention, permitted snapshots |
| Closing incident because rollback job completed | Users may still be failing | Verify synthetics, latency, SLIs, and backlog |

## 16. Hands-On Exercise: Building an Evidence Package for Login Errors

### 16.1. Hypothetical Facts

During an `auth-service` incident on 2026-10-14, the team receives:

~~~text
09:00 UTC | Deploy bot: config auth-service cfg-17 applied.
09:04 UTC | Dashboard: 5xx /login in region=sg increased.
09:07 UTC | Alert engine: 5xx alert fired.
09:09 UTC | IC: declared incident and assigned SRE + Auth SME.
09:11 UTC | Auth SME: "Some log lines show upstream timeout."
09:13 UTC | SRE: "I captured a screenshot using Last 15m."
09:15 UTC | IC: considering rollback cfg-17.
09:19 UTC | Auth Owner: rollback completed.
09:22 UTC | SRE: 5xx still elevated in the following window.
~~~

### 16.2. Tasks

1. Create at least six entries E01–E06: deployment, metric, alert, log, trace, and synthetic/business check; include ID, scope, owner, and source.
2. Explain why a `Last 15m` screenshot is insufficient for re-verification; add absolute range, query, timezone, unit, and capture timestamp.
3. Name at least two pieces of data needed to separate **failed requests** from **users unable to log in**.
4. Identify which statements are hypotheses only: "cfg-17 caused errors," "upstream is broken." Propose falsifying checks.
5. Record post-rollback effectiveness evidence at 09:22. Can `RESOLVED` be declared solely because the job finished at 09:19?
6. List what data should be retained if the log store only keeps 24 hours, respecting organizational permissions and retention.

### 16.3. Suggested Answer Key

| ID | Source | Purpose | Notes |
| --- | --- | --- | --- |
| E01 | Deploy system | Log cfg-17, scope, 09:00 UTC | Proves only that change occurred |
| E02 | Metrics/dashboard | Measure `/login` sg 5xx, baseline/during/after, denominator | Prompt gives no percentage; write UNCONFIRMED |
| E03 | Alert | Rule and triggered_at 09:07 UTC | Alert time is not automatically impact start |
| E04 | Logs | Timeouts/error types by route/version/time range | Pick samples, record total matches and limits |
| E05 | Tracing | Upstream timeout span; compare with successful requests | Need trace IDs, sampling, correlation |
| E06 | Synthetic/business | Login success rate and login flow check | Verify by region, timestamp, and permissions |
| E07 | Deploy rollback | Job cfg-17 → cfg-16, completed 09:19 UTC | Job complete differs from recovery |
| E08 | Post-rollback metric | 5xx still high in post-action window | Refuting evidence against "rollback fixes immediately" |

An incomplete E02 entry must reflect the truth accurately:

~~~yaml
incident_id: INC-EXERCISE-AUTH
evidence_id: E02
type: METRIC_QUERY
scope:
  service: auth-service
  region: sg
  route: /login
event_window_utc:
  from: UNCONFIRMED
  to: UNCONFIRMED
captured_at_utc: "2026-10-14T09:13:00Z"
query: NEEDS_EXACT_QUERY_SYNTAX
filter: NEEDS_CONFIRMED_ENV_VERSION_STATUS
value: UNCONFIRMED
numerator: UNCONFIRMED
denominator: UNCONFIRMED
source_ref: REPLACE_LAST_15M_WITH_ABSOLUTE_RANGE
snapshot_ref: STORE_IN_ACCESS_CONTROLLED_LOCATION
confidence: PROVISIONAL
limitations:
  - "Last 15m shifts depending on when the link is opened"
  - "Missing query, sample count, and fixed time range"
owner_role: On-call SRE
next_action: "Retrieve query, range, unit, and request volume"
~~~

Because the exercise facts contain **no exact 5xx figure**, do not fabricate a percentage or URL. `Captured_at=09:13` is only when captured, not when impact started. Per E08, rollback finished yet errors remain high; the IC must continue checking and coordinating—insufficient basis to declare recovery.

### 16.4. Self-Assessment

An exercise solution meets expectations when incoming responders can:

- Reopen the metric and verify the **exact same** window, scope, unit, and denominator.
- Correlate logs/traces via correlation IDs, understanding sampling and source limits.
- Distinguish deployment, alert, decision, execution, and verification outcome.
- Tell which evidence is merely reported, which is confirmed, and who added it.
- Avoid claiming root cause or recovery when measurements are insufficient.
- Locate access-controlled storage and know which evidence items are near expiration.

## 17. In-Incident Checklist

Before considering an evidence package complete, check:

- **Identity:** Incident ID, Evidence ID, question/symptom, source type, and owner are clear?
- **Timestamps:** Event window has date and UTC/offset; `captured_at` and `recorded_at` are separate?
- **Scope:** Environment, service, region, route, version/tenant, and labels are preserved?
- **Queries:** Syntax, datasource, panel variables, absolute time range, step, and aggregation suffice to re-run?
- **Measurements:** Rates include numerator/denominator, units, resolution, traffic volume, and no-data handling?
- **Charts:** Axes, legend, time range, timezone, source link, and change annotations are intact?
- **Logs:** Query, error type, sample size, total matches, sampling limits, and correlation IDs are stated?
- **Traces:** Trace/span IDs, version, errors/duration, sampling, and links to logs/metrics can be reopened?
- **Before/after:** Compared with identical measurements, verifying throughput and user journeys rather than just job status?
- **Uncertainty:** Hypotheses, refuting data, ingest lag, clock skew, and telemetry gaps are recorded?
- **Security:** No leaked secrets/PII; exports and links carry proper access permissions and retention?
- **Handoff:** Next responder can open sources, sees open items, and knows the next update milestone?
- **Postmortem:** Timeline, decision log, recovery checks, and postmortem all reference the same Evidence IDs?

**Remember:** **Having a chart screenshot does not mean having re-verifiable evidence.** Preserve measurement method, scope, timestamps, primary source, limitations, and access controls. When every query, chart, log, and trace ties back to a specific symptom and accountable owner, Incident Command can make fact-based decisions, confirm recovery with proof, communicate honestly, and learn through blameless postmortems as well as runbook and drill improvements.
