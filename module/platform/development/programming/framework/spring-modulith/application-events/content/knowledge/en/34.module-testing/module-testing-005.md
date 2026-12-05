# Testing module boundaries

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events are a way for modules to communicate without directly accessing each other's internal implementations. Orders can publish `OrderConfirmed`; Inventory listens to that event to reserve stock; Notification sends alerts; Analytics updates a projection. Module boundaries only matter when code and tests protect this contract across changes.

**Testing module boundaries** means verifying module structure, dependency direction, and permitted APIs. With Spring Modulith, you can verify structure with `ApplicationModules.verify()`, test a module in isolation with `@ApplicationModuleTest`, and verify application event flows with the Scenario API. These test types complement each other: one guards architecture, one verifies behavior within module boundaries, and one validates event-based communication.

## 1. What do module boundaries protect?

A business module should own the data, rules, and implementation of a slice of the domain. Other modules interact only through exposed APIs or defined event contracts.

For example, Orders owns order state. Inventory needs to know when an order is confirmed to reserve stock, without reading Orders' internal repository, entity, or service. Orders publishes `OrderConfirmed`; Inventory handles the event and decides how to update its own inventory data.

Module boundaries protect:

- **Encapsulation:** internal implementations do not become implicit APIs for other modules.
- **Dependency direction:** modules depend only on permitted modules or named interfaces.
- **Ownership:** each module retains authority over its own domain model and data.
- **Change isolation:** refactoring inside one module has minimal impact on other modules.
- **Event contracts:** producers and consumers agree on event semantics, payloads, and lifecycle.
- **Test isolation:** a module can be tested without booting the entire application.

If Inventory imports `orders.internal.OrderRepository` or directly calls an internal Orders service, the two modules are tightly coupled even though their source code lives in separate packages. Boundary tests catch this kind of coupling before it spreads.

## 2. Distinguishing module boundary tests from module behavior tests

Two groups of tests are often loosely called module tests, but they serve different purposes.

| Test type | What to verify | Common tools |
|---|---|---|
| Structural/module boundary test | Does the module have valid structure, dependencies, and visibility? | `ApplicationModules.verify()` |
| Module integration test | Do components inside a module collaborate properly? | `@ApplicationModuleTest` |
| Event scenario test | Is the event published and does the listener produce the expected result? | `Scenario` API |
| Contract test | Do producer and consumer agree on event schema/semantics? | Serialization/contract tests |
| Broker integration test | Do externalization and transport work properly? | Spring AMQP/Kafka integration tests |

A passing listener test does not prove a module avoids internal packages. Conversely, `ApplicationModules.verify()` does not prove a listener implements business logic correctly. Use the right test type for each risk.

## 3. How Spring Modulith detects modules

Spring Modulith typically infers application modules from the package structure beneath the application's root package. Top-level packages correspond to modules; subpackages belong to that module unless explicitly declared otherwise according to the modularity model.

Example:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── Order.java
│   ├── internal
│   │   └── OrderRepository.java
│   └── events
│       └── OrderConfirmed.java
├── inventory
│   ├── InventoryManagement.java
│   └── InventoryListener.java
└── notification
    └── OrderNotificationListener.java
~~~

In this example, `orders`, `inventory`, and `notification` are application modules. Subpackages such as `orders.internal` belong to the Orders module and should not become default APIs for other modules.

Package structure is part of the architecture. If all classes sit in a single shared package or modules are split by technical layers such as `controllers`, `services`, and `repositories`, Spring Modulith cannot clearly represent business boundaries.

Organize packages by module/domain first, and then split internal packages by responsibility.

## 4. Verifying structure with ApplicationModules.verify()

Spring Modulith provides the `ApplicationModules` API to discover and verify module structure. A basic architecture test can call `verify()`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ShopApplication` is the application class located in the root package. Replace it with your project's actual application class.

When executed, Spring Modulith analyzes the discovered modules and dependencies, then checks the architectural rules enforced by the module model. If violations exist, the test fails with details about the disallowed dependency or access.

This single test can serve as an architecture guard in CI. Every pull request runs it to catch new reverse dependencies, dependency cycles, or access to internal implementations.

Do not ignore verification failures simply because the application still compiles or runs. A disallowed dependency today can turn into cascading breakage when the owning module refactors.

## 5. Checking dependency direction

Each module should depend on other modules along the designed direction. If Orders publishes an event for Inventory to handle, Orders does not need to know which listeners Inventory has. Inventory depends on the event contract exposed by Orders, whereas Orders does not depend back on Inventory's implementation.

Example of sensible dependencies:

~~~text
Orders --publishes--> OrderConfirmed
Inventory --listens--> OrderConfirmed
Notification --listens--> OrderConfirmed
Analytics --listens--> OrderConfirmed
~~~

Example of undesirable dependencies:

~~~text
Orders --> InventoryService
Inventory --> OrdersInternalRepository
Orders --> NotificationSender
~~~

The arrows in the first diagram describe the runtime event flow; consumers' compile-time dependencies point toward the published event contract. The producer does not need to import consumers' listeners or services.

When designing an event package, place event contracts where consumers can reference them without exposing all of the producer's internal packages.

## 6. Restricting access to internal implementations

A module can expose a public API while keeping implementations in internal packages. Named interfaces help expose a specific subpackage as part of a named API.

Example package containing event contracts:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Consumers can reference event types inside this named interface. Other packages in Orders remain internal and should not be imported by Inventory or Notification.

You can visualize the exposed API:

~~~text
orders
├── OrderManagement.java       (module API)
├── events                    (named interface: events)
│   └── OrderConfirmed.java
└── internal
    ├── Order.java
    └── OrderRepository.java
~~~

Named interfaces should be designed intentionally. Do not mark every internal package public just to make tests pass. Each public interface increases the compatibility commitment the owning module must maintain.

## 7. Declaring allowed dependencies

When a module must depend on another module, declare that dependency explicitly in the Spring Modulith model. The `@ApplicationModule` annotation can declare allowed dependencies; named interfaces can narrow dependencies to a specific API.

Illustrative example on the consumer's package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
~~~

Module/named-interface syntax and annotation placement must match your project's Spring Modulith version. The example above illustrates the intent: Inventory is only allowed to depend on Orders' `events` named interface. If your version or project structure uses a different declaration style, apply the corresponding API while preserving the least-dependency principle.

Declaring allowed dependencies makes architectural changes explicit. If Inventory begins importing an internal package from Orders, verification flags the violation instead of letting that coupling become routine.

## 8. Detecting circular dependencies

A circular dependency occurs when module A depends on B and B depends back on A, directly or through a chain of other modules.

Example:

~~~text
Orders --> Inventory
Inventory --> Shipping
Shipping --> Orders
~~~

Such a cycle causes changes in one module to ripple across the rest. It also complicates initialization order, testing, and extracting modules into independent services.

Application module verification can detect dependency cycles in the module model. When encountering a cycle, review domain ownership and event direction:

- Orders emits OrderConfirmed.
- Inventory listens to OrderConfirmed and emits InventoryReserved.
- Shipping listens to InventoryReserved and emits ShipmentCreated.
- Orders can listen to ShipmentCreated to update a read model or display status.

Event flows allow modules to react without calling back into each other's implementations. However, do not mechanically replace every dependency with an event. Synchronous queries or public APIs remain appropriate when the caller genuinely needs an immediate response and the dependency is intentionally designed.

## 9. Writing architecture tests as standalone tests

Place module structure tests in an easy-to-find location, typically in the application's test source set. Test names should reflect their architecture-guarding purpose.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void applicationModulesMustRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Principles:

- Tests run automatically in CI.
- Do not depend on a broker or database when only checking structure.
- Fail clearly when disallowed dependencies exist.
- Provide error messages sufficient to pinpoint the offending module and package.
- Never disable verification merely to merge a short-term change.
- When architecture changes intentionally, update dependency declarations and tests in the same pull request.

There is no need to start a Spring ApplicationContext for pure structural verification when the module analysis API can run directly. This keeps architecture tests fast and minimally environment-dependent.

## 10. Testing a module with @ApplicationModuleTest

Once structure is verified, you can test a module's behavior within that module's scope. Spring Modulith provides `@ApplicationModuleTest` to bootstrap a context scoped to the module under test.

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class InventoryModuleTests {

    @Test
    void loadsInventoryModule() {
        // Assert module beans and behavior here.
    }
}
~~~

The test class is normally placed in the package of the module under test so the framework resolves the corresponding module. This bootstrap approach focuses on the selected module and permitted dependencies per the chosen mode.

Common bootstrap modes:

- **STANDALONE:** bootstraps only the module under test along with its required components.
- **DIRECT_DEPENDENCIES:** bootstraps the module and the modules it directly depends on.
- **ALL_DEPENDENCIES:** bootstraps the module along with all dependencies across the dependency graph.

Check enum names and mode configuration against your project's Spring Modulith version. Pick the smallest mode that satisfies the test goal to keep scope clear and catch missing dependencies early.

## 11. When to use each bootstrap mode?

| Mode | Scope | When to use |
|---|---|---|
| STANDALONE | Module under test | Testing the module functioning on its own via APIs and collaborators configured within module scope |
| DIRECT_DEPENDENCIES | Module with direct dependencies | Integrating with the APIs of modules it directly uses |
| ALL_DEPENDENCIES | Module with transitive dependencies | Verifying behavior across a chain of dependent modules |

If a test only runs with ALL_DEPENDENCIES even though the module was designed to be independent, the module may have broader dependencies than expected. Re-examine boundaries before widening the bootstrap scope.

Not every test needs to run the entire application. Module boundary tests should keep scope small enough to make clear which module is being tested and which dependencies are included.

## 12. Testing event contracts between modules

An event contract is the interface a producer commits to for consumers. Tests should verify that the event expresses the right business fact and carries enough data for consumers.

Example event:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long orderVersion,
    Instant occurredAt
) {}
~~~

Attributes to verify:

- Event type and name semantics.
- Event and aggregate identifiers.
- Version or sequence if consumers need ordering.
- Timestamp of occurrence.
- Required fields and nullability conventions.
- Serialization compatibility.
- Absence of ORM entities or internal implementation details.

Do not force consumers to depend on the entire Order entity just to read a few fields. If a payload must change, treat it as a contract change and assess consumers using the named interface.

## 13. Testing event flows with the Scenario API

Spring Modulith provides the Scenario API to test publishing application events and observing subsequent events produced by listeners. This is useful when verifying a module's reaction to an event without manually orchestrating the entire ApplicationContext.

Illustrative example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryEventTests {

    @Test
    void reservesInventoryWhenOrderIsConfirmed(Scenario scenario) {
        OrderConfirmed event = new OrderConfirmed(
            UUID.randomUUID(),
            UUID.randomUUID(),
            1L,
            Instant.now()
        );

        scenario.publish(event)
            .andWaitForEventOfType(InventoryReserved.class)
            .toArriveAndVerify(reserved -> {
                assertThat(reserved.orderId()).isEqualTo(event.orderId());
            });
    }
}
~~~

Method names and Scenario configuration should be checked against your Spring Modulith version. The idea of the test is to publish an input event, wait for the output event, and verify its payload. With asynchronous listeners, the waiting API prevents tests from relying on fixed sleeps.

Tests should focus on the module's contract: when receiving a valid OrderConfirmed, Inventory emits InventoryReserved with the matching order ID or represents failure appropriately. Do not assert private implementation details when public behavior suffices.

## 14. Verifying a module does not access another module's repository

A valuable boundary test catches consumers directly accessing a producer's persistence layer.

Undesirable design example:

~~~java
@Component
class InventoryListener {

    private final OrderRepository orderRepository;

    void on(OrderConfirmed event) {
        Order order = orderRepository.findById(event.orderId())
            .orElseThrow();
        // Read producer's internal aggregate.
    }
}
~~~

Inventory depends on Orders' internal repository and aggregate. If Orders changes its schema or storage model, Inventory can break.

A better design lets the event carry the data the consumer needs or has the consumer invoke a well-designed public API:

~~~java
@Component
class InventoryListener {

    private final InventoryService inventory;

    void on(OrderConfirmed event) {
        inventory.reserve(
            event.orderId(),
            event.items()
        );
    }
}
~~~

The second example keeps stock updates within the Inventory module. The event contract should provide sufficient information per business needs; if payloads are large, a public query API can be provided while evaluating coupling and latency.

## 15. Testing package boundaries and public APIs

Boundaries are not just dependencies between two modules. They also cover visibility between public and internal packages.

Verify that:

- Consumers import only public APIs or named interfaces.
- Entities, repositories, and implementation classes in internal packages are not referenced by other modules.
- Reflection or component scanning is not used to bypass visibility into implementations.
- Entire packages are not exposed solely to make tests compile.
- Event contracts do not depend on listener packages.
- Modules do not take shortcuts by injecting internal beans from other modules.

If a class needs to be shared, decide whether it is truly an API or merely an implementation placed in the wrong package. Do not add named interfaces to every package by default.

## 16. Testing event publication and transaction boundaries

Even a valid event contract can be emitted at the wrong moment. Tests must verify that events are published according to the intended transaction semantics.

For example, if an event represents committed state, listeners may be configured to run after commit. Tests should verify:

- When the transaction commits, the listener receives the event per configuration.
- When the transaction rolls back, the listener performs no side effects based on uncommitted state.
- The publication registry records and completes publications per listener.
- A failing listener does not mark its publication status as completed erroneously.
- Retries or resubmissions do not cause duplicate side effects.

`@RecordApplicationEvents` can be used to capture events in Spring tests when appropriate. For after-commit listeners, tests need to create a real transaction and verify commit/rollback behavior; calling a method in a test without a transaction may fail to mirror production behavior.

Do not use a single scenario test to replace integration tests for everything. Transactions, the persistence registry, and broker externalization have their own semantics and must be verified at the proper layer.

## 17. Distinguishing internal event tests from broker integration tests

Spring Modulith application events run inside the application. When events are externalized, adapters translate events to transports such as RabbitMQ or Kafka. Module boundary tests do not by themselves prove broker ACLs, routing, publisher confirms, or consumer acknowledgements.

Separate scopes:

| Scope | What to test |
|---|---|
| Module boundary | No unauthorized dependencies or access |
| Internal events | Publishers and listeners communicate properly within the application |
| Publication registry | Publications are recorded, completed, and recovered properly |
| Externalization adapter | Events are converted into messages per configuration |
| Broker integration | Routing, persistence, confirms, acks, and retries |
| Consumer contract | Payload/schema compatibility and proper handling |

Use a broker test container or appropriate integration environment for transport tests. Architecture tests should continue to run quickly without starting a broker just to inspect the dependency graph.

## 18. Putting module boundary tests into CI

Architecture tests pay off when run consistently alongside code changes. Put structural tests into the default pipeline so pull requests cannot accidentally break dependency rules.

Suggested workflow:

1. Developers change code or add a module.
2. Compilation and unit tests run.
3. Architecture tests invoke `ApplicationModules.verify()`.
4. Module integration tests run for affected modules.
5. Event contract and serialization tests run when contracts change.
6. Broker integration tests run at an appropriate stage if externalization changes.
7. Pull requests merge only when required checks pass.

When an architecture test fails, code review should require an explanation for the new dependency. If the dependency is intentional, update the module model or named interface and verify the dependency direction remains sound. Do not add broad allow rules just to turn tests green.

## 19. Common pitfalls

**Testing behavior only, without checking structure.** All business tests can pass while modules have already coupled to each other's internal repositories.

**Placing tests in the wrong package.** `@ApplicationModuleTest` may fail to resolve the module the author intended if the test class sits outside the right package/module.

**Using overly broad bootstrapping.** Starting all dependencies makes it hard for tests to show which module needs which component.

**Opening entire packages to fix boundary errors.** Adding overly broad named interfaces weakens encapsulation.

**Using event contracts containing internal entities.** Consumers accidentally depend on the persistence model and lazy associations.

**Assuming verify() tests listener behavior.** Structural verification only checks module structure; event flows require dedicated tests.

**Assuming Scenario tests prove broker operation.** Scenario tests in-application events; transport requires separate integration tests.

**Ignoring cycles because event flows look fine.** Runtime events do not automatically remove all compile-time dependencies; modules can still directly import each other's implementations.

## 20. Workflow for creating a module boundary test

You can follow these steps when starting or refactoring a module:

1. Identify the application's root package and business modules.
2. List the public API and named interfaces of each module.
3. Define allowed dependencies and dependency direction.
4. Add a structural test calling `ApplicationModules.of(...).verify()`.
5. Run the test and resolve any cycles or access violations.
6. Add `@ApplicationModuleTest` for key behaviors of each module.
7. Use the Scenario API to test event contracts and listener outcomes.
8. Add transaction/publication registry tests if events require after-commit reliability.
9. Add broker integration tests when externalization changes.
10. Add the appropriate tests to CI and review all dependency changes.

You do not need many nearly identical tests just to inflate test counts. One application-wide architecture test, paired with focused module tests on key behaviors, usually delivers a clearer signal.

## 21. Module boundary testing checklist

- [ ] Root package and business modules are clearly identified.
- [ ] An architecture test calls `ApplicationModules.verify()`.
- [ ] Dependency direction between modules aligns with the design.
- [ ] No unintended circular dependencies exist.
- [ ] Consumers access only exposed APIs or named interfaces.
- [ ] Internal packages, repositories, and entities are not imported by other modules.
- [ ] Allowed dependencies are declared narrowly and with clear justification.
- [ ] `@ApplicationModuleTest` is placed in the right package/module.
- [ ] The smallest bootstrap mode satisfying the test is chosen.
- [ ] Event contracts are verified for semantics and payload.
- [ ] Scenario tests verify input events and output outcomes.
- [ ] Transaction commit/rollback and publication registry behavior are tested when needed.
- [ ] Externalization/brokers are tested separately with transport integration tests.
- [ ] Architecture tests run in CI.
- [ ] Public APIs are not widened solely to make tests pass.

## 22. Principles for protecting module boundaries

Module boundary tests turn architecture into enforceable rules. Use `ApplicationModules.verify()` to catch invalid dependencies and access; use `@ApplicationModuleTest` to test behavior within module scope; use the Scenario API to verify event contracts between publishers and listeners.

With Spring Modulith application events, producers should expose event contracts owned by their module, consumers should depend only on exposed contracts, and each module should keep its own implementations and internal data. When architecture tests run in CI and critical event flows are tested independently, the system can add new listeners or modules without silently eroding its designed boundaries.
