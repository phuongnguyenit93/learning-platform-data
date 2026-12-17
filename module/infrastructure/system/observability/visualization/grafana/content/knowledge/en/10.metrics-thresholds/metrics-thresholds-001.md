# Using Stat to Present a Value with Clear Meaning

## 1. Lesson Objectives

In the **Metrics and Thresholds** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, a dashboard often needs to answer questions very quickly: "What is the current checkout error ratio?", "Is p95 latency exceeding the limit?", "How many targets are DOWN?". Grafana's **Stat visualization** presents one or several prominent values along with labels, units, colors, and optional mini-graphs so on-call engineers can grasp the situation. A larger number is not necessarily more useful: a number only has meaning when the viewer understands the **quantity, scope, time, calculation, and missing-data handling**.

After this lesson, learners will be able to:

1. Distinguish Stat from Time series, Gauge, Bar gauge, and tables; choose Stat when wanting to emphasize a well-defined result.
2. Define the **KPI/SLI**, unit, population, evaluation window, aggregation method, and threshold meaning before building a panel.
3. Use PromQL to produce values such as **requests/s**, **HTTP 5xx %**, **latency p95**, and **DOWN target count**; understand when Loki/Tempo data or a compatible backend is needed.
4. Choose an appropriate **Instant query** or **Range query + Calculation**, distinguishing **Last** from **Last (not null)**, **Mean**, **Max**, and **Total**.
5. Configure **Unit, Decimals, Display name, Value mappings, Thresholds, Color mode, Graph mode**, and Drilldown links.
6. Detect when Stat displays incorrect values due to missing data, double-converting a ratio into a percentage, reducing a series improperly, stale values, or thresholds inconsistent with the query.
7. Complete a lab dashboard consisting of Stat panels that can be verified with Explore and a real data source.

> **Running scenario:** The `checkout` service has a dashboard for the on-call team. Three questions: (1) what is the current traffic level? (2) what percentage of requests fail with 5xx errors? (3) what is the current p95 latency? We will turn these three questions into **three precisely defined Stat panels** and know when to open Time series, logs in Loki, or traces in Tempo for further investigation.

## 2. What is Stat and How Does It Differ from Other Visualizations?

**Stat** emphasizes one or more **selected or calculated values** from series or fields. A query result may contain hundreds of samples over time; Grafana needs to know whether to display the **last sample, mean, maximum, total, etc.** if the user wants to collapse the data into a single number.

| Visualization | Best answers | When to choose |
|---|---|---|
| **Stat** | "What is the representative value in the selected context?" | Current status, summary SLI, counts, utilization |
| **Time series** | "When did the value change and for how long?" | Finding spikes, comparing multiple series, explaining incident timelines |
| **Gauge** | "Where is the current value relative to a min–max range?" | Metrics with a clear natural scale, such as disk 0–100% |
| **Bar gauge** | "What level are multiple entities at?" | Comparing multiple services/instances by relative length |
| **Table** | "What is in each row/field?" | Target lists, top services, multiple labels needing lookup |
| **Logs / Traces** | "What events occurred, where did the request travel?" | Investigating root cause with Loki or Tempo |

A Stat displaying **"2.7%"** can be very convenient, but it does not tell you whether the error rate just jumped from 0.2% to 2.7% in one minute or has stayed there all day. Therefore, Stat needs a **time range**, a clearly stated calculation, and the ability to drill down into Time series/Explore when needed.

### 2.1. Stat Does Not Always Show Only One Number

Depending on display settings, a Stat panel can contain multiple fields/series, such as CPU across three nodes, or display both name and value. However, to keep each tile easy to understand, avoid cramming dozens of series into a small Stat; in that case, Bar gauge or Table is usually more suitable. Options such as **Show → Calculate** and **Show → All values** may vary by Grafana version.

## 3. Before Drawing, Write a "Contract" for Each Number

A **good Stat** must answer the six questions below without guesswork:

| Component | Question | Example: HTTP 5xx % |
|---|---|---|
| **Quantity** | What is being measured? | Ratio of requests returning HTTP status 5xx |
| **Population/scope** | Which service, region, tenant, or route is it calculated for? | `checkout` production, observed requests |
| **Evaluation window** | Based on samples over how long? | Error rate and total rate over a 5-minute sliding window |
| **Calculation** | Uses counter, rate, mean, quantile, or division? | `sum(rate(errors[5m])) / sum(rate(all[5m]))` |
| **Unit** | Ratio 0–1, percent 0–100, req/s, seconds, or milliseconds? | % 0–100 |
| **Missing data/thresholds** | What is displayed if there are no requests? When does it need attention? | "Insufficient data"; illustrative warning from 2%, critical from 5% |

Example description that can be placed in the panel **Description**:

> HTTP 5xx ratio based on the most recent 5-minute request rate of the checkout service; value calculated as %, excluding 4xx client errors. If the denominator has no data or equals 0, verify traffic before drawing conclusions.

**Do not use vague names** like "Error", "Latency", or "Current" when viewers do not know the system, unit, and calculation window. Good names are "Checkout — HTTP 5xx (5m, %)" or "Checkout — p95 latency (5m, ms)" with consistent units.

## 4. Processing Flow: Backend → Query → Reduction → Stat

~~~mermaid
flowchart LR
    A[Prometheus / Loki / backend<br/>returns timestamped data] --> B[Query and filters<br/>service, labels, time]
    B --> C{Result type?}
    C -->|Instant vector / 1 number| D[Value at evaluation time]
    C -->|Range / multiple points| E[Calculation: Last, Mean,<br/>Max, Total...]
    D --> F[Stat]
    E --> F
    F --> G[Unit + Display name +<br/>Thresholds + Value mappings]
~~~

There are **two different aggregations** that are very easy to confuse:

1. **Aggregation in the query language**, for example `sum(rate(http_requests_total[5m]))`, is a calculation across **series** at a given evaluation timestamp. It defines the **quantity**: total requests per second.
2. **Calculation/Reduce in Grafana**, for example `Last` or `Mean`, picks a number from the **multiple time points** returned by the query. It defines **which value is displayed** in Stat.

If step (1) is skipped, a panel might display one value **per pod** rather than a service-wide number. If step (2) is skipped, a learner might accidentally take the **mean of the entire dashboard time range** and call it "current".

### 4.1. When Is an Instant Query Appropriate?

With Prometheus, the expression is **evaluated at a single point in time** in Instant mode. For example:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

When run as an Instant query at the current time, the query returns an **estimate of requests/s based on the 5 minutes prior to the evaluation timestamp**, not a per-second count. If the metric is present, Stat can directly display a single result. Choosing Instant **does not eliminate the `[5m]` window** inside PromQL; the two concepts are distinct.

### 4.2. When Are Range Query and Calculation Appropriate?

When using a Range query, Grafana receives multiple points according to the time range/step. In Stat:

- **Last**: the value at the last point of the returned dataset; if the last point is null, it may show missing data.
- **Last (not null)** (labeled **Last\*** in some UIs): walks backward to find the last **non-null** point. Useful when you want to display the most recent valid sample, but risks hiding **stale samples** if the source stopped sending.
- **Mean**: arithmetic mean of the points Grafana uses for calculation. Not automatically equivalent to a "request-weighted average SLI" and may change with sample count/step.
- **Max**: the largest value among returned points; suited for "highest peak in the range", **not** "current".
- **Min**: the smallest value in the range.
- **Total**: sums the values of the returned points; for a per-second rate, this is **not total requests** unless time units and step are properly accounted for.

For example, a requests/s query returns three points `20, 40, 10` at even sampling intervals:

| Calculation | Stat displayed number | Correct interpretation |
|---|---:|---|
| Last | 10 | Rate at the last returned point |
| Mean | 23.33 | Mean of the three **sampled rate values** |
| Max | 40 | Peak of the returned rate points |
| Total | 70 | Arithmetic sum of three rates, **not 70 requests** |

**Rule of practice:** to display "current", prefer an Instant query or Last with a clear timestamp and check data freshness; to display "peak in 24 hours", use Max and explicitly write "Max 24h". If data timestamps are irregular, be careful with frontend Mean/Total.

## 5. Four Semantic PromQL Examples for Creating Stat Panels

Metric and label names below are **examples**. They only return results if the application/exporter actually exposes those corresponding metrics and labels. Verify in **Explore** before creating the panel.

### 5.1. Stat A — Requests per Second

~~~promql
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Explanation:

- `http_requests_total` is a cumulative request **counter**; plotting a raw counter as "current requests" misses the goal.
- `rate(...[5m])` estimates requests per second over a 5-minute sliding window and handles counter resets.
- `sum(...)` sums the service's series, such as across multiple pods, into an overall rate **if series do not double-count requests**.

**Name:** "Checkout — Traffic (5m)". **Unit:** requests/sec (or a rate format supported by Grafana). **Calculation:** Instant or Last (when using Range). **Meaning:** if the result is `127.4`, the service is handling **roughly 127.4 requests/second over a 5-minute window**, not 127 requests in 5 minutes.

Do not change "req/s" to "requests" using only Display name; the unit must match the calculation.

### 5.2. Stat B — HTTP 5xx Ratio (%)

Example metric using the `code` label for HTTP status codes:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

The result is a **percentage on a 0–100 scale**, e.g., `2.5` means **2.5%**. Choose **Unit → Percent (0–100)** matching the data format; without multiplying by `100`, a value of `0.025` requires **Percent (0.0–1.0)** or an equivalent "percentunit" unit, if provided by the version.

**Conditions to verify:** same 5-minute window, same population, correct HTTP code label, counters not double-counted across instances; the denominator must have data and be greater than 0. When traffic is 0, the expression may yield NaN/no useful value. **Do not forcibly coerce No data or NaN to 0%**: "no requests to measure" is different from "requests present and zero errors occurred".

**Name:** "Checkout — HTTP 5xx (5m, %)". **Display decimals:** 1–2, depending on required precision. **Illustrative thresholds:** below 2% normal, from 2% warning/attention, from 5% critical. These levels are **learning examples only**; in production, thresholds must come from SLOs, traffic history, and business expectations.

### 5.3. Stat C — p95 Latency over 5 Minutes

For a **classic** Prometheus histogram with bucket metric `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

The `histogram_quantile` function estimates the p95 percentile from bucket growth rates. The result is in **seconds** if the histogram measures duration in seconds. Choose **Unit: seconds (s)** so Grafana formats appropriately; milliseconds can be displayed via UI formatting when compatible, or by scaling the value:

~~~promql
1000 *
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

With the expression multiplied by 1000, **Unit must be milliseconds (ms)**. Do not both multiply by 1000 and format as seconds without checking the actual value. For example, `0.42 s` equals `420 ms`.

**Note:** the example uses a **classic histogram** with the `le` label. Native histograms are queried differently; your system's metric name may differ. Per-pod p95 values cannot simply be summed or averaged to obtain a service-wide p95; buckets must be properly aggregated before computing the quantile.

**Name:** "Checkout — p95 latency (5m)". **Illustrative threshold:** 300 ms warning, 800 ms critical, if the query has been converted to ms. Choose thresholds 0.3 and 0.8 **only if the query returns seconds**.

### 5.4. Stat D — Number of Failed Scrape Targets

If you need a simple Stat to check Prometheus infrastructure:

~~~promql
count(up == 0) or vector(0)
~~~

`up` is a metric generated by Prometheus for scraped targets: `0` when the target scrape failed, `1` when it succeeded. `count(up == 0)` counts series corresponding to targets currently DOWN. The `or vector(0)` expression is used here to display 0 if **there are no DOWN series in a validly responding Prometheus instance**.

**Important limitation:** if the Prometheus source is **unreachable**, the entire expression fails to execute, and the error/No data result must still be surfaced as an error. If `up` does not exist because **no targets have been configured yet**, `or vector(0)` can also return 0, creating a false sense of security. Therefore, when building production dashboards, add a separate Stat/alert confirming **targets are configured and being monitored**, or check service discovery separately.

**Name:** "Prometheus — Scrape targets DOWN". **Unit:** none/short. **Thresholds:** 0 normal color, from 1 needs attention, critical level depending on target count and their roles. **Value mappings** can be used to display "All monitored targets UP" only after actually verifying a valid target count.

## 6. Creating a Stat in the Grafana UI

### 6.1. Starting from Explore

1. Open **Explore** and select the right Prometheus data source, e.g., `Prometheus Main`.
2. Run a simple query first: `up` or `sum(rate(...[5m]))` matching existing metrics; check that data and labels appear as expected.
3. Choose an appropriate time range, e.g., **Last 15 minutes**, and run the query.
4. From Explore, you can use **Add to dashboard** or go to Dashboards to create a new visualization depending on your version.
5. In the panel editor, select the **Stat** visualization and the verified data source/query.
6. Under **Value options**, choose **Show: Calculate** if you want one value per field/series; intentionally pick a calculation such as **Last** or **Last (not null)**. If using an Instant query, confirm the number of series and result semantics.
7. Configure unit, decimals, title, thresholds, colors, and other display elements.
8. Select **Apply** and **Save dashboard**. Name the dashboard to reflect its scope, e.g., `Checkout - Service Health`.

**Checkpoint:** Stat shows a **single number** when the panel's purpose is an overall KPI; if you see one number per pod, the query may be missing `sum` or Value options may be set to **All values**.

### 6.2. Key Settings in Stat

| Option | Recommendation | What to check |
|---|---|---|
| **Show: Calculate** | Use when wanting one value per field/series | Does Calculation match the KPI meaning? |
| **Calculation** | Last, Last (not null), Mean, Max, Min... | "Current" is not equivalent to Mean/Max over the whole time range |
| **Show: All values** | Use when wanting multiple output values in the panel | Are there too many series making Stat hard to read? |
| **Fields** | Select the numeric field to display | Is a `time`, ID, or metadata field accidentally reduced? |
| **Text mode** | Value; Value and name; Name as needed | Can viewers identify the right quantity? |
| **Orientation** | Auto/horizontal/vertical depending on space | Are labels truncated or crowding the value? |
| **Graph mode** | None or Area/sparkline if supported by version | Does the mini-graph actually add time context? |
| **Color mode** | Value/Background/None per purpose | Do colors come from thresholds configured in the right unit? |
| **Unit / Decimals** | Match query result, avoid excessive decimals | Percent 0–1 differs from percent 0–100; s differs from ms |
| **Display name** | Keep short, include service and window | Does the name explain the number to a first-time viewer? |

Setting group names may vary across Grafana versions. Some options live under **Value options**, **Stat styles**, **Standard options**, or **Field overrides**. Check actual behavior via **Preview/Apply**.

### 6.3. When Data Has Multiple Series

Suppose a query returns CPU utilization of 20 nodes. **Calculate** mode typically reduces **each series** to one value, so Stat may show 20 tiles. If the goal is cluster-wide average CPU, clarify what "average" means and aggregate appropriately in PromQL instead of expecting Grafana to guess which nodes to combine.

For example, **number of UP targets** can be computed directly in Prometheus:

~~~promql
count(up == 1)
~~~

This returns the count of targets with `up==1`. However, if there are no series, the query may return nothing, so you must still design a way to distinguish "0 UP targets because all are DOWN" from "no targets to measure".

## 7. Units, Decimals, and Display Names

A number **"300"** without a unit could mean 300 ms, 300 requests/second, 300 MB, or 300 pods. Grafana provides **Standard options → Unit**, **Decimals**, **Display name**, and sometimes **Min/Max**.

| Query | Example raw value | Appropriate unit | Interpretation |
|---|---:|---|---|
| `sum(rate(http_requests_total[5m]))` | `125.4` | requests/sec | Estimated ~125.4 requests/s |
| Error ratio **not multiplied by 100** | `0.025` | Percent (0.0–1.0) | 2.5% |
| Error ratio **multiplied by 100** | `2.5` | Percent (0–100) | 2.5% |
| Histogram latency in seconds | `0.42` | Seconds (s) | 420 ms |
| Histogram latency **multiplied by 1000** | `420` | Milliseconds (ms) | 420 ms |
| Memory in bytes | `1073741824` | Bytes (IEC) or suitable convention | Approximately 1 GiB |
| Number of DOWN targets | `2` | None/short | Two targets |

**Note on units:** **Unit** mainly controls **formatting**. It does not turn a count into a rate. For unit families where Grafana performs automatic scaling, check the output after selecting the unit to confirm it renders correctly; if raw data uses a completely different unit, convert it in the query or appropriate transformations.

**Decimals:** 12.3456 req/s can be displayed as 12.3 req/s; 0.004% may round to 0.00% if two decimal places are chosen. Choose precision based on the operational difference you need to distinguish, avoiding false precision.

**Display name:** should include service name, metric, scope, or evaluation window. If multiple Stat panels share a dashboard, keep a consistent naming convention: `Checkout — Traffic (5m)`, `Checkout — 5xx (5m)`, `Checkout — p95 (5m)`.

## 8. Color Thresholds and Value Mappings

### 8.1. Thresholds Must Use the Right Value Scale

Thresholds in Stat help the eye recognize normal, warning, and critical zones. An illustrative example for **HTTP 5xx % multiplied by 100**:

| Actual query value | Level | Suggested color | Meaning |
|---:|---|---|---|
| `0 ≤ x < 2` | Normal | Green | Below 2% |
| `2 ≤ x < 5` | Needs attention | Yellow/orange | From 2% to under 5% |
| `x ≥ 5` | Critical | Red | 5% and above |

A common setup in **Thresholds** is setting **Base** to green, adding step **2** yellow/orange and step **5** red, with threshold mode **Absolute**. If the query returns a **0–1** ratio without multiplying by 100, the corresponding steps must be **0.02** and **0.05**, even if the display unit is Percent (0.0–1.0).

**Do not confuse Threshold mode Percentage with the Percent unit.** In some Grafana configurations, **Thresholds mode = Percentage** calculates threshold positions relative to the displayed min–max range; it does **not** automatically interpret "5" as 5% HTTP errors. For fixed business/operational thresholds, usually choose **Absolute** so colors do not shift merely because the chart's min–max range changes.

### 8.2. Color Is a Secondary Signal, Not an SLO Definition

Stat can use **Color mode: Value** to color the number, **Background** to color the background, or **None**. A red background stands out, but using it across dozens of Stat panels causes eye fatigue; prefer meaningful colors and labels. Do not let status be communicated **by color alone**, as viewers may be affected by color blindness, themes, or contrast.

**Visual thresholds in a panel do not automatically create alerts.** Grafana Alerting requires a separate **alert rule** with its own query, condition, pending duration, No data/Error handling, contact point, labels, and routing. A red Stat **does not mean** an alert has been sent to on-call.

**Production thresholds must be justified:** SLOs, error budgets, historical baselines, load variations, and business impact. For p95 latency, an example of 300 ms warning and 800 ms critical is only appropriate after confirming the query returns **milliseconds**; if the query returns **seconds**, 0.3 and 0.8 must be used.

### 8.3. Using Value Mappings to Explain State

**Value mappings** let you convert numbers, strings, ranges, or special values into readable labels. Example for a target's `up` metric:

| Value | Usable mapping |
|---|---|
| `1` | "Scrape OK" |
| `0` | "Scrape failed" |
| No data | "No samples yet" or missing-data status if the mapping type supports it |

`up=1` only says **Prometheus successfully scraped the target**, not that the entire application is healthy; do not map it to "System completely normal". Mapping changes **display presentation**, not source data or query logic.

For continuous floating-point measurements like HTTP 5xx %, viewers usually need the **numeric value** alongside color; avoid replacing it completely with text like "Good/Bad" because magnitude and trend information are lost.

## 9. Sparklines, Time Range, and Value Context

Stat can display a mini-graph (sparkline/Area) if there are multiple time samples and the feature is supported in your Grafana version. A sparkline helps show whether the latest value is **rising, falling, or stable** without switching to a full Time series panel.

### 9.1. A Sparkline Requires Time-Series Data

- An **Instant query** typically returns only one value at evaluation time; it lacks enough points to draw a meaningful time trend.
- A **Range query** with a Time range such as `Last 1 hour` returns a series of samples; pick **Calculation: Last** for the big number and enable **Graph mode: Area** if you want a sparkline illustrating progression.
- The sparkline and the number must use the same query, data source, and unit. The sparkline can look sparse if the step is large.

For example, a `p95 5m` Stat uses a Range query over **Last 1 hour** with Calculation **Last**:

- The big number is the **estimated p95 at the final evaluation point**, calculated over the 5-minute window preceding that point.
- The sparkline depicts the 5m p95 values evaluated repeatedly over **1 hour**.

Viewers must understand that "5m" in the query and "1h" on the dashboard **serve two different functions**.

### 9.2. Names and Notes Must Match the Time Context

**"Current p95"** when the panel is locked to an **absolute range from last week's incident** is misleading. If the query is evaluated at `to` of a historical range, label it "p95 at end of selected range", or use a name reflecting post-incident review.

When sharing a Stat screenshot, note the **UTC timestamp** or dashboard timezone and time range. If the backend stops sending metrics while the query still finds a recent sample, Last (not null) can show a stale value that makes the dashboard look live. A separate freshness signal is needed when data is critical.

## 10. No Data, NaN, Stale Values, and Zero

This is the most important aspect for making a Stat trustworthy in operations.

### 10.1. Distinguishing Four Situations

| Result | Possible meaning | Recommended action |
|---|---|---|
| **Valid value 0** | E.g., query counts 0 DOWN targets while Prometheus is monitoring targets | Display 0 if full observation scope is confirmed |
| **No data / null** | Query has no matching series/samples; could be wrong labels, missing ingest, time range, or retention | Check data source, query, labels, time range, and pipeline |
| **NaN / ±Inf** | Undefined calculation, zero denominator, or arithmetic error | Check division and sufficient-traffic conditions |
| **Stale value** | Last (not null) finds an old point after new data stopped arriving | Check sample timestamp, scrape interval, freshness, and target health |

**Do not automatically map No data → 0** for HTTP 5xx error ratio or latency. For an aggregate count like `count(up==0)`, you may explicitly choose to return 0 after verifying the source/targets; however, this pattern is not suitable for every SLI.

### 10.2. Missing Data Can Be a Sign of an Incident

If Prometheus reports a connection error, Grafana may receive no data and display an error/No data instead of `0`. If an exporter stops responding while Prometheus is still running, the target's `up` metric may become `0`. The two cases require different handling.

For a critical Stat, consider adding a panel or alert checking **collection health**, for example:

~~~promql
up{job="checkout"}
~~~

If the query matches multiple targets, Stat may show multiple values; to summarize, clearly define the meaning, such as DOWN count or UP percentage. The label `job="checkout"` is only an example; check the real job name.

### 10.3. Mind the Time Range and Retained Data

A Range query panel with Last and `Last 1 hour` without the newest sample may still show an older point from the past hour. To verify freshness, open **Explore/Inspect**, read the sample's timestamp against the current time, or build an appropriate update-lag metric. **Do not use a green Stat as a substitute for checking data freshness.**

## 11. From Stat to Explore, Logs, and Traces During Incident Investigation

Stat should tell on-call engineers **what is abnormal**, while Explore helps find **why**. For example, the "Checkout — HTTP 5xx (5m, %)" Stat jumps from 0.8% to 6%.

~~~mermaid
flowchart TD
    A[Stat HTTP 5xx 5m exceeds threshold] --> B[Record data source, UTC time range,<br/>query, and timestamp]
    B --> C[Explore Prometheus:<br/>view 5xx and traffic Time series]
    C --> D[Break down by service, route,<br/>instance if labels exist]
    D --> E[Explore Loki:<br/>filter ERROR logs in same window]
    E --> F{Logs contain trace_id?}
    F -->|Yes| G[Tempo: open trace by ID]
    F -->|No| H[Search traces by service/time<br/>if backend supports it]
    H --> G
    G --> I[Correlate spans and logs;<br/>verify hypotheses]
~~~

Example queries when real data is available:

~~~promql
sum by (route) (
  rate(http_requests_total{service="checkout",code=~"5.."}[5m])
)
~~~

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

To open a trace in Tempo, there must be a **real trace ID** or a TraceQL query supported by the backend, and the Tempo data source must be connected. Log → trace linking can be configured via **derived fields/correlations** when telemetry carries trace context. Stat can include a **data link** to a suitable dashboard/Explore view preserving the time frame and service variable; URL content and variables must be checked so they do not point to the wrong tenant or source.

**Do not treat a red Stat as proof of root cause.** It only indicates that the query, calculation, and thresholds produced a value above the limit. Time-series data and cross-signal telemetry are required to pinpoint the incident.

## 12. Hands-on: Building a Checkout Stat Dashboard

### 12.1. Preparation

You need Grafana (OSS, Enterprise, or Cloud) and a Prometheus data source with suitable metrics. If only Prometheus self-scraping is available, you can practice with `up` and `count(up == 0)` first; checkout metrics appear only when the application is instrumented. Learners need permissions to create/edit dashboards, read the metrics source, and run queries in Explore.

Name the dashboard `Checkout — Stat Lab`, select **Last 1 hour**, UTC timezone (or team-agreed timezone), and use a layout that makes comparing the three metrics easy. Clearly note illustrative values/queries and do not assume the lab has production traffic.

### 12.2. Panel A: Traffic requests/s

1. In Explore, select Prometheus and run:

   ~~~promql
   sum(rate(http_requests_total{service="checkout"}[5m]))
   ~~~

2. Confirm the metric exists and the query returns one aggregated series; inspect value and unit.
3. Create a **Stat** visualization named `Checkout — Traffic (5m)`.
4. If using an **Instant query**, display a single value; if using a **Range query**, choose **Show: Calculate → Last** for the final point and consider **Graph mode: Area** to show a sparkline.
5. Set unit **requests/sec**, decimals 1. Do not arbitrarily set "higher is worse" thresholds: high traffic can be normal during a campaign.
6. Save, reopen Explore, and confirm the displayed number matches the selected query/timestamp.

### 12.3. Panel B: HTTP 5xx %

1. Run the error-ratio query from section 5.2 and check that the denominator has traffic.
2. Create a Stat named `Checkout — 5xx (5m, %)`, **Unit: Percent (0–100)**, decimals 2.
3. **Threshold mode: Absolute**; e.g., green Base, step **2** yellow, step **5** red. Choose **Color mode: Value** or Background as appropriate.
4. Document source, window, population, and No data meaning in **Description**.
5. Verify the output: if the query returns `0.025` but the panel displays `0.025%` or `250%`, check the `* 100` factor and Unit selection.
6. Open Explore and inspect the error-rate curve over time; verify the error spike when the Stat turns red.

### 12.4. Panel C: p95 Latency

1. Run the classic histogram query from section 5.3 and confirm it returns **seconds**.
2. Create Stat `Checkout — p95 latency (5m)`.
3. Choose **Unit: seconds (s)** for a seconds query, or multiply by 1000 and use **Unit: milliseconds (ms)**.
4. If the query returns ms, illustrative thresholds are 300 and 800; if the query returns s, corresponding thresholds are 0.3 and 0.8.
5. Keep Calculation Last/Instant for "latest value"; do not set Max and call it "current p95". If you want "highest p95 in 1h", use Calculation Max and update the title clearly.
6. Save; use Explore to view the detailed trend and verify samples are fresh.

### 12.5. Additional Practice When Checkout Metrics Are Absent

With self-scraped Prometheus, create a Stat `Prometheus — Targets DOWN` using:

~~~promql
count(up == 0) or vector(0)
~~~

Choose a count unit, clear labels, and a threshold **from 1** to draw attention. Create an extra query `count(up)` to confirm Prometheus has monitored targets. In the lab, do not stop or break production sources just to change a Stat's color.

### 12.6. Acceptance Checklist for the Three Stat Panels

- [ ] Each Stat has a **title that clearly explains the quantity and window**.
- [ ] Queries in Explore have real data, correct data source, and correct labels.
- [ ] Traffic unit is req/s, error ratio is %, and latency is s or ms consistent with the query.
- [ ] Calculation is chosen deliberately; if using a sparkline, Last is understood as distinct from the full historical graph.
- [ ] Thresholds match the query values and have an operational rationale; visual thresholds are not confused with alerts.
- [ ] No data/NaN is not disguised as a healthy 0.
- [ ] On-call engineers can open Time series/Explore to inspect what happened before and after the anomaly.

## 13. Common Mistakes

| Symptom | Possible cause | How to check or fix |
|---|---|---|
| Stat shows "Requests = 900000" even though traffic just dropped | Using raw counter `http_requests_total` | Use `rate()` for requests/sec or `increase()` for window count |
| Stat shows 5% when PromQL returns `0.05` and unit is % 0–100 | Wrong unit/expression type | Use Percent (0.0–1.0) or multiply by 100 before using Percent (0–100) |
| Stat shows 500% when query returns 5 | Scaling applied twice | Compare raw number in Explore with unit |
| Stat "Current" is red due to a peak 24h ago | Wrong Calculation for the goal | Select Last/Instant, or rename to "Peak in 24h" |
| Stat shows many tiles, one number per pod | Query returns multiple series or Show All values | Use `sum`/proper aggregation or a multi-entity comparison chart |
| Stat is green even though backend stopped sending | Last (not null) picked an old point | Verify timestamp/freshness, use `up` signal, and inspect source |
| Stat shows 0% when there are no requests | Forced No data/NaN = 0 | Distinguish unmeasurable condition from zero errors |
| Stat has no sparkline | Instant query has only one point or Graph mode disabled | Use Range query with multiple samples and suitable graph mode |
| Stat is red but nobody got notified | Thresholds are visual only, no alert rule exists | Create a Grafana Alerting rule and check routing/contact points |
| Latency displays `400 s` instead of 400 ms | Query multiplies by 1000 but Unit is seconds | Check actual query, fix unit, or remove multiplication |
| Stat `up=1` interpreted as fully healthy service | `up` is only scrape status | Combine business metrics, synthetic checks, logs, and traces |
| Values differ when opening dashboard on another time range | Range query + Mean/Max/Last, different step | Check range, calculation, timestamps, and backend |
| Panel has no data while Explore does | Different data source, UID, variables, time range, or transformations | Compare query, data source URL, time range, and Query inspector |

## 14. Self-Check Exercises

### Exercise A — Distinguishing Total and Last

A Prometheus query returns a requests/s series at three timestamps: `10, 20, 30`. A learner picks **Calculation: Total**, gets `60`, and writes "60 requests were served".

**Question:** Where is this statement wrong? What should be changed to get the latest rate, and what must be calculated to get the request increase over a window?

**Hint:** 60 is the **sum of three sampled rate values**, not a request count. Choose Last for the latest rate; use `increase(counter[window])` with a defined window for the estimated requests in that period.

### Exercise B — Explaining Two Percentage Forms

Two queries compute the same error ratio:

~~~promql
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

If the true ratio is 2.5%, the two expressions are expected to return roughly `0.025` and `2.5`, respectively. Choose the right Grafana unit for each expression and explain why a 5% threshold must use `0.05` or `5` accordingly.

### Exercise C — Defining "Current"

A Stat uses Last (not null) over **Last 6 hours** and displays `0.3 s`, while the exporter stopped sending samples two hours ago. Can this number be called "current latency"?

**Hint:** No. Check the last timestamp, `up`, and data source health; adjust stale-data handling or add freshness monitoring.

### Exercise D — Stat Color vs. Alert

An HTTP 5xx Stat has a red threshold at 5% and is currently showing 6.2%, yet no alert reaches the on-call phone. Is this necessarily a Grafana bug?

**Hint:** No. Stat thresholds are **display** rules. Sending notifications requires an active alert rule, evaluation policy, and working routing/contact point.

### Exercise E — Choosing the Right Visualization

For these needs: (1) latest 5xx % value, (2) per-minute 5xx % history, (3) comparing 30 services by DOWN pod count, (4) viewing specific ERROR log lines, choose the appropriate tool.

**Hint:** (1) Stat, (2) Time series, (3) Bar gauge or Table depending on entity count and labels, (4) Explore Logs/Loki. Use Stat as a drilldown entry point rather than forcing it to answer every question.

## 15. Official References

- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/).
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-value-mappings/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/).
- [Prometheus — Querying functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).

**Takeaway:** A good Stat is not just a big number. It presents a **clearly defined quantity**, from the **right data source**, with an **appropriate calculation window and data reduction**, the **correct unit**, **justified thresholds**, and **transparent missing-data handling**. When a Stat signals an anomaly, switch to Time series, Explore, Loki, and Tempo to gather explanatory evidence.
