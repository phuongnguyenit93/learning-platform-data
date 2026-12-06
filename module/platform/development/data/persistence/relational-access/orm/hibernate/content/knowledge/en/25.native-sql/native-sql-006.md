# Synchronizing the Context Before or After SQL Outside Entity Tracking

## 1. The Problem: The Database Changed, But the Entity in Java Has Not

In Hibernate ORM/Jakarta Persistence (JPA), most routine operations run through **managed entities**:

~~~java
InventoryItem item = entityManager.find(InventoryItem.class, itemId);
item.reserve(3);
~~~

When an entity is managed in the **persistence context**, Hibernate tracks its state and emits SQL UPDATEs on `flush`. The application code does not necessarily call SQL UPDATE directly.

However, an application can also modify the database through paths **outside per-entity dirty checking**:

- `EntityManager.createNativeQuery(...).executeUpdate()`: native SQL UPDATE/DELETE/INSERT.
- `Session.createNativeMutationQuery(...)` or the corresponding native-query API in your Hibernate version.
- `Session.doWork(...)` or plain JDBC.
- `JdbcTemplate`/jOOQ/MyBatis executing SQL in the application.
- Stored procedures, database triggers, FK `ON DELETE CASCADE`.
- JPQL/HQL **bulk** UPDATE/DELETE.
- Another transaction or another system modifying the same record.

After such operations, the two worlds can diverge:

~~~text
Java / Hibernate Session
    +------------------------------+
    | Persistence context (L1)     |
    | InventoryItem#42.quantity=8  |
    | InventoryItem#42.version=5   |
    +------------------------------+
                   |
                   | direct native UPDATE,
                   | does not update managed object
                   v
Database transaction
    +------------------------------+
    | inventory_items#42           |
    | quantity=5, version=6        |
    +------------------------------+
~~~

Hibernate cannot arbitrarily infer every data change made by external SQL and automatically patch all managed Java objects. Therefore, distinguish two synchronization directions:

1. **Before running SQL outside entity tracking:** consider `flush()` to push pending persistence-context changes to the database so subsequent SQL reads/writes against state already written in the transaction.
2. **After SQL has modified the database:** consider `refresh()`, `clear()`, `detach()`, or a fresh context/transaction so stale managed state is not reused.

**Quick rule of thumb: `flush` is Java -> database; `refresh` is database -> one managed entity; `clear` stops the persistence context from managing all current entities.** These three operations are not interchangeable.

This lesson belongs to the **Native SQL** chapter of the **Data Persistence Relational Access ORM Hibernate** module, focusing on the boundary between native/JDBC SQL and the persistence context.

## 2. Three Layers of State to Distinguish

### 2.1. Persistence Context: First-Level Cache and Identity Map

The persistence context lives inside `EntityManager` or Hibernate `Session`. For a given entity type and identifier, it normally keeps one managed instance within the context:

~~~java
InventoryItem first = entityManager.find(InventoryItem.class, 42L);
InventoryItem second = entityManager.find(InventoryItem.class, 42L);

System.out.println(first == second); // true in the same persistence context
~~~

The second `find` can return the already-managed object without querying the database again. This is useful for identity, dirty checking, and internal graph consistency; it also explains why a loaded entity can keep old values after the database changes.

The persistence context does not automatically detect every database change. It only knows about changes flowing through the entity lifecycle or synchronization calls made by the application/provider.

### 2.2. Database Transaction and Executed SQL

The database manages rows, foreign keys, locks, isolation levels, triggers, and commit/rollback.

When Hibernate calls `flush()`, pending SQL is sent within the transaction, but **that does not mean it has committed**. Whether another transaction sees those changes depends on isolation/commit.

Conversely, when a native SQL UPDATE runs in the **same transaction**, the database has modified the row per that SQL statement, while the persistence context may still hold stale entity state.

### 2.3. Second-Level Cache and Query Cache

Beyond the first-level context, a project may enable:

- **Second-level cache (L2):** caches entity/collection data across Sessions.
- **Query cache:** caches query results per Hibernate's caching mechanism.

`entityManager.clear()` clears only the **current first-level persistence context**; it does not automatically clear all entries in L2 or query caches. When data is altered by an independent JDBC client, stored procedure, or non-ORM system, shared caches may need a dedicated invalidation policy.

### 2.4. The Same Row Can Have Multiple “Current Values”

| Where Observed | Value Visible | Reason |
|---|---|---|
| Managed entity getter | Current Java snapshot/field | Entity was loaded before native UPDATE |
| `EntityManager.find` in same context | Same stale managed instance | Identity map/L1 |
| Native scalar SELECT on same connection/transaction | Database value after SQL execution | SQL reads DB directly |
| `refresh(managedEntity)` | DB state per transaction visibility | ORM reloads entity |
| Fresh EntityManager/Session | State returned by DB/cache per transaction | New context, though L2/cache policy still matters |

Never conclude “the entity getter is the final truth in the database” right after running a native SQL statement.

## 3. Running Example: Inventory and Direct SQL Updates

Suppose a table stores inventory:

~~~sql
CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    available_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_nonnegative_quantity CHECK (available_quantity >= 0)
);
~~~

Entity:

~~~java
package com.example.inventory;

import jakarta.persistence.*;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    private Long id;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    private long version;

    protected InventoryItem() {}

    public Long getId() {
        return id;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public long getVersion() {
        return version;
    }

    public void restock(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        this.availableQuantity = Math.addExact(
            this.availableQuantity, amount
        );
    }
}
~~~

In the examples, assume ID `42` exists with `available_quantity = 10` and `version = 3`.

### 3.1. Updating via Managed Entity

~~~java
InventoryItem item = entityManager.find(InventoryItem.class, 42L);
item.restock(5);

// Hibernate is not required to send UPDATE immediately during restock().
entityManager.flush();
~~~

Illustrative SQL:

~~~sql
UPDATE inventory_items
SET available_quantity = 15,
    version = 4
WHERE id = 42
  AND version = 3;
~~~

Exact SQL depends on mapping/version/dialect. With `@Version`, Hibernate typically includes the version in the optimistic locking condition of entity-level updates.

### 3.2. Updating via Native SQL

~~~java
int count = entityManager.createNativeQuery(
    """
    UPDATE inventory_items
       SET available_quantity = available_quantity - ?,
           version = version + 1
     WHERE id = ?
       AND available_quantity >= ?
    """
)
.setParameter(1, 2)
.setParameter(2, 42L)
.setParameter(3, 2)
.executeUpdate();
~~~

The SQL runs directly on the database. It does not invoke `item.restock()` and does not automatically modify fields of a managed `InventoryItem`.

The example SQL increments `version` **explicitly** so other optimistic-locking transactions do not silently overwrite it. Whether to increment version must be designed per business rules; it is not automatic for arbitrary native UPDATEs.

If `count == 0`, either the record does not exist or inventory is insufficient; the application must return the appropriate business outcome and never assume the row was definitely updated.

## 4. Problem A: Unflushed Context When SQL Needs to Read Pending Changes

Consider a transaction performing:

~~~java
@Transactional
public BigDecimal updateAndReadTotal(Long itemId) {
    InventoryItem item = entityManager.find(
        InventoryItem.class, itemId
    );

    item.restock(5);

    Object value = entityManager.createNativeQuery(
        "select available_quantity from inventory_items where id = ?"
    ).setParameter(1, itemId)
     .getSingleResult();

    return new BigDecimal(value.toString());
}
~~~

Key detail: `item.restock(5)` mutates the Java object. Whether Hibernate auto-flushes before the native SELECT **depends on the API, flush mode, synchronization info, and version**. You cannot assume a native SELECT is guaranteed to see new state simply because the setter ran.

### 4.1. Explicit Flush When Ordering Must Be Guaranteed

~~~java
@Transactional
public int restockAndReadFromSql(Long itemId, int amount) {
    InventoryItem item = entityManager.find(
        InventoryItem.class, itemId
    );

    item.restock(amount);

    // Push pending changes to the DB within the current transaction.
    entityManager.flush();

    Number quantity = (Number) entityManager.createNativeQuery(
        "select available_quantity from inventory_items where id = ?"
    ).setParameter(1, itemId)
     .getSingleResult();

    return quantity.intValue();
}
~~~

This **explicitly expresses the order**: modify entity -> flush -> native SELECT.

Notes:
- `flush()` does not commit.
- `flush()` requires an appropriate active transaction when sending data modifications.
- If an entity has constraint or optimistic-locking errors, the exception can surface right at flush.
- `flush()` can send **all** pending SQL in the context, not only the SQL for `item`.
- If the native SQL uses a **different connection/transaction**, flushing the current context does not ensure the other transaction sees uncommitted changes.

### 4.2. Timeline When SQL Depends on Pending Entity Changes

~~~text
T0: DB quantity = 10
T1: em.find(Item#42)                Java quantity = 10
T2: item.restock(5)                Java quantity = 15; DB may still = 10
T3: em.flush()                     UPDATE executes; DB in transaction = 15
T4: native SELECT quantity         sees 15 on same transaction/connection
T5: transaction commit             changes durably committed
~~~

If T3 is omitted, auto-flush may or may not happen depending on the mechanism. Whenever correctness requires SQL to see fresh changes, mandate an explicit flush or synchronization verified by tests.

### 4.3. How Does Auto-Flush Differ Between `EntityManager` and Hibernate `Session`?

With `FlushModeType.AUTO`, JPA requires changes affecting query results to be appropriately reflected before the query executes, though the provider chooses how to ensure it.

Hibernate exhibits API/version differences:
- Native SQL run via **JPA `EntityManager`** in `AUTO` mode often triggers a pre-query flush through Hibernate's JPA integration.
- Native SQL run via **Hibernate `Session`** may not auto-flush if Hibernate does not know which tables the query depends on and lacks synchronization metadata.
- `COMMIT`, `MANUAL`, or other flush modes alter flush timing and can yield stale query results if developers assume `AUTO`.
- Hibernate offers native-query synchronization APIs to declare query spaces/entities for certain execution paths.

Therefore, rather than memorizing “native SQL always auto-flushes” or “native SQL never auto-flushes,” **check your exact version/API/flush mode** and call `flush()` explicitly whenever ordering is a correctness requirement.

## 5. Problem B: Entity Remains Stale After Native UPDATE

Consider the following in the same persistence context:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class, 42L
);

int before = item.getAvailableQuantity();  // Example: 10

entityManager.createNativeQuery(
    """
    update inventory_items
       set available_quantity = available_quantity - 2,
           version = version + 1
     where id = ?
       and available_quantity >= 2
    """
).setParameter(1, 42L)
 .executeUpdate();

int after = item.getAvailableQuantity();
~~~

**Never assume `after == 8`.** The getter can still return `10` because native UPDATE bypasses setters/dirty checking on the loaded Java object. Even another `find(InventoryItem.class, 42L)` in the same context can return that same instance.

### 5.1. Refreshing a Single Managed Entity

~~~java
entityManager.refresh(item);

int quantity = item.getAvailableQuantity(); // Based on reloaded state.
long version = item.getVersion();
~~~

`refresh` requires the entity to still be managed and the row to still exist/be visible under transaction isolation. It reloads state from the database and updates the object. Note:

- **Unflushed** Java changes on the refreshed entity can be **overwritten**.
- If the row was deleted outside the ORM, `refresh` may throw an exception.
- If another transaction modified data while current isolation preserves an old snapshot, `refresh` is **not guaranteed** to see commits from the other transaction.
- Refreshing one entity does not automatically update DTOs, other objects, or independent collection caches.

### 5.2. Timeline When SQL Modifies the DB After an Entity Was Loaded

~~~text
T0: DB quantity = 10, version = 3
T1: em.find(Item#42)              managed Item quantity=10, version=3
T2: native UPDATE -2, version+1   DB quantity=8, version=4
T3: item.getAvailableQuantity()   may still =10 (stale)
T4: em.refresh(item)              managed Item quantity=8, version=4
T5: item.getAvailableQuantity()   8
T6: commit                        commits DB changes in transaction
~~~

### 5.3. Clearing the Whole Context When Many Entities Are Affected

If native SQL modifies thousands of rows, refreshing each entity individually is impractical. You can use context boundaries:

~~~java
entityManager.flush(); // If there are managed changes to preserve.
int affected = entityManager.createNativeQuery(
    "update inventory_items set available_quantity = 0 where id in (?,?,?)"
)
.setParameter(1, 101L)
.setParameter(2, 102L)
.setParameter(3, 103L)
.executeUpdate();

entityManager.clear();

InventoryItem reloaded =
    entityManager.find(InventoryItem.class, 101L);
~~~

After `clear()`, all previously managed entities become **detached**. Any Java references held to old objects do not update automatically; you must use the newly loaded instances.

`clear()` has a very wide blast radius: it detaches not only the items just updated. If there are unflushed changes to keep, clearing can prevent them from being persisted. Service designs should separate transaction/context boundaries rather than calling `clear` arbitrarily inside a long business flow.

### 5.4. Detaching a Single Entity

~~~java
entityManager.detach(item);

InventoryItem fresh =
    entityManager.find(InventoryItem.class, item.getId());
~~~

`detach()` removes only that specific entity from the persistence context (plus cascade-detach if mapped). It does **not** update the old object. Under another context or specific cache configuration, `find` may hit the L2 cache; if updated outside Hibernate, consider L2 invalidation.

## 6. Synchronization Toolkit: `flush`, `refresh`, `clear`, `detach`

| Tool | Direction of Effect | When to Use | What It Does NOT Do |
|---|---|---|---|
| `entityManager.flush()` | Managed changes -> DB in transaction | Before SQL that must read/write based on pending changes | Does not commit, does not reload managed objects |
| `entityManager.refresh(entity)` | DB -> one managed entity | After native update/trigger when fresh state of one entity is needed | Does not refresh whole context; may overwrite local pending changes |
| `entityManager.clear()` | Detach all managed entities from L1 | After bulk/native SQL affecting many rows, to start reading fresh | Does not commit, does not clear L2; may discard pending changes |
| `entityManager.detach(entity)` | Detach one object | Stop managing a single entity and reload later | Does not modify database, does not reload old object |
| Close context and open a new one | End old identity map | Clear use-case/transaction boundaries | Does not automatically make L2 cache fresh |
| L2/query cache eviction | Selectively clear shared caches | Data modified outside Hibernate cache tracking | Does not change managed state in open L1 contexts |

**Do not call `refresh` when you mean “flush.” Do not call `flush` when you mean “reload.” Do not treat `clear` like a commit.**

### 6.1. Common Ordering Rule

When combining entity updates and native SQL in the **same transaction**:

~~~text
[Managed changes to keep]
           |
           v
       em.flush()
           |
           v
   [Native SQL/JDBC DML]
           |
           v
     +-----------------+
     | Need fresh      |
     | entities?       |
     +-----------------+
         |         |
    one entity    many entities / bulk
         |         |
         v         v
   em.refresh(x)  em.clear()
         |         |
         v         v
    use fresh x   reload as needed
           |
           v
  Commit/rollback via transaction manager
~~~

Not every query needs all three steps. If code only executes a native SELECT on a database with no pending changes, `clear` is unnecessary. If after a native UPDATE no old context entities are used further, end the transaction/context normally instead of doing redundant refreshes.

## 7. A Practical Service: Checking Update Count and Reloading

Spring-managed method example with a conditional inventory-decrement SQL statement:

~~~java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int reserveWithNativeSql(Long itemId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }

        // If the context has pending changes that native SQL depends on,
        // ensure the DB in the current transaction sees them first.
        em.flush();

        int affected = em.createNativeQuery(
            """
            UPDATE inventory_items
               SET available_quantity = available_quantity - ?,
                   version = version + 1
             WHERE id = ?
               AND available_quantity >= ?
            """
        )
        .setParameter(1, quantity)
        .setParameter(2, itemId)
        .setParameter(3, quantity)
        .executeUpdate();

        if (affected != 1) {
            // Item may not exist or inventory may be insufficient.
            // Service must throw/return per the business contract.
            throw new IllegalStateException(
                "Item not found or insufficient inventory"
            );
        }

        // DB updated, though managed InventoryItem may be stale.
        // If this service does not need to keep existing managed state,
        // it may clear. In another service with pending state,
        // do not clear blindly.
        em.clear();

        return affected;
    }
}
~~~

This example clarifies **semantics**, not a rule that every service should `flush() + clear()`. `flush()` may be unnecessary overhead if the transaction only runs one native UPDATE. `clear()` can break a larger unit of work if the caller created/modified managed entities still needed afterward.

Especially in Spring, a `@Transactional` method can join an outer transaction. A repository/service calling `clear()` affects the shared persistence context for that entire transaction. Therefore, **design transaction scope and context ownership**, rather than pasting those two calls into every method.

### 7.1. Refreshing Only a Single Loaded Item

If the caller needs to keep using a specific object:

~~~java
@Transactional
public InventoryItem reserveAndRead(Long itemId, int quantity) {
    InventoryItem item = em.find(InventoryItem.class, itemId);
    if (item == null) {
        throw new IllegalArgumentException("Item not found");
    }

    em.flush();  // If there are pending entity changes to synchronize.

    int affected = em.createNativeQuery(
        """
        UPDATE inventory_items
           SET available_quantity = available_quantity - ?,
               version = version + 1
         WHERE id = ? AND available_quantity >= ?
        """
    )
    .setParameter(1, quantity)
    .setParameter(2, itemId)
    .setParameter(3, quantity)
    .executeUpdate();

    if (affected != 1) {
        throw new IllegalStateException("Insufficient inventory");
    }

    em.refresh(item);  // Reload quantity and version.
    return item;
}
~~~

If the entity has unflushed local changes made **after** the native UPDATE and `refresh` is called, those changes can be lost. The safe rule is not mixing entity mutations and direct SQL on the same row unless ordering and conflict behavior are explicitly defined.

### 7.2. Returning a Read Response After the Transaction Ends

Do not return a managed entity directly just to serialize it to JSON when lazy associations, oversized graphs, or entity state do not match the API contract. Convert to a DTO inside the transaction:

~~~java
public record InventoryView(
    Long id,
    int availableQuantity,
    long version
) {}

@Transactional
public InventoryView reserveAndView(Long itemId, int quantity) {
    // Assumes reserveAndRead runs within the same transaction.
    InventoryItem item = reserveAndRead(itemId, quantity);

    return new InventoryView(
        item.getId(),
        item.getAvailableQuantity(),
        item.getVersion()
    );
}
~~~

When methods reside in the same Spring bean using self-invocation, `@Transactional` on the inner method is typically not intercepted by the proxy; in the example, the outer entry point must actually open the transaction. Do not duplicate SQL just to build a response; choose clean boundaries.

## 8. Native SELECT: When SQL Data Differs from Pending State or L1

Native SQL is not limited to UPDATE/DELETE. Even a SELECT can expose divergence between the persistence context and the database.

### 8.1. Scalar SELECT Goes Directly to the Database

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);
item.restock(5);

Number dbQuantity = (Number) em.createNativeQuery(
    "select available_quantity from inventory_items where id = ?"
).setParameter(1, itemId)
 .getSingleResult();
~~~

`dbQuantity` comes from the SQL query, while `item.getAvailableQuantity()` comes from the Java object. Without flushing before the SELECT and when the API does not auto-flush under those conditions, the two values can differ.

Fix if SELECT must observe entity changes:

~~~java
em.flush();

Number dbQuantity = (Number) em.createNativeQuery(
    "select available_quantity from inventory_items where id = ?"
).setParameter(1, itemId)
 .getSingleResult();
~~~

Do not force `clear()` before a SELECT “just to be safe”: if the context holds unflushed changes, `clear` can discard them. Flush first, and clear only when stale managed state genuinely needs to be discarded.

### 8.2. Native Queries Returning Entities Can Still Reuse Managed Instances

Example:

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);

em.createNativeQuery(
    "update inventory_items set available_quantity = 99 where id = ?"
).setParameter(1, itemId)
 .executeUpdate();

InventoryItem queried = (InventoryItem) em.createNativeQuery(
    "select * from inventory_items where id = ?",
    InventoryItem.class
).setParameter(1, itemId)
 .getSingleResult();
~~~

When the query result is mapped as an entity and the persistence context already holds an entity with that identity, Hibernate may return the existing managed instance:

~~~java
System.out.println(queried == item); // Can be true.
~~~

Do not assume a native SELECT returning `InventoryItem.class` refreshes old fields on `item`. It is still an entity result subject to the ORM identity map and state handling.

To get fresh data from the DB:
- `em.refresh(item)` when the entity still exists and you need to keep using the same instance.
- `em.clear()` and re-query/`find` when detaching everything is acceptable.
- A separate scalar/DTO projection if you only need read values rather than managed entities.

### 8.3. Direct DTO/Scalar Reads Do Not Synchronize Managed Objects

Suppose a native scalar SELECT returns `99`, while `item.getAvailableQuantity()` is still `10`. There is no contradiction: one comes from the database, the other is managed Java state. Converting scalar results into a DTO does not touch `item`.

Do not cite “same transaction” as proof that two in-memory object views automatically synchronize; a transaction defines DB atomicity/isolation, not Java memory synchronization.

## 9. Hibernate `Session` and `NativeQuery` Synchronization

Hibernate uses **query spaces** (tables or data regions a query depends on) to determine overlap between pending entity updates and native SQL queries. Knowing which entities/tables a query touches allows Hibernate to trigger auto-flush and handle certain cache synchronization aspects.

### 9.1. Native SELECT via Hibernate `Session`

~~~java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = em.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery(
    "select count(*) from inventory_items"
);

Object count = query.getSingleResult();
~~~

This is the native Hibernate API; scalar results can be `Number`/`Long`/`BigInteger` depending on driver/provider/mapping. Do not hard-cast without knowing the runtime type.

With Hibernate `Session`, whether a native query auto-flushes pending changes under `AUTO` mode depends on synchronization metadata and version behavior. Do not assume identical behavior to the `EntityManager` execution path.

### 9.2. `addSynchronizedEntityClass()`

When a query references a specific entity's table:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    "select count(*) from inventory_items"
);

query.addSynchronizedEntityClass(InventoryItem.class);

Number count = (Number) query.getSingleResult();
~~~

`addSynchronizedEntityClass(InventoryItem.class)` declares the native query's dependency on that entity's mapping. Hibernate can use this information for auto-flush checks and query-cache synchronization/invalidation per the version's contract.

If a query depends on multiple tables/entities, declare all relevant data spaces; declaring only one entity does not describe a query joining across several other tables.

### 9.3. `addSynchronizedQuerySpace()`

When specifying a query space/table name directly:

~~~java
NativeQuery<?> query = session.createNativeQuery(
    "select count(*) from inventory_items"
);

query.addSynchronizedQuerySpace("inventory_items");

Number count = (Number) query.getSingleResult();
~~~

Query space names correspond to mappings and physical tables; verify the exact Hibernate version and naming/schema conventions in use. Never pass a nonexistent name assuming Hibernate inspects all SQL automatically.

### 9.4. What Does This Mechanism NOT Do?

Even when synchronized query spaces are declared on a query, **it does not mean Hibernate inspects every value changed by a native UPDATE and patches managed `InventoryItem` objects**.

Distinguish clearly:

- **Before a native query:** synchronization metadata can prompt Hibernate to flush related pending changes.
- **After native DML:** the persistence context can still hold stale state; use `refresh`, `clear`, or context boundaries as appropriate.

Query-space registration does not replace `refresh`, `clear`, or caching policies when data changes externally outside the ORM.

### 9.5. Explicit Flush Remains Valuable at Correctness Boundaries

If a business operation mixes entity updates and SQL with complex dependencies, an explicit `em.flush()` before native SQL is usually clearer, self-documenting, and less reliant on `AUTO` flush subtleties. Trade-off: it may send SQL earlier and affect batching. Avoid calling flush needlessly after every setter or loop iteration.

### 9.6. `@Synchronize` and Entities Mapped to Views/Subselects

Hibernate has the `@Synchronize` extension for certain entity mappings (such as entities reading from `@Subselect`) to list underlying tables that the entity depends on for flush synchronization. That is a mapping-level mechanism, distinct from per-query `NativeQuery.addSynchronizedEntityClass`.

If an entity maps to a subselect/view, consult Hibernate documentation and ensure the synchronized tables match accurately. Never add the annotation without verifying every table read by the view/subselect.

## 10. Plain JDBC, `JdbcTemplate`, and `Session.doWork`

When SQL runs outside `EntityManager.createNativeQuery`, connection and transaction ownership become even more critical.

### 10.1. Running JDBC on the Session's Connection

Hibernate provides `Session.doWork` to execute JDBC work on the connection associated with the Session:

~~~java
import java.sql.PreparedStatement;
import org.hibernate.Session;

Session session = em.unwrap(Session.class);

em.flush(); // If JDBC SQL depends on pending entity state.

session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
        """
        UPDATE inventory_items
           SET available_quantity = available_quantity + 5,
               version = version + 1
         WHERE id = ?
        """
    )) {
        ps.setLong(1, itemId);
        ps.executeUpdate();
    }
});

em.refresh(item); // If item is a managed entity needing fresh state.
~~~

The example assumes `item` is already loaded and still managed for the same row, and the connection participates in the Session's transaction.

**Never call `connection.commit()`, `rollback()`, or `close()` inside `doWork` when the connection lifecycle is owned by Hibernate or the transaction manager.** Let the transaction manager control commit/rollback boundaries; close only JDBC resources created by your code such as `PreparedStatement`/`ResultSet`.

### 10.2. Using `JdbcTemplate` in Spring

A Spring service may use both JPA `EntityManager` and `JdbcTemplate`:

~~~java
@Service
public class InventoryAdjustmentService {

    private final JdbcTemplate jdbcTemplate;

    @PersistenceContext
    private EntityManager em;

    public InventoryAdjustmentService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public void adjust(Long id, int delta) {
        InventoryItem item = em.find(InventoryItem.class, id);

        em.flush(); // If there are pending JPA changes that JDBC must see.

        int updated = jdbcTemplate.update(
            """
            UPDATE inventory_items
               SET available_quantity = available_quantity + ?,
                   version = version + 1
             WHERE id = ?
            """,
            delta, id
        );

        if (updated != 1) {
            throw new IllegalStateException("Inventory item missing");
        }

        em.refresh(item);
    }
}
~~~

This snippet assumes `JdbcTemplate` and JPA share **the same** transaction/connection resource under the application's Spring configuration. That is not guaranteed solely by `@Transactional`: verify the transaction manager, `DataSource`, routing, and XA/JTA vs. resource-local setup.

If `JdbcTemplate` uses a different `DataSource` or independent connection, `EntityManager` flushes may be invisible to that JDBC transaction before commit, and the two operations may not commit or roll back together.

### 10.3. Different Connection Can Mean Different Transaction

~~~text
EntityManager / Session       Separate JDBC connection
       |                              |
  update entity (pending)              |
       |                              |
     flush()                           |
       |  (uncommitted)                |
       |--------------?--------------> SELECT
       |                              |
  DB isolation may                   does not see uncommitted
  hide uncommitted values            changes from the other tx
       |
     commit()
~~~

Keep all operations of a single unit of work on the right shared transaction resource; never try to fix missing transaction sharing with `refresh()` or `clear()`. Those context operations cannot expose another transaction's uncommitted data.

### 10.4. `PreparedStatement` Instead of String Concatenation

SQL outside the ORM must still be parameterized:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
    "update inventory_items set available_quantity = ? where id = ?"
)) {
    ps.setInt(1, newQuantity);
    ps.setLong(2, itemId);
    ps.executeUpdate();
}
~~~

Never concatenate user input into SQL strings; context synchronization does not protect against SQL injection.

## 11. Bulk JPQL/HQL Also Bypasses Per-Entity Dirty Checking

Learners often think only **native SQL** creates stale state. In reality, JPQL/HQL bulk UPDATE/DELETE is also **set-based DML** executing at the DB without updating individual managed entities.

### 11.1. JPQL Bulk UPDATE

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);

int count = em.createQuery(
    """
    update InventoryItem i
       set i.availableQuantity = 0
     where i.id = :id
    """
)
.setParameter("id", itemId)
.executeUpdate();

int quantity = item.getAvailableQuantity();
// May still be the value loaded before the bulk update.
~~~

After bulk DML, if the current entity is still needed:

~~~java
em.refresh(item);
~~~

If updating large numbers of rows and the old object graph is no longer needed:

~~~java
em.clear();
// Then re-query or find as needed.
~~~

### 11.2. Bulk DELETE and Deleted Entities

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);

int deleted = em.createQuery(
    "delete from InventoryItem i where i.id = :id"
).setParameter("id", itemId)
 .executeUpdate();
~~~

The `item` reference can still exist as a managed Java object even though its DB row was deleted. After a DELETE, `refresh(item)` is not a reliable way to “make the entity disappear”; it may throw an exception because the row is gone. If state does not need to be retained, clear/detach and stop using the old reference.

### 11.3. Bulk DML Does Not Trigger Lifecycle/Cascades Like Per-Entity Remove

Do not confuse:

~~~java
for (InventoryItem item : items) {
    em.remove(item);
}
~~~

with:

~~~java
em.createQuery(
    "delete from InventoryItem i where i.sku like :prefix"
)
.setParameter("prefix", "OLD-%")
.executeUpdate();
~~~

Bulk DELETE:
- Does not invoke entity lifecycle callbacks (e.g., `@PreRemove`) per row the way `remove(entity)` does.
- Does not automatically cascade `REMOVE`/`orphanRemoval` through the Java object graph.
- Can be blocked by DB foreign key constraints.
- Does not automatically synchronize existing managed entities/collections.
- Does not enforce per-entity `@Version` checks the way entity-level updates do.

These characteristics closely match native SQL, even though the statement is written in JPQL/HQL.

### 11.4. Hibernate `MutationQuery`

Hibernate 6 introduces `MutationQuery` for bulk HQL mutations:

~~~java
import org.hibernate.Session;
import org.hibernate.query.MutationQuery;

Session session = em.unwrap(Session.class);

MutationQuery query = session.createMutationQuery(
    """
    update InventoryItem i
       set i.availableQuantity = i.availableQuantity + :delta
     where i.id = :id
    """
);

int count = query
    .setParameter("delta", 10)
    .setParameter("id", itemId)
    .executeUpdate();
~~~

`MutationQuery` expresses mutation intent cleanly, yet it remains a **bulk mutation**: it does not automatically refresh managed objects after execution.

For entities requiring domain invariants, entity callbacks, per-row optimistic locking, or cascades, you may need to load entities and invoke domain methods instead of bulk DML.

## 12. Spring Data JPA `@Modifying`: `flushAutomatically` and `clearAutomatically`

Spring Data JPA supports `@Modifying` for data-modifying repository queries.

Example:

~~~java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query(
        value = """
            UPDATE inventory_items
               SET available_quantity = available_quantity + :delta,
                   version = version + 1
             WHERE id = :id
            """,
        nativeQuery = true
    )
    int adjustQuantity(
        @Param("id") Long id,
        @Param("delta") int delta
    );
}
~~~

Meaning in Spring Data JPA:
- `flushAutomatically = true`: flushes `EntityManager` **before** running the modifying query.
- `clearAutomatically = true`: clears `EntityManager` **after** running the modifying query.

These are two independent options, not enabled by default across all versions; verify your exact Spring Data JPA version.

### 12.1. Why `clearAutomatically` Is Not Always Safe

If the caller modified other entities in the transaction without flushing, clearing can discard pending changes. Enabling `flushAutomatically` before `clearAutomatically` protects pending changes in the same context, though it can flush **other** entities earlier than expected.

Moreover, clearing affects the entire `EntityManager` in the transaction, not just `InventoryItem`s touched by one query. A small repository method can unexpectedly leave the caller holding detached entities.

### 12.2. An Alternative: Refresh Only the Entity Needed

If updating a single row and the caller needs the reloaded managed instance, run `@Modifying(flushAutomatically = true)` and let the service call `em.refresh(item)` afterward. This keeps other entities in the context intact. However, `refresh` overwrites unflushed local changes on that refreshed entity itself, so ordering still matters.

### 12.3. Spring Data `@Modifying` Is Not a Transaction Boundary

`@Modifying` classifies a repository query as a mutation; it does not replace `@Transactional` when a write transaction is required. Place transaction boundaries on the service or repository as designed.

If a transaction rolls back, database writes in that transaction roll back too; flush/clear do not commit independently.

## 13. Optimistic Locking: Native SQL Does Not Enforce `@Version` Automatically

An entity has:

~~~java
@Version
private long version;
~~~

When Hibernate performs a normal **entity-level update**, `version` can be included in the `WHERE` predicate and incremented per mapping to detect concurrent modifications.

Native SQL or JDBC UPDATEs **do not automatically apply** that logic.

### 13.1. Risk: SQL Modifies Data While Leaving Version Unchanged

Suppose initial DB state is:

~~~text
id=42, quantity=10, version=7
~~~

Transaction A loads the entity:

~~~java
InventoryItem item = em.find(InventoryItem.class, 42L);
// quantity=10, version=7
~~~

Meanwhile, a native SQL/JDBC operation (same or different transaction) runs:

~~~sql
UPDATE inventory_items
SET available_quantity = 2
WHERE id = 42;
-- version stays 7
~~~

Later the old entity is modified via dirty checking and flushed. Because the version never changed, an optimistic update checking `version=7` can still succeed and overwrite the native SQL change, depending on state/mapping and transaction ordering.

**Never conclude `@Version` protects against every write when another writer ignores version.**

### 13.2. Incrementing Version Explicitly in Native UPDATE

One option is incrementing version in SQL:

~~~sql
UPDATE inventory_items
   SET available_quantity = available_quantity - ?,
       version = version + 1
 WHERE id = ?
   AND available_quantity >= ?;
~~~

When an older managed entity still holds the previous version, a subsequent entity-level update can fail with an optimistic lock failure rather than silently overwriting.

However, that alone may not be complete: if the native operation itself should detect conflicts against a version previously read by the application, add a version predicate:

~~~sql
UPDATE inventory_items
   SET available_quantity = available_quantity - ?,
       version = version + 1
 WHERE id = ?
   AND version = ?
   AND available_quantity >= ?;
~~~

Check the affected row count to verify success. While affected-row semantics should be verified for unusual statements/databases, when updating by primary key with an explicit predicate, `0` normally means the row did not satisfy the condition.

### 13.3. Do Not Mix Two Uncoordinated Version-Increment Mechanisms

If a use case both mutates a managed entity and executes a native UPDATE on the same row—each incrementing version—you can encounter:

- Legitimate optimistic lock failures because state diverged.
- Local entities holding old versions so getters are stale.
- Unexpected flush ordering.
- “Last writer wins” overwrites if native SQL omits the version predicate.
- Multiple version increments within a single transaction from separate updates.

Define a clear ownership policy: is native SQL the primary write path for that row, or is entity-level update? If both must combine, flush first to fix ordering, run SQL with a conflict check, then refresh or end the context appropriately.

### 13.4. Incrementing Version in SQL Does Not Replace Refresh

After:

~~~sql
UPDATE inventory_items
SET version = version + 1, available_quantity = 8
WHERE id = 42;
~~~

a managed Java object may still hold `version = 7` and the old quantity. `@Version` is not a push channel notifying Java objects of DB updates. Use `refresh` or a fresh context when current state is needed.

## 14. Stored Procedures, Triggers, and Database Side Effects

A SQL statement may appear to update only one column, yet the database can do much more:

- A trigger updates `updated_at`.
- A trigger inserts an audit row.
- A stored procedure updates related tables.
- FK `ON DELETE CASCADE` deletes child table rows.
- DB computed/generated columns change.
- An external scheduled job updates status.

### 14.1. Triggers Modifying Fields of a Managed Entity

Suppose a trigger always sets `updated_at = CURRENT_TIMESTAMP` after UPDATE.

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);

em.createNativeQuery(
    "update inventory_items set available_quantity = ? where id = ?"
).setParameter(1, 30)
 .setParameter(2, itemId)
 .executeUpdate();

// updatedAt and availableQuantity in item may not reflect the DB yet.
em.refresh(item);
~~~

If Hibernate maps a generated/on-update column with provider-specific metadata, Hibernate can reload certain values after SQL **managed by Hibernate itself**, depending on annotations/version. Never assume the provider knows about triggers affected by arbitrary native SQL or stored procedures.

### 14.2. Stored Procedures Updating Multiple Tables

For example, a stored procedure settling monthly accounts:

~~~java
StoredProcedureQuery procedure = em.createStoredProcedureQuery(
    "close_monthly_accounts"
);

procedure.registerStoredProcedureParameter(
    1, LocalDate.class, ParameterMode.IN
);
procedure.setParameter(1, cutoffDate);
procedure.execute();
~~~

If the procedure modifies `purchase_orders`, `invoices`, and `account_balances`, managed entities for those tables in the context can become stale.

After the procedure:
- If only one specific entity is needed, refresh that entity.
- If many entity types are affected, consider `clear`/a fresh context boundary.
- If L2 cache holds potentially stale data, apply an appropriate invalidation policy.
- Verify the procedure joins the right transaction and who controls commit/rollback.
- Never assume auto-flush always runs before every stored procedure call across all APIs/versions.

### 14.3. `ON DELETE CASCADE` Does Not Trigger Entity Callbacks

If a SQL DELETE on a parent causes the database to cascade-delete children:

~~~sql
DELETE FROM purchase_orders WHERE id = 42;
~~~

Hibernate does not invoke `@PreRemove` on each child simply because the database FK deleted the child. Child entities already loaded in the context can remain in memory; refreshing a deleted child can throw an exception.

Use entity-level `remove`/cascading when lifecycle callbacks or domain semantics are essential; when using DB cascades, design cache/context invalidation and auditing at the database level.

### 14.4. A DB Trigger Does Not Replace Application State Synchronization

Triggers enforce data invariants inside the database, but if the application serializes JSON from a stale managed object, users still see outdated values. Read models must rely on fresh snapshots/refreshes, not merely assuming “the trigger ran.”

## 15. Second-Level Cache and Query Cache: `clear` Is Not Enough

Suppose L2 cache is enabled for `InventoryItem`. A opens a Session and loads `Item#42`; B uses independent JDBC to UPDATE the row without Hibernate knowing; C opens a new Session and calls `find`.

Scenario to anticipate:

~~~text
External JDBC / Script
       |
       v
  DB row changed
       |
       | (Does not automatically notify Hibernate cache)
       v
L2 cache may still hold stale entry
       |
       v
New Session still risks reading stale data
~~~

### 15.1. Why Does `em.clear()` Handle Only L1?

`em.clear()` detaches managed entities in **one** persistence context. It does not guarantee evicting entries from the shared L2 cache or query cache of `EntityManagerFactory` or `SessionFactory`.

When data is modified outside cache-aware paths, the application must:
- Identify affected entities, collections, and query results.
- Use appropriate cache invalidation/eviction mechanisms.
- Or disable L2/query caching for data mutated by multiple systems without an invalidation protocol.
- Design TTLs, event-driven invalidation, or clear cache ownership when multiple writers exist.

### 15.2. JPA Cache API

Jakarta Persistence provides a `Cache` API on `EntityManagerFactory`:

~~~java
Cache cache = entityManagerFactory.getCache();

// Evict cache entry for InventoryItem#42 (when supported by provider/cache).
cache.evict(InventoryItem.class, 42L);

// Or all InventoryItem cache entries.
cache.evict(InventoryItem.class);
~~~

`Cache.evictAll()` has a wide impact and clear performance cost; do not use it as a knee-jerk reaction after every native UPDATE.

Evicting L2 **does not** magically update a managed `Item#42` already sitting in an active context. If you still hold that reference, refresh/clear/detach as appropriate.

### 15.3. Hibernate Cache and Query Synchronization

Hibernate provides `SessionFactory` cache APIs and native query synchronization (`addSynchronizedEntityClass`/`addSynchronizedQuerySpace`) depending on version. These help Hibernate manage invalidation when mutations/queries flow through properly integrated paths and declared query spaces.

Do not confuse this with external JDBC connections or ETL jobs: if Hibernate **receives no notification of the change**, it cannot invalidate caches on time.

### 15.4. No Single Command Solves Everything

| Problem | Potentially Appropriate Command/Mechanism |
|---|---|
| Stale managed entity in L1 | `refresh`, or `clear`/new context |
| Stale L2 entity entry | Cache eviction/invalidation |
| Stale cached query result | Query cache synchronization/invalidation per provider |
| Uncommitted changes in another DB transaction | Transaction visibility/isolation; not `clear` |
| Unwritten pending entity changes | `flush` |
| UI holding stale DTO after commit | Refetch or update client/read-model cache |

Each layer has its own lifecycle; synchronizing one layer does not automatically synchronize the others.

## 16. Transactions and Isolation: `refresh` Does Not Break MVCC Rules

### 16.1. Same Transaction, Yet Object Is Stale

Suppose JPA and native SQL share the same transaction:

~~~text
T1: em.find(Item#42)       -> Java quantity=10
T2: native UPDATE          -> DB quantity=5, same transaction
T3: item.getQuantity()     -> Java may still =10
T4: em.refresh(item)       -> Java quantity=5
T5: commit                 -> DB commits quantity=5
~~~

Here `refresh` reads DB state within the active transaction (assuming the row exists). There is no conflict with ACID: database state and Java state are simply two distinct layers.

### 16.2. Different Transactions and Isolation Levels

Transaction A loaded `Item#42`; B updates and commits the row.

Inside A:
- The managed entity getter can still return stale L1 state.
- If A calls `refresh`, it sees only what A's transaction isolation/snapshot permits.
- Under some implementations of `REPEATABLE READ`/snapshot isolation, A may continue seeing its old snapshot even after B commits.
- Under `READ COMMITTED`, a fresh read can normally see the newly committed row, subject to locks, DB versions, and concurrency.
- Do not assume databases sharing an isolation level name behave identically in every edge case.

Never try to “force seeing the new version” via endless `clear()`/`refresh()` loops in the same snapshot transaction. When business logic needs newly committed state, use a fresh transaction boundary.

### 16.3. `refresh` Can Discard Local State

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.restock(5);           // Unflushed change.

em.refresh(item);          // May overwrite restock().
~~~

If the goal is persisting `restock` to the DB and then reading trigger-populated fields, you normally flush before refreshing (and refresh per mapping/DB behavior). If discarding invalid local edits is intentional, `refresh` can serve that purpose. **Never call `refresh` reflexively without knowing which local modifications will be overwritten.**

### 16.4. `clear` Discards Pending State Without Rolling Back Executed DB SQL

Suppose a native UPDATE ran, followed by `em.clear()`:
- The native UPDATE has already been sent to the DB and remains inside the transaction; `clear` does not roll it back.
- Unflushed managed changes may be discarded.
- When the transaction commits, the executed SQL normally commits.
- When the transaction rolls back, both the executed SQL and any flushed writes in that transaction roll back per DB transaction semantics.

`clear()` manages the object graph, not transaction control.

## 17. Special Ordering When Mixing Entity Changes and SQL on the Same Row

This is the highest-risk scenario because both ORM and native SQL write to the same row.

### 17.1. Wrong Direction: Native UPDATE Followed by Flushing an Old Entity

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.restock(5); // pending entity update

em.createNativeQuery(
    "update inventory_items set available_quantity = 1 where id = ?"
).setParameter(1, id)
 .executeUpdate();

// If the managed update flushes after the native SQL,
// the final value may no longer match expectations.
~~~

With `@Version`, whether native SQL updates the version changes the outcome further (success vs. stale-state exception). Source-code order cannot blindly be assumed equal to SQL execution order.

### 17.2. A Controlled Sequence

~~~java
InventoryItem item = em.find(InventoryItem.class, id);

item.restock(5);
em.flush();  // Entity-level update SQL runs first.

int affected = em.createNativeQuery(
    """
    update inventory_items
       set available_quantity = available_quantity - ?,
           version = version + 1
     where id = ?
       and available_quantity >= ?
    """
)
.setParameter(1, 2)
.setParameter(2, id)
.setParameter(3, 2)
.executeUpdate();

if (affected != 1) {
    throw new IllegalStateException("Cannot reserve inventory");
}

em.refresh(item); // Sync quantity/version for the still-managed object.
~~~

This is an understandable flow:
1. Managed changes are flushed.
2. Native mutation runs against DB state already written in the transaction.
3. `refresh` reads back the updated DB state.
4. Transaction manager commits.

This does not prove an operation *should* be split into two update styles. If the entire operation can be written via an entity domain method or a single atomic SQL update, that single path is usually easier to reason about.

### 17.3. Atomic SQL Update Under Concurrency

Keeping quantity non-negative can often be solved in one SQL statement:

~~~sql
UPDATE inventory_items
   SET available_quantity = available_quantity - :delta,
       version = version + 1
 WHERE id = :id
   AND available_quantity >= :delta;
~~~

`available_quantity >= :delta` is evaluated atomically by the database during UPDATE execution under its locking/isolation semantics, rather than:
1. Querying quantity in Java.
2. Checking in Java.
3. Running an unpredicated UPDATE.

The two-step approach without locking or optimistic checks can race under concurrent requests. Still, an atomic SQL UPDATE must be paired with proper transactions, affected-row checking, and subsequent context invalidation.

### 17.4. With Triggers/Constraints, Test Against the Real DB

A SQL UPDATE can:
- Be rejected by a `CHECK` constraint.
- Fire a trigger that modifies other fields.
- Be rejected by an optimistic version predicate.
- Hit deadlocks/lock timeouts requiring controlled retries.
- Update the row while the application misses it due to stale L1 state.

Context synchronization is only one piece of concurrency and data integrity design.

## 18. Native INSERT and DELETE: The Context Does Not Know Rows Appeared or Vanished

### 18.1. Native INSERT

Suppose SQL inserts a new inventory item:

~~~java
int inserted = em.createNativeQuery(
    """
    INSERT INTO inventory_items(id, sku, available_quantity, version)
    VALUES (?, ?, ?, 0)
    """
)
.setParameter(1, 501L)
.setParameter(2, "SKU-501")
.setParameter(3, 20)
.executeUpdate();
~~~

`INSERT` goes straight to the database. Hibernate does not automatically create a managed `InventoryItem` for ID 501 merely because the SQL ran via `EntityManager`. If the new entity is needed:

~~~java
InventoryItem loaded = em.find(InventoryItem.class, 501L);
~~~

`find` can load the new row (per transaction/isolation/cache rules), though if the context already held an entity with that ID in an inconsistent state, resolve that identity/state conflict first.

Native inserts also skip `@PrePersist` and `CascadeType.PERSIST` on the Java graph. DB default or generated values must be read back if needed in responses.

### 18.2. Native DELETE

~~~java
InventoryItem item = em.find(InventoryItem.class, itemId);

int deleted = em.createNativeQuery(
    "delete from inventory_items where id = ?"
).setParameter(1, itemId)
 .executeUpdate();
~~~

The DB row may be gone, yet `item` remains the Java object loaded earlier. Do not keep mutating `item` expecting Hibernate to know it no longer exists in the DB.

How to handle:
- For domain-workflow entity deletion, prefer `em.remove(item)` when callbacks/cascades are needed.
- If bulk/native DELETE is chosen, call `em.clear()` or `em.detach(item)` and stop using the old reference.
- Do not rely on `refresh(item)` after the row was deleted; `refresh` can fail because the row is missing.
- If a DB cascade also deleted children, consider invalidating affected entities/collections/caches.

### 18.3. Entity Lifecycle and Direct SQL Are Not Equivalent

| Action | Goes Through Managed Entity Lifecycle? | Can Make L1 Stale? |
|---|---|---|
| `em.persist(newEntity)` | Yes | ORM manages graph per mapping |
| `em.remove(managedEntity)` | Yes | ORM manages removal; handle Java references carefully |
| `em.createNativeQuery("insert ...")` | Does not create entity instance | Yes, if ID/graph already loaded |
| `em.createNativeQuery("delete ...")` | Does not remove entity objects via lifecycle | Yes |
| `em.createQuery("delete from Entity ...")` bulk | Does not remove individual managed instances | Yes |
| JDBC/Procedure/Trigger | Outside managed entity lifecycle | Yes |

## 19. Choosing Synchronization Based on Real Need

There is no mandatory formula to always call `flush(); nativeSql(); clear();`. Ask questions to pick the right scope and avoid unnecessary cost.

### 19.1. Decision Flow

~~~text
Start: about to run SQL outside entity lifecycle
                     |
                     v
       Does SQL need to see pending
       changes in persistence context?
                /             \
              YES              NO
              |                 |
       flush before SQL     No redundant flush
              |                 |
              +--------+--------+
                       |
                       v
            Execute SQL in right
           transaction/connection
                       |
                       v
           Did SQL modify rows managed
           in the current context?
                 /           \
               YES            NO
               |               |
        Need fresh state?   No context reset
          /           \        needed
        YES            NO
        |               |
   Single entity?   End context normally
     /    \
   YES     MANY
   |        |
 refresh  clear / new context
  or      if no pending state lost
 detach
                       |
                       v
         Check L2/query cache if
         changed outside Hibernate tracking
                       |
                       v
       Commit / rollback via transaction manager
~~~

In some cases, refreshing a handful of individual entities avoids clearing the whole context; in others, splitting transactions into read/write phases lowers risk.

### 19.2. Quick Decision Table

| Situation | Appropriate Action | Why |
|---|---|---|
| Pending entity changes exist; native SELECT must read them | `flush()` before SELECT | Pushes updates to DB in same transaction |
| SQL UPDATE modifies one loaded row needed immediately as entity | `refresh(item)` after UPDATE | Updates Java state from DB |
| Bulk UPDATE touches many rows; existing managed entities not needed | `flush()` if needed, DML, then `clear()` | Avoids stale graph while protecting pending changes |
| Bulk DELETE removes already-loaded rows | Detach/clear, discard old references | Deleted rows cannot be refreshed like live rows |
| Native SQL update via Session needing auto-flush per query space | `addSynchronizedEntityClass` / `addSynchronizedQuerySpace` | Declares dependency, per Hibernate version |
| `JdbcTemplate`/JPA not sharing transaction | Fix transaction management | Flush/refresh cannot bridge separate transactions |
| External SQL modifies L2-cached entity | Cache eviction/invalidation policy | L2 does not auto-detect external writes |
| Trigger updates an entity's timestamp | `refresh` or proper generated mapping | DB value may differ from Java state |
| Only scalar SELECT and no pending changes | No `clear` needed | Avoids unnecessary detach/flush |
| Business invariants require entity lifecycle | Use managed entity operations | Native SQL bypasses callbacks/domain rules |
| Need atomic SQL UPDATE against overselling | Predicated UPDATE, row count/version & transaction | Context sync does not replace concurrency control |

### 19.3. Choosing Between `refresh` and `clear`

**Prefer `refresh`** when:
- Only a few managed entities are affected.
- Other objects in the transaction must remain managed.
- The refreshed entities still exist.
- There are no unsaved local changes to preserve on those entities, or they were intentionally flushed.

**Prefer `clear`/a new context** when:
- Bulk SQL modifies a large number of entities.
- The old managed object graph is no longer needed.
- Necessary pending changes have already been flushed.
- A clean boundary is desired for a large data-processing phase.

**Do not use `clear`** when:
- The caller holds important unflushed changes.
- The caller expects current references to stay managed for dirty checking.
- It is unclear which services/repositories share the transaction/context.

## 20. Designing Transactions to Minimize “Context Fixing”

An effective way to prevent stale state is **placing external SQL in a short-context transaction/use case**, instead of repeatedly interleaving entity mutations and native DML.

### 20.1. Hard-to-Reason Pattern

~~~text
Long transaction:
  load A, B, C
  modify A
  native SQL modifies A, B
  modify B
  procedure modifies B, C
  query DTO
  refresh A
  native DELETE C
  modify A again
  commit
~~~

It becomes very hard to tell which state is the source of truth, when flush/refresh runs, and which entities are stale. Optimistic locking and callbacks also become hard to predict.

### 20.2. Clearer Pattern

~~~text
Use case 1:
  transaction -> load entity -> domain changes -> commit

Use case 2:
  transaction -> native bulk DML -> commit
  (no stale entity graph held)

Use case 3:
  transaction -> read fresh DTO -> return
~~~

Separating transactions reduces state synchronization needs, though business atomicity must be weighed. Never split an operation requiring atomicity into independent transactions just for simpler code if doing so introduces inconsistency risks.

### 20.3. When Coordinating Within One Transaction Is Unavoidable

Example updating an entity and calling a stored procedure:

~~~java
@Transactional
public void performWorkflow(Long id) {
    InventoryItem item = em.find(InventoryItem.class, id);
    item.restock(10);

    em.flush();

    StoredProcedureQuery procedure = em.createStoredProcedureQuery(
        "recalculate_inventory_totals"
    );
    procedure.execute();

    em.refresh(item);

    // If the procedure modified other already-managed entities,
    // handle them or use a context boundary.
}
~~~

This example illustrates ordering only. Stored procedures may have parameters, result sets, or transaction semantics requiring proper API registration. Never assume all DBs/procedures behave identically.

## 21. Verifying with Integration Tests

Because flush mode, native query synchronization, and transaction behavior depend on provider/version/configuration, verify them on the target database whenever logic relies on them.

Tests should use **explicit transactions** and **two observations**: managed getters vs. DB scalar queries.

### 21.1. Testing Stale Managed Entity After Native UPDATE

Idea:

~~~java
@Transactional
void nativeUpdateDoesNotMagicallyChangeManagedObject() {
    InventoryItem item = em.find(InventoryItem.class, 42L);
    int original = item.getAvailableQuantity();

    em.createNativeQuery(
        """
        UPDATE inventory_items
           SET available_quantity = ?,
               version = version + 1
         WHERE id = ?
        """
    )
    .setParameter(1, 73)
    .setParameter(2, 42L)
    .executeUpdate();

    // Do not rely on item's getter as the fresh DB value.

    em.refresh(item);

    assertEquals(73, item.getAvailableQuantity());
}
~~~

`assertEquals` is from JUnit; the example assumes fixture `Item#42` exists and transaction/test setup is valid. Never call `refresh` on a deleted entity.

### 21.2. Testing Flush Before Native SELECT

To verify ordering:
1. Load managed `Item`.
2. Change quantity via domain method.
3. Call explicit `flush()`.
4. Run native scalar SELECT for quantity on the same transaction/connection.
5. Assert the updated value.

This verifies the explicit-ordering path. To study auto-flush, write separate tests for `EntityManager`/`Session` and flush mode/version rather than baking it into the service contract.

### 21.3. Testing `clear` and `detach`

- Load `Item` before DML.
- Run native UPDATE then `clear`.
- Assert `em.contains(oldItem) == false`.
- Reload `Item` and assert DB value.
- Verify the old object does not magically become managed again just because of a new `find`.

Example:

~~~java
InventoryItem oldItem = em.find(InventoryItem.class, 42L);

// Native SQL update here...

em.clear();

assertFalse(em.contains(oldItem));

InventoryItem fresh = em.find(InventoryItem.class, 42L);
assertNotSame(oldItem, fresh);
~~~

These assertions require proper fixtures and cache configuration; tests must not leak an unintended context across setup steps.

### 21.4. Testing Shared Transactions with JDBC

When one workflow uses both `JdbcTemplate` and JPA:

- Verify both share the same `DataSource`/transaction resources.
- Perform pending entity change -> `flush` -> JDBC SELECT and assert data.
- Perform JDBC UPDATE -> `refresh` entity -> assert value.
- Throw an exception to verify both JDBC and JPA changes roll back together.
- If tests use two `DataSource`s, never assume a local transaction manager covers both.

### 21.5. Testing Version Conflicts

If native SQL participates in optimistic locking:
- Load entity at version `V` in transaction A.
- Native SQL updates the row and increments version in B per strategy.
- Have A attempt to flush an entity update against version `V`.
- Assert the conflict is detected per DB/provider semantics.

Do not mock `EntityManager` and conclude optimistic locking works; real DB constraints and SQL are required.

### 21.6. Query Logging and Statistics

Enable appropriate Hibernate/Spring test logging to inspect:
- When UPDATE appears relative to native SELECT.
- Whether native DML runs before or after flush.
- Whether a new query runs after `refresh`.
- Whether subsequent `find` hits L1 cache or issues SQL.
- Whether version predicates/increments appear in entity update SQL.

Never leave bind-parameter logging containing sensitive data enabled in production without protection.

## 22. Common Errors and Resolutions Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Native SELECT returns old value after setter | Entity change not flushed, auto-flush did not occur | Flush before SQL when needed |
| `find()` returns old entity after native UPDATE | Entity already in L1 identity map | `refresh`/`clear`/new context |
| Native scalar SELECT sees new value, getter sees old | Two different state layers | Refresh managed entity if needed |
| `clear()` causes entity updates not to be saved | Pending changes were unflushed | Flush before clear or revise transaction design |
| `refresh()` loses recent Java edits | Refresh overwrites local pending state | Flush/reorder or avoid refresh |
| Refresh after native DELETE throws exception | Row was deleted | Never refresh deleted rows; detach/clear |
| Version stays old after native UPDATE | SQL ignored `@Version` | Increment/check version explicitly, refresh |
| Stale entity update overwrites SQL data | Native update omitted optimistic check | Design locking/version strategy |
| Native UPDATE in other tx misses JPA flush | Separate connection/resource or isolation | Fix transaction sharing/commit boundaries |
| `JdbcTemplate` commits while JPA rolls back | Uncoordinated transaction managers/resources | Check `DataSource`/JTA/XA/config |
| Trigger updates timestamp, entity stays old | Hibernate does not auto-reread external SQL effects | Refresh or use proper generated mapping |
| Native DELETE leaves managed children in graph | DB cascade does not sync Java context | Clear/detach, reload graph |
| Bulk JPQL skips `@PreRemove` | Bulk DML bypasses lifecycle callbacks | Use entity operations when needed |
| `@Modifying(clearAutomatically=true)` detaches objects | Clears entire persistence context | Review refresh/call boundaries and `flushAutomatically` |
| Session native query does not auto-flush as expected | Missing synchronization info or flush mode | Explicit flush/query spaces per version |
| `EntityManager` native query flushes early | `FlushMode.AUTO` and provider behavior | Understand contract, order transaction/SQL |
| L2 cache stays stale after `clear` | `clear` clears only L1 | L2/query cache invalidation |
| Refresh misses committed tx B changes | Isolation/snapshot retains old view | Use new transaction or suitable isolation |
| SQL UPDATE fails FK/CHECK constraint | DB enforces referential/data integrity | Fix data/schema/logic, not just flush |
| Native UPDATE affectedRows = 0 | Predicate unmet or missing row | Verify logic and return proper business error |
| SQL runs out of order between pending changes and DML | Uncontrolled flush timing | Explicit flush and avoid dual writes on same row |
| Session used after close | Detached references/Session unavailable | Enforce proper lifecycle/context boundaries |

## 23. Practice Exercises

### Exercise 1 — Recognizing the Two Sync Directions

An entity was modified in Java, and a SQL SELECT must see the new state.

**Question:** use `flush()`, `refresh()`, or `clear()`?

**Answer:** normally `flush()` before the SQL (within the right transaction), because the direction is managed state -> database.

### Exercise 2 — Native UPDATE and Stale Entity

Code loaded `Item#42`, then native SQL changed quantity from 10 to 8, while the getter still returns 10.

**Question:** is this a database bug or L1 state?

**Answer:** likely the persistence context holding old managed state. Use `refresh` or `clear`/reload depending on scope.

### Exercise 3 — Refresh Losing Pending Changes

~~~java
item.restock(10);
em.refresh(item);
~~~

**Question:** is `restock(10)` guaranteed to be preserved?

**Guidance:** unlikely; `refresh` can overwrite unflushed local changes. Reorder according to business intent.

### Exercise 4 — Clear After Bulk SQL

Bulk SQL updates 10,000 items; the service no longer needs the old managed entities.

**Question:** refresh 10,000 entities or clear?

**Guidance:** `clear`/a fresh context is usually better, after handling pending changes and understanding the impact on the whole context.

### Exercise 5 — Querying via `EntityManager` vs. `Session`

A native SELECT runs after managed changes in `AUTO` mode; behavior differs between `EntityManager` and `Session`.

**Question:** can we claim every native query always auto-flushes?

**Answer:** no. Check API/version/flush mode/query synchronization; use explicit flush if correctness depends on order.

### Exercise 6 — Version Not Incremented

Native SQL updates quantity while leaving version unchanged. An older managed entity later writes the row back.

**Question:** does `@Version` reliably prevent lost updates here?

**Answer:** no. Native writes must participate in an appropriate version/locking strategy.

### Exercise 7 — JDBC on a Different Connection

JPA transaction A flushed, while `JdbcTemplate` on connection/transaction B cannot see the new data.

**Question:** should we call `refresh` or `clear` more?

**Answer:** that will not fix transaction visibility. Inspect `DataSource`/transaction manager/isolation and commit boundaries.

### Exercise 8 — Stored Procedure Updating Other Tables

A procedure modifies Orders, Invoices, and Balances. The service had previously loaded an Invoice and a Balance.

**Question:** will entity getters automatically reflect the new values?

**Answer:** never assume so. Refresh individual entities needed or `clear`/use a fresh context; handle non-L1 caches if present.

### Exercise 9 — SQL DELETE

Native SQL deletes `Item#42` while managed `Item#42` sits in the context.

**Question:** is refreshing this entity the right fix?

**Answer:** no. The row is deleted; `refresh` can throw an exception. Detach/clear and stop using the old reference.

### Exercise 10 — Spring Data `@Modifying`

~~~java
@Modifying(clearAutomatically = true)
@Query("update InventoryItem i set i.availableQuantity = 0")
int resetAll();
~~~

**Question:** what risk exists if the caller still has pending entity changes?

**Guidance:** `clear` can discard pending changes. Consider `flushAutomatically = true`, explicit flush, or transaction design rather than enabling flags blindly.

### Exercise 11 — Caches

External ETL updates the DB while L2 cache is enabled. A service opens a new `EntityManager` and `find()` returns stale data.

**Question:** why wasn't `clear()` on the old `EntityManager` enough?

**Answer:** `clear` affects only L1. L2/query cache invalidation or an appropriate cache-ownership policy is needed.

### Exercise 12 — `READ COMMITTED` vs. Snapshot

Transaction A refreshes an entity yet still sees the old value after B commits.

**Question:** is this necessarily a Hibernate bug?

**Guidance:** not enough evidence; inspect DB isolation/snapshot semantics and context state. Transaction A may be isolated from seeing newer commits under its isolation level.

### Exercise 13 — Atomic UPDATE

Two requests simultaneously try to subtract 7 units from stock of 10.

**Question:** is selecting quantity in Java followed by an unpredicated UPDATE safe?

**Answer:** not by default. Use an atomic SQL UPDATE with `available_quantity >= :delta`, affected row count checks, and a suitable version/locking strategy.

### Exercise 14 — Query Spaces

A Hibernate `Session` native query reads `inventory_items` right after code modified an `InventoryItem` entity without flushing.

**Question:** what does `addSynchronizedEntityClass(InventoryItem.class)` help with?

**Guidance:** it supplies dependency metadata so Hibernate can consider auto-flush and query-cache synchronization per version. It does not auto-refresh managed entities after SQL DML.

### Exercise 15 — Choosing Minimal Synchronization

A service only runs a scalar native SELECT with no pending entity changes and holds no managed graph to refresh.

**Question:** is `flush(); clear();` needed?

**Answer:** not as a mandatory ritual. Synchronize only when there is a real dependency or stale state to resolve.

### Exercise 16 — Native INSERT

JDBC INSERTs a new row, and code calls `em.find` afterward.

**Question:** does Hibernate automatically invoke `@PrePersist` for this row?

**Answer:** no. Direct SQL INSERT bypasses the Java entity persist lifecycle. `find` simply loads the row per mapping and transaction visibility.

### Exercise 17 — Two Writers on One Row

Inside a transaction, a managed `Item` is modified, and then native SQL also modifies quantity without explicit flush ordering.

**Question:** what is the biggest risk?

**Guidance:** SQL execution order may differ from assumptions; stale entities, optimistic conflicts, or overwrites can occur. Design a single primary write path or explicit `flush -> SQL -> refresh` with version checks.

## 24. Summary

When SQL runs outside Hibernate's per-entity tracking, separate two concerns:

**Before SQL:** are there pending entity changes that the SQL needs to see? If so, `flush()` inside the active transaction to push changes to the database.

**After SQL:** did the SQL modify rows that Hibernate currently manages? If so, Java state can be stale. Use `refresh(entity)` to reload a single live entity; use `clear()` or a fresh context when bulk SQL affects many entities and the old managed graph is no longer needed. `detach(entity)` is a narrow-scope option to evict one entity from the context.

Key takeaways:

1. The persistence context is an **identity map/first-level cache**, not a database snapshot that automatically syncs external writes.
2. `flush` differs from `commit`: SQL having executed does not mean the transaction has committed.
3. `refresh` can overwrite unflushed Java edits.
4. `clear` detaches all managed objects and can discard pending changes; never use it casually in shared transactions.
5. Native SQL, JDBC, stored procedures, DB triggers, FK cascades, and JPQL/HQL bulk DML can all produce stale state.
6. `@Version` does not automatically protect native UPDATEs that ignore the version strategy.
7. Hibernate `NativeQuery` query-space synchronization aids auto-flush and cache coordination, **not** reloading Java objects.
8. `EntityManager.clear()` does not automatically evict second-level or query caches.
9. Transaction isolation can prevent `refresh` from seeing updates from other transactions; context refresh does not bypass MVCC rules.
10. Establish clear transaction/connection boundaries and prefer designs with one write path per row inside a unit of work.

One final visual reminder:

~~~text
              FLUSH
Managed entity -------> Database
       ^                   |
       |                   |
       +------ REFRESH ----+
            one entity

CLEAR:     stop managing all entities currently in the context.
DETACH:    stop managing one entity.
COMMIT:    commit the transaction; does NOT replace refresh/clear.
EVICT L2:  clear shared cache; does NOT replace L1 refresh.
~~~

### Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — persistence context, flush mode, refresh, clear, detach, native queries, and bulk DML.
- [Jakarta Persistence API](https://jakarta.ee/specifications/persistence/) — `EntityManager`, `FlushModeType`, `Cache`, and lifecycle contracts.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — Session, persistence context, flushing, native SQL, synchronizations, and caching by version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — flushing, native SQL queries, synchronization, and bulk update/delete sections.
- [Hibernate ORM 6.6 NativeQuery Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/query/NativeQuery.html) — `addSynchronizedEntityClass`, `addSynchronizedQuerySpace`, and native query APIs.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repository modifying queries and transactions.
- [Spring Data JPA @Modifying Javadoc](https://docs.spring.io/spring-data/jpa/reference/api/java/org/springframework/data/jpa/repository/Modifying.html) — `flushAutomatically`, `clearAutomatically`.

> Illustrative code assumes matching APIs, drivers, and schemas. Auto-flush behavior for native queries, query-space synchronization, result types, and cache invalidation can vary across Hibernate 5/6/7, `EntityManager`/`Session`, and flush modes. In real deployments, verify with integration tests on your project's exact database, Hibernate version, Spring transaction manager, and cache configuration.
