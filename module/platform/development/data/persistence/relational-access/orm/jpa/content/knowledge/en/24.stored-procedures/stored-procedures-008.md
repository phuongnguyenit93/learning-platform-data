# Coordinating Stored Procedures with Active Transactions in JPA

A JPA application normally persists entities using `persist()`, dirty checking, or JPQL. However, many systems still use **stored procedures** to run business logic optimized in SQL/PLSQL/T-SQL, operate on large datasets, update inventory, post accounting ledgers, or integrate legacy database systems.

The critical challenge is not merely invoking the procedure. **If the application is already inside a transaction, how does the procedure participate in that transaction?** Will the procedure see unflushed JPA changes? Does a failed `CALL` roll back previously saved entities? After the procedure updates a table, do managed entities in the persistence context update automatically? If the procedure executes `COMMIT` itself, who controls the transaction?

These questions determine the **atomicity, consistency, and recoverability** of a business workflow. Example:

~~~text
Order creation service
    |
    v
BEGIN TRANSACTION
    |
    +--> JPA persist(PurchaseOrder)
    |
    +--> JPA flush() so SQL INSERT is sent
    |
    +--> CALL reserve_stock(...) inside the same transaction
    |
    +--> Check result, continue updating entity
    |
    v
COMMIT if everything succeeds
ROLLBACK if an error occurs
~~~

**Goal:** the order and inventory must either **commit together** or **roll back together**. This holds true only if the procedure call and JPA operations actually share the **same transaction scope on the right resource**, and the procedure does not establish an independent commit boundary.

This lesson covers coordinating `StoredProcedureQuery` with `RESOURCE_LOCAL`, JTA, and Spring transactions; flush/commit interactions; IN/OUT parameters and multiple results; stale persistence contexts; optimistic/pessimistic locking; errors, rollbacks, and retries; database-specific cases; and testing using two real transactions.

## 1. Distinguishing a procedure call from a transaction boundary

A stored procedure is a program stored in the DBMS that can contain multiple SQL statements and control flow:

~~~sql
-- Illustrative form; actual procedure syntax depends on DBMS
PROCEDURE reserve_stock(item_id, quantity)
    UPDATE inventory_items ...
    INSERT inventory_events ...
END
~~~

Meanwhile, a **transaction** defines the atomicity and isolation boundary for the SQL statements executed.

The two concepts are not synonymous:

| Concept | Question it answers |
| --- | --- |
| Stored procedure | Which SQL operations / database logic will run? |
| Transaction | Which operations will commit or roll back together? |
| `EntityManager` | Which entities are managed and when is pending state synchronized? |
| `StoredProcedureQuery` | How does JPA register parameters and invoke the routine? |
| Transaction manager | Who begins, joins, commits, and rolls back the transaction? |
| DB isolation/locking | What data do other transactions see and how is contention handled? |

A procedure with only a single `UPDATE` may still need to run inside the service's transaction. Conversely, a procedure containing ten `UPDATE`s **does not prove** it will roll back with the outer transaction if it self-commits or uses another connection/resource.

## 2. Layer map when JPA calls a stored procedure

~~~text
┌────────────────────────────────────────────────────────────┐
│ Application Service                                        │
│ - Decides the unit of work                                 │
│ - Business validation, authorization, retry handling       │
└───────────────────────────┬────────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────────┐
│ Transaction Manager                                        │
│ RESOURCE_LOCAL / JTA / Spring                              │
│ - begin / join / commit / rollback                         │
└───────────────────────────┬────────────────────────────────┘
                            │ transaction-bound resource
                            ▼
┌────────────────────────────────────────────────────────────┐
│ JPA EntityManager                                          │
│ - Managed entities / first-level cache                     │
│ - Dirty checking / flush                                   │
│ - StoredProcedureQuery                                     │
└───────────────────────────┬────────────────────────────────┘
                            │ JDBC / CALL
                            ▼
┌────────────────────────────────────────────────────────────┐
│ Database                                                   │
│ - Procedure body runs SQL                                  │
│ - Locks, MVCC, constraints, error state                    │
│ - Commit/rollback per actual transaction scope             │
└────────────────────────────────────────────────────────────┘
~~~

In a proper setup, the `EntityManager` bound to the current transaction uses the database resource coordinated by the transaction manager. SQL from `em.flush()` and SQL from the procedure execute inside the **same database transaction**, against the corresponding database/resource.

Checks needed in a real application:

- Is the `EntityManager` actually enlisted in a real transaction?
- Is the procedure invoked through the **transaction-enrolled `EntityManager`/connection** or through a separate datasource/connection?
- Does the system use a `read replica`, multiple datasources, or JTA/XA?
- Does the stored procedure self-commit, self-rollback, use an autonomous transaction, or call another resource?
- Does the caller wait for the procedure outcome before deciding to commit?

**Simply placing `@Transactional` on a method without verifying those conditions is not enough.**

## 3. Core rule: the procedure joins the active transaction

In typical usage, when a valid active transaction exists, the `EntityManager` participates in that transaction, and `StoredProcedureQuery.execute()` runs the procedure on the managed resource, the procedure's transactional SQL statements become **part of the current unit of work**.

Example sequence:

~~~text
T1: BEGIN
T2: INSERT purchase_order from JPA
T3: CALL reserve_stock from StoredProcedureQuery
T4: UPDATE purchase_order.status from JPA
T5: COMMIT
~~~

When T5 commits successfully, changes to `purchase_order` and `inventory` are confirmed together. If the procedure raises an error at T3 and the transaction rolls back:

~~~text
T1: BEGIN
T2: INSERT purchase_order from JPA
T3: CALL reserve_stock -> ERROR
T4: ROLLBACK
~~~

then the uncommitted INSERT at T2 is also discarded, **provided it belongs to the same transaction/resource and has no independent commit mechanism**.

### Returning from the procedure does not mean committed

When Java calls:

~~~java
storedProcedure.execute();
~~~

and the method returns normally, it means the procedure execution reached the point where the provider/JDBC returned control to the application. **Do not infer that the transaction committed.**

Locks held by UPDATEs inside the procedure normally remain held per DBMS rules until the current transaction ends, not necessarily released the instant the procedure returns.

### Do not treat a stored procedure as a default "nested transaction"

Calling a procedure inside a transaction does not automatically create an independent child transaction that can commit or roll back on its own. Nested transactions, savepoints, and autonomous transactions differ across DBMSs; check specifics before relying on them.

## 4. Distinguishing two transaction management styles in JPA

JPA applications commonly encounter two models:

| Model | Who controls the boundary? | Primary API / usage |
| --- | --- | --- |
| `RESOURCE_LOCAL` | Application via `EntityManager` | `EntityTransaction.begin()/commit()/rollback()` |
| JTA-managed | Container / JTA transaction manager | `@Transactional`, `UserTransaction`, or platform APIs |

Spring Data JPA / Spring Transaction can also manage application transactions via `@org.springframework.transaction.annotation.Transactional`, backed by a transaction-bound `EntityManager` underneath.

**Never call `em.getTransaction().begin()` on a JTA-managed `EntityManager`**; `getTransaction()` is only for resource-local `EntityManager`s.

### Who owns the commit?

The service with the open transaction should usually decide the **success of the entire unit of work**. A repository/procedure adapter should not commit on its own, because it does not know how many more caller business steps remain before commit.

Good diagram:

~~~text
Service / Transaction boundary
      |
      +-- JPA Repository: persist Order
      |
      +-- Procedure adapter: CALL reserve_stock
      |
      +-- JPA Repository: update Order status
      |
      +-- COMMIT or ROLLBACK everything
~~~

Error-prone diagram:

~~~text
Service transaction
      |
      +-- Repository: persist Order
      |
      +-- Procedure adapter:
      |     - opens a second connection
      |     - CALL
      |     - separate COMMIT
      |
      +-- Service later ROLLBACKs
            -> Inventory still changed!
~~~

This is an **unintended transaction split** bug, not an entity mapping bug.

## 5. Example model: creating an order and reserving stock

To illustrate concretely, suppose the system has:

~~~text
inventory_items
--------------------------------------------------------
id (PK) | tenant_id | sku | available | version

purchase_orders
--------------------------------------------------------
id (PK) | tenant_id | item_id (FK) | quantity | status
~~~

An order requests reserving N units of a product. The service persists the order, then calls a procedure to decrease `available`. If stock runs out or an error happens, **the entire transaction must roll back**, never leaving an order without matching inventory.

### 5.1. Illustrative PostgreSQL DDL

~~~sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_inventory_tenant_sku
        UNIQUE (tenant_id, sku),
    CONSTRAINT ck_inventory_available
        CHECK (available >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    item_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL,
    CONSTRAINT ck_order_quantity
        CHECK (quantity > 0),
    CONSTRAINT fk_order_item
        FOREIGN KEY (item_id) REFERENCES inventory_items(id)
);
~~~

This schema is **minimal for studying transactions**, not a complete production ordering system. A real system also needs multi-line orders, idempotency controls, price at purchase time, payments, ledgers, audits, reservation states, and tenant enforcement on foreign keys.

### 5.2. Order status enum

~~~java
package com.example.inventory;

public enum OrderStatus {
    PENDING,
    RESERVED,
    CANCELLED
}
~~~

### 5.3. `InventoryItem` entity

~~~java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false)
    private int available;

    @Version
    private Long version;

    protected InventoryItem() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public int getAvailable() {
        return available;
    }

    public Long getVersion() {
        return version;
    }
}
~~~

### 5.4. `PurchaseOrder` entity

~~~java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "item_id", nullable = false)
    private InventoryItem item;

    @Column(nullable = false)
    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private OrderStatus status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            long tenantId,
            InventoryItem item,
            int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive");
        }
        this.tenantId = tenantId;
        this.item = java.util.Objects.requireNonNull(item);
        this.quantity = quantity;
        this.status = OrderStatus.PENDING;
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void markReserved() {
        if (status != OrderStatus.PENDING) {
            throw new IllegalStateException(
                "Order is not in PENDING status");
        }
        status = OrderStatus.RESERVED;
    }
}
~~~

The `@ManyToOne` association lets `PurchaseOrder` reference `InventoryItem`; `@Version` on `InventoryItem` comes into play when both JPA and the procedure obey the versioning protocol. The entity and schema here are kept simple on purpose to highlight flush/call/commit boundaries.

## 6. Writing a procedure performing atomic stock UPDATE

For PostgreSQL, we can create a procedure with PL/pgSQL:

~~~sql
CREATE OR REPLACE PROCEDURE reserve_stock(
    IN p_tenant_id BIGINT,
    IN p_item_id BIGINT,
    IN p_quantity INTEGER
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_quantity IS NULL OR p_quantity <= 0 THEN
        RAISE EXCEPTION
            'Invalid requested quantity: %', p_quantity;
    END IF;

    UPDATE inventory_items
    SET available = available - p_quantity,
        version = version + 1
    WHERE id = p_item_id
      AND tenant_id = p_tenant_id
      AND available >= p_quantity;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Item unavailable or insufficient stock';
    END IF;
END;
$$;
~~~

This is **PostgreSQL syntax**, not portable SQL for Oracle, MySQL, or SQL Server. The procedure contains no `COMMIT` or `ROLLBACK`, so when invoked inside a valid transaction, the UPDATE belongs to the caller's transaction.

### Why check `available` directly inside the UPDATE?

Do not write:

~~~text
SELECT available
if available >= quantity:
    UPDATE available = previouslyReadValue - quantity
~~~

without concurrency protection, because two transactions can both read the old stock and overwrite each other.

The procedure uses:

~~~sql
UPDATE inventory_items
SET available = available - p_quantity
WHERE id = p_item_id
  AND available >= p_quantity;
~~~

This is a conditional update on the **inventory row itself**. The database coordinates write locks/conflicts per isolation and DBMS rules, preventing simple check-then-act races. The `CHECK (available >= 0)` constraint adds another layer of database protection.

### Why increment `version`?

`InventoryItem` has `@Version`. The procedure modifies the row outside JPA dirty checking; incrementing `version` consistently helps other JPA transactions holding an older version detect conflicts on subsequent updates.

If your system's version convention differs (e.g., triggers or DB-managed versions), design the procedure and provider consistently. **Do not assume every native UPDATE automatically increments JPA's version.**

### What remains unsolved?

The procedure records no idempotency key or reservation history. If a client sends the same request twice across **two distinct successful transactions**, stock can still be deducted twice. Production requires a request key and idempotency if business rules demand it.

## 7. Calling the procedure with `StoredProcedureQuery`

`StoredProcedureQuery` belongs to `jakarta.persistence`. To call the three-IN-parameter procedure:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;

public void reserveStock(
        EntityManager em,
        long tenantId,
        long itemId,
        int quantity) {

    StoredProcedureQuery call =
        em.createStoredProcedureQuery("reserve_stock");

    call.registerStoredProcedureParameter(
        1, Long.class, ParameterMode.IN);
    call.registerStoredProcedureParameter(
        2, Long.class, ParameterMode.IN);
    call.registerStoredProcedureParameter(
        3, Integer.class, ParameterMode.IN);

    call.setParameter(1, tenantId);
    call.setParameter(2, itemId);
    call.setParameter(3, quantity);

    call.execute();
}
~~~

Key points:

- `createStoredProcedureQuery("reserve_stock")` takes the **database procedure name**, not a `"CALL reserve_stock(...)"` string.
- `registerStoredProcedureParameter(...)` declares position, Java type, and parameter mode.
- `setParameter(...)` passes IN values before execution.
- `execute()` invokes the routine; it **does not commit the transaction**.
- `StoredProcedureQuery` is created from the `EntityManager` participating in the unit of work.

Calling a PostgreSQL procedure via JDBC `CallableStatement`, how the driver interprets `CALL`, and how the provider supports `StoredProcedureQuery` can vary by version. In practice, confirm that the **JPA provider, PostgreSQL JDBC driver, and routine kind (procedure vs function)** are compatible; this PL/pgSQL example is not guaranteed to run unchanged on every JPA stack.

### What does the boolean returned by `execute()` mean?

Signature:

~~~java
boolean hasResultSet = call.execute();
~~~

The boolean indicates the **type of the first result**:

- `true`: the first result is a result set.
- `false`: the first result is not a result set (it may be an update count or no result).

**Never write `if (!call.execute()) throw ...` to conclude the procedure failed.** For an UPDATE-only procedure, `execute()` returning `false` can still be a completely successful execution.

Execution failures are signaled via appropriate JPA/provider/JDBC exceptions, not via a boolean success/failure flag.

## 8. Resource-local: calling a procedure inside an open transaction

Complete example with a `RESOURCE_LOCAL` `EntityManagerFactory`:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public Long createOrderAndReserve(
        EntityManagerFactory emf,
        long tenantId,
        long itemId,
        int quantity) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        InventoryItem item =
            em.find(InventoryItem.class, itemId);

        if (item == null
                || !java.util.Objects.equals(
                    item.getTenantId(), tenantId)) {
            throw new IllegalArgumentException(
                "Item not found in tenant");
        }

        PurchaseOrder order =
            new PurchaseOrder(tenantId, item, quantity);
        em.persist(order);

        // INSERT order before the procedure continues.
        em.flush();

        reserveStock(em, tenantId, itemId, quantity);

        // Procedure updated the row of the managed item.
        em.refresh(item);

        order.markReserved();

        tx.commit();
        return order.getId();

    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

`reserveStock(...)` is the helper from section 7. The example assumes the helper is in the same class or accessed through an injected dependency.

### Step-by-step analysis

| Step | JPA / DB state |
| --- | --- |
| `tx.begin()` | Transaction starts |
| `em.find(item)` | `item` becomes managed in the context |
| `em.persist(order)` | `order` is managed; INSERT may be pending |
| `em.flush()` | Pending SQL is synchronized inside the transaction |
| `reserveStock(...)` | Procedure UPDATEs stock inside the same transaction |
| `em.refresh(item)` | Reloads stock and version into managed `item` |
| `order.markReserved()` | `order` is dirty; SQL UPDATE may emit at commit flush |
| `tx.commit()` | Synchronizes pending state and commits transaction |
| `tx.rollback()` on error | Discards uncommitted transactional changes |

### Why not begin/commit inside `reserveStock`?

Because the service owns the transaction. If the helper began/committed a separate transaction, the order and inventory would no longer belong to the same unit of work. The helper should work only with the caller's `EntityManager` and assume the current transaction is already set up.

### Why flush before calling?

The service needs the database to see the Order INSERT before the procedure runs if the procedure reads/validates the Order or depends on pending JPA state. In this example procedure, updating inventory does not read `Order` directly, so `flush()` is shown to illustrate an **explicit synchronization point**. Not every procedure must flush the entire context before running; decide based on actual data dependencies.

## 9. Pending JPA changes and what the procedure sees

Suppose:

~~~java
PurchaseOrder order = new PurchaseOrder(...);
em.persist(order);

StoredProcedureQuery sp =
    em.createStoredProcedureQuery("inspect_new_orders");
sp.execute();
~~~

A newly managed entity may **not have been INSERTed into the database yet** when the procedure is called. Whether the provider auto-flushes before a native/procedure call depends on flush mode, synchronization rules, and the provider.

If the procedure must see the new data:

~~~java
em.persist(order);
em.flush();
sp.execute();
~~~

After `flush()`, pending SQL statements have been sent by JPA per synchronization rules. A procedure on the **same transaction/resource** can read changes executed by its own transaction per database semantics.

### Flush is not commit

~~~text
T1: BEGIN
T2: persist(Order)       -> state in RAM
T3: flush                -> INSERT inside DB transaction
T4: CALL                 -> procedure sees T1's data
T5: ROLLBACK             -> Order INSERT and stock UPDATE cancelled
~~~

Right after T3/T4, another transaction **does not automatically see the uncommitted Order**, because data visibility depends on isolation and the DBMS. **Flush only synchronizes within the transaction; it does not confirm the transaction.**

### Do not flush indiscriminately everywhere

Flushing can:

- Trigger constraint checks and raise exceptions earlier.
- Send SQL earlier and hold locks longer.
- Break batching opportunities if unnecessary flushes are inserted.
- Synchronize **all pending state in the context**, not just the `Order` of interest.

Placing `flush` at **genuine data-dependency boundaries** is a better strategy than flushing before every stored procedure call.

## 10. Procedure UPDATEs while managed entities keep stale state

A common mistake:

~~~java
InventoryItem item =
    em.find(InventoryItem.class, itemId);

int before = item.getAvailable();  // 20

reserveStock(em, tenantId, itemId, 5);

System.out.println(item.getAvailable());
// May still print 20 instead of 15.
~~~

Reason: the stored procedure modifies the **database row directly**, without calling setters on the Java `item` object or going through JPA dirty-checking transitions.

### Persistence context is an identity map, not a live view

~~~text
JPA persistence context
  InventoryItem#10: available=20, version=3

Stored procedure on DB row
  UPDATE inventory_items
     available=15, version=4

After CALL, before refresh:
  Java item may still have available=20, version=3
  DB transaction has row available=15, version=4
~~~

The SQL is right and the transaction is right, yet the Java object is **stale**. This differs from another transaction not seeing uncommitted writes.

## 11. Using `refresh()` to synchronize an entity after a procedure

Once the procedure updates `InventoryItem`, we can call:

~~~java
em.refresh(item);
~~~

`refresh()` reloads the persistent state of a managed entity from the database within the current transaction. In the example:

~~~text
Before CALL:   item.available = 20, version = 3
After DB CALL: row.available = 15, version = 4
After refresh: item.available = 15, version = 4
~~~

### When is `refresh` useful?

- The procedure updates an entity that the service will **continue reading or modifying**.
- The procedure updates `@Version` and the service needs the new version state.
- You need to guarantee the managed object reflects changes made by direct SQL.

### Warnings about `refresh`

- `refresh()` applies to a **managed entity**, not a DTO or arbitrary detached entity.
- It can **overwrite unflushed changes on that entity itself**.
- It remains subject to transaction isolation/snapshots and provider/database semantics.
- It does not automatically refresh **every other entity** updated by the procedure.
- If SQL deleted the row, `refresh` can fail because the entity no longer exists.

Risky example:

~~~java
item.changeDisplayName("New Name"); // Assuming this field and method exist
reserveStock(em, tenantId, itemId, quantity);
em.refresh(item); // Pending displayName change may be lost!
~~~

So if you must refresh:

1. Identify which entities have pending changes.
2. Flush changes to preserve before the procedure modifies the row.
3. Execute the procedure.
4. Refresh the exact entities you need to keep using.
5. Avoid having both JPA and a procedure mutate the same field without clear rules.

## 12. Using `clear()` when a procedure affects many entities

If a procedure updates thousands of `Product`/`InventoryItem` rows, `refresh()`ing each managed entity one by one can issue many queries.

One strategy:

~~~java
em.flush();
callProcedure(em);
em.clear();
~~~

`em.clear()` detaches **all managed entities** from the context. Subsequent `find()` calls can load fresh objects per isolation/cache semantics.

### Important consequences

After:

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
em.clear();
~~~

`item` is detached. Modifying fields on `item` and expecting JPA to dirty-check them in the transaction is **wrong**.

If you need to continue:

~~~java
InventoryItem fresh = em.find(InventoryItem.class, id);
// Use fresh as the new managed reference.
~~~

### Clear is not rollback

`em.clear()` does not reverse already-flushed SQL. Changes written in the transaction remain in the DB transaction and commit or roll back at the actual boundary.

### Clear does not guarantee reading "the absolute latest"

A new `SELECT` may still read per an earlier snapshot/isolation level, or be affected by caches/replicas. `clear` only handles **managed state in RAM**.

## 13. Preventing JPA dirty checking from overwriting procedure results

Suppose:

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
// available = 20, version = 3

reserveStock(em, tenantId, id, 5);
// In DB: available=15, version=4

// item is still stale; service modifies another field:
item.changeSomeProperty(...);

tx.commit();
~~~

At commit, the provider flushes dirty entities. Without synchronizing state/version after the procedure:

- With `@Version`, an UPDATE using the old version can be rejected with an optimistic lock conflict.
- Without a version or proper check strategy, an UPDATE from a stale entity may **partially overwrite state the procedure just changed**, depending on the SQL generated by the provider.
- Even if a provider updates only dirty columns or uses a custom mechanism, **never design around the assumption that "JPA always updates only one column."**

### Design rule

For a row updated by both JPA and a procedure in one transaction, establish **an explicit coordination protocol**:

1. JPA flushes pending changes before CALL if they must be kept and seen by the procedure.
2. The procedure updates the row, version, and all domain invariants.
3. Refresh the entity before continuing to modify it via JPA.
4. Commit at the outer transaction boundary.

Or better, separate update ownership: assign that row/field for a given operation to **either JPA or the procedure**, avoiding unnecessary overlapping writes.

## 14. `@Version` and optimistic locking across the CALL boundary

In JPA:

~~~java
@Version
private Long version;
~~~

lets the provider check for concurrent updates on managed entities, e.g., via a version condition in SQL.

The procedure does:

~~~sql
UPDATE inventory_items
SET available = available - p_quantity,
    version = version + 1
WHERE id = p_item_id
  AND tenant_id = p_tenant_id
  AND available >= p_quantity;
~~~

This lets other `EntityManager`s holding an older version detect that the row changed when they later UPDATE via JPA.

### Do not invoke a version-ignoring procedure while relying on `@Version`

Wrong convention:

~~~sql
UPDATE inventory_items
SET available = available - 1
WHERE id = ?;
~~~

If a procedure updates a row **without incrementing `version`**, another JPA transaction may see an unchanged version and fail to detect the conflict as expected. To align optimistic locking, include version increments/checks in appropriate native write paths.

### An internal transaction does not replace multi-transaction optimistic checks

Even when JPA and the procedure run in the same transaction, two separate requests can still contend. `@Version`, row locks, atomic conditional UPDATEs, isolation, and constraints work together to handle concurrency.

A procedure updating multiple rows can break a multi-row invariant if isolation is too weak; per-row `@Version` does not prevent every write-skew anomaly.

## 15. Procedure atomic UPDATE and two competing transactions

Suppose initial stock is 5; T1 wants to reserve 4, and T2 also wants to reserve 4.

~~~text
T1                                 T2
--------------------------------   --------------------------------
BEGIN                              BEGIN
CALL reserve_stock(..., 4)
  -> UPDATE available 5 -> 1
  -> holds write lock              CALL reserve_stock(..., 4)
                                     -> may wait for row lock
COMMIT
                                   Once able to execute UPDATE:
                                     available >= 4 is no longer true
                                     UPDATE 0 rows, procedure raises error
                                   ROLLBACK
~~~

Expected result:

~~~text
available = 1
only one transaction reserved 4 units
~~~

Conditional updates on the same row combined with database locking/serialization prevent both transactions from subtracting from the stale value 5.

### Do not extrapolate from this example that every isolation level is safe for every rule

For multi-row invariants, such as "total reserved items across a group must not exceed a group quota," two procedures can edit different rows and break the total. That may require locking a shared resource, DB constraints, `SERIALIZABLE` isolation, or a different data model.

### Where can concurrency errors occur?

They can arise:

- Immediately inside `call.execute()` due to procedure `RAISE EXCEPTION`, deadlock, or lock timeout.
- During a subsequent flush due to optimistic conflict or constraint violation.
- At transaction commit due to DB conflict checks or deferred constraints.

Never wrap only `execute()` in try/catch and assume commit is guaranteed to succeed.

## 16. Spring `@Transactional`: the procedure joins the caller's transaction

In a Spring Data JPA application, a service can open or join a transaction:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureQuery;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createAndReserve(
            long tenantId,
            long itemId,
            int quantity) {

        InventoryItem item =
            em.find(InventoryItem.class, itemId);

        if (item == null
                || !java.util.Objects.equals(
                    item.getTenantId(), tenantId)) {
            throw new IllegalArgumentException(
                "Item does not belong to tenant");
        }

        PurchaseOrder order =
            new PurchaseOrder(tenantId, item, quantity);
        em.persist(order);

        // If the procedure needs to see pending INSERT/UPDATE:
        em.flush();

        StoredProcedureQuery sp =
            em.createStoredProcedureQuery("reserve_stock");
        sp.registerStoredProcedureParameter(
            1, Long.class, ParameterMode.IN);
        sp.registerStoredProcedureParameter(
            2, Long.class, ParameterMode.IN);
        sp.registerStoredProcedureParameter(
            3, Integer.class, ParameterMode.IN);

        sp.setParameter(1, tenantId);
        sp.setParameter(2, itemId);
        sp.setParameter(3, quantity);
        sp.execute();

        em.refresh(item);
        order.markReserved();
        return order.getId();
    }
}
~~~

Here `@Transactional` is **Spring's annotation**, not JPA's default annotation. When the method is called through the appropriate transaction proxy:

1. Spring starts a new transaction or joins an existing one per propagation.
2. The transaction-bound `EntityManager` participates in the transaction.
3. JPA INSERT, CALL, and UPDATE share the same unit of work/resource.
4. Spring decides commit/rollback when the method exits.

### Services should not commit manually

Do not call:

~~~java
em.getTransaction().commit();
~~~

inside this method, because the `EntityManager` is managed by Spring and the transaction boundary belongs to the transaction manager. Similarly, repository adapters only call the procedure and do not start new transactions when business logic requires joining the outer transaction.

### Default rollback rules

With Spring `@Transactional` defaults, unchecked `RuntimeException`/`Error` normally triggers rollback; checked exceptions require configuring `rollbackFor` to roll back. For procedures, providers normally throw an unchecked `PersistenceException` or Spring-translated exception, though applications **should not assume every procedure error has the exact same exception class**.

For example, if a service throws a checked business exception:

~~~java
@Transactional(rollbackFor = ReservationFailedException.class)
public void reserve(...) throws ReservationFailedException {
    // ...
}
~~~

This is a Spring-specific example; `ReservationFailedException` is an application-defined checked exception class. Define explicit rollback rules and never mask failures by catching and returning success.

## 17. `Propagation.REQUIRED`: joining an existing transaction

Spring `@Transactional` defaults to `REQUIRED` propagation:

~~~text
CheckoutService.checkout()       -- transaction already open
    |
    +-- OrderService.createOrder()
    |
    +-- InventoryService.reserveStock()
    |     @Transactional(REQUIRED)
    |     -> joins current transaction
    |
    +-- PaymentRecordService.persist()
    |
    v
CheckoutService returns
    -> outer transaction commits or rolls back
~~~

Importantly, having `@Transactional` on `reserveStock` **does not mean it commits when that method returns**, if it joined an outer transaction.

### When the outer transaction rolls back

When all operations share the same transaction, an error occurring **after** the procedure still rolls back the stock UPDATE.

~~~text
BEGIN outer transaction
  persist Order
  CALL reserve_stock  -> succeeds
  persist PaymentRecord
  validation fails
ROLLBACK
=> Order, stock, PaymentRecord are all cancelled together
~~~

This is the essence of "coordinating a procedure with an active transaction."

### Watch out for self-invocation

In standard proxy-based Spring AOP:

~~~java
public void checkout() {
    this.reserveStock(); // Internal call on the same object
}

@Transactional
public void reserveStock() {
    // ...
}
~~~

calling `this.reserveStock()` may bypass the transaction proxy, so the annotation is not applied as expected. Verify transactions at the true entry-point method rather than just looking at annotations in source.

## 18. `Propagation.REQUIRES_NEW`: different from "joining an existing transaction"

A dangerous anti-pattern when full atomicity is the goal:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void reserveStock(...) {
    // CALL reserve_stock(...)
}
~~~

With supporting Spring transaction managers, `REQUIRES_NEW` normally **suspends the outer transaction and opens a new physical transaction**:

~~~text
Outer Transaction A
  persist(Order) uncommitted
  |
  +-- Inner Transaction B (REQUIRES_NEW)
        CALL reserve_stock
        COMMIT B
  |
  Outer service encounters error
  ROLLBACK A

Result:
  stock was deducted (B committed)
  Order rolled back (A rolled back)
~~~

If Order and stock must be atomic together, this configuration **defeats the goal**.

### When might `REQUIRES_NEW` be used?

For example, writing an audit record designed to survive even if the outer transaction rolls back—but that is a **different business decision**, considering that the audit record might not correspond to a committed Order.

Moreover, a separate inner transaction may **not see uncommitted INSERTs** from outer transaction A under normal isolation, and may block on locks held by A. Never open `REQUIRES_NEW` just to "force CALL to run right away" if the procedure depends on A's pending data.

## 19. `Propagation.NESTED` and savepoints are not portable JPA

A common question:

> If the procedure fails, can only the procedure part roll back while keeping earlier JPA saves?

In some databases with **savepoints**, you can roll back to a point within a transaction:

~~~text
BEGIN
  INSERT order
  SAVEPOINT before_procedure
  CALL some_optional_procedure
  -- If error is recoverable via savepoint:
  ROLLBACK TO SAVEPOINT before_procedure
  -- Continue outer transaction if DB permits
COMMIT
~~~

However:

- JPA `EntityTransaction` does not provide a portable savepoint API like JDBC `Connection.setSavepoint()`.
- Spring `Propagation.NESTED` depends on the transaction manager and database; do not assume `JpaTransactionManager` supports full nested semantics for all `EntityManager` changes.
- Rolling back a database savepoint does not automatically **revert the Java persistence context to its pre-savepoint state**.
- A DB error can render the transaction unusable if a valid savepoint was not established properly beforehand.

Therefore, **do not assume CALL is a nested transaction with independent rollback**. If a use case requires partial recovery, design and test it explicitly on the target DBMS and transaction manager.

## 20. JTA: synchronizing procedures with container-managed transactions

In Jakarta EE, you can use:

~~~java
import jakarta.inject.Inject;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

public class CheckoutService {

    @PersistenceContext
    private EntityManager em;

    @Inject
    private InventoryProcedureAdapter inventory;

    @Transactional
    public void checkout(...) {
        // persist Order
        // inventory.reserveStock(...) called in same transaction context
        // persist related entities
    }
}
~~~

The annotation here is `jakarta.transaction.Transactional`. JTA/the container coordinates the transaction; the JPA `EntityManager` must join the transaction per persistence unit configuration.

### Do not use resource-local APIs under JTA

Wrong:

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin(); // Inappropriate for a JTA-managed EntityManager.
~~~

The right approach is letting the container, `UserTransaction` (where appropriate), or transaction manager own the boundary, and calling the procedure through the enlisted `EntityManager`.

### What if the `EntityManager` is not auto-joined?

Some models like unsynchronized persistence contexts have specific transaction-joining rules. JPA provides `joinTransaction()` for suitable scenarios. Do not call `joinTransaction()` blindly as a cure-all: know **what synchronization type the `EntityManager` uses, which transaction is active, and whether the datasource is enlisted**.

### Does JTA make every resource serializable?

No. JTA coordinates the unit of work and resource enlistment, while **database isolation levels** are still determined by the DBMS, datasource, and environment. With multiple XA databases, transaction managers, drivers, and resources must genuinely support XA; `@Transactional` does not turn an HTTP request or email into an XA participant.

## 21. Does a procedure called via another `DataSource`/`JdbcTemplate` share the transaction?

Suppose:

~~~java
@Transactional
public void checkout() {
    em.persist(order);
    jdbcTemplate.execute("CALL reserve_stock(...)");
}
~~~

Do JPA and `JdbcTemplate` share the same transaction?

**It depends on configuration.**

In Spring, certain combinations of `JpaTransactionManager`, `DataSource`, `JdbcTemplate`, and transaction-aware connections can participate in the same resource transaction **when configured and used properly**. Do not infer that from the method name `execute`:

- Which `DataSource` does JDBC obtain connections from?
- Which `DataSource` is the `EntityManager` configured on?
- Is the JDBC connection bound/enlisted by the transaction manager?
- Does anything call `DriverManager.getConnection()` bypassing the pool/manager?
- Are there multiple transaction managers with different qualifiers?

### Anti-pattern: opening a separate connection

~~~java
Connection c = DriverManager.getConnection(url, user, pwd);
c.setAutoCommit(true);
// CALL reserve_stock using c
~~~

If this connection is **outside JPA's transaction**, the procedure can auto-commit immediately while `em.persist(order)` in the outer transaction remains uncommitted. A later failure will not roll back both as intended.

### Recommendation

When tight coordination with entities in one unit of work is required, prefer **`StoredProcedureQuery` created from the transaction-bound `EntityManager`**. If direct JDBC is needed for features unsupported by the provider/driver, verify shared transaction resource and transaction manager behavior via integration tests.

## 22. Does the procedure COMMIT or ROLLBACK on its own?

This is a heavily **DBMS-dependent** area.

### Ideal case

The procedure executes only DML and lets **the caller own the commit**:

~~~text
BEGIN by service
  CALL procedure: UPDATE + INSERT
  JPA: UPDATE entity
COMMIT by service
~~~

### Dangerous case

The procedure decides on its own:

~~~text
PROCEDURE:
   UPDATE inventory
   COMMIT
~~~

Depending on the DBMS, call structure, and transaction mechanism, `COMMIT` inside a procedure can:

- Be forbidden inside an active transaction block.
- Commit the current transaction/session and break transaction manager assumptions.
- Produce independent results if the procedure uses an autonomous transaction.
- Have engine-specific semantics.

**There is no universal JPA rule that every `COMMIT` inside a procedure is ignored or acts as a nested commit.**

### PostgreSQL

PostgreSQL supports transaction control inside certain procedures under specific conditions, yet **CALLing a procedure containing `COMMIT`/`ROLLBACK` cannot control transactions when inside an ordinary caller-opened explicit transaction block**. Because this lesson's goal is joining a JPA transaction, the example procedure **contains no `COMMIT`/`ROLLBACK`**.

### Oracle

Ordinary PL/SQL routines run inside the caller's transaction; however, Oracle provides `PRAGMA AUTONOMOUS_TRANSACTION` allowing a block to run its own transaction. If an autonomous block commits, an outer JPA rollback will not undo that work.

### SQL Server

Transact-SQL procedures can contain `BEGIN TRAN`/`COMMIT`/`ROLLBACK` with specific transaction-count and savepoint semantics. An "inner COMMIT" does not equal an independent nested transaction; a `ROLLBACK` can affect the outer transaction. Check `@@TRANCOUNT`, error handling, and the transaction manager rather than guessing from command names.

### MySQL

Stored procedure transaction-control rules, implicit commits on certain DDL statements, autocommit/session state, and storage engines all affect outcomes. A `CALL` can interact with the connection's transaction in ways that shift boundaries if the routine contains commits. Do not bring a self-committing procedure into a transaction-managed JPA service without revising its contract.

**Convention for atomic operations:** procedures called by JPA inside a transaction must be *transaction-neutral*: execute required DML, return results/errors, and **let the caller decide commit/rollback**.

## 23. Autonomous transactions and separate logging

Some systems have procedures writing audit logs via autonomous transactions:

~~~text
Outer transaction:
    INSERT order
    CALL procedure
        -> autonomous INSERT audit
        -> separate COMMIT audit
    ROLLBACK outer

Result:
    Order does not exist
    Audit still exists
~~~

This can be intentional to record failed attempts, but **it is not part of the outer transaction's atomicity**.

If the audit record logs "Order succeeded" before the outer commit, the audit content can be inaccurate. Distinguish:

- Auditing an *attempted* operation.
- Auditing a *successfully committed* change.
- Security/compliance auditing that must persist even when business operations roll back.

These are three different requirements and may need different transaction strategies.

## 24. `IN`, `OUT`, `INOUT`, and `REF_CURSOR` inside a transaction

Stored procedures can have parameters:

| Mode | Meaning |
| --- | --- |
| `ParameterMode.IN` | Application passes value in |
| `ParameterMode.OUT` | Procedure sets value for application to read out |
| `ParameterMode.INOUT` | Application passes in and receives a value back |
| `ParameterMode.REF_CURSOR` | Cursor-based data access per DBMS/provider support |

### Structural OUT parameter example

Suppose the database has a procedure `count_orders_for_tenant`:

~~~text
IN  p_tenant_id
OUT p_total
~~~

JPA:

~~~java
StoredProcedureQuery sp =
    em.createStoredProcedureQuery("count_orders_for_tenant");

sp.registerStoredProcedureParameter(
    "p_tenant_id", Long.class, ParameterMode.IN);
sp.registerStoredProcedureParameter(
    "p_total", Long.class, ParameterMode.OUT);

sp.setParameter("p_tenant_id", tenantId);
sp.execute();

Object value = sp.getOutputParameterValue("p_total");
long total = ((Number) value).longValue();
~~~

This example **illustrates the API against a hypothetical routine contract**, not a guarantee that every database supports the same procedure signature or named OUT binding. Some environments handle positional parameters better than named parameters; some dialects register OUT differently.

### OUT types and NULL

If OUT can be NULL, do not immediately write:

~~~java
((Number) value).longValue()
~~~

without checking. Use:

~~~java
Long total = value == null
    ? null
    : ((Number) value).longValue();
~~~

Returned `Number` types can vary by driver/provider, especially with SQL `NUMERIC`; `type=Long.class` does not replace understanding the DBMS's actual OUT type.

### `REF_CURSOR`

Some databases/providers support:

~~~java
sp.registerStoredProcedureParameter(
    "p_cursor",
    void.class,
    ParameterMode.REF_CURSOR);
~~~

However, **how cursor types are declared and how result sets are read** differs across providers/drivers. Some stacks require a specific class or JDBC type, and the transaction mechanism must keep the connection/cursor alive. Use this snippet only as an API diagram; when implementing for PostgreSQL/Oracle, follow your provider's documentation.

## 25. Order of reading result sets, update counts, and OUT parameters

A procedure can return **multiple result types**:

~~~text
CALL procedure
  |
  +-- Update count 1
  +-- Result set A
  +-- Update count 2
  +-- Result set B
  +-- OUT parameters
~~~

JPA provides:

- `execute()`: execute and indicate whether the first result is a result set.
- `getResultList()`: read the current result set when applicable.
- `getUpdateCount()`: read the current update count, or `-1` when not an update count.
- `hasMoreResults()`: advance to the next result and report whether it is a result set.
- `getOutputParameterValue(...)`: read OUT/INOUT parameters.

### Portability principle

For a `StoredProcedureQuery` returning both result sets/update counts and OUT parameters, **consume all result sets and update counts before reading OUT parameters** per JPA portability guidelines. Some drivers/procedures enforce restrictions on closing/traversing results.

Pseudo-flow:

~~~text
boolean resultSet = sp.execute()
loop:
    if resultSet:
        consume sp.getResultList()
    else:
        count = sp.getUpdateCount()
        if count == -1:
            break
        consume count
    resultSet = sp.hasMoreResults()
after all results:
    read OUT parameters
~~~

Note: providers can differ in how they signal "no more results" or support multiple result sets. **Do not write an infinite loop relying solely on `hasMoreResults()==false`**, since `false` can also mean "the next result is an update count."

### If the procedure returns no result set

For `reserve_stock`, which only updates and raises an exception on failure, a simple service can just call:

~~~java
sp.execute();
~~~

without complicating it with a multi-result loop. Still, if your provider requires draining/consuming update counts, follow the stack's guidance.

## 26. JPA `StoredProcedureQuery` vs JDBC `CallableStatement`

Under the hood, JPA providers typically use JDBC/drivers to execute procedure calls, yet JPA and JDBC APIs operate at different abstraction levels.

JDBC example:

~~~java
try (CallableStatement stmt =
         connection.prepareCall("{call reserve_stock(?, ?, ?)}")) {
    stmt.setLong(1, tenantId);
    stmt.setLong(2, itemId);
    stmt.setInt(3, quantity);
    stmt.execute();
}
~~~

This illustrates the **`CallableStatement` API**, without promising the `{call ...}` escape syntax is interpreted identically by the active driver for every PostgreSQL procedure/function kind.

### Why prefer `StoredProcedureQuery` when already in JPA?

- Keeps the call at the `EntityManager` layer coordinated by the transaction manager.
- Uses the standard `jakarta.persistence.StoredProcedureQuery` API.
- Allows declaring result mappings from JPA metadata.
- Reduces the risk of accidentally opening a connection outside the transaction.

### When is direct JDBC needed?

- Driver/provider has limitations with cursors, OUT params, or multiple result sets.
- Vendor-specific callable operations unsupported by JPA are needed.
- Direct access to advanced JDBC streaming/result handling is desired.

If using JDBC in the same unit of work, prove **the connection is enlisted in the active transaction**, rather than merely opening a fresh connection with the same URL.

## 27. `@NamedStoredProcedureQuery` for reusable calls

Instead of registering parameters on every call, JPA supports declaring named stored procedure queries on entity metadata:

~~~java
import jakarta.persistence.NamedStoredProcedureQuery;
import jakarta.persistence.ParameterMode;
import jakarta.persistence.StoredProcedureParameter;

@NamedStoredProcedureQuery(
    name = "InventoryItem.reserveStock",
    procedureName = "reserve_stock",
    parameters = {
        @StoredProcedureParameter(
            position = 1,
            mode = ParameterMode.IN,
            type = Long.class),
        @StoredProcedureParameter(
            position = 2,
            mode = ParameterMode.IN,
            type = Long.class),
        @StoredProcedureParameter(
            position = 3,
            mode = ParameterMode.IN,
            type = Integer.class)
    }
)
@Entity
public class InventoryItem {
    // Persistent fields already presented.
}
~~~

This is an **annotation addition** to the `InventoryItem` class in section 5, not creating a second `InventoryItem` class in the project.

Execution:

~~~java
StoredProcedureQuery sp =
    em.createNamedStoredProcedureQuery(
        "InventoryItem.reserveStock");

sp.setParameter(1, tenantId);
sp.setParameter(2, itemId);
sp.setParameter(3, quantity);
sp.execute();
~~~

### Distinguishing the two names

- `"InventoryItem.reserveStock"` is the **JPA named stored procedure query** name.
- `"reserve_stock"` is the physical routine name in the database.

Do not confuse:

~~~java
em.createNamedStoredProcedureQuery(
    "InventoryItem.reserveStock");
~~~

with:

~~~java
em.createStoredProcedureQuery("reserve_stock");
~~~

### Returned results

Named stored procedure queries can reference entity result classes or `SqlResultSetMapping` per JPA metadata and provider support. Attaching mappings does not alter transaction boundaries: the procedure must still join the caller's transaction on the right resource.

## 28. Spring Data JPA `@Procedure` and caller transactions

Spring Data JPA supports declaring stored procedures on repositories, e.g.:

~~~java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    @Procedure(procedureName = "reserve_stock")
    void reserveStock(
            Long tenantId,
            Long itemId,
            Integer quantity);
}
~~~

This is a **Spring Data-specific example**, requiring imports `org.springframework.data.jpa.repository.query.Procedure` and `org.springframework.data.jpa.repository.JpaRepository`. Parameter name/position binding, routine kind, and behavior may require `@Param` or named metadata depending on configuration and version; do not treat this snippet as portable JPA.

### The key point is not the `@Procedure` annotation

If a service:

~~~java
@Transactional
public void placeOrder(...) {
    orderRepository.save(order);
    inventoryRepository.reserveStock(...);
}
~~~

uses two repositories sharing the same `EntityManager`/resource in the service transaction, the procedure can join that transaction.

However, if the repository method is configured with `REQUIRES_NEW` or uses a different `DataSource`/transaction manager, atomicity can break. **`@Procedure` is only a routine-calling mechanism; it does not automatically choose the right transaction propagation for the business logic.**

## 29. Read-only transactions are not suitable for writing via procedures

A method:

~~~java
@Transactional(readOnly = true)
public void report(...) {
    // ...
}
~~~

in Spring can affect flush mode, JDBC connection read-only hints, and depending on the DBMS may block writes. Do not invoke an UPDATE-performing procedure from here hoping the database will allow it because "the procedure runs itself."

### Principles

- Read-only procedures: can run under a read-only transaction, while checking cursor/result handling and isolation.
- DML procedures: use a writable transaction.
- A read-only annotation **is not a standard JPA guarantee that all writes are rejected by the DB**.
- Nor does read-only mean `REPEATABLE READ` or `SERIALIZABLE`.

Separate the contract clearly: does the routine have side effects? If yes, the caller must allow side effects and manage rollback accordingly.

## 30. How do procedure errors affect transactions?

PostgreSQL procedure example:

~~~sql
RAISE EXCEPTION 'Item unavailable or insufficient stock';
~~~

When JPA calls:

~~~java
sp.execute();
~~~

the provider may translate the DB error into `PersistenceException` or a more specific exception, which frameworks may wrap/forward.

### Never catch an exception and pretend success

Wrong:

~~~java
try {
    sp.execute();
} catch (RuntimeException ex) {
    log.warn("Procedure failed, ignoring");
}

return "SUCCESS";
~~~

After an SQL error, the transaction may already be marked failed by the DB or rollback-only by the transaction manager; even if Java proceeds, commit can fail.

### PostgreSQL: transaction-aborted state

In PostgreSQL, an SQL error not handled via an appropriate transaction/savepoint mechanism puts the current transaction into an aborted state. Subsequent SQL statements receive errors stating the transaction is aborted and must roll back.

**Do not try to fix it by calling `em.flush()` again inside the failed transaction.** Roll back and open a new transaction if business rules allow retrying.

### Errors that can surface at commit time

- Optimistic lock conflict.
- Deferred constraint violation.
- Serialization failure.
- Deadlock or transaction timeout.
- JTA resource/transaction coordination failure.

Therefore, never declare an operation successful before the transaction boundary reports commit succeeded.

## 31. Rollback-only and `UnexpectedRollbackException`

In Spring, an inner method participating in an existing transaction can fail and mark the transaction rollback-only:

~~~text
Outer @Transactional
    |
    +-- Inner REQUIRED calls procedure
    |       -> exception
    |       -> transaction marked rollback-only
    |
    +-- Outer catches exception and returns normally
    |
    v
Outer attempts commit
    -> rolls back and may throw UnexpectedRollbackException
~~~

This is a safeguard: the outer caller must not mistakenly think it committed when an inner operation already demanded rollback.

### Proper handling

- If a procedure failure invalidates the unit of work, **let the error propagate** and roll back everything.
- If translating to a business error is required, translate the exception in a way that still triggers rollback (e.g., throw an unchecked domain exception or configure rollback rules).
- If continuing after an error is required, use formal savepoint/recovery supported by the DB/transaction manager rather than just catching and ignoring.

In JTA, transactions can also be marked rollback-only; check transaction status via the appropriate API/container before doing more work.

## 32. Locks, deadlocks, and procedure execution duration

A procedure can run multiple `UPDATE`/`SELECT FOR UPDATE` statements sequentially. Even though Java has **one `execute()` call**, the database can acquire multiple locks, execute many SQL statements, and wait on other transactions.

~~~text
T1: CALL reserve_stock(item A)
    -> locks A
    -> next needs lock on B

T2: CALL reserve_stock(item B)
    -> locks B
    -> next needs lock on A

=> Deadlock can occur.
~~~

### Reducing risk

- Keep transactions short; avoid network calls while holding locks.
- When updating multiple items, lock in a consistent order (e.g., ascending ID).
- Index columns used in `WHERE`/`JOIN` to shrink scan and lock ranges.
- Configure reasonable timeouts on the transaction manager, database, and driver.
- Distinguish retryable deadlocks/serialization failures from business errors like insufficient stock.
- Cap retry attempts and use backoff/jitter when appropriate.

### Query timeout is not millisecond-accurate

JPA provides the hint:

~~~java
sp.setHint("jakarta.persistence.query.timeout", 3000);
~~~

Many providers/DBMSs do not enforce every timeout hint identically. A timeout might not cut off a long routine at exactly 3 seconds due to JDBC/DBMS handling. If a timeout is contractual, verify on the real stack with monitoring and rollback plans.

## 33. Isolation levels are still determined by the database

A `CALL` inside a transaction does not make the transaction `SERIALIZABLE`:

| Isolation level | Considerations |
| --- | --- |
| `READ COMMITTED` | Statements can see newer committed versions per DBMS mechanics |
| `REPEATABLE READ` | Repeatable-read snapshots/locking vary by DBMS; does not prevent every write skew |
| `SERIALIZABLE` | Committed transactions must match a serial schedule; serialization failures may need retries |

JPA **does not define a uniform default isolation** across all DBMSs. Spring provides an `isolation` attribute on `@Transactional`, which is a framework feature applied only when the transaction manager creates/controls the transaction appropriately.

### Why can multiple UPDATEs in one procedure still break invariants?

Suppose each transaction reads the total reservations of a group and then increments a reservation on a different row. Two transactions can both observe the old total and commit under certain isolation models, exceeding the cap.

Putting a check in a procedure does not make a multi-row total check atomic just because it lives in the database. Protect the invariant with a shared lock, constraint, `SERIALIZABLE`, or an appropriate data/SQL design.

## 34. Retries must wrap the entire unit of work

When a transaction fails due to a deadlock or serialization conflict, the application may want to retry:

~~~text
Attempt 1:
    BEGIN
    persist Order
    CALL reserve_stock
    COMMIT -> serialization failure
    ROLLBACK

Attempt 2:
    BEGIN NEW transaction
    re-read item and business data
    persist Order under idempotency policy
    CALL reserve_stock
    COMMIT
~~~

**Never retry only `sp.execute()` inside the old rollback-only transaction.** Business invariants depend on both Order and stock, so retries must restart a safely repeatable unit of work.

### Classifying errors

| Error | Auto-retry? |
| --- | --- |
| Actual out of stock | Usually **no**; return business conflict |
| Item missing / wrong tenant | No; handle validation/authorization |
| Deadlock | May retry entire transaction with bounded attempts |
| Serialization failure | May retry entire transaction with bounded attempts |
| Connection lost during commit with unknown outcome | Must verify status/idempotency; do not retry blindly |
| SQL syntax / missing procedure | No; deployment bug |
| Unique idempotency key violation | Can query prior request status to return previous result |

### Backoff and limits

Unbounded retries under high load can worsen contention. Configure maximum attempts, backoff/jitter, and monitor conflict rates.

## 35. Idempotency: preventing double stock deduction

A transaction protects **one execution**, not two requests with the same intent:

~~~text
Client POST /orders
  -> transaction commits successfully
  -> response lost on network
Client retries POST /orders
  -> second transaction also commits
  -> stock deducted again
~~~

This is an **idempotency** problem, separate from rollback.

One solution is a unique request key scoped per tenant:

~~~sql
ALTER TABLE purchase_orders
ADD COLUMN request_key VARCHAR(100);

ALTER TABLE purchase_orders
ADD CONSTRAINT uq_order_tenant_request
UNIQUE (tenant_id, request_key);
~~~

In production, `request_key` should be required with a defined lifecycle policy rather than arbitrarily nullable as in the illustrative `ALTER`.

### Intentional idempotent flow

1. Client sends a stable idempotency key for **the same request**.
2. Service checks/records the key in the transaction guarded by a unique constraint.
3. If it is a new request, create the Order and CALL `reserve_stock`.
4. Commit Order, key processing state, and stock together.
5. If it is a duplicate request, look up state and return the matching previous outcome instead of calling again.

Do not merely write:

~~~text
SELECT COUNT(*) WHERE request_key=...
if count=0 then INSERT
~~~

thinking it is safe against two concurrent transactions. The database `UNIQUE` constraint is the critical safeguard; the application must handle conflicts and return consistent semantics.

## 36. Do not invoke HTTP/email inside procedures or long transactions

Some procedures can invoke extensions, network services, or external systems outside the database. Yet a database transaction **cannot roll back an already-sent email or HTTP request**.

Bug example:

~~~text
BEGIN
  persist Order
  CALL reserve_stock
  sendEmail("Order confirmed")
  COMMIT -> fails

Email was sent, yet Order did not commit.
~~~

### Transactional outbox

A common option:

~~~text
BEGIN
  INSERT order
  CALL reserve_stock
  INSERT outbox_event(OrderReserved)
COMMIT

Separate worker:
  reads committed outbox
  publishes message
  retries if needed
~~~

Order, stock, and **the intent to emit an event** commit together in the database; broker publishing happens afterward with idempotent consumers and retry logic.

If a procedure makes HTTP calls internally or uses an autonomous transaction to log events, re-evaluate atomicity boundaries. **Never ascribe database ACID guarantees to external side effects.**

## 37. With multiple databases, is `@Transactional` alone enough?

Suppose:

~~~text
JPA Order -> Database A
Stock procedure -> Database B
~~~

If using two transaction managers or two connections without XA coordination:

~~~text
Commit A succeeds
Commit B fails
=> inconsistent state across the two systems
~~~

JTA/XA can coordinate certain transactional resources when drivers, datasources, and transaction managers are configured for it, though with real overhead and practical limits.

Without distributed transactions, design patterns such as sagas, outbox, reservation states, compensation, and idempotency instead of claiming one `@Transactional` commits atomically across arbitrary systems.

### Choosing by requirement

| Architecture | Mechanism typically needed |
| --- | --- |
| JPA + procedure in **one DB** | One transaction manager, one enlisted DB resource |
| JPA + JDBC on same DB | Verify same transaction-bound connection/resource |
| Two DBs with XA support | JTA/XA when atomicity is required and infrastructure supports it |
| Two microservices over HTTP | Saga/outbox, idempotency, compensation |
| Database + message broker | Outbox or proper transaction coordination |

No `StoredProcedureQuery` API turns a distributed system into a single ACID transaction.

## 38. Stored procedures and data access rights

In the `reserve_stock` example:

~~~sql
WHERE id = p_item_id
  AND tenant_id = p_tenant_id
  AND available >= p_quantity
~~~

The tenant condition must come from a trusted source in the application. Do not rely solely on a client-supplied item ID.

### Procedure privileges

DBMSs manage `EXECUTE` grants, and sometimes procedures execute under owner/definer or caller/invoker privileges. This creates major security differences:

- A procedure may access tables the caller cannot `SELECT` directly.
- A procedure may bypass row-level security policies if privileges are misconfigured.
- A routine with `SECURITY DEFINER` or equivalent must strictly validate inputs.
- Native SQL, procedures, and JPQL provider filters do not automatically share the same tenant policy.

Never allow clients to pass arbitrary raw SQL, procedure names, or schema names without a strict whitelist.

### Enforce authorization at the proper layers

The application checks user/tenant, the procedure enforces business preconditions, and the database applies constraints/RLS as appropriate. These layers reinforce one another.

## 39. Observing SQL and transaction logs

When debugging "procedure ran but data isn't visible" or "rollback didn't undo the update," inspecting the right signals isolates the issue:

- Request transaction ID or correlation ID.
- Begin/commit/rollback boundaries from the transaction manager.
- SQL INSERT/UPDATE emitted by JPA before/after flush.
- Timestamp of CALL and parameter list (masked if sensitive).
- Which connection/resource was used by JPA vs the procedure.
- `SQLSTATE`/error code from the DBMS (not just a generic framework message).
- Row locks, deadlocks, timeouts, or wait events.
- Entity state after CALL and after refresh.
- DB state observed in a fresh transaction **after commit/rollback**.

### Avoiding false conclusions from logs

1. Seeing `CALL reserve_stock` in logs does not prove commit succeeded.
2. Seeing `UPDATE inventory_items` inside a procedure does not prove other transactions can see the data yet.
3. Seeing a Java entity still hold `available=20` after CALL does not prove the DB still has 20.
4. Seeing an exception at commit does not necessarily mean the bug originated in the last SQL statement.
5. Querying with an SQL tool on a separate connection may read a different snapshot.

## 40. Integration test: JPA rollback must undo procedure effects

This is the most important test in this lesson.

### Scenario

Initial stock:

~~~text
InventoryItem#10:
  available = 20
  version = 0

purchase_orders: no test orders yet
~~~

Inside a transaction:

1. Persist a `PurchaseOrder` with `quantity=5`.
2. Flush so INSERT runs.
3. `CALL reserve_stock(tenant, item=10, quantity=5)`.
4. **Intentionally throw an error** after CALL before commit.
5. Roll back.

Then use a **new `EntityManager`/transaction** to verify:

~~~text
InventoryItem#10.available = 20
No new PurchaseOrder exists
Version was not committed incremented
~~~

### Integration test pseudocode

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    InventoryItem item =
        em.find(InventoryItem.class, 10L);

    PurchaseOrder order =
        new PurchaseOrder(tenantId, item, 5);
    em.persist(order);
    em.flush();

    reserveStock(em, tenantId, 10L, 5);

    throw new IllegalStateException(
        "Test rollback after CALL");
} catch (IllegalStateException expected) {
    if (tx.isActive()) {
        tx.rollback();
    }
} finally {
    em.close();
}

// Open a new EntityManager to read committed state.
EntityManager verify = emf.createEntityManager();
try {
    InventoryItem fresh =
        verify.find(InventoryItem.class, 10L);

    if (fresh.getAvailable() != 20) {
        throw new AssertionError(
            "Did the procedure commit outside the transaction?");
    }

    // Use a COUNT query for the test Order by known request key/ID
    // to confirm the Order insert was also rolled back.
} finally {
    verify.close();
}
~~~

This is a sketch; in a real project, use JUnit/assertions, isolated test fixtures, and do not catch every `IllegalStateException` from any source as if it were the intentional test exception. A thorough test distinguishes the deliberate test exception from CALL failures and also verifies Order count by request identifier.

### Why use a new `EntityManager`?

To avoid reading stale managed state in the rolled-back context. Database rollback **does not revert Java field setters** on modified objects. A fresh context verifies committed database state reliably.

## 41. Integration test: successful commit

Opposite scenario:

~~~text
BEGIN
  persist Order qty=5
  flush
  CALL reserve_stock qty=5
  refresh inventory item
  mark order RESERVED
COMMIT
~~~

Verify in a fresh context:

- Order exists with status `RESERVED`.
- Stock decreased from 20 to 15.
- Version incremented per the defined protocol.
- No two Orders share the same idempotency key if the constraint is configured.
- An operation for another tenant cannot access or alter the current tenant's item.

If reading immediately from an asynchronous read replica to verify, you might see stale data even though the primary commit succeeded. Integration tests should read from the appropriate database/resource for the verification goal.

## 42. Integration test: insufficient stock and two competing transactions

### Insufficient stock

Stock is 3; call reserve `quantity=5`:

~~~text
BEGIN
  persist Order
  CALL reserve_stock(5) -> procedure raises error
ROLLBACK

Expected:
  available = 3
  no committed Order
~~~

### Two concurrent requests reserving stock

Stock is 5:

~~~text
T1: BEGIN; CALL reserve_stock(4)
T2: BEGIN; CALL reserve_stock(4)
T1: COMMIT
T2: conflict / insufficient stock / retry per DBMS
~~~

Expected: **two transactions never both reserve 4 leaving `available` negative**.

When testing concurrency:

- Use **two `EntityManager`s, two transactions, two connections**.
- Synchronize milestones with barriers/latches in the test harness rather than arbitrary `sleep` calls.
- Ensure the pool has enough connections for both transactions.
- Set timeouts so tests cannot hang indefinitely on locks.
- Assert final invariants and exception/rollback behavior.

Never share one `EntityManager` instance across two threads; JPA `EntityManager` is not designed for concurrent access.

## 43. Common errors when coordinating procedures with transactions

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Order rolls back yet stock was deducted | Procedure used another connection/transaction or self-committed | Run on same resource; remove independent commit |
| Procedure does not see newly persisted Order | Entity still pending in context | Flush before CALL when data dependency exists |
| CALL succeeds yet Java `item.available` unchanged | Managed entity is stale | Refresh right entity or clear/reload |
| After CALL, commit reports optimistic lock conflict | Procedure bumped version while entity kept old version | Refresh after CALL; align write ownership |
| Procedure ignores `@Version` | Native UPDATE does not auto-increment/check version | Apply consistent versioning convention |
| `execute()` returns false and code reports failure | Confused boolean with success flag | Never use `execute()` as a success flag |
| Spring `@Transactional` has no effect | Self-invocation or non-proxied call | Verify real boundary and proxy setup |
| Outer rolls back yet inner still commits | `REQUIRES_NEW` or separate resource | Use `REQUIRED`/same transaction for atomicity |
| CALL fails in read-only TX | Read-only transaction/datasource | Use writable transaction for DML |
| Postgres reports transaction aborted after error | Kept using failed TX | Roll back, fresh transaction; savepoints where supported |
| OUT parameter read wrong or unreadable | Result sets/update counts unconsumed, driver limit | Read per contract; verify provider |
| `REF_CURSOR` fails when TX ends | Cursor/connection lifecycle | Consume cursor while transaction is valid |
| JPA `EntityTransaction` error on JTA | Wrong transaction API | Let container/JTA manager own boundary |
| `JdbcTemplate` procedure fails to roll back with JPA | Not sharing transaction-bound `DataSource`/connection | Verify enlistment/transaction manager |
| Multiple tenants edit same item | Missing tenant check in service/procedure | Scope by tenant at every layer |
| Retry deducts stock twice | Blind retry after ambiguous commit outcome | Idempotency key and outcome check |
| Procedure deadlocks across multiple items | Inconsistent lock ordering across requests | Lock in consistent order; bounded retries |
| `EntityManager.clear()` discards pending changes | Cleared before flushing | Intentional flush/sync; avoid mechanical `clear` |
| SQL UPDATE seen in logs yet API returns stale state | Uncommitted, stale context, snapshot, or replica | Distinguish visibility layers |
| Database rolls back yet email was sent | External non-DB side effect | Outbox/idempotency/compensation |
| Procedure updates yet row count is wrong | Wrong SQL aggregate or OUT param | Check SQL and result handling, not just mapping |
| Stored procedure reports success even though business work skipped | Routine swallowed error or returned status code Java ignored | Define OUT/status contract and validation |

## 44. Designing a procedure contract for clear transaction coordination

A procedure used in a JPA service should have an **explicit contract**:

1. **Name and schema:** which procedure, are there signature overloads?
2. **Routine kind:** procedure vs function, how does the DBMS support `CallableStatement`?
3. **Input types:** parameter order/names, nullability, enum/date/money mapping?
4. **Output types:** OUT/INOUT, result sets, update counts, error codes?
5. **Side effects:** which tables receive INSERT/UPDATE/DELETE?
6. **Transaction semantics:** does it self-COMMIT/ROLLBACK or use autonomous transactions?
7. **Concurrency:** which rows are locked, lock order, retryable errors?
8. **Versioning:** does it increment/check optimistic version?
9. **Idempotency:** is repeating the same request safe?
10. **Security:** `EXECUTE` privileges, tenant/ACL, RLS/definer rights?
11. **Performance:** runtime, indexes, batch size, timeout.
12. **Persistence context:** which entities become stale after CALL; should adapter refresh/clear?
13. **Observability:** correlation ID, audits, `SQLSTATE`, error mapping.
14. **Testing:** rollback tests, concurrency tests, null/OUT/result-set tests on real DBMS.

### Proposed contract for `reserve_stock`

~~~text
Routine: reserve_stock(tenant_id, item_id, quantity)
Input:
  tenant_id: positive BIGINT, trusted tenant context
  item_id: positive BIGINT
  quantity: positive INTEGER
Precondition:
  item belongs to tenant
  available >= quantity
Success:
  available decreases exactly by quantity
  version increments by one
  no transaction COMMIT inside routine
Failure:
  raises database exception when condition not met
  caller rolls back entire unit of work
Concurrency:
  atomic conditional UPDATE on inventory row
  DB locks/isolation apply
Caller:
  owns transaction
  flushes pending data when needed
  refreshes affected managed InventoryItem before reuse
~~~

Such a contract lets code reviewers immediately see **the responsibilities of the service, JPA adapter, and procedure** instead of guessing from raw SQL.

## 45. Investigation workflow when a JPA + procedure flow fails

Order of investigation:

1. Check transaction boundaries: who begins and commits/rolls back?
2. Check whether `EntityManager` and the procedure call share the same resource/transaction.
3. Check whether `@Transactional` actually activated (proxy, propagation, manager).
4. Check whether the procedure has internal commit/rollback, autonomous transactions, or external side effects.
5. Check whether JPA state was flushed before CALL if the procedure needed to read it.
6. Check whether routine SQL uses the right tenant/PK and business conditions.
7. Check whether an exception was swallowed or converted into "success."
8. Check whether the transaction became rollback-only/aborted after an error.
9. Check whether managed entities are stale after the procedure.
10. Check versioning/locking and concurrency against other transactions.
11. Inspect data **after commit/rollback using a fresh transaction**.
12. Verify the actual connection/session via authorized logs/metrics rather than assuming from `DataSource` names.

### Decision diagram

~~~text
Procedure runs with a JPA unit of work?
              |
              v
Active transaction on the right resource?
       |                  |
      No                 Yes
       |                  |
       v                  v
Fix transaction      Does JPA have pending state
boundary/enlistment   procedure must read?
                         |          |
                        Yes        No
                         |          |
                         v          |
                   Intentional flush|
                         +----------+
                         |
                         v
             Does procedure self-commit?
                    |          |
                   Yes        No
                    |          |
                    v          v
             Change contract CALL in TX
                    |          |
                    +----------+
                         |
                         v
             Procedure updates managed entity?
                    |          |
                   Yes        No
                    |          |
                    v          |
             Proper refresh/clear
                    +----------+
                         |
                         v
             Commit or roll back at caller
~~~

## 46. Practice exercises

### Exercise 1 — Does CALL need a transaction?

A service needs to persist an `Order` and CALL `reserve_stock`, ensuring both commit or roll back together. Should the repository commit the CALL on its own, or should the transaction boundary sit at the service?

**Hint:** the service/transaction manager should own one transaction spanning both operations.

### Exercise 2 — Flush before procedure

A service calls `em.persist(order)` and immediately CALLs a procedure that inspects the newly created `Order`. Why might the procedure not see the `Order` yet?

**Hint:** `Order` may still be pending in the persistence context. Flush inside the same transaction when the procedure depends on that data.

### Exercise 3 — Flush differs from commit

After `em.flush()`, transaction A has not committed yet. Must transaction B see the new `Order`?

**Hint:** no. Visibility is determined by DB isolation and commit.

### Exercise 4 — Boolean from `execute`

`StoredProcedureQuery.execute()` returns `false` for an UPDATE-only procedure. Does that prove the procedure failed?

**Hint:** no. The boolean indicates whether the first result is a result set, not a success flag.

### Exercise 5 — Stale entity

Managed `InventoryItem` has `available=20`. CALLing the procedure reduces it to 15. Why might the getter on the managed entity still return 20?

**Hint:** the procedure modified the DB directly without updating Java fields in the persistence context. Consider `refresh`.

### Exercise 6 — Refresh losing pending state

Before CALL, the service edited an unflushed managed field; after CALL, it calls `em.refresh(item)`. What is the risk?

**Hint:** `refresh` can overwrite the entity's pending state. Flush/coordinate field ownership intentionally.

### Exercise 7 — Version

A procedure updates `available` without incrementing `version`. How does this affect optimistic locking in other JPA transactions?

**Hint:** they may fail to detect the native write as expected. Standardize the versioning protocol.

### Exercise 8 — `REQUIRED` vs `REQUIRES_NEW`

Why can a procedure invoked via a `REQUIRES_NEW` method commit stock even when the outer Order transaction rolls back?

**Hint:** the independent inner physical transaction commits before the outer transaction.

### Exercise 9 — Self-invocation

In Spring, `this.reserveStock()` calls a `@Transactional` method. Does it always create a transaction per the annotation?

**Hint:** not in the standard proxy model; the call bypasses the proxy.

### Exercise 10 — JTA

A JTA-managed `EntityManager` is participating in a container transaction. Should you call `em.getTransaction().begin()` before the procedure?

**Hint:** no. The container/JTA manager owns the transaction boundary.

### Exercise 11 — Separate connection

JPA uses connection A inside a transaction; a helper opens a new `DriverManager.getConnection()` with `autoCommit=true` to run CALL. When the outer transaction rolls back, is the procedure UPDATE guaranteed to undo?

**Hint:** no. It can be a completely separate transaction.

### Exercise 12 — Self-committing procedure

A PostgreSQL procedure containing `COMMIT` is CALLed inside an application's explicit transaction block. Can you assume it commits only a "nested transaction"?

**Hint:** no. PostgreSQL restricts transaction control inside `CALL` within an explicit transaction block; adjust the procedure contract.

### Exercise 13 — Oracle autonomous transaction

A procedure uses an autonomous transaction to write a log and commits separately. Does an outer rollback delete that log?

**Hint:** no. It is an independent transaction; clarify whether the log records an "attempt" or a "success."

### Exercise 14 — OUT parameter

A procedure returns result sets/update counts and an OUT parameter. Which reading order improves portability?

**Hint:** read/consume result sets and update counts first, then retrieve OUT parameters.

### Exercise 15 — Ref cursor

A procedure returns a `REF_CURSOR`, and the service closes the transaction/connection before iterating the cursor. Why can this fail?

**Hint:** the cursor can depend on transaction/connection/provider lifetimes.

### Exercise 16 — Retry

A transaction fails at commit due to a serialization failure after CALL. Should you retry just the CALL on the old `EntityManager`?

**Hint:** no. Roll back, open a fresh context/transaction, and re-execute the full read–validate–write flow if retry is safe.

### Exercise 17 — Idempotency

A client misses the response even though the Order transaction committed, and resends the request. Does one database transaction automatically prevent deducting stock twice?

**Hint:** no. You need an idempotency key and a unique constraint/status record.

### Exercise 18 — Two resources

Orders live in DB A; the procedure lives in DB B. Does a single `@Transactional` method guarantee committing both atomically?

**Hint:** no. You need coordinated transaction managers/resources (e.g., XA/JTA where appropriate) or saga/outbox patterns.

### Exercise 19 — Testing rollback

Write a test: persist Order, CALL `reserve_stock`, intentionally throw an exception, then roll back. Afterward, what data should be checked with a fresh `EntityManager`?

**Hint:** verify the Order does not exist and `available`/`version` are unchanged after the committed rollback.

### Exercise 20 — Query result vs transaction success

A procedure returns OUT `status = "OK"` yet the transaction commit fails afterward. Should the API return success solely based on the OUT status?

**Hint:** no. OUT describes procedure execution; the unit of work's outcome depends on commit.

## 47. Quick reference table

| Question | Practical rule |
| --- | --- |
| Who commits when a procedure is called from a service? | The outer transaction boundary |
| Should a procedure self-`COMMIT`? | No if atomicity with JPA is needed, unless by specialized design |
| Must JPA pending state be read by the procedure? | Flush before CALL when dependency exists |
| Did the procedure alter a row with a managed entity? | Refresh the entity or clear/reload intentionally |
| Does `execute() == false` mean failure? | No; it may simply mean no initial result set |
| Use `REQUIRED` to join outer TX? | Yes in Spring when proxy and manager are properly configured |
| Use `REQUIRES_NEW` for atomic Order + Stock? | Usually no; it can commit independently |
| Call `getTransaction()` on a JTA `EntityManager`? | No; use the container/transaction manager |
| Procedure uses another autoCommit connection? | Risks failing to roll back with JPA |
| Oracle autonomous transaction? | Commits independently from outer TX |
| Procedure updates a `@Version` row? | Must update/check version per consistent protocol |
| SQL error in procedure—keep using old TX? | Not by default; roll back or use supported savepoint/recovery |
| Does an OUT parameter guarantee commit? | No |
| Retry deadlock/serialization failure? | May retry **an entire new transaction**, bounded |
| Client retries after lost response? | Use idempotency, not transactions alone |
| DB + email/message in one transaction? | Not by default; use outbox/coordination |
| `StoredProcedureQuery` with multiple result sets? | Traverse results/update counts and OUT per contract |
| How to verify atomicity? | Integration tests for commit, rollback, concurrency on real DBMS |

## Conclusion

**Coordinating stored procedures with an active transaction** is not merely creating a `StoredProcedureQuery` and calling `execute()`. The core concerns are **who owns the transaction**, whether the procedure joins the right resource, whether JPA changes were flushed when the procedure needs to read them, and whether managed entities are resynchronized after direct SQL.

For an atomic business flow, the service or transaction manager should **begin/join a transaction, execute both JPA operations and procedures in the same scope, and then commit or roll back everything together**. A procedure should not self-commit when its work must roll back with the caller. `em.flush()` sends pending SQL without committing; `em.refresh()` or `em.clear()` resolves stale state after a procedure without changing isolation or performing rollback. `@Version`, locks, constraints, retries, and idempotency must be designed consistently because procedures can update data outside dirty checking.

Always distinguish **participating transactions** from **independent transactions**, **successful procedure execution** from **successful transaction commit**, and **state inside managed entities** from **modified data in the database**. When these boundaries are explicit in contracts, code, and integration tests, JPA and stored procedures can work together safely inside the same unit of work without unexpected commits or rollbacks.
