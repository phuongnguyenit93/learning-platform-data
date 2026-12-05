# Not Testing Events After Transaction Commit

> **Scope:** This lesson belongs to `SPRING_MODULITH_VERIFICATION_TESTING`, focusing on verifying architectural boundaries and integration behavior in Spring Modulith. The mistake addressed here is **tests observing only that an event was published inside a transaction without confirming that listeners executed successfully after the transaction committed**. Examples use Java 17+, JUnit Jupiter, Spring Boot, Spring Modulith, and a transactional database.

In an ordering system, the `orders` module emits `OrderPaid` when payment succeeds. The `receipts` module receives the event via `@ApplicationModuleListener` and writes a receipt. A test confirming only that `OrderPaid` was published can still stay green when the listener is never invoked, DB persistence fails, or the application shuts down before processing completes. Three milestones must be distinguished:

```text
Transaction of orders: BEGIN -> UPDATE order -> publish OrderPaid -> COMMIT
                                                         |
                                      if COMMIT succeeds: AFTER_COMMIT
                                                         |
                                      receipts listener (asynchronous)
                                                         |
                                      new transaction -> INSERT receipt -> COMMIT
```

**Contract to verify:** before commit, no side effect that must wait for commit may occur; after a successful commit, the final side effect must be observable via an independent query; after a rollback, it must not be processed; when a listener fails, there must be a clear observability and recovery mechanism. `ApplicationModules.verify()` detects static dependency violations between modules, yet **does not prove** this runtime contract.

## 1. Asserting Only `PublishedEvents` and Concluding the Listener Ran

**Symptom:** the test checks for one `OrderPaid` event and reports success, yet the `receipts` table remains empty. `PublishedEvents` and `AssertablePublishedEvents` record events published while the test runs; they do not replace assertions on the consumer's **post-commit** outcome.

The example below is a useful check for the *producer*, but insufficient for the integration flow:

```java
// Place in the orders module test; checkout and input data are application fixtures.
@Test
void emitsOrderPaid(PublishedEvents events) {
    UUID orderId = givenUnpaidOrder();
    checkout.pay(orderId);

    assertThat(events.ofType(OrderPaid.class)
            .matching(OrderPaid::orderId, orderId))
            .hasSize(1);
}
```

If `@ApplicationModuleListener` is replaced with an unscanned listener, or the listener always throws an exception after commit, the assertion above can still pass. Separate the two goals: the producer test affirms *the event has the right type, correlation key, and payload*; the consumer test affirms *the final outcome was committed*. Do not use `verify(mockListener).on(...)` as sole proof, because a mock call does not confirm that a data-writing transaction succeeded.

## 2. Putting `@Transactional` on the Test and Letting Spring Test Auto-Rollback

Spring Test normally rolls back a `@Transactional` test's transaction at the end of the method. When that happens, `@TransactionalEventListener` with its default `AFTER_COMMIT` phase is never invoked. Calling `repository.flush()` or `saveAndFlush()` only pushes SQL to the DB inside the current transaction—it is **not a commit**.

Test intentionally using `TestTransaction` if you want to keep a `@Transactional` test structure:

```java
@Test
@Transactional
void doesNotHandleEventUntilActualCommit() {
    UUID orderId = UUID.randomUUID();
    events.publishEvent(new OrderPaid(orderId, new BigDecimal("120.00")));

    assertThat(receipts.findById(orderId)).isEmpty();

    TestTransaction.flagForCommit();
    TestTransaction.end(); // triggers commit and AFTER_COMMIT callback

    await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
        assertThat(receipts.findById(orderId)).isPresent());
}
```

In this example, `events` is `ApplicationEventPublisher` and `receipts` is the real repository of the receiving module. Import `TestTransaction` from `org.springframework.test.context.transaction`; `await()` from Awaitility. Clean up data with a dedicated post-test fixture, because once committed, data is **no longer** rolled back automatically. Avoid putting `@Transactional` on the whole test class and assuming every event gets `AFTER_COMMIT`.

## 3. Failing to Check Listener Type, Phase, and Active Transaction

`@EventListener` runs synchronously by default at publish time, so it can execute **before** commit. `@TransactionalEventListener` defaults to `TransactionPhase.AFTER_COMMIT`. If there is no active transaction, a transactional listener by default **skips the event** (unless `fallbackExecution = true` is enabled). Spring Modulith's `@ApplicationModuleListener` is a shorthand for an asynchronous, after-commit listener running in a `REQUIRES_NEW` transaction.

```java
// Suitable for a consumer that must exist independently of the orders transaction.
@Component
class ReceiptListener {

    private final ReceiptRepository receipts;

    ReceiptListener(ReceiptRepository receipts) {
        this.receipts = receipts;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        receipts.save(new Receipt(event.orderId(), event.paidAmount()));
    }
}
```

**Verification:** publish an event inside an unfinished transaction and assert no receipt exists yet, then commit and await the receipt (Section 2). Add a test publishing the event **outside a transaction** to prove the default policy does not process it; if the business allows publishing outside a transaction, explicitly design and test `fallbackExecution` or transaction boundaries. Never enable `fallbackExecution` just to make a test green because it alters production semantics.

## 4. Testing the Producer Without Bootstrapping the Consumer Module

`@ApplicationModuleTest` defaults to bootstrapping only the module containing the test class (`STANDALONE`). A test under `example.orders` can verify publishing `OrderPaid` without ever instantiating the `ReceiptListener` bean in `example.receipts`. Blindly raising the bootstrap mode also easily hides coupling between modules.

For the consumer, place the test in the `receipts` module's own package and publish an event belonging to the `orders` module's public API. Keep the event in a valid API or named interface so it passes architectural dependency verification.

```java
// File example/orders/OrderPaid.java — the event is a public contract.
package example.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaid(UUID orderId, BigDecimal paidAmount) {}
```

```java
// File example/receipts/Receipt.java (abbreviated to show the side effect to assert).
package example.receipts;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

@Entity
class Receipt {
    @Id
    private UUID orderId;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal paidAmount;

    protected Receipt() {}

    Receipt(UUID orderId, BigDecimal paidAmount) {
        this.orderId = orderId;
        this.paidAmount = paidAmount;
    }

    UUID getOrderId() { return orderId; }
    BigDecimal getPaidAmount() { return paidAmount; }
}

interface ReceiptRepository extends JpaRepository<Receipt, UUID> {}
```

In a real project, `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` can be used when the module under test genuinely needs direct dependencies' beans; however, that is not a prerequisite for a consumer to receive an event type from another module. Inspect bootstrap logs or verify beans present in the context before attributing a green test to a cross-module flow.

## 5. Asserting Immediately After `publishEvent()` Even Though the Listener Runs Asynchronously

`@ApplicationModuleListener` carries `@Async`; for execution to actually be asynchronous, the context must enable async execution (such as `@EnableAsync`). Otherwise, the handler may run synchronously in the after-commit callback, causing tests to miss production concurrency issues. When async is enabled, the ordering between the test thread and listener thread is not guaranteed. `assertThat(receipts.findById(id)).isPresent()` right after publish may fail intermittently on CI or pass locally due to fast execution. `Thread.sleep(1000)` both slows the suite and fails to establish an accurate state constraint.

Use `Scenario` from `spring-modulith-starter-test` to trigger a **genuinely committing transaction** and wait for an observable state change. Here is a complete consumer test for the example above (placed in package `example.receipts`):

```java
package example.receipts;

import static org.assertj.core.api.Assertions.assertThat;
import example.orders.OrderPaid;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ReceiptAfterCommitTests {

    @Autowired ReceiptRepository receipts;

    @Test
    void createsDurableReceiptAfterCommit(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("120.00");

        scenario.publish(new OrderPaid(orderId, amount))
            .andCleanup(() -> receipts.deleteById(orderId))
            .andWaitAtMost(Duration.ofSeconds(5))
            .andWaitForStateChange(() -> receipts.findById(orderId).orElse(null))
            .andVerify(receipt -> {
                assertThat(receipt.getOrderId()).isEqualTo(orderId);
                assertThat(receipt.getPaidAmount())
                    .isEqualByComparingTo(amount);
            });
    }
}
```

`Scenario.publish(...)` creates a new transaction for the stimulus and commits to deliver the event to transactional listeners, even if the test method itself sits inside another transaction. `andWaitForStateChange` waits for a non-`null` result—in this example, the entity read from the DB **after** the consumer transaction. `andCleanup` removes the committed record; if using the Event Publication Registry, also ensure a mechanism resets registry entries in the test database. Do not interpret `Scenario` results as automatically rolled back.

## 6. Waiting Only for a Secondary Event Without Checking Committed Data

Suppose the listener also emits `ReceiptGenerated` right after `receipts.save(...)`. The test uses:

```java
scenario.publish(new OrderPaid(orderId, amount))
    .andWaitForEventOfType(ReceiptGenerated.class)
    .matching(event -> event.orderId().equals(orderId))
    .toArrive();
```

This checks **the presence of a secondary event**, which does not necessarily confirm that the receipt-writing transaction committed successfully: the event can be published while the listener's transaction is still open. When the contract is “the receipt exists durably,” wait on `ReceiptRepository.findById(...)` as in Section 5, and also verify the `amount` payload and `orderId` key. If you need both signals, verify the secondary event in a separate test; storage tests must query through an independent transaction/persistence context. With JPA, avoid asserting against an entity still sitting in the event-publishing transaction's first-level cache.

## 7. Writing to the Database in an `AFTER_COMMIT` Callback Without Starting a New Transaction

In an after-commit callback, the publisher's transaction has ended, yet JDBC/JPA resources may still remain temporarily bound to the thread. A `save(...)` call that appears to succeed might never commit afterward. This bug easily slips past unit tests mocking repositories or tests that only `verify(repository).save(...)`.

```java
// Easy to get wrong when the handler must write to DB:
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPaid event) {
    receipts.save(new Receipt(event.orderId(), event.paidAmount()));
}

// Explicit approach if not using @ApplicationModuleListener:
@Async
@Transactional(propagation = Propagation.REQUIRES_NEW)
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void onSafely(OrderPaid event) {
    receipts.save(new Receipt(event.orderId(), event.paidAmount()));
}
```

The two methods above are **mutually exclusive illustrative options**—do not register both in the same system or events will be processed twice. Verify properly using a real DB test: after the producer commits, read the receipt via a new repository/connection; then start a new read transaction and confirm the data persists. `@ApplicationModuleListener` (Section 3) packages `@Async` + `REQUIRES_NEW` + `@TransactionalEventListener` out of the box for the common case.

## 8. Lacking a Rollback Test to Prevent Pre-Commit Side Effects

An after-commit flow must satisfy a negative condition: if the original transaction rolls back, the listener must not create a receipt. Happy-path-only tests fail to catch someone accidentally replacing `@TransactionalEventListener` with `@EventListener`, causing emails to be sent or records written prematurely before the original transaction fails.

```java
@Test
@Transactional
void rollbackMustNotCreateReceipt() {
    UUID orderId = UUID.randomUUID();
    events.publishEvent(new OrderPaid(orderId, new BigDecimal("120.00")));

    TestTransaction.flagForRollback();
    TestTransaction.end();

    await().during(Duration.ofMillis(400))
        .atMost(Duration.ofSeconds(2))
        .untilAsserted(() ->
            assertThat(receipts.findById(orderId)).isEmpty());
}
```

The test above requires real beans, a transaction manager, and a DB environment like the tests in Section 2. `during(...)` requires the “no receipt” state to hold continuously over an observation window; tune the threshold to actual processing times to avoid premature negative conclusions. If the side effect is HTTP/email, use a fake adapter or call recorder while keeping the real transactional listener. `Scenario.publish(...)` **cannot be used for rollback tests** because it creates and commits the stimulus transaction itself.

## 9. Listener Throws Post-Commit Without Checking Incomplete Publications

Once `orders` commits, a failure in `receipts` cannot roll back the payment. If tests only assert the order state, the suite stays green even though no receipt was created. With `spring-modulith-starter-jpa` or `spring-modulith-starter-jdbc`, the Event Publication Registry persists a publication record per transactional listener in the initial transaction and marks it completed when the listener succeeds. Incomplete/failed records expose events needing retry; the test starter does **not** substitute for the registry persistence starter.

An integration scenario should use a controllable fake gateway: throwing an exception on the first attempt and returning success on the next. After publishing `OrderPaid` and committing, verify the incomplete publication **for the right event/listener** and confirm no receipt exists; after retry, await the receipt and verify the publication completed. The initial observation can be written as:

```java
// In an integration test with an event publication starter and real registry bean:
@Autowired EventPublicationRegistry publications;

void assertStillIncomplete(UUID orderId) {
    await().atMost(Duration.ofSeconds(5)).untilAsserted(() ->
        assertThat(publications.findIncompletePublications())
            .anyMatch(publication ->
                publication.getEvent() instanceof OrderPaid event
                    && event.orderId().equals(orderId)));
}
```

`EventPublicationRegistry` is in `org.springframework.modulith.events.core`; `findIncompletePublications()` must be filtered by event ID because other tests may create publications. Starting in Spring Modulith 2.0, `FailedEventPublications.resubmit(ResubmissionOptions.defaults())` and statuses `PUBLISHED`, `PROCESSING`, `FAILED`, `COMPLETED`, `RESUBMITTED` are available. Do not assume every incomplete publication is immediately `FAILED`: the listener may still be running. Automatic republishing on startup is **optional**, not default; when verifying, check the application's actual retry mechanism.

## 10. Failing to Verify Redelivery and Idempotent Consumer Handling

Between writing the side effect and marking the publication completed, the process may crash. Upon retry, the same event may be redelivered. Systems must not assume exactly-once execution just because the producer published the event once. For receipt creation, key on the fixed business key `orderId` and enforce a database unique constraint; if calling an external service, use an idempotency key or an appropriate outbox/inbox table.

Design a test that executes two deliveries of the same `OrderPaid(orderId, amount)`: the first creates the receipt; the next simulates replay via resubmission or a second publication, **waits for the listener to finish**, and then asserts:

```java
// Assertion after both event deliveries have finished:
assertThat(receipts.findById(orderId)).isPresent();
assertThat(receipts.countByOrderId(orderId)).isEqualTo(1);
assertThat(externalGateway.callsFor(orderId)).isEqualTo(1);
```

`countByOrderId` and `callsFor` are fixture/adapter APIs to build in the tested application; the snippet illustrates assertions rather than built-in Spring Modulith APIs. Also test the case where one listener succeeds while another fails: the registry tracks **per-listener publications**, so you must not conclude “event processing finished” just because one consumer wrote data. For HTTP/email, durable outcomes must be measured at the adapter boundary, not solely by internal method call counts.

## 11. Skipping Commit Verification in the CI Quality Gate

Tests running only on mocks or in-memory stores without real transactions can miss the `AFTER_COMMIT` lifecycle, consumer-specific transactions, or serialization errors in the event registry. Maintain a group of integration tests using a realistic transaction manager and database (e.g., Testcontainers matching the production DB), with isolated data per run. Minimum cases:

| Scenario | Mandatory evidence |
| --- | --- |
| Producer commit | One `OrderPaid` with exact ID and amount; receipt appears **after commit** |
| Producer rollback | No receipt and no external side effect |
| Published outside transaction | Listener does not run under default config, or fallback behavior is explicitly documented |
| Slow listener | Test waits with a bounded deadline, never `sleep` |
| Listener failure | No receipt yet; publication remains incomplete/`FAILED` per active lifecycle |
| Retry/redelivery | Side effect ends up recorded once per idempotency key |
| Two consumers | Outcome and publication for **each** consumer verified independently |

Block merges if the post-commit test group fails. In a Maven project with configured JUnit Jupiter and Surefire, you can run the example test individually with:

```bash
mvn -B -Dtest=ReceiptAfterCommitTests test
```

In the full pipeline, run both `ApplicationModules.verify()` architecture tests and the transactional integration suite. Architecture tests catch invalid dependencies; post-commit tests catch runtime discrepancies. The two verification layers complement each other and cannot replace each other.

### Checklist for Interpreting Test Results

- **Commit evidence:** a producer transaction commit boundary is explicitly reached; `flush` does not count as commit.
- **Listener evidence:** the real listener runs inside the right module's application context; `AFTER_COMMIT` phase and the consumer's transaction are verified.
- **Side-effect evidence:** a fresh query sees committed data or the target adapter confirms it; do not rely solely on `PublishedEvents`.
- **Negative evidence:** both rollback and outside-transaction execution have explicit expectations.
- **Recovery evidence:** failures are observable, retries are bounded, and consumers are idempotent.

### Reference Documentation

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, commit stimulus, `andWaitForStateChange`, and cleanup.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, `PublishedEvents`, Event Publication Registry, and retries.
- [Spring Framework — TransactionalEventListener](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): execution timing, rolled-back transactions, and `fallbackExecution`.

> **Example scope:** the `ReceiptAfterCommitTests` and entity snippets are template structures for integration into an application with JPA, Spring Modulith, and a transaction manager. Snippets referencing fixture helpers such as `givenUnpaidOrder()`, `countByOrderId()`, or `externalGateway` must be implemented against your real domain; they illustrate assertion criteria. No project-specific build was executed while authoring this learning material.
