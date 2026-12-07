# Risks of Duplicate SDKs, Spans, or Measurements When Enabling Multiple Mechanisms

A Java/Spring Boot application may simultaneously contain the OpenTelemetry Java Agent, the OpenTelemetry Spring Boot starter, a manually initialized SDK, Micrometer, Spring Observation, and dedicated log export configurations. Each component can generate or forward telemetry. Without explicitly defining which component owns the SDK and instrumentation at each boundary, the application can produce duplicate spans, record single events multiple times, export the same metric over multiple paths, or cause services to use different `OpenTelemetry` instances.

With the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, the goal is to keep traces, metrics, and logs in a unified context when Java/Spring Boot applications send telemetry through the Collector. Achieving that requires distinguishing three issues: multiple coexisting SDKs/providers, multiple instrumentations observing the same operation, and multiple exporters sending the same data. Each has different symptoms and must be addressed at the right layer.

## 1. Three Forms of Overlap to Distinguish

Having multiple observability dependencies does not automatically mean data is duplicated. Problems arise when two mechanisms share ownership of the same responsibility or send the same measurement to one backend unintentionally.

| Form of overlap | What happens | Common consequence |
|---|---|---|
| Multiple SDKs or providers | Multiple components create separate `OpenTelemetrySdk`, providers, or global instances | Telemetry splits across pipelines, mismatched config, global registration errors, or unclear shutdown ownership |
| Multiple instrumentations | Agent, starter, bridge, or manual code all instrument the same HTTP request, JDBC call, or message | Duplicate spans, double-counted metrics, hard-to-read trace trees |
| Multiple export paths | The same data is sent to the same backend through multiple exporters/registries/pipelines | Backend receives copies and totals may be multiplied |

All three forms can happen together. For instance, the Java Agent and starter both initialize pipelines while Micrometer Tracing and the agent both create server spans. A Micrometer registry and an OTel metric exporter can also send equivalent measurements to the same backend. Find the exact origin of each stream before changing configuration.

## 2. Map of Components That Can Co-Produce Telemetry

In a Spring Boot application, the following components may coexist:

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Java Agent]
    A --> C[OpenTelemetry Spring Boot starter]
    A --> D[Manually initialized SDK]
    A --> E[Micrometer / Spring Observation]
    A --> F[Logging appender or bridge]
    B --> G[Instrumentation and SDK pipeline]
    C --> H[Instrumentation and SDK pipeline]
    D --> I[Custom SDK pipeline]
    E --> J[Micrometer registry / Tracing bridge]
    F --> K[Log export pipeline]
    G --> L[Collector / Backend]
    H --> L
    I --> L
    J --> L
    K --> L
```

The diagram shows that multiple paths can exist. That is not inherently wrong: a system may intentionally send metrics and traces from different sources, or fan out telemetry to two separate backends. The risk is when those paths measure the same event or send duplicate copies to a single destination that the backend cannot distinguish.

## 3. Multiple SDKs and Providers: The Ownership Problem

The `OpenTelemetry` API is the entry point for tracers, meters, and propagators. The SDK provides the providers, processors, readers, samplers, and exporters that collect, process, and export data. In a typical application, there should be one clear owner for the primary SDK pipeline.

For example, the Java Agent normally initializes the runtime SDK and registers a global `OpenTelemetry` instance shared by instrumentation and application APIs. The Spring Boot starter can also auto-configure the SDK and expose beans in the `ApplicationContext`. If the application constructs an additional `OpenTelemetrySdk` inside `@Configuration`, multiple providers or independent pipelines can emerge.

Possible symptoms:

- Startup logs warn or error when one component attempts to register `GlobalOpenTelemetry` after a global instance is already set.
- Code calling `GlobalOpenTelemetry.get()` sees a different instance than the `OpenTelemetry` bean injected from Spring.
- Manually created spans go to one exporter while agent-created spans go to another.
- Samplers, Resources, or propagators differ across pipelines.
- One provider shuts down while another component is still using it.
- Incomplete flush/shutdown because components do not agree on who closes the provider.

Not every multi-provider setup fails immediately. Some applications intentionally use a dedicated SDK for a subsystem or tests. However, if providers serve the same request flow, determine how context and exporters connect. Two `Tracer`s obtained from the same `OpenTelemetry` instance are normal; two independent SDKs instrumenting the same operation warrants review.

### Example of manual SDK initialization overlapping auto-configuration

The following snippet illustrates a self-constructed SDK registering globally:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(spanExporter))
    .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .buildAndRegisterGlobal();
```

If the Java Agent or starter already owns the global instance and SDK pipeline, registering another can fail or create a setup where application code uses OpenTelemetry inconsistently. Do not add this initialization block merely to obtain a `Tracer`. Obtain the API from the instance provided by your chosen integration mechanism.

If a custom SDK is truly needed, identify which auto-configuration is replaced, who owns exporters/providers, and who invokes `shutdown()`. Any replacement configuration must follow the documentation for the exact starter/agent version in use.

## 4. Java Agent and Spring Boot Starter Instrumenting the Same Request

The Java Agent instruments libraries at runtime. The Spring Boot starter can activate built-in instrumentations within the Spring ecosystem. If both observe a boundary such as HTTP server, HTTP client, JDBC, or messaging, two spans describing the same operation may appear.

For instance, a request entering Spring MVC may be observed by the agent's servlet instrumentation and an instrumentation based on Spring Observation/bridge. Traces can display two nearly simultaneous server spans, or two differently named spans representing the same request.

```mermaid
sequenceDiagram
    participant Client
    participant App as Spring Boot service
    participant Agent as Java Agent instrumentation
    participant Bridge as Spring/Observation instrumentation
    Client->>App: HTTP request
    App->>Agent: Servlet/server hook
    App->>Bridge: Spring observation hook
    Agent-->>Client: Server span A exported
    Bridge-->>Client: Server span B exported
```

This is an illustrative scenario. Actual spans depend on enabled modules and versions; not every agent + starter combination produces duplicates. Check the support matrix and real traces before drawing conclusions.

### Signs of duplicate spans

- A single simple request creates multiple server spans playing the same role on the same service.
- Two spans share nearly identical start/end timestamps and the same route/method.
- The trace tree shows two parallel branches describing a single HTTP call or JDBC operation.
- One downstream call creates multiple equivalent client spans.
- Spans per request jump noticeably after adding a starter, agent, or Micrometer bridge.
- Overlapping spans have differing instrumentation scopes or source-identifying attributes.

Spans sharing the same name are not always duplicates: a request may invoke the same operation multiple times or retry. Compare parent, timing, attributes, endpoints, and actual call counts. Conversely, duplicate spans may carry different names when two instrumentations use different naming conventions.

## 5. Micrometer Tracing and Spring Observation Can Create Duplicate Spans

Spring Boot provides the Observation and Micrometer Tracing ecosystem. Micrometer Tracing can use the OpenTelemetry bridge to create traces/spans from observations. If the Java Agent or another instrumentation simultaneously observes the same Spring MVC, WebFlux, or HTTP client, one operation can be recorded twice.

Before enabling the bridge, verify:

- At which boundaries Spring Observation is being used.
- Which Micrometer Tracing bridge is active.
- Whether any registry or exporter is exporting Micrometer metrics.
- Whether the Java Agent/starter has matching instrumentation for the same libraries.
- Whether manual code wraps an already-instrumented observation with another span.

Do not disable all of Micrometer or the entire agent just because two spans appear. Pinpoint the exact overlapping boundary and choose one component as owner for that boundary. Other instrumentations may still be needed where they observe distinct libraries or domain steps.

## 6. Duplicate Metrics Between Micrometer and OpenTelemetry

Metrics can be recorded from multiple APIs. For example, Spring Boot Actuator/Micrometer can record HTTP server request counts and JVM metrics; the OpenTelemetry Java Agent or starter can also provide metrics from corresponding instrumentations. An application may also create custom metrics via the OTel API.

If two sources record the same quantity to the same backend, you may encounter:

- Request totals or error counts doubled.
- Two differently named metrics with identical semantics, causing dashboards to pick the wrong one or sum both.
- Identical metric names with differing units, attributes, or temporality.
- Inflated cardinality because the two sources use different attribute sets.
- One registry exporting OTLP while the OTel SDK also exports OTLP to the same Collector, sending two equivalent streams to the backend.

### Example of double-counting requests

Suppose one HTTP request increments metric A from agent instrumentation and metric B from Micrometer Observation. If a dashboard sums A and B for total requests, every request is counted twice. If both map to the same metric identity, the backend may merge them or store competing series depending on format and exporter.

Do not look solely at metric names. Compare description, unit, type, Resource, attributes, instrumentation scope, and how values increment. Two differently named metrics can still measure the same event; two metrics sharing a name can still differ in semantics.

### Choosing one authoritative source

For each quantity, designate the authoritative owner:

| Quantity | Example owner | What to avoid |
|---|---|---|
| HTTP server request duration | OTel instrumentation or Micrometer Observation/bridge | Two sources recording request duration and dashboards summing both |
| JVM heap and GC | One chosen instrumentation/binder set | Exporting two metric sets with identical meaning without distinguishing sources |
| Business metrics like successful orders | One business metrics bean | Incrementing both a `Counter` and an equivalent Micrometer counter for the same event |
| Queue depth | One authoritative state reader | Reading the same queue through multiple binders and double-counting |

You can retain two metric systems if they serve distinct purposes, provided names, scopes, or attributes are unambiguous and dashboards query exactly one source per calculation.

## 7. Multiple Exporters Are Not Always Duplicates

An SDK may intentionally send the same telemetry to multiple backends—for example, one long-term archive and one fast troubleshooting store. This is fan-out. It is not a bug when each backend receives one intended copy by design.

Duplicates occur when the same data reaches the same backend over multiple paths. Examples:

- The OTel SDK sends OTLP directly to backend A while also sending to a Collector that exports back to backend A.
- Two Collector pipelines receive the same stream and both export to the same tenant/backend.
- A Micrometer OTLP registry and OTel OTLP exporter both send an equivalent metric to the same endpoint.
- A Logback appender sends OTLP logs directly while a log collector/agent also tails the same log file and exports to the same destination.

Diagram the path for each signal and specify source, exporter, Collector pipeline, and final destination. If fan-out is needed, prefer performing it at one managed point such as the Collector, or explicitly document which backend each SDK exporter targets.

## 8. Log Correlation Differs from Log Export

The Java Agent or logging integration can place `trace_id` and `span_id` into MDC so logs link to traces. That is log correlation. It does not necessarily mean log records are exported via the OpenTelemetry Logs SDK.

Logs can travel along multiple paths:

- Logback/Log4j appender writing to files or stdout.
- OpenTelemetry appender/exporter sending log records directly over OTLP.
- Collector agent reading stdout/files and forwarding logs to a backend.
- Platform logging driver capturing container logs and forwarding to centralized logging.

If a log is both sent directly via an OTLP appender and collected from stdout/files to the same backend, logs can appear twice. If only MDC correlation is configured without a log exporter, logs have trace IDs in files yet may never appear as log records in the OTLP pipeline.

Choose one primary export path per log source. When targeting multiple destinations, define intentional fan-out and ensure the backend does not ingest both the direct stream and the Collector stream as two independent events. Inspect timestamp, body, severity, Resource, and trace context to spot duplicate logs.

## 9. Risks from Multiple Resources and Propagators

Multiple SDKs can produce differing Resources for the same service: one pipeline sets `service.name=order-service`, while another uses a default name or lacks `service.instance.id`. The backend may then split one service into multiple groups or mis-merge instances.

Multiple instrumentations can also configure conflicting propagators or samplers. If two pipelines create independent spans, one span may be sampled and exported while the other is dropped; downstream context can become inconsistent. If two mechanisms inject headers, the later write may overwrite the earlier one or drop needed metadata.

Fields to cross-check:

- `service.name`, `service.namespace`, `service.version`, `service.instance.id`.
- Instrumentation scope name/version.
- Trace ID, span ID, parent span ID, and trace flags.
- Sampler and sampling decision.
- Active propagators, especially W3C Trace Context and Baggage.
- OTLP endpoint, protocol, and exporter identity.

Do not use differing Resources to mask duplicates. Resource must accurately describe the service/instance; distinguishing instrumentation sources belongs in scope or intentional attributes without corrupting service identity.

## 10. Choosing One SDK Owner for the Application

In typical configurations, choose one of these options as the primary owner:

| Option | SDK owner | How the application accesses the API |
|---|---|---|
| Java Agent | Java Agent runtime | `GlobalOpenTelemetry.get()` or an adapter bean referencing that instance |
| Spring Boot starter | Starter auto-configuration | Inject the `OpenTelemetry` bean and obtain `Tracer`/`Meter` from it |
| Self-configured SDK | Application-owned configuration | Inject beans created by configuration; centrally manage provider/exporter/shutdown |

Do not initialize an SDK manually just to add a business span. API instrumentation can share the chosen SDK owner. If custom SDK configuration is required, replace auto-configuration in the manner supported by documentation for your exact version.

### Rules when using the Java Agent

- Let the agent own the runtime SDK and instrumentation.
- Business code uses the OpenTelemetry API via the global instance or an adapter bean.
- Do not add the starter just to obtain an `OpenTelemetry` bean if doing so creates a second SDK pipeline.
- If additional Spring instrumentation is needed, check whether the agent already covers that boundary and pick a compatible module.

### Rules when using the Spring Boot starter

- Let the starter own the SDK and beans per chosen configuration.
- Inject `OpenTelemetry` instead of building another provider in each service.
- Do not attach the Java Agent to re-instrument boundaries already owned by the starter/bridge without an overlap-avoidance plan.
- Add extra instrumentation dependencies only when the starter does not cover a needed library and compatibility has been verified.

### Rules when self-configuring the SDK

- Build providers, processors, readers, and exporters in a single composition root.
- Register the global instance exactly once if the architecture requires global access.
- Define clearly which component calls `forceFlush()` and `shutdown()`.
- Do not let both the Spring context and an agent shutdown hook close providers they do not own.

## 11. Choosing One Instrumentation Owner per Boundary

SDK ownership and instrumentation ownership are related but distinct concepts. One SDK can receive spans from many instrumentation scopes; that is normal. The issue is two instrumentations creating spans for the exact same operation.

Build an ownership table for core boundaries:

| Boundary | Chosen owner | Components to check for overlap |
|---|---|---|
| HTTP server | Agent or Spring/Observation bridge | Servlet instrumentation, Spring MVC/WebFlux instrumentation, custom filters |
| HTTP client | Agent or corresponding client instrumentation | Micrometer observation, custom interceptors, agent modules |
| JDBC | Agent or manual JDBC instrumentation | DataSource proxy, JDBC agent module, ORM instrumentation |
| Messaging | Agent or messaging instrumentation | Producer/consumer interceptors and custom wrappers |
| Business operation | Business code | Manual spans repeated across service and repository describing the same step |
| JVM/runtime metrics | One chosen binder/instrumentation | Micrometer binders, agent metrics, custom JMX readers |
| Logs | Chosen appender/exporter or platform collector | OTLP appender, stdout/file collector, logging agent integration |

Owners can differ across boundaries. For instance, the agent owns JDBC and HTTP client, while business code owns the `order.validate` span. What matters is that each operation is instrumented once according to its intended semantics.

## 12. Inspecting Traces to Identify Duplicate Spans

Pick a simple reproducible request, such as `GET /orders/{id}` calling one downstream service and one database query. Then inspect the trace tree:

1. How many server spans represent the request at the receiving service?
2. How many client spans exist for a single actual outbound HTTP call?
3. How many JDBC spans exist for a single query?
4. Do two suspected duplicate spans share the same route, method, peer, database operation, and time window?
5. Do their parent span IDs make sense or sit side by side under the same parent?
6. What is the instrumentation scope of each span?
7. How does span count change when disabling individual instrumentation modules in a test environment?

A valid trace can contain multiple spans with the same name when the application genuinely calls an operation multiple times. A stronger indicator of duplication is two spans describing the same invocation, overlapping in time with matching attributes, created by two different scopes.

Do not delete a span solely because names look alike. Cross-check traces against application logs, request counts, downstream call counts, and instrumentation scopes. If a manual filter and servlet instrumentation both create server spans, designate one of them as the owner.

## 13. Inspecting Metrics to Identify Doubled Measurements

For metrics, create a scenario with a known event count—for example, sending 10 successful requests and 2 failed requests. Compare expected counts against data at:

- Micrometer registry or OTel SDK aggregation.
- OTLP payload sent from the application.
- Collector after receivers and processors.
- Backend after ingestion.
- Queries/dashboards in use.

Inspect names, units, types, Resource, attributes, and instrumentation scope. If counts jump from 12 to 24 right after enabling a bridge, verify whether two sources are recording the same request. If two metric names exist, confirm dashboards are not summing both into one chart.

For Histograms, check `count`, `sum`, and bucket boundaries; for Counters, check monotonicity and temporality. Do not sum cumulative series across collection intervals as though they were delta. Nor should metrics with different units be combined simply because their names look similar.

## 14. Inspecting Logs and Export Paths

Emit a unique log marker in a test request, such as `otel-duplicate-check-<request-id>` used in test environments. Check how many times the marker appears in the backend and over which paths.

Cross-check:

- Active appenders in Logback/Log4j.
- Whether the agent enables related logging instrumentation or log exporters.
- Whether a separate OpenTelemetry appender is declared.
- Whether the container runtime collects stdout/stderr and forwards via a Collector/agent.
- Whether the Collector ingests the same log through two receivers/pipelines.
- Whether trace correlation fields are added once or overwritten.

Do not confuse a log having `trace_id` in MDC with the log being exported via OTLP. One path may only add correlation while another ships records. When configuring multiple destinations, document intentional fan-out and verify the backend does not merge incorrectly or store duplicates.

## 15. How to Reduce Overlap by Scenario

| Scenario | Resolution |
|---|---|
| Agent and starter both creating SDK/instrumentation | Pick one primary mechanism; if combining, specify which modules belong to each side and disable overlapping ones per exact version docs |
| Manual SDK alongside starter | Use starter beans or intentionally replace auto-configuration; do not create a second provider just for the API |
| Agent and Micrometer Tracing both instrumenting HTTP | Pick one bridge/instrumentation owner for the HTTP boundary; re-verify traces after changing |
| Micrometer and OTel both recording a business metric | Pick one API/source of truth or clearly separate two metrics with distinct purposes |
| Two exporters sending the same stream to the same backend | Keep one export path or configure managed fan-out at a single point |
| OTLP appender and stdout collector both exporting a log | Pick one export path per log source or differentiate destinations intentionally |
| Manual code creating spans around auto-instrumented HTTP/JDBC | Remove duplicate spans; keep spans for business steps with distinct meaning |
| Differing Resources across pipelines | Align service identity and Resource detectors; do not use fake Resources to tell instrumentations apart |

Do not apply one generic property to disable instrumentation across all versions. Property names, module IDs, and auto-configuration conditions change across agent/starter releases. Check the exact documentation and adjust only the overlapping module.

## 16. Example: Choosing One Primary Configuration for Spring Boot

### Option A: Java Agent as owner

The application runs with the agent JAR and OTLP configuration via environment variables. Business code uses `GlobalOpenTelemetry.get()` or an adapter bean referencing that instance. No additional OTel SDK is initialized inside `@Configuration`. If using Micrometer, retain bridges/registries only for measurements the agent does not own and verify no duplicate recording occurs.

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

java -javaagent:/otel/opentelemetry-javaagent.jar -jar /app/order-service.jar
```

### Option B: Spring Boot starter as owner

The application declares a compatible starter in dependency management, configures Resource and OTLP via starter-supported properties, and injects the `OpenTelemetry` bean into services. Do not add the agent to re-instrument the same HTTP/JDBC boundaries. If instrumentation is needed for a library not covered by the starter, evaluate supplemental instrumentation modules before adding the agent.

```java
@Configuration
public class OrderTelemetryConfiguration {
    @Bean
    public OrderTracer orderTracer(OpenTelemetry openTelemetry) {
        return new OrderTracer(openTelemetry.getTracer("com.example.orders"));
    }
}
```

The bean above only creates an adapter for the tracer from the same `OpenTelemetry` instance; it does not initialize a new SDK or exporter.

### Option C: Application-owned SDK

Choose only when custom configuration requirements cannot be satisfied by the agent or starter. Build the SDK in one place, expose a single bean to the application, configure Resource, sampler, processors, readers, and exporters; disable or replace relevant auto-configurations per version documentation. The application must manage shutdown/flush and ensure any active automatic instrumentation uses that exact instance.

## 17. Verification Workflow Before and After Changes

Perform in a test or canary environment using a reproducible request:

1. **Inventory:** list Java Agent, starter, manual SDK, Micrometer Tracing, registries, logging appenders, and Collector pipelines.
2. **Select SDK owner:** identify the component creating primary providers, Resource, sampler, and exporters.
3. **Select instrumentation owners:** build an ownership table for HTTP, JDBC, messaging, business spans, JVM metrics, and logs.
4. **Capture baseline:** send one request and a known number of measurements; save the trace tree, metric values, and log record count.
5. **Change one mechanism:** enable/disable one module or export path at a time to isolate cause and effect.
6. **Verify traces:** inspect server/client/database spans, parent IDs, instrumentation scopes, and timings.
7. **Verify metrics:** inspect count, sum, buckets, unit, temporality, Resource, and attributes.
8. **Verify logs:** inspect log markers, correlation fields, and record count in the backend.
9. **Verify lifecycle:** confirm flush/shutdown of the SDK owner and absence of global registration errors.
10. **Canary rollout:** monitor dropped telemetry, CPU, memory, startup errors, and shifts in series/span volume.

When testing, changing one source at a time pinpoints the component producing duplicates. Disabling multiple components simultaneously can drop needed instrumentation and obscure the root cause.

## 18. Troubleshooting

| Symptom | Possible cause | Next check |
|---|---|---|
| `GlobalOpenTelemetry` registration error | Agent, starter, or manual SDK all registering globally | Check startup logs and identify the SDK owner |
| Trace has two server spans for one request | Agent and Spring/Micrometer instrumentation both observing HTTP | Compare instrumentation scopes and disable one module at that boundary |
| Client span duplicated | Agent, interceptor, and Observation client overlapping | Check client library, interceptors, and bridge |
| Manual span not in same trace as agent spans | Code obtaining instance from a different SDK or context not propagated | Compare global instance, bean, and trace context |
| Request count doubled | Micrometer and OTel instrumentation both recording a request | Compare metric scope, Resource, attributes, and registry/exporter |
| Metric has two names with same meaning | Two APIs/bridges using different conventions | Pick an authoritative dashboard source and standardize naming/semantics |
| Log marker appears twice | OTLP appender and stdout/file collector both exporting | Trace receiver and exporter paths |
| Inconsistent Resource service name | Multiple SDKs or differing configs | Align Resource and remove unnecessary pipelines |
| Trace splits into two pipelines | Instrumentations using different SDK/context instances | Check SDK owner, propagators, and exporters |
| Shutdown errors or final data loss | Multiple components closing or failing to flush provider | Assign lifecycle to one owner and check shutdown order |

If both traces and metrics appear twice, do not rush to adjust the Collector. Compare data right after the SDK against data at the Collector. If already duplicated before reaching the Collector, the fault lies in instrumentation or the SDK; if duplicated only after the Collector, inspect pipelines, routing, and exporters.

## 19. Safe Configuration Checklist

- [ ] Designated one primary SDK owner for the application.
- [ ] No manual `OpenTelemetrySdk` created alongside agent/starter without an explicit replacement design.
- [ ] Assigned owners for HTTP server/client, JDBC, messaging, and business spans.
- [ ] Micrometer Tracing/Observation bridge does not duplicate instrumentation on already-owned boundaries.
- [ ] Each business metric has one primary recording source or clearly distinct purposes.
- [ ] No two exporters send the same stream to the same backend outside intentional fan-out.
- [ ] Log correlation is distinguished from log export; each log source has a clear export path.
- [ ] Resource, sampler, propagators, and OTLP endpoint are consistent.
- [ ] Test traces have no duplicate spans and valid parent/trace IDs.
- [ ] Test metrics have accurate count, sum, unit, and temporality.
- [ ] Log markers appear the expected number of times.
- [ ] SDK has one lifecycle owner responsible for flush/shutdown.
- [ ] Instrumentation enable/disable properties verified for exact versions.
- [ ] Baseline, canary, and rollback plan are in place.

## 20. Design Principles

Distinguish SDK ownership, instrumentation ownership, and export routing. Pick one primary SDK owner; assign one instrumentation owner per boundary; and fan out telemetry only when destinations are clearly delineated. The Java Agent, Spring Boot starter, manual SDK, Micrometer, Observation, and logging integrations can coexist, provided they hold distinct responsibilities and do not record the same operation into one pipeline unintentionally.

When duplicate data is detected, trace the span, metric, or log from its origin to the backend. Compare instrumentation scope, Resource, attributes, timestamps, temporality, and exporter paths before altering configuration. With clear ownership and testing via predictable requests and measurements, Java/Spring Boot applications can combine observability tools while preserving readable trace trees, accurate measurements, and consistent log correlation.
