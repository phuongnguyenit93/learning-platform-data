# From Object Operations to the ActionQueue and SQL Sent via JDBC in Hibernate

When an application calls `entityManager.persist(entity)`, modifies a property of an entity, or calls `entityManager.remove(entity)`, Hibernate does not simply turn each Java line into an immediate SQL statement. It manages **object state inside the persistence context**, identifies changes that need synchronization, queues write operations in an **ActionQueue**, orders them according to internal rules, generates SQL tailored to the database, and executes it through **JDBC**. That synchronization process is called **flush**.

Understanding this path explains seemingly surprising behaviors: calling `persist()` without seeing `INSERT` yet; modifying just one object and having Hibernate emit `UPDATE`; calling `DELETE` before `INSERT` yet seeing SQL run afterward; a query unexpectedly triggering data writes; or a unique constraint failing even though Java code “deleted first, inserted later.”

> **Scope:** Examples use the Jakarta Persistence API (`jakarta.persistence`) and common behavior in Hibernate ORM 6.x. Hibernate 5 uses the `javax.persistence` package name and differs in some logging/internal details. The ordering of action groups and optimization capabilities may change by version, mapping, and configuration; specific SQL statement ordering should not be treated as a public ORM contract.

## 1. The Big Picture: From Java to the Database

~~~mermaid
flowchart TD
    A["Application: persist, find, edit field, remove"] --> B["EntityManager / Hibernate Session"]
    B --> C["Persistence context: managed entities, identity map, snapshots"]
    C --> D["Flush: dirty checking, cascades, collection synchronization"]
    D --> E["ActionQueue: INSERT, UPDATE, DELETE, collection actions"]
    E --> F["Order actions and generate SQL via mapping / Dialect"]
    F --> G["JDBC: PreparedStatement, parameter binding, execute/batch"]
    G --> H["Database: constraints, locks, transaction log, data"]
    H --> I["Result / exception / affected row count"]
    I --> B
    B --> J["Commit or rollback transaction"]
~~~

Three points in time should be distinguished:

1. **Object changes in memory:** after `item.setQuantity(12)`, the Java object already holds the new value.
2. **Flush executes SQL:** Hibernate sends write operations down to the database via JDBC. Data may already be written *within the open transaction*, but it is not yet committed.
3. **Transaction commit:** the database confirms the transaction. If the transaction rolls back, flushed changes are also discarded.

`flush()` is not synonymous with `commit()`; in normal transaction usage, `commit()` triggers a flush of pending changes before confirming the transaction. Read SQL statements, identifier retrieval, bulk operations, and some key-generation strategies may cross JDBC at different points from the regular write flow.

### Participating Components

| Component | Primary responsibility |
|---|---|
| `EntityManager` / `Session` | API for working with entities, queries, and persistence context lifecycle; `Session` is Hibernate's native API, `EntityManager` is the standard JPA API. |
| Persistence context (first-level cache) | Guarantees that one entity identity corresponds to one managed object in the same context, and stores change-tracking state and related collections. |
| Dirty checking | Determines which entities/properties changed compared to the state Hibernate is tracking. |
| Flush processing | Coordinates change detection, cascades, and preparing synchronization actions. |
| `ActionQueue` | Holds/coordinates entity and collection write actions, executing them in Hibernate-defined order. This is an internal structure, not an application API, so it depends on version. |
| Mapping metadata and SQL mutation machinery | Knows which table/columns an entity maps to, keys, associations, version, value generation, and SQL to emit. |
| `Dialect` | Adapts SQL syntax and capabilities to the database engine, such as PostgreSQL, MySQL, or Oracle. |
| JDBC | Prepares `PreparedStatement`, sets bind parameters, calls `executeUpdate()` or JDBC batching, and receives results/errors from the driver. |
| Database | Executes SQL, enforces constraints, manages transactions, and determines success/failure. |

## 2. Persistence Context: Where Objects Enter Tracked State

Hibernate cannot generate the right SQL unless it knows which objects are new, which objects are managed, and which changes occurred. Hence you must understand the **entity lifecycle**:

| State | Meaning | Effect at flush |
|---|---|---|
| **Transient / new** | Java object not in a persistence context, not registered for persistence. | Changing fields alone generates no SQL. |
| **Managed / persistent** | Entity attached to a persistence context; Hibernate tracks identity and changes. | Eligible changes can lead to corresponding `INSERT`/`UPDATE`/`DELETE`. |
| **Detached** | Entity previously managed but separated from the context. | Modifying only a detached object does not make the current context automatically update the DB. |
| **Removed** | Managed entity marked for deletion. | Hibernate prepares a `DELETE` action, normally executed on flush. |

~~~java
InventoryItem item = new InventoryItem("KB-01", 10); // transient
entityManager.persist(item);                         // managed
item.increase(5);                                    // mutate managed state
entityManager.flush();                               // synchronize to SQL
entityManager.detach(item);                          // detached
item.increase(1);                                    // no longer automatically synchronized
~~~

A persistence context has an **identity map**: within the same context, two lookups for the same entity type and primary key typically return the same Java *instance*:

~~~java
InventoryItem a = entityManager.find(InventoryItem.class, 42L);
InventoryItem b = entityManager.find(InventoryItem.class, 42L);
assert a == b;
~~~

This also explains why a query can return an entity from the context without running an extra `SELECT`, and why a managed object modified in memory can show the new value before emitting `UPDATE`. The first-level cache is bound to the persistence context; it differs from the second-level cache (if enabled), which shares data across multiple sessions according to cache policies.

Typically Hibernate stores a **snapshot** of entity state when loading from the database or after synchronization, then compares it with current state during dirty checking. When using **bytecode enhancement** with change tracking, Hibernate can recognize modified fields without necessarily comparing all attributes the same way. This implementation difference does not alter the principle: a Java object changing does not mean SQL is sent immediately.

## 3. End-to-End Example: `persist()`, Modify Object, Flush, Then Commit

Consider this simple entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {
    @Id
    @SequenceGenerator(
        name = "inventory_item_seq_gen",
        sequenceName = "inventory_item_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "inventory_item_seq_gen"
    )
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    private long version;

    protected InventoryItem() {} // JPA requires a no-arg constructor

    public InventoryItem(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() { return id; }
    public int getQuantity() { return quantity; }

    public void increase(int amount) {
        if (amount <= 0) throw new IllegalArgumentException("amount");
        quantity += amount;
    }
}
~~~

With a `RESOURCE_LOCAL` transaction, the application runs:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

InventoryItem item = new InventoryItem("KB-01", 10);
entityManager.persist(item);   // (A) put entity into context
item.increase(5);              // (B) quantity becomes 15
entityManager.flush();         // (C) first synchronization
item.increase(2);              // (D) quantity becomes 17

tx.commit();                   // (E) flush pending work, then commit
~~~

Assume PostgreSQL, the table and sequence already exist, and there are no special triggers/defaults. An **illustrative SQL progression** could be:

~~~sql
-- (A) Hibernate needs the identifier from the sequence:
select nextval('inventory_item_seq');

-- (C) First flush: the entity's final state at this point is quantity = 15
insert into inventory_item (quantity, sku, version, id)
values (?, ?, ?, ?);
-- bind: 15, 'KB-01', 0, <allocated id>

-- (E) Commit requires synchronizing changes made after the previous flush:
update inventory_item
set quantity = ?, sku = ?, version = ?
where id = ? and version = ?;
-- example bind: 17, 'KB-01', 1, <id>, 0
~~~

The exact column list and bind positions are determined by mapping, configuration, and version. With normal mappings, `UPDATE` can include multiple updatable columns even when only `quantity` changed; `@DynamicUpdate` is an option for Hibernate to generate SQL based on dirty columns, though its impact on statement reuse and batching should be considered.

| Point in time | State in Java | Synchronization state |
|---|---|---|
| Newly `new`ed | `quantity = 10` | No persistence action yet. |
| After `persist()` | Managed, `quantity = 10` | May have fetched ID via sequence SQL; normally no `INSERT` into entity table yet. |
| After `increase(5)` | Managed, `quantity = 15` | No `UPDATE` needed: row has not been inserted yet. |
| After `flush()` | Managed, `quantity = 15` | `INSERT` succeeded in transaction; snapshot synchronized. |
| After `increase(2)` | Managed, `quantity = 17` | Entity is dirty again; SQL not necessarily emitted immediately. |
| After `commit()` | New value synchronized | `UPDATE` sent over JDBC before commit; DB commits if no errors occur. |

Note: even when an ID is already populated after `persist()`, that **does not prove the row exists in the table**. A sequence can allocate keys before insertion. Conversely, with `GenerationType.IDENTITY`, Hibernate typically has to execute `INSERT` earlier so the database generates the ID; this is a notable exception to the “defer writes until flush” model.

In Spring applications or JTA environments, transactions are usually managed via `@Transactional`/container. In that case you do not manually call `entityManager.getTransaction()` as in the `RESOURCE_LOCAL` example; the meaning of managed state and flush remains essentially the same.

## 4. From API Calls to Pending Actions

Not every API call maps to a single SQL statement or an immediately queued action:

| Application operation | How Hibernate handles it | When does SQL typically occur? |
|---|---|---|
| `persist(newEntity)` | Registers new entity, applies cascade persist, resolves identifier, prepares insert. | Usually at flush; exceptions exist for ID retrieval or early insert due to generator/mapping. |
| `find(Entity.class, id)` | Checks persistence context, reads database if needed, puts result into context. | `SELECT` may run immediately if not already in context/cache. |
| Calling setter on managed entity | Changes Java state; dirty checking records differences at the appropriate time. | `UPDATE` is typically prepared at flush. |
| `remove(managedEntity)` | Marks entity removed, processes cascade remove. | `DELETE` usually at flush; certain side effects/cascades may query additional data. |
| Mutating persistent collection | Hibernate tracks collection/association and relationship owner. | May emit SQL for child table/join table at flush. |
| `merge(detachedEntity)` | Finds/creates managed instance and **copies state** from detached object into it; may cascade merge. | May `SELECT` first; `INSERT`/`UPDATE` depending on state and dirty check at flush. |
| `refresh(entity)` | Reloads state from DB and updates the managed instance. | Usually emits `SELECT`; unflushed changes on that entity may be overwritten. |
| JPQL/HQL bulk `update`/`delete` | Executes bulk command directly instead of mutating managed entities one by one. | Bulk SQL runs at `executeUpdate()`; may require prior flush and does not automatically update all managed objects. |

A few consequences:

- **No need to call `save()` after every setter.** For a managed entity, Hibernate relies on dirty checking to generate `UPDATE`. `save()` is a Hibernate API with its own history; `persist()`/`merge()` are standard JPA operations with distinct semantics.
- **`merge()` does not make the detached object itself managed.** The instance returned by `merge()` is the one to continue operating on if changes should be tracked.
- **Unmanaged objects are not automatically saved.** A DTO or detached entity can be modified endlessly without Hibernate generating a matching `UPDATE` unless an appropriate state-attaching operation is performed.
- **Cascade is a lifecycle propagation policy**, not a guarantee that every SQL statement runs immediately after the Java call. Database constraints and the owning side of relationships remain decisive for correctness.

## 5. Flush: The Transition Point from Object State to SQL

You can picture a flush in logical steps:

1. Hibernate inspects the persistence context and the state of managed entities/collections.
2. It performs necessary work such as cascades, dirty checking, version checks, and determining inserts/updates/deletes or collection changes.
3. It enqueues/finalizes write operations as executable actions in `ActionQueue`.
4. It resolves action ordering and dependency conditions (foreign keys, collections, orphan removal, identifiers, etc.).
5. It generates or reuses SQL matching mappings and dialect; binds parameters to JDBC statements/batches.
6. JDBC sends SQL to the DB; results and errors return to Hibernate. Hibernate updates bookkeeping/snapshots upon successful flush.

This is a **conceptual model**, not a fixed internal call sequence: for example, an insert action can be created at `persist()` time; updates are typically detected at flush; collections have their own tracking; and some SQL may already have executed before flush.

### When Does Flush Happen?

- **Explicit call** to `entityManager.flush()` / `session.flush()`.
- **Before commit** in normal managed transactions with changes to synchronize.
- **Before certain queries** when the flush mode requires consistency between pending state and query results. With Hibernate `AUTO`, JPQL/HQL queries involving tables with pending changes usually trigger flush; native SQL has specific rules depending on whether `EntityManager` or `Session` is used and how synchronization spaces are declared.
- **When a framework explicitly requests it**, such as repository methods with a flush option; this is simply calling flush through an API layer.

Common flush modes:

| Flush mode | Practical meaning |
|---|---|
| `AUTO` (typical) | Hibernate decides when to flush as needed, including before commit and before certain queries that could be affected by unsynchronized changes. |
| `COMMIT` | Mainly defers flush until commit; how well queries see unflushed changes can depend on provider and context. |
| `ALWAYS` (Hibernate) | Flushes before every query executed through the session as defined by Hibernate; can easily increase overhead. |
| `MANUAL` (Hibernate) | Application must explicitly flush at appropriate points; do not use casually in write transactions. |

Standard JPA defines `FlushModeType.AUTO` and `FlushModeType.COMMIT`; `ALWAYS` and `MANUAL` are Hibernate-specific modes. Do not assume every `SELECT` always flushes or every `SELECT` always skips flushing.

~~~java
tx.begin();

InventoryItem item = entityManager.find(InventoryItem.class, 42L);
item.increase(3);

// In AUTO mode, querying the same table can cause UPDATE to flush before SELECT.
List<InventoryItem> rows = entityManager.createQuery(
    "select i from InventoryItem i where i.quantity > :min",
    InventoryItem.class
).setParameter("min", 10).getResultList();

tx.commit();
~~~

A query triggering flush does not mean Hibernate “commits early.” The transaction remains open until commit or rollback.

### Flush Does Not Necessarily Generate SQL

If no write operations are pending, dirty checking finds no changes, or entities were only read, a flush may **produce no DML**. Reading a property, calling a setter with the same value (depending on dirty-tracking and comparison mechanisms), or calling `flush()` repeatedly does not guarantee a new `UPDATE`.

Conversely, annotations and mappings can force Hibernate to do more work than a single statement: entities in multi-table inheritance mappings; secondary tables; associations with join tables; cascades; orphan removal; or IDs needing early retrieval.

## 6. ActionQueue: The Queue Coordinating Write Operations

`ActionQueue` is an internal Hibernate structure that manages operations to be executed on flush. It should not be thought of as a simple FIFO list where “earlier Java call means earlier SQL.” Different action types can live in separate groups/queues and execute according to priority rules.

In Hibernate ORM 6.x, documentation on **flush operation order** presents the typical action group order as follows (illustrative internal class names):

| Group order | Action type |
|---:|---|
| 1 | `OrphanRemovalAction`: removes orphans according to mapping rules. |
| 2 | `EntityInsertAction` / `EntityIdentityInsertAction`: inserts entities. |
| 3 | `EntityUpdateAction`: updates entities. |
| 4 | `QueuedOperationCollectionAction`: queued collection operations. |
| 5 | `CollectionRemoveAction`: removes corresponding associations/collections. |
| 6 | `CollectionUpdateAction`: updates collections. |
| 7 | `CollectionRecreateAction`: recreates collections. |
| 8 | `EntityDeleteAction`: deletes entities. |

These names serve architectural explanation; do not depend on them in business code or write tests forcing SQL into one rigid detailed order. Within the same entity group, Hibernate can reorder actions when ordering is enabled to support batching and relationship handling.

### Example: “Delete First, Insert Later” in Java Can Still Insert First

Assume the table has a unique constraint on `sku`:

~~~java
tx.begin();
InventoryItem oldItem = entityManager.find(InventoryItem.class, oldId);
entityManager.remove(oldItem);
entityManager.persist(new InventoryItem("SKU-CU", 5));
tx.commit();
~~~

If `oldItem.sku` is `"SKU-CU"`, within the same flush Hibernate can execute the new `INSERT` **before** the `DELETE` of the old entity. The unique constraint will reject the `INSERT`, even though the code called `remove()` before `persist()`.

If you genuinely need to delete and reuse a unique value within the same transaction, you can place an **explicit flush boundary**:

~~~java
tx.begin();
InventoryItem oldItem = entityManager.find(InventoryItem.class, oldId);
entityManager.remove(oldItem);
entityManager.flush(); // force DELETE to be sent first

entityManager.persist(new InventoryItem("SKU-CU", 5));
tx.commit();           // INSERT in the subsequent flush
~~~

This only resolves SQL send order within the current transaction; it does not replace proper uniqueness/concurrency design. Foreign key constraints, cascades, and database constraints may require a different fix. In DBMSs supporting deferrable constraints, constraint-checking policies can also affect behavior.

### What Does Action Ordering Serve?

First, it ensures ORM/collection operation groups are processed consistently. When optimizing batching, Hibernate can also group similar SQL statements to reduce JDBC round trips. Still, action ordering rules **do not mean Hibernate can solve every foreign-key cycle**: mappings must correctly identify the relationship owner; some schemas require extra inserts/updates, appropriate nullable configuration, or changes to how writes are structured.

## 7. Entity Relationships: Cascades, Foreign Keys, and Collection Actions

Suppose the `purchase_order` table has `purchase_order_line` rows; each row holds `order_id` referencing the order.

~~~java
@Entity
@Table(name = "purchase_order")
class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    Long id;

    @OneToMany(mappedBy = "order",
               cascade = CascadeType.ALL,
               orphanRemoval = true)
    List<OrderLine> lines = new ArrayList<>();

    void addLine(OrderLine line) {
        lines.add(line);
        line.order = this; // update owning side
    }

    void removeLine(OrderLine line) {
        lines.remove(line);
        line.order = null;
    }
}

@Entity
@Table(name = "purchase_order_line")
class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    PurchaseOrder order; // owning side determines FK order_id

    String sku;
}
~~~

~~~java
PurchaseOrder order = new PurchaseOrder();
OrderLine line = new OrderLine();
line.sku = "BOOK-01";
order.addLine(line);

entityManager.persist(order); // cascades PERSIST to line
entityManager.flush();
~~~

A typical outcome is that Hibernate inserts the `purchase_order` row first and then inserts the `purchase_order_line` row with a valid `order_id`. Setting `line.order = this` is crucial: `@ManyToOne` is the **owning side** of the foreign key. Adding an element only to `order.lines` without setting the owning side can leave the FK missing or wrong, even if the Java list looks correct.

When a managed line is removed from the collection and `orphanRemoval = true`, Hibernate can schedule deletion of the child row at flush. This differs from merely removing an element from a Java `ArrayList` not managed by Hibernate. With many-to-many relationships or collections using a join table, SQL may act on the join table rather than directly updating an FK column on the target entity.

**Do not mix up three concepts:**

- `CascadeType.PERSIST` / `REMOVE`: propagates lifecycle operations to related entities.
- `orphanRemoval = true`: deletes a child entity when removed from the parent–child relationship according to the mapping.
- `ON DELETE CASCADE` in the database: the DB deletes dependent rows upon receiving `DELETE`; Hibernate may use or remain unaware of DB-performed changes depending on the mapping.

Hibernate decides SQL based on **owning side, cascades, collection state, foreign keys, and mapping configuration**, not solely on the shape of the Java object graph.

## 8. How Is SQL Generated and Sent Through JDBC?

For an `EntityUpdateAction`, Hibernate needs mapping metadata such as table name, columns to write, identifier, version, and field values. From there it prepares parameterized SQL with placeholders:

~~~sql
update inventory_item
set quantity = ?, version = ?
where id = ? and version = ?
~~~

Hibernate then passes parameters via JDBC rather than concatenating values directly into the SQL string:

~~~java
// Conceptual JDBC illustration, not Hibernate internal source code:
PreparedStatement ps = connection.prepareStatement(
    "update inventory_item set quantity = ?, version = ? " +
    "where id = ? and version = ?"
);
ps.setInt(1, 17);
ps.setLong(2, 1L);
ps.setLong(3, 42L);
ps.setLong(4, 0L);
int affected = ps.executeUpdate();
~~~

The flow can be summarized as:

~~~mermaid
sequenceDiagram
    participant App as Java application
    participant PC as Persistence context
    participant AQ as ActionQueue
    participant JDBC as JDBC driver
    participant DB as Database

    App->>PC: persist(entity), modify fields
    Note over PC: Hold managed state, track dirty changes
    App->>PC: flush() / commit()
    PC->>AQ: Prepare insert/update/delete actions
    AQ->>JDBC: Prepare SQL + bind parameters
    JDBC->>DB: executeUpdate() / executeBatch()
    DB-->>JDBC: affected rows / constraint error
    JDBC-->>AQ: Result
    AQ-->>PC: Complete flush or throw exception
    App->>DB: commit/rollback via transaction coordinator
~~~

In a real application, the transaction coordinator, SQL mutation executors, JDBC batching, connection management, and driver add intermediate layers. The diagram intentionally preserves the essential boundaries.

### Role of Dialect and Prepared Statements

Hibernate uses the dialect to know DBMS-specific syntax and capabilities: fetching sequence values, pagination, key handling, returning/generation clauses, data types, and certain DML statements. Thus the same entity can produce different SQL on PostgreSQL versus another DBMS.

Prepared statements separate the **SQL statement** from **bind values**, help the driver handle data types, reduce SQL injection risk for properly bound parameters, and enable JDBC statement/batch reuse depending on driver capabilities. That does not mean all SQL is identical across all databases, nor that Hibernate automatically optimizes every query.

### `@Version` and Updated Row Count

In the `InventoryItem` example with `@Version`, Hibernate typically puts the old version in the `WHERE` clause of `UPDATE` and increments version on write. If another transaction has already updated or deleted the row, the statement may affect **0 rows**; Hibernate detects the optimistic locking conflict and throws an appropriate exception (such as `OptimisticLockException` / stale state exception depending on API).

The application must handle the exception by rolling back/closing the session appropriately, then deciding whether to retry in a new transaction if business rules allow. After an SQL/flush error, do not assume the current persistence context remains clean to continue work as if nothing happened.

## 9. When SQL Runs Also Depends on Primary Key Generation

`@GeneratedValue` does more than decide ID values; it affects the ability to defer `INSERT` and batch statements.

| Strategy | Common way to obtain ID | Impact on DML timing |
|---|---|---|
| `SEQUENCE` | Retrieves values from a database sequence; may use optimizer/pooled allocation. | Can fetch ID upfront, defer `INSERT` until flush, and leverage batching. |
| `IDENTITY` | DB generates ID upon insert. | Usually must insert early to retrieve ID, hindering JDBC batching for that entity's inserts; exceptions depend on version and context. |
| `TABLE` | Uses a separate table to allocate identifiers. | Extra DB operations to allocate IDs; cost/locking depends on implementation. |
| `UUID` or application-assigned ID | Can be generated on the application/provider side. | Normally does not wait on insert to know the ID, though still depends on mapping. |

With `SEQUENCE`, seeing `select nextval(...)` after `persist()` **is not the entity insert statement**. With `IDENTITY`, logs can show the insert happening immediately so Hibernate has the primary key for subsequent operations.

An application needing bulk inserts should inspect its ID strategy alongside JDBC batching; setting `hibernate.jdbc.batch_size` alone does not guarantee every `INSERT` will be batched.

## 10. JDBC Batching and Ordering Actions

When multiple operations share the same SQL shape, Hibernate can group them into a JDBC batch, reducing database round trips:

~~~java
tx.begin();
for (int i = 0; i < 100; i++) {
    entityManager.persist(new InventoryItem("SKU-" + i, i));
}
tx.commit();
~~~

Example Hibernate configuration:

~~~properties
hibernate.jdbc.batch_size=30
hibernate.order_inserts=true
hibernate.order_updates=true
hibernate.generate_statistics=true
~~~

- `hibernate.jdbc.batch_size`: caps the JDBC batch size Hibernate groups together; 30 is only an illustrative value and should be measured against workload/driver.
- `hibernate.order_inserts`: allows ordering inserts to increase the chance that matching SQL statements are grouped; SQL order across entities may differ from `persist()` order.
- `hibernate.order_updates`: allows ordering updates, often improving batch effectiveness and reducing deadlocks in some workloads, though not guaranteeing zero deadlocks.
- `hibernate.generate_statistics`: provides Hibernate statistics to observe during performance testing; should not be enabled unconditionally in overhead-sensitive systems.

Batches can be split when SQL differs (different tables, columns, mappings/dynamic SQL), when the driver lacks proper support, when flushes interleave, or when identifier generation requires early inserts. `@DynamicUpdate` can reduce written columns yet produce many distinct SQL shapes, making batching harder; weigh it against real workloads.

For loops over thousands of entities, the persistence context also accumulates objects/snapshots. A batch-processing strategy can look like:

~~~java
tx.begin();
for (int i = 0; i < 10_000; i++) {
    entityManager.persist(new InventoryItem("SKU-" + i, i));
    if (i > 0 && i % 50 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}
tx.commit();
~~~

`flush()` pushes pending operations to the database; `clear()` detaches managed entities to release tracking resources. Use this pair only when the detached objects no longer need to behave as managed for the rest of the transaction. **Calling `clear()` before flush can lose unsynchronized changes.** Real code must handle transaction rollback and choose batch sizes based on measurement.

## 11. SQL Logs: Seeing Statements Is Not Enough to Understand the Whole Pipeline

To confirm when Hibernate sends SQL, inspect SQL, bind parameters, and transaction boundaries together. Logging example for Hibernate 6:

~~~properties
# Example logger configuration (prefix syntax depends on logging framework).
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

In Spring Boot, those example lines can go into `application.properties`. In Hibernate 5, the bind parameter logger name may differ (such as `BasicBinder`'s logger). `hibernate.show_sql=true` can be used for quick experiments, though structured logging is usually better for correlating requests, threads, and transactions.

Sample log output might show:

~~~text
DEBUG org.hibernate.SQL : select nextval('inventory_item_seq')
DEBUG org.hibernate.SQL : insert into inventory_item (quantity,sku,version,id) values (?,?,?,?)
TRACE org.hibernate.orm.jdbc.bind : binding parameter (1:INTEGER) <- [15]
TRACE org.hibernate.orm.jdbc.bind : binding parameter (2:VARCHAR) <- [KB-01]
~~~

Logger names, bind output, and actual SQL depend on version/driver/mapping. SQL logs can expose sensitive data through bind values: enable tracing only in environments and timeframes compliant with your system's data policy.

**How to read logs properly:**

1. Identify which transaction and persistence context are active.
2. Mark the locations of `persist()`, setters, queries, `flush()`, and commit.
3. Distinguish `SELECT` for loading entities / fetching sequences from `INSERT`, `UPDATE`, and `DELETE`.
4. Check bind values and `WHERE` clauses, especially ID, version, and FKs.
5. Correlate batch execution and exceptions; the number of printed SQL lines does not always correspond one-to-one with JDBC round trips.

For deeper programmatic observation, you can use `StatementInspector` to inspect SQL before it is sent, Hibernate `Statistics` to inspect entity insert/update/delete counts, flushes, and statements, along with connection pool/DB metrics. Do not infer commit timing from an `INSERT` log line alone.

## 12. Easily Confused Situations and How to Analyze Them

### 12.1. “`persist()` succeeded yet the row is not in the database”

Check whether the entity is still inside the persistence context, whether the transaction has flushed/committed, whether the ID generator allocated a value early, and whether the DB inspection tool is reading from **another transaction**. Under normal isolation, another transaction will not necessarily see uncommitted data. Never treat having an `id` as proof that the row is committed.

### 12.2. “I didn't call `update()`, yet there is an `UPDATE`”

Modified managed entities are detected by dirty checking. Inspect setters, mappers, entity callbacks, collection mutations, cascades, and flush points. With `@Version`, Hibernate also manages version numbers to detect concurrent updates. JPA does not require the application to call `update()` on a managed entity.

### 12.3. “After calling `flush()`, is the data safe?”

Not yet. Flush only synchronizes SQL operations within the transaction; the transaction can still roll back. Even after a successful `INSERT`, an error in a later SQL statement can force the entire transaction to roll back.

### 12.4. “I modified an entity and ran a query; why did the query trigger an SQL update?”

In `AUTO` flush mode, Hibernate may flush before a query to prevent the query from reading results inconsistent with pending changes. Check query spaces, query type (JPQL/HQL vs. native), `EntityManager`/`Session` API, flush mode, and synchronization settings.

### 12.5. “Deleted first then inserted with the same unique key, yet it still failed”

`ActionQueue` typically processes the insert group before the entity delete group. If a delete-first boundary is required, use an intentional flush after delete or redesign the business operation to avoid unique key contention; do not rely on Java method call order.

### 12.6. “I changed the child list, yet the DB did not update the FK”

Check whether the entity/collection is managed, which side is the owning side, whether both sides of a bidirectional relationship are updated consistently, and whether cascade/orphan removal settings are right. With `@OneToMany(mappedBy = "...")`, the `@ManyToOne` side usually owns the FK.

### 12.7. “I ran a JPQL bulk update, yet already-loaded entities still hold old values”

Bulk JPQL/HQL `UPDATE`/`DELETE` does not pass through individual managed-entity dirty checking like setters and can leave context state **out of sync with the DB**. Proactively handle flushing before bulk operations per your transaction strategy, then `clear()`/`refresh()` or use a separate transaction when appropriate. Do not assume bulk SQL automatically updates all loaded objects.

### 12.8. “After a constraint error, can I fix the entity and flush again?”

Do not reuse the session/persistence context of a failed transaction as though all actions and snapshots remain consistent. The safe approach is to roll back the transaction, discard the broken context, and retry the operation in a fresh transaction/context if needed.

## 13. Distinguishing Easily Confused Boundaries

| Two concepts | Core difference |
|---|---|
| `persist()` vs. `flush()` | Puts a new entity into managed state vs. synchronizes pending write operations with the DB. |
| `flush()` vs. `commit()` | Executes SQL within a transaction vs. confirms the transaction. |
| First-level cache vs. database | Managed objects in RAM can hold unsaved or uncommitted values. |
| Dirty checking vs. `UPDATE` | Dirty checking detects changes; `UPDATE` is the SQL operation that may be emitted afterward. |
| `ActionQueue` vs. JDBC batch | ActionQueue coordinates write operations; batching is the JDBC mechanism grouping similar statements to cut execution/round-trip count. |
| Cascade vs. action order | Cascade decides which lifecycle operations propagate to related objects; action order decides the order SQL groups run at flush. |
| JPQL bulk DML vs. managed entity mutation | Bulk DML operates directly via the query; managed mutation relies on the persistence context and dirty checking. |
| SQL log vs. committed transaction | SQL logs show statements prepared/executed; commit can still fail or the transaction may roll back. |

## 14. Hands-On Verification of the Pipeline

Use a test database with SQL + bind value logging enabled, then run through:

**Experiment A — multiple edits before flush**

~~~java
tx.begin();
InventoryItem item = new InventoryItem("EX-A", 1);
entityManager.persist(item);
item.increase(1);
item.increase(1);
entityManager.flush();
tx.commit();
~~~

Prediction: with `SEQUENCE`, there is usually an ID fetch and **one `INSERT`** writing `quantity = 3`; there are not necessarily two `UPDATE`s just because `increase()` was called twice.

**Experiment B — editing after flush**

~~~java
tx.begin();
InventoryItem item = new InventoryItem("EX-B", 1);
entityManager.persist(item);
entityManager.flush(); // INSERT quantity = 1
item.increase(2);
tx.commit();           // UPDATE quantity = 3
~~~

Prediction: usually an `INSERT` at the first flush and an `UPDATE` at the commit flush.

**Experiment C — flush then rollback**

~~~java
tx.begin();
entityManager.persist(new InventoryItem("EX-C", 7));
entityManager.flush(); // INSERT may already have run
tx.rollback();         // discard transaction changes
~~~

Prediction: logs may show `INSERT` was sent, yet when queried in a new transaction, row `EX-C` does not exist. Values allocated by a sequence may not be reverted after rollback; that is distinct from the atomicity of the insert.

**Experiment D — impact of a unique constraint**

Create a row with `sku = "EX-D"`, then in a new transaction `remove()` that row and `persist()` a new row also having `sku = "EX-D"`. Observe SQL ordering and unique errors (if any). Repeat with `flush()` between the two calls to see why a flush boundary changes SQL send order.

Predictions should be verified against your project's actual Hibernate version, database, flush mode, mappings, and configuration. The goal is to separate **when objects change**, **when actions are created/executed**, and **when the transaction commits**.

## 15. How to Reason When Encountering “Unexpected” SQL

When analyzing any `INSERT`, `UPDATE`, or `DELETE` emitted by Hibernate, walk through this checklist:

1. **What state is the entity in?** Transient, managed, detached, or removed? Which persistence context manages it?
2. **Which operation changed its state?** `persist()`, setter, merge, remove, cascade, or collection change?
3. **What triggered flush?** Explicit flush, commit, query, or framework?
4. **Which ActionQueue group does the action belong to?** Insert, update, delete, or collection/orphan action? Was it reordered?
5. **What SQL does mapping produce?** Table/columns, owning-side FK, identifier strategy, version, and dialect?
6. **How did JDBC execute it?** Single statement or batch, which bind values, how many affected rows?
7. **How did the transaction end?** Commit, rollback, constraint violation, or optimistic-lock conflict?

This chain of reasoning explains most of Hibernate's write behavior: **Java objects represent desired state, the persistence context tracks that state, flush converts it into ordered actions, JDBC sends SQL, and the database and transaction determine the final outcome.**
