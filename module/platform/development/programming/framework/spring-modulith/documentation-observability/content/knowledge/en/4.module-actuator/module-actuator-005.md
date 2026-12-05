# Distinguishing the `health` Endpoint from the `modulith` Endpoint

## 1. Two Actuator Endpoints Answering Different Questions

In a Spring Boot application using **Spring Modulith**, both `GET /actuator/health` and `GET /actuator/modulith` can appear under the Spring Boot Actuator management path. Although both are accessed over HTTP and typically return JSON, the two endpoints serve clearly distinct purposes:

- **`health`:** Is the application in an operational state according to the configured health checks?
- **`modulith`:** Which *application modules* does Spring Modulith recognize in the running build of the application, and what structural dependencies exist between them?

The core distinction is **operational state** versus **architectural model**. An application can return `{"status":"UP"}` at `health` while still having an improper module design. Conversely, `modulith` can still publish the full module graph even when the database loses connection and the system health reports `DOWN`, as long as the process and management endpoint can still serve requests.

Within the scope of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**, distinguishing these two endpoints helps combine application module boundary verification with runtime behavior observation. They complement each other; neither endpoint replaces the other.

### Learning Objectives

After this lesson, you will be able to explain the data semantics, activation requirements, security practices, and use cases of both endpoints; interpret outputs without confusing system health with module boundary correctness; and choose metrics, traces, or architectural tests when questions go beyond Actuator's scope.

## 2. The Big Picture: Health, Structure, and Interactions

Consider an e-commerce application with three application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderService.java
│   └── OrderPlaced.java
├── inventory
│   └── InventoryService.java
└── notification
    └── OrderPlacedListener.java
~~~

`ordering` calls `inventory` to reserve stock, then publishes the `OrderPlaced` event. `notification` handles the event and sends a notification. While the application runs, operators may need to know whether the service is ready to receive traffic, architects need to know which dependency relationships exist, and incident responders need to know which modules an order request traversed.

~~~mermaid
flowchart LR
    A["Spring Boot + Spring Modulith"]
    H["/actuator/health"]
    M["/actuator/modulith"]
    O["Metrics / Traces / Logs"]
    A --> H
    A --> M
    A --> O
    H --> HS["Checked health and readiness"]
    M --> MS["Module structure and dependencies"]
    O --> OS["Observed frequency and execution paths"]
~~~

| Question | Appropriate Information Source |
| --- | --- |
| Is the service currently reporting `UP` or `DOWN`? | `/actuator/health`. |
| Should the pod receive new requests? | The `readiness` health group when enabled and properly configured. |
| Which modules does the application contain? | `/actuator/modulith`. |
| Which modules does `ordering` depend on? | `/actuator/modulith` and module graph documentation. |
| Are there cyclic dependencies or unauthorized access to `internal` packages? | `ApplicationModules.verify()` in tests/CI. |
| Which operation is making a request slow? | Properly instrumented traces and metrics. |

The diagram and table above establish **each source's responsibility** before diving into specific configurations.

## 3. The `health` Endpoint: Checking Operational Status

### 3.1. `health` Belongs to Spring Boot Actuator

`health` is a built-in endpoint of Spring Boot Actuator, not an endpoint defined by Spring Modulith. When a project declares `spring-boot-starter-actuator` and the endpoint is permitted, the default HTTP URL is typically:

~~~http
GET /actuator/health
~~~

By default, Spring Boot only exposes `health` among Actuator endpoints over HTTP. A simple response usually looks like:

~~~json
{
  "status": "UP"
}
~~~

`UP` is the aggregated result from registered *health contributors* in the application according to the status aggregation rules. Common statuses include `UP`, `DOWN`, `OUT_OF_SERVICE`, and `UNKNOWN`. A `HealthIndicator` can check components such as a datasource, disk space, Redis, or an external service if present in the application and enabled.

**Do not interpret `UP` as "all business logic is correct."** For example, a database health indicator may check connectivity successfully yet have no idea whether the order placement method has a logic bug, sends the wrong event, or violates module boundaries. An `UP` result only reflects the scope of existing checks.

### 3.2. Health Details and Access Permissions

The properties `management.endpoint.health.show-details` and `management.endpoint.health.show-components` determine how much health information is returned. Supported levels are `never`, `when-authorized`, and `always`; by default details are hidden.

**Illustrative** example when component display is enabled:

~~~json
{
  "status": "UP",
  "components": {
    "db": { "status": "UP" },
    "diskSpace": { "status": "UP" },
    "ping": { "status": "UP" }
  }
}
~~~

The `components` list and `details` contents vary based on which `HealthIndicator` beans are actually present; Spring Boot does not require every application to have these three components. In production, do not casually set `show-details: always` on a public endpoint because check details can reveal internal configuration or components.

### 3.3. Health Groups: Liveness and Readiness

In container/Kubernetes deployments, Spring Boot supports *health groups* to express two perspectives:

- **Liveness:** whether the process is still in a state where it can continue running; a failing liveness probe can cause the orchestrator to restart the process.
- **Readiness:** whether the application is ready to accept additional requests; failing readiness usually leads to temporarily stopping new traffic from routing to the instance.

When enabled and exposed appropriately, you can query:

~~~http
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

These groups serve operational orchestration only. They **do not return a module list**. In particular, do not mechanically add external dependency checks like the database into liveness; if an external dependency has an outage, mass-restarting instances can make the situation worse. Design readiness around the application's ability to serve traffic.

### 3.4. HTTP Status Codes

With Spring Boot's default mapping, aggregated statuses `DOWN` and `OUT_OF_SERVICE` map to HTTP 503; `UP` is typically HTTP 200. The mapping can be customized. When monitoring, read **both the HTTP status code and the JSON body**; do not assume every 200 response equates to completely healthy status under every configuration.

## 4. The `modulith` Endpoint: Publishing Application Module Structure

### 4.1. `modulith` Is Provided by Spring Modulith

Unlike `health`, the endpoint with ID `modulith` is implemented by **Spring Modulith Actuator**. It requires the `spring-modulith-actuator` dependency alongside Spring Boot Actuator infrastructure, or the all-in-one starter `spring-modulith-starter-insight`.

When the endpoint is allowed and exposed over HTTP, the URL is typically:

~~~http
GET /actuator/modulith
~~~

The output is a JSON document describing the **set of application modules detected at runtime**. Each top-level key is a module's technical identifier; primary fields include `displayName`, `basePackage`, and `dependencies`. If nested modules exist, the structure may also contain `parent` or `nested`.

**Illustrative** response example:

~~~json
{
  "ordering": {
    "displayName": "Ordering",
    "basePackage": "com.example.shop.ordering",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
  },
  "notification": {
    "displayName": "Notification",
    "basePackage": "com.example.shop.notification",
    "dependencies": [
      {
        "target": "ordering",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
~~~

There is no `status: UP` or `status: DOWN` field for modules in this payload type. `modulith` describes **modules and dependencies**, not the health status of individual modules.

### 4.2. Reading Dependency Fields

| Field | Meaning |
| --- | --- |
| `ordering`, `inventory`, `notification` | Module identifier, also the key referenced by `dependencies[].target`. |
| `displayName` | Human-readable display name. |
| `basePackage` | Root package belonging to the module. |
| `dependencies[]` | List of dependencies **outgoing** from the current module. |
| `dependencies[].target` | Target module used/referenced by the current module. |
| `dependencies[].types[]` | Dependency kinds: `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER`. |
| `parent`, `nested` | Information about the parent module and nested modules if they exist. |

Explanation of relationship types in the Spring Modulith model:

- `DEFAULT` represents a standard source-code type dependency relationship.
- `USES_COMPONENT` represents using a Spring component.
- `EVENT_LISTENER` represents a relationship detected through an event listener.

A module can have multiple relationship types with the same target. In that case `dependencies[].types[]` is an array, not necessarily having only a single value.

### 4.3. Dependency Direction Differs from Event Direction

For example, `notification` contains a listener receiving `OrderPlaced` published by `ordering`. The `notification` code references the event type from `ordering`, so the graph can have an edge **`notification → ordering`**, while the actual business message travels from `ordering` to `notification`.

~~~mermaid
flowchart LR
    subgraph Static["Structural dependency (Actuator)"]
        N1["notification"] -->|"EVENT_LISTENER"| O1["ordering"]
    end
    subgraph Runtime["Business event publishing flow"]
        O2["ordering"] -->|"publish OrderPlaced"| N2["notification"]
    end
~~~

The two directions represent two different relationships and do not contradict each other. For the same reason, reading `modulith` cannot prove that the listener ran, sent an email, or processed the event successfully.

### 4.4. Boundaries of Architectural Data

The `modulith` endpoint does not report request counts, error rates, module execution time, or volume of published events. Nor is it an automatic checker for all architectural rules. To detect cyclic dependencies, unauthorized access to `internal` packages, or `allowedDependencies` violations, run `ApplicationModules.verify()` in tests/CI.

An important detail when using Spring Modulith: if custom module detection is placed **only in test sources**, runtime features like Actuator may not recognize the structure expected by tests. To keep them consistent, configure the necessary module detection in production sources.

## 5. Direct Comparison Table

| Criterion | `/actuator/health` | `/actuator/modulith` |
| --- | --- | --- |
| Provider | Spring Boot Actuator. | Spring Modulith Actuator. |
| Purpose | Observe system health and operational readiness via checks. | Publish application module structure and dependency relationships. |
| Core data | `status`, optionally `components` and `details`. | Module names, `basePackage`, `dependencies`, dependency types. |
| Volatility | Can change immediately when system conditions change. | Generally stable per running code/config version; does not count calls. |
| Required dependencies | `spring-boot-starter-actuator`. | `spring-modulith-actuator` and Actuator, or `spring-modulith-starter-insight`. |
| Default HTTP exposure | `health` is exposed by default. | Must include `modulith` in the exposure list to call over HTTP. |
| Used for orchestration/probes | Can serve as health, liveness, readiness probes. | Not used to decide restarts or traffic routing. |
| Sensitivity | `HealthIndicator` details may expose internals. | Exposes package/module structure and internal relationships. |
| Answers "which module called which at 10:30?" | No. | No; use traces/logs to see per-request interactions. |
| Answers "does the module graph follow rules?" | No. | Helps inspect structure, but requires static verification via `ApplicationModules.verify()`. |

## 6. Configuration for the Sample Application

### 6.1. Declaring Dependencies

If the project uses both the module Actuator and observability, you can choose **Insight Starter**:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-starter-insight")
}
~~~

The Gradle Kotlin DSL example above assumes the project already manages a Spring Modulith version compatible with Spring Boot via a BOM/plugin. Insight Starter brings in Spring Modulith's Actuator support, observability, and Spring Boot Actuator infrastructure. Displaying traces in Zipkin/Tempo or exporting metrics via Prometheus requires separate registries, tracers, and exporters as needed.

If you only need the `modulith` endpoint without inter-module interaction observability:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-actuator")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
~~~

In this example, these two dependencies sufficiently illustrate the configuration idea; version management still needs to match your project. Using only `spring-boot-starter-actuator` provides `health` but **does not automatically include `modulith`**.

### 6.2. Exposing Both Endpoints

Example `application.yml` for a learning environment or a protected management network:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
  endpoint:
    health:
      show-details: never
~~~

This clarifies two points:

1. `health` is exposed by default; listing it explicitly makes the configuration transparent.
2. `modulith` must appear in `management.endpoints.web.exposure.include` to be queried over HTTP; exposure **does not automatically bypass security layers**.

In newer Spring Boot versions, endpoints are also subject to access controls such as `management.endpoint.<id>.access`. If an endpoint is disabled at the access level or blocked by Spring Security, adding `exposure.include` alone is not enough to access it.

**Do not casually use `management.endpoints.web.exposure.include: "*"`** in production environments. Opening all endpoints can expose unnecessary management information. Restrict access paths using authentication, authorization, and internal networks; for `modulith`, keep in mind it reveals the application's architecture.

### 6.3. Querying and Comparing Responses

When the application is running at `localhost:8080` and the management port matches the application port:

~~~bash
curl -i http://localhost:8080/actuator/health
curl -i http://localhost:8080/actuator/modulith
~~~

Suppose the database is unreachable while the application is still capable of serving management endpoints; `health` may return HTTP 503 with body:

~~~json
{
  "status": "DOWN"
}
~~~

Meanwhile, `modulith` can continue returning the module structure as in Section 4, because the graph is not computed from a database connection. If the entire process dies or the management server cannot serve HTTP, **both URLs** become unreachable. The `modulith` endpoint is not guaranteed to remain available under every failure mode.

The `/actuator` path and port `8080` are just common defaults. If `management.server.port` or `management.endpoints.web.base-path` is set, use the corresponding address and path.

## 7. Four Scenarios to Avoid Confusion

### Scenario A: `health=UP` but Module Design Is Wrong

The development team accidentally lets `ordering` call directly into `inventory.internal.InventoryJpaAdapter` instead of going through `inventory`'s public API. All `HealthIndicator` checks still pass, so `/actuator/health` returns `UP`.

Here, `UP` only confirms the status of registered checks. To detect and prevent internal access, run the test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The test assumes the project added the corresponding Spring Modulith test dependency and `ShopApplication` is on the classpath. When rules checked by Spring Modulith are violated, verification detects the issue. `modulith` gives you the recognized relationship diagram, whereas `verify()` enforces rule verification.

### Scenario B: `health=DOWN` yet Module Graph Remains Valid

The datasource connection drops. The `db` `HealthIndicator` reports `DOWN`, affecting aggregated health and triggering monitoring alerts. However, the three modules `ordering`, `inventory`, `notification` and their dependency relationships have not changed at all. `modulith` can still serve the same graph.

Correct conclusion: **an operational incident does not automatically imply a module organization error**. The investigation direction is the datasource, network connectivity, configuration, or infrastructure, guided by health details and appropriate logs.

### Scenario C: `health=UP` but `/actuator/modulith` Returns 404

Only `spring-boot-starter-actuator` is on the classpath or the `modulith` endpoint has not been exposed. `health` appears normally, yet there is no `modulith` resource over HTTP.

Do not conclude the application doesn't use modules or that all modules were deleted. Check the Spring Modulith Actuator artifact, HTTP exposure, endpoint access, base path, management port, and security configuration. HTTP 401/403 usually relates to access permissions; 404 has many causes, including the endpoint not being registered or not exposed.

### Scenario D: `modulith` Has an Edge but Trace Has No Call

The JSON shows `ordering` depends on `inventory`, yet a single request's trace has no `inventory` span. This **does not prove** the graph is wrong. The request may have taken a different execution branch, instrumentation may not have observed the API entry point, sampling may have dropped the trace, or async thread context may not have been propagated.

To investigate a specific transaction, combine **traces**, **metrics**, and **logs**, rather than reading `modulith` as a call log.

## 8. Is `health` the "Health of Each Application Module"?

Not by default. Spring Boot `health` collects status from registered `HealthIndicator` / **`HealthContributor`** beans, whereas application modules are a way of organizing source code along functional boundaries. Spring Modulith does not automatically turn each module into a `HealthIndicator` simply because `spring-modulith-starter-insight` is used.

For example, if you want to check an external integration that `payment` depends on, you can write a `HealthIndicator` for that integration and place it in an appropriate health group. The result is still **the health of a specific operational condition**, not an "architectural cleanliness" score for the `payment` module.

Do not assign `UP/DOWN` statuses to individual modules solely based on their appearance in `/actuator/modulith`. Conversely, if there is a custom `HealthIndicator` named `paymentGateway`, that is an intentionally programmed connectivity or business indicator, **not a standard field in `modulith` JSON**.

## 9. Cross-Checking with Metrics, Traces, and Architecture Docs

Spring Modulith supports observing module interactions via Micrometer. When observability is configured appropriately, calls crossing module APIs can produce observations/spans; published domain events can be recorded by metrics such as `module.events.published`. These signals add perspectives that `health` and `modulith` do not provide.

A practical investigation workflow:

1. **Check `health`:** is the service reporting an operational failure or unready to accept traffic?
2. **Read `modulith`:** which modules and dependency relationships does the runtime build recognize?
3. **Read metrics:** are event rates or latencies abnormal within the scope of instrumented meters?
4. **Read traces/logs:** which steps did a specific request pass through, where was it slow, and was trace context lost across an async boundary?
5. **Run architecture tests:** do dependencies comply with module rules?

These sources answer different parts of the same story. **Health does not check module boundaries; the module graph does not measure uptime; metrics/traces do not automatically replace static architectural checks.**

## 10. Short Practice Exercise

**Context:** the Shop application has `ordering`, `inventory`, `notification`; the operations team needs to distinguish a database connection error signal from a module structure signal.

**Step 1.** Add `spring-modulith-starter-insight` or the pair `spring-modulith-actuator` and `spring-boot-starter-actuator` per Section 6. Verify compatible Spring Boot/Spring Modulith versions.

**Step 2.** Enable `management.endpoints.web.exposure.include: "health,modulith"` in a test environment with appropriate access permissions.

**Step 3.** Call both endpoints with `curl -i`. Record the HTTP status codes, JSON fields, and differences in content.

**Step 4.** If a safe test environment is available, break the datasource connection to observe changes in `health`. Compare whether the `modulith` JSON structure changes while the process is still running.

**Step 5.** Introduce an unintended source dependency *in a test branch*, and run `ApplicationModules.verify()` to see what boundary verification detects. Revert the test change after learning.

**Step 6.** Summarize the findings in a table:

| Observation | Accurate Interpretation |
| --- | --- |
| `health` reports `UP` | Registered health checks aggregate to healthy status; does not prove logic/architecture is correct. |
| `health` reports `DOWN` | A health contributor reports failure per aggregation rules; inspect details/logs further. |
| `modulith` returns module list | Can verify the detected runtime structure; cannot conclude operational health. |
| `modulith` has an unexpected edge | Signal to inspect design and architecture tests; JSON itself does not tell impact or execution time. |

## 11. Self-Check Questions

**Question 1.** Why is `/actuator/health` returning `UP` insufficient to confirm the application obeys Spring Modulith rules?

**Answer:** Because health only aggregates configured operational checks; detecting improper dependencies in source code requires architectural verification, such as via `ApplicationModules.verify()`.

**Question 2.** Can `/actuator/modulith` be used as a Kubernetes liveness probe?

**Answer:** No, it shouldn't be. This endpoint describes module structure and is not designed to decide whether a process needs restarting. Use liveness/readiness health groups according to operational configuration.

**Question 3.** Why might `/actuator/health` exist while `/actuator/modulith` does not?

**Answer:** `health` belongs to Spring Boot Actuator; `modulith` requires Spring Modulith Actuator or Insight Starter support, and must also be exposed and granted access permission.

**Question 4.** The module graph shows `notification → ordering` with type `EVENT_LISTENER`. Does this contradict `ordering` publishing `OrderPlaced` for `notification`?

**Answer:** No. The graph arrow represents source-code reference/dependency direction; the business event flow can run in the opposite direction.

**Question 5.** To find out whether `inventory` was called and slow in a specific request, which endpoint should you use?

**Answer:** Use traces/logs and appropriate instrumentation; `health` does not describe request paths, and `modulith` only describes dependencies present in the architecture.

## 12. References

- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): HTTP exposure, security, `health` data, `HealthIndicator`, and health groups.
- [Spring Boot – Actuator Health API](https://docs.spring.io/spring-boot/api/rest/actuator/health.html): health response structure.
- [Spring Modulith – Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): `spring-modulith-actuator`, `spring-modulith-starter-insight`, and `modulith` endpoint JSON.
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): verifying module boundaries and dependencies.
- [Spring Boot – Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): roles of observations, metrics, and traces.

**Takeaway:** `/actuator/health` checks **operational status** according to declared indicators; `/actuator/modulith` publishes the **detected application module structure**. When evaluating behavior across boundaries, combine metrics, traces, and architectural tests; do not infer one data source's results from another.
