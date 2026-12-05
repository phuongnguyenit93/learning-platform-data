# Incoming Dependency and Outgoing Dependency

When analyzing an Application Module, you need to know which modules it depends on and which modules depend on it. These two directions are called **outgoing dependency** and **incoming dependency**. Distinguishing the two directions accurately helps evaluate coupling, determine the impact scope of API changes, and control modular monolith architecture.

In Spring Modulith, a module provides an API (provided interface) and internal implementation. Other modules can use that API via Spring beans, listen to application events, or reference exposed configuration. Conversely, a consuming module has requirements (required interface) toward the modules it uses. This lesson explains both dependency directions from a module's perspective, how to read diagrams, how to inspect dependencies via the model API, and how to verify them with **ApplicationModules.verify()**.

## 1. Distinguishing the two dependency directions

Suppose an e-commerce application has three modules:

- **orders**: manages orders.
- **inventory**: manages inventory.
- **payments**: processes payments.

The **inventory** module calls **orders**'s **OrderManagement** API to confirm an order before reserving stock. The **orders** module calls **payments**'s **PaymentProcessing** API to collect payment.

~~~text
inventory ────────> orders ────────> payments
~~~

In this diagram, arrows represent the **source-code dependency direction**: the module at the tail of the arrow references a contract provided by the module at the head of the arrow.

Therefore:

| Module perspective | Outgoing dependency | Incoming dependency |
|---|---|---|
| **orders** | **payments** | **inventory** |
| **inventory** | **orders** | None in this example |
| **payments** | None in this example | **orders** |

An **outgoing dependency** is a dependency going out from the module under consideration. That module needs another module's API or contract to complete its work.

An **incoming dependency** is a dependency coming into the module under consideration. These are other modules using the API or contracts exposed by the current module.

A module can have both directions at the same time. For example, **orders** provides an API to **inventory**, while also using **payments**'s API.

## 2. Outgoing dependency: what does the module need?

Outgoing dependencies represent the modules that a module needs to reference. Dependencies commonly appear in the following forms:

- A Spring bean in this module injects a bean or interface provided by another module.
- A module registers a listener for an application event published by another module.
- A component uses public configuration or types belonging to another module.

For example, **orders** uses **payments**'s payment contract:

~~~java
package com.acme.shop.payments;

import java.math.BigDecimal;

public interface PaymentProcessing {

    boolean charge(String orderId, BigDecimal amount);
}
~~~

In the **orders** module, an application service uses this contract via constructor injection:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.payments.PaymentProcessing;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final PaymentProcessing paymentProcessing;

    PlaceOrderService(PaymentProcessing paymentProcessing) {
        this.paymentProcessing = paymentProcessing;
    }

    void placeOrder(String orderId, BigDecimal total) {
        paymentProcessing.charge(orderId, total);
    }
}
~~~

From **orders**'s perspective, **payments** is an outgoing dependency. **orders** needs the **PaymentProcessing** contract to complete the place-order use case.

Outgoing dependencies help answer these questions:

- Which modules does this module need to perform its business logic?
- Where might a change in a providing module affect the current module?
- Is the module depending on too many other modules?
- Can a direct dependency be replaced with an application event or a more stable contract?

### Direct dependencies and transitive dependencies

Suppose there is a chain:

~~~text
web ─────> orders ─────> payments ─────> accounting
~~~

If **orders** only references **payments**, then **payments** is a direct outgoing dependency of **orders**. **accounting** is a transitive dependency: **orders** may be indirectly affected by changes there, but that does not mean **orders**'s source code is allowed to import types from **accounting**.

Distinguish the two types:

- **Direct dependency**: the current module directly references types or contracts of another module.
- **Transitive dependency**: another module appears in the dependency chain through one or more intermediate modules.

When designing APIs, prefer depending directly on the contracts the module needs. Do not import types from a transitive module simply because it happens to be on the classpath or is used by an intermediate module.

## 3. Incoming dependency: who is using my module?

Incoming dependencies show the modules consuming the API exposed by the current module. This is a critical perspective when changing or removing an API.

For example:

~~~text
inventory ─────┐
               ├────> orders
shipping ──────┤
               │
reporting ─────┘
~~~

**orders** has three incoming dependencies in this example: **inventory**, **shipping**, and **reporting**. Those modules may call the **OrderManagement** API, read exposed types, or listen to events belonging to **orders**'s contract.

Incoming dependencies help answer:

- Which modules will be affected if an API signature changes?
- Can a public type be modified or removed without breaking any consumer?
- Is the current module becoming a shared hub for too many other modules?
- Can a Named Interface be narrowed or versioned?

The more incoming dependencies a module has, the wider the impact scope of a breaking API change. That does not automatically mean the design is wrong: a foundational module may be used by many modules. However, the providing module must manage stable contracts and adopt an appropriate change strategy.

## 4. Two dependency directions are not two business execution flows

Pay special attention when modules communicate through application events.

Suppose **orders** publishes an **OrderPlaced** event and **inventory** listens to that event:

~~~text
Runtime event flow:
orders ────── OrderPlaced ──────> inventory

Type dependency direction:
inventory ──────────────────────> orders
~~~

The runtime event flow goes from publisher to listener. However, the **inventory** module needs to reference the **OrderPlaced** type owned by **orders**, so in terms of source-code dependencies, **inventory** has an outgoing dependency to **orders**; **orders** has an incoming dependency from **inventory**.

Therefore, do not read arrows in an event flow diagram as arrows in a dependency graph. The two diagrams describe two different perspectives:

- Event flow: who publishes the event and who receives the event.
- Dependency graph: which module's source code requires types or contracts provided by which module.

Events help reduce direct dependencies on implementation services, but consumers still depend on the published event contract. To avoid depending on internal packages, event types should reside in an API package or an appropriate Named Interface.

## 5. Inspecting outgoing dependencies with ApplicationModules

Spring Modulith provides the **ApplicationModules** and **ApplicationModule** models to analyze relationships between modules. Start from the Spring Boot application class:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

Retrieve the module to analyze:

~~~java
var orders = modules.getModuleByName("orders")
    .orElseThrow(() -> new IllegalStateException("Module orders not found"));
~~~

Use **getDirectDependencies(modules)** to get direct outgoing dependencies:

~~~java
var outgoing = orders.getDirectDependencies(modules);

boolean dependsOnPayments = outgoing.containsModuleNamed("payments");
~~~

**ApplicationModuleDependencies** represents the actual dependencies of the current module on other modules. You can iterate over the related modules using **uniqueModules()**:

~~~java
orders.getDirectDependencies(modules)
    .uniqueModules()
    .forEach(module -> System.out.println(module.getDisplayName()));
~~~

If you need to include transitive dependencies as well, use **getAllDependencies(modules)**:

~~~java
var allOutgoing = orders.getAllDependencies(modules);
~~~

When analyzing, distinguish between direct and transitive results. A module appearing in **getAllDependencies()** is not necessarily referenced directly by the current module's source code.

## 6. Finding incoming dependencies from the module model

**ApplicationModule** provides APIs to get outgoing dependencies of that module itself. To find incoming dependencies of a module, you can traverse the entire model and find modules whose direct dependencies contain the target module.

Example of finding modules that directly depend on **orders**:

~~~java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders")
    .orElseThrow();

List<ApplicationModule> incoming = modules.stream()
    .filter(candidate -> !candidate.equals(orders))
    .filter(candidate ->
        candidate.getDirectDependencies(modules).contains(orders))
    .collect(Collectors.toList());

incoming.forEach(module -> System.out.println(module.getDisplayName()));
~~~

This snippet inverts the perspective of the dependency graph: for each candidate module, it checks whether that module's direct outgoing dependencies contain **orders**. If so, the candidate module is an incoming dependent of **orders**.

To find modules that transitively depend on **orders** as well, replace **getDirectDependencies(modules)** with **getAllDependencies(modules)**. When assessing the impact scope of an API change, inspect direct consumers and transitive consumers separately so you do not confuse direct calling relationships with indirect impact.

## 7. allowedDependencies controls outgoing dependencies

**@ApplicationModule(allowedDependencies = ...)** is declared on the consuming module. Because it describes what the current module is allowed to depend on, it is a way to restrict **outgoing dependencies**.

For example, **orders** is only allowed to use the default API of **payments** and the Named Interface **events** of **customers**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "payments",
        "customers :: events"
    }
)
package com.acme.shop.orders;
~~~

If a class in **orders** references a type from **inventory** when **inventory** is not in the allowed list, architectural verification will report a violation.

Several declaration formats:

| Value | Meaning for the declaring module's outgoing dependencies |
|---|---|
| **"payments"** | Allows the default API package of **payments** |
| **"customers :: events"** | Allows the **events** Named Interface of **customers** |
| **"customers :: &#42;"** | Allows all declared Named Interfaces of **customers** |
| **"customers :: &#42;&#42;"** | Allows the default API package and all Named Interfaces of **customers** |

Declaring **allowedDependencies** does not control incoming dependencies of a providing module. The providing module manages its API surface using API packages and Named Interfaces; the consuming module manages its outgoing dependencies using the allowed list.

## 8. Reading both directions when changing an API

Consider the **orders** module, which provides **OrderManagement** to **inventory**, **shipping**, and **reporting**, while depending on **payments**.

~~~text
inventory ──────┐
shipping ───────┼────> orders ─────> payments
reporting ──────┘

Incoming of orders: inventory, shipping, reporting
Outgoing of orders: payments
~~~

If you change the signature of **OrderManagement.placeOrder(…)**, you need to inspect incoming dependencies because modules using this contract may have to be updated. If you change the **PaymentProcessing** interface that **orders** uses, you need to inspect the outgoing dependency and call sites inside **orders**.

| Change | Direction to check first | Reason |
|---|---|---|
| Modify or remove a public API method | Incoming | Consumers calling the method may be affected |
| Modify a type in a Named Interface | Incoming | Modules allowed to use that interface may be referencing the type |
| Change in the API of a module you call | Outgoing | The current module is a consumer of that API |
| Add a new module dependency | Outgoing | Increases the module's requirements and coupling |
| Split a module used in many places | Both | Need to see what the module depends on and who depends on it |

When a module has many incoming dependencies, prefer backward-compatible changes or plan a phased migration for consumers. When a module has many outgoing dependencies, consider whether it is taking on too many responsibilities or can communicate via events or a smaller API.

## 9. Using verify() to protect the dependency graph

Create an architectural test to verify all modules:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Verification covers these key rules:

1. No cycles at the Application Module level; the dependency graph must be directed and acyclic.
2. Modules only access types of other modules through exposed API packages; access to internal packages is rejected under the closed-module rule.
3. If **allowedDependencies** is declared, actual outgoing dependencies must be within the allowed list.

**verify()** checks for architectural violations, but it does not decide on its own whether an API is well-designed or whether incoming dependencies are excessive. Evaluating coupling and change impact still depends on the business model and design goals.

## 10. Dependency analysis process during review

When reviewing a module, proceed in this order:

1. Identify the module under review and the APIs it provides.
2. List direct outgoing dependencies to know which contracts the module requires.
3. List incoming dependents to know which modules use its API.
4. Distinguish direct dependencies from transitive dependencies.
5. Inspect event flows separately from source-code dependency direction.
6. Check outgoing dependencies against **allowedDependencies** if the module declares this list.
7. Run **ApplicationModules.verify()** to detect internal access, disallowed dependencies, and cycles.

A module with clear boundaries usually exposes an intentional set of contracts, keeps its implementation internal, and depends only on necessary APIs. Incoming dependencies indicate the compatibility responsibilities the providing module must care about; outgoing dependencies indicate the requirements the consuming module must manage. Reading both directions helps the team evaluate coupling and the impact of every change in a modular monolith.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): provided interface, required interface, Named Interface, and allowedDependencies.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): rules for verifying the dependency graph.
- [Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html): getDirectDependencies() and getAllDependencies().
- [Javadoc — ApplicationModuleDependencies](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html): how to query modules contained in a dependency set.
