# Dependency Type `DEFAULT`

## 1. The Role of `DEFAULT` in the Module Graph

In the **Module graph** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** learning module, we explore how Spring Modulith describes **dependency relationships between application modules** in a Spring Boot application. The goal is to use architectural diagrams and metadata to verify module boundaries, then reconcile them with Actuator, event metrics, and tracing while the system is running.

Suppose an e-commerce system is divided into `order`, `billing`, and `inventory` modules. The `order` module exposes a data type representing an order identifier. The `billing` module uses that type in its invoice model. Even though the two modules **do not call each other's Spring beans**, there is still a source-code-level dependency between them. Spring Modulith can report this relationship as **`DEFAULT`**.

According to the Modulith Actuator documentation, `DEFAULT` means a **simple type dependency**: one module references a Java type belonging to another module, without being classified as a specialized Spring bean or event listener relationship. This is a **static dependency** type in the architecture.

After this lesson, you will be able to:

1. Identify `DEFAULT` in Modulith Actuator's `dependencies[].types[]`.
2. Distinguish `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` using Java code examples.
3. Determine the **dependency direction** on a module graph and evaluate whether that dependency fits the module API.
4. Use `ApplicationModules.verify()`, `@ApplicationModule`, and named interfaces to control dependencies.
5. Understand the limitations of `DEFAULT` when observing traces, metrics, and runtime processing flows.

## 2. How Does One Application Module Depend on Another Module's Type?

In a Spring Modulith application, an application module is a logical functional slice within the Spring Boot application. Under the default detection strategy, direct packages underneath the application's root package can be recognized as modules.

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderId.java                 # Public API of order
│   ├── OrderOperations.java         # Bean API (if needed)
│   └── internal
│       └── OrderRepository.java     # Internal details
├── billing
│   ├── InvoiceDraft.java            # References OrderId
│   └── internal
│       └── InvoicePersistence.java
└── inventory
    └── InventoryOperations.java
```

In this structure:

- `order` is the module that **owns** the `OrderId` type.
- `billing` is the module that **references** that type.
- `order.internal` is internal implementation; other modules should not depend directly on classes here.
- Splitting into modules establishes **logical boundaries**; all three can still run inside one JVM.

### Example 1 — Referencing a data type only

The `order` module declares a public API type:

```java
// src/main/java/com/acme/shop/order/OrderId.java
package com.acme.shop.order;

import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        if (value == null) {
            throw new IllegalArgumentException("Order ID must not be null");
        }
    }
}
```

The `billing` module uses `OrderId` as a data field in a draft invoice:

```java
// src/main/java/com/acme/shop/billing/InvoiceDraft.java
package com.acme.shop.billing;

import com.acme.shop.order.OrderId;
import java.math.BigDecimal;

public record InvoiceDraft(
        OrderId orderId,
        BigDecimal amount
) {
}
```

The line `import com.acme.shop.order.OrderId;` and the field type `OrderId orderId` express a **data type link** from `billing` to `order`. `InvoiceDraft` does not inject `OrderOperations`, does not call methods on any Spring bean in `order`, and does not register a listener for `order` events.

Therefore, in an ideal model with only the references above, Modulith Actuator can report the following edge:

```mermaid
flowchart LR
    Billing["billing<br/>InvoiceDraft"] -->|"DEFAULT: references OrderId"| Order["order<br/>OrderId"]
    Inventory["inventory"] 
```

**The arrow direction is `billing → order`.** The module containing the referencing code is the **source**; the module owning the referenced type is the **target**. The arrow direction does not describe which module sends data to which module at runtime.

If later all references to `OrderId` are removed from `billing` and no other types or components from `order` are used, this dependency may disappear from the graph when the module model is rebuilt.

### Forms of references that can create a data type dependency

Not only `import` statements create dependencies. Architecturally, what matters is that **Java code in one module references a type defined in another module**, such as:

| Reference form | Example in `billing` | Meaning |
| --- | --- | --- |
| Field type | `private OrderId orderId;` | Data structure depends on `order`'s type |
| Method parameter | `createInvoice(OrderId id)` | Method contract uses `order`'s API |
| Return type | `OrderId getSourceOrderId()` | API/implementation returns a type owned by `order` |
| Record component | `record InvoiceDraft(OrderId id) {}` | Record has a component belonging to another module |
| Instantiation | `new OrderId(uuid)` | Code directly calls a constructor of the target module's type |
| Generic type argument | `List<OrderId>` | Type contract references `OrderId` |

These are **Java coupling patterns worth watching during analysis**, not a guarantee that every way of writing them in every position or every Spring Modulith version will appear as exactly one `DEFAULT` edge. Results depend on bytecode analysis scope and how Modulith classifies relationships. For example, Spring bean or entity references may be recognized specifically.

## 3. Reading `DEFAULT` on Modulith Actuator

Spring Modulith provides the `/actuator/modulith` endpoint to expose metadata about modules and dependencies. When the application includes Spring Boot Actuator and Modulith Actuator, this endpoint must be exposed over HTTP via appropriate management configuration.

Example configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,modulith"
```

To register the endpoint, you can use the `spring-modulith-actuator` and `spring-boot-starter-actuator` dependencies, or `spring-modulith-starter-insight` if the project also needs observability support. Choose compatible versions of Spring Boot and Spring Modulith.

Checking when running locally:

```bash
curl -i http://localhost:8080/actuator/modulith
```

A **condensed, illustrative** JSON example for the `order`, `billing`, and `inventory` modules:

```json
{
  "order": {
    "displayName": "Order",
    "basePackage": "com.acme.shop.order",
    "dependencies": []
  },
  "billing": {
    "displayName": "Billing",
    "basePackage": "com.acme.shop.billing",
    "dependencies": [
      {
        "target": "order",
        "types": ["DEFAULT"]
      }
    ]
  },
  "inventory": {
    "displayName": "Inventory",
    "basePackage": "com.acme.shop.inventory",
    "dependencies": []
  }
}
```

How to read it accurately:

| JSON part | How to interpret |
| --- | --- |
| `$.billing` | Source node, the `billing` module |
| `$.billing.dependencies[]` | List of **outgoing** dependencies from `billing` |
| `$.billing.dependencies[0].target` | Target is the `order` module |
| `$.billing.dependencies[0].types[0]` | Relationship type is `DEFAULT` |
| `$.order.dependencies: []` | This example has no **outgoing** dependencies from `order`; it does not mean no module depends on `order` |

The `types` field is an **array** because a single pair of modules can have multiple kinds of relationships. For example, the same `billing → order` pair might involve both a data type reference and a Spring bean call; depending on detected references, `types[]` can hold more than one value. Do not assume each pair of modules has only one dependency type.

> **Important note:** `DEFAULT` does not mean “Spring Modulith allows access by default”, “no dependency”, or “default runtime call”. It is a **classification label for type-reference relationships**.

## 4. Distinguishing `DEFAULT` from `USES_COMPONENT` and `EVENT_LISTENER`

Spring Modulith uses different labels to express **the kind of interaction inferred from code**. In the Modulith Actuator documentation, three common labels are:

| Type | Nature | Example | What CANNOT be inferred directly |
| --- | --- | --- | --- |
| **`DEFAULT`** | Ordinary Java data-type dependency | `billing.InvoiceDraft` has field `order.OrderId` | Does not prove `order`'s Spring bean was called |
| **`USES_COMPONENT`** | Dependency on a Spring component/bean provided by another module | `billing` injects `order.OrderOperations` | Does not tell call count, latency, or runtime errors |
| **`EVENT_LISTENER`** | Module registers a listener for an event exposed by another module | `billing` listens to `order.OrderCompleted` | Does not prove the event was published or handled successfully |

Spring Modulith's `DependencyType` API also has the `ENTITY` constant for entity references in supported versions. When inspecting `/actuator/modulith` in practice, rely on the **schema of your current version**, and avoid interpreting all `types[]` values under the assumption that only three values exist.

### Example 2 — When a dependency becomes `USES_COMPONENT`

Suppose the `order` module exposes a Spring bean:

```java
// com/acme/shop/order/OrderOperations.java
package com.acme.shop.order;

import org.springframework.stereotype.Service;

@Service
public class OrderOperations {

    public boolean exists(OrderId id) {
        // Illustrative: order lookup logic lives in the order module.
        return true;
    }
}
```

A Spring component in `billing` injects this bean:

```java
// com/acme/shop/billing/BillingService.java
package com.acme.shop.billing;

import com.acme.shop.order.OrderId;
import com.acme.shop.order.OrderOperations;
import org.springframework.stereotype.Service;

@Service
public class BillingService {

    private final OrderOperations orders;

    public BillingService(OrderOperations orders) {
        this.orders = orders;
    }

    public boolean mayBill(OrderId orderId) {
        return orders.exists(orderId);
    }
}
```

Here `billing` does not merely reference `OrderId`; it also **requires a Spring bean from `order`** to operate. The relationship is classified as `USES_COMPONENT` for that Spring component dependency. When multiple reference kinds are used simultaneously, `types[]` may show multiple aggregated edge types.

**Do not misunderstand:** `USES_COMPONENT` comes from component relationships and dependency injection in code, not actual call counts recorded in traces. A bean can be injected yet have none of its methods called during a particular request.

### Example 3 — When a dependency is `EVENT_LISTENER`

The `order` module defines a public event:

```java
// com/acme/shop/order/OrderCompleted.java
package com.acme.shop.order;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
```

The `billing` module registers a listener:

```java
// com/acme/shop/billing/InvoiceEventHandler.java
package com.acme.shop.billing;

import com.acme.shop.order.OrderCompleted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceEventHandler {

    @EventListener
    public void on(OrderCompleted event) {
        // Receive the event and create an invoice.
    }
}
```

Then `billing` **depends on the event type** exposed by `order`, and Modulith can recognize the specialized `EVENT_LISTENER` relationship. In the module graph, the dependency direction is still:

```mermaid
flowchart LR
    Billing["billing<br/>InvoiceEventHandler"] -->|"EVENT_LISTENER"| Order["order<br/>OrderCompleted"]
    Order -.->|"event emitted at runtime"| Billing
```

**Direction warning:** The solid line `billing → order` is a **static** dependency because the listener in billing knows about the event type in order. The dashed line `order → billing` illustrates the **runtime event delivery** direction. These two directions answer two different questions.

### A combined graph

Suppose `reporting` needs the `OrderId` type; `billing` injects `OrderOperations`; `shipping` listens to `OrderCompleted`:

```mermaid
flowchart TB
    Reporting["reporting"] -->|"DEFAULT"| Order["order"]
    Billing["billing"] -->|"USES_COMPONENT"| Order
    Shipping["shipping"] -->|"EVENT_LISTENER"| Order
```

A module having many incoming dependencies is not necessarily a bad design. However, it can be a **sign of a central module** whose API stability and cross-module coupling trends deserve closer inspection.

## 5. Does `DEFAULT` Violate Module Boundaries?

**Not automatically.** A `DEFAULT` relationship to another module's **public API** can be a valid design. What must be evaluated is **where the referenced type lives**, and whether that dependency belongs to the allowed dependency set.

### Valid: referencing an API type

```java
// billing/InvoiceDraft.java
import com.acme.shop.order.OrderId;

record InvoiceDraft(OrderId sourceOrderId) {}
```

`OrderId` is placed in the `com.acme.shop.order` root package, part of the `order` module's default API. With standard module configuration and no policy forbidding `billing → order`, this is a valid dependency.

### Problematic: referencing internal implementation

```java
// billing/internal/BillingRepository.java
import com.acme.shop.order.internal.OrderJpaEntity;

class BillingRepository {
    private OrderJpaEntity persistedOrder;
}
```

Even though Java permits the import because the class is declared `public`, Spring Modulith can treat this as a **boundary violation** if `order.internal` is not exposed as an API/named interface. The reported dependency type does not make internal access valid.

To avoid internal dependencies, you can:

1. Expose a value object/DTO or data-reading API in `order`'s API package.
2. Expose an explicit named interface when a group of types in a subpackage truly needs to be provided.
3. Design an event carrying appropriate data if the requirement is asynchronous and does not need direct querying.

Do not move entire JPA entities into the public API just to “silence” a boundary error; doing so tightly couples other modules to `order`'s persistence model.

## 6. Verifying Dependencies with `ApplicationModules`

In a project with `spring-modulith-starter-test`, create an architecture test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesFollowDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the module rules supported by Spring Modulith, including avoiding dependency cycles, disallowing access to internal parts of other modules, and respecting declared allowed dependencies. It inspects **code structure**; there is no need to mock requests or run HTTP endpoints.

### Restricting dependencies per agreed architecture

For example, the `billing` module is only allowed to depend on the `order` module:

```java
// src/main/java/com/acme/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package com.acme.shop.billing;
```

When running tests, a dependency from `billing` to any disallowed module can cause verification to fail. Even if an edge is labeled `DEFAULT`, exceeding the `allowedDependencies` policy is still an architectural error.

### Named interface for a group of types to expose

If you want to place `OrderId` and DTOs inside `order.api`, do not assume every subpackage is public by default. You can declare:

```java
// src/main/java/com/acme/shop/order/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.order.api;
```

Then the `billing` module can restrict its reference:

```java
// src/main/java/com/acme/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::api"
)
package com.acme.shop.billing;
```

With this configuration, `billing` is allowed to reference the `order::api` group, while other parts of `order` are not automatically permitted. This establishes an **intentional contract** for `DEFAULT` dependencies.

**Note:** If using `order::api` to restrict dependencies, the example in section 2 must move `OrderId` from the root package into `order.api` and update imports accordingly. These are **two different API organization patterns**, and should not be mixed without adjusting the code.

## 7. Relationship Between `DEFAULT`, Graph Documentation, and Observability

A system can have a `DEFAULT` edge `billing → order` even when no request makes a `billing` → `order` call. To avoid misinterpretation, distinguish:

| Question | What to use | Can `DEFAULT` answer it? |
| --- | --- | --- |
| Does `billing` reference a type from `order`? | Module graph / `/actuator/modulith` | **Yes** |
| Does that reference lie within allowed APIs? | `ApplicationModules.verify()` and module rules | **Does not answer on its own** |
| Does `billing` call an `order` Spring bean? | `USES_COMPONENT` in graph; inspect code | **No** |
| Which modules did a request call through? | Module entry spans / Micrometer Tracing | **No** |
| How many times was an event published? | Event metrics, e.g., `module.events.published` | **No** |
| Did the listener process successfully? | Event publication registry / logs / processing metrics | **No** |
| Did the trace split when switching to async? | Tracing and context propagation | **No** |

Dependency graphs and traces serve complementary purposes:

```mermaid
flowchart TB
    Code["Source code / bytecode"]
    Code --> Model["ApplicationModules / module graph"]
    Model --> Default["DEFAULT<br/>type dependency"]
    Model --> Verify["verify()<br/>architectural constraints"]
    App["Running application"] --> Trace["Module entry spans / traces"]
    App --> Metrics["Event metrics / processing state"]
    Default -.->|"reconcile with"| Trace
```

If the `billing` module only stores `OrderId` in a record, there is **no reason** to expect a “billing calls order” span by default. Only if `billing` later injects `OrderOperations` can runtime execution pass through `order`'s module entry point and be recorded by instrumentation. Even when a call happens, traces still depend on tracing configuration, sampling, proxies, and the actual execution path.

## 8. Diagnosing Unexpected `DEFAULT` Edges in the Graph

### Scenario A — One module depends on another without calling a service

**Symptom:** `reporting → order` appears as `DEFAULT`, yet no HTTP request or Spring bean injection exists between the two modules.

**How to read it:** `reporting` likely uses `OrderId`, `OrderSummary`, or a data type owned by `order` in a field, parameter, or method signature. Check imports and type references; there is no need to immediately look for a runtime call.

### Scenario B — `DEFAULT` leads to a `verify()` failure

**Symptom:** `ApplicationModules.verify()` reports an invalid dependency even though the code compiles.

**How to read it:** Check whether the package owning the type is a root API, named interface, or internal. Check `allowedDependencies` on the source module. If the dependency is needed functionally, expose an explicit contract; otherwise, reduce coupling using a dedicated data model or an appropriate event.

### Scenario C — The same target module has multiple `types`

**Symptom:** More than one label appears in `dependencies[].types[]`.

**How to read it:** A source module can depend on the same target through multiple mechanisms: type references, Spring beans, and event listeners. Do not treat this as a JSON bug. Examine each type to properly gauge the degree of coupling.

### Scenario D — Module graph has an edge, tracing has no span

**Symptom:** The graph shows `DEFAULT`, yet the transaction trace does not show the target module.

**How to read it:** A static type relationship **does not force runtime calls into the target module**. This is normal when only DTOs, value objects, or API signatures are used. If a Spring bean call is also present, inspect instrumentation and sampling for that specific flow.

### Scenario E — Source code changed, yet the Actuator graph stays stale

**Symptom:** You edited imports, yet the endpoint still returns the old dependency.

**How to read it:** Check whether you built and restarted the **right application version**, whether you are hitting the wrong port/environment, and whether references remain elsewhere. Actuator describes the module model of the currently running application, and does not auto-update from uncompiled edits in your IDE.

## 9. Practice Exercise: Identifying and Controlling `DEFAULT`

Suppose a system has:

- `catalog` exposes `ProductId` at `com.acme.shop.catalog.ProductId`.
- `cart` has record `CartLine(ProductId productId, int quantity)`.
- `checkout` injects the `CatalogService` bean to retrieve product details.
- `recommendation` listens to `ProductPublished` emitted by `catalog`.

### Tasks

1. Draw the dependency directions from `cart`, `checkout`, and `recommendation` to `catalog`.
2. Identify the expected relationship type for each case.
3. Add `@ApplicationModule(allowedDependencies = "catalog")` to the `cart` module and predict what `verify()` will do if `cart` also references `pricing.DiscountCode`.
4. Propose how to place `ProductId` in a `catalog::api` named interface if you do not want to use the root package as the API.
5. Explain why the count of `DEFAULT` edges cannot serve as a system load or latency metric.

### Suggested solution

```mermaid
flowchart LR
    Cart["cart"] -->|"DEFAULT: ProductId"| Catalog["catalog"]
    Checkout["checkout"] -->|"USES_COMPONENT: CatalogService"| Catalog
    Recommendation["recommendation"] -->|"EVENT_LISTENER: ProductPublished"| Catalog
```

- `cart → catalog` is expected to be `DEFAULT` if only the `ProductId` value object is used.
- `checkout → catalog` has `USES_COMPONENT` due to injecting `CatalogService`.
- `recommendation → catalog` has `EVENT_LISTENER` because the listener depends on `catalog`'s event type.
- If `cart` is only allowed to depend on `catalog`, referencing `pricing.DiscountCode` may cause `verify()` to report an allowed-dependencies violation.
- Placing the type in `catalog.api`, declaring `@NamedInterface("api")`, and restricting `allowedDependencies = "catalog::api"` is one way to expose an explicit contract.
- A module graph represents **static** relationships. To measure load and execution time, collect metrics/traces at appropriate instrumentation points.

## 10. Takeaways and Pitfalls to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| “`DEFAULT` means no dependency.” | **False.** It is a dependency type: an ordinary Java data-type reference. |
| “`DEFAULT` is a default service call.” | **False.** Calls to Spring beans are represented by the specialized `USES_COMPONENT` relationship when detected. |
| “Having `DEFAULT` means a span must appear in traces.” | **False.** Runtime tracing is not equivalent to a static dependency. |
| “`DEFAULT` is always a design flaw.” | **False.** Using public API types is valid when module rules are not violated. |
| “Java compiling is enough to allow the dependency.” | **False.** Spring Modulith checks API boundaries, dependency cycles, and `allowedDependencies` policies. |
| “The arrow direction is the direction events travel.” | **False.** The module graph shows code dependency direction; runtime event direction can be the opposite. |

Thus, **`DEFAULT` indicates that a module uses a data type owned by another module**. Use it to spot coupling, evaluate API stability, and clarify module boundaries. When assessing runtime operations, combine Modulith Actuator, module spans, event metrics, and context propagation according to the specific question being asked; never infer runtime behavior solely from a static dependency label.

## References

1. [Spring Modulith – Production-ready Features, Application Module Actuator](https://docs.spring.io/spring-modulith/reference/production-ready.html): definition of `DEFAULT` as *simple type dependency*, `dependencies[].types[]` format.
2. [Spring Modulith – DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html): constants `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER`, `ENTITY`.
3. [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module API/internal, named interfaces, `allowedDependencies`.
4. [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and verification rules.
