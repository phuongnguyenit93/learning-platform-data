# Collector as an Independent Process Separate from the Application SDK

The OpenTelemetry Collector is a component that receives, processes, and forwards telemetry. It runs as a separate process or workload, decoupled from the lifecycle of the OpenTelemetry SDK inside a Java/Spring Boot application. The SDK or Java Agent instruments application code, generates spans/metrics/log records, and sends data via an exporter; the Collector receives data through a receiver, applies processors, and forwards it to a backend using an exporter.

This separation allows the application to focus on generating telemetry, while the Collector handles centralized operational tasks such as batching, memory limiting, filtering, enrichment, sampling, and routing. The Collector can run on the same machine, in a sidecar, as a DaemonSet, or as a centralized gateway, yet it remains a separate runtime with its own configuration and lifecycle.

## 1. Distinguishing the SDK and the Collector

The SDK and the Collector sit at two different stages in the telemetry pipeline:

- **OpenTelemetry API/SDK or Java Agent:** operates inside the JVM process. The API creates spans, metric instruments, and log records; the SDK manages samplers, processors, readers, and exporters. The Java Agent can automatically instrument libraries/frameworks.
- **OpenTelemetry Collector:** operates outside the application process. It receives data that has been sent, processes it according to pipelines, and exports it to backends using exporters.

| Responsibility | Application / SDK / Java Agent | OpenTelemetry Collector |
| --- | --- | --- |
| Instrument methods and libraries | Yes | No |
| Create spans and metric measurements | Yes | Does not create instrumentation for application code |
| Attach Context and inject/extract trace context at application boundaries | Yes, via API or instrumentation | Can process metadata in pipelines, but does not replace instrumentation at the source |
| Head sampling at span start | SDK Sampler | No |
| Receive telemetry via OTLP | Exporter sends | Receiver receives |
| Centralized batching and data processing | SDK has corresponding processors/readers | Has processors for Collector pipelines |
| Enrich, filter, transform, or tail sampling | Limited by SDK capabilities | Can be performed with appropriate processors |
| Forward to multiple backends | Can configure exporters in the application | Can route using exporters/pipelines |
| Manage service Resource | Application/SDK usually provides | Can supplement or modify using processors |
| Manage MetricReader and log pipeline | Yes | Does not replace SDK readers |
| Lifecycle | Tied to JVM/application | Independent, can be deployed and scaled separately |

The Collector does not replace the SDK. If the application does not generate and send telemetry, the Collector cannot know on its own which methods, requests, or business operations occurred inside the JVM.

## 2. Why Does the Collector Run Separately?

If every application sent telemetry directly to each backend, every service would have to carry its own exporter configuration, credentials, retries, batching, and endpoint changes. When a system has many services, managing these configurations becomes fragmented.

Placing the Collector in the middle creates a common ingestion point:

~~~mermaid
flowchart LR
    A[Spring Boot service A] -->|OTLP| C[OpenTelemetry Collector]
    B[Spring Boot service B] -->|OTLP| C
    D[Worker service] -->|OTLP| C
    C --> E[Trace backend]
    C --> F[Metrics backend]
    C --> G[Log backend]
~~~

Applications only need to know the Collector endpoint and protocol. The Collector is responsible for forwarding to the appropriate destination. When backends change, Collector configuration can be updated without modifying individual services, as long as the OTLP contract between applications and the Collector remains intact.

The Collector also helps:

- Standardize export configuration across multiple services.
- Reduce the number of direct connections from applications to backends.
- Perform batching, retries, and resource limiting at the ingestion tier.
- Supplement infrastructure metadata.
- Filter data before sending it externally.
- Split pipelines by traces, metrics, and logs.
- Decouple backend access credentials from applications.

However, the Collector becomes an operational component that needs monitoring and adequate capacity. It does not eliminate network costs or the requirement to protect telemetry data.

## 3. The Collector Is a Separate Process, Not Necessarily a Separate Machine

"Independent from the SDK" refers to process boundaries and ownership; it does not require the Collector to run on a different physical machine.

Common deployment models:

| Model | Running location | Purpose |
| --- | --- | --- |
| Local process | Same host as JVM, separate process | Development or single-server deployments |
| Sidecar | Container alongside the application in the same Pod/task | Receive telemetry over localhost or internal network |
| Node agent | DaemonSet or agent on each node | Receive telemetry from workloads on the node |
| Gateway | Centralized Deployment/VM | Process and route telemetry from multiple applications |

Regardless of where it runs, the Collector still has its own binary, configuration, resources, and lifecycle. Starting or restarting the Collector does not mean the application JVM must restart; conversely, restarting the application does not require restarting the Collector.

## 4. Data Flow from Spring Boot to the Backend

A typical traces flow:

1. The Java Agent or SDK creates spans when the application handles a request.
2. The Sampler decides whether the span is recorded and sampled.
3. The SpanProcessor processes the span, usually batching before export.
4. The OTLP exporter sends spans to the Collector.
5. The Collector's OTLP receiver ingests the data.
6. Processors in the Collector batch, enrich, filter, or tail-sample if configured.
7. The Collector's exporter sends the data to the backend.

Metrics and logs have separate pipelines but use the same receiver → processor → exporter principle.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot / SDK
    participant C as Collector
    participant B as Backend
    App->>App: Instrument request and create telemetry
    App->>App: SDK processor and exporter
    App->>C: OTLP export
    C->>C: Receiver accepts data
    C->>C: Process pipeline
    C->>B: Export telemetry
    B-->>C: Export response
    C-->>App: OTLP response
~~~

A response from the Collector confirms protocol-level acceptance; it does not necessarily prove the final backend has stored and displayed every record. The Collector may buffer, retry, or report partial success depending on the pipeline and exporter.

## 5. Components in a Collector Configuration

A Collector configuration typically has the following main sections:

| Group | Role | Examples |
| --- | --- | --- |
| Receivers | Receive telemetry from sources | OTLP gRPC, OTLP HTTP, Jaeger, Prometheus |
| Processors | Process data in a pipeline | memory_limiter, batch, attributes, resource, filter, tail_sampling |
| Exporters | Send data to destinations | OTLP, OTLP/HTTP, debug, Prometheus |
| Connectors | Connect pipelines or generate telemetry streams from another pipeline | spanmetrics, servicegraph depending on distribution |
| Extensions | Supporting capabilities outside signal pipelines | health_check, pprof, zpages, authentication |
| Service pipelines | Connect receivers, processors, and exporters per signal | traces, metrics, logs |

Not every Collector distribution packages every component. Core, contrib, and vendor distributions may contain different sets of receivers/processors/exporters. Always verify that a component is present in the running binary before deploying a configuration.

## 6. Receiver: The Entry Point for Telemetry

Receivers define how the Collector receives data. The OTLP receiver is commonly used for OpenTelemetry SDK/Java Agent applications.

Example receiving both gRPC and HTTP:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

- gRPC typically uses port 4317.
- HTTP/protobuf typically uses port 4318.
- The application must select the protocol matching the receiver.
- Endpoint bind addresses and network policies determine which workloads can connect.

Binding `0.0.0.0` allows the receiver to listen on the container/host interfaces. In production environments, control exposure with private networks, firewalls, network policies, TLS, and appropriate authentication. Do not expose telemetry receivers publicly just for convenience.

## 7. Processor: Processing Before Export

Processors perform operations on telemetry after a receiver accepts it. A pipeline can contain multiple processors in configured order.

Common processors:

- **memory_limiter:** protects the Collector when memory approaches its limit.
- **batch:** groups data into batches before export.
- **resource:** adds, updates, or deletes Resource attributes.
- **attributes:** modifies span, metric, or log attributes according to configuration.
- **filter:** drops unnecessary data based on conditions.
- **tail_sampling:** selects traces after collecting spans over a waiting window.

A processor does not run automatically just because the component is declared at the top of the file. It must be referenced in the pipeline for the corresponding signal.

Processor order matters. For example, the memory limiter is usually placed early to protect resources; batching is usually placed after necessary filtering/enrichment steps. For tail sampling, ensure that spans belonging to the same trace reach the same Collector instance.

## 8. Exporter: Sending Telemetry to the Backend

An exporter is the component that forwards data out to a destination. The Collector can export to another OTLP backend, a Prometheus endpoint, or other systems supported by the distribution.

Example using the debug exporter in a development environment:

~~~yaml
exporters:
  debug:
    verbosity: basic
~~~

In production, replace the debug exporter with an actual exporter, for example:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false
~~~

This example only illustrates the endpoint and TLS. Production configurations must declare CA certificates, authentication, or client certificates as required by the backend. Do not put credentials directly in configuration files committed to a repository.

## 9. Service Pipelines Connect Components

Components are defined at the top level but only operate when attached to `service.pipelines`. Each signal has its own pipeline.

Example basic configuration:

~~~yaml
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
    limit_mib: 1024
  batch:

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
~~~

This configuration receives both OTLP/gRPC and OTLP/HTTP, then routes all three signals to the debug exporter. It is suitable for verifying the data path in a test environment. For actual deployments, choose appropriate exporters, TLS, authentication, resource limits, and pipeline processors.

If a signal has no pipeline, the Collector does not automatically forward that signal just because the receiver is declared. For example, with only a `traces` pipeline, metrics and logs sent to the receiver without corresponding pipelines will not be processed as expected.

## 10. Java/Spring Boot Applications Only Need to Export to the Collector

When using the Java Agent, the application can configure its OTLP endpoint to point to the Collector.

Example using HTTP/protobuf:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

Example using gRPC:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
~~~

The variables enabling exporters for each signal must match the Java Agent/SDK version and the pipelines the application actually uses. If the application does not emit logs using the OpenTelemetry Logs SDK or a corresponding logging bridge, setting the logs exporter will not automatically convert every logging framework into OTLP LogRecords.

With a shared HTTP endpoint, the exporter appends the per-signal path. If configuring separate endpoints for traces/metrics/logs, use full URLs with the corresponding paths such as `/v1/traces`, `/v1/metrics`, or `/v1/logs`.

## 11. Application Resource and the Collector Resource Processor

The application is usually the best place to set service identity because it knows its service name and version:

- `service.name`
- `service.version`
- `service.instance.id`
- `deployment.environment.name`

The Collector can add infrastructure metadata that the application does not know, such as cluster, namespace, node, or deployment region information, if the receiver/processor and environment can provide that data.

Do not rely on the Collector to accurately infer every service identity on its own. If multiple applications send telemetry through the same gateway, the Resource from the source must be sufficient to distinguish services and instances. Enrichment in the Collector should avoid overwriting trustworthy values with generic or incorrect data.

## 12. The Collector Does Not Automatically Create Traces for Requests

The Collector receives spans already created by the SDK/agent. It can transform attributes, drop spans, add metadata, or apply tail sampling; it does not directly observe Java methods to create business spans on its own.

Without the Java Agent, framework instrumentation, or code using the OpenTelemetry API, the Collector will not automatically know how a request flows through controllers, services, or databases.

Therefore, configuration is required on both sides:

- In the application: instrument, create Context, perform initial sampling, and export.
- In the Collector: receive, process, route, and export.

A healthy running Collector does not prove the application is instrumented properly. Similarly, spans created inside the JVM do not guarantee the Collector/backend is receiving the data.

## 13. Deploying the Collector as Sidecar, Agent, and Gateway

### Sidecar

The Collector runs alongside the application in the same Pod or task. The application sends telemetry to an internal address, typically localhost or the sidecar's service name.

Pros: short network path, configuration close to the workload, and isolation per application. Trade-offs: additional resource overhead per Pod and more Collector instances to manage.

### Node agent

One Collector runs on each node, receiving telemetry from applications on that node. This model reduces the number of Collectors compared to sidecars and makes it convenient to collect infrastructure metadata.

Routing and security must be configured so telemetry from different workloads is not mixed or sent to the wrong destination.

### Gateway

Multiple applications send telemetry to a pool of Collector gateways. The gateway performs centralized processing and exports to backends.

This model makes it easier to manage credentials and pipelines centrally, but requires scaling, load balancing, and redundancy to avoid becoming a bottleneck or single point of failure.

~~~mermaid
flowchart TD
    A[Application Pods] --> B[Node Collector agents]
    B --> C[Collector gateway pool]
    C --> D[Telemetry backends]
~~~

Multiple tiers can be combined, for example application → node agent → gateway → backend. Each tier must have clearly defined responsibilities to avoid unnecessary repeated batching, retries, transforms, or sampling.

## 14. Managing Separate Configuration and Lifecycle

The Collector has its own configuration file, environment variables, image/binary version, and lifecycle independent of the application. Changing Collector configuration may require a reload or restart depending on the deployment method and distribution capabilities.

When upgrading the Collector:

- Check whether components still exist and keep compatible configurations.
- Read the distribution's release notes.
- Validate the configuration before rollout.
- Deploy via canary or in batches.
- Monitor receiver errors, exporter failures, memory, and queues.
- Keep a rollback plan to a known-working configuration/binary.

Applications also have their own lifecycle. When the JVM shuts down, the SDK should flush/shutdown the exporter within the allotted timeout. The Collector needs enough time to receive the final batch and forward it. Do not assume stopping one side automatically guarantees the other side's data has been durably persisted.

## 15. What Happens If the Collector Stops Temporarily?

If the Collector is unavailable, the exporter inside the application may experience timeouts or connection errors. Batch processors and exporters usually have queues/retries according to configuration and implementation limits, but they do not guarantee infinite telemetry buffering.

Consequences can include:

- The SDK queue fills up and new spans are dropped.
- Export retries increase CPU/network pressure.
- Metrics collection or log export is interrupted.
- Collector restarts lose in-memory data if not handled durably.
- The backend receives no telemetry during the outage.

Operational mitigations:

- Set appropriate timeouts, queues, and retries on the SDK/exporter.
- Use Collector replicas or a gateway pool when HA is needed.
- Monitor receiver accepted/refused metrics and exporter send failures.
- Configure a persistent queue if supported by the exporter/distribution and durability is required.
- Ensure shutdown has a reasonable flush timeout.
- Design alerts for telemetry loss, not just application errors.

The Collector is an intermediary layer that reduces coupling, but by default it is not a durable message broker. Data durability guarantees depend on queues, storage extensions, exporters, and actual configuration.

## 16. Security Between the Application and the Collector

Telemetry may contain business data, identifiers, and error details. Connections from the application to the Collector must be secured according to the deployment model.

Points to consider:

- Use a private network or loopback when the Collector is on the same host/Pod.
- Use TLS when data traverses untrusted networks.
- Authenticate clients if the receiver is shared across multiple workloads.
- Restrict bind addresses and network policies.
- Do not put tokens or secrets into span/log attributes.
- Manage certificates and credentials via a secret manager.
- Enforce pipeline/exporter permissions to prevent sending telemetry to unintended backends.

If the Collector receives data from multiple tenants or service groups, determine how data isolation and routing are handled. Do not treat an OTLP receiver as an unauthenticated public endpoint.

## 17. Debugging When Telemetry Is Missing in the Backend

Investigate stage by stage to identify whether the issue is at the source, in transit, or in the Collector:

1. Confirm the Java Agent or SDK is actually creating spans/metrics/logs.
2. Check whether the sampler is dropping traces.
3. Check the exporter endpoint and protocol.
4. Confirm the application can resolve the Collector hostname.
5. Verify the receiver is listening on the correct port and bind interface.
6. Verify the Collector has a pipeline for that signal.
7. Check Collector internal logs/metrics for refused data or exporter errors.
8. Check the backend exporter, TLS, authentication, and endpoint.
9. Confirm the backend is storing and displaying data.
10. Check Resource attributes to locate the right service/instance.

If the Collector receives traces but no metrics, inspect the metrics pipeline and the application's metrics exporter configuration. If the Collector receives nothing, inspect the exporter, network, and receiver before modifying instrumentation code.

## 18. Common Configuration Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Application connection refused | Collector not running or receiver bound to wrong interface | Check process, endpoint, and port |
| HTTP 404 | Wrong OTLP HTTP path | Use `/v1/traces`, `/v1/metrics`, `/v1/logs` per signal |
| gRPC unavailable | Wrong protocol or proxy does not support HTTP/2 | Match exporter with receiver and verify HTTP/2 |
| Traces arrive but metrics/logs are missing | Missing signal exporter or pipeline | Check configuration per signal |
| Collector reports nonexistent component | Binary does not include that receiver/processor/exporter | Use the right distribution or replace with a supported component |
| Telemetry refused under high load | Memory limiter or queue/capacity hit limit | Size the Collector, scale, and review batching |
| Backend shows wrong service name | Missing or overwritten Resource | Check Resource at source and processors |
| Duplicate data | Multiple export paths or pipelines sending the same data | Define one clear ownership/export path |
| Data lost on Collector restart | Queue is in-memory only | Consider persistent queue and HA if needed |
| Collector running but no spans | Application not instrumented or sampler drops spans | Check agent/SDK and sampler at source |

## 19. Deployment Checklist

- [ ] Clearly distinguish the SDK/Java Agent inside the JVM from the separate Collector process.
- [ ] Application generates telemetry and exports to the correct Collector endpoint.
- [ ] Collector has a receiver with the right protocol and port.
- [ ] Every signal to be ingested has a service pipeline.
- [ ] Pipelines reference the correct receivers, processors, and exporters.
- [ ] Components are supported by the running Collector distribution.
- [ ] Service identity Resource is set at the source and not wrongly overwritten.
- [ ] Processors are ordered properly, with memory limiter considered early.
- [ ] Collector exporter has proper endpoint, TLS, and authentication.
- [ ] Sidecar/agent/gateway topology is chosen based on operational requirements.
- [ ] Capacity, queues, retries, and HA match the outage budget.
- [ ] Internal monitoring covers receivers, processors, exporters, and Collector resources.
- [ ] Shutdown/flush and upgrade/rollback plans are in place.
- [ ] End-to-end testing covers traces, metrics, and logs.

The OpenTelemetry SDK or Java Agent generates telemetry inside the JVM; the Collector is a separate process that receives and processes the exported data. This separation allows the application to retain instrumentation and business semantics, while the Collector manages centralized operational concerns such as batching, enrichment, filtering, sampling, and routing. When receivers, processors, exporters, and pipelines are clearly configured per signal, a Java/Spring Boot system can change backends and scale its telemetry infrastructure without pushing all transport responsibilities into every application.
