# Getting Started with Drilldown Experiences for Metrics, Logs, Traces, or Profiles

> **Chapter:** Explore and Drilldown  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlations, permissions, and provisioning to analyze system incidents.

When a dashboard reports checkout is slow, operators often know **an anomaly exists** without yet knowing which metric name to query, which fields logs contain, which trace to inspect, or which code path is burning CPU. Grafana provides a suite of **Drilldown** experiences that start investigations through data selection, label filtering, attribute breakdowns, and visual exploration without needing to write PromQL, LogQL, or TraceQL upfront. When exact expressions are required, learners can pivot into **Explore**.

This lesson introduces the four experiences—**Metrics Drilldown**, **Logs Drilldown**, **Traces Drilldown**, and **Profiles Drilldown**—what each can answer, prerequisites for data to appear, how to correlate signals during an incident, and limitations to keep in mind before concluding root cause.

**Expected outcomes:** Learners select the right Drilldown experience for an operational question; filter and read data in each Drilldown; continue into Explore when precision queries are needed; distinguish investigating logs/traces/profiles from merely installing a Grafana app; and record evidence with consistent service, time range, labels, and trace IDs when moving across signals.

## 1. How does Drilldown differ from Explore and dashboards?

These three workflows in Grafana complement one another:

| Tool | Starting point | Best when | Typical output |
|---|---|---|---|
| **Dashboard** | Pre-designed panels and queries | Continuous tracking, spotting shifts against agreed metrics | System health overview, links into deeper investigation |
| **Drilldown** | Pick signal type, data source, time range, labels/attributes, then click to narrow | Exact metric names or query syntax are unknown; exploring patterns | Breakdowns, trends, log sets, trace lists, flame graphs... |
| **Explore** | Pick data source, write/edit queries, inspect results | Exact queries, complex conditions, or hypothesis verification are needed | PromQL, LogQL, TraceQL, detailed frames, queries ready for dashboards |

**Drilldown is not a single panel type.** It is a family of signal-specific exploration apps. Older names like *Explore Logs* have been renamed to *Logs Drilldown*. In supported releases, you can find them under **Drilldown → Metrics / Logs / Traces / Profiles**. Exact menu names, button placement, and sub-features vary by Grafana version, plugins, and Cloud vs. self-managed deployments.

An illustrative investigation flow:

~~~mermaid
flowchart TD
    A["Dashboard: checkout p95 rising"] --> B{"What do we need next?"}
    B -->|"Which numbers changed?"| M["Metrics Drilldown"]
    B -->|"Which events occurred?"| L["Logs Drilldown"]
    B -->|"Where is the request slow?"| T["Traces Drilldown"]
    B -->|"Which function burns CPU/heap?"| P["Profiles Drilldown"]
    M --> X["Explore: exact query"]
    L --> X
    T --> X
    P --> X
    X --> R["Evidence + hypotheses + next investigation steps"]
~~~

Branches do not have to follow one fixed order. If an error report already carries a `trace_id`, opening that trace first often saves time over hunting metrics from scratch. If only a CPU alert fired, starting in Metrics and moving to Profiles makes sense when you need function-level cost.

## 2. Four telemetry signals and their matching questions

| Signal | Core data | Matching backend | Drilldown experience | Typical question |
|---|---|---|---|---|
| **Metrics** | Numeric series with timestamp, metric name, and labels | Prometheus or compatible source | **Metrics Drilldown** | “Which service's traffic, errors, or CPU is shifting?” |
| **Logs** | Timestamped events, messages, labels, and fields | Loki | **Logs Drilldown** | “Were any timeout logs recorded right before errors appeared?” |
| **Traces** | Traces of multiple spans with service/operation, timing, and attributes | Tempo | **Traces Drilldown** | “Which dependency or span slowed the request down?” |
| **Profiles** | Execution/resource samples by function, call stack, and time | Pyroscope | **Profiles Drilldown** | “Which code path is consuming CPU or allocating memory?” |

**Metrics** excel at spotting trends but rarely identify individual requests. **Logs** record events emitted by the application, though log line count never automatically equals request count. **Traces** reveal paths and durations of instrumented requests; if sampling is active, not every request has a trace. **Profiles** focus on in-code resource usage and cannot replace business error data or full request traces.

### Correlated snapshot of an incident

Suppose checkout slows down between 10:15–10:25:

- Metrics: p95 request duration rises from ~200 ms to 1.2 s.
- Logs: `payment timeout` lines spike in the same window, carrying `trace_id`.
- Traces: a trace shows the span calling `payment` waiting 950 ms.
- Profiles: a flame graph may highlight a CPU-heavy function in checkout **if continuous profiling is collecting data**.

These are **illustrative outputs for learning methodology**. They do not automatically prove a single cause: you must align time ranges, service, environment, and trace IDs, and verify dependencies. Profiles might even show checkout has **no** CPU increase—pointing instead toward network waits or downstream dependencies rather than CPU optimization.

## 3. Preparing the environment and checking availability

Before opening Drilldown, check your **Grafana version**, deployment model (Grafana Cloud or self-managed), accessible data sources, and active telemetry ingestion.

| Experience | Required data conditions | Version/feature conditions to check |
|---|---|---|
| **Metrics Drilldown** | Prometheus-compatible data source with metrics and labels; proper scrape interval | Current self-managed docs require Grafana **11.6.x or later** |
| **Logs Drilldown** | Loki data source with log lines and suitable service/namespace labels | Built into newer releases; older releases may require plugin installation and older menu names |
| **Traces Drilldown** | Tempo with traces; **TraceQL metrics configured** for RED exploration from spans | Current self-managed docs specify **Grafana 13.2.0+, Tempo 2.6+**; older versions may need plugins or lack features |
| **Profiles Drilldown** | Pyroscope data source receiving real profiles from a profiler/collector | Current self-managed docs specify **Grafana 13.2.0+**; check plugin/feature availability on older versions |

**Version note:** Grafana documentation evolves alongside the product; guides for earlier releases describe Drilldown apps packaged or installed separately at different milestones. The table summarizes requirements **per current documentation**, which does not replace checking docs for your exact deployed release. On Grafana Cloud, many experiences come pre-installed, yet still require **ingested data** and proper access permissions.

### Initial checklist

1. Log in to Grafana and check whether the **Drilldown** menu and apps are visible.
2. Check your running Grafana version; consult matching release docs if an app is missing from the menu.
3. Choose the matching data source: Prometheus-compatible for Metrics, Loki for Logs, Tempo for Traces, Pyroscope for Profiles.
4. Try reading data in **Explore** if Drilldown appears empty: a passing “Save & test” only verifies connectivity, not telemetry presence in your time range.
5. Pick a **time range with known activity**; do not rely on “Last 5 minutes” if a test environment only emitted events yesterday.
6. Verify service and environment identifiers across sources. In practice, metrics may use `service`, logs `service_name`, traces `resource.service.name`, and profiles `service_name`; map them **explicitly** instead of assuming identical field names.

If Tempo/Pyroscope are absent or permissions are restricted, learners can complete Metrics/Logs steps and **clearly document missing data**. Never conclude “no traces” or “no CPU cost” just because an app is uninstalled or lacks ingestion.

## 4. Metrics Drilldown: exploring metrics via labels

**Goal:** Locate relevant metrics and identify which labels isolate a change before writing complex PromQL by hand.

### Workflow steps

1. Open **Drilldown → Metrics** (or from a Time series panel menu, choose the option to open in Metrics Drilldown if supported).
2. Under **Data source**, pick the right Prometheus source. Choose a time range containing data, starting around the incident window.
3. In filters, click **Add label** (or equivalent) to filter by `service="checkout"`, `environment="staging"`, or real labels in your dataset. Search metrics by keywords like `http`, `request`, or `cpu`.
4. Open a meaningful metric, inspect its chart, and switch to **Breakdown** to split by labels such as `instance`, `route`, or `status`. Compare lines/values to spot outliers.
5. Where available, inspect **Related metrics**, **Related logs**, and query details to pivot to other signals or understand underlying data.
6. When an exact calculation like error ratio or p95 is needed, open the chart in **Explore**, inspect the generated query, refine the PromQL, and verify output.

For example, to compare checkout and payment **traffic**, select the HTTP counter from service filters and inspect the breakdown. When pivoting to Explore, if the metric is counter `http_requests_total`:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",service=~"checkout|payment"}[$__rate_interval])
)
~~~

This example query relies on actual metric/label names; `$__rate_interval` is a Grafana variable for Prometheus rate queries and is not understood verbatim if pasted into a standalone Prometheus UI.

### Reading the right signal

| Observation | Safe interpretation |
|---|---|
| Raw counter metric climbs steadily | Often normal counter accumulation; compute `rate()` before concluding traffic grew |
| 5xx error chart rises | Check whether traffic and total requests rose proportionally; errors/s differs from error ratio |
| Metric disappears after filtering | Wrong label, no data in range, series cap, or missing permissions |
| Breakdown shows many instances | Focus on suspect instances/routes; avoid summing everything when isolating localized failures |
| Related logs do not appear | Logs may still exist; requires matching label correlation and Loki data source config |

Metrics Drilldown helps discover metrics without writing queries upfront, but does not define every business SLI automatically. Whenever an SLO requires an exact denominator, filter, histogram type, or label set, **verify with PromQL in Explore** before saving panels or alerts.

## 5. Logs Drilldown: from volume to event lines

**Goal:** Locate anomalous logs using **line volume over time**, labels, extracted fields, and **patterns**, then inspect concrete event records.

### Workflow steps

1. Open **Drilldown → Logs** and select a **Loki data source** with data.
2. Inspect overall log volume over time and across services. If a spike appears around 10:20, use the time picker or drag-select the window to zoom in.
3. Click **Show logs** for service `checkout` (or filter by your environment's actual service label).
4. In the **Logs** tab, filter strings like `timeout`, `connection refused`, or level `error` if supported by your data; read several lines around the anomaly.
5. Open **Log details** to inspect the raw message, labels, fields, and structured metadata. Look for `trace_id`, `request_id`, `deployment_version`, or other helpful attributes.
6. In **Labels** and **Fields** tabs, pick a label/field to see value distributions and apply filters. In **Patterns**, review recurring message templates to cut through noise.
7. When specialized conditions are needed, choose **Explore** from the panel menu (if available) to continue with LogQL.

Equivalent Explore example if Loki uses `service`:

~~~logql
{service="checkout",env="staging"} |= "timeout"
~~~

If logs are JSON with a `level` field:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

Label names and syntax must match live data. Text filtering `|= "timeout"` is case-sensitive; use parsed fields after `| json` only when log bodies are valid JSON. **A log line saying “error” does not automatically equal one failed HTTP request**, because a single request can emit multiple lines or none.

### Logs, Table, JSON, and Patterns

| View | Use when | Pitfall to avoid |
|---|---|---|
| **Logs** | Reading chronologically, hunting specific messages | Treating displayed line count as total request count |
| **Table** | Comparing columns like service, status, duration, and trace ID | Confusing parsed fields with indexed labels, or assuming identical support across versions |
| **JSON** | Inspecting JSON log structure and metadata | Assuming all raw logs are valid JSON |
| **Labels / Fields** | Spotting values dominating volume or behaving unusually | Turning high-cardinality fields into indexed Loki labels |
| **Patterns** | Grouping recurring templates to isolate error clusters | Overlooking rare yet critical errors simply because volume is low |

**No logs** can stem from a wrong time range, un-ingested source, differing service label, missing permissions, or broken log pipeline; verify before declaring the application error-free.

## 6. Traces Drilldown: from RED to specific spans and traces

**Goal:** Inspect **Rate, Errors, Duration (RED)** derived from Tempo traces, pinpoint problematic services/operations/attributes, and open traces to read span timing and order.

Traces Drilldown requires **Tempo and TraceQL metrics enabled** per version requirements. Having a Tempo data source or opening one trace in Explore **does not guarantee** Traces Drilldown's RED views will work.

### Workflow steps

1. Open **Drilldown → Traces** and select a configured Tempo data source.
2. Pick the starting scope: **Root spans** (top-level spans representing requests) or **All spans**; filter by groups like Server, Consumer, or Database calls if offered.
3. Choose **Rate**, **Errors**, or **Duration**:
   - **Rate:** span frequency in the selected scope, e.g., spans/second.
   - **Errors:** spans carrying error status according to instrumentation.
   - **Duration:** span duration distribution, heatmaps, and percentiles where supported.
4. Use **Breakdown** by `resource.service.name`, operation name, status, or other attributes. Use **Include/Exclude** filters to narrow down suspect services/operations.
5. Explore available tabs: Rate may include **Service structure**; Errors may include **Root cause errors**, **Exceptions**, and **Errored traces**; Duration may include **Root cause latency** and **Slow traces**.
6. Open a trace from the list to inspect the **waterfall/span tree**: parent–child hierarchy, duration, start times, error flags, and resource attributes.
7. If you already have a `trace_id` from logs, look up that exact trace ID rather than browsing random slow traces.

### Root spans and All spans do not share a denominator

Viewing Root spans yields a Rate close to instrumented request volume. Switching to All spans counts multiple spans per request, so **spans/second does not equal HTTP requests/second**. Sampling also affects trace statistics and Tempo-derived metrics. Always read **metric name, span kind, filters, time range, and RED support** before comparing against Prometheus.

Illustrative TraceQL in Explore when exact queries are needed:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

`resource.service.name` and `status = error` must exist in your traces. If an app does not set span error status properly, searching “error” can miss failures even when logs record them. Traces Drilldown provides visual filters; **Explore/TraceQL** remains necessary for complex correlations, structural trace conditions, or expressions beyond UI controls.

### How to read a slow trace

Suppose a trace has a checkout root span of 1,200 ms, a payment call span of 950 ms, and an inventory check span of 50 ms. That proves **this single request** spent most of its time in payment; it does not prove payment's CPU is saturated, because 950 ms could be network wait, queueing, or remote responses. Confirm by inspecting payment logs, metrics, and profiles if available.

## 7. Profiles Drilldown: finding cost at the function level

**Goal:** Once you know a service consumes heavy resources or responds slowly, trace which **functions and call stacks** consume CPU, allocate memory, or contend on profiler-supported resources.

Profiles Drilldown reads **profiling data from Pyroscope**. You cannot derive a flame graph from a Prometheus CPU gauge or a Tempo trace alone. Applications/agents must collect profiling data of the appropriate profile type (CPU, allocations, memory, mutex/block contention, etc., depending on language/runtime).

### Workflow steps

1. Open **Drilldown → Profiles**, pick the Pyroscope data source and a time range with profiles.
2. View the **service overview** or collected profile types, filtering by `service_name`/real labels.
3. Choose the profile type matching your question: **CPU** for sampled CPU time, **allocation/memory** for allocation or heap-retention paths, or another supported type.
4. Check **trends/spikes** over time and labels such as service, namespace, or instance/region.
5. Open the **Flame graph** to spot functions/call stacks consuming large shares. When available, use **Diff flame graph** to compare a baseline window against an incident window.
6. Select prominent frames/stacks and inspect code or context. If span profiles/trace links exist, jump to matching traces to confirm affected requests and services.

### How to read a flame graph

| Element | Practical meaning |
|---|---|
| **Each block** | An aggregated frame/function in the call stack |
| **Width** | Share of samples/resources attributed to that function/stack in the selected profile |
| **Vertical stacking** | Caller-to-callee stack relationship |
| **Diff flame graph** | Normalized share difference between two compared profiles |

**Never read horizontal order as a request timeline.** A flame graph is neither a per-request execution timeline nor a trace waterfall. In a CPU flame graph, a wide block reflects high sampled CPU share across samples; an allocation profile looks visually similar yet carries completely different units and semantics. **Check profile type and units before concluding.**

### Scenario example

Metrics show checkout CPU spiking for 20 minutes, Logs show few errors, and Traces show internal checkout processing taking longer. Open Profiles Drilldown, pick checkout's CPU profile, compare pre-deploy vs. post-deploy windows, and spot a serialization or parsing function widening in the **Diff flame graph**. That gives solid grounds for **a code-optimization hypothesis to validate with benchmarks or another measurement**.

Conversely, slow traces paired with flat CPU profiles are equally informative: the service is likely waiting on I/O or downstream calls. **Never force profiling to explain every latency incident.**

## 8. Moving across signals without losing context

Drilldown speeds up initial discovery, yet pivoting from metric to log, trace, and profile still depends on consistent instrumentation and configured correlations.

~~~mermaid
flowchart LR
    M["Metric: p95 spike"] -->|"same service + time range"| L["Logs: timeout + trace_id"]
    L -->|"real trace_id"| T["Tempo: trace waterfall"]
    T -->|"linked span profile"| P["Pyroscope: CPU / memory flame graph"]
    T -->|"trace attributes"| M
~~~

### Keys that must align

| Key | In Metrics | In Logs | In Traces | In Profiles |
|---|---|---|---|---|
| **Service** | Label like `service` | Label `service_name` or `app` | Resource attribute `service.name` | Label `service_name` or actual config |
| **Environment** | `env`/`environment` | Label/metadata | Resource attribute `deployment.environment.name` or equivalent | Environment label if collected |
| **Time** | Time series timestamp | Event timestamp | Span start time/duration | Profile collection window |
| **Correlation ID** | Optional exemplar holding trace ID | `trace_id` or equivalent field | Trace ID | Span/profile ID if integrated |

Exact names are dictated by your telemetry pipeline. **Never link services merely because names look similar**, and never assume switching Drilldown apps automatically carries over time ranges and filters everywhere. Whenever changing views, double-check time range, timezone, data source, service, and correlation ID.

### Common signal-linking paths

1. **Metrics → Logs:** look up logs for the service and time window of a p95 spike. Metrics Drilldown may surface Related logs if configured; otherwise open Logs Drilldown or Explore/Loki with matching filters.
2. **Logs → Traces:** when logs carry `trace_id` and data links/derived fields/correlations point to Tempo, you can open the trace directly. Missing fields or expired Tempo retention break the jump.
3. **Traces → Profiles:** requires span profiles or trace-to-profiles integration alongside Pyroscope/Tempo data; a trace ID alone cannot reconstruct a span's profile.
4. **Profiles → Traces:** where span profiles and span heatmaps are supported, you can inspect a span's flame graph or jump to its trace.
5. **Drilldown → Explore:** use **Explore** from a panel/menu when provided to inspect the underlying query, add custom conditions, or prepare a dashboard panel query.

Example LogQL showing the exact query once Logs Drilldown identifies the service and error phrase:

~~~logql
{service="checkout",env="staging"} |= "payment timeout"
~~~

Example PromQL computing error ratio from metrics rather than counting log lines:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[$__rate_interval]))
/
sum(rate(http_requests_total{service="checkout"}[$__rate_interval]))
~~~

Use these only when those exact metrics/labels exist; the ratio runs **0–1**, requiring Percent (0.0–1.0) in Grafana. Such expressions belong in **Explore** for verification; initial discovery in Drilldown does not require typing them.

## 9. When to move from Drilldown to Explore or a dashboard?

| Situation | Stay in Drilldown | Move to Explore | Save to dashboard |
|---|---|---|---|
| Unknown metric name | Browse by name, labels, breakdown | When exact PromQL is needed | Once metric and meaning are finalized |
| Inspecting logs at a timestamp | Use volume, labels, fields, patterns | When specific LogQL parsing, regex, or aggregations are needed | If a query pattern proves valuable long-term |
| Inspecting slow traces | Use RED, filters, and trace list | When complex TraceQL, ID lookup, or span-structure filters are needed | When tracking RED or supporting drill-through |
| Optimizing CPU/memory | Check profile types, flame graphs, and diffs | When exact source-level profiling queries are needed | When recurring profiling time series need tracking |
| Sharing a finding | Copy URL or bookmark/search if supported | Save reusable queries | Build panels with verified queries |

Drilldown supports **exploration**; dashboards support **tracking an already defined and validated concept**. Avoid turning every auto-generated chart into a permanent panel: verify metric names, units, resolution, labels, representativeness, and query cost first.

Depending on the app, **Add to Dashboard**, **Create alert**, bookmarks, or saved queries may appear subject to permissions and version. Before sharing a URL, verify it does not expose sensitive identifiers or filters; sharing a URL **does not grant data source query permissions** to recipients who lack them.

## 10. Cross-signal practice scenario: checkout is slow

**Illustrative context:** Between 10:15–10:30 on lab day, `checkout` shows rising p95, occasional error bumps, and requests touching `payment`. The lab has Grafana, Prometheus, Loki, and Tempo; Pyroscope is optional depending on available data. Goal: move from alert to **evidence** without forcing conclusions before inspecting data.

### Stage 1 — Metrics Drilldown: locate the anomalous region

1. Select the Prometheus data source and the event time window.
2. Locate HTTP duration, request, or CPU metrics matching real instrumentation.
3. Filter by service and environment; use Breakdown by route, instance, or status.
4. Record **metric name, unit, labels, and spike window**; never infer p95 from a raw counter.
5. If needed, open Explore and write PromQL to compute true p95/error ratio.

**Deliverable:** a verifiable statement, e.g., “checkout p95 rose during 10:18–10:24, concentrated on `/pay`” when confirmed by data.

### Stage 2 — Logs Drilldown: find events and correlation IDs

1. Open Logs Drilldown/Loki, keeping the incident window and matching service label.
2. Use volume/patterns to spot unusual log clusters; filter `timeout` or `error` appropriately.
3. Open meaningful log lines to capture timestamp, message, version, and `trace_id` if present.
4. Avoid equating error log counts with HTTP 5xx rates; cross-check Prometheus metrics if needed.

**Deliverable:** concrete log lines with timestamps, service, error message, and trace ID if present.

### Stage 3 — Traces Drilldown: find slow spans

1. Open Traces Drilldown/Tempo if trace-derived RED is available. Select Duration and break down by service/operation.
2. Intentionally check Root spans vs. All spans; filter checkout/payment over the matching window.
3. Open Slow traces or matching traces and read the span waterfall.
4. If you have a trace ID from logs, look it up directly to inspect **that exact request**.
5. Note which step took most time, span status, and sampling/retention limits.

**Deliverable:** a reproducible trace (valid ID or link) and findings grounded in real spans.

### Stage 4 — Profiles Drilldown: test CPU/code hypotheses

1. If Pyroscope holds CPU profiles in the incident window, select checkout and CPU profile type.
2. Inspect trends; compare normal vs. slow windows using flame graphs/diffs.
3. Record standout functions/call stacks and **units**; do not treat CPU samples as request duration.
4. If profiles are missing or signals point to network wait, state clearly **insufficient evidence to claim a code bottleneck**.

**Deliverable:** profile evidence or exact notes on missing instrumentation/profiles.

### Stage 5 — Synthesize a scoped conclusion

Summarize in a short table:

| Question | Observed evidence | Testable hypothesis |
|---|---|---|
| **When?** | Time range where p95 shifted in Metrics | Tied to a deployment or traffic surge |
| **Where?** | Service/operation labels in breakdowns and spans | Specific route or downstream service |
| **What happened?** | Timeout/error logs and trace ID | Payment wait time increased |
| **Where was time spent?** | Span tree and durations | I/O wait, queue, or CPU work |
| **Which code?** | CPU/memory profile if available | Function or call path to optimize |
| **What next?** | Cross-check dependency metrics, logs, profiles, deploy timeline | Verify root cause before changing production |

**Principle:** two signals spiking in the same minute only prove **temporal correlation**, not causation. Locate concrete requests/traces, compare against baseline, and re-verify after changes.

## 11. Common mistakes when starting with Drilldown

| Symptom | Causes to inspect | How to verify |
|---|---|---|
| Missing **Drilldown** menu or app | Unsupported Grafana/plugin version, self-managed mismatch, missing permissions | Check version, app/plugin list, release docs, and permissions |
| Metrics Drilldown misses metric seen in Explore | Search/filter mismatch, wrong Prometheus source, data source series cap | Clear filters, check time range, series limit, and metric name in Explore |
| Logs Drilldown shows no service | Loki has no data, different service label, wrong time range | Query Loki in Explore, verify real labels/fields, pick matching identifier label |
| Logs show volume but no Fields | Logs not JSON/logfmt, parser disabled, no structured metadata | Open log details, check parser and raw formatting |
| Traces Drilldown lacks RED | TraceQL metrics disabled in Tempo, unsupported version, no traces | Check Tempo/TraceQL metrics, data source, and look up trace ID in Explore |
| Traces appear in Explore but miss some requests | Sampling, retention, or narrower filter scope | Check sampling, time range, trace ID, and span attributes |
| Profiles Drilldown empty | Profiling not instrumented, no Pyroscope series, wrong profile type | Verify profile ingestion, profile type, service label, and retention |
| Clicking log → trace link fails | Missing `trace_id`, derived field/link, Tempo missing trace or expired TTL | Verify ID and TTL, data link config, Tempo query permissions |
| Service names mismatch across apps | Metrics/logs/traces/profiles use different labels/names | Document label mapping and verify time range/namespace |
| Flame graph looks “heavy” on one function | Misread profile type/unit or compared unequal loads | Check profile type, units, baseline, and total weight |
| Drilldown finds data yet dashboard shows No data | Dashboard uses different query, time range, variable, or data source | Open panel query in Explore, check labels, variables, and permissions |

Whenever unsure if a signal exists, **Explore with a minimal query** is your ground truth. Use `up` for Prometheus scrapes (not a promise of app health), a known stream selector for Loki, and a collector-delivered trace ID for Tempo. For profiles, verify Pyroscope and profile type directly instead of guessing from CPU metrics.

## 12. Comprehensive practice and completion criteria

### Practice A — Exploring without writing queries first

1. In **Metrics Drilldown**, choose a populated metric, filter by at least one label, and view Breakdown. Record 3 real metric/label names in your system.
2. In **Logs Drilldown**, filter a service and window, open a log line, read at least 2 fields and one pattern if available.
3. In **Traces Drilldown** (if prerequisites are met), pick Duration or Errors, filter by service, open a trace, and explain its spans. If RED is unavailable, note the missing Tempo version/setting.
4. In **Profiles Drilldown** (if prerequisites are met), pick a profile type, open the Flame graph, and identify one call stack. If Pyroscope is unavailable, describe what data would need ingesting.
5. Take at least one finding and click **Explore** (if supported) to inspect the live data query.

### Practice B — Following an incident

Pick an observed p95/CPU spike in your lab and record evidence across signals. If no live incident exists, use demo data that you **explicitly mark as simulated**; never write fabricated claims about production. Check:

- Timestamps and timezone per source.
- Service/environment mapped accurately despite differing field names.
- One metric and its unit; one specific log line; one trace if available; one profile if available.
- What is **observation**, what is **hypothesis**, and what additional evidence is needed.
- One transition to Explore or signal-to-signal link that actually opens.

### Rubric

| Criterion | Passing standard |
|---|---|
| Understands experiences | Picks Metrics/Logs/Traces/Profiles matching the question |
| Data readiness | Identifies backend and deployment prerequisites for each app |
| Filtering drilldown | Narrows service/time/labels without needing to hand-write queries first |
| Accurate reading | Distinguishes metric rates, log line counts, span rates, and profile samples |
| Cross-signal investigation | Verifies time range, labels, trace IDs, and real links |
| Timely Explore pivot | Writes/reads queries when exact conditions or calculations are needed |
| Scoped conclusions | States evidence, certainty level, and sampling/retention limits |
| Safe sharing | Shares links/data only within recipient permission boundaries |

### Self-check questions

1. A dashboard shows CPU climbing, yet you do not know the metric name. Why start in Metrics Drilldown?
2. Logs Drilldown shows 300 lines containing “timeout.” Can you assert 300 HTTP requests timed out? Why or why not?
3. Do Root spans and All spans yield identical Rate values? What changes?
4. Why does viewing traces in Explore not guarantee Traces Drilldown displays RED views?
5. A checkout CPU flame graph shows a wide function block. What must you verify before claiming it caused latency?
6. When should you pivot from Drilldown to Explore? Give a PromQL or LogQL example.
7. Metrics use `service`, logs use `service_name`, traces use `resource.service.name`. What is needed to correlate them?
8. When Logs Drilldown shows no data, why check permissions, labels, time range, and ingestion first?
9. Does a trace ID missing from Tempo prove the log wrote a fake ID? Which limits can cause this?
10. Why are two spikes occurring in the same minute insufficient to prove causation?

## 13. Takeaways for continuing your Grafana journey

- **Start with the question.** Metrics show how the system changed; Logs show recorded events; Traces show a request's path; Profiles show resource cost in code.
- **Drilldown accelerates discovery.** Pick source, time range, service, labels, and charts to narrow scope without memorizing query syntax first.
- **Explore ensures precision.** When needing aggregations, regexes, comparisons, TraceQL, or queries ready for panels, open the data in Explore.
- **Data and permissions determine availability.** A menu entry does not prove data is ingested; a missing menu may stem from version, plugin, or permissions.
- **Correlation needs shared keys.** Standardize service names, environments, timestamps, and trace/profile correlations to move across signals smoothly.
- **Base conclusions on evidence.** Account for sampling, retention, missing data, and differences across span rates, request rates, log lines, and CPU samples.

Skilled Grafana operators do not always start with complex queries. They can start in Metrics/Logs/Traces/Profiles Drilldown to spot leads, pivot to Explore to verify, and promote **validated queries and links** into dashboards for long-term operations.

### Official references

- [Grafana Docs — Drilldown](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/).
- [Grafana Docs — Metrics Drilldown: Get started](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/metrics/get-started/).
- [Grafana Docs — Metrics Drilldown: Drill down your metrics](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/metrics/drill-down-metrics/).
- [Grafana Docs — Logs Drilldown: Get started](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/get-started/).
- [Grafana Docs — Logs Drilldown: Labels and fields](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/labels-and-fields/).
- [Grafana Docs — Traces Drilldown: Access or install](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/traces/access/).
- [Grafana Docs — Traces Drilldown: Analyze tracing data](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/traces/investigate/analyze-tracing-data/).
- [Grafana Docs — Profiles Drilldown: Get started](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/profiles/get-started/).
- [Grafana Docs — Profiles Drilldown: Choose a view](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/profiles/choose-a-view/).
