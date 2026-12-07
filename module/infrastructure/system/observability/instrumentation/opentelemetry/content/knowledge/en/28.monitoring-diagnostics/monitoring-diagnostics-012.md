# Health Checks Succeed Yet Telemetry Data Still Goes Unprocessed

A health endpoint returning HTTP 200 only proves that the probed component responds according to configured health criteria. It does not prove that traces, metrics, or logs traveled all the way from the Java/Spring Boot application through the OpenTelemetry Collector to the backend. The application can be healthy while the Java Agent creates no spans; the Collector can be healthy while a receiver is left out of a pipeline; processors can filter out data; exporters can retry or hit full queues; and the backend can ingest data while queries look at the wrong tenant or time window.

When facing this situation, trace hop by hop and find the **last point with observable evidence that data passed through**. Never conclude the pipeline works from health checks alone, and never enlarge queues or restart the Collector before knowing where data stopped.

## What Is a Health Check Actually Checking?

An OpenTelemetry deployment typically exposes several distinct health endpoints:

| Endpoint / Signal | What It Confirms | What It Does Not Automatically Confirm |
| --- | --- | --- |
| Spring Boot Actuator `/actuator/health` | Application and configured health indicators are responding. | Java Agent instrumented properly, SDK exported, or Collector received telemetry. |
| Collector `health_check` extension | Collector health endpoint responds per extension configuration. | All receivers, processors, exporters, and backends are processing data successfully. |
| Kubernetes liveness probe | Container/process should stay alive per probe criteria. | Telemetry is sent and stored in the backend. |
| Kubernetes readiness probe | Pod is considered ready to receive traffic per probe criteria. | Every telemetry pipeline or backend dependency is healthy. |
| OTLP success response | Receiver/pipeline handled the call per protocol and implementation semantics. | Data is durably stored, indexed, and queryable in the backend. |
| Backend health endpoint | Backend responds to its own health check. | Data from a specific service was ingested into the expected tenant/index. |

Health checks are designed to be lightweight and fast for orchestration. If a probe waited for full backend telemetry confirmation before returning healthy, a backend outage could cause Kubernetes to restart Collectors endlessly, worsening data loss. Therefore, process health, readiness, and end-to-end telemetry delivery should be observed through separate signals.

## Diagram for Tracing the Telemetry Path

```mermaid
flowchart LR
    A[Spring Boot request] --> B[Java Agent / SDK]
    B --> C[SDK processor and exporter]
    C --> D[Network / OTLP]
    D --> E[Collector receiver]
    E --> F[Collector processors]
    F --> G[Exporter queue and retry]
    G --> H[Backend ingest]
    H --> I[Query / dashboard]
    J[Health endpoint] -. process check only .-> E
```

At each step, look for matching evidence: spans created, SDK exporter sends requests, receiver `accepted` increases, processors do not drop unintentionally, exporter `sent` increases, backend ingest increases, and finally data is queryable. Health endpoints do not replace any of these checks.

## Step 1: Confirm the Application Actually Creates Telemetry

Before checking the Collector, confirm the operation ran in the application and instrumentation generated data.

For traces:

- Check whether the Java Agent was loaded into the target JVM via `-javaagent`.
- Check agent startup logs to confirm version and initialized exporters.
- Confirm requests pass through instrumented frameworks/clients or manual instrumentation.
- Check whether a sampler drops the trace.
- Confirm spans ended; unended spans are not exported as completed spans.

For metrics:

- Confirm instruments are actually updated.
- Check `MeterProvider`, `MetricReader`, and export interval.
- Check aggregation, temporality, and cardinality limits.
- If using Micrometer, identify whether metrics travel via an OTel bridge or a separate Prometheus scrape.

For logs:

- Confirm Logback/Log4j appenders or an OpenTelemetry Logs bridge are configured.
- Check severity, filters, and logger levels.
- Confirm whether log records are sent via OTLP or only written to `stdout`/files.

Example Java Agent configuration sending OTLP/gRPC to the Collector:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

If using OTLP/HTTP protobuf, protocol and endpoint must match the HTTP receiver; do not use gRPC port 4317 for HTTP. When setting a general endpoint, the Java Agent builds signal paths per exporter config. When setting per-signal endpoints, verify paths such as `/v1/traces`, `/v1/metrics`, or `/v1/logs` per the active exporter.

Never assume Actuator `UP` means the Java Agent is working. An application can continue serving requests normally when the agent failed to load or the exporter cannot connect.

## Step 2: Verify the SDK Exporter and Network Path

If the SDK creates telemetry yet the Collector receives nothing, inspect the hop from JVM to OTLP receiver:

1. Are endpoint and port right?
2. Does protocol match between client and receiver?
3. Does DNS/service discovery resolve to the intended Collector?
4. Do NetworkPolicies, firewalls, or service meshes block connections?
5. Do TLS certificates, CA, hostname/SAN, and mTLS align?
6. Are authentication headers/tokens valid?
7. Do timeouts and retries cause requests to fail or drag out?

Common errors include gRPC clients hitting HTTP ports, HTTP exporters hitting gRPC-only receivers, endpoints pointing to the wrong namespace, expired certificates, invalid tokens, or NetworkPolicies allowing only certain pods.

For OTLP/HTTP, also check per-signal paths. For OTLP/gRPC, verify the receiver enables gRPC and the client uses the matching endpoint. Inspect JVM-side exporter logs to separate DNS/TLS/authentication issues from Collector request-processing errors.

## Step 3: Confirm the Receiver Is Enabled in the Pipeline

Declaring a receiver under `receivers` is not enough to activate it. The receiver must be referenced in `service.pipelines` for the corresponding signal. Basic config example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

This example uses the `debug` exporter to verify data in a test environment. In production, replace with a backend exporter and secure endpoints with TLS, authentication, and network policies. If the application sends logs yet the `logs` pipeline omits the OTLP receiver, logs will not flow through `traces` or `metrics` pipelines automatically.

Verify exact signals and component IDs. The `traces` pipeline needs a trace-supporting receiver; `metrics` needs a metric-supporting receiver; `logs` needs a log-supporting receiver. A receiver can support multiple signals, yet each signal still must be wired into its own pipeline.

## Step 4: Read Receiver Accepted and Refused

Collector internal telemetry tells you whether data reached the receiver. Common metrics include:

| Metric | Meaning |
| --- | --- |
| `otelcol_receiver_accepted_spans` | Number of spans accepted by the receiver. |
| `otelcol_receiver_refused_spans` | Number of spans refused by the receiver. |
| `otelcol_receiver_accepted_metric_points` | Number of metric data points accepted. |
| `otelcol_receiver_refused_metric_points` | Number of metric data points refused. |
| `otelcol_receiver_accepted_log_records` | Number of log records accepted. |
| `otelcol_receiver_refused_log_records` | Number of log records refused. |

Metric names, suffixes, and labels may change across Collector versions/distributions. Inspect the actual internal telemetry of your running binary before building dashboards or alerts.

Basic interpretation:

- **`accepted` not increasing:** data is not reaching the observed receiver/pipeline, wrong endpoint, wrong signal, or scraping the wrong Collector instance.
- **`refused` increasing:** receiver rejected data; check authentication, protocol, payloads, rate limits, memory pressure, and receiver logs.
- **`accepted` increasing:** data passed the receiver stage per implementation semantics; move on to inspect processors and exporters.

Never compare raw cumulative counter totals across scrapes if the Collector restarted. Use `rate()` or `increase()` over time windows and filter by exact receiver, signal, and service/instance labels.

## Step 5: Check Whether Processors Are Dropping Data

A Collector can stay healthy with rising receiver `accepted` while nothing reaches exporters because processors filter or drop data intentionally or accidentally.

Common causes:

- `filter` drops spans/log records due to conditions mismatched against real data.
- `tail_sampling` does not retain traces per policy or spans arrive after `decision_wait`.
- `memory_limiter` refuses data when the Collector exceeds soft limits.
- `transform` alters attributes or bodies so backend queries no longer match.
- Routing processors/connectors divert data to another pipeline or exporter.
- Batch or stateful processors are waiting to flush or make decisions.
- A processor is declared yet omitted from the pipeline, or ordered differently than expected.

Read pipeline configuration in execution order:

```text
receiver -> memory_limiter -> filter/transform/sampling -> batch -> exporter
```

Processors execute in declared order. `memory_limiter` normally belongs early; filters and sampling require condition checks; `batch` typically sits near exporters. With connectors, confirm the connector acts as exporter in the source pipeline and receiver in the target pipeline.

When suspecting a filter, test temporarily in staging with a minimal pipeline containing only receiver and `debug` exporter. If data shows up in `debug`, re-enable processors one by one to isolate which component drops or alters it. Never disable security/redaction filters in production just to test.

## Step 6: Check Exporters, Queues, and Retries

If receiver `accepted` increases while the backend shows no data, inspect the exporter:

- Is the exporter wired into the right signal pipeline?
- Are backend endpoint, port, protocol, and tenant accurate?
- Are TLS and authentication succeeding?
- Is the exporter retrying transient errors or being rate-limited?
- Is the sending queue growing steadily or nearing capacity?
- Are there queue enqueue failures or exporter send failures?
- Is persistent storage full, lacking permissions, or mis-mounted?

Common internal metrics include `otelcol_exporter_sent_spans`, `otelcol_exporter_send_failed_spans`, `otelcol_exporter_queue_size`, and `otelcol_exporter_queue_capacity`; corresponding metrics for metrics/logs may carry different names. Verify names and availability per version.

If queues grow, the backend may be slow or unavailable. If send failures rise, read exporter logs to distinguish 401/403, 429/503, DNS, TLS, timeouts, and payload errors. A larger queue does not fix invalid credentials or wrong endpoints; it merely delays when the queue fills.

## Step 7: Verify Backend Ingest and Query

Even when exporters report success, verify data is queryable in the backend. Check:

- Tenant, project, namespace, or datasource being queried.
- Query time range and timezone.
- Actual `service.name`, environment, and resource attributes.
- Retention, indexing delay, ingest quotas, and rejected records.
- Post-ingest sampling or transforms inside the backend.
- Permissions of the user viewing the dashboard.

Use a unique, non-sensitive canary marker, such as `deployment.environment.name=staging` or a convention-based test span name. Send the canary request, then search by service, timestamp, and marker in the backend. If the backend shows ingest counters while queries return nothing, investigate indexing/tenant/retention/queries before altering Collector configuration.

## Example Separating Health Checks from Telemetry Pipelines

A Collector can run a health endpoint independently of OTLP pipelines:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch: {}

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

The health endpoint on port 13133 and OTLP receiver on port 4317 serve separate purposes. `insecure: true` is for test networks only; production requires proper TLS and authentication. If the health endpoint returns 200 while the backend exporter fails, the process remains healthy even though telemetry is not reaching its destination.

Never expose health/debug endpoints to public networks. In Kubernetes, choose bind addresses and probe paths fitting your cluster topology; health endpoints should not become broad administrative interfaces.

## Kubernetes Liveness and Readiness

Liveness and readiness serve distinct roles:

- Liveness decides whether a process needs restarting. Checking backend health inside liveness can trigger unnecessary restart loops during backend outages.
- Readiness decides whether a Pod should receive traffic per chosen criteria. It can verify receivers initialized, without assuming readiness proves backend ingestion succeeds.
- Startup probes protect slow-starting apps/Collectors so liveness does not intervene prematurely.

Probe fragment example:

```yaml
livenessProbe:
  httpGet:
    path: /
    port: 13133
  initialDelaySeconds: 10
  periodSeconds: 10
readinessProbe:
  httpGet:
    path: /
    port: 13133
  initialDelaySeconds: 5
  periodSeconds: 5
```

This is a basic example; exact endpoints and response behavior depend on the health extension/version. If readiness must reflect pipeline state, configure explicit supported mechanisms for your version and test outage scenarios. Never add logic that restarts Collectors endlessly simply because the backend is temporarily unavailable.

## Using the debug exporter to Isolate

In staging, you can temporarily add the `debug` exporter to verify post-processor data:

```yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug, otlp/backend]
```

If `debug` prints spans while the backend has none, the problem lies in the exporter/backend or further downstream. If receiver `accepted` increases while `debug` sees nothing, check processors, pipeline references, and batch flushing. `verbosity: detailed` can print sensitive attributes; use synthetic data in staging only and turn it off once checked.

Never leave detailed debug logging enabled long term in production. Printing all telemetry increases CPU/I/O, inflates log volume, and risks leaking PII, SQL, URLs, or tokens accidentally captured in attributes.

## Using a Canary for End-to-End Verification

A telemetry canary is a periodic synthetic test record queried in the backend. It confirms end-to-end delivery independently of process health:

1. A job or test endpoint emits a span/log/metric with a non-sensitive marker.
2. The SDK exports to the Collector under production-like settings.
3. Collector receiver `accepted` increments.
4. Pipeline processes and exporter sends the record.
5. Backend ingests and makes the marker queryable within target latency.
6. Monitoring alerts if the canary fails to appear within a defined window.

Canaries must avoid high volume or unbounded cardinality. Use fixed service/marker attributes and unique traces per run as needed. When the canary fails, combine health checks, receiver/exporter metrics, and logs to pinpoint the failing hop.

## Quick Diagnostic Table

| Symptom | Next Evidence to Inspect | Common Cause |
| --- | --- | --- |
| Actuator `UP`, no spans | Java Agent startup log, sampler, test server span | Agent not loaded, missing instrumentation, or sampler dropping traces. |
| Agent export errors, receiver `accepted` flat | OTLP endpoint, DNS, port, TLS, auth | Wrong endpoint/protocol or blocked network path. |
| Receiver `accepted` rising, exporter `sent` flat | Processor drops, batch, routing, exporter queue | Filter/sampling, memory limiter, or miswired pipeline. |
| Exporter queue growing, send failures rising | Backend response, retry logs, queue capacity | Backend unavailable, rate limits, or invalid credentials. |
| Exporter `sent` rising, query shows nothing | Tenant, time range, resource attributes, retention | Wrong query, indexing delay, or post-ingest backend rejection. |
| Health 200 yet one signal missing | Per-signal `accepted`/`refused` and dedicated pipeline | Health check does not test every signal pipeline. |
| Only one Collector replica has data | Load balancer, service routing, per-pod metrics | Traffic hits other replicas or scraping wrong instance. |

## Incident Troubleshooting Workflow

When health checks are green yet telemetry goes unprocessed, proceed in order:

1. Record the missing signal, service, timestamp, Collector instance, and backend/tenant.
2. Trigger a reproducible request or canary; confirm the application emits telemetry.
3. Inspect Java Agent/SDK exporter logs and queue/drop behavior.
4. Verify endpoint, protocol, DNS, TLS, authentication, and network policies.
5. Check receiver `accepted`/`refused` for the exact signal and exact replica.
6. Read pipeline config in order: receiver → processors → exporter/connector.
7. Check processor filtering/sampling, memory limiter, routing, and batching.
8. Check exporter queue, retries, send failures, and backend responses.
9. Query the backend by service, timestamp, and canary marker; check tenant/index/retention.
10. After fixing, confirm the end-to-end canary and monitor counter recovery.

During investigation, change only one variable at a time and record before/after evidence. Avoid repeatedly restarting or inflating queues, which wipes transient state, erases root-cause clues, or merely masks symptoms.

## Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Treating health 200 as healthy pipeline | Misses exporter, processor, or backend failures. | Monitor `accepted`/`refused`, `sent`/`failed`, and a canary. |
| Using backend dependency in liveness | Backend outage causes Collector restart loops. | Keep liveness process-scoped; monitor backend separately. |
| Checking traces only | Metrics/logs may lack their own pipelines. | Inspect every signal and every pipeline. |
| Watching `accepted` counter alone | Unknown whether processors/exporters forward data. | Inspect processors, exporters, and backend ingestion. |
| Increasing queues before finding cause | Increases RAM/disk usage and delays overflow. | Read send failures, backend responses, and throughput. |
| Leaving detailed `debug` exporter in production | Increases I/O and risks leaking sensitive data. | Use staging, synthetic payloads, and turn off after investigation. |
| Querying wrong tenant/time range | Falsely concluding backend lacks data. | Verify resource, tenant, timestamp, and retention. |

## End-to-End Verification Checklist

- Spring Boot request executed and generated telemetry.
- Java Agent/SDK loaded with right sampler and exporter settings.
- SDK exporter targets the right OTLP endpoint/protocol.
- Collector receiver is wired into the matching signal pipeline.
- Receiver `accepted` increases and `refused` does not rise abnormally.
- Processors do not drop/filter unintentionally; batches flush.
- Exporter queue is not saturated and retries do not persist abnormally.
- Exporter `sent` increases and send failures stay under control.
- Backend ingests and queries records under the right tenant/time range.
- End-to-end canary works and alerts trigger if data disappears.
- Health, liveness, and readiness are each used for their proper purpose.

A passing health check only signals the state of the probed component. Proving telemetry is actually processed requires verifying creation in the JVM, OTLP transmission, receiver acceptance, processor forwarding, exporter delivery, and backend ingestion/querying. Combining per-signal self-telemetry with an end-to-end canary cleanly separates process health errors from pipeline failures and pinpoints the exact stage needing repair.
