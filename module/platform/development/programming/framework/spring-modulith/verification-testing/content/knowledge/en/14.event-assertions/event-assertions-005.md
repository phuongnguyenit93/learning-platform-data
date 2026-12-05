# Verifying Payload and Source Data

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, we verify the communication contract between application modules via events. Checking that an event was published only answers **"was an event emitted?"**; to prevent business regressions, we must ask **"does the payload match the source data?"**.

After this lesson, you can:

- Distinguish input data, post-processing domain state, database-persisted state, and event payload.
- Use `@ApplicationModuleTest`, `PublishedEvents.ofType(…)`, and `matching(…)` to locate the exact event for the transaction under test.
- Simultaneously verify **existence, count, correlation key, field-by-field content**, and **consistency with source data**.
- Write Spring Data JPA tests that reconcile an `OrderPaid` payload against the `PurchaseOrder` entity after a transaction.
- Detect events carrying another entity's ID, wrong currency, stale status, improperly rounded amounts, or fields copied mistakenly from a request.
- Understand the limitations of payload assertions when asynchronous processing, transaction rollbacks, and the Event Publication Registry are involved.

## 1. Why Checking Event Type Is Not Enough

Suppose the `orders` module records successful payment for an order and publishes `OrderPaid` for the invoicing and notification modules. The following test looks reasonable:

```java
orderPaymentService.pay(orderId);
assertThat(events.ofType(OrderPaid.class)).hasSize(1);
```

It verifies there is exactly one `OrderPaid` in the observed events, yet **fails to catch** several very real bugs:

| Payload bug | Why is it dangerous? |
| --- | --- |
| `event.orderId()` belongs to a different order | Receiving module processes the wrong transaction |
| `event.customerId()` is taken from a request parameter instead of the saved order | Invoice could be issued to the wrong customer |
| `event.amount()` is rounded or multiplied by the wrong factor | Incorrect revenue, invoices, and reconciliation |
| `event.currency()` is `USD` while the order is `VND` | Monetary amount is misinterpreted |
| `event.status()` is still `NEW` even though the order is paid | Consumer receives stale status information |
| Event holds a reference to a mutable JPA entity | Payload can mutate after publishing, or depend on lazy loading / persistence context lifecycle |

An event fulfills its contract only when it has the **right type, right transaction, right count, and accurate business data**.

> In this lesson, "source data" means reliable data determining what values a payload must have: controlled input fixtures, domain state after applying business rules, and data read back from a repository across an appropriate transaction boundary. Do not assume every client-supplied value is the source of truth.

## 2. Reconciliation Model: From Source to Event

A solid payload check needs to identify the **authoritative source for each field**.

```mermaid
flowchart LR
    A["Test fixture: orderId, customerId, total, currency"] --> B["PurchaseOrder saved in DB"]
    B --> C["OrderPaymentService.pay(orderId)"]
    C --> D["Entity transitions NEW → PAID"]
    D --> E["publishEvent(OrderPaid snapshot)"]
    E --> F["PublishedEvents in test"]
    D --> G["Transaction commit"]
    G --> H["Repository reloads entity"]
    A -.-> I["Independent assertions"]
    F --> I
    H --> I
```

The test should check two complementary relationships:

1. **Payload ↔ expected fixture:** The event must match business values explicitly set up by the test, such as `expectedCustomerId`, `expectedAmount`, and `expectedCurrency`.
2. **Payload ↔ persisted data:** The event must match the entity reloaded from the repository, with the post-operation status (`PAID`), not the prior status (`NEW`).

Comparing the payload only against the entity can miss a **common-mode bug**: if both the database and the event store the wrong `customerId` due to a buggy assignment, the two objects still "match". Thus, an **independent oracle** from the test fixture or business rules is needed as well.

### 2.1. Source-of-Truth Table per Field

| `OrderPaid` field | Expected source | Primary assertion |
| --- | --- | --- |
| `orderId` | Order identifier created by test and passed to `pay` | Equals `expectedOrderId` and entity ID |
| `customerId` | Saved order owner, not taken directly from the client at payment step | Equals `expectedCustomerId` and `persisted.customerId` |
| `amount` | Validated order total | Numeric comparison against `expectedAmount` and `persisted.total` |
| `currency` | Accepted currency of the order | Equals `expectedCurrency` and `persisted.currency` |
| `status` | Status **after** successful payment | Equals `OrderStatus.PAID` and `persisted.status` |

If the system applies promotions, taxes, fees, or currency conversion, the expected source must reflect the **verified pricing rule**, not merely copy request fields.

## 3. Preparing the Test Environment

The example uses Java 17+, Spring Boot, Spring Data JPA, Spring Modulith, JUnit Jupiter, and AssertJ. Relevant dependencies (Maven; versions managed via your project's Spring Boot / Spring Modulith BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

The example assumes a Spring Boot application configured to scan `com.example.shop` and tests using an H2 datasource whose schema contains a `purchase_orders` table. In a real project, apply migrations (Flyway/Liquibase) or schema generation matching your test profile; the snippet does not assume H2 can always replace your production database.

Place tests in package `com.example.shop.orders`, matching the application module under verification. `@ApplicationModuleTest` defaults to starting only the selected module, so the module's repositories/services must be within bootstrap scope or provided with suitable test fixtures.

## 4. Building the Example: Source Data PurchaseOrder and Event OrderPaid

### 4.1. Business Status and Entity

File `OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    NEW,
    PAID
}
```

File `PurchaseOrder.java`:

```java
package com.example.shop.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @Column(nullable = false)
    private UUID customerId;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    @Column(nullable = false, length = 3)
    private String currency;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status = OrderStatus.NEW;

    protected PurchaseOrder() {
        // JPA requires a no-arg constructor.
    }

    public PurchaseOrder(
            UUID id,
            UUID customerId,
            BigDecimal total,
            String currency) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.total = Objects.requireNonNull(total);
        this.currency = Objects.requireNonNull(currency);
    }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException("Order is not NEW");
        }
        if (total.signum() <= 0) {
            throw new IllegalStateException("Order total must be positive");
        }
        status = OrderStatus.PAID;
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public BigDecimal getTotal() { return total; }
    public String getCurrency() { return currency; }
    public OrderStatus getStatus() { return status; }
}
```

This entity holds **accepted and persisted data for the order**. The payment API in this example only accepts `orderId` and loads the entity; it does not allow the client to arbitrarily override `customerId` or `total`.

### 4.2. Event as a Snapshot of Data at Publish Time

File `OrderPaid.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaid(
        UUID orderId,
        UUID customerId,
        BigDecimal amount,
        String currency,
        OrderStatus status) {
}
```

`OrderPaid` uses a `record` with independently comparable values. Do not put the entire `PurchaseOrder` (a JPA entity with mutable state and lazy relationships) into the payload. An event should be a **snapshot** of required fields without exposing data outside the public inter-module contract.

File `OrderRepository.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {
}
```

### 4.3. Service Loads Source Data, Changes State, Then Publishes

File `OrderPaymentService.java`:

```java
package com.example.shop.orders;

import java.util.NoSuchElementException;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void pay(UUID orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new NoSuchElementException(
                        "Order not found: " + orderId));

        order.markPaid();

        // Snapshot is built from the entity after the state transition.
        publisher.publishEvent(new OrderPaid(
                order.getId(),
                order.getCustomerId(),
                order.getTotal(),
                order.getCurrency(),
                order.getStatus()));
    }
}
```

`@Transactional` places the state transition inside a transaction. When the method finishes normally, JPA flushes and commits data according to actual transaction configuration. For a managed entity, JPA dirty checking writes the `status` change without necessarily calling `save` again.

Note on timing: `publishEvent(…)` in this example runs **before commit**. `PublishedEvents` can observe an event even if the transaction later rolls back. Therefore, concluding "the event was published" and "the source data committed successfully" require two distinct checks.

## 5. Tests Reconciling Payload Against Source Data

Place `OrderPayloadAssertionsTests.java` in `src/test/java/com/example/shop/orders`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.NoSuchElementException;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPayloadAssertionsTests {

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderPaymentService orderPaymentService;

    @Test
    void eventPayloadMatchesFixtureAndPersistedOrder(
            PublishedEvents events) {

        // Given: create source data independently of the service.
        UUID expectedOrderId = UUID.randomUUID();
        UUID expectedCustomerId = UUID.randomUUID();
        BigDecimal expectedAmount = new BigDecimal("125000.00");
        String expectedCurrency = "VND";

        orders.saveAndFlush(new PurchaseOrder(
                expectedOrderId,
                expectedCustomerId,
                expectedAmount,
                expectedCurrency));

        // When: service loads the entity and transitions it to PAID.
        orderPaymentService.pay(expectedOrderId);

        // Then (1): persisted data matches fixture and business rules.
        PurchaseOrder persisted = orders.findById(expectedOrderId)
                .orElseThrow();
        assertThat(persisted.getId()).isEqualTo(expectedOrderId);
        assertThat(persisted.getCustomerId())
                .isEqualTo(expectedCustomerId);
        assertThat(persisted.getTotal())
                .isEqualByComparingTo(expectedAmount);
        assertThat(persisted.getCurrency())
                .isEqualTo(expectedCurrency);
        assertThat(persisted.getStatus())
                .isEqualTo(OrderStatus.PAID);

        // Then (2): find the exact event using the correlation key.
        var matchingEvents = events.ofType(OrderPaid.class)
                .matching(event ->
                        expectedOrderId.equals(event.orderId()));

        // Then (3): payload matches fixture AND post-processing entity.
        assertThat(matchingEvents)
                .hasSize(1)
                .allSatisfy(event -> {
                    assertThat(event.orderId())
                            .isEqualTo(expectedOrderId)
                            .isEqualTo(persisted.getId());

                    assertThat(event.customerId())
                            .isEqualTo(expectedCustomerId)
                            .isEqualTo(persisted.getCustomerId());

                    assertThat(event.amount())
                            .isEqualByComparingTo(expectedAmount)
                            .isEqualByComparingTo(persisted.getTotal());

                    assertThat(event.currency())
                            .isEqualTo(expectedCurrency)
                            .isEqualTo(persisted.getCurrency());

                    assertThat(event.status())
                            .isEqualTo(OrderStatus.PAID)
                            .isEqualTo(persisted.getStatus());
                });
    }

    @Test
    void missingOrderMustNotPublishOrderPaid(
            PublishedEvents events) {

        UUID unknownOrderId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orderPaymentService.pay(unknownOrderId))
                .isInstanceOf(NoSuchElementException.class);

        assertThat(events.ofType(OrderPaid.class)
                .matching(event ->
                        unknownOrderId.equals(event.orderId())))
                .isEmpty();
    }

    @Test
    void invalidTotalMustNotPublishOrChangeOrder(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        orders.saveAndFlush(new PurchaseOrder(
                orderId, customerId, BigDecimal.ZERO, "VND"));

        assertThatThrownBy(() -> orderPaymentService.pay(orderId))
                .isInstanceOf(IllegalStateException.class);

        PurchaseOrder persisted = orders.findById(orderId)
                .orElseThrow();
        assertThat(persisted.getStatus()).isEqualTo(OrderStatus.NEW);
        assertThat(persisted.getTotal())
                .isEqualByComparingTo(BigDecimal.ZERO);

        assertThat(events.ofType(OrderPaid.class)
                .matching(event -> orderId.equals(event.orderId())))
                .isEmpty();
    }
}
```

### 5.1. Why Are Both `hasSize(1)` and `allSatisfy(…)` Needed?

- `hasSize(1)` asserts **exactly one** `OrderPaid` with the expected `orderId`. If the event is missing or published twice, the test fails.
- `allSatisfy(…)` checks every field of each filtered event. If exactly one event is published but `amount`, `currency`, or `customerId` is wrong, the test fails.
- If you **only** use `allSatisfy(…)` on an empty set, the check can pass because no element violates the predicate. Therefore, never omit the presence or count assertion.

### 5.2. Why Reload from the Repository?

`PublishedEvents` only tells you what data the event carried. It does not by itself assert that the transaction committed or that the entity changed to `PAID`. Reloading `OrderRepository` after the service call completes verifies the persistence layer.

The test uses a `@Transactional` service without putting `@Transactional` on the entire test method. This ensures that when `pay(…)` returns normally, the service transaction has typically committed, and the repository is queried in a fresh call. If your project wraps tests in an outer transaction with automatic rollback or uses asynchronous processing, explicitly identify the commit boundary and how data is inspected.

Comparing a payload against a repository is only valid when you understand **read timing**. An event describes a change that occurred at time T, whereas the entity may continue changing at T+1. Do not assume a historical event always matches the entity's latest state.

### 5.3. Why Does the Test Keep an Independent Expected Fixture?

Suppose a developer accidentally changes both persistence logic and event-publishing logic to pull `customerId` from another order. If the test only compares `event.customerId()` against `persisted.customerId`, it will still pass. The third assertion against `expectedCustomerId` from the fixture makes the test catch the bug.

Verifying against **two independent sources of expectation** is especially valuable for financial data, customer identities, security state, and fields that undergo business transformations.

## 6. Filter the Exact Event Before Checking Payload

If a test publishes multiple events, do not arbitrarily pick the first one. `PublishedEvents` may hold events from different actions within the same test method.

For example, a test triggers payment for orders A and B:

```java
orderPaymentService.pay(orderA);
orderPaymentService.pay(orderB);

var eventsForA = events.ofType(OrderPaid.class)
        .matching(event -> orderA.equals(event.orderId()));
var eventsForB = events.ofType(OrderPaid.class)
        .matching(event -> orderB.equals(event.orderId()));

assertThat(eventsForA).hasSize(1);
assertThat(eventsForB).hasSize(1);
assertThat(events.ofType(OrderPaid.class)).hasSize(2);
```

This snippet assumes both orders have been prepared in the repository and that `orderA`, `orderB`, `orderPaymentService`, and `events` are available in the test. Two separate per-ID assertions prevent a case where "order A emits two events, order B emits none" while the total still equals 2.

Do not filter by an overly broad field such as `currency == "VND"` when multiple orders share the same currency. A highly selective field like `orderId` ties the assertion to the exact transaction the test triggered.

## 7. Techniques for Checking Each Payload Data Type

| Data type | Recommended comparison | Note |
| --- | --- | --- |
| `UUID` / `String` | `isEqualTo(expected)` or `expected.equals(actual)` | Never use `==` on objects |
| `enum` | `isEqualTo(OrderStatus.PAID)` | Verify the exact business status |
| `BigDecimal` | `isEqualByComparingTo(expected)` | Compares numeric value without enforcing scale |
| `Instant` / `OffsetDateTime` | Compare against a fixed `Clock` or reasonable time window | Avoid exact expectations against system clock |
| Item lists | Compare content by key or by order if required by contract | Do not assume ordering if source does not guarantee it |
| Nested DTOs | `extracting(…)`, `satisfies(…)`, or `usingRecursiveComparison()` | Only compare fields belonging to the contract |
| Normalized data | Compare against independently applied business rules | E.g., currency code normalization, region codes, tax rates |

### 7.1. BigDecimal: Numeric Value and Scale

`new BigDecimal("125000.0").equals(new BigDecimal("125000.00"))` is `false` because their scales differ. However:

```java
assertThat(new BigDecimal("125000.0"))
        .isEqualByComparingTo(new BigDecimal("125000.00"));
```

This assertion passes because it compares numeric value. When scale itself is part of the serialization or accounting format contract, assert scale or the prescribed normalization explicitly; do not blindly ignore scale in every situation.

### 7.2. Time and Derived Data

If `OrderPaid` includes `occurredAt`, do not check it with `Instant.now()` called after the event was published: two different clock reads make the test flaky. A better approach is injecting `java.time.Clock` into the publisher, using `Clock.fixed(…)` in tests, and comparing against the fixed `Instant`.

For transformations such as discounts, taxes, or currency conversions, write expectations based on **defined rules**. If both the service and the test call the same buggy calculation helper without an independent expectation, the test can let logic bugs slip through.

### 7.3. `null` Values and Sensitive Data

Do not treat `null` fields as valid by default. If the contract states `customerId` must always be present, assert `isNotNull()` or `isEqualTo(expectedCustomerId)`. Conversely, do not include passwords, tokens, sensitive payment credentials, or entire entities in an event merely for test convenience; the payload should contain the minimal data needed by consuming modules.

## 8. Payloads Are Snapshots, Not References to Mutable Entities

Compare these two publishing approaches:

```java
// Avoid: event directly carries a mutable entity/JPA proxy.
publisher.publishEvent(new OrderPaidEntityEvent(order));

// Prefer: event carries a snapshot of the contract fields.
publisher.publishEvent(new OrderPaid(
        order.getId(),
        order.getCustomerId(),
        order.getTotal(),
        order.getCurrency(),
        order.getStatus()));
```

When an event retains a reference to an entity and the entity is modified after publishing, a listener can read a different version of the data than existed when the event was created. This also creates coupling through entity/lazy relationships across modules. Snapshots make payload reconciliation clear, easy to serialize, and convenient for independent consumers.

A good snapshot should:

1. Include domain fields meaningful to consumers, with clear naming and unit conventions.
2. Use stable data types that can be verified independently.
3. Reflect only changes confirmed by business rules at publish time.
4. Be versioned or have a compatibility strategy when the payload contract needs to evolve.

The immutability of a `record` prevents reassigning field references, yet if a field references a mutable object (such as a modifiable `List`), a defensive copy is still required. `UUID`, `String`, `BigDecimal`, and `enum` in `OrderPaid` are stable choices for this example.

## 9. Distinguishing Payload Testing from Listeners and Transactions

`PublishedEvents` is used to verify **that an event was published and what data it carried**. It does not assert that another listener finished processing the event or that the Event Publication Registry marked the publication completed.

| Question | Appropriate verification |
| --- | --- |
| Did `OrderPaymentService` publish `OrderPaid`? | `PublishedEvents.ofType(OrderPaid.class)` |
| Does the payload have the right ID, amount, status? | `matching(…)`, `hasSize(1)`, `allSatisfy(…)` |
| Was the order saved as `PAID` after the operation? | Reload `OrderRepository` across an appropriate transaction boundary |
| Did the `AFTER_COMMIT` listener issue an invoice? | Integration test checking the invoice after commit |
| Did the asynchronous listener finish? | `Scenario` or wait condition for side effects |
| Was the publication tracked/completed by the registry? | Event Publication Registry tests and related listener configuration |
| Does the module improperly depend on internals of another module? | `ApplicationModules.verify()` |

In particular, when `@TransactionalEventListener(phase = AFTER_COMMIT)` is used, listener execution depends on commit. A test that rolls back its transaction by default may still see the event in `PublishedEvents` even though the `AFTER_COMMIT` listener never ran. To verify listener outcomes, use a real committing transaction and inspect the state afterward.

### 9.1. Events Published Before Rollback

Suppose the service publishes `OrderPaid` and then an error causes the transaction to roll back. An event may still be observed by the test capturer because `publishEvent(…)` was already called, while the database does not save the `PAID` status. Never infer transaction success solely because `PublishedEvents` contains the event.

If the system requirement is **to publish events meaningful to consumers only after commit**, design transaction-aware event mechanisms, suitable listener phases, or a publication registry/outbox per your architecture. Payload tests and transaction tests must be structured to catch both classes of bugs.

### 9.2. Payloads Over a Message Broker

A Spring application event also does not guarantee that a message was successfully sent over Kafka/RabbitMQ or another transport. If downstream consumers rely on a serialized representation, also test mapping from domain event to message DTO, schema compatibility, keys, headers, and numeric/time formatting; assertions on `PublishedEvents` only inspect Java objects on the publishing side.

## 10. Common Pitfalls and Diagnostics

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Test passes even with wrong `customerId` in event | Only checked `ofType` and count | Assert fields against expected fixture and repository |
| Event has wrong amount yet event-vs-entity comparison passes | Same transformation bug appears in both places | Add an independent oracle from rules/fixture |
| Test passes when no events exist | Only called `allSatisfy` on an empty set | Add `hasSize(1)` |
| Test reads event from a different order | Did not filter by correlation key | Use `matching(e -> expectedOrderId.equals(e.orderId()))` |
| `BigDecimal` comparison gives unexpected result | Used `equals` with different scales | Use `isEqualByComparingTo` when contract compares numeric value |
| Payload is right but DB is still `NEW` | Transaction rolled back / not committed, or broken persistence logic | Check transaction boundaries, reload repository |
| Payload mutates when entity is edited | Event holds reference to mutable entity | Publish a snapshot record/DTO |
| Test flakes on timestamp | Compared against `Instant.now()` at a different moment | Inject a controllable `Clock` |
| Event test passes but invoice not created | Async or `AFTER_COMMIT` listener not finished | Use `Scenario` and assertions on listener outcomes |

## 11. Hands-on Exercise

Using the `PurchaseOrder` / `OrderPaid` example above:

1. **Correct payload:** create a VND order with `total = 125000.00`, transition it to `PAID`, and assert a single `OrderPaid` matching both the fixture and the repository.
2. **Wrong customer:** intentionally modify the publisher to use `UUID.randomUUID()` instead of `order.getCustomerId()`. Verify the test fails, then revert.
3. **Wrong amount:** intentionally add `BigDecimal.ONE` to the event's `amount` while keeping the database accurate. The test must pinpoint the wrong `amount` field.
4. **Wrong status:** move snapshot creation above `order.markPaid()`. The test must catch `event.status() == NEW` while expected and database are `PAID`.
5. **Error branch:** use an order with `total = 0`; verify the transaction does not change state and does not publish `OrderPaid`.
6. **Two orders:** invoke payment for two orders with different IDs, asserting exactly one event per ID without mixing customers or amounts between them.
7. **Transactions and listeners:** if your project has an `AFTER_COMMIT` listener, add an integration test verifying the invoice is created after commit, using a wait condition if the listener runs asynchronously.

**Completion criteria:** every intentional bug in ID, customer, amount, status, or publication count fails at least one test. After reverting the buggy code, the test suite passes against accurate source data.

## 12. Knowledge Check

**Question 1.** Does `assertThat(events.ofType(OrderPaid.class)).hasSize(1)` prove the payload is correct?

**Answer:** Not yet. It only checks the number of events of type `OrderPaid`. You need to filter by `orderId` and assert the event's fields.

**Question 2.** Why can comparing only `event.amount()` with `persisted.total` still miss bugs?

**Answer:** If both were miscalculated by the same shared bug, they would still be equal. You should also verify against an independent expected value from a fixture or pricing rule.

**Question 3.** After a service call, `PublishedEvents` contains `OrderPaid`, yet the database does not have `PAID` saved. Can you conclude the transaction committed?

**Answer:** No. The event may have been published before the transaction rolled back. You must check persistence state across the commit boundary.

**Question 4.** What are the risks of putting a JPA entity directly inside an event?

**Answer:** The event holds mutable data and can depend on the persistence context or lazy relationships. Immutable snapshots keep contracts clear, stable, and loosely coupled.

**Question 5.** Can `ApplicationModules.verify()` replace payload testing?

**Answer:** No. It checks inter-module dependency rules at the architectural level. Payload verification is runtime behavior testing in `@ApplicationModuleTest`. Both test types complement each other in CI.

## Conclusion

To verify payloads and source data in Spring Modulith, prepare clear expected data, trigger business logic in `@ApplicationModuleTest`, use `PublishedEvents` to select the right event by type and `orderId`, and verify **exactly one event** whose fields match both the fixture and the persisted domain state. Place assertions at appropriate transaction boundaries and distinguish event publishing from listener processing. Combining payload tests with database checks, `Scenario` (when waiting for side effects), and `ApplicationModules.verify()` allows CI quality gates to prevent event contract errors, data bugs, and architectural violations simultaneously.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — PublishedEvents Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith — PublishedEvents.TypedPublishedEvents Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
- [AssertJ — Core assertions](https://assertj.github.io/doc/#assertj-core-assertions-guide)
