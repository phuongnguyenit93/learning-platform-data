# Exposing Module Information in Operational Endpoints

> **Chapter:** Actuator and Operations  
> **Context:** Spring Modulith helps model application module boundaries and observe how modules interact in a Spring Boot application. This lesson guides you through exposing the module model via Spring Boot Actuator, reading the JSON structure of the `modulith` endpoint, inspecting dependencies, and deploying the endpoint safely in operational environments.

## Learning Objectives

After this lesson, you can:

1. Explain the role of Spring Modulith Actuator and distinguish it from health, metrics, and tracing endpoints.
2. Choose the appropriate dependencies: `spring-modulith-starter-insight` or `spring-modulith-actuator` combined with Spring Boot Actuator.
3. Expose the `modulith` endpoint over HTTP/JMX and determine the actual URL when the application uses a separate management port or base path.
4. Read the `displayName`, `basePackage`, `parent`, `nested`, and `dependencies` fields.
5. Interpret the `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` dependency types to understand relationships between application modules.
6. Secure the endpoint, troubleshoot 404/401/403 errors, and compare the module model across deployments.

## 1. Why Expose Module Information in Actuator?

In a modular monolith, a Spring Boot application can consist of multiple application modules such as `orders`, `payments`, `inventory`, and `catalog`. Modules have their own APIs, internal implementations, and dependency relationships with other modules.

When the system runs in staging or production, the operations team needs to answer questions such as:

- Which modules does the running build recognize?
- What are the base package and display name of each module?
- How does the `orders` module depend on `payments`?
- Which modules is `inventory` listening to events from?
- Did the module model change after a release compared to the previous deployment?

Spring Modulith provides the **Application Module Actuator endpoint** to publish the structural module model in JSON format. This endpoint lets operational tools read architectural metadata directly from the running application.

This is architectural model data detected by Spring Modulith from the application and module configuration. The endpoint is not a tracing system, not a list of all Spring beans, and not a per-module health check.

## 2. What Does the `modulith` Endpoint Provide?

The endpoint has the ID:

```text
modulith
```

With Actuator's default web exposure, the URL is typically:

```http
GET http://localhost:8080/actuator/modulith
```

The endpoint is implemented by `ApplicationModulesEndpoint` in the `org.springframework.modulith.actuator` package. It returns `ApplicationModules` metadata as a map for Spring Boot to render as JSON.

Key fields include:

| Field | Meaning |
| --- | --- |
| `{moduleName}` | Technical name/identifier of the application module; serves as the top-level JSON key |
| `displayName` | Human-friendly display name |
| `basePackage` | Base package of the module |
| `parent` | Name of the parent module if this is a nested module |
| `nested` | List of child modules if any |
| `dependencies` | List of outgoing dependencies from the current module |
| `dependencies[].target` | Technical name of the target module being depended on |
| `dependencies[].types` | Dependency types pointing to the target module |

The `parent` and `nested` fields are optional: regular modules may not have nested modules. `dependencies` can be an empty array if the module has no modeled outgoing dependencies.

### 2.1. The Endpoint Is Not a Built-in Diagram

`/actuator/modulith` returns a **JSON model**. Dashboards or documentation tools can read that JSON to render tables, lists, or graphs. Spring Modulith does not turn this endpoint into an interactive graphical UI by default.

Nor does the endpoint conclude whether a module is "healthy" or "failing". It publishes the module structure for other tools to consume.

## 3. Enabling Spring Modulith Actuator

There are two common ways to declare the dependencies.

### 3.1. Convenient Approach: Spring Modulith Insight Starter

If the application needs both the module Actuator endpoint and Spring Modulith's observability capabilities, use:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The Insight starter includes:

- Support for the Application Module Actuator.
- Observability support to record module interactions via metrics/traces.
- Spring Boot Actuator startup for the general endpoint infrastructure.

This is the convenient choice when the application needs both to publish its architectural model and to observe module interactions. To send traces to Zipkin, Grafana Tempo, or another backend, an appropriate tracing bridge/exporter compatible with Spring Boot and the chosen tool is still required.

### 3.2. Module Endpoint Only: Separate Declarations

If the goal is solely to publish the module structure through Actuator, you can declare:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Each dependency has a distinct role:

- `spring-modulith-actuator` provides the dedicated `modulith` endpoint.
- `spring-boot-starter-actuator` enables Spring Boot's general Actuator infrastructure.

If `spring-modulith-starter-insight` is already declared, there is no need to add `spring-modulith-actuator` again just to get the same endpoint.

### 3.3. Version Management

The Gradle examples omit explicit versions, assuming the project already manages Spring Modulith versions via a BOM/dependency management compatible with Spring Boot. If no BOM is used, specify the appropriate version for the Modulith artifacts.

Do not arbitrarily mix Spring Modulith artifacts from different release trains. When upgrading, check the compatibility matrix and documentation for your exact application version.

## 4. Exposing the Endpoint over HTTP

By default, Spring Boot only exposes the `health` endpoint over HTTP and JMX. Having the Modulith Actuator dependency is **not enough** to access `/actuator/modulith` remotely; you must include the `modulith` ID in the exposure configuration.

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

If the application already exposes other endpoints, keep the required IDs in the `include` list. Do not use `*` just to add the module endpoint, as doing so may unintentionally broaden access.

After starting the application, access:

```http
GET http://localhost:8080/actuator
```

The Actuator root may return Hypermedia links containing the resource:

```json
{
  "_links": {
    "self": {
      "href": "http://localhost:8080/actuator",
      "templated": false
    },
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

This is a condensed example. Actual links depend on the exposed endpoints, base path configuration, and endpoints available in the application.

### 4.1. Exposing over JMX

If operations tooling uses JMX instead of HTTP, you can configure:

```yaml
management:
  endpoints:
    jmx:
      exposure:
        include: health,info,modulith
```

HTTP and JMX have separate exposure settings. Exposing `modulith` over HTTP does not automatically expose it over JMX, and vice versa.

### 4.2. `include` and `exclude`

Actuator supports both include and exclude lists:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics
        exclude: env,beans
```

`exclude` takes precedence over `include`. An endpoint listed in both will not be exposed over that technology.

In YAML, if you use the `*` wildcard, it must be quoted:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

For the module endpoint, explicitly configuring `health,info,modulith` is generally easier to control than exposing everything.

## 5. Reading the JSON of `/actuator/modulith`

Suppose the application has three modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   └── internal/CheckoutService.java
├── payments
│   └── PaymentService.java
└── inventory
    └── internal/OnOrderPlaced.java
```

An illustrative response:

```json
{
  "orders": {
    "basePackage": "com.example.shop.orders",
    "displayName": "Orders",
    "dependencies": [
      {
        "target": "payments",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payments": {
    "basePackage": "com.example.shop.payments",
    "displayName": "Payments",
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

This is illustrative JSON following the endpoint structure, not data captured from a live application. Actual module keys and dependencies depend on package structure, metadata, and the application's discovery configuration.

### 5.1. `{moduleName}` Is the Technical Name

The top-level module name is the technical name used to reference the module. In the example, `orders`, `payments`, and `inventory` are the keys.

This name differs from `displayName`:

| Technical name | Display name | Role |
| --- | --- | --- |
| `orders` | `Orders` | Module identifier key and display name |
| `payments` | `Payments` | Module identifier key and display name |
| `inventory` | `Inventory` | Module identifier key and display name |

When writing queries or linking dependencies, use the technical name. When rendering dashboards, use `displayName` if present.

### 5.2. `basePackage`

`basePackage` indicates the root package Spring Modulith uses to detect the module. This field helps:

- Verify which package the module was detected from.
- Cross-check against package organization in the source code.
- Spot package structure changes across versions.
- Support documentation or architecture verification tools.

Do not treat `basePackage` as a list of every class in the module. The endpoint describes package boundaries and dependencies; it does not export the entire source code.

### 5.3. `displayName`

`displayName` is the human-friendly name. A module can declare a display name via `@ApplicationModule` metadata, for example:

```java
@org.springframework.modulith.ApplicationModule(
    displayName = "Orders"
)
package com.example.shop.orders;
```

If not customized, the display name can be derived from module metadata according to default rules. When building a dashboard, fall back to the technical name if `displayName` is not declared.

### 5.4. `parent` and `nested`

For nested application modules, the response may contain:

```json
{
  "billing": {
    "basePackage": "com.example.shop.billing",
    "displayName": "Billing",
    "nested": ["invoices", "refunds"]
  },
  "invoices": {
    "basePackage": "com.example.shop.billing.invoices",
    "displayName": "Invoices",
    "parent": "billing",
    "dependencies": []
  },
  "refunds": {
    "basePackage": "com.example.shop.billing.refunds",
    "displayName": "Refunds",
    "parent": "billing",
    "dependencies": []
  }
}
```

Nested modules are a way to organize modules hierarchically. The `parent` field references the parent module; the `nested` field lists child modules. Do not assume every application includes these two fields.

## 6. Interpreting `dependencies`

Each element in `dependencies` describes a dependency from the current module to a target module:

```json
{
  "target": "payments",
  "types": ["USES_COMPONENT"]
}
```

This means the module containing this element has a dependency pointing toward the `payments` module. `types` describes the relationship types recognized by Spring Modulith.

### 6.1. `DEFAULT`

`DEFAULT` describes a general dependency detected from references between modules—for example, a module using a Java type belonging to another module without being classified as one of the more specific types.

When you see `DEFAULT`, inspect the package and reference type in the source code to understand why. Do not assume it is definitely a Spring bean injection.

### 6.2. `USES_COMPONENT`

`USES_COMPONENT` represents a dependency through a Spring bean/component. For example:

```java
package com.example.shop.orders.internal;

import com.example.shop.payments.PaymentService;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final PaymentService payments;

    CheckoutService(PaymentService payments) {
        this.payments = payments;
    }
}
```

The `orders` module uses a component/API from `payments`. In the module graph, the dependency goes from `orders` to `payments`:

```mermaid
flowchart LR
    O["orders"] -->|"USES_COMPONENT"| P["payments"]
```

### 6.3. `EVENT_LISTENER`

`EVENT_LISTENER` represents a dependency detected through an event listener. For example:

```java
// Event belonging to the orders module
package com.example.shop.orders;

public record OrderPlaced(java.util.UUID orderId) {}
```

```java
// Listener belonging to the inventory module
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    @ApplicationModuleListener
    void reserve(OrderPlaced event) {
        // Reserve inventory for the order.
    }
}
```

The `inventory` module depends on the event type provided by `orders`. Therefore, the dependency direction in the module graph is:

```mermaid
flowchart LR
    I["inventory"] -->|"EVENT_LISTENER"| O["orders"]
```

This static dependency direction can be opposite to the runtime event publication direction: `orders` publishes the event and `inventory` receives it.

### 6.4. Multiple Dependency Types to the Same Module

A module can depend on the same target module in multiple ways. For example:

```json
{
  "target": "orders",
  "types": ["EVENT_LISTENER", "USES_COMPONENT"]
}
```

This means the model detected multiple relationship types between the two modules. Do not treat each value in `types` as a separate module.

### 6.5. Dependencies Are Not a Runtime Call Graph

`dependencies` describes dependencies detected from architecture/source code, not a per-request method call history.

- `orders → payments` does not mean every order request calls payments.
- `inventory → orders` with `EVENT_LISTENER` does not tell you how many times the event has been published.
- The endpoint does not return latency, invocation counts, or listener status.

To see runtime interactions, use module spans, traces, and event metrics. To know whether a listener completed, check the Event Publication Registry and relevant business data.

## 7. Combining the Module Endpoint with Other Actuator Endpoints

An operational endpoint suite typically has distinct sources of information:

| Endpoint / signal | Question answered |
| --- | --- |
| `/actuator/health` | What state are the application and its health indicators in? |
| `/actuator/info` | What build/release information does the application publish? |
| `/actuator/modulith` | How does this application build recognize modules and dependencies? |
| `/actuator/metrics` | What are counters, timers, and gauges recording? |
| `/actuator/prometheus` | How are metrics exported in Prometheus scrape format? |
| Tracing backend | Which spans/modules did a given execution pass through? |

No single endpoint completely replaces the others. For example, `/actuator/modulith` tells you that `orders` has a dependency on `payments`, whereas a trace tells you whether a specific request actually went through the `payments` module.

## 8. Actual Paths and the Management Server

The example URL `/actuator/modulith` assumes:

- Default `server.port` is `8080`.
- Actuator uses the `/actuator` base path.
- There is no additional servlet context path.
- The management server shares the same port as the application.

If the application changes these settings, the URL may differ.

### 8.1. Changing the Management Base Path

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,info,modulith
```

Then the module endpoint can be at:

```http
GET /manage/modulith
```

### 8.2. Using a Separate Management Port

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

In this configuration, Actuator endpoints use management port `8081`. When deploying via containers or Kubernetes, expose/route the management port properly; do not assume it resides on the business HTTP port.

### 8.3. Checking Advertised Links

If you are unsure of the final URL, call the Actuator root on the management port and read `_links.modulith.href`. This is better than hard-coding paths in dashboards when the application uses a custom base path or separate port.

## 9. Securing the Module Endpoint

The module model can reveal:

- Module names and internal packages.
- Business boundaries.
- Dependency relationships between parts.
- Which modules handle events or use components of other modules.

This is useful metadata for operations, but it is also internal architectural information. Do not expose it publicly just because the endpoint is read-only.

### 9.1. Expose Only Needed Endpoints

For example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

Avoid:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

if the application has no need to expose all endpoints. Other Actuator endpoints can expose environment variables, configuration, beans, or more sensitive operational data.

### 9.2. Restrict Access via Network and Authentication

Deployment options:

- Place the management port on an internal or management network.
- Use firewall/network policies so only monitoring systems or admin hosts can access it.
- Use Spring Security to require an appropriate operations role.
- Use TLS and system-to-system authentication when traffic traverses a network.
- Never put credentials in URLs or logs.

If the application defines a custom `SecurityFilterChain`, make sure Actuator rules are configured explicitly. When defining your own security chain, Spring Boot's security auto-configuration may defer decisions to your application configuration.

Illustrative example for Spring Security on Spring Boot 3.x:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ActuatorSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher(EndpointRequest.to("modulith"))
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().hasRole("OPS"))
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

This is an illustrative authorization example specifically for the `modulith` endpoint; a real application needs appropriate users/roles and an authentication provider. If you already have security chains for other endpoints, check `@Order` precedence and matchers so a broader rule does not intercept the request first. Security packages/imports may vary across Spring Boot lines; verify against your exact version.

### 9.3. Endpoint Access Control in Newer Spring Boot

Spring Boot has an endpoint-level access mechanism separate from HTTP/JMX exposure. On versions supporting `management.endpoint.<id>.access`, you can set the access level for the `modulith` endpoint according to application policy. Exposing an endpoint and permitting access are two distinct conditions: an endpoint must be both **available** and **exposed** to be reachable over that transport.

Do not treat `read-only` as a substitute for authentication or network restrictions. Read-only only limits mutating operations; unauthorized users still should not read architectural metadata.

## 10. Comparing the Module Model After Each Release

The endpoint can serve as a metadata source for operational workflows:

1. Call `/actuator/modulith` in staging after deployment.
2. Save the JSON response as a snapshot tagged with the build version.
3. Compare `moduleName`, `basePackage`, `displayName`, `parent`, `nested`, and `dependencies` against the previous snapshot.
4. Review intentional changes: new modules, renamed modules, new dependencies, or changes in dependency types.
5. If unexpected changes appear, inspect package structure, module metadata, and module detection rules before releasing.

Example meaningful diff:

```diff
 "orders": {
   "dependencies": [
     {
       "target": "payments",
       "types": ["USES_COMPONENT"]
     },
+    {
+      "target": "inventory",
+      "types": ["USES_COMPONENT"]
+    }
   ]
 }
```

This change indicates that the `orders` module gained a direct dependency on `inventory` in the model published by the endpoint. The architecture team can review whether the change aligns with design rules.

### 10.1. The Endpoint Does Not Replace Architecture Tests

Actuator provides model data for observation and comparison. It does not run `ApplicationModules.verify()` on every request and does not block releases when a dependency violates architectural rules.

Keep architectural checks in your test/build pipeline, for example:

```java
class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks architectural rules enforced by Spring Modulith. The runtime endpoint confirms the model published by the deployed application build. The two complement each other:

- **Architecture test:** catches violations in CI before release.
- **Actuator endpoint:** shows the module structure of the running build.

### 10.2. Module Discovery Customizations Must Live in Production Sources

If a project customizes how application modules are detected, ensure that configuration lives in production sources, not only in test sources. Spring Modulith's production-ready features rely on the module model accessible at runtime.

If tests detect modules differently from the runtime endpoint, re-check:

- `ApplicationModuleDetectionStrategy` or custom discovery configuration.
- Packages of the application class and modules.
- `@ApplicationModule`, named interface, or nested module metadata.
- Configuration residing only in the test source set.

## 11. Combining with Module Spans and Event Metrics

An architectural investigation workflow typically needs three types of evidence:

```mermaid
flowchart TD
    A["/actuator/modulith"] --> D["Architectural comparison"]
    B["/actuator/metrics"] --> E["Aggregate activity measurement"]
    C["Tracing backend"] --> F["Reading a single execution"]
    D --> G["Runtime module assessment"]
    E --> G
    F --> G
```

For example:

- `/actuator/modulith` shows that `inventory` depends on `orders` via `EVENT_LISTENER`.
- `module.events.published` shows published events increasing over time.
- The tracing backend shows whether a specific execution includes a module entry span for `inventory`.

If the counter increases but no listener span appears, you cannot immediately conclude the listener did not run. The listener might not be instrumented, the trace might be sampled out, context might be detached, or the exporter might have failed. Inspect the Event Publication Registry (if configured), logs, and business state.

## 12. Common Pitfalls

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `GET /actuator/modulith` returns 404 | Missing `spring-modulith-actuator`/Insight starter, ID not exposed, or wrong base path/port | Check dependencies, `include`, management port, and Actuator root links |
| Actuator root lacks `modulith` link | Endpoint unavailable or not exposed | Check dependencies and exposure configuration |
| Returns 401 | Unauthenticated or invalid credentials | Check authentication provider and request credentials |
| Returns 403 | Authenticated user lacks required role/authority | Check `SecurityFilterChain` rules and roles |
| Response misses expected module | Incorrect module discovery/package arrangement or custom detection not in production sources | Verify application class, packages, and metadata |
| `dependencies` is empty | Module has no detected outgoing dependencies or endpoint reflects current model accurately | Check source imports, bean injections, and event listeners |
| Dependency direction misunderstood | Confusing listener dependency with event publication direction | With `EVENT_LISTENER`, the module containing the listener depends on the module owning the event |
| Incorrect `displayName` | Not declared or display name metadata differs from expectations | Check `@ApplicationModule`/package metadata |
| Missing `parent`/`nested` | Application does not use nested modules | This can be a valid response |
| Endpoint works locally but not in production | Different profile, dependencies, management port, base path, or security | Compare effective config and startup logs |
| Endpoint returns JSON but dashboard fails to render graph | Dashboard does not support schema or parser assumes wrong structure | Check JSON contract, nested modules, and dependency arrays |
| Module graph changes after release | Package/module metadata or actual dependencies changed | Compare snapshots by build version and review diff |
| Traces do not match module graph | Module graph is static dependencies; traces are instrumented execution paths | Check request paths, instrumentation, and sampling |

## 13. Hands-on: Publishing the Module Model via Actuator

### Step 1 — Prepare Dependencies

Choose one of the two options:

```groovy
// Option A: both Actuator and Modulith observability
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

or:

```groovy
// Option B: module endpoint only
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
}
```

### Step 2 — Expose the Endpoint

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

### Step 3 — Start the Application

Check startup logs to verify that Actuator and Modulith auto-configuration start without errors. If using Spring Security, prepare an account/role authorized to read the endpoint.

### Step 4 — Inspect the Actuator Root

```http
GET http://localhost:8080/actuator
```

Look for `_links.modulith.href`.

### Step 5 — Read the Module JSON

```http
GET http://localhost:8080/actuator/modulith
```

Inspect:

- Top-level technical names.
- `displayName` and `basePackage`.
- `parent`/`nested` if the application uses nested modules.
- `dependencies[].target` and `dependencies[].types`.

### Step 6 — Cross-check with Source and Tests

Pick one bean dependency and one event listener in the source code. Verify that the module graph direction and dependency type match the design. Run architecture tests in the build pipeline to validate dependency rules.

### Step 7 — Test Access Control

Call the endpoint with:

- No credentials.
- An account without the operations role.
- An account with the operations role.

Confirm that responses match the configured security policy. Do not open the endpoint to a public network merely for testing convenience.

## 14. Self-Check Exercises

**Question 1.** Which dependencies are needed if the application only wants to expose the module structure via Actuator without the Insight observability starter?

**Question 2.** Why might `/actuator/modulith` still return 404 after adding `spring-modulith-actuator`?

**Question 3.** In JSON, `orders.dependencies` contains `{ "target": "payments", "types": ["USES_COMPONENT"] }`. Interpret the dependency direction.

**Question 4.** The `inventory` module has a listener for `OrderPlaced` published by `orders`. In the module graph, which direction does the `EVENT_LISTENER` dependency point?

**Question 5.** Why can't `/actuator/modulith` be used to conclude that a recent order request called `payments`?

**Question 6.** The endpoint works, but there is no `nested` field. Is this necessarily an error?

**Question 7.** Why should module detection customizations be placed in production sources?

**Question 8.** The endpoint returns 403 even though the user logged in successfully. What should you check?

### Suggested Answers

1. `spring-modulith-actuator` and `spring-boot-starter-actuator`, typically declared in runtime scope.
2. `modulith` might not be exposed, the management port/base path might be wrong, security might be blocking it, or the dependency/auto-configuration might not be active.
3. The `orders` module depends on the `payments` module via a Spring component/bean.
4. `inventory → orders`, because the listener module depends on the event type provided by `orders`.
5. The endpoint represents a static dependency model, not a trace of a specific request. Use tracing to inspect runtime invocations.
6. No. `parent` and `nested` are optional fields; modules without nested modules may omit them.
7. Because the endpoint and production-ready features must use the same module model detected by the production application; configuration only in test sources is absent at runtime.
8. Check roles/authorities, `SecurityFilterChain` matchers, security chain ordering, and endpoint read permissions.

## 15. Operations Checklist

- [ ] Selected the right dependencies: Insight starter or Actuator + Spring Boot Actuator.
- [ ] Exposed the `modulith` ID over HTTP/JMX as needed.
- [ ] Identified the management port, base path, and actual URL.
- [ ] Read `_links.modulith.href` instead of assuming a fixed URL.
- [ ] Verified technical name, display name, and base package.
- [ ] Correctly interpreted `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`.
- [ ] Understood that `dependencies` reflects architectural dependencies, not a runtime call graph.
- [ ] Placed custom module discovery in production sources.
- [ ] Restricted endpoint exposure and verified authentication/roles.
- [ ] Cross-checked the module graph with architecture tests, metrics, and traces.
- [ ] Saved snapshots by build version if tracking architectural changes across releases.

## 16. Key Takeaways

Spring Modulith publishes the application module model via an Actuator endpoint with ID **`modulith`**, typically accessed at `/actuator/modulith`. It can be enabled via the Insight starter or by combining `spring-modulith-actuator` with Spring Boot Actuator. To access it over HTTP, you must expose the `modulith` ID; by default, Spring Boot only exposes `health`.

The JSON endpoint describes technical names, display names, base packages, nested modules, and outgoing dependencies. The `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` dependency types help clarify architectural relationships, though they are not a runtime invocation history. Secure the endpoint, verify the model after releases, and combine the module graph with module spans, metrics, and architecture tests for evidence-based modular monolith operations.

### References

- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Application Module Actuator, dependencies, and JSON schema.
- [Spring Modulith — ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): `modulith` endpoint ID and application module data.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, APIs, and module dependencies.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, include/exclude, endpoint access, and security.
- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): exposure and security configuration for the Boot 3.5 line.
