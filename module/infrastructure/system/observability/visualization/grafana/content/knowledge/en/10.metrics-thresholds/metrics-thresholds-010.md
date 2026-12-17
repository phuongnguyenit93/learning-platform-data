# Checking 0–1 Ratios vs. 0–100 Percentages to Prevent Unit Errors

## 1. The Problem: The Same Data Can Render as 0.05%, 5%, or 500%

In the **Metrics and Thresholds** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to design dashboards and query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. One of the most dangerous monitoring mistakes is **confusing a ratio on a 0–1 scale with a percentage on a 0–100 scale**: the chart line still looks plausible, yet alert thresholds, panel colors, or conclusions about service health can be off by **100×**.

For example, suppose a system has **50 HTTP 5xx requests out of 1,000 requests**. The true error rate is:

~~~text
error_ratio = 50 / 1000 = 0.05                (ratio, 0–1 scale)
error_percent = 0.05 × 100 = 5                (numeric value on 0–100 scale)
How to write for viewers: 5%
~~~

For that exact same error ratio, different configurations cause Grafana to display wildly different numbers:

| Value returned by query | Unit in Grafana | Displayed value | Assessment |
| ---: | --- | --- | --- |
| `0.05` | **Percent (0.0–1.0)** | **5%** | Correct |
| `5` | **Percent (0–100)** | **5%** | Correct |
| `0.05` | **Percent (0–100)** | **0.05%** | Off by 100× in display |
| `5` | **Percent (0.0–1.0)** | **500%** | Off by 100× in display |

A panel displaying **0.05%** can make a team overlook an outage with a real **5%** error rate. A red threshold at `80` may never trigger if the query only returns `0.8`. Changing colors or decimals **cannot fix** a unit error.

**Lesson objectives:** after this lesson, you will be able to:

1. Identify semantics, numerator/denominator, and **scale** for every metric.
2. Convert accurately between `0–1` ratios and `0–100` percentages, including `0`, `1`, and missing-data edge cases.
3. Pick the right unit in Time series, Stat, Gauge, and Table; distinguish raw data from display formatting.
4. Configure visual thresholds and alert thresholds against the **actual numeric value being compared**.
5. Verify PromQL, LogQL, and SQL calculations without multiplying by 100 twice, rounding too early, or masking zero denominators.
6. Catch bugs in dashboard variables, transformations, field overrides, and provisioning.

> **Core principle:** before setting a unit or threshold, write one explicit sentence: "Does this query return numbers from **0 to 1** or **0 to 100**, and under what conditions?". Configure the panel only after answering that.

## 2. Distinguishing Ratio, Percentage, Percentage Point, and Rate

### 2.1. Two Scales for the Same Ratio

A ratio (fraction) divides quantities sharing the same unit:

\[
r = \frac{\text{count of events meeting condition}}{\text{total count of evaluated events}}
\]

If the numerator is a **subset** of the denominator, the denominator is positive, nothing is double-counted, and scopes match, then `0 ≤ r ≤ 1`. Arithmetic percentage:

\[
p = 100 \times r
\]

With `r = 0.05`, the equivalent percentage is `p = 5`, written in prose as **5%**. Do not confuse:

- **5%** is ratio `0.05`.
- **0.05%** is ratio `0.0005`.
- **0.5** on 0–1 is **50%**, not 0.5%.
- **1** on 0–1 is **100%**.
- **100** on 0–100 is **100%**.

~~~text
Ratio (0–1)            Percent (0–100)         Interpretation
0.0000                 0.00                    0%
0.0010                 0.10                    0.1%
0.0050                 0.50                    0.5%
0.0100                 1.00                    1%
0.0500                 5.00                    5%
0.2500                25.00                    25%
0.8000                80.00                    80%
0.9950                99.50                    99.5%
1.0000               100.00                    100%
~~~

In localized prose, decimal commas may appear in some languages. **In code/PromQL/SQL and numeric thresholds, always use decimal dots** like `0.05`, `5`, and `99.9` per tool syntax.

### 2.2. Percentage Point Is Not Relative Change

If the error rate rises from **2% to 5%**:

- It rose by **3 percentage points**.
- It rose relatively by **150%** over the prior baseline: `(5 - 2) / 2 × 100 = 150%`.

Never say "increased by 3%" when you mean 3 percentage points. In Grafana, subtracting two series normalized to **0–100 percent** yields **percentage points**. Subtracting two 0–1 ratios yields a difference of `0.03`, which is **3 percentage points**, not 0.03%.

### 2.3. Not Every Number with "%" Is Clamped Inside 0–100

An **error share of total requests**, **success ratio**, or **share of a fixed quota** is normally expected within [0, 100%] when numerator/denominator semantics hold. However:

- **Growth rate** `(current - previous)/previous` can be negative or exceed 100%.
- **Process CPU** measured in CPU-seconds/second can exceed 1 on multi-core hosts; never automatically call 1.5 "150% of the whole machine" without normalizing.
- **Usage vs. quota percentage** can exceed 100% if overcommit is allowed or the denominator differs from reality.
- **Error budget burn rate** is a ratio relative to the error budget, often exceeding 1 or 100 depending on scale; **never assume it is a percentage**.

Only clamp values to [0,1] if business definition and source quality truly permit it. Automatic clamping can mask calculation bugs, missing labels, or double counting.

## 3. How Do Grafana's Two Percent Units Differ?

### 3.1. Pick the Unit Matching Query Output

In Grafana, under **Standard options → Unit** for a panel/field, two unambiguous options normally exist:

- **Percent (0.0–1.0)**: takes a fractional number such as `0.875` and formats it as **87.5%**.
- **Percent (0–100)**: takes a number already multiplied by 100 such as `87.5` and formats it as **87.5%**.

Both render with the **%** sign; sharing the suffix does not mean they accept the same numeric scale.

| Situation | Raw value from source | Matching unit | Displayed value |
| --- | ---: | --- | --- |
| Checkout fails 5 out of 100 requests | `0.05` | Percent (0.0–1.0) | 5% |
| PromQL already multiplied by `100 *` | `5` | Percent (0–100) | 5% |
| Success SLI 99.9% | `0.999` | Percent (0.0–1.0) | 99.9% |
| SQL returns `ROUND(100.0 * ratio, 2)` | `99.9` | Percent (0–100) | 99.9% |
| Sanity-check value `0.8` | `0.8` | Percent (0.0–1.0) | 80% |
| Sanity-check value `80` | `80` | Percent (0–100) | 80% |

**Important:** changing Unit **changes display formatting**, not the underlying raw series at the data source. In most cases, query math, transformations, and alerts must be verified independently on raw numbers. To know the exact value at each layer, inspect Query Inspector/Data frame rather than relying solely on formatted Stat/Gauge text.

### 3.2. Three Layers That Must Stay Separate

~~~mermaid
flowchart LR
    A[Data source: numerator / denominator] --> B[Query: 0–1 ratio or 0–100 percent]
    B --> C[Transformations / expressions]
    C --> D[Field: Unit and Decimals]
    C --> E[Threshold colors on compared value]
    D --> F[Time series / Stat / Gauge / Table]
    E --> F
    B --> G[Separate alert query and condition]
~~~

A safe checklist explicitly records:

1. **Backend/Query:** returns `0.05` or `5`?
2. **Transforms/Expressions:** is there a `* 100` or extra division?
3. **Unit:** Percent (0.0–1.0) or Percent (0–100)?
4. **Threshold:** stored color step is `0.05` or `5`? Absolute or Percentage mode?
5. **Alerting:** does the alert condition use raw `0.05` or already converted `5`?
6. **Visualization:** do axes, min/max, decimals, and colors help readers interpret accurately?

A setup with `Query=0.05`, `Unit=Percent (0.0–1.0)`, yet `Threshold=5` is still **wrong** if the threshold compares absolutely against raw values.

### 3.3. Decimals Is Not Unit Conversion

`Decimals` controls digits shown after the decimal point. For example, ratio `0.0007` is **0.07%**:

- Unit **Percent (0.0–1.0)**, Decimals = 2 → **0.07%**.
- Same data, Decimals = 0 → may render as **0%** due to rounding.

Concluding "zero errors" from a rounded **0%** is unreliable. For tight SLOs like 99.9%/99.95%, show enough digits to distinguish compliance from breaches. Display precision does not add measurement accuracy, and thresholds must never be inferred backward from rounded labels.

## 4. Matrix for Catching 100× Scaling Bugs

Always test with a non-0, non-1 sanity-check value, such as **0.8 (80%)**.

| Query/Expression returns | Panel Unit | Absolute threshold for `>5%` error warning | Right or wrong? |
| ---: | --- | ---: | --- |
| `0.08` (8%) | Percent (0.0–1.0) | `0.05` | **Right**: shows 8%, turns red above 0.05 |
| `8` (8%) | Percent (0–100) | `5` | **Right**: shows 8%, turns red above 5 |
| `0.08` | Percent (0–100) | `5` | **Wrong**: shows 0.08%, threshold 5 misses 5% |
| `8` | Percent (0.0–1.0) | `0.05` | **Wrong**: shows 800%; triggers red prematurely and nonsensically |
| `0.08` | Percent (0.0–1.0) | `5` | **Partially wrong and dangerous**: number looks right (8%), threshold is wrong |
| `8` | Percent (0–100) | `0.05` | **Partially wrong**: number looks right (8%), red triggers from 0.05% |

Lesson from the bottom two rows: **a correct display unit is not enough**. Verify thresholds independently.

### 4.1. Benchmark Values to Test

For the same query/panel, test reproducible values or build a paper verification table:

| Raw ratio | Raw percent after ×100 | Correct display | Purpose |
| ---: | ---: | --- | --- |
| 0 | 0 | 0% | Zero-error mark (when denominator > 0) |
| 0.001 | 0.1 | 0.1% | Catches insufficient decimals |
| 0.01 | 1 | 1% | Catches factor-of-100 bugs |
| 0.05 | 5 | 5% | Checks 5% threshold |
| 0.8 | 80 | 80% | Visually checks both units |
| 0.999 | 99.9 | 99.9% | Checks SLO/availability |
| 1 | 100 | 100% | Upper ratio bound |

Use **real source values** in testing whenever possible. A paper table verifies arithmetic only; it does not prove the plugin/data source returns the expected schema.

## 5. Thresholds: Metric Percentage vs. Percentage Threshold Mode

Grafana lets you create **threshold steps** to change colors or draw threshold lines/regions in panels. Two concepts are often confused:

1. **Metric with % unit**: the value itself is a ratio or percent, e.g., 8% error rate.
2. **Thresholds mode = Percentage**: threshold values are interpreted **relative to the displayed field's min–max range**, not automatically "8% error rate".

### 5.1. Use Absolute to Test Scales Cleanly

When turning red on error rate **above 5%**, the clearest setup is **Thresholds mode = Absolute** with numbers matching the query:

| Raw value used | Absolute threshold for 5% | Recommended Axis/Gauge bounds when metric is valid in 0–100% |
| --- | ---: | --- |
| Ratio `0–1` | `0.05` | Min = 0, Max = 1 |
| Percent `0–100` | `5` | Min = 0, Max = 100 |

Illustrative color config for **error rate (higher is worse)**:

~~~text
Raw query:           0.08
Unit:                Percent (0.0–1.0)
Thresholds mode:     Absolute
Base:                Green
Threshold step:      0.05 -> Red
Displayed value:     8%
Expected color:      Red
~~~

Grafana evaluates threshold steps by value ranges and applies boundary rules; during verification, **test a value equal to the threshold** in preview to confirm your version's boundary behavior. When "strictly above 5%" (`>`) matters mathematically, use an explicit alert condition `>` rather than relying on panel color at exact 5%.

### 5.2. Percentage Mode Does Not Replace Multiplying by 100

Suppose a gauge has axis `Min = 0`, `Max = 1`. A step at **80% of axis range** corresponds to raw `0.8`. Yet if the range becomes `Min = 0.4`, `Max = 0.9`, 80% of the range is:

~~~text
cutoff = min + 0.8 × (max − min)
       = 0.4 + 0.8 × (0.9 − 0.4)
       = 0.8
~~~

The value 0.8 in that example still happens to equal 80%, **purely by coincidence**. With `Min = 0.2` and `Max = 0.9`, 80% of that range is `0.76`, not ratio `0.8`. Therefore, use **Absolute** for SLOs, KPIs, or error ratios defined in real units, avoiding letting display bounds alter operational meaning.

### 5.3. Color Meaning Depends on "Higher Is Bad" vs. "Lower Is Bad"

- **Error rate, saturation, queue usage:** **high** values are concerning. E.g., green base, red when ratio reaches/exceeds `0.05`.
- **Success rate, availability:** **low** values are concerning. For a 99.9% SLO, use red base below `0.999` and green at/above `0.999`, while testing the boundary condition.
- **Latency p95:** is a **duration**, not a percentage, unless you computed the share of requests meeting a latency target. Never switch latency unit to percent just to apply color thresholds.

When multiple series exist, thresholds and colors per field can be changed by **field overrides**. A field with the right unit yet wrong overridden threshold still produces misleading visual alerts.

### 5.4. Min/Max for Gauge Differ from Measured Min/Max

Min/Max in Gauge govern **scale and arc fill proportion**, not input values. For an error ratio of `0.05`:

- Unit Percent (0.0–1.0), Min = 0, Max = 1 → gauge fills **5% of length**.
- Unit Percent (0–100), query returns 5, Min = 0, Max = 100 → also fills **5%**.
- Raw 0.05 with Min = 0, Max = 100 → gauge fills only 0.05% of length, **wrong scale**.

If data is not naturally bounded to [0,1] by definition, never force Max = 1 just to make the panel look nicer.

## 6. Prometheus: Verifying Right-Scaled Error Ratios in PromQL

### 6.1. HTTP 5xx Rate Example

Assume counter `http_requests_total` has labels `service` and `code`; each request belongs to exactly one HTTP code.

Numerator: checkout 5xx request rate:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  code=~"5.."
}[5m]))
~~~

Denominator: all checkout request rate:

~~~promql
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
~~~

**Query returning ratio (0–1)**:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
~~~

In a simulated scenario of `5 errors/s` and `100 requests/s`, the result is `0.05`. Select **Unit = Percent (0.0–1.0)**. Set a 5% error threshold via **Absolute = 0.05**.

**Query returning percent (0–100)**, differing only by multiplication:

~~~promql
100 *
(
  sum(rate(http_requests_total{
    service="checkout",
    code=~"5.."
  }[5m]))
  /
  sum(rate(http_requests_total{
    service="checkout"
  }[5m]))
)
~~~

With the same signal, the output is `5`. Select **Unit = Percent (0–100)**, 5% threshold via **Absolute = 5**.

**Pick only one place to convert units.** The first pattern stays clean when downstream consumers expect raw ratios. The second helps when an API or table standardizes on 0–100 percents. Never both multiply by `100` in PromQL and use Unit Percent (0.0–1.0) unless you truly mean another quantity.

### 6.2. Preconditions Before Calling an Output a "Ratio"

- Numerator and denominator must use the **same window**: same `[5m]`, time range, service, and environment.
- Numerator must be a **subset** of denominator. If one filters status and the other filters a different cluster, the ratio can exceed 1.
- `sum` must group by matching labels. When splitting by `service`, use `sum by (service)` on **both sides** so division aligns series per service.
- `rate()` needs sufficient samples; a newly started target or missed scrapes can yield incomplete results.
- If only 2xx series exist with zero 5xx series emitted yet, the numerator query may be **empty**, making the division return no series rather than 0. Never infer "No data = 0% errors" without verifying how the exporter emits series.
- Counter resets, duplicate series, or dropped samples can make queries misrepresent reality.

**Example per-service with matching labels:**

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

The sample query applies only when the metric carries `service` and `code`, with no data outside the intended scope. Across multiple tenants/clusters, add consistent selectors on both sides.

### 6.3. Zero Denominator and No Data

When there is zero traffic, **5xx / total requests is undefined**. Some divisions yield `NaN` or `+Inf` in corresponding data conditions; in PromQL, series can also disappear due to missing data or vector matching.

Do not use `clamp_min(denominator, 1e-9)` without explanation: it avoids division by zero yet can make output look like 0% even when zero requests existed to evaluate quality.

Good practice:

1. Plot **absolute request rate** next to **error ratio**.
2. Treat **No traffic**, **No data**, and **0% errors** as three distinct states.
3. Consider `denominator > 0` conditions/traffic filters or explicit handling aligned between dashboards and alert rules.
4. In alerting, explicitly configure **No Data/Error** handling per operational goals rather than treating them as OK.

### 6.4. Checking Against a Known Sample

Suppose Prometheus returns in the same window:

~~~text
rate(5xx requests)  =  4 req/s
rate(all requests)  = 80 req/s
ratio               =  4 / 80 = 0.05
percent             = 100 × 0.05 = 5
~~~

Use Explore to inspect numerator, denominator, ratio, and percent in turn with identical time range and step; then verify the panel:

| Query | Expected Data Inspector | Unit | Panel must display |
| --- | ---: | --- | --- |
| `numerator / denominator` | `0.05` | Percent (0.0–1.0) | 5% |
| `100 * numerator / denominator` | `5` | Percent (0–100) | 5% |

If the panel shows 500% while Inspector returns 5, **fix the unit**; if Inspector already returns 500, **fix the query/expressions first**.

## 7. Success, Availability, and CPU: Ratios Need Clear Definitions

### 7.1. Request-Based Availability

A **non-5xx success ratio** SLI can be defined as:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  code!~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
~~~

This is the **ratio of non-5xx requests**, not necessarily 2xx; 4xx remains in the numerator unless excluded by policy. If the SLO requires strictly 2xx or 2xx–3xx as success, adjust selectors per policy rather than calling it generic "success" without definition.

A system with success ratio `0.9992` must display **99.92%** with Unit Percent (0.0–1.0). A 99.9% SLO threshold must be **0.999**, not **99.9**, when the query has not multiplied by 100.

### 7.2. `up` and Uptime Are Not End-User Availability

~~~promql
avg_over_time(up{job="checkout"}[1h])
~~~

With complete scrape data, this estimates the **ratio of successful scrape samples** in the window. For instance, `0.98` means 98% of `up` samples in the window equaled 1, which does not prove **98% of user requests succeeded**. Prometheus `up` lacks full SLA/SLO context; consider scrape interval, missing samples, target behavior, and measurement goals.

If displaying this ratio in a panel, Unit Percent (0.0–1.0) matches the **scale**, yet the title must still say "scrape success ratio", never "end-user availability".

### 7.3. CPU Ratios Must Normalize to Source Meaning

From node exporter's `node_cpu_seconds_total`, you can estimate busy CPU ratio per instance:

~~~promql
1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
~~~

Assuming all CPU cores are properly observed without data issues, values fall around [0,1], fitting Unit Percent (0.0–1.0). If multiplying the whole expression by 100, use Percent (0–100).

Conversely:

~~~promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
~~~

measures CPU-seconds per second and can **exceed 1** when a process uses multiple cores. Never attach Percent (0.0–1.0) and report "250% of machine CPU" without specifying the denominator (one core, quota, or whole node). Every ratio must clarify "what divided by what".

## 8. Loki: "Log Error Ratio" Is Not Automatically "Request Error Ratio"

In Grafana, Loki/LogQL can return **log-derived metrics** for Time series, Stat, or Gauge. Assume a log stream has label `service_name="checkout"` and JSON field `level`. Over a 5-minute window:

**Error-level log count:**

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
    | json
    | level="error"
    [5m]
  )
)
~~~

**Total logs in the stream:**

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

**Error log / total log ratio:**

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}
    | json
    | level="error"
    [5m]
  )
)
/
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

If 5 minutes contain 12 `error` lines out of 200 total log lines, the query returns `0.06`. Select Unit **Percent (0.0–1.0)** to view **6% of log lines**. To use Unit Percent (0–100), wrap the whole result in `100 * (...)` and set threshold 6 for 6%.

**Four limitations to document explicitly:**

1. **Log line ≠ request.** One request can produce many lines, zero lines, or get log-sampled. Never title a panel "HTTP 5xx rate" if the query only counts error logs.
2. **JSON parsing:** `| json` must extract `level`. If logs use `severity` or plain text, adapt the query to the real schema.
3. **Denominator:** must cover the exact same service, tenant, cluster, time range, and pipeline; mismatched filters on both sides break the ratio.
4. **Retention and late logs:** dropped logs, ingest lag, skewed timestamps, or retention expiry distort the ratio.

**Distinguish telemetry faults from app incidents:** if log volume drops sharply because the pipeline stopped ingesting, the log error ratio may look artificially low. Pair the panel with total log volume and pipeline health. When measuring request success/failure ratios, prefer request metrics with clear denominators; use logs/traces to explain root cause.

## 9. SQL and Compatible Sources: Avoid Integer Division and NULL Issues

SQL data sources can return ratios or percents depending on query arithmetic. Suppose PostgreSQL has a table:

~~~sql
CREATE TABLE request_events (
  occurred_at TIMESTAMPTZ NOT NULL,
  service TEXT NOT NULL,
  status_code INTEGER NOT NULL
);
~~~

### 9.1. Query Returning 0–1 Ratio for Time Series

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  (
    COUNT(*) FILTER (WHERE status_code >= 500)
  )::double precision / NULLIF(COUNT(*), 0) AS error_ratio
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1 ASC;
~~~

Suppose a 1-minute bucket has `5` failed requests out of `100`; `error_ratio` is `0.05`. In Grafana, choose Unit Percent (0.0–1.0), Thresholds mode Absolute, 5% cutoff = `0.05`.

- `::double precision` avoids **integer division**, where some SQL engines evaluate `5 / 100` to `0`.
- `NULLIF(COUNT(*), 0)` prevents division by zero and can return `NULL` in query variants producing empty buckets. In event-grouped queries above, buckets **with zero events** normally produce no row at all; that is **missing data**, not automatically 0%.
- `$__timeGroupAlias` and `$__timeFilter` are Grafana PostgreSQL macros; inspect **Generated SQL** or Query Inspector to verify expanded SQL.
- If the table records multiple events per request, `COUNT(*)` counts events rather than unique requests. Use request IDs and `COUNT(DISTINCT ...)` when appropriate.

### 9.2. Query Returning 0–100 Percent

~~~sql
SELECT
  $__timeGroupAlias(occurred_at, '1m'),
  100.0 * (
    COUNT(*) FILTER (WHERE status_code >= 500)
  )::double precision / NULLIF(COUNT(*), 0) AS error_percent
FROM request_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout'
GROUP BY 1
ORDER BY 1 ASC;
~~~

The output is `5`. Use **Percent (0–100)** and Absolute threshold `5`.

Do not add a `Multiply by 100` transformation after this query or set Unit Percent (0.0–1.0). Never round a ratio in SQL down to two decimals **before** feeding small-threshold alerts: e.g., `0.0006` rounded to `0.00` erases a 0.06% signal.

### 9.3. Reading Metadata Properly from API/CSV

An API might return:

~~~json
{
  "service": "checkout",
  "error_rate": 0.031,
  "error_percent": 3.1,
  "sample_count": 1000,
  "window_seconds": 300
}
~~~

Field names are hints only, not guarantees of units. Check **API schema/documentation**, test known benchmarks, and verify numerator/denominator. Both `error_rate` and `error_percent` above render as **3.1%** on a panel, yet need different units. If a plugin auto-formats or a parser turns numbers into strings with `%`, normalize **field types** before applying thresholds and transformations.

## 10. Configuring Grafana Time Series, Stat, and Gauge on the Right Scale

### 10.1. Step-by-Step Workflow

1. Open the dashboard and **Edit panel**. Pick the right data source UID, query, and time range with sufficient samples.
2. In **Explore** or **Query Inspector**, check the raw numeric value. Read a representative point: e.g., `0.075` vs. `7.5`. Check labels, timestamps, and denominators too.
3. Check whether **Expressions** or **Transformations** like Add field from calculation, Reduce, or Math multiply/divide by `100`.
4. Open **Standard options → Unit** on the field: pick Percent (0.0–1.0) for `0.075`, or Percent (0–100) for `7.5`.
5. Set **Decimals** high enough to preserve tiny errors; e.g., `0.075` renders `7.5%`, `0.0007` renders `0.07%`.
6. For **Gauge**, set Min/Max to `0/1` or `0/100` **if** the metric is bounded by definition. Verify arc fill length.
7. Set **Thresholds mode = Absolute** and color steps matching raw values, e.g., 5% error is `0.05` or `5`.
8. For **Stat**, verify data reduction (Last, Last not null, Mean, Total...) so you do not misread a sum of ratios over time as a weighted average.
9. For **Time series**, check Y-axis, threshold lines/regions, legend, and tooltips; do not confuse formatted values with raw samples.
10. Save the panel, reload, and inspect unit, thresholds, and overrides in the saved dashboard. Test values above and below the threshold to confirm colors move in the right direction.

**Example configuration for raw error ratio `0.075`:**

~~~text
Data source: Prometheus
Query: 5xx rate / total request rate
Inspector numeric value: 0.075
Panel visualization: Stat or Gauge
Standard options > Unit: Percent (0.0–1.0)
Decimals: 1 or 2
Thresholds mode: Absolute
Base color: green
Red threshold: 0.05
Gauge min/max (if used): 0 / 1
Expected: 7.5%, red state
~~~

If changing the query to `100 * ratio`, simultaneously update Unit to Percent (0–100), threshold to `5`, and Gauge max to `100`. Never edit only the "%" text in the title.

### 10.2. Cases Under One Percent

For error ratio `0.0008`, the true value is `0.08%`. With Decimals = 0, viewers see `0%` even while errors occur. For 99.9% or 99.99% SLO systems, pick precision able to distinguish breaches:

| Raw error ratio | Displayed error | Success on same request set |
| ---: | --- | --- |
| `0.01` | 1% | 99% |
| `0.001` | 0.1% | 99.9% |
| `0.0005` | 0.05% | 99.95% |
| `0.0001` | 0.01% | 99.99% |

If deriving success from error, use `1 - error_ratio` only when both represent the **same total and classification rules**. A 5xx metric may miss network errors or timeouts before reaching the server; success SLOs may differ from `1 - HTTP 5xx ratio`.

### 10.3. Why Never Rely on Color to Verify a Ratio?

A field with raw `0.8` and threshold `0.05` renders red in many cases even when the unit is wrong and the panel says "0.8%" instead of "80%". Color can **match expectations purely by accident**. Always check **all three together**: raw value, displayed number, and raw threshold.

## 11. Variables, Transformations, and Field Overrides Can Silently Shift Scales

### 11.1. Transformations: Math Happens Before Formatting

Suppose Query A gives error count `5`, Query B gives total requests `100`, and transformation **Add field from calculation** computes `A / B = 0.05`. Adding another field `100 * (A/B)` puts **both ratio and percent** in the dataset.

A panel applying one global **Unit** to all fields gets at least one field wrong. How to handle:

- Name fields clearly: `error_ratio` and `error_percent`.
- Pass only needed fields to visualization, or use **field overrides** to assign the right Unit per field.
- Inspect **Query Inspector/Data frame** before and after transformations (per version support) to verify actual numeric fields.
- Avoid using a vague alias `error_rate` for two fields with different scales.

**Do not use a transformation to multiply by 100 just to print %**, when Unit Percent (0.0–1.0) handles display cleanly. Conversely, if a downstream product/API needs numeric 0–100 percents, a transformation helps—just document the new scale and thresholds.

### 11.2. Field Overrides and Multiple Series

Suppose a panel compares `checkout.error_ratio` raw `0.03` with `payments.error_percent` raw `3`. Both mean **3%** on different scales. With a shared Percent (0.0–1.0) unit, payment displays **300%**; with Percent (0–100), checkout displays **0.03%**.

Best practice is **normalizing to the same scale inside the query or transformation before plotting together**. If impossible, use overrides with specific field matchers and verify thresholds and axes; still, mixing two raw scales in one chart/aggregate/join remains error-prone—never use Unit alone to mask scale mismatches.

Same applies to multi-service panels where one service query multiplies by 100 and another does not: the chart may look green and plausible while values are incomparable.

### 11.3. Dashboard Variables Can Alter Numerator/Denominator

A panel query:

~~~promql
sum(rate(http_requests_total{
  service=~"${service:regex}",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service=~"${service:regex}"
}[5m]))
~~~

When variable `service` selects multiple values, this returns the **traffic-weighted combined ratio** of the selected services (total errors/total requests), **not the arithmetic mean** of per-service ratios. If each service needs its own series, use `sum by (service)` on both sides.

With `All`, verify that the interpolated expression selects the right services and applies **identically to numerator and denominator**. Never assume `All` means "unfiltered" if the variable enumerates only a subset of options.

To verify, open **Query Inspector**, read the interpolated query, label scopes, range/step, and returned series. A wrong ratio can stem from **mismatched sample sets**, not just multiplying by 100.

## 12. Panel Thresholds Are Not Grafana Alert Rules

A threshold turning a Gauge/Stat/Time series red helps viewers spot warnings when **opening a dashboard**. It **does not create a Grafana Alert Rule**, nor does it mean the system continuously evaluates and notifies.

When creating **Grafana Alerting** (if authorized), verify independently:

- **Alert query:** is the raw numeric a ratio or percent? Does it use the exact same metrics, selectors, time window, and grouping as the panel?
- **Expression/condition:** if alert query A returns ratio, "error rate > 5%" uses `A > 0.05`; if A returns percent after ×100, use `A > 5`.
- **Reduce/evaluation:** a multi-point/multi-series Time series query may need reduction and per-label evaluation; never confuse Last with Max/Mean.
- **Evaluation interval / pending period:** unrelated to panel decimals or colors. Conditions must hold for the policy duration.
- **No Data / Error state:** requires explicit handling; never turn No data into 0% to "make missing observability green".
- **Permissions/notification policies:** dashboard view rights and alert creation rights can differ.

**Illustrative** logic only, not a complete rule configuration:

~~~text
A = sum(rate(http_requests_total{service="checkout",code=~"5.."}[5m]))
    /
    sum(rate(http_requests_total{service="checkout"}[5m]))

Alert condition if query A returns ratio:     A > 0.05
Alert condition if query B returns 100 * A:   B > 5
Check when zero traffic exists:               Do not coerce to 0%
~~~

**Never rely on a panel's Unit to convert numbers inside alert expressions.** When deploying, verify real query/results in the alert rule test UI and check evaluation state; dashboard variables are not necessarily supported/reused in Grafana-managed alerting the same way as on dashboards, so use explicit selectors or alert-supported templating.

## 13. Provisioning/GitOps: Unit and Thresholds Must Follow the Same Convention

When dashboards are provisioned, visual settings are stored in **dashboard JSON**. The snippet below illustrates **fieldConfig**, not a complete importable dashboard:

~~~json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "decimals": 2,
      "min": 0,
      "max": 1,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          { "color": "green", "value": null },
          { "color": "red", "value": 0.05 }
        ]
      }
    },
    "overrides": []
  }
}
~~~

In common Grafana versions, unit ID `percentunit` maps to Percent (0.0–1.0), whereas `percent` maps to Percent (0–100). `fieldConfig` structure and properties can change/migrate across versions and panel types. **Verify against JSON exported from a saved panel in your running version**, rather than treating this snippet as an immutable schema.

To switch to a 0–100 percent query, follow these rules:

~~~text
Query:             100 * ratio
fieldConfig.unit:  "percent"
fieldConfig.min:   0
fieldConfig.max:   100
threshold red:     5  (if error mark is 5%)
~~~

**Checklist when reviewing dashboard JSON pull requests:**

1. Diff the query: was `* 100` added or removed?
2. If switched between ratio and percent, were **unit, min/max, thresholds**, and panel description all updated?
3. Do any field overrides overwrite unit/threshold defaults?
4. Do data links, annotations, value mappings, or transformations depend on raw numeric scale?
5. Does a separate alert rule use the same calculation and need its condition updated?
6. Was the dashboard opened in the target version to verify display and colors on both sides of thresholds?

Never change a backend data source just to fix formatting in one panel; if multiple consumers share a metric, changing schema/range impacts the entire observability stack.

## 14. 99.9% SLO and Error Budget: An Especially Dangerous Scale Bug

Suppose a service has a **99.9% successful requests** SLO under an agreed definition. The corresponding error budget over the same window is:

~~~text
Target success percent:           99.9%
Target success ratio:              0.999
Allowed error ratio:        1 - 0.999 = 0.001
Allowed error percent:             0.1%
~~~

If observed error ratio = `0.002`:

- True error rate is **0.2%**.
- That equals **2× the allowed error budget**, compared to target 0.001 under the same conditions.
- An error ratio panel must display `0.2%`, with Absolute threshold `0.001` to turn red when exceeding the budget burn rate.
- A corresponding success ratio panel displays `99.8%`, compared to target `99.9%`.

**Never set an error threshold = 99.9 or 0.999**; those are **success marks**, not error marks. Similarly, **0.1** in ratio form means **10% errors**, not 0.1% errors.

### 14.1. Burn Rate Is a Ratio Different from Error Percent

Under a simple single-window burn rate definition:

~~~text
burn_rate = observed_error_ratio / allowed_error_ratio
          = 0.002 / 0.001
          = 2
~~~

The value `2` here means **2× error budget**, not 2% or 200% error rate. Assigning Unit Percent (0.0–1.0) renders "200%", easily misleading readers into thinking 200% of requests failed. Label it **"2× burn"** or use unit "none/short" with an explicit descriptive title. If your organization uses multi-window burn-rate SLO methods, apply windows, request counts, and targets per that standard.

### 14.2. Do Not Confuse SLO Target, Observed SLI, and Alarm Threshold

- **SLI:** observed value, e.g., `success_ratio = 0.998`.
- **SLO:** target objective, e.g., `success_ratio ≥ 0.999` over the policy window.
- **Panel threshold:** number and color signaling risk, e.g., raw `0.999` on a success ratio panel.
- **Alert threshold:** operational trigger, potentially combining burn rates, multiple windows, and No Data rules; not necessarily equal to one simple Stat threshold.

To prevent scale mistakes, include time windows in metric names and panel descriptions: `checkout non-5xx success ratio (5m)`, `checkout error rate (%)`, or `SLO burn rate (×)`.

## 15. Symptom-Based Diagnosis

| Symptom | Likely cause | Check and fix |
| --- | --- | --- |
| Query Inspector returns `0.04` yet Stat displays `0.04%` | Wrongly chose Unit Percent (0–100) | Switch to Percent (0.0–1.0); will render 4%. |
| Inspector returns `4` yet Stat displays `400%` | Unit Percent (0.0–1.0) while query multiplies by 100 | Switch to Percent (0–100), or drop `* 100` from query. |
| Stat shows 4% yet stays green despite >3% limit | Absolute threshold left at `3` instead of `0.03` for ratio | Check raw value and threshold step; set `0.03`. |
| Gauge shows 80% yet fills <1% of arc | Query/unit right, but Max set to 100 when raw is 0.8 | Change Max to 1 if ratio is bounded 0–1. |
| Dashboard shows 0% despite small backend errors | Too few decimals; e.g., 0.0007 | Use at least 2 decimals for % or show exact counts. |
| Query returns ratio `>1` despite subset/total intent | Mismatched labels/windows, duplicates, numerator not a subset | Compare raw numerator and denominator at the exact same scope. |
| Query returns No data when request rate is 0 | Zero denominator, missing series, scrape failure | Surface No traffic/No data distinctly; never coerce to 0%. |
| SQL returns 0% for every bucket | Integer division, premature rounding | Cast to double/numeric and preserve precision. |
| One series shows 10%, another shows 1000% | One field multiplied by 100; global unit/override wrong | Normalize raw scales or apply verified overrides. |
| Threshold shifts when Min/Max changes | Using Thresholds mode Percentage instead of Absolute | Use Absolute mode for fixed KPI thresholds. |
| Alert does not fire though panel is red | Panel threshold ≠ alert rule; different scaling expression | Inspect alert query/condition/evaluation independently. |
| Loki reports higher "error rate" than Prometheus | Counting log lines vs. counting requests | Check numerator/denominator definitions and instrumentation. |
| Selecting `All` variable drastically alters error rate | Traffic-weighted aggregate vs. service mean; uneven selectors | Inspect interpolated query and label grouping. |
| Error budget dashboard displays 200% | Percent unit applied to burn rate = 2 | Label as 2× burn, never 200% request errors. |

### Fault-Isolation Flowchart

~~~mermaid
flowchart TD
    A[Panel has abnormal % or wrong threshold] --> B{Verified numerator/denominator and scope?}
    B -- No --> B1[Check labels, window, traffic, samples]
    B -- Yes --> C{Which scale does raw query return?}
    C -- 0 to 1 --> D[Choose Percent 0.0 to 1.0]
    C -- 0 to 100 --> E[Choose Percent 0 to 100]
    C -- Outside both scales --> C1[Verify metric semantics and formula]
    D --> F{Does Absolute threshold use matching raw?}
    E --> F
    F -- No --> F1[Fix threshold, Min/Max, and field overrides]
    F -- Yes --> G{Does alert rule share scale and definition?}
    G -- No --> G1[Verify alert condition separately]
    G -- Yes --> H[Test values on both sides of threshold and save evidence]
~~~

## 16. Practice Exercise: Finding and Fixing Scale Bugs on Four Panels

### 16.1. Hypothetical Input Data

The checkout team has 4 panels:

| Panel | Numeric from query/Inspector | Current Unit | Current Absolute Threshold | Goal |
| --- | ---: | --- | ---: | --- |
| A — HTTP 5xx rate | `0.072` | Percent (0–100) | `5` | Red when errors exceed 5%. |
| B — Request success | `99.92` | Percent (0.0–1.0) | `0.999` | Green when success reaches 99.9%. |
| C — Error rate (Grafana Stat) | `0.0008` | Percent (0.0–1.0), Decimals = 0 | `0.001` | Spot errors under 0.1%. |
| D — SLO burn rate | `2.5` | Percent (0.0–1.0) | `1` | Flag when budget burn exceeds allowed pace. |

**Task:** for each panel, state the true value as a percentage (if applicable), the unit/threshold/decimals error, how to fix it, and how to verify in Grafana. Never alter the data source to "prettify" numbers.

### 16.2. Suggested Answers

**Panel A:** `0.072` is ratio **7.2%**. Unit currently uses 0–100, showing **0.072%**. Keeping raw query, change Unit to Percent (0.0–1.0), threshold to `0.05`, Gauge Max (if any) to `1`. Expected display: **7.2%**, red above 5%.

**Panel B:** query already returns **99.92** (0–100 scale), equal to **99.92%**. Keeping the query, use Percent (0–100) and SLO cutoff `99.9`; if **green when >= 99.9**, use red base and green step 99.9, then test boundaries and styling. Never keep threshold 0.999 while query returns 99.92.

**Panel C:** ratio `0.0008` = **0.08%**. Unit is right, yet Decimals = 0 renders **0%**. Change Decimals to 2 or more; keep ratio threshold `0.001` for a 0.1% target. This is a **precision** bug, not a unit bug.

**Panel D:** `2.5` here is **2.5× burn rate** (a ratio against the error budget), not a `250%` request error rate. Use a unit without `%` or label directly as "× budget"; numeric threshold is `1` if policy alerts when burn rate exceeds 1. Distinguish thresholds per real alerting strategy.

### 16.3. Extended Lab with Live Grafana

If you have a Prometheus/Loki/Tempo environment:

1. Pick a clearly defined ratio metric (e.g., HTTP errors / total requests) and save raw query `r`.
2. Build **two panels over the same time range**: panel 1 uses `r` + Unit Percent (0.0–1.0); panel 2 uses `100*r` + Unit Percent (0–100).
3. Configure equivalent Absolute thresholds on both panels, e.g., `0.05` and `5`. Compare states at the same timestamp.
4. With multiple series, inspect a low-traffic service and a high-traffic service; compute combined ratio as sum of numerators / sum of denominators rather than averaging unweighted ratios.
5. Intentionally misconfigure Unit on one panel and record the exact bug: `r` appears 100× too small or `100*r` appears 100× too large.
6. Check **Query Inspector** and both sides of thresholds. If live data cannot hit both sides, state the limitation and use a table of hypothetical values instead of claiming live verification passed.
7. If a Loki error log and trace ID exist near an error metric spike, use Explore to investigate root cause; logs/traces do not replace ratio definitions.

**Pass criteria:** both panels display the **exact same percentage** on equivalent data; color thresholds enforce the exact same operational condition; learner explains why raw numbers, units, and thresholds differ even though viewers see the same `%`.

### 16.4. Verification Report Template

~~~text
Dashboard UID / panel / query refId:
Grafana version / data source and UID:
Metric, numerator, denominator, label scope, and window:
Time range / query step / timezone:
Raw numeric in Explore/Inspector:
Does expression/transform multiply by 100?:
Input scale: RATIO_0_1 / PERCENT_0_100 / OTHER
Grafana Unit:
Min/Max / Decimals / Field overrides:
Thresholds mode: Absolute / Percentage
Raw threshold / colors on both sides of threshold:
Expected displayed value:
Actual value / tests executed:
Which scale does alert rule use (if any):
How No traffic / No data / NaN are handled:
Result: PASS / FAIL / UNVERIFIED
~~~

Never copy tokens, cookies, or sensitive customer data into reports.

## 17. Pre-Publish Checklist for a Percentage Metric

- [ ] Clearly documented **numerator, denominator, measurement window, and filtered labels**.
- [ ] Confirmed whether the ratio is genuinely expected within [0,1].
- [ ] Checked raw values in Explore/Query Inspector rather than trusting the displayed `%` symbol.
- [ ] Verified whether the query returns **0–1** or **0–100**, and whether any expression/transform multiplies by 100.
- [ ] Unit is Percent (0.0–1.0) for ratios or Percent (0–100) for values multiplied by 100.
- [ ] Decimals are sufficient for small SLO/SLI values or values near 100%.
- [ ] Thresholds mode = Absolute when testing fixed KPI/SLO thresholds.
- [ ] Raw threshold and color direction match "higher is bad" or "lower is bad".
- [ ] Gauge Min/Max suit the scale and do not mask out-of-range data anomalies.
- [ ] Field overrides verified across all series/variables that can appear.
- [ ] Distinguished No data, No traffic, NULL/NaN/Inf, and true 0%.
- [ ] Cross-checked ratio and percent panels of the same metric for rendering and thresholds.
- [ ] Never called log fraction a request error rate or scrape success end-user uptime.
- [ ] Reviewed alert rules independently: identical definition, matching scale, No Data policy, and right condition.
- [ ] Never attached `%` unit to burn rate, duration, or CPU-seconds per second without normalizing semantics.
- [ ] Verified Dashboard/JSON provisioning on the exact target version and saved state.

**Conclusion:** the `%` symbol on a panel is formatting output, not proof of correct math. An error ratio of `0.05` can be rendered properly as **5%** via two equivalent paths: **raw 0.05 + Unit Percent (0.0–1.0)**, or **raw 5 + Unit Percent (0–100)**. Only when query, transforms, unit, threshold, min/max, and alert condition share the exact same convention is a dashboard trustworthy during incident analysis.

## 18. Reference Documentation

The official sources below help verify UI and features for your Grafana, Prometheus, Loki, or PostgreSQL data source version:

- Grafana — Standard field options, Units, Decimals, Min/Max: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/
- Grafana — Configure thresholds and Thresholds mode: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/
- Grafana — Configure visualizations and field overrides: https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/
- Grafana — Stat visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/
- Grafana — Gauge visualization: https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/gauge/
- Grafana — Grafana Alerting: https://grafana.com/docs/grafana/latest/alerting/
- Grafana — Query and transform data: https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/
- Prometheus — Querying functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Operators and vector matching: https://prometheus.io/docs/prometheus/latest/querying/operators/
- Loki — Metric queries: https://grafana.com/docs/loki/latest/query/metric_queries/
- Grafana — PostgreSQL query editor and macros: https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/

`latest` URLs reflect documentation at access time and may differ from your running software version. When using unit IDs in dashboard JSON, Percentage mode thresholds, or API provisioning, **verify directly on your target version** and preserve verified raw numeric examples as evidence.
