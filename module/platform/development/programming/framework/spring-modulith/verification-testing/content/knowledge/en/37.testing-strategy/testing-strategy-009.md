# Balancing Isolation with Integration Evidence

## 1. Balance Means Selecting Enough Real Components to Prove the Exact Claim

A green test can be very fast yet **fail to prove what you assume**. For example, a test for the `orders` service mocks the event publisher, calls `placeOrder(...)`, and runs `verify(publisher).publishEvent(...)`. The test proves the service **intended to publish an event**; it does not prove Spring Modulith detects the modules properly, the public event contract is valid, the `inventory` listener is registered, or inventory data committed.

Conversely, booting the entire application with PostgreSQL, Kafka, and an HTTP sandbox for **every** "quantity must be greater than 0" check wastes resources, increases failure causes, and makes domain bugs harder to pinpoint. That is also a poor strategy choice.

In the **Choosing a Testing Strategy** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` track, the goal is mastering how to verify **architectural boundaries** with `ApplicationModules`, module dependency rules, and `@ApplicationModuleTest`; test events, databases, and integration; and design CI quality gates blocking bad dependencies/regressions. Thus, **isolation** and **integration evidence** are two variables to optimize together, not absolute opposites.

Every test decision must answer four questions:

1. **Claim:** When the test PASSES, what exact statement is the team entitled to conclude?
2. **Real components:** Which parts **must run for real** so that conclusion is sound? Domain services, Spring event dispatcher, listeners, transactions, database engine, brokers, or HTTP adapters?
3. **Cut point:** Which parts can be replaced by fakes/mocks **without losing essential evidence**?
4. **Contamination risk:** What state outlives a single test method, such as Spring singletons, committed transactions, Event Publication Registry rows, broker offsets, retry jobs, or shared containers?

### 1.1. Both extremes fall short

| Choice | What you gain | What you lose when misused |
| --- | --- | --- |
| Mock nearly every dependency | Fast tests; each failure points cleanly to a method | Misses bean wiring, event listeners, SQL mappings, module boundaries, transactions |
| Run the full application for every assertion | Closer to runtime; exercises real interactions | Slow startup, infrastructure flakiness, blurry root causes, late feedback |
| Combine tests along evidence boundaries | Failures localize near source while key integration paths are verified | Requires stating **which contract each test guards** and maintaining evidence tiers |

**Actionable rule:** only pull another real component into a test if there is **a concrete bug class** the current test cannot catch. If you cannot name that bug class, consider keeping the test scope narrow.

## 2. Mapping "Evidence → Scope" Before Choosing Annotations

Do not classify tests solely by names like `unit`/`integration`; match against **the contract under verification**.

| Claim to prove | Minimal real SUT | What can be isolated | Valid evidence | Missing evidence |
| --- | --- | --- | --- | --- |
| Validate positive quantity | Domain policy | All adapters | Invalid input rejected with right exception/domain result | Spring wiring, DB, events |
| Use case emits right `OrderSubmitted` | Order service + Spring event publisher | External payment/notification ports | `PublishedEvents` with right event ID, order ID, payload | Inventory listener receiving and committing |
| Inventory listener updates reservation from event | Listener + repository/query + transaction | `orders` producer; external gateways | `Scenario` awaiting exact reservation state | Real producer emitting right contract |
| Orders genuinely connects to inventory | Producer + Spring dispatcher + consumer + DB | External PSP/email, if out of scope | Call producer public API, observe reservation with matching correlation ID | Broker adapters if flow is Spring events only |
| PostgreSQL unique constraint is enforced | DB migrations + SQL adapter | HTTP/broker | Duplicate insert rejected in real PostgreSQL | Use-case orchestration correctness |
| Kafka/RabbitMQ transports events properly | Producer/consumer adapters + broker | Unrelated modules | Topic/queue/group/routing/ack and payload match | Full workflow domain contract if testing transport only |
| Modules obey dependency rules | `ApplicationModules` on application class | DB, HTTP, broker | `verify()` PASSES and cross-boundary mutation FAILS | Runtime events, transactions, network |
| Recovery from incomplete event publications | Registry provider + storage + retry/listener | Unrelated external adapters | Publication for event/target completes or retries per contract | Other providers if not executed |

From this table, build an **evidence portfolio** instead of writing multiple tests asserting the exact same state while leaving transactions or brokers uncovered.

### 2.1. Three axes for choosing scope

**Architecture axis:** single module, module plus direct dependencies, or multiple actively collaborating modules?

**Infrastructure axis:** local objects/fakes, lightweight Spring context and database, or real databases/brokers/APIs?

**Lifecycle axis:** synchronous within the test method, or after-commit, `@Async`, registry retries, or redelivery that may continue after the method exits?

A test can be **module-scoped yet use real PostgreSQL**, or **multi-module yet mock an external PSP**. Never equate "uses Testcontainers" with "verified full module integration," or "uses `@SpringBootTest`" with "uses real DB/brokers."

### 2.2. Cut points must respect architecture

Mock ports to out-of-module dependencies; never mock the listener, event bus, or repository when they are **the behavior under test**. If you stub another module while testing a producer in isolation, keep a separate test verifying the real communication contract between both modules. Never add an import from `inventory.internal` into `orders` just to "make fixture setup easier."

## 3. A Shared Sample Flow Across Three Test Tiers

Consider an application with two modules:

- **`orders`:** accepts order commands, persists orders, and publishes the Spring application event `OrderSubmitted`.
- **`inventory`:** listens for `OrderSubmitted`, reserves stock, and persists reservations in its own transaction; exposes a public query API for callers/partners.
- **External dependencies:** email/PSP/broker adapters may exist, yet stay **out of focus** when testing the internal `orders → inventory` handoff.

The contract to verify is:

> When a valid order command commits, inventory must create **the exact reservation for that order/event**, with matching SKU and quantity, and never pass using leftover state from a previous scenario.

### 3.1. Illustrative event contract and public APIs

The types below are **defined by the sample application**, not generated by Spring Modulith. Each `public` type belongs in its own Java file as annotated.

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

```java
// File: com/example/shop/inventory/ReservationView.java
package com.example.shop.inventory;

import java.util.UUID;

public record ReservationView(
        UUID orderId,
        UUID sourceEventId,
        String sku,
        int reservedQuantity,
        boolean reserved) {

    public boolean matches(
            UUID expectedEventId,
            String expectedSku,
            int expectedQuantity) {

        return reserved
                && expectedEventId.equals(sourceEventId)
                && expectedSku.equals(sku)
                && reservedQuantity == expectedQuantity;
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

`PlaceOrderResult` includes `eventId` so integration tests can trace **the exact logical event**. That is an illustrative design choice; other projects may pass a correlation ID from the command/API or observe published events without exposing event UUIDs on every production use case.

### 3.2. Exposing boundaries via named interfaces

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

`inventory` may rely only on the exposed event contract, without importing `orders`'s internal repositories or entities. If a module depends on additional public interfaces, its real `allowedDependencies` must list every valid dependency; this example assumes only the one above.

In real implementations, a listener may use `@TransactionalEventListener(phase = AFTER_COMMIT)` or be synchronous by design. The tests below **do not assume** all listener styles share identical transaction semantics.

### 3.3. Three checks must establish three distinct conclusions

1. **Producer module test:** does it emit the event with the right payload?
2. **Consumer module test:** upon receiving a valid event, does inventory record the right state?
3. **Cross-module integration test:** going through the real producer and Spring dispatch, does inventory receive/commit properly?

A suite with only (1) and (2) can still miss wiring errors, missing listener registration, or a producer calling the wrong overload/event type. A suite with only (3) makes failures hard to isolate: listener, producer, DB, transactions, configuration, and infrastructure are all tangled in one run.

## 4. Isolated Producer Test: Keep Real Spring Event Publication, Leave Out Inventory

In `orders`, we only want to prove **placing an order emits the right event**. An `@ApplicationModuleTest` runs the producer module and observes `PublishedEvents` without bootstrapping `inventory`.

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

    @Test
    void publishesOneEventForThePlacedOrder(
            PublishedEvents events) {

        String sku = "SKU-" + UUID.randomUUID();
        PlaceOrderResult placed = orders.place(sku, 2);

        assertThat(placed.orderId()).isNotNull();
        assertThat(placed.eventId()).isNotNull();

        var published = events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::eventId, placed.eventId());

        assertThat(published).hasSize(1);

        OrderSubmitted event = published.iterator().next();

        assertThat(event.orderId()).isEqualTo(placed.orderId());
        assertThat(event.sku()).isEqualTo(sku);
        assertThat(event.quantity()).isEqualTo(2);
    }
}
```

In this example, `OrderPlacement` needs its real bean-scanned implementation inside the module plus a suitable repository/test datasource. Never mock `OrderPlacement` or `ApplicationEventPublisher` when verifying real Spring publication. The `PublishedEvents` API comes from Spring Modulith test support; verify exact dependencies/versions in your project when implementing.

**Evidence upon PASS:** via the `orders` module's public command, one `OrderSubmitted` with expected correlation/aggregate/payload was published in the Spring test context.

**Not proven:** that the inventory listener ran, the reservation committed, the Event Publication Registry completed, RabbitMQ/Kafka received a message, or broker redelivery is idempotent.

### 4.1. Why not use `@SpringBootTest` for every producer event test?

When only checking publication payloads, booting all of `inventory` alongside email/PSP adapters can cause tests to fail due to external dependencies **unrelated** to the claim. Module scope keeps failures close to publisher code and runs faster.

If the producer depends on a PSP, override **the external port** with `@MockitoBean` in compatible Spring Framework/Boot test config; never mock the real Spring publisher. Port mocking here **cuts noise**, not to falsely claim PSP protocol compliance is verified.

### 4.2. When does a producer module test still need a real DB?

If the test claims "the event is published only when **the order transaction commits**," database/transaction semantics are part of the evidence. Pick a DB matching that goal; an in-memory database does not always share production PostgreSQL's isolation/locking or SQL dialect.

Yet when tests only assert publication count and payload, spinning up real brokers and HTTP services rarely adds meaningful evidence.

## 5. Isolated Consumer Test: Run Real Listener and Await State via `Scenario`

When the goal is **inventory handling the event**, there is no need to place orders through the real `orders` producer. The test can publish the contract event directly, keep `inventory`'s listener and persistence/queries real, and await state via `Scenario`.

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
class InventoryEventConsumerModuleTests {

    @Autowired InventoryFixture fixture;
    @Autowired ReservationQueries reservations;

    @Test
    void reservesExactlyForTheSubmittedEvent(Scenario scenario) {
        String sku = "SKU-" + UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        // Test support owned by inventory: create stock and commit.
        fixture.createStockAndCommit(sku, 10);

        assertThat(reservations.forOrder(orderId)).isEmpty();

        scenario.publish(
                    new OrderSubmitted(eventId, orderId, sku, 2))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> reservations.forOrder(orderId),
                        value -> value.filter(
                                view -> view.matches(eventId, sku, 2))
                                .isPresent())
                .andVerify(value -> {
                    ReservationView reserved = value.orElseThrow();

                    assertThat(reserved.orderId()).isEqualTo(orderId);
                    assertThat(reserved.sourceEventId())
                            .isEqualTo(eventId);
                    assertThat(reserved.sku()).isEqualTo(sku);
                    assertThat(reserved.reservedQuantity())
                            .isEqualTo(2);
                });
    }
}
```

`InventoryFixture` is a **project-provided** test fixture bean compatible with the module test, such as:

```java
// Illustrative test-support API, not a Spring Modulith API.
package com.example.shop.inventory;

public interface InventoryFixture {
    void createStockAndCommit(String sku, int quantity);
}
```

This test requires the real `inventory` listener receiving `OrderSubmitted`, repository/query adapters, DB/test transactions, and committed stock fixtures. Projects must define cleanup by SKU/order/event ID; never run whole-DB `deleteAll()` during parallel tests.

**Evidence upon PASS:** the real listener inside `inventory` processed the event and moved public state to the expected reservation.

**Not proven:** that the `orders` producer actually emits the event, that producer and consumer modules boot together at runtime, that broker adapters serialize/route properly, or that all retries completed.

### 5.1. Transaction details can turn a green test into a false failure

A listener using `@TransactionalEventListener(AFTER_COMMIT)` only runs at that phase when the event is emitted inside a matching transaction **and that transaction commits**. If a test publishes inside a default-rollback test-managed `@Transactional`, `AFTER_COMMIT` will not run as expected. Conversely, how an event published outside a transaction behaves depends on listener settings such as `fallbackExecution` and actual code paths.

Therefore, build a stimulus path with **a genuinely committing publisher transaction** whenever the listener contract requires after-commit. `Scenario.publish(...)` is a convenient API for expressing trigger/wait, yet **does not replace understanding producer/listener transactions**. In real tests, if the listener requires a transaction, have a command/transactional fixture publish and commit just like the application. Never mask timeouts with `Thread.sleep(...)` or unbounded waits.

### 5.2. Conditions for a trustworthy predicate

- Read state via `ReservationQueries.forOrder(orderId)` through a reader observing **fresh committed data**, never reusing cached JPA entities.
- Filter by `sourceEventId` so you cannot pass using a reservation from an earlier scenario.
- Assert SKU and quantity, not merely `reserved == true`.
- Set a finite timeout so failures leave clear diagnostics.
- If the listener triggers extra side effects after committing state, wait for those side effects to finish **before cleanup**; reaching the target state does not prove all background work stopped.

## 6. Cross-Module Integration: Call Real Producer and Observe Real Consumer

The two tests in sections 4–5 have not yet proved that **real wiring** connects both modules. We need one additional test covering the full chain:

```text
OrderPlacement.place(...)
    ├── Orders repository COMMIT
    └── OrderSubmitted published in proper phase
          └── Real inventory listener registered
                └── Inventory reservation COMMIT
                      └── ReservationQueries observes matching eventId
```

An integration test can bootstrap the needed modules via controlled integration config; the example below uses `@SpringBootTest` on the sample application alongside PostgreSQL Testcontainers for real transactions and schema.

### 6.1. JUnit + Spring Boot + PostgreSQL: evidence from command to read model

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
class OrderToInventoryIntegrationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderPlacement orders;
    @Autowired InventoryFixture fixture;
    @Autowired ReservationQueries reservations;

    @Test
    void producerAndConsumerAgreeOnTheSameLogicalEvent() {
        String sku = "SKU-" + UUID.randomUUID();
        int requested = 2;

        // Create isolated stock; fixture transaction COMMITS.
        fixture.createStockAndCommit(sku, 10);

        // Real public API emits event upon transaction commit.
        PlaceOrderResult placed = orders.place(sku, requested);

        await()
                .atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    ReservationView result =
                            reservations.forOrder(placed.orderId())
                                    .orElseThrow();

                    assertThat(result.orderId())
                            .isEqualTo(placed.orderId());
                    assertThat(result.sourceEventId())
                            .isEqualTo(placed.eventId());
                    assertThat(result.sku()).isEqualTo(sku);
                    assertThat(result.reservedQuantity())
                            .isEqualTo(requested);
                    assertThat(result.reserved()).isTrue();
                });
    }
}
```

**Scope and execution prerequisites:**

- `OrderPlacement`/`PlaceOrderResult`/`ReservationQueries`, plus listeners, fixtures, and migrations must be implemented by the real application. `InventoryFixture` is a test-support bean owned by `inventory` (packages/imports adaptable per project).
- `@SpringBootTest` needs a Spring Boot application class and a valid bean graph; out-of-scope external adapters (PSP/email) need test profiles/stubs/fakes **at their ports** if they hinder startup or cause unwanted side effects.
- `@ServiceConnection` requires Spring Boot Testcontainers connection details support and matching dependencies, including `spring-boot-testcontainers`, the Testcontainers PostgreSQL module, JDBC driver, and a test Docker runtime. On other stacks, `@DynamicPropertySource` configures the datasource instead.
- The PostgreSQL image must be paired with real migrations/schema. Declaring the container alone does not prove migrations ran.
- The test method is **not** marked `@Transactional` rollback, because `AFTER_COMMIT` listeners and cross-transaction readers need `orders.place(...)` to commit for real.
- `orders.place(...)` must publish in the right phase; transaction callbacks actually complete before drawing conclusions about the consumer.
- Use a finite timeout with Awaitility; avoid `Thread.sleep(...)` and avoid reading an entity cached before the stimulus.

**Evidence upon PASS:** the producer module's public command, Spring event dispatch/consumer listener, and PostgreSQL persistence collaborate to create **the exact reservation for the emitted event**.

**Not proven:** RabbitMQ/Kafka routing if this event uses only Spring application events; real HTTP PSP calls; registry replay/idempotency on consumer failure; or full-suite cleanup.

### 6.2. Why not rely mechanically on `BootstrapMode.ALL_DEPENDENCIES`?

`@ApplicationModuleTest` provides bootstrap modes such as `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`. These modes expand **dependencies of the tested module**; they do not automatically boot every **downstream consumer** receiving events from the module. Because `inventory` depends on `orders.events`, running an `orders` test with `ALL_DEPENDENCIES` cannot automatically serve as a test of `inventory`.

For cross-module goals, verify which beans/modules actually bootstrap. Use an integration slice covering the required modules or `@SpringBootTest` as appropriate; never assume from an annotation name alone that the entire chain ran.

### 6.3. Context cache and Testcontainers lifecycle

`static @Container` managed by the JUnit Testcontainers extension is usually scoped to **the test class**. Spring TestContext can cache `ApplicationContext` and `DataSource` across multiple classes. If a context is reused after its source container stopped, the datasource points at a dead endpoint.

This requires matching container/context organization: suite/context-scoped containers, separate test configurations, or deliberate context eviction when real resources expire. Never put `@DirtiesContext` unconditionally on every method, and never start/stop containers mid-test while clients/listeners still use them.

## 7. Adding Real Infrastructure at the Exact Risk: Database, Broker, Registry, and Contracts

Not every integration test needs every real dependency. Choose according to **the bug that would slip past a substitute**.

| Risk we refuse to miss | Cut point placed too high | Required complementary test |
| --- | --- | --- |
| Migration lacks unique constraint; dialect differs from PostgreSQL | Mock repository / H2 | DB adapter/integration using PostgreSQL container and real migrations |
| Publisher rollback skips `AFTER_COMMIT` listener | Mock event publisher | Spring integration with real commit and real listener |
| Consumer inserts right data yet transaction rolls back | Mock repository or in-memory state | DB integration + reader seeing committed state |
| Event Publication Registry stores incomplete publication and mis-retries | Mock listener/registry | Real provider storage, failure injection, and per-event/target recovery |
| Wrong RabbitMQ exchange/binding/routing/ack | Mock sender | RabbitMQ container and dedicated queue for transport tests |
| Wrong Kafka consumer group/offset/rebalance/DLT | In-memory fake bus | Kafka integration with topics, groups, and correlation IDs |
| HTTP adapter serializes wrong field or mishandles 409 | Mock caller port | HTTP stub server verifying method/headers/body/status |
| PSP/remote sandbox behaves differently from assumptions | Over-simplified stub | Dedicated sandbox/contract integration job, never production accounts |
| Cross-module event type/package mismatch | Producer and consumer tested only in isolation | Real cross-module integration + `ApplicationModules.verify()` |

### 7.1. A mock's value depends on where it sits

Mocking `PaymentGateway` when testing "PSP declines → order not PAID" makes sense once the contract is clear. Mocking `ApplicationEventPublisher` **inside a test verifying publisher/consumer integration** destroys the very link under proof. Mocking `ReservationQueries` with `when(...).thenReturn(reserved)` inside cross-module integration is even worse: the test can PASS even if the listener never touched the DB.

**Place mocks beyond the evidence boundary**, never inside the link the test claims to prove.

### 7.2. An adapter contract test can be cheaper than the full real system

To prove an HTTP client sends the right idempotency header and JSON, an HTTP stub server with request verification usually suffices; a PSP sandbox and live network are unnecessary. Yet if production correctness depends on PostgreSQL locking, mocking JDBC cannot reproduce it. Thus "integration evidence" means **executing the parts whose semantics matter**, not "every dependency must be live."

### 7.3. Event Publication Registry is an independent evidence dimension

Spring Modulith can track publications per listener target and provider. One event can produce multiple tracked publications, and completed retention varies by provider. `PublishedEvents` shows an event was published; the reservation read model shows business state; the registry provider verifies incomplete/completed states and replay.

A recovery test may intentionally keep a publication incomplete across a restart, then resubmit **the same logical event** and verify idempotency and completion. Give this group an isolated registry database/schema so retry workers do not sweep publications from other tests. Never conclude "registry clean" from `PublishedEvents` or `reservation.reserved()` alone.

## 8. Preserving Isolation as Scope Grows: Avoiding False PASSES and Flakiness

The more real components involved, the more state lives outside the test method. **Wide integration tests deliver strong evidence only when data and observation points belong exclusively to the scenario.**

### 8.1. Cross-scope state matrix

| State | Risk when shared | Mitigation |
| --- | --- | --- |
| Spring singleton fake/recorder | Events from prior test linger in list | Per-test recorder or correlation ID filtering |
| Cached `ApplicationContext` | Listener/mock bean mutated/stopped by another test | Never stop production beans; clean config/ownership |
| PostgreSQL committed rows | Later run sees old SKU/reservation | Unique ID/SKU, scoped cleanup, or dedicated schema |
| Database transactions | Async listener misses uncommitted fixture | Commit fixture before publish; fresh reader |
| Event Publication Registry | Old incomplete events retried during new test | Provider-aware isolation / dedicated recovery suite |
| Kafka topic/group/offset | Observer reads stale messages or contends for partitions | Dedicated topic/group; wait for assignment; filter event ID |
| RabbitMQ queue/ack/DLQ | Redelivery of old messages, competing consumers | Dedicated observer queue; scoped ack/retry handling |
| Executor/scheduler | Task from test A still running during B's cleanup | Completion/quiescence before teardown |
| Testcontainers | Context holds client to stopped container | Compatible context/container lifecycles |
| Static JVM state | Cache/clock/ThreadLocal leaks across methods | Local/immutable objects, `ThreadLocal.remove()` in workers |

### 8.2. Three false positives to break intentionally

**False PASS from stale state:** `findAnyReserved()` can pass from another test's reservation. Fix with `forOrder(orderId)` and checking `sourceEventId`.

**False PASS from mocking:** a test stubs mocked `ReservationQueries` to return `Optional.of(reserved)` and concludes the listener committed. Fix with a real query adapter and real database when persistence is in scope.

**False PASS because async hasn't run yet:** a test publishes an event and immediately asserts "no duplicate receipt." The second listener may simply not have run yet. Wait for completion of **the second attempt** before asserting negative invariants.

### 8.3. Cleanup must wait for the right terminal signal

If a listener already committed a reservation yet still emits `StockReserved` or marks a registry entry completed, observing `reserved == true` may not be enough before cleaning up brokers/registries. Whichever resource you clean up, wait until **its corresponding work** finishes or is safely isolated.

Avoid `Thread.sleep(1000)` and global `deleteAll()`. When a test times out with live workers, never purge shared data before quiescence; report the failure and tear down isolated test environments after workers/consumers stop.

### 8.4. Parallel runs must account for boundaries outside the JVM

JUnit `@ResourceLock` coordinates tests within one scheduler; it does not lock across two Gradle JVM forks, two CI agents, or an external Kafka consumer process. Dedicated database/queue/topic namespaces and lifecycles are the true boundaries for cross-process isolation.

## 9. Designing Quality Gates for "Zero Duplicate Effort, Zero Blind Spots"

Never measure quality by sheer percentage of integration tests. Build an **evidence portfolio** along risky paths, where each test answers **one distinct question**.

| Gate | Minimal test | What bugs does it catch? | Recommended timing |
| --- | --- | --- | --- |
| **Architecture** | `ApplicationModules.of(...).verify()` | Internal imports, cycles, wrong `allowedDependencies` | Every PR, very early |
| **Domain** | Unit tests for `OrderPlacement` policy/stock rules | Invariants, invalid inputs | Every PR, fast |
| **Producer module** | `@ApplicationModuleTest` + `PublishedEvents` | Missing/wrong event, bad payload | Every PR |
| **Consumer module** | `@ApplicationModuleTest` + `Scenario` | Listener fails to update state, bad mapping | Every PR when stable |
| **Cross-module** | Public command → real listener → public query | Wiring/commit between orders and inventory | Every PR or core integration group |
| **DB semantics** | PostgreSQL migrations/constraints/locking | Unique/transaction/dialect bugs | Integration gate |
| **Adapter contract** | HTTP stub or serializer test | Header/status/JSON drift | Whenever adapters change, ideally every PR |
| **Broker** | Real Kafka/RabbitMQ topology | Routing/offset/ack/retry | Appropriate integration gate |
| **Registry recovery** | Incomplete publication → retry → completed | Durability/replay/idempotency | Separate integration job if slow |
| **Isolation/repeatability** | Reruns, random order, parallel subset | Test pollution, races, cleanup | Selected PRs + nightly/stress |

How to confirm "enough evidence": for every high-risk failure mode, point to **which test turns red if that bug occurs**, and explain why no mock masks it.

### 9.1. Mutation checks in a learning branch

You do not need complex chaos tooling to tell whether a test has value:

- **Mutation A:** change `OrderSubmitted.quantity` from 2 to 3 when publishing. The producer module test must turn red.
- **Mutation B:** omit registering the inventory listener in the cross-module context. The producer module test may stay green, while cross-module integration must turn red.
- **Mutation C:** listener persists the wrong `sourceEventId`. Consumer module or state-specific integration assertions must turn red.
- **Mutation D:** drop the DB unique index. Unit mocks stay green; the PostgreSQL constraint test must turn red.
- **Mutation E:** change Kafka consumer group or AMQP routing key. Spring application-event module tests stay green; the broker integration test must turn red.
- **Mutation F:** import `orders.internal.OrderRepository` inside inventory. Business integration may stay green; the architecture gate must turn red.

This directly verifies **each tier fulfills its mission**. Apply all mutations only on a learning branch and revert them; never leave deliberate defects in production.

### 9.2. CI time budgets and environments

An operational discipline:

1. Run **architecture/unit** tests first, without Docker.
2. Run **module tests** with narrow Spring scopes and clear contract fixtures.
3. Run a small set of high-value **cross-module smoke paths** against a real DB when transactions/schemas pose risk.
4. Run **adapter/broker/recovery tests** in dedicated suites with explicit resource ownership, namespaces, and startup budgets.
5. Run randomized order / parallel stress checks on sufficiently isolated subsets; preserve seeds, correlation IDs, and transaction/ack timelines on failure.
6. Never skip infrastructure tests due to missing Docker and report "all integration tests PASSED"; `NOT_RUN`/`FAILED` status must be explicit.
7. When a test flakes, separate data isolation, async tails, connection pools, broker groups, or context/container lifecycles before raising timeouts.

Fewer integration tests with **strong, deterministic, reproducible oracles** usually beat a long list of full-app tests that only assert HTTP 200.

### 9.3. Infrastructure-independent architecture gate

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ShopModuleArchitectureTests {

    @Test
    void keepsDependenciesWithinDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the sample Spring Boot application class. This test needs no PostgreSQL/broker to verify the dependency graph. It **does not automatically detect** dropped events, missing migrations, or wrong transaction visibility; behavioral tests provide that evidence.

## 10. Strategy Evaluation Checklist and Self-Check Exercises

### 10.1. Scope-selection checklist before writing a test

- [ ] Have I written **a single clear claim** the test must protect?
- [ ] Did I name the specific bug class current mocks/module tests would miss?
- [ ] Do the components **being verified** run for real rather than getting mocked inside the SUT?
- [ ] Are boundaries replaced by fakes/mocks strictly external ports or components outside the test's responsibility?
- [ ] Do producer event tests use `PublishedEvents` with exact event ID/payload?
- [ ] Do consumer tests use real listeners and state queries via `Scenario` with event/aggregate ID predicates?
- [ ] Do cross-module tests genuinely bootstrap both producer and consumer, not just assume `ALL_DEPENDENCIES`?
- [ ] When after-commit listeners are needed, do publisher/fixture transactions commit for real?
- [ ] Do readers observe fresh committed state instead of reusing cached JPA entities?
- [ ] When using a real DB, do the migrations/dialects/constraints under test actually execute?
- [ ] When using real Kafka/RabbitMQ, are topics/queues/groups/acks/routing right and observers kept separate from business consumers?
- [ ] Are Event Publication Registry state and business state verified independently per contract?
- [ ] Is cleanup scoped by ID/namespace after quiescence, avoiding global purges on shared resources?
- [ ] Are Testcontainers and Spring TestContext cache lifecycles compatible?
- [ ] Do tests still PASS when rerun, reordered, or parallelized **within committed scope**?
- [ ] Does `ApplicationModules.verify()` still guard `internal` packages and named interfaces?
- [ ] Does CI distinguish real test PASSES from integration suites skipped due to missing Docker/migrations?
- [ ] Does a small targeted mutation make the exact matching test tier turn red?

### 10.2. Exercises A–H

**Exercise A — Evidence mapping:** for the `orders → inventory` flow, write three claims: "producer emits right event," "consumer handles event properly," and "both modules wire together for real." Assign **a different oracle** to each claim. Never use the same mock to claim all three.

**Exercise B — Producer module:** implement `OrderPublisherModuleTests`, temporarily emit a different event `quantity` than requested. Confirm the `PublishedEvents` assertion turns red. Keep inventory out of scope.

**Exercise C — Consumer module:** feed `InventoryEventConsumerModuleTests` an `OrderSubmitted` with a fresh event ID. Make the listener persist a hardcoded `sourceEventId`; the predicate must fail. Verify stock fixture commits and fresh reads.

**Exercise D — Integration wiring:** run `OrderToInventoryIntegrationIT`. Temporarily disable the consumer listener in test config; the producer module test may still PASS, while integration must FAIL. Restore the listener config.

**Exercise E — Infrastructure evidence:** with a mocked repository, duplicate keys can still return success. Add PostgreSQL Testcontainers with real migrations to prove duplicate keys are rejected. No real broker is needed for this check.

**Exercise F — Transport boundary:** suppose `orders` sends via Kafka instead of Spring application events. Compare an in-process `@ApplicationModuleTest` publish against a broker integration test checking groups/offsets; explain why the former does not prove the latter.

**Exercise G — Transactions and retries:** create an `AFTER_COMMIT` listener and use default-rollback test `@Transactional`. Observe the listener not running as expected; fix the publisher stimulus to commit properly. Then force an incomplete registry publication in isolated storage and verify replay and idempotency.

**Exercise H — CI quality gates:** organize the test portfolio into architecture/unit, producer/consumer module, cross-module, adapter, and broker/registry tiers. Give each tier one failure mode and one red-making mutation. Expand scope only where an evidence gap exists.

### 10.3. Quick self-check, with answers

1. **Does a passing producer module test prove inventory reserved stock?** No; it only proves publication under the test contract. Consumer state or cross-module integration is required.
2. **Does a consumer test receiving an event directly prove the producer emits it at runtime?** No; the producer needs its own test plus a real connecting integration test.
3. **Does `@SpringBootTest` always mean production-like DB and broker?** No; it bootstraps the Spring context, while whether dependencies are real depends on configuration/adapters.
4. **Does `@ApplicationModuleTest(mode = ALL_DEPENDENCIES)` on `orders` automatically start all downstream consumers?** No; scope primarily follows the module's dependencies, so confirm real consumer beans/listeners bootstrap.
5. **Is mocking a gateway wrong in `orders → inventory` cross-module integration?** Not necessarily. If the gateway sits **outside the evidence path under test**, mocking to isolate side effects makes sense; never mock the chain's publisher, consumer, or reader.
6. **Does an appearing reservation prove RabbitMQ ack?** No. Public business state and broker acknowledgement are two separate contracts.
7. **Is a green integration test reading `findAnyReserved()` trustworthy?** No; it can pass on stale rows. Query by order and event IDs.
8. **Why is `ApplicationModules.verify()` still needed when runtime tests are green?** Green runtime behavior does not guarantee zero `internal` package imports or cycle-free boundaries.

### 10.4. References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event processing, Event Publication Registry, and retries.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): contexts, transactions, and test isolation.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and `AFTER_COMMIT`.
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): `@SpringBootTest`, test configurations, and test slices.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, container integrations.
- [Testcontainers for Java](https://java.testcontainers.org/): PostgreSQL/Kafka/RabbitMQ test infrastructure.
- [Awaitility](https://github.com/awaitility/awaitility/wiki/Usage): bounded waits for async assertions.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): test lifecycles, repetitions, and parallel execution.

**Strategy takeaway:** **isolate to pinpoint bugs accurately, integrate to prove real connection points**. A strong test suite does not make a binary choice between "all mocks" and "all real"; it selects **complementary slices**, tying each slice to a failure mode and an oracle strong enough to support conclusions within its scope of evidence.
