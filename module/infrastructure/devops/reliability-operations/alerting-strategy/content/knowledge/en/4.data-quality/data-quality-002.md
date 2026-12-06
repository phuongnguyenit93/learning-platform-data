# Distinguishing Zero Values, Missing Time Series, and Query Errors

A chart showing zero, a chart with no data points, and a failed query can all look alike if the UI simply leaves an empty space. In operations, these three states carry very different meanings. A zero value can prove that the system measured and recorded no activity. A missing time series may mean there are no samples, no object to measure, or data has not arrived yet. A query error indicates that reading the data did not complete successfully.

Within **DEVOPS_ALERTING_STRATEGY**, accurately distinguishing these states is essential for reliable alerting based on service health signals and SLOs. Turning missing data into zero can cause the system to report a healthy service while observability is actually lost. Treating every zero as an error floods the on-call team with false alerts when a service legitimately has no traffic. Interpreting a query error as no violation can mask an outage in the monitoring system itself.

## 1. Three States with Different Meanings

| State | What the System Actually Knows | Examples |
|---|---|---|
| Zero value | Valid data samples exist at the evaluation time or window, and the measured value is 0 | An error counter remains at 0; queue length is measured as 0 |
| Missing time series | No matching series or valid samples exist to evaluate at that time | Exporter has not created the metric; target is not scraped; query labels do not match |
| Query error | The system could not execute or complete the query | Syntax error, timeout, data backend unavailable, or permission error |

One case that must be identified separately is a **successful query returning an empty result set**. This is not an execution error. The query ran, but found no series matching the criteria. An empty result set can occur because the time series does not exist, labels do not match, the time window contains no samples, or the data source has not emitted data yet. Therefore, distinguish between:

- **Zero:** a sample exists and its value is 0.
- **Empty result / No data:** the query ran successfully but returned no series.
- **Query error:** the query failed to run or could not return reliable results.

Dashboards may render both empty results and query errors with the same generic message such as "No data". When designing alerts, verify the actual state reported by the platform rather than inferring solely from chart visuals.

## 2. Zero Value: A Valid Measurement

A zero value is meaningful when the data source measured a quantity and the actual result is 0. Examples:

- A failed-requests counter stays at 0 over an interval with valid data.
- A queue was scraped successfully and currently holds zero items.
- Active login sessions equal 0 at a point in time.
- A sensor measuring temperature or resource utilization reports 0 by definition.

Do not assume every metric equal to 0 represents healthy state. A queue depth of 0 is usually a good sign, whereas zero successful requests when traffic is expected can indicate a failure or loss of connectivity. Values must be interpreted according to the metric's semantics, operating conditions, and measurement window.

### Distinguishing a Zero Counter from a Zero Rate

A counter is a cumulative metric that typically only increases and can reset when a process restarts. An error counter at 0 may indicate no errors have been recorded since initialization. However, without new samples, you cannot know whether the counter is still 0.

In Prometheus, the `rate` function requires enough samples within the window to compute a rate. If a counter is scraped continuously without increasing, `rate` can return 0. If the series has never appeared or has only a single sample in the window, the `rate` query can return an empty result due to insufficient data. An empty result in this case does not mean the rate is 0.

Example:

~~~promql
rate(http_requests_total{status="500"}[5m])
~~~

If the counter series exists with enough samples and does not increase over 5 minutes, the result can be 0. If the series does not exist or lacks enough samples, the expression may return no series. Inspect how the exporter emits the metric and how data is collected before drawing conclusions.

## 3. Missing Time Series: No Samples to Conclude

A time series is usually identified by a metric name plus a label set. For example, two series sharing a metric name but differing in `service` or `region` labels are distinct series. When no matching series exists, a query has no value to evaluate.

Common causes include:

- **No first event yet:** some exporters only create a counter series after the first occurrence of an event. For example, an HTTP 500 error series has not appeared because no 500 response has occurred since process start.
- **Target not discovered:** service discovery does not find the instance, scrape configuration changed, or the target was dropped.
- **Scrape failure:** the metrics endpoint is unreachable, times out, or returns invalid output.
- **Metric or label renamed:** a new application release altered the schema so legacy queries no longer match.
- **Insufficient samples in the window:** data is too sparse or only one sample exists, so range functions produce no output.
- **Mismatched query time range:** data lies outside the range, is delayed, or has not been ingested yet.
- **Stale series:** the storage backend marks the series as no longer updated and stops returning it as a current sample.

Absence indicates a lack of evidence. It neither proves the service is failing nor proves the service is healthy. You must investigate the metric source, collection pipeline, labels, timing, and query.

### Losing One Series vs. Losing an Entire Target

Distinguish between a missing application metric and a target that is no longer being scraped. In Prometheus, the synthetic scrape health metric is typically `up`. If a target is discovered but scraping fails, `up` takes the value 0. If the target disappears from service discovery, the target's `up` series can also disappear. Consequently, an alert checking `up == 0` will not catch every case where a target ceases to exist.

Example:

~~~promql
up{job="checkout"} == 0
~~~

This expression finds known `checkout` targets whose scrapes are currently failing. To detect when no target series remains at all, you can use `absent`:

~~~promql
absent(up{job="checkout"})
~~~

In Prometheus, `absent` returns a single series with value 1 when the input expression yields zero series; if at least one series exists, it returns nothing. Consider label scope and target grouping: a job often has multiple instances, so `absent` across the whole job only catches the total disappearance of all matching series, not the loss of a single instance while others remain.

## 4. Query Errors: Evaluation Results Cannot Be Trusted

A query error occurs when the system cannot execute or complete a data read. Common causes include:

- Invalid syntax or function names.
- Incorrect metric or label selectors.
- Expensive queries exceeding execution timeouts.
- Storage backend or query service unavailability.
- Out-of-memory errors, resource limits, or series limits.
- Broken tokens, permissions, or connectivity to the data source.
- Compatibility issues after version or plugin upgrades.

When a query fails, there is no basis to determine whether the alert condition is true or false. Converting query errors into 0 or OK states can hide an outage in the observability pipeline itself.

For alerts protecting critical services, treat query errors as a distinct state to monitor. Depending on the platform, this state may be called Error, Execution error, or Evaluation error. Maintain health alerts on the monitoring pipeline, data backend, and rule evaluator so on-call engineers know when the system cannot reach a verdict.

## 5. The Data Path and Where Gaps Can Arise

A measurement can only support alerting after traversing the full data pipeline. The difference between zero, no data, and query error becomes clearer when examining each stage:

~~~mermaid
flowchart LR
    A["Application / Exporter"] --> B["Metrics Endpoint"]
    B --> C["Scrape / Agent"]
    C --> D["Ingestion / Remote Write"]
    D --> E["Time Series Storage"]
    E --> F["Query"]
    F --> G["Condition Evaluation"]
    G --> H["Alert and Notification"]
~~~

Each stage has characteristic failure modes:

| Stage | Potential Issues | Signals to Check |
|---|---|---|
| Application / exporter | Metric uninitialized, renamed, or relabeled | Does the metric appear at the endpoint? |
| Endpoint / scrape | Target unreachable, timeout, invalid format | Is the target discovered and scraped successfully? |
| Ingestion | Remote write failure, full queue, delayed data | Are samples received and written to storage? |
| Data store | Data loss, retention, partitioning errors | Are samples present within the evaluation time range? |
| Query | Wrong selector, insufficient samples, timeout | Does the query return zero, an empty result, or an error? |
| Alert evaluation | Broken rule, misconfigured No data/Error state | Did rule evaluation succeed? |
| Notification | Routing or receiver failure | Did the alert reach the right destination? |

An empty chart can originate at any stage. Investigations should trace from the emitting source through query results and evaluation state rather than merely tweaking alert thresholds.

## 6. Handling No Data in Alert Rules

When a query returns an empty set, an alerting platform may apply one of several policies: treat it as No data, treat it as OK, keep the previous state, or transition to a dedicated state. Names and behaviors vary across platforms. No single default fits every metric.

Decide based on the semantics of the data:

- If a metric must be emitted continuously, its absence may be an error worth alerting on.
- If a metric appears only when events occur, absence may be normal; use a total traffic metric or heartbeat to confirm the pipeline is still healthy.
- If a metric depends on traffic volume, distinguish "no traffic" from "traffic present with zero errors."
- If a query needs multiple samples to compute a rate or percentile, insufficient samples represent missing evidence; a separate data completeness rule may be needed.
- If the backend fails, detect evaluation errors via an independent alert or platform health monitoring.

### Do Not Automatically Substitute Missing Data with 0

In PromQL, an expression like the following is often used to produce 0 when the entire query yields no series:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m])) or vector(0)
~~~

This can be helpful when "no series" is strictly defined as "zero requests" and independent evidence confirms the pipeline is working. However, this pattern can also turn scrape failures, label renames, or data loss into 0. Furthermore, `vector(0)` creates an unlabeled series; it does not automatically generate 0 for every missing label combination. Do not use this pattern as a universal fix for all empty queries.

Before applying a default value, answer:

1. By business definition, when does the absence of samples genuinely mean 0?
2. Is there an independent metric confirming that the target and pipeline are still operational?
3. If the series disappears due to collection failure, which rule will detect it?
4. Does injecting 0 strip `service`, `region`, or `instance` labels needed for routing?
5. When data returns, does the alert state recover cleanly?

If these questions cannot be answered, keep missing data as a separate state and investigate the root cause.

## 7. Designing Data Quality Checks for Alerting

Data quality goes beyond checking whether values are valid. An alerting system must ensure data is present on time, properly labeled, in consistent units, and has enough samples to draw conclusions.

### Presence Checks

Identify metrics or targets that must always exist. You can maintain a list of expected services and jobs and compare it against actual telemetry. In Prometheus, `absent` and `absent_over_time` help detect series that fail to appear over a window.

~~~promql
absent_over_time(up{job="checkout"}[10m])
~~~

This expression returns a series if no samples exist for the matching `up` expression within 10 minutes. It is useful for checking the absence of the entire selected set; it does not automatically detect individual lost instances while other instances remain.

### Data Freshness Checks

A series may still exist in storage yet be outdated. Track the timestamp of the latest sample, ingestion lag, and intervals between scrapes. A freshness alert should compare lag against the expected collection cadence and the service's tolerance limits.

Freshness is not the same as value. A sample equal to 0 written long ago does not reflect current state. If data is no longer updating, stop treating an old 0 as proof that the service is healthy.

### Label and Scope Checks

A query can return empty even when the metric exists if labels change or selectors are overly restrictive. Monitor key labels such as `service`, `environment`, `region`, `job`, and `instance`. During new releases, validate metric schemas and alert if the number of series per service or region shifts unexpectedly.

### Validity and Unit Checks

Values must fall within expected valid bounds. Ratios typically range from 0 to 1 or 0 to 100 percent, latencies must have consistent units, and counters should not decrease except on resets. Out-of-bounds values can point to instrumentation bugs or unit conversion mistakes.

### Completeness and Queryability Checks

Ensure sample counts are sufficient for calculations, time windows are appropriate, and queries complete within limits. Monitor execution errors, timeouts, and rule evaluation latency as dedicated health signals.

## 8. Investigation Workflow When Charts Go Blank or Alerts Turn No Data

When an alert has no data, inspect stages in order to pinpoint the failing layer:

1. **Confirm query status.** Did the query succeed with an empty result, return 0, or fail with an error? Check error messages and execution duration.
2. **Run a broader query.** Remove label filters, widen the time range, and verify the metric name. If the broader query returns data while the original query is empty, review selectors and labels.
3. **Check endpoints and targets.** Does the metric appear at the exporter endpoint? Is the target still discovered? Are scrapes succeeding?
4. **Check timing and freshness.** When did the latest sample arrive? Is there scrape lag, ingestion lag, or clock skew?
5. **Check schema and series count.** Did a recent release rename metrics, alter labels, or change cardinality?
6. **Check query logic and calculation windows.** Are there enough samples for `rate`, `increase`, or aggregations? Are filters excluding all series?
7. **Check evaluation and routing.** Is the rule running successfully? How are No data and Error states configured? Are there separate pipeline health alerts?
8. **Recover and verify.** After fixing the issue, confirm new data arrives in storage, queries return expected values, and alerts transition as intended.

Avoid deleting alerts or silencing rules before capturing evidence. Record the query, last timestamp with data, target state, returned errors, and recent changes to aid root cause analysis.

## 9. Example: Distinguishing Zero Errors from Missing Error Metrics

Suppose the checkout service emits two metrics: total requests and total HTTP 5xx requests. Operations wants an alert when the 5xx error ratio exceeds 2%.

**Case A: valid data, no errors.** Total requests increase steadily; the 5xx counter series exists and does not increment. The error rate is 0. This is measured evidence that no errors occurred within the window.

**Case B: 5xx metric has never appeared.** The exporter only creates the series upon the first error. The 5xx query may return empty even while checkout is serving normally. Verify total requests, scrape status, and metric design; pre-initializing the counter series to 0 can help if supported by instrumentation and semantically accurate.

**Case C: complete scrape loss.** Neither total requests nor 5xx metrics update; the target may report `up == 0`, or the `up` series itself disappears if the target drops from discovery. This is a data or monitoring infrastructure issue. Do not infer an error rate of 0.

**Case D: query error.** The backend times out while computing `rate`. There is no result to determine the error ratio. Detect evaluation or backend errors while ensuring the rule does not transition to OK simply because the query failed.

| Case | Can the 5xx Ratio Be Concluded? | Appropriate Action |
|---|---|---|
| A. 5xx counter has samples and does not increase | Yes, error rate is 0 within a valid window | Normal monitoring |
| B. 5xx series missing while total requests have data | Not conclusive without verifying metric semantics | Check instrumentation and No data policy |
| C. Scrape or target lost | No | Alert on data quality / scrape health |
| D. Query timeout | No | Monitor query errors and backend health |

This example demonstrates why an error ratio alert requires data quality conditions. A ratio of 0 is meaningful only when numerator, denominator, and time window are all validly measured.

## 10. Principles for Designing Alerts Safe Against Missing Data

- **Define metric semantics.** Document what each metric measures, its unit, metric type, labels, and whether series are initialized before the first event.
- **Separate service alerts from pipeline alerts.** A service may be healthy while metric collection is broken; use independent signals to tell them apart.
- **Do not treat empty results as zero by default.** Fill in 0 only when business semantics confirm it and supporting data health checks exist.
- **Handle Error separately from No data.** A query error means evaluation is impossible; monitor and escalate it according to criticality.
- **Check freshness and completeness.** A stale sample or an under-sampled window cannot prove current health.
- **Preserve routing labels.** When aggregating or supplying default values, keep `service`, `team`, `environment`, and `region` metadata intact for routing.
- **Test both normal and failure scenarios.** Simulate valid zeros, disappearing series, unreachable targets, query timeouts, and data recovery.

For paging alerts, state clearly in the runbook how to distinguish a failing service from lost monitoring telemetry. When data is missing, the first step is usually verifying the observability pipeline rather than immediately concluding the service is healthy or down.

## 11. Self-Check Exercise

A dashboard shows three charts:

- Chart A shows queue depth at 0 with new samples every 30 seconds.
- Chart B is blank; the query ran successfully, but no series matched `service="catalog"`.
- Chart C displays a timeout error from the query backend.

**Question 1:** Which chart proves a zero value?

**Answer:** A. Fresh samples exist and the measured value is 0.

**Question 2:** Can B be treated as zero activity?

**Answer:** Not yet. An empty query only indicates no series matched the selector. Check the metric name, labels, targets, time range, and exporter semantics.

**Question 3:** Can C be treated as No data or OK?

**Answer:** No. This is a query error; the evaluation has no reliable outcome. Investigate the backend and track evaluation errors separately.

**Question 4:** If an error metric only appears after the first error, what should the team do?

**Answer:** Verify exporter semantics, check the total request metric and scrape status, and decide whether to pre-initialize the counter series to 0 or create a dedicated presence check. Do not automatically convert every missing series into 0.

## Key Takeaway

A zero value is a measurement; a missing time series is an absence of samples or series; a successful empty query is No data; and a query error means evaluation cannot proceed. Operational alerting is reliable only when these states are distinguished, data freshness and completeness are verified, and monitoring pipeline failures are detected independently.
