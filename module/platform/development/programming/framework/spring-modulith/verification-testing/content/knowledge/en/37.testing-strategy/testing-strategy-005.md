# Choosing Scenario for Event-Driven Behavior

A pull request modifies the ordering flow in the `orders` module. The service returns the right `orderId`, yet the team also needs to verify: **given a valid request, does the system publish `OrderPlaced` with the right payload for that exact request?** Asserting only the return value is not enough. Calling `Thread.sleep(1000)` and grepping `"event published"` in logs is not reliable verification either.

In a Spring Modulith test, **`Scenario`** expresses the exact sequence **stimulus → awaited event → matching condition → assertion**:

```java
scenario.stimulate(() -> orders.place("SKU-101", 2, correlationId))
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event -> correlationId.equals(event.correlationId()))
        .toArriveAndVerify(event ->
                assertThat(event.quantity()).isEqualTo(2));
```

This is more than "syntactic sugar." The DSL makes explicit **which event type to observe** and **which event belongs to the stimulus**, instead of leaving the test coupled to log timing, thread scheduling, or unrelated events of the same type.

This lesson belongs to the **Choosing a Testing Strategy** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track. It focuses on **when to choose `Scenario` for event-driven behavior**, how to write Java/JUnit tests with real assertions, avoiding false PASSES via correlation IDs, when to use `ApplicationEvents`, post-commit state or `@SpringBootTest` as alternatives/complements, and placing these contracts into CI quality gates.

> **Decision rule:** If the acceptance criterion takes the form **"when triggering X, an event of type Y satisfying condition P must appear,"** consider `Scenario`. If you need to count **the exact number of events**, verify **no event was emitted**, prove **a listener wrote to the database**, or confirm **a transaction committed**, choose or add the appropriate check; waiting for an event alone does not prove those claims.

## 1. Identifying the Right Cases for `Scenario`

`Scenario` delivers the most value when confirming a **progression-based contract** rather than a single direct call. Still, not every event-involving test needs a waiting DSL.

| Claim | Preferred choice | Reason |
| --- | --- | --- |
| "Calling `place` returns the right UUID" | Plain JUnit/AssertJ | Direct return-value contract |
| "After placing an order, `OrderPlaced` with matching ID/payload arrives" | **`Scenario`** | Stimulus and event arrival are bound into one scenario |
| "In a synchronous stimulus, exactly one `OrderPlaced` is emitted" | `@RecordApplicationEvents` + `ApplicationEvents` | Requires **cardinality**, not mere existence |
| "Invalid input emits no event" | Exception assertion + `ApplicationEvents` | Do not wait until timeout for an event expected **not to exist** |
| "A listener in another module records an invoice after commit" | Integration test + DB state / Awaitility | Event publication differs from consumer side effect |
| "`billing` module does not import `orders.internal`" | `ApplicationModules.verify()` | Static dependency rule |
| "Publication in registry is completed" | Appropriate registry/backend test | `Scenario` observing an event is not registry completion |
| "Event arrives over real Kafka/Rabbit with proper ack/retry" | Integration test with broker | In-process Spring events are not external transport |
| "System meets invoice creation p95 latency" | Appropriate load test / observability | One event test does not represent production latency |

### A selection checklist for code review

A `Scenario` test should answer all four questions:

1. **Stimulus:** which call or action initiates the scenario?
2. **Event:** which business event class/type must be observed?
3. **Correlation:** which attribute proves the event came from **this exact stimulus**?
4. **Verification:** what concrete payload or business state conditions must hold?

If (3) has no answer, `andWaitForEventOfType(OrderPlaced.class)` may accidentally pick up an event from another flow. If (4) is merely `event != null`, the assertion is far too weak.

**Do not choose `Scenario` simply because a service has Spring annotations.** For pure logic without events, plain JUnit unit tests are clearer and cheaper. Conversely, a producer/module contract emitting real events is the proper place for `@ApplicationModuleTest` and `Scenario`.

## 2. Understanding the DSL and Evidence Boundaries of Each Step

The familiar Spring Modulith pattern:

```java
scenario
    .stimulate(() -> service.triggerBusinessAction())
    .andWaitForEventOfType(BusinessEvent.class)
    .matching(event -> matchesThisRequest(event))
    .toArriveAndVerify(event -> verifyBusinessPayload(event));
```

This is an **illustrative pattern**, not a standalone compilable Java file: `service`, `BusinessEvent`, and helpers stand for application code. The fuller example in section 4 uses concrete types.

| DSL element | Role | What to avoid |
| --- | --- | --- |
| `stimulate(...)` | Executes the trigger action under test | Triggering stimulus outside the scenario and waiting with unclear scope |
| `andWaitForEventOfType(E.class)` | Selects event type to observe | Confusing producer event with consumer side effect |
| `matching(Predicate<E>)` | Filters out events from other requests | Filtering only by type when multiple flows emit |
| `toArriveAndVerify(Consumer<E>)` | Verifies arriving event payload | Checking only non-null while skipping business invariants |
| Framework wait/timeout configuration | Prevents hanging indefinitely when condition never arrives | Treating CI timeouts as "production SLOs" |

`Scenario` is a **testing utility**, not a production event-sending API. `Scenario.stimulate(...)` invokes **application code**; to emit events, that code still uses runtime mechanisms like `ApplicationEventPublisher`.

### Three distinct things: event, listener, commit

```mermaid
sequenceDiagram
    participant T as JUnit + Scenario
    participant O as orders service
    participant P as ApplicationEventPublisher
    participant L as billing listener
    participant D as Database
    T->>O: stimulate(place(correlationId))
    O->>P: publish OrderPlaced
    Note over T,P: E1 — event published/observed
    O-->>T: orderId
    Note over O,D: E2 — commit requires separate proof when transactional
    P-->>L: delivered per configuration
    L->>D: insert invoice
    Note over L,D: E3 — side effect must be verified separately
```

**Observing E1 does not mean E2 or E3 happened.** An event published inside a transaction before commit can still be observed by the recorder; an `AFTER_COMMIT` consumer might not have run yet. A `Scenario` test waiting on a producer event is not proof that the listener created an invoice.

Nor can you infer from **one arriving event** that the producer **emitted only once**. Tests must match the exact invariant: `Scenario` confirms a matching event arrived, whereas **cardinality/idempotency** requires separate checks.

## 3. Sample Model: Event Contract of the `orders` Module

To keep the focus on `Scenario`, we start with an `orders` module holding **in-memory** state that emits an event on valid calls. This pattern targets **contract E1**; real transactions/databases are separated in section 7.

```text
com.example.shop
├── ShopApplication.java
├── orders/                                  ← orders application module
│   ├── OrderService.java
│   ├── OrderQueries.java
│   ├── events/
│   │   ├── package-info.java              ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       └── InMemoryOrderLedger.java       ← JVM-only state
└── billing/                                 ← consuming module in the variant
    ├── package-info.java
    └── internal/
        └── OrderPlacedListener.java
```

Root Spring Boot class for application module detection:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 3.1. Exposing the event contract for other modules

File `orders/events/package-info.java`:

```java
/**
 * Public event contract of the orders module.
 * Do not export internal repositories/entities/implementations.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

File `orders/events/OrderPlaced.java`:

```java
package com.example.shop.orders.events;

import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID correlationId,
        String sku,
        int quantity
) {
    public OrderPlaced {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid OrderPlaced payload"
            );
        }
    }
}
```

`orderId` identifies the order, while `correlationId` links **stimulus → event → side effect/log**. Do not use `sku` to distinguish stimuli: two callers can order the same SKU and quantity.

### 3.2. Internal state query API for extra verification

```java
// orders/OrderQueries.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderQueries {
    boolean exists(UUID orderId, UUID correlationId);
}
```

```java
// orders/internal/InMemoryOrderLedger.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderQueries;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class InMemoryOrderLedger implements OrderQueries {

    private final ConcurrentMap<UUID, UUID> orders =
            new ConcurrentHashMap<>();

    public void record(UUID orderId, UUID correlationId) {
        orders.put(orderId, correlationId);
    }

    @Override
    public boolean exists(UUID orderId, UUID correlationId) {
        return correlationId.equals(orders.get(orderId));
    }
}
```

Making the implementation class `public` here lets a service in **the same module** under another package use it; architecturally it still resides in `orders.internal`, never automatically becoming an API for external modules. The ledger lives in the JVM only and **does not prove commit/persistence across restarts**.

### 3.3. Producer emitting the event

```java
// orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.InMemoryOrderLedger;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InMemoryOrderLedger ledger;
    private final ApplicationEventPublisher publisher;

    public OrderService(
            InMemoryOrderLedger ledger,
            ApplicationEventPublisher publisher) {
        this.ledger = ledger;
        this.publisher = publisher;
    }

    public UUID place(
            String sku, int quantity, UUID correlationId) {
        Objects.requireNonNull(correlationId, "correlationId");

        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order request"
            );
        }

        UUID orderId = UUID.randomUUID();
        ledger.record(orderId, correlationId);

        publisher.publishEvent(new OrderPlaced(
                orderId, correlationId, sku, quantity
        ));

        return orderId;
    }
}
```

**Scope limitation:** the code uses no transactions and each valid call creates a new order, even if the client resends the same `correlationId`. It makes no claim about idempotent order creation. The `Scenario` test in section 4 only asserts **that the event was emitted with the right payload and tied to the stimulus**.

When a real project needs persistence, replace the in-memory ledger with a repository and design transactions; commit and post-commit listener checks **cannot be inferred** from this baseline test.

## 4. Writing JUnit `@ApplicationModuleTest` with `Scenario`

Place the test in `com.example.shop.orders` so Spring Modulith identifies the target module. `@ApplicationModuleTest` fits because we only want to test **`orders` publisher behavior**.

```java
// src/test/java/com/example/shop/orders/OrdersScenarioTest.java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.modulith.test.Scenario;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
@RecordApplicationEvents
class OrdersScenarioTest {

    @Autowired
    OrderService orders;

    @Autowired
    OrderQueries queries;

    @Autowired
    ApplicationEvents events;

    @Test
    void waitsForTheEventFromThisOrder(Scenario scenario) {
        UUID correlationId = UUID.randomUUID();
        AtomicReference<UUID> createdId =
                new AtomicReference<>();

        scenario.stimulate(() -> {
                    UUID id = orders.place(
                            "SKU-101", 2, correlationId);
                    createdId.set(id);
                })
                .andWaitForEventOfType(OrderPlaced.class)
                .matching(event ->
                        correlationId.equals(event.correlationId()))
                .toArriveAndVerify(event -> {
                    assertThat(event.orderId())
                            .isEqualTo(createdId.get());
                    assertThat(event.sku())
                            .isEqualTo("SKU-101");
                    assertThat(event.quantity()).isEqualTo(2);
                    assertThat(queries.exists(
                            event.orderId(),
                            event.correlationId()))
                            .isTrue();
                });
    }

    @Test
    void rejectsInvalidInputWithoutPublishingEvent() {
        UUID correlationId = UUID.randomUUID();

        assertThatThrownBy(() ->
                orders.place(" ", 0, correlationId))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .count()).isZero();
    }

    @Test
    void recordsOneEventFromOneSynchronousStimulus() {
        UUID correlationId = UUID.randomUUID();

        UUID orderId = orders.place(
                "SKU-202", 1, correlationId);

        var matching = events.stream(OrderPlaced.class)
                .filter(event ->
                        correlationId.equals(event.correlationId()))
                .toList();

        assertThat(matching).hasSize(1);
        assertThat(matching.get(0).orderId())
                .isEqualTo(orderId);
    }
}
```

### Interpreting each test accurately

**`waitsForTheEventFromThisOrder`:** `Scenario` triggers the service, waits for an `OrderPlaced` with **the right correlation ID**, and verifies `orderId`, SKU, quantity, and in-memory state inside the callback. `AtomicReference` simply captures `orderId` returned by the stimulus to compare against the event; it is **not** a business synchronization mechanism.

**`rejectsInvalidInputWithoutPublishingEvent`:** a negative-path test using exception assertions and `ApplicationEvents` right after the invalid call. Never use `Scenario` to wait for an event that you **expect not to arrive**: waiting for a timeout is an inefficient way to prove validation.

**`recordsOneEventFromOneSynchronousStimulus`:** checks **the number of events observed by the recorder during the test method**. Observing exactly one event for a synchronous stimulus is not equivalent to guaranteeing **exactly-once delivery** in production across retries, failing listeners, or brokers.

### Prerequisites for the example to run

- The project uses compatible Spring Boot / Spring Modulith versions with `spring-modulith-starter-test`, JUnit 5, and AssertJ.
- `ShopApplication` sits in the root package, and Spring can instantiate `orders` beans.
- No out-of-module listeners need to be bootstrapped to verify **E1**.
- Each test uses its own `correlationId`; the in-memory ledger can persist across test methods if Spring Test caches the context.
- The code has no transactions/DB, so it does not imply "committed."

In Spring Modulith, `Scenario` is used inside module tests and can be injected as a test method parameter; exact timeout/wait DSL options should be checked against **your actual dependency version**.

## 5. How to Avoid False PASSES When Waiting for Events

### 5.1. Do not check only the event type

Counterexample:

```java
scenario.stimulate(() ->
            orders.place("SKU-101", 2, correlationId))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArriveAndVerify(event ->
                assertThat(event).isNotNull());
```

If the application/test context contains multiple `OrderPlaced` events, the test only knows **an event of the right type was seen**. It does not adequately protect the condition "the event belongs to the action just triggered."

A stronger version:

```java
scenario.stimulate(() ->
            orders.place("SKU-101", 2, correlationId))
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event ->
                correlationId.equals(event.correlationId()))
        .toArriveAndVerify(event -> {
            assertThat(event.sku()).isEqualTo("SKU-101");
            assertThat(event.quantity()).isEqualTo(2);
        });
```

**Choose predicates using application-designed IDs**, not log lines, thread names, timestamps, or total event counts. Even filtering solely by `orderId` requires knowing the ID beforehand or capturing it from the stimulus; when needed, hold the ID in an `AtomicReference` or explicit test fixture.

### 5.2. `Scenario` seeing an event does not prove "exactly one"

A buggy implementation might do:

```java
publisher.publishEvent(event);
publisher.publishEvent(event); // Bug: duplicate publish.
```

`Scenario` can complete immediately upon seeing **the first matching event**, still PASSING despite a second event. If the contract is **one publish per stimulus**, use a recorder or controlled test double to assert cardinality in synchronous scope; if the contract is "consumer creates no duplicate side effect on redelivery," write an **idempotency integration test**.

**Async note:** a single `ApplicationEvents` count right after the stimulus also reflects only **events seen by the recorder up to that instant**. It does not prove an async publisher cannot emit another event later. Design appropriate completion/handoff points to test "no duplicates" within the right scope.

### 5.3. The predicate itself is test code that needs checking

Bad example:

```java
.matching(event ->
        event.correlationId() != null)
```

This condition always holds for a non-null-validated record, yet proves nothing about which request triggered the event. A good predicate compares against **the expected test value**:

```java
.matching(event ->
        correlationId.equals(event.correlationId()))
```

If a fresh correlation ID were generated inside the predicate on each invocation, the test would never match. If one fixed UUID were shared across all tests, stimuli could collide. Use a fresh ID per test and propagate it through the payload.

### 5.4. Negative tests should measure observable facts, not "eternal silence"

For invalid inputs:

```java
assertThatThrownBy(() ->
        orders.place("", -1, correlationId))
        .isInstanceOf(IllegalArgumentException.class);
```

Then assert **zero events for that stimulus inside the test recorder's scope**. This is a useful assertion for a synchronous producer; it does not prove no distributed system will ever emit that event later. When proving rollback, add a transaction/DB integration test (section 7).

## 6. Module Scope Determines What `Scenario` Actually Observes

`@ApplicationModuleTest` lets you pick the bootstrap scope:

| Bootstrap mode | Loaded application modules | Suitable `Scenario` use case |
| --- | --- | --- |
| `STANDALONE` | Target module | Waiting on events emitted by a producer in the module itself |
| `DIRECT_DEPENDENCIES` | Module + direct dependencies | Waiting on events during interaction with real dependencies |
| `ALL_DEPENDENCIES` | Module + transitive dependencies | When a deep dependency chain participates in the tested contract |

A common misconception: **a consumer is not automatically a dependency of the producer**. In our example, `billing` listens to events emitted by `orders`:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.billing;
```

The business flow is `orders → billing`; **the Java dependency** is `billing → orders::events` because the listener imports `OrderPlaced`. Running `OrdersScenarioTest` in `STANDALONE` **does not need** `billing` beans to observe the producer event. Even `ALL_DEPENDENCIES` for `orders` does not automatically include `billing`, because billing **depends on orders**, not vice versa.

### Choosing scope by claim

| Claim | Scope |
| --- | --- |
| `orders` emits the right `OrderPlaced` | `@ApplicationModuleTest(STANDALONE)` + `Scenario` |
| `orders` needs real collaborator `catalog` while producing event | `DIRECT_DEPENDENCIES` if catalog is a direct dependency |
| `billing` handles `OrderPlaced` properly when triggered | `billing` module test with matching stimulus/listener |
| `orders` commits and `billing` writes invoice | `@SpringBootTest` + DB/consumer integration |
| `billing` may only import `orders::events` | `ApplicationModules.verify()` |

**Do not loosen `allowedDependencies` or make modules open just so `Scenario` sees more beans.** Architecture rules are distinct from test bootstrap needs. If a bean is missing, evaluate test doubles, scope, and the flow you truly want to verify.

## 7. `Scenario` and Transactions: Distinguishing Publication, Commit, Listener, Registry

The in-memory version in section 3 has no transactions. In a real application, a producer might persist the order via JDBC/JPA and publish the event **inside a `@Transactional` method**:

```java
// ALTERNATIVE VARIANT for OrderService implementation,
// only when the project has JdbcTemplate/schema and transaction manager.
// Method body inside a @Service invoked via Spring proxy.

@Transactional
public UUID place(
        String sku, int quantity, UUID correlationId) {
    validate(sku, quantity, correlationId);

    UUID orderId = UUID.randomUUID();

    jdbc.update(
        "insert into shop_orders "
      + "(order_id, correlation_id, sku, quantity) "
      + "values (?, ?, ?, ?)",
        orderId.toString(),
        correlationId.toString(),
        sku,
        quantity
    );

    publisher.publishEvent(new OrderPlaced(
            orderId, correlationId, sku, quantity
    ));

    return orderId;
}
```

This snippet **does not compile standalone as an independent file**: it illustrates a producer variant after adding `JdbcTemplate jdbc`, imports, `validate(...)`, and transaction config. Do not keep both baseline and JDBC implementations active in parallel and guess which one tests hit. The goal is identifying **when the event is published relative to commit**.

A listener in another module might use:

```java
// billing/internal/OrderPlacedListener.java — integration variant
package com.example.shop.billing.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {

    private final JdbcTemplate jdbc;

    public OrderPlacedListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        jdbc.update(
            "insert into billing_invoices "
          + "(order_id, correlation_id) values (?, ?)",
            event.orderId().toString(),
            event.correlationId().toString()
        );
    }
}
```

`@ApplicationModuleListener` represents how a Spring Modulith listener processes application events under the transactional/async semantics supported by the annotation and library version. With a valid producer transaction, the consumer normally starts **after the producer commits**. Do not apply that assumption to a non-transactional publisher: an `AFTER_COMMIT` listener may not fire as expected when no matching transaction exists.

### E1–E4 distinction table

| Milestone | Claim | Appropriate verification tool |
| --- | --- | --- |
| **E1 — Published** | `OrderPlaced` event with right payload published | **`Scenario`** or `ApplicationEvents` |
| **E2 — Commit** | Order record committed | DB/transaction query after commit |
| **E3 — Listener processed** | Billing created invoice for matching order | Integration test + Awaitility / DB state |
| **E4 — Registry completed** | Publication for target listener marked completed | Compatible Event Publication Registry API/backend |

**An event reaching `Scenario` does not prove E2, E3, or E4.** Spring Test `ApplicationEvents` is an event recorder, distinct from Spring Modulith's **Event Publication Registry**. The registry requires configured storage and listener/backend setup; do not guess table names, schemas, or APIs across versions.

### JUnit E3 example: choosing integration over waiting on E1 alone

With the **complete JDBC variant** (`shop_orders` and `billing_invoices` tables, transactional producer, bootstrapped listener, datasource, and Awaitility), a test can be written as:

```java
// src/test/java/com/example/shop/OrderBillingFlowTest.java
package com.example.shop;

import com.example.shop.orders.OrderService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
class OrderBillingFlowTest {

    @Autowired
    OrderService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void recordsInvoiceAfterCommittedOrder() {
        UUID correlationId = UUID.randomUUID();
        UUID orderId = orders.place(
                "SKU-101", 2, correlationId);

        Integer ordersCommitted = jdbc.queryForObject(
            "select count(*) from shop_orders "
          + "where order_id = ? and correlation_id = ?",
            Integer.class,
            orderId.toString(),
            correlationId.toString()
        );
        assertThat(ordersCommitted).isEqualTo(1);

        await()
            .pollInterval(Duration.ofMillis(100))
            .atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                Integer invoiceCount = jdbc.queryForObject(
                    "select count(*) from billing_invoices "
                  + "where order_id = ? and correlation_id = ?",
                    Integer.class,
                    orderId.toString(),
                    correlationId.toString()
                );
                assertThat(invoiceCount).isEqualTo(1);
            });
    }
}
```

This test **is not a `Scenario` test**: it is placed alongside to clarify **when to switch tools**. `Scenario` protects the "event appeared" contract at the producer; the integration test confirms **the consumer's side effect** with both modules and the database initialized.

Never attach `@Transactional` to an E3 test out of habit: a Spring Test-managed transaction can roll back and prevent `AFTER_COMMIT` listeners from running before the test finishes waiting. Invoke the producer through the Spring proxy so the business transaction commits for real, or use `TestTransaction`/`TransactionTemplate` when intentionally controlling boundaries.

## 8. Waiting with a Timeout Without Making Tests Flaky

`Scenario` provides a wait mechanism so tests do not depend on fixed `Thread.sleep(...)` calls. Still, **timeout configuration cannot fix an event that was never published or a predicate that always fails**.

### Common timeout causes

| Symptom | First possibility to check |
| --- | --- |
| Stimulus throws before `publishEvent` | Validation/DB/business branch never reaches publisher |
| Event type matches yet predicate does not | Wrong `correlationId`/`orderId` or unexpected mapping |
| Test placed in wrong package/module | `@ApplicationModuleTest` bootstraps a different module |
| Consumer not bootstrapped | Using producer `STANDALONE` while awaiting consumer side effects |
| Listener requires `AFTER_COMMIT` | Transaction uncommitted, test rolled back, or producer lacks transaction |
| Event comes from another thread yet recorder misses it | Check event recorder/context propagation/library version |
| Overloaded CI runner or slow DB connection | Resources, executor, SQL/connection pool |
| Code only logs `"published"` without calling publisher | Logging does not replace the event contract |

Ordered troubleshooting steps:

1. **Read stimulus errors:** did the service return normally or throw?
2. **Check event type:** is the class in the right package/version and actually published?
3. **Print IDs for diagnostics**, while keeping assertions on event payloads rather than log strings.
4. **Inspect the predicate:** compare against the test's `correlationId`, never regenerating it inside the callback.
5. **Check transaction/consumer scope** if the requirement involves `AFTER_COMMIT`.
6. **Collect infrastructure data** (executor, DB, thread dump if needed) when genuinely stuck.
7. **Fix the root cause and re-measure**, rather than blindly increasing timeouts.

### Timeouts are test safety limits, not SLOs

A test "PASSING in 8 seconds" only confirms the condition **arrived before the deadline in the current test environment**. It does not prove the production service takes 8 seconds, the listener takes 8 seconds, or every production request meets that threshold.

Similarly, with `Awaitility` polling a database, observed duration also includes **the polling interval**. It is not the exact listener execution duration. Use Micrometer/structured tracing for production latency analysis.

### Watch out for DSL version differences

`Scenario` exposes common event-waiting methods such as `andWaitForEventOfType`, `matching`, and `toArriveAndVerify`, yet **timeout APIs, state-change conditions, and overload counts** can differ across versions. Never copy a `spring.modulith.test...` property or timeout method unsupported by your project just because you saw it in a blog post. Consult the Javadoc/reference matching the Spring Modulith version locked in your build.

## 9. CI Quality Gates: Separating Event Contract and Integration Tests

An event-driven flow may need multiple independent gates:

| Gate | Primary assertion | Why not replace with `Scenario`? |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(ShopApplication.class).verify()` | Blocks unauthorized static dependencies |
| **Producer contract** | **`@ApplicationModuleTest` + `Scenario`** | Right tool for stimulus-triggered events |
| **Cardinality/negative path** | `ApplicationEvents` or test double + negative assertions | `Scenario` waiting on one event does not prove exact count/absence |
| **Consumer module** | Listener logic/side effects in isolated scope | E1 does not prove consumer correctness |
| **DB/cross-module integration** | Committed rows + Awaitility, proper keys | Checks E2/E3 |
| **Publication lifecycle** | Registry pending/completed/recovery if configured | Persistent state distinct from test recorder |
| **Performance/operations** | Metrics/histograms/traces across load and windows | Never infer production SLOs from one JUnit run |

### A short architecture test running alongside

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void dependencyRulesAreNotBroken() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Even when `OrdersScenarioTest` PASSES, the `billing` module could directly import `orders.internal` types in another branch. `verify()` checks **static boundaries** regardless of whether the broken branch runs during event tests.

### Illustrative GitHub Actions workflow

```yaml
name: Modulith event behavior gate

on:
  pull_request:

jobs:
  event-contracts:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Architecture and module event tests
        run: bash ./gradlew --no-daemon test

      # Enable only when the project has configured the task and test DB:
      # - name: Transactional cross-module integration
      #   run: bash ./gradlew --no-daemon integrationTest

      - name: Keep JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-event-test-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

This workflow is an **example**, not executed output. It requires a Gradle wrapper, a `test` task with JUnit 5, compatible Spring Boot/Modulith dependencies, and appropriate test infrastructure. If integration tests live in `integrationTest`, CI must run that task and provision databases/containers; `test` does not automatically cover all suites.

To **block merges**, configure branch protection/rulesets requiring the `event-contracts` job to succeed. Uploading reports with `if: always()` preserves failure evidence without turning a FAIL job into PASS.

### Preserve diagnostics, never assert log formatting

When `Scenario` times out, preserve the original exception, test name, correlation ID, stimulus timestamp, and publisher/transaction logs if needed. Never replace event assertions with `assertThat(output).contains("OrderPlaced")`; log messages can change or appear **before** the real event is published.

## 10. Hands-On Exercise, Mutations, and `Scenario` Selection Checklist

### Context

The team has `OrderService.place(...)` and a `billing` consumer. One developer suggests writing a single `@SpringBootTest`, sleeping 5 seconds, and checking the console for `"Invoice created"`. The reviewer asks to separate **the producer contract** from **the integration flow**, keep tests fast, and state the exact scope of evidence.

### Tasks

1. **Define claim E1:** "A valid order placement must publish `OrderPlaced` with the right `correlationId`, `orderId`, SKU, and quantity."
2. Create package `com.example.shop.orders`, the event in `orders.events`, and `@NamedInterface("events")`.
3. Write `OrderService.place` and the in-memory ledger from section 3; do not assume DB commits exist.
4. Create `OrdersScenarioTest` with `@ApplicationModuleTest(STANDALONE)`, accepting `Scenario` as a test method parameter.
5. Use `stimulate(...)` to call the service and `andWaitForEventOfType(OrderPlaced.class)` with a `matching(...)` predicate on correlation ID.
6. Inside `toArriveAndVerify(...)`, assert the returned `orderId`, SKU, quantity, correlation ID, and state read via `OrderQueries`.
7. Add a negative test for invalid quantity; assert the exception and zero matching events via `ApplicationEvents`.
8. Add a test verifying one synchronous stimulus emits one event; use the recorder to check `hasSize(1)` **within test scope**, without claiming production exactly-once delivery.
9. **Mutation A — omit publish:** temporarily delete `publisher.publishEvent(...)`. Expect `Scenario` to miss the event and FAIL.
10. **Mutation B — wrong correlation ID:** pass a fresh UUID into `OrderPlaced`. Expect the predicate to mismatch and FAIL.
11. **Mutation C — double publish:** send the same event twice. Expect the `Scenario` test **may still PASS**, while the event-counting test must FAIL — proving the two tests guard different invariants.
12. **Mutation D — broken state:** remove `ledger.record(...)` while keeping publish. A test checking only the event may PASS; the `OrderQueries.exists(...)` assertion must FAIL.
13. Build the DB-backed transactional producer variant with an `@ApplicationModuleListener` in `billing`; write an **integration test** verifying committed order and matching invoice using Awaitility.
14. Create `ModulithArchitectureTest` calling `verify()`, and make billing import a public type from `orders.internal` to prove the architecture gate FAILS independently.
15. Add the suites to CI, inspect JUnit reports and required status checks; revert all mutations before merging.

### Acceptance matrix

| Intentional change | `Scenario` awaiting E1 | Recorder/cardinality | State/integration | `verify()` |
| --- | --- | --- | --- | --- |
| Valid baseline | PASS | PASS | In-memory state PASS | PASS if graph valid |
| Omit publishing `OrderPlaced` | **FAIL/timeout** | FAILS with 0 events | State may still be right | May PASS |
| Event carries wrong `correlationId` | **FAIL/timeout** | FAILS when ID filtered | State may still be right | May PASS |
| Publish same event twice | **May PASS** | **FAILS** if counted properly | Consumer may be impacted | May PASS |
| Skip ledger write while publishing | May PASS if checking event only | May PASS | **FAILS** when asserting state | May PASS |
| Invalid input yet still publishes | Depends on stimulus | **FAILS** negative path | State may be corrupted | May PASS |
| Consumer in another module disabled | E1 may PASS | E1 may PASS | **FAILS** E3 integration | May PASS |
| Another module imports `orders.internal` | E1 may PASS | E1 may PASS | May PASS | **FAIL** |

These are **expected learning outcomes**, not JUnit output run in the workspace.

### Checklist before choosing `Scenario`

- [ ] The claim has the form **stimulus → event must arrive**, not merely a data-returning call.
- [ ] Event type and **correlation ID** are specified in the application contract.
- [ ] `toArriveAndVerify(...)` asserts **business payload**, not just non-null.
- [ ] The test lives in the right package/module and `BootstrapMode` matches the scope under test.
- [ ] A missing event makes the test **FAIL**, rather than catching exceptions and logging.
- [ ] If **exactly one** or **zero events** is required, separate cardinality/negative tests exist.
- [ ] If **commit, side effects, idempotency, or registry completion** are needed, dedicated integration/DB/registry tests exist.
- [ ] `Thread.sleep`, log text, or thread ordering are not used as primary evidence.
- [ ] Wait times are finite; on timeout, correlation ID and root cause are preserved for debugging.
- [ ] CI runs the right suites, required checks are enforced, and experimental mutations are reverted.

### Key Takeaways

**Choose `Scenario` when protecting event-driven behavior: stimulus X must lead to event Y satisfying condition P.** Write the test in `@ApplicationModuleTest`, using `stimulate`, `andWaitForEventOfType`, `matching` on correlation ID, and `toArriveAndVerify` on real payloads. Never equate "saw event" with "commit succeeded," "listener completed," or "published only once." Pair it with `ApplicationEvents` for cardinality/negative paths, integration tests with Awaitility for other modules' side effects, Event Publication Registry checks for completion/recovery, and `ApplicationModules.verify()` for architectural rules. Each gate in CI should **prove one clearly stated contract**.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
