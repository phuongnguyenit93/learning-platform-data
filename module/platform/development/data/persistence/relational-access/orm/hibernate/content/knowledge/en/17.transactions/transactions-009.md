# Placing Transaction Boundaries Around Multi-Step Business Operations in Hibernate ORM

In an application using Hibernate, a business operation rarely modifies just a single entity. When a customer places an order, the system may have to **check inventory, reserve stock quantities, create the order, save line items, record an event, and update status**. If one step fails, what happens to the preceding steps?

The answer depends on the **transaction boundary**: which portion of work is treated as **a single consistent unit** that can commit together or roll back together.

This is one of the most critical architectural decisions when using Hibernate ORM. A program can map entities accurately and invoke `persist()` properly, yet still leave data corrupted if each write commits independently or if the transaction covers only part of a business rule.

**Main takeaway:** a transaction boundary should normally wrap **a business operation whose database update steps must succeed together**, typically at the application service / use-case layer. However, never stretch a single database transaction across network calls, external payment requests, or asynchronous tasks. Those cases require other coordination mechanisms such as a *transactional outbox*, *saga*, or *compensation*.

This lesson progresses from the core transaction model to a multi-step order placement example, Spring/Jakarta Persistence implementation pitfalls, data contention issues, and how to separate work that cannot belong inside the same database transaction.

## 1. What Is a Transaction Boundary?

A **transaction** is an operational scope over a transactional resource—typically a relational database—confirmed by **commit** or cancelled by **rollback**.

A transaction may contain:

```text
BEGIN TRANSACTION
    INSERT purchase_order
    UPDATE inventory_stock
    INSERT purchase_order_item
    INSERT outbox_event
COMMIT
```

If an error occurs and the transaction rolls back:

```text
BEGIN TRANSACTION
    INSERT purchase_order
    UPDATE inventory_stock
    INSERT purchase_order_item  <-- error
ROLLBACK
```

then none of the modifications written by that transaction become committed data, per the database's transactional guarantees.

A **transaction boundary** defines:

- **Where it starts:** when the business operation enters a transaction.
- **What it includes:** which queries and updates belong to the same unit of work.
- **Where it ends:** when commit or rollback is requested.
- **Who owns it:** which service/transaction manager coordinates it.
- **Which resources participate:** one database, one connection, multiple coordinated connections, or a distributed transaction.

Never equate a transaction with an arbitrary Java method. A method is a source-code boundary; a transaction is a **consistency boundary over data and resources managed by the transaction manager**.

### Why Might One Business Operation Need Multiple SQL Statements?

For example, "placing an order" may require:

1. Validating products and quantities.
2. Decrementing sellable stock or reserving inventory.
3. Creating `PurchaseOrder` in its initial status.
4. Creating `OrderLine` rows.
5. Saving an event to notify the order-processing pipeline.

If only step 3 runs and stops, an order exists without reserved stock. If only step 2 runs and step 3 fails, stock is deducted with no order. Both are **invalid intermediate states**, even though every individual SQL statement is valid on its own.

## 2. Think in Terms of Business Invariants, Not Repository Counts

An *invariant* is a data rule that must hold true after every committed business operation.

For order placement:

- Available inventory is never negative.
- An accepted order must have its matching order lines.
- Reserved quantities must correspond to the orders holding them.
- A request carrying a deduplication key produces at most one logical business outcome within its defined scope.
- When an order-placed event must be emitted, that event corresponds to an actually committed order.

Not all invariants are solved **by transactions alone**. For instance, "no overselling" also requires **concurrency control**; a standalone transaction at default isolation does not make every "read–check–update" safe under contention.

Still, transactions provide the foundation ensuring changes within **one operation** commit or roll back as a group.

### Incorrect: Putting Boundaries Around Individual Repository Calls

```text
HTTP POST /orders
       |
       v
OrderRepository.save(order)
       |-- own transaction --> COMMIT
       |
       v
InventoryRepository.reserve(...)
       |-- own transaction --> fails
       |
       v
HTTP 500

Possible outcome:
  Order exists, yet inventory was never reserved.
```

Repositories can have their own transaction settings, yet **each repository method committing separately does not make the whole use case atomic**.

### Placing Boundaries by Use Case

```text
HTTP POST /orders
       |
       v
OrderApplicationService.placeOrder(command)
       |
       +---- BEGIN TRANSACTION ---------------------+
       |                                            |
       |   load/lock inventory                      |
       |   validate availability                    |
       |   reserve quantity                         |
       |   persist order and items                  |
       |   persist outbox event                     |
       |                                            |
       +---- COMMIT or ROLLBACK as one group -------+
       |
       v
HTTP response
```

This is generally a maintainable design: **controllers receive requests**, **application services own business boundaries**, and **repositories/`EntityManager` perform data operations inside the active transaction**.

## 3. What Does ACID Guarantee, and What Does It Not?

Database transactions are commonly described via the four ACID properties:

| Property | Meaning in Multi-Step Operations | Limits to Remember |
|---|---|---|
| **Atomicity** | Updates in one transaction commit or roll back together | Does not automatically roll back an outgoing HTTP call or email |
| **Consistency** | Transactions paired with suitable constraints and rules keep data valid | The database does not enforce business invariants that were never modeled |
| **Isolation** | Concurrent transactions observe each other per isolation level and locking | Not every isolation level prevents lost updates, phantoms, or write skew |
| **Durability** | A successful commit is protected per the database's durability guarantees | Does not mean downstream services have already received events |

Suppose a transaction contains:

```text
UPDATE inventory_stock
INSERT purchase_order
HTTP POST to payment gateway
INSERT outbox_event
```

If the HTTP POST caused the payment gateway to charge money, and then `INSERT outbox_event` failed causing the database to roll back, **the charged money is not automatically refunded just because SQL rolled back**.

That is why **a database transaction boundary cannot arbitrarily extend over external service calls**. A standard Hibernate transaction coordinates only resources managed by the transaction manager—it does not turn arbitrary program side effects into part of ACID.

## 4. Which Layer Should Own the Transaction?

A common architecture:

```text
Controller / HTTP adapter
          |
          | request DTO
          v
Application service / Use case
    @Transactional
          |
          +--> Repository A
          +--> Repository B
          +--> Domain methods
          +--> EntityManager
          |
          v
Transaction manager
          |
          v
Hibernate Session + JDBC connection
          |
          v
Database
```

The **application service** typically knows "what steps comprise one business operation," making it the natural place for the transaction boundary.

### Why Not Put Transactions Only in Controllers?

Controllers should handle protocol concerns and input/output coordination. Wrapping the whole controller in a transaction can drag in:

- Parsing request bodies or steps not needing a DB connection.
- External API calls.
- Response mapping and serialization.
- Slow tasks or failures unrelated to the database.

Prolonging transactions increases lock retention, connection occupancy, and contention. A controller should invoke a transactional use case and format the DTO response after the transaction closes.

### Why Not Put Transactions Only in Repositories?

Repositories handle data access without necessarily knowing **which entities must update together**. One transaction per repository method is too granular for multi-step use cases.

In Spring, repositories often support default transactions or join an existing one; **when an application service uses `@Transactional` properly**, repositories typically join that transaction instead of committing on each call, depending on propagation and the configured transaction manager.

### Can Transactions Live at Other Layers?

Yes. In batch jobs, message consumers, command handlers, or scheduled tasks, **the method executing a complete business unit** can likewise serve as the transaction boundary.

The rule is not "put the annotation on every service method"; the rule is **place the transaction around the exact unit of work whose invariants need protection**.

## 5. Business Example: Reserving Stock and Creating an Order

Suppose the system has an inventory table `inventory_stock`, an orders table `purchase_orders`, and a pending-events table `outbox_messages`.

Requirements:

- A customer selects a product with a positive quantity.
- Accept only if sufficient stock exists.
- Decrement stock and create the order **in the same database transaction**.
- Record an outbox message so another process publishes the event **after the order commits**.
- Do not perform external payment inside this transaction.

### Illustrative PostgreSQL Schema

```sql
CREATE TABLE inventory_stock (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_inventory_non_negative
        CHECK (available_quantity >= 0)
);

CREATE TABLE purchase_orders (
    id UUID PRIMARY KEY,
    request_key VARCHAR(120) NOT NULL UNIQUE,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT ck_order_positive_quantity
        CHECK (quantity > 0)
);

CREATE TABLE outbox_messages (
    id UUID PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    aggregate_id UUID NOT NULL,
    payload VARCHAR(2000) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at TIMESTAMP WITH TIME ZONE NULL
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_messages(published_at, created_at);
```

This DDL illustrates PostgreSQL syntax. UUID, timestamp, and column types must be adapted for other databases. In production, manage schemas with migrations and add foreign keys/constraints matching your real product, tenant, and line-item models.

### Inventory Entity

```java
import jakarta.persistence.*;

@Entity
@Table(name = "inventory_stock")
public class InventoryStock {

    @Id
    @Column(name = "product_id")
    private Long productId;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    private long version;

    protected InventoryStock() {
    }

    public void reserve(int requestedQuantity) {
        if (requestedQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        if (availableQuantity < requestedQuantity) {
            throw new InsufficientStockException();
        }

        availableQuantity -= requestedQuantity;
    }
}
```

`InsufficientStockException` is an application-defined business exception. For example:

```java
public class InsufficientStockException
        extends RuntimeException {

    public InsufficientStockException() {
        super("Not enough available inventory");
    }
}
```

Because the entity is managed, `reserve` only mutates `availableQuantity`; Hibernate dirty checking generates `UPDATE` at flush. `@Version` adds optimistic conflict detection when using standard versioned updates.

### Order Entity

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "request_key", nullable = false, unique = true, length = 120)
    private String requestKey;

    @Column(name = "product_id", nullable = false)
    private Long productId;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, length = 30)
    private String status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            UUID id,
            String requestKey,
            Long productId,
            int quantity) {

        this.id = id;
        this.requestKey = requestKey;
        this.productId = productId;
        this.quantity = quantity;
        this.status = "RESERVED";
        this.createdAt = Instant.now();
    }

    public UUID getId() {
        return id;
    }
}
```

For clarity, the UUID primary key is **assigned by the application before `persist`**, rather than waiting for database ID generation. This lets us construct the outbox event payload with the known `orderId`. In real projects you may use `SEQUENCE` or another generator, keeping key-generation timing in mind.

### Outbox Entity

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "outbox_messages")
public class OutboxMessage {

    @Id
    private UUID id;

    @Column(name = "event_type", nullable = false, length = 100)
    private String eventType;

    @Column(name = "aggregate_id", nullable = false)
    private UUID aggregateId;

    @Column(nullable = false, length = 2000)
    private String payload;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "published_at")
    private Instant publishedAt;

    protected OutboxMessage() {
    }

    public OutboxMessage(
            String eventType,
            UUID aggregateId,
            String payload) {

        this.id = UUID.randomUUID();
        this.eventType = eventType;
        this.aggregateId = aggregateId;
        this.payload = payload;
        this.createdAt = Instant.now();
    }
}
```

An outbox message is **a row in the same database**, not yet a message sent across the network. That distinction is what lets order creation and event intent commit atomically together.

## 6. Application Service Defining the Transaction Boundary

A command DTO:

```java
public record PlaceOrderCommand(
    Long productId,
    int quantity,
    String requestKey
) {}
```

Service using Spring transactions and Jakarta Persistence:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class PlaceOrderService {

    private final EntityManager em;

    public PlaceOrderService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        if (command.productId() == null
                || command.quantity() <= 0
                || command.requestKey() == null
                || command.requestKey().isBlank()) {

            throw new IllegalArgumentException(
                "Invalid order command"
            );
        }

        // Lock inventory row within the current transaction.
        InventoryStock stock = em.find(
            InventoryStock.class,
            command.productId(),
            LockModeType.PESSIMISTIC_WRITE
        );

        if (stock == null) {
            throw new IllegalArgumentException(
                "Inventory record does not exist"
            );
        }

        // Modify managed entity; Hibernate tracks dirty state.
        stock.reserve(command.quantity());

        PurchaseOrder order = new PurchaseOrder(
            UUID.randomUUID(),
            command.requestKey(),
            command.productId(),
            command.quantity()
        );

        em.persist(order);

        OutboxMessage event = new OutboxMessage(
            "ORDER_RESERVED",
            order.getId(),
            "orderId=" + order.getId()
        );

        em.persist(event);

        return order.getId();
    }
}
```

This snippet focuses on transaction boundaries under explicit assumptions:

- Spring transaction management is enabled and the service method is invoked through its Spring-managed bean/proxy.
- `EntityManager` connects to **the transaction manager of the database holding all three tables**.
- `InventoryStock` exists for valid products.
- `PESSIMISTIC_WRITE` is supported by the dialect/database and held within the transaction.
- `requestKey` has an actual database unique constraint; duplicate-request handling is covered later under idempotency.
- The example handles **a single product line**; multi-line orders require consistent lock ordering to curb deadlocks.
- The service performs no payment, email, or external HTTP calls.

**All updates to `stock`, `order`, and `event` share one transaction** provided all operations use the same transaction manager and resource. Upon normal completion, Spring flushes and commits; on an unchecked rollback-triggering exception, DB changes in the transaction are cancelled.

### Transaction Progression

```text
placeOrder()
  |
  +-- BEGIN TRANSACTION
  |
  +-- SELECT inventory_stock ... FOR UPDATE
  |
  +-- stock.reserve(quantity)
  |     [managed state changes, UPDATE may wait until flush]
  |
  +-- persist(order)
  |     [INSERT may wait until flush]
  |
  +-- persist(outboxEvent)
  |     [INSERT may wait until flush]
  |
  +-- flush as needed / before commit
  |       UPDATE inventory_stock
  |       INSERT purchase_orders
  |       INSERT outbox_messages
  |
  +-- COMMIT or ROLLBACK the whole transaction
  |
  v
Return result at boundary
```

This is an **atomic database transaction** for the order-placed state. It is not a single transaction spanning "the entire order lifecycle" from customer click to final delivery.

## 7. Which Steps Must Commit Together, and Which Should Be Split?

A useful litmus test:

> If only part of these operations commits while the rest fail, which business invariant is broken?

Examples:

| Step | Include in Order-Creation Transaction? | Reason |
|---|---|---|
| Check and update inventory in current DB | Usually yes | Ties order validity directly to reserved stock |
| Create order and order line items | Yes | Order must stay consistent with source lines |
| Write outbox message for created order | Yes | Avoid committed orders missing event-publishing intent |
| Update summary statistics table in same DB | Depends on invariant | Keep together if strict real-time accuracy is required; separate if analytics-only |
| Send confirmation email | Do not run inside DB transaction | Emails cannot roll back via SQL |
| Call external payment API | Do not hold DB transaction open across call | Latency, network failures, and external side effects |
| Upload file to object storage | Usually requires separate coordination | DB rollback does not delete uploaded objects |
| Publish directly to message broker | Does not automatically share DB transaction | Needs outbox or equivalent coordination protocol |
| Run multi-second aggregate report | Usually separate | Long transactions hold resources and raise contention |

For read-only steps, check whether they require the same **snapshot/transaction** as writes. Critical validations deciding a write must observe consistent state; secondary queries like fetching recommendations or dashboard metrics can run outside the write transaction.

## 8. Why Shouldn't You Call External Services While Holding a Transaction?

Consider:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    reserveStockInDatabase(command);
    createOrderInDatabase(command);

    paymentGateway.charge(...); // External HTTP call.

    savePaymentResultInDatabase(...);
}
```

At least three serious problems arise:

1. **Prolonged transaction:** holds the JDBC connection and possibly locks across slow network I/O.
2. **No distributed rollback:** if payment succeeds and the final SQL fails, the database rolls back while money was already charged.
3. **Ambiguous state after timeout:** an HTTP timeout does not prove the gateway didn't charge. Retrying without idempotency risks double charging.

A generally suitable structure:

```text
Transaction 1 (DB):
    reserve inventory
    create order [PENDING_PAYMENT]
    create outbox event [PAYMENT_REQUESTED]
    COMMIT

Outbox publisher:
    publish message with stable event ID
    retry if needed

Payment worker:
    call gateway with idempotency key
    receive result

Transaction 2 (DB):
    update order [PAID] or [PAYMENT_FAILED]
    create next event
    COMMIT

If payment failed:
    compensating transaction to release reserved stock,
    per business policy.
```

This is no longer a single ACID transaction across database and payment gateway. It is **a workflow of multiple local transactions**, requiring a state machine and failure compensation (*saga*).

### Do Not Confuse `afterCommit` Callbacks with a Durable Outbox

An app might use an after-commit callback to publish messages. That avoids sending when the DB rolls back, yet leaves a failure window:

```text
DB COMMIT succeeded
       |
       | application crashes
       v
message never sent
```

**Transactional outbox** mitigates this by persisting the message inside the same database transaction as the business change. Post-commit, an independent publisher reads the outbox and sends with retries.

Still, outbox provides **at-least-once delivery**, not automatic end-to-end exactly-once. Consumers must handle duplicate deliveries idempotently.

## 9. `@Transactional` in Spring: Where Does the Boundary Actually Sit?

Example:

```java
@Service
public class OrderApplicationService {

    @Transactional
    public void execute() {
        // Repository calls join this transaction
        // if propagation and transaction manager match.
    }
}
```

In standard proxy-based Spring transaction management, an interceptor opens or joins a transaction before the method runs and commits/rolls back once it exits.

Call flow:

```text
Controller -> Spring proxy -> Service method
                    |
                    +-- transaction begin / join
                    |
                    +-- method body
                    |
                    +-- commit or rollback
```

Therefore, not every Java call to an annotated method automatically passes through the interceptor.

### 9.1. Self-Invocation

Example:

```java
@Service
public class OrderService {

    public void handleRequest() {
        placeOrderInternal(); // Direct call inside the same object.
    }

    @Transactional
    public void placeOrderInternal() {
        // Assumed to start a transaction.
    }
}
```

Under standard Spring proxy AOP, `handleRequest()` calling `placeOrderInternal()` is **self-invocation** and bypasses the transaction interceptor.

Common remedies:

- Place `@Transactional` on the public entry point called from another bean.
- Extract the use case into a separate service bean and call through the Spring-managed bean.
- Use weaving if deliberately configured, while never assuming it is the default.

### 9.2. Private/Final Methods and Proxying

Whether `@Transactional` applies depends on proxy type (JDK dynamic proxy vs. class-based CGLIB proxy), visibility, and interceptability. In class-based proxies, `final` methods cannot be overridden to intercept; `private` methods are likewise not intercepted like public service methods.

To avoid ambiguity, place transactions on **public use-case methods invoked via Spring-managed beans** in accordance with your active configuration.

### 9.3. Never Instantiate Services with `new Service()`

```java
OrderService service = new OrderService();
service.placeOrder(...);
```

A manually constructed instance bypasses container injection and proxying, so Spring cannot apply transactions. Ensure callers obtain services via dependency injection.

### 9.4. Never Infer Behavior from Annotations Without Knowing the Transaction Manager

An application may have multiple databases or multiple transaction managers. One `@Transactional` does not magically combine operations across **two independent datasources** into one ACID transaction.

Identify which transaction manager governs each operation's connection/Hibernate `Session`. When multiple data sources participate, configure an appropriate coordination mechanism rather than relying on one annotation.

## 10. Propagation: Does a Child Method Share the Same Transaction?

Spring defines several *transaction propagation* modes that directly govern **whether a multi-step business operation truly runs in a single transaction**.

| Propagation | Typical Behavior | Risk If Misused |
|---|---|---|
| **`REQUIRED`** (default) | Join existing transaction; create new if none | Child methods can mark the shared transaction rollback-only |
| **`REQUIRES_NEW`** | Suspend current transaction and start an independent one | Child can commit even when parent rolls back |
| **`SUPPORTS`** | Join if active, run without transaction if none | Writes may execute without a protective boundary |
| **`MANDATORY`** | Require an active transaction | Useful to guard methods that must run inside a unit of work |
| **`NOT_SUPPORTED`** | Execute outside any active transaction | Unsuitable for writes that must commit atomically together |
| **`NEVER`** | Reject execution if a transaction is active | Specialized contract enforcement, not multi-step writes |
| **`NESTED`** | Can use a savepoint inside existing transaction if TM/resource supports it | Not an independent transaction; JPA support is limited |

### 10.1. Why `REQUIRED` Usually Fits

Suppose:

```java
@Service
public class OrderService {

    private final InventoryService inventoryService;
    private final OrderRepository orderRepository;

    @Transactional
    public void placeOrder(...) {
        inventoryService.reserve(...);
        orderRepository.save(...);
    }
}
```

If `inventoryService.reserve` and the repository use `REQUIRED` with **the same transaction manager**, they join `placeOrder`'s transaction. When the final step fails, the reservation inside that same DB transaction rolls back too.

This is the exact behavior desired when steps must succeed together.

### 10.2. Mistakes with `REQUIRES_NEW`

```java
@Service
public class InventoryService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserve(...) {
        // UPDATE inventory_stock
    }
}
```

If `placeOrder` already has a transaction, invoking `reserve` via Spring proxy opens **a separate transaction**. If `reserve` commits and order creation later fails so the outer transaction rolls back, **stock remains deducted**.

```text
Outer transaction: placeOrder()
     |
     +-- inner REQUIRES_NEW: reserve stock -> COMMIT
     |
     +-- persist order -> error
     |
     +-- outer ROLLBACK

Stock committed; order does not exist.
```

`REQUIRES_NEW` has legitimate uses, such as intentionally writing an independent **failure audit**, yet is wrong whenever the child step must roll back with the main operation.

Moreover, an independent transaction may require a second connection while the outer one still holds its connection, increasing pool pressure and resource-wait risks.

### 10.3. `NESTED` Is Not "Independent Rollback Forever"

`NESTED` normally uses a database savepoint inside the existing physical transaction if supported by the transaction manager and driver. A subsection can roll back to the savepoint, yet the outer transaction's final commit still decides whether remaining changes actually persist.

With `JpaTransactionManager`/`EntityManager`, nested support and persistence context synchronization have limits; never assume `NESTED` gives full database nested-transaction semantics across arbitrary JPA mappings.

When the rule is "any failure rolls back the whole order," `REQUIRED` is simpler and clearer.

## 11. Rollback in Spring: Do Not Let Exceptions Alter Business Meaning

By default, Spring `@Transactional` normally rolls back when an **unchecked exception** (`RuntimeException`) or `Error` exits the method. Checked exceptions (`Exception` subclasses other than `RuntimeException`) **do not trigger rollback by default** in standard Spring configs unless declared or overridden by global policy.

Example:

```java
@Transactional
public void placeOrder(...) {
    reserveStock();
    persistOrder();

    throw new IllegalStateException(
        "Cannot complete order"
    );
}
```

As an unchecked exception crosses the transaction interceptor, the transaction normally rolls back.

### 11.1. Checked Exceptions Need an Explicit Policy

```java
@Transactional(rollbackFor = BusinessValidationException.class)
public void placeOrder(...) throws BusinessValidationException {
    reserveStock();

    if (someBusinessRuleFails()) {
        throw new BusinessValidationException(
            "Order is not allowed"
        );
    }

    persistOrder();
}
```

This assumes `BusinessValidationException` is an application-defined **checked exception**. `rollbackFor` makes rollback intent clear in Spring setups supporting that attribute.

Depending on version/configuration, Spring can support extended default rollback rules. Never make absolute assumptions without checking your project's transaction policy.

### 11.2. Catching an Exception and Still Returning Normally

Dangerous code:

```java
@Transactional
public void placeOrder(...) {
    reserveStock();

    try {
        persistOrderAndNotify();
    } catch (RuntimeException ex) {
        log.warn("Order failed", ex);
    }

    // Method ends normally.
}
```

If the exception is merely caught and the transaction was not marked rollback-only, the interceptor may **commit earlier changes**. Never swallow an error assuming the transaction automatically knows the business operation failed.

Solutions:

- Let appropriate exceptions propagate out to the boundary.
- Or intentionally mark rollback-only when supported by the framework while returning a consistent failure result.
- If an optional branch is permitted to fail while committing the rest, design invariants and propagation intentionally instead of catching arbitrarily.

### 11.3. `UnexpectedRollbackException`

A child method joining a `REQUIRED` transaction can mark the shared transaction rollback-only. The outer method catches the exception and returns normally, yet the transaction manager cannot commit and throws `UnexpectedRollbackException`.

This is not random: **the transaction was already marked uncommittable**, despite outer code hiding the exception. Fix rollback/error handling rather than trying to force commit with `flush`.

## 12. Where Does Flush Occur in a Multi-Step Transaction?

In Hibernate, changes to managed entities normally stay in the persistence context until `flush` runs. Flushing can be triggered:

- By `entityManager.flush()`.
- Before a query needing to see unsynchronized changes, per flush mode.
- At transaction commit under standard modes.
- Early for certain ID generation strategies or native queries depending on mappings/APIs.

Example:

```java
@Transactional
public void reserveAndCreate(...) {
    InventoryStock stock = em.find(
        InventoryStock.class, productId
    );

    stock.reserve(quantity); // UPDATE may not run immediately.

    PurchaseOrder order = new PurchaseOrder(...);
    em.persist(order);       // INSERT may not run immediately.

    // Hibernate synchronizes SQL when needed and before commit.
}
```

**Flush is not commit.** Even if Hibernate already executed `UPDATE inventory_stock` and `INSERT purchase_orders`, a failure on a later step still rolls back those SQL changes.

### Why Can SQL Appear Before the Final Step?

Suppose an intermediate step runs a JPQL query counting orders in `RESERVED` status. Under `AUTO` flush mode, Hibernate flushes pending relevant changes prior to the query so results reflect pending state.

Consequently, **SQL order in logs does not necessarily match Java call order**, and seeing SQL run does not mean the transaction ended.

### Should You Call `flush` to Detect Errors Early?

Sometimes useful if a subsequent step depends on constraints or DB-generated values:

```java
em.persist(order);
em.flush(); // Can detect unique/foreign-key errors early.
```

However, `flush`:

- Does not guarantee commit succeeds.
- Can reduce JDBC batching opportunities if called excessively.
- Does not replace validation or locking.
- Does not catch deferred DB constraints validated only at commit.

Once `flush` fails, the transaction and persistence context may no longer be safe to continue; normally roll back the unit of work and retry in a fresh context if business rules allow.

## 13. An Atomic Transaction Alone Does Not Prevent Overselling

Two buyers order the last unit of a product:

```text
inventory.available = 1

Transaction A                  Transaction B
---------------------------    ---------------------------
READ available = 1             READ available = 1
check >= 1 -> true             check >= 1 -> true
set available = 0              set available = 0
INSERT order A                 INSERT order B
COMMIT                         COMMIT
```

Without proper concurrency control, both requests think they reserved the item, producing **two orders for one unit in stock**. Transactions make each request atomic, yet **do not make read–check–write logic serializable** at every isolation level.

### 13.1. Pessimistic Locking

In the main service example, we used:

```java
InventoryStock stock = em.find(
    InventoryStock.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);
```

On databases/dialects supporting row locks, the active transaction holds a lock blocking other transactions from modifying that same row until the transaction finishes.

Concurrent transactions wait or fail with timeout/lock exceptions per DB/configuration, serializing stock reservations for the locked row.

**Not all reads or unrelated rows are blocked.** Exact SQL locking syntax, lock scope, and isolation interplay depend on the database.

### 13.2. Optimistic Locking with `@Version`

Another option:

```java
@Version
private long version;
```

Hibernate generates an update equivalent to:

```sql
UPDATE inventory_stock
SET available_quantity = ?,
    version = ?
WHERE product_id = ?
  AND version = ?;
```

If two transactions use the same prior version, one succeeds while the other hits an optimistic locking conflict at flush/commit.

Roll back **the entire order placement** of the losing transaction and apply a retry/rejection policy; never retry just the stock update inside the broken persistence context.

### 13.3. Atomic Conditional Update

In some workloads, a conditional SQL update is a strong choice:

```sql
UPDATE inventory_stock
SET available_quantity = available_quantity - :qty
WHERE product_id = :productId
  AND available_quantity >= :qty;
```

Check **affected row count**: if 0, the requested quantity could not be reserved. This eliminates the gap between reading and updating because the DB evaluates the condition atomically.

Still, bulk/native updates **do not synchronize managed entities** already in Hibernate's persistence context; manage `flush`, `refresh`, or `clear` carefully and never make subsequent decisions off stale state. Coordinate versions as well if optimistic locking is used.

**Lesson:** picking the transaction boundary is step one. For contended invariants, also pick a suitable **locking/atomic update/isolation** strategy.

## 14. How Do Isolation Levels Affect Multi-Step Operations?

Databases support different isolation levels:

- **READ UNCOMMITTED**: weaker visibility guarantees; exact semantics vary by DB.
- **READ COMMITTED**: transactions generally do not read uncommitted writes, yet consecutive reads can see newly committed values.
- **REPEATABLE READ**: restricts observed changes within a transaction; phantom/write-skew behavior varies by DB.
- **SERIALIZABLE**: guarantees outcomes equivalent to a serial transaction order, yet may abort conflicting transactions requiring retries.

Never assume an isolation name carries identical semantics across PostgreSQL, MySQL, SQL Server, and Oracle; locking and MVCC implementations differ.

### A Write-Skew Example

Rule: every shift must keep at least one doctor on call. T1 sees B on call and takes A off call; T2 sees A on call and takes B off call. Since each modifies a different row, **per-row** optimistic locking fails to detect the violation of "always keep one doctor."

In such cases, you need a constraint, lock, or transaction rule guarding **the whole invariant**, or suitable isolation with retries.

This proves `@Transactional` and per-entity `@Version` alone cannot enforce every invariant.

### Where Is Isolation Configured?

Spring example:

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void placeOrder(...) {
    // ...
}
```

Effective isolation depends on the transaction manager, datasource, and whether the method starts a new transaction or joins an existing one. When joining an existing transaction, a different isolation request on the inner method may not apply.

Never blindly raise all transactions to `SERIALIZABLE`: that spikes conflicts/retries and lowers throughput. Start from **specific invariants** and how your DB locks.

## 15. Multiple Products in One Order: Deadlocks

Suppose an order contains two products:

```text
Order A: orders Product 10, then Product 20
Order B: orders Product 20, then Product 10
```

If both transactions acquire `PESSIMISTIC_WRITE` in their own order:

```text
T1 locks Product 10
T2 locks Product 20
T1 waits for Product 20
T2 waits for Product 10

=> Deadlock can occur.
```

Databases normally detect deadlocks and roll back one transaction, yet the application must handle the error.

Risk-reduction strategy:

1. Normalize and merge quantities by product ID if a request repeats products.
2. **Sort product IDs in a deterministic order**.
3. Lock/update rows in that exact same order across all transactions.
4. Perform checks and deductions inside the same transaction.
5. On deadlock or serialization failure, roll back and consider a bounded retry of **the entire operation**.

```java
List<Long> sortedProductIds = request.productIds()
    .stream()
    .distinct()
    .sorted()
    .toList();

for (Long id : sortedProductIds) {
    InventoryStock stock = em.find(
        InventoryStock.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );
    // Validate and reserve per domain rules.
}
```

Consistent lock ordering **reduces** deadlocks, though cannot eliminate all deadlocks from indexes, FKs, triggers, or other workflows.

## 16. Idempotency When Multi-Step Requests Are Retried

In practice, clients time out and resend order requests. A timeout does not prove the earlier transaction rolled back: the DB may have committed while the response got lost on the network.

Without idempotency, retries create **two orders and double inventory deductions**.

### Using an Idempotency Key

Each request carries a stable key for one checkout attempt:

```text
requestKey = "customer-42:checkout-session-abc"
```

The database enforces a unique constraint over the appropriate scope:

```sql
UNIQUE (request_key)
```

Simple examples use a global unique key; multi-tenant or multi-operation systems normally need a composite key such as `(tenant_id, operation_type, request_key)`.

When two identical-key requests race concurrently, **a `SELECT` check before insert is insufficient**:

```text
Request A: SELECT key -> absent
Request B: SELECT key -> absent
Request A: INSERT key -> succeeds
Request B: INSERT key -> unique conflict
```

The DB unique constraint is the final safeguard. Handle duplicates deliberately:

- Same key and matching payload: return the previously persisted result (if contract permits).
- Same key with different payload: reject as a conflict.
- First transaction still in flight: wait or return an in-progress status per design.
- If insert triggers a constraint failure putting the transaction into a failed state, **do not query inside the broken `EntityManager`/transaction**; look up the committed result in a fresh unit of work when appropriate.

Idempotency is about **correct behavior under retries**, not merely catching and ignoring duplicate-key exceptions.

## 17. Outbox: Binding Events to the Order-Creation Transaction

When placing an order must notify another service, a direct yet risky approach is:

```java
@Transactional
public void placeOrder(...) {
    em.persist(order);
    kafkaProducer.send(...); // Sends directly mid-transaction.
}
```

Two failure windows:

- Message sent, then DB rolls back → downstream acts on a nonexistent order.
- DB commits, then app crashes before sending → downstream never hears about the order.

### Transactional Outbox

Inside the order-creation transaction:

```java
em.persist(order);
em.persist(new OutboxMessage(
    "ORDER_RESERVED",
    order.getId(),
    payload
));
```

Both the business row and the outbox row commit or roll back inside the same database transaction.

Then the publisher:

```text
Small publisher transaction:
    select a batch of unpublished outbox messages
    claim/lock appropriately
    COMMIT (depending on design)

Publish to broker:
    send event with stable eventId

Next publisher transaction:
    mark published
    COMMIT
```

Claiming, sending, and marking published have distinct failure windows. If sending succeeds and the publisher crashes before marking, the message gets re-sent. Hence consumers should implement deduplication:

```text
if eventId already processed:
    skip / return prior outcome
else:
    apply update and record eventId
    within the same local transaction
```

**Outbox does not make the broker part of the database transaction.** It stores a durable record enabling safe retries and linking business changes to publishing intent.

### Never Hold DB Locks While Publishing Over the Network

An outbox implementation should avoid holding row locks open while waiting on message brokers whenever possible. Options include claim/lease patterns, `SKIP LOCKED`, or change-data capture depending on DB/infrastructure, matched to delivery and retry semantics.

## 18. Saga: Business Workflows Spanning Multiple Databases

Some workflows cross multiple services:

```text
Order service DB
      |
      v
Payment service DB
      |
      v
Shipping service DB
```

When each service owns its own database, `@Transactional` in `OrderService` **does not cover** Payment DB or Shipping DB.

A *saga* decomposes the workflow into local transactions:

```text
T1: create PENDING order, reserve inventory
       |
       v
Event/Command: request payment
       |
       +--- payment success ---> T2: mark PAID
       |                            |
       |                            v
       |                      request shipping
       |                            |
       |                            v
       |                      T3: mark SHIPPED
       |
       +--- payment failed ----> T4: release inventory
                                  mark CANCELLED
```

If an earlier step committed and a later step fails, the system does not "roll back" every database. It executes **compensating transactions** per business rules.

Design essentials:

- Explicit intermediate states (`PENDING_PAYMENT`, `PAID`, `CANCELLED`, ...).
- Idempotent commands and events.
- Bounded retries, dead-letter queues, or manual intervention workflows.
- Genuine compensating actions: refunding is a distinct business action, not an `SQL ROLLBACK`.
- Reliable event emission (outbox).
- Handling late or out-of-order messages.
- Progress tracking and reconciliation.

### When Is a Saga Unnecessary?

If all three steps update **the same database** under one transaction manager, a single ACID transaction is simpler and stronger. Never introduce a complex saga merely to coordinate two repositories sharing the same database.

## 19. JTA, Resource-Local, and Resource Scopes

Hibernate can run under different transaction management environments.

### Resource-Local Transactions

In Java SE apps, `EntityManager` can manage transactions via `EntityTransaction`:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    InventoryStock stock = em.find(
        InventoryStock.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE
    );
    stock.reserve(quantity);

    PurchaseOrder order = new PurchaseOrder(
        UUID.randomUUID(),
        requestKey,
        productId,
        quantity
    );
    em.persist(order);

    em.persist(new OutboxMessage(
        "ORDER_RESERVED",
        order.getId(),
        "orderId=" + order.getId()
    ));

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Here all steps reside between `begin` and `commit` of a single resource-local `EntityManager`. Never call `commit` after every `persist`.

Where a framework transaction manager exists, let the manager own boundaries instead of calling `EntityTransaction` inside every repository.

### JTA / Container-Managed Transactions

In JTA environments, transactions are managed by the container/framework. Business code must not call `em.getTransaction().begin()`. The `EntityManager` participates in the environment-managed transaction.

JTA can coordinate multiple XA resources via protocols like two-phase commit when **properly configured** with compatible resources and transaction managers. However:

- Two ordinary datasources do not become XA merely because JTA is on the classpath.
- Distributed transactions add complexity, resource hold times, and recovery edge cases.
- HTTP services, email servers, or external systems without XA participants do not become transactional through JTA.

In microservices, many teams prefer local transactions + outbox/sagas over distributed transactions spanning every component.

## 20. Short Transactions That Still Cover the Invariant

Two opposite mistakes:

### Transaction Too Short

```text
BEGIN -> reserve stock -> COMMIT
BEGIN -> create order -> COMMIT
BEGIN -> outbox insert -> COMMIT
```

When all three must hold together, this causes partial commits.

### Transaction Too Long

```text
BEGIN
    load product
    lock stock
    call pricing service (2 seconds)
    call payment service (10 seconds)
    upload file (5 seconds)
    persist order
    send email
COMMIT
```

This holds connections and locks far too long, raising contention and timeout risks while external steps still cannot roll back.

### A Practical Boundary

```text
Before transaction:
    parse request
    syntax validation, authentication
    read rarely changing config
    pure computations where appropriate

Inside short transaction:
    load/lock contended state
    verify invariants against latest state
    mutate managed entities
    persist aggregate/outbox
    commit

After commit / separate workflow:
    publish events
    call payment
    send notifications
    reconcile/retry as needed
```

This does not mean every validation goes outside the transaction. **Validations depending on contended data**—such as sufficient stock, current ownership, or active quotas—must run inside the write transaction under suitable concurrency protection.

## 21. Is Reading Before a Transaction Safe?

Suppose a controller checks stock first:

```java
int available = inventoryRepository.findAvailable(productId);

if (available >= quantity) {
    orderService.placeOrder(...);
}
```

Between that check and `placeOrder` acquiring a lock/updating stock, someone else can buy the item. The earlier `available` value is **stale**.

Therefore:

- Early checks help deliver fast UX feedback.
- Yet the committing transaction **must re-verify critical invariants inside the write transaction** using locking or conditional updates.
- Never treat an earlier read as a "reservation ticket" guaranteeing stock remains available.

This applies equally to unique username checks, remaining seats, credit limits, group sizes, and other contended rules.

## 22. Avoid Passing Detached Entities Across Chained Transactions

Multi-step workflows often span multiple services. If service A returns an entity after closing its persistence context and service B tries to modify it, the object is **detached**.

Example:

```java
PurchaseOrder order = orderQueryService.load(id);
// Query service already closed its transaction/context.

order.changeStatus("PAID");

// No guarantee the write service's Hibernate context tracks this object.
```

The cleanest fix is passing **IDs/commands**, then loading a managed entity inside the write transaction:

```java
@Transactional
public void markPaid(UUID orderId) {
    PurchaseOrder managed = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (managed == null) {
        throw new IllegalArgumentException("Order not found");
    }

    managed.markPaid();
}
```

This assumes `markPaid()` enforces valid state transitions. When workflows span multiple transactions, do not pass one Java entity instance across transactions as the unit of work.

Using `merge(detached)` fits certain cases, yet copies **the entire detached graph** and can overwrite concurrent updates unless controlled. For targeted updates, loading the managed entity and invoking domain methods is usually safer and clearer.

## 23. Transaction Context Does Not Auto-Propagate Across Threads

Spring/Hibernate transactions are normally bound to the executing thread/context per framework integration. If code runs:

```java
@Transactional
public void placeOrder(...) {
    em.persist(order);

    CompletableFuture.runAsync(() -> {
        // Never assume this shares the transaction or EntityManager.
        updateInventory();
    });
}
```

the async task executes on another thread outside the caller's transaction and persistence context.

Furthermore, Hibernate `Session` and JPA `EntityManager` are **not thread-safe**. Sharing one `Session` across threads is a bug.

If a step must commit with order placement, execute it **synchronously in the same unit of work** or restructure into the same DB operation. If it can run asynchronously, emit a message/outbox and treat it as **a separate transaction with explicit intermediate states**.

### `@Async` and `@Transactional`

Placing both annotations on one method or calling an async method from an active transaction never creates a single cross-thread database transaction automatically. If an async worker has `@Transactional`, it gets **its own separate transaction**.

Define **post-commit event emission** and retry/idempotency rules explicitly rather than stacking annotations hoping for atomicity.

## 24. Do Not Hold One Transaction Across Huge Loops

A batch job importing 500,000 records has multiple steps per item. Two scopes exist:

- **Per-item business transaction:** each item wraps all writes that must commit together.
- **Whole-batch transaction:** all items commit or roll back together.

Neither fits every problem. Demanding "all 500,000 items or nothing" creates massive transactions with long locks, huge undo/WAL logs, and fragile operations.

If business rules tolerate item-level or chunk-level independence, use **chunk transactions**—say 100–1,000 items per transaction—with checkpoints and retries.

### Distinguishing Chunk Boundaries from `flush`/`clear`

```java
for (int i = 0; i < items.size(); i++) {
    persistItem(items.get(i));

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}
```

`flush()/clear()` **does not start a new transaction**. If the whole loop runs inside one transaction, only one final commit exists; a final rollback can still undo all previously flushed SQL.

To commit each chunk separately, give each chunk a real transaction boundary managed by the transaction manager, alongside clear retry and deduplication semantics.

## 25. Impact on Lazy Loading and Service-Layer Transactions

When a repository returns an entity with lazy associations:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
```

if a controller/serializer reads an uninitialized association after the transaction/persistence context closes, `LazyInitializationException` occurs.

The solution is **not** stretching the write transaction across HTTP serialization just so getters work. Design fetch plans and return DTOs:

```java
@Transactional(readOnly = true)
public OrderView getOrder(UUID id) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    return new OrderView(
        order.getId(),
        order.getStatus()
    );
}
```

`OrderView` is a DTO/record with a matching constructor, and the entity provides corresponding getters. For views needing associations, explicitly fetch or project required data **inside an appropriate read boundary**.

Use-case transaction boundaries do not require leaking **managed entities** across every layer of the application.

## 26. Read-Only Transactions Are Not Order-Creation Transactions

Spring supports:

```java
@Transactional(readOnly = true)
public OrderView findOrder(UUID id) {
    // ...
}
```

Read-only helps the framework/ORM optimize reads depending on config. Yet **never use `readOnly = true` for workflows requiring dirty checking and committing writes**. Integrations may configure Hibernate's flush mode to skip flushing, causing managed-entity setters to produce no `UPDATE`.

Conversely, `readOnly = true` is neither a security feature nor an absolute DB constraint blocking all writes in every environment. Still configure database permissions appropriately when writes must be strictly prohibited.

For multi-step write operations, use a normal read-write transaction making intent clear.

## 27. Timeouts and Managing Long Transactions

A multi-step transaction can fail due to:

- Waiting too long on a lock.
- Slow queries.
- Deadlocks.
- Transaction timeouts.
- Connection drops.
- Failed optimistic lock checks.
- Constraint violations at flush.
- Database restarts/failovers.

Configure timeouts per policy:

```java
@Transactional(timeout = 10)
public void placeOrder(...) {
    // ...
}
```

This applies via the corresponding transaction manager; it does not guarantee aborting **every** external network call or running command at exactly 10 seconds across all drivers.

In multi-step operations, a timeout must be treated as **failure of the entire unit of work**, never as "skip the stock update yet keep the order."

When retrying:

- Retry only transient/retryable failures (e.g., certain deadlocks/serialization conflicts).
- Retry **the entire unit of work** inside a fresh transaction.
- Use idempotency keys in case the prior request committed yet lost its response.
- Avoid unbounded retries and never retry non-idempotent charges/payments.
- Never reuse an `EntityManager` after a serious transaction failure.

## 28. Enforcing Invariants with Database Constraints

Transactions ensure steps commit together, yet data still needs **schema-level guardrails**.

Examples:

```sql
ALTER TABLE inventory_stock
    ADD CONSTRAINT ck_stock_non_negative
    CHECK (available_quantity >= 0);
```

For idempotency:

```sql
ALTER TABLE purchase_orders
    ADD CONSTRAINT uq_order_request_key
    UNIQUE (request_key);
```

These illustrate crucial constraints; if your schema already defines equivalent constraints, do not duplicate them. Actual migrations should reflect existing schema state.

### What Happens When a Constraint Is Violated?

Hibernate detects it at **flush** or commit depending on when SQL/constraints are evaluated. On violation, the exception usually requires rolling back the transaction.

Code must never do:

```java
try {
    em.persist(order);
    em.flush();
} catch (PersistenceException ex) {
    // Wrong: acting as if only the order insert failed,
    // and proceeding to commit the modified inventory.
}
```

Unless explicit savepoint/transaction policies are designed for it, a JPA transaction hitting a persistence exception is generally unfit to continue. Rolling back the whole unit of work is the right choice.

### Java Validation and DB Constraints Complement Each Other

- Java validation gives early, clear business error messages.
- DB constraints protect against all writers, including jobs, migrations, and other services.
- Locking/isolation protects invariants under concurrency.
- Transactions ensure a set of writes commits or rolls back as one group.

You cannot use **just one** of these four mechanisms to replace the other three.

## 29. Multi-Step Business Scopes Are Not Always One Transaction

User onboarding example:

1. Create account.
2. Send verification email.
3. User clicks link.
4. Verify OTP code.
5. Activate account.

You cannot hold a database transaction open from step 1 until the user clicks the email hours later. This workflow requires **intermediate states and multiple transactions**.

```text
T1: create User(status=PENDING_VERIFICATION) + outbox email
COMMIT

Email delivered (external)
User clicks link

T2: verify token, activate User, store audit/outbox
COMMIT
```

Each transaction is **a local atomic unit**, while the broader workflow is coordinated via states and events.

General rule:

- **Short business interaction writing to one DB with unified invariants:** usually one transaction.
- **Workflow spanning time, humans, external services, or multiple DBs:** split into multiple transactions with explicit coordination.

## 30. Testing Transaction Boundaries: What Must Be Proven?

For multi-step use cases, the highest-value tests assert **database state after success or failure**, not merely how many times a repository method was called.

### 30.1. Success

An integration test verifies:

- Order row is persisted.
- Inventory decreased by the exact amount.
- Outbox event row is recorded.
- Request key prevents duplicates.
- State committed cleanly once the transaction ends.

### 30.2. Failure on the Final Step

For example, force a unique constraint failure on the order after modifying inventory:

```text
BEGIN
  update stock
  insert order -> UNIQUE violation
ROLLBACK

Expected:
  stock matches previously committed value
  no new order exists
  no new outbox event exists
```

Check more than the exception; verify **zero partial commits**.

### 30.3. Concurrency Contention

Run two transactions ordering quantities exceeding total stock. Verify only valid orders matching the invariant commit; the other fails or retries per policy.

With optimistic locking, test stale versions. With pessimistic locking, test lock timeouts and multi-product lock ordering.

### 30.4. External Side Effects

For outbox, verify:

- Business commit → outbox row exists.
- Business rollback → outbox row does not exist.
- Publisher crash/retry → same event ID may redeliver, yet consumer handles it idempotently.
- Payment failure → workflow enters failure state and compensates appropriately.

### 30.5. Beware `@Transactional` on Tests

In Spring Test, integration tests annotated with `@Transactional` auto-roll back at test end. If code under test joins the test-opened transaction, you may **fail to verify actual production commit boundaries**.

Therefore, when verifying use-case commit/rollback, structure test transaction boundaries explicitly (e.g., invoking the service through its proxy in independent transactions). Never rely solely on an auto-rolling-back test to prove production commits work.

## 31. Common Mistakes When Placing Transaction Boundaries

| Design Mistake | Possible Consequence | Solution |
|---|---|---|
| Separate transaction per repository save | Order saved without reserving stock, or vice versa | Let application service own the shared transaction |
| Calling payment API inside DB transaction | Long locks; DB rollback never refunds money | Outbox/saga, short local transactions |
| Swallowing exception and returning success | Transaction may commit remaining partial updates | Propagate error or mark rollback per policy |
| Throwing checked exception without rollback rule | Transaction may commit despite business failure | Configure `rollbackFor` / transaction policy |
| Using `REQUIRES_NEW` on step that must roll back together | Child commits independently before outer fails | Use `REQUIRED` and shared TM when atomicity is needed |
| Calling `@Transactional` via self-invocation | Transaction interceptor bypassed | Call through actual Spring bean/proxy |
| Sharing `EntityManager` across threads | Unsafe behavior; context does not auto-propagate | Dedicated context per unit of work |
| Equating `flush` with commit | Premature success reporting; misunderstood rollback | Separate SQL flush from transaction commit |
| Missing locks/concurrency controls | Two transactions both pass validation, breaking invariant | Pessimistic/optimistic locks, atomic updates, isolation |
| Checking uniqueness via `SELECT` only | Concurrent insert race | Unique constraint + idempotency handling |
| Retrying with same `Session` after failure | Context/transaction state unreliable | Roll back, open new transaction/context |
| Wrapping slow processing in transaction | Connection/lock contention, timeouts | Move non-DB work outside; keep transaction short |
| Using `MANUAL` flush mode and forgetting to flush | Commit may drop pending updates | Let TM manage flushing or handle `MANUAL` explicitly |
| Bulk DML followed by reading stale managed entities | Stale state drives wrong decisions | Flush/clear/refresh or separate workflows |
| Emitting events before DB commit | Downstream receives events for rolled-back data | Write outbox inside the same transaction |
| Ignoring duplicate events | Consumers apply side effects twice on retry | Idempotent consumer / inbox |

## 32. Choosing Boundaries for Three Classic Scenarios

### A. Transferring Money Between Two Accounts in One Database

Steps:

```text
BEGIN
  lock/load sender
  check sufficient balance
  debit sender.balance
  credit receiver.balance
  insert transfer record
COMMIT
```

If any step fails, roll back all. Require locking/isolation/constraints to protect balances under contention. With two accounts, lock in consistent ID order to curb deadlocks.

### B. Placing an Order + External Payment

```text
T1:
  reserve inventory
  create order PENDING_PAYMENT
  record outbox PaymentRequested
COMMIT

Payment worker:
  call provider with idempotency key

T2:
  record payment result
  update order status
COMMIT

If failed:
  T3 release reservation / cancel order
```

You cannot wrap that whole chain in one `@Transactional` in `OrderService` and expect SQL rollback to reverse the payment gateway.

### C. Editing a Profile and Writing an Audit Log in the Same Database

If the rule is "an audit row must exist if and only if the profile edit commits":

```text
BEGIN
  update profile
  insert audit_row
COMMIT
```

Both belong in the same transaction. Conversely, if you must record **attempted failed updates** even when the profile update rolls back, that is a different audit goal—potentially requiring an independent `REQUIRES_NEW` transaction or separate logging channel, recognizing that an **attempt** audit is not a **committed change** audit.

Never use one propagation setting expecting both conflicting meanings.

## 33. Process for Designing Transactions on a New Use Case

Follow these steps to pick the right boundary:

1. **Name the business operation** with a clear verb: "Place Order," "Transfer Funds," "Approve Request," "Cancel Booking."
2. **List required data mutations**: tables, entities, aggregates, outbox records.
3. **Write down post-commit invariants:** which conditions must always hold if the operation succeeds?
4. **Classify resources:** same database/transaction manager, or separate services, files, or brokers?
5. **Isolate the local atomic core:** group same-DB writes that must succeed together into one transaction.
6. **Place the boundary at the use-case/application service** or equivalent handler so repositories join the same transaction.
7. **Determine lock ordering and concurrency strategy** for data mutable concurrently.
8. **Define rollback policy:** runtime/checked exceptions, validation handling, timeouts, retries.
9. **Decouple external side effects:** outbox, events, sagas/compensation as needed.
10. **Design idempotency:** duplicate requests, lost responses, redelivered messages, ambiguous commits.
11. **Keep transactions short:** avoid waiting on networks, users, or unnecessary heavy work while holding locks.
12. **Verify success and failure against database state:** zero partial commits; concurrency preserves invariants.
13. **Monitor in production:** duration, lock waits, deadlocks, rollbacks, connection pool usage, and outbox lag.

The goal is not maximizing `@Transactional` annotations; the goal is **getting the transaction boundaries right**.

## 34. Self-Check Questions

### Question 1: Repositories already have transactions; do we still need a transaction on the service?

If the use case writes three entities as **one atomic group**, usually **yes**. Individual repository transactions do not guarantee all three commit together. An outer service transaction with matching propagation unites them into one unit of work.

### Question 2: Does a `@Transactional` method calling three repositories always share one transaction?

Not unconditionally. It depends on proxy interception, propagation, transaction manager, datasource, thread boundaries, and configuration. Inspect the **actual execution boundary**, not annotation counts.

### Question 3: If `em.flush()` runs after reserving stock and then order insertion fails, is stock permanently deducted?

If both share **the same database transaction** and it rolls back cleanly, the flushed stock update rolls back too. Flush is not commit.

### Question 4: Can `REQUIRES_NEW` be used to "guarantee" stock reservation is saved?

That makes the reservation commit **independently**, risking reserved stock with no order if order creation fails. That is usually **undesirable** for atomic order placement.

### Question 5: Does `@Transactional` prevent two buyers from overselling stock?

Not on its own. You need a concurrency mechanism such as pessimistic locking, optimistic locking with retries, atomic conditional updates, or suitable isolation/constraints.

### Question 6: Is sending email right after the service returns reliable?

Not completely. The process can crash between commit and sending email, or email delivery can fail/time out. For reliable notifications/events, consider outbox and retries.

### Question 7: Should an operation spanning multiple hours be one database transaction?

Normally no. Model it as a multi-state workflow with multiple short local transactions and compensation where needed.

### Question 8: Does catching an exception inside a transaction always trigger rollback?

No. If the exception is swallowed and the transaction wasn't marked rollback-only, the method can return normally and commit. Define rollback policies explicitly.

### Question 9: Can a transfer across two distinct databases rely solely on `@Transactional`?

A single annotation does not create an ACID transaction across independent datasources. You need proper resource coordination (such as JTA/XA where truly supported) or a multi-transaction architecture with explicit states and consistency handling.

### Question 10: Do you need to call `save` after modifying a managed entity?

Normally no, when managed by Hibernate inside an active read-write transaction. Dirty checking and flush handle the update. Watch out for read-only/immutable mappings and flush modes.

## 35. Key Takeaways

- **Transaction boundaries should follow business operations** whose database steps must succeed together, not arbitrarily per SQL statement or per repository method.
- **Application services / use cases** are usually the right place to start and end transactions since they know the operation's full invariants.
- **One transaction in one database** lets stock reservation, order creation, and outbox writes commit or roll back atomically.
- **`@Transactional` does not guarantee every call runs inside a transaction**: proxy/self-invocation, propagation, threads, and transaction managers all matter.
- **`REQUIRED`** usually fits when child methods must join the current transaction; **`REQUIRES_NEW`** starts an independent transaction and can break desired atomicity.
- In Spring, default rollback usually targets unchecked exceptions; checked exceptions may require explicit rollback rules.
- **Flush differs from commit**: SQL can reach the DB before transaction completion and still roll back.
- **Atomicity differs from isolation**: individual transactions do not prevent all race conditions. Inventory, limits, transfers, and multi-row invariants need proper locking/constraints/concurrency design.
- **Never hold DB transactions across slow network calls**, and never expect DB rollback to undo payments, emails, or already-published messages.
- **Outbox** ties events to committed changes; **sagas/compensation** manage multi-transaction workflows and external side effects.
- **Idempotency and retries** are vital for client timeouts, deadlocks, and redelivered events.
- **Keep transactions as short as possible yet wide enough to protect invariants**: never slice atomicity arbitrarily and never stretch transactions over multi-hour workflows.
- Test **success, failure, and concurrency cases**, verifying data never lands in a partial-commit state.

**Conclusion:** Hibernate handles entity mapping and database synchronization, yet **the application must define which business unit needs atomicity**. Well-placed transaction boundaries keep related changes consistent on both success and failure. When operations cross beyond a single ACID resource, split them into local transactions with clear states, coordinated via outbox, idempotency, and compensating actions instead of forcing one database transaction beyond what it can guarantee.
