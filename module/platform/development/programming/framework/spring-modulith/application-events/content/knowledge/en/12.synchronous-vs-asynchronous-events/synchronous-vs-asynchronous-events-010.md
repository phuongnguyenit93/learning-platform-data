# Consistency Trade-offs Between Synchronous and Asynchronous Application Events in Spring Modulith

## 1. The architectural question: when must business outcomes be consistent?

Suppose an e-commerce system has application modules `order`, `inventory`, `billing`, and `notification`. When a customer clicks "Place Order," the system may need to:

1. Persist the order.
2. Reserve inventory quantity.
3. Create a record for invoicing.
4. Send an email or update a *read model*.

If **the order and the stock reservation must succeed or fail together**, we require a strong consistency invariant at that business boundary. Yet the email or search index can be updated **after an acceptable delay**; requiring the email to succeed before confirming the order increases latency and reduces the resilience of the main operation.

Spring Modulith helps organize these responsibilities by module, communicating through `ApplicationEventPublisher` and listeners. Choosing **synchronous vs. asynchronous** is not merely choosing which thread to use. It determines when consumers observe data, transaction scope, how failures propagate, observability, and the recovery model.

This lesson is **"Consistency Trade-offs"** in the **"Synchronous and Asynchronous"** chapter of the **SPRING_MODULITH_APPLICATION_EVENTS** learning service. Goal: pick the right inter-module communication style to **reduce coupling while protecting business boundaries**, especially when publishers, post-commit listeners, the Event Publication Registry, retries, and tests are all involved.

### 1.1. The question to ask before choosing an annotation

> "If the auxiliary step has not finished yet, is the business outcome just returned to the user **already allowed to exist**?"

- **Not allowed:** one or more steps form a mandatory invariant. You need a coordination/transaction mechanism ensuring those changes move together, or an explicit pending state rather than declaring success early.
- **Allowed:** auxiliary work can complete later; design **eventual consistency** with explicit SLAs, in-progress states, retries, idempotency, and handling for prolonged failures.

Do not equate "synchronous" with "strong" and "asynchronous" with "weak" in every circumstance. **Synchronous vs. asynchronous is an execution style**, whereas **consistency** is a promise about state and data visibility. A synchronous HTTP call to another system does not automatically create an atomic transaction across two databases.

## 2. Consistency concepts to distinguish

| Term | Practical meaning | Example |
| --- | --- | --- |
| **Atomicity** | Within a transaction, operations commit or roll back as one unit | Saving an order and decrementing stock in the same database transaction |
| **Strong consistency** (by business requirement) | At a defined point, all data needed for an invariant reflects one consistent decision | Do not confirm an order if stock cannot be reserved |
| **Eventual consistency** | States may temporarily diverge yet are expected to converge upon successful processing | Order saved, reporting projection updated a few seconds later |
| **Read-your-writes** | After writing, the caller can observe its own write at promised endpoints | API returns the newly saved order status |
| **Causal consistency** | Outcomes depending on an event respect the appropriate causal relationship | `InvoicePrepared` is created from a committed `OrderPlaced` |
| **Idempotency** | Reprocessing the same work creates no duplicate business effects | Retrying `OrderPlaced(E1)` does not reserve stock twice |
| **Durability** | Committed state and publication data survive restarts | Registry records remain after process termination |

In Java/Spring practice, "strong consistency" is often used close to **atomicity and isolation within a single database transaction**. Yet the two are not identical to **linearizability** in distributed systems. Transactions with `READ_COMMITTED`, `REPEATABLE_READ`, or `SERIALIZABLE` isolation yield different visibility guarantees; synchronous events **do not automatically raise isolation levels**.

**Single-transaction boundary** is a key condition: when two modules share a `DataSource` and transaction manager, they can participate in one database transaction. When a module makes HTTP calls, sends email, or writes to an entirely separate database, re-evaluate atomicity even if code runs on the same thread.

## 3. Three independent decision axes: dispatch, transaction, and delivery

To avoid confusion, separate three axes:

1. **Dispatch:** does the listener run immediately on the current call path (synchronous) or get handed to another executor/thread (asynchronous)?
2. **Transaction phase:** does the listener run right when the event is published, **before commit**, **after commit**, **after rollback**, or after transaction completion?
3. **Delivery reliability:** does the event live only in memory, or is there a durable publication log to detect and recover incomplete work?

| Mechanism | Typical dispatch | Relation to source transaction | Default reliability |
| --- | --- | --- | --- |
| `@EventListener` | Synchronous with default Spring multicaster | Invoked immediately at `publishEvent()`; can join source transaction | No persistent publication by default |
| `@EventListener` + `@Async` | Asynchronous | Typically does not join source transaction; may run before commit | No persistent publication by default |
| `@TransactionalEventListener` | Usually synchronous when callback fires | Defaults to `AFTER_COMMIT`; does not imply running in a new write transaction | No automatic replay guarantee |
| `@Async` + `@TransactionalEventListener` | Asynchronous after commit | Decouples processing path from source transaction | Needs publication persistence to avoid losing events |
| `@ApplicationModuleListener` | Asynchronous | Meta-annotation for post-commit listener, new transaction (`REQUIRES_NEW`) | Pairs with registry persistence for tracking/recovery |

**Note:** synchronous `@EventListener` relies on the default `ApplicationEventMulticaster` configuration. If the application configures an async multicaster or a listener adds its own `@Async` handling, you can no longer assume all `@EventListener` invocations share a thread and transaction. For critical invariants, **configure and test explicitly** instead of relying on annotation names alone.

`@ApplicationModuleListener` is the common choice for integrating modules via post-commit application events. It is a convenience annotation equivalent to configuring `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`; recoverability depends on the Event Publication Registry being configured with appropriate persistence.

## 4. Synchronous: same-transaction consistency when conditions hold

### 4.1. Processing flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as order / Publisher
    participant I as inventory / @EventListener
    participant DB as Shared Database

    C->>O: placeOrder()
    O->>DB: BEGIN TX; INSERT order
    O->>I: publish OrderPlaced -> synchronous handling
    I->>DB: UPDATE inventory_stock
    alt Sufficient stock
        I-->>O: Return normally
        O->>DB: COMMIT TX
        O-->>C: Success
    else Insufficient stock / DB error
        I--xO: Throw exception
        O->>DB: ROLLBACK TX
        O-->>C: Failure
    end
```

If the publisher opens a real transaction, the listener runs synchronously on the same call path, both modules' JDBC operations join **one transaction manager and one database resource**, and exceptions are not swallowed, then:

- Updates in `order` and `inventory` can commit or roll back together.
- The client does not receive a success response before the synchronous listener finishes.
- A listener failure can fail the source request.

This is a **conditional** guarantee, not an automatic property of every `ApplicationEventPublisher`. If the listener opens `REQUIRES_NEW`, writes to a different database, or triggers external side effects, that work is no longer atomic with the source transaction.

### 4.2. Why use a synchronous event vs. a direct API?

A synchronous `@EventListener` still keeps the publisher **from importing consumer classes**. Yet at runtime and for reliability, the publisher remains **coupled to listeners**: adding a slow or failing listener can slow down or break the request. Weigh carefully:

- For business logic that **needs an immediate result**, a public API like `InventoryManagement.reserve(...)` usually expresses the contract more clearly.
- Synchronous events can suit **multiple reactions in one transaction**, provided you understand the impact of adding new listeners.
- Never design synchronous events as a "secret RPC call" forcing the publisher to wait for an outcome without a return API. For primary decision logic, direct method calls are easier to govern.

### 4.3. Increased transaction hold time

If a source transaction stretches from 20 ms to 800 ms because of three synchronous listeners:

- Connections, row locks, and transaction resources stay held longer.
- Lock contention/deadlocks and tail latency can worsen under load.
- A newly added listener can alter the performance profile of a seemingly unrelated use case.
- If a listener makes network calls inside the transaction, a lingering network stall holds locks needlessly.

Thus "strong consistency" is not free. Keep **strictly mandatory invariants** in the transaction, rather than bundling emails, analytics, and search indexing synchronously.

## 5. Post-commit asynchronous: intentional eventual consistency

One way to shrink transaction scope is:

1. The `order` module commits source state first.
2. `@ApplicationModuleListener` receives the event **after commit** on a separate execution thread.
3. The receiving module opens a **new transaction** and updates its projection or auxiliary work.
4. A window of time exists where source data has committed while projections/consumers **have not caught up yet**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as order
    participant DB as Shared Database
    participant R as Event Publication Registry
    participant A as analytics / @ApplicationModuleListener

    C->>O: placeOrder()
    O->>DB: TX1: INSERT order
    O->>R: TX1: record publication for analytics
    O->>DB: COMMIT TX1
    O-->>C: Return orderId (order succeeded)
    Note over O,A: Consistency window: read model still stale
    R-->>A: After commit, deliver event
    A->>DB: TX2: update analytics projection
    A->>DB: COMMIT TX2
    A-->>R: Listener finishes per completion policy
```

**Benefits gained:**

- The `placeOrder` request does not wait for analytics to finish.
- The source transaction is shorter and less affected by consumer load.
- Consumers can scale and tune concurrency independently.
- A post-commit error in analytics **cannot roll back** the committed order—both a fault-isolation advantage and a constraint requiring recovery design.

**Costs paid:**

- Data across modules experiences a window of **temporary divergence**.
- Consumers can lag, fail, or receive redeliveries; duplicates and out-of-order delivery must be handled when needed.
- UI/API must represent states accurately, such as `PENDING`, `PROCESSING`, `READY`, or show live status updates.
- Convergence is not guaranteed if events are lost, consumers fail permanently, or retries/reconciliation are absent. **Eventual consistency is an operational goal backed by mechanisms**, not an automatic promise of `@Async`.

### 5.1. Asynchronous differs from safe event delivery

`@Async` only offloads work to an executor; it does not persist events to storage. If the process dies **after source commit yet before the async listener starts**, work can be lost without durable persistence.

Spring Modulith's Event Publication Registry addresses part of this window by persisting publications for tracked transactional listeners **inside the source transaction**, then marking completion when the listener succeeds. On failure, incomplete publications can be found and resubmitted per policy. The registry does not replace idempotency and does not guarantee exactly-once with external systems.

### 5.2. "After commit" does not mean "guaranteed to run"

By Spring semantics, `@TransactionalEventListener` defaults to `AFTER_COMMIT`. If the publisher has **no active transaction**, the listener is not called by default unless `fallbackExecution = true` is configured appropriately. In Spring Modulith, post-commit patterns require a genuine source transaction and properly annotated listeners.

## 6. Comparing synchronous and asynchronous decisions

| Criterion | Synchronous, same transaction | Asynchronous after commit |
| --- | --- | --- |
| State when API returns success | Updates in the **same TX** committed | Only **source** state guaranteed; downstream may still be pending |
| Listener error propagation | Can roll back source transaction if exception escapes | Cannot automatically roll back committed source transaction |
| Source lock/connection hold time | Can grow with listener work | Usually shorter |
| Consumer fault tolerance | Slow/failing consumer impacts request path | Failing consumer needs separate retries/monitoring |
| User experience | Results usually immediate, at higher wait cost | Faster response, requires in-progress states |
| Event Publication Registry | `@EventListener` is normally not tracked by the registry | Supported transactional listeners can be tracked when persistence is configured |
| Retrying the same event | Requires redesigning request/transaction and idempotency | Publication can be resubmitted; handler must be idempotent |
| State observability | Usually direct in response/result | Requires metrics, publication status, process status/read models |
| Complexity | Lean with one DB and few steps | Higher due to eventual consistency, error handling, and recovery |
| Best-fit semantics | Invariant must hold **before** success response | Auxiliary work permitted to finish **after** commit |

From this table, neither option is "universally optimal." To lower request latency, async helps while shifting complexity into **post-commit reliability and state modeling**. To enforce hard invariants, same-transaction sync is convenient while expanding transaction scope and operational coupling.

## 7. Scenario example: mandatory stock reservation, deferrable report updates

Suppose there are three different requirements:

1. **Never oversell stock:** a confirmed order must have corresponding reserved inventory.
2. **Daily revenue reports:** a delay of a few seconds is fine without invalidating the order.
3. **Confirmation email:** delivery can be delayed, yet must never be forgotten or sent twice.

A sound design is typically:

```mermaid
flowchart LR
    O["order: placeOrder<br/>TX1"] -->|"Direct API in TX1"| I["inventory.reserve<br/>same DB transaction"]
    O -->|"publish OrderPlaced"| E(("OrderPlaced"))
    E -->|"after commit / TX2"| A["analytics read model"]
    E -->|"after commit / TX3"| N["notification outbox"]
```

The `order` module calls `inventory`'s **public API** for the hard invariant. Each module can own its own tables, yet the transaction is atomic only when sharing an appropriate database resource/transaction manager. `analytics` and `notification` import only `order`'s public event; the publisher does not import either consumer's implementation.

For `notification`, the listener can write an email task into an outbox and finish, after which another worker sends the email with retries and idempotency. "Publication completed" upon **enqueueing to the outbox** does not mean the recipient's inbox has accepted the email yet.

### 7.1. Can inventory be reserved via async events?

**Yes, if you change the use case's success condition.** Instead of returning `CONFIRMED` as soon as the order is saved, the API returns `PENDING_RESERVATION`. The `inventory` module consumes the event and decides whether to reserve stock; the workflow eventually transitions the order to `CONFIRMED` or `REJECTED` via an explicit stateful process.

However, the **new business invariant** becomes "do not ship or treat as confirmed before stock is reserved." You no longer promise "the order is already confirmed in the initial response."

If `order` emits `OrderSubmitted` and `inventory` replies with `StockReserved`, avoid creating a static import cycle `inventory → order → inventory` between modules. Use a separate process manager/coordinator module depending on public events from both, or structure contracts with one-way dependencies compatible with `ApplicationModules.verify()`.

### 7.2. Distinguishing two kinds of "success"

| API/Workflow status | Meaning |
| --- | --- |
| `202 Accepted / PENDING_RESERVATION` | System accepted the request, still awaiting stock reservation |
| `CONFIRMED` | Confirmation preconditions have been satisfied |
| `REJECTED` | Request could not succeed, e.g., out of stock |
| `REPORT_PENDING` | Order may be valid while reporting projection still lags |
| `EMAIL_QUEUED` | Email entered the queue; not yet `EMAIL_DELIVERED` |

HTTP status codes are API design examples; Spring Modulith does not generate those states automatically. Domain states must be explicitly defined, persisted, and updated per product requirements.

## 8. Java example: same event, one synchronous invariant and one async projection

To illustrate two choices **with distinct purposes**, build a Spring Boot application with three modules:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderPlaced.java            public event
│   └── OrderService.java           publisher
├── inventory/
│   └── internal/
│       └── ReserveStockOnOrder.java   synchronous listener
└── analytics/
    └── internal/
        └── OrderAnalyticsListener.java asynchronous after-commit listener
```

In this example, **reserving stock is required for the order to count as successful**; `analytics` only builds a reporting projection. A synchronous event can preserve atomicity here, yet **for a hard invariant, calling `inventory`'s public API directly usually expresses the business dependency more clearly**. The synchronous listener is used here to expose the exact transaction trade-off.

### 8.1. Dependencies and application setup

Illustrative Gradle build (manage compatible Spring Boot/Spring Modulith versions via an appropriate BOM/dependency management):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.awaitility:awaitility'
}
```

With a JDBC-backed registry, in addition to these dependencies, configure `DataSource`, transaction manager, and the registry schema matching your Spring Modulith version/adapter. Schema creation/migrations are managed explicitly by the project (Flyway/Liquibase or suitable built-in support); **do not assume the starter creates all business tables automatically**.

Startup class:

```java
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

PostgreSQL DDL for the **business tables**:

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE shop_order (
    id UUID PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state VARCHAR(32) NOT NULL
);

CREATE TABLE analytics_order_projection (
    source_event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
```

This is **not** the Event Publication Registry schema. The registry has its own infrastructure table/collection, which can vary across versions. The `source_event_id` primary key on the projection is an application-created idempotency key for the consumer, not the framework's publication ID.

### 8.2. Event owned by the `order` module

File `src/main/java/com/example/shop/order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity) {}
```

Place the record in the **root package** of `order` so other modules can import it through Spring Modulith's default public API. Never pass JPA entities or repository implementations in events; receiving modules only need IDs and immutable data.

### 8.3. Publisher with source transaction

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderService(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(UUID orderId, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }

        jdbc.update("""
            INSERT INTO shop_order (id, sku, quantity, state)
            VALUES (?, ?, ?, ?)
            """, orderId, sku, quantity, "CONFIRMED");

        events.publishEvent(
                new OrderPlaced(UUID.randomUUID(), orderId, sku, quantity));

        return orderId;
    }
}
```

In this example, `CONFIRMED` commits only if the synchronous stock-reservation listener **does not throw an exception**. If the stock listener fails, the transaction rolls back the order row as well. `publishEvent` is called **before** commit, yet the post-commit async listener only receives the event once the transaction finishes successfully.

This snippet focuses on event semantics. In production, add input validation, command uniqueness/idempotency, data ownership checks, clear API transaction boundaries, and behavior when no transaction exists.

### 8.4. Inventory: synchronous `@EventListener` joining the source transaction

File `src/main/java/com/example/shop/inventory/internal/ReserveStockOnOrder.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Component
class ReserveStockOnOrder {

    private final JdbcTemplate jdbc;

    ReserveStockOnOrder(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @EventListener
    @Transactional(propagation = Propagation.MANDATORY)
    public void on(OrderPlaced event) {
        int rows = jdbc.update("""
            UPDATE inventory_stock
            SET available = available - ?
            WHERE sku = ? AND available >= ?
            """, event.quantity(), event.sku(), event.quantity());

        if (rows != 1) {
            throw new IllegalStateException(
                    "Not enough stock for " + event.sku());
        }
    }
}
```

`Propagation.MANDATORY` explicitly requires that **the listener must not start a new transaction** when no source transaction exists; it must join the active transaction. With Spring's default synchronous event multicaster, JDBC sharing the same `DataSource` joins the transaction opened by `OrderService.placeOrder()`.

The `UPDATE ... WHERE available >= ?` statement decrements stock **atomically in the database**, avoiding the race condition of `SELECT available` followed by an unchecked `UPDATE`. On insufficient stock, an unchecked exception propagates to the source transaction and rolls back the order per `@Transactional`'s default rules.

A case to avoid:

```java
@EventListener
void on(OrderPlaced event) {
    try {
        reserveStock(event);
    } catch (RuntimeException error) {
        log.warn("Could not reserve stock", error);
        // Error not rethrown => publisher may still COMMIT the order!
    }
}
```

**Architectural note:** an `OrderPlaced` event has a listener that fails order creation when stock is short. That works for illustrating semantics, yet creates **hidden behavioral coupling**. For a mandatory invariant, consider replacing this handler with an explicit `InventoryManagement.reserve(...)` API called **directly** by `order` inside the source transaction. Both require synchronous transactions if reservation is mandatory; a direct API makes "no stock, no order" unmistakable in the flow.

### 8.5. Analytics: post-commit `@ApplicationModuleListener` with its own transaction

File `src/main/java/com/example/shop/analytics/internal/OrderAnalyticsListener.java`:

```java
package com.example.shop.analytics.internal;

import com.example.shop.order.OrderPlaced;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAnalyticsListener {

    private final JdbcTemplate jdbc;

    OrderAnalyticsListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        jdbc.update("""
            INSERT INTO analytics_order_projection
                (source_event_id, order_id, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT (source_event_id) DO NOTHING
            """,
            event.eventId(),
            event.orderId(),
            OffsetDateTime.now(ZoneOffset.UTC));
    }
}
```

This listener triggers after the order transaction commits, asynchronously, in a new transaction. If projection creation fails, **the placed order and stock reservation still remain**. With a persistent registry, the analytics publication remains incomplete for policy-based recovery. If E1 is redelivered, the unique constraint on `source_event_id` prevents duplicate projection rows.

`@ApplicationModuleListener` does **not** mean the projection exists before the `placeOrder(...)` HTTP response is sent. Processing speed varies with thread scheduling, executor sizing, and database load; it may look instantaneous in tests while still being **eventually consistent**.

### 8.6. Independence of the two listeners

In this design, **both listeners receive the same `OrderPlaced` event yet follow different contracts**:

| Listener | Annotation | Runs in transaction | Failure impact on order |
| --- | --- | --- | --- |
| `ReserveStockOnOrder` | `@EventListener` + `MANDATORY` | Source transaction if sync configured properly | Can roll back the order |
| `OrderAnalyticsListener` | `@ApplicationModuleListener` | New post-commit transaction | Does not roll back the committed order |

This is not "automatic sequential orchestration of all listeners." The difference comes from **transaction phase**: the analytics listener executes only after commit, whereas the inventory listener runs right on the publish path and can fail the entire transaction. If the source transaction rolls back, the post-commit analytics listener does not run as a successful outcome.

## 9. Inconsistency windows in practice

Suppose `order` commits successfully at `t0`, while the analytics listener updates the projection at `t0 + 2s`:

```mermaid
flowchart LR
    A["t0: order COMMIT"] --> B["Window: new order,<br/>analytics projection still stale"]
    B --> C["t1: analytics TX COMMIT"]
    C --> D["Both read sources have converged<br/>for this change"]
```

During `[t0, t0 + 2s)`:

- `GET /orders/{id}` reading from `shop_order` can return the new order.
- Dashboard `GET /analytics/orders` reading from the projection may not show it yet.
- Both responses are **correct under their own contracts** if the dashboard promises eventual consistency.
- If the dashboard promises **strictly instantaneous** numbers, the design violates product expectations even though every line of code runs correctly.

**Never treat "2 seconds" as a built-in Spring Modulith SLA.** Latency depends on load, executors, failures, backlogs, retries, transactions, and data models. To establish a real SLA, measure from commit/event publication to consumer completion and account for tail latency (such as p95/p99), not averages alone.

### 9.1. Symptoms you may encounter

| Symptom | Possible cause | How to manage |
| --- | --- | --- |
| Order exists yet is absent from reports | Read model not updated yet | Sync status, stale indicator, or bounded wait |
| List shows new record while projection-backed detail misses it | Lag differences across projections | Read source for critical views or display pending state |
| Two close events processed out of order | Async scheduling, retries, concurrency | Aggregate version/sequence, optimistic locking, conditional updates |
| Consumer lags minutes due to DB errors | Backlog and failed publications | Controlled retries, alerts, and recovery |
| Event processed repeatedly after crash | Publication redelivered | Consumer idempotency |
| Users refresh endlessly unaware work is pending | API does not represent pending state | `202 Accepted`, status endpoint, polling/backoff, or notifications |
| Workflow splits updates across two steps | No transaction spanning whole workflow | Process state, compensation, and clear consistency boundaries |

### 9.2. Read-your-writes is not automatic on projections

In an async use case, if a client calls `POST /orders` and immediately calls an endpoint reading only the **analytics projection**, not seeing the new order right away is completely possible. If the product requires "users must immediately see the order they just created," have the orders screen read from the **source aggregate** or return full order details in the primary transaction's response.

Another strategy is returning `operationId`/`orderId` and exposing status:

```json
{
  "orderId": "d53c2d41-a94a-485e-a403-d1f2c794d99c",
  "orderStatus": "CONFIRMED",
  "analyticsStatus": "PENDING"
}
```

This payload is application-designed; Spring Modulith does not generate `analyticsStatus` automatically or update HTTP responses when listeners finish.

## 10. Convergence requirements: publication persistence, retries, and idempotency

Eventual consistency is trustworthy only when the system has a **guaranteed path from transient states to final states**. In Spring Modulith, the key pieces are:

1. **Reliable event source:** publisher emits events inside the source transaction.
2. **Durable publications:** Event Publication Registry with a supported JDBC/JPA/MongoDB adapter, writing one publication per eligible transactional listener inside the source transaction.
3. **Failure-aware listeners:** exceptions escape when work cannot complete so publications are not falsely marked complete.
4. **Resubmission:** scheduled or policy-driven recovery of incomplete or failed publications via the version-appropriate API.
5. **Idempotent side effects:** redeliveries do not duplicate invoices, emails, or stock deductions.
6. **Observability and operations:** SLAs, alerts, dead-letter/permanent-failure handling, and compensation paths.

```mermaid
flowchart TD
    A["TX1 commits order + publication"] --> B{"Analytics listener"}
    B -->|"Succeeds"| C["Projection commits TX2"]
    C --> D["Publication marked completed"]
    B -->|"Fails"| E["Failed/incomplete publication"]
    E --> F{"Recovery policy"}
    F -->|"Retryable"| G["Resubmit with same eventId"]
    G --> B
    F -->|"Unrecoverable"| H["Investigate, compensate / mark abandoned per version"]
```

### 10.1. The registry stores "publications per listener," not just one event

A single `OrderPlaced(E1)` can trigger multiple transactional consumers; the registry tracks **separate publications for each target listener**. If analytics succeeds while notification fails, the analytics publication can be completed while the notification publication still needs reprocessing. That is why "event published" never equals "all consumers are consistent."

Spring Modulith 2.0 defines publication lifecycle states `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED`; starting in 2.2, `ABANDONED` is added per policy. Projects on 1.x have different API/state representations; consult your exact version. `ABANDONED` does **not** mean the consumer succeeded.

### 10.2. Retrying does not mean creating a new event

```text
OrderPlaced(E1) → analytics attempt #1: fails
                → analytics attempt #2: succeeds
```

This is still **the exact same event E1** being redelivered. `eventId` must remain stable across retries. A retry attempt must never synthesize a brand-new `OrderPlaced(E2)` for the same occurrence, or event-ID deduplication breaks down.

In the example code, `analytics_order_projection.source_event_id` is the `PRIMARY KEY` with PostgreSQL `ON CONFLICT DO NOTHING`. The listener can be called again without duplicating the projection.

### 10.3. Do not treat the registry as an exactly-once guarantee

A listener may call a payment API successfully and crash before the registry records completion. When the publication is redelivered, the API can be called a second time. You must:

- Use a stable **idempotency key** with external systems when supported.
- Persist processing state by consumer + `eventId` or business key in the database.
- When sharing the same database resource, combine the marker and side effect atomically in one transaction where appropriate.
- For email/HTTP/queues, consider a **transactional outbox**, reconciliation, and integration-boundary retries.
- Never claim end-to-end exactly-once simply because `@ApplicationModuleListener` or the Event Publication Registry appears in code.

**Crucially:** the registry does not guarantee every publication is retried automatically in every project. Republish/resubmission/staleness options depend on version and configuration, and multi-instance deployments need policies preventing multiple nodes from resubmitting simultaneously, overloading, or double-processing uncontrollably.

## 11. Special pitfall: transaction phase is not thread scheduling

A frequent mistake is seeing `@Async` and thinking "definitely runs after commit." Compare:

### 11.1. `@Async @EventListener`: can run before source commit

```java
@org.springframework.scheduling.annotation.Async
@org.springframework.context.event.EventListener
public void on(OrderPlaced event) {
    // May be scheduled before the order TX COMMITS!
    updateProjection(event);
}
```

The listener is dispatched to another thread **the moment the event is published**. If the source DB transaction has not committed yet, the listener thread can:

- Query the DB and miss the newly inserted order (because it is still uncommitted).
- Write state in its own transaction while the order later rolls back.
- Hit unpredictable lock/transaction timing errors.

Therefore, for reactions valid only **after source data commits**, use a transaction-phase-bound mechanism like `@TransactionalEventListener` or `@ApplicationModuleListener`, not `@Async` alone.

### 11.2. `@TransactionalEventListener(AFTER_COMMIT)`: post-commit, not async by default

```java
@org.springframework.transaction.event.TransactionalEventListener(
    phase = org.springframework.transaction.event.TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    // Invoked after source commit.
}
```

This listener may still run **on the transaction callback thread**, so the publisher may wait for it before the request returns. Even more importantly: **after commit, old transaction resources can remain bound to the thread briefly**; performing DB writes in a post-commit callback without opening a new transaction can leave writes uncommitted. For new writes, open a separate explicit transaction such as `@Transactional(propagation = REQUIRES_NEW)` or `@ApplicationModuleListener`.

Do not confuse `AFTER_COMMIT` with "still inside the old transaction and able to roll back the source." Source commit **has already happened**; an exception in a post-commit listener cannot undo committed changes.

### 11.3. `@TransactionalEventListener(BEFORE_COMMIT)`: still tied to the source transaction

```java
@org.springframework.transaction.event.TransactionalEventListener(
    phase = org.springframework.transaction.event.TransactionPhase.BEFORE_COMMIT)
public void on(OrderPlaced event) {
    // Runs right as the transaction is about to commit; can participate in the same TX
    // when sharing the same resource/transaction manager.
}
```

`BEFORE_COMMIT` fits callbacks that must run before commit. If the callback throws a runtime exception under matching transaction conditions, the transaction may fail to commit. However, it also **prolongs the transaction** and couples execution to listener behavior; it does not solve atomicity with external email or HTTP APIs.

| Mechanism | Waits for source commit? | Opens new transaction automatically? | Key caveat |
| --- | --- | --- | --- |
| Default `@EventListener` | No; called immediately | No | May execute inside active source TX |
| `@Async @EventListener` | No | No | May run before commit without committed source data |
| `@TransactionalEventListener(BEFORE_COMMIT)` | Runs before commit | No | Can extend source transaction |
| `@TransactionalEventListener(AFTER_COMMIT)` | Yes | No | New DB writes need careful separate transaction |
| `@ApplicationModuleListener` | Yes | Yes, `REQUIRES_NEW` | Async; needs registry for reliable work recovery |

**Never enable `fallbackExecution = true` unconditionally** to "fix" a listener not firing without a transaction. Doing so can break the "process only after commit" guarantee, especially for code publishing outside transactions. The proper fix is ensuring the source use case runs in a real transaction and testing rollbacks.

## 12. Eventual consistency and hard edge cases: ordering, concurrency, schema evolution

### 12.1. Out-of-order events

Suppose `OrderCreated(E1)` and `OrderCancelled(E2)` are published in order E1 then E2, yet an async consumer processes E2 before E1 due to thread scheduling or retries:

```text
Publisher: E1 (CREATED)  -----> E2 (CANCELLED)
Consumer:                  E2 -----> E1
```

If the consumer blindly runs `UPSERT state` ignoring versions, it may end up at `CREATED` even though the order was cancelled. One solution is carrying `aggregateVersion` or an aggregate sequence number:

```json
{
  "eventId": "a378d256-baf1-4af6-9c31-f3e85a0a08dd",
  "orderId": "da61a1b0-285f-47c3-bc56-aa4ca5a43976",
  "aggregateVersion": 12,
  "status": "CANCELLED"
}
```

The consumer updates the projection only when the incoming version is **higher** than the applied version. Gap-handling logic is needed if business rules require applying **every intermediate state transition** rather than merely latest state.

Compact PostgreSQL example:

```sql
INSERT INTO order_read_model (order_id, version, state)
VALUES (:order_id, :version, :state)
ON CONFLICT (order_id)
DO UPDATE
SET version = EXCLUDED.version,
    state = EXCLUDED.state
WHERE order_read_model.version < EXCLUDED.version;
```

This SQL assumes an `order_read_model` table with unique `order_id`, `version`, and `state`; it illustrates an independent **ordering-guard pattern**, not schema executed directly in Section 8's demo. This implements a "latest-state-wins by version" policy; it is insufficient if the consumer must generate an invoice per state transition or cannot skip steps.

### 12.2. Two consumers processing at different speeds

`OrderPlaced(E1)` can spawn two publications:

```mermaid
flowchart LR
    E["OrderPlaced E1"] --> A["analytics<br/>completes after 200 ms"]
    E --> N["notification<br/>fails, retries after 10 minutes"]
```

There is no single framework-managed "moment when all modules are consistent." If a use case must wait for **both**, maintain process state/aggregation or a coordinator tracking results rather than inferring it from `publishEvent()`.

### 12.3. Changing event contracts while old publications remain

When a registry persists serialized events, publications from an older version may be recovered after an application upgrade. If you rename event classes/packages, drop required fields, or alter the meaning of `quantity`, newer consumers may misread or fail to deserialize old events.

Therefore eventual consistency requires **contract compatibility over time**, not just across modules in the same build:

- Preserve published fields and committed semantics, or version events appropriately.
- Test deserializing legacy events with the registry's actual serializer.
- When needed, use upcasters/adapters or keep legacy consumer support for outstanding publications.
- Never delete failing publications just to silence serialization exceptions; fix the root cause.

### 12.4. Fan-out and fan-in

One event can trigger multiple **independent** tasks (fan-out); that does not mean they must all succeed before the source transaction commits. When you need to **await multiple concurrent conditions** (fan-in)—such as `PaymentAuthorized` and `StockReserved`—registering two listeners with an in-memory flag is insufficient.

Design durable **process state** keyed by `orderId` with concurrency/unique constraints, and emit the outcome event once **both** conditions are satisfied. A process manager can also handle timeouts, retries, and compensation if one branch fails to finish.

## 13. When one transaction cannot span the whole business process: Sagas and compensation

If `order`, `inventory`, `payment`, and an independent shipping service use separate databases or APIs, **a single Spring JDBC transaction cannot atomically span all four**. In that case, choose a multi-step workflow with intermediate states:

```mermaid
flowchart TD
    A["OrderSubmitted<br/>PENDING"] --> B["ReserveStock"]
    B --> C{"Stock reserved?"}
    C -->|"No"| R["OrderRejected"]
    C -->|"Yes"| D["AuthorizePayment"]
    D --> E{"Payment authorized?"}
    E -->|"Yes"| F["OrderConfirmed"]
    E -->|"No"| G["ReleaseStock"]
    G --> H["OrderCancelled"]
```

Key points:

- `OrderSubmitted` is **not** `OrderConfirmed`. Users are not yet promised reserved stock or payment upon initial submission.
- `ReleaseStock` is a **business compensation action**, not a SQL rollback of the committed reservation transaction.
- Each step needs stable event/command IDs, idempotency keys, and retry handling.
- A coordinator can decide next steps and persist state; modules still expose only published API/event contracts.
- Not every side effect can be reversed—for example, sent emails or physical shipments. Design dedicated handling policies for those.

**Consistency at the product boundary** can still be strong: transition `order.status = CONFIRMED` only once preconditions complete. While waiting, the workflow uses eventual consistency across modules. This blends both consistency levels rather than abandoning invariants whenever async events are used.

## 14. Performance, load, and backpressure

Suppose `OrderService.placeOrder` takes 40 ms for the primary transaction, the `analytics` consumer takes 150 ms, and `notification` takes 300 ms:

| Configuration | Request-path latency seen | Downstream trade-off |
| --- | --- | --- |
| Two sequential synchronous listeners on call path | Roughly 40 + 150 + 300 ms if all block | Little separate backlog, yet slow requests and wider transactions |
| Two post-commit async listeners | Request mostly pays 40 ms plus publish/registry cost | Both secondary tasks run later; backlog must be monitored |
| Only one listener needs synchronous result | Waits for transaction + mandatory listener | Remaining secondary work can be deferred |

Numbers are **illustrative assumptions**, not Spring Modulith benchmarks or SLAs. With async, lowering request latency **does not delete work**: CPU, connections, and I/O are still spent, just shifted to another time and worker.

### 14.1. Backlog is the manifestation of eventual consistency

If publishers emit 1,000 events/minute while consumers only process 600 events/minute, the backlog grows steadily. You cannot promise "projections converge within seconds" under that load without scaling capacity or throttling emission.

Mitigations:

- Monitor **backlog size** and **age of oldest outstanding publication** per listener.
- Bound concurrency and batch resubmission to prevent retry storms.
- Tune executors, database pools, indexes, and processing efficiency to match real capacity.
- Consider **backpressure** at API/queue/workflow layers if backlogs breach business thresholds.
- Separate **transient errors** (retryable) from **permanent business errors** (require rejection/investigation, not infinite retries).

### 14.2. What should you measure?

| Metric/signal | Meaning | Consistency relevance |
| --- | --- | --- |
| Source transaction duration | How long users wait for primary state commit | Impacts latency and lock scope |
| Publication-to-completion latency | How far consumers lag behind source events | Length of the eventual consistency window |
| Outstanding/failed publication count | Work still pending or incomplete | Risk of non-convergence |
| Retry attempts and errors per listener | Attempts needed to succeed | Separates transient glitches from recurring faults |
| Duplicate-detected count | Redeliveries caught by idempotency | Verifies retry safety |
| Projection version lag | How many versions behind read models sit | Surfaces out-of-order delivery or backlogs |
| Saga/process pending age | Workflows stuck unconfirmed too long | Triggers alerts and compensation |
| Source-vs-projection reconciliation | Persistent drift over time | Detects missed publications or poison events |

Do not claim Spring Modulith emits all these metrics automatically under these exact names. This is a **recommended metric set**; implementation can use Micrometer, Actuator, logs, registry queries, and business state tables.

## 15. Testing consistency across levels

Calling a handler directly in a unit test is not enough to declare the system consistent. Test both transaction semantics and eventual outcomes.

### 15.1. Synchronous: listener failure rolls back source transaction

Illustrative file `src/test/java/com/example/shop/OrderConsistencyTests.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.*;

import com.example.shop.order.OrderService;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class OrderConsistencyTests {

    @Autowired OrderService orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void notEnoughStockRollsBackOrder() {
        String sku = "NO-STOCK-" + UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            sku, 0);

        assertThrows(
            IllegalStateException.class,
            () -> orders.placeOrder(orderId, sku, 1));

        Integer orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM shop_order WHERE id = ?",
            Integer.class, orderId);

        assertEquals(0, orderCount);
    }
}
```

This test assumes the demo beans are registered, no custom async multicaster alters default `@EventListener`, and a PostgreSQL transaction manager, test database, and Section 8 schema are present. The test method intentionally **omits `@Transactional`**: we want to test the service's own transaction via its proxy rather than relying on an outer test transaction.

For deeper verification, add a concurrency test where stock is 1 unit, two requests order the same SKU concurrently, and verify two confirmed orders can never exceed stock. Concurrency must be tested across multiple transactions, not sequentially on one thread.

### 15.2. Asynchronous: source commits and projection converges

With Awaitility (included in `spring-boot-starter-test` or added separately), add a test to the same class:

```java
@Test
void committedOrderEventuallyAppearsInProjection() {
    String sku = "AVAILABLE-" + UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
        sku, 5);

    orders.placeOrder(orderId, sku, 2);

    Integer ordersCommitted = jdbc.queryForObject(
        "SELECT COUNT(*) FROM shop_order WHERE id = ?",
        Integer.class, orderId);

    assertEquals(1, ordersCommitted);

    org.awaitility.Awaitility.await()
        .atMost(java.time.Duration.ofSeconds(15))
        .untilAsserted(() -> {
            Integer projectionCount = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM analytics_order_projection
                WHERE order_id = ?
                """,
                Integer.class, orderId);

            assertEquals(1, projectionCount);
        });
}
```

This test proves **the projection is eventually created** in a running integration environment; it does not assert that it **must still be absent the instant** `placeOrder()` returns. The async scheduler can run very quickly on a test machine, so asserting "projection must still be empty right now" is flaky.

To test an **intentional pending window**, use a controlled test hook/collaborator like `CountDownLatch` in tests, holding the listener until verifying source commit. Never insert fixed sleeps and guess at timing.

### 15.3. Testing source rollback with post-commit listeners

When the source throws an exception before commit:

- `shop_order` rolls back.
- `ReserveStockOnOrder` ran inside the source transaction, so inventory updates roll back too.
- `OrderAnalyticsListener` (`@ApplicationModuleListener`) is **not** triggered after commit for a rolled-back transaction.
- Registry publications tied to the source (if written in that transaction) are likewise not committed as valid pending work.

If a test calls `ApplicationEventPublisher.publishEvent(...)` **outside a transaction**, `@TransactionalEventListener` does not run by default; that differs from publishing inside `OrderService.placeOrder()` and must not be mistaken for a broken listener.

### 15.4. Testing recovery and idempotency

Another test suite should simulate:

1. Source commits, async listener fails transiently, publication remains outstanding/failed.
2. Restart against the same publication database; recover the old event per policy.
3. Consumer receives the same `eventId` again; projection still contains only one row.
4. If the consumer performed an external side effect before recording completion, reprocessing does not trigger duplicate side effects.
5. If the event contract evolved, the new serializer/consumer still reads the older event.

This test group **requires real registry persistence and restart capability**; calling a listener twice inside one JVM does not prove crash recovery.

### 15.5. Spring Modulith `Scenario` in module tests

Spring Modulith provides `@ApplicationModuleTest` and the `Scenario` API to publish an event or invoke a bean method inside a test transaction, then wait for resulting events or state changes. Conceptual syntax example with `OrderPlaced` and a reactive state change:

```java
package com.example.shop.analytics;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.shop.order.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class AnalyticsModuleTests {

    @Autowired JdbcTemplate jdbc;

    @Test
    void createsProjectionAfterEvent(Scenario scenario) {
        var event = new OrderPlaced(
                UUID.randomUUID(),
                UUID.randomUUID(),
                "SKU-1", 1);

        scenario.publish(event)
                .andWaitForStateChange(() -> {
                    Integer count = jdbc.queryForObject(
                        """
                        SELECT COUNT(*) FROM analytics_order_projection
                        WHERE order_id = ?
                        """,
                        Integer.class,
                        event.orderId());
                    return count != null && count == 1
                            ? "READY"
                            : null;
                })
                .andVerify(status -> assertEquals("READY", status));
    }
}
```

This tests **the `analytics` module in isolation**: the goal is confirming the handler reacts to the input event under a matching database/transaction setup. If the module test lacks required schema or source records, configure datasource/migrations and bootstrap scope appropriately. With `Scenario`, the stimulus runs inside a transaction callback so transactional listeners fire; database changes from the stimulus may not automatically roll back with the test, so clean up or isolate test data.

**Warning:** testing a single module with `@ApplicationModuleTest` may not bootstrap consumers in other modules depending on bootstrap mode. To test an end-to-end cross-module chain, configure the proper dependency bootstrap or use `@SpringBootTest` as in the earlier example.

## 16. Decision framework for choosing a consistency level

Before using `@EventListener`, `@ApplicationModuleListener`, or calling an interface directly, answer these questions **in order**:

1. **What invariants are mandatory?** State them as testable rules: "An order must never be `CONFIRMED` without reserved stock," rather than vague "needs consistency."
2. **At what point must the invariant hold?** Before the HTTP response, before shipping, before invoicing, or merely before end-of-day reporting?
3. **Do the required updates share one database transaction?** If yes, synchronous APIs/transactions can work; if no, design stateful workflows, distributed coordination, or intentional compensation.
4. **Can the consumer lag?** If yes, by how much at most? When the SLA is breached, what do the UI and operations do?
5. **Can the task be retried safely?** Requires `eventId`/business keys, unique constraints, or external idempotency keys.
6. **Who owns recovery when a consumer fails?** Registry persistence, retries, alerts, reconciliation, or a coordinator?
7. **What proves the whole workflow succeeded?** A completed publication, an outcome event, or a process reaching its target state?

### 16.1. Recommendation matrix by use case

| Use case | Business constraint | Design suggestion | What to protect |
| --- | --- | --- | --- |
| Confirm order and reserve stock in one DB | Cannot be `CONFIRMED` without reservation | Synchronous public API, shared transaction, or controlled sync listener | Atomicity, concurrency, isolation |
| Update sales dashboard | Tolerates seconds/minutes delay | Post-commit `@ApplicationModuleListener` | Replay, ordering, projection lag |
| Send confirmation email | Email does not block order commit | Post-commit listener writing email outbox | Registry, retries, idempotency, email delivery status |
| Payment via external gateway | External action shares no local DB TX | Workflow/Saga with `PENDING_PAYMENT` state | External idempotency, timeouts/reconciliation |
| Return shipping quote immediately | Caller needs price before creating order | Synchronous API with timeout/contract | Clear failure modes, valid cache/fallback |
| Product search index | Temporarily reading stale data is fine | Async event + projection versioning | Schema errors, backlogs, reconciliation |
| Mandatory fraud screening before confirmation | Block decision required before `CONFIRMED` | Synchronous with explicit API response, or pending workflow | Never claim confirmed before decision arrives |
| Mandatory legal audit in same DB | Committed order must have an audit row | Write audit in the same source TX, not merely async in-memory | Atomicity, retention, access control |
| Sync data to external CRM | Allowed to complete later | After-commit listener/outbox/externalization | Failure recovery, idempotency, contract versioning |
| Send end-of-day report | Tolerates lag up to fixed deadline | Eventual projection + SLA/alerts/reconciliation | Ensure completion before deadline |

**Important:** never pick "async for everything" merely to reduce coupling. Spring Modulith encourages clean module boundaries, yet **depending on a published API** for immediate invariants is completely sound. Conversely, never hold a transaction open just to run analytics, emails, or external APIs when they do not have to succeed with the source request.

### 16.2. A simple decision diagram

```mermaid
flowchart TD
    A["Must the auxiliary step succeed<br/>before business confirmation?"] --> B{"Yes?"}
    B -->|"Yes"| C{"Can it share an<br/>atomic transaction?"}
    C -->|"Yes"| D["Synchronous API / controlled<br/>sync callback in TX"]
    C -->|"No"| E["PENDING workflow + coordinator,<br/>compensation and reconciliation"]
    B -->|"No"| F["Post-commit listener<br/>@ApplicationModuleListener"]
    F --> G["Registry persistence, retries,<br/>idempotency, SLAs, and observability"]
    D --> H["Test rollback, concurrent updates,<br/>exception propagation"]
    E --> I["Test timeouts, failure branches,<br/>saga/idempotency"]
    G --> J["Test commit vs rollback,<br/>redelivery and eventual outcomes"]
```

## 17. Typical design mistakes and how to avoid them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `@EventListener` is always synchronous regardless of multicaster config | Invariants depend on uncontrolled thread configuration | Lock down dispatch config and test in real transactions |
| Using `@Async @EventListener` for "post-commit handling" | Listener can run before commit, read missing data, or process rolled-back TX events | Use `@TransactionalEventListener` or `@ApplicationModuleListener` |
| Treating `AFTER_COMMIT` as if source transaction can still roll back | Misunderstands atomicity and post-commit failures | Open new transactions for writes and add recovery |
| Requiring email delivery inside order-creation transaction | Raises latency, holds locks, network glitches destabilize TX | Post-commit listener + email outbox when email is not an invariant |
| Returning `CONFIRMED` upon publishing an async stock-reserve request | User believes stock is secured before inventory runs | Return `PENDING_RESERVATION` and confirmation workflow |
| Assuming `@ApplicationModuleListener` persists events durably by itself | Process crash before listener can lose work without registry | Configure Event Publication Registry persistence |
| Assuming registry guarantees external API exactly-once | Post-crash retries can duplicate external side effects | External idempotency keys/outbox and reconciliation |
| Swallowing exceptions in a listener and returning normally | Publication may be falsely marked completed | Mark success only when contractual work actually completes |
| Lacking retries/reconciliation | Projections stay permanently stale on listener errors | Failed-publication monitoring, resubmission, and ops tooling |
| Minting a new `eventId` on each retry of the same event | Deduplication fails | Keep the source event's `eventId` constant |
| Assuming all async consumers process in publish order | Out-of-order events overwrite newer state with stale state | Aggregate version/sequence and optimistic updates |
| Only unit-testing handler methods | Misses transaction-phase and registry bugs | Integration-test commits, rollbacks, crashes/recovery |
| Putting `@Transactional` on a test while expecting `AFTER_COMMIT` | Tests roll back by default so listeners may never fire | Use real service transactions or `Scenario`; avoid holding outer test TX |
| Treating tiny dev-environment lag as production SLA | Production backlogs cause unbounded lag | Measure publication latency, oldest backlog, and p95/p99 |
| Moving internal Java events to a broker without versioning contracts | Old consumers/deserializers break or misinterpret schemas | Golden events, schema evolution, and compatibility tests |
| Having two modules listen to each other's events without checking imports | Can create static dependency cycles despite using events | Run `ApplicationModules.verify()` and review ownership |
| Treating "queued in email outbox" as "email delivered" | Misleading status reporting | Distinguish `EMAIL_QUEUED` from `EMAIL_DELIVERED` in contracts |

## 18. Hands-on exercise: choosing consistency boundaries

**Scenario:** A `com.example.ticketing` system manages ticket reservations, payments, and email confirmations. Modules:

- `booking`: owns reservations and ticket status.
- `seat`: owns remaining seat inventory.
- `payment`: integrates with an external payment gateway.
- `analytics`: updates dashboards.
- `notification`: sends confirmation emails through an external provider.

Product requirements:

1. **Never double-sell a seat** across two confirmed bookings.
2. Booking responses must return fast; the payment gateway can respond slowly or fail transiently.
3. The dashboard may lag by up to **30 seconds** (exercise's assumed SLA).
4. Emails may lag **2 minutes**, yet must never be sent twice when a listener retries.

### Tasks

1. **Classify invariants:** which requirements must hold immediately, and which allow eventual consistency? Rewrite them as concrete testable assertions.
2. **Draw boundaries:** propose which local transaction should write `booking` and reserve `seat`; if those two modules use separate databases, state the limits of local transactions and design an alternative workflow.
3. **Design events:** name `BookingSubmitted`, `SeatReserved`, `PaymentAuthorized`, `BookingConfirmed`, `BookingRejected`, and `ConfirmationEmailQueued` so each event states a fact that occurred.
4. **Choose listeners:** for `analytics` and `notification`, pick `@EventListener`, `@Async @EventListener`, or `@ApplicationModuleListener`? Explain the transaction phase and reasoning.
5. **Recoverability:** if a node crashes after booking commits yet before the email listener runs, how do you avoid losing the task? If the email provider accepted it and the node crashed before completion, how do you prevent duplicates?
6. **Out-of-order:** if `BookingConfirmed(version=4)` and `BookingCancelled(version=5)` reach analytics out of order, design a safe projection update.
7. **Testing:** propose at least six tests covering rollback, concurrency, async lag, retries, event ordering, and compatibility.
8. **SLA observability:** specify metrics/alerts when the oldest analytics publication exceeds 30 seconds or email outbox entries stay pending over 2 minutes.
9. **Dependencies:** draw the static module dependency graph; explain why switching to async events does not automatically remove all Java type dependencies.

### Solution guidance and reasoning

One viable approach:

```mermaid
flowchart TD
    C["Client"] --> B["BookingSubmitted / PENDING"]
    B --> S["Seat reservation<br/>via unique seat lock"]
    S --> P["Payment authorization<br/>via external API"]
    P --> D{"Confirmation conditions met?"}
    D -->|"Yes"| BC["BookingConfirmed"]
    D -->|"No"| BR["BookingRejected<br/>or compensate seat hold"]
    BC --> A["Analytics after commit<br/>30s SLA"]
    BC --> N["Notification outbox after commit<br/>2m SLA"]
```

Key points to ensure:

- `CONFIRMED` state appears only after seat reservation and required payment authorization succeed. When the payment gateway sits outside local transactions, use `PENDING` with a state machine/saga—never call one DB transaction "atomic" with an external gateway.
- Seats have a unique constraint or optimistic/concurrency control so two bookings cannot claim the same seat; relying on event arrival order alone cannot prevent double-booking.
- Analytics and email are post-commit secondary work; use persistent listeners/registry and per-event/per-booking idempotency.
- The email provider should receive a stable idempotency key or use a dedicated send/reconciliation layer; "queued email" is not "delivered email."
- For projections needing only latest state, use a monotonically increasing per-aggregate version to ignore stale late events; when full history is required, handle gaps and ordering more carefully.
- Test from **accurate response states** through **publication recovery**, not merely checking events created in memory.

There is no single answer for every system. What matters is **stating user-facing invariants explicitly** and selecting transaction/event models that uphold those exact invariants.

## 19. Spring Modulith adoption checklist

- [ ] Listed all business invariants and **when** they must hold?
- [ ] Separated **dispatch**, **transaction phase**, and **delivery persistence** into three distinct decisions?
- [ ] Updates requiring atomicity share the same database resource/transaction manager with adequate isolation?
- [ ] Synchronous listeners do not accidentally make slow email/HTTP calls inside the source transaction?
- [ ] Cases requiring an immediate result use explicit public APIs rather than disguised event request/reply?
- [ ] Auxiliary post-commit tasks use `@ApplicationModuleListener` with separate transactions when needed?
- [ ] Events are published inside valid source transactions so rollbacks do not spawn phantom side effects?
- [ ] Registry persistence, schema, resubmission policy, and multi-instance behavior verified?
- [ ] Event IDs immutable, consumers idempotent, external side effects keyed/reconciled?
- [ ] Async projections handle duplicate or out-of-order events per contract?
- [ ] Explicit `PENDING`/`READY`/`FAILED` states used instead of reporting premature success?
- [ ] Consistency lag SLAs and alerts on publication backlog/age configured?
- [ ] Tested source rollback, listener failures, restart/recovery, and legacy schemas?
- [ ] Verified `ApplicationModules.verify()` to keep cross-module imports on public APIs/named interfaces?
- [ ] Explicit process state/coordinator in place for complex fan-in or compensation?
- [ ] Distinguished **publication completed** from **business workflow completed**?

**Conclusion:** synchronous and asynchronous differ in more than speed. Synchronous within an appropriate transaction protects invariants that must hold **before business confirmation**, at the cost of broader failure scope and longer resource hold times. Post-commit asynchronous processing decouples auxiliary work from request paths and reduces operational coupling, yet requires real **eventual consistency** engineering: durable publications, retries, idempotency, observability, SLAs, and failure handling. Spring Modulith provides tools for both paths; business requirements decide which consistency boundary is right.

### References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): default synchronous dispatch, `@ApplicationModuleListener`, Event Publication Registry, retries, and event externalization.
- [Spring Modulith API — ApplicationModuleListener](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html): `@Async`, `@TransactionalEventListener`, and `@Transactional(REQUIRES_NEW)` meta-annotations.
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and event/state tests.
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): defining application modules, APIs, and named interfaces.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): checking dependency cycles and internal module access.
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction phases, after-commit, and `fallbackExecution`.
- [Spring Framework Reference — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): semantics of `REQUIRED`, `REQUIRES_NEW`, and transaction options.
