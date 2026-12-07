# Generating Service Relationship Metrics with the service_graph Connector When Supported

The OpenTelemetry Collector can generate metrics describing call relationships between services from trace data. The **Service Graph Connector** pairs spans representing both sides of a request and emits metrics for request counts, errors, and latency between clients and servers. These metrics can be sent to Prometheus or another metrics backend to build service maps and monitor the health of inter-service connections.

This connector is suitable when Java/Spring Boot applications already have instrumentation on both the calling and receiving sides, trace context is propagated across services, and the Collector receives all spans required for pairing. The connector does not instrument Java code itself, nor does it render a service map UI; it produces metrics for downstream observability systems to query and visualize.

In current Collector Contrib releases, the new component ID is `service_graph`. The older `servicegraph` name is still accepted in some versions but is deprecated. The component is currently marked alpha in Collector documentation for traces-to-metrics flows; verify your deployed distribution and version before using it in production.

## 1. What do service graph metrics represent?

A service graph represents services or dependencies as nodes and call relationships between them as edges. For example:

- `order-service` calls `inventory-service`.
- `order-service` calls `payment-service`.
- `payment-service` calls a database.

The Service Graph Connector analyzes traces to identify requests between two sides. From paired spans, the connector emits metrics describing each edge. Backends can use those metrics to display topology, request volume, error rates, and latency.

~~~mermaid
flowchart LR
    O[order-service] -->|HTTP / RPC| I[inventory-service]
    O -->|HTTP / RPC| P[payment-service]
    P -->|Database| D[(payment-db)]
~~~

Each edge is typically identified by client, server, and connection type labels. For a direct request between two services, client is the calling service and server is the receiving service.

Service graphs complement detailed traces with an inter-service view. They do not replace detailed traces: when an edge shows abnormal latency or error rates, traces remain the source for investigating individual requests.

## 2. The connector acts as a bridge between two pipelines

A Collector connector has two roles:

- As an **exporter** of a traces pipeline: receives trace data after processors.
- As a **receiver** of a metrics pipeline: emits metrics derived from trace data.

Thus, the Service Graph Connector links a traces pipeline to a metrics pipeline. Configure the component under `connectors`, then reference the same component name in both pipelines.

~~~mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[Processors]
    C --> D[service_graph connector]
    D --> E[Metrics pipeline]
    E --> F[Batch]
    F --> G[Prometheus / metrics backend]
~~~

A connector is not a processor. Simply declaring it under `connectors` does not activate the flow; it must be placed in the exporters list of the traces pipeline and the receivers list of the metrics pipeline.

## 3. How the connector pairs spans

For a direct request between two services, the connector looks for a pair of spans:

- A calling-side span with `SpanKind.CLIENT`.
- A receiving-side span with `SpanKind.SERVER`.
- Both spans belong to the same trace.
- The server span's parent span ID points to the client span ID.

Example of a request from `order-service` to `inventory-service`:

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant C as Collector service_graph
    participant I as inventory-service
    O->>O: CLIENT span starts
    O->>I: HTTP request + trace context
    I->>I: SERVER span starts as child
    I-->>O: HTTP response
    I->>C: SERVER span exported
    O->>C: CLIENT span exported
    C->>C: Pair spans by trace relationship
    C->>C: Emit service graph metrics
~~~

The order in which spans arrive at the Collector may differ from the request execution order. Therefore, the connector holds candidate spans in an in-memory store, waiting for the counterpart span to arrive or for a timeout to expire. Once paired, the connector records the edge and emits the corresponding metrics.

Pairing cannot be done merely by comparing service names or URLs. Trace parent-child relationships and span kinds are essential data for identifying both sides of the same request.

## 4. Supported relationship types

Current Service Graph Connector documentation describes these primary request patterns:

| Relationship | Calling-side span | Receiving-side span | Result |
| --- | --- | --- | --- |
| Direct service call | CLIENT | SERVER | Edge between two services |
| Messaging | PRODUCER | CONSUMER | Edge through a messaging system |
| Database | CLIENT with matching database attributes | Virtual database node | Edge from service to database node |

For HTTP/RPC, auto-instrumentation typically creates CLIENT and SERVER spans. For messaging, producer and consumer spans must be connected with appropriate trace context. For databases, the connector can create a virtual node based on supported peer/database attributes such as `db.name` or `db.namespace`.

Exact behavior depends on semantic conventions, configuration, and connector version. If a library does not emit the proper SpanKind or lacks trace context, the connector may fail to recognize the request.

## 5. Resource service.name is the foundation for identifying nodes

Spans must include a Resource describing the emitting service. The most important attribute is `service.name`.

Examples:

| Span | Resource |
| --- | --- |
| HTTP client span from order | `service.name=order-service` |
| HTTP server span in inventory | `service.name=inventory-service` |
| Database client span from payment | `service.name=payment-service` |

If every application sends `service.name=unknown_service`, the service graph cannot distinguish nodes accurately. If a service changes its name inconsistently across deployments, multiple nodes may appear for the same workload.

In Java/Spring Boot, configure service identity in the Java Agent or SDK:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=production
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_TRACES_EXPORTER=otlp
~~~

Each application must set `OTEL_SERVICE_NAME` accurately for its service. Do not configure the same fixed service name across all applications if you want the graph to distinguish services.

## 6. Propagation must link client and server spans

To pair spans across services, trace context must be injected into outbound requests and extracted on the receiving side. For HTTP, W3C Trace Context is typically passed via the `traceparent` header.

Basic flow:

1. The Java Agent or instrumentation creates a CLIENT span in the calling service.
2. HTTP instrumentation injects Trace ID and Span ID into headers.
3. The receiving service extracts context from headers.
4. A SERVER span is created as a child of the CLIENT span.
5. Both spans are exported to the same service graph connector instance.

If propagation is broken, the server may start a new trace. The connector then lacks the required parent-child relationship and cannot pair the edge as expected.

In the Java Agent, verify that the corresponding HTTP client/server instrumentations are enabled and propagators are consistently configured. For custom transports, use OpenTelemetry propagators for inject/extract instead of inventing custom headers.

## 7. Configuring the service_graph connector

Example configuration using the current component ID:

~~~yaml
connectors:
  service_graph:
    latency_histogram_buckets:
      [2ms, 4ms, 8ms, 10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - http.request.method
      - http.route
    store:
      ttl: 2s
      max_items: 10000
    metrics_flush_interval: 60s
~~~

Key fields:

| Option | Meaning |
| --- | --- |
| `latency_histogram_buckets` | Buckets for latency histograms |
| `dimensions` | Additional attributes retained as metric dimensions |
| `store.ttl` | Time to retain spans awaiting their counterpart |
| `store.max_items` | Maximum number of items in the in-memory store |
| `metrics_flush_interval` | Interval for flushing metrics to the metrics pipeline |
| `virtual_node_peer_attributes` | Ordered list of peer attributes used to create virtual nodes |
| `database_name_attributes` | Attributes checked to determine the database name |

Values in this example are illustrative starting points, not optimal settings for every load. Defaults and supported options can vary by version. Check the component schema in your exact Collector distribution before deployment.

## 8. Example pipeline: traces → service_graph → metrics

Minimal complete example using an OTLP receiver, connector, and Prometheus exporter:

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

connectors:
  service_graph:
    latency_histogram_buckets:
      [2ms, 4ms, 8ms, 10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s, 5s]
    dimensions:
      - http.request.method
      - http.route
    store:
      ttl: 2s
      max_items: 10000
    metrics_flush_interval: 60s

exporters:
  otlp/traces_backend:
    endpoint: tempo:4317
    tls:
      insecure: true
  prometheus/service_graph:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces_backend, service_graph]
    metrics/service_graph:
      receivers: [service_graph]
      processors: [batch]
      exporters: [prometheus/service_graph]
~~~

In this example:

- The traces pipeline still forwards spans to the trace backend.
- Those same spans are sent to the `service_graph` connector.
- The connector pairs spans and emits metrics to the `metrics/service_graph` pipeline.
- The Prometheus exporter opens an endpoint for Prometheus to scrape.

`insecure: true` is suitable only for controlled test environments. Production requires TLS and authentication configured for the backend. If your Collector distribution lacks the `service_graph` component, the configuration will fail to start; use a distribution with the connector or build a custom Collector containing it.

## 9. Metrics generated

The Service Graph Connector emits a set of metrics describing edges between clients and servers. Common metrics:

| Metric | Type | Meaning |
| --- | --- | --- |
| `traces_service_graph_request_total` | Counter | Total requests between two nodes |
| `traces_service_graph_request_failed_total` | Counter | Failed request count |
| `traces_service_graph_request_client` | Histogram | Request duration from the client's perspective |
| `traces_service_graph_request_server` | Histogram | Request duration from the server's perspective |
| `traces_service_graph_unpaired_spans_total` | Counter | Spans that could not be paired with a counterpart |
| `traces_service_graph_dropped_spans_total` | Counter | Spans dropped from the pairing process |

Edge metrics carry default labels such as:

- `client`: calling service.
- `server`: receiving service or virtual node.
- `connection_type`: relationship type, such as messaging system or database.

Additional configured dimensions are prefixed to distinguish span source, such as `client_http_request_method` and `server_http_route`. Verify exact metric names and labels for your connector and exporter versions, as backends may apply renaming rules when exposing them.

## 10. Interpreting latency from both sides

The connector can record latency from both client and server perspectives:

- Client duration covers the time the client observed for the call, which can include network transit and queuing wait time.
- Server duration reflects processing time measured at the server span.

A gap between the two values can hint at network time, queuing, or overhead outside the server handler. However, do not subtract two histogram percentiles to infer exact network latency; inspect traces and their corresponding timestamps instead.

Choose buckets based on SLOs and actual latency distributions. If most requests complete under 100 ms but buckets only start at 1s and 5s, the histogram will lack resolution for low-latency alerts.

## 11. Virtual nodes for databases or uninstrumented dependencies

Some dependencies do not emit OpenTelemetry server spans. For example, an application emits a database CLIENT span, but the database sends no telemetry to the same Collector. The connector can create a virtual node from the client span's peer/database attributes.

You can configure attribute precedence for identifying virtual nodes:

~~~yaml
connectors:
  service_graph:
    virtual_node_peer_attributes:
      - peer.service.name
      - peer.service
      - db.name
      - db.namespace
      - db.system
    database_name_attributes:
      - db.namespace
      - db.name
    virtual_node_extra_label: true
~~~

Attributes are tried in priority order. Only enable keys matching your actual instrumentation and semantic conventions. If peer/database attributes are missing, the connector may fail to determine a node name or fall back to a generic node.

A virtual node represents an uninstrumented server-side dependency. It does not mean the connector received telemetry directly from the database.

## 12. Messaging and producer/consumer relationships

For messaging, service graph can pair producer and consumer spans to create edges across message systems. Context propagation via message headers is essential to preserve trace relationships.

Example flow:

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant K as Message broker
    participant I as inventory-worker
    O->>O: PRODUCER span
    O->>K: Publish message with trace context
    K->>I: Deliver message
    I->>I: CONSUMER span
    Note over O,I: Connector pairs producer/consumer relationship
~~~

If the broker or consumer drops trace context, producer and consumer spans cannot be paired. For batch consumers or fan-out messaging, span link semantics may differ from simple parent-child relationships; verify support in your specific connector and instrumentation versions.

## 13. All spans of a request must reach the same connector instance

The service graph connector stores spans awaiting pairing in a local in-memory store. If the CLIENT span lands on Collector A while the SERVER span lands on Collector B, the two instances share no state and cannot pair the request.

This is a critical architectural requirement when running multiple Collector replicas:

- A single Collector instance can handle both sides in small environments.
- With a multi-instance pool, route by Trace ID so spans belonging to the same trace arrive at the same instance.
- You can place a load-balancing exporter tier in front of Collectors running the service graph connector.
- Do not use plain round-robin if it can split spans of the same trace across different instances.

~~~mermaid
flowchart LR
    A[OTLP ingress] --> B[Trace-aware routing by Trace ID]
    B --> C[Collector graph-1]
    B --> D[Collector graph-2]
    C --> E[Metrics backend]
    D --> E
~~~

Without trace-aware routing, service graph metrics can miss edges or see rising unpaired spans. Scaling out must preserve trace affinity across the ingest and processing tiers.

## 14. Store TTL, capacity, and late-arriving spans

The connector retains spans awaiting pairing in a memory store. Two key options are:

- `ttl`: how long a span waits for its counterpart span.
- `max_items`: limit on items retained in the store.

A TTL that is too short causes late-arriving spans to be counted as unpaired. A TTL that is too long increases memory usage and delays metrics reflecting requests. A `max_items` limit that is too low prevents the store from holding all spans during traffic spikes.

For sizing:

1. Measure the arrival delay between CLIENT and SERVER spans reaching the Collector.
2. Inspect the arrival delay distribution, especially P95/P99.
3. Estimate concurrent requests awaiting pairing.
4. Choose TTL and `max_items` with headroom.
5. Monitor unpaired/dropped spans and Collector memory after rollout.

Default values in documentation may vary by version. Do not arbitrarily raise TTL if the real root cause is misrouted traces or broken context propagation.

## 15. How sampling affects service graph

The connector can only generate metrics from spans it receives. If a head sampler in the Java SDK/Agent drops a trace before export, the connector has no data to construct edges from that trace.

If one side of a request is missing due to sampling or exporter failure, the connector may receive only one span and fail to pair it. Tail sampling placed before or after the connector must also align with the pipeline: the connector needs to see all relevant spans to compute edges.

When using sampling:

- Choose a rate sufficient for the service graph to reflect representative traffic.
- Avoid policies that drop one side of a span pair.
- Check unpaired spans after changing sampler settings.
- Compare service graph request counts with application or gateway metrics.
- Do not treat service graph counts as absolute request totals when trace sampling is active.

## 16. Dimensions and cardinality

The `dimensions` option adds attributes to generated metrics. This helps analyze edges by HTTP method or route, though each dimension can increase time series count.

Prefer bounded value sets:

- HTTP method: GET, POST, PUT, DELETE.
- Route template: /orders/{id}, /payments/{id}.
- Messaging system: kafka, rabbitmq.

Avoid per-request unique values:

- Full URLs containing dynamic IDs.
- User ID, order ID, request ID.
- Unnormalized query strings.
- Database statements with dynamic parameters.

Use route templates instead of full URLs to avoid generating thousands of series per resource ID. Check series counts after adding dimensions and retain only fields needed for actual queries.

## 17. Service graph metrics are not a service map UI

The connector only emits metrics. Viewing a service map requires a backend and visualization supporting those metrics. For example, Grafana can display a Service Graph when configured with a Tempo datasource linked to a Prometheus datasource containing service graph metrics.

Reference flow:

1. Collector receives traces.
2. Service Graph Connector emits metrics.
3. Prometheus or a metrics backend scrapes/stores metrics.
4. Tempo stores traces.
5. Grafana links the Tempo datasource with the Prometheus datasource to render the Service Graph.

If you configure the connector without exporting metrics to a backend, the graph UI will have no data. If the backend has metrics but datasources are not linked properly, the graph may still fail to display.

## 18. Monitoring the connector itself

In addition to service graph metrics, monitor the Collector and connector to detect unpaired or dropped data:

- Unpaired span count.
- Dropped span count.
- Number of edges created.
- Store size and Collector memory.
- Trace throughput.
- Metrics pipeline export failures.
- Metrics flush interval timing.
- Metrics exporter queue.

Internal metric names and stability levels can vary by Collector version. Inspect the internal telemetry of your running binary to build dashboards and alerts; do not assume development metrics carry stability guarantees.

## 19. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No service graph metrics | Connector not wired as both traces exporter and metrics receiver | Check both pipelines and component ID |
| Only one service node or missing edge | Missing CLIENT/SERVER span or missing service.name | Check instrumentation on both sides and Resource |
| Unpaired spans increasing | Lost trace context, late-arriving spans, or split Collectors | Check propagation, TTL, and trace-aware routing |
| Database edge missing | Client span lacks database/peer attributes | Check db.name, db.namespace, and peer attributes |
| Messaging edge missing | Producer/consumer instrumentation does not propagate context | Check message headers and SpanKind |
| Metrics arrive slowly | Long metrics_flush_interval or connector waiting for span pairs | Tune flush/TTL based on measurements |
| Edges lost when scaling Collector | Spans of the same trace hit different instances | Route by Trace ID |
| Incorrect service name | Missing or overwritten Resource identity | Fix service.name in SDK/Agent or Resource pipeline |
| Cardinality spikes | Dimensions contain dynamic values | Use route templates and bounded dimensions |
| Metrics exist but Grafana renders no graph | Datasources or service graph view unlinked | Check Prometheus metrics and Tempo datasource mapping |

## 20. Implementation checklist

- [ ] Confirm the Collector distribution includes the Service Graph Connector.
- [ ] Use component ID `service_graph` per current docs; check old alias for your version.
- [ ] Declare the connector under `connectors`.
- [ ] Reference the connector in the traces pipeline exporters.
- [ ] Reference the connector in the metrics pipeline receivers.
- [ ] Keep trace export to the backend if detailed investigation is needed.
- [ ] Ensure every application has a stable `service.name`.
- [ ] Verify CLIENT/SERVER or PRODUCER/CONSUMER spans are generated.
- [ ] Verify W3C trace context is propagated.
- [ ] Route spans of the same trace to the same connector instance.
- [ ] Choose latency buckets matching SLOs.
- [ ] Size TTL and `max_items` based on arrival delay and throughput.
- [ ] Limit dimensions to control cardinality.
- [ ] Monitor unpaired/dropped spans and Collector memory.
- [ ] Export metrics to the backend and configure visualization.
- [ ] Test success, failure, high-latency, and uninstrumented-dependency requests.

The Service Graph Connector turns parent-child span relationships into metrics describing edges between services. For reliable results, Java/Spring Boot applications must emit accurate CLIENT/SERVER or PRODUCER/CONSUMER spans, propagate trace context, set a stable Resource `service.name`, and send spans of the same trace to the same connector instance. With both pipelines, store settings, dimensions, and the metrics backend configured properly, the service graph provides a valuable overview to spot failing or high-latency service dependencies.

## References

- [Service Graph Connector — OpenTelemetry Collector Contrib](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector)
- [Collector Connectors — OpenTelemetry](https://opentelemetry.io/docs/collector/components/connector/)
- [Collector Configuration — OpenTelemetry](https://opentelemetry.io/docs/collector/configuration/)
