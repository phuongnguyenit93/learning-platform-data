# Using Short Descriptions to Explain Formulas and Interpretation Limits

## 1. Lesson Objectives

In the **Interface Design** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. A dashboard must not only **display accurate numbers**; it must also help viewers **understand how a number is calculated, which target it applies to, and what cannot be concluded from it**.

A panel showing “Error rate: 2%” can lead readers to believe that 2% of customers experienced failures. Yet the query might be counting *HTTP 5xx responses*, computed over *a subset of routes*, within a *5-minute window*, from *scraped instances*. If the panel does not explain this, two people can interpret the exact same number in two different ways.

This lesson focuses on the **panel Description** and concise annotations accompanying the title, subtitle, legend, and runbook link. These descriptions help readers understand a chart right during monitoring without having to open the query editor or long documentation.

After this lesson, learners can:

1. Explain why a panel needs a formula and interpretation-limit description even when its title is clear.
2. Apply the concise description framework: **What is measured → How it is calculated → Scope/unit → Caveats**.
3. Distinguish a PromQL formula from the business meaning that the formula *actually* measures.
4. Accurately describe counter rates, error ratios, percentiles, utilization, log counts, and TraceQL metrics.
5. Distinguish dashboard time range, query calculation window, and Stat panel reduction.
6. Clarify aggregation, labels, dashboard variables, and data sources to avoid confusing host, service, request, and user.
7. State caveats arising from sampling, scraping, retention, missing data, histogram buckets, logging volume, and instrumentation.
8. Configure Description as a tooltip or subtitle and test it with real viewers.
9. Write descriptions short enough for the UI while linking to a runbook or metric documentation when needed.
10. Review dashboards before sharing to avoid misleading presentation or exposing sensitive data.

> **Scope:** Grafana menus and options may vary by version. Examples use hypothetical metrics and labels such as `service`, `route`, and `status`; always verify the actual schema before applying.

## 2. Short Descriptions Are Part of Correctness

Dashboard viewers frequently scan across many panels, switch environments or time ranges, and share screenshots in incident response channels. In that context:

- **Title** states the question: “Checkout — HTTP 5xx ratio”.
- **Value/visualization** shows the result and trend.
- **Description** states precisely where the result is computed from, by which rules, and which caveats apply.
- **Panel link/runbook** leads to detailed instructions or verification queries.

Without a description, a mathematically correct formula can still lead to an incorrect operational conclusion.

### 2.1. Common Interpretation Errors

| Panel Displays | Viewer May Misread | What Needs Explaining |
|---|---|---|
| “Error rate 2%” | 2% of users failed to purchase | Counting HTTP 5xx responses or failed requests? Are retries included? |
| “p95 latency 800 ms” | 95% of customers waited under 800 ms | Histogram at which endpoint? Gateway or end-to-end? |
| “CPU 90%” | Node is overloaded and definitely causing slowness | 90% logical CPU time by which formula? Is there queue/PSI? |
| “Logs: 3,000” | 3,000 failed requests | Log entries may have multiple lines/request, sampling, or ingest gaps |
| “Trace error rate” | Error ratio across all traffic | TraceQL metrics only compute over stored spans, which may be sampled |

### 2.2. Observation vs. Inference

~~~text
Observation: 1.7% of HTTP responses returned 5xx over 5 minutes.
Inference needing verification: 1.7% of users were affected.
~~~

A single user may send multiple requests, retry, or hit errors on only one endpoint. The description must state clearly **what is observed**, without turning hypotheses into guaranteed conclusions.

## 3. A Four-Part Formula for a Useful Description

A panel description should answer in order:

1. **What is measured?** The quantity or event being counted/computed.
2. **How is it calculated?** Numerator/denominator, function, aggregation, and calculation window.
3. **Scope and unit?** Service/route/environment, per-host or cluster-wide, percent or requests/second.
4. **Caveats?** Missing data, sampling, definition of “error”, approximate percentile, or unproven causality.

Suggested template:

> **Measures:** [quantity]. **Calculation:** [formula in plain words, window]. **Scope:** [subject/group], [unit]. **Caveat:** [key limitation].

It is not always necessary to show raw PromQL code in the tooltip; **clear plain-language phrasing** is usually more important. The full query still lives in the panel editor and can link to a runbook/query specification.

### 3.1. Compact Version for Dense Dashboards

| Component | Example for HTTP 5xx Ratio |
|---|---|
| Title | Checkout — HTTP 5xx (%) |
| Description | 5xx responses ÷ all HTTP responses × 100; rate over a 5-minute window across selected instances. Not customer failure rate; without traffic, the ratio is undefined. |
| Unit | Percent (0–100) |
| Link | Runbook “Investigating HTTP 5xx Spikes” |

This is only two sentences yet clearly states what the metric measures and its main caveat. If the title already contains the unit, there is no need to repeat the exact metric name in the first sentence.

### 3.2. How Long Should a Description Be?

- One to three short sentences, typically concise enough to scan quickly (roughly 30–80 words).
- Highlight one primary caveat rather than listing every theoretical edge case.
- If multiple critical caveats exist, keep the primary one in Description and link to detailed documentation.
- Use consistent terminology: “requests”, “responses”, “spans”, “log entries”, and “hosts” are not interchangeable.
- Write for the audience: SREs need windows/aggregation; stakeholders need customer impact distinguished from technical failures.

## 4. Where to Put Description in Grafana

According to Grafana documentation, **Panel options → Description** lets you add explanatory text to a panel. The description can appear as a **tooltip** in the panel corner; when **As subtitle** is enabled, the content renders directly beneath the title in supported versions.

### 4.1. Step-by-Step Setup

1. Open the dashboard, select a panel, and enter **Edit**.
2. In the panel editor, locate **Panel options**.
3. Set a concise **Title** indicating target and quantity.
4. Enter **Description** in one to three sentences using the four-part framework.
5. If the information must always be visible, enable **As subtitle** (or equivalent option for your version); if only needed on demand, keep it as a tooltip.
6. Check **Standard options → Unit**, **Decimals**, **Min/Max**, and **Overrides** so displayed values match the description.
7. **Save** the dashboard, reopen using a Viewer account to verify tooltip/subtitle rendering and link permissions.

Grafana supports GitHub Flavored Markdown in Description, but small tooltips work best with short text, light **bolding**, or a single link. Avoid inserting wide tables, large images, or raw logs.

### 4.2. When to Use Subtitle

| Case | Suitable Presentation |
|---|---|
| Misleading warning: “Not % of customers” | Subtitle so it is immediately visible |
| Simple formula explanation that rarely changes | Default tooltip |
| Incident coordination dashboard where caveat must stay visible | Subtitle with one short sentence |
| Multi-branch formula with many assumptions | Summary tooltip + runbook link |
| Critical No data condition | Subtitle or visible note |

Overly long subtitles take space away from the chart. Check the panel on both desktop widths and smaller screens so text does not crowd out the data.

### 4.3. Variable Interpolation in Description

Description supports dashboard variables and some dashboard-scoped built-in variables. Grafana documentation notes that **query-scoped** built-in variables such as `$__interval` and `$__interval_ms` are not available in Description. Do not write phrasing that implies it always interpolates the actual query step.

Example description:

~~~text
Counts failed requests for service $service in environment $environment.
Computed from time series matching the current dashboard variables.
~~~

Verify text when a variable is multi-value/All; the All option label does not necessarily express the actual scope accurately. Do not put emails, tokens, customer names, or arbitrary user-supplied values into titles/descriptions.

## 5. Translating PromQL into Plain-Language Explanations

Description readers should not have to parse PromQL syntax to understand the formula. Translate expressions into a clear sentence.

| PromQL | Accurate Plain-Language Phrasing |
|---|---|
| `rate(counter[5m])` | Average per-second rate of increase of the counter over 5-minute samples; handles counter resets |
| `increase(counter[15m])` | Estimated increase over 15 minutes from a counter that may reset |
| `sum by (service) (...)` | Sums series per service, dropping other dimensions |
| `avg by (instance) (...)` | Averages series per instance |
| `histogram_quantile(0.95, ...)` | Estimated p95 percentile from histogram buckets, not exact per-request measurements |
| `max_over_time(gauge[1h])` | Maximum gauge value over one hour |
| `$__rate_interval` | Adaptive rate window chosen by Grafana based on scrape interval and query context |
| `$__interval` | Query grouping/resolution step, not automatically the rate window |

### 5.1. Two Commonly Confused Time Intervals

The dashboard is viewing **Last 6 hours**, while the query is:

~~~promql
rate(http_requests_total[5m])
~~~

Grafana displays a time series spanning 6 hours; **each point** is calculated from the counter over a 5-minute window ending at that timestamp. Do not describe this as “request rate calculated over the entire 6 hours”.

If using `[$__rate_interval]`, the rate window can change when zooming or when scrape interval/configuration changes. In Description, write “dynamic Grafana rate window” instead of claiming a fixed “5 minutes”.

### 5.2. Aggregation Must Specify the Target

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

~~~promql
sum by (instance) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

The first query returns **a single total value** across matching checkout series; the second returns **one series per instance**. Both might be called “Request rate” yet have different scopes. Title/Description must clarify the difference.

### 5.3. Distinguishing Counter, Gauge, Percentile, and Ratio

- **Counter:** cumulative increment; use rate/increase rather than raw total to read speed.
- **Gauge:** instantaneous value like memory available; do not apply rate as with a request counter.
- **Percentile:** describes the distribution of observations, not the failed request percentage.
- **Ratio:** requires a clear denominator from the same population as the numerator.
- **Score:** must state normalization method and threshold meaning; do not call it % unless accurate.

## 6. Example 1 — HTTP 5xx Error Ratio

Assume the exporter emits counter `http_requests_total` with labels `service` and `status`. Checkout 5xx ratio query:

~~~promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
~~~

### 6.1. Explaining the Formula

- **Numerator:** rate of HTTP 5xx responses/second over 5 minutes.
- **Denominator:** rate of all HTTP responses/second for the same service over 5 minutes.
- **Operation:** divide numerator by denominator, multiply by 100.
- **Unit:** %, range 0–100 if data and instrumentation are consistent.
- **Population:** counted HTTP responses, not necessarily unique users or orders.

**Title:** Checkout — HTTP 5xx (%)

**Description:**

> 5xx responses ÷ all HTTP responses × 100; calculated from checkout 5-minute counter rates. Not customer failure rate; missing traffic or missing samples make the ratio undefined.

**Visualization:** Time series or Stat. **Unit:** Percent (0–100).

### 6.2. Key Caveats

1. One user may generate multiple responses, retries, or call multiple endpoints.
2. HTTP 4xx is excluded from the numerator; “error” needs an agreed team definition.
3. If both app and proxy record the same request, a combined counter can double-count.
4. Instances failing scrapes may drop out of the result.
5. Traffic = 0 makes the ratio undefined; do not automatically turn No data/NaN into 0% errors.
6. When the 5xx counter series is absent due to zero errors, the query may return No data if the numerator is missing; verify semantics before calling it 0%.

Place **request rate** alongside error ratio and add **scrape health**. If you need customer failure rate, design a metric around customer/session population rather than just renaming the panel.

## 7. Example 2 — p95 Latency from Histogram

Panel displaying p95 latency of checkout HTTP requests by route:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
~~~

### 7.1. Interpretation

- **Measures:** latency observations belonging to the HTTP request histogram.
- **Calculation:** estimated 95th percentile from histogram buckets over 5 minutes.
- **Grouping:** one series per route.
- **Unit:** seconds if duration metric is in seconds; Grafana can format as ms.
- **Caveats:** depends on bucket boundaries, instrumentation quality, and observation count.

**Title:** Checkout — p95 request duration by route

**Description:**

> Estimated p95 duration from checkout histogram buckets by route using a 5-minute rate; time unit. Results depend on bucket boundaries and request volume, especially unstable at low traffic; not end-to-end user latency if measured only on the server.

### 7.2. Claims to Avoid

- “95% of users had good latency” when the metric counts requests rather than users.
- “Exact p95” when using classic histogram bucket interpolation.
- “Service is not slow” merely because the average is low.
- “p95 across all routes” if the chart groups by route or filters routes.

If the panel uses a native histogram or summary, formulas and caveats differ; Description must reflect the actual metric.

### 7.3. Percentile Differs from Percent

p95 = 0.82 seconds is not 95%. It is the **threshold value at the 95th percentile**, in seconds. Do not select Unit Percent for p95 duration.

## 8. Example 3 — CPU and Memory: Utilization Is Not Saturation

### 8.1. CPU Non-Idle Percentage

~~~promql
100 * (
  1 -
  avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
~~~

This query calculates the percentage of CPU time in non-idle modes, averaged across logical CPUs per instance. On Linux it **includes** time accounted to iowait or steal, meaning not all non-idle time is compute execution.

**Description:**

> CPU non-idle = 100 × (1 − idle CPU time rate), averaged across logical CPUs per instance over 5 minutes. Includes non-idle modes such as iowait/steal; does not prove CPU saturation without queue, PSI, or throttling data.

If you want compute busy CPU excluding iowait/steal, adjust the formula and **update the title/description** accordingly.

### 8.2. Memory Available vs. Memory Used

~~~promql
100 * (
  1 -
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
~~~

**Description:**

> Memory used estimate = 100 × (1 − MemAvailable/MemTotal) on Linux host; unit %. MemAvailable accounts for reclaimable memory, so it differs from MemTotal − MemFree; does not directly reflect a single container's RAM limit.

For Kubernetes workloads, supplement with container working set/limits and OOM/pressure; host memory used should not be renamed “Pod RAM usage”.

### 8.3. Disk Busy vs. Disk Full

~~~promql
100 * rate(node_disk_io_time_seconds_total[5m])
~~~

**Description:**

> Disk busy time (%): share of time with I/O per device statistics, computed from counter over 5 minutes. Not % of filesystem capacity used; on multi-queue/NVMe devices, read alongside I/O latency and queue depth.

“Disk usage (%)” is too ambiguous. Refine the title to **Filesystem capacity used (%)** or **Disk I/O busy time (%)**.

## 9. Example 4 — Describing Logs/LogQL Results

Grafana Logs and Loki charts can count events or log entries. However, **a log entry is not equivalent to a request**.

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"checkout|payment"} |= "ERROR" [5m]
  )
)
~~~

**Title:** Error log entries (5m) by service

**Description:**

> Number of log lines containing string ERROR in the last 5 minutes, summed by service_name from Loki. This counts ingested log entries, not failed requests; one request can emit multiple lines or none.

### 9.1. Accurate Caveats to State

- Text filter `|= "ERROR"` searches a literal substring, not a standard severity across all sources.
- Log shipping may be delayed, dropped, or rate-limited.
- Retention and time range limit which lines remain searchable.
- Sampling and log templates can make an incident produce entry counts different from request counts.
- Label `service_name` may be missing; the query only counts streams matching the selector.

If using a JSON parser and filtering `level="error"`, state “level error per parsed field”, do not call it HTTP 5xx. If ingestion covers only a subset of instances, the description must note that scope.

## 10. Example 5 — Describing TraceQL Metrics

TraceQL metrics in Tempo can aggregate spans into rates, counts, or quantiles at query time. Example:

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
| quantile_over_time(span:duration, .95)
~~~

**Title:** Checkout server span duration p95

**Description:**

> p95 duration of checkout server spans stored in Tempo, computed via TraceQL metrics for the current query window/step. Measures retained spans only; may not represent all requests if tracing is sampled or lacks instrumentation.

### 10.1. Span Differs from Request

One request can emit many internal/client spans; `{} | rate()` is **span rate**, not request rate. Even when filtering `span:kind = server`, verify instrumentation creates server spans representative of requests before interpreting.

### 10.2. Sampling and Retention

Head/tail sampling can alter the population; p95 from stored traces can differ from p95 measured via Prometheus request histograms. Trace retention bounds available data; you cannot claim “no failed requests” if traces expired or were never ingested.

### 10.3. When Placed Beside a Prometheus Panel

If panel A pulls p95 from a Prometheus histogram while panel B pulls p95 from Tempo spans, title and Description must state source/population clearly. The two numbers do not have to match, especially when tracing is sampled.

## 11. Variables, Transformations, and Expressions Change Number Meaning

Description must reflect **every transformation before rendering**, not just the initial query.

### 11.1. Variables Change Population

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[5m])
)
~~~

When selecting All services, the query returns multiple series grouped by service. If `by (service)` is omitted, the result may be one combined sum of all selected services. Description should say “per selected service” or “sum of selected services”, avoiding vague wording like “service requests”.

Multi-value/All variables can widen scope unexpectedly. Mixing staging and production in an aggregate can mask an incident happening in one environment only; explicitly clarify environment and filtering policy.

### 11.2. Transformations

A panel may pull from two queries A and B, then use transformations to join, add field from calculation, reduce, or filter. If the displayed value is `A/B×100` while Description only mentions “A”, the description is wrong.

~~~text
Query A: failed requests count
Query B: total requests
Transformation: A / B * 100
Reduction: Last non-null
Visualization: Stat
~~~

**Description:**

> Error ratio = A/B × 100 over requests from the same population; Stat shows the last non-null value after transformation. Without a valid denominator, 0% errors cannot be concluded.

When joining A/B, ensure both queries have compatible timestamps, labels, population, and units. If join/matching diverges, verify using **Inspect → Data**.

### 11.3. Expressions and Recording Rules

When using Grafana expressions or Prometheus recording rules, the true formula may sit outside the immediately visible panel query. Description should name the derived metric and link to its definition source:

~~~text
SLI availability = good_requests / eligible_requests × 100.
Details on eligibility, exclusions, and window: Runbook SLI-Checkout.
~~~

You do not need to copy full recording rules into Description, but you must identify owner, version, and where to inspect the definition.

## 12. Time Range, Step, Reduction, and No Data

These factors easily produce syntactically valid numbers that are operationally misleading.

### 12.1. Three Time Layers

| Layer | Example | What to Understand? |
|---|---|---|
| Dashboard time range | Last 6 hours | Historical span being observed |
| Query range/window | `rate(counter[5m])` | Each point uses 5 minutes of data |
| Query resolution/step | 1m | Spacing between two chart points |

Last 6 hours does not mean each point is computed over 6 hours. A 1-minute step does not turn a 5-minute rate window into a 1-minute rate window.

### 12.2. Stat Reduction

Stat can show **Last**, **Last non-null**, **Mean**, **Max**, **Min**, or another reducer depending on configuration. Reducers give different results:

- **Last:** value of the final point when data is present.
- **Last non-null:** final non-null value in the returned dataset, which may be older than now.
- **Mean:** average of returned query points, not necessarily the request-population weighted mean.
- **Max:** maximum value among returned points, not p95/p99.

Description for Stat must specify “current”, “highest in 1 hour”, or “average of points”, while checking staleness. Do not label something “current” if the reducer can pick an old value without the viewer realizing it.

### 12.3. Max Data Points and Min Interval

Grafana provides **Max data points** and **Min interval** in query options. These affect point count and query resolution, potentially smoothing charts or hiding brief spikes. Do not describe “every 1-second sample” if panel/downsampling only renders one point per minute.

### 12.4. No Data, Null, Zero, and Stale

| Displayed | Possible Meaning | Must Not Conclude |
|---|---|---|
| 0 | Query returned number 0 | “All telemetry is working” |
| No data | No valid series/points | “No errors” |
| Null/gap | Dropped samples, no match, uncomputable | “Actual value is 0” |
| NaN/Inf | Division by 0 or non-finite result | “0%” or “100%” without inspection |
| Old Last non-null | Value before telemetry stopped | “Current state is unchanged” |

If using value mappings to turn No data into “Healthy” or 0, separate telemetry health guarantees would be required; generally avoid doing so.

## 13. Design Principles for Fast-Reading Descriptions

### 13.1. Write in Priority Order

1. **Metric definition:** first sentence.
2. **Population and window:** prevent scope confusion.
3. **Key caveat:** limitation with the greatest impact on decisions.
4. **Link:** open runbook or metric specification when needed.

Do not open with “Chart monitoring system performance” without explaining the metric. Avoid “Metric used to check errors” without stating how errors are calculated.

### 13.2. Write Consistent Titles, Units, and Legends

| Weak | Improved |
|---|---|
| “Latency” | “Checkout — HTTP p95 duration (ms)” |
| “Error %” | “Checkout — HTTP 5xx ratio (%)” |
| “Usage” | “Node memory used estimate (%)” |
| “Count” | “Loki error log entries / 5m” |
| “Requests” (query counts spans) | “Server span rate (spans/s)” |

Legends should reflect service, route, instance, or actual grouping labels. Avoid leaving “A”, “B”, “C” if viewers cannot tell which dimension each represents.

### 13.3. Do Not Rely Only on Color

Do not treat red as the sole definition of an error. Colors shift with themes, overrides, thresholds, or viewer color vision. Title/legend/tooltip must state metric name and unit; thresholds must tie to clear values.

### 13.4. Description Must Reflect Data Boundaries

- **Source:** Prometheus/Loki/Tempo or recording rule.
- **Environment:** production, staging, or mixed.
- **Population:** request, response, session, event, span, host, or container.
- **Aggregation:** by service, route, instance, cluster, sum, or average.
- **Sampling/retention:** whenever it significantly affects results.
- **Time:** dashboard timezone and query window when confusion risk exists.

You do not need to pack every item into every Description. Keep only what directly affects the number's meaning and user decisions.

### 13.5. Keep Secrets Out of Descriptions and Links

Descriptions, titles, annotations, and links can appear in screenshots, exports, or shared dashboards. Never embed API tokens, cookies, customer emails, sensitive hostnames, or raw logs. Runbook links must respect access permissions; never pass credentials in URLs.

## 14. Workflow for Writing and Verifying Descriptions

~~~mermaid
flowchart TD
    A[Select panel and operational question] --> B[Read query, datasource, transformations]
    B --> C[Identify quantity, unit, and population]
    C --> D[Identify window, grouping, and reducer]
    D --> E[Select most important interpretation caveat]
    E --> F[Write 1 to 3 sentences for Description]
    F --> G[Verify Unit, legend, threshold]
    G --> H[Read as Viewer, test variables and time range]
    H --> I{Any misunderstanding or mismatch?}
    I -->|Yes| B
    I -->|No| J[Save dashboard and attach owner/runbook]
~~~

### 14.1. Reusable Template

~~~text
Measures: [Actual quantity].
Calculation: [Numerator/denominator, function, window, and aggregation].
Scope: [Service/instance/route, unit].
Caveat: [Key limitation; action on No data].
~~~

This is a **content template**, not a mandatory Grafana formatting syntax. For many panels, a single 40–70 word paragraph works better than four separate lines.

### 14.2. Guarding Against “Old Description, New Query”

Every time a selector, aggregation, reduction, unit, expression, or data source changes, review the Description. Commonly forgotten changes include:

- Changing 5xx filter to 4xx+5xx while leaving title as “server errors”.
- Changing `[5m]` to `[$__rate_interval]` while Description still says “5 minutes”.
- Switching from one service to All services while Description still refers to checkout.
- Changing from per-instance to sum across all instances.
- Switching Prometheus histogram to Tempo TraceQL metrics, altering sampling semantics.
- Changing Stat reducer from Last to Max while title still says “current”.

If dashboards are provisioned via JSON/YAML/Terraform, keep Descriptions in version-controlled artifacts and review them alongside queries. Do not treat Description as decorative text outside the change workflow.

## 15. Lab — Fixing Five Panels with Vague Descriptions

### 15.1. Preparation

You need Grafana with permissions to create/edit a lab dashboard, a Prometheus data source with demo metrics or authorized data, and a Viewer account for testing. If Loki/Tempo are available, use corresponding lab sources; they are optional for completing the metrics portion.

If example metrics/labels do not exist, substitute your real schema. Never fabricate fake data and report it as production numbers.

### 15.2. Step 1 — “Request rate” Panel

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

**Suggested Description:**

> HTTP requests/second rate, calculated as the rate of request counters over a 5-minute window, grouped by service in production. Not unique user count; scrape loss can undercount traffic.

### 15.3. Step 2 — “Error %” Panel

Use the 5xx ratio query from section 6. Set title “HTTP 5xx ratio (%)”, unit Percent (0–100), and Description stating numerator, denominator, window, and caveat when traffic = 0. Place request rate beside it.

### 15.4. Step 3 — “Latency” Panel

Use the p95 query from section 7. Set title “Checkout p95 request duration by route”; unit duration. Description should note histogram bucket approximation, 5-minute window, and instrumentation scope.

### 15.5. Step 4 — “Memory used” Panel

Use the Linux Node Exporter metric from section 8. Set Percent (0–100); Description explains MemAvailable vs MemFree and notes this is a host estimate, not container memory.

### 15.6. Step 5 — “Error count” Panel

If Loki is available, use the LogQL query from section 9. Set title “Error log entries / 5m”; Description states these are log lines, not failed requests. One request can produce multiple lines.

### 15.7. Step 6 — Testing Variables and Data Boundaries

1. Switch service/environment, verify Description does not misstate scope.
2. Switch time range from 30 minutes to 6 hours, distinguishing dashboard range from rate window.
3. Switch from one service to All, check whether aggregation still makes sense.
4. Inspect the panel when there is no data or the metric stops scraping.
5. For Stat, switch reducer Last/Max to observe how Description must change.
6. Test tooltip and subtitle across two screen sizes.
7. Have a Viewer unfamiliar with the query read the panel; ask what the metric measures, which population it covers, and what the key caveat is.

### 15.8. Verification Log

| Panel | Measures? | Formula + Window? | Population/Unit? | Caveat? | Viewer Understands Correctly? |
|---|---|---|---|---|---|
| Request rate | Yes | Yes | Yes | Yes | Needs verification |
| HTTP 5xx ratio | Yes | Yes | Yes | Yes | Needs verification |
| p95 duration | Yes | Yes | Yes | Yes | Needs verification |
| Memory used | Yes | Yes | Yes | Yes | Needs verification |
| Error logs | Yes | Yes | Yes | Yes | Needs verification |

**Completion criteria:** without opening the query editor, a reader can state the formula in plain words, distinguish unit and population, and identify at least one limitation for each panel.

## 16. Common Mistakes, Diagnosis, and Fixes

| Mistake | Why Is It Dangerous? | How to Fix |
|---|---|---|
| Title “Users affected” while query counts requests | Equates requests with users | Rename title or design a distinct-user metric |
| “Error rate” without denominator | Ambiguous rate vs ratio | Write “5xx ÷ all responses × 100” or “5xx/s” |
| Description omits window | Confuses 5-minute rate with entire dashboard range | State `[5m]` or dynamic rate window |
| Query switched to dynamic interval but keeps “5m” | Wrong when zooming dashboard | Review Description alongside query |
| p95 given Unit Percent | Confuses percentile with % ratio | Set duration unit |
| p95 called average | Wrong quantile semantics | Write “estimated 95th percentile” |
| Memory used = MemTotal − MemFree | Misleading regarding reclaimable cache | Use MemAvailable and explain host semantics |
| CPU non-idle called compute busy | May include iowait/steal | Update title/description or formula |
| Ratio No data shown as 0% | Masks scrape loss or undefined ratio | Check traffic and telemetry |
| Stat reducer Max titled “current” | Value may be stale/peak | State “max in time range” |
| Log count called error requests | Log lines do not map 1:1 | Write “log entries” |
| TraceQL p95 called traffic p95 | Trace sampling may bias results | State p95 of stored spans |
| All selects many services while title stays one service | Wrong scope | Update title/legend/description |
| Long hard-to-read description | Viewers skip reading | Keep 1–3 sentences, link runbook |
| Link contains credentials/PII | Data exposure | Use authenticated links without embedded secrets |

### 16.1. Verification Process When Readers Suspect Wrong Numbers

1. Open Description to inspect definition and caveats.
2. Check Unit and reducer in panel options.
3. Open **Inspect → Data** to inspect actual values and labels.
4. Open Query editor to inspect selectors, window, aggregation, and expressions.
5. Inspect transformations, overrides, value mappings, and query options.
6. Cross-check against an independent source if available.
7. Update query **and** Description, saving a new dashboard version.

### 16.2. Pre-Publish Review Checklist

- [ ] Title states quantity, subject, and unit when needed.
- [ ] Description explains formula in words rather than just copying metric name.
- [ ] Numerator/denominator share the same population.
- [ ] Rate/quantile window differing from dashboard time range is clarified.
- [ ] Aggregation by service/instance/route is stated when relevant.
- [ ] Unit matches ×100 scaling, seconds/bytes.
- [ ] Stat reducer matches Description.
- [ ] No data/NaN/zero are not conflated.
- [ ] Sampling, retention, scrape gaps, and histogram approximation are noted when material.
- [ ] Multi-value/All variables do not render descriptions inaccurate.
- [ ] Tooltip/subtitle is concise; readable by Viewer.
- [ ] No secrets, PII, or unauthorized links.
- [ ] Owner/runbook/metric definition can be traced.

## 17. Self-Check Exercises

### Exercise A — Error Percentage

A panel queries HTTP 5xx responses divided by all responses multiplied by 100. Title reads “2% customers failed”. What is wrong?

**Answer:** the denominator is responses, not customers. Change title to “HTTP 5xx ratio (%)”, state population, window, and caveats about retries/multiple requests.

### Exercise B — Rate Window

Dashboard is Last 24 hours, query is `rate(requests_total[5m])`. Description states “average request rate over 24 hours”. Correct?

**Answer:** no. These are rate points computed over 5-minute windows across 24 hours, not a single calculation across 24 hours.

### Exercise C — p95

Panel p95 = 700 ms. A viewer says “95% of customers had latency of 700 ms”. Correct this.

**Answer:** it is the 95th percentile of observations in the measured population; it does not mean each customer was measured once, and it is an estimate if using a classic histogram.

### Exercise D — CPU 85%

Query CPU `1 - idle` returns 85%. Can we say CPU is running compute at 85%?

**Answer:** not yet; non-idle may include iowait/steal. Use a clearer formula and check CPU saturation/queue/PSI.

### Exercise E — Stat “Current”

Stat uses Max reduction over Last 1 hour. Description states “Current CPU”. Fix?

**Answer:** write “Peak CPU in selected one hour” or use an appropriate reducer and verify staleness.

### Exercise F — Logs

Loki returns 500 log lines containing ERROR in 5 minutes. Can we write “500 failed requests”?

**Answer:** no. One request can emit multiple or zero logs; a request-counting metric is required to report request errors.

### Exercise G — Trace Sampling

TraceQL metrics span p95 = 150 ms, Prometheus request histogram p95 = 400 ms. Can we conclude one source is broken?

**Answer:** not yet. Check selection, sampling, instrumentation, population, windows, and histogram buckets; the two sources may measure different sets.

### Exercise H — No Data

Error ratio shows No data because denominator has no traffic and exporter lost scrape. Should it be converted to 0%?

**Answer:** no. The ratio is undefined or telemetry is missing; 0% creates the false conclusion that there are zero errors.

### Exercise I — Changing the Query

A panel previously computed per-instance, now switched to sum across all instances. Description still says “per host”. How to fix?

**Answer:** update title/description/legend to sum across selected instances, verify transforms and All variable behavior.

### Completion Checklist

- [ ] Write Description following What is measured → How calculated → Scope → Caveats.
- [ ] Choose tooltip/subtitle based on visibility importance.
- [ ] Phrasing accurately reflects rate, ratio, grouping, and percentile.
- [ ] Distinguish request, response, log entry, span, and customer.
- [ ] Explain window, step, dashboard range, and Stat reducer.
- [ ] Choose appropriate Unit and legend.
- [ ] State caveats for instrumentation, sampling, retention, and No data.
- [ ] Update Description whenever query, transform, or variable changes.
- [ ] Test comprehension with a Viewer before publishing.

## 18. Official References

- [Grafana — Configure panel options: Title, Description, As subtitle](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/).
- [Grafana — Configure standard options: Unit, Min/Max, Decimals](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/).
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/).
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).
- [Grafana Tempo — TraceQL metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-queries/).

**Key Takeaway:** a trustworthy panel does not merely display a number; it states **what that number measures, how it is computed, which population it applies to, and what its limitations are**. Keep Description concise and aligned with the query/transformation/reducer; specify window, unit, aggregation, and key caveats. Never turn request ratio into customer impact, p95 into average, log count into error requests, or No data into zero. Whenever a formula changes, review the description alongside it so the dashboard continues supporting sound decisions.
