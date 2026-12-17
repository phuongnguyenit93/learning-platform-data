# Reading Latency Percentiles, Impact, and Selecting Operations to Investigate

In the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module, this lesson explains how to read latency percentiles and the Impact metric to decide which service or operation to investigate first. Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data in Collector pipelines, stores traces, and provides query capabilities. When there are many services and thousands of operations, operators need to combine request counts, error rates, latency distributions, and detailed traces to pinpoint where users are being impacted.

The p50, p95, and p99 percentiles describe different positions in the duration distribution. They help detect latency in typical requests as well as the slow tail. Impact is a prioritization signal that must be interpreted according to the definition of the specific UI or metrics source in use. Do not pick only the operation with the highest p99: a rare operation may have a large p99 while affecting very few requests, whereas an operation with a moderate latency increase and very high traffic can affect far more users.

## 1. Starting from the RED Metrics Suite

When monitoring a service, examine the three metric groups commonly called RED:

- **Rate:** request rate or number of calls per unit of time.
- **Errors:** number or percentage of failed requests.
- **Duration:** request processing time, typically represented by histograms and percentiles.

The three groups complement one another. Rate shows traffic scale; Errors show failure severity; Duration shows processing time. A service with elevated p95 receiving only a few requests per minute has a different impact scope than a service with a slight p95 increase receiving thousands of requests per second.

In a Jaeger v2 environment, service monitoring metrics are typically generated from span telemetry by the OpenTelemetry Collector, exported to a compatible metrics backend, and queried by the Jaeger UI or observability tool. Actual configuration determines metric names, labels, span filters, and calculations. Confirm the service, operation, span kind, and environment used on the dashboard before comparing numbers.

A basic monitoring table can include:

| Metric | Question to answer |
|---|---|
| Request rate | How many requests per second does the service or operation receive? |
| Error rate | What percentage of requests fail? |
| p50 latency | How long does a typical request take? |
| p95 latency | At what duration does the slowest 5% of requests begin? |
| p99 latency | Is the slowest tail increasing abnormally? |
| Impact | What scale or severity of impact does this service/operation have as defined by the dashboard? |

Do not use a single metric in isolation to conclude whether a service is healthy or failing. For instance, a low error rate does not guarantee good latency; a stable p50 does not rule out a surging p99; a falling request rate may reflect lower traffic or failures preventing requests from reaching the service.

## 2. Understanding p50, p95, and p99

A percentile is the threshold value at or below which a given proportion of observations falls. For latency:

- **p50** is the median: roughly half of requests have a duration not exceeding this value.
- **p95** is the threshold where roughly 95% of requests have a duration not exceeding it; the remaining ~5% lie on the slower side.
- **p99** is the threshold where roughly 99% of requests have a duration not exceeding it; the remaining ~1% lie on the slower side.

For example, an operation has:

| Percentile | Latency |
|---|---:|
| p50 | 90 ms |
| p95 | 650 ms |
| p99 | 1,800 ms |

Interpretation:

- Requests in the middle of the distribution typically finish in around 90 ms.
- 95% of requests have a duration not exceeding roughly 650 ms in the observed set.
- Roughly the slowest 1% of requests have durations at or above the p99 region, with exact interpretation depending on the quantile calculation rule and tie handling.

p95 and p99 are not maximum durations. Nor do they mean every request takes at least that long. If p50 is low while p95 is high, most requests may be working normally while a small group is slow. If p50, p95, and p99 all rise together, the issue may be affecting the entire distribution more broadly.

Treat percentiles as descriptors of a distribution, not three independent measurements of the same request. A high p99 does not tell you which request was slow or which service caused it; you must query traces to identify representative requests in the tail.

## 3. Reading the Gap Between Percentiles

The gap between p50, p95, and p99 helps identify the shape of the distribution:

**Low p50, high p95 and p99**

Most requests are fast, but there is a long tail. Possible causes include an occasionally slow dependency, periodic connection pool exhaustion, retries, lock contention, or a subset of requests with large payloads.

**p50, p95, and p99 rising together**

Latency is increasing across the board. Check changes in load, CPU, memory, queues, databases, and shared dependencies. The service may be under-provisioned or an underlying component may be slowing down most requests.

**Stable p50, rising p95, relatively unchanged p99**

A group of requests in the middle-to-tail region of the distribution may have shifted. Check workload changes, operation mix, and sample counts before blaming a dependency.

**p99 fluctuating sharply during low traffic**

When sample counts are small, a few unusual requests can swing high percentiles significantly. Expand the time window or view request counts alongside percentiles to avoid drawing conclusions from too small a sample.

Example comparing two windows:

| Metric | Before incident | During incident |
|---|---:|---:|
| Request rate | 900 req/s | 1,050 req/s |
| Error rate | 0.2% | 0.3% |
| p50 | 80 ms | 85 ms |
| p95 | 300 ms | 1,100 ms |
| p99 | 700 ms | 2,400 ms |

p50 is nearly unchanged while p95 and p99 surge. This pattern suggests a subset of requests is slow rather than all requests slowing down equally. Next, group by operation, status, deployment zone, or request type to locate the affected subset.

## 4. How Percentiles Are Generated from Histograms

Metrics systems commonly store duration distributions using histograms. A histogram records the number of observations within duration buckets; the backend can use bucket counts to estimate quantiles over the query window.

An illustrative histogram:

| Duration bucket | Cumulative request count |
|---|---:|
| ≤ 100 ms | 4,000 |
| ≤ 250 ms | 7,800 |
| ≤ 500 ms | 9,300 |
| ≤ 1 s | 9,850 |
| ≤ 2 s | 10,000 |

From this distribution, p50, p95, and p99 can be estimated by interpolating within the corresponding bucket. Accuracy therefore depends on bucket boundaries, sample count, and how the backend computes quantiles. Overly sparse buckets in the tail can make p99 inaccurate; design buckets to fit your SLOs and actual latency distribution.

If using Prometheus histograms, quantiles are typically calculated from aggregated buckets using the histogram quantile function. Do not average per-pod p95 values to derive a service-wide p95. Quantiles are not linearly additive: sum the bucket counts across the dimensions you want to aggregate first, then compute the quantile over the combined distribution.

Illustrative PromQL query for a duration histogram with service and operation labels:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, span_name) (
    rate(traces_spanmetrics_duration_milliseconds_bucket[5m])
  )
)
~~~

Metric and label names in the example are illustrative only. The connector, OpenTelemetry Collector version, and exporter naming normalization can produce different names. Inspect the actual metric in the backend before using a query. If the histogram is a cumulative counter, apply rate over an appropriate time window before summing buckets.

A 5-minute window reflects short-term trends but can be noisy during low traffic. A longer window is smoother but slows detection of newly started incidents. Use the same time window when comparing operations or services.

## 5. Understanding Impact and Interpretation Limits

**Impact** is a label that may be used in the UI or dashboards to prioritize services/operations for review. However, there is no single standardized Impact definition or formula across OpenTelemetry for all systems. How it is computed depends on the UI version, metrics backend, queries, and deployment conventions.

Therefore, when you see an Impact column or chart:

1. Check the tooltip, description, metrics query, or documentation for the exact version running.
2. Determine whether Impact reflects affected request count, error rate, latency deviation, severity, or a composite score.
3. Check the unit, time range, and data dimensions used in the calculation.
4. Do not compare Impact across two dashboards if they use different formulas or time windows.

To prioritize investigations even without a clear Impact formula, evaluate **impact scale** and **severity** yourself from the underlying metrics:

- High request rate increases the number of users or transactions potentially affected.
- High error rate shows the proportion of failing requests.
- Rising p95/p99 shows the slow request group is expanding or tail latency is worsening.
- Duration of the anomaly shows how long the impact has persisted.
- The business role of the operation indicates the consequence to users or workflows.

For example, if a service receives 2,000 requests/second and the error rate is 1.5%, the estimated failed requests per second are:

\[
2{,}000 \times 0.015 = 30\ \text{requests/second}
\]

Over 10 minutes, if traffic and error ratio remain steady, the estimated number of failed requests is:

\[
30 \times 600 = 18{,}000\ \text{requests}
\]

This is an estimate from rate and error ratio, not an official Impact formula. For latency, p95 shows the percentile position rather than the exact number of requests exceeding an arbitrary SLO. To estimate how many requests exceed a specific threshold, you need the histogram or a direct count query against that threshold.

Do not invent and assign a custom formula to Jaeger's Impact column. Use the dashboard's actual definition; if it has not been verified, note that the Impact formula is unverified and prioritize using request rate, error rate, latency, and impact duration.

## 6. Where Service Monitoring in Jaeger v2 Gets Metrics

Jaeger v2 relies on the OpenTelemetry Collector to ingest and process telemetry. In a service monitoring architecture, spans can be routed through a metrics-generating component such as the span metrics connector, then exported as request count and duration histogram metrics to Prometheus or a compatible backend. The monitoring UI queries the metrics backend to display rate, errors, and latency percentiles; Jaeger trace storage/query provides detailed traces to investigate specific requests.

High-level flow:

~~~text
Applications and OpenTelemetry SDK/agent
                 |
                 | OTLP traces
                 v
          Jaeger v2 / Collector
                 |
                 +------> Trace pipeline
                 |          |
                 |          v
                 |       Storage
                 |          |
                 |          v
                 |       Jaeger Query
                 |
                 +------> Span metrics connector
                            |
                            v
                     Metrics exporter
                            |
                            v
                 Prometheus-compatible store
                            |
                            v
                  Service monitoring view
~~~

Connector names, exporters, backends, and pipeline wiring depend on deployment configuration. Verify that span metrics are actually being generated, the metrics backend is scraping or receiving data, and the Jaeger UI is configured to query the correct backend.

Key checks:

- **service.name:** must be stable to group spans properly by service.
- **Operation/span name:** must be consistent enough to compare the same operation across releases.
- **Span kind:** clarify whether SERVER, CLIENT, or both are being counted. Counting both sides without understanding grouping can double the apparent request rate.
- **Status/error mapping:** verify how error spans are translated into error metrics.
- **Histogram buckets:** need enough resolution around SLO thresholds and the latency tail.
- **Metrics backend:** check scrape interval, retention, downsampling, and queries.
- **Trace pipeline:** ensure needed data still reaches storage for opening detailed traces.

If service metrics are computed from sampled traces or after span-dropping processors, rate and percentiles may not fully represent real traffic. Random sampling can produce estimates, but error- or latency-biased sampling can skew the distribution. If you need RED metrics representing all traffic, generate metrics from the full span stream before dropping data, following an appropriate pipeline architecture.

## 7. Selecting a Service and Operation to Investigate

Start from the service monitoring view and look for services showing one or more signs:

- p95 or p99 increasing relative to baseline.
- Error rate exceeding alert thresholds.
- High request rate with a significant proportion of requests affected.
- High Impact according to the dashboard's verified definition.
- A downstream service showing increased latency or errors at the same time.

Then drill down from service to operation. A single service can have multiple operations with different load characteristics. A login operation may have high traffic and strict low-latency requirements; a report export operation may have few requests where long processing times are normal. Do not compare p95 across operations with different workloads and SLOs without normalizing context.

An illustrative prioritization table:

| Service / Operation | Rate | Error rate | p95 | Impact / effect | Investigation priority |
|---|---:|---:|---:|---|---|
| checkout.submit | 1,200 req/s | 1.2% | 900 ms | Many transactions potentially affected | High |
| report.generate | 4 req/s | 0.1% | 8 s | Low volume, long duration may be expected by business logic | Medium or per SLO |
| catalog.read | 3,500 req/s | 0.2% | 240 ms | High traffic, slight latency increase | Monitor and compare to baseline |
| payment.authorize | 300 req/s | 3.5% | 700 ms | High error rate on critical business operation | Very high |

The table illustrates how to weigh trade-offs, not Impact scores calculated from a universal formula. `payment.authorize` has a high error rate and critical business role; `checkout.submit` has high traffic and high latency. Both may warrant parallel investigation depending on resources and dependency relationships.

If you can pick only one operation, prioritize the one with the strongest evidence of affected request volume, error/latency severity, duration of impact, and business criticality. Do not choose solely because one percentile has the largest absolute number.

## 8. From Percentiles to Specific Traces

Metrics tell you which operation is abnormal in a time window; traces tell you how a single execution unfolded. After selecting an operation, use the corresponding service, operation, and time range in Jaeger Search to find representative traces.

You can pick three sample groups:

1. Traces with durations near the p95 region to understand common slow requests.
2. Traces in the p99 region or with very high duration to find tail causes.
3. Normal traces near p50 as a comparison baseline.

If the dashboard supports linking from metrics to traces via exemplars or trace IDs, use those links to open the exact request. Otherwise, search using service, operation, time, duration, and available tags. Do not assume found traces are a statistically exact sample for a quantile if sampling has dropped many requests.

When opening a trace:

- Identify the root span and end-to-end duration.
- Find child spans consuming most of the time or lying on the critical path.
- Check for spans with status ERROR, exception events, or retries.
- See whether downstream services, databases, and messaging are involved.
- Compare against normal traces for the same operation.
- Cross-check the Trace ID with logs and metrics to confirm context.

A high p99 can be caused by a slow dependency, but it can also be caused by a subset of requests with large payloads, a specific deployment zone, or queue buildup. Only traces together with supporting signals distinguish these cases.

## 9. Example: Selecting an Operation by Latency and Impact

Suppose the service monitoring dashboard records two operations over 15 minutes:

| Metric | checkout.submit | report.generate |
|---|---:|---:|
| Request rate | 1,000 req/s | 2 req/s |
| Error rate | 0.8% | 0% |
| p50 | 100 ms | 2.5 s |
| p95 | 1.2 s | 12 s |
| p99 | 2.8 s | 18 s |

Looking only at p99, `report.generate` appears worse. However, it may be a reporting operation processing large datasets and running only twice per second. `checkout.submit` has elevated p95, receives 1,000 requests/second, and has errors. It can affect a far larger number of transactions.

Estimated failed checkout requests per second:

\[
1{,}000 \times 0.008 = 8\ \text{requests/second}
\]

Over 15 minutes, if rate and error ratio remain steady, estimated failed requests are roughly:

\[
8 \times 900 = 7{,}200\ \text{requests}
\]

This is an estimate from aggregated metrics. To understand latency, determine the proportion of requests exceeding checkout's SLO using a histogram or threshold-based count query; a p95 of 1.2 seconds alone does not tell you exactly how many requests exceed a different threshold.

Open several checkout traces in the p95/p99 region, find the dominant dependency, and determine whether errors/latency concentrate in payment, inventory, or the database. For `report.generate`, check its own SLO and see whether p95/p99 rose compared to its baseline before assigning high priority.

## 10. Common Mistakes When Interpreting Monitoring Data

| Mistake | Why it is wrong | How to handle it |
|---|---|---|
| Using p50 to conclude all requests are fast | p50 only describes the median | Also inspect p95, p99, and the distribution |
| Treating p99 as maximum latency | Requests slower than p99 can still exist | Use max or specific traces when looking for extremes |
| Picking the operation with the largest p99 | It may have low traffic or inherently long workload | Combine rate, error rate, SLO, and Impact |
| Averaging per-pod p95 values | Quantiles cannot be aggregated by simple averaging | Merge histogram buckets first, then compute the quantile |
| Treating Impact as a standard metric with the same formula everywhere | Impact can be defined by the UI/datasource | Check the formula, unit, and time window |
| Calculating slow request count directly from p95 | p95 does not tell you how many requests exceed arbitrary thresholds | Use histograms or threshold-based count queries |
| Comparing two operations with different workloads | Latency distributions and SLOs can differ | Compare within the same operation and equivalent conditions |
| Trusting post-sampling metrics as complete counts | Sampling can skew rates and distributions | Check where metrics are generated and the sampling policy |

Also check sample counts. A quantile from a handful of requests is not as reliable as one from thousands of requests. Display request count or rate alongside percentiles. When traffic is low, widen the time range or combine logs and traces to confirm.

## 11. Monitoring and Operation Selection Workflow

1. Select the right environment, cluster, and time range containing the alert.
2. Review request rate, error rate, p50, p95, and p99 at the service level.
3. Compare percentiles against the same service's baseline and SLO.
4. Check Impact and verify that metric's definition, unit, and time window.
5. Rank operations by affected request volume, error severity, latency deviation, and business role.
6. Select the operation with the clearest evidence of impact; avoid using p99 alone as the criterion.
7. Open representative traces in the p95/p99 region and a normal baseline trace for comparison.
8. Identify spans or dependencies on the critical path and check for errors/retries.
9. Cross-check with infrastructure metrics, logs, the service graph, and deployment changes.
10. Document hypotheses, evidence, and metrics to watch after remediation.

## 12. Checklist for Reading Percentiles and Impact

- [ ] Correct service, operation, environment, and time range selected.
- [ ] Request rate and sample count viewed alongside percentiles.
- [ ] p50, p95, and p99 properly interpreted as positions in a distribution.
- [ ] p95/p99 compared against the same operation's baseline and SLO.
- [ ] Histograms have sufficient bucket granularity for the latency thresholds being observed.
- [ ] Service-wide quantiles computed from merged histograms, not averaged from per-pod quantiles.
- [ ] Impact definition and unit verified from the dashboard or metrics backend.
- [ ] Affected/failed request scale estimated from rate and corresponding ratios.
- [ ] Arbitrary SLO exceedance counts are not inferred solely from p95 or p99.
- [ ] Metrics generated from a telemetry stream aligned with the sampling policy.
- [ ] Representative traces selected in the p95/p99 region plus a baseline trace.
- [ ] Conclusions cross-checked with spans, dependencies, logs, and related metrics.

Percentiles show how latency is distributed; request rate and error rate show scale and failure severity; Impact helps prioritize once you understand its definition in the running system. Combining these signals with specific traces helps select the right operation to investigate and pinpoint which part of the journey is affecting users.
