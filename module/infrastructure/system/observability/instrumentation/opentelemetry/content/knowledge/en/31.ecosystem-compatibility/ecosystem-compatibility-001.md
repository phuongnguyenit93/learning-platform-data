# Native OTLP vs. Backend-Specific Exporters

OpenTelemetry provides a unified telemetry model and data transport protocol. A Java/Spring Boot application can export traces, metrics, and logs using OTLP to a Collector or an OTLP-capable backend. In some systems, the backend only accepts a proprietary protocol, requires a custom schema, or needs a specialized conversion. In those cases, the Collector can use the corresponding exporter to convert OpenTelemetry data into a format the backend understands.

These two approaches solve the same need but involve different trade-offs. Native OTLP reduces conversion layers and keeps data close to the OpenTelemetry model. A backend-specific exporter can integrate with legacy systems or leverage specialized APIs, but it may rename, flatten, or drop certain semantics. Likewise, a backend supporting OTLP does not mean every signal and field is stored or fully queryable.

This lesson explains how to choose between native OTLP and backend-specific exporters, how data is mapped per signal, how to configure Java/Spring Boot and the Collector, and how to run compatibility tests before migrating or scaling the pipeline.

## 1. The Two Main Export Paths

### 1.1. Native OTLP

OTLP (OpenTelemetry Protocol) is the standard protocol for transmitting OpenTelemetry telemetry. It supports traces, metrics, and logs; payloads are represented using the OpenTelemetry data model and transmitted over gRPC or HTTP/protobuf.

A native OTLP path typically looks like this:

~~~text
Spring Boot application
  |
  | OpenTelemetry SDK / Java Agent
  | OTLP: traces, metrics, logs
  v
OpenTelemetry Collector
  |
  | OTLP exporter
  v
OTLP-capable backend
~~~

The application sends data using the same standard protocol. The Collector can receive, process, and forward data via OTLP without converting to an entirely different telemetry model.

Native OTLP is appropriate when the backend accepts OTLP directly or provides a compatible ingest endpoint. You must verify the protocol, signals, authentication, TLS, and data model features supported by the backend.

### 1.2. Backend-Specific Exporters

A backend may expose a proprietary ingest API or protocol. In that case, the Collector uses an exporter or adapter to translate the data:

~~~text
Spring Boot application
  |
  | OTLP
  v
OpenTelemetry Collector
  |
  | Backend-specific exporter
  | Translate / map / flatten / filter
  v
Backend native ingest API
~~~

A dedicated exporter may convert spans into trace documents, metric data points into time series, or log records into event records matching the backend's schema.

Translation can include renaming fields, mapping data types, changing temporality, flattening Resource attributes, converting status, or dropping fields the backend does not support. These changes must be treated as part of the telemetry contract.

### 1.3. Native OTLP and Backend-Specific Exporters Are Not Two Storage Models

OTLP is a transport protocol and data model at the OpenTelemetry boundary. A backend may still normalize, index, or map the data into its own storage model after receiving OTLP.

Therefore, distinguish between:

- **OTLP ingest:** the backend receives payloads in OTLP format.
- **Backend data model:** how the backend stores, indexes, and displays data.
- **Backend query model:** how users query data after ingestion.
- **Backend-specific exporter:** the component that converts data into a proprietary protocol/schema before the backend receives it.

A successful OTLP endpoint response only confirms the backend accepted the request per the ingest contract. It does not automatically guarantee that all attributes, exemplars, events, or log fields are preserved.

## 2. When to Use Native OTLP

Native OTLP is usually the first choice when the backend fully supports the required signals.

Advantages:

- Uses a single standard protocol for traces, metrics, and logs.
- Reduces conversion logic performed by dedicated exporters.
- Keeps Resource, Instrumentation Scope, and OpenTelemetry fields close to the original data model.
- Makes it easier to switch backends or add export destinations when backends share OTLP support.
- Enables using OTLP from the application to the Collector and from the Collector to the backend.
- Decouples application configuration from each vendor's proprietary ingest API.

Points that still must be verified:

- Does the backend support OTLP/gRPC, OTLP/HTTP, or both?
- Which signals does the backend accept?
- Which OTLP version and OpenTelemetry fields are supported?
- Are exemplars, exponential histograms, log trace context, and Resource attributes supported?
- Are there limits on request size, batch size, rate, or attribute count?
- How are authentication, TLS, compression, and tenant routing configured?
- Does the backend transform Resource or semantic conventions after ingestion?

Do not choose native OTLP solely based on an "OTLP supported" label. Confirm the exact features the service needs to use.

## 3. When a Backend-Specific Exporter Is Needed

A dedicated exporter is appropriate when the backend does not yet support OTLP or requires a specialized ingestion method.

Common scenarios:

- Legacy backends that only accept Prometheus exposition or remote write.
- Log systems that only accept an HTTP event API or a proprietary schema.
- Backends requiring custom field mapping, tenant routing, or special authentication.
- Needing to convert metric types into a specific time-series model.
- A backend feature only available through its native API.
- Gradually migrating from legacy agents/exporters to OpenTelemetry.

A dedicated exporter can reduce backend integration effort, but it introduces an additional layer to maintain and test.

### 3.1. Conversion Risks

| Risk | Example | Mitigation |
|---|---|---|
| Loss of semantics | Span links or events cannot be represented in the target schema | Test field mapping and backend limitations |
| Field renaming | `service.name` becomes a different label | Maintain a mapping contract |
| Loss of data types | Structured log body converted into a string | Verify types and queries after ingestion |
| Metric semantics change | Delta/Cumulative or histogram is converted | Test temporality and aggregation |
| Increased cardinality | Resource attributes flattened into labels | Set allowlists and limit dimensions |
| Lock-in | Configuration depends on a single backend's proprietary API | Place the exporter in the Collector and document it |
| Version drift | Exporter incompatible with a newer Collector | Pin versions and test upgrades |
| Operational complexity | Additional retries, auth, queues, and custom mappings | Monitor the exporter and its failure behavior |

A backend-specific exporter does not inherently lose data. How much data is preserved depends on the component, version, and backend API. Verify with representative records instead of making assumptions.

## 4. Architecture-Level Comparison

| Criterion | Native OTLP | Backend-Specific Exporter |
|---|---|---|
| Protocol | OTLP gRPC or HTTP/protobuf | API/protocol defined by the backend |
| Input data model | OpenTelemetry data model | OpenTelemetry data model prior to conversion |
| Mapping | Typically performed by the backend after ingestion | Performed by the exporter before sending |
| Portability | Higher across OTLP-capable backends | Depends on the exporter and backend |
| Feature support | Depends on the backend's OTLP support | Depends on mapping and proprietary API |
| Configuration | Endpoint, TLS, auth, protocol | Endpoint, auth, schema/mapping, exporter options |
| Troubleshooting | Inspect OTLP and backend ingest | Inspect the conversion layer as well |
| Migration | Usually fewer changes in the app | May require changing the exporter or mapping |
| Lock-in | Lower at the transport layer | Potentially higher at the schema and API layers |

Do not judge solely by the amount of configuration. A dedicated exporter may look simple to configure initially, yet require more effort to maintain semantics during upgrades.

## 5. Configuring Java/Spring Boot to Send Native OTLP

With the Java Agent or SDK exporter, an application can send telemetry to the Collector via OTLP. Example using OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

If using OTLP/HTTP with protobuf:

~~~bash
OTEL_SERVICE_NAME=checkout
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
~~~

The values above are examples for an internal environment without TLS enabled. Production requires configuring TLS, certificates, authentication headers, and appropriate endpoints. With HTTP/protobuf, the general endpoint and signal-specific endpoints have different path-appending rules; consult the documentation of the Java exporter in use before setting signal-specific endpoints.

### 5.1. Applications Should Know the Collector, Not Backend Schemas

When an application exports to the Collector, the Spring Boot configuration does not need to carry the ingest API details of every backend. The Collector handles routing and exporting to the appropriate destination.

This helps:

- Keep application configuration relatively stable when switching backends.
- Manage backend credentials in the Collector or an appropriate secret store.
- Change mappings centrally.
- Decouple the service release lifecycle from the exporter/backend lifecycle.

If applications send directly using a vendor-specific exporter, each service may need its own configuration, and changing backends can impact multiple applications.

### 5.2. Do Not Initialize Multiple Exporters Just to Test a Backend

Configuring an application to send the same signal both directly to the backend and through the Collector can create duplicates and increase network and storage usage. If you need to compare two backends/export paths, use a test environment or a controlled shadow export mechanism with clear identity and retention.

## 6. Configuring the Collector to Forward via Native OTLP

The Collector can receive OTLP and export it via OTLP to the backend.

Example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: false
      ca_file: /etc/otel/certs/backend-ca.pem
    headers:
      api-key: ${env:BACKEND_API_KEY}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

This is an illustrative configuration. Verify that the exporter component exists in the deployed Collector distribution, check the TLS/auth syntax for that version, and confirm the endpoint provided by the backend. Secrets should be supplied via a secret manager or appropriate runtime environment; do not commit API keys into configuration files.

### 6.1. OTLP/gRPC and OTLP/HTTP

Two commonly used transports:

| Transport | Characteristics | What to Verify |
|---|---|---|
| OTLP/gRPC | Uses HTTP/2 and protobuf over gRPC | Port, TLS, proxy, and gRPC support |
| OTLP/HTTP | Uses HTTP with protobuf payload | Signal-specific endpoint/path, status codes, and proxy behavior |

Do not infer the transport solely from the port. Check the receiver/exporter configuration and backend documentation. A proxy or load balancer may support HTTP without forwarding gRPC properly.

### 6.2. Splitting Endpoints by Signal When Required by the Backend

Some backends use different endpoints or authentication for traces, metrics, and logs. The Collector allows declaring separate exporter instances and attaching them to the corresponding pipelines.

If you split exporters, keep processors and Resource normalization compatible across signals. If traces use `service.name=checkout` while metrics are renamed to something else, dashboards and alerts may fail to correlate the same service.

## 7. Converting Metrics to Prometheus Exposition

A common backend-specific integration example is converting OTLP metrics into the Prometheus exposition format.

The Collector Prometheus exporter typically opens an HTTP endpoint for Prometheus to scrape. This is a pull model:

~~~text
Spring Boot
  |
  | OTLP metrics
  v
Collector
  |
  | Prometheus exposition endpoint
  v
Prometheus server
  |
  | scrape /metrics
  v
Time series storage
~~~

Configuration example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:

processors:
  batch:
    timeout: 5s

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    namespace: checkout

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
~~~

This example uses the Prometheus exporter component available in the appropriate distribution. The Prometheus server must be configured to scrape the Collector's endpoint. The exporter endpoint must be protected with a network policy or suitable authentication mechanism if public access is not permitted.

### 7.1. Prometheus Exporter vs. Prometheus Remote Write Exporter

These two components have different delivery models:

- The Prometheus exporter exposes an exposition endpoint for Prometheus to scrape.
- The Prometheus Remote Write exporter pushes metrics to a remote-write endpoint.

Do not configure a Prometheus server to scrape an endpoint if the goal is pushing remote write, and do not treat a scrape endpoint as a push ingest API.

These components may belong to different Collector distributions. Check the component inventory and version before using them in production.

### 7.2. Metric Mapping Must Be Verified

When converting from OTLP metrics to Prometheus:

- Resource attributes may become labels or target metadata.
- Instrumentation Scope may be represented or dropped depending on configuration.
- Metric names may change according to naming conventions.
- Units may be appended to the name or metadata.
- Histograms may become bucket series.
- Temporality and aggregation may be converted.
- Exemplars are only preserved if both the exporter and backend support them.

Do not assume metric names in Prometheus match OTLP names verbatim. Create a mapping contract for critical metrics and verify queries after scraping.

## 8. Mapping Traces, Metrics, and Logs When Changing Exporters

Conversions must be evaluated separately per signal because their semantics differ.

### 8.1. Traces

An OpenTelemetry span has key components:

- Trace ID and Span ID.
- Parent Span ID or parent context.
- Span Kind.
- Name.
- Start/end timestamps.
- Status.
- Attributes.
- Events.
- Links.
- Resource and Instrumentation Scope.

The target exporter must preserve the fields needed for trace trees and investigation. If the backend only stores span name, duration, and tags without preserving links or events, some analytical capabilities will be lost.

Acceptance tests for traces should verify:

1. Trace ID and Span ID are preserved or mapped in a queryable way.
2. Parent-child relationships remain accurate.
3. Span Kind and status are accurately represented.
4. Timestamps and durations do not change units.
5. Resource and critical attributes remain queryable.
6. Events, links, and exception details are preserved per contract, or limitations are explicitly documented.

### 8.2. Metrics

Metrics involve several concepts that cannot be converted by simple renaming:

- Monotonic and non-monotonic Counter/Sum.
- Delta and cumulative temporality.
- Histogram and exponential histogram.
- Explicit bucket boundaries.
- Unit and description.
- Resource, Scope, and data point attributes.
- Exemplars.

An exporter may convert a histogram into multiple bucket series or translate cumulative data into the target format. If the mapping is wrong, rate or percentile queries can produce different results.

Metric tests must verify values, aggregation, temporality, bucket boundaries, labels, and exemplar behavior at the final backend.

### 8.3. Logs

An OpenTelemetry LogRecord includes:

- Timestamp and Observed Timestamp.
- Severity number and severity text.
- Body, which can be a structured data type.
- Attributes.
- Trace ID and Span ID.
- Resource and Instrumentation Scope.
- Event name when present.

A legacy log backend may only accept timestamp, level, message, and tags. In that case, a structured body may be stringified, severity number may be dropped, or trace correlation fields may be renamed.

Check log queries after ingestion to confirm that Trace ID/Span ID remain usable, the body is not unexpectedly distorted, and timestamps retain the right semantics.

## 9. Resource and Semantic Conventions Across the Conversion Layer

Resource attributes identify the source producing telemetry. Keys like `service.name`, `service.version`, `deployment.environment.name`, and `cloud.region` are often vital for dashboards, routing, and cost allocation.

When converted into a backend-specific schema, Resource may be:

- Preserved as a separate object.
- Flattened into labels/fields.
- Converted into host/container metadata.
- Filtered by an allowlist.
- Renamed according to backend conventions.

### 9.1. Maintaining Service Identity

Ensure the same service has a consistent identity across traces, metrics, and logs. If the backend requires different field names, establish an explicit mapping and apply it consistently.

Do not use hostname or Pod UID in place of `service.name` if you want to group replicas of the same logical service.

### 9.2. Semantic Conventions Can Change Across Versions

Semantic conventions evolve and get updated over time. The Java Agent, instrumentation libraries, and Collector may not be upgraded simultaneously.

When upgrading versions, some attributes may be added, renamed, or marked deprecated. Backend exporters or mapping rules might still expect old keys.

Pin versions, document mappings, and run contract tests before rollout. Do not assume every component in the pipeline uses the same semantic convention version.

## 10. Authentication, TLS, and Tenant Routing

Both native OTLP and backend-specific exporters require securing the transport and access permissions.

Verify:

- TLS is enabled and the certificate chain is verified.
- API keys/tokens are retrieved from a secret store or runtime secret.
- Credentials follow least-privilege scope.
- Tenant/project/org routing is properly configured.
- Headers are not logged in raw form.
- The Collector does not expose scrape/debug endpoints to untrusted networks.
- Certificate rotation does not disrupt exports beyond acceptable thresholds.

If a backend exporter uses an auth extension or custom headers, test the configuration against the exact Collector distribution. Do not hard-code secrets in YAML or application images.

## 11. Version Compatibility and Component Management

A pipeline consists of multiple independent versions:

- OpenTelemetry Java Agent.
- OpenTelemetry Java SDK and instrumentation libraries.
- OTLP exporter/protocol implementation.
- OpenTelemetry Collector distribution.
- Collector receiver, processor, and exporter components.
- Backend ingest API and backend data model.

A combination of components may compile and start up yet still exhibit differences in field support or mapping.

Maintain a compatibility matrix:

| Component | Deployed Version | What to Confirm |
|---|---|---|
| Java Agent | Pinned by release | Instrumentation and semantic attributes |
| Java SDK | Pinned by dependency management | API, SDK, and exporter compatibility |
| Collector | Pinned by distribution | Component availability and config schema |
| Exporter | Pinned by Collector build | Signal support and mapping behavior |
| Backend | API/cluster version | OTLP support, limits, and query mapping |

### 11.1. Core vs. Contrib Distributions

Not every Collector distribution contains the same components. A configuration using an exporter included in the contrib build may fail to run when switching to the core distribution.

Before deploying:

- Identify the exact Collector distribution and version.
- Verify the component is built into the binary/container image.
- Validate the config using the exact binary that will be deployed.
- Pin image digests or versions according to release policy.
- Check for breaking changes when upgrading.

### 11.2. Avoid Upgrading Every Layer Simultaneously

If you change the Java Agent, Collector, and backend exporter at the same time, it becomes hard to pinpoint the root cause when semantics shift. Upgrade one layer per wave, run the same telemetry contract suite, and compare before/after output.

## 12. Compatibility Testing Between Native OTLP and Dedicated Exporters

Build a telemetry fixture set representing the semantics that must be preserved.

The fixture can include:

- A trace with a root span, child spans, event, link, error status, and Resource.
- Counter and Histogram metrics, attributes, temporality, and exemplar.
- A log record with structured body, severity, Trace ID/Span ID, and Resource.
- Attributes containing Unicode, numbers, booleans, arrays, or maps if supported by the model/component.
- Records with fields requiring redaction.
- Resource with service/version/environment.

### 12.1. Comparing at the Output Boundary

Send the same fixture through both paths in a test environment:

~~~text
                         +--> Native OTLP backend test
Input telemetry --> Collector
                         +--> Backend-specific exporter test
~~~

Compare the fields belonging to the contract:

- Record count and signal type.
- Trace ID, Span ID, and parent relationship.
- Metric values, unit, aggregation, and temporality.
- Log body, severity, and correlation.
- Resource identity and semantic attributes.
- Exemplars, events, links, and exception fields.
- Redaction and forbidden values.

Do not compare payloads byte-for-byte because encodings and backend schemas can differ. Compare meaning after decoding/querying.

### 12.2. Golden Tests and Tolerance

Golden tests store the expected mapping for a fixed fixture. When upgrading an exporter, re-run the fixture and review the differences.

Allow tolerance for unstable fields such as ingest timestamps or backend-generated IDs. Do not relax tolerances for Trace ID, Span ID, metric values, units, status, or privacy fields if they are part of the contract.

### 12.3. Load and Failure Testing

Beyond correctness, test:

- Batch size and request rate.
- Retry/backoff when the backend is unavailable.
- Queue growth and dropped records.
- Rate limits/429 and 5xx responses.
- Oversized payloads.
- Authentication failures.
- Shutdown/flush behavior.
- Duplicate risk when responses are lost.

Dedicated exporters may have different retry behavior than the OTLP exporter. Verify this per component.

## 13. Exporter Selection Process

Decisions can follow this sequence:

1. Determine whether the backend supports OTLP ingest for each signal.
2. Check whether the backend preserves the required semantics.
3. If OTLP satisfies the contract, prefer native OTLP.
4. If the backend only accepts a proprietary protocol/schema, select a supported exporter or adapter.
5. Define mapping, field loss, and conversion rules.
6. Place conversions in the Collector if centralized management is desired and to avoid vendor-specific config in individual services.
7. Write compatibility tests for each signal.
8. Measure CPU, memory, network, queue usage, and backend ingest cost.
9. Pin versions and configure a rollback path.
10. Only shift traffic after tests and dashboards confirm correct output.

### 13.1. Quick Decision Table

| Situation | Appropriate Approach |
|---|---|
| Backend fully accepts OTLP for all three signals | Native OTLP |
| Backend accepts OTLP traces, while metrics/logs need separate APIs | Combine exporters per signal and test each mapping separately |
| Prometheus scrapes metrics | Prometheus exporter endpoint |
| Metrics backend only accepts remote write | Prometheus Remote Write exporter if supported by the component/version |
| Legacy backend does not accept OTLP | Backend-specific exporter or adapter in the Collector |
| Frequent backend switching needed | Keep OTLP as the boundary and isolate custom mappings in the Collector |
| Backend supports OTLP but drops required fields | Check backend capabilities; use an adapter only if its mapping preserves required semantics |

Not every backend-specific exporter supports every signal. Select exporters based on component inventory, signal support, and specific versions.

## 14. Troubleshooting When Changing Export Paths

| Symptom | Possible Cause | How to Check |
|---|---|---|
| OTLP connection refused | Wrong endpoint/port or receiver not enabled | Check Collector/backend receiver and network |
| gRPC errors through proxy | Proxy does not support HTTP/2 or route config is wrong | Check protocol and load balancer |
| HTTP 401/403 | Wrong credentials or tenant scope | Check auth extension/headers and permissions |
| TLS handshake failure | Wrong CA, hostname, or certificate chain | Check trust store and server certificate |
| Traces arrive but metrics do not | Backend/exporter does not support metrics or pipeline is not wired | Check signal pipeline and component support |
| Logs lose Trace ID | Backend mapping drops trace context fields | Check log schema after ingestion |
| Broken span tree | Parent Span ID or Trace ID not preserved | Compare output trace graph |
| Different histogram results | Buckets/temporality/aggregation converted | Inspect data points and backend queries |
| Metric names changed | Prometheus naming/mapping rules | Document mapping and update query contracts |
| Cardinality spike | Resource attributes flattened into labels | Check label sets and allowlists |
| Exemplars missing | Exporter/backend unsupported or stripped | Check at each pipeline boundary |
| Duplicated data | Both direct export and Collector export reach the backend | Check exporter topology and routing |
| Collector fails to start | Component missing from distribution or invalid config | Validate using the exact binary/version |

## 15. Deployment Checklist

- [ ] Confirm the backend accepts OTLP for each signal.
- [ ] Verify gRPC/HTTP protocol and endpoints/paths.
- [ ] Confirm the backend preserves necessary Resource and semantic attributes.
- [ ] Verify span hierarchy, events, links, and status after ingestion.
- [ ] Verify metric types, units, temporality, histograms, and exemplars.
- [ ] Verify log body, severity, timestamps, and Trace ID/Span ID.
- [ ] If using a dedicated exporter, document mappings and field loss.
- [ ] Place exporters in the Collector when centralized management is needed.
- [ ] Confirm components exist in the Collector distribution/version.
- [ ] Secure TLS, credentials, and tenant routing.
- [ ] Pin Java Agent, SDK, Collector, exporter, and backend versions.
- [ ] Run golden/contract tests for all three signals.
- [ ] Run load and failure tests for queues/retries/exports.
- [ ] Verify there is no unintended direct+Collector duplicate path.
- [ ] Measure resource usage and costs across the application, Collector, network, and backend.
- [ ] Have a rollback path and verification dashboards ready after switching.

## 16. Hands-On Exercise: Comparing Two Export Paths

A checkout service sends traces, metrics, and logs to the Collector. Set up two test environments:

- Path A: The Collector exports native OTLP to an OTLP-capable test backend.
- Path B: The Collector uses a dedicated exporter to convert metrics to Prometheus exposition; traces and logs continue using their compatible destinations.

Steps:

1. Generate one successful checkout request and one payment timeout request.
2. Collect traces, metrics, and logs from each path.
3. Compare Resource identity and service attributes.
4. Inspect trace IDs, parent relationships, status, events, and exceptions.
5. Inspect metric names, units, values, histogram buckets, and labels.
6. Inspect log bodies, severity, and trace correlation.
7. Check exemplars if the export path/backend supports them.
8. Send metric dimensions containing route templates and verify no unique IDs are emitted.
9. Inject endpoint/auth errors to test retry and error reporting.
10. Document which fields are preserved, renamed, flattened, or unsupported.
11. Measure records/second, bytes/second, CPU, memory, queue depth, and export latency.
12. Choose the path that meets the telemetry contract with acceptable cost and operational complexity.

The report should distinguish three outcomes:

- **Transport compatibility:** data reaches the endpoint.
- **Semantic compatibility:** data after ingestion retains accurate meaning and remains queryable.
- **Operational compatibility:** auth, retries, queues, scaling, monitoring, and upgrades function as required.

An endpoint accepting a payload only proves transport compatibility. Mark a path as fully compatible only when all three categories pass.

## Conclusion

Native OTLP provides a standard boundary across the application, Collector, and backend, reducing reliance on proprietary protocols. Backend-specific exporters are useful for integrating legacy APIs or converting to a target schema, but they add mapping logic and a compatibility surface that must be tested. The right decision depends on actual signal support, semantic preservation, components/versions, security, operations, and cost. For Java/Spring Boot, keeping OTLP at the application boundary and managing conversions centrally in the Collector generally makes backend changes more controllable, provided the traces, metrics, and logs contract is verified after ingestion.