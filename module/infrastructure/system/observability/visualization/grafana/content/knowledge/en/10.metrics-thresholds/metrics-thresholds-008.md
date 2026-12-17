# Representing Missing Data and Unexpected Values

## 1. Goal: A "Clean" Number Is Not Necessarily a Trustworthy Signal

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning** to analyze incidents. In the **Metrics and Thresholds** chapter, designing how to represent **missing data** and **unexpected values** is just as critical as picking green–yellow–red threshold colors.

Imagine a panel titled **Checkout 5xx error rate**. During normal minutes, the panel shows a green `0.2%`. After a network change, the series disappears, yet the dashboard shows a green `0%` because a rule fills empty data with 0. An on-call engineer might conclude the errors are gone, when in reality **the system has lost observability** over checkout. This is not a cosmetic defect: the presentation hid a state that needed immediate investigation.

This lesson addresses three questions:

- **Am I actually receiving data?** Distinguish a successful-but-empty query, missing values inside a series, query errors, and lost telemetry.
- **Is the data valid under the metric definition?** Distinguish valid 0, undefined, infinite, abnormal negative values, operational threshold breaches, and unit bugs.
- **What should the viewer see and do next?** Choose display handling for Time series, Stat, Table, and Gauge; use value mappings, thresholds, Inspect/Explore, and alerting properly.

After this lesson, you will be able to design panels that clearly display **all four states**: *normal*, *threshold breached*, *missing/insufficient data*, and *uncomputable or query error*. Not every state should be colored green or red indiscriminately.

> **Version note:** Option names such as **No value**, **Value mappings**, **Thresholds**, **Connect null values**, and **No Data** may vary slightly across Grafana versions, visualizations, and datasource plugins. Verify **post-query data semantics** before applying styling.

## 2. Classify Data States Before Choosing Colors

The following states must never be used interchangeably:

| State | Nature | Example | Can it be called "healthy"? |
| --- | --- | --- | --- |
| **Numeric value `0`** | An actual numeric sample equal to 0 | `0 req/s` while metric is still scraped and no requests arrive | **Not automatically**; zero traffic can itself be an outage |
| **Valid numeric value** | A number inside the metric's valid domain | `120 ms` latency; `2%` errors | Only after comparing against target/SLO and context |
| **`null` or missing cell** | Time/field structure exists, but value is absent at that position | Worker series missing a point at 10:02 | **No**; must understand why it is missing |
| **No series/rows — `No data`** | Query returns no matching results for the viewed scope | Wrong `service` label or metric already stale | **No**; no evidence of 0 exists |
| **`NaN`** (*Not a Number*) | Arithmetic output is not a finite number | `0 / 0` in a division | **No**; check denominator |
| **`+Inf`/`-Inf`** | Infinite value from arithmetic or source data | Dividing positive number by 0 or special data | **No**; inspect formula and source |
| **Query error** | Request/query failed | `401`, `timeout`, PromQL parse error | **No**; data cannot be trusted for conclusions |
| **Finite but unexpected value** | Query returns a number, but exceeds thresholds, valid domain, or operational bounds | Error rate `150%`; negative latency; queue exceeding capacity | Must classify: real incident or measurement/calculation bug |

**`No data`** is sometimes a panel-level state when no data exists to display; **`null`** can sit in the middle of a series that still has data before and after. **Query error** is different again: the problem is not "empty", but an execution failure. In Grafana Alerting, **No Data** and **Error** also carry dedicated meanings for **rule evaluation results**, not merely panel colors.

### 2.1. Two Kinds of "Unexpected Values"

1. **Outside operational threshold yet valid measurement:** e.g., p95 latency `800 ms` against a `500 ms` target; this can be a real degradation signal worth investigating.
2. **Outside mathematical or data-model domain:** e.g., `150%` ratio when numerator must be a subset of denominator, `-30 ms` latency in a non-negative duration metric, or `NaN`. This points to a query bug, duplicate data, clock skew, wrong unit, or broken metric definition.

Do not lump both into one generic `Critical` label. **Exceeding a target** describes system behavior; **invalid data** describes measurement reliability. Both can be serious, yet they require different investigation steps.

## 3. Running Example: Six Minutes of the Checkout Service

Suppose the system observes **requests/second** and **5xx responses/second** for checkout. Both series share the exact same service, environment, route scope, and rate window. These numbers are **illustrative**, not from a specific production system.

| Time | Total requests/s | 5xx/s | 5xx ratio | Meaning to display |
| --- | ---: | ---: | ---: | --- |
| 10:00 | 100 | 2 | 2% | Traffic and errors present; compare against threshold |
| 10:01 | 100 | 0 | 0% | Samples present and valid zero numerator, if confirmed by instrumentation |
| 10:02 | *No sample* | *No sample* | **No data** | Never set to 0% and call healthy |
| 10:03 | 0 | 0 | **Undefined** | `0/0`; could be zero traffic or partial loss of visibility |
| 10:04 | 100 | 150 | **150% — invalid** | Numerator/denominator or windows/labels may mismatch |
| 10:05 | 100 | 1 | 1% | Valid data present; evaluate against chosen threshold |

Formula for timestamps with a positive denominator and matching scope:

```text
5xx_error_rate_pct(t) = 100 × 5xx_requests_per_second(t)
                              / total_requests_per_second(t)

Ratio is defined only when denominator > 0 and data is valid.
```

**Interpretation:**

- `0%` at 10:01 can be valid if the exporter maintains the counter series cleanly or the calculation distinguishes "no errors" from "no telemetry".
- 10:02 must reflect **missing data**, not necessarily a `0` request rate.
- 10:03 has total equal to 0. Even if zero is a genuine measurement, **zero traffic** still differs from a 0% error rate. Place a traffic panel beside the error rate panel.
- 10:04 signals a **data quality or formula problem requiring inspection**. A 5xx rate higher than total response rate, when measuring the same set and window, is impossible; do not simply expand the axis to 150% and treat it as normal.

Good visualization makes viewers **see the difference across these rows**, rather than collapsing 10:01–10:03 into identical green `0%` cells.

## 4. Where Faults Occur Along the Observability Path

Data traverses multiple layers before reaching the screen:

```mermaid
flowchart TD
    A["Application: metrics, logs, and traces"] --> B["Scrape / export / ingest"]
    B --> C["Datasource\nPrometheus / Loki / Tempo"]
    C --> D["Grafana query + variables + time range"]
    D --> E{"Query succeeded?"}
    E -->|No| F["Query error\nInspect error and connectivity"]
    E -->|Yes| G{"Samples or rows returned?"}
    G -->|No| H["No data\nCheck source / filters / time"]
    G -->|Yes| I["Data frame + transformations"]
    I --> J{"Values finite and valid?"}
    J -->|No| K["Null / NaN / Inf / out-of-domain\nCheck math and data quality"]
    J -->|Yes| L{"Exceeds operational threshold?"}
    L -->|Yes| M["Valid anomaly\nCorrelate SLI, logs, and traces"]
    L -->|No| N["Valid value\nDisplay with right unit and context"]
```

**Query Inspector** and **Panel Inspect → Data/Query/Stats** pinpoint which stage failed. Depending on Grafana version or plugin, you can view data before/after transformations; if unavailable, compare the raw query in **Explore** against panel settings.

Three inspection principles:

1. **Read the query before reading the color:** wrong labels, tenant, or time range can make a query return empty even when the system has data.
2. **Read types and samples before applying value mappings:** a ratio `NaN` usually comes from the formula, not a missing color mapping.
3. **Never hide bad data in the presentation layer:** turning `null` into `0`, clamping negatives to 0, or forcing min/max can mask real outages or broken pipelines.

## 5. Prometheus: Separating Zero Values, Missing Series, and Scrape Failures

In Prometheus, each time series is identified by **metric name + labels**. A query can return a scalar, a multi-series vector, or an empty vector. Those outcomes are not equivalent.

### 5.1. Checking Targets with `up`

In Grafana **Explore**, select a Prometheus datasource with data and test:

```promql
up{job="checkout"}
```

For a target scraped by Prometheus:

- `up = 1`: that scrape succeeded.
- `up = 0`: that scrape failed.
- **No series**: selector did not match, target is no longer observed, series became stale, or data is outside the query range.

`up=1` **does not guarantee** checkout is serving requests successfully; it only confirms Prometheus's scrape path works. Your environment may use a different job name; substitute the real job name instead of concluding data is missing due to a label mismatch.

### 5.2. Measuring Sample Age vs. Checking for Missing Series

You can run an Instant PromQL query:

```promql
time() - timestamp(up{job="checkout"})
```

The output unit is **seconds**, for `up` series that remain present. Once a series vanishes from results because there are no samples within lookback/staleness, this expression **does not return a huge age** for that series either. Therefore, add an explicit absence check if telemetry monitoring is required.

For instance, to check if **any `up` sample** existed for that job in the last 5 minutes:

```promql
absent_over_time(up{job="checkout"}[5m])
```

This returns a single element with value `1` when **no matching samples appear across the entire 5-minute window**, and an empty vector when at least one sample exists. It **does not** detect a target being scraped with `up=0`; to detect scrape failures, watch `up` directly. Nor does this query automatically detect **one missing instance** inside a multi-instance job; design absence checks around the expected target inventory.

### 5.3. A Selector Returning Nothing Is Not a Network Error

Try a non-existent label in a lab environment:

```promql
up{job="__not_a_real_job__"}
```

This is a **valid query** that returns an **empty vector**. In Query Inspector, seeing a succeeded query with 0 series means you should inspect **selectors/data**, not assume Grafana lost connectivity.

Conversely, if the datasource reports `no such host`, `401 Unauthorized`, or `timeout`, that is an **execution/connectivity/auth** fault—inspect the error message and the Grafana backend → datasource path.

## 6. Error Ratios: Beware Zero Denominators and Missing Numerators

Suppose an app has counter `http_requests_total` with `service` and `status` holding HTTP status codes as strings. To compute total request rate and 5xx rate:

```promql
# Query A: all HTTP responses of checkout (req/s)
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
```

```promql
# Query B: only 5xx HTTP responses of checkout (req/s)
sum(
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Comments above are for lesson readability; if an editor/plugin rejects inline comments, remove them. The matcher `status=~"5.."` works only if the label holds three-digit HTTP codes; do not apply it verbatim if your source uses `status_code` or `status_class`.

An illustrative error ratio:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
```

**Do not automatically read `No data` as `0%`.** If zero 5xx responses have ever occurred, an exporter may not have emitted a counter series for that status yet; an empty numerator causes the entire division to yield **no result** instead of 0. If the denominator is 0, the output can be `NaN` or infinity depending on operands present. If all series vanish due to scrape or ingest failure, the ratio cannot be considered trustworthy.

### 6.1. Why Can `or vector(0)` Mislead?

A common trick forces any missing result to 0:

```promql
sum(rate(http_requests_total{
  service="checkout",
  status=~"5.."
}[5m])) or vector(0)
```

`or vector(0)` makes an empty-result expression emit a 0 sample, yet **it cannot distinguish** "no 5xx errors" from "no telemetry". Applied carelessly to an error ratio, the dashboard can turn green when the backend sees zero requests at all.

When handling **zero errors while traffic exists**, design instrumentation/counters for zero-cases, verify the presence of **total traffic** and **scrape/ingest signals**, and place fallback rules inside explicit conditional logic. Never use a blanket fill-0 as a cure-all for empty states.

### 6.2. Formulas Must Be Valid in Both Numerator and Denominator

- Identical **service, environment, route, tenant**, and time scope.
- Identical `rate(...[5m])` window or equivalent aggregation.
- Numerator must be a valid subset of denominator. If 5xx rate exceeds all responses rate, inspect duplicate series, selectors, or mismatched metrics.
- Counters require proper `rate()`/`increase()`; never sum raw counters as a rate.
- To report `0–100%`, use a unit matching the **value after multiplying by 100**.

**Conclusion:** presentation cannot fix a broken SLI definition; a wrong division never becomes trustworthy through color thresholds.

## 7. Displaying Special Numbers in Grafana Stat and Gauge

A **Stat** panel typically shows one selected value from a series, such as `Last` or `Last (not null)`, depending on reducer and version. **Gauge** also displays a number along a configured scale. With missing data, designers must determine whether **a value is missing or the entire result is missing**.

### 7.1. Configuring Field Options Semantically

In the **panel editor** of your lab version, locate equivalent sections:

| Option | Purpose | Note |
| --- | --- | --- |
| **Unit** | Defines display formatting unit | `Percent (0–100)` when multiplied by 100; `Percent (0.0–1.0)` when decimal fraction |
| **Decimals** | Controls decimal places | `0.04%` may round to `0%` if 0 decimals is chosen |
| **Min/Max** | Sets Gauge/chart scale bounds | Should not hide warnings about values exceeding real limits |
| **No value** | Sets replacement text when **no displayable value exists** where supported | Not a fix for query bugs or missing data |
| **Value mappings** | Maps a value, range, or special value to display label/color | Changes display only; does not alter underlying numbers |
| **Thresholds** | Sets color cutoff steps | Not equivalent to creating an alert rule |
| **Reduce options** | Picks how a series reduces to one number like Last/Mean | `Last (not null)` can surface a stale value when recent samples are missing |

For example, on a checkout error-rate panel, if your version supports **Special value mapping**, you can set:

| Data/condition | Suggested display label | Purpose |
| --- | --- | --- |
| Valid numeric `0` | `0%` or `No 5xx in observed samples` | Prevents confusing 0 with lost data |
| `Null`/missing value | **No data yet** | Signals the ratio is currently undetermined |
| `NaN` | **Cannot compute – check denominator** | Alerts on non-finite arithmetic |
| `+Inf`/`-Inf` | **Invalid result** | Requires checking formula and source data |
| Query error | **Query error** from error/Query Inspector state | Never disguises an error as a valid value |

Exact **Special** items and color support depend on visualization/version; do not assume Grafana maps every special type identically in every panel. Panel `No data` or query errors may use **dedicated empty/error states** rather than passing through field value mapping. Test in Preview using real test data.

### 7.2. Never Let "last non-null" Hide Recent Sample Loss

Suppose Stat shows `0.5%` from 10:00, and scraping stops after 10:00. If the reducer selects the **latest non-null value**, the panel may keep showing `0.5%` at 10:10. The old value is not wrong for the past, yet **misleading for the current time**.

To prevent this, check the **newest sample timestamp**, time picker range, and **data freshness**, or add a panel/signal tracking telemetry loss. When choosing between `Last` and `Last (not null)`, understand how both behave on nulls/series gaps in your datasource; never treat a default choice as a freshness guarantee.

## 8. Designing Thresholds: Colors Express Operational State, Not Data Quality

Thresholds make charts/Stats/Gauges change color when **valid** values cross boundaries. Thresholds must tie to SLI, SLO, or capacity definitions rather than intuition.

Hypothetical example for **5xx error rate (%)** multiplied by 100:

| Valid value domain | Suggested color | Interpretation to verify |
| --- | --- | --- |
| `0% ≤ x < 1%` | Green | Within test target |
| `1% ≤ x < 5%` | Yellow | Degrading relative to target |
| `5% ≤ x ≤ 100%` | Red | Exceeds example critical threshold |
| `x < 0%` or `x > 100%` | **Implausible data** | Do not merely turn red; inspect measurement |
| `null` / `No data` / `NaN` | **Insufficient data or uncomputable** | Never treat as 0% or green |

**1% and 5% are examples only**; in operations, derive thresholds from SLOs, traffic, error budgets, risk, and measurement windows.

In Grafana, thresholds usually have a **Base** and step cutoffs. When query values are percentages on **0–100**, prefer **threshold mode Absolute** with steps `1` and `5`. If the UI offers **Percentage** mode, understand it reflects **relative position against min/max display bounds**, not automatically the real error percentage. Never use "5% of Gauge scale" as a `5%` error threshold unless the scales align.

**A display threshold is not an alert rule.** Turning a Stat background red at `x ≥ 5` does not notify on-call; Grafana-managed alerting needs separate rules, evaluation schedules, no-data/error handling, notifications, and permissions.

### 8.1. Controlling Rounding and Unit Scaling

If the backend returns `0.0009` as a decimal ratio, that equals **0.09%**. Assigning `Percent (0–100)` to `0.0009` without multiplying by 100 misstates severity. Conversely, if the query already computes `100 * ...`, use a 0–100 percent unit; do not expect the plugin to multiply by 100 again.

Likewise, latency in **seconds** displayed with unit **milliseconds** does not mean raw numbers were mathematically multiplied by 1,000; verify how Grafana unit scaling interacts with query results, especially when entering thresholds in `ms`.

## 9. Time Series: Gaps Should Be Visible

In **Time series**, missing samples at one or more timestamps usually should appear as **gaps**, especially when missing data is an important signal.

Suppose worker queue depth is:

| Time | Queue depth |
| --- | ---: |
| 11:00 | 5 |
| 11:01 | 9 |
| 11:02 | *null* |
| 11:03 | *null* |
| 11:04 | 25 |

If **connect across nulls** is enabled, the line may stretch straight from 9 to 25, tricking readers into seeing a continuous ramp. Yet **no samples existed at 11:02 and 11:03**. If **Connect null values** or gap settings exist, choose deliberately based on metric semantics and outage duration.

Best practices:

- **Critical outage-detection metrics:** keep gaps visible or pair with an independent freshness signal; avoid bridging long gaps.
- **Sensors/metrics with different cadences:** check resolution and time alignment; short gaps may reflect differing polling intervals rather than outages.
- **Never auto-fill `0`:** keep missing distinct from "measured 0".
- **Do not abuse the Y-axis:** setting Min=0 helps for non-negative counts/queues, yet can **hide implausible negative values** off-screen unless checked elsewhere.
- **Tooltip/legend:** check points near gaps via Inspect; legend `Last` may not match the expected timestamp.

With **long/wide/multi-frame** data, one field missing at a timestamp does not automatically mean the sum across fields is 0. Transformations like join/merge, `Fill missing values`, or reduce can alter semantics before plotting. Whenever a curve suddenly drops to 0, inspect the **raw frame** before and after transformations.

## 10. Table: Show Operators Both Values and Data Quality

**Table** works well for listing many services/routes/pods, with each row displaying explicit **value**, **freshness**, **data status**, and **threshold**. Rather than coloring cells red/green alone, a status column explains why a row deserves attention.

Example:

| service | requests/s | 5xx (%) | sample age (s) | data status |
| --- | ---: | ---: | ---: | --- |
| checkout | 100 | 2.0 | 20 | `VALID` |
| catalog | 0 | *undefined* | 18 | `NO_TRAFFIC` |
| payment | *blank* | *blank* | *unknown* | `NO_TELEMETRY` |
| gateway | 100 | 150 | 22 | `INVALID_RATIO` |

These statuses are **design conventions in this illustrative table**, not built-in auto-generated Grafana labels. The key idea is **separating numeric values from measurement quality**.

### 10.1. SQL Example Explicitly Classifying Output

Suppose a PostgreSQL datasource holds an **illustrative** summary table `service_windows`, where each row is a stored bucket with columns `window_start`, `service`, `samples_seen`, `requests`, `errors_5xx`. This is not a default Prometheus/Loki/Tempo schema.

```sql
SELECT
  window_start AS "time",
  service,
  requests,
  errors_5xx,
  CASE
    WHEN samples_seen > 0
      AND requests > 0
      AND errors_5xx BETWEEN 0 AND requests
    THEN ROUND(100.0 * errors_5xx / requests, 2)
    ELSE NULL
  END AS error_pct,
  CASE
    WHEN samples_seen IS NULL OR samples_seen = 0
      THEN 'NO_TELEMETRY'
    WHEN samples_seen < 0 OR requests IS NULL OR errors_5xx IS NULL
         OR requests < 0 OR errors_5xx < 0
         OR errors_5xx > requests
      THEN 'INVALID'
    WHEN requests = 0
      THEN 'NO_TRAFFIC'
    ELSE 'VALID'
  END AS data_status
FROM service_windows
WHERE $__timeFilter(window_start)
ORDER BY window_start ASC, service ASC;
```

The query intentionally keeps `error_pct = NULL` when **there are no samples**, **no traffic**, or **invalid counts**; the `data_status` column explains *why*. Negative sample counts are classified as `INVALID`; if the source table can hold other anomalies, add matching validation rules.

**Limitation:** SQL classifies **only rows that exist**. If the system emits zero rows for a service/window, the query will not synthesize a `NO_TELEMETRY` row; you need an expected-service table, bucket calendar, or presence check to detect silent services. You cannot rely solely on `CASE` over missing rows to find missing rows.

In a Table panel, apply **value mappings** to `data_status` (VALID, NO_TRAFFIC, NO_TELEMETRY, INVALID) and thresholds to `error_pct` when valid. Never coerce `NULL` to 0 just to fill empty cells.

## 11. Finite Yet Unexpected Values: Verify Measurement Before Concluding

Some anomalies are **real incidents**, while others are **instrumentation or query bugs**. Before applying color thresholds, define the metric's **valid value domain**:

| Metric/expression | Expected domain or bound | If exceeded |
| --- | --- | --- |
| Requests/second | Normally non-negative for valid counter rates | Check counter semantics, resets, query, and labels |
| 5xx error rate (%) with subset numerator | `0–100%` when denominator positive and consistent | Check denominator, double counting, filter conditions |
| Request duration/latency | Normally non-negative | Check units, clocks, timestamp subtraction |
| Prometheus `up` | `0` or `1` | Check whether the right metric/query is used |
| Queue depth | Normally non-negative; may exceed capacity if capacity is defined differently | Check definition, oversubscription, and source |
| CPU utilization (%) | Bound depends on denominator (1 core, quota, whole node) | Never assume >100% is "wrong" if metric allows exceeding quota |
| Histogram quantile/p95 | Meaningful over measured distribution | Never average per-instance p95s as cluster p95 |

### 11.1. A Valid Spike Is Not Always a Data Bug

A queue jumping from 100 to 20,000 can be **genuine saturation**. Never delete outliers simply because they skew the Y-axis. Conversely, a 150% error rate when the numerator must be a subset of the denominator signals a calculation/measurement bug, not just a "very severe incident".

When values look unexpected:

1. Verify **unit, aggregation, rate window, time range**, and tags/labels.
2. Open **Explore/Inspect** to view raw source values before transformations.
3. Check **freshness**, missing samples, counter resets, label changes, and scrape/export pipelines.
4. Correlate with an **independent signal**, such as gateway traffic, error logs, or trace durations.
5. Modify thresholds or outlier rules only with evidence; never tweak them just to "bring green back".

### 11.2. Never Use `clamp` to Erase Anomalies Before Understanding Why

PromQL provides functions like `clamp_min()`/`clamp_max()` to bound values. They are useful when out-of-range values come from a minor known artifact handled transparently. However, if you blindly write `clamp_max(error_pct, 100)`, an invalid `150%` turns into **100%** and hides a denominator bug.

Similarly, a display cap `max=100` should never substitute for a data-quality check. Keep a visible indicator or panel for measurement validity whenever out-of-domain values matter.

## 12. Logs and Traces: No Events Does Not Mean No Errors

When investigating dashboards with **Loki** and **Tempo**, recognize that their missing-data semantics differ from metrics.

### 12.1. Loki: No Matching Logs Found

Illustrative LogQL:

```logql
{service_name="checkout"} |= "timeout"
```

If the query returns zero lines, there may truly be no timeout logs, or:

- Streams use another label, e.g., `service` instead of `service_name`.
- Wrong time range/tenant/environment, expired retention, or ingestion delay.
- The app did not log timeouts or the logging pipeline dropped/sampled logs.
- `|= "timeout"` matches exact substring and misses differently worded error messages.

Thus "**No logs found**" does not prove request error rate is 0. To measure line-count trends, use a **LogQL metric query**, accurately labeled as **log lines/s** rather than failed requests/s.

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

If log queries return empty while traffic metrics are also absent, inspect pipelines/correlations rather than filling panels with 0.

### 12.2. Tempo: Trace Not Found

Tempo involves sampling, export/ingest/search lag, and retention; failing to find a trace in Explore does not prove the request never occurred. When you have a trace ID from logs or exemplars, check:

- Are the ID and service/tenant correct?
- Is the trace still within retention and already ingested/searchable?
- Did the sampling policy keep the class of request being investigated?
- Are datasource permissions and time range appropriate?

Traces explain **why a request was slow or failed** via spans and dependencies; they do not replace request-level SLI denominators when coverage/sampling is unknown. **Never compute 100% of request error rate from sampled traces** as if they represented all traffic.

## 13. Panel Thresholds vs. Grafana Alerting No Data/Error

A Stat or Time series changing color on a threshold is a **visual cue**. Grafana-managed alerting evaluates rules in the **backend** on an independent schedule and typically includes explicit **No Data** and **Error** handling per rule or version.

| Situation | Grafana panel | Alert rule |
| --- | --- | --- |
| Valid value crosses threshold | Changes color or renders threshold line on panel | May fire **if** a separate rule exists, matches condition, and evaluates |
| Query returns no data | Shows No data or empty/mapped text per panel | No Data handling depends on rule config; not automatically "OK" |
| Query fails | Shows query/datasource error | Error handling depends on rule config; not automatically identical to No Data |
| `NaN`/`Inf` value | May render special text or unwanted state | Must know how evaluator treats non-finite values and test the real rule |
| Nobody has dashboard open | No active UI auto-refresh session | Backend alert rule still evaluates on schedule if configured |

**Key policy:** never treat missing telemetry as an "error-free" signal. For critical systems, you may need **alerts on absent series/scrapes/heartbeats** alongside error rate and latency alerts. Still, `No Data` does not always equal an application outage: the service may intentionally have zero traffic, query filters may be wrong, or the backend may have failed.

When designing alerts, define separately:

1. **Business/operational error thresholds** (e.g., high error rate given sufficient traffic).
2. **Signal loss** (e.g., expected targets unscraped over a window, or stopped heartbeat).
3. **Query/monitoring execution errors** (e.g., unreachable datasource backend).
4. **Pending/evaluation periods**, avoiding paging on brief sample drops while not delaying real responses unnecessarily.

Test rules in an appropriate environment and verify No Data/Error behavior in your running Grafana version. **A "No data" value mapping in a panel does not configure alert notifications.**

## 14. Hands-On: Building a Panel That Distinguishes Four States

Work on a lab dashboard or editable copy. If you lack dashboard save permissions, practice reading data in Explore. Prometheus examples work only when the real environment exposes matching metrics/labels.

### Step 1 — Find Real Data and Inspect Raw Queries

Open **Explore → Prometheus** and choose `Last 30 minutes`. Test `up` and the total request rate query from section 6 (adjusting actual `service`). Note which series exist, `job`/`instance`/`service` labels, and the newest sample timestamp.

Record at least one example of **0 with samples** and one case of **no series**, such as `up{job="__not_a_real_job__"}` in your lab environment.

### Step 2 — Create a Dedicated Traffic Panel

Create a **Time series** named `Checkout requests/s`, unit `req/s`, using the total request rate query. This is a mandatory companion signal when interpreting error rates: **0% errors with 0 traffic** does not prove users are being served.

### Step 3 — Create an Error Rate Panel with the Right Unit

Create a Stat or Time series named `Checkout 5xx error rate (%)` using `100 * numerator / denominator` from section 6. Choose unit **Percent (0–100)** with enough decimals to show tiny errors. Cross-check values in Explore before setting color thresholds.

### Step 4 — Configure Missing and Invalid States

Locate **No value** and **Value mappings**. Where supported, display `null` as `No data yet` and `NaN` as `Cannot compute`. Keep query errors surfaced as **errors**, never faking 0. If your Grafana version lacks a specific special mapping, document the state in the description or add a data-quality table/indicator; never pretend an unsupported feature exists.

### Step 5 — Apply Thresholds to Finite Values

Set illustrative **Absolute** thresholds at `1` and `5` (representing 1% and 5%) on the 0–100 error rate panel. Test a valid in-bounds value, a breached value, and rendering during No data. Never treat panel colors as alert rules.

### Step 6 — Observe Gaps in Time Series

Using a series with real gaps or an approved test source, compare lines with and without **Connect null values** if supported by your Grafana version. Inspect `Inspect → Data` and explain why connecting across a gap does not create new samples.

### Step 7 — Drill Down to Classify Anomalies

When a value spikes, open **Explore** with the same time range and labels, cross-check traffic and error rate, and check Loki logs and Tempo traces where available. For ratios >100%, inspect query/denominators before assuming the app broke. For No data, check scrape/ingest/labels/query errors before assuming the system recovered.

### Step 8 — Save, Reload, and Verify

Apply edits from the panel editor, **Save dashboard**, and reload if permitted; for provisioned/Git-managed dashboards, update via the source workflow or use a copy. Verify units, thresholds, value mappings, time range, labels, gap display, and drilldown links remain intact after reload.

## 15. Case Study: "0% Errors" While the Service Was Down

An operations team monitored checkout in Grafana. Before 10:00, the 5xx error rate was `0.5%` at `400 req/s`. At 10:01, a network policy change broke scraping or querying to the metrics system; on the dashboard, the error rate panel turned green `0%` because of a rule coercing **No data to 0**. The team thought the service had recovered.

Upon closer inspection:

- The **Traffic panel** also lacked fresh samples at the current timestamp—which is not confirmation of `0 req/s`.
- **Query Inspector** showed the query returned zero series or a connection error, depending on where the path broke.
- Direct `up` checks or other scrape/ingest health signals revealed telemetry failure; scrape failure `up=0` had to be distinguished from `up` returning no series.
- **Loki** still held access/error logs, though logs can lag; **Tempo** held some traces, though sampling meant traces alone could not prove full request state.

The team took action:

1. Removed the rule coercing **all missing → 0** from the error rate panel.
2. Added dedicated telemetry-loss signals and fixed observability network/routing policies.
3. Kept **traffic** and **error rate** panels aligned to the same time range, surfacing `NO_DATA`/`NO_TRAFFIC`/`INVALID`.
4. Checked the app via independent sources (gateway metrics, logs, or approved synthetic checks) before concluding application health.
5. Only after telemetry recovered did they verify error rates and SLOs to confirm recovery.

**Lesson:** a green tile can represent **absence of evidence**, not **evidence of zero errors**. Telemetry quality must be observed independently of service quality.

## 16. Quick Troubleshooting Table for "Panel Looks Wrong"

| Symptom | Hypothesis to check | Priority check |
| --- | --- | --- |
| Stat shows `0%` even when backend returns no series | Value mapping, `or vector(0)`, or fill zero | Open Query/Inspect; temporarily remove fallback in practice copy |
| Stat keeps showing stale number after telemetry outage | Reduce `Last (not null)` or cache | Check newest sample timestamp, cache, and missing-data alerts |
| Time series bridges smoothly across 10 missing minutes | Connect null values / transformations | Read raw points and gap intervals |
| Error rate >100% | Numerator/denominator scope mismatch or double counting | Compare counters, time windows, selectors, labels |
| Negative error rate | Broken math, wrong metric type, timestamp/counter reset | Inspect raw metric and rate/delta calculation |
| Latency `+Inf` or `NaN` | Non-finite arithmetic or special source data | Check denominator, distribution, metric query |
| Cannot see `up` | Missing target, stale, wrong job, or datasource fault | Try broader query, check discovery, Query Inspector, and scrapes |
| Loki shows no `error` lines | Truly no logs, wrong label, retention, or ingest lag | Check stream selector and time range; never infer 0 request errors |
| Tempo finds no traces | Sampling, search lag, wrong trace ID, retention | Check correlation, tenant, and metric source |
| Panel red even though service seems healthy | Threshold wrong unit or abnormal source | Compare 0–1 vs. 0–100 unit, SLO, and metric semantics |
| Table all `No data` after switching variable | Wrong `service`/`environment` filter or incompatible variable query | Open Explore with identical labels/time range |
| Query error persists after changing visualization | Fault in datasource/auth/SQL/PromQL/network | Read exact error message; changing colors will not fix it |

## 17. Checklist and Self-Check Exercises

### 17.1. Pre-Publish Dashboard Checklist

- [ ] Every metric has a **clear definition**, unit, measurement window, and valid value domain.
- [ ] I distinguish **0, null, absent series, NaN/Inf, and query error**.
- [ ] Panels display **No data/uncomputable** differently from "meeting target".
- [ ] `No value`/value mappings change presentation only; they do not distort raw data.
- [ ] Thresholds come from **SLOs/capacity/metric definitions**, never colors alone.
- [ ] Absolute thresholds, 0–1 vs. 0–100 percent units, and decimals are verified accurately.
- [ ] I do not use fill zero, gap bridging, `last non-null`, or `clamp` to hide missing samples without clear justification.
- [ ] Ratios require a **positive denominator**, consistent numerator/denominator, and an accompanying traffic signal.
- [ ] Verified raw queries, timestamps, and labels in **Explore/Inspect**.
- [ ] Paths exist to investigate via Loki logs/Tempo traces where cross-signal linking is configured.
- [ ] I understand **panel thresholds** differ from **Grafana-managed alert rules** and No Data/Error policies.
- [ ] Saved and re-verified on an editable dashboard; never carelessly edited provisioned dashboards.

### 17.2. Exercises

**Exercise A — Classification:** For each result, assign `VALID_ZERO`, `NO_DATA`, `NO_TRAFFIC`, `NON_FINITE`, `INVALID_VALUE`, or `QUERY_ERROR` and state the next check:

1. PromQL `up{job="missing"}` returns an empty vector; request succeeded.
2. Dashboard shows total request rate `0 req/s` and error rate `NaN`.
3. Error rate = `125%` when numerator must be a subset of total.
4. Datasource returns HTTP `401 Unauthorized`.
5. A counter rate confirmed valid equals `0 req/s`, target `up=1`.
6. Stat shows `0.5%`, but the last point is 15 minutes old with no new samples.

**Exercise B — Calculation:** Checkout has `500 requests/s` and `10 5xx/s`. Compute the error ratio on a 0–100 scale and explain the color under illustrative thresholds `1%` and `5%`. Then assume total requests/s drops to 0 and 5xx/s drops to 0: can you keep a green "0% errors" color? Why or why not?

**Exercise C — Grafana Hands-On:** Create two panels **Traffic (req/s)** and **5xx error rate (%)**; open Explore with the same service/time range to cross-check. Configure No value/mappings per your version's capabilities. Explain the difference between (a) query returning 0, (b) query returning empty, (c) query failing with an error. From an anomaly, describe correlating Loki logs and Tempo traces without treating missing logs/traces as proof of a healthy system.

### 17.3. Self-Check Guidance

- A1 is **NO_DATA**, A2 is **NO_TRAFFIC** paired with a **NON_FINITE** division, A3 is **INVALID_VALUE**, A4 is **QUERY_ERROR**, A5 is **VALID_ZERO** once measurement conditions are confirmed. A6 is a **stale value/missing fresh data**, requiring freshness tracking rather than treating it as a current measurement.
- B: `100 × 10 / 500 = 2%`, corresponding to the **intermediate warning band** under the illustrative thresholds. At `0/0`, the ratio is **undefined**; represent no-traffic/no-data explicitly instead of reporting 0%.
- C: a succeeded query returning 0 is a **measured value of zero**, a succeeded query returning empty is **no series**, and a query error is an **execution failure**. Verify the same context before concluding anything from other signals.

**Takeaway:** in Grafana, **missing data does not equal 0**, **uncomputable does not equal "on target"**, and **threshold breaches are not always measurement bugs**. A trustworthy dashboard exposes **value**, **freshness**, **validity**, and the **next investigation step**, rather than painting green over the unknown.
