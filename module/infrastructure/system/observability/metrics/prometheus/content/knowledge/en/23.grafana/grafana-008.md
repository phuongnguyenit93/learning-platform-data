# Verifying Displayed Data Against Raw Queries and Matching Timestamps

A Grafana panel shows **20% errors**, while an engineer running the PromQL directly in Prometheus sees **10%**. Both numbers can be right in different contexts: the panel might average a **Range** result while Prometheus evaluates **Instant** at the end; or Grafana might expand **$__rate_interval**, align the window to **step**, apply transformations, query a different datasource, or switch display units.

Therefore, you cannot verify a panel simply by copying the PromQL visible in the editor and running it at an arbitrary "now". You must compare **the actual query Grafana sent, against the same datasource, with the same filter labels, evaluation timestamps, range/step, and post-query transformations**.

This lesson belongs to the **Grafana** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module: operating Prometheus from scraping, discovery/relabeling, label design, and PromQL to recording/alerting rules, TSDB, Grafana, and performance/cardinality tuning. The focus is on **verifying displayed values using the underlying PromQL query at matching timestamps**, not merely designing pretty panels.

**Learning Objectives**

1. Separate **raw Prometheus → PromQL output → datasource response → Grafana data frame → transformations/reducers → visual display**.
2. Pin the dashboard time range to **absolute timestamps**, check timezone and **active panel overrides**, and identify the step-aligned end timestamp.
3. Use **Query inspector** to capture **interpolated PromQL**, query type (Instant/Range/Both), start/end/step, and returned data.
4. Reproduce queries via **/api/v1/query** or **/api/v1/query_range** against the **same datasource/backend** at **the same evaluation timestamps**.
5. Isolate differences caused by **$__interval, $__rate_interval, Min step, max data points, missing samples, staleness, recording rules**, template variables, and HA/remote layers.
6. Check **Transformations, Reduce calculations, value mappings, units, thresholds, overrides, legends, and stacking** before blaming PromQL.
7. Write a runbook, a hand-verified reconciliation lab, and acceptance criteria for production/SLO dashboards.

## 1. Why Can Numbers in Grafana Differ from Prometheus?

### 1.1. Six Layers from Metric to Pixel

~~~mermaid
flowchart TB
  A["Exporters / applications: raw metrics"] --> B["Prometheus scrape, labels, TSDB"]
  B --> C["Interpolated PromQL at T or start/end/step"]
  C --> D["HTTP API / datasource: vector or matrix"]
  D --> E["Grafana data frame"]
  E --> F["Transformations / Expressions / Reduce"]
  F --> G["Units, mappings, overrides, legend, stacking"]
  G --> H["Panel seen by the user"]
~~~

Each layer can alter values or **how values are presented**:

| Layer | Examples Changing Numbers / Interpretation | Evidence to Capture |
|---|---|---|
| **Instrumentation/scrape** | Missing targets, Counter resets, changed labels | Raw series, `up`, scrape timestamps |
| **PromQL** | Summing by service vs. by instance; different environment selector | Complete interpolated expression |
| **Evaluation time** | Panel end=12:02 while manual query ran at 12:03 | Epoch timestamp, start/end, step |
| **Datasource** | Grafana uses remote backend with HA dedup; terminal hits local Prometheus | UID/URL, tenant, headers, backend |
| **Grafana processing** | Join, Filter, Calculate, Reduce Last/Mean | Transformations and expressions |
| **Presentation** | Confused 0–1 vs. 0–100 Percent; mapped 0 to "Healthy" | Field options, overrides, thresholds |

**Principle:** conclude there is a **PromQL/source data bug** only after ruling out that you are **comparing two different queries or two different timestamps**.

### 1.2. Defining "Original Query" Precisely

In this lesson, the **original query** means the **PromQL and execution parameters Grafana sends to the Prometheus-compatible datasource after all dashboard variables and macros are interpolated**, before Grafana applies transformations, field options, and visualization.

For example, the panel editor displays:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="$environment",
    service=~"$service"
  }[$__rate_interval])
)
~~~

The interpolated query sent might be:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service=~"checkout|payments"
  }[1m])
)
~~~

To verify, you must use the **actually interpolated query**, never guessing what **$service**, **[1m]**, or regex escaping resolved to.

### 1.3. A Difference Is Not Necessarily a Bug

Suppose a Time series panel receives data points:

~~~text
12:00  ->  5 requests/s
12:01  ->  8 requests/s
12:02  -> 12 requests/s
~~~

A Stat panel using **Mean** across those three points displays:

~~~text
(5+8+12)/3 = 8.333... requests/s
~~~

Meanwhile an instant query at **12:02** returns **12 requests/s**. The two numbers answer **two different questions**: the average across plotted points vs. the instantaneous value at the final mark.

If the Stat panel uses **Last** on those three points, it shows **12 requests/s**. If nulls exist, **Last**, **Last not null**, and other reducers can diverge again.

### 1.4. The Goal Is Contract-Based Equivalence Verification

For a comparison to be valid, at a minimum match:

~~~text
Same datasource/backend + tenant
Same final PromQL
Same query type: Instant or Range
Same evaluation T or start/end/step
Same time resolution / lookback behavior
Same result series labels
Same data processing rule
Same output unit / value mapping
~~~

When all of these match, **numeric PromQL results** should align, barring late-arriving data, caching, consistency/replica dedup, version quirks, or floating-point rounding. Visual display on the panel can still differ due to formatting.

## 2. Lock Time Before Comparing

### 2.1. Never Use Two Independent "now"s

Suppose a panel loads at 12:00:20, while an engineer copies the PromQL into a Prometheus tab and runs it at 12:01:07. If traffic shifts every 15 seconds, differing values are expected.

Switch the **time picker from relative to absolute** on both sides. For instance, use a fixed window:

~~~text
Dashboard absolute from: 2025-01-01T11:55:00Z
Dashboard absolute to:   2025-01-01T12:05:00Z
Time zone:               UTC
~~~

These timestamps are **illustrative data**, not the current time. In a real lab, choose timestamps within retention. Record both UTC and any user-visible offset.

### 2.2. UTC and Vietnam Time

An incident at **19:00 Vietnam time (UTC+07:00)** on 2025-01-01 equals:

~~~text
2025-01-01T19:00:00+07:00
2025-01-01T12:00:00Z
Unix seconds = 1735732800
~~~

In the API, `time` accepts RFC3339 or Unix seconds. When passing RFC3339 with a **`+`** sign, URL-encode it properly so it is not decoded into a space.

**Merely switching display timezone** from UTC to Asia/Ho_Chi_Minh **does not shift the underlying data epochs**. However, entering **19:00** without a timezone and having a tool interpret it as UTC shifts the query by seven hours.

### 2.3. Panel Time Can Differ from Dashboard Time

Even with a fixed dashboard range, an individual panel may configure:

- **Relative time override**: e.g., always view last 1h rather than the full dashboard span where supported.
- **Time shift**: e.g., compare data from 1 day earlier.
- **Panel query options / Min step**: can align actual evaluation marks to step.
- **Refresh interval**: with relative time, "now" advances on every refresh.

**Never deduce a panel's T solely from the dashboard time picker.** Open Query/JSON in inspector to verify actual timestamps. Depending on version and panel type, override behavior under absolute dashboard ranges varies; treat the **actual executed request** as truth.

### 2.4. Step Alignment Can Shift Start and End

Grafana's Prometheus datasource typically aligns **start/end** to step for consistent ticks and better caching. For a 60-second range step:

~~~text
User-selected span: 12:00:17 -> 12:10:49
Aligned range timestamps might be: 12:00:00, 12:01:00, ... 12:10:00
~~~

This example illustrates step alignment; exact start/end depend on settings and datasource. **Never assume last datapoint = the right edge picked by the user.**

If a manual check runs an instant query at **12:10:49**, it can differ from the last point of a range query at **12:10:00** despite identical PromQL. To compare accurately, query **12:10:00** or align evaluation timestamps explicitly.

### 2.5. Evaluation Time Differs from Raw Sample Timestamp

An instant vector selector:

~~~promql
up{job="checkout"}
~~~

at T=12:02:00 may pick a raw sample scraped at **12:01:45** (if still valid within lookback). The JSON result carries the evaluation timestamp **T**, not the source scrape timestamp.

To inspect sample age:

~~~promql
timestamp(up{job="checkout"})
~~~

and:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

**`time()`** is evaluation time T; **`timestamp(metric)`** returns the source sample timestamp selected. If a series went stale, it disappears from both expressions; cross-check target inventory too.

### 2.6. Keep a Minimal "Time Log"

In every verification check, record:

~~~text
User-selected range + timezone
Panel override/time shift if any
Actual executed start, end, step or instant time
Data source UID and actual backend
PromQL after Grafana variable interpolation
Wall-clock time when comparison ran
Scrape interval and rule evaluation interval if applicable
~~~

This log makes discrepancies reproducible instead of arguing "opening the dashboard together should show the same number".

## 3. Query Inspector: Capturing the Query Grafana Actually Ran

### 3.1. Finding Inspector in the Right Place

Depending on Grafana version and user permissions:

- From a dashboard panel menu, open **Inspect** or **Inspect → Query**.
- Inside panel edit mode, click **Query inspector** below the query editor.
- In **Explore**, run a query and open **Query inspector**.

Button/menu names vary across versions, plugins, and edit permissions. You do not need Prometheus config permissions to **view** inspector if your org allows query inspection.

### 3.2. Inspector Tabs and Data Areas

| Common Area | Purpose | Caution |
|---|---|---|
| **Query** | Inspect actual sent request, PromQL, timestamps, step, and response if shown | Requests may go through Grafana proxy rather than directly to Prometheus URL |
| **Data** | Inspect Grafana data frames/series and values | May reflect transformations already applied; check before/after transformation and formatting |
| **Stats** | View query duration, row count/response size, and available stats | Latency does not equal server CPU |
| **JSON** | View panel JSON, data frame JSON, and display config | Not always the raw Prometheus API response |
| **Errors/notices** | View datasource and Grafana errors/notices | Some tabs appear only when messages exist |

In current Grafana versions, the **Data tab may show post-transformation data**; field overrides and value mappings are generally not applied in the same way by default. Therefore, when you need the **raw server response**, prioritize **Query request/response** and **pre-transformation** views rather than blindly calling the Data table "raw Prometheus".

### 3.3. Query Tab Recording Procedure

1. Switch the dashboard to an **absolute time range**.
2. Pin **template variables**: environment, service, cluster, route, data source.
3. Open the panel and record Prometheus query **type**: **Range**, **Instant**, or **Both**.
4. Open Query inspector, select **Query**, and refresh once cleanly.
5. Copy the **interpolated PromQL**; never copy raw templates still containing **$__rate_interval**.
6. Record **start/end/step** (range) or **time** (instant), noting Unix seconds vs. milliseconds at each layer.
7. Record datasource UID and request target/tenant where permitted.
8. Inspect raw response and any warnings/errors (if surfaced by inspector).
9. Record Data tab values and list transformations/field options separately.
10. Never share request JSON containing tokens or sensitive labels; redact before sharing with other teams.

### 3.4. Distinguishing Range, Instant, and Both

The Grafana Prometheus query editor supports three types:

| Type | Meaning | Typical Output |
|---|---|---|
| **Range** | Runs PromQL repeatedly across start→end by step | Matrix / time series |
| **Instant** | Evaluates PromQL once at the panel's target mark (usually range end) | One sample per series |
| **Both** | Runs both Range and Instant for the expression | Can produce two datasets/requests |

When a panel uses Type **Both**, verify **which query refId and response** the visualization or expression actually consumes. **Never compare a Prometheus Instant query against the Mean of a Range query in Grafana** and call it a data bug.

### 3.5. Data Tab: Separating PromQL Values from Transformed Values

Suppose inspector Data shows:

~~~text
Time                    Error ratio
2025-01-01T12:00:00Z     0.10
2025-01-01T12:01:00Z     0.05
2025-01-01T12:02:00Z     0.20
~~~

If a Stat panel shows **11.67%**, it is likely taking **Mean** of those three points rather than Last=20%. Yet if inspector Data already passed through a **Reduce/Calculate** transformation, table numbers may no longer match raw PromQL outputs 1:1.

Inspect the **Transformations** list and temporarily disable them **in a cloned panel/lab** (or toggle before/after if supported); never modify someone else's live production dashboard just to test.

### 3.6. When Query Tab Shows a Grafana Proxy Request

Many Grafana deployments route queries through Grafana's backend proxy API rather than calling **http://prometheus:9090/api/v1/query_range** directly from the browser. Request JSON may include query model metadata, refId, datasource UID, intervalMs, and related fields.

To cross-check in Prometheus, **extract the resolved PromQL and execution timestamps** and query the **same Prometheus-compatible backend behind that datasource** via an authorized method. Never assume the frontend **/api/ds/query** payload matches `/api/v1/query_range` verbatim or that your terminal shares Grafana's tenant/auth permissions.

### 3.7. Pick Strong-Enough Evidence for the Question

Choose per objective:

- **What did Grafana ask?** Query tab and panel query JSON.
- **What did the backend return?** Response in Query inspector or direct API call with matching parameters.
- **What did Grafana transform?** Transformations, Expressions, and pre/post Data views.
- **What did the viewer see?** Stat calculation, field units, value mappings, overrides, thresholds, legend/stacking.

No single panel screenshot proves all four layers match.

## 4. `$__interval`, `$__rate_interval`, Min Step, and Resolution

### 4.1. Identical Editor PromQL Can Become Two Different Queries

Grafana provides built-in variables:

| Variable | Meaning | Typical Use |
|---|---|---|
| **$__interval** | Interval derived by Grafana from time range and panel width/resolution, bounded by min step | Grouping window for some queries or approximate spacing between points |
| **$__interval_ms** | $__interval in milliseconds | Calculations needing ms units |
| **$__range** | Duration of the entire time range | Analyzing metrics over the selected span |
| **$__range_s** | Range length in seconds | Range-selector math where appropriate |
| **$__range_ms** | Range length in milliseconds | Expressions needing ms units |
| **$__rate_interval** | Window tailored for **rate/increase** on Prometheus data sources | `rate(counter[$__rate_interval])` |

Example in editor:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[$__rate_interval])
)
~~~

Across two dashboards differing in **time span, panel width, Max data points, or Min step**, Grafana may emit **rate(...[1m])** on one panel and **rate(...[5m])** on the other. Because Counter samples come from different windows, results at the same T can differ **without any Prometheus bug**.

### 4.2. Grafana's `$__rate_interval` Formula

Per current Grafana Prometheus datasource documentation:

\[
\text{\$__rate_interval} =
\max(\text{\$__interval} + s,\;4s)
\]

where **s** is the scrape interval Grafana uses for the macro: preferring query-level **Min step** if configured, otherwise falling back to **Scrape interval** in datasource settings.

Example **s=15s** and `$__interval=30s`:

~~~text
$__rate_interval = max(30+15, 4×15)
                 = max(45,60)
                 = 60 seconds = 1m
~~~

Example **s=30s** and `$__interval=60s`:

~~~text
$__rate_interval = max(60+30, 4×30)
                 = max(90,120)
                 = 120 seconds = 2m
~~~

The factor of 4 ensures the window usually captures enough samples under steady scraping. **It cannot guarantee enough samples if a target misses scrapes, goes stale, or the datasource specifies the wrong interval**.

### 4.3. When Grafana Has the Wrong Scrape Interval Configured

Suppose Prometheus actually scrapes every **60 seconds**, while the Grafana datasource still defaults to **15 seconds**:

~~~text
Grafana assumes s=15s
$__interval=15s
$__rate_interval=max(15+15,4×15)=60s
~~~

A **[1m]** window over 60-second scrapes often catches only one sample at certain timestamps due to boundaries and jitter, causing **rate() to return empty**.

Once `s=60s` is set properly:

~~~text
$__rate_interval=max(15+60,4×60)=240s = 4m
~~~

`rate` captures enough samples and stabilizes. Still, widening the window to 4m does not resurrect lost samples.

**How to verify:** check **Query inspector** to see the final interval actually sent; compare against the Prometheus target's scrape interval and datasource settings. Never inspect only the editor macro.

### 4.4. Min Step and Panel Min Interval Are Not Identical

Grafana has several interval controls:

- **Min step** in the Prometheus query editor: lower bound on query step and overrides `s` in `$__rate_interval` per datasource documentation.
- **Panel Min interval / Query options**: constrains resolution or `$__interval`, without necessarily altering `s` in the same way.
- **Max data points**: target cap on panel points; Grafana derives interval/step from range and display width.
- **Datasource scrape interval**: declared scrape cadence used for macro expansion; must match real metrics.

Never treat **step**, **scrape interval**, **rate window**, and **rule evaluation interval** as the same quantity. They interact, yet serve distinct roles.

### 4.5. Width and Max Data Points Can Change Queries When Panels Resize

Opening the same dashboard on a wide monitor vs. a narrow laptop yields different `$__interval` values. If PromQL uses **$__rate_interval**, **the rate window also shifts**, changing short-term numbers.

For instance:

~~~text
Panel A: $__interval = 15s, s=15s -> $__rate_interval = 1m
Panel B: $__interval = 4m, s=15s -> $__rate_interval = 4m15s
~~~

At identical T and on the identical Counter, a 1m rate tracks sharp swings while a 4m15s rate smooths longer. Accurate verification requires copying the **interpolated rate window** and watching for resize-induced window shifts.

### 4.6. Do Not Substitute `$__interval` for `$__rate_interval` Blindly

~~~promql
rate(http_requests_total[$__interval])
~~~

can expand to **rate(...[15s])** on a 15-second scrape. A 15-second window frequently lacks two samples for **rate()** to compute a value.

Grafana documentation recommends **$__rate_interval** for **rate()** and **increase()** in Prometheus panels. If you need a **fixed SLI window** matching a recording/alert rule like **rate(...[5m])**, keep it fixed deliberately and document it rather than swapping macros just to make two numbers match.

### 4.7. Macros Exist Only Inside Grafana

This query cannot run verbatim in the Prometheus built-in UI:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

Prometheus knows nothing about Grafana's **$__rate_interval**. To reproduce via API, substitute the duration recorded in inspector, e.g.:

~~~promql
sum(rate(http_requests_total[1m]))
~~~

Likewise, custom variables like **$environment** or **$service** must be replaced by actual label matchers. Running un-interpolated templates and hitting syntax errors or "no data" proves nothing against the source panel.

### 4.8. Endpoint Calculations Still Depend on Step

Even with a fixed `[5m]` rate window, a Range query ending at **12:00** vs. an Instant query at **12:00:45** reads two shifted five-minute windows:

~~~text
Range last T = 12:00:00 -> reads Counter in (11:55:00,12:00:00]
Instant T    = 12:00:45 -> reads Counter in (11:55:45,12:00:45]
~~~

Differences can come from real traffic or resets inside those final 45 seconds, not from macros. Thus **matching PromQL at mismatched evaluation timestamps is still not the same test**.

## 5. Re-Running Queries via the Prometheus HTTP API at Exact Timestamps

### 5.1. Pick the Matching Endpoint for the Query Type

| Grafana Query Type | Equivalent Prometheus HTTP API | Time Parameters |
|---|---|---|
| Instant | **GET/POST /api/v1/query** | **time=T** |
| Range | **GET/POST /api/v1/query_range** | **start, end, step** |
| Both | May need to run both | **time** and **start/end/step** |

These endpoints return PromQL results **before Grafana transformations and field options**. If Grafana sits in front of Mimir, Thanos, or another compatible backend, hit that backend's API with valid credentials—never treat an arbitrary local Prometheus as equivalent.

### 5.2. Instant Example at Fixed T

Suppose inspector shows:

~~~text
Backend: http://localhost:9090 (lab only)
Type: Instant
PromQL: sum(rate(http_requests_total{job="checkout"}[5m]))
Evaluation T: 2025-01-01T12:02:00Z
~~~

Equivalent request:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'time=2025-01-01T12:02:00Z'
~~~

**Inspect `data.resultType` and `data.result`**, not merely HTTP 200. If empty because your lab holds no 2025 history, pick a T inside retention and update both Grafana and `curl` to that T.

### 5.3. Range Example Over Three 60-Second Steps

Inspector shows:

~~~text
Type: Range
start = 2025-01-01T12:00:00Z
end   = 2025-01-01T12:02:00Z
step  = 1m
query = sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

Send:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2025-01-01T12:00:00Z' \
  --data-urlencode 'end=2025-01-01T12:02:00Z' \
  --data-urlencode 'step=1m'
~~~

Evaluates at 12:00, 12:01, and 12:02 when bounds align cleanly. **Do not reproduce a Range query with an Instant query at wall-clock now**, which yields only one unrelated point.

### 5.4. Equivalent Timestamps in Unix Seconds

The timestamps above:

~~~text
2025-01-01T12:00:00Z = 1735732800
2025-01-01T12:01:00Z = 1735732860
2025-01-01T12:02:00Z = 1735732920
~~~

Equivalent Range query:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=1735732800' \
  --data-urlencode 'end=1735732920' \
  --data-urlencode 'step=60'
~~~

Prometheus APIs generally expect Unix timestamps **in seconds**, whereas some Grafana JSON fields use **milliseconds** like **intervalMs** or epoch milliseconds. Never paste `1735732920000` into Prometheus `end` without dividing by 1000.

### 5.5. Reading Float Vector JSON Output

If an Instant query at T=1735732920 returns:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1735732920, "5"]
      }
    ]
  }
}
~~~

then **5** is the evaluated value of **sum(rate(...))** at T (requests/second). **value[0]** is the evaluation timestamp of the result, not proof that the raw Counter was scraped on that exact second.

If the query has **group by(service)**, **metric** contains `service` and any other surviving labels. Never discard labels on paper when comparing responses; series identity matters.

### 5.6. Reading Range Matrix JSON Output

For the three-step Range query, illustrative output:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1735732800, "5"],
          [1735732860, "8"],
          [1735732920, "12"]
        ]
      }
    ]
  }
}
~~~

Data only illustrates the format. With the exact same expression, a Stat panel taking **Mean** over those three points shows **8.33 requests/s**, not **12 requests/s** as Instant at the final T returns.

Also do not expect the **Data inspector** to show raw matrix JSON verbatim: Grafana converts results into data frames and may run transformations; use raw query responses and inspect every layer.

### 5.7. Limits and Warnings Must Match

Parameters such as **limit, timeout, and lookback_delta** affect responses, especially for sparse selectors. When Grafana/backend settings differ from your terminal:

- Different **lookback_delta** → different active series count.
- Different **limit** → response series truncated.
- Different **timeout** → one errors while the other succeeds.
- Different **query backend dedup** → differing series or values.
- Different **headers/tenant context** → querying an entirely different dataset.

**HTTP 200 / `status=success`** does not guarantee every expected series appeared. Read **warnings**, **infos**, and `resultType` when present; distinguish **empty vector** from a zero sample.

### 5.8. Does Your Terminal Have Backend Access?

A dashboard datasource runs via Grafana's backend with stored authentication and tenant headers; a developer's terminal might:

- Not reach internal hosts.
- Lack TLS client certificates or API tokens.
- Hit a gateway defaulting to a different tenant.
- Hit a single Prometheus replica lacking HA deduplication present behind Grafana.

If you cannot query the exact backend directly, **rely on authorized inspector query/response captures** and document the scope limitation rather than "proving Grafana wrong" from an unrelated endpoint. Never bypass access controls to reconcile numbers.

## 6. Locating the Discrepancy: Raw Series, PromQL, or Grafana

### 6.1. Check One Layer at a Time

A step-by-step isolation flow:

~~~mermaid
flowchart TD
  A["Panel displays unexpected number"] --> B["Lock T + datasource + variables"]
  B --> C["Capture resolved query and request in inspector"]
  C --> D["Re-run API with matching T / start,end,step"]
  D --> E{"Does raw API match inspector response?"}
  E -->|No| F["Check backend, tenant, HA, lag, cache, and params"]
  E -->|Yes| G{"Does pre-transformation data frame match?"}
  G -->|No| H["Check format, data type, response conversion"]
  G -->|Yes| I{"Does post-transformation data match?"}
  I -->|No| J["Check join/filter/calculate/reduce/expressions"]
  I -->|Yes| K["Check unit, mapping, threshold, stacking, display"]
~~~

Do not skip intermediate steps. If the API response and pre-transformation data frame already match, there is no reason to rewrite histogram buckets or scrape configs just because a Stat tile shows the wrong percentage.

### 6.2. Inspect Raw Inputs Before Aggregation

Suppose a panel runs:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

When output looks wrong, peel back each layer:

~~~promql
http_requests_total{
  job="checkout",
  environment="production"
}
~~~

~~~promql
rate(http_requests_total{
  job="checkout",
  environment="production"
}[5m])
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

Run all three at the **exact same T**. Inspect **Counter resets**, labels, missing series, and group counts after summing. Never compare a cumulative raw Counter since process start against a **per-second rate** and claim the panel used the wrong unit.

### 6.3. Output Labels Are Part of Verification

Two queries:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

~~~promql
sum by (service, environment, cluster) (
  rate(http_requests_total[5m])
)
~~~

produce totally different numbers: the first can merge production and staging or multiple clusters. You cannot reconcile the same business metric across mismatched grouping labels.

If Grafana's **$environment** selects multiple values while `curl` filters only `production`, the populations differ. Compare raw labelsets and resolved selectors from inspector.

### 6.4. When Numerator and Denominator Series Do Not Match

A clean per-service error ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

If numerator and denominator lack matching series, vector division yields **no series** rather than 0. Adding **or vector(0)** in PromQL or mapping missing data to "0%" in Grafana hides telemetry loss.

To diagnose, run numerator and denominator separately and inspect service groups and label identities. If error counters are absent under zero errors, implement intentional zero-handling per instrumentation/SLO policy rather than filling zero for every missing case.

### 6.5. Counter Resets and Window Sensitivity

An expression:

~~~promql
rate(http_requests_total[1m])
~~~

and:

~~~promql
rate(http_requests_total[5m])
~~~

respond differently to traffic bursts and restarts. At identical T, **different windows** are expected to produce different values. Use the exact macro window from the request rather than swapping `[1m]` for `[5m]` because it looks "smoother".

**Apply `rate` before `sum`** so Prometheus detects resets per Counter series:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

Never sum raw Counters across instances first and take a subquery rate over the sum if that masks per-instance resets.

### 6.6. Zero, Null, NaN, and "No data" Have Different Meanings

| State | Data-Layer Meaning | Possible Panel Display |
|---|---|---|
| Float sample **0** | Sample exists, value=0 | `0`, `0%`, or "Healthy" if mapped |
| **Empty vector** | No matching series at T | `No data` or placeholder |
| **NaN** | Non-finite value, e.g., 0/0 | `NaN`, `No value`, or filtered out |
| **+Inf/-Inf** | Infinite value, e.g., nonzero / 0 | `Inf`, formatted specially |
| **Null in data frame** | Missing point after alignment/join/transform | Gap, connected line, or Last not null |
| **Stale Prometheus series** | No valid sample left for instant selector | Absent from result |

A panel setting **No value = 0** changes only how missing values render—it **never modifies raw Prometheus data**. For SLO audits, missing data should trigger telemetry alerts rather than displaying 0%.

### 6.7. Floating-Point Precision When Comparing Numbers

PromQL computes IEEE floating-point numbers. You may observe:

~~~text
API value = 0.1999999998
Grafana formatted = 20.0%
~~~

This is merely floating-point representation plus display rounding. In automated comparisons, apply appropriate **absolute and relative tolerances**; for 0–1 ratios, a tolerance near `1e-6` is typical unless stricter precision is required.

Never use a huge tolerance to wave away 10% vs. 20%; that signals mismatched labels, windows, missing data, or transformations.

### 6.8. Isolate Causes by Changing One Variable at a Time

A verifiable strategy:

1. Fix T and datasource; capture raw PromQL in inspector.
2. If API results diverge, verify exact request, tenant headers, and HA dedup.
3. If API matches, inspect pre-transform series/labels and data frames.
4. Disable transformations one by one **on a panel clone** to spot which step changes values.
5. If post-transform data matches, inspect units, legends, thresholds, and overrides.
6. Only after pinpointing the broken layer should you edit the query, datasource, or monitoring config.

Avoid changing rate window, selector, and unit simultaneously—you will not know which change fixed the mismatch.

## 7. Transformations, Reduce, and Field Options: Same Data, Different Displayed Number

### 7.1. Three Datasets to Keep Separate

A panel involves three distinct datasets:

1. **Query result:** samples returned by the Prometheus API with timestamps and labels.
2. **Data frame after Transformations/Expressions:** result of joins, filters, reduces, calculations, and field organization.
3. **Displayed value:** value extracted by the visualization and formatted via units, decimals, mappings, thresholds, and overrides.

Verification asks not only "did Prometheus return 0.2?", but also "which field did Grafana pick **0.2** from, at **which timestamp**, and was it **computed** or merely **rescaled**?".

### 7.2. Stat: Last vs. Mean

Suppose PromQL returns one series across timestamps:

| UTC Time | Error Ratio (0–1) |
|---|---:|
| 12:00 | 0.10 |
| 12:01 | 0.05 |
| 12:02 | 0.20 |

Different Reduce calculations produce:

| Calculation | 0–1 Value | Display as Percentage (0.0–1.0) |
|---|---:|---:|
| **Last** | 0.20 | **20%** |
| **Mean** | (0.10+0.05+0.20)/3 = 0.116666… | **11.67%** |
| **Min** | 0.05 | **5%** |
| **Max** | 0.20 | **20%** |
| **Sum** | 0.35 | **35%**, yet not the period's request error ratio |

Inspect the Stat panel's **Panel options / Value options** or transformations to see which calculation is active. A **Sum of three per-timestamp fractions** is not the total request ratio unless numerator and denominator are summed with proper traffic weights.

### 7.3. Last vs. Last Not Null Across Data Gaps

Suppose the time series is:

~~~text
12:00  0.10
12:01  0.05
12:02  null
~~~

**Last** (final point including null) returns null/no value, whereas **Last not null** returns **0.05**. Exact behavior depends on frame alignment and reducer settings in your Grafana version/panel; verify the actual calculation rather than guessing from a screenshot.

Setting **No value = 0%** or mapping "No data → Good" tricks viewers into reading telemetry loss as a healthy SLO. That is a presentation bug, not a 0 sample from Prometheus.

### 7.4. Time-Averaged Rates Are Not Total Request Ratios

Suppose two windows carry very different traffic:

~~~text
Window A: 10 requests, 9 fast -> 90% good
Window B: 1000 requests, 990 fast -> 99% good
~~~

Unweighted average of the two fractions:

~~~text
(90% + 99%)/2 = 94.5%
~~~

True request ratio across both windows:

~~~text
(9+990)/(10+1000)=999/1010 ≈ 98.91%
~~~

For a full-period request-based SLO, compute **total good / total requests** across that period. Never use **Reduce Mean** across per-step fractions as a 30-day SLO when traffic fluctuates between steps.

In Prometheus, when a Counter has a matching bucket:

~~~promql
sum(increase(http_request_duration_seconds_bucket{
  le="0.3", environment="production"
}[30d]))
/
sum(increase(http_request_duration_seconds_count{
  environment="production"
}[30d]))
~~~

expresses total good/total over 30 days, assuming sufficient retention, sound instrumentation, proper reset handling, and complete target groups.

### 7.5. Transformations Genuinely Alter Data

Common transformations:

| Transformation | Change | What to Verify |
|---|---|---|
| **Filter data by values** | Drops rows/fields failing a condition | Did it drop 0 or negative samples? |
| **Filter fields by name** | Drops series/fields | Did it drop routes or instances? |
| **Join by field / Join by time** | Merges multiple frames | Do join keys match T and labels? Did it introduce nulls? |
| **Add field from calculation** | Computes ratios, +, −, ×, ÷ across fields | Units, denominator, null behavior |
| **Reduce** | Collapses time series to summary values | Last, Mean, Min, Max, Total differ |
| **Group by** | Aggregates rows by field | Did it merge clusters or tenants? |
| **Organize fields** | Renames, hides, reorders fields | Do viewers see the right series? |
| **Labels to fields** | Converts labels into columns | Which labels became keys? |

If inspector Data already displays **post-transformation** frames, toggle before/after mode (if supported) or check raw responses in the Query tab. Transformed frames alone cannot prove what Prometheus returned.

### 7.6. Joining Two Queries Can Corrupt Ratios

Suppose Query A returns errors by service and instance:

~~~promql
sum by (service, instance) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
~~~

Query B returns all requests:

~~~promql
sum by (service, instance) (
  rate(http_requests_total[5m])
)
~~~

If Grafana joins only by **service**, multiple instances per service produce non-unique matches. If A and B timestamps drift slightly, `Join by time` introduces nulls or unmatched rows. Grafana-layer division can behave differently from PromQL division with explicit `on(service,instance)`.

To verify, compare **both labels and timestamps** of A and B independently, inspect Grafana's join/Calculate step, and check against semantically explicit PromQL:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

This yields the error ratio across **all requests in the service**, not an unweighted mean of per-instance ratios.

### 7.7. Grafana Expressions Differ from the PromQL Engine

A Grafana Math expression like **`$A / $B`** runs in Grafana's expression engine with its own version-dependent joining and label rules; never assume it behaves identically to PromQL's **`on/ignoring/group_left`** vector matching.

To verify division:

1. Run A and B independently at the same timestamp.
2. Check labels, series count, and units.
3. Inspect the Math expression and how Grafana matches series.
4. Write an equivalent single PromQL query whenever labels/aggregation permit.
5. Compare numeric outputs **before** field formatting.

When the two layers disagree semantically, document which definition is the canonical SLI and align the panel to that contract.

### 7.8. Field Options Only Format Display — They Never Edit Prometheus

Standard options typically include:

- **Unit**: seconds, milliseconds, bytes, req/s, percent.
- **Decimals**: displayed decimal digits.
- **Display name**: series label on the panel.
- **Min/Max**: gauge/visual bounds or color scale bounds depending on visualization.
- **No value**: text/number displayed when null or empty.
- **Thresholds**: visual colors or threshold markers.
- **Value mappings**: map numbers/ranges/nulls to text and color.

These options **do not alter samples returned by Prometheus**, yet **drastically alter human reading**. For example, setting Unit = "bytes" when PromQL already divided to MiB makes Grafana rescale it a second time.

### 7.9. Percent 0–1 vs. Percent 0–100

A ratio:

~~~promql
sum(rate(http_requests_total{status_class="5xx"}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

returns **0.20** for 20% errors. Two valid ways to display it:

| PromQL Output | Grafana Unit | Displayed |
|---:|---|---:|
| **0.20** | Percent (0.0–1.0) | **20%** |
| **20** (multiplied by 100) | Percent (0–100) | **20%** |

With output `0.20` and Percent (0–100), the panel displays **0.2%**. With output `20` and Percent (0.0–1.0), it displays **2,000%**.

Always inspect raw inspector values and record unit/scale **before comparing formatted displays**.

### 7.10. Value Mappings and Overrides Can Mask Numbers

Suppose a panel defines:

~~~text
0      -> "OK"
1      -> "FAIL"
null   -> "No signal"
~~~

If the underlying field is **`up`**, mapping `1` to FAIL inverts scrape health semantics. If the field is error count, mapping `0` to OK makes sense. Mappings cannot be evaluated without the metric definition.

**Field overrides** can also change unit or decimals on just one series even when panel-level Standard options look right. Inspect overrides whenever two similar series format differently.

### 7.11. Legends and Stacking Change Visual Perception

Suppose a panel receives:

~~~text
{service="checkout",cluster="vn-a"} = 5 req/s
{service="checkout",cluster="vn-b"} = 8 req/s
~~~

If the legend shows only **{{service}}**, both lines read `checkout` and viewers mistake them for one series. Use **{{cluster}}/{{service}}** when disambiguation is needed.

Stacking adds series vertically to show total height; **100% normalized stacking** plots relative share. Both make a panel look like a sum or percentage while raw PromQL still returns 5 and 8.

To check individual raw series values, temporarily disable stacking **on a panel clone** or inspect raw values and labels in tabular form.

### 7.12. Check Transformation Ordering

Multiple transformations run sequentially. For example:

~~~text
A: rate errors
B: rate requests
-> Join by service/time
-> Filter out null rows
-> Add field error_ratio=A/B
-> Reduce Mean
-> Unit Percent
~~~

If **Filter out null** runs before missing-series checks, the panel silently drops minutes where telemetry vanished. If **Reduce Mean** runs last, it computes the mean across surviving timestamps rather than overall error ratio across all requests.

When debugging, disable transformations one by one **in a cloned dashboard/panel** and record values at each step to locate where divergence begins.

## 8. Quantitative Walkthrough: Panel Shows 11.67% While Instant Shows 20%

### 8.1. Assumed Computed PromQL Data

A production `checkout` service has error ratios across evaluation marks:

| T (UTC) | All Requests/s | 5xx/s | Error Ratio |
|---|---:|---:|---:|
| 2025-01-01 12:00:00 | 5 | 0.50 | **0.10 = 10%** |
| 2025-01-01 12:01:00 | 5 | 0.25 | **0.05 = 5%** |
| 2025-01-01 12:02:00 | 5 | 1.00 | **0.20 = 20%** |

These rates are **assumed outputs of Counter `rate` evaluations** at each T, not raw Counter samples or live Prometheus data. They model fluctuating error rates over time.

Standard PromQL for this scope:

~~~promql
sum(
  rate(http_requests_total{
    job="checkout",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

### 8.2. How Grafana's Range Query Sees Three Points

Illustrative Query inspector capture:

~~~text
type  = Range
start = 1735732800
end   = 1735732920
step  = 60
query = (resolved expression from 8.1)
~~~

Illustrative raw Prometheus matrix response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {},
        "values": [
          [1735732800, "0.1"],
          [1735732860, "0.05"],
          [1735732920, "0.2"]
        ]
      }
    ]
  }
}
~~~

### 8.3. Why Can the Panel Show 11.67%?

If the Stat panel takes **Mean** over those three points:

\[
\text{Mean}=\frac{0{.}10+0{.}05+0{.}20}{3}
=\frac{0{.}35}{3}
\approx0{.}1166667
\]

With Grafana unit **Percent (0.0–1.0)**, the panel renders roughly **11.67%**.

With **Last** on the same series, it renders **20%**.

With **Max**, it also renders **20%**, though with different semantics: the maximum over the range, not necessarily the final timestamp in general datasets.

### 8.4. Why Does an Instant Query Return 20%?

Call:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total{job="checkout",environment="production",status_class="5xx"}[5m]))/sum(rate(http_requests_total{job="checkout",environment="production"}[5m]))' \
  --data-urlencode 'time=1735732920'
~~~

With the assumed data, the result is:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {"metric": {}, "value": [1735732920, "0.2"]}
    ]
  }
}
~~~

It matches Range's **Last** point at identical final T, not **Mean**. Thus the difference comes from **how the panel defines its summary metric**, not a Prometheus bug.

### 8.5. A Sounder Comparison Method

If the panel's intent is "error ratio at range end", compare **Instant API at final T** against Range's **Last** (when timestamps match and no nulls occur). If the intent is "unweighted average of three sampled ratios", keep Grafana **Mean** and compare against the hand mean of those exact three returned points—not against Instant at the end.

If the intent is **overall error ratio across all requests in the span**, sampled time series ratios alone cannot supply traffic-weighted totals; query **numerator and denominator counts/`increase`s** over the business window directly.

### 8.6. Even with Fixed Interval, Mean Can Depend on Panel Width

With **step=1m**, three points arrive (`0.1, 0.05, 0.2`) → Mean `11.67%`.

If resizing the panel or raising Min step causes the range query to return only two points, Mean runs over **those two points**, changing the displayed number even though underlying data never changed. Therefore, never use Mean of resolution-dependent points as a canonical SLO ratio.

When you need a number independent of pixel width, compute it directly in PromQL (e.g., ratio of numerator/denominator `increase` over a fixed window) or a properly traffic-weighted integral.

### 8.7. Another Scenario: Two Instances Averaged Wrongly

At a single timestamp T, suppose:

| Instance | Requests/s | 5xx/s | Individual Ratio |
|---|---:|---:|---:|
| checkout-a | 4 | 0.2 | **5%** |
| checkout-b | 1 | 0.3 | **30%** |

Unweighted mean of the two ratios:

~~~text
(5% + 30%)/2 = 17.5%
~~~

True error ratio across all requests:

~~~text
(0.2+0.3)/(4+1) = 0.5/5 = 0.10 = 10%
~~~

If a panel plots one series per instance and Stat computes Mean "across series", it shows **17.5%**; PromQL summing numerator and denominator separately returns **10%**. Decide which aggregation answers your business SLI instead of treating both as the same error rate.

### 8.8. Summary of Why Four Different Numbers Appeared

| Displayed Number | Calculation Source | Meaning |
|---|---|---|
| **20%** | Instant at 12:02 or Range Last | 5m ratio at final T |
| **11.67%** | Mean of three sampled ratios (12:00–12:02) | Unweighted average of three timestamps |
| **17.5%** | Mean of two instance ratios (5% and 30%) | Unweighted average across instances |
| **10%** | Sum(error rates)/sum(total rates) across instances a & b | Traffic-weighted ratio across all requests |

None of these numbers can be declared "the one true value" without stating **the question, the dataset, T, and the computing layer**.

## 9. Scenarios Causing Divergence Even When Queries Look Alike

### 9.1. Different Label Sets After Interpolation

Editor shows:

~~~promql
http_requests_total{
  service=~"$service",
  environment="$env"
}
~~~

Sometimes **$service** selects `checkout`; other times it selects `checkout` and `payments`. If Query inspector records:

~~~promql
service=~"checkout|payments"
~~~

while the terminal runs:

~~~promql
service="checkout"
~~~

the populations differ, so diverging results are normal.

With multi-select variables, Grafana uses regex matching; inspect interpolated values and escaping. Never replace **`=~`** with **`=`** when reproducing multi-value queries.

### 9.2. Duration Unit Mistakes: Seconds vs. Milliseconds

PromQL:

~~~promql
http_request_duration_seconds_sum
/
http_request_duration_seconds_count
~~~

returns average duration in **seconds** if instrumented properly. An API value of **0.25** equals **250 ms**.

Choosing unit **milliseconds** on a raw `0.25` without multiplying by 1000 does not convert seconds into 250 ms—unit formatters assume input values are already in the selected unit. Either select **seconds** (letting Grafana auto-scale to ms when supported) or **multiply by 1000 in PromQL** and select **milliseconds**. Always check raw values and actual plugin scaling.

### 9.3. Counter Not Rated Before Summing

Correct:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Computing `rate` per series first allows Prometheus to handle individual instance resets. Summing raw Counters first and taking a subquery rate over the sum produces false spikes on restarts. If Grafana and your terminal run different formulas, comparing numbers is meaningless.

### 9.4. Histogram p95, Classic Buckets, and the `le` Label

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

For **classic histograms**, keep **`le`** so `histogram_quantile` reconstructs the distribution. Dropping `le` in the panel while keeping it in the terminal breaks semantic equivalence. Similarly, Grafana Time series/Heatmap panels with **Format: Heatmap** transform cumulative buckets for display; cell color density does not equal raw cumulative bucket Counter values.

### 9.5. Recording Rules Have Their Own Evaluation Interval

~~~promql
service:http_requests:rate5m
~~~

is a precomputed value written on each rule evaluation. A raw query:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

at a T falling between two rule evaluations can differ because the recorded selector picks an older sample within lookback. To compare strictly, evaluate raw PromQL at the **exact timestamp the recorded sample was written**, or document the acceptable cadence offset in dashboards.

### 9.6. Missing Series Formatted as "0" Hides Outages

When a target leaves discovery, its metrics vanish and instant selectors return empty. Setting **No value = 0** displays 0; mapping 0 to "Healthy" makes the system look green.

Never treat **value mappings or null fills** as Prometheus evidence. For mandatory metrics, monitor **`up`**, inventory, and dedicated missing-metric alerts.

### 9.7. HA Dedup, Federation, and Remote Write Lag

A Grafana datasource querying a central Prometheus-compatible backend may use HA deduplication and external labels, whereas your terminal queries a single local Prometheus replica:

- Local may see only a subset of clusters.
- Remote may span multiple clusters with labels added via remote write.
- Without HA dedup, summing replicas can double-count Counter rates.
- Under remote-write lag, recent samples at T may not have reached remote storage yet.
- Query frontend caches may serve cached snapshots while local queries read fresh TSDB.

Always check **backend, tenant, headers, HA configuration, query cache, and ingest lag** before claiming Grafana miscalculated.

### 9.8. Exemplars and Annotations

Exemplars add trace markers on graphs without changing series sample values. When Query inspector shows warnings/infos or extra plugin requests (such as exemplar queries), do not mistake exemplar payloads for main series samples.

In current Grafana, **Exemplars** do not support Instant query types like Range. Differences in overlay markers never prove a PromQL math difference.

### 9.9. Time Comparison or Time Shift

Recent Grafana versions feature **panel time settings / time comparison** showing current data alongside an earlier period. When comparing "this week" vs. "last week", two datasets with distinct source timestamps appear on the same axis for visual comparison.

Always verify **which source timeframe each line queries**, rather than assuming every series in one panel shares a single raw time window. UI controls vary by Grafana version and edition; Query inspector remains the ground truth for executed requests.

## 10. Runbook: Grafana Panel Differs from Underlying Data

### 10.1. Symptom Matrix

| Symptom | Likely Cause | First Evidence to Check |
|---|---|---|
| Stat panel 11.67% while instant is 20% | Stat Mean vs. Instant Last | Stat calculation, query Type |
| Value changes on every refresh | Relative "now" | Pin absolute time and inspect request |
| Two panels with same editor PromQL differ | Variables or `$__rate_interval`/step | Query inspector on both panels |
| Grafana No data while terminal has data | Different datasource, tenant, or time | UID, labels, and resolved PromQL |
| Local empty, remote has data | Federation or different backend | External labels, HA dedup |
| Range Last differs from Instant | Last T aligned to step | Compare evaluation timestamps |
| 0.2 displays as 0.2% | Unit Percent (0–100) | Raw sample and field options |
| 20 displays as 2,000% | Multiplied by 100 with Percent (0–1) | Query and unit |
| Panel shows 0 despite API `result=[]` | No value / mapping / null fill | Raw response, panel options |
| Series disappears after transform | Filter / Join / Reduce | Pre/post data frames |
| Two clusters share legend | Display name omits cluster | Raw labels |
| Resizing panel alters value | `$__interval`/rate window macro | Requests before/after resize |
| Ratio shifts after rollout | Labels, Counter reset, population | Inspect numerator and denominator separately |
| p95 query differs in Prometheus | Missing `le`, rate window, or T | Exact expression |
| Dashboard shifted by 7 hours | UTC vs. UTC+07 | Unix timestamps |
| Query inspector shows warnings/infos | Query engine emitted annotations | Read warnings and infos |
| Range query is slow | Too fine a step, wide scope | Stats, matched series count |

### 10.2. Step 1 — Confirm the Business Question

Example:

~~~text
Metric: http_requests_total
SLI: HTTP 5xx ratio over all HTTP requests
Scope: checkout, production, per cluster
Window: rate(...[5m]) at T
Formula: sum(error rates)/sum(total rates)
Raw unit: 0–1; display: %
~~~

If the panel intentionally plots **average of per-step ratios**, document clearly how it differs from **ratio across all requests in the span**. Lock down the formula meaning before reconciling numbers.

### 10.3. Step 2 — Lock Time and Check Panel Overrides

Set an absolute time range, record UTC offsets, check panel time shifts / time comparisons, and pull **actual start/end/step or instant time** from inspector. In some versions, absolute ranges affect relative panel overrides; treat executed requests as evidence.

### 10.4. Step 3 — Confirm Source and Permissions

Record data source UID, endpoint (where authorized), tenant, environment, cluster, replica labels, and HA dedup behavior. Never treat local Prometheus as equivalent if the dashboard uses Mimir/Thanos/remote backends or another tenant.

### 10.5. Step 4 — Copy the Interpolated PromQL

From Query inspector record:

~~~text
Final PromQL after variables and macros
Query Type: Range, Instant, or Both
Executed time or start/end/step
Datasource / tenant identity
HTTP errors, warnings/infos
~~~

Example:

~~~text
Editor:   rate(http_requests_total[$__rate_interval])
Executed: rate(http_requests_total[4m])
~~~

To reproduce accurately, use **`[4m]`**, never substituting `[5m]` because it looks cleaner.

### 10.6. Step 5 — Call the API at Exact Timestamps

Instant:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2025-01-01T12:02:00Z'
~~~

Range:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=2025-01-01T12:00:00Z' \
  --data-urlencode 'end=2025-01-01T12:02:00Z' \
  --data-urlencode 'step=60'
~~~

Commands use `localhost` for lab setups. If access controls forbid calling the backend directly, rely on authorized inspector requests/responses and note the limitation rather than bypassing authentication.

### 10.7. Step 6 — Match by Labels and Result Timestamps

Example:

~~~text
{service="checkout",cluster="vn-a"} at 1735732920 -> 0.20
{service="checkout",cluster="vn-b"} at 1735732920 -> 0.10
~~~

Compare labelsets, sample values, timestamps, and `resultType`, ignoring array index order. Remember raw scrape timestamps can differ from evaluation result timestamps.

### 10.8. Step 7 — Test PromQL Layer by Layer

If:

~~~promql
sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
~~~

returns surprising values, run at identical T:

~~~promql
http_requests_total{job="checkout"}
~~~

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

~~~promql
sum by (service) (rate(http_requests_total{job="checkout"}[5m]))
~~~

For ratios, check numerator and denominator separately; inspect scope, missing series, Counter resets, and labels.

### 10.9. Step 8 — Inspect Transformations and Calculations

On a cloned panel:

1. Check raw query response and pre-transform data frame.
2. Inspect output after Join, Filter, Calculate, and Reduce in order.
3. Record numbers before field formatting.
4. Confirm whether Stat uses Last, Mean, Min, Max, Last not null, or another calculation.
5. Check each operation against hand math.

If `(0.10 + 0.05 + 0.20) / 3 = 11.67%`, Mean is working properly on the given data—it may mismatch business intent, yet Prometheus is not broken.

### 10.10. Step 9 — Inspect Field Options

Check Percent (0–1)/(0–100), seconds/ms, decimals, No value, mappings, overrides, legends, and stacking. Never edit exporters when PromQL is right and only panel formatting is wrong.

### 10.11. Step 10 — Close the Loop with Evidence

An investigation report should capture:

- Business metric, source metrics, and label scope.
- Datasource/tenant and UTC timeframe.
- Exact PromQL, query Type, time/start/end/step.
- Raw response series/values/timestamps and warnings.
- Data frames/transformations, reducer, and unit.
- First layer where discrepancy appears.
- Minimal fix, post-fix verification, and rollback plan.

Never edit production dashboards outside review workflows; test on a canary or authorized clone.

## 11. Controlled Automated Verification

### 11.1. Inputs to Pin Down

A reproducible comparison script should lock:

~~~text
Datasource and tenant: Grafana's actual backend
Final PromQL: interpolated expression
Query Type: Range or Instant
Time: T or start/end/step in UTC / Unix seconds
Expected labels: series identities
Panel reduction: Last/Mean/Max/...
Display unit: e.g., Percent (0.0–1.0)
~~~

Omitting any of these risks comparing two completely different queries without noticing.

### 11.2. Python Example: Instant Query at Fixed T

This is **illustrative code** for an authorized lab environment and is not executed during lesson authoring:

~~~python
import math
import requests

base_url = "http://localhost:9090"
query = (
    'sum(rate(http_requests_total{job="checkout",'
    'environment="production",status_class="5xx"}[5m]))'
    '/'
    'sum(rate(http_requests_total{job="checkout",'
    'environment="production"}[5m]))'
)
time = "2025-01-01T12:02:00Z"

res = requests.get(
    base_url + "/api/v1/query",
    params={"query": query, "time": time, "timeout": "10s"},
    timeout=12,
)
res.raise_for_status()
body = res.json()

if body.get("status") != "success":
    raise RuntimeError(body.get("error", "query failed"))
if body.get("data", {}).get("resultType") != "vector":
    raise TypeError("Expected vector")

for warning in body.get("warnings", []):
    print("warning:", warning)
for info in body.get("infos", []):
    print("info:", info)

results = body["data"]["result"]
if not results:
    print("NO_DATA")
else:
    for item in results:
        labels = item.get("metric", {})
        if "value" not in item:
            print("Histogram or unsupported sample:", labels)
            continue
        ts, value_text = item["value"]
        value = float(value_text)
        if math.isfinite(value):
            print(labels, ts, value)
        else:
            print(labels, ts, "non-finite", value_text)
~~~

When your lab has no 2025 history, **NO_DATA** is expected. For production verification, copy exact T from inspector and use an authorized datasource/tenant. Never assume local Prometheus matches Grafana's backend.

### 11.3. Python Example: Range Query at `start/end/step`

~~~python
import requests

base = "http://localhost:9090"
query = 'sum(rate(http_requests_total{job="checkout"}[5m]))'

r = requests.get(
    base + "/api/v1/query_range",
    params={
        "query": query,
        "start": 1735732800,
        "end": 1735732920,
        "step": 60,
    },
    timeout=12,
)
r.raise_for_status()

payload = r.json()
if payload.get("status") != "success":
    raise RuntimeError(payload.get("error", "Range query failed"))
if payload["data"]["resultType"] != "matrix":
    raise TypeError("Expected matrix result")

for series in payload["data"]["result"]:
    labels = series.get("metric", {})
    for ts, text_value in series.get("values", []):
        print(labels, ts, float(text_value))
~~~

To compare against Instant at final T, extract the **actual final timestamp** from the Range response and run Instant at that exact timestamp. Never assume the endpoint always returns the exact clock time picked by the user when Grafana aligned steps.

**Limitation:** this script handles only float samples. Native histograms require reading **`histograms`** (matrix) or **`histogram`** (vector). Handle `NaN`/`Inf` explicitly for non-finite values.

### 11.4. Match Results by Labels, Never Array Order

Logical comparison keys should include:

~~~text
Series identity = metric name and all labels remaining after PromQL
Point identity = series identity + evaluation timestamp
Comparison = matching sample type and numeric value within tolerance
~~~

API array order is not a guaranteed contract. If one side lacks `cluster` or has altered `instance` labels from relabeling, check whether they truly represent the same series identity.

### 11.5. Floating-Point Tolerance and Missing-Data States

A float comparison check:

~~~text
abs(a-b) <= abs_tol + rel_tol * max(abs(a),abs(b))
~~~

For instance, `abs_tol=rel_tol=1e-6` illustrates typical tolerance for 0–1 ratios. However:

~~~text
NO_DATA != 0
NaN != 0
+Inf != finite number
different timestamps != same data point
different labels != guaranteed identical metric semantics
~~~

Never widen tolerance to ignore a 20% vs. 11.67% gap; that comes from differing reductions, not rounding.

### 11.6. PowerShell Form POST

~~~powershell
$params = @{
  Uri = 'http://localhost:9090/api/v1/query'
  Method = 'Post'
  ContentType = 'application/x-www-form-urlencoded'
  Body = @{
    query = 'sum(rate(http_requests_total{job="checkout"}[5m]))'
    time = '2025-01-01T12:02:00Z'
  }
}

$response = Invoke-RestMethod @params
$response.status
$response.data.resultType
$response.data.result
~~~

In Windows PowerShell, call **`curl.exe`** if avoiding the `curl` alias. Never put access tokens or sensitive data inside shared scripts.

### 11.7. Protect the Backend During Verification

A wide query scanning hundreds of thousands of series at a 1s step can consume heavy Prometheus CPU and RAM. Always:

- Narrow labels and absolute time ranges.
- Avoid infinite retries on 503/timeout.
- Use query timeouts, client timeouts, and bounded concurrency.
- Avoid hammering the same heavy query thousands of times to verify one point.
- Respect tenant isolation and TLS/auth policies.
- Strip credentials/PII from saved reports.
- Never use a differently privileged endpoint and pretend results are equivalent.

The goal is **verifying data** without taking down the monitoring system itself.

## 12. Lab: Proving Why a Panel Differs from Source Data

### 12.1. Objective and Prerequisites

This lab uses simulated data and requires no changes to live Prometheus. If practicing inside Grafana, use only a **cloned dashboard in a lab or authorized environment**.

Goal: verify six discrepancy patterns—**Mean/Last**, Percent units, mismatched T, mismatched rate windows, missing data, and unweighted traffic aggregation.

### 12.2. Synthetic Dataset A — Three Timestamps

| UTC Timestamp | Requests/s | Errors/s | Error Fraction |
|---|---:|---:|---:|
| 2025-01-01 12:00 | 5 | 0.50 | 0.10 |
| 2025-01-01 12:01 | 5 | 0.25 | 0.05 |
| 2025-01-01 12:02 | 5 | 1.00 | 0.20 |

These rates are already computed over a matching query window, not raw Counter values. Testing against live Prometheus requires metrics with appropriate labels and sample history; do not expect every Prometheus to contain this dataset automatically.

### 12.3. Case A — Stat Mean

Suppose Grafana runs Type **Range**, returns those three points, and Stat calculation is **Mean**.

~~~text
Mean = (0.10 + 0.05 + 0.20)/3
     = 0.116666...
     = 11.67% with Percent (0.0–1.0)
~~~

If the dashboard shows 11.67%, that is the Mean over three points, not the error ratio at final T.

### 12.4. Case B — Stat Last

Keep the same range/PromQL and switch calculation to **Last** in **a cloned panel**:

~~~text
Last = 0.20 = 20%
~~~

If Instant query at **2025-01-01T12:02:00Z** returns 0.20, Last and Instant agree here. If the last point is null or Grafana step-aligned differently, verify the actual last datapoint used.

### 12.5. Case C — Wrong Percent Unit

Raw ratio remains **0.20**, while Unit switches to **Percent (0–100)**.

~~~text
Input value = 0.20
Display     = 0.2%
~~~

To render 20%, choose **Percent (0.0–1.0)**. Or multiply the query by 100 to return 20 and choose **Percent (0–100)**. Wrong units do not mean Prometheus returned the wrong value.

### 12.6. Case D — Instant Query at Wrong Timestamp

If inspector shows Range ended at **12:02**, yet the terminal queries Instant at **12:01**, expected output from the table is **5%**, not 20%.

Lab check:

1. Read the **actual last timestamp** from the matrix result.
2. Run Instant with **`time`** equal to that exact timestamp.
3. Compare values only after timestamps match.
4. Note any remaining difference caused by late data or backend differences.

### 12.7. Case E — Different Rate Window

Editor:

~~~promql
rate(http_requests_total[$__rate_interval])
~~~

Inspector resolved to:

~~~promql
rate(http_requests_total[2m])
~~~

The terminal must not arbitrarily substitute:

~~~promql
rate(http_requests_total[5m])
~~~

and claim it is the same expression. Record **scrape interval**, **Min step**, and **$__interval**, confirm the macro formula, and run exact **`[2m]`**. Then compare `[5m]` separately as a smoothing experiment.

### 12.8. Case F — No Data Rendered as 0

Suppose Prometheus returns **`result=[]`** at T because scraping stopped, yet the panel sets **No value = 0** and maps 0 to "Healthy".

Steps:

- Inspect raw Query inspector response.
- Confirm no `0` sample exists.
- Locate the mapping/no-value/transform producing the display.
- Check **`up`**, staleness, and expected target inventory.
- Recommend showing **No data** or telemetry alerting when mandatory data is absent.

Never use **`or vector(0)`** or huge lookbacks just to hide telemetry failures.

### 12.9. Synthetic Dataset B — Two Instances

| Instance | Requests/s | 5xx/s | Error Ratio |
|---|---:|---:|---:|
| checkout-a | 4 | 0.2 | 5% |
| checkout-b | 1 | 0.3 | 30% |

Mean of per-instance ratios:

~~~text
(5% + 30%)/2 = 17.5%
~~~

Total errors / total requests:

~~~text
(0.2+0.3)/(4+1) = 0.5/5 = 10%
~~~

A Grafana Mean transformation over ratios shows **17.5%**. Yet if the SLI is **ratio across all failing requests**, the accurate answer is **10%**. Always sum numerator and denominator before dividing.

### 12.10. Case G — Two Clusters Sharing a Service

Suppose:

~~~text
{cluster="vn-a",service="checkout"} -> 10 req/s
{cluster="vn-b",service="checkout"} -> 20 req/s
~~~

PromQL:

~~~promql
sum by(service) (rate(http_requests_total[5m]))
~~~

returns **30 req/s** given the described inputs. To split by cluster:

~~~promql
sum by(cluster,service) (rate(http_requests_total[5m]))
~~~

is valid only if `cluster` exists on the source metrics. Check whether the legend distinguishes clusters; two lines both labeled `checkout` easily confuse viewers.

### 12.11. Case H — Dashboard Uses a Remote Datasource

Grafana queries a centralized Prometheus-compatible backend, while you only have access to a local Prometheus.

Proper approach: inspect Query inspector requests/responses, datasource UID, transformations, and UTC timestamps within authorized access, and document **the limitation of not having direct verification against that same backend**. Never assume local Prometheus and remote backends share identical data or HA deduplication.

### 12.12. Case I — Live Verification in an Authorized Environment

Execution order:

1. Pick a cloned dashboard panel and a read-authorized Prometheus datasource.
2. Set an **absolute time range** within retention.
3. Pin environment/service/cluster variables and record their values.
4. Open Query inspector and read exact **interpolated PromQL** and Type.
5. Record `time` or `start/end/step`, datasource identity, and raw response.
6. Query the same expression via **`/query`** or **`/query_range`** against the same backend.
7. Match every labelset and timestamp; read warnings/infos.
8. Inspect the Data frame **before transformations**, then after each transformation step.
9. Verify **Last/Mean/Last not null** and units/overrides/mappings.
10. When differences appear, classify by layer and change one variable at a time in the cloned panel.
11. Re-verify raw vs. visual and write findings with timestamps.
12. Never leave unreviewed edits on production dashboards.

### 12.13. Lab Pass Criteria

You must be able to explain:

- Why **11.67%** and **20%** both arise from the same set of points.
- Why raw **0.20** can display as **0.2%**.
- Why Instant at **12:01** cannot be compared directly to Last at **12:02**.
- Why `rate([2m])` differs from `rate([5m])` on the same Counter.
- Why **`result=[]`** must never be treated as a **`0`** sample.
- Why overall request error ratio is **10%**, not the 17.5% mean of two instances.
- Why tenant/cluster and matching datasources must be preserved when comparing.
- How to capture **complete evidence** so another engineer can repeat the verification.

## 13. Verification Exercises and Scenarios with Answers

### 13.1. Exercise 1 — Same PromQL, Two Dashboard Loads

**Prompt:** A panel uses relative time **now-5m → now**, opened at 12:00 and re-run at 12:03. Both use identical editor PromQL. Must they return the same value?

**Answer:** No. Evaluation timestamps and data windows shifted with "now"; if the panel uses `$__rate_interval`, parameters may also shift with step/resolution. Lock an absolute range and inspect the actual request in inspector.

### 13.2. Exercise 2 — Changing Timezone Without Changing Epoch

**Prompt:** 12:00 UTC equals 19:00 Asia/Ho_Chi_Minh. A viewer switches display timezone from UTC to GMT+7 while keeping the exact same absolute epoch. Should data values change?

**Answer:** Not simply from changing display timezone. The time range's absolute epochs stay fixed; only clock labels change. Re-typing a time without an offset could pick a different epoch and change data.

### 13.3. Exercise 3 — Computing `$__rate_interval`

**Prompt:** `$__interval=45s` and scrape interval `s=30s` in the Grafana Prometheus datasource. Calculate the rate window.

**Answer:**

~~~text
max(45+30, 4×30)
= max(75,120)
= 120 seconds
= 2m
~~~

Check whether per-query Min step overrides `s` before assuming the real config.

### 13.4. Exercise 4 — Mismatched Scrape Interval Setting

**Prompt:** Prometheus actually scrapes every 60s, while Grafana's datasource assumes 15s and `$__interval=15s`. What macro value is computed? What if `s` is set properly to 60s?

**Answer:**

~~~text
s=15s: max(15+15, 4×15) = 60s
s=60s: max(15+60, 4×60) = 240s
~~~

A 60s range often lacks two samples on 60s scrapes. Set the proper scrape interval or Min step, verify resolved queries in inspector, and do not blame PromQL.

### 13.5. Exercise 5 — Step Alignment

**Prompt:** A panel picks `end=12:02:45`, yet the Range response's last timestamp is `12:02:00`. An engineer runs Instant at `12:02:45` and gets a different number. Is the data wrong?

**Answer:** Insufficient evidence. The last range point evaluated 45 seconds earlier than Instant. Run Instant at `12:02:00`, or run Range with aligned marks, and compare identical expression and backend.

### 13.6. Exercise 6 — Number of Steps in a Range Query

**Prompt:** `start=12:00`, `end=12:02`, `step=60s`. How many evaluation points at most when the series stays present?

**Answer:** Three: 12:00, 12:01, and 12:02. Each timestamp evaluates the expression independently. Using `rate([5m])` does not mean "compute rate once for the whole span".

### 13.7. Exercise 7 — Stat Mean vs. Last

**Prompt:** Range values at 12:00, 12:01, and 12:02 are 0.10, 0.05, and 0.20. Compute Mean and Last.

**Answer:**

~~~text
Mean = (0.10+0.05+0.20)/3 ≈ 0.116667 -> 11.67%
Last = 0.20 -> 20%
~~~

They have different semantics. An Instant query at T=12:02 matches Last when other conditions align and no nulls/missing points occur.

### 13.8. Exercise 8 — Misconfigured Unit

**Prompt:** The API returns `ratio=0.25`. If the panel uses Percent (0–100), what does it show? How do you display 25% properly?

**Answer:** It displays **0.25%**. To display **25%**, pick **Percent (0.0–1.0)** for raw `0.25`, or multiply PromQL by 100 to return `25` and use **Percent (0–100)**.

### 13.9. Exercise 9 — Null vs. Last Not Null

**Prompt:** A frame contains `[0.10, 0.05, null]`. How do Last and Last not null differ?

**Answer:** Last picks the trailing null and shows No value; Last not null picks **0.05**. Inspect the panel's actual calculation rather than assuming Grafana treats null as 0.

### 13.10. Exercise 10 — Value 0 vs. Missing Data

**Prompt:** Prometheus returns `result=[]`, yet the panel shows 0 because **No value=0**. Is there evidence the real metric equals 0 at T?

**Answer:** No. That is a visualization-layer placeholder. Inspect scraping, raw selectors, lookback/staleness, and expected targets before deciding if telemetry alerting is needed.

### 13.11. Exercise 11 — Mean of Per-Instance Ratios

**Prompt:** Instance A has 4 req/s and 0.2 errors/s; instance B has 1 req/s and 0.3 errors/s. How do all-request error ratio and average of per-instance ratios differ?

**Answer:**

~~~text
A = 0.2/4 = 5%
B = 0.3/1 = 30%
Avg instance ratios = (5+30)/2 = 17.5%
All requests ratio = (0.2+0.3)/(4+1) = 10%
~~~

If the SLI defines the failing share of all requests, use **10%**.

### 13.12. Exercise 12 — Range Query vs. Instant Query with Same Expression

**Prompt:** Two queries share `rate(http_requests_total[5m])`, one Range (`start, end, step`) and one Instant (`time=T`). Do they always return the same `resultType`?

**Answer:** No. Range returns a **`matrix`** across timestamps; Instant returns a **`vector`** at one timestamp. Compare numeric values at matching T after aligning labels and confirming the Range last timestamp equals T.

### 13.13. Exercise 13 — Multi-Value Variable

**Prompt:** Grafana resolved **`service=~"checkout|payments"`**, while the terminal switched it to **`service="checkout"`** and got a different number. Does that prove Grafana is wrong?

**Answer:** No, because the terminal selected a different population. Reproduce the exact interpolated selector instead of rewriting regexes into exact matches.

### 13.14. Exercise 14 — Metric Written by a Recording Rule

**Prompt:** A rule runs every 60s while raw scrapes run every 15s. An Instant query at 12:02:40 reads the recorded rate and differs from running the raw rate directly at 12:02:40. Why?

**Answer:** The recorded metric reads the sample from the prior rule evaluation, whereas the raw expression evaluates at T=12:02:40 using newer scrapes. Check **`timestamp(recorded_metric)`** and query raw at that exact recorded sample timestamp to compare, while checking for rule failures/missed runs.

### 13.15. Exercise 15 — HA Replicas and Double Counting

**Prompt:** A backend holds the same Counter scraped by two un-deduped HA replicas. Can `sum without(replica)` replace deduplication?

**Answer:** No. That sums the duplicate series and double-counts. Configure HA deduplication in the backend and understand replica labels; compare Grafana against the exact same backend first.

### 13.16. Exercise 16 — Colliding Grafana Legend Names

**Prompt:** Two series have different `cluster` labels, yet Grafana legends both say `checkout`. Are they necessarily the same series?

**Answer:** No. Inspect full metric labels in inspector. Use legend **`{{cluster}}/{{service}}`** to distinguish them; changing legends never changes underlying values.

### 13.17. Exercise 17 — Red Color Does Not Mean Wrong Data

**Prompt:** API returns `latency=0.25` seconds; the panel shows `250ms` in red. Was the API value altered?

**Answer:** Not necessarily. Seconds → ms can be valid unit scaling, and red comes from thresholds. Check raw value, unit, thresholds, and ensure `* 1000` wasn't applied twice.

### 13.18. Exercise 18 — Is Query Inspector's Data Tab Raw API Output?

**Prompt:** The Data tab displays a ratio field after a join and reduce. Can you export it and claim it is the raw Prometheus result?

**Answer:** No. Data may already reflect transformations. Inspect **Query request/response** or pre-transformation views alongside panel settings. Never call a transformed data frame "raw PromQL".

### 13.19. Exercise 19 — Synchronizing Snapshots Across Panels

**Prompt:** Three panels use "now", refreshing 10 seconds out of sync. How do you verify them simultaneously?

**Answer:** Pick one **absolute T** and apply it across all equivalent queries, keeping datasource, labels, and resolved expressions fixed. For multi-point checks, match `start/end/step`. Never assume panels on the same dashboard share an identical evaluation T.

### 13.20. Exercise 20 — Backend Access Controls

**Prompt:** You can view data in Grafana, but lack direct API access to remote Prometheus. Should you borrow someone else's token to run `curl` quickly?

**Answer:** No. Use authorized inspector/Explore views, explicitly document the lack of direct backend cross-checking, or ask an authorized teammate to run an approved check. Never bypass auth.

### 13.21. Exercise 21 — High Cardinality and `limit`

**Prompt:** A Range query over 500,000 series is slow. Does adding API **`limit=100`** ensure the engine reads only 100 series?

**Answer:** No. `limit` generally caps **returned output series**, not the input series the query engine must scan. Narrow selectors, adjust step/range, aggregate early, and measure query cost.

### 13.22. Exercise 22 — Choosing the Right SLO Verification Test

**Prompt:** A 1-day SLO panel computes Mean of 5-minute ratios under varying traffic, while PromQL at end-of-day returns a single 5-minute error ratio. Are they interchangeable?

**Answer:** No. Neither automatically equals the error ratio across all requests in a day. For a daily SLO, compute **good/total or error/total over the full day** with adequate retention and matching population—never Mean of per-step ratios when traffic varies.

### 13.23. Exercise Completion Criteria

Learners pass when they can lock scope and timestamps, recompute at least **11.67%, 20%, 17.5%, and 10%**, explain empty/0/null cases, read Query inspector, re-run the Prometheus API at matching T, and pinpoint the exact layer causing a specific panel discrepancy.

## 14. Acceptance Checklist Before Operational or SLO Use

### 14.1. Data Definition Checks

- [ ] Clearly documented the **business quantity**: requests/s, error ratio, latency p95, or SLO fraction?
- [ ] For Counters, used **`rate`/`increase`** properly with `rate` before `sum`?
- [ ] For ratios, aggregated **numerator and denominator separately before dividing** when measuring all-request ratios?
- [ ] Verified zero-traffic / denominator=0 and missing-metric behavior?
- [ ] Confirmed classic histograms retain **`le`** for `histogram_quantile`?
- [ ] Checked source units from metric names (`seconds`, `bytes`, `seconds_total`, etc.)?
- [ ] Checked label cardinality, route templates, and absence of PII/raw URLs?
- [ ] Preserved `tenant`, `cluster`, `environment`, and `namespace` where isolation matters?
- [ ] If using recording rules, recorded evaluation cadence, grouping labels, and freshness at T?

### 14.2. Grafana and Query Inspector Checks

- [ ] Selected the exact **datasource UID/backend and tenant**?
- [ ] Locked an **absolute time range** for reproducible comparisons?
- [ ] Recorded timezone and active panel **time shift / time comparison / overrides**?
- [ ] Checked **Query Type**: Range, Instant, or Both?
- [ ] Captured **resolved PromQL**, not un-interpolated editor variables?
- [ ] Recorded actual **`time`** or **`start/end/step`**, including step alignment?
- [ ] Checked **`$__interval`**, **`$__rate_interval`**, Min step, and Max data points?
- [ ] Confirmed Grafana's declared scrape interval matches the real source cadence?
- [ ] Inspected Query inspector **Query** request/response and **Stats** for slow queries?
- [ ] Separated inspector **post-transformation Data** from raw Prometheus API responses?
- [ ] Read warnings, infos, notices, or errors affecting data?

### 14.3. Prometheus Reconciliation Checks

- [ ] Used **`/api/v1/query`** for Instant or **`/api/v1/query_range`** for Range?
- [ ] Queried the **exact same backend**, label selectors, and HA dedup context?
- [ ] Matched results by **series labels + timestamp**, never by array index?
- [ ] Distinguished **result timestamp** from **raw scrape timestamp**?
- [ ] When comparing endpoints, matched Range's last timestamp against Instant **`time`**?
- [ ] Confirmed both sides used the **exact same rate window**?
- [ ] Distinguished `API_ERROR`, `NO_DATA`, `SAMPLE_ZERO`, `NaN`, and `Inf`?
- [ ] Checked target discovery, **`up`**, staleness, and late-arriving data?
- [ ] Recorded raw results and numeric tolerances matching metric semantics?

### 14.4. Transformations and Display Checks

- [ ] Listed all **Transformations/Expressions** in execution order?
- [ ] Inspected pre/post Join, Filter, Calculate, and Reduce states?
- [ ] Verified join keys when merging frames by time/service/cluster?
- [ ] Confirmed Stat uses **Last/Mean/Last not null/Max** matching business intent?
- [ ] Avoided **unweighted Mean** of ratios for multi-window SLOs?
- [ ] Matched **Percent (0–1)** vs. **Percent (0–100)** to raw values?
- [ ] Formatted seconds sources as ms cleanly without multiplying by 1000 twice?
- [ ] Checked **No value**, value mappings, thresholds, and field overrides?
- [ ] Confirmed legends retain disambiguating labels across clusters?
- [ ] If using stacking/normalized stacking, separated raw values from stacked visuals?

### 14.5. Operational and Production Change Checks

- [ ] Used a clone/canary when testing panel edits?
- [ ] Proven a single root cause before making edits?
- [ ] Re-verified the panel against raw API at **identical T** after the fix?
- [ ] Checked sibling panels sharing the same template variables?
- [ ] Saved evidence with tokens, PII, and sensitive headers redacted?
- [ ] Respected TLS/auth/tenant isolation without unauthorized backend access?
- [ ] Avoided overly wide scopes, aggressive refreshes, and infinite retries?
- [ ] Reviewed alerting/recording rule cadences if the dashboard supports incident triage?
- [ ] Documented rollback, reviewer, and dashboard/SLI owner?
- [ ] Avoided "zero fill" or excessive lookbacks that hide telemetry loss?

### 14.6. Incident Reconciliation Report Template

Fill with redacted details:

~~~text
INCIDENT/CASE:
  Description: Grafana shows ...; Prometheus direct query shows ...
  Business metric: ...
  Prometheus metric family: ...
  Datasource UID/backend/tenant: ...
  Grafana version/plugin: ...
  Time picker: ... (absolute UTC)
  Panel time settings/shift: ...
  Executed PromQL: ...
  Query Type: Instant / Range / Both
  Actual instant time: ...
  Actual start/end/step: ...
  Resolved $__rate_interval: ...
  Raw result labels + timestamps + values: ...
  Query warnings/errors: ...
  Transformations/Expressions: ...
  Calculation: Last / Mean / ...
  Units, mappings, overrides: ...
  Difference appears first at: ...
  Root cause: ...
  Fix and rollback: ...
  Verification after fix: ...
~~~

Such a record is far more useful than "Grafana differs from Prometheus by 10%", because anyone can **re-run the exact calculation in the exact same context**.

## 15. Summary and Official References

### 15.1. Ten Key Takeaways

1. **Start from the business question.** Service error ratio differs from mean of per-instance ratios; a full-period SLO differs from the mean of 5-minute points.
2. **Lock T before comparing.** Identical PromQL at different times, steps, or ranges need not match.
3. **Query inspector is the source of truth for what Grafana executed.** Never interpolate variables from memory.
4. **Use the right backend and tenant permissions.** Local Prometheus is not always equivalent to a remote Grafana datasource.
5. **Distinguish Instant, Range, and Both.** Range evaluates across multiple timestamps; Instant evaluates once.
6. **Understand `$__rate_interval`.** It expands from step and datasource/Min step scrape interval; it does not exist in raw PromQL.
7. **Compare raw results before transformations.** Join, Filter, Calculate, and Reduce change values; the Data tab is not always raw Prometheus output.
8. **Compare raw numbers before units.** A ratio of `0.20` displays as `20%` or `0.2%` depending on Unit.
9. **No data is not 0.** Staleness, vanished targets, and nulls differ from sample `0`; monitor telemetry explicitly.
10. **Fix at the right layer.** If PromQL and API match while the panel differs, inspect transformations and formatting instead of tweaking scrapers or TSDB.

### 15.2. Official Grafana Documentation

1. [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Builder/Code, query Type Range/Instant/Both, Min step, Format, Legend, and Query inspector.
2. [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__interval`, `$__range`, `$__rate_interval`, and `max(interval+scrape,4×scrape)`.
3. [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): wrong scrape interval, empty data, rate macro, and inspecting requests.
4. [Grafana — Panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Query/Data/Stats/JSON, CSV export, errors/notices, and post-transformation Data caveats.
5. [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): query options, Max data points, transformations, and panel time overrides.
6. [Grafana — Transformations](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/): Filter, Join, Add field from calculation, Reduce, Group by, and transform ordering.
7. [Grafana — Standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): Unit, Decimals, Min/Max, No value.
8. [Grafana — Field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/): per-field/series formatting rules.
9. [Grafana — Value mappings](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-value-mappings/): mapping values to text/colors and interaction with unit formatting.
10. [Grafana — Use dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/use-dashboards/): absolute/relative time, timezone, auto-refresh, and controls.
11. [Grafana — Dashboard settings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/): timezone, now delay, refresh settings.
12. [Grafana — Panel time settings and time comparison](https://grafana.com/whats-new/2026-09-24-panel-time-settings-and-time-comparison-are-now-generally-available/): UI changes and time comparison in newer releases (Grafana v13.3.0 per announcement).

### 15.3. Official Prometheus Documentation

13. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/query`, `/query_range`, time/start/end/step, result JSON, warnings/infos, and errors.
14. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): evaluation timestamps, range vectors, lookback, stale markers, `offset`, and `@`.
15. [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `timestamp`, `time`, `histogram_quantile`, and Counter reset handling.
16. [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by`, `on/ignoring`, and vector matching.
17. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cadence and recorded samples of recording rules.
18. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `job`/`instance` and semantics of the `up` scrape metric.
19. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): series identity, labels, and timestamps.
20. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB retention, blocks, and historical raw data limits.

**Version note:** Grafana and plugins may change menu paths, option names, and inspector views; features like panel time settings / time comparison exist only in supported releases. Prometheus-compatible backends may also differ in caching, tenant headers, HA dedup, and native histogram handling. On any real system, the **executed request and received response** are stronger evidence than UI diagrams from another release.

**Conclusion:** verifying Grafana data is a multi-layer reconciliation rather than comparing two numbers on a screen. Match **backend and label sets**, pin **identical evaluation timestamps or start/end/step**, capture **interpolated PromQL** from Query inspector, re-run the API, and compare raw values/labels before evaluating Transformations, Reduce, Units, and overrides. With these controls held steady, any remaining discrepancy can be isolated with evidence instead of guessing PromQL fixes or treating missing data as zero.
