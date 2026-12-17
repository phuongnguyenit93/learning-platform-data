# Distinguishing the Jaeger Tracing Platform from the OpenTelemetry API, SDK, and Collector

## Purpose and Context

In a distributed system, a single user request typically traverses many components: an API gateway, business services, queues, workers, and databases. Logs from each component show what happened at a single point, whereas distributed tracing links those operations into a causally connected journey. With traces, operations teams can identify which service increased latency, which call failed, and where an error originated.

Jaeger is a backend platform for distributed tracing. Jaeger ingests traces, writes data to storage, provides a query API, and renders a UI to inspect traces, spans, and service relationships. Jaeger v2 uses the OpenTelemetry Collector framework as its pipeline runtime. However, that does not make Jaeger, the OpenTelemetry API, the OpenTelemetry SDK, and the OpenTelemetry Collector the same component.

This lesson focuses on the responsibility boundaries among these four components, how data travels from applications to Jaeger, and how to apply that knowledge when analyzing spans, configuring sampling, deploying on Kubernetes, or investigating missing traces.

## Four Components Solving Four Distinct Problems

| Component | Location and Primary Responsibility | Question the Component Answers |
|---|---|---|
| OpenTelemetry API | Instrumentation interface inside application code | How does the application create spans and propagate context? |
| OpenTelemetry SDK | API implementation running inside the application process | How are spans sampled, processed, and exported? |
| OpenTelemetry Collector | Process that receives, processes, and forwards telemetry | Where is data collected, transformed, routed, and sent? |
| Jaeger v2 | Tracing backend comprising an ingestion pipeline, storage, query API, and UI | Where is the trace stored, what path did it take, and which services were involved? |

### OpenTelemetry API: The Contract for Generating Telemetry

The OpenTelemetry API provides the types and operations that instrumentation libraries use to generate telemetry. For tracing, the key concepts include `TracerProvider`, `Tracer`, `Span`, `Context`, and propagators. Application code can create spans manually or rely on automatic instrumentation from frameworks and libraries.

The API is an abstraction layer. It defines how an application requests span creation, attaches attributes, records events, sets status, and propagates context. The API itself is not a network service, does not open OTLP ports, and does not write traces to a database. Without an SDK configured, the API can run with a default no-op implementation that records no data, or with an implementation supplied by the application.

For example, a piece of business code can create a span named `checkout.validate_cart`, attach the attribute `cart.item_count`, and end the span once cart validation finishes. The API gives that code a stable interface without tying it to Jaeger or a specific backend vendor.

### OpenTelemetry SDK: Implementing the API and Exporting Spans

The SDK is the language-specific implementation of the OpenTelemetry API. The SDK manages the lifecycle of tracers and spans, as well as resources, samplers, span processors, and exporters. Inside an application, the SDK is typically initialized once at process startup.

The SDK's main responsibilities include:

- Creating spans when application code or instrumentation calls the API.
- Attaching resource information such as `service.name`, service version, environment, and runtime metadata.
- Deciding whether to keep or drop spans according to the sampling policy.
- Passing spans through span processors, commonly `BatchSpanProcessor` to batch data before export.
- Sending data via an exporter, typically an OTLP exporter when integrating with a Collector or Jaeger v2.

The SDK runs inside the application process. Therefore, sampler settings, endpoints, credentials, and flush behavior on shutdown directly determine whether spans ever leave the process. When using a batch processor, the application must invoke shutdown/flush properly so pending spans are sent before the process exits.

### OpenTelemetry Collector: Intermediary Pipeline for Telemetry

The OpenTelemetry Collector is a standalone process that can run alongside applications, on every node, or as a gateway cluster. The Collector follows a pipeline architecture consisting of component types:

- **Receiver** ingests data from OTLP, Jaeger, Zipkin, or other supported protocols.
- **Processor** handles data after receipt—for example, limiting memory, batching, adding or deleting attributes, filtering spans, or tail sampling.
- **Exporter** sends data to a backend or next hop, such as Jaeger, another Collector, Kafka, or a telemetry service.
- **Connector** links pipelines together and can convert or derive new signals from incoming data.
- **Extension** adds operational capabilities such as health checks or supporting services.

The Collector can receive traces, metrics, and logs depending on the bundled and configured components. It is well suited when you need to normalize data, enrich Kubernetes metadata, mask sensitive attributes, route to multiple destinations, aggregate traffic, or perform tail sampling. The Collector does not instrument business code itself: if an application does not create spans or send data to the Collector, the Collector cannot reconstruct the full request path on its own.

### Jaeger v2: Tracing Backend and Pipeline Runtime

Jaeger provides capabilities specific to tracing:

- Ingesting spans from applications or another Collector.
- Writing traces to a storage backend.
- Providing a query API and Jaeger UI to search and view timelines, spans, tags, and relationships between services.
- Supporting deployment topologies such as all-in-one, collector, query, and ingester.
- Supporting sampling strategies, including remote sampling and tail sampling via the corresponding components.

An important architectural aspect of Jaeger v2 is that the Jaeger binary is built on the OpenTelemetry Collector framework. This distribution includes standard Collector components, selected components from `opentelemetry-collector-contrib`, and Jaeger-specific components. Notable Jaeger components include the `jaeger_storage` extension, `jaeger_storage_exporter`, and the `jaeger_query` extension.

`jaeger_storage` declares trace storage backends so other Jaeger components can share them. `jaeger_storage_exporter` writes spans from the pipeline to a declared backend. `jaeger_query` exposes the query API and Jaeger UI while referencing the configured storage. This organization explains why Jaeger v2 uses OpenTelemetry Collector-style configuration syntax while retaining Jaeger's specialized storage and querying capabilities.

Because Jaeger v2 is already a customized Collector distribution, a simple system can send OTLP directly to Jaeger. When shared telemetry processing for multiple backends or multiple signal types is needed, a standalone OpenTelemetry Collector can sit in front of Jaeger. Both layouts are valid; the choice depends on processing, scaling, security, and operational requirements.

## OTLP Is the Transport Protocol, Not One of the Four Components

The OpenTelemetry Protocol (OTLP) defines how telemetry is encoded and transmitted between SDKs, Collectors, and backends. OTLP supports transport over gRPC or HTTP. In common Jaeger v2 default configurations, the gRPC port is `4317` and the HTTP port is `4318`.

Distinguishing these concepts helps prevent misconfigurations:

- The API defines how application code creates spans.
- The SDK implements the API and manages exporting spans.
- OTLP is the protocol exporters and receivers use to exchange data.
- The Collector is the process hosting receivers, processors, and exporters.
- Jaeger is the tracing backend, and Jaeger v2 uses the Collector framework to execute pipelines.

When using OTLP/HTTP, the exporter sends traces to the OTLP traces endpoint, typically with the path `/v1/traces` when the endpoint is configured as a full URL. When using OTLP/gRPC, the client connects to the receiver's gRPC endpoint. Both sender and receiver must agree on the protocol and port pair; an open TCP port alone does not guarantee both sides speak the same protocol.

## Data Flow from Application to Jaeger

A common architecture can be depicted as follows:

```mermaid
flowchart LR
    APP[Application and instrumentation] --> API[OpenTelemetry API]
    API --> SDK[OpenTelemetry SDK]
    SDK -->|OTLP gRPC or HTTP| COL[Optional OpenTelemetry Collector]
    COL -->|OTLP| JREC[Jaeger v2 OTLP receiver]
    SDK -->|Direct OTLP if no standalone Collector| JREC
    JREC --> PROC[Pipeline processors]
    PROC --> EXP[Jaeger storage exporter]
    EXP --> STORE[(Trace storage)]
    STORE --> QUERY[Jaeger query API]
    QUERY --> UI[Jaeger UI]
```

The flow shows two entry options into Jaeger: applications send directly or through a standalone Collector. Do not configure both paths for the same spans without a clear reason, as that can duplicate data.

For example, a checkout request travels through `api-gateway`, `checkout-service`, `inventory-service`, and `payment-service`. The SDK in each process creates spans for handling inbound requests, calling other services, querying databases, or publishing messages. Context propagation carries `trace_id` and parent-child links across service boundaries. Jaeger receives spans sharing the same trace ID, stores them, and assembles them into one trace so operators can inspect the full processing time.

## Reading the Trace and Span Model

A **trace** represents the end-to-end journey of a distributed operation. A trace comprises multiple **spans**, each representing a unit of work with its own start time, end time, and context.

| Field | Meaning During Analysis |
|---|---|
| `trace_id` | Trace identifier; spans belonging to the same journey share the same trace ID. |
| `span_id` | Unique identifier of a span within a trace. |
| `parent_span_id` | Links a child span to its parent span; the root span has no parent. |
| `name` | Operation name; should be stable and convey business or technical meaning. |
| `start_time` and `end_time` | Determine duration and span placement on the timeline. |
| `kind` | Distinguishes `CLIENT`, `SERVER`, `INTERNAL`, `PRODUCER`, and `CONSUMER`. |
| `attributes` | Key-value pairs describing the request, service, resource, or outcome. |
| `events` | Timestamped occurrences within a span's lifecycle. |
| `status` | Outcome of the operation, typically `Unset`, `Ok`, or `Error`. |
| `links` | Links to other spans when relationships do not fit a simple parent-child tree. |

`Resource` describes the entity emitting telemetry, such as `service.name=payment-service`, `service.version=2.4.1`, `deployment.environment.name=production`, or Kubernetes attributes. The Resource is normally attached to spans emitted by the same process. The `service.name` field is especially important because Jaeger uses it to group data by service and let users filter traces.

`CLIENT` and `SERVER` spans typically represent the two ends of a synchronous call between services. `PRODUCER` and `CONSUMER` spans typically represent asynchronous work via a message broker. `INTERNAL` spans represent work within a single process. When analyzing, examine span kinds along with context relationships to accurately interpret network wait times, processing time, and queue latency.

### Example: Reading a Trace

Suppose a checkout trace has the following structure:

```text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
|
+-- api-gateway       SERVER   0 ms -------------------------- 420 ms
    |
    +-- checkout       SERVER      15 ms ---------------- 390 ms
        |
        +-- inventory CLIENT       40 ms ---- 95 ms
        |   +-- inventory SERVER   48 ms --- 88 ms
        |
        +-- payment    CLIENT      110 ms ---------------- 350 ms
            +-- payment SERVER     118 ms --------------- 342 ms
                +-- db query      CLIENT  160 ms -- 310 ms
```

If `payment` takes longer than the remaining services, inspect child spans to determine whether time was spent in network calls, internal `payment-service` processing, or database queries. Do not draw conclusions from the parent span's total duration alone: parent duration includes time waiting for child spans as well as uninstrumented code segments.

## Sampling: Deciding Which Traces Are Retained

Sampling controls how many traces are recorded and the resulting cost across applications, Collectors, network, and storage. There are two primary ways decisions are made.

### Head-Based Sampling

Head-based sampling decides immediately when a trace begins, usually inside the SDK. For example, a sampler may keep a small fraction of traces probabilistically or honor the parent span's decision. The advantage is reducing work right at the application and cutting transmitted data volume. The drawback is that the decision happens before knowing whether the trace will fail or exhibit abnormal latency. If a trace is dropped at the SDK, its spans are typically not exported to the backend.

### Tail-Based Sampling

Tail-based sampling decides after the Collector has received the trace's spans. Policies can prioritize traces with error spans, long durations, or those belonging to services requiring close inspection. This is useful for capturing anomalies that head sampling might discard.

Tail sampling must hold spans in memory for a waiting window until the trace is complete. Consequently, the pipeline must ensure spans of the same trace route to the same sampler instance; multi-Collector deployments generally require `trace_id`-based distribution. This consumes extra memory, increases decision latency, and requires careful sizing. If the Collector receives incomplete spans due to network or configuration issues, tail sampling decisions are also made on an incomplete trace.

### Remote and Adaptive Sampling in Jaeger

Remote sampling lets SDKs fetch centralized sampling configurations from the Jaeger backend. This allows operations teams to manage rates or policies by service and endpoint without changing individual application configurations. Jaeger v2 includes the `remote_sampling` extension to serve this API; strategies can be read from a file or driven by adaptive sampling.

Adaptive sampling observes trace traffic and calculates sampling probabilities per service or endpoint to target a desired throughput. It is a volume-control tool, not a substitute for proper instrumentation or a guarantee that every error is retained. When choosing sampling, evaluate investigation goals, storage budgets, system load, and sample loss tolerance.

## Storage, Querying, and Scalability

Jaeger separates the write path from the read path. The collector receives spans and writes them to storage; the query service reads storage to power the API and UI. When scaling is required, collector and query roles can be split to scale ingestion or query capacity independently. Jaeger also supports placing Kafka in the middle: collectors write spans to Kafka, and ingesters read from Kafka and write to storage. Kafka acts as a durable queue that absorbs traffic spikes and decouples ingest time from storage write time.

All-in-one is convenient for learning and testing. Its default configuration uses in-memory storage, so data is lost when the process restarts and is unsuitable for production trace retention. Production environments require persistent storage, retention policies, enough capacity for peak traffic, and proper backup/recovery mechanisms. Common distributed backends include Elasticsearch, OpenSearch, and Cassandra; check the documentation of the deployed Jaeger version to confirm supported backends, write modes, and limitations.

An important detail when designing data durability is when the pipeline acknowledges receipt of a span. The standard `batch` processor can return success as soon as it hands a batch off to background processing, before storage finishes writing. Similarly, the queue in `jaeger_storage_exporter` without `wait_for_result` enabled can acknowledge as soon as the batch is queued. If the pipeline must propagate storage write errors back to the sender, design for acknowledgment after write completion: configure the exporter queue with `wait_for_result: true` and do not use the standard `batch` processor in that write path. Queue-internal batching can be used instead per Jaeger's durability guidance. Thoroughly verify backend configuration and behavior before claiming zero trace loss guarantees.

## Minimal Jaeger v2 Configuration Example

The example below illustrates a pipeline structure receiving OTLP, batching, and writing traces to in-memory storage. This is a learning configuration; data in memory does not survive process termination.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

exporters:
  jaeger_storage_exporter:
    trace_storage: dev_memory

extensions:
  jaeger_storage:
    backends:
      dev_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: dev_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Jaeger v2 reads OpenTelemetry Collector-style YAML configuration via the `--config` parameter. In the example, the OTLP receiver accepts traces over gRPC or HTTP; the traces pipeline passes data through `batch`; and the exporter writes to the `dev_memory` backend. `jaeger_query` uses the same backend name to serve queries and the UI. Backend names in the exporter and query must match the name declared in `jaeger_storage`.

You can run the all-in-one build to try the UI and send traces to the two OTLP ports:

```bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
```

Open `http://localhost:16686` to access the Jaeger UI. The all-in-one configuration packages collector, query, and ephemeral storage in one process. When running a custom YAML configuration, mount the file into the container and pass the path using `--config /path/to/config.yaml`. Do not use this in-memory example as a production configuration.

## Deploying Jaeger v2 on Kubernetes

On Kubernetes, define data flow, workload roles, and storage placement clearly before creating Deployments or Services.

1. **Applications:** configure the SDK with `service.name`, OTLP endpoint, protocol, TLS if needed, and sampling policy. Use consistent propagators across services so trace context flows through HTTP or message brokers.
2. **Optional Collector:** deploy OpenTelemetry Collector as a DaemonSet/agent when collecting node or pod metadata close to workloads; use a gateway Deployment when centralized processing, routing, tail sampling, or multi-backend fan-out is needed.
3. **Jaeger v2:** deploy all-in-one for test environments; for production, consider separating collector and query, or using the Kafka/ingester model when traffic and durability requirements call for it.
4. **Storage:** place persistent backends outside the Jaeger Pod lifecycle, configure credentials via Secrets, and configure network policies, retention, and capacity. In-memory storage is only suitable for short-term testing.
5. **Networking:** expose OTLP gRPC `4317` or OTLP HTTP `4318` to workloads sending traces; restrict UI/query access according to internal policies. Do not expose ingest or query ports to the public Internet unless required by architecture.
6. **Operations:** configure readiness/liveness/startup probes, resource requests/limits, load-based autoscaling, and Collector/Jaeger logs and metrics. Monitor queues, export errors, storage capacity, and write latency.

Jaeger v2 can be managed on Kubernetes using the OpenTelemetry Operator or the Jaeger v2 Helm chart. Check the Operator/chart version and support status at deployment time; charts on development branches may change. For workloads requiring independent scaling, separating collector and query allows write and read paths to scale according to their own load profiles.

A reference deployment diagram:

```mermaid
flowchart TB
    subgraph K8S[Kubernetes cluster]
        subgraph APPNS[Application namespace]
            SVC1[checkout Pod + OTel SDK]
            SVC2[payment Pod + OTel SDK]
        end
        subgraph OBSNS[Observability namespace]
            AGENT[OTel Collector DaemonSet]
            GW[OTel Collector gateway]
            JCOL[Jaeger v2 collector]
            JQUERY[Jaeger v2 query + UI]
        end
    end
    SVC1 --> AGENT
    SVC2 --> AGENT
    AGENT --> GW
    GW --> JCOL
    JCOL --> DB[(Persistent trace storage)]
    JQUERY --> DB
```

This illustrates an architecture requiring dedicated Collectors. For smaller systems, applications can send OTLP directly to Jaeger v2 and omit the standalone Collector layers. When tail sampling is enabled, ensure spans of the same trace are grouped to the right sampler instance or shard before making decisions.

## Analyzing Service Relationships and Finding Causes of Slowness

The Jaeger UI lets you search traces by service, operation, time, tags, or status. When opening a trace, read from the root span down to child spans, compare durations, and identify wait gaps. When viewing service relationships, verify `service.name`, span kind, and context propagation to be certain both ends of a call are properly linked.

An analysis workflow can proceed as follows:

1. Select a trace with high latency or a span with `Error` status.
2. Identify the root span, originating service, and total request duration.
3. Find child spans with long durations or unusual gaps; drill deeper to distinguish processing time, network calls, and storage queries.
4. Correlate `CLIENT` spans with their matching `SERVER` spans. If only one side is visible, check context propagation, sampling, and exporting in the other service.
5. Inspect attributes, events, status, and exception events to find specific errors; avoid writing tokens, personally identifiable information, or sensitive data into span attributes.
6. Compare multiple traces of the same operation to determine whether the issue is systemic or isolated to a single request.

The service dependency graph shows which services communicate with one another and helps locate critical dependencies. If Service Performance Monitoring (SPM) is needed, configure the span metrics generation path and a corresponding metrics backend; having trace storage alone does not automatically provide full performance metric charts.

## Diagnosing Missing Traces or Spans

A trace missing from Jaeger can occur because spans were never created, were dropped by sampling, failed to export, were blocked in transit, were dropped by the pipeline, or failed to write to storage. Inspect sequentially from the emission source to the query side.

| Symptom | What to Check | Remediation |
|---|---|---|
| No traces from a service | Whether SDK is initialized, `service.name`, sampler, OTLP endpoint, shutdown/flush | Confirm SDK/exporter is running; send a controlled test trace and inspect application logs. |
| Only partial services appear in the trace | Propagator, `traceparent` header, parent span ID, per-service samplers | Standardize W3C Trace Context or chosen propagator; verify context propagation across HTTP and message brokers. |
| Collector receives no data | DNS/Service, port, gRPC vs. HTTP, TLS/mTLS, whether receiver is enabled in pipeline | Verify endpoint and protocol on both ends; inspect receiver logs and received-data metrics. |
| Collector receives data but Jaeger has no spans | Filter/tail sampling processors, destination exporter, full queues, retry errors, or backend write rejections | Check pipeline config, export logs, back-pressure, and storage health. |
| Trace appears but randomly misses spans | Head sampling, tail sampling timeout, wrong trace shard routing, memory limits, or export errors | Check sampling decisions and trace-ID routing; inspect dropped spans and queue errors. |
| Spans have confusing timestamps or ordering | Clock drift across nodes, wrong parent-child links, or lost context | Synchronize system clocks; inspect clock skew adjustment and span relationships. |
| Trace not found despite successful ingestion | Search time range, service/tag filters, retention, or query pointing to wrong storage | Widen time range, confirm `service.name`, check retention and which backend query reads from. |

A practical investigation workflow:

1. Issue a test request with a searchable identifier; record the timestamp and trace ID if the client exposes it.
2. Confirm the span is created in the application and not dropped by the SDK's sampling policy.
3. Check receiver logs or metrics to verify whether Collector/Jaeger receives OTLP requests.
4. Check each processor for filter rules, tail sampling decisions, memory limiters, or batching affecting data.
5. Check the exporter and storage: connection errors, queue overflow, retries, write rejections, disk/capacity, and retention.
6. Verify query/UI is reading the right storage and using the right time range, service, and operation.

Do not fix missing spans by turning off all sampling or increasing memory indefinitely. First locate the layer dropping spans, then adjust the appropriate policy or capacity and re-verify with a test trace.

## Common Architectural Decisions

| Requirement | Component That Should Handle It |
|---|---|
| Instrument application code in a backend-agnostic way | OpenTelemetry API and instrumentation libraries |
| Choose sampler, batch spans, and export from the application process | OpenTelemetry SDK |
| Receive multiple protocols, enrich metadata, filter, or route telemetry | OpenTelemetry Collector |
| Store traces, search, and view timelines/service dependencies | Jaeger v2 with a storage backend |
| Centralize processing before storing traces, target multiple backends, or handle multiple signal types | Standalone Collector in front of Jaeger v2 |
| Quickly evaluate a tracing backend | Jaeger v2 all-in-one with in-memory storage |
| Operate production at high traffic | Jaeger v2 with persistent storage; consider separating roles and adding Kafka per load/durability needs |

There is no mandatory requirement to run a separate OpenTelemetry Collector in front of Jaeger v2. Add that layer when intermediate processing, telemetry governance policies, or pipeline reuse is needed. Conversely, do not treat the Jaeger UI as an instrumentation tool: if spans or context are missing from applications, the backend cannot reconstruct information that was never emitted.

## Key Takeaways When Working with Jaeger v2

- The OpenTelemetry API and SDK reside inside the application; the Collector is a telemetry processing process; Jaeger is the tracing backend.
- OTLP is the transport protocol between components, commonly using gRPC `4317` or HTTP `4318`.
- Jaeger v2 uses the OpenTelemetry Collector framework and pipeline structure while adding Jaeger storage extensions/exporters and the query extension.
- Spans only assemble into a complete trace when trace context propagates accurately across services and necessary spans are retained.
- Head sampling reduces data right from the SDK; tail sampling decides after receiving spans and requires gathering spans of the same trace.
- All-in-one with in-memory storage is suited for learning; production requires persistent storage, capacity, retention, and appropriate durability configuration.
- When investigating missing traces, check in order: instrumentation/SDK, context propagation, transport, Collector pipeline, exporter/storage, then query/UI.

## References

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): collector/query/ingester roles, architectural choices, and Jaeger v2 components.
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML structure, `jaeger_storage`, `jaeger_query`, and `jaeger_storage_exporter`.
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head sampling, tail sampling, and remote sampling.
- [Jaeger v2 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): trace storage backends and retention.
- [Jaeger v2 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/): deploying via the OpenTelemetry Operator or Helm chart.
- [Jaeger v2 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): pipeline acknowledgment behavior, exporter queues, and designing a durable write path.
- [OpenTelemetry Collector – Architecture](https://opentelemetry.io/docs/collector/architecture/): receivers, processors, exporters, and pipelines.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, and context propagation model.
- [OTLP Specification](https://opentelemetry.io/docs/specs/otlp/): telemetry exchange protocol over gRPC and HTTP.
