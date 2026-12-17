# Distinguishing Displaying Individual Values from Aggregating the Entire Dataset

## 1. The Problem: One Query, Many Display Modes, and Many Conclusions

In a Grafana dashboard, the same query result can be presented as **multiple individual values** or as **one representative value calculated from a dataset**. These two modes are not equivalent in operational meaning.

For example, the number of in-flight requests for the `checkout` service across three timestamps is `12`, `25`, and `9`. If you want the **latest value**, choose `Last` or `Last not null`. If you want the **peak in the observation window**, choose `Max`, yielding `25`. If you choose `Mean`, the result is `15.33`, which is the average of the **returned samples**, not automatically a time-weighted average. If you choose **All values**, the panel may display all three values as separate rows or items rather than summarizing them.

Therefore, the first question is not "what color should Stat be?" but:

> **Does the viewer need to see each observation, each entity, or a representative aggregation of the dataset?**

This lesson belongs to the **Metrics and Thresholds** chapter of the **`OBSERVABILITY_VISUALIZATION_GRAFANA`** module. Within the module, Grafana is used to design dashboards that query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources. Learners use **Explore**, panels, variables, transformations, cross-signal links, permissions, and provisioning to analyze incidents. This lesson focuses on options like **Show → Calculate** and **Show → All values** in appropriate visualizations, along with reduction semantics and display thresholds.

After this lesson, you will be able to:

1. Distinguish a **value in a field**, a **series over time**, and a **representative value** computed by Grafana.
2. Understand **Calculate** and **All values** in Stat, Gauge, Bar gauge, and supporting versions/visualizations.
3. Choose `Last`, `Last not null`, `Mean`, `Min`, `Max`, `Sum`, or `Count` according to the operational question.
4. Avoid confusing the **sum of samples** with the **actual request total**, or the **mean of ratios** with the **overall ratio**.
5. Apply units, thresholds, value mappings, and field overrides consistently.
6. Verify panels with Explore and data tables, detecting `0`, `null`, `No data`, or stale data cases.

> **UI scope note:** Names, locations, and options of **Value options** may change across Grafana versions and panel plugins. This lesson describes common behavior of Stat, Gauge, and Bar gauge panels; verify directly against your running version.

## 2. From Raw Data to Displayed Values

Grafana receives query results as **data frames**. A frame contains **fields** with names, data types, and values; a field can also carry labels and display configuration. For time-series metrics, there is typically a time field and numeric fields representing series.

Suppose a Prometheus query returns request rates for two services:

| Time | checkout (requests/s) | payment (requests/s) |
| --- | ---: | ---: |
| 10:00 | 120 | 80 |
| 10:01 | 135 | 92 |
| 10:02 | 150 | 100 |

The table is **simplified example data**, not real lab measurements. There are two numeric fields with three observations each. A panel needs to know whether to:

- Plot all **six points over time**?
- Display **each point as an individual value**?
- Display **one representative value for checkout** and **one for payment**?
- Compute the **combined traffic of both services at the same timestamp**?
- Or compute **one overall number** for the entire system?

Those choices affect **the entity and measurement** being reported, not merely chart styling.

```mermaid
flowchart TD
    Q["Query: request rate by service"] --> D["Data frame: Time + numeric fields"]
    D --> S{"Operational question?"}
    S --> A["Per-sample progression<br/>Time series"]
    S --> B["Each individual value<br/>Show: All values"]
    S --> C["One representative value/field<br/>Show: Calculate"]
    C --> R["Last / Mean / Max / Sum / Count"]
    B --> F["Unit · color · label · threshold"]
    R --> F
```

### 2.1. Field, Series, Record, and Aggregate

| Concept | Example | Key point to remember |
| --- | --- | --- |
| **Field** | `checkout requests/s` | A field containing values of the same type, which may be a series |
| **Sample/point** | `135` at 10:01 | A single observation in a field |
| **Series** | Requests/s of checkout over time | A set of points by time and entity labels |
| **Row/record** | Row `10:01, checkout=135, payment=92` | Values at the same index/row in a frame |
| **Reduction** | `Max(checkout)=150` | Summarizing many samples of one field into one number |
| **Source aggregation** | `sum by(service)(rate(...))` | Computing across series in Prometheus before returning to Grafana |

**Reduction in Grafana is not by default equivalent to source aggregation.** If you want "total checkout + payment traffic at the current time", you usually need to sum the two series **at the same timestamp** in Prometheus or with equivalent processing, rather than taking `Sum` across all points over time arbitrarily.

## 3. Two Show Modes: Calculate and All values

In applicable panels, **Value options → Show** commonly provides two main directions:

| Mode | Conceptual behavior | Question typically answered |
| --- | --- | --- |
| **Calculate** | Uses a chosen reduction to produce **one representative value per matching field/series** | "What is the last/mean/highest value of each service?" |
| **All values** | Displays **individual values** from matching fields/rows, often with an item limit option | "Which individual records or values are present?" |

Do not assume "Calculate" always produces **only one number for the entire panel**. If the query returns three numeric series (checkout, payment, catalog), the panel may produce **three representative values**, one per series. If you want strictly one system-wide number, aggregate across services in the query or an appropriate transformation.

Conversely, **All values** is not a sum or an average. It tries to preserve individual values for presentation; the actual item count is affected by the frame, display limits, transformations, and visualization.

### 3.1. Concrete Calculation Example

From the table in section 2, reductions **per field** produce:

| Calculation | Checkout | Payment | Meaning |
| --- | ---: | ---: | --- |
| **Last / Last not null** | 150 | 100 | Final value of each series when data is complete |
| **Mean** | 135 | 90.67 | Arithmetic mean of returned points |
| **Min** | 120 | 80 | Lowest level in the point set |
| **Max** | 150 | 100 | Highest level in the point set |
| **Sum / Total** | 405 | 272 | Sum of **sample values** in each field |
| **Count** | 3 | 3 | Number of observations counted per reduction and missing-value rules |

When **All values** is selected, the numbers 120, 135, 150, 80, 92, 100 can be displayed individually. Grouping, ordering, and item naming depend on the data frame and visualization; not every panel type shares the same layout.

**Warning:** `405` and `272` in the Sum row are **not** "405 and 272 requests" in three minutes. They are sums of **sampled requests/s rates**. If intervals between samples are uneven, summing them describes total requests even less. To get total requests in a window, query the counter with `increase()` or a properly defined rate integral.

### 3.2. Why Calculate Does Not Necessarily Mean "Entire Dataset"?

A field may represent only **one service**, **one route**, or **one instance**. Mean on that field computes only over **that field's samples**, rather than combining all routes, services, or every record in the source.

To compute an aggregate **across multiple entities**, define the exact grouping and keys:

- **By service:** `sum by (service)` in Prometheus.
- **System-wide:** `sum(...)` with the right filters and entity set.
- **By route in a table:** group by/transformations can be used if rows carry complete keys.
- **Over time:** reductions such as Mean/Max/Last apply to the provided set of points.

The two dimensions **"across entities"** and **"across timestamps"** must not be mixed up.

## 4. Choosing the Right Calculation

Do not pick "Mean" or "Sum" out of habit. Each reduction answers a different question.

| Common calculation | Suitable question | Warning |
| --- | --- | --- |
| **Last** | What is the value at the last position in the data? | Can be `null` if the end point is missing |
| **Last not null** | What is the latest non-missing value near the end of the dataset? | Can be a **stale sample** if the source stopped updating |
| **First / First not null** | What is the value at the start of the dataset? | Usually not "current"; depends on ordering |
| **Mean** | Arithmetic average of sampled values? | Not automatically a time-weighted average |
| **Min** | Lowest observed level? | Does not tell how long the low level lasted |
| **Max** | Highest observed level? | Sensitive to spikes/outliers; useful when hunting peaks |
| **Sum / Total** | Sum of sample values where addition is meaningful? | Invalid for some units or quantities |
| **Count** | How many samples/values were counted? | Not a request count unless each sample is one request |
| **Difference / Change** if supported | Difference between first/last values per calculation definition | Misused with counter resets or missing data causes errors |

Available calculations and null handling can vary across panels/versions; inspect **Data/Inspect** and explain the measurement rather than relying on names alone.

### 4.1. Last vs. Last not null with Missing Points

Suppose a numeric field contains:

| Timestamp | CPU utilization |
| --- | ---: |
| 10:00 | 0.42 |
| 10:01 | 0.55 |
| 10:02 | `null` |

**Last** may represent the missingness at the end point; **Last not null** takes `0.55` per the rule of skipping nulls. The number `0.55` **does not prove CPU at 10:02 was 55%**. It is only the last non-null value in the available data.

If the exporter has died, a "55%" Stat can create the illusion that the system is still running. When you need to know whether the source is still sending data, check sample freshness, time range, and metrics such as `up` where appropriate. Display **"Unknown / stale data"** rather than forcing a healthy status.

### 4.2. Mean Is the Average of Samples, Not Every Kind of "Average"

With checkout RPS samples `120`, `135`, `150`, Mean returns:

\[
\frac{120 + 135 + 150}{3} = 135\ \text{requests/s}
\]

However, if samples at 10:01 and 10:02 are unevenly spaced, this arithmetic mean **does not necessarily** equal the average over a fixed time interval.

In Prometheus, if the goal is the **average request rate over the entire window**, consider computing directly at the source with an appropriate query window and counter/rate definition rather than defaulting to the Mean of downsampled points on the panel.

### 4.3. Max Finds Peaks but Does Not Show Duration

Suppose p95 latency has a `1.8 s` peak during 30 minutes, while most of the time it is `0.2–0.3 s`. A Stat using `Max` displays `1.8 s` — helpful for highlighting that such a high level occurred. However, it does not show how long the peak lasted. Operators must open **Time series** for that window, or check error rates/logs/traces, before assessing impact.

### 4.4. Sum Is Not Always a Business Total

You can sum:

- Request counts in **non-overlapping** groups over the same time window.
- Used capacity across separate groups when the definition is additive.

You should not arbitrarily sum:

- **RPS samples at different timestamps** and call it total requests.
- **p95 latencies of multiple services** to produce a system-wide p95.
- **Error ratios** of services with unequal traffic and call it an overall error rate.
- Logs containing multiple lines per request and call them failed requests.

Summation requires consistent **units, entity sets, and time scopes**.

## 5. Aggregation Over Time Differs from Aggregation Across Series

This is the easiest point to get wrong when starting with Stat and Gauge.

Suppose Prometheus has two requests/s series: `checkout=120`, `payment=80` at 10:00; increasing to `150` and `100` at 10:02.

**Question A:** "What is the latest value of each service?"

Choose Calculate → Last not null on **each series**, obtaining about 150 and 100 requests/s, assuming data is fresh.

**Question B:** "What is the combined traffic of both services at the latest timestamp?"

You must **sum by service at the same timestamp**, e.g., PromQL:

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service=~"checkout|payment"
  }[5m])
)
```

Then choose Calculate → Last not null for the **summed series**, yielding roughly `250 requests/s` at 10:02. The example query assumes `http_requests_total` is a valid counter and each request is counted without duplication; if checkout and payment both measure the same cross-service request, the **sum of handling counts across two services** is not the count of unique customer requests.

**Question C:** "What is the peak of combined traffic over 30 minutes?"

Aggregate services at each timestamp using the sum query above, then pick **Max** on the summed series. **Do not equate** this result with adding the separate `Max` of each series: the two services may peak at **different timestamps**.

### 5.1. Concrete Numeric Comparison

| Time | Checkout | Payment | Total at timestamp |
| --- | ---: | ---: | ---: |
| 10:00 | 120 | 100 | 220 |
| 10:01 | 150 | 80 | 230 |
| 10:02 | 130 | 120 | 250 |

- **Max of sum over time** = `250`.
- **Max checkout** = `150`, **Max payment** = `120`.
- Adding the two separate Max values gives `270`, **which does not equal the peak of the sum**.

This shows that per-field reduction and cross-series aggregation **cannot have their order swapped arbitrarily**.

### 5.2. Ratios: Divide Sum of Numerators by Sum of Denominators

Suppose during an observation window:

| Group | Requests | Failed requests | Error rate |
| --- | ---: | ---: | ---: |
| Group A | 10 | 1 | 10% |
| Group B | 1,000 | 1 | 0.1% |

Taking the arithmetic mean of the two ratios yields `(10% + 0.1%) / 2 = 5.05%` — **not the system-wide error ratio**.

The true ratio over the entire request set is:

\[
\frac{1+1}{10+1000}\times100\% \approx 0.198\%.
\]

This principle applies when building error-rate dashboards: **sum the numerators sharing the same scope, sum the denominators sharing the same scope, and only then divide**. Do not take the Mean of ratio series or Mean of unequally weighted percentages and call it an overall ratio.

## 6. Configuring Calculate and All values in Common Panels

### 6.1. Stat: One Prominent Number or Multiple Sub-Values

**Stat panel** works especially well for metrics operators need to scan quickly, such as:

- Observed error rate.
- CPU usage per instance.
- In-flight request count.
- Peak p95 over a 30-minute window.

In the panel editor, locate the equivalent of **Value options**:

1. Choose **Show = Calculate** when the goal is reducing points of **each field/series** to one representative value.
2. Choose **Calculation**, e.g., `Last not null` for near-current value or `Max` for range peak.
3. Check **Fields** or field filter settings if present, so the panel does not accidentally pick a technical numeric field.
4. Configure unit, display name, thresholds, and value mappings based on the **post-reduction** value.
5. To view **individual values** instead of a reduction, choose **Show = All values** when supported by the visualization; use an item **Limit** if available to avoid rendering too many items.

**Note:** When a query returns a single instant value per series, Calculate and All values may **look identical** because each series actually has only one value. The difference becomes clear when each field has **multiple points**, or when a table has many rows.

### 6.2. Gauge: Current Level Against a Range

**Gauge** is useful when a quantity has meaningful min/max bounds, such as used capacity vs. allowed capacity or CPU utilization.

With a CPU time series, you can:

- Choose Calculate → Last not null so Gauge displays the latest value.
- Choose Calculate → Max to show the highest level seen in the range.
- Choose All values to render multiple gauges for values/rows, if appropriate.

However, if the label under the Gauge simply reads "CPU", viewers cannot tell whether they are **looking at current or max over 1h**. The title should state the exact reduction, e.g., `Latest CPU` or `Peak CPU — 1 hour`.

**Gauge Min/Max** sets the display range, not the underlying data. Set min=0, max=100 for percentages on a **0–100 scale**, or min=0, max=1 for ratios on a **0–1 scale**, depending on configuration.

### 6.3. Bar gauge: Comparing Entities

**Bar gauge** is often helpful for comparing multiple services, routes, or instances:

- Calculate → Last not null per service: **one bar/service**, reflecting the latest measurement of each series.
- Calculate → Max: **one bar/service**, reflecting the peak in the time range, not current.
- All values: can show **multiple bars for multiple rows/values**, suitable for a small enough set of records; too many items become unreadable.

If a query returns 500 routes, All values can create a dense panel where critical items are hard to find. **Filter in the query**, use `topk()` with a clear definition, or use Table/Explore for detailed investigation. A display limit does not guarantee that hidden values are unimportant.

### 6.4. Table and Time series Have Different Roles

- **Table** works when viewers need **individual records**, multiple accompanying fields, and ranking order. When inspecting individual values without reduction, Table is usually clearer than a multi-tile Stat.
- **Time series** works when the question involves **variation over time**, e.g., when did errors begin rising. A single number like Mean/Max cannot replace a trend graph.
- **Logs** is the right view for reading timestamps and messages, while **Trace waterfall** is right for viewing spans of a trace. Do not force logs/traces into Stat when you actually need to investigate specific events.

## 7. All values: "Individual Values" Means Which Values?

A common misconception is that **All values** always means "one item per service". In reality, the number of items and grouping depend on the **input data shape**.

### 7.1. A Range Query by Service

A PromQL query by service over a 30-minute range can return **hundreds of samples** per service. With All values enabled, the panel may have to process **multiple time points per service**, rather than one value/service.

If the goal is "each service has exactly one latest value", cleaner options are usually:

- **Calculate → Last not null** per series; or
- An **Instant query** when the data source/query fits, returning one value at evaluation time per series.

Remember that **Instant** and **Range** are not just display tweaks: they determine the type and set of results returned by the data source.

### 7.2. A Multi-Row Table

Suppose the result is:

| service | requests_per_second | error_ratio |
| --- | ---: | ---: |
| checkout | 120 | 0.035 |
| payment | 80 | 0.012 |
| catalog | 210 | 0.004 |

To see **each service's error rate**, keep the service name field as context and display only the `error_ratio` field per row. This can be done with Table or an appropriate Bar gauge/Stat, using transformations like **Organize fields** and **Labels to fields** when needed.

If you select Calculate → Mean on the `error_ratio` numeric field, you get the average of three ratios — **not necessarily the total error rate**, and you lose which group has the problem.

### 7.3. Limits to Understand

When displaying individual values:

- **Limit** in Value options (if available) caps rendered items without altering source data.
- Queries may return fewer or more points depending on **time range, step, max data points**, and filter conditions.
- A transformation before visualization can filter or group rows, changing the "dataset" seen by All values.
- For operators to identify entities clearly, preserve appropriate **labels/field names**; displaying a wall of unnamed numbers is hard to use.
- Do not use "All values" as a substitute for **pagination, ranking, or log exploration** when record volume is large.

## 8. Grafana Reductions vs. Prometheus Aggregations

### 8.1. Counter: To Get Request Count in a Window, Use the Right Function

Suppose Prometheus stores a counter metric:

```text
http_requests_total{service="checkout", environment="prod", status="200"}
```

To get requests/s rate:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

To estimate the **counter increase over 30 minutes** accounting for resets:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[30m]
  )
)
```

This is a query with **counter semantics**, not the Sum of sampled requests/s points in Grafana. An `increase()` value may be fractional due to Prometheus extrapolation, even though the source counter tracks discrete events.

If using Stat to display requests over 30 minutes, you can run an **instant query** with `increase(...[30m])` at evaluation time, rather than running a range query of `increase(...[30m])` and taking Sum over overlapping rolling windows.

### 8.2. Gauge: Last, Mean, and Max Can All Be Useful

The gauge metric `http_requests_in_flight` represents the number of requests currently being processed at measurement time. Use:

```promql
sum by (service) (
  http_requests_in_flight{environment="prod"}
)
```

For **near-current state**, pick an Instant query to display per service, or a range query with Last not null if history is needed and freshness is verified.

To know **peak concurrency** in a window, Max on the range result works; however, if asking for the **peak of total concurrent requests across all instances**, aggregate instances **at the same timestamp** first, then take Max of the summed series.

### 8.3. Histogram: p95 Is a Quantile, Not an Average of Quantiles

p95 latency from a classic histogram is computed across buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod",
        service="checkout"
      }[5m]
    )
  )
)
```

The result is **p95 latency in seconds** at the evaluated timestamps. Selecting Calculate → Last not null yields a **near-final p95**; selecting Max yields the **highest p95 among the observed windows**; selecting Mean yields the **arithmetic mean of the p95 values at chart points**, not the p95 of all requests across the entire window.

Never use `Mean` of per-instance p95s to claim a service-wide p95. Aggregate buckets across the proper scope before computing the quantile. For native histograms, expressions may differ from classic histograms.

## 9. Combining Multiple Fields, Transformations, and Overrides

If a panel receives multiple numeric fields (RPS, error ratio, latency), a single **Calculation = Last not null** can apply to each field, yet the **display units of the three fields differ**.

| Field | Latest value | Appropriate unit |
| --- | ---: | --- |
| `checkout_rps` | 120 | requests/s |
| `checkout_error_ratio` | 0.035 | Percent (0.0–1.0) |
| `checkout_p95_seconds` | 0.80 | Seconds (or appropriate duration format) |

**Field overrides** let you attach distinct Units, Display names, Min/Max, and thresholds per field. Do not apply a single global percent unit to the requests/s field just because three numbers share one Stat panel.

**Transformations** modify data frames before visualization rendering:

| Common transformation | Useful for | Risk |
| --- | --- | --- |
| **Filter fields by name** | Keeping only desired fields | Dropping required fields |
| **Organize fields** | Renaming/hiding/reordering table columns appropriately | Hiding identifying labels |
| **Labels to fields** | Turning series labels into columns where suitable | Labels already dropped by the query cannot be recovered |
| **Reduce** | Producing representative values from series/fields | Choosing wrong calculation or losing the time dimension |
| **Group by** | Grouping records by key and computing statistics | Wrong key, double summing, or merging different environments |
| **Join by field** | Joining results by key | Mismatched join if service, route, or timestamp is missing |

If you apply a **Reduce transformation** and then select Calculate in Stat, you may be performing **two reduction steps**. Inspect data after transformations using Table view/Inspect to see where the calculation actually happens.

### 9.1. Reduce Does Not Automatically Combine Arbitrary Queries Meaningfully

Given queries **A = RPS by service** and **B = p95 latency by service**, a transformation receiving both results does not automatically understand you want a "health score". Computing a health score requires defining normalization, operations, units, weights, and targets. Reduction merely summarizes the fields it receives; it does not invent new business semantics.

## 10. Thresholds: Coloring the Computed Value Accurately

In the **Metrics and Thresholds** chapter, you need to know not only what number appears, but also **which exact value is evaluated against thresholds**.

Suppose a Stat panel displays p95 latency:

- Per-minute p95 data: `0.2 s`, `0.3 s`, `1.2 s`, `0.4 s`.
- With Calculate → **Last not null**, Stat value is `0.4 s`.
- With Calculate → **Max**, Stat value is `1.2 s`.

If the red threshold is **0.8 s**, the Stat can show different colors under the two Calculations. **The threshold is not wrong**; the two panels are answering **two different questions**: whether the latest point recovered, versus whether the target was ever exceeded in the range.

### 10.1. Unit and Threshold Must Share the Same Scale

| Query output | Unit | Assumed red threshold | Condition |
| ---: | --- | ---: | --- |
| `0.035` | Percent (0.0–1.0) | `0.01` | Ratio greater than 1% |
| `3.5` | Percent (0–100) | `1` | Ratio greater than 1% |
| `0.80` | Seconds | `0.75` | Latency greater than 750 ms |
| `800` | Milliseconds | `750` | Latency greater than 750 ms |

These are **example thresholds**, not default SLOs. For a given measurement, changing the display unit must not alter the operational criterion. If you switch a query from seconds to milliseconds, you must update the threshold value accordingly.

### 10.2. Absolute vs. Percentage-of-Range Thresholds

In Grafana, besides **Absolute** threshold mode, some visualizations/versions also have a **Percentage** threshold mode based on the **Min/Max range**. This is **not the same** as your metric being an error percentage.

For example, on a Gauge with Min = 0, Max = 200 and a threshold at **80% of range**, the numeric threshold may correspond to `160`. If Max is changed to 500, that same 80% of range becomes `400`. For SLA/SLO metrics requiring fixed operational thresholds, verify whether you are using **Absolute** values or **percentage of axis domain**.

**Important boundary:** green/red colors on Stat, Gauge, or Bar gauge are **visual formatting**, not a **Grafana Alerting rule**, notification channel, or evaluation schedule. To alert, configure and test alerting separately per operational requirements.

### 10.3. Value Mappings and No Value Do Not Alter Data

Value mappings can turn `true` into `Healthy`, or status numbers into friendly labels. They change **presentation**, not query meaning. In particular:

- Do not map `No data` to "Healthy" without evidence.
- Do not treat `Last not null` from a very old sample as current state.
- If a panel is green due to low Mean, inspect Max and Time series before concluding there were no spikes.
- All `NaN`, `Inf`, or query errors must be investigated at the source and formula.

## 11. Metrics, Logs, and Traces Require Different Forms of Presentation

### 11.1. Prometheus: From Many Metric Samples to Representative Numbers

Prometheus excels at querying quantitative series. For example, to compare **latest RPS by service**, use:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

In Bar gauge, choose Calculate → Last not null over the series to get **one bar per service**, then verify against the raw query in Explore. If the query is executed as Instant, each service may already have only one sample; Calculate and All values will then show little difference.

### 11.2. Loki: All values Does Not Replace a Log Reader

A Loki query can retrieve log lines:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

When the goal is reading **individual messages**, timestamps, labels, and JSON payloads, use **Logs view or Table/Explore** appropriately. Avoid forcing many log lines into Stat → All values just to "show everything", as viewers lose context, event ordering, or hit item limits.

If you need a quantitative metric such as **count of timeout log lines per five-minute window**, use a LogQL metric query:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

This is the **count of matching log lines in each 5-minute window**, not automatically total failed HTTP requests. In Stat, `Last` or `Max` on the resulting series can answer "how many log lines in the latest window" or "how many log lines in the peak window". Taking `Sum` of overlapping windows **can double-count**, so do not call it unique total logs over the whole time range.

### 11.3. Tempo: Each Trace Is Evidence, Not a Generic Sample

Tempo is used to query and analyze **traces/spans**. When the goal is seeing which services a request traversed, use the **trace waterfall**; to find slow traces, use Explore/TraceQL as supported by your environment.

Do not take durations of a few retrieved traces, compute **Mean**, and call it the average latency of all requests. Tracing may use **sampling**, and search results are not guaranteed to represent all traffic. For system-wide latency metrics, use representative metrics or a verified trace-to-metrics pipeline.

Data links can connect from Stat/Error rate to Loki logs and from logs containing `trace_id` to Tempo, but must **preserve the exact service, environment, time range, and access permissions**.

## 12. Time, Sampling, and Resolution Affect Reductions

When selecting Calculate → Mean or Max, the panel computes only over **data received after querying and transformations**. That can differ from the complete underlying raw data.

For example:

- A `Last 15 minutes` dashboard has roughly 30 points.
- A `Last 24 hours` dashboard may receive around 500 points after source step/downsampling handling.
- A `Last 30 days` dashboard may return even sparser points.

If a spike lasts 10 seconds while points are evaluated every 2 minutes, **Max** on returned points can miss the spike. When reliable peak detection is required, use an appropriate source-side query and resolution matching the target event duration rather than blindly trusting Max on sparse points.

### 12.1. Prometheus Window Semantics

A query:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

returns **requests/s computed over a five-minute window at each evaluation timestamp**. Choosing Calculate → Max on this series gives the **highest of the five-minute rate values received by the panel**, not the highest instantaneous per-second rate in real time.

For total requests over 24 hours, use an appropriate counter calculation (e.g., `increase(...[24h])`) and verify the query range matches. For a 24-hour error ratio, define numerator/denominator over the exact 24 hours before displaying.

### 12.2. Absolute Ranges for Reproducible Comparisons

When testing Calculate and All values, use an **absolute time range** containing data so values do not shift merely because "Last 15m" advances with the clock.

Record:

- Data source and organization being queried.
- Metric and labels (`service`, `environment`, `route` if any).
- Time range/step/query interval.
- Calculation and input value count.
- Applied transformations/field overrides.

When re-running in Explore, keep the exact same conditions. If the backend has aged out retention or ingested late data, results may still differ even with unchanged panel settings.

## 13. Lab Exercise: Comparing All values and Calculate on the Same Data

**Goal:** directly observe the difference between "showing individual values" and "summarizing values", then decide the display mode that fits the operational question.

**Prerequisites:** A lab with Grafana and a Prometheus (or compatible) data source having at least one time-varying metric. Examples assume `http_requests_total` and labels `service`, `environment`; substitute real metrics/labels after checking in Explore.

### Step 1 — Inspect the Input Query

In Explore with Prometheus, run:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Pick an **absolute range** with traffic. Ensure there is at least one series and multiple points over time. If two services are unavailable, use a real metric/label with data.

Record series count, time range, and a few check points. This query measures **requests/s**, not total request count.

### Step 2 — Create a Stat with Calculate = Last not null

1. Add a panel and choose the **Stat** visualization.
2. Use the exact query from Step 1, Range query type for multiple points.
3. In Value options, choose **Show → Calculate**.
4. Select **Calculation → Last not null**.
5. Set Unit requests/s and keep `service` info in the display name.
6. Observe whether each service gets one representative value.

**Interpretation:** This is the latest non-missing value **per series**, not necessarily "current request rate" if data is stale or the query was interrupted.

### Step 3 — Switch to Calculate = Mean, Max, and Sum

Keep the query and time range unchanged and test in order:

| Calculation | Question to answer | What to verify |
| --- | --- | --- |
| Last not null | What is the latest non-null sample of each service? | Is the timestamp still fresh? |
| Mean | Average of returned points per service? | Resolution, rate window, sampling |
| Max | Peak among received points per service? | Could a spike have been missed by query step? |
| Sum | What is the sum of sampled RPS levels? | Must not be called total requests |

While switching calculations, record the displayed number for at least one service. Use **Table view/Inspect** if available to cross-check input points.

### Step 4 — Switch to All values

Keep the exact same input data and pick **Show → All values**. Observe how many items are created. If **Limit** is available, set a small value to see the display cap; then try a larger safe value in a lab without sensitive data.

Answer:

- Is there still one item/service, or multiple items per field?
- Is item order chronologically meaningful?
- Can you easily recognize the service name and timestamp of each value?
- Would the panel remain useful if series or point counts grew 100×?

**Expected:** On a multi-point range query, All values can produce many items and differ greatly from Calculate. On an instant query with one point/series, the two modes may look almost identical; that is a consequence of input data shape, not a Grafana bug.

### Step 5 — Try Bar Gauge and Table

Create a Bar gauge panel with the same query:

1. Select Calculate → Last not null for one bar per series.
2. Select Calculate → Max and observe bars increasing compared to Last.
3. Compare with All values and note readability.
4. To view all values by timestamp, try **Time series or Table** rather than setting a huge Limit.

### Step 6 — Add Meaningful Thresholds

For a suitable metric like error ratio, replace the query with:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

If the query returns a **0–1** ratio, select **Percent (0.0–1.0)**. Set an illustrative threshold **0.01** (1%) in absolute threshold mode if appropriate. Compare colors of **Last not null** and **Max** over the same fluctuating range.

Explanation: if Last = 0.5% while Max = 2%, one panel may be green and the other red, because **they measure two different summary quantities**. Never decide which color config is right without first defining the operational question.

If the query has no error series or total traffic equals 0, handle and note missing data; do not declare 0% without a confirming measurement.

### Step 7 — Save, Reload, and Compare

Save the dashboard and reload. Verify Calculation/Show/Limit/Unit/Threshold remain intact. If the dashboard is managed via **provisioning**, changes must be updated in the proper source file via the sync workflow; UI edits do not necessarily persist after redeployment.

Use an account with viewer permissions to confirm panels can still query data sources; **variables are not an authorization mechanism**.

### Step 8 — Record Lab Results

| Item | Status to record |
| --- | --- |
| Query, data source, metric, and labels | … |
| Time range, step/interval | … |
| Number of series and points per series | … |
| Calculate → Last not null | … |
| Calculate → Mean / Max / Sum | … |
| Show → All values, Limit | … |
| Unit and thresholds applied | … |
| Why differences did or did not appear between modes | … |
| Evidence from Explore/Inspect | … |
| State after Save/reload | … |

**Pass criteria:** learners can explain **which field's points are being summarized**, why Sum of requests/s is not total requests, and pick the display mode fitting the operational question.

## 14. Common Issues and Diagnosis

| Symptom | Causes to check | Verification step |
| --- | --- | --- |
| Stat shows three numbers even with Calculate selected | Query returns three series/fields; Calculate applies per field | Check series labels; aggregate at source if one number is needed |
| All values produces hundreds of tiles | Range query returns many samples/field | Limit reasonably, switch to Calculate or Time series/Table |
| All values looks nearly identical to Calculate | Each series has only one sample, e.g., instant query | Check query type and point count |
| Stat `Sum=405` called 405 requests | Summed 120, 135, 150 **requests/s** samples | Use `increase()` if wanting request count in window |
| Mean of error ratios differs from system-wide error ratio | Groups have unequal traffic/denominators | Sum numerators, sum denominators, then divide |
| Max of sum is smaller than sum of Maxes | Series peaks do not coincide in time | Sum at each timestamp first, then take Max |
| Last not null stays green even after exporter dies | Last non-null value is stale | Check timestamp/freshness and `up`/source health |
| Mean is low despite large spike | Mean blurs short spikes | Check Max and Time series at proper resolution |
| Stat error rate shows 0.035% instead of 3.5% | Chose Percent (0–100) for a 0–1 ratio | Fix Unit to match query output |
| Threshold 80% mistakenly sets 80% error rate | Using percentage of Min/Max range | Distinguish range-% threshold from percent metric |
| Color changes between Max and Last | Two calculations produce two different results | Clarify panel goal and pick right reduction |
| Metrics query has no data yet Stat shows 0 | Value mapping or missing-data coercion | Separate 0/null/No data/NaN |
| Grafana panel looks different from Explore | Different time range, step, variables, Reduce transformation | Compare data frames before/after transformations |
| Bar gauge missing service name | Labels dropped by aggregation or field display name lacks context | Check PromQL grouping and field naming |
| After dashboard update, settings revert to default | Provisioning overwrites UI edits, missing Save/permissions | Check dashboard source and version |

## 15. Decision Checklist Before Publishing a Dashboard

For each Stat/Gauge/Bar gauge, verify:

1. **Question:** do you need one representative value, one value per entity, or all values?
2. **Data:** is the query range or instant; how many frames, fields, series, rows?
3. **Reduction scope:** computed over time points of which field, or already aggregated across series at the source?
4. **Calculation:** do Last, Last not null, Mean, Max, Sum, Count match the semantics?
5. **Unit:** are requests/s, total requests, seconds, bytes, fraction of 1, or percent 0–100 consistent?
6. **Thresholds:** do thresholds apply to the computed number, on the right scale, reflecting agreed policy?
7. **Missing values:** is `0` separated from `null`, `No data`, stale samples, and `NaN`?
8. **Resolution:** do time range, step, and `rate()` window affect Max/Mean?
9. **Labels:** do they still identify service, instance, route without double-counting entities?
10. **All values:** are there too many items; should Table or Time series be used instead?
11. **Evidence:** were results verified in Explore/Inspect using identical time range and query?
12. **Links:** can you navigate from an anomalous metric to Loki logs/Tempo traces with proper context?
13. **Maintenance:** was the dashboard saved, permissions checked, and provisioning updated with the official configuration?

## 16. Self-Check Questions

**Q1.** A Time series has three CPU values: 50%, 65%, 40%. What does Stat with Calculate → Max display? How does All values differ?

*Answer:* Max displays 65% as the representative value; All values attempts to display 50%, 65%, 40% individually if the frame and panel support it.

**Q2.** Over 5 minutes, a Prometheus query returns 20 requests/s values. Does picking Sum in Stat yield total requests?

*Answer:* No. That is the sum of **rates at evaluated timestamps**. To get counter total over a window, use an appropriately defined query such as `increase()`.

**Q3.** Two services have error ratios of 10% and 0.1%. Can you take the Mean of the two ratios to report overall error rate?

*Answer:* No, if the services handle different request volumes. Summing failed requests and total requests in the same scope before dividing produces the true overall ratio.

**Q4.** A Stat using Last not null shows a green 55% CPU value, but the newest sample is one hour old. Is there sufficient basis to call the service currently healthy?

*Answer:* No. Check data freshness, collector health, and appropriate health metrics; Last not null can retain stale values.

**Q5.** Why does a Bar gauge have three bars when Show = Calculate?

*Answer:* The query likely returns three series/fields; Calculate reduces **each field** to one value rather than collapsing the entire panel into a single number.

**Q6.** A red threshold of 0.01 on a 0–1 error ratio equals what percentage?

*Answer:* 1%. If the query returns a 0–100 scale, the equivalent threshold must be 1 when using absolute thresholds.

## 17. Summary

**All values** and **Calculate** address two distinct needs. **All values** helps viewers keep individual observations in suitable visualizations; **Calculate** picks a reduction to create **one representative value per field/series**. Both receive data from queries and applied transformations, so results depend on data frame structure, series count, time range, and resolution.

To design trustworthy metrics and threshold dashboards, define the **entity**, **quantity**, **time range**, **aggregation**, **unit**, and **thresholds** accurately. `Mean` of ratios is not automatically the overall ratio; `Sum` of rates is not total events; `Max` does not tell how long a peak lasted; `Last not null` does not guarantee fresh data. When proving what happened, combine Stat/Gauge with Time series, Explore, and drilldown links to logs/traces.
