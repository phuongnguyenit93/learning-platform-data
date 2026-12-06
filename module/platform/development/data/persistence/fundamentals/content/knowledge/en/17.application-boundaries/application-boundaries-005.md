# Unit of Work and Change Tracking

An order placement request may need to decrement inventory, transition order status, and record an audit log entry. If each repository writes immediately and commits independently, an error in the final step leaves the business state half-finished. On the other hand, when using JPA/Hibernate, a developer might merely modify a field on a Java object without calling `UPDATE` directly, yet the database still receives the SQL statement when the transaction synchronizes.

To explain both behaviors, we must understand the **unit of work (UoW)** and **change tracking (dirty checking)**. These are core concepts in the **Application Boundaries** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module: designing a Java persistence layer that connects data models, schemas, and queries with transactions, isolation, error handling, and performance. This lesson focuses on general principles and implementations using **JPA/Hibernate, Spring**, and **JDBC**; specific details such as exact SQL emission timing and execution order depend on the ORM provider, flush mode, and configuration.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain how a UoW defines **the set of changes to be processed together** and its role in a business operation.
- Distinguish **UoW, persistence context, transaction, and repository**; recognize that they relate closely without being identical.
- Describe the JPA entity lifecycle states: **new/transient, managed, detached, and removed**.
- Understand **dirty checking**, the identity map, how an ORM detects changes, and how it emits SQL at **flush**.
- Distinguish **flush** from **commit**; predict outcomes upon rollback or when flush detects an error.
- Place transaction boundaries at the appropriate application layer and resolve contention via optimistic locking or conditional updates.
- Recognize write paths that bypass tracking, such as **bulk updates**, native SQL, operations through another `DataSource`, or serializing detached objects.

## 2. A Unit of Work Is an Intentional Unit of Change

A **unit of work** is an organizational pattern in which changes belonging to a single task are **tracked and coordinated** before being sent to storage. In an ORM, a UoW typically tracks loaded objects, new objects, modified objects, and objects marked for deletion, then emits the corresponding SQL statements during synchronization.

Consider the **confirm order** use case:

~~~text
User confirms order
          |
          v
Application service: ConfirmOrder
          |
          +-- Load order
          +-- Verify status and tenant permission
          +-- Load inventory
          +-- Check stock availability, decrement quantity
          +-- Mark order = CONFIRMED
          +-- Write audit/outbox if business rules require
          |
          v
Synchronize changes to database
          |
          v
COMMIT all or ROLLBACK all
~~~

The unit of work here is **one business intent**, not simply "one `UPDATE` statement" or "one repository call." If order confirmation succeeds, the mandatory changes must be consistent; if any step fails, the transaction must undo all uncommitted work.

A UoW has two aspects:

1. **Application organization aspect:** deciding which changes belong to the same use case, who owns the entities, and when persistence occurs.
2. **DB synchronization aspect:** tracking and translating changes into `INSERT`/`UPDATE`/`DELETE`, coordinating commit/rollback with the transaction mechanism.

Not every UoW has an automatic change tracker. **Plain JDBC** can still implement a unit of work by coordinating a single `Connection` and transaction, with the application explicitly choosing the SQL to run. Conversely, **JPA** provides a persistence context to track entities, yet the application still must design proper business boundaries.

## 3. Distinguishing Concepts Commonly Conflated

| Concept | Primary Responsibility | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| **Application service / use case** | Defines one business task and step sequence | Does not automatically create a transaction unless configured |
| **Unit of work** | Collects, tracks, and coordinates a task's changes | Does not automatically create ACID across independent systems |
| **Persistence context (JPA)** | Manages entities, identities, and changes to synchronize | Does not mean a transaction is open in every scope model |
| **EntityManager** | API to interact with persistence context: find, persist, remove, flush | Does not know all business rules on its own |
| **Repository / DAO** | Reads/writes data per chosen abstraction | Should not unilaterally commit the whole use case |
| **Database transaction** | Provides ACID boundaries per DBMS and isolation level | Does not manage side effects like emails or external APIs |
| **Connection / DataSource** | Access channel and connection resource management | Does not automatically combine multiple connections into one transaction |

In the common Spring + JPA organization, an application service call annotated with **@Transactional** establishes a transaction boundary; repositories using `EntityManager` join that transaction. The persistence context is typically bound to that transaction. However, JPA also supports other context scopes such as **extended persistence contexts**; therefore, you cannot equate "persistence context = transaction" in every situation.

## 4. Entity Lifecycle and What Is Tracked

An entity in JPA moves through four main states:

| State | Characteristics | Are Property Changes Auto-Synced? |
| --- | --- | --- |
| **New / transient** | Fresh Java object, not yet managed by a persistence context | Not yet; requires `persist` or appropriate cascade |
| **Managed** | Managed by the current persistence context | Usually yes: dirty checking detects and sends changes to the DB at flush |
| **Detached** | Previously managed, now outside the context in question | Not auto-synced; must be reloaded or intentionally merged |
| **Removed** | Entity marked for deletion within the context | ORM emits `DELETE` per flush rules, possibly not immediately |

The example below illustrates loading and then modifying an entity:

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
order.confirm();                  // Mutates a managed object.
// Calling entityManager.persist(order) is unnecessary.
// On flush, the ORM can emit an UPDATE for the new state.
~~~

If the object is **detached**:

~~~java
PurchaseOrder detachedOrder = loadInOldPersistenceContext();
// The old context has ended; this object is no longer managed.
detachedOrder.confirm();
// Changes here are not automatically saved to the DB.
~~~

The method name **loadInOldPersistenceContext** merely represents how the application loaded data earlier. The example contrasts object states; complete code must define the method and manage the `EntityManager` lifecycle explicitly.

Remember: **having a row's ID does not mean the object is managed**. Two Java objects with the same primary key belonging to different contexts are not the same managed instance.

## 5. Identity Map: One Managed Instance per Identity

Within a persistence context, JPA maintains the rule of **one managed entity instance per entity type and primary key pair**. This is commonly called the **identity map** or first-level cache:

~~~java
PurchaseOrder first = entityManager.find(PurchaseOrder.class, 100L);
PurchaseOrder again = entityManager.find(PurchaseOrder.class, 100L);

boolean sameReference = first == again; // Usually true within the same context.
~~~

This gives the UoW a single consistent representative for each tracked row. If two parts of a use case both modify a managed entity, they operate on the exact same instance.

However:

- The identity map is **not an application-wide cache**; its scope is the persistence context.
- The identity map does not automatically refresh data just committed by another transaction.
- JPQL queries can still send SQL even when some entities are already managed; the identity map does not mean every query is served from RAM.
- A managed entity may hold stale data from an earlier snapshot/load. When freshness matters, consider **refresh**, locking, or a suitable concurrency strategy rather than assuming `find` is always up to date.

## 6. How Does Dirty Checking Work?

**Dirty checking** is the ORM mechanism that detects whether a managed entity has changed relative to the state it is tracking. In Hibernate, this typically relies on a state snapshot of the entity, or bytecode enhancement/other tracking strategies depending on configuration.

~~~text
Load managed entity
    |
    +-- DB: status = NEW, total = 500
    +-- Context records initial state
    |
Java code calls order.confirm()
    |
    +-- Current entity: status = CONFIRMED, total = 500
    |
Flush
    |
    +-- Check attributes needing synchronization
    +-- Queue appropriate UPDATE statement
    +-- Send SQL to DB
~~~

Example:

~~~java
@Transactional
public void confirmOrder(long id) {
    PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);
    if (order == null) {
        throw new IllegalArgumentException("Order does not exist");
    }
    order.confirm();
    // No manual update() call here.
}
~~~

When the transaction manager finishes the method and proceeds to commit, the persistence context is normally flushed and valid changes are synchronized to the DB. **Not seeing an `UPDATE` statement immediately at the `order.confirm()` line is normal.**

Three limits to remember:

1. Dirty checking applies to **managed entities** and attributes/associations trackable by the provider; it does not track arbitrary Java objects.
2. Mutating a collection, association, or embeddable must obey mapping/cascade/ownership rules. Do not infer from modifying a Java list that a foreign key or join table will automatically update.
3. The ORM may optimize SQL emission. Re-assigning the same old value might emit no `UPDATE`; exact SQL count and ordering depend on the provider, mappings, and flush mode.

## 7. Persist, Remove, Flush, and Commit Do Not Mean the Same Thing

| Operation | Meaning in JPA | Equivalent to Commit? |
| --- | --- | --- |
| **persist(entity)** | Makes a new entity managed, scheduling insert as needed | No |
| **find(...)** | Loads entity by ID, usually returning a managed entity if present | No |
| **remove(entity)** | Marks a managed entity for deletion upon sync | No |
| **flush()** | Synchronizes pending context changes to the DB inside the transaction | **No** |
| **clear()** | Detaches all entities from the current context | No; also not a rollback |
| **detach(entity)** | Detaches one entity from the context | No |
| **merge(detached)** | Copies state into a managed instance and returns that instance | No |
| **transaction commit** | Commits the DB transaction per the active management mechanism | Yes: DB confirmation boundary |
| **transaction rollback** | Reverts uncommitted SQL effects of the transaction | Does not revert in-memory Java objects back to old values |

### 7.1. Flush Is SQL Synchronization, Not Durable Confirmation

~~~text
BEGIN
    order.confirm()       (mutates managed object)
    entityManager.flush() (DB may receive UPDATE)
    ... business error ...
ROLLBACK                 (uncommitted UPDATE is undone)
~~~

**A successful flush does not mean data is committed.** Other transactions still obey isolation levels and may not yet see the changes. After rollback, the DB discards uncommitted results, yet any Java object reference you still hold may retain the mutated state; do not keep using that object as proof the DB confirmed the change.

### 7.2. When Does an ORM Auto-Flush?

In the common **AUTO** flush mode, the ORM may flush before commit and when needed so queries observe pending changes consistently. Details depend on query type, provider, and mapping; do not assume **every `SELECT` flushes** or **no `SELECT` flushes**.

With JPA **FlushModeType.COMMIT**, synchronization is typically deferred further, though exact effects on pre-commit query results are specification-bounded. Hibernate also offers provider-specific flush modes. If a problem needs an explicit SQL boundary, call **flush()** intentionally and inspect errors rather than guessing.

Certain ID generation strategies, such as **IDENTITY** columns, can force the ORM to `INSERT` early to obtain the generated key—well before you expect flush. Thus, **persist does not guarantee delaying SQL until the end of the method**.

## 8. Practical Example: Confirming an Order in One UoW

Suppose a tenant has an order in `NEW` status and an inventory row for a product. Confirming the order must verify tenant ownership, decrement inventory, change order status, and save a business event to publish after commit.

### 8.1. Minimal Entities

This example uses Jakarta Persistence and modern Java. Classes are abbreviated to illustrate UoW, omitting full constructors, getters, and mappings for every domain:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

enum OrderStatus { NEW, CONFIRMED, CANCELED }

@Entity
@Table(name = "purchase_orders")
class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private long tenantId;

    @Column(name = "product_id", nullable = false)
    private long productId;

    @Column(nullable = false)
    private long quantity;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public long tenantId() { return tenantId; }
    public long productId() { return productId; }
    public long quantity() { return quantity; }

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException("Only NEW orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_stock")
class InventoryStock {
    @Id
    private Long productId; // Example: productId is a global identifier.

    @Column(name = "tenant_id", nullable = false)
    private long tenantId;

    @Column(nullable = false)
    private long available;

    @Version
    private long version;

    protected InventoryStock() {}

    public long tenantId() { return tenantId; }

    public void decrease(long quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        available -= quantity;
    }
}
~~~

**Modeling note:** this example uses a **global `productId`** as the primary key of `InventoryStock`. If different tenants can share the same `productId`, use a composite key (**tenant_id**, **product_id**) or a surrogate ID with an appropriate unique constraint. A `tenantId` attribute cannot replace authentication and access control.

### 8.2. Application Service Defining the Boundary

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirm(long tenantId, long orderId) {
        PurchaseOrder order =
                entityManager.find(PurchaseOrder.class, orderId);
        if (order == null || order.tenantId() != tenantId) {
            throw new IllegalArgumentException("Valid order not found");
        }

        InventoryStock stock =
                entityManager.find(InventoryStock.class, order.productId());
        if (stock == null || stock.tenantId() != tenantId) {
            throw new IllegalStateException("Inventory not found");
        }

        stock.decrease(order.quantity());
        order.confirm();

        // Both stock and order are managed entities.
        // Dirty checking will synchronize changes for both.
        // Write audit/outbox via the same EntityManager when business rules require.
    }
}
~~~

The flow above has a clear **@Transactional** coordination point: same `EntityManager`/persistence context, same transaction, same business unit. The developer mutates objects, while JPA/Hibernate tracks and emits `UPDATE`s for **stock.available** and **order.status** at flush.

Points to address when taking this example into a real application:

- Verify **tenantId** from an authenticated identity rather than trusting a client-supplied ID.
- **@Version** on both entities detects certain concurrent updates. Two transactions reading stock and both decrementing can trigger an optimistic locking error for one of them; the application must roll back and handle or retry the entire use case per policy.
- This example omits storing an idempotency key, order outcome, and outbox; those are additional requirements if the endpoint is auto-retried or emits events.
- To prevent an order from being confirmed twice, checking **status == NEW** combined with version/transactional constraints is necessary. Never assume duplicate requests are valid new operations.
- Even though the business method does not call `commit()`, the transaction manager can still fail at flush/commit **after the method body returns**; callers must handle exceptions at the transaction boundary.

### 8.3. Path of Changes Inside the UoW

~~~text
@Transactional starts
      |
EntityManager.find(order)    -> managed order
EntityManager.find(stock)    -> managed stock
      |
stock.decrease(qty)          -> stock dirty
order.confirm()              -> order dirty
      |
flush (automatic or explicit)
      |
UPDATE inventory_stock ... WHERE id = ? AND version = ?
UPDATE purchase_orders ... WHERE id = ? AND version = ?
      |
If no conflict/error -> COMMIT
If error/rollback-only -> ROLLBACK
~~~

This SQL is a conceptual sketch and does not promise the order of the two `UPDATE`s, exact column lists, or specific Hibernate dialect syntax. If **lock ordering** must be guaranteed to reduce deadlocks, design it explicitly in the data access layer rather than assuming the ORM emits SQL in setter-call order.

## 9. Change Tracking and Optimistic Locking Solve Different Problems

**Dirty checking** answers: "Which managed entities changed and need synchronization?" **Optimistic locking** answers: "Has the state this transaction relied upon already been modified by another transaction according to the version mechanism?"

With **@Version**, Hibernate/JPA typically emits an `UPDATE` equivalent to:

~~~sql
UPDATE inventory_stock
SET available = :newAvailable,
    version = :newVersion
WHERE product_id = :productId
  AND version = :oldVersion;
~~~

If the `UPDATE` affects **0 rows** because the version changed, the provider detects an optimistic locking conflict and the transaction must roll back. The failure may surface at **flush or commit**, not necessarily when `stock.decrease()` is called.

Two-transaction example:

~~~text
Initial: stock.available = 1, version = 3

T1 reads available=1, version=3
T2 reads available=1, version=3

T1 decrements to 0, UPDATE ... WHERE version=3 --> succeeds
T1 COMMITS, version becomes 4

T2 decrements to 0 in its own object
T2 UPDATE ... WHERE version=3 --> 0 rows, optimistic conflict
T2 ROLLS BACK
~~~

Without version control or equivalent locking, two read–modify–write flows on the same row can overwrite each other under several isolation levels/access paths. For a simple stock decrement, another option is a **conditional `UPDATE`** in the DB:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity
WHERE product_id = :productId
  AND tenant_id = :tenantId
  AND available >= :quantity;
~~~

Check the **updated row count** and continue within the same transaction. Choosing between ORM dirty checking + version vs. atomic SQL update depends on needs: domain model, contention level, row count, precondition checks, and how the application manages versions. **If mixing bulk SQL with managed entities, you must handle context state synchronization**, as covered next.

## 10. Detached Entities and the Risks of Merge

An entity object passed from a repository through multiple layers, stored in a web session, or serialized to JSON can become **detached** after the persistence context ends. Changes to a detached object are not automatically tracked by the current UoW.

JPA provides **merge**:

~~~java
PurchaseOrder managedCopy = entityManager.merge(detachedOrder);
// Values from detachedOrder are copied into managedCopy per JPA rules.
// detachedOrder remains detached; merge does not turn it into the managed instance.
~~~

Overusing `merge` carries risks:

- A detached object holding **stale data** can overwrite newer values without proper version/concurrency checks.
- HTTP payloads often carry only a subset of fields. Turning one directly into an entity and calling `merge` can let **null/default** values accidentally overwrite existing data.
- `merge` can cascade across mapped associations, causing unintended SQL.

A clearer approach for a profile-edit use case:

~~~java
@Transactional
public void rename(long id, String newName) {
    Customer customer = entityManager.find(Customer.class, id);
    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    customer.rename(newName); // Changes only the field allowed by business rules.
}
~~~

**Customer** here is a hypothetical application entity. The idea is to **load the managed entity and invoke checked domain behavior**, rather than mixing an incomplete DTO with full persistence state.

## 11. Bulk Updates / Native SQL Can Bypass the Change Tracker

When executing JPQL bulk `UPDATE`/`DELETE` or native SQL directly, changes can happen in the DB **without immediately updating managed entities already in the persistence context**:

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);

entityManager.createQuery(
    "UPDATE PurchaseOrder o SET o.status = :status WHERE o.id = :id"
)
.setParameter("status", OrderStatus.CANCELED)
.setParameter("id", orderId)
.executeUpdate();

// order in the context may still hold the old status.
~~~

That is a critical distinction:

| Write Path | Tracked by Dirty Checking? | Notes |
| --- | --- | --- |
| Mutating properties of a managed entity | Yes per ORM mechanism | SQL may wait until flush |
| **entityManager.persist/remove** | Manages new/removed entities | Check cascades and flush order |
| JPQL bulk `UPDATE`/`DELETE` | Bypasses usual per-managed-entity updates | Context can go stale; handle flush/clear/refresh |
| Native SQL/`JdbcTemplate` on same DB | Updates DB directly | JPA context may be unaware of changes |
| Writes from another app or service | Outside current context | Use versions, reload, cache invalidation, or suitable isolation |

Before bulk SQL, decide whether pending changes must be **flushed**; after bulk SQL, you may need **clear() or refresh()** to avoid using stale data. Yet **clear() detaches every entity from the context**, risking loss of **unflushed** managed changes. Never call `clear()` unconditionally without understanding its effects.

Some bulk update paths also do not auto-increment **@Version** the way standard managed entity updates do. If optimistic locking must hold across other write paths, design version updates, queries, and synchronization consistently.

## 12. Where Should the Transaction Boundary Live in a Java Architecture?

A maintainable structure:

~~~text
HTTP Controller
      |
      v
Application Service / Use Case  <-- decides transaction boundary
      |
      +-- Repository A
      +-- Repository B
      +-- EntityManager / JdbcTemplate
      |
      v
Database transaction
~~~

The **Controller** receives and validates requests at the protocol level; the **application service** checks preconditions and orchestrates work; the **repository** focuses on data access. For use cases where multiple changes must commit together, the transaction usually belongs on the **service**.

Do not let individual repository methods open and commit separate transactions when results must be atomic together:

~~~text
Wrong boundary:
  orderRepository.save(order)   --> COMMIT #1
  stockRepository.save(stock)   --> COMMIT #2
  auditRepository.save(audit)   --> error

Right concept:
  BEGIN UoW/transaction
    update order, stock, audit
  COMMIT if all steps succeed, otherwise ROLLBACK
~~~

Making the UoW too wide is harmful as well. Never hold a transaction open while waiting on user input, long CPU work, or slow external API calls. Keep transactions **short, intentional, and wide enough to uphold business invariants**.

## 13. Spring `@Transactional` and Propagation

Spring typically uses a transaction interceptor to establish transaction scope. Important rules:

- Default propagation **REQUIRED**: joins an existing transaction or starts a new one if none exists.
- **REQUIRES_NEW** starts an independent transaction. If audit uses `REQUIRES_NEW` and commits before the order transaction rolls back, the audit record may persist even though the order failed. That can be desirable for technical logs, but does not preserve atomicity with the order.
- **NESTED** can use savepoints when supported by the transaction manager/driver; it is not the same as an independent transaction.
- In common proxy mode, a method calling **this.someTransactionalMethod()** within the same bean typically bypasses the transaction interceptor for the internal call.
- By common default, Spring rolls back on **RuntimeException**/**Error**; checked exceptions may require **rollbackFor** or different rollback configuration.
- **@Transactional(readOnly = true)** is an optimization hint/behavior depending on provider and transaction manager; it is neither an authorization mechanism nor a guarantee that every write is impossible.

Example:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public OrderApplicationService(
            OrderRepository orders, InventoryRepository inventory
    ) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirm(long orderId) {
        var order = orders.findRequired(orderId);
        inventory.reserve(order.productId(), order.quantity());
        order.confirm();
    }
}
~~~

This example assumes **orders.findRequired** returns a managed entity and **inventory.reserve** joins the same transaction; real implementations must also check tenant, version, and business conditions. When using Spring Data JPA repositories, **save** can be needed for new or detached entities, though **mutating a managed entity does not always require calling `save`**.

### When Using Multiple Databases or Resources

A transaction manager for database A does not create atomic transactions across database B, a message broker, object storage, or HTTP APIs. If an operation must simultaneously write to the DB and publish an event, use a **transactional outbox** to persist the publish intent in the same DB transaction, then publish asynchronously. Consumers need idempotency because events may be delivered more than once.

With multiple `DataSource`s, verify which transaction manager each repository actually participates in. "Both having `@Transactional`" does not mean connections to independent databases commit atomically together.

## 14. JDBC Example: Unit of Work Without Automatic Dirty Checking

JDBC does not automatically detect that a Java entity's property changed. The application must issue SQL and use **a single `Connection`** to coordinate multiple steps inside one transaction:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcOrderUnitOfWork {
    private final DataSource dataSource;

    public JdbcOrderUnitOfWork(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long tenantId, long productId,
                        long orderId, long quantity) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                String updateStock = """
                    UPDATE inventory_stock
                    SET available = available - ?
                    WHERE tenant_id = ? AND product_id = ?
                      AND available >= ?
                    """;
                try (PreparedStatement st =
                             connection.prepareStatement(updateStock)) {
                    st.setLong(1, quantity);
                    st.setLong(2, tenantId);
                    st.setLong(3, productId);
                    st.setLong(4, quantity);
                    if (st.executeUpdate() != 1) {
                        throw new IllegalStateException("Insufficient stock");
                    }
                }

                String updateOrder = """
                    UPDATE purchase_orders
                    SET status = 'CONFIRMED'
                    WHERE id = ? AND tenant_id = ? AND status = 'NEW'
                    """;
                try (PreparedStatement st =
                             connection.prepareStatement(updateOrder)) {
                    st.setLong(1, orderId);
                    st.setLong(2, tenantId);
                    if (st.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Order missing or already processed");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

The strength of this style is **explicit SQL, conditions, and affected row counts**. The example focuses solely on the transaction of two `UPDATE`s; a real system must also ensure **the order matches the product/quantity being deducted**, prevent invalid deductions when callers supply mismatched IDs, maintain idempotency keys, and enforce reliable business states. When a rule spans multiple rows, apply suitable concurrency controls or extra constraints.

In this code, **rollback** is called if SQL or a business check fails. If the connection drops right at **commit()**, the client may not know whether the commit succeeded; never automatically re-run non-idempotent operations without a request ID and reconciliation mechanism.

With JDBC, repositories can receive the same `Connection` via a parameter or a service-managed unit-of-work/context. Do not open a new connection per step and assume the steps share the same transaction.

## 15. Change Tracking and Concurrency Control

Change tracking does not automatically prevent **lost updates**, **write skew**, or other business conflicts. If two transactions read the same initial state, having separate persistence contexts does not force them to agree on the final outcome.

### 15.1. Updating the Same Row

**@Version**/optimistic locking usually fits "load entity, edit property, save back." If the version mismatches, the transaction is rejected; you must decide whether to return a conflict error or retry the whole use case per business rules.

### 15.2. Rules Spanning Multiple Rows

For instance, two doctors on the same shift both read "2 doctors on call" and each marks themselves on leave. Two separate UoWs, each tracking a different entity, **can both commit** under some isolation levels, leaving nobody on call. That is **write skew**, which dirty checking alone cannot solve.

Protections include **SERIALIZABLE transactions** with retries, **locking a shared resource**, or a data model/constraint capable of enforcing the invariant directly. Always verify your DBMS's exact behavior.

### 15.3. Queries and Versions

Under concurrent writers, optimistic locking failures can appear **late at flush/commit**. Do not catch exceptions only around setter methods. Once a transaction is marked rollback-only, end it and start a new transaction if business rules allow retrying.

## 16. How UoW Relates to Testing and Observability

A proper test does not merely verify that a Java entity holds the new value before commit. You must inspect DB state **after the transaction genuinely completes**.

Useful scenarios:

1. **Success:** order confirmation and inventory deduction commit together; DB state and constraints are valid.
2. **Mid-flight error:** force an error in step two and verify the transaction rolls back step one.
3. **Concurrency:** two separate transactions race to reserve the last unit of stock; only valid requests succeed relative to final stock.
4. **Version conflict:** two transactions read the same version and both update; verify the provider's exception and rollback.
5. **Bulk SQL:** mutate the DB via bulk update and observe stale context data; use `refresh`/`clear` intentionally.
6. **Detached input:** submit a partial DTO and verify only allowed fields change without losing other data.
7. **Uncertain commit:** simulate a lost commit response and verify idempotency keys prevent duplicate effects.

In operations, monitor:

- **Transaction duration** and commit/rollback rates.
- Number of **INSERT/UPDATE/DELETE** statements emitted per use case to spot write amplification.
- Entities loaded, query count, and **N+1** patterns when ORMs load associations.
- **Optimistic lock failure** rate, deadlocks, lock waits, and timeouts.
- Active/pending pool connections and connection hold times.
- Flush/commit duration and DB query latency.

If a service edits a single entity yet emits many `UPDATE`/`SELECT` statements, inspect mappings, cascades, flush modes, lazy loading, and domain logic instead of hastily increasing pool size.

## 17. Common Mistakes When Placing UoW Boundaries

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every repository commits independently | Steps in one business flow can partially succeed | Place transaction in application service |
| Treating any object with an ID as managed | Editing detached object leaves DB unchanged | Understand entity lifecycle; load managed entity or merge intentionally |
| Equating **flush = commit** | Thinking data is durable when transaction can still roll back | Distinguish SQL synchronization from transaction commit |
| Relying solely on dirty checking for contention | Can suffer lost updates or write skew | Versions, conditional `UPDATE`, locks, or appropriate isolation |
| Merging DTOs straight into entities | Overwrites omitted fields or stale data | Map valid commands onto managed entities |
| Running bulk SQL and continuing with stale entities | Business decisions rely on inconsistent context state | Flush/refresh/clear at the right times |
| Calling **clear()** before flush | Discards pending managed changes | Flush intentionally or restructure UoW |
| Holding transactions across entire HTTP request | Occupies connections/locks long, hurts load and MVCC | Short transactions per use case |
| Calling external APIs pre-commit assuming rollback undoes them | Emails, messages, or payments still happen | Outbox, idempotency, or coordination mechanism |
| **@Transactional** skipped due to self-invocation | Transaction never starts as expected | Call through proxy/framework-managed boundary |
| Using **REQUIRES_NEW** for work tied atomically to use case | Partial save persists even if parent rolls back | Split transactions only when business-intended |
| Assuming `@Transactional` makes multiple DataSources atomic | Data sources can commit independently | Design distributed transactions or suitable eventual consistency |

## 18. Self-Check Exercises

### Exercise 1. Managed vs. Detached

Inside a **@Transactional** method, you call **entityManager.find()** and mutate **order.status**. Do you need to call **entityManager.persist(order)** to save the change? What happens if you mutate the object after the context closes?

**Hint:** A managed entity is typically tracked by dirty checking and synced at flush without re-persisting. Once detached, property changes are not auto-saved; reload the managed entity to update, or merge in a controlled way.

### Exercise 2. Flush Followed by Error

Inside a transaction, an application service mutates an order, calls **flush()** successfully, then fails a business check and rolls back. Does the DB keep the new `order.status`?

**Hint:** No. Flush may have sent the `UPDATE`, but it has not committed; rollback cancels the transaction's effects. The Java object reference may still hold the edited state, so never treat it as proof the DB persisted it.

### Exercise 3. Two Repositories, Two Connections

A service calls **orderRepository.update()** and **stockRepository.update()**. Each repository opens its own `Connection`, leaves auto-commit on, runs one `UPDATE`, and closes. If the stock step fails, why is there no atomic UoW?

**Hint:** The two `UPDATE`s are separate transactions; the order may already be committed. One shared transaction/connection or transaction manager must coordinate the steps properly.

### Exercise 4. Lost Update

Two transactions both load `stock.available = 1` and both decrement it to 0 via dirty checking. Is only one transaction guaranteed to succeed?

**Hint:** Not without a concurrency mechanism. `@Version` can detect conflicts; conditional `UPDATE` with **available >= 1** is also fitting when decrementing a single row. Handle conflicts and commit outcomes properly per isolation/DBMS.

### Exercise 5. Bulk Update

You load a managed entity with status `NEW`, then execute a JPQL bulk `UPDATE` changing status to `CANCELED`. Immediately afterward, code inspects the entity in the context. Which value might it see?

**Hint:** The managed entity may still show `NEW` because bulk operations bypass per-entity context synchronization. Choose an appropriate flush and refresh/clear strategy.

### Exercise 6. REQUIRES_NEW

An order confirmation use case has an audit step using **REQUIRES_NEW** that commits successfully. Afterward, the main transaction rolls back. Does the audit record remain?

**Hint:** Yes, it may persist because audit ran in an independent transaction. Use this only when logging failed attempts is desired; if audit must stay atomic with the order, do not split it this way.

### Exercise 7. Lost Commit Response

A transaction deducting stock and creating an order commits in the DB, but the network drops before the API receives the result. The client retries with the same payload. Are UoW and transactions alone enough to prevent duplicate creation?

**Hint:** Not enough. Each retry can start a new valid transaction. You need a stable request ID, unique constraints, persisted outcomes, and reconciliation on duplicate attempts.

### Exercise 8. Setting Scope

A service opens a transaction, edits an entity, calls an external shipping API taking 20 seconds, and only then commits. What are the main risks?

**Hint:** Connections and locks are held too long; MVCC versions accumulate longer, timeouts increase; the external API already took effect even if the DB rolls back. Shorten the UoW and use outbox/appropriate coordination.

## 19. Takeaways for Designing Persistence

A **unit of work** helps the application identify changes belonging to one business intent. The **persistence context and dirty checking** let JPA/Hibernate track edits on managed entities without issuing explicit `UPDATE`s on every setter. **Flush** sends changes to the DB per ORM rules, while **commit** confirms the transaction; rollbacks still cancel flushed SQL.

Place transaction boundaries in application services wide enough to cover mandatory steps, keep transactions short, manage entity lifecycles carefully, and understand write paths that bypass the change tracker. Under concurrency, combine **versions, conditional atomic `UPDATE`s, constraints, or suitable isolation**; under retries or external side effects, add **idempotency and outbox**. Together, these decisions keep a Java persistence layer faithful to business rules while giving clear control over errors, resources, and real-world production performance.
