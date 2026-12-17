# Monitoring Receiver Accepted, Refused, and Exporter Sent Spans

In Jaeger v2, traces flow through an OpenTelemetry Collector-based pipeline: receivers ingest OTLP, processors handle spans, and exporters forward data to the next component or storage. To know whether the pipeline is operating properly, you must monitor the number of spans accepted by receivers, the number refused, and the number sent successfully or failed by exporters. These three metric groups help isolate the first hop exhibiting anomalies when traces fail to appear in Jaeger.

Receiver and exporter counters are typically cumulative counters. Therefore, you should observe their rate of increase over time rather than looking only at total values. Increasing receiver accepted spans indicates data has crossed the receiver's ingestion boundary; it does not prove traces have been durably written to storage. Increasing exporter sent spans indicates the exporter successfully sent data to the target it communicates with; if that target is an intermediate Collector or Jaeger receiver, it still does not prove the final backend saved the trace.

This lesson belongs to module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. It covers reading internal telemetry of Jaeger v2/Collector, distinguishing accepted, refused, dropped, sent, and send_failed, building Prometheus/Grafana dashboards, writing PromQL to compare stages, setting alerts, and executing a runbook when tracing data is disrupted.

## 1. Position of Receivers and Exporters in the Pipeline

A receiver is the entry point of a pipeline. For tracing, the receiver typically accepts OTLP/gRPC or OTLP/HTTP from SDKs, agents, or upstream Collectors. After ingestion, the receiver passes telemetry into the traces pipeline.

An exporter is the exit point of a pipeline. It may send spans to the Jaeger storage exporter, another OTLP endpoint, Kafka, or a configured backend. A deployment can have multiple receivers, processors, and exporters; you must understand each pipeline individually instead of summing all figures into a single number.

~~~mermaid
flowchart LR
    A["OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Receiver accepted / refused"]
    C --> D["Processors"]
    D --> E["Exporter queue / retry"]
    E --> F["Exporter sent / send_failed"]
    F --> G["Jaeger v2 storage path"]
    G --> H[("Trace storage")]
    H --> I["Jaeger Query"]
~~~

Key measurement points:

| Measurement point | Meaning | Operational question |
|---|---|---|
| Receiver accepted spans | Spans accepted by the receiver per component semantics | Is data reaching the receiver? |
| Receiver refused spans | Spans rejected or not accepted by the receiver | Is the receiver overloaded or encountering errors? |
| Processor accepted/refused/dropped | Spans accepted, refused, or dropped by processors per component semantics | Are spans being dropped inside the pipeline? |
| Exporter sent spans | Spans successfully sent by the exporter to the next hop | Is the pipeline forwarding data outward? |
| Exporter send_failed spans | Spans belonging to failed export attempts | Is the export destination failing or overloaded? |
| Exporter enqueue_failed spans | Data that failed to enqueue into the sending queue, if exposed by the exporter | Is the queue full or unable to accept writes? |
| Storage write evidence | Write results at the storage backend | Are traces actually reaching storage? |
| Query result | Whether traces can be queried via Jaeger Query | Can users investigate traces? |

Metric names and availability depend on the Jaeger v2 release, Collector distribution, components, and telemetry configuration. Verify the actual metrics endpoint before building dashboards. Not every exporter exposes the same set of metrics.

## 2. Receiver Accepted Spans

Receiver accepted spans is a counter of spans that the receiver has accepted into the pipeline according to receiver/component semantics. For an OTLP receiver, this is a key signal confirming telemetry requests have reached the right process and been accepted by the receiver.

In many OpenTelemetry Collector builds, a common metric name is:

~~~text
otelcol_receiver_accepted_spans
~~~

The metric may carry labels such as `receiver`, `transport`, or `data_type` depending on version and configuration. With Prometheus, counters may carry a `_total` suffix depending on the exporter and naming convention. Check `/metrics` or the metric catalog of the running binary to use exact names.

### 2.1. What Does Increasing Accepted Mean?

If receiver accepted spans rises steadily while applications generate traces, it indicates data is reaching the receiver. However, understand the limits of this signal:

- The receiver may accept a batch and pass it to processors.
- Downstream processors can still filter or drop spans.
- The exporter may enqueue batches yet fail to send them.
- The exporter may send to another Collector/Jaeger receiver rather than final storage.
- The storage exporter/backend may fail afterwards.

Therefore, do not use receiver accepted as the sole metric to assert that traces were saved successfully.

### 2.2. Analyzing the Accepted Rate

Use `rate` to inspect the rate of spans accepted by the receiver over a time window:

~~~promql
sum by (receiver, transport) (
  rate(otelcol_receiver_accepted_spans[5m])
)
~~~

If those labels do not exist in the running version, remove them from `by`. If there are multiple pipelines or receivers, retain distinguishing dimensions to avoid accidentally summing data from different sources.

Use `increase` to inspect total spans over a time interval:

~~~promql
sum by (receiver) (
  increase(otelcol_receiver_accepted_spans[15m])
)
~~~

`rate` is suited for current-throughput dashboards; `increase` is useful when comparing total span volume across an incident window.

### 2.3. Accepted Is Zero

Accepted being 0 is not always an error. Applications might not be generating traces during that period, sampling may not have selected traces, traffic may have dropped, or the scrape target might be down.

Check in order:

1. Are applications handling requests or operations that create spans?
2. Is the SDK selecting traces for export under its sampling policy?
3. Can the SDK exporter connect to the endpoint?
4. Is the receiver running and scraped properly?
5. Do Services/ports/NetworkPolicies allow traffic?
6. Did metric names or labels change after upgrading Collector/Jaeger?

Compare against application request rates and SDK exporter diagnostics before concluding the receiver is broken.

## 3. Receiver Refused Spans

Receiver refused spans represents the number of spans not accepted by the receiver according to component semantics. A common metric in OpenTelemetry Collector is:

~~~text
otelcol_receiver_refused_spans
~~~

Possible causes:

- Receiver overloaded or lacking resources.
- Invalid payload or size exceeding limits.
- Mismatched protocol, authentication, or TLS.
- Requests rejected due to receiver limits.
- Process shutting down or not yet ready.
- Decoding or validation errors.
- Receiving component unable to push data into the pipeline.

Inspect receiver logs and client-side status codes to identify the exact cause. Refused spans do not necessarily mean the receiver ingested and intentionally dropped them; exact semantics depend on the receiver implementation.

### 3.1. Refused Rate

~~~promql
sum by (receiver, transport) (
  rate(otelcol_receiver_refused_spans[5m])
)
~~~

If the metric lacks a `transport` label, use available labels or aggregate solely by `receiver`.

### 3.2. Refused Ratio Over Total Ingestion Attempts

A useful ratio is refused divided by accepted plus refused:

~~~promql
100 *
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  +
  sum(rate(otelcol_receiver_refused_spans[5m])),
  1e-9
)
~~~

This is the ratio of refused spans among total spans reported across these two counters, not an end-to-end trace loss ratio. If a receiver does not expose a refused metric or has incompatible semantics, do not treat this formula as a formal SLI.

Avoid division by zero when the system has no traffic. Consider displaying the ratio only when total accepted + refused exceeds a minimum threshold.

### 3.3. Sudden Spike in Refused

When refused increases:

- Check receiver error logs.
- Check CPU, memory, GC, and throttling.
- Check request size, gRPC max message size, and HTTP body limit.
- Check TLS/authentication failures.
- Check concurrent connections and network resets.
- Check restarts/OOMKills and pod readiness.
- Compare accepted rate against refused rate.

If the receiver is refusing due to overload, adding replicas can help for stateless receivers. However, before scaling, verify that backends and processors have enough throughput. If downstream stages are already bottlenecked, scaling receivers can push a larger backlog into exporters/storage.

## 4. Exporter Sent Spans

Exporter sent spans is the number of spans successfully sent by an exporter to its destination. In the Collector, a common metric is:

~~~text
otelcol_exporter_sent_spans
~~~

An exporter may send to Jaeger v2, a Collector gateway, Kafka, or a storage component. The exact destination depends on pipeline configuration. Therefore, read the exporter name and pipeline to know where `sent` goes.

### 4.1. Sent Does Not Always Mean Stored

Consider an architecture with a Collector gateway sending OTLP to Jaeger v2:

~~~text
SDK -> Collector A -> OTLP exporter -> Jaeger v2 receiver -> storage exporter -> backend
~~~

Collector A's `sent` metric only confirms export succeeded to the Jaeger receiver. It does not prove Jaeger's storage exporter wrote the trace to the backend. You must monitor Jaeger v2's exporter/storage metrics and backend write evidence separately.

If an exporter writes directly to storage, success still only reflects the storage client's acknowledgement semantics. Understand exporter and backend semantics before using the metric as proof of durability.

### 4.2. Sent Rate

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_sent_spans[5m])
)
~~~

Retain pipeline or destination labels if present to distinguish multiple export paths. Avoid combining trace, metrics, and logs exporters on the same spans chart.

### 4.3. Comparing Accepted and Sent

A naive comparison:

~~~promql
sum(rate(otelcol_receiver_accepted_spans[5m]))
-
sum(rate(otelcol_exporter_sent_spans[5m]))
~~~

Do not immediately interpret a difference here as data loss. The two metrics may belong to receivers/exporters in different pipelines, different instances, or different points in time; processors can drop/filter, tail sampling can keep/drop traces, exporters can batch and retry, and multiple receivers can fan out to multiple exporters.

Only compare when you have confirmed the same pipeline, same data type, same instance scope, and understand processor semantics. If a pipeline fans out to multiple exporters, total `sent` can exceed `accepted` because one span is sent to multiple destinations.

## 5. Exporter send_failed Spans and Enqueue Failures

Commonly seen metrics:

~~~text
otelcol_exporter_send_failed_spans
otelcol_exporter_enqueue_failed_spans
~~~

`send_failed` typically reflects spans belonging to failed export attempts. `enqueue_failed` reflects failures to enqueue data into the sending queue if the exporter uses a queue. Exact meaning, metric availability, and retry behavior depend on exporter/version.

### 5.1. Send Failure Rate

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
~~~

Monitor both absolute counts and ratios. A few failures may be transient and retried successfully; sustained failures paired with queue growth are a much more serious sign.

### 5.2. Enqueue Failure

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_enqueue_failed_spans[5m])
)
~~~

If this metric rises, check queue capacity, queue storage, disk, memory, and exporter state. With a persistent queue, check PVC, filesystem, and write permissions. With an in-memory queue, a process restart can lose queued data.

### 5.3. Both Sent and Failed Increasing

Sent and failed can rise together in the same window. That is not contradictory: some batches succeed while others fail. Examine failure rate, queue size, retries, and backend errors rather than expecting `failed` to remain 0 at all times.

### 5.4. Retries Can Make Sent Counts Differ from Unique Spans

An exporter may retry a batch after a transient error. Exporter counters are defined per component and may reflect spans across successful/failed attempts, so they should not be used alone to deduce unique trace counts. To reconcile data, use a known test TraceId and query storage.

## 6. Processor Metrics: Finding Discrepancies Between Receiver and Exporter

Receiver accepted and exporter sent do not have to be equal. Processors can:

- Filter spans by service, attribute, or condition.
- Tail-sample traces.
- Enrich or transform attributes.
- Drop data when the memory limiter triggers.
- Convert or branch pipelines.

Some Collector versions expose processor metrics such as accepted, refused, or dropped spans. Metric names and semantics depend on the processor. Inspect the running binary's metric catalog rather than assuming all processors emit the same metric set.

### 6.1. Distinguishing Intentional Drops from Unintended Drops

For example, tail sampling drops traces that do not match policies. Seeing exporter sent spans lower than receiver accepted spans is expected. However, if the memory limiter refuses data due to high memory, that signals the pipeline lacks sufficient capacity.

For each processor, document:

- Processing policy or condition.
- Incoming span count.
- Retained span count.
- Dropped or refused span count if metrics exist.
- Drop reason.
- Policy owner.

Do not enable sampling/filtering without a dashboard showing the corresponding input and output counts.

### 6.2. Tail Sampling and Counting Units

Tail sampling makes decisions per trace, whereas receiver/exporter metrics typically count spans. One trace can contain many spans. Therefore, do not compare kept trace counts against sent span counts and conclude data is lost.

When evaluating tail sampling, monitor the processor's decision metrics if available, and use a test workload with a known number of traces and spans per trace. Confirm all spans of a trace are routed to the same sampler instance.

## 7. Internal Telemetry of Jaeger v2 and the Collector

Jaeger v2 uses an OpenTelemetry Collector-based architecture. Process internal telemetry can provide metrics for receivers, processors, exporters, and runtime. How endpoints are enabled and which metrics exist may vary by release/distribution.

Verify:

1. Whether the running Jaeger v2 binary exposes internal metrics.
2. Which address/port the telemetry metrics endpoint binds to.
3. Whether the metrics level is detailed enough for receiver/exporter spans.
4. Whether Prometheus scrapes the right pods and ports.
5. What the actual metric names and labels are.
6. Whether there are multiple pipelines/receivers/exporters to distinguish.
7. Whether the endpoint is protected from unauthorized access.

### 7.1. Configuring the Metrics Endpoint

Internal telemetry configuration is part of service telemetry in Collector-based configs. Exact schema depends on version. Some releases use legacy metrics address/level settings; others use readers and pull exporters. Use examples from the Jaeger v2/Collector documentation matching your exact release.

Do not copy a `service.telemetry.metrics` block from another version without checking the parser. If the config is invalid, Jaeger may fail to start or the metrics endpoint may not be created.

### 7.2. Controlled Endpoint Exposure

The metrics endpoint generally only needs access from Prometheus or an internal monitoring agent. Use a ClusterIP or pod/service monitor as appropriate for your platform. Do not expose internal endpoints to the Internet.

Restrict NetworkPolicy by monitoring namespace/identity. Metrics do not contain full trace payloads, yet they can reveal service names, topology, traffic volume, and operational errors.

### 7.3. Prometheus Scraping

Depending on the environment, you can use ServiceMonitor, PodMonitor, or static scrape configs. Check:

- Label selectors match services/pods.
- Port name matches the Service.
- Path is correct.
- Scrape interval is appropriate.
- Target state is UP.
- No duplicate scraping of the same endpoint across multiple jobs.
- Relabeling does not drop labels distinguishing receivers/exporters.

If a target is DOWN, metrics have no new samples. An empty dashboard may be a scrape failure rather than a receiver stopping span ingestion.

## 8. Reading Metric Names and Labels Properly

The names below are common in Collector telemetry; confirm them on your running binary:

| Common metric | Type | Interpretation |
|---|---|---|
| `otelcol_receiver_accepted_spans` | Counter | Spans accepted by receiver |
| `otelcol_receiver_refused_spans` | Counter | Spans refused by receiver |
| `otelcol_processor_accepted_spans` | Counter | Spans accepted by processor, if emitted by component |
| `otelcol_processor_refused_spans` | Counter | Spans refused by processor, if emitted by component |
| `otelcol_processor_dropped_spans` | Counter | Spans dropped by processor, if emitted by component |
| `otelcol_exporter_sent_spans` | Counter | Spans successfully sent by exporter |
| `otelcol_exporter_send_failed_spans` | Counter | Spans whose export failed |
| `otelcol_exporter_enqueue_failed_spans` | Counter | Spans that failed to enqueue, if emitted by queue/component |
| `otelcol_exporter_queue_size` | Gauge | Number of requests or items in queue per implementation |
| `otelcol_exporter_queue_capacity` | Gauge | Queue capacity per implementation |

Queue metrics may count requests/batches instead of spans. Do not divide `queue_size` by `accepted_spans` to infer pending spans if the units differ.

Labels may include `receiver`, `exporter`, `processor`, `pipeline`, `transport`, `data_type`, or other dimensions. Label names can also change. Open the `/metrics` endpoint and inspect actual series.

### 8.1. Counters and Gauges

Counters only increase over a process lifetime and can reset on process restart. Use `rate()` or `increase()` to analyze rates and totals over intervals.

Gauges reflect state at scrape time, such as queue size or memory usage. Use gauges directly or with `avg_over_time`/`max_over_time` when aggregating.

Do not apply `rate()` to a gauge. Do not sum counters across multiple pods and compare absolute values across restarts without accounting for resets.

### 8.2. Label Cardinality

Do not add TraceId, SpanId, request ID, or user ID as labels on internal metrics. Near-unique values create very high cardinality. Use stable labels like receiver/exporter/pipeline, and place specific IDs in logs or controlled test traces.

## 9. PromQL for Receiver and Exporter Dashboards

The queries below are templates. Replace metric names and labels according to your actual endpoint.

### 9.1. Receiver Accepted Spans/Second

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_accepted_spans[5m])
)
~~~

Used to observe ingest rate by receiver. If multiple transports exist, add `transport` to the grouping when that label is present.

### 9.2. Receiver Refused Spans/Second

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
)
~~~

Place on the same panel or adjacent to accepted to spot when refused rises while accepted falls.

### 9.3. Exporter Sent Spans/Second

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_sent_spans[5m])
)
~~~

If multiple pipelines exist, group by `pipeline` and `exporter` to identify the exact export path.

### 9.4. Exporter Send Failures/Second

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
~~~

A brief failure burst may be retried successfully. Combine with queue growth and backend logs to assess severity.

### 9.5. Total Accepted and Refused Over 15 Minutes

~~~promql
sum(increase(otelcol_receiver_accepted_spans[15m]))
sum(increase(otelcol_receiver_refused_spans[15m]))
~~~

Useful for reporting during an incident window. If multiple receivers exist, group by `receiver` to avoid hiding one failing receiver among healthy ones.

### 9.6. Refused Ratio

~~~promql
100 *
sum(rate(otelcol_receiver_refused_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_receiver_accepted_spans[5m]))
  +
  sum(rate(otelcol_receiver_refused_spans[5m])),
  1e-9
)
~~~

Use only when accepted/refused share the same scope, unit, and semantics. If a metric has no samples, handle no-data explicitly instead of showing 0% as if verified healthy.

### 9.7. Exporter Failure Ratio

~~~promql
100 *
sum(rate(otelcol_exporter_send_failed_spans[5m]))
/
clamp_min(
  sum(rate(otelcol_exporter_sent_spans[5m]))
  +
  sum(rate(otelcol_exporter_send_failed_spans[5m])),
  1e-9
)
~~~

This ratio compares send success/failure counters reported by the exporter, not the final trace loss ratio. Some components have differing retry or batching semantics; verify before using as an SLI.

### 9.8. Queue Utilization

If queue size and capacity share the same unit:

~~~promql
100 *
max by (exporter) (otelcol_exporter_queue_size)
/
clamp_min(max by (exporter) (otelcol_exporter_queue_capacity), 1)
~~~

Do not use this query if `queue_size` and `capacity` have different units or the metrics do not exist. For persistent queues, also monitor volume usage and storage errors.

### 9.9. Checking Scrape Targets

~~~promql
up{job=~".*jaeger.*|.*otel.*"}
~~~

Adjust the job selector to match your Prometheus labels. If `up` equals 0 or series disappear, fix scrape configuration before concluding the receiver stopped receiving telemetry.

## 10. Designing a Grafana Dashboard

The dashboard should answer operational questions in pipeline order, rather than merely displaying one aggregate counter.

A reference layout:

| Panel | Content | Purpose |
|---|---|---|
| Ingest rate | Receiver accepted spans/s | Rate of incoming data |
| Receiver refusal | Refused spans/s and refused ratio | Detect receiver rejections |
| Processor outcomes | Accepted/refused/dropped by processor | Locate drop points in the pipeline |
| Export throughput | Exporter sent spans/s | Rate of outbound forwarding |
| Export failures | Send failed and enqueue failed | Detect destination or queue errors |
| Queue pressure | Queue size/capacity | Detect backlogs |
| Process health | CPU, memory, restarts, GC | Detect resource exhaustion |
| Storage health | Write errors, disk, shard status | Verify backend |
| Query health | Query errors and latency | Verify traces can be investigated |

### 10.1. Dashboard Variables

You can create variables for:

- cluster.
- namespace.
- pod.
- receiver.
- exporter.
- pipeline.
- transport.

Base variables on stable labels. Never create TraceId or user ID variables on overview dashboards.

### 10.2. Time Synchronization

When investigating a specific trace, align the same time range across receiver, exporter, Jaeger, and storage dashboards. Pay attention to scrape interval and rate windows: too short a window can be noisy or lack samples; too long a window masks spikes.

### 10.3. Event Annotations

Annotate events:

- Deployments/Helm upgrades.
- Collector/Jaeger restarts.
- Sampling policy changes.
- Storage maintenance.
- NetworkPolicy or certificate rotations.
- Backend disk watermarks.
- Scaling and node drains.

Annotations help correlate metric spikes with system changes.

## 11. Operational Alerting

Alerts should be based on meaningful symptoms and an appropriate sustained duration. Avoid alerting on every brief spike or when the system has no traffic.

Example refused rate alert:

~~~yaml
groups:
  - name: tracing-pipeline
    rules:
      - alert: OTelReceiverRefusingSpans
        expr: |
          sum(rate(otelcol_receiver_refused_spans[5m])) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Receiver is refusing trace spans"
          description: "Inspect receiver logs, resource pressure and OTLP transport."
~~~

This is an illustrative rule. In production, tune thresholds, group by cluster/receiver, and handle no-data. If a receiver intentionally refuses spans during tests or by policy, apply appropriate silences/labels to avoid false alerts.

Example exporter send failure alert:

~~~yaml
- alert: OTelExporterSendFailures
  expr: |
    sum(rate(otelcol_exporter_send_failed_spans[5m])) > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Trace exporter sends are failing"
    description: "Check exporter queue, retry behavior and downstream health."
~~~

Combine with high queue utilization or enqueue failures to escalate alert severity. A few send failures that get retried may not lose data; sustained failures accompanied by a growing backlog are far more severe.

### 11.1. Alerting on Ingest Anomalies

A drop in accepted rate may be an incident or a traffic change. Compare against request rate or the baseline for the same time of day. Do not alert on `accepted == 0` for services that do not carry continuous traffic.

### 11.2. Alerting on Exporter Throughput Gaps

You can alert when receiver accepted is high while exporter sent is low within the same pipeline. However, account for processor drops, sampling, and fan-out. Without processor metrics, this condition is merely an investigation signal, not proof of data loss.

## 12. Diagnosing by Symptom Patterns

### 12.1. Accepted Is 0, Refused Is 0

Possibilities:

- No traffic or no spans sampled.
- Wrong SDK endpoint so requests never reach the receiver.
- Receiver is not being scraped.
- Metrics endpoint changed or scrape target is DOWN.
- Service/NetworkPolicy blocks traffic.

Action: check app request rate, SDK export logs, endpoint connectivity, receiver startup logs, and Prometheus `up`.

### 12.2. Accepted Rising, Refused Also Rising

Likely the receiver is accepting part of the traffic while rejecting the rest due to overload, payload issues, or request errors.

Action: check refused ratio by receiver/transport, CPU/memory, request size, receiver logs, and client retries. Determine whether errors affect one protocol or all protocols.

### 12.3. Accepted Rising, Exporter Sent Not Rising

Possibilities:

- A processor is filtering/sampling spans.
- The exporter is not wired into the pipeline.
- The exporter queue is congested.
- The exporter is failing sends or metrics are not scraped.
- The metrics belong to a receiver and exporter in different pipelines.
- Collector/Jaeger is buffering data.

Action: check pipeline config, processor metrics/logs, exporter queue, send failures, and labels. Confirm the same instance/pipeline before comparing.

### 12.4. Exporter send_failed Rising, Queue Rising

This usually indicates downstream cannot keep up or is unavailable. Check network, TLS/auth, destination health, backend write rejections, and queue storage. Estimate time until queue exhaustion based on enqueue and drain rates.

### 12.5. Exporter Sent Rising, Jaeger Cannot Find Traces

The exporter may be sending successfully to an intermediate receiver rather than final storage. Alternatively, the Query service may have the wrong filter/time range, retention may have expired, or the Jaeger storage exporter may have its own errors.

Action: identify the exporter destination, check Jaeger receiver accepted, Jaeger storage exporter/backend writes, then check the Query path.

### 12.6. Metrics Disappear After an Upgrade

Internal telemetry config, metric names, labels, scrape port, or endpoint may have changed. Check release notes and the live `/metrics` output. Update dashboards/alerts to match the new metric catalog; do not create recording rules to mask unverified changes.

## 13. Runbook for Investigating a Missing-Trace Window

When receiving a report that "traces are not appearing", follow these steps:

1. Record the service, UTC time, TraceId if available, and safe request correlation IDs.
2. Confirm the application created spans and the spans ended.
3. Review SDK sampling decisions and exporter logs.
4. Check receiver accepted/refused at the Collector or Jaeger.
5. Check processor drops, memory limiter, and tail sampling decisions.
6. Check exporter sent/send_failed/enqueue_failed.
7. Check queue size, retries, and pod restarts.
8. Check Jaeger v2 receiver and storage exporter.
9. Check backend write failures, shard health, and disk.
10. Query Jaeger Query with the correct time range/service/filters.
11. Pinpoint the first hop with an unexplained discrepancy.
12. Document impact, start/end timestamps, and remediation actions.

If no TraceId is available, run a canary workload with a known trace ID and reconcile each stage. Never send production requests containing sensitive data solely for testing.

## 14. Lab: Verifying Receiver and Exporter with a Canary Trace

The goal is to prove a test trace traverses the receiver, pipeline, and exporter as expected.

### Step 1: Prepare the Canary

Use a test service emitting traces with a fixed `service.name`, recognizable operation, and a TraceId recorded by the test harness. Record the expected number of spans per trace. Do not use real user data.

### Step 2: Record Baseline Metrics

Before sending, record counter values for receiver accepted/refused and exporter sent/send_failed. Confirm the Prometheus scrape target is UP and note the metric labels.

### Step 3: Send the Workload

Send a small number of traces via OTLP. Wait for the scrape interval and batch/export delay. Do not assume metrics increment the instant the request completes.

### Step 4: Reconcile the Receiver

Compute `increase` for accepted/refused over the test interval. Confirm receiver accepted increased as expected and refused did not rise unexpectedly. If sampling at the SDK, compare against spans selected for export rather than raw request counts.

### Step 5: Reconcile Processors

Check filtering/tail sampling and processor metrics. Note how many spans were kept or dropped by policy. An explained discrepancy is not an error.

### Step 6: Reconcile the Exporter

Check sent, send_failed, enqueue_failed, and queue depth. Confirm the exporter forwarded to the expected destination and the backlog drained.

### Step 7: Check Jaeger and Storage

Look up the TraceId in Jaeger Query/UI. If exporter sent rose but the trace is missing, inspect the Jaeger receiver, storage exporter, and backend logs. Record the last confirmed boundary.

### Step 8: Verify After Restart if Needed

In staging, create a small backlog and restart the component per test scenario. Confirm the behavior of the in-memory/persistent queue and note which spans were preserved or lost. Never run fault injection in production without a change plan.

### Step 9: Save Results

Record accepted, refused, processor outcomes, sent, failed, queue high-water mark, TraceId, and query outcome. Store alongside Jaeger/Collector versions for post-upgrade comparisons.

## 15. Common Mistakes When Reading Receiver/Exporter Metrics

- Treating receiver accepted as proof storage wrote the data.
- Treating exporter sent as proof Jaeger UI will definitely find the trace.
- Comparing a receiver and an exporter from different pipelines or instances.
- Summing metrics across fan-out exporters and comparing against one receiver.
- Comparing trace counts with span counts.
- Using raw cumulative counter values instead of rate/increase.
- Forgetting counter resets after pod restarts.
- Treating `refused == 0` as healthy when the scrape target is DOWN.
- Assuming rising `send_failed` always means permanent data loss while retries are active.
- Treating queue size as a span count when the queue actually counts requests/batches.
- Assuming all Collector/Jaeger releases share identical metric names and labels.
- Using TraceId or user ID as metric labels.
- Alerting on `accepted == 0` without considering traffic and sampling.
- Failing to check processor drops or tail sampling.
- Failing to verify the query path and retention after exporter success.

## 16. Operational Principles

- Monitor receiver accepted and refused separately.
- Monitor exporter sent, send_failed, and enqueue_failed if provided by the component.
- Monitor processor outcomes and tail sampling decisions.
- Distinguish counters from gauges and apply `rate`/`increase` properly.
- Keep receiver/exporter/pipeline labels to identify exact data paths.
- Compare metrics only within the same pipeline, instance scope, and units.
- Never treat receiver acceptance or exporter success as durable storage acknowledgement.
- Monitor queues, retries, memory, restarts, and backend health.
- Verify metric names/labels on the exact Jaeger v2 release.
- Scrape internal telemetry within a controlled monitoring network.
- Use a canary TraceId for end-to-end verification.
- Combine metrics, logs, storage evidence, and the Query API.
- Configure alerts with traffic context and no-data handling.
- Document sampling/filter policies to explain accepted/sent differences.
- Execute the runbook upon signs of refusals, failures, or throughput gaps.

## 17. Completion Checklist

- [ ] Understand receivers and exporters in the Jaeger v2/Collector pipeline.
- [ ] Distinguish accepted, refused, dropped, sent, and send_failed.
- [ ] Identify actual receiver/exporter names and pipelines.
- [ ] Verify the internal telemetry endpoint and scrape targets.
- [ ] Confirm metric names/labels on the running binary.
- [ ] Monitor receiver accepted spans/s using `rate`.
- [ ] Monitor receiver refused spans/s and refused ratio.
- [ ] Monitor processor accepted/refused/dropped if available.
- [ ] Monitor exporter sent spans/s.
- [ ] Monitor exporter send_failed and enqueue_failed if available.
- [ ] Monitor queue size/capacity with matching units.
- [ ] Distinguish counter resets from traffic drops.
- [ ] Compare metrics within the same pipeline and scope.
- [ ] Check Jaeger storage writes separately from upstream receivers/exporters.
- [ ] Have dashboards covering receiver, processor, exporter, and storage.
- [ ] Have alerts for refusals, exporter failures, and queue pressure.
- [ ] Have a canary TraceId for end-to-end verification.
- [ ] Have a runbook for investigating missing traces.
- [ ] Do not use high-cardinality identifiers as metric labels.

## References

- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector Contrib — Prometheus exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/prometheusexporter)
- [Prometheus — Query functions: rate and increase](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Instrumentation practices](https://prometheus.io/docs/practices/instrumentation/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Kubernetes — Configure liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
