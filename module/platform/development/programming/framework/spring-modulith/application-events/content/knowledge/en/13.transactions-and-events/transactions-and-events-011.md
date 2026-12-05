# Transactional Consistency When Communicating with Application Events in Spring Modulith

## 1. Why Must Transactions and Events Be Designed Together?

In a Spring Modulith application, the `orders` module may save an order and publish `OrderPlaced` so the `inventory` module reserves stock and the `billing` module handles payment. Using application events reduces source-code coupling, yet raises crucial questions: **what happens if the order rolls back, a listener fails, or the application shuts down right after committing?**

**Transactional consistency** means data and business reactions must not end up in states violating committed invariants. Inside a local transaction, atomicity ensures all changes within that transaction **commit together or roll back together**. However, an event processed after commit can execute inside **another transaction**, so it is no longer part of the publisher's atomic unit.

Sample invariants:

- An uncommitted order **must not** cause inventory to reserve stock permanently.
- A committed event whose listener fails temporarily **must not be lost** if business rules demand reliable processing.
- Replaying the same event must not reserve stock twice or create two payment requests.
- An order may remain in `PENDING_RESERVATION` for a period, yet it must not prematurely declare itself `CONFIRMED` before confirmation conditions are met.

This topic sits in the `SPRING_MODULITH_APPLICATION_EVENTS` track: using clear publishers, listeners, and module boundaries, combined with post-commit handling, the **Event Publication Registry**, retries, testing, and observability to sustain reliable event delivery.

> **Key point:** `publishEvent(...)` describes an *event publication* operation; it **does not inherently mean** "wait for commit," "persist the event durably," or "guarantee the listener processes strictly once."

## 2. Distinguishing Consistency Within One Transaction vs. Across Multiple Transactions

A modular monolith application can share one database and one transaction manager. Technically, multiple operations in different packages can join the **same transaction** when called synchronously under matching Spring configuration. Yet that does not imply every module **should** share each other's transactions or repositories.

| Model | Atomic unit | Benefits | Trade-offs |
| --- | --- | --- | --- |
| Synchronous API, same database transaction | One transaction spans enlisted operations | Can commit/roll back together | Runtime coupling, prolonged transactions, and eroded ownership |
| Synchronous `@EventListener` in publisher transaction | Usually runs right at publish; can join active transaction | Immediate reaction; exceptions can affect publisher | Listener slows down publisher; no post-commit guarantee by itself |
| `@TransactionalEventListener(AFTER_COMMIT)` | Publisher already committed; subsequent handling cannot roll back publisher | Does not react to rolled-back publisher data | Needs independent write transaction, failure tracking, and retries |
| `@ApplicationModuleListener` | Cross-module post-commit processing, typically async in its own transaction | Separates execution lifecycles, aligns with module boundaries | **Eventual consistency**, introduces latency, requires idempotency/recovery |

**Strong consistency** and **eventual consistency** are not absolute good/bad labels. For steps that must decide before returning a response, synchronous APIs can make sense. For automatic reactions after source business logic has succeeded, post-commit events and compensating actions usually fit better.

In every case, distinguish:

1. **Publisher transaction:** determines whether the business event actually occurred.
2. **Consumer transaction:** where the listener updates its own business state.
3. **Publication state:** record tracking whether the event was delivered/processed, if a registry mechanism is present.
4. **External non-database side effects:** sending HTTP calls, emails, or broker messages; these do not automatically join database transactions.

## 3. Publish Time and Processing Time: A Timeline

Suppose `OrderService.placeOrder` uses `@Transactional`:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders Service
    participant DB as Orders DB
    participant E as Event Publisher
    participant L as Inventory Listener
    C->>O: placeOrder()
    O->>DB: INSERT/UPDATE order (transaction open)
    O->>E: publishEvent(OrderPlaced)
    Note over E,L: Event published, transaction not guaranteed committed yet
    O->>DB: Commit or rollback
    alt Commit succeeds, AFTER_COMMIT listener
        E-->>L: Deliver OrderPlaced
        L->>L: Start separate processing
    else Rollback
        Note over L: AFTER_COMMIT does not execute
    end
```

This diagram illustrates only a listener bound to the `AFTER_COMMIT` phase. A regular `@EventListener` may have already executed **right at the `publishEvent` step**, before the transaction completes.

Timestamps to keep distinct:

- `occurredAt` placed on the payload by the publisher usually reflects when the business event was determined, **not necessarily** commit time.
- `publishedAt` (if recorded) is when the application called `publishEvent(...)`.
- The transaction succeeds only when commit completes; at the moment publish is called, exceptions or rollbacks can still occur.
- `processedAt` is when the consumer processes it; this can be much later due to async dispatch, failures, or retries.

Attaching a timestamp does not prove an event committed, nor do timestamps guarantee listener completion order.

## 4. Publisher: Creating Events Inside a Clearly Bounded Transaction

Example immutable event record exposed as the API of `orders`:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

The publisher creates the event **after establishing the business fact**, while still inside the data-writing transaction:

```java
// Excerpt from orders.internal.OrderService
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = orderRepository.save(Order.from(command));

    OrderPlaced event = new OrderPlaced(
        UUID.randomUUID(),
        order.getId(),
        clock.instant()
    );

    publisher.publishEvent(event);
    return order.getId();
}
```

Here `publisher` is `ApplicationEventPublisher` and `clock` is `java.time.Clock`; `Order`, repository, and command are internal example types. The snippet focuses on transaction scope rather than forming a standalone compilable service.

**What `@Transactional` guarantees:** when invoked through an appropriate Spring proxy with a configured transaction manager, data writes join the method's transaction. **What is not guaranteed by this snippet alone:** that all listeners finished, that the event was durably persisted, or that retries happen if the app stops abruptly.

Avoid emitting events containing `OrderEntity` or mutable collections. Post-commit listeners may run when entities are detached or data has changed; a record holding IDs/immutable snapshots keeps modules consuming only the published contract.

### 4.1. Beware Self-Invocation and Actual Transactions

`@Transactional` is applied via proxies in standard Spring setups. If a method calls `this.placeOrder(...)` inside the same bean, that call can bypass the proxy and the expected transaction **is not opened per the annotation**. Tests should prove the event was actually published inside a transaction rather than trusting the mere presence of an annotation on a method.

Some transaction behavior also depends on the database, connection, and transaction manager. Never assume HTTP calls, emails, or broker sends join the database transaction just because the code sits inside a `@Transactional` method.

## 5. Why Can Synchronous Listeners Alter Publisher Outcomes?

A standard `@EventListener` receives the payload directly and runs synchronously with the default multicaster:

```java
@Component
class ImmediateOrderListener {

    @EventListener
    void on(OrderPlaced event) {
        // Called when Spring dispatches the event;
        // no guarantee the publisher transaction has committed.
        doSomeWork(event.orderId());
    }
}
```

If a synchronous listener throws an unhandled unchecked exception, the error can propagate back out of `publishEvent(...)`, marking the publisher transaction for rollback under applicable rollback rules. This can be **used intentionally** when workflows must succeed or fail together, yet it also couples the publisher and listener.

A notable failure mode:

```text
1. orders starts transaction T1.
2. orders saves order and publishes OrderPlaced.
3. Synchronous @EventListener sends HTTP request or email.
4. Afterward T1 rolls back due to a business or DB error.
5. External service already received the request or customer received the email,
   even though the order never committed.
```

**Never perform non-rollbackable side effects inside synchronous listeners participating in the publisher transaction**, unless the system has explicit compensation and accepts that risk. In particular, "successfully sent email" cannot be rolled back by a SQL transaction.

### 5.1. `BEFORE_COMMIT` Is Not `AFTER_COMMIT`

`@TransactionalEventListener` supports these phases:

| Phase | When does the listener run? | Notes |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before transaction commits | Errors can affect commit; does not guarantee commit will succeed |
| `AFTER_COMMIT` | After successful commit | Publisher already committed; consumer errors cannot roll back that result |
| `AFTER_ROLLBACK` | After transaction rolls back | Suitable for intentional cleanup/failure recording, not success event paths |
| `AFTER_COMPLETION` | After transaction finishes, whether commit or rollback | Must distinguish outcome if business logic cares |

`AFTER_COMMIT` is the default phase of `@TransactionalEventListener`. When no transaction is active, such listeners **do not run by default**, unless `fallbackExecution = true` is configured. Hence you must ensure the publisher genuinely executes inside a transaction.

## 6. `@TransactionalEventListener`: After Commit, Which Transaction Writes Data?

One way to implement a post-commit listener in Spring Framework:

```java
// inventory/internal/InventoryOrderEvents.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class InventoryOrderEvents {

    private final StockReservationService stock;

    InventoryOrderEvents(StockReservationService stock) {
        this.stock = stock;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        stock.reserveOnce(event.eventId(), event.orderId());
    }
}
```

If `stock.reserveOnce(...)` must write to the database, place the write transaction on a **separate Spring-managed service**:

```java
// inventory/internal/StockReservationService.java (excerpt)
package com.example.shop.inventory.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class StockReservationService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserveOnce(UUID eventId, UUID orderId) {
        // Check/record deduplication marker and adjust inventory.
        // Both must be consistent inside this write transaction.
    }
}
```

Why be careful? During `AFTER_COMMIT` callbacks, the original transaction has committed yet some transaction resources may **remain bound to the thread**. Spring warns that post-commit resource access may still join the old transaction without additional changes **committing as expected**. Using `REQUIRES_NEW` for independent write actions is a clear design pattern.

Placing `@Transactional(REQUIRES_NEW)` on **another bean called through a Spring proxy** lets standard proxy advice apply. If a listener calls `this.reserveOnce(...)` inside the same class, self-invocation easily bypasses the proxy and fails to start a new transaction.

**Do not confuse:** `AFTER_COMMIT` does not guarantee the listener runs on another thread; `@TransactionalEventListener` by itself does not enable `@Async`. A synchronous post-commit listener can still add to the publisher's response latency while finalizing the transaction.

### 6.1. Fallback Execution Can Alter Invariants

Some projects use:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
void on(OrderPlaced event) { /* ... */ }
```

With `fallbackExecution = true`, if publishing happens **outside a transaction**, the listener can still run as a fallback—not "after a non-existent commit." This requires deliberate thought: if the invariant is "react only to committed orders," keep the default behavior and verify that the publisher always emits inside a valid transaction.

## 7. `@ApplicationModuleListener`: Cross-Module Pattern in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` to simplify receiving events across modules, combining **a transaction-bound listener**, **asynchronous execution**, and a **separate transaction** with fitting semantics. Example:

```java
// inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final StockReservationService stock;

    OrderPlacedListener(StockReservationService stock) {
        this.stock = stock;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        stock.reserveOnce(event.eventId(), event.orderId());
    }
}
```

This is an **alternative** to the `@TransactionalEventListener` in section 6, not an additional listener performing the same stock reservation. Registering both causes the same event to trigger two side effects unless deduplication is enforced.

With `@ApplicationModuleListener`, the listener's new transaction is built into the annotation's intent. If the invoked inner service also specifies `REQUIRES_NEW` like section 6, it opens yet another transaction—**unnecessary** in typical scenarios. In real applications, choose **one clear transaction boundary**: either let Modulith's listener manage the transaction and have inventory operations join the current transaction, or explicitly design transactions at the service layer as needed. Do not stack annotations blindly without understanding propagation.

### 7.1. Event Contracts Must Reside on the Module API

If `OrderPlaced` lives in `orders.events`, expose a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

The `inventory` module restricts its dependencies:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

Thus `inventory` can import `OrderPlaced` without seeing `orders.internal.OrderRepository`. `ApplicationModules.of(ShopApplication.class).verify()` verifies dependency boundaries, while post-commit reliability requires dedicated tests and event infrastructure.

### 7.2. Transactional Listeners Do Not Equal Synchronous Calls from the Publisher

An `@ApplicationModuleListener` can fail **after the order placement API already returned success**. An HTTP `201 Created` response reflects only the publisher's order-placement contract, not necessarily that inventory and billing finished.

If the API must report "order fully confirmed," model explicit states such as `PENDING`, `CONFIRMED`, `REJECTED` alongside a progress-tracking mechanism. Never emit an event and assume all async listeners completed before returning.

## 8. Failure Windows Between Commit and Event Processing

Consider two independent questions:

1. **Did the publisher commit its data?**
2. **Did the consumer finish its work?**

Between those two milestones, network errors, database faults, shutdowns, or process crashes can occur. If you use only **in-memory** application events, pending notifications can vanish when a process stops. That is why cross-module communication needing reliability adds a publication persistence mechanism.

### 8.1. What Does the Event Publication Registry Do?

Spring Modulith provides the **Event Publication Registry**, which records publications targeting supported transactional event listeners, tracks completed and incomplete publications, and provides a foundation for reprocessing.

When configured with a supported publication store and properly integrated transactions, publications can be persisted **inside the publisher's business transaction**, preventing source data from committing with zero record of events needing delivery. Exact guarantees depend on storage type, Spring Modulith version, and application configuration; do not assume every repository type or every listener shares identical semantics.

```mermaid
sequenceDiagram
    participant O as Orders Service
    participant DB as Orders Transaction
    participant R as Publication Registry
    participant I as Inventory Listener
    O->>DB: Write order
    O->>R: Record publication for eligible listener
    Note over DB,R: Assumes registry write joins source transaction
    alt Publisher rolls back
        DB-->>O: Rollback
        Note over R: In-transaction publication also rolls back
    else Publisher commits
        DB-->>O: Commit
        R-->>I: Dispatch after commit
        alt Listener succeeds
            I-->>R: Record completion
        else Listener fails
            Note over R,I: Publication remains incomplete
        end
    end
```

**The registry is not a business state machine.** It knows which publications must be delivered to which listeners and whether they completed; it does not know whether an order has enough stock, whether payment was valid, or whether an expired order should be cancelled.

### 8.2. Registry Does Not Mean Preconfigured Automatic Retries

**Detecting**, **scheduling**, **triggering republication**, or **recovering after restart** depends on APIs, versions, and chosen operational settings. Never assume that merely adding the registry dependency or `@ApplicationModuleListener` makes every publication retry according to your desired policy.

Operationally, decide:

- Which publication store is used, and does it survive restarts?
- Does writing publications share the source business transaction?
- How are incomplete publications scanned and replayed?
- When a listener fails permanently, who intervenes and what are the retry limits?
- Are incomplete publication counts, ages, and retry counts monitored?

In design, treat `eventId` in the payload as the **application-assigned business event ID**, not automatically identical to Spring Modulith's internal publication record ID.

## 9. Matrix of Common Failure Scenarios

| Scenario | Publisher data | Post-commit listener | Consistency safeguard |
| --- | --- | --- | --- |
| Publisher throws before commit | Rolls back if transaction configured properly | Does not run for `AFTER_COMMIT` | Test rollbacks; avoid pre-commit side effects |
| Publisher commits yet JVM stops before listener starts | Committed | May not have run | Requires durable publication storage and configured recovery path |
| Listener starts then fails before committing its own TX | Committed | Listener transaction rolls back | Publication stays incomplete; retry with idempotency |
| Listener commits yet recording completion fails | Committed | Business effect may have occurred | Reprocessing can duplicate; business deduplication mandatory |
| Publisher calls `publishEvent` outside a transaction | No matching transaction | Default `@TransactionalEventListener` skips | Enforce publishing in a transaction or deliberately choose fallback |
| Consumer reads fresh DB state instead of event snapshot | Committed | Sees state that may have changed further | Choose payload snapshot/contract matching business semantics |
| Consumer sends email/broker then consumer DB rolls back | Publisher committed | External side effect may have happened | Use outbox/relay, idempotency, or compensation |

When a listener **commits yet publication completion is not recorded**, a retry can occur even though business data already changed. This is the classic counterexample to "using transactions yields exactly-once processing": **there are multiple transactions with distinct commit points**.

## 10. Idempotency: Prerequisite So Retries Do Not Corrupt Data

**Idempotency** means repeatedly processing the same valid request produces no extra side effects beyond the desired outcome. For event processing, it is not just checking whether the listener saw `eventId` before; it also prevents **duplicate business actions**.

Example where `inventory` receives `OrderPlaced(eventId=E1, orderId=O1)`:

```text
First time: E1, O1 → stock reserved successfully, marked processed.
Retry:      E1, O1 → already processed, no additional stock reserved.
New event for same O1: E2, O1 → enforce rule
                                "each order may reserve stock at most once".
```

Two complementary layers of protection:

| Layer | Key data | Goal |
| --- | --- | --- |
| Publication/event deduplication | `(consumerName, eventId)` | Never redo the exact same processed event |
| Business invariant | `orderId` or `(orderId, reservationAttemptId)` | Never create multiple invalid reservations |

Illustrative storage design:

```sql
-- Example PostgreSQL syntax.
CREATE TABLE inventory_consumed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    reserved_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

When processing an event, the listener should record deduplication and update inventory state **in the same transaction**:

```java
// In-transaction processing model in inventory (sketch).
@Transactional
public void reserveOnce(UUID eventId, UUID orderId) {
    // INSERT with unique constraint; returns false if event already handled.
    if (!consumedEvents.insertIfAbsent("order-placed", eventId, orderId)) {
        return;
    }

    // Unique key on orderId and business logic prevent double reservation.
    reservations.reserveForOrderIfAbsent(orderId);
}
```

`consumedEvents` and `reservations` are two repositories **implemented by the inventory module**. `insertIfAbsent` must guarantee atomicity via the database/unique constraint or appropriate concurrency strategy; an `if (exists) insert` pattern is unsafe when two consumers run concurrently.

Both recording deduplication and creating the reservation must commit/roll back together; otherwise you get bugs like "marked processed without reserving stock" or "reserved stock yet retries fail to detect it."

### 10.1. Idempotency Does Not Always Mean Ignoring Every Event for the Same `orderId`

If business rules allow releasing stock and reserving again in a **new attempt**, you cannot reject all future events using `orderId` alone. In that case, include `reservationAttemptId`, `aggregateVersion`, or an appropriate business key. Correctness depends on **event semantics**, not just a single ID formula.

## 11. Eventual Consistency and Multi-Step Workflows

When `orders`, `inventory`, and `billing` execute in separate transactions, no single simple rollback can automatically undo **every** committed change across modules. An order workflow should have explicit states and transitions:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Stock reserved and payment conditions satisfied
    PENDING --> REJECTED: Business conditions not met
    PENDING --> EXPIRED: Wait timeout exceeded
    CONFIRMED --> CANCEL_REQUESTED: Valid cancellation requested
    REJECTED --> [*]
    EXPIRED --> [*]
```

This diagram illustrates one domain; real applications may use `PAYMENT_PENDING`, `INVENTORY_PENDING`, or finer-grained states. Crucially, the API must not promise `CONFIRMED` if cross-module listeners have merely **been scheduled**.

When one branch succeeds while another fails, the application may need **compensating actions**:

- Inventory reserved stock yet payment was declined → emit request to release the reservation.
- Payment was authorized yet inventory is out of stock → emit request to void authorization or refund depending on stage.
- Shipping listener receives `OrderConfirmed` too late after cancellation → check current state/rules before executing irreversible actions.

Compensating actions are **new business operations**, not rolling back old transactions in time. They need their own events/contracts, processing states, retry limits, and idempotency.

### 11.1. Do Not Confuse "Enough Events" with "Business Conditions Met"

A fan-in coordinator module might wait for `InventoryReserved` and `PaymentAuthorized` for the same `orderId`. Yet if the authorization can expire or the order was cancelled, merely counting two events is insufficient to confirm the order. The coordinator's state record must update atomically and verify current conditions before emitting the aggregate confirmation event.

An event-driven system can be **eventually consistent** and still be **business-incorrect** if it fails to manage state, deadlines, and late signals.

## 12. Dual Writes When Sending Events Outside the Application

Spring application events generally serve **in-application** communication. When you also need to push integration events to Kafka, RabbitMQ, or HTTP endpoints, the publisher's database transaction **does not automatically** commit atomically with external systems.

A problematic implementation:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    orderRepository.save(Order.from(command));
    kafkaProducer.send("orders.created", /* payload */);
}
```

At least two failure windows exist:

1. The broker receives the message yet the publisher's database transaction rolls back: external consumers see an order that never existed.
2. The database commit succeeds yet sending the message fails or the app crashes: the order exists while external consumers are never notified.

Placing `kafkaProducer.send(...)` inside a `@Transactional` method **does not turn two infrastructures into one atomic distributed transaction**.

### 12.1. Transactional Outbox

One solution is a **transactional outbox**: persist business changes and a message/outbox record **in the same database transaction**; after commit, a relay reads the outbox and sends to the broker:

```mermaid
flowchart LR
    O["OrderService"] -->|"Same DB transaction"| D[("Orders data")]
    O -->|"Same DB transaction"| X[("Outbox row")]
    X -->|"After commit: relay"| R["Outbox relay"]
    R --> B["Broker"]
    B --> C["External consumer"]
```

This pattern reduces message loss after commit, yet the relay can still send duplicates if the broker accepts a message before the relay records completion. External consumers need deduplication/idempotency, and the outbox needs backlog monitoring.

### 12.2. Spring Modulith Externalization and Registry

Spring Modulith offers event externalization capabilities when integrated with supported infrastructure. They can help structure turning internal events into integration events and track publications per configuration. Understand the **Spring Modulith version, storage type, transport, routing, serialization, broker acknowledgements, and publication recovery** before claiming durability and delivery semantics.

A custom outbox, publication registry/externalization mechanisms, and CDC solutions are all viable options depending on constraints. Never equate an asynchronous broker call with an event having been durably persisted and delivered.

## 13. Observability: Measuring Where State Gets Stuck

In a multi-transaction system, logging `"event published"` is insufficient. Observe publisher, registry, and consumer alike:

| Metric or field | Meaning |
| --- | --- |
| `eventId`, `orderId`, event type | Correlate logs for the same event and business object |
| Event creation and commit timestamps | Distinguish event creation from source transaction outcome |
| Incomplete publication count | Detect listeners with pending or failing work |
| Oldest incomplete publication age | Alert on abnormal delays and stuck backlogs |
| Retry count, error category | Separate transient connectivity errors from payload/business errors |
| Skipped duplicate event count | Verify idempotency works and gauge replay volume |
| Overdue `PENDING` business states | Detect workflows failing to converge as expected |
| Latency from publisher commit to consumer completion | Evaluate user experience and operational SLOs |

Micrometer metrics, structured logging, and tracing support observability. Avoid logging tokens, unnecessary personal data, or raw JPA entities. Business correlation IDs can stay stable across retries, while per-execution trace IDs may vary.

**An "eventually consistent" workflow needs operational bounds:** what counts as too slow, which publications trigger alerts, and who owns resolving unrecoverable cases.

## 14. Testing Consistency Across Every Boundary

No single test proves entire system reliability. Separate **transaction semantics**, **publication reliability**, **consumer correctness**, and **end-to-end business workflows**.

### 14.1. Testing Commit and Rollback of Transactional Listeners

To verify `@TransactionalEventListener(AFTER_COMMIT)`, run one transaction that **actually commits** and one that explicitly rolls back. The JUnit example below assumes a Spring Boot application with a configured `PlatformTransactionManager`. It uses a dedicated test event so other business listeners are not triggered:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest(classes = ShopApplication.class)
@Import(AfterCommitIT.ProbeConfiguration.class)
class AfterCommitIT {

    @Autowired PlatformTransactionManager transactionManager;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired Probe probe;

    record ProbeEvent(UUID id) {}

    static class Probe {
        private final AtomicInteger calls = new AtomicInteger();

        @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
        public void on(ProbeEvent event) {
            calls.incrementAndGet();
        }

        void reset() {
            calls.set(0);
        }

        int count() {
            return calls.get();
        }
    }

    @TestConfiguration
    static class ProbeConfiguration {
        @Bean Probe probe() {
            return new Probe();
        }
    }

    @BeforeEach
    void resetProbe() {
        probe.reset();
    }

    @Test
    void runsAfterCommit() {
        var tx = new TransactionTemplate(transactionManager);
        tx.executeWithoutResult(status ->
            publisher.publishEvent(new ProbeEvent(UUID.randomUUID()))
        );

        assertEquals(1, probe.count());
    }

    @Test
    void doesNotRunAfterRollback() {
        var tx = new TransactionTemplate(transactionManager);
        tx.executeWithoutResult(status -> {
            publisher.publishEvent(new ProbeEvent(UUID.randomUUID()));
            status.setRollbackOnly();
        });

        assertEquals(0, probe.count());
    }
}
```

Here `Probe` is not asynchronous; Spring Framework's `AFTER_COMMIT` callback fires during standard transaction completion. Thus the test can inspect the call count immediately after `TransactionTemplate`. If adding `@Async` or using `@ApplicationModuleListener`, use a **condition-waiting mechanism** for async assertions rather than the synchronous assertion above.

**Important:** do not wrap an entire test method in a default-rolling-back `@Transactional` and expect to verify `AFTER_COMMIT`. Control commits/rollbacks using `TransactionTemplate`, `TestTransaction`, or transaction management suited to your infrastructure. Examples must live in a project with appropriate Spring Boot test/transaction dependencies and configuration.

### 14.2. Essential Integration Test Matrix

| Scenario | Verification expectation |
| --- | --- |
| `orders` commits successfully | Order persisted; `AFTER_COMMIT` listener runs per configuration |
| `orders` rolls back before commit | No `AFTER_COMMIT` listener side effects; shared-TX publication does not commit |
| `publishEvent` outside a transaction | Transactional listener does not run unless fallback is enabled |
| Listener fails before committing its own transaction | Listener data rolls back; incomplete publication exists if registry configured |
| Listener commits, completion marking fails | Retry causes no duplicate side effects |
| Application restarts with incomplete publications | Publications detected and recovered per configured mechanism |
| Two workers concurrently receive same event | Unique constraints/locking preserve deduplication and business invariants |
| Order modified after event emission | Listener uses meaningful snapshot without relying on mutable entities |
| Late event processed after order cancellation | Consumer applies valid state/invariants without resurrecting invalid workflow |
| Broker has message yet producer lost ACK | Relay/consumer tolerates redelivery without doubling side effects |

Registry tests should use **the exact storage and production-intended configuration** whenever possible. An in-memory test proving a listener was called does not prove publications survive restarts.

### 14.3. Module Boundaries and Business Correctness

Ensure `inventory` imports only the `orders::events` contract via an architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks module dependency models; it does not verify commits/rollbacks, simulate crashes, or ensure idempotent listeners. Each layer must have tests suited to its responsibility.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`publishEvent` ran, so the order definitely committed." | Publisher may still be inside an uncommitted transaction that later rolls back |
| "`@EventListener` runs after commit by default." | Standard listeners are usually dispatched immediately at publish time |
| "`@TransactionalEventListener` always receives events." | Requires an active transaction by default; skipped when none exists |
| "`AFTER_COMMIT` lets you write to DB using the old transaction." | The old transaction already committed; a suitable new transaction is needed for durable writes |
| "`@ApplicationModuleListener` updates all modules atomically." | It supports decoupled post-commit handling, usually in a separate transaction; data becomes eventually consistent |
| "Event Publication Registry automatically retries every listener." | Registry needs appropriate storage/integration and configured recovery; scope excludes arbitrary listeners |
| "With transactions, events are processed strictly once." | Multiple commit points create retry/duplication windows; idempotency is required |
| "One database transaction can roll back emails or brokers too." | External non-DB side effects do not join local transactions automatically |
| "Eventual consistency means no need to check timeouts." | Deadlines, error/compensation states, and stuck-workflow monitoring are still required |

## 16. Transactional Consistency Design Checklist

When emitting an event for other modules to process, answer in order:

1. **Where is the source of business truth?** Identify the data-owning module and which states prove the event valid.
2. **In which transaction is the event emitted?** Verify `@Transactional` actually applies through a proxy and the right transaction manager.
3. **When must consumers react?** Synchronously before commit, after commit, or asynchronously? Never pick out of habit.
4. **In which transaction do consumers write data?** Explicitly use `REQUIRES_NEW` for writes under `AFTER_COMMIT`, or leverage `@ApplicationModuleListener`'s own transaction.
5. **What if it rolls back?** `AFTER_COMMIT` listeners must not execute side effects for uncommitted source events.
6. **What if it crashes after commit?** Consider a durable registry persisting publications inside the source transaction plus configured recovery.
7. **What if a listener retries?** Design both `eventId` deduplication and business-ID invariants within an appropriate transaction.
8. **Are there external side effects?** Consider outboxes, externalization/relays, broker acknowledgements, and consumer idempotency.
9. **How long can the workflow wait?** Define `PENDING` states, deadlines, terminal failure states, and explicit compensating actions.
10. **Is it verified?** Run tests for commits, rollbacks, listener failures, restarts, concurrency, and publication backlog operations.

### Scenario Exercise

A system has this flow:

```text
OrderService @Transactional
  -> save order O1
  -> publish OrderPlaced(E1, O1)

InventoryListener @ApplicationModuleListener
  -> reserve stock for O1
  -> commit inventory transaction
```

Analyze each scenario:

1. `OrderService`'s transaction rolls back right after publish: which listener is allowed to run, and why?
2. The order transaction committed, then the app stops before the listener starts: what mechanism is needed so work is not lost?
3. The inventory listener committed yet completion was not recorded: if `E1` is redelivered, what controls are required?
4. Stock was reserved yet payment was declined: why can't you merely roll back the order transaction, and what compensating step should be triggered?
5. The module must push `OrderPlaced` to an external broker: why isn't `kafkaProducer.send(...)` inside `@Transactional` sufficient, and how does an outbox change the failure windows?

**Remember:** With Spring Modulith, **transactional consistency** is not forcing every listener into the same transaction. It is making deliberate choices about commit boundaries, processing timing, temporarily unsynchronized data, and failure recovery. Combine immutable events, post-commit listeners, separate consumer transactions, an appropriate Event Publication Registry or outbox, idempotency, testing, and observability to coordinate modules without sacrificing business correctness.
