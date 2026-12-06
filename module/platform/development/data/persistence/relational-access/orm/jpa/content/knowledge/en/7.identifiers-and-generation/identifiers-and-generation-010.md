# Distinguishing Issued Keys from Committed Data in JPA

In JPA, an entity can already hold an `id` value even though the corresponding record **has not yet been committed** to the database. This occurs across many key generation strategies: `SEQUENCE` can allocate an ID before the `INSERT` statement; `IDENTITY` typically receives the ID when the database executes `INSERT`; `UUID` can even be generated entirely on the application side. Regardless of how the key is issued, the transaction can still fail or roll back.

Core point to remember right from the start:

> **An issued key proves the entity has an identifier value; it does not prove data has been durably saved.**

To understand this boundary, distinguish four milestones: **issuing the identifier**, **managing the entity via `persist`**, **synchronizing SQL via `flush`**, and **confirming the transaction via `commit`**. Each milestone serves a distinct responsibility.

## 1. What Is an Issued Key? What Is a Commit?

### 1.1. Issued Key (Generated/Allocated Identifier)

An entity's primary key is declared using `@Id` or `@EmbeddedId`. When using `@GeneratedValue`, the JPA provider and/or database can generate the key value according to a chosen strategy.

Example:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

If `id = 101`, the application already knows **the identifier value selected for this entity**. You cannot conclude from that alone that a committed row with ID 101 exists.

An ID value can even be self-assigned by the application prior to calling `persist()`:

~~~java
Invoice invoice = new Invoice("INV-2026-0001");
// No INSERT transaction has happened yet, yet the identifier already exists.
~~~

Thus, **having an ID** and **a committed record existing** are two conceptually independent conditions.

### 1.2. Committed Data

A transaction containing an `INSERT` operation commits when the transaction manager and database confirm the transaction succeeded. For an ACID-compliant relational database transaction, a successful commit is the boundary confirming the transaction's changes.

Illustrative SQL:

~~~sql
BEGIN;

INSERT INTO purchase_order (id, description)
VALUES (101, 'Mechanical keyboard');

COMMIT;
~~~

If `COMMIT` is replaced with `ROLLBACK`, the insert within that transaction is discarded:

~~~sql
BEGIN;

INSERT INTO purchase_order (id, description)
VALUES (102, 'Wireless mouse');

ROLLBACK;
~~~

In both examples, the ID numbers are already known. Only the first transaction committed successfully.

### 1.3. Comparison Table

| Question | Issued Key | Committed Data |
|---|---|---|
| Is there an identifier value? | Yes | Usually yes for entities with primary keys |
| Has SQL `INSERT` definitely run? | No | Yes, if the record-creating transaction committed successfully |
| Have DB constraints definitely passed? | No | Passed all checks required for successful commit |
| Can the transaction still roll back? | Yes | A committed transaction cannot be rolled back by that transaction |
| Can other transactions read the record? | Not guaranteed | Depends on isolation/snapshot and DB access, yet data is committed |
| Does it prove business payment/shipping finished? | No | No; depends on business state and other systems |

From this table, `entity.getId() != null` only answers a question about **identifier presence**, not commit status.

## 2. Entity Lifecycle, Flush, and Transactions Do Not Coincide

Picture a simple flow:

~~~text
new PurchaseOrder(...)
        |
        |  newly created Java object
        v
entityManager.persist(order)
        |
        |  entity becomes managed by persistence context
        |  key may be issued before or after this step
        v
entityManager.flush()
        |
        |  provider sends/executes needed SQL in transaction
        |  INSERT may have already run earlier if using IDENTITY
        v
transaction.commit()
        |
        |  DB confirms transaction succeeded
        v
Committed record
~~~

If at any point before commit the application calls `rollback()`, the transaction's data writes are discarded. The issued key value may still linger on the application side, and the key generator may have advanced.

### 2.1. `persist()`: Entering the Entity into the Persistence Context

~~~java
tx.begin();

PurchaseOrder order = new PurchaseOrder("Monitor stand");
em.persist(order);
~~~

`persist` tells JPA to manage a new entity and include it in the persistence workflow. Some strategies may emit SQL early, while others defer `INSERT` until flush or commit.

`persist` returning without throwing an exception **does not guarantee** that UNIQUE, FOREIGN KEY, or NOT NULL constraints have been checked, nor does it guarantee the transaction will commit.

### 2.2. `flush()`: Synchronizing Changes with the Database

~~~java
em.flush();
~~~

Flush tells the JPA provider to synchronize pending changes in the persistence context with the database. Required `INSERT`, `UPDATE`, and `DELETE` statements may execute inside the active transaction.

Some data errors may surface right at flush; however, deferred constraints, transaction conflicts, or commit-time failures can still occur afterward.

**A successful flush does not mean a successful commit.** After flush, the transaction can still roll back.

### 2.3. `commit()`: Confirming the Transaction

~~~java
tx.commit();
~~~

In a JPA resource-local transaction, `commit` requests completing the active transaction successfully, usually including any necessary flush. When commit returns cleanly, the application has grounds to treat the transaction's data changes as confirmed under DB semantics.

Commit can fail due to constraints, deadlocks, timeouts, or connection failures. When commit throws an exception, handle it according to context; losing connection right during commit can leave the application **uncertain** whether the DB committed or not.

### 2.4. `rollback()`: Discarding Data Operations Without Necessarily Reverting IDs

~~~java
tx.rollback();
~~~

Rollback undoes the DB transaction's write effects per DBMS guarantees. It **does not necessarily**:

- Reset the Java object's `id` back to `null`.
- Reclaim numbers issued from a database sequence.
- Decrement an identity/auto-increment counter.
- Undo emails, HTTP requests, or messages already dispatched to external systems.
- Guarantee the old entity object can be safely reused in a new transaction.

## 3. Example Entity Using Auto-Generated Keys

An order entity can be declared as follows:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_generator"
    )
    @SequenceGenerator(
        name = "purchase_order_generator",
        sequenceName = "purchase_order_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "description", length = 200, nullable = false)
    private String description;

    protected PurchaseOrder() {
        // Constructor for JPA
    }

    public PurchaseOrder(String description) {
        this.description = description;
    }

    public Long getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }
}
~~~

In PostgreSQL, an illustrative schema can be:

~~~sql
CREATE SEQUENCE purchase_order_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    description VARCHAR(200) NOT NULL
);
~~~

`@Id` defines the primary key, `@GeneratedValue` picks the generation mechanism, and `@SequenceGenerator` declares the sequence used by the provider. None of those annotations confirms transaction commit status.

Using `allocationSize = 1` here simply keeps number allocation easy to observe. Real applications can use block-allocating optimizers; provider configuration and DB sequence increments must align.

## 4. `GenerationType.SEQUENCE`: Keys Can Be Allocated Before INSERT

With the `SEQUENCE` strategy, the provider usually needs the ID before building the `INSERT` statement. It can request a number from the database sequence or draw from a pre-allocated block.

PostgreSQL example:

~~~sql
BEGIN;

SELECT nextval('purchase_order_seq'); -- suppose it returns 501

INSERT INTO purchase_order (id, description)
VALUES (501, 'Notebook');

ROLLBACK;
~~~

Result:

1. The sequence returned `501`.
2. `INSERT` ran inside the transaction.
3. The transaction rolled back.
4. The table has no committed record created by this transaction with ID 501.
5. In PostgreSQL, `nextval` is not rolled back with normal transactions, so 501 can leave a gap in the key sequence.

An even clearer scenario:

~~~sql
BEGIN;
SELECT nextval('purchase_order_seq'); -- issues 502
ROLLBACK;
~~~

Even without any `INSERT`, value 502 was issued. This is concrete proof that **issuing an ID and persisting a record are two separate operations**.

### 4.1. Why Can the ID Exist Right After `persist`?

With many providers using SEQUENCE:

~~~java
tx.begin();

PurchaseOrder order = new PurchaseOrder("Headphones");
em.persist(order);

Long id = order.getId(); // May already be non-null here
~~~

The provider may fetch a sequence value upfront to reserve an ID for the entity. However, exactly when the key becomes available depends on strategy and implementation; never write logic assuming every provider issues keys immediately upon `persist`.

If you need to ensure the provider has synchronized required inserts within the transaction, use `flush()` appropriately, while remembering **flush is not commit**.

### 4.2. Gaps Are Not Proof of Lost Data

Suppose after several transactions the table holds:

~~~text
id   description
---  --------------
501  Order A
503  Order C
507  Order G
~~~

Missing 502 and 504–506 can come from rollbacks, constraint errors, sequence caches, block pre-allocation, or multiple application instances sharing the allocator. You cannot conclude missing IDs were once committed orders that got deleted.

Sequences also do not strictly reflect **commit order**. Transaction A can allocate ID 600 before Transaction B allocates 601, yet B commits before A.

## 5. `GenerationType.IDENTITY`: INSERT Can Run Early, Yet Still Uncommitted

With `IDENTITY`, the database typically assigns the key while executing `INSERT`. PostgreSQL example:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    description VARCHAR(200) NOT NULL
);
~~~

JPA mapping:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

The provider usually must send `INSERT` or use JDBC/database generated-key retrieval to learn the ID; thus SQL may need to execute earlier than with SEQUENCE.

~~~sql
BEGIN;

INSERT INTO purchase_order (description)
VALUES ('SSD Drive')
RETURNING id; -- suppose it returns 700

ROLLBACK;
~~~

Even though the database returned ID 700, `ROLLBACK` discards the inserted row within the transaction. Depending on the DBMS, identity/auto-increment counters are typically not fully reverted on rollback; never rely on continuity or key reuse unless guaranteed by your system.

Avoid concluding "IDENTITY generates keys after INSERT, so having an ID means saving succeeded." **A succeeded INSERT inside a transaction is not a commit.**

### 5.1. SQL May Be Sent at `persist` or `flush`

Depending on Hibernate/EclipseLink, transaction state, JDBC driver, and configuration, the provider may run SQL early to retrieve the ID or defer until an appropriate sync point. Therefore, never hardcode expectations around a single SQL schedule across all deployments.

The invariant principle is: an ID returned prior to commit still does not prove the transaction will complete successfully.

### 5.2. Relation to Batching

IDENTITY can hinder JDBC INSERT batching optimizations because the provider needs the generated key per record. Details depend on provider/driver/database; this is a performance difference and does not change commit boundaries.

## 6. `TABLE`, `UUID`, `AUTO`, and Self-Assigned Keys

| Strategy | Typical ID Allocation | Can ID Exist Before Commit? | Points to Note |
|---|---|---|---|
| `SEQUENCE` | DB number sequence or reserved block | Yes | Issued values may remain unused |
| `IDENTITY` | Auto-generated column on INSERT | Yes, after receiving generated key | INSERT may run prior to commit |
| `TABLE` | Generator table issues IDs | Yes | Locking/performance impact and allocation rules depend on provider |
| `UUID` | Provider generates UUID | Yes | ID can be generated without writing to DB |
| `AUTO` | Provider chooses strategy | Possibly | Never guess strategy without verifying |
| Self-assigned | Application sets `@Id` | Yes, even before `persist` | Self-assigned ID does not prove a DB record exists |

### 6.1. `GenerationType.TABLE`

Example:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "order_table_gen"
)
@TableGenerator(
    name = "order_table_gen",
    table = "id_generator",
    pkColumnName = "generator_name",
    valueColumnName = "next_value",
    pkColumnValue = "purchase_order",
    allocationSize = 10
)
private Long id;
~~~

The provider uses `id_generator` to issue values for `PurchaseOrder`. Updating generator rows, row locking, and transaction handling for number allocation depend on the provider and DB. A value issued by the generator table still does not prove the business record committed.

### 6.2. `GenerationType.UUID`

Jakarta Persistence 3.1 provides the `UUID` strategy:

~~~java
import java.util.UUID;

@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

UUIDs can be generated by the provider on the application side. Generating a UUID successfully requires no committed record whatsoever. UUIDs fit problems needing non-sequential keys, yet **are not a flag indicating durable save success**.

### 6.3. `GenerationType.AUTO`

~~~java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
~~~

`AUTO` lets the provider pick a strategy per configuration and database. On a different DB or after a provider upgrade, key allocation mechanics can change. To understand generation timing, inspect metadata, SQL logs, and real transactions.

### 6.4. Code-Assigned Keys

~~~java
@Entity
public class Shipment {

    @Id
    private String shipmentId;

    protected Shipment() {
    }

    public Shipment(String shipmentId) {
        this.shipmentId = shipmentId;
    }
}
~~~

Simply calling:

~~~java
Shipment shipment = new Shipment("SHIP-0009");
~~~

The object already holds `shipmentId` without necessarily ever being managed by JPA. There is no `persist`, SQL, or commit in this snippet. This is the clearest illustration of the independence between **ID value** and **persistence state**.

## 7. JPA Code: Having an ID Then Rolling Back

Suppose the `PurchaseOrder` entity above uses SEQUENCE and `emf` is a `RESOURCE_LOCAL` `EntityManagerFactory`.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

Long allocatedId = null;

try {
    tx.begin();

    PurchaseOrder order = new PurchaseOrder("Keyboard");
    em.persist(order);

    // Flush requests executing pending SQL inside the transaction.
    em.flush();

    allocatedId = order.getId();
    System.out.println("Allocated ID: " + allocatedId);

    // Simulate user canceling the operation:
    tx.rollback();
} finally {
    if (tx.isActive()) {
        tx.rollback();
    }
    em.close();
}
~~~

After `flush()`, the ID may have been allocated and the SQL `INSERT` executed. Yet when `rollback()` succeeds, the transaction's write changes are discarded. `allocatedId` remains a Java value in a variable, not proof the DB committed.

### 7.1. Checking in Another Persistence Context

To read back actual data after rollback, create a new `EntityManager`:

~~~java
EntityManager reader = emf.createEntityManager();

try {
    PurchaseOrder persisted =
        reader.find(PurchaseOrder.class, allocatedId);

    // In an isolated test, when the ID has not been reused,
    // persisted will be null after rollback.
} finally {
    reader.close();
}
~~~

Ensure the test uses an isolated schema/dataset with no concurrent transaction reusing IDs. This is only an observation example and does not prove general rules about whether sequences advance after rollback.

### 7.2. Do Not Keep Using the Old Entity Normally After Rollback

On rollback, the Java object may retain the allocated ID. JPA does not guarantee all object fields automatically revert to pre-transaction values. Entity management state and persistence context validity can also change depending on context/transaction type.

A practical approach is **closing the failed unit of work**, and if business logic needs a retry, starting a new transaction and instantiating or reloading objects cleanly. Never assume you can re-call `persist` on the exact same object after rollback with identical behavior across all providers.

## 8. JPA Code: Returning the ID Only After Successful Commit

If you want an order-creation method to return an ID signifying save success, place the commit boundary before returning the result.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class PurchaseOrderWriter {

    private final EntityManagerFactory emf;

    public PurchaseOrderWriter(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long createAndCommit(String description) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            PurchaseOrder order = new PurchaseOrder(description);
            em.persist(order);
            em.flush();

            Long generatedId = order.getId();

            tx.commit(); // Return ID to caller only upon success.
            return generatedId;

        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

In this style, the ID may have been allocated prior to `tx.commit()`, yet the method returns normally **only after `commit` succeeds**. If `flush`/`commit` fails, the method throws an error instead of returning an ID as a success signal.

This example does not specifically handle **ambiguous commit outcomes caused by connection loss**. If order creation requests can be retried, attach an idempotency key or unique business code to verify transaction outcome before recreating.

## 9. Spring `@Transactional`: Commit Boundaries Can Lie Outside the Method Body

In Spring Boot/JPA, transaction managers are typically used instead of calling `getTransaction()`:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PurchaseOrderService {

    private final EntityManager entityManager;

    public PurchaseOrderService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public Long createOrder(String description) {
        PurchaseOrder order = new PurchaseOrder(description);
        entityManager.persist(order);
        entityManager.flush();

        return order.getId();
    }
}
~~~

Inside the method body, `return order.getId()` executes while the transaction is still managed by Spring. If the call passes through a Spring proxy and that call **opened the outermost transaction**, Spring commits on the way back to the caller. The caller normally receives the return value only after commit succeeds; if commit fails, the caller receives an exception.

However, when this method participates in an already active outer transaction (e.g., `REQUIRED` propagation), the ID can be returned to the outer caller **before the outer transaction commits**:

~~~java
@Transactional
public void checkout() {
    Long orderId = purchaseOrderService.createOrder("Keyboard");

    // orderId already exists, yet the outer transaction has not finished.
    inventoryService.reserve(orderId);

    // If an exception triggers rollback later,
    // the earlier INSERT can also be rolled back.
}
~~~

Hence, **receiving an ID from a child service is not proof the overall transaction committed**.

Additionally, Spring's `@Transactional` usually relies on proxies/AOP; internal calls between methods on the same instance (*self-invocation*) may bypass the proxy. Always verify real transaction boundaries when analyzing logs.

### 9.1. `save()` and `saveAndFlush()` in Spring Data JPA

~~~java
PurchaseOrder saved = repository.save(order);
Long id = saved.getId();
~~~

`save` calls `persist` or `merge` depending on whether Spring Data detects the entity as new or existing. With `merge`, the returned instance can differ from the passed-in object; therefore, use the returned instance when reading updated state or IDs.

~~~java
PurchaseOrder saved = repository.saveAndFlush(order);
Long id = saved.getId();
~~~

`saveAndFlush` triggers SQL synchronization, **without guaranteeing an enclosing transaction has ended**. If participating in a larger transaction, all changes can still roll back after the method returns the entity.

All of the following signals are **insufficient** to prove commit:

- A repository returns an entity with an ID.
- `saveAndFlush` does not throw immediately.
- Logs display an `INSERT` statement.
- `entityManager.find(...)` finds the entity in the same persistence context.
- A child service method returns an ID to a parent service method.

## 10. Why `find()` Seeing an Entity Still Does Not Prove Commit

A persistence context has a **first-level cache**. If an entity is managed:

~~~java
tx.begin();

PurchaseOrder order = new PurchaseOrder("Printer");
em.persist(order);
em.flush();

PurchaseOrder same =
    em.find(PurchaseOrder.class, order.getId());

System.out.println(same == order); // usually true
~~~

`find` can return the exact object from the persistence context without hitting the database anew. That proves the entity is managed, **not that it has committed**.

Even a SQL query inside **the same transaction** can see the newly inserted uncommitted row:

~~~sql
BEGIN;
INSERT INTO purchase_order (id, description)
VALUES (900, 'Monitor');

SELECT * FROM purchase_order WHERE id = 900;
-- This transaction can see the record it wrote itself.

ROLLBACK;
~~~

Another transaction under standard `READ COMMITTED` isolation normally cannot see uncommitted rows, even though the writing transaction sees them. Under different isolation levels or snapshots, visibility of committed data also varies; never deduce one transaction's commit status from cached data or uncommitted reads.

### 10.1. Two Transactions and Observation Order

~~~text
Time        Transaction A                        Transaction B
---------   ---------------------------------    ---------------------------
T1          BEGIN                                BEGIN
T2          INSERT order(id=901)
T3          SELECT id=901 -> visible
T4                                               SELECT id=901
                                                 -> usually not visible yet
T5          COMMIT
T6                                               New query can see it,
                                                 depending on isolation/snapshot
~~~

At T4, the ID may already exist in both Java and DB Transaction A, yet the data is uncommitted. Never equate "readable inside Transaction A" with "visible to all other transactions".

## 11. Errors Can Occur After the ID Is Issued

### 11.1. Database Constraints

Suppose an entity has a unique business order code:

~~~java
@Column(name = "external_code", nullable = false, unique = true)
private String externalCode;
~~~

Two concurrent requests can receive **two distinct technical IDs**, yet both try to save the same `externalCode`. One request will hit a UNIQUE violation when SQL executes or at commit depending on constraint semantics. Having an ID already populated **does not help a request pass constraints**.

Likewise, FOREIGN KEY, NOT NULL, deadlocks, serialization failures, or timeouts can abort a transaction after the key was allocated.

### 11.2. Constraints May Be Checked Late

`em.flush()` surfaces many errors early, yet does not promise every constraint has been checked. Some constraints can be deferred until commit. Therefore, if business logic needs confirmation of success, inspect **the commit outcome**, not merely the flush outcome.

### 11.3. Connection Loss During Commit

There is another scenario besides normal rollback:

~~~text
Application                  Database
   |                            |
   |------ COMMIT request ----->|
   |                            | may commit successfully
   |<---- response lost --------X
   |
   | receives network error
   v
Uncertain whether the transaction committed
~~~

If the driver/app cannot determine the outcome due to connection loss, do not assume the transaction rolled back. Blind retries can create a duplicate order.

Common solutions:

- Store an **idempotency key** or unique business code alongside order data.
- On an uncertain outcome, query state using this stable key.
- Combine UNIQUE constraints with controlled retry logic to prevent duplicating orders.
- Separate "processing / uncertain / completed" statuses according to business needs.

## 12. Do Not Use Primary Keys as Contiguous Document Numbers

Some systems want primary keys to increment cleanly for display:

~~~text
Order 1001, 1002, 1003, 1004, ...
~~~

In reality:

~~~text
Issued keys:       1001   1002   1003   1004   1005
Committed:         1001          1003          1005
Rollback/error:           1002          1004
~~~

Gaps can stem from failed transactions, sequence caches, pooled optimizers, database restarts, or block allocations. This is normal and not evidence of deleted records.

| Value | Role | Must Be Contiguous? |
|---|---|---|
| Technical primary key | Identifies entity/row, supports relations and queries | Normally no |
| Business document number | Display, reconciliation, or audit per regulations | Depends on business/legal rules |
| Idempotency key | Identifies a business creation request for safe retries | No; just independent, stable, and properly scoped |

If business rules strictly prohibit gaps in document numbers, design a dedicated transactional business numbering mechanism handling rollbacks, cancellations, audits, and concurrency. Switching from `SEQUENCE` to `IDENTITY` provides no guarantee of continuous numbers.

### 12.1. ID Order vs. Commit Order

Suppose:

~~~text
T1: Transaction A fetches ID 200
T2: Transaction B fetches ID 201
T3: Transaction B commits
T4: Transaction A commits
~~~

ID 200 is smaller than 201 yet committed later. Never use ascending IDs to assert transaction completion order. If exact event ordering matters, design dedicated fields and recording mechanisms with explicit transaction semantics.

## 13. Do Not Trigger External Side Effects Before Transaction Commit

Risky example inside a service:

~~~java
@Transactional
public Long createOrder(String description) {
    PurchaseOrder order = new PurchaseOrder(description);
    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();

    emailGateway.sendOrderConfirmation(orderId); // Too early
    return orderId;
}
~~~

If the email goes out and the DB transaction later rolls back, the recipient gets a confirmation for an order that never committed. The same applies to publishing queue messages, calling shipping APIs, charging payments, or writing external files.

### 13.1. Post-Commit Events in Spring

In a suitable Spring application, publish a domain event inside the transaction and handle it in the after-commit phase:

~~~java
public record OrderCreated(Long orderId) {
}
~~~

In the service:

~~~java
@Transactional
public Long createOrder(String description) {
    PurchaseOrder order = new PurchaseOrder(description);
    entityManager.persist(order);
    entityManager.flush();

    publisher.publishEvent(new OrderCreated(order.getId()));
    return order.getId();
}
~~~

Listener:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
public class OrderCreatedListener {

    private final EmailGateway emailGateway;

    public OrderCreatedListener(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void notifyOrder(OrderCreated event) {
        emailGateway.sendOrderConfirmation(event.orderId());
    }
}
~~~

`publisher` and `EmailGateway` are hypothetical application-provided dependencies. `@TransactionalEventListener` binds event handling to transaction completion when an active transaction exists.

This lowers the risk of firing events on rollback, yet post-commit callbacks **do not guarantee delivery** if the process crashes right after commit. For reliable messaging, consider a **transactional outbox**: save the order record and an outbox row in the same transaction, letting a worker dispatch messages from the outbox with retries and idempotency.

### 13.2. Keys Are Not Business Statuses

Even when an order commits, you cannot assume it has been paid, ordered from suppliers, or shipped. Those milestones have their own business statuses, such as `CREATED`, `PAID`, and `SHIPPED`. An ID merely provides an exact reference to the order.

## 14. Testing the Difference Between Key Allocation and Commit

### 14.1. Tests Using Rollback

In Spring Test, a test annotated with `@Transactional` typically rolls back after finishing:

~~~java
@SpringBootTest
@Transactional
class PurchaseOrderRepositoryTest {

    @Autowired
    private EntityManager entityManager;

    @Test
    void idCanExistBeforeRollback() {
        PurchaseOrder order = new PurchaseOrder("Created in test");

        entityManager.persist(order);
        entityManager.flush();

        assertNotNull(order.getId());
        // Test may still roll back the transaction upon completion.
    }
}
~~~

`assertNotNull(order.getId())` only proves a key was generated. It **does not verify the row survives after commit**, because default rollback tests never commit successfully.

To write a commit integration test, structure a separate transaction that genuinely commits, then open a new transaction or persistence context to read the record back. A test that only checks logged SQL also does not prove commit.

### 14.2. Rollback Test with Resource-Local JPA

~~~java
Long attemptedId;

EntityManager writer = emf.createEntityManager();
EntityTransaction tx = writer.getTransaction();

try {
    tx.begin();

    PurchaseOrder order = new PurchaseOrder("Test rollback");
    writer.persist(order);
    writer.flush();

    attemptedId = order.getId();
    tx.rollback();
} finally {
    if (tx.isActive()) {
        tx.rollback();
    }
    writer.close();
}

EntityManager reader = emf.createEntityManager();

try {
    PurchaseOrder found =
        reader.find(PurchaseOrder.class, attemptedId);

    // In an isolated test DB, when the ID has not been reused:
    assert found == null;
} finally {
    reader.close();
}
~~~

Use a fresh persistence context to avoid reading a managed object from the previous transaction's first-level cache. Test conditions must be isolated without concurrent activity reusing IDs. Do not infer sequence increment rules solely from inspecting the persisted row.

### 14.3. Milestones to Observe When Testing

- ID before `persist`, after `persist`, and after `flush`.
- Emitted SQL: `SELECT nextval`, `INSERT`, `COMMIT`, or `ROLLBACK`.
- Record presence when queried from a fresh transaction.
- Behavior of UNIQUE/FK constraints during flush vs. commit.
- Differences between in-memory test databases and real PostgreSQL/MySQL/SQL Server/Oracle providers and drivers.

Never assume all results observed on an in-memory test database fully represent your production database.

## 15. Quick Diagnostic Table

| Observation | What Might Be Happening | How to Interpret |
|---|---|---|
| `id != null` right after `persist` | Provider allocated number/UUID | SQL and commit status unknown |
| `id != null` after `flush` | Write SQL synchronized | Commit success unknown |
| `INSERT` appears in SQL logs | SQL was emitted | Rollback vs. commit unknown |
| `find` in same context returns entity | First-level cache or same-transaction data | Does not prove committed data |
| Other transaction does not see row | Uncommitted, isolation, or snapshot | Check transaction boundaries |
| IDs jump without matching rows | Sequence/identity allocated numbers to rolled-back/failed transactions | Do not assume records were deleted |
| `saveAndFlush` returns ID | JPA synchronized | Enclosing transaction may still roll back |
| Commit fails with constraint error | Transaction did not confirm | Handle exception and roll back per transaction manager |
| Commit fails with network error | DB outcome may be uncertain | Verify via business key/idempotency |
| Callback/email runs before commit | Side effects can happen despite rollback | Move to post-commit or use outbox |

## 16. Practical Exercises

### Exercise 1: SEQUENCE and Rollback

Suppose a transaction allocates `id = 55` from a sequence, executes `INSERT` successfully, and then rolls back.

**Questions:** Can ID 55 remain on the Java object? Is the table guaranteed to hold a committed row 55? Must the sequence return 55 on the next call?

**Answers:** The Java object can still hold 55. The row inserted by the rolled-back transaction is not a committed record. With sequences like PostgreSQL's, consumed values are typically not returned, leaving a gap.

### Exercise 2: IDENTITY and Flush

~~~java
tx.begin();
em.persist(order);
em.flush();

Long id = order.getId(); // 81
tx.rollback();
~~~

**Question:** Can you return HTTP `201 Created` reporting "order 81 saved successfully"?

**Answer:** No. `id = 81` and flush do not prove commit; in fact, the transaction rolled back.

### Exercise 3: Outer Spring Transaction

~~~java
@Transactional
public void checkout() {
    Long id = orderService.createOrder("Laptop");
    inventoryService.reserve(id); // throws RuntimeException
}
~~~

Assume `createOrder` joins the outer transaction via `REQUIRED` propagation.

**Question:** Why does `createOrder` returning an ID still not prove the order is saved?

**Answer:** The outer transaction has not committed when the child method returns the ID. When the exception rolls back the outer transaction, the order's insert in that same transaction is discarded.

### Exercise 4: Query in the Same Context

~~~java
tx.begin();
em.persist(order);
em.flush();

PurchaseOrder same =
    em.find(PurchaseOrder.class, order.getId());
~~~

**Question:** Does `same != null` mean other transactions will see the record?

**Answer:** No. The persistence context can return the entity from its first-level cache; uncommitted rows also remain subject to other transactions' isolation levels.

### Exercise 5: Retrying After Network Failure

After the application sends `COMMIT`, the connection drops. The application catches an exception without knowing whether the database committed.

**Question:** Should you immediately resubmit the entire order creation with a new ID?

**Answer:** No. If the first transaction committed, resubmitting creates a duplicate order. Use an idempotency key or unique business code to look up status and retry safely.

### Exercise 6: Skipped Key Numbers

The database stores orders with IDs 100, 102, and 105, skipping 101, 103, and 104.

**Question:** Is this proof that the missing orders were deleted?

**Answer:** No. Gaps can come from numbers allocated to rolled-back transactions, failed inserts, sequence caches, or optimizer pre-allocation. Never infer business history solely from key sequences.

## 17. Principles to Remember

~~~text
Java object created
       |
       v
ID value assigned
       |  ID may come from sequence, identity,
       |  UUID, generator table, or application code
       v
SQL INSERT executed
       |  Transaction can still roll back
       v
COMMIT returns successfully
       |
       v
Transaction changes are durably confirmed
~~~

- **`@Id` and `@GeneratedValue` define how entities are identified**, not transaction status.
- **`persist` enters a new entity into persistence**, without proving SQL ran or committed.
- **`flush` synchronizes SQL yet does not replace commit**; errors can still occur after flush.
- **Successful commit is the DB confirmation boundary**; external side effects need dedicated reliability guarantees.
- **Rollback discards records without reclaiming issued IDs**, causing normal gaps in sequences/identities.
- **SEQUENCE, IDENTITY, TABLE, UUID, and AUTO differ in key timing**, yet all obey the separation between ID and transaction.
- **Spring `saveAndFlush` can return an ID inside an unfinished transaction**; identify the outermost transaction before reporting business success.
- **Never use technical keys as strictly contiguous document numbers** or signals that payment/shipping succeeded.
- **When commit outcome is uncertain**, rely on business keys/idempotency and verification rather than blindly retrying record creation.

Cleanly separating **"issued key"** from **"committed data"** helps JPA applications handle rollbacks safely, explain key gaps accurately, design reliable write APIs, and avoid claiming success while transactions can still fail.
