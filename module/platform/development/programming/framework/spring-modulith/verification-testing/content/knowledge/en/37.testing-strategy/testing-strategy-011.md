# Documenting the Scope of What Tests Do Not Prove

## 1. Writing "Does Not Prove" Explicitly Alongside Every PASS

A green test named `paymentEventIsPublished()` does not mean the payment was written to the database, a downstream listener ran, or the broker acknowledged anything. It may only prove a single call to `ApplicationEventPublisher.publishEvent(...)` occurred. If the report claims **"payment flow verified end-to-end,"** the team has inferred far beyond the evidence the test actually provides.

**Core focus of this lesson:** for every critical test, document explicitly its **supported claims** and **non-claims** (what the test does not prove), alongside execution conditions and which other tests close each gap. This is not a generic disclaimer saying "tests cannot prove everything"; it is a **reviewable engineering artifact** appearing right in code, test documentation, or CI evidence reports.

In the `SPRING_MODULITH_VERIFICATION_TESTING` track, we verify Spring Modulith architectural boundaries using `ApplicationModules` and module dependency rules, use `@ApplicationModuleTest` for events, databases, and integration, and organize CI quality gates to prevent bad dependencies and regressions. This chapter is **Choosing a Testing Strategy**: the conclusion boundary of each test is precisely what guides choosing unit, module, adapter, or full integration tiers.

### 1.1. A minimal evidence sheet

| Field recorded | Must answer |
| --- | --- |
| **Claim** | When the test PASSES, what **specific** fact is established? |
| **Real SUT executed** | Which classes/modules/adapters/listeners/DBs/brokers are real? |
| **Doubles and assumptions** | Which dependencies are mocks/stubs/fakes? What config, transactions, or inputs are assumed? |
| **Stimulus** | Which path does the test trigger: service call, Spring event publish, HTTP, Kafka/RabbitMQ send? |
| **Oracle** | What does the test observe: interactions, `PublishedEvents`, committed state, registry publications, or broker acks? |
| **Non-claims** | Which tempting conclusions **must not be inferred** from that oracle? |
| **Gap owner** | Which other test/suite covers the missing piece? If none exists, who owns the risk? |

Example:

```text
TEST: OrderPublisherModuleTests.publishesExpectedEvent
CLAIM: orders emits one OrderSubmitted with right eventId/orderId/SKU/quantity
REAL: OrderPlacement + Spring event publication inside module test
DOUBLE: PSP/email port may be stubbed; inventory listener not bootstrapped
ORACLE: PublishedEvents.ofType(OrderSubmitted).matching(eventId)
NON-CLAIMS:
  - inventory processed or committed the reservation
  - Event Publication Registry completed or retried properly
  - Kafka/RabbitMQ received or acked the message
  - all inputs or concurrent executions succeed
GAP OWNER:
  - InventoryConsumerModuleTests
  - OrderToInventoryIntegrationIT
  - BrokerTransportIT if production uses a broker
```

This is a **sheet template**, not actual run output. In real projects, link each gap to concrete test IDs or issues; never create a vague label like "covered by integration tests" without knowing which tests exist and whether CI runs them.

### 1.2. Two reasoning fallacies to block

1. **Equating one step's success with the whole workflow's success:** publisher called method ≠ event delivered ≠ listener committed ≠ registry completed ≠ broker acknowledged.
2. **Equating one PASS with universal correctness:** one input, one DB state, one execution order, and one profile do not prove all inputs, interleavings, or production deployments.

Good non-claims are **specific, verifiable, and actionable**. Writing "does not guarantee absolute correctness" is too vague; writing "does not run the consumer so reservation commit is unverified" is genuinely useful.

## 2. Using an "Evidence Ledger" to Avoid Conflating Verification Tiers

A sample business flow: `orders` publishes `OrderSubmitted`, `inventory` receives it and writes `Reservation`; the database is PostgreSQL, and an external adapter may also publish to RabbitMQ. Different links require **different oracles**.

| Test / evidence source | Proven when PASSING | **Not proven** | Complementary check |
| --- | --- | --- | --- |
| Mockito use-case unit test | Service calls port with right arguments | Real port adapter, Spring wiring, DB commit | Adapter contract and module tests |
| `ApplicationModules.of(...).verify()` | Module dependencies comply with configured rules | Events published, listener side effects | Producer/consumer/integration |
| Producer `@ApplicationModuleTest` + `PublishedEvents` | Right Spring event published within module scope | Consumer listener ran, broker acked, downstream DB | Consumer/cross-module tests |
| Consumer `@ApplicationModuleTest` + `Scenario` | Real handler writes right state from test-emitted event | Real producer actually emits that event | Producer test and cross-module integration |
| `@SpringBootTest` producer→consumer | Real beans and in-process path create business state | Broker transport if bypassed; recovery across restarts | Broker/registry recovery tests |
| PostgreSQL Testcontainers repository test | Mappings and SQL/constraints/transactions on real engine | PSP, Kafka/RabbitMQ, logic in other adapters | Contract/integration tests |
| RabbitMQ/Kafka transport test | Routing, serialization, acks/offsets in test topology | Business aggregate necessarily committed properly | Consumer/public-state tests |
| Registry recovery test | Publication/target tracked/retried per tested provider | Exactly-once across all crashes/restarts or other providers | Scoped idempotency/restart tests |
| Green CI suite | Tasks that **actually ran** reported no failures per their oracles | `SKIPPED`/`NOT_RUN` tasks or production environments | CI manifest + missing-gap gate |

An **evidence ledger** is not a rubber-stamp checklist. It must let reviewers ask: *"If bug X enters production, which test turns red?"* If no test with the right SUT and oracle can be named, **the evidence gap remains open**.

### 2.1. Using uniform phrasing during test review

For every test, complete both clauses:

- **"This test proves..."** with a concrete behavior and oracle: "after `OrderPlacement.place(...)`, `PublishedEvents` contains `OrderSubmitted` with matching event ID and payload."
- **"This test does not prove..."** with an unexecuted link: "no `inventory` listener or PostgreSQL commit was observed."

Never write "integration OK" when a test merely mocks `ReservationQueries` to return expected data. A real SUT is mandatory for that conclusion, regardless of whether the class is named `IntegrationTest`.

### 2.2. Specifying the observation milestone and window

A test can inspect events over a finite **execution window**. That alone does not prove an event will **never** appear later, especially with active retry workers, timers, or incomplete publications. State wait conditions explicitly: "after attempt 2 reports completion, receipt count remains 1," rather than "no second receipt exists."

## 3. Mockito Unit Tests: Proving Caller Contracts, Not Real Dependencies

Suppose a use case asks a gateway to capture funds and then requests emitting `PaymentCaptured`. A unit test can isolate the gateway to check inputs and payloads, yet must never conclude the real remote gateway sent/received the request or Spring listeners processed it.

### 3.1. Sample types

```java
// File: com/example/shop/payments/ChargePort.java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;

public interface ChargePort {
    ChargeReceipt capture(
            UUID orderId, BigDecimal amount, String idempotencyKey);
}
```

```java
// File: com/example/shop/payments/ChargeReceipt.java
package com.example.shop.payments;

public record ChargeReceipt(String providerReference) {}
```

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.util.UUID;

public record PaymentCaptured(
        UUID eventId, UUID orderId, String providerReference) {}
```

```java
// File: com/example/shop/payments/CaptureApplicationService.java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;

import com.example.shop.payments.events.PaymentCaptured;
import org.springframework.context.ApplicationEventPublisher;

public final class CaptureApplicationService {

    private final ChargePort gateway;
    private final ApplicationEventPublisher events;

    public CaptureApplicationService(
            ChargePort gateway, ApplicationEventPublisher events) {
        this.gateway = gateway;
        this.events = events;
    }

    public void capture(
            UUID orderId, BigDecimal amount, String idempotencyKey) {

        ChargeReceipt receipt =
                gateway.capture(orderId, amount, idempotencyKey);

        events.publishEvent(new PaymentCaptured(
                UUID.randomUUID(), orderId, receipt.providerReference()));
    }
}
```

This is a **minimal orchestration** example. Production payment workflows need transactions, idempotency, unknown-outcome handling, and reconciliation; publishing an event right after a network response does not prove payment is durably recorded in a DB.

### 3.2. JUnit/Mockito with non-claims documented right beside the test

```java
package com.example.shop.payments;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.UUID;

import com.example.shop.payments.events.PaymentCaptured;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.context.ApplicationEventPublisher;

@ExtendWith(MockitoExtension.class)
class CaptureApplicationServiceTest {

    @Mock ChargePort gateway;
    @Mock ApplicationEventPublisher publisher;

    /**
     * CLAIM:
     * - Service calls ChargePort with right order/amount/key.
     * - Service requests publishing PaymentCaptured with right payload.
     *
     * NON-CLAIMS:
     * - Does not prove real PSP captured funds.
     * - Does not prove Spring dispatched to listeners.
     * - Does not prove DB/registry/broker committed or acked.
     * GAP: ChargeAdapterContractIT, PaymentConsumerModuleTests.
     */
    @Test
    void passesExpectedArgumentsAndRequestsEventPublication() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");
        String key = "payment-" + UUID.randomUUID();

        when(gateway.capture(orderId, amount, key))
                .thenReturn(new ChargeReceipt("psp-ref-001"));

        var service =
                new CaptureApplicationService(gateway, publisher);
        service.capture(orderId, amount, key);

        verify(gateway).capture(orderId, amount, key);

        ArgumentCaptor<PaymentCaptured> captor =
                ArgumentCaptor.forClass(PaymentCaptured.class);
        verify(publisher).publishEvent(captor.capture());

        PaymentCaptured requested = captor.getValue();
        assertThat(requested.eventId()).isNotNull();
        assertThat(requested.orderId()).isEqualTo(orderId);
        assertThat(requested.providerReference())
                .isEqualTo("psp-ref-001");
    }
}
```

**Actual evidence:** the mock `gateway` returns a receipt; the mock `publisher` records a method call with payload. `ApplicationEventPublisher` does not actually dispatch because it is mocked.

**Mandatory non-claims:** HTTP 409/503 error mapping, PSP idempotency, transactions, listener registration, `@TransactionalEventListener(AFTER_COMMIT)`, Event Publication Registry, RabbitMQ/Kafka.

### 3.3. The trap of turning `verify(...)` into a bigger promise

`verify(publisher).publishEvent(...)` does not mean **the event reached consumers**. `verify(gateway).capture(...)` does not mean the remote server received the request. A `@Test` labeled "payment captured end-to-end" that runs only the service and mocks is **a misleading test name**. Name tests after what is verified: `requestsPublicationWithExpectedPayload`.

If a test uses a mocked repository with `when(findById).thenReturn(paid)`, asserting state `PAID` only proves the stub returned that value. Never build an oracle out of **the very value you stubbed** and call it persistence testing.

## 4. Producer Module Test: `PublishedEvents` Is Not Proof the Consumer Committed

The `orders` module test invokes a public command and observes the published `OrderSubmitted` event. This is stronger than a Mockito publisher unit test: Spring's `ApplicationContext` and publication path run for real **within module test scope**.

### 4.1. Event and public command contracts

```java
// File: com/example/shop/orders/events/OrderSubmitted.java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity) {}
```

```java
// File: com/example/shop/orders/PlaceOrderResult.java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderResult(UUID orderId, UUID eventId) {}
```

```java
// File: com/example/shop/orders/OrderPlacement.java
package com.example.shop.orders;

public interface OrderPlacement {
    PlaceOrderResult place(String sku, int quantity);
}
```

These types are **contracts defined by the sample application**, not supplied by Spring Modulith. `PlaceOrderResult.eventId()` gives tests a correlation ID; real applications may use another correlation mechanism.

### 4.2. JUnit producer test and proof boundaries

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import com.example.shop.orders.events.OrderSubmitted;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublisherModuleTests {

    @Autowired OrderPlacement orders;

    /**
     * CLAIM: OrderPlacement emits OrderSubmitted with right ID/payload
     * via Spring application event publication inside the module test.
     * NON-CLAIMS: Inventory listener may not be bootstrapped;
     * does not prove reservation commit or AMQP/Kafka ack.
     * GAP: InventoryConsumerModuleTests, OrderToInventoryIT.
     */
    @Test
    void publishesOrderSubmittedForCurrentOrder(
            PublishedEvents publishedEvents) {

        String sku = "SKU-" + UUID.randomUUID();
        PlaceOrderResult placed = orders.place(sku, 2);

        var matches = publishedEvents.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::eventId, placed.eventId());

        assertThat(matches).hasSize(1);

        OrderSubmitted event = matches.iterator().next();
        assertThat(event.orderId()).isEqualTo(placed.orderId());
        assertThat(event.sku()).isEqualTo(sku);
        assertThat(event.quantity()).isEqualTo(2);
    }
}
```

**Execution prerequisites:** the `orders` module needs an `OrderPlacement` implementation and any beans/transactions/schemas the command uses. The test mocks neither `OrderPlacement` nor the Spring event publisher. If the command calls an external PSP/email service, replace that specific **external port** with a test double to keep scope focused.

**Exact conclusion upon PASS:** the producer emitted one `OrderSubmitted` matching the invocation's `eventId` within the Spring Modulith test context.

**Must not be concluded:**

- `inventory` received the event, created a reservation, or committed stock.
- All other subscribers completed or the Event Publication Registry marked completion.
- The event crossed the network/broker, Kafka offsets committed, or RabbitMQ acked.
- Replaying the same logical event after restarts/retries remains idempotent.
- Exactly one event exists **system-wide** across all executions; the assertion applies strictly to the test's recording/scope.

### 4.3. `@ApplicationModuleTest` does not mean "full integration"

Spring Modulith's bootstrap scope depends on the module, annotation mode, and dependencies. If `inventory` is a **downstream consumer** of `orders` events, running an `orders` module test does not automatically bootstrap the consumer. Even `ALL_DEPENDENCIES` primarily expands **dependencies of the tested module**, not "every module listening to its events."

Therefore, record in the evidence sheet **which listeners actually exist in the context**, rather than claiming "inventory integrated" from the annotation name alone.

## 5. Consumer Module Test: `Scenario` Proves the Handler, Not the Real Producer

Now test the `inventory` module: directly emit an `OrderSubmitted` matching the public contract, wait for the real listener to update the reservation, and read state through the query API.

### 5.1. Public read model and fixture

```java
// File: com/example/shop/inventory/ReservationView.java
package com.example.shop.inventory;

import java.util.UUID;

public record ReservationView(
        UUID orderId,
        UUID sourceEventId,
        String sku,
        int quantity,
        boolean reserved) {

    public boolean matches(
            UUID expectedEventId, String expectedSku, int expectedQuantity) {
        return reserved
                && expectedEventId.equals(sourceEventId)
                && expectedSku.equals(sku)
                && quantity == expectedQuantity;
    }
}
```

```java
// File: com/example/shop/inventory/ReservationQueries.java
package com.example.shop.inventory;

import java.util.Optional;
import java.util.UUID;

public interface ReservationQueries {
    Optional<ReservationView> forOrder(UUID orderId);
}
```

```java
// File: test-support/com/example/shop/inventory/InventoryFixture.java
package com.example.shop.inventory;

public interface InventoryFixture {
    void seedStockAndCommit(String sku, int initialQuantity);
}
```

`InventoryFixture` is **application-implemented** test infrastructure, not a Spring Modulith API. Its implementation must commit before listeners in other transactions/threads read, and clean up data by test-owned SKU/order IDs.

### 5.2. Test with concrete claims and non-claims

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import com.example.shop.orders.events.OrderSubmitted;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class InventoryConsumerModuleTests {

    @Autowired InventoryFixture fixture;
    @Autowired ReservationQueries queries;

    /**
     * CLAIM: inventory listener handles OrderSubmitted and creates a
     * committed reservation for matching orderId/eventId/SKU/quantity.
     * NON-CLAIMS: Does not run real OrderPlacement;
     * does not prove producer emits event or broker transport.
     * GAP: OrderPublisherModuleTests and OrderToInventoryIT.
     */
    @Test
    void createsReservationForSubmittedEvent(Scenario scenario) {
        String sku = "SKU-" + UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        fixture.seedStockAndCommit(sku, 10);
        assertThat(queries.forOrder(orderId)).isEmpty();

        scenario.publish(new OrderSubmitted(
                        eventId, orderId, sku, 2))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> queries.forOrder(orderId),
                        value -> value.filter(
                                v -> v.matches(eventId, sku, 2))
                                .isPresent())
                .andVerify(value -> {
                    ReservationView result = value.orElseThrow();

                    assertThat(result.orderId()).isEqualTo(orderId);
                    assertThat(result.sourceEventId())
                            .isEqualTo(eventId);
                    assertThat(result.quantity()).isEqualTo(2);
                });
    }
}
```

**Proven upon PASS:** inside the `inventory` module test context, the listener and matching DB/query adapter processed an event **directly published by the test**, and the observed state carries the exact `sourceEventId`.

**Not proven:** that `OrderPlacement.place(...)` emits the same event, that the runtime app boots both modules properly, that an HTTP/Kafka/RabbitMQ adapter delivered the message, recovery across restarts, or that any other listeners completed.

### 5.3. Document transaction and reader conditions as well

If the listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, the publisher must emit inside an appropriate transaction and **commit for real**. Default-rollback test `@Transactional` can prevent `AFTER_COMMIT` from running. `Scenario.publish(...)` is a publish/wait tool, **not a waiver** from understanding transaction semantics.

Moreover, `() -> queries.forOrder(orderId)` must observe **fresh committed state**. If the query reuses a JPA entity loaded prior to the stimulus inside a long-lived persistence context, polling may keep reading stale state.

Document this condition in non-claims:

> PASS proves state observed under the current transaction/reader configuration; it does not prove all isolation levels, competing concurrent consumers, or durability on database crashes.

## 6. Two-Module Integration Test: Real Paths Still Carry Limits

To close the gap "do producer and consumer actually connect?", use an integration test invoking **`orders`'s public command**, letting `inventory`'s Spring listener process it, and observing the committed reservation via the public query API. This test does not replace transport/recovery tests if production also uses brokers/registries.

### 6.1. `@SpringBootTest` + PostgreSQL Testcontainers example

```java
package com.example.shop.integration;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import com.example.shop.orders.OrderPlacement;
import com.example.shop.orders.PlaceOrderResult;
import com.example.shop.inventory.InventoryFixture;
import com.example.shop.inventory.ReservationQueries;
import com.example.shop.inventory.ReservationView;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderToInventoryIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderPlacement orders;
    @Autowired InventoryFixture fixture;
    @Autowired ReservationQueries reservations;

    /**
     * CLAIM: real producer + Spring dispatch + real consumer
     * create PostgreSQL reservation for the matching logical event.
     * NON-CLAIMS: does not prove Kafka/RabbitMQ, PSP HTTP,
     * restart recovery, or system-wide exactly-once.
     */
    @Test
    void connectsOrderCommandToCommittedReservation() {
        String sku = "SKU-" + UUID.randomUUID();
        fixture.seedStockAndCommit(sku, 10);

        PlaceOrderResult order = orders.place(sku, 2);

        await()
                .atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    ReservationView reservation =
                            reservations.forOrder(order.orderId())
                                    .orElseThrow();

                    assertThat(reservation.orderId())
                            .isEqualTo(order.orderId());
                    assertThat(reservation.sourceEventId())
                            .isEqualTo(order.eventId());
                    assertThat(reservation.sku()).isEqualTo(sku);
                    assertThat(reservation.quantity()).isEqualTo(2);
                    assertThat(reservation.reserved()).isTrue();
                });
    }
}
```

**Conditions for use in a real project:**

- Spring Boot application class/scanning, both modules with listeners, and public API implementations exist.
- `InventoryFixture` is a test-support bean registered in the integration context.
- PostgreSQL driver, Testcontainers module, and `spring-boot-testcontainers`/Spring Boot version supporting `@ServiceConnection`, plus migrations creating real schemas. Without service connections, configure the datasource via `@DynamicPropertySource`.
- `orders.place(...)` must use transactions/commits per contract, especially when consumers use `AFTER_COMMIT`.
- Never place default-rollback `@Transactional` on the test method, preventing producer commits or listener phases from behaving like production.
- Out-of-scope dependencies (PSP, email, external APIs) must be stubbed at their ports; never mock the two modules or read model under verification.
- Database/container and worker lifecycles must align with Spring TestContext caching; a `static @Container` can stop at the end of a test class while a cached context stays alive.
- Test data requires cleanup or isolated namespaces/DBs after async work finishes.

**Valid conclusion:** on the active **PostgreSQL image/test profile/test topology**, the real public command and listener inside one Spring context moved the reservation to the right state. This proves transaction visibility and the in-process path under those conditions **assuming it genuinely bootstrapped and committed as described**.

**Remaining non-claims:** `postgres:16-alpine` does not represent all production configs; the test does not simulate node crashes, failovers, or every isolation level; Spring events do not equal Kafka/RabbitMQ delivery; observing one reservation succeed does not prove the Event Publication Registry has zero incomplete publications for other targets.

### 6.2. Do not label "end-to-end" without scope

If the real system also includes a PSP, outbox, broker, and notification service, the test above is only **in-process cross-module integration**, not full-infrastructure E2E. Name reports accurately: "orders→inventory in-process integration with PostgreSQL" rather than "payment/order pipeline fully verified."

## 7. Commonly Overlooked Non-Claims in Architecture, Transactions, Registries, and Brokers

These tests are highly valuable, yet each sees only one slice of reality.

### 7.1. `ApplicationModules.verify()` protects the graph, not runtime behavior

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ShopArchitectureTests {

    /**
     * CLAIM: dependency graph complies with declared rules.
     * NON-CLAIMS: does not know whether real listeners register,
     * SQL migrations are valid, events commit, or brokers ack.
     */
    @Test
    void respectsDeclaredModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the sample Spring Boot application class. Illustrating the public event contract:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

```java
// File: com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.inventory;
```

If `inventory` imports `orders.internal.OrderRepository`, the architecture test catches the violation under proper config. **Non-claim:** this test does not prove `OrderSubmitted` is published or `ReservationQueries` returns committed data.

### 7.2. Document exactly what transaction tests did or did not observe

| Oracle | Proves | Does not prove |
| --- | --- | --- |
| Mocked `repository.save(...)` invoked | Use case intended to write through port | Real SQL, commit, constraints, rollback |
| `saveAndFlush(...)` returned | SQL may have flushed inside transaction | Transaction committed; another listener thread sees row |
| DB query inside same test transaction | State visible inside that transaction | Another transaction can read; data survives rollback |
| Query from fresh transaction/connection post-commit | State visible under current config/isolation | Durability across node crash/failover or all isolation levels |
| PostgreSQL unique constraint test | Constraint in test schema/image enforces uniqueness | Producer/caller code always supplies right key under races |

**Practical note:** a "DB saved" test wrapped in test-managed `@Transactional` may end in rollback. If the promise requires "after-commit event listeners see the data," make the publisher transaction commit for real and read from an appropriate observer.

### 7.3. Event Publication Registry is separate evidence, not a synonym for `PublishedEvents`

Spring Modulith can track publications per listener target according to provider/configuration. One logical event can yield multiple tracked publications, and completed rows follow different retention rules.

| Signal | Valid meaning | Non-claims |
| --- | --- | --- |
| `PublishedEvents` sees event | Event published within module test observation scope | Listener/registry target completed |
| Listener writes business state | Consumer created query-visible state | All publication targets completed |
| Registry has no incomplete entries for target | Current provider reports no incomplete for that target/scope | Never failed; every provider or restart is safe |
| Listener retries same event and final state is right | Replay in tested scenario converged cleanly | Zero double side effects in untested edge cases |
| Registry row deleted/purged | Data retention/cleanup occurred | Event never existed or definitely succeeded |

**Critical non-claim:** an "eventually PAID" test cannot automatically prove listener idempotency on **the second redelivery**. You must await attempt 2's completion and then verify receipt/ledger counts by logical event ID.

### 7.4. Kafka/RabbitMQ transport differs from business completion

A completed Kafka producer future may indicate the broker accepted the record per producer/topic config; it **does not mean the business consumer processed it and committed the database**. A RabbitMQ publish confirm does not mean a consumer acked; a message observed by a test consumer on another queue does not prove the business consumer processed it.

Specify the **topic/group/offset**, **queue/routing/ack**, correlation IDs, and checked milestones. If a test observer shares a Kafka consumer group or RabbitMQ queue with the business consumer, it can even **compete for messages**, altering the behavior of the very system being measured.

### 7.5. Adapter contracts vs. real dependencies

An HTTP stub server can verify a real client's method, URL, JSON, idempotency header, and status/error translation. It **does not** prove the production PSP obeys the stub's contract in every scenario unless paired with appropriate contract verification/sandboxes.

Testcontainers runs real PostgreSQL/RabbitMQ/Kafka in the selected image/version, yet **does not turn** the entire environment into production: topologies, credentials, TLS, network jitter, pool sizes, storage durability, and deployments can differ. Document tested versions/configs alongside non-claims rather than offering "production-like" as an empty guarantee.

## 8. Temporal Non-Claims: Unobserved Does Not Mean Impossible

In async tests, a classic reasoning error is:

```java
publisher.publishEvent(event);
assertThat(receipts.countFor(orderId)).isZero();
// Wrong if used to conclude the listener will never write a receipt:
// the listener may simply not have run or may be retrying.
```

A negative assertion at time T proves only **that state was not observed at checkpoint T**. It does not prove the event **will not** appear at T+1 or after a restart.

### 8.1. Require an attempt terminal milestone before negative assertions

Idempotency example: the same logical event is sent twice; to conclude no duplicate receipt is created, wait for **attempt 2** to complete and then read the committed receipt count.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;

class PaymentRedeliveryContractIT {

    // Application-defined test support.
    CommittedEventPublisher publisher;
    AttemptCompletionProbe completion;
    PaymentReceiptQueries receipts;
    PaymentFixture fixture;

    /**
     * CLAIM: after 2 delivery attempts report terminal completion,
     * the same logical event creates only 1 committed receipt.
     * NON-CLAIMS: does not test crashes between DB commit and ack,
     * arbitrary future replays, or other provider deployments.
     */
    @Test
    void duplicateEventDoesNotCreateDuplicateReceipt() {
        UUID orderId = fixture.createAwaitingAndCommit();
        UUID eventId = UUID.randomUUID();
        String key = "payment-" + eventId;

        PaymentCaptured event = fixture.eventFor(
                eventId, orderId, key);

        publisher.publishAndCommit(event);

        await().atMost(Duration.ofSeconds(8))
                .untilAsserted(() ->
                        assertThat(completion.completed(eventId))
                                .isGreaterThanOrEqualTo(1));

        publisher.publishAndCommit(event);

        await().atMost(Duration.ofSeconds(8))
                .untilAsserted(() ->
                        assertThat(completion.completed(eventId))
                                .isGreaterThanOrEqualTo(2));

        assertThat(receipts.countCommittedFor(key)).isEqualTo(1);
    }
}
```

**Example boundaries:** `CommittedEventPublisher`, `AttemptCompletionProbe`, `PaymentReceiptQueries`, `PaymentFixture`, and `PaymentCaptured` belong to the application/test harness, not Spring Modulith APIs. `completed(eventId)` must increment **after** terminal processing/transaction commit per contract; if the probe counts method entry, assertions still false-PASS. The publish path must genuinely produce two delivery attempts without being deduped at the producer before reaching the listener. In systems with retries/outboxes, trigger redelivery faithfully to the provider.

### 8.2. A bounded wait still proves only within the tested window

```java
await()
    .atMost(Duration.ofSeconds(8))
    .untilAsserted(() ->
            assertThat(queries.paymentOf(orderId).orElseThrow()
                    .processedEventId())
                    .isEqualTo(eventId));
```

This proves the target state was observed **within 8 seconds under test config**, not production P99 latency, not zero subsequent retries, and not completion of downstream side effects.

On timeout, log `lastObservedState`, event ID, and attempt/registry status if available; **never** automatically conclude "listener dead" from a timeout exception alone. The cause could be an uncommitted publisher transaction, stale JPA reader cache, DB locks, thread pool backlog, or incomplete registry state.

### 8.3. Never treat "no errors" as "error handling covered"

A happy-path test proves nothing about `429/503` handling, unknown-outcome timeouts, permanent business declines, invalid schemas, or crash recovery. To claim "retries verified," you need failure-inducing stimuli of each exact kind, oracles for attempt counts/idempotency/terminal outcomes, and real execution of the relevant transport/provider scope.

## 9. Turning Non-Claims into CI Artifacts and Gap-Closing Plans

A non-claims sheet is only useful when **traceable**. Attach test names, code/config areas, providers/versions, infrastructure tiers, oracles, and gap-closing tests in reviews/CI reports.

### 9.1. Evidence manifest: displaying PASS separately from `NOT_RUN`

Illustrative **report template**, not executed CI data:

```yaml
service: SPRING_MODULITH_VERIFICATION_TESTING
scope: pull-request-482
environment:
  springBoot: "version-from-build"
  springModulith: "version-from-build"
  database: "postgres-image-and-migration-hash"
  broker: "not-provisioned"
tests:
  architecture:
    result: PASS
    claim: "declared module dependency rules hold"
  producer-module:
    result: PASS
    claim: "OrderSubmitted published with expected event ID"
  consumer-module:
    result: PASS
    claim: "inventory reservation state reached for test event"
  cross-module:
    result: NOT_RUN
    reason: "integration job not scheduled in PR lane"
  broker-transport:
    result: NOT_RUN
    reason: "broker integration only in nightly lane"
claims_not_established:
  - "orders and inventory wired together in this PR run"
  - "Kafka/RabbitMQ routing and acknowledgements"
  - "recovery after process crash or restart"
next_evidence:
  - "OrderToInventoryIT in integration gate"
  - "BrokerTransportIT in broker gate"
```

**Policy:** `NOT_RUN`, `SKIPPED`, `FAILED`, and `PASS` are distinct states. A pipeline must never summarize "all integration tests passed" when PostgreSQL/broker jobs did not actually run. If a gap is mandatory for merging, CI must block merges or flag the missing gate.

### 9.2. Pairing claims with gap-closing tests instead of vague "needs more tests"

| Current claim | Open non-claim | Suggested gap-closing test | Execution trigger |
| --- | --- | --- | --- |
| Producer emits right event | Inventory receives and commits | `OrderToInventoryIT` | PR touching event contract/wiring |
| Consumer handles direct event | Producer emits at runtime | `OrderPublisherModuleTests` + cross-module test | PR touching producer |
| Mock repository updates state | Real DB constraints/migrations | `PaymentReceiptPostgresIT` | PR touching SQL/migrations |
| HTTP adapter passes stub test | Real external PSP compatibility | Provider sandbox/contract verification | Release/integration policy |
| Registry completed once | Restart recovery and replay | Recovery/fault-injection IT | CI integration/nightly |
| Broker message published | Business consumer commits post-ack/retry | Consumer+state IT | Broker changes |
| Architecture graph valid | Runtime listener wiring | Module/cross-module integration | PR with events/wiring |

This builds an **evidence catalog** usable by reviewers and release managers: a change touching a listener immediately reveals which checks must run before release.

### 9.3. Small mutations to test claim boundaries

Modify code on a learning branch and observe the exact test turning red:

- **Mutation A:** change `OrderSubmitted.quantity` from 2 to 3. The producer event test must turn red; otherwise its oracle is weak.
- **Mutation B:** unregister the `inventory` listener. The producer test may **stay green**; consumer/cross-module tests must turn red.
- **Mutation C:** listener writes the wrong `sourceEventId`. Consumer/cross-module tests checking correlation IDs must turn red.
- **Mutation D:** drop the PostgreSQL unique index. Mockito unit tests may stay green; the DB constraint test must turn red.
- **Mutation E:** alter RabbitMQ routing key or Kafka group. Spring in-process event tests may stay green; broker integration must turn red.
- **Mutation F:** import `orders.internal.OrderRepository` from `inventory`. Business ITs may stay green; the architecture test must turn red.

After each mutation, **revert** the code. The goal is not counting red tests, but proving **the division of evidence matches what is documented in the ledger**.

### 9.4. Linking non-claims to architectural boundaries

`ApplicationModules.verify()` belongs to the fast, Docker-free gate. When an operational test has narrow scope, never widen module dependencies by importing another module's internals just for convenient assertions. Use named interfaces or public query APIs; if integration tests need global DB admin access, keep it in environment-owned test infrastructure rather than adding bad dependencies to production code.

A PR with "green" tests that violates the graph still **fails this track's quality gate**. Conversely, passing architecture tests never excuses ignoring non-claims about event dispatch, DB commits, or broker delivery.

## 10. Review Checklist and Exercises on Recording Proof Scope

### 10.1. Checklist before calling a test "sufficient"

- [ ] Does the test name describe **the exact behavior observed**, never promising "E2E" when ports are mocked?
- [ ] Is there a **CLAIM** statement naming a concrete behavior, stimulus type, and oracle?
- [ ] Is there a **NON-CLAIMS** list naming unexecuted links or unobserved states?
- [ ] Are real SUT components vs. mocks/stubs/fakes and actual profiles/configs/DB engines recorded?
- [ ] Is it clear whether events are Spring in-process or went through Kafka/RabbitMQ?
- [ ] With `PublishedEvents`, do conclusions avoid claiming consumer/registry/broker completion?
- [ ] With `Scenario`, is it clear whether the test published directly or the real producer ran?
- [ ] With DB tests, are `saveAndFlush`/rollback distinguished from commits visible to other transactions?
- [ ] With `@TransactionalEventListener(AFTER_COMMIT)`, does the publisher commit per contract?
- [ ] With `ApplicationModules.verify()`, is it explicitly kept distinct from runtime integration proof?
- [ ] With broker tests, are publish confirms, consumer acks, and business state commits separated?
- [ ] With registry tests, are event ID, target, provider, retention, and replay scope specified?
- [ ] With negative assertions, is a terminal/completion milestone awaited before claiming "no side effect"?
- [ ] Is it noted that one sample, one order, and one seed do not prove all concurrency cases?
- [ ] Do critical non-claims have gap-closing tests/owners and matching CI triggers?
- [ ] Does CI distinguish `PASS`, `FAIL`, `SKIPPED`, and `NOT_RUN` without reporting false success when integration jobs are missing?
- [ ] Does every test use fresh correlation IDs/fixtures and safe cleanup so it cannot PASS on stale data?
- [ ] Does a fault-injecting mutation at the target link turn **the exact matching test** red?
- [ ] Are secrets and real payment data excluded from evidence reports and logs?

### 10.2. Practice exercises A–H

**Exercise A — Reviewing a Mockito test:** take a test that only does `verify(publisher).publishEvent(...)`. Write one CLAIM, at least three NON-CLAIMS, and matching gap-closing tests. Rename the test to match its proof level.

**Exercise B — Producer event:** implement `OrderPublisherModuleTests` from section 4. Intentionally remove the `inventory` listener in app config; explain why the producer test may still PASS while the cross-module test must FAIL.

**Exercise C — Consumer event:** write `InventoryConsumerModuleTests` using `Scenario`, starting with no reservation and a predicate matching `sourceEventId`. State the NON-CLAIM explicitly: the `orders` producer was not tested here.

**Exercise D — Cross-module:** implement `OrderToInventoryIT` with Spring Boot / PostgreSQL Testcontainers. Write two NON-CLAIMS: does not prove broker ACK, does not prove recovery across restarts. Verify the real listener bootstrapped.

**Exercise E — Transactions:** compare a test asserting only `saveAndFlush(...)` against a test querying from a fresh post-commit transaction. Document how the claim changes; avoid using "persisted" ambiguously.

**Exercise F — Retry/idempotency:** send the same logical event twice, await attempt 2 completion, and assert receipt count equals 1. State the limitation: does not prove all crash windows or post-restart retries.

**Exercise G — CI manifest:** build a report where producer PASSES, consumer PASSES, yet cross-module is `NOT_RUN`. Write an honest release summary identifying the gap owner and why merges must block if integration is mandatory.

**Exercise H — Architecture:** add an `orders.internal` import violating dependency rules on a learning branch. Prove `ApplicationModules.verify()` turns red even while behavioral ITs stay green; revert afterward.

### 10.3. Short self-check, with answers

1. **If `PublishedEvents` sees the right `OrderSubmitted`, can we report "inventory reserved the stock"?** No. There is no consumer state oracle yet.
2. **Does a passing consumer `Scenario` prove the producer publishes in production?** No. The test may publish directly; producer/cross-module tests are needed.
3. **Does a passing `@SpringBootTest` mean real PostgreSQL/broker were used?** No. Check where `DataSource`/clients point and which beans bootstrapped.
4. **Does a passing `ApplicationModules.verify()` prove zero serialization errors?** No. It checks the dependency graph/rules, not wire protocols.
5. **Seeing order `PAID` — does that prove idempotency on the second redelivery?** No. Wait for attempt 2 and then check side effects.
6. **Does a successful Kafka send future prove the consumer committed to DB?** No. Broker acceptance and business commit are two separate milestones.
7. **Does seeing zero errors in 100 ms prove errors cannot happen?** No. It only proves none were observed in that window.
8. **If CI reports PASS for unit/module while the broker job is `NOT_RUN`, can we conclude transport is verified?** No. Record `NON-CLAIM`/`NOT_RUN` and run the missing gate.
9. **Does one Testcontainers test prove compatibility with all production deployments?** No. Conclusions apply only to the tested image, config, and topology.
10. **Why document gap-closing tests too?** So non-claims become owned gaps that can be closed with real evidence.

### 10.4. References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`, named interfaces, and rules.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, Event Publication Registry, and retries.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener(AFTER_COMMIT)`.
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): transaction scope/rollback in tests.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): Spring context reuse and isolation.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): `@SpringBootTest`, test slices, and test configuration.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and real dependencies.
- [Testcontainers for Java](https://java.testcontainers.org/): DB/broker integration environments.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): assertions, lifecycle, tags, and test execution.
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage): bounded asynchronous observations.

**Practical conclusion:** every test should carry a documented **inference boundary**: *which components ran, which state was observed, under what conditions, and which links remained untested*. A good test does not claim "everything is proven"; it **states accurately what was proven**, surfaces open non-claims, and links them to complementary checks in CI.
