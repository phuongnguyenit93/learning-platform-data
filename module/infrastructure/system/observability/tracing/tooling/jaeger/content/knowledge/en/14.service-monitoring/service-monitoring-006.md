# Computing RED Directly from Elasticsearch/OpenSearch When Configuration Supports It

Jaeger Service Performance Monitoring (SPM) provides RED metrics — Request, Error, Duration — by service and operation in the **Monitor** tab of the Jaeger UI. Besides pre-computing metrics with the SpanMetrics Connector and storing them in a Prometheus-compatible backend, Jaeger v2 also supports an architecture in which Jaeger Query computes RED directly from trace data stored in Elasticsearch or OpenSearch.

In direct query mode, the OpenTelemetry Collector still ingests spans and writes them to Jaeger storage as usual. Jaeger Query uses the same Elasticsearch/OpenSearch cluster to read traces and run aggregation queries powering Monitor. This approach removes the need for the SpanMetrics Connector, a metrics pipeline, and a separate metrics storage system. It fits well when the system already operates Elasticsearch/OpenSearch for traces and wants to minimize deployed components; in exchange, RED queries place additional load directly on the trace storage cluster.

## 1. What Is RED in Jaeger SPM?

RED is a group of metrics describing a service's traffic and processing quality:

| Metric | Meaning | Operational question |
|---|---|---|
| Request rate | Request/call rate over time | How many requests per second is the service receiving? |
| Error rate | Percentage or rate of requests marked as errors | How many requests are failing and how is the error rate changing? |
| Duration | Distribution of processing latency, commonly viewed via P50, P75, and P95 percentiles | How long do typical requests and slow requests take? |

Jaeger Monitor aggregates data at two levels: service level and operation level within a service. At the operation level, the UI can also display **Impact**, a signal calculated from latency multiplied by request rate. This metric helps prioritize high-impact operations: a very slow operation that runs rarely may have less impact than a moderately slow operation with very high traffic.

Monitor helps spot notable services or operations without knowing trace IDs beforehand. From the summary table, the Jaeger UI can pre-populate a Search query with the corresponding service, operation, and time range to open specific traces.

## 2. Two SPM Architectures and the Role of Elasticsearch/OpenSearch

Jaeger supports two ways to produce RED metrics:

| Architecture | How RED is computed | Additional components | Where metrics are stored |
|---|---|---|---|
| Pre-computed | SpanMetrics Connector aggregates spans into metrics before querying | Connector, metrics pipeline, exporter, and PromQL-compatible metrics backend | Prometheus or PromQL-compatible backend |
| Direct to storage | Jaeger Query runs aggregation queries directly on trace data | Metric backend configuration pointing to the Elasticsearch/OpenSearch cluster storing traces | The same Elasticsearch/OpenSearch cluster storing traces |

In the direct architecture:

```text
Application / OpenTelemetry SDK
          |
          | OTLP
          v
OpenTelemetry Collector / Jaeger v2 receiver
          |
          v
     traces pipeline
          |
          v
 Jaeger storage exporter
          |
          v
 Elasticsearch / OpenSearch
   [stored trace documents]
          ^                  ^
          | trace queries    | RED aggregation queries
          |                  |
          +------ Jaeger Query
                    |
                    v
             Jaeger UI Monitor
```

Jaeger Query reads trace storage to serve Search while simultaneously running metrics queries against the configured backend. No separate metrics pipeline is created from spans. That is the primary difference from the SpanMetrics Connector + Prometheus architecture.

## 3. Prerequisites for Direct RED from Elasticsearch/OpenSearch

Before configuring, verify the following conditions:

1. **Jaeger version supports direct SPM:** this capability depends on the Jaeger v2 release. Check the documentation for the exact running version and image/binary; do not assume every older Jaeger v2 release has the same support.
2. **Trace storage is Elasticsearch or OpenSearch:** direct querying is only supported with these two backends in the architecture described.
3. **Jaeger storage defines a metric backend:** under `extensions.jaeger_storage`, declare `metric_backends` and point it to the corresponding Elasticsearch/OpenSearch configuration.
4. **Jaeger Query references the right backend:** `storage.traces` and `storage.metrics` under `jaeger_query` must point to the declared backend.
5. **Monitor UI is enabled:** set `monitor.menuEnabled=true` in the UI configuration used by Jaeger.
6. **Traces contain appropriate data:** applications must send spans with service name, operation, span kind, and status sufficient for Jaeger to aggregate RED.

The Collector still needs a receiver and exporter to ingest spans into Jaeger. Not needing the SpanMetrics Connector applies only to the metrics-generation branch; it does not mean you can omit the OTLP receiver, traces pipeline, or Jaeger storage exporter.

## 4. Direct Configuration with Elasticsearch

Declare Elasticsearch as the trace backend, then reuse the same configuration under `metric_backends`. YAML anchors avoid duplicating URLs, TLS, authentication, and index settings between the trace backend and the metrics backend.

```yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &elasticsearch_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          # Add auth, tls, and indices according to your actual environment.

    metric_backends:
      elasticsearch_trace_storage: *elasticsearch_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage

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
  jaeger_storage_exporter:
    trace_storage: elasticsearch_trace_storage

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

This is an illustrative configuration skeleton. `server_urls` must point to the real cluster; if Elasticsearch requires authentication or TLS, configure `auth`, `tls`, and certificates according to your storage backend. Index options such as `index_prefix`, shards, replicas, and rollover must be chosen to fit trace volume. Do not use unencrypted HTTP or disable authentication in production merely to make an example work.

Items that must match:

- `backends.elasticsearch_trace_storage` defines the trace backend.
- `metric_backends.elasticsearch_trace_storage` reuses the same configuration via YAML alias.
- `jaeger_query.storage.traces` selects the backend for trace queries.
- `jaeger_query.storage.metrics` selects the backend for computing RED.
- `jaeger_storage_exporter.trace_storage` writes spans to that exact backend.

If the trace exporter writes to backend `A` while Query metrics reads backend `B`, Monitor may be empty or reflect different data than Search. Using the same backend name and configuration prevents that mismatch.

## 5. Direct Configuration with OpenSearch

With OpenSearch, the structure is similar, except the backend type is `opensearch`:

```yaml
extensions:
  jaeger_storage:
    backends:
      opensearch_trace_storage: &opensearch_config
        opensearch:
          server_urls:
            - http://opensearch:9200
          # Add auth, tls, and indices according to your actual environment.

    metric_backends:
      opensearch_trace_storage: *opensearch_config

  jaeger_query:
    storage:
      traces: opensearch_trace_storage
      metrics: opensearch_trace_storage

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
  jaeger_storage_exporter:
    trace_storage: opensearch_trace_storage

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

In a real configuration, replace the URL with your environment's OpenSearch endpoint and add authentication, TLS, index prefix, shards/replicas, and options supported by your Jaeger version. Do not reuse an `elasticsearch` block for OpenSearch; the backend type in YAML must be `opensearch`.

### Why Must the Metric Backend Point to the Same Storage?

Direct SPM does not read an independently exported metric set. Jaeger Query executes aggregations over stored span documents. Consequently, the metric backend must understand the same cluster, indices, and data that the trace backend uses. Reusing a YAML anchor keeps connection parameters and indices consistent; if separate configuration blocks are needed, verify they still point to the exact trace data.

## 6. Enabling Monitor in the Jaeger UI

After configuring storage and Query, enable the Monitor entry in the UI configuration:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

This is part of the UI configuration, not a block inside `jaeger_storage` or `service.pipelines`. Jaeger Query needs configuration to read metrics from Elasticsearch/OpenSearch; the UI needs to know to display the Monitor menu. How the UI file is mounted or referenced depends on the deployment. If the UI uses a separate config file, ensure Jaeger Query/extension points to the right `ui.config_file` and that file contains the property above.

After changing the configuration, restart or roll out the component per your deployment mechanism so Jaeger loads the new configuration. Open the Jaeger UI and verify the **Monitor** tab appears. If the tab does not appear, inspect the UI configuration before investigating RED data.

## 7. Which Span Data Is Used to Compute RED?

Direct RED is computed from spans stored in Elasticsearch/OpenSearch. Output quality depends on instrumentation data:

- **Service name:** resource `service.name` must be stable so Jaeger groups services accurately.
- **Operation name:** span names should reflect routes or operations with reasonable cardinality, e.g., `GET /orders/{orderId}` rather than embedding specific IDs.
- **Span kind:** Jaeger Monitor defaults to focusing on span kind `server` to avoid double-counting both ingress server spans and egress client spans of the same call.
- **Error status:** instrumentation must mark failed spans according to OpenTelemetry conventions so Jaeger distinguishes errors from normal calls.
- **Timestamps and duration:** start/end times must be valid to query by time range and compute latency percentiles.

If an operation only has client spans or its span kind is `unspecified`, it may appear in Search while missing from Monitor as expected because default queries focus on server spans. Check instrumentation and span kind before modifying the backend.

### How Sampling Affects Direct RED

Jaeger can only compute metrics from traces/spans that were sent and written to storage. If SDK head-sampling or Collector tail-sampling drops a portion of traces, those spans are absent from the data Elasticsearch/OpenSearch queries. Therefore, do not assume request rate or error rate in Monitor equals total actual requests when sampling is enabled. Different sampling rates across services or operations also require caution when comparing raw counts.

To understand total traffic, cross-check trace-derived RED with application/gateway metrics such as request counters, error counters, and latency histograms. Traces provide detailed journeys for investigation; metrics at the request source reflect total traffic even when traces are sampled.

## 8. Reading Request Rate, Error Rate, Duration, and Impact

In Monitor, start at the service level to find abnormal traffic, errors, or latency, then open the operation-level view.

| Metric | How to use | What to watch out for |
|---|---|---|
| Request rate | Detect traffic spikes/drops or high-load endpoints | Sampling and span kind affect observed counts |
| Error rate | Find services/operations with rising errors | Verify instrumentation sets error status properly; business errors are not always HTTP 5xx |
| P50 | Represents median latency | Less sensitive to a few large outliers |
| P75 | Observe the moderate tail of the distribution | Useful when latency begins degrading for a subset of requests |
| P95 | Detect slow requests in the tail | Sensitive to outliers and small sample counts |
| Impact | Prioritize operations combining latency and request rate | Does not replace business severity assessment |

For example: `GET /catalog` has high P95 but runs only 0.2 requests/second; `POST /checkout` has lower P95 but runs 200 requests/second. Impact can highlight `POST /checkout` because far more requests are affected. When picking traces to investigate, open the corresponding operation and filter by the time range showing the anomaly.

## 9. Pros and Cons of Direct Querying

| Aspect | Direct Elasticsearch/OpenSearch | SpanMetrics + Prometheus |
|---|---|---|
| Component count | Fewer components; uses existing trace storage | Requires connector, metrics exporter, metrics store, and Query configuration |
| Source data | Aggregation queries over trace documents | Connector converts spans into metrics prior to storage |
| Query load | RED queries compete for resources with trace search/writes on the storage cluster | Metrics queries are isolated from trace storage and run on the metrics backend |
| Storage cost | No separate RED metrics dataset to store | Adds time series, index/retention, and metrics backend cost |
| Scalability | Depends on Elasticsearch/OpenSearch aggregation capacity and trace indexing | Depends on metrics backend capacity and spanmetrics cardinality |
| Operations | Fewer pipelines, but requires monitoring query impact on the trace backend | More components, but decouples metrics read load from trace storage |

Direct querying fits when you already have sufficiently provisioned Elasticsearch/OpenSearch and RED traffic and query times fit within cluster capacity. If trace storage is already near CPU, heap, I/O, or search latency limits, adding aggregations can impact both ingestion and trace search. In that case, offloading metrics to a Prometheus-compatible backend helps isolate load.

## 10. Elasticsearch/OpenSearch Performance and Operations

Direct RED does not pre-build separate time series; Jaeger Query computes results on demand when Monitor requests them. This eliminates extra metrics pipelines and storage, but shifts aggregation cost to query time.

Factors to evaluate:

- **Number of span documents:** larger datasets make query scoping and aggregations more critical.
- **Time range and step:** long time ranges or fine step intervals generate more data points and higher query load.
- **Index layout:** index prefixes, rollover, shards, and replicas affect query distribution capability.
- **Mappings and fields:** service, operation, span kind, status, and timestamp must be stored with mappings suitable for filtering/aggregation.
- **Concurrent users:** many users opening Monitor simultaneously generate concurrent aggregation queries.
- **Retention:** expired data is no longer included in historical queries.
- **Resource isolation:** Jaeger Query and the ingestion exporter share the backend; monitor search thread pools, heap, CPU, disk I/O, and rejected requests.

Do not increase shard counts or query timeouts based solely on an empty chart. First verify span data and backend configuration; then tune indices, shards, time ranges, and resources based on actual Elasticsearch/OpenSearch metrics.

## 11. Security and Backend Connectivity

Jaeger Query needs permission to read trace data and execute aggregations on Elasticsearch/OpenSearch. Backend configuration must include appropriate endpoints, TLS, and authentication credentials. In production:

- Use HTTPS/TLS and verify CA certificates.
- Use an account/service identity with least-privilege permissions required to read trace indices and run aggregations.
- Manage usernames/passwords/API keys via Secrets or a secret manager; never commit credentials into YAML.
- Restrict network access so only Jaeger can reach the required backend.
- Evaluate multi-tenancy and access controls if multiple teams share the cluster.
- Avoid writing sensitive data into span attributes because RED queries and trace search access the same underlying data.

Direct metric backends reuse the trace backend, so permissions and data scope must be evaluated together. Do not grant Jaeger Query permissions across every index in the cluster if it only needs Jaeger indices.

## 12. Diagnosing When Monitor Has No Data

Check from the trace source through to the metrics query:

| Symptom | Possible cause | How to check |
|---|---|---|
| Monitor tab not visible | `monitor.menuEnabled` not enabled or UI has not loaded the config file | Check UI config, `ui.config_file`, and rollout |
| Search has traces but Monitor is empty | `metric_backends` not declared, Query not pointing `storage.metrics`, or backend lacks direct query support | Compare `jaeger_storage.metric_backends` and `jaeger_query.storage.metrics` |
| Traces written to Elasticsearch while Monitor queries a different OpenSearch | Backend name in Query mismatches trace storage | Ensure `storage.traces` and `storage.metrics` point to the correct backend |
| Service appears in Search but missing in Monitor | Span kind is not `server`, service name missing, or instrumentation unstandardized | Open spans, check `service.name`, `span.kind`, and operation |
| Error rate is 0 despite failed requests | Spans lack proper error status or errors are only logged | Check span status, exception events, and how instrumentation marks errors |
| Monitor slow or timing out | Heavy aggregation, overloaded storage cluster, or overly wide time range | Monitor CPU, heap, search latency, rejected requests, and narrow the time range |
| RED lower than application request counters | Sampling, dropped spans, or counting only server spans | Compare sampling policy, receiver/exporter metrics, and application metrics |
| Stale results or missing time windows | Retention/index rollover or incorrect clocks/timestamps | Check indices, retention, timestamps, and query timezone |
| Authentication or 403 error | Jaeger lacks read/aggregation permissions or credentials expired | Check roles, tokens, TLS, and Jaeger Query logs |

### Step-by-Step Verification Workflow

1. Search for a recent trace in the Search tab to verify the application sends spans and Jaeger writes data.
2. Open a span and verify `service.name`, operation, span kind, status, and timestamp.
3. Verify Jaeger Query has `storage.traces` and `storage.metrics` pointing to the exact backend name.
4. Verify `jaeger_storage.metric_backends` contains a backend of the same type and connection config as the trace storage.
5. Check Jaeger Query logs for connection, query, mapping, or aggregation errors.
6. Check Elasticsearch/OpenSearch health and metrics, including rejected search requests, heap, and latency.
7. Widen or narrow the time range deliberately to confirm data falls within retention.
8. If a service is missing, check span kind; Jaeger Monitor defaults to server spans to avoid double-counting client/server.

Direct mode has no SpanMetrics Connector, so do not look for connector-created `calls_total` or histograms in Prometheus. If the configuration uses direct Elasticsearch/OpenSearch, investigate Jaeger Query queries and trace storage first.

## 13. Lab: Enabling Direct RED from OpenSearch

Run in a local or staging environment with Jaeger v2 and OpenSearch:

1. Start OpenSearch and verify Jaeger can connect to the endpoint.
2. Configure `jaeger_storage.backends` with backend `opensearch_trace_storage`.
3. Add `jaeger_storage.metric_backends.opensearch_trace_storage` using an alias pointing to the same OpenSearch configuration.
4. Set both `jaeger_query.storage.traces` and `jaeger_query.storage.metrics` to `opensearch_trace_storage`.
5. Enable the OTLP receiver, traces pipeline, and Jaeger storage exporter to write spans to the backend.
6. Set `monitor.menuEnabled=true` in the UI configuration.
7. Start Jaeger and send traces from a service with `service.name`, server spans, and explicit OK/ERROR statuses.
8. Verify traces appear in Search before opening Monitor.
9. Open the Monitor tab, choose the service and operation, and view request rate, error rate, P50/P75/P95, and the time range.
10. Generate additional controlled error requests and verify the error rate changes; compare with span statuses in traces.
11. Monitor OpenSearch resources while opening Monitor repeatedly to evaluate aggregation cost.

Success criteria are met when the Jaeger UI displays RED without needing the SpanMetrics Connector or a separate metrics backend; Jaeger Query reads both traces and metrics from the same OpenSearch backend; and services/operations appear properly when instrumentation provides valid server spans.

## 14. Checklist Before Enabling Direct SPM in Production

- [ ] Running Jaeger v2 version supports direct SPM from Elasticsearch/OpenSearch.
- [ ] Elasticsearch/OpenSearch is a Jaeger-supported trace storage backend.
- [ ] `jaeger_storage.metric_backends` references the exact backend configuration.
- [ ] `jaeger_query.storage.traces` and `storage.metrics` point to the same intended backend.
- [ ] Storage exporter writes traces to the exact backend used by Query.
- [ ] UI has `monitor.menuEnabled=true` and has loaded the updated configuration.
- [ ] Instrumentation sets `service.name`, operation, server span kind, and error status accurately.
- [ ] Sampling policy is accounted for when interpreting request rate and error rate.
- [ ] Backend has suitable mappings/indices, retention, shards, and resources for aggregations.
- [ ] Jaeger Query has least-privilege read and aggregation permissions.
- [ ] TLS, credentials, and network policies are securely configured.
- [ ] Monitor query load has been tested alongside ingestion/Search load in staging.
- [ ] Metrics/logs monitor Query errors and Elasticsearch/OpenSearch health.

Computing RED directly from Elasticsearch/OpenSearch lets Jaeger v2 deploy SPM with fewer components: traces still flow through the Collector and are stored normally, while Jaeger Query computes Request, Error, and Duration directly over trace data. Key requirements are declaring `metric_backends`, pointing `jaeger_query.storage.metrics` to the right backend, enabling the Monitor UI, and ensuring spans have proper instrumentation data. This approach eliminates a separate metrics pipeline while shifting aggregation load onto the trace storage cluster, so evaluate performance and sampling before relying on the results as primary operational metrics.

## References

- [Jaeger v2 - Service Performance Monitoring](https://www.jaegertracing.io/docs/2.dev/architecture/spm/)
- [Jaeger - Elasticsearch storage configuration](https://www.jaegertracing.io/docs/2.dev/storage/elasticsearch/)
- [Jaeger - OpenSearch storage configuration](https://www.jaegertracing.io/docs/2.dev/storage/opensearch/)
- [Jaeger - Monitoring](https://www.jaegertracing.io/docs/2.dev/operations/monitoring/)
