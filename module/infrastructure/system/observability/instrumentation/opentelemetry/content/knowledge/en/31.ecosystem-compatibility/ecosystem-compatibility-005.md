# Micrometer, OpenTelemetry Bridge, and Measurement Ownership

Spring Boot applications frequently use Micrometer to record metrics and create Observations for business or infrastructure operations. When integrating OpenTelemetry, a team might add the Micrometer Tracing bridge, an OTLP registry, the OpenTelemetry SDK, or the Java Agent. These components serve different roles. Without clearly defining which component owns each measurement, a single request may produce two equivalent spans or a business event may be counted twice in metrics.

Micrometer provides an application-level observability API; OpenTelemetry provides a cross-language API/SDK and data model for standardizing telemetry. A bridge connects certain Micrometer abstractions to OpenTelemetry, but the name "OpenTelemetry bridge" does not mean all signals automatically flow through the same exporter. Specifically, the Micrometer Tracing bridge integrates tracing; metrics require their own registry/export path. Traces, metrics, and logs must be designed individually, followed by assigning a single authoritative data source per operation.

This lesson explains the Micrometer `MeterRegistry` and Observation API, the Micrometer Tracing bridge for OpenTelemetry, the OTLP metrics registry, the OpenTelemetry SDK and Java Agent; how to pick one owner per measurement; how to avoid duplicate spans/metrics; Spring Boot configuration; cardinality control; testing; and incremental migration between models.

## Abstractions and Roles

Micrometer and OpenTelemetry overlap in scope, yet they are not two names for the same library:

| Component | Role | Primary Data |
|---|---|---|
| Micrometer Core | Meter API, registries, filters, and meter binders | Counters, timers, gauges, distribution summaries |
| Micrometer Observation | Models an operation capable of producing multiple signals via handlers | Observation context, low/high cardinality key-values |
| Micrometer Tracing | Implementation-agnostic tracing API | Tracer, Span, Baggage, current trace context |
| Micrometer Tracing OTel Bridge | Connects Micrometer Tracing API to the OpenTelemetry tracing implementation | Spans and trace context |
| Micrometer OTLP MeterRegistry | Exports Micrometer meters via OTLP | Metrics |
| OpenTelemetry API/SDK | Standardized API and runtime for traces, metrics, and logs | Traces, metrics, logs |
| OpenTelemetry Java Agent | Automatically instruments frameworks and libraries in the JVM | Primarily spans, context propagation, and some metrics depending on instrumentation |
| Spring Boot Actuator | Integrates health, metrics, and management endpoints | Application health and Micrometer meters |

Micrometer Observation is a useful abstraction in Spring. One Observation can be processed by multiple `ObservationHandler`s: a handler that creates timers/counters, a handler that creates spans via Micrometer Tracing, or a custom handler. How handlers are combined determines which signals an operation produces.

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["Micrometer Observation API"]
    B --> C["Observation handlers"]
    C --> D["MeterObservationHandler"]
    C --> E["Tracing handler"]
    D --> F["Micrometer MeterRegistry"]
    F --> G["OTLP MeterRegistry / Prometheus registry"]
    E --> H["Micrometer Tracing API"]
    H --> I["OpenTelemetry tracing bridge"]
    I --> J["OpenTelemetry SDK"]
    J --> K["OTLP trace exporter"]
    G --> L["OpenTelemetry Collector"]
    K --> L
    M["Java Agent instrumentation"] --> J
    L --> N["Telemetry backend"]
~~~

The diagram illustrates one deployable model. Actual setups may use Prometheus scraping, the OTLP registry, an OTel SDK exporter, or the Java Agent's own exporter. Not every application needs all of these paths.

## Distinguishing the Tracing Bridge from Metrics Registries

`micrometer-tracing-bridge-otel` implements the Micrometer Tracing API using OpenTelemetry. It allows code or Observation handlers to program against Micrometer abstractions while creating spans through the OpenTelemetry tracing implementation. This bridge does not automatically turn every `MeterRegistry` into an OpenTelemetry `MeterProvider` and does not replace a metrics exporter.

For metrics, Micrometer can export through an appropriate registry, such as a Prometheus registry or an OTLP registry when supported by the Micrometer version in use. An application can also create metrics directly with the OpenTelemetry Metrics API and configure an OTel `MeterProvider`/exporter separately.

| Need | Common Component | Note |
|---|---|---|
| Micrometer Tracing API emitting spans via OTel | `micrometer-tracing-bridge-otel` | Requires tracing SDK/exporter to be configured properly |
| Micrometer meters sent via OTLP | Micrometer OTLP registry | Registry has its own exporter and export interval |
| Instrument metrics directly with OTel API | OTel Metrics API/SDK and metric exporter | Does not automatically pick up all Micrometer meters |
| Auto-generate spans for HTTP/JDBC/Kafka | Java Agent or framework instrumentation | Verify against duplicates with Observation/manual spans |
| Health and management | Spring Boot Actuator | Metrics endpoints may differ from the OTLP export path |

A common design mistake is adding the tracing bridge and expecting Micrometer counters to show up in OTLP. The tracing bridge only handles tracing abstractions; metrics still require a separately wired registry or OTel `MeterProvider`.

## Measurement Ownership

Ownership means defining which component is responsible for generating a specific measurement and maintaining its semantics. For example, an HTTP server request count might be generated by Spring Boot/Micrometer, by OTel Java Agent instrumentation, or by manual code. If all three emit metrics for the same request without distinguishing intent, dashboards can double-count.

Assign an owner by operation and signal:

| Operation | Traces | Metrics | Logs |
|---|---|---|---|
| HTTP server request | Choose Java Agent/framework instrumentation or Micrometer Observation tracing handler as the primary server span | Pick one authoritative request timer/count source | Application logging per correlation policy |
| HTTP client call | Choose Agent or client instrumentation to create the client span | Pick client request meter if needed | Error logging at application boundaries |
| Database call | Choose JDBC/R2DBC instrumentation or manual spans for uninstrumented ops | Pick pool/operation metrics from Micrometer or driver | Redacted error logging |
| Business operation | Manual span or Observation tracing handler | Observation meter handler or Micrometer meter | Structured business log when needed |
| Message publish/consume | Choose messaging instrumentation or Observation/manual tracing | Pick throughput/lag/error meters | Retry/dead-letter logs per policy |

An entire application does not have to use just one library. An application can use the Java Agent for HTTP/JDBC spans, Micrometer for application metrics, and Micrometer Observation for business operations. What must be avoided is having two instrumentations own the same operation unintentionally.

### Inventory Before Enabling Additional Instrumentation

For each operation, document:

- Operation name and start/end boundaries.
- Component currently creating the span or meter.
- Export path and receiving backend.
- Emitted attributes/tags and normalization rules.
- Whether the Java Agent, Spring Boot auto-configuration, Micrometer Observation, or manual code is active.
- Whether data is duplicated in the backend or dashboards.

Inspect a sample trace and sample metric before enabling another bridge/agent. A doubling of span or counter counts after rollout is a signal to investigate, though it can also represent two distinct valid measurements; compare names, kinds, parents, attributes, and semantics.

## Using Micrometer Observation to Unify Operations

Observation describes an operation and lets handlers generate the appropriate signals. In Spring Boot, `ObservationRegistry` is typically auto-configured when Actuator and the required Micrometer components are present.

Example creating an Observation for inventory reservation:

~~~java
Observation.createNotStarted("inventory.reserve", observationRegistry)
    .lowCardinalityKeyValue("operation", "reserve")
    .highCardinalityKeyValue("order.id", orderId)
    .observe(() -> inventoryService.reserve(orderId));
~~~

In the example, low-cardinality key-values can be added to both metrics and traces by the respective handlers. High-cardinality key-values are intended for tracing context and should not become metric tags. Data types and key usage must follow application policy; only add `order.id` to spans when truly necessary and allowed by data governance.

Do not attach `result=success` before the operation executes if it can fail. If an outcome dimension is needed, record the result only after knowing whether the operation succeeded or failed via an appropriate context/convention/handler; do not emit false success values when exceptions occur. The Observation should wrap the true duration of the operation and terminate even when an exception is thrown.

### Conventions for Observation

To keep names and tags consistent, define a reusable convention instead of setting keys at every call site:

~~~java
class InventoryReserveObservationConvention
        implements ObservationConvention<Observation.Context> {

    @Override
    public boolean supportsContext(Observation.Context context) {
        return context instanceof InventoryReserveContext;
    }

    @Override
    public String getName() {
        return "inventory.reserve";
    }

    @Override
    public KeyValues getLowCardinalityKeyValues(
            Observation.Context context) {
        InventoryReserveContext reserve =
            (InventoryReserveContext) context;
        return KeyValues.of(
            KeyValue.of("operation", "reserve"),
            KeyValue.of("result", reserve.getResult())
        );
    }
}
~~~

This is an illustrative pattern; custom contexts and conventions must be registered with `ObservationRegistry` according to the project's Micrometer API version. Stable conventions keep metrics and traces using the same operation name and bounded dimensions.

## Trace Path Through the Micrometer Tracing Bridge

When using the OTel bridge, the tracing flow is typically:

1. Spring/Micrometer Observation creates an operation.
2. The Tracing `ObservationHandler` calls the Micrometer `Tracer`.
3. The Micrometer `Tracer` is implemented by the OTel bridge.
4. The OpenTelemetry SDK creates the Span and manages context.
5. `SpanProcessor` and the OTLP exporter send the span to the Collector/backend.

Illustrative Maven dependency set:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

This is a dependency example for the Spring Boot/Micrometer Tracing model using the OTel bridge. Let Spring Boot dependency management or a compatible BOM manage versions; do not pick three independent versions manually. How exporters are auto-configured and endpoint property names change across Spring Boot/Micrometer releases, so consult documentation for the exact version in use.

Once the bridge is active, verify a request has the expected server span and downstream client span. If the Java Agent also instruments HTTP servers/clients, confirm there are not two server spans representing the same request. You can keep the Agent for other libraries and disable/tune overlapping instrumentations according to the active agent/version config.

### Context Propagation

The Micrometer Tracing bridge uses OpenTelemetry context to link spans. When requests cross HTTP clients, executors, or messaging, propagation must preserve the correct parent or link for the operation. If custom code creates a span without making it current context, downstream spans may become roots or attach to the wrong parent.

Test trace IDs and parent span IDs across a cross-service request. Do not just check that two spans appear in the backend; verify parent-child relationships and proper trace context injection/extraction.

## Metrics Path Through a Micrometer Registry

Micrometer metrics are registered in a `MeterRegistry`. Example:

~~~java
Counter counter = Counter.builder("orders.created")
    .description("Number of created orders")
    .tag("channel", channel)
    .register(meterRegistry);

counter.increment();

Timer timer = Timer.builder("inventory.reserve")
    .description("Time spent reserving inventory")
    .tag("result", result)
    .register(meterRegistry);

timer.record(() -> inventoryService.reserve(orderId));
~~~

If using the OTLP registry, Micrometer exports meters per that registry's mechanism and interval. Dependency example:

~~~xml
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
~~~

Only add this dependency when the project's Micrometer release train provides this registry and its configuration is supported. The registry has its own endpoint, step/interval, resource attributes, and exporter behavior. Verify the OTLP metrics URL/path, transport, and authentication with the Collector receiver. Do not assume OTel SDK OTLP trace configuration automatically controls Micrometer's OTLP registry.

### Micrometer Metrics and OTel Metrics API Are Two Different Instrument Sources

Micrometer's OTLP registry exports meters belonging to Micrometer. The OpenTelemetry Metrics API creates instruments belonging to the OTel `MeterProvider`. If the same event is recorded via both APIs and both export to the backend, the backend may receive two metric names or two series describing the same event.

Choose one of these approaches:

- Use Micrometer as the primary metrics API and export via an appropriate registry.
- Use the OpenTelemetry Metrics API as the primary metrics API for code needing OTel directly.
- Use both in the same application with clear boundaries, separate naming conventions, and no double-recording of the same measurement.

There is no default metrics bridge simply because the application added `micrometer-tracing-bridge-otel`. Explicitly verify which meters are exported by which registry and which endpoint receives them.

## Java Agent in a Micrometer Setup

The Java Agent can automatically create spans for servlets, HTTP clients, JDBC, messaging, and supported libraries. Micrometer Observation can also create spans for certain operations via its tracing handler. These two paths can complement each other or overlap.

A common division of responsibilities:

| Scope | Suggested Owner | Check |
|---|---|---|
| HTTP server span | Java Agent or Spring/Micrometer tracing handler | Only one primary server span per inbound request |
| HTTP client span | Agent or chosen client instrumentation | Parent matches the calling operation |
| JDBC span | Agent JDBC instrumentation | No manual span duplicating the SQL operation |
| Business span | Micrometer Observation or OTel manual span | Stable operation name and accurate parent |
| Application metrics | Micrometer `MeterRegistry` | One timer/counter per semantic meaning |
| JVM metrics | One chosen runtime instrumentation/binder | No two sets of JVM meters with duplicate names/meanings |

You do not necessarily have to disable the entire Java Agent when using Micrometer. Disable or tune only the overlapping instrumentations based on actual traces and the running agent version's configuration. If two spans have the same name, inspect kind, scope, parent, and attributes before deciding which one is redundant.

## Cardinality Rules and Low/High Cardinality

Observation separates low-cardinality and high-cardinality key-values so handlers can apply distinct policies:

- Low-cardinality values suit metrics because their domain is bounded, such as operation, method, outcome, or route template.
- High-cardinality values suit traces when investigating specific requests, such as order ID or request ID, while still respecting privacy and indexing costs.

| Attribute | Metrics | Traces | Notes |
|---|---|---|---|
| `operation=reserve` | Keep | Keep | Small value domain |
| `result=success/error` | Keep | Keep | Standardized outcome |
| `http.route=/orders/{id}` | Keep if route set is bounded | Keep | Use route template |
| `order.id` | Do not use as tag | Can use if needed and permitted | High cardinality |
| `request.id` / `trace.id` | Do not use as tag | Span context already carries identifiers | Avoid multiplying metric cardinality |
| `user.email` | Do not use | Avoid or pseudonymize per policy | Personal data |

Do not turn high-cardinality Observation key-values into tags for every registry. Inspect custom `ObservationHandler`s and conventions to verify keys are classified correctly.

## Resource and Service Identity

Micrometer registries and the OpenTelemetry SDK may configure Resource/labels independently. Use the same logical service identifiers across signals:

- `service.name`: stable name of the service.
- `service.instance.id`: instance identifier when distinguishing replicas.
- `deployment.environment.name`: deployment environment.
- `service.version`: application version if managed consistently.

Do not put request-specific data like order ID or user ID into the Resource of a JVM serving many requests. Resource describes the telemetry producer, whereas operation attributes describe individual requests/operations.

When using multiple exporters, verify Resource attributes are converted consistently. If Micrometer's OTLP registry sends service labels different from the OTel SDK Resource, dashboards may split the same service into two groups.

## Logs and Correlation

Micrometer Observation/Tracing does not automatically establish an OTLP log pipeline. Logging frameworks like Logback or Log4j have their own appender/bridge paths. Micrometer Tracing can populate trace/span IDs into MDC for log correlation, while exporting logs via OpenTelemetry requires configuring the corresponding logging pipeline.

Verify:

- Trace ID and Span ID in MDC match the active span.
- MDC is cleared after the request so context does not leak across threads/requests.
- Async logging and executor propagation do not carry stale context.
- Log appenders export only once; do not simultaneously forward stdout via an agent/collector and directly export the same record unintentionally.
- Do not log tokens, cookies, payloads, or sensitive data to establish correlation.

## Endpoint Configuration and Verification

An application may run two independent exporters:

| Path | Data | Endpoints/Configs to Verify |
|---|---|---|
| OTel SDK via Micrometer Tracing bridge | Traces | OTLP trace endpoint, protocol, TLS, auth, timeout |
| Micrometer OTLP MeterRegistry | Metrics | OTLP metrics URL/path, step, resource attributes |
| OTel SDK Metrics API (if used) | Metrics | OTel `MeterProvider` and separate metric exporter |
| Logging appender/bridge | Logs | Separate log exporter endpoint and batching |

Configure endpoints per environment via config/secret management rather than hardcoding credentials in source code. On the Collector, enable receivers for the exact protocols and signals. If traces arrive while metrics do not, inspect the metrics registry independently rather than checking only the tracing bridge.

Actuator can expose `/actuator/metrics` or `/actuator/prometheus` for querying/scraping Micrometer meters. Those endpoints do not prove the OTLP registry is exporting successfully. Conversely, successful OTLP registry exports do not guarantee a Prometheus endpoint is exposed.

## Testing Ownership and Duplicates

Tests should validate counts and semantics, not just data presence:

1. Run a canary request through the HTTP server, calling a downstream service and executing a business operation.
2. Collect the trace and group spans by name, kind, instrumentation scope, and parent.
3. Confirm there is exactly one primary server span for the inbound request.
4. Confirm client spans and business spans belong to the expected trace.
5. Read the meter registry to confirm counters/timers increment exactly once per operation.
6. Verify the OTLP backend does not receive the same measurement from two exporters.
7. Verify Resource/service identity is consistent across traces and metrics.
8. Trigger an exception and confirm status/error metrics are not double-counted.
9. Send multiple requests with varying IDs and confirm metric series counts do not grow with IDs.
10. Verify async requests do not carry MDC or span context over to subsequent requests.

### Unit Testing Micrometer Metrics

`SimpleMeterRegistry` is well suited for checking meter registration and updates:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
Counter counter = Counter.builder("orders.created")
    .tag("channel", "web")
    .register(registry);

counter.increment();

assertEquals(1.0, registry.get("orders.created")
    .tag("channel", "web")
    .counter()
    .count());
~~~

This unit test does not verify OTLP export. To test exporting, use an appropriate test registry/exporter or Collector test receiver and inspect the actual payloads.

### Integration Testing the Tracing Bridge

With the Micrometer Tracing OTel bridge, configure a test OTel SDK and exporter in the test context if the application allows provider injection. Use an in-memory span exporter to confirm spans created by Observation handlers. When the Java Agent manages the provider, run a separate JVM test and collect spans through an OTLP receiver; do not create a second SDK in a unit test and assume it proves the agent exports.

Inspect name, kind, parent, tags, and status. An Observation can produce both a timer and a span via handlers; tests should confirm which handlers are registered and that two tracing handlers are not processing the same observation.

## Transitioning Between Micrometer and OpenTelemetry

You do not need to migrate all instrumentation at once. A low-risk roadmap:

1. Inventory existing meters, observations, tracers, Java Agent modules, and exporters.
2. Pick a pilot operation and define owners for traces/metrics/logs.
3. Standardize service identity, names, low-cardinality tags, and semantic conventions.
4. Add the tracing bridge or OTLP metrics registry separately for the signal being migrated.
5. Verify there are no duplicates before rolling out broadly.
6. Run limited parallel comparison if needed, but keep metric names/tenants distinct to prevent double summation.
7. Compare volume, cardinality, latency, parent topology, and backend ingestion.
8. Switch dashboards/alerts to the new schema once new data stabilizes.
9. Disable old exporters or instrumentations after the migration window.

Do not let two pipelines write the same metric name and labels during dual-write if the backend will sum or overwrite them without differentiation. For reconciliation, use a temporary namespace or distinct Resource attribute for the canary and remove it after migration.

## Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Spans arrive, but Micrometer metrics are missing in OTLP | Only tracing bridge installed; missing OTLP `MeterRegistry` | Check registry dependency, endpoint, and export step |
| Metrics arrive, but spans are missing | Tracing bridge/provider/exporter unconfigured or sampler drops spans | Check tracing dependencies, sampler, and exporter logs |
| Two server spans for one request | Agent and Micrometer/framework handler both instrument HTTP | Compare kind, scope, parent; select one owner |
| Request counter doubles | Two meter handlers or manual counter recording the same event | Inspect `ObservationRegistry` handlers and meter registrations |
| Metrics split into two service groups | Resource/service labels differ between registry and OTel SDK | Standardize `service.name`, environment, and instance identity |
| Series grow with order IDs | High-cardinality key-value added to meter tags | Move ID to span attributes or remove |
| Timer lacks duration | Observation does not wrap operation or handler is unregistered | Check lifecycle and `MeterObservationHandler` |
| Span lacks parent in async code | Context not captured/propagated | Check executor/task decorators and tracing context |
| Actuator shows metrics, but backend does not | Actuator reads local registry; OTLP exporter is not sending | Test the exporter path independently |
| Logs lack trace ID | MDC correlation disabled or context not propagated | Check tracing integration and async MDC cleanup |

## Ownership and Compatibility Checklist

- Distinguish Micrometer Core, Observation, Tracing bridge, OTLP `MeterRegistry`, and OTel SDK.
- Remember that `micrometer-tracing-bridge-otel` bridges tracing and does not automatically export Micrometer metrics.
- Pick one owner per server/client/database/business operation and signal.
- Avoid duplicate instrumentation across the Java Agent, framework auto-configuration, and manual code.
- Use Observation conventions to standardize operation names and tags.
- Put only low-cardinality key-values into metrics.
- Keep high-cardinality values out of metric tags; consider privacy even for span attributes.
- Use an intentional registry/export path per meter.
- Standardize Resource/service identity across Micrometer and OTel exporters.
- Separate configuration for traces, metrics, and logs; verify endpoints/transports individually.
- Check Actuator endpoints independently from OTLP delivery.
- Unit test meters with a test registry and spans with an in-memory exporter.
- Integration test against an OTLP receiver to catch duplicates and Resource mismatches.
- Plan migrations with canaries, dashboard updates, rollback, and decommissioning windows for old pipelines.

Micrometer and OpenTelemetry can coexist cleanly in Spring Boot when boundaries are clearly defined. Micrometer Observation describes operations and dispatches context to handlers; the Micrometer Tracing bridge connects the tracing API to OTel; Micrometer's OTLP registry exports meters; and the OTel SDK/Java Agent provides additional instrumentation and export paths. Only by knowing which component creates spans, which records meters, and which exporter sends each signal can teams prevent duplicates, keep cardinality within limits, and evolve the ecosystem without skewing operational metrics.

## References

- Micrometer Observation: https://docs.micrometer.io/micrometer/reference/observation.html
- Micrometer Tracing: https://docs.micrometer.io/tracing/reference/
- Micrometer registries: https://docs.micrometer.io/micrometer/reference/implementations.html
- Spring Boot Actuator metrics: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- OpenTelemetry Java: https://opentelemetry.io/docs/languages/java/