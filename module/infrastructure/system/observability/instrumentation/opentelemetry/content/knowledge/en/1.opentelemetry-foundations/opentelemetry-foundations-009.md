# Maturity of Each Signal and Each Deployment Approach

## Learning Objectives

After this lesson, learners can:

- Distinguish the stability level published by the OpenTelemetry project from the operational maturity of a system.
- Evaluate traces, metrics, and logs separately instead of assigning a single overall maturity label to the whole system.
- Identify the responsibilities of the Java agent, Spring Boot starter, OpenTelemetry API/SDK, and OpenTelemetry Collector.
- Choose an appropriate deployment approach, combine automation with manual instrumentation, and identify checks needed before taking telemetry to production.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module focuses on integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. Learners explore spans, context propagation, sampling, semantic conventions, and exporting telemetry through the Collector to diagnose a request traversing multiple services.

In a real application, traces may already be fully collected while metrics only cover JVM numbers, and logs still reside in scattered text files. A team might use a stable Java agent for HTTP and JDBC while still experimenting with a custom-written instrumentation library. Therefore, the question "is the system mature with OpenTelemetry?" must be split into smaller questions: how far has each signal progressed, what stability level does each component in use have, and how well is the deployment operated in practice?

## 1. Two Maturity Concepts to Distinguish

### 1.1. Stability Level of OpenTelemetry Components

OpenTelemetry comprises multiple layers: specification, API, SDK, instrumentation libraries, exporters, and Collector components. Each layer and each component can have a different development status. In project documentation, common levels include:

| Status | Meaning When Selecting | Cautious Usage |
|---|---|---|
| Development | Design or functionality is still under development; behavior can change significantly. | Limited experimentation; avoid making it a mandatory production dependency. |
| Alpha | Implementation exists for evaluation, but API, configuration, or behavior is not committed to be stable. | Use in experiments with an upgrade plan and fallback options. |
| Beta | More mature, usable for validation in production-like environments; still check specific compatibility commitments. | Assess change risk and test compatibility on every version upgrade. |
| Stable | Component has stability guarantees within the scope published by the project. | Can serve as a production foundation when versions, configuration, security, and operations also meet requirements. |

Some docs or registries also use labels like `Experimental` or `Deprecated`. Read the definition for that specific component. `Deprecated` usually describes a lifecycle state requiring migration, not a maturity tier higher than `Stable`.

Do not infer the status of the entire ecosystem from a single label. For example, OTLP being supported does not prove every exporter, receiver, processor, or instrumentation library is Stable. Likewise, a signal having a stable data model does not mean every Java library recording that signal shares the same stability level.

When evaluating a dependency, record the exact artifact or component name, version, language, published status, and commitment scope. Look up documentation for the exact deployed version; do not apply the latest version's status backward to an older version.

### 1.2. Operational Maturity of the System

A library's Stable status is a property of the software component. Operational maturity indicates how effectively the team uses that component to produce useful telemetry and maintain it in practice. You can use the following internal evaluation scale for each signal:

| Level | Practical Name | Indicators |
|---|---|---|
| 0 | Not collected | No reliable data or data does not reach the observability destination. |
| 1 | Basic collection | Signal is generated and exported; services can be identified and data verified arriving at the backend. |
| 2 | Contextualized | Data includes resource attributes, semantic conventions, and links to related signals where appropriate. |
| 3 | Production-ready | Controls exist for sampling, cardinality, volume, cost, security, retention, and incident handling. |
| 4 | Optimized and governed | Shared standards, automated quality checks, service objectives, and data-driven improvement workflows exist. |

This is a practical self-assessment scale for teams, not an official status granted by OpenTelemetry. A signal at level 4 might still rely on an Alpha instrumentation library; in that case, document the dependency risk separately. Conversely, using all Stable libraries does not automatically bring a system to operational level 3 or 4.

## 2. Evaluating Each Signal Separately

### 2.1. Traces: Following the Path of a Request

A trace describes the journey of a request or unit of work across multiple components. A trace consists of spans with parent-child or link relationships. Trace context carries trace ID, span ID, and sampling flags; context propagation transfers context across HTTP, messaging, or inter-service call boundaries.

Traces can be evaluated by the following indicators:

| Level | Indicators for Traces |
|---|---|
| 0 | No useful spans, or traces only appear locally and are not exported. |
| 1 | Java agent or SDK creates spans for primary flows such as HTTP server/client and some database operations; traces reach the backend with `service.name`. |
| 2 | Trace context is propagated across services; spans have accurate relationships; span names and attributes describe operations per semantic conventions; key business logic has custom spans when needed. |
| 3 | Appropriate head sampling or tail sampling policy is in place; span size and sensitive data are controlled; dropped spans, exporter errors, latency, and Collector load are monitored. |
| 4 | Traces are used routinely to investigate cross-service flows, analyze latency, and pinpoint bottlenecks; instrumentation conventions are checked in CI or reviews. |

For example, an order creation request goes through API Gateway, `orders-service`, `inventory-service`, and `payment-service`. If each service creates a separate trace, operators must stitch logs and timestamps manually, so it has not reached the contextualized level. When trace context is propagated continuously, spans share the trace ID and show call relationships, letting operators pinpoint which service drives latency up.

Sampling is part of operational maturity. Head sampling decides to keep a trace at the start based on information available when it begins; this is simple and bounds costs, but can drop a trace before knowing it ends in an error. Tail sampling decides after observing the trace's spans; this can prioritize keeping error or slow traces, but requires the Collector or processing system to assemble spans of the same trace and requires proper resource, timeout, and routing design. Do not set a high sampling rate merely to "have lots of data"; balance investigative capability, system load, and storage cost.

Spans should describe operations, not turn every business value into a span name. Avoid putting emails, tokens, request payloads, customer codes, or unique identifiers into span names or attributes without a clear reason and proper protection policy. For high-cardinality data, evaluate queryability and cost.

### 2.2. Metrics: Measuring Aggregate System Behavior

Metrics are measurements aggregated over time. In Java applications, they are commonly used to track request counts, error rates, processing duration, connection counts, queues, and JVM resources. Counters suit monotonically increasing values; histograms describe distributions like latency; gauges or equivalent instruments represent values that can go up and down.

| Level | Indicators for Metrics |
|---|---|
| 0 | No reliable metrics, or unclear which service/environment metrics belong to. |
| 1 | Baseline metrics exist such as JVM, HTTP requests, and duration; metrics are exported and queryable. |
| 2 | Metrics have resource attributes and consistent names/units/meanings; dimensions are chosen intentionally; metrics can be cross-checked with traces. |
| 3 | Cardinality budgets, proper histogram configs, temporality policies, and export intervals are defined; alerts are tested and unbounded time series creation is prevented. |
| 4 | Metrics tie into SLIs/SLOs, capacity planning, and performance improvements; metric quality is governed via shared standards. |

The most common risk is cardinality. If every `order.id`, `user.id`, dynamic URL, or exception message becomes a label, time series counts can explode. Prefer dimensions with bounded value sets useful for analysis, such as HTTP method, normalized route, outcome status, or operation type. Per-request identifying data generally fits controlled traces or logs better.

In Spring Boot, teams may already use Micrometer and Spring Boot Actuator before introducing OpenTelemetry. In that case, clearly decide the metric export path: use a compatible integration/bridge, use the OpenTelemetry SDK directly, or maintain one standardized collection path. Do not configure two instrumentation paths producing the same metric unintentionally, as that can cause duplicate numbers or inconsistent naming.

### 2.3. Logs: Recording Contextualized Events and Details

Logs usually describe specific events: an order created, an operation rejected, or a dependency returning an error. A log record can carry timestamp, severity, body, attributes, and resource. When integrated with OpenTelemetry, records can also carry trace ID and span ID to pivot from a trace to related logs.

| Level | Indicators for Logs |
|---|---|---|
| 0 | Logs are scattered, hard to search, lack timestamps, or fail to identify the emitting service. |
| 1 | Logs are centrally collected with timestamp, severity, and resource/service identity; queryable by service. |
| 2 | Logs are structured; fields are standardized; trace ID/span ID are attached when context exists; operators can pivot from traces to related logs. |
| 3 | Policies exist for filtering/redacting sensitive data, access permissions, retention, volume limits, and handling exporter or backend outages. |
| 4 | Logs are governed by schema and purpose; critical business events are clearly defined; investigation and audit workflows are controlled. |

An application may export traces and metrics using the OpenTelemetry SDK while continuing to write logs via SLF4J/Logback to stdout. The deployment platform or Collector can collect stdout and forward logs to a backend. This approach can still work well if logs are structured and resource identity plus trace context are attached properly. Having a `logs` pipeline in the Collector or OTLP logs ingestion in the backend does not prove the application produces quality log records.

In Java, check the exact logging framework and version when selecting an appender, bridge, or mechanism to inject trace context into MDC. If using an OpenTelemetry appender while also collecting stdout of the same log records, verify you are not sending duplicate copies. Never log access tokens, passwords, payment details, or personal data simply because the backend can search them.

### 2.4. Do Not Collapse the Three Signals into One Score

For example, a service might be evaluated as follows:

| Signal | Operational Level | Notes |
|---|---:|---|
| Traces | 3 | Cross-service traces, sampling, and data controls in place. |
| Metrics | 2 | HTTP/JVM metrics and resource attributes exist, but lack cardinality budgets and SLOs. |
| Logs | 1 | Logs are centralized, but lack structure and trace correlation. |

An overall score of "2" may work for a quick summary, but is insufficient for planning. The next step in this example is improving logs and metrics; increasing trace sampling will not fix those two gaps. When reporting, always keep the table broken down by signal alongside relevant component risks.

## 3. Maturity of Each Deployment Approach

Deployment approaches are ways of introducing instrumentation and telemetry into a system. They are not mandatory stages that must be traversed sequentially. An application can use the Java agent for common instrumentation, the OpenTelemetry API for business spans, and the Collector as an ingestion, processing, and routing point.

### 3.1. Java Agent: Automatic Instrumentation

The OpenTelemetry Java agent can automatically generate telemetry for many supported libraries and frameworks without modifying application source code. This is often the fastest way to get started with traces for HTTP server/client, databases, and common libraries; exact coverage depends on the agent version and corresponding instrumentations.

Example minimal launch configuration for traces and metrics:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

This is an illustrative example; verify the config variables and protocols supported by the agent version in use. The endpoint in the example uses an unencrypted internal connection for test environments. Production requires proper TLS, authentication, network policies, and secret management.

The Java agent offers speed of adoption and broad coverage across supported libraries. However, the agent does not automatically understand every business concept of the application. It can record a repository or HTTP call, yet does not know the boundary of "order confirmation" or "applying discount policy" without extra instrumentation. Also do not assume enabling the agent automatically converts all application logs into OpenTelemetry Logs; the logs path must be verified separately.

When evaluating agent maturity, check the agent version, list of enabled instrumentations, compatibility matrix with Spring Boot and actual libraries, per-environment configuration, ability to disable a duplicate instrumentation, and test results across version upgrades.

### 3.2. Spring Boot Starter or SDK Configuration: Application-Level Integration Management

A starter or autoconfigure mechanism lets a Spring Boot application configure OpenTelemetry using framework conventions. Teams can manage dependencies, exporter settings, resource attributes, and SDK lifecycle in a manner close to existing application config. Artifact names, configuration syntax, and support scope vary by chosen library; check the documentation of the specific starter and Spring Boot version.

This approach is useful when teams want controlled integration into build/deploy pipelines, shared config across services, or managed beans inside the application. In return, the team owns dependency compatibility, initialization and shutdown order, SDK and exporter configuration, and preventing accidental creation of multiple SDK instances.

A starter does not automatically guarantee every signal is mature. A starter might configure traces well yet lack a needed logs bridge; metrics might still come from Micrometer; an included instrumentation library might have a different status from the underlying API/SDK.

### 3.3. Manual Instrumentation Using the OpenTelemetry API

Manual instrumentation adds business context the agent cannot infer. Use it for meaningful boundaries such as order processing, routing decisions, or invoking a critical workflow. Avoid creating spans for every small function, which makes traces noisy and increases cost.

Illustrative example of creating a span for a business operation:

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("app.order.channel", channel);
    return orderRepository.save(order);
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

The snippet assumes `tracer` has been initialized from the OpenTelemetry SDK/API and types `Span`, `Scope`, and `StatusCode` are imported from the corresponding API. In real code, ensure `Scope` is always closed, spans always end, and exception attributes do not leak sensitive data. Use stable span names like `order.create` rather than embedding order IDs in the span name.

Manual instrumentation improves business accuracy, but also introduces maintenance responsibility. Teams need conventions for span names, attributes, error handling, context propagation across executors or async tasks, and tests to prevent missing spans or spans ending at the wrong time.

The metrics API can also be used to create business measurements with bounded dimensions, such as order count by channel. Standardize metric names, units, and meanings; avoid putting individual IDs into attributes. For logs, prefer structured logs with trace context attached via a verified integration mechanism.

### 3.4. OpenTelemetry Collector: Processing and Routing Telemetry

The Collector receives telemetry from applications or agents, processes it through pipelines, and exports it to one or more backends. A pipeline typically consists of receivers, processors, and exporters. The Collector can help normalize resource attributes, batch data, limit memory, filter, or route by environment.

Minimal OTLP pipeline example for all three signals:

```yaml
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

exporters:
  otlp:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true # Illustrative only for test environments

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is a skeleton configuration to explain pipeline structure; verify component names, signal support, TLS config, and schema against your actual Collector distribution/version. In production, do not use `insecure: true`; enable TLS and configure authentication, access restrictions, resources, retry/queue settings, and monitoring for the Collector itself. Not every Collector distribution bundles the same set of receivers, processors, and exporters.

The Collector does not create missing business spans, application metrics, or structured logs on its own. A running `traces` pipeline only proves the Collector has a receive/process/export path for traces; it does not prove applications are instrumented properly. The status of each Collector component must also be checked individually, especially contrib components from extended distributions.

### 3.5. Combining Approaches

In Java/Spring Boot applications, a hybrid architecture often provides good coverage and control:

1. Use the Java agent to collect spans and metrics automatically from supported frameworks/libraries.
2. Use the OpenTelemetry API to add business spans at key boundaries.
3. Keep structured logs via the existing logging framework; add trace context via a matching bridge/appender or collect stdout per platform design.
4. Send telemetry to the Collector to batch, apply policies, and route to backends.
5. Monitor the agent, SDK, and Collector themselves to detect export errors, full queues, or dropped data.

When combining approaches, check for duplicate instrumentation. For example, an agent and an integrated library in the application both instrumenting an HTTP call can produce two similar spans. Similarly, metrics from Micrometer and OpenTelemetry can be exported twice if bridge configuration is unclear. Designate one primary owner per data group and document intentional exceptions.

## 4. Approach Selection Matrix by Signal

| Approach | Traces | Metrics | Logs | Primary Team Responsibility |
|---|---|---|---|---|
| Java agent | Good coverage of supported libraries; needs custom spans for business semantics. | Can collect certain runtime/instrumentation measurements depending on version and integration. | Requires verifying bridge/appender or a separate log collection path. | Manage agent, library compatibility, configuration, and duplicate instrumentation. |
| Spring Boot starter/SDK | Configures SDK and instrumentation per starter integrations. | Can generate/export metrics via SDK or bridge. | Depends on selected logs module, logging framework, and bridge. | Manage dependencies, lifecycle, autoconfiguration, and per-environment settings. |
| Manual API | Creates business spans and context matching application logic. | Creates business metrics with controlled names, units, and dimensions. | Can emit log records via appropriate integration; usually still needs a logging framework. | Maintain conventions, tests, and instrumentation quality in source code. |
| Collector | Receives, processes, and routes already-generated traces. | Receives, processes, and routes already-generated metrics. | Receives, processes, and routes already-generated logs. | Operate pipelines, components, security, resources, and data-flow reliability. |

No row in the table completely replaces the others. The Collector does not replace instrumentation; the agent does not replace domain understanding; manual APIs do not need to recreate common instrumentation already provided by the agent. Choose approaches based on missing signals, required control, and team operational capacity.

## 5. How to Assess a Specific Deployment

An assessment can follow this sequence:

1. **List required signals.** For each service, specify which traces, metrics, and logs serve investigation, alerting, or operational goals. Do not assume every service needs the same level of detail.
2. **Map the data path.** Identify the library generating telemetry, OTLP export method, receiving Collector, processing steps, and storage backend. For logs, specify whether the source is the OTel Logs API, an appender, or a stdout/file collector.
3. **Check each component's status.** Record artifact/component, version, stability status, compatibility scope, and upgrade schedule. Particularly check deployed instrumentation libraries and Collector components.
4. **Score operational level per signal.** Use the 0–4 scale from section 1.2; attach evidence such as cross-service traces, metric dashboards, log queries, and test results.
5. **Check production readiness conditions.** Evaluate context propagation, sampling, cardinality, batching, queues, retries, TLS, authentication, access permissions, retention, and sensitive data.
6. **Prioritize gaps.** Prioritize issues directly impacting incident detection and diagnosis. Do not increase granularity of every signal if backends, budgets, or operations teams cannot support it.

An assessment table can follow this template:

| Item | Information to Record |
|---|---|
| Signal | Traces / metrics / logs |
| Source | Java agent, SDK, logging framework, or runtime platform |
| Export path | OTLP/gRPC, OTLP/HTTP, or other collection path |
| Components and versions | Artifacts, instrumentation libraries, receivers, processors, exporters |
| Upstream status | Development / Alpha / Beta / Stable / status published in docs |
| Operational level | 0–4, with evidence |
| Gaps | Missing propagation, duplicate metrics, unstructured logs, security limits... |
| Next actions | Concrete tasks, owners, and completion criteria |

## 6. Example: Assessing an Order Creation Service

Suppose `orders-service` is a Spring Boot application. The team attached the Java agent and sends data to the Collector. Traces show HTTP and database calls, but the order confirmation step lacks a business span. Metrics have request counts and JVM usage, but lack a latency histogram by normalized route. Logs are collected from stdout, each line has a timestamp, yet lacks a trace ID.

Initial assessment:

| Signal | Level | Evidence and Gaps |
|---|---:|---|
| Traces | 2 | Traces span several technical calls; need to add `order.create` span and verify propagation across messaging. |
| Metrics | 2 | Baseline metrics exist; need to standardize histograms, dimensions, and cardinality thresholds. |
| Logs | 1 | Logs are centralized, but lack standard structure and trace correlation. |

The team can proceed incrementally: add a custom span for the order creation operation; verify trace context across asynchronous calls; standardize route-based latency metrics; integrate trace ID/span ID into logs via a mechanism compatible with the logging framework; then establish sampling, redaction, and volume limits. Each change needs end-to-end verification confirming data actually reaches the backend and is queryable.

This example shows that merely installing the agent and Collector only validates part of a deployment. Maturity is determined by data quality, correlation capability, operational controls, and whether the data helps answer real questions like "why is order creation slow?" or "which service threw the error?".

## 7. Common Misconceptions

- **A Stable signal means every implementation of that signal is Stable.** False. You must check the API, SDK, instrumentation libraries, exporters, and Collector components individually.
- **OTLP receiving data means instrumentation is complete.** False. The protocol only transports data; it does not create missing business context.
- **Enabling the Java agent means you already have complete traces, metrics, and logs.** Do not assume this. Support scope and export paths for each signal depend on the agent, version, and integrations.
- **Having a logs pipeline in the Collector means logs have good quality.** A pipeline can forward logs lacking a schema, lacking trace context, or containing sensitive data.
- **Increasing sampling or attribute counts always improves observability.** Redundant data or high cardinality can drive up costs, cause overload, and make querying harder.
- **A single score can represent an entire service.** An aggregate score hides the weakest signal; keep separate evaluations to choose the right actions.

## 8. Self-Assessment Checklist

- [ ] I can distinguish the stability status of OpenTelemetry components from the operational maturity of a system.
- [ ] I know where my service's traces, metrics, and logs are generated and which components they pass through.
- [ ] I verify the status and version of each API, SDK, instrumentation library, and Collector component in use.
- [ ] Traces have proper context propagation across key synchronous and asynchronous boundaries.
- [ ] Metrics have clear names, units, and dimensions; cardinality is controlled.
- [ ] Logs are structured, have resource identity, and include trace context when appropriate; sensitive data is protected.
- [ ] Sampling, batching, retries, queues, TLS, authentication, and retention are configured appropriately for the environment.
- [ ] I can provide evidence for each signal's maturity level and identify the next actions.

## Conclusion

Evaluating OpenTelemetry requires two layers. The first layer is the stability status of each specification, API, SDK, instrumentation library, and Collector component. The second layer is the operational maturity of traces, metrics, and logs individually within the system. The Java agent, Spring Boot starter, manual API, and Collector serve different roles; they can be combined to achieve appropriate coverage, context, and control. A mature deployment is one where the team understands data origins, verifies each signal's path, manages risks, and uses telemetry to answer concrete operational questions.
