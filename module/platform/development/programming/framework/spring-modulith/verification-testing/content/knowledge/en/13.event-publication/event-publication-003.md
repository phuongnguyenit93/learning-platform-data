# Transactional Event Listeners in Module Tests

## 1. The Problem to Solve

A Spring Modulith module can publish a business event inside a transaction, yet the receiving module should only process that event **after the data changes have successfully committed**. In Spring Framework, `@TransactionalEventListener` provides the mechanism to bind event handling to transaction phases. In Spring Modulith, `@ApplicationModuleTest` isolates a module to test that behavior without starting the entire cross-module use case.

The most common pitfall is: **"Having called `publishEvent(...)`" does not mean "the `AFTER_COMMIT` listener ran."** A test may observe that the event was published, while the listener was never triggered because the transaction has not committed yet, rolled back, or did not exist.

E-commerce example:

- The `order` module places an order and publishes `OrderPlaced`.
- The `audit` module persists a record when it receives `OrderPlaced`.
- Requirement: do not persist the audit record if the order placement transaction fails.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, this case connects three capabilities: verifying module boundaries with `ApplicationModules`, testing behavior with `@ApplicationModuleTest`, and protecting event/database flows with CI quality gates.

### After This Lesson, You Can

1. Explain the differences between `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
2. Understand the `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION` phases.
3. Write module tests that genuinely **commit** or **roll back** a transaction to observe the listener.
4. Distinguish testing the publishing module with `PublishedEvents` from testing the receiving module via observable side effects.
5. Avoid pitfalls caused by `@Transactional` on tests, nested transactions, asynchronous listeners, and post-commit database writes.
6. Integrate architecture tests, event publication tests, and integration tests into CI.

## 2. Fundamentals: How Transactions Control Listener Execution Timing

### 2.1. @EventListener and @TransactionalEventListener

`ApplicationEventPublisher.publishEvent(event)` publishes an object to Spring's event infrastructure. With default configuration, `@EventListener` is invoked synchronously during event dispatch; if the publisher is inside a transaction, the listener typically executes **before the transaction finishes**.

`@TransactionalEventListener` binds execution to a transaction phase:

| Phase | Meaning | When to use |
| --- | --- | --- |
| `BEFORE_COMMIT` | Invoked before commit. | Checks or work that must happen as part of the commit process. |
| `AFTER_COMMIT` (**default**) | Runs only after the transaction commits successfully. | Creating audit records, downstream processing based on confirmed data. |
| `AFTER_ROLLBACK` | Runs when the transaction rolls back. | Recording or reacting to a rollback scenario, if appropriate. |
| `AFTER_COMPLETION` | Runs after the transaction completes, regardless of commit or rollback. | Cleanup or observing completion status. |

Example of a listener receiving an event after commit:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderPlacedListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // Perform work after the source transaction commits.
    }
}
~~~

Specifying `AFTER_COMMIT` in this example improves readability; it is already the default phase. Unlike a standard listener, this method **does not execute immediately at the moment the event is published**.

By default, `fallbackExecution = false`. If `publishEvent` is called when **no transaction is active**, the transactional listener is not invoked. You can enable `fallbackExecution = true` when business semantics intentionally allow execution outside a transaction, but you should never enable it just to make a test "green": it can mask transaction design bugs.

### 2.2. Execution Flow on Commit and Rollback

~~~mermaid
sequenceDiagram
    participant UseCase as OrderService
    participant Tx as Transaction Manager
    participant Events as Event Publisher
    participant Listener as Transactional Listener
    participant DB as Database

    UseCase->>Tx: Begin transaction
    UseCase->>DB: Save order
    UseCase->>Events: publishEvent(OrderPlaced)
    Note over Events,Listener: Register AFTER_COMMIT callback
    alt Commit succeeds
        Tx->>DB: COMMIT
        Tx->>Listener: Invoke AFTER_COMMIT listener
        Listener->>DB: Write audit in a new transaction
    else Rollback
        Tx->>DB: ROLLBACK
        Note over Listener: AFTER_COMMIT listener does not run
    end
~~~

Key takeaway: the event may be **published** during the source transaction, whereas the `AFTER_COMMIT` listener is only **executed** after commit. The diagram shows causality; exact callback ordering is determined by the transaction manager and listener type.

### 2.3. Why Post-Commit Database Writes Require Care

A subtle bug is writing directly to the database inside `@TransactionalEventListener(AFTER_COMMIT)` expecting all changes to commit automatically. At this phase, the source transaction has already committed, yet transaction resources such as connections or persistence contexts may still be bound to the thread. Data access can attach to stale resources and **have no new commit** for the changes just performed.

If the listener needs to persist new data, a clear option is to call **a separate service bean** annotated with:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void saveAudit(...) {
    // Persist data in an independent transaction.
}
~~~

`REQUIRES_NEW` starts a fresh transaction, isolated from the already-completed source transaction. Place the method on a **different bean**: calling `this.saveAudit(...)` on the same object can bypass the Spring proxy, causing `@Transactional` not to take effect as expected.

With Spring Modulith, `@ApplicationModuleListener` is a commonly used convenience annotation that combines transactional event handling, asynchronous execution, and a new transaction. These two implementations are **alternatives**; avoid registering two listeners doing the same job if it would cause duplicate processing.

## 3. Complete Example: order Publishes the Event, audit Listens After Commit

Assume a Spring Boot application with root package `com.example.shop`, application class `ShopApplication`, Spring Modulith along with JPA and a transaction manager. Under default detection, the direct sub-packages `order` and `audit` are two application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── order
│   ├── OrderService.java
│   └── events
│       ├── OrderPlaced.java
│       └── package-info.java
└── audit
    ├── package-info.java
    ├── OrderAuditListener.java
    ├── AuditWriter.java
    ├── AuditEntry.java
    └── AuditEntryRepository.java
~~~

### 3.1. The Event as the Public API of the order Module

File `order/events/OrderPlaced.java`:

~~~java
package com.example.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {}
~~~

File `order/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
~~~

The event payload carries only the identifier and occurrence timestamp, without exposing `OrderEntity` or internal repositories to `audit`. The named interface exposes the `order.events` package as part of the contract other modules are permitted to use.

### 3.2. The order Module Publishes the Event Inside a Transaction

File `order/OrderService.java`:

~~~java
package com.example.shop.order;

import com.example.shop.order.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void place(UUID orderId) {
        // Real application: validate business rules and persist order to DB.
        events.publishEvent(new OrderPlaced(orderId, Instant.now()));
    }
}
~~~

This example omits repository code to focus on the event. In a real application, the `place` transaction must include persisting the order state; if persistence fails and the transaction rolls back, the `AFTER_COMMIT` listener will not run.

### 3.3. The audit Module Declares Dependency Restrictions

File `audit/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.example.shop.audit;
~~~

The `audit` module is allowed to import event types from the `events` named interface, but must not directly access internal implementation packages of `order`. This is a static constraint, independent of whether the listener runs.

### 3.4. Writing the Audit Record in a New Transaction

File `audit/AuditEntry.java`:

~~~java
package com.example.shop.audit;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import java.time.Instant;
import java.util.UUID;

@Entity
class AuditEntry {

    @Id
    private UUID orderId;
    private Instant occurredAt;

    protected AuditEntry() {} // JPA requires a no-arg constructor.

    AuditEntry(UUID orderId, Instant occurredAt) {
        this.orderId = orderId;
        this.occurredAt = occurredAt;
    }
}
~~~

File `audit/AuditEntryRepository.java`:

~~~java
package com.example.shop.audit;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface AuditEntryRepository extends JpaRepository<AuditEntry, UUID> {}
~~~

File `audit/AuditWriter.java`:

~~~java
package com.example.shop.audit;

import com.example.shop.order.events.OrderPlaced;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class AuditWriter {

    private final AuditEntryRepository entries;

    AuditWriter(AuditEntryRepository entries) {
        this.entries = entries;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void record(OrderPlaced event) {
        entries.save(new AuditEntry(event.orderId(), event.occurredAt()));
    }
}
~~~

`AuditWriter` is a separate bean so calls from the listener pass through the Spring proxy and start a new transaction. In this example, `orderId` is the primary key so each order has at most one audit record. This is a simplified sample data model; real business logic may require an `eventId`, unique constraints, or concurrency controls to safely handle duplicate publications.

### 3.5. Listener Executing After Commit

File `audit/OrderAuditListener.java`:

~~~java
package com.example.shop.audit;

import com.example.shop.order.events.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderAuditListener {

    private final AuditWriter writer;

    OrderAuditListener(AuditWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        writer.record(event);
    }
}
~~~

This is a **synchronous transaction-phase listener** under the default event multicaster configuration. When the source transaction commits, Spring calls `on`, and `AuditWriter.record` runs a new transaction to save the audit entry. If the source transaction rolls back, `on` is not invoked.

**Reliability note:** "after commit" does not mean saving the audit and committing the order form a single atomic transaction. If auditing fails after the order has already committed, the source transaction cannot simply be rolled back retroactively. For business flows requiring recovery/retry on failure, consider the Event Publication Registry and an appropriate reprocessing mechanism.

## 4. Writing an @ApplicationModuleTest for a Transactional Listener

The first goal is to test the **receiving `audit` module** in isolation. Place the test class in package `com.example.shop.audit`:

~~~java
package com.example.shop.audit;

import com.example.shop.order.events.OrderPlaced;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class AuditEventListenerTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager txManager;
    @Autowired AuditEntryRepository entries;

    private TransactionTemplate transactions;

    @BeforeEach
    void setUp() {
        entries.deleteAll();
        transactions = new TransactionTemplate(txManager);
    }

    @Test
    void writesAuditOnlyAfterCommit() {
        UUID orderId = UUID.randomUUID();
        var event = new OrderPlaced(orderId, Instant.now());

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(event);
            // Transaction not committed yet: AFTER_COMMIT has not run.
            assertThat(entries.existsById(orderId)).isFalse();
        });

        // TransactionTemplate has committed once the callback returns.
        assertThat(entries.existsById(orderId)).isTrue();
    }

    @Test
    void doesNotWriteAuditOnRollback() {
        UUID orderId = UUID.randomUUID();
        var event = new OrderPlaced(orderId, Instant.now());

        transactions.executeWithoutResult(status -> {
            publisher.publishEvent(event);
            status.setRollbackOnly();
        });

        assertThat(entries.existsById(orderId)).isFalse();
    }

    @Test
    void ignoresEventWhenNoTransactionIsActive() {
        UUID orderId = UUID.randomUUID();

        publisher.publishEvent(new OrderPlaced(orderId, Instant.now()));

        // Default fallbackExecution = false.
        assertThat(entries.existsById(orderId)).isFalse();
    }
}
~~~

This test snippet assumes JPA configuration and an available test database (such as an embedded test database) along with a `PlatformTransactionManager`. `@ApplicationModuleTest` does not automatically supply every driver, schema, or fixture an application needs; configure persistence just as in the project's integration tests.

**Why is this test valuable?**

- It runs scoped to the `audit` module; the test publishes `OrderPlaced` directly to verify the listener without needing to invoke `OrderService`.
- `TransactionTemplate` creates clear commit/rollback boundaries. Assertions inside the callback run **before commit**, whereas assertions outside run **after the callback completes and the transaction has ended**.
- The listener pattern in Section 3.5 runs synchronously with the transaction, so assertions after `executeWithoutResult` can check state immediately. Switching to asynchronous execution requires a different waiting mechanism.
- Separately testing `AFTER_COMMIT`, rollback, and missing-transaction cases distinguishes event-handling bugs from transaction-configuration bugs.

Do not place `@Transactional` on the entire test class above: a test-level transaction can cause `TransactionTemplate` to join the **existing test transaction** instead of committing on its own. In Spring Test, test transactions typically roll back at the end of the test. When that happens, `AFTER_COMMIT` listeners do not run and assertions can become misleading.

If a test is transaction-managed by Spring Test and needs an explicit commit, you can use `TestTransaction.flagForCommit()` together with `TestTransaction.end()` at the right point. However, for teaching and testing `AFTER_COMMIT` listeners, using a `TransactionTemplate` inside a test **without `@Transactional`** is usually much clearer.

### 4.1. Choosing the Right Bootstrap Mode

`@ApplicationModuleTest` determines which module to test based on the test class's package. The default `STANDALONE` mode focuses on the current module; Spring Modulith also provides modes to load direct dependencies or all transitive dependencies (`DIRECT_DEPENDENCIES`, `ALL_DEPENDENCIES`).

In this example, the `audit` module test only needs the `OrderPlaced` **event type** to call the publisher, without instantiating business services from the `order` module. Thus, the `STANDALONE` scope keeps tests fast and responsibilities clear. If a listener calls an API in another module or needs to verify a cross-module integration chain, adjust the bootstrap scope and prepare the corresponding dependencies; isolated tests do not guarantee the entire end-to-end flow has been verified.

## 5. Testing the Publisher vs. Testing the Listener Are Two Different Tasks

The module test in Section 4 proves that `audit` handles the event **when the test publishes the event itself**. It does not prove that `order`'s business logic actually produces the event or emits the right payload.

Add a test under package `com.example.shop.order`:

~~~java
package com.example.shop.order;

import com.example.shop.order.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        orders.place(id);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id))
                .hasSize(1);
    }
}
~~~

`PublishedEvents` observes events published during test execution. This proves that `OrderService.place` publishes `OrderPlaced` with the expected `orderId`, **not that the `AFTER_COMMIT` listener ran or updated the database**. You can also assert `occurredAt`, payload schema, and persisted data in the publishing module.

| Test type | Question answered | Do not infer |
| --- | --- | --- |
| `order` module test + `PublishedEvents` | Does the use case publish the right event and payload? | That the audit listener completed successfully. |
| `audit` module test + `TransactionTemplate` | Does the listener respect commit, rollback, and DB persistence? | That the order use case publishes the event across all business branches. |
| Cross-module integration test | Does committing an order lead to the expected audit change? | That the system automatically guarantees retries, deduplication, or exactly-once delivery. |
| `ApplicationModules.verify()` | Are static dependencies across modules valid? | That any runtime operation occurred. |

## 6. When Using @ApplicationModuleListener: Wait for Async Results

Spring Modulith provides `@ApplicationModuleListener` for listeners that handle events transactionally and asynchronously, with a new transaction for processing. You can **replace** the listener implementation in Section 3.5 with this version:

~~~java
package com.example.shop.audit;

import com.example.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    private final AuditWriter writer;

    OrderAuditListener(AuditWriter writer) {
        this.writer = writer;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        writer.record(event);
    }
}
~~~

In this variant, `AuditWriter` can still use its own transaction as in the previous example, though keep in mind Spring Modulith's annotation already provides transactional/asynchronous semantics for the listener; nesting another new transaction inside the writer has overhead and should be chosen based on the use case. To simplify real-world code, you can structure persistence responsibilities so there is **one clear transaction boundary** for processing.

With async execution, do not assert immediately:

~~~java
transactions.executeWithoutResult(status ->
        publisher.publishEvent(event));

// Flaky: the listener may not have run yet.
assertThat(entries.existsById(event.orderId())).isTrue();
~~~

Instead, use a condition-based wait utility, such as Awaitility if the project includes the corresponding test dependency:

~~~java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

transactions.executeWithoutResult(status ->
        publisher.publishEvent(event));

await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(entries.existsById(event.orderId())).isTrue());
~~~

This is an **assertion replacement snippet** for async tests, not a standalone test class. The timeout should reflect the stability of your CI environment. Spring Modulith also offers the `Scenario` API for testing asynchronous events and state transitions; use it instead of external wait libraries when appropriate.

For the async variant, verify both sides of rollback as well: after a rollback, **no side effect occurs even after a reasonable wait**. Proving something "did not happen" over a finite window always has limits; combine callback observation or the Event Publication Registry to increase test confidence.

### Special Pitfall with @Transactional Tests

~~~java
@ApplicationModuleTest
@Transactional
class RiskyAuditTests {

    @Test
    void test(...) {
        publisher.publishEvent(event);
        // Tests usually roll back at the end -> AFTER_COMMIT never runs.
    }
}
~~~

This is an **anti-pattern illustration**, not a complete test template. In the test above, `publishEvent` runs inside the transaction opened by Spring Test; if the test rolls back at the end, the `AFTER_COMMIT` callback is never triggered. Do not "fix" this with `fallbackExecution=true`: tests must genuinely exercise the commit path if production behavior is designed to run after commit.

## 7. Verifying Architectural Boundaries with ApplicationModules

Events are dispatched through Spring, yet `audit`'s Java code still **imports the `OrderPlaced` type** from `order.events`. That dependency must be exposed and permitted at the module boundary. Architecture test:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` detects violations of the rules checked by Spring Modulith, such as cyclic dependencies or access to unexposed classes from another module. For `audit`, importing `order.events.OrderPlaced` from the `events` named interface is permitted; directly importing `order.internal.OrderRepository` violates the declared boundary.

**Limitation:** `verify()` does not execute `OrderService.place`, create transactions, or confirm that the listener persisted the audit record. Architecture tests and transaction tests address different classes of risk.

## 8. When a Listener Fails: Event Publication Reliability

`@TransactionalEventListener(AFTER_COMMIT)` prevents a listener from running when the source transaction rolls back, but failure scenarios still exist:

1. The source transaction commits successfully, and the listener throws an exception while writing to its own database.
2. An asynchronous listener has not finished processing before the process shuts down.
3. An event is re-emitted or a listener retries, causing duplicate side effects.
4. Data read at processing time may differ from the snapshot when the event occurred.

If the use case requires tracking deliveries to transactional listeners, Spring Modulith provides the **Event Publication Registry** with persistence options. When configured, the registry records publications and listener completion states, supporting reprocessing mechanisms according to the system design. It **does not automatically make event delivery "exactly once"**; consumer code must handle idempotency and test recovery behavior.

When testing the registry/database, use persistence and transaction configurations matching production or a test environment with equivalent behavior. An isolated module test using in-memory events is insufficient to confirm durable recovery works.

### Designing Tests for Failure Scenarios

| Scenario | How to test | Expectation |
| --- | --- | --- |
| Publisher rollback | Publish the event, then call `status.setRollbackOnly()`. | `AFTER_COMMIT` listener does not process it. |
| Listener DB write fails | Simulate a controlled error in the separate transaction. | Committed source data is not mistaken as uncommitted; downstream failure is recorded. |
| Async listener | Wait for the eventual effect using `Scenario`/Awaitility. | Test does not depend on millisecond-level scheduler timing. |
| Duplicate event | Publish the same event identifier twice per business spec. | No unintended duplicate side effects occur. |
| Process restart | Integration test the registry and persistence when configured. | Incomplete publications are detected/reprocessed per policy. |

In a rollback scenario, `PublishedEvents` may still record that code **called publish** before rolling back; this does not contradict the `AFTER_COMMIT` transactional listener performing no side effects. The two observations measure two different stages.

## 9. Integrating into CI Quality Gates

A pipeline strong enough to prevent Spring Modulith regressions should run these test groups:

| Quality gate | Risk caught | Sample failure signal |
| --- | --- | --- |
| `ApplicationModules.verify()` | Invalid or cyclic dependencies between modules. | `audit` imports `order.internal.*`. |
| `@ApplicationModuleTest` on publisher | Use case omits event or emits wrong payload. | `place` forgets to call `publishEvent`. |
| `@ApplicationModuleTest` on listener | Wrong transaction phase or rollback not respected. | Audit is written before commit or still written after rollback. |
| Database/async listener tests | Data not saved, duplicated, or written at wrong time. | Test times out waiting and audit record never appears. |
| Cross-module / registry integration tests (if used) | Broken event flow, transaction or persistence misconfiguration. | Order commits but publication is not processed per policy. |

Run tests via the project's configured standard test task and fail the CI job when critical assertions fail. For example, this could be `./gradlew test` or `./mvnw test` in the corresponding environment. For async tests, use sensible timeouts and independent fixtures to avoid flaky tests; for databases, isolate data between tests.

Do not run only architecture tests: a valid architecture does not prove post-commit behavior. Conversely, a passing listener test does not prove modules avoid depending on internal classes of other modules.

## 10. Practice Exercise

A system has a `payment` module that publishes `PaymentSucceeded` and a `notification` module that sends a confirmation email after commit. Answer:

1. If the payment transaction rolls back, will a `@TransactionalEventListener(AFTER_COMMIT)` listener send the email?
2. If a test class is annotated with `@Transactional` which defaults to rollback after each test, why might the test never observe the email?
3. If the listener sends the email via an async task, why might an assertion immediately after `publishEvent` fail intermittently?
4. Which test proves the `payment` module actually publishes the event? Which test proves the `notification` module actually handles it?
5. Why is deduplication needed when an event can be reprocessed?

**Suggested Answers:**

1. No, `AFTER_COMMIT` does not run if the source transaction rolls back.
2. The transaction managed by Spring Test has not committed and typically rolls back at the end of the test; the `AFTER_COMMIT` callback is never triggered.
3. Because the listener may execute later on a different executor; use condition-based waiting or appropriate event testing tools.
4. A `payment` test with `PublishedEvents` verifies publication/payload; a `notification` test or integration test verifies the listener's post-commit side effect.
5. An event can be redelivered after a failure; an event identifier and processing record prevent sending duplicate notifications unexpectedly.

## 11. Checklist for Testing Transactional Event Listeners

- [ ] Clearly verify that the event payload belongs to the publishing module's public API.
- [ ] The receiving module imports only permitted named interfaces/APIs; `ApplicationModules.verify()` passes.
- [ ] Choose the right listener type and `TransactionPhase`; understand the `AFTER_COMMIT` default.
- [ ] Commit tests use transactions that genuinely finish; no test-level `@Transactional` keeps transactions open/rolling back.
- [ ] Rollback tests assert that `AFTER_COMMIT` listeners produce no side effects.
- [ ] Tests without an active transaction match the `fallbackExecution` policy.
- [ ] Post-commit DB writes execute in an appropriate separate transaction.
- [ ] If using `@ApplicationModuleListener`, tests wait for async processing via state/event conditions.
- [ ] The source module has `PublishedEvents` tests; the receiving module has side-effect tests; end-to-end flows are tested where needed.
- [ ] Retry, registry, and idempotency mechanisms are tested against real configuration when required by the domain.
- [ ] Key architecture and integration tests are included in CI quality gates.

**Remember:** In `@ApplicationModuleTest`, what you need to confirm is not merely "an event was published," but also **whether the transaction committed or rolled back, which phase the listener belongs to, and whether side effects truly completed**. Distinguishing these steps accurately makes module boundaries and event flows reproducibly verifiable in CI.
