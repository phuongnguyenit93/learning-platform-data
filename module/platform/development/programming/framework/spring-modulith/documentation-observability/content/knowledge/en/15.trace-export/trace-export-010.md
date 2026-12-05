# Handling Disconnections to the Observability System

## 1. Context: What Does It Mean When Traces Do Not Reach the Backend?

In a Spring Boot application using **Spring Modulith**, a request can traverse the **order** and **payment** modules, then publish an event for the **notification** module to handle asynchronously. Micrometer Observation and tracing create spans describing those interactions; the exporter sends spans to **Zipkin**, **OpenTelemetry Collector**, or an APM platform. When the observability system disconnects, traces may disappear from the UI even though business logic continues running normally.

This lesson belongs to the **Export traces** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The module scope uses Spring Modulith to document application module boundaries and observe runtime interactions via the module graph, Actuator, event metrics, tracing, and context propagation. This lesson focuses on **handling disconnections to the observability system**: pinpointing the break in the pipeline, understanding retries and queues, reducing span loss risk, recovering after outages, and verifying with operational data.

After this lesson, you will be able to:

1. Distinguish failures in the application/exporter, Collector, network, and tracing backend.
2. Explain how sampling, the batch processor, queues, timeouts, and retries affect trace visibility.
3. Configure OTLP/Zipkin endpoints with the right protocol, path, TLS, and authentication.
4. Add retries, sending queues, and persistent storage to OpenTelemetry Collector.
5. Monitor queues, export failure counts, dropped spans, and recovery duration.
6. Distinguish **telemetry loss** from **business failures**, especially when Spring Modulith listeners run asynchronously.

## 2. Map the Pipeline Before Fixing Failures

An export flow typically has one or more hops:

~~~mermaid
flowchart LR
    App["Spring Boot + Micrometer Tracing"] --> SDK["Tracer / Span Processor"]
    SDK -->|OTLP or Zipkin| Agent["Collector Agent / Sidecar"]
    Agent -->|OTLP / message queue| Gateway["Collector Gateway"]
    Gateway -->|OTLP / vendor protocol| Backend["Trace backend"]
    Backend --> UI["Trace search / dashboard"]
~~~

If the application exports directly to the backend, Agent/Gateway hops may not exist. When using a Collector, check both sides: **application → Collector** and **Collector → backend**. A Collector can receive spans successfully yet fail to forward them; in that case, the failure lies in the downstream exporter, not in application instrumentation.

| Layer | Responsibility | Failure Signal |
| --- | --- | --- |
| **Instrumentation** | Creates Observations/spans from HTTP, database, module API, or event listeners. | No spans created upfront; missing module attributes. |
| **Sampling** | Decides which traces/spans are recorded. | Only a fraction of requests have traces; unsampled requests have no traces. |
| **Span processor** | Collects spans, queues them, and passes batches to the exporter. | Full queue, dropped spans, unflushed shutdown. |
| **Application exporter** | Sends batches to Zipkin or an OTLP receiver. | Timeouts, DNS, connection refused, TLS/auth, or HTTP/gRPC errors. |
| **Collector receiver** | Accepts telemetry from applications/agents. | Receiver not listening, wrong port/protocol, rejected payloads. |
| **Collector processor/exporter** | Batches, retries, queues, and sends spans to backend. | Growing queue, exporter send failures, queue overflow. |
| **Backend** | Ingests, stores, indexes, and queries traces. | Receives data yet missing in UI, wrong service/time range, or ingest errors. |

**Never start by editing business code.** First determine whether spans were created, whether they were sampled, whether they entered the queue, and which hop the export request reached.

## 3. Distinguishing Disconnections from Sampling or Missing Instrumentation

Not every missing trace is caused by a network outage. By default, Spring Boot samples roughly **10% of requests** to limit load on trace backends. When testing a single request, that request might simply not be sampled.

Common cases:

- **No spans:** check instrumentation, observation registry, module detection rules, and sampling.
- **`traceId` in logs yet no trace in backend:** check sampler, span processor, exporter, collector, and backend. A correlation ID in logs does not prove traces were exported.
- **HTTP trace exists yet module spans are missing:** check Spring Modulith observability and public module API call sites; this may be an instrumentation issue rather than a disconnection.
- **Some traces appear while others vanish:** check sampling, queue overflow, exporter errors, and storage/indexing delay.
- **Traces appear late:** the exporter or Collector may be retrying and draining a backlog.

In lab environments, you can temporarily raise sampling to 100% to rule out sampling:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
~~~

Use this configuration only in controlled testing. In production, 100% sampling can sharply increase traffic, ingestion cost, and storage usage. Once testing finishes, restore sampling suited to your load and observability goals.

## 4. Diagnosing the Break Point in Order

~~~mermaid
flowchart TD
    A["No traces seen in UI"] --> B{"Was request sampled and span created?"}
    B -->|No| C["Check sampler / instrumentation"]
    B -->|Yes| D{"Did span processor receive span?"}
    D -->|No| E["Check Observation lifecycle and span processor"]
    D -->|Yes| F{"Did app exporter send?"}
    F -->|No| G["Check endpoint, DNS, port, TLS, auth, timeout"]
    F -->|Yes| H{"Did Collector receive data?"}
    H -->|No| I["Check receiver, protocol, firewall, and logs"]
    H -->|Yes| J{"Did Collector send to backend?"}
    J -->|No| K["Check exporter queue, retry, backend, and credentials"]
    J -->|Yes| L["Check ingest, service name, retention, time range, and query"]
~~~

Step through with **one request carrying a known correlation ID**. Record the timestamp, `traceId`, `spanId`, `eventId` if present, service name, and application version. When a Collector exists, compare receiver logs/metrics against exporter logs/metrics to pinpoint which side stopped.

## 5. Checking Endpoint, Protocol, and Network Configuration

### 5.1. OTLP/HTTP and OTLP/gRPC do not share the same URL

| Transport | Example Endpoint | Key Point |
| --- | --- | --- |
| **OTLP/HTTP traces** | `http://otel-collector:4318/v1/traces` | HTTP/protobuf, includes `/v1/traces` path. |
| **OTLP/gRPC** | `otel-collector:4317` | gRPC, do not append `/v1/traces` HTTP path. |
| **Zipkin v2 HTTP API** | `http://zipkin:9411/api/v2/spans` | Zipkin protocol, not OTLP. |
| **Zipkin UI** | `http://zipkin:9411` | Query UI; not a span ingestion endpoint. |

A frequent mistake is sending OTLP/HTTP to a gRPC port or pointing to the Zipkin UI URL instead of the `/api/v2/spans` API. When encountering HTTP 404, 415, protocol errors, or incompatible gRPC statuses, verify **exporter type, transport, port, and path** first.

### 5.2. `localhost` inside a container is not the developer host machine

`localhost` always resolves to the current process's network namespace. If Spring Boot runs in container A and the Collector runs in container B, configuring `http://localhost:4318` inside the app calls back into container A. In Docker Compose, use the service name on the shared network; in Kubernetes, use internal service DNS or the provisioned address.

### 5.3. Checking DNS, TCP, and TLS

A practical check order:

1. Verify the hostname resolves properly from **the app/Collector runtime environment**, not just from your laptop.
2. Check routing, firewalls, NetworkPolicies, security groups, and port listeners.
3. Verify TLS handshake, certificate chain, hostname/SAN, CA trust, and certificate expiration.
4. Check whether proxies, service meshes, or ingress controllers rewrite paths, block gRPC, or enforce separate timeouts.
5. Confirm the server accepts the exact protocol and OTLP/Zipkin version.

When using HTTPS, never weaken certificate validation to "make it work" in production. Fix the CA bundle, SSL bundle, or certificate chain for the environment.

### 5.4. Authentication and resource limits

Backends/Collectors may require token headers, API keys, mTLS, or OAuth. Confirm secrets are mounted properly, headers reach the right hop, and tokens remain valid. Never place tokens in URLs, source code, or error logs.

Beyond connectivity, check for **429/RESOURCE_EXHAUSTED** responses, rate limits, ingest quotas, and oversized payloads. An endpoint accepting TCP connections yet rejecting payloads over quota will also cause missing traces.

## 6. Configuring Spring Boot Trace Export

Spring Boot supports Micrometer Tracing with **OpenTelemetry + OTLP** or **Brave + Zipkin**. Dependencies and properties vary by release line; always use your project's matching BOM.

### 6.1. Spring Boot 3.5: OpenTelemetry + OTLP

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
~~~

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

In Spring Boot 3.5, the property group is `management.otlp.tracing.*`. If the app runs in a container, replace the hostname with a service name/address reachable from that container.

### 6.2. Spring Boot 4.2: OpenTelemetry + OTLP

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
~~~

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://otel-collector:4318/v1/traces
          timeout: 10s
          transport: http
~~~

In Spring Boot 4.2, properties live under `management.opentelemetry.tracing.export.otlp.*`. Do not copy Boot 3.x `management.otlp.tracing.endpoint` into Boot 4.x without checking configuration metadata.

### 6.3. Spring Boot 3.5: sending directly to Zipkin

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-zipkin'
}
~~~

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
  zipkin:
    tracing:
      endpoint: http://zipkin:9411/api/v2/spans
~~~

### 6.4. Spring Boot 4.2: sending directly to Zipkin with Brave

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-zipkin'
}
~~~

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
    export:
      zipkin:
        endpoint: http://zipkin:9411/api/v2/spans
        connect-timeout: 1s
        read-timeout: 10s
~~~

Examples illustrate picking a single suitable tracer/exporter. Do not configure multiple redundant exporters simultaneously unless you deliberately plan telemetry duplication and cost control. For deeper OTLP exporter customization in Boot 4.x, use `OtlpHttpSpanExporterBuilderCustomizer` or `OtlpGrpcSpanExporterBuilderCustomizer` per your version's docs.

### 6.5. Verifying via Actuator and logs

If required endpoints are exposed and authorized:

~~~bash
curl -fsS http://localhost:8080/actuator/health
curl -fsS http://localhost:8080/actuator/metrics
~~~

Health reports configured health contributors; it **does not by default prove the exporter successfully sent traces**. Check exporter/Collector logs for DNS, timeout, TLS, or response code errors. With Micrometer Tracing, Spring Boot includes `traceId` and `spanId` in default logging correlation when tracing is configured.

## 7. OTLP Exporter Retries: Bounded and Error-Classified

Per the OTLP specification, exporters must retry **transient errors** using **exponential backoff with jitter**. Wait intervals and each send attempt must stay within the remaining export deadline. Once the timeout/deadline expires, the exporter stops retrying and returns failure.

This implies three things:

1. Retries do not last forever; a long enough outage still drops batches.
2. Not all errors should be treated alike. Transient errors (such as backend unavailable or timeouts) differ from configuration/permanent errors (such as wrong endpoint path, invalid payload, or rejected authentication).
3. Backoff and jitter prevent thousands of apps from retrying in unison, piling extra load onto a recovering backend.

### Exporter timeout differs from business request timeout

Export timeout applies to sending telemetry, not to the business HTTP request wait time in typical configurations. With a batch span processor, spans are usually sent on a background thread. However, `forceFlush()`/shutdown calls or custom synchronous exporters/processors can add wait time when stopping the app. Never block every business request waiting for the trace backend to reply.

### Batch processor has a bounded queue

The OpenTelemetry SDK commonly uses **BatchSpanProcessor** to group spans before export. Default values specified for common SDKs include:

| Parameter | Typical Default | Meaning |
| --- | ---: | --- |
| `maxQueueSize` | 2048 spans | Spans allowed to wait in the queue. |
| `maxExportBatchSize` | 512 spans | Maximum spans in one batch. |
| `scheduledDelayMillis` | 5000 ms | Maximum wait before the next scheduled export. |
| `exportTimeoutMillis` | 30000 ms | Maximum duration for one export. |

These are defaults in the reference spec/SDK, not a guarantee that every bridge or Spring Boot setup uses those exact numbers. When the queue fills, the SDK can **drop new spans** to protect the application. Check your active SDK's config and telemetry before tuning.

**Never grow queues indefinitely.** Larger queues absorb brief bursts/outages but consume heap, lengthen drain times, and cannot fix an unrecoverable backend. If data must survive restarts or long outages, consider a Collector with a persistent queue or a message broker rather than just expanding JVM queues.

## 8. Making the Collector More Resilient

The Collector can accept spans from apps and forward them to backends. Collector exporters support **sending queues**, **retry_on_failure**, timeouts, and batching. Default queues are typically in-memory; when the Collector restarts/crashes, unsent data in RAM can be lost.

### 8.1. Configuring retries and sending queue

Example Collector configuration using the OTLP exporter:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  otlp:
    endpoint: trace-backend.internal:4317
    tls:
      insecure: false
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
~~~

This is an **illustrative skeleton**; confirm exporter components, TLS/auth, and schema against your deployed Collector version. `queue_size` is counted in queue units per the exporter/implementation config—do not treat it as "number of spans" if the exporter queues batches/requests. Raising queue size requires factoring in RAM capacity, ingestion rate, and tolerable outage windows.

### 8.2. Persistent queue with `file_storage`

If the Collector restarts while the backend is unreachable, an in-RAM queue is lost when the process stops. For critical Collectors, `file_storage` lets the queue write data to a write-ahead log (WAL):

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  otlp:
    endpoint: trace-backend.internal:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp]
~~~

The WAL path must sit on a **persistent volume** with sufficient capacity, permissions, and backup policy. `file_storage` helps queues survive Collector restarts; it does not prevent data loss on disk failure/exhaustion or when retries expire. Verify real configurations against your exact storage extension version and lifecycle.

### 8.3. When is a message queue needed?

For critical hops between Agent/Gateway or between infrastructure and a vendor backend, a message queue such as Kafka can decouple producer and consumer lifecycles. Queues retain backlogs per retention policies and let consumers catch up after recovery, at added operational cost: clusters, topics, replication, retention, consumer offsets, and handling broker outages themselves. You do not need Kafka just to ride out a brief DNS blip; pick a durability tier matching acceptable data loss and operational complexity.

### Comparing buffering tiers

| Mechanism | Retains Data During Brief Backend Disconnect? | Survives Process Restart? | Limits |
| --- | --- | --- | --- |
| **SDK BatchSpanProcessor queue** | Can hold short-term batches in memory. | Typically no. | Bounded queue; spans may drop when full or on export failure. |
| **Collector in-memory sending queue** | Yes, within retry window and capacity. | No. | Queue overflow, retry expiry, or Collector restart loses data. |
| **Collector `file_storage`/WAL** | Yes. | Yes, if persistent volume stays intact and properly configured. | Disk failure/full and retry expiry can still lose data. |
| **Dedicated message queue** | Yes, per broker retention/replication. | Typically yes. | Adds operational components and still requires handling broker outages/retention. |

None of these mechanisms turns tracing into transactional storage. Tracing is telemetry that can sample and drop; when business guarantees are required, use an outbox/event store or dedicated business persistence.

## 9. Monitoring Export Pipeline Health

An observability system must observe itself. For the Collector, watch exporter/queue metrics (exact names can vary by version and telemetry level):

| Common Metric | Meaning | Suggested Alert |
| --- | --- | --- |
| `otelcol_exporter_queue_size` | Items waiting to be sent. | Climbing steadily or nearing capacity. |
| `otelcol_exporter_queue_capacity` | Queue capacity. | Queue repeatedly near full. |
| `otelcol_exporter_send_failed_spans` | Spans failed to send at exporter. | Rising steadily over a window. |
| `otelcol_exporter_enqueue_failed_spans` | Spans failing to enqueue, if emitted. | Any unusual increase. |
| `otelcol_exporter_in_flight_requests` | Active export requests or pending retries, depending on version. | Sustained high count. |

Never hardcode metric names without checking the current Collector's `/metrics`; some metrics appear only at detailed telemetry levels or vary across distributions. Also monitor exporter and receiver logs.

### Recommended dashboard panels

- **Export success/failure rate** by exporter and signal.
- **Queue size / capacity** and backlog trend.
- **Oldest queued batch age** if available via metrics or custom instrumentation.
- **Retry duration**, request latency, and timeouts.
- **Dropped spans / enqueue failures**.
- **Backend ingest rate** compared to app span creation rate.
- **Collector restarts**, WAL disk usage, and storage errors.

Alert on trends and near-full conditions, not a single transient error. A brief send error can self-recover; a steadily climbing queue signals the system is accumulating data faster than it drains.

## 10. Step-by-Step Outage Response Workflow

### Step 1 — Confirm impact scope

Determine whether the backend or Collector is disconnected, how many services/instances are affected, when it started, and which traces are missing. Check backend and Collector health dashboards; cross-reference deployments, certificate rotations, firewalls, DNS, or secret changes around incident start.

### Step 2 — Confirm the app still creates spans

Send an identifiable test request. Check logs for `traceId`/`spanId`, module attributes, or expected Observations. If missing, check instrumentation and sampling before investigating the exporter. Spring Boot defaults to ~10% sampling; unsampled traces produce no batches to export.

### Step 3 — Check the first hop

If the app sends directly, verify exporter endpoint, port, protocol, DNS, TLS, authentication, and timeouts. If sending to a Collector, check receiver logs/metrics, listener ports, and request statuses. Never use the backend UI to conclude the Collector is not receiving data.

### Step 4 — Check queues and retries

If the Collector received spans yet the backend did not, inspect `queue_size`, `queue_capacity`, send failures, and retry logs. Determine whether the queue has room, retries remain within deadlines, WAL writes succeed, and whether the backend is rate-limiting or rejecting payloads.

### Step 5 — Shed pressure cleanly

If queues approach capacity, address the downstream root cause and consider temporary telemetry load reduction per policy. You may temporarily adjust sampling or filter low-value spans, documenting exact scope and timestamps so blind spots are clear. Never disable tracing long-term solely to relieve pressure without an alternative plan.

### Step 6 — Recover and monitor draining

After endpoints recover, watch queues shrink, exporter failures stop rising, and backend ingestion resume. Backlogs can make traces appear late relative to request time. Search by span timestamp windows rather than ingestion time alone.

### Step 7 — Assess lost data

Compare outage duration against queue capacity, retry expiry, Collector restarts, WAL/disk capacity, and SDK dropped spans. Document what was preserved, what dropped, and whether additional investigation is needed via application logs, event registries, or audit logs. Never claim all traces are recoverable once buffers overflowed or SDKs dropped batches.

## 11. Classifying Failures by Symptom

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Connection refused` | No listening receiver, wrong port, or service not ready. | Check process, service discovery, ports 4317/4318/9411, and protocol. |
| `UnknownHostException` / DNS failure | Wrong hostname or DNS/network namespace cannot resolve. | Resolve from the exact container/Pod; check DNS service and search domains. |
| TLS handshake/certificate error | Untrusted CA, expired cert, hostname mismatch, or mTLS missing client cert. | Update trust chain/SSL bundle and configure proper certificates. |
| HTTP 401/403 | Missing/expired token/API key or lacking ingest permission. | Check secrets, auth headers, roles, and gateway policies. |
| HTTP 404 | Wrong path or wrong protocol/receiver. | Check `/v1/traces` for OTLP/HTTP or `/api/v2/spans` for Zipkin. |
| HTTP 415 / decode error | Wrong Content-Type/encoding or unsupported payload on server. | Check exporter, transport, protobuf/JSON, and versions. |
| HTTP 429 / gRPC resource exhausted | Backend throttling or exceeded quota. | Reduce load, tune batching/concurrency per backend guidance, and retry with backoff. |
| HTTP 5xx / gRPC unavailable | Transient backend failure or overload. | Bounded retries, queuing, check backend capacity. |
| Queue grows continuously | Exporter cannot drain as fast as it receives. | Check downstream latency, retries, consumer count, network, and quotas. |
| Queue full, spans dropped | Prolonged outage or insufficient capacity. | Restore backend, carefully increase buffers, add persistent queue if needed. |
| Collector restart loses backlog | Queue kept only in RAM. | Configure `file_storage`/WAL and a persistent volume. |
| Only a fraction of traces missing | Sampling or queue drops/export failures. | Check sampler and dropped counters before changing instrumentation. |
| Trace exists yet lacks module spans | Wrong module instrumentation or context boundary. | Check Spring Modulith Insight, module APIs, and context propagation. |
| Traces arrive late | Queued retry/backlog draining. | Check ingest timestamps vs. span timestamps; wait for backlog drain. |
| Backend ingests cleanly yet UI shows nothing | Wrong service name/time range, retention, index, or query filter. | Search by `traceId`, widen time range, and inspect resource attributes. |

## 12. Distinguishing Trace Loss from Spring Modulith Event Processing Failures

This distinction is vital when modules communicate via domain events. Suppose **order** commits an order and publishes `OrderPlaced`; **notification** handles it with `@ApplicationModuleListener`. If the trace backend disconnects:

- The order transaction can still commit.
- The listener can still run and persist notification data.
- The listener's span may sit in the SDK queue, Collector queue, or be dropped.
- The Event Publication Registry (if configured) continues tracking publication lifecycle independently of the tracing exporter.

**Never use "trace not found" as proof the listener did not run.** Check instead:

1. The business state of the order.
2. Whether publisher and consumer logs share the same `eventId`.
3. Whether the Event Publication Registry shows pending/FAILED/COMPLETED publications per your version's statuses.
4. Whether listener metrics and downstream notifications reflect execution.
5. Whether the trace pipeline logged queue/drop/export errors in the same window.

~~~mermaid
flowchart TD
    P["Order transaction commit"] --> E["OrderPlaced published"]
    E --> L["Notification listener"]
    L --> DB["Notification request saved"]
    L --> S["Listener span created"]
    S --> Q["SDK / Collector queue"]
    Q --> X{"Trace backend reachable?"}
    X -->|Yes| B["Trace searchable"]
    X -->|No| R["Retry / buffer / possible drop"]
    DB --> Outcome["Business work can complete even if trace is lost"]
    R --> Outcome
~~~

If the listener genuinely failed, recover using the Event Publication Registry, retry policies, and idempotency per Spring Modulith design. Never replay business operations just to regenerate traces; that risks duplicate side effects.

## 13. Graceful Degradation and Data Loss Policy

Tracing supports diagnostics and measurement, not primary transactional persistence. An application should keep processing business work while the trace backend is temporarily unavailable, within reasonable queue/timeout bounds.

Principles:

- Prefer **batch/asynchronous export** over synchronous network calls on every request.
- Keep queues bounded to avoid unbounded memory growth.
- Retry transient errors with exponential backoff and jitter; never infinitely retry configuration/permanent errors.
- Never let exporter errors roll back a committed business transaction.
- Set bounded export timeouts, monitor force-flush/shutdown, and size graceful termination windows.
- For critical Collector gateways, use persistent queues/WAL if surviving restarts matters enough.
- When high durability across network hops is required, consider a dedicated message queue and accept the operational complexity.
- Explicitly document telemetry dropped during outages; never fabricate data to fill gaps.

### Risks of oversized queues

Large queues absorb bursts, yet:

- Consume RAM or disk and can pressure nodes.
- Increase delay between span occurrence and backend visibility.
- Slow down backlog draining after recovery.
- Cannot fix a backend whose sustained throughput lags span generation rate.

Estimate capacity as **span/batch rate × expected outage duration × average size**, plus headroom and resource bounds. Measure actual byte sizes rather than relying on span counts alone.

## 14. Controlled Outage Testing

Do not wait for a production outage to discover how queues behave. In staging/lab, simulate each failure mode:

### Test A — Collector unreachable

1. Run the app with high sampling in lab and OTLP pointed to the Collector.
2. Block connectivity from the app to the Collector briefly.
3. Send sample requests, inspect logs/exporter errors, and watch queue/drop metrics if available.
4. Restore connectivity and observe export recovery.

Expected results depend on span processor and exporter: short-term spans may buffer in the queue; if the queue fills or timeouts expire, data may drop.

### Test B — Backend down while Collector keeps running

1. Keep the app sending to the Collector.
2. Temporarily stop the trace backend.
3. Observe Collector `sending_queue`, retries, and send-failed metrics.
4. Restart the backend and check queue draining and delayed trace arrival.

### Test C — Collector restart

Compare two setups:

- In-memory queue: restart the Collector while a backlog exists; unsent data in RAM may be lost.
- `file_storage` queue: restart the Collector; data in WAL can be replayed if the persistent volume remains intact and properly configured.

### Test D — Authentication or endpoint errors

Use a bad token or wrong path in the lab. Confirm logs distinguish auth/path errors from network errors and do not infinitely retry unrecoverable config errors. After fixing the secret/endpoint, confirm export resumes.

### Test E — Independent business verification

While the trace backend is unreachable, place an order and let the notification listener run. Verify business state/event registry/logs, then restore the trace backend. The test must prove **telemetry loss does not equal event loss or business rollback**.

## 15. Post-Incident Operational Checklist

- [ ] Identified sample request/trace, timestamp, service/version, and pipeline hops.
- [ ] Checked sampling and confirmed instrumentation creates spans.
- [ ] Verified exact OTLP/HTTP, OTLP/gRPC, or Zipkin API, port, and path.
- [ ] Checked DNS, network policies, TLS, authentication, proxies, and quotas.
- [ ] Cross-checked SDK/exporter logs with Collector receiver/exporter logs.
- [ ] Checked queue size, capacity, retry expiry, enqueue failures, and dropped spans.
- [ ] Identified whether queues are in-memory or persistent; checked WAL volume/disk.
- [ ] Monitored backlog draining and backend ingestion after recovery.
- [ ] Cross-checked `eventId`, Event Publication Registry, and business data if async listeners were involved.
- [ ] Documented exact telemetry outage window and unrecoverable data gaps.
- [ ] Updated alerts/runbooks to catch queue growth before overflow.

## 16. Design Principles to Reduce Outage Impact

**Decouple business logic from the exporter.** Never call trace backends directly from business services; let Observations/tracers and batch exporters manage telemetry lifecycles.

**Place Collectors near sources where appropriate.** Agents/sidecars reduce network hops from applications, while Gateways centralize batching/retries/exports. Choose topology based on operational needs, resources, and blast radius.

**Observe the pipeline independently.** Send Collector metrics/logs to a monitoring system on a separate operational path or alert outside the failing trace backend. If you rely solely on the trace backend itself to notice missing traces, operations may miss the outage entirely.

**Design bounded retries.** Aggressive infinite retries amplify outages and fill queues. Use backoff, jitter, timeouts, and queue capacities sized to real load.

**Preserve investigability when traces are missing.** Use structured logs with `traceId` when present, `eventId` for event flows, module names, and error codes. Logs and audit/event records have independent retention and do not depend wholly on the tracing backend.

**Do not expect exactly-once delivery from trace export.** Batches can be retried, dropped, or ingested late. Traces are observability data; for transactional guarantees and replay, use business mechanisms such as an outbox, event store, or publication registry.

## 17. Official References

- **Spring Boot 3.5 — Tracing:** https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html — dependencies, sampling, Zipkin/OTLP exporters, and Boot 3.5 properties.
- **Spring Boot 4.2 — Tracing:** https://docs.spring.io/spring-boot/reference/actuator/tracing.html — OpenTelemetry/Zipkin starters, export properties, sampling, and exporter customizers.
- **OpenTelemetry — OTLP Exporter Specification:** https://opentelemetry.io/docs/specs/otel/protocol/exporter/ — endpoints, timeouts, and transient error retries.
- **OpenTelemetry Collector — Resiliency:** https://opentelemetry.io/docs/collector/resiliency/ — sending queues, retries, `file_storage`/WAL, message queues, and data-loss scenarios.
- **OpenTelemetry Collector — Exporter Helper:** https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/exporterhelper — exporter queue, retry, batching, and timeout configuration.
- **OpenTelemetry — Trace SDK Specification:** https://opentelemetry.io/docs/specs/otel/trace/sdk/ — `BatchSpanProcessor`, queues, batch sizes, and export scheduling.
- **Spring Modulith — Events:** https://docs.spring.io/spring-modulith/reference/events.html — Event Publication Registry and in-module event handling.

## 18. Summary

When disconnected from the observability system, locate **the first broken hop**: instrumentation/sampling, span processor, application exporter, Collector receiver, Collector exporter, or backend ingest. OTLP exporters retry transient errors with jittered exponential backoff within a timeout; queues in both SDKs and Collectors are bounded. Collectors can use sending queues, `file_storage`/WAL, or message brokers to improve outage resilience, yet must still account for queue overflow, disk failure, and retry expiry.

In Spring Modulith, missing traces do not mean event listeners failed. Cross-check `eventId`, logs, event metrics, the Event Publication Registry, and business state to separate **telemetry loss** from **processing loss**. A sound observability pipeline needs sensible retries and buffers, dashboards for the exporter/Collector itself, a recovery procedure, and clear accounting of any lost data window.