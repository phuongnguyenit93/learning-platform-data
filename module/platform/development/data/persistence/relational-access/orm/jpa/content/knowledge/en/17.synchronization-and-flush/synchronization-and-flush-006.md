# Explicit Flushing for Early Error Detection in JPA

In Jakarta Persistence (JPA), applications typically modify managed entities in the **persistence context** and let the provider synchronize data to the database when needed. This approach is convenient because you do not have to write SQL `INSERT`, `UPDATE`, or `DELETE` after every change, yet it has an important consequence: **write errors can appear later than the Java line that caused the change**.

For example, we call `entityManager.persist(product)` to create a product with a duplicate SKU. The `persist` call might not send the `INSERT` yet. Only when JPA executes the SQL—typically during a `flush` or at `commit`—does the database detect the `UNIQUE` violation. If the error appears only at the end of the transaction, it becomes harder to tell which business step produced the invalid data, and subsequent operations may have to be undone as well.

**`EntityManager.flush()`** lets the application ask JPA to **explicitly synchronize pending changes** in the persistence context with the database. When a clear checkpoint is needed mid-transaction, `flush` helps surface many data, relationship, or concurrent-update errors **before executing subsequent steps**.

However:

> **`flush()` is not `commit()`; there is no guarantee that all errors will appear at flush or that data has been durably confirmed after flush.**

This lesson belongs to the **Synchronization and Flush** chapter, focusing on using explicit flushing to detect errors early, distinguishing detection timing from transaction confirmation timing, handling exceptions properly, and recognizing when manual flushing truly helps.

## 1. Why can errors arrive late?

JPA uses a **write-behind** mechanism: many modifications to managed entities are recorded in the persistence context before being translated into SQL. For example:

```java
Product product = new Product(
    "KEYBOARD-001",
    "Mechanical keyboard"
);

entityManager.persist(product);

// At this point, Product may already be managed,
// but INSERT is not guaranteed to have run yet.
```

If the database already has a product with `sku = 'KEYBOARD-001'`, creating the new record violates the unique constraint. However, if the provider has not sent the `INSERT` statement yet, the database has not had a chance to reject it.

The sequence might look like this:

```text
Transaction starts
       |
       v
new Product(...)
       |
       | persist(product)
       v
Product becomes managed
Pending INSERT in persistence context
       |
       | Further business work executes
       v
EntityManager.flush()
       |
       | SQL INSERT is executed
       v
Database checks UNIQUE
       |
       +-----> Duplicate SKU error reported at flush
       |
       +-----> If successful, transaction is still uncommitted
```

Not all identity strategies and providers defer INSERT in the same way. For example, `GenerationType.IDENTITY` may need to send INSERT early to retrieve the ID. So view the diagram as **one possible sequence**, not a promise that "every `persist` waits until flush to run SQL".

### 1.1. What does the persistence context do before flush?

The persistence context manages entity instances and their associated state:

- New entities via `persist` may be awaiting INSERT.
- Managed entities with modified fields may be awaiting UPDATE.
- Managed entities passed to `remove` may be awaiting DELETE.
- A relationship change may require updating a foreign key or INSERT/DELETE in a join table.
- The provider may track changes via snapshots, dirty tracking, collection tracking, or internal mechanisms.

At `flush`, the provider processes state needing synchronization with the database in an order compatible with constraints and mappings. This is **not** a promise that every setter turns into one SQL statement, nor a guarantee that SQL order matches Java line order.

### 1.2. Why is early detection useful?

When a workflow has multiple steps:

```text
1. Create registration record
2. Attach course relationships
3. Save registration line items
4. Prepare response payload
5. Commit
```

If the data in steps 1–3 violates a constraint, a `flush` after completing the data-creation steps can surface the error early before step 4 or other expensive computations execute.

Yet early detection only provides a **synchronization checkpoint**; it does not replace input validation, proper database constraint design, or sound transaction management.

## 2. Flush, commit, rollback: three distinct operations

| Operation | Primary meaning | Expected outcome |
|---|---|---|
| `persist(entity)` | Moves a new entity into managed lifecycle | JPA manages entity; SQL may not have run yet |
| Modify managed entity field | Changes persistent state | Provider may dirty-check at flush |
| `flush()` | Synchronizes pending changes with DB inside transaction | SQL may run; errors may surface early |
| `commit()` | Confirms transaction | Data is committed by DB if successful |
| `rollback()` | Cancels transaction | Changes belonging to the transaction are not confirmed |

Illustrative timeline:

```text
Time            Application                Database / transaction
------------------------------------------------------------------
T0              begin                      Transaction open
T1              persist(product)           May have no INSERT yet
T2              product.changePrice(...)   Has pending change
T3              flush()                    Executes necessary SQL
T4              queries / other checks     Transaction still open
T5              commit()                   Confirms transaction
```

If `flush` succeeds at T3, **T5 can still fail**. For instance, another transaction can cause a conflict, a deferred constraint can be checked at commit, a connection failure can occur, or the database may fail to confirm the transaction.

Conversely, without calling explicit flush, the provider can still auto-flush at commit or before certain queries. Explicit flush merely creates a **clear checkpoint** in code.

### 2.1. Does a successful flush mean other transactions see the data?

Not necessarily. After flush, SQL statements may have executed, but they remain inside an **uncommitted transaction**. Whether other transactions see them depends on isolation and the DBMS; by default, uncommitted data should be treated as **not durably published**.

Do not use flush to declare "data is ready for all consumers".

### 2.2. Flush does not open a transaction on its own

`EntityManager.flush()` is intended for contexts with an appropriate transaction or that have joined a transaction. Without a valid/joined transaction as required, the provider can throw `TransactionRequiredException`.

In resource-local JPA, begin with `EntityTransaction.begin()`. In JTA or Spring, transactions are managed by the container/framework and the `EntityManager` must properly join that transaction.

## 3. Practical example: saving a product with a unique SKU

Suppose the `product` table enforces a unique SKU:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uq_product_sku UNIQUE (sku)
);
```

This is conceptual DDL; exact key generation and column types depend on the database. It is the **actual constraint in the database** that guarantees uniqueness across concurrent transactions, not just the JPA annotation.

### 3.1. Product Entity

```java
package com.example.catalog.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(
        name = "sku",
        nullable = false,
        unique = true,
        length = 64
    )
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() {
    }

    public Product(String sku, String name, BigDecimal price) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Invalid product name");
        }
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "newPrice");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        this.price = newPrice;
    }
}
```

`GenerationType.SEQUENCE` here illustrates the case where the provider can allocate an ID without needing an immediate INSERT on product. If the database does not support sequences or lacks an appropriate sequence mapping, switch to an ID strategy supported by the system.

### 3.2. Persistence code with explicit flush

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

import java.math.BigDecimal;

public final class ProductRegistrationService {

    private final EntityManagerFactory emf;

    public ProductRegistrationService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long create(String sku, String name, BigDecimal price) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Product product = new Product(sku, name, price);
                em.persist(product);

                // Deliberate synchronization checkpoint:
                // appropriate pending INSERT/UPDATE/DELETEs
                // are sent down to the database.
                em.flush();

                Long id = product.getId();

                // Only after this is the transaction confirmed.
                tx.commit();
                return id;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

If the SKU is a duplicate, an exception can appear at `em.flush()` instead of waiting until `tx.commit()`. This places the failure close to the business step that created the Product.

**Note:** An exception at flush usually causes the transaction to fail or be marked rollback-only per JPA/provider rules. Do not catch it and keep using that transaction to write other data as if nothing happened.

### 3.3. Is it mandatory to flush every time a Product is created?

No. If a service only performs a single `persist` and immediately commits, calling flush before commit usually adds little benefit. The provider will synchronize pending changes at commit.

Explicit flush is worth considering when **after the write operation there are further steps depending on the write outcome, or when errors must be identified before proceeding**.

## 4. UNIQUE errors: detecting duplicate data early

### 4.1. Case without explicit flush

```java
tx.begin();

Product product = new Product(
    "MOUSE-001",
    "Wireless Mouse",
    new BigDecimal("250000")
);

em.persist(product);

// Other work, potentially very expensive.
prepareLargeReport();

tx.commit(); // UNIQUE violation may only surface here.
```

If the SKU already exists, the error may surface after the report has already finished computing. The `prepareLargeReport()` work is wasted because the entire transaction rolls back.

### 4.2. Placing flush before subsequent work

```java
tx.begin();

Product product = new Product(
    "MOUSE-001",
    "Wireless Mouse",
    new BigDecimal("250000")
);

em.persist(product);
em.flush(); // Opportunity to catch UNIQUE conflict here.

prepareLargeReport();

tx.commit();
```

When the database checks the UNIQUE constraint immediately while processing INSERT, `flush` helps detect the error before `prepareLargeReport()`. This is useful when the report is CPU-intensive or performs calculations meaningful only if the new Product is accepted.

However, do not treat flush as a **permanent lock/reservation** for the SKU. The transaction is still uncommitted and can fail in another step.

### 4.3. Existence pre-checks still have race conditions

```java
boolean exists = !em.createQuery(
    "select p.id from Product p where p.sku = :sku",
    Long.class
)
.setParameter("sku", sku)
.setMaxResults(1)
.getResultList()
.isEmpty();

if (exists) {
    throw new IllegalArgumentException("SKU already exists");
}

em.persist(new Product(sku, name, price));
em.flush();
```

A pre-check query helps return a clear message when data already exists. However, two concurrent transactions can both see that the SKU does not exist yet. Only a **database UNIQUE constraint** protects uniqueness upon commit under the appropriate isolation level and concurrency handling.

Diagram:

```text
Transaction A                   Transaction B
----------------------------    ----------------------------
SELECT SKU -> not found         SELECT SKU -> not found
persist(Product A)              persist(Product B)
flush -> INSERT                 flush -> INSERT or wait
commit                          conflict at flush/commit
```

When the conflict occurs depends on locking, indexes, isolation, and constraints. One transaction may block waiting for the other before learning of the conflict.

**Do not rely on a successful flush as absolute proof that commit will not violate uniqueness.**

## 5. NOT NULL errors: flush helps check required columns

Suppose column `product.name` is `NOT NULL`. In the entity:

```java
@Column(nullable = false)
private String name;
```

If a service creates a Product missing a name using a constructor or setter without validation:

```java
Product product = ...; // name is null.
em.persist(product);
em.flush();
```

One of the following can happen:

- Bean Validation or provider checks detect the error before SQL executes.
- The provider emits SQL and the database rejects the INSERT due to `NOT NULL`.
- An exception appears at flush/commit depending on synchronization and configuration.

Do not state that **all `NOT NULL` violations appear only at flush**. In our `Product` example, validation already runs in the constructor, so missing-name input is blocked **even before persist**.

A multi-layered validation design:

1. Validate the request before creating entities.
2. Constructor/domain methods protect invariants.
3. Bean Validation if integrated in the project.
4. JPA mappings describe constraints.
5. Database `NOT NULL` protects data as the final safeguard.
6. Intentional flush if write errors must surface before the next business step.

## 6. FOREIGN KEY errors: invalid associated entity

Consider an order referencing a customer:

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Customer customer) {
        this.customer = java.util.Objects.requireNonNull(customer);
    }
}
```

The database has `purchase_order.customer_id` with an FK to `customer.id`.

### 6.1. Referencing a nonexistent ID with getReference

```java
Customer customerRef =
    em.getReference(Customer.class, customerId);

PurchaseOrder order = new PurchaseOrder(customerRef);

em.persist(order);
em.flush();
```

`getReference` can return a reference without running a SELECT to verify the Customer row immediately. If the ID does not exist and the provider uses that FK in the INSERT, the database rejects it due to the foreign key constraint. Some providers may detect it earlier if the reference is accessed.

**The flush checkpoint lets errors surface earlier than commit**, though it does not replace existence or authorization checks when required by business logic.

### 6.2. Relationship to an unpersisted transient entity

```java
Customer transientCustomer = new Customer(...);

PurchaseOrder order = new PurchaseOrder(transientCustomer);

em.persist(order);
// Customer not persisted yet and no appropriate cascade.
em.flush();
```

The provider may detect the reference to a transient entity, or the database may reject the FK. The error can also appear before flush if the provider checks the graph early.

To create both Customer and Order, either:

- Persist Customer then persist Order inside the transaction.
- Or use cascade PERSIST appropriately for the business lifecycle and mapping.
- Synchronize the owning side of the association; in this example `PurchaseOrder.customer` holds the FK.

**Do not blindly add cascades** to reference-catalog or independent entities just to avoid errors. For example, shared Product/Role entities used by many records usually should not be newly created automatically when persisting an Order.

## 7. Optimistic locking: detecting conflicts at flush

Flush does not only check INSERTs. It can also synchronize **UPDATE**s and detect concurrent update conflicts with `@Version`.

Entity:

```java
@Entity
public class Account {

    @Id
    private Long id;

    @Version
    private long version;

    @Column(nullable = false)
    private String displayName;

    protected Account() {
    }

    public void rename(String name) {
        this.displayName = name;
    }
}
```

Suppose two transactions read concurrently:

```text
Account id=10, version=4

Transaction A                       Transaction B
-------------------------------     -------------------------------
Loads Account#10, version=4         Loads Account#10, version=4
rename("A")                         rename("B")
flush/commit -> version=5           flush -> UPDATE with version=4
                                    may receive OptimisticLockException
```

Conceptual SQL:

```sql
UPDATE account
SET display_name = ?,
    version = 5
WHERE id = 10
  AND version = 4;
```

If no row still has version 4, the provider detects the conflict via the updated row count or corresponding mechanism.

### 7.1. Does `OptimisticLockException` always occur at flush?

No. The check can occur at flush, when calling lock, or at commit, depending on the provider and scenario. In addition, bulk JPQL/SQL updates do not share the same automatic entity-level optimistic locking semantics.

Flush helps when you want **to ask the provider to attempt synchronizing the managed version early**, though it does not guarantee every conflict surfaces before commit.

### 7.2. Do not modify an entity and call refresh to "auto-resolve conflicts"

```java
account.rename("New name");
em.refresh(account);
```

`refresh` can overwrite unflushed local changes. It is not a safe conflict-resolution method for all business cases.

When an optimistic locking failure occurs, you generally must roll back the transaction and start over from a fresh context, or inform the user that the data was modified by someone else.

## 8. Column length, data type, and other constraint errors

Besides `UNIQUE`, `NOT NULL`, and FK, SQL at flush can raise errors from:

- Exceeding `VARCHAR` length if the DB rejects rather than truncates strings.
- Exceeding `DECIMAL` precision/scale.
- Violating a `CHECK` constraint, e.g., `price >= 0`.
- Violating `PRIMARY KEY`.
- Violating constraints on many-to-many join tables.
- Database triggers rejecting the operation.
- Deadlocks, lock timeouts, or concurrency/driver issues.
- Conversion, mapping, or Bean Validation errors while preparing synchronization.

Example:

```sql
ALTER TABLE product
ADD CONSTRAINT ck_product_price
CHECK (price >= 0);
```

If code allows a negative price despite validation, the database can catch it when `UPDATE/INSERT` runs. However, SQL dialects, triggers, constraint timing, and statement order can affect when the exception occurs.

**Flush is not a "full database validator"**. It primarily asks the provider to synchronize pending changes in the current persistence context.

## 9. Errors not guaranteed to be detected at flush

This is the most important limitation when using flush as a "validation point".

### 9.1. Deferred constraints

Some databases allow **deferrable constraints** that are checked at the **end of the transaction**. In that case, SQL INSERT at flush can succeed, yet commit reports the error.

Conceptual example on a supporting database:

```sql
CONSTRAINT uq_some_value
UNIQUE (some_value)
DEFERRABLE INITIALLY DEFERRED
```

With deferred constraints, **a successful flush does not prove UNIQUE/FK will ultimately pass at commit**.

### 9.2. Late-arriving transaction conflicts

Another transaction may modify or commit related data after a flush finishes, depending on isolation and constraint types. Deadlocks, serialization failures, or optimistic conflicts on another operation can still arise at a later flush or at commit.

### 9.3. Connection or commit failures

Even if all current SQL succeeds, the database or network can fail at commit time. Flush cannot guarantee a clear path to a future successful commit.

### 9.4. Changes occurring after flush

```java
em.persist(productA);
em.flush(); // OK.

// After flush, new changes still happen:
em.persist(productB);

// Product B can fail at a later flush or at commit.
tx.commit();
```

A flush only synchronizes **state needing synchronization at that point**. It does not validate changes that have not been made yet.

### 9.5. Business invariants not enforced by the DB

A rule like "each customer may have at most three open orders" may not be expressible as a simple constraint. Flush does not verify such logic automatically if the application has not implemented validation and transaction/concurrency controls.

**In short:** flush provides an opportunity to catch a large class of synchronization errors early, but it does not replace commit, business validation, or proper constraints.

## 10. Flush synchronizes all pending changes, not just the last modified entity

A common misconception:

```java
em.persist(productA);
em.persist(productB);
em.flush();
```

`flush` takes no entity parameter; it requests synchronization of the **persistence context** with the database, not just Product B. Thus, an error at `flush` can originate from:

- Product A or Product B.
- Another managed entity modified earlier.
- An entity cascade-persisted via a relationship.
- A DELETE/UPDATE on another table.
- A pending collection/join table operation.

Diagram:

```text
Persistence context
   |
   +-- new Product A        -> pending INSERT
   +-- new Product B        -> pending INSERT
   +-- managed Account C    -> pending UPDATE
   +-- removed Order D      -> pending DELETE
   +-- association change   -> pending join table update
   |
   +------------------------------+
                                  |
                                  | em.flush()
                                  v
                    Provider executes required SQL
                                  |
                                  v
                    Errors can come from any
                    related pending operation
```

### 10.1. Placing flush at logical boundaries

If you need to separate multiple business phases, you can do:

```java
// Phase 1: create registration.
em.persist(registration);
em.flush(); // Checkpoint for registration creation phase.

// Phase 2: add detail lines.
for (RegistrationLine line : lines) {
    em.persist(line);
}
em.flush(); // Checkpoint for detail addition phase.

// Phase 3: other internal calculations.
calculateSummary();
```

However, **every flush can increase round-trips and reduce batching optimizations**. Do not flush after every item in a loop when one checkpoint after the batch suffices.

### 10.2. SQL order can differ from Java order

The provider can reorder INSERT/UPDATE/DELETE statements to satisfy FKs or optimize batching. For example, Java calls `persist(orderLine)` before `persist(order)`, yet the provider can INSERT the order first so the FK is valid.

When investigating errors, inspect actual SQL, entity mappings, and stack traces; do not assume the failing statement corresponds strictly to the closest `persist` call before flush.

## 11. Proper exception handling after a failed flush

A dangerous pattern:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    // Wrong: ignore error and continue the transaction.
}

em.persist(otherEntity);
tx.commit();
```

After a synchronization error, the transaction may already be marked rollback-only or the persistence context may no longer hold trustworthy state. Catching the exception does not make the database or provider "forget" the error that just occurred.

### 11.1. Resource-local handling

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = new Product(sku, name, price);
    em.persist(product);
    em.flush();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }
    }
    throw ex;
} finally {
    em.close();
}
```

Here:

1. Catch errors from all stages of the transaction, including flush and commit.
2. Roll back if the transaction is still active.
3. Do not attempt to keep writing in the broken context.
4. Close the EntityManager to end the unit of work.
5. Propagate the exception to a layer with enough context to handle it per business rules.

For identified constraint errors, the application layer can map to an error code such as `409 Conflict` for duplicate SKUs. Classification should rely on exception causes, database error codes, or framework error translation; **do not catch every `PersistenceException` and label them all duplicate SKU errors**.

### 11.2. Why might rollback not run as expected?

If commit has already finished or the transaction is no longer active, `tx.isActive()` may return false; if the connection suffered a severe error, rollback itself may fail. That is why the example performs conditional rollback and preserves the original exception.

Production systems typically rely on framework transaction managers and exception-handling conventions rather than hand-writing resource-local boilerplate in every service.

### 11.3. Retries must use a fresh unit of work

If the failure is a deadlock or serialization conflict and business rules allow retrying, run it in a **new transaction and persistence context** after the failed one is cleaned up. Do not repeat `flush` on the same broken context expecting the transaction to heal itself.

Retries also require attempt limits, idempotency, and protection against repeating external side effects.

## 12. Using flush inside Spring @Transactional

In Spring with Jakarta Persistence, for example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createProduct(
            String sku,
            String name,
            BigDecimal price
    ) {
        Product product = new Product(sku, name, price);
        em.persist(product);

        // Want to check SQL/DB constraints before
        // a subsequent business step:
        em.flush();

        return product.getId();
    }
}
```

With Spring's transaction interceptor, commit occurs when the framework-managed transaction finishes. Inside the method body, `em.flush()` can expose an SQL error before `return`, yet the method **does not guarantee commit completed just because flush returned**.

### 12.1. JPA EntityManager.flush vs. Spring Data saveAndFlush

In Spring Data JPA you often see:

```java
Product saved = productRepository.save(product);
productRepository.flush();
```

or:

```java
Product saved = productRepository.saveAndFlush(product);
```

`saveAndFlush` is a **Spring Data JPA API**, not a standard `EntityManager` method. It typically combines a save operation and a flush request within the same appropriate transaction.

Distinguish these points:

- `save` may use `persist` or `merge` depending on how Spring Data detects new entities.
- `flush`/`saveAndFlush` **do not commit an open transaction**.
- A single flush can synchronize other pending changes in the same persistence context.
- Flush is invoked deliberately to surface errors early, not to turn `save` into a standalone atomic SQL command.

### 12.2. Do not catch and swallow errors inside @Transactional

What not to do:

```java
@Transactional
public void createAndIgnoreDuplicate(...) {
    try {
        em.persist(product);
        em.flush();
    } catch (RuntimeException ex) {
        // Ignore, then return normally.
    }
}
```

With a persistence error that marks the transaction rollback-only, the method may return normally while the transaction manager still rolls back and throws an error upon completion. The proper pattern is letting the exception propagate to an appropriate handler layer or explicitly marking rollback and ending the transaction.

If business logic requires trying an operation and still performing another operation after failure, **do not use a broken transaction hoping to continue**. Split transaction boundaries as required, use independent transactions when appropriate, or design validation/idempotent logic—without relying on savepoints/native SQL as a default portable JPA technique.

### 12.3. Read-only transactions and flush

Some frameworks/providers adjust flush mode or dirty checking for transactions marked read-only. Do not call `persist` + `flush` inside a read-only method expecting it to write data normally.

Put write operations in writable transactions with clear rollback policies.

## 13. Jakarta EE/JTA: flush without calling commit manually

In Jakarta EE:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

public class ProductService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void createProduct(
            String sku,
            String name,
            BigDecimal price
    ) {
        Product product = new Product(sku, name, price);

        em.persist(product);
        em.flush();
    }
}
```

`@PersistenceContext` provides a container-managed EntityManager. `@Transactional` in JTA opens/coordinates the transaction.

Do not call `em.getTransaction().begin()` or `em.getTransaction().commit()` on a container-managed JTA EntityManager as in resource-local mode. Also do not manually call `em.close()` on a container-managed EntityManager.

An **unsynchronized persistence context** has its own transaction-joining rules. If the context has not joined a suitable transaction, call `joinTransaction()` per the specification before flushing; do not treat flush as a command that automatically joins a transaction.

## 14. AUTO and COMMIT: explicit flush differs from auto-flush

JPA has two primary flush modes:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

| Mode | General meaning |
|---|---|
| `AUTO` | Provider must ensure changes affecting a query are reflected per the contract; may flush before query or use another valid method |
| `COMMIT` | Emphasizes synchronization at commit; effect of unflushed changes on pre-commit queries is not fully specified portably |

### 14.1. Explicit flush still works when mode is COMMIT

```java
em.setFlushMode(FlushModeType.COMMIT);
em.persist(product);
em.flush();
```

Even when flush mode is COMMIT, calling `em.flush()` explicitly still requests synchronization of pending changes at that moment.

Flush mode adjusts **automatic synchronization timing**; it does not turn `flush()` into a no-op by default.

### 14.2. A query can surface an error before explicit flush

```java
em.persist(product);

long count = em.createQuery(
    "select count(p) from Product p",
    Long.class
).getSingleResult();

em.flush();
```

With `AUTO`, the provider may flush before the query to ensure accurate results. Thus, a UNIQUE error can appear at `getSingleResult()` **before execution reaches `em.flush()`**.

This does not contradict explicit flushing; it shows the provider can auto-synchronize to satisfy query semantics.

### 14.3. Do not use FlushMode.COMMIT to "dodge errors"

Switching from AUTO to COMMIT does not make invalid data valid. The error simply appears at a different time, usually near commit. If you need to catch errors at a specific checkpoint, use explicit flush with an appropriate transaction; do not change flush mode to mask a problem.

## 15. Why shouldn't you flush on every loop iteration?

An anti-pattern:

```java
for (ProductInput input : inputs) {
    Product product = toProduct(input);
    em.persist(product);
    em.flush(); // Flush after every row.
}
```

Each flush can:

- Trigger dirty checking/collection synchronization.
- Force the provider to send SQL early, limiting batching.
- Increase round-trips to the database.
- Hold locks longer during a long transaction.
- Cause the program to abort mid-way on a constraint that could have been processed per batch.

### 15.1. Flushing in batches

```java
int batchSize = 100;

for (int i = 1; i <= inputs.size(); i++) {
    Product product = toProduct(inputs.get(i - 1));
    em.persist(product);

    if (i % batchSize == 0) {
        em.flush(); // Checkpoint for the batch.
        em.clear(); // Detach entities to control memory.
    }
}

em.flush();
em.clear();
```

This approach reduces persistence context size, but note:

- `clear()` detaches all managed entities, not just the new Products.
- If unflushed entities remain, `clear` can discard pending changes.
- A single transaction can still span multiple batches; flush does not commit each batch.
- If you need to know the exact failing row, you may have to log batch IDs/SKUs or run a dedicated verification workflow after rollback.
- With IDENTITY, the provider may send single-row INSERTs early, so batching efficiency differs from SEQUENCE.
- Splitting transactions per batch is a separate decision that can lead to partial commits.

Do not pick a batch size mechanically; measure flush latency, SQL counts, memory, and application constraints.

## 16. Flush can detect errors in DELETE and relationships

`persist` is not the only operation needing early checks. Suppose a `Category` is still referenced by many Products via an FK. A service calls:

```java
Category category = em.find(Category.class, categoryId);
em.remove(category);
em.flush();
```

If the database has a foreign key preventing deletion of a referenced Category, `DELETE` can fail at flush. Instead of learning about the failure only at commit, the service can classify it as "cannot delete a category in use".

Similarly:

- Adding a many-to-many link can INSERT a join row violating a unique key.
- Changing an FK to a nonexistent entity can violate a foreign key.
- Deleting a parent entity before handling child entities can hit a constraint.
- Deleting/modifying a collection with orphan removal or cascade can emit unexpected extra SQL.

**Flush does not fix association ownership.** If a bidirectional relationship modifies only the inverse collection without updating the owning side, the expected FK SQL may not run. Flush cannot turn an invalid object graph into a valid one. Helper methods must synchronize both sides and mappings must be accurate.

## 17. Flushing before using new data in the same transaction

Sometimes a subsequent step uses SQL/native queries, stored procedures, or JDBC operations that need to see rows just created in the **same transaction**.

Example:

```java
em.persist(product);

em.flush();

// After this point, with the same transaction and matching connection,
// related SQL can see the synchronized changes.
runNativeProcedureDependingOnProduct();
```

Distinguish carefully:

- JPQL under `FlushModeType.AUTO` has rules guaranteeing relevant results; not every query needs an explicit flush.
- Native SQL, direct JDBC, or stored procedures may require checking exact transaction/connection integration.
- If a stored procedure runs in **another transaction**, an uncommitted flush does not guarantee that transaction sees the row.
- Flush does not guarantee external side effects roll back.

Therefore, only place explicit flushes before procedures once you know whether they share **the same transaction or another transaction**, and whether the provider auto-flushes appropriately.

## 18. Flushing to catch errors early before non-rollbackable steps is still insufficient

An error-prone scenario:

```java
em.persist(product);
em.flush(); // Throws no error.

paymentGateway.chargeCustomer(...);

tx.commit(); // Can still fail.
```

Even though flush succeeded, **commit can still roll back**. Yet money charged through a payment gateway usually cannot be automatically rolled back by a DB transaction.

Therefore, **do not treat flush as a guarantee enabling irreversible side effects**.

Better solutions include:

- Transactional outbox for events that must be published externally.
- Post-commit transaction synchronization/events.
- Idempotency mechanisms and controlled retries.
- Sagas/compensation if the workflow spans multiple distributed steps.
- Clear payment state modeling to handle network failures or uncertain outcomes.

`flush` is useful for **early SQL errors**, not as a distributed transaction mechanism.

### 18.1. @PostPersist is not after-commit either

The `@PostPersist` callback can fire after an INSERT during persist/flush, which does not mean the transaction has committed. Do not send success emails/notifications from this callback.

## 19. Bean Validation and pre-flush errors

If Jakarta Bean Validation is integrated:

```java
@NotBlank
@Column(nullable = false)
private String name;

@PositiveOrZero
@Column(nullable = false)
private BigDecimal price;
```

The application or provider can validate state before SQL executes. Thus:

```java
em.persist(product);
em.flush();
```

can throw validation exceptions in the pipeline before JDBC or immediately when executing the persistence operation.

A multi-layered model:

```text
Input validation / business rules
            |
            v
Entity constructor / domain invariants
            |
            v
Jakarta Bean Validation (if integrated)
            |
            v
JPA mapping + provider state checks
            |
            v
SQL at flush / auto-flush / commit
            |
            v
Database constraints
            |
            v
Transaction commit
```

**Do not use flush as a validation framework.** Invalid input must be rejected early by explicit rules; database constraints serve as the final safeguard for consistency and concurrency.

## 20. Flush and optimistic/pessimistic locking

### 20.1. Optimistic locking with @Version

Entities with `@Version` allow the provider to detect stale updates, typically via a version condition in UPDATE/DELETE.

Explicit flush can help execute the UPDATE early and receive `OptimisticLockException` before subsequent steps. However, conflicts can also be detected at commit or other operations. After an optimistic lock failure, rolling back and reloading in a fresh context is the standard approach.

### 20.2. Pessimistic locking

When an application calls:

```java
Product product = em.find(
    Product.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

the database/provider can acquire a lock before updating. Flush is still needed to synchronize pending changes, though it is **not a substitute lock-acquisition command**. When concurrent invariants must be protected, choose appropriate lock modes/isolation rather than just flushing early.

### 20.3. Do not treat flush as concurrency control

A successful flush does not stop another transaction from updating things in the future. Concurrency control comes from versions, locks, isolation, and constraints—not merely when SQL is sent.

## 21. Bulk JPQL/SQL and managed state

A bulk update:

```java
int changed = em.createQuery(
    """
    update Product p
    set p.price = :newPrice
    where p.sku like :prefix
    """
)
.setParameter("newPrice", new BigDecimal("100000"))
.setParameter("prefix", "PROMO-%")
.executeUpdate();
```

executes as bulk DML and **does not automatically update the state of already-loaded managed Products** the way normal entity dirty checking does.

If there were prior pending changes in the persistence context, the application must decide ordering:

```java
em.flush(); // Synchronize existing entity changes before bulk DML.

em.createQuery(...).executeUpdate();

em.clear(); // When appropriate to avoid using stale managed state.
```

However, `clear` detaches all entities, and bulk operations can have different version/cascade semantics than updating individual managed entities. Consider transaction boundaries, locks, and data volume; do not use a flush to "refresh" entities after bulk DML.

## 22. Where should flush be placed to identify error causes?

### 22.1. Place at business boundaries

If a transaction has three phases:

1. Create registration header.
2. Write detail lines.
3. Create related allocation records.

You can place a flush at a meaningful checkpoint, such as **after creating the header and detail lines**, before starting expensive allocation calculations. Such a checkpoint is easier to correlate with a group of pending changes than waiting for final commit.

### 22.2. Flush does not automatically tie an error to one entity

A single flush can include multiple INSERT/UPDATE/DELETE statements. To debug:

- Log business codes/IDs corresponding to the data batch being processed.
- Use provider SQL logging in appropriate environments.
- Inspect SQL/bind parameters where permitted; avoid exposing sensitive data.
- Log the exception's root cause, SQLState/vendor code if available.
- Check the constraint name in the database error.
- Do not guess the failing entity solely from the most recent `persist` call.

### 22.3. How to report user-friendly errors?

A Product creation workflow might want to distinguish:

- Duplicate SKU: return conflict (e.g., HTTP 409).
- Empty data: return validation error (e.g., HTTP 400).
- Nonexistent referenced FK: return business error "category not found".
- Database connection lost: return system/transient error.

Do not write a `catch (RuntimeException)` and always translate it to "SKU already exists". An exception could stem from optimistic locking, timeout, mapping, transaction issues, or other pending entities.

Frameworks like Spring may translate database exceptions into constraint/integrity types depending on provider and call path. In standard JPA, you generally must inspect the root cause rather than relying on a single common subtype across all databases.

## 23. Testing flush for early errors

### 23.1. Testing a UNIQUE violation

Suppose the database has a real unique constraint on `product.sku`. Create one Product first:

```java
// In a committed setup transaction:
persistProduct("SKU-001");
```

In another test:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    Product duplicate = new Product(
        "SKU-001",
        "Duplicate product",
        new BigDecimal("150000")
    );

    em.persist(duplicate);

    // If the UNIQUE constraint is checked immediately when
    // INSERT executes, the error can appear here.
    em.flush();

    throw new AssertionError(
        "Expected UNIQUE error during synchronization"
    );
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }

    // In a real test, distinguish AssertionError from
    // database exceptions and assert the appropriate root cause.
}
```

This snippet illustrates the idea, **not a complete test assertion**. A reliable test must classify the actual exception, use isolated setup data, roll back/clean up properly, and avoid catching `AssertionError` as if it were a database error.

### 23.2. JUnit pattern catching errors with assertThrows

In JUnit 5, if schema and provider are controlled:

```java
tx.begin();

try {
    Product duplicate = new Product(
        "SKU-001",
        "Duplicate product",
        new BigDecimal("150000")
    );

    em.persist(duplicate);

    org.junit.jupiter.api.Assertions.assertThrows(
        jakarta.persistence.PersistenceException.class,
        em::flush
    );
} finally {
    if (tx.isActive()) {
        tx.rollback();
    }
}
```

This pattern assumes the provider wraps constraint errors in `PersistenceException` at flush. In some configurations the exception may be a provider-specific subtype, INSERT may run early at `persist` with IDENTITY, or the constraint may be deferred until commit. Therefore, **choose a setup with an appropriate ID strategy and constraint timing**; do not apply the exact same expectation across every DB/provider without adjustment.

### 23.3. Testing rollback after a successful flush

Another test verifying flush does not commit:

```java
tx.begin();

Product product = new Product(
    "SKU-TEMP",
    "Temporary product",
    new BigDecimal("10000")
);

em.persist(product);
em.flush();
Long id = product.getId();

tx.rollback();

// Open a new context to verify the row was not committed.
EntityManager verifyEm = emf.createEntityManager();
try {
    Product found = verifyEm.find(Product.class, id);
    // If no prior data existed with the same ID,
    // expect found == null.
} finally {
    verifyEm.close();
}
```

This assumes the row was only created by the rolled-back transaction. Tests should use unique data and not rely on hardcoded IDs.

### 23.4. Testing in Spring with @Transactional

Many Spring `@Transactional` tests roll back by default after the test. Thus, a test that only calls `repository.save` without flushing may **fail to surface constraint violations** the way a committing production transaction would.

If the goal is testing early SQL errors:

```java
repository.save(product);
repository.flush();
```

However, if a constraint is deferred until commit, flushing in the test still will not detect it. When testing commit-time failures, design a test transaction that genuinely commits with proper cleanup instead of relying solely on default test rollback.

### 23.5. When should SQL be logged?

With Hibernate, enable SQL logging at an appropriate level and inspect prepared statement statistics; with EclipseLink, use version-appropriate logging/diagnostics. Do not equate one `em.flush()` call with one SQL statement.

When logging bind parameters containing emails, addresses, tokens, or sensitive data, mask or restrict logging environments per security policy.

## 24. Common misconceptions

### 24.1. "Calling flush commits immediately"

**False.** Flush synchronizes state within the transaction; commit confirms changes.

### 24.2. "A successful flush means commit is guaranteed to succeed"

**False.** Deferred constraints, new conflicts, connection errors, or post-flush changes can still cause commit to fail.

### 24.3. "Persist always waits until flush to INSERT"

**False.** IDENTITY or provider behavior may need early SQL; `persist` can emit INSERT before explicit flush.

### 24.4. "All database errors appear at flush"

**False.** Some appear before SQL (validation/provider), some wait for commit (deferred constraints, transaction conflicts), and some arise after flush.

### 24.5. "Flush only synchronizes the entity just persisted"

**False.** Flush synchronizes relevant pending changes of the **entire persistence context**, including UPDATE, DELETE, cascades, and join tables.

### 24.6. "Flush a single entity with em.flush(entity)"

**False.** Standard JPA has `EntityManager.flush()` with no entity parameter; there is no standard `flush(entity)` API.

### 24.7. "Catch PersistenceException and continue the transaction"

**Dangerous.** The transaction may be rollback-only and the context untrustworthy. Roll back and end the unit of work.

### 24.8. "Flush replaces input validation"

**False.** Constructors, Bean Validation, and business validation remain necessary. Database constraints are the final safeguard.

### 24.9. "Flush guarantees outbound payment emails are safe to send"

**False.** External side effects do not roll back with the DB; use after-commit/outbox/idempotency.

### 24.10. "Changing FlushMode to COMMIT makes explicit flush a no-op"

**False.** Explicit `em.flush()` still requests synchronization at that checkpoint within an appropriate transaction.

### 24.11. "Using AUTO means no error can happen before explicit flush"

**False.** Queries or the provider can auto-flush to satisfy query semantics before reaching the explicit flush line.

### 24.12. "Flushing after every persist is always optimal"

**False.** Over-flushing can reduce batching and increase round-trips/processing overhead.

### 24.13. "With a unique check before persist, no DB constraint is needed"

**False.** Two transactions can both pass the pre-check. A DB unique constraint is still necessary.

### 24.14. "Flush fixes bidirectional relationship mistakes"

**False.** Flush cannot fix a neglected owning side. Update the graph and FK owner properly.

### 24.15. "Reading back with the same EntityManager after flush proves commit"

**False.** `find` can return a managed instance from the context without hitting the database and without proving commit.

### 24.16. "@PostPersist indicates the DB transaction committed"

**False.** The callback can be invoked during flush prior to commit.

### 24.17. "Flush can replace @Version or locks"

**False.** Flush is synchronization; concurrency control requires appropriate versions, locks, isolation, and constraints.

### 24.18. "Clear should always be called right after flush"

**Not always true.** `clear()` detaches all managed entities, which can cause subsequent code to modify detached objects without saving. Only clear when the lifecycle/batch design accounts for it.

### 24.19. "An error at flush definitely came from the nearest persist line"

**False.** It can come from any related pending change in the context.

### 24.20. "If flush fails, just call flush again"

**False.** The transaction/context may be broken. Handle rollback and use a new transaction/context when retrying per policy.

## 25. When should and shouldn't you flush explicitly?

| Situation | Consider explicit flush? | Reason |
|---|---|---|
| Saving an entity and committing immediately | Usually unnecessary | Commit already acts as a synchronization point |
| Need to detect UNIQUE/FK early before heavy computation | Yes | SQL errors can surface before expensive work |
| Need to catch optimistic lock conflicts before next step | Yes, though not guaranteed to catch all | UPDATE can check version at flush |
| Need to run native SQL/stored procedure depending on new data in same tx | Possibly | Need to synchronize pending entity state before specialized query |
| Importing thousands of records | Flush in appropriate batches | Controls memory and error checkpoints |
| After every field setter | No | Adds overhead with no clear benefit |
| After every persist in a loop | Usually no | Reduces batching efficiency |
| Before sending emails/charging payments to "guarantee success" | Insufficient | Flush does not commit |
| Replacing Bean Validation | No | Not a business validation layer |
| Clearing managed state | No | That is detach/clear |
| Allowing another transaction to read new rows | Insufficient | Requires commit/isolation consideration |
| Turning a rollback-only transaction valid | No | Must roll back and start a new unit of work |

A pragmatic rule:

> **Only add `flush()` where you have a clear reason to need synchronized data or to surface SQL errors before an important step.** Without such a reason, let the provider flush at natural boundaries.

## 26. Practice exercises

### Exercise 1: Distinguishing flush and commit

```java
tx.begin();
em.persist(new Product("SKU-A", "A", price));
em.flush();
tx.rollback();
```

**Question:** Is Product committed?

**Hint:** No. Flush only synchronizes SQL in the transaction; rollback cancels changes.

### Exercise 2: Early UNIQUE detection

A service creates a Product with a duplicate SKU and then runs a large report calculation before commit.

**Question:** Where should flush be placed to avoid wasted work when the constraint is checked at INSERT?

**Hint:** After persisting Product and before the report, inside an appropriate transaction; still handle commit failures.

### Exercise 3: IDENTITY and INSERT

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

**Question:** Can you assume a UNIQUE error only appears at `em.flush()`?

**Hint:** No. With IDENTITY, the provider may INSERT early at `persist` to obtain the ID.

### Exercise 4: SQL from multiple entities

```java
em.persist(productA);
em.persist(productB);
account.rename("New");
em.flush();
```

**Question:** If flush throws an error, can we conclude Product B is invalid?

**Hint:** No. Flush synchronizes pending changes; the error could originate from Product A, B, or Account.

### Exercise 5: Deferred constraint

The database configures UNIQUE to be checked at commit. `flush` succeeds.

**Question:** Can we announce the transaction is guaranteed to succeed?

**Hint:** Not yet. Commit can still report a constraint violation.

### Exercise 6: Error handling at flush

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    em.persist(other);
}
```

**Question:** Why is this dangerous?

**Hint:** The transaction may already be rollback-only and the context untrustworthy. Roll back/end the unit of work, classify the error, and retry in a new transaction if appropriate.

### Exercise 7: Unique SKU race condition

Two transactions both query and find no SKU before persisting.

**Question:** Does explicit flush replace a UNIQUE constraint in the DB?

**Hint:** No. Flush does not solve race conditions merely by shifting SQL timing.

### Exercise 8: Optimistic locking

Two EntityManagers read the same Account version 3; A commits bumping version to 4; B modifies and calls flush.

**Question:** What error might B receive? Is it guaranteed to appear only at flush?

**Hint:** `OptimisticLockException` may appear at flush or commit depending on the provider. No single timing is guaranteed.

### Exercise 9: FlushMode.COMMIT

```java
em.setFlushMode(FlushModeType.COMMIT);
em.persist(product);
em.flush();
```

**Question:** Is explicit flush ignored?

**Hint:** No. Within an appropriate transaction, explicit flush still requests synchronization.

### Exercise 10: AUTO and JPQL

```java
em.persist(product);
long count = em.createQuery(
    "select count(p) from Product p", Long.class
).getSingleResult();
em.flush();
```

**Question:** Can an error appear before the explicit flush line?

**Hint:** Yes. The provider can auto-flush before the query under AUTO mode.

### Exercise 11: Rollback test

An integration test calls persist, flush, then rollback.

**Question:** Does testing `em.contains(product)` or `em.find` in the same context prove the row committed?

**Hint:** No. Read back in a fresh context after commit when the goal is verifying durable persistence.

### Exercise 12: Batch import

A service imports 20,000 Products and flushes on every row.

**Question:** How can this be improved?

**Hint:** Consider flushing/clearing in batches while keeping appropriate transaction boundaries, measuring SQL/memory. To commit per batch, use chunked transactions, not just flushes.

### Exercise 13: Sending notification after flush

```java
em.persist(product);
em.flush();
notificationService.sendCreated(product);
tx.commit();
```

**Question:** What risk remains?

**Hint:** Commit can still fail after the notification has already been sent. Use after-commit or an outbox.

### Exercise 14: Invalid FK

A new Order references a nonexistent Customer ID via `getReference`.

**Question:** When can the error appear?

**Hint:** When accessing the reference, when the provider executes INSERT (possibly at flush), or at commit depending on constraints/provider. Perform existence/authorization checks per business requirements.

### Exercise 15: Should you flush after every setter?

```java
product.changePrice(newPrice);
em.flush();
product.changeName(newName);
em.flush();
```

**Question:** Is there any guaranteed benefit compared to changing both properties and flushing once?

**Hint:** No default benefit. Two flushes can create extra SQL/overhead, especially when only the final state needs saving.

## 27. Key takeaways summary

- **`EntityManager.flush()` requests synchronization of pending changes in the persistence context with the database**, not just one individual entity.
- **Flush is not commit.** The transaction can still roll back after SQL has been sent.
- Explicit flush is useful when wanting **constraint/SQL errors to appear before subsequent business steps**, especially UNIQUE, NOT NULL, FK, CHECK, or optimistic locking.
- **There is no guarantee all errors appear at flush**: IDENTITY may INSERT early; deferred constraints, conflicts, or commit errors can appear late.
- **Flush errors usually leave the transaction unsafe to continue using.** Roll back/end the unit of work; do not catch and keep writing.
- **`FlushModeType.AUTO` can auto-flush before queries**; `FlushModeType.COMMIT` does not disable explicit flush.
- **Do not flush after every small operation** without need; it can reduce batching efficiency and increase round-trips.
- **Use real database constraints** to protect data under concurrency; pre-checks before persist do not replace unique keys.
- **Do not treat flush as an "early commit" before emails, payments, or external events.** Use after-commit, outbox, or corresponding distributed mechanisms.
- **Tests must distinguish managed state, flushed SQL, and committed transactions**; read back with a new context after commit to confirm durable data.

**Conclusion:** Performing **explicit flushing for early error detection** is a technique for placing an **intentional synchronization checkpoint** between JPA business steps. Used properly, `em.flush()` surfaces constraint violations and optimistic locking conflicts before a service proceeds to subsequent steps, clarifying debugging and transaction handling. However, **flush does not replace transactions, does not guarantee commit, and does not replace business validation or database constraints**. Place flush at the right verification boundary, handle exceptions via rollback, and let commit decide the final outcome of write operations.
