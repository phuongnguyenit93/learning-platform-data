# Verifying a Dashboard Using a Fault Scenario with Known Outcomes

## 1. Objective: the dashboard must yield verifiable results

In the **Application Dashboards** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. A good-looking dashboard can still be wrong if queries use the wrong labels, units, time ranges, aggregations, or datasources. A reliable way to verify it is to run a **scenario with known inputs and expected outputs**, then check every panel and investigation link.

This lesson uses the `checkout` service in a staging environment. The scenario generates steady load, then deliberately injects higher HTTP 5xx error rates and latency over a defined interval. Learners know in advance the exact request counts, error counts, and latency distribution emitted, enabling independent calculation of expected results outside Grafana.

A dashboard is considered accurate when:

- Queries filter the exact service, environment, version, and time range.
- Request rate, error rate/error ratio, and p95/p99 show accurate values, units, and time windows.
- Annotations mark the exact start/end times of the test fault.
- Logs reveal the intentional errors and include trace IDs where supported by instrumentation.
- Tempo traces show slow or failing downstream spans as designed by the scenario.
- Variables, time pickers, refreshes, No data, and query errors do not mislead viewers.
- Panel numbers match independently calculated expectations within scrape, histogram, and PromQL extrapolation tolerances.

**This is a controlled verification test in staging/lab.** Never run fault injection in production just to "see if the dashboard is right". If no staging environment is available, use fixtures/synthetic datasources and clearly note simulated data.

## 2. Verification model: one known fault, multiple signals

### 2.1. Service context

The `checkout` service receives HTTP requests and calls `inventory` and `orders`. The dashboard must answer:

- How many requests enter `checkout`?
- How many requests return 5xx and what is the ratio?
- How does tail latency change?
- When did the errors start and end?
- Are there matching error logs and trace spans to inspect downstream?

The test environment uses:

| Component | Role | Source |
| --- | --- | --- |
| Grafana | Dashboards, Explore, annotations | Query UI |
| Prometheus | Request counters, histograms, service health | Metrics |
| Loki | Structured application/access logs | Logs |
| Tempo | Distributed traces | Traces |
| Checkout staging | Test endpoint | Application |
| Test driver | Sends predetermined request counts | Lab/load generator |

Use consistent labels: `service=checkout`, `environment=staging`, `version=v-test-1`. If actual label names differ, verify mappings in Explore before testing.

### 2.2. Known fault scenario

The scenario spans 10 minutes, split into two 5-minute windows:

- **Baseline (10:00–10:05 UTC):** 500 requests, 5 requests returning 5xx, low latency.
- **Fault window (10:05–10:10 UTC):** 500 requests, 95 requests returning 5xx, increased latency due to slow downstream `inventory` and partial failures.
- **Total:** 1,000 requests, 100 5xx requests, 10% error ratio.

Place an annotation at 10:05 UTC with text `TEST fault-start checkout inventory delay`; place an end annotation at 10:10 UTC with text `TEST fault-end`. These are test markers, not production deployments.

### 2.3. Predetermined aggregate results

| Metric | Baseline 5 min | Fault window 5 min | Full 10 min |
| --- | ---: | ---: | ---: |
| Requests | 500 | 500 | 1,000 |
| HTTP 2xx | 485 | 395 | 880 |
| HTTP 4xx | 10 | 10 | 20 |
| HTTP 5xx | 5 | 95 | 100 |
| 5xx error ratio | 1% | 19% | 10% |
| Average request rate | 1.6667 req/s | 1.6667 req/s | 1.6667 req/s |
| Average 5xx rate | 0.0167 req/s | 0.3167 req/s | 0.1667 req/s |

Formulas:

\[
\text{Error ratio} = \frac{\text{HTTP 5xx}}{\text{Total HTTP requests}}
\]

\[
\text{Request rate} = \frac{\text{Requests}}{300\text{ seconds}}
\]

The fault window keeps request volume constant to prove the dashboard separates **error ratio** from **traffic**. Looking solely at absolute error counts prevents proper assessment when load shifts.

### 2.4. Known latency results

The scenario emits 500 observations per window. A classic histogram uses cumulative bucket counts as follows:

| Bucket `le` (seconds) | Baseline 5 min | Fault window 5 min |
| --- | ---: | ---: |
| 0.1 | 400 | 100 |
| 0.3 | 470 | 300 |
| 0.5 | 490 | 450 |
| 1.0 | 500 | 500 |
| +Inf | 500 | 500 |
| `_count` | 500 | 500 |

These are **cumulative observation** counts in each bucket. For example, baseline has 470 observations with duration ≤ 0.3s and 490 observations with duration ≤ 0.5s. Histograms record duration for all completed requests in the fixture, including requests returning 5xx.

With `histogram_quantile()` and linear interpolation across classic buckets:

- Baseline p95: rank 475 lies between bucket 0.3s (470) and 0.5s (490), giving **0.35s**.
- Baseline p99: rank 495 lies between 0.5s (490) and 1.0s (500), giving **0.75s**.
- Fault p95: rank 475 lies between 0.5s (450) and 1.0s (500), giving **0.75s**.
- Fault p99: rank 495 lies between 0.5s (450) and 1.0s (500), giving **0.95s**.

These are quantiles computed from a known-bucket histogram fixture, not percentiles from a single trace. When using live Prometheus data, `rate()`/`increase()` extrapolate to sample boundaries and histogram buckets have finite resolution; results may differ slightly. Acceptance criteria should use sensible tolerances, e.g., ±5% for rates on scrape-aligned fixtures and small margins matching bucket resolution for quantiles.

## 3. Preparing the environment and test scope

### 3.1. Verify datasources

Before running the scenario, open Grafana Connections / Data sources or the equivalent datasource settings for your version:

- Prometheus datasource queries metrics from `checkout` staging.
- Loki datasource queries logs from `checkout` staging.
- Tempo datasource opens test request Trace IDs.
- Datasource UIDs and tenants match the dashboard.
- Service account/user has read permissions on required sources.
- Clocks on Prometheus, application, Collector, and backends are synchronized; timestamps are compared in UTC.

Never use production datasources for fault-injection labs. If a source is not installed, mark its corresponding verification steps as **not tested**; never fabricate data and claim the live backend worked.

### 3.2. Verify metric names and labels

In Prometheus Explore, find the metrics actually exported. This lesson uses:

- `http_requests_total` with labels `service`, `environment`, `version`, `code` — HTTP requests counter.
- `http_server_request_duration_seconds_bucket` with labels `service`, `environment`, `version`, `le` — classic histogram bucket.
- `http_server_request_duration_seconds_count` with labels `service`, `environment`, `version` — histogram count.
- `up` with `job=checkout` — target scrape health.

Metric and label names are assumed for the fixture. If the app uses `http_server_requests_total`, `status_code`, `service_name`, or OpenTelemetry resource labels, adjust queries to match the real schema. Do not change instrumentation merely to match example names.

### 3.3. Test run conditions

Record before running:

| Attribute | Fixture value |
| --- | --- |
| Service | `checkout` |
| Environment | `staging` |
| Version | `v-test-1` |
| Scrape interval | `15s` |
| Baseline | `10:00–10:05 UTC` |
| Fault window | `10:05–10:10 UTC` |
| Total requests | `1,000` |
| Expected 5xx | `100` |
| Annotation start/end | `10:05 / 10:10 UTC` |
| Histogram type | Classic cumulative buckets |
| Query range for comparison | `5m` |

Ensure the dashboard time picker covers at least `09:55–10:15 UTC` to see baseline, fault, and recovery/flush. Pick an absolute time range during testing; relative ranges like Last 15 minutes shift while learners compare results.

### 3.4. Running fault injection safely

If using a staging app, inject controlled faults via test-only configuration or mock dependencies:

- Set a fixed proportion of requests to return 5xx during the fault window.
- Add bounded delay to the mock `inventory` to raise latency.
- Keep request rate and payload class constant between baseline and fault.
- Log a test run ID in logs and trace attributes.
- Turn off the fault flag at the end of the scenario and confirm service recovery.
- Set timeouts, rate limits, and time bounds; assign an observer and a kill switch.

Never run data-deletion commands, kill production workloads, exhaust connection pools, or intentionally break shared dependencies. If the test driver cannot guarantee exactly 500 requests per window, record actual counts and compute expected values from what was actually sent/received.

### 3.5. If no staging backend is available

You can use a static fixture from a test datasource or prepared table/CSV data. Keep timestamps, counts, bucket values, and expected results intact. When reporting, write **synthetic fixture validated**; do not report **Prometheus/Loki/Tempo integration passed** unless live backends were queried.

## 4. Generating metric fixtures and computing expected results independently

### 4.1. Request counter by status code

Counters are cumulative values. The table below records **counter values at window boundaries**:

| Metric series | 10:00 | 10:05 | 10:10 | Baseline delta | Fault delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| `code=200` | 0 | 485 | 880 | 485 | 395 |
| `code=400` | 0 | 10 | 20 | 10 | 10 |
| `code=500` | 0 | 5 | 100 | 5 | 95 |
| **Total** | **0** | **500** | **1,000** | **500** | **500** |

In the fixture, counters increment steadily over time and Prometheus scrapes every 15 seconds. Deltas serve to compute expected results; rate panels are checked over corresponding 5-minute windows. If scrapes drop or counters reset, investigate scrapes/series before comparing numbers.

### 4.2. Classic histogram cumulative counters

| Series | 10:00 | 10:05 | 10:10 | Baseline delta | Fault delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| `_bucket le=0.1` | 0 | 400 | 500 | 400 | 100 |
| `_bucket le=0.3` | 0 | 470 | 770 | 470 | 300 |
| `_bucket le=0.5` | 0 | 490 | 940 | 490 | 450 |
| `_bucket le=1.0` | 0 | 500 | 1,000 | 500 | 500 |
| `_bucket le=+Inf` | 0 | 500 | 1,000 | 500 | 500 |
| `_count` | 0 | 500 | 1,000 | 500 | 500 |

Buckets must be cumulative along `le`: the value at 0.3 cannot be less than at 0.1; `+Inf` equals total observations. If live data violates this, inspect instrumentation/exporters/schemas before trusting quantiles.

### 4.3. Calculate by hand before opening the dashboard

Baseline:

\[
500/300 = 1.6667\text{ requests/s}
\]

\[
5/500 = 0.01 = 1\%
\]

Fault:

\[
500/300 = 1.6667\text{ requests/s}
\]

\[
95/500 = 0.19 = 19\%
\]

Full 10 minutes:

\[
1000/600 = 1.6667\text{ requests/s}
\]

\[
100/1000 = 0.10 = 10\%
\]

Fault 5xx rate:

\[
95/300 = 0.3167\text{ errors/s}
\]

Holding request rate constant while 5xx ratio jumps from 1% to 19% is an important check: the errors are not simply a panel showing higher traffic.

### 4.4. Calculate p95/p99 from buckets

Classic histogram quantiles use rank `q × observations` and interpolate within the bucket containing that rank:

| Window | Quantile | Rank | Bucket containing rank | Result |
| --- | ---: | ---: | --- | ---: |
| Baseline | p95 | 475 | 0.3–0.5s: 470→490 | 0.35s |
| Baseline | p99 | 495 | 0.5–1.0s: 490→500 | 0.75s |
| Fault | p95 | 475 | 0.5–1.0s: 450→500 | 0.75s |
| Fault | p99 | 495 | 0.5–1.0s: 450→500 | 0.95s |

These are results per fixture interpolation. With classic histograms, quantiles cannot be more accurate than bucket resolution and assume uniform distribution within each bucket. Never compare histogram p95 against a single trace's duration and demand they match.

## 5. Building the panels to be tested

### 5.1. Request rate

Illustrative query in the test dashboard, with a fixed 5-minute window for comparison:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1"
    }[5m]
  )
)
~~~

Expected baseline and fault are both roughly **1.6667 requests/s**. The panel uses Time series, unit `requests/sec`. Once fixture tests pass, shared dashboards can replace fixed selectors with variables and `$__rate_interval`; note that query step/range differences can slightly alter values.

### 5.2. 5xx error ratio

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1",
      code=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1"
    }[5m]
  )
)
~~~

Expected:

- Baseline: **0.01**, equivalent to **1%**.
- Fault: **0.19**, equivalent to **19%**.

Set Grafana Unit **Percent (0.0–1.0)**; do not multiply by 100. An example threshold of 5% is illustrative for the lab only, not a default production/SLO threshold.

### 5.3. Absolute error rate

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="staging",
      version="v-test-1",
      code=~"5.."
    }[5m]
  )
)
~~~

Expected baseline **0.0167 errors/s**, fault **0.3167 errors/s**. Unit `requests/sec` or `errors/sec` per dashboard naming convention. Place this panel beside error ratio so viewers distinguish error velocity from error percentage.

### 5.4. p95 and p99 latency

p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        service="checkout",
        environment="staging",
        version="v-test-1"
      }[5m]
    )
  )
)
~~~

p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        service="checkout",
        environment="staging",
        version="v-test-1"
      }[5m]
    )
  )
)
~~~

Raw unit is **seconds**. Expected baseline p95 **0.35s**, p99 **0.75s**; fault p95 **0.75s**, p99 **0.95s**. Queries preserve `le` in aggregation. If the metric is a native histogram, classic `_bucket` queries do not apply verbatim; check Prometheus/Grafana versions and native histogram support.

### 5.5. Scrape health and sample count

Check `up` to avoid misreading missing data as zero:

~~~promql
up{job="checkout", environment="staging"}
~~~

Count observations in the window:

~~~promql
sum by (service) (
  increase(
    http_server_request_duration_seconds_count{
      service="checkout",
      environment="staging",
      version="v-test-1"
    }[5m]
  )
)
~~~

Expected roughly **500 observations/5m** per window. `increase()` is an extrapolated estimate; cross-check against actual event counts and scrape health. If `up=0` or sample counts are missing, never conclude the dashboard is reporting zero latency/errors.

## 6. Adding annotations and verifying timestamps

### 6.1. Create two test markers

Use two point annotations or one region annotation if supported by your Grafana version:

| Event time UTC | Text | Tags |
| --- | --- | --- |
| 10:05 | `TEST fault-start checkout inventory delay` | `test, service:checkout, env:staging, run:known-failure-01` |
| 10:10 | `TEST fault-end checkout inventory delay` | `test, service:checkout, env:staging, run:known-failure-01` |

Annotations can be created manually in the dashboard or loaded via the Grafana Annotations API. When using the API, the `time` field usually requires Unix milliseconds; check schema per Grafana version. For 10:05 UTC on the test date, use the timestamp computed from actual event time—never enter local time as UTC.

### 6.2. Verify annotations

- Start marker sits on the boundary between baseline and fault window.
- End marker sits on the boundary ending the fault window.
- Both markers share the same test run ID, service, and environment.
- Switching dashboard timezone from UTC to `Asia/Ho_Chi_Minh` still represents the exact same instant.
- Markers are not filtered out by annotation queries or dashboard variables.
- Annotations do not appear on production dashboards if the event source is staging-only.

If annotations are recorded only when the pipeline sends the request rather than at event time, network delays/retries can shift markers. Store both event time and ingestion time in event sources when auditability is needed.

### 6.3. Markers are reference points, not expected signals

Do not require error ratio to jump on the exact pixel of the marker. Rate queries use sliding windows, Prometheus scrapes periodically, and the test driver distributes requests over time. Use markers to frame regions for comparison; interpret panels alongside query step and scrape cadence.

## 7. Verifying known logs and traces

### 7.1. Structured logs in the fixture

To test Loki correlation, each failed response in the fixture emits a log event with fields:

| Field | Example value | Purpose |
| --- | --- | --- |
| `timestamp` | `10:07:12 UTC` | Error time |
| `test_run_id` | `known-failure-01` | Identifies test run |
| `service` | `checkout` | Emitting service |
| `environment` | `staging` | Environment |
| `version` | `v-test-1` | Version |
| `request_id` | `req-000731` | Specific request |
| `trace_id` | valid trace ID if kept by tracing | Tempo link |
| `status_code` | `500` | HTTP outcome |
| `error_type` | `inventory_timeout` | Injected error category |
| `message` | `inventory request timed out` | Short explanation |

LogQL example filtering error logs by test run:

~~~logql
{service_name="checkout", environment="staging"}
| json
| test_run_id="known-failure-01"
| status_code="500"
~~~

Stream labels and JSON fields must match the real log schema. If `environment` or `service` lives inside the JSON body rather than Loki stream labels, adjust the initial selector accordingly.

**Known result:** the fixture has 100 HTTP 5xx responses and exactly one error log event per response, so the query returns 100 events when logs aren't sampled/filtered. In production, log lines can be more or fewer than requests due to retries, batching, sampling, and log levels; never use log line counts as the request denominator.

### 7.2. Trace fixture and sampling

For tests with tracing, enable 100% sampling in staging and cap load so individual traces can be inspected. Each request has one trace ID, a root SERVER span at `checkout`, and a client span calling `inventory`. During the fault window, failing or slow requests show downstream spans carrying error status or delayed duration per test design.

Expected in the fixture:

- 1,000 root traces if every request emits one root trace and the pipeline keeps 100%.
- 100 traces marked with 5xx responses if instrumentation records error status.
- Traces in the fault window show `inventory` client/server spans longer than baseline per injected delay.
- Logs with `trace_id` open the matching trace in Tempo.
- Caller CLIENT and callee SERVER have distinct Span IDs while sharing the same trace context when propagation works.

If sampling is below 100%, do not expect Tempo to hold all 1,000 traces. Record the sampling ratio and actual trace counts; Prometheus counters remain the verification source for request/error counts.

### 7.3. Looking up traces by ID and inspecting the waterfall

1. Pick an error log event containing `trace_id`.
2. Open the Tempo datasource in Explore and look up directly by ID.
3. Verify service, root span, span kind, parent ID, status, and timestamps.
4. Compare `checkout`'s client span with `inventory`'s server span.
5. Inspect `inventory` duration and error events/attributes.
6. Compare one baseline trace with one fault-window trace.
7. If a trace is missing, check sampling, tenant, retention, Collector/exporter, and context propagation before concluding the request didn't exist.

Trace duration is span elapsed time, not CPU time. A trace represents a single request; use metrics to evaluate the total population.

To search multiple service traces in Explore, use a basic TraceQL selector:

~~~traceql
{ resource.service.name = "checkout" }
~~~

If instrumentation records `test_run_id` as a resource attribute, add the matching condition per actual schema. TraceQL search helps locate matching traces; trace IDs taken from logs remain the clearest lookup for a specific request.

### 7.4. Connecting logs and traces

In Grafana, configure Loki derived fields/data links so `trace_id` fields open Tempo if datasource mapping supports it. Verify links retain the right Tempo datasource UID and trace ID. Without UI links, copy the ID and look it up manually to inspect trace contents.

Never synthesize links from `request_id` to trace ID via string concatenation without a real mapping. When trace IDs are missing, matching by service/environment/version/time range provides only scope-level correlation.

## 8. Test execution and dashboard reading workflow

### 8.1. Capture initial state

Before fault injection:

- Select staging dashboard and datasources.
- Select `service=checkout`, `environment=staging`, `version=v-test-1`.
- Select an absolute time range covering both baseline and fault.
- Inspect request rate, 5xx ratio, p95/p99, and scrape health panels.
- Record actual counter values and histogram samples at start time.
- Confirm annotations from old test runs are not mixed into the time range.

### 8.2. Run baseline

Send exactly 500 requests over 5 minutes, holding load and payload class steady. After scrape/flush:

- Total request delta approx 500.
- 5xx delta equals 5.
- Error ratio approx 1%.
- Request rate approx 1.6667 req/s.
- p95 approx 0.35s and p99 approx 0.75s.
- Loki logs show 5 error events per fixture.
- Tempo holds traces per published sampling policy.

Record results before turning on the fault flag. This is your control/baseline for comparison.

### 8.3. Run fault window

Enable the test-only fault on mock `inventory` and continue sending 500 requests over 5 minutes. Create the `fault-start` annotation at 10:05 UTC. After scrape/flush:

- Request delta approx 500; request rate stays approx 1.6667 req/s.
- 5xx delta equals 95; error ratio approx 19%.
- 5xx rate approx 0.3167 errors/s.
- p95 approx 0.75s; p99 approx 0.95s.
- Logs show the injected `error_type`.
- Traces in the fault window show slow/failing downstream `inventory` spans as designed.

If request rate shifts sharply, the test did not hold load constant; do not apply expected ratios/latencies before checking actual counts.

### 8.4. End and verify recovery

Disable the fault flag and create the `fault-end` annotation at 10:10 UTC. Run an extra recovery window if required by the lab. Do not merge recovery into the 5-minute fault window when computing expected values.

Verify:

- Error ratio returns to baseline or the expected recovery level.
- p95/p99 drops once the sliding window no longer contains fault samples.
- Logs stop emitting the injected `error_type`.
- New traces no longer exhibit the injected downstream delay.
- Test run IDs and annotations are preserved for reproducibility.

Rate panels may decline gradually because sliding windows still include fault-window samples. Do not mistake that lag for a broken dashboard.

### 8.5. Check Query Inspector

For each key panel, open Query Inspector and inspect:

- Final query after Grafana substitutes variables/macros.
- Datasource UID and query type.
- Start/end time, step, and range selector.
- Response series, labels, timestamps, and raw values.
- Query warnings/errors, timeouts, and returned point counts.

If the expected query uses `5m` yet the dashboard macro interpolates to `1m` or `10m`, numbers no longer compare directly to the fixture table. During testing, pin `5m` for verification; afterward test the macro on production-like dashboards.

## 9. Verifying dashboard variables, time picker, and panel settings

### 9.1. Service/environment/version variables

Test sequentially:

| Test | Input | Expected result |
| --- | --- | --- |
| Default | `checkout` / `staging` / `v-test-1` | Fixture data present |
| Wrong service | `payment` / `staging` | No data or `payment` series; never show `checkout` |
| Wrong environment | `checkout` / `production` | Never pull `staging` data |
| Wrong version | `checkout` / `staging` / `v-old` | No data if version doesn't exist |
| Multi-value | `checkout` and another service | Series cleanly separated by service, never wrongly merged |
| All | All services in `staging` | Shows only data belonging to `staging` |

Verify multi-value variables escape properly per datasource. For Prometheus, regex selectors and regex variable formatting typically fit; do not copy this syntax blindly to SQL/LogQL without checking.

### 9.2. Time picker and query step

- Baseline 5 minutes shows the baseline window.
- Fault 5 minutes shows the fault window.
- Combined 10 minutes shows 1,000 total requests and 100 errors per fixture.
- Intervals with no data show No data by design.
- Switching timezone changes time labels only, not event data.
- Query step must have sufficient resolution; avoid overly coarse steps that hide spikes.
- Refresh interval must not be shorter than backends can sustain.

When using `rate`, each point estimates over the range window ending at evaluation time. A point at 10:07 with `rate[5m]` reflects roughly 10:02–10:07, not just requests at 10:07.

### 9.3. Units, legends, thresholds, and tooltips

- Request rate: `requests/sec`.
- 5xx rate: `errors/sec` or `requests/sec` with clear naming.
- Error ratio raw 0–1: `Percent (0.0–1.0)`.
- Latency histogram: `seconds` or `milliseconds` matching raw values.
- Request counts: `requests`, not `requests/sec`.
- Legends include `service`/`version`/`environment` when comparing groups.
- 5% threshold in the lab is illustrative only; never treat as a default SLO.
- Tooltips show timestamp, raw value, and series labels sufficient for investigation.

Verify panels do not multiply by 100 twice, assign `ms` units to `seconds` values, or assign `requests/s` to `increase`/counts.

### 9.4. No data, zero, and query errors

| Result | Interpretation | Test to run |
| --- | --- | --- |
| Value 0 | Valid series/samples exist with value 0 | Send traffic with zero errors |
| No data | No series or insufficient samples/range | Select non-existent version or empty time range |
| Query error | Datasource/query failed to run | Use unavailable test datasource or invalid query in lab |
| Stale value | Stat/transform retains old value | Check Last not null, refresh, and last sample timestamp |

Do not configure every No data to turn into zero just to make panels look tidy. A downed scrape target or unexported metric is not zero errors.

## 10. Test cases and acceptance criteria

### 10.1. Core test matrix

| ID | Scenario | Expected result | Pass when |
| --- | --- | --- | --- |
| DB-01 | Baseline 500 requests | 5xx=5, ratio=1%, p95=0.35s, p99=0.75s | Panels match fixture within tolerance |
| DB-02 | Fault window 500 requests | 5xx=95, ratio=19%, p95=0.75s, p99=0.95s | Panels show rising errors and latency |
| DB-03 | Compare request rate | 1.6667 req/s in both windows | Volume is not misread as the cause |
| DB-04 | Total 10 minutes | 1,000 requests, 100 5xx, ratio=10% | Total counts and ratio match |
| DB-05 | Start/end annotations | 10:05 and 10:10 UTC | Markers align on time, service, environment |
| DB-06 | Loki logs | 5 baseline error events, 95 fault | Test run and status filters accurate |
| DB-07 | Tempo trace | Trace ID opens, downstream span matches fault design | Parent-child, status, duration plausible |
| DB-08 | Wrong variable | No data/other series | No `checkout` staging data leaked |
| DB-09 | Empty time range | No data | Does not display stale value as live |
| DB-10 | Scrape target down | `up=0` or missing | Dashboard reflects telemetry health |
| DB-11 | Recovery | Errors/latency drop after fault window | Sliding window interpreted accurately |
| DB-12 | Query Inspector | Query/step/range/labels accurate | Results are reproducible |

### 10.2. Tolerances and grading

With a fixture aligned to a 15s scrape interval, initial tolerances can be set to:

- Request rate/error rate: ±5% vs. expected values.
- Error ratio: ±0.5 percentage points if the fixture distributes requests slightly unevenly.
- Histogram p95/p99: matches bucket-interpolated value; allow minor margin for resolution and sample boundaries.
- Counts: compare actual counter deltas against test driver counts; do not expect extrapolated `rate` to equal exact integers.
- Timestamps: annotations must align on event time; UI display may shift timezone while the instant stays unchanged.

If results exceed tolerances, inspect actual request counts, scrape gaps, counter resets, query range, step, bucket monotonicity, labels, and instrumentation. Never relax tolerances just to force a pass.

### 10.3. Overall dashboard PASS criteria

The dashboard passes when:

1. All required panels query the right datasources and scope.
2. Baseline/fault values match the fixture within documented tolerances.
3. Error ratio, error rate, and request rate have clearly distinct semantics/units.
4. p95/p99 keep proper histogram labels/buckets and units.
5. Annotations sit on exact event times and filter by service/environment.
6. Logs/traces link via real IDs; if absent, limitations are clearly documented.
7. Variables/time picker/No data/query errors do not yield false conclusions.
8. Results are reproducible from test run ID, queries, time range, and fixture version.

## 11. Common pitfalls when dashboards don't match scenarios

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Request rate is 0 | Wrong metric/label, empty time range, target unscraped | Check raw series, `up`, Query Inspector, and scrape health |
| Error ratio always 0 | Status label fails regex, metric counts only successes, numerator wrong scope | Inspect actual `code`/`status` series and raw counter deltas |
| Error ratio > 100% | Numerator and denominator differ in population or unit scaled by 100 twice | Match service/environment/version/window; check raw ratio |
| Request rate rises yet count mismatches | Query step/range, scrape gap, or counter reset | Check samples, resets, and actual test driver counts |
| p95/p99 don't match fixture | Missing bucket labels, wrong aggregation, quantile interpolation, mismatched observations | Check cumulative buckets, `le`, `_count`, and query range |
| p95 lower than expected despite slow trace | Trace is one request, histogram aggregates many; sampling/route mix | Compare matching population, route, and status; never force quantile to equal trace duration |
| Shifted annotation time | Unix seconds vs. milliseconds or UTC/local mix-up | Compare absolute event timestamps |
| Marker missing | Annotation query disabled, time range, or filter excludes marker | Check dashboard settings, tags, query, and panel visualization |
| More logs than 5xx count | Retries, multiple log events per request, parser/filter | Correlate `request_id`; never use log lines as denominator |
| Tempo missing traces | Sampling, propagation, Collector/exporter, tenant, or retention | Check sampling, trace ID, pipeline, and backend |
| `All` variable makes queries heavy | Broad regex, high cardinality, missing scope limits | Check variable query, labels, and Query Inspector |
| Dashboard passes staging yet fails prod | Different metric schema/labels/versions, scrape intervals, permissions | Check datasource configs and instrumentation; never copy fixture assumptions blindly |
| Stat still shows old number when backend disconnects | Last not null or stale data handling | Check refresh, null handling, and last sample timestamp |
| Fault marker accurate yet metrics flat | Fault flag inactive, test driver sending wrong traffic, panel using wrong datasource | Check app state, actual requests, and raw queries |

### 11.1. Ordered debugging to avoid fixing the wrong layer

1. Confirm the test driver actually sent the intended request counts.
2. Inspect application response counts and structured logs.
3. Inspect raw Prometheus counters/histogram samples.
4. Check scrape health and counter resets.
5. Check query selectors, time range, range vectors, steps, and aggregations.
6. Check units/formats/thresholds/transformations.
7. Check annotations and timezones.
8. Check Loki/Tempo using `request_id`/`trace_id`.
9. Only after verifying all layers above, modify panels/dashboards.

Never tweak thresholds to force charts to resemble expected results when inputs or queries are wrong.

## 12. Hands-on lab A — calculating expected values before viewing the dashboard

### 12.1. Problem statement

A staging `checkout` receives 500 requests in baseline and 500 requests in the fault window. Baseline has 485 HTTP 2xx, 10 HTTP 4xx, 5 HTTP 5xx. Fault window has 395 HTTP 2xx, 10 HTTP 4xx, 95 HTTP 5xx. Each window lasts 300 seconds.

Classic histogram cumulative counts:

| Bucket | Baseline | Fault |
| --- | ---: | ---: |
| `le=0.1` | 400 | 100 |
| `le=0.3` | 470 | 300 |
| `le=0.5` | 490 | 450 |
| `le=1.0` | 500 | 500 |
| `le=+Inf` | 500 | 500 |

### 12.2. Questions

1. Calculate request rate for each window.
2. Calculate 5xx error rate in requests/second.
3. Calculate error ratio for baseline, fault, and the full 10 minutes.
4. Calculate p95/p99 via classic histogram interpolation.
5. If Grafana computes fault error ratio as 0.19 yet Unit `Percent (0–100)` renders `0.19%`, what is wrong?
6. If the p95 query drops `le` from aggregation, is the result trustworthy?
7. If the dashboard shows a 19% error ratio while Tempo finds only 40 traces, can we conclude the metric is wrong?

### 12.3. Answers

- Request rate per window: `500/300` = **1.6667 requests/s**.
- Baseline 5xx rate: `5/300` = **0.0167 errors/s**.
- Fault 5xx rate: `95/300` = **0.3167 errors/s**.
- Baseline error ratio: `5/500` = **1%**.
- Fault error ratio: `95/500` = **19%**.
- Total error ratio: `(5+95)/(500+500)` = **10%**.
- Baseline p95/p99: **0.35s / 0.75s**.
- Fault p95/p99: **0.75s / 0.95s**.
- Raw ratio `0.19` requires Unit `Percent (0.0–1.0)` to display `19%`; Unit `Percent (0–100)` applies when the query already multiplies by 100 and returns raw `19`.
- Classic histograms must keep label `le` in aggregation. Dropping `le` removes bucket boundaries and quantiles no longer compute accurately.
- 40 traces can result from sampling or pipeline drops; Prometheus request counters and Tempo trace populations differ. Inspect sampling/ingest rather than assuming the metric is wrong.

**Acceptance criteria:** compute counts/rates/ratios/quantiles accurately, identify exact units, and explain why trace count does not equal request count.

## 13. Hands-on lab B — verifying an existing dashboard

### 13.1. Context

A `checkout` dashboard has four panels: Request rate, 5xx error ratio, p95 latency, and Recent errors. The dashboard has `service`/`environment`/`version` variables and an annotation query reading test events.

You are given fixture `known-failure-01` from the earlier sections. Test the dashboard without immediately editing queries when results differ from expectations.

### 13.2. Tasks

1. Record datasource UIDs and scope of each panel.
2. Select absolute time range `10:00–10:10 UTC` and verify both annotations.
3. Run baseline/fault queries separately with the same `5m` window.
4. Compare request rate and error ratio against expected values.
5. Open Query Inspector and record final queries, step, range, and labels.
6. Switch `service` to `payment`; confirm `checkout` no longer appears.
7. Switch `environment` to `production`; confirm staging data is not mixed in.
8. Open an error log and use its trace ID to look up in Tempo.
9. Verify No data using an empty time range.
10. Write a dashboard PASS/FAIL conclusion with evidence.

### 13.3. Test report template

| Field | Required content |
| --- | --- |
| Test run ID | `known-failure-01` |
| Dashboard UID | Actual dashboard UID |
| Datasource UIDs | Prometheus, Loki, Tempo |
| Service/environment/version | `checkout / staging / v-test-1` |
| Absolute time range | `10:00–10:10 UTC` |
| Expected | 1,000 requests, 100 5xx, 10%, fault p95 0.75s |
| Actual | Readings from panels/Explore |
| Query evidence | Query Inspector output or saved queries |
| Log/trace evidence | `request_id`, `trace_id`, `error_type` |
| Result | `PASS / FAIL / NOT TESTED` |
| Limitation | Sampling, missing datasource, scrape gap, or fixture-only |

Do not mark PASS without running the test; if using offline fixtures only, explicitly note fixture-only.

## 14. Checklist before accepting a dashboard

- [ ] Scenario has clearly recorded inputs, timestamps, and expected outcomes.
- [ ] Fault injection runs only in controlled staging/lab environments.
- [ ] Test driver counts match request counter deltas.
- [ ] Service, environment, version, and datasource scopes are accurate.
- [ ] Request rate, 5xx rate, and error ratio are clearly separated.
- [ ] Numerator/denominator share the same population and time window.
- [ ] Counters take `rate` before aggregation.
- [ ] Histogram buckets are cumulative, preserve `le`, and have matching `_count`.
- [ ] p95/p99 are computed from histograms with accurate units and stated tolerances.
- [ ] Annotations use UTC event times and render accurately across timezones.
- [ ] Loki logs carry test run ID/request ID; log line count is never used as request count.
- [ ] Tempo traces are verified by trace ID; sampling policy is documented.
- [ ] Variables, multi-value, All, and invalid values are tested.
- [ ] Time picker, query step, refresh, and range vectors are tested.
- [ ] No data, zero, stale value, and query error states are distinguished.
- [ ] Query Inspector confirms final queries, labels, step, and datasources.
- [ ] Dashboard results are reproducible from fixture/test run ID.
- [ ] PASS/FAIL outcomes include evidence and documented limitations.
- [ ] Dashboard provisioning/permissions are checked if managed as code.
- [ ] Live integration is never reported as PASS when only synthetic fixtures were checked.

## 15. Official references

- Grafana — Dashboards: https://grafana.com/docs/grafana/latest/dashboards/
- Grafana — Explore: https://grafana.com/docs/grafana/latest/explore/
- Grafana — Query Inspector: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/
- Grafana — Annotations: https://grafana.com/docs/grafana/latest/dashboards/annotations/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- Prometheus — Histograms and summaries: https://prometheus.io/docs/practices/histograms/
- Prometheus — Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Sampling: https://opentelemetry.io/docs/concepts/sampling/

Menu names, datasource settings, and query behaviors depend on Grafana, Prometheus, Loki, Tempo, and plugin versions. Examples in this lesson are **hypothetical fixtures**; only confirm live integration after querying configured backends and saving evidence from the test environment. STEP 4 writes content only; technical Content QA belongs to STEP 6 NEW.
