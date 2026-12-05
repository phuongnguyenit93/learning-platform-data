# Named Interface and Public Module API

In a Spring Modulith application, **a `public` Java type is not necessarily a public API of an application module**. This matters especially when business contracts, DTOs, or events are placed in sub-packages such as `orders.events`, `catalog.api`, or `payments.spi`. If those packages remain internal while another module imports them directly, architectural verification can fail even though the Java code compiles cleanly.

A **named interface** allows a module to **intentionally expose a group of types in a sub-package**, while keeping other implementation packages internal. This mechanism lets modules share only the contracts they need, build controllable dependencies, and use `ApplicationModules.verify()` as a CI quality gate.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Accurately distinguishing the default API, named interfaces, and internal parts lays the groundwork for architectural testing, `@ApplicationModuleTest`, and event, database, and integration testing without leaking implementation classes across modules.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Java's `public` modifier from **an application module's public API**.
2. Explain the default API at the **base package** and why sub-packages are treated as internal.
3. Declare `@NamedInterface` in `package-info.java` to expose a contract in a sub-package.
4. Use the `<module> :: <interface>` syntax in `@ApplicationModule(allowedDependencies = ...)` to restrict a calling module's dependency rights.
5. Design event contracts and synchronous interfaces without exposing JPA repositories or internal implementations.
6. Place an `ApplicationModules.of(...).verify()` test in CI, combined with behavior testing via `@ApplicationModuleTest`.

## 2. Public in Java Differs from Public API in Spring Modulith

Suppose we have the following classes:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderOperations.java
│   ├── OrderId.java
│   ├── events
│   │   └── OrderPlaced.java
│   ├── api
│   │   └── OrderSummary.java
│   └── internal
│       ├── DefaultOrderOperations.java
│       └── OrderRepository.java
└── notifications
    ├── NotificationOperations.java
    └── internal
        └── OrderNotificationListener.java
```

Under default module detection, `orders` and `notifications` are two application modules because they are direct sub-packages under the application package `com.acme.shop`. The packages `orders.events`, `orders.api`, and `orders.internal` still belong to **the same `orders` module**.

Without named interfaces and with modules in default closed mode:

| Java Type | Package | Can Java Import from Another Package When `public`? | Default Public API of `orders`? |
| --- | --- | --- | --- |
| `OrderOperations` | `com.acme.shop.orders` | Yes | **Yes** |
| `OrderId` | `com.acme.shop.orders` | Yes | **Yes** |
| `OrderPlaced` | `com.acme.shop.orders.events` | Yes | **Not yet** |
| `OrderSummary` | `com.acme.shop.orders.api` | Yes | **Not yet** |
| `OrderRepository` | `com.acme.shop.orders.internal` | Yes | **No** |

This difference exists because the two rule sets address two different concerns:

- **Java access modifier**: `public` indicates the type can be referenced through Java's access control mechanism.
- **Spring Modulith module boundary**: determines whether that type belongs to **the contract that the module permits other modules to depend on**.

There is no special Java keyword named "module internal" for Spring Modulith. Under the closed module model, this boundary is **checked at the architectural level**, for example using `ApplicationModules.verify()`. Consequently, code referencing an internal class may still compile yet fail architectural tests.

### Default Rule: The Base Package Provides the API

For example, contracts used across modules can be placed directly in the `orders` base package:

```java
// com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId placeOrder(String customerId, String sku);
}
```

```java
// com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

These two `public` types belong to the default API. Meanwhile, data-handling classes in `orders.internal` remain implementation details, even if they might need `public` due to access rules between different internal Java packages.

**Note:** Java packages `orders` and `orders.internal` are two distinct packages. A type without the `public` modifier in `orders` cannot be arbitrarily accessed from `orders.internal` under Java rules, even though both belong to the `orders` application module.

## 3. What Problem Does Named Interface Solve?

Sometimes placing **every** contract into the base package makes that package overly crowded: synchronous services, events, extension points, reporting DTOs, and so on. We can organize APIs by group:

```text
com.acme.shop.orders
├── OrderOperations.java                  # Default public API
├── OrderId.java                          # Default public API
├── events
│   ├── package-info.java                 # @NamedInterface("events")
│   └── OrderPlaced.java                  # Event API
├── spi
│   ├── package-info.java                 # @NamedInterface("spi")
│   └── OrderValidationPolicy.java        # Intentional extension point
└── internal
    ├── DefaultOrderOperations.java       # Internal implementation
    └── OrderRepository.java              # Internal data
```

To Spring Modulith, the `orders` module can provide:

- **Default API** in the `orders` base package.
- **Named interface `events`** in package `orders.events`, exposing valid event types.
- **Named interface `spi`** in package `orders.spi`, exposing extension contracts.
- **Internal part** in `orders.internal`, closed to other modules.

```mermaid
flowchart LR
    subgraph O["Application module orders"]
        D["Default API<br/>orders.OrderOperations<br/>orders.OrderId"]
        E["Named interface: events<br/>orders.events.OrderPlaced"]
        S["Named interface: spi<br/>orders.spi.OrderValidationPolicy"]
        I["Internal<br/>orders.internal.*"]
    end
    N["notifications"] -->|"Uses events"| E
    C["checkout"] -->|"Uses default API"| D
    P["validation adapter"] -->|"Uses spi (if allowed)"| S
```

The `events` and `spi` regions are **interfaces provided by the `orders` module**, not two new application modules. Ownership of event or SPI types remains with `orders`, and in the dependency graph any module using them still has an edge pointing to `orders`.

### Why Are Package Names Like `api` or `events` Not Enough?

Spring Modulith does not infer exposure rights solely from names such as `api`, `events`, `dto`, or `spi`. Those are ordinary package names. To expose a group of types in a sub-package, you must **explicitly declare** a named interface using the annotation recognized by Spring Modulith.

This prevents accidentally turning a group of implementation classes into an API just because a developer named a folder out of habit.

## 4. Declaring @NamedInterface in package-info.java

`@NamedInterface` is applied to **the package to expose**. For example, place `package-info.java` directly in package `com.acme.shop.orders.events`:

```java
// com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Then place the `public` event type in that package:

```java
// com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import com.acme.shop.orders.OrderId;
import java.time.Instant;

public record OrderPlaced(
        OrderId orderId,
        String customerId,
        Instant occurredAt
) {
}
```

Two conditions to verify:

1. **Annotation in the right place:** `package-info.java` actually declares `package com.acme.shop.orders.events;` and carries `@NamedInterface("events")`.
2. **Sufficient type visibility:** `OrderPlaced` is declared `public`. Declaring a named interface does not automatically make a package-private type `public` in Java.

During module discovery, Spring Modulith can recognize `orders.events` as the `events` named interface of the `orders` module.

### Exposing a Dedicated SPI

Suppose there is an extension point for order placement eligibility policy:

```java
// com/acme/shop/orders/spi/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
```

```java
// com/acme/shop/orders/spi/OrderValidationPolicy.java
package com.acme.shop.orders.spi;

public interface OrderValidationPolicy {
    boolean canPlaceOrder(String customerId, String sku);
}
```

With this structure, `events` and `spi` have distinct names so architecture maintainers can control **which API group a consuming module may use**.

**Do not** place `OrderRepository`, JPA entities, or an infrastructure-dependent implementation into `spi` just to avoid verification errors. Only expose contracts genuinely needed outside the module; keep infrastructure details inside `internal`.

## 5. allowedDependencies Lives on the Consuming Module Side

Suppose the `notifications` module needs to listen to `OrderPlaced` to send emails. It **does not need** to know about `orders.internal.DefaultOrderOperations` or `orders.internal.OrderRepository`.

Declare `notifications`'s dependency permission in **the base package of the consuming module**:

```java
// com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

The string `orders :: events` consists of:

- `orders`: logical name of the **providing module**.
- `::`: syntax selecting a **named interface**.
- `events`: name of the named interface declared in `orders.events`.

This declaration indicates that the `notifications` module only needs to depend on the API group named `events` from `orders`. It **does not** create a new `orders.events` module, does not grant Java access rights, and does not guarantee that a Spring event listener runs successfully.

### Example Listener Using the Event

```java
// com/acme/shop/notifications/internal/OrderNotificationListener.java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @EventListener
    void on(OrderPlaced event) {
        // Illustration: forward the email sending request to a service inside notifications.
        System.out.println("Sending notification to " + event.customerId());
    }
}
```

With the `events` named interface declared and `notifications` depending only on this group, the listener referencing `OrderPlaced` conforms to the architectural contract. However, **code compiling and architectural verification passing** does not imply the event has been published, the listener ran in the right transaction, or retry mechanisms work; those properties require separate integration tests.

## 6. Distinguishing Default API and Named Interface When Restricting Dependencies

In a module with multiple API groups, `allowedDependencies` specifies **the scope the source module is permitted to use**.

Suppose the `checkout` module needs to call synchronous services in `orders`'s base package, whereas `notifications` only needs events:

```java
// com/acme/shop/checkout/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders"
)
package com.acme.shop.checkout;
```

```java
// com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

When a module genuinely needs both the default API and events, declare both interfaces:

```java
// ALTERNATIVE option for notifications' package-info.java.
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"orders", "orders :: events"}
)
package com.acme.shop.notifications;
```

> The two versions of `notifications`'s `package-info.java` above are **mutually exclusive alternatives**, not two files coexisting in one project. Choose according to the contracts `notifications` actually consumes.

| `allowedDependencies` on Consuming Module | Purpose of Declaration | Valid Example by Design |
| --- | --- | --- |
| `"orders"` | Allows `orders`'s default API | `orders.OrderOperations`, `orders.OrderId` |
| `"orders :: events"` | Allows the `events` named interface | `orders.events.OrderPlaced` |
| `"orders :: spi"` | Allows the `spi` named interface | `orders.spi.OrderValidationPolicy` |
| `{"orders", "orders :: events"}` | Needs both the default API and events | `OrderOperations` and `OrderPlaced` |

For a consuming module that **does not declare** `allowedDependencies`, Spring Modulith has no explicit restriction list from this annotation; general rules such as **accessing public APIs** and **no cyclic dependencies** still need to be verified.

**Two independent checks:** a cross-module reference must target a **valid API** of the destination module, and must fall within **allowed dependencies** if the source module defines restriction rules. Adding `orders` to `allowedDependencies` does not turn `orders.internal.OrderRepository` into a public contract.

## 7. Provided Named Interfaces and Required Dependencies

Relationships can be viewed through *provided* and *required interfaces*:

| Role | Component | Meaning |
| --- | --- | --- |
| **Provided interface** | `orders.OrderOperations` | Default API provided by `orders` |
| **Provided interface** | `orders :: events` | Event API intentionally exposed by `orders` |
| **Provided interface** | `orders :: spi` | Intentional extension API |
| **Required interface** | `notifications → orders :: events` | `notifications` requires `orders`'s event types |
| **Required interface** | `checkout → orders` | `checkout` needs to call `orders`'s default contract |
| **Internal implementation** | `orders.internal.OrderRepository` | Implementation detail, not a provided contract |

Even a valid type reference direction creates a **module dependency edge**. For example, a listener in `notifications` importing `OrderPlaced` gives the module graph an edge `notifications → orders`. Named interfaces clarify **which part of the API is used along that edge** without removing the dependency edge.

```mermaid
flowchart LR
    C["checkout"] -->|"orders (default API)"| O["orders"]
    N["notifications"] -->|"orders :: events"| O
    R["reporting"] -->|"orders :: spi, if declared"| O
```

Therefore, named interfaces **do not automatically prevent cyclic dependencies**. If `orders` also references an API of `notifications` in reverse, the model can still exhibit a `notifications → orders → notifications` cycle. The dependency direction or contracts between modules must be redesigned.

## 8. End-to-End Example: Publishing Events and Protecting APIs

Let us add how `orders` publishes events. The internal implementation class is allowed to reference both `OrderOperations` and `OrderPlaced` because both belong to **the same `orders` module**.

```java
// com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.UUID;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final ApplicationEventPublisher events;

    DefaultOrderOperations(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Override
    public OrderId placeOrder(String customerId, String sku) {
        // Simplified to illustrate the model; a real system would check stock,
        // save the order, enforce transaction boundaries, and handle errors.
        OrderId id = new OrderId(UUID.randomUUID());
        events.publishEvent(new OrderPlaced(id, customerId, Instant.now()));
        return id;
    }
}
```

Reading the example layer by layer:

1. `DefaultOrderOperations` belongs to `orders.internal`, so it is an **internal implementation** of `orders`.
2. `OrderOperations` and `OrderId` reside in the `orders` base package, forming the **default API**.
3. `OrderPlaced` belongs to `orders.events`, exposed through the `events` named interface.
4. `OrderNotificationListener` belongs to `notifications.internal` and references `OrderPlaced`, creating a dependency edge from `notifications` to the `orders :: events` API.
5. `@EventListener` provides Spring's event receiving mechanism. Whether the event is published, the listener is invoked, data remains consistent, and retries work are concerns of **runtime tests**.

### Designing Stable Event Payloads

Avoid declaring a public event like this:

```java
// Design example NOT TO USE:
// public record OrderPlaced(OrderJpaEntity orderEntity) { }
```

If `OrderJpaEntity` belongs to `orders.internal.persistence`, a module receiving the event must know an internal type of `orders`. Then the named interface in package `events` can accidentally carry a dependency on the persistence model. It is better to pass identifiers or minimal immutable data such as `OrderId`, `customerId`, and `occurredAt`.

Public contracts should be easy to use **without importing types from `internal`**. This decouples the lifecycle of event API changes from JPA, transaction, and storage details.

## 9. Checking APIs and Named Interfaces with ApplicationModules.verify()

Annotation configurations have practical value when architectural tests run regularly. Add the following test to `src/test/java/com/acme/shop/ModuleArchitectureTest.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleArchitectureTest {

    @Test
    void moduleModelContainsExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void preventsInvalidModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(...)` builds the in-memory model from source code and module model configuration. `verify()` uses that model to check architectural rules, including:

- **No access to internal types of another module**.
- **Respecting the `allowedDependencies` list** when declared.
- **No cyclic dependencies between application modules**.

This is a structural test based on code analysis; it does not require booting a full Spring Boot application with `@SpringBootTest`.

### Failure Scenario A: Sub-package Lacks @NamedInterface

`OrderPlaced` is a `public record` in `orders.events` but lacks a `package-info.java` with `@NamedInterface("events")`. `notifications`'s listener imports this type, and `verify()` can flag it as **a reference into the internals of `orders`**.

**How to handle:** if `OrderPlaced` truly is an event contract meant to be shared, declare the `events` named interface. If it does not need to be shared, keep it internal and remove references from other modules.

### Failure Scenario B: Module Allowed, Target Type Still Internal

Suppose `orders.internal.OrderRepository` is declared `public`. The snippet below intentionally violates the boundary:

```java
// com/acme/shop/notifications/internal/BadNotificationService.java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.internal.OrderRepository;

// INVALID EXAMPLE: notifications module uses orders' internal repository.
class BadNotificationService {

    private final OrderRepository orders;

    BadNotificationService(OrderRepository orders) {
        this.orders = orders;
    }
}
```

Even if `notifications` is allowed to depend on `orders`, it **must not** use types from `orders.internal` of a default closed module. Add an API in `orders` if the business flow truly needs a query operation.

### Failure Scenario C: Declared on the Wrong Side or Wrong Interface Name

Two common mistakes:

- Placing `allowedDependencies = "orders :: events"` on **the `orders` module**, whereas the consumer is `notifications`. The rule must describe **outgoing dependencies from the consuming module**.
- Declaring `@NamedInterface("domain-events")` in `orders.events/package-info.java` while the consuming module writes `orders :: events`. The named interface name in configuration must match the published name.

When configuration is invalid or a reference exceeds granted permissions, `verify()` catches it early before code is merged.

### Failure Scenario D: Named Interface Causes a Reverse Dependency

Suppose `orders.events.OrderPlaced` uses a DTO from `notifications` as a field. Then `orders` also references `notifications`, while `notifications`'s listener already references `orders`; the graph risks becoming cyclic.

**How to fix:** keep event types independent of consuming modules and structured around the event-emitting domain. Do not make "an event belonging to the receiving module" just to avoid exposing an API in the emitting module.

## 10. How Does Named Interface Differ from @ApplicationModuleTest and Event Testing?

| Tool / Concept | Answers the Question | Does Not Automatically Guarantee |
| --- | --- | --- |
| `@NamedInterface` | "Is this sub-package provided as an API group of the module?" | Runtime rules and security access controls |
| `allowedDependencies` | "Which modules/interfaces may the source module depend on?" | That the target API is correctly implemented for the business logic |
| `ApplicationModules.verify()` | "Does the source code obey boundaries, dependency lists, and cycle rules?" | That events are published, listeners actually run, or the DB updates properly |
| `@ApplicationModuleTest` | "Does one module work properly when started in a scoped Spring Test context?" | That the entire project architecture is valid without calling separate verification |
| Event/DB/integration testing | "Are events, transactions, data, retries, and real behavior right?" | Protecting all Java type boundaries without structural verification |

For example, a module test for `notifications` can start from that module's package:

```java
package com.acme.shop.notifications;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class NotificationsModuleTest {

    @Test
    void moduleContextStarts() {
        // Add listener, mock, or scenario assertions once an appropriate environment is available.
    }
}
```

Behavior tests may require dependency mocks, test fixtures, database test containers, or bootstrap configuration as needed. Within the scope of this lesson, the key point is that **contracts referenced by other modules must be intentionally exposed before integration tests dive into runtime behavior**.

For the CI pipeline, add `ModuleArchitectureTest` to the mandatory test suite (for example, Maven `mvn test` or Gradle `./gradlew test`) so changes introducing invalid dependencies fail the quality gate. You can run `@ApplicationModuleTest` and integration tests in another stage as well, since they address different risk groups.

## 11. Principles for Designing a Module's Public API

| Principle | Reason | Example |
| --- | --- | --- |
| Keep APIs small and stable | Reduces impact when internal implementation changes | Expose `OrderOperations`, do not expose `DefaultOrderOperations` |
| Group APIs intentionally | Makes the purpose of each contract part clear | `orders :: events`, `orders :: spi` |
| Use persistence-independent data types | Avoids leaking entities, JPA proxies, and internal schemas | Events carry `OrderId`, not `OrderJpaEntity` |
| Place `allowedDependencies` on the consuming module | Clarifies architectural dependency direction | `notifications → orders :: events` |
| Keep `internal` packages genuinely internal | Easier to refactor and test through contracts | Prevent `notifications` from importing `orders`'s repository |
| Verify in CI | Detects coupling-introducing changes early | `ApplicationModules.of(...).verify()` |

### When Is a Named Interface Not Needed?

If a module only has one or two simple API types, placing them in the base package may be sufficient and easier to follow. Named interfaces are most valuable when splitting **multiple contract groups** with distinct dependency permissions, or when publishing a specialized sub-package while keeping remaining sub-packages internal.

### When Should You Consider an OPEN Module?

Spring Modulith supports open modules, allowing relaxation of certain rules hiding internal components. This is a transitional option in a few special cases, yet it weakens change isolation. If the problem is simply needing to expose a group of events or an SPI, a named interface **is usually a more accurate choice** than opening the entire module.

## 12. Practice: Selecting the Right Exposed Contract

Given the structure:

```text
com.example.booking
├── BookingApplication.java
├── reservations
│   ├── ReservationOperations.java
│   ├── ReservationId.java
│   ├── events
│   │   ├── package-info.java  (@NamedInterface("events"))
│   │   └── ReservationConfirmed.java
│   ├── api
│   │   └── ReservationSummary.java
│   └── internal
│       ├── ReservationRepository.java
│       └── ReservationService.java
├── payments
│   ├── PaymentOperations.java
│   └── internal
│       └── ReservationPaymentListener.java
└── analytics
    └── internal
        └── ReservationAnalyticsListener.java
```

Assume default module detection, closed modules, the named types are `public`, and **only `reservations.events` has a named interface**.

**Questions**

1. Which API group do `ReservationOperations`, `ReservationConfirmed`, and `ReservationSummary` belong to, respectively?
2. If `payments` only needs to listen to `ReservationConfirmed`, how should `allowedDependencies` be declared?
3. If `analytics` needs both `ReservationOperations` and `ReservationConfirmed`, how should the allowed list be written?
4. `analytics` directly imports `reservations.internal.ReservationRepository`; why is this wrong even though the repository is `public`?
5. Should you mark the entire `reservations.internal` package with `@NamedInterface("internal")` to make verification pass?
6. The listener in `payments` compiles and `verify()` passes. Does that prove the event is processed properly?

**Suggested Answers**

1. `ReservationOperations` is `reservations`'s default API; `ReservationConfirmed` is the `reservations :: events` named interface; `ReservationSummary` in `reservations.api` **is not yet exposed** because it lacks a named interface.
2. In `payments/package-info.java`, declare `@ApplicationModule(allowedDependencies = "reservations :: events")`.
3. In `analytics/package-info.java`, declare `@ApplicationModule(allowedDependencies = {"reservations", "reservations :: events"})`.
4. `ReservationRepository` is an internal type of the `reservations` module; Java `public` does not automatically turn it into a module public API.
5. No. Repositories are storage details; exposing all internals to pass tests creates tight coupling between modules. Expose only the specific query, command, or event contracts required.
6. Not yet. You must test event publishing, listener invocation, transactions, and DB interactions with `@ApplicationModuleTest` or appropriate integration tests.

**Extension exercise:** Create `reservations.api/package-info.java` with `@NamedInterface("read-model")`, then try declaring `analytics` allowed to depend on `reservations :: read-model`. Explain why `ReservationSummary` is now an exposed API, whereas `ReservationRepository` must still remain internal.

## 13. Checklist Before Protecting Architecture in CI

- Correctly identify the **module base package**, sub-packages, and Java types owned by the module.
- Place shared `public` types in the base package or a sub-package annotated with `@NamedInterface`.
- Check that the named interface name **matches exactly** the value used in `allowedDependencies`.
- Declare dependency restrictions on the **consuming module** and allow only genuinely needed API groups.
- Do not expose DTOs containing internal types or JPA entities that force consumers into reverse dependencies.
- Do not create dependency cycles simply because modules consume each other's event APIs.
- Run `ApplicationModules.of(...).verify()` in CI and treat violations as failures of the code change.
- Use `@ApplicationModuleTest` along with event, DB, transaction, and integration tests to confirm **behavior**, alongside **structural** verification.

**Remember:** The **default public API** consists of `public` types in the base package. A **named interface** intentionally exposes a group of types in a sub-package, letting other modules depend on contracts explicitly specified as `<module> :: <interface>`. Combining named interfaces, `allowedDependencies`, and `verify()` creates verifiable architectural boundaries without exposing the entire internal implementation.

## References

- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
