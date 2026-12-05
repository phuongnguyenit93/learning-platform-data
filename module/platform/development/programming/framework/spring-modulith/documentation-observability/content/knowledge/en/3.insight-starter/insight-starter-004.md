# Runtime Scope of Spring Modulith Insight Starter

## 1. What Problem Does Insight Starter Solve?

A **Spring Boot** application designed with **Spring Modulith** can be divided into application modules such as `ordering`, `inventory`, and `payment`. Looking at the source code or module graph tells us which modules exist and which modules depend on which. After deployment, however, the development team must also answer other questions:

- Which application modules does the application recognize?
- At execution time, which calls enter each module's API?
- Which modules did an order flow pass through, and how long did it take?
- At what frequency are domain events published?

**`spring-modulith-starter-insight`** bundles two operational capability groups: the **Application Module Actuator** to publish module structure as data, and **module observability** to observe inter-module interactions and event-related measurements. It also pulls in Spring Boot Actuator to provide foundational management and observability infrastructure.

Here, **"runtime scope"** carries two important meanings:

1. The starter is typically declared with dependency scope `runtime` (Maven) or `runtimeOnly` (Gradle), because its primary features activate when the application starts and runs.
2. The data the starter provides is the **module model loaded at runtime, telemetry of instrumented interactions, and event metrics**. It is neither a tool that automatically generates static architectural reports nor a complete tracing/monitoring system on its own.

> **Lesson goal:** identify precisely what Insight brings into runtime, what can be observed, what is not guaranteed, and how to prove the capabilities actually work in a Spring Boot application.

## 2. What Components Does Insight Bring Into an Application?

According to Spring Modulith's dependency structure, an Insight starter typically includes:

| Component | Role when the application runs |
| --- | --- |
| `spring-modulith-starter-insight` | Umbrella dependency enabling visibility into application module structure and interactions |
| `spring-modulith-actuator` | Registers the `modulith` Actuator endpoint to provide the module model and dependencies |
| `spring-modulith-observability-core` | Provides module instrumentation infrastructure, including intercepting calls at module APIs and integrating observation via Micrometer |
| `spring-modulith-observability-api` | API types for customizing conventions and event metrics; if referenced directly from source code, declare the appropriate API at compile scope |
| `spring-boot-starter-actuator` | Enables Spring Boot's management endpoint and metrics/observability foundation |
| Spring Modulith module model infrastructure (transitive) | Discovers and loads application module information for Actuator and instrumentation to use |

Conceptual deployment diagram:

```mermaid
flowchart TD
    A["Spring Boot application"] --> B["spring-modulith-starter-insight<br/>runtime dependency"]
    B --> C["Application Module Actuator"]
    B --> D["Module Observability"]
    B --> E["Spring Boot Actuator"]
    C --> F["/actuator/modulith<br/>module structure and dependencies"]
    D --> G["Micrometer module spans<br/>interactions across module API"]
    D --> H["Domain event<br/>publish metrics"]
    E --> I["/actuator/metrics"]
    I --> J["Metrics backend (if integrated)"]
    G --> K["Tracer + exporter<br/>(additional configuration)"]
    K --> L["Tracing backend<br/>Zipkin / Jaeger / Tempo"]
```

**Reading the diagram accurately:** The starter provides instrumentation points and Actuator integration, yet seeing traces in a tracing backend still requires adding a bridge, exporter, and corresponding configuration. Similarly, scraping with Prometheus requires a Prometheus registry; Insight itself does not provide a Prometheus server.

### 2.1. Adding the Dependency to a Project

**Gradle Kotlin DSL** example, when the project already manages Spring Modulith versions via a BOM or compatible dependency management:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
```

Equivalent in **Maven**:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-insight</artifactId>
    <scope>runtime</scope>
</dependency>
```

If the project **has not yet** declared a version management mechanism, specify a Spring Modulith version compatible with the Spring Boot version in use. Do not arbitrarily mix versions across different lines. The snippets above intentionally omit pinned versions to match existing dependency management.

Because Gradle `runtimeOnly` does not place the dependency onto the application code's compile classpath, **if you want to define custom beans using `ModulithObservationConvention` or `ModulithEventMetricsCustomizer`**, declare the appropriate API at `implementation`/compile scope for your version. If you only want default instrumentation enabled, the runtime dependency is generally what the documentation recommends.

## 3. First Scope: Seeing the Application Module Model at Runtime

Spring Modulith uses the `ApplicationModules` model to determine modules and their relationships. With Insight, this information can be served through the Actuator endpoint with ID **`modulith`**.

Suppose an application has base package `com.example.shop` and modules `ordering` and `inventory`. After enabling the endpoint and required exposure:

```bash
curl http://localhost:8080/actuator
curl http://localhost:8080/actuator/modulith
```

An **illustrative** JSON snippet from `/actuator/modulith` might look like this:

```json
{
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "ordering": {
    "displayName": "Ordering",
    "basePackage": "com.example.shop.ordering",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  }
}
```

Key fields:

| Field in JSON | Meaning |
| --- | --- |
| Module key, e.g., `ordering` | Technical identifier of the application module |
| `displayName` | Human-readable module name |
| `basePackage` | Root package of the module |
| `dependencies[].target` | Target module of a dependency relationship |
| `dependencies[].types` | Relationship type: `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER` |
| `parent` / `nested` (if present) | Parent-child module relationship when nested modules are used |

**What this endpoint confirms:** at the time the model was loaded, Spring Modulith recognized the structure and dependencies shown. For example, `ordering` has a dependency on `inventory` through a Spring component.

**What this endpoint does not confirm:** whether that call actually ran at 09:00, how many times it ran, how long it took, or whether it failed. The endpoint is a structural representation of the running application; it is **not** a trace of specific requests.

### 3.1. An Endpoint Existing Does Not Mean It Is Accessible Over HTTP

Actuator distinguishes between an endpoint being registered and being **exposed over the web**. For a test application, you can configure:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, info, modulith, metrics
```

`/actuator/modulith` is only accessible over HTTP when the endpoint is enabled, exposed, and permitted by network/security settings. `management.endpoints.web.base-path` or a separate management port can also make the URL differ from the example.

In production, data about modules, packages, and dependencies can reveal internal architecture information. Open this endpoint only to authorized operators or systems; do not expose all of Actuator to the Internet just to check Insight.

One special note: if a project **customizes application module detection rules**, that configuration must exist in production sources (or sources loaded at runtime). Customizations residing only in tests will not automatically be used by Insight when running the real application.

## 4. Second Scope: Instrumenting Interactions Through Module APIs

Insight's other major strength is **module observability**. Spring Modulith can apply an aspect to Spring components belonging to an **application module's API** to intercept calls and create Micrometer spans; from there, the path across modules can be reconstructed in a trace.

Suppose:

- `ordering` receives an order request.
- `ordering` calls a Spring component exposed in `inventory`'s API to reserve stock.
- `inventory` calls an internal repository to update inventory quantities.

When instrumentation, tracing, and context are properly configured, an illustrative trace could be structured as follows:

```mermaid
flowchart TD
    A["HTTP POST /orders<br/>HTTP server span"] --> B["ordering.placeOrder<br/>module entry span (if instrumented)"]
    B --> C["inventory.reserve<br/>module entry span"]
    C --> D["Database UPDATE<br/>DB client span (if instrumented)"]
```

When `inventory.reserve` is a call to an instrumented API component, it can produce a **module entry span**. According to Spring Modulith documentation, typical tags on this span include:

| Tag | Meaning |
| --- | --- |
| `module.identifier` | Application module identifier |
| `module.name` | Module display name |
| `module.invocation-type` | Interaction type, such as `bean` or `event listener` |
| `module.method` | Method executed in the module |

This metadata links **execution work** to **module boundaries**. When `inventory`'s span consumes most of the time, the development team knows to investigate the inventory side first.

### 4.1. Understanding Instrumentation Boundaries Accurately

Do not assume that Insight:

- Creates spans for **every Java method**, every constructor, or every call to an internal module class.
- Automatically traces objects created directly with `new` outside the Spring container.
- Always observes internal calls that do not go through the corresponding proxy/aspect, such as certain self-invocation cases.
- Guarantees every span exists in the tracing backend even if sampling or the exporter is turned off.

The primary instrumentation point described in the documentation is **Spring components belonging to a module API**. Other calls only appear if dedicated instrumentation exists (e.g., HTTP, database, message clients). This differs from tracing all source code by default.

### 4.2. How Observation, Span, and Trace Relate

**Micrometer Observation** is the API layer wrapping an operation and forwarding lifecycle events to handlers. One handler can record metrics, while a tracing handler can create spans. Each **span** describes a specific execution; related spans are grouped into a **trace**. Meanwhile, a **meter** such as a Counter/Timer aggregates many executions to observe trends.

Therefore:

- `/actuator/modulith` shows the module model, not individual traces.
- A module entry span shows an interaction that was instrumented at runtime.
- An external trace viewer helps inspect spans by `traceId`.
- Metrics are great for counting or monitoring trends, not for replacing a single request's span tree.

### 4.3. Async Events and Context Propagation

For example, `ordering` publishes `OrderPlaced`, and `notification` receives the event and sends a notification. The listener may run asynchronously or after the transaction finishes. Without proper context propagation, the listener span may not attach to the original order request's trace.

To continue context across `@Async`, `Executor`, Reactor, or message brokers, you need capture/restore or inject/extract trace context mechanisms compatible with your stack. With brokers, headers like W3C `traceparent` can be used if producer/consumer instrumentation supports them.

**Insight provides instrumentation at module boundaries; it does not guarantee every thread, transaction, and process boundary automatically propagates trace context.** To conclude whether an event flow preserves trace continuity, inspect an actual trace.

## 5. Third Scope: Domain Event Metrics

Spring Modulith documentation describes two counter groups for **published domain events**:

| Meter | Purpose |
| --- | --- |
| `module.events.published` | Aggregate counter of domain event publications |
| `module.events.published.$moduleIdentifier.$simpleEventTypeName` | Dedicated counter for a specific event type belonging to a module, capable of carrying additional business details |

In the aggregate group, documented low-cardinality keys are `module.event.type`, `module.identifier`, and `module.name`. For per-event metrics, the base keys are `module.identifier` and `module.name`.

For instance, when `ordering` publishes `OrderPlaced` repeatedly, operations can measure event traffic from the ordering module. Clearly distinguish the metrics:

- **Number of published events** does not mean the number of events processed successfully by all listeners.
- A publication counter does not replace Spring Modulith's **Event Publication Registry** state when verifying durable processing, completion, or replayability.
- Counters may be named or transformed according to backend conventions, so inspect the actual meter list before building dashboards.

When business tags are needed on per-event counters, Spring Modulith provides the `ModulithEventMetricsCustomizer` API. For example, attach `channel=web/mobile` when the value set is bounded. Do not attach `orderId` or customer IDs as metric tags: the number of time series will bloat due to high cardinality. Custom code like this requires `spring-modulith-observability-api` on the compile classpath.

### 5.1. Reading Event Metrics via Actuator

Once metrics are registered and the `metrics` endpoint is exposed, you can start with:

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/module.events.published
```

Per-event meter names depend on your application's module identifiers and event class names. List existing meters and query the exact name instead of guessing. If no events have been published, the metric you are looking for may not have been created or recorded yet.

## 6. Capabilities **Not** Provided Automatically by Insight

A common design mistake is treating the Insight starter as a complete "monitoring and architecture enforcement" suite. The table below clarifies the boundaries:

| Need | Does Insight provide it? | Additional components/work needed |
| --- | --- | --- |
| Exposing the module graph as JSON at runtime | **Yes**, via `modulith` Actuator | Enable exposure, control access permissions |
| Instrumenting calls at module APIs | **Yes**, when instrumentation conditions are met | Configure appropriate tracing/metrics to observe results |
| Recording counters for domain event publication | **Yes**, via observability support | Metrics registry and backend if dashboards/alerts are desired |
| Viewing traces in Zipkin, Jaeger, Tempo | **Not enough on its own** | Tracing bridge, exporter, backend, sampling, and propagation |
| Viewing Prometheus metrics at `/actuator/prometheus` | **Not enough on its own** | Micrometer Prometheus registry and endpoint exposure |
| Generating module diagram/canvas documentation files | **Not a runtime task of Insight** | `spring-modulith-docs` / `Documenter`, typically run during test/build |
| Checking whether dependencies violate module boundaries | **Does not replace architectural tests** | `ApplicationModules.verify()`, `@ApplicationModuleTest`, or separately configured runtime verification |
| Guaranteeing no lost events, retries, and durable publication logs | **Not Insight's job** | Event Publication Registry and corresponding persistence module such as JDBC/JPA |
| Observing every method and auto-linking every async trace | **No** | Choose instrumentation where needed and configure context propagation |

An application can **simultaneously** use Insight for runtime observation, `Documenter` to generate architectural documentation, module tests, and the event publication registry. These components answer different questions.

## 7. Setting Up a Minimal Observability Environment

Suppose the project already has Spring Boot, application modules, and the Insight dependency. To inspect the module model and metrics:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health, info, modulith, metrics, prometheus
```

`prometheus` in the list only takes effect when the corresponding **Prometheus registry** is added. With Gradle, for example:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

This snippet assumes versions are already managed. To get real traces, add tracing and exporter dependencies compatible with your **Spring Boot version** and chosen backend (for example, Micrometer Tracing connected to OpenTelemetry/OTLP). Exporter configuration cannot be reduced to a single universal YAML key across all versions.

During local testing, you can raise sampling for easier visibility, though property names and integration mechanics depend on the Boot version. On versions using `management.tracing.sampling.probability`, an illustrative config is:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

This configuration is for **testing**, not a recommended default for high-traffic production systems.

### 7.1. Verification Workflow

**Step 1 — Check the module endpoint.** Call `GET /actuator` then `GET /actuator/modulith`. Confirm `ordering`, `inventory`, and dependencies match the design. If the endpoint does not appear, check dependencies, exposure, security, and the module model.

**Step 2 — Trigger an inter-module call.** Call the order API so that `ordering` actually invokes a Spring bean from `inventory`'s API. A request must execute before expecting a span for that interaction.

**Step 3 — Inspect the tracing backend.** Find the request's trace, open spans carrying `module.identifier`/`module.name`, and read `module.invocation-type` and `module.method`. If spans are missing, check instrumentation points, tracer/exporter, sampling, and context.

**Step 4 — Publish a domain event.** Trigger an action that causes the app to publish `OrderPlaced`; inspect `/actuator/metrics` and publication meters. Do not infer listener completion solely from the publication counter.

**Step 5 — Compare with architectural docs.** The module graph reflects detected dependencies; traces reflect recorded execution paths; metrics reflect aggregate counts. Use all three for an evidence-based assessment.

```mermaid
flowchart LR
    A["Module model from Actuator"] --> D["Architecture cross-check"]
    B["Traces from module interactions"] --> D
    C["Event counters / metrics"] --> D
    D --> E["Investigate errors, latency,<br/>runtime paths"]
    D --> F["Verify boundaries via<br/>separate tests/verification"]
```

## 8. Easily Misinterpreted Situations

| Symptom | Possible explanation | How to verify |
| --- | --- | --- |
| Insight added, yet `/actuator/modulith` returns 404 | Endpoint not exposed, disabled, different base path/port, or auto-configuration not activated | Check dependencies and Actuator config first |
| `/actuator/modulith` lists modules, yet traces lack module spans | Missing tracing bridge/exporter, request didn't hit module API, dropped by sampling, or instrumentation/AOP not applied | Send a sample request, inspect module API, check exporter and backend |
| Only HTTP span visible, no internal repository span | Insight is not responsible for instrumenting all internal calls and databases | Check database instrumentation independently |
| Event counter exists, yet unsure if listener succeeded | Counter measures publication attempts, not async work completion | Check publication status, handlers, logs, and traces |
| Trace breaks when crossing into event/async | Context is not propagated across threads or messages | Check capture/restore or inject/extract mechanisms |
| Dependency appears in graph, yet no call appears in trace | Dependency may exist statically without being exercised in the sample request | Inspect code and run a scenario that uses the dependency |
| Instrumentation emits labels with too many values | Dynamic IDs/values added to metric tags | Restrict to low-cardinality tags; review customizers |
| Endpoint works locally, missing modules in production | Custom module detection only configured in tests or packaging differs | Move customizations into production sources and verify build/runtime |

## 9. Conclusion and Remembering the Scope

Insight is a **runtime integration bundle** for asking questions about the structure and behavior of application modules while Spring Boot is running:

1. **Modulith Actuator:** "Which modules and dependency relationships does the application recognize?"
2. **Observability at module APIs:** "Which module boundaries did this instrumented execution cross?"
3. **Domain event metrics:** "With what counts and characteristics are events being published?"

To answer deeper questions about traces, latency, event completion, and architectural validity, connect Insight to the corresponding **tracing backend, metrics registry, context propagation, event publication infrastructure, and architectural tests**. Respecting clear responsibility boundaries avoids two common false conclusions: "Having Insight means every call is visible" and "Seeing the module graph proves every runtime interaction is healthy."

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Modulith Actuator, spans, tags, event publication metrics.
- [Spring Modulith — Appendix, Spring Modulith modules](https://docs.spring.io/spring-modulith/reference/appendix.html): starters and artifacts, dependency scope.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module API concepts and dependencies between application modules.
