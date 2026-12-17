# Null values, missing data, and zero values

In a Grafana dashboard, a plotted line sitting at **0**, a **null** data point, and an interval with **no data** can look nearly identical if display settings are poorly configured. Yet they carry very different operational meanings. A minute with **0 failed requests** while the system is still receiving traffic is a positive sign; a minute with **no measurements at all** may indicate a telemetry collection failure, query error, or service outage. Automatically converting every gap into 0 can cause the on-call responder to miss a real incident.

This lesson belongs to the **Data Modeling** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, Grafana queries and visualizes metrics, logs, and traces across Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. To draw accurate conclusions, you must first understand how **observed values**, **unknown values**, and **absent records** are represented in each source.

After this lesson, you can:

- Distinguish `0`, `null`, a time series without samples, a nonexistent series, `NaN`, and the `No data` state.
- Explain how scrape/ingestion, labels, time ranges, sampling, and aggregations affect empty data.
- Design panels so gaps, collection failures, and zero values are not conflated.
- Interpret PromQL, LogQL, and trace results accurately when a source returns no data.
- Choose how to handle missing values in transformations, tables, ratio calculations, and alerts based on measurement semantics.

## 1. Six states to distinguish

Before choosing colors, thresholds, or line-connection behavior, identify the data state at both the **source layer** and **display layer**.

| State | Example meaning | Proper interpretation |
| --- | --- | --- |
| **Measured zero** | Error counter did not increment while requests occurred; queue length is 0 | Valid observation confirming the value is 0 |
| **`null` value in a record** | Data row has a timestamp, but the latency field is null | Record exists, yet this field has no usable value |
| **Missing sample at a timestamp** | Exporter emitted no sample or one scrape failed | Value at that time is unknown; root cause needs checking |
| **Missing entire series or row** | Filter matches no labels; target was never scraped | Query returned no matching entity; cannot infer 0 |
| **`NaN` / infinity / non-finite value** | Undefined math, e.g., division by 0 in some cases | Inspect math and source data; do not treat as 0 |
| **`No data` in the UI** | Grafana received no matching results for panel/query | State of query/display result, not a measurement of 0 |

**Contrasting example:** a “queue length” panel displays `0` when the exporter just measured an empty queue. That is a valid observation. If the exporter disconnects and the panel automatically connects across the gap or fills 0, viewers may think the queue is empty when in reality there is no information.

In structured data, also distinguish:

- **Field absent from schema/record:** e.g., a JSON log missing the `duration_ms` key.
- **Field present with `null` value:** e.g., `"duration_ms": null`.
- **Field with numeric value `0`:** e.g., `"duration_ms": 0`.
- **Field with string `"0"`:** may require type conversion before numeric use.

These states can be represented differently by parsers or transformations. Do not assume an empty cell in a Table means zero.

## 2. Why “missing data” does not have a single root cause

Consider the telemetry pipeline:

```mermaid
flowchart LR
    A["Workload / application"] --> B["Instrumentation / exporter"]
    B --> C["Collector / scrape / agent"]
    C --> D["Prometheus, Loki, Tempo"]
    D --> E["Query and filter labels"]
    E --> F["Grafana data frames"]
    F --> G["Panel / transformation / alert"]
    X["No events generated"] -.-> B
    Y["Scrape failure / slow ingest"] -.-> C
    Z["Wrong labels, time range"] -.-> E
    W["Data join or fill"] -.-> F
```

A gap on a panel can happen for several reasons:

1. **No activity:** the service genuinely received no requests or emitted no logs in the selected window. Some measurements record 0, while others emit no new records at all.
2. **Loss of observability:** exporter, collector, scrape, or network failed; backend receives no new samples even though the workload may still be running.
3. **Target entity absent:** target unconfigured, metric created only on events, label mismatch, or service removed.
4. **Ingest delay and sampling:** data arrives late or only a fraction of traces are stored; short windows may contain no records.
5. **Query constraints:** time range, step, filters, retention, permissions, or query timeout produce unexpected emptiness.
6. **Grafana transformations:** join missing shared keys, reduce/aggregate, type conversion, or value fill creating/masking blanks.

Therefore, the first question when seeing a gap must be **“at which layer was data lost?”**, before asking **“should we fill 0?”**.

## 3. Modeling measurement value and observation health separately

For decision-making panels, think in pairs:

> **The measured value** and **whether observation health is trustworthy enough to interpret that value**.

Illustrative example for a traffic metric:

| Minute | Observed requests | Target status | Assessment |
| --- | ---: | --- | --- |
| 10:00 | 120 | Scrape succeeded | Real traffic measured |
| 10:01 | 0 | Scrape succeeded | Zero requests recorded in window |
| 10:02 | — | Scrape failed | Unknown request count; must not fill 0 |
| 10:03 | — | Target removed from config | No matching series; cannot infer app state |
| 10:04 | 85 | Scrape succeeded | Measurement resumed |

The “—” in the table means **no usable value**, not zero. Scrape status is only an indicator of the Prometheus pipeline, not a guarantee that every application metric is complete.

In practice, claiming “0 requests in one minute” requires a metric with clear semantics, such as a request counter staying flat across a well-sampled interval. Simply finding no request logs cannot prove zero requests, since logging may be disabled, filtered, sampled, or delayed.

## 4. Prometheus: 0, missing samples, and nonexistent series

Prometheus stores labeled, timestamped time series. An instant vector may contain a series with value 0, or **zero elements** matching the query. These two outcomes are different.

### 4.1. Checking scrape status with `up`

```promql
up{job="checkout"}
```

When target `checkout` is configured and being scraped, Prometheus typically records:

- `up = 1`: corresponding scrape succeeded.
- `up = 0`: corresponding scrape failed.
- **No `up{job="checkout"}` series:** target may not exist yet, was dropped from discovery, labels mismatch, or data exceeds lookup/staleness limits. Do not interpret this state as `up = 0`.

Note: `up = 1` only proves the scrape succeeded; it **does not prove checkout business logic is healthy**. If the exporter responds with metrics while the service fails to handle requests, `up` can still be 1.

To create an indicator equal to 1 when a series still exists yet `up` is 0, use the `bool` modifier:

```promql
up{job="checkout"} == bool 0
```

For each existing `up` series, the expression yields `1` if `up = 0` and `0` if `up = 1`. **If the `up` series does not exist, the result still has no series.** The `bool` modifier does not turn absence into 0 or 1.

### 4.2. Detecting absence with `absent` and `absent_over_time`

PromQL provides dedicated functions to check for missing series:

```promql
absent(up{job="checkout"})
```

This expression returns a vector with value 1 when no series matches the selector at evaluation time; if at least one series matches, it returns an empty vector. With multiple targets sharing `job`, this check only detects **none present**, not individual missing targets.

To check a 10-minute window:

```promql
absent_over_time(up{job="checkout"}[10m])
```

The function returns 1 when there are no matching samples across the entire evaluated window; if any sample exists, it returns an empty vector. This asks **“was there any data for the target over the last 10 minutes?”**, different from **“is the target currently being scraped successfully?”**. For a window containing `up = 0` samples, `absent_over_time` does **not** report absence, because samples are still present.

When using these expressions for alerting, know which targets **should exist** using a reliable config/inventory source. If a service was never declared at all, `absent` can indicate a missing series without identifying which specific target ought to be there.

### 4.3. `rate` on counters and missing data

Suppose the app has counter `http_requests_total` with labels `service`, `environment`. Request rate can be checked via:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[5m]
  )
)
```

If the counter is adequately sampled and does not increase, `rate` can approximate 0. If the window lacks enough valid samples for `rate` to compute, the output may be absent; do not turn that into “service had 0 requests”. `rate` handles counter resets, yet **cannot reconstruct data never collected**.

When using Grafana variables:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Variables `service` and `environment` must exist, hold valid values, and query actual labels. `$__rate_interval` is Grafana's interval variable for Prometheus. A non-matching filter produces an empty result even while the system is running.

### 4.4. Be cautious with `or vector(0)`

A common pattern to avoid empty results is:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[5m]
  )
) or vector(0)
```

In this example query, `or vector(0)` returns 0 when the left-hand side has no result. That is **only valid when the problem explicitly defines “no series” as meaning 0**, or when building an illustrative chart with intentionally sparse data.

In operational dashboards, applying this carelessly can mask broken exporters, missing targets, wrong labels, or ingest failures. Moreover, `vector(0)` does not preserve labels of vanished series; if the left side was grouped by `service` or `instance`, appending an unlabeled vector **does not recreate each missing group**.

**Rule:** only convert missing to 0 when there is a *business justification and a source verifying completeness*. For example, after confirming the collector is healthy, a windowed event count may use 0 to represent no events. Do not use zero-forcing to “fix” lost telemetry.

### 4.5. Staleness and connecting old samples

Prometheus marks certain series as **stale** when updates stop; in instant queries, a series can disappear after missing samples instead of holding an old value forever. Exact staleness and lookback timing depend on ingestion method and version/configuration. Thus, a panel still showing an earlier line **does not guarantee fresh samples exist**.

When investigating a gap, also check:

- Timestamp of the last sample.
- Scrape status and expected target list.
- Scrape interval, step, and time range used by Grafana.
- Connection errors or missing specific metrics while `up` remains present.

## 5. Loki: no logs vs. a log recording value 0

Loki stores log lines over time; zero log lines in a selected window **does not mean** zero requests or zero errors. The application may not log that event, or the pipeline may filter samples or be disrupted.

Example LogQL to find error logs if actual labels are `service_name` and `environment`:

```logql
{service_name="checkout", environment="lab"} |= "error"
```

If Explore returns no records, possible causes include:

- No logs containing `error` occurred during the queried window.
- App did not emit logs or logs were filtered before reaching Loki.
- Selector mismatches labels; wrong time range; retention expired.
- Loki, collector, access permissions, or ingestion encountered issues.

To plot matching log counts in a 5-minute window, use a metric query:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "error" [5m]
  )
)
```

**Count of logs containing `"error"` is not HTTP error rate**, unless there is a strict logging convention. When no matching streams exist, the query can return an empty result rather than a 0 series as learners might expect. To interpret 0 meaningfully, verify the app logs all requests/events and the pipeline is healthy.

For JSON logs, distinguish three structures:

```json
{"service":"checkout","duration_ms":0}
{"service":"checkout","duration_ms":null}
{"service":"checkout","message":"request completed"}
```

The first has a measured value of 0, the second has the field with no value, and the third lacks the `duration_ms` field entirely. When parsing with LogQL or transformations, check data types and parse errors. Do not turn every log missing duration into 0 ms processing time: that skews latency distributions.

## 6. Tempo: absent trace does not prove no request occurred

Traces reflect a subset of instrumented requests or operations. Depending on configuration, the system may retain only a portion of traces via sampling, or spans may arrive late and incomplete.

When you have a Trace ID, open the trace directly in Tempo. If not found, distinguish:

- Trace was not created because the app/code path is uninstrumented.
- Trace was dropped by sampling or the pipeline failed to forward it.
- Trace expired past retention or query targeted the wrong tenant/scope.
- Trace ID is wrong, failed to propagate across services, or was logged incorrectly.
- Backend/query/plugin hit an access error.

Example TraceQL query to find spans of a service (when supported by Tempo version):

```traceql
{ resource.service.name = "checkout" }
```

An empty query only says **no trace matching criteria was found in queryable data**; it does not prove checkout had no requests. Metrics like request rate and error rate should come from an appropriate measurement source; **do not divide failed traces found by total traces found to infer true error rate** without verifying sampling policy and coverage.

For metrics–logs–traces correlation, maintain accurate service, environment, trace ID, and time range. A link failing to open a trace may be a label-mapping mistake or missing data, not proof that the span never existed in the application.

## 7. Grafana panels: displaying 0 and gaps honestly

Grafana receives plugin data as data frames; records may contain null fields, a frame may be empty, or series may have uneven timestamps. Then panels and transformations decide **how viewers see the data**.

### 7.1. Time series: keep gaps when unknown

In Time series, gap-handling/`Connect null values` options (UI names and capabilities vary by version) control how lines cross null points:

| Display option | What viewers see | When reasonable |
| --- | --- | --- |
| Break line at null | Gap showing where values are absent | Good default for health metrics and telemetry loss |
| Connect points across null | Continuous line despite unmeasured interval | Controlled sparse data, only when interpolation meaning is understood |
| Fill with 0 | Line drops to 0 at filled points | Event counts where verified absence truly means zero |
| Hold previous value | Flat line extending prior value | Certain event-driven states designed to persist until a new event |

For **CPU, latency, queue length, error rate, and availability**, do not connect or zero-fill gaps by default. For event-driven statuses, holding previous values can make sense if the source guarantees state changes always emit new records; clearly indicate it is an **inferred state between updates**, not a fresh sample.

A continuous connected line never proves samples existed across the masked interval. To diagnose, inspect raw data in **Inspect → Data** or Explore and check actual timestamps.

### 7.2. Stat, Gauge, and displaying “No data”

Stat/Gauge typically reduces a series to a representative value such as `Last` or `Last not null`. For intermittent series:

- **Last** can reveal a missing state if the last sample is null.
- **Last not null** can show an old measurement even after the system stopped emitting samples.
- **No data** indicates no matching input values; it is not a 0 indicator.

No single reduce setting fits all metrics. On operational dashboards, if using `Last not null`, place **sample freshness** alongside it or add a separate freshness condition so stale history is not mistaken for current state.

A Stat showing “0 errors” should be cross-checked against “requests > 0” and ingest/target status. If both total requests and errors are 0, error percentage is **undefined** (0/0) and should not display 0% without stating its calculation basis.

### 7.3. Table: distinguish missing rows from null cells

Imagine combining two queries into a table:

| Service | Request rate | Error rate |
| --- | ---: | ---: |
| checkout | 100 | 0 |
| catalog | 80 | — |
| payment | — | 5 |

Suppose both queries join on `service`. An **outer join** preserves catalog/payment rows and leaves null cells where the other query had no matching row. An **inner join** drops unmatched rows completely.

Therefore, before turning null into 0, answer:

- Is the corresponding metric actually instrumented for this service?
- Do both queries use matching labels and time windows?
- Is the join based on truly equivalent keys rather than just matching display names?
- Was data lost before the join or dropped by the join strategy?

Transformations like `Join by field`, `Organize fields`, `Convert field type`, or empty-value replacement options (version-dependent) alter table presentation. They do not restore measurements missing at the backend.

### 7.4. Units, calculations, and NaN

A fraction `errors / requests` becomes undefined when the denominator is 0. Example:

| Requests in window | Failed requests | Error rate |
| ---: | ---: | --- |
| 100 | 0 | 0% |
| 100 | 5 | 5% |
| 0 | 0 | Undefined because zero requests |
| Missing | Missing | Insufficient data |

The last two rows must not be displayed like the first row. Different tools may represent undefined division as `NaN`, null, infinity, or empty results; check actual backend responses and Grafana rendering.

When designing SLIs/alerts, explicitly define how **no-traffic** and **lost-telemetry** windows are handled. That policy depends on your SLO; never assume zero requests equals 100% success.

## 8. Missing data due to time and aggregation

Time is a critical data dimension, not just a UI filter.

### 8.1. Scrape interval, step, and window width

If Prometheus scrapes every 30 seconds while a panel plots every 5 seconds, you do not have a new measurement for every plotted point. The backend evaluates the query per time step and uses nearest samples per lookback rules; changing step can also change the rendered line.

With `rate(counter[5m])`, output depends on samples inside the 5-minute window. A window too short relative to collection cadence causes missing data or noisy swings. Conversely, an overly long window smooths out incident peaks.

### 8.2. Unsynchronized sources

Metrics from Prometheus, logs from Loki, and traces from Tempo can arrive at backends with different latencies. When seeing an HTTP 5xx spike at 10:15 yet finding no error logs, check:

- Are system clocks and application timestamps synchronized?
- Are logs or traces buffered/queued awaiting ingest?
- Is there a panel time shift/override or link offset to Explore?
- Is there a sampling/log-filtering policy different from metrics?

An empty result in a second source merely means **no evidence found in the current scope**; it does not disprove the anomaly in the first source.

### 8.3. Aggregation can hide missing gaps

When `sum()`-ing instances, one vanished instance can make the sum drop even if real workload did not drop. For latency histograms, if some pods stop emitting buckets, the computed quantile only represents remaining pods.

Hence, summary panels should provide instance/region drilldown and a **telemetry coverage** indicator such as scraped targets vs. expected inventory. Do not create false confidence by aggregating unverified incomplete data.

## 9. Grafana alerting: “No Data” differs from Normal

In Grafana-managed alerting, **No Data** and **Error** states concern rule evaluation, distinct from **Normal** when the query has data and the alert condition is not met. How No Data/Error policies are configured depends on version and rule setup; always read the active configuration in practice.

| Situation | Proper reaction to consider |
| --- | --- |
| Query has a valid 0 | Evaluate condition against value 0 |
| Query returns no series | Check No Data policy and cause of absence |
| Query fails with connection/timeout error | Handle per Error policy; check backend and connectivity |
| One target has data, another vanished | Evaluate per label/target against expected target inventory |
| 0/0 or `NaN` calculation | Check data types, denominator, and evaluation behavior |

For example, an “HTTP error rate above 5%” rule may never fire if the query returns empty due to a broken exporter. Thus, alongside **service quality** alerts, monitor **telemetry collection quality**. Approaches include alerting on `up == 0` for scraped targets and monitoring expected targets going missing against an inventory or reliable discovery rule.

Do not force `No Data` to “Normal” on every rule just to reduce alert noise: that hides observability failures. Conversely, not every gap warrants paging on-call; policies must fit data semantics and criticality.

## 10. Deciding whether to fill null with 0

Use the following decision flow before applying transformations or editing queries:

```mermaid
flowchart TD
    A["Panel has blank values"] --> B{"Source record / sample exists?"}
    B -->|Yes| C{"Field value is null?"}
    C -->|Yes| D["Find schema convention, reason for null"]
    C -->|No| E["Check parser, data types, join/reduce"]
    B -->|No| F{"Collector and query working?"}
    F -->|Unverified| G["Keep unknown / No data; check pipeline"]
    F -->|Yes| H{"Business defines no event as 0?"}
    H -->|Yes, confirmed| I["May fill 0, document rule"]
    H -->|No / unclear| J["Keep gap; add verification signal"]
    D --> K["Fill 0 only if schema and business allow"]
    E --> J
```

**Valid example for filling 0:** counting verified events from a complete event emitter per minute; zero events in a bucket is defined as count 0, and the pipeline is confirmed healthy.

**Invalid example:** p95 latency is null because Prometheus lost histogram buckets, then turned into 0 ms. A 0 ms p95 makes on-call think latency dropped sharply when no measurement actually exists.

If you choose to fill:

1. Document applicability conditions and business question.
2. Keep a data-coverage indicator or collector health signal nearby.
3. Verify impact on averages, percentiles, totals, and alerts.
4. Test at least two scenarios: genuinely zero events vs. lost telemetry.

## 11. Sample investigation scenario: thinking error rate returned to 0

Suppose a lab dashboard for `checkout` tracks total requests and failed requests per minute. The table below is **illustrative data**, already aggregated per minute by an appropriate calculation:

| Minute | Total requests | Failed requests | Target `up` | Interpretation |
| --- | ---: | ---: | ---: | --- |
| 10:00 | 120 | 0 | 1 | 0% errors with traffic present |
| 10:01 | 100 | 5 | 1 | 5% errors |
| 10:02 | — | — | 0 | Scrape failed; error rate unknown |
| 10:03 | 0 | 0 | 1 | No traffic recorded; 0/0 is not 0% |
| 10:04 | 80 | 4 | 1 | 5% errors |
| 10:05 | — | — | — | No matching `up` series; check target and query |

If the error rate panel uses a “replace null with zero” transformation, the chart plots 0% at 10:02, 10:03, and 10:05. Responders will assume errors cleared, while evidence for those three minutes differs sharply:

- **10:02:** evidence of scrape failure; check exporter, network, or collector. Never treat missing requests as zero errors.
- **10:03:** system measured zero requests during this minute. Ratio `0/0` is undefined; display “no traffic” and watch total requests rather than claiming 0% errors.
- **10:05:** no `up` series in the result. Target may have been dropped, labels changed, filter wrong, or time range lacking samples; verify before concluding.

**Fix design:** preserve gaps in the error rate panel when incomputable; display traffic and scrape-status panels right beside it. To show a “no requests” state at 10:03, show traffic = 0 separately. When investigating, open Explore to verify timestamps, labels, query ranges, and ingestion health.

Note that this per-minute summary table is **not** a raw counter table: request counters accumulate over time and need `rate`/`increase`. Taking raw counters and writing 0 for minutes without requests would violate metric semantics.

## 12. Hands-on lab: building a dashboard distinguishing 0 from missing data

### Preparation

Use Grafana with a lab Prometheus or compatible data source. Without a live system, you can use an instructor-prepared sample dataset and clearly label it simulated. Never break or intentionally disconnect production systems to simulate missing data.

### Requirements

1. **Create traffic panel:** query the rate of a request counter in the lab; set unit requests/second and match metric/label names to the available system.
2. **Create scrape panel:** query `up{job="checkout"}` if the target exists; observe 0, 1, and missing-series cases.
3. **Create missing-data panel:** test `absent_over_time(up{job="checkout"}[10m])` and compare with `up == bool 0`. Write why the two outputs are not equivalent.
4. **Inspect raw data:** use Explore or Inspect Data to compare 0 points against null/missing-sample points.
5. **Test display modes:** compare Time series breaking at null vs. connecting or zero-filling (if supported), documenting misinterpretation risks.
6. **Review ratio edge cases:** use the Section 11 table to explain 0%, 5%, 0/0, and missing values.
7. **Check a secondary source:** with Loki or Tempo if available, pick a range returning no data and list at least two explanations other than “no errors”.
8. **Document policy:** for each panel, state whether zero-fill, connect-null, or last-not-null is allowed, with justification and monitoring prerequisites.

### Report template table

| Panel / Query | Is 0 a valid value? | How is missing data shown? | Should 0 be filled? | Evidence |
| --- | --- | --- | --- | --- |
| Traffic | Yes, if counter sampled adequately | Gap / No data | Only after verifying meaning | Time range, scrape, metric |
| Error rate | Yes if denominator > 0, numerator 0 | Undefined / No data | Not automatically | Request/error counts |
| `up` | 0 means scrape failed | No series | No | Target and query |
| Log errors | 0 may mean no matching logs | Empty/No data per query | Only if pipeline complete | Log ingest and selector |
| Trace search | No “0 traces” in error-rate sense | No trace found | No | Sampling, Trace ID, retention |

**Completion criterion:** others looking at the dashboard can distinguish **no events occurred**, **measured value is 0**, **collection data loss**, and **incomputable ratio**. Any fill/transform must have a written justification and a test case proving it does not hide collection failures.

## 13. Self-check questions

**1. `up{job="checkout"}` returns 0. Can we conclude there were no requests?**  
No. `up = 0` means the scrape failed; the app might still be serving requests while Prometheus cannot observe it.

**2. `up{job="checkout"}` returns no series. Is this identical to `up = 0`?**  
No. The query may not match targets, labels differ, target was deconfigured, or data is outside the query window. Check against expected targets.

**3. Why might `absent_over_time(...[10m])` not report missing even when `up` stays 0?**  
Because `up = 0` samples still exist in that window. The function checks for absence of samples, not scrape success.

**4. When total requests equal 0 and failed requests equal 0, what is the error rate?**  
Undefined per 0/0. An SLI policy is needed for no-traffic windows; do not automatically replace with 0% or 100%.

**5. Why is an interval with zero error logs insufficient to conclude the system is healthy?**  
Because the app might not emit logs, logs might be filtered/delayed, or the query used wrong labels/time range. Cross-check metrics and ingestion health.

**6. When is connecting lines across null reasonable?**  
When how the data is produced is understood, intermediate values can be reasonably inferred, and the dashboard clearly states its limits. Avoid arbitrary use for health measurements or collection failures.

## Key takeaways

**0 is a value; null is a missing value; no sample/series is absence of data; No Data is a query or evaluation result state.** They may look alike on a panel, yet lead to vastly different operational decisions. With Grafana, always trace from panel back to query and Prometheus/Loki/Tempo sources, checking labels, time, coverage, and transformations before filling 0, connecting gaps, or feeding data into alerts. A good dashboard helps responders tell **when the system genuinely measures zero** from **when the system has not been observed enough to conclude**.
