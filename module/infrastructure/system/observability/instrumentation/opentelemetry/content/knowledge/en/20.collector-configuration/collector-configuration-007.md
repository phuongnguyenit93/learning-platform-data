# Connectors Bridge Pipelines and Act as Both Receiver and Exporter

The OpenTelemetry Collector processes telemetry using separate pipelines for traces, metrics, and logs. A pipeline typically consists of a receiver ingesting data, processors manipulating data, and an exporter sending data to a destination. A **Connector** is a special component that links two pipelines: it receives telemetry from a source pipeline like an exporter, then emits data to a destination pipeline like a receiver.

Connectors allow building multi-stage processing flows without sending data out of the Collector and back in over the network. A connector can forward the same signal type between two pipelines or convert data from one signal into another, depending on the connector's function. For example, `forward` connects pipelines to forward data; `spanmetrics` ingests traces and generates aggregated metrics from spans.

## Where Do Connectors Sit in Pipelines?

In Collector configurations, connectors are declared at the top level under the `connectors` key, alongside `receivers`, `processors`, and `exporters`. When used, the same component ID is referenced in two places:

- In the source pipeline, the connector appears in the `exporters` list.
- In the destination pipeline, the connector appears in the `receivers` list.

```mermaid
flowchart LR
    A[Source receiver] --> B[Source processors]
    B --> C[Connector as exporter]
    C --> D[Connector as receiver]
    D --> E[Destination processors]
    E --> F[Destination exporter]
```

For example, a connector with ID `forward` can serve as an exporter of pipeline `traces/in` and as a receiver of pipeline `traces/out`. Connectors do not replace external receivers or exporters; they create an internal link inside the Collector.

## Declaring and Referencing a Connector

Minimal example using `forward` to join two traces pipelines:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  forward: {}

exporters:
  otlp/trace_backend:
    endpoint: trace-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces/in:
      receivers: [otlp]
      exporters: [forward]
    traces/out:
      receivers: [forward]
      exporters: [otlp/trace_backend]
```

The `traces/in` pipeline ingests OTLP from applications and sends data into the `forward` connector. The `traces/out` pipeline receives data from the same connector and exports it to the backend. The connector ID `forward` is declared once and referenced on both sides.

In real configurations, processors can be placed in one or both pipelines depending on the goal. Processors in the source pipeline run before the connector; processors in the destination pipeline run after the connector forwards data into that pipeline. This is useful when normalizing Resource/attributes before branching or applying per-branch policies.

## A Connector Can Feed a New Pipeline

Not all connectors merely forward data. Some connectors ingest one signal and generate a different signal. `spanmetrics` is a common example: it receives traces from a traces pipeline, aggregates span counts and durations, and emits metrics into a metrics pipeline.

```mermaid
flowchart TD
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[spanmetrics connector as exporter]
    C --> D[Metrics pipeline receives spanmetrics]
    D --> E[Batch processor]
    E --> F[Prometheus exporter]
    B --> G[Trace backend exporter]
```

This flow allows the Collector to send raw traces to a tracing backend while simultaneously generating aggregated metrics for Prometheus or another metrics backend to collect. Metrics derived from spans can be used to track request rates, errors, and latencies without querying full traces every time.

## Example: spanmetrics Connector

The following configuration illustrates the `spanmetrics` connector in a traces pipeline and a metrics pipeline:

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
  otlp/trace_backend:
    endpoint: trace-backend:4317
    tls:
      insecure: true
  prometheus:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [spanmetrics, otlp/trace_backend]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

In the `traces` pipeline, `spanmetrics` acts as an exporter. As the connector receives spans, it aggregates metric measurements and pushes them into the `metrics/spanmetrics` pipeline, where it acts as a receiver. At the same time, the `otlp/trace_backend` exporter sends raw traces to the tracing backend.

Additional dimensions should only contain attributes with bounded values that are useful for analysis. Attribute names must match actual span data and the Semantic Conventions emitted by instrumentation. If an attribute does not exist on spans, the corresponding dimension will not classify metrics as expected. Inspect actual span attribute names before configuring the connector.

## How Does a Connector Differ from a Processor?

Processors operate on data inside a single pipeline—such as batching, memory limiting, attributes, or filtering. A processor does not create another pipeline and is never referenced in receiver/exporter positions.

Connectors link pipelines and can perform conversions or aggregations while transferring data. Consequently, they hold two roles in configuration: exporter on the source side and receiver on the destination side.

| Component | Position in pipeline | Role |
| --- | --- | --- |
| Receiver | Start of pipeline | Receives telemetry from apps, agents, gateways, or connectors. |
| Processor | Between receiver and exporter | Transforms, filters, batches, or throttles data. |
| Exporter | End of pipeline | Sends telemetry to an external endpoint or another component. |
| Connector | End of source pipeline and start of destination pipeline | Receives data from source pipeline and emits data to destination pipeline. |

A connector can act as a bridge for the same signal type or convert traces into metrics, depending on the component. Do not configure a connector under `processors`; it has its own component type.

## Common Use Cases

| Connector | Input data | Output data | Purpose |
| --- | --- | --- | --- |
| `forward` | One signal from source pipeline | Same signal to destination pipeline | Split pipelines into processing stages or internal routing. |
| `spanmetrics` | Traces | Metrics | Generate request counts, duration histograms, and summary metrics from spans. |
| `servicegraph` | Traces | Metrics | Generate metrics describing relationships between services in a distributed system. |

Available connectors depend on the Collector distribution and deployed version. Several connectors reside in OpenTelemetry Collector Contrib or custom distributions, and are not necessarily present in Collector core. Before referencing a component, verify that the running distribution packages that connector and consult the documentation for the exact version.

## Splitting Processing with the `forward` Connector

`forward` is useful when splitting a pipeline into multiple stages. For example, the first pipeline ingests data and applies shared processors; the next pipeline runs specialized processing before export.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  forward: {}

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512
  batch: {}

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces/ingest:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [forward]
    traces/final:
      receivers: [forward]
      exporters: [debug]
```

This example uses the `debug` exporter to observe data in a test environment. The `traces/ingest` pipeline applies `memory_limiter` and `batch` before passing data through the connector. The `traces/final` pipeline receives data from the connector, can apply additional processors, and exports. If the same processor or operation is placed on both sides, clarify the purpose to avoid redundant work or added overhead.

## Branching Data and Avoiding Duplicate Exports

A pipeline can reference multiple exporters, including backend exporters and connectors. This creates two processing branches from the same input data. For example, traces can be sent to a tracing backend while also entering `spanmetrics` to produce metrics.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/trace_backend, spanmetrics]
```

In this example, both exporters receive the same data after the `traces` pipeline processors. If a connector's destination pipeline exports traces back to the exact same backend already fed by the source pipeline, data may be duplicated. Sketch the data flow before configuring and specify which signal type each branch is responsible for exporting.

When a connector receives data from multiple source pipelines, verify the component's state sharing, limits, and semantics. Do not assume every connector can be safely shared across multiple pipelines or tenants; check component docs and test under your deployment configuration.

## Naming Pipelines and Referencing Components

Pipelines are named using `signal[/name]`, such as `traces`, `traces/ingest`, `metrics/spanmetrics`, or `logs/archive`. Pipeline names distinguish streams of the same signal with different processing goals.

Component IDs take the form `type` or `type/name`, such as `otlp`, `otlp/trace_backend`, `prometheus`, and `spanmetrics`. Names used in `receivers`, `processors`, and `exporters` lists must match the declared components verbatim.

A connector can be referenced in multiple pipelines if supported by that component. However, avoid creating pipeline loops where data routes back into an upstream connector or pipeline and gets processed infinitely. Design one-way flows, name pipelines by function, and document the purpose of each branch.

## Configuring and Operating `spanmetrics` Safely

`spanmetrics` can generate many metric data points when combining dimensions. Adding route, method, status, service, and custom attributes can cause combinations to grow rapidly. Make sure to:

- Select only dimensions needed for dashboards or alerts.
- Use route templates instead of URLs containing dynamic IDs.
- Avoid user ID, request ID, trace ID, session ID, and cache keys.
- Pick histogram buckets aligned with target SLOs/latencies.
- Set a flush interval compatible with acceptable metric latency.
- Monitor data point counts and cardinality in the metrics backend.

`spanmetrics` aggregates from the spans that actually reach the connector. If traces were dropped by upstream sampling, the connector cannot derive metrics for spans that never reached the Collector. If complete request count/latency metrics are required, consider instrumenting metrics directly in the application or adjusting sampling and pipeline policies appropriately.

## Configuring Pipelines by Signal

The Collector processes traces, metrics, and logs in separate pipelines. A connector must support the declared source and destination signals. For instance, `spanmetrics` ingests traces and emits metrics, so it must appear in a `traces` pipeline as an exporter and in a `metrics` pipeline as a receiver.

Do not place a metric-producing connector into a `logs` pipeline or declare it as a `traces` receiver. Signal types at both ends must match the component's published capabilities. For connectors forwarding the same signal, both pipelines must use that same signal.

## Checking Connector Configuration

Before deploying, verify:

1. The Collector distribution includes the required connector.
2. Component configuration sits under the top-level `connectors` key.
3. The connector ID appears in `exporters` of the source pipeline.
4. The exact same connector ID appears in `receivers` of the destination pipeline.
5. Source/destination signals match the data types supported by the component.
6. The destination pipeline has appropriate processors and exporters to handle data emitted by the connector.
7. There are no loops or unintended duplicate export branches.
8. Attributes/dimensions and cardinality are controlled.

You can check the configuration using the validate mode of your Collector binary, for example:

```bash
otelcol-contrib validate --config=collector.yaml
```

Binary names and validate commands depend on the distribution. If your installation uses `otelcol` or a custom binary, use that binary's command and documentation. Validation only verifies that the parser/components accept the configuration; a smoke test is still required to confirm data actually flows through the connector.

## Testing Data Through a Connector

For `forward`, send a test trace to the OTLP receiver and confirm the trace appears at the destination pipeline's exporter. For `spanmetrics`, send several spans with service, span name, kind, status, and required attributes; after one flush interval, confirm metrics are emitted in the metrics pipeline.

In a test environment, use the `debug` exporter to observe data at each stage. If the source pipeline receives data but the destination pipeline does not, check component IDs, signal types, connector distribution availability, pipeline references, and Collector logs. If traces exist but metrics lack dimensions, inspect attribute names on spans and the `dimensions` config. If too many metric series appear, reduce dimensions and normalize values.

## Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Collector reports nonexistent connector | Distribution does not package the component or wrong component ID. | Use a distribution containing the connector and verify ID per docs. |
| Connector declared but no data flows | Not referenced in both pipelines or source pipeline receives no signal. | Place connector in source `exporters` and destination `receivers`. |
| Wrong signal in destination pipeline | Connector emits metrics but declared in a traces pipeline. | Match input/output signal types of the connector. |
| Data processed twice | Pipeline loop or duplicate export branch. | Sketch a unidirectional flow and audit all exporter/receiver references. |
| `spanmetrics` missing expected dimensions | Attribute missing or named differently from config. | Inspect actual spans and instrumentation Semantic Conventions. |
| Metric cardinality spikes rapidly | Too many dimensions or dynamic IDs included. | Reduce dimensions, normalize routes, and remove unique identifiers. |
| Valid config but backend has no data | Destination pipeline exporter or backend failing. | Use debug exporter in destination pipeline and inspect downstream export stage. |

## Design Principles

- Treat connectors as bridges between two pipelines: exporter at the source, receiver at the destination.
- Declare connectors under `connectors`, not `processors`.
- Use `forward` to split pipeline stages; use conversion connectors like `spanmetrics` when generating a new signal.
- Confirm the component is in the Collector distribution and matches the version.
- Place processors on the appropriate side according to desired processing order.
- Control dimensions, cardinality, and sensitive data when deriving metrics from traces.
- Avoid loops, duplicate sends, and assuming every connector supports every signal.
- Validate configurations and smoke-test real data on both source and destination pipelines.

Connectors let the OpenTelemetry Collector link pipelines cleanly and reusably. By referencing the same component as an exporter in a source pipeline and a receiver in a destination pipeline, the Collector can forward or convert telemetry directly inside the process. For Java/Spring Boot applications, `forward` can separate processing stages, and `spanmetrics` can turn traces into aggregated metrics. Always verify component availability per distribution, design loop-free flows, control cardinality, and test data on both sides of the connector.
