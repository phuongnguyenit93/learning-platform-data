# Exporting to Multiple Destinations Simultaneously and Risks of Higher Load or Duplicate Data

A Java/Spring Boot application may need to send telemetry to multiple destinations: an internal Collector, a primary observability backend, long-term archival storage, a security analytics system, or a test environment. OpenTelemetry supports several ways to distribute traces, metrics, and logs, yet every additional target adds processing cost, bandwidth, queueing, and operational overhead.

The key decision is where to perform fan-out. The application can export directly to multiple destinations, or send once to an OpenTelemetry Collector and let the Collector distribute the data. The two approaches have different load characteristics and control properties. Configuring multiple export paths without mapping them out easily sends the same data twice to one backend, driving up costs or skewing query results.

## 1. What is telemetry fan-out?

Fan-out is forwarding a single stream of telemetry to multiple exporters or destinations. A trace can be sent simultaneously to backend A and backend B; metrics and logs can likewise be distributed according to separate policies.

~~~mermaid
flowchart TD
    A["Java / Spring Boot"] --> B["OpenTelemetry SDK"]
    B --> C["OTLP export"]
    C --> D["Collector"]
    D --> E["Primary observability backend"]
    D --> F["Long-term archive storage"]
    D --> G["Security analytics system"]
~~~

In this diagram, the application sends telemetry only to the Collector. The Collector ingests it once and fans it out to downstream targets.

Fan-out can serve several purposes:

- Sending data to two backends during a migration.
- Storing traces in both a fast query backend and long-term archive storage.
- Sending security logs to a dedicated SIEM system.
- Distributing metrics to both a monitoring platform and a reporting system.
- Retaining a copy of data in a backup environment.

Distinguish intentional fan-out from duplicate ingestion. A trace appearing in two different backends is an intentional copy when designed that way. The same trace appearing twice in the same backend via two ingest paths is unintended duplicate data.

## 2. Two places where fan-out can happen

Two patterns are common:

| Pattern | Data flow | Where distribution is managed |
|---|---|---|
| SDK-level fan-out | Application → multiple exporters/endpoints | JVM and exporters inside the application |
| Collector-level fan-out | Application → single Collector → multiple exporters | Collector or telemetry gateway |

### 2.1. Fan-out directly from the application

The application configures multiple exporters or multiple processors/readers to ship data to each target. This can fit when targets have vastly different requirements or an application must operate independently of a central Collector.

Trade-offs:

- The JVM must maintain multiple connections and export queues.
- Each exporter can spawn additional threads, retries, and buffers.
- The application must hold endpoint, TLS, and credential configs for multiple targets.
- Every service must update its config whenever a backend changes.
- One failing target can build its own backlog and consume in-process resources.

### 2.2. Fan-out at the Collector

The application sends OTLP only to the Collector. The Collector exports the same pipeline to multiple backends.

Advantages:

- Applications only need to know a single endpoint.
- Backend credentials and TLS are managed centrally.
- Batching, filtering, routing, and retries can be applied at the Collector layer.
- Target backends can change without modifying every application.
- Policies can be separated by environment or signal type.

The Collector still bears the fan-out cost: CPU, memory, queues, network, and exporter connections. If the Collector becomes overloaded or one backend slows down, size capacity and queues appropriately.

## 3. Where should you place fan-out?

Decide based on operational criteria:

| Criterion | SDK-level fan-out | Collector-level fan-out |
|---|---|---|
| Application configuration | More complex, multiple endpoints | Typically a single endpoint |
| JVM resource usage | Scales with exporter/processor count | Primarily scales with export load to the Collector |
| Credential management | Distributed across services | Centralized at the Collector |
| Backend changes | May require redeploying applications | Often only requires updating the Collector |
| Per-target filtering | Needs separate pipelines/processors in SDK | Can create separate pipelines per target |
| Backend fault isolation | Each exporter has separate queue/retry if configured properly | Each Collector exporter has separate queue/retry |
| Centralized visibility | Must aggregate across many apps | Can be monitored directly at the Collector |

For multi-service systems, Collector-level fan-out is usually easier to manage because applications do not need to know the backend inventory. SDK-level fan-out may still fit specialized applications, provided overhead and per-target configs are carefully managed.

## 4. Fan-out for traces in the OpenTelemetry Java SDK

For traces, multiple `SpanProcessor` instances can be registered on the same `SdkTracerProvider`. Each processor has its own exporter and receives ended spans from the shared provider.

Illustrative example sending traces to two OTLP endpoints:

~~~java
OtlpGrpcSpanExporter primaryExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-primary:4317")
        .build();

OtlpGrpcSpanExporter archiveExporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-archive:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .addSpanProcessor(
            BatchSpanProcessor.builder(primaryExporter).build()
        )
        .addSpanProcessor(
            BatchSpanProcessor.builder(archiveExporter).build()
        )
        .build();
~~~

Each `BatchSpanProcessor` has its own buffer, export schedule, and state. One exporter can succeed while the other is retrying or failing. Exporting to two destinations is not an atomic transaction.

Create separate exporter instances per processor, tune timeouts/queues for each destination, and manage lifecycles through the provider. When the provider closes, processors flush and close exporters per SDK lifecycle.

Do not attach two processors merely to send two identical copies to the same endpoint without a specific purpose. That creates duplicate spans and doubles load.

## 5. Fan-out for metrics with multiple MetricReaders

Metrics follow a different SDK model than traces. `MetricReader` collects data from `MeterProvider`, and an exporter ships metrics to a destination. Multiple readers can be registered, each with its own exporter and interval.

Example:

~~~java
OtlpGrpcMetricExporter primaryMetricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-primary:4317")
        .build();

OtlpGrpcMetricExporter archiveMetricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-archive:4317")
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerMetricReader(
            PeriodicMetricReader.builder(primaryMetricExporter)
                .setInterval(Duration.ofSeconds(30))
                .build()
        )
        .registerMetricReader(
            PeriodicMetricReader.builder(archiveMetricExporter)
                .setInterval(Duration.ofMinutes(1))
                .build()
        )
        .build();
~~~

The two readers can collect on different intervals. Check the aggregation and temporality supported by each reader/exporter as well as backend compatibility. One reader might emit delta temporality while another target expects cumulative; never assume every backend handles them the same way.

Multiple readers increase collection and export work. If metrics have high cardinality, cost multiplies with the number of targets. Monitor series count, payload size, and export duration when adding readers.

## 6. Fan-out for logs with multiple LogRecordProcessors

The Logs SDK can register multiple `LogRecordProcessor` instances, each with its own exporter. This works similarly to traces, though lifecycle and configuration belong to `LoggerProvider`.

~~~java
OtlpGrpcLogRecordExporter primaryLogExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-primary:4317")
        .build();

OtlpGrpcLogRecordExporter archiveLogExporter =
    OtlpGrpcLogRecordExporter.builder()
        .setEndpoint("http://otel-archive:4317")
        .build();

SdkLoggerProvider loggerProvider =
    SdkLoggerProvider.builder()
        .addLogRecordProcessor(
            BatchLogRecordProcessor.builder(primaryLogExporter).build()
        )
        .addLogRecordProcessor(
            BatchLogRecordProcessor.builder(archiveLogExporter).build()
        )
        .build();
~~~

Logs typically have larger payloads than spans or metric points because they contain bodies and exception details. When shipping to multiple destinations, evaluate message sizes, stack traces, retention, and access permissions per backend.

Do not send logs containing sensitive data to every destination merely because traces and metrics are fanned out. Filtering or redaction may be necessary before distribution.

## 7. Fan-out in the OpenTelemetry Collector

The Collector can wire one receiver to multiple exporters in the same pipeline. The following example sends traces to two OTLP backends:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/primary:
    endpoint: telemetry-primary:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 5000
    retry_on_failure:
      enabled: true

  otlp/archive:
    endpoint: telemetry-archive:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      queue_size: 10000
    retry_on_failure:
      enabled: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/primary, otlp/archive]
~~~

This is an illustrative configuration; verify component names and queue/retry options against your running Collector version. Within one pipeline, both exporters receive data after the declared processors. Each exporter's queue and retries are managed independently.

Similar pipelines can be configured for metrics and logs if needed. If each target needs different filters or policies, create separate pipelines so each branch has its own processors instead of applying one shared processor set to every destination.

## 8. When each backend requires different data policies

A fast query backend may need full span attributes for short-term debugging; a long-term archive may need trimmed data or only selected trace types. A security log system may require distinct redaction and retention.

When using one pipeline with multiple exporters, exporters generally receive identical data after shared processors. If different transformations are needed, split into separate pipeline branches.

Conceptual example:

~~~yaml
service:
  pipelines:
    traces/primary:
      receivers: [otlp]
      processors: [memory_limiter, attributes/primary, batch/primary]
      exporters: [otlp/primary]

    traces/archive:
      receivers: [otlp]
      processors: [memory_limiter, attributes/archive, batch/archive]
      exporters: [otlp/archive]
~~~

Each branch can run its own processors to strip attributes or enforce appropriate policies. Verify that shared receivers and processors are configured properly for your Collector version.

Never assume a processor on a single main pipeline can apply selectively to just one exporter in that pipeline. When data requirements differ by target, express those differences in explicit pipeline branches.

## 9. Increased load when sending the same telemetry to multiple places

If the same payload is shipped to $N$ targets, outbound data volume roughly scales by $N$, before accounting for protocol-specific metadata and overhead. Serialization CPU, TLS, compression, and retries can also scale up.

Simple example:

| Target count | Payload per minute | Estimated total outbound payload |
|---:|---:|---:|
| 1 | 100 MB | 100 MB |
| 2 | 100 MB | 200 MB |
| 3 | 100 MB | 300 MB |
| 4 | 100 MB | 400 MB |

This table illustrates identical payload sizes across targets. Actual numbers vary with compression, filtering, batching, protocol, and backend responses.

Added load is not limited to networking. Account for:

- Number of exporters and worker threads.
- Buffers/queues per destination.
- Serialization and compression CPU cost.
- TLS handshakes, connection pools, and retries.
- Batch sizes and export frequency.
- Backend ingest throughput and rate limits.
- JVM or Collector CPU/memory.

Never raise batch size or queue size unboundedly to compensate for a slow target. Huge queues delay backlog visibility and consume memory until the process hits resource pressure.

## 10. Queues, retries, and backpressure

Each exporter can have its own sending queue and retry policy. Queues absorb short-term fluctuations; retries handle transient errors like timeouts or dropped connections. They do not provide infinite buffering.

If a backend stays slower than the incoming data rate over a prolonged period, queues fill up. When full, new telemetry may be dropped or the exporter applies behavior dictated by its configuration and version.

Define:

- Queue size in terms of request/batch count and payload size.
- Number of parallel sending consumers/workers.
- Retry interval, backoff, and max retry duration.
- Timeout per exporter.
- Behavior when a queue is full.
- Metrics for queue utilization, send failures, and dropped data.
- Memory limits for the Collector or JVM.

Retries can resend a batch when the sender misses an acknowledgment even though the receiver already processed it. Therefore, never assume retries guarantee exactly-once delivery. Backends may deduplicate by ID or timestamp, though that capability depends on the backend.

## 11. One failing destination does not mean all fail

Fan-out normally lets each exporter progress independently. Backend A can succeed while backend B fails or fills its queue. This is partial delivery.

There is no atomic transaction spanning multiple backends: one place may persist data while another has not received it. Therefore:

- Never treat backend A succeeding as proof backend B received data.
- Track success/failure and queues per exporter.
- Set separate alerts per destination.
- Decide which backends are critical and which are best-effort.
- Decide how to handle a secondary target being down for an extended period.

If business requirements demand durable persistence in multiple places, design dedicated durability and reconciliation mechanisms. OTLP fan-out itself is neither a distributed transaction system nor a guarantee that two backends stay synchronized.

## 12. Risk of duplicate telemetry

Duplicate data can arise when the same signal travels through multiple export paths and converges at the same backend.

Common scenarios:

1. The Java Agent exports directly to a backend while also exporting to a Collector that forwards to that very same backend.
2. The application uses two SDKs/providers or two appenders sending the same events to one Collector.
3. The Collector ingests the same telemetry via OTLP while simultaneously tailing stdout/files containing the same logs.
4. Two pipelines read from the same receiver and both export to the same backend.
5. Two agents instrument the same HTTP client or database operation, creating two distinct spans for one operation.
6. Retrying after a lost acknowledgment causes the backend to re-ingest an already-processed batch.

Diagram of a duplicate ingest path:

~~~mermaid
flowchart TD
    A["Java application"] --> B["Direct exporter"]
    A --> C["Collector receiver"]
    B --> D["Backend"]
    C --> E["Collector exporter"]
    E --> D
    D --> F["Same operation appears twice"]
~~~

In this scenario, the same telemetry reaches the backend via both the direct path and the Collector path. If both paths stay active, the backend can store two copies.

Fan-out to two distinct backends is an intentional copy; two paths converging on the same backend is duplicate ingestion that must be resolved.

## 13. How to prevent duplicate ingestion

Before enabling another exporter or pipeline, inventory sources and destinations:

| Signal | Source | Export path | Final destination |
|---|---|---|---|
| Traces | Java Agent | OTLP → Collector | Traces backend |
| Metrics | SDK | OTLP → Collector | Metrics backend |
| Logs | Logback appender | OTLP → Collector | Logs backend |
| Logs | stdout | File/stdout receiver | Logs backend |

If logs flow through both an OTLP appender and a stdout receiver, determine whether they are duplicate copies of the same events or two intentionally distinct data streams.

Safeguards:

- Configure only one ingest path per signal/source when copies are not desired.
- Never enable both a direct exporter and a Collector exporter to the same backend unintentionally.
- Avoid registering two instrumentations for the same operation.
- Check Collector pipelines to ensure two branches do not export to the same destination.
- Use consistent resource attributes and source metadata to aid investigation.
- If a backend supports deduplication, understand its keys and limits; do not rely on it as a substitute for data-flow architecture.

Never rely solely on span names or timestamps to deduplicate; two valid operations can share the same name and occur close in time.

## 14. Routing by signal and environment

You do not have to fan out every signal to every backend. For example:

- Traces to backend A and archive B.
- Metrics only to backend A to avoid doubling series costs.
- Security logs to system C with separate retention and access control.
- Regular application logs to backend A.

The Collector can configure separate pipelines for traces, metrics, and logs. Pipelines can also be separated by dev/staging/production environment, tenant, or service group when operations allow.

When routing, avoid sending sensitive data to unauthorized destinations. Resource attributes can classify service/environment; do not trust arbitrary client-supplied values if they are unauthenticated.

## 15. Security when exporting to multiple destinations

Each destination may have distinct endpoints, TLS certificates, authentication headers, and access permissions.

Principles:

- Use TLS for connections across untrusted networks.
- Provision separate least-privilege credentials per destination.
- Never hard-code tokens in source code or commit secret configurations.
- Avoid logging headers and credentials when debug logging is enabled.
- Use processors to strip sensitive attributes before sending to unprivileged targets.
- Account for data residency and retention policies per backend.
- Rotate certificates and credentials on an operational schedule.

When multiple exporters share a commonly processed pipeline, all receive the same post-processor data. When backends have different permissions or data policies, split pipelines and apply redaction/filtering separately before each exporter.

## 16. Monitoring the health of each exporter

A fan-out pipeline is only reliable when you know which destinations are receiving data and which are backing up.

Track these metric groups:

| Group | What to observe |
|---|---|
| Export success | Successful batches/records exported per destination |
| Export failure | Send errors, timeouts, authentication failures, and rate limits |
| Queue | Queue size, utilization, enqueue failures, and dropped data |
| Retry | Retry count, backoff duration, and retry exhaustion |
| Latency | Export duration and queue wait time |
| Resource | CPU, memory, network, and worker count |
| Backend ingest | Accepted records and rejected records |

Internal metric names in the Collector/exporters can change across versions and builds. Check self-observability telemetry exposed by your running Collector, then build per-exporter dashboards and alerts.

Never monitor only aggregate export totals. If exporter A succeeds while exporter B fails, combined totals can hide the outage on B.

## 17. Testing fan-out and partial delivery

Before production, test both the happy path and scenarios where one target fails.

1. Send a sample trace and confirm both expected backends receive it.
2. Send metrics and logs to verify each signal follows the right pipeline.
3. Stop or slow down one test backend; verify the remaining exporter keeps making progress.
4. Observe queues, retries, and dropped data while the backend is slow.
5. Restore the backend and verify the backlog drains per policy.
6. Simulate timeouts or lost acknowledgments to assess duplicate exposure.
7. Check whether any single trace reaches a backend via multiple paths.
8. Inspect processors/filters on each branch to confirm data matches policy.
9. Ramp traffic to evaluate CPU, memory, network, and queue capacity.
10. Test shutdown/restarts to see how queued data is handled.

Never use a production backend for fault injection without strict controls. Use a test Collector and test backends with non-sensitive data to verify partial delivery.

## 18. Checklist before enabling an additional destination

- [ ] Purpose of each destination is clearly defined.
- [ ] SDK-level vs. Collector-level fan-out is chosen for each signal.
- [ ] No unintended overlap of direct export and Collector export to the same backend.
- [ ] Each exporter has valid endpoint, protocol, TLS, and authentication.
- [ ] Queues, retries, timeouts, and batches are sized to realistic throughput.
- [ ] Separate alerts exist for queues and export failures per destination.
- [ ] Critical backends vs. best-effort backends are clearly designated.
- [ ] Partial delivery and retries have been tested.
- [ ] Branches apply dedicated filtering/redaction policies when needed.
- [ ] Metrics, traces, and logs are sent only to appropriate destinations.
- [ ] Duplicate ingestion at backends has been checked.
- [ ] Resource/service identity is consistent across copies.
- [ ] Network, ingest, retention, and cardinality costs are estimated.
- [ ] Rollback plan exists if one destination causes backlogs or excessive load.

## 19. Conclusion

Exporting telemetry to multiple destinations satisfies diverse observability, retention, and analytics needs, yet each destination adds cost and another potential failure point. SDK-level fan-out distributes configuration and export load across JVMs; Collector-level fan-out centralizes distribution and policy enforcement at the telemetry tier.

Map out sources, pipelines, and destinations before adding exporters. Split branches when backends enforce different data policies, monitor queues and retries individually, and test partial delivery. In particular, audit direct exports, Collector routing, stdout/file receivers, and duplicate instrumentation to avoid shipping the same telemetry to a single backend twice. Intentional fan-out creates operational copies; unintended duplicate ingestion corrupts data and inflates costs.
