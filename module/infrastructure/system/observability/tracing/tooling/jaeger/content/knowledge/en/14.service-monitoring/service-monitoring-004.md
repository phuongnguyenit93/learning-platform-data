# Moving from an Anomaly in Monitor to the Related Trace Set

## Objectives

Jaeger Monitor provides an aggregated view of service and operation behavior through RED metrics: request rate, error rate, and duration. When a chart shows rising latency, an abnormal error rate, or a sudden traffic change, the next step is to find the traces generated in the same service, operation, and time range to determine what is happening inside those requests.

This workflow bridges two levels of observation:

- **Monitor/metrics:** tells you where the anomaly occurred, when it started, and which operation it affects.
- **Traces:** tell you which spans a specific request traversed, which services it called, where it waited, and which operation produced the error.

Jaeger v2 ingests spans via OpenTelemetry/OTLP, processes them in the traces pipeline, stores them in trace storage, and provides Query/UI for searching. Monitor requires a correspondingly configured metrics backend; depending on the SPM architecture, RED metrics may be generated from spans by the Span Metrics connector and stored in Prometheus, or queried from a supported trace backend. An anomaly in Monitor does not automatically guarantee that every related request has a complete trace in storage.

After this lesson, you will be able to:

- Read RED metrics to identify the service, operation, and anomaly type.
- Choose an appropriate time range around when the metric changed.
- Pivot from a service/operation in Monitor to the corresponding trace query.
- Combine time range, operation, duration, and tags to build an investigation trace set.
- Select representative traces and outlier traces to compare spans, dependencies, and statuses.
- Understand why a metric shows an anomaly when matching traces cannot be found.
- Record evidence from Monitor and traces for investigation handoff.

## What Does Monitor Tell You?

Jaeger's Service Performance Monitoring (SPM) typically presents three RED signal groups:

| Signal | Question | Anomaly example |
|---|---|---|
| Request rate | How many requests or operations are observed per unit of time? | Traffic spikes suddenly or drops near 0 |
| Error rate | How many requests are classified as errors? | Error rate rises even though request rate is stable |
| Duration | How long does a request/operation take? | P95/P99 rises, histogram shifts toward the slow region |

Monitor helps detect a change in an aggregated dataset. It does not display the full details of every individual request. For example, an increase in P95 latency indicates the tail of the distribution has slowed down; it does not immediately reveal which dependency caused the delay. An increase in error rate indicates more operations are marked as errors; it does not identify the exception or downstream service causing the failure.

### Distinguishing Anomalies by RED

**Latency rises, error rate stable:** requests still succeed but take longer. The priority trace set consists of requests with high duration in the affected operation. Open client/server spans and check dependencies, retries, queue waits, or database operations.

**Error rate rises:** prioritize finding traces with error status or error attributes in the same time range. If failing operations return quickly, do not set a high Min Duration alone; filter by error/status according to the actual span data.

**Request rate rises:** check whether increased load is causing latency or error rate to rise as well. Compare traces before and during the load surge, focusing on shared dependencies, connection pools, and concurrency limits.

**Request rate drops abnormally:** this could be an actual traffic drop, a routing change, disrupted instrumentation/export, or data loss in the metrics pipeline. Trace search must be used alongside logs, application metrics, and ingest status to tell them apart.

## Understanding the Relationship Between Metrics and Traces

RED metrics are aggregated data, whereas traces are detailed per-execution records. When the Span Metrics connector creates metrics from spans, it aggregates span attributes into counters/histograms across configured dimensions. A single time series can represent many requests, not just one trace.

```mermaid
flowchart TD
    A[Application creates spans] --> B[Jaeger OTLP receiver]
    B --> C[Traces pipeline]
    C --> D[Jaeger storage exporter]
    C --> E[Span Metrics connector]
    D --> F[(Trace storage)]
    E --> G[Metrics pipeline]
    G --> H[(Prometheus or metrics backend)]
    H --> I[Jaeger Monitor]
    F --> J[Jaeger Query / Trace Search]
    I --> K[Detect abnormal service/operation]
    K --> J
    J --> L[Trace set for investigation]
```

Monitor and Trace Search are two views over related data, not a one-to-one join. Metrics can be rolled up by service, operation, status, or selected dimensions. Trace Search returns traces that are still retained and match the query conditions and retention policy. Consequently, the request count on a chart does not necessarily equal the number of traces found.

### Prerequisites for Pivoting from Monitor to Traces

To move from an anomaly to the related trace set, identify at least:

1. **Service:** the `service.name` displayed by Monitor.
2. **Operation:** the operation or group of operations showing the abnormal metric.
3. **Time window:** the period before, during, and after the metric changed.
4. **Anomaly type:** latency, error rate, or request rate.
5. **Trace selection criteria:** duration, status/tags, or relevant attributes.

If Monitor displays the service without operation-level detail, start with the service and time range and inspect the list of operations in Trace Search. Do not guess the operation name from an endpoint path or method name in source code; use the actual value recorded on the span.

## Workflow from Anomaly to Trace Set

### Step 1: Confirm the Anomaly on Monitor

Open the Monitor tab and select the alerted service. Check that the time range covers the anomaly period. Inspect all three RED signals to understand whether this is a latency, error, or traffic issue.

Record:

- The exact service name as shown by Jaeger.
- The affected operation if Monitor breaks metrics down by operation.
- The start and end timestamps of the anomaly.
- Current values and the closest comparable baseline.
- Which metric changed: request rate, error rate, duration, or several at once.

Do not pick a time range that covers only the peak of the chart. Choose a window that includes time before the anomaly started and time after the metric returned to normal, if available. The before-period establishes a baseline; the after-period helps determine whether the change was a brief spike or sustained.

### Step 2: Identify Service and Operation

The service name on Monitor must match `service.name` in the span's resource attributes. A workload can appear under multiple service names if instrumentation configuration is inconsistent; verify the actual value before searching.

If a specific operation is shown on Monitor, note the exact operation name. If there is only a service-level anomaly, open Trace Search and inspect the operations recorded during the time range. You may need to run a service-only query first to discover which operation produced the slow or failing traces.

### Step 3: Choose an Intentional Time Window

Set the Trace Search time range to cover the anomaly seen on Monitor. Consider three regions:

- **Before the anomaly:** gather baseline traces.
- **During the anomaly:** find traces likely to exhibit the symptoms.
- **After the anomaly:** check whether behavior has recovered or persists.

If clocks drift across services, span timestamps can make correlation harder. Use the same timezone for Monitor and Query, and check host/pod clock synchronization if timelines look inconsistent.

### Step 4: Build the Trace Set by Anomaly Type

Select appropriate search conditions:

| Anomaly on Monitor | Initial Trace Search criteria | Purpose |
|---|---|---|
| Duration/P95 increased | Service + operation + time range + Min Duration | Find traces slower than the investigation threshold |
| Error rate increased | Service + operation + time range + error/status tag if available | Find failing traces during the incident window |
| Request rate increased | Service + operation + time range | Sample traces during high load and compare with baseline |
| Request rate dropped | Service + time range, then check ingest and instrumentation | Distinguish traffic drop from missing telemetry |
| Both latency and errors increased | Service + operation + time range + error filter; optionally add duration | Find traces that are both failing and slow and compare across groups |

Do not apply a high Min Duration for every type of anomaly. Errors can fail fast; high request rates can consist of many short requests. Filters must reflect the investigative question.

### Step 5: Select Representative and Outlier Traces

Once you have a trace set, do not open only the longest trace. Pick several traces across groups:

- Traces near the median or common behavior during the anomaly window.
- Traces in the P95/P99 region or exceeding the SLO threshold.
- Traces with error status.
- Traces with unusual dependencies or abnormal span counts.
- Baseline traces from before the metric changed.

Comparing groups distinguishes a single outlier from a widespread issue. Record the Trace IDs of representative examples so the investigation can be reproduced.

### Step 6: Drill Down Inside the Trace

Within each trace, inspect:

1. The root span and total duration.
2. Client spans calling relevant dependencies.
3. Corresponding server spans on the receiving service.
4. Spans with error status, exception events, or error attributes.
5. Database, messaging, or external call spans on the critical path.
6. Parent Span ID, links, and context propagation if the trace has multiple branches.

If Monitor reports rising latency on `checkout-service`, but the trace shows most of the time is inside a client span to `payment-service`, follow into payment's traces to determine whether the time is spent in the payment server, database, or external provider. Do not draw conclusions based solely on the service name or a single dependency edge.

## Example: Investigating Rising P95 Latency

Suppose Monitor shows `checkout-service` P95 duration rose from a 350 ms baseline to 1.4 seconds over a period. Error rate is nearly flat and request rate has not changed much.

Workflow:

1. Record service `checkout-service`, the affected operation, and the time window.
2. Open Trace Search with the same service, operation, and time range.
3. Set Min Duration near the threshold to investigate, e.g., `800ms`; adjust according to the actual distribution.
4. Find several slow traces, not just the slowest one.
5. Open the timeline and identify the branch consuming most of the time.
6. Compare client spans to inventory and payment.
7. Open a fast trace from the baseline window for comparison.
8. Check whether payment latency increased in the server span, database span, or external call.

For instance, slow traces show a payment client span taking 1.1 seconds while inventory completes in 70 ms. This directs the investigation toward payment. If the payment server span only processes for 50 ms while the client span lasts over a second, check network, proxy, queueing, or waiting time before the server begins processing. Traces separate those intervals; Monitor metrics point out where and when to look.

## Example: Investigating Rising Error Rate

Suppose `payment-service` has its error rate rise from near 0 to 8% over 10 minutes. Median latency does not change noticeably.

1. Select `payment-service` on Monitor and record the affected operation/time window.
2. Open Trace Search with the service, operation, and same time range.
3. Use a status/error filter if span data records the corresponding tags.
4. If the tag key is unknown, open a sample trace or inspect span details to identify the actual attributes.
5. Open multiple error traces and categorize by exception type, HTTP status, database status, or dependency.
6. Compare against successful traces of the same operation.
7. Determine whether the error originates in the payment service or is returned by a downstream provider.

Do not assume every instrumentation uses the same `error=true` tag or the same HTTP status key. Semantic conventions and error recording depend on the library, version, and configuration. Use the actual attributes present in the spans.

## Example: Investigating Dropping Request Rate

A drop in request rate may be a normal business event, or it may signal disrupted routing, ingress, or telemetry. If Monitor drops near 0:

1. Select the service and time window where request rate dropped.
2. Search for traces in the same time range without overly restrictive operation or duration filters.
3. Expand the time range before and after the event.
4. Check whether other services continue receiving traces.
5. Check application logs, ingress, exporter, and OTLP receiver.
6. Compare application metrics with span-derived metrics and Jaeger internal metrics.

If the application still has traffic while Jaeger receives no spans, the issue may lie in SDK sampling/exporter, network, or the ingest pipeline. If both application metrics and traces drop, traffic may genuinely have dropped or requests may not be reaching the service. Do not rely on trace search alone to determine the cause of lost traffic.

## Using the Trace Search API to Reproduce a Trace Set

Jaeger Query provides an HTTP API for finding traces. You can use service, operation, duration, and tags to reproduce queries identified from Monitor. Example finding slow traces for `checkout-service`:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'minDuration=800ms' \
  --data-urlencode 'limit=50'
```

An example searching for traces with an error tag must replace the tag with the actual key/value verified in spans:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=payment-service' \
  --data-urlencode 'operation=POST /payments' \
  --data-urlencode 'tags={"error":"true"}' \
  --data-urlencode 'limit=50'
```

The second example only illustrates how to pass JSON tags; do not use the literal `error` key if actual spans do not record that key. When exact time bounds are needed, pass time range parameters according to the API docs for the running Jaeger version. The UI is usually more intuitive for selecting time ranges and reduces the risk of timestamp unit errors.

In Kubernetes, replace `localhost:16686` with the DNS of the Jaeger Query Service or an authorized gateway. If the Query API enforces authentication, include your environment's authentication mechanism. Do not expose the Query API publicly just to run investigative queries.

## Choosing a Representative Trace Set

A good investigation trace set includes both normal and abnormal requests. Taking only the slowest trace can focus on a rare outlier. Taking only the first trace in results can miss other failure categories.

Divide the dataset into groups by symptom:

| Group | How to select | What to compare |
|---|---|---|
| Baseline | Traces before the anomaly began | Normal span structure and latency |
| Typical anomaly | Traces during the anomaly, close to the general trend | Commonly affected operations and dependencies |
| Tail latency | High-duration traces or P95/P99 region | Critical path, queue wait, retries, and slow dependencies |
| Error | Traces with error status/exceptions | Error type, originating service, and downstream response |
| Recovery | Traces after the metric recovers | Confirm whether the change disappeared or persists |

Jaeger Search has result count limits, and results can be affected by sampling, storage, and query limits. When full statistical analysis is needed, use metrics/histograms or query the appropriate data tool; do not treat a few sample traces as a statistically representative sample of all traffic.

## Reasons Monitor Shows an Anomaly While No Traces Are Found

| Symptom | Possible cause | How to check |
|---|---|---|
| Monitor shows request rate but Trace Search is empty | Span-derived metrics and trace storage take different paths; traces were sampled out or failed export | Check SDK sampler/exporter, traces pipeline, and storage exporter |
| Monitor reports rising latency but no traces exceed Min Duration | Threshold too high, metric histogram/aggregation differs from trace sample, or traces were head-sampled | Remove Min Duration, widen time range, and check sampling |
| Error rate increases but error tag yields no matches | Instrumentation does not record status/exceptions under the filtered key | Open span details and identify actual attributes/status |
| Traces appear but downstream service is missing | Context propagation broken, service uninstrumented, or span-filtering processor | Check `traceparent`, client/server spans, and processors |
| Monitor lacks operation-level detail | Metrics dimensions omit operation or cardinality policy dropped dimension | Check Span Metrics connector dimensions and metric labels |
| Monitor is empty while traces can still be found | Metrics pipeline, Prometheus scrape, or Query metrics backend failed | Check scrape target, connector, and `jaeger_query.storage.metrics` |
| Monitor data time-shifted relative to traces | Timezone, clock skew, scrape interval, or metric aggregation window | Synchronize timezones/clocks and compare time windows |
| Only partial traces found | Query limit, retention, or sampling | Expand query carefully and check storage retention |

Isolation workflow:

1. Verify service and operation match span data.
2. Relax duration/tags to verify Trace Search has data within the time window.
3. Check sampling and SDK exporter in the application.
4. Check Jaeger's OTLP receiver, processors, and storage exporter.
5. Check the metrics connector, Prometheus scrape, and Query metrics backend if Monitor disagrees with traces.
6. Compare timezone, scrape interval, aggregation window, and retention.
7. Clearly note whether missing data is on the metrics branch or the traces branch.

## Recording Evidence and Investigation Handoff

When an anomaly is found, save a brief record so others can reproduce it:

- Service and operation.
- Abnormal metric type: request rate, error rate, or duration.
- Time window and timezone.
- Baseline and observed values.
- Trace Search criteria used.
- A few representative Trace IDs for baseline, anomaly, and error.
- Span ID/Parent Span ID of notable operations.
- Suspected dependencies and evidence of duration/status.
- Unconfirmed hypotheses and data to check next.

Do not record payloads, tokens, personal information, or sensitive baggage in investigation notes. Use Trace IDs and span identifiers to reference data inside systems with proper access controls.

## Guided Exercises

### Exercise 1: From Latency Anomaly to Trace

1. Generate traffic to an instrumented service.
2. Open Monitor and identify an operation with rising duration.
3. Note the time window, service, operation, and baseline.
4. Open Trace Search with the same criteria and an appropriate Min Duration.
5. Pick one normal trace and two slow traces.
6. Compare timelines, client/server spans, and dependency latency.
7. Record Trace IDs alongside the spans with the clearest evidence.

### Exercise 2: From Error Rate to Error Trace

1. Generate several successful requests and several failing requests in a test environment.
2. Observe the error rate in Monitor.
3. Search for traces in the same service/operation/time window.
4. Inspect status, exception events, and error attributes.
5. Compare error traces with successful traces of the same operation.
6. Identify the first service recording the error and the dependency involved.

### Exercise 3: Verifying Monitor and Trace Search Are Not One-to-One

1. Configure a low sampling rate in local or staging.
2. Send enough traffic for metrics to aggregate.
3. Compare request rate on Monitor against the number of traces found.
4. Inspect SDK sampling and the traces pipeline.
5. Explain why metrics and trace counts can differ.
6. Restore the original sampling policy after the exercise.

**Expected outcome:** ability to go from a specific RED signal to a clearly scoped trace set, pick representative traces, and use spans to guide the next step of the investigation.

## Operational Checklist

- [ ] Verified service and operation on Monitor.
- [ ] Recorded RED anomaly type and start/end times.
- [ ] Selected a time window covering baseline, anomaly, and recovery when applicable.
- [ ] Used the same service/operation when pivoting to Trace Search.
- [ ] Duration/status/tag filters match the anomaly type.
- [ ] Selected normal, typical anomaly, and outlier traces.
- [ ] Checked Trace ID, Span ID, Parent Span ID, and service dependencies.
- [ ] Did not infer root cause solely from a Monitor chart or a single trace.
- [ ] Accounted for sampling, filters, retention, and query limits.
- [ ] Distinguished metrics pipeline issues from traces pipeline issues.
- [ ] Recorded sufficient evidence for another person to reproduce the investigation.

## Key Principles to Remember

Monitor identifies the service, operation, timing, and type of anomaly via RED metrics. Trace Search translates that information into a trace set using the same service/operation/time window and appropriate duration or tag filters. Open traces to inspect spans, dependencies, statuses, and critical paths. Metrics and traces are related but not one-to-one; sampling, aggregation, filtering, retention, and pipeline errors can cause the two views to diverge.

## References

- [Jaeger Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/) — RED metrics, Monitor tab, and SPM architecture.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — metrics backend, traces pipeline, and storage/query configuration.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — searching traces by service, operation, time, duration, and tags.
- [OpenTelemetry Collector Connectors](https://opentelemetry.io/docs/collector/components/connector/) — connecting the traces pipeline to the metrics pipeline.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — spans, status, attributes, events, and parent-child relationships.
