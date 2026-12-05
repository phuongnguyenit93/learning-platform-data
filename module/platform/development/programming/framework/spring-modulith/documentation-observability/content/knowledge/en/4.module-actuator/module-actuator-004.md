# Reading Module Structure Over HTTP

## 1. Objectives and Context

A **Spring Boot modular monolith** application typically runs multiple *application modules* within a single process. For example, `orders` handles orders, `inventory` manages stock, and `notifications` sends notifications. When the application is deployed, the development team needs to answer: which modules does the running build recognize, which package does each module reside in, and how do the modules depend on one another?

In Spring Modulith, **Application Module Actuator** provides the module structure recognized by the framework through an **HTTP management endpoint**. This is an important tool within the scope of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: using Spring Modulith to generate application module boundary documentation and observe interactions while the system runs, combining the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Enable and access the module endpoint over HTTP in a development environment.
2. Read the JSON to find module IDs, root packages, display names, and dependencies.
3. Explain dependency direction and the meaning of `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`.
4. Extract data with `curl`, `jq`, or PowerShell, and cross-check it against module diagrams and traces.
5. Distinguish static architectural information from Actuator versus runtime operational data; configure secure access permissions.

Key takeaway: **the `modulith` endpoint returns the architectural model of the running application, not a list of requests or real-time traces**.

## 2. Flow from Module Model to HTTP Response

Spring Modulith determines application modules from package structure and the project's module rules/configurations. The Actuator component makes that information queryable via Spring Boot's management infrastructure.

```mermaid
flowchart LR
    Code[Code and module config] --> Model[ApplicationModules model]
    Model --> Actuator[Spring Modulith Actuator]
    Actuator --> HTTP[GET /actuator/modulith]
    HTTP --> JSON[Module structure JSON]
    JSON --> Compare[Compare graph, docs, runtime]
```

Three components play distinct roles:

| Component | Role | Should Not Be Confused With |
| --- | --- | --- |
| Spring Modulith Core | Analyzes and represents application module structure | End-user HTTP APIs |
| Spring Modulith Actuator | Exposes module structural metadata via a management endpoint | Distributed tracing or an event monitor |
| Spring Boot Actuator | Manages endpoints and HTTP/JMX exposure capabilities | A full verifier of all architectural rules |

In some versions, the module model may also use metadata pre-generated during the build. Therefore, note that the endpoint reflects **the structure used by the running application build**, not source files just edited locally after the application started.

## 3. Preparing Dependencies

The Maven example below assumes the application already has Spring Boot and core Spring Modulith dependencies. To expose the structure over HTTP, add two artifacts:

```xml
<dependencies>
    <!-- Spring Modulith application module endpoint -->
    <dependency>
        <groupId>org.springframework.modulith</groupId>
        <artifactId>spring-modulith-actuator</artifactId>
        <scope>runtime</scope>
    </dependency>

    <!-- Spring Boot HTTP management endpoint infrastructure -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

Corresponding Gradle Kotlin DSL example:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-actuator")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

Manage versions via a BOM/dependency management compatible with your project's Spring Boot and Spring Modulith versions. If you already use **`spring-modulith-starter-insight`**, that starter includes Actuator and observability support, so there is no need to redundantly add `spring-modulith-actuator` just for the same capability.

Note: Actuator dependencies **do not automatically install tracing exporters, metrics systems, or observability backends**. Those capabilities monitor runtime behavior and have separate configurations.

## 4. Exposing the `modulith` Endpoint over HTTP

Spring Boot Actuator does not necessarily expose every endpoint over the web by default. In a development environment, you can configure:

```yaml
# application.yml — illustrative configuration for a development environment
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

If the application runs on `localhost:8080`, the typical path is:

```http
GET /actuator/modulith HTTP/1.1
Host: localhost:8080
Accept: application/json
```

The endpoint ID in modern Spring Modulith versions is **`modulith`**. The actual URL also depends on `management.endpoints.web.base-path`, `management.server.port`, `server.servlet.context-path`, and how the application is deployed. For instance, if management runs on a separate port:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

In this case, access `http://localhost:8081/actuator/modulith` instead of the business HTTP port `8080`. The example path only applies when you have not changed the base path or related routing settings.

**In production**, expose this endpoint only on a controlled management network and apply appropriate authentication/authorization. The returned data can reveal package names and internal relationships of the application; you should not open the endpoint publicly to all Internet users.

## 5. Step 1: Checking the Discovery Endpoint

Before querying `modulith` directly, you can check the Actuator discovery resource:

```bash
curl -i http://localhost:8080/actuator
```

If discovery is enabled and you have access permission, the response usually contains a `_links` section. Abbreviated example:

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

If `_links.modulith` appears, you can use its URL directly. However, some systems **disable discovery, configure security, or change paths**, so not seeing a link at `/actuator` is not enough to conclude the application lacks the endpoint. Test the configured URL and check access permissions before inferring the cause.

## 6. Step 2: Calling `GET /actuator/modulith`

Run:

```bash
curl -sS -H 'Accept: application/json' \
  http://localhost:8080/actuator/modulith
```

The response from Spring Modulith uses a **JSON object**, where **each root-level key is the technical name of an application module**. Illustrative example for a shop:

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
  },
  "notifications": {
    "basePackage": "com.example.shop.notifications",
    "displayName": "Notifications",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

**This is mock data for learning how to read the JSON**, not a response captured from a live application. Both `inventory` and `notifications` modules in the example have listeners receiving an event type published by `orders`. Therefore, from a **source-code dependency** standpoint, those two modules depend on the event contract in `orders`.

When nested modules exist, supporting Spring Modulith versions may include `parent` and `nested` fields. A module does not necessarily have all optional fields; avoid writing parsers that assume every object contains those fields.

## 7. Step 3: Understanding the Exact JSON Schema

| JSONPath / Field | Type | How to Understand |
| --- | --- | --- |
| `$.{moduleName}` | Object | Technical module name; acts as a root-level key, e.g., `orders` |
| `$.orders.displayName` | String | Human-readable display name of the module |
| `$.orders.basePackage` | String | Root package managed by the module |
| `$.orders.dependencies` | Array | List of dependency relationships **outgoing from** this module |
| `$.inventory.dependencies[0].target` | String | Name of the target module that `inventory` depends on |
| `$.inventory.dependencies[0].types` | Array | Dependency types detected toward that same target module |
| `$.{moduleName}.parent` | String, optional | Parent module name, when using nested modules |
| `$.{moduleName}.nested` | Collection, version-dependent | Nested child modules, if any |

A few points easily misread:

- **The root-level keys are module IDs**, not a `modules: []` list. For example, access `json.orders`, not `json.modules[0]`.
- `dependencies` describes **outgoing dependencies** from the selected module. `inventory.dependencies[].target = orders` means `inventory` depends on `orders`, not that `orders` calls `inventory` at runtime.
- `types` is an **array**. There can be multiple dependency types between the same pair of modules; do not assume only a single value.
- `displayName` is for display; use the technical module key to join with `dependencies.target`.
- `dependencies: []` only states that the model recorded no outgoing dependencies within the analysis scope; it does not prove the module has never run or does not publish domain events.

### 7.1. Three Common Dependency Types

| Value in `types` | Interpretation | Example |
| --- | --- | --- |
| `DEFAULT` | General data-type / normal reference dependency | A class in module A references a type belonging to module B |
| `USES_COMPONENT` | Dependency via a Spring bean/component | Service A uses a public bean from module B |
| `EVENT_LISTENER` | Dependency arising from a listener following an event contract | Module B listens to an event class defined by module A |

Do not treat these three types as error levels or severity levels. They classify the **dependency mechanism**, and do not by themselves conclude whether a dependency is permitted. To verify boundary rules, use `ApplicationModules.verify()` tests with the active module rules.

### 7.2. Dependency Direction Differs from Domain Event Direction

Suppose `orders` publishes `OrderPlaced`; `inventory` listens to the event and reserves stock. The **runtime event** flow is usually depicted as:

```mermaid
flowchart LR
    O[orders: publish OrderPlaced] --> I[inventory: handle OrderPlaced]
```

However, because source code in `inventory` must reference the `OrderPlaced` class declared by `orders`, the corresponding **static dependency** edge can be:

```mermaid
flowchart RL
    I[inventory] -->|EVENT_LISTENER| O[orders]
```

The two arrows do not contradict each other: one arrow shows **where the event is dispatched**, and the other shows **which module depends on which module's source contract**. This distinction is especially important when reading `dependencies[].target` and comparing it with distributed traces.

## 8. Step 4: Filtering, Extracting, and Cross-Checking Data

### 8.1. Using `curl` and `jq`

If `jq` is available in your environment, you can view formatted JSON:

```bash
curl -sS http://localhost:8080/actuator/modulith | jq .
```

List module IDs:

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'keys[]'
```

View a specific module **by filtering JSON on the client side**:

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq '.inventory'
```

Print module names and base packages:

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] | "\(.key) => \(.value.basePackage)"'
```

Print the list of dependency edges:

```bash
curl -sS http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] as $module
      | ($module.value.dependencies // [])[]
      | "\($module.key) -> \(.target): \((.types // []) | join(","))"'
```

With the illustrative JSON above, the edge output could be:

```text
inventory -> orders: EVENT_LISTENER
notifications -> orders: EVENT_LISTENER
```

These commands assume the endpoint returns JSON matching the schema and the HTTP request succeeds. When authentication is enabled, supply credentials via the deployed mechanism; avoid hardcoding passwords or tokens into shell history.

### 8.2. Using PowerShell

On Windows PowerShell, you can call the endpoint and process the JSON as objects:

```powershell
$url = 'http://localhost:8080/actuator/modulith'
$modules = Invoke-RestMethod -Method Get -Uri $url

# Names of the application modules
$modules.PSObject.Properties.Name

# Details of the inventory module
$modules.inventory

# Target modules that inventory depends on
$modules.inventory.dependencies | Select-Object target, types
```

`Invoke-RestMethod` converts JSON into PowerShell objects, making it easy to query individual properties. The example is written for an open test endpoint in a development environment. For a secured endpoint, use the appropriate authentication mechanism authorized by your organization.

### 8.3. Can You Access `/actuator/modulith/inventory`?

You should not assume **a per-module detail API exists**. The official endpoint describes returning the full structure at `GET /actuator/modulith`; to retrieve just `inventory`, fetch the JSON and filter on the client side. Other subpaths or query parameters should only be used if the framework version or project explicitly documents that API.

## 9. Cross-Checking HTTP Data with the Module Graph

The endpoint can be used to quickly verify that the deployed build uses the expected structure. Suggested workflow:

1. **Generate and verify the graph during build/test:** use `ApplicationModules.of(ShopApplication.class)`, `modules.verify()`, and `Documenter` to generate architectural documentation from code.
2. **Deploy a specific application build:** record the version/build so you know the graph and endpoint belong to the same build.
3. **Query `GET /actuator/modulith`:** collect module IDs, `basePackage` values, dependency lists, and edge types.
4. **Compare at the module level:** look for missing modules, changed module names, newly added modules, or dependency edges that differ from approved documentation.
5. **Investigate discrepancies in code:** inspect module detection configuration, especially if customizations only exist in test code and not in production sources.

For example: approved documentation shows `orders` and `inventory` decoupled via an event contract. If the deployed version's JSON additionally has `orders.dependencies` pointing to `inventory` with `USES_COMPONENT`, that is worth inspecting: a new bean dependency may have been introduced, or the running build differs from the expected version.

**Actuator reports the module model published by the application; `verify()` is the dedicated step for detecting supported architectural violations**. A returned `USES_COMPONENT` relationship is not automatically an error. Cross-check it against the module's public interface and dependency policies.

## 10. Connecting Actuator with Metrics, Traces, and Event Observability

Within Spring Modulith's observability scope, the tools complement each other:

| Source | Question Answered | Example |
| --- | --- | --- |
| `GET /actuator/modulith` | Which modules and dependency edges does the running build contain? | `inventory` depends on `orders` via `EVENT_LISTENER` |
| Module graph / docs generated from build | What is the intended architecture in the source/build version? | Modules and verified boundaries |
| Metrics | Which operations have high error rates, slowness, or spikes? | Event processing latency of `inventory` |
| Traces | Which steps did a single request actually traverse? | HTTP → `orders` → `inventory` listener |
| Event publication/registry | Has the publication to a listener completed or is it pending? | `OrderPlaced` event still has incomplete publications |
| Context propagation | Can async steps be correlated back to the same business flow? | `traceId` or correlation maintained properly |

For example, HTTP Actuator returning `inventory -> orders: EVENT_LISTENER` is a **static dependency** relationship, whereas a trace can show an event flowing from `orders` to `inventory`. The two perspectives complement each other for interaction analysis. However, the endpoint **does not return published event counts, does not measure latency, and does not store span history**.

If a module does not appear in a trace, that does not necessarily mean the module does not exist: the test request may not have hit that module, or instrumentation/sampling may not have recorded it. If a module appears on the endpoint but is absent from local docs, first check that you are comparing the same build and the same module detection configuration.

## 11. Common Issues When Calling over HTTP

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `404 Not Found` at `/actuator/modulith` | Missing artifact, endpoint not exposed, wrong URL/port/base path, endpoint disabled | Check dependencies, web exposure config, and management URL |
| `401 Unauthorized` | Endpoint requires authentication | Supply valid management credentials |
| `403 Forbidden` | Authenticated but lacks permissions, or rejected by security policy | Check roles and Spring Security configuration |
| Connection failed | App/management port not running, firewall/network | Check port, readiness, and connectivity to the right host |
| `/actuator` has `health` but lacks `modulith` | Endpoint not exposed or absent at runtime, or discovery/visibility differs from config | Check libraries, exposure, and try the endpoint URL directly |
| JSON lacks expected module | Root package, metadata, or module detection rules differ from expectation | Compare model config, artifact, and running build |
| `dependencies` empty even though events ran | No static dependency detected or event publishing pattern does not create the assumed edge | Inspect code and detection scope; do not equate the graph with an event log |
| Parser fails on `parent`/`nested` | Schema differences or version-dependent nested modules | Handle optional fields and check docs for your version |

Distinguish two situations while debugging: **inability to reach the HTTP endpoint** is a configuration/security/routing issue; **reaching it but getting unexpected JSON** is a module model, version, or schema interpretation issue. Do not alter business rules merely to fix an HTTP 404 error.

## 12. Security and Operational Usage

The module endpoint is a **management interface**. Some operational principles:

- Do not expose it freely on the public Internet. Restrict it to a management port or network and apply appropriate authentication/authorization mechanisms.
- Grant read access only to personnel or monitoring systems that need architectural metadata. This endpoint is meant to return information; it is not an API to modify modules.
- Avoid dumping the entire architectural JSON into public logs or returning it from regular user APIs.
- When taking snapshots for comparison, attach metadata for the deployment version, environment, and capture timestamp; the same module can change its base package after a refactor.
- If automation consumes the JSON, check the HTTP status and validate the schema before updating dashboards. Do not use the endpoint as a real-time metrics source via overly frequent polling.

For multi-environment systems, compare matching service names and exact build versions. A dependency difference between staging and production might simply mean the two environments are running different builds.

## 13. Practice Exercise: Confirming a Three-Module Structure

Suppose an application has root package `com.example.shop` and three modules: `orders`, `inventory`, and `notifications`.

**Task:** configure Actuator, read the JSON, confirm all three modules are present, and properly explain the `EVENT_LISTENER` relationship.

| Step | Action | Completion Criteria |
| --- | --- | --- |
| 1 | Add version-compatible Spring Modulith Actuator and Spring Boot Actuator | Application starts with the module endpoint registered |
| 2 | Expose `modulith` for the dev environment | HTTP accessible on the right host/port with permissions |
| 3 | `GET /actuator` | `modulith` link found if discovery is enabled |
| 4 | `GET /actuator/modulith` | Receive HTTP 200 and a JSON object |
| 5 | Extract root-level keys | `orders`, `inventory`, `notifications` present per the example model |
| 6 | Check `basePackage`, `displayName` | Names and packages match the running build |
| 7 | Read `inventory.dependencies` | Correctly interpret `target` and `types` if edges exist |
| 8 | Compare with generated module graph | No unexpected differences between build and runtime |

Some self-check questions:

1. If `inventory.dependencies[].target` is `orders`, which module is the **dependent** side? (Answer: `inventory`.)
2. If `orders` publishes an event handled by `inventory`, why can the `EVENT_LISTENER` edge point from `inventory` to `orders`? (Because the listener references the event contract of `orders`.)
3. If the JSON has no `parent` field, is that necessarily an error? (No; it is an optional field for nested module models in supporting versions.)
4. Can this endpoint be used to conclude that an event was processed successfully? (No; you must observe event publications, logs, metrics/traces, or business state.)
5. Why should you record the version when taking a snapshot of the endpoint? (To cross-check the exact model of the deployed build and avoid comparing two different builds.)

## 14. Takeaways

**`GET /actuator/modulith` is an HTTP window for reading Spring Modulith's application module structure.** The JSON response has root-level keys as module IDs; key fields include `displayName`, `basePackage`, `dependencies[].target`, and `dependencies[].types`, along with optional fields for nested modules in supporting versions.

When analyzing, read the **static dependency direction** accurately and distinguish it from the runtime domain event processing direction. Use Actuator to compare the deployed build against the module graph, use verification to check architectural rules, and use metrics/tracing/event monitoring to understand operational behavior. Protect the endpoint because architectural metadata is internal system information.

### References

- [Spring Modulith — Production-ready Features / Application Module Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html): guide to enabling the endpoint, JSON examples, and dependency types.
- [Spring Modulith — ApplicationModulesEndpoint API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/actuator/ApplicationModulesEndpoint.html): endpoint API with ID `modulith`.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): configuration for exposure, management URLs, and access permissions.
