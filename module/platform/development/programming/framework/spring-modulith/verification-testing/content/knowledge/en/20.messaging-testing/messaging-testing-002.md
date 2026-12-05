# Testing Module-Internal Listeners in Spring Modulith

## 1. Why Do Internal Listeners Need Dedicated Testing?

In Spring Modulith, an application module typically **exposes its contract** in its root package or a named interface, while implementation components live in subpackages. Event listeners are a classic example: the `payment` module may place `PaymentOnOrderPlaced` in `payment.internal` to receive `OrderPlaced` published by the `ordering` module, and then create a payment request.

Such a listener is easily overlooked in standard checks. The code compiles, `ApplicationModules.verify()` detects no invalid dependencies, yet the listener might **fail to be registered as a bean**, receive the wrong event, omit required data, produce incorrect results, or fail to run because transaction conditions are not satisfied.

Therefore, “testing module-internal listeners” must answer at least three questions:

1. **Can it be triggered?** When the application publishes the right event type, does Spring deliver the event to the module's listener?
2. **Does it process correctly?** Does the listener translate the event into the right business behavior, outcome, or state?
3. **Does it interact correctly?** Does that behavior adhere to transaction, timing, idempotency, and integration contracts when running in practice?

This lesson belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The goal of the course is to protect architectural boundaries via `ApplicationModules.verify()` and dependency rules, while practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent invalid dependencies and regressions.

**After this lesson, you will be able to:**

- Distinguish an **internal listener class** from a **public event type** and understand the dependency direction between two modules.
- Write unit tests to verify listener branching conditions without starting Spring.
- Write `@ApplicationModuleTest` to trigger a listener with `Scenario.publish(...)` and wait for meaningful results.
- Verify that a listener **has been registered by Spring**, rather than merely proving a Java method can be called directly.
- Recognize the differences between `@EventListener` and `@TransactionalEventListener`, handle synchronous/asynchronous execution, and understand the limits of module tests.
- Combine architecture tests, module tests, database/integration tests, and CI according to risk level.

## 2. Example: The `payment` Module Listening to `ordering` Events

Consider a Spring Boot application in the `com.example.shop` package:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderPlaced.java
│   └── OrderApplicationService.java
└── payment
    ├── PaymentRequested.java
    └── internal
        ├── PaymentOnOrderPlaced.java
        └── PaymentRequestService.java
```

In the default module configuration:

- `ordering` and `payment` are two application modules.
- `ordering.OrderPlaced` resides in the **default API** of `ordering`.
- `payment.PaymentRequested` resides in the **default API** of `payment`.
- `payment.internal.PaymentOnOrderPlaced` and `PaymentRequestService` are **implementation details** of `payment`.

```mermaid
sequenceDiagram
    participant Publisher as ordering
    participant Events as Spring event bus
    participant Listener as payment.internal.PaymentOnOrderPlaced
    participant Service as payment.internal.PaymentRequestService
    Publisher->>Events: publish OrderPlaced
    Events->>Listener: on(OrderPlaced)
    Listener->>Service: request(orderId, total)
    Service->>Events: publish PaymentRequested
    Note over Listener,Service: Test verifies the reaction produced by the payment module
```

**Key point:** `ordering` does not need to import `PaymentOnOrderPlaced` for the listener to work. Conversely, the `payment` listener references `ordering.OrderPlaced`, so it may create a static dependency edge **`payment → ordering`**. This edge must conform to the exposed API, `allowedDependencies` if configured, and the no-cycles rule.

Placing a listener in the `internal` package **does not prevent Spring from discovering the bean** if the class lies within the appropriate component scan scope. “Internal” here refers to the **application module API** boundary, not that the class cannot be used by Spring.

## 3. Building Public Event Contracts

First, define the input event in the `ordering` module:

```java
// src/main/java/com/example/shop/ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(UUID orderId, BigDecimal total) {
}
```

Resulting event in the `payment` module:

```java
// src/main/java/com/example/shop/payment/PaymentRequested.java
package com.example.shop.payment;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentRequested(UUID orderId, BigDecimal amount) {
}
```

These are two **minimal business contracts**. Real-world systems may need currency codes, tenant IDs, correlation IDs, event versions, and validation rules. Do not pass an `OrderJpaEntity` or repository from `ordering.internal` as payload to another module.

With a `record`, the event's information is immutable at the field reference level; this is an easy choice to compare in tests. However, merely using a `record` does not by itself prove the entire object graph is immutable or guarantee broker serializability.

## 4. Implementing the Listener and Service Inside the Module

We use **two internal classes** to clearly separate event reception and processing responsibilities:

```java
// src/main/java/com/example/shop/payment/internal/PaymentOnOrderPlaced.java
package com.example.shop.payment.internal;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentOnOrderPlaced {

    private final PaymentRequestService requests;

    PaymentOnOrderPlaced(PaymentRequestService requests) {
        this.requests = requests;
    }

    @EventListener
    void on(OrderPlaced event) {
        // Illustrative rule: only request payment for positive totals.
        if (event.total() == null || event.total().signum() <= 0) {
            return;
        }

        requests.request(event.orderId(), event.total());
    }
}
```

Internal service responsible for publishing the outcome:

```java
// src/main/java/com/example/shop/payment/internal/PaymentRequestService.java
package com.example.shop.payment.internal;

import com.example.shop.payment.PaymentRequested;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class PaymentRequestService {

    private final ApplicationEventPublisher events;

    PaymentRequestService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void request(UUID orderId, BigDecimal amount) {
        events.publishEvent(new PaymentRequested(orderId, amount));
    }
}
```

The example design is intentionally small to focus on **whether the listener receives and processes the event properly**. `PaymentRequested` only represents that a request was created in the event flow; it **does not mean funds were captured**, data was committed, or the payment gateway accepted the transaction.

A real payment implementation typically adds repositories, transactions, idempotency, and payment gateway integration. Those require additional tests and cannot be inferred from this example.

### Why Separate the Listener from the Service?

- The listener is responsible for receiving `OrderPlaced` and routing the information to the appropriate use case.
- `PaymentRequestService` is responsible for `payment`'s business step; this example only publishes an event, though validation/persistence of the request can be added by design.
- Unit tests can verify **conditions and invocations** in the listener very quickly.
- Module tests can verify **Spring wiring and the real event path** without accessing implementation classes.

Not every application must have exactly two classes. What matters is that tests follow **behavior and contracts**, rather than turning internal classes into public APIs just to expose the listener.

## 5. Level One: Unit Testing the Internal Listener Directly

When you need to test small logic such as “ignore events with non-positive amounts”, you do not need to boot a Spring context. Place the unit test in the **same package** `payment.internal` to access package-private classes and constructors:

```java
// src/test/java/com/example/shop/payment/internal/PaymentOnOrderPlacedUnitTests.java
package com.example.shop.payment.internal;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentOnOrderPlacedUnitTests {

    @Mock
    PaymentRequestService requests;

    @Test
    void delegatesEventWithPositiveTotal() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000");
        var listener = new PaymentOnOrderPlaced(requests);

        listener.on(new OrderPlaced(orderId, amount));

        verify(requests).request(orderId, amount);
    }

    @Test
    void ignoresEventWithNonPositiveTotal() {
        var listener = new PaymentOnOrderPlaced(requests);

        listener.on(new OrderPlaced(UUID.randomUUID(), BigDecimal.ZERO));

        verifyNoInteractions(requests);
    }
}
```

This test provides fast feedback for **method branches**. It proves that when `on(...)` is invoked directly, the listener forwards the right data to its collaborator and ignores invalid cases.

However, a unit test **does not prove**:

- That Spring created the `PaymentOnOrderPlaced` bean.
- That the `@EventListener` annotation is registered and receives the right event.
- That the `PaymentRequestService` bean is present in the Spring context.
- That the system emits `PaymentRequested` or persists data properly.
- That transactions, async execution, or brokers work according to real configuration.

Therefore, with unit tests alone, a listener can still show “green” even though events from the application never reach it.

## 6. Level Two: Module Testing with `@ApplicationModuleTest` and `Scenario`

To test the listener **inside the Spring context**, place the test in the root package of the `payment` module:

```java
// src/test/java/com/example/shop/payment/PaymentListenerModuleTests.java
package com.example.shop.payment;

import com.example.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentListenerModuleTests {

    @Test
    void consumesOrderPlacedAndRequestsPayment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        BigDecimal total = new BigDecimal("125000");

        scenario.publish(new OrderPlaced(orderId, total))
                .andWaitForEventOfType(PaymentRequested.class)
                .matching(event ->
                        event.orderId().equals(orderId)
                                && event.amount().compareTo(total) == 0)
                .toArrive();
    }
}
```

This is an **outside-in module-level test**:

1. `@ApplicationModuleTest` initializes the Spring context scoped to the `payment` application module.
2. `Scenario.publish(...)` supplies the **stimulus** `OrderPlaced` into Spring's event mechanism.
3. `PaymentOnOrderPlaced`, if registered by Spring, receives the event and calls `PaymentRequestService`.
4. `PaymentRequestService` publishes `PaymentRequested`.
5. `andWaitForEventOfType(PaymentRequested.class)` waits for the **listener's reaction**, not just the input event.
6. `matching(...)` matches order ID and amount; `toArrive()` completes the assertion that a matching event must appear.

If the listener is missing `@Component`, lacks `@EventListener`, or is excluded from the bootstrap scope, the test **cannot simply call the method directly to bypass the wiring error**. Instead, not observing `PaymentRequested` signals an issue that must be investigated.

**Dependency note:** JUnit Jupiter, Spring Modulith test support, and dependency management compatible with the Spring Boot version must be configured. `Scenario` methods and timeout customization options should be checked against the actual version used when implementing the project.

### Why Place the Test in the `payment` Package?

Spring Modulith uses the test class's package location to determine which module to bootstrap in common `@ApplicationModuleTest` configurations. Placing the test in `com.example.shop.payment` expresses the intent: **test the payment module**.

The listener class remains in `payment.internal`. The test **does not need to import** `PaymentOnOrderPlaced`; it only uses public event contracts. That is how you preserve design boundaries while verifying the implementation.

### When Might a Module Test Need Additional Dependencies?

If a listener calls a service or repository belonging to another module, the default bootstrap configuration might not create the required beans. In that case, review whether the `payment` module has an invalid dependency; if the dependency is valid, choose a bootstrap mode, test double, or test configuration aligned with the design.

Do not move a listener from an internal package to the public API just so the test can inject it.

## 7. Interpreting the Assurance Level of a `Scenario` Test Correctly

A test like this is **not enough** to verify a listener:

```java
scenario.publish(new OrderPlaced(orderId, total))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArrive();
```

Because `OrderPlaced` is **the event published by the test itself**, the test may only verify that the input event was observed, without proving that `PaymentOnOrderPlaced` ran or created a payment request.

Instead, observe:

- **A different output event:** does `PaymentRequested` have the right `orderId` and `amount`?
- **Business state:** was a new payment request persisted with the right status?
- **Meaningful interactions:** did the payment adapter receive the right request, and how are errors handled?
- **Filtering conditions:** do events from other orders fail to falsely pass the test?

```mermaid
flowchart TD
    INPUT["Test publishes OrderPlaced"] --> LISTENER["payment.internal listener"]
    LISTENER --> ACTION["PaymentRequestService executes use case"]
    ACTION --> OUTPUT["Publish PaymentRequested"]
    OUTPUT --> CHECK{"Right orderId and amount?"}
    CHECK -->|"Yes"| PASS["Test passes"]
    CHECK -->|"No / no event"| FAIL["Test fails"]
    INPUT -.-> BAD["Only waiting for OrderPlaced again: weak assertion"]
```

In synchronous scenarios with well-formed data, the resulting event usually arrives immediately. For asynchronous processing, conditional waiting with `Scenario` makes tests more stable than choosing an arbitrary fixed `Thread.sleep(...)` duration.

## 8. When a Listener Does Not Publish an Output Event

Not every listener publishes `PaymentRequested`. Some listeners only update database state or call an internal service. In those cases, **do not emit an extra event just to make testing easier**.

Example changing the target of `PaymentRequestService`:

```text
OrderPlaced
    |
    v
PaymentOnOrderPlaced
    |
    v
PaymentRequestService
    |
    v
Persist PaymentRequest(orderId, amount, status=PENDING)
```

An appropriate test will:

1. Publish `OrderPlaced` with a specific `orderId`.
2. Wait until the listener behavior completes if necessary.
3. Read data via an appropriate query API or repository within the module test scope.
4. Assert that **the exact record exists** with matching `orderId`, amount, and `PENDING` status.
5. Test error cases or duplicate events according to business rules.

If using Spring Data JPA, include a **database integration test** to verify mapping, transactions, and commits. Merely checking `verify(requestRepository).save(...)` in a unit test does not prove the record exists after commit.

### Checking State with an Independent Transaction

When a listener runs after commit or asynchronously, the test should not read data inside a transaction that could see uncommitted or rolled-back changes. Choose a setup/verification approach aligned with real transactions and the state-inspection capabilities of the Spring Modulith version in use.

Observing an event does not mean data has been durably written; the test must identify the **business completion point** matching the contract.

## 9. Negative Tests: Invalid Events and When a Listener Should Not Act

With the rule in `PaymentOnOrderPlaced`, events with zero or negative totals must be ignored. The unit test in section 5 tests a negative case quickly and directly.

Table of additional cases to consider:

| Scenario | Expected Outcome | Suitable Test Layer |
| --- | --- | --- |
| `OrderPlaced` with positive total | Payment request is created | Unit + module test |
| Total equals 0 | Payment creation use case not invoked per example rule | Listener unit test, module test if needed |
| Negative total | No payment request created | Unit/module test |
| `null` total | Use case not invoked; real apps may need contract validation | Unit test / validation test |
| Two events with same `orderId` | Handled per idempotency policy; do not create two charges | Integration test and state test |
| Error in payment service | Report error / retry / compensation per design | Module/integration test |
| Event for another order appears in context | Assertion only accepts the `orderId` under test | `Scenario.matching(...)` |

**Do not use “waiting and seeing no event for a few milliseconds” as absolute proof for a negative case.** In an asynchronous system, observing no reaction within a short window might be due to slow scheduling rather than the listener deciding to ignore the event.

For a pure branch like `total.signum() <= 0`, a unit test checking `verifyNoInteractions(requests)` is usually clearer and less flaky. For requirements asserting “no final side effects”, verify the state after a clearly designed processing/transaction boundary.

## 10. How `@EventListener` Differs from `@TransactionalEventListener` in Testing

The listener in the example uses `@EventListener`. Under common mechanics, events are delivered to the listener synchronously on the publishing thread, unless the multicaster or listener is configured otherwise.

When business rules only allow processing after a transaction commits, a listener can use `@TransactionalEventListener`:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Only process after the event-publishing transaction commits.
}
```

This is an **illustrative annotation replacement on the listener method**, not a second listener to register simultaneously.

Key points to understand:

- A standard `@EventListener` receives events according to Spring's multicaster/async configuration.
- `@TransactionalEventListener(AFTER_COMMIT)` binds listener execution to the **after-commit phase** of an associated transaction.
- If there is no active transaction, a transactional listener may **not be triggered** by default, unless an appropriate fallback option is used.
- A test wrapped in a transaction that always rolls back may not trigger the AFTER_COMMIT phase as in production.
- Event publication does not automatically guarantee broker delivery, retries, or exactly-once processing.

To test an after-commit listener, prepare a **stimulus executed inside a transaction that genuinely commits** and verify the listener processes after that boundary. You can also test that a rollback **does not lead to after-commit processing** per business rules. Set up the transaction manager and test environment to match the project; do not blindly apply `Scenario.publish(...)` outside a transaction and conclude the listener is broken when no event appears.

## 11. Handling Asynchrony and Avoiding Flaky Tests

In a module test, an async listener may begin processing after `publishEvent` returns. If the test reads state immediately, results can become **flaky (passing sometimes, failing others)** depending on the machine.

Example prone to flakiness:

```java
events.publishEvent(new OrderPlaced(orderId, total));
Thread.sleep(100); // Does not guarantee the async listener has finished.
// Check state immediately after a guessed wait time.
```

More reliable approaches:

- Use `Scenario` to wait for **the resulting event matching a predicate** when the listener emits an output event.
- If the effect is in the database, wait for the **final state** using polling with an appropriate timeout.
- Use a correlation key like `orderId` to avoid mixing results between events.
- Keep timeouts reasonable and provide clear diagnostic messages when a test times out.
- For negative cases, choose synchronous/unit assertions or verify after a business completion boundary, rather than merely waiting for a short duration.

A slow test should not be “fixed” simply by endlessly increasing timeouts. First check whether the listener is a bean, the event goes through the right context, the transaction committed, and collaborators failed.

## 12. Internal Listeners and Architectural Boundaries

**Testing internal listeners does not mean opening internal classes into the public API.** Good architecture keeps internals where they belong, while cross-module communication goes through events or public contracts.

```mermaid
flowchart LR
    ORDER["ordering.OrderPlaced (public API)"] --> LISTENER["payment.internal.PaymentOnOrderPlaced"]
    LISTENER --> SERVICE["payment.internal.PaymentRequestService"]
    SERVICE --> OUTPUT["payment.PaymentRequested (public API)"]
    TEST["PaymentListenerModuleTests"] -.->|"publish OrderPlaced and assert PaymentRequested"| OUTPUT
```

In Java, the listener takes the `ordering.OrderPlaced` type, creating a **`payment → ordering`** type dependency. Even with event-driven business communication, `ApplicationModules.verify()` can still check:

- Does `ordering.OrderPlaced` belong to the exposed API of the `ordering` module?
- Is `payment` allowed to depend on `ordering` under `allowedDependencies`, if the team declared any?
- Is there a reverse edge `ordering → payment` creating a cycle?
- Does any code in `payment` use a repository or entity from `ordering`'s internal package?

Example separate architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**A green `verify()` does not prove the listener works.** It does not require starting the Spring context or delivering `OrderPlaced` to the listener. That is why both architecture tests and `@ApplicationModuleTest` are needed.

Conversely, a module test where the listener handles events properly can still hide a module referencing another module's internal repository; catching that is the job of `verify()`.

## 13. Spring Application Events Do Not Equal a Message Broker

An internal module can receive events via `ApplicationEventPublisher` and `@EventListener` without using Kafka or RabbitMQ.

| Criterion | In-Process Spring Application Event | Broker Message |
| --- | --- | --- |
| Operating scope | Spring application context/process | Across processes/services or external infrastructure |
| Publishing mechanism | `ApplicationEventPublisher.publishEvent(...)` | Broker producer client/adapter |
| Receiving mechanism | `@EventListener`, `@TransactionalEventListener` | Broker consumer/listener container |
| Serialization/network | Not required by default | Usually involved, per broker and schema |
| Module test | `@ApplicationModuleTest` with `Scenario.publish(...)` | Insufficient to test network/ack/offset |
| Integration test | Can verify context/transactions | Requires broker contract/integration tests when needed |

Therefore, a passing `PaymentListenerModuleTests` only proves **the application event flow has been tested**. It does not verify that a Kafka producer sends to the right topic, serializers are compatible, consumer groups commit offsets, or DLQs function.

If the application has an adapter converting application events into broker messages, you must separately test **the adapter and broker path**. `Testcontainers` or an equivalent test environment can help verify out-of-process components.

## 14. Test Matrix for Internal Listeners

When designing a testing strategy, levels and purposes can be clearly divided:

| Test Type | How It Triggers | Assertion | What Does It Catch? |
| --- | --- | --- | --- |
| Listener unit test | Call `new PaymentOnOrderPlaced(mock)` then `on(event)` | Collaborator called or not called | Conditional branches and simple data mapping |
| `@ApplicationModuleTest` | `Scenario.publish(OrderPlaced)` | `PaymentRequested` with right content | Spring listener registered and reacts via events |
| `ordering` publisher test | Invoke real behavior with `Scenario.stimulate(...)` | `OrderPlaced` actually published | Source use case emits the right event |
| Database integration | Publish event with DB infrastructure | Record/state committed | Persistence, mapping, transactions |
| Transaction/event test | Commit/rollback stimulus | After-commit listener runs or does not run properly | Transaction phases and effects |
| Broker/HTTP integration | Publish/consume through real adapter | Contract, ack, retry, data | External infrastructure integration |
| Architecture test | `ApplicationModules.verify()` | Throws no violations | Module APIs, dependency direction, cycles |
| CI quality gate | Automatically runs appropriate test groups | Required checks pass | Prevents violating/regressive changes before merge |

The core takeaway is **do not substitute one test type for another**. Fast unit tests do not prove Spring registers the listener. `@ApplicationModuleTest` does not prove real transactions or brokers. `verify()` does not prove the listener reacts properly.

## 15. Running Tests in Build and CI

Architecture tests and module tests can run via standard test tasks once the project configures compatible Spring Modulith and JUnit dependencies.

```bash
# Maven Wrapper: run all unit/module tests in the test phase
./mvnw test

# Maven Wrapper: run only the listener module test when debugging
./mvnw -Dtest=PaymentListenerModuleTests test

# Gradle Wrapper: all tests
./gradlew test

# Gradle Wrapper: run only the listener module test
./gradlew test --tests "com.example.shop.payment.PaymentListenerModuleTests"
```

In CI, ensure:

1. `ModuleArchitectureTests` and `PaymentListenerModuleTests` are actually **discovered and executed by the test runner**, not skipped.
2. Async/transaction cases have **reliable fixtures and wait conditions**, avoiding flakiness.
3. Failures in `verify()`, `Scenario` timeouts, or wrong assertions **fail the job**.
4. Key test jobs are configured as **required checks** before merging.
5. After changing an event contract, re-run tests on both `ordering` (publisher) and `payment` (consumer), along with related database/integration tests.

```mermaid
flowchart TD
    PR["Pull request changing listener or event"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Violation"| STOP["CI failed: block merge"]
    ARCH -->|"Pass"| UNIT["Unit test PaymentOnOrderPlaced"]
    UNIT -->|"Fail"| STOP
    UNIT -->|"Pass"| MODULE["PaymentListenerModuleTests + Scenario"]
    MODULE -->|"Fail"| STOP
    MODULE -->|"Pass"| INTEG["Appropriate DB / transaction / broker tests"]
    INTEG -->|"Fail"| STOP
    INTEG -->|"Pass"| PASS["Required checks passed"]
```

If tests are marked `@Disabled`, Maven runs with `-DskipTests`, Gradle excludes the `test` task, or CI swallows exit codes, a green pipeline status does not prove the listener was tested. Inspect JUnit reports and branch protection settings.

## 16. Diagnostic Guide When Listener Tests Fail

Suppose `PaymentListenerModuleTests` fails to observe `PaymentRequested`. Check sequentially:

1. **Bean registration:** does `PaymentOnOrderPlaced` have `@Component` and lie within component scan / module bootstrap scope?
2. **Listener signature:** is the method annotated with `@EventListener` for the exact `OrderPlaced` type?
3. **Spring context:** does the test bootstrap the right `payment` module, avoiding missing `PaymentRequestService` beans?
4. **Payload:** are `orderId` and `total` valid, or were they filtered out by `total <= 0`?
5. **Business collaborator:** did `PaymentRequestService` throw an exception before publishing `PaymentRequested`?
6. **Transaction:** does the listener actually use `@TransactionalEventListener(AFTER_COMMIT)` without an active committed transaction?
7. **Async:** does the listener run off the test thread and fail to finish within the timeout?
8. **Assertion:** did `matching(...)` check the wrong ID or compare with `BigDecimal.equals` causing a scale mismatch?
9. **Wrong test level:** are you checking the event published by the test itself, or expecting a broker to operate in an application-event-only test?

For `BigDecimal`, `equals` considers scale (`1.0` differs from `1.00`), whereas `compareTo(...) == 0` may fit better if business rules only care about numerical value. Choose comparison semantics according to the system's **monetary contract semantics**.

**Do not fix errors by moving the listener to a public package** or increasing timeouts blindly without knowing the root cause. Trace the right testing layer: unit logic, Spring wiring, transactions, database, or external messaging.

## 17. Practice Exercises and Self-Check Questions

**Question 1.** A test calls `new PaymentOnOrderPlaced(requests).on(event)` and verifies `requests.request(...)` was invoked. Can you conclude `@EventListener` is properly registered by Spring?

**Answer:** No. That is a logic unit test; `@ApplicationModuleTest` or a Spring context test is needed to confirm bean registration and event dispatch.

**Question 2.** Why is `scenario.publish(new OrderPlaced(...)).andWaitForEventOfType(OrderPlaced.class)` insufficient to verify the payment listener?

**Answer:** It can observe **the very input event** the test published. You should assert the output event `PaymentRequested` or state created by the listener.

**Question 3.** Which package should `PaymentListenerModuleTests` be placed in to test the `payment` module conventionally?

**Answer:** In `com.example.shop.payment` (or a test location Spring Modulith maps to the `payment` module). The listener can remain package-private inside `payment.internal`.

**Question 4.** `PaymentOnOrderPlaced` ignores events with non-positive totals. What test type suits this branch?

**Answer:** A unit test with a mocked `PaymentRequestService` and `verifyNoInteractions(...)` is a fast, clear choice. If the rule affects persistent state, supplement with an appropriate module/integration test.

**Question 5.** A listener uses `@TransactionalEventListener(AFTER_COMMIT)`. A test publishes an event outside a transaction and sees no reaction. Can you conclude the listener is faulty?

**Answer:** Not yet. You must trigger the stimulus inside a committed transaction and verify transaction phase conditions and listener configuration.

**Question 6.** A listener outputs `PaymentRequested`, but the database does not store a payment request. Does a passing `Scenario` prove persistence works?

**Answer:** No. A database integration test is required to confirm committed state and proper mapping/transactions.

**Question 7.** `verify()` passes, while `PaymentListenerModuleTests` fails due to a missing bean. What different things are the two tests checking?

**Answer:** `verify()` checks static dependencies between modules; `@ApplicationModuleTest` checks Spring context bootstrapping, listeners, and runtime behavior.

**Question 8.** If the `payment` module listens to `ordering.OrderPlaced`, what static dependency direction can be analyzed?

**Answer:** `payment → ordering` because the listener references `ordering`'s event type. The runtime publish direction does not inherently create a reverse edge from `ordering` to `payment`'s internal classes.

**Question 9.** When starting to use Kafka to send events across services, does the Spring listener `@ApplicationModuleTest` replace all broker tests?

**Answer:** No. You must test the Kafka adapter, serializer, consumer, offset/ack, retries, or DLQ as required.

## 18. Checklist Before Merging a Listener to Main

Before accepting changes to an internal listener, check:

- **Boundaries:** the input event belongs to the source module's exposed API; the listener/processor stays in the owning module's internal package.
- **Unit tests:** cover valid cases, invalid cases, and collaborator mapping.
- **Module tests:** `@ApplicationModuleTest` bootstraps the right module; `Scenario.publish(...)` triggers the listener through Spring rather than manual method calls.
- **Assertions:** check the **resulting event or state created by the listener**, with specific correlation keys and content.
- **Transactions:** know whether the listener runs synchronously, asynchronously, or after commit; set up the test at the right timing without masking rollback bugs.
- **Data:** if the listener writes to a database, have integration tests with real state and commits.
- **External messaging:** if there is a broker/gateway, have dedicated contract and integration tests.
- **Architecture:** `ApplicationModules.verify()` protects dependency directions, internal APIs, and cycles.
- **CI:** appropriate unit/module/architecture/integration tests run automatically and act as required checks when needed.

**Key takeaway:** Testing module-internal listeners does not require turning listeners into public APIs. Use **unit tests in the same package** for small logic, and **`@ApplicationModuleTest` combined with `Scenario.publish(...)`** to verify Spring genuinely delivers events to the listener and produces observable reactions. Add transaction, data, and broker tests when needed, while maintaining `ApplicationModules.verify()` and CI quality gates to prevent both architectural errors and behavioral regressions.
