# Native data units and display units

## Lesson objectives

A Grafana panel showing **“p95 latency = 0.42 ms”** looks great. Yet if the raw data from Prometheus is actually **0.42 seconds**, the true latency must be read as **420 ms**. Picking the wrong unit in a panel can cause on-call responders to underestimate impact by **1,000x**, even when the query and source data are completely accurate.

In the **Data Modeling** chapter of the Grafana module, learners should treat units as part of **data semantics**. Grafana queries and visualizes metrics, logs, and traces from Prometheus, Loki, Tempo, and compatible sources; dashboard accuracy relies on knowing what quantity a number measures, its source unit, applied calculations, and how it is shown to viewers.

After this lesson, you can:

- Distinguish **native unit**, **post-query/transformation unit**, and **display unit** of a field in Grafana.
- Choose accurate units for time, data size, rate, percentage, CPU, and counts; distinguish **SI/IEC**, **bit/byte**, **seconds/milliseconds**, and **ratio/percent**.
- Write PromQL, LogQL, or SQL queries with clear unit semantics; avoid invalid additions, divisions, or misleading representations.
- Configure **Standard options → Unit**, **Decimals**, and **Field overrides** for panels; know when an actual unit conversion calculation is required.
- Design dashboards/Explore views, transformations, links, and alert thresholds consistent with query units.

> **Core principle:** Unit is a property of the **measured value and executed calculations**. The **Unit** option in Grafana primarily controls **formatting/display** of values. Picking a nice-looking unit label does not mean source data was properly converted.

---

## 1. Three unit layers in the data pipeline

Consider the same measurement “request processing time”:

1. **Native data unit:** Application/exporter publishes `0.42` in **seconds**; in Prometheus the metric name may end in `_seconds`.
2. **Post-query unit:** PromQL returns `0.42` seconds. If the query multiplies by `1000`, the result is `420` **milliseconds**.
3. **Display unit:** In Grafana, set field Unit to **seconds (s)** when returned value is `0.42`; or Unit **milliseconds (ms)** when returned value is `420`.

Grafana can **automatically pick an appropriate prefix/formatting when displaying** a declared unit; for example, small second values can be rendered as milliseconds. However, if a field holds `0.42` seconds and you force Unit to **milliseconds**, Grafana treats that number as `0.42` milliseconds rather than multiplying by `1000` to fix source semantics.

```mermaid
flowchart LR
    S["Signal emitter<br/>0.42 seconds"] --> Q["Query<br/>0.42 seconds"]
    Q --> T["Convert unit via math?<br/>× 1000 → 420 ms"]
    Q -->|Keep raw value| U1["Grafana Unit: seconds<br/>displays scaled to seconds"]
    T --> U2["Grafana Unit: milliseconds<br/>displays scaled to milliseconds"]
    Q -.->|Error: labeling s number as ms| W["0.42 ms<br/>1000x semantic error"]
```

### Three concepts to document alongside a metric

| Concept | Question | Good example |
| --- | --- | --- |
| **Quantity** | What is being measured? | Duration of an HTTP request |
| **Value unit** | Does this number mean seconds, milliseconds, bytes, or requests? | `0.42 s` |
| **Display formatting** | How are the number and symbol rendered? | `420 ms` or `0.42 s` |
| **Metric type/semantics** | Gauge, counter, histogram; count or rate? | Latency histogram buckets, from which p95 is derived |
| **Time context** | Measured at an instant or over a window? | p95 of requests over a 5-minute window |

A trustworthy dashboard requires knowing **both quantity and metric type**, not merely selecting a unit symbol. For example, `http_requests_total` is a **request count counter**; `rate(http_requests_total[5m])` is **requests/second**; `increase(http_requests_total[5m])` is **requests added in the 5-minute window** (estimated from scraped samples).

## 2. Common unit families in observability

| Data | Unit at source or after math | Grafana display suggestion | Easy-to-make mistake |
| --- | --- | --- | --- |
| Duration/latency | Seconds (`s`), milliseconds (`ms`), microseconds (`µs`), or nanoseconds (`ns`) | Choose unit **matching returned number** | Labeling a `s` number as `ms` |
| Memory/capacity | Bytes (`B`) | Bytes with SI/IEC per definition | Confusing `MB` with `MiB` |
| Network traffic counter | Total bytes | Total bytes; after `rate`: **B/s** | Confusing `B/s` with `bit/s` |
| HTTP request counter | Request count since process start | Count; after `rate`: **requests/s** | Using rate then setting unit “requests” |
| Error rate | Fraction `0–1` or percentage `0–100` | **Percent (0.0–1.0)** or **Percent (0–100)** matching query | Showing `0.05` as `0.05%` when real value is `5%` |
| Cumulative CPU time | CPU-seconds | After `rate`: **CPU cores**; normalized becomes percentage | Reading `1.5 cores` as `1.5%` |
| Temperature | °C or °F | Correct unit system and conversion math | Changing °C label to °F while keeping same number |
| Currency | VND, USD, EUR, etc. | Currency symbol matching source | Putting USD symbol on VND data |
| Log duration field | e.g., `duration_ms` | ms if parser keeps raw; s if divided by 1000 | Seeing “duration” field and guessing seconds |
| Trace duration | Duration derived from spans per source encoding/schema | Appropriate time unit after plugin processing | Assuming every trace field is milliseconds |

### One unit does not tell the whole story

Two measurements both have unit “seconds” yet differ fundamentally:

- `process_cpu_seconds_total`: **cumulative CPU time consumed**, a counter; taking `rate` yields average **CPU cores** utilized.
- `http_request_duration_seconds_sum`: **cumulative request duration**, also a counter; dividing `_sum` rate by `_count` rate yields **average duration per request**.

Similarly, `http_request_duration_seconds_bucket` has bucket boundaries (`le`) measured in seconds, yet **the `_bucket` sample value is a cumulative request count**, not seconds. Only `histogram_quantile` produces a latency value in the unit of the bucket boundaries.

---

## 3. Basic unit conversions and dashboard implications

### 3.1. Seconds, milliseconds, microseconds, and nanoseconds

| Equivalent value | Interpretation |
| --- | --- |
| `1 s = 1,000 ms` | Seconds ↔ milliseconds |
| `1 ms = 1,000 µs` | Milliseconds ↔ microseconds |
| `1 µs = 1,000 ns` | Microseconds ↔ nanoseconds |
| `0.42 s = 420 ms` | One request took 420 milliseconds |
| `750 ms = 0.75 s` | Latency near one second |

When a source measures `420` **ms**, dividing by `1000` in the query produces `0.42` **s**. Then simply set **Unit = seconds**. Do not divide by `1000` in PromQL and also divide again in a transformation, or values will be off by another 1,000x.

### 3.2. Bytes, bits; SI and IEC

**Bit** is written `b`, while **byte** is written `B`:

- `1 B = 8 b`.
- `1 kB = 1,000 B`; `1 MB = 1,000,000 B` in **SI**.
- `1 KiB = 1,024 B`; `1 MiB = 1,048,576 B` in **IEC**.
- `10 MB/s` and `10 MiB/s` are two different speeds; `10 MB/s = 80 Mb/s` using decimal units and ignoring overhead.

Common mistakes when monitoring network and disk:

| Source value | Correct understanding | Config / calculation |
| --- | --- | --- |
| `1048576` bytes | `1 MiB` or ~`1.05 MB` | If keeping raw bytes, choose IEC or SI bytes display as needed |
| `12500000` B/s | `12.5 MB/s = 100 Mb/s` | For bit/s, multiply by `8` then choose bit/s unit |
| `1073741824` bytes | `1 GiB` or ~`1.074 GB` | Choose the matching capacity representation |
| `0.75` GB (decimal) | `750 MB` | Do not label `GiB` when source uses SI |

Do not write “MB” loosely in titles if actually displaying MiB. For cross-team dashboards, standardize SI/IEC conventions and note them in panel descriptions.

### 3.3. Ratio and percent: two different numeric scales

Suppose out of 1,000 requests, 50 failed:

```text
error_ratio   = 50 / 1000 = 0.05      (fraction from 0 to 1)
error_percent = 0.05 * 100 = 5         (percentage from 0 to 100)
```

Two common Grafana display choices correspond to:

- **Percent (0.0–1.0):** Use when returned value is `0.05`; screen shows ~**5%**.
- **Percent (0–100):** Use when returned value is `5`; screen shows **5%**.

If query output is `0.05` and you choose the 0–100 percent unit, viewers see ~**0.05%**, 100x lower than reality. If the query already multiplied by 100 and you choose 0–1 percent, displayed value becomes **500%**.

**Distinguish percent from percentage points:** An error rate rising from 2% to 5% is an increase of **3 percentage points**, equivalent to a **150%** relative increase over the baseline. Misstating this easily misjudges incident severity.

---

## 4. A metric's “unit contract” table

Before creating a panel, check quantity metadata. A practical habit is making a compact table:

| Metric / field | Type | Pre-query unit | Common calculation | Post-query unit |
| --- | --- | --- | --- | --- |
| `process_resident_memory_bytes` | Gauge | bytes | Direct | bytes |
| `http_requests_total` | Counter | requests | `rate(...[5m])` | requests/second |
| `node_network_receive_bytes_total` | Counter | bytes | `rate(...[5m])` | bytes/second |
| `process_cpu_seconds_total` | Counter | CPU-seconds | `rate(...[5m])` | CPU cores |
| `http_request_duration_seconds_sum` | Counter | cumulative seconds | `rate(_sum) / rate(_count)` same scope | seconds/request |
| `http_request_duration_seconds_bucket` | Histogram buckets | **observation count**; `le` in seconds | `histogram_quantile(...)` on bucket rates | seconds |
| `log.duration_ms` | Numeric log field | milliseconds | `avg_over_time(... unwrap ...)` | milliseconds |
| `orders.elapsed_ms` | Numeric SQL column | milliseconds | `AVG(...)` or divide by `1000` | milliseconds or seconds per query |

Metric names are illustrative; specific systems may follow other metric conventions. Suffixes like `_seconds` or `_bytes` suggest units per Prometheus conventions, yet you must still verify the exporter and instrumentation docs. Never deduce units from panel titles.

### Why record the calculation too?

Units can change across operations:

- `bytes / second = B/s`.
- `CPU-seconds / second = CPU cores`.
- `seconds accumulated / request count = seconds/request`.
- `failed requests / total requests = ratio`; multiply by 100 for percent.
- `requests/second × 60 = requests/minute`.
- `bytes + bytes` makes sense, whereas **bytes + seconds** has no physical meaning without defining a new formula.

A chart with two series of different units can still plot, yet visual proximity of lines **does not prove shared scale or causal correlation**.

---

## 5. Prometheus/PromQL: keeping units consistent end-to-end

### 5.1. p95 latency from a classic histogram

Assume the application exposes `http_request_duration_seconds_bucket` as a **classic histogram** with label `service`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout-api"
      }[5m]
    )
  )
)
```

**Output unit: seconds**, because bucket boundaries `le` are defined in seconds. If the query returns `0.42`:

| Approach | Query value | Grafana Unit | Interpretation |
| --- | --- | --- | --- |
| Keep as-is | `0.42` | seconds (s) | Correct: `0.42 s` or auto-formatted ~`420 ms` |
| Convert via math `1000 * histogram_quantile(...)` | `420` | milliseconds (ms) | Correct: `420 ms` |
| Leave query unchanged, set Unit = milliseconds | `0.42` | milliseconds (ms) | **Wrong by 1,000x** |
| Multiplied by 1000, still set Unit = seconds | `420` | seconds (s) | **Wrong by 1,000x** |

**Do not average per-pod p95 values to get service-wide p95**. For classic histograms, aggregate buckets by `le` and desired grouping dimensions before calling `histogram_quantile`. Native histograms use their own dedicated query syntax.

### 5.2. Request rate and request count

Assume the exporter has counter `http_requests_total`:

```promql
sum(
  rate(http_requests_total{service="checkout-api"}[5m])
)
```

Output is **requests/second**. If the query returns `35`, the right reading is an average rate of roughly **35 requests/second** over the 5-minute window, not “35 requests in 5 minutes”.

To compute requests **added in 5 minutes**:

```promql
sum(
  increase(http_requests_total{service="checkout-api"}[5m])
)
```

Output is **requests per 5-minute window**; because Prometheus estimates from samples and handles counter resets, `increase` can return non-integer values. On a dashboard, name panels clearly:

- `HTTP request rate (requests/s)` for `rate`.
- `HTTP requests in trailing 5m` for `increase`.

Merely changing the panel unit from “requests/s” to “requests” **does not turn `rate` into `increase`**.

### 5.3. Error rate: ratio or percent?

Example query for a **0–1 fractional ratio**:

```promql
sum(
  rate(http_requests_total{
    service="checkout-api", status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_requests_total{
      service="checkout-api"
    }[5m])
  ),
  1e-9
)
```

Choose **Unit → Percent (0.0–1.0)**. Using `clamp_min` avoids division by zero, though keep in mind **very low request counts** still produce noisy swings. Label name `status` is illustrative and not guaranteed across all exporters.

To output **0–100** directly, write:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

And select **Unit → Percent (0–100)**. Before setting a “5%” threshold, agree whether the query returns `0.05` or `5`.

### 5.4. Storage size and byte rates

To plot memory currently in use:

```promql
process_resident_memory_bytes{job="checkout-api"}
```

Native unit is **bytes**. Keep the query unchanged and pick a suitable **bytes** format in Grafana (SI/IEC per dashboard convention). Do not multiply/divide manually just to display KiB, MiB, or GiB.

To plot receive throughput:

```promql
sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
```

Unit is **B/s**. If you want **bit/s**, multiply by `8` in the query:

```promql
8 * sum by (instance) (
  rate(node_network_receive_bytes_total[5m])
)
```

The new unit is **bit/s**. Select the matching format on the panel. Do not merely switch the label from `B/s` to `bit/s` without changing the number, as that under-reports by 8x.

### 5.5. CPU: CPU-seconds is not “CPU percentage”

Suppose `process_cpu_seconds_total` is a cumulative CPU time counter:

```promql
rate(process_cpu_seconds_total{job="checkout-api"}[5m])
```

Result is **CPU-seconds/second ≈ CPU cores used**. For example, `1.5` means average consumption equivalent to **1.5 CPU cores**, not 1.5%.

To express as “% of **one core**”, you can multiply by `100` (1.5 cores = 150% of one core), whereas to express “% of total CPU capacity allocated to the container/host” you need the **exact capacity/quota denominator**. Depending on environment, CPU usage exceeding 100% of one core is completely normal.

Example with node exporter, busy CPU ratio per instance (assuming idle data is collected for all CPU cores):

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

Result is **0–100%** average core utilization per instance under this measurement; pick **Percent (0–100)**. Do not use this formula to infer container quota utilization if metrics and denominators differ.

---

## 6. Logs and traces: units are not always in metric names

### 6.1. Log fields can hold milliseconds as numbers or strings

Application logs:

```json
{
  "time": "2026-01-15T09:10:05Z",
  "service": "checkout-api",
  "route": "/checkout",
  "duration_ms": 420,
  "status": 500,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The value `duration_ms = 420` is **milliseconds** per the **application contract**. If a log merely prints `duration = 420` without stating a unit, investigators must check instrumentation/log schemas; never guess seconds.

In Loki, LogQL can use the JSON parser and **unwrap** numeric fields to aggregate, e.g.:

```logql
avg_over_time(
  {service="checkout-api"}
  | json
  | unwrap duration_ms
  | __error__="" [5m]
)
```

The output here is **milliseconds**, because averaging preserves the unwrapped field's unit. Chart timestamps come from logs per Loki config, not business database `created_at` timestamps.

To express in seconds, divide by `1000` in the query (if supported by LogQL/data source expression syntax) or use an appropriate Grafana calculation. Then update the Unit declaration accordingly.

**Note:** Log fields must parse cleanly as numbers; JSON strings with suffixes like `"420ms"` may need extra extraction/parsing. Label `service` exists only if the Loki pipeline mapped that field as a label; schemas vary across systems.

### 6.2. Tempo spans and trace durations

Trace data carries start/end timestamps for spans; raw encoding and field types are governed by the tracing/OTLP system. Grafana Tempo/Explore can render span durations in friendly units such as ms or s. **Do not deduce units solely from a number seen in a payload or log**; verify the field standard and plugin/query handling.

Example Trace waterfall shows:

```text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736
POST /checkout                    0.83 s
  ├─ validate-cart                 30 ms
  ├─ call payments                760 ms
  │   └─ wait-for-connection      700 ms
  └─ serialize-response            10 ms
```

`0.83 s` and `830 ms` are the same duration. When comparing a Tempo duration against a Loki `duration_ms` and a Prometheus `_seconds` histogram, convert them to the **same true unit** and matching request scope, checking `trace_id`/service/version; a single log and a single trace do not automatically represent service-wide p95.

### 6.3. Differences across source units and measurement types

- **Log count:** `count_over_time(...[5m])` returns **log lines in the interval**; it is not logs/second and does not automatically equal failed requests.
- **Trace duration:** duration of one span or trace; does not automatically equal end-to-end HTTP latency if tracing does not cover every step.
- **Metrics p95:** quantile estimated over the request distribution of the corresponding window; a single trace duration is not p95.

Values can all be displayed with ms or “count”, yet their **statistical meanings** differ substantially.

---

## 7. SQL and cloud sources: understand values before picking Unit

### 7.1. SQL: durations can be computed in multiple units

Suppose a PostgreSQL reporting database has table `request_audit` with timestamp columns `started_at` and `finished_at`. To return **seconds**:

```sql
SELECT
  $__time(started_at),
  EXTRACT(EPOCH FROM (finished_at - started_at)) AS duration_seconds
FROM request_audit
WHERE $__timeFilter(started_at)
  AND finished_at IS NOT NULL
ORDER BY started_at;
```

`EXTRACT(EPOCH FROM interval)` yields seconds. In Grafana, set **Unit = seconds**. To return milliseconds, use:

```sql
SELECT
  $__time(started_at),
  1000.0 * EXTRACT(EPOCH FROM (finished_at - started_at))
    AS duration_ms
FROM request_audit
WHERE $__timeFilter(started_at)
  AND finished_at IS NOT NULL
ORDER BY started_at;
```

And set **Unit = milliseconds**. This is illustrative syntax for **PostgreSQL**; do not assume every SQL data source supports `EXTRACT(EPOCH...)` or identical macros.

### 7.2. Epoch seconds vs. epoch milliseconds

Suppose a source returns Unix timestamps as integers:

- `1700000000` can be **epoch seconds**.
- `1700000000000` can be **epoch milliseconds**.

Both numbers denote the same instant only when interpreted with their matching unit. Assigning Unit “datetime” to a field does not fix a timestamp scaled off by 1,000x; select the macro/field type and epoch conversion suited to the plugin.

If an SQL table has both `created_at` and `failed_at`, pick the column matching **the event you intend to measure**. Both show time, yet “when request was created” and “when transaction failed” are different quantities.

### 7.3. Cloud metrics have their own units and statistics

CloudWatch, Azure Monitor, and Google Cloud Monitoring describe units in metric metadata while letting you pick statistic/aggregation (Sum, Average, Maximum, etc.) and period/alignment.

Examples:

- CPU utilization may be **percent (0–100)** supplied by the provider.
- Network data may be **bytes** per period, or **bytes/second**, depending on metric and statistic.
- A wait-time metric may be in **milliseconds**, **seconds**, or a histogram/distribution.

Do not mechanically apply Prometheus `rate` formulas to pre-aggregated CloudWatch metrics. Before standardizing a panel, look up **metric definition, unit, period, and statistic** in the cloud source.

---

## 8. Configuring Unit, Decimals, and Field overrides in Grafana panels

In the Grafana panel editor, typically go to **Field → Standard options → Unit**. Exact menu placement/names may vary by visualization, plugin, and Grafana version.

### 8.1. How to configure properly

1. Open the panel and inspect **data source/query**, e.g., Prometheus returns `0.42` seconds.
2. In **Explore** or panel Query inspector, inspect returned values and deduce the unit from the metric/expression, not from existing labels.
3. Under **Standard options → Unit**, select **seconds (s)** because the field holds seconds.
4. Under **Decimals**, pick readable decimal precision; for supported units, Grafana can auto-select display prefixes.
5. Set **Title, description, legend** naming the quantity and window: e.g., `p95 HTTP latency — checkout-api (5m)`.
6. If multiple fields in one panel have different units, use **Overrides** to target each field and assign its Unit individually.

**Decimals only affects number formatting**, not measurement precision or sample count. A panel showing `0.00` may simply be rounding `0.004`; increase decimals or switch to a fitting unit when inspecting small metrics.

### 8.2. When one panel has multiple series

Sensible layouts:

| Situation | Reasonable display | Avoid |
| --- | --- | --- |
| p50, p95, p99 latency all in seconds | One panel, shared Unit = seconds | Labeling one ms and another s without converting values |
| Memory used and memory limit both bytes | One panel, shared Unit = bytes/IEC | Dividing one by 1024² while leaving raw bytes, yet sharing “MiB” |
| CPU cores and CPU utilization percent | Two panels, or overrides + clearly labeled axes | Sharing one Y-axis as if both had the same unit |
| HTTP requests/s and error ratio | Two panels, or clear separate axes/fields | One panel-wide Unit conflating rate with % |
| Byte/s and bit/s | Convert to a common unit deliberately | Assigning B/s to two mismatched sources |

**Field overrides** can configure unit, decimals, min/max, and thresholds per field or matched set. Re-check after renaming aliases/series: an override matching by field name can stop applying when names change. A new series failing to match an override falls back to the default unit and renders misleadingly.

### 8.3. Do transformations change native units?

Grafana has **transformations** such as Add field from calculation, Organize fields, or Reduce to reshape data frames for display. If Add field from calculation multiplies by `1000` to create `duration_ms`, **the new field's values changed** from seconds to milliseconds; assign the unit to the **new field**, and avoid reusing the seconds field with an ms label.

Distinguish:

- **Unit/Decimals/Display name:** Primarily changes **how results are read**.
- **Query calculation/transformation:** Can change **numeric values** and mathematical units.
- **Legend formatting or field rename:** Does not prove data was converted.
- **Dashboard provisioning:** Stores panel, unit, and override definitions consistently across environments; does not alter data in the backend.

If an alert rule is evaluated at the backend or in Grafana Alerting, inspect **the expression and threshold inside the rule itself**. Panel Unit/Decimals generally **do not convert values compared by the alert evaluator**. Never take a chart threshold as proof that the alert rule uses the same unit.

---

## 9. Thresholds, axes, tooltips, and signal linking

### 9.1. Thresholds always have an explicit implicit unit

Suppose an SLO sets p95 latency below **500 ms**:

| Query result | Field unit | Numeric threshold to set | Meaning |
| --- | --- | --- | --- |
| `0.42` | seconds | `0.5` | 0.5 s = 500 ms |
| `420` | milliseconds | `500` | 500 ms |
| `0.42` | seconds, yet threshold set to `500` | `500` | **Wrong:** equivalent to 500 s |
| `420` | milliseconds, yet threshold set to `0.5` | `0.5` | **Wrong:** 0.5 ms |

Panel thresholds apply to field values produced by the panel's expressions/transformations. Alert rules can have separate queries/expressions; verify those thresholds independently.

### 9.2. Y-axes and tooltips easily mislead viewers

- **Y-axis** needs clear unit and range: if displaying error rate %, avoid tooltips reading “0.05” under a “5%” title without explanation.
- **Min/Max** helps consistent comparison, yet avoid clipping axes to create false visual stability without calling it out.
- **Too few decimals** turn small numbers into 0; too many add clutter.
- **Legends** should note entity and unit/window when multiple series exist.
- **Auto-scaling units** aid readability, yet learners must know which underlying unit the raw numbers use.

### 9.3. Linking metrics, logs, and traces must preserve context

A data link from a latency panel to Loki/Tempo Explore should pass **time range, service, environment, or trace ID** appropriately. Links do not convert log duration into histogram duration or guarantee identical request sets.

Investigation example:

1. Prometheus p95 panel returns `0.82 s`; Grafana displays roughly `820 ms`.
2. Loki log shows `duration_ms = 900` for an errored request.
3. Tempo shows a connection-wait span of `0.75 s` for the same trace.
4. The investigator converts to one common unit to compare **820 ms, 900 ms, 750 ms**, noting **p95 summarizes a request population** whereas logs/traces show one specific request.

You cannot conclude the 80 ms difference between log and p95 is Grafana overhead: those two numbers do not measure the same dataset.

---

## 10. Practice scenario: dashboard reports “unusually low” latency

### Context

`checkout-api` experiences rising timeouts. The on-call responder sees on the dashboard:

| Panel | Displayed figure | Data source | Actual returned value |
| --- | --- | --- | --- |
| HTTP p95 latency | `0.85 ms` | Prometheus | `0.85` from `_seconds_bucket` histogram |
| Error ratio | `0.04%` | Prometheus | `0.04` from errors divided by total requests |
| Network receive rate | `20 b/s` | Prometheus | `20` from `rate(..._bytes_total[5m])` |
| Log average duration | `850 s` | Loki | `850` from `duration_ms` |
| Failed requests alert threshold | `500` | Rule query p95 seconds | `500` in rule with no conversion |

Glancing at the dashboard suggests fast service and negligible errors. Yet **all five spots have wrong or missing units**:

1. True p95 is **0.85 s = 850 ms**, not 0.85 ms.
2. Error ratio `0.04` equals **4%**, not 0.04%.
3. Network output `20` from bytes/second counter is **20 B/s**, equal to 160 bit/s.
4. Log field `850` is already **850 ms**, not 850 s.
5. If p95 alert threshold is **500 ms**, a rule querying seconds must compare against `0.5`, not `500`.

### Fixing workflow

**Step 1 — Check native units.** In Explore or Query inspector, inspect actual queries and metric/field names; check instrumentation schemas, log fields, and histogram structure. Record `seconds`, `fraction`, `B/s`, `milliseconds` in a unit table.

**Step 2 — Check if any numeric conversion already ran.** If PromQL multiplied by `1000`, result is ms; if keeping raw `0.85`, unit is s. Check panel transformations too so you do not convert twice.

**Step 3 — Fix Grafana Standard options.** Choose seconds for raw p95; Percent (0.0–1.0) for ratio; bytes/sec for network; milliseconds for log duration. Use field overrides if multiple series share one panel.

**Step 4 — Fix thresholds.** For p95 seconds query, set numeric threshold `0.5`; for millis query, set `500`. Check alert rules and panels separately—do not assume they share the same formula.

**Step 5 — Verify after fixing.** Compare known sample values against displayed numbers, tooltips, and rule evaluations. Only then investigate timeout root causes via logs/traces. If the dashboard is provisioned, update the source definition so future deployments do not revert the fix.

### Before/after comparison example

| Quantity | Before normalization | After normalization | Meaning |
| --- | --- | --- | --- |
| p95 latency | `0.85 ms` | **850 ms** | System is near or exceeding threshold |
| Error rate | `0.04%` | **4%** | Notable error level |
| Network | `20 b/s` | **20 B/s = 160 b/s** | Only unit presentation fixed, data unchanged |
| Log duration | `850 s` | **850 ms** | Consistent with sample request latency |
| Alert p95 > 500 ms | Compared against `500` seconds | Compared against **0.5 seconds** | Alert fires accurately on the same scale |

Numbers are solely to illustrate unit errors. Fixing display settings **does not fix the underlying system incident**; it lets operators assess health accurately.

---

## 11. “Unit-safe” dashboard design checklist

Before sharing or provisioning a dashboard:

- [ ] Every metric/field documents **quantity, source unit, data type**, and measurement window.
- [ ] For counters, decided between **total**, `rate`, or `increase`; post-calculation unit matches.
- [ ] For histograms, verified **bucket boundary unit** and output unit after `histogram_quantile`.
- [ ] Distinguished **seconds/ms/µs/ns**, **B/b**, **SI/IEC**, and **fraction/percent**.
- [ ] Queries and transformations convert units **deliberately, exactly once**.
- [ ] Standard options Unit and field overrides match the unit of **returned numbers**.
- [ ] Titles, legends, axes, and tooltips state accurate **units, time windows, and scopes**.
- [ ] Panel thresholds and alert rules use numbers whose **units match the query where evaluated**.
- [ ] Tested with a few **known sample values** to catch 8x, 100x, 1000x, and 1024x scaling errors.
- [ ] When linking Prometheus/Loki/Tempo/SQL/cloud, cross-checked **units, timestamps, groupings, and measurement meaning**.
- [ ] If provisioned, Unit, overrides, and thresholds are managed consistently in source definitions.

### Statements to revise before publishing

| Imprecise statement | Verifiable statement |
| --- | --- |
| “Memory is 512M.” | “Resident memory = 512 MiB (source bytes, IEC display).” |
| “CPU = 1.5%.” | “Converted from CPU-seconds, process uses an average of 1.5 CPU cores.” |
| “Errors are 0.05.” | “Error ratio = 0.05, equivalent to 5% of requests over 5 minutes.” |
| “Latency is 420.” | “HTTP p95 latency = 420 ms over a 5-minute window.” |
| “Traffic is 10 mega.” | “Receive throughput = 10 MB/s (SI), equivalent to 80 Mb/s.” |

---

## 12. Exercises and answers

### Exercise 1 — Seconds or milliseconds?

PromQL returns `0.275` from `histogram_quantile` on `http_request_duration_seconds_bucket`. An operator sets Grafana Unit to milliseconds.

**Questions:** (a) What is the unit of the raw value? (b) What is the true latency in ms? (c) What are two valid ways to configure the panel?

### Exercise 2 — Two types of percent

Panel A returns `0.08` from `failed/total`. Panel B returns `8` after multiplying by 100. Choose **Percent (0.0–1.0)** or **Percent (0–100)** for each panel and state what percentage viewers should see.

### Exercise 3 — Network throughput

A PromQL query `rate(node_network_receive_bytes_total[5m])` returns `1,250,000`. Express this in **B/s**, **MB/s (SI)**, and **Mb/s (SI)**. Can you set Unit to bit/s on the initial query without modifying the value?

### Exercise 4 — Counter, rate, increase

`http_requests_total` increased by roughly 3,000 requests over 5 minutes; average rate was fairly steady. (a) What is the approximate value and unit of `rate(...[5m])`? (b) What is the approximate value and unit of `increase(...[5m])`?

### Exercise 5 — CPU and alerts

`rate(process_cpu_seconds_total[5m]) = 1.2`. On-call reports “CPU 1.2%” and an alert compares this value against `80` because the design threshold was “CPU 80%”. Identify the errors and state what additional data is needed to calculate capacity percentage.

### Exercise 6 — Multi-source debugging

Prometheus reports request duration `0.9` from a seconds metric; Loki logs `duration_ms=900`; Tempo trace has a span of `0.65 s`. Do the numbers contradict each other? Can you use all three to assert one request has a p95 of 900 ms?

### Suggested answers

1. (a) **seconds**; (b) `275 ms`; (c) keep `0.275` + Unit seconds, or multiply by `1000` in query/transformation to `275` and use Unit milliseconds.
2. A uses **Percent (0.0–1.0)**; B uses **Percent (0–100)**. Both display **8%**.
3. `1,250,000 B/s = 1.25 MB/s = 10 Mb/s` (SI). For bit/s you must **multiply by 8**, then choose Unit bit/s; merely changing the label is wrong.
4. (a) `3000 / 300 = 10 requests/s`; (b) roughly `3000 requests over the 5-minute window`. Actual outputs are estimates based on samples, counter resets, and windowing.
5. `1.2` means **1.2 CPU cores** on average, not 1.2%. To compute “80% capacity” you need the allocated capacity/quota or core count as the denominator, using a consistent formula. If comparing a cores query, the threshold must be in **cores**, or normalize to percentage first.
6. `0.9 s = 900 ms` and log `900 ms` are compatible; span `650 ms` merely describes part of the request's execution time. **p95 is a statistic over a request population**, not an attribute of a single request. Same trace ID/scope and matching units are required for valid comparison.

---

## 13. Key takeaways and references

In Grafana, **source value → query → transformation → display format** are four steps to examine separately. Prometheus, Loki, Tempo, SQL, and cloud providers use different unit standards; a dashboard is only trustworthy when every conversion and threshold matches the actual unit of the numbers. Solid unit literacy supports incident analysis, panel design, variables and correlations, alerting, and accurate dashboard provisioning.

Official documentation for reference:

- [Grafana — Configure standard options (Unit, Decimals)](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
