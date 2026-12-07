# Choosing Units, Legends, and Missing Data Representations

## Lesson Objectives

A Grafana dashboard can have completely valid PromQL and still mislead viewers. For example:

- `rate(http_requests_total[5m])` is calculated in **requests/second**, yet the panel is labeled "requests", leading readers to think it is a total request count.
- An error ratio of `0.025` is displayed as "0.025%", when on a 0–1 fraction scale it is actually **2.5%**.
- Two different `instance` series share the legend "CPU", making it impossible to tell which line belongs to which host.
- An exporter stops sending metrics for 10 minutes, yet the chart **connects lines across the gap**, creating the illusion of normal operation.
- A Stat panel shows `0` for an empty cell, leading the operations team to believe real errors are zero.

These problems sit at the boundary between **data semantics**, **PromQL output**, and **Grafana presentation**—they cannot be solved merely by picking nicer colors.

This lesson belongs to the **Grafana** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The module covers Prometheus operations from the time-series data model, scraping, service discovery, and relabeling to PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. The focus of this lesson is **picking the right units, writing legends that identify entities, and representing missing data without disguising it as healthy values**.

After this lesson, you will be able to:

1. Distinguish **PromQL values**, **true units and scales**, and panel **display units**.
2. Configure `Standard options → Unit / Decimals / Display name / No value` and use field overrides when series carry different meanings.
3. Choose properly between `percent (0.0–1.0)` and `percent (0–100)`; understand bytes, bits, seconds, milliseconds, requests/s, CPU cores, and Unix timestamps.
4. Design legends using `job`, `instance`, `cluster`, `namespace`, and `route`; distinguish Prometheus query-editor legend templates from field display names.
5. Use List/Table legends and `Last`, `Min`, `Max`, and `Mean` calculations, and recognize when they mislead.
6. Distinguish **samples with value 0**, **null**, **NaN**, **no series**, **stale samples**, and **query/datasource errors**.
7. Configure gap rendering via `Connect null values`, `Disconnect values`, `Show points`, and `No value` without hiding monitoring outages.
8. Use `up`, `absent`, `absent_over_time`, `unless`, `count_over_time`, and heartbeat age to build **data presence evidence** alongside value panels.
9. Verify data with Grafana Explore/Query Inspector and compare results against the Prometheus API without confusing query step, `$__rate_interval`, and scrape count.

> **Version note:** This lesson uses concepts and option names from **current Grafana** documentation; button locations, legend modes, colors, and visualization types may vary by version or plugin. Always verify against your team's actual panels. Metric names not part of default exporters are marked **illustrative**; do not assume they exist automatically in TSDB.

## 1. Three Layers to Separate Before Editing a Dashboard

```mermaid
flowchart LR
    A["Exporter: Counter/Gauge/Histogram + labels"] --> B["Prometheus scrape, TSDB"]
    B --> C["PromQL: rate / ratio / quantile / aggregate"]
    C --> D["Grafana data frame: time, series, values"]
    D --> E["Unit / Display name / Legend / Null behavior"]
    E --> F["Time series / Stat / Table / Gauge"]
    F --> G["On-call engineer understands system state"]
```

### 1.1. Metric Layer — What Was Actually Measured

```text
http_requests_total{cluster="prod-a",job="api",instance="api-1:8080"} 12000
node_memory_MemAvailable_bytes{instance="node-1:9100"} 8589934592
local_backup_last_success_timestamp_seconds{task="daily-backup"} 1796100000
```

These numbers are **illustrative data**. At this layer:

- `http_requests_total` is a Counter (cumulative request count), not requests/second.
- `node_memory_MemAvailable_bytes` is a Gauge (available **bytes** at scrape time).
- `local_backup_last_success_timestamp_seconds` is a Gauge storing **Unix seconds** of a business event, distinct from the scrape sample timestamp.

### 1.2. PromQL Layer — What the Data Was Transformed Into

```promql
# Requests/second.
sum by (cluster, job) (
  rate(http_requests_total[5m])
)

# Capacity in GiB if intentionally converted inside the query.
node_memory_MemAvailable_bytes / 1024^3

# Age of last backup success, in seconds.
time() - local_backup_last_success_timestamp_seconds
```

If the query already **divided bytes by 1024³**, the result is **GiB**. If the panel then sets Unit to `bytes (IEC)`, Grafana treats `8` as 8 bytes and formats it unexpectedly. That is a **double conversion or mismatched base unit** error.

### 1.3. Grafana Layer — Changes **Display**, Never Repairs Underlying Data

According to Grafana documentation, `Standard options` change how fields are **formatted for display**. Picking `Unit = bytes`, `Unit = percent`, `Decimals = 2`, or `Display name` does not make Prometheus recompute `rate`, fill missing samples, or fix bad labels in TSDB.

For example, when PromQL returns `0.025`:

| Query Actually Returns | Display Unit | What the Viewer Sees |
|---:|---|---|
| `0.025` | Percent (0.0–1.0) | **2.5%** |
| `0.025` | Percent (0–100) | **0.025%** |
| `2.5` | Percent (0–100) | **2.5%** |
| `2.5` | Percent (0.0–1.0) | **250%** |

Your choice must match **what the expression returns**, not what number the dashboard author wishes to see.

## 2. Configuring Unit: Confirm Quantity, Scale, and Time

### 2.1. Path in the Panel Editor

For `Time series`, `Stat`, `Gauge`, or `Table` panels supporting Standard options:

1. Open the dashboard and click **Edit** on the panel.
2. Inspect the Query to verify the exact PromQL expression and datasource.
3. Under **Standard options**, pick the **Unit** matching **what the query currently returns**.
4. Configure **Decimals**, **Display name**, **No value**, and min/max as needed.
5. If one panel contains fields with different units, create **Overrides** by field name, regex, query, or label so each field has the right unit.
6. Check tooltips, legends, y-axes, and Stat values before clicking **Save**.

Note: setting Unit **does not modify raw time series** in Prometheus. To change actual numeric values (e.g., seconds → milliseconds for a recording rule), perform the math in PromQL or downstream transformations and update the unit accordingly.

### 2.2. Quick Reference Table of Units

| Quantity / PromQL | Raw/Query Unit | Suggested Grafana Unit | Common Mistake |
|---|---|---|---|
| `node_memory_MemAvailable_bytes` | **bytes** | Bytes (IEC), auto-scales to MiB/GiB | Dividing by `1024³` and still choosing Bytes. |
| `rate(node_network_receive_bytes_total[5m])` | **bytes/s** | Bytes/sec (IEC or SI per convention) | Choosing Bits/sec unaware Grafana converts formatting. |
| `8 * rate(..._bytes_total[5m])` | **bits/s** | Bits/sec | Multiplying by 8 and applying a byte-to-bit unit conversion again. |
| `rate(http_requests_total[5m])` | **requests/s** | Requests/sec or appropriate `/s` unit | Labeling as total Requests. |
| `increase(http_requests_total[1h])` | **requests in 1h** | Requests/none (count) | Labeling as requests/s. |
| `histogram_quantile(0.95, ...)` from seconds histogram | **seconds** | Time → seconds (displays ms when small) | Picking milliseconds when the query returns seconds. |
| `time() - last_success_timestamp_seconds` | **seconds duration** | Duration (seconds) | Picking Date/time timestamp. |
| `last_success_timestamp_seconds` | **absolute Unix seconds** | Date/time from Unix seconds | Picking duration and misreading. |
| `sum(rate(node_cpu_seconds_total{mode!="idle"}[5m]))` | **CPU seconds/s ≈ cores** | None / CPU cores (custom label) | Showing % for core counts. |
| `1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))` | **0–1 fraction** | Percent (0.0–1.0) | Choosing Percent (0–100) without multiplying by 100. |
| `100 * (1 - avg(rate(...)))` | **0–100 percent** | Percent (0–100) | Choosing Percent (0.0–1.0). |
| `up` | **0 or 1** | None/short; Value mappings `0→DOWN,1→UP` | Using % and inferring service health. |

Note: exact Unit dropdown labels vary slightly by Grafana version; pick **the right family and scale**, not just matching text fragments.

### 2.3. Bytes, KiB/MiB/GiB, and Bits

`node_memory_MemAvailable_bytes = 8589934592` equals **8 GiB** because `1 GiB = 1024³ bytes`.

Two clean representations:

```promql
# Recommended: preserve base unit from the exporter.
node_memory_MemAvailable_bytes{job="node"}
```

In Grafana select **Bytes (IEC)**, and the panel formats it as `8 GiB`. Alternatively:

```promql
# Already converted at the PromQL layer.
node_memory_MemAvailable_bytes{job="node"} / 1024^3
```

Now the query returns `8` in GiB; choose **custom unit GiB** or label the axis clearly as GiB—**do not choose Bytes**.

For network traffic, distinguish:

```promql
# Bytes/second.
rate(node_network_receive_bytes_total{device="eth0"}[5m])

# Bits/second.
8 * rate(node_network_receive_bytes_total{device="eth0"}[5m])
```

If Grafana formats bytes/s as bits/s, check whether the display unit already multiplies by 8 before adding `*8` in PromQL. **Never convert twice.**

### 2.4. CPU: Cores vs. Host Utilization Percentage

```promql
sum by (instance) (
  rate(node_cpu_seconds_total{mode!="idle"}[5m])
)
```

Summing across CPU cores might return `2.3`, meaning roughly **2.3 cores in use**; it does **not mean 230% host CPU utilization** on a 0–100% scale.

To get average busy fraction across CPUs:

```promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
```

The result is a **fraction** typically between 0 and 1; Grafana should use Percent (0.0–1.0). On multi-core hosts, this gives average utilization across available CPU samples, not absolute core counts. Account for scrape labels and CPU hotplug when precision matters.

### 2.5. Histogram Quantiles Are Durations, Not Percentages

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

A result of `0.28` is an **estimated p95 latency = 0.28 seconds**, not "95%", "0.28%", or "28%". The `0.95` argument specifies **which quantile**, while the returned value carries the **underlying observation unit**.

Native histograms differ from classic ones during aggregation (no `le`):

```promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
```

If the native histogram Counter measures seconds, the output is still **seconds**. Choose a time unit (seconds), or multiply by 1000 in the query and choose milliseconds—never both.

### 2.6. Unix Timestamps vs. Duration vs. Sample Timestamp

```promql
local_backup_last_success_timestamp_seconds{task="daily-backup"}
```

Returns Unix seconds of **when the business task last succeeded**; pick Date/time from Unix seconds to display the completion date and time.

```promql
time() -
local_backup_last_success_timestamp_seconds{task="daily-backup"}
```

Returns **seconds elapsed** since completion; pick Duration (seconds), not Date/time.

Meanwhile:

```promql
time() - timestamp(local_backup_last_success_timestamp_seconds)
```

measures the **age of the sample Prometheus selected**, not the age of the backup event. These two values diverge dramatically if an exporter keeps exposing an old timestamp value on every scrape.

## 3. Decimals, Min/Max, Thresholds, and Formatting Options

### 3.1. Decimal Places Do Not Increase Precision

`Decimals = 2` formats `0.123456` as `0.12` in the chosen unit. It does not truncate the underlying **PromQL value stored in TSDB**. Conversely, `Decimals = 6` does not make histogram interpolation any more accurate.

Example:

| PromQL Value | Unit | Decimals | Illustrative Display |
|---:|---|---:|---|
| `0.2547` | Percent (0–1) | 1 | `25.5%` |
| `0.2547` | Percent (0–1) | 3 | `25.470%` |
| `0.38244` | Seconds | 1 | May auto-scale to `382.4 ms` per formatter |
| `8589934592` | Bytes (IEC) | 2 | `8.00 GiB` |

When using tight thresholds, do not assume the rounded number shown in the legend is the exact number evaluated by alert rules or PromQL comparisons.

### 3.2. Min, Max, and Colors Do Not Clamp Over-Threshold Data Into Safe Values

In `Standard options`, **Min/Max** affect visual scales, proportional color gradients, or Gauge/Bar gauge bounds; they do not clamp true Prometheus values by default.

For instance, a CPU percentage panel might set `Min=0, Max=100` for **0–100** data. If the raw query returns a 0–1 fraction while Max=100, the gauge looks almost empty even at 90% CPU. Decide the **PromQL scale** first, then set Min/Max to match:

| CPU Query Returns | Unit | Matching Min / Max |
|---|---|---|
| `0.9` | Percent (0–1) | Raw scale 0–1, or auto where appropriate |
| `90` | Percent (0–100) | Raw scale 0–100 |

Red/yellow display thresholds must also match the **raw scale** of the field value: `0.9` in a fraction is completely different from `90` on a 0–100 scale. For Prometheus alerting rules, thresholds come from **PromQL inside the rule**, untouched by panel colors.

### 3.3. Y-Axes: One Unit or Two?

A panel has:

```promql
# Query A: throughput in requests/s.
sum by (job) (rate(http_requests_total[5m]))

# Query B: p95 latency in seconds.
histogram_quantile(0.95, sum by(job,le)(rate(http_request_duration_seconds_bucket[5m])))
```

These are **two different dimensions**: requests/s and seconds. Putting both on the **same Y-axis** unexplained causes confusion:

- Prefer **two separate panels**: Throughput and p95 latency.
- If correlating in one panel, use **Field overrides** to assign distinct Units and Y-axis placements with clear **axis labels** and distinct colors/line styles.
- Never use `Stack series` across different units; adding requests/s to seconds has no mathematical meaning.

### 3.4. Field Overrides Target a Subset of Fields

Common override selectors include: **field name**, **regex field name**, **query**, or **field type**. Use them when one panel returns series with different units or needs per-series formatting.

Example with Query A returning `cpu_busy_ratio` and Query B returning `memory_available_bytes`:

- Query A → Unit **Percent (0–1)**.
- Query B → Unit **Bytes (IEC)**, optionally placed on the right Y-axis.
- Use clear legends like `CPU busy · instance` and `Mem available · instance`.

**Do not** apply a single Unit across all fields if they carry different semantics; `Standard options` apply to all matching fields by default, while overrides customize per group.

## 4. Legends: Readers Need to Know Which Entity Owns Each Series

### 4.1. A Metric Name Alone Cannot Distinguish Multiple Time Series

Example query:

```promql
sum by (cluster, job, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

may return:

```text
{cluster="prod-a",job="api",instance="api-1:8080"} 125
{cluster="prod-a",job="api",instance="api-2:8080"} 90
{cluster="prod-b",job="api",instance="api-1:8080"} 70
```

If the legend only shows `api`, all three lines **share the same label** and viewers cannot tell `api-1` in `prod-a` from `api-1` in `prod-b`. Worse, during an incident on-call may inspect the wrong cluster.

A useful legend reflects **the entity and disambiguating labels**:

```text
prod-a / api-1:8080
prod-a / api-2:8080
prod-b / api-1:8080
```

### 4.2. Legends in the Prometheus Query Editor: Auto, Verbose, Custom

The Grafana Prometheus datasource query editor offers:

| Mode | Behavior | When to Choose |
|---|---|---|
| **Auto** | Shows distinguishing labels, hiding common ones | Simple dashboards with few series. |
| **Verbose** | Shows more label names and values | Debugging labels or label schema changes. |
| **Custom** | Custom template such as `{{cluster}} / {{instance}}` | Production operational panels needing stable, readable names. |

Example custom legend:

```text
{{cluster}} / {{instance}}
```

With the sample series, this produces cluster-and-instance legends. Some query editor versions name this `Legend` or `Legend format`; the `{{label_name}}` placeholder syntax is standard for Prometheus datasources.

**Important:** Legend format in the query editor only changes **display names**; it cannot add `cluster` or `instance` back to PromQL results if `sum by(job)` aggregated them away.

### 4.3. The Cost of Dropping Labels Before Display

```promql
# Only job remains in the output:
sum by (job) (
  rate(http_requests_total[5m])
)
```

After this aggregation, `{{cluster}} / {{instance}}` **will not populate** because PromQL no longer retains those two labels. Update the grouping if you need per-instance comparisons:

```promql
sum by (cluster, job, instance) (
  rate(http_requests_total[5m])
)
```

Thus designing legends serves as a **label-contract check**: if identifying labels are missing, revisit the business question and PromQL rather than manually typing a misleading static name.

### 4.4. Pick Only the Necessary Labels to Avoid Cluttered Legends

You do not need to print every scraped label:

```text
{cluster="prod-a",environment="production",job="api",instance="api-1:8080",
 service="api",endpoint="metrics",replica="prom-a",pod_uid="..."}
```

When a panel plots dozens of series, printing every label makes the legend unreadable. Choose the exact identifying key viewers need:

- Per-instance: `{{cluster}} / {{instance}}`.
- Per-Pod: `{{cluster}} / {{namespace}} / {{pod}}`.
- Per-route: `{{job}} · {{route}}`, adding `cluster` in multi-cluster setups.
- Per-service: `{{cluster}} / {{namespace}} / {{service}}`.
- Per-HTTP status class: `{{job}} · {{status}}` (if `status` remains in query output).

Avoid putting `request_id`, `session_id`, or `user_id` into metric labels just to get detailed legends: unbounded labels cause **cardinality explosion** at ingest time and can expose unnecessary identifiers on dashboards.

### 4.5. Designing Legends Across Multiple Clusters and Tenants

If `instance` is a private IP, two clusters can share `instance="10.0.0.8:9100"`. A legend of just `{{instance}}` **collides**.

```text
prod-a / 10.0.0.8:9100
prod-b / 10.0.0.8:9100
```

In multi-tenant setups, `tenant` may also be needed for disambiguation, though only display information viewers are authorized to see. Legend formatting **never replaces** backend datasource/tenant access controls.

### 4.6. Display Name in Standard Options and Grafana Field Variables

Beyond Prometheus query editor Legend format, Grafana offers **Standard options → Display name** for fields, supporting field metadata expressions. Examples from documentation:

| Display Name Syntax | Meaning |
|---|---|
| `${__field.name}` | Base field name without labels |
| `${__field.displayName}` | Default field name including label context |
| `${__field.labels}` | All field labels |
| `${__field.labels.instance}` | Only the `instance` label value |
| `${__field.labels.cluster} / ${__field.labels.instance}` | Concatenates cluster and instance when both exist |
| `${__field.labels.__values}` | List of label values |

Example in the Display name box:

```text
CPU · ${__field.labels.cluster} / ${__field.labels.instance}
```

On a field with both `cluster` and `instance`, the panel can display `CPU · prod-a / node-1:9100`.

**Note:** `{{instance}}` syntax in **Prometheus legend templates** is different from `${__field.labels.instance}` in **Grafana Display name**. Use each in its proper place and do not mix them up.

### 4.7. Precedence Order and Debugging Legends

A single query can simultaneously have:

- Prometheus query editor **Custom Legend**.
- Standard options **Display name**.
- One or more **Field overrides** altering Display name.
- **Transformations** renaming fields.

When legends render unexpectedly, check **every layer** in panel evaluation order. A specific override can hide the name set by the query legend.

Never give two distinct series the exact same legend and assume they are the same series in TSDB. Legend text is **presentation metadata**; Prometheus series identity always rests on metric name plus full labelset.

## 5. Legend List, Table, Placement, and Values

### 5.1. List vs. Table

In **Time series** visualizations, the `Legend` section allows configuring:

- **Visibility:** show/hide legend.
- **Mode = List:** compact, easy-to-scan list of series names.
- **Mode = Table:** table of series names with selected summary values.
- **Placement = Bottom/Right:** layout placement.
- **Values:** append calculations such as Last, Min, Max, Mean per available options.
- **Limit/Overflow/Width:** bound item count and legend space when many series exist.

A panel with 4 series and long legends fits List/Bottom well; a diagnostic panel with 15 instances fits Table/Right with `Last` and `Max` for quick comparison.

### 5.2. Numbers in the Legend Summarize **Only the Data Points the Panel Received**

Suppose a panel loads a time range and receives samples:

```text
Instance A CPU%:
12:00 → 40
12:01 → 80
12:02 → 60
```

A Table legend might show:

| Calculation | Illustrative Value | Meaning |
|---|---:|---|
| Last | 60 | Final sample in available data |
| Min | 40 | Lowest value across retrieved panel range |
| Max | 80 | Highest value across retrieved panel range |
| Mean | 60 | Arithmetic mean of **points included in the calculation** |

With `rate` or `histogram_quantile` queries, the `Mean` of points over time **is not automatically equal** to overall mean latency or request-weighted mean. It can be the **average of per-timestamp p95 estimates**, not the aggregate p95 of the entire span.

### 5.3. Last and Last (not null) Can Mask Missing Data

A series:

```text
12:00 → 10
12:01 → 12
12:02 → null
12:03 → null
```

Depending on which reducer the panel supports:

- **Last** may reflect the final value being `null`.
- **Last (not null)** may still display `12` even though **the two most recent timestamps have no measurement**.

Thus a Stat panel using "Last non-null" on a health metric can make the **current** status appear to be 12 even after data stopped arriving. When freshness matters, add an `up` panel, `timestamp(metric)`, `time()-timestamp(metric)`, or missing-raw-sample alerts.

### 5.4. Table Sorting Is Not "PromQL Top N"

In a Legend Table, viewers can sort by Last or Max. That is **display sorting** of series already returned by the query, not equivalent to:

```promql
topk(5, some_metric)
```

`topk(5,...)` filters elements inside **PromQL** at each evaluation timestamp; legend sorting merely reorders rows already present. If you use `topk(5,...)` in a range query, Top 5 membership can shift over time and draw **more than 5 lines**.

### 5.5. Avoiding Too Many Lines and Colliding Legends

When hundreds of containers exist:

- Use dashboard variables `cluster`, `namespace`, and `job` to scope queries as needed.
- Choose the right `sum by(...)` granularity: per-service vs. per-instance.
- Use label/field visibility filters **only to focus visual attention** when full data is still required in the panel.
- Do not think hiding a series in the legend reduces Prometheus query cost; the data has already been fetched.
- Consider recording rules for repeated expensive aggregations.

In short, the best legend is **not the longest one**, but one that **cleanly distinguishes meaningful series**, stays consistent across views, and stays readable during an incident.

## 6. "Missing Data" Has at Least Six Distinct States

Before configuring how nulls are drawn, identify the **root cause** of the gap. A blank chart is not necessarily a broken exporter; a continuous line does not prove no samples were lost.

| State | What Exists in Prometheus/Grafana? | Example | How to Represent It |
|---|---|---|---|
| **True zero** | Valid sample with value `0` | Queue depth = 0; error rate = 0 | Draw line at 0; show `0` with unit. |
| **Null in data frame** | Field has timestamp with null value | SQL source emits NULL for a time bucket | Leave gap or indicate missing; never assume 0. |
| **Missing samples at some timestamps** | Series has start/end points, gaps in between | Target scraped only twice in 10 minutes | Inspect timestamps and query step; consider disconnect threshold. |
| **One series vanishes** | Other series exist; this one has no current data | Pod deleted; exporter metric dropped | Show metric/target state and check expected inventory. |
| **Entire selector returns no series** | Query returns empty vector/matrix | Wrong metric name, scaled-to-zero job, broken discovery | Panel `No data` signals **unknown cause**; investigate query. |
| **NaN / ±Inf / query error** | Non-finite value or datasource error | Division by 0, unsupported histogram expr, timeout | Distinguish from null; inspect Query Inspector; fix query/source. |

### 6.1. Zero Carries Information; Missing Means **Lack of Evidence**

```text
12:00  metric = 5
12:01  metric = 0     ← Measured; true value is zero.
12:02  no sample      ← True value at 12:02 is unknown.
12:03  metric = 7
```

If the dashboard fills 0 at 12:02, viewers may assume the queue drained or traffic dropped to zero when the exporter actually failed to emit data. Consequences are worse when:

- Error rate filled with 0 → system looks **error-free**.
- CPU usage filled with 0 → node looks **idle**.
- Capacity filled with 0 → may trigger **false capacity exhaustion alerts**.
- Counter rate filled with 0 → distorts load graphs and traffic integrals.

The rule is **never infer zero from missing observations**, unless business logic and a baseline warrant it.

### 6.2. When Can Zero Be Valid Even Without the Original Series?

An exporter might only create `http_requests_total{status="500"}` after **at least one** 500 request occurs. Before any error occurs, that series does not exist. Displaying errors/s = 0 requires a baseline **proving the service is alive** and an explicit data rule.

Example of a deliberate choice:

```promql
sum by (job, instance) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
or on (job, instance)
0 * (up{job="api"} == 1)
```

This can supply 0 for targets with `up=1` that lack a 5xx error series, **if** instrumentation guarantees that absence of the 5xx series means zero 5xx requests. It **cannot** detect when a collector/exporter breaks and stops emitting 5xx metrics while scrapes still succeed.

**Limitation:** This is a PromQL arithmetic/set operation, not Grafana's `No value` setting; it produces **real labeled 0 data elements** from the query. Still add telemetry alerting if missing series can itself indicate failure.

### 6.3. Missing Data Can Stem from **Timing** Rather Than a Null Value

A Prometheus range query evaluates an instant expression at `start + n × step`. If at one mark the expression omits series A, the panel may have:

- No row for A at that timestamp.
- A `null` after Grafana aligns multiple fields/data frames on the timeline.
- A straight line bridging the remaining points, depending on visualization gap settings.

Therefore **Connect null values = Never** alone may not break lines across every sample gap if no explicit null row exists between two points. To expose suspicious time gaps between samples, inspect **Disconnect values** and raw timestamps.

## 7. Representing Gaps on Time Series Panels

### 7.1. `Connect null values`: Never, Always, Threshold

In a Time series panel, **Graph styles → Connect null values** provides three choices:

| Mode | Visual Behavior | Risk / Use Case |
|---|---|---|
| **Never** | Leaves line broken across detected nulls/gaps | Audit-friendly choice when tracking telemetry loss. |
| **Always** | Draws line across existing nulls between observed points | Can hide measurement outages. |
| **Threshold** | Bridges short gaps, breaks across gaps exceeding threshold | Sensible when tolerating brief jitter without hiding long outages. |

Example:

```text
Time:       12:00    12:01    12:02    12:03    12:04
Value:         10       11     null     null       18

Never:      ●──●               ●
Always:     ●──●───────────────●
Threshold:  depends on configured gap threshold
```

This is a **visual diagram**, not continuous points measured and stored by Prometheus. Connecting nulls **only draws a line segment**; Grafana does not invent raw samples at 12:02 and 12:03 in TSDB.

**Default recommendation for infrastructure dashboards:** keep operationally significant gaps visible. Choose Always only when data is inherently sparse and bridging is an intentional, documented choice.

### 7.2. `Disconnect values`: When Only Two Far-Apart Points Exist

Suppose the data frame contains only:

```text
12:00 → 10
12:01 → 11
12:12 → 18
```

There are no null rows for 12:02–12:11. A visualization may draw a straight line from 12:01 to 12:12, making viewers think measurements were continuous.

Depending on version, **Disconnect values → Threshold** breaks lines when spacing between adjacent points exceeds a threshold. If expected scrape interval is 15s and an 11-minute gap occurs, a time threshold exposes the outage.

Key points:

- `Connect null values` primarily governs **explicit nulls/gaps already represented in the data frame**.
- `Disconnect values` **breaks abnormally long spans between points** by threshold.
- Both are **display** options; neither fires missing-data alerts.
- Test behavior on your **actual Grafana version and datasource**, as field null handling depends on query result shape.

### 7.3. `Show points`, Lines/Bars/Points Styles, and Limits

Under **Graph styles**:

- **Style = Lines** works well for continuous Gauge/rate trends with dense samples.
- **Style = Points** reveals timestamps **that actually have points**, helpful when investigating sparse or irregular data.
- **Style = Bars** fits event totals per meaningful time bucket (e.g., hourly `increase`); document grouping/windows so viewers do not mistake it for raw event logs.
- **Show points = Always/Auto/Never** controls whether point markers appear on lines.

When debugging scrape gaps, use **Lines + Show points = Always**, thin lines, or Points to inspect timestamps. Remember that points received by Grafana may be **range query evaluation points**, not every raw exporter scrape sample. To inspect raw samples closely, match selector, query step, and resolution.

### 7.4. Step/Interpolation Choices Cannot Replace Uncollected Data

A chart with `step=1m` over a 15s scrape renders one PromQL point per minute even though raw data is denser. Conversely, `step=5s` never makes Prometheus **generate extra raw scrape samples**.

Choosing `Smooth` or `Linear` interpolation changes only **curve aesthetics**, not observed intermediate values. For boolean/state signals like `up`, **Steps** or State timeline is far better than Smooth curves—you do not want to interpolate "up=0.5".

### 7.5. Example: Exposing a Gap with Two Panels

**Panel A — CPU busy:**

```promql
1 -
avg by (cluster, instance) (
  rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval])
)
```

Set **Unit Percent (0–1)**, legend `{{cluster}} / {{instance}}`, and do not fill nulls with zero. Enable Points or Disconnect threshold when inspecting gaps.

**Panel B — Scrape health:**

```promql
up{job="node"}
```

Set Unit None, value mapping `0→DOWN`, `1→UP`, and matching legend keys. If CPU disappears while `up` stays 1, suspect metric/collector/rate-window issues. If `up=0`, investigate scraping; if `up` itself vanishes, check discovery/labels/query source.

Panel B **does not prove the CPU metric is present**—add a dedicated presence query as shown in Section 10 if you need that guarantee.

## 8. `No value` and Value Mappings: Meaningful Labels Without Fabricating Data

### 8.1. Standard Options → `No value`

Under `Standard options`, **No value** defines text shown when a **field value is empty or null**. The default is often a dash `-`.

Examples:

| Data | `No value` Setting | Appearance |
|---|---|---|
| Field contains `null` | `No data yet` | Stat/Table cell shows text instead of a number |
| Field contains `0` | Any | Still renders `0` per Unit or value mapping |
| Field contains `NaN` | Mapping `Special → NaN` | Can display `Unknown` where visualization supports it |
| Query **returns no fields/series** | Not guaranteed to invoke field `No value` like a null cell | May render panel-level `No data` or separate state |

**Never set `No value = 0`** when 0 means normal/healthy. It is **display text** for an empty field, not evidence that 0 was measured.

### 8.2. Value Mappings by Value and Special States

Grafana **Value mappings** translate numbers to visual states:

```text
Metric: up{job="node"}

Value 1  → "UP"    / green
Value 0  → "DOWN"  / red
Special Null → "NO DATA" / gray or warning color
```

Here, a missing `up` sample **does not mean 0**. If the field disappears completely, Special Null mapping may **have no cell to render on**; pair health dashboards with expected inventory or dedicated absence queries where needed.

### 8.3. Dash, Unknown, or No Data?

| Field Type | How to Represent Missing Data | Rationale |
|---|---|---|
| CPU, memory, disk, throughput | `No data`, `—`, `Unknown`, or explicit status panel | Do not infer low or high without a measurement. |
| Error rate | `No data`, never `0%` | 0% is only true with a positive denominator and reliable error data. |
| Batch last success timestamp | `Never succeeded` only when confirmed never run | Require metric/event confirmation rather than inferring from absence. |
| `up` | `DOWN` only for `0`; `UP` only for `1`; `UNKNOWN` for missing | Separates scrape failure from discovery loss. |
| Queue depth | `0` only if exporter confirms empty queue | Missing queue metric does not guarantee an empty queue. |

### 8.4. Stat Panels and the `Last (not null)` Reducer

Stat panels often highlight one value: Last / Last not null / Mean / Max of a field. Using **Last (not null)** can keep displaying **a stale value** from earlier in the loaded dashboard range even when recent samples are missing.

To avoid masking stale data:

1. Check the **timestamp of the latest sample** in Query Inspector/Explore.
2. When needed, add a dedicated Stat showing `time() - timestamp(metric)` with Unit Duration.
3. For critical targets, create dedicated **missing-data** alerts in Prometheus/Grafana Alerting with matching semantics.
4. Use shorter time ranges when the question truly means "right now", remembering `step`, lookback, and scrape interval still affect results.

**A healthy-looking number in a Stat box does not prove fresh data.** View value and freshness side by side.

### 8.5. Fill/Reduce Transformations Can Alter Interpretation of Raw Data

Some data sources/queries support filling nulls with zeros or previous values; Grafana also provides various transformations, Value mappings, and reducers. None of these should be used to **infer an unmeasured value without evidence**.

If intentional filling is ever needed:

- Document **why missing means zero** or **why carrying forward is valid**.
- Apply only where a baseline proves presence; avoid fabricating rows for vanished instances.
- Name the panel explicitly, e.g., "Error count (missing error series treated as 0 when target UP)" if policy allows.
- Keep an independent **Raw/Telemetry Health** view so collector sample loss is never hidden.

Do not equate `No value`, query-level fill, `Connect null`, and **Fill missing values** transforms: they operate at **different layers** with different consequences.

## 9. Prometheus Query Step, Scrape Interval, and Why Charts Show Gaps

### 9.1. Scrape Interval Differs from Query Evaluation Step

Suppose:

```text
Prometheus scrape interval = 15s
Dashboard time range       = 6 hours
Grafana query step         = 1m
PromQL rate window         = 5m
```

Here:

- Exporter sends raw samples via Prometheus scrapes roughly every 15s.
- Grafana runs a **range query**; Prometheus evaluates the expression at marks ~1 minute apart.
- At each mark, `rate(counter[5m])` reads raw samples inside a **5-minute lookback window**.
- Grafana receives each output timestamp as a **computed point**, not necessarily every raw sample.

```mermaid
flowchart TB
    A["Raw scrape 15s: • • • • • • • •"] --> B["rate(counter[5m]) at each evaluation mark"]
    B --> C["Range query step=1m"]
    C --> D["Grafana receives computed points every 1m"]
    D --> E["Panel renders unit/legend/gaps"]
```

If a panel looks "flatter" on a long time range, it may be because **step grew / fewer points were returned** or the rate window lengthened, not because traffic actually flattened.

### 9.2. Why Can `rate(counter[$__interval])` Return Empty?

`$__interval` is a Grafana variable computed from the time range, panel width, and query settings; it is typically used for grouping/resolution. When zoomed into a very short span, this variable can become **smaller than the scrape interval** or too short for `rate` to capture two samples inside the window.

```promql
# Easily lacks at least two samples across zoom levels.
rate(http_requests_total[$__interval])
```

If scrapes run every 15 seconds while `$__interval` is 10 seconds, many evaluation marks will not contain two Counter samples → output can be empty.

### 9.3. Using `$__rate_interval` for Prometheus `rate`/`increase`

Grafana provides:

```promql
sum by (cluster, job) (
  rate(http_requests_total[$__rate_interval])
)
```

According to Grafana documentation, `$__rate_interval` is designed to produce a wide enough window for `rate()` and `increase()`, based on **query interval and scrape interval**. The general formula is:

```text
$__rate_interval = max($__interval + scrape_interval, 4 × scrape_interval)
```

With a 15-second scrape interval, a typical configuration has a minimum window around **60 seconds**, though the actual value depends on the query interval. This feature helps avoid many gaps caused by overly short windows when zooming.

**Important limitations:**

- `$__rate_interval` **does not create new raw samples** if the exporter is down.
- It does not fix wrong labels or targets missing from service discovery.
- It does **not necessarily** stay fixed at 5 minutes; the window shifts automatically when users zoom or change the time range.
- A wider window makes rates **smoother** but can make instantaneous spikes harder to spot.
- For a recording rule that already computed `rate5m`, **never apply `rate` a second time** to the Gauge-like recorded series just to use this variable.

If the use case needs an SLO alert with a **fixed** window for consistent comparison, use recording/alerting rules with an explicitly defined window in Prometheus; dashboards can use dynamic display without altering alert definitions.

### 9.4. Min Step and Step in the Query Editor

In the Prometheus query editor, **Min step** sets a lower bound on the interval between query points. It can affect query resolution and how the rate interval variable is calculated depending on version and configuration.

Example:

- Actual scrape interval: 30 seconds.
- Grafana Prometheus datasource configured scrape interval: 15 seconds.
- With the wrong default, `$__rate_interval` may pick a window unsuitable for the real data.

Configure the datasource's scrape interval to match the target the query reads, and check **per-query Min step** when targets scrape on different schedules. In a Prometheus server scraping jobs at varying intervals, you cannot assume one Min step setting is optimal for every panel.

### 9.5. Range vs. Instant Queries in Grafana

| Query Type | Meaning | Usage Example |
|---|---|---|
| **Range** | Evaluates the expression repeatedly across a time span by step | Time series CPU, throughput, p95 over time |
| **Instant** | Evaluates the expression at a single timestamp | "Current up" Stat, **current** Top N table, label inventory |

A Time series panel normally uses **Range**; a Stat panel can use **Instant** when showing status at the current time. If using Range with a `Last (not null)` reducer, make sure you do not inadvertently pull a **stale** measurement from near the end of the displayed time frame.

### 9.6. Prometheus Lookback and Staleness

An instant selector:

```promql
node_memory_MemAvailable_bytes{instance="node-1:9100"}
```

can select the most recent sample within the lookback window (typically 5m default) if not marked stale. When a target leaves discovery or scrapes fail, Prometheus uses **staleness markers** to stop returning the series.

Therefore:

- Range queries can **still show samples prior to staleness** in historical portions of the chart.
- `up=0` can exist while memory metrics vanish.
- Once a target leaves active discovery, even `up` can lose its current series.
- Blank areas on a panel do not automatically prove the exporter crashed; label selectors or query steps can still be wrong.

Do not debug gaps solely by toggling `Connect null values`: verify whether **PromQL actually returned data at those evaluation timestamps**.

### 9.7. Same Data Looks Different Across Time Ranges

When opening a dashboard:

1. Last 15 minutes → Grafana queries points close to scrape cadence.
2. Last 7 days → Grafana picks a larger step to cap point count.
3. Viewers see a spike on 15m that nearly vanishes on 7d.

Do not claim the spike "disappeared from TSDB": it may be **step sampling** or window aggregation smoothing. Use Explore, zoom onto the spike, and inspect Min step/Max data points and raw queries.

## 10. PromQL for Panels That Expose Telemetry Quality

### 10.1. `up`: Scrape Succeeded or Failed

```promql
up{job="node"}
```

A Gauge generated by Prometheus for **managed targets**, where 1 = latest scrape succeeded, 0 = scrape failed. Render with State timeline, Stat, or stepped Time series, clearly mapped:

```text
1 → UP
0 → DOWN
Missing series → UNKNOWN / NO DATA (never treat as DOWN)
```

Whether `cluster` exists depends on target relabeling, external labels, or query layer. Use **labels that actually exist and uniquely identify targets** in the legend.

### 10.2. `absent()`: Is the Metric Completely Missing Right Now?

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

Returns **1 if zero matching series exist**, or an empty vector if at least one exists. It **does not emit one element per missing node**.

A "Missing metric?" Stat panel can use this for a **single fixed target** or a whole job, but do not mistake `absent`'s normal "No data" state for an error: when **metrics exist**, `absent` properly returns an **empty vector** by definition.

If you want a **0/1 indicator for the selector** regardless of presence, build an explicit baseline rather than expecting `absent` to return 0.

### 10.3. `absent_over_time()`: Missing Across an Entire Window

```promql
absent_over_time(
  node_memory_MemAvailable_bytes{
    job="node",instance="node-1:9100"
  }[10m]
)
```

Returns 1 if **zero valid raw samples exist** anywhere in the 10-minute window. If even one sample exists, it returns empty.

Difference:

- `absent(metric)` checks at a single evaluation instant after lookback/staleness.
- `absent_over_time(metric[10m])` checks **whether any sample appeared in the full 10-minute span**.

They are not interchangeable; choose selectors carefully for both.

### 10.4. Detecting Individual Instances Missing a Metric: Use `unless`

A Table panel listing targets currently scraping cleanly yet missing memory metrics:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

Meaning: keep `up=1` targets that **have no memory series sharing the same job/instance**. Output carries `up`'s labels; render in Table or Stat with `{{instance}}`.

This tests **metric presence**, not low/high memory. Even if multiple nodes lose the metric while `up=1`, all of them appear in the output.

If both `up` and the memory metric share `cluster`, multi-cluster setups should use `on(cluster,job,instance)` to avoid colliding identical instance names across clusters.

### 10.5. If a Target Leaves Service Discovery, `up` Can Vanish Too

```promql
(
  expected_scrape_target_info{job="node"} == 1
)
unless on (cluster, job, instance)
up{job="node"}
```

Assuming `expected_scrape_target_info` is a **custom inventory metric** from an independent source with target identity labels, this lists **expected** targets that have no matching `up`.

Without an independent inventory source, you cannot deduce every expected target solely from current `up`. You can compare against historical lists or desired state, with clear rules for **how long a target may vanish** during autoscaling.

### 10.6. Are Samples Present in the Window? `present_over_time` and `count_over_time`

```promql
# 1 if any raw sample exists in 10m for each present series.
present_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)

# Number of raw samples per series in 10m.
count_over_time(
  node_memory_MemAvailable_bytes{job="node"}[10m]
)
```

With a 15-second scrape, 10 minutes has roughly 40 raw samples. If only two appear, the metric is **heavily under-sampled** even though `present_over_time` returns 1.

**Caution:** `count_over_time(metric[10m])` on a series with **zero samples** normally produces no 0 row; to catch completely missing series too, compare against expected targets:

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
(
  count_over_time(
    node_memory_MemAvailable_bytes{job="node"}[10m]
  ) >= 10
)
```

This lists healthy `up` targets whose **memory metric has fewer than 10 samples/10m**. The threshold 10 is illustrative; pick it from actual scrape interval and ingest latency.

### 10.7. Fresh Samples Do Not Guarantee Fresh Business Events

```promql
time() - local_backup_last_success_timestamp_seconds{
  job="node",task="daily-backup"
}
```

Displays **Duration seconds** for backup event age. You can also query:

```promql
time() - timestamp(
  local_backup_last_success_timestamp_seconds{
    job="node",task="daily-backup"
  }
)
```

to check scraped sample age. When an exporter keeps exposing an outdated `last_success` timestamp, **sample age stays near 0** while **business event age keeps growing**. Keep both clearly separated in titles and legends.

### 10.8. Charts and Alerts Have Different Mechanics

These presence queries work in **Grafana panels** for diagnosis and as foundations for **Prometheus alerting rules**. However:

- Grafana **plots** whatever points/fields queries return; a broken line does not fire an incident on its own.
- Prometheus alerting rules fire when an expression emits **vector elements** continuously for `for`, independent of panel null rendering.
- Grafana-managed Alerting has its own **No Data/Error** policies per alert rule configuration.

Never infer alert firing/resolved state from panel colors or line-bridging settings.

## 11. Query Inspector and Explore: Verify with Evidence Instead of Guessing from Visuals

### 11.1. When a Panel Shows "No data" — What to Check First

Check in order:

1. Is the **Time range** right? Is the dashboard timezone showing the intended window?
2. Is **Datasource** pointing to the right Prometheus/backend/tenant/cluster?
3. Does **PromQL** use exact metric names and labels that actually exist?
4. Is the query **Range** or **Instant**?
5. What are `step`, Min step, `$__interval`, and `$__rate_interval`?
6. Does the raw query return data in **Grafana Explore**?
7. Does **Query Inspector** show responses, errors, timeouts, warnings, or result series?
8. If raw data exists while the panel is blank, check **Transformations**, field overrides, filters, panel type, and units.

### 11.2. Separating "No Series" from "Series Filtered Out"

Suppose:

```promql
sum by (job) (rate(http_requests_total[5m]))
```

returns results, yet the final panel shows only one line due to `topk`, transformations, or field filters. Possible reasons:

- PromQL logic intentionally dropped series.
- A Grafana transformation hid fields.
- Legend visibility filters hid unselected lines.
- The query used Instant when the panel needed Range.

Never conclude Prometheus **lost data** just because a line disappeared on an aggregated chart.

### 11.3. Cross-Checking via the Prometheus HTTP API

```bash
# Instant query: inspect labels and values at evaluation time.
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}'

# Range query: inspect returned points across 10 minutes.
curl -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-01T12:00:00Z' \
  --data-urlencode 'end=2026-12-01T12:10:00Z' \
  --data-urlencode 'step=15s'
```

Timestamps and `localhost` are **lab examples**, not your live endpoints. If Grafana runs in a separate container, `localhost:9090` inside the Grafana container **is not Prometheus**; check the actual datasource URL and network.

### 11.4. API Results Can Differ Due to Evaluation Timestamps

Grafana may align range query start/end to step. Thus two API queries with identical PromQL text yet slightly different `start/end/step` can return **different point counts** or miss a brief dip.

When comparing, match:

- Backend/datasource.
- Query expression (with dashboard variables already substituted).
- Evaluation timestamp or `start/end/step`.
- Rate/quantile windows expanded from macros.
- External labels, replica dedup, and downsampling state (if the query layer uses them).

### 11.5. Reading Timestamps to Verify "Stale Data"

```promql
time() - timestamp(up{job="node"})
```

Returns the age of the selected `up` sample in seconds; this differs from **how long the target has been healthy** and from **the last successful scrape time** when `up=0`.

`timestamp(metric)` only returns the timestamp of a selected sample; if the series is absent, no element is returned. Never attach unit `seconds` directly to `timestamp(metric)` and read it as a duration; compute `time() - timestamp(metric)` for duration.

## 12. Grafana Alerting: No Data Differs from Missing Series

Grafana includes **Grafana-managed Alerting** alongside **Prometheus-managed alerting rules**. A dashboard panel showing "No data" does not automatically trigger a Prometheus alert; both **where evaluation runs** and **No Data policy** matter.

### 12.1. No Data: The Entire Query Returns Nothing

Suppose a Grafana-managed alert tracks p95:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.5
```

If the query returns **zero series**, ask why:

- No requests or insufficient raw samples in the `rate` window?
- Instrumentation does not emit classic buckets?
- Wrong `job`/`cluster` selector?
- Prometheus unreachable from backend?
- Query timeout or error?

Grafana Alerting lets you configure behavior on **No Data or all values null**. Per current Grafana documentation, choices typically include:

| State / Policy | Effect at Alert Engine | Risk to Weigh |
|---|---|---|
| **No Data** (default in documented config) | Can emit a separate alert like `DatasourceNoData` | Needs routing/runbook so it isn't ignored due to different alert name. |
| **Alerting** | Transitions alert to alerting when data is absent | Good for services that must always emit; false positives on valid scale-to-zero. |
| **Normal** | Treats no data as non-alerting | Very dangerous if a vanished exporter is an outage. |
| **Keep Last State** | Holds prior state when data is missing | Reduces brief flapping, but can hold healthy status indefinitely across long outages. |

UI labels and options vary by version. This is a **Grafana-managed alert policy**, not the `for` clause in a Prometheus rule.

### 12.2. Missing Series: One Series Vanishes While Others Remain

Suppose a query grouped by `region`:

```text
12:00: region=a p95=0.2s; region=b p95=0.3s
12:01: region=a p95=0.2s; region=b series vanishes completely
12:02: region=a p95=0.2s; region=b still has no series
```

The overall query still returns **region=a**, so it is **not query-wide No Data**. An engine evaluating p95 thresholds only on remaining series receives no fresh p95 for `region=b`.

In Grafana-managed Alerting, handling **missing series** differs from query-wide No Data; inspect per-instance alert states, rule evaluation history, and series eviction/resolution policies in your running version.

When you need reliable alerting for every **expected** region/instance, use PromQL with a **baseline inventory + `unless on(...)`**, or deploy a dedicated telemetry-presence alert rule. Do not rely solely on a p95 threshold alert to catch vanished regions.

### 12.3. Prometheus Alerting Rules Have Different Semantics

A Prometheus alerting rule:

```yaml
- alert: ApiP95LatencyHigh
  expr: |
    histogram_quantile(
      0.95,
      sum by (job, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    ) > 0.5
  for: 10m
```

only creates alert elements for jobs returned by the expression; if a metric vanishes, that alert element may disappear. Prometheus **does not automatically synthesize `DatasourceNoData`** like Grafana-managed Alerting.

To alert on missing data in Prometheus, add dedicated rules such as:

```yaml
- alert: ApiExporterScrapeDown
  expr: up{job="api"} == 0
  for: 3m

- alert: ApiLatencyMetricMissing
  expr: |
    (up{job="api"} == 1)
    unless on (job, instance)
    present_over_time(
      http_request_duration_seconds_count{job="api"}[10m]
    )
  for: 3m
```

The second rule assumes **every `job=api` target must emit classic histogram `_count`**. If a target uses **native histograms** or another metric, update the metric and logic. Metric names are not universal examples.

### 12.4. No Data and Query Error Are Also Different

- **No Data:** query executed cleanly, but zero data matched.
- **Error:** backend failed to run the query, auth failed, timed out, syntax erred, or datasource was unreachable.

These two cases need **separate alert policies and runbooks**. A panel showing `No data` when series are missing does not indicate whether a warning or error occurred. Check Query Inspector and rule evaluation history.

## 13. Designing a "Value + Telemetry Trustworthiness" Dashboard

A critical operational dashboard should never contain only CPU, p95, and error ratios. Make **loss of observability** immediately visible via a dedicated row of panels.

### 13.1. Suggested Layout

```text
╔════════════════════════════════════════════════════════════════════╗
║ Cluster / Namespace / Service selectors, time range, datasource     ║
╠════════════════════════════════════════════════════════════════════╣
║ Scrape targets UP/DOWN  | Missing metrics | Last data age           ║
╠════════════════════════════════════════════════════════════════════╣
║ Requests/s     | HTTP error rate %      | p95 latency (seconds)    ║
╠════════════════════════════════════════════════════════════════════╣
║ CPU busy %     | Memory available (GiB) | Capacity / disk health   ║
╠════════════════════════════════════════════════════════════════════╣
║ Diagnostic table: target / labels / samples in last 10 minutes      ║
╚════════════════════════════════════════════════════════════════════╝
```

This is a conceptual layout, not a Grafana UI screenshot. Rationale:

1. **Top row:** target and metric freshness provide context for trusting the numbers below.
2. **Service row:** throughput, error ratio, and p95 with explicit units, titles, and legends.
3. **Resource row:** CPU %, memory/disk bytes on separate axes.
4. **Diagnostic row:** table of raw values, labels, and timestamps to debug disappearing lines.

### 13.2. Panel A — API Throughput per Service

```promql
sum by (cluster, job) (
  rate(http_requests_total{environment="production"}[$__rate_interval])
)
```

| Property | Suggestion |
|---|---|
| Visualization | Time series |
| Title | `HTTP requests/s · production` |
| Unit | Requests/s (or `/s` labeled requests) |
| Legend | `{{cluster}} / {{job}}` |
| Query type | Range |
| Connect null | Never or verified Threshold |
| Show points | Auto; Always when debugging gaps |

If the system lacks an `environment` label, this selector returns empty. Verify raw labels instead of embedding unverified assumptions.

### 13.3. Panel B — HTTP 5xx Error Ratio

```promql
sum by (cluster, job) (
  rate(http_requests_total{
    environment="production",
    status=~"5.."
  }[$__rate_interval])
)
/
on (cluster, job)
sum by (cluster, job) (
  rate(http_requests_total{
    environment="production"
  }[$__rate_interval])
)
```

| Property | Suggestion |
|---|---|
| Title | `HTTP 5xx rate (% of requests)` |
| Unit | Percent (0–1), since the query returns a **fraction** |
| Legend | `{{cluster}} / {{job}}` |
| Min/Max | Raw 0–1 if a fixed axis is desired |
| Threshold | e.g., raw 0.01 for 1%, matching SLO |

**Warning:** if a job has never emitted a 5xx series, the numerator can be absent so the panel lacks a series instead of showing 0%. If business policy allows treating missing 5xx as zero while the service is alive, add an explicit PromQL **baseline** along with an alerting rule monitoring the total metric.

### 13.4. Panel C — Classic Histogram p95 Latency

```promql
histogram_quantile(
  0.95,
  sum by (cluster, job, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[$__rate_interval])
  )
)
```

| Property | Suggestion |
|---|---|
| Title | `p95 HTTP latency` |
| Unit | Seconds (time) |
| Legend | `{{cluster}} / {{job}}` |
| Threshold | e.g., raw 0.5 = 0.5 seconds |
| Connect null | Never auto-fill 0; alert when raw histogram samples are missing |

Never choose `Percent` just because the quantile parameter is 0.95. If using **native histograms**, query the native base metric without `le`:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, job) (
    rate(http_request_duration_seconds{
      environment="production"
    }[$__rate_interval])
  )
)
```

### 13.5. Panel D — Per-Instance CPU Busy

```promql
1 -
avg by (cluster, instance) (
  rate(node_cpu_seconds_total{
    job="node",mode="idle"
  }[$__rate_interval])
)
```

| Property | Suggestion |
|---|---|
| Title | `CPU busy ratio · nodes` |
| Unit | Percent (0–1) |
| Legend | `{{cluster}} / {{instance}}` |
| Visualization | Time series |
| Min / Max | Raw 0 / 1 for a stable 0–100% axis |
| Companion panel | `up{job="node"}` |

Never take `sum` of busy fractions and call it **host %** if it actually measures CPU cores. Always confirm the intended denominator and scale.

### 13.6. Panel E — Available Memory

```promql
node_memory_MemAvailable_bytes{job="node"}
```

| Property | Suggestion |
|---|---|
| Title | `Memory available` |
| Unit | Bytes (IEC) |
| Legend | `{{cluster}} / {{instance}}` (if `cluster` exists) |
| Style | Time series Lines + Points when debugging |
| No value | `No data` or a dash |

For `8589934592` raw bytes, viewers see roughly **8 GiB**. Never divide by `/1024^3` in the query while leaving the unit set to Bytes (IEC).

### 13.7. Panel F — Table of Targets Missing Memory Metrics While UP

```promql
(
  up{job="node"} == 1
)
unless on (job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

A Table panel displays `job`/`instance`/`cluster` labels for targets **scraping cleanly** yet lacking memory series. Output values are `1` from the `up` baseline, not "1 byte of memory".

Title it `Targets UP but missing memory metric`, never `Memory usage`, to avoid misreading the `1`.

### 13.8. Panel G — Data Age vs. Event Age

```promql
time() -
local_backup_last_success_timestamp_seconds{task="daily-backup"}
```

Suggestions:

- Visualization: Stat or Time series.
- Unit: Duration seconds.
- Title: `Time since last successful backup`.
- Legend/Display name: `{{cluster}} / {{instance}} / {{task}}` when labels exist.
- Threshold: based on actual backup schedule, e.g., 26 hours.
- No value: `Unknown`, not `0 s`.

Do not confuse this with exporter **sample age**. If a dashboard needs both, create two distinctly named fields.

## 14. Readable Dashboards Need a **Unit and Label Contract**

### 14.1. Write a Panel Specification Contract

For each production panel, record:

| Attribute | Example |
|---|---|
| Business question | p95 request latency by cluster/job |
| Metric source | `http_request_duration_seconds_bucket` classic histogram |
| PromQL | `histogram_quantile(0.95, sum by(cluster,job,le)(rate(...[5m])))` |
| Meaning of returned number | Estimated p95 latency in seconds |
| Query type | Range |
| Step resolution | Dashboard query step |
| Legend | `cluster / job` |
| Missing policy | Preserve gaps/no data; accompanied by scrape & freshness panels |
| Related alerts | High p95 and missing latency metrics separately |
| Verification source | Explore + Prometheus query API |

Put this in the **Panel description** or ops documentation so new responders do not have to guess why units and legends are set as they are.

### 14.2. Shared Dashboards Across Multiple Teams

When multiple namespaces/services/tenants share a dashboard:

- Dashboard variables should pull from labels actually present in the datasource.
- For multi-select variables, PromQL selectors typically use regex matchers like `namespace=~"$namespace"` when variable interpolation fits; inspect Query Inspector if expansion behaves unexpectedly.
- Legends should carry the exact identifying labels needed to look up owners and runbooks.
- If team/owner metadata can change, never hardcode it into Display name to "tag" series that could belong to another team.
- Regex-based field overrides can match newly onboarded services unintentionally; test new services after onboarding.

In production, keep legend formatting and colors consistent across related dashboards so a service keeps the same `cluster / namespace / service` key everywhere.

### 14.3. When to Split Panels Instead of Dual Y-Axes

Split into separate panels when:

1. Two metrics have completely different units.
2. One metric has different health thresholds (p95 vs. CPU).
3. One metric's Y-scale dwarfs small fluctuations in the other.
4. Combined legends become too long to scan.
5. No Data states require different handling.

Dual Y-axes help for quick correlation checks, yet independent axis scaling easily misleads viewers. If using two axes, always label both units clearly.

## 15. Performance, Cardinality, and Why Hiding Series Does Not Fix Cost

### 15.1. Legends Do Not Reduce Cardinality in TSDB

Suppose a metric has labels:

```text
cluster=3
job=20
instance=12 per job
route=200
status=6
```

Theoretical max series combinations:

```text
3 × 20 × 12 × 200 × 6 = 864000 series
```

Changing **Legend format** to `{{job}}` makes many lines share **identical legend text**, without reducing Prometheus ingest or query series count. It only masks the problem.

If a panel only needs per-job throughput, use:

```promql
sum by (cluster, job) (
  rate(http_requests_total[$__rate_interval])
)
```

instead of querying every route/status/instance and hiding them in Grafana.

### 15.2. Over-Aggregating Eliminates Diagnostic Detail

On the other hand:

```promql
sum(rate(http_requests_total[$__rate_interval]))
```

returns a single global sum—potentially merging staging, production, clusters, and tenants if the datasource spans them. A global total panel can make sense, but debugging per-service issues requires retaining at least `cluster,job` or matching identity labels.

**The goal is not the fewest series**, but the right resolution for the question within manageable cost.

### 15.3. `topk()` Shrinks Output, Not Always Prometheus Work

```promql
topk(
  10,
  sum by (cluster, instance) (
    rate(http_requests_total[$__rate_interval])
  )
)
```

The query still **reads and computes** all candidate series to rank them. `topk(10)` does not shrink upstream computation to 10 series. On range queries, Top 10 is re-evaluated at each timestamp, so **more than 10 lines** can appear across the graph as membership changes.

For a "Current Top N" Table, use an **Instant query**. For a line chart of a **fixed Top N based on end-of-range values**, pick membership at one timestamp and query history separately; do not mix the two goals.

### 15.4. Point Limits and Downsampling

Grafana adjusts query resolution based on time range, panel width, and **Max data points**. On a 1-year view, do not expect to see 15-second spikes as you do on a 1-hour zoom.

On Prometheus-compatible backends with downsampling or query frontends, older data may be returned at coarser resolution. Check:

- Actual query step in Query Inspector.
- Rate window and raw data.
- Recording rule interval (a rule writing one sample/minute cannot yield 5-second raw samples).
- Backend retention and downsampling levels.
- Query type (Instant/Range) and Grafana transformations.

Do not try to fix missing spikes by tweaking **Decimals** or **Line width**; the cause lies in querying or aggregation.

### 15.5. Using Stable Entity Identifiers

A `pod_uid` label changes on rollout, starting a new series; a `{{pod}}` legend might reuse the same name across recreated Pods, bridging segments from different objects.

To compare **logical workloads**, aggregate by `cluster,namespace,workload`. To debug **physical Pods**, keep `pod` or `uid` where needed. Do not blindly drop UIDs when debugging specific Pod lifecycles, nor blindly keep every UID on long-term service dashboards.

## 16. Common Troubleshooting Table

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| Error fraction 0.025 displays as 0.025% | Selected Percent (0–100) on 0–1 fraction query | Switch to Percent (0–1), or multiply by 100 and use 0–100. |
| CPU displays as 250% | Query returns 2.5 cores while panel uses percent fraction | Switch to cores unit or compute busy ratio properly. |
| 8 GiB raw memory displays as 8 bytes | Query divided by `1024³` while Unit is still Bytes | Keep raw bytes with IEC Bytes, or set custom GiB for divided query. |
| Network traffic off by 8× | Confused bits and bytes / multiplied by 8 twice | Inspect raw `_bytes_total`, `rate`, and unit formatter. |
| p95 displays as % | Chose Unit from `φ=0.95` instead of histogram output | Use Time seconds; φ is only the quantile rank. |
| Last backup timestamp displays as duration | Used Date/time for duration or vice versa | Separate Unix seconds from `time()-last_success` seconds. |
| Many lines all named "api" | Legend dropped `instance`/`cluster` labels | Keep needed labels in query output and legend template. |
| Custom legend `{{instance}}` is blank | `sum by(job)` dropped `instance` | Keep `instance` at the right level or adjust legend to `job`. |
| Legend ignores query custom format | Field Display name or override overrode it | Check Standard options, Overrides, and Transformations. |
| Legend Mean of p95 read as full-day p95 | Mean reducer applied across a series of p95 points | Compute p95 from bucket distribution over the target window; label clearly. |
| "Last" looks fresh while sample is old | Used Last (not null) across a long range | Inspect sample timestamp and missing-data panel. |
| Line bridges across 10m exporter outage | Connect null Always or no explicit nulls | Use Never/Disconnect threshold; check raw points and `up`. |
| Connect null Never still bridges gap | Only two distant points exist with no null rows between | Check `Disconnect values`, data frame, and query step. |
| Stat shows 0 when metric is missing | `No value` or transform fills zero | Return No data/Unknown unless policy confirms zero is valid. |
| `absent(metric{job=...})` empty though one node lost metric | Other instances still emit samples | Use expected baseline + `unless on(...)`. |
| CPU/p95 panel blank while `up=1` | Metric missing, too few samples for rate, or wrong labels | Check exporter metrics, `count_over_time`, and Query Inspector. |
| `up=0` on a target | Scrape failed | Check Targets page, exporter endpoint, network, auth. |
| `up` vanishes completely | Target dropped from discovery, bad selector, or backend down | Check inventory/SD and source; never assume `up=0`. |
| Last backup age stays 0 despite overdue backup | Query used `timestamp(metric)` of fresh scrape | Subtract the **value** of `last_success` timestamp from `time()`. |
| Dashboard shows No data without a Grafana alert | Alert rule uses a different No Data policy or panel has no alert | Check alert evaluation engine and No Data policy. |
| Grafana alert misses one region while others have data | Query-wide No Data differs from Missing Series | Use per-region expected baseline; check alert instance state. |
| Raw metric exists yet panel draws nothing | Transformations, overrides, query type, or field type mismatch | Use Explore/Query Inspector; disable transforms one by one. |
| Dashboard slow due to thousands of series | High cardinality and overly broad query | Narrow selectors, aggregate appropriately, use recording rules; don't just shorten legends. |

### 16.1. Layer-by-Layer Fault Isolation

A time-saving triage flow:

```text
1. No raw metric in Prometheus?
   → Instrumentation / scrape / discovery / relabeling / ingestion.

2. Raw metric exists, yet PromQL returns empty vector?
   → Selector, step/window, insufficient samples for rate, aggregation, matching.

3. PromQL returns series, yet Grafana draws nothing?
   → Datasource/query type, transformations, field type, overrides,
      legend visibility, unit/axis, or panel visualization.

4. Lines appear, yet interpretation is wrong?
   → Unit, panel/legend name, last vs. last non-null, gap bridging, mean calculations.

5. No alert firing?
   → Check Prometheus vs. Grafana engine, rule expression, No Data state,
      Alertmanager routes/silences, and monitoring pipeline.
```

### 16.2. Labels Do Not Share Identical Meanings Across All Sources

A metric with `instance="api-1:8080"` and an `up` metric with `instance="10.0.0.5:8080"` cannot join via `on(instance)` if they identify the same target with different formats. Do not tweak Grafana legends to "look like the same host" and assume PromQL matches them; normalize labels at instrumentation/scrape/relabeling or join on a canonical key.

### 16.3. Negative Values or Infinity on Charts

A query:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

can return `NaN` when the denominator is 0 (zero requests). Handling:

- Confirm both sides match the same target and time.
- With zero traffic, show `N/A` or enforce an "insufficient traffic to evaluate ratio" policy.
- If a minimum volume threshold applies, filter by volume in PromQL or alert rules.
- Never fill `0%` just to turn a panel green.

A valid Counter rate calculation is normally non-negative after reset handling; if negative, inspect instrumentation and metric choice. Never derive **meaning** from Units or colors when PromQL itself is broken.

## 17. Pre-Publish Dashboard Review Procedure

### Step 1 — Document Metric and Measurement Type

Grab 1–2 raw series, confirm Counter/Gauge/classic/native histogram, and inspect HELP/TYPE metadata exposed by the exporter.

### Step 2 — Identify PromQL Output

State the **raw unit and scale**:

```text
rate(http_requests_total[5m])         → requests/s
increase(http_requests_total[1h])     → requests over 1 hour
node_memory_MemAvailable_bytes        → bytes
1 - avg(rate(cpu_idle_counter[5m]))   → 0–1 CPU busy fraction
histogram_quantile(0.95, histogram)   → seconds if histogram tracks seconds
time() - last_success_timestamp       → duration seconds
```

### Step 3 — Configure Unit/Decimals/Min/Max Accurately

Choose one conversion approach: **convert in PromQL** or **format in Grafana**, never both without checking raw scale. Configure thresholds on **raw field values**.

### Step 4 — Choose the Right Granularity and Labels

Decide whether the chart compares `cluster/job` or `instance`; verify output labels match the legend. Never expect legends to restore dropped labels.

### Step 5 — Handle Missing Data by Policy

Keep critical gaps visible; never auto-fill zero. Decide when bridging short nulls is acceptable, when long gaps must break lines, and whether Stat/legend Last non-null could mask stale samples.

### Step 6 — Add a Telemetry Health Panel

Include at least `up` or expected target coverage for critical systems; add `absent`/`unless` or sample freshness for key metrics. Remember `up` itself can vanish on discovery changes.

### Step 7 — Verify Across Two Time Ranges

Check a short window (to spot raw gaps) and a long window (to inspect downsampling/query step). Verify tooltips, Y-axis units, unique legends, and Last/Max/Mean reducers.

### Step 8 — Test Edge Cases

Simulate in a lab environment:

- A metric with sample 0.
- A metric missing samples.
- A target scrape down.
- A target removed from discovery.
- A ratio with a zero denominator.
- A Pod recreated with a new UID.
- A metric lacking a label expected by the query.

Never test only the healthy happy path—many dashboards look great **only when every metric is present**.

### Step 9 — Verify Alerting

If alerts accompany the dashboard, confirm **Prometheus rules vs. Grafana-managed Alerting**, and test No Data/Missing Series/query error states and notification routing. A `No data` panel **does not** equal a firing alert.

### Step 10 — Documentation and Operations

Document metric source, unit/scale, legend label contract, missing-data policy, and runbook in the panel description. Re-review whenever instrumentation, label naming, or Grafana versions change.

## 18. Practice Exercises with Worked Solutions

**General context:** questions assume a Prometheus datasource in Grafana with the stated labels actually present. Metrics like `http_requests_total`, `http_request_duration_seconds_bucket`, and `node_memory_MemAvailable_bytes` require matching exporters. Numeric values are illustrative.

### 18.1. Exercise 1 — Percent 0–1 vs. Percent 0–100

A query computes:

```promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

and returns `0.025`. You want Grafana to display **2.5%**. Which Unit should you choose?

**Solution:** choose **Percent (0.0–1.0)** because the query returns a 0–1 fraction. Choosing **Percent (0–100)** would display `0.025%` on the wrong scale. Alternatively, multiply PromQL by 100 to return `2.5` and choose Percent (0–100)—never convert in both places.

### 18.2. Exercise 2 — Bytes to GiB

`node_memory_MemAvailable_bytes` returns `8589934592`. What should you do to display `8 GiB`?

**Solution:** keep the raw metric and select **Bytes (IEC)**; Grafana formats it as ~8 GiB. Or divide by `/1024^3` in the query to return `8` and use custom unit `GiB`. Never divide in the query and still use the bytes formatter.

### 18.3. Exercise 3 — Units of `rate` and `increase`

Two queries:

```promql
rate(http_requests_total[5m])
increase(http_requests_total[1h])
```

both take a Counter, yet what units do they return?

**Solution:** `rate` returns **requests/second**; `increase` returns **extrapolated request count over 1 hour**. Use requests/s for `rate`, and count/requests for `increase`. Do not read `increase(...[1h])` as requests/hour unless you intend it as a count per hour.

### 18.4. Exercise 4 — Is 2.4 CPU Cores Equal to 240%?

`sum by(instance)(rate(node_cpu_seconds_total{mode!="idle"}[5m]))` returns `2.4` on an 8-core host. The dashboard author picks Percent (0–1) and sees 240%. Is that right?

**Solution:** the query returns **2.4 CPU seconds/second ≈ 2.4 cores**, not a 0–1 fraction of the whole host. For host-wide busy ratio, compute `1 - avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m]))` and choose Percent (0–1). With 2.4 cores out of 8, utilization is **30%** assuming matching cores and metric semantics.

### 18.5. Exercise 5 — p95 Latency Is Not a Percentage

`histogram_quantile(0.95,...)` returns `0.36` from a duration histogram measured in seconds. What should the panel display?

**Solution:** p95 **0.36 seconds** (around 360 ms). Choose Unit **Time → seconds**. `0.95` is the quantile rank, not the output unit. Picking Percent is wrong.

### 18.6. Exercise 6 — Colliding Legends Across Two Clusters

A query returns two series:

```text
{cluster="prod-a",instance="10.0.0.8:9100"} 0.30
{cluster="prod-b",instance="10.0.0.8:9100"} 0.70
```

Custom legend `{{instance}}` collides. How do you fix it?

**Solution:** use `{{cluster}} / {{instance}}` in the **Prometheus query editor**, or `${__field.labels.cluster} / ${__field.labels.instance}` in **Standard options → Display name**. These fields use different syntax and both require the query to retain both labels.

### 18.7. Exercise 7 — `sum by(job)` Drops `instance` from Legends

```promql
sum by (job) (rate(http_requests_total[5m]))
```

In Grafana, `{{instance}}` renders empty. Where do you fix it?

**Solution:** `sum by(job)` **dropped `instance`** from the output. To draw one line per instance, update PromQL:

```promql
sum by (cluster, job, instance) (
  rate(http_requests_total[5m])
)
```

Editing the legend template alone cannot restore aggregated-away labels.

### 18.8. Exercise 8 — `Last (not null)` Can Mislead

A range panel receives:

```text
12:00 → 50
12:01 → 70
12:02 → null
12:03 → null
```

What can a Stat panel using **Last (not null)** display?

**Solution:** it can display `70`, the **last non-null value**, even though the two most recent timestamps have no measurement. That does not prove current value = 70. Pair critical metrics with sample age, `up`, or missing-data alerts.

### 18.9. Exercise 9 — Does `Connect null = Always` Fix Data?

A panel has two raw samples at 12:00 and 12:10 with nothing in between. Does selecting **Connect null values = Always** mean Prometheus recorded values across the middle?

**Solution:** **no**. It is purely a **line-drawing** option. Prometheus did not create new raw samples; the chart may mask a 10-minute telemetry outage. Inspect raw timestamps and `up`, and use broken lines or Disconnect thresholds when gaps matter.

### 18.10. Exercise 10 — Why Does `Connect null = Never` Still Not Show a Gap?

A data frame contains:

```text
12:00 → 10
12:01 → 12
12:20 → 20
```

There are no `null` rows from 12:02 to 12:19. Why might **Never** still draw a connecting segment?

**Solution:** depending on data frame structure, the visualization may see only **two adjacent points in the data** with no explicit null marker between them. Check **Disconnect values → Threshold**, query step, raw data, and field transforms; never conclude the source is healthy merely because the line looks continuous.

### 18.11. Exercise 11 — Are `up=0` and Missing `up` the Same?

Node A has `up{instance="a"}=0`; node B has no current `up` series. Are these identical?

**Solution:** **no**. A is still known to Prometheus, but its scrape failed. B may have been dropped from discovery, changed instance label, or been excluded by scope; telling whether B **was expected** requires an inventory/desired-state source.

### 18.12. Exercise 12 — Why Doesn't `absent(metric)` Report One Missing Node?

Out of 100 nodes, 99 report memory metrics and only node B is missing. Does:

```promql
absent(node_memory_MemAvailable_bytes{job="node"})
```

return B?

**Solution:** **no**. `absent` returns 1 **only when the entire selector matches zero elements**. Since 99 nodes remain, the query returns empty. Use a baseline:

```promql
(up{job="node"} == 1)
unless on(job, instance)
node_memory_MemAvailable_bytes{job="node"}
```

to list targets that are `up` yet missing memory metrics (assuming matching labels).

### 18.13. Exercise 13 — Target Disappears from Discovery

Node B previously had `up=1`, but service discovery stopped returning it so no current `up` series exists. Does `up==0` report B?

**Solution:** no, because **there is no `up` element** to compare. You need an **independent** expected inventory metric/source:

```promql
expected_scrape_target_info{job="node"} == 1
unless on(cluster, job, instance)
up{job="node"}
```

`expected_scrape_target_info` is a **custom illustrative metric**, not built into every Prometheus instance.

### 18.14. Exercise 14 — When Is `count_over_time` Equal to 0?

A series has zero raw samples in a 10-minute window. Does:

```promql
count_over_time(node_memory_MemAvailable_bytes[10m]) < 10
```

always return a 0 element for completely absent series?

**Solution:** **no**. Range selectors with zero samples for a series normally emit no element; `count_over_time` does not automatically "zero-fill every missing instance". Use an `up`/inventory baseline with `unless` to catch both total absence and sparse sampling.

### 18.15. Exercise 15 — Backup Data Age vs. Sample Age

An exporter continuously serves an old `local_backup_last_success_timestamp_seconds` Gauge from three days ago. Why might:

```promql
time() - timestamp(local_backup_last_success_timestamp_seconds)
```

return only a few seconds?

**Solution:** `timestamp(metric)` is the timestamp of the **latest scraped sample Prometheus chose**, which stays fresh because every scrape re-exposes the stale Gauge value. For **business success age**, compute:

```promql
time() - local_backup_last_success_timestamp_seconds
```

with **Unit Duration seconds**. To display the last success date/time, query the Gauge timestamp directly with a Unix Date/time unit.

### 18.16. Exercise 16 — `$__interval` or `$__rate_interval`?

Scrape interval is 30 seconds; zooming tightly sets `$__interval=10s`. The expression:

```promql
rate(http_requests_total[$__interval])
```

returns no data. What should change?

**Solution:** use `$__rate_interval` for `rate`/`increase` on Grafana Prometheus datasources:

```promql
rate(http_requests_total[$__rate_interval])
```

and ensure datasource/Min step reflects the real scrape interval. `rate` requires enough raw samples, though adjusting the window cannot rescue a target that is not being scraped.

### 18.17. Exercise 17 — No Data vs. Missing Series

A Grafana-managed alert outputs p95 for two regions. Region A still has data while Region B disappears. Is this necessarily **query-wide No Data**?

**Solution:** no. The query still returns Region A, so this is a **missing alert instance/series**, not query-wide No Data. Check how your Grafana version handles missing series or add an expected-regions baseline plus a dedicated PromQL absence alert. Do not expect a query-wide No Data policy to reliably catch every vanished instance.

### 18.18. Exercise 18 — `or vector(0)` Can Produce Strange Legends

Query:

```promql
rate(http_requests_total{job="api"}[5m]) or vector(0)
```

can add a series lacking `instance` alongside original series. Why?

**Solution:** `vector(0)` produces **a single unlabeled 0 sample**. It does not fill 0 for **each instance**. When zero-fallback is valid per business rules, use a baseline like `0 * (up{job="api"} == 1)` with `or on(job,instance)` and monitor metric absence separately.

### 18.19. Exercise 19 — Mean of p95 Values

A Grafana Table Legend displays `Mean=0.4s` for a per-minute p95 line across a full day. Can you say "the day's p95 latency = 0.4s"?

**Solution:** no. That is the **mean of per-timestamp p95 estimates**, not the p95 across all requests in the day. To get full-period p95, compute from aggregated histogram counts/buckets over the intended window rather than averaging quantiles.

### 18.20. Exercise 20 — A Panel Showing "0 Errors" While Backend Is Down

An error ratio panel sets `No value = 0%`. The Prometheus datasource times out and returns no data. The on-call engineer sees `0%` and assumes zero errors. What went wrong?

**Solution:** `No value` is not a measurement; it can make an empty cell look healthy when a field is null while **the query/datasource failed**. Always show **No data/Error** clearly, alert on query/backend health, and never treat missing data as 0% errors. Also note that if the query returns no fields at all, `No value` may not even produce a Stat value properly.

### 18.21. Grafana/Prometheus Verification Lab

Perform these in a **test environment dashboard and datasource**:

1. Confirm the datasource points to the right test Prometheus, with `up` and a suitable Counter/Gauge.
2. Create a Time series query `rate(http_requests_total[$__rate_interval])` and observe the default Unit.
3. Create a bytes panel using `node_memory_MemAvailable_bytes`; select Bytes IEC and confirm formatted units.
4. Create two variants of a ratio: 0–1 query with Percent (0–1), and ×100 query with Percent (0–100); compare them.
5. Create a classic histogram p95 panel (if available), set Unit Seconds, and verify `0.2 s` formats near `200 ms`.
6. Set Prometheus Custom legend `{{cluster}} / {{instance}}`; confirm output retains both labels.
7. Test Display name `${__field.labels.instance}` and a field override; observe legend precedence.
8. Toggle legend List ↔ Table with Last/Min/Max/Mean; verify what each calculation means over the time range.
9. With test data containing a `null` sample, compare Connect null values Never/Always/Threshold.
10. Test two distant points **with no null rows in between** and configure Disconnect values threshold if supported by your version.
11. Create a Stat panel using Last (not null) on data ending in nulls; observe why stale values stay visible.
12. In the lab, simulate an exporter returning `up=0`, a missing metric while `up=1`, and a target removed from discovery; compare raw PromQL tables.
13. Open Explore and Query Inspector for each scenario; record query, step, timestamps, series count, and datasource errors (if any).
14. Create an `up` health panel with value mappings 1→UP, 0→DOWN; handle missing series explicitly.
15. Create a panel or query `up==1 unless on(job,instance) required_metric` to list targets missing a required metric.
16. Test a Grafana-managed alert No Data rule and contrast with losing one region while others remain; avoid noisy notifications to production routes.
17. Review series count/cardinality, Unit, legend, No value, alert engine, and panel description before saving.

**Completion criteria:** you can explain **raw PromQL values, proper units/scales, retained labels, legend logic, how missing-data spans are rendered, and whether telemetry is trustworthy**, verified via Query Inspector/Explore.

## 19. Checklist for Units, Legends, and Missing Data

### 19.1. Before Setting Units

- [ ] Identified whether each metric is a **Counter, Gauge, classic/native histogram**, or recorded metric.
- [ ] Identified whether PromQL returns **bytes, bytes/s, bits/s, seconds, duration, count, requests/s, CPU cores, or fraction**.
- [ ] Avoided applying `rate` to recorded metrics that are already rates.
- [ ] Used **Percent (0–1)** for 0–1 fractions, or **Percent (0–100)** after multiplying by 100.
- [ ] Kept raw bytes with IEC bytes directly; never divided to GiB while keeping Unit Bytes.
- [ ] Never attached percent to CPU cores or p95 histogram durations.
- [ ] Distinguished **absolute Unix timestamps** from **durations since an event**.
- [ ] Aligned Min/Max and thresholds with the **raw field scale**.
- [ ] Chose readable Decimals without claiming precision beyond underlying metrics.
- [ ] Split panels or used **field overrides/axes** properly when metrics have different units.

### 19.2. Before Configuring Legends

- [ ] Defined what each line represents: `job`, `instance`, `namespace/service`, or `route/status`.
- [ ] Retained all **labels required to distinguish lines**, including `cluster` when IPs collide.
- [ ] Used `{{label}}` in Prometheus Custom legends and `${__field.labels.label}` in Grafana Display names.
- [ ] Avoided identical legend text across distinct series without explanation.
- [ ] Excluded noisy scrape metadata like `endpoint`, `monitor`, or `replica` from legends.
- [ ] Kept user/request IDs out of TSDB rather than adding them for detailed legends.
- [ ] Named Legend Table Values (Last/Min/Max/Mean) **accurately for their statistical meaning**.
- [ ] Never called **mean of per-step p95** the **overall p95 across all requests in the window**.
- [ ] Avoided treating Last (not null) as proof of a current sample.
- [ ] Verified field overrides/transformations do not unexpectedly overwrite Display name.

### 19.3. Before Handling Nulls or No Data

- [ ] Distinguished **true 0**, **null**, **missing samples**, **vanished series**, **NaN**, and **query errors**.
- [ ] Never used `No value` to turn unknown/error into healthy output (like 0% errors).
- [ ] Configured `Connect null values` thoughtfully; never bridged long gaps when telemetry loss signals trouble.
- [ ] Considered `Disconnect values` when distant points lack explicit nulls between them.
- [ ] Used `Show points` and raw queries to verify timestamps when needed.
- [ ] Matched `rate` windows to scrape interval; used `$__rate_interval` in Grafana Prometheus queries where appropriate.
- [ ] Prevented query step/Min step/Max data points and time ranges from disguising sparse data as nonexistent or vice versa.
- [ ] Included `up`/freshness/metric-presence panels for critical monitoring.
- [ ] Used expected baseline + `unless on(...)` instead of job-wide `absent(metric{job=...})` when catching **per-target metric loss**.
- [ ] Maintained expected inventory if targets vanishing from discovery must be detected.
- [ ] For heartbeat timestamps, subtracted the **last success value**, not only sample timestamp.
- [ ] Checked **No Data**, **Error**, and **Missing Series** policies per version for Grafana-managed alerts.
- [ ] Added separate rules for scrape down/metric absent for Prometheus-managed alerts where needed.
- [ ] Verified missing segments via Explore/Query Inspector or API rather than fixing presentation alone.

### 19.4. Before Handing Over an Operational Dashboard

- [ ] Panel title states both quantity and entity scope.
- [ ] Panel description records query source, Unit, window, labels, and missing-data policy.
- [ ] Series count/cardinality and query duration stay within operational budgets.
- [ ] Dashboard checked across short/long time ranges and common screen sizes.
- [ ] Targets can be located unambiguously from legends without confusing clusters/namespaces.
- [ ] Tested with a 0 value, a null/missing sample, and a datasource error.
- [ ] Runbook links or debug panels provided for telemetry loss scenarios.
- [ ] Label, query unit, and null-fill edits reviewed as **dashboard semantic changes**.

## 20. Summary of Core Principles

**Grafana visualizes PromQL results; it does not replace PromQL semantics.** When reading a dashboard, ask:

1. **What does this number measure?** Cumulative Counter, rate/second, Gauge, ratio fraction, or quantile?
2. **Is the unit on the right scale?** Percent 0–1 vs. Percent 0–100; bytes vs. GiB; seconds vs. milliseconds; cores vs. utilization %.
3. **Who owns each line?** Legends must reflect labels preserved after PromQL aggregation, especially `cluster`/`instance`/`namespace`.
4. **Does real data exist across every plotted timestamp?** Connecting nulls is purely visual; Last (not null) can be stale; No value is not a 0 measurement.
5. **Does missing data matter?** `up=0`, absent metrics, lost discovery, sparse sampling, and overdue business heartbeats each have distinct causes and alerts.
6. **Can it be proven from the source?** Use Explore, Query Inspector, and the Prometheus API to separate empty queries, datasource errors, differing steps, wrong labels, and presentation issues.

A good dashboard is not one that **always draws pretty lines**, but one that **never misleads on-call engineers when data becomes untrustworthy**.

## 21. Official References

### Grafana — Panel and Datasource Configuration

- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): Unit, Decimals, Display name, No value, Min/Max, and Field overrides; explains why formatting does not alter underlying data.
- [Grafana — Configure a legend](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/): Visibility, List/Table, Placement, Values, series visibility, and sorting.
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/): Connect null values, Disconnect values, Show points, interpolation, stacking, axes, legends, and value mappings.
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/): single-value/reduce calculations, field naming, standard options, and sparklines.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Auto/Verbose/Custom legends, query type, Min step, Builder/Code, and Query Inspector.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__rate_interval`, scrape interval, and dashboard variables.
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): filtering/joining/transforming fields and consequences when displayed data diverges from raw query results.
- [Grafana — Handle missing data in Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/guides/missing-data/): No Data vs. Missing Series, missing-data policies, and dedicated alerting.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): datasource URL, connectivity, and query/scrape interval settings.

### Prometheus — Source Data and Queries

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, evaluation timestamps, lookback/staleness, and selectors.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `absent`, `absent_over_time`, `present_over_time`, `count_over_time`, `time`, and `timestamp`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on`, `unless`, `or`, vector matching, and comparison semantics.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): identifying a time series by metric name and labels.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range`, and reading raw results/timestamps.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): thresholds and alert instance presence when series are missing.
- [Prometheus — Grafana integration](https://prometheus.io/docs/visualization/grafana/): using PromQL and legend templates in Grafana with a Prometheus datasource.
