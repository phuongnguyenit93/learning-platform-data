# Controlling Local Transactions with EntityTransaction in JPA

In an application using **Jakarta Persistence (JPA)**, multiple data changes must be executed as **a single unit of work**: either all are accepted, or no changes are committed. For example, when transferring 5 items from warehouse A to warehouse B, the system must decrease stock in A **and** increase stock in B. If only one of the two changes is saved, inventory data will be wrong.

JPA provides the **`EntityTransaction`** interface for applications to directly control **resource-local** transactions through `EntityManager`. Its core methods are `begin()`, `commit()`, `rollback()`, `isActive()`, `setRollbackOnly()`, and `getRollbackOnly()`.

```java
EntityTransaction tx = entityManager.getTransaction();

tx.begin();
try {
    // Work with managed entities.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This is the foundational structure, but to use it properly in real applications you need to understand **which transactions are resource-local**, **what roles EntityManager and the persistence context play**, **when SQL actually runs**, **how commit/rollback behave**, and **what happens when errors or competing transactions occur**.

> **Key takeaway:** `EntityTransaction` is a **transaction management** API, not an API for saving a single entity. `persist()`, dirty checking, `merge()`, and `remove()` determine the changes to make; `begin()`, `commit()`, and `rollback()` define the **atomic commit boundary** for those changes.

## 1. What Is a Local Transaction?

A **transaction** is a set of data operations executed within a unified boundary. For relational databases, the four ACID properties are commonly referenced:

| Property | Meaning in the Inventory Transfer Example |
| --- | --- |
| **Atomicity** | Decreasing warehouse A and increasing warehouse B must both succeed or both be discarded. |
| **Consistency** | Data constraints must be preserved, e.g., non-negative inventory quantity. |
| **Isolation** | Concurrent transactions are observed/coordinated according to the isolation level provided by the database. |
| **Durability** | Once commit is confirmed successful, changes are persisted according to the DBMS guarantees. |

A **resource-local transaction** is managed at the persistence/database resource level attached to a single `EntityManager`. In Java SE and many non-JTA applications, the application opens and ends transactions itself using `EntityTransaction`.

```text
Java Application
    |
    +-- EntityManagerFactory
              |
              +-- EntityManager
                       |
                       +-- Persistence Context
                       |
                       +-- EntityTransaction
                               |
                               +-- begin()
                               +-- commit()
                               +-- rollback()
                                         |
                                         v
                               Database Transaction
```

The word "local" here **does not mean the data resides only on the machine running Java**, nor does it mean the application has no transactions. It means **the application controls transactions tied to a single resource-local persistence context**, rather than using a distributed transaction manager such as JTA.

A normal resource-local transaction **does not guarantee atomicity across multiple independent resources**, such as two separate databases, or a database and a message broker. If a request must commit simultaneously to two resources, consider another architecture such as JTA/XA in an appropriate environment or transactional outbox/saga depending on the problem.

## 2. When Is EntityTransaction Used?

JPA distinguishes two important transaction management types:

- **`RESOURCE_LOCAL`:** the application obtains `EntityTransaction` from `EntityManager` and directly calls `begin()`, `commit()`, and `rollback()`.
- **`JTA`:** transactions are coordinated through an environment/JTA transaction manager; they are not controlled via `EntityManager.getTransaction()` as with resource-local.

In `META-INF/persistence.xml`, a persistence unit using local transactions can be declared as:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="inventory-local"
        transaction-type="RESOURCE_LOCAL">

        <class>com.example.inventory.StockBalance</class>

        <properties>
            <property
                name="jakarta.persistence.jdbc.driver"
                value="org.h2.Driver"/>
            <property
                name="jakarta.persistence.jdbc.url"
                value="jdbc:h2:mem:inventory;DB_CLOSE_DELAY=-1"/>
            <property
                name="jakarta.persistence.jdbc.user"
                value="sa"/>
            <property
                name="jakarta.persistence.jdbc.password"
                value=""/>
        </properties>
    </persistence-unit>
</persistence>
```

The configuration above illustrates a **RESOURCE_LOCAL** persistence unit using an H2 in-memory database. To run it, the application also needs the Jakarta Persistence API dependency, **a JPA provider** implementing the API (such as Hibernate ORM or EclipseLink), the H2 driver, and the corresponding database table. Automatic schema generation via provider properties can vary; do not assume this XML file creates tables automatically.

One point to keep in mind:

```java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory("inventory-local");

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
```

Here `getTransaction()` is appropriate because `EntityManager` comes from a `RESOURCE_LOCAL` persistence unit.

Conversely, with an `EntityManager` bound to a **JTA persistence context**, calling `getTransaction()` to manually `begin/commit` is inappropriate and can throw `IllegalStateException`. You must use JTA mechanisms or the transaction manager provided by the framework/container.

## 3. Distinct Roles of EntityManagerFactory, EntityManager, and EntityTransaction

The three objects have different responsibilities:

| API | Primary Responsibility | Typical Lifecycle |
| --- | --- | --- |
| `EntityManagerFactory` | Creates `EntityManager`s, manages provider configuration and shared resources. | Created once or rarely for the application; closed when the application stops. |
| `EntityManager` | Manages the persistence context, entities, and queries. | One unit of work or a clearly designed scope; always closed when no longer needed. |
| `EntityTransaction` | Controls the resource-local transaction state of its corresponding `EntityManager`. | Obtained from `EntityManager`; used to begin/commit/rollback per transaction. |

Example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

public final class Application {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("inventory-local");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                // EntityManager is used within one unit of work.
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

**`EntityManagerFactory`** is typically designed to be shared across threads, whereas **`EntityManager` and the persistence context must not be arbitrarily shared across multiple threads**. Never store a single `EntityManager` as a system-wide singleton and let multiple requests concurrently call `begin()`/`commit()` on it.

An `EntityTransaction` object is tied to the `EntityManager` that created it. Do not obtain a transaction from `emA` and expect persist/remove operations on `emB` to automatically commit in that same transaction.

## 4. Lifecycle of a Resource-Local Transaction

A typical transaction:

```text
                 EntityManager open
                         |
                         v
                    tx.begin()
                         |
                         v
                       ACTIVE
                         |
                 Entity operations
                persist / find / update
                   remove / query
                         |
             +-----------+-----------+
             |                       |
         No errors             Error / abort
             |                       |
        tx.commit()              tx.rollback()
             |                       |
             v                       v
       COMMITTED                 ROLLED BACK
             |                       |
             +-----------+-----------+
                         |
                  Close EntityManager
```

A business flow can have multiple distinct transactions, but code must avoid **calling begin when a transaction is already active**, committing when a transaction is inactive, or continuing to use a broken persistence context after rollback.

Methods:

| Method | Effect |
| --- | --- |
| `begin()` | Starts a resource-local transaction. |
| `commit()` | Synchronizes and attempts to commit transaction changes; errors may arise here. |
| `rollback()` | Discards database changes of the active transaction. |
| `isActive()` | Indicates whether the transaction is currently active. |
| `setRollbackOnly()` | Marks the active transaction as **rollback-only**, so it cannot commit successfully. |
| `getRollbackOnly()` | Checks whether the active transaction has been marked rollback-only. |

**`EntityTransaction` has no `save()`, `delete()`, or `find()` methods.** Those entity operations belong to `EntityManager`; the transaction only defines their boundary.

## 5. begin(): Starting a Transaction

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
```

After `begin()` succeeds, the resource-local transaction is in the active state. JPA changes made within that scope can be synchronized and then committed or rolled back as a single unit of work.

Checking status:

```java
EntityTransaction tx = em.getTransaction();

System.out.println(tx.isActive()); // false before begin, typically

tx.begin();

System.out.println(tx.isActive()); // true
```

If `begin()` is called when a transaction is already active, JPA may throw `IllegalStateException`. Do not assume two `begin()` calls create a **nested transaction**.

```java
tx.begin();
tx.begin(); // Does not create a valid nested transaction.
```

JPA `EntityTransaction` **does not provide a standard API for nested transactions or savepoints**. If business logic needs part of the work to be independently undoable, you must design transaction boundaries, use controlled database/JDBC capabilities, or choose another provider/framework-appropriate approach; do not call `begin()` a second time.

### 5.1. Do You Need begin() Before find()?

Some read operations can run outside a transaction under appropriate configurations. However, for a **read-then-update** flow needing a consistent decision, open the transaction before loading and modifying the entity:

```java
tx.begin();

StockBalance balance = em.find(StockBalance.class, balanceId);
balance.changeQuantity(newQuantity);

tx.commit();
```

This keeps the condition check, entity modification, and commit inside a clear transaction boundary. Do not assume that opening a transaction automatically provides the highest isolation level; lost updates, phantom reads, and locks still need to be addressed per business requirements.

## 6. commit(): Synchronizing and Committing

```java
tx.begin();

em.persist(entity);

tx.commit();
```

`commit()` requests ending the transaction by committing. Before or during commit, the provider usually synchronizes pending changes in the persistence context to the database.

Example with two managed entities:

```java
tx.begin();

StockBalance from = em.find(StockBalance.class, fromId);
StockBalance to = em.find(StockBalance.class, toId);

from.decrease(5);
to.increase(5);

tx.commit();
```

If commit succeeds, both changes are committed within the transaction. If a SQL statement fails or an optimistic locking conflict occurs, the transaction may roll back and commit throws an exception.

**Do not return "saved successfully" right after `persist()` or right after modifying a Java field.** Treat the transaction boundary and the commit result as the critical business milestone.

### 6.1. SQL May Run Before Commit

Dirty checking typically causes SQL `UPDATE` statements to appear at flush or commit, but there is no rule that SQL only runs at `commit()`:

- `GenerationType.IDENTITY` may cause the provider to `INSERT` early to obtain the primary key.
- `em.flush()` forces immediate synchronization of changes within the transaction.
- Flush mode `AUTO` may cause the provider to flush before certain queries to preserve query result semantics.
- The provider may optimize how and when SQL statements are issued depending on mappings.

The invariant to remember is: **SQL already executed inside a transaction is not necessarily committed yet.**

### 6.2. Commit Can Fail Late

Example:

```java
tx.begin();

em.persist(new StockBalance(...));

// Error might not appear at persist().
tx.commit(); // UNIQUE, FK, CHECK, locking... errors may surface here.
```

If the database rejects a constraint or the provider detects a conflict, `commit()` may throw `RollbackException` or a related persistence exception.

The application must handle errors at `begin()`, entity operations, `flush()`, and **`commit()`**, not just wrap `persist()` alone in a `try/catch`.

## 7. rollback(): Reverting Transaction Changes

```java
tx.begin();

try {
    // Perform changes.
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

`rollback()` requests discarding database changes of the **active transaction**. It is vital when:

- Business validation forbids proceeding.
- A SQL statement or constraint fails.
- An optimistic/pessimistic locking error occurs.
- Changes were already flushed but a subsequent step fails.
- The application explicitly decides not to commit the unit of work.

Inventory transfer example: if source warehouse A was decremented by 5 units in the transaction but target warehouse B could not be updated, rollback ensures the database does not reflect only half of the transfer.

### 7.1. Rollback Does Not Revert Java Objects

`rollback()` does not automatically restore every field of managed entities back to their initial state like a clean in-memory copy.

```text
Database at start of tx: A=20, B=10
Java during transaction: A=15, B=15
Flushed SQL:             A=15, B=15 (uncommitted)
rollback()
Database after rollback: A=20, B=10

Old Java objects may no longer accurately reflect DB state.
```

After rollback, JPA requires careful consideration of the usability/reliability of affected managed entities. The safe practice with an application-managed EntityManager is to **close the EntityManager of the failed unit of work**, then load fresh data in another EntityManager/transaction.

Do not continue using an object whose ID or version was generated in a rolled-back transaction as if it reliably represents a committed record.

### 7.2. Rollback After Flush Still Matters

```java
tx.begin();

from.decrease(5);
em.flush(); // SQL UPDATE may have already executed.

to.increase(5);

// A business condition fails.
tx.rollback();
```

Unless there is exceptional behavior from systems outside the transaction, uncommitted database changes in the transaction are rolled back. **Flush is not commit.**

### 7.3. Rollback Does Not Undo Side Effects Outside the Database

A JPA resource-local transaction does not automatically roll back:

- Already sent emails.
- HTTP requests sent to external systems.
- Messages sent to a broker not participating in the same transaction.
- Files written to disk.
- Payments executed by an external service.

Therefore, do not send a "transfer succeeded" notification before commit and assume `rollback()` will recall that email/message.

If reliable post-commit event publishing is needed, consider the **transactional outbox** pattern or a suitable orchestration mechanism. This is a transaction architecture problem; no `EntityTransaction` API alone solves an entire distributed system.

## 8. Exception Handling Pattern Protecting Rollback

A more complete pattern not only rolls back on business errors but also preserves information if rollback itself encounters an error.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class TransactionBoundary {
    private final EntityManagerFactory factory;

    public TransactionBoundary(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public void execute() {
        EntityManager em = factory.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                // Perform business logic in transaction.
                // E.g.: em.persist(entity), modify managed entities...

                tx.commit();
            } catch (RuntimeException originalError) {
                try {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                } catch (RuntimeException rollbackError) {
                    originalError.addSuppressed(rollbackError);
                }
                throw originalError;
            }
        } finally {
            em.close();
        }
    }
}
```

Meaning of this structure:

1. `EntityManager` is created for the unit of work and **closed in `finally`**.
2. `begin()` is placed inside the error-caught block.
3. If operations, flush, or commit throw a `RuntimeException`, the code attempts rollback **while the transaction is still active**.
4. If rollback also fails, the rollback exception is attached as a *suppressed exception* so it does not mask the first error.
5. The original exception is rethrown; outer layers are responsible for logging/handling the error type properly.

The pattern above illustrates typical runtime errors. In production systems, dedicated policies are also needed for severe infrastructure failures and closing the EntityManager; do not turn `catch (RuntimeException)` into a way to **swallow errors and return success**.

### 8.1. Why Check isActive()?

After a commit failure, the provider or transaction manager may have already ended or rolled back the transaction. Calling `rollback()` when the transaction is no longer active may throw `IllegalStateException`.

```java
if (tx.isActive()) {
    tx.rollback();
}
```

This condition avoids blindly calling rollback when the transaction has already ended. However, `isActive()` is not proof that the transaction can continue being used after a DB error; it only reports the active status at the time of inspection.

### 8.2. Do Not Proceed to Commit After a Serious Persistence Error

Some persistence exceptions can cause the transaction to be marked **rollback-only** or leave the database transaction invalid. Do not do:

```java
try {
    em.persist(entity);
} catch (PersistenceException ex) {
    // Log and ignore.
}
tx.commit(); // Should not assume commit can succeed.
```

If part of the operations has failed, the standard safe policy is to roll back **the entire unit of work**, fix the data/conditions, and retry in a new transaction when valid.

## 9. setRollbackOnly() and getRollbackOnly()

There are times when code wants to **mark a transaction as ineligible to commit** without throwing an exception immediately at the marking site.

`EntityTransaction` provides:

```java
tx.setRollbackOnly();
boolean mustRollback = tx.getRollbackOnly();
```

`setRollbackOnly()` is used when a transaction is active and the business logic determines this transaction must be discarded. Afterwards:

```java
tx.begin();

try {
    // A business condition determines the whole transaction must abort.
    tx.setRollbackOnly();

    System.out.println(tx.getRollbackOnly()); // true

    // Do not treat tx.commit() as an operation that can succeed.
    tx.rollback();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

If `commit()` is called on a transaction marked rollback-only, the transaction will not commit successfully; the provider will roll back and may throw `RollbackException`.

### 9.1. When Should setRollbackOnly Be Used?

It is useful when an inner component in the processing flow wants to signal that **the current transaction cannot commit**, while the calling layer still needs additional processing to return a business message.

However, for a simple resource-local request, code is usually clearer if it **throws a business exception** and lets the outer transaction boundary roll back:

```java
if (from.getQuantity() < amount) {
    throw new IllegalArgumentException("Not enough stock");
}
```

Only use `setRollbackOnly()` when this marking mechanism is genuinely needed. Avoid mixing branches that call `setRollbackOnly()` while continuing to process as though the transaction will succeed.

### 9.2. Status Methods Require an Active Transaction

`setRollbackOnly()` and `getRollbackOnly()` are used on an active transaction. Do not call them before `begin()` or after `commit()/rollback()` expecting valid state; JPA may throw `IllegalStateException`.

For code that needs to know whether a transaction exists, check `isActive()` first.

## 10. Practical Example: Transferring Quantity Between Two Warehouses

Consider an inventory management application. Each `StockBalance` row stores the stock of one product SKU at one warehouse.

```text
Warehouse 10: SKU-KEYBOARD quantity = 20
Warehouse 20: SKU-KEYBOARD quantity = 8

Request: transfer 5 items from warehouse 10 to warehouse 20.

Expected after transaction:
Warehouse 10: quantity = 15
Warehouse 20: quantity = 13
```

If decrementing the source warehouse succeeds without incrementing the target warehouse, the total stock across the two warehouses becomes wrong. This is a natural problem for illustrating transaction atomicity.

### 10.1. Database Schema

```sql
CREATE TABLE stock_balances (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    warehouse_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uq_stock_warehouse_sku
        UNIQUE (warehouse_id, sku),
    CONSTRAINT ck_stock_quantity
        CHECK (quantity >= 0)
);
```

The schema uses a separate `id` key while enforcing only one row per `(warehouse_id, sku)`. `@Version` on the entity helps detect multiple transactions modifying the same stock balance concurrently.

### 10.2. The StockBalance Entity

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.persistence.Version;

@Entity
@Table(
    name = "stock_balances",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_stock_warehouse_sku",
        columnNames = {"warehouse_id", "sku"}
    )
)
public class StockBalance {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "warehouse_id", nullable = false)
    private Long warehouseId;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false)
    private Integer quantity;

    @Version
    @Column(nullable = false)
    private Long version;

    protected StockBalance() {
    }

    public StockBalance(Long warehouseId, String sku, int quantity) {
        if (warehouseId == null || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid stock key");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }
        this.warehouseId = warehouseId;
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public Long getWarehouseId() {
        return warehouseId;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public Long getVersion() {
        return version;
    }

    public void decrease(int amount) {
        if (amount <= 0 || quantity < amount) {
            throw new IllegalArgumentException(
                "Invalid amount or insufficient stock"
            );
        }
        quantity -= amount;
    }

    public void increase(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }
        quantity = Math.addExact(quantity, amount);
    }
}
```

The class above is a standalone entity with a no-arg constructor for JPA, an auto-generated key, and a version. `Math.addExact` detects integer overflow instead of silently wrapping around the `Integer` limit.

### 10.3. Stock Transfer Service Using EntityTransaction

```java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.util.Objects;

public final class StockTransferService {
    private final EntityManagerFactory factory;

    public StockTransferService(EntityManagerFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void transfer(long sourceId, long targetId, int amount) {
        if (sourceId == targetId) {
            throw new IllegalArgumentException(
                "Source and target must be different"
            );
        }
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        EntityManager em = factory.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                StockBalance source =
                    em.find(StockBalance.class, sourceId);
                StockBalance target =
                    em.find(StockBalance.class, targetId);

                if (source == null || target == null) {
                    throw new IllegalArgumentException(
                        "Source or target balance not found"
                    );
                }

                if (!source.getSku().equals(target.getSku())) {
                    throw new IllegalArgumentException(
                        "Both balances must have the same SKU"
                    );
                }

                source.decrease(amount);
                target.increase(amount);

                // Both entities are managed.
                // JPA uses dirty checking on flush/commit.
                tx.commit();
            } catch (RuntimeException error) {
                try {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                } catch (RuntimeException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        } finally {
            em.close();
        }
    }
}
```

Important points in the example:

- `transfer()` creates **one EntityManager**, from which it gets **one EntityTransaction**.
- `source` and `target` are loaded in the **same transaction**, becoming two managed entities in the same persistence context.
- Business methods check conditions before commit.
- Code **does not call `persist(source)` or `persist(target)`**, because these are already existing and managed entities.
- JPA detects changes to `quantity` via dirty checking and emits SQL on flush/commit.
- If validation or SQL fails, the catch branch attempts to roll back the transaction.
- If commit succeeds, both changes belonging to the same transaction are committed.

The example omits logic to create a new `StockBalance` when the destination warehouse does not yet have the SKU; if business logic requires that, you must create the new row and handle the unique constraint and concurrency of a "find or insert" operation separately.

### 10.4. Illustrative SQL Flow

Suppose source and target both have `version = 0`:

```sql
SELECT id, warehouse_id, sku, quantity, version
FROM stock_balances WHERE id = ?;

SELECT id, warehouse_id, sku, quantity, version
FROM stock_balances WHERE id = ?;

UPDATE stock_balances
SET quantity = 15, version = 1
WHERE id = ? AND version = 0;

UPDATE stock_balances
SET quantity = 13, version = 1
WHERE id = ? AND version = 0;
```

This is illustrative SQL showing how a provider can check optimistic locking. Actual SQL order and format depend on the provider, dialect, batch settings, and entity state.

If the second UPDATE fails and the transaction rolls back, the first UPDATE is not committed either. **That is the direct benefit of placing both changes inside the same resource-local transaction.**

## 11. Seeding Initial Data and Ensuring Transactions for persist()

Example creating two stock rows:

```java
EntityManager em = factory.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        StockBalance source =
            new StockBalance(10L, "SKU-KEYBOARD", 20);

        StockBalance target =
            new StockBalance(20L, "SKU-KEYBOARD", 8);

        em.persist(source);
        em.persist(target);

        tx.commit();

        System.out.println(source.getId());
        System.out.println(target.getId());
    } catch (RuntimeException error) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw error;
    }
} finally {
    em.close();
}
```

When `em.persist(source)` is called, the new entity is placed into the persistence context. With the `IDENTITY` generator, the provider may need to perform an early `INSERT` to obtain the ID. However, **an assigned ID is not proof that the transaction has committed**.

If the transaction rolls back, the newly inserted rows are not committed. A previously allocated ID value may not be reused and may still sit on the Java object. Do not treat that ID as a sign of "durably saved".

### 11.1. New, Managed, and Detached Entities

| Scenario | Common JPA Operation | Resource-Local Transaction |
| --- | --- | --- |
| New entity | `em.persist(entity)` | Needs a proper transaction to save durably. |
| Already managed entity with modified fields | Modify fields, dirty checking | Flush/commit within the transaction. |
| Detached entity needing sync | `managed = em.merge(detached)` | Merge inside a transaction, use the returned instance. |
| Managed entity needing deletion | `em.remove(entity)` | Deletion executes via flush/commit. |
| Entity does not exist on find | `em.find(...) == null` | Decide to return error or no-op per business logic. |

`merge()` does not turn the input detached object itself into a managed one. It returns a managed instance with state copied according to JPA rules. When needing further operations, use the returned value and keep a valid transaction boundary.

## 12. flush() in EntityTransaction

`EntityTransaction` has no `flush()` method. To force synchronization of entity state with the database inside a transaction, call it on `EntityManager`:

```java
tx.begin();

StockBalance stock = em.find(StockBalance.class, stockId);
stock.decrease(3);

em.flush(); // Send pending changes to the database.

tx.commit();
```

Comparison:

| Action | Main Effect |
| --- | --- |
| `em.persist(entity)` | Makes a new entity managed, schedules insertion per JPA. |
| Modifying properties of a managed entity | Changes in Java are tracked by the provider. |
| `em.flush()` | Synchronizes pending changes of the persistence context to the database within the transaction. |
| `tx.commit()` | Requests ending the transaction and committing changes; may trigger flush. |
| `tx.rollback()` | Discards database changes of the uncommitted transaction. |

### 12.1. When Is Proactive Flush Needed?

`flush()` can be useful if:

- You want to detect constraint violations before executing subsequent steps.
- You need values computed by database triggers/generated columns after SQL.
- You need to ensure the database has received a change before running native SQL depending on it.
- You need to check certain conditions based on synchronized data.

However, flush **synchronizes all pending changes in the persistence context**, not just the single entity the snippet just edited. Therefore, calling flush too early can cause multiple SQL statements to run, holding locks and triggering errors earlier than desired.

### 12.2. FlushModeType.AUTO and COMMIT

JPA provides `FlushModeType`:

```java
em.setFlushMode(
    jakarta.persistence.FlushModeType.AUTO
);
```

- `AUTO`: the provider ensures query semantics remain consistent with pending changes; it may flush before certain queries.
- `COMMIT`: concentrates synchronization at commit time; the effect of unflushed changes on query results within a transaction has limitations per the JPA contract.

Do not use `FlushModeType.COMMIT` as a guarantee that the application will never emit SQL before commit in all situations, especially with IDENTITY or provider-specific behavior.

**No flush mode replaces the commit/rollback control of `EntityTransaction`.**

## 13. Transaction Isolation and Concurrent Data Anomalies

`EntityTransaction` provides a way to start/end a transaction, but **does not itself allow selecting all isolation levels** through a standard method like `tx.setIsolationLevel(...)`.

Common database isolation levels:

| Isolation Level | General Meaning |
| --- | --- |
| `READ UNCOMMITTED` | May allow reading uncommitted data in some DBMSs. |
| `READ COMMITTED` | Avoids dirty reads; two reads may see different data if another transaction commits. |
| `REPEATABLE READ` | Usually protects repeated reads better; exact execution depends on DBMS/MVCC. |
| `SERIALIZABLE` | Strong isolation where transactions are coordinated to produce results equivalent to serial execution; may cause lock waits or serialization failures. |

Isolation levels are configured via the database, connection pool, datasource, or corresponding provider/framework features; `EntityTransaction` does not define a fully portable per-transaction API for setting it.

### 13.1. Lost Update

Suppose two requests both read stock quantity 20 and each wants to subtract 5:

```text
Transaction A                  Transaction B
-------------                  -------------
Reads quantity=20
                               Reads quantity=20
Sets quantity=15
                               Sets quantity=15
Commit
                               Commit
```

Without proper concurrency control, the result may become 15 instead of 10. A resource-local transaction **does not automatically eliminate all lost updates**.

In `StockBalance`, `@Version` supports optimistic locking:

```java
@Version
private Long version;
```

The provider can check the old version on update. If two transactions both modify a row based on an old version, the later transaction may encounter `OptimisticLockException` or a related error at flush/commit.

### 13.2. Handling Optimistic Locking

A common strategy:

1. Roll back the conflicting transaction.
2. Close the old EntityManager.
3. Create a new EntityManager and transaction.
4. Reload the latest data under appropriate isolation.
5. Re-run **the entire business unit** if the action can be safely retried, or report the conflict to the caller.

Do not simply catch `OptimisticLockException` and call `tx.commit()` again on the failed transaction. Nor should you retry infinitely or treat a conflict as success.

### 13.3. Pessimistic Locking When Needed

JPA can request a lock when loading an entity:

```java
StockBalance source = em.find(
    StockBalance.class,
    sourceId,
    jakarta.persistence.LockModeType.PESSIMISTIC_WRITE
);
```

Inside a valid transaction, the provider requests the appropriate database lock. Depending on the DBMS and provider, `PessimisticLockException` or `LockTimeoutException` may occur if the lock cannot be acquired.

When transferring across multiple rows, consistent lock acquisition ordering can help reduce some deadlocks. However, pessimistic locking increases contention and wait times; use it only when consistency requirements and workload patterns truly require it.

### 13.4. Version Does Not Protect Every Cross-Row Invariant

`@Version` on `StockBalance` helps detect edits to **the same row**. However, a constraint like "total items in a warehouse cannot exceed capacity" can span multiple rows. Two transactions adding different SKUs concurrently might not conflict on any single row's version.

You need an aggregate-level or database-level locking/constraint check as appropriate. **A resource-local transaction is an atomicity foundation, not a promise that all concurrent business rules are automatically protected.**

## 14. When Is a Transaction Marked Rollback-Only?

An active transaction may no longer be allowed to commit if:

- The application calls `tx.setRollbackOnly()`.
- The provider marks rollback-only due to a serious persistence error per JPA rules.
- The transaction manager/database cannot continue completing the unit of work.

Example:

```java
tx.begin();

try {
    StockBalance source = em.find(StockBalance.class, sourceId);

    if (source.getQuantity() < amount) {
        tx.setRollbackOnly();
        // Caller must return error/rollback, do not commit.
    }

    if (tx.getRollbackOnly()) {
        tx.rollback();
        return;
    }

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The snippet above illustrates the meaning of rollback-only; in real applications, on insufficient stock it is usually simpler to **throw a business exception**. Also check `source != null` and input parameters before use; this example assumes the row already exists to focus solely on `setRollbackOnly`.

If a business layer marks rollback-only itself, outer layers must know **not to report commit success**. Never "catch all exceptions and still return HTTP 200" just because code was not aborted immediately at the marking point.

## 15. How Resource-Local Differs from JTA

This is the distinction you need to understand before choosing `EntityTransaction`.

| Characteristic | RESOURCE_LOCAL + EntityTransaction | JTA / Container-Managed Transaction |
| --- | --- | --- |
| Who starts/ends? | Application calls `begin`, `commit`, `rollback`. | Coordinated by transaction manager/framework/container. |
| Creating EntityManager | Usually `EntityManagerFactory.createEntityManager()`. | Can be injected/managed by container; context scope depends on environment. |
| Typical transaction API | `em.getTransaction()`. | `UserTransaction`, `@Transactional`, EJB CMT, or appropriate framework API. |
| Resource scope | Usually one persistence/database resource per resource-local unit. | Can participate in multi-resource transaction management when supported by the system, though not every resource is XA by default. |
| Can call `em.getTransaction().begin()`? | Yes, when the unit is RESOURCE_LOCAL. | Do not use this way on a JTA EntityManager. |
| Common use cases | Java SE, standalone batch jobs, self-managed transactions. | Jakarta EE, apps using a JTA transaction manager, container-managed environments. |

### 15.1. Java SE Resource-Local

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    // Work needing a transaction.
    tx.commit();
} catch (RuntimeException e) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw e;
} finally {
    em.close();
}
```

### 15.2. Container-Managed JTA

In a Jakarta EE application with container-managed transactions, code may look like:

```java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    public void updateStock(long id, int amount) {
        StockBalance stock = em.find(StockBalance.class, id);
        stock.increase(amount);
        // Container manages the transaction per configuration.
    }
}
```

This is an **alternative model**, not something to combine with resource-local manual begin/commit inside a method. In a stateless EJB with an appropriate default transaction attribute, the container sets up the transaction for the call. Do not call `em.getTransaction().commit()` manually.

### 15.3. Spring @Transactional

In Spring Data JPA, services are usually written as:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockApplicationService {
    private final StockBalanceRepository balances;

    public StockApplicationService(StockBalanceRepository balances) {
        this.balances = balances;
    }

    @Transactional
    public void decrease(Long id, int amount) {
        StockBalance stock = balances.findById(id)
            .orElseThrow();

        stock.decrease(amount);
    }
}
```

`StockBalanceRepository` here is assumed to be an already defined and injected repository. Spring uses a configured `PlatformTransactionManager` to start/end transactions, which may be a `JpaTransactionManager` for local resources or a JTA transaction manager in another architecture.

**`@Transactional` does not mean every Spring application uses JTA.** It is a declarative way to define transaction boundaries; underneath, it may still be a resource-local database transaction. The key is **never let Spring manage the transaction while also arbitrarily calling `getTransaction().begin()` on the Spring-managed EntityManager**.

## 16. Using EntityTransaction in a Reusable Helper

If multiple Java SE services need the same begin/commit/rollback/close pattern, you can extract a transaction helper.

```java
package com.example.inventory;

import java.util.Objects;
import java.util.function.Function;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class LocalTransactions {
    private final EntityManagerFactory factory;

    public LocalTransactions(EntityManagerFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public <T> T execute(Function<EntityManager, T> work) {
        EntityManager em = factory.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                T result = work.apply(em);

                tx.commit();
                return result;
            } catch (RuntimeException error) {
                try {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                } catch (RuntimeException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        } finally {
            em.close();
        }
    }
}
```

Usage:

```java
LocalTransactions transactions =
    new LocalTransactions(entityManagerFactory);

Integer remaining = transactions.execute(em -> {
    StockBalance stock = em.find(StockBalance.class, 10L);
    if (stock == null) {
        throw new IllegalArgumentException("Stock not found");
    }
    stock.decrease(2);
    return stock.getQuantity();
});
```

Benefits:

- The transaction boundary has **one place for error handling**.
- Callers focus on domain logic.
- Each call uses **a fresh EntityManager**.
- Results are returned only after `commit()` completes successfully.

However, keep several limitations in mind:

- Do not nest `execute()` calls assuming the two calls share the same transaction; the helper creates a **new EntityManager/transaction** each time.
- Do not return a managed entity expecting it to remain managed after the helper closes the EntityManager. At that point, the returned entity becomes **detached**.
- Do not use the helper for operations that both write to DB and call external services without designing a mechanism to handle side effects.
- If `work.apply` needs to throw checked exceptions, design a dedicated functional interface/exception policy instead of swallowing errors.

If code has multiple service layers that must participate in **the same transaction**, pass the same `EntityManager` across the business layer or use an appropriate framework transaction manager; do not create independent helpers inside every repository expecting them to combine into one atomic unit automatically.

## 17. EntityManager Scope and Transaction Scope Are Not Identical

An application-managed `EntityManager` can remain open after `tx.commit()`:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

tx.begin();
// ...
tx.commit();

// EntityManager may still be open.
boolean open = em.isOpen();

em.close();
```

**Commit ends the transaction; it does not automatically close the EntityManager.**

This is very important for the persistence context:

- Entities may remain managed while the EntityManager stays open, according to the context lifecycle.
- Just-committed state is not automatically refreshed if another transaction subsequently modifies the database.
- Loading lazy associations outside a transaction has limitations and provider/runtime-dependent behavior.
- Reusing an EntityManager for too long can accumulate many managed entities in the context, consuming memory and creating stale state.

In Java SE, many applications choose **one EntityManager per unit of work**, closing it after commit/rollback. It is not a mandatory JPA rule for every case, but it usually keeps state and resource management clean.

### 17.1. End the Broken Context After Rollback

Even if the EntityManager object still reports `isOpen() == true` after a transaction failure, **do not assume all managed instances remain trustworthy**. Code should normally close the context, reload state in a new transaction, and avoid reusing entities modified/marked for removal in a failed transaction.

### 17.2. One EntityManager Must Not Be Used Concurrently by Multiple Threads

`EntityManager` is not designed to be shared uncontrollably across threads. If two requests call `tx.begin()` concurrently on a single instance, you can hit transaction-already-active errors, race conditions, and corrupted persistence contexts.

`EntityManagerFactory` is the proper object to share; each thread/request creates its own EntityManager or uses framework/container management.

## 18. Handling Constraint Errors and Missing State

With resource-local transactions, common errors include:

| Scenario | Possible Consequence | Handling |
| --- | --- | --- |
| `persist()` violates unique key | Constraint error at insert/flush/commit. | Roll back, return appropriate business error, avoid trying to commit again. |
| Update hits optimistic conflict | `OptimisticLockException` or transaction exception. | Roll back, reload, and decide whether to retry or report conflict. |
| `find()` returns `null` | Entity not found in context/query condition. | Throw business exception or return no-op per contract. |
| Deleting parent while FK-protected child exists | Constraint violation at flush/commit. | Block deletion, handle children, cascade properly in domain, or soft delete. |
| Calling `commit()` before `begin()` | Invalid transaction state, possibly `IllegalStateException`. | Manage transaction boundaries clearly. |
| Calling `begin()` twice | Transaction already active. | Do not nest begin calls on the same transaction. |
| Transaction marked rollback-only | Commit cannot succeed. | Roll back and report appropriate error. |
| Network/DB failure during commit | Outcome on the database side may be uncertain in some failure modes. | Do not retry blindly; use idempotency, reconciliation, and recovery policies. |
| Forgetting `em.close()` | Holds resources/persistence context longer than expected. | Use `finally` or framework-managed lifecycle mechanisms. |

For network errors occurring at the exact moment of sending commit, the application sometimes **cannot be certain** whether the database received and committed the transaction. That differs from validation errors occurring before SQL is sent. Operations with important side effects should have a **business identifier/idempotency key** and proper reconciliation rather than auto-retrying into duplicate transactions.

## 19. Example Using Rollback When Business Validation Fails

If there is insufficient stock to transfer, partial writes must be prevented.

```java
tx.begin();

try {
    StockBalance source = em.find(StockBalance.class, sourceId);
    StockBalance target = em.find(StockBalance.class, targetId);

    if (source == null || target == null) {
        throw new IllegalArgumentException("Balance not found");
    }

    if (source.getQuantity() < amount) {
        throw new IllegalStateException("Insufficient stock");
    }

    source.decrease(amount);
    target.increase(amount);

    tx.commit();
} catch (RuntimeException error) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw error;
}
```

Even for validation errors occurring before modifying entities, rollback remains the consistent choice to finish a started transaction. It enforces the convention that a failed request **must not commit**.

In real applications, you also need to check `amount > 0`, distinct source/target, and matching SKU; the complete service in section 10 demonstrated those checks.

### 19.1. Is Checking Before begin() Enough?

Static validations such as `amount > 0` or `sourceId != targetId` can happen before the transaction because they do not depend on the database.

Validations **depending on data that other requests can change** (such as current stock, quota, order status) must be placed within the transaction boundary with proper concurrency control.

Even when loading the quantity inside a transaction, under weak isolation and without locking, another request can still update the same row. Thus, "already called begin transaction" is not enough to skip `@Version` or locking if business rules demand it.

## 20. Do Not Use EntityTransaction to Manage Multiple Independent EntityManagers as One Transaction

Example that does not guarantee atomicity:

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

EntityTransaction txA = emA.getTransaction();
EntityTransaction txB = emB.getTransaction();

txA.begin();
txB.begin();

// emA updates warehouse A.
// emB updates warehouse B.

txA.commit();
txB.commit(); // If this fails, A has already committed.
```

Even though both EntityManagers were created from the same `EntityManagerFactory`, **two resource-local transactions do not become one shared atomic transaction**.

If you need to update two entities belonging to the same database/resource, do it within **one EntityManager and one EntityTransaction** as in the warehouse transfer example. If you genuinely need a transaction coordinating two independent resources, use a transaction architecture designed for that case.

Do not expect `txB.rollback()` to undo a `txA.commit()` that has already succeeded.

## 21. Transactions and Data Read Operations

JPA allows several ways to query:

```java
StockBalance stock = em.find(StockBalance.class, id);

List<StockBalance> list = em.createQuery(
    "SELECT s FROM StockBalance s WHERE s.warehouseId = :warehouseId",
    StockBalance.class
)
.setParameter("warehouseId", 10L)
.getResultList();
```

Reading inside a transaction is beneficial when you need to **read and make write decisions** under a consistent rule. Still keep in mind:

- The persistence context has an identity map; repeated `find()` calls can return the old managed entity.
- Queries may trigger auto-flush when pending changes exist.
- Database isolation determines how one transaction sees commits from other transactions.
- Lazy loading can trigger queries at the time an association is accessed.
- `refresh()` re-reads database state for a managed entity, but it can overwrite unflushed changes and does not bypass transaction isolation.

Do not create very long read transactions just to keep an EntityManager open for the UI layer. In many applications, the service loads required data in a short transaction and returns a DTO.

## 22. Transactions and Entity State After Commit

### 22.1. Persist Then Commit

```java
tx.begin();

StockBalance stock =
    new StockBalance(10L, "SKU-MOUSE", 15);

em.persist(stock);
tx.commit();
```

If commit succeeds, the row is committed. However, `stock.getId()` having a value after persist/flush does not replace checking commit. After commit, if the EntityManager stays open, the object may remain managed in that context; once closed, it becomes detached.

### 22.2. Modify a Managed Entity Then Commit

```java
tx.begin();

StockBalance stock = em.find(StockBalance.class, id);
stock.decrease(2);

tx.commit();
```

No need to call `em.persist(stock)` again. `persist()` does not mean "save all"; JPA dirty checking tracks managed entities and synchronizes on flush.

### 22.3. Remove Then Commit

```java
tx.begin();

StockBalance stock = em.find(StockBalance.class, id);
if (stock != null) {
    em.remove(stock);
}

tx.commit();
```

`remove()` puts the entity into the removed state; SQL DELETE may run later at flush/commit. After removal, do not reuse the object as an existing entity and do not assume calling `remove()` alone proves constraint checks succeeded.

## 23. Ensuring Proper Business Boundaries

A "just-right transaction" typically covers steps that must succeed or fail together:

```text
Inventory transfer request
       |
       +-- Validate DB-independent parameters
       |
       +-- begin()
       |     |
       |     +-- Load source and target stock
       |     +-- Check consistency conditions
       |     +-- Decrement source stock
       |     +-- Increment target stock
       |     +-- Write audit/outbox to same DB if required
       |     |
       |     +-- commit() / rollback()
       |
       +-- Return response
```

**Do not place long-running network calls in the middle of a transaction** if avoidable; the longer a transaction runs, the more likely it holds locks and causes resource contention. For actions outside the database, consider outbox or distributed workflows with proper compensation.

If there are multiple repositories/services in Java SE, avoid having each method open its own transaction when the entire request must be atomic. The transaction boundary should generally sit at the **use-case/application service**, not be arbitrarily fragmented per repository call.

### 23.1. When Working with Multiple Related Records

For example, creating a new order, line items, and a dispatch note:

- They must be written in the same transaction if business rules require all to succeed together.
- `CascadeType.PERSIST` can propagate the persist operation across entity relationships, but **cascade does not create a separate transaction**.
- `EntityTransaction` defines the commit/rollback boundary for all changes managed by the same EntityManager.
- Do not treat `persist(order)` having run as proof that all related records have committed.

## 24. Frequently Asked Questions About Common Mistakes

### "Can I start one transaction and share it across all requests?"

No. `EntityManager` is not thread-safe and is unsuitable for concurrent use by multiple requests. Each request or unit of work should have its own appropriately managed transaction/context.

### "Can I call begin() nested to create a savepoint?"

No. `EntityTransaction` does not define nested transactions/savepoints; calling `begin()` when a transaction is active is an illegal state error.

### "Is calling flush() the same as commit()?"

No. Flush synchronizes SQL inside the transaction; rollback can still undo it. Commit ends the transaction by successfully committing or throwing an error.

### "If persist() does not throw an error, is the data saved?"

Not conclusively. Errors can surface only at flush/commit, and the transaction can still roll back.

### "Does EntityManager close automatically after commit()?"

No. An application-managed EntityManager must be closed according to the application lifecycle, usually in `finally`.

### "If rollback happens, do Java objects revert to old database values?"

Do not expect that. After rollback, managed/detached state may be out of sync with the database. End the context and reload when needed.

### "If using Spring @Transactional, should I also call em.getTransaction()?"

No, not on an EntityManager managed by Spring/container according to its transaction model. Choose one consistent boundary management mechanism.

### "Can I commit a transaction on emA to save changes on emB?"

No. One EntityManager's resource-local transaction does not automatically cover another EntityManager.

### "Does @Version replace transactions?"

No. `@Version` helps detect certain update conflicts; transactions are still required to ensure atomicity of SQL statements.

### "Does using EntityTransaction give SERIALIZABLE by default?"

No. Isolation is determined by the database/datasource/provider configuration and locking mechanisms used; `EntityTransaction` does not automatically escalate to the strongest level.

### "If commit() throws an error, should I just run the same em and commit again?"

No. The transaction may already have rolled back or be in an unknown/unusable state. Handle the error, release the context, and only retry **the entire unit of work** with an appropriate idempotency policy.

### "Does a local transaction automatically roll back sent emails or external HTTP requests?"

No. Side effects not participating in the DB transaction will not be undone automatically.

## 25. Hands-on Exercises

### Exercise 1 — Predict Transaction Status

```java
EntityTransaction tx = em.getTransaction();

System.out.println(tx.isActive());
tx.begin();
System.out.println(tx.isActive());
tx.commit();
System.out.println(tx.isActive());
```

**Explanation:** Before begin it is normally `false`, after begin `true`, and after a successful commit `false`.

### Exercise 2 — Why Missing Rollback Causes Problems

```java
tx.begin();

StockBalance stock = em.find(StockBalance.class, id);
stock.decrease(10);

throw new IllegalStateException("Unexpected error");
```

**Explanation:** The transaction is left dangling if the caller does not handle it. Code should have a transaction boundary that rolls back on error and closes the EntityManager, avoiding held resources/locks and half-finished state.

### Exercise 3 — Do Two EntityManagers Share a Transaction?

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();
```

**Explanation:** They are two separate EntityManagers. `em1.getTransaction()` does not automatically cover operations in `em2`, even from the same factory.

### Exercise 4 — Flush Followed by Exception

```java
tx.begin();
stock.decrease(2);
em.flush();
throw new RuntimeException("Step later failed");
```

**Explanation:** If the exception is caught and the transaction rolls back properly, the flushed changes are still not committed. Flush differs from commit.

### Exercise 5 — Why Not Call persist on an Already Managed Entity?

```java
tx.begin();
StockBalance stock = em.find(StockBalance.class, id);
stock.increase(4);
tx.commit();
```

**Explanation:** StockBalance is already managed. Dirty checking detects changes, so `persist(stock)` is not needed.

### Exercise 6 — Transaction Marked Rollback-Only

```java
tx.begin();
tx.setRollbackOnly();

boolean flag = tx.getRollbackOnly();
```

**Explanation:** `flag` is true. This transaction cannot commit successfully; it must be rolled back and an appropriate error reported.

### Exercise 7 — Two Transactions Decrementing Stock Concurrently

A and B both read quantity=10 and both want to decrement 8.

**Explanation:** A resource-local transaction by itself does not guarantee lost-update detection under all isolation levels. `@Version` or pessimistic locking/atomic SQL updates help enforce concurrency requirements by design.

### Exercise 8 — System Writes DB Then Sends Message

The application commits inventory changes, then the message broker fails to receive the event.

**Explanation:** A committed resource-local transaction is not rolled back just because an external message failed. A reliable event-publishing mechanism, such as an outbox inside the same database transaction, is needed.

### Exercise 9 — Unique Key Error at Commit

A `persist()` runs normally, yet `tx.commit()` throws an exception due to `UNIQUE(warehouse_id, sku)`.

**Explanation:** This is still a failed transaction. Do not claim success; roll back if still active, close the context, and return an appropriate error. Do not rely on the object already having an ID.

### Exercise 10 — Mixing Spring and EntityTransaction

A Spring `@Transactional` service injects `@PersistenceContext EntityManager`, then calls `em.getTransaction().begin()`.

**Explanation:** This incorrectly mixes two transaction management mechanisms on a framework/container-managed EntityManager. Let the Spring transaction manager coordinate, or build a truly separate Java SE resource-local flow if needed.

## 26. Core Takeaways

**`EntityTransaction` is the API for controlling transactions on an `EntityManager` using `RESOURCE_LOCAL`.** `begin()` opens the transaction; `commit()` synchronizes and attempts to commit; `rollback()` discards uncommitted database changes. `isActive()` checks state; `setRollbackOnly()` and `getRollbackOnly()` help mark/detect transactions that must abort.

Entity changes are performed through **`EntityManager` and managed entities**: `persist()` for new entities, dirty checking for managed entities, `merge()` for detached state when needed, and `remove()` for deletion. **`flush()` is not commit**; errors can occur at flush or commit, so the transaction boundary must include proper error handling and rollback.

In Java SE, a reliable structure is typically **creating an EntityManager per unit of work, calling begin, performing business logic, committing on success, rolling back on error, and closing the EntityManager in finally**. Never share an EntityManager across threads, never call begin nested, never treat two EntityManagers from the same factory as the same transaction, and never arbitrarily mix `EntityTransaction` with JTA/Spring-managed transactions.

Finally, **a transaction protects the atomicity of database changes within its scope**, but it does not replace concurrency control, business validation, or external side-effect coordination. Choosing proper transaction boundaries, handling errors cleanly, and designing appropriate locking/idempotency will keep JPA applications consistent both when operations succeed and when they fail.
