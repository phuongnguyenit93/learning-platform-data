# Splitting the Screen to Compare Data Sources or Hypotheses

## 1. Context: why use Split View in Grafana Explore?

During incident analysis, engineers frequently need to ask two questions side by side: “Does the HTTP error spike coincide with timeout logs?” or “Is the checkout service failing because payment is slow or because a pod just restarted?”. Switching back and forth between multiple tabs makes it easy to drift on time ranges, data sources, and filters without noticing.

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to query and visualize **metrics** from Prometheus, **logs** from Loki, and **traces** from Tempo or compatible sources. **Explore Split View** lets you place two exploration contexts side by side to directly compare data or test independent hypotheses. It is an interactive investigation workflow; dashboards and provisioning remain responsible for persistent configuration, sharing, and long-term operations.

After this lesson, learners will be able to:

1. Open split-screen mode in Explore, choose two data sources, and run queries on each side.
2. Compare two queries against the same data source or two different signal types without conflating their meanings.
3. Control **time range, timezone, labels, variables, query step, units, and access permissions** so results remain comparable.
4. Place **two hypotheses side by side**, stating supporting, refuting, and missing evidence before drawing conclusions.
5. Move from metric anomalies to logs and traces while capturing a reproducible investigation record.

> **Principle:** two charts rising at the same timestamp only demonstrate **temporal correlation**. To claim a component caused an incident, you need additional evidence such as trace IDs, error spans, deployment changes, business logs, or checks ruling out alternative hypotheses.

## 2. What is Split View and how does it differ from two queries in one panel?

In **Explore**, each side of Split View is an independent query context where you can select a data source, enter a query, inspect results, and use options supported by your running version. It is designed for **interactive comparison**: the same metric across two environments, metrics compared against logs, or two ways of filtering a dataset.

~~~mermaid
flowchart LR
    O[Investigator] --> E[Grafana Explore: Split View]
    E --> L[Left pane: hypothesis A]
    E --> R[Right pane: hypothesis B]
    L --> P[Data source / query / time range]
    R --> Q[Data source / query / time range]
    P --> X[Results and evidence A]
    Q --> Y[Results and evidence B]
    X --> C[Compare under equivalent conditions]
    Y --> C
    C --> D[Keep, refute, or expand hypothesis]
~~~

| Approach | Best when | Limitations to remember |
|---|---|---|
| **Explore Split View** | Two queries or two data sources need side-by-side inspection | Time sync behavior and controls can vary by version; must verify. |
| **Multiple A/B queries in one panel** | Plotting multiple series on one chart, supporting math/transforms | Differences in units, result formats, or data sources can make overlays confusing. |
| **Two panels on a dashboard** | Need a stable report layout for long-term use | Extra editing/saving overhead; less agile when testing many hypotheses rapidly. |
| **Two browser tabs** | Need two monitors or separate sessions | Easy to drift on time range, environment, account, or data source selection. |

**Splitting the screen does not automatically make both sides equivalent.** One side might be viewing `Last 15 minutes` while the other shows `Last 1 hour`; one side might point to production and the other to staging. If your Grafana version has a time-sync toggle between panes, check its state. If not, enter the exact same **absolute time range** on both sides and record the evidence.

## 3. Preparing data and a “comparison contract”

For consistent practice, use an **illustrative** scenario: the `checkout` service in `staging` sees an HTTP 5xx spike around **2026-12-08 10:00 (Asia/Ho_Chi_Minh)**, equivalent to **2026-12-08 03:00 UTC**. The team has Prometheus, Loki, and Tempo; the required labels **should only be used if the real system emits them**.

| Source | Illustrative data | Minimum condition to test |
|---|---|---|
| Prometheus | Counter `http_requests_total` with labels `service`, `environment`, `status`; `status` holds HTTP code | Queryable with at least a few samples before/after the incident. |
| Loki | Log stream with labels `service_name`, `environment`; JSON body contains `level`, `message`, `trace_id` | Logs are within retention and carry accurate timestamps. |
| Tempo | Traces with resource attribute `service.name` and request spans | Tempo ingests/retains traces in the investigation window and account has query permission. |
| Deployment evidence (if available) | Rollout, restart, or config change timestamps | Reliable source for cross-checking, not guessed from chart shapes. |

**Not every system uses these label names.** An exporter might use `http_status`, `code`, or `status_code` instead of `status`. A Loki pipeline might use `service` instead of `service_name`. Before running example queries, check the label list or run a raw query returning real data.

### Comparison contract

Before treating two results as evidence for the same incident, align these properties:

| Property | Must match or document differences |
|---|---|
| **Environment and scope** | Production/staging, tenant, cluster, namespace, service, and pod/instance filters. |
| **Time range** | Ideally identical absolute `from` and `to`; state timezone. |
| **Data source** | Name and **data source UID**, organization, endpoint, and query permissions; do not rely only on display name. |
| **Measurement semantics** | Counter/rate/gauge, log line count, duration/span; do not compare as if sharing one unit. |
| **Resolution** | Scrape interval, query step, range selector, log timestamp precision, time bucket. |
| **Variable selection** | Is the Explore query using the dashboard variable value or did it have to be replaced with a literal? |
| **Result state** | Results present, No data, query error, permission error, missing telemetry, or late-arriving data. |

**Identical time ranges do not guarantee identical event timestamps.** Prometheus typically timestamps samples at scrape time; logs use event timestamps or agent ingestion timestamps; traces use span start/end times. Expect reasonable timing offsets across signals.

## 4. How to open and use split-screen mode

Button labels and menu locations may vary across Grafana OSS, Enterprise, and Cloud. The conceptual workflow stays consistent:

1. Open **Grafana → Explore** from the navigation menu. Select the right organization and data source for the first pane.
2. Choose the time range and timezone. In our example, choose the absolute range **2026-12-08 02:55:00Z → 03:10:00Z** (equivalent to **09:55 → 10:10 UTC+07**).
3. Enter and run a **simple query known to have data** on the first side, such as `up` or a valid metric/log selector.
4. Use **Split / Split view** in Explore to open the second pane alongside it. Select the data source for the second side; it can be the same type or a different one.
5. Check the **sync time range** option if your version provides one. If both panes still maintain independent time pickers, set the same absolute range manually.
6. Enter the second query, run it, and observe the data. Change one variable or filter at a time, then compare intentional changes.
7. When drilling down into logs or traces, open the specific line/span and save the timestamp and `trace_id` so you can return to the same evidence. If navigation alters one pane's state, restore the recorded query and time range.
8. Finish by recording the queries and selections from **both sides**; close Split View via its button/menu without assuming temporary changes were saved as a dashboard.

> **Note:** some Grafana versions offer a copy-query action or open-in-split-view option. When available, this helps keep the baseline query identical before changing a single condition. Confirm exact button names and behavior on your actual version.

### Practical tips

- **Run each pane's query independently** before comparing: an empty pane caused by a data source error is not evidence against a hypothesis.
- **Label hypotheses A and B explicitly** in your notes, e.g., “A: HTTP errors after rollout” and “B: payment timeout.”
- **Freeze the time range** when comparing two hypotheses; widen the range intentionally when checking for precursors before the incident.
- **Keep the template query**, changing only the filter under test. Changing multiple conditions simultaneously makes it hard to isolate each variable's impact.
- If a small screen compresses both charts, inspect the results table, Query Inspector, or switch to a wider window; do not draw conclusions from squished chart shapes.

## 5. Comparing two queries from the same data source

The first pattern isolates a hypothesis by holding the source, time range, and metric type constant while changing only a filter or aggregation.

### 5.1. Prometheus example: 5xx errors vs. total requests

**Left pane — error requests per second:**

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      status=~"5.."
    }[5m]
  )
)
~~~

**Right pane — total requests per second:**

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="staging"
    }[5m]
  )
)
~~~

Use the same Prometheus data source, same time range, and same `[5m]`. Both charts share the unit **requests/second**; to estimate error ratio, add a semantically accurate division query:

~~~promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout",
    environment="staging"
  }[5m])),
  1e-9
)
~~~

Using `clamp_min` prevents division by zero in this example, but when **there is no traffic or data is missing**, a displayed ratio near 0 does not mean the service is healthy. You still must inspect total requests and scrape status.

**Questions to ask:**

- Did 5xx errors rise because **total traffic rose**, or because **the error rate genuinely increased**?
- Do both queries filter the same `service`, `environment`, cluster, and related labels?
- Are there enough samples in the `[5m]` window? Were there counter resets or missed scrapes?
- Could a short error burst be smoothed out by `[5m]`? If you change the window, record the change.

### 5.2. Same Prometheus example: per-pod hypothesis

**Left pane — errors per pod:**

~~~promql
sum by (pod) (
  rate(http_requests_total{
    service="checkout",
    environment="staging",
    status=~"5.."
  }[5m])
)
~~~

**Right pane — requests per pod:**

~~~promql
sum by (pod) (
  rate(http_requests_total{
    service="checkout",
    environment="staging"
  }[5m])
)
~~~

If the real metric **lacks a `pod` label**, `sum by (pod)` may collapse everything into an unlabeled series. Verify actual labels with a simple query and adjust the label name. Do not conclude “every pod fails equally” from a chart whose grouping label was absent.

**Hypothesis:** one pod receives more traffic than others, or only one pod has an abnormal error rate. From both sides you can pick a suspect pod to inspect in logs/traces; this alone is not yet root-cause proof.

### 5.3. Comparing two conditions in Loki

**Left pane — all checkout error logs:**

~~~logql
{service_name="checkout", environment="staging"} | json | level="error"
~~~

**Right pane — logs containing the timeout keyword in the same stream:**

~~~logql
{service_name="checkout", environment="staging"} | json | message=~".*timeout.*"
~~~

The second filter searches the `message` field after JSON parsing. If the real field is `msg` or entries are not JSON, adjust the query accordingly. These two sets can **overlap**: a single `level=error` log may also contain `timeout`. **Do not add the two line counts** to infer total errors, as that double-counts overlapping entries.

When reading logs, note the sort direction (newest first vs. oldest first). To reconstruct sequence, switch to oldest-first if supported, or sort manually by recorded timestamps. Backend ingestion order is not necessarily event generation order.

## 6. Comparing across data sources: metrics on the left, logs on the right

This is a classic pattern when investigating an error spike: metrics provide **quantification**, while logs provide **context**.

### 6.1. Configuring both sides

| Pane | Data source | Question | Example query |
|---|---|---|---|
| Left | Prometheus | When did checkout errors rise? | `sum(rate(http_requests_total{service="checkout",environment="staging",status=~"5.."}[5m]))` |
| Right | Loki | Over the same period, what errors did checkout log? | `{service_name="checkout",environment="staging"} | json | level="error"` |

Copyable queries:

**PromQL — left pane:**

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  status=~"5.."
}[5m]))
~~~

**LogQL — right pane:**

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
~~~

### 6.2. Reading results with accurate semantics

- **PromQL `rate()`** estimates error rate per second from counter samples in `[5m]`. It does not surface individual requests.
- **LogQL** returns log records provided the pipeline actually shipped them, with intact labels and retention. One request can emit many log lines or zero lines; log count **does not equal** failed request count.
- A metric spike near `03:00Z` alongside timeout logs within a few minutes is **correlational evidence**. It does not prove timeouts caused 5xx without trace/ID correlation or other verification.
- If Loki returns no logs, check ingestion, time range, labels, parsers, pipeline sampling, and permissions before rejecting the hypothesis.

### 6.3. When to widen the time range

An incident might begin with a slow dependency at **02:57Z**, while metrics only rise visibly at **03:00Z** due to scraping, the `rate()` window, and traffic volume. To determine what happened first, widen **both sides** to `02:50Z → 03:15Z` and log the adjustment. Never widen only one pane and compare differences as if both covered the same window.

## 7. Comparing logs with traces to validate hypotheses

Loki provides log lines, while Tempo provides execution durations and span context. Split View is useful with error logs on the left and related trace queries/views on the right.

### 7.1. Left pane: find logs with a trace ID

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
| trace_id=~"[0-9a-f]{32}"
~~~

This expression assumes logs have a 32-character hex `trace_id` field in JSON. If your system logs `traceId`, uppercase hex, or structured metadata, adjust the parser and filter accordingly. Start without the `trace_id` condition first to inspect raw log data.

### 7.2. Right pane: query traces

If the Tempo data source and TraceQL version support it, search traces by service:

~~~traceql
{ resource.service.name = "checkout" }
~~~

To **verify a specific request**, take the trace ID from a log line and use Tempo's **Trace ID** lookup in Explore, or follow a log-to-trace link if derived fields/correlations are configured. Avoid writing TraceQL syntax unsupported by your Tempo version. Standard OpenTelemetry trace IDs are **32 hex characters**; for instance, `c9e0a6028b8442dab4de84995b3ad1f2` is illustrative only and does not exist in your system.

### 7.3. Evidence to cross-check inside a trace

1. Does resource `service.name` match `checkout` or expected downstream services?
2. When does the root span start/end, and does it align closely with the log timestamp?
3. Which span is marked as errored, and does it carry `http.response.status_code`, `error.type`, or timeout events?
4. Is there a downstream span for `payment` or a database? Does its duration explain the latency?
5. Could the trace be missing spans due to sampling, instrumentation gaps, or retention?
6. Do the log and trace share the **exact same trace ID**, or merely the same service around a similar time?

If a log has a trace ID yet the Tempo pane is empty, try direct ID lookup and check data source UID, time range, permissions, and retention before concluding the trace does not exist. Navigation controls and whether both panes remain visible after opening a trace can vary by Grafana version.

## 8. Comparing two hypotheses: a controlled method

Suppose checkout experiences an elevated error rate. The team forms two hypotheses:

- **H1:** `payment` dependency timeouts cause checkout to return HTTP 5xx.
- **H2:** checkout pods are restarting, causing requests to fail during rollouts/restarts.

Each hypothesis needs **predictable observations**, **refuting evidence**, and **verified data prerequisites**.

| Aspect | H1: payment timeout | H2: pod restart |
|---|---|---|
| Prediction | Logs show payment timeouts; traces show slow/errored payment spans near 5xx requests | Pod restart timestamps align with error burst; logs show restarts/connection resets or target drops |
| Panes to use | Checkout/payment error logs in Loki on left; Tempo trace with payment call on right | Prometheus 5xx rate on left; restart metrics or operational data on right |
| Strong supporting evidence | Same trace ID links 5xx response to payment timeout span with matching timing | Specific restart occurred before or during error window on the same pod, matching logs/availability |
| Refuting evidence | Multiple failed traces do not call payment; payment spans are fast and succeeded | Zero restarts across the checked window with complete operational telemetry |
| Uncertainties | Trace sampling, logs missing `trace_id`, uninstrumented downstream | Missing restart metrics, scrape gaps, renamed pods, or stale metrics |

### 8.1. Testing H1 in Split View

**Left pane — checkout errors in Loki:**

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
~~~

**Right pane — payment timeout logs in the same window, if that stream exists:**

~~~logql
{service_name="payment", environment="staging"}
|= "timeout"
~~~

Results may show payment timeouts and checkout errors occurring around the same time. **Pick a known checkout request**, grab its `trace_id`, and inspect it in Tempo to verify the dependency span. Two streams with concurrent logs but **different trace IDs** are not enough to prove payment caused this request's failure.

### 8.2. Testing H2 in Split View

**Left pane — checkout error rate from Prometheus:**

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  status=~"5.."
}[5m]))
~~~

**Right pane — checkout container restarts over the 15 minutes preceding each evaluation point** (only run if kube-state-metrics and this metric exist):

~~~promql
sum by (pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",
    container="checkout"
  }[15m])
)
~~~

Here `namespace="shop"` is illustrative; replace it with the real namespace. `increase()` estimates counts from samples and can return non-integers; use it to spot restart signals over a window rather than treating it as an exact per-event log. This metric may be absent if kube-state-metrics is not installed. No series ≠ no restarts.

If reliable deployment records exist (events or operational logs), add rollout timestamps to check **chronological order**. With multiple pods, correlate by exact pod name/UID and lifetime; newly created pods can shift metric series.

### 8.3. Decision table after comparison

| Observation | Careful conclusion |
|---|---|
| Checkout errors and payment timeout logs coincide | **Supports H1**, need trace ID and spans for higher confidence. |
| Restarts near the error burst and pod disconnect logs | **Supports H2**, need to prove the affected pods served failed traffic. |
| Both payment timeouts and restarts appear together | Both hypotheses may be simultaneously true or causally linked; investigate further. |
| No restart metric seen, but target scrapes dropped | **Insufficient evidence to refute H2.** |
| Timeout logs exist, but errored traces do not call payment | H1 is weaker for those inspected traces; evaluate trace sample representativeness. |
| Metrics rise, but both Loki and Tempo have no data | Investigate telemetry pipeline health before concluding root cause. |

To guard against confirmation bias, actively look for **refuting evidence** for each hypothesis rather than only collecting examples that fit your initial hunch.

## 9. Comparing staging vs. production or before/after a change

### 9.1. Two environments

Running the same query logic against two different data sources helps uncover environment-specific configuration differences. For example:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
~~~

Run this on a staging Prometheus data source (left pane) and a production Prometheus data source (right pane), **only if both genuinely share the same metric schema and you have access permissions**. Keep the same absolute range for comparison. Then inspect differences in service version, traffic volume, label cardinality, scrape interval, and pod count.

**Never use absolute error counts to compare a low-traffic environment against a high-traffic environment.** You can compare error ratios, latency distributions, or relative increases against appropriate baselines; even then, differing traffic patterns limit what you can conclude.

### 9.2. Before and after a rollout

Splitting two panes to view the same metric across two **different** time ranges is an intentional before/after comparison. In that case, do not try to sync both sides to the same clock window. Document clearly:

- Left pane: `before`, exact absolute range.
- Right pane: `after`, exact absolute range.
- Same query, same labels, same window duration, same units.
- Whether traffic/workload volume is comparable and whether other variables changed concurrently.

Seeing a higher post-rollout error rate is **temporal correlation with the change**; proving the rollout caused the errors requires rollback/canary testing, new error logs, config diffs, or traces.

## 10. Time, ordering, and resolution: the biggest sources of confusion

### 10.1. Synced time ranges do not synchronize timestamp semantics

~~~text
UTC
02:59:58.200  Checkout starts request (trace start)
03:00:00.100  Payment timeout (span end/log event time)
03:00:01.000  Checkout returns HTTP 500 (log event time)
03:00:15.000  Prometheus scrapes updated counter (sample time)
03:01:00.000  Operator opens Explore (query time)
~~~

This is a **simulated timeline**, not data collected from a live system. If metrics rise at `03:00:15` while logs record `03:00:01`, that is completely normal; Prometheus scraped after the failure occurred.

### 10.2. Settings to keep consistent when cross-checking

| Factor | How to verify | Common mistake |
|---|---|---|
| Time range | Record absolute `from/to` on each pane | One side `Last 15m`, the other `Last 1h`. |
| Timezone | Check UTC vs. local time | Same instant displayed shifted by 7 hours. |
| Prometheus `[5m]` and query step | Inspect range selector, step/Min step, scrape interval | Comparing a 1-minute rate against a 10-minute rate as if same resolution. |
| Log timestamps | Check timestamp metadata and display sort order | Mistaking ingestion time for event time. |
| Trace start/end | Check duration and clock skew | Treating span row order as strict causal sequence. |
| Data source retention | Check whether each source still retains data for that window | Empty pane interpreted as zero events. |
| Units | Check req/s, request count, ms, seconds, log lines | Comparing visual line height across different units on Y-axes. |

**Do not assert causality by drawing a straight line from a metric chart peak to a log line.** Use timestamps, trace IDs, matching labels, business context, and deployment chronology.

### 10.3. Variables when moving from a dashboard to Explore

If starting from a dashboard with `$service` or `$environment`, verify when opening Explore:

- Was the query interpolated to concrete values or does it still contain variable syntax?
- Were URL parameters and filter conditions carried over completely?
- For multi-value variables, did `=~` matchers and escaping preserve semantics?
- When opening a second pane, do its data source and query target the intended environment?

Never assume standalone Explore shares the same variable set and selections as a dashboard. When needed, replace variables with **verified literals** for comparison and record those values for reproduction. For example:

~~~promql
# Dashboard query using variables, meaningful only after proper interpolation:
http_requests_total{service=~"${service:regex}"}

# Verification query in Explore with a fixed literal:
http_requests_total{service="checkout"}
~~~

Never copy a dashboard query containing Grafana variables/macros into a raw backend UI expecting the backend to understand Grafana interpolation.

## 11. Verifying with Query Inspector and raw data

When two panes contradict each other, inspect each pane independently before drawing conclusions about the system:

1. **Data source:** correct name, UID, organization, and permissions.
2. **Query:** actual expression after Grafana/plugin processing; watch `refId` when multiple queries exist.
3. **Request options:** `from/to`, query step, range/instant mode, line limit, log direction.
4. **Response:** HTTP status, parser error, rate limit, timeout, No data, or returned series.
5. **Raw data:** labels and values in table/frames; do timestamps and units make sense?
6. **Display mode:** time series/logs/table, sorting, panel-specific processing, and point caps.

The exact location of **Query Inspector** or Stats/Data/JSON tabs varies by version; the core goal is examining requests, responses, and raw data rather than trusting chart shapes alone. A Query Inspector may display the query model and intermediate request rather than guaranteeing the final text executed by the backend; distinguish layers when macros/plugins transform queries further.

### Never turn “No data” into “no errors”

| Symptom | Diagnostic check |
|---|---|
| Pane A has series, pane B shows `No data` | Does B have the same time range/labels? Is the data source receiving telemetry? |
| Prometheus `up = 0` or missing series | Scrape failure, target down, wrong selector, or stale series? |
| Loki has no error logs | Are raw logs present? Does `| json` parse `level`? Are logs outside retention? |
| Tempo search by service is empty | Is there a known trace ID to open directly? Search lag or sampling? |
| Query returns 401/403 | Identity, role, data source permissions, and backend auth match? |
| One side plots unexpectedly many lines | Did the query drop/keep labels differently, or is `All` too broad? |

Only when you have evidence that collection is **complete, the query is valid, and no matching records exist** does the absence of an event carry weight against a hypothesis. When data is missing, the conclusion must remain **undetermined**.

## 12. Controlled investigation: recording template for every Split View session

Instead of writing “saw two charts spike together,” use a verifiable template:

~~~text
Incident ID:
Investigation time:
Grafana version / organization / user role:
Symptom to explain:
Absolute time range / timezone:
Time range sync status (if available):
Hypothesis H1:
  Left pane - data source UID / query / time range:
  Right pane - data source UID / query / time range:
  Observed results / labels / units:
  Supporting evidence:
  Refuting evidence:
  Unverified data conditions:
Hypothesis H2:
  Left pane - data source UID / query / time range:
  Right pane - data source UID / query / time range:
  Observed results / labels / units:
  Supporting evidence:
  Refuting evidence:
  Unverified data conditions:
Checked Trace IDs / log timestamps:
Conclusion: SUPPORTED / REFUTED / INSUFFICIENT EVIDENCE
Next verification step:
~~~

If permitted, you can save the Explore link or share a dashboard/panel reproducing the observation conditions. Before sharing URLs and screenshots, scrub sensitive details: queries, labels, trace IDs, tenants, internal URLs, tokens, cookies, and log payloads. Permissions on data sources and folders/dashboards still govern what recipients can see; links do not grant new access.

## 13. Scenario-based lab: checkout errors after a change

### 13.1. Illustrative input evidence

You receive the following evidence (UTC):

| Source | Timestamp | Observation |
|---|---|---|
| Deployment log | `02:57:00` | Rollout of a new checkout version began. |
| Loki checkout | `03:00:01` | Error log `payment request timed out`; trace ID `c9e0a6028b8442dab4de84995b3ad1f2`. |
| Tempo | `02:59:59.800 → 03:00:01.100` | Trace shows payment span taking 1.2 seconds and marked as error. |
| Prometheus | `03:00:15` | HTTP 5xx counter first increases at the sample following the log timestamp. |
| Kube-state-metrics | `02:57 → 03:10` | Container restart metric available to check, **result unknown**. |

All facts above are **simulated to practice methodology**, not claims about any learner's actual environment.

### 13.2. Part A — Comparing metrics with logs

- Left pane uses the PromQL 5xx rate query from Section 6.
- Right pane uses the LogQL checkout error query from Section 6.
- Select `02:55:00Z → 03:10:00Z` on both panes.
- Identify when errors rose, record series count and timestamp of at least one error log.
- Explain why metrics can rise at a later sample than logs.

**Expected learning outcome:** distinguish sample time from event time; never compare log counts against request counts as the same unit.

### 13.3. Part B — Comparing two hypotheses

- Test H1: left pane keeps checkout error logs; right pane searches payment timeout logs, then take a trace ID to verify in Tempo.
- Test H2: left pane displays HTTP 5xx rate; right pane displays container restart metrics (only if kube-state-metrics has data).
- For each hypothesis, record **one supporting observation**, **one potentially refuting check**, and **one missing piece of evidence**.
- If both H1 and H2 show signals, state how to separate them: trace individual requests, compare affected pods, and align rollout timestamps with restart events.

**Guidance:** a trace linking a checkout failure to a payment timeout span **supports H1** for the inspected request. It does not prove all 5xx errors came from payment. If restarts occurred near the error window, **H2 may still hold concurrently**; check affected pods and sample representativeness. If restart metrics are absent, do not deduce H2 is false.

### 13.4. Part C — Verifying data and reproducibility

Intentionally switch one pane to `Last 1 hour` while keeping the other on an absolute range. Note why the comparison is no longer fair. Then restore matching time ranges, open Query Inspector, and save both actual queries. Try replacing `service="checkout"` with a service guaranteed to have no data: the resulting No data reflects **that query condition**, not system health.

At the end of the lab, learners should submit:

1. Two query pairs used for H1 and H2, with data source UIDs and time ranges.
2. An evidence table labeled **observation / inference / unverified items**.
3. Inspected trace IDs or reasons traces were unavailable.
4. A scoped conclusion, e.g., “In request with trace ID X, the payment span failed prior to the HTTP 500 response; H1 is supported for this request. Sample is insufficient to generalize to all 5xx responses.”

## 14. Common mistakes when using Split View

| Symptom | Possible cause | How to fix |
|---|---|---|
| Two charts look shifted in time | Different time ranges/timezones, scrape vs. event time, clock skew | Record absolute timestamps; verify source timestamps and time sync. |
| Same query yields different results | Different data source instances, labels, tenants, versions, or permissions | Check UID, endpoint, org, time range, query options. |
| Changing a filter on the right changes series count drastically | Multi-value/All, regex, or non-equivalent filters | Compare interpolated queries and returned labels. |
| Loki pane returns logs, Prometheus pane is empty | Different metric name, missed scrapes, wrong query step/window | Check `up`, metric list, raw counter, and interval. |
| Tempo pane finds no traces | Sampling, ingest delay, retention, different TraceQL version, permissions | Look up a known trace ID directly; check backend and range. |
| Logs display newest-first and learner reads timeline backwards | Log sort direction differs from timeline | Note sort order and reconstruct sequence by timestamp. |
| Two line shapes look similar despite different units | req/s vs. log count vs. ms | Record units; never compare Y-axis heights directly. |
| Using dashboard variable leaves Explore query empty | Variable not carried into Explore or interpolated differently | Inspect actual query; substitute verified literals. |
| Split View runs slowly | Two heavy queries, overly broad `All`, long time range | Narrow scope, reduce cardinality, shorten range, inspect Stats. |
| Shared link opens different data | Missing `from/to`, permissions, UID, or changed variables | Save queries, absolute timestamps, permissions, and test from target account. |

## 15. Checklist before adding a hypothesis to an incident report

- [ ] Both sides use the intended **data source UID**, environment, and comparable label sets.
- [ ] Absolute `from/to` and **timezone** recorded; time sync state verified if available.
- [ ] Distinguished **counter/rate, log entry, and trace/span** along with their units.
- [ ] Checked scrape interval, query step/range selector, and data resolution.
- [ ] Confirmed variable values, filters, regexes, and actual interpolated queries.
- [ ] Both panes executed cleanly; query/permission errors were not mistaken for No data.
- [ ] Opened Query Inspector or raw data to verify labels and timestamps.
- [ ] Found at least one **trace ID or request identifier** when concluding about the same transaction.
- [ ] For each hypothesis, documented supporting evidence, refuting evidence, and unverified conditions.
- [ ] Accounted for sampling, ingest delay, retention, clock skew, and missing signals.
- [ ] Report states the scope of the conclusion and avoids asserting causation from concurrent peaks alone.
- [ ] Shared links/screenshots scrubbed of sensitive data while preserving reproduction details.

## 16. References

These official sources are useful for checking UI and syntax details of your **running Grafana, Prometheus, Loki, and Tempo versions**:

- Grafana Explore: https://grafana.com/docs/grafana/latest/visualizations/explore/
- Grafana Explore Inspector: https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/
- Grafana Prometheus data source and query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana Loki data source and LogQL: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Prometheus query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Loki LogQL: https://grafana.com/docs/loki/latest/query/
- Tempo TraceQL: https://grafana.com/docs/tempo/latest/traceql/

Documentation on the `latest` branch may describe menus or features newer than your deployed release. Always record exact versions, data source plugins, user permissions, and query conditions when applying guidance in production.
