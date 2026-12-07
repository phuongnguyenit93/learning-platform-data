# Distinguishing Receivers, Processors, and Connectors When Building Data Flows

The OpenTelemetry Collector ingests, processes, and forwards traces, metrics, and logs. A pipeline describes the path of a single signal type through components: a **receiver** ingests data, a **processor** processes data in configured order, and an **exporter** sends data to a destination. A **connector** is a special component that can link two pipelines: it exports data from a source pipeline and receives data in a destination pipeline. Some connectors simply forward data; others aggregate or convert signals.

When deploying OpenTelemetry for Java/Spring Boot, applications typically send OTLP to the Collector. The Collector can then filter or normalize data, fan out to multiple backends, or generate metrics from traces. Understanding the exact role of each component helps keep pipeline configurations clear, avoid duplicate data delivery, and pinpoint where to troubleshoot when telemetry fails to reach a backend.

## Four roles in a pipeline

| Component | Position | Responsibility | Examples |
| --- | --- | --- | --- |
| Receiver | Start of pipeline | Receives telemetry from applications, agents, gateways, or a connector. | `otlp`, `jaeger`, `prometheus` |
| Processor | Middle of pipeline | Transforms, filters, enriches, samples, limits resources, or batches data. | `memory_limiter`, `attributes`, `batch`, `filter` |
| Exporter | End of pipeline | Sends telemetry to a backend or another system. | `otlp`, `otlphttp`, `prometheus`, `debug` |
| Connector | End of source pipeline and start of destination pipeline | Receives data from one pipeline and emits data to another pipeline, either of the same or a different signal. | `forward`, `spanmetrics`, `servicegraph` |

A basic pipeline looks like:

```text
Receiver -> Processor(s) -> Exporter(s)
```

If a pipeline includes a connector, the connector appears at the end of the source pipeline and simultaneously acts as a receiver at the start of the destination pipeline:

```text
Source pipeline                        Destination pipeline
Receiver -> Processor -> Connector  ->  Connector -> Processor -> Exporter
                           exporter       receiver
```

A connector is not a processor. It creates a boundary between two pipelines and allows the Collector to forward or generate new signals depending on the component's function.

## Receiver: where data enters the Collector

A receiver ingests telemetry from a specific protocol or data source. For Java/Spring Boot applications, an OTLP receiver typically receives traces, metrics, and logs sent from the SDK or Java Agent. A receiver can support push, pull, or a custom collection mechanism depending on the component type.

Example declaration of an OTLP receiver accepting gRPC and HTTP:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

The application configures its endpoint and protocol to match the open receiver. If a Java exporter uses OTLP/gRPC, the endpoint typically points to the gRPC port; if it uses OTLP/HTTP, the endpoint must point to the HTTP port and the appropriate signal path.

Declaring a receiver under `receivers` is not enough for the Collector to use it. The receiver must be referenced in `service.pipelines` for the corresponding signal. If a receiver is not included in a running pipeline, it does not participate in the data flow.

## Processor: processing data in a pipeline

A processor performs operations on telemetry after the receiver ingests it and before the exporter sends it out. The order of processors in the configuration list is the processing order. Therefore, processor placement can affect the outcome.

Commonly used processors:

- `memory_limiter`: controls memory pressure and creates backpressure when the Collector is overloaded.
- `attributes`: adds, updates, hashes, or deletes attributes.
- `resource`: modifies Resource attributes such as service or environment information.
- `filter`: drops unnecessary telemetry based on conditions.
- `batch`: batches data before export to reduce the number of outbound requests.
- `transform`: transforms telemetry using supported transformation statements.
- `tail_sampling`: decides whether to keep a trace based on information collected at the end of the flow.

Example pipeline placing memory limiter before the attributes processor and batch:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  attributes/remove_sensitive:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 1024
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/remove_sensitive, batch]
      exporters: [otlp/traces]
```

In this example, the Collector checks memory pressure first, removes the sensitive attribute, and then batches. If `batch` is placed before `memory_limiter`, batching may hold additional data in memory before the limiter inspects it. A processor only takes effect when referenced in a pipeline; declaring it under `processors` does not activate it automatically.

## Exporter: sending data to a destination

An exporter sends telemetry out of the pipeline to a backend or another receiving system. One exporter typically represents one destination and one protocol. For example, `otlp` can send to a tracing/observability backend over gRPC; `otlphttp` can send over HTTP; `debug` helps inspect data in development environments.

```yaml
exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  debug:
    verbosity: basic
```

`tls.insecure: true` is only for unencrypted test environments. Production requires proper TLS, authentication, and certificate management. Component names can take the form `type/name`; `otlp/traces` is the full component ID referenced in the pipeline.

A pipeline can have multiple exporters to fan out data to multiple destinations. Each exporter in the list receives data that has passed through the processors of that pipeline. Fan-out is not conditional routing: if you need to send different subsets of data to different destinations, you need appropriate filters/routing or pipelines. Configuring multiple exporters to send the same data to the same backends can cause duplicate data and increase costs.

## Connector: linking a source pipeline to a destination pipeline

A connector is declared under the top-level `connectors` key. In the source pipeline, the connector is placed in the `exporters` list. In the destination pipeline, the same component ID is placed in the `receivers` list.

```yaml
connectors:
  forward: {}

service:
  pipelines:
    traces/in:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [forward]
    traces/out:
      receivers: [forward]
      processors: [batch]
      exporters: [otlp/traces]
```

Here `forward` receives traces from pipeline `traces/in` as an exporter, then emits them to pipeline `traces/out` as a receiver. `forward` forwards data of the same signal; it does not generate metrics or modify span contents on its own.

Some connectors can convert or aggregate signals. For example, `spanmetrics` receives spans from a traces pipeline and generates metrics in a metrics pipeline. Thus the connector acts as both an exporter in the traces pipeline and a receiver in the metrics pipeline.

## Pipelines are defined by signal

The Collector typically has separate pipelines for each signal: `traces`, `metrics`, and `logs`. You can declare multiple pipelines of the same signal with name suffixes to distinguish processing flows, such as `traces/ingest`, `traces/archive`, or `metrics/spanmetrics`.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/logs]
```

The example above creates three separate pipelines while sharing the OTLP receiver type. Each pipeline declares processors and exporters suited to its signal. Traces, metrics, and logs have different cadences, sizes, and processing requirements; you should not assume an optimal configuration for one signal is optimal for the other two.

## Reading component IDs and references

A component ID has the form `type` or `type/name`. Examples:

| Component ID | Type | Meaning |
| --- | --- | --- |
| `otlp` | Receiver | OTLP receiver with no additional name. |
| `otlp/traces` | Exporter | Named OTLP exporter configured to send traces. |
| `otlp/metrics` | Exporter | Another OTLP exporter configured for metrics. |
| `attributes/remove_sensitive` | Processor | Attributes processor with a custom configuration. |
| `spanmetrics` | Connector | Connector that aggregates metrics from spans. |

When referenced in `service.pipelines`, the ID must match the declared component exactly and must be placed in the right role group. For instance, you cannot place `memory_limiter` in the `exporters` list or place `otlp/traces` in `receivers` if that component was declared as an exporter.

## Complete example: OTLP application, processing, and exporting traces

The following example illustrates all three roles—receiver, processor, and exporter—in a traces pipeline:

```yaml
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
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]
```

The data flow is: the Java application sends OTLP to the receiver; the memory limiter checks memory; batch aggregates spans; the OTLP exporter sends batches to the tracing backend. If the Collector lacks a properly referenced receiver, exporter, or pipeline, the declared component may remain inactive.

## Example: converting traces to metrics with the spanmetrics connector

When you want to generate request rate and latency metrics from spans, you can use the `spanmetrics` connector if the running Collector distribution includes it:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets: [2ms, 6ms, 10ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.response.status_code
    metrics_flush_interval: 15s

processors:
  batch: {}

exporters:
  otlp/traces:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  otlp/metrics:
    endpoint: metrics-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [spanmetrics, otlp/traces]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
```

In the traces pipeline, both `spanmetrics` and `otlp/traces` are exporters. Thus, spans are simultaneously sent to the tracing backend and fed into the connector to aggregate metrics. The `metrics/spanmetrics` pipeline receives the data emitted by the connector and sends it to the metrics backend.

Dimensions must match actual attributes on spans. Only select useful dimensions with reasonable value domains; route templates are usually safer than URL paths containing dynamic IDs. If traces are already dropped by sampling before reaching the Collector, spanmetrics cannot generate metrics from spans that were never sent. For metrics requiring completeness, consider instrumenting metrics directly in the application or adjusting the sampling policy.

## Processing order and pipeline boundaries

The declaration order in `processors` determines the data processing order within a pipeline. A connector at the end of a source pipeline receives data after that pipeline's processors. When the connector emits data to the destination pipeline, the data continues through the destination pipeline's processors before reaching the final exporter.

Example:

```text
OTLP receiver
    |
    v
memory_limiter
    |
    v
attributes processor
    |
    v
spanmetrics connector (traces exporter)
    |
    v
spanmetrics connector (metrics receiver)
    |
    v
batch processor
    |
    v
OTLP metrics exporter
```

A processor in the source pipeline does not automatically run again in the destination pipeline. If you want to process data after the connector generates a new signal, you must declare processors in the destination pipeline. Conversely, a processor in the destination pipeline cannot modify data already sent directly to another exporter in the source pipeline.

## Fan-out, multiple pipelines, and avoiding duplicate data

You can configure a pipeline with multiple exporters to send the same data to multiple destinations. You can also use a connector to pass data to another pipeline for separate processing. Distinguish between the two goals:

- **Fan-out:** sending the same data to multiple exporters.
- **Chained/converting pipelines:** a connector emits data to a destination pipeline for further processing or signal conversion.

Do not configure loops between source and destination pipelines. For example, pipeline A sending to a connector, and pipeline B receiving from that connector and then sending back to the same connector or back to A can cause repeated processing or an invalid configuration. Draw a unidirectional flow diagram and verify all references before deployment.

If multiple branches export traces to the same backend, the backend may receive duplicate spans. If multiple pipelines receive from the same receiver, check the receiver's semantics and how the Collector instantiates pipelines in your version. Do not assume that declaring the same receiver ID in multiple places always creates independent connections.

## Choosing processors and connectors by goal

| Need | Suitable component | Reason |
| --- | --- | --- |
| Limit memory before heavy processing | `memory_limiter` processor | Protects the Collector and creates backpressure. |
| Normalize or delete attributes | `attributes` / `resource` processor | Modifies data within the current pipeline. |
| Drop unwanted spans/logs | `filter` processor | Filters data before export. |
| Batch data | `batch` processor | Reduces the number of exports. |
| Forward to another pipeline | `forward` connector | Links pipelines of the same signal. |
| Generate metrics from traces | `spanmetrics` connector | Converts spans into aggregated metrics. |
| Generate service-to-service relationship metrics | `servicegraph` connector | Aggregates client/server relationships from traces. |

The list of available components depends on the Collector distribution and version. Some connectors/processors live in Contrib or custom distributions and are not necessarily present in the core binary. Always verify that a component is packaged in your deployment binary and read the configuration docs for the exact version.

## Validating configuration and actual data

Before deployment, verify the following points:

1. Components are declared in the correct `receivers`, `processors`, `exporters`, or `connectors` section.
2. Components are referenced in `service.pipelines` under the right signal.
3. Processor order reflects the desired processing order.
4. Connectors are listed in `exporters` of the source pipeline and `receivers` of the destination pipeline.
5. The signals a connector consumes and produces match both pipelines.
6. There are no loops or unintended duplicate export branches.
7. Exporter endpoint, TLS, authentication, and protocol are correct.
8. Attributes/dimensions do not increase cardinality or expose sensitive data.

You can use the validate command of the deployed Collector distribution, for example:

```bash
otelcol-contrib validate --config=collector.yaml
```

Binary names and command syntax may differ in core or custom distributions. Validate only checks whether the parser/components accept the configuration; you still need to run a smoke test to confirm data actually flows through each pipeline.

In a test environment, use a debug exporter in the destination pipeline to observe data after processors/connectors. Send a Java/Spring Boot request that creates a server span and calls a database or HTTP client, then inspect the traces at the Collector. If using spanmetrics, wait at least one flush interval and confirm metrics appear in the metrics pipeline. If data enters the source pipeline but does not exit the destination pipeline, check the connector ID and both exporter/receiver references.

## Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Component declared but inactive | Not referenced in `service.pipelines`. | Add the exact component ID to the corresponding pipeline. |
| Collector reports component does not exist | Binary does not include the component or wrong ID. | Use a distribution that includes the component and check exact naming. |
| Processor does not modify data | Processor not added to pipeline or placed in wrong order. | Check the `processors` list and its position in the pipeline. |
| Connector does not transfer data | Missing one side of the reference: source exporter or destination receiver. | Use the same connector ID in both pipelines. |
| Connector receives traces but metrics pipeline is empty | Connector does not emit metrics or destination pipeline has wrong signal. | Check the connector type and metrics pipeline declaration. |
| Metrics from spanmetrics have high cardinality | Dimensions contain dynamic IDs/routes or too many attributes. | Reduce dimensions and normalize routes. |
| Backend receives duplicate data | Multiple branches export the same data or pipeline loop. | Review fan-out, connectors, and exporter references. |
| Validate succeeds but backend is empty | Destination exporter, endpoint, or network issue. | Use a debug exporter and inspect the final hop. |

## Principles for building maintainable pipelines

- Identify the signal and data source before choosing components.
- Use receivers to ingest, processors to process in order, and exporters to send externally.
- Use connectors when you need to link two pipelines or convert/aggregate signals.
- Place `memory_limiter` early in the pipeline and `batch` near the exporter as needed.
- Create separate pipelines for traces, metrics, and logs when processing policies differ.
- Use clear, consistent component IDs and reference them in the right roles.
- Control fan-out, avoid loops, and prevent duplicate exports.
- Verify component availability for your Collector distribution/version.
- Validate configuration, then smoke-test data at both input and output.

Receivers, processors, and connectors solve three distinct parts of a telemetry flow: ingesting data, processing data, and linking pipelines. Exporters send data to external destinations, while connectors act as an exporter in the source pipeline and a receiver in the destination pipeline. For Java/Spring Boot, configuring an OTLP receiver, required processors, and a backend exporter forms the basic path; when you need to split stages or generate metrics from traces, connectors bridge pipelines while keeping the data flow clear and verifiable.
