# Representing Missing Data Instead of Inferring a Healthy Service

## Lesson objectives

An application dashboard shows a request error rate of `0%` and latency of `0 ms`. The on-call engineer concludes `checkout-api` is healthy. Yet in reality, the panel is receiving zero samples because the Prometheus scrape target disappeared after a rollout. The dashboard is displaying a default value as if it were an observed measurement.

This is a dangerous design flaw: **no data does not mean no errors**. An empty panel can result from no traffic, lost telemetry, a wrong query, a datasource error, expired retention, or an uninstrumented service. A zero value might be an actual measurement, or it might come from a query forcing empty results to zero.

This lesson belongs to the **Application Dashboards** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Distinguish **zero, no data, null, query error, stale data, and partial data**.
2. Explain why a panel with no datapoints cannot automatically be interpreted as a healthy service.
3. Distinguish a zero-valued metric from a non-existent time series in Prometheus.
4. Use `absent()`, `absent_over_time()`, `up`, and freshness queries appropriately to detect missing telemetry.
5. Recognize empty log queries in Loki and unfound traces in Tempo without concluding the service produced no errors.
6. Configure Grafana panels to display missing-data states clearly, accompanied by investigation guidance messages.
7. Design dashboards distinguishing Healthy, Degraded, No data, Stale, and Query error.
8. Configure alerting for no-data or datasource/query error cases.
9. Use heartbeat metrics, synthetic checks, and telemetry pipeline signals to verify observability coverage.
10. Test dashboards against missing, delayed, zero, and failing data scenarios.

> **Principle:** Only display **Healthy** when sufficiently fresh, sufficiently scoped telemetry evidence supports that conclusion. Without evidence, represent the **Unknown/No data** state and clearly state what must be checked.

---

## 1. Six data states that must not be equated

On a dashboard, a number carries more than arithmetic value. It also carries meaning about origin, timing, and reliability.

| State | Meaning | Example | Interpretation |
| --- | --- | --- | --- |
| **Zero** | Valid datapoint with value 0 | Error count = 0 in a window with traffic | No errors of that measurement observed |
| **No data** | Query returns no matching datapoints/series | No time series for the service | Insufficient evidence to conclude |
| **Null / missing value** | A field or point in a series has no value | A bucket lacks samples | Must not be automatically replaced with 0 |
| **Query error** | Query failed to execute | Timeout, permission denied | Untrustworthy result; handle the query error |
| **Stale data** | Data exists yet is too old relative to requirements | Last sample was 20 minutes ago | Current state is unobserved |
| **Partial data** | Only some sources/series returned data | One of three clusters lost scraping | Aggregated result may understate severity |

Some UIs or datasources represent states in their own ways. Designers must inspect actual responses/data frames rather than looking only at numbers on a panel.

### 1.1. Zero is meaningful when measurement is still working

For example, in the last 5 minutes:
- There were 12,000 requests.
- 0 requests returned HTTP 5xx.
- The metrics pipeline scraped successfully and samples are fresh.

In this context, `0` is a meaningful measurement: no 5xx responses were observed in that window.

Conversely, if the request counter does not exist, traffic counters are absent, or the scrape target vanished, `0` may be a synthetic value produced by the dashboard or query.

### 1.2. No data is not zero

Suppose queries return:

~~~text
Query A: 0
Query B: No data
~~~

The two results differ:

- Query A has a sample with value 0.
- Query B has no samples to read.

If a panel uses `or vector(0)` or a transformation replacing null with zero, Query B can be turned into 0, erasing the sign of missing telemetry.

### 1.3. Null vs. a query with no series

A time series can exist while missing samples at certain timestamps—that is a gap within the series. Another query may produce no series at all for the selected service. A field in a table can also hold null even while the row exists.

Distinguish:
- Series exists, with gaps.
- Series does not exist.
- Query returns a frame with empty fields.
- Query returns no frames.
- Query fails.

### 1.4. Query error is not No data

If Prometheus returns a timeout, Loki returns a tenant error, or Tempo is unreachable, panels may display an error or an empty state depending on datasource/plugin handling. Never interpret a query error as a healthy service.

### 1.5. Stale data is not current data

A panel may retain the latest value or display an old sample inside a wide time range. If data is no longer updating, the dashboard should indicate the last sample timestamp or freshness age.

### 1.6. Partial data must be shown with scope

If a dashboard aggregates 5 clusters yet only 4 clusters return data, total error count may understate reality. Include a dedicated panel for coverage/availability across each source or cluster.

---

## 2. Service status inference model

### 2.1. Do not infer Healthy from a single panel

A service might show:
- Request rate of 0 due to no traffic.
- Error rate of 0 due to no requests.
- Latency with no samples.
- Empty logs query.
- No traces found in Tempo.

This combination does not prove the service is healthy. It only states the dashboard lacks evidence of requests or telemetry within the chosen scope.

### 2.2. Four questions before assigning a status

1. **Is there data?** Did the query return samples/series/rows?
2. **Is the data fresh?** Is the latest sample within the freshness window?
3. **Is the coverage complete?** Are all expected targets, instances, clusters, and services present?
4. **Is the data valid?** Did the query and datasource succeed, and are schemas/labels accurate?

Only after answering these questions should you evaluate business thresholds such as error ratio or latency.

### 2.3. Suggested state matrix

| Dashboard state | Illustrative condition | Presentation |
| --- | --- | --- |
| **Healthy** | Fresh telemetry, full coverage, active measurement, SLI within thresholds | Green/Healthy with last update time |
| **Degraded** | Fresh data present, yet one or more SLIs breach thresholds | Yellow/Degraded, naming the breaching metric |
| **No data / Unknown** | Required samples absent or traffic unverified | Neutral, clearly stating missing data |
| **Stale** | Samples exist yet exceed freshness threshold | Warn about stale data and last timestamp |
| **Partial** | Subset of targets/clusters/services lack telemetry | State coverage, list missing scope |
| **Query error** | Datasource/query failed or access denied | Technical error, draw no service conclusion |
| **No traffic** | Pipeline verified working, yet zero user requests | Display separately; do not auto-mark Healthy |

These states are a suggested presentation model. Organizations must define thresholds, freshness windows, and coverage targets per SLOs, scrape intervals, ingestion delays, and application types.

### 2.4. Separate Service health from Telemetry health

Maintain at least two concepts:

- **Service health:** request outcomes, latency, availability, dependency failures, and SLI/SLO.
- **Telemetry health:** scrape/ingestion/exporter status, freshness, target coverage, collector queue/drops, and datasource query health.

Service health cannot be trusted if telemetry health fails. Dashboards can display both states in parallel so viewers know whether they are assessing the service or an observability blind spot.

### 2.5. Decision example

A service shows 0% error ratio while request count has no data:
- Do not display Healthy.
- Display No data or No traffic pending verification.
- Check `up`, target discovery, request counters, and heartbeats.
- If telemetry is active and evidence confirms zero traffic, display No traffic.
- If the service has traffic while request metrics are missing, display Telemetry gap/Partial.

---

## 3. Grafana: No data, null, and displayed values

### 3.1. No data in panels

When a query returns empty, Grafana may show a No data message or an empty state depending on visualization, datasource, and panel config. This is not the same as a zero datapoint.

In the panel editor, inspect the query response, data frames/fields, visualization type, no value/empty state, transformations, and Query inspector to separate empty responses from errors.

### 3.2. Null values in Time series

A time series can contain null/missing datapoints. How gaps are connected affects visual reading:
- **Never:** keep gaps visible.
- **Always:** connect across gaps.
- **Threshold:** connect if gaps are small enough per config.

Exact option names vary by Grafana version. For monitoring dashboards, connecting across gaps can trick viewers into thinking telemetry was continuous. Only enable when visually justified without masking outages.

### 3.3. No value in Stat/Gauge

Stat or Gauge panels offer a text option when no value exists, typically called **No value**. Configure it as:
- `No data`
- `Unknown`
- `Waiting for telemetry`
- `Not enough samples`

Avoid setting No value to `0` on error count or latency panels when zero is not proven by the query.

### 3.4. Value mappings do not replace data logic

Value mappings can translate 0 to "No errors", 1 to "Healthy", 2 to "Degraded". Yet if a query returns no datapoints and the panel defaults no value to 0, mapping can convert No data into "No errors". Ensure mappings apply only to real samples while no data keeps its own distinct state.

### 3.5. Thresholds only evaluate present values

Thresholds color based on values. Without samples, thresholds prove neither Healthy nor Alerting. Design empty states, no value handling, and telemetry freshness independently.

### 3.6. Transformations can hide No data

Transformations can filter rows, join frames, reduce series, organize fields, replace values, or convert fields. After transformations, a frame may become empty even when the original query returned data, or nulls may be replaced with 0.

When a panel unexpectedly displays zero/empty:
1. Inspect the raw query response.
2. Disable transformations step by step.
3. Check join keys and filter conditions.
4. Check null replacements.
5. Inspect frames after each transformation if your version supports inspecting intermediate steps.

### 3.7. Do not use "Connect null values" to fill missing data

Connecting lines across nulls is a visual option, not data interpolation. For availability/error signals, gaps themselves can be the key clue. For counter rates, connecting across missing sample intervals can distort trends. A safe default for health panels is showing gaps clearly.

---

## 4. Prometheus: distinguishing zero from non-existent series

### 4.1. Time series only appear when samples exist

Prometheus stores time series by metric name and label set. A label set missing from query results may occur because the target is not scraped, the app hasn't exposed the metric, the series is created only upon the first event, label values don't match, the series went stale, the metric was renamed/relabeled, or the query selector is wrong.

An empty query result alone does not tell you which cause applies.

### 4.2. `up` as a scrape check signal

~~~promql
up{job="checkout-api"}
~~~

Interpretation:
- `1`: the latest scrape of the target succeeded.
- `0`: target is known, yet the scrape failed.
- No series: target may no longer be discovered, selector didn't match, or data does not exist in the query range.

`up = 1` only proves the scrape target responded; it does not prove the application handles requests properly.

### 4.3. Zero from an exposed metric vs. missing metric

Counter `http_requests_total` may only be created upon the first request, depending on instrumentation. Without traffic, the series may be absent rather than existing with value zero.

~~~promql
rate(http_requests_total{service_name="checkout-api"}[5m])
~~~

The query may return an empty vector. Do not automatically interpret this as 0 requests/s. Check metric initialization, target health, and an independent heartbeat/traffic signal.

### 4.4. `absent()` and `absent_over_time()`

~~~promql
absent(up{job="checkout-api"})
~~~

`absent()` returns a 1-element vector with value 1 if the input expression has no series, and an empty vector if at least one series exists. It helps for a specific selector, yet does not provide a complete inventory of all services that ought to exist.

~~~promql
absent_over_time(up{job="checkout-api"}[10m])
~~~

`absent_over_time()` returns a vector if no matching samples exist within the window. Choose windows based on scrape interval, evaluation interval, and ingestion delay; do not treat 10 minutes as a universal default for every system.

### 4.5. `or vector(0)` can mask missing data errors

~~~promql
sum(rate(http_requests_total{service_name="checkout-api"}[5m])) or vector(0)
~~~

This expression produces zero whenever the left side is empty. That is only appropriate when you have verified the target/pipeline is healthy and the query genuinely intends to represent "no events counted". It can also mask a lost metric, wrong selector, vanished target, unexposed metric, or schema change.

If using a zero fallback, include a dedicated panel for telemetry health/freshness and clearly document what zero means.

### 4.6. `absent()` is not a complete inventory tool

PromQL does not inherently know which services ought to exist. To detect individual missing services/clusters, you need an expected inventory source such as platform control plane metrics, a service catalog/exporter, target discovery metrics, per-service heartbeats, or synthetic checks across the service list.

### 4.7. Measuring sample freshness

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

The value is the gap between evaluation time and the latest sample timestamp of the selected series. Mind scrape timestamps, staleness semantics, and returned series counts. Set freshness thresholds to several times the scrape interval to avoid alerting on minor jitter.

### 4.8. Do not confuse `rate()` returning zero with missing samples

`rate()` requires enough samples in the range to compute a rate. With only one sample or no series, the result can be empty. A counter that does not increment yet continues to be scraped yields rate zero when enough data exists.

Check raw counters, target `up`, and sample counts before concluding traffic is zero.

---

## 5. Loki: empty log queries do not prove a healthy service

### 5.1. Why might Loki return no logs?

An empty LogQL query can stem from:
- No log entries in the time range.
- Service emits no logs, or log level/filters exclude all entries.
- Agent/collector isn't reading or shipping logs.
- Labels/environment/service selectors don't match.
- Wrong timestamps or late logs arriving outside the query window.
- Wrong tenant, permissions, or datasource UID.
- Retention already deleted the data.
- Query returned an error or timed out.

No logs can be a valid result, but only once the ingestion and query paths have been verified.

### 5.2. Distinguish no logs from no matching logs

Query:

~~~logql
{service_name="checkout-api", environment="production"} |= "error"
~~~

No results only proves no entries matched the selector, filter, and time range. The service might be logging INFO entries, or actual labels might differ from the query.

Test in order:
1. Remove line filters, keep selectors.
2. Check whether labels/streams exist.
3. Expand the time range reasonably.
4. Verify environment and tenant.
5. Check log pipeline/agent health.
6. Compare against heartbeat logs or ingestion metrics.

### 5.3. Zero log count vs. empty log query

A LogQL metric query can count entries:

~~~logql
sum(count_over_time({service_name="checkout-api"}[5m]))
~~~

A zero result must be interpreted according to query semantics and metric query series creation. Without streams/series, the query can return empty rather than a zero sample. Never use panel defaults to replace empty with zero before checking ingestion.

### 5.4. Using heartbeat logs deliberately

An application or collector can emit a periodic heartbeat log. However, do not generate noisy fake logs in production just to populate panels. If using heartbeats:
- Define the responsible source.
- Use stable messages/labels with low volume.
- Separate application heartbeats from collector heartbeats.
- Monitor ingestion latency.
- Keep retention and tenant scope appropriate.

A collector heartbeat proves the pipeline receives collector heartbeats; it does not prove all application logs are being collected.

### 5.5. Query errors vs. empty streams

Use Query inspector or datasource diagnostics to distinguish:
- Query succeeded yet found no streams/entries.
- Query timed out.
- Loki returned a syntax error.
- Authorization/tenant error.
- Backend unavailable.

Do not use a single No data panel state to lump all error types together.

---

## 6. Tempo: unfound traces do not mean requests never happened

### 6.1. Reasons traces aren't found

Tempo search or trace ID lookups can return empty due to:
- Request was uninstrumented.
- Trace context wasn't propagated.
- Sampling dropped the trace.
- SDK/Collector/exporter dropped spans.
- Trace hasn't been ingested or isn't searchable yet.
- Trace expired past retention.
- Wrong Trace ID format.
- Wrong tenant/datasource/permissions.
- Wrong query scope/time range or attribute filters.

Therefore, "No traces found" only describes search results within current scope and permissions.

### 6.2. Sampling makes trace coverage differ from request coverage

When head/tail sampling keeps only a fraction of traces, failing to find a specific trace does not prove the request didn't occur. Dashboards must respect sampling policies and never use trace counts as request counts without calibration.

### 6.3. Checking propagation

If the gateway has a trace while downstream lacks spans, inspect:
- W3C Trace Context headers.
- Instrumentation on both client and server.
- Async/message context propagation.
- Collector pipelines and exporter status.
- Sampling decisions across services.

A broken trace may appear under a different Trace ID or lack parent-child relationships.

### 6.4. Trace search can lag

A newly sent trace may not appear immediately in Tempo search due to ingest/indexing pipelines. Compare event time, export time, backend ingest, and search visibility before concluding traces are lost.

### 6.5. Never use trace absence as the sole service health signal

Trace sampling and retention mean trace presence is not inherently complete. Use metrics/synthetic checks to assess request populations; use traces to investigate individual requests or retained exemplars.

---

## 7. Heartbeats, synthetic checks, and telemetry coverage

### 7.1. Heartbeats confirm a specific pipeline

A heartbeat metric can be updated periodically by an application, exporter, or collector. Example:

~~~promql
time() - app_heartbeat_timestamp_seconds{service_name="checkout-api"}
~~~

A value near 0 shows the heartbeat timestamp is close to query time. If no series exists, the heartbeat metric itself may be lost; monitor heartbeat presence and scrape status independently.

A collector-emitted heartbeat proves only that the collector runs. To verify the application, the heartbeat must come from the application or a synthetic request exercising the real execution path.

### 7.2. Synthetic checks

Synthetic checks periodically send requests to an endpoint or user journey:
- Verify DNS/TLS/network.
- Verify HTTP responses.
- Measure latency.
- Verify critical dependencies where appropriate.
- Record results in metrics and/or logs.

Synthetic checks supply evidence when user traffic is absent. They do not replace real user monitoring and do not prove every code path is healthy.

### 7.3. Target coverage

If an expected target inventory exists, calculate coverage:

~~~text
coverage = observed healthy targets / expected targets
~~~

For example, with 10 expected targets and only 8 having successful scrape series: coverage is 80%. Dashboards should display both numerator/denominator and the list of missing targets if possible.

Do not compute the ratio solely over currently discovered targets; if discovery drops a whole group, the denominator shrinks too and the ratio still displays 100%. Expected inventory must come from a sufficiently reliable independent source.

### 7.4. Monitoring the telemetry pipeline

Signals to consider:
- Prometheus scrape health and target discovery.
- OpenTelemetry Collector receiver/exporter accepted/refused/sent/failed spans.
- Queue sizes, retries, and dropped telemetry.
- Loki ingestion rate, rejected entries, and distributor/ingester health.
- Tempo received spans, failed exports, and distributor/ingester health.
- Datasource query latency/error rate.

Exact metric names depend on components/versions and deployments. Use each component's official metrics rather than assuming identical names across distributions.

### 7.5. Freshness must be measured at the right layer

Multiple delays can occur:
- Event generated in the application.
- Agent reads log / SDK exports telemetry.
- Collector receives and ships.
- Backend ingests.
- Query/index sees the data.
- Grafana refreshes and renders.

A dashboard measuring only refresh time cannot infer ingestion freshness. For end-to-end freshness, use source event/heartbeat timestamps and check sample visibility.

---

## 8. Designing dashboards that represent missing-data states

### 8.1. Place telemetry coverage near service status

An application dashboard should display:
1. Service health/SLI.
2. Telemetry health/freshness.
3. Target/instance coverage.
4. Traffic/no traffic.
5. Logs/trace availability.
6. Query/data source errors.

Viewers need to know how much data underlies the service status and when it was last updated.

### 8.2. Layout example

~~~text
Application dashboard: checkout-api

Header:
  Service: checkout-api
  Environment: production
  Time range: Last 1 hour
  Last telemetry update: 14:03:10

Row 1 — Service signals:
  Request rate
  Error ratio
  p95 latency
  Synthetic check

Row 2 — Telemetry coverage:
  Prometheus targets: 8 / 8
  Metrics freshness: 12s
  Loki heartbeat age: 18s
  Tempo ingest status: available

Row 3 — Diagnostics:
  Recent logs
  Error traces / exemplars
  Collector drops / scrape failures
~~~

This is a reference layout. Where Tempo uses sampling, "trace availability" should explicitly mean search/ingest status or sample traces, not percentage of all requests traced.

### 8.3. No data messages should guide action

Examples:
- **No data:** No samples for service/environment in this time range. Check traffic, labels, and target discovery.
- **Stale:** Latest sample is 12 minutes old; check scrape/ingestion pipeline.
- **Partial:** 8/10 targets have data; inspect list of missing targets.
- **Query error:** Datasource returned an error; check permissions, tenant, endpoint, and query.
- **No traffic:** Synthetic checks and telemetry heartbeats are active, yet no user requests recorded.

Avoid generic messages like "N/A" when on-call engineers need next steps.

### 8.4. Distinguishing No traffic from No telemetry

| Evidence | Appropriate status |
| --- | --- |
| Synthetic check passes, scrape/heartbeat fresh, request count 0 | No traffic |
| Scrape target lost, heartbeat stale, request metrics empty | Telemetry gap/Unknown |
| Some instances have data, others missing | Partial coverage |
| Query authorization/timeout error | Query error |
| Requests present and SLI within threshold, full coverage | Healthy |
| Fresh data present and SLI exceeds threshold | Degraded |

### 8.5. Displaying last updated timestamps

When displaying "Last updated", clarify whether it is:
- Grafana panel refresh time.
- Latest sample timestamp.
- Event time.
- Backend ingest/receive time.

Never use dashboard refresh time in place of data freshness. Those two timestamps answer two different questions.

### 8.6. Using State timeline/Status history appropriately

State timeline or Status history can show Healthy/Degraded/No data/Unknown over time. State transitions should rely on queries with well-defined missing-data semantics.

Never allow null to be coerced into the "Healthy" enum value. When state is missing, keep gaps or map to Unknown via explicit rules.

### 8.7. Keeping colors consistent

An example convention:
- Green: Healthy, with fresh telemetry.
- Yellow: Degraded or Partial.
- Red: Confirmed failure/critical SLI breach.
- Gray: Unknown/No data.
- Purple/neutral: Query error or dedicated technical state, if defined by design system.

Colors must accompany text labels/icons and descriptions; never rely solely on color given varying accessibility viewing conditions.

### 8.8. Never leave panels blank without context

Every key panel should have:
- Title stating metric/scope.
- Displayed units and time range.
- No-value message.
- Links to datasource/Explore or runbook.
- Clear query error handling.
- Notes on sampling/aggregation where needed.

---

## 9. Grafana alerting: No Data and Error are distinct states

### 9.1. Alert conditions differ from data availability

An alert condition evaluates expressions and thresholds. If a query returns no data, Grafana has no value to compare against the threshold. If a query errors, the expression did not evaluate successfully.

Therefore alert rules must handle separately:
- Normal/Healthy condition.
- Alerting condition.
- No Data.
- Error.

### 9.2. No Data state

In Grafana-managed alert rules, behavior when queries return No Data is configurable. Common options include:
- **No Data:** keep No Data state and notify per routing policy.
- **Alerting:** treat No Data as alerting.
- **Normal/OK:** treat No Data as normal — use only with clear justification and accepted risk.
- **Keep Last State:** retain previous state in certain configs/versions.

Displayed names and choices vary by Grafana version. For critical service alerts, never default No Data to Normal because it can hide telemetry outages.

### 9.3. Error state

When query evaluation hits errors like timeouts, unreachable datasources, or permission errors, alert rules can configure execution error handling separately. Keep Error/Alerting or Keep Last State per operational workflow; never turn a query error into a zero measurement.

### 9.4. Missing series and No Data are not always the same

A query returning some series while missing one specific label set may not count as whole-query No Data. For instance, 9 services have data while the 10th vanishes. Alert rules must know the expected service list to catch individual missing instances/services.

Use expected inventories or per-service heartbeats rather than merely checking whether a broad query returned any series at all.

### 9.5. Alerting on target scrape failures

Example:

~~~promql
up{job="checkout-api"} == 0
~~~

Detects targets discovered yet failing scrapes. To detect vanished series:

~~~promql
absent(up{job="checkout-api"})
~~~

Both cases require different alerts/triage. The second query does not replace an inventory if multiple targets/instances exist.

### 9.6. Alerting on stale telemetry

You can build rules around heartbeat age:

~~~promql
time() - app_heartbeat_timestamp_seconds{service_name="checkout-api"} > 120
~~~

The 120-second threshold is illustrative only. Choose based on heartbeat cadence, evaluation interval, and allowable lag. Also detect completely vanished heartbeat series via inventory/absence checks.

### 9.7. Separate missing-telemetry alerts from service SLIs

Maintain dedicated rules for:
- Service error ratio/latency breaching SLO.
- Prometheus target scrape failures.
- Stale/missing application heartbeats.
- Collector export failures/drops.
- Loki ingestion gaps.
- Tempo ingestion/export health.
- Datasource/query errors if supported by platform.

When telemetry drops, send an "observability data unavailable" alert so on-call engineers know service health cannot be confirmed.

### 9.8. No Data notifications need owners and runbooks

Notifications should state:
- Which datasource/rule has no data.
- Related service/environment/cluster.
- Start time.
- Checked query/labels.
- Dashboard and runbook links.
- Owner responsible for the telemetry pipeline.

Do not broadcast generic No Data alerts across all panels without scope; that creates noise with unclear ownership.

---

## 10. Diagnostic workflow when panels show No data or unexpected zero

### 10.1. Confirm query status first

1. Open panel editor.
2. Inspect datasource and query text.
3. Open Query inspector.
4. Check request, response, status, and errors.
5. Determine whether the query returned empty, null, zero, or an error.
6. Temporarily disable transformations to inspect raw results.
7. Verify time range and dashboard variables.

Do not start by changing No value to 0 or tweaking thresholds.

### 10.2. Check labels and scope

For Prometheus: verify the metric exists, inspect label names/values, inspect selectors after variable interpolation, check scrape targets and `up`.

For Loki: strip line filters first, verify streams/labels, environment, tenant, timestamps, and ingestion/collector status.

For Tempo: try direct Trace ID lookup, check TraceQL scope, sampling, retention, permissions, and confirm traces are ingested/searchable.

### 10.3. Check freshness

Cross-check last sample timestamp, scrape interval, export/ingestion delay, dashboard time range, refresh interval, and backend query visibility.

A wide time range can display old data. Selecting Last 5 minutes when the query only has a 30-minute-old sample should be rendered as stale/no data per freshness rules, not healthy.

### 10.4. Check expected inventory

If a panel aggregates multiple services:
- Pull the expected service/target list from an independent source.
- Compare against actual series present.
- Spot missing services or clusters.
- Calculate coverage against the expected set.
- Separate "no services exist" from "one service dropped out".

An aggregated query returning data does not prove every component has data.

### 10.5. Check transformations

If the query response has data yet the panel is blank:
1. Check frame names and field names.
2. Check Join by field has matching keys.
3. Check Filter data by values.
4. Check Reduce/Group by.
5. Check whether Replace values replaces null/empty.
6. Re-enable transformations one by one and compare results.

Never let a join failure or filter mismatch appear as a service with no traffic.

### 10.6. Document conclusions with confidence levels

An incident note should record panel/query and datasource, service/environment/time range, query status and response type, sample timestamp/freshness, target/instance coverage, cross-checked independent signals, conclusion, and missing evidence.

---

## 11. Practice workflow A — Distinguishing zero from No data

**Objective:** Verify panels do not coerce empty queries into zero.

1. Create a Stat panel on a test dashboard.
2. Query a metric with a genuine zero sample.
3. Confirm the panel shows zero.
4. Select a non-existent label selector.
5. Confirm the query returns empty/no data.
6. Set No value to "Unknown".
7. Add a value mapping for zero samples.
8. Confirm empty results still show Unknown.
9. Test the Replace values transformation.
10. Record the difference between zero samples and empty results.

**Acceptance criteria:** Never use value mappings or no-value defaults to turn empty results into zero.

## 12. Practice workflow B — Detecting lost scrape targets

**Objective:** Distinguish target down from target missing from discovery.

1. Pick a Prometheus job in staging.
2. Query `up{job="..."}`.
3. Note targets with sample 1.
4. Make a test endpoint unscrapable per staging procedures.
5. Observe `up = 0`.
6. Pause target discovery or use a dedicated test target to observe the series disappearing.
7. Compare with `absent(up{job="..."})`.
8. Check expected target inventory.
9. Design two separate alerts for scrape failure and missing target.
10. Restore the target and verify recovery state.

**Acceptance criteria:** Distinguish a known target failing scrapes from a selector with no remaining series.

## 13. Practice workflow C — Designing No data/Partial/Stale dashboards

**Objective:** Build states easy for on-call engineers to understand.

1. Create request rate, error ratio, and p95 latency panels.
2. Add telemetry heartbeat/freshness panel.
3. Add target coverage panel.
4. Set No value text to Unknown/No data.
5. Configure null handling to keep gaps visible on health signals.
6. Create a Partial state when coverage drops below target.
7. Display the latest sample timestamp.
8. Add links to Prometheus/Loki/Tempo Explore.
9. Test empty, stale, and partial queries in staging.
10. Review wording and colors with operators.

**Acceptance criteria:** Viewers can tell service failures apart from observability gaps.

## 14. Practice workflow D — Testing No Data and Error alerts

**Objective:** Verify alert rules do not treat missing data as normal.

1. Create a test alert rule on a metric with data.
2. Define behavior when query returns No Data.
3. Configure No Data state per policy.
4. Trigger a case where the query returns no series.
5. Inspect notification/state history.
6. Trigger a query error or unavailable datasource in a test environment.
7. Inspect execution error state.
8. Verify notifications specify datasource/rule/service.
9. Add runbook link and owner.
10. Restore datasource/query and confirm state returns to normal.

**Acceptance criteria:** No Data and Error are handled explicitly without silently turning into Healthy.

---

## 15. Case study 1 — Error rate 0% because metrics were lost

### Context

A dashboard displays 0% error rate. Request rate and target health are both empty after a rollout.

### Cause

The query used a zero fallback, turning empty vectors into 0. The scrape target had disappeared from discovery.

### Resolution

- Remove zero fallback from health panels.
- Check `up` and target inventory.
- Add heartbeat/freshness panels.
- Represent No data/Telemetry gap.
- Add missing target alerts.

**Lesson:** 0% is meaningful only when queries have valid data and sufficient coverage.

---

## 16. Case study 2 — No traffic overnight

### Context

An internal service receives no user requests between 02:00–04:00. The dashboard shows No data.

### Investigation

- Synthetic checks continue passing.
- Prometheus scrapes and heartbeats are fresh.
- Target coverage is complete.
- Request counters do not increment or lack series because instrumentation initializes lazily on events.
- Logs pipeline still receives heartbeats.

### Conclusion

You can display No traffic when independent telemetry evidence is healthy. Do not mark Healthy solely due to zero error rate.

---

## 17. Case study 3 — One cluster loses telemetry while total stays green

### Context

A dashboard aggregates 3 clusters. Two clusters report normal metrics while the third loses scraping. The total error ratio remains below threshold.

### Cause

Aggregation sums only existing series, unaware a cluster disappeared from results.

### Improvements

- Use expected cluster inventory.
- Display 2/3 coverage.
- Separate Partial from Healthy.
- Alert on cluster heartbeat/target absence.
- Drill down to the missing cluster.

---

## 18. Case study 4 — Empty Loki query due to wrong filters

### Context

The Logs panel has no data while Prometheus shows the service has traffic.

### Cause

Loki uses label `service`, whereas the dashboard query uses `service_name`. A line filter also dropped all logs because the app logs lowercase `error` while the query searched `ERROR`.

### Improvements

- Inspect actual labels.
- Strip line filters to confirm streams.
- Standardize field mappings.
- Use case-insensitive filters only when truly needed.
- Show query errors/No data separately.

---

## 19. Case study 5 — Tempo cannot find trace due to sampling

### Context

A log record contains a trace ID, yet Tempo lookup returns No trace found.

### Possible causes

Sampling dropped the trace, export dropped it, the trace is not searchable yet, or retention expired.

### Resolution

- Check sampling policy.
- Check SDK/Collector export health.
- Verify Trace ID format.
- Check time range/tenant/permissions.
- Use metrics to assess traffic/error populations.

**Lesson:** Never use trace absence to prove a request did not occur.

---

## 20. Case study 6 — Query error displayed as No data

### Context

A Loki panel shows no data after a datasource token expires. The dashboard uses a shared No data message for both empty responses and authorization errors.

### Consequence

Operators inspect the service and deployment while the actual failure sits in datasource credentials.

### Improvements

- Check Query inspector and datasource errors.
- Display Query error separately.
- Include datasource UID/tenant in notification context.
- Assign an owner for credentials/connections.
- Never turn query errors into zero or Healthy.

---

## 21. Case study 7 — Panel continues showing stale samples

### Context

A wide-range dashboard still holds a final metric point from 40 minutes ago. Viewers think the service is healthy.

### Cause

The panel displays the latest sample without a freshness check. Auto-refresh re-runs the query without producing new data.

### Improvements

- Compute sample age.
- Set freshness thresholds matching scrape cadence.
- Show last sample timestamp.
- Transition status to Stale when thresholds are breached.
- Monitor the scrape/ingestion pipeline.

---

## 22. Case study 8 — One service disappears from aggregation

### Context

A dashboard calculates error ratio by summing all services with series. One service stops exposing metrics and drops out of both numerator and denominator.

### Consequence

The overall ratio stays low and fails to reflect that a service lost telemetry.

### Improvements

- Compare against expected service inventory.
- Compute per-service coverage.
- Show Partial when a service is missing.
- Alert on per-service heartbeats/series absence.
- Never treat aggregation over observed series as proof of completeness.

---

## 23. Self-check questions

### Question 1 — Zero

When is an error count of zero a meaningful measurement?

### Question 2 — No data

Does a query returning no series mean the metric value equals zero?

### Question 3 — Null

How does null in a datapoint differ from a query returning no frames?

### Question 4 — Query error

Why must a query timeout never be displayed as Healthy?

### Question 5 — Stale data

How should dashboards represent stale data?

### Question 6 — Partial data

One cluster loses telemetry while two remaining clusters have data. Can the overall status display Healthy?

### Question 7 — Service health

How does Service health differ from Telemetry health?

### Question 8 — No traffic

What evidence is needed to separate No traffic from No telemetry?

### Question 9 — Grafana No value

Should a Stat panel's No value default to 0?

### Question 10 — Value mapping

Why can mapping 0 to Healthy be misleading?

### Question 11 — Null connection

What can connecting lines across nulls hide?

### Question 12 — Transformations

If a query has data yet the panel is blank, what should be checked?

### Question 13 — Prometheus `up`

How does `up = 0` differ from no `up` series?

### Question 14 — `absent()`

What does `absent()` detect?

### Question 15 — `absent_over_time()`

How does `absent_over_time()` differ from `absent()`?

### Question 16 — Zero fallback

Why can `or vector(0)` mask a telemetry gap?

### Question 17 — Rate

Does `rate()` returning empty prove traffic is zero?

### Question 18 — Loki

Does an empty Loki query prove the application isn't logging?

### Question 19 — Tempo

Does failing to find a trace prove the request didn't occur?

### Question 20 — Sampling

How does sampling affect how trace coverage is interpreted?

### Question 21 — Heartbeat

What does a collector-emitted heartbeat prove and what does it not prove?

### Question 22 — Synthetic check

Do synthetic checks replace real user traffic metrics?

### Question 23 — Expected inventory

Why is an expected target/service inventory needed?

### Question 24 — Freshness

Is dashboard refresh time the same as the latest sample timestamp?

### Question 25 — Alert No Data

Should alert rules handle No Data separately from Error?

### Question 26 — Missing series

Can a query with 9/10 services returning data still appear as having data overall?

### Question 27 — Alert absence

Which two situations do `up == 0` and `absent(up)` detect?

### Question 28 — Dashboard status

What conditions must hold before assigning Healthy?

### Question 29 — Logs heartbeat

Do heartbeat logs prove all application logs were ingested?

### Question 30 — Trace health

Why shouldn't found trace counts be used as request counts under sampling?

---

## 24. Reference answers

1. When the query has fresh samples, full coverage, verified traffic/denominator, and the error count is genuinely zero.
2. No. No series means no datapoints; zero is a sample with value 0.
3. Null is a missing field/point inside a frame or series; no frames means no result at the query level.
4. Timeout means measurement failed to evaluate; there is no evidence about service status.
5. Show Stale, last sample age/timestamp, and guidance to inspect ingestion.
6. No. Show Partial and coverage because part of the system is unobserved.
7. Service health evaluates requests/SLIs; Telemetry health evaluates the ability to collect and query evidence.
8. Pipeline/heartbeats/synthetic checks remain fresh with full target coverage, while request counters genuinely do not rise.
9. No, unless the query carries genuine zero samples and semantics are clear.
10. An empty result can default to zero in the panel and get mapped to Healthy despite having no data.
11. Telemetry loss gaps or outages along the timeline.
12. Query frames, join keys, filters, reduce/grouping, null replacement, and transformations.
13. `up=0` is a discovered target whose scrape failed; missing series can mean target vanished or selector/range mismatch.
14. That no series matched the input expression at evaluation time.
15. `absent_over_time` checks for zero samples over a time window; `absent` checks the current instant vector.
16. It turns empty vectors into zero and can mask lost metrics/targets.
17. No. `rate` needs sufficient samples; empty can mean missing series or insufficient samples.
18. No. It may result from selectors/filters/time range/tenant/retention or the ingestion pipeline.
19. No. Sampling, propagation, export, retention, and search delays can prevent a trace from appearing.
20. Traces are sampled per policy and do not necessarily cover all requests.
21. It proves the heartbeat emitter and its delivery pipeline work; it does not prove all application telemetry arrives.
22. No. Synthetic checks supplement with active probes; real user traffic must still be measured separately.
23. To know which components ought to report data yet are missing from results.
24. No. Refresh time is when Grafana ran the query; sample timestamp is when data was recorded.
25. Yes. No Data and query execution Errors have different causes and handling.
26. Yes. Overall queries can return data even when one service drops; inventory and coverage are required.
27. `up==0` detects known targets failing scrapes; `absent(up)` detects selectors with no remaining series.
28. Fresh telemetry, successful queries, full coverage, active measurements, and SLIs within thresholds.
29. No. They only confirm the heartbeat source and its pipeline; other logs can still be dropped.
30. Sampling may retain only a subset of traces, so trace counts do not represent the whole request population.

---

## 25. Pre-publication checklist for application dashboards

### Data semantics

- [ ] Zero and No data are clearly distinguished.
- [ ] Null/missing values do not automatically become zero.
- [ ] Query errors have a dedicated state.
- [ ] Stale data has a freshness threshold.
- [ ] Partial data has a coverage indicator.
- [ ] No traffic is confirmed only using independent telemetry.

### Prometheus

- [ ] Scrape target health panel exists.
- [ ] `up=0` is distinguished from series absence.
- [ ] `absent`/`absent_over_time` used appropriately for their intended purpose.
- [ ] Any zero fallback is justified and backed by a telemetry health panel.
- [ ] Request/error rates have sufficient samples and denominators.
- [ ] Freshness is measured from sample timestamps.
- [ ] Expected targets/services are reconciled.

### Loki and Tempo

- [ ] Empty log queries checked for labels/filters/time range.
- [ ] Loki query errors separated from empty streams.
- [ ] Log heartbeats not treated as proof of all logs.
- [ ] Tempo sampling/retention/propagation accounted for.
- [ ] Trace count never substituted for request count under sampling.
- [ ] Tenant/permissions/datasource UID verified.

### Grafana panels

- [ ] No value displays text such as Unknown/No data.
- [ ] Value mappings never turn empty results into Healthy.
- [ ] Null connection never hides critical gaps.
- [ ] Transformations tested against empty frames.
- [ ] Latest sample timestamp separated from dashboard refresh time.
- [ ] Panels include investigation guidance messages and relevant links.

### Alerting and operations

- [ ] No Data and Error states configured separately.
- [ ] Missing series detected against expected inventory.
- [ ] Telemetry alerts separated from service SLI alerts.
- [ ] Notifications include service/environment/datasource/owner.
- [ ] Runbooks and verification/recovery procedures exist.
- [ ] Dashboard tested with zero, empty, stale, partial, and query error cases.
- [ ] Colors paired with text labels, never relying solely on color.

---

## 26. Summary and references

An application dashboard must faithfully represent system observability:

- **Zero** is a sample with value 0; **No data** is the absence of matching samples.
- **Null**, **Query error**, **Stale**, and **Partial** have distinct meanings and need separate states.
- Prometheus `up`, `absent()`, and `absent_over_time()` help spot scrape failures or series absence, though expected inventories must still be maintained independently.
- Empty Loki queries can result from filters, labels, ingestion, tenants, timestamps, or retention.
- Missing Tempo traces can result from sampling, propagation, export, search delays, or retention.
- Grafana No value, value mappings, null handling, and transformations must preserve data meaning.
- Alerting must handle No Data and Error separately, while catching missing services/targets against expected inventories.
- Only display Healthy when telemetry is fresh, scoped completely, queries succeed, and SLIs are backed by evidence.

The design workflow should be:

**Verify query semantics → check freshness and coverage → separate Service health from Telemetry health → clearly represent No data/Unknown/Partial/Stale → configure alerts → test missing-data scenarios.**

References:

- [Grafana — No data and error states for alert rules](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)
- [Grafana — Configure alert rule evaluation behavior](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/)
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Prometheus — Query functions: absent and absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)
- [Grafana Loki — Query troubleshooting](https://grafana.com/docs/loki/latest/query/troubleshoot-query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)


---

