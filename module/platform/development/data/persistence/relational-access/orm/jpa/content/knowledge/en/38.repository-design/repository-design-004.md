# Keeping Transaction Boundaries at the Appropriate Business Coordinator

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge group:** Repository Design

Placing an order typically does not call just a single repository: the system must verify permissions, look up products, deduct inventory, create the order, record an event, and return a result. If each repository opens and **commits its own independent transaction**, a failure at the final step leaves earlier steps committed: stock drops without an order, or an order exists while the outbox lacks the event.

The solution is not simply slapping `@Transactional` on every method. Deciding **where a transaction starts, which changes it encloses, when it ends, and what it rolls back** must align with the **business unit of work**.

In a JPA application:

- **Domain objects** protect invariants such as "do not sell beyond available stock."
- **Repositories** provide entity read/write operations, queries, and persistence translation.
- **Application services / use-case coordinators** orchestrate operations that must succeed together, and typically **own the transaction boundary**.
- **The transaction manager** controls begin, commit, and rollback under Spring, JTA, or JPA resource-local semantics.
- **The database** guarantees atomicity, isolation, and durability within the transactions it manages.
- **External systems** such as email, payment gateways, or Kafka do not automatically participate in local database transactions; they require outbox, idempotency, or distributed workflows.

**Principle:** *Repositories know how to persist; the business coordinator knows which operations must succeed together.* Place transaction boundaries around business invariants, not around individual `save()` calls.

## 1. Why Does Transaction Boundary Placement Matter?

### 1.1. The multi-repository order placement problem

~~~text
PlaceOrder command
      |
      v
Check tenant and order placement permission
      |
      v
Read stock (StockRepository)
      |
      v
Reserve 2 units (ProductStock.reserve)
      |
      v
Create order (OrderRepository)
      |
      v
Write outbox event (OutboxRepository)
      |
      v
COMMIT transaction
      |
      v
Return result
~~~

For the rule "if stock is deducted, a corresponding order must exist," three database changes must share one transaction:

1. UPDATE stock;
2. INSERT purchase_order;
3. INSERT outbox_message.

If the outbox INSERT fails, stock and order **must not commit separately**.

### 1.2. Flawed design: repository self-commits each step

~~~text
StockRepository.reserve()
  BEGIN → UPDATE stock → COMMIT

OrderRepository.create()
  BEGIN → INSERT order → COMMIT

OutboxRepository.append()
  BEGIN → INSERT outbox → FAIL → ROLLBACK

Outcome:
  Stock decreased ✓
  Order created ✓
  Outbox missing ✗
~~~

**Spring note:** Multiple `@Transactional(REQUIRED)` methods do not automatically perform separate commits if they join an enclosing outer transaction. This failure mode happens when **no outer transaction exists** or each method starts an independent transaction.

### 1.3. Correct design: transaction at the use case

~~~text
PlaceOrderService.placeOrder()
  |
  | BEGIN
  |   StockRepository.find(...)
  |   ProductStock.reserve(...)
  |   OrderRepository.save(...)
  |   OutboxRepository.save(...)
  | COMMIT
  |
  v
Response
~~~

If any write fails before commit, the transaction rolls back, including already-flushed INSERTs/UPDATEs.

### 1.4. A business unit of work does not always equal an HTTP request

- `GET` catalog may use a short read transaction or projection query.
- `POST` placeOrder uses a single DB transaction containing writes that must be atomic.
- `POST` exportReport may only create a job; a worker runs separate transactions.
- A payment workflow taking minutes or hours cannot hold a DB transaction open.
- A message consumer may process **one message** inside one transaction with idempotency.

Boundaries are determined by **business consistency requirements**, not by HTTP verbs.

## 2. Dividing Roles: Domain, Repository, Coordinator, and Transaction Manager

### 2.1. Domain protects business invariants

~~~java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    if (available < quantity) {
        throw new InsufficientStockException();
    }

    available -= quantity;
}
~~~

The domain method knows stock rules and needs no `EntityManager`, commit, or email client.

### 2.2. Repository owns data access

~~~java
public interface StockRepository {
    Optional<ProductStock> findByTenantAndSku(
        String tenantId,
        String sku
    );
}
~~~

JPA implementation:

~~~java
return em.createQuery(
    """
    select s
    from ProductStock s
    where s.tenantId = :tenant
      and s.sku = :sku
    """,
    ProductStock.class
)
.setParameter("tenant", tenantId)
.setParameter("sku", sku)
.getResultStream()
.findFirst();
~~~

The repository knows queries and mappings; it does not need to know that placing an order also writes an outbox record.

### 2.3. Application service coordinates atomically

~~~java
@Transactional
public OrderReceipt place(PlaceOrderCommand command) {
    authorization.requirePermission("ORDER_PLACE");

    ProductStock stock = stocks.findForOrder(
        authorization.currentTenant(),
        command.sku()
    );

    stock.reserve(command.quantity());

    PurchaseOrder order = orders.save(
        PurchaseOrder.place(command)
    );

    outbox.append(OrderPlacedEvent.from(order));

    return OrderReceipt.from(order);
}
~~~

Methods and types like `findForOrder` and `PlaceOrderCommand` are domain illustrations, not standard JPA APIs. The key point: the transaction encloses all DB changes that must be atomic.

### 2.4. Transaction Manager executes the mechanism

- **Jakarta Persistence resource-local:** `EntityTransaction.begin/commit/rollback`.
- **Spring:** `@Transactional`, `TransactionTemplate`, and `PlatformTransactionManager`.
- **JTA:** `UserTransaction` or container-managed transactions.

Application logic selects boundaries via annotations or a transaction decorator. Repositories must not independently commit when participating in a use case requiring atomicity.

### 2.5. Architecture diagram

~~~text
HTTP / CLI / Queue Listener
          |
          v
Application Use Case
 - authorization
 - domain orchestration
 - transaction boundary
          |
     +----+--------------+
     |                   |
     v                   v
Domain entities      Repository ports
 - invariants            |
 - transitions           v
                    JPA adapters
                    - EntityManager
                    - JPQL / Criteria
                    - mapping / queries
                           |
                           v
                        Database
          ^
          |
   Transaction manager
   begin / commit / rollback
~~~

The application service does not strictly need to import JPA. When using Spring `@Transactional`, it depends on Spring's transaction abstraction; if pure Java core is desired, the transaction boundary can live in a decorator or use-case executor.

## 3. Transaction Boundaries Follow Business Invariants

### 3.1. A single repository can still require a transaction

A Product update may load the entity, verify version, invoke a domain method, and write an audit entry. Even with one repository, if all modifications must be atomic, use a transaction.

### 3.2. Multiple repositories do not automatically require one big transaction

A dashboard reads catalog data, monthly figures, and recommendations. If business rules accept slightly different snapshots, a single transaction spanning all queries may be unnecessary; if the report demands read consistency, choose an appropriate isolation/snapshot level.

### 3.3. Too narrow a boundary

When each repository commits individually, a later failure leaves partial changes committed; the service cannot "roll back prior commits" with `em.clear`.

### 3.4. Too wide a boundary

Never keep a transaction open while:
- Calling a payment gateway;
- Waiting on external HTTP APIs;
- Reading multi-gigabyte files;
- Generating reports taking tens of minutes;
- Waiting for user confirmation;
- Sleeping/backing off between retry attempts.

The database may hold connections, locks, snapshots, and transaction logs for a long time. Boundaries should be **the shortest atomic DB span satisfying business rules**.

### 3.5. A workflow may span multiple transactions

Order placement:
1. Transaction A creates Order + reservation + outbox.
2. Worker calls shipping service.
3. Transaction B records trackingId and status.
4. If shipping fails, retry or compensate.

That is a long-running workflow, not one local ACID transaction.

### 3.6. Questions to ask before picking a boundary

1. Which DB writes must commit or roll back together?
2. Which invariants must hold through transaction end?
3. Do they share the same DB and transaction manager?
4. Are remote APIs, message brokers, or email involved?
5. Is a consistent read snapshot required?
6. Does the caller need committed state or just an accepted job?
7. Are partial success and resumability acceptable?

## 4. Persistence Context and Transaction Are Not the Same Concept

### 4.1. EntityManager manages object state

A JPA `EntityManager` pairs with a persistence context: managing entity identity, dirty checking, cascades, and pending changes. The transaction manages whether the database **commits or rolls back** those changes.

~~~text
EntityManager / Persistence Context
  |
  +-- ProductStock (managed)
  +-- PurchaseOrder (new/managed)
  +-- OutboxMessage (new/managed)
  |
  v
flush → SQL INSERT/UPDATE
  |
  +-- rollback → DB restores pre-tx state
  |
  +-- commit   → changes are durable
~~~

### 4.2. persist/save does not equal commit

~~~java
em.persist(order);
~~~

enlists the entity in the context; some ID strategies may trigger an early SQL INSERT, yet **do not commit**. Likewise, Spring Data `repository.save()` inside an outer transaction usually joins that transaction rather than committing separately.

### 4.3. flush synchronizes SQL without ending the transaction

~~~java
em.persist(order);
em.flush(); // Not COMMIT yet.
~~~

If the subsequent outbox INSERT fails, the transaction can still roll back both order and stock. Flushing detects errors early, yet does not guarantee all deferred-constraint or commit-time errors have surfaced.

### 4.4. clear differs from rollback

~~~java
em.flush();
em.clear();
~~~

`clear` detaches managed entities; it does not roll back the database transaction. If a flush failed and the DB transaction is marked aborted/rollback-only, `clear` **does not revive** the transaction for further writes.

### 4.5. `@Version` detects stale updates

~~~java
@Version
private Long version;
~~~

Two transactions can both read `ProductStock` `version=5`. If one commits `version=6`, the other may encounter **`OptimisticLockException`** at flush or commit. The application must roll back, reload, and recompute intent per policy; never retry a stale entity inside the same transaction.

### 4.6. Database constraints are the final line of defense

`UNIQUE(tenant_id, request_key)`, `UNIQUE(tenant_id, sku)`, `NOT NULL`, `CHECK`, and `FOREIGN KEY` protect data integrity even alongside application validation. A pre-check seeing an unused SKU can still race; constraint violations may trigger at flush or commit.

## 5. Running Example: Placing an Order in One Transaction

We design a use case that creates a sales order and reserves inventory. Three changes occur in the same PostgreSQL database:
- Update `ProductStock`;
- Insert `PurchaseOrder`;
- Insert `OutboxMessage` for a post-commit publisher.

Java classes use Jakarta Persistence and Spring. Package names and helpers are illustrative; add matching imports, DB setup, and migrations.

### 5.1. Entity ProductStock

~~~java
package com.example.order.persistence;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(
    name = "product_stocks",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_stock_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class ProductStock {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Version
    private Long version;

    @Column(
        name = "tenant_id",
        nullable = false,
        updatable = false
    )
    private String tenantId;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int available;

    protected ProductStock() {}

    public ProductStock(
            String tenantId,
            String sku,
            int initialAvailable) {

        this.tenantId = Objects.requireNonNull(tenantId);
        this.sku = Objects.requireNonNull(sku);

        if (initialAvailable < 0) {
            throw new IllegalArgumentException("stock");
        }

        this.available = initialAvailable;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity");
        }

        if (available < quantity) {
            throw new InsufficientStockException();
        }

        available -= quantity;
    }

    public int getAvailable() {
        return available;
    }

    public Long getVersion() {
        return version;
    }

    public String getSku() {
        return sku;
    }

    public String getTenantId() {
        return tenantId;
    }
}
~~~

**InsufficientStockException** is an application-defined domain exception. When `ProductStock` is managed in a transaction, mutating `available` via `reserve()` is persisted by JPA dirty checking on flush/commit.

### 5.2. Entity PurchaseOrder

~~~java
package com.example.order.persistence;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_request",
        columnNames = {"tenant_id", "request_key"}
    )
)
public class PurchaseOrder {

    @Id
    @Column(nullable = false)
    private UUID id;

    @Version
    private Long version;

    @Column(
        name = "tenant_id",
        nullable = false,
        updatable = false
    )
    private String tenantId;

    @Column(
        name = "request_key",
        nullable = false,
        updatable = false
    )
    private String requestKey;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false, updatable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}

    public static PurchaseOrder place(
            String tenantId,
            String requestKey,
            String sku,
            int quantity,
            Instant createdAt) {

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity");
        }

        PurchaseOrder order = new PurchaseOrder();
        order.id = UUID.randomUUID();
        order.tenantId = Objects.requireNonNull(tenantId);
        order.requestKey = Objects.requireNonNull(requestKey);
        order.sku = Objects.requireNonNull(sku);
        order.quantity = quantity;
        order.status = OrderStatus.PLACED;
        order.createdAt = Objects.requireNonNull(createdAt);
        return order;
    }

    public UUID getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getRequestKey() { return requestKey; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public OrderStatus getStatus() { return status; }
}

enum OrderStatus {
    PLACED,
    CANCELLED
}
~~~

Business `requestKey` prevents duplicate requests. **`UNIQUE(tenant_id, request_key)`** must actually exist in schema migrations. The domain/API must also verify duplicate requests carry identical intent; never reuse one key for two different payloads and treat them as equivalent.

### 5.3. OutboxMessage Is a Transactional DB Record

~~~java
package com.example.order.persistence;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Entity
@Table(name = "outbox_messages")
public class OutboxMessage {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String aggregateType;

    @Column(nullable = false)
    private String aggregateId;

    @Column(nullable = false)
    private String eventType;

    @Lob
    @Column(nullable = false)
    private String payload;

    @Column(nullable = false)
    private Instant occurredAt;

    protected OutboxMessage() {}

    public OutboxMessage(
            UUID id,
            String aggregateType,
            String aggregateId,
            String eventType,
            String payload,
            Instant occurredAt) {

        this.id = Objects.requireNonNull(id);
        this.aggregateType =
            Objects.requireNonNull(aggregateType);
        this.aggregateId =
            Objects.requireNonNull(aggregateId);
        this.eventType = Objects.requireNonNull(eventType);
        this.payload = Objects.requireNonNull(payload);
        this.occurredAt =
            Objects.requireNonNull(occurredAt);
    }
}
~~~

Payloads must be built from a **field-selected, versioned-schema event DTO**. Never serialize a raw managed JPA entity into the payload due to data leakage and lazy-graph risks.

### 5.4. Spring Data JPA Repositories

~~~java
package com.example.order.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;
import java.util.UUID;

public interface StockJpaRepository
        extends JpaRepository<ProductStock, Long> {

    Optional<ProductStock> findByTenantIdAndSku(
        String tenantId, String sku
    );
}

public interface OrderJpaRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    Optional<PurchaseOrder> findByTenantIdAndRequestKey(
        String tenantId,
        String requestKey
    );
}

public interface OutboxJpaRepository
        extends JpaRepository<OutboxMessage, UUID> {}
~~~

When repository classes live in a Spring-managed application, Spring Data implementations normally carry transaction metadata for CRUD methods. Nonetheless, the **outer application transaction** should still coordinate atomicity across the whole use case. Custom-declared query methods can exhibit different transaction behavior from CRUD methods depending on configuration and must be observed specifically.

### 5.5. Command and Result DTOs

~~~java
public record PlaceOrderCommand(
    String sku,
    int quantity,
    String requestKey
) {}

public record OrderReceipt(
    UUID orderId,
    String status
) {}
~~~

In practice, apply Bean Validation or domain validation for SKU, quantity, and requestKey before DB operations; user/tenant IDs must never be trusted directly from request DTOs.

### 5.6. PlaceOrderService Coordinates One Transaction

~~~java
package com.example.order.application;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.util.UUID;

@Service
public class PlaceOrderService {

    private final StockJpaRepository stocks;
    private final OrderJpaRepository orders;
    private final OutboxJpaRepository outbox;
    private final TenantAccess tenantAccess;
    private final EventPayloadSerializer serializer;
    private final Clock clock;

    public PlaceOrderService(
            StockJpaRepository stocks,
            OrderJpaRepository orders,
            OutboxJpaRepository outbox,
            TenantAccess tenantAccess,
            EventPayloadSerializer serializer,
            Clock clock) {

        this.stocks = stocks;
        this.orders = orders;
        this.outbox = outbox;
        this.tenantAccess = tenantAccess;
        this.serializer = serializer;
        this.clock = clock;
    }

    @Transactional
    public OrderReceipt place(PlaceOrderCommand command) {
        String tenantId = tenantAccess.require(
            "ORDER_PLACE"
        );

        validate(command);

        // If this request was already processed earlier,
        // return the existing result only when intent matches.
        var previous = orders.findByTenantIdAndRequestKey(
            tenantId,
            command.requestKey()
        );

        if (previous.isPresent()) {
            PurchaseOrder old = previous.get();
            requireSameIntent(old, command);

            return new OrderReceipt(
                old.getId(),
                old.getStatus().name()
            );
        }

        ProductStock stock = stocks
            .findByTenantIdAndSku(tenantId, command.sku())
            .orElseThrow(ProductNotFoundException::new);

        stock.reserve(command.quantity());

        PurchaseOrder order = PurchaseOrder.place(
            tenantId,
            command.requestKey(),
            command.sku(),
            command.quantity(),
            clock.instant()
        );

        orders.save(order);

        String payload = serializer.orderPlaced(order);

        outbox.save(new OutboxMessage(
            UUID.randomUUID(),
            "PurchaseOrder",
            order.getId().toString(),
            "OrderPlacedV1",
            payload,
            clock.instant()
        ));

        // Stock is managed; save(stock) is not strictly required.
        // DB commit occurs at the Spring transaction proxy.
        return new OrderReceipt(
            order.getId(),
            order.getStatus().name()
        );
    }

    private void validate(PlaceOrderCommand command) {
        if (command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.requestKey() == null
                || command.requestKey().isBlank()
                || command.quantity() <= 0) {

            throw new IllegalArgumentException(
                "Invalid PlaceOrderCommand"
            );
        }
    }

    private void requireSameIntent(
            PurchaseOrder previous,
            PlaceOrderCommand command) {

        if (!previous.getSku().equals(command.sku())
                || previous.getQuantity()
                    != command.quantity()) {
            throw new IdempotencyKeyConflictException();
        }
    }
}
~~~

**TenantAccess**, **EventPayloadSerializer**, and custom exception classes are application abstractions to implement; this code illustrates service structure. Authorization must rely on authenticated identity, never trusting client-provided tenants.

Crucially, all DB actions execute **within a single transaction**:
- `stock.reserve` marks the managed entity dirty;
- `PurchaseOrder` is persisted;
- `OutboxMessage` is persisted;
- If any step or commit fails, the entire transaction rolls back under Spring transaction rules;
- An out-of-transaction publisher only reads committed outbox records.

### 5.7. Two requests with the same requestKey

The `findByTenantIdAndRequestKey` pre-check does not prevent races:
1. A sees `requestKey` absent;
2. B also sees `requestKey` absent;
3. Both A and B proceed;
4. One transaction commits;
5. The other is rejected by the `UNIQUE` constraint.

Never catch a database constraint violation and continue inside the failed transaction. Outside the transaction boundary, open a **fresh transaction** to re-read `requestKey`, verify matching intent, and return the committed result per idempotency policy.

### 5.8. Two requests with different requestKeys competing for stock

If two transactions both read `available=3` and both reserve `2`, checking `available` in Java alone is insufficient without DB isolation/versioning preventing lost updates. **`@Version`** detects the stale transaction and rolls it back, after which you can retry the entire use case (if safe) or return insufficient stock based on fresh state.

Another option is pessimistic locking or an atomic conditional `UPDATE`. These choices belong to concurrency strategy, not a reason to move commits into `StockRepository`.

### 5.9. Never publish event messages directly mid-transaction

Wrong:

~~~java
orders.save(order);
emailSender.sendOrderConfirmation(order); // Remote call.
outbox.save(message);
~~~

If the DB rolls back after sending the email, the customer receives confirmation for a nonexistent order. Use an outbox or an explicit after-commit dispatch policy; outbox is usually far more reliable when post-crash delivery guarantees are required.

## 6. Who Can Own the Transaction Boundary?

"Put transactions in the application service" is a common convention, yet the deeper goal is **keeping transactions where the unit of work is known**. Different code structures can achieve that goal.

### 6.1. Spring application service with `@Transactional`

~~~java
@Service
public class TransferService {

    @Transactional
    public TransferReceipt transfer(TransferCommand command) {
        // 1. Authorization
        // 2. Load accounts
        // 3. Domain transfer
        // 4. Save transfer record
        // 5. Outbox event
        // Commit after proxy invocation completes.
    }
}
~~~

Pros: readable with minimal boilerplate. Cons: the application service depends on Spring annotations, proxy semantics, and Spring transaction manager configuration.

### 6.2. A use-case executor/decorator

When the application core avoids framework dependencies:

~~~java
public interface PlaceOrderUseCase {
    OrderReceipt place(PlaceOrderCommand command);
}
~~~

The core implementation coordinates business logic; an infrastructure decorator wraps the transaction:

~~~java
public final class TransactionalPlaceOrder
        implements PlaceOrderUseCase {

    private final PlaceOrderUseCase delegate;
    private final UnitOfWork unitOfWork;

    public TransactionalPlaceOrder(
            PlaceOrderUseCase delegate,
            UnitOfWork unitOfWork) {
        this.delegate = delegate;
        this.unitOfWork = unitOfWork;
    }

    @Override
    public OrderReceipt place(PlaceOrderCommand command) {
        return unitOfWork.inTransaction(
            () -> delegate.place(command)
        );
    }
}
~~~

With interface:

~~~java
public interface UnitOfWork {
    <T> T inTransaction(Supplier<T> work);
}
~~~

**`Supplier`** belongs to `java.util.function`. The `UnitOfWork` implementation can use `TransactionTemplate`, JTA, or JPA resource-local transactions. The decorator handles the mechanics of opening/closing the transaction, while the use case still owns the **semantic scope**: all of `delegate.place` is one business transaction.

### 6.3. `TransactionTemplate` for explicit coordination

~~~java
public OrderReceipt place(PlaceOrderCommand command) {
    return transactionTemplate.execute(status -> {
        return orderCoordinator.placeInsideTransaction(command);
    });
}
~~~

`TransactionTemplate` opens/joins a transaction per the configured `PlatformTransactionManager`/propagation, committing or rolling back at the end of the callback. If an outer transaction exists, default propagation `REQUIRED` joins it rather than always starting a new one.

### 6.4. JTA/container-managed transactions

In Jakarta EE applications, transactions may be container-managed; `@Transactional` from Jakarta Transactions (a different package from Spring's) carries its own semantics. A unit of work can use a JTA transaction manager when resources are configured properly.

Never call resource-local `EntityTransaction.begin()` inside a JTA/container-managed transaction as if both mechanisms were the same.

### 6.5. Batch steps, message handlers, or schedulers

Sometimes the coordinator is:
- A Spring Batch chunk writer/step;
- A message handler processing a command;
- A scheduled job processing a partition;
- A CQRS command handler;
- A use-case facade calling multiple domain/repository services.

What matters is **owning the transaction around an identifiable unit of work**, not whether the class name ends in `Service`.

### 6.6. Can repositories carry transaction metadata?

Yes. A repository CRUD method needs a transaction when invoked standalone, and Spring Data JPA configures CRUD transaction defaults. Yet when coordinating multiple repositories, **an outer transaction at the higher-level caller** groups the steps into one commit.

Never drop `@Transactional` on repositories by default and ignore defining business boundaries in application orchestration.

## 7. How Does Spring `@Transactional` Work?

### 7.1. The Spring proxy opens and closes the transaction

In typical Spring proxy-based setups:

~~~text
Controller
   |
   v
Spring proxy of PlaceOrderService
   |
   +-- BEGIN / join transaction
   |
   v
PlaceOrderService.place() body
   |
   +-- Repository calls + managed changes
   |
   v
Return OrderReceipt
   |
   v
Spring transaction interceptor
   |
   +-- FLUSH/COMMIT or ROLLBACK
   |
   v
Caller receives result or exception
~~~

**Commit occurs after the method body returns**, inside the proxy transaction interceptor. Consequently, a `catch` block inside the method body will not necessarily catch exceptions that only surface at commit time.

### 7.2. `@Transactional` defaults

In Spring imperative transaction management:
- Default propagation is usually `REQUIRED`;
- Default isolation is `DEFAULT`, using the transaction manager/database choice;
- `readOnly` defaults to `false`;
- Timeout defaults to the transaction manager setting;
- `RuntimeException` and `Error` normally trigger rollback by default;
- Checked exceptions do not trigger rollback automatically under default rules unless configured.

Remember that this is **Spring transaction behavior**, not a universal Jakarta Persistence default. Newer Spring versions may add options; know your project's exact rules.

### 7.3. `REQUIRED` joins the caller's transaction

~~~java
@Transactional
public void placeOrder() {
    stockService.reserve();
    orderService.create();
}
~~~

If `reserve()` and `create()` are Spring beans with `@Transactional(REQUIRED)` invoked via proxies, they **join the outer transaction** rather than committing independently.

If the outer method lacks a transaction, each inner call may open and commit its own transaction, creating partial-commit risk.

### 7.4. `TransactionManager` must match the datasource

When a project has multiple `EntityManagerFactory` instances or datasources:
- Verify which transaction manager is selected;
- Verify which repositories bind to which persistence unit;
- Verify whether an outer `@Transactional` covers both DB operations;
- If two DBs use separate transaction managers, **a single local transaction manager is not atomic across both DBs**.

A `@Transactional` annotation is not magic for distributed atomicity across arbitrary resources.

### 7.5. Avoid placing `@Transactional` on interfaces blindly

Spring may read transaction metadata from interfaces or implementations depending on configuration and proxy mode; behavior also varies by version and enhancement mode. A clear convention is placing annotations on **concrete service methods/classes** managed by Spring.

### 7.6. Public methods and proxy semantics

In proxy mode, external calls to proxied methods are intercepted. Direct calls via `this` or `new Service()` bypass the proxy. Never infer a transaction is active solely because an annotation appears on the method.

### 7.7. Transaction contexts are normally thread-bound

Spring imperative/JPA transaction contexts usually bind to the current thread. Calling `@Async`, `CompletableFuture`, thread pools, or schedulers inside a method does not carry the transaction or JPA `EntityManager` onto the new thread.

Never share `EntityManager` across threads; never expect a `Future` executing on another thread to join the transaction just because it was spawned inside a `@Transactional` method.

### 7.8. Reactive and imperative transactions differ

Reactive transaction management in Spring uses the Reactor context rather than thread-bound imperative contexts. JPA `EntityManager` is a blocking/imperative API. Never treat reactive `@Transactional` + JPA as equivalent to Spring Data JPA imperative transactions; if using a reactive stack, design an appropriate resource/transaction model.

## 8. Proxy Pitfalls That Break Intended Transaction Boundaries

### 8.1. Self-invocation

~~~java
@Service
class OrderApplicationService {

    public void handle(PlaceOrderCommand cmd) {
        place(cmd); // Called on the same object.
    }

    @Transactional
    public void place(PlaceOrderCommand cmd) {
        // ...
    }
}
~~~

In proxy-based Spring, `handle()` calling `place()` on `this` can **bypass the transaction interceptor**. `place`'s transaction does not start just because the annotation is present.

Fixes:
- Place the transaction annotation on the public method called by external callers;
- Extract the transactional method to another Spring bean and call through its proxy;
- Use `TransactionTemplate` for explicit boundaries;
- Use an appropriate weaving mode if intentionally chosen and tested by the project.

### 8.2. Instantiating services manually with `new`

~~~java
OrderApplicationService service =
    new OrderApplicationService(...);

service.place(command);
~~~

The instance is not a Spring-managed proxy; transaction advice will not execute. With Spring, inject container-managed beans.

### 8.3. `private`/`final` methods and proxy limitations

JDK/CGLIB proxies have interceptability constraints. Standard class-based proxies cannot intercept `private` or `final` methods; JDK interface proxies require calls through the interface. Design clear transactional entry points and test them directly rather than relying on an annotation on a private helper.

### 8.4. Annotations on low-level helpers do not fix outer orchestration

A use case:

~~~java
public void checkout() {
    inventoryRepository.reduce(); // tx #1
    orderRepository.create();      // tx #2
}
~~~

If outer `checkout` is non-transactional, annotating the two inner methods with `@Transactional` does not create all-or-nothing atomicity. Put the boundary around **the entire checkout** when invariants require a joint commit.

### 8.5. `@Async` inside a transaction

~~~java
@Transactional
public void place(...) {
    orders.save(order);
    asyncEmailSender.send(order);
}
~~~

An async task can execute before commit and outside the transaction. It might read uncommitted DB state or send email even if the transaction rolls back. Use an outbox or after-commit policy instead of relying on thread-scheduling timing.

### 8.6. Lazy response serialization after transaction

If a service returns a JPA entity, the controller's serializer may access lazy fields after the transaction ends. Enabling Open Session in View is no reason to stretch transactions to response serialization. Instead, map to DTOs/projections inside a read unit of work with an appropriate fetch plan.

### 8.7. Test real transactions instead of checking for annotations

Tests must prove two repository updates roll back together when one step fails, rather than using reflection to assert `@Transactional` is present. An annotation can exist without being intercepted at runtime.

## 9. Rollback Rules: Which Failures Must Abort the Unit of Work?

### 9.1. Spring rolls back by default on unchecked exceptions

~~~java
@Transactional
public void place(...) {
    stock.reserve(quantity);
    orders.save(order);

    throw new IllegalStateException("unexpected");
}
~~~

When the exception exits the transactional proxy, the transaction normally rolls back. This is Spring's default rollback rule for `RuntimeException`.

### 9.2. Checked exceptions require an explicit policy

~~~java
@Transactional(rollbackFor = BusinessCheckedException.class)
public void place(...) throws BusinessCheckedException {
    // ...
}
~~~

Under Spring's traditional defaults, checked exceptions do not trigger rollback unless configured with an explicit rollback rule. If a use case throws a checked exception after modifying the DB and business rules require full rollback, configure `rollbackFor` or manage transactions programmatically.

Spring allows global rollback rules in some versions; never guess solely from checked/unchecked status if the project defines custom configurations.

### 9.3. Never catch and swallow exceptions

~~~java
@Transactional
public OrderReceipt place(...) {
    stock.reserve(2);

    try {
        orders.save(order);
    } catch (DataAccessException ex) {
        log.warn("Order save failed", ex);
    }

    return new OrderReceipt(...);
}
~~~

This code can return a successful result while the transaction is already rollback-only or the database failed. Never catch-and-continue when state is uncertain.

When mapping technical exceptions to domain/application failures, preserve the cause and **throw** an appropriate exception so the transaction manager rolls back.

### 9.4. Catching and rethrowing a custom exception

~~~java
try {
    orders.save(order);
} catch (DataIntegrityViolationException ex) {
    throw new OrderConflictException(ex);
}
~~~

If `OrderConflictException` extends `RuntimeException` and the failure occurs inside `try`, Spring normally rolls back. However, some errors **only surface at commit** after the method body returns, so this `catch` cannot intercept every constraint violation. Error mapping requires a suitable outer boundary.

### 9.5. Setting rollback-only when intentionally not throwing immediately

In some Spring flows you can call:

~~~java
TransactionAspectSupport.currentTransactionStatus()
    .setRollbackOnly();
~~~

However, this is a Spring-specific API that relies on running inside an interceptor-managed transaction. Use it only for an explicit rollback protocol; do not make it a habit in repositories. Clearer orchestration throws an application exception and lets the boundary roll back.

### 9.6. `UnexpectedRollbackException`

If an inner `REQUIRED` participant marks a shared transaction rollback-only, while the outer method catches the exception and returns normally, Spring may throw **`UnexpectedRollbackException`** at outer commit.

~~~text
Outer transaction BEGIN
  Inner REQUIRED:
    failure → mark rollback-only
  Outer:
    catches failure
    returns "success"
Outer commit:
  rollback instead → UnexpectedRollbackException
~~~

Do not treat `UnexpectedRollbackException` as an unrelated secondary bug; it usually indicates code attempted to commit a transaction already marked rollback-only.

### 9.7. State of the JPA context after a flush error

When a flush fails (UNIQUE, FK, deadlock, optimistic conflict):
- The transaction may be marked rollback-only;
- The DB transaction may be aborted;
- Managed entity state may no longer reflect committable DB state;
- Calling `em.clear` does not restore the transaction;
- Retrying requires a fresh transaction and context.

Never continue a write loop inside a failed transaction just because an exception was caught.

### 9.8. Errors do not prove the transaction rolled back

A connection drop right around `COMMIT` can leave the caller uncertain whether the DB committed. For critical operations, reconciliation and idempotency determine recovery. Never blindly retry payments or orders just because a `SQLException` was thrown.

## 10. Propagation: When Transactional Methods Call Other Transactional Methods

Spring defines propagation to decide whether a nested call **joins**, **creates**, **suspends**, or **requires** a transaction. Choosing propagation is not merely a technical optimization; it alters workflow atomicity.

### 10.1. `REQUIRED`: the common default

~~~java
@Transactional(propagation = Propagation.REQUIRED)
public void placeOrder(...) {
    // ...
}
~~~

- If a transaction exists, the method joins it.
- If none exists, a new transaction begins.

This is typically right for repository and application service participants inside a larger use-case transaction.

### 10.2. `REQUIRES_NEW`: an independent transaction

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAttempt(...) {
    // ...
}
~~~

- Suspends the current transaction if one exists;
- Opens a new transaction;
- Commits or rolls back independently;
- Resumes the outer transaction afterward.

This **can break all-or-nothing atomicity** if misused:

~~~text
Outer PlaceOrder tx A:
  reserve stock
  REQUIRES_NEW create order tx B → COMMIT B
  outbox fails → ROLLBACK A

Order committed while stock reservation rolled back.
~~~

That leaves inconsistent data when the model requires order and stock to remain atomic.

### 10.3. `REQUIRES_NEW` also increases connection pool pressure

An outer transaction may hold a JDBC connection; starting an inner `REQUIRES_NEW` can require a second connection. When many threads hold outer connections while waiting for inner connections, pool starvation or deadlock-like resource exhaustion can occur.

Use `REQUIRES_NEW` **only when an independent commit is genuinely intended by business rules**, such as an audit attempt that must persist even if the main transaction rolls back. For durable security/audit records, evaluate semantics, failure modes, consistency, and pool capacity.

### 10.4. `NESTED`: savepoints, not independent commits

~~~java
@Transactional(propagation = Propagation.NESTED)
public void attemptOptionalStep(...) {
    // ...
}
~~~

When the transaction manager supports savepoints, `NESTED` creates a nested scope that can roll back to a savepoint within one physical transaction. If the outer transaction rolls back, even "succeeded" nested work rolls back with it.

- **`NESTED` differs from `REQUIRES_NEW`**;
- Not every JPA transaction manager/provider setup supports savepoints across all JPA operations;
- Persistence context state after a JDBC savepoint rollback may not stay synchronized;
- Integration tests are required on the exact `PlatformTransactionManager`/driver.

Never use `NESTED` as a shortcut to swallow JPA flush exceptions and keep going when the `EntityManager`/context is no longer usable.

### 10.5. `MANDATORY`

~~~java
@Transactional(propagation = Propagation.MANDATORY)
public void appendOutbox(...) {
    // ...
}
~~~

Requires an existing transaction; fails if none is active. Useful for adapters/methods **forbidden to run standalone**, such as writing outbox rows that must share the business transaction.

However, putting `@Transactional(MANDATORY)` on every repository method does not express business intent or serve non-transactional callers well. Evaluate contracts and framework behavior.

### 10.6. `SUPPORTS`

If the caller has a transaction, it joins; otherwise, it executes without an actual transaction per manager semantics.

May fit certain read operations, but never use for writes requiring atomicity when a transaction might be absent.

### 10.7. `NOT_SUPPORTED` and `NEVER`

- **`NOT_SUPPORTED`:** runs without a transaction, suspending any active one.
- **`NEVER`:** throws if a transaction is active.

A remote or long-running task may occasionally need detaching from a DB transaction, yet never use `NOT_SUPPORTED` in a service writing multiple related DB tables just to avoid locks.

### 10.8. Propagation comparison table

| Propagation | When caller has no tx | When caller has tx | Main consideration |
|---|---|---|---|
| `REQUIRED` | Opens tx | Joins tx | Fits atomic use cases |
| `REQUIRES_NEW` | Opens tx | Independent, suspends outer | Breaks atomicity if overused |
| `NESTED` | Opens tx if needed | Savepoint if manager supports | Not an independent commit |
| `MANDATORY` | Error | Joins | For mandatory participants |
| `SUPPORTS` | No tx required | Joins | Writes may lack tx |
| `NOT_SUPPORTED` | No tx | Suspends outer | Breaks transactional scope |
| `NEVER` | Runs without tx | Error | Forbids joining a transaction |

### 10.9. Propagation changes what "success" means

An inner `REQUIRES_NEW` commits and the outer rolls back: the inner work remains in the DB. An inner `NESTED` succeeds and the outer rolls back: the nested changes still roll back. Always review the **commit scope**, not just the presence of an annotation.

### 10.10. Do not abuse `REQUIRES_NEW` to "work around" rollback-only

When an outer transaction fails, opening `REQUIRES_NEW` to persist a few records does not create business consistency. It may fit an incident log or compensation intent as part of a designed failure workflow, never as an ad-hoc trick to make errors disappear.

## 11. Isolation: Correct Boundaries Alone Are Not Enough for Concurrency

Local ACID transactions guarantee atomicity inside one DB, while the **isolation level** governs interactions between concurrent transactions. Proper boundaries alone do not stop lost updates, write skew, phantom rows, or duplicate requests.

### 11.1. A lost-update example

Initial stock `available=3`.

~~~text
Tx A                            Tx B
----                            ----
Read stock=3                    Read stock=3
Reserve 2 → local=1             Reserve 2 → local=1
UPDATE stock=1                  UPDATE stock=1
COMMIT                          COMMIT
~~~

Without proper concurrency control, the database ends with `available=1` despite accepting two orders totaling 4 units, violating inventory invariants.

### 11.2. `@Version` detects stale writes

~~~java
@Version
private Long version;
~~~

Providers attach the version to `UPDATE` conditions/dirty checking, causing a stale transaction to fail optimistic locking. Upon failure, roll back the whole use case so neither order nor outbox commits.

**Never retry only the stock `UPDATE`** when business decisions relied on stale data. Retries must re-read stock, recheck preconditions, and place the order in a **fresh transaction**.

### 11.3. Pessimistic locking

A repository can use JPA `LockModeType`:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("""
    select s
    from ProductStock s
    where s.tenantId = :tenantId
      and s.sku = :sku
    """)
Optional<ProductStock> lockForOrder(
    @Param("tenantId") String tenantId,
    @Param("sku") String sku
);
~~~

Pessimistic locking reduces concurrent modifications on a row, yet:
- Requires an active transaction;
- Can cause lock waits and deadlocks;
- Timeout semantics differ across DBs and providers;
- Does not replace permission or tenant checks;
- Long transactions hold locks longer;
- Does not automatically protect multi-row invariants lacking necessary locks.

### 11.4. Atomic conditional `UPDATE`

Another strategy is a predicated update:

~~~sql
UPDATE product_stocks
SET available = available - :qty,
    version = version + 1
WHERE tenant_id = :tenant
  AND sku = :sku
  AND available >= :qty;
~~~

followed by checking the affected row count. This illustrative SQL is DB-specific when executed as a native query; running outside the managed entity lifecycle requires handling **`@Version`, stale persistence contexts, and other write paths**.

Whichever locking strategy is chosen, the coordinator's transaction must still enclose the order and outbox writes.

### 11.5. Spring isolation settings

~~~java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void placeOrder(...) {
    // ...
}
~~~

`Isolation.READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`, etc. depend on the actual transaction manager and database; never assume identically named isolation levels exhibit identical phenomena across all DBMSs.

When a `REQUIRED` method joins an existing transaction, specifying a different isolation on the inner method **does not automatically upgrade the physical transaction's isolation**.

### 11.6. `Isolation.DEFAULT` and database defaults

Spring `Isolation.DEFAULT` uses the transaction manager/database default, which is not `READ_COMMITTED` on every DB. Never document a universal default isolation without checking the configured DB.

### 11.7. `SERIALIZABLE` does not eliminate the need for retries

Stronger isolation may cause the database to abort a transaction with a serialization failure. The application must roll back and consider a **bounded retry of the entire business unit of work** from fresh state, provided the operation is idempotent/safe.

### 11.8. Multi-row reads and write skew

An invariant like "at least one doctor on call" can break if two independent transactions both read two on-call doctors and each takes a different doctor off call; per-entity `@Version` does not prevent transactions from modifying two separate rows.

Domain-specific concurrency strategies are needed:
- `SERIALIZABLE` plus retry;
- Locking a shared coordination row;
- Database constraints or aggregate redesign;
- Atomic SQL or optimistic strategies covering the related set.

Even a well-placed transaction boundary still needs appropriate isolation and locking.

### 11.9. Lock ordering

Two transactions updating multiple `ProductStock` rows in opposite orders can deadlock:

~~~text
Tx A: lock SKU-A → wait for SKU-B
Tx B: lock SKU-B → wait for SKU-A
~~~

Acquire locks in a **consistent canonical order**, keep transactions short, avoid remote calls, and apply bounded retries on deadlock errors.

### 11.10. Transaction boundaries and tenant isolation

In multi-tenant applications, queries inside a transaction must still filter by tenant. `@Transactional` does not enforce row-level authorization. A transaction can be completely atomic while still updating the wrong tenant's data if repository queries omit filters.

## 12. Read Transactions, Consistency, and DTOs

### 12.1. Reading an entity

A simple `GET` might use:

~~~java
@Transactional(readOnly = true)
public ProductView getProduct(
        String tenantId, Long productId) {

    Product product = products
        .findByIdAndTenantId(productId, tenantId)
        .orElseThrow(ProductNotFoundException::new);

    return new ProductView(
        product.getId(),
        product.getName(),
        product.getPrice()
    );
}
~~~

The DTO is built inside the transactional read boundary; never leave the controller to serialize lazy JPA entity graphs outside the transaction.

### 12.2. `readOnly` is a hint, not authorization

Spring `@Transactional(readOnly=true)` is a hint/configuration for the framework and transaction manager; enforcement varies by DB and provider. Never treat it as a security control or guarantee that writes are rejected everywhere.

### 12.3. When a consistent snapshot is needed

A report:
1. Queries order totals;
2. Queries order counts;
3. Queries detail lists.

If all three queries must observe the same snapshot, configure an appropriate transaction/isolation or reporting snapshot strategy. Adding `readOnly` alone does not guarantee all queries see the same point-in-time snapshot across all isolation levels.

### 12.4. Read consistency vs. system-wide strong consistency

If a report aggregates across two databases or microservices, one local JPA read transaction cannot span both resources in one snapshot. Choose an explicit consistency model, event-lag reconciliation, or distributed coordination if truly needed.

### 12.5. DTO projection queries reduce footprint

Read services can query DTOs/projections directly instead of loading full entity graphs, reducing N+1 queries and avoiding leaking extra fields. Tenant and permission filters are still required in the query.

### 12.6. Do not stretch read transactions across remote calls

If a REST endpoint reads the DB and then calls a recommendation service taking several seconds, split the short DB read phase from the remote call when the consistency model allows. Never hold a DB connection or snapshot open waiting on remote calls just to avoid a separate service method.

### 12.7. Read-modify-write differs from read-only queries

A use case that reads stock and then deducts stock is a **write transaction** even though it begins with a `SELECT`. Never mark that workflow `readOnly=true` merely because the first step is a read.

### 12.8. Open Session in View does not define use-case transactions

OSIV keeps the persistence context open through view rendering/serialization, yet the transaction may already have ended. It does not replace `@Transactional` at the coordinator and can trigger out-of-unit-of-work queries, N+1s, or uncontrolled lazy loading. DTO mapping inside the read boundary is usually cleaner.

## 13. JPA Resource-Local: Application Manages begin/commit/rollback

Without Spring/JTA, an application creates `EntityManager` and manages `EntityTransaction` manually. This makes the **transaction boundary** wrapping multiple repository operations directly visible.

### 13.1. A unit of work sharing one `EntityManager`

~~~java
public OrderReceipt placeResourceLocal(
        EntityManagerFactory emf,
        PlaceOrderCommand command,
        String authorizedTenantId,
        EventPayloadSerializer serializer,
        Clock clock) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        ProductStock stock = em.createQuery(
            """
            select s
            from ProductStock s
            where s.tenantId = :tenant
              and s.sku = :sku
            """,
            ProductStock.class
        )
        .setParameter("tenant", authorizedTenantId)
        .setParameter("sku", command.sku())
        .getSingleResult();

        stock.reserve(command.quantity());

        PurchaseOrder order = PurchaseOrder.place(
            authorizedTenantId,
            command.requestKey(),
            command.sku(),
            command.quantity(),
            clock.instant()
        );
        em.persist(order);

        em.persist(new OutboxMessage(
            UUID.randomUUID(),
            "PurchaseOrder",
            order.getId().toString(),
            "OrderPlacedV1",
            serializer.orderPlaced(order),
            clock.instant()
        ));

        em.flush();
        tx.commit();

        return new OrderReceipt(
            order.getId(),
            order.getStatus().name()
        );
    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
~~~

This snippet requires a resource-local persistence unit, matching classes/imports, and custom business exceptions; it **does not replace** validation, authorization, idempotency handling, or retry policies. Its primary purpose is demonstrating:
- **One `EntityManager`** per unit of work;
- **One transaction** covering stock, order, and outbox;
- **One commit**;
- **Rollback on failure**;
- **Closing `EntityManager`** in `finally`.

### 13.2. Do not create a separate `EntityManager` and commit per repository call

Broken consistency when writes must be atomic:

~~~java
public void reserveStock() {
    EntityManager em = emf.createEntityManager();
    em.getTransaction().begin();
    // update stock
    em.getTransaction().commit();
    em.close();
}

public void saveOrder() {
    EntityManager em = emf.createEntityManager();
    em.getTransaction().begin();
    // insert order
    em.getTransaction().commit();
    em.close();
}
~~~

These are two separate transactions even against the same datasource. Atomic workflows need a **shared unit-of-work context and transaction**.

### 13.3. Repositories can receive `EntityManager` from a UnitOfWork

A resource-local architecture can:
1. Have `UnitOfWork` open the `EntityManager`;
2. Construct repository adapters bound to that `EntityManager`;
3. Have the application use case invoke adapters;
4. Have `UnitOfWork` flush/commit/roll back;
5. Close the context.

Never let individual adapters commit unilaterally when an outer use case coordinates atomicity.

### 13.4. Never share `EntityManager` across threads

JPA `EntityManager` is not thread-safe. Each request or job attempt needs its own context/transaction. Never store one static `EntityManager` and share it across the app.

### 13.5. Resource-local is not JTA

With a JTA-managed `EntityManager`, calling `em.getTransaction().begin()` is invalid under JPA semantics; transactions are governed by the container/JTA transaction manager. Pick one model matching your deployment.

### 13.6. Never auto-commit after every repository operation

If an adapter checks "no active transaction → begin + commit" on every save, a use case missing an outer boundary silently runs partial commits without failing loudly. A transaction port, `MANDATORY` contract, or use-case-level guardrail catches misuse early.

## 14. JTA and Multiple Persistence Units / Databases

### 14.1. A local database transaction has a specific scope

If `StockRepository` uses DataSource A and `OrderRepository` uses DataSource B, a transaction manager bound to A will not roll back SQL executed on B. Seeing `@Transactional` on the service can mislead developers into assuming all DB writes are atomic, when actual behavior depends on transaction infrastructure.

### 14.2. JTA/XA for distributed atomic transactions

With XA-capable resources, JTA can coordinate distributed transactions using prepare/commit protocols (such as two-phase commit). This requires:
- XA-capable JDBC datasources/resource managers;
- A supporting transaction manager;
- Recovery logs;
- Proper timeouts and resource enlistment;
- Operational handling for in-doubt transactions;
- Understanding overhead and failure modes.

JTA does not turn an HTTP payment gateway or SaaS API into an XA participant.

### 14.3. Two `EntityManagerFactory` instances with two local managers

~~~text
PlaceOrderService @Transactional(managerA)
  |
  +-- Stock JPA (DB A)  → inside tx A
  |
  +-- Order JPA (DB B)  → may run in a separate tx B
~~~

Never assume uniform atomicity. When modifying two DBs without distributed transactions, consider redesigning ownership, outbox, sagas, or eventual consistency.

### 14.4. One database with multiple schemas still needs scope verification

Two repositories may target two schemas in the same database via separate datasources/`EntityManagerFactory` instances. Actual atomicity depends on connection/transaction manager enlistment, not merely sharing a JDBC host URL.

### 14.5. The coordinator may own a saga instead of a transaction

When workflows genuinely span multiple services or databases, a **saga/workflow coordinator** manages steps, compensations, and idempotency; each step runs its own **local transaction** inside its owning service.

That still follows "keeping boundaries at the appropriate coordinator," organized at the **step level** rather than holding one database transaction across all steps.

## 15. What Should a Repository Contract Express?

### 15.1. Repositories should not become business orchestration layers

A clean interface:

~~~java
public interface PurchaseOrderRepository {
    Optional<PurchaseOrder> findByRequestKey(
        String tenantId,
        String requestKey
    );

    PurchaseOrder save(PurchaseOrder order);
}
~~~

It expresses reading and writing the aggregate. It should not call `StockRepository`, send emails, route payments, or commit a workflow-wide transaction.

### 15.2. Avoid self-committing repository helpers

Wrong:

~~~java
public void saveAndCommit(PurchaseOrder order) {
    em.persist(order);
    em.flush();
    em.getTransaction().commit();
}
~~~

Such helpers break joint orchestration with Stock/Outbox and are illegal when `em` is container/JTA/Spring-managed.

### 15.3. `saveAndFlush` does not mean commit

Spring Data JPA offers `saveAndFlush`, yet **flush is not commit**. It sends SQL to the DB early to surface constraint violations sooner, yet remains inside the active transaction and can still roll back.

### 15.4. Spring Data default transactions

Spring Data JPA repositories usually carry default transaction settings on inherited CRUD methods, while custom-declared query methods may require explicit `@Transactional` when transaction semantics demand it.

Inside an application service transaction, repository calls normally join the outer transaction when propagation matches. Never rely on per-repository defaults to achieve multi-repository atomicity.

### 15.5. Transaction annotations are not domain semantics

A method:

~~~java
@Transactional
public void saveOrder(PurchaseOrder order) {
    // ...
}
~~~

expresses a transaction mechanism, not **which business invariant requires atomicity**. The use-case coordinator is where the intent "stock reservation + order + outbox commit together" belongs and should be documented.

### 15.6. Repositories can encapsulate atomic SQL primitives

Some data operations genuinely require single-statement atomicity, such as:

~~~java
int decrementIfAvailable(
    String tenantId,
    String sku,
    int quantity
);
~~~

The repository adapter can implement this via a conditional `UPDATE`, yet that **does not transfer outer transaction ownership** from the use-case coordinator to the repository. The atomic primitive protects a local invariant; the coordinator still binds it to Order and Outbox in the shared transaction.

### 15.7. What should a repository return on errors?

A repository can propagate JPA/provider exceptions for the infrastructure boundary to translate into stable application failures. Never:
- Catch every exception and return `Optional.empty`;
- Return `null` when the database is unavailable;
- Roll back the outer transaction and continue as if successful;
- Disguise a SQL integrity violation as a fake `NoResultException`.

Let the application decide recovery by distinguishing **business absence** from **persistence failure**.

### 15.8. Repository ports and `@Transactional`

When the domain/application core uses pure Java repository interfaces, keep `@Transactional` out of the port. Keep transaction boundaries in the application adapter or decorator per use case.

In Spring Data JPA apps using repository interfaces directly, transaction metadata may be present. The key is preventing annotations from creating **unintended commits** and never assuming internal repository annotations cover the whole workflow.

## 16. Outbox: Keep DB Writes Atomic, Move Side Effects Out of the Transaction

### 16.1. Why sending messages directly inside a transaction is dangerous

~~~java
@Transactional
public OrderReceipt place(...) {
    orders.save(order);
    kafkaTemplate.send("orders", event); // Not a DB COMMIT.
    return receipt;
}
~~~

If Kafka receives the message and the DB subsequently rolls back, consumers process a nonexistent Order. Conversely, if the DB commits and the broker send fails, the workflow drops the event.

### 16.2. Transactional outbox

~~~text
PlaceOrder transaction
  |
  +-- UPDATE stock
  +-- INSERT order
  +-- INSERT outbox
  |
  COMMIT
        |
        v
Publisher reads committed outbox rows
        |
        v
Publish to Kafka / message broker
        |
        v
Mark published / retries
~~~

Sharing a transaction between the outbox row and entity writes guarantees that **whenever the database commits, the intent to emit the event is saved**. A publisher can retry after crashes.

### 16.3. Outbox does not guarantee exactly-once delivery

A publisher can:
1. Publish a message successfully;
2. Crash before marking the outbox row published;
3. Restart;
4. Re-publish the message.

Consumers need idempotency/deduplication by `eventId`. Outbox typically provides **at-least-once delivery**, not automatic end-to-end exactly-once processing.

### 16.4. Never put a JPA entity in the payload

Use an event DTO:

~~~java
public record OrderPlacedEventV1(
    UUID eventId,
    UUID orderId,
    String tenantId,
    String sku,
    int quantity,
    Instant occurredAt
) {}
~~~

Select fields matching consumer trust boundaries, omit unnecessary sensitive data, and version the schema. Outbox does not automatically enforce authorization or PII protection.

### 16.5. Publishers must not keep the order-placement transaction open

The publisher runs post-commit in a separate workflow. Never block on Kafka acknowledgments inside `PlaceOrder`'s `@Transactional` method, as that extends DB transactions and entangles failure modes.

### 16.6. Can after-commit callbacks be used?

Spring offers transaction synchronization and transactional event listeners by phase. For non-critical notifications, after-commit dispatch may work, yet has a crash gap:
- DB commit succeeds;
- Process crashes before the callback sends the message.

When **durable event delivery** is required, outbox beats plain in-memory after-commit callbacks.

### 16.7. Never run outbox writes in an independent commit

If `OutboxRepository` uses `REQUIRES_NEW` and commits separately from the Order transaction, outbox rows can persist even if the order fails or rolls back. The essence of outbox is sharing **the same atomic transaction**, not merely having a table named `outbox`.

## 17. Long Workflows, Sagas, and Compensation

### 17.1. Never hold local transactions across external calls

An order fulfillment flow:

~~~text
PlaceOrder
   |
   v
DB transaction A:
  reserve stock
  create order PENDING_PAYMENT
  write outbox
  COMMIT
   |
   v
Payment worker calls payment gateway
   |
   +-- Success:
   |      DB transaction B:
   |        mark PAID
   |        write outbox
   |        COMMIT
   |
   +-- Failure:
          DB transaction C:
            release stock reservation
            mark PAYMENT_FAILED
            write outbox
            COMMIT
~~~

Each local transaction protects one step's invariants. The overall workflow is not ACID in a single transaction, instead relying on a state machine and compensations.

### 17.2. Compensation is not rollback

Once transaction A commits, transaction C cannot call `tx.rollback()` to undo A. Compensation is a **new business action**, such as releasing a reservation or issuing a refund, and can itself fail or require retries.

Verify:
- Whether compensation is idempotent;
- Whether subsequent state transitions already happened;
- Whether auditing is complete;
- How double refunds are prevented;
- How manual intervention is handled.

### 17.3. Saga orchestration and choreography

- **Orchestration:** a workflow coordinator drives steps, tracks state/retries, and triggers compensations.
- **Choreography:** services react to events and perform local state transitions.

Both require clear local transaction ownership in each service; never wrap cross-service calls in `@Transactional` assuming distributed ACID.

### 17.4. Step states must be durable

If a worker sends a payment request and crashes before receiving the response, the outcome is unknown. Use a `paymentId`/idempotency key, query provider status, bound retries, and run reconciliation. A local DB transaction cannot eliminate network ambiguity.

### 17.5. Transaction boundary of an outbox consumer

A consumer handling an `OrderPaid` event:
1. Check whether `eventId` was already processed;
2. Load Order within tenant scope;
3. Apply domain transition if valid;
4. Save state;
5. Record processed-event marker and any outgoing outbox row;
6. Commit;
7. Acknowledge the broker message per policy.

Acking before commit risks losing messages on DB failures. Committing before acking risks redelivery on crashes. **Idempotency** handles duplicate delivery.

### 17.6. Never trigger external side effects inside JPA lifecycle callbacks

`@PrePersist`/`@PostPersist`/`@PostUpdate` can run before commit or at flush time; they do not signal confirmed database commits. Sending emails or charging cards from entity listeners can fire side effects even when the transaction rolls back. Use domain events and outbox/after-commit workflows instead.

### 17.7. Transaction decorators for workflow steps

An application core can expose:
- `PlaceOrderUseCase` (local transaction A);
- `RecordPaymentResultUseCase` (local transaction B);
- `ReleaseReservationUseCase` (local transaction C).

Each use case carries its own transaction decorator or annotation. The saga coordinator never holds a transaction open while waiting for payment.

## 18. Batch Jobs: Transaction Per Chunk When Business Rules Permit

### 18.1. One transaction for 1 million rows is often too long

The JPA persistence context retains managed entities; the DB transaction holds locks, logs, and snapshots per DB semantics. Importing 1 million `ProductUpdate`s in one `@Transactional` method consumes heavy memory, stretches transaction lifetimes, and makes rollbacks costly.

### 18.2. Chunk-oriented processing

~~~text
Job coordinator (no long-lived outer tx)
   |
   +-- Chunk#1 → transaction A → commit
   |
   +-- Chunk#2 → transaction B → commit
   |
   +-- Chunk#3 → transaction C → rollback on failure
   |
   +-- checkpoint / resume
~~~

This is **partial commit by design**. If business rules demand all-or-nothing across the entire file, this pattern is unsuitable without staging/finalization or another compensation model.

### 18.3. Splitting Spring services into coordinator and writer

~~~java
@Service
public class ImportCoordinator {

    private final ProductChunkWriter writer;

    public ImportCoordinator(ProductChunkWriter writer) {
        this.writer = writer;
    }

    public long run(Iterator<ProductInput> source, int chunkSize) {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize");
        }

        long committed = 0;

        while (source.hasNext()) {
            List<ProductInput> chunk = new ArrayList<>();

            while (source.hasNext()
                    && chunk.size() < chunkSize) {
                chunk.add(source.next());
            }

            committed += writer.writeChunk(chunk);
        }

        return committed;
    }
}
~~~

Writer in a separate bean:

~~~java
@Service
public class ProductChunkWriter {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int writeChunk(List<ProductInput> inputs) {
        for (ProductInput input : inputs) {
            em.persist(Product.from(input));
        }

        em.flush();
        return inputs.size();
    }
}
~~~

The example assumes `Product.from(input)` enforces domain/validation rules. When invoked via the Spring proxy with **no active outer transaction**, each `writeChunk` call commits its own transaction.

### 18.4. `@Transactional` on the coordinator changes semantics

If `coordinator.run` also has `@Transactional(REQUIRED)`, every `writer.writeChunk(REQUIRED)` **joins the coordinator's transaction** rather than committing per chunk, defeating chunking.

Never inspect only the writer's annotation; verify the actual physical transactions and test partial commits.

### 18.5. `TransactionTemplate` per chunk

A coordinator can call `TransactionTemplate.execute` per chunk instead of invoking a `@Transactional` bean. Still, `REQUIRED` joins an outer transaction if one exists. Pick policies per business needs and ensure callers do not wrap an unwanted outer transaction.

### 18.6. `flush`/`clear` do not create per-chunk commits

~~~java
em.persist(...);
em.flush();
em.clear();
~~~

remains inside a single transaction unless a new commit/transaction boundary exists. `flush` syncs pending SQL and `clear` detaches managed entities; never present them as durable checkpoints.

### 18.7. Checkpoints and idempotency

For long chunked imports:
- Track `importRunId` and `chunkId`;
- Checkpoint after commit or inside the same DB transaction;
- Use unique constraints to block duplicates;
- Pin the source file/version;
- Handle unknown commit outcomes;
- Quarantine invalid rows;
- Retry transient failures in a fresh transaction.

An exception on chunk 20 does not roll back the 19 previously committed chunks.

### 18.8. Spring Batch owns its own chunk transactions

Spring Batch manages item readers, processors, writers, and chunk transaction boundaries per step configuration. Understand that it owns the **chunk transaction**, avoiding conflicting outer `@Transactional` wrappers or `REQUIRES_NEW` calls that distort skip/retry semantics.

## 19. Message Handlers: Transactions and Acknowledgments

### 19.1. One message as a potential unit of work

~~~text
Receive OrderRequested event
  |
  v
Validate source + eventId
  |
  v
BEGIN DB transaction
  - check processed-event key
  - reserve stock
  - create order
  - insert outbox
  - mark event processed
COMMIT
  |
  v
ACK broker message
~~~

Messages can be redelivered after crashes. **Idempotency by event ID** is required, not just transactions.

### 19.2. Acking before commit risks data loss

If a consumer acks and the DB commit subsequently fails, the broker drops the message while the DB retains no effect.

### 19.3. Acking after commit can produce duplicate delivery

If the DB commits and the process crashes before acking, the broker redelivers. Enforce `UNIQUE(processed_event_id)` or an equivalent deduplication check inside the same DB transaction.

### 19.4. Broker transactions do not synchronize automatically with JPA transactions

Kafka transactions and AMQP acknowledgments have distinct semantics. Never assume `@Transactional` makes Kafka and the database atomic together unless dedicated coordination is configured and its guarantees and failure windows are understood.

### 19.5. Error retry policy

- Invalid payload or permanent business failure → reject/quarantine/DLQ per policy;
- Deadlock/serialization failure → bounded retry in a fresh transaction;
- Database unavailable → retry with backoff;
- Unknown commit outcome → inspect processed marker;
- Duplicate event ID → return/ack idempotently.

Never catch all exceptions and ack as success.

### 19.6. Do not open a transaction while waiting for the next message

A worker should not open a DB transaction and wait on a queue to accumulate a batch. Gather the batch by size/time window first per broker policy, then open the transaction when ready to process a unit of work.

## 20. Cross-Aggregate Orchestration and DDD

### 20.1. Aggregate boundaries do not automatically match transaction boundaries

In DDD, aggregates protect internal invariants. Transactions often modify **one aggregate**, yet use cases such as stock reservation + order creation may need to coordinate multiple aggregates or tables depending on design.

There is no absolute rule that "one Repository equals one transaction." Evaluate real consistency requirements and service ownership.

### 20.2. Domain services differ from application services

- **Domain service:** handles business rules not naturally belonging to a single entity, without managing persistence transactions.
- **Application service:** coordinates use cases, authorization, repositories, transactions, and domain events.

Class names may vary, yet clear roles keep transaction managers out of domain rules.

### 20.3. When to split transactions instead of forcing multi-aggregate writes

When two bounded contexts own separate databases or have distinct ownership, forcing them into one transaction increases coupling. Choose eventual consistency and workflow events when the business permits it.

### 20.4. When transactions must NOT be split

If the rule states "every ledger transfer writes two balanced entries and a transaction record" inside the same ledger DB, both legs belong in one atomic unit. Committing the debit before the credit is wrong even across two repositories.

### 20.5. Example money transfer transaction

~~~java
@Transactional
public TransferReceipt transfer(TransferCommand cmd) {
    authorization.requireTransfer(cmd);

    Account debit = accounts.lockById(cmd.fromId());
    Account credit = accounts.lockById(cmd.toId());

    debit.withdraw(cmd.amount());
    credit.deposit(cmd.amount());

    Transfer transfer = transfers.save(
        Transfer.record(cmd)
    );

    outbox.append(TransferRecorded.from(transfer));
    return TransferReceipt.from(transfer);
}
~~~

This is a conceptual example; lock ordering, tenant checks, money/currency invariants, idempotency keys, legal rules, and reconciliation are all needed. All database writes must be atomic if the business defines a ledger transfer that way.

### 20.6. Avoid repositories calling other repositories "for convenience"

An `OrderRepository` invoking `StockRepository` and `PaymentRepository` becomes a disguised application service, blurring boundaries and hurting testability. Put cross-repository orchestration in the use-case coordinator and keep repositories focused on persistence.

### 20.7. Do not turn the application service into the home of all domain rules

The application service should invoke domain methods like `stock.reserve()`, `account.withdraw()`, and `order.place()` instead of mutating public entity fields directly. Owning the transaction does not mean moving business invariants into the service.

## 21. Security and Multi-Tenancy in Transactional Use Cases

### 21.1. Transactions do not grant authorization

A `@Transactional` method can be atomic yet insecure if it loads a Product by ID without tenant filtering. Apply authorization before and inside required repository queries.

### 21.2. Trusted tenant context

Tenant IDs must come from verified authenticated principals or service identities, never blindly from JSON payloads or path parameters. Input DTOs should omit internal owner fields that callers must not control.

### 21.3. Tenant-scoped repository methods

~~~java
Optional<ProductStock> findByTenantIdAndSku(
    String tenantId,
    String sku
);
~~~

Even if `ProductStock#123` exists, a caller in another tenant must not alter its `available` count. Query scoping reduces IDOR/BOLA risks.

### 21.4. Do not check permissions too late

Broken flow:
1. Load and mutate managed `ProductStock`;
2. Persist `PurchaseOrder`;
3. Emit event;
4. Check tenant permission last.

Even if an exception rolls back the DB, earlier external side effects may already have occurred. Enforce authorization before side effects and include scope predicates in DB queries.

### 21.5. Validate all foreign references

Orders reference `customerId`, `productSku`, and `warehouseId`: every reference must be verified against tenant, ownership, and business visibility. Transactions do not verify cross-tenant FKs automatically.

### 21.6. Use tenant-scoped unique constraints

~~~sql
UNIQUE (tenant_id, request_key)
~~~

allows two tenants to use identical `requestKey`s without colliding when business rules allow it. Schemas must also guard cross-tenant relations; a foreign key on `product_id` alone without tenant alignment may not guarantee isolation.

### 21.7. Server-side actor auditing

`createdBy`, `approvedBy`, and `transferredBy` must come from authenticated context, not raw requests. If audit records must be atomic with writes, store them in the same transaction or outbox. External audit logs have separate failure semantics.

### 21.8. Read-only is not a permission

`@Transactional(readOnly=true)` does not ensure callers only read their own data, and `@Version` does not stop unauthorized updates. Authorization is a distinct responsibility.

## 22. Exception Translation: Place It Properly to Preserve Transactions

### 22.1. Error layers

~~~text
Database constraint/deadlock
        |
        v
SQLException / driver
        |
        v
JPA provider exception
        |
        v
PersistenceException / RollbackException
        |
        v
Spring DataAccessException (if translated)
        |
        v
Application error category
        |
        v
HTTP/message retry policy
~~~

Database errors can emerge at `persist`, `flush`, or `commit`. The transaction boundary must propagate failures properly to trigger rollback.

### 22.2. Repositories must not turn every error into "not found"

Wrong:

~~~java
public Optional<ProductStock> find(...) {
    try {
        return query(...);
    } catch (RuntimeException failure) {
        return Optional.empty();
    }
}
~~~

A connection timeout becomes masked as "SKU does not exist." Corruption or outages must never become business-empty results.

### 22.3. Spring `DataIntegrityViolationException` is not always a duplicate key

It can represent `UNIQUE`, `FK`, `NOT NULL`, `CHECK`, and other integrity failures. Never catch every `DataIntegrityViolationException` and blindly throw `DuplicateOrderException`.

### 22.4. JPA `OptimisticLockException` differs from unique violations

Optimistic conflicts reflect stale entity versions; do not handle them by looking up duplicate SKUs. Retries must reload fresh state and reapply the business command in a new transaction.

### 22.5. Commit-time exceptions need an outer error handler

When the Spring proxy throws at commit after the method body returns, a `try/catch` inside the service body cannot intercept it. HTTP controller advice, application interceptors, or an outer transaction decorator can classify the failure properly.

### 22.6. Inspect root causes at the infrastructure boundary

`SQLException` `SQLState`, vendor codes, and provider constraint names are useful diagnostic details. Yet the domain/application error contract should expose stable categories like:
- `INSUFFICIENT_STOCK`;
- `DUPLICATE_REQUEST`;
- `ORDER_CONFLICT`;
- `OPTIMISTIC_CONFLICT`;
- `TRANSIENT_TRANSACTION_FAILURE`;
- `DATABASE_UNAVAILABLE`.

Never leak PostgreSQL `SQLState` or Hibernate exception classes across domain services.

### 22.7. Retries belong outside failed transactions

When deadlock or serialization failures occur:
1. Transaction A rolls back;
2. Back off outside any transaction;
3. Start transaction B with a fresh context;
4. Re-read state;
5. Reapply business intent;
6. Commit if valid.

Never retry `stock.reserve()` repeatedly inside a broken `EntityManager`/context.

### 22.8. Idempotency resolves unknown commit outcomes

If the connection breaks during commit, you cannot assume the DB did not create the Order. Before retrying, check `requestKey`/`eventId` against committed state in a fresh transaction. Never trigger a second order or payment solely because a `SQLException` was received.

## 23. Transaction Performance and Duration

### 23.1. Keep transactions short, yet consistently complete

The goal is not the smallest possible transaction, but **the smallest transaction satisfying business invariants**. Cutting transactions too small causes partial commits; making them too wide increases connection and lock contention.

### 23.2. Resources held during long transactions

- JDBC connections;
- Row/table locks depending on SQL and isolation;
- MVCC snapshots and version visibility;
- Transaction logs / undo / WAL;
- Persistence context and managed entities;
- Dirty-checking snapshots;
- Pending SQL batches;
- Timeouts and deadlock exposure;
- Threads/worker capacity in imperative apps.

Databases differ in how long they retain each lock type until commit, yet long transactions should always be measured and minimized.

### 23.3. Avoid network calls inside database transactions unless strictly required

~~~java
@Transactional
public void place(...) {
    stock.reserve(2);
    remotePricingService.calculate(...); // May be slow.
    orders.save(order);
}
~~~

When price calculation can run independently without holding locks over a snapshot:
1. Compute and validate data before the transaction;
2. Open the transaction;
3. Reload and recheck critical current state;
4. Write to DB;
5. Commit;
6. Execute post-commit/outbox side effects.

Never hold a stock row lock while waiting on a remote network service.

### 23.4. Pre-validation outside transactions can go stale

Moving all checks outside transactions is not always valid: a pre-check showing `stock.available=3` can change before the transaction begins. Input format checks belong outside transactions; **state-dependent checks** must re-run inside the transaction or rely on atomic predicates/locking.

### 23.5. JDBC batching and flush/clear differ from commit

In bulk JPA imports, flushing and clearing every 500 entities bounds persistence context memory. Yet if one `@Transactional` method wraps the whole file, it remains one DB transaction; lock lifetimes and rollback scope do not shrink.

Hibernate JDBC batch size is a separate optimization, not a unit-of-work definition.

### 23.6. N+1 reads inside write transactions

If `PlaceOrderService` loads Product, Category, and Supplier via lazy getters in a loop, each relation triggers SQL SELECTs, lengthening the transaction. Use deliberate fetch plans, projections, or queries to shorten lock hold times.

### 23.7. Connection pools and `REQUIRES_NEW`

Concurrent transaction count, transaction durations, and nested `REQUIRES_NEW` connections directly impact pool saturation. When outer threads hold connections while waiting for inner connections, unconstrained `REQUIRES_NEW` can stall the whole system.

### 23.8. Timeouts exist at multiple layers

Common timeout layers:
- Connection pool acquisition timeout;
- JDBC query/statement timeout;
- Database lock timeout;
- Database statement timeout;
- Spring transaction timeout;
- HTTP request deadline;
- Downstream network timeout.

A timeout alone does not indicate whether the transaction rolled back, committed, or can be retried. Record both the layer and transaction outcome.

### 23.9. Log transaction boundaries with structured data

An internal log event might capture:
- `useCase=placeOrder`;
- `transactionScope=orderPlacement`;
- `attempt=1`;
- `outcome=COMMITTED/ROLLED_BACK/UNKNOWN` when verifiable;
- `durationMs`;
- `SQLState`/error category on failure;
- `traceId`/`requestId`;
- Redacted/minimized tenant code if needed.

Never log raw passwords, payment details, or full entity graphs. Never log `outcome=COMMITTED` before the transaction manager confirms commit succeeded.

### 23.10. Useful metrics to track

| Metric | Purpose |
|---|---|
| `transaction_duration_ms` p50/p95/p99 | Spot overly long transactions |
| `db_connection_acquire_ms` | Pool starvation |
| `db_lock_wait_ms` | Lock contention |
| `transaction_rollback_total{category}` | Failures and invariant rejections |
| `optimistic_lock_conflict_total` | Concurrent stale writes |
| `deadlock_total` | Lock-ordering issues |
| `sql_statement_count` | N+1 and query overhead |
| `outbox_pending_count` | Event publisher lag |
| `idempotency_conflict_total` | Duplicate/mismatched requests |
| `unknown_commit_outcome_total` | Cases needing reconciliation |
| `retry_attempts_total` | Retry storms |
| `batch_chunk_commit_total` | Partial batch progress |

Avoid high-cardinality metric labels such as `requestKey`, `orderId`, or raw SQL.

## 24. Anti-Patterns and Why They Fail

| Anti-pattern | Likely consequence | Alternative |
|---|---|---|
| Every `repository.save` commits | Partial DB state | Use-case transaction |
| `@Transactional` only on repos | Workflow lacks atomicity if no outer tx | Coordinator boundary |
| `@Transactional` on private helper | Proxy does not intercept as expected | Public entry point / decorator |
| `this.method()` self-invocation | Bypasses Spring transaction proxy | Separate bean / `TransactionTemplate` |
| `new Service()` instead of Spring bean | No advice/proxy | Inject managed bean |
| `REQUIRES_NEW` on every save | Separate commits and pool exhaustion | `REQUIRED` in outer tx |
| Using `NESTED` as independent commit | Misunderstands savepoints | `NESTED` only when manager supports |
| Catch `PersistenceException` and return success | Masks rollback-only | Propagate/translate failure |
| Catching commit exceptions only inside body | Commit errors surface outside `try` | Outer error boundary |
| Retrying every `SQLException` | Permanent constraint errors fail repeatedly | Classify + bounded retry |
| Retrying on failed `EntityManager` | Context/DB tx unusable | Roll back, fresh transaction |
| Retrying stale `@Version` snapshot | Overwrites or repeats failures | Reload/recompute business intent |
| Assuming `flush` means `commit` | Premature success reporting | Return past transactional proxy |
| Calling `em.clear` instead of rollback | DB changes remain unrolled-back | Transaction manager rollback |
| Email/API call inside transaction | Long locks / un-rolled-back side effects | Outbox / after-commit |
| Kafka send before DB commit | Event emitted for nonexistent state | Outbox + idempotent consumers |
| `OutboxRepository` `REQUIRES_NEW` | Outbox and order not atomic | Share business transaction |
| Stretching JPA `@Transactional` over HTTP calls | No local distributed ACID | Saga/workflow |
| Unclear JTA config assumed multi-DB atomic | Partial commits | XA or redesign |
| `@Transactional(readOnly=true)` for writes | Provider/DB-dependent failures | Explicit write transaction |
| OSIV acting as transaction boundary | Queries outside use case | DTOs inside read transaction |
| Query missing tenant filter | Atomic yet unauthorized | Tenant-scoped queries |
| Checking stock outside tx then writing | Race / lost update | Recheck/lock/atomic SQL |
| Missing `@Version`/lock/constraints | Concurrent writes break invariants | Concurrency controls |
| Treating `@Version` as removing need for idempotency | Requests can still be resent | Unique request key + reconciliation |
| Catching DB error and returning `Optional.empty` | Outages become "not found" | Typed errors |
| `@Transactional` test always rolling back | Fails to test real commit path | Separate-transaction integration tests |
| Treating batch `flush/clear` as checkpoints | Rows not committed yet | Transaction-per-chunk / checkpoints |
| ACKing message before DB COMMIT | Message loss | Ack per outcome + idempotency |
| ACKing after commit without dedupe | Duplicate processing | Processed-event marker |
| Remote call while holding row locks | Contention and timeouts | Split workflow steps |
| Committing tx then saving checkpoint outside DB | Crash gap | Atomic checkpoint / reconciliation |
| Confusing permissions with transactions | Unauthorized atomic writes | Auth + resource scoping |
| Relying solely on happy-path unit tests | Misses rollback edge cases | Integration tests with fault injection |

### 24.1. Transaction annotations do not replace architecture

A codebase can be littered with `@Transactional` and still suffer from:
- Missing outer transactions;
- Unexpected propagation;
- DB resources under different managers;
- External events sent pre-commit;
- Retries inside broken contexts;
- Broken tenant authorization;
- Concurrency races.

Therefore, code reviews must trace **use-case state transitions and commit/rollback scope**, rather than counting annotations.

### 24.2. Repositories should not decide to send emails

If `ProductRepository.save` both INSERTs and sends notifications, the side effect is not transactionally atomic with the DB; the data access layer couples to workflows, complicating testing and publisher changes. Move event intent to application/outbox.

### 24.3. Catching and "recovering" with a new save is dangerous

If an Order INSERT fails on `UNIQUE`, the transaction may already be rollback-only. Calling `repository.save(existing)` inside `catch` may fail to commit. For idempotent duplicate requests, **let the failed transaction end**, then read existing state in a fresh transaction.

### 24.4. Never use boolean return values to mask DB errors

A `save` returning `false` like "not found" prevents services from distinguishing:
- Business conflict;
- Connection failure;
- Constraint mismatch;
- Optimistic lock failure.

Define explicit result or exception categories instead of swallowing infrastructure errors.

## 25. Testing Transaction Boundaries: Observe the Database After Commit/Rollback

### 25.1. Unit-testing service logic is insufficient

Mocking `StockRepository`, `OrderRepository`, and `OutboxRepository` verifies call ordering and branches. Mocks **do not prove**:
- A real transaction opened;
- Repositories joined the same physical transaction;
- The database rolled back all writes;
- Commit-time constraint violations behave properly;
- `@Version` stops lost updates;
- `REQUIRES_NEW` commits separately.

Integration tests with a real JPA provider and database (or equivalent environment) are required.

### 25.2. Testing atomicity for `PlaceOrder`

Use PostgreSQL/Testcontainers or a production-like DB. Seed `ProductStock.available=10`.

Success scenario:
1. Invoke `PlaceOrderService.place` with `quantity=2`;
2. Let the method invocation complete through the Spring proxy;
3. Open a fresh read transaction/context;
4. Assert `available=8`;
5. Assert `PurchaseOrder` exists;
6. Assert the matching `OutboxMessage` exists.

Failure scenario:
1. Force outbox persist/flush/commit to fail (via constraint or controlled fault);
2. Invoke `PlaceOrderService.place`;
3. Assert the propagated exception;
4. Read the DB from a fresh context/transaction;
5. Assert stock remains `10`;
6. Assert no `PurchaseOrder` exists;
7. Assert no `OutboxMessage` exists.

Ensure fault injection occurs **before commit** of the same transaction, rather than mocking an exception thrown after the DB already committed and claiming rollback worked.

### 25.3. Testing that repositories do not commit prematurely

An outer transaction:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    stock.reserve(2);
    orders.save(order);
    outbox.save(message);

    status.setRollbackOnly();
});
~~~

Query the DB in a new transaction afterward; none of the changes may exist. This snippet requires proper context/repository calls and real fixtures, rather than assuming a `stock` loaded beforehand is managed.

### 25.4. Testing the `@Transactional` proxy path

Call the service as an injected Spring bean from the application context and verify real atomicity. Never `new` the service manually. For self-invocation regressions, test both paths:
- Calling the transactional method through the proxy → transaction behaves as expected;
- Calling `this.transactionalMethod()` from another method in the same object → behavior may diverge.

The goal is catching bypassed transaction boundaries caused by refactors.

### 25.5. Testing checked-exception rollback rules

Write an operation modifying the DB and throwing a custom checked exception. Compare:
- `@Transactional` default rollback rules;
- `@Transactional(rollbackFor = CustomCheckedException.class)`.

Assert DB state after invocation. Do not stop at asserting the exception was thrown; verify commit outcomes.

### 25.6. Testing rollback-only and `UnexpectedRollbackException`

Have an inner `REQUIRED` participant fail and mark the transaction rollback-only; have the outer method catch it and return normally. Assert the outer transaction does not commit and the caller receives the expected rollback signal. This catches "swallow error and return success" bugs.

### 25.7. Testing `REQUIRES_NEW` vs. `REQUIRED`

Scenario:
- Outer tx modifies stock;
- Inner `REQUIRES_NEW` method writes audit;
- Outer rolls back.

Assert the audit persists if the inner commit succeeded and the contract permits it, while stock rolls back. Switching to `REQUIRED` rolls back both audit and stock. **This demonstrates propagation semantics**, not a recommendation to use `REQUIRES_NEW` for auditing everywhere.

### 25.8. Testing `NESTED` only on supporting transaction managers

When using `JDBC`/`DataSourceTransactionManager` and savepoints, test that rolling back a nested scope leaves outer changes intact; with JPA providers, inspect persistence context state after savepoint rollback. Never assume identical `NESTED` behavior across managers by name alone.

### 25.9. Testing constraint violations at flush and commit

A SQL constraint:
- Can fail at `em.flush()`;
- Can fail at commit, especially deferred constraints;
- Can be wrapped in `RollbackException` or Spring translations.

Test at the outer invocation boundary and assert final DB state rather than hardcoding a fixed `getCause()` depth.

### 25.10. Testing concurrency with two `EntityManager`s

Seed stock `available=3`. Have two transactions load the same version and reserve `2`; commit one first, then let the second flush/commit:
- With `@Version` working, the stale transaction must fail or retry per policy;
- Two orders must not succeed while stock decreases only once;
- After rollback, neither the Order nor Outbox from the failed transaction exists.

Use two independent `EntityManager`s/transactions/connections coordinated with `CountDownLatch`/`CyclicBarrier`, never sharing an `EntityManager` across threads or relying on `Thread.sleep` timing guesses.

### 25.11. Testing idempotency keys

Invoke `place()` twice with the same tenant, `requestKey`, and intent:
- Does not create two Orders;
- Reserves stock only once;
- Does not duplicate the Outbox event for the single business operation;
- Same `requestKey` with different intent reports conflict.

Test concurrent requests with the same key as well, not just sequential duplicates.

### 25.12. Testing outbox rollback

If `Stock.reserve` throws `InsufficientStockException`:
- No Order;
- No outbox;
- Stock unchanged.

If outbox insert fails:
- Stock rolls back;
- Order rolls back;
- No new outbox row.

Never assert only the exception class while ignoring DB state.

### 25.13. Testing the saga state machine

When external payment fails after Order commits:
- Do not attempt to call `rollback()` on the finished `PlaceOrder` transaction;
- Execute compensation / mark failed in a fresh transaction;
- Verify idempotent reservation release;
- Replaying the same payment failure event does not release stock twice.

### 25.14. Testing consumer ACK policies

For a message consumer:
- Failure before commit → message retried per broker policy, no DB effect;
- Crash after commit before ACK → duplicate redelivery writes no second effect;
- Duplicate `eventId` → dedupe marker prevents creating a second order.

### 25.15. `@DataJpaTest` can mask commit-time bugs

Spring Boot `@DataJpaTest` typically runs each test inside a transaction that rolls back at test end (depending on configuration). It is great for repository/mapping tests, yet **does not verify a service method commits independently** when wrapped in an outer test transaction.

Use integration tests without an enclosing test transaction, or control commits and inspect state in a fresh context per framework capabilities. When testing commit-time constraints, a real commit must happen.

### 25.16. Testing read consistency

For reports needing multiple queries in one snapshot, run a concurrent writer between queries and verify isolation behavior on the target DB. `@Transactional(readOnly=true)` alone is insufficient when default isolation allows non-repeatable reads.

### 25.17. Testing datasource ownership

With multiple persistence units/datasources, inject a failure in resource B after resource A wrote. Verify whether the transaction manager/distributed transaction configuration satisfies the business requirement. If not, document eventual consistency and compensations instead of claiming atomicity.

### 25.18. Testing rollback with external side effects

With an outbox design:
- Force `PlaceOrder` to roll back;
- Assert no outbox row committed;
- Publisher emits no event.

If code sends email directly before commit, tests will catch the email mock being called despite DB rollback—an architectural red flag.

## 26. Practice Exercises

For each exercise, specify: **transaction boundary**, **rows that must commit/roll back together**, **propagation/isolation if needed**, **external side effects**, **recovery strategy**, and **how to verify committed state in tests**. Do not just slap `@Transactional` on and consider it solved.

### Exercise 1. Two repositories without an outer transaction

A service calls `StockRepository.reduce()` and then `OrderRepository.save()`. Both methods are `@Transactional(REQUIRED)` and the caller has no transaction. If `OrderRepository.save` fails, can stock already be committed? Fix the transaction boundary.

### Exercise 2. Three writes and an outbox

Placing an order requires `UPDATE stock`, `INSERT order`, and `INSERT outbox`. Diagram one unit of work and explain why `OutboxRepository` must not use `REQUIRES_NEW` if the outbox represents the same operation.

### Exercise 3. Flush differs from commit

~~~java
em.persist(order);
em.flush();
throw new RuntimeException("failure");
~~~

Inside an outer `@Transactional` method, will the Order persist after the request finishes? Explain the difference between executed SQL and committed transactions.

### Exercise 4. Clear is not rollback

A developer calls `em.flush(); em.clear();` and tries to continue after a DB constraint exception. Does `clear` restore the broken transaction to usability? Propose the right fix.

### Exercise 5. Repository contract

Design a `StockRepository` port with only `findByTenantAndSku` and an atomic decrement method if needed. Should it call `PaymentGateway`? Should it commit every write itself?

### Exercise 6. Domain vs. application service

Contrast the responsibilities of `ProductStock.reserve()` vs. `PlaceOrderService.place()`. Which checks positive quantity, and which coordinates the order+outbox transaction?

### Exercise 7. Spring proxy

A `@Transactional` method in a Spring service is called directly by a controller through an injected bean. Trace the sequence: proxy begin → body → commit → return.

### Exercise 8. Self-invocation

~~~java
public void handle() {
    this.place();
}

@Transactional
public void place() {}
~~~

Why might transaction advice fail to execute? Propose bean extraction or `TransactionTemplate`.

### Exercise 9. Manually instantiated objects

A unit test runs `new PlaceOrderService(...).place()` and sees `@Transactional` in source code. Does that prove transactions work? Why should integration tests invoke real Spring beans/proxies?

### Exercise 10. Private `@Transactional` method

A service places `@Transactional` on a `private` method called by a public method. Under Spring proxy mode, what is the issue? Where should the annotation go?

### Exercise 11. Checked exceptions

A service writes a row and throws `IOException`. Under Spring's traditional default rollback rules, what happens? Fix via `rollbackFor` or an explicit transaction policy.

### Exercise 12. Catching and returning success

A service catches `DataIntegrityViolationException` and returns "Order created." Analyze rollback-only state and `UnexpectedRollbackException` at outer commit.

### Exercise 13. Exceptions surfacing only at commit

A `UNIQUE` constraint is caught at transaction commit rather than during `orders.save()`. Is a `try/catch` around `orders.save` enough? Where can errors be mapped to `ApiError` outside the transaction proxy?

### Exercise 14. `REQUIRED` inside `REQUIRED`

`PlaceOrderService` (`@Transactional(REQUIRED)`) calls `StockService` and `OrderService`, both `@Transactional(REQUIRED)`. How many physical transactions are typically used with the same transaction manager and datasource? Who owns the commit?

### Exercise 15. Missing outer transaction

Same as Exercise 14, except `@Transactional` is removed from `PlaceOrderService`. If `StockService` and `OrderService` are called via proxies, can they commit separately? What corrupt state results when the second step fails?

### Exercise 16. `REQUIRES_NEW` for Order

Outer `PlaceOrder` tx A reserves stock; inner `OrderService` `REQUIRES_NEW` commits the order; outer fails. Describe the DB state and why invariants are violated.

### Exercise 17. `REQUIRES_NEW` for audit

An operation fails, yet business rules require recording the failed audit attempt independently. Can `REQUIRES_NEW` make sense here? List conditions, security, rollback policy, and pool resources to inspect.

### Exercise 18. Connection pool with `REQUIRES_NEW`

16 concurrent requests hold 16 connections in outer transactions, each opening a `REQUIRES_NEW` transaction. Pool max is 16. What happens? Propose capacity or architectural alternatives.

### Exercise 19. `NESTED` and savepoints

Compare nested rollback-to-savepoint with independent `REQUIRES_NEW` commits. If the outer transaction rolls back after nested success, do nested changes remain? What compatibility checks apply to JPA?

### Exercise 20. `MANDATORY` on `OutboxAdapter`

Why does `Propagation.MANDATORY` on `appendOutbox` help catch callers that forgot a transaction? When should `MANDATORY` not be applied indiscriminately?

### Exercise 21. `SUPPORTS` and writes

A write method uses `SUPPORTS`. The caller has no transaction; how does `em.persist` behave? Could `TransactionRequiredException` occur? Choose a safer contract.

### Exercise 22. `NOT_SUPPORTED` for remote calls

A use case calls an external pricing API. When is it better to run the call outside the DB transaction rather than using `NOT_SUPPORTED` mid-transaction while holding locks? What might go stale upon returning to the DB?

### Exercise 23. Read-only transactions

A `@Transactional(readOnly=true)` service queries Products and maps DTOs. Does `readOnly` verify the user is allowed to read the Product? Does it guarantee every provider/DB rejects all writes?

### Exercise 24. Read snapshots

A report runs three `SELECT`s needing the same snapshot, while the DB default isolation is `READ_COMMITTED`. How do consistency requirements and isolation interact? Does `readOnly=true` create a consistent multi-query snapshot automatically?

### Exercise 25. Inventory lost updates

`Stock.available=3`. Two users concurrently reserve `2`. Without locking or versioning, how can the result go wrong? Propose `@Version` or conditional `UPDATE`.

### Exercise 26. Optimistic conflict

A and B load `ProductStock version=5`; B commits first, A's flush fails. Should you retry only `stock.reserve()` in context A? How should rollback, reload, order, and outbox be handled?

### Exercise 27. Pessimistic locks

Write a JPA query using `LockModeType.PESSIMISTIC_WRITE` and a tenant filter. Explain lock waits, deadlocks, timeouts, and why transactions must remain short.

### Exercise 28. Write skew

Two doctors are on call; two transactions each take a different doctor off call after reading "another doctor remains." Does per-row `@Version` prevent breaking the invariant? Propose lock, serializable, or constraint solutions.

### Exercise 29. Deadlock ordering

Tx A locks SKU-A then SKU-B; Tx B locks SKU-B then SKU-A. Diagram the wait-for cycle and propose canonical lock ordering.

### Exercise 30. `Isolation.DEFAULT`

A service uses `Isolation.DEFAULT`. Can you conclude it means `READ_COMMITTED` on every DB? What configuration should you inspect?

### Exercise 31. Multi-tenancy

`PlaceOrderService` is `@Transactional`, yet `StockRepository` queries by SKU without tenant filtering. Does the system have atomicity? Does it have security correctness? Propose query scoping and cross-tenant tests.

### Exercise 32. Two DataSources

`StockRepository` uses DataSource A; `OrderRepository` uses DataSource B. The service `@Transactional` uses only `transactionManagerA`. Are both guaranteed to roll back together? Propose JTA/XA or eventual-consistency designs.

### Exercise 33. Two schemas in one database

Two repositories use two `EntityManagerFactory` instances targeting two schemas. Can you assume atomicity merely from sharing a database host? Which physical transaction and datasource bindings must be verified?

### Exercise 34. Email before commit

`PlaceOrderService` sends a confirmation email right after `orders.save`, then outbox insert fails and DB rolls back. What does the customer receive? Propose transactional outbox or after-commit policies.

### Exercise 35. Outbox publisher crash

The publisher sends to Kafka successfully, then crashes before marking the outbox row published. After restart, it resends. What must the consumer do to avoid duplicate processing?

### Exercise 36. Saga payment

`PlaceOrder` transaction A commits `PENDING_PAYMENT`. The payment gateway returns failure. Can you call `rollback()` to cancel A? Design compensation/stock release in a fresh transaction.

### Exercise 37. Unknown payment outcome

A worker sends a payment request and hits a network timeout before acknowledgment. Can an immediate retry double-charge? How do provider idempotency keys and reconciliation help?

### Exercise 38. Batching 100,000 rows

A `@Transactional` method imports a whole file, flushing/clearing every 500 rows. How many database commits does it perform? If partial commits per chunk are desired, how must the architecture change?

### Exercise 39. Spring Batch and transaction ownership

A Spring Batch step already manages per-chunk transactions, and the writer adds `REQUIRES_NEW`. What anomalies can occur in skip, retry, and checkpoint semantics?

### Exercise 40. Message acknowledgment

A consumer ACKs the broker before DB commit and then fails. Risk of message loss? ACKs after commit and crashes before ACK—what happens? Use a processed-event marker.

### Exercise 41. Idempotency keys

Two concurrent requests share tenant, `requestKey`, and intent. Both pre-checks miss the row. What `UNIQUE` constraint does the DB need? How should the race loser reconcile in a fresh transaction?

### Exercise 42. Misused idempotency key

An old `requestKey` created an Order for SKU-A qty=2; a new request reuses the key with SKU-B qty=5. Should the old Order be returned as if identical intent? Design a mismatch conflict.

### Exercise 43. Unknown commit outcome

The database committed the Order, yet the connection dropped before acknowledgment. The caller gets a `SQLException`. Can you conclude the Order was not created? Use `requestKey`/transaction reconciliation.

### Exercise 44. Repository hiding errors

`StockRepository` catches every `RuntimeException` and returns `Optional.empty()`. During DB outage, `PlaceOrderService` reports "SKU not found." Fix the error contract and exception classification.

### Exercise 45. Unit test mocks

A test mocks repositories and verifies `save(stock)`, `save(order)`, `save(outbox)` were called. Does this prove atomic rollback? Design an integration test breaking outbox insert before commit.

### Exercise 46. Testing an outer transaction

Use `TransactionTemplate` to open a transaction, write stock+order+outbox, and call `status.setRollbackOnly()`. Query the DB in a new transaction. What is the expected state?

### Exercise 47. `@DataJpaTest` default rollback

A `@DataJpaTest` runs inside a rollback-only test transaction. Why might it fail to verify service commit semantics? Design a test without an outer tx to observe real commits.

### Exercise 48. Testing checked-exception rollback

Run the same service throwing a checked `BusinessException` after INSERT under default `@Transactional` vs. `rollbackFor`. Verify DB state afterward, not just exception class.

### Exercise 49. Testing concurrent `@Version`

Use two `EntityManager`s/transactions and `CountDownLatch` to create conflict on stock. Why not share one `EntityManager` across threads? What must be asserted for the losing transaction's Order and Outbox?

### Exercise 50. Complete design

Design the `PlaceOrder` workflow:
1. Authenticated tenant/permission;
2. Request validation;
3. Idempotency key;
4. Stock lock/version policy;
5. Domain reservation;
6. `PurchaseOrder` persistence;
7. Outbox append in the same transaction;
8. Spring/JPA transaction boundary at the use-case coordinator;
9. Propagation so repositories join;
10. Rollback on checked and unchecked failures;
11. Bounded retries for deadlocks/serialization failures;
12. Reconciliation for unknown commit outcomes;
13. Async publisher/consumer idempotency;
14. HTTP error DTOs;
15. Integration tests atomically verifying DB state.

Explain why **repositories must not independently commit the three parts**, why **external side effects stay out of the local transaction**, and how tests verify consistency.

## 27. Reference Table: Where to Place the Transaction Boundary?

| Operation | Usually suitable boundary | Why |
|---|---|---|
| Create simple Product | `CreateProduct` use case | Validation + single write |
| Create Order, deduct stock, write outbox | `PlaceOrder` use case | Multiple DB writes must be atomic |
| Transfer funds between two accounts in one DB | `TransferFunds` use case | Debit, credit, and ledger commit together |
| Read Product detail | Short read use case | Scoping, DTOs, and lazy fetching |
| Report needing multi-query snapshot | Report read tx with suitable isolation | Consistent data view |
| Dashboard accepting eventual consistency | Short read calls | No long tx needed |
| Send email after Order commit | Outbox worker / after-commit | Email is outside DB tx |
| Payment via external API | Saga step local transactions | HTTP payment cannot join local ACID |
| Import 1M rows, all-or-nothing | One tx or staging/finalization | Business rejects partial commits |
| Import 1M rows, resumable | Transaction-per-chunk | Partial progress + checkpoints |
| Process one queue message | Message handler local tx | State + processed-event marker atomic |
| Batch step managed by Spring Batch | Step chunk transaction | Framework handles retry/skip |
| Read then update stock | Write use case with lock/version | Prevents races / lost updates |
| Sync two services with separate DBs | Workflow/saga or XA if needed | Cannot assume single local tx |
| Mandatory audit alongside Order | Same Order transaction | Audit row not separated |
| Audit attempt even when Order rolls back | Intentional independent tx | Needs separate transaction/policy |
| Call external pricing service | Outside write tx if possible | Avoids holding DB locks over network |
| Schedule export job | Transaction creating job record | Worker processes data separately |
| Cascade delete an aggregate | Delete use-case transaction | Entity and related rows stay consistent |
| Invalidate external cache | After-commit / outbox workflow | Avoids cache side effect before commit |

### 27.1. No rule says "every service method must be transactional"

A concise read-only helper, a scheduler coordinator, or a network orchestrator may **not** need `@Transactional` spanning the whole method. Place transactions around sections with database consistency requirements.

### 27.2. No rule says "repositories can never have `@Transactional`"

Spring Data repositories carry transaction metadata/defaults, and standalone repository calls need transactions. This lesson emphasizes that **the business coordinator must define the outer atomic unit when orchestrating multiple operations**, not that every data-layer annotation is wrong.

### 27.3. One transaction can span multiple repositories, but not every system

When Order, Stock, and Outbox share one DB and transaction manager, a single local transaction usually fits. When `PaymentGateway` or email sits across a network, local transactions have no rollback authority over them. Do not confuse transaction scope with application call-graph scope.

## 28. Checklist for Repository Design and Transaction Ownership

### 28.1. Business consistency and ownership

1. **Is the use case clearly named?** E.g., `PlaceOrder`, `TransferFunds`, `CancelOrder`.
2. **Are invariants requiring atomicity listed?**
3. **Which database writes must commit or roll back together?**
4. **Which steps are external side effects?**
5. **Is the commit boundary explicitly verified before reporting success?**
6. **Is it defined when partial success is allowed?**
7. **Does a clear owner/step govern the transaction scope?**
8. **Do repositories avoid orchestrating other business workflows?**
9. **Are transaction boundaries kept from splitting along `repository.save` calls?**
10. **Are transactions kept from stretching across remote network calls?**

### 28.2. Domain and Repository boundaries

11. **Do domain methods enforce their own invariants?**
12. **Does the domain avoid opening or committing transactions?**
13. **Do repository interfaces focus on query/persistence primitives?**
14. **Do repositories avoid calling email, payments, or Kafka directly?**
15. **Do repositories avoid closing container-managed `EntityManager`s?**
16. **Do repositories avoid committing inside helpers like `saveAndCommit`?**
17. **Are `em.persist/save` distinguished from transaction commit?**
18. **Is `em.flush` distinguished from commit?**
19. **Is it understood that `em.clear` is not rollback?**
20. **Are persistence errors prevented from being swallowed into `Optional.empty`?**
21. **Are stable application error categories defined where needed?**
22. **Are database constraints verified against business invariants?**

### 28.3. Spring proxy and transaction configuration

23. **Is `@Transactional` placed on public/use-case entry points invoked via proxies?**
24. **Is self-invocation bypassing proxies avoided?**
25. **Is manual `new` of Spring services avoided when expecting advice?**
26. **Is commit happening after the method body in the transaction interceptor understood?**
27. **Is the checked-exception rollback policy reviewed?**
28. **Do custom exceptions propagate according to rollback rules?**
29. **Is catching errors and returning success on rollback-only txs avoided?**
30. **Is `UnexpectedRollbackException` understood when inner participants mark rollback-only?**
31. **Is the `PlatformTransactionManager` verified against the right datasource?**
32. **Are Spring Data CRUD/query transaction defaults verified?**
33. **Is it understood that `REQUIRED` joins an existing tx?**
34. **Is the real runtime proxy path tested?**

### 28.4. Propagation and nested calls

35. **Does every `REQUIRES_NEW` genuinely require an independent commit?**
36. **Is it understood that `REQUIRES_NEW` holds the outer connection while acquiring an inner one?**
37. **Is `REQUIRES_NEW` prevented from breaking stock/order/outbox atomicity?**
38. **Is it understood that `NESTED` usually relies on savepoints and manager support?**
39. **If using `NESTED`/JPA, is persistence context state tested after rollback-to-savepoint?**
40. **Is `MANDATORY` used on participants requiring an active transaction where helpful?**
41. **Is `SUPPORTS` avoided on writes requiring atomicity?**
42. **Are `NOT_SUPPORTED`/`NEVER` prevented from dropping a write out of its unit of work?**
43. **Is method propagation config distinguished from actual physical transactions?**

### 28.5. Isolation and concurrency

44. **Is real DB isolation identified rather than assuming `Isolation.DEFAULT`?**
45. **Is it understood that inner `REQUIRED` does not change outer tx isolation?**
46. **Are `@Version`, pessimistic locks, or atomic SQL used under write contention?**
47. **Are lost updates prevented when deducting stock?**
48. **Are write skew and phantoms considered for multi-row invariants?**
49. **Is canonical lock ordering used to minimize deadlocks?**
50. **Are lock durations minimized by separating remote calls?**
51. **Is there a full-transaction retry policy for serialization failures?**
52. **Are stale-entity retries inside failed contexts avoided?**
53. **Is there a database `UNIQUE` constraint for `requestKey`/business keys?**

### 28.6. Multi-tenancy and authorization

54. **Is tenant resolved from authenticated context rather than arbitrary request input?**
55. **Are repository read/write queries tenant-scoped?**
56. **Are product/customer/warehouse references authorized properly?**
57. **Is `@Transactional` prevented from standing in for authorization?**
58. **Is `readOnly` prevented from being treated as a security permission?**
59. **Are audit actors populated from server identity?**
60. **Do unique constraints and FKs align with the multi-tenant model?**
61. **Do negative tests cover cross-tenant updates?**

### 28.7. External side effects and distributed workflows

62. **Are emails and events prevented from firing before DB commit?**
63. **Does the outbox record share the same transaction as business writes?**
64. **Does `OutboxRepository` avoid improper `REQUIRES_NEW` commits?**
65. **Can publishers retry after crashes?**
66. **Do consumers handle `eventId` idempotently?**
67. **Is the crash gap of after-commit callbacks understood?**
68. **Do payment/shipping workflows have saga/step boundaries?**
69. **Are compensations modeled as new business actions?**
70. **Are assumptions of local `@Transactional` atomicity across HTTP/multi-DB avoided?**
71. **If XA/JTA is needed, are infrastructure and recovery logs designed?**
72. **Is unknown commit/payment outcome reconciliation handled?**

### 28.8. Batches, messages, and operational controls

73. **For chunked batches, does the coordinator avoid long outer transactions?**
74. **Are `flush`/`clear` distinguished from transaction-per-chunk?**
75. **Are checkpoints and idempotency tied to committed state?**
76. **Can jobs resume after crashing between commit and checkpoint?**
77. **Do message ACK/NACK policies respect DB commit outcomes?**
78. **Is there a processed-event marker preventing duplicate delivery?**
79. **Are retries bounded with backoff outside transactions?**
80. **Are permanent data errors distinguished from transient DB errors?**
81. **Are transaction duration, lock wait, and pool metrics tracked?**
82. **Are raw SQL, PII, and secrets kept out of logs?**

### 28.9. Integration testing

83. **Is the happy path tested for stock/order/outbox committing together?**
84. **Does an outbox failure test prove stock/order roll back?**
85. **Does an `em.flush` then rollback test leave no persisted rows?**
86. **Are service methods tested through the Spring proxy?**
87. **Are self-invocation regressions tested?**
88. **Is checked-exception `rollbackFor` tested?**
89. **Are `UnexpectedRollbackException`/rollback-only tested?**
90. **Are `REQUIRES_NEW` vs. `REQUIRED` physical commits tested?**
91. **Is `NESTED` manager/savepoint support tested if used?**
92. **Are concurrent `@Version` updates tested?**
93. **Are idempotency keys tested sequentially and concurrently?**
94. **Are commit-time constraint failures tested at the outer boundary?**
95. **Is report read consistency tested under real DB isolation?**
96. **Are tenant-scoped queries and BOLA tested?**
97. **Is outbox consumer duplicate delivery tested?**
98. **Is saga compensation idempotency tested?**
99. **Are rollbacks tested to verify no external event fires pre-commit?**
100. **Are tests run on production-like DBs/transaction managers, not only mocks or auto-rolling-back `@DataJpaTest`?**

## 29. Decision Tree: Where Does the Transaction Belong?

~~~text
                 A use case needs data access
                              |
                              v
                    Does it mutate the DB?
                       /            \
                     No             Yes
                       |             |
                       v             v
                Read-only query    Must writes be
                or short read tx   atomic together?
                if needed          /         \
                                Yes           No
                                 |            |
                                 v            v
                       Same DB / tx       Can it split into
                       manager?          steps/chunks?
                         /      \            |
                       Yes       No          v
                       |          |      Each step gets
                       v          v      its own transaction
                Use-case tx   JTA/XA if fitting,
                begins        or saga/outbox
                |
                v
      Authorize + validate input
                |
                v
      Load managed entities scoped by tenant
                |
                v
      Domain methods / concurrency control
                |
                v
      Repository writes (no self-commit)
                |
                v
      Outbox in same transaction
                |
                v
      COMMIT / ROLLBACK per rules
                |
                +-- Success → return committed result
                |
                +-- Permanent failure → business error
                |
                +-- Transient failure → rollback + new tx retry
                |
                +-- Unknown outcome → reconcile/idempotency
~~~

### 29.1. A key decision point

When remote payments, email, or message brokers are involved, never draw a "same transaction" arrow across them unless a real shared transaction protocol with documented guarantees exists. Typically, move to **durable intent/outbox and workflow steps**.

### 29.2. When the business forbids partial success

When all rows must be atomic yet the dataset is too large for one safe transaction, consider staging:
1. Import chunks into staging tagged with a job ID;
2. Validate the complete staged dataset;
3. Run a finalization transaction applying data per consistency policy;
4. Publish results post-commit;
5. Clean up staging per retention policy.

Staging/finalization is not free: the final merge can still be large, requiring lock and concurrency design. Yet it separates *slow ingestion* from *publishing consistent state* in suitable workflows.

## 30. Pull Request Review Questions

When reviewing a PR that modifies a repository or adds `@Transactional`, ask:

1. At what exact moment does the user believe this operation succeeded?
2. Could any field or record commit even if the operation reports failure?
3. Which service, proxy, and transaction manager open the transaction?
4. Do all repository calls truly use the same `EntityManagerFactory` and transaction manager?
5. Could an inner `REQUIRES_NEW` call commit something independently of the outer outcome?
6. Could a checked exception cause an unintended commit?
7. Does a `catch` block mask a rollback-only transaction?
8. Could constraint or optimistic errors surface after the method body returns?
9. Are any network calls executed while holding DB locks?
10. Can external side effects occur even if the DB rolls back?
11. Do unique/idempotency constraints prevent duplicate requests?
12. Do retries open a fresh transaction rather than retrying SQL in a broken context?
13. Are multi-tenant queries properly scoped?
14. Do tests actually commit and inspect the DB from a fresh transaction?
15. If switching database/provider/driver, which semantics are JPA/Spring contracts vs. DB-specific?

A tiny PR changing propagation from `REQUIRED` to `REQUIRES_NEW` completely alters atomicity. Review such changes as **business consistency changes**, not routine refactors.

## 31. Summary

**Keeping transaction boundaries at the appropriate business coordinator** means placing commit/rollback decisions where **the unit of work** is understood, rather than letting repositories fragment workflows into unintended separate commits.

### 31.1. Comparison to remember

Unsuitable when atomicity is required:

~~~text
StockRepo.commit()
OrderRepo.commit()
OutboxRepo.commit()
~~~

Appropriate:

~~~text
PlaceOrderUseCase transaction:
  - reserve stock
  - persist order
  - persist outbox
COMMIT all or ROLLBACK all
~~~

### 31.2. Repositories, domain, and application services have distinct responsibilities

- **Repository:** reads/writes aggregates, executes queries, and persists entities using persistence technology.
- **Domain:** validates and executes business state transitions.
- **Application service/coordinator:** defines use-case sequencing, transaction scope, authorization, and event intent.
- **Transaction manager:** handles begin, commit, rollback, and propagation.
- **Database:** enforces constraints, locking, isolation, and durability.
- **Workflow/outbox:** coordinates steps outside local DB transactions.

### 31.3. What `@Transactional` does not solve automatically

- Does not replace database `UNIQUE`/`FK`/`CHECK` constraints;
- Does not guarantee tenant authorization;
- Does not replace `@Version`/locking under concurrent writes;
- Does not create atomicity across multiple local transaction managers or databases;
- Does not roll back sent emails or payments;
- Does not guarantee exactly-once events;
- Does not prevent self-invocation or proxy bypass;
- Does not resolve unknown commit outcomes;
- Does not make retries safe without idempotency;
- Does not turn `flush` into `commit`.

### 31.4. Design mindset formula

~~~text
1. Identify a business unit of work.
2. List writes and invariants that must be atomic.
3. Place the transaction on that unit's coordinator.
4. Let repositories participate in the shared transaction.
5. Enforce authorization and domain validation.
6. Apply DB constraints and concurrency controls.
7. Never stretch transactions across remote work.
8. Save outbox intent alongside business changes.
9. Propagate failures for proper rollback.
10. Test DB state after real commits and rollbacks.
11. For long workflows, split into local transactions + sagas.
12. For retries and unknown outcomes, use idempotency and reconciliation.
~~~

**Conclusion:** A transaction is a business consistency contract, not merely an ORM annotation. Good Repository design clarifies data reads and writes, yet it is the **use-case coordinator** that knows which changes must coexist. When boundaries are placed properly, the JPA provider flushes and dirty-checks cleanly, the database commits or rolls back the whole unit of work, and external side effects run through dedicated workflows—leaving the system testable, resilient against partial writes, recoverable, and faithful to business invariants as repositories and integrations grow.
