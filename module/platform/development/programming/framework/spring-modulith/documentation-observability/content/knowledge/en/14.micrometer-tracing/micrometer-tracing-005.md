# Choosing a Tracer Based on Observability Infrastructure

## 1. The Tracer Selection Problem in a Spring Modulith Application

A Spring Boot application using **Spring Modulith** may contain application modules such as `orders`, `inventory`, `payments`, and `notifications`. When a request passes through multiple modules, the development team wants to track the request path, time spent in each module, listener failures, and the connection between logs and traces.

Spring Modulith can create **observations at application module boundaries**. Micrometer Observation is a neutral instrumentation layer; to turn those observations into distributed traces and ship them to a monitoring system, the application needs a tracer implementation paired with a compatible exporter/reporter.

In the **Micrometer tracing** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, this lesson answers **"Choosing a tracer based on observability infrastructure."** The focus is not on picking a library by popularity, but on assembling the right layers: Spring Boot/Micrometer, tracer bridge, exporter, and the trace backend already in your system.

After completing this lesson, you will be able to:

- Distinguish between Micrometer Tracing, tracer implementation, bridge, exporter, and backend.
- Choose OpenTelemetry or OpenZipkin Brave based on your collector/backend and operational requirements.
- Pick the right dependencies for Spring Boot 3.5 and Spring Boot 4.2.
- Avoid putting two tracer bridges on the same classpath and avoid deprecated exporters.
- Configure sampling, endpoints, resource/service names, and trace propagation.
- Verify module spans, log correlation, and traces in the backend.

## 2. First, Distinguish the Layers in the Tracing Pipeline

The terms "tracer," "exporter," and "backend" are often used interchangeably, yet they are distinct components:

| Component | Role | Example |
| --- | --- | --- |
| **Micrometer Observation** | API to create an observation once, handled by both meter handlers and tracing handlers. | Observation for a call into the `inventory` module. |
| **Micrometer Tracing** | Unified facade/API for applications to work with tracing. | `Tracer`, `Span`, `BaggageInScope`. |
| **Tracer implementation** | Manages span lifecycle, context, sampling, and propagation. | OpenTelemetry SDK or Brave. |
| **Bridge** | Connects Micrometer Tracing to a tracer implementation. | `micrometer-tracing-bridge-otel` or `micrometer-tracing-bridge-brave`. |
| **Exporter/reporter** | Packages and ships spans out over a specific protocol/destination. | OTLP exporter or Zipkin reporter. |
| **Collector/agent** | Receives telemetry and may process, filter, enrich, or forward data. | OpenTelemetry Collector. |
| **Trace backend** | Stores, queries, and displays traces. | Zipkin, Grafana Tempo, Jaeger, or a vendor observability platform. |

Overall flow:

```mermaid
flowchart LR
    A["Spring Modulith<br/>module observation"] --> B["Micrometer Observation"]
    B --> C["Micrometer Tracing handler"]
    C --> D["Micrometer Tracing bridge"]
    D --> E["Tracer implementation<br/>OpenTelemetry or Brave"]
    E --> F["Exporter / reporter"]
    F --> G["Collector (if present)"]
    G --> H["Trace backend / UI"]
```

Spring Boot Actuator provides dependency management and auto-configuration for Micrometer Tracing. When tracing is configured, `TracingAwareMeterObservationHandler` is registered on `ObservationRegistry` to convert observations into spans. Spring Modulith provides observations carrying module metadata; the tracer is responsible for creating and reporting spans.

**Micrometer Tracing is not a storage backend.** Installing a bridge without an exporter/reporter and a trace receiver means you cannot open a dashboard to view data. Conversely, having Zipkin or Tempo running is not enough if the application does not create and ship spans.

## 3. Two Tracers Supported by Micrometer Tracing

Micrometer Tracing currently supports two main tracer implementations:

| Tracer | Characteristics | Typical Infrastructure Pairings |
| --- | --- | --- |
| **OpenTelemetry** | Open standard, broad ecosystem; includes SDK, API, propagators, and many exporters. | OTLP Collector, Tempo, Jaeger, and OTLP-compatible platforms. |
| **OpenZipkin Brave** | Lightweight tracer tied to the Zipkin ecosystem; integrates well when an organization already uses Brave/Zipkin. | Zipkin reporter and Zipkin backend. |

### 3.1. OpenTelemetry

Choose OpenTelemetry when:

- Your organization already runs an **OpenTelemetry Collector** or wants to standardize telemetry shipping via **OTLP**.
- Multiple services or teams use different languages/frameworks and need a shared protocol.
- You want to reduce coupling to a single backend; a collector can route data to the appropriate backend.
- Your observability infrastructure is built on OpenTelemetry semantic conventions, resource attributes, and ecosystem tooling.

With Spring Boot 4.2, the option directly documented by Spring Boot is **OpenTelemetry with OTLP** via the `spring-boot-starter-opentelemetry` starter. Traces are sent to a collector exposing an OTLP endpoint, and the collector/backend handles storage and visualization.

### 3.2. OpenZipkin Brave

Choose Brave when:

- The existing system already uses **Zipkin** and you want a simple setup with fewer intermediate components.
- Java services already use Brave or require compatibility with existing Zipkin infrastructure.
- Operations teams are already familiar with Zipkin reporters, endpoints, and Zipkin trace queries.

With Spring Boot 4.2, Spring Boot documentation provides the `spring-boot-starter-zipkin` starter for Brave + Zipkin. This is a good fit when Zipkin is the primary destination.

### 3.3. Choose Only One Bridge

If declaring Micrometer Tracing dependencies manually, place only **one** bridge on the runtime classpath:

```groovy
// OpenTelemetry bridge
runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'

// Or Brave bridge
runtimeOnly 'io.micrometer:micrometer-tracing-bridge-brave'
```

Do not add both bridges to the same application just as a "backup." They are two different implementations of the same abstraction; having both present can make auto-configuration ambiguous, cause bean conflicts, or produce unpredictable behavior. Pick the appropriate tracer and configure the matching exporter.

## 4. Choosing by Trace Backend and Protocol

A practical decision starts with the question: **what protocol does the infrastructure accept traces over?**

| Existing Infrastructure | Typically Appropriate Choice | Rationale |
| --- | --- | --- |
| OpenTelemetry Collector accepting OTLP | OpenTelemetry + OTLP | Speaks the collector's native standard protocol directly. |
| Grafana Tempo accepting OTLP | OpenTelemetry + OTLP | Avoids tying the app to a Tempo-UI-specific exporter. |
| Jaeger accepting OTLP | OpenTelemetry + OTLP | Can send via collector or infrastructure OTLP endpoint. |
| Zipkin as the sole backend, simple setup needed | Brave + Zipkin | Spring Boot provides a directly integrated starter. |
| Zipkin, but want to stay on OpenTelemetry | OpenTelemetry + OTLP to collector/Zipkin OTel module | Avoids relying on OpenTelemetry's deprecated Zipkin exporter. |
| Vendor observability platform accepting OTLP | OpenTelemetry + OTLP | Uses a collector or OTLP endpoint per vendor guidance. |
| Legacy app already using Brave | Brave + matching reporter | Minimizes tracer churn when migration is not needed. |

**Do not choose a tracer based solely on dashboard UI.** You must confirm which protocols the backend accepts, which exporters remain supported, whether a collector is needed for authentication/transformation/batching, and which trace context propagation standards neighboring services use.

### 4.1. Important Note on Zipkin and OpenTelemetry

In Spring Boot versions prior to 4.2, OpenTelemetry could use `opentelemetry-exporter-zipkin` to send directly to Zipkin. However, OpenTelemetry's Zipkin exporter has been deprecated because the OpenTelemetry project discontinued maintenance of that component; Spring Boot 4.2 removed the corresponding auto-configuration.

If your infrastructure uses Zipkin:

- **Simpler path:** use Brave + Zipkin.
- **Want to stay on OpenTelemetry:** use OpenTelemetry + OTLP, and let a collector or the Zipkin OTel module ingest OTLP.

Do not start a new project by pairing OpenTelemetry with a discontinued Zipkin exporter just because an outdated example still exists on the Internet.

## 5. Choosing Dependencies by Spring Boot Version

Dependencies vary by Spring Boot release line. This is the area requiring the most care when copying configuration across projects.

### 5.1. Spring Boot 4.2: Dedicated Starters

Per Spring Boot 4.2 documentation, the two common combinations have dedicated starters:

| Choice | Tracing Dependency |
| --- | --- |
| OpenTelemetry + OTLP | `org.springframework.boot:spring-boot-starter-opentelemetry` |
| Brave + Zipkin | `org.springframework.boot:spring-boot-starter-zipkin` |

Gradle example when choosing **OpenTelemetry + OTLP**:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    // Spring Modulith creates module observations at runtime.
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    // Spring Boot 4.2: Micrometer Tracing + OpenTelemetry + OTLP.
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

If choosing **Brave + Zipkin**, replace the OpenTelemetry starter with:

```groovy
runtimeOnly 'org.springframework.boot:spring-boot-starter-zipkin'
```

These two tracing starter snippets are **mutually exclusive alternatives**—do not declare both. The example assumes the project uses compatible Spring Boot dependency management and the Spring Modulith BOM; there is no need to pin individual versions if the BOM manages them.

Example OpenTelemetry + OTLP configuration:

```yaml
spring:
  application:
    name: shop-backend

management:
  tracing:
    sampling:
      probability: 0.1
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: "http://otel-collector:4318/v1/traces"
```

Example Brave + Zipkin configuration:

```yaml
spring:
  application:
    name: shop-backend

management:
  tracing:
    sampling:
      probability: 0.1
    export:
      zipkin:
        endpoint: "http://zipkin:9411/api/v2/spans"
```

These are two **separate configurations for two distinct choices**. The endpoint must match the HTTP/gRPC transport, URL, and authentication of the running infrastructure. If the collector uses TLS or tokens, configure SSL/headers via project properties and secret management; never commit credentials into configuration files.

### 5.2. Spring Boot 3.5: Declaring Bridge and Exporter

In Spring Boot 3.5, the standard assembly adds Actuator, a bridge, and the corresponding exporter/reporter.

OpenTelemetry + OTLP:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-otel'
    runtimeOnly 'io.opentelemetry:opentelemetry-exporter-otlp'
}
```

Brave + Zipkin:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-observability-core'

    runtimeOnly 'io.micrometer:micrometer-tracing-bridge-brave'
    runtimeOnly 'io.zipkin.reporter2:zipkin-reporter-brave'
}
```

OTLP configuration in Spring Boot 3.5:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
  otlp:
    tracing:
      endpoint: "http://otel-collector:4318/v1/traces"
```

Zipkin configuration in Spring Boot 3.5:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
  zipkin:
    tracing:
      endpoint: "http://zipkin:9411/api/v2/spans"
```

In both examples, the Spring Boot BOM manages compatible Micrometer/Spring Boot and dependency versions. Do not manually bump a bridge or exporter to a newer version incompatible with the BOM.

### 5.3. Property Reference Table

| Item | Spring Boot 3.5 | Spring Boot 4.2 |
| --- | --- | --- |
| OpenTelemetry + OTLP | `management.otlp.tracing.*` | `management.opentelemetry.tracing.export.otlp.*` |
| Brave + Zipkin | `management.zipkin.tracing.*` | `management.tracing.export.zipkin.*` |
| Sampling probability | `management.tracing.sampling.probability` | `management.tracing.sampling.probability` |
| OpenTelemetry bridge | `micrometer-tracing-bridge-otel` | Starter `spring-boot-starter-opentelemetry` |
| Brave bridge | `micrometer-tracing-bridge-brave` | Starter `spring-boot-starter-zipkin` |

Do not mix Boot 3.5 and 4.2 property namespaces. If a property fails to bind, the application may still start up, yet the exporter will not send to the endpoint you intended.

## 6. How Do Micrometer Tracing and Spring Modulith Work Together?

Spring Modulith Observability Core instruments application module entry points and creates **Micrometer Observations** with module metadata. When Spring Boot has Micrometer Tracing and an appropriate tracing handler, those observations can become spans.

A typical flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders module
    participant I as inventory module
    participant M as Micrometer Observation
    participant T as Tracer
    participant X as Exporter / Collector
    C->>O: POST /orders
    O->>M: Module observation
    M->>T: Start/stop span
    O->>I: Call inventory API
    I->>M: Module observation
    M->>T: Start/stop span
    T->>X: Export spans
```

In the trace backend, module-boundary spans can carry tags such as:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Identifier of the invoked module. |
| `module.name` | Display name of the module. |
| `module.invocation-type` | Invocation type, e.g., bean or event listener. |
| `module.method` | Method at the module entry point. |

**The chosen tracer does not change the meaning of module tags.** It determines how spans are created, context is managed, and data is exported. Thus, you can change the backend/tracer to match operational architecture while keeping module instrumentation based on Micrometer Observation, provided the configuration and semantics are supported.

### 6.1. Module Graph vs. Trace Backend

- The **module graph** from Spring Modulith Documenter or Modulith Actuator shows modules and dependencies in the structural model.
- **Event metrics** show how many times domain events were published by module and event type.
- **Module spans** show instrumented module entry points in recorded traces.
- The **trace backend** stores and enables searching journeys/spans.

Zipkin/Tempo/Jaeger do not generate a module graph automatically; Module Actuator does not replace a tracer either. Combine tools according to the specific question you need to answer.

## 7. Sampling, Propagation, and Operational Cost

### 7.1. Sampling Is Not Error Rate

Spring Boot defaults to sampling **10%** of requests to avoid generating excessive traces. You can adjust this with:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

A value of `1.0` equals 100% sampling, suitable for local environments or low-traffic exercises. Production typically needs balancing traffic volume, storage cost, investigation requirements, and collector/backend sampling strategies. Sampling 10% **does not mean 10% of requests failed**; it is the fraction of traces selected for collection.

When using OpenTelemetry on Spring Boot 4.2, you can configure samplers via `management.opentelemetry.tracing.sampler`, such as a parent-based sampler. Keep sampling decisions consistent across a trace so participating services do not arbitrarily keep or drop different segments.

### 7.2. Propagation Must Be Compatible Across Services

For traces to cross HTTP, use Spring Boot auto-configured builders such as `RestClient.Builder` or `WebClient.Builder` (and `RestTemplateBuilder` in supported versions). Constructing clients manually without instrumentation can prevent trace headers from being injected automatically.

If one service emits W3C Trace Context while the receiving service only reads B3, the trace can split. Align propagators or configure compatible consume/produce formats across participating services. In Spring Boot, review `management.tracing.propagation.*` properties and documentation for your version.

For asynchronous events or message brokers, ensure trace context is injected/extracted via message headers. `ContextPropagatingTaskDecorator` helps transfer context across threads inside the same JVM; it **does not automatically propagate context over the network**.

### 7.3. Resource Attributes and Service Names

Set `spring.application.name` clearly so the trace backend distinguishes services:

```yaml
spring:
  application:
    name: shop-backend
```

A single `shop-backend` process may contain multiple modules such as `orders`, `inventory`, and `payments`. **Service name** identifies the service/process; `module.identifier` identifies the module inside the service. Do not assign each module a separate service name if they still run inside the same application without independent deployment boundaries, unless your organization's observability model explicitly requires it.

## 8. Process for Choosing a Tracer in a Real Project

Follow these steps in order to avoid adding dependencies by guesswork:

1. **Identify the Spring Boot version:** inspect the BOM/plugin and running line (e.g., 3.5 or 4.2). This dictates artifacts and property namespaces.
2. **Identify the backend/collector:** does the backend accept OTLP or the Zipkin API? Is there an intermediary collector/agent? What are the endpoint, transport, TLS, and auth details?
3. **Select the tracer:** OTLP/multi-backend setups typically favor OpenTelemetry; pure Zipkin setups can use Brave + Zipkin.
4. **Pick exactly one bridge/starter:** avoid putting both the OTel bridge and Brave bridge on the classpath.
5. **Add Spring Modulith instrumentation:** include `spring-modulith-observability-core` or the Insight starter if module observations are desired.
6. **Configure endpoint and sampling:** verify endpoint reachability from runtime, authentication, and sampling rate.
7. **Verify propagation:** use auto-configured HTTP builders; verify executors or brokers for async flows.
8. **Send a test request:** query traces by service name and inspect HTTP spans and module entry spans.
9. **Verify metadata:** confirm `module.identifier`, `module.invocation-type`, and `module.method` appear as expected.
10. **Evaluate operations:** monitor queue/export errors, dropped spans, export latency, retention, sampling, and backend access controls.

### 8.1. Short Decision Matrix

| Question | If the Answer Is "Yes" |
| --- | --- |
| Has the organization standardized on OpenTelemetry/OTLP? | Choose OpenTelemetry + OTLP. |
| Does the backend/collector accept OTLP? | Choose OpenTelemetry + OTLP. |
| Only Zipkin exists and a simple config is desired? | Choose Brave + Zipkin. |
| Using Spring Boot 4.2 and want OTel sent to Zipkin? | Send OTLP to the Zipkin OTel module/collector or choose Brave + Zipkin; do not use the removed OTel Zipkin exporter. |
| Multiple languages and multiple backends? | Prefer standardizing on OTLP/collector. |
| Already running a stable Brave setup? | Keep Brave if there is no driver to switch; plan a separate migration when needed. |

## 9. Verifying That Traces Were Sent Successfully

### 9.1. Application-Side Checks

- Does the runtime classpath include the right starter/bridge and exporter?
- Are two tracer bridges present simultaneously?
- Is Spring Modulith observability core present at runtime?
- Do startup logs show any auto-configuration, endpoint, TLS, or authentication errors?
- Is sampling dropping the test trace?
- Was the HTTP client built with an instrumented builder?

### 9.2. Collector/Backend-Side Checks

1. Confirm the collector/backend is running and listening on the right endpoint/port.
2. Check collector logs to see whether OTLP/Zipkin spans are received or rejected.
3. Search by `service.name`/service name and the test request time window.
4. Open the trace and inspect `traceId`, parent/child spans, or links.
5. Open a module entry span and inspect module tags and duration.
6. If the trace shows only an HTTP span, inspect Spring Modulith instrumentation and bean API call sites.
7. If no traces appear, inspect sampling, exporter endpoint, network/TLS/auth, and queue/export errors.

### 9.3. Reading Correlation IDs in Logs

Spring Boot can populate `traceId` and `spanId` into MDC so correlation IDs appear in logs. Once traces export successfully, you can search logs sharing the same trace ID to read exceptions and business events. However, log correlation relies on context propagation; logs missing an ID are insufficient to conclude a request produced no trace.

## 10. Common Tracer Selection Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| App fails to start or has multiple tracer beans | Both bridges (OTel and Brave) are on the classpath | Choose one bridge/starter; inspect the dependency tree. |
| Observations exist, but backend has no traces | Missing tracer bridge or exporter/reporter | Verify the full pipeline from Micrometer to backend. |
| On Boot 4.2, OTel Zipkin exporter fails to work | OTel Zipkin exporter support was removed from Boot 4.2 | Send OTLP to a collector/Zipkin OTel module or use Brave + Zipkin. |
| On Boot 3.5, endpoint configured using Boot 4.2 style | Wrong property namespace | Use `management.otlp.tracing.*` or `management.zipkin.tracing.*` as applicable. |
| Backend receives traces, but no module spans | Missing Modulith observability core, call bypassed instrumented entry, or sampling | Check dependencies, module API, instrumentation, and sampling. |
| Trace covers only part of the services | Incompatible propagation, uninstrumented HTTP client, or missing broker inject/extract | Standardize W3C/B3, use auto-configured builders, and instrument transports. |
| Trace not found in UI | Dropped by sampling, wrong service name/time range, or collector not receiving | Check sampling, resource attributes, exporter logs, and collector. |
| Backend overloaded | Sampling too high, excessive spans, unsuitable retention/export | Lower sampling, limit span attributes, and tune collector/backend. |
| Logs have trace ID, but backend has no trace | MDC copied independently, exporter failure, or trace unsampled | Inspect tracer context and export; do not rely solely on MDC. |

## 11. Security and Data Inside Traces

Traces can contain URLs, method names, module identifiers, exceptions, attributes, and baggage. Before selecting a backend, evaluate:

- Who has access to the trace UI and API?
- In which region is data stored, and what is the retention period?
- Are TLS, authentication, and secret management configured for the exporter?
- Could span attributes/baggage expose user IDs, tokens, emails, or payloads?
- Are attribute counts and lengths bounded to avoid unexpected costs?

Do not put passwords, access tokens, payment data, or full business payloads into spans. If you need correlation to a transaction, use permitted technical IDs and proper access controls; do not treat baggage as an arbitrary data store.

## 12. Key Takeaways

Micrometer Tracing is the **facade layer**; OpenTelemetry and Brave are **tracer implementations**; a bridge connects Micrometer to the tracer; and an exporter/reporter ships spans to a collector or backend. Choose a tracer based on **actual observability protocols and infrastructure**:

- **OpenTelemetry + OTLP** fits when an organization runs a collector or wants an open, multi-backend protocol standard.
- **Brave + Zipkin** fits when the system centers on Zipkin and wants direct integration.
- **Spring Boot 3.5** commonly declares bridge and exporter separately; **Spring Boot 4.2** provides dedicated starters for OpenTelemetry + OTLP and Brave + Zipkin.
- Use only **one tracer bridge** per application; verify sampling, propagation, exporter, and backend before concluding tracing works.

With Spring Modulith, keeping instrumentation at Micrometer Observation lets module entry spans be recorded by whichever tracer is selected. Combining traces with the module graph, event metrics, logs, and context propagation enables teams to verify interactions between application modules while the system runs.

## References

- [Spring Boot 4.2 — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): supported tracers, OTLP/Zipkin starters, sampling, propagation, and exporters.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): bridges and exporters for OpenTelemetry/Brave, Boot 3.5 property namespaces.
- [Micrometer Tracing — Supported Tracers](https://docs.micrometer.io/tracing/reference/tracers.html): OpenZipkin Brave and OpenTelemetry; choosing a single bridge.
- [Micrometer Tracing — Supported Reporters](https://docs.micrometer.io/tracing/reference/reporters.html): reporters/exporters and deprecation status of the OTel Zipkin exporter.
- [Micrometer Tracing — Glossary](https://docs.micrometer.io/tracing/reference/glossary.html): tracer, span, trace, context propagation, and log correlation.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry observations/spans and event metrics.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and observability integration.

> **Version Scope:** Dependencies and properties in this lesson compare Spring Boot 3.5 and 4.2. When your project uses another version, consult the documentation for that exact version and your managed BOM. Endpoints, collector URLs, and authentication examples are illustrative; replace them with real infrastructure configuration before deployment.
