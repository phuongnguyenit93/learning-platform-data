# Core Capabilities: Search, Trace View, Dependency Analysis, and Service Performance Monitoring

Jaeger is an open-source platform for collecting, storing, querying, and visualizing distributed trace data. In Jaeger v2, telemetry ingestion and processing are built on the OpenTelemetry Collector. Applications can send traces via OTLP; Jaeger's pipeline receives spans, processes them according to configuration, and forwards them to a storage backend. The Query component reads data from the backend and provides an interface for operators to search and analyze traces, view service relationships, and monitor performance.

The four most commonly used capabilities are:

1. **Trace search:** narrow down requests by time, service, operation, attributes, or duration.
2. **Trace viewing and analysis:** follow spans along a timeline, locate errors, and pinpoint slow stages.
3. **Dependency analysis:** see which service calls which to understand system structure and impact scope.
4. **Service Performance Monitoring:** aggregate request rate, error rate, and latency to identify where to investigate.

These capabilities complement one another. The monitoring view flags abnormal services; the dependency graph provides context on related components; Search locates noteworthy traces; trace view drills down to specific spans. What each feature displays depends on Jaeger v2 configuration, backend type, and the instrumentation data sent by applications.

## 1. Jaeger's Position in the Observability Flow

A typical Jaeger v2 deployment has the following data flow:

```text
Application
  OpenTelemetry SDK / instrumentation
              |
              | OTLP
              v
Jaeger v2 - Collector pipeline
  Receiver -> Processor -> Exporter
              |
              v
       Trace storage backend
              |
              v
       Jaeger Query service
              |
              v
           Jaeger UI
   Search | Trace | Dependencies | Monitor
```

The Collector pipeline can receive traces via OTLP/gRPC or OTLP/HTTP, then run processors such as batch or memory limiter before exporting data. Depending on deployment goals, Jaeger can run as a single process combining multiple roles or separate collector, query, and ingester components. Crucially, the write pipeline and Query must use the same logical backend; if they point to different data stores, the UI may find no traces even though the collector received data.

Jaeger focuses on traces. Logs and metrics are still typically collected, stored, and analyzed by their respective systems. By linking traces with logs or metrics via trace ID, service name, and timestamp, operators can move faster from an abnormal symptom to detailed evidence.

## 2. Searching Traces

Search helps locate specific requests among large volumes of stored traces. In the Jaeger UI, operators can typically combine the following filters:

| Filter | Meaning and Usage |
|---|---|
| Lookback / time range | Bounds data by timestamp; must cover when the incident occurred |
| Service | Selects the service whose spans are being investigated |
| Operation | Selects the operation type within a service, such as an HTTP route or RPC call |
| Tags | Filters by span or resource attributes that the backend supports querying |
| Min Duration / Max Duration | Finds traces whose duration falls within a range of interest |
| Trace ID | Opens a trace directly when its identifier is known |

For example, when users report intermittent checkout failures, operations can select service `payment`, operation `POST /charges`, the corresponding time window, and an error response code attribute if the data and backend support filtering by that attribute. Then open a result to inspect the full journey of the request.

A Search result is a full trace, not just a single isolated span. Filters identify traces containing matching data; when opening a result, operators can still inspect related spans in other services. This is valuable when an error occurs in a downstream dependency yet surfaces to users at the entry-point API.

Search from broad to narrow:

1. Select the proper time range and confirm data is still within retention.
2. Select a service involved in the execution flow.
3. Select an operation if the actual operation name is known.
4. Add tags or duration bounds to narrow down results.
5. Open multiple representative traces, comparing normal traces with error or slow ones.

If no results appear, remove filters to find which condition is excluding data. Operation names and tags must match actual emitted data; instrumentation may use different semantic conventions across library versions. The time window must also account for export delay, clock skew, and backend retention.

## 3. Viewing Traces and Analyzing Spans

The trace view presents spans of a trace over time. Each span is a unit of work with start time, duration, name, emitting service, and context linking it to other spans. Jaeger usually displays traces as a Gantt or waterfall chart; depending on UI version, it may also provide graph views, flame graphs, statistics tables, or JSON.

**Example of an order creation request**

```text
Time --------------------------------------------------------->

api-gateway  POST /orders   [==============================]
  checkout   POST /orders      [=========================]
    checkout orders.validate   [====]
    inventory inventory.reserve     [==========]
    payment   POST /charges                [=========]
```

The diagram shows a parent span encompassing child tasks. Child spans can run sequentially or concurrently; therefore, the sum of their durations does not necessarily equal the parent span's duration. When reading a waterfall, observe start offsets, bar lengths, and parent–child links.

When selecting a span, operators can inspect:

- **Service and operation:** which component performed the work and what operation ran.
- **Time and duration:** when the span started, how long it ran, and whether it lies on the request's critical path.
- **Parent–child relationships:** where the span was called from, what it called next, and where wait gaps appear.
- **Status:** whether the span reported an error; errors can occur in child spans even if the parent span completes depending on application handling.
- **Attributes and resource attributes:** HTTP, RPC, database, deployment environment, or permitted business metadata.
- **Events and links:** point-in-time events in the span lifecycle and links to other trace contexts, useful in certain asynchronous flows.

For example, if `POST /orders` takes two seconds and child span `POST /charges` accounts for most of that time, the operations team can focus on the payment service. If the payment span has a long child database query span, the trace provides evidence to investigate the storage layer next. Traces tell you where and when slowness happens; logs, metrics, and related system telemetry help confirm deeper causes.

Do not conclude a span is the root cause solely because it has a long duration. A span can include network wait time, resource waiting, retries, or child work. Inspect child spans, events, status, and matching logs before deciding on remediation.

## 4. Analyzing Dependencies Between Services

The Dependencies page visualizes call relationships between services observed in traces. Each node represents a service; directed edges represent calls from one service to another. For example, `api-gateway -> checkout -> payment` indicates traces recorded calls between those components.

The dependency graph helps answer operational questions:

- Which services does a given service depend on?
- If a service suffers an incident, which execution flows may be affected?
- Did a new service appear in request paths after a recent deployment?
- Has any component become a convergence point for many call flows?

Jaeger can provide a system architecture view of direct service relationships, and in supported versions a deeper dependency graph centered around a focal service. A direct-relationship graph does not prove every path traverses all nodes. For instance, seeing `A -> B` and `B -> C` is not sufficient to conclude a single trace followed the chain `A -> B -> C`.

### Data Behind the Dependency Graph

The graph is derived from collected traces. With in-memory storage, some deployments compute relationships on the fly from active traces. When using distributed storage such as Elasticsearch or OpenSearch, scanning all data to build the graph on every page load is expensive. Real-world deployments may require a periodic or continuous dependency analysis job to aggregate relationships and write results into storage.

Therefore, an empty Dependencies page does not necessarily mean services are not calling each other. There may be no traces yet, missing aggregated dependency data, an unsuitable query time window, or a pipeline failing to propagate trace context. Check the dependency data generation setup and the status of the corresponding analysis job.

### Limitations When Reading the Service Graph

- The graph reflects relationships present in stored trace data, not the full network topology or every possible call path.
- Sampling can drop rare call edges; data over a short window may not represent the entire system.
- Asynchronous flows via queues may require proper instrumentation and context linking to display relationships accurately.
- The graph can lag behind the live system if the aggregation job runs on a schedule.
- An edge represents an observed dependency, not the root cause of an error or the complete ordering of all operations.

Use the service graph to understand scope and guide investigation, then open specific traces to verify which components an actual request traversed.

## 5. Monitoring Service Performance with Service Performance Monitoring

Jaeger includes Service Performance Monitoring (SPM), typically displayed under the **Monitor** tab when enabled and configured. SPM aggregates spans into RED metrics at the service and operation level:

| Metric | Meaning | Operational Question |
|---|---|---|
| Request rate | Observed rate of requests or calls | Is traffic spiking or dropping abnormally? |
| Error rate | Percentage or rate of requests/spans classified as errors | Did errors rise after a deployment? |
| Duration | Latency percentiles, typically P50, P75, and P95 | How are latency for most requests and the slow tail changing? |

SPM surfaces noteworthy services or operations without needing to know an operation name beforehand to start searching. When error rate or P95 spikes, operators can open a trace search pre-populated with the service, operation, and time range for detailed investigation. Some views also offer an Impact metric combining latency and request rate to help prioritize high-impact operations.

SPM must be configured. With a PromQL-compatible metrics backend, the pipeline can use the SpanMetrics Connector to derive metrics from spans, export them to a system like Prometheus, and configure Jaeger Query to read from that metrics backend. With Elasticsearch or OpenSearch, Jaeger can support querying metrics directly from the backend depending on configuration and version. The Monitor tab must also be enabled in UI configuration; sending OTLP traces to Jaeger alone does not automatically make SPM ready.

Abbreviated example configuration for the SpanMetrics and Prometheus approach:

```yaml
connectors:
  spanmetrics:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics/spanmetrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
```

This snippet illustrates the link between traces and metrics pipelines; exact exporter names, endpoints, storage extensions, and specific settings must match your Jaeger v2 version and bundled components. You must also configure the metrics backend for Jaeger Query and enable `monitor.menuEnabled` in the UI config. Consult your actual deployment configuration before applying to production.

SPM also depends on instrumentation quality. Spans need proper service and operation names; span kind and status must be recorded accurately so aggregations reflect true requests and errors. If an operation appears in Search yet is absent in Monitor, check span kind, metric labels, the SpanMetrics pipeline, and metrics backend queries.

## 6. Monitoring Jaeger Itself

In addition to monitoring business services, monitor Jaeger itself to know whether traces are being received and stored. Since Jaeger v2 uses the OpenTelemetry Collector, you can observe internal receiver and exporter metrics, for example:

| Metric | Meaning |
|---|---|
| `otelcol_receiver_accepted_spans` | Number of spans accepted by the receiver |
| `otelcol_receiver_refused_spans` | Number of spans refused by the receiver |
| `otelcol_exporter_sent_spans` | Number of spans successfully sent by the exporter |
| `otelcol_exporter_send_failed_spans` | Number of spans the exporter failed to send |

If accepted spans rise while sent spans do not rise correspondingly, inspect processors, exporters, storage connectivity, resource limits, and Jaeger logs. These metrics distinguish between applications failing to send traces and Jaeger receiving traces yet failing to persist them.

Jaeger should also be monitored for CPU, memory, storage capacity, query latency, backend connection errors, and data retention age. Internal metrics should be scraped by an appropriate monitoring system; the Jaeger UI does not replace an infrastructure metrics and alerting platform.

## 7. Combining Capabilities in an Investigation Workflow

Suppose after releasing a new version, users report that checkout is slow and occasionally fails. You can combine Jaeger capabilities in this workflow:

1. **Check Monitor:** inspect request rate, error rate, and duration percentiles for the relevant service/operation. Pinpoint when anomalies started and their severity.
2. **View Dependencies:** identify services calling or called by `payment`; pay attention to components recently changed or capable of impacting the checkout flow.
3. **Search traces:** open Search with the matching time range, select service and operation, and add error or duration conditions if applicable.
4. **Read the waterfall:** open a slow or failed trace, identify long spans, error spans, and child calls.
5. **Correlate data:** use trace ID, service, operation, and timestamp to find matching logs; compare against infrastructure metrics and deployment changes.
6. **Verify the data path:** if traces are missing or partial, check Jaeger's accepted/refused/sent/failed metrics, sampling, propagation, and storage.

For example, Monitor shows P95 of `payment.authorize` climbed after a deployment. Search finds traces for that operation; the waterfall reveals a database call span dominates total duration. Dependencies shows `payment` also depends on a customer profile service. Operations teams can use these findings to pull the exact logs and metrics needed rather than randomly inspecting every component.

## 8. Factors Affecting Result Completeness

Results in Jaeger only reflect data that was instrumented, sent, ingested, stored, and queried successfully. When using these features, keep in mind:

- **Instrumentation:** if a service does not create spans or fails to propagate trace context, the journey breaks.
- **Sampling:** unsampled traces will not appear in results. Low sampling rates can drop rare cases needed for investigation.
- **Pipeline:** processors may drop or alter data; exporters can fail when the backend is overloaded or unreachable.
- **Storage and retention:** expired data is no longer searchable; backend limits affect retention and queryability.
- **Cardinality:** service names, operations, and tags containing per-request variable values increase cardinality, hurting searchability and increasing storage costs.
- **Access control and security:** spans can carry sensitive data; restrict read permissions, secure connections, and avoid recording tokens, passwords, or unnecessary personal data.

Finding no traces does not prove the application generated no requests. Verify time range, filters, sampling, receiver/exporter status, backend health, and queryability step by step. For high-confidence investigations, combine traces with logs, metrics, and deployment records.

## 9. Feature Selection Table by Question

| Question to Answer | Jaeger Feature to Use | Expected Outcome |
|---|---|---|
| Which requests were slow or failed? | Search | List of traces matching criteria |
| Which stage in a request took the most time? | Trace view / waterfall | Spans and timing relationships isolating the stage |
| Which service calls or depends on which service? | Dependencies | Service relationship graph derived from traces |
| Which service has rising error rate or latency? | Monitor / SPM | RED metrics by service and operation |
| Is Jaeger receiving and persisting traces successfully? | Jaeger internal metrics and logs | Counts of accepted, refused, sent, and failed spans |

Search, trace view, the dependency graph, and SPM form an investigative chain from high-level symptoms down to an individual execution. Understanding each feature's data sources and configuration prerequisites enables operations teams to use Jaeger v2 to observe cross-service request flows, isolate bottlenecks, and diagnose distributed system issues.

## References

- [Jaeger v2 - Features](https://www.jaegertracing.io/docs/latest/features/)
- [Jaeger v2 - Service Performance Monitoring](https://www.jaegertracing.io/docs/latest/architecture/spm/)
- [Jaeger v2 - Frequently Asked Questions](https://www.jaegertracing.io/docs/latest/faq/)
- [Jaeger v2 - Monitoring Jaeger](https://www.jaegertracing.io/docs/latest/operations/monitoring/)
