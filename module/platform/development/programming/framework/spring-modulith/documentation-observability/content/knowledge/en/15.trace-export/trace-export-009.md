# Verifying Traces Reach the Backend

## 1. Goal: Proving Traces Arrive Where They Can Be Queried

In a Spring Boot application with application modules such as `orders`, `inventory`, and `payments`, Spring Modulith can instrument module API entry points to create observations. Micrometer Tracing turns observations into spans; the tracer/exporter sends spans to a backend such as Zipkin or an OpenTelemetry Collector. Teams need to verify that this entire path works after configuring, deploying, or upgrading versions.

A request returning HTTP 200 **does not prove** that traces were exported. The application can execute business logic successfully while failing to create observations, failing to sample traces, failing to initialize the exporter, failing to reach the backend, or reaching a backend that has not yet indexed the data for querying.

The **"Verifying Traces Reach the Backend"** lesson belongs to the **Export traces** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. The module uses Spring Modulith to generate application module boundary documentation and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Distinguish the states **observation created**, **span sampled**, **span exported**, **backend received span**, and **trace queryable**.
2. Verify each stage from Spring Observation/Micrometer Tracing through the reporter/exporter, transport, collector, storage, and UI.
3. Build a verification operation with a stable marker to locate the exact trace.
4. Verify export to Zipkin and OTLP backends according to their configurations.
5. Analyze sampling, endpoints, DNS, ports, TLS, authentication, queues, retries, and wait times.
6. Distinguish export failures from query, retention, service name, or backend filter mistakes.
7. Test Spring Modulith module-entry spans and context propagation across HTTP/async boundaries.
8. Create a post-deploy acceptance checklist and a troubleshooting workflow when traces fail to reach the backend.

> **Scope:** Main configuration examples use Spring Boot 4.2 and current properties. Spring Boot 3.5 differences are noted separately. Trace IDs, responses, and metrics shown are illustrative data; they are not measurements from a live production application.

## 2. Distinguishing Five States in the Trace Path

### 2.1. Observation created

An observation can be created by:

- Automatic instrumentation from Spring MVC/WebFlux or HTTP clients.
- Spring Modulith module-entry instrumentation.
- An explicit observation created by the application via `ObservationRegistry`.
- Annotations such as `@Observed` when annotation support is enabled.
- Instrumentation from integrated libraries.

At this step, the code has started an operation with a name, context, and lifecycle. Yet having an observation in code **does not mean** a trace exists in the backend.

### 2.2. Span created and sampled

The tracing handler turns the observation into a span through the configured tracer. The sampler decides whether the trace is selected for recording/export.

By default, Spring Boot samples roughly **10% of requests** to avoid overloading backends. If sampling probability is `0.1`, a given request may not be exported even though the observation was created normally. In low-traffic local/staging environments, you can temporarily set `1.0` to verify individual requests.

### 2.3. Span sent by the exporter

A selected span must pass through the export mechanism:

- Brave + Zipkin: Brave tracer, Zipkin reporter, and HTTP sender.
- OpenTelemetry + OTLP: OpenTelemetry SDK, span processor, and OTLP exporter.
- Other backends: corresponding collector or exporter.

Export can happen asynchronously in batches. Consequently, when a request completes and when the backend can query the trace do not necessarily coincide.

### 2.4. Backend receives data

A collector or backend may accept requests at the HTTP/gRPC layer. A successful HTTP response proves transport acceptance at that hop, but not yet that the trace is stored, indexed, and visible in the UI.

In an architecture with an intermediate collector:

```mermaid
flowchart LR
    APP["Spring Boot application"] --> COL["OpenTelemetry Collector"]
    COL --> BACK["Trace backend"]
    BACK --> UI["Search / trace UI"]
```

If the Collector accepts OTLP successfully while its downstream exporter to the backend fails, traces still will not appear in the final backend.

### 2.5. Trace is queryable

The final step is locating the trace by service name, time range, trace ID, or matching search criteria. A trace may be ingested yet fail to show up because:

- The wrong service/environment is selected.
- The query time range is off.
- The wrong trace ID is used, or only a span ID was kept.
- The backend is still batching/indexing.
- Storage/retention already expired the data.
- The UI or query API is connected to the wrong cluster.

### 2.6. End-to-end verification model

```mermaid
flowchart TD
    A["Request / module invocation"] --> B["Observation created"]
    B --> C{"Sampler selects trace?"}
    C -->|"No"| X["No trace exported due to sampling"]
    C -->|"Yes"| D["Tracer creates span"]
    D --> E["Exporter / reporter"]
    E --> F{"Transport succeeds?"}
    F -->|"No"| G["Endpoint, DNS, TLS, auth, timeout, queue"]
    F -->|"Yes"| H["Collector / backend ingest"]
    H --> I{"Stored and indexed?"}
    I -->|"No"| J["Backend pipeline / storage / quota"]
    I -->|"Yes"| K["Query by service, time, trace ID"]
    K --> L{"Trace found?"}
    L -->|"No"| M["Wrong query, service, clock, retention, or UI"]
    L -->|"Yes"| N["Trace reached backend and is queryable"]
```

Troubleshooting should identify **the first stage lacking PASS evidence**. This prevents editing instrumentation code when the real issue is an exporter URL or a backend query filter.

## 3. Preparing an Identifiable Verification Trace

### 3.1. Choose a stable operation

Pick an endpoint or use case that can be called repeatedly without unintended side effects. For example:

```text
HTTP POST /internal/trace-probe
  -> orders.TraceProbeService.run()
  -> inventory.InventoryOperations.check()
```

If the application has no probe endpoint, invoke a read-only use case or an integration test. Do not assume Spring Modulith exposes a built-in HTTP test endpoint.

### 3.2. Use a low-cardinality marker

Attach a fixed marker to the observation:

```java
package com.example.shop.orders;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Service;

@Service
public class TraceProbeService {

    private final ObservationRegistry observationRegistry;

    public TraceProbeService(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void run() {
        Observation.createNotStarted(
                "trace.export.probe",
                observationRegistry
            )
            .lowCardinalityKeyValue("probe.kind", "backend-check")
            .lowCardinalityKeyValue("module", "orders")
            .observe(this::performProbe);
    }

    private void performProbe() {
        // Short, safe, and repeatable verification operation.
    }
}
```

The `probe.kind=backend-check` marker helps distinguish test traces in the UI. Because the value is constant, it does not create a new tag per request. Never use a UUID, email, or timestamp as a metric tag to locate a trace.

To identify **one specific invocation**, log the trace ID via log correlation after the span is created, or read the trace ID returned by test instrumentation; never put unique IDs in low-cardinality tags.

### 3.3. Record details before running

| Detail | Example |
| --- | --- |
| Build/version | Commit SHA or image tag |
| Service name | `shop-service` |
| Environment | `staging` |
| Timestamp | UTC timestamp when request was sent |
| Marker | `probe.kind=backend-check` |
| Trace ID | Read from logs or test probe if available |
| Backend | Local Zipkin or staging OTLP collector |
| Sampling | `1.0` during short test |
| Business outcome | HTTP status and outcome |

This information lets application and platform teams locate the same event without guessing time windows or service names.

## 4. Checking Export Configuration in Spring Boot

### 4.1. Confirm the right tracer and exporter type

Spring Boot supports two common paths:

| Tracer/export path | Spring Boot 4.2 Dependency | Typical Backend |
| --- | --- | --- |
| OpenZipkin Brave + Zipkin | `org.springframework.boot:spring-boot-starter-zipkin` | Zipkin or Zipkin-API-compatible backend |
| OpenTelemetry + OTLP | `org.springframework.boot:spring-boot-starter-opentelemetry` | OpenTelemetry Collector or OTLP backend |

Do not mix two exporter configurations just because the target backend supports multiple protocols. Pick one primary tracer implementation, verify the dependency is on the runtime classpath, and confirm no property accidentally disables export.

### 4.2. Configuring Zipkin with Spring Boot 4.2

Example `application.yml`:

```yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 1.0
    export:
      enabled: true
      zipkin:
        enabled: true
        endpoint: http://zipkin:9411/api/v2/spans
        connect-timeout: 1s
        read-timeout: 10s
```

Items to verify:

- `spring.application.name` sets the service name attached to traces.
- `management.tracing.sampling.probability` is high enough for the verification test.
- `management.tracing.export.enabled` is not set to `false`.
- `management.tracing.export.zipkin.enabled` is not disabled.
- `endpoint` is the ingestion API URL, not the UI URL.
- Timeouts fit the network and backend latency.

In Docker Compose/Kubernetes environments, `zipkin` must be a hostname resolvable from **the application container/pod**. `localhost` inside a container usually resolves to that container itself, not the host machine or another Zipkin container.

### 4.3. Property differences between Spring Boot 3.5 and 4.2

In Spring Boot 4.2, the Zipkin exporter uses the `management.tracing.export.zipkin.*` namespace as shown above. In Spring Boot 3.5, Zipkin configuration uses `management.zipkin.tracing.*`.

Never copy a property from Boot 4 docs into a Boot 3.5 app and conclude the exporter works just because the application context starts cleanly. Confirm properties bind under your active release line and inspect the effective exporter endpoint.

### 4.4. Configuring OpenTelemetry with OTLP/HTTP

With Spring Boot 4.2 and `spring-boot-starter-opentelemetry`, you can use the common OTLP endpoint:

```yaml
spring:
  application:
    name: shop-service

management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    otlp:
      endpoint: http://otel-collector:4318
      compression: gzip
```

When using the common endpoint over HTTP, Spring Boot appends the `v1/traces` signal path for trace export. You can configure a dedicated trace endpoint if needed; the trace-specific property takes precedence over the common endpoint:

```yaml
management:
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://otel-collector:4318/v1/traces
```

Ensure the target endpoint accepts **OTLP/HTTP**. If the collector only exposes OTLP/gRPC, use the matching transport/port and configure the exporter for that protocol. Never send HTTP OTLP to a gRPC port or vice versa.

### 4.5. Configuring authentication headers via secrets

If an OTLP gateway requires a bearer token, configure exporter headers. Example property structure:

```yaml
management:
  opentelemetry:
    otlp:
      headers:
        Authorization: "Bearer ${OTLP_AUTH_TOKEN}"
```

`OTLP_AUTH_TOKEN` should be injected from a secret manager or runtime environment variable. Never commit real tokens to the repository, place tokens in baggage/span attributes/logs, or share secret values in config screenshots.

If a Zipkin endpoint sits behind a proxy/auth layer, verify which authentication mechanisms the reporter and deployment infrastructure support; do not assume every Zipkin backend handles headers identically.

### 4.6. Checking flags that can disable export

| Configuration | Impact to Understand |
| --- | --- |
| `management.tracing.export.enabled=false` | Disables tracing export/propagation auto-configuration |
| `management.tracing.export.zipkin.enabled=false` | Disables the Zipkin exporter |
| `management.tracing.export.otlp.enabled=false` | Disables the OTLP tracing exporter |
| `management.opentelemetry.enabled=false` | Disables OpenTelemetry SDK support; traces may become no-ops |
| `management.tracing.sampling.probability=0.0` | Selects no new traces via ratio sampler |
| Observation predicate rejects observation | Corresponding observation is not reported through the registry |

Inspect YAML files, environment variables, command-line arguments, config servers, and active profiles. Local config files can be overridden during deployment.

## 5. Verifying Zipkin Receives Traces

### 5.1. Running Zipkin locally

Use OpenZipkin's Docker quickstart:

```bash
docker run -d --name zipkin -p 9411:9411 openzipkin/zipkin
```

Default Zipkin UI address:

```text
http://localhost:9411
```

If the application also runs in a container, do not use `localhost:9411` as the endpoint from the app unless Zipkin shares the same network namespace. Use Docker Compose service DNS or an appropriate internal hostname.

### 5.2. Distinguishing the UI and the ingestion API

| URL | Role |
| --- | --- |
| `http://localhost:9411` | Zipkin UI web interface |
| `http://localhost:9411/api/v2/spans` | API accepting span lists via HTTP POST |
| `http://localhost:9411/api/v2/services` | API listing received service names |
| `http://localhost:9411/api/v2/traces` | API querying traces by parameters |

The application sends spans to the **ingestion API**. Being able to open the UI only proves the UI server is reachable; it does not prove the reporter sent valid data.

### 5.3. Sending a real request

After enabling 100% sampling locally, send a real request that triggers an observation:

```bash
curl -i http://localhost:8080/internal/trace-probe
```

This path is an example only. Your project needs a matching controller/endpoint or an integration test calling the use case. A 2xx response only confirms the business operation completed.

### 5.4. Checking service names received by Zipkin

Call the services API:

```bash
curl -s http://localhost:9411/api/v2/services
```

Illustrative output:

```json
[
  "inventory-service",
  "shop-service"
]
```

If `shop-service` is missing from the list, check in order:

1. Did the application create a sampled span?
2. Is the reporter configured and enabled?
3. Does the endpoint use the right API path?
4. Can the application resolve and connect to the hostname/port?
5. Did Zipkin receive the request yet reject the payload?
6. Is the UI/API querying the right Zipkin instance?

### 5.5. Finding traces by service and time

In the Zipkin UI:

1. Select service `shop-service`.
2. Select a time window covering when the request was sent.
3. Optionally filter by operation or marker tag if supported by the UI/backend.
4. Run the query and open the matching trace.
5. Compare the trace ID with the correlation ID in logs.
6. Inspect child spans, timestamps, durations, and module tags.

If you know the trace ID, query it directly:

```bash
curl -s http://localhost:9411/api/v2/trace/<TRACE_ID>
```

Replace `<TRACE_ID>` with the real trace ID. The v2 API provides a lookup-by-ID endpoint; if the response is empty, verify trace ID format, right service/backend, and whether the trace expired past retention.

### 5.6. One publication does not necessarily create one trace

A single trace can contain multiple spans; multiple events may belong to the same trace or run in separate traces if async/context propagation does not link them. Do not compare event publication counters against trace counts as equivalent quantities.

## 6. Verifying OTLP Through OpenTelemetry Collector

### 6.1. Check the receiver first, then the backend

With OTLP, architectures often place a Collector in the middle. Verify two independent hops:

- **Application → Collector:** is the Collector receiving OTLP spans?
- **Collector → backend:** is the Collector's exporter delivering data to the final backend?

If Collector logs show received spans while the backend UI shows no traces, focus on the pipeline/exporter/storage/query downstream of the Collector.

### 6.2. Collector example solely for verifying ingestion

A minimal setup for hands-on testing can pair an OTLP/HTTP receiver with a debug exporter:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [debug]
```

This is an illustrative configuration for an OpenTelemetry Collector distribution containing those components. The Collector distribution must include the OTLP receiver and debug exporter. Debug logs prove the Collector receives and processes spans in its pipeline; they **do not prove** the production backend stored traces.

When connecting a real backend, replace or add the appropriate exporter and confirm the Collector's traces pipeline references both the right receiver and exporter.

### 6.3. Checking Collector logs and health

Depending on deployment, check:

- Startup logs confirming the receiver bound port 4318.
- Request/exporter logs showing spans entering the pipeline.
- Backend export errors such as timeouts, authentication failures, TLS handshakes, or full queues.
- Collector operational metrics: accepted/refused spans, sent/failed spans, queue size, exporter send failures (exact metric names depend on version/distribution).

Do not guess Collector metric names across releases. Inspect the Collector's own metrics endpoint and docs for your active distribution.

### 6.4. OTLP/HTTP and OTLP/gRPC

| Protocol | Common Local Port | Points to Verify |
| --- | ---: | --- |
| OTLP/HTTP | 4318 | HTTP endpoint/path, TLS, headers |
| OTLP/gRPC | 4317 | gRPC service, TLS, authority, and protocol |

Ports can be customized in Collector configs or managed backends. An open port alone does not prove the right protocol; test with the real exporter and inspect receiver logs.

## 7. Checking Source Spans Before Blaming the Exporter

### 7.1. Was an observation created?

Use a handler/probe in tests or staging to verify observations start and stop. You can add bounded logging or a test handler recording only names and low-cardinality tags.

If no observation exists:

- Was the endpoint actually called?
- Is the method on the instrumented execution path?
- Did an `ObservationPredicate` filter out the observation?
- Did `management.observations.enable.*` disable that prefix?
- Is the code using a different `ObservationRegistry` than Spring Boot's?
- Is the module component Spring-managed and invoked through its proxy/interceptor?

Without an observation, the exporter has no corresponding span to send.

### 7.2. Was a span created?

If the observation exists yet no span appears in the probe, check:

- Is the tracing bridge/tracer on the runtime classpath?
- Is `TracingAwareMeterObservationHandler` or the equivalent tracing handler registered?
- Is tracing support disabled?
- Did the sampler select the trace?
- Did the observation finish normally so the handler completed?

Spring Boot registers a tracing-aware observation handler when tracing is configured. If you want spans without metrics, the lower-level `Tracer` API is another option; however, this lesson verifies the export path from created spans.

### 7.3. Distinguishing sampling from exporter failure

| Symptom | Possibility | How to Verify |
| --- | --- | --- |
| Observation exists, no trace, no export attempt | Sampling dropped trace or tracing handler missing | Set sampling to 1.0 in staging, check handler |
| Trace in logs/test probe, exporter logs connection refused | Backend unreachable | Check host/port/service network |
| Export attempt succeeds yet UI is empty | Backend query/index/retention/service mismatch | Use services/traces APIs, check time range |
| Only some requests have traces | Sampling below 1.0 or intermittent errors | Compare request count, sampling probability, and exporter failures |
| Child spans lack parent while root trace arrives | Propagation/context issue | Check headers, executors, and async context |

### 7.4. Writing a test with a stable marker

You can use `ObservationRegistry` and a test handler to assert that the observation name/marker is created. When testing real export, run an integration test with appropriate test tracing config and an isolated exporter/collector; never let tests accidentally send spans to production backends.

A test confirming **source spans** and a smoke test confirming **backend ingestion** are two complementary checks. Do not collapse them into a single assertion checking only the business HTTP response.

## 8. Verifying Spring Modulith Module-Entry Spans

### 8.1. Module APIs and instrumentation

Spring Modulith can instrument Spring components belonging to an application module's published API. When a call passes through a supported entry point, the module-entry observation can produce spans with metadata such as:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical identifier of the module |
| `module.name` | Display name |
| `module.invocation-type` | Invocation type, e.g., bean or event listener |
| `module.method` | Instrumented method |

To test module spans, pick a call through a Spring bean module API, e.g., `orders` calling `InventoryOperations.reserve()` in `inventory`. Do not assume private methods, objects instantiated with `new`, or self-invocations emit module-entry spans.

### 8.2. Cross-checking the module graph with traces

The module graph answers **which module depends on which in source structure**; a trace answers **where a specific runtime execution traveled**.

For example, the module graph shows an edge `orders → inventory`. In an order-placement trace, you expect `orders` and `inventory` spans if both points are instrumented and trace context is preserved. If the module graph has an edge yet a trace lacks that span, that alone does not prove the dependency is unused: the call site may be uninstrumented or the trace may have been sampled out.

### 8.3. Event listeners and dependency direction

If `payments` listens to an event type published by `orders`, the module graph may show dependency `payments → orders` because the listener references orders' event contract. At runtime, however, the event is published from orders and handled by the payments listener.

The listener's span may appear in the same trace or in a separate trace depending on execution model, transaction/event mechanism, and context propagation. Check trace ID, parent ID, listener invocation type, and logs; do not infer static dependency direction from a single trace's parent-child hierarchy.

### 8.4. Event publication metrics do not confirm trace export

The `module.events.published` counter tracks instrumented event publications. It is not an exporter metric, does not confirm spans reached Zipkin/OTLP, and does not prove listeners completed.

Use metrics for publication trends; use the tracing backend to follow a single execution path; use event publication state or business state to confirm business outcomes.

## 9. Verifying HTTP and Async Propagation

### 9.1. HTTP clients must use auto-configured builders

For trace context to propagate automatically over HTTP, use Spring Boot-configured builders:

```java
@Bean
RestClient inventoryClient(RestClient.Builder builder) {
    return builder
        .baseUrl("http://inventory-service")
        .build();
}
```

Or:

```java
@Bean
WebClient inventoryWebClient(WebClient.Builder builder) {
    return builder
        .baseUrl("http://inventory-service")
        .build();
}
```

Building clients manually without auto-configured builders can lose automatic trace propagation. The target service then starts a new trace instead of continuing the parent trace.

### 9.2. Checking headers at the HTTP boundary

With W3C Trace Context, the main header is `traceparent`. With B3, it can be `b3` or `X-B3-TraceId`, `X-B3-SpanId`, `X-B3-Sampled`.

In tests, use a mock server or request recorder to verify headers are sent. Avoid logging full headers in production because they can contain authorization tokens, cookies, or sensitive data.

### 9.3. Async listeners and context propagation

When a listener uses `@Async` or a custom executor, new threads do not automatically inherit all context unless propagation is configured.

In Spring Boot 4.2:

- Auto-configured `AsyncTaskExecutor` can enable propagation via `spring.task.execution.propagate-context=true`.
- Custom executors may need `ContextPropagatingTaskDecorator`.
- Reactive pipelines may need `spring.reactor.context-propagation=auto` depending on usage.

If listener traces split apart, inspect the actual executor in use—not just whether a decorator bean exists. A matching span name with a different trace ID is typically a propagation issue, not an exporter bug.

## 10. Backend Received Data Yet UI Shows Nothing

### 10.1. Check the service name

Spring Boot typically uses `spring.application.name` as the service name. OpenTelemetry Resource can also pick up service name from `OTEL_SERVICE_NAME` or resource attributes. If the UI searches for `shop-service` while traces carry a different service name, queries return empty.

Verify the actual service name inside recorded spans/resources, not just what you think you configured.

### 10.2. Check time range and clocks

- Record request timestamps in UTC.
- Confirm application hosts, collectors, and backends have synchronized clocks.
- Search a slightly wider time window around the request timestamp.
- Remember exporters may batch/flush after the request finishes.
- Check retention if older traces disappeared.

Significant clock skew can push spans outside the query window or distort timeline ordering.

### 10.3. Check the exact trace ID

Trace IDs have lengths/formats defined by the tracing implementation. Do not confuse trace ID with span ID. Use log correlation from the same request or the API response from a test probe to cross-check.

If logs only contain span ID, pull the trace ID from the same MDC/context or from the trace backend. Never search using a truncated ID string.

### 10.4. Multi-tenant or multi-cluster backends

Some backends require a tenant header, organization ID, project, or namespace. HTTP 2xx at a gateway may only confirm the gateway accepted the request; data might route to another tenant or be dropped in the pipeline.

Check:

- Correct tenant/project header.
- Endpoint points to the right region/cluster.
- Backend query UI selects the right project.
- Token has both ingest and query permissions as applicable.
- Workspace retention and quotas.

Never print tokens or tenant secrets in diagnostic logs.

## 11. Failure Matrix and Troubleshooting Direction

| Symptom | Likely Failing Stage | First Check |
| --- | --- | --- |
| No observation | Source instrumentation | Endpoint/code path, registry, predicate, module API |
| Observation exists, no span | Tracing handler/tracer/sampler | Bridge, handler, sampling, lifecycle |
| Span created, no export | Exporter wiring | Dependencies, exporter enabled, property binding |
| Connection refused | Transport/network | Host, port, DNS, container network, firewall |
| Connection timeout | Network/backend overload | Routing, latency, connect/read timeouts, queue |
| HTTP 401/403 | Authentication/authorization | Token, headers, expiry, role, tenant |
| HTTP 404 | Wrong ingestion path | Zipkin `/api/v2/spans` or OTLP signal endpoint |
| HTTP 400/415 | Payload/protocol mismatch | Content-Type, OTLP HTTP/gRPC, encoding, receiver |
| TLS handshake failure | TLS trust/config | CA bundle, hostname, certificate expiry, protocol |
| Collector receives, backend empty | Collector exporter/storage | Traces pipeline, exporter logs, queue, backend credentials |
| Only partial traces appear | Sampling or drops | Probability, exporter queue, batch failure, quota |
| Backend receives, UI empty | Query/indexing | Service name, time range, tenant, retention |
| Trace missing module spans | Modulith instrumentation | Insight dependency, API boundary, Spring bean/proxy |
| Trace splits into multiple traces | Propagation | W3C/B3 formats, HTTP client builder, async executor |
| Spans exist, logs lack correlation | MDC/context | traceId/spanId keys, baggage, context propagation |
| Tests do not export traces | Test configuration | Tracing test support, isolated exporter/collector |

### 11.1. Recommended investigation order

1. Trigger a repeatable use case and note the timestamp.
2. Confirm the observation is created.
3. Set sampling to 100% in local/staging if needed to rule out sampling.
4. Confirm a span is created with a trace ID.
5. Check exporter endpoint, protocol, and enabled flags.
6. Check exporter/collector logs and transport responses.
7. Confirm backend ingestion.
8. Query by service, time window, marker, or trace ID.
9. If the trace arrives yet lacks child spans, inspect propagation and instrumentation.
10. Record findings at **the first stage lacking PASS evidence**.

## 12. Controlled Smoke Testing

### 12.1. Verifying the exporter with a trace probe

In local/staging:

- Start the backend/collector.
- Enable the corresponding exporter.
- Set sampling to `1.0` for the test window.
- Send exactly one probe request.
- Record timestamp, service name, and marker.
- Wait within a reasonable export/batch window.
- Search for the trace by service/time range/marker.
- Compare trace ID with log correlation.
- Confirm expected spans are present.

Never trigger side-effecting operations such as real orders or real payments solely to test export. Use a safe probe use case, test fixture, or staging environment with synthetic data.

### 12.2. Zipkin smoke test

Checklist:

```text
[ ] Zipkin UI is reachable.
[ ] Application resolves the Zipkin hostname from its runtime network.
[ ] Brave + Zipkin dependencies match the Spring Boot version.
[ ] Endpoint is /api/v2/spans.
[ ] Sampling is high enough for the test.
[ ] Request creates an observation and span.
[ ] Zipkin API lists the service name.
[ ] UI finds the trace in the test time window.
[ ] Trace ID matches logs/test probe.
```

### 12.3. OTLP smoke test

Checklist:

```text
[ ] OTLP receiver listens on the right protocol/port.
[ ] Application uses the matching OpenTelemetry tracing starter/bridge.
[ ] Endpoint matches HTTP /v1/traces or gRPC endpoint.
[ ] Headers/authentication/TLS are valid.
[ ] Collector logs show spans received.
[ ] Exporter pipeline reports no failed/refused spans.
[ ] Final backend shows the right service/resource.
[ ] UI/API can query the trace by time and ID.
```

### 12.4. Negative testing

Test individual failures in a sandbox, changing one variable at a time:

- Set sampling to 0.0 to confirm traces are not selected.
- Point the endpoint to an unresolvable hostname.
- Use the wrong ingestion path.
- Temporarily use an expired token in a mock environment.
- Stop the collector while sending traces.
- Query the wrong service name or time window.

The goal is recognizing **symptoms at each layer**, not causing production incidents. Afterward, restore valid configuration and rerun a positive smoke test.

## 13. Automated Testing and Exporter Tests

### 13.1. Separating source tests from transport tests

There are two test groups:

| Test | Verifies | Does Not Verify |
| --- | --- | --- |
| Convention/observation unit test | Name, tags, observation creation logic | Exporter sending to backend |
| Integration test with test handler | Observations and spans created | Production network |
| Export test with mock HTTP server | Exporter calls right URL/protocol and sends payload | Real backend storage/indexing |
| Staging smoke test | End-to-end export path and backend | All future production conditions |

Do not test only against a mock HTTP server and conclude the real backend stored traces. Conversely, real-backend tests can be slow and noisy due to sampling/network; keep unit/integration tests fast and deterministic.

### 13.2. Spring Boot tracing tests

Spring Boot provides tracing test support. Note that tracing components performing actual reporting are not auto-configured in all cases under `@SpringBootTest`. If a test needs to verify the reporter/exporter, configure test tracing support per your version's docs and use an isolated backend/mock server.

Never let CI tests ship spans to production Zipkin or OTLP endpoints. Test configs must use local endpoints, mock exporters, or explicit export disablement.

### 13.3. Testing with a mock server

A mock HTTP server can verify:

- Right HTTP method and endpoint.
- Proper Content-Type/encoding.
- Payload includes trace ID, span ID, service/resource metadata.
- Exporter sends batches when spans end.
- Behavior on 4xx/5xx responses or timeouts.

For Zipkin, the ingestion API accepts POST to `/api/v2/spans`. For OTLP/HTTP, the traces endpoint is typically `/v1/traces` with an HTTP receiver. Never use a mock 200 response to claim a real backend indexed data; it only proves client transport received a success response.

### 13.4. Avoid arbitrary sleeps

Batch export can be asynchronous. Instead of `Thread.sleep(5000)` in every test, prefer:

- Test handlers/exporters with synchronization or latches.
- Mock servers waiting for requests with bounded timeouts.
- Small batch delays only in tests if supported by the exporter.
- Waiting on the specific condition under test rather than a long fixed sleep.

When end-to-end tests hit a real backend, set intentional timeouts and fail clearly when expired.

## 14. Checking Logs, Metrics, and Exporter Health

### 14.1. Correlation IDs in logs

Spring Boot/Micrometer Tracing can put trace ID and span ID into MDC so logs include correlation IDs. Use the same request to cross-check:

```text
[traceId-spanId] INFO ... TraceProbeService - probe completed
```

If logs show a trace ID while the Zipkin/OTLP UI has no trace, the span may have been created yet dropped by sampling or export errors. Log correlation proves **tracing context existed when the log was written**, not that the backend received the trace.

### 14.2. Metrics do not replace exporter status

Actuator metrics help inspect instrumentation metrics, yet `/actuator/metrics` does not list exported traces. The `module.events.published` counter only reflects recorded event publications.

To observe the exporter, inspect exporter/Collector logs, metrics, and backend ingestion. Exact exporter metric names depend on tracer, exporter, and version; inspect live metric lists instead of guessing.

### 14.3. Watching queues and dropped spans

Some exporters use a batch processor/queue. When the backend slows down or disconnects:

- Queues can grow.
- Batches fail or retry.
- Queues can fill and new spans get dropped.
- Ungraceful shutdowns can exit before batches flush.

Spring Boot's OpenTelemetry exporter exposes properties to tune schedule delay, export timeout, queue size, and batch size. Change them only with evidence that queuing/throughput is the bottleneck; enlarging a queue will not fix a wrong endpoint or bad credentials.

### 14.4. Shutdown and flushing

During deploys/restarts, applications should stop via graceful shutdown so exporters have time to finish pending work. If a pod is killed right after creating a span, unflushed batches may never reach the backend.

Check termination grace periods, shutdown lifecycles, and exporter logs around rollouts. Do not blame the exporter for losing traces if only the very last request before a hard kill went missing.

## 15. Security and Data Hygiene Before Export

### 15.1. Securing endpoints

- Use TLS when sending traces over untrusted networks.
- Protect ingestion endpoints with backend/gateway authentication.
- Restrict UI and query API access.
- Avoid exposing administrative endpoints publicly when unnecessary.
- Manage tokens/headers with a secret manager.
- Monitor quotas, retention, and ingest limits.

### 15.2. Controlling span attributes

Traces can contain module names, methods, routes, exceptions, and baggage. Never place passwords, tokens, emails, card numbers, personal payloads, or secrets in attributes.

Use low-cardinality attributes for grouping. Use high-cardinality attributes selectively only when genuinely needed and allowed by policy. Trace backends are often shared across operations teams, so data minimization belongs at the source.

### 15.3. Keeping secrets out of endpoints and configs

Never commit bearer tokens, API keys, private keys, or certificate passwords into `application.yml`. Use environment variables/secret stores and verify logs never print secret config values when exporters fail.

## 16. Hands-On Exercise: Confirming a Module's Trace Reaches the Backend

### 16.1. Scenario

The application has modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   └── OrderManagement.java
├── inventory
│   └── InventoryOperations.java
└── payments
    └── OrderPaymentListener.java
```

Goal: a probe request enters `orders`, calls the `inventory` API, publishes `OrderPlaced`, and triggers `payments` to handle the event. The team wants to see the trace in the backend with service name `shop-service`.

### 16.2. Gather evidence

Record:

- Spring Boot and Spring Modulith versions.
- Chosen tracer/exporter: Brave + Zipkin or OpenTelemetry + OTLP.
- Endpoint and protocol.
- Sampling probability.
- Service name/resource attributes.
- Request timestamp.
- Trace ID/correlation ID if available.
- Host/namespace/cluster of application and backend.

### 16.3. Run the test

1. Start Zipkin or the OTLP Collector/backend.
2. Confirm the receiver/backend is ready.
3. Start the application with the chosen export configuration.
4. Send a safe probe request.
5. Check the HTTP response and log correlation.
6. Inspect exporter/collector logs.
7. Search the backend for the trace by service and time window.
8. Cross-check the trace ID and module spans.
9. If the listener splits into another trace, check async context propagation.
10. Record PASS/FAIL per stage.

### 16.4. Illustrative results table

| Stage | Evidence | Example Result |
| --- | --- | --- |
| Observation | Probe handler received `trace.export.probe` | PASS |
| Sampling | Sampling 1.0 in staging | PASS |
| Span | Trace ID and span ID present | PASS |
| Exporter | No connection/serialization errors | PASS |
| Collector | OTLP receiver accepted batch | PASS |
| Backend | Query by service/time returned trace | PASS |
| Module spans | `orders` and `inventory` attributes present | PASS |
| Event listener | Listener span and proper parent relation present | **Needs separate check** |

This is an illustrative table. If the listener runs asynchronously without propagation, the listener segment may land in a separate trace; do not force it to PASS merely because the main trace reached the backend.

### 16.5. Acceptance criteria

A verification run passes when:

- The trace marker is created and sampled.
- The exporter sends successfully to the configured endpoint.
- The Collector/backend receives and queries the trace.
- The trace ID matches logs/test probes.
- Service name, environment, and time window match.
- Expected module spans are present, or any gaps are explained by instrumentation/propagation.
- No sensitive data outside policy appears in spans.

If only HTTP 200 succeeded or the collector received a batch while the final backend cannot query the trace, status is **incomplete end-to-end**.

## 17. Common Misconceptions

1. **A 200 response means the trace was exported.** Business HTTP responses and trace export are separate paths.
2. **An observation was created means the backend definitely has the trace.** Sampling, tracing handlers, exporters, transport, and storage can still drop data.
3. **Trace not found means the exporter is broken.** Wrong service name, time range, tenant, or retention can also yield empty queries.
4. **Zipkin UI opens means ingestion works.** The UI and the span ingestion POST API are different endpoints.
5. **HTTP 2xx from Collector proves the final backend stored data.** The Collector can receive while its downstream exporter fails.
6. **10% sampling means 10 requests always yield exactly one trace.** Probabilistic sampling does not guarantee exact ratios in small samples.
7. **`localhost` always means the application host.** Inside containers, it usually refers to the current container itself.
8. **Actuator Metrics lists exported traces.** The metrics endpoint does not replace trace backend queries.
9. **Event publication counter increments means the listener succeeded.** The counter only measures publication, not listener outcome.
10. **Dynamic span names or service names make traces easier to find.** Dynamic values make queries and cardinality hard to control.
11. **Increasing exporter queue fixes every lost-trace bug.** Queues cannot fix wrong protocols, endpoints, auth, or sampling.
12. **Spring Boot tests always configure real reporters.** Reporting components must be configured explicitly per your version's tracing test docs.
13. **A trace ID in logs proves the backend received the trace.** It only proves context existed in-process when the log line was written.
14. **The module graph and traces must share edge directions.** Graphs depict dependencies; traces depict runtime execution flow.

## 18. Pre- and Post-Deploy Checklist

### Pre-deploy

- [ ] Correct tracer/exporter and dependencies selected for the Spring Boot version.
- [ ] Exporter enabled and properties bound properly.
- [ ] Endpoint, protocol, port, and path verified.
- [ ] DNS/networking from app pod/container to collector/backend verified.
- [ ] TLS/auth/headers/tenant configured via secrets.
- [ ] Sampling matches testing and expected load.
- [ ] Service name/resource attributes verified.
- [ ] Test marker free of IDs/PII and queryable.
- [ ] Separate exporter smoke test and backend test prepared.
- [ ] Plan in place for exporter queues, retries, and graceful shutdown.

### Post-deploy

- [ ] Repeatable verification request sent.
- [ ] Observation/span created with trace ID.
- [ ] No exporter errors reported.
- [ ] Collector/backend ingested data.
- [ ] Trace queryable by service/time/trace ID.
- [ ] Expected module spans present in trace.
- [ ] HTTP and async propagation verified.
- [ ] Log correlation matches trace.
- [ ] No sensitive data in span attributes/baggage.
- [ ] Verification result and timestamp recorded in runbook.

## 19. Official References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Brave/Zipkin and OpenTelemetry/OTLP tracers, sampling, endpoints, propagation, and custom spans.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry`, context propagation, OTLP common endpoint, headers, and exporter configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): tracing/exporter properties, timeouts, sampling, and propagation.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): notes on tracing reporters/exporters in test contexts.
- [OpenZipkin — Quickstart](https://zipkin.io/pages/quickstart): running Zipkin locally with Docker or Java.
- [OpenZipkin — Zipkin API](https://zipkin.io/zipkin-api/): span ingestion API and service/trace query endpoints.
- [Micrometer Tracing — Supported Reporters](https://docs.micrometer.io/tracing/reference/reporters.html): Zipkin reporters for Brave and OpenTelemetry.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, and pipelines.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module-entry observability and event publication metrics.

> **Key takeaway:** Verifying traces reach the backend is a stage-by-stage check: **observation → sampled span → exporter → transport → collector/backend ingest → storage/index → query/UI**. Use a trace probe with a stable marker, record service name and timestamp, inspect logs/exporter at the first failing stage, and cross-check the trace ID in the backend. Only conclude end-to-end success when the trace is truly queryable and expected spans are present.