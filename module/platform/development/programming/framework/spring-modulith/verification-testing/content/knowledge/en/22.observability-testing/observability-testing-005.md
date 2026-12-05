# Tracking Event Publications in Tests

In a Spring Modulith application, a successful `ApplicationEventPublisher.publishEvent(...)` call **is not enough to prove** another module has processed the event. The event may have been published within the Spring context while the transaction has not yet committed; listeners may run asynchronously, fail, or need retries. If a test merely finds an event object and concludes "integration succeeded," real defects will slip past CI.

**Tracking event publications in tests** means clarifying whether you are observing **the event being published**, **the event being received by a listener**, **a publication being recorded for reliable processing**, or **the publication completing**. These are distinct milestones requiring distinct checks.

This lesson belongs to the **Observability tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: sharpening your ability to verify boundaries with `ApplicationModules`, combining `@ApplicationModuleTest`, event, data, and integration tests, and integrating architectural and behavioral checks into **CI quality gates**.

> **Principle:** A test verifying "published" does not automatically prove "committed," "delivered," "processed," or "marked completed." Name your tests and write assertions according to the exact **observation milestone** they actually verify.

## 1. From Publish to Processing: Distinguishing Four Milestones

Suppose the `order` module creates an order and emits `OrderPlaced`. The `billing` module listens for the event to start invoicing. An idealized flow can be illustrated as:

```mermaid
sequenceDiagram
    participant Client as Caller
    participant Order as Order module
    participant Bus as Spring ApplicationEventPublisher
    participant Registry as Event Publication Registry
    participant Billing as Billing listener
    Client->>Order: placeOrder(...)
    Order->>Order: save order inside transaction
    Order->>Bus: publishEvent(OrderPlaced)
    Note over Bus: Event is published to event infrastructure
    Bus-->>Registry: record publication for eligible listener (when configured)
    Order-->>Client: return orderId after method completes
    Note over Order,Billing: Commit and dispatch mechanics depend on transaction/listener
    Bus-->>Billing: process event after commit (with transactional listener)
    Billing->>Billing: record invoice
    Billing-->>Registry: complete publication on successful handling
```

This diagram is a **conceptual model**. Exact ordering and timing of publication persistence/dispatch depend on the Spring Modulith version, transactions, and how listeners or the registry are configured. Notably, `ApplicationEventPublisher` is not an external message broker and does not automatically guarantee successful processing.

| Milestone | Question | Example check |
| --- | --- | --- |
| **E1 — Published** | Did code publish an `OrderPlaced` with the right payload? | `@RecordApplicationEvents` + `ApplicationEvents` |
| **E2 — Transactionally eligible** | Did the enclosing transaction commit so after-commit listeners can run? | Transaction test and post-commit condition check |
| **E3 — Delivery/processing** | Did the listener actually perform the expected side effect? | Integration test + bounded async wait |
| **E4 — Publication lifecycle** | Was the listener publication persisted/marked completed, or left incomplete on failure? | Integration test with **Event Publication Registry** and its store |

In some applications E1 suffices; in billing, payment, or critical integration flows, **E1 is insufficient**. Choose checks based on business risk rather than test API convenience.

## 2. Two Commonly Confused Mechanisms: `ApplicationEvents` vs. Event Publication Registry

### Spring Test `ApplicationEvents`

Spring Framework provides `@RecordApplicationEvents` and `ApplicationEvents` so tests can record **application events published** within the test's `ApplicationContext`.

It is well suited for answering questions like: "Does a valid order creation publish `OrderPlaced`?", "Is the `orderId` in the event right?", "Does invalid input avoid publishing an event?".

**Limitation:** the recorder is not a durable publication store and does not tell whether an asynchronous transactional listener finished running, retried, or updated the consumer's database.

### Spring Modulith Event Publication Registry

Spring Modulith includes the **Event Publication Registry** to track publications to listeners participating in transactional event publication when matching infrastructure is configured. The registry helps observe pending/incomplete publications and successful completions; backing stores may use JDBC, JPA, or other persistence options depending on the module and version.

The registry is not something Spring Test adds automatically just via `@RecordApplicationEvents`. To test it, you need **eligible listeners, a publication store module, and configured persistence infrastructure in tests**. Do not assume every `publishEvent` call produces a publication record if no eligible transactional listener exists or the registry backend is inactive.

| Characteristic | Spring Test `ApplicationEvents` | Spring Modulith Event Publication Registry |
| --- | --- | --- |
| Purpose | Record events published inside test context | Track publication lifecycle for supported listeners |
| Durability | Test-scoped, not a durable store | Depends on storage backend and configuration |
| Needs a listener to observe events? | **No** | Needs an eligible publication target/listener to produce records |
| Confirms handler completion? | **No** | Helps determine pending/completed publications |
| Test use cases | Verify payload contract, publication conditions | Verify retries, listener failures, completion, and recovery |
| Replaces DB checks? | No | No; must still verify business side effects |

## 3. Sample Context: `order` Publishes, `billing` Receives

Suppose the application has `@SpringBootApplication` at `com.example.store.StoreApplication`, with direct subpackages acting as application modules under default detection:

```text
com.example.store
├── StoreApplication.java
├── order/                                 ← order application module
│   ├── OrderPlacementService.java        ← business service
│   ├── events/
│   │   ├── package-info.java             ← @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── billing/                               ← billing application module
    ├── package-info.java                 ← allowedDependencies=order::events
    └── internal/
        ├── OnOrderPlaced.java             ← @ApplicationModuleListener
        ├── InvoiceService.java
        └── InvoiceRepository.java
```

The goal is a **one-way static dependency**: the `billing` module references the `OrderPlaced` event type exposed by `order`; `order` **does not need to reference classes or repositories in `billing`**.

```mermaid
flowchart LR
    subgraph Order["Module order (closed)"]
        Event["events: OrderPlaced"]
        Service["OrderPlacementService"]
        Repo["internal: OrderRepository"]
        Service --> Repo
        Service -->|"publish"| Event
    end
    subgraph Billing["Module billing (closed)"]
        Listener["internal: OnOrderPlaced"]
        Invoice["internal: InvoiceService / InvoiceRepository"]
        Listener --> Invoice
    end
    Listener -->|"order::events"| Event
```

**The event flow direction** is `order → billing` from a business perspective. **The Java dependency direction** is `billing → order` because the listener imports the type owned by `order`. This is not a cycle as long as `order` does not import types back from `billing`.

### Exposing the Event Type with a Named Interface

File `src/main/java/com/example/store/order/events/package-info.java`:

```java
/**
 * Order events exposed for consuming modules.
 * Payloads must not carry internal entities or repositories.
 */
@org.springframework.modulith.NamedInterface("events")
package com.example.store.order.events;
```

Event type:

```java
// src/main/java/com/example/store/order/events/OrderPlaced.java
package com.example.store.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        String sku,
        int quantity,
        Instant occurredAt
) {}
```

This is a **public data contract**. Fields must carry stable semantics: `orderId` identifies the order, `sku` and `quantity` reflect what was ordered, and `occurredAt` is the business timestamp of event creation. Do not return the full `OrderEntity` simply because fetching the entity happens to be convenient.

On the `billing` side, `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.example.store.billing;
```

The `order::events` notation is used in Spring Modulith configuration; Java code still imports `com.example.store.order.events.OrderPlaced`.

## 4. Publisher: Emitting Events During Data Persistence

A realistic example should place order creation and event emission inside the same **business flow with clear transaction boundaries**.

Internal entity:

```java
// src/main/java/com/example/store/order/internal/OrderEntity.java
package com.example.store.order.internal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "shop_orders")
public class OrderEntity {

    @Id
    private UUID id;

    private String sku;

    private int quantity;

    protected OrderEntity() {}

    public OrderEntity(UUID id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public UUID getId() {
        return id;
    }
}
```

Internal repository:

```java
// src/main/java/com/example/store/order/internal/OrderRepository.java
package com.example.store.order.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

/** Public for module-internal Java access, NOT a Modulith API. */
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
```

Service in the root package of `order`:

```java
// src/main/java/com/example/store/order/OrderPlacementService.java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import com.example.store.order.internal.OrderEntity;
import com.example.store.order.internal.OrderRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPlacementService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderPlacementService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        UUID id = UUID.randomUUID();
        orders.save(new OrderEntity(id, sku, quantity));

        events.publishEvent(new OrderPlaced(
                id, sku, quantity, Instant.now()
        ));

        return id;
    }
}
```

**Example assumptions:**

- The application has Spring Data JPA, a transaction manager, a test database, schema, and persistence configuration in place. The snippet omits migrations and real ordering rules.
- The method is invoked **through a Spring proxy** so `@Transactional` takes effect. Calling it within the same class (*self-invocation*) can bypass transaction interception.
- `publishEvent` occurs **inside the transaction**. The test recorder can observe the event immediately when emitted; `AFTER_COMMIT` listeners only get to handle it after an actual commit.
- A production system needs concurrency handling, order statuses, and failure policies around data writes; this snippet focuses on the publication testing flow.

**Do not confuse `orders.save(...)` with commit.** Commit occurs at the Spring-managed transaction boundary; if the transaction rolls back after `publishEvent`, the recorder having seen the event does not guarantee the order was durably persisted.

## 5. Test E1: Recording Events with `@RecordApplicationEvents`

This is the first check: **does the publisher emit the right type and payload?**

Place the test at `src/test/java/com/example/store/order/OrderPublicationTest.java`:

```java
package com.example.store.order;

import com.example.store.order.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.event.ApplicationEvents;
import org.springframework.test.context.event.RecordApplicationEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@RecordApplicationEvents
class OrderPublicationTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    ApplicationEvents recordedEvents;

    @Test
    void publishesOneEventWithCorrectPayload() {
        UUID orderId = orders.placeOrder("SKU-101", 2);

        var published = recordedEvents.stream(OrderPlaced.class)
                .filter(event -> event.orderId().equals(orderId))
                .toList();

        assertThat(published).hasSize(1);
        assertThat(published.get(0).sku()).isEqualTo("SKU-101");
        assertThat(published.get(0).quantity()).isEqualTo(2);
        assertThat(published.get(0).occurredAt()).isNotNull();
    }

    @Test
    void invalidRequestDoesNotPublishOrderPlaced() {
        org.assertj.core.api.Assertions.assertThatThrownBy(
                () -> orders.placeOrder("", 0)
        ).isInstanceOf(IllegalArgumentException.class);

        assertThat(recordedEvents.stream(OrderPlaced.class).count())
                .isZero();
    }
}
```

**Why `@ApplicationModuleTest`?** It bootstraps the `order` module within Spring Modulith's module scope, allowing you to test the publisher and module beans in a Spring context. By default, standalone module tests do not necessarily load consuming modules, so this test verifies **`OrderPlaced` is published even when `billing` is not bootstrapped**.

**Why `@RecordApplicationEvents`?** This is Spring Test's mechanism for recording application events published inside the test context. `ApplicationEvents.stream(OrderPlaced.class)` gives a stream of matching events to filter and assert. It is not Spring Modulith's event publication table.

**Prerequisites:** the test requires a configured test database so the JPA repository can save `OrderEntity`; otherwise, context startup may fail before tests execute. In environments using migrations or Testcontainers, supply schema and test infrastructure beforehand. Never strip the JPA repository out of the module just to make an event assertion pass.

### Why Filter by `orderId`?

The application may emit events during test context initialization or other operations. Filtering by the ID created inside the test keeps assertions focused on the exact business action. When asserting "exactly one `OrderPlaced`," you can check total count as long as you are sure no unexpected event sources exist in the test.

**Testing only the event class name is too weak:** an event with a wrong ID, wrong quantity, or emitted even when an order is rejected is also a contract bug that must be caught.

## 6. Understanding the Recorder's Limitations

Suppose the method publishes an event and then throws an exception causing the transaction to roll back. `@RecordApplicationEvents` **may still have recorded the published event** even though business data did not commit. Therefore, never infer from an E1 test that the event reached an after-commit listener.

| What `ApplicationEvents` can confirm | What remains unconfirmed |
| --- | --- |
| An `OrderPlaced` object was published in the test context | That the order transaction committed |
| `orderId`, SKU, quantity, and timestamp in the payload | That the order row exists post-commit in the DB |
| The event was published when the operation ran | That the `billing` listener finished executing |
| Absence of events on an invalid branch (if test is well designed) | That retries, durable publication, or recovery work |
| Number of events observed by the recorder for one operation | That duplicate events cannot happen in another retry transaction |

### The `@Transactional` Pitfall on Tests

A Spring test annotated with `@Transactional` at the class/method level typically **rolls back automatically at the end of the test**. If a listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)` or `@ApplicationModuleListener`, the listener **will not necessarily run** because no real commit occurs.

Therefore, when the goal is testing post-commit handling:

1. Do not casually put `@Transactional` around the entire test.
2. Invoke a **real transactional service** through its Spring proxy so it creates and commits a transaction.
3. If you must use a test-managed transaction, use Spring Test's commit mechanism (`TestTransaction`) or `TransactionTemplate` appropriately, then inspect post-commit outcomes.
4. For asynchronous listeners, wait on a condition with a bounded timeout rather than relying on a fixed `Thread.sleep(...)` as "proof" of completion.

Test E1 above **does not prove post-commit conditions by itself**; you need the next layer of tests.

## 7. Consuming Module Using `@ApplicationModuleListener`

The `billing` module's listener can use the `@ApplicationModuleListener` convenience annotation to handle events under Spring Modulith's module listener model. For example:

```java
// src/main/java/com/example/store/billing/internal/OnOrderPlaced.java
package com.example.store.billing.internal;

import com.example.store.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OnOrderPlaced {

    private final InvoiceService invoices;

    OnOrderPlaced(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.startInvoiceOnce(event.orderId());
    }
}
```

In this example, `InvoiceService` belongs to `billing`, is responsible for creating invoices, prevents duplicates for the same `orderId`, and exposes observable behavior for tests. The invoice repository/table implementation is omitted here because it depends on each project's database and billing rules; add it before running integration tests.

Crucial point: **the listener annotation does not automatically make processing idempotent**. If an event is redelivered or reprocessed after failure, `invoices.startInvoiceOnce(...)` must ensure correctness—typically via a business key / unique constraint or database state tracking.

Likewise, **`@ApplicationModuleListener` is not an API of the `order` module**. `billing` owns the listener while `order` only exposes the event type; dependency permissions are governed by `order::events`.

### Separating Module Test Scopes

A standalone `@ApplicationModuleTest` for `order` may **exclude the `billing` listener**. Not seeing invoice state in that test **does not mean the event was not published**. To verify the listener, run a suitably configured `billing` test or a `@SpringBootTest` integration test loading both publisher and consumer.

This is why a solid test suite usually includes both **publisher contract tests** and **consumer/integration tests**, instead of forcing one test to cover every layer.

## 8. Tests E2/E3: Waiting for Post-Commit Processing Effects

When a listener runs asynchronously or triggers after commit, asserting immediately after the order-creation call can execute **before the listener**, causing flaky results.

### Approach

An integration test should:

- Call the `order` service through its Spring bean and allow the transaction to truly commit.
- Load the `billing` listener, invoice repository/table, and required dependencies.
- Wait for **an observable business condition**, such as an invoice existing for `orderId`, within a bounded duration.
- Enforce a timeout and fail clearly if the condition does not happen; never ignore failures merely because processing is async.

The following example assumes the application already has a `billing_invoices` table containing `order_id` and a real listener writing the corresponding record:

```java
// src/test/java/com/example/store/OrderToBillingIntegrationTest.java
package com.example.store;

import com.example.store.order.OrderPlacementService;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest
class OrderToBillingIntegrationTest {

    @Autowired
    OrderPlacementService orders;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void billingEventuallyCreatesInvoiceAfterOrderCommit() {
        UUID id = orders.placeOrder("SKU-101", 2);

        await().atMost(Duration.ofSeconds(10))
                .untilAsserted(() -> {
                    Integer count = jdbc.queryForObject(
                            "select count(*) from billing_invoices "
                                    + "where order_id = ?",
                            Integer.class, id
                    );
                    assertThat(count).isEqualTo(1);
                });
    }
}
```

**Conditions and limitations of this snippet:**

- This is an **integration example with schema assumptions**. Running it requires a real `InvoiceService` implementation, `billing_invoices` table, transaction manager, data/migrations, and the Awaitility dependency.
- The publisher must be called inside a committing transaction; the test above has no enclosing `@Transactional`, allowing the service's `@Transactional` to commit before the method returns.
- The 10-second timeout is illustrative; pick a value suited to your pipeline's real timings.
- If other tasks can populate the invoice table, each test run should use a unique `orderId` and isolated data environment.
- The JDBC query checks that **the side effect occurred**, yet **does not prove a publication in the registry was marked completed**. That requires a dedicated check.

**Why not use `Thread.sleep(1000)`?** Schedulers, CI runners, and databases have variable latency. A fixed sleep can be too short (flaky) or wasteful once the condition is already satisfied. Conditional waiting with a bounded timeout keeps tests stable and easier to diagnose.

### Testing the Consumer with Synthetic Events

To test listener business logic in isolation, invoke the handler from an intra-module test or use a test application context publishing `OrderPlaced` in an appropriate transaction. The test must verify **`billing`'s side effects** and duplicate-handling paths, not merely check that `on(...)` throws no exception.

Do not let a consuming module's test directly mutate the publisher's repository or import `order.internal` classes just to seed data. If setup state is required, use fixtures from the owning module or a dedicated API/test support utility.

## 9. Event Publication Registry: Observing Incomplete Publications

Spring Modulith supports the **Event Publication Registry** to track event delivery to listeners using transactional event publication. When configured with an appropriate persistence backend, the registry records pending publications and marks them completed once the listener succeeds.

This is a separate layer from Spring Test's recorder:

```mermaid
flowchart TD
    P["OrderPlaced published"] --> R["Publication recorded for eligible listener"]
    R --> T{"Listener handles successfully?"}
    T -->|"Yes"| C["Publication completed"]
    T -->|"No / error"| I["Publication remains incomplete"]
    I --> RECOVERY["Configured retry/republication or recovery mechanism"]
    RECOVERY --> T
```

This diagram shows a **conceptual lifecycle**. How completions are marked, statuses are stored, retries/republications run, and history is retained depend on **the Spring Modulith version, event publication store module, and application config**. Never assume every `ApplicationEventPublisher` call or listener automatically has durable publication.

### What Must Be Configured When Testing the Registry?

A complete test typically requires:

1. **Spring Modulith events infrastructure** and the matching publication store backend, such as Spring Modulith's JDBC or JPA module.
2. **DataSource/EntityManager** and the schema for the publication store (per your version's documentation), not only the orders schema.
3. **A transactional event listener** eligible to receive publications, such as the `billing` listener.
4. **A genuinely committing transaction** so post-commit processing and completion outcomes are meaningful.
5. **A supported registry observation mechanism** for your project's version: public APIs, supported test repository adapters, or read-only queries against verified schema.
6. **Isolated recovery/cleanup tests** so records from earlier tests do not skew results.

Never guess table names, column names, registry methods, or retry semantics in tests. **Specific API/DDL contracts must be verified against your exact Spring Modulith version and publication store backend**.

### State Matrix to Verify

| Experiment | Event published? | Listener | Expected registry state | Supporting evidence |
| --- | --- | --- | --- | --- |
| **A — Success** | Yes | Succeeds after commit | Publication no longer in **incomplete** set, or marked completed per backend | Exactly one invoice exists |
| **B — Listener failure** | Yes | Throws exception or DB error | Publication stays **incomplete** per configured semantics | No completed invoice exists yet |
| **C — Recovery** | Published earlier | Deliberately retried/republished | Status transitions per completion rules | Side effect executes without duplicates |
| **D — Transaction rollback** | Recorder may have seen it | After-commit listener must not execute | Do not assume a durable publication completed; verify per backend | No committed order or matching invoice |
| **E — No eligible listener** | Yes | No publication target | No publication appears by default for nonexistent listeners | E1 test can still PASS |

These are **design expectations for writing tests**, not execution results from a project. On asynchronous errors, tests need timeouts and proper synchronization before inspecting the registry store; otherwise an "incomplete" result might just mean the listener is still running.

### Controlled Fault-Injection Technique

You can use a test double for `InvoiceService` that **throws an exception exactly once** when the listener runs, then behaves normally and triggers the retry/republication mechanism of your version.

Verification workflow:

1. Publish an `OrderPlaced` with a unique `orderId` inside a committing transaction.
2. Ensure the listener entered the failure branch (synchronize with a signal/latch or observable test condition rather than arbitrary waiting).
3. Verify the publication is **incomplete** via the supported observation mechanism.
4. Let the listener succeed on the next pass using the real retry/republication mechanism.
5. Confirm completion and that invoice data contains only a single matching row.
6. Clean up publications and test data so subsequent runs remain independent.

If the registry and recovery are not configured in the application, **never report an E4 test as PASSING simply because E1/E3 tests PASS**.

## 10. Idempotency: Why Publication Completion Alone Is Not Enough

A listener may commit its business write right before an error interrupts marking the publication completed. Later, the event is reprocessed, causing **duplicate side effects** if the code does not enforce idempotency.

For invoicing, use `orderId` as a business key:

```sql
-- Example table structure in billing module:
create table billing_invoices (
    order_id uuid primary key,
    status varchar(32) not null
);
```

An `InvoiceService.startInvoiceOnce(orderId)` method must be implemented with transactions and concurrency-safe writes. **Check-then-insert without a key/unique constraint** still risks creating duplicates when multiple workers run concurrently.

Critical test cases:

| Scenario | Expectation |
| --- | --- |
| Receiving an event the first time | Creates one invoice for `orderId` |
| Receiving the same event a second time | Creates no second invoice or unwanted duplicate side effects |
| Two listeners handling the same ID near-simultaneously | Does not bypass the unique constraint or corrupt business state |
| Listener fails before DB commit | No partial data; publication may require reprocessing |
| DB commits but registry completion fails | Safe retry thanks to idempotency |
| Event arrives late relative to order state changes | Rules handle current state without invalid overwrites |

**Publication tracking does not replace idempotency.** The registry identifies work needing reprocessing; correctness during reprocessing remains the responsibility of the consuming module and database.

## 11. Verifying Boundaries with `ApplicationModules.verify()`

An event flow can process successfully while module structure is still wrong. For instance, `billing` might call `order.internal.OrderRepository` directly instead of relying solely on `OrderPlaced`. Event publish/consume tests may stay green while the consuming module has become coupled to the publisher's internal details.

Place a JUnit architecture test in the root package:

```java
// src/test/java/com/example/store/ModulithArchitectureTest.java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void eventConsumersRespectModuleBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` verifies the application module model, enforcing critical rules such as **dependency cycles**, **accessing unexposed internals of closed modules**, and **`allowedDependencies` limits**. This check typically does not need to boot a Spring `ApplicationContext` or query a database merely to analyze the dependency graph.

| Change | `verify()` | Event tests |
| --- | --- | --- |
| `billing` references only `order::events` | PASS if entire model is valid | Need publish and handling tests |
| `billing` references public `order.internal.OrderRepository` | **FAIL** if relationship is analyzed | May still PASS |
| `billing` references another unauthorized named interface in `order` | **FAIL** | May still PASS |
| `order` depends back on `billing`, creating a cycle | **FAIL** | Unlikely to detect |
| Event has wrong payload while structure is valid | May PASS | **FAIL** if assertions are thorough |
| Listener never runs because transaction did not commit | May PASS | Test E3 must catch |
| Registry retains incomplete publication after error | May PASS | Test E4 must track |

If an internal type is package-private, Java may block cross-module imports before architecture tests run. When constructing a standalone FAIL experiment for `verify()`, use a **dummy public type inside the internal subpackage** and actually reference it in a field or method. An unused import may not generate a bytecode-detectable dependency.

## 12. Logging Event Publications for Safe Diagnostics

In event tests, a log line saying `"Publishing OrderPlaced"` does not prove processing completed. However, structured logs with correlation IDs link milestones E1–E4 to the same business operation.

### Recommended Fields

| Field | Role |
| --- | --- |
| `eventType` | For example `OrderPlaced` |
| `orderId` | Correlation key across modules |
| `publicationTarget` | Target listener or component, when provided by registry |
| `stage` | `PUBLISHED`, `HANDLING`, `COMPLETED`, `FAILED` per application log model |
| `attempt` | Execution/retry attempt if tracked by the system |
| `duration` | Processing time when measurable |
| `failureCategory` | Categorized error group, avoiding raw sensitive data |

Example **application-defined illustrative log**, not Spring Modulith's default format:

```text
INFO  order  eventType=OrderPlaced stage=PUBLISHED orderId=8f... 
INFO  billing eventType=OrderPlaced stage=HANDLING orderId=8f...
WARN  billing eventType=OrderPlaced stage=FAILED orderId=8f... failureCategory=DATABASE
INFO  billing eventType=OrderPlaced stage=COMPLETED orderId=8f... attempt=2
```

Never log tokens, payment card details, passwords, or entire customer entities. Each test's `orderId` should be unique to prevent confusion across parallel tests. Logs aid diagnostics, yet **assertions must still inspect real state/side effects**, not merely search logs for a `COMPLETED` string.

### Conditions for Useful Logs

- Include **one stable correlation ID** across both publisher and listener.
- Explicitly record the **stage** observed instead of vague words like `"sent"`.
- Bound asynchronous processing wait times with finite timeouts in tests.
- When listeners fail, preserve stack traces or error categories in JUnit reports.
- Never assert global log line ordering across threads, as thread interleaving is nondeterministic.

## 13. Building a Test Matrix Without "False PASSes"

An event test suite must explicitly declare **which milestone it guarantees**:

| Test | E1 publish | E2 commit | E3 handling | E4 registry |
| --- | :---: | :---: | :---: | :---: |
| `OrderPublicationTest` + `ApplicationEvents` | ✅ | Insufficient | Insufficient | Insufficient |
| Repository test checking order post-commit | Indirect | ✅ per checked DB state | Insufficient | Insufficient |
| Integration test awaiting invoice | Indirect | Depends on test design | ✅ | Insufficient |
| Publication store test with failing listener | Indirect | ✅ with transaction and backend | Detects error/recovery | ✅ |
| `ApplicationModules.verify()` | No | No | No | No |
| `@ApplicationModuleTest` only asserting bean presence | No | No | No | No |

Note: ✅ cells denote **verification capability when the test is written and configured accordingly**; they do not claim these illustrative snippets were executed in a live workspace.

### Signs of Weak Event Tests

**"`@RecordApplicationEvents` is present, so the listener definitely handled it."** False; the recorder captures publication and does not wait for handlers to finish.

**"`@ApplicationModuleListener` automatically provides durable retries."** Never assume this. Inspect your event publication store configuration, transactions, and recovery mechanism.

**"The event appeared once in logs, so exactly-once delivery is guaranteed."** False. Events can be reprocessed. Design idempotency and test duplicate delivery.

**"No invoice appeared after one second, so the listener is broken."** The listener might simply not have been scheduled yet. Use bounded conditional waits combined with root-cause checks.

**"No registry record means nothing was published."** The application might lack an eligible listener or have no configured registry. Use the recorder for E1 and inspect configuration for E4.

**"`verify()` PASSED, so every event is published and consumed."** False. `verify()` only verifies static dependency structure.

**"Adding `@Transactional` to the test makes it closer to production."** Not necessarily. Spring Test transactions roll back by default, preventing `AFTER_COMMIT` listeners from firing.

## 14. Putting Event Publication Tests into CI Quality Gates

With Gradle, architecture and unit/module tests typically run via:

```bash
./gradlew test
```

With Maven:

```bash
mvn -B test
```

When E3/E4 tests use real databases, publication stores, Testcontainers, or asynchronous listeners, a project may isolate them into an **`integrationTest` task** (Gradle) or a dedicated integration-test phase/plugin (Maven). **Do not assume `test` includes every suite**; CI must run the steps actually configured in the repository.

A sound CI policy:

1. **Mandatory architecture gate:** `ApplicationModules.of(StoreApplication.class).verify()` must PASS.
2. **Publisher contract gate:** E1 tests verify event type, payload, and publish/no-publish conditions.
3. **Consumer integration gate:** E3 tests wait for post-commit side effects using bounded timeouts with clean data seeding/cleanup.
4. **Publication lifecycle gate (if using the registry):** E4 tests verify pending/completed states, listener errors, and recovery through the matching publication store infrastructure.
5. **Database/idempotency gate:** duplicate and concurrent deliveries do not create duplicate business data.
6. **Failure reporting:** archive JUnit reports, stack traces, and correlation-ID logs; never swallow test exceptions.
7. **Required status check:** when mandatory steps FAIL, branch policy blocks pull requests from merging.

A common CI mistake is letting a job succeed despite async test timeouts, or only printing a warning when the publication store retains incomplete records. If E4 is a business requirement, checks must assert it and **fail the job** on non-compliance.

### Example GitHub Actions Workflow (Illustrative)

```yaml
name: Modulith event tests

on:
  pull_request:

jobs:
  architecture-and-events:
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

      - name: Run architecture and module tests
        run: bash ./gradlew --no-daemon test

      - name: Run publication integration tests
        run: bash ./gradlew --no-daemon integrationTest

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: modulith-event-reports
          path: |
            **/build/test-results/**/*.xml
            **/build/reports/tests/**
          if-no-files-found: warn
```

**Prerequisites:** this workflow only runs if the project has a Gradle wrapper, defines an `integrationTest` task, has database/test infrastructure available, and uses a compatible Java version. If that task is not configured, add the appropriate build setup; do not treat this snippet as an already-deployed or executed pipeline.

To block merges, also configure branch protection/rulesets requiring the job to succeed. Uploading reports with `if: always()` preserves diagnostics **without turning a FAILED test into a PASS**.

## 15. Exercise: Observing Publish, Listener Failures, and Recovery

### Context

An e-commerce application has an `order` module creating orders and emitting `OrderPlaced`. `billing` listens for the event to create invoices. The team wants to know whether a pull request drops events, emits wrong payloads, leaves processing incomplete, or creates duplicate invoices.

### Requirements

1. **Design modules:** create `order` and `billing` as two application modules; `order::events` exposes `OrderPlaced`, and `billing` may depend only on that API.
2. **Write publisher:** `OrderPlacementService.placeOrder` saves an order and emits `OrderPlaced` within a real transaction boundary.
3. **E1 test:** use `@ApplicationModuleTest` + `@RecordApplicationEvents` + `ApplicationEvents`; assert the event fires with matching `orderId`, SKU, and quantity, and only on valid requests.
4. **E2 test:** verify order data commits and an after-commit listener only fires under proper transaction conditions. Try a rollback case to understand recorder limits.
5. **Write `billing` listener:** use `@ApplicationModuleListener` calling an idempotent invoice-creation operation.
6. **E3 test:** run a full integration test awaiting an invoice record using Awaitility (or an equivalent conditional wait), bounded timeout, and isolated data per test.
7. **Enable registry if required:** configure the Event Publication Registry and version-appropriate persistence backend, prepare schemas, and inspect publication status via verified APIs/adapters.
8. **E4 failure test:** make the listener fail once, observe the incomplete publication state; trigger intentional reprocessing, verify completion and zero duplicate invoices.
9. **Test invalid dependency:** make `billing` reference a dummy `public` type in `order.internal`; run `ApplicationModules.verify()` and explain why E1 tests can still PASS.
10. **Restore and lock CI:** remove intentional faults, run architecture/module/integration suites, preserve test reports, and require PASS before merge.

### Acceptance Table

| State | Test E1 | Test E3 | Test E4 | `verify()` |
| --- | --- | --- | --- | --- |
| Publish, commit, listener handles and completes properly | PASS | PASS | PASS when registry is configured | PASS if structure is valid |
| Fails to emit `OrderPlaced` | **FAIL** | Usually FAIL | Cannot infer without publication | May PASS |
| Publishes event but listener fails | PASS | **FAIL** or timeout | May show incomplete publication | May PASS |
| Data rolls back, recorder saw event | May PASS for "publish" check | Must not record post-commit side effects | Depends on backend/transaction | May PASS |
| Listener creates duplicate invoice on retry | PASS | **FAIL** if test checks row count | May mark completed despite business bug | May PASS |
| `billing` calls `order`'s internal repository | May PASS | May PASS | May PASS | **FAIL** |

This table states **design expectations**, not execution logs from a specific repository.

### Self-Assessment Questions

**1. What does `@RecordApplicationEvents` verify?** It records events published to the Spring ApplicationContext in tests, useful for asserting type, payload, and publish conditions; it does not automatically confirm listener completion or registry completion.

**2. Why do `@Transactional` tests easily mislead with after-commit listeners?** Spring Test typically rolls back test-managed transactions; `AFTER_COMMIT` listeners will not execute without an actual commit.

**3. When is the Event Publication Registry needed?** When you need to track publication lifecycles to transactional listeners and support reliable processing/recovery via configured infrastructure, rather than merely recording that an event was published.

**4. Why can an event publication remain incomplete even after an invoice row was written?** A failure can occur between the business side effect and marking the publication completed; listeners must be idempotent for safe reprocessing.

**5. Why do E3 tests require conditional waiting?** Because listeners may run asynchronously or post-commit; immediate assertions can execute too early and cause flaky tests.

**6. Does `ApplicationModules.verify()` catch unhandled listeners?** No. It verifies static boundaries and dependencies; event publication tracking tests runtime behavior and state.

## 16. Key Takeaways

**Properly tracking event publications means separating "published," "committed," "handled," and "publication completed."** Use **`@RecordApplicationEvents` / `ApplicationEvents`** inside `@ApplicationModuleTest` to test the publisher's contract. Use **integration tests** with real commits and conditional waits to verify listeners. When the application configures the **Spring Modulith Event Publication Registry**, add tests for incomplete publications, completion, failure handling, and recovery matching your persistence backend. Design **idempotent** listeners and test the database to prevent duplicate side effects. Finally, run **`ApplicationModules.verify()`** as an independent architecture gate, and bring all critical checks into **CI** to block both invalid dependencies and event regressions.

### References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework Reference — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
