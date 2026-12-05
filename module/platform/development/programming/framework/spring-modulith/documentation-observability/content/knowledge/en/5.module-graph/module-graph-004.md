# Dependencies and Target Module

## 1. Context: Reading an Edge in the Module Graph Correctly

In a Spring Boot application following a **modular monolith** architecture, business packages are organized into **application modules**. Spring Modulith analyzes source code to identify modules, exposed APIs, internal implementations, and dependency relationships between modules. This information can be used to generate module graph documentation and verify architecture. When Actuator integration is enabled, the application can also expose module metadata via the `/actuator/modulith` endpoint.

This lesson belongs to the **Module graph** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module: using Spring Modulith to generate module boundary documentation and observe interactions between parts of a Spring Boot application. The focus here is on two foundational graph concepts:

- **Dependencies:** Relationships indicating which other modules a source module depends on, and in what way.
- **Target module:** The **referenced target** module of a dependency relationship; in Actuator JSON, this is recorded in the `dependencies[].target` field.

Understanding these two concepts accurately helps answer architectural questions:

1. Which module depends on which module, and which way does the **arrow** point?
2. How heavily is a module used by other modules?
3. Is the relationship a Java type reference, Spring bean usage, or event listening?
4. Does a listener handling an event published by another module create a dependency in the same direction as the event flow?
5. Which edges violate module boundaries, create cycles, or deviate from design?
6. While the system is running, how should the module graph be reconciled with **Actuator, event metrics, and tracing**?

After this lesson, learners should be able to read a dependency record, accurately identify **source → target**, reconstruct the graph, distinguish structural relationships from execution flows, and use Spring Modulith to verify desired constraints.

## 2. Mental Model: A Directed Graph

### 2.1. Nodes, edges, source, and target

A **module graph** can be represented as a directed graph `G = (V, E)`:

| Notation | Meaning | Example |
| --- | --- | --- |
| `V` | Set of application modules (nodes/vertices) | `orders`, `inventory`, `payments` |
| `E` | Set of dependency relationships between modules (edges) | `orders → inventory` |
| **Source** | Module at the **originating end** of a dependency | `orders` |
| **Target** | Module at the **referenced end** of a dependency | `inventory` |
| **Type** | Classification of how the dependency was detected | `USES_COMPONENT` |

Writing `A → B` means **A depends on B**. This is an **outgoing** relationship for A and an **incoming** relationship for B.

Do not read it backward as “B depends on A”. Nor should you automatically assume `A → B` means “A sends HTTP requests to B” or “every request runs through B”. Spring Modulith's graph is primarily a **source-code structural dependency graph**, not a network call map or runtime call counter.

Example:

```mermaid
flowchart LR
    O["orders"] -->|"uses Spring bean"| I["inventory"]
    P["payments"] -->|"listens to event"| O
```

Reading step by step:

- `orders → inventory`: the `orders` module requires an API/component belonging to `inventory`.
- `payments → orders`: the `payments` module depends on the event/API type exposed by `orders` in order to register a listener.
- In the diagram above, **there is no edge `orders → payments`**. Even though placing an order triggers payment processing via an event, that does not automatically create a reverse Java dependency from publisher to listener.

### 2.2. Incoming and outgoing dependencies

Two perspectives on the same edge:

| From module | Relationship | Toward target module |
| --- | --- | --- |
| `orders` | **Outgoing**: `orders → inventory` | **Incoming** into `inventory` from `orders` |
| `payments` | **Outgoing**: `payments → orders` | **Incoming** into `orders` from `payments` |

**Outgoing dependencies** help assess what a module needs in order to compile and operate. **Incoming dependencies** help identify which modules use a module's API; this is useful when considering changes to a public contract. Having many modules depend on one module is not enough by itself to conclude a bad design; you must consider the target module's role, API, and stability.

### 2.3. Direct vs. indirect dependencies

Suppose:

```mermaid
flowchart LR
    A["catalog"] --> B["pricing"]
    B --> C["tax"]
```

The graph has two **direct edges**: `catalog → pricing` and `pricing → tax`. Hence an indirect path `catalog ⇒ tax` exists. However, **this does not automatically add a direct edge `catalog → tax`** into Actuator JSON. A dependency record represents a dependency the analyzer detected between two modules, not every module reachable by graph traversal.

Distinguishing direct dependencies from transitive dependencies is especially important when determining blast radius, layering architecture, and avoiding edge count inflation.

## 3. How Does Spring Modulith Identify Application Modules?

### 3.1. Default package boundaries

With the default detection configuration, direct subpackages of the package containing the `@SpringBootApplication` class are typically application module candidates:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── OrderPlaced.java
│   └── internal
│       └── JpaOrderRepository.java
├── inventory
│   ├── InventoryOperations.java
│   └── internal
│       └── JpaStockRepository.java
└── payments
    ├── OrderPaymentListener.java
    └── internal
        └── PaymentGatewayAdapter.java
```

In this example:

- `orders`, `inventory`, and `payments` are three modules.
- Public types placed directly in each module's root package typically belong to the **module API** (unnamed interface).
- The `internal` subpackage holds implementation details and by default **cannot be accessed directly by other modules** when the module is closed.
- `@NamedInterface` can be used to expose additional API groups in subpackages.
- Nested modules and custom detection strategies can make the model differ from the default structure; do not guess identifiers solely from directory names.

Spring Modulith also supports open modules (`Type.OPEN`), allowing certain accesses that a closed module rejects. This feature aids migration from legacy systems, but should not be treated as the default boundary design for every module.

### 3.2. Example creating an edge via a Spring bean dependency

API of the `inventory` module:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface InventoryOperations {
    void reserve(UUID orderId, String sku, int quantity);
}
```

The `orders` module depends on that API:

```java
package com.example.shop.orders;

import java.util.UUID;

import com.example.shop.inventory.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final InventoryOperations inventory;

    public OrderManagement(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public void place(UUID orderId, String sku, int quantity) {
        inventory.reserve(orderId, sku, quantity);
        // Save order, publish event... per actual business logic.
    }
}
```

Because `OrderManagement` in `orders` depends on `InventoryOperations` exposed by `inventory`, Spring Modulith can detect the relationship `orders → inventory` with type `USES_COMPONENT`. This is a **Spring bean dependency**, detected from code structure/injection point; how many times `reserve()` actually runs is a runtime observability question.

The example code only illustrates the inter-module relationship; to run, it requires a Spring bean implementing `InventoryOperations`, order persistence, and appropriate project configuration.

## 4. Reading Dependencies and Target Modules from Actuator JSON

### 4.1. Data source

With `spring-modulith-actuator` (or `spring-modulith-starter-insight`) and Spring Boot Actuator properly configured, the `/actuator/modulith` endpoint exposes the module structure as JSON.

Example local configuration exposing only the endpoints needed for the exercise:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith,metrics"
```

After the application starts on port 8080:

```bash
curl -i http://localhost:8080/actuator
curl -i http://localhost:8080/actuator/modulith
```

Whether an endpoint is actually reachable depends on dependencies, access/exposure settings, port, base path, and security policies. Package/module graph details should not be publicly exposed in production deployments.

### 4.2. An illustrative response

```json
{
  "orders": {
    "displayName": "Orders",
    "basePackage": "com.example.shop.orders",
    "dependencies": [
      {
        "target": "inventory",
        "types": ["DEFAULT", "USES_COMPONENT"]
      }
    ]
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.example.shop.inventory",
    "dependencies": []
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

**This is mock JSON to illustrate how to read it**, not data captured from a real service. Actual fields and arrays depend on source code structure, detected dependency types, and the Spring Modulith version.

### 4.3. Exact meaning of each path

| JSONPath | Meaning |
| --- | --- |
| `$.orders` | Metadata object of the module whose **technical identifier** is `orders` |
| `$.orders.displayName` | Human-readable display name |
| `$.orders.basePackage` | Base package of the module |
| `$.orders.dependencies[]` | **All outgoing dependencies** represented for `orders` |
| `$.orders.dependencies[0].target` | Identifier of the target module: `inventory` |
| `$.orders.dependencies[0].types[]` | Classifications of the `orders → inventory` relationship |
| `$.inventory.dependencies` | Empty array: no outgoing dependencies represented for `inventory` |
| `$.payments.dependencies[0].target` | Target of the `payments → orders` edge |

**Key reading rule:** In this JSON, **the source is not inside the `target` field**. The source is the **enclosing object key** holding the `dependencies` array. Because the record `{"target": "inventory", ...}` sits inside `"orders".dependencies`, the edge is `orders → inventory`.

The top-level keys `orders` and `inventory` are **technical identifiers**, distinct from `displayName`. In the endpoint structure, `target` references a module identifier, **not a URL, bean name, Java class name, database table name, or service name in a tracing system**.

### 4.4. Converting JSON to an edge list

From the illustrative response:

| Source | Target | Types |
| --- | --- | --- |
| `orders` | `inventory` | `DEFAULT`, `USES_COMPONENT` |
| `payments` | `orders` | `EVENT_LISTENER` |

From the table above, you can draw a diagram or perform graph analysis. One way to parse the JSON with `jq`:

```bash
curl -s http://localhost:8080/actuator/modulith \
  | jq -r 'to_entries[] as $module
           | $module.value.dependencies[]?
           | "\($module.key) -> \(.target) [\(.types | join(","))]"'
```

**Expected output on the example JSON**:

```text
orders -> inventory [DEFAULT,USES_COMPONENT]
payments -> orders [EVENT_LISTENER]
```

The `to_entries[]` expression turns module keys into accessible values; `dependencies[]?` skips modules with no dependency elements. In real data, syntax and element order may differ, but the `source → target` meaning remains the same.

### 4.5. One target can have multiple types

The `types` array is not a list of multiple target modules. It is a list of **reasons/types** of dependency between **a single pair of modules**. For example:

```json
{
  "target": "inventory",
  "types": ["DEFAULT", "USES_COMPONENT"]
}
```

This means the same `orders → inventory` relationship was detected in multiple forms, such as both a Java type reference and Spring component usage. Do not draw two separate `inventory` modules, nor add them up into two runtime calls.

If analyzing **how many distinct modules** a source depends on, count distinct targets; if analyzing **kinds of coupling**, examine the `types` set on each edge.

## 5. Distinguishing Dependency Types

Spring Modulith Actuator classifies relationships between application modules into these main types:

| Type | Meaning | Example | What cannot be inferred |
| --- | --- | --- | --- |
| `DEFAULT` | Ordinary Java type reference to another module | Parameter type, field, return type, import used in code | That an actual runtime call occurred |
| `USES_COMPONENT` | Uses a Spring component/bean provided by another module | Constructor injection of `InventoryOperations` | How many times the method was called |
| `EVENT_LISTENER` | Module contains a listener depending on another module's event/API type | `payments` listens to `OrderPlaced` from `orders` | That the listener successfully processed any event |

These types describe **dependencies in the model**, not operational state. Nor does an `EVENT_LISTENER` edge prove an event was ever published; it only indicates the listener code relates to the other module's event.

### 5.1. `DEFAULT`: using an exposed type

For example, the `shipping` module uses the `OrderReference` data type from `orders`:

```java
package com.example.shop.shipping;

import com.example.shop.orders.OrderReference;

public record ShipmentRequest(OrderReference order) {
}
```

This is a Java type dependency from `shipping` to `orders`. It can create a `shipping → orders` edge of type `DEFAULT`, even without any direct Spring bean call.

Referencing a **public API** is normal if permitted by policy. Conversely, `shipping` code referencing `orders.internal.JpaOrderRepository` is a sign of intruding on a closed module's implementation details.

### 5.2. `USES_COMPONENT`: Spring bean dependency

Constructor injection, Spring component parameters, or recognized bean relationships can create a `USES_COMPONENT` dependency. What needs to be checked is **which module owns the bean/API used by the source module**.

In the `OrderManagement(InventoryOperations inventory)` example:

- Source: `orders`.
- Target: `inventory`.
- Type: `USES_COMPONENT`.
- Expected API: `com.example.shop.inventory.InventoryOperations`.

Successful Spring dependency injection does not by itself guarantee proper module boundaries. Java allows importing a `public` type in an `internal` package, yet Spring Modulith may treat that as an architectural violation.

### 5.3. `EVENT_LISTENER`: the most easily misunderstood edge direction

Suppose `orders` publishes an event:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
```

The `payments` module declares a listener:

```java
package com.example.shop.payments;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentOrderListener {

    @EventListener
    public void on(OrderPlaced event) {
        // Initiate payment processing step for the newly created order.
    }
}
```

In the **dependency graph**, `payments` knows about `OrderPlaced` from `orders`. Therefore, the relationship is **`payments → orders`**, which can be classified as `EVENT_LISTENER`.

In the **business flow**, however, data moves the other way: `orders` **publishes** the event, and the listener in `payments` **receives/handles** it.

```mermaid
flowchart TB
    subgraph structure["Source Code Dependency Graph"]
      PS["payments"] -->|"EVENT_LISTENER"| OS["orders"]
    end
    subgraph runtime["Event Processing Flow"]
      OR["orders publishes OrderPlaced"] -. "event delivery" .-> PR["payments handles OrderPlaced"]
    end
```

The two diagrams do not contradict each other: **the first** describes which module references another module's API/event type; **the second** describes an event being published and which listener may be triggered.

This point is especially important when analyzing coupling. Event-driven communication keeps the publisher from importing listeners directly, yet the subscriber can still depend on the publisher's event contract. Event-driven architecture itself does not mean “zero dependencies exist”.

## 6. Analyzing Target Modules Intentionally

### 6.1. Counting incoming and outgoing edges

Given the graph:

```mermaid
flowchart LR
  O["orders"] --> I["inventory"]
  S["shipping"] --> O
  P["payments"] --> O
  R["reporting"] --> O
```

From the diagram:

| Module | Outgoing (target modules it depends on) | Incoming (source modules depending on it) |
| --- | --- | --- |
| `orders` | `inventory` | `shipping`, `payments`, `reporting` |
| `inventory` | *(none)* | `orders` |
| `shipping` | `orders` | *(none)* |
| `payments` | `orders` | *(none)* |
| `reporting` | `orders` | *(none)* |

`orders` has many **incoming edges**, which may indicate many other modules use its public contract. If `orders`'s events/APIs change, impact on those consuming modules must be assessed. However, in-degree/out-degree metrics **do not by themselves determine architectural quality**: a “shared kernel” module or a module providing core contracts may intentionally have many consumers.

### 6.2. A target module is not an external system dependency

For example, if `orders` uses `java.time.Instant` or a third-party library, those types **do not automatically create application module nodes** in Spring Modulith. An edge described in `dependencies[].target` references **a module recognized by Spring Modulith in the application model**, rather than representing every Maven/Gradle dependency, JDBC connection, API gateway, or remote service.

To evaluate dependencies on external infrastructure, combine this with integration diagrams, Spring configuration, tests, and corresponding tracing data; the Actuator module graph alone does not provide the full network topology.

### 6.3. Grouped modules and nested modules

Some systems use **nested application modules**. Depending on the model, the endpoint may include `parent` and `nested` fields. In that case:

- Identify the exact identifier of source/target modules from **top-level keys** and the JSON structure.
- Do not infer that an edge to a parent module is automatically a direct edge to every child module.
- Check access policies specific to nested modules under the current organization.
- Do not substitute `displayName` for the identifier when matching `target`.

Practical rule: use the **technical identifier** as the processing key; use `displayName` for human presentation.

### 6.4. Changing a target can invert the architecture

Suppose the design goal is:

```text
api -> application -> domain
```

If the `domain` module starts depending on `api` to use a controller DTO, the graph acquires a backward edge `domain → api`. Even though the code still compiles, the layered design has been inverted. You need to revisit where DTOs live, public contracts, and how data is mapped between layers.

A directed module graph enables evidence-based discussion: **which module** creates the edge, **which module** is the target, **what dependency type**, and **whether it complies with architectural rules**.

## 7. Verifying Dependencies with Spring Modulith

### 7.1. Obtaining the application module model and calling `verify()`

Spring Modulith provides `ApplicationModules` to build a model from a Spring Boot application class:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifyDependenciesAndBoundaries() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        modules.verify();
    }
}
```

Default checks of `verify()` include:

1. **No dependency cycles** between application modules.
2. **No unauthorized access** to types in internal packages of closed modules.
3. **Only allowed module dependencies**, if the author declared `allowedDependencies`.

The test above detects architectural violations at build/test time rather than relying only on whether the application starts. The `/actuator/modulith` endpoint aids **observation**, whereas `verify()` enforces **architectural rules**.

### 7.2. Dependency cycles are not allowed

Example:

```mermaid
flowchart LR
  A["orders"] --> B["inventory"]
  B --> C["payments"]
  C --> A
```

The chain `orders → inventory → payments → orders` is a **cycle**. During architectural verification, Spring Modulith can report a violation because the graph is no longer a directed acyclic graph (DAG).

Breaking a dependency cycle typically requires adjusting responsibilities and contracts between modules: moving an API/event type to the module with the right responsibility, using a different business coordination pattern, or removing an unnecessary edge. Renaming a module or hiding a line on a diagram does not fix the root cause.

### 7.3. Declaring `allowedDependencies` in the `source → target` direction

You can restrict the `orders` module to depend only on `inventory` via `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

And allow the `payments` module to reference `orders` to listen to `OrderPlaced`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.payments;
```

With these declarations:

- `orders → inventory` is allowed; `orders → payments` will be invalid if an undeclared dependency is introduced.
- `payments → orders` is allowed because the listener depends on the `OrderPlaced` event type.
- The `allowedDependencies` values specify **modules the source is allowed to depend on**, **not** modules allowed to depend **on** the source.
- Other dependencies governed by shared-module policy or outside application module scope may be handled by separate rules; do not interpret this configuration as a runtime firewall.

**Note:** Omitting `allowedDependencies` means **not restricting the target list by this rule**; it does not mean “forbid all dependencies”. Explicitly declaring an empty list is a different case, which must be understood according to your Spring Modulith version's exact rules.

### 7.4. Restricting dependencies to a Named Interface

It is not always wise to let a source module use **every** API of a target module. Suppose `inventory` has a named interface `stock`:

```java
@org.springframework.modulith.NamedInterface("stock")
package com.example.shop.inventory.stock;
```

Then `orders` can restrict its dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory :: stock"
)
package com.example.shop.orders;
```

This means `orders` is only allowed to depend on the API exposed under the `stock` named interface of `inventory` (subject to applicable shared-module policies). This provides **finer-grained control than module-to-module relationships**.

Note the distinction: in `allowedDependencies`, the `module :: namedInterface` syntax controls which API slice may be used; whereas in Actuator JSON, `dependencies[].target` specifies the **target module**. The `target` field does not necessarily display the named interface being used directly.

### 7.5. Keeping internal implementations behind the boundary

Avoid writing:

```java
package com.example.shop.orders;

// Example of an invalid reference across a closed module's boundary:
import com.example.shop.inventory.internal.JpaStockRepository;
```

Java may still allow importing a `public` class, yet `inventory.internal` is not `inventory`'s default exposed API. `verify()` helps catch this kind of coupling. The fix is to expose an appropriate contract in the module API, such as `InventoryOperations`, and depend on that contract instead.

## 8. From Graph to Architectural Documentation and Runtime Observation

### 8.1. Representing the graph when generating documentation

Spring Modulith provides `Documenter` to produce module diagrams and **Application Module Canvases** from the `ApplicationModules` model. These diagrams support reading dependencies at the architectural level, discussing boundaries, and reviewing exposed components.

Example in a test/generator with the appropriate `spring-modulith-docs` dependency:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleGraphDocumentationTests {

    @Test
    void writeModuleGraph() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
```

The purpose is to produce an **architectural snapshot at the analyzed code version**. Connecting lines on the dependency diagram represent structural relationships, not directly call frequency or latency.

When comparing documentation with the Actuator endpoint, verify both come from the **same build version and same module detection configuration**; otherwise, a new/old edge may reflect a version mismatch rather than an analysis bug.

### 8.2. Combining event metrics to observe activity

With the Insight starter and suitable instrumentation, Spring Modulith can publish the `module.events.published` counter to record domain event publications, accompanied by tags such as module identifier or event type.

Example:

```bash
curl http://localhost:8080/actuator/metrics
curl http://localhost:8080/actuator/metrics/module.events.published
```

The counter can only be read when the appropriate meter is registered and events/activities actually occur. A publication counter **does not confirm that listeners in target modules finished successfully**.

If the graph shows `payments → orders` as `EVENT_LISTENER` yet there is no publication metric for `OrderPlaced`, possibilities include: the business flow has not emitted the event, instrumentation is not enabled, the meter has not appeared yet, or query filters are wrong. Do not automatically assume the listener failed.

### 8.3. Combining tracing to observe interactions

Spring Modulith Observability and Micrometer can create spans at instrumented module API entry points. A trace backend can reveal activity such as:

```text
HTTP POST /orders
└── orders.OrderManagement.place
    ├── inventory.InventoryOperations.reserve
    └── [publish OrderPlaced]
        └── payments.PaymentOrderListener.on
```

This is an **observability illustration**, not a guarantee that every Java call or event produces a span. Span presence depends on instrumentation, Spring beans/proxies, sampling, and exporter configuration.

For asynchronous listeners (e.g., `@Async`), the tracing context may require **context propagation** across executors to maintain parent–child trace linkage. If spans are missing or traces split, inspect propagation, sampling, and exporters before concluding code did not run.

In summary:

| Data source | Can answer | Cannot assert from this source alone |
| --- | --- | --- |
| Module graph / `/actuator/modulith` | `source → target` relationships and dependency types | How many times calls ran, how long they took |
| `ApplicationModules.verify()` | Whether relationships satisfy structural constraints | Whether business logic succeeded in practice |
| Event publication metrics | How many times events were published within instrumented scope | Whether listeners handled them successfully |
| Traces | Which steps an instrumented flow passed through and their duration | Complete execution flow if sampled out or uninstrumented |
| Logs / business state | Specific outcome details, errors, or state | Entire module graph without code analysis |

## 9. Practice: Finding Source, Target, and Verifying Architecture

Suppose an online store has three modules: `orders`, `inventory`, `payments`.

**Design goal:** `orders` uses the `inventory` API to reserve stock; `payments` listens to `OrderPlaced` published by `orders`. The design intentionally disallows `orders` from calling `payments` APIs directly.

### Step 1 — Confirm detected modules

Run or prepare a test using `ApplicationModules.of(ShopApplication.class)`. Inspect packages under the root package and relevant customizations. Confirm that all three module identifiers are recognized properly.

### Step 2 — Read the JSON graph

Call `/actuator/modulith` on an appropriate running instance. Locate `orders.dependencies` and `payments.dependencies`:

- Expect a record in `orders.dependencies` with `target = "inventory"`.
- Expect a record in `payments.dependencies` with `target = "orders"`.
- Do not expect an `orders.dependencies` record with `target = "payments"` when the publisher only emits events.

If an unexpected edge appears, trace from **source** to the referenced type/bean/event of **target** in the code rather than guessing from business names.

### Step 3 — Inspect dependency types

For `orders → inventory`, verify the record contains `USES_COMPONENT` if `OrderManagement` is injected with an `InventoryOperations`. For `payments → orders`, verify the `EVENT_LISTENER` type matches how the listener is detected.

If a pair has multiple `types`, keep them on the **same edge** and analyze each coupling kind.

### Step 4 — Add an `allowedDependencies` policy

In the `orders` package, set `allowedDependencies = "inventory"`. In `payments`, set `allowedDependencies = "orders"`. Execute the `ApplicationModules.verify()` test.

Expected outcome: no dependency cycles, no unauthorized references to internal packages, and no targets outside the allowed list.

### Step 5 — Introduce a controlled violation (on an experimental branch)

To understand how verification works, imagine someone replaces `InventoryOperations` with a direct reference to `inventory.internal.JpaStockRepository`. The structural test should catch access to internal APIs if the module is closed; the fix is to return to the exposed API. Similarly, if `orders` imports `payments.PaymentManagement`, `allowedDependencies = "inventory"` will disallow the `orders → payments` edge.

There is no need to intentionally break production source code to practice: simulate it in a sandbox project.

### Step 6 — Reconcile with runtime observability

Publish an actual `OrderPlaced` event. Check:

- Whether the event publication counter increments.
- Whether traces show instrumented entries into modules.
- If the event is handled asynchronously, whether trace correlation continues.
- If processing fails, whether business state/logs are consistent with the signals above.

Thus, the module graph proves **code dependency points**, while metrics/traces help **observe runtime activity** at those coordination points.

### Step 7 — Record with a checklist table

| Verification item | Evidence | Expected outcome |
| --- | --- | --- |
| Modules recognized | `/actuator/modulith` JSON | Contains `orders`, `inventory`, `payments` |
| `source → target` direction | `dependencies[].target` per module | `orders → inventory`, `payments → orders` |
| Coupling classification | `dependencies[].types[]` | Beans and listeners reflect design |
| No dependency cycles | `ApplicationModules.verify()` | PASS |
| No unauthorized internals access | `ApplicationModules.verify()` | PASS |
| Target module policy respected | `allowedDependencies` + `verify()` | PASS |
| Event published | `module.events.published` metric | Data present when actually published |
| Cross-module traces | Trace backend | Appropriate spans when instrumentation/exporter work |

## 10. Common Misunderstandings and How to Handle Them

| Misunderstanding | Accurate interpretation |
| --- | --- |
| “`target` is the calling module” | `target` is the **depended-on module**; the source module is the outer key holding `dependencies` |
| “`orders → inventory` means inventory calls orders” | The arrow runs from **source** to **the module the source depends on** |
| “Events from orders to payments must create `orders → payments`” | When a listener imports `OrderPlaced` from orders, **payments → orders** can be an `EVENT_LISTENER` dependency |
| “Two `types` mean two target modules” | These are multiple **relationship types** for the same source–target pair |
| “No incoming edge means the module is unused at runtime” | Structural graphs do not reflect every call/event that occurred or external actors outside the model |
| “`displayName` is used as `target`” | `target` references the module's **technical identifier** |
| “Importing any `public` class is valid” | Check whether the class belongs to the exposed API or an internal package and whether it is in `allowedDependencies` |
| “An edge in the graph = HTTP request” | Application module relationships are primarily code coupling; network communication is not implied |
| “`verify()` passing means runtime is safe and fast” | `verify()` checks architecture; performance, business bugs, and tracing require dedicated observability tools |
| “A publication metric means the listener completed” | The publication counter only confirms recording the **publishing** of an event |

## 11. Self-Check Questions

1. In the JSON `{"orders":{"dependencies":[{"target":"inventory","types":["USES_COMPONENT"]}]}}`, which module is the source and which is the target?
2. If `payments` listens to `OrderPlaced` from `orders`, why can the dependency graph contain `payments → orders` even though the event is emitted by `orders`?
3. How do `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` differ?
4. Does one record with two `types` create two target modules? How should incoming/outgoing counts be calculated?
5. Why can referencing a type in `inventory.internal` cause `verify()` to fail even though Java still compiles?
6. Which edge direction does `@ApplicationModule(allowedDependencies = "inventory")` written in the `orders` module restrict?
7. If you want to use only the `stock` API of the `inventory` module, what is the named interface syntax in `allowedDependencies`?
8. Why does the indirect path `catalog ⇒ tax` not automatically become a direct dependency record?
9. To confirm a listener finished processing successfully, why are the module graph JSON and event publication counter insufficient?
10. When traces are missing across `@Async`, which mechanism must be checked to propagate context?

## 12. Official References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application modules, APIs, internal packages, nested modules, named interfaces, and `allowedDependencies`.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): JSON schema of `/actuator/modulith`; `dependencies[].target`; `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`; event metrics/traces.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): cycle constraints, API boundaries, and allowed dependencies.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): `Documenter` and module diagrams.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint access conditions, exposure, and security.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation and context propagation.

> **Remember:** A dependency record answers **“which target module does a source module depend on, and in what way?”**. In Actuator JSON, **source** is the module key holding `dependencies[]`, **target** is `dependencies[].target`, and `types[]` describes the form of coupling. Reading edge direction accurately is the prerequisite for verifying boundaries with Spring Modulith, generating module graph documentation, and reconciling with metrics/traces at runtime.
