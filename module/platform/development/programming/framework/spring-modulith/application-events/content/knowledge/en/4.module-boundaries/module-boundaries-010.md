# Verifying Module Boundaries in Spring Modulith

An application can be split into multiple business-named packages while still remaining tightly coupled. For instance, the ordering module (`ordering`) directly calls an internal repository of the payment module (`payment`), while the notification module (`notification`) queries the order entity to send emails. The code may still compile and run, yet module boundaries have been breached; a small change in one module easily forces changes in another.

In **Spring Modulith**, boundary verification is the process of checking **the designed module model** against **actual source-code dependencies** and **how modules interact at runtime**. For the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, this is an essential step for organizing communication through application events, reducing direct coupling, and protecting business boundaries before building post-commit mechanisms, the event publication registry, retries, tests, and event delivery observability.

## 1. Learning outcomes

After completing this lesson, you will be able to:

- Read a package structure and identify application modules, public APIs, named interfaces, and internal implementations.
- Detect cross-boundary dependencies, cyclic dependencies, and dependencies violating `allowedDependencies` rules.
- Write architectural tests using `ApplicationModules.of(...).verify()`.
- Use `@ApplicationModuleTest` to bootstrap and test a module within a controlled scope.
- Verify dependency direction when communicating via application events; distinguish **source-code dependencies** from **runtime event flow**.
- Design tests for publishing, commit/rollback, listener failures, and duplicate processing without mistaking structural verification results for event delivery guarantees.
- Turn boundary verification into a repeatable verification step during development and CI.

## 2. What does boundary verification verify?

In a modular monolith, all modules typically reside in the same Java application, sharing the same JVM and possibly the same Spring `ApplicationContext`. Therefore, the Java compiler **does not automatically understand** the concept of "this type is internal to another module". Even when a class carries the `public` modifier, the architecture can still stipulate that it is not a public API.

There are three layers of questions to examine:

| Verification layer | Question | Tool or technique |
| --- | --- | --- |
| **Static structure** | Which module depends on which module? Are there internal type imports, cyclic dependencies, or rule violations? | `ApplicationModules.verify()`; inspecting the module model |
| **Execution boundary** | Can a module start up, execute business logic, and publish events within its intended scope? | `@ApplicationModuleTest`, module-scoped Spring tests |
| **Cross-module behavior** | Are events published properly, when do listeners run, and how do rollbacks and retries behave? | Integration/event/transaction tests and runtime observability |

These three verification layers complement each other. **A passing architectural test does not prove an event was sent, processed, or persisted durably.** Conversely, a passing business test for one scenario does not prove the source code is free of cyclic dependencies or internal package accesses.

## 3. Example model: ordering, notification, and payment

Suppose a Spring Boot application has its bootstrap class in `com.example.shop` and uses Spring Modulith's default module detection conventions:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering/                          # Module: ordering
│   ├── OrderFacade.java               # Default public API
│   ├── PlaceOrderRequest.java
│   ├── events/
│   │   ├── package-info.java          # Named interface: events
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderingService.java
│       ├── OrderRepository.java
│       └── OrderEntity.java
├── notification/                      # Module: notification
│   ├── package-info.java              # allowedDependencies
│   └── internal/
│       ├── OrderNotificationListener.java
│       └── EmailSender.java
└── payment/                           # Module: payment
    ├── PaymentFacade.java
    └── internal/
        ├── PaymentService.java
        └── PaymentRepository.java
~~~

Under default detection, each direct sub-package beneath the application package is an application module. **The module's root package** (for instance, `ordering`) is the default public API. Sub-packages such as `ordering.internal` and `ordering.events` are internal parts **unless explicitly exposed**, for example via a named interface.

We want:

- `notification` to receive the `OrderPlaced` event from `ordering`'s exposed API.
- `notification` not to use `OrderingService`, `OrderRepository`, or `OrderEntity`.
- `payment` and `ordering` to have an explicit dependency relationship without forming arbitrary bidirectional call cycles.
- Adding a new listener not to require modifying `OrderingService` to call listeners directly.

~~~mermaid
flowchart LR
    subgraph ORDERING["ordering"]
      INTERNAL["internal: OrderingService"]
      EVENT["events: OrderPlaced"]
      INTERNAL -->|"publish"| EVENT
    end
    NOTIFY["notification: listener"] -->|"depends on event API"| EVENT
    PAYMENT["payment: facade"]
~~~

In the diagram, the arrow from `notification` to `OrderPlaced` represents the listener's **Java type dependency** on the event contract. At runtime, `ordering` is the party that publishes the event. These two perspectives differ: **the consumer depends on the publisher's contract, whereas the publisher does not need to depend on the consumer's implementation**.

## 4. Types of violations to detect

### 4.1. Accessing another module's implementation

The following example is a sign of crossing boundaries:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.internal.OrderEntity;
import com.example.shop.ordering.internal.OrderRepository;

class NotificationDataLoader {

    private final OrderRepository repository;

    NotificationDataLoader(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

If `OrderEntity` and `OrderRepository` have the `public` modifier, the Java compiler will allow these imports. Even so, under default module boundaries, `ordering.internal` is an implementation detail of `ordering`; importing it from `notification` is architecturally invalid.

The fix is exposing an appropriate API, such as `OrderQuery` in the root `ordering` package, or carrying only the needed fields inside `OrderPlaced`. Do not turn the entire repository into a public API just to avoid verification errors.

### 4.2. Cyclic dependencies between modules

~~~mermaid
flowchart LR
    O["ordering"] --> P["payment"]
    P --> O
~~~

If `ordering` directly calls `payment`'s implementation while `payment` calls back into `ordering`'s services/types, the two modules can form a cyclic dependency. One small cycle often leads to many complex cycles as the system grows.

How to resolve business dependencies:

- Clarify **which module owns the decision** and which API must be called synchronously.
- Move shared contracts to the proper owning module or extract an intentional contract.
- For reactions occurring after a business fact, consider exposing an event so the publisher needs no knowledge of receivers.

Not every bidirectional runtime interaction is a source-code import cycle; what must be measured is **the module dependency graph analyzed by tooling**.

### 4.3. Depending on a disallowed API

Sometimes a type sits in a public API yet a consumer still **should not be allowed to depend on it**. For example, the `notification` module only needs `ordering::events`, not `OrderFacade` or `payment`'s API.

In that case, declare the valid dependency set at the root package of the consuming module:

~~~java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

This declaration alone is insufficient if `ordering.events` has not yet been exposed as a named interface:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

Then `notification` is permitted to use contracts inside the `ordering::events` interface, while an import of `com.example.shop.ordering.OrderFacade` violates the `allowedDependencies` policy even though `OrderFacade` belongs to the root API. The `::` separator splits the module name from the exposed named interface name.

## 5. Structural verification with `ApplicationModules.verify()`

Spring Modulith provides the `ApplicationModules` model to detect application modules from a Spring Boot application and verify architectural constraints. A short test can act as a **guardrail** whenever classes are added, packages are reorganized, or dependencies change.

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {

    @Test
    void shouldRespectModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ShopApplication` is the application class in root package `com.example.shop`. The test does not need to enumerate each module manually; Spring Modulith builds the model based on the active module detection conventions.

`verify()` checks architectural constraints supported by Spring Modulith, including:

1. **No dependency cycles** between application modules in the model.
2. **No dependencies on unexposed types** of another module, such as classes inside internal sub-packages.
3. **Compliance with dependency restrictions** declared via `@ApplicationModule(allowedDependencies = ...)`.

Depending on integrated dependencies and additional rules configured by the application, the set of checks can be extended. Inspect the exact output from your Spring Modulith version when diagnosing a violation.

### 5.1. Illustrating a failing verification

Suppose a developer introduces into `notification.internal`:

~~~java
import com.example.shop.ordering.internal.OrderEntity;
~~~

Even if the Java compiler allows the import, `shouldRespectModuleBoundaries()` can still fail because `OrderEntity` belongs to an internal package of `ordering`.

Resolution workflow:

1. Read the violation message to identify the **source module** (`notification`), **target module** (`ordering`), and **accessed type** (`OrderEntity`).
2. Verify what data the business logic genuinely needs from the target module.
3. Replace the internal import with an appropriate public API, query API, or event contract.
4. Re-run the architectural test to confirm no invalid dependencies remain.

Do not fix it by moving `OrderEntity` to the root package just to turn the test green. That **widens the public API** and tightly couples consumers to the persistence model.

### 5.2. Verifying boundaries without booting the entire system

In the example above, `ApplicationModules.of(...).verify()` operates on **the source-code and module-structure model**, without needing to send real emails, connect to a message broker, or run listeners to prove dependency validity.

This is a strength for running early in development. However, static checks have limits: dependencies created dynamically via reflection, class names from configuration strings, HTTP calls, or message brokers may not show up as direct Java imports.

Therefore, treat `verify()` as a **structural verification gate**, followed by behavioral tests for critical boundaries.

## 6. Testing modules in isolation with `@ApplicationModuleTest`

Once you know the dependency graph is valid, the next question is: **Does the module work properly when bootstrapping only what it actually depends on?**

Spring Modulith provides the `@ApplicationModuleTest` annotation to build a test context focused on the module of the test class. For example, placing a test in package `com.example.shop.ordering`:

~~~java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderingModuleIntegrationTest {

    @Test
    void moduleStartsWithItsExpectedComponents() {
        // Test beans/behaviors of the ordering module.
        // Add business assertions, not just context startup checks.
    }
}
~~~

Note: this annotation selects the module bootstrap scope, yet the example test still has empty business assertions. In a real project, add service calls, input fixtures, and expected assertions to verify correctness.

Common bootstrap modes:

| Mode | Scope typically bootstrapped | When to use |
| --- | --- | --- |
| `STANDALONE` | Only the module under test | When verifying the module with minimal dependencies; mock/stub external collaborators as needed |
| `DIRECT_DEPENDENCIES` | The module under test and its direct dependency modules | When needing to interact with APIs of modules directly used by the current module |
| `ALL_DEPENDENCIES` | The module under test and its transitive dependencies | When broader integration testing is required |

Example explicitly declaring the bootstrap mode:

~~~java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingWithDependenciesTest {

    @Test
    void placesOrderThroughPublishedContracts() {
        // Prepare test data and call the ordering module API.
    }
}
~~~

Choose the narrowest scope sufficient for the scenario under verification. If a module can only run tests by booting **the entire application** and using many internal beans of other modules, that is a signal worth examining in your dependency design. Still, missing beans caused by infrastructure config or incomplete test fixtures can also fail tests; read the root cause before concluding boundaries are wrong.

### 6.1. Why module tests and architectural tests differ

| Test | What it proves | What it does not prove |
| --- | --- | --- |
| `ApplicationModules.verify()` | Inter-module dependencies conform to static rules | Whether beans run properly; whether events are emitted and received |
| `@ApplicationModuleTest` | A module can initialize and execute behavior within the selected bootstrap scope | That the whole module graph has no violations if `verify()` has not run |
| Full-application integration test | A business flow works under the configured runtime | That every module has minimal APIs and zero unintended dependencies |

## 7. Verifying boundaries when communicating via application events

Application events let the publisher announce "what happened", while each receiving module decides its own reaction. Boundary verification must inspect **both the Java contract** and **runtime behavior when the event is handled**.

### 7.1. Event contracts must belong to an exposed API

~~~java
// com/example/shop/ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

`OrderPlaced` is an immutable Java record over its fields; it does not need to extend `ApplicationEvent`. Thanks to the `ordering::events` named interface, modules such as `notification` can import this record without accessing `ordering`'s internals.

**Do not put `OrderEntity` or `EntityManager` into the payload** for receivers to query lazy relationships. If data is needed, design an explicit contract with IDs and only the business attributes genuinely required.

### 7.2. Publisher knows only the contract and event-publishing infrastructure

~~~java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.events.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderingService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(OrderDraft draft) {
        UUID orderId = orders.save(draft);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                Instant.now(clock)
        ));

        return orderId;
    }
}
~~~

`OrderDraft`, `OrderRepository`, and the `Clock` bean are illustrative application components; the snippet focuses solely on publishing the event. `OrderingService` imports no classes from `notification`.

Key detail to verify: **publish is called inside a transaction**, yet the transaction has not necessarily committed at publish time. Therefore, a listener running immediately upon publish could observe uncommitted state.

### 7.3. Listener uses only the event contract

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final EmailSender emailSender;

    OrderNotificationListener(EmailSender emailSender) {
        this.emailSender = emailSender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        emailSender.sendOrderConfirmation(event.orderId());
    }
}
~~~

`@ApplicationModuleListener` combines Spring Modulith's transactional event listener semantics with **post-commit**, **asynchronous**, and **dedicated-transaction** execution according to the corresponding infrastructure configuration. When testing, pay attention to the asynchronous execution environment and whether the listener needs to persist data in a new transaction.

The proper boundary here is: `notification` imports `OrderPlaced` from the exposed API; `ordering` does not call `EmailSender` directly; email-sending code stays inside the `notification` module.

## 8. Testing that events are published properly

A behavioral test must verify the **event contract**, not merely assert that the order placement method returns an ID.

Spring Modulith provides `PublishedEvents` to inspect events published within a module test context. For example, assuming the application provides `OrderFacade` and `PlaceOrderRequest`:

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderingEventsTest {

    @Autowired
    OrderFacade orders;

    @Test
    void emitsOrderPlacedForSuccessfulOrder(PublishedEvents publishedEvents) {
        // Valid input constructed using the project's model.
        PlaceOrderRequest request = validOrderRequest();

        UUID orderId = orders.placeOrder(request);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .extracting(OrderPlaced::orderId)
                .contains(orderId);
    }

    private PlaceOrderRequest validOrderRequest() {
        // Implement the project's test fixture, e.g., valid customer and products.
        throw new UnsupportedOperationException("Provide project fixture");
    }
}
~~~

`validOrderRequest()` is a **placeholder to replace with a real test fixture** before running, not a complete order-placement implementation. The example aims to show how `PublishedEvents` captures events and how assertions verify `orderId`. In a real project, also assert `eventId` and `occurredAt` if they are part of the contract guarantees.

**Asserting that an event was published only proves the publisher emitted the right type/payload in the test**; it does not prove that all listeners finished executing or can recover from failures.

### Scenarios to cover with tests

| Scenario | Event expectation |
| --- | --- |
| Order is created successfully | `OrderPlaced` is emitted for that exact order |
| Order input data is invalid | No "order placed" event is published |
| Order creation is repeated because a request is retried | Emits the right number of events per the order operation's idempotency rules |
| A new listener is added | The publisher remains independent of the listener module |
| Persistence implementation changes | The `OrderPlaced` contract remains unchanged unless business rules actually change |

## 9. Testing transaction boundaries and when listeners run

This is an area many event-driven systems easily overlook. For example:

~~~text
T0: ordering starts a transaction
T1: ordering writes OrderEntity
T2: ordering publishes OrderPlaced
T3: transaction commits or rolls back
T4: post-commit listener can now process
~~~

A standard `@EventListener` normally runs **synchronously at publish time** under default configuration; email sending could therefore happen at T2, before the transaction commits. If T3 rolls back, the user has already received an email for an order that does not exist.

With `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` or an appropriate `@ApplicationModuleListener`, the listener reacts only to transactions that commit successfully. When there is no active transaction at publish time, `@TransactionalEventListener` is not invoked by default unless fallback is enabled.

Tests should cover separately:

1. **Successful commit:** publisher emits the event; post-commit listener can begin reacting; verify actual side effects (such as a notification record).
2. **Rollback:** force an error after publish but before commit; post-commit listeners must produce no side effects.
3. **Listener failure:** order remains committed; listener failure is recorded/handled under the configured strategy without "retroactively rolling back" the order.
4. **Asynchrony:** wait for the condition/result or use appropriate event-testing utilities; do not assume listeners have finished immediately when `placeOrder()` returns.

Illustration of designing a rollback test:

~~~java
@Transactional
public void placeOrderThenFail(OrderDraft draft) {
    placeOrder(draft); // Hypothetical method that publishes OrderPlaced.
    throw new IllegalStateException("Simulate rollback");
}
~~~

**Note on Spring proxies:** the snippet above is only a conceptual business description; if `placeOrder()` sits in the same class and is called internally, self-invocation can bypass `@Transactional` advice on the target method. When writing tests, trigger transactions through a **Spring-managed bean** and control commit/rollback explicitly; avoid drawing conclusions from internal self-invoking calls that bypass the proxy.

Additionally, annotating a test with `@Transactional` and letting the test framework roll back at the end can cause `AFTER_COMMIT` listeners **not to run**, even when production code is correct. To genuinely test after-commit behavior, ensure the transaction actually commits; use explicit transaction boundaries (such as `TransactionTemplate` or `TestTransaction` where appropriate).

## 10. Verifying event delivery reliability

Module boundary verification also includes clarifying responsibilities: **who publishes, who receives, who persists state, and who retries**. In particular, an application using `@ApplicationModuleListener` may need to handle cases where:

- The order committed, yet the listener did not run because the application shut down.
- The listener started running, yet calling the email service failed.
- The listener completed the external action, yet recording completion failed.
- An event is reprocessed and triggers duplicate work.

Spring Modulith's **Event Publication Registry** can record publications requiring processing, track completion status, and support recovery of incomplete publications when configured with the necessary persistence. **Simply calling `publishEvent` does not automatically provide durability or a retry strategy**.

To test reliable processing, create dedicated scenarios:

| Scenario | Evidence to collect |
| --- | --- |
| Listener succeeds | Side effect completes and publication is marked complete per registry mechanism |
| Listener throws an exception | Failed/incomplete state is tracked and has a recovery path |
| Application stops after commit | Pending publications are not lost under the configured persistence mechanism |
| Same event is retried | Side effects are not duplicated or are deduplicated using a valid key |
| Multiple listeners receive one event | Each listener maintains its own responsibility and processing state per the active mechanism |

An event contract should carry data aiding traceability:

~~~java
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

`eventId` can serve as the idempotency key for **the event occurrence**. `orderId` links to the business entity, and `occurredAt` records when the event occurred. When retrying the same publication, preserve the same `eventId` so consumers can detect duplicate processing.

Observability should tie to an appropriate event ID and correlation ID while tracking publish-to-completion latency, incomplete publication counts, retry counts, and listener errors. This helps detect behavioral drift across modules even when architectural tests still pass.

## 11. Distinguishing boundary violations from operational failures

Not every failure in inter-module communication stems from bad boundary design. To troubleshoot accurately, classify the problem:

| Symptom | Problem category | First thing to check |
| --- | --- | --- |
| `verify()` flags an import from `ordering.internal` | API boundary | Move consumer to a valid API |
| `verify()` flags a module cycle | Dependency architecture | Redesign ownership direction and contracts |
| `@ApplicationModuleTest` is missing beans from related modules | Bootstrap or test configuration | Check mode, mocks/stubs, and real dependencies |
| No event emitted after placing an order | Publishing logic | Check business branch, publisher, and `PublishedEvents` assertions |
| Event exists, yet post-commit listener does not run | Transactions/listeners | Check active transaction, commit, phase, and async configuration |
| Listener runs, yet side effect fails | Behavior or integration | Check exceptions, retries, input data, and target API |
| Duplicate emails sent after retries | Idempotency/delivery | Check event ID, processed marker, and unique constraints |
| Broker never receives the message | Externalization/transport | Check adapter, routing configuration, serialization, and broker |

This distinction is especially important when moving from **in-JVM** application events to integration events over Kafka/RabbitMQ. A module can fully satisfy `verify()` while a misconfigured message-sending adapter prevents external systems from receiving data. That is an operational/integration issue requiring separate testing.

## 12. Boundary verification workflow when changing code

A concise workflow for development teams:

**Step 1 — Model the modules.** Define root packages, default APIs, internal packages, named interfaces, and `allowedDependencies` policies. Every cross-module dependency must have a business justification.

**Step 2 — Write architectural tests.** Add `ApplicationModules.of(Application.class).verify()` to the test suite. Whenever it fails, fix the dependency direction before adding new behavior.

**Step 3 — Test individual modules.** Use `@ApplicationModuleTest` to test functionality in the smallest appropriate scope. Provide fixtures, required beans/infrastructure, and meaningful assertions.

**Step 4 — Verify event contracts.** Confirm the module emits the right event types with accurate data; ensure listeners depend only on exposed APIs.

**Step 5 — Verify transactions and failures.** Include tests for commits, rollbacks, listener errors, retries, and idempotency if those behaviors belong to the system's scope.

**Step 6 — Re-run in CI.** Execute architectural tests and essential tests before merging changes. Whenever an event contract or named interface changes, review all consumers depending on it.

~~~mermaid
flowchart TD
    A["Code change"] --> B["ApplicationModules.verify()"]
    B --> C{"Boundaries valid?"}
    C -->|No| D["Fix API / dependency direction"]
    D --> B
    C -->|Yes| E["@ApplicationModuleTest"]
    E --> F{"Module behavior correct?"}
    F -->|No| G["Fix logic / test setup"]
    G --> E
    F -->|Yes| H["Test events, transactions, retries"]
    H --> I["Run CI / review"]
~~~

## 13. Hands-on exercise: finding and fixing a boundary violation

**Context:** An e-commerce application has `ordering`, `notification`, and `payment`. `ordering` publishes `OrderPlaced` after saving an order; `notification` sends emails, and `payment` processes payments through its own API.

### Part A — Structural verification

1. Create root packages for the three modules, placing implementations in `internal` sub-packages.
2. Expose `OrderPlaced` in `ordering.events` using `@NamedInterface("events")`.
3. Constrain `notification` with `@ApplicationModule(allowedDependencies = "ordering::events")`.
4. Create `ModuleBoundaryTest` calling `ApplicationModules.of(ShopApplication.class).verify()` and run the test.
5. Intentionally add an import to a `public` class in `ordering.internal` inside `notification`; observe the violation, then replace it with the event contract.

### Part B — Event communication verification

1. In `ordering`, publish `OrderPlaced` after persisting the order inside a transaction.
2. Write an `@ApplicationModuleTest` for `ordering` and use `PublishedEvents` to assert the event contains the right `orderId`.
3. Write a listener in `notification` importing only `OrderPlaced`, without importing any repository from `ordering`.
4. Create a rollback scenario for the order transaction; explain why the post-commit listener must not send an email.
5. Create a post-commit email failure scenario; verify the order outcome and how publications are tracked/retried per the configured application mechanism.
6. Replay an event with the same `eventId` and verify the duplicate-prevention mechanism inside the `notification` module.

### Part C — Result report

Record three pieces of evidence:

- **Architectural test results:** which module violations were detected and resolved.
- **Behavioral test results:** whether `OrderPlaced` was present/absent with accurate data.
- **Failure test results:** after rollback, listener error, or retry, what the actual state and side effects were.

An exercise meets requirements when all three evidence layers align with the design. Simply compiling or booting tests is only one part of verification.

## 14. Knowledge check questions

**Question 1.** Why can a `public` class still be treated as internal to an application module?

Because `public` is a Java access modifier, whereas public APIs in Spring Modulith are determined by the module model, root package, and exposed named interfaces. A `public` class inside an internal sub-package can still violate boundaries when imported by another module.

**Question 2.** Does `ApplicationModules.verify()` verify that an email was successfully sent after an order committed?

No. `verify()` verifies architectural structure/dependencies. Email delivery behavior requires testing transactions, listeners, integrations, and execution infrastructure.

**Question 3.** The `notification` module is permitted to depend on `ordering::events`. Can it import `ordering.internal.OrderRepository` for a quick lookup?

Not under the designed boundaries. Use the event contract or an intentionally exposed query API, and adjust the dependency policy if there is a valid business reason.

**Question 4.** Why might a `@TransactionalEventListener(AFTER_COMMIT)` listener fail to run in a test annotated with `@Transactional`?

Because the test transaction may roll back at the end of the test, leaving no **successful commit** event to trigger the post-commit listener. An explicit transaction boundary that genuinely commits is needed when testing this behavior.

**Question 5.** Does a passing `PublishedEvents` test prove exactly-once delivery?

No. It verifies event emission within the test context. Delivery, publication persistence, retries, idempotency, and side effects require separate verification.

## 15. Conclusion

**Verifying module boundaries protects each business area's ability to change independently using repeatable evidence.** In Spring Modulith, `ApplicationModules.verify()` helps catch out-of-API, policy-violating, or cyclic dependencies; `@ApplicationModuleTest` tests a module within a controlled scope. For communication via application events, also verify event contracts, commit timing, listener error handling, and retry/idempotency strategies.

By combining structural verification, behavioral testing, and runtime observability, systems can use application events to reduce coupling while keeping publisher, consumer, and event-delivery infrastructure responsibilities explicit. This forms the foundation for improving modular monolith reliability as the number of modules and consumers grows.
