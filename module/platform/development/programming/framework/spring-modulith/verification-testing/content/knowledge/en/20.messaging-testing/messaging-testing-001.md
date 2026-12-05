# Triggering Behavior with Application Events in Spring Modulith

## 1. Why Start a Test with an Event?

In a Spring Modulith application, the `ordering` module can publish an `OrderPlaced` event when an order is confirmed; the `payment` module receives that event and initiates a payment request. The two modules do not necessarily call each other's implementation directly. An **application event** becomes a business signal to trigger behavior on the receiving module's side.

When testing this flow, the key question is not only “was the event published?” but also **“when receiving the right event, does the consuming module perform the expected reaction?”**. A messaging test can proactively publish `OrderPlaced`, then wait for and verify `PaymentRequested` or a business state created by the listener.

This lesson belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. Within the scope of this course, `ApplicationModules.verify()` protects the static architecture; `@ApplicationModuleTest` and the `Scenario` utility help test module behavior; event, database, integration, and CI quality gate testing provide guarantees that static dependency checks cannot offer.

**Objectives after this lesson:**

- Understand how publishers, application events, and listeners interact in Spring.
- Know when to use `ApplicationEventPublisher.publishEvent(...)`, and when to use `Scenario.publish(...)` or `Scenario.stimulate(...)` in a test.
- Write `@ApplicationModuleTest` to **trigger a listener with an event** and **verify the outcome produced by the listener**.
- Distinguish internal Spring events from messages sent via Kafka/RabbitMQ or external services.
- Recognize risks related to transactions, asynchronous processing, duplicate events, and tests that only “see the event published by the test itself”.
- Combine event tests with `ApplicationModules.verify()`, database/integration tests, and CI.

## 2. The Publish–Subscribe Model Across Modules

Consider a retail application:

```text
com.acme.shop
├── ShopApplication.java
├── ordering
│   ├── OrderApplicationService.java
│   └── OrderPlaced.java
└── payment
    ├── PaymentRequested.java
    └── internal
        └── PaymentOnOrderPlaced.java
```

Suppose `ordering` is responsible for confirming orders and publishing events. `payment` is responsible for receiving events and preparing payment requests.

```mermaid
sequenceDiagram
    participant Client as User
    participant Ordering as ordering
    participant Bus as Spring ApplicationEventPublisher
    participant Payment as payment
    Client->>Ordering: Confirm order
    Ordering->>Bus: publishEvent(OrderPlaced)
    Bus->>Payment: Deliver OrderPlaced to listener
    Payment->>Bus: publishEvent(PaymentRequested)
    Note over Ordering,Payment: Test observes the outcome produced by the listener
```

The diagram illustrates an **event flow within the Spring application context**, without assuming a message broker, durable queue, or asynchronous execution by default.

| Role | Example Component | Responsibility |
| --- | --- | --- |
| Publisher | `OrderApplicationService` | Executes `ordering` behavior and publishes `OrderPlaced`. |
| Event | `OrderPlaced` | Carries the business event that occurred, as a public contract. |
| Listener | `PaymentOnOrderPlaced` | Receives the event and triggers `payment` logic. |
| Observable outcome | `PaymentRequested` | Allows the test to verify that the listener produced the expected effect. |
| Test harness | `@ApplicationModuleTest`, `Scenario` | Sets up module scope, triggers behavior, waits for and verifies outcomes. |

An event should not be treated as a regular service call: the publisher typically does not need to know which consuming module will receive it. However, the **listener** module referencing the publisher module's event type still has a **Java type dependency** on that module's public API.

## 3. Defining Events as Business Contracts

Place the `OrderPlaced` event in the root package of `ordering` so other modules can reference it through the default API:

```java
// src/main/java/com/acme/shop/ordering/OrderPlaced.java
package com.acme.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(UUID orderId, BigDecimal total) {
}
```

In the `payment` module, define the resulting event:

```java
// src/main/java/com/acme/shop/payment/PaymentRequested.java
package com.acme.shop.payment;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentRequested(UUID orderId, BigDecimal amount) {
}
```

The `record` types above are **example contracts**; a real system needs appropriate validation rules, identifier types, currency units, versioning, and security policies.

Some event design principles:

- **Name according to business meaning:** `OrderPlaced` expresses what happened; `PaymentRequested` expresses a request for further processing.
- **Avoid leaking implementation details:** do not pass `OrderJpaEntity` or `OrderRepository` from internal packages to other modules.
- **Prefer immutable and minimal data:** IDs, amounts, or necessary attributes; avoid putting an entire JPA object graph into the payload.
- **Consider contract changes:** if multiple listeners depend on an event type, changing its fields or semantics can affect multiple modules.

These principles help Spring Modulith verify boundaries via public APIs while reducing coupling when testing or deploying listeners.

## 4. Publisher Emitting Events from Business Behavior

`ordering` can use Spring Framework's `ApplicationEventPublisher`:

```java
// src/main/java/com/acme/shop/ordering/OrderApplicationService.java
package com.acme.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ApplicationEventPublisher events;

    public OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void confirm(UUID orderId, BigDecimal total) {
        // In a real application: validate, save the order, and apply business rules.
        events.publishEvent(new OrderPlaced(orderId, total));
    }
}
```

Here `publishEvent(...)` emits the event object into the Spring application events mechanism. The publisher **does not directly call** `PaymentOnOrderPlaced` and does not need to import any class belonging to the `payment` module.

**Note on example scope:** `confirm(...)` intentionally omits database logic, order status, and transactions. If business rules require publishing the event only after saving the order succeeds, place the publish call at the appropriate point in the transaction and test the rollback case as well.

In module design, a useful consequence is that `ordering` may have no static dependency edge `ordering → payment`. `payment` uses the `OrderPlaced` type from `ordering`, so the dependency edge (if detected by the analyzer) is `payment → ordering`.

## 5. Listener Receiving and Triggering a Reaction

In the `payment` module, a listener receives `OrderPlaced` and publishes `PaymentRequested` to represent the next step:

```java
// src/main/java/com/acme/shop/payment/internal/PaymentOnOrderPlaced.java
package com.acme.shop.payment.internal;

import com.acme.shop.ordering.OrderPlaced;
import com.acme.shop.payment.PaymentRequested;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentOnOrderPlaced {

    private final ApplicationEventPublisher events;

    PaymentOnOrderPlaced(ApplicationEventPublisher events) {
        this.events = events;
    }

    @EventListener
    void on(OrderPlaced event) {
        events.publishEvent(
                new PaymentRequested(event.orderId(), event.total())
        );
    }
}
```

In this example, `@EventListener` registers the method as a listener in the Spring context. When `OrderPlaced` is published and the listener runs, it creates **another event**, allowing the test to verify `payment`'s reaction without accessing internal implementation classes.

This model illustrates an orchestration step, **not a complete payment gateway**. In a real system, the listener typically calls a service owned by `payment` to persist the payment request or interact with a payment gateway. Tests should verify the business effect the module promises to deliver, not merely that a Java method was invoked.

### Default Synchronous Mechanism and Special Cases

With a standard `@EventListener`, the listener is normally invoked **synchronously** on the thread publishing the event, unless the application changes the multicaster mechanism or configures asynchronous execution. Do not assume that Spring events automatically imply queues, asynchronous processing, retries, or durable delivery.

If a listener uses `@Async` or `@TransactionalEventListener`, the trigger conditions and timing for observing results will differ. Those aspects must be tested according to the actual configuration in subsequent sections.

## 6. Triggering with `Scenario.publish(...)` in `@ApplicationModuleTest`

This is the appropriate approach when you want to test the **event-receiving module** without spinning up the entire workflow of the publishing module.

Place the test in the `com.acme.shop.payment` package so the bootstrap scope targets the `payment` application module:

```java
// src/test/java/com/acme/shop/payment/PaymentMessagingTests.java
package com.acme.shop.payment;

import com.acme.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentMessagingTests {

    @Test
    void orderPlacedTriggersPaymentRequest(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000");

        scenario.publish(new OrderPlaced(orderId, amount))
                .andWaitForEventOfType(PaymentRequested.class)
                .matching(event ->
                        event.orderId().equals(orderId)
                                && event.amount().compareTo(amount) == 0)
                .toArrive();
    }
}
```

Test flow:

1. `@ApplicationModuleTest` initializes the test context for the `payment` module according to Spring Modulith's bootstrap scope.
2. `Scenario` is provided to the test to drive the stimulus and track outcomes.
3. `scenario.publish(new OrderPlaced(...))` **injects the input event** into the Spring application event mechanism.
4. `PaymentOnOrderPlaced` receives the event and publishes `PaymentRequested`.
5. `andWaitForEventOfType(PaymentRequested.class)` waits for the **listener's output event**.
6. `matching(...)` filters by `orderId` and `amount` to avoid accepting an unrelated event.
7. `toArrive()` completes the outcome assertion; if the condition is not met within the wait timeout, the test fails.

The test does not need to import `PaymentOnOrderPlaced` because the listener is an internal implementation; it interacts through **public event contracts**.

**Version note:** `Scenario` APIs and test configurations must match the project's Spring Modulith version. The example above illustrates common usage; ensure the `spring-modulith-starter-test` dependency and test runtime are properly configured.

### Why Check a Different Event Than the One Published by the Test?

A weak check:

```java
scenario.publish(new OrderPlaced(orderId, amount))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArrive();
```

This risks only verifying that **the event the test itself just published** appeared, without proving that the `payment` listener did anything. To test event-handling behavior, observe **`PaymentRequested`** or the business state created by the listener.

If a listener only writes to the database without publishing an output event, observe the changed state with an appropriate test; do not invent a dummy second event just for assertion convenience.

## 7. Triggering Real Behavior with `Scenario.stimulate(...)`

There are two types of tests to distinguish:

- **Consumer test:** publishes `OrderPlaced` directly to check whether `payment` reacts properly.
- **Publisher test:** invokes the **real behavior** of `ordering` and then verifies that this behavior published `OrderPlaced`.

With `OrderApplicationService` above, we can test the publishing side:

```java
// src/test/java/com/acme/shop/ordering/OrderingMessagingTests.java
package com.acme.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderingMessagingTests {

    @Autowired
    OrderApplicationService orders;

    @Test
    void confirmPublishesOrderPlaced(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        BigDecimal total = new BigDecimal("125000");

        scenario.stimulate(() -> orders.confirm(orderId, total))
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event ->
                        event.orderId().equals(orderId)
                                && event.total().compareTo(total) == 0)
                .toArrive();
    }
}
```

Here the stimulus is the `orders.confirm(...)` call, **not** a `scenario.publish(new OrderPlaced(...))` pre-built by the test. Therefore, the test verifies that `OrderApplicationService` actually published an event matching the invoked business behavior.

```mermaid
flowchart LR
    CMD["Scenario.stimulate: call confirm()"] --> SVC["ordering.OrderApplicationService"]
    SVC --> PUB["Publish OrderPlaced"]
    PUB --> OBS["Scenario waits for OrderPlaced"]
    OBS --> ASSERT["Match orderId and total"]
```

If `confirm(...)` in a real application includes repositories and transactions, you must set up input data and check appropriate publish conditions, such as **not publishing the event when order confirmation fails**.

## 8. Choosing What to Assert to Avoid False-Green Tests

A reliable event test must check **the exact outcome produced by the triggered behavior**. Observation levels:

| Scenario | Stimulus | What to Assert | What Not to Assert Alone |
| --- | --- | --- | --- |
| `ordering` module confirms order | Call `orders.confirm(...)` | `OrderPlaced` with right ID, payload, and publish condition | Only asserting the service does not throw an exception |
| `payment` module receives event | Publish `OrderPlaced` | `PaymentRequested` or persisted payment request | Only receiving back the `OrderPlaced` published by the test |
| Listener updates DB | Publish business event | Record state changes as expected | Only verifying a mock method call when persistence must be proven |
| Listener calls external API | Publish event | Request contract, call count, error/timeout handling | Only verifying that the input event arrived |
| Asynchronous listener | Publish event | Final outcome within a reasonable timeout | `Thread.sleep(...)` assuming it is always enough time |

Three levels of assurance must be distinguished:

1. **The event was published**.
2. **The listener ran and produced a reaction**.
3. **The business effect completed, was durably persisted, or was sent to an external system**.

An assertion at level 1 cannot replace the other two levels. Test scope must be clearly designed to avoid turning an event published by the test itself into proof of business execution.

### Observing State Instead of an Output Event

Some listeners do not publish `PaymentRequested` and instead only call a service to persist to the database. In that case, the test can verify that a repository query finds a corresponding `PaymentRequest`, or verify a result from `payment`'s public read API.

Organize data fixtures, transactions, and Spring context scope appropriately; if the operation is asynchronous, use a conditional waiting mechanism (polling with timeout) instead of an arbitrary `Thread.sleep`.

`Scenario` supports waiting for events/states according to the corresponding version's API. When you need to verify real database effects, use module tests or integration tests to inspect that state directly; do not assume “event arrived” means “transaction committed”.

## 9. Transactions and When Listeners Are Triggered

### 9.1. Differences Between `@EventListener` and `@TransactionalEventListener`

The example above uses a regular `@EventListener`. A listener that should only process **after the order-saving transaction succeeds** can be defined differently:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Process after the event-publishing transaction commits successfully.
}
```

This is an **illustration of the annotation on a listener method**; in a real application the method must belong to a Spring-managed component with properly configured dependencies and transactions.

`@TransactionalEventListener` with the `AFTER_COMMIT` phase is triggered when the associated transaction completes its commit. **If there is no active transaction**, the listener may not be invoked by default (unless `fallbackExecution` is configured otherwise). If a test uses a transaction that is always rolled back, the after-commit phase may also fail to execute as expected.

Therefore, when testing an after-commit listener:

- Create a scenario that publishes the event inside a **transaction that actually commits**.
- Ensure input/output data is not hidden by the test's own transaction.
- Use transaction control capabilities of the test framework or `Scenario` appropriate for your version.
- Also test the case where **a rollback must not lead to after-commit side effects** if that is a business rule.

Do not conclude “the listener is broken” just because a test published an event outside a transaction and a listener declared with `@TransactionalEventListener(AFTER_COMMIT)` did not run.

### 9.2. Events Do Not Automatically Mean Delivery Guarantees

For application events within a single Spring process, calling `publishEvent` **does not automatically guarantee** retries, dead-letter queues, exactly-once delivery, or durable event storage. Those properties require additional mechanisms and proper configuration.

Spring Modulith provides capabilities to support handling publications and listeners under the modular model. However, tests must verify the **configured behavior and guarantees required by the product**, rather than inferring them from annotation names.

## 10. Asynchrony and Conditional Waiting

When a listener executes asynchronously, publishing an event may return **before** the consumer behavior completes. A test written by calling the publisher and immediately reading data easily becomes flaky.

Example to avoid:

```java
scenario.publish(new OrderPlaced(orderId, amount));
Thread.sleep(200); // Does not guarantee the listener has finished
// Assert state immediately after a guessed wait time.
```

Drawbacks: slower CI machines may need more time than local machines; conversely, fixed waits make tests unnecessarily slow.

Prefer `Scenario` and conditional waiting methods:

```java
scenario.publish(new OrderPlaced(orderId, amount))
        .andWaitForEventOfType(PaymentRequested.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

This approach **waits for the event matching the condition**, rather than guessing a delay. Set an appropriate timeout for the environment and processing type; do not simply increase timeouts to mask an unregistered listener or an uncommitted transaction.

If the outcome to verify is a **committed record**, prefer waiting for the state to be recorded and inspecting it from an independent read transaction when needed. An event may be emitted before data becomes visible in another transaction.

## 11. Distinguishing Spring Application Events from Broker Messaging

The chapter is named **Messaging testing**, but it is necessary to distinguish **in-application events** from **messages sent to a broker**.

| Aspect | Spring Application Event | Kafka/RabbitMQ or Other Broker |
| --- | --- | --- |
| Underlying channel | `ApplicationEventPublisher` mechanism inside Spring context | External messaging infrastructure / separate process |
| Does publisher know specific consumer? | Usually not required | Usually does not need to know the specific consuming service |
| Requires serializer/network? | Not by default | Yes, depending on broker and payload format |
| Durable delivery? | Not automatically guaranteed | Depends on broker, producer, consumer, configuration |
| Small-scope tests | `@ApplicationModuleTest` + `Scenario` | Mock/contract tests or real broker tests |
| End-to-end tests | Test listener, transaction, and state | Test publish/consume, schema, offset/ack, retry, DLQ |

A `Scenario.publish(new OrderPlaced(...))` test verifies behavior **when the event enters the Spring application context**. It **does not prove** that a Kafka producer serialized correctly, the broker received the message, the consumer group handled offsets, or the DLQ works.

If the system forwards application events to a broker via an adapter, you must test the **adapter boundary** and run integration tests with an appropriate broker. `Testcontainers` can help when real infrastructure must be started in tests; this is a complement, not a function of `ApplicationModules.verify()`.

## 12. Combining `ApplicationModules.verify()` with Event Tests

An architecture may have type dependencies such as:

```mermaid
flowchart LR
    O["ordering: publishes OrderPlaced"] --> E["OrderPlaced (ordering API)"]
    P["payment.internal.PaymentOnOrderPlaced"] -->|"type reference"| E
    P --> R["PaymentRequested (payment API)"]
```

For `ApplicationModules.verify()`:

- The `payment` listener references the `ordering.OrderPlaced` type, so it can create a static dependency edge **`payment → ordering`**.
- `ordering` does not need to import `payment`'s implementation to publish the event.
- Event types must reside in the exported API according to module structure (or a deliberately exposed named interface).
- If `allowedDependencies` is declared, the `payment → ordering` direction must be permitted.
- Do not introduce a reverse dependency cycle from `ordering` to `payment` if architectural rules forbid it.

Example JUnit architecture test:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesStayValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**Division of responsibilities across tests:**

- `verify()` checks whether **modules depend in the right direction and on the right APIs**.
- `@ApplicationModuleTest` with `Scenario` checks whether **events trigger the right behavior inside a module**.
- Database/integration tests check **real data, transactions, and infrastructure**.

A project can **pass `verify()` while an event listener does not run**, or pass an event test in a small scope while external systems fail. Keep all these test types.

## 13. Layered Testing Strategy and CI

For the `OrderPlaced → PaymentRequested` flow, an appropriate test matrix is:

| Goal | Test Type | Key Assertion |
| --- | --- | --- |
| Protect inter-module dependencies | `ApplicationModules.verify()` | No cycles, no internal API access, compliant `allowedDependencies`. |
| Prove publisher emits event | `@ApplicationModuleTest` for `ordering` | Calling `confirm(...)` produces the right `OrderPlaced`. |
| Prove consumer reacts | `@ApplicationModuleTest` for `payment` with `Scenario.publish` | `PaymentRequested` arrives or appropriate payment state is produced. |
| Ensure listener runs after commit | Transaction/event test | Commit triggers listener; rollback causes no unintended side effects. |
| Ensure payment request persistence | Database integration test | Record has right ID, amount, status, and transaction. |
| Broker/payment gateway integration | Contract/integration test | Messages, requests, retries, idempotency, external errors handled properly. |
| Prevent regressions on pull requests | CI required checks | Mandatory tests actually execute and pass. |

Tests can be executed via build tools:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

For CI to truly block merges when event tests or architecture tests fail, configure the appropriate jobs as **required checks** on protected branches. A workflow that exists but does not run the tests, gets skipped, or only logs exceptions is not a reliable quality gate.

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["JUnit: ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Block merge"]
    ARCH -->|"Pass"| MODULE["Ordering and payment @ApplicationModuleTest"]
    MODULE -->|"Fail"| BLOCK
    MODULE -->|"Pass"| INTEG["Transaction, DB, broker/gateway integration tests"]
    INTEG -->|"Fail"| BLOCK
    INTEG -->|"Pass"| READY["Required checks passed"]
```

When changing an event contract or module boundary, run tests on both the **publisher** and **consumer** sides, not only the test of the class just edited.

## 14. Common Mistakes When Triggering with Application Events

| Symptom | Possible Cause | Approach |
| --- | --- | --- |
| Test publishes `OrderPlaced` but listener does not run | Listener is not a bean, not bootstrapped in the module test, wrong annotation | Check `@ApplicationModuleTest` scope and Spring context. |
| `Scenario` only sees `OrderPlaced` | Test is observing the event it published itself | Assert `PaymentRequested` or state created by the listener. |
| `@TransactionalEventListener` does not run | No committed transaction or test rolls back | Create a stimulus with a proper transaction and verify AFTER_COMMIT. |
| Flaky test (passes sometimes, fails others) | Asynchronous listener, assertion checks too early | Wait conditionally for event/state, avoid fixed `Thread.sleep`. |
| Event is right but DB has no record | Listener has not committed yet, separate transaction, or save logic failed | Inspect transaction/state via integration tests. |
| Multiple events exist and test catches the wrong one | No correlation/order ID filtering | Use `matching(...)` and inspect related payload. |
| Listener triggered twice | Redelivery, duplicate publication, non-idempotent consumer | Test duplicate events and design idempotency as required. |
| Module test passes but Kafka consumer does not receive | Only tested Spring application event, not broker | Add integration/contract tests for adapter/broker. |
| Architecture test passes but behavior is wrong | `verify()` only checks static dependencies | Maintain `Scenario`, module, event, DB, and integration tests. |

### A Useful Diagnostic Sequence

When the `orderPlacedTriggersPaymentRequest` test does not observe `PaymentRequested`, check in order:

1. Is `PaymentOnOrderPlaced` created as a Spring bean in the module test?
2. Is `OrderPlaced` published through the same application context the listener is listening on?
3. Does the listener use `@EventListener` or `@TransactionalEventListener`? Does it require a transaction commit?
4. If using `@Async`, does the test wait for the result properly?
5. Did the listener throw an exception, get rolled back, or fail to publish an output event?
6. Does the `matching(...)` predicate check the expected ID and payload?

Simply increasing the timeout will not fix an unregistered listener or an incorrect transaction configuration.

## 15. Self-Check Exercises

**Exercise 1.** A test runs `scenario.publish(new OrderPlaced(id, amount))` and waits for `OrderPlaced` itself. Has the test proven that the payment listener processed it properly?

**Answer:** No. The test may only be observing the event it published itself. It should wait for `PaymentRequested`, check payment state, or verify another effect created by the listener.

**Exercise 2.** To test that `OrderApplicationService.confirm(...)` actually publishes `OrderPlaced`, should you choose `publish` or `stimulate`?

**Answer:** Use `Scenario.stimulate(() -> orders.confirm(...))` to invoke the real behavior, then wait for and verify `OrderPlaced`. `publish` is more suitable when injecting an event directly into a consumer module.

**Exercise 3.** `payment` has a listener `on(OrderPlaced event)`, while `ordering` references no classes in `payment`. Which way does the static dependency edge point?

**Answer:** `payment → ordering` because the listener references the `ordering.OrderPlaced` type. The runtime event publishing path does not mean the publisher depends on the consumer's implementation.

**Exercise 4.** A listener is switched to `@TransactionalEventListener(AFTER_COMMIT)`, and a test only publishes an event outside any transaction and observes nothing. Can you conclude the listener is broken?

**Answer:** No. Under default configuration, an after-commit listener requires an appropriate committed transaction. You must set up the test transaction properly before evaluating behavior.

**Exercise 5.** An `@ApplicationModuleTest` with `Scenario` passed. Can you claim that the Kafka broker, serializer, and DLQ are working properly?

**Answer:** No. An application event test in the Spring context does not automatically verify sending/receiving through a real broker. Corresponding adapter, broker, and contract tests are needed.

**Exercise 6.** When an event consumer processes asynchronously, why should you not use `Thread.sleep(100)` before asserting?

**Answer:** Execution time varies by machine, scheduling, and CI load. You should wait for the appropriate business condition or event with a clear timeout.

**Exercise 7.** `verify()` passes, but a listener is not injected in the Spring context. What kind of test helps detect this?

**Answer:** `@ApplicationModuleTest` or a Spring context integration test that verifies bean wiring and listener behavior. `verify()` does not start the context to confirm bean existence.

## 16. Project Adoption Checklist

When designing a test that “triggers behavior with application events”, confirm:

- **Input:** the event is a public business contract with the right ID/payload and respects module boundaries.
- **Stimulus:** use `Scenario.publish` to test consumers or `Scenario.stimulate` to test producers via real behavior.
- **Output:** assert the event **produced by the listener**, business state, or meaningful effect; do not merely assert the event published by the test itself.
- **Context:** `@ApplicationModuleTest` bootstraps the right module, with required listeners and dependencies instantiated as beans.
- **Timing:** know clearly whether the listener is synchronous, asynchronous, or after-commit; wait according to the appropriate condition.
- **Reliability:** test error cases, duplicate events, idempotency, and transactions when required by business rules.
- **Scope:** distinguish in-process Spring application events from out-of-process message brokers.
- **Architecture:** maintain `ApplicationModules.verify()` to block wrong dependency directions, module cycles, and internal API access.
- **CI:** run architecture tests, module/event tests, and necessary integration tests as required checks.

**Key takeaway:** Triggering behavior with application events in Spring Modulith means **emitting an intentional stimulus and verifying the observable reaction of the receiving module**. `Scenario.publish(...)` helps isolate consumers; `Scenario.stimulate(...)` helps verify events produced by real business logic. Combine `@ApplicationModuleTest` with `ApplicationModules.verify()`, transaction tests, database tests, and broker/gateway integration tests to protect both architectural boundaries and messaging behavior in CI.
