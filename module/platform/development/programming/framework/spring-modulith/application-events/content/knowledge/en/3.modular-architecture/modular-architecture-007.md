# Module Data Ownership

## 1. What is data ownership in a modular monolith?

In a **modular monolith**, multiple business modules run inside one application and typically share a single physical database. However, sharing a database connection **does not mean every module has the right to read, write, or arbitrarily alter the schema of every table**. An effective modular architecture requires clearly defining **which module owns which data**.

**Module data ownership** means a single module is responsible for the lifecycle, business rules, and correctness of a specific set of information. For the data it owns, that module decides:

- Storage structure (entities, tables, relationships, indexes, and migrations).
- Rules under which data can be created, updated, transitioned, or deleted.
- Which APIs allow other modules to request operations or retrieve data.
- Which business events are emitted when significant states change.
- How data is tested, observed, and recovered after errors.

Example in an e-commerce system:

| Module | Data under ownership | Key rules |
| --- | --- | --- |
| `orders` | Orders, line items, order status | When an order may be placed, confirmed, or canceled |
| `inventory` | Stock quantities, stock reservations | Never reserve more than sellable quantity |
| `payments` | Transactions, payment capture state | Never record a successful capture twice |
| `loyalty` | Point credit/debit ledger and point balances | Credit points under valid conditions; prevent duplicate credits |
| `notifications` | Notification delivery states | Send to the right recipient; record and handle delivery failures |

`orders` may know a transaction ID or published payment status, yet it **does not own** `payments`' transaction records. Likewise, `loyalty` may receive an order-paid event, yet must never directly update the orders table to mark an order as paid.

After this lesson, you should be able to distinguish **data ownership** from **where data is stored**, identify cross-module boundary violations, design APIs and application events for integration needs, and determine how to preserve consistency when listeners run after commit.

## 2. Logical ownership differs from physical database ownership

A Spring Modulith application can use **a single PostgreSQL instance, a single database, and even the same schema** while still enforcing data ownership at the module level. Conversely, putting each module in its own schema does not guarantee sound boundaries if code still accesses another module's data arbitrarily.

~~~mermaid
flowchart TB
    subgraph APP["Single Spring Boot application"]
        subgraph ORDER["Module orders"]
            OS["OrderService"] --> OR["OrderRepository"]
        end
        subgraph PAYMENT["Module payments"]
            PS["PaymentService"] --> PR["PaymentRepository"]
        end
        subgraph LOYALTY["Module loyalty"]
            LS["LoyaltyService"] --> LR["RewardRepository"]
        end
    end
    subgraph DB["Single physical database"]
        OT[("orders_*")]
        PT[("payments_*")]
        LT[("loyalty_*")]
    end
    OR --> OT
    PR --> PT
    LR --> LT
~~~

In the diagram, arrows from repositories to tables denote **primary write ownership**. A shared database brings convenience in operations, migrations, and local transactions, while enforcing boundaries rests on source code, code reviews, and structural tests.

Multiple levels of isolation can be applied:

1. **Source-code level:** `orders` exclusively declares repositories and entities for order data; other modules interact through public APIs.
2. **Schema level:** use per-module schemas, such as `orders.*` and `payments.*`. This makes ownership boundaries more visible.
3. **Database-privilege level:** depending on policies and deployment capabilities, restrict permissions per component; in an application sharing one database user, this level usually does not create real barriers between modules.

These levels can be combined, yet **splitting databases is not mandatory** for an application to be a modular monolith. What matters is that the owning module controls data-mutating operations and defines contracts for the rest of the system.

## 3. Why is direct access to another module's data harmful?

Suppose `loyalty` needs to award points once an order is paid. An inappropriate implementation reads the orders table directly via `orders`' repository and inspects or alters related state:

~~~java
// Anti-pattern illustration inside the loyalty module
@Service
class LoyaltyService {
    private final OrderRepository orders;  // Internal repository of orders
    private final RewardRepository rewards;

    void grantPoints(UUID orderId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();
        if (order.getPaymentState() == PaymentState.PAID) {
            rewards.save(new RewardEntity(orderId, 10));
        }
    }
}
~~~

This snippet creates several problems:

- **Coupling to internal models:** renaming fields, changing ORM mappings, or splitting tables in `orders` can break `loyalty`, even when the business contract has not changed.
- **Bypassing business rules:** other modules can manipulate entities/repositories without passing through validation checks in the owning service.
- **Unclear accountability:** when data becomes corrupted, it is unclear which module caused the change.
- **Coupling to transactions and persistence contexts:** accessing lazy properties, open transactions, or another module's locking behavior can trigger unpredictable bugs.
- **Hard to extract modules later:** a module tied to another module's internal tables and entities is very difficult to deploy or test independently.

Direct cross-table SQL queries can introduce the exact same coupling, even without importing any Java repository. Therefore, **Spring Modulith dependency checks are necessary but not sufficient**: SQL queries, native statements, shared `JdbcTemplate` usage, and reporting tools must also be reviewed.

Not all foreign-key relationships across tables belonging to different modules are forbidden in every system. However, cross-module foreign keys or cascades can tightly couple schema evolution and data lifecycles. That is an **architectural decision to evaluate deliberately**, especially if you want greater module independence in the future.

## 4. Organizing data boundaries with Spring Modulith packages

Spring Modulith typically discovers application modules from direct subpackages under the application's root package. A module's public API can live in its root package; implementation details belong in an internal package or packages not exposed as API.

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderPaid.java                  # Public event
│   ├── OrderLookup.java                # Public lookup API
│   ├── OrderSummary.java               # Public DTO
│   └── internal/
│       ├── OrderEntity.java            # Private persistence model
│       ├── OrderRepository.java        # Private repository
│       └── OrderService.java           # Mutates order status
├── payments/
│   ├── PaymentConfirmed.java           # Event owned by payments
│   └── internal/
│       ├── PaymentEntity.java
│       └── PaymentRepository.java
└── loyalty/
    └── internal/
        ├── RewardCreditEntity.java     # Points data owned by loyalty
        ├── RewardRepository.java
        └── LoyaltyOrderPaidListener.java
~~~

In this example:

- `orders.internal.OrderRepository` is not an API for other modules.
- `orders.OrderLookup` and `orders.OrderSummary` allow querying exposed order details without revealing the entity.
- `orders.OrderPaid` is an event contract that `loyalty` can consume.
- `loyalty` writes only to tables owned by `loyalty`, such as `reward_credit` and `reward_balance`.

For larger APIs, Spring Modulith supports *named interfaces* to expose parts of packages more explicitly. Regardless of layout, the rule remains: **consuming modules depend only on contracts intentionally exposed by the owning module**.

Avoid returning `OrderEntity` directly from a public API: JPA objects often carry mappings, managed/detached states, lazy loading, and persistence details that should never become inter-module contracts.

## 5. Two valid ways for other modules to obtain data

The `loyalty` module may need the order total; `reporting` needs daily order statistics. No single mechanism fits every situation. The choice mainly depends on **timing and data consistency requirements**.

### 5.1. Call the owning module's public API when current results are required

`orders` can expose a read-only API. The following two `public` types reside in **two separate Java files** in the same package:

~~~java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Optional;
import java.util.UUID;

public interface OrderLookup {
    Optional<OrderSummary> findSummary(UUID orderId);
}

public record OrderSummary(
        UUID orderId,
        String status,
        BigDecimal totalAmount
) {}
~~~

The implementation in `orders.internal` uses `OrderRepository` to map the entity into a DTO. Other modules depend only on `OrderLookup` and `OrderSummary`.

The benefit is that callers receive a direct response and can handle errors within the request. Conversely, callers **depend on the API's availability and response time**; repeated calls can add latency and create bottlenecks. If state-changing behavior must be synchronous, the owning module should provide a command API that validates business rules and returns an appropriate result, instead of letting external code mutate entities.

### 5.2. Consume events and keep a local read copy when eventual updates are acceptable

The `reporting` module can listen to `OrderPaid` and store a record solely for reporting purposes. `reporting` **owns its own projection table**, even though the information derives from `orders` events.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant D as Database
    participant E as Event bus
    participant R as reporting
    O->>D: Confirm payment status
    O->>E: publish(OrderPaid)
    O->>D: Commit orders transaction
    E-->>R: Deliver event post-commit
    R->>D: Write order_report_projection
    Note over O,R: Projection may lag behind source data
~~~

This is an **event-driven projection**: the source module decides the business truth; the receiving module builds a view tailored to its own needs. You must accept latency and handle duplicated, late, or out-of-order events.

| Need | Typically suitable coordination | Reason |
| --- | --- | --- |
| Check mandatory preconditions before confirming an order | Synchronous call to authoritative module's API | Needs an immediate answer to decide commit or reject |
| Display latest order details on an admin screen | Query API on `orders` | Needs the current source of truth |
| Send notification after payment | Post-commit application event | No need to block the payment flow for email |
| Aggregate daily revenue | Events + projection in `reporting` | Optimizes reads and tolerates slight update lag |
| Sync loyalty points | Events + private data with deduplication | `loyalty` manages the points lifecycle itself |

**Owning a data copy does not mean having permission to edit the source.** `reporting` can update its own projection, yet it does not become the owner of order status. When defining contracts, clearly document which data is the *source of truth* and which data is a read replica.

## 6. End-to-end example: orders emits event, loyalty owns the points ledger

Suppose a successfully paid order awards 10 points to the customer. `orders` owns order status; `loyalty` owns the points ledger. After payment commits, `loyalty` can receive the event and record points in its own transaction.

### 6.1. Define the public event

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {}
~~~

The event carries **immutable values** and enough data for listeners to process, without containing `OrderEntity` or `OrderRepository`. `eventId` tracks each event emission; `orderId` acts as the business key ensuring an order earns points only once per policy. If an order can accept multiple partial payments, deduplication keys and event names must reflect that model rather than assuming `orderId` is always unique.

### 6.2. Owning module updates state and publishes

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPaid;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderPaymentService(OrderRepository orders,
                               ApplicationEventPublisher publisher,
                               Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordPayment(UUID orderId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();
        if (order.isPaid()) {
            return; // Do not republish when already recorded as paid
        }
        order.markPaid(); // Only orders may change order state
        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(), order.getId(),
                order.getCustomerId(), Instant.now(clock)));
    }
}
~~~

This is illustrative code assuming repositories, entities, and `Clock` are configured. In a real application, validate payment confirmation from the authoritative module, guard against duplicate payment callbacks, and enforce valid state transitions. The focus here is that `orders` **does not call `LoyaltyRepository`**, and publishing occurs inside the transaction updating the source data.

### 6.3. Receiving module decides how to record points

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOrderPaidListener {
    private final LoyaltyService loyalty;

    LoyaltyOrderPaidListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        loyalty.creditPaidOrder(
                event.orderId(), event.customerId(), 10);
    }
}
~~~

Spring Modulith's `@ApplicationModuleListener` combines post-commit listening, asynchronous execution, and a new transaction (via `REQUIRES_NEW`). Configure asynchronous execution support (`@EnableAsync` and a suitable executor if the application does not already have one) along with required dependencies. Because the listener runs after the source transaction commits, a failure in recording points **cannot undo the paid order**.

Inside `LoyaltyService.creditPaidOrder(...)`, writing the ledger entry and incrementing the balance must occur in **one transaction** inside `loyalty`. To prevent crediting points multiple times when an event is redelivered, enforce a database unique constraint. Example with PostgreSQL:

~~~sql
CREATE TABLE loyalty.reward_credit (
    id              UUID PRIMARY KEY,
    order_id        UUID NOT NULL UNIQUE,
    customer_id     UUID NOT NULL,
    points          INTEGER NOT NULL CHECK (points > 0),
    created_at      TIMESTAMPTZ NOT NULL
);

-- Run in the same transaction as incrementing the balance.
INSERT INTO loyalty.reward_credit
    (id, order_id, customer_id, points, created_at)
VALUES
    (:id, :orderId, :customerId, :points, :now)
ON CONFLICT (order_id) DO NOTHING;
~~~

Only when the `INSERT` statement actually adds **one new row** (affected rows = 1) should `reward_balance` be incremented. When affected rows = 0, the order already has a reward record and the balance is not increased again. Both writing the ledger and updating the balance must share one transaction, and incrementing the balance must be concurrency-safe when multiple requests update the same customer simultaneously (e.g., atomic SQL update or appropriate locking).

**This is a PostgreSQL-specific illustration**, not portable SQL across every DBMS. If business rules allow multiple reward types per order, replace the unique key with `(order_id, reward_type)`; if each payment can generate a distinct reward, pick a key matching actual business rules.

### 6.4. Outcome achieved

`orders` can add support for a `loyalty` module without modifying order-confirmation code whenever a new consumer appears. `loyalty` controls all points data and can change its points formula, table schema, retry behavior, or internal notification system without requiring `orders` to import any of those implementations.

## 7. Transactions and consistency when each module owns its data

**Module boundaries do not automatically create physical transaction boundaries.** In a modular monolith, a direct call can execute inside the same database transaction if configured that way. Yet if the goal is allowing modules to evolve independently, the design should clarify which parts require immediate consistency and which parts accept **eventual consistency**.

| Situation | Outcome with post-commit events | Additional design needed |
| --- | --- | --- |
| `orders` transaction rolls back | `AFTER_COMMIT` listener is not invoked | Ensure publishing occurs inside the source transaction |
| `orders` commits, but `loyalty` processes slowly | Order is paid; points update later | UI/business flow tolerates delay and shows processing indicator if needed |
| `loyalty` throws an exception | Points transaction rolls back; order does not roll back | Persistent registry, replay mechanism, error monitoring |
| Same event delivered twice | Listener may be invoked twice | Unique constraints and idempotency in the receiving module |
| Events arrive out of order | Projection could regress to stale state | Versions, sequences, or rules ignoring older events |
| Source data update and event do not commit together | Risk of divergence or lost notifications | Publication registry/outbox or equivalent transactional mechanism |

When two modules must satisfy an immediate business invariant together, consider a **synchronous API provided by the owning module**, or redesign the workflow with explicit intermediate states and failure handling. Events fit when consumers **react to a fact that already happened**, not when the source module is waiting on a result to decide whether that fact is allowed to happen.

In particular, a standard `@EventListener` can run **synchronously right inside `publishEvent(...)`**, sharing the publisher's transaction; an exception in the listener can cause the source transaction to roll back. `@TransactionalEventListener` defaults to `AFTER_COMMIT`, yet the annotation itself **does not enable async execution or open a new write transaction**. Choose annotations based on actual requirements instead of assuming all events run asynchronously.

## 8. Tracking and recovering events to protect receiving-module data

Decoupling via events introduces a window between **the source module committing** and **the receiving module finishing**. If the JVM stops or the listener errors during that window, an in-memory-only event dispatch can drop the task.

Spring Modulith's **Event Publication Registry** helps persist publication records for transactional listeners and track processing. With a suitable persistent implementation (such as JDBC or JPA configured with a compatible database and transaction setup), publishing an event creates listener publication entries inside the source transaction. When a listener succeeds, the registry records completion; incomplete records can be queried and **republished according to the application's operational/recovery policy**.

Note these limitations:

- `@ApplicationModuleListener` **does not automatically guarantee exactly-once processing**; a listener can execute an external side effect successfully and fail right before recording completion.
- The registry needs a **real persistence implementation**; adding a listener annotation alone does not mean records are durably stored.
- Resubmit/retry behavior must be governed by the version and configuration in use; do not assume all errors are automatically retried forever.
- If the receiving module performs external side effects (emails, payments, HTTP APIs), pass an idempotency key to the target system when available and store appropriate dispatch state.
- Monitor incomplete publication counts, publication age, exceptions, retry counts, and processing duration to catch discrepancies between modules.

In applications communicating with services in other JVMs, internal application events are not an inter-process message broker. When events must be sent to Kafka, RabbitMQ, or external services, use appropriate externalization or messaging mechanisms and design durable delivery explicitly.

## 9. Testing data ownership and cross-module contracts

A sound test suite verifies **both dependency structure** and **data behavior**:

### 9.1. Verify structure with Spring Modulith

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void modulesHaveValidDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks module architecture rules recognized by Spring Modulith, including invalid dependencies and dependency cycles. For example, `loyalty.internal` importing `orders.internal.OrderRepository` is typically caught as accessing non-public internals. However, this check **cannot verify that every native SQL query respects data ownership**.

### 9.2. Functional and transaction testing

Create test scenarios for:

1. Calling `OrderPaymentService.recordPayment` for a valid order; verifying source status changes to `PAID` and the event carries the right `orderId`.
2. Rolling back the source transaction; verifying no post-commit point-credit record is written.
3. Letting the listener succeed; verifying both `reward_credit` ledger and point balance update together.
4. Delivering the same event twice or running two listeners concurrently; verifying the unique constraint enforces **at most one credit**.
5. Intentionally failing the listener mid-processing; verifying `loyalty`'s transaction rolls back cleanly and the publication remains recoverable.
6. Querying from another module via `OrderLookup`; ensuring callers do not depend on `OrderEntity`.

For post-commit listeners, tests must **actually commit the source transaction** before awaiting results; tests wrapped in auto-rollback transactions may never trigger `AFTER_COMMIT` listeners. For async listeners, use bounded timeout waiting mechanisms instead of assuming processing finishes immediately upon calling publish.

### 9.3. Code-level and database-level rule checks

Beyond `verify()`, use code reviews or static checks to spot:

- A module importing repositories or entities from another module's internal packages.
- SQL or JPQL in one module directly reading/writing tables belonging to another module.
- Public mappers or DTOs carrying persistence entities or mutable internal objects.
- Migrations altering another module's tables without a clear contract or coordination.

## 10. Improving an existing system that uses shared tables

When inheriting a legacy monolith, tables may be accessed arbitrarily by many services. You do not have to split databases or rewrite everything at once. Proceed sequentially:

1. **Map the data:** identify business modules, tables, entities, writers, readers, and relevant transactions.
2. **Pick one owner per source data set:** e.g., only `orders` modifies `order_status`; document who owns which business states.
3. **Encapsulate write paths:** move mutation rules into the owner's service; have other modules call public APIs instead of touching repositories directly.
4. **Separate read needs:** queries needing live accuracy use APIs; reporting tables or read models can gradually move to event-driven projections.
5. **Add events and reliability:** emit events after state changes, configure a persistent registry when needed, add deduplication, and add monitoring.
6. **Lock down boundaries with tests:** use `ApplicationModules.verify()` alongside repository/query checks and rollback/retry test scenarios.
7. **Optionally isolate schemas or DB permissions:** do this after contract boundaries are clear, lowering the risk of migrations breaking hidden cross-table accesses.

Note that **changing data ownership changes behavior and contracts**, not just package names. A module that previously updated another table directly may have relied on sharing the same transaction; when moving to post-commit events, re-evaluate consistency rules and failure recovery.

## 11. Exercise: separate data across orders, payments, and notifications

Design three modules according to these requirements:

- `orders` owns `orders` and `order_items`; maintains order processing status.
- `payments` owns `payment_transactions` and gateway callback idempotency.
- `notifications` owns `notification_deliveries` and email delivery state.

Tasks to complete:

1. Sketch the package layout so no module imports another module's internal repositories or entities.
2. Identify **who owns** payment status; clearly separate transaction state in `payments` from related display state in `orders` if both exist.
3. Create the `PaymentConfirmed` event in `payments`' API with transaction ID, order ID, and timestamp.
4. Explain whether `orders` should react via event or needs a synchronous API when special shipping conditions apply.
5. Design `notifications`' listener and a delivery table with a unique key so an email is not resent merely because an event was retried.
6. Write at least three tests: payment transaction rollback, listener failure, and duplicate delivery of the same event.

**Self-check questions:** If `notifications` queries the `orders` table directly to read the buyer's email, which boundary is being crossed? If reporting tolerates a 5-second update lag, should it call an `orders` API row by row or build its own projection? If an email succeeds yet recording completion fails, what condition does the receiving module need to avoid duplicate sends?

## 12. Principles to uphold during design

A module **owns data** when it controls the semantics, mutation preconditions, and access contracts for that data—not merely because tables sit in the same folder or share a schema prefix. With Spring Modulith, you can use public APIs/module interfaces for synchronous queries or commands, and **application events** for reactions after a business event has occurred. Receiving modules may own their own read copies, yet must clearly distinguish them from the source of truth.

When adopting post-commit events, design upfront for **eventual consistency, duplicate handling, asynchronous failures, and publication recovery**. Combining package boundaries, internal repositories, the Event Publication Registry, and transaction testing enables modules to maintain practical independence while running inside the same Spring Boot application.

**Official references:**

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
