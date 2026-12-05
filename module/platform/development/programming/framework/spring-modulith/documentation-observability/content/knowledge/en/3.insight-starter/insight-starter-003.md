# Observability Components Pulled In

## 1. What Need Does Insight Starter Address?

In the **Insight starter** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module, we need to know exactly which observability components are brought into an application when declaring `spring-modulith-starter-insight`. The ultimate goal is to be able to **read application module structure** and **monitor real interactions between modules** in a Spring Boot application: the module graph via Actuator, metrics when publishing domain events, spans for calls across module boundaries, and traces linking processing steps.

Imagine a retail application consisting of `orders`, `inventory`, `payments`, and `notifications`. The development team wants to answer:

- When the application runs, which modules and dependencies does Spring Modulith recognize?
- Which module boundaries did an order request cross, and which step took the most time?
- How many `OrderPlaced` events were published from the `orders` module?
- If a trace breaks between the publisher and an asynchronously running listener, where does context propagation live?

**Insight starter** is a concise way to enable Spring Modulith's operational capabilities. You must distinguish between **libraries pulled onto the classpath**, **instrumentation capable of running**, and **data actually exported to a dashboard**. Those three states do not automatically imply one another.

## 2. Dependency Tree: What Does the Starter Include?

With **Spring Modulith 2.2.x**, the official documentation lists four direct components of `spring-modulith-starter-insight`:

| Pulled-in artifact | Role | Typical scope in starter |
| --- | --- | --- |
| `org.springframework.modulith:spring-modulith-actuator` | Exposes the application module model as a Spring Boot Actuator endpoint. | Runtime |
| `org.springframework.modulith:spring-modulith-observability-api` | Provides extension APIs for customizing Modulith metrics and observations. | Compile in the starter's POM |
| `org.springframework.modulith:spring-modulith-observability-core` | Execution infrastructure: instruments module interactions, creates observations/spans, and records domain event metrics. | Runtime |
| `org.springframework.boot:spring-boot-starter-actuator` | Spring Boot's Actuator foundation and Micrometer infrastructure, including appropriate operational endpoints. | Runtime |

These components also use other transitive dependencies, such as `spring-modulith-runtime` to initialize and access the `ApplicationModules` model at application runtime. **The table above shows the direct components documented for the starter, not the full list of every JAR on `runtimeClasspath`.**

```mermaid
flowchart TD
    A["spring-modulith-starter-insight"]
    A --> B["spring-modulith-actuator"]
    A --> C["spring-modulith-observability-api"]
    A --> D["spring-modulith-observability-core"]
    A --> E["spring-boot-starter-actuator"]
    B --> F["Spring Modulith runtime model"]
    D --> F
    B --> G["/actuator/modulith"]
    D --> H["Module entry spans"]
    D --> I["Domain-event metrics"]
    E --> J["Actuator + Micrometer foundation"]
    K["Tracer / exporter / monitoring backend"] -. "Configure additionally as needed" .-> H
    L["Metrics registry / monitoring backend"] -. "Configure additionally as needed" .-> I
```

The diagram depicts functional relationships for learning purposes, not every Maven/Gradle dependency edge. Dashed branches highlight parts that must be added if you want to **export** signals to an external system.

### 2.1. Why Are Both `actuator` and `spring-boot-starter-actuator` Present?

The two artifacts serve **two different layers**:

- `spring-modulith-actuator` defines the Modulith-specific endpoint: module and dependency data.
- `spring-boot-starter-actuator` provides the foundation to register, configure, expose, and access Spring Boot's operational endpoints.

If you only declare `spring-modulith-actuator`, you must ensure the application already has the corresponding Boot Actuator. Insight starter pulls in both to reduce manual wiring.

### 2.2. Why Separate `observability-api` and `observability-core`?

- **Core** contains the instrumentation implementation needed at runtime.
- **API** contains extension points for developers, such as `ModulithEventMetricsCustomizer` and `ModulithObservationConvention`.

This separation allows an application that only needs default observability to add the starter at runtime. When writing custom code referencing extension APIs, that code must see the API artifact on the **compile classpath**. For instance, in Gradle if the starter is declared via `runtimeOnly`, the starter's POM listing the API as a compile dependency **does not guarantee** the API classes are on the application's own compile classpath. In that case, declare it directly:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'

    // Only needed if application source code uses customization API classes.
    implementation 'org.springframework.modulith:spring-modulith-observability-api'
}
```

The Spring Modulith dependencies in this example should have their versions managed by a BOM or a dependency management mechanism compatible with the project.

### 2.3. Note on Changes Across Version Lines

In Spring Modulith **1.x** lines, documentation may use the `spring-modulith-observability` artifact. In **2.x**, documentation splits it into `spring-modulith-observability-api` and `spring-modulith-observability-core`. Do not mix old coordinates with new source code or starters solely because of similar names. Examples in this lesson follow the naming in the **Spring Modulith 2.2** documentation; on real projects, always cross-check against your chosen Spring Boot/Spring Modulith versions.

## 3. What Observability Capabilities Do These Four Components Provide?

### 3.1. Module Graph via Spring Boot Actuator

With Modulith Actuator support and the endpoint exposed, access:

```http
GET /actuator/modulith
```

The endpoint provides the application module model recognized by Spring Modulith. Abbreviated illustrative JSON example:

```json
{
  "orders": {
    "basePackage": "com.example.shop.orders",
    "displayName": "Orders",
    "dependencies": []
  },
  "inventory": {
    "basePackage": "com.example.shop.inventory",
    "displayName": "Inventory",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

Useful fields:

| Field | Meaning for architecture verification |
| --- | --- |
| `basePackage` | Root package of the application module. |
| `displayName` | Display name of the module. |
| `dependencies[].target` | Target module that the current module depends on. |
| `dependencies[].types` | Dependency type, e.g., `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`. |
| `parent`, `nested` (if present) | Parent/child module relationship in nested module designs. |

**Understand accurately:** this is a **structural model**, not a record of recently executed requests. The endpoint answers "which module depends on which module," not which steps a specific order ran through. To observe execution flow, use spans/traces.

### 3.2. Module Entry Spans: Which Boundaries Are Called?

`spring-modulith-observability-core` supports instrumenting calls to **Spring components belonging to an application module's API**. When observation/tracing is properly configured, crossings into module entry points can generate spans containing:

| Span tag | Content |
| --- | --- |
| `module.identifier` | Module identifier. |
| `module.name` | Module name. |
| `module.invocation-type` | Invocation type, e.g., `bean` or `event listener`. |
| `module.method` | Method at the module entry point. |

Hypothetical trace example once a tracer, exporter, and required segments are instrumented:

```text
HTTP POST /orders
  -> orders: placeOrder(...)
     -> payments: authorize(...)
     -> inventory: reserve(...)
```

Traces help the team know execution duration at each module entry point. However:

- Insight does not automatically create spans for **every method** in every package; instrumentation has a specific scope, such as module API components.
- An internal self-invocation on the same object may bypass the required proxy/advice, depending on how instrumentation works.
- If no tracer and trace collection infrastructure exist yet, do not expect a trace to appear in Zipkin/Tempo merely because the starter is present.
- Listeners running on another thread may cause traces to split if context propagation is missing; check your actual executor configuration.

### 3.3. Metrics for Published Domain Events

Spring Modulith registers two counter styles for observing **domain event publication**:

| Micrometer Metric | What it measures |
| --- | --- |
| `module.events.published` | Aggregate counter of domain event publications. |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for a specific event type belonging to a module. |

The aggregate counter includes low-cardinality keys `module.event.type`, `module.identifier`, and `module.name`; the dedicated counter includes `module.identifier` and `module.name`. In Prometheus, string names may be normalized relative to the original Micrometer meter name; inspect the actual names emitted by your backend.

Example: `orders` publishes `OrderPlaced` 120 times in 10 minutes. The publication metric reveals rises or drops in **event publication rate**. It **does not** prove `inventory` completed 120 reservations, that listeners processed each event exactly once, or that every notification succeeded. To verify processing outcomes, add outcome metrics, listener logs/traces, or publication registry data if your application uses one.

When business tags are needed, the `ModulithEventMetricsCustomizer` extension API allows customizing an event type's meter. Only add tags with **small, stable value sets**, such as `channel=web|mobile`. Do not add `orderId`, `customerId`, or trace IDs as metric labels: each distinct value creates a new time series, causing cardinality explosion. Also avoid putting sensitive data in tags.

### 3.4. Boot Actuator and General Meters

`spring-boot-starter-actuator` provides Spring Boot's operational infrastructure, including support for observing JVM, system, application, and endpoint metrics when auto-configuration conditions are satisfied. Example:

```text
/actuator/health
/actuator/metrics
/actuator/metrics/jvm.memory.used
```

Foundational metrics like `jvm.memory.used` are **not** module-boundary metrics. They remain very useful for distinguishing latency caused by CPU, GC, or thread pools from latency in a business interaction. Spring Modulith adds the "which module" dimension on top of Spring Boot's general observability foundation.

## 4. What Insight Starter Does Not Bring Automatically

Insight is the **starting point for instrumentation and endpoints**, not an entire monitoring system:

| Desired capability | Is Insight starter enough? | What else is needed? |
| --- | --- | --- |
| Module model in Actuator | Supported | Run the app, configure exposure of the `modulith` endpoint, secure access. |
| Domain event publication metrics | Instrumentation/registration supported | Actual events, registry, and appropriate query or export configuration. |
| Spans at module entry points | Instrumentation supported | Suitable tracer/observation handler; appropriate sampling to retain traces. |
| Sending traces to Zipkin, Tempo, or Jaeger | Not yet | Tracer implementation, exporter/transport, and collector address; choose per Spring Boot line. |
| `/actuator/prometheus` endpoint | Not guaranteed | Micrometer Prometheus registry and endpoint exposure. |
| Grafana dashboards, long-term storage, alerts | Not yet | Prometheus/OTLP collector/tracing backend and dashboard/alert configuration. |
| Automatic trace context propagation across all executors or brokers | Not yet | Context propagation for executors, messaging instrumentation, and proper inject/extract. |
| Generating diagram or canvas docs from source code into files | Not part of Insight | `spring-modulith-docs`/`Documenter` tools typically used during test/build. |
| Persistent event publication registry, replaying failed events | Not implied by Insight | Separate event publication dependencies/infrastructure as needed. |

In particular, **logging still exists in a Spring Boot application**, yet Insight does not design your business logs, log format, sensitive-data masking strategy, or log collection system. When Spring Boot's tracer is configured, correlation values such as `traceId`/`spanId` can be populated into MDC and displayed via an appropriate log pattern.

## 5. Purposeful Minimal Configuration Examples

### 5.1. Enabling Insight in a Spring Boot Application

With Gradle Groovy DSL and a Spring Modulith version compatible with Spring Boot, you can declare:

```groovy
dependencies {
    // Illustrative version 2.2.0; choose the BOM matching your project's Spring Boot line.
    implementation platform('org.springframework.modulith:spring-modulith-bom:2.2.0')

    // Pulls in Modulith Actuator, Observability API/Core, and Boot Actuator.
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

If the project already imports the Spring Modulith BOM elsewhere, do not declare it twice. The snippet above assumes the project is already set up with Spring Boot and has its own Spring Boot dependency management; adding Insight alone does not create a complete Spring Boot application.

To see the starter in action while learning, you can configure:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
```

After starting the application, try:

```bash
curl http://localhost:8080/actuator
curl http://localhost:8080/actuator/modulith
curl http://localhost:8080/actuator/metrics
```

If modules are detected, the Modulith endpoint returns module information. If `/actuator/modulith` returns 404, check dependencies/runtime classpath, exposure, base path, security, and Actuator startup initialization; **do not** conclude the project has no modules solely from a 404 response.

> In real deployments, expose the minimum endpoints needed and configure authentication, authorization, or a management network. Never open all Actuator endpoints to the public Internet.

### 5.2. Viewing Metrics on Prometheus

Add the dependency:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Then expose `prometheus` in configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,modulith,prometheus
```

Test in order: start the application, **publish at least one domain event**, open `/actuator/metrics/module.events.published` (once the meter exists), and then check `/actuator/prometheus`. Not seeing the meter name before any event has been published may simply mean **no data yet**; verify both instrumentation conditions and the export path. In Prometheus, query series names following the naming rules of your actual registry.

### 5.3. Viewing Traces on a Tracing Backend

On **Spring Boot 4.x**, one option described in the Spring Boot documentation is the OpenTelemetry starter:

```groovy
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-opentelemetry'
}
```

This is a **specific example for Spring Boot lines supporting this starter**; on Spring Boot 3.x, use the Micrometer Tracing and exporter combination documented for that version. Beyond dependencies, you must configure the OTLP or chosen backend endpoint, sampling policy, and access permissions. Avoid adding multiple tracer implementations at the same time.

In a learning environment, you can temporarily set:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

100% sampling makes traces easy to find during practice, but is not a recommended default for high-traffic systems. Once the system exports traces, locate a request belonging to the `orders` module, inspect spans tagged with `module.identifier`, and compare latency in the `payments` or `inventory` module.

### 5.4. Mind Context Propagation for Asynchronous Listeners

Trace context is tied to the current execution; an `@Async` listener or a custom executor can offload work to another thread. Insight does not by default guarantee every thread and broker will carry the same trace context.

In Spring Boot versions that support it, `spring.task.execution.propagate-context=true` propagates context for the **Boot-auto-configured** `AsyncTaskExecutor`. For custom-configured executors, attach `ContextPropagatingTaskDecorator` or an equivalent context propagation mechanism to the **exact executor** running the listener. On Reactor, separate mechanisms apply, such as `spring.reactor.context-propagation=auto` in supported versions.

Across HTTP or message brokers, you also need libraries/instrumentation to inject/extract trace headers across network boundaries. Do not manually fabricate a `traceId` to "stitch" traces together.

## 6. Reading Combined Signals in a Scenario

Suppose the `orders` module publishes `OrderPlaced`; `inventory` receives the event and reserves items; `notifications` sends an email. One order can produce the following signals:

```mermaid
flowchart LR
  R["POST /orders"] --> O["orders"]
  O --> E["OrderPlaced"]
  E --> I["inventory listener"]
  E --> N["notifications listener"]
  M["/actuator/modulith"] -. "Module structure" .-> O
  M -. "EVENT_LISTENER dependency" .-> I
  P["module.events.published"] -. "Counts published events" .-> E
  T["Module entry spans / trace"] -. "Instrumented interactions" .-> I
  T -. "Instrumented interactions" .-> N
```

| Operational question | Which source helps? | What cannot yet be concluded |
| --- | --- | --- |
| "Which modules does `inventory` depend on?" | `/actuator/modulith` | Does not prove the listener ran for a specific request. |
| "How many `OrderPlaced` events were published?" | `module.events.published` and per-event counters. | Does not confirm reservation/email all succeeded. |
| "Where was this request slow?" | Traces with module entry spans. | A missing span does not prove an operation did not run; it may be unsampled or missing context. |
| "Why did inventory reservation fail?" | Business logs, exceptions, processing-outcome metrics, and traces sharing correlation IDs. | Do not infer root cause solely from the publication counter. |

Combine models and signals properly: the **module graph** checks dependency design; **spans** verify actually observed runtime interactions; **event metrics** show event-publishing activity levels; **logs** explain specific outcomes. This is what "verifying modular architecture in operation" means.

## 7. Checklist to Verify the Starter Is Working

1. **Dependencies:** inspect the Gradle/Maven runtime dependency tree and confirm `spring-modulith-starter-insight` is present along with `spring-modulith-actuator`, `spring-modulith-observability-core`, and `spring-boot-starter-actuator` (artifact names vary by version line). With Gradle, you can run `./gradlew dependencies --configuration runtimeClasspath` in a sample project.
2. **Module model:** request `GET /actuator/modulith` once the endpoint is exposed; verify module names, base packages, and dependencies make sense.
3. **Meters:** publish a domain event, read `/actuator/metrics`, find `module.events.published`; repeat to watch the counter increment. If using Prometheus, check the registry and exported metrics.
4. **Spans:** with a tracer/exporter and backend in place, invoke a module API; inspect `module.identifier`, `module.invocation-type`, and `module.method` on recorded spans.
5. **Async:** test an asynchronous listener; check whether logs share consistent correlation IDs and whether traces connect properly. If not, inspect executors and context propagation.
6. **Security and cost:** restrict Actuator access, choose appropriate sampling, and avoid high-cardinality values as metric tags.

### Common Misconceptions

| Symptom | What to understand/check |
| --- | --- |
| "Insight is installed so there must be a Grafana dashboard" | Dashboards, metrics/trace storage, and exporters live outside the starter. |
| "`/actuator/metrics` works so traces must exist too" | Metrics and tracing use different processing pipelines; a tracer/exporter is needed. |
| "`spring-modulith-observability-api` is present so spans already exist" | API is the extension point; execution lives in core and depends on a tracer/handler. |
| "Insight generates PlantUML/Canvas automatically" | Generating documentation artifacts via `spring-modulith-docs`/`Documenter` is a separate workflow. |
| "Event metric increased so the listener finished" | The counter records publication, not listener completion checks. |
| "Missing trace means the module was not called" | Check sampling, instrumentation, async context, and exporter first. |
| "Seeing the `modulith` endpoint means it can be made public" | The endpoint can reveal internal structure; expose only under controlled access. |

## 8. Key Takeaways

`spring-modulith-starter-insight` is a package enabling **two primary capability groups**: **Actuator for the module structure map** and **observability for module/domain event interactions**. In Spring Modulith 2.2, the four directly pulled-in artifacts are `spring-modulith-actuator`, `spring-modulith-observability-api`, `spring-modulith-observability-core`, and `spring-boot-starter-actuator`. Modulith's runtime model is an important transitive dependency.

You must separately configure and verify the pipeline **collection → export → storage → query**. Insight helps the application emit signals carrying module-boundary semantics; viewing them in Prometheus, Zipkin/Tempo/Jaeger, or dashboards requires the corresponding registry, tracer/exporter, and backend. This forms the technical basis for combining module graphs, Actuator, event metrics, tracing, and context propagation when verifying architecture in operation.

## References

- [Spring Modulith — Appendix C: Spring Modulith modules](https://docs.spring.io/spring-modulith/reference/appendix.html): list of direct artifacts in Insight starter and meaning of API/core.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Modulith Actuator, module-entry spans, domain event counters, extension points.
- [Spring Boot — Actuator Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, low/high cardinality, and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracers, exporters, correlation, and trace propagation.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): foundational meters, registries, and the metrics endpoint.

> **Example scope:** Dependencies and configuration must be cross-checked against the exact Spring Boot/Spring Modulith version pair in use. JSON payloads, traces, and numbers in this lesson are hypothetical examples; they are not output from a specific live project.
