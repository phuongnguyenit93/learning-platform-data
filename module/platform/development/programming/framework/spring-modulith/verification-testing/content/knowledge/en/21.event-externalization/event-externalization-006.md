# Verifying that events are externalized after commit

One of the gravest bugs in event-driven integration is **an external consumer receiving notification that a transaction succeeded when the producer's database transaction actually rolled back**. For example, the sales system sends `OrderConfirmed` to Kafka, shipping starts creating a waybill, yet the order in the database was never confirmed. This is not merely a test bug, but a **violation of the business contract between systems**.

In Spring Modulith, event externalization publishes selected Spring application events to Kafka, AMQP/RabbitMQ, JMS, or a configured transport. However, **when the event is published in Java, when the transaction commits, when the adapter sends to the broker, and when the consumer processes it are not the same point in time**. Verifying "externalized after commit" requires designing tests that observe those milestones—especially both the **successful commit** branch and the **rollback** branch.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module builds skills in verifying architectural boundaries with `ApplicationModules` and dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates to prevent invalid dependencies and regressions. The focus here is **how to prove external events reflect only committed state under the configured contract**, rather than merely checking whether `publishEvent(...)` was called.

## 1. Verification goal: what must hold true?

Suppose the `orders` module publishes `OrderConfirmed` after saving an order:

```text
orders DB transaction
  ├── write Order.status = CONFIRMED
  ├── publish OrderConfirmed inside JVM
  └── COMMIT or ROLLBACK

externalization adapter
  └── send OrderConfirmed to orders.confirmed.v1 on broker
```

Two critical invariants:

1. **Commit branch:** when `CONFIRMED` has committed and externalization operates normally, the corresponding message must be sent to the right destination with the right payload and identity.
2. **Rollback branch:** if the transaction creating the `CONFIRMED` fact rolls back, no message asserting that false fact may be published to the broker under the chosen contract.

Additionally, there are **failure recovery** requirements: if the DB commits yet the broker temporarily fails, the event must be recorded/recovered according to the guarantees the application promises. Not seeing a broker message immediately in that situation is **not necessarily** a bug if an active publication/retry mechanism is designed and verified.

**Do not substitute the second invariant with "the method did not throw an exception."** A method completes before the transaction commits; a synchronous listener may have already executed even if the transaction is marked rollback-only at a later step.

## 2. Distinguishing four critical points in time

```mermaid
sequenceDiagram
    participant O as orders service
    participant DB as Database
    participant EV as Spring event infrastructure
    participant X as Externalization adapter
    participant B as Message broker
    O->>DB: Write Order=CONFIRMED
    O->>EV: publishEvent(OrderConfirmed)
    Note over O,DB: Transaction has not necessarily committed yet
    O->>DB: Commit
    DB-->>O: Commit succeeds
    EV->>X: Handle event per phase/config
    X->>B: Publish message
    B-->>X: Broker acknowledgement
```

The diagram shows the **intended path**. It does not claim every externalization configuration runs in that exact order. Specifically:

| Milestone | Meaning | How to verify |
| --- | --- | --- |
| `publishEvent(...)` called | Event enters Spring event infrastructure | Unit tests / `PublishedEvents` |
| Database commit | Business state durable, depending on transaction manager | Database integration tests, real transaction completion |
| Adapter sends and broker acknowledges | Message reached transport per producer semantics | Broker integration tests, test consumer reads message |
| Consumer applies side effect | Receiving system completes its own work | Consumer integration/contract tests |

An event may already be **published inside the JVM** while the transaction is still open. Therefore, "the event was published before commit" does not automatically mean "the event was sent to the broker before commit." Inspect the **listener phase and externalization configuration**.

At the same time, **broker acknowledgement** does not mean the consumer wrote data successfully. If end-to-end processing must be proven, consumer-side tests and/or business acknowledgements are required.

## 3. Why a plain `@EventListener` is insufficient for after-commit guarantees

A standard Spring listener:

```java
@org.springframework.context.event.EventListener
void on(OrderConfirmed event) {
    // A side effect may run while the producer transaction is still open.
}
```

Under typical default configuration, `@EventListener` can be invoked **synchronously** at the moment `publishEvent(...)` is called. If this listener sends a message directly to the broker, the message can leave the process **before the order-saving transaction commits**.

```text
BEGIN TRANSACTION
  INSERT/UPDATE order
  publishEvent(OrderConfirmed)
    -> @EventListener runs immediately
    -> calls broker producer
    -> broker receives message
  throws exception
ROLLBACK
```

Consequence: consumers see `OrderConfirmed` even though the database rolled back. A unit test checking only how many times `@EventListener` ran would still pass.

**The solution is not simply adding `@Async`.** Asynchrony alters execution threads without binding sending to the commit outcome, and can create even worse race conditions.

## 4. `@TransactionalEventListener` and transaction phases

Spring Framework supports transaction-bound event listening:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(OrderConfirmed event) {
    // Runs only along the commit branch of the associated transaction.
}
```

Phases to understand:

| Phase | Timing relative to transaction | Suitable for "already committed"? |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before transaction completes commit | **No**; rollback can still happen |
| `AFTER_COMMIT` | After transaction commits successfully | Suitable for side effects needing committed state |
| `AFTER_ROLLBACK` | After transaction rolls back | Used to handle/observe the failure branch |
| `AFTER_COMPLETION` | After transaction finishes with any outcome | **Does not** mean commit succeeded |

`@TransactionalEventListener` defaults to `AFTER_COMMIT` if unspecified; stating the phase explicitly in the lesson clarifies intent.

**Mandatory condition:** the event must be published inside an **appropriate transaction** for a transaction-bound listener to fire under default rules. Without a transaction, the listener is normally skipped unless a suitable fallback option is used. Enabling `fallbackExecution = true` can cause the listener to run when **there is no commit to wait for**, so it must never be used to claim after-commit guarantees.

### A note on transactional resources after commit

Under Spring transaction synchronization semantics, in the `AFTER_COMMIT` phase certain transaction resources may still remain bound to the thread even though the transaction has committed. If the listener needs to **write new data** after commit, design a separate transaction when appropriate—such as `REQUIRES_NEW`—instead of assuming every database operation commits inside the old transaction.

In particular, an `AFTER_COMMIT` listener cannot "go back" into the already-finished business transaction to roll back the order if sending to the broker fails. That is why publication intent persistence and recovery are necessary.

## 5. What does Spring Modulith provide for post-commit externalization?

Spring Modulith provides:

- **Application events** so modules publish business notifications without importing specific consumers.
- **Event externalization** to select eligible events and send them through Kafka/AMQP/JMS or other transport adapters.
- **Event Publication Registry** to track publications to targets when configured with an appropriate storage component.
- **Testing support** such as `@ApplicationModuleTest` and `PublishedEvents` for module-scoped event testing.

These components **complement one another** rather than forming a single automatic guarantee switched on merely by adding an annotation. Especially for **after-commit + durable recovery**, verify:

1. The Spring Modulith version and externalization adapter in use.
2. How externalization participates in the transaction lifecycle.
3. Whether the registry has a persistent store or is purely in-memory.
4. When a publication is considered complete.
5. Whether recovery/resubmission is configured and tested.

**Do not equate `@Externalized` with `@TransactionalEventListener(AFTER_COMMIT)` in every context or version.** Verify the behavior of the actual application configuration and transport you deploy.

## 6. Sample design: `orders` publishes `OrderConfirmed`

An illustrative module structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java
│   └── internal
│       ├── OrderPlacementService.java
│       ├── OrderEntity.java
│       └── OrderJpaRepository.java
└── inventory
    ├── StockLookup.java
    └── internal
        └── InventoryRepository.java
```

The `orders` module owns order creation and confirmation; entities and repositories in `orders.internal` serve only this module. Emitting external events does not require `OrderPlacementService` to inject a Kafka producer directly.

```java
// com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.confirmed.v1")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        String customerReference,
        Instant occurredAt
) {}
```

`@Externalized` marks the event type for externalization when the right adapter and policy are enabled. `"orders.confirmed.v1"` describes the route/destination in the example; turning it into a specific Kafka topic or AMQP route still depends on the adapter/configuration.

### A separate event ID from order ID

`orderId` identifies the order, whereas `eventId` identifies **one specific event**. The same order can emit `OrderConfirmed`, `OrderCancelled`, and other transitions; never use `orderId` as the unique identifier for every event.

If the broker received the event while the producer crashed before marking publication complete, resubmission can resend **the same `eventId`**. This is a prerequisite for effective consumer deduplication.

## 7. Illustrative repository and entity

```java
// com/example/shop/orders/internal/OrderEntity.java
package com.example.shop.orders.internal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "customer_orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String status;

    protected OrderEntity() {}

    OrderEntity(UUID id, String status) {
        this.id = id;
        this.status = status;
    }
}
```

```java
// com/example/shop/orders/internal/OrderJpaRepository.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderJpaRepository extends JpaRepository<OrderEntity, UUID> {}
```

This is a minimal persistence layer to explain the commit boundary. A real application requires constraints, validation, transaction isolation, a business state machine, idempotency, and proper migrations. The `customer_orders` table is **not the Event Publication Registry table**; the two datasets serve different purposes.

## 8. Service saving the order and publishing the event inside a transaction

```java
// com/example/shop/orders/internal/OrderPlacementService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final OrderJpaRepository orders;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            OrderJpaRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(String customerReference) {
        UUID orderId = UUID.randomUUID();
        orders.save(new OrderEntity(orderId, "CONFIRMED"));

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                orderId,
                customerReference,
                Instant.now()
        ));
        return orderId;
    }
}
```

With a properly functioning Spring transaction proxy, `place(...)` runs inside a database transaction. **When `publishEvent(...)` is called, the transaction has not necessarily committed yet.** `return orderId` is likewise not proof that the broker was notified: the transaction usually finishes when the call exits the interceptor/proxy.

In production, publish `OrderConfirmed` only when the order truly transitions from a valid state to `CONFIRMED`, not every time an HTTP retry invokes `place(...)`. That is **business idempotency**, distinct from consumer deduplication.

### A common configuration mistake: self-invocation bypassing the proxy

If a method inside the same Spring bean calls `this.place(...)`, self-invocation can bypass the transaction proxy, causing `@Transactional` not to apply as expected. Verify **real transactions** with integration tests instead of treating annotations as absolute proof.

## 9. First test: the event was published in the JVM

Spring Modulith Test can collect published events via `PublishedEvents`:

```java
// src/test/java/com/example/shop/orders/internal/OrdersEventsTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderConfirmed;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventsTests {

    @Autowired
    OrderPlacementService service;

    @Test
    void publishesOrderConfirmed(PublishedEvents events) {
        service.place("C-001");

        assertThat(events.ofType(OrderConfirmed.class)).hasSize(1);
    }
}
```

This test requires Spring Data JPA, a test database, and suitable module configuration. It is useful for confirming the producer **emits the right event type**, yet is **insufficient** to prove:

- The database transaction committed successfully.
- The externalization adapter processed after commit.
- A message appeared on the broker.
- A rolled-back transaction emits no message.
- The publication registry can recover after a crash.

**Accurate conclusion:** `PublishedEvents` is a verification layer for **events published inside the application**, not proof of "event externalized after commit."

## 10. Creating an after-commit probe to test the exact transaction boundary

Before pulling a broker into tests, you can add a **test listener** invoked after commit. It verifies Spring transaction synchronization works properly for the business event flow.

```java
// Test helper, not a production externalization adapter.
import com.example.shop.orders.OrderConfirmed;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

public class AfterCommitProbe {

    private final Set<UUID> observed =
            ConcurrentHashMap.newKeySet();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        observed.add(event.orderId());
    }

    public boolean hasObserved(UUID orderId) {
        return observed.contains(orderId);
    }
}
```

This is a **probe for testing**, not a fake Kafka adapter. It proves the listener received the event under the `AFTER_COMMIT` phase, yet **does not prove the Spring Modulith externalization adapter uses that exact phase in the current configuration**. That step needs a dedicated broker integration test.

If the actual listener is asynchronous, observe via conditions/timeouts instead of assuming the probe updated on the same thread immediately after `TestTransaction.end()`.

## 11. Testing a real commit with `TestTransaction`

Spring Test provides `TestTransaction` to control transactions managed by the test framework. This avoids confusing "method returned" with "transaction committed."

Example test **placed in package `com.example.shop.orders.internal`**:

```java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@SpringBootTest
@Transactional
class OrderCommitBoundaryTests {

    @Autowired OrderPlacementService service;
    @Autowired AfterCommitProbe probe;

    @TestConfiguration
    static class ProbeConfig {
        @Bean AfterCommitProbe probe() {
            return new AfterCommitProbe();
        }
    }

    @Test
    void seesEventOnlyAfterRealCommit() {
        UUID orderId = service.place("C-001");

        assertThat(probe.hasObserved(orderId)).isFalse();

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Ends the test transaction with a COMMIT.

        assertThat(probe.hasObserved(orderId)).isTrue();
    }
}
```

Assume `AfterCommitProbe` from section 10 is placed in test sources with matching imports/package. The test requires a real transaction manager, valid repository/JPA mappings, and a context containing `ProbeConfig`. For production-equivalent tests, generate unique data and isolate the database.

**Meaning of the three assertion steps:**

1. After `service.place(...)` yet **before `TestTransaction.end()`**, the test transaction is still open; the `AFTER_COMMIT` listener must not have run yet.
2. `flagForCommit()` tells the test transaction to end with a commit instead of the default rollback.
3. `end()` actually terminates the test-framework-managed transaction; only afterward do we assert the probe was invoked.

This proves a **transaction-bound listener**, not broker externalization yet. A complete test must also read the message from the transport.

### Structuring code to avoid confusion

Section 10 introduced `AfterCommitProbe` as a test helper; section 11 registers it via `@TestConfiguration`. When putting this into a real project, keep a single `AfterCommitProbe` class. If project component scanning picks up the test helper while `@Bean` also defines it, two listeners could accidentally register, skewing test expectations.

## 12. Rollback test: negative evidence matters more than the happy path

Similarly, force a test transaction to truly roll back:

```java
@Test
void doesNotInvokeAfterCommitProbeOnRollback() {
    UUID orderId = service.place("C-ROLLBACK");

    assertThat(probe.hasObserved(orderId)).isFalse();

    TestTransaction.flagForRollback();
    TestTransaction.end();

    assertThat(probe.hasObserved(orderId)).isFalse();
}
```

This is an additional method inside `OrderCommitBoundaryTests` from section 11. It confirms **the after-commit probe does not run on the rollback branch**; in a real externalization test, also assert **no order-confirmation message exists on the broker** and **no successful publication exists for the rolled-back business fact** per the configured persistence model.

**Do not over-interpret negative tests:** checking only that the probe did not see the event does not prove the broker received nothing, since an adapter could be a separate listener sending before commit. To rule out that bug, enable the real adapter in an integration test and observe the transport.

## 13. Pitfall: `@Transactional` on a test defaults to rollback

A Spring test annotated with `@Transactional` usually runs inside a **test-managed transaction** and rolls back on completion by default.

```java
@SpringBootTest
@Transactional
class MisleadingExternalizationTest {

    @Test
    void expectsMessageButNeverCommits() {
        // calls service that publishes event
        // then waits for @TransactionalEventListener(AFTER_COMMIT)
        // without ever committing the test transaction
    }
}
```

In that case, the test may **fail to trigger the after-commit listener even though production code is right**, or conversely `PublishedEvents` passes even though no commit ever occurred. Suitable design options include:

- **Do not put `@Transactional` on the entire integration test**, allowing the `@Transactional` service call to commit on return.
- **Use `TestTransaction.flagForCommit()/end()`** when you want to drive the test transaction and observe before/after commit.
- Use `@Commit` or `@Rollback(false)` when fitting the test goal, while understanding **commit occurs at the end of the method/test**, so assertions inside the test body may still execute before commit.

### Which approach to choose?

If you want to assert "**not sent before commit, only sent after commit**," `TestTransaction` gives two observation points inside a single test case. If you only want a final check that **the service committed and the broker received the message**, a test **not wrapped in a test transaction** is usually more direct, letting the service manage its own transaction.

## 14. A test with an outer transaction differs from a normal service call

Suppose the test has `@Transactional` and calls `service.place(...)`. With default `REQUIRED` propagation, the service normally **joins the transaction opened by the test**. When the service returns, the outer transaction **has not finished yet**.

```text
Test @Transactional BEGIN
    service.place()   -- joins test transaction
    method returns    -- not committed yet
    PublishedEvents may already see OrderConfirmed
    @TransactionalEventListener(AFTER_COMMIT) has not run
Test framework ROLLBACK/COMMIT
```

That is why you must never describe `service.place()` as "already committed" when called **inside a larger transaction**. In real systems, an orchestration service can likewise open a transaction before calling `orders`; identify the **final transaction boundary** rather than inspecting annotations on inner methods alone.

With `REQUIRES_NEW`, a transaction can commit independently of the outer transaction, altering expected outcomes. Tests must verify real propagation and whether a "success event" matches a genuinely committed business transaction.

## 15. Broker test: proving externalization truly happens after commit

A broker test using Kafka/RabbitMQ Testcontainers or an equivalent environment needs the **real Spring Modulith adapter** and matching serializer/route; not merely a mocked `ApplicationEventPublisher`.

Test design:

```text
Given:
  test database is ready
  externalization adapter is active
  test broker has destination orders.confirmed.v1
  test consumer reads from an isolated offset/queue

When:
  1. Open order creation transaction without committing yet.
Then:
  2. No OrderConfirmed has been externalized to the broker
     (per the after-commit contract being tested).

When:
  3. COMMIT the transaction.
Then:
  4. Broker receives OrderConfirmed message within finite timeout.
  5. Message has matching eventId/orderId.
  6. Database has committed Order.status=CONFIRMED.

When:
  7. Create another order and ROLLBACK the transaction.
Then:
  8. Broker has no OrderConfirmed for the rolled-back order.
  9. Database has no CONFIRMED state for that order.
```

If testing **before commit** as well, drive the transaction with `TestTransaction` or a manually opened/committed transaction boundary. If testing only **after commit**, avoid default test-managed rollbacks.

**Important:** a broker test is meaningful only if **the externalization adapter is actually enabled**. A test using a fake producer does not prove the Spring Modulith adapter sends after commit, just as the probe test in section 10 does not by itself prove Kafka routing.

## 16. Testing absence of messages: how to avoid flakiness?

Testing "**no message before commit**" is harder than "reading one message after commit." In asynchronous systems, **reading nothing for 10 ms** is not solid proof an event will never be sent.

More reliable design:

1. Use an **isolated test broker and consumer group/queue** per test so you never read stale messages from another case.
2. Attach **test-specific `orderId`/`eventId`** values and filter precisely for them rather than just checking an empty topic.
3. Combine **phase testing** via `TestTransaction` with transport testing to shrink blind spots.
4. Use a **bounded wait** sufficient for the async sending path and explicit observation conditions; do not treat one instant poll as final proof.
5. For rollbacks, combine assertions on the real database and appropriate publication registry state if storage is enabled.
6. Do not run tests sharing a topic/consumer group in parallel without isolating offsets and messages.

In CI environments, tests can use timeouts, conditional polling, or test consumer assertion utilities. Do not place a long `Thread.sleep(...)` and call it complete "proof."

**Epistemic limit:** a negative test over a finite window cannot prove with absolute certainty that no message will ever be sent in the distant future. Combine it with **phase configuration guarantees** and **regression tests** for practical confidence.

## 17. Database assertions must run outside the finished transaction

In post-commit tests, re-read the database **via a new transaction/`EntityManager`** after the original transaction finishes, or via a suitable independent connection. Assert state from an old persistence context and the JPA cache may show mutated objects even when uncommitted.

A meaningful check:

```text
Input: orderId = O

Before commit:
  Transaction A sees its own uncommitted changes (not proven committed)

After commit:
  Transaction B / separate connection reads Order(O).status
  -> CONFIRMED

After rollback:
  Transaction B / separate connection reads Order(O)
  -> No new CONFIRMED change
```

This matters especially when proving the broker event corresponds to **committed state**, not merely an in-memory Java object.

### Do not confuse flush with commit

`entityManager.flush()` can send SQL to the database and catch constraint violations early, yet **does not end the transaction**. A test calling `flush()` and seeing the JPA entity in `CONFIRMED` state has not proven a commit and does not qualify as "externalized after commit."

## 18. Transaction rollbacks via exception vs. rollback-only

Two scenarios to test:

**A. Service throws an exception before transaction commit**

```text
BEGIN
  persist Order
  publish OrderConfirmed
  throw RuntimeException
ROLLBACK
```

**B. Transaction marked rollback-only in a caller layer**

```text
BEGIN orchestration transaction
  orders.place()
  otherStep() -> marks rollback-only
  method returns
ROLLBACK/UnexpectedRollbackException
```

In B, `orders.place()` may return normally inside the outer transaction, yet **the final transaction still fails**. This is a particularly important regression case because it is easily missed when tests only call the isolated service without orchestration.

An event externalized under an "order confirmed" contract must depend on the **commit outcome of the transaction owning the business fact**, not on whether a sub-method returned normally.

## 19. Testing `AFTER_COMMIT` and `AFTER_ROLLBACK` listeners together

To verify Spring transaction synchronization is active, you can create two probe listeners in tests:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

class TransactionPhaseProbe {
    private final java.util.Set<java.util.UUID> committed =
            java.util.concurrent.ConcurrentHashMap.newKeySet();
    private final java.util.Set<java.util.UUID> rolledBack =
            java.util.concurrent.ConcurrentHashMap.newKeySet();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(OrderConfirmed event) {
        committed.add(event.orderId());
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void afterRollback(OrderConfirmed event) {
        rolledBack.add(event.orderId());
    }

    boolean committed(java.util.UUID id) {
        return committed.contains(id);
    }

    boolean rolledBack(java.util.UUID id) {
        return rolledBack.contains(id);
    }
}
```

Expectation:

| Scenario | `afterCommit` | `afterRollback` |
| --- | --- | --- |
| Transaction commits successfully | Yes | No |
| Transaction rolls back | No | Yes |
| Event published outside transaction, default `fallbackExecution` | Normally does not run | Normally does not run |

This is still only a **Spring listener phase test**, not the externalization adapter itself. Use it to verify transaction boundary understanding before testing the broker.

## 20. What does the Event Publication Registry protect?

Hard scenario:

```text
T0  Database commits Order CONFIRMED
T1  Broker unavailable
T2  Externalization adapter send fails
T3  Application restarts
T4  Broker recovers
T5  Publication is resent if recovery is properly enabled
```

Without sufficiently durable persistence for **publication intent**, a failure between T0 and T5 can prevent the event from ever being resent. Spring Modulith provides the **Event Publication Registry** to track publications to targets with an appropriate persistence adapter and recovery configuration.

**Do not assume `@Externalized` automatically enables a persistent registry.** Selecting an event type for externalization, recording a publication in memory, and durably persisting a publication in a database are three different claims.

A design must establish:

1. Is registry persistence enabled in the application?
2. Is publication intent stored in a transaction aligned with the order?
3. Is there a resubmission API/hook/job for incomplete publications?
4. Under what confirmation condition does the adapter mark completion?
5. Is there monitoring for incomplete publication count and oldest age?

**Conclusion:** "after commit" tests should be combined with "DB commits while broker fails" tests if the system promises zero event loss across outages.

## 21. Distinguishing publication state from business state

An event recorded in the registry and a committed order can show:

```text
Order state:
  orderId = O-123
  status  = CONFIRMED

Publication state for OrderConfirmed(eventId = E-999):
  destination = orders.confirmed.v1
  lifecycle  = INCOMPLETE (conceptual)
```

There is no contradiction: the order is confirmed, **only the externalization job has not finished yet**.

And:

```text
Publication for E-999: COMPLETED
Analytics consumer: has not processed E-999 yet
```

This can also happen. Producer registry completion is not the analytics consumer's business acknowledgement.

The names `INCOMPLETE`/`COMPLETED` here are **conceptual labels**. Actual schemas, enums, and publication storage APIs vary across adapters/versions. Never write SQL against a guessed `status` column without checking the real persistence implementation.

## 22. Testing registry persistence and commits

A valuable registry test must use the **real configured storage** (JDBC/JPA or another option per version), not solely an in-memory fake. The test suite should include:

| Test | What to prove |
| --- | --- |
| Order creation transaction commits | Publication is recorded per configured mechanism |
| Order creation transaction rolls back | No valid publication retained to emit a rolled-back business fact |
| Broker outage after commit | Publication remains incomplete and observable in persistence |
| App restart after outage | Publication needing recovery still exists |
| Broker recovers and resubmits | Right message is sent and publication completes per adapter |
| Broker acks yet mark-complete fails | Recovery may cause duplicates; consumer handles safely |
| Two targets receive same event | Completion tracked per target, not wrongly merged |

This test should run against **a test database with the real registry schema/migrations**. Do not rely solely on H2 tests when production uses a DB with different transaction isolation/DDL without matching cases.

An important point: if the registry persists publications in a **different transaction** or different store from the order transaction, atomicity properties differ. Commit/rollback tests must catch that difference.

## 23. A broker outage does not mean rolling back the business transaction

If externalization occurs after commit, a broker being down at send time **cannot automatically undo an already-committed order transaction**. Business requirements must therefore define the policy:

- The order **remains CONFIRMED**; the publication is retained for retry.
- An alert/metric lets operators see the backlog.
- Do not automatically generate a brand-new `OrderConfirmed` with a new `eventId` just to work around a broker outage.
- Consumers must tolerate receiving the same message again.

If business logic genuinely requires "do not confirm the order unless the broker accepts immediately," that is a **different synchronous requirement**. Design appropriate protocols, timeouts, and consistency bounds rather than treating an after-commit event as a promise that broker and database commit atomically.

## 24. Retries and at-least-once: two sends can both be valid

An unmissable scenario:

```text
1. DB commits OrderConfirmed(eventId = E).
2. Adapter sends E to broker.
3. Broker receives and acks E.
4. App crashes before registry records publication complete.
5. Restart; registry still sees publication incomplete.
6. Recovery resends E.
```

The broker may see **two deliveries of the same event E**. Even a well-designed publisher registry for resilience can still emit duplicates due to the failure window between ack and completion update.

**Never claim end-to-end exactly-once** simply because you tested events after commit. After-commit ensures a **timing condition**, not that only one message or one consumer side effect occurs.

Countermeasures:

- Stable event ID across retries/replays.
- Consumer idempotency via unique constraints/transactions.
- Recovery with backoff/batching/monitoring.
- Explicit contract stating the producer may redeliver.

## 25. Idempotent consumers: testing the receiving side

A simple consumer can track processed IDs:

```sql
-- Illustrative table belonging to the CONSUMER, not Spring Modulith's registry.
CREATE TABLE processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Pseudocode:

```text
BEGIN TRANSACTION
  INSERT processed_events(eventId)
  IF duplicate-key:
      skip business effect
  ELSE:
      apply projection update
COMMIT
ACK broker message
```

**Ensure marker insertion and business side effect share the same transaction**, or use an equivalent idempotency mechanism. Marking `eventId` processed and failing before updating reports causes retries to skip wrongly. Updating reports and failing before writing the marker causes retries to duplicate side effects.

In integration tests, intentionally send the same event twice and assert the report/side effect **occurs only once**. This test is **distinct** from producer-side after-commit tests; both are required for end-to-end confidence.

## 26. Ordering: right commit can still arrive out of order

Example:

```text
E1: OrderConfirmed(orderId=O) -- publication stalled, sent late
E2: OrderCancelled(orderId=O) -- publication sent early
```

The consumer may receive `E2` before `E1`, with `E1` arriving later on retry. After-commit does not guarantee global ordering. Options:

1. Use `orderId` as the Kafka key when events for the same aggregate pass through an appropriate topic/partitioning strategy.
2. Include aggregate version/sequence in the payload if consumers need to detect stale events.
3. Use a consumer state machine that handles stale or out-of-order events safely.
4. Implement reconciliation for delayed events.

Do not treat a topic name in `@Externalized` as proof that the Kafka key is configured. Do not infer "strictly in commit order across all transports" from "after commit."

## 27. Test containers/adapters must match production

A Kafka test can use Kafka Testcontainers with a real producer/consumer, while an AMQP test uses RabbitMQ Testcontainers or equivalent infra. Review:

| Factor | What to check |
| --- | --- |
| Adapter | Correct version of Spring Modulith externalization module |
| Serializer | Real JSON/Avro/Protobuf, not just Java records |
| Destination | Provisioned Kafka topic or AMQP routing/queue |
| Message key | Configured and verified if business needs ordering? |
| Transaction | Right producer service and transaction manager |
| Registry | Right persistence, schema, recovery path |
| Test consumer | Isolated group/offset/queue, finite timeout |
| Failure tests | Broker down/up, rollback, crash/retry where feasible |

**Do not write a test that only mocks `KafkaTemplate` and call it an externalization integration test.** Mocks can test a custom-written adapter, yet do not prove Spring Modulith's adapter sends to a real broker, serializes properly, or waits for commit outcome.

## 28. Does `@ApplicationModuleListener` replace externalization tests?

Spring Modulith provides `@ApplicationModuleListener`, a convenience for handling application events across modules in a transaction-aware/asynchronous pattern matching the version used.

Conceptual listener example in `reporting`:

```java
// com/example/shop/reporting/internal/OrderProjectionListener.java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderProjectionListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Update projection owned by reporting.
        // Requires idempotency and a real DB transaction.
    }
}
```

This is an **in-JVM internal consumer**. It is not evidence that a broker received an external event; the externalization adapter is a separate integration path. To test this listener, use `@ApplicationModuleTest`/`Scenario` and check projections/transactions, while still running **broker integration tests** to verify events leave the application after commit.

**Java dependency direction:** `reporting` uses `orders.OrderConfirmed`, creating a `reporting → orders` edge. Runtime event flow from `orders` to `reporting` does not imply a reverse `orders → reporting` edge.

## 29. What does `ApplicationModules.verify()` protect?

Before DB/broker tests, verify architecture:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces Spring Modulith architectural rules, including **no dependency cycles**, **no illegal access to other modules' internals**, and **compliance with `allowedDependencies` if declared**.

However, `verify()` **does not prove**:

- The order transaction actually commits.
- The externalization adapter sends only after commit.
- The broker ack succeeds.
- Payloads/schemas are right.
- Persistent registry/recovery works.
- Consumers process idempotently.

Conversely, a passing broker integration test does not prove a module isn't illegally importing `inventory.internal.StockRepository`. Both test groups guard **different invariants**, so keep both.

## 30. A test matrix strong enough to catch regressions

| Case | Producer transaction | Broker | Primary expectation |
| --- | --- | --- | --- |
| A — Happy path | Commit | Healthy | One valid contract event appears under normal conditions |
| B — Rollback | Rollback | Healthy | No false external success event |
| C — Before commit | Uncommitted | Healthy | Event not sent yet per after-commit contract |
| D — Broker outage | Commit | Down | Business state commits; publication incomplete if registry persistence configured |
| E — Recovery | Committed | Recovers | Old event resent, identity preserved |
| F — Duplicate | Committed | Repeated delivery | Consumer side effect not duplicated |
| G — Rollback-only propagation | Outer rollback | Healthy | No message for uncommitted order |
| H — Schema mismatch | Commit | Healthy | Serialization/contract error observed, not silently marked complete |
| I — Missing destination/ACL | Commit | Rejects | Publication/error tracked with recovery workflow |
| J — Out of order | Multiple commits | Retry reorders | Consumer/reconciliation handles cleanly |

A test suite need not cram everything into one class; separate **unit/module tests**, **transaction tests**, **registry persistence tests**, **broker tests**, and **consumer contract tests** to diagnose failures easily.

## 31. Diagnosing events sent before commit

When tests catch the broker receiving `OrderConfirmed` before DB commit, check:

1. Is any code calling Kafka/RabbitMQ producers directly inside `@EventListener` or a service?
2. Is a listener using `@EventListener` instead of an appropriate after-commit mechanism?
3. Is `@Transactional` applied by a proxy, or bypassed by self-invocation?
4. Which transaction published the event? Did a `REQUIRES_NEW` commit earlier?
5. Is `fallbackExecution` enabled, causing the listener to run outside any transaction?
6. Is the externalization adapter configured and running the right version?
7. Is the test inspecting the database through a separate transaction or only an uncommitted flushed object?
8. Are leftover messages arriving from another test due to unisolated topics/groups/queues?

**Fixes** must address the root cause; do not simply increase `Thread.sleep` or add retries. Especially, deleting a rollback test for being "flaky" can let a severe business consistency bug reach production.

## 32. Diagnosing events sent only after commit yet still unreliable

A happy-path test may prove messages arrive after commit while still leaving gaps:

| Symptom | Question |
| --- | --- |
| Broker outage loses events | Are publication persistence and recovery configured? |
| Kafka has duplicate messages | Does the consumer enforce idempotency by `eventId`? |
| Registry complete yet analytics empty | Does the consumer have lag/DLQ/deserialization errors? |
| DB rolled back yet topic has message | Is there a pre-commit/non-transactional publish path? |
| Stale event arrives after newer event | Are sequence/aggregate version and state machine present? |
| Module test PASS, broker test FAIL | Are adapter/route/serializer/broker configs right? |

**After-commit is a necessary condition for events describing committed business facts, not a full promise of end-to-end delivery and processing.**

## 33. Operational observability and metrics

A useful dashboard should separate:

- Number of `OrderConfirmed` events created in business logic.
- Number of publications recorded for externalization targets.
- Number of incomplete publications and oldest age (if registry persistence is enabled).
- Send/retry counts and adapter failure rate.
- Broker publish latency/ack errors.
- Consumer lag, DLQ, deduplication count, schema failures.
- Count of `CONFIRMED` orders missing downstream past business SLA.

Never log full payloads containing sensitive data just to debug transactions. Use `eventId`, `orderId`, and correlation IDs while honoring access and retention policies.

When the broker has received the message yet the consumer hasn't processed it, that is a **post-broker** issue that cannot be diagnosed from the producer's registry alone. A publication marked complete is not a business acknowledgement from the receiving service.

## 34. CI quality gate verifying after-commit

A suggested pipeline:

```text
Pull request
  |
  v
Compile + unit tests
  |
  v
ApplicationModules.verify()
  |-- No cycles?
  |-- Valid API/named interfaces?
  '-- Matching allowedDependencies?
  |
  v
@ApplicationModuleTest + PublishedEvents
  '-- Producer emits OrderConfirmed properly?
  |
  v
Transaction boundary tests (TestTransaction)
  |-- AFTER_COMMIT only on commit?
  '-- AFTER_ROLLBACK right branch?
  |
  v
Broker integration tests
  |-- No message before commit/rollback?
  '-- Right message after commit?
  |
  v
Registry persistence & failure tests
  '-- Broker outage/restart/recovery if guaranteed?
  |
  v
Consumer idempotency / contract tests
  '-- Duplicates/schema/ordering per business rules?
  |
  v
Merge when required gates PASS
```

For container-based tests, provide stable test brokers/databases, sensible timeouts, job isolation, and data cleanup. Slow integration tests can live in a separate CI job, provided they **actually run at required points** and failures block merge/release per policy.

Never just check that `mvn test` or `./gradlew test` exits 0 if configuration skips `ModularityTests`, integration tests, or tests marked `@Disabled`. Quality gates need evidence that tests actually executed.

## 35. Practical verification workflow from simple to complete

To take an `OrderConfirmed` flow to production:

1. **Write the business-fact contract.** Publish `OrderConfirmed` only when the order state transition is committed.
2. **Design a stable event.** Include `eventId`, `orderId`, timestamp, and minimal payload; never export JPA entities.
3. **Choose externalization policy.** `@Externalized` or programmatic selection, with an explicit adapter/route.
4. **Run `ApplicationModules.verify()`.** No dependency cycles or internal API access.
5. **Test producer with `PublishedEvents`.** Business logic emits the right event.
6. **Test transaction-bound listeners.** Use `TestTransaction` to verify commit/rollback explicitly.
7. **Test the database from a fresh transaction.** Confirm business state truly committed or rolled back.
8. **Test real transport.** Check events before/after commit with an isolated broker.
9. **Test registry persistence/recovery.** If zero loss across crashes is promised, test broker outage, restart, and resubmission.
10. **Test idempotent consumers.** Send duplicate event IDs and verify side effects occur once.
11. **Enable CI gates and monitoring.** Track incomplete publications, broker errors, consumer lag, and downstream state.

In real products, placing an integration event before or after a payment or stock reservation step also depends on which transaction owns the business fact. Do not equate "committed one table" with "entire checkout succeeded" when the workflow spans multiple states.

## 36. Quick verification checklist

| Item | Mandatory question |
| --- | --- |
| **Transaction owner** | Which transaction decides `OrderConfirmed` is a fact? |
| **Publish location** | Is the event published inside that transaction or outside it? |
| **Listener phase** | Under which phase is real externalization triggered? |
| **Rollback behavior** | Does rollback prevent false success events? |
| **Test semantics** | Do tests truly commit, or are they rolling back by default? |
| **DB assertion** | Is state re-read from a new transaction/connection? |
| **Broker evidence** | Are real messages read and route/payload verified? |
| **Registry** | Are persistent publication storage, transaction alignment, and resubmission configured? |
| **Recovery** | Are broker outage + restart tested? |
| **Duplicates** | Does the consumer guard side effects when receiving an event twice? |
| **Ordering** | Can late replays corrupt downstream state? |
| **Architecture** | Do `ApplicationModules.verify()` and `allowedDependencies` pass? |
| **CI** | Do required tests actually run and block merge on failure? |

This is a logical checklist; exact annotations, event registry APIs, table names, and configuration properties must be checked against **the Spring Modulith/Spring Boot version the project uses**.

## 37. Exercises and answers

### Exercise 1 — Does `PublishedEvents` prove after-commit?

An `@ApplicationModuleTest` calls `orders.place(...)`, `PublishedEvents` contains one `OrderConfirmed`, yet the test runs inside a transaction that rolls back automatically.

**Question:** Can we assert Kafka received the event after commit?

**Answer:** **No.** `PublishedEvents` only proves the event was published in the Spring context. The test transaction may never have committed and rolled back instead. Real commit checks and broker integration tests are required.

### Exercise 2 — Using `@EventListener` to call Kafka

`@EventListener` receives `OrderConfirmed` and sends to Kafka before the order-creation method finishes.

**Question:** What is the biggest risk?

**Answer:** The broker may receive the message before the transaction commits; if the transaction rolls back, downstream receives a false business fact. Design externalization bound to the proper phase/transaction—do not merely add `@Async`.

### Exercise 3 — Default test rollback

A test has `@Transactional` and a `@TransactionalEventListener(AFTER_COMMIT)` listener, yet the listener never runs.

**Question:** Is this necessarily a bug?

**Answer:** **No.** Test-managed transactions normally roll back by default, so `AFTER_COMMIT` never triggers. Use `TestTransaction.flagForCommit()/end()` or structure the test without an outer transaction so the service commits on its own.

### Exercise 4 — Is `flush()` enough?

A test calls `entityManager.flush()` and sees the SQL `UPDATE order SET status='CONFIRMED'` ran.

**Question:** Has commit been proven?

**Answer:** **Not yet.** `flush()` synchronizes the persistence context to the database, yet the transaction can still roll back. End the transaction with a commit and re-read from a fresh transaction/connection.

### Exercise 5 — Broker unavailable after commit

The order already committed, and externalization fails because Kafka is down.

**Question:** Should we roll back the order by throwing an exception from an after-commit listener?

**Answer:** **You cannot assume that will undo an already-committed transaction.** Event Publication Registry/outbox/recovery per design is needed; if business requires synchronous agreement with the broker, design a different contract.

### Exercise 6 — Broker ack then publisher crash

Kafka receives `OrderConfirmed(E)`, the publisher crashes before marking the publication complete, and recovery resends E.

**Question:** What does after-commit protect against, and what does it not protect against?

**Answer:** After-commit ensures sending happens once business state commits under proper configuration; **it does not prevent duplicates** between broker ack and completion. A stable `eventId` and an idempotent consumer are required.

### Exercise 7 — Nested transactions

An orchestration service opens an outer transaction, calls `orders.place(...)` with `REQUIRED`, and a later step marks rollback-only.

**Question:** Does `orders.place(...)` returning mean it committed?

**Answer:** **No.** It joined the outer transaction; durable state exists only once the outer transaction commits successfully. Tests must cover rollback-only branches rather than inferring from inner method returns.

### Exercise 8 — `@TransactionalEventListener(AFTER_COMMIT)` outside a transaction

A handler publishes an event outside any transaction, and the listener does not enable `fallbackExecution`.

**Question:** Will the listener definitely run?

**Answer:** **No.** Transaction-bound listeners normally skip execution when no transaction is active. If fallback is enabled, the listener can run **without a commit**; never use fallback to prove after-commit.

### Exercise 9 — Negative test polling for 1 ms

A rollback test polls Kafka once for 1 ms, sees no message, and passes.

**Question:** Is the evidence strong enough?

**Answer:** **No.** Asynchronous messages may arrive later, or the test consumer may use the wrong offset. Test isolation, phase/transaction verification, bounded observation with exact conditions, and registry/DB checks when applicable are needed.

### Exercise 10 — Event sent after commit yet consumer receives out of order

`OrderConfirmed` stalls in the registry; `OrderCancelled` reaches the broker first. On retry, `OrderConfirmed` arrives later.

**Question:** Does this violate after-commit, and what handling is needed?

**Answer:** **Not necessarily an after-commit violation.** Both transactions may have committed properly while delivery/receipt reordered due to retries. Ordering/aggregate versions/state machines are needed on the consumer.

### Exercise 11 — Completed differs from consumer processed

The registry marks the publication completed, yet analytics has not updated reports.

**Question:** Can this be called a registry bug?

**Answer:** **Not enough to conclude that.** Completion usually indicates target publication success per adapter, not consumer business acknowledgement. Check the broker, consumer lag, deserialization, and consumer transactions.

### Exercise 12 — Which CI gate is missing?

CI runs `ApplicationModules.verify()` and `PublishedEvents` tests; all pass. There are no transaction rollback or broker tests.

**Question:** Is the system protected from pre-commit event externalization?

**Answer:** **Not yet.** Those two tests do not prove externalization send timing. Add commit/rollback boundary tests with real transactions and broker integration tests with the real adapter.

## 38. Summary

**Verifying that events are externalized after commit** means proving outgoing messages reflect only business facts confirmed by the producer's transaction, while never publishing false facts when transactions roll back. Clearly separate **JVM event publication**, **database commit**, **externalization adapter send/broker ack**, and **consumer processing**.

In Spring Modulith, `@Externalized` denotes selecting an event for external delivery; `@TransactionalEventListener(AFTER_COMMIT)` expresses a Spring listener phase; and the Event Publication Registry can help track publications and recover when configured appropriately. **No single annotation automatically proves all of these guarantees.** Specifically, a default-rollback `@Transactional` test can prevent `AFTER_COMMIT` from running, and a passing `PublishedEvents` test does not prove the broker received the event after commit.

A reliable verification suite combines **`ApplicationModules.verify()`**, **`@ApplicationModuleTest`/`PublishedEvents`**, **`TestTransaction` across both commit and rollback branches**, **database assertions from a fresh transaction**, **broker integration tests** with the real adapter, **registry recovery/retry tests**, and **consumer idempotency tests**. Keeping required checks in **CI quality gates** prevents data-consistency bugs and architectural regressions before release.

## References

- [Spring Modulith — Working with Application Events and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework — Testing Transactions / TestTransaction](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
