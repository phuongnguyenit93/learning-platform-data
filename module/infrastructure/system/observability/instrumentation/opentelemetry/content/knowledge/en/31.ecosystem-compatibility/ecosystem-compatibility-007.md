# Support Capabilities for Attributes, Histograms, and Exemplars by Destination

OpenTelemetry can export telemetry to many kinds of destinations: backends accepting OTLP directly, Prometheus or Prometheus-compatible systems, platforms accepting Prometheus Remote Write, and vendor-managed observability services. These destinations do not necessarily preserve data identically. One backend may accept spans yet cap attribute counts; a metrics system may store histograms yet drop exemplars; an exporter may convert Resource attributes into labels and inflate cardinality.

Therefore, destination selection cannot rely solely on whether an endpoint accepts OTLP or Prometheus. Three capabilities must be verified end-to-end: whether **attributes** preserve accurate semantics and data types; whether **histograms** retain the required buckets, units, and aggregation; and whether **exemplars** travel all the way through to where operators can open the corresponding trace. Actual capability depends simultaneously on the SDK, Collector exporter/receiver, protocol, backend version, configuration, and query UI.

## 1. Starting from the OpenTelemetry Data Model

OpenTelemetry distinguishes three important data groups:

- **Attributes** are key-value pairs describing a span, log, metric data point, or Resource. They can carry scalar types and certain array types supported by the data model.
- **Histogram** is a metric aggregation capturing the distribution of measured values, commonly used for request duration, payload size, or processing time. Histograms store count/sum and bucket distributions rather than just an average.
- **Exemplar** is a sample measurement annotated with extra context, usually containing the measured value, timestamp, filtered attributes, and trace/span context if present. Exemplars let operators jump from an anomalous metric point to a representative trace.

These three groups can be altered when crossing another protocol or backend. For instance, OTLP Resource attributes are represented separately in the data model; Prometheus primarily stores metric labels. An exporter can convert Resource attributes into labels, but that is an intentional mapping requiring cardinality control.

## 2. Classifying Telemetry Destinations

| Destination Type | Common Transport Path | What to Verify |
|---|---|---|
| OTLP-native observability backend | OTLP/gRPC or OTLP/HTTP from the Collector | Does it preserve Resource, Scope, typed attributes, histogram aggregations, and exemplars? |
| Prometheus server | Collector Prometheus exporter scraped by Prometheus, or Prometheus receiver scraping the app | How attributes map to labels; whether histograms become classic/native; whether exemplars are scraped and stored? |
| Prometheus-compatible backend | Prometheus scrape or Remote Write | Which Remote Write version is supported; are native histograms and exemplars accepted, stored, and queryable? |
| Vendor-managed telemetry service | OTLP exporter, vendor exporter, or Remote Write | What attribute/cardinality limits exist; how metric naming/units map; do exemplars link to traces in the same tenant? |
| Multi-backend pipeline | Collector fan-out or routing to multiple exporters | Does each branch keep identical semantics; are there differing drops/renames or duplicate ingestion? |

No universal matrix holds across every vendor version. When evaluating a specific destination, record product name, version/plan, protocol, exporter/receiver versions, and active configuration. Documentation stating "OTLP supported" does not prove all OTLP fields or every histogram/exemplar type is stored and displayed.

## 3. Attributes: Preserving Semantics, Data Types, and Provenance

### 3.1 Span, Resource, and Data Point Attributes Differ

Attributes with the same name can live at different levels:

| Level | Example | Purpose |
|---|---|---|
| Span attributes | `http.request.method`, `http.response.status_code` | Describe a specific operation |
| Resource attributes | `service.name`, `service.version`, `deployment.environment.name` | Identify the telemetry producer |
| Metric data point attributes | `http.route`, `http.request.method`, `status` | Group measurements into time series |
| Log record attributes | `event.name`, `order.id`, `error.type` | Enrich context for a log event |

A backend may support span attributes without automatically promoting them to metric labels. Similarly, Resource attributes may be stored in a dedicated structure, converted into labels, or omitted from a target format. Check each level separately instead of just confirming "the backend supports attributes."

### 3.2 Data Types Can Be Simplified

OTLP has a typed data model. Prometheus labels are strings; converting OTel attributes into labels can stringify values. Other backends may only support a subset of scalar types or enforce length/value size limits.

Verify these cases:

- Whether strings, booleans, integers, and doubles convert accurately.
- Whether array attributes are preserved, stringified, flattened, or ignored.
- How keys with special characters are escaped or renamed.
- Whether oversized attribute values are truncated or rejected.
- How empty/missing values are distinguished; `null` is not a standard OTel attribute value type and usually must be omitted or represented per application schema.
- Whether custom attributes collide with backend-generated fields.

If queries depend on numeric types, converting numbers to strings can break filters or arithmetic. If two keys collide after translation, one value may overwrite the other. Inspect schemas on both OTLP input and actual stored data.

### 3.3 Resource Attributes and Cardinality

Prometheus uses label sets to identify time series. Turning every Resource attribute into a label means values like `service.instance.id`, pod UID, or container ID can generate many series. This may be necessary to distinguish instances, yet it increases storage and query costs.

Do not promote every Resource attribute automatically. Pick fields with clear operational value like service name, environment, or cluster; evaluate high-cardinality fields separately. For metrics, avoid turning Trace ID, Span ID, request ID, order ID, or user ID into labels.

Collector Prometheus exporter example:

```yaml
exporters:
  prometheus:
    endpoint: 0.0.0.0:9464
    resource_to_telemetry_conversion:
      enabled: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
```

This example avoids promoting all Resource attributes into labels on every metric. Depending on the exporter/version, some Resource metadata may be emitted separately (for example via series metadata/`target_info`) or omitted in a form directly queryable like OTLP Resource. Enabling `resource_to_telemetry_conversion` converts Resource attributes into metric labels per the exporter's behavior. Enable it only after selecting an allowlist and assessing cardinality; verify exact syntax/behavior against your Collector distribution/version.

### 3.4 Metric Names and Label Translation

Prometheus has specific rules for metric names and labels. When translating OTLP metrics to Prometheus exposition, an exporter may:

- Replace dots or disallowed characters in metric names with underscores.
- Append suffixes for units or metric types.
- Convert OTel attributes into labels.
- Emit instrumentation scope as metadata/labels depending on exporter options.
- Convert histogram data into the corresponding Prometheus format.

Consequently, the metric name shown in Prometheus may differ from the original OTLP name. Queries must target the actual name at the destination, not an assumption that the metric name stays character-for-character identical. Pin the translation strategy and exporter version when dashboards rely on naming conventions.

## 4. Histograms: Understanding Data Representations Before Selecting a Backend

Histograms measure distributions of observed values. For HTTP request duration, a histogram shows request counts across latency intervals, allowing approximate percentiles from buckets and aggregation across instances.

### 4.1 Explicit-Bucket Histogram

Standard OTel Histograms use explicit bucket boundaries configured by instrumentation or the SDK. For instance, boundaries might be 5 ms, 10 ms, 25 ms, 50 ms, 100 ms, and 250 ms. Data points include count/sum and observation counts per bucket.

The advantage is predictable bucket boundaries suited to known SLO thresholds. The drawback is reduced percentile accuracy if boundaries miss the relevant range; differing boundaries across services also complicate aggregation.

### 4.2 Exponential Histogram

OTel Exponential Histograms use a scale-based bucket layout with positive/negative ranges, capturing wide value ranges with relatively compact bucket counts. This helps when you do not want to predefine every bucket boundary.

Not every backend or protocol bridge supports Exponential Histograms natively. When translating to a destination that only understands classic histograms, the exporter may have to convert, reduce precision, or reject that data type. Verify actual version behavior.

### 4.3 Prometheus Classic Histograms vs. Native Histograms

Classic histograms are typically represented by cumulative bucket series such as `_bucket`, alongside `_sum` and `_count`. Native histograms are a richer histogram data type supported by certain Prometheus versions and compatible systems.

Classic histograms offer broad compatibility but can generate many series across buckets and labels. Native histograms store distributions more efficiently, but require compatibility across the client/exporter, protocol ingestion, server storage, and query engine. Do not assume a backend supports native histograms simply because it accepts Prometheus metrics.

### 4.4 Histograms Are Not Summaries

Summaries can export client-calculated quantiles. Those quantiles generally cannot be summed/aggregated accurately across multiple instances. Histogram buckets can be aggregated prior to computing percentiles when sources share boundaries/semantics. If SLOs require fleet-wide p95/p99, verify metric types and aggregations rather than looking only at metric names.

## 5. Checking Units, Temporality, and Bucket Boundaries

Histogram compatibility means more than "the metric arrives." Verify:

- Units are consistent, such as seconds vs. milliseconds.
- Bucket boundaries carry the same meaning and units across services.
- Counts and sums are preserved accurately.
- Temporality is cumulative or delta and handled properly by the exporter/backend.
- Explicit Histogram or Exponential Histogram is sent.
- Whether the backend converts into classic/native histograms or another type.
- Whether aggregation preserves distributions or keeps only summary/quantiles.

If one service records latency in milliseconds while another records seconds under the same metric family/label set, aggregation results can be severely skewed. If boundaries differ, determine how to reconcile them before summing histograms. Do not rename metrics to mask unit mismatches.

## 6. Exemplars: Linking Metric Points to Traces

An exemplar is an observation sample carrying extra metadata, typically the measured value, timestamp, filtered attributes, and trace/span context. For request latency, exemplars let operators click an anomalous point on a histogram and open the trace that produced that observation.

For end-to-end linking to work, every condition must hold:

1. The application records the metric while a valid span is active, or the SDK has the required context.
2. The SDK exemplar reservoir/sampling retains an appropriate exemplar.
3. The metric exporter and protocol preserve exemplars during serialization.
4. Collector receivers/processors/exporters do not strip exemplars.
5. The backend ingests and stores exemplars for that metric type.
6. The trace backend holds the corresponding trace and the UI can build the link.

If any step fails, the metric may still exist without a link to the trace. An exemplar is not a full trace, nor does it guarantee the trace was kept by trace sampling.

### 6.1 Trace Sampling Affects Exemplars

An exemplar may hold a trace ID/span ID from context, yet that trace might not have been exported or may have expired retention. If head sampling drops a trace before recording, the SDK may lack sampled context for exemplars depending on the sampler/reservoir. Even when the trace is recorded, if the metric exporter/backend strips exemplars, links will not appear.

During testing, use a request whose trace is intentionally kept (such as an always-on sampler in a test environment), emit a metric observation inside the span, and verify the exemplar's trace ID exists in the trace backend. Do not use sensitive production data as exemplar test payloads.

### 6.2 Exemplars Are Different from Metric Labels

A Trace ID inside an exemplar should never be promoted to a regular metric label. Labels spawn new time series; exemplars attach context to a sample without forcing every trace to create a separate series. This is why exemplars are effective for latency troubleshooting without exploding per-request cardinality.

## 7. Capability Matrix by Destination Type

The following table is an evaluation framework reflecting common traits, not a guarantee for any specific product or version:

| Capability | OTLP-Native Backend | Prometheus Scrape/Server | Prometheus-Compatible Remote Write | Vendor-Managed Backend |
|---|---|---|---|---|
| Typed attributes | Can retain rich types if backend implements OTLP data model | Typically stringified into labels; check flattening/escaping | Depends on remote-write receiver and exporter capabilities | Depends on vendor ingest API and schema |
| Resource attributes | Can be stored separately as Resource | Usually converted to labels or metadata | Depends on exporter mapping and receiver | Can be kept separate or mapped to dimensions |
| High-cardinality attributes | May be constrained by quotas/index policies | Creates many series/labels and high costs | May be rejected/dropped or inflate series count | Often subject to vendor cardinality limits/billing policies |
| Explicit Histogram | Usually supported if backend implements OTLP Histogram | Can map to classic histogram | Depends on remote-write version/receiver | Depends on metric API and aggregation model |
| Exponential Histogram | Must verify native support | Do not assume preserved intact; may require conversion | Depends on exporter, protocol, and receiver | Depends on vendor/version |
| Prometheus native histogram | Not an identical OTLP data type; requires mapping | Available if server/version/config supports it | Depends on Remote Write protocol/version | Depends on Prometheus ingestion compatibility |
| Exemplars | Can retain OTel exemplars if ingest path supports them | Requires scrape/storage support and exemplar query/UI | Must verify exporter/receiver pass exemplars through | Requires ingest, retention, and trace linking support |
| Trace-to-metric linking | Requires exemplar trace ID/span ID and linked trace backend | Requires exemplar UI and configured trace datasource | Depends on receiver/storage/UI | Often requires configuring trace/metric datasources and tenant mapping |

Populate this matrix for each real destination after testing. Use `PASS`, `PARTIAL`, `DROP/UNSUPPORTED` statuses and record versions/protocols so general standard capabilities are not confused with product-specific behavior.

## 8. OTLP-Native Destinations: What to Verify

OTLP preserves more OTel data model structure than simplified formats, yet backends may still enforce quotas or support only a subset of signals/aggregations.

Verify:

- OTLP/gRPC vs. OTLP/HTTP; supported versions and content types.
- Whether Resource attributes are stored separately and remain queryable.
- Whether Instrumentation Scope name/version/schema URL are preserved.
- Attribute types, arrays, and maximum value lengths.
- Whether Explicit Histograms and Exponential Histograms are ingested.
- Whether cumulative/delta temporality is supported or converted.
- Whether exemplars are retained and queryable.
- Attribute/metric cardinality, retention, and payload size limits.

Collector OTLP exporter example:

```yaml
exporters:
  otlp:
    endpoint: otel-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
```

Endpoints and TLS credentials must match the backend. Success at the OTLP export step only proves the destination accepted the request; query the data back to verify attributes, histograms, and exemplars were stored.

## 9. Prometheus Scrape Destinations

With the Collector's Prometheus exporter, the Collector exposes an exposition metrics endpoint for Prometheus to scrape. Along this path, verify the mapping from the OTLP data model to Prometheus:

- Metric name translation and unit suffixes.
- Attribute-to-label mapping, escaping, and label collisions.
- Whether Resource attributes are promoted to labels.
- Classic/native histogram mapping.
- Whether exemplars appear in exposition and are stored by Prometheus.
- Whether the scrape interval misses samples or increases staleness.

Example flow:

```mermaid
flowchart LR
    A[Spring Boot OTel SDK] -->|OTLP| B[Collector]
    B -->|Prometheus exposition| C[Prometheus scrape]
    C --> D[Prometheus TSDB]
    D --> E[Dashboard / alert]
```

Scraping `/actuator/prometheus` directly while simultaneously ingesting the same metric via OTLP can create two measurement sources. Choose a single ingest path per metric family or distinguish them cleanly so queries do not double-count.

## 10. Prometheus Remote Write Destinations

Prometheus Remote Write is a push protocol from sender to receiver. When the Collector uses the `prometheusremotewrite` exporter, verify both exporter mapping and receiver capabilities. Supporting Remote Write does not imply supporting every newer protocol extension or feature.

Verify:

- Remote Write protocol version supported by both exporter and receiver.
- Whether exemplars are serialized, received, stored, and returned in queries/UIs.
- Whether native histograms are transmitted and preserved.
- Whether label names/values are capped or normalized.
- How out-of-order samples, retries, and duplicate ingestion are handled.
- Authentication, tenant headers, TLS, and quotas.

Minimal configuration example (actual options depend on exporter version):

```yaml
exporters:
  prometheusremotewrite:
    endpoint: https://metrics.example/api/v1/write

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheusremotewrite]
```

Do not assume exemplars or native histograms are supported solely because a Remote Write endpoint returns success. Send a specific fixture containing exemplars/histograms and read it back from the receiver/backend.

## 11. Evaluating Vendor-Managed Destinations

For vendor-managed observability services, review the capability matrix and limits for your exact plan/region/version. Specifically check:

- Attribute allowlists/denylists and maximum indexed attributes.
- Resource mapping and service identity rules.
- Metric name translation, unit normalization, and reserved labels.
- Which histogram types are accepted, stored, and used in percentile calculations.
- Exemplar ingestion, retention, and UI trace linking.
- Whether the trace backend shares the same tenant/project as the metrics backend.
- Cardinality quotas, ingestion limits, retention, and pricing dimensions.
- Whether OTLP Logs/Traces/Metrics are supported uniformly or require separate endpoints.

A vendor may ingest exemplars yet fail to render links if the trace datasource resides in a different project or lacks trace read permissions. Similarly, a backend may ingest histograms while the UI exposes only limited aggregations. Test both the API/query layer and the UI operators will use.

## 12. Testing Attributes with an Intentional Fixture

Create a test span/metric/log with a representative set of fields:

```text
service.name = checkout-api
deployment.environment.name = staging
http.request.method = POST
http.response.status_code = 201
app.feature = checkout-v2
```

After shipping through the Collector to each destination, verify:

1. `service.name` can be filtered and grouped.
2. `deployment.environment.name` is not lost or confused with a span attribute.
3. `http.response.status_code` retains its proper type and value.
4. Custom attribute `app.feature` is kept, escaped, or dropped per known policy.
5. No collisions occur when keys are converted to labels.
6. Sensitive attributes are redacted prior to export.

Try adding a long-valued attribute, an array, and a dotted key to uncover limits/translations. Use synthetic data and inspect results in the backend, not just Collector debug output.

## 13. End-to-End Histogram Testing

Create a test histogram with known observations, such as request durations: 0.01 s, 0.03 s, 0.08 s, 0.15 s, and 0.4 s. Configure explicit boundaries, emit from the SDK, and inspect at the destination:

- `count` must equal the number of recorded observations.
- `sum` must match the total value in the declared unit.
- For OTel explicit Histograms, the sum of `bucket_counts` must equal `count` (buckets contain per-interval counts, not cumulative counts by default). If the destination converts to a Prometheus classic histogram, `_bucket` counts are represented cumulatively and must be non-decreasing with `le`.
- Unit must remain seconds or undergo an intentional conversion.
- Percentile queries must operate over valid histogram buckets/aggregations.
- If testing Exponential Histograms, verify scale, positive/negative buckets, and how the destination converts them.

When comparing two destinations, normalize to the same unit and aggregation. Do not compare a classic histogram directly against an exponential/native histogram without understanding conversion math and precision.

Example percentile query for a classic Prometheus histogram (metric/label names are illustrative):

```promql
histogram_quantile(
  0.95,
  sum by (le, service_name, http_route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
```

If the exporter names metrics or labels differently, adapt the query to the actual exposition. Verify the `le` bucket label and units before putting the query into an SLO.

## 14. Testing Exemplars and Trace Linking

An exemplar test needs to record an observation while a span is active. Logic example:

```java
Span span = tracer.spanBuilder("checkout.calculate-total").startSpan();
try (Scope scope = span.makeCurrent()) {
    requestDuration.record(0.125, Attributes.of(
            AttributeKey.stringKey("http.route"), "/checkout"));
} finally {
    span.end();
}
```

In a test environment, configure a sampler that retains the trace and a compatible metric reader/exemplar reservoir. Exact APIs for configuring exemplar filters/reservoirs depend on the OpenTelemetry Java SDK version; do not assume the default reservoir keeps every observation.

Verify across the chain:

1. The span has a valid Trace ID/Span ID and is exported.
2. The metric data point includes the corresponding exemplar.
3. The exemplar carries the exact Trace ID/Span ID of the active span.
4. Collector exporters/receivers do not strip the exemplar.
5. The backend stores the exemplar and queries return it.
6. The UI opens the matching trace in the proper datasource/tenant.

If step 1 passes but step 2 fails, check the SDK exemplar filter/reservoir and active context. If step 2 passes but the backend lacks exemplars, check the exporter/protocol/receiver. If the backend has the exemplar but links fail to open, check trace retention, datasource mapping, and permissions.

## 15. Testing Matrix per Destination

| Test | OTLP-Native | Prometheus Scrape | Remote Write | Vendor-Managed |
|---|---|---|---|---|
| Resource attributes | Queryable separately | Check conversion to labels/metadata | Check exporter/receiver mapping | Check resource mapping |
| Scalar attributes | Preserve types/values | Check label strings and escaping | Check label translation | Check indexed/custom attributes |
| Array/long values | Check support/limits | Check stringification/drop/truncation | Check receiver limits | Check payload/index limits |
| Explicit Histogram | Count/sum/buckets/unit | Classic/native mapping | Protocol/receiver mapping | Native metric API and query |
| Exponential Histogram | Native support or conversion | Verify conversion/loss | Verify protocol support | Verify vendor/version |
| Exemplar | Stored and queryable | Scrape/storage/query/UI | Remote Write round-trip | Ingest/retention/trace link |
| Trace link | Trace exists and links properly | Trace datasource configured | UI/receiver supports exemplars | Same project/tenant and permissions |
| Cardinality | Quota/index limits | Active series/label limits | Receiver quotas | Vendor quotas/pricing |

Record results clearly as `PASS`, `PARTIAL`, or `UNSUPPORTED`, accompanied by versions and query evidence. Do not extrapolate from a staging version to a different production plan/version.

## 16. Common Causes of Missing Exemplars

- No active span when the metric was recorded.
- Trace context not propagated across an async boundary.
- Sampler dropped the trace or SDK exemplar filter did not select the observation.
- Metric reader/exporter does not support exemplars in the active config.
- A Collector component or protocol bridge stripped exemplars.
- Prometheus scrape/Remote Write receiver does not store exemplars.
- Backend stores exemplars, but the query API/UI does not display them.
- Trace expired retention or resides in a different datasource/tenant.
- Trace ID/Span ID stripped from exemplars due to security policy.

Never work around missing exemplars by adding Trace ID to regular metric labels; that creates high cardinality and is not equivalent to exemplars.

## 17. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Checking only that OTLP endpoint returns success | Unknown whether attributes/histograms/exemplars were stored | Query data back from the backend |
| Promoting all Resource attributes to Prometheus labels | Cardinality and cost growth | Select an allowlist of Resource attributes |
| Assuming typed attributes remain typed in Prometheus | Numeric queries may fail once converted to string labels | Check type mapping and label translation |
| Changing units while keeping old dashboard queries | Skewed latency/SLO numbers | Reconcile units and bucket boundaries |
| Summing histograms with differing boundaries | Inaccurate percentiles | Standardize boundaries or separate aggregations |
| Confusing Summary quantiles with Histograms | Cannot aggregate quantiles accurately across replicas | Use histograms for fleet-wide percentiles |
| Assuming Exponential Histograms always become native histograms | Data may be converted or dropped | Test exact exporter/receiver/backend versions |
| Enabling exemplars when traces do not exist | Metric link opens an empty trace | Check sampling, retention, and trace datasource |
| Using Trace ID as a metric label | Spawns a time series per request | Use exemplars |
| Fanning out to multiple destinations without comparing mappings | Each backend applies different semantics | Run the same fixture and compare per destination |

## Destination Evaluation Checklist

- [ ] Document backend, plan/version, protocol, and Collector exporter/receiver versions.
- [ ] Test Resource attributes, span attributes, and metric data point attributes separately.
- [ ] Test scalar/array types, key escaping, value lengths, and collisions.
- [ ] Assess Resource-to-label conversion and cardinality budgets.
- [ ] Confirm metric name translation, unit suffixes, and label names at the destination.
- [ ] Test Explicit Histogram, Exponential Histogram, and Prometheus native histogram mappings.
- [ ] Confirm count, sum, buckets, units, temporality, and aggregations.
- [ ] Test exemplars end-to-end from SDK through Collector to backend/UI.
- [ ] Confirm exemplar trace ID/span ID resolves to an existing trace.
- [ ] Verify Remote Write protocol version and exemplar/native histogram support if used.
- [ ] Run the same fixture against every destination and record `PASS`/`PARTIAL`/`UNSUPPORTED`.
- [ ] Verify cardinality, quotas, retention, authentication, and tenant mapping.

Compatibility must be verified along the full path, from the Java SDK through the Collector and protocols down to the backend/query UI. OTLP-native destinations tend to preserve richer OTel structures, while Prometheus and Remote Write require mapping attributes to labels and converting histograms into supported formats. Exemplars are only useful when the SDK selects samples, exporters preserve context, backends store them, and the matching traces remain accessible. Using intentional fixtures, querying data back at each destination, and documenting version-specific limits lets teams choose backends without losing semantics or triggering unexpected cardinality growth.