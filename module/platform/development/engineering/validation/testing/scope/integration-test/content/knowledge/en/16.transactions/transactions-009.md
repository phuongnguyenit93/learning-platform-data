# Transaction Events and When Events Are Published or Handled

## 1. Problem: Publishing an Event Does Not Mean the Transaction Succeeded

In the **Transactions** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation prove these behaviors in CI rather than merely checking that a mock was called.

Suppose an order-creation API performs:

1. Write the order to PostgreSQL.
2. Emit an `OrderCreated` event to update stock, send an email, or publish a Kafka message.
3. Finish the order-saving transaction.

The critical question is not just **"was the event emitted?"** but also:

- When is the event **published in application memory**?
- Does the listener begin processing **before commit, after commit, or on rollback**?
- If the order-saving transaction rolls back, do side effects like sending email or Kafka messages still happen?
- If the transaction commits successfully yet the app stops before sending the message, does the system lose the event?
- If a consumer handles the event and fails to write to the DB, or writes to the DB yet has not acknowledged the message, how should it behave?

An integration test passing at each link is valuable only when **execution timing** also matches the contract. For example, a test that sees a Kafka message exists without testing rollback can miss the bug "order was canceled, yet `OrderCreated` was still sent."

> **Principle:** An event being created, published, sent to a broker, received by a consumer, and durably processed are **different milestones**. Never use evidence from an earlier milestone to conclude a later milestone happened.

## 2. Five Milestones on a Transaction's Timeline

Take a `@Transactional` Spring service with a repository writing to PostgreSQL and `ApplicationEventPublisher` publishing an internal event:

```mermaid
sequenceDiagram
    participant A as API
    participant S as OrderService
    participant DB as PostgreSQL
    participant EP as ApplicationEventPublisher
    participant L as Transactional listener
    A->>S: createOrder(command)
    Note over S,DB: Opens transaction T1
    S->>DB: INSERT order (uncommitted)
    S->>EP: publishEvent(OrderCreated)
    EP-->>L: Registers handling tied to transaction
    Note over L: With AFTER_COMMIT, does not run yet
    S->>DB: COMMIT T1
    DB-->>S: Commit succeeds
    L->>L: AFTER_COMMIT callback
    S-->>A: Call finishes
```

This diagram shows the **logical order** with a synchronous transaction, a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener, and a successful commit. It does not claim callbacks always run on a separate thread or always finish before every kind of HTTP response under every configuration; async listeners, exception handling, and event multicasters can alter observed behavior.

| Milestone | What happened | What is **not** yet implied |
| --- | --- | --- |
| **Create event object** | `OrderCreated` data exists in the JVM | No listener received it; not committed, not sent to broker. |
| **Call `publishEvent`** | Event handed to Spring's dispatch mechanism | Does not mean the transaction succeeded or Kafka received it. |
| **DB commit** | Changes inside the DB transaction are confirmed committed | Does not guarantee external non-DB effects executed. |
| **Publish message to broker** | Producer may have received ack per acks/configuration | Does not prove consumer processed or committed side effects. |
| **Consumer finishes business logic** | Side effect at target system observed | Does not prove the message cannot be redelivered. |

Always specify whether "event" means an **in-process Spring application event**, a **database outbox record**, or a **Kafka/RabbitMQ message**. All three may represent `OrderCreated`, yet their durability and handling timing differ.

## 3. Distinguishing `@EventListener` from `@TransactionalEventListener`

### 3.1. `@EventListener`: Runs When the Event Is Dispatched

Example:

```java
@Component
class OrderAuditListener {
    @EventListener
    void onOrderCreated(OrderCreated event) {
        auditClient.send(event.orderId());
    }
}
```

With the **default synchronous `ApplicationEventMulticaster`**, the listener runs when `publishEvent` dispatches the event—meaning possibly **before the order-saving transaction commits**. If `auditClient.send` calls an external system and the DB subsequently rolls back, no shared rollback mechanism automatically recalls the sent HTTP request.

If the multicaster is configured to run asynchronously, the handler may run on another thread; timing, transaction context, and execution order need explicit verification. Therefore **never implicitly assume `@EventListener` is a post-commit callback**.

### 3.2. `@TransactionalEventListener`: Binds Handling to a Transaction Phase

Spring lets you register listeners tied to a transaction phase:

```java
@Component
class OrderNotificationListener {

    private final NotificationGateway gateway;

    OrderNotificationListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void afterOrderCommit(OrderCreated event) {
        gateway.notifyOrderCreated(event.orderId());
    }
}
```

In a synchronous Spring-managed transaction, this listener triggers in the **phase after a successful commit**, not at the moment `publishEvent` is called. This avoids sending success notifications for a rolled-back transaction.

However, `AFTER_COMMIT` **does not make the gateway call an atomic part of the DB transaction**. If the DB commits and the process crashes before the callback/gateway finishes, there is no guarantee the message will be resent. That is a crucial boundary to test and design around.

### 3.3. Comparison of the Four Transaction Phases

| `TransactionPhase` | Callback timing relative to transaction | Appropriate use | What to avoid inferring |
| --- | --- | --- | --- |
| `BEFORE_COMMIT` | Before the commit attempt, while transaction can still roll back | Validate or prepare state that belongs in the transaction; errors can fail the commit | Running the callback does not mean commit is guaranteed to succeed. |
| `AFTER_COMMIT` | After the transaction committed successfully | Emit internal signals/post-processing that should happen only after commit | Does not guarantee out-of-process messages are sent durably. |
| `AFTER_ROLLBACK` | When the transaction rolled back | Clean up non-transactional resources, emit cancel signals or metrics | Cannot be used to "undo" external effects already sent before rollback. |
| `AFTER_COMPLETION` | After the transaction finishes, whether commit or rollback | Cleanup, logging/metrics for general completion | Not a commit-only event. |

If `phase` is omitted, `@TransactionalEventListener` defaults to **`AFTER_COMMIT`**. In critical business code, writing `phase = TransactionPhase.AFTER_COMMIT` explicitly helps readers see the timing contract.

### 3.4. `BEFORE_COMMIT` Differs from "Committed"

Suppose a before-commit listener validates data about to be written. Even if the callback succeeds, the DB **can still** reject the commit due to constraints, deadlocks, connection drops, or other failures. Never use `BEFORE_COMMIT` to call an un-rollbackable external service and claim you guaranteed "send only when commit succeeds."

`BEFORE_COMMIT` is useful when work belongs to **the same transaction** and an error in it must abort the transaction. When the requirement is external notification after data is saved, analyze `AFTER_COMMIT` or an outbox instead of guessing a phase.

## 4. Prerequisite: Is There an Active Transaction?

`@TransactionalEventListener` is designed to bind handling to a transaction. In Spring's standard synchronous transaction model:

- When an event is published **inside an active transaction**, the listener registers synchronously with the transaction lifecycle.
- When an event is published **outside a transaction**, the listener **does not handle** the event by default because no transaction phase exists to bind to.
- With `fallbackExecution = true`, the listener can run **immediately via fallback dispatch** when no transaction exists, rather than fabricating a fake commit.

Example:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
void onOrderCreated(OrderCreated event) {
    // Outside transaction: may run via fallback when dispatched.
    // Inside transaction: handled per AFTER_COMMIT.
}
```

**Warning:** turning on fallback to "fix a listener that didn't run" can break the "handle only after commit" contract if the service accidentally calls `publishEvent` outside a transaction. When consistency matters, confirm the publish site sits inside the intended transaction boundary rather than enabling fallback unconditionally.

### 4.1. Three Reasons a Transaction Often Does Not Exist in Practice

1. **Self-invocation on the same object:** `this.saveOrder()` calls a `@Transactional` method in the same class, bypassing the Spring proxy in standard proxy mode; no transaction opens.
2. **Running on another thread:** synchronous transactions usually bind to the current thread; `@Async` or executors do not carry transaction context to new threads automatically.
3. **Wrong transaction manager or scope:** systems with multiple datasources/transaction managers may publish events under a different context from the target data transaction.

Additionally, an event might be published after a transactional method has already returned and its transaction closed; the listener then sees no active transaction.

In Spring Framework 6.1+, `@TransactionalEventListener` also supports **reactive transactions** when the transaction context is provided properly via reactive event mechanisms (such as `TransactionalEventPublisher`). Never extrapolate imperative thread-local rules blindly to every reactive pipeline; check your framework version and design matching tests.

## 5. Basic Scenario: Save Order, Then Emit Spring Event

Assume a Spring Boot app with PostgreSQL, table `tx_demo_orders(id UUID PRIMARY KEY, status VARCHAR(20) NOT NULL)` created via migrations, and a transaction manager governing that datasource. Events should carry only IDs and immutable required data; avoid placing managed JPA entities or mutable objects into events and relying on lazy property access after commit.

```java
import java.util.UUID;

public record OrderCreated(UUID orderId) {
}
```

Service:

```java
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderApplicationService(
            JdbcTemplate jdbc,
            ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void create(UUID id) {
        jdbc.update(
                "insert into tx_demo_orders(id, status) values (?, ?)",
                id, "PENDING"
        );
        events.publishEvent(new OrderCreated(id));
    }

    @Transactional
    public void createThenFail(UUID id) {
        jdbc.update(
                "insert into tx_demo_orders(id, status) values (?, ?)",
                id, "PENDING"
        );
        events.publishEvent(new OrderCreated(id));
        throw new IllegalStateException("Simulated failure before commit");
    }
}
```

The snippet assumes Spring creates `OrderApplicationService` as a bean and calls to `@Transactional` methods **cross a Spring proxy** from another bean, not self-invocation. `IllegalStateException` is unchecked, so under Spring's default rollback rules `createThenFail` marks the transaction for rollback. If an application customizes `rollbackFor`/`noRollbackFor` or transaction management, verify outcomes against that configuration.

Possible outcomes:

| Action | PostgreSQL | Sync `@EventListener` | `AFTER_COMMIT` listener | `AFTER_ROLLBACK` listener |
| --- | --- | --- | --- | --- |
| `create(id)` completes, commit succeeds | Order exists | May have run at publish | Runs after commit | Does not run |
| `createThenFail(id)` throws and rolls back | No new order | May have run before rollback | Does not run | Runs after rollback |
| `publishEvent` outside transaction | Undefined by event | May run on dispatch | Does not run by default | Does not run by default |

"May have run" applies to `@EventListener` because dispatching can be configured asynchronously; "runs" for transactional listeners also depends on proper registration, matching context/transactions, and runtime conditions. The table describes phase contracts **under standard Spring configuration**, without guaranteeing external calls succeed.

### 5.1. Why Shouldn't You Put Full Entity Objects Inside Events?

`OrderCreated(id)` is minimal, stable information. If a post-commit listener receives a JPA entity with lazy associations, the persistence context may be closing or transaction resources may no longer support fresh queries. A DTO/event carrying an ID, version, and explicit fields gives listeners a clear contract while decoupling from JPA lifecycle.

If a listener needs post-commit data, consider reloading from a repository in a **fresh read transaction** or calling an appropriate query use case. Never treat entity state held by the persistence context during the request as proof of durable persistence.

## 6. Post-Commit Trap: Still Having Resource Access Does Not Mean Writes Will Commit

Spring documentation notes that during `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`, the transaction has finished yet some transactional resources may **remain bound to the thread and accessible**. A database call inside the callback can still attach to the just-finished resource context, and new writes **will not necessarily commit** as the author expects.

Dangerous example:

```java
@Component
class OrderAuditListener {

    private final OrderAuditRepository auditRepository;

    OrderAuditListener(OrderAuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void audit(OrderCreated event) {
        // DO NOT assume save() will open and commit a new transaction.
        auditRepository.save(new OrderAudit(event.orderId()));
    }
}
```

If business logic genuinely requires writing an audit record **after** the order transaction commits, explicitly open a new transaction in **another bean**:

```java
@Service
class AuditWriter {

    private final OrderAuditRepository repository;

    AuditWriter(OrderAuditRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveCommittedOrderAudit(UUID orderId) {
        repository.save(new OrderAudit(orderId));
    }
}

@Component
class CommittedOrderAuditListener {

    private final AuditWriter writer;

    CommittedOrderAuditListener(AuditWriter writer) {
        this.writer = writer;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void onCommitted(OrderCreated event) {
        writer.saveCommittedOrderAudit(event.orderId());
    }
}
```

`OrderAuditRepository`, `OrderAudit`, and `Propagation` imports are assumed available. `REQUIRES_NEW` opens another transaction when called **through a Spring proxy**; placing this method in the same listener and calling `this.saveCommittedOrderAudit(...)` bypasses the AOP proxy and fails to achieve the intended effect.

**Yet this still is not atomic with the order:** the order already committed, while the audit-writing transaction can fail. If two records **must coexist or roll back together in one database**, write them in **the same original transaction** before commit rather than using `AFTER_COMMIT + REQUIRES_NEW`.

## 7. JUnit/Spring TestContext Integration Tests with Real PostgreSQL

When testing transaction phases, asserting mock interactions does not verify DB state. A solid test verifies **both committed/rolled-back data and when the listener ran**.

Assumptions:

- Spring Boot app has `OrderApplicationService` above, `OrderCreated`, and migrations creating `tx_demo_orders`.
- Test dependencies include JUnit Jupiter, Spring Boot Test/JDBC, PostgreSQL JDBC driver, Testcontainers JUnit/PostgreSQL, and AssertJ.
- Docker can start the selected PostgreSQL image; `postgres:16-alpine` is an illustrative baseline—real projects should manage versions/digests properly.
- Test does not put `@Transactional` on the test method; the transaction under test is the service's transaction.

To observe callbacks **without calling external systems**, create a probe bean capturing events in both phases:

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderTransactionEventProbe {

    private final Set<UUID> committed = ConcurrentHashMap.newKeySet();
    private final Set<UUID> rolledBack = ConcurrentHashMap.newKeySet();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCommitted(OrderCreated event) {
        committed.add(event.orderId());
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
    public void onRolledBack(OrderCreated event) {
        rolledBack.add(event.orderId());
    }

    public boolean sawCommit(UUID id) {
        return committed.contains(id);
    }

    public boolean sawRollback(UUID id) {
        return rolledBack.contains(id);
    }

    public void forget(UUID id) {
        committed.remove(id);
        rolledBack.remove(id);
    }
}
```

The probe is an **in-process** observation tool for the example, not a Kafka publisher or proof of durable message delivery. In production projects, place probes in test configuration rather than scanning them as normal beans; here the class is standalone for readability. Using a unique ID per test ensures keeping a small marker set does not introduce order dependence; `forget` cleans up after each case.

Test:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Testcontainers
class TransactionEventIntegrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderApplicationService orders;
    @Autowired OrderTransactionEventProbe probe;
    @Autowired JdbcTemplate jdbc;

    @Test
    void afterCommitListenerRunsOnlyForCommittedOrder() {
        UUID id = UUID.randomUUID();
        try {
            // When create() returns normally, the service transaction has finished.
            orders.create(id);

            Long count = jdbc.queryForObject(
                    "select count(*) from tx_demo_orders where id = ?",
                    Long.class,
                    id
            );
            assertThat(count).isEqualTo(1L);
            assertThat(probe.sawCommit(id)).isTrue();
            assertThat(probe.sawRollback(id)).isFalse();
        } finally {
            jdbc.update("delete from tx_demo_orders where id = ?", id);
            probe.forget(id);
        }
    }

    @Test
    void rollbackDiscardsOrderAndSuppressesAfterCommit() {
        UUID id = UUID.randomUUID();
        try {
            assertThatThrownBy(() -> orders.createThenFail(id))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessageContaining("Simulated failure");

            Long count = jdbc.queryForObject(
                    "select count(*) from tx_demo_orders where id = ?",
                    Long.class,
                    id
            );
            assertThat(count).isZero();
            assertThat(probe.sawCommit(id)).isFalse();
            assertThat(probe.sawRollback(id)).isTrue();
        } finally {
            jdbc.update("delete from tx_demo_orders where id = ?", id);
            probe.forget(id);
        }
    }
}
```

### 7.1. What Does the Test Actually Prove?

Assuming the transaction manager and datasource are wired properly, the first test proves `create(id)` completes with data readable from PostgreSQL after the transaction, while the `AFTER_COMMIT` listener observed the matching event. The second test proves the exception triggers rollback, no order row remains, and `AFTER_COMMIT` was not invoked for that ID while `AFTER_ROLLBACK` was.

Points of potential confusion:

- The probe runs synchronously in the standard transaction lifecycle. If using `@Async` on a listener or sending messages via a broker, assertion timing must be redesigned with conditional waits and finite timeouts.
- Checking `sawCommit` does **not** prove Kafka received a message; it only proves an in-process Spring listener fired in that phase.
- `@SpringBootTest` loads the application context, so if the app requires Kafka/Redis/HTTP beans, provide them or slice/harness appropriately; a PostgreSQL container alone is not sufficient for every app.
- In real projects, avoid adding probes into production bean graphs solely for tests. Use `@TestConfiguration`/`@Import` or a dedicated observation adapter in the test source set while keeping real beans at the boundary under test.

### 7.2. Why Omit `@Transactional` on the Test Methods?

Spring TestContext opens a **test-managed transaction** when a test method has `@Transactional` and rolls it back afterward. When the service uses default `REQUIRED` propagation, the service transaction joins the test's transaction; when the service returns, **no real commit has occurred**.

Consequently, tests like the following produce misleading failures:

```java
@Test
@Transactional
void wrongAfterCommitAssertion() {
    orders.create(UUID.randomUUID());
    // Test's transaction has not committed. AFTER_COMMIT does not run yet.
}
```

To test real commits, options include:

1. **Omit `@Transactional` on the test method**; call the service through a Spring proxy so it opens/commits its own transaction, then query the DB.
2. If a test-managed transaction is unavoidable, control the boundary with `TestTransaction.flagForCommit()` and `TestTransaction.end()` after confirming an active test transaction, managing fixture setup/cleanup accordingly.
3. For HTTP integration tests using `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the server handles requests on another thread; the test method's transaction does not roll back server work. Inspect the DB after the response and clean up explicitly.

`@Commit` or `@Rollback(false)` can also override default rollback of a test-managed transaction, yet easily leave data behind without a cleanup strategy. Never enable them wholesale just to make `AFTER_COMMIT` listeners run.

## 8. Asynchronous Execution Does Not Magically Change Commit Contracts

If a listener uses `@Async`:

```java
@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void notifyAsync(OrderCreated event) {
    notificationGateway.send(event.orderId());
}
```

With async support enabled, the callback **triggers in phase** and work runs on another executor. This creates specific characteristics:

- The originating thread's transaction context does not carry over automatically to the async thread.
- Tests cannot assume the listener finishes right when the service method returns; use Awaitility or controlled synchronization with unique IDs.
- If async work fails after commit, the DB transaction **cannot roll back** to undo the saved order.
- If the process stops before the async task is persisted or executed, the in-memory event risks being lost.

Adding `@Async` so the API responds quickly is not equivalent to a **delivery guarantee**. Choose a durable mechanism such as an outbox when business rules cannot afford losing post-commit events.

### 8.1. Testing Async Behavior by Condition, Not Fixed Sleeps

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertThat(consumerProjectionRepository.existsByOrderId(id))
                .isTrue();
    });
```

This is a hypothetical illustration using Awaitility, a projection repository, and a consumer updating observable state. Awaiting proves **the side effect** appeared within the allowed window; it does not prove zero duplicate messages or that all network failures succeed.

## 9. Sending to Kafka After Commit: Right Order, Still an Event-Loss Window

A commonly seen pattern:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void publishToKafka(OrderCreated event) {
    kafkaTemplate.send(
        "orders.created",
        event.orderId().toString(),
        serialize(event)
    );
}
```

The happy path looks sensible: DB commits first, then the message goes out. Yet failure timeline analysis reveals:

```mermaid
sequenceDiagram
    participant DB as PostgreSQL
    participant S as Order Service
    participant K as Kafka
    S->>DB: Commit order
    DB-->>S: Commit OK
    Note over S: Process may crash here
    S->>K: send(OrderCreated)
    K-->>S: Ack per config
```

If the process crashes between the DB commit and a successful send, **the order exists while Kafka may never receive the event**. If producer `send` is asynchronous, returning a future only proves the request entered the client buffer, not that the broker acked it; to verify delivery, await completion or observe the broker per contract.

Even when configuring Kafka producer transactions or Spring transaction synchronization, Kafka transactions and PostgreSQL transactions **do not automatically form a single distributed atomic transaction**. One side can commit while the other fails. Achieving cross-resource atomicity requires an explicit coordination protocol or an alternative strategy like a transactional outbox paired with redelivery tolerance.

### 9.1. Why Not Send to Kafka Before Commit?

If sent before commit, a consumer can receive the event and query for the order while it is **uncommitted**, or the DB can roll back after the broker already accepted the event. An emitted message is not recalled when a DB transaction rolls back.

| Approach | Advantage | Primary risk |
| --- | --- | --- |
| Send directly inside `@Transactional` method | Simple code, early producer feedback | Message can escape before commit; rollback does not recall it. |
| `@TransactionalEventListener(AFTER_COMMIT)` sends to Kafka | Avoids sending on normal rolled-back transactions | Event-loss window on post-commit process crash/send failure. |
| Transactional outbox | Order and publish-intent record commit/roll back **in one DB transaction** | Publisher may send duplicates; requires retries and idempotent consumers. |

Choose based on business requirements rather than code brevity.

## 10. Transactional Outbox: Persisting "Intent to Publish" with the Business Transaction

When you must guarantee **every committed order has a queued event**, the standard pattern is a transactional outbox:

```mermaid
flowchart LR
    API["API request"] --> S["OrderService @Transactional"]
    S --> O[("orders")]
    S --> X[("outbox_events")]
    O --- T["Same DB transaction"]
    X --- T
    X --> W["Outbox publisher / worker"]
    W --> K[("Kafka")]
    K --> C["Consumer"]
    C --> P[("Consumer database / projection")]
```

Inside the order-creation transaction:

```java
@Transactional
public UUID createOrder(CreateOrderCommand command) {
    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    orderRepository.insert(orderId, command.productId(), "PENDING");

    outboxRepository.insert(
        eventId,
        "OrderCreated",
        orderId.toString(),
        toJson(new OrderCreatedPayload(
                eventId, orderId, command.productId()
        )),
        "PENDING"
    );

    return orderId;
}
```

This excerpt is **Java pseudocode against hypothetical interfaces**: `CreateOrderCommand`, repositories, `OrderCreatedPayload`, and `toJson` must be implemented; it is not standalone compilable code. The essence is that both inserts share **the same transaction manager and datasource**, without opening a separate transaction inside the outbox repository.

If the transaction rolls back, both the order and outbox row roll back. If it commits, the outbox row survives for the publisher to process even if the application process restarts right after commit.

### 10.1. Publisher Runs Outside the Order-Creation Transaction

A separate worker performs:

1. Read/claim a batch of `PENDING` outbox rows using appropriate locking/leases when running multiple workers.
2. Send messages carrying a **stable event ID** to the broker.
3. Mark `SENT` only after proof of successful delivery per configured acknowledgements.
4. On transient errors, retain the event for retries with bounded backoff.
5. After excessive failures, raise alerts and classify permanent/poison errors; never silently drop events.

Example failure timeline:

```text
T1: order + outbox event E42 commit in PostgreSQL.
T2: worker reads E42 and sends to Kafka successfully.
T3: worker crashes before updating status to SENT in DB.
T4: worker restarts, reads E42 still PENDING, and sends again.
Result: Kafka may hold two messages with the same eventId = E42.
```

An outbox provides **at-least-once publication** when retries/liveness work properly; **it does not provide end-to-end exactly-once automatically**. Hence stable event IDs and idempotent consumers are essential.

### 10.2. Idempotent Consumer Processing in the Same Transaction

A common consumer implementation:

```text
Given: Kafka message with eventId = E42.
Begin DB transaction:
  INSERT processed_events(event_id=E42) with unique constraint.
  If already exists -> do not execute side effect again.
  If insert succeeds -> update projection/inventory.
Commit DB transaction.
After DB handling succeeds -> commit offset/ack per consumer mechanism.
```

If DB handling finishes yet the consumer crashes before acking Kafka, the broker may redeliver the event; the unique constraint on `event_id` prevents duplicate DB side effects **provided both marking processed and business writes commit in the same transaction**. When side effects hit an external HTTP service, use idempotency keys/contracts with that target system.

Avoid "`if (!exists(eventId)) { doWork(); markProcessed(); }`" without guarding races between two consumers. Unique constraints and transactions must genuinely protect concurrent writes; write dedicated contention tests.

## 11. Designing Tests Around Evidence Boundaries

A sound integration strategy avoids stuffing everything into one mega-test. Choose narrow tests per correctness property, plus targeted component-flow tests spanning key handoffs.

| Goal | Entry point and real dependencies | Essential assertions |
| --- | --- | --- |
| **Events handled only after commit** | Spring service transaction + PostgreSQL + transaction listener | Commit: DB has order and `AFTER_COMMIT` ran; rollback: no order in DB and listener did not run. |
| **Rollback triggers matching callback** | Spring transaction manager + PostgreSQL + `AFTER_ROLLBACK` listener | Exact ID observed by rollback callback, not commit callback. |
| **Outbox atomicity** | Service + real PostgreSQL + real schema migrations | Commit: one order and one outbox row; rollback: neither exists. |
| **Outbox publisher** | Outbox DB + Kafka Testcontainers | Message with expected event ID/key/payload received by broker; processing status updated. |
| **Retry after crash** | Publisher with controlled fault injection point | Unmarked `SENT` row retried; may produce duplicate with same event ID. |
| **Consumer idempotency** | Kafka + consumer + real DB | Deliver same event ID twice, yet only one DB side effect occurs. |
| **HTTP component flow** | HTTP → controller → service → DB/outbox | Valid request returns contract response, DB/outbox rows exist post-request. |

Never check only `verify(kafkaTemplate).send(...)` and conclude the broker received the event. Likewise, never query only the outbox row and conclude the consumer processed it.

### 11.1. Verifying Outbox Commit and Rollback

A test using PostgreSQL Testcontainers can execute:

```text
Test 1: successful commit
  Given unique requestId and eventId.
  When calling createOrder() via Spring @Transactional bean.
  Then from a connection outside the transaction:
       - orders has exactly one record for orderId;
       - outbox_events has exactly one row with eventId and aggregateId;
       - both records are readable after the service returns.

Test 2: rollback before commit
  Given fresh request/event IDs and a controlled fault mechanism
        after both inserts yet before commit.
  When calling the use case and catching the contract exception.
  Then orders does not contain orderId;
       outbox_events does not contain eventId.
```

Crucially, ensure **there is no `@Transactional` wrapping the test method and rolling it back at the end** if proving the service commits. Never use the same connection/persistence context to read state before the transaction closes and claim durability.

### 11.2. Testing Kafka with a Real Container

For the outbox publisher:

- Start PostgreSQL and Kafka using CI-managed versions/images, providing JDBC URL and bootstrap servers via `@DynamicPropertySource` or matching Spring Boot support.
- Seed valid committed outbox fixtures; trigger the publisher/worker with a finite timeout.
- Use a test consumer with a dedicated group ID subscribed to the right topic, matching by tested event ID/key.
- Assert payload/schema version, headers, and expected event count; inspect outbox status after ack.
- Test send failures and retries without depending on ordering or leftover messages from other tests.

If the publisher runs on a schedule, expose a deterministic trigger or await conditions with Awaitility; `Thread.sleep(5000)` is both slow and flaky. A test consumer observing a message proves the broker delivered it in that attempt—**not** that messages can never be lost or duplicated across all network failures.

## 12. Where Do Event-Timing Bugs Commonly Surface?

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| `AFTER_COMMIT` listener never runs | Published outside transaction, `@Transactional` self-invocation, listener not scanned, wrong manager, test rolled back | Check active transaction, Spring bean wiring, `fallbackExecution`, and test boundary. |
| Email/event sent despite DB rollback | Synchronous `@EventListener` used or Kafka sent before commit | Fix boundary; add rollback test with an observable adapter. |
| `AFTER_COMMIT` listener runs, yet audit row missing | DB write after completion opened no new transaction | Use `REQUIRES_NEW` via bean proxy, or move write into initial transaction for atomicity. |
| Order committed, yet Kafka lacks message | Post-commit crash or send failure without durable outbox | Gather timeline/producer logs; review outbox and retry policy. |
| Kafka has two events with same ID | Retry after timeout/crash before `SENT`/ack | Consumer idempotency by event ID; never rely on exactly-once assumptions. |
| Consumer double-processes stock | Processed ID not stored atomically with business change | Unique constraint + same DB transaction; test redelivery/contention. |
| Commit listener test fails only with `@Transactional` | Default test-managed rollback skips `AFTER_COMMIT` | Remove test transaction or commit deliberately with `TestTransaction`. |
| Async listener unfinished when assertion runs | Different thread/executor, eventual processing | Await condition with timeout and correlation ID. |
| DB succeeded, downstream API reported failure | Two systems do not share a transaction | Retries/compensation/outbox; define partial-failure states. |
| Event received, yet entity not found | Message arrived before commit or consumer queried different datasource/replica | Check publish order, DB visibility, replica lag, and correlation ID. |

### 12.1. What Logging and CI Evidence Should Be Retained?

For a failed event/transaction test, retain:

- Per-test `orderId`, `eventId`/correlation ID.
- Test name, application commit, transaction manager/profile, and database/broker versions.
- Timestamps: transaction start, `publishEvent` call, commit/rollback, broker send/ack, consumer receipt, and commit.
- DB/outbox state read **after** the transaction boundary, plus relevant event headers/keys.
- Exception chains, and PostgreSQL/Kafka container logs when real dependencies fail.
- Whether any beans were replaced by mocks or stubs in the test.

Never log JWTs, passwords, API keys, or payloads containing personal data. Store CI logs/artifacts with proper access controls, finite retention, and redaction. An "event timed out" report lacking event ID, topic, and consumer group is hard to reproduce and confuses startup errors with message-handling bugs.

## 13. Anti-Patterns to Avoid

1. **Equating `publishEvent` with durable messaging.** In-process Spring events are not persistent broker messages with retries.
2. **Triggering un-rollbackable external effects in `@EventListener` before DB commit.** Failed transactions can leave false emails, charges, or events behind.
3. **Assuming `AFTER_COMMIT` eliminates message loss.** Post-commit crashes before sending still lose events without an outbox.
4. **Writing to the DB inside `AFTER_COMMIT` without a new transaction.** Stale resources may remain thread-bound while new writes never commit.
5. **Enabling `fallbackExecution = true` just because a listener didn't run.** Can turn "after commit" into immediate dispatch without any transaction.
6. **Testing with `@Transactional` + rollback while expecting `AFTER_COMMIT`.** Unintentionally testing a transaction that never commits.
7. **Adding `@Async` and assuming transaction context carries to the new thread.** Thread boundaries require explicit handling; async failures cannot roll back committed DB data.
8. **Placing listeners only to mask wiring errors.** Tests must verify real beans/proxies/transaction managers, not mock every adapter just to load the context.
9. **Claiming "exactly once" without testing redelivery/races.** Redelivery, unique constraints, and idempotent business effects require dedicated verification.
10. **Using `Thread.sleep` to prove event handling.** Await business conditions with finite timeouts and unique IDs.
11. **Sharing fixtures or topics without isolation in parallel CI.** Use unique IDs, per-test consumer groups, or proper isolation.
12. **Asserting only mock method call counts.** When verifying transactions, inspect real committed/rolled-back DB state and real brokers/consumers per boundary.

## 14. Case-Study Exercises

### Scenario A — Ghost Order Notifications

A service:

```java
@Transactional
public void createOrder(Command cmd) {
    orderRepository.save(...);
    events.publishEvent(new OrderCreated(...));
    inventoryRepository.reserve(...); // Throws unchecked exception.
}

@EventListener
public void sendEmail(OrderCreated event) {
    mailClient.send(...);
}
```

**Question:** why does the customer receive an email even though the database has no order?

**Hint:** the listener runs at event dispatch time (under synchronous configuration), before the transaction rolls back on the reserve failure. Moving to post-commit handling prevents notifying on rolled-back transactions, yet if the email **must** be sent durably after commit, design an outbox/retry flow rather than changing only an annotation.

### Scenario B — Test Passes with Rollback, Yet Listener Never Ran

```java
@Test
@Transactional
void publishesAfterCommit() {
    service.createOrder(...);
    assertThat(probe.sawCommit(id)).isTrue();
}
```

**Question:** why can the assertion fail even when the service code is right?

**Hint:** the service may have joined the uncommitted test-managed transaction. Spring tests roll back by default at test end, so `AFTER_COMMIT` never fires. Invoke the service in a test **without a test transaction**, then inspect DB state after the service method returns.

### Scenario C — Audit Row Missing After Commit

An `AFTER_COMMIT` listener calls `auditRepository.save(...)`, logs show no exceptions, yet querying outside the transaction finds no audit row.

**Question:** what must be examined?

**Hint:** the transaction has finished, though old resources may still be attached to the thread. If the audit must stay atomic with the order, write it in the originating transaction; if it is independent post-processing, open a new transaction with `REQUIRES_NEW` via an appropriate bean/proxy and accept independent audit failure risk.

### Scenario D — Kafka Event Lost Despite `AFTER_COMMIT`

The order is in PostgreSQL; the post-commit listener is about to call Kafka when the app container crashes abruptly. When the service restarts, no record indicates an event still needs sending.

**Question:** is raising timeouts or adding in-process listener retries enough?

**Hint:** no. No durable intent survived the crash. Write an outbox row in the same DB transaction as the order, then let a separate publisher read and retry; consumers must be idempotent against duplicates.

### Scenario E — Consumer Receives the Same Event Twice

The Kafka consumer updated stock and committed to the DB, then crashed before committing its offset. After restart, the event is redelivered.

**Hint:** insert `eventId` into `processed_events` with a unique constraint inside the same transaction that updates stock; on duplicate delivery, skip re-applying the update and handle offset ack per consumer mechanics. Write a test intentionally sending the event twice to prove the business side effect runs once.

### Capstone Exercise

Design three separate tests for an order-creation flow with an outbox:

1. **Committed order:** create a valid order; after the transaction finishes, queries find one order and one outbox row with a unique `eventId`.
2. **Rolled-back order:** induce a controlled failure after both inserts; queries from an outside connection find neither order nor outbox.
3. **Published and consumed:** start PostgreSQL + Kafka Testcontainers, let the worker publish the outbox row, consume the message, confirm key/payload/ID, then trigger redelivery; assert the consumer produces no second side effect.

For each test, document the **entry point**, **transaction manager**, **real dependencies**, **observed milestone**, and **what remains unproven**. Do not merge all three into one long order-dependent test.

## 15. Checklist Before Concluding an Event Flow Is Correct

- [ ] Distinguished Spring application events, outbox records, and broker messages.
- [ ] Pinpointed exact service transaction boundaries and `publishEvent` call sites.
- [ ] Selected `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, or `AFTER_COMPLETION` per real requirements.
- [ ] Checked publish behavior **without an active transaction**; no unintended fallback enabled.
- [ ] Accounted for self-invocation, thread/async boundaries, and multiple transaction managers if present.
- [ ] Understood post-commit DB write limits, using a new transaction or the original transaction as appropriate.
- [ ] Covered both **successful commit** and **rollback** against a real database with independent fixtures.
- [ ] Test does not accidentally roll back the whole transaction before `AFTER_COMMIT` listeners can fire.
- [ ] Analyzed crash windows and considered a transactional outbox when messages must be durable.
- [ ] With Kafka, distinguished producer send, broker ack, consumer handling, and offset ack.
- [ ] Under retries/redelivery, consumers enforce idempotency via event ID and suitable DB constraints.
- [ ] CI captures logs/correlation IDs, uses finite timeouts, isolates containers/fixtures, and masks secrets.
- [ ] All claims rest solely on milestones **actually observed by assertions**.

## Conclusion

In transactional systems, **when events are emitted and handled** determines business consistency. `publishEvent` only starts dispatch; `@TransactionalEventListener` lets you pick commit/rollback phases without providing out-of-process message durability. Integration tests must prove against real PostgreSQL that data commits or rolls back properly and listeners execute only in the intended phase. With Kafka or systems outside the DB transaction, account for post-commit loss windows, retries, outboxes, and consumer idempotency—never infer exactly-once from a passing test. By aligning test boundaries and evidence with each milestone, JUnit, Spring TestContext, and Testcontainers keep your suite reliable in CI while catching consistency bugs that unit tests miss.
