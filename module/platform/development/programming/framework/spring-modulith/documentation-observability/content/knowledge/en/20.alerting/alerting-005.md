# Alerting When Telemetry Fails to Export

## 1. Why Alert When Telemetry Fails to Reach Its Destination?

In a Spring Boot application using **Spring Modulith**, telemetry helps the development team observe boundaries and interactions across application modules. For example, the `ordering` module receives an order request, calls `payment`, publishes `OrderPlaced`, and the `notification` module handles the event. The module graph shows structural dependencies; event metrics show publications; module-entry spans, traces, and logs help inspect individual executions.

These signals are only valuable when they make it all the way through the pipeline. If the application stops exporting spans, Prometheus fails to scrape metrics, the log agent stops shipping logs, or the collector stops forwarding data to the backend, dashboards may go blank even while business operations continue running normally. When that happens, the operations team loses visibility into errors, latency anomalies, and cross-module incidents.

**Telemetry export failures** can happen at multiple layers:

1. The application does not generate signals because instrumentation or configuration is missing.
2. The application generates signals, but the exporter fails to send them.
3. The collector fails to receive, refuses, or drops data.
4. The collector receives data, but a downstream queue, processor, or exporter fails.
5. The backend receives data, but ingestion, indexing, or querying fails.
6. The dashboard queries the wrong datasource, labels, or time range.

Therefore, do not only alert on "dashboard has no data." Monitor each stage and maintain an end-to-end check to verify whether data actually reaches the backend.

This lesson belongs to the **Alerting** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. This module covers using Spring Modulith to document application module boundaries and observe interactions in a running Spring Boot application, including the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish the export paths of metrics, traces, and logs.
- Identify health signals across the application, exporter, collector, and backend.
- Write PromQL to alert on collector downtime, receiver rejections, exporter failures, and full queues.
- Distinguish missing telemetry due to zero traffic from a broken telemetry pipeline.
- Use synthetic canaries to verify that data traverses the entire pipeline.
- Connect telemetry alerts with Spring Modulith module-entry spans and event metrics.
- Design severity, hold durations, no-data handling, and runbooks.
- Avoid false alerts caused by sampling, cardinality, or secured management endpoints.

## 2. First, Distinguish the Three Telemetry Paths

Metrics, traces, and logs typically do not share a single export path. Monitor each signal separately.

| Signal | Source in Application | Typical Transport Path | Checkpoints |
| --- | --- | --- | --- |
| **Metrics** | Micrometer meters, Spring Boot Actuator. | Prometheus scrapes `/actuator/prometheus`, or configured metrics exporter/collector. | Scrape target, `up`, sample freshness, scrape errors. |
| **Traces** | Micrometer Observation + Micrometer Tracing bridge. | OTLP exporter sends spans to OpenTelemetry Collector, then to tracing backend. | Exporter errors, collector accepted/refused spans, queue, and backend ingestion. |
| **Logs** | SLF4J/Logback or other logging implementation. | stdout/file → agent/collector → log backend. | Agent health, read errors, dropped records, backend ingestion, and log freshness. |

An application may still export metrics normally while traces are lost due to an OTLP exporter failure. Logs may keep writing to stdout even when the log shipper is down. Conversely, the tracing backend may have data while the Prometheus scrape endpoint is failing.

**Do not collapse all three signals into one generic alert.** Each pipeline needs its own health indicators and runbook; an overview dashboard can combine them so on-call sees overall system health.

### 2.1. Illustrative Pipeline

~~~mermaid
flowchart TB
    subgraph APP["Spring Boot + Spring Modulith"]
        MOD["Module-entry observations"]
        EVT["Event metrics"]
        HTTP["HTTP / application metrics"]
        TRACE["Micrometer Tracing"]
        LOG["Application logs"]
    end
    PROM["Prometheus"]
    COL["OpenTelemetry Collector"]
    LOGAGENT["Log agent / log collector"]
    TRACEBACK["Tempo / Jaeger"]
    LOGBACK["Loki / log backend"]
    MOD --> TRACE
    EVT --> PROM
    HTTP --> PROM
    TRACE --> COL --> TRACEBACK
    LOG --> LOGAGENT --> LOGBACK
~~~

This diagram illustrates one common deployment pattern. You can swap datasources/backends to match your infrastructure; what matters is clearly identifying the origin, protocol, and final destination of each pipeline.

### 2.2. The Module Graph Is Not a Telemetry Health Check

The `/actuator/modulith` endpoint shows the recognized application module structure. It does not prove spans were exported, event listeners completed, or the collector is healthy.

Similarly, a rising `module.events.published` counter shows publications are instrumented; it does not prove consumer spans reached the tracing backend. You need independent export verification signals.

## 3. Identifying Which Layer Lost Telemetry

A practical investigation technique is splitting the pipeline into stages and asking targeted questions at each stage.

| Stage | Question | Failure Signs |
| --- | --- | --- |
| Instrumentation | Is the application producing meters/spans/logs? | No observations, meters, or log records at the source. |
| Exporter / scrape | Is data leaving the application? | Export exceptions, scrape timeouts, HTTP 401/403/5xx, DNS/TLS errors. |
| Collector receiver | Is the collector receiving data? | Receiver refused rises; accepted stays flat despite traffic at source. |
| Processor / queue | Can the collector process and buffer data? | Processor drops, memory pressure, queue nearly full. |
| Collector exporter | Is the collector sending data to the backend? | Send failures, enqueue failures, queue not draining. |
| Backend ingest | Is the backend accepting and storing data? | Ingestion errors, write rejections, rate limits, storage failures. |
| Dashboard/query | Is data being queried correctly? | Broken datasource, wrong label selector, wrong time range, or query timeout. |

Not every metric is available in every version. OpenTelemetry Collector internal metric names, labels, and how telemetry is enabled vary by distribution and version. Check the collector's metrics endpoint and version-specific documentation before deploying queries to production.

## 4. Enabling and Securing Checkpoints in Spring Boot

### 4.1. Actuator and Prometheus Scraping

Example configuration for an internal environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus,modulith"
  endpoint:
    health:
      show-details: when_authorized
~~~

Prometheus registry dependencies in Gradle (if not already present in the project):

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

After startup, verify the endpoints in an authorized environment:

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/prometheus
curl -i http://localhost:8080/actuator/modulith
~~~

Do not expose all Actuator endpoints to the public internet. Use a dedicated management port/network policy when appropriate, protect endpoints with authentication/authorization, and allow access only to Prometheus or authorized management systems.

### 4.2. Prometheus Scrape Config

Example scraping the application endpoint:

~~~yaml
scrape_configs:
  - job_name: shop-service
    metrics_path: /actuator/prometheus
    scrape_interval: 30s
    static_configs:
      - targets:
          - shop-service:8080
~~~

This is an illustrative configuration. On Kubernetes, service discovery / `ServiceMonitor` / `PodMonitor` is typically used instead of static targets. If the endpoint uses TLS or authentication, configure scrape credentials and certificates per infrastructure policy; never hardcode passwords in dashboard files or repositories.

### 4.3. Tracing via OTLP

Example Spring Boot setup using the Micrometer Tracing OpenTelemetry bridge and OTLP exporter:

~~~kotlin
dependencies {
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
~~~

Example OTLP/HTTP endpoint:

~~~yaml
management:
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

Properties and auto-configuration depend on the Spring Boot version. Confirm the application actually creates the tracer/exporter beans and uses the right protocol endpoint. If using Brave/Zipkin, the export path differs; do not apply this OTLP configuration without the matching bridge/exporter.

### 4.4. Logs

In containers, applications typically write logs to stdout/stderr for collection by an agent or runtime. Check separately:

- Is the application emitting logs at the expected configured levels?
- Is the container runtime retaining the log stream?
- Is the agent reading the right path/stream and parsing timestamps?
- Is the agent reporting dropped records or backpressure?
- Is the log backend receiving, indexing, and making new logs queryable?

Do not infer that "no logs in the backend" means the application is not running. The log agent or backend may be failing.

## 5. Monitoring the OpenTelemetry Collector

The collector is a critical link in the trace pipeline. Scrape the collector's internal metrics using Prometheus or an equivalent monitoring system. Collector distributions and versions may configure telemetry metrics differently; enable the metrics endpoint per your deployed version's docs and restrict access to the management network.

### 5.1. Scraping Internal Metrics

Example Prometheus scrape config for a collector configured to listen on port 8888:

~~~yaml
scrape_configs:
  - job_name: otel-collector
    scrape_interval: 15s
    static_configs:
      - targets:
          - otel-collector:8888
~~~

Port 8888 is just an example. Check `service.telemetry.metrics` in your running Collector configuration and test the `/metrics` endpoint from a network reachable by Prometheus.

### 5.2. Internal Metric Groups to Observe

The metric names below are common in OpenTelemetry Collector Contrib. They can differ by version, distribution, feature gates, or telemetry configuration. Before creating alerts, inspect `/metrics` directly to confirm exact names, metric types, and labels:

| Group | Common Metric | Meaning |
| --- | --- | --- |
| Receiver | `otelcol_receiver_accepted_spans` | Number of spans accepted by the receiver. |
| Receiver | `otelcol_receiver_refused_spans` | Number of spans refused by the receiver. |
| Processor | `otelcol_processor_dropped_spans` | Number of spans dropped by a processor, if emitted. |
| Exporter | `otelcol_exporter_sent_spans` | Number of spans successfully sent by the exporter. |
| Exporter | `otelcol_exporter_send_failed_spans` | Number of spans that failed to send by the exporter. |
| Exporter queue | `otelcol_exporter_queue_size` | Current items in queue if queuing is enabled and metric exported. |
| Exporter queue | `otelcol_exporter_queue_capacity` | Queue capacity if metric is exported. |

Some metrics may be named per signal such as spans, metrics, or logs. Also inspect labels like `receiver`, `exporter`, `pipeline`, `service_name`, or equivalents to isolate pipelines. Do not copy queries verbatim from another environment without confirming the schema.

### 5.3. Alerting When the Collector Cannot Be Scraped

If Prometheus still targets the job, but the target is down:

~~~promql
up{job="otel-collector"} == 0
~~~

If the target disappears entirely from service discovery:

~~~promql
absent(up{job="otel-collector"})
~~~

The first alert detects an existing scrape target that fails to scrape; the second detects a missing series. You can use both or handle `absent` in rules depending on target management. If the collector runs multiple replicas, group by cluster/namespace/instance to scope the outage.

### 5.4. Alerting When Receivers Refuse Spans

Example:

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
) > 0
~~~

Rising receiver refusals can result from overload, invalid requests, size limits, or receiver errors. Cross-check collector logs and other accepted/refused metrics. Not all receivers expose a `receiver` label; adjust to actual metrics.

### 5.5. Alerting on Exporter Span Send Failures

~~~promql
sum by (exporter) (
  increase(otelcol_exporter_send_failed_spans[5m])
) > 0
~~~

This alert detects send failures within a 5-minute window. It does not confirm all traces were lost: the exporter might succeed on retry. Inspect the queue, sent spans, retries, and exporter logs to gauge actual impact.

### 5.6. Comparing Accepted vs. Sent

A strong signal worth investigating is when the collector accepts spans without successfully sending any while traffic is active:

~~~promql
sum(rate(otelcol_receiver_accepted_spans[5m])) > 0
and
sum(rate(otelcol_exporter_sent_spans[5m])) == 0
~~~

This query is a heuristic signal only. Tune it for the matching pipeline/receiver/exporter; a collector may have multiple receivers, multiple exporters, or processors that intentionally drop spans. Do not compare total accepted across all pipelines against a single exporter if your topology fans out or routes selectively.

### 5.7. Exporter Queue Nearly Full

If the exporter uses a sending queue and exposes both size and capacity:

~~~promql
otelcol_exporter_queue_size
/
otelcol_exporter_queue_capacity
> 0.8
~~~

The 80% threshold is an example for early warning. You may need a `for` duration to avoid alerts on brief spikes. If queue metrics are absent, check exporter queue configuration and alternative metrics. A nearly full queue typically signals a slow backend, network errors, or an exporter unable to drain fast enough.

### 5.8. Processor Span Drops

If your Collector version emits dropped-span metrics:

~~~promql
sum by (processor) (
  increase(otelcol_processor_dropped_spans[5m])
) > 0
~~~

Not every dropped span is an incident. Tail-sampling processors intentionally drop traces not matching policies; filter processors may drop telemetry by design. Distinguish intentional drops from error/overload drops before assigning severity. Per-processor/pipeline dashboards and logs help clarify this.

## 6. Alerting on Prometheus Scrapes and Stale Metrics

### 6.1. Application Cannot Be Scraped

~~~promql
up{job="shop-service"} == 0
~~~

If the target disappears from service discovery:

~~~promql
absent(up{job="shop-service"})
~~~

This is a scrape alert, not proof the application has completely stopped. The endpoint might be blocked by network policies, authentication, management ports, or TLS configuration.

### 6.2. Metric Has No New Samples

Example checking whether HTTP request metrics are absent over a period:

~~~promql
absent_over_time(
  http_server_requests_seconds_count{job="shop-service"}[10m]
)
~~~

Do not apply this rule blindly to low-traffic services. Without requests, an HTTP request counter remaining flat is normal. For meters created lazily upon first use, the series may not even exist before the first request.

### 6.3. Distinguishing Scrape Failures from No Traffic

| Observation | Likelihood | Action |
| --- | --- | --- |
| `up=0` | Prometheus cannot scrape the target. | Check network, endpoint, auth/TLS, and app availability. |
| `up=1`, request rate is 0 | Scraping works, no requests yet. | Verify expected traffic; do not alert on telemetry failure just because traffic is 0. |
| `up=1`, other meters rise while one meter disappears | Instrumentation or meter registration changed. | Check recent deploys, dependencies, filters, and naming. |
| `up` series disappears | Target discovery or scrape config dropped the target. | Check service discovery, labels, and Prometheus config. |
| `up=1`, stale sample timestamps | Scrape may be receiving stale/unupdated data, or query is wrong. | Check scrape logs, targets page, and sample freshness. |

Prometheus `up` confirms the scrape endpoint responded successfully; it does not prove every meter in the application is registered properly. Maintain a canary metric or expected metric set for critical signals.

## 7. Alerting on Trace Export and Log Shipping

### 7.1. Missing Traces Do Not Always Mean a Broken Exporter

A trace may be absent from the backend for many reasons:

- Sampling intentionally dropped the trace.
- The request did not pass through span-creating instrumentation.
- Parent-based sampling inherited a non-sampled decision.
- A span was created, but context was lost across an async/message boundary.
- The application exporter failed to send it.
- The collector dropped it or has not finished tail-sampling decisions.
- Backend ingestion/indexing/querying encountered errors.

Consequently, `absent(trace)` style alerts at the backend are prone to false positives. You must understand expected traffic, sampling policies, and use a dedicated synthetic trace to verify the pipeline.

### 7.2. Monitoring the Exporter Inside the Application

Spring Boot / Micrometer Tracing exporters may log export errors to application logs or library loggers. Collect those logs and watch for:

- Connection, DNS, TLS, or authentication errors to the OTLP endpoint.
- Deadlines/timeouts when sending batches.
- Rising retries or dropped batches after retry exhaustion.
- Queue/worker backlogs if the exporter buffers spans.

Do not assume every bridge/exporter emits a unified Micrometer metric for export failures. Depending on the implementation, reliable indicators may live in exporter logs, OpenTelemetry SDK metrics, or collector receiver metrics.

### 7.3. Log Agents and Log Backends

Metric names differ across Fluent Bit, Vector, Filebeat, OpenTelemetry Collector, and other agents. When configuring alerts, map metrics corresponding to:

| Indicator | What to Detect |
| --- | --- |
| Agent process/target health | Agent stopped or cannot be scraped. |
| Records read/processed | Whether the agent is still reading source logs. |
| Records dropped/rejected | Logs dropped due to parse errors, buffers, or policies. |
| Retry/failed requests | Failures sending to the log backend. |
| Buffer/queue utilization | Agent experiencing backpressure or running low on disk/memory. |
| Backend ingest/freshness | Whether new logs arrive and are queryable. |

Specific metric names depend on the agent. Never invent queries from guessed names; check the agent's metrics endpoint, exporter docs, and reference dashboards.

### 7.4. Detecting When the Log Pipeline Stops Shipping

Having no new logs from a module can be normal if the module is idle. To verify the pipeline, emit a periodic **log canary** from a test component with fixed fields such as `telemetry.canary=true`, service, and environment. A checker queries the log backend and updates the timestamp of the latest successful find:

~~~text
telemetry.canary=true
service.name=shop-service
environment=staging
~~~

The checker can expose a metric:

~~~text
telemetry_canary_last_success_timestamp_seconds
~~~

This is a custom checker metric, not a built-in Spring Boot metric. Alert when the last success timestamp grows too old:

~~~promql
time() - telemetry_canary_last_success_timestamp_seconds > 180
~~~

Use this check only when the checker actually queries the backend and confirms new records—not merely when the application writes logs to stdout.

## 8. Synthetic Canaries: End-to-End Verification

Collector internal metrics show that the collector is running, but do not prove a specific span traveled from the application to the backend and became queryable. A **synthetic canary** adds end-to-end verification.

### 8.1. Canary Flow

~~~mermaid
sequenceDiagram
    participant C as Canary scheduler
    participant A as Spring Boot canary instrumentation
    participant O as OTLP / Prometheus / log pipeline
    participant B as Backend
    participant V as Canary verifier
    participant P as Prometheus
    C->>A: emit canary span/log/metric
    A->>O: export telemetry
    O->>B: collector/agent forwards
    V->>B: query new record by canary ID
    B-->>V: record found
    V->>P: update last_success_timestamp
~~~

Verify each signal separately:

- **Metrics canary:** Prometheus scrapes an updated heartbeat gauge/counter from the target.
- **Trace canary:** the application creates a span with a fixed name/attribute; the verifier finds the new trace in the tracing backend.
- **Log canary:** the application writes a log marker; the verifier finds the new record in the log backend.

Canaries must be lightweight, trigger no business side effects, and contain no personal data. Use a random ID in traces/logs if you need to correlate individual runs, but never promote that ID into a metric label.

### 8.2. Do Not Let Sampling Drop Canary Traces

If canary traces pass through the same 5% head sampler as regular requests, 95% of runs may not be exported. The checker would then fire false alerts. Design canary traces to be deterministically sampled via dedicated configuration, or use a synthetic service/pipeline with 100% sampling generating tiny test volume.

If deterministic canary sampling cannot be guaranteed, account for probability and design checks accordingly; do not treat a sampled-out canary run as an exporter failure.

### 8.3. Heartbeat Metrics and Freshness Alerts

The verifier can emit metrics:

~~~text
telemetry_canary_last_success_timestamp_seconds{signal="traces"}
telemetry_canary_last_success_timestamp_seconds{signal="logs"}
telemetry_canary_last_success_timestamp_seconds{signal="metrics"}
~~~

These series are custom metrics emitted by the verifier. General alert:

~~~promql
time() - telemetry_canary_last_success_timestamp_seconds > 180
~~~

You can group by `signal`, `service`, and `environment`. Use only bounded-domain labels; never add canary IDs, trace IDs, or timestamps as labels.

### 8.4. Setting Canary Interval and Thresholds

For example, the canary runs every minute and alerts when no new record appears within three minutes. The window must account for:

- Scheduler cadence and jitter.
- Prometheus scrape interval.
- `decision_wait` if traces pass through a tail-sampling processor.
- Batch/export delays and backend indexing time.
- Acceptable delay per telemetry SLO.

Do not set the threshold equal to a single interval. If the backend normally takes 30 seconds to index, a 1-minute canary with a 60-second threshold will flap.

### 8.5. Canaries Do Not Replace Internal Monitoring

If a canary fails, the checker only tells you the end-to-end pipeline failed. It does not immediately pinpoint which layer broke. Combine it with collector internal metrics, Prometheus target health, agent health, and backend ingestion metrics to isolate the fault.

## 9. Connecting Alerts to Spring Modulith

### 9.1. Module-Entry Spans

When Spring Modulith observability is enabled, module-entry observations can become spans via Micrometer Tracing. Module tags such as:

- `module.identifier`
- `module.name`
- `module.method`
- `module.invocation-type`

allow filtering traces by module. If traces do not appear, check in sequence:

1. Did the call cross an instrumented Spring-managed module API?
2. Does `ObservationRegistry` have a tracing handler?
3. Is the Micrometer Tracing bridge/exporter configured?
4. Did sampling drop the trace?
5. Are the OTLP receiver/collector/backend receiving and storing traces?

Do not create a "module has no spans" alert simply because a module has no traffic. If a critical module must run periodically, rely on expected traffic or intentional synthetic requests.

### 9.2. Event Metrics

Spring Modulith provides event publication metrics such as `module.events.published` and per-module/event-type counters. You can use them to verify event publication stays active, but these counters do not prove events were processed or telemetry reached the backend.

For example, once verified on `/actuator/prometheus`, you can track publication rates by module/event type. If Prometheus scrapes succeed yet event meters vanish after a deploy, check the Insight Starter, event instrumentation, meter filters, and name/label changes.

### 9.3. Event Publication Registry and Telemetry Export Are Separate Pipelines

The Event Publication Registry tracks publications to transactional listeners and completion state per configured mechanism. It verifies event processing/recovery. The collector exporter queue tracks forwarding telemetry to backends. These mechanisms solve different problems.

If a listener fails, the registry shows incomplete publications; if span export fails, collector/exporter metrics show telemetry backpressure. Never substitute one counter type for the other.

### 9.4. Context Propagation and Broken Traces

Asynchronous listeners can run on different executor threads. If context propagation is not configured, listener spans may fail to link back to the parent trace. That is a trace-continuity bug, not necessarily an exporter failure.

For internal executors, check `ContextPropagatingTaskDecorator` or the appropriate context propagation mechanism. Across Kafka/RabbitMQ or process boundaries, verify trace context injection/extraction via message headers and framework instrumentation. Pipeline alerts must distinguish "span missing parent" from "span not exported."

## 10. Writing Alert Rules and Tiering Severity

Alerts should tell on-call the impact level and next action. Do not mark every exporter error critical immediately if the exporter is retrying successfully with zero data loss.

| Severity | Example Condition | Response |
| --- | --- | --- |
| **Critical** | Entire collector target down; sustained end-to-end canary failure; continuous exporter send failures with full queue. | On-call responds immediately, assesses telemetry loss, and restores pipeline. |
| **Warning** | Queue above 80% for a period; brief receiver refusal increase; exporter retrying but still delivering. | Check capacity, backend latency, and network. |
| **Info** | Intentional tail-sampling drops or low-traffic module. | Record for analysis; do not wake on-call. |

### 10.1. Example Prometheus Alert Rules

Collector metrics in this example must be verified on your actual endpoint. Canary metrics are custom metrics emitted by the verifier:

~~~yaml
groups:
  - name: telemetry-pipeline
    rules:
      - alert: OTelCollectorTargetDown
        expr: up{job="otel-collector"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "OpenTelemetry Collector target is down"
          description: "Prometheus cannot scrape the collector metrics endpoint."

      - alert: OTelExporterSendFailures
        expr: sum(increase(otelcol_exporter_send_failed_spans[5m])) > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Collector exporter has send failures"
          description: "Check exporter logs, queue utilization, network and backend ingestion."

      - alert: OTelExporterQueueNearlyFull
        expr: otelcol_exporter_queue_size / otelcol_exporter_queue_capacity > 0.8
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Collector exporter queue is nearly full"
          description: "The exporter may be unable to drain telemetry at the incoming rate."

      - alert: TelemetryTraceCanaryStale
        expr: time() - telemetry_canary_last_success_timestamp_seconds{signal="traces"} > 180
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "No recent trace canary found in the backend"
          description: "End-to-end trace delivery or backend query may be failing."
~~~

These rule templates must be adapted to your environment's metric names, labels, queue configuration, and SLOs. If a metric is not emitted by your Collector, the rule will not behave as expected; verify by running queries directly in Prometheus before deploying.

### 10.2. Avoiding Overly Sensitive Alerts

- Use `for` durations to filter brief spikes or scrape jitter.
- Base thresholds on baselines and SLOs rather than arbitrary guesses.
- Separate warning/critical by duration and impact.
- Do not alert on trace errors merely because span counts drop when sampling policy is intentionally changed.
- Handle no-data explicitly; distinguish absent series from zero values.
- Use grouping so a single collector outage does not spawn hundreds of alerts per span/module.

### 10.3. Grouping and Routing with Alertmanager

When multiple replicas or pipelines fail together, Alertmanager should group alerts sharing a root cause into one notification. Conceptual routing configuration example:

~~~yaml
route:
  receiver: platform-warning
  group_by: ["alertname", "cluster", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
      receiver: platform-oncall
    - matchers:
        - severity="warning"
      receiver: platform-warning
~~~

Receivers must be declared for your organization's notification systems; webhook URLs, tokens, and credentials should be managed via separate secrets/configs. Never commit credentials into rule files or dashboards.

You can add inhibition rules so critical alerts suppress matching warnings when the same pipeline is down, avoiding duplicate notifications for one incident. Test routing/grouping with sample alerts before enabling production notifications.

## 11. Runbook: Investigating Telemetry Export Failures

A good alert should point to concrete investigation steps. Below is a check sequence that isolates the failing layer without changing multiple configs at once.

### Step 1 — Confirm Scope and Start Time

- Only one service/module or the entire cluster?
- Only traces, metrics, logs, or all three?
- Did the issue start after a deploy, sampling change, certificate rotation, or network change?
- Was there business traffic during that window?
- Which canary is stale and when did it last succeed?

If only one module lacks spans, first verify the module receives traffic and calls cross instrumented Spring-managed boundaries.

### Step 2 — Check the Application Source

For metrics:

~~~bash
curl -i http://shop-service:8080/actuator/health
curl -s http://shop-service:8080/actuator/prometheus
~~~

For traces, inspect application/exporter logs for OTLP errors, timeouts, DNS, TLS, authentication, or retry exhaustion. Verify sampling probability and bridge/exporter configuration.

For logs, inspect container stdout/stderr and the log agent. Confirm the application emits records and the agent can still read the source.

### Step 3 — Check Scrapes and Collector

- The Prometheus targets page shows which scrape target is down and the exact HTTP/network error.
- Collector `/metrics` shows receiver accepted/refused, processor drops, exporter sent/failed, and queues if exposed.
- Collector logs reveal config errors, failed component initialization, authentication/TLS, or backend unavailability.
- Verify receivers/exporters belong to the right pipeline and signal; traces, metrics, and logs may use separate receivers/exporters.

### Step 4 — Check the Backend

- Does the backend expose health/ingestion metrics or an API status?
- Are there write rejections, rate limits, full storage, or index failures?
- Are queries targeting the right service, environment, time range, and datasource?
- Can the canary verifier query new records?

If the collector exporter reports successful sends while backend queries return nothing, check tenant, namespace, retention, indexing delay, and query filters.

### Step 5 — Check Whether Intentional Sampling Applies

For traces, inspect head sampling and tail sampling policies. Unsampled traces will not appear even when the exporter works fine. If using tail sampling, ensure candidate spans reach the collector and spans of the same trace route consistently.

For metrics, Prometheus scrapes do not depend on trace sampling. Never explain missing HTTP metrics by pointing to trace sampling.

### Step 6 — Recover and Verify

After remediation:

1. Confirm collector receiver accepted increases.
2. Confirm exporter sent increases and send failures/queue decrease.
3. Run a fresh canary and wait for the verifier to find the record in the backend.
4. Check dashboards and query traces/logs by service/environment.
5. Confirm alerts auto-resolve after a stability period.
6. Document the root cause, telemetry outage window, and any known affected traces/logs.

Do not merely restart the collector and declare recovery. Confirm fresh telemetry traverses the entire pipeline.

## 12. Common Issues and Troubleshooting

| Symptom | Possible Cause | Troubleshooting Direction |
| --- | --- | --- |
| Blank dashboard while app still serves requests | Prometheus scrape, collector, or backend failed. | Check each stage; use canaries to verify end-to-end. |
| `up=0` for service | Wrong target/port/path, auth/TLS, or app management endpoint unreachable. | Check Prometheus target error and Actuator endpoint from scrape network. |
| Collector target down | Collector stopped, metrics endpoint not enabled, or port blocked. | Check process/pod, telemetry metrics config, and network policy. |
| Receiver refused rising | Collector overloaded, invalid requests, or payload limits. | Read collector logs, check memory/CPU and sender batch size. |
| Exporter send failures rising | Backend down, DNS/TLS/auth errors, timeouts, or rate limits. | Check endpoint, certificates, credentials, and backend ingestion. |
| Queue growing continuously | Exporter cannot drain fast enough or backend/network is slow. | Check downstream, scale capacity carefully, and tune batch/queue settings. |
| Processor dropped spans rising | Filter/tail-sampling policy or processor overload. | Separate intentional drops from overload; inspect processor/pipeline labels. |
| Traces vanish while metrics remain | Tracing bridge/exporter/collector trace pipeline or sampling issue. | Check OTLP exporter, sampling, and tracing backend independently. |
| Metrics vanish while traces remain | Prometheus scrape/registry endpoint or metrics pipeline issue. | Check `/actuator/prometheus`, registry, and Prometheus target. |
| Logs missing in backend while stdout works | Log agent, parsing, buffering, or backend ingest failure. | Check agent metrics/logs and backend freshness. |
| No module spans after deploy | Insight Starter/instrumentation changed, module boundary bypassed, or sampling. | Check dependencies, module-entry observations, tracer handler, and trace path. |
| Event publications rise while listeners do not finish | Publication counter does not measure listener outcome. | Check Event Publication Registry and dedicated outcome metrics. |
| Canary trace stale while collector is healthy | Sampling dropped canary, wrong backend query, or trace not yet indexed. | Guarantee canary sampling, verify query/tenant, and check backend delay. |
| Queue-full alerts firing continuously | Load exceeds capacity or sustained backend bottleneck. | Scale appropriately, check persistent queue/storage and ingest limits. |

## 13. Testing Alerts Before Going to Production

Do not just write PromQL and wait for a real outage to learn whether alerts work.

### 13.1. Checking Rule Syntax

For Prometheus:

~~~bash
promtool check rules telemetry-alerts.yml
~~~

For Alertmanager:

~~~bash
amtool check-config alertmanager.yml
~~~

These commands check syntax/structure; they do not prove metric names exist or queries return expected data. Run queries on Prometheus and inspect alert states in a test environment.

### 13.2. Controlled Failure Drills

In staging or a lab environment:

1. Temporarily block the collector scrape endpoint to test the target-down alert.
2. Send OTLP to a nonexistent test endpoint to observe exporter retries/failures.
3. Generate light canary load to verify receiver accepted and exporter sent.
4. Intentionally slow the backend to observe queue growth and warning alerts.
5. Temporarily stop the log agent to verify the stale log canary alert.
6. Restore pipelines and confirm alerts resolve.

Do not perform fault injection in production without an approved plan, blast-radius scope, and rollback mechanism.

### 13.3. Testing No-Data and Sampling

- Create a zero-traffic period and confirm alerts do not treat it as an export failure.
- Adjust sampling in staging and verify trace counts change as intended while metrics continue unaffected.
- Ensure canary traces are sampled or alerts account for sampling.
- Verify modules scheduled to be idle do not fire false "missing span" alerts.
- Verify datasource/query failures have dedicated alerts rather than being mistaken for zero telemetry.

### 13.4. Testing Notifications

Send sample alerts for each severity and confirm:

- Notifications reach the right on-call group.
- Content includes service, environment, signal, timestamp, and dashboard/runbook links.
- Alerts sharing a root cause group properly.
- Inhibition does not suppress critical alerts.
- Recovery/resolved notifications behave according to policy.

## 14. Production Checklist

1. **Separate signals:** maintain distinct health/alerts for metrics, traces, and logs.
2. **Monitor the source:** verify applications still generate observations, meters, and log records.
3. **Monitor scraping:** track Prometheus target health and freshness.
4. **Monitor the collector:** track receiver accepted/refused, processor drops, exporter sent/failed, and queues.
5. **Monitor the backend:** track ingestion, rejections, storage, queries, and indexing delay.
6. **Maintain end-to-end canaries:** confirm new records are queryable in the backend.
7. **Account for sampling:** do not treat intentional sampling as export failure; deterministically sample canary traces.
8. **Track modules:** ensure module-entry spans and event metrics have stable schemas/tags.
9. **Separate event reliability:** Event Publication Registry does not replace collector export health.
10. **Set severity and `for`:** base on SLOs, tolerance windows, and impact.
11. **Reduce alert noise:** apply grouping, inhibition, no-data handling, and traffic floors.
12. **Secure endpoints:** restrict Actuator, collector metrics, Grafana, and backends to authorized consumers.
13. **Test thoroughly:** validate rules, run real queries, and rehearse exporter/collector/backend failures in staging.
14. **Maintain runbooks:** every alert has an owner, verification steps, recovery confirmation, and escalation path.

## 15. Practice Exercises

### Exercise 1 — Detecting Prometheus Scrape Failures

Configure Prometheus to scrape `/actuator/prometheus`. Create an alert when `up` equals 0 for two minutes. In a test environment, point to an invalid target port, observe alert state transitions, and then restore it.

### Exercise 2 — Monitoring Collector Exporters

Enable internal metrics for OpenTelemetry Collector. Confirm actual sent/failed span metrics. Write queries to detect send failures and queue utilization; document exact environment-specific labels and versions.

### Exercise 3 — Synthetic Trace Canary

Emit a canary span every minute, ensuring it is sampled and exported. Write a verifier that searches the tracing backend for new traces and updates `telemetry_canary_last_success_timestamp_seconds`. Pause the collector in staging and confirm the stale alert fires.

### Exercise 4 — Distinguishing the Three Signals

Create three independent failure scenarios: Prometheus cannot scrape metrics, OTLP trace exporter fails to send, and the log agent stops. Confirm only the matching alert fires and the runbook points to the right layer.

### Exercise 5 — Event Metrics and Listeners

Publish `OrderPlaced`, observe `module.events.published`, then make the listener fail in a test environment. Compare the publication counter with Event Publication Registry state and outcome metrics. Explain why they cannot substitute for each other.

### Exercise 6 — Alert Noise and No Traffic

Create a period with zero requests while scrapes still succeed. Verify missing HTTP metric rules do not fire false errors. Then shut down the canary pipeline to confirm freshness alerts still catch telemetry loss.

### Self-Check Questions

**Q1.** Why can't a single generic alert cover metrics, traces, and logs?

**A:** The three signals have different sources, protocols, and export pipelines. One pipeline can fail while the other two keep working.

**Q2.** Does `up=0` mean the application has stopped?

**A:** Not necessarily. Prometheus failed to scrape the target; causes can include network, endpoint, authentication, TLS, or the application itself.

**Q3.** Why are synthetic canaries needed?

**A:** Internal metrics show the collector is running, while a canary confirms an actual record travels from source to backend and becomes queryable.

**Q4.** Are missing traces always an exporter failure?

**A:** No. Traces may be dropped by sampling, instrumentation may not create spans, context may be lost, or backend queries may be wrong.

**Q5.** Does `module.events.published` prove listeners processed events successfully?

**A:** No. That counter reflects publication; evaluating listeners requires Event Publication Registry status or outcome metrics.

**Q6.** When the exporter queue grows continuously, what should you inspect?

**A:** Backend latency/availability, network, retries, exporter capacity, and ingestion throughput versus incoming telemetry rate.

## 16. References

- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposing and securing management endpoints.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer metrics and Prometheus integration.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, bridges, sampling, and exporters.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight Starter, module-entry spans, and event metrics.
- [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): configuring and observing internal Collector metrics and logs.
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): diagnosing receivers, processors, exporters, and pipelines.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): defining alert rules, labels, and annotations.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, inhibition, and notifications.
- [Grafana — Alerting](https://grafana.com/docs/grafana/latest/alerting/): managing alert rules, contact points, and notification policies.

**Key Takeaway:** To know whether telemetry is being exported, inspect each stage of each signal: the application creates data, the exporter/scrape sends it, the collector receives and processes it, and the backend ingests and queries it. Use internal metrics to isolate issues, synthetic canaries to confirm end-to-end delivery, and runbooks to distinguish pipeline failures from sampling or zero traffic. The module graph, event publication metrics, and Event Publication Registry provide Spring Modulith context; they do not replace telemetry pipeline health monitoring.
