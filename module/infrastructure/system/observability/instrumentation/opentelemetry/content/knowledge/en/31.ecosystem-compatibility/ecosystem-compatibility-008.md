# Distinguishing Protocol Compatibility from Semantic Preservation

A Java/Spring Boot application sending telemetry to a Collector over OTLP gRPC or OTLP/HTTP can connect cleanly, receive successful responses, and still suffer observability failures downstream: the backend stops grouping data by service as before, histograms return different numbers, logs lose links to traces, or an important attribute gets renamed or loses its data type. This is the difference between **protocol compatibility** and **semantic preservation**.

Protocol compatibility answers whether two components can exchange payloads according to supported transports, encodings, and contracts. Semantic preservation answers whether data passing through the SDK, Collector, exporters, and backend still expresses the exact same meaning. A pipeline can satisfy the first condition while failing the second.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Ecosystem Compatibility chapter. It distinguishes OTLP compatibility layers from the semantics of Resource, spans, metrics, logs, and semantic conventions; pinpoints where data can be altered or lost; and outlines fixture-based verification before changing SDKs, Collectors, exporters, or backends.

## 1. Two Different Questions

Consider an application sending OTLP/HTTP to the Collector. The Collector returns a success response, yet latency dashboards drop unexpectedly after migration. Networking and protocol handling may be completely valid; the root cause could be the new backend interpreting histograms differently, a transform dropping buckets, or queries using the wrong temporality.

| Aspect | Protocol Compatibility | Semantic Preservation |
|---|---|---|
| Question | Can payloads be received and decoded? | Does the data still carry the exact same meaning? |
| Scope | Transport, endpoints, encoding, schema/protocol | Resource, signal fields, types, units, context, conventions |
| Evidence | Connections, OTLP responses, receiver accepted | Before/after record and query comparisons |
| Typical failure | Wrong port, TLS, content type, protocol | Broken service grouping, lost exemplars, altered histograms |
| Outcome | Data can be transported | Data can be interpreted and used accurately |

~~~mermaid
flowchart LR
    A["Java SDK / Agent"] --> B["OTLP transport"]
    B --> C["Collector receiver"]
    C --> D["Processors"]
    D --> E["Exporter"]
    E --> F["Backend"]
    G["Protocol compatibility"] -.-> B
    G -.-> C
    H["Semantic preservation"] -.-> A
    H -.-> D
    H -.-> E
    H -.-> F
~~~

Never conclude that data semantics are preserved merely because:
- TCP/TLS connections succeed.
- gRPC or HTTP requests receive success responses.
- The Collector reports receiver accepted.
- The backend displays some records.
- Ingest counts look close to baseline.

Verify both structure and meaning across every hop.

## 2. Compatibility Layers to Evaluate

A telemetry change can be evaluated across these layers:

1. **Transport compatibility:** DNS, ports, TCP/TLS, HTTP/2, proxies, and network routes function.
2. **Protocol compatibility:** gRPC/HTTP, OTLP services/paths, encodings, content types, and message sizes align.
3. **Data model compatibility:** receivers decode Resource, Scope, spans, metrics, logs, events, links, and exemplars accurately.
4. **Semantic compatibility:** field names, types, units, temporality, and conventions express the same meaning.
5. **Pipeline compatibility:** Collector processors/exporters do not unintentionally drop, flatten, rename, or transform fields.
6. **Backend compatibility:** the backend ingests, stores, indexes, queries, and displays required fields.
7. **Operational compatibility:** sampling, retries, queues, retention, access controls, alerts, and dashboards operate as intended.

| Layer | Verification Example | Required Evidence |
|---|---|---|
| Transport | TLS handshake to the new endpoint | Live connection from actual runtime |
| Protocol | OTLP gRPC or HTTP Protobuf | Requests/responses and receiver acceptance |
| Data model | ResourceSpans/ResourceMetrics/ResourceLogs | Payloads or normalized records |
| Semantic | Histogram units/temporality | Comparison using identical measurement fixtures |
| Pipeline | Transform/filter/attributes processors | Outputs before and after each processor |
| Backend | Query traces/logs/metrics | Equivalent query results |
| Operational | Alerts and retention | Canaries, SLOs, and runbooks |

A migration should only be considered complete once all relevant layers are verified.

## 3. OTLP gRPC and OTLP/HTTP Can Be Transport-Compatible Without Proving Semantic Preservation

OTLP defines telemetry representations and transmission methods. Two common transports are:
- OTLP/gRPC: Protobuf over gRPC/HTTP/2.
- OTLP/HTTP Protobuf: Protobuf inside HTTP requests, typically using signal-specific paths.

Common default endpoints are 4317 for gRPC and 4318 for HTTP, though actual configurations may vary.

Java Agent sending gRPC example:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

Java Agent sending HTTP Protobuf example:

~~~bash
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

The Collector can enable both receivers:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Receiving payloads on both paths proves the receiver supports those transports. It does not prove downstream exporters or backends preserve every field and meaning.

### 3.1 A Successful Response Does Not Mean Every Record Was Accepted

OTLP can return partial success details in certain scenarios. Inspect response bodies/statuses and exporter logs rather than checking only for HTTP 200 or completed gRPC calls. Part of a batch may be rejected while the remainder is accepted.

During testing, record:
- Records sent.
- Records accepted by the receiver.
- Records rejected and reasons.
- Records surviving processors.
- Records ingested by the backend.

Do not rely solely on exit codes or one aggregate metric.

## 4. The OTLP Data Model Is a Data Contract

OTLP organizes telemetry by signal and by Resource/Instrumentation Scope. High-level structure:

~~~text
Traces:
  ResourceSpans
    Resource
    ScopeSpans
      InstrumentationScope
      Span[]

Metrics:
  ResourceMetrics
    Resource
    ScopeMetrics
      InstrumentationScope
      Metric[]

Logs:
  ResourceLogs
    Resource
    ScopeLogs
      InstrumentationScope
      LogRecord[]
~~~

All three signals share the same grouping model:
- **Resource:** entity producing telemetry, such as a service/process/container.
- **Instrumentation Scope:** library or instrumentation component emitting telemetry.
- **Record:** specific span, metric data point, or log record.

If a backend flattens or converts these groups, verify that service identity and scope metadata remain distinguishable.

### 4.1 Resource and Instrumentation Scope Are Not Interchangeable

Example:

~~~text
Resource:
  service.name = orders-api
  service.version = 2.3.0
  deployment.environment.name = production

Instrumentation Scope:
  name = io.opentelemetry.spring
  version = 2.1.0
~~~

Resource identifies the service emitting telemetry. Scope identifies the instrumentation library that created the record. If a backend merges scope names into service names or drops Resource attributes, queries by service/version will shift.

Do not modify `service.name` to represent the instrumentation library name. Do not put the agent version into `service.version`; if needed, track it separately under agreed metadata.

## 5. Checking Trace Semantics

A span carries multiple components that must be preserved:
- Trace ID, Span ID, and Parent Span ID.
- Span name and SpanKind.
- Start/end timestamps.
- Attributes.
- Events and event timestamps.
- Links and referenced SpanContexts.
- Status and status description.
- Resource and Instrumentation Scope.

### 5.1 Trace Identity and Parent-Child Relationships

A backend can display spans while dropping parent relationships. The trace still contains records, yet its topology is broken.

Fixtures should generate:
- A root/server span.
- A child/client span.
- A downstream service span.
- An event.
- A link to another context.
- An ERROR span status.

After changing exporters/backends, confirm Trace ID, Span ID, Parent Span ID, and SpanKind remain intact per contract. If the backend assigns internal IDs, there must still be a way to retrieve the original OTLP identities.

### 5.2 Status and Exception Semantics

Span status has a distinct meaning from HTTP response codes:
- UNSET: no explicit status set.
- OK: operation explicitly marked successful.
- ERROR: operation marked as failed.

Backends may render status using different labels, but mappings must preserve the ability to distinguish states. Do not assume every HTTP 4xx maps to span ERROR or every HTTP 5xx is marked identically unless instrumentation is configured that way.

Exception events must also preserve exception type/message per data policy. If exporters or backends drop events, traces may still exist without error evidence.

### 5.3 Events and Links

Events mark points in time inside a span; links describe relationships between span contexts that are not strictly parent-child. A backend storing spans without links can appear to hold valid traces while losing batch/fan-in relationships.

Test event counts, event names, timestamps, attributes, and link Trace ID/Span IDs. Do not check span counts alone.

## 6. Checking Metric Semantics

Metrics are easily misinterpreted when changing backends because data types, temporality, and aggregations directly affect query results.

Common data forms:
- Gauge: measured value at a point in time.
- Sum: aggregated measurements, either monotonic or non-monotonic.
- Histogram: measurement distribution via buckets/count/sum.
- Exponential Histogram: distribution represented in an exponential bucket layout.

### 6.1 Temporality

Two key temporality modes:
- **Cumulative:** data points represent cumulative totals since a start time.
- **Delta:** data points represent the change over an interval.

A backend/exporter misconverting or misinterpreting temporality can double-count counters or lose deltas. Identical metric names with different temporalities do not necessarily yield equivalent results.

Test with a measurement sequence having clear expected values, e.g., a counter incremented by 3 and then by 2:
- Delta: consecutive points have values 3 and 2.
- Cumulative: consecutive points have values 3 and 5.

This is a minimal fixture; account for start timestamps, resets, and aggregations in real implementations.

### 6.2 Histogram Buckets

Histograms must preserve or perform controlled conversion of:
- Count.
- Sum.
- Bucket counts.
- Explicit bucket boundaries or exponential scale/offset.
- Start/end timestamps.
- Temporality.
- Exemplars when present.

If a backend retains count/sum while dropping buckets, percentile queries become unavailable. If bucket boundaries change, p95/p99 values can differ even for identical raw request latencies.

Do not compare two percentiles solely by metric name. Compare aggregation, bucket boundaries, and query functions.

### 6.3 Units and Scale

A metric may be recorded in milliseconds or seconds. If unit metadata is lost or a backend performs inconsistent unit conversions, dashboards can be off by a factor of 1,000.

Semantic conventions and instrument APIs must agree on units. Check:
- Metric name.
- Unit.
- Value type.
- Aggregation.
- Temporality.
- Scale conversion.
- Dashboard axes/thresholds.

Do not patch queries with arbitrary multipliers/divisors before determining whether the discrepancy stems from the instrument, exporter, or backend.

### 6.4 Exemplars

Exemplars can link measurements to a Trace ID/Span ID. A new backend might ingest histograms without storing exemplars or without UI link support. This is a case where protocol and metric ingestion work, yet investigative semantics are lost.

Test exemplars in OTLP output and backend queries/UIs. If unsupported by the backend, document the limitation and alternative investigation workflows.

## 7. Checking Log Semantics

An OpenTelemetry `LogRecord` includes fields:
- Timestamp and ObservedTimestamp.
- SeverityNumber and SeverityText.
- Body.
- Resource and Instrumentation Scope.
- Attributes.
- Trace ID, Span ID, and Trace flags.
- Event name when present.

A backend may ingest log bodies while dropping Trace ID/Span ID, or map `SeverityNumber` into inconsistent text levels. Logs still appear in searches, yet trace correlation capability is degraded.

### 7.1 Body and Attributes

Bodies can be strings or structured values. Exporters/backends may flatten structured bodies into JSON strings or extract them into fields. If queries/dashboards rely on nested keys, verify the mapping.

Attributes carry log record metadata. Do not automatically equate a `trace_id` inside body/attributes with the top-level Trace ID of a `LogRecord`. Correlation must be mapped per the data model.

### 7.2 Timestamps and Severity

`Timestamp` is when the event happened; `ObservedTimestamp` is when the telemetry system observed the record. When logs pass through queues/retries, these two values can diverge substantially.

`SeverityNumber` and `SeverityText` can be mapped from logging frameworks. Test mappings for TRACE/DEBUG/INFO/WARN/ERROR and confirm backend queries do not merge distinct levels unexpectedly.

## 8. Semantic Conventions: Preserving Attribute Meaning

Semantic conventions standardize attribute names and meanings for HTTP, databases, RPC, messaging, runtimes, and other domains. Semantic compatibility is not just keeping string keys identical; it requires preserving:
- Key name.
- Data type.
- Unit.
- Allowed values.
- Applicability scope.
- Meaning and cardinality expectations.
- Deprecated/replaced status when schemas evolve.

For instance, HTTP attributes describe method, route template, status code, and server/client endpoints. If a backend renames or flattens them, dashboards/queries must update mappings accordingly.

### 8.1 Attribute Renames Are Not Always Equivalent Mappings

Suppose a new convention replaces an old key with a new key. A compatibility mapping can bridge a transition period, provided you verify:
- Do both keys carry the exact same meaning?
- Are their data types identical?
- Is the old key referenced in queries/alerts?
- Can both the new and old keys coexist?
- Is there a risk of double-counting if the backend receives both?

Do not map two attributes with different meanings onto the same key simply because their names look similar.

### 8.2 Schema URLs and Versioning

Instrumentation scopes or telemetry payloads can carry a schema URL indicating which convention schema applies. Schema evolution should be treated like a data migration:
- Record before/after versions and schema URLs.
- Define required transforms.
- Test both old and new records.
- Maintain mappings for dashboards/alerts during transition.
- Remove compatibility transforms once old consumers are updated.

Do not assume backends automatically understand all schema URLs or rewrite legacy attributes to newer ones. Verify exact pipeline behavior.

## 9. Data Types and Serialization

An attribute can be a string, boolean, integer, double, array, or key-value structure per the data model. A backend may support only a subset or flatten values into other types.

Example:
~~~text
app.retry.count = integer(3)
app.cache.hit = boolean(true)
app.tags = array(["blue", "priority"])
app.context = key-value structure
~~~

If an exporter/backend turns integers into strings, numeric comparison queries may fail. If arrays are joined into strings, element-wise filters behave differently. If nested structures are flattened, key collisions can occur.

Test data types, null/missing handling, and nested attributes using fixtures. Do not compare only rendered UI text.

### 9.1 Unknown Attributes

One component may pass unknown attributes through, while another drops, renames, or skips indexing them. For critical custom attributes:
- Define an owner and purpose.
- Establish namespace/key conventions.
- Verify data type.
- Verify backend storage/query support.
- Check retention and cardinality.
- Add tests when changing exporters/backends.

Do not rely on a single custom attribute for critical alerting logic without a documented contract and tests.

## 10. The Collector Can Alter Semantics

The Collector is not merely a relay. Processors can:
- Add/upsert/delete Resource or record attributes.
- Filter/drop spans, metrics, or logs.
- Transform bodies, attribute names, or types.
- Tail-sample traces.
- Aggregate or convert signals via connectors.
- Route telemetry to different exporters.
- Batch and shift export timing.

Each processor must be treated as a contract transformation step. Document expected inputs/outputs and test before and after processors.

~~~mermaid
flowchart TD
    A["OTLP input"] --> B["Receiver decode"]
    B --> C["Resource / attributes"]
    C --> D["Filter / transform / sampling"]
    D --> E["Batch / routing"]
    E --> F["Exporter mapping"]
    F --> G["Backend data model"]
    H["Semantic fixture"] -.-> B
    H -.-> D
    H -.-> G
~~~

### 10.1 Transforms Can Preserve Protocol While Changing Meaning

Examples:
- Renaming `http.route` to a custom key while dashboards still query the old key.
- Converting integer status codes into strings.
- Dropping Resource `service.version`.
- Stripping Trace ID from `LogRecord` context.
- Dropping histogram exemplars.
- Filtering spans with an overly broad condition.

The receiver still accepts OTLP and the exporter still sends requests successfully. Yet the semantic contract has changed.

### 10.2 Testing Every Boundary

When transforms are present, capture outputs:
1. After the receiver.
2. After each key processor.
3. Before the exporter.
4. After backend ingestion/querying.

Compare the fixture at each checkpoint to pinpoint the first stage where semantics diverge. Do not dump full production payloads in debug logs; use synthetic data in a test environment.

## 11. Backends Can Display Data Differently Without Changing Payloads

Some differences originate in how backends store and query data:
- Resource attributes flattened into labels.
- Span attributes indexed by an allowlist.
- Histograms downsampled or re-bucketed.
- Structured log bodies parsed into fields.
- Trace IDs displayed with custom prefixes/formats.
- Severities mapped to internal levels.
- Exemplars stored without UI navigation links.

Distinguish among:
- Payloads altered prior to the backend.
- Backend storing data differently.
- Queries/visualizations interpreting data differently.
- UI rendering only a subset.

When investigating, inspect data as close to ingestion as possible and compare against backend queries. Do not change application instrumentation if the issue lies in dashboard mapping.

## 12. Building a Semantic Compatibility Matrix

A matrix helps evaluate each signal and field before swapping components.

| Data | Producer | Collector/Exporter | Backend | Preservation Criterion |
|---|---|---|---|---|
| Resource `service.name` | Java agent/SDK | Preserve Resource | Resource/labels | Stable service name |
| Resource `service.version` | Runtime config | Do not drop | Queryable | Distinguish releases |
| Trace/Span ID | Tracer | Preserve identity | Trace identity | IDs and parent relation intact |
| Span events | Instrumentation | Do not filter outside policy | Event storage | Names/times/attributes intact |
| Span links | Tracer | Preserve links | Link support | Referenced contexts intact |
| Histogram | `MeterProvider` | Do not alter aggregation outside policy | Histogram storage | Equivalent count/sum/buckets |
| Temporality | `MetricReader`/exporter | Intentional conversion | Query semantics | Delta/cumulative accurate |
| Exemplar | SDK | Preserve exemplars | Exemplar support | Trace context opens target trace |
| Log body/severity | Logging bridge | Accurate parse/mapping | Body/level | Accurate content and severity |
| Log Trace ID/Span ID | Active Context | Preserve top-level fields | Correlation | Links logs to traces/spans |
| Semantic attributes | Instrumentation | Versioned transforms | Search/query | Accurate name/type/meaning |

Fill the matrix using these statuses:
- **Preserved:** kept intact.
- **Mapped:** changed intentionally with a verified mapping.
- **Transformed:** documented change in semantics.
- **Dropped:** removed per policy.
- **Unsupported:** target component lacks support.
- **Unknown:** no evidence yet.

Do not mark `Preserved` merely because a field appears with the same name. Verify its type, meaning, and query behavior.

## 13. Designing Semantic Fixtures

A good fixture contains enough structure to surface semantic drift:

### Traces
- Resource with `service.name`/`version`/`environment`.
- Scope with name/version/schema URL.
- Root/server span and child/client span.
- ERROR status.
- Event with timestamp and attributes.
- Link to another `SpanContext`.
- String, integer, boolean, and array attributes.

### Metrics
- Counter/Sum with deterministic delta/cumulative sequence.
- Gauge.
- Histogram with count/sum/buckets.
- Exemplar carrying Trace ID/Span ID.
- Resource and scope metadata.

### Logs
- String body and structured body.
- `SeverityNumber`/`SeverityText`.
- `Timestamp` and `ObservedTimestamp`.
- Trace ID/Span ID/Trace flags.
- Resource, scope, and custom attributes.

Use synthetic identifiers such as `compat-trace-001` in test harness references (real Trace IDs must satisfy format requirements) without real user data.

### 13.1 Expected Normalized Output

Define expected outputs independently of backend UI layout:
- Trace ID/Span ID and parent relationships.
- Resource keys/values/types.
- Metric aggregations/temporality/bucket values.
- Log severity/body/timestamps/correlation fields.
- Event/link identities.
- Attribute types and schema versions.

Compare normalized data rather than dashboard screenshots. UIs can evolve across backend versions, whereas the data contract must be verified directly.

## 14. Pre-Migration Verification Workflow

1. Record producer/SDK/agent versions and Resource configuration.
2. Record protocols, endpoints, Collector distribution, and pipelines.
3. Save an OTLP fixture or test payload with expected outputs.
4. Send the fixture through the current path.
5. Capture output after receivers/processors/exporters.
6. Query the current backend and save normalized results.
7. Switch the fixture to the new path.
8. Compare every signal, field, type, timestamp, and aggregation.
9. Classify differences as Preserved/Mapped/Transformed/Dropped/Unsupported.
10. Confirm dashboards/alerts/query consumers are updated.
11. Run a canary and measure SLOs/costs.
12. Cut over only once every difference has an owner and acceptance sign-off.

### 14.1 Comparing Using Identical Inputs

If two backends receive two separate traffic streams, volume differences may reflect workload differences rather than compatibility. Use the same fixture or the same canary identity over a shared comparison window.

When dual-writing, remember that two copies reaching two backends is expected. Do not query across both backends combined and mistake expected fan-out for an exporter duplicate bug.

## 15. Evaluating Semantic Convention Changes

When upgrading instrumentation or semantic conventions:
- Check deprecated/replaced keys.
- Check types and units.
- Check span naming conventions.
- Check Resource attributes.
- Check database/HTTP/messaging conventions.
- Check queries/dashboards/alerts.
- Check cardinality changes.
- Check data retention and backfills if applicable.

For instance, a new key may replace an old key without being completely equivalent. Create versioned transforms with explicit lifetimes if legacy consumers must be supported temporarily.

### 15.1 Mixed-Version Environments

During rolling deployments, old and new service versions may emit two convention schemas simultaneously. Dashboards should:
- Query both forms during the transition window.
- Avoid double-counting when both keys exist together.
- Distinguish `service.version` from instrumentation scope version.
- Have an explicit end date for compatibility transforms.

Do not keep legacy mappings indefinitely without an owner; they complicate pipelines and become hard to clean up.

## 16. Failure Modes and Detection

| Symptom | Potential Failing Layer | What to Check |
|---|---|---|
| Exporter cannot connect | Transport | DNS, port, TLS, network |
| HTTP 200 yet records missing | Protocol/partial success/pipeline | Response details, receiver, processors |
| Services merged into one | Resource semantics | `service.name` and Resource mapping |
| Trace has spans but loses parent | Trace data model | Parent Span ID, links, transforms |
| Histogram p99 shifts sharply | Metric semantics | Temporality, buckets, units, queries |
| Counter doubles | Temporality/aggregation | Delta/cumulative conversion |
| Logs exist but cannot open traces | Log context mapping | Top-level Trace ID/Span ID |
| Exemplars disappear | Metric/exporter/backend support | OTLP output and backend capability |
| Attributes cannot be queried | Type/indexing/backend | Attribute type, allowlist, index config |
| Alerts fail to fire | Query/semantic drift | Dashboard/alert expressions |
| Ingest bytes drop unexpectedly | Filter/drop/sampling | Collector pipeline counters |
| Backend renders differently though payload is intact | Query/UI mapping | Backend data model and queries |

Each symptom can stem from multiple causes. Use fixtures and boundary inspection to isolate the exact stage introducing the change.

## 17. Defining Acceptance Criteria

A change may permit intentional differences, provided they are documented clearly.

Examples:
- Resource service identity remains intact.
- Trace/Span IDs and parent-child relationships are preserved.
- Status/events/links are preserved or have an approved mapping.
- Metric temporality and aggregation produce equivalent results.
- Histogram buckets/units do not change unexpectedly.
- Exemplars retain trace context if required by the backend.
- Logs preserve body/severity/timestamps and top-level trace context.
- Renamed attributes have explicit versioned mappings.
- Dropped fields are listed with justification.
- Dashboards/alerts/queries are tested.
- Ingestion, storage, latency, and queues stay within budget.

Acceptance criteria must specify mandatory fields, fields allowed to be transformed/dropped, and acceptable variance thresholds. Avoid vague criteria like "data still shows up in the backend."

## 18. Protocol Compatibility and Semantic Preservation Checklist

### Protocol/Transport
- [ ] gRPC or HTTP Protobuf protocol identified.
- [ ] Ports/paths/content types verified.
- [ ] TLS/auth/network/proxies verified.
- [ ] OTLP responses/partial success observed.
- [ ] Receiver distribution/version supports the component.

### Data Model
- [ ] Resource and Scope preserved properly.
- [ ] Trace/Span/Parent IDs intact.
- [ ] Events, links, and statuses preserved.
- [ ] Metric types, temporality, units, and buckets accurate.
- [ ] Exemplars preserved if required.
- [ ] Log bodies, severities, timestamps, and trace contexts accurate.
- [ ] Attribute types and nested values verified.

### Semantic Preservation
- [ ] Semantic convention/schema version recorded.
- [ ] Attribute renames/types/unit mappings verified.
- [ ] Collector processors have documented expected inputs/outputs.
- [ ] Backend query/aggregation semantics are equivalent.
- [ ] Dashboards/alerts verified with fixtures.
- [ ] Dropped/transformed fields have owners and justifications.

### Migration Governance
- [ ] Pre-change baselines and fixtures saved.
- [ ] Canaries/shadow runs compare identical inputs.
- [ ] Quantitative acceptance criteria defined.
- [ ] Rollback plan and compatibility window prepared.
- [ ] Plan in place to retire legacy mappings.
- [ ] SLOs, costs, and data quality monitored.

Protocol compatibility only proves two components can exchange and decode telemetry under a supported contract. Semantic preservation requires that Resource, trace topology, metric aggregations/temporality, log context, semantic attributes, and backend queries retain their exact meaning. Whenever changing SDKs, Collectors, exporters, or backends, verify layer by layer using identical fixtures, compare normalized data, and document every mapping or drop. Only when both protocol and semantic contracts meet their criteria can a telemetry migration be considered compatible.