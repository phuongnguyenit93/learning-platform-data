# What Information Does Spring Modulith Actuator Provide

In a **Spring Boot** application using **Spring Modulith**, we often need to answer two groups of questions: *"Which application modules is the system divided into, and how do they depend on one another?"* and *"At runtime, do the modules interact as designed?"* **Application Module Actuator** primarily answers the first group of questions: it exposes the structural model of the modules recognized by Spring Modulith via a Spring Boot Actuator endpoint.

This lesson belongs to the **Module Actuator** chapter in the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` learning module. The broader goal of the learning module is to use the **module graph**, module boundary documentation, **Actuator**, **event metrics**, **tracing**, and **context propagation** to understand and verify modular architecture in operation. Therefore, it is important to understand precisely **what data is present in the `/actuator/modulith` response** and what data must be obtained from other tools.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the function of Spring Modulith Actuator and how it relates to `ApplicationModules`.
2. Enable and access the `GET /actuator/modulith` endpoint in a Spring Boot application.
3. Read `displayName`, `basePackage`, `parent`, `nested`, and `dependencies` in the returned JSON.
4. Explain the exact meaning of `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`, and dependency **direction**.
5. Use the JSON to cross-check the module graph, identify items to investigate, and recognize the limitations of the endpoint.
6. Distinguish module structure from Actuator versus event metrics, traces, and architectural verification test results.

## 2. What Is Spring Modulith Actuator?

Spring Boot Actuator provides a mechanism to expose management and diagnostic information over HTTP/JMX. Spring Modulith adds a dedicated endpoint with ID **`modulith`** to publish information about the **application module structure** detected by the library from the application.

- **Endpoint ID:** `modulith`.
- **Typical HTTP path:** `GET /actuator/modulith` (when using the default base path and allowing exposure).
- **HTTP response format:** JSON whose top-level keys are the **technical module names**.
- **Source of information:** the module model inferred by Spring Modulith from the package structure, declarations/module customizations, and dependency relationships in the application code.
- **Purpose:** observe the application architecture as data that can be queried, shared, or used for cross-checking.

A simple illustration:

~~~mermaid
flowchart LR
    A["Spring Boot Source Code<br/>packages + module metadata"] --> B["Spring Modulith<br/>ApplicationModules"]
    B --> C["Application Module Actuator<br/>/actuator/modulith"]
    C --> D["JSON: module names<br/>packages, dependencies"]
    D --> E["Cross-check module graph<br/>and architecture docs"]
~~~

**Important scope:** `/actuator/modulith` is a **structural view** (architectural model), not a log of individual method calls at runtime. It does not directly return request processing times, counts of published events, span IDs, or trace IDs.

## 3. What Fields Does the Endpoint Provide?

According to the official Spring Modulith documentation, the module actuator response has the JSON structure shown in the table below. The placeholder `{moduleName}` represents the technical identifier of each module, such as `orders` or `inventory`.

| JSONPath | Information | How to Read |
| --- | --- | --- |
| `$.{moduleName}` | Technical identifier of the application module | Top-level key in JSON; target referenced by `dependencies[].target` |
| `$.{moduleName}.displayName` | Human-friendly module name | Used when presenting reports or module graphs |
| `$.{moduleName}.basePackage` | Root Java package of the module | Helps identify which part of the source code the module corresponds to |
| `$.{moduleName}.parent` | Name of the parent module, **if present** | Relates to **nested application modules** |
| `$.{moduleName}.nested` | List of names of nested child modules, **if present** | Shows nested module structure |
| `$.{moduleName}.dependencies[]` | **Outgoing** dependencies from the current module | Each element describes the current module depending on another module |
| `$.{moduleName}.dependencies[].target` | Technical name of the target module | References the key of another module in the response |
| `$.{moduleName}.dependencies[].types[]` | Classification of dependency kinds to the same target module | Can contain multiple types: `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` |

### 3.1. Why Are Both Technical Name and Display Name Needed?

In the JSON:

~~~json
{
  "orders": {
    "displayName": "Order Management",
    "basePackage": "com.example.shop.orders",
    "dependencies": []
  }
}
~~~

`orders` is the **technical name** used to link references between modules, while `Order Management` is a name useful for human readers. `basePackage` helps identify the corresponding part of the source code. You should not use `displayName` as a reference key, because `dependencies[].target` points to the **technical name**.

### 3.2. Are `parent` and `nested` Always Present?

No. These two properties support **nested modules** in Spring Modulith versions that support them, and are only meaningful when the model contains parent-child relationships. With a layout consisting only of peer modules, you may not see them in the JSON.

It is also important to distinguish two kinds of relationships:

- **Parent-child:** hierarchical organization between modules (`parent` / `nested`).
- **Dependency:** usage relationship toward another module (`dependencies`).

A child module does not automatically mean it "called" the parent module. These two relationships explain different aspects of the architecture.

## 4. Reading an Example `/actuator/modulith` Response

Suppose an e-commerce application has three application modules: `orders`, `payments`, and `inventory`. The `orders` module uses a payment service bean from `payments`. The `inventory` module listens to the business event `OrderPlaced` declared by `orders`.

An illustrative response is:

~~~json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      {
        "target": "payments",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "payments": {
    "displayName": "Payments",
    "basePackage": "com.example.shop.payments",
    "dependencies": []
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
~~~

This is **illustrative data**, not a live response captured from a specific project. Actual dependency types depend on how the code is declared, how Spring Modulith detects modules, and the forms of interaction.

From the JSON, you can construct a graph:

~~~mermaid
flowchart LR
    O["orders"]
    P["payments"]
    I["inventory"]
    O -->|"USES_COMPONENT"| P
    I -->|"EVENT_LISTENER"| O
~~~

The correct way to read this:

- `orders → payments`: code in the `orders` module depends on a Spring component from the `payments` module.
- `inventory → orders`: the `inventory` module has a listener that depends on an event published as a type of the `orders` module.
- `payments.dependencies = []`: the model **records no outgoing dependencies** from `payments` to other application modules. This does not say that `payments` has no internal code, does not call a database, or is not used by other modules.

**Common pitfall:** A business flow may happen chronologically as `orders publishes event → inventory handles event`, yet the **arrow in the dependency graph** can still be **`inventory → orders`**, because the listener in `inventory` needs to know the **event type** published by `orders`. **Dependency direction expresses "who depends on whom," not "who triggers whom in time."**

## 5. What Do the Three Dependency Types Tell Us?

Each `dependencies[]` element has a `target` and a `types[]` list. The Modulith documentation describes three types:

| Value in `types[]` | How to Understand | Possible Example |
| --- | --- | --- |
| `DEFAULT` | Regular type / source-code reference dependency | A type from module A is referenced by module B |
| `USES_COMPONENT` | Dependency on a Spring bean/component of the target module | `orders` injects and calls `PaymentService` belonging to `payments` |
| `EVENT_LISTENER` | Dependency relationship arising from an event listener | `inventory` declares a listener receiving `OrderPlaced` belonging to `orders` |

### 5.1. `types[]` Is an Array, Not a Single Value

A module can depend on the same target module in multiple ways. Therefore, a form like:

~~~json
{
  "target": "orders",
  "types": ["EVENT_LISTENER", "USES_COMPONENT"]
}
~~~

means the system detects **both dependency types** to `orders`. It does not say there are exactly two calls or exactly two beans. This is an **architectural relationship classification**, not a runtime counter.

### 5.2. Do Not Infer That an Event Was Processed Successfully

If you see `inventory.dependencies[].types` containing `EVENT_LISTENER`, you have evidence that the **model** recognizes a listener/event relationship. That result does not prove:

- That the `OrderPlaced` event was actually published at runtime.
- That the `inventory` listener ran in every scenario.
- That the listener committed changes successfully or completed retries.
- That trace context between publisher and listener was propagated across an asynchronous boundary.

These operational questions require the event publication registry, metrics, logs, or tracing depending on the investigation goal.

## 6. How to Enable and Access the Module Actuator

Two sets of conditions are required: **having the dependencies that provide the endpoint** and **Spring Boot allowing access to the endpoint**.

### 6.1. Adding Dependencies

**Option 1 — Module actuator only:** for a Gradle application that already has Spring Boot and compatible Spring Modulith version management:

~~~gradle
dependencies {
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
}
~~~

**Option 2 — Actuator together with Spring Modulith observability:**

~~~gradle
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
~~~

`spring-modulith-starter-insight` bundles Actuator capabilities and Modulith observability. **Exporting traces to a backend** such as Zipkin/Tempo/Jaeger still requires appropriate tracing/exporter dependencies and configuration matching the Spring Boot version. Adding `starter-insight` alone does not make trace data automatically appear in a dashboard.

The Gradle examples above **assume the project already manages dependency versions**, such as using a Spring Modulith BOM compatible with the Spring Boot version. Without a version management mechanism, you must declare explicit versions consistent with the project. Do not copy version numbers from an article without checking the compatibility matrix of the system in use.

### 6.2. Allowing Endpoint Exposure over HTTP

Example `application.yml`:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,modulith"
~~~

By default, Spring Boot only exposes a limited set of endpoints over HTTP (usually `health`). Therefore, having the dependency does not guarantee `/actuator/modulith` is accessible over HTTP. You must check **endpoint availability/access**, **web exposure** configuration, and access permissions if the application has Spring Security or network filters.

### 6.3. Accessing the Endpoint

For a web application running on `localhost:8080` with the default context path and management base path:

~~~bash
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/modulith
~~~

The first command returns the list of Actuator resource links, where the `modulith` link may appear if published. The second command returns the application module structure JSON.

Example of the links section you might see in `GET /actuator`:

~~~json
{
  "_links": {
    "self": { "href": "http://localhost:8080/actuator", "templated": false },
    "health": { "href": "http://localhost:8080/actuator/health", "templated": false },
    "modulith": {
      "href": "http://localhost:8080/actuator/modulith",
      "templated": false
    }
  }
}
~~~

The port/path will differ if the application configures `management.server.port`, `management.endpoints.web.base-path`, or a context path. Discovery links may also be absent if discovery is disabled; in that case, check the endpoint configuration directly.

### 6.4. Reading Data with Command-Line Tools

If `jq` is available:

~~~bash
# View the entire structure in a readable format
curl -fsS http://localhost:8080/actuator/modulith | jq .

# Technical names of the detected modules
curl -fsS http://localhost:8080/actuator/modulith | jq -r 'keys[]'

# Outgoing dependencies from the orders module
curl -fsS http://localhost:8080/actuator/modulith | jq '.orders.dependencies'

# Modules that depend on orders
curl -fsS http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] | select(any(.value.dependencies[]?; .target == "orders")) | .key'
~~~

The last query is very useful when you want to know **which modules are using `orders`**: instead of only reading `orders.dependencies` (**outgoing** dependencies), we iterate over the other modules to find references with `target=orders` (**incoming** dependencies).

## 7. Using the Output to Verify Architecture

### 7.1. Cross-Checking Package Boundaries

`basePackage` helps verify that business areas are recognized as the intended modules. For example:

| Expectation | Check in Response |
| --- | --- |
| Application module `orders` exists | JSON has top-level key `orders` |
| Module `orders` resides in the expected package | `orders.basePackage` matches the designed package |
| `inventory` depends on `orders` by receiving events | `inventory.dependencies[].target = orders` exists with the appropriate type |
| `orders` uses a payment service | Dependency exists from `orders` to `payments` with `USES_COMPONENT` if detected |

If a module is missing or the package is not as expected, check the Spring Boot application's base package, Spring Modulith's module detection rules, nested modules, and customizations in production code. Module detection configurations present only in test sources are not necessarily used by Actuator when running the real application.

### 7.2. Analyzing Dependency Direction

Suppose a system expects `shipping` to only consume APIs/events from `orders`, yet the response shows `orders.dependencies[]` pointing to `shipping`. This is a signal to check whether an unintended dependency from orders to shipping exists outside the design.

You should inspect the **dependency type** before drawing conclusions, because a type reference, a bean call, and an event listener have different technical meanings. Actuator helps **spot what needs investigation**; whether a dependency **violates allowed rules** must be cross-checked against the design and architectural tests.

### 7.3. Combining with `ApplicationModules.verify()`

When you need to **verify structural constraints**, use Spring Modulith's testing API instead of treating the presence of the endpoint as proof that the project passed architectural checks:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ShopApplication` is the `@SpringBootApplication` class of the example; you need to add the test dependency matching your Modulith version. Calling `verify()` detects architectural violations checked by Spring Modulith, such as dependencies on unexposed internal packages or dependency constraint issues. **Actuator publishes the structure, while `verify()` validates the structure against rules.**

### 7.4. Combining with Module Graph Documentation

Spring Modulith also provides a documentation/diagram generation mechanism (such as `Documenter`) based on the `ApplicationModules` model. You can use Actuator to inspect the **model recognized in the running application**, then compare it with diagrams and documentation generated during development.

The Actuator output is JSON describing module relationships; it **does not by default return a pre-rendered SVG/Mermaid/PlantUML file**. To create diagrams or design reports, use the documentation tool or convert the JSON data into a graph yourself.

## 8. Actuator, Tracing, and Event Metrics: Complementary Tools

To avoid using the wrong tool, distinguish their roles:

| Tool / Data | Question Answered | Characteristics |
| --- | --- | --- |
| **`GET /actuator/modulith`** | Which modules exist? Root packages? Which modules do they depend on? | Application structure; module/dependency JSON |
| **Generated module graph / documentation** | What does the module architecture look like in diagrams/docs? | Visual presentation of structure and boundaries |
| **Module entry spans in distributed tracing** | When a flow executes, which modules did the request enter and how long did it take? | A specific runtime interaction; includes trace/span context |
| **Event publication metrics** | How many events were published across instrumented dimensions? | Count/trend data; does not prove listeners processed successfully |
| **Event publication registry / logs** | Which publications completed or remain incomplete, and what errors occurred? | Depends on registry configuration, logs, and event handling mechanism |
| **`ApplicationModules.verify()`** | Does the current structure violate any checked module rules? | Architecture verification during test/build |

These data types are commonly combined during an investigation:

1. **Actuator:** Check whether `inventory` is recognized as having a listener relationship to `orders`.
2. **Metrics / event publication:** Check whether the application recorded publishing `OrderPlaced`.
3. **Traces / logs:** Check whether the listener ran, how long it took, whether any error occurred, and how trace context is linked.
4. **Architectural tests:** Verify that package/API relationships comply with structural rules.

A single trace cannot replace the entire module graph; conversely, Actuator JSON does not prove that a flow ran successfully.

## 9. Limitations and Correct Mental Models

| Common Misconception | Accurate Understanding |
| --- | --- |
| "`/actuator/modulith` is a list of all requests that called into modules." | The endpoint returns the **module model**, not request history. |
| "Having no `dependencies` means nobody uses the module." | `dependencies` only lists **outgoing dependencies**; to find who uses a module, query other modules pointing to it. |
| "`EVENT_LISTENER` is an arrow from publisher sending to consumer." | The dependency points from **consumer depending on the type/module providing the event**. |
| "Having `EVENT_LISTENER` means the event was processed successfully." | The relationship is detected at the code/model level; runtime processing status requires other observability sources. |
| "`USES_COMPONENT` shows call counts or processing duration." | It is a Spring component usage relationship type, not a counter/timer. |
| "`displayName` is the identifier key for looking up dependencies." | `target` references the **technical module name**. |
| "Having the endpoint means you automatically have trace dashboards." | Appropriate instrumentation, tracing backend/exporter, context propagation, and sampling are required. |
| "The endpoint appearing means architectural verification passed." | To check architectural constraints, run `ApplicationModules.verify()` or an equivalent test suite. |
| "The module graph in Actuator changes immediately while editing source code." | The model reflects the built/started application; code changes usually require rebuilding/redeploying/restarting for new data. |

### 9.1. Security When Exposing the Endpoint

Even though it only returns structural data, the JSON can reveal packages, module names, and dependency directions of the system. In production environments, access to `/actuator/modulith` should be restricted to authorized administrators or management systems.

Expose only the endpoints actually needed, use Spring Security or network barriers, and consider a separate management port. You should not broadly enable `management.endpoints.web.exposure.include: "*"` in a public environment just to view a single endpoint.

### 9.2. Troubleshooting HTTP Errors

| Symptom | Where to Check |
| --- | --- |
| `404 Not Found` | Modulith Actuator dependency; web exposure configuration; base path/port; whether endpoint access is disabled |
| `401 Unauthorized` / `403 Forbidden` | Spring Security, authentication, authorization, or gateway |
| `/actuator` works but has no `modulith` link | Endpoint is not exposed/available or discovery is disabled |
| JSON is missing an expected module | Base package scope, module detection/customization rules, production source configuration |
| Dependency appears reversed compared to expected event flow | Distinguish **code dependency direction** from **runtime trigger direction** |

## 10. Exercises

### Exercise 1 — Reading the JSON Structure

Consider the response in Section 4 and answer:

1. How many application modules are there?
2. Which module depends on `payments` and with what type?
3. Which module depends on `orders` and why might it be `EVENT_LISTENER`?
4. Does `payments.dependencies = []` mean nothing calls `payments`?

**Answer hint:** There are three modules; `orders` depends on `payments` via `USES_COMPONENT`; `inventory` depends on `orders` via the event listener type; the empty list on `payments` says nothing about **incoming** dependencies.

### Exercise 2 — Comparing the Model Against Design

In a lab application using Modulith:

1. Add the dependencies and exposure configuration so you can call `GET /actuator/modulith`.
2. Record all technical module names and `basePackage` values.
3. For each module, list `dependencies[].target` and `types[]`.
4. Cross-check with the module graph or architectural diagram designed by the team.
5. Pick one dependency and explain it by referencing the corresponding source code, bean, or event listener.

Note in your report **which build and run** the response came from to avoid comparing data across different application versions.

### Exercise 3 — Distinguishing Static and Runtime Data

Given the scenario "`inventory` did not update stock after placing an order":

1. Identify which questions `/actuator/modulith` **can** answer.
2. Identify which questions require the event registry, metrics, logs, or traces.
3. Explain why seeing `inventory → orders` with type `EVENT_LISTENER` is not sufficient to conclude the listener executed successfully.

### Exercise 4 — Finding Reverse Dependencies

Given the sample JSON containing `orders`, `payments`, and `inventory`, write a `jq` expression to find every module that **depends on `orders`**. Compare the result with the command that only reads `.orders.dependencies` and explain the difference between **incoming** and **outgoing** dependencies.

## 11. Quick Self-Check

1. What is the ID of the Spring Modulith Actuator HTTP endpoint?
2. Which field indicates the root package of a module?
3. Does `dependencies[].target` point to `displayName` or the technical module name?
4. What are the three dependency types described in the official documentation?
5. Why can an event consumer depend on an event publisher in source code even though the event flows in the opposite direction?
6. Why shouldn't `/actuator/modulith` be used to confirm that an event listener finished processing?
7. What additional condition is needed besides the dependency to call the endpoint over HTTP?
8. Which Spring Modulith tool should be used to **verify** architectural boundary rules?

## 12. Summary

**Spring Modulith Actuator publishes an architectural map in JSON format at `/actuator/modulith`.** The map shows each module's technical/display name, base package, nested module relationships when present, and **outgoing** dependencies classified as `DEFAULT`, `USES_COMPONENT`, or `EVENT_LISTENER`. It is a very useful **structural** observation channel for cross-checking module boundaries against the design model.

When you need to know **how the system behaved at runtime**, combine traces, event metrics, logs, and context propagation. When you need to know **whether architectural relationships are valid**, run structural verification tests. Understanding the exact role of each tool prevents drawing false conclusions from Actuator JSON.

### References

- [Spring Modulith — Production-ready Features: Application Module Actuator, JSON description, and dependency types](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith — Fundamentals: Application Modules and module structure](https://docs.spring.io/spring-modulith/reference/fundamentals.html).
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html).
- [Spring Boot — Actuator Endpoints: endpoint availability, exposure, and security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [Spring Modulith — Appendix: spring-modulith-actuator artifact and starters](https://docs.spring.io/spring-modulith/reference/appendix.html).
