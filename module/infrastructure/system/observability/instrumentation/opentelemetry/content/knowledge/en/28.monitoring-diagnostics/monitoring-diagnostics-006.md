# Isolating Missing Data from Application to Backend

When traces, metrics, or logs do not appear in the backend, the fault can lie at any boundary: the application is not generating telemetry, the SDK is not exporting, the network is not delivering OTLP, the Collector is not receiving or is dropping data, the exporter cannot send, or the backend received data yet queries fail to find it. Effective investigation means tracing a test signal from the application to each observation point, pinpointing where data disappears, and only then changing configuration.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications produce traces, metrics, and logs with unified context, send them over OTLP to the OpenTelemetry Collector, and export them to a backend. This lesson provides an end-to-end isolation runbook covering instrumentation and SDK, endpoint/protocol/TLS, Collector receivers/pipelines/processors/exporters, sampling, queues, backend tenant/retention/querying, and signal-specific verification.

## 1. Define the Exact Symptom Before Investigating

"No data" can refer to several distinct situations:

- No signals at all from the application.
- Only traces are missing, while metrics and logs still arrive.
- Only one service instance or one application version lacks data.
- The Collector receives data, yet the backend displays nothing.
- Data appears delayed, intermittent, or missing only during a certain time window.
- Traces have a root span but lack child spans.
- Metrics have series yet lack new datapoints.
- Logs appear in files/`stdout`, yet are missing from the logs backend.

Before editing configurations, record:

1. Affected signal(s): traces, metrics, logs, or all three.
2. Service name, service version, environment, and relevant instance/pod.
3. Exact time range, including timezone.
4. A reproducible request or event.
5. Which Collector agent/gateway the application sends to.
6. Which backend, tenant/project/datasource, and query are being used.
7. Last known working time and recent changes across app/Collector/backend.

Do not start by restarting the entire system. Restarting can wipe in-memory queues, batch buffers, or tail-sampling state, destroying evidence of where the failure occurred.

## 2. Diagram of Boundaries to Check

```mermaid
flowchart TD
    A[Spring Boot request / event] --> B[Instrumentation creates telemetry]
    B --> C[Java SDK provider, sampler, reader]
    C --> D[OTLP exporter in application]
    D --> E[DNS, network, TLS, authentication]
    E --> F[Collector receiver]
    F --> G[Signal service pipeline]
    G --> H[Processors / sampling / filtering]
    H --> I[Exporter queue and retry]
    I --> J[Backend ingest endpoint]
    J --> K[Tenant, retention, indexing]
    K --> L[Dashboard / query]
```

Each step requires observable evidence. For instance, an application reporting exporter success does not prove the backend indexed the data; a Collector health endpoint returning OK does not prove the receiver is accepting traffic or the exporter is sending successfully.

## 3. Using a Traceable Test Marker

Create a synthetic request or operation that is identifiable without containing sensitive data. For example:

- Call a test endpoint `/diagnostics/otel-check`.
- Emit a log containing `diagnostic.marker=otel-check-2026-12-05-a`.
- Record a test metric counter with a stable attribute `diagnostic.source=smoke-test`.
- Create a span with operation name `diagnostics.otel-check`.

The marker must be unique enough to search for, without using trace IDs or request IDs as metric labels. You can use trace IDs in trace queries and log correlation; metrics only need a low-cardinality dimension.

Execute the request after recording the UTC timestamp and service identity. Then check each boundary across the same time range. When testing in production, markers must comply with data policies and avoid adding significant cardinality.

## 4. Check Whether the Application Actually Creates Telemetry

Before inspecting the network or Collector, confirm instrumentation generates data.

### 4.1. Were the Java Agent and SDK Loaded?

For the OpenTelemetry Java agent, check:

- Whether the JVM startup command includes `-javaagent:/path/to/opentelemetry-javaagent.jar`.
- Whether the JAR file exists and is readable by the process.
- Whether startup logs show agent initialization messages or class loading errors.
- Whether the agent version is compatible with the Java runtime and framework version.
- Whether the relevant instrumentation is enabled and not excluded.

If using the SDK or Spring Boot starter, confirm the dependency/configuration loaded and the right `OpenTelemetry`/`MeterProvider`/`TracerProvider` instance is injected into code. Creating a separate provider without attaching an exporter/reader can cause custom instrumentation to write into a non-exporting provider.

### 4.2. Checking SDK Configuration

Environment variables commonly checked:

| Variable | Purpose | Common Issues |
|---|---|---|
| `OTEL_SDK_DISABLED` | Disables the SDK if `true` | SDK unintentionally disabled |
| `OTEL_SERVICE_NAME` | Service identity | Empty service name or differs from backend query |
| `OTEL_RESOURCE_ATTRIBUTES` | Additional Resource metadata | Syntax error or unexpected values |
| `OTEL_TRACES_EXPORTER` | Selects trace exporter | Set to `none` or unsupported exporter |
| `OTEL_METRICS_EXPORTER` | Selects metrics exporter | Missing metrics reader/exporter |
| `OTEL_LOGS_EXPORTER` | Selects logs exporter if supported by SDK/agent | Logging bridge/appender not configured |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | General OTLP endpoint | Wrong host, port, or protocol |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | Dedicated traces endpoint | Overrides general endpoint with wrong URL |
| `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` | Dedicated metrics endpoint | Metrics sent to wrong receiver/backend |
| `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` | Dedicated logs endpoint | Logs sent to wrong endpoint |
| `OTEL_EXPORTER_OTLP_PROTOCOL` | OTLP transport/protocol | Client and receiver use mismatched protocols |

Property names, defaults, and signal support depend on Java agent/SDK version. Verify the effective configuration of the running process, not just `.env` files or manifests you assume the process uses.

### 4.3. Confirming Spans Are Created and Ended

An unended span may not be exported by the batch processor. For custom instrumentation, verify:

- `startSpan()` is actually invoked.
- Scope/current context is set properly.
- `span.end()` is always called, even when exceptions occur.
- Context is propagated across executors, `CompletableFuture`, Reactor, or thread boundaries.
- No instrumentation suppression or exclusion skips the operation.

Example:

```java
Span span = tracer.spanBuilder("diagnostics.otel-check").startSpan();
try (Scope scope = span.makeCurrent()) {
    performDiagnosticOperation();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

This is a minimal example; ensure exceptions are handled appropriately for application semantics. If a span is created without ending, the exporter may not receive the expected data.

## 5. Check Sampling Before Searching for Traces

Sampling can drop traces directly in the SDK or at the Collector.

### 5.1. Head Sampling in the Java SDK

If the SDK uses a sampler like `always_off` or a very low sampling ratio, traces may not be exported. With a `parentbased` sampler, decisions from parent context can affect child spans.

Check:

- Actual sampler configured in the process.
- Sampling ratio and parent-based behavior.
- Whether parent context has the sampled flag set.
- Whether custom samplers or instrumentation policies drop the trace.

To verify the export path in staging, you can temporarily use a sampler that keeps all traces for a small workload. Do not enable 100% sampling across all production traffic without assessing throughput, storage, and cost.

### 5.2. Tail Sampling at the Collector

If the SDK sends spans to the Collector and the Collector uses `tail_sampling`, a trace may be dropped after the Collector receives its spans. Check policy, `decision_wait`, trace-aware routing, and tail-sampling processor metrics.

If spans of the same trace go to multiple Collector gateway instances, the tail sampler may not see the complete trace to decide accurately. Route by trace ID to the same sampling instance.

Do not confuse "receiver accepted spans" with "trace exported to backend." Tail sampling or a filter processor can drop data between those two steps.

## 6. Check Metrics Readers and Logs Bridges Separately

### 6.1. Metrics

Metrics are not necessarily exported the same way as traces. With SDK push, you need a `MeterProvider`, `MetricReader`, and exporter. With Prometheus pull, you need a scrape endpoint reachable by the scraper/Collector.

Check:

- Whether the metrics reader is registered.
- Whether collection/export interval is appropriate.
- Whether observable callbacks are invoked and complete.
- Whether callbacks error, block, or read stale snapshots.
- Whether views/aggregations drop instruments or rename metrics.
- Whether cardinality limits or attribute filters drop datapoints.
- Whether the scraper targets the right endpoint/port/path.

If request counts rise in the app while backend metrics stay flat, confirm the instrument belongs to an exporting `MeterProvider`, the reader collects, and the exporter sends the metrics signal.

### 6.2. Logs

Logs may flow via an OTLP logging appender/bridge, `stdout` collector, or `filelog` receiver. Identify the single expected ingest path before debugging:

- Is the Logback/Log4j appender configured and initialized?
- Does the application write to `stdout` or a file, and is that file mounted into the Collector?
- Does the `filelog` include pattern match the actual file?
- Does the Collector process have read and directory traverse permissions?
- Does the parser produce `LogRecord`s or drop records due to formatting errors?
- Does the logs pipeline have receivers, processors, and exporters for the right signal?

If the same log event is sent via an OTLP appender and also read from a file by `filelog`, the backend may receive duplicates. Choose a primary ingest path or clearly separate sources.

## 7. Check OTLP Endpoint, Protocol, and Port

OTLP typically uses gRPC or HTTP/protobuf. Client and Collector receiver must agree on protocol.

| Transport | Common Port | Endpoint Shape |
|---|---:|---|
| OTLP/gRPC | 4317 | gRPC receiver host/port |
| OTLP/HTTP | 4318 | HTTP host/port; signal paths like `/v1/traces`, `/v1/metrics`, `/v1/logs` |

Port numbers are common conventions, not proof the receiver binds on that port. Verify the actual Collector configuration and port mapping/container Service.

### 7.1. General Endpoint vs. Per-Signal Endpoints

`OTEL_EXPORTER_OTLP_ENDPOINT` is the general endpoint. With OTLP/HTTP, the SDK usually constructs signal paths from the base endpoint per exporter rules. Signal-specific endpoints like `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` may be treated as full URLs for that signal depending on SDK specification/version.

With gRPC, endpoints are typically host/port and do not use HTTP signal paths. Do not append `/v1/traces` to a gRPC endpoint.

Examples to verify:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Or OTLP/HTTP:

```text
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
```

Examples are illustrative only. TLS, authentication headers, and per-signal endpoints may require additional settings. Inspect exporter logs to see the actual URL and transport used.

### 7.2. DNS and Network Reachability

Test from the application's own network namespace/container:

- Does the Collector hostname resolve properly?
- Can the Pod/service connect to the target port?
- Are NetworkPolicies, firewalls, service meshes, or proxies blocking traffic?
- Is the Collector bound to `0.0.0.0` or an appropriate interface rather than `127.0.0.1` only?
- Does the Kubernetes Service `targetPort` match `containerPort`?
- Does the Collector pod have Ready endpoints?

A `curl` from a laptop or another node does not prove the app container can reach the endpoint. Test from the target workload network or an authorized ephemeral diagnostic container.

## 8. Check TLS, Authentication, and Proxies

TLS/auth errors often prevent clients from sending data or cause exporters to retry continuously.

Check:

- Does the client trust the Collector/backend signing CA certificate?
- Is the certificate valid and does its SAN match the hostname?
- Is a client certificate required and properly configured?
- Are authentication headers/tokens sent to the right endpoint?
- Is the token/credential expired or lacking ingest permissions?
- Does any proxy support gRPC/HTTP2 when using OTLP/gRPC?
- Does TLS termination at load balancers forward the right protocol?

Never disable TLS verification as a "quick test" in production. To isolate errors, use staging with test certificates and keep certificate verification intact before deploying.

## 9. Confirm Collector Process and Component Availability

A running Collector process does not guarantee every configured component is active. First verify:

- The right binary/distribution is running (e.g., core, contrib, or custom build).
- Version/image digest matches expectations.
- The actual config file/ConfigMap is mounted and loaded by the process.
- Receiver, exporter, processor, and extension exist in the distribution.
- The Collector reports no component type, factory, or config field errors on startup.
- Pods are not in restart loops, OOMKilled, or repeatedly restarted by probes.

A component appearing in top-level YAML is not necessarily active. Receivers, processors, and exporters must be referenced in a pipeline; extensions must be enabled in `service.extensions`.

## 10. Check Whether the Receiver Is Accepting Data

For the OTLP receiver, verify:

- Receiver type and component ID are declared.
- `grpc`/`http` protocol is enabled as expected.
- Bound endpoint/port matches the application.
- Requests reach the expected Collector instance.
- Internal telemetry shows corresponding `accepted`/`refused` counts.
- Collector logs show no decode, auth, or transport errors.

For the Prometheus receiver:

- Target discovery finds targets.
- Target status shows scrape success.
- `metrics_path`, port, TLS/auth, and scrape timeout are accurate.
- The Collector has network access to targets.

For the `filelog` receiver:

- Include globs match files.
- Files exist in the Collector filesystem.
- The Collector user has read permissions.
- `start_at`, checkpoints, and file rotation are not skipping data.
- Operators parse timestamps/bodies/severity properly without dropping records.

## 11. Check the Pipeline for the Right Signal

The OpenTelemetry Collector has separate pipelines for traces, metrics, and logs. Declaring a receiver does not automatically route data into pipelines.

Example:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics-backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs-backend]
```

Confirm component IDs match top-level declarations exactly. For example, a pipeline must reference `otlp/traces-backend` if the exporter is declared with that ID; `otlp` and `otlp/backend` are two distinct component IDs.

A single receiver can be referenced in multiple pipelines if the component supports it and the design calls for it. However, understand fan-out semantics and the risk of sending duplicates.

## 12. Find Data Dropped by Processors

If receiver `accepted` increases while exporter `sent` does not rise correspondingly, check processors in exact pipeline order:

- `filter`: do conditions drop spans, log records, or datapoints?
- `tail_sampling`: does policy drop the trace?
- `memory_limiter`: is it refusing data due to RAM pressure?
- `transform`/OTTL: are there errors or key changes causing later filters not to match?
- `attributes`/`resource`: did a processor accidentally delete metadata used for querying?
- `batch`: is data waiting to flush, or is a reader/exporter slow?
- Routing processor/connector: is data routed to another pipeline or exporter?

Read config in pipeline execution order, not just by processor names. A filter running before an enrichment step may evaluate missing attributes; a transform changing `service.name` can make old backend queries stop matching.

### 12.1. Using the debug exporter to Inspect Post-Pipeline Data

In development or staging, you can add the `debug` exporter to observe payloads processed by the Collector:

```yaml
exporters:
  debug/inspect:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend, debug/inspect]
```

The debug exporter must be wired into the right signal pipeline. Adding a second exporter causes the Collector to fan out data to both exporters; use it in staging or during a controlled test window. Payloads can contain PII, credentials, or sensitive content, so do not enable detailed debug on production traffic without redaction and log access controls.

If the debug exporter sees data while the backend does not, the fault lies downstream of debug in the exporter/backend path. If the debug exporter does not see data, inspect the receiver, pipeline, and processors upstream of it.

## 13. Check Exporter Queue, Retry, and Backend Connectivity

If data passes through processors, inspect the exporter:

- Are backend endpoint, port, protocol, and tenant correct?
- Do TLS, authentication, and tenant headers succeed?
- Are exporter send failures, retries, and latency rising?
- Is the sending queue growing steadily or reaching capacity?
- Is persistent queue storage mounted and writable?
- Has the retry window expired?
- Is the backend rate-limiting or rejecting payloads?

In-memory queues can be lost on Collector restart. Persistent queues preserve only durably written batches and require supporting components/storage. Do not restart a Collector holding a backlog before understanding its queue state and data-loss risk.

If the exporter retries while the root error is a wrong endpoint, TLS, or auth issue, retries will not fix it. Fix the root cause and watch the queue drain once the backend recovers.

## 14. Backend Received Data Yet Queries Return Nothing

If the Collector exporter reports successful sends, inspect the backend before assuming data was lost:

1. Are you querying the right tenant, project, organization, or account?
2. Did you select the right datasource and signal?
3. Does the time range match timezone and retention window?
4. Does the backend have an ingest/index delay?
5. Were `service.name`, environment, version, or namespace modified?
6. Does the query filter on a non-existent or misnamed attribute?
7. Did the backend reject/drop data due to quota, cardinality, or schema?
8. Was the trace dropped by backend sampling or retention policies?
9. Did metric names, units, or temporality change after conversion?
10. Did log parsers move message or severity into different fields?

Search broadly over a short time range and marker first, then add filters for `service.name`, `deployment.environment.name`, or Resource attributes. Overly strict queries can make existing data look absent.

## 15. Diagnostics Specific to Traces

When traces do not appear:

1. Confirm Java agent/SDK creates spans for requests.
2. Confirm spans are ended and context propagation works.
3. Check the SDK sampler and parent sampled flag.
4. Check `OTEL_TRACES_EXPORTER` and traces endpoint.
5. Check the OTLP receiver traces pipeline.
6. Check filter and tail-sampling policies.
7. Check trace exporter queue/retry/send failures.
8. Check backend tenant, trace retention, and query time range.

If only child spans are missing, check async context propagation, instrumentation exclusions, client libraries, and trace-aware routing when using tail sampling. If traces exist without Resource attributes, check SDK Resource config and Collector enrichment processors.

## 16. Diagnostics Specific to Metrics

When metrics do not appear:

1. Confirm the instrument is invoked or the observable callback executes.
2. Confirm the instrument belongs to an exporting `MeterProvider`.
3. Check `MetricReader`, export interval, and metrics exporter.
4. If using Prometheus pull, check endpoint and scrape target health.
5. Check views, aggregation, cardinality limits, and attribute filters.
6. Check OTLP receiver/metrics pipeline and exporter.
7. Check backend query, metric name, temporality, and time range.

A flat counter can simply mean the instrument was never called, not necessarily an exporter error. A static observable gauge can mean the callback reads a stale snapshot. A metric can be exported yet queried under a different name after semantic convention or Prometheus naming conversion.

## 17. Diagnostics Specific to Logs

When logs do not appear:

1. Identify whether logs flow via OTLP appender, `stdout`, or `filelog`.
2. Confirm the log statement actually executes and logger level permits it.
3. For OTLP appender, check appender initialization, endpoint, and logs exporter.
4. For `stdout`/`filelog`, check runtime log driver, file mounts, include paths, and permissions.
5. Check parser operators, multiline handling, timestamps, and severity mapping.
6. Check logs pipeline receiver/processor/exporter.
7. Check backend queries across body, severity, Resource, and timestamp.

If a log appears in container `stdout` but not in the backend, that only proves the application wrote to `stdout`. Verify the log collector/runtime path from `stdout` to the Collector or backend.

## 18. Using Collector Internal Telemetry

The Collector can expose internal metrics and logs for self-monitoring. Exact metric names change by version; discover the running binary's actual output rather than assuming fixed dashboard metric names.

Signal groups to monitor:

| Group | Questions to Answer |
|---|---|
| Receiver `accepted`/`refused` | Is the Collector receiving requests and how much data is rejected? |
| Processor `dropped`/`refused`/errors | Is any processor dropping or failing to process data? |
| Exporter `sent`/`failed` | Is backend export succeeding? |
| Exporter `queue_size`/`capacity` | Is there backlog or queue saturation? |
| Exporter retries/latency | Is the backend slow, rate-limiting, or hitting network errors? |
| Memory/CPU | Is the Collector overloaded, throttled, or OOMing? |
| Filelog/Kubernetes errors | Is the receiver reading files or querying APIs successfully? |
| Pipeline throughput | Is there an abnormal gap between incoming and outgoing items? |

Health checks report process/extension state as configured; they do not replace checking receivers, exporters, and backend ingestion.

## 19. Matrix to Identify the Data-Loss Boundary

| Last Observed Evidence | Next Point to Check | Possible Interpretation |
|---|---|---|
| No span/metric/log in app instrumentation | Agent, SDK, logger, or instrument | Data not yet created or recorded |
| App has telemetry yet exporter logs errors | Endpoint, protocol, TLS, auth, network | Data never reached Collector |
| Collector receiver shows no accepted data | Receiver bind, port, protocol, service routing | Requests not hitting right Collector/pipeline |
| Receiver accepted rises yet processor drop/refuse rises | Filter, sampler, transform, memory limiter | Data dropped or refused inside pipeline |
| Processors ran yet exporter queue grows | Backend latency, exporter config, queue | Backend unable to keep up or rejecting |
| Exporter `sent` rises yet backend query is empty | Tenant, datasource, time range, indexing, retention | Backend ingest/query/visibility issue |
| Backend has data yet dashboard is blank | Query, labels, panel transformation, permissions | Visualization or query issue |

This matrix guides investigation rather than serving as absolute proof. Use the same marker and timestamp at each boundary to confirm.

## 20. Common Configuration Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No signals at all | SDK disabled, exporter `none`, wrong endpoint | Inspect process environment and SDK initialization |
| Only one signal missing | Missing signal-specific exporter/reader/pipeline | Inspect separate traces/metrics/logs config |
| App connects yet Collector receives nothing | Wrong protocol/port or receiver not active in pipeline | Check OTLP protocol and service pipelines |
| HTTP OTLP returns 404 | Wrong signal path or sent to non-OTLP/HTTP receiver | Check `/v1/traces`, `/v1/metrics`, `/v1/logs`, and port |
| gRPC connection refused | Wrong port, bound to localhost, or Service `targetPort` | Check listener and network mapping |
| TLS handshake failure | CA/SAN/certificate/proxy mismatch | Fix trust chain and hostname verification |
| Receiver accepts yet backend is empty | Processor drop, exporter fail, or full queue | Inspect processor/exporter internal metrics |
| Trace missing spans | Head/tail sampling, async context, or routing | Check sampler and trace affinity |
| Metric never changes | Instrument not called, stale callback, or missing reader | Check recording and collection |
| Log in file yet missing from backend | Filelog path/permissions/parser/pipeline | Check mounts, include globs, and logs pipeline |
| Query finds nothing | Wrong service name/resource/time/tenant | Search by marker and wider time window |
| Data arrives late | Batch timeout, retries, or backend indexing | Check queues, export latency, and index delay |

## 21. Runbook for "No Telemetry" Incidents

Proceed in order:

1. Lock down the signal, service, instance, time range, and test marker.
2. Confirm the app creates the corresponding span/measurement/log.
3. Inspect SDK provider, reader, sampler, and exporter config.
4. Verify endpoint/protocol/port, DNS, network, TLS, and auth from inside the actual app container.
5. Check the actual Collector process/version/config.
6. Check receiver `accepted`/`refused` and the right signal pipeline.
7. Read processor order, filter/sampling, and dropped/refused metrics.
8. Check exporter queue, retries, send failures, and backend reachability.
9. Search for the marker in the backend with the right tenant, datasource, timezone, and retention.
10. If needed, add the debug exporter in staging to inspect post-processor payloads.
11. Fix the exact boundary, resend the marker, and confirm data flows through to the backend.
12. Document root cause, blast radius, lost data window, and preventive actions.

Avoid changing multiple layers simultaneously. Change only one configuration or boundary at a time, then resend the marker to know which change solved the issue.

## 22. After Recovery

Once data starts appearing again, do not close the investigation immediately. Verify:

- Queue backlogs have drained and are not growing again.
- Exporter retries/send failures returned to normal levels.
- Receiver refusals and processor drops are no longer rising abnormally.
- Metrics have no unexpected gaps or duplicates.
- Traces have complete spans and follow sampling policy.
- Logs were not lost to file rotation or duplicated across multiple ingest paths.
- Backend indexing/retention/querying operate normally.
- Alerts and dashboards can detect the same class of incident next time.

If data was lost, identify the affected time window, signals, and sources. Never declare full recovery just because one new marker appeared.

## 23. Key Takeaways

- Isolate boundary by boundary from instrumentation to backend query.
- Use one synthetic marker, consistent timestamp, and service identity for end-to-end verification.
- Disabled SDKs, wrong providers, samplers, readers, or missing exporters can prevent apps from creating/exporting telemetry.
- OTLP protocol, endpoint, signal path, port, DNS, TLS, and authentication must align.
- Collector health does not prove receiver ingestion or exporter delivery.
- Receivers must be wired into the right signal pipeline; top-level component declaration alone does not activate pipelines.
- Processor filters, tail sampling, memory limiters, and transforms can drop data after the receiver.
- Exporter queues/retries and backend ingestion must be inspected separately.
- The backend may already hold data while queries use the wrong tenant, datasource, time range, or Resource attributes.
- Traces, metrics, and logs have separate readers, exporters, and pipelines; investigate missing signals along their own path.
- The debug exporter helps in staging but can print sensitive payloads.
- After recovery, check backlogs, gaps, duplicates, and real traffic before closing the incident.
