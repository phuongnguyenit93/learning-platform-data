# Integrating with Spring Boot Actuator

## 1. Why Does Insight Starter Need Spring Boot Actuator?

In a Spring Boot application divided into **application modules** with Spring Modulith, developers need to observe both the **intended structure** and **runtime behavior**. For instance, a team may design three modules: `orders`, `inventory`, and `payments`. The architectural diagram says `orders` uses `inventory`'s API and publishes an event for `payments` to handle. Once deployed, however, operations also wants to know:

- Which modules does the running application version actually recognize?
- Are there any unexpected dependency relationships between modules?
- Has the publication rate of domain events changed abnormally?
- Which module entry points did a single order flow pass through, and which step was slow?

**Spring Modulith Insight starter** connects two capability groups: exposing **metadata about application modules** via Spring Boot Actuator, and generating **observability data** about module interactions via Micrometer. Actuator serves as the inspection/operations interface; Modulith metadata and observations supply data to that interface or to connected monitoring systems.

This lesson belongs to the **Insight starter** chapter in the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module: using Spring Modulith to generate application module boundary documentation and observe interactions across parts of Spring Boot. The focus of this lesson is **integrating with Spring Boot Actuator**, covering activation, endpoint configuration, reading data, securing the management surface, and verifying results.

After this lesson, learners should be able to explain why `/actuator/modulith` differs from `/actuator/metrics`, how to expose endpoints under control, how to confirm event metrics are actually recorded, and how to trace root causes when metrics or traces are missing.

## 2. Integration Model: What Is Each Component Responsible For?

| Component | Role in this lesson | What can it produce? |
| --- | --- | --- |
| **Spring Modulith Core** | Detects modules and analyzes relationships in source code | Module model, public APIs, module dependencies |
| **Spring Modulith Actuator** | Exposes the module model as an Actuator endpoint | Module structure via `/actuator/modulith` |
| **Spring Modulith Observability** | Instruments selected module interaction points and events | Module-entry spans, event-publication metrics |
| **Spring Boot Actuator** | Provides management endpoint infrastructure | `/actuator/health`, `/actuator/metrics`, registered endpoints |
| **Micrometer** | Defines and collects meters/observations/traces | Counters, timers, tags, traces/spans |
| **Prometheus, Grafana, Tempo, Zipkin...** | Collects, stores, or visualizes signals | Time-series charts, metric queries, trace analysis |

```mermaid
flowchart TB
    CODE["Application packages and Spring beans"] --> MODEL["Spring Modulith: application-module model"]
    MODEL --> MOD["Modulith Actuator endpoint"]
    MOD --> ACT["Spring Boot Actuator HTTP/JMX"]
    CODE --> INS["Spring Modulith observability instrumentation"]
    INS --> MIC["Micrometer metrics / observations"]
    MIC --> MET["Actuator metrics / Prometheus registry"]
    MIC --> TRA["Tracing bridge + exporter"]
    MET --> MON["Monitoring backend"]
    TRA --> MON
```

There are two information streams to keep distinct:

1. **Structural stream:** The application module model is built from source code and exposed via the `modulith` endpoint. It answers *how the system is partitioned*.
2. **Execution stream:** Instrumentation records events/calls that actually happen. Micrometer pushes measurements to registries and ships traces through configured infrastructure. It answers *how the system behaves*.

Therefore, **seeing `orders → inventory` in JSON does not mean a runtime call occurred**, just as **seeing no trace** is not enough proof that no interaction happened.

## 3. Setting Up Dependencies Properly

### 3.1. Concise option: using Insight starter

For a Spring Boot project already managing compatible dependency versions, add the Spring Modulith Insight starter. Gradle Groovy example:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

This starter bundles the pieces needed for insight:

- `spring-modulith-actuator` to provide the module-describing endpoint.
- `spring-modulith-observability-core` and related APIs to observe interactions.
- `spring-boot-starter-actuator` to provide Spring Boot's Actuator infrastructure.

Artifacts and module splits can differ across Spring Modulith release lines. Use your **project's BOM/dependency management** matching the chosen Spring Boot version rather than guessing individual JAR versions.

**Note:** Insight starter brings these capabilities into runtime; it **does not automatically configure every external monitoring system**. If you need to export metrics to Prometheus or traces to Tempo/Zipkin, you still must add the corresponding registry, tracing bridge, and exporter.

### 3.2. Separate option when only Actuator is needed

If you only want to inspect application module metadata without enabling full insight features, you can use:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
}
```

This is an **alternative approach** to Insight starter at setup time. Do not declare both Insight starter and all its sub-dependencies simultaneously when the starter already pulls them in.

If you need Prometheus-formatted measurements, add the optional dependency:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

In practice, the project must have a Spring Boot application, business modules, and appropriate dependency version management. Simply pasting those Gradle lines into an empty project does not make a complete Spring Modulith application.

## 4. Configuring Actuator to Access Modulith Information

### 4.1. An endpoint existing and an endpoint being exposed are two separate things

Spring Boot Actuator supports management endpoints. For web applications, the URL typically has the form:

```text
http://localhost:8080/actuator/{endpoint-id}
```

You can view external endpoint accessibility as three layers of conditions:

1. **The endpoint-producing component is present:** for instance, having `modulith` requires the corresponding Modulith Actuator support.
2. **The endpoint is permitted and exposed:** access/enablement settings and `management.endpoints.web.exposure` determine whether the endpoint is available over HTTP.
3. **The request passes security layers:** Spring Security, proxies, firewalls, or system policies must allow the caller.

By Spring Boot defaults, HTTP exposure primarily exposes `health`. Thus, adding Insight starter **does not mean** an external client can immediately call `/actuator/modulith`.

### 4.2. Example configuration for a local environment

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics"
```

The configuration above selects the endpoints observed in this lesson. When the application provides and permits those endpoints, URLs are typically:

| URL | Primary information |
| --- | --- |
| `GET /actuator` | Discovery links for currently exposed endpoints; may include the `modulith` key |
| `GET /actuator/health` | Application health status |
| `GET /actuator/info` | General information supplied by `InfoContributor` beans |
| `GET /actuator/modulith` | Modules, base packages, and dependency relationships |
| `GET /actuator/metrics` | List of currently registered meter names |
| `GET /actuator/metrics/{name}` | Current values of a meter, filterable by tag |

To expose `prometheus`, you need **both the Prometheus registry and the endpoint name in the exposure list**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics,prometheus"
```

Adding only the string `prometheus` to configuration without the registry dependency will not generate measurements at that endpoint.

### 4.3. When changing the port or base path

Spring Boot allows configuring a dedicated management port and changing the base path:

```yaml
management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: "/manage"
      exposure:
        include: "health,modulith,metrics"
```

When configured as above, inspect `http://localhost:9090/manage/modulith`, **no longer** `http://localhost:8080/actuator/modulith`. This is only a routing illustration: real deployments must protect the management port at the network, proxy, and application levels.

When an endpoint cannot be found, verify the **exact host, port, and base path** first before investigating dependencies.

## 5. Discovering Endpoints and Reading the Module Graph

### 5.1. Calling sequence via Actuator

After starting the application, call the discovery endpoint:

```bash
curl -i http://localhost:8080/actuator
```

If exposed and discovery is configured properly, the `_links` response contains entries similar to:

```json
{
  "_links": {
    "health": {
      "href": "http://localhost:8080/actuator/health",
      "templated": false
    },
    "modulith": {
      "href": "http://localhost:8080/actuator/modulith",
      "templated": false
    }
  }
}
```

The JSON snippet is an **abbreviated example**; a real application may display more links. The link list depends on endpoint exposure, access permissions, and whether discovery is enabled.

Next:

```bash
curl -i http://localhost:8080/actuator/modulith
```

An illustrative response for the retail system:

```json
{
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payments": {
    "displayName": "Payments",
    "basePackage": "com.example.shop.payments",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

This is **simulated data for practicing JSON reading**, not measurements from a live application. Module names, dependencies, and fields may vary by project structure or Spring Modulith version.

### 5.2. Key Fields

| JSON path | How to interpret |
| --- | --- |
| `$.orders` | Module with technical identifier `orders` |
| `$.orders.displayName` | Module display name |
| `$.orders.basePackage` | Root package determined for the module |
| `$.orders.dependencies[]` | Dependency relationships pointing **from orders to other modules** |
| `$.orders.dependencies[].target` | Target module name |
| `$.orders.dependencies[].types[]` | Dependency classification, which may include `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` |
| `$.orders.parent` / `$.orders.nested` | Nested module information, if any |

Common dependency types:

- **`DEFAULT`:** Standard Java type dependency.
- **`USES_COMPONENT`:** Uses a Spring component/bean from another module.
- **`EVENT_LISTENER`:** Relationship involving a listener for a published event.

A relationship may carry **multiple types**. For example, `orders` might both use a bean from `inventory` and depend on a data type published by that module.

### 5.3. From JSON Data to Architectural Questions

From the example above:

```mermaid
flowchart LR
  O["orders"] -->|"USES_COMPONENT"| I["inventory"]
  P["payments"] -->|"EVENT_LISTENER"| O
```

This data shows **which relationships Spring Modulith recognizes** in the running code version. It helps:

- Cross-check the deployed build's dependencies against architectural documentation.
- Confirm whether a newly added module was detected properly.
- Check dependency directions before deciding to split or refactor a module.
- Spot unexpected connections for deeper inspection in source code.

The `modulith` endpoint **does not count call frequency**, **does not summarize latency**, and **does not automatically block an invalid dependency**. To enforce module rules, write architectural tests with `ApplicationModules.verify()`; to inspect runtime behavior, use metrics and tracing.

### 5.4. Verifying Structure with Tests

Example test class in a project with `spring-modulith-test` or a dependency providing `ApplicationModules`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches module boundary violations such as cyclic dependencies or access to unexposed internal components. It complements Actuator: tests verify **pass/fail against rules**, whereas Actuator lets you **observe the structure** of the application in a runtime environment.

## 6. Integrating with Actuator Metrics

### 6.1. Why Is the `metrics` Endpoint Important?

Insight starter includes observability support to record **domain event publication metrics**. Spring Modulith provides the counters:

- `module.events.published`: aggregate count of domain event publications.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`: dedicated counter for an event type belonging to a module.

The aggregate counter can attach low-cardinality keys such as `module.identifier`, `module.name`, and `module.event.type`. Per-event counters can track a specific business event type.

Example: The `orders` module publishes `OrderPlaced` when an order is accepted. When the event is actually published and observability is active, the system can record the publication.

**Distinction:** A counter recording **publication** does not prove listeners finished handling the event. Listeners may execute asynchronously, fail, retry, or wait for transaction conditions.

### 6.2. How to Check Metrics over HTTP

First list the meters:

```bash
curl http://localhost:8080/actuator/metrics
```

Look for `module.events.published`. If the meter exists:

```bash
curl http://localhost:8080/actuator/metrics/module.events.published
```

When filtering by module:

```bash
curl "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
```

In a test application, execute a business action that creates an event before querying. Some meters are created only upon actual activity; `/actuator/metrics` may not list the metric while zero events have occurred.

The Actuator Metrics endpoint is well-suited for **inspecting a live meter snapshot directly**. It does not replace a time-series store. To view trends over hours/days or create alerts, you need a backend like Prometheus and an associated visualization system.

### 6.3. Illustrating Event Publication

Example business code placed in the `orders` module:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
```

```java
package com.example.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void place(UUID orderId) {
        // Persist the order according to the application's business logic.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

This is a minimal example illustrating the **source of a domain event**, not a complete order-placement workflow. Event measurements also depend on how instrumentation operates and application/module runtime configuration. When checking production, also inspect transactions, listeners, error handling, and event publication logs if enabled.

### 6.4. Prometheus Needs the Right Registry and Naming Convention

After adding `micrometer-registry-prometheus` and exposing the endpoint:

```bash
curl http://localhost:8080/actuator/prometheus
```

Do not confuse logical meter names in Micrometer with exported names in Prometheus. Backends may convert dots to underscores and append suffixes like `_total` for counters per registry naming conventions. When querying `/actuator/metrics/{name}`, use the **Micrometer meter name**; when writing PromQL queries, use the **actual exported metric name** observed from `/actuator/prometheus`.

**Avoid high-cardinality tags:** `module.identifier=orders` is a small value set; `orderId=<per-order UUID>` is an unbounded value set. Never use individual order IDs or customer emails as metric tags.

## 7. Combining Actuator with Tracing and Context Propagation

### 7.1. Which Spans Does Spring Modulith Create?

Spring Modulith Observability can attach aspects to Spring components in an **application module's API**, recording module entries through supported points. Typical attributes on a module-entry span include:

| Attribute | Meaning |
| --- | --- |
| `module.identifier` | Technical module identifier |
| `module.name` | Module display name |
| `module.invocation-type` | Access type, e.g., bean invocation or event listener |
| `module.method` | Executed method |

Example of a logical trace a request might generate:

```text
HTTP POST /orders
└── orders.OrderManagement.place
    ├── inventory.InventoryManagement.reserve
    └── event OrderPlaced
        └── payments.PaymentListener.on
```

This diagram illustrates workflow observability potential. Which spans actually appear depends on how components are Spring-managed, API boundaries, instrumentation setup, and event listener execution mechanics. An internal Java call, self-invocation on the same object, or code not passing through an instrumented point is **not guaranteed** to create a span.

### 7.2. Actuator Is Not a Trace Backend Itself

Spring Boot Actuator integrates with Micrometer and provides management/inspection features. However, seeing traces in Zipkin, Tempo, or an OpenTelemetry platform requires all pieces in place:

1. A tracing bridge matching the chosen stack (e.g., Micrometer Tracing via OpenTelemetry).
2. An exporter and reachable collector/backend address.
3. Appropriate sampling, resource/service name, and propagation configuration.
4. Actual work being instrumented and creating spans.

Being able to call `/actuator/modulith` **does not mean** Zipkin/Tempo is already receiving traces. Nor should you assume a `/actuator/traces` endpoint exists in every modern Spring Boot version; distributed tracing data is typically exported to a dedicated backend.

### 7.3. Context Propagation with Asynchronous Listeners

In a modular monolith application, events can be handled by listeners on another thread. A parent trace starting from an HTTP request can lose connection to subsequent work if **trace context** is not passed to the executor or asynchronous pipeline.

Things to check when seeing an "orphaned" span:

- Does the listener run synchronously, via `@Async`, via `@ApplicationModuleListener`, or on a custom executor?
- Does the executor support `ContextPropagatingTaskDecorator` or the corresponding propagation mechanism for your Spring Framework/Spring Boot version?
- Are the tracing bridge and exporter working?
- Did sampling prevent part of the trace from being recorded/exported?
- Is instrumentation applied to the right Spring bean/module API?

A propagation issue is a problem of **preserving links between observation steps**. It does not prove an event was lost or a listener failed to run. To determine whether processing succeeded or failed, compare business state, logs, and the system's event publication tracking mechanism.

## 8. Securing Management Endpoints

Actuator can reveal information about environment, configuration, and internal structure. `/actuator/modulith` contains module names, base packages, and dependency relationships; although mainly metadata, this is still architectural information that needs access control.

Principles when deploying to real environments:

- **Expose only needed endpoints.** Never set `include: "*"` on a public Internet-facing port just for convenience.
- **Enforce access control.** Operators may need `modulith` and `metrics`; callers from the Internet usually only need a limited health check.
- **Restrict network exposure.** Use internal management networks, proxies, or network policies; even with a separate management port, still secure that port.
- **Check Spring Security.** When an application defines its own `SecurityFilterChain`, Actuator's default security auto-configuration may no longer apply; developers must protect endpoint request matchers explicitly.
- **Limit exposed data.** Do not add secrets, tokens, PII, or unbounded identifiers into metric tags/trace attributes.
- **Track application version.** Runtime metadata should be matched to the exact commit/build used to generate docs in CI.

Setting `management.endpoints.web.exposure.include` alone is not equivalent to configuring authentication. **Exposure** decides whether an endpoint is published; **authentication/authorization** decides who is allowed to call it.

## 9. Hands-On Exercise: Verifying Insight + Actuator Layer by Layer

Suppose an application has root package `com.example.shop`:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── OrderPlaced.java
├── inventory
│   └── InventoryManagement.java
└── payments
    └── PaymentListener.java
```

The goal is to confirm: has the running build detected the modules correctly, are management endpoints exposed properly, do event metrics increment after business actions, and do traces reflect inter-module interactions?

### Step 1 — Add Insight starter to the build

Add `spring-modulith-starter-insight` to runtime dependencies using the matching Spring Modulith BOM. If exporting to Prometheus, add `micrometer-registry-prometheus`. If viewing traces in a backend, configure a tracing bridge/exporter compatible with your Spring Boot version.

**Expected sign:** The application starts cleanly without dependency resolution or bean configuration errors.

### Step 2 — Expose only the needed endpoints

Use local configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith,metrics,prometheus"
```

If no Prometheus registry is installed yet, remove `prometheus` from the list. If authentication is required, prepare valid credentials when calling Actuator.

### Step 3 — Check health and discovery

```bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator
```

**Expected sign:** The health endpoint is reachable per configured policy; discovery (if enabled) shows the `modulith` link. If the link is absent, re-check exposure, access, path, and dependencies.

### Step 4 — Cross-check module metadata

```bash
curl http://localhost:8080/actuator/modulith
```

Read each module's technical identifier, `basePackage`, `dependencies[].target`, and `dependencies[].types`. Sketch the edges and compare against documentation diagrams or `ApplicationModules.verify()` test results from the **same build version**.

**Expected sign:** Modules and dependency directions reflect the deployed code structure.

### Step 5 — Trigger an event and check metrics

Execute a test flow that calls `ApplicationEventPublisher.publishEvent(new OrderPlaced(...))`, then run:

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/module.events.published
```

If filtering by the `orders` module tag:

```bash
curl "http://localhost:8080/actuator/metrics/module.events.published?tag=module.identifier:orders"
```

**Expected sign:** The meter appears after the event and the count increments with instrumented publications. The counter is not used as sole proof that listeners completed.

### Step 6 — Check tracing on a single execution

If the project configures a tracing backend, run the same business flow and locate the trace by service name/timestamp/trace ID. In the trace, identify module-entry spans and attributes `module.identifier`, `module.invocation-type`, `module.method`.

**Expected sign:** Instrumented module entry points and links between processing segments are visible. For async events, check propagation if parent–child relationships break.

### Step 7 — Conclude from multiple sources

| Question | Appropriate evidence | Insufficient on its own |
| --- | --- | --- |
| Which modules exist in the running build? | `/actuator/modulith` | Ordinary startup logs |
| Do module dependencies violate rules? | `ApplicationModules.verify()` + source code | HTTP 200 from `/actuator/modulith` |
| How many times was a domain event published? | `module.events.published` counter | Looking only at the module graph |
| Did the listener succeed? | Business outcome, logs, state/event publication tracking | Publication counter alone |
| Which step was slow in a single execution? | Trace spans/timings and correlated logs | Module names in Actuator alone |
| Are errors trending up over time? | Metrics backend with time-series data | Snapshot of `/actuator/metrics` alone |

## 10. Troubleshooting Common Issues

| Symptom | Possible cause | Check order |
| --- | --- | --- |
| `/actuator/modulith` returns `404` | Missing dependency, endpoint not exposed/no access, wrong port or base path | Dependencies → management config → actual address → startup logs |
| `/actuator/modulith` returns `401` | Unauthenticated | Login mechanism, headers/tokens, security config |
| `/actuator/modulith` returns `403` | Caller identified but lacks permission or rejected by security policy | Authorization rules, roles, proxy |
| `/actuator` lacks `modulith` link | Endpoint not exposed, discovery restricted, or endpoint missing | Exposure/access/discovery and dependencies |
| Module graph missing expected module | Application module detection does not match packages/metadata | Root package, module detection customization, build version |
| `/actuator/metrics` lacks `module.events.published` | No event published yet, instrumentation inactive, meter not created yet | Run test action, check starter/config and event publisher |
| `/actuator/prometheus` returns `404` | Missing Prometheus registry or not exposed | Registry dependency, `prometheus` endpoint, and security |
| Actuator shows metric, Prometheus does not | Wrong scrape target, port/base path, auth, or transformed metric name | Inspect `/actuator/prometheus` output then check scrape target |
| No traces in backend | Missing tracing bridge/exporter, wrong collector endpoint, sampling, or no matching spans | Trace config → collector → sampling → instrumentation |
| Async listener split into a separate trace | Missing context propagation or listener starts a new context | Executor/pipeline, tracing context, and async boundaries |

Diagnosing layer by layer is faster than guessing from a single symptom. For example, `404` is an **endpoint access** error, not proof that Spring Modulith found no modules. And failing to find a trace in the backend is not proof the business operation did not run.

## 11. Misconceptions to Avoid

1. **Insight starter = all dashboards are ready.** The starter provides instrumentation and integration capabilities; monitoring backends usually require extra dependencies, endpoints, and configuration.
2. **Actuator returning metadata means architecture is valid.** `/actuator/modulith` presents the detected model. To enforce constraints, use `ApplicationModules.verify()` and explicit module policies.
3. **Exposing metrics automatically stores metric history.** Actuator primarily serves current snapshots; multi-day retention, aggregation, and alerting require a monitoring backend.
4. **Event counters determine listener latency.** Publication counters count published events, not listener duration or execution results.
5. **No span = no module call.** Instrumentation applies only to supported points; sampling and exporters also affect visible traces.
6. **Opening all endpoints is the fastest way to debug.** Too many endpoints can leak internal details. Require authentication and network controls even for ops-only systems.
7. **Sample configs apply unchanged across all versions.** Artifact names, dependency management, and access properties vary across Spring Boot/Spring Modulith releases; check docs for your exact version.

## 12. Self-Assessment

Explain the following scenarios using verifiable evidence:

1. Why can `GET /actuator/modulith` still return `404` even after adding `spring-modulith-starter-insight`?
2. What does `USES_COMPONENT` in `$.orders.dependencies[].types` tell you? Does it measure actual call counts?
3. Should you use `ApplicationModules.verify()` or `/actuator/modulith` when you want to detect boundary violations?
4. Why might `/actuator/metrics/module.events.published` be absent right after startup?
5. What additions are needed for metrics to show in Prometheus and traces to show in Tempo/Zipkin?
6. When an async listener runs but its span is not in the same trace as the HTTP request, which settings are worth checking?
7. Why should `orderId` or customer email not be attached as metric tags?
8. When deploying a separate management port, how must endpoint URLs and security configuration change?

If you can answer these, you can execute a minimal observability cycle: **identify module structure with Actuator → verify with architectural tests → trigger business actions → read event metrics/traces → cross-check runtime behavior against the module graph**.

## 13. Official References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, `modulith` endpoint, module spans, and event metrics.
- [Spring Modulith — Appendix / module dependencies](https://docs.spring.io/spring-modulith/reference/appendix.html): components included with starters.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying dependencies and module APIs.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, access, discovery, security.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `MeterRegistry`, `/actuator/metrics`, Prometheus.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): observation and context propagation.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, bridges, exporters, sampling.

> **Takeaway:** Insight starter connects Spring Modulith to Spring Boot Actuator and Micrometer, creating a clear path from the **module structural model** to **runtime behavioral measurement**. `/actuator/modulith` is for viewing the module graph; `/actuator/metrics` and observability backends are for tracking activity. Data from these sources is only meaningful when dependencies, exposure, security, and instrumentation scope are clearly understood.
