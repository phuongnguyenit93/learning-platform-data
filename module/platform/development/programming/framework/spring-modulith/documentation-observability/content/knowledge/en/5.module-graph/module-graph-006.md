# Dependency Type `USES_COMPONENT`

In Spring Modulith's **module graph**, an arrow between two application modules says more than just that they are “related”. The dependency type explains **by what mechanism they are related**. `USES_COMPONENT` is particularly noteworthy because it shows that one module **requires a Spring component (bean) from another module** in order to function.

This lesson belongs to the **Module graph** chapter in the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. Within the scope of learning Spring Modulith to generate documentation of application module boundaries and observe interactions in Spring Boot, we will learn how to recognize `USES_COMPONENT` in code, read arrow directions accurately, filter relationships on diagrams, reconcile via Actuator, and combine with tracing/metrics when runtime behavior verification is needed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State the definition of `DependencyType.USES_COMPONENT` according to Spring Modulith's dependency model.
2. Recognize when a bean in module A depends on a bean in module B.
3. Distinguish `USES_COMPONENT` from `DEFAULT`, `EVENT_LISTENER`, and other classifications in your version.
4. Correctly read an edge `orders → payments`: the **`orders` module depends on `payments`**, not the reverse.
5. Generate diagrams showing only `USES_COMPONENT` relationships using `Documenter.DiagramOptions`.
6. Read and filter `USES_COMPONENT` in JSON from `/actuator/modulith`.
7. Explain why a dependency graph is not synonymous with a runtime call graph or a distributed trace.

## 2. What Exactly Does `USES_COMPONENT` Mean?

Spring Modulith models relationships between modules via `ApplicationModuleDependency`, classified by `DependencyType`. According to the official Javadoc, `USES_COMPONENT` means the source module depends on the target module via a **component dependency**; at the model level, **the target module needs to be bootstrapped for the source module to run**.

Expressed with two modules:

~~~text
orders                         payments
  │                               ▲
  └────── USES_COMPONENT ─────────┘

Source                          Target
orders depends on payments because it requires a Spring bean provided by payments.
~~~

In symbolic form:

**`A --USES_COMPONENT--> B`** means **A uses a component of B**, so A has a component-type dependency on B. This relationship belongs to the **architecture detected from application code**; it does not count how many times A calls B, nor describe a specific request.

### 2.1. How is “component” understood?

In Spring's context, a component is an object managed by the Spring container; for example, Spring beans recognized from `@Component`, `@Service`, `@Repository`, `@Controller`, or registered via bean configuration mechanisms. A typical case is **constructor injection**: a service in the `orders` module requires a service in the `payments` module.

Do not interpret `USES_COMPONENT` as “one module instantiates `new` on a class from another module” or “an HTTP call succeeded”. Spring Modulith classifies a **source-code/component dependency** detected according to the library version's capabilities; not every dynamic bean lookup or complex runtime mechanism necessarily shows up fully on the module graph.

### 2.2. Why does “needs to be bootstrapped” matter?

If a bean in `orders` is injected with a bean from `payments`, the application generally needs the payment bean available in the Spring context in order to create and use the order bean. This indicates **coupling at the application initialization/execution layer**: `orders` is not completely independent of `payments`.

That **does not mean** Spring initializes every bean in `payments` before every bean in `orders` in all configurations, because lazy initialization, proxies, providers, or bean registration mechanisms can alter exact initialization timing. The purpose of the dependency type is to express **the requirement for a target module's component**.

## 3. Java Example: Constructor Injection Creating a `USES_COMPONENT` Relationship

Suppose a Spring Boot application has base package `com.example.shop`, with three modules by package: `orders`, `payments`, `inventory`.

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   └── OrderPlaced.java
├── payments/
│   └── PaymentService.java
└── inventory/
    └── InventoryListener.java
~~~

### 3.1. The `payments` module exposes a Spring bean

~~~java
// com/example/shop/payments/PaymentService.java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    public void charge(UUID orderId, BigDecimal amount) {
        // Illustrative code: process payment via an external gateway.
    }
}
~~~

`PaymentService` sits in the `payments` root package, i.e., the API package under the default module organization. This is a clear example of a component that another module can use.

### 3.2. The `orders` module requires a bean from `payments`

~~~java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.payments.PaymentService;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentService paymentService;

    public OrderService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public UUID placeOrder(BigDecimal total) {
        UUID id = UUID.randomUUID();
        paymentService.charge(id, total);
        return id;
    }
}
~~~

Looking at the code:

1. `OrderService` is a bean belonging to the **`orders`** module.
2. Its constructor requires `PaymentService`, a bean belonging to the **`payments`** module.
3. The Spring container provides the `PaymentService` bean when creating `OrderService` under normal configuration.
4. The module graph can record **`orders → payments`** with type `USES_COMPONENT`.

~~~mermaid
flowchart LR
    subgraph ORD["Application module: orders"]
        OS["OrderService<br/>@Service"]
    end
    subgraph PAY["Application module: payments"]
        PS["PaymentService<br/>@Service"]
    end
    OS -->|"constructor injection<br/>USES_COMPONENT"| PS
~~~

**The arrow shows who depends on whom.** Even though `payments` may return a result to `orders` at runtime, the dependency relationship is still described in the **`orders → payments`** direction.

### 3.3. Distinguish initialization time from execution time

The code above involves **two different events**:

- When Spring instantiates `OrderService`, the container needs to resolve the dependency on `PaymentService`.
- When `placeOrder(...)` runs, the code invokes `paymentService.charge(...)`.

**`USES_COMPONENT` reflects the component relationship type**; it does not confirm that `charge(...)` ran, succeeded, how many times it was called, or how long it took. To know about specific executions, you need business tests, metrics, logs, or tracing.

## 4. How Does `USES_COMPONENT` Differ from Other Dependency Types?

Spring Modulith has several dependency types. In the **Application Module Actuator** documentation, the common types described include `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER`. Newer versions' `DependencyType` Javadoc also includes `ENTITY`, used when a module references an entity from another module. Always cross-check the API and documentation against your project's actual version.

| Type | Core meaning | Example | Does it prove a runtime call happened? |
| --- | --- | --- | --- |
| `DEFAULT` | Ordinary source-code/type dependency | `orders` references a record, interface, or public type from another module without creating a corresponding bean relationship | No |
| **`USES_COMPONENT`** | Source module depends on a Spring component of target module | `orders.OrderService` injects `payments.PaymentService` | No |
| `EVENT_LISTENER` | Source module declares a listener for an event from target module | `inventory` receives `orders.OrderPlaced` | No |
| `ENTITY` (if present in API version) | Source module references an entity belonging to another module | `reporting` directly references an `orders` entity | No |

The table above classifies the **nature of the relationship**, not importance or priority. The same pair of modules can have **multiple dependency types**.

### 4.1. An `EVENT_LISTENER` example to avoid confusion

Suppose `orders` publishes an event:

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

And `inventory` receives the event:

~~~java
// com/example/shop/inventory/InventoryListener.java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    @EventListener
    void on(OrderPlaced event) {
        // Update or reserve stock in inventory.
    }
}
~~~

In terms of **code dependency**, the `inventory` module references the `OrderPlaced` type exposed by `orders`. The relationship can be recognized as:

~~~text
inventory --EVENT_LISTENER--> orders
~~~

Meanwhile, the **event flow** at runtime is expressed in the direction:

~~~text
orders --publish OrderPlaced--> inventory listener
~~~

These two directions do not contradict each other: the dependency graph describes **who needs to know whose API/type**, while the event diagram describes **who emits the signal and who receives it**. `EVENT_LISTENER` by itself does not mean “the target module must be bootstrapped for the source module to process, as with a component dependency”.

If `InventoryListener` also injects a service from `orders`, the same pair of modules **may** additionally show `USES_COMPONENT`. In that case, do not collapse all relationships into “event only”.

### 4.2. `DEFAULT` does not mean “unimportant”

A module may only reference a public type of another module without requiring a Spring bean from the target module. A `DEFAULT` relationship still matters for coupling and boundary analysis, though it **does not itself indicate a Spring component bootstrap requirement** the way `USES_COMPONENT` does.

## 5. How Does the Module Graph Represent `USES_COMPONENT`?

Consider the illustrative model:

~~~mermaid
flowchart LR
    O["orders"]
    P["payments"]
    I["inventory"]
    C["catalog"]
    O -->|"USES_COMPONENT"| P
    I -->|"EVENT_LISTENER"| O
    O -.->|"DEFAULT"| C
~~~

Here:

- `orders → payments`: **component dependency** from the order service to the payment bean.
- `inventory → orders`: listener depends on orders' event API.
- `orders → catalog`: assumes an ordinary type relationship.

If you need to assess the **extent of direct Spring bean dependencies** between modules, examine only `USES_COMPONENT` edges. If you need to assess **all structural dependencies**, examine the remaining types as well.

### 5.1. Set of questions this edge answers

From `orders --USES_COMPONENT--> payments`, we can ask:

- When extracting `payments` into an independent module/service, which bean API is `orders` injecting?
- When writing an application-module test that boots only `orders`, must beans/stubs from `payments` be provided?
- Which modules could be affected by a change to `payments`'s component API?
- Are too many different modules directly injecting `payments`'s beans?
- Which dependencies should be replaced with events or a more abstract API, **if business requirements allow**?

`USES_COMPONENT` helps *ask questions about coupling*. It does not automatically judge a relationship as good or bad: synchronous calls across modules are valid in many modular monoliths.

## 6. Generating a Diagram Showing Only `USES_COMPONENT` with `Documenter`

Spring Modulith provides `Documenter` to generate module graphs as component diagrams for architectural documentation. The `Documenter.DiagramOptions.withDependencyTypes(DependencyType... types)` API lets you select which dependency types appear in the diagram.

Example of a **JUnit test** generating a module graph solely of component dependencies:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;

class ModuleGraphDocumentationTests {

    @Test
    void documentsComponentDependencies() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        DiagramOptions onlyComponentDependencies = DiagramOptions.defaults()
                .withDependencyTypes(DependencyType.USES_COMPONENT);

        new Documenter(modules)
                .writeModulesAsPlantUml(onlyComponentDependencies);
    }
}
~~~

This is an API for **generating documentation during test/build**, not an API returning runtime traces. With Gradle, compatible test dependencies are required, for example:

~~~gradle
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
~~~

This assumes the application manages Spring Boot and Spring Modulith versions with a compatible BOM or dependency management. `spring-modulith-starter-test` includes documentation support in the release line described in the Spring Modulith Appendix; if a project uses a custom dependency setup, it can depend directly on `spring-modulith-docs` in test scope.

### 6.1. How to read the output

If the full graph has three edges:

~~~text
orders    --USES_COMPONENT--> payments
inventory --EVENT_LISTENER--> orders
orders    --DEFAULT-------> catalog
~~~

then the graph generated with `withDependencyTypes(USES_COMPONENT)` shows only the edge:

~~~text
orders --USES_COMPONENT--> payments
~~~

Modules with no remaining displayed relationships **may be omitted from the diagram** under the default `ElementsWithoutRelationships` option. Thus, “a node/edge disappeared from the filtered diagram” only means **it did not match the filter**, not that the module does not exist or that the system lacks other dependency types.

### 6.2. Two ways of generating diagrams serve two purposes

~~~java
new Documenter(ApplicationModules.of(ShopApplication.class))
        .writeModulesAsPlantUml(); // System-wide diagram, including relationship types by default.

new Documenter(ApplicationModules.of(ShopApplication.class))
        .writeModulesAsPlantUml(
                DiagramOptions.defaults()
                        .withDependencyTypes(DependencyType.USES_COMPONENT)
        ); // Diagram filtered by component dependencies.
~~~

The calls above are **two separate usage options**; when writing to the same output folder with the same filename, the second generation can overwrite the previous diagram. If you want to keep both simultaneously, configure different output filenames via `withTargetFileName(...)` or organize separate runs.

## 7. Reading `USES_COMPONENT` from Spring Modulith Actuator

In addition to test-time generated documentation, Spring Modulith provides **Application Module Actuator** to expose the module structural model while the application is running.

- Typical endpoint: `GET /actuator/modulith`.
- Each module has `dependencies[]` listing **outgoing** dependencies from that module.
- `dependencies[].target` indicates the **technical name** of the target module.
- `dependencies[].types[]` lists the dependency types for the relationship to that target, such as `USES_COMPONENT`.

Illustrative JSON example:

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

**Key observation:** `orders.dependencies[0].target = payments` and `types = ["USES_COMPONENT"]` mean **orders depends on payments via a Spring component**. `payments.dependencies = []` only states **payments has no recorded outgoing module dependencies in this example**, not that payments has no incoming dependencies.

### 7.1. Filtering dependencies that have `USES_COMPONENT`

If you have enabled Modulith Actuator and exposed the appropriate endpoint, you can use `curl` and `jq`:

~~~bash
# List all USES_COMPONENT dependencies in the application module graph.
curl -fsS http://localhost:8080/actuator/modulith \
  | jq -r '
    to_entries[]
    | .key as $source
    | .value.dependencies[]?
    | select(.types | index("USES_COMPONENT"))
    | "\($source) -> \(.target)"
  '
~~~

With the example JSON, output:

~~~text
orders -> payments
~~~

The `.value.dependencies[]?` expression handles modules with no dependencies; `index("USES_COMPONENT")` checks whether an element exists in the `types` array. Because `types` is an **array**, a single relationship can carry both `USES_COMPONENT` and `EVENT_LISTENER`; filtering with `index` still finds it properly.

If you only want outgoing dependencies of `orders`:

~~~bash
curl -fsS http://localhost:8080/actuator/modulith \
  | jq '.orders.dependencies[]? | select(.types | index("USES_COMPONENT"))'
~~~

### 7.2. Why doesn't JSON replace diagrams?

- Actuator is convenient for querying and inspecting a **running build**.
- Documenter is suitable for generating documentation and diagrams **during the build/test pipeline**.
- Both rely on the **application module model**, so data generation paths and module detection configuration between build/test and runtime must stay consistent.

If you customize module detection only in test sources, test-generated diagrams may differ from the model used by Actuator in production. Any customization intended for runtime must be placed in production sources per Spring Modulith guidance.

## 8. How Does `USES_COMPONENT` Relate to Architectural Boundaries?

### 8.1. Public API and private implementation

In the default module organization, a module's root package serves as its API, while subpackages are usually reserved for internals. A good design places shared service beans in the module's API or exposes a public interface via a **named interface**.

Example:

~~~text
com.example.shop
├── orders/
│   └── OrderService.java               (injects PaymentOperations)
└── payments/
    ├── PaymentOperations.java           (public API)
    └── internal/
        └── DefaultPaymentOperations.java (@Service)
~~~

This organization reduces the need for `orders` to know internal implementation classes. **However**, do not assume that injecting this interface always displays a `USES_COMPONENT` edge identically to injecting a concrete `@Service` directly: dependency classification depends on the referenced type and the Modulith version's Spring component detection mechanism. Always **inspect the actual model** to confirm.

### 8.2. Spotting dependencies worth reviewing

A component dependency is a valid signal that warrants attention if:

- A lower-level domain module directly injects a bean from an upper-layer module, inverting the intended dependency direction.
- Two modules inject each other's beans, creating cycle risk and initialization complexity.
- Multiple modules reference internal implementations instead of the target module's public API.
- A module only needs to receive a business notification yet couples tightly to another module's synchronous call API.

Improvement options include placing APIs at the proper boundary, using stable interfaces, splitting responsibilities, or publishing domain events. **Do not mechanically replace every bean call with an event**: flows needing synchronous responses, state validation, or transactions may fit direct calls well.

### 8.3. Verifying with `ApplicationModules.verify()`

A graph containing `USES_COMPONENT` is not an error by default. Check it against module constraints and architecture tests:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test detects boundary violations such as accessing unexposed internal packages or disallowed dependencies. It does not prove each bean call performs well or that every business flow works; those require dedicated tests and observability.

## 9. From Module Graph to Runtime Observability

This learning module also covers **Actuator, event metrics, tracing, and context propagation**. Their roles differ:

| Data source | Question it can answer | What cannot be inferred |
| --- | --- | --- |
| `USES_COMPONENT` in module graph | Which module depends on another module's bean? | Call frequency, latency, specific errors |
| `/actuator/modulith` | How does the running app recognize modules and outgoing dependencies? | Runtime call history |
| Module entry spans / distributed tracing | Which modules did an observed request traverse, and how long did each step take? | All code dependencies never executed |
| Event publication metrics | How many times were event types published per instrumentation? | Whether all listeners succeeded |
| Context propagation | How is trace/observation context propagated across threads and async flows? | Automatic guarantee of valid module boundaries |
| `ApplicationModules.verify()` | Are structural module rules violated? | Outcome and performance of every runtime call |

For example: the graph shows `orders --USES_COMPONENT--> payments`, yet a request trace might **lack** a `payments` span if that code branch did not call the bean, sampling dropped the span, or instrumentation was not enabled. Conversely, calling `payments` many times in one request **does not create multiple edges** on the module graph.

To confirm an actual interaction:

1. Use the graph or `/actuator/modulith` to identify the **code-expected** dependency.
2. Execute a request exercising the code branch under test.
3. Use module entry spans, logs, and metrics to verify the **execution**.
4. If listeners run asynchronously, verify context propagation rather than assuming all spans must share one trace.

## 10. Common Scenarios and How to Check Them

| Scenario | Possible meaning | How to investigate |
| --- | --- | --- |
| `orders → payments` appears as `USES_COMPONENT` | Orders depends on a Spring component from Payments | Look for constructor/field/method injection or how the bean is referenced |
| Filtered diagram omits a module | Module has no `USES_COMPONENT` edges matching the filter | Check the full graph, `DEFAULT`/`EVENT_LISTENER`, and options hiding unlinked nodes |
| Consumer module has `EVENT_LISTENER` but no `USES_COMPONENT` | Has event/type dependency, no component dependency | Inspect listener code and whether it injects beans from another module |
| Bean is injected yet `USES_COMPONENT` is missing | Component/module detection differs, or abstract type/dynamic bean is used | Check version, module detection, API type, and the actual model |
| Actuator and diagram show different dependencies | Different build version or test-only customization | Compare builds, package detection, and production config |
| `USES_COMPONENT` exists but no trace span | Graph describes structure; does not assert runtime calls | Inspect request path, instrumentation, sampling, and exporter |
| Dependency cycle appears in module graph | Design may have bidirectional coupling | Inspect all dependency types, `verify()` checks, and bean wiring |

### 10.1. Do not confuse with Gradle/Maven dependencies

`USES_COMPONENT` describes **two application modules within the same Spring Modulith application**, typically detected from packages/code. It is **not** Gradle/Maven `implementation "group:artifact"` and does not directly mean the project pulled in an external JAR. A codebase can use a single Maven module while having many Spring Modulith application modules.

### 10.2. Do not confuse with Spring bean invocation count

An `orders → payments` edge is detected at the model level whether `placeOrder()` runs once or a million times. For frequency, errors, and latency, you need metrics/tracing with appropriate instrumentation. Do not treat the count of `USES_COMPONENT` edges as a throughput KPI.

## 11. Practice Exercises

### Exercise 1 — Determine relationship direction

Given the snippet:

~~~java
@Service
class CheckoutService {
    CheckoutService(PricingService pricingService) {
        this.pricingService = pricingService;
    }

    private final PricingService pricingService;
}
~~~

Suppose `CheckoutService` belongs to module `checkout`, and `PricingService` is a Spring bean belonging to module `pricing`, recognized across module boundaries. Answer:

1. Which module is the **source**, and which is the **target**?
2. What label does the graph edge carry?
3. If `pricing` does not call `checkout`, can we conclude `pricing → checkout` exists?
4. If no checkout request has run yet, can this edge still be detected?

**Hint:** `checkout --USES_COMPONENT--> pricing`; this is a code/component dependency, independent of whether any request has executed.

### Exercise 2 — Classify edges

Suppose the graph has:

~~~text
checkout  --USES_COMPONENT--> pricing
inventory --EVENT_LISTENER--> checkout
checkout  --DEFAULT--------> catalog
~~~

Build two diagrams: one full diagram and one keeping only `USES_COMPONENT`. Explain why the filtered diagram no longer shows edges involving `inventory` or `catalog`.

### Exercise 3 — Using `Documenter`

In a Spring Boot application using Spring Modulith:

1. Create a test with `ApplicationModules.of(ShopApplication.class)`.
2. Call `new Documenter(modules).writeModulesAsPlantUml(...)`.
3. Add `DiagramOptions.defaults().withDependencyTypes(DependencyType.USES_COMPONENT)`.
4. Compare edges before and after filtering; note which modules are hidden due to having no remaining displayed relationships.
5. Match one edge against an actual constructor injection or bean dependency in code.

### Exercise 4 — Checking via Actuator and traces

When `/actuator/modulith` is exposed:

1. Use `jq` to find module pairs containing `USES_COMPONENT`.
2. Trigger a business operation that traverses one pair from the results.
3. If tracing is configured, inspect the relevant module entry spans.
4. Explain why **a graph edge can exist while a span does not appear**, and why **a span cannot replace the dependency model**.

## 12. Review Questions

1. What requirement between a source module and a target module does `DependencyType.USES_COMPONENT` express?
2. In `orders --USES_COMPONENT--> payments`, which module is the consumer of the bean?
3. Does `USES_COMPONENT` guarantee that a method call was executed?
4. Why can filtering with `withDependencyTypes(USES_COMPONENT)` cause modules to disappear from the diagram?
5. How do `DEFAULT` and `EVENT_LISTENER` differ from `USES_COMPONENT` in the nature of the relationship?
6. When Actuator JSON shows `"types": ["USES_COMPONENT", "EVENT_LISTENER"]`, how should that be interpreted?
7. Which information must be obtained from tracing/metrics instead of the module graph?
8. If a bean in module A depends on a bean in module B, is the architecture necessarily wrong? Why or why not?

## 13. Key Takeaways

**`USES_COMPONENT` = the source module depends on a Spring component of the target module.** It signals that the source module requires an API/component from the target module at the architectural level, commonly seen via dependency injection. In graphs, always read arrows in the **source → target** direction; never confuse it with event emission direction, invocation count, or an individual trace.

When analyzing coupling caused by Spring beans, filter the graph with `DiagramOptions.withDependencyTypes(DependencyType.USES_COMPONENT)` or inspect `dependencies[].types[]` in `/actuator/modulith`. Combine this with module boundary tests and tracing/event metrics when your focus shifts from **detected structure** to **runtime behavior**.

### Official references

- [Spring Modulith Javadoc — `DependencyType`: definition of `USES_COMPONENT`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html).
- [Spring Modulith — Production-ready Features: Application Module Actuator, dependency types, and JSON](https://docs.spring.io/spring-modulith/reference/production-ready.html).
- [Spring Modulith Javadoc — `Documenter.DiagramOptions`: `withDependencyTypes(...)`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.DiagramOptions.html).
- [Spring Modulith — Documenting Application Modules: component diagrams and canvases](https://docs.spring.io/spring-modulith/reference/documentation.html).
- [Spring Modulith — Fundamentals: module API, named interfaces, allowed dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html).
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html).
