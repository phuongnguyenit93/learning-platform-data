# Internal Signals of the SDK, Java Agent, and Collector

To diagnose an OpenTelemetry pipeline, you need to observe both the application emitting telemetry and the components receiving, processing, and exporting data. A dashboard showing only request latency or business metrics does not tell you whether the Java Agent was loaded, whether the SDK is dropping spans because its queue is full, whether the Collector is refusing OTLP traffic, or whether the exporter is holding a backlog because the backend is unresponsive.

Different components expose different internal signals. The OpenTelemetry SDK provides logs and certain operational information depending on the implementation; the Java Agent writes startup logs and instrumentation diagnostics; Spring Boot Actuator/Micrometer reflects application health; and the Collector emits its own metrics and logs about receivers, processors, exporters, queues, and runtime behavior. These signals must be distinguished from the business telemetry collected by the application itself.

This lesson explains how to enable and read internal signals from the SDK, Java Agent, and Collector; how to combine them with Spring Boot Actuator; key receiver, exporter, queue, and runtime indicators; health check and debug endpoints; dashboards, alerts, and a step-by-step procedure for tracing a missing span or metric from the JVM to the backend.

## Three Signal Layers to Monitor

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["OpenTelemetry Java Agent / SDK"]
    B --> C["OTLP receiver"]
    C --> D["Collector processors"]
    D --> E["Exporter queue and retry"]
    E --> F["Telemetry backend"]
    B -. "agent / SDK logs and diagnostics" .-> G["Application diagnostics"]
    A -. "Actuator / Micrometer" .-> G
    C -. "accepted / refused" .-> H["Collector internal telemetry"]
    D -. "drops / processing" .-> H
    E -. "queue / send failures" .-> H
    H --> I["Monitoring backend"]
~~~

| Layer | Primary Signals | Questions Answered |
|---|---|---|
| JVM, SDK, and Java Agent | Agent startup logs, instrumentation diagnostics, exporter errors, queue/flush behavior, JVM metrics | Did the agent load properly? Is the SDK creating and exporting data? |
| Spring Boot application | Actuator health, request metrics, thread pools, connection pools, JVM memory/GC | Is the application healthy and still able to process requests? |
| OpenTelemetry Collector | Receiver accepted/refused, processor behavior, exporter sent/failed, queue, memory, and runtime | Is data reaching the Collector, being processed, and being sent to the backend? |
| Backend | Ingest, rejected data, active series, trace availability, query latency | Is the backend receiving and storing data as expected? |

No single signal proves the entire delivery path works. For example, a Collector health check returning healthy only indicates that the process/extension is responding to the health endpoint as configured; it does not prove that the backend is receiving telemetry.

## Distinguishing Workload Telemetry from Self-Telemetry

**Workload telemetry** describes the observed system: HTTP requests, database calls, JVM heap, business counters, and application logs.

**Self-telemetry** describes the component generating or forwarding telemetry itself: how many spans the SDK exports, how many records the OTLP receiver accepts, how many times the exporter fails, how many requests are in the queue, and how much memory the Collector uses.

Examples:

| Data | Classification |
|---|---|
| `http.server.request.duration` of the orders API | Workload metric |
| Java Agent log reporting failure to instrument a library | Agent diagnostic log |
| `otelcol_receiver_accepted_spans` | Collector self-metric |
| `jvm.memory.used` of the Spring Boot process | JVM workload/runtime metric |
| `otelcol_exporter_send_failed_spans` | Collector self-metric |

Self-telemetry also needs to be collected and protected. If a Collector fails and its self-telemetry is only sent through that same Collector to the same failing backend, operators can lose the very data needed for diagnosis. There should be a scrape path or an independent monitoring channel appropriate to the criticality of the system.

## OpenTelemetry SDK Signals in the JVM

The SDK performs several steps before data reaches the Collector:

- Creates spans and updates the span context during a request.
- Records attributes, events, links, and status.
- Applies the sampler before or during span recording.
- Passes spans to a processor, typically `BatchSpanProcessor`.
- Aggregates metric data points by instrument and Resource.
- Exports logs if the application has configured an OpenTelemetry Logs SDK/bridge.
- Sends OTLP payloads and handles timeouts, retries, or final failures according to the exporter.

When diagnosing, separate three cases:

1. **No data is created:** instrumentation does not run, the sampler drops the span, code does not pass through an instrumented path, or the metric instrument is not updated.
2. **Data is created but not exported yet:** processor queue, metric reader interval, or shutdown/flush has not completed.
3. **Export was attempted but failed:** endpoint, DNS, TLS, authentication, timeout, or the Collector receiver has an issue.

Not every Java SDK version exposes the same set of public internal metrics. Check the actual SDK/Agent version and logs; do not assume every queue state or dropped span count has a standard metric with the same name.

### BatchSpanProcessor and Export

For traces, `BatchSpanProcessor` typically buffers spans in an in-memory queue and exports them in batches. Important operational parameters include:

| Parameter | Meaning | Signs to Watch |
|---|---|---|
| `maxQueueSize` | Maximum number of queued spans | A full queue can cause new spans to be dropped |
| `maxExportBatchSize` | Maximum number of spans in a single batch | Too large a batch increases payload size and export time |
| `scheduleDelay` | Wait interval between scheduled exports | Increasing the delay makes data appear later |
| `exportTimeout` | Maximum duration for a single export | Repeated timeouts indicate a slow or unreachable endpoint |

The Java Agent/SDK can receive BSP settings via system properties or environment variables. For example:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=8192
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=1024
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
OTEL_EXPORTER_OTLP_TIMEOUT=10000
~~~

Variable names and units must be checked against the running Java Agent/SDK version. `maxExportBatchSize` must be less than or equal to `maxQueueSize`. These are configuration examples, not recommended values for every application. Increasing the queue increases heap usage and does not provide durable storage.

When export is slower than span creation for a sustained period, the queue grows up to its limit. Monitor exporter logs, heap/GC, and export rate together. Simply increasing `maxQueueSize` may delay when drops start, but it increases memory consumption and GC pressure.

### MetricReader and Logs Processor

Metrics are typically collected periodically by `PeriodicMetricReader` or flow through a Micrometer registry/exporter. Therefore, data is not necessarily sent immediately when an instrument is updated. When metrics are delayed or missing, check:

- The reader's export interval and timeout.
- Metric temporality and aggregation.
- Whether the reader is closed/flushed according to lifecycle.
- Whether the exporter receives a response or returns an error.
- Whether cardinality limits or filters drop data points.

Logs use `BatchLogRecordProcessor` if the application has configured the OTel Logs SDK/bridge. If Spring Boot only writes logs via Logback/Log4j without an appender/bridge/export pipeline, not seeing OTel log records does not mean the Collector is dropping logs. Verify the actual logging path before investigating the Collector.

## Diagnosing the Java Agent

The Java Agent works by attaching instrumentation to the JVM at startup. Startup logs are useful evidence to confirm the agent was loaded, read its configuration, and initialized its exporter.

When deeper investigation is needed, you can enable debug logging:

~~~bash
java -Dotel.javaagent.debug=true -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
~~~

Debug mode produces more detailed logs about agent initialization and instrumentation. Only enable it for as long as needed because logs can be very verbose and increase I/O. Do not leave debug enabled continuously in production without evaluating its cost and log contents.

Information groups to look for:

- Whether the agent JAR was loaded and which version is running.
- Whether configuration is read from system properties, environment variables, or a file.
- Which exporter and propagators were initialized.
- Whether instrumentation for frameworks/database clients is enabled.
- Which libraries or classloaders are incompatible.
- OTLP connection, TLS, or authentication errors.
- Warnings about duplicate instrumentation or extensions failing to load.

If the agent does not load, the application can still start and serve requests normally. Therefore, the Spring Boot health endpoint is not enough to confirm auto-instrumentation is working. Check the agent startup logs and verify that a test request produces a span in the backend.

### When Should Debug Be Enabled?

| Situation | Action |
|---|---|
| No server spans | Confirm `-javaagent` is passed to the right JVM and inspect startup logs |
| One framework has no spans | Check framework version, instrumentation module, and classloader |
| Spans exist but are not exported | Inspect exporter logs, endpoint, TLS, auth, and timeout |
| Spans are nested twice | Check whether the agent and manual instrumentation both instrument the same operation |
| Configuration does not behave as expected | Check configuration sources and precedence for the Java Agent version |
| Fails only in one environment | Compare JAR/version, JVM args, environment, and dependency tree |

After collecting evidence, turn off debug and retain only the necessary log excerpts with sensitive information removed. Do not share raw startup logs if they contain internal endpoints, headers, or secret configuration values.

## Combining Spring Boot Actuator and Micrometer

Actuator provides visibility into application health and state. Commonly useful endpoints:

| Endpoint | Purpose |
|---|---|
| `/actuator/health` | Health status of the application and health indicators |
| `/actuator/metrics` | Query meters managed by Micrometer |
| `/actuator/prometheus` | Expose metrics in Prometheus format if a suitable registry is configured |
| `/actuator/info` | Build/version information if provided by the application |

Example exposure configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when_authorized
~~~

Expose only endpoints that are actually used. `/actuator/prometheus` requires the corresponding Prometheus registry; it does not appear automatically just by adding Spring Boot Actuator. Place endpoints on a management network or require appropriate authentication/authorization. Do not expose `/actuator/env`, `/actuator/configprops`, `heapdump`, or endpoints that can leak configuration and sensitive data publicly.

Actuator metrics and OpenTelemetry SDK metrics can be two different instrumentation paths. If Micrometer is exported via an OpenTelemetry registry/bridge, inspect that specific bridge; if it is scraped by Prometheus, that is a separate scrape path. Avoid registering two exporters for the same meter unintentionally, as this can produce duplicate data or increase cost.

## Collector Self-Telemetry

The Collector can export its own metrics and logs. Key signals grouped by source:

| Group | Example Metric / Signal | Meaning |
|---|---|---|
| Receiver | `otelcol_receiver_accepted_spans`, `otelcol_receiver_refused_spans` | Number of spans received and refused |
| Receiver metrics/logs | `otelcol_receiver_accepted_metric_points`, `otelcol_receiver_refused_metric_points`, `otelcol_receiver_accepted_log_records` | Throughput and refusals per signal |
| Exporter | `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans` | Number of spans exported successfully or failed |
| Exporter queue | `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity` | Queue backlog and capacity if the exporter uses a sending queue |
| Runtime | Heap, allocation, CPU, uptime, process memory | Resource pressure and Collector lifecycle |
| Logs | Export retry, component startup, config error, refused data | Detailed causes of operational errors |

Names, labels, and metric levels may vary by Collector version/distribution and exporter helper. Starting with Collector v0.106.1, metrics emitted by Collector components typically have the `otelcol_` prefix; metrics produced by instrumentation libraries may retain their original names. The Prometheus exporter may also add a `_total` suffix or unit suffixes depending on `without_type_suffix` and `without_units` settings. Some metrics only appear when the corresponding queue or component is enabled. Inspect the actual self-telemetry endpoint of the deployed Collector and check the documentation for that version before writing dashboards or alerts.

### Configuring the Collector Metrics Endpoint

By default, the Collector can expose internal metrics via a Prometheus endpoint at `127.0.0.1:8888/metrics` and write logs to `stderr`. The default metrics level is `normal`. For Collector versions that support configuring telemetry readers, you can explicitly configure a Prometheus pull reader:

~~~yaml
service:
  telemetry:
    logs:
      level: info
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 127.0.0.1
                port: 8888
~~~

This is the telemetry readers structure used in newer Collector versions. This schema is still evolving and may change between releases. Older versions used `service.telemetry.metrics.address`; starting with Collector v0.123.0, that `address` field is ignored. Do not mix the two schemas. Check the sample configuration for your exact distribution and run the validate command of the deployed binary before rollout. Use `127.0.0.1` when the Prometheus agent runs on the same host/pod; if remote scraping is needed, bind to an appropriate interface and protect it with a network policy/firewall.

`level: detailed` provides more internal detail than the basic level, but it can increase metric count and overhead. Start with a level appropriate for your operational goals; only raise the level when investigating a specific issue.

Older configuration examples may use `address: 127.0.0.1:8888` on versions that still support that field. If the Collector reports an error on the `readers` or `address` field, the schema does not match the version. Do not edit by guessing; check the version and component distribution.

### Receiver Accepted/Refused

Receiver counters help distinguish data not reaching the Collector from data that arrived but was rejected:

- `accepted` increases when the receiver accepts records/points.
- `refused` increases when the receiver cannot accept data due to protocol errors, capacity, authentication, or other conditions.
- Compare per signal to determine whether only traces, metrics, or logs are affected.

If the application reports successful exports but `accepted` does not increase, check another endpoint/receiver, scrape target, tenant routing, or metric name/version. If `refused` increases, inspect receiver logs, payload size, authentication, memory pressure, and rate limiting.

### Exporter Sent/Failed and Queue

Exporter metrics show how data is progressing to the backend delivery step:

- Increasing `sent` indicates the exporter completed sending operations according to the exporter's semantics.
- Increasing `send_failed` indicates failed send attempts after corresponding processing/retries.
- Continuously increasing `queue_size` indicates the sending consumer is slower than the producer or the backend is failing.
- A queue near capacity warns of enqueue failure risk or backpressure.

Do not expect `receiver accepted` to equal `exporter sent` at every point in time. Processors may filter, tail-sample, fan out, batch, or route data to multiple exporters. Queues introduce latency; exporters may retry; and some exporters report partial success. Any comparison must account for the pipeline graph and processing policies.

## Collector Logs and Log Levels

Collector logs explain things that metric counters cannot show:

- Whether components started successfully.
- Whether receivers/exporters bound to the right endpoints.
- Whether a config field or component is unsupported.
- Whether the backend returned TLS, authentication, rate limit, or payload errors.
- Whether retry/backoff is occurring and how long it has lasted.
- Whether a processor is rejecting or dropping data.
- Whether the queue/storage extension has read/write errors.

Too low a log level can hide root causes; continuous debug logging can generate heavy I/O, consume disk space, and leak endpoints or metadata. Use `info`/`warn`/`error` by default, increase verbosity for a limited window during investigation, and send logs to a system with appropriate retention and access controls.

Do not log full telemetry payloads just for diagnosis. Attributes may contain user IDs, URLs, SQL, or PII. If you need to debug payloads, use synthetic data in staging or redact before logging.

## Health Check Is Not End-to-End Proof

The Collector `health_check` extension can provide an endpoint to probe the process:

~~~yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
~~~

This endpoint is suitable for liveness/readiness according to how it is configured and supported by your version. It does not prove:

- The Java Agent properly instrumented the application.
- The receiver received telemetry from the service.
- Processors are not dropping data.
- The exporter can connect to the backend.
- The backend stored the data.

Combine health checks with self-metrics, exporter logs, and a canary telemetry record. The canary should have a non-sensitive marker, be emitted periodically from a test service, and be queried in the backend to confirm the entire path.

## Debug Endpoints: pprof, zPages, and Access Restrictions

Some Collector distributions provide extensions for deep investigation:

- `pprof`: CPU profiles, heap profiles, and goroutine/runtime diagnostics.
- `zPages`: internal diagnostic pages for traces and pipeline state depending on component/version.
- `health_check`: health endpoint status.

These endpoints can expose system structure, trace context, or runtime details. Bind only to loopback or a private management network, use firewall/network policies, and do not expose them directly to the internet. Enable temporarily when needed, document the purpose, and disable after investigation. Do not treat debug endpoints as public APIs.

## Dashboards for SDK, Application, and Collector

An operational dashboard should be organized along the telemetry path:

| Panel | Source | How to Read |
|---|---|---|
| Request rate and error rate | Spring Boot/Micrometer | Identify increased workload or errors |
| JVM heap, GC, threads | JVM/Actuator | Detect OOM pressure, GC pauses, and thread starvation |
| Agent startup/export errors | Application logs | Verify instrumentation and OTLP exporter |
| Receiver accepted/refused | Collector self-metrics | Verify data reaches the Collector |
| Exporter sent/failed | Collector self-metrics | Verify the backend delivery path |
| Queue size/capacity | Collector self-metrics | Detect backlog and risk of queue saturation |
| Collector memory/CPU/restarts | Runtime, Kubernetes | Detect Collector overload or restart loops |
| Backend ingest/rejected/query | Backend metrics/logs | Confirm data is stored and queryable |

Dashboards should filter by `service.name`, `service.instance.id`, Collector instance, signal, and exporter/pipeline if those labels are provided. Avoid putting unbounded trace IDs, request IDs, or tenant IDs into the labels of the self-telemetry dashboard itself.

## Practical Alerting

Alerts should focus on sustained changes or operationally meaningful thresholds:

| Signal | Suggested Alert Condition | Response |
|---|---|---|
| Receiver refused | Refused rate continuously greater than 0 | Check receiver logs, auth, payload, and memory |
| Exporter send failures | Error rate continuously rising over several minutes | Check backend, DNS, TLS, auth, and rate limits |
| Queue utilization | Queue size/capacity exceeds 80% and keeps rising | Check backend throughput, retries, and capacity |
| Collector memory | Near memory limit or OOM/restarts | Check batch, queue, tail sampling, and resource limits |
| Internal metrics scrape | Collector target scrape down | Check process, endpoint, bind address, and network policy |
| Agent export errors | Repeated OTLP errors in application logs | Check endpoint and JVM → Collector connectivity |
| Backend ingest gap | No canary or new data within expected window | Trace hop by hop to find where delivery stops |

Illustrative PromQL examples for Collector metrics:

~~~promql
sum(rate(otelcol_receiver_refused_spans[5m])) > 0

sum(rate(otelcol_exporter_send_failed_spans[5m])) > 0

max(
  otelcol_exporter_queue_size
  /
  clamp_min(otelcol_exporter_queue_capacity, 1)
) > 0.8
~~~

Metric names and labels may vary by Collector version and Prometheus exporter configuration; some configurations add `_total` or unit suffixes. Inspect the actual endpoint before using rules; if metrics are not exposed or queue metrics are not enabled, the rules will have no data. With multiple signals, create separate rules for metric points and log records.

Do not alert merely because a counter has a large value. Counters are cumulative; use `rate()` or `increase()` to evaluate generation rate. Queue size is a gauge; inspect its trend and ratio to capacity.

## Diagnostic Procedure from JVM to Backend

When a trace or metric does not appear, follow the pipeline in order:

1. **Did the application actually execute the operation?** Check request logs, status codes, and application metrics.
2. **Was the Agent/SDK initialized?** Check `-javaagent`, startup logs, version, and configuration.
3. **Did instrumentation create spans?** Send a test request and check server/client spans and sampler.
4. **Did the SDK export?** Check BSP/reader intervals, exporter timeouts, and connection errors.
5. **Did the Collector receiver receive data?** Read `accepted`/`refused` per signal.
6. **Did processors modify or drop data?** Check filter, sampling, transform, routing, and batch pipelines.
7. **Is the exporter queue progressing?** Check queue size/capacity, enqueue failures, and retries.
8. **Did the exporter send successfully?** Check `sent`/`failed` counters and exporter logs.
9. **Did the backend ingest and store data?** Query by Trace ID, metric name, or log marker; check rejected/partial success.

~~~mermaid
flowchart TD
    A["Telemetry missing in backend"] --> B{"Agent / SDK initialized?"}
    B -- "No" --> C["Fix JVM args, agent JAR, or config"]
    B -- "Yes" --> D{"SDK creating and exporting?"}
    D -- "No" --> E["Check instrumentation, sampler, queue, and reader"]
    D -- "Yes" --> F{"Collector receiver accepted?"}
    F -- "No" --> G["Check endpoint, auth, TLS, and refused"]
    F -- "Yes" --> H{"Exporter queue has backlog?"}
    H -- "Yes" --> I["Check retry, backend, queue, and capacity"]
    H -- "No" --> J{"Backend ingested record?"}
    J -- "No" --> K["Check exporter response and backend rejection"]
    J -- "Yes" --> L["Check query, retention, sampling, and tenant scope"]
~~~

Record the timestamp, service instance, signal, trace ID or test marker, and Collector instance. When comparing counters, use the same time window and account for batching, retries, sampling, filtering, and fan-out.

## Example Incident Analysis

A Spring Boot service reports successful requests, but traces do not appear:

| Observation | Interpretation |
|---|---|
| Actuator health `UP` | The application is serving traffic; does not prove the agent is working |
| Java Agent startup log shows version | The agent was loaded |
| Server spans are created in debug/staging | The instrumentation path is active |
| Application log reports OTLP `UNAVAILABLE` | The JVM cannot send to the Collector endpoint |
| Collector receiver `accepted` does not increase | Data is not reaching that receiver |
| Collector exporter queue is normal | No evidence that the backend is the primary cause |

The remediation is to restore the JVM → Collector path: verify DNS/service name, port, TLS trust, network policy, and receiver bind address. After fixing, send a canary request and confirm receiver `accepted` increases, exporter `sent` increases, then query the trace in the backend.

Another case: receiver `accepted` increases, but the backend has no data. In that case, check processor filters/tail sampling/routing, exporter queue, retry logs, backend authentication, and rejected responses. Do not increase the queue before knowing why the backend is failing.

## Securing Internal Signals

Self-telemetry can contain service names, endpoints, pipelines, backend errors, resource attributes, and partial request context. Protect it like operational data:

- Allow only trusted Prometheus or monitoring agents to scrape the internal metrics endpoint.
- Do not expose health, pprof, or zPages to a public network.
- Restrict read access to application and Collector logs.
- Do not log authorization headers, tokens, payloads, or sensitive attributes.
- Use TLS/auth when sending self-telemetry over the network.
- Separate Collector operational permissions from business telemetry access if needed.
- Set appropriate retention and control exporting self-telemetry to external backends outside the organization.

Do not let Collector monitoring depend entirely on the Collector being monitored. For critical systems, use node-level monitoring, Kubernetes monitoring, or an independent scrape path so process and resource visibility remain when the OTLP pipeline fails.

## Implementation Checklist

- Confirm the Java Agent/SDK is loaded and record its version.
- Enable debug mode only during investigation, then disable it.
- Monitor SDK exporter errors, BSP queue behavior, metric reader, and logs processor according to the implementation.
- Combine Actuator health/metrics with JVM and application metrics.
- Distinguish Actuator/Micrometer metrics from OTel SDK self-telemetry.
- Expose Collector internal metrics using the schema matching your Collector version.
- Monitor receiver `accepted`/`refused` per signal.
- Monitor exporter `sent`/`failed`, queue size/capacity, and retries.
- Monitor Collector memory, CPU, restarts, and storage.
- Use health checks for process health; use a canary to verify end-to-end delivery.
- Protect metrics, health, pprof, and zPages endpoints.
- Build dashboards and alerts based on trends, rates, and queue utilization.
- Test diagnostics when JVM → Collector and Collector → backend paths are disrupted.
- Document exact versions, metric names, and labels to avoid broken dashboards after upgrades.

Internal monitoring helps distinguish instrumentation failures, export failures from the JVM, receive/processing failures at the Collector, and ingest failures at the backend. Java Agent logs and SDK behavior show whether data is created and sent; Actuator shows application status; Collector self-metrics reveal `accepted`/`refused`, exporter failures, queues, and runtime state. Combining hop-by-hop signals, health checks with a canary, and secured debug endpoints enables operations teams to locate the exact bottleneck without mistaking a healthy process for successful telemetry delivery.

## References

- OpenTelemetry Collector, Internal telemetry: https://opentelemetry.io/docs/collector/internal-telemetry/
- OpenTelemetry Java, Configure the SDK: https://opentelemetry.io/docs/languages/java/configuration/
- OpenTelemetry Java Agent, Declarative configuration and agent options: https://opentelemetry.io/docs/zero-code/java/agent/declarative-configuration/
