# Vendor Independence and the Limits of Interoperability

OpenTelemetry (OTel) helps applications generate, process, and transmit traces, metrics, and logs using open interfaces and conventions. As a result, development teams can switch collection systems or observability platforms with minimal changes to application source code. However, OTel does not make every backend equivalent. Two systems that both ingest OTLP may still store, interpret, query, and display data differently.

In Java/Spring Boot applications, a common setup is using the OpenTelemetry API or Java agent to generate telemetry, sending OTLP to the OpenTelemetry Collector, and having the Collector forward data to one or more backends. To design for practical independence, you need to understand which parts are standardized and which parts remain vendor-dependent.

## 1. Distinguishing Independence and Interoperability

**Vendor independence** is the ability to keep most instrumentation code and collection pipelines when changing backend providers. The application depends on open APIs, SDKs, and protocols rather than directly calling a single product's proprietary SDK.

**Interoperability** is the ability of different components to exchange and understand data according to shared contracts. This capability has multiple levels: a system may receive a data packet, parse its structure correctly, and still interpret its meaning or provide features differently from another system.

Distinguish three outcomes:

- **Protocol compatibility:** both sides can exchange data over OTLP or a supported context propagation protocol.
- **Data compatibility:** both sides understand fields, data types, units of measurement, and attribute conventions the same way.
- **Functional equivalence:** both backends provide equivalent storage, querying, sampling, alerting, dashboards, and data retention periods.

OpenTelemetry strongly standardizes the first two layers within its specified scope. It does not guarantee the third layer. Therefore, "being able to send data to another backend" does not mean "all dashboards and alerts will work identically after migrating."

## 2. The Layers That Create Independence

| Layer | OpenTelemetry Shared Contract | Portability Level and Limits |
|---|---|---|
| Instrumentation API | API for creating spans, metrics, and log records; application calls standard interfaces | High if application code uses only the standard API. Code calling an SDK or proprietary API directly remains coupled |
| SDK | Configures providers, samplers, processors, exporters, and data processing | Fairly high when using a compatible SDK; behavior still depends on version, configuration, and SDK features |
| Semantic conventions | Attribute names, meanings, and how resources, spans, metrics, and events are described | Improves shared understanding; differences remain when convention versions change or backends map attributes differently |
| Context propagation | Propagates trace context and baggage across process boundaries, commonly using W3C Trace Context | High when all services and libraries support it; traces can break if one component fails to propagate or overwrites context |
| OTLP | Format and protocol for sending traces, metrics, and logs | High among components supporting the same version and transport; does not guarantee backends keep every field or share query behavior |
| Collector | Receivers, processors, exporters, and telemetry processing pipelines | Creates a neutral transformation and routing point; extensions, configurations, and Collector distributions may differ |
| Backend | Storage, querying, alerting, dashboards, and analytics | Lowest: this is usually the layer with the most vendor-specific characteristics |

You can visualize the responsibility boundaries as follows:

```mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["OpenTelemetry API or Java Agent"]
    B --> C["OpenTelemetry SDK"]
    C -->|"OTLP"| D["OpenTelemetry Collector"]
    D --> E["Backend A"]
    D --> F["Backend B"]
    E --> G["Queries, dashboards, alerts A"]
    F --> H["Queries, dashboards, alerts B"]
```

The application and Collector can keep a stable exchange contract while backends change. Queries, dashboards, and alerting rules typically need to be converted or rewritten at the backend layer.

## 3. Which Parts Usually Migrate Well?

### 3.1. Instrumentation Using the Standard API

When Java code creates spans via the OpenTelemetry API, that code describes application activity without needing to know where the data is ultimately stored.

```java
Tracer tracer = GlobalOpenTelemetry.getTracer("com.example.orders", "1.0.0");

Span span = tracer.spanBuilder("order.reserve").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("order.type", orderType);
    reserveOrder();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

In this example, the span describes a business operation and the `order.type` attribute has a relatively bounded set of values. Libraries that are instrumented and support context can create child spans within the same trace. Application code does not need to call a backend-specific SDK.

When using the OpenTelemetry Java agent, many popular Java libraries can be instrumented automatically. Operations teams can configure the agent and OTLP endpoint outside the application. This reduces manual instrumentation code, though you still need to check the agent version, libraries, framework, and actual integration points.

### 3.2. Transporting Telemetry with OTLP

OTLP (OpenTelemetry Protocol) is the standard protocol for transmitting traces, metrics, and logs to a Collector or OTLP-capable backend. Two common transports are gRPC and HTTP with Protobuf. Commonly used default ports are 4317 for OTLP/gRPC and 4318 for OTLP/HTTP.

Example of configuring a Spring Boot application running with the Java agent:

```bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Configuration can be set via environment variables:

```bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=staging,service.version=1.4.0
```

The service name and resource attributes distinguish services, environments, and versions as data passes through multiple components. In real environments, endpoints must be protected with TLS and appropriate authentication; do not place tokens or secrets in source code or telemetry attributes.

### 3.3. Using the Collector as an Export Boundary

The Collector receives telemetry from applications, processes it through pipelines, and exports it to backends. When applications only send OTLP to the Collector, changing backends often only requires adjusting exporter configuration on the Collector.

Simplified illustrative configuration for a Collector:

```yaml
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
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  otlp/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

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
```

This is an illustrative configuration: endpoints, certificates, authentication, resource limits, and processors must be tailored to the deployment environment. Not every Collector distribution bundles the same set of receivers, processors, and exporters. Confirm that the components used are included in the running build.

The Collector can also filter, add, or normalize attributes, route data to multiple destinations, and apply processing policies. However, transformations must be controlled: accidentally deleting an attribute can break trace correlation, while adding high-cardinality labels can sharply increase storage and query costs.

## 4. Why Does Interoperability Still Have Limits?

### 4.1. A Shared Protocol Does Not Mean Identical Semantics

OTLP standardizes how data is represented and transported. Backends may still have their own rules for field mapping, storage, indexing, querying, or dropping unsupported attributes. A successful export only proves the data was accepted at the protocol level; it does not prove the data was fully interpreted.

For example, two backends both receive a span with an error status, an exception event, and HTTP attributes. One backend may automatically group and surface errors; the other may require custom queries or configuration. The input data is similar, but the analysis experience is not necessarily the same.

### 4.2. Semantic Conventions Have Versions and Scope

Semantic conventions specify names and meanings for attributes used in telemetry, such as information about service, HTTP, database, messaging, and runtime. Using conventions properly helps tools and operators interpret data more consistently.

However:

- Conventions can be updated; attribute names, stability status, and interpretations can change across versions.
- Older and newer instrumentation can emit different attribute names within the same system.
- A backend may recognize only a certain set of attributes or map them onto its own model.
- Custom application-defined attributes do not automatically carry shared meaning across teams or products.

Prefer semantic conventions matching the instrumentation version in use. For custom attributes, use clearly namespaced names, document their meaning, data type, and lifecycle; avoid reusing standard names for a different meaning.

### 4.3. Metrics Models Have Hard-to-Convert Differences

Metrics can differ in instrument type, aggregation, temporality, units, and histogram handling. One backend may store explicit-bucket histograms; another may convert or store them under a different model. That affects percentiles, aggregations, and queries after migration.

Pay attention to cardinality as well. A metric with labels containing user ID, order ID, or full URLs can create a massive number of time series. Backends have different cardinality limits and billing policies, so the same metrics stream can have different costs or completeness.

When switching backends, check at a minimum:

- Metric names, descriptions, and units.
- Instrument types and aggregation methods.
- Cumulative vs. delta temporality.
- Histogram structure and percentile calculation method.
- Label sets, cardinality, and data-dropping policies.

### 4.4. Sampling Affects What Data Can Be Observed

Head sampling decides early whether to keep or drop a trace; tail sampling can decide after the Collector has observed the necessary spans. Once a span has been dropped before reaching the backend, the backend cannot reconstruct that span from remaining data.

Backends may provide their own sampling algorithms, UIs, and policies. If the application, Collector, and backend all perform sampling, clearly define where decisions are made to avoid hard-to-explain retention rates. For tail sampling, evaluate memory, latency, span-gathering completeness, and how spans of the same trace are routed to the same processing instance.

### 4.5. Context Propagation Can Break at Service Boundaries

W3C Trace Context defines how trace context is passed via HTTP headers. When every service and library reads, preserves, and forwards context, traces can connect across services even if each service uses a different backend.

Traces can split when a component:

- Does not support propagation or is not instrumented.
- Creates a new context instead of continuing the received context.
- Drops headers across gateways, message brokers, or queues.
- Uses a different propagation format without compatible configuration.
- Runs asynchronous tasks without propagating context to the appropriate executor or thread.

Baggage can carry supplementary information across services, but its size and contents must be bounded. Do not place passwords, tokens, personal data, or sensitive information into baggage or span attributes. Only accept and forward context from trusted sources according to system policy.

### 4.6. Logs Are Not Automatically Linked the Same Way in Every Backend

OpenTelemetry supports a logs data model and can attach trace ID, span ID, and resource attributes to log records. However, the application must configure an appropriate bridge or appender so logs actually carry context. Backends may map severity, body, attributes, and timestamps in their own way.

Therefore, successfully exporting logs does not guarantee log-to-trace navigation works. Verify that identifier fields are preserved and that the backend supports linking them.

### 4.7. Queries, Alerts, and Dashboards Are Usually Product-Specific

Observability products can differ in:

- Query languages and data aggregation methods.
- Alerting mechanisms, evaluation windows, and missing-data handling.
- How service maps, trace waterfalls, and dependencies are displayed.
- Retention, storage tiers, access permissions, and per-tenant authorization.
- Pricing models based on volume, cardinality, query count, or retention duration.

These configurations generally sit outside the OTLP contract. When changing backends, teams must inventory and migrate them separately.

## 5. Designing Java/Spring Boot Applications to Ease Backend Changes

A portable design should preserve boundaries between business logic, instrumentation, data transport, and backend analytics.

1. **Use the OpenTelemetry API in application code.** Avoid directly calling proprietary tracing or metrics APIs inside business logic. If a vendor-specific feature is required, place it behind a clearly bounded adapter.
2. **Choose a consistent instrumentation strategy.** You can use the Java agent for supported libraries and the manual API for custom business logic. Check for conflicts if simultaneously using an agent, starter, or separately configured SDK.
3. **Standardize resource attributes.** Unify service name, service version, deployment environment, and necessary identifying attributes. Do not use per-request changing values as resource attributes.
4. **Prefer semantic conventions.** Use standard attribute names with accurate semantics; document the convention version and how custom attributes are handled.
5. **Send OTLP to the Collector.** Keep backend endpoints, certificates, and credentials in deployment configuration. The application should not need to know backend queries or storage schemas.
6. **Control context and sensitive data.** Test propagation across HTTP, messaging, and asynchronous tasks; filter secrets before exporting.
7. **Keep configuration under version control.** Store agent, SDK, and Collector configs alongside deployment workflows; document versions and configuration changes.
8. **Test with representative real data.** Verify cross-service traces, metrics, logs, errors, sampling, and key attributes at the receiving destination.

Also avoid having two SDK configurations contend for provider ownership or create duplicate telemetry streams. With Spring Boot, check initialization order, logging setup, and context propagation for the executors, schedulers, or reactive libraries the application uses.

## 6. Evaluation Matrix When Changing Backends

| Area | Questions to Verify | Migration Risk |
|---|---|---|
| Instrumentation | Does application code use only the OpenTelemetry API? Does the agent support the running Java and library versions? | Code edits or instrumentation configuration changes required |
| OTLP | Which signals, transports, and data versions does the new backend support? Are critical fields preserved? | Export succeeds but data is missing |
| Resource and attributes | Are attribute names, types, and meanings preserved? | Loss of filtering or grouping capability |
| Traces | Are parent-child relationships, statuses, events, links, and trace IDs preserved? | Incomplete traces or incorrect relationships |
| Metrics | Are temporality, histograms, units, and cardinality compatible? | Numbers or percentiles shift |
| Logs | Are trace ID, span ID, severity, and timestamps mapped accurately? | Broken log-trace correlation |
| Sampling | Where and by what policy are sampling decisions made? | Missing traces or unexpected retention rates |
| Context propagation | Do headers and context cross all service boundaries? | Fragmented traces |
| Backend features | Have queries, alerts, dashboards, retention, and permissions been migrated? | Operations disrupted even though telemetry arrives |

Do not use "export succeeded" alone as the acceptance criterion. Compare data semantics and the usability of data in realistic diagnostic scenarios.

## 7. Example: Migrating From Backend A to Backend B

Suppose Spring Boot services are sending telemetry directly to backend A. If applications already depend on A's proprietary SDK, migrating may require swapping libraries, modifying instrumentation code, reconfiguring exporters, and testing the entire application.

If the services use the OpenTelemetry API or Java agent and send OTLP to the Collector, the process can be leaner:

1. Inventory the traces, metrics, logs, resource attributes, semantic conventions, and custom attributes currently emitted.
2. Confirm that backend B accepts the required signals over OTLP, along with TLS, authentication, and data limit requirements.
3. Configure the Collector's exporter to point to B. If comparison is needed, you can perform controlled dual routing to both A and B for a period; account for cost, sensitive data, and sampling differences.
4. Generate a test request flow traversing multiple services. Cross-check trace IDs, span relationships, statuses, exceptions, durations, and key attributes.
5. Compare metrics over the same time window, units, and aggregation method; check histograms, percentiles, and cardinality.
6. Check logs containing trace ID and span ID, then confirm log-trace correlation in backend B.
7. Migrate queries, dashboards, alerts, retention, and access permissions; run diagnostic scenarios in parallel before decommissioning backend A.

OTLP configuration on the application side can remain stable while changing export routes at the Collector. This is a major benefit of the neutral boundary. Even so, queries and alerting rules must still be verified separately because they belong to the backend's feature layer.

## 8. Checklist Before Claiming System Independence

- [ ] Business code does not directly call proprietary backend APIs.
- [ ] Applications use the OpenTelemetry API, SDK, or agent with controlled versions.
- [ ] Traces, metrics, and logs are sent over OTLP to a Collector or standards-compliant destination.
- [ ] Resource attributes and semantic conventions are standardized and documented.
- [ ] Context propagation works across HTTP, messaging, and asynchronous tasks.
- [ ] Sampling has a clear, explainable policy.
- [ ] Telemetry attributes contain no secrets and do not create uncontrolled cardinality.
- [ ] Collector receiver, processor, exporter, and security configurations are tested.
- [ ] Tests verify data content in an alternative backend.
- [ ] Queries, dashboards, alerts, retention, and access permissions have a migration plan.

## 9. Conclusion

OpenTelemetry reduces vendor lock-in by standardizing APIs, SDKs, telemetry models, semantic conventions, context propagation, and OTLP. The Collector provides an ingestion and routing point so applications are not tightly coupled to individual backend endpoints.

Limits appear where the shared contract ends: how backends map data, metric models, sampling, querying, alerting, dashboards, retention, and cost. Therefore, the practical goal is to keep instrumentation and telemetry transport sufficiently neutral while explicitly managing backend-dependent parts. A system is only well-migrated when post-migration data preserves its semantics and supports the required operational scenarios.
