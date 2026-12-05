# Base Package and Its Meaning in Observability Data

In Spring Modulith, a **base package** is not merely a source-code naming convention. It is the starting point for identifying **application modules**, from which the **module graph** is built and upon which module-boundary-aware features rely. When adding observability to a Spring Boot application, how the system recognizes modules affects **which module we attribute calls, events, and operational signals to**.

For example, an e-commerce application actually has three modules: `order`, `inventory`, and `billing`. If the discovered root package is too narrow, some modules may not appear in the module graph; if the root is too broad, unintended technical packages can turn into modules. This makes the architectural map and observability data difficult to reconcile, even though the REST API still works normally.

This lesson belongs to the **Module graph** chapter in the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` topic: using Spring Modulith to document application module boundaries and observe interactions between them in Spring Boot through Actuator, metrics, tracing, and context propagation. The focus here is the **causal relationship between how the base package is placed, module detection, and how telemetry is interpreted**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between a Java package, the application's base package, component scan scope, and the base package used to detect application modules.
2. Explain why direct subpackages typically become application modules under Spring Modulith's default detection strategy.
3. Recognize how misplacing the base package causes missing, extra, or renamed modules in the module graph.
4. Distinguish **module identity** from telemetry `service.name` and from trace/span IDs.
5. Relate module metadata to observations, spans, metrics, logs, and application events within a real request.
6. Establish a verification workflow: compare the module graph first, inspect runtime signals next, and verify business data last.

## 2. What Really Is a Base Package?

In Java, a `package` is a class namespace. We usually organize related classes into packages such as `com.example.shop.order` and `com.example.shop.inventory`. However, in Spring Boot/Spring Modulith, the phrase **base package** is easily used for different concepts:

| Concept | Meaning | Primary impact |
| --- | --- | --- |
| **Java package** | Namespace declared with `package ...;` at the top of a Java file | Fully qualified class name, package-private visibility |
| **Spring Boot application root package** | Package containing the main application configuration class, usually annotated with `@SpringBootApplication` | Usually the default root for component scan and framework conventions |
| **Component scan base packages** | Scope where Spring searches for components such as `@Component`, `@Service` | Which beans are created in the Spring context |
| **Module detection base package** | Root point Spring Modulith uses to discover application modules | Which modules are included in the module graph and considered by module-boundary-aware features |
| **Logical module identifier** | Identifying name of a detected application module | How modules are grouped in documentation, dependency checks, and certain observability info |
| **Telemetry service identity** | Service/application name, often represented by an attribute such as `service.name` | Groups traces/metrics/logs by process or service, not by default an application module name |

In a typical configuration, the `@SpringBootApplication` class resides at the root package of the entire application; Spring Modulith can also use this application class as the starting point for module detection. However, **component scan and module detection are two different mechanisms**. Expanding `scanBasePackages` for Spring Boot does not automatically change Spring Modulith's module detection rules.

**Mental model rule:** packages give us code structure; detection configuration turns part of that structure into a module graph; instrumentation and exporters determine which runtime signals are produced and sent.

## 3. From Package Tree to Module Graph

Consider the sample project structure:

~~~text
src/main/java/
└── com/example/shop/
    ├── ShopApplication.java                 # @SpringBootApplication
    ├── order/
    │   ├── OrderService.java                # order module API
    │   ├── OrderPlaced.java                 # public event type
    │   └── internal/
    │       └── OrderRepositoryAdapter.java  # internal detail
    ├── inventory/
    │   ├── InventoryService.java            # inventory module API
    │   └── internal/
    │       └── StockJpaRepository.java
    └── billing/
        ├── BillingService.java
        └── internal/
            └── PaymentGatewayAdapter.java
~~~

The startup class is located at:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

With the **default detection of application modules by direct subpackages** underneath the `com.example.shop` root, Spring Modulith will recognize logical boundaries such as:

| Package | Role under the default convention |
| --- | --- |
| `com.example.shop` | Root for module discovery; contains the startup class |
| `com.example.shop.order` | Base package of the `order` application module |
| `com.example.shop.inventory` | Base package of the `inventory` application module |
| `com.example.shop.billing` | Base package of the `billing` application module |
| `com.example.shop.order.internal` | Subpackage inside the `order` module, does not become a peer module on its own |
| `com.example.shop.inventory.internal` | Subpackage inside the `inventory` module, does not become a peer module on its own |

A **hypothetical** dependency diagram once those calls are actually declared in code:

~~~mermaid
flowchart LR
    subgraph Shop["Spring Boot Application: com.example.shop"]
        Order["order"]
        Inventory["inventory"]
        Billing["billing"]
    end
    Order -->|"calls public API"| Inventory
    Order -->|"calls public API"| Billing
~~~

**Note:** this diagram is only an example if `order` actually references the APIs of `inventory` and `billing`. Spring Modulith does not draw an edge merely because two packages sit next to each other. Dependencies in the graph must come from relationships in code and the tool's detection rules.

### Module API and internal parts

By standard convention, types in a module's root package form the API that other modules may use; types in subpackages like `order.internal` belong to internal implementation, unless an additional interface exposure mechanism such as a **named interface** is used. Therefore, the base package is also tied to **which dependencies are valid**.

A module can exist in the graph even when no request passes through it during observation. Conversely, a Java bean can execute while lying outside the module discovery scope; in that case, you should not assume there will be a “module interaction” span for that bean.

## 4. Verifying the Base Package with Spring Modulith

We can discover modules from the `ShopApplication` class, verify architectural constraints, and generate documentation:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleGraphTest {

    @Test
    void verifyAndDocumentModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.verify();
        new Documenter(modules).writeDocumentation();
    }
}
~~~

In a real project, you need to configure the Spring Modulith Core dependency, documentation support (`spring-modulith-docs`), JUnit, and compatible version management. `ApplicationModules.of(ShopApplication.class)` uses the application class as the starting point; `verify()` checks the constraints supported by Spring Modulith; `Documenter` exports documentation of module structure and relationships between them. Exact output paths and formats depend on the version and configuration.

What to check in the results:

1. Do the detected module names match `order`, `inventory`, `billing`?
2. Which module does the expected code belong to? Is any important package missing from the graph?
3. Was any unexpected technical package treated as an application module?
4. Are there unexpected dependency edges or cycles?
5. Do calls into another module's `internal` package violate boundaries?

If the graph does not yet reflect the intended architecture, **do not use runtime graphs to draw conclusions about module interactions**. Clarify the discovery scope first.

## 5. How Does the Base Package Affect Observability Data?

Key conceptual flow:

~~~mermaid
flowchart TB
    P["Package root / detection configuration"] --> D["Spring Modulith discovers modules"]
    D --> G["Module graph: module ID, API, relationships"]
    D --> I["Module-boundary-aware observability integration"]
    R["Actual Spring bean calls"] --> I
    I --> O["Micrometer Observation / tracing context"]
    O --> S["Span or metric when handler is enabled"]
    S --> B["Observability backend"]
    G -. "Reconcile intended architecture" .-> B
~~~

Spring Modulith Insight can use knowledge of application modules to support observing interactions at runtime. Therefore, **the module detection scope is an input for attributing instrumented behavior to logical modules**.

However, three levels must be distinguished:

- **Module present in graph**: proves the module is recognized under the current structure and configuration.
- **Module observation/span present**: proves a relevant instrumentation point executed and was recorded according to sampling/configuration.
- **Data present in backend**: proves telemetry passed through the exporter, network, collector (if any), and storage system sufficiently to be queried.

There is no automatic inference in the reverse direction. For example, a missing span could be due to missing instrumentation, trace sampling drop, exporter failure, or the request never hitting that code path.

### Trace interpretation example

Suppose an order creation request calls the `inventory` module API. The trace displayed in the backend might look like this:

~~~text
service.name = shop-application
traceId      = a71f...  (illustrative)

HTTP POST /orders                    160 ms
└─ [module: order] placeOrder        120 ms
   └─ [module: inventory] check      35 ms
~~~

This is an **illustrative diagram of how to read the data**, not a guarantee of Spring Modulith's default span names or tag names. Actual span/attribute names depend on the version, instrumentation type, and Micrometer/tracing configuration. Always inspect actual output before writing queries or dashboards.

A trace like the one above helps answer the question: “Did the `order` processing flow pass through the `inventory` API?”. It **does not replace** checking the graph, because recorded runtime calls represent only a portion of traffic, whereas the graph shows intended static relationships.

## 6. Module ID Is Not `service.name`

This distinction is especially important when observing a **modular monolith**.

In a single Spring Boot process, the `order`, `inventory`, and `billing` modules typically run together in one **application/service**. Therefore:

| Field or concept | Example | Meaning |
| --- | --- | --- |
| Application root package | `com.example.shop` | Position in the Java package structure |
| Module identifier | `inventory` | Logical boundary inside the application |
| Module base package | `com.example.shop.inventory` | Package subtree owned by the module |
| Telemetry `service.name` | `shop-application` | Identity of the service emitting telemetry |
| Span name | Name of the instrumented execution operation | Used to read activity of part of a request |
| `traceId` | ID of a trace | Correlates spans sharing the same trace context |
| Business ID | `orderId`, `eventId` | Identifies business data, retries, and reconciliation |

**Do not assume `service.name=inventory`** just because a request passes through the `inventory` module: in a modular monolith, modules typically share a single service identity. A module attribute (if provided by instrumentation) or an application-defined business label is what distinguishes them.

`service.name` is usually configured via telemetry resource properties or the observability stack's auto-configuration. It **does not necessarily** match the Java package name, module name, or Maven artifact name.

### When manually tagging a module

For an activity not yet captured by automatic instrumentation, you can use Micrometer Observation with a **bounded tag**:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

class InventoryOperation {
    private final ObservationRegistry registry;

    InventoryOperation(ObservationRegistry registry) {
        this.registry = registry;
    }

    void reserve() {
        Observation.createNotStarted("shop.inventory.reserve", registry)
                .lowCardinalityKeyValue("application.module", "inventory")
                .lowCardinalityKeyValue("operation", "reserve")
                .observe(this::doReserve);
    }

    private void doReserve() {
        // Business execution; place appropriate error/transaction handling in real code.
    }
}
~~~

Here `application.module` is a **label explicitly chosen by the example**, not a tag name automatically guaranteed by Spring Modulith. Tag naming conventions must be standardized across the application so dashboards do not split data into `inventory`, `Inventory`, `com.example.shop.inventory`, and equivalent variations.

Do not use `orderId`, email, `traceId`, or URLs containing user IDs as **low-cardinality metric tags**: high-variance values cause the number of time series to explode. If you need to trace a specific order, use log/trace attributes according to your data policy or query the business data source.

## 7. When the Base Package Is Misplaced: Three Common Scenarios

### Scenario A — Application class placed too deep

Instead of putting the startup class in `com.example.shop`, the development team moves it down into `com.example.shop.bootstrap`:

~~~text
com.example.shop/
├── bootstrap/
│   └── ShopApplication.java   # @SpringBootApplication
├── order/
├── inventory/
└── billing/
~~~

If module detection takes the package containing `ShopApplication` as its root, it will look from `com.example.shop.bootstrap` and may **fail to discover sibling packages** such as `order`, `inventory`, and `billing`. Default Spring Boot component scanning may also miss these sibling packages.

**Symptoms:** the module graph is missing expected modules, the application context lacks beans if scanning is not widened, or module info is missing in observability. Check discovery and component scan **separately**, because a broader `scanBasePackages` configuration can allow the application to create beans without fixing the module discovery scope.

**Usually appropriate fix:** place the application class in a parent package encompassing the modules, or explicitly configure the module discovery scope using the mechanism provided by your Spring Modulith version. Then regenerate the graph and compare.

### Scenario B — Root too broad, technical packages become modules

~~~text
com.example.shop/
├── ShopApplication.java
├── order/
├── inventory/
├── billing/
├── config/
├── util/
└── persistence/
~~~

With the strategy that treats every direct subpackage as a module, packages like `config`, `util`, and `persistence` can be recognized as logical modules. This **does not by itself prove the architecture is wrong**: sometimes they are intentional infrastructure modules; however, if they are merely shared technical organization, the graph can become noisy.

**Impact on observability data:** displayed boundaries do not reflect how the team divides business domains. For example, data tagged under a `persistence` module may be less useful than data grouped under the `order` domain. Do not fix this by arbitrarily renaming telemetry labels without first aligning module boundaries in code.

**How to handle:** redesign the placement of technical packages, explicitly define intentional modules, or configure the appropriate detection strategy/module API. Verify results using the graph and tests.

### Scenario C — Component scan broader than module detection

~~~java
package com.example.shop.bootstrap;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication(scanBasePackages = "com.example.shop")
class ShopApplication {
}
~~~

The configuration above can help Spring Boot find beans under `com.example.shop`; however, it **does not guarantee** that Spring Modulith will infer the same base package scope for the module graph, because the two features are controlled by different mechanisms. Do not treat the fact that the application starts up as a test of module graph configuration.

In all three scenarios, the general solution is to **inspect the actual output of module detection**, and only then draw conclusions about instrumentation and telemetry scope.

## 8. How Do Package Changes Affect Dashboards and Alerts?

Suppose the team refactors from:

~~~text
com.example.shop.inventory/
~~~

to:

~~~text
com.example.shop.stock/
~~~

If default discovery identifies modules via direct subpackages, the identifier may change from `inventory` to `stock`. This can affect:

- **Module graph/documentation**: nodes and edges are rendered under the new name or boundary.
- **Module-aware instrumentation points**: data related to the old/new module may be attributed differently depending on the integration.
- **Custom metric tags**: if `application.module=inventory` is still manually attached in code, dashboards risk diverging from the new module graph.
- **Queries and alerts**: filters by module name may miss new data or treat the new name as a separate series.
- **Investigative logs**: hardcoded module fields in logs may no longer reflect the refactored structure.

However, **not every Java package change alters every telemetry name**: for instance, `service.name` may stay the same, manual metric names may stay unchanged, and trace IDs have no structural relationship to packages.

A sensible refactoring workflow:

1. Determine the desired module identity after the change.
2. Rename packages, APIs, and dependency points; run graph verification.
3. Check instrumentation and the actual tags/operation names being emitted.
4. Update affected dashboards/alerts and monitor the transition period where both old and new names appear in data.
5. Document the semantic change so operators do not confuse a module rename with a system error.

## 9. Base Package, Events, and Context Propagation

An application event is a way for modules to communicate without the publishing module directly calling each consumer. For example:

~~~text
order (publishes OrderPlaced)
   ├── inventory (stock reservation listener)
   └── billing   (payment preparation listener)
~~~

**The base package helps identify which module owns the publisher class, event type, and listener** through the structure of recognized application modules. However, it **does not automatically guarantee**:

- Every event is persisted or backed by an event publication registry.
- Listeners succeed or execute exactly once.
- Separate metrics exist per event type and consumer.
- Asynchronous listener spans always appear in the same trace as the HTTP request.

Example within a single request:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as order
    participant I as inventory listener
    participant T as Tracing / Metrics
    C->>O: POST /orders
    O->>T: HTTP/order observation
    O->>O: publish OrderPlaced
    O-->>C: HTTP response
    Note over O,I: Listener may run after commit, on another thread
    O-->>I: OrderPlaced
    I->>T: listener processing observation
    I->>I: reserve stock
~~~

During debugging, the operations team can tell `inventory` is a consumer from the code structure and related graph; however, **connecting the trace** between the original request and the listener also depends on **context propagation** across executors or brokers. Without propagation, the listener can start a new trace ID; in that case, appropriate correlation/event IDs should be added to logs and business data.

Event metrics and publication state are also two different things. For example, a `event.processing.failure` counter only counts instrumented processing failures; it does not tell you how many publications remain incomplete. When using the Spring Modulith Event Publication Registry, publication status must be monitored through its configured integration, whereas consumer execution metrics can be built by the application itself.

## 10. Reconciling the Module Graph with Telemetry: Practical Workflow

Suppose a team wants to answer: “Why is order creation slow and are there unexpected interactions between modules?”

~~~mermaid
flowchart TD
    Graph["1. Generate module graph from correct base package"] --> Expected["2. Identify expected modules / APIs / dependencies"]
    Expected --> Traffic["3. Generate requests crossing the modules"]
    Traffic --> Observed["4. Inspect traces, metrics, and logs"]
    Observed --> Compare{"5. Do steps match?"}
    Compare -->|"Yes"| Validate["6. Check latency, errors, and business outcomes"]
    Compare -->|"No"| Investigate["Check detection, instrumentation, sampling, exporter, and propagation"]
    Investigate --> Observed
~~~

### Step 1 — Lock down the architectural scope

Verify the root application class, the list of application modules, and the module graph from `ApplicationModules.of(...)`. Do not move on to telemetry before knowing accurately which module an operation belongs to by design.

### Step 2 — Identify intended interactions

Document business flows and which public APIs are called. If `order` calls `inventory.checkAvailability()`, a module interaction is described in code; if `order` directly accesses a class in `inventory.internal`, that is a sign to check boundary rules.

### Step 3 — Enable observations and inspect actual output

Depending on the version, a project may use Spring Modulith Insight, Spring Boot Actuator, a Micrometer tracing bridge, and an exporter. Send controlled requests to observe runtime behavior. Each component has a specific role:

| Component | Verification purpose | What not to infer |
| --- | --- | --- |
| `ApplicationModules` / `Documenter` | Are modules detected and does the graph make sense? | That the module actually ran in the latest request |
| Spring Modulith Insight | Are module interactions recorded within supported scope? | That every method call is instrumented |
| Actuator `/actuator/metrics` | Are meters and values being recorded inside the application? | That all meters have been scraped and stored in Prometheus |
| Actuator `/actuator/prometheus` (if configured) | Does the application expose metrics in Prometheus format? | That traces are being exported |
| Trace backend | Which instrumented/sampled spans did the request pass through? | That all activity, including async listeners, is visible |
| Logs and event registry (if any) | Errors, correlation, and event processing state | That they can replace the authoritative business data source |

### Step 4 — Compare results against actual state

If the HTTP request returns success while the stock reservation listener fails, the module graph can still be correct. The problem lies in a post-commit business flow. You should inspect listener processing metrics, correlated traces/logs, publication state (if any), and actual inventory reservation records, rather than blaming package placement.

## 11. Illustrative Exercise: Changing Base Package, Changing Telemetry Interpretation

Perform in a practice environment; production traffic is not needed.

**Run A — Standard structure:**

~~~text
com.example.shop.ShopApplication
com.example.shop.order.OrderService
com.example.shop.inventory.InventoryService
~~~

Run module graph verification. Expected under the default convention: `order` and `inventory` are two modules. Trigger a request passing through both, then inspect the instrumented data and record the module names that actually appear.

**Run B — Move the startup class down into a subpackage:**

~~~text
com.example.shop.launcher.ShopApplication
com.example.shop.order.OrderService
com.example.shop.inventory.InventoryService
~~~

Re-run module graph verification with the startup class as the entry point. Compare the set of modules; if discovery narrows, explain why. Do not only check whether HTTP responds: component scan and module discovery can have different scopes.

**Run C — Fix the discovery scope:**

Return the startup class to an appropriate root or explicitly configure module discovery according to your Spring Modulith version. Verify the graph again and run the same request. Compare the actual signals for the same business behavior.

Record the results in the table:

| Comparison item | Run A | Run B | Run C |
| --- | --- | --- | --- |
| Package containing `@SpringBootApplication` | … | … | … |
| Actual base package/module detection | … | … | … |
| Observed module graph | … | … | … |
| Are Spring beans scanned? | … | … | … |
| Which module attribution appears in spans/metrics/logs? | … | … | … |
| Anomalies or observability limitations found | … | … | … |

Note: if in Run B the application fails to start due to missing beans, that is also a meaningful result — explain it in terms of **component scan**. Do not force telemetry generation in a scenario where no request can actually execute.

## 12. Common Pitfalls

| Misleading assumption | More accurate view |
| --- | --- |
| “Placing `@SpringBootApplication` anywhere is the same.” | Its location affects package conventions. Check component scan and Modulith module detection separately. |
| “A package automatically means a module.” | Modules depend on the detection root and strategy; subpackages typically belong to the parent module. |
| “Every module is a microservice.” | An application module is a logical boundary; many modules can live in the same application/process and share `service.name`. |
| “A module in the graph guarantees a span.” | Spans require an actual instrumented call, a tracing handler, sampling, and a working export path. |
| “No span means the module was not called.” | Instrumentation, context, sampling, or the exporter may be missing or failing. |
| “Renaming a package does not affect dashboards.” | It can change module identity and metric/chart labels; reconcile against actual emitted data. |
| “Widening `scanBasePackages` is enough for Modulith to recognize modules.” | The two mechanisms can be independent; always inspect the detected module graph. |
| “The base package determines the trace ID.” | Trace IDs are generated or propagated by the tracing context; base packages primarily help identify structure/modules. |
| “The base package ensures reliable event processing.” | Event reliability depends on transactions, a publication registry, retries, idempotency, and consumers. |

## 13. Checklist for Designing Module Observability

1. **Lock the application root:** ensure the main application class and module packages share a clear root.
2. **Identify modules:** confirm each direct subpackage is genuinely an intentional application module.
3. **Test boundaries:** run `ApplicationModules.verify()` to detect invalid dependencies within supported scope.
4. **Generate documentation:** build the graph and inspect module identifiers, public APIs, and dependency edges.
5. **Choose measurement points:** identify HTTP endpoints, module API calls, event listeners, and critical business operations.
6. **Label consistently:** if tagging `application.module` manually, use stable module names and avoid high-cardinality metric tags.
7. **Inspect telemetry:** reconcile the module graph with traces/metrics/logs after generating controlled traffic.
8. **Check async paths:** verify context propagation across executors/brokers and monitor consumer failures separately.
9. **Manage refactors:** when changing packages or module IDs, assess impact on dashboards, alerts, and documentation.
10. **Verify business outcomes:** use application data as the final source of truth, especially for event-driven workflows.

### Self-check questions

1. Why is `order.internal` typically not an application module alongside `order`?
2. How can placing `ShopApplication` in `com.example.shop.bootstrap` affect module discovery? How is that similar to or different from component scan?
3. In a modular monolith, why can `service.name` remain the same when a request flows from `order` to `inventory`?
4. The module graph shows a dependency from `order` to `inventory`, yet the trace you just inspected has no `inventory` span. State at least three plausible reasons.
5. When renaming the `inventory` package to `stock`, what must be checked so dashboards and alerts continue to interpret data correctly?
6. A post-commit listener can identify its owning module via package; what else is needed to connect the listener's trace to the original request?

## 14. Summary

In Spring Modulith, the **base package is a critical input to application module detection**. From subpackages, the tool builds a module graph expressing boundaries, APIs, and dependencies. When appropriate observability integrations are enabled, this metadata also helps interpret **instrumented** calls or events per module.

Clearly distinguishing **package → module identity → instrumentation → telemetry → backend** helps avoid mistaken conclusions: a module absent from the graph might still have running code; a module present in the graph might not have spans; and an application with many modules can still share one `service.name`. A reliable approach is to verify structure with Spring Modulith first, observe runtime behavior second, and reconcile both against actual business results.
