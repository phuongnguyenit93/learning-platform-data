# Running and Tuning Queries in Explore

## 1. Lesson objectives

In the **Explore and Drilldown** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, **Grafana Explore** is the workspace where engineers ask direct questions of their data before deciding to build a dashboard, create an alert, or deeply investigate an incident. Learners can use Explore to query **metrics** from Prometheus/compatible sources, search **logs** in Loki, and inspect **traces** via Tempo; each backend type has its own query editor and data structure.

After completing this lesson, learners will be able to:

1. Open Explore, select the right data source, and run their first query with a well-defined time range.
2. Switch between **Builder** and **Code** (when supported by the plugin), adjusting conditions, labels, aggregations, and filters step by step.
3. Use **time range**, **Run query**, **refresh**, **instant/range**, log limits, and appropriate query resolution.
4. Use **Split view** (if available) to compare queries or cross-reference two signals within the same time context.
5. Interpret results and handle **No data**, syntax errors, connection errors, or resource-heavy queries using **Query inspector** and backend checks.
6. Narrow down from an anomalous metric to related logs and traces, saving queries with enough context for colleagues to reproduce.

**Scope:** This lesson focuses on **running and tuning queries in Explore**. Panels, variables, transformations, signal correlations, permissions, and provisioning are referenced where they support incident root-cause analysis; designing dashboards or configuring individual features comes in subsequent steps.

> **Prerequisites:** Grafana has at least one working data source and your account has query permissions. Examples use **illustrative** metric, label, and service names. If your environment only has Prometheus self-scrape, practice the Prometheus branch; the Loki/Tempo sections only work when those backends **have ingested real logs/traces**. Without input data, Explore does not generate events on its own.

## 2. What is Explore and when should you use it?

On a dashboard, a panel typically answers a pre-designed question, such as “What is checkout's HTTP error rate over the last 30 minutes?”. In **Explore**, an investigator can change questions continuously: “Which route is seeing more errors?”, “Are there timeout logs at the same time?”, “Which span is bottlenecking slow traces?”.

| Explore component | Purpose | Common mistake |
|---|---|---|
| **Data source picker** | Select Prometheus, Loki, Tempo, or another source | Writing PromQL in Loki or LogQL in Prometheus |
| **Query editor** | Enter or construct a query expression | Guessing metric/label names from examples without checking real data |
| **Builder / Code** | Construct expressions via UI or write syntax directly when supported | Assuming every backend shares the same Builder style |
| **Time range** | Define the time window for evaluating data | Using `Last 5 minutes` to look for an incident from yesterday |
| **Run query / Refresh** | Submit the query and update results | Assuming changing a filter automatically executes the request |
| **Visualization / Table / Logs / Traces** | View results in the appropriate format | Confusing rate units, counters, or timestamps |
| **Split view** | Place two queries side by side for comparison | Comparing two panes with different time ranges or environments without noticing |
| **Query inspector** | View request, response, errors, and raw data when supported | Concluding the backend has no data based only on an empty panel |

An effective workflow cycle:

~~~mermaid
flowchart LR
    A[Formulate a specific question] --> B[Select data source and time range]
    B --> C[Run the simplest query]
    C --> D{Reliable result?}
    D -->|Not yet| E[Check labels, syntax, permissions,<br/>time range, and backend]
    E --> B
    D -->|Yes| F[Add one condition or<br/>one aggregation]
    F --> G[Cross-check logs / traces,<br/>record evidence]
~~~

Changing **one hypothesis or one main condition** per iteration lets you see exactly which filter causes data to disappear.

## 3. Preparation: confirming the right source and query capability

Before running complex expressions, verify:

- **Permissions:** your account can open Explore and query the intended data source; dashboard/folder permissions do not automatically grant backend access.
- **Source:** in **Connections → Data sources** (naming varies by version), the needed data source is configured with the right URL, TLS/auth, and UID.
- **Data:** Prometheus is scraping targets, Loki is ingesting logs, Tempo is ingesting traces; a successful Save & test only checks connectivity, not that `checkout` is emitting telemetry.
- **Time range:** know when the incident occurred, the timezone, and backend retention. Use explicit UTC ranges when collaborating across regions.
- **Actual labels:** metrics may use `job`, `service`, `service_name`, `namespace`, `status`, or `code` depending on instrumentation; never assume every system uses identical names.

### 3.1. Opening Explore

1. Log in to Grafana and open **Explore** from the navigation menu; UI layout or access may vary by version/role.
2. In the **Data source picker**, choose the source to inspect, e.g., `Prometheus Lab`.
3. Choose **Last 15 minutes** if checking fresh data; choose **Absolute time range** if investigating an incident with a known timestamp.
4. Open the query editor, enter the expression, and click **Run query** (or the equivalent action).
5. Check both **values** and **timestamps** in the results before adding filters.

**First checkpoint:** if Prometheus self-scrape is available, run:

~~~promql
up
~~~

`up=1` indicates the target's most recent scrape succeeded; `up=0` indicates a failed scrape. `No data` may mean no targets are configured, the wrong data source is selected, or the time range has no samples. For Loki/Tempo, verify using real logs/traces respectively.

## 4. Mastering time range, execution modes, and resolution

### 4.1. Relative and absolute time ranges

In Explore's time picker, common presets include **Last 5 minutes**, **Last 15 minutes**, **Last 1 hour**, **Last 6 hours**, or an absolute range.

| Case | Recommended choice | Reason |
|---|---|---|
| Checking whether a service is still emitting metrics | Last 15 minutes | Covers several scrape cycles to confirm active data |
| Ongoing incident, observing impact | Last 30 minutes or Last 1 hour | Shows baseline before and behavior during the anomaly |
| Incident ended at 14:20 UTC | Absolute range, e.g., 14:00–14:40 UTC | Data does not “drift” as current time advances |
| Looking up a known trace ID | Window bracketing when the trace was recorded | Narrows search scope and avoids wasted scans |

When dashboard/Explore uses Browser time, “14:20” may be local time; when sending a runbook to another team, write explicit timestamps like `2026-12-08T14:20:00Z`. **Changing display timezone** does not fix timestamps that were ingested incorrectly.

### 4.2. Instant queries vs. range queries in Prometheus

Given the same expression:

~~~promql
up{job="prometheus"}
~~~

- **Instant** evaluates at a single point in time, suited for asking “What state is the target in right now?”.
- **Range** evaluates across multiple timestamps over a window, suited for plotting `up` over time to spot when a target went DOWN.

A single point at the present moment and a historical time series do not mean the same thing. A target showing `up=1` **now** could still have been `up=0` 20 minutes earlier.

### 4.3. Step, interval, and refresh

For metrics, **step** is the spacing between evaluation timestamps of a range query; it differs from **scrape interval** (how often Prometheus collects raw samples). Grafana can calculate step from the time window width, display size, and Min interval/Max data points settings. Too large a step can hide short spikes, while too small a step over a very long range increases point counts and query cost.

When a query uses `rate()`, `[$__rate_interval]` (when supported by the Prometheus plugin) is often convenient because Grafana derives the rate window from the configured interval/scrape interval. `$__interval` is a macro for display resolution and is **not always appropriate** as a direct replacement for a `rate()` window.

**Refresh** re-runs the query periodically or manually; it does not force the backend to ingest more data. Avoid enabling a few-second auto-refresh on wide log queries, especially when multiple users query production backends simultaneously.

## 5. Prometheus: tuning PromQL from simple to targeted

Select a Prometheus-type data source in Explore. The editor may offer **Builder** to pick metrics, label filters, and operations, and **Code** to write PromQL directly. Where the toggle appears depends on the version. When unfamiliar with syntax, Builder helps prevent bracket mistakes; Code suits complex aggregations/math. When switching modes, always **verify the final expression**, because Builder may not represent every complex construct completely.

### 5.1. Level 1 — Inspect the raw metric

~~~promql
up
~~~

Run over **Last 15 minutes**. Inspect series legends/labels. If multiple instances exist, add a matcher to the expression:

~~~promql
up{job="prometheus"}
~~~

Adding `job="prometheus"` does not make Grafana “discover” a new job; it only selects series that **already carry** that label and value.

### 5.2. Level 2 — Filter by service and compute request rate

Assuming the application instruments a counter `http_requests_total` with label `service="checkout"`, query:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Meaning:

1. `http_requests_total` is a **counter** that increments with requests.
2. `{service="checkout"}` restricts series to matching labels.
3. `rate(...[5m])` estimates **requests per second**, handling counter resets; the 5-minute window smooths short fluctuations.
4. `sum(...)` sums all matching series into a service-wide rate.

This query only works if the example metric and label exist. If you do not know the exact label names, use the data source's autocomplete/metric browser, inspect actual metrics, or check with the instrumentation owner.

### 5.3. Level 3 — Group by dimensions to isolate error scope

~~~promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

This returns request rate grouped by `route`, **provided the real metric has that label**. If series count explodes because `route` contains dynamic IDs (e.g., `/orders/12345`), queries become heavy and unreadable; instrumentation should normalize routes such as `/orders/{id}`.

To find the 5xx request rate if the metric has a `status` label:

~~~promql
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
~~~

`=~"5.."` uses regex to match a 3-character string starting with 5, such as 500 or 503. Some systems use `code` or `status_code` instead of `status`. If the label name is wrong, results may be empty even though the app is genuinely failing.

### 5.4. Level 4 — Error ratio

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

The result is a **ratio from 0 to 1**, not a percentage already multiplied by 100. If the denominator has no data or is 0, the result can be empty/NaN; do not interpret `No data` as “0% error rate.” Configure appropriate visualization/units when promoting to a panel.

### 5.5. Changing the rate window

~~~promql
sum(rate(http_requests_total{service="checkout"}[1m]))
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**These are two independent queries**—run each line separately or in two separate query rows rather than pasting both as a single PromQL expression. A **1m** window reacts quickly but can be noisy, especially with long scrape intervals; **5m** smooths noise but reacts more slowly. With a 30-second scrape interval, a 1-minute window contains few samples; Grafana's `$__rate_interval` can be safer for multi-timescale dashboards.

**Remember:** changing a query can alter both **unit** and **meaning**. A raw counter, `rate` (requests/s), and error ratio (%) are three distinct quantities.

## 6. Loki: from label selectors to log content filters

Select a **Loki** data source in Explore. The query editor may let you pick labels and build filters, or switch to **Code** to write **LogQL**. Always start with a **narrow** selector before adding content conditions.

### 6.1. Level 1 — Select log streams

~~~logql
{service_name="checkout"}
~~~

This selects log streams carrying `service_name="checkout"`. It only matches if the ingest pipeline attaches that exact label; other setups may use `app`, `service`, `job`, `k8s_container_name`, etc.

Select a time range around the incident, such as **Last 30 minutes**, and set a moderate **log line limit** if the UI exposes one. The display limit caps **returned lines**, without deleting backend data.

### 6.2. Level 2 — Filter to suspect logs

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

`|= "ERROR"` filters lines containing the substring `ERROR`; substring matching is case-sensitive. If logs emit lowercase `error`, this expression will miss them. Use regex only when genuinely needed:

~~~logql
{service_name="checkout"} |~ "(?i)error|timeout"
~~~

`(?i)` enables case-insensitive matching where supported by regex. Regex can be costlier than label selection or plain substring matching; narrow the stream scope first.

### 6.3. Level 3 — Parse structured JSON logs

If a log line looks like:

~~~json
{"level":"error","service_name":"checkout","status":503,"trace_id":"4bf92f3577b34da6a3ce929d0e0e4736"}
~~~

You can try:

~~~logql
{service_name="checkout"} | json | level="error"
~~~

The `| json` pipeline extracts fields from the **JSON log body** for filtering. The extracted `level` field differs from stream labels indexed at ingest time. If logs are not valid JSON, check parse errors and choose an appropriate parser (e.g., `logfmt` for logfmt data); do not assume every field in the log body is an indexed label.

Once you find a `trace_id`, you can open the corresponding trace if Grafana has **derived fields / correlations** configured from Loki to Tempo. Otherwise, copy the trace ID and look it up in Tempo subject to permissions and data availability.

### 6.4. Level 4 — Aggregate error log counts over time

~~~logql
sum by (service_name) (
  count_over_time({service_name="checkout"} |= "ERROR" [5m])
)
~~~

This is a **LogQL metric query**: it counts matching log lines in each 5-minute window, then sums by service. The unit is **lines per window**, not requests/second. Avoid equating log count with failed requests: one request can emit multiple log lines or none at all.

### 6.5. Why does Explore show only a subset of logs?

Loki enforces limits on line/byte counts, query duration, retention, and result caps. When investigating:

- Narrow the **time range** and **label selector** before raising limits.
- Filter using available labels first, then add `|=`/`|~`/parsers; avoid overly broad selectors or regexes scanning all logs.
- Distinguish lines truncated by a limit from complete **No data**.
- Check **source timestamps** and ingest lag; logs appearing outside the expected window may result from wrong timezone parsing.

## 7. Tempo: finding and opening traces for investigation

Select a **Tempo** data source in Explore. Depending on version, the UI may support lookup by **Trace ID**, **Search** by attributes, or **TraceQL** in Code/Builder mode. A trace is not a counter series or log line: it is a collection of **spans** with start/end times, parent–child relationships, and attributes.

### 7.1. Opening a trace by a real ID

If a log contains a `trace_id`, choose **Trace ID** lookup, paste a valid ID, and run. Results can show the waterfall, service/operation, per-span latency, and error status.

If it returns **Trace not found**, check:

1. Was the ID truncated, padded with spaces, or copied from a span ID by mistake?
2. Is Grafana pointing to the right Tempo backend/tenant and does your account have query permissions?
3. Was the trace ingested and still within retention? Was it dropped by sampling or the collector?
4. Does the data link or correlation point to the **right data source UID**?

### 7.2. Searching traces with TraceQL

On Tempo versions supporting TraceQL, an example query by resource attribute is:

~~~traceql
{ resource.service.name = "checkout" }
~~~

This example returns results only if spans carry `service.name="checkout"` in the source's resource attribute schema. Narrow the time window, use the plugin's autocomplete/attribute browser (if available), and check result limits. You can add duration or span attribute conditions once you know the system's actual schema.

**When reading a trace:** look at where slow spans sit, service-to-service call chains, network/database wait times, and errored spans. A single trace does not necessarily represent all user traffic because sampling may apply; never use one trace alone to assert the error rate of an entire service.

### 7.3. Why choose Tempo and see no TraceQL option?

Search/TraceQL availability depends on Grafana version, Tempo version, backend configuration, permissions, and plugin UI. If only Trace ID lookup is available, you can still investigate from logs containing `trace_id`. **Do not assume the absence of a TraceQL tab means Grafana cannot view traces.**

## 8. Builder and Code: controlled query tuning

Builder is helpful for discovering metric names, labels, operators, field filters, or query structures supported by the plugin. Code lets you write full expressions and copy them verbatim into technical documentation.

| Need | Which to pick first? | How to verify |
|---|---|---|
| Metric/label names unknown | Builder, autocomplete, or data source browser | Inspect real metrics/labels before adding filters |
| PromQL with arithmetic/ratios/grouping | Code | Run sub-expressions individually, check units |
| Select Loki labels then filter a substring | Builder if supported | Switch to Code to inspect the generated selector and pipeline |
| Multi-condition TraceQL | Builder or Code depending on plugin | Verify syntax, attribute schema, and time window |
| Share a query for reproduction | Code/copy exact query | Include data source and time range |

**Incremental tuning principle:** run baseline query → add one label selector → re-run → add content filter/aggregation → re-run → compare results. If a step empties the result, step back to the expression right before it to test your hypothesis.

A Grafana expression using macros like `$__rate_interval` will not necessarily run verbatim in a standalone Prometheus UI; it is a Grafana-interpolated macro. Likewise, **dashboard variables** like `$service` may lack context in a standalone Explore session. When sharing a query to another tool, replace macros and variables with explicit values or use that tool's compatible syntax.

## 9. Split view: comparing while preserving context

Where supported by the UI, **Split view** divides Explore into two independent query panes. Learners can:

- Pick **the same Prometheus** on both sides to compare an expression before and after adding a filter.
- Pick **Prometheus on the left, Loki on the right** to correlate error spikes with logs in the same window.
- Pick **Loki on the left, Tempo on the right** to locate a trace ID and open its waterfall.

Example side-by-side comparison:

| Left: total requests/s | Right: HTTP 5xx requests/s |
|---|---|
| `sum(rate(http_requests_total{service="checkout"}[5m]))` | `sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))` |

Both panes must use **the same intended time range and backend/tenant**. If one side points to production and the other to staging, or `step` differs significantly, conclusions drawn from comparing the two charts can be wrong.

### 9.1. Steps

1. In Explore, configure the first query and run it successfully.
2. Select **Split** or **Split view** in your UI.
3. In the second pane, select the data source and run the comparison query.
4. Sync/align the **time range** across both panes; if the UI offers a time-sync toggle or shared picker, verify its state.
5. Hover at the same timestamp to inspect differences, then record the findings with UTC timestamps and verbatim queries.

If Split is unavailable in your current version/role, open two parallel Explore sessions/tabs and **set the exact same absolute range**. The goal is consistent comparison, regardless of button names.

## 10. From metric anomaly to logs and traces: drilldown workflow

Suppose `checkout` starts returning many HTTP 5xx responses at **2026-12-08T03:15:00Z**. This is an illustrative scenario; queries require metrics and labels that actually exist in your system.

### Step 1 — Confirm the spike with metrics

Select Prometheus, set the absolute range **03:05–03:25 UTC** on the same date, and run:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

Read the unit as error requests/second. Compare against total requests/second to tell whether errors rose in absolute rate or due to higher traffic. If a `route` label exists, break down by route to isolate hot spots.

### Step 2 — Open Loki in the same time window

In Split view or a new Explore pane, select Loki, keeping **03:05–03:25 UTC**:

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

If logs appear, expand error lines and inspect fields like `trace_id`, `route`, `status`, and `error_type`. If no logs appear, check log level, label selector, ingest lag, and retention; do not infer “no errors” solely from an empty query.

### Step 3 — Follow the trace in Tempo

When you have a trace ID from logs or a configured exemplar/correlation, select Tempo and look up the ID. Open the trace to inspect which span is slow or errored. If you do not yet have a trace ID, try TraceQL on the service attribute over the same window:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Attribute-based search returns a **set of candidate traces**. Cross-check timestamps, request attributes, and trace IDs before concluding which trace corresponds to a specific log line.

### Step 4 — Test the hypothesis direction

For example, 5xx metrics spike on the checkout payment route, logs repeatedly show `payment timeout`, and traces show the span calling the payment provider taking a long time. That gives **corroborating evidence** for a downstream bottleneck hypothesis; you still need to consider trace sampling, label names, retries, and dependency logs before concluding root cause.

~~~mermaid
flowchart TD
    M[Prometheus: 5xx rate or ratio rising] --> T[Lock UTC time range and service]
    T --> L[Loki: filter error logs]
    L --> I{Has trace_id?}
    I -->|Yes| P[Tempo: open trace by ID]
    I -->|No| S[TraceQL by service/time<br/>if supported by backend]
    S --> P
    P --> H[Cross-check spans, logs, and metrics<br/>evaluate hypothesis]
~~~

**Role of signal linking:** derived fields/correlations (Loki → Tempo), trace-to-logs, exemplars (metrics → trace), data links, or integrated plugins can shorten navigation. They require instrumentation sharing the same trace context, valid data source UIDs, link configuration, and permissions. When links are missing, Explore still supports **manual** correlation via timestamps, labels, and trace IDs.

## 11. Inspecting the actual request with Query inspector

When a query errors or returns unexpected results, open **Query inspector** or the **Inspect** option available for your Explore/panel version. It can show the sent request, response, execution time, data shape, stats, and error messages; displayed fields vary by plugin.

Check in order:

1. **Data source/UID**: was the request sent to Prometheus/Loki/Tempo in the right environment?
2. **Actual expression**: how were macros and variables interpolated? Are brackets missing, labels changed, or filters added?
3. **UTC start/end range**: does the query actually cover the incident timestamp?
4. **Step/interval/limit**: were point counts or log line counts capped by configuration?
5. **HTTP/permission**: are there `401`/`403`, `404`, `429`, timeout, or backend unavailable errors?
6. **Raw result**: did the backend return series/streams/traces that the visualization failed to render properly?

Do not share raw Query inspector dumps if requests/responses contain internal URLs, queries with sensitive data, or authentication details. When filing a ticket, extract only what is needed and redact secrets/tokens.

### 11.1. Distinguishing four result types

| Observation | Initial meaning | Next step |
|---|---|---|
| Series/logs/traces returned | Query and data source returned results | Check labels, units, time range, relevance |
| **No data** / empty result | Query matched nothing in the selected scope | Relax filters step by step, widen time range, check ingest |
| **Parse/query error** | Invalid syntax or operation unsupported by backend | Read message, run minimal expression, check plugin/query language |
| **Network/permission error** | Request failed to reach backend or was rejected | Check URL, TLS, token, RBAC, tenant, and query limits |

**No data does not equal “healthy system.”** Filtering logs with `|= "ERROR"` when the app only logs lowercase `error` produces an empty result even while errors are happening.

## 12. Keeping queries fast, safe, and reproducible

### 12.1. Performance tuning

- **Start narrow:** filter by service/namespace/tenant and specific time range before adding heavy expressions.
- **Metrics:** avoid grouping by high-cardinality labels like request ID, user ID, or raw URL; check step, range vector, `$__rate_interval`, and returned series count.
- **Logs:** put selective label selectors before `|=`, parsers, and regexes; cap line limits; avoid scanning days of production logs just to locate one line.
- **Traces:** prefer Trace ID when known; when searching with TraceQL, narrow time, service, duration/attributes, and result limits.
- **Refresh:** avoid aggressive auto-refresh on heavy queries; backend queries can hit rate limits or timeouts.
- **Permissions:** do not query broader data sources than authorized; understand multi-tenant policies and data source/backend query permissions.

### 12.2. Recording evidence so others can reproduce

A good incident note includes:

~~~text
Incident: checkout HTTP 5xx
Time range (UTC): 2026-12-08T03:05:00Z to 2026-12-08T03:25:00Z
Grafana source: Prometheus Main (metrics-main), Loki Main (logs-main)
PromQL: sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
LogQL: {service_name="checkout"} |= "ERROR"
Trace: actual trace ID if available, Tempo data source / tenant
Observations: record values, labels, log counts, timestamps, checks performed
~~~

The example above uses illustrative values. **Never** put passwords, tokens, or sensitive log content into public tickets. Full timestamps and queries let the next responder inspect the exact same dataset instead of guessing “around earlier.”

Once a query proves useful long-term, it can become a **dashboard panel** or the basis for an **alert rule** after verifying semantics, permissions, cardinality, and cost. Explore is for investigation; dashboards/alerting are for recurring monitoring.

## 13. Practice exercises

### Exercise A — Metrics: three refinements

In Explore with Prometheus:

1. Run `up` and identify existing target `job`/`instance` labels.
2. Filter to one job: `up{job="prometheus"}` if that job exists in your environment.
3. Toggle instant/range to compare current state against behavior over 15 minutes.

**Question:** Does `up=1` right now rule out the target having been DOWN 10 minutes ago? Why?

**Guidance:** no; an instant query reflects only the evaluation timestamp, while a range query shows history given sufficient samples/retention.

### Exercise B — Logs: from stream to filter

With Loki holding application logs:

1. Select a stream using a real service label in your system.
2. Add an error substring filter, noting log counts or which lines change.
3. Test changing letter case, then verify how regex works when needed.
4. Pick one log line and compare its UTC timestamp against the incident time.

**Question:** why can results become empty after adding `|= "ERROR"` even when the stream has logs?

**Guidance:** logs do not contain uppercase `ERROR`, label/time range is wrong, no errors occurred in that scope, or logs were filtered out by another condition.

### Exercise C — Split view and tracing

If all backends are available:

1. Select Prometheus on the left, Loki on the right, using the same time range.
2. Run HTTP 5xx rate and `ERROR` log filter for the service.
3. Find a log with a trace ID; look it up in Tempo or open it via an existing correlation.
4. Record at least one confirmed observation and one unproven hypothesis.

**Question:** if Tempo cannot find a trace, what should you check before concluding the request never happened?

**Guidance:** ID, time range, ingest/sampling, retention, correct data source/tenant, and permissions; a missing trace is not enough to disprove a request.

### Exercise D — Diagnosing No data

An engineer runs:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

Explore returns **No data**, while another panel shows total requests. Describe how to narrow down the cause in order.

**Guidance:** check same source/tenant/time range → test metric without filters → add `service` → inspect actual `status` label values → check whether 5xx series exist → confirm metric is a counter and rate window has enough samples. Do not randomly change dashboard timezone or raise refresh rate.

### Completion checklist

- [ ] Open Explore, choose the right data source, and run a simple query that returns data.
- [ ] Use relative/absolute time ranges and record UTC timestamps when sharing.
- [ ] Tune at least one PromQL query using labels, `rate`, and aggregation.
- [ ] Tune LogQL from label selector to content filter when Loki is available.
- [ ] Look up a trace ID or use TraceQL when Tempo supports it and traces exist.
- [ ] Compare two queries in Split view or two Explore sessions with matching time ranges.
- [ ] Distinguish No data, syntax errors, permission/network errors, and capped results.
- [ ] Record a query, data source, UTC time range, and observation for reproduction.

## 14. Official references

- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Explore query management](https://grafana.com/docs/grafana/latest/explore/query-management/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Loki — LogQL](https://grafana.com/docs/loki/latest/query/).
- [Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).

**Key takeaway:** an effective Explore session starts with **the right data source, the right time range, and a query simple enough to verify**. Every refinement must clarify a hypothesis; results are trustworthy only when you understand labels, units, limits, and the difference between “no data” and “query error.” From there, metrics, logs, and traces form a chain of evidence for incident analysis.
