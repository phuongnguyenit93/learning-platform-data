# Reconciling Panels Against Source Queries and Verification Data

> **Chapter:** Metrics Visualization  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate system incidents.

A Grafana panel can display compelling figures: **125 req/s**, **2.4% HTTP 5xx**, **p95 latency 820 ms**. Yet operators need to know whether those numbers **actually answer the right question**. Dropping a `service` label inside `sum()`, computing a ratio by averaging sub-ratios, choosing **Max** instead of **Last** in a Stat, or configuring a wrong unit override can make a dashboard look clean while remaining untrustworthy. Small discrepancies between a panel and Explore can also arise merely from differing **evaluation timestamps, steps, panel widths, or rate windows**, rather than Grafana miscalculating.

This lesson provides a repeatable verification workflow: **freeze scope → record the actual query → inspect source data → compute a baseline check → trace transformations/reductions → check visualization settings → compare the final output**. Examples focus primarily on Prometheus/PromQL, then extend to Loki, Tempo, and provisioned dashboards.

**After this lesson, learners can:** explain why a panel displays a given value, reconcile queries against Explore/Query inspector, verify Rate/5xx ratio/p95 using sample figures, distinguish Range–Instant–Both and Calculate options, spot unit/time/label/null/aggregation errors, pick meaningful verification tolerances, produce PASS/FAIL audit records, and supply sufficient evidence for peer verification.

## 1. A "Correct Panel" Must Be Correct Across the Entire Data Path

~~~mermaid
flowchart LR
    A["Real telemetry: counters, gauges, histograms"] --> B["Data source / PromQL"]
    B --> C["Actual request: labels, time, step, type"]
    C --> D["Response: series and samples"]
    D --> E["Expressions / panel transformations"]
    E --> F["Reduce / field options / overrides"]
    F --> G["Visualization: Stat / Time series / Table"]
    H["Independent verification figures"] --> I{"Compare at same scope and timestamp"}
    C --> I
    D --> I
    E --> I
    F --> I
    G --> I
~~~

Reconciliation should separate **five layers of evidence**:

| Layer | Question | Evidence |
|---|---|---|
| **Source** | Which metric are we measuring? Counter or Gauge? How is it collected? | Metric name, HELP/TYPE if available, labels, scrape status |
| **Query** | Which expression, labels, time, and step did Grafana send? | Query editor and **Inspect → Query** |
| **Result** | Which series/values did the backend return? | Explore, Inspect → Data/JSON; CSV exported with matching options |
| **Processing** | What do queries A/B, expressions, transformations, and reductions do? | RefID list, transformation Debug, Stat calculation |
| **Presentation** | How were raw values converted into labels, colors, and units? | Standard options, overrides, value mappings, final panel |

**You cannot declare PASS from a panel screenshot alone.** Screenshots show rendered output without proving source, time span, or math.

### Four Discrepancy Types to Name Properly

1. **Source discrepancy:** Panel uses the wrong metric, different data source, or wrong `environment` label.
2. **Calculation discrepancy:** Same data, yet wrong aggregation, rate, join, or denominator.
3. **Sampling discrepancy:** Same formula, yet different evaluation time, range, step, or histogram window.
4. **Presentation discrepancy:** Raw value is right, yet Stat calculation, unit, decimals, field/override, or value mapping misleads viewers.

The best diagnostic order locates **the earliest layer where discrepancy appears**, never adjusting colors or axes before confirming data accuracy.

## 2. Freeze Conditions Before Comparing

If one engineer opens the dashboard at 10:20 and another runs Explore at 10:27 with `Last 15 minutes`, they are querying **two different time windows**. With counters or fast-moving rates, differing numbers are normal.

### Condition Verification Sheet

| Attribute | Lab example to record |
|---|---|
| Dashboard UID and Panel ID | Actual UID, actual Panel ID |
| Grafana version | Running version; never guess from UI screenshots |
| Data source name and UID | Staging Prometheus; actual instance |
| Environment / Cluster / Service | `staging` / `stg-a` / `checkout` |
| Time range | **Absolute** 10:00–10:15 in agreed timezone |
| Display timezone | UTC or `Asia/Ho_Chi_Minh`, stated explicitly |
| Query RefID | `A` / `B` / `C`; include Expressions if present |
| Query type | Range, Instant, or Both |
| Step / Min step / Max data points | **Actually executed** values from inspector |
| Scrape interval | e.g., 15s, verified in real environment |
| Transformations | Types and **exact order** |
| Stat/Gauge Calculation | `Last*`, `Last`, `Mean`, `Max`, `Total`... |
| Field options | Unit, decimals, display name, value mapping |

For lab practice, fixed sample data can substitute for live Prometheus. When doing so, mark **"simulated numbers for hand calculation"**—never present them as evidence from a live service.

### Use a Reproducible Reference Timestamp

For instance, pick 09:00–09:15 on the practice date in an agreed timezone, then compare the **sample at 09:15**. To inspect an exact timestamp in Prometheus, run an **Instant query** at that timestamp or a range query whose step lands on that timestamp. Never compare "the last point of a Range query" against "Instant at current time tens of seconds later" and claim a math bug.

## 3. Confirming the Source Query and Source Data in Explore

**Explore** lets you run and cross-check PromQL independently of a panel's display configuration. From a panel, use the **Explore** menu option (when supported by UI) to open the active query in Explore, or copy the expression from the editor and select the exact same data source.

### Query Inspection Workflow

1. Open the target panel → **Edit** → record RefIDs and expressions in the query editor.
2. Open **Explore** and select the exact **data source instance**; don't rely solely on a generic name like "Prometheus" if multiple instances exist.
3. Copy the query or use **Explore** from the panel; verify legends/labels and macros stayed intact.
4. Pick the **exact same absolute time range**, timezone, and query type.
5. For Prometheus, check both **Table** (per-series value at timestamp) and **Graph** (trend).
6. Inspect every label set (`environment, cluster, service, instance, route, status`). If the goal is per-service values, make sure you didn't accidentally grab cluster-wide figures.
7. Record present series and missing series without defaulting missing ones to 0.
8. If Explore differs from the panel, open **Inspect → Query** to inspect the interpolated expression and actual step.

**Important:** Explore and panels can differ in **chart width, max data points, step, and time alignment**. Identical query text does not prove identical HTTP requests; inspect the actual sent request.

### Query Editor Does Not Replace Query Inspector

| Where to check | What it reveals |
|---|---|
| **Query editor** | Author-configured formula: often holds `$__rate_interval` or dashboard variables |
| **Inspect → Query** | Actual request/response sent at query time, typically showing interpolated macros and labels |
| **Explore** | Independent query output for the chosen time range and data source |
| **Prometheus API** (if authorized) | Direct backend output with explicit expression, timestamp, and step |

Never say "the original query is `rate(...[1m])`" if the panel editor actually stores `rate(...[$__rate_interval])`; **`[1m]` may just be the interpolated macro value in one specific run**.

## 4. Using Panel Inspector Properly to Separate Raw and Transformed Data

In Grafana, the panel menu provides **Inspect**. Tabs typically include **Data**, **Stats**, **Query**, **JSON**, and **Error/Notices** when errors occur. Tab names and placement may vary by version or visualization type.

| Tab | Verification purpose |
|---|---|
| **Data** | Inspect data frames; in Panel inspector this usually **already includes transformations**. Options exist to view pre/post field options and toggle transforms where supported |
| **Query** | View requests/responses and actual queries sent to data sources |
| **Stats** | View query count, execution duration, and row/data volume |
| **JSON** | View panel JSON, data JSON, frame structures, field/transformation configs |
| **Errors/Notices** | Spot plugin errors, query errors, and data/transform warnings |

### Why Assuming "Inspect Data Is Raw" Can Be Wrong

**Panel inspect view** docs note that the **Data tab by default may show post-transformation data**, while field options such as overrides/value mappings are not applied by default. Therefore:

- To see the **raw response**: inspect query output before transformations, toggle transformations off if the UI supports it, or compare against Explore/source JSON.
- To see **pipeline output**: enable transformations and inspect post-transform Data.
- To see **the rendered figure**: additionally verify reducers, units/overrides/value mappings, and visualization config.

If **Formatted data** is toggled on, CSV/display data applies field options; with Percent (0.0–1.0), `0.024` displays as `2.4%`. Never treat formatted strings as raw arithmetic values.

### Debug Each Transformation Step

For `Join by field`, `Labels to fields`, `Filter fields`, `Reduce`, and `Add field from calculation`:

1. Open the **Transformations** list in the panel editor.
2. Enable **Debug** (bug icon) on a supported transformation.
3. Compare **Input data frames** vs. **Output data frames** for that step.
4. Record field/row/label counts and field names before and after.
5. In a lab, you can use the **eye** icon to temporarily toggle a step off, observe the shift, and toggle it back on.

Never reorder transformations just to make the chart resemble the raw query: **step order is part of the data definition**.

## 5. Range, Instant, and Both: Same PromQL, Different Observation Modes

In Grafana's Prometheus query editor, common modes are:

| Type | What Grafana requests | Appropriate for |
|---|---|---|
| **Range** | Evaluates PromQL repeatedly across `start/end/step` | Time series, trends, and spikes/drops |
| **Instant** | Evaluates PromQL **once** at evaluation timestamp | "Current value" Stat, single-row Table, Gauge |
| **Both** | Fetches both range and instant results | Cases needing trend + current value; beware multiple frames |

With the identical expression `sum(rate(http_requests_total[5m]))`, Range produces a series of values across timestamps; Instant produces one value at evaluation time. If the range's end timestamp/step aligns differently from instant evaluation, **the two "final points" may not share the same timestamp**.

### Example Output Data

Suppose a `checkout` service query returns:

| Evaluation timestamp | Requests/s |
|---|---:|
| 10:00:00 | 100 |
| 10:01:00 | 112 |
| 10:02:00 | 125 |
| 10:03:00 | 118 |

A **Range** query holds all four samples. An **Instant** query evaluated right at 10:03:00 with identical query conditions returns `118`; Instant at 10:03:20 can differ because the 5-minute window shifted.

**Both** can send **more than one frame** for the same metric to a Stat/panel. Check which field/reducer is selected; never assume it automatically picks "the most accurate Instant".

## 6. Check Metric Type Before Computing

In Prometheus, **counters, gauges, and histograms** behave very differently despite all storing numbers.

| Type | Example | Sound verification method | Common mistake |
|---|---|---|---|
| **Counter** | `http_requests_total` | Compute `rate()`/`increase()` over windows with valid samples | Plotting raw counter as RPS |
| **Gauge** | `process_resident_memory_bytes` | Point-in-time values; Mean/Max over range make sense | Applying `rate()` by habit as if counter |
| **Classic histogram** | `http_request_duration_seconds_bucket`, `_sum`, `_count` | `histogram_quantile()`, or `rate(sum)/rate(count)` for mean | Averaging p95s or dropping `le` label |
| **Native histogram** | Histogram sample without classic `_bucket` | Use native histogram functions supported by backend/version | Applying classic `_bucket` queries to all metrics |
| **Summary** | Client-exported quantiles if present | Verify which target/window quantile belongs to | Directly summing/averaging summary quantiles |

### Distinguishing `up=0` from "No Series"

`up{job="checkout"} = 0` proves **Prometheus is scraping the target, yet the scrape failed**. If `up` has no series because the target left service discovery, do not call that `up = 0`. Inspect target lists, scrape errors, and retention.

A "No data" panel can stem from mismatched label selectors, wrong time range, failed queries, disappeared Prometheus targets, or transformations filtering out all frames. Never replace No data with 0 before pinpointing the cause.

## 7. Verifying Traffic: From Raw Counters to Requests/Second

Suppose an **ideal simulated dataset** with no resets, no missing scrapes, and measurements right on both boundaries of a 5-minute window:

| Metric `http_requests_total` | At 10:00 | At 10:05 | Difference |
|---|---:|---:|---:|
| checkout, HTTP 2xx/3xx/4xx/5xx combined | 10,000 | 10,600 | +600 |
| checkout, HTTP 5xx only | 100 | 118 | +18 |

Approximate hand math **under ideal sample conditions**:

~~~text
Duration: 10:05 - 10:00 = 300 seconds
Total traffic = 600 / 300 = 2 requests/second
HTTP 5xx      = 18 / 300  = 0.06 errors/second
Error ratio   = 18 / 600  = 0.03 = 3%
~~~

### PromQL Expressing the Same Logic

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      cluster="stg-a",
      service="checkout"
    }[5m]
  )
)
~~~

For 5xx:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      cluster="stg-a",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
~~~

**Metrics are not built into Grafana automatically.** Real systems may use `code` instead of `status` or different metric names; check via Explore and metadata.

### Why Can Real Results Differ Slightly from Exactly `2`?

Prometheus `rate()` reads samples inside the range and performs **extrapolation** toward both ends of the window; it also detects and adjusts for **counter resets**. With irregular scrapes, dropped samples, or resets, `(end - start) / 300` is only a sanity check—**not the full `rate()` calculation**.

**Proper verification:** Use hand calculations to verify order of magnitude and units, then compare with PromQL at identical evaluation timestamps and rate windows. If numbers diverge noticeably, check scrape gaps, resets, extrapolation, labels, and query step before declaring the formula broken.

## 8. HTTP 5xx Error Ratio: Ratio of Sums vs. Mean of Ratios

Service-level error ratio KPI:

\[
\text{Error ratio} = \frac{\text{5xx request rate}}{\text{all request rate}}
\]

When computing for the **entire system**, divide **total numerator by total denominator** across the same time/population rather than taking the unweighted mean of per-service ratios.

### Reconciliation Data Example

| Service | Total requests in 5m | 5xx requests | Error ratio |
|---|---:|---:|---:|
| checkout | 1,000 | 10 | 1% |
| payment | 20 | 4 | 20% |
| **System-wide** | **1,020** | **14** | **14/1020 ≈ 1.3725%** |

Two calculations:

~~~text
CORRECT (weighted by requests):
  (10 + 4) / (1000 + 20) = 14 / 1020 ≈ 0.0137255 = 1.37255%

WRONG if asking for "error ratio of all requests":
  (1% + 20%) / 2 = 10.5%
~~~

Averaging to 10.5% answers **"the unweighted mean of two services' error ratios, weighting each service equally"**, not the error ratio of all requests. That may be valid for a different analytical question, yet cannot replace the global error rate.

### PromQL for Global Ratio

~~~promql
sum(
  rate(
    http_requests_total{
      environment="staging",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="staging"
    }[5m]
  )
)
~~~

### PromQL for Per-Service Ratio

~~~promql
sum by (environment, cluster, service) (
  rate(http_requests_total{environment="staging",status=~"5.."}[5m])
)
/
sum by (environment, cluster, service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

**Denominator note:** If the denominator filters `status=~"2.."`, you compute "5xx over 2xx", not "5xx over all requests". Clearly define which statuses belong in the measured population, especially around client errors, retries, proxies, background jobs, or multi-layer instrumentation.

### Ratios Can Lose Series

If a service has no 5xx series in the window, the numerator may be empty; vector division will not automatically emit 0. If the denominator is 0 or absent, results may be infinity, NaN, or missing series depending on expression/inputs. Check numerator and denominator queries **separately** before adding fallbacks, and never blindly turn all missing results into 0%.

## 9. Reconciling Stat: Same Data, Different Reduce Calculation

**Stat** displays one or more summary values from series. In the panel editor, `Show` and `Calculation` govern how the main number is derived; an optional sparkline still reflects the underlying series. **Changing Calculation does not alter PromQL**, yet changes the KPI communicated to viewers.

Suppose a Range query for checkout `error_ratio` outputs:

| Timestamp | Ratio |
|---|---:|
| 10:00 | 0.010 |
| 10:01 | 0.040 |
| 10:02 | 0.070 |
| 10:03 | *null* |

Different reductions:

| Calculation | Value | With Unit = Percent (0.0–1.0) |
|---|---:|---:|
| **Last** | `null` per final sample | No value or panel mapping |
| **Last* (not null)** | 0.070 | **7%**, yet from 10:02, not 10:03 |
| **Mean** over three valid numeric values | 0.040 | 4% |
| **Max** | 0.070 | 7% |
| **Total** over three samples | 0.120 | 12%; **not a cumulative request error ratio** |

Illustrative calculations assume equal weighting across valid samples; exact null/NaN behavior varies by calculation and version. Crucially, **always document the Calculation**.

### `Last*` Does Not Prove "Current Value"

Because `Last* (not null)` skips null/NaN, it can display an **old valid number** when recent samples are missing. A Stat labeled "Current HTTP 5xx" using `Last*` can mislead viewers during prolonged telemetry gaps.

Fix: check **freshness**/timestamps, use Instant queries when appropriate, and verify No data/target health. Never switch to Max or `Last*` just to hide a dash on a panel.

### Instant Stat and Range Stat Require Different Verification

- **Instant:** single value at evaluation timestamp; does not rely on reducing multiple samples.
- **Range:** samples over an interval; Stat reduces via `Last*`/`Mean`/`Max`.
- **Both:** supplies both instant and range frames; verify which field is displayed to avoid duplicate rendering/counting.

When you need a "current error ratio" tile, select Query type and calculation matching **current** semantics. When you need "average error ratio over the past 15 minutes", define the calculation and request-weighting properly rather than applying `Mean` to precomputed ratios.

## 10. Histograms: Verify p95 Beyond Just Checking the Y-Axis

Suppose the backend emits a **classic Prometheus histogram** `http_request_duration_seconds_bucket`. To compute per-service p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, cluster, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="staging",
        service="checkout"
      }[5m]
    )
  )
)
~~~

In classic histograms, buckets are **cumulative**: `le="0.5"` holds **all observations ≤ 0.5 s**, not just those between the previous bound and 0.5 s. With `histogram_quantile()`, preserve `le` in aggregation. Changing `sum by(service,le)` to `sum by(service)` before `histogram_quantile` discards bucket boundaries.

### Verifying Approximate p95 Using a Bucket Table

A simulated distribution of **100 request durations** in the same window:

| Bucket `le` (s) | Cumulative count | Requests in new interval |
|---|---:|---:|
| 0.1 | 10 | 10 |
| 0.3 | 50 | 40 |
| 0.5 | 80 | 30 |
| 1.0 | 100 | 20 |
| +Inf | 100 | 0 |

The 95th percentile position is observation **#95**. It falls inside the **0.5 to 1.0 s** bucket, because up to 0.5 s there are 80 requests and up to 1.0 s there are 100.

Using linear interpolation for classic histograms:

~~~text
p95 ≈ lower_bound + (95 - previous_cumulative)
                      / (current_cumulative - previous_cumulative)
                      × bucket_width

    ≈ 0.5 + (95 - 80)/(100 - 80) × (1.0 - 0.5)
    ≈ 0.875 s = 875 ms
~~~

This is an **estimate from buckets**, **not the exact p95 of the 100 original durations**. Coarser buckets widen interpolation error; a p95 panel showing `875 ms` does not prove 1 ms measurement precision.

### Two Common p95 Traps

1. **Mean of p95s:** Averaging p95 across two instances does not equal overall p95; merge **histogram buckets/observations** in the right scope before calling `histogram_quantile`.
2. **Metric unit:** With `..._seconds_bucket`, output is in **seconds**. Set Field unit to **seconds** so Grafana formats to ms appropriately; never take `0.875` and set Unit to milliseconds, displaying `0.875 ms`.

For **native histograms**, Prometheus uses different syntax: `histogram_quantile(0.95, sum by(service)(rate(metric[5m])))` where native histograms are supported. Never assume every metric has classic buckets or native histograms.

## 11. Reading Labels, Aliases, Aggregation, and Series Identity Accurately

A dashboard may show two lines both labeled `checkout` that are actually:

~~~text
{environment="staging",cluster="stg-a",service="checkout"}
{environment="production",cluster="prod-east",service="checkout"}
~~~

If the legend template is just `{{service}}`, both lines share **identical display names**, tempting viewers to treat them as the same series.

### Label Identity Checklist

| Check | Example |
|---|---|
| Data source | Staging Prometheus or production Prometheus? |
| Scope | Environment / Cluster / Namespace / Job / Instance |
| Series identity | Same `service`, yet still split by `route`, `status`, or `pod`? |
| Aggregation | Which labels did `sum by(service)` drop? |
| Legend | Does `{{service}}` collide across clusters? |
| Panel field matcher | Does an override `byName` still match the displayed series? |
| Queries A/B | Do two RefIDs emit identical service names for different quantities? |

### Aggregation Examples

~~~promql
# All of staging per service (merged across clusters).
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

~~~promql
# Split by cluster and service.
sum by (cluster, service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

These two queries answer **different questions**. If a verification table breaks down by cluster, do not compare rows directly against a cluster-merged query. **Differing series counts are not automatically bugs**—they reflect aggregation design.

**Label name warning:** `status`, `code`, `service`, and `service_name` do not automatically translate across systems. Prometheus might use `code`, Loki `service_name`, and Tempo `resource.service.name`. Confirm mappings explicitly rather than relying on similar-looking names.

## 12. Time, Step, and `$__rate_interval`: Three Levels of Comparison

Grafana scales query resolution using **time range, max data points, panel width, and min interval/step**. For Prometheus, keep these concepts distinct:

| Concept | Purpose | Can it change on panel resize? |
|---|---|---|
| **Scrape interval** | Cadence Prometheus samples targets | Not just from resizing panel |
| **Query step** | Spacing between evaluation timestamps in range queries | Yes |
| **`$__interval`** | Macro computing interval from range/resolution | Yes |
| **`$__rate_interval`** | Macro computing a sufficiently wide `rate()` window from interval and scrape | Yes |
| **Time range** | Historical span queried | Not from resize, though end may align to step |

Per Grafana's Prometheus data source docs:

~~~text
$__rate_interval =
    max($__interval + scrape_interval, 4 * scrape_interval)
~~~

where scrape interval uses the query's **Min step** if set, otherwise the data source's **Scrape interval** setting. For example, with 15s scrape interval and `$__interval = 30s`:

~~~text
max(30s + 15s, 4 × 15s) = max(45s, 60s) = 60s
~~~

When `$__interval = 120s`:

~~~text
max(120s + 15s, 60s) = 135s
~~~

Thus the exact same editor expression `rate(http_requests_total[$__rate_interval])` may be sent as `rate(...[1m])` or `rate(...[2m15s])` depending on the specific request.

### Three Levels to Reconcile

1. **Metric definition:** Do both queries share the same formula and labels?
2. **Actual request:** After macro interpolation, do they share `start/end/step/range selector`?
3. **Displayed result:** With identical field/reducer/unit, do they share raw samples and timestamps?

Only when all three layers align should you expect a panel and Explore to match **to exact display precision**.

### Do Not Blindly Crank Up Max Data Points

Resizing a panel from 1200 px wide to 400 px causes Grafana to request fewer points; curves smooth out and `$__rate_interval` may change. **Raising Max data points** does not create Prometheus scrapes that never occurred, and can overload backends and browsers.

When validating a KPI at a point in time, prefer an **Instant query at the exact same timestamp with an appropriate fixed rate window** in independent checks. Never alter production dashboard definitions merely to make a line match a reference screenshot.

## 13. Dashboard Variables: Reconcile **After Interpolation**

A query in the editor may read:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Here `environment`, `cluster`, and `service` are **dashboard variables**, and `$__rate_interval` is a **Grafana macro**. The backend never receives those literal variable tokens.

### Three Settings That Can Alter Output

| Selection state | Illustrative interpolated value | Risk |
|---|---|---|
| One service | `service=~"checkout"` | Accurate single service if source label valid |
| Two services | `service=~"(checkout\|payment)"` | Never use `=` with a multi-value regex |
| Include All | Pattern matching all values or Custom all value | Can leak services from other clusters if parent selector is missing |

In the table above, `\|` visually represents regex **OR**; verify the actual sent string in **Inspect → Query** rather than relying on formatting examples. For labels with dots or slashes, `:regex` handles escaping appropriately.

### Minimal Variable Test Matrix

1. Select `environment=staging`, `cluster=stg-a`, `service=checkout`; output must contain only that scope.
2. Select **checkout + payment**; series count and traffic totals must adjust accurately when data exists.
3. Select **All**; confirm All means "every service **in the selected cluster**", not every service across all environments.
4. Switch cluster to `stg-b` and pick a nonexistent service; verify No data returns rather than silently falling back to production.
5. Verify Refresh/Variable dependencies: does the `service` list update cleanly after switching `environment`/`cluster`?

**Note:** Dashboard variables **are not authorization controls**. If the backend permits querying production, a UI locked to staging does not stop users from reading production data. Valid metric comparison also depends on actual data source permissions.

## 14. Expressions and Transformations Can Change Numbers Before Rendering

A panel can combine queries `A`, `B` with an expression `C` or multiple transformations. Hence individual PromQL branches are **not necessarily the final numbers** shown on the panel.

~~~mermaid
flowchart TD
    A["Query A: total RPS"] --> E["Expression / Join"]
    B["Query B: HTTP 5xx RPS"] --> E
    E --> C["Math or Add field from calculation: ratio"]
    C --> T["Filter / Reduce / Organize / Rename"]
    T --> U["Field options: percent, decimals, mappings"]
    U --> V["Stat, Table, or Time series"]
~~~

### Example Panel Computing Error Ratio from Two RefIDs

~~~text
Query A (total_rps) = 200
Query B (error_rps) = 3
Math expression C = $B / $A = 0.015
Display Unit Percent (0.0–1.0) = 1.5%
~~~

With a **server-side Math expression**, division executes on the Grafana backend across query/expression outputs. With **Join by field → Add field from calculation**, computation runs in the **panel transformation pipeline**; inputs require two numeric fields **on the exact same row and matching key**.

**Never attribute `0.015` directly to Query A** when A actually returned `200`. Document the exact provenance: `C = B/A`, followed by field formatting to `1.5%`.

### Transformations That Easily Shift Numbers

| Step | Symptom | How to reconcile |
|---|---|---|
| **Filter data by values** | Dropped rows/samples | Count rows before/after and check Include/Exclude rules |
| **Filter fields by name** | Dropped series/columns | Check field names, regex, and key fields |
| **Join by field** | Rows duplicated or missing | Check uniqueness of `environment, cluster, service, time` |
| **Merge series/tables** | Field/label counts changed | Inspect output schema and series identity |
| **Reduce** | Many timestamps collapsed to one number | Record `Last*`/`Mean`/`Max`/`Total` |
| **Add field from calculation** | New ratio column | Hand-calculate one row; check divide-by-zero and types |
| **Organize fields by name** | Columns hidden/renamed | Distinguish display name from technical field name |
| **Sort / Limit / TopK** | Only one group or subset left | Check scope before ranking |

### Check Execution Order

~~~text
Queries A/B
  → Join by service and timestamp
  → Add field from calculation
  → Filter relevant rows
  → Organize fields, units, table
~~~

If **Filter fields** drops `error_rps` before dividing, the numerator disappears. If **Reduce** runs on each field before Joining, you might divide numbers from two non-matching timestamps. If **Join** matches solely on `service` without `environment`, production checkout and staging checkout can collide.

### Do Transformations Alter Query Inputs?

Transformations typically run on **already-returned query results for display**; they do not automatically lower Prometheus query load. If the input dataset is wrong or too large, fix selectors and aggregations inside the query itself whenever possible.

## 15. Standardizing Units, Decimals, and Thresholds Before Concluding

Grafana **Standard options** and **Field overrides** alter **how numbers display** without altering raw values. A panel seeming off by 100x or 1,000x is often just a Unit mismatch.

| Raw value | Real quantity | Unit to understand | Correct display example |
|---:|---|---|---|
| 125.7 | Requests/second | `req/s` or equivalent `ops/s` | `125.7 req/s` |
| 0.024 | 0–1 error ratio | **Percent (0.0–1.0)** | `2.4%` |
| 2.4 | Pre-multiplied 0–100 error percent | **Percent (0–100)** | `2.4%` |
| 0.82 | Seconds | **Seconds** | `820 ms` with auto-scaling |
| 820 | Milliseconds | **Milliseconds** | `820 ms` |
| 1048576 | Bytes | **Bytes**, matching scale system | ~`1 MiB` with binary units |

**Never look at "2.4%" and assume the raw value is 2.4.** When value mappings or formatted CSVs exist, inspect raw source numbers and units first.

### Decimals Do Not Increase Accuracy

An estimated histogram p95 can display `873.266 ms` if configured with high decimals. That **does not mean microsecond measurement precision**. When validating, choose tolerances grounded in metric type, time resolution, histogram buckets, and scrape frequency; **never pick arbitrary ±0.00001 tolerances** merely because the UI prints many decimal places.

### Thresholds/Value Mappings Do Not Alter Underlying Values

- **Thresholds:** Color regions/lines/Stats based on numeric thresholds without modifying `0.024`.
- **Value mappings:** Can render `null` as `No signal` or `0` as `Healthy` in the UI; confirm mappings accurately describe meaning.
- **Overrides:** Apply different units to different fields; if a `byName` matcher misfires, a series can inherit another field's unit.
- **Display name/alias:** Relabels displayed fields without altering Prometheus labels.

For example, **Absolute threshold = `0.05`** paired with Percent (0.0–1.0) matches a 5% error threshold. Setting **Absolute = `5`** equals 500% on a 0–1 scale. **Percentage** threshold mode scales relative to the field's Min/Max range, not automatically "5% SLO".

### Inspect Value Mappings Before Copying Numbers from Screenshots

In some visualizations, value mappings **override normal unit/decimal formatting** to show text like `Healthy` or `Degraded`. A table cell reading `Healthy` is not proof that numeric ratio = 0. For verification, view raw numeric data alongside mapping rules rather than guessing values from colors or text.

## 16. Each Panel Type Requires Its Own Verification Check

| Visualization | What the panel highlights | Recommended reconciliation check |
|---|---|---|
| **Time series** | Values at each timestamp | Range query with identical `start`/`end`/`step`, checking labels and tooltips |
| **Stat** | Single value from query/reducer | Instant query or explicit Reduce output; compare Calculation |
| **Gauge / Bar gauge** | Number against Min/Max and thresholds | Raw number, Unit, Min/Max, and Reduce method |
| **Table** | Rows/fields and joins | Exact data frame, column names, numeric types, transformations, sort |
| **Heatmap** | Density/distribution across bins | Bucket counts, bucket widths, query/format mode, timestamps |
| **Histogram** | Observation distribution, bins | Observed/bucketed data post-conversion; never compare one bin bar to p95 |
| **Bar chart** | Category comparisons | Numeric raw per category, sort/stack, and filters |

### Stacked Time Series Can Still Hold Accurate Raw Lines

With **Stack series** enabled, the top edge of a stacked band shows the cumulative sum of stacked series. Never read the **top edge of `payment`** as `payment`'s own requests/s when `checkout` is stacked underneath. Verify by reading **the series's own value in the tooltip** (and total if shown), not pixel height.

### Tables Can Display Multi-Stage Aggregated Data

Suppose a source query returns `service, route`, and a `Group by service` transformation computes `Mean` of per-route p95s. That Table column is no longer a valid service-wide histogram p95 because it **averaged route p95 values**. Service-wide p95 requires aggregating buckets at the source. A column titled `p95` does not automatically guarantee a valid population-wide quantile.

### "Visually Clean" Can Still Be Semantically Wrong

Area charts, Bars, Heatmaps, and Gauges can visualize the exact same number while conveying **different messages**. A Gauge 100% full on raw `0.8` is right if Max=1, yet if Max=100 it should only fill 0.8%; always inspect Min/Max and units.

## 17. No Data, Null, Zero, NaN, and Stale Data

No SRE dashboard validation is complete without testing this layer.

| State | Example | Must NOT conclude | How to verify |
|---|---|---|---|
| **Valid `0`** | Query returns `0` at evaluated timestamp | "No telemetry" | Verify actual series, labels, timestamps |
| **Null sample** | Time series shows a gap | "Total requests = 0" | Inspect raw frames, missing scrapes |
| **No series** | Prometheus query returns empty vector | "Service healthy" | Check selectors, time range, target discovery |
| **NaN/Inf** | Division by 0 or corrupt histogram data | "0% value" | Check numerator/denominator, types, math |
| **Stale data** | `Last*` Stat grabs a sample from minutes ago | "That is the live value" | Check latest timestamp, freshness |
| **Query error** | Timeout / permission denied | "Zero traffic" | Inspect Errors/Notices, data source logs |
| **Transform filtered all** | Raw has rows, output has 0 rows | "Prometheus has no data" | Debug transformations; toggle filter off |

### Never Use Unconditional Zero Fallbacks

Some authors append `or vector(0)` in PromQL so Stats never show No data. That alters **labels and semantics**; an unlabeled vector does not automatically fill every missing service. During telemetry outages, zero fallbacks can make error panels look falsely "healthy".

Apply fallbacks only after proving:

1. Valid denominator exists and targets are actively scraped.
2. Absent numerator strictly means 0 errors under the instrumentation contract.
3. Label-based vector matching works accurately per service/cluster.
4. A separate check monitors missing/stale telemetry.

### Real Timestamps Are Needed to Separate Stale from Fresh

A Stat showing `2.4%` with no timestamp does not prove the data was just collected. Check latest sample timestamp, freshness metrics (if present), scrape status, and Prometheus lookback/staleness settings—never rely solely on a 30-second dashboard auto-refresh.

## 18. Cross-Checking with Loki and Tempo: Corroborating Evidence, Not KPI Replacements

Grafana links metrics to logs (Loki) and traces (Tempo). When p95 or 5xx ratios jump, logs/traces help pinpoint **root causes**, yet are not themselves the authoritative source for aggregate request totals.

### Sample Investigation Scenario

1. Prometheus panel shows `checkout` `error_ratio = 0.065` (6.5%) at a timestamp.
2. Verify 5xx/total query, labels, and time range.
3. Open **Loki** in the exact same window, filtering `service`/`environment` via real labels.
4. If logs contain valid `trace_id` values, open **Tempo** to inspect corresponding traces.
5. Correlate routes, upstream dependencies, deployment annotations, and status codes to explain the spike.

Example LogQL:

~~~logql
{environment="staging", service_name="checkout"} |= "timeout"
~~~

**Note:** use `service_name` only if it is an **actual stream label** in Loki. If service name sits inside JSON payloads, parse/select accordingly. A log line containing `timeout` does not automatically equal one HTTP 5xx request.

### Why Not Divide Error Log Count by Total Requests?

- One request can emit **multiple log lines** or none at all.
- Traces may be **sampled**, drop spans, or expire from retention.
- Metrics may measure at proxy, app, or database with different populations.
- Logs/traces can face different ingestion lag or timezones.
- Correlation links/exemplars point to one **representative** trace, not the entire distribution.

Therefore, **Prometheus queries/metric definitions** remain the authority for population-wide error ratios. Loki and Tempo are **supporting diagnostic evidence**, never replacements for KPI aggregations.

### Exemplars

If Prometheus metrics and Grafana panels support **exemplars**, chart points link directly to sample trace IDs. This is a fast way to inspect one slow example, yet **does not prove the quantile calculation is accurate** nor guarantee the trace remains in Tempo.

## 19. Acceptable Discrepancies: Avoid "Eyeballing" Comparisons

Verification requires **quantitative pass/fail criteria**, though no single tolerance fits every metric.

### Classifying Discrepancies

| Comparison type | Expectation | Tolerance to consider |
|---|---|---|
| **Same raw value, timestamp, query** | Numerically nearly identical (within floating-point bounds) | Tiny arithmetic delta; never rely on display rounding |
| **Raw ratio vs. formatted percent** | `0.024` ↔ `2.4%` | Exact factor of 100 per UI decimals |
| **Manual rate vs. `rate()`** | Matching trend and order of magnitude | Differences from extrapolation, missing samples, resets |
| **Histogram p95 vs. hand estimate** | Matches interpolation method when buckets/window align | Bucket interpolation error and precision limits |
| **`Last*` Stat vs. Instant at another timestamp** | Can differ; must compare at identical timestamp | Never widen numeric tolerance to excuse timestamp skew |
| **Resized panel with different step** | Sample count and curves can shift | Reconcile request/step before judging values |

### Example Acceptance Criteria by Metric

For a **0–1 error ratio** on fixed simulated data, if exact math yields `0.03`, the Percent panel must show **3.0%** per configured decimals. For histogram p95, require the query to match the bucket interpolation estimate on the simulated model (e.g., `0.875 s`)—**never** require "exact equality with raw request-level p95", because histograms discard intra-bucket detail.

For live data, record **window, timestamp, expected, observed, delta, tolerance rationale**, and source. A PASS requires both **correct formula** and **justifiable discrepancy**, not merely "looks close".

## 20. Verification Log Template: One Row per KPI

| Field | Example entry |
|---|---|
| Dashboard / Panel | `service-overview` / `HTTP 5xx ratio` |
| Subject | `staging / stg-a / checkout` |
| Source queries | 5xx RPS numerator and total RPS denominator |
| RefID / Expressions | `A`, `B`, `C = B/A`, or single PromQL |
| Query type | Instant at fixed evaluation timestamp |
| Labels | `environment, cluster, service` |
| Time range | Absolute 10:00–10:15, explicit timezone |
| Window & step | 5m rate, actual step from inspector |
| Raw numerator/denominator | `0.06` / `2.00` req/s in ideal example |
| Expected numeric | `0.03` |
| Display options | Unit Percent (0–1), decimals 1 |
| Expected display | `3.0%` |
| Observed | Live value observed after run |
| Tolerance | Per definition and evidence |
| Source/Inspect evidence | Query request, CSV/JSON, timestamp/labels |
| Result | PASS / FAIL / NOT APPLICABLE |

**Never capture screenshots containing tokens, PII, or secret-bearing queries.** Sanitize sensitive labels before sharing screenshots or CSVs, while preserving fields proving cluster/service scope.

### Reusable Verification Spec

~~~yaml
metric: "http_5xx_ratio"
scope:
  environment: "staging"
  cluster: "stg-a"
  service: "checkout"
source: "Prometheus (actual lab data source UID)"
query_type: "Instant"
evaluation_time: "record actual timestamp"
window: "5m"
expected_raw: 0.03
expected_unit: "Percent (0.0-1.0)"
expected_display: "3.0%"
comparison_rule: "same source, labels, window, evaluation timestamp"
status: "not yet tested"
~~~

This is an **illustrative audit record**, not dashboard/provisioning YAML. Never overwrite live metrics/alerts to force expected outputs.

## 21. Troubleshooting: Why Does the Panel Differ from Verification Data?

| Symptom | Possible cause | Check / Fix |
|---|---|---|
| Panel shows `2.4%`, Explore shows `0.024` | Unit Percent (0–1) | Values may be equivalent; compare raw first |
| Panel shows `0.024%`, expected `2.4%` | Percent (0–100) wrong scale | Switch Unit to match 0–1 data |
| Panel shows `240%`, query returns `2.4` | Query multiplied by 100 while Unit is Percent (0–1) | Align scale; avoid multiplying by 100 twice |
| RPS panel climbs steadily over time | Plotting raw counter | Apply `rate()`/`increase()` per question |
| Sum RPS wrong after restarts | Applied `sum(counter)` before `rate()` | Compute `rate()` per series first, then `sum` |
| Global error ratio differs from 10.5% service average | Computed traffic-weighted ratio | Confirm intended KPI; never turn global ratio unweighted |
| Service-wide p95 oddly high/low | Averaged pod p95s or dropped `le` | Merge histogram buckets properly, then `histogram_quantile` |
| Stat panel shows old value despite null latest sample | `Last*` skips null | Inspect sample timestamp and freshness |
| Stat panel shows peak errors instead of current | Calculation=Max instead of Last | Inspect Stat Value options |
| Wide vs. narrow panels draw different lines | Step, `$__interval`, `$__rate_interval` shifted | Inspect requests and `maxDataPoints` |
| Explore and panel differ by 1–2 minutes | Different end time / step alignment | Lock absolute range and matching timestamp |
| Panel shows one service despite multi-service query | Filtered fields, hidden legend, selector, or reduce | Inspect raw vs. transformed; check overrides |
| Two series both named `checkout` | Alias omits `environment`/`cluster` | Expand labels to restore identity |
| No data when `All` selected | Wrong matcher/formatter or label | Inspect interpolated query; test variables individually |
| No data after switching cluster | Old service doesn't exist in new cluster | Check chained variable dependencies/refresh |
| Gauge nearly full at raw `0.8` | Different Min/Max bounds | Compare 0–1 vs. 0–100 scales |
| Stacked Time series appears above total | Reading stack top height as single series value | Check tooltip raw values and totals |
| Table duplicates service rows | Join lacks unique key/timestamp | Compare rows pre/post; standardize join keys |
| Green color while raw is No data | Broken value mapping / fallback | Configure explicit missing state |
| Loki shows 100 error logs, Prometheus only 60 errors | Multiple logs/request, differing scope, or sampling/ingest | Reconcile population/time and metric source |
| Query inspector has data yet Table lacks columns | Transformation filtered/renamed fields | Debug step-by-step input/output |
| Dashboard reverts to old numbers/layout after deploy | Git/provisioning overwrote edits | Update canonical source and re-verify post-deploy |

**Investigation order:** confirm scope → inspect actual request → read raw frames → verify query semantics/aggregation → trace transformations/reductions → check field options → corroborate with external evidence. Never tweak display thresholds to mask a math bug.

## 22. Hands-On Exercise: Auditing Three KPIs on Checkout Overview

**Scenario:** An SRE team built a Grafana dashboard monitoring `checkout`, `payment`, and `inventory`. Prometheus supplies metrics; Loki and Tempo can assist investigation if configured. Your task is to **prove panels display accurate indicators**, not merely nice visuals.

### Phase A — Establish the Metric Contract

1. Pick a lab dashboard and record exact Grafana version, Prometheus data source UID, and Panel IDs.
2. Verify HTTP counter and duration histogram metric names in Explore. If illustrative names do not exist, use actual metrics or the published simulated dataset.
3. Lock scope to `staging`, cluster `stg-a`, service `checkout`.
4. Freeze an absolute time range, timezone, and evaluation timestamp; record them in your report.
5. Document definitions for all three KPIs: **RPS**, **HTTP 5xx ratio**, and **p95 latency**; each must specify unit and aggregation method.

### Phase B — Traffic / RPS

6. In Explore, run the per-service RPS query and record raw labels/value/timestamp.
7. Run the raw counter query to demonstrate it is cumulative, not requests/s.
8. Using Section 7's simulated data, calculate `(10600 - 10000)/300 = 2 RPS` by hand and compare order of magnitude against PromQL under stated assumptions.
9. Switch panel to Time series; verify requests/s Unit, tooltips, and cluster/service legend identity.
10. Toggle Instant vs. Range and confirm understanding of returned point counts.

### Phase C — HTTP 5xx Ratio

11. Run 5xx numerator and total denominator separately; record values and labels.
12. Calculate `18/600 = 3%` by hand on simulated data without confusing ratio `0.03` with percentage `3`.
13. Run the per-service ratio query; verify **identical labels** and scope.
14. Create a **Stat** panel. Test `Last*`, `Last`, `Max`, and `Mean` on controlled Range data and record differing outputs.
15. Set **Percent (0.0–1.0)**; verify Absolute threshold `0.05` equals 5% if SLO coloring is applied.
16. Test absent numerator series and zero denominator in the lab; record actual outputs without declaring Healthy.

### Phase D — p95 Latency

17. Confirm whether the histogram is classic or native, checking bucket names, `le`, and seconds unit.
18. Run `histogram_quantile()` with proper per-service aggregation.
19. Using Section 10's 100 simulated observations, calculate estimated p95 (**0.875 s**) by interpolation; compare against the mock histogram calculation.
20. Intentionally set Unit to milliseconds on `0.875`, observe the error, then restore seconds to demonstrate field options' impact.
21. Across multiple instances, compute p95 from merged buckets and explain why averaging per-instance p95 fails for the combined population.

### Phase E — Variables, Timing, and Transformations

22. Test single service, multi-value, and All. Confirm interpolated queries retain `environment`/`cluster` scope.
23. Resize panel or change time range; record actual step and `$__rate_interval` from inspector. Separate query resolution differences from formula bugs.
24. Add a simple transformation in a **lab copy** (e.g., Filter fields or Reduce). Use Debug to log input/output, then revert/restore the proper pipeline.
25. Inspect **Inspect → Data, Query, Stats, JSON**; export a CSV of appropriate data and store sanitized evidence free of secrets.
26. Verify a Table where raw value differs from formatted value to distinguish units from arithmetic.

### Phase F — Cross-Signal Links and Handover

27. If Loki exists, use a data link to open logs for the matching service/time range. Explain why log line count does not equal 5xx request count.
28. If Tempo/exemplars exist, open a valid trace and state it is an investigative sample, not proof of system-wide p95.
29. Record PASS/FAIL for all three KPIs grounded in **actual queries, labels, timestamps, raw numerics, calculations, and display settings**.
30. If the dashboard is managed via provisioning, apply authorized updates at the source and re-verify after reload/deploy; never edit config files outside scope.

### Evidence Submission Rubric

| Category | PASS when |
|---|---|
| Scope | Includes data source UID, environment/cluster/service, time range/timezone |
| Query | Includes editor query and actual interpolated request; distinguishes Range/Instant/Both |
| RPS | Counter converted to rate; right unit and aggregation |
| 5xx ratio | Numerator/denominator share population; weighted ratio when global |
| p95 | Proper `le` bucket aggregation or native histogram handling; notes interpolation |
| Stat | Identifies active calculation and sample timestamp |
| Time series | Legends/labels/stacking/tooltips are unambiguous |
| Step/window | Checked query resolution and rate window |
| Transformations | Output fields/rows/traces fully explained |
| Unit/threshold | Raw ratio and percent aligned; p95 seconds/ms accurate |
| No data | Null, zero, stale, and query errors kept distinct |
| Observability links | Logs/traces used in their proper roles and within permissions |
| Reproducibility | Records expected/observed, exact conditions, and tolerances |

## 23. Self-Assessment Questions

1. Why is a panel screenshot insufficient to prove it runs the right query?
2. What is the difference between the query editor and **Inspect → Query** when dashboard variables and macros are used?
3. Why is **Inspect → Data** not always the raw pre-transformation response?
4. When should you choose Instant, Range, or Both in the Prometheus query editor?
5. How do you compare two queries fairly when panel width changes query step?
6. Why must `rate()` run before `sum()` across per-instance counters?
7. If a counter grows by 600 over an ideal 5-minute window, what is the RPS?
8. Why does the system-wide ratio `14/1020` differ from the average `(1% + 20%) / 2`?
9. Does an empty `status=~"5.."` result for a service prove 0 errors?
10. Why can `Last*` make a Stat look like it shows "current" data when the latest sample is null?
11. Which Unit must raw `0.024` use to display `2.4%`?
12. What does Absolute threshold `5` mean when the raw ratio is on a 0–1 scale?
13. At which stage must classic histogram p95 preserve the `le` label?
14. Why can you not average `checkout`'s p95 across pods?
15. What does bucket-interpolated p95 prove, and what does it NOT prove?
16. Is a Time series legend showing only `checkout` enough to separate staging from production?
17. Selecting `service=All` returns No data: what should you inspect in the interpolated query?
18. Why can the exact same time range with different steps produce different curves on two panels?
19. When joining by `service`, how can staging and production accidentally collide?
20. Prometheus returns data yet a Table panel is empty: what steps should you check?
21. Why can Loki error log counts differ from Prometheus HTTP 5xx counts?
22. Does an exemplar linking to Tempo prove system-wide p95 was calculated accurately?
23. When dashboards are provisioned, where must field option edits live so they survive redeploys?
24. What minimum details must an audit/verification record capture?

## 24. Pre-Trust Checklist for Metric Panels

1. **State the operational question:** current RPS, 5-minute error ratio, or p95 by service?
2. **Lock scope:** Data source, environment, cluster, service, route/status, and time range.
3. **Verify metric type:** Counter, gauge, classic/native histogram; avoid mismatched functions.
4. **Read the actual request:** Query inspector post-interpolation of macros/variables, start/end/step/type.
5. **Reconcile in Explore:** Same source, query, evaluation timestamp, labels, and window.
6. **Hand-compute a check:** RPS, weighted ratio, or bucket p95 under stated conditions.
7. **Check aggregation:** `rate` before `sum`, aligned numerator/denominator populations, p95 from merged buckets.
8. **Check Instant/Range/Both:** point counts, final sample, and proper alignment.
9. **Check RefIDs/Expressions:** Distinguish A/B inputs from expression C.
10. **Debug transformations:** Outputs after filter/join/reduce must not silently alter semantics.
11. **Check Stat calculation:** `Last`, `Last*`, `Mean`, `Max`, or `Total`, plus data freshness.
12. **Check field options:** Unit, decimals, display name, overrides, value mappings, thresholds.
13. **Read Time series carefully:** Tooltips, legends, stacked series, labels, and axes.
14. **Separate 0/null/NaN/No data/stale/error:** Never make a panel green by hiding missing telemetry.
15. **Never equate log/trace sample counts with full-traffic metrics:** Check sampling, retention, and instrumentation.
16. **Set evidence-based tolerances:** Sample alignment, rate extrapolation, histogram interpolation, rounding.
17. **Measure performance if needed:** Rows/series, duration, and Max data points; never optimize by stripping verification context.
18. **Keep reproducible evidence:** Expected, observed, source URL/UID, timestamp, query, unit, and PASS/FAIL.
19. **Protect sensitive data:** Never share tokens or sensitive labels/trace IDs in screenshots or CSVs.
20. **Verify after Save/Reload/Deploy:** Especially when dashboards are managed via Grafana provisioning or Git.

**Takeaway:** **The value displayed on a panel is not "raw truth"**; it is the outcome of metric source, query, sampling, transformations, reducer, and formatting. Whenever a number is disputed, prove it **from raw data and math**, document exact time/label conditions, and only then explain how Grafana renders it. A dashboard should be trusted only when someone else can repeat the exact same verification chain and reach the exact same conclusion.

### Official References

- [Grafana — The panel inspect view: Data, Stats, Query, JSON](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/).
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/).
- [Grafana — Prometheus query editor: Range, Instant, Both, Min step](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Grafana — Prometheus template variables and `$__rate_interval`](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Troubleshoot Prometheus data source / rate interval](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/).
- [Grafana — Query and transform data / Max data points](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Debug and order transformations](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Calculation types: Last, Last*, Mean, Max, Total](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/calculation-types/).
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/stat/).
- [Grafana — Configure standard options: Unit, Decimals, No value](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Prometheus — Querying functions: rate, increase, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus — Querying basics: vector selectors and evaluation](https://prometheus.io/docs/prometheus/latest/querying/basics/).
