# Converting Direct Calls into Events When Justified

> **Chapter:** Refactoring an existing app  
> **Training module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Goal:** Decide **when** a synchronous Java call between two parts of a legacy application should be replaced with a Spring Modulith application event, execute the conversion under control, and **collect Java/JUnit evidence** that module boundaries, transactions, side effects, rollbacks, and recovery remain intact.  
> **Context:** The `orders` module calls `notifications` directly after creating an order. We convert to an event only because sending a notification is **not a precondition for accepting the order**; invariants that must complete immediately still require explicit synchronous contracts.

## 1. Decision before refactoring: timing dependency or business dependency?

**"Reducing coupling" is not a sufficient reason to convert every method call into an event.** Two modules can validly depend on each other via a public API, whereas asynchronous events alter completion timing, error propagation to callers, and the data consistency model itself.

Consider a legacy use case:

~~~text
POST /orders
  -> orders.OrderService.place(...)
     -> save order
     -> notifications.NotificationService.sendConfirmation(orderId)
     -> return HTTP 201
~~~

Ask:

1. **Success condition:** If the email has not been sent yet, is the order still valid to return `201 Created`?
2. **Failure isolation:** Should an email provider failure roll back an otherwise valid order?
3. **Consistency:** Does the consumer need to read the order *after commit*, or participate in an immediate decision?
4. **Client contract:** Does the API promise the email was sent before returning? If so, switching to an event is an **observable contract change**, not just internal refactoring.
5. **Reliability:** Are durable publication, retries, idempotency, and backlog monitoring required?

| Scenario | Recommended choice | Why |
| --- | --- | --- |
| Inventory reservation is required to accept an order | Synchronous public command or confirmation workflow | Caller must know the outcome before accepting |
| Payment authorization must succeed immediately | Synchronous or orchestrated PENDING flow | Cannot declare "paid" just because an event was emitted |
| Audit record **must be atomic** with the order in the same DB | Write in T1 with transaction guarantee | Eventual consumer could fail after commit |
| Queueing confirmation email | Post-commit event | Email failure does not invalidate the order |
| Updating read models/reports can lag | Event with eventual consistency | Retries and idempotency work well |
| Price calculation needed in HTTP response | Synchronous service | Response immediately depends on the result |
| Multiple consumers care that a fact occurred | Public application event | Producer does not orchestrate individual handlers |

~~~mermaid
flowchart TD
    A["Direct call between modules"] --> B{"Does caller need immediate result for an invariant?"}
    B -- "Yes" --> C["Keep synchronous command"]
    B -- "No" --> D{"Does business allow eventual outcome?"}
    D -- "No" --> C
    D -- "Yes" --> E{"Are retry, duplicate, failure policies defined?"}
    E -- "Not yet" --> F["Design reliability first"]
    E -- "Yes" --> G["Consider post-commit event"]
    G --> T["Contract tests + integration + CI"]
~~~

**Lesson scope:** `OrderPlaced` is the fact "the order was accepted." Notifications only need to be **eventually queued** and can be sent afterward. If the business requires the email to be sent successfully right away, **do not apply** this refactoring without renegotiating the contract.

## 2. Read the legacy contract accurately before removing the direct call

Legacy code example:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class LegacyOrderService {

    private final LegacyOrderRepository orders;
    private final NotificationGateway notifications;

    LegacyOrderService(
            LegacyOrderRepository orders,
            NotificationGateway notifications) {
        this.orders = orders;
        this.notifications = notifications;
    }

    @Transactional
    public UUID place(String customerRef) {
        UUID id = UUID.randomUUID();
        orders.save(new LegacyOrder(id, customerRef));

        // Direct call to notifications/provider.
        notifications.sendConfirmation(id);
        return id;
    }
}
~~~

`LegacyOrderRepository`, `LegacyOrder`, and `NotificationGateway` are collaborators of the **pre-refactoring variant**, not classes to retain alongside the new version.

| Question | Possible legacy behavior |
| --- | --- |
| Provider throws unchecked exception | T1 order rolls back if error crosses the transaction proxy |
| Provider sent email yet T1 commit fails | Email goes out for a nonexistent order; external side effect cannot roll back |
| When does `place` return? | After the provider call returns, though inbox delivery is not guaranteed |
| Cost | External latency sits on the critical path and holds transaction resources |
| Module boundary | `orders` depends on `notifications` or a related port |
| Does `ApplicationModules.verify()` fail? | **Not necessarily**: a direct public API call can be architecturally valid |

**Having a synchronous method call does not equal bad architecture.** Motivation to convert should rest on failure isolation, fan-out, or consistency/lifecycle requirements.

### Characterization tests to record

- Valid order input creates the expected data.
- Invalid input sends no notification.
- Notification call occurs the expected number of times per the old contract.
- When the gateway fails, does the caller receive an error? Does the order roll back or stay saved?
- Payment/inventory remain synchronous decisions rather than accidentally turning eventual.
- Does anything rely on the email call finishing before `place(...)` returns?

Illustrative unit interaction test:

~~~java
@Test
void legacy_calls_notification_once() {
    var repository = mock(LegacyOrderRepository.class);
    var gateway = mock(NotificationGateway.class);
    var service = new LegacyOrderService(repository, gateway);

    UUID id = service.place("CUS-7");

    verify(repository).save(any(LegacyOrder.class));
    verify(gateway).sendConfirmation(id);
    verifyNoMoreInteractions(gateway);
}
~~~

Requires JUnit/Mockito imports. A service instantiated with `new` **does not activate Spring `@Transactional`**; the test above guards only the interaction, not rollback. Legacy transaction behavior must be verified via an integration test with a Spring proxy and a real DB.

### Contract changes must be made explicit

Before refactoring:

~~~text
place(...) success
  => notification provider call has returned
~~~

After refactoring:

~~~text
place(...) success
  => T1 order commit succeeded
  => event published per configured mechanism
  => notification eventually QUEUED per reliability contract
~~~

This is **not the exact same contract**. Agree on acceptance criteria: when clients see the order as accepted, SLA for notification queueing/sending, and how backlog and failures are measured.

## 3. Choose a public event fact—avoid disguised RPC events

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

`OrderPlaced` is an **orders fact**. By contrast, `SendConfirmationEmail` is a command aimed at a specific consumer; if that is the true intent, a public command/service may be clearer.

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java
│   ├── OrderPlaced.java
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── notifications/
    ├── NotificationQueries.java
    ├── NotificationState.java
    └── internal/
        ├── OrderPlacedListener.java
        ├── NotificationJobWriter.java
        └── NotificationQueryService.java
~~~

The Java dependency after refactoring is `notifications → orders.OrderPlaced`; the business direction is `orders publishes event, notifications consumes`. `orders` does not need to import `notifications` or the consumer's internal entities/repositories.

**`src/main/java/com/example/shop/orders/OrderCommands.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerRef);
}
~~~

**`src/main/java/com/example/shop/orders/internal/OrderEntity.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "customer_ref", nullable = false)
    private String customerRef;

    protected OrderEntity() {}

    OrderEntity(UUID id, String customerRef) {
        this.id = id;
        this.customerRef = customerRef;
    }
}
~~~

**`src/main/java/com/example/shop/orders/internal/OrderRepository.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

**`src/main/java/com/example/shop/orders/internal/OrderApplicationService.java`**

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional
    public UUID place(String customerRef) {
        if (customerRef == null || customerRef.isBlank()) {
            throw new IllegalArgumentException(
                    "customerRef must not be blank");
        }

        UUID id = UUID.randomUUID();
        repository.save(new OrderEntity(id, customerRef));

        events.publishEvent(new OrderPlaced(id));
        return id;
    }
}
~~~

`publishEvent` is invoked **inside T1**, not yet at T1 commit time. When calling the service through a Spring transaction proxy with no outer transaction, the interceptor commits before the call returns cleanly; post-commit listeners may still run asynchronously. Never "fix" coupling simply by catching and ignoring errors from a direct notification call—that leaves coupling intact.

### Event contract rules

| Decision needed | Sound direction |
| --- | --- |
| Does payload contain a JPA entity? | No; only public DTO/record |
| Does payload contain email/PII? | Prefer IDs or minimal data; review privacy/retention |
| Does consumer need a point-in-time snapshot? | Use an immutable snapshot/version if the contract truly requires it |
| Does consumer import `orders.internal`? | No; use public events/queries |
| Could events travel over a broker? | Design versioning/schema compatibility and durability |
| Fan-out to multiple consumers? | Keep each consumer independent; do not rely on arbitrary ordering |
| Changing event name/meaning? | Consumer contract tests and migration plan |

## 4. Post-commit listener persists a durable work item without holding T2 across provider calls

Target flow after conversion: **T1 accepts the order**, **T2 persists a pending notification**, **worker sends the email separately**.

~~~mermaid
sequenceDiagram
    participant API as Caller
    participant O as orders T1
    participant E as Spring events
    participant N as notifications T2
    participant DB as Database
    participant W as Notification worker

    API->>O: place(customerRef)
    O->>DB: INSERT customer_orders
    O->>E: publish OrderPlaced(id)
    O->>DB: COMMIT T1
    O-->>API: orderId
    E-->>N: @ApplicationModuleListener AFTER_COMMIT
    N->>DB: INSERT QUEUED if absent
    N->>DB: COMMIT T2
    W->>DB: Claim QUEUED
    W->>W: Send with stable idempotency key
    W->>DB: Short transaction mark SENT/FAILED
~~~

In compatible Spring Modulith versions, `@ApplicationModuleListener` is an after-commit, async listener running in a new transaction. **Never equate it** with `@Async @EventListener`, which can execute before T1 commits.

### Illustrative PostgreSQL schema

A migration equivalent to `src/main/resources/db/migration/V1__orders_notifications.sql`:

~~~sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    customer_ref VARCHAR(120) NOT NULL
);

CREATE TABLE notification_jobs (
    order_id UUID PRIMARY KEY,
    state VARCHAR(24) NOT NULL
        CHECK (state IN ('QUEUED', 'SENT', 'FAILED'))
);
~~~

Legacy systems with existing migrations should add **the next migration version**, never overwrite V1/old schemas. Cross-module FKs are not mandatory; if used, evaluate physical coupling.

**`src/main/java/com/example/shop/notifications/NotificationState.java`**

~~~java
package com.example.shop.notifications;

public enum NotificationState {
    NOT_QUEUED,
    QUEUED,
    SENT,
    FAILED
}
~~~

**`src/main/java/com/example/shop/notifications/NotificationQueries.java`**

~~~java
package com.example.shop.notifications;

import java.util.UUID;

public interface NotificationQueries {
    NotificationState stateOf(UUID orderId);
}
~~~

**`src/main/java/com/example/shop/notifications/internal/NotificationJobWriter.java`**

~~~java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
class NotificationJobWriter {

    private final JdbcTemplate jdbc;

    NotificationJobWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void queueIfAbsent(UUID id) {
        jdbc.update("""
                INSERT INTO notification_jobs(order_id, state)
                VALUES (?, 'QUEUED')
                ON CONFLICT (order_id) DO NOTHING
                """, id);
    }
}
~~~

`ON CONFLICT` is **PostgreSQL** syntax—do not copy verbatim to MySQL/SQL Server/Oracle. The unique primary key establishes the invariant **one work item per order ID** even if the listener receives duplicates.

**`src/main/java/com/example/shop/notifications/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.notifications.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
class OrderPlacedListener {

    private final NotificationJobWriter writer;

    OrderPlacedListener(NotificationJobWriter writer) {
        this.writer = writer;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        writer.queueIfAbsent(event.orderId());
    }
}
~~~

**`src/main/java/com/example/shop/notifications/internal/NotificationQueryService.java`**

~~~java
package com.example.shop.notifications.internal;

import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.notifications.NotificationQueries;
import com.example.shop.notifications.NotificationState;

@Service
class NotificationQueryService implements NotificationQueries {

    private final JdbcTemplate jdbc;

    NotificationQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional(readOnly = true)
    public NotificationState stateOf(UUID id) {
        List<NotificationState> rows = jdbc.query(
                """
                SELECT state FROM notification_jobs
                WHERE order_id = ?
                """,
                (rs, rowNum) -> NotificationState.valueOf(
                        rs.getString("state")),
                id);

        return rows.isEmpty()
                ? NotificationState.NOT_QUEUED
                : rows.get(0);
    }
}
~~~

### Exact scope of the event ingress step

- The listener persists `QUEUED` in T2; it does **not** guarantee the email is `SENT`.
- The worker owns its own retries/dead-letter/`FAILED` handling. Never hold T2 open across long provider I/O.
- Failures in `queueIfAbsent` should propagate so T2 rolls back; with a persistent Event Publication Registry, adapters can track incomplete publications. Never catch and swallow errors.
- `JdbcTemplate` joins the transaction-bound connection when Spring is configured properly; however, `writer.queueIfAbsent(...)` returning **does not prove T2 committed**. Tests verify `QUEUED` via a fresh public read.
- A unique DB row does not stop a provider from sending the same email twice if a response is lost; you need an idempotency key or reconciliation in the worker.

**The code above covers only the `order → QUEUED` stage.** Reaching `SENT`/`FAILED` and provider adapters belong to the next workflow; tests in this lesson await `QUEUED`, without claiming the email was delivered.

## 5. Safe refactoring roadmap: change contracts cleanly without double side effects

Converting a call into an event should not be a "one-line swap" in an unmonitored deploy. A verifiable roadmap:

| Step | Change | Condition to advance |
| --- | --- | --- |
| 1. Characterize | Record old contract: response, transaction, notification error behavior | Legacy behavior/failures captured in tests |
| 2. Lock business semantics | Confirm whether eventual notification is acceptable and what SLA applies | Product/API stakeholders agree |
| 3. Build consumer capability | Add public event, `notification_jobs` table, listener, and public query | Writer idempotent; consumer IT works |
| 4. Build reliability | Registry/outbox if needed, retry worker, metrics/alerts | Failure/recovery paths tested |
| 5. Cut over | Remove direct call, emit event in T1 | Producer test and full integration green |
| 6. Observe | Monitor accepted orders, queue lag, failure backlog, duplicate effects | Zero SLO/invariant violations |
| 7. Retire | Delete legacy dependencies, configs, and old routes when safe | Architecture gate prevents direct calls from returning |

### Diff highlighting the new boundary

~~~diff
 class OrderApplicationService {

-    private final NotificationGateway notifications;
+    private final ApplicationEventPublisher events;

     @Transactional
     public UUID place(String customerRef) {
         UUID id = UUID.randomUUID();
         repository.save(new OrderEntity(id, customerRef));

-        notifications.sendConfirmation(id);
+        events.publishEvent(new OrderPlaced(id));

         return id;
     }
 }
~~~

**Never publish the event while still calling `sendConfirmation(id)` for the same purpose** during a normal cutover. If both paths execute, each can send an email, and a simple test asserting `QUEUED` will not catch the duplicate external effect.

### Shadow traffic must be harmless

If you need before/after comparisons:

- Keep the direct path active and emit **shadow events only to a no-op observer that sends no email**; or
- Record business decisions/outbox intents passively and inspect payloads/lag without **executing side effects twice**; or
- Use a feature flag selecting **one** execution path per order, with a stable idempotency key and clear policy for in-flight orders.

Never silently enable both listeners for the same event type hoping the provider deduplicates. If emails were already sent pre-cutover and old events replay, define a skip rule or stable idempotency key.

### Data migration and rolling deploy compatibility

For applications serving live traffic:

1. Deploy consumer schema using **expand-before-switch** (non-breaking for old code versions).
2. Deploy the new listener/worker without firing duplicate external side effects alongside the old path; use feature toggles or verified safe routing.
3. Ensure events emitted during rolling deploys have compatible schemas; if historical event replay is required, version payloads and deduplicate by ID.
4. Switch producer from direct call to publishing the fact, keeping comparison metrics active.
5. Delete old interfaces/classes/configs only once no old versions depend on them and any backlog has been handled per policy.

**Rolling back a deploy does not roll back already-published events.** For events already received/queued, know whether the new worker is still running, whether idempotency keys remain valid, and whether rolling back to old code could create duplicate side effects.

### Transactional outbox or registry?

When **crash durability** is required, `ApplicationEventPublisher.publishEvent(...)` in JVM alone **is not enough to claim** durable delivery across all failure windows. Spring Modulith's Event Publication Registry paired with a persistence adapter tracks incomplete publications, though transaction coupling, completion, and resubmission guarantees depend on configuration and version. Outboxes or message brokers are alternative architectural choices with their own costs.

**Cutover prerequisite:** Have a clear answer for "T1 commits, process crashes before notification is `QUEUED`"; if the business cannot tolerate losing notifications, implement persistent event intents/recovery and test failure paths, not just happy paths.

## 6. `@ApplicationModuleTest`: verify the producer's exact promise

Place the test in package `com.example.shop.orders` so Spring Modulith's slice bootstraps the producer module at the right scope.

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_placed_with_same_id(
            PublishedEvents publishedEvents) {

        UUID id = orders.place("CUSTOMER-42");

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }

    @Test
    void rejects_invalid_command_without_publication(
            PublishedEvents publishedEvents) {

        assertThatThrownBy(() -> orders.place("  "))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .isEmpty();
    }
}
~~~

### This is a contract test, not proof the email was sent

- `PublishedEvents` shows the producer **published** an event with the right type and payload.
- `anySatisfy` checks only **at least one** matching event; it **does not** prove exactly-once publication. If exactly one event is required, assert the exact count using the collection API of your Spring Modulith version.
- The event is published **inside T1**; `PublishedEvents` does not prove `AFTER_COMMIT` consumers ran, T2 committed, providers sent emails, or a registry persisted durably.
- A producer-only `@ApplicationModuleTest` does not necessarily bootstrap `notifications`. Never expect `NotificationState.QUEUED` inside a module slice missing the consumer.
- If producer persistence requires JPA/transaction manager, the test must have a compatible datasource/schema via test profile, migrations, or Testcontainers. The annotation does not auto-generate schemas.

### Regression cases when removing the direct call

An old characterization test containing `verify(notificationGateway).sendConfirmation(id)` is **no longer an acceptance criterion** once product accepts the event contract. Instead of deleting all evidence, convert it into two assertions:

1. The producer **no longer depends on or calls** the notifications module (architecture gate in section 9).
2. The producer **emits the right `OrderPlaced`** (module test above).

A third, integration-level test proves notifications **independently react** to committed events and create work items. Together, these three checks cover both the **dependency** and the **behavior** once guaranteed by the direct call.

### Mutation controls

- Remove `events.publishEvent(...)`: `publishes_order_placed_with_same_id` must fail.
- Emit event with a new random UUID instead of `id`: payload assertion must fail.
- Remove input validation: invalid command test must fail.
- Change only the consumer listener while producer tests stay green: normal, as it lies outside this test's scope.

Never use a green producer test to infer that listeners are initialized/registered in the full application context.

## 7. `SpringBootTest` + PostgreSQL: prove after-commit, rollback, and committed state

The integration test is where you verify **what matters most during refactoring**: orders commit **without waiting on the email provider**, while notification work items are created post-commit and observable through the public module API.

Assume the SQL migration from section 4 is present, Flyway is enabled, and Spring Boot/JPA uses PostgreSQL. With Spring Boot 3.1+, `@ServiceConnection` wires Testcontainers into the test app.

**`src/test/java/com/example/shop/OrderNotificationFlowIT.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;
import com.example.shop.notifications.NotificationQueries;
import com.example.shop.notifications.NotificationState;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = "spring.jpa.hibernate.ddl-auto=validate")
@Import(OrderNotificationFlowIT.PhaseProbeConfig.class)
class OrderNotificationFlowIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    OrderCommands orders;

    @Autowired
    NotificationQueries notifications;

    @Autowired
    TransactionTemplate transactions;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    RollbackProbe rollbackProbe;

    @Test
    void accepted_order_eventually_has_queued_notification() {
        UUID id = orders.place("CUS-" + UUID.randomUUID());

        assertThat(committedOrderCount(id)).isEqualTo(1);

        await()
                .alias("notification QUEUED for order " + id)
                .atMost(Duration.ofSeconds(8))
                .pollInterval(Duration.ofMillis(100))
                .untilAsserted(() ->
                        assertThat(notifications.stateOf(id))
                                .isEqualTo(NotificationState.QUEUED));

        assertThat(queuedJobCount(id)).isEqualTo(1);

        // QUEUED != SENT. Email provider is a separate workflow.
    }

    @Test
    void rolled_back_order_must_not_queue_after_commit_listener() {
        UUID id = transactions.execute(status -> {
            UUID created = orders.place("CUS-ROLLBACK-"
                    + UUID.randomUUID());

            // OrderCommands.place uses REQUIRED by default,
            // so it can join this outer T1.
            status.setRollbackOnly();
            return created;
        });

        assertThat(id).isNotNull();
        assertThat(committedOrderCount(id)).isZero();

        // AFTER_ROLLBACK probe runs per transaction phase.
        assertThat(rollbackProbe.wasRolledBack(id)).isTrue();

        // This is a bounded negative observation window,
        // NOT proof of "never" for every faulty handler.
        await()
                .during(Duration.ofMillis(300))
                .atMost(Duration.ofSeconds(2))
                .until(() ->
                        notifications.stateOf(id)
                                == NotificationState.NOT_QUEUED);
    }

    private int committedOrderCount(UUID id) {
        return jdbc.queryForObject(
                "SELECT COUNT(*) FROM customer_orders WHERE id = ?",
                Integer.class, id);
    }

    private int queuedJobCount(UUID id) {
        return jdbc.queryForObject(
                "SELECT COUNT(*) FROM notification_jobs WHERE order_id = ?",
                Integer.class, id);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class PhaseProbeConfig {

        @Bean
        RollbackProbe rollbackProbe() {
            return new RollbackProbe();
        }
    }

    static class RollbackProbe {

        private final Set<UUID> rolledBack =
                ConcurrentHashMap.newKeySet();

        @TransactionalEventListener(
                phase = TransactionPhase.AFTER_ROLLBACK)
        public void on(OrderPlaced event) {
            rolledBack.add(event.orderId());
        }

        boolean wasRolledBack(UUID id) {
            return rolledBack.contains(id);
        }
    }
}
~~~

### Exact explanation of each oracle

| Evidence | What it proves | What it does NOT prove |
| --- | --- | --- |
| `orders.place` returns and `committedOrderCount(id)==1` | T1 wrote/committed the order | Consumer T2 has executed |
| `NotificationState.QUEUED` via fresh read | T2 created a visible work item | Email provider sent the email |
| `queuedJobCount(id)==1` | Exactly one row for key `order_id` | External effect happened only once |
| `RollbackProbe.wasRolledBack(id)` | Event reached `AFTER_ROLLBACK` phase in test | No adapter can emit a ghost event |
| `committedOrderCount(id)==0` after rollback | Order did not commit | No faulty listener could dispatch early |
| `during(300ms)` absence | No job seen during observation window | "Never" across every possible schedule |

The rollback `@TransactionalEventListener` is a **test phase probe** checking only the test-registered callback; it does not replace verifying real event infrastructure/registries. Proving a faulty listener cannot dispatch pre-commit requires experiments with a controlled producer gate and a test-only early-listener probe, not just an instantaneous negative assertion.

### Why not put `@Transactional` on the JUnit test?

If Spring Test opens an outer transaction around a test method and rolls it back at the end, `OrderApplicationService.place(...)` may join T0, preventing `AFTER_COMMIT` listeners from running. The happy-path test above has **no outer test transaction**; the rollback test uses `TransactionTemplate` deliberately.

### Integration setup caveats

- Requires Java 17+, Spring Boot 3.1+ for `@ServiceConnection`, JUnit 5, PostgreSQL driver, Testcontainers PostgreSQL/Jupiter, Flyway, and compatible Spring Modulith artifacts.
- `spring.jpa.hibernate.ddl-auto=validate` requires existing migrations/schemas. The SQL schema in section 4 is a sample; legacy apps must write properly versioned migrations.
- Spring TestContext cache can outlive class-scoped PostgreSQL containers under certain suite setups; align lifecycles to avoid DataSources pointing at stopped containers.
- Test data uses unique UUIDs; never call `@AfterEach deleteAll()` while background listeners may still be retrying.
- `@ServiceConnection` binds the right container; Testcontainers startup has its own budget separate from Awaitility business waits.
- Never shut down Spring-managed executors in `@AfterEach` to "drain events"; that can cause `RejectedExecutionException` in subsequent tests.

### An assertion you should never write

~~~java
UUID id = orders.place("CUS-TEST");
assertThat(notifications.stateOf(id))
        .isEqualTo(NotificationState.QUEUED);
~~~

A perfectly valid async listener may not have run yet when the query executes. That produces a **timing-induced false negative**, not proof of lost events. Use bounded Awaitility waits for **committed business state**, never fixed sleeps.

## 8. Failure/replay: events do not guarantee exactly-once or zero data loss automatically

Switching to events can **improve failure isolation**, yet it also moves some failures from request threads to post-commit workers. Without tracking mechanisms, `201 Created` can still leave notifications unqueued.

### Failure windows requiring explicit decisions

| Window | Risk | Test evidence |
| --- | --- | --- |
| T1 rolls back after publish | Wrong-phase listener or eager broker publish creates a "ghost notification" | Rollback phase + committed DB + broker/outbox test |
| T1 commits, process crashes before listener | Notification never `QUEUED` without persistent publication/recovery | Restart/resubmit on real adapter/version |
| Listener T2 fails on INSERT | Job does not commit; may leave incomplete publication | Exception, T2 rollback, registry check |
| Registry replays same `OrderPlaced` | Duplicate listener invocation | Writer idempotency + replay test |
| Queue worker calls provider, response lost | Same email may be sent twice | Provider idempotency key / reconciliation |
| Old event replays when job is already `SENT` | Must not reset `SENT → QUEUED` | Upsert test |
| Multiple notification types per order | Keying solely on `order_id` may be too narrow | Key `(order_id, type, revision)` if business requires |

**Three distinct states:** the Event Publication Registry tracks event delivery **to listeners**; `notification_jobs` tracks requests to send notifications; external providers maintain their own receipts. Registry completion **does not mean email `SENT`**, and a unique DB row **does not prove** the provider sent only once.

### PostgreSQL writer test: duplicates do not create a second job

Place this test in `com.example.shop.notifications.internal` to access the package-private writer. It requires **the same PostgreSQL schema/test profile** as the integration test in section 7. If run standalone, configure `@ServiceConnection`/Testcontainers or a dedicated PostgreSQL datasource; never use H2 and expect `ON CONFLICT` to match production.

**`src/test/java/com/example/shop/notifications/internal/NotificationJobWriterIT.java`**

~~~java
package com.example.shop.notifications.internal;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class NotificationJobWriterIT {

    @Autowired
    NotificationJobWriter writer;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void duplicate_requests_create_one_job() {
        UUID id = UUID.randomUUID();

        writer.queueIfAbsent(id);
        writer.queueIfAbsent(id);

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM notification_jobs WHERE order_id = ?",
                Integer.class, id);

        assertThat(count).isEqualTo(1);
    }

    @Test
    void late_replay_does_not_reset_sent_job() {
        UUID id = UUID.randomUUID();

        writer.queueIfAbsent(id);
        jdbc.update(
                "UPDATE notification_jobs SET state='SENT' WHERE order_id=?",
                id);

        writer.queueIfAbsent(id);

        String state = jdbc.queryForObject(
                "SELECT state FROM notification_jobs WHERE order_id=?",
                String.class, id);

        assertThat(state).isEqualTo("SENT");
    }
}
~~~

**Level of evidence:** These two tests prove **writer + DB constraint/upsert** are idempotent by ID; they do not prove the listener ran twice or the provider avoided duplicate emails. When testing real event replay, wait for callback/recovery completion evidence (probes or adapter-level registry checks) instead of publishing duplicates and querying immediately.

### Event Publication Registry and crash recovery

Spring Modulith's Event Publication Registry with a persistence adapter can track incomplete publications and support resubmission depending on version and configuration. Reliability tests should answer:

1. Are publications written durably, and within which transaction boundary relative to T1?
2. Does a T1 rollback leave invalid publications in storage?
3. Do listener errors **rethrow**, or get swallowed so the registry assumes success?
4. Which publications are pending for which target listeners?
5. Does resubmission/restart create `QUEUED` cleanly without duplicate effects?
6. Does the retry/recovery budget fit business deadlines?

~~~java
// Pseudocode: adjust API to the exact Spring Modulith
// version and actual registry adapter.
UUID id = publishOrderAndForceListenerFailure();

assertThat(publications.incompleteFor(id, "notifications"))
        .isTrue();

disableInjectedFailure();
recoveryTrigger.resubmitIncomplete();

await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            assertThat(notifications.stateOf(id))
                    .isEqualTo(NotificationState.QUEUED);

            assertThat(publications.incompleteFor(
                    id, "notifications")).isFalse();
        });
~~~

`publications.incompleteFor` and `recoveryTrigger.resubmitIncomplete` are **pseudocode interfaces**, not guaranteed APIs across all Spring Modulith releases. Never assume the registry is configured persistently, retries forever, or delivers events exactly once. If the app publishes purely in-process with no durable mechanism, document the **unprotected crash window** explicitly.

### External email idempotency differs from a unique queue row

~~~text
Attempt 1: send(key = "order-confirmation:" + orderId)
           provider actually sends, HTTP response lost
Attempt 2: send(same key)
           provider returns existing receipt if supported
Local worker: marks SENT once
~~~

If the provider does not support idempotency keys, add reconciliation/provider receipts or evaluate tolerance for duplicate external effects. **Never claim a unique DB job row prevents sending two emails.**

When emails are mandatory obligations that must survive crashes, you need a transactional outbox/work queue, retries, and clear operations. **If these failure windows are not yet protected, pausing cutover may be a better architectural choice than rushing into events.**

## 9. Architecture tests and CI gates: block bad dependencies and business regressions

An integration test observing `QUEUED` still **does not prove** the producer stopped calling `NotificationGateway`. Both the direct path and event path might run simultaneously, causing duplicate emails undetected by DB-only tests. Hence, **dependency verification** and **behavioral verification** must stay independent.

### `ApplicationModules.verify()` checks module architecture

**`src/test/java/com/example/shop/ModuleArchitectureTest.java`**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void boundaries_are_valid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches dependency cycles, access outside public module APIs, and declared `allowedDependencies` violations. **However**, `orders → notifications` via a public API can remain legal under default settings, so it is **not enough** to prove the direct call was removed.

### ArchUnit guards the specific goal of this refactoring

**`src/test/java/com/example/shop/NoDirectNotificationDependencyTest.java`**

~~~java
package com.example.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import org.junit.jupiter.api.Test;
import com.tngtech.archunit.core.importer.ClassFileImporter;

class NoDirectNotificationDependencyTest {

    @Test
    void orders_does_not_depend_on_notifications() {
        var code = new ClassFileImporter()
                .importPackages("com.example.shop");

        noClasses()
                .that()
                .resideInAPackage("com.example.shop.orders..")
                .should()
                .dependOnClassesThat()
                .resideInAPackage("com.example.shop.notifications..")
                .check(code);
    }
}
~~~

Requires the ArchUnit test dependency. The rule blocks **static Java bytecode dependencies** from producer to consumer after cutover; reflection or string-based lookups may evade it. Therefore, producer contract and cross-module integration tests remain essential.

Prior to cutover, this rule may stay red due to legacy direct dependencies. Promote it to a mandatory merge gate once migration removes the dependency—never leave an intentionally red test permanently disabled.

### Assertion-specific CI quality gates

| Gate | Must prove | Errors caught |
| --- | --- | --- |
| Legacy characterization | Old contract understood and changes approved | Unintended response/rollback shifts |
| Business acceptance | Eventual notification is accepted semantics | Moving strict preconditions to async |
| `ApplicationModules.verify()` | Valid module boundaries and zero cycles | `internal` access, dependency cycles |
| ArchUnit `orders !→ notifications` | Producer has no direct static dependency | Reintroducing gateway calls |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer emits right event ID/type | Dropped publish or wrong payload |
| Cross-module `@SpringBootTest` | T1 commit → T2 `QUEUED` visible | Unregistered listener, T2 rollback |
| Rollback phase test | T1 rollback creates no post-commit work item | Ghost queues |
| Writer idempotency | Duplicates never create a second job or reset `SENT` | Broken conflict policy |
| Registry/recovery | Incomplete publications recover per adapter contract | Lost publications |
| Provider contract | Retries never duplicate external effects | Duplicate emails when responses drop |
| Critical E2E | Callers see accepted order and accurate status | API still promising immediate `SENT` |

### Negative controls that must turn the right test red

- Delete `events.publishEvent` → producer publication test turns red.
- Publish `OrderPlaced` with a different UUID → payload assertion turns red.
- Remove `@ApplicationModuleListener` → producer test stays green while cross-module `QUEUED` test turns red.
- Import `notifications.NotificationQueries` in `orders` → ArchUnit turns red.
- Remove `ON CONFLICT` / unique constraint → writer replay test turns red or fails with duplicate errors/rows.
- Put an outer `@Transactional` wrongly on happy-path integration → test hits false timeout; fix the fixture rather than increasing wait times.
- Catch and swallow exceptions in listener → registry/recovery test must expose broken completed/pending semantics.

Perform mutations on a practice branch and revert afterward; never commit intentionally failing tests to the main pipeline.

### Post-cutover observability

The metrics below are **custom-implemented recommendations**, not Spring Modulith defaults:

~~~text
orders_accepted_total
notification_jobs_queued_total
notification_jobs_sent_total
notification_jobs_failed_total
notification_oldest_queued_age_seconds
notification_delivery_attempts_total
event_publications_incomplete_total    (if provided by adapter)
provider_duplicate_effects_total      (if measurable)
~~~

Monitor the **age** of jobs/publications rather than counts alone, since producers can keep accepting orders while consumer backlogs grow. Measure p95/p99 order acceptance latency before/after refactoring if removing external latency from the critical path is a goal; never claim better performance without measurements.

### Time budgets after changing the contract

- **Order acceptance deadline:** T1 commit, not email `SENT`.
- **Notification `QUEUED` deadline:** eventual propagation from T1 to T2, Awaitility-bounded.
- **Notification `SENT` deadline:** separate SLO for external workflows if required by business.
- **Registry recovery:** dedicated storage/restart reliability tests, never unbounded waits.
- **CI job timeout:** outer safety guard, never a substitute for completion oracles.

Never force unit/module tests to sit through long production backoffs. Use fake clocks/delays for retry policies, integration tests with state queries, and targeted recovery suites.

## 10. Practice tasks, review questions, and event migration checklist

### Evidence-driven practice tasks

**Task A — When NOT to switch to async.** Pick a rule like inventory reservation. Write a test proving reservation failure prevents a committed order. Explain why switching to async `InventoryReservationRequested` would let the API accept orders without proof.

**Task B — Characterize legacy.** Make `NotificationGateway.sendConfirmation` throw an exception; unit test observes caller, integration test verifies real DB rollback. Mock/unit tests alone cannot prove transaction rollback.

**Task C — Refactor producer.** Remove the direct notification call and publish `new OrderPlaced(id)`; never run both. Run `OrderPublicationTest` and verify invalid inputs do not publish.

**Task D — Post-commit consumer.** Use `@ApplicationModuleListener` to create `notification_jobs`. PostgreSQL Testcontainers integration must await `NotificationState.QUEUED`, not assert email `SENT`.

**Task E — Rollback after publish.** Open T1 via `TransactionTemplate`, publish, then call `setRollbackOnly()`; verify committed rows absent, `AFTER_ROLLBACK` probe, and bounded absence. Explain why a negative snapshot does not prove "never."

**Task F — Duplicate/replay.** Call `queueIfAbsent(id)` twice and assert one row; mark `SENT` then enqueue again and assert state stays unchanged. Extend with real listener replay and await completion evidence.

**Task G — Crash window.** Inject T2 failure after T1 commit. On a real persistent registry adapter, inspect incomplete publications, resubmit via the compatible version's API, and await `QUEUED`. Never invent APIs or delete pending records before reading them.

**Task H — Remove dependency.** Run `ApplicationModules.verify()` and ArchUnit `orders !→ notifications`. Re-add an import of `NotificationGateway` in producer and verify ArchUnit turns red.

**Task I — Publish new contract.** Write an HTTP/API integration test proving `place` returns after the order is accepted **without** assuming email `SENT`. Design a public notification status query if UX needs progress tracking.

### Self-assessment questions

1. Why is "reducing coupling" insufficient justification to turn every direct call into an event?
2. Is calling a public API between two Spring Modulith modules always wrong?
3. How does a fact (`OrderPlaced`) differ from a command (`SendConfirmationEmail`)?
4. Does `publishEvent` inside T1 mean T1 has committed?
5. Why can `@Async @EventListener` run before commit?
6. Which timing issue does `@ApplicationModuleListener` solve, and which durability guarantee does it still leave open?
7. Why is `QUEUED` different from `SENT`?
8. How does a unique DB work item differ from external provider idempotency?
9. Why does running direct + event paths together during cutover easily double side effects?
10. Does `PublishedEvents` prove T2 commit or recovery?
11. Why do rollback tests require real transactions?
12. Why can `ApplicationModules.verify()` pass while a direct call still exists?
13. What extra goal can ArchUnit enforce?
14. What is the risk of publishing strictly in-memory if a crash happens right after T1?
15. When is **not** converting to an event the better architectural decision?

### Checklist before completing migration

- [ ] Characterization tests record legacy success/failure semantics.
- [ ] Business accepts eventual notifications; API contract does not change silently.
- [ ] Preconditions needing immediate results still use synchronous commands/confirmation workflows.
- [ ] Events are named as facts inside the owner module's public API.
- [ ] Event payloads contain no JPA entities/internal types or unnecessary PII.
- [ ] Producer publishes inside real T1 via a Spring transaction proxy.
- [ ] Direct notification call removed; never running two side-effect paths simultaneously.
- [ ] Consumer uses post-commit semantics without reading uncommitted source state.
- [ ] `QUEUED` work items commit in short T2 transactions without holding locks across provider backoffs.
- [ ] Public `NotificationQueries` acts as an outcome oracle.
- [ ] `@ApplicationModuleTest` + `PublishedEvents` verify event ID and type.
- [ ] Cross-module PostgreSQL IT verifies T1 commit → T2 `QUEUED`.
- [ ] Post-publish rollback has phase/DB evidence, not just a negative snapshot.
- [ ] Unique keys/upserts guard against duplicate queue writes.
- [ ] Replay does not reset `SENT` back to `QUEUED`.
- [ ] Provider has idempotency/reconciliation when retries occur.
- [ ] Registry/outbox evaluated against crash/durability requirements.
- [ ] Reliability tests match actual adapters/versions without fabricating exactly-once guarantees.
- [ ] Schema migrations and rolling deployments follow an expand/cutover/retire plan.
- [ ] Fixtures are not wiped while listeners may still retry or commit late.
- [ ] `ApplicationModules.verify()` protects module boundaries.
- [ ] ArchUnit blocks `orders → notifications` when that is a migration goal.
- [ ] CI enforces producer, after-commit, rollback, and replay/recovery gates.
- [ ] Backlog/lag/failed-job metrics exist with operational owners.
- [ ] Deploy rollback strategy avoids re-triggering both sending paths.
- [ ] Acceptance criteria prove the refactoring solved a real problem.

**Key takeaway:** Convert a direct call into an application event only when there is a **clear justification around completion timing, failure isolation, or fan-out** and the business truly permits an eventual outcome. For `orders → notifications`, `OrderPlaced` is published in T1, `@ApplicationModuleListener` writes `QUEUED` after commit in T2, and a worker sends emails independently. Verify with `@ApplicationModuleTest`, `PublishedEvents`, PostgreSQL integration, rollback/replay/idempotency tests, `ApplicationModules.verify()`, and ArchUnit. **Events do not bring durability or exactly-once semantics for free**; consider refactoring complete only once failure windows and post-cutover operations are under control.




