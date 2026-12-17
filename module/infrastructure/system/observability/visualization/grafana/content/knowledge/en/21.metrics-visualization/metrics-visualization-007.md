# Setting Appropriate Units, Scales, and Rounding in Grafana

## 1. Objective: A Number Only Has Meaning When We Know What It Measures

During an on-call shift, a Grafana panel displays **3.7%** HTTP 5xx, **320 ms** p95 latency, **120 requests/s**, and **1 GiB** of memory. On-call responders can interpret these quickly when values come with **accurate units, valid calculations, and sensible precision**. Yet a single wrong option in Standard options can turn the exact same raw value `0.037` into **0.037%** instead of **3.7%**, or make `0.8` CPU cores read like **80% CPU** without defining a quota.

This is not merely cosmetic: wrong units and rounding can cause operations teams to misjudge **impact severity, SLO status, or scaling needs**.

This lesson belongs to the **Metrics Visualization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The scope covers designing Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning for incident analysis.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **raw value**, **measured quantity**, **query/transformation calculation**, **Unit/Decimals**, and **displayed text**.
2. Choose properly between **Percent (0.0–1.0)** and **Percent (0–100)**; know how to specify numerator/denominator.
3. Configure units for **seconds/milliseconds**, **bytes/bits**, **SI/IEC**, **count/rate**, **CPU cores/% quota**, and other common metric types.
4. Choose **Decimals** sufficient to retain critical detail without implying greater measurement precision than exists.
5. Apply **Field overrides** appropriately when a Table or panel has multiple numeric fields with different units.
6. Use matching raw units for **Thresholds, Min/Max, Gauge, and axes**; never confuse visual thresholds with Grafana Alerting condition evaluation.
7. Verify using **Explore, Query inspector, Inspect data, boundary data, and No data/staleness**.
8. Build a practical metrics dashboard with investigative paths to Loki logs and Tempo traces without distorting semantics.

> **Foundational rule:** Before opening the Unit menu, answer three questions: **What is the current raw number? What physical/counting quantity does it represent? Over what population and time window was it computed?** Only once those three are known should you select display formatting.

## 2. How a Value Forms on a Panel

```mermaid
flowchart LR
    A[Source telemetry<br/>counter / gauge / histogram]
    B[Backend query<br/>rate / increase / ratio / p95]
    C[Data frame<br/>Time / field / labels / raw values]
    D[Transformations<br/>calculate / reduce / join]
    E[Field options & overrides<br/>unit / decimals / display name]
    F[Visualization<br/>Table / Stat / Gauge / Time series]
    A --> B --> C --> D --> E --> F
```

Each layer can be audited with a question:

| Layer | Question to check | Example |
|---|---|---|
| **Instrumentation/source** | What is measured, and in what raw unit? | `http_request_duration_seconds` stores seconds |
| **Query/backend** | Does it compute rate, ratio, or quantile? | `rate(http_requests_total[5m])` returns requests/s |
| **Data frame** | Is the field number/time or string? | `error_ratio=0.037` is a number |
| **Transformations** | Does it multiply/divide, reduce series, or join tables? | `error_percent=error_ratio*100` |
| **Field display** | What unit does the formatter interpret? | Percent (0.0–1.0), 1 decimal |
| **Visualization** | Does Stat use Last or Max; how are axes/thresholds set? | "Current 5xx ratio" Stat uses Last |

**Important distinction:** Selecting Unit or Decimals generally **does not recompute the raw value** inside the data frame. Turning `0.037` into `3.7` via a query or transformation **recomputes the value**, whereas rendering `0.037` as **3.7%** via the Percent (0.0–1.0) formatter **formats** the number per convention.

Grafana may automatically rescale **unit multiples at render time** (e.g., seconds to ms, or bytes to MiB) depending on unit type, magnitude, and version. Still distinguish that from what **physical unit** the raw metric was instrumented or calculated in.

## 3. Preparing a "Measurement Contract" for Each Field

Before building panels, draft a small reference table for key metrics:

| Field/metric | Example raw value | Physical quantity | Scope/time window | Target display |
|---|---:|---|---|---|
| `http_5xx_ratio` | 0.037 | Ratio of 5xx / all HTTP requests | `checkout/prod`, 5m rate | **3.7%** |
| `http_request_rate` | 120 | HTTP requests/second | `checkout/prod`, 5m rate | **120 req/s** |
| `http_p95_seconds` | 0.320 | Seconds at 95th percentile | `checkout/prod`, 5m histogram | **320 ms** or **0.320 s** |
| `memory_working_set_bytes` | 1073741824 | Bytes | Pod at measurement time | **1 GiB** |
| `network_receive_bytes_per_second` | 125000 | Bytes/s | Interface, 5m rate | **125 kB/s** in SI |
| `cpu_usage_cores` | 0.8 | CPU cores | Pod, 5m rate | **0.8 cores** |
| `queue_depth` | 42 | Waiting items count | Queue at measurement time | **42 items** |
| `scrape_up` | 1 | Scrape status 0/1 | Prometheus target | **Scrape OK** if mapped |

Field names and numbers in this table are **illustrative only**. Never assume every application exposes these exact metrics/labels. In Explore, verify metric names, types, units, labels, instrument boundaries, and timestamps.

### 3.1. Units Can Include Time Windows

`120 requests/s` and `120 requests in 5 minutes` are completely different quantities even though both say **120**. Likewise, `40 log lines/5m` differs from `40 log lines/s`.

Therefore, panel titles/descriptions should state **time aggregation** when needed:

- **HTTP throughput – requests/s (rate 5m)**;
- **HTTP errors – requests (increase 15m)**;
- **Timeout log lines – count in 15m**;
- **Queue depth – items (last)**.

Unit alone describes only part of the semantics. Never let Unit obscure **how the query produced the number**.

## 4. Percentages: Two Common Raw Domains and the Double-100x Mistake

### 4.1. Percent (0.0–1.0) vs. Percent (0–100)

Grafana offers percentage Unit types corresponding to **two raw value domains**:

| Raw value | Original meaning | Appropriate Unit | Expected display |
|---:|---|---|---:|
| `0.037` | Ratio in 0–1 domain | **Percent (0.0–1.0)** | **3.7%** |
| `3.7` | Percentage already multiplied by 100 | **Percent (0–100)** | **3.7%** |
| `0.004` | Ratio 0–1 | Percent (0.0–1.0) | **0.4%** |
| `0.83` | Resource utilization fraction | Percent (0.0–1.0) | **83%** |
| `83` | Percentage point value | Percent (0–100) | **83%** |

**Mistake 1:** raw `0.037` with Percent (0–100) selected → displays near **0.037%**, understating reality by **100x**.

**Mistake 2:** query already multiplied `0.037 × 100 = 3.7` yet Percent (0.0–1.0) is selected → displays **370%**, overstating reality by **100x**.

### 4.2. The Ratio Formula Decides the Domain

With 37 HTTP 5xx out of 1,000 requests:

\[
\text{error ratio}=\frac{37}{1000}=0.037,
\qquad
\text{error percent}=100\times 0.037=3.7.
\]

These are **two numeric representations of the same quantity**, with different raw fields. With Unit Percent (0.0–1.0), keep raw `0.037`; with Percent (0–100), keep raw `3.7`. Never multiply by 100 in the query while also selecting a formatter that multiplies by 100.

### 4.3. The Denominator Decides Whether a Ratio Is Trustworthy

`1/2 = 50%` and `500/1000 = 50%` share the same percentage yet differ dramatically in impact and statistical stability. An investigative Table should display **`error_count`**, **`request_count`**, and **`error_ratio`** side by side.

Never average ratios with different denominators and call the result the combined ratio. Example:

| Bucket | HTTP 5xx | Requests | Ratio |
|---|---:|---:|---:|
| Bucket A | 5 | 100 | 5% |
| Bucket B | 5 | 900 | 0.556% |

- **Arithmetic mean of the two ratios** ≈ `(5% + 0.556%)/2 = 2.778%`.
- **Ratio across all requests** = `(5 + 5)/(100 + 900) = 1%`.

To evaluate an SLI across both buckets, you normally need **total numerator / total denominator**, not the `Mean` of per-bucket ratios. Percent units cannot fix wrong math.

### 4.4. Can a Percentage Exceed 100%?

A quantity representing a **fraction of a total** over a consistent population normally lies within `[0, 1]`. If an error ratio > 1 (100%), investigate duplicate counting, mismatched numerator/denominator sources or windows, vector matching errors, or broken telemetry. **Do not simply cap Gauge Max=100 to hide out-of-range numbers**.

Conversely, a metric like `growth rate` can exceed 100% or go negative because it is **not a share of a total**. State names and valid ranges explicitly instead of forcing a 0–100 axis on every metric with a `%` sign.

## 5. Choosing Precision: Decimals Are Not Measurement Quality

### 5.1. Same Raw Value at Different Rounding Levels

Suppose raw error ratio is `0.02483`, i.e., **2.483%**:

| Decimals | Possible displayed output | Raw value in frame |
|---:|---:|---:|
| 3 | 2.483% | 0.02483 |
| 2 | 2.48% | 0.02483 |
| 1 | 2.5% | 0.02483 |
| 0 | 2% | 0.02483 |

Choosing `Decimals=1` on an operations dashboard aids quick scanning. However, SLOs near tight targets require **enough precision for responders to tell values apart**.

**Decimals do not alter raw values**, backend numbers, or **alert rule logic**. They control only the level of detail **rendered** by the formatter.

### 5.2. Rounding Can Hide Small Errors as "0%"

Suppose raw ratio is `0.00004` → **0.004%**. With Percent (0.0–1.0) and only 1 decimal place, the panel can display **0.0%** even though actual errors are **non-zero**.

Be especially careful with:

- Very tight error budgets;
- Low error ratios at huge request volumes;
- Packet loss and retry ratios;
- Success rates around `99.99%`;
- Multi-nine availability SLOs.

For example, **99.95%** can round up to **100.0%** under coarse precision/formatting, yet that **does not prove** 100% availability. In reports, increase precision, include numerator/denominator, or show absolute counts when impact is significant.

### 5.3. Source Resolution and Significant Digits

If a sensor updates once per minute to 0.1 °C precision, displaying `31.000000 °C` adds zero real precision. Likewise, histogram percentiles have approximation error bounded by buckets/distribution; displaying 6 decimal places does not make the estimate more accurate.

Choose Decimals based on:

1. **True precision** of the source/calculation;
2. **Action threshold** (the smallest difference responders must spot);
3. **Natural variance** of the metric;
4. **Panel space** (compact Stats need legibility; investigative Tables can carry more digits);
5. **Reporting consistency** (same field across related dashboards should use matching decimals).

### 5.4. Samples Right on Threshold Boundaries

Suppose the alert threshold is **3%** (raw `0.03`):

| Raw ratio | True percent | At 1 decimal | Relative to raw 3% threshold |
|---:|---:|---:|---|
| 0.0294 | 2.94% | 2.9% | Below |
| 0.0298 | 2.98% | 3.0% | **Still below** |
| 0.0300 | 3.00% | 3.0% | **Equal to threshold** |
| 0.0304 | 3.04% | 3.0% | Above if condition is `>0.03` |

All three latter cases can display as `3.0%`, yet **`>` vs. `>=`** in rules/thresholds treats them differently. Therefore, **never determine alert outcomes from rounded display text**. When debugging, inspect raw values/rule expressions and increase Decimals if needed.

## 6. Time: Seconds, Milliseconds, Microseconds, Nanoseconds

Many OpenTelemetry/Prometheus metrics store durations in **seconds**, while readers think in **milliseconds**. Other systems store raw data in ms or ns. Always start by knowing the **source data's unit**.

### 6.1. Physical Unit Conversion Table

| Actual duration | Seconds | Milliseconds | Microseconds | Nanoseconds |
|---|---:|---:|---:|---:|
| 320 ms | 0.320 s | 320 ms | 320,000 µs | 320,000,000 ns |
| 1.5 s | 1.5 s | 1,500 ms | 1,500,000 µs | 1,500,000,000 ns |
| 0.4 ms | 0.0004 s | 0.4 ms | 400 µs | 400,000 ns |

**Grafana Unit must match the raw input.** If raw `0.320` is **seconds**, pick the time unit for seconds; the formatter can auto-scale to **320 ms** depending on unit/auto-scale behavior. If you want a numeric field that is genuinely **320 milliseconds**, multiply by 1,000 in the query or transformation first and then set Unit to milliseconds. Never slap "ms" onto raw seconds and read `0.320` as 320 ms.

### 6.2. Latency Thresholds Must Match the Raw Domain

A p95 latency SLO requires **at most 250 ms**:

- Query returns **seconds**: raw threshold is **0.250**.
- Query multiplies `×1000` and returns **milliseconds**: raw threshold is **250**.

If Thresholds are set to `250` while raw duration is `0.320 seconds`, the panel stays "safe" even though **320 ms > 250 ms**.

### 6.3. Duration Is Not a Timestamp

Keep two concepts separate:

- **Duration:** `0.32 s` or `320 ms` — elapsed time of a request/span.
- **Timestamp:** `2026-12-08T03:12:00Z` — point in time when an event occurred.

Applying a seconds Unit to an epoch timestamp does not make it a meaningful duration axis if field/time type and epoch scale differ. For time series, use a proper `Time` field, consistent timezone, and numeric duration fields.

## 7. Memory, Disk, and Network Data: Bytes, Bits, SI, and IEC

### 7.1. SI and IEC

| Convention | Symbol | Bytes | Example |
|---|---|---:|---|
| SI | **kB** | 1,000 bytes | 1 kB = 1,000 B |
| SI | **MB** | 1,000,000 bytes | 1 MB = 10^6 B |
| SI | **GB** | 1,000,000,000 bytes | 1 GB = 10^9 B |
| IEC | **KiB** | 1,024 bytes | 1 KiB = 2^10 B |
| IEC | **MiB** | 1,048,576 bytes | 1 MiB = 2^20 B |
| IEC | **GiB** | 1,073,741,824 bytes | 1 GiB = 2^30 B |

Raw `1073741824` bytes = **1 GiB**, or ≈ **1.0737 GB**. Both express **the exact same byte count** under two different divisors.

If the source emits `container_memory_working_set_bytes` (verify exact name and semantics), the raw field is **bytes**. Choose **Data (IEC) bytes** if operators expect MiB/GiB; choose SI when reporting storage/network in decimal conventions. **State the unit system clearly**—never title a panel "Memory: 1 GB" when the formatter renders GiB.

### 7.2. Bits Differ from Bytes

`1 byte = 8 bits`. If a NIC receives `125000 bytes/second`:

\[
125000\,\text{B/s}\times 8
=1000000\,\text{bit/s}
=1\,\text{Mb/s}.
\]

This requires **multiplying by 8** when creating a numeric field in bit/s. Do not assume selecting a `bits/second` unit on raw bytes/second automatically guarantees a semantic quantity conversion. Verify what the query/transformation vs. formatter converts, and check both raw and displayed values.

**Symbol distinction:** `B` normally stands for byte; `b` stands for bit. Never use "MBps" and "Mbps" interchangeably.

### 7.3. Data Rates Must Be Computed from Counters

Example network counter `node_network_receive_bytes_total`:

```promql
sum by (device) (
  rate(
    node_network_receive_bytes_total{
      device!~"lo|veth.*"
    }[5m]
  )
)
```

Assuming the metric and labels exist as expected, the result is **bytes/second** per selected interface. Set Unit to **bytes/s**, which can auto-scale to kB/s, MB/s, or KiB/s/MiB/s as chosen. For numeric output in bits/s:

```promql
8 *
sum by (device) (
  rate(
    node_network_receive_bytes_total{
      device!~"lo|veth.*"
    }[5m]
  )
)
```

Now select **bits/s**. The `device!~...` selector is illustrative; verify real labels and cardinality at the source. Summing across multiple interfaces can **double-count traffic** if virtual/veth/bridge interfaces see the same packet; never sum blindly just because all share unit B/s.

### 7.4. Current Capacity Differs from Rate of Capacity Change

`node_filesystem_avail_bytes` is a snapshot of remaining bytes; `rate(network_bytes_total[5m])` is bytes/s. Assigning Unit bytes/s to available filesystem bytes **does not turn it into a disk growth rate**, nor tell how fast a disk is filling up.

Predicting time-to-full requires defining a trend calculation, observation window, and forecasting assumptions—never inferring from one snapshot.

## 8. Count, Rate, and Ratio: Never Confuse Cumulative Totals with Speeds

### 8.1. Counters, Gauges, and Histograms Carry Different Semantics

| Data type | Example | Common raw unit | Query/operation needed |
|---|---|---|---|
| **Counter** | `http_requests_total` | Cumulative requests | `rate` → requests/s; `increase` → requests in window |
| **Gauge** | `queue_depth` | Items at timestamp | Last/Max/Mean per goal |
| **Histogram buckets** | `http_request_duration_seconds_bucket` | Cumulative observations ≤ bound | `rate` and `histogram_quantile` to estimate percentiles |
| **Fractional gauge** | `used_bytes / capacity_bytes` | 0–1 ratio | Percent (0.0–1.0) |

With raw `http_requests_total = 600000`, setting Unit to requests/s merely attaches a **rate suffix**, without turning a cumulative counter into a rate.

### 8.2. PromQL for Throughput

```promql
sum by (service) (
  rate(
    http_requests_total{environment="prod"}[5m]
  )
)
```

The query returns **requests/second** provided each request is counted once across the summed series. Grafana Unit can be `requests/s` or an equivalent generic rate unit per version; most importantly, **panel title and description state `requests/s`**, not "total requests".

### 8.3. PromQL for Request Count Over an Interval

```promql
sum by (service) (
  increase(
    http_requests_total{environment="prod"}[15m]
  )
)
```

This is the **estimated counter increase over 15 minutes** per Prometheus `increase` semantics; results can be fractional due to extrapolation. When reporting "15m total requests", explain the estimation behavior and data completeness; never naively sum raw counter points.

In Stat, when an Instant query already returns **a single snapshot of the 15m total**, do not apply `Sum` across an overlapping Range query and call it the period total.

### 8.4. CPU Cores Are Not Automatically Percentages

Suppose:

```promql
sum by (pod) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="production",
      container!="",
      container!="POD"
    }[5m]
  )
)
```

A CPU seconds/s counter typically yields **CPU cores in use**. Raw `0.8` ≈ **0.8 CPU core** used, not automatically **80% of quota**.

If the pod has a valid CPU quota/limit of **4 cores** and usage is **0.8 cores**:

\[
\text{CPU quota utilization}=\frac{0.8}{4}=0.2=20\%.
\]

Only if the quota is **1 core** does `0.8` correspond to **80%**. Without a quota, define the intended denominator (host cores, allocated capacity, requested cores, or another limit); never assume 1 core equals 100% CPU. Real environments also involve throttling, CPU time accounting, and dynamic quotas, so verify labels and sources before dividing.

### 8.5. Counts and "Counting Units"

`active_connections = 220` should read **220 connections**, not `220 requests/s`. `queue_depth = 42` should read **42 items**, not `42 ms`. Grafana may lack a built-in unit for every noun; using count/none with a clear title is far more accurate than forcing a similar-looking unit with the wrong meaning.

## 9. Latency p50/p95/p99: Matching Units Do Not Imply Matching Calculations

Suppose latency is instrumented via classic histogram `http_request_duration_seconds_bucket`.

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

When the metric name accurately specifies seconds and bucket aggregation is valid, output is **estimated p95 latency in seconds**; raw `0.320` should render as **320 ms** or `0.320 s`.

### 9.1. Why Not Take the Mean of Per-Pod p95?

If pod A has p95 = 100 ms and pod B has p95 = 600 ms, Mean = 350 ms **is not the service-wide p95**. Service-wide percentiles depend on the **combined distribution and request counts**, requiring aggregation of histograms/distributions.

### 9.2. Five-Minute p95 Differs from "Full 1-Hour p95"

A Time series shows multiple p95 points each evaluated over a **5-minute window**. Taking Reduce Max over that series means **peak 5-minute p95 during the viewed range**, not the p95 across all requests in 1 hour. Name titles and descriptions after the actual calculation.

### 9.3. Sharing One Axis for Latencies Makes Sense

p50, p95, and p99 are all durations, so they can share **the same time/seconds axis (formatted as ms)**. Putting `requests/s` throughput on the exact same Y-axis prevents visual height comparison; use **two panels** or clearly separate axes/units.

## 10. Standard Options and Field Overrides in Grafana

In the Panel editor, configuration usually includes **Standard options** for fields and **Overrides** to apply distinct rules per field or series.

### 10.1. Options to Understand

| Option | Effect | What it does NOT do |
|---|---|---|
| **Unit** | Tells the formatter how to interpret and display numeric values | Does not fix `rate`, `ratio`, or `p95` logic at source |
| **Decimals** | Display precision | Does not change raw queries or alert evaluation |
| **Display name** | Series/legend/column label | Does not rename metrics or labels in Prometheus |
| **Min / Max / Soft min/max** | Axis or gauge range/hints per panel | Does not alter raw samples or fix queries |
| **Thresholds** | Colored zones/states visually on the panel | Does not automatically create Grafana Alerting rules |
| **Color scheme** | How colors are assigned | Does not prove business severity |
| **Value mappings** | Replaces displayed text for values/states | Does not alter raw numbers or backend state |
| **No value** | Placeholder text when no value exists | Does not synthesize missing telemetry |

### 10.2. When a Table Has Multiple Units

An overview Table:

| `service` | `error_ratio` | `p95_seconds` | `throughput_rps` | `memory_bytes` |
|---|---:|---:|---:|---:|
| checkout | 0.037 | 0.320 | 120 | 1073741824 |
| catalog | 0.004 | 0.145 | 85 | 536870912 |

If **Standard Unit = Percent (0.0–1.0)** is applied to **all numeric fields**, Grafana turns latency `0.320` into **32%**, throughput `120` into a massive percentage, and memory into nonsense percentages.

Use **Field overrides**:

1. Match `error_ratio` → Percent (0.0–1.0), Decimals 1 or 2.
2. Match `p95_seconds` → seconds (appropriate duration formatter), sufficient Decimals.
3. Match `throughput_rps` → requests/s, appropriate for numeric rates.
4. Match `memory_bytes` → bytes (IEC) or (SI) per chosen convention.
5. Set concise Display names: "HTTP 5xx ratio", "p95 latency", "HTTP throughput", "Memory working set".
6. Re-verify the Table after transformations, because field names **can change** and break override matchers.

### 10.3. Scope Override Matchers Carefully

Matching by field name, regex, or field type depends on UI capabilities:

- **Exact field name** is safest when schema is stable.
- **Regex** applies one unit across many latency series, though overly broad regex can hit unrelated fields.
- **Field type number** is very broad: never assume every numeric column shares one unit.
- **Fields returned by query** can separate RefID A vs. B in multi-query panels; ensure matchers don't swallow renamed fields after Join/Transform.

A misconfigured override can make numbers **look plausible** while being semantically wrong. Test at least two fields with different units and switch dashboard `service` variables before saving.

### 10.4. Transformations Modify Values vs. Field Formatters

Suppose Query A returns:

```text
service=checkout
error_ratio=0.037
p95_seconds=0.320
```

- Percent (0.0–1.0) formatter: raw `error_ratio` stays `0.037`.
- **Add field from calculation** `error_percent = error_ratio * 100`: new field has raw `3.7`; now choose Percent (0–100).
- **Convert field type** turns string `"0.037"` into number `0.037`; if parsing fails it produces null/invalid, which Unit cannot fix.
- **Reduce Max** on a ratio series: changes the representative value to the **peak**, not mere formatting.

When debugging, trace **query → data frame → transformations → field config → visualization**. Looking solely at the final panel text hides where numbers were scaled or reduced.

## 11. Thresholds, Min/Max, and Interpreting Colors

### 11.1. Thresholds Evaluate Against the Field's Raw Domain

Suppose an SLO requires error ratio `<3%`:

| Raw field | Display unit | Value to enter in Thresholds for 3% |
|---|---|---:|
| ratio `0.037` | Percent (0.0–1.0) | **0.03** |
| percent `3.7` | Percent (0–100) | **3** |

Similarly, raw latency `0.320 seconds` with a 250 ms limit → raw threshold **0.250** if not multiplied by 1,000.

**Never copy formatted tooltip numbers** into thresholds if the underlying raw domain differs.

### 11.2. Min/Max Set Axis Bounds, Not Data Values

A utilization Gauge with raw `0.83` should generally have bounds **0 to 1** when the field is a fraction (with Percent 0–1 formatting). With raw **83** in percentage points, bounds are **0 to 100**.

An error-ratio Time series can use Min=0, Max=1 to show the full 0–100% range, or a tighter range to reveal subtle fluctuations around 3% **provided the scale is made obvious**. Cropped/zoomed axes exaggerate or shrink fluctuations; avoid misleading scales.

Never hard-set Max just to hide **values >100% caused by a broken query**; fix the measurement issue.

### 11.3. Linear or Logarithmic Axes?

- **Linear** is usually clearest for error ratios, latencies, and utilization over moderate ranges.
- **Logarithmic** helps across multiple orders of magnitude, though **zero and negative values** need special handling and operators must understand non-linear spacing.
- **Stacked** charts make sense only when series are **additive**; never stack error ratios with latencies or CPU percentages having different denominators.
- **Percent stacking** displays each series's share of the sum of currently displayed series at each timestamp; it is **not equivalent** to error requests / all requests.

### 11.4. Panel Colors Differ from Alerts

A Stat turning red when raw ratio > 0.03 is a **visual rule**. Grafana Alerting maintains separate queries, conditions/reductions, evaluation intervals, pending periods, No Data/Error handling, and notification policies. Changing panel colors **never modifies alert rules**; never point to a colored panel as proof responders were notified.

## 12. Choosing Representative Values for Stat/Gauge and Rounding Effects

A Time series has these error ratio points:

| Time | Raw ratio | Displayed Percent 0–1 |
|---|---:|---:|
| 10:00 | 0.010 | 1.0% |
| 10:05 | 0.070 | 7.0% |
| 10:10 | 0.030 | 3.0% |
| 10:15 | 0.020 | 2.0% |

- Stat with **Last = 0.020 → 2.0%**: final valid point in frame.
- Stat with **Max = 0.070 → 7.0%**: peak of points in the time range.
- **Mean = 0.0325 → 3.25%**: average of four ratios, not automatically the ratio of all requests if per-bucket request volumes differ.

**Decimals** affect precision only **after the reducer picks a value**. If a Stat is titled "Current error ratio" yet uses Calculation=Max, the formatted **7.0%** looks polished while the title is **semantically false**.

### 12.1. `Last not null` and Telemetry Outages

If the latest sample is null, **`Last not null`** holds onto an older number. Displaying `2.0%` does not prove the current error ratio is still 2.0%. Add:

- Checks on **last sample timestamp** and scrape/ingest freshness;
- Clear separation of No data, null, genuine 0, and NaN/Inf;
- Visible missing-data states rather than mapping missing data to "Healthy".

### 12.2. "No Data" Text Differs from Showing "0"

Suppose PromQL returns **no series** because a metric was not emitted, the data source errored, or an environment lacks workloads. Setting "No value = 0" changes only **panel text**, creates no raw data, and can mask telemetry outages.

On an SLO dashboard, **0% errors** must rest on evidence that the source **is observing requests** and recording 0 errors—never inferred from an empty query.

## 13. Prometheus: Building a Unit-Consistent Panel Set

Assume the application exposes `http_requests_total` and `http_request_duration_seconds_bucket` with appropriate `service, environment, status, le` labels. Queries below are examples; confirm real schemas and selectors in Explore.

### 13.1. HTTP 5xx Ratio (0–1) Over 5 Minutes

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

- **Raw unit:** 0–1 ratio when denominator is valid.
- **Field Unit:** Percent (0.0–1.0).
- **Decimals:** 1–2 depending on threshold and confidence.
- **Thresholds:** e.g., 3% requires raw **0.03**.
- **Title:** "HTTP 5xx ratio (5m)" rather than just "Errors".
- **Also inspect:** numerator/denominator and traffic to judge significance.

If a service lacks a 5xx series or has denominator 0, the query may not return a valid ratio; check No data/missing series.

### 13.2. Throughput (requests/s)

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

- **Raw unit:** HTTP requests/s.
- **Field Unit:** an appropriate rate unit; title/tooltip should state `requests/s`.
- **Decimals:** typically 0–2 depending on scale; low throughput <1 req/s needs more digits.
- **Never call** `120 requests/s` "120 requests in 5 minutes".

### 13.3. Total Requests Over 15 Minutes

```promql
sum by (service) (
  increase(http_requests_total{
    environment="prod"
  }[15m])
)
```

- **Raw unit:** estimated requests in the 15m window.
- **Field Unit:** count or none; clarify "requests" in title/description.
- **Decimals:** because `increase` can return decimals via extrapolation, standardize presentation; do not claim it is an exact integer count down to every single event.

### 13.4. p95 Latency in Seconds

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="prod"
      }[5m]
    )
  )
)
```

- **Raw unit:** seconds.
- **Field Unit:** seconds/time duration; formatter can render ms.
- **250 ms threshold:** raw **0.25**.
- **Title:** "HTTP p95 latency (5m)", never "Average latency".
- **Verify:** valid histogram buckets, labels, and population.

## 14. Loki and Tempo: Matching Numbers Do Not Mean Matching Units

### 14.1. Loki Log Events Differ from Counter Metrics

Reading timeout logs:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

This is a **logs query**, not request/s throughput. Counting timeout log lines in 15 minutes:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [15m]
  )
)
```

The output unit is **log lines in 15 minutes**. With:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

the unit is **log lines/s**. Do not attach Unit "HTTP requests/s" when a single request can emit multiple logs or logs are sampled/dropped.

**Proper formatting:** counts as log lines; rates as lines/s; keep labels/titles distinct from HTTP metrics.

### 14.2. Tempo Span Duration

An example TraceQL search for service traces when supported by datasource/plugin:

```traceql
{ resource.service.name = "checkout" }
```

A span duration in Trace view may display in ms or µs depending on UI and data. That is **one span's length**, not automatically **service-wide p95**.

If one trace shows 320 ms duration, never put `p95 = 320 ms` into a Stat by taking that number and setting Unit ms. Service-wide p95 requires **distribution/histogram metrics** with matching population, sampling, and valid windows.

### 14.3. Multi-Signal Investigation Flow

```mermaid
flowchart TD
    A[Stat: 5xx ratio 3.7%<br/>raw 0.037, unit Percent 0-1]
    B[Time series: 5xx ratio,<br/>traffic and p95 with right units]
    C[Explore Prometheus<br/>numerator / denominator]
    D[Explore Loki<br/>timeout logs in same service/time]
    E[Tempo Trace view<br/>real trace_id]
    A --> B --> C --> D
    D -->|Log has trace_id and permission allows| E
```

A dashboard/Explore link should preserve **service, environment, and absolute time range** when investigating historical incidents. Opening the right page switched to staging or "Last 1h" instead of the spike window causes responders to see different numbers and mistakenly think the error cleared.

## 15. Step-by-Step Guide in the Grafana Panel Editor

Menu names and layouts vary by Grafana and plugin version; use the corresponding controls shown in your instance.

### 15.1. Preparation

1. Open **Explore** with the right datasource and run the query to confirm **raw numbers, labels, field types, and time range**.
2. Note the unit defined by the **metric name/instrumentation** (seconds/bytes/requests/cores/fraction).
3. Choose the matching panel type: **Time series** for trends, **Stat** for a single summary, **Gauge** for scales, **Table** for multi-unit fields.
4. Perform **ratios, rates, or physical conversions** in queries or transformations before formatting; inspect the output field.

### 15.2. Configuring Unit and Decimals

5. In Panel editor, locate **Standard options → Unit** and choose the match for the raw domain: Percent 0–1, seconds, bytes (IEC/SI), rate, or count.
6. Set **Decimals** per action thresholds and source precision; test tiny values, values near thresholds, and large values.
7. Set **Display name** stating quantity and window clearly; never label raw cores as "CPU %".
8. With multiple fields, add **Overrides** per field/series so Percent is never applied to all numbers.

### 15.3. Thresholds, Scales, and Representative Values

9. For Stat/Gauge, inspect **Value options/Calculation**: Last, Last not null, Max, or Mean matching the question.
10. Set **Thresholds in the raw numeric domain**, e.g., 3% ratio is `0.03`; 250 ms in raw seconds is `0.25`.
11. Set **Min/Max** as needed, keeping in mind they adjust axes/scales rather than raw values.
12. Check **No value** and **value mappings** so No data and true 0 are never masked.

### 15.4. Save and Verify

13. Compare **raw Explore/Inspect data** against rendered panel values.
14. If transformations exist, inspect **Calculate → Reduce/Join/Organize** order and resulting field names.
15. Switch `environment`, `service`, and time range; confirm overrides still match and units stay valid.
16. Use **Query inspector** to review interpolated queries, data, and errors as supported by your version.
17. Save the dashboard, adding a description and an Explore link for incident verification.

**Reminder:** Field configuration helps **readers interpret numbers accurately**; queries and transformations define **which numbers are computed**.

## 16. Common Mistakes and Fixes

| Symptom | Common cause | Check / Fix |
|---|---|---|
| Ratio `0.037` shows `0.037%` | Chose Percent 0–100 instead of 0–1 | Inspect raw; pick Percent 0–1 |
| Ratio `3.7` shows `370%` | Multiplied by 100 and chose Percent 0–1 | Pick Percent 0–100 or drop `×100` |
| SLO 3% yet Stat stays green | Threshold set to `3` on 0–1 raw field | Set raw `0.03`; verify comparison |
| Latency `0.320` seconds read as `0.320 ms` | Raw unit interpreted as milliseconds | Confirm seconds instrumentation and seconds formatter |
| p95 320 ms yet threshold 250 doesn't trigger | Raw seconds = `0.32`, threshold = `250` | Use raw threshold `0.25`, or convert numeric field to ms |
| Memory 1 GiB shows ~1.074 GB | IEC vs. SI difference | Pick one system and label clearly; not lost data |
| Network 125000 B/s shows 125000 bits/s | Didn't multiply by 8 to convert quantity | Multiply query by 8, then format as bits/s |
| CPU usage 0.8 labeled "80% quota" | Missing quota/capacity denominator | Compute ratio from usage cores and explicit quota |
| Total requests look like requests/s | Rate suffix assigned to raw counter | Apply `rate` or `increase` properly |
| 0.004% errors display as 0.0% | Too few Decimals | Increase precision; compare raw and counts |
| 99.95% availability displays as 100.0% | Rounding masks shortfall | Increase precision; state SLO and error budget |
| Table p95 formatted as % | Standard Unit applied to all numbers | Add per-field Overrides |
| "Current" Stat shows peak value | Calculation=Max instead of Last | Inspect Value options; fix title or Calculation |
| Gauge looks safe even though raw >100% | Axis clipped to Max=1 or buggy query | Inspect raw ratio and clipping |
| No data shows green 0 | No value/mapping/Fill null hides missing telemetry | Separate missing/null/stale from zero |
| Loki logs labeled "requests/s" | LogQL `rate` is log lines/s | Fix unit/title; never call request count |
| Red panel color yet no alert | Thresholds are visual only | Check separate Grafana Alerting rule |
| Tooltip and panel show different decimals | Differing overrides, tooltip formatting, or transforms | Inspect field config and raw data |

### 16.1. Quick Diagnostic Flowchart

```mermaid
flowchart TD
    A[Odd number or unit in panel]
    B{Are raw query & source<br/>already correct?}
    C[Check instrumentation,<br/>rate/ratio, labels, denominator]
    D{Do transformations change<br/>numeric values/frames?}
    E[Check Calculate, Reduce,<br/>Join, Convert type]
    F{Does Unit match raw domain?}
    G[Choose Percent 0-1/0-100,<br/>seconds, bytes, cores...]
    H{Are Decimals/Thresholds/Min-Max<br/>appropriate?}
    I[Check rounding, SLO,<br/>gauge scale, mapping]
    J[Check No Data, sample age,<br/>time range, save description]
    A --> B
    B -->|No| C --> J
    B -->|Yes| D
    D -->|No| E --> J
    D -->|Yes| F
    F -->|No| G --> J
    F -->|Yes| H
    H -->|No| I --> J
    H -->|Yes| J
```

## 17. Units, Ratios, and Data Security Are Distinct Concerns

### 17.1. A Pretty Unit Does Not Make a Metric Trustworthy

A number with three decimal places and clean colors is still wrong if:

- A counter reset while the query took raw deltas;
- Histogram buckets are missing or lost labels;
- Error ratio numerator and denominator span different populations;
- Data is **sampled** or missing scrapes;
- A series is **stale** while Stat uses `Last not null`;
- Multi-source joins duplicated or dropped rows;
- Time range/step caused the curve to miss a brief spike.

**Verify data first**, then format. Visualization settings never substitute for measurement validation.

### 17.2. Formatting or Hiding Fields Is Not Access Control

If a query returns sensitive fields from Loki, Tempo, or a database, hiding columns via Field overrides or Organize fields **is not security**. Data may still remain in query responses, Inspect views, or exports depending on version. Control access at sources, tenants, data source permissions, and backend RBAC.

Never put PII, API keys, or tokens into Display names, labels, URLs, or tooltips.

### 17.3. Consistent Provisioning and Governance

When dashboards are managed via version control/provisioning, review:

1. **Queries**: did raw domain/unit change? Do counters/rates/histograms keep the same semantics?
2. **Transformations**: did anything multiply by 100, multiply by 1000, divide by capacity, or convert field types?
3. **`fieldConfig.defaults`**: do Unit, Decimals, Thresholds, Min/Max, and Value mappings match the raw domain?
4. **`fieldConfig.overrides`**: do regex/matchers still match fields after query/label edits?
5. **Visualization calculation**: does Stat `Last`/`Max`/`Mean` match the title?
6. **Separate alert rules**: if SLIs/thresholds changed, must server-side logic and rule thresholds be reviewed too?
7. **Permissions/links**: can viewers query authorized data and open Explore with proper scope?

Do not guess JSON unit keys or schemas from a different Grafana version. Export configs from the **target version** and test UI rendering before promoting to production.

## 18. Hands-On Exercise: Standardizing Units for the Checkout Dashboard

**Scenario:** The SRE team monitors `checkout` and `catalog` in `prod`. Prometheus has HTTP counters, latency histograms, and CPU/memory metrics; Loki has logs; Tempo has traces for a fraction of requests. The goal is a dashboard where viewers **immediately understand every number without being misled by rounding**.

### Part A — Calculate by Hand to Know Raw Domains

1. For `checkout` with **37 HTTP 5xx out of 1,000 requests**, compute ratio `0.037` and percent `3.7%`.
2. Note the two valid pairs: raw `0.037` + Percent (0.0–1.0), or raw `3.7` + Percent (0–100).
3. Compute `0.320 seconds = 320 ms` and 250 ms threshold = `0.250 seconds`.
4. Compute `1073741824 bytes = 1 GiB ≈ 1.074 GB`.
5. Compute `125000 B/s = 1000000 bit/s = 1 Mb/s`.
6. With CPU 0.8 cores and quota 4 cores, compute utilization `0.2 = 20%`.

### Part B — Build Panels

7. In Explore, verify real metric/label names; never invent units from guesswork.
8. Create a **Time series 5xx ratio (5m)** panel using PromQL 5xx/all; choose Percent (0–1) and Decimals 2.
9. Create a **HTTP throughput (requests/s)** Stat using `rate`, never a raw counter with a rate suffix.
10. Create a **p95 latency** Stat or Time series from histogram, choosing seconds matching raw domain; verify `0.320 s` corresponds to `320 ms`.
11. Create a **Memory working set** panel in raw bytes, choosing IEC; clearly label GiB/MiB.
12. Create a **Network receive throughput** panel in bytes/s, plus a bits/s variant multiplying the query by 8; compare outputs.
13. Create a **CPU cores** panel and, if real quota data exists, a utilization ratio panel with an explicit formula.

### Part C — Field Overrides, Rounding, and Thresholds

14. Create a Table with fields `service, error_ratio, p95_seconds, throughput_rps, memory_bytes`.
15. Configure exact Overrides per numeric field; do not let Percent apply to p95, throughput, or memory.
16. Set the 3% error ratio threshold using raw **`0.03`**, and 250 ms p95 using raw **`0.25` seconds** if the query did not rescale units.
17. Test raw error ratios `0.0298` and `0.0304`; observe both can display as `3.0%` at Decimals=1 while sitting **on opposite sides of the raw threshold**.
18. Test raw ratio `0.00004`; observe `0.0%` at low precision and increase Decimals enough to reveal `0.004%`.
19. Test No data, null, and a stale sample; verify Stat does not silently show 0% "Healthy".

### Part D — Investigation and Verification

20. Open Prometheus Explore to check raw query, denominator, and timestamps; use Query inspector as needed.
21. Switch to Loki logs for `checkout` in the same service/environment/time range and state clearly `log lines/s` differs from `requests/s`.
22. If logs have a real `trace_id`, open Tempo; distinguish span duration from service-wide p95.
23. Try switching Stat from Last to Max and update the title accurately; never adjust only colors/Decimals.
24. Save the dashboard, documenting each panel's metric, query window, raw unit, display unit, and precision limits.
25. Export/provision in a test environment and re-check overrides/thresholds after import; update independent alert rules only when SLI logic requires it.

### Passing Criteria

| Criterion | Evidence |
|---|---|
| Accurate percent | Raw `0.037` shows `3.7%`; raw `3.7` also matches with Percent 0–100 |
| SLO threshold | Raw ratio threshold `0.03`, not `3` |
| Duration | `0.320 s` equals `320 ms`; threshold `0.25 s` |
| SI/IEC | `1073741824 B = 1 GiB ≈ 1.074 GB` |
| Bytes/bits | `125000 B/s × 8 = 1 Mb/s` |
| CPU quota | `0.8 / 4 cores = 20%`, not `80%` |
| Counter/rate | Throughput uses `rate`; window counts use `increase` properly |
| Precision | Never claims 0% solely from tiny raw values rounded down |
| Overrides | Each Table field has its proper unit |
| No data | Null/stale/No Data distinguished from real 0 |
| Investigation | Explore/Loki/Tempo share context without confusing log counts/latencies |
| Governance | Descriptions and provisioning verified |

## 19. Self-Check Questions

1. Raw `0.037` is an error ratio. Why is Percent (0–100) the wrong choice?
2. If a query already multiplied by 100 and returns `3.7`, should you choose Percent (0–1) or Percent (0–100)?
3. When `0.004%` renders as `0.0%`, is the underlying source data actually zero?
4. What raw value corresponds to a 3% threshold if the field is a 0–1 ratio?
5. `0.320` latency is instrumented in seconds; why can you not simply set Unit to milliseconds to read it as 320 ms?
6. How does `1073741824` bytes differ between SI and IEC?
7. How many bits/s is `125000 B/s`?
8. A process uses `0.8` CPU cores out of a 4-core quota: what is its utilization?
9. `http_requests_total` is a counter. Does merely changing Unit to requests/s calculate throughput?
10. Why does taking the Mean of two pods' p95 values not automatically produce service p95?
11. Why does the Mean of 5% and 0.556% not equal the combined 1% ratio in the example?
12. Why are panel Thresholds not equivalent to Grafana Alerting rules?
13. A Table contains p95 seconds and error ratio. Why must you use Overrides?
14. A Stat shows Max=7.0% while titled "Current error ratio"; what must be fixed?
15. Why should No data never be mapped to "0% healthy"?
16. With LogQL `rate`, is the output unit necessarily HTTP requests/s?
17. A trace has duration 320 ms; is that enough evidence to record p95 = 320 ms?
18. How do you compare raw values, transformations, and formatters when two panels show different numbers?
19. Why does capping Gauge Max=1 fail to fix a query returning ratio >1?
20. When renaming a field in a query or transformation, which parts of the panel must you re-check?

**Hints:** (1) because `0.037` is a 0–1 fraction; (2) Percent 0–100; (3) no, check raw; (4) `0.03`; (5) raw unit is seconds, formatter must not misread raw; (6) 1 GiB ≈ 1.074 GB; (7) 1,000,000 bits/s; (8) 20%; (9) no, `rate` is required; (10) need combined distribution/histogram; (11) bucket denominators differ; (12) visual coloring only; (13) fields have different units; (14) switch Calculation to Last or rename title to Peak; (15) missing telemetry differs from 0; (16) no, it is log lines/s; (17) no; (18) Explore/Inspect/Query inspector; (19) axis does not alter raw; (20) Overrides and related links/labels.

## 20. Takeaways

**Setting units, scales, and rounding aligned with the data** is essential to metric interpretation. First determine the **raw domain and query math**, then select the right **Unit** (Percent 0–1 vs. 0–100, seconds/ms, bytes/bits, SI/IEC, count/rate, cores/quota), meaningful **Decimals**, and **Field overrides** for mixed-unit fields. **Thresholds, Min/Max, and colors** evaluate against the raw domain and shape interpretation—they do not fix metrics or create alert rules. Never let rounding hide small errors, let No data masquerade as 0, or turn CPU cores into quota-less percentages. During incident analysis, trace from **Explore query → data frame → transformations → formatting → panel**, keeping time, source, population, and Loki/Tempo links clear when gathering evidence. A reliable dashboard does more than display neat numbers: **every number carries a unit, formula, and precision an operator can verify**.
