# Flush Turns Pending Changes into SQL in Hibernate

One of Hibernate's defining characteristics is that **modifying a Java object does not necessarily emit a SQL statement at the moment of change**. When an entity is *managed* inside a persistence context, the application can invoke domain methods, assign attributes, add elements to collections, or mark entities for deletion. Hibernate records the state to synchronize, and then **flushes** to push pending changes to the database using the appropriate `INSERT`, `UPDATE`, and `DELETE` statements.

Example:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    order.confirm();       // Java state has changed.

    entityManager.flush(); // Hibernate synchronizes SQL to the database.

    // Not committed yet: the transaction can still roll back.
}
```

In this example, `order.confirm()` modifies the state of a **managed entity**. Hibernate does not require the application to write `UPDATE purchase_orders ...` by hand; *dirty checking* identifies what data changed, and *flush* is the point at which the ORM synchronizes operations to the database.

The most important principle to understand is:

> **Flush synchronizes the persistence context with the database within the scope of a transaction; flush does not mean commit and does not guarantee durability to other transactions.**

This lesson explains the flush mechanism, operation ordering in the action queue, flush modes, the relationship with dirty checking and transactions, effects on foreign keys, collections, generated values, versions, queries, batch processing, and common mistakes.

## 1. Placing flush in Hibernate's processing pipeline

Consider a transaction modifying an order. The process can be divided into the following stages:

```mermaid
sequenceDiagram
    participant App as Application
    participant PC as Persistence context
    participant H as Hibernate
    participant DB as Database

    App->>H: find(PurchaseOrder, id)
    H->>DB: SELECT ...
    DB-->>H: Existing data
    H->>PC: Manage entity and initial state
    H-->>App: Managed entity
    App->>App: order.confirm()
    Note over App,PC: Java object changed<br/>SQL UPDATE may not have run yet
    App->>H: flush()
    H->>PC: Dirty checking and process pending operations
    H->>DB: UPDATE ... WHERE id = ? ...
    DB-->>H: SQL execution result
    H-->>App: flush completed
    Note over App,DB: Transaction is still open
    App->>H: commit via transaction manager
    H->>DB: COMMIT
```

Three layers of state must be distinguished:

| Layer | What does it hold? | When are changes observed? |
|---|---|---|
| **Java object** | Fields of the managed entity | Immediately when a method/setter updates the field |
| **Hibernate persistence context** | Managed entities, snapshots, and pending synchronization work | When an entity is loaded, persisted, modified, removed, or a collection changes |
| **Database transaction** | SQL statements executed but possibly uncommitted | After SQL executes; other transactions see them per isolation/commit |

**Not every pending change is a pre-built SQL statement ready the instant a setter runs.** For managed entities, Hibernate typically determines dirty state during flush and then plans/sends SQL. For other operations like persist or remove, the ORM may already register the necessary actions to execute at the appropriate time.

### 1.1. Brief definition

`EntityManager.flush()` requests the persistence provider to synchronize the state of the persistence context with the database. In Hibernate, this work may include:

- Inserting newly persisted entities.
- Updating managed entities with dirty attributes.
- Deleting entities marked as removed.
- Synchronizing collection/join-table changes per mapping.
- Handling certain operations related to cascades, orphan removal, and generated values.
- Executing SQL in the order Hibernate needs to satisfy mapping, identity, and dependency constraints.

**Flush does not clear the persistence context.** After flush, entities normally remain managed unless another operation/lifecycle event detaches or removes them. To detach entities from the context, JPA uses `detach` or `clear`, not `flush`.

### 1.2. Flush is not an UPDATE command for one specific entity

`entityManager.flush()` synchronizes **pending changes in the persistence context**, not just the most recent object the code touched. If a transaction modified 10 entities across different tables, a flush call can push SQL for all 10 entities.

```java
Customer customer =
    entityManager.find(Customer.class, customerId);
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

customer.rename("Tên mới");
order.confirm();

entityManager.flush();
// Can synchronize both customer and order.
```

Therefore, you should not place flush inside a helper assuming it only affects a subset of data. Hibernate has its own APIs and mechanisms around query spaces/flush mode, but JPA's `EntityManager.flush()` is a persistence-context-level synchronization request.

## 2. How do dirty checking and flush work together?

**Dirty checking** answers the question "does the current state differ from the state Hibernate previously knew?". **Flush** answers the question "is it time to turn these valid changes into database operations?".

Example entity:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_seq"
    )
    @SequenceGenerator(
        name = "purchase_order_seq",
        sequenceName = "purchase_order_seq",
        allocationSize = 1
    )
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "delivery_note", length = 500)
    private String deliveryNote;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected PurchaseOrder() {}

    public PurchaseOrder(String deliveryNote) {
        this.status = OrderStatus.DRAFT;
        changeDeliveryNote(deliveryNote);
        this.updatedAt = Instant.now();
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft orders may be confirmed");
        }
        status = OrderStatus.CONFIRMED;
        updatedAt = Instant.now();
    }

    public void changeDeliveryNote(String newNote) {
        if (newNote != null && newNote.length() > 500) {
            throw new IllegalArgumentException("Note too long");
        }
        deliveryNote = newNote;
    }

    public Long getId() { return id; }
    public long getVersion() { return version; }
    public OrderStatus getStatus() { return status; }
    public String getDeliveryNote() { return deliveryNote; }
}

public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
```

With `GenerationType.SEQUENCE`, Hibernate can request a value from the sequence before the `INSERT`. This example assumes the DBMS supports the corresponding sequence and the schema has been prepared by migrations. With `IDENTITY`, the timing of the insert to obtain the ID can differ.

### 2.1. A managed entity changes state

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.confirm();

// order.getStatus() is now CONFIRMED in RAM.
// The database does not necessarily have an UPDATE yet.
```

When `find` loads the entity, Hibernate may keep an original state snapshot (*loaded state*) or use corresponding tracking strategies. After `confirm` modifies fields, Hibernate identifies differences and schedules an update at flush time.

```mermaid
flowchart LR
    A["Load order<br/>status = DRAFT"] --> B["Snapshot/managed state"]
    B --> C["order.confirm()<br/>status = CONFIRMED"]
    C --> D["flush"]
    D --> E{"Entity dirty?"}
    E -- "Yes" --> F["Hibernate generates/executes UPDATE"]
    E -- "No" --> G["No UPDATE needed<br/>for this change alone"]
```

With `@Version`, the entity update typically includes an optimistic locking condition:

```sql
UPDATE purchase_orders
SET status = ?,
    delivery_note = ?,
    updated_at = ?,
    row_version = ?
WHERE id = ?
  AND row_version = ?;
```

This is an illustrative example. The number of columns and parameter ordering depend on mapping, `@DynamicUpdate`, Hibernate version, and `Dialect`. What to retain is that Hibernate **does not issue an UPDATE merely because a getter was called**; it relies on managed state and flush events.

### 2.2. Without changes, there may be no SQL UPDATE

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.changeDeliveryNote(order.getDeliveryNote());

entityManager.flush();
```

If the current value equals the prior state per the corresponding mapping/tracking, Hibernate may skip scheduling an update for the entity. Do not assume "calling a setter always generates SQL".

Conversely, if a custom mutable value has incorrect snapshot/equality semantics, Hibernate may **miss updates** or emit unnecessary updates. That is a dirty checking issue; calling flush repeatedly will not fix a mapping that misidentifies dirty state.

### 2.3. Bytecode enhancement does not change the meaning of flush

Hibernate can use bytecode enhancement to support dirty tracking directly on the entity. How dirty fields are recognized may differ from snapshot comparison, but the SQL synchronization point is still governed by flush mode and transaction.

In particular, mutating deep contents inside a mutable object such as JSON/map is not necessarily equivalent to reassigning an entity field. Mutability metadata, deep copying, and equality can still matter; do not treat enhancement as a promise to detect every nested mutation.

## 3. What operations are waiting to be flushed?

A persistence context can hold many kinds of pending synchronization work:

| Java operation | Work Hibernate may need to perform at flush | SQL example |
|---|---|---|
| `persist(newEntity)` | Insert new entity | `INSERT INTO ...` |
| Modify field of managed entity | Dirty checking, update record | `UPDATE ... WHERE id = ...` |
| `remove(managedEntity)` | Delete record, consider cascade/constraints | `DELETE FROM ... WHERE id = ...` |
| Add entity to cascaded collection | Insert child entity and update relationship | `INSERT`, `UPDATE` |
| Remove child entity from orphan-removal collection | Delete child entity per mapping | `DELETE` |
| Change owning-side `@ManyToOne` | Update foreign key | `UPDATE ... SET department_id = ...` |
| Change `@ManyToMany` | Synchronize join table | `INSERT/DELETE` on join table |
| Change `@ElementCollection` | Synchronize element storage table | `INSERT/UPDATE/DELETE` per mapping |

**Not every Java operation corresponds to exactly one SQL statement.** Hibernate can coalesce multiple changes before flush, skip changes that were undone, or require multiple statements to maintain relationships. Mapping and ID strategy also affect SQL timing.

### 3.1. Two edits to the same field before flush

```java
order.changeDeliveryNote("Giao thứ Hai");
order.changeDeliveryNote("Giao thứ Tư");
entityManager.flush();
```

Without an intermediate flush/SQL or other lifecycle factors, the database usually only needs to receive the **final state** `"Giao thứ Tư"` for that synchronization. Hibernate does not have to run two UPDATE statements corresponding to the two method calls.

This also explains why avoiding flush after every setter reduces round-trips.

### 3.2. Modify and then restore the initial value

```java
String original = order.getDeliveryNote();

order.changeDeliveryNote("Tạm sửa");
order.changeDeliveryNote(original);

entityManager.flush();
```

In a typical state-comparison model, Hibernate can see that the final value matches the snapshot and need no UPDATE just for the intermediate steps. However, if the code flushed after the first step, Hibernate already sent SQL for the temporary state; reverting to the old value may require another UPDATE.

Do not flush in the middle of incomplete business steps unless intentional.

### 3.3. Persist and remove before a single flush

Java call order does not dictate the final SQL count or order. Hibernate can optimize/coordinate operations by entity state, keys, and relationships. With an identifier generator requiring early SQL, some INSERTs may already have run before an explicit flush call. Inspect actual SQL if business logic relies on statement counts or database constraints.

## 4. ActionQueue: why doesn't Hibernate run SQL in exact setter order?

Hibernate organizes many mutation operations into internal actions, commonly referred to via **`ActionQueue`**. At flush, the ORM processes actions across categories such as entity inserts, updates, deletes, and collection actions.

Application example:

```java
order.addLine("SKU-001", 2);
order.changeDeliveryNote("Ưu tiên");
order.removeLine(oldLine);

entityManager.flush();
```

Readers should not infer that SQL will always appear in the order "INSERT line → UPDATE order → DELETE old line". Hibernate has mechanisms to order work by operation type, dependencies, and configuration to maintain referential integrity and optimize batching.

```mermaid
flowchart TB
    A["Operations in Java"] --> B["Persistence context"]
    B --> C["Dirty checking + prepare actions"]
    C --> D["ActionQueue / flush order"]
    D --> E["Entity INSERT / UPDATE / DELETE"]
    D --> F["Collection insert / update / remove"]
    E --> G[("Database transaction")]
    F --> G
```

### 4.1. Why does SQL order differ from code order?

- Foreign key relationships may require the parent entity to be inserted before child entities.
- Hibernate categorizes insert/update/delete operations and collection operations.
- Settings like `hibernate.order_inserts`/`hibernate.order_updates` can influence how certain SQL statements are ordered.
- JDBC batching seeks to group statements with the same SQL shape together.
- Orphan removal, unique constraints, and cascades can produce different actions than expected from a single method call.

`ActionQueue` organization can vary across Hibernate releases; do not rely on an internal ordering list to write business rules in place of database constraints.

### 4.2. Warning about unique constraints when changing relationships

Suppose a table has a unique foreign key, allowing only one employee to use a parking spot. In one transaction:

```java
oldEmployee.releaseParkingSpot();
newEmployee.assignParkingSpot(spot);
entityManager.flush();
```

The object graph state may be valid at the end of both calls, yet the SQL emitted by Hibernate may cause a **UNIQUE constraint violation at intermediate execution time** if the update order does not release the old foreign key before assigning the new one.

Some designs require an intermediate flush:

```java
oldEmployee.releaseParkingSpot();
entityManager.flush(); // Old FK is cleared in the DB transaction.

newEmployee.assignParkingSpot(spot);
entityManager.flush();
```

However, an intermediate flush is a decision with cost and affects observable atomicity inside the transaction. It **does not commit**; both steps can still roll back together. A different schema/transaction/locking design may also be needed rather than adding arbitrary flushes.

Do not assume the database defers every unique/FK constraint until commit; many constraints are checked at statement time. Some DBMSs support deferred constraints, but they must be configured and verified separately.

## 5. How do flush, commit, and rollback differ?

Three concepts must not be equated:

- **Dirty state:** the object changed in memory.
- **Flush:** sends necessary SQL to the DB within the ongoing transaction.
- **Commit:** confirms the transaction succeeded.
- **Rollback:** cancels uncommitted database changes of the transaction.

Example:

```java
entityManager.getTransaction().begin();

PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.confirm();
entityManager.flush(); // UPDATE has been executed.

entityManager.getTransaction().rollback(); // Cancels UPDATE.
```

This snippet illustrates a **resource-local transaction**. In Spring or JTA/container-managed environments, transactions are normally coordinated by the transaction manager; do not manually call `getTransaction().begin()` and `commit()` on a container-managed `EntityManager`.

### 5.1. After flush, is data visible in the DB?

SQL has executed inside the database transaction. Therefore an appropriate query in the **same transaction** can observe data written by that transaction itself.

Whether another transaction sees it depends on commit and isolation level. Typically under `READ COMMITTED`, another transaction does not see uncommitted data. Do not use flush instead of commit to "notify another system" that changes are complete.

```text
Transaction T1:
  order.confirm()
  flush() ---------> UPDATE in DB (uncommitted)
  ...
  commit() --------> confirm changes

Transaction T2:
  Query before T1 commit: may see old data
  Query after T1 commit: also depends on isolation/snapshot
```

### 5.2. Flush can succeed while commit still fails

A flush returning without an exception **does not guarantee** the transaction will ultimately commit. Causes may include:

- Deferred constraints verified only later.
- Concurrency conflicts or deadlocks.
- Connection/database failure before commit.
- Transaction marked rollback-only by the framework.
- Another SQL operation after the current flush failing.
- Application logic explicitly rolling back.

Therefore, avoid publishing events to a message broker, sending "saved" emails, or performing irreversible external side effects solely because `flush()` succeeded. If events need to coordinate with transactions, consider a transactional outbox or an appropriate after-commit mechanism.

### 5.3. After rollback, do Java objects automatically revert to old state?

Cannot be assumed. Hibernate may have already updated Java fields/identifiers/versions or management state before the transaction rolled back. After a failed transaction, the persistence context may no longer be in a reliable state to continue working normally.

Safe practice is usually to end the transaction, close/discard the failed persistence context per the framework, and reload entities in a new transaction when confirming data.

## 6. Flush modes and Hibernate's automatic flushing

Not every application calls `entityManager.flush()` explicitly. Hibernate often flushes automatically at appropriate points based on the **flush mode**.

### 6.1. AUTO: the common mode

With Jakarta Persistence `FlushModeType.AUTO`, the provider ensures queries see relevant changes per the JPA contract within the transaction. Hibernate can decide to flush when a query needs fresh data from modified tables.

Example:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.confirm();

Long count = entityManager.createQuery(
        """
        select count(o)
        from PurchaseOrder o
        where o.status = :status
        """,
        Long.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .getSingleResult();
```

Hibernate may flush before `SELECT COUNT` because the pending `PurchaseOrder` change is relevant to the queried data. However, when a query does not involve affected tables or uses a different form, pre-query flush behavior may differ.

**What to remember is consistency per query/flush mode, not a rule that "every SELECT flushes" or "SELECT never flushes".**

### 6.2. COMMIT: typically defers synchronization until commit

```java
entityManager.setFlushMode(FlushModeType.COMMIT);
```

With JPA `COMMIT`, the provider typically defers flushing until the transaction commits, unless the application calls flush explicitly. Under JPA, the effect of unflushed changes on queries executed before commit may not be guaranteed in the same way as AUTO.

This means a direct query to the database in the transaction may not reflect newly modified Java fields if SQL has not been synchronized yet. Do not switch to `COMMIT` mechanically as a "performance boost" when code both modifies managed state and queries related tables.

### 6.3. Hibernate Session also has ALWAYS and MANUAL

Beyond the two standard JPA modes, Hibernate `Session` has its own flush modes, including these common names:

| Hibernate FlushMode | General meaning |
|---|---|
| `ALWAYS` | Flushes before queries more strictly than AUTO; can cost more SQL/round-trips |
| `AUTO` | Hibernate decides to auto-flush when necessary, including before commit and relevant queries |
| `COMMIT` | Prefers synchronizing at commit; visibility of pending changes before queries depends on contract/configuration |
| `MANUAL` | Does not auto-flush in normal flow; the application must control flushing |

Example using the Hibernate API:

```java
Session session = entityManager.unwrap(Session.class);
session.setHibernateFlushMode(FlushMode.MANUAL);
```

Using this API requires importing `org.hibernate.Session` and `org.hibernate.FlushMode` accordingly. `MANUAL` is a Hibernate-specific feature, not a value of `jakarta.persistence.FlushModeType`. Enabling MANUAL for a transaction with writes and forgetting to flush can cause changes not to be sent as expected.

Only choose a non-default flush mode with clear reason, understanding Spring/JTA integration and observing behavior on the exact Hibernate release.

### 6.4. Native queries can alter flush timing

When executing native SQL via `EntityManager`, Hibernate may flush before the query under AUTO according to the corresponding integration/contract. When using Hibernate `Session` directly, behavior may depend on declaring query spaces/entity synchronization or the API invoked.

Therefore, do not generalize from an HQL example that every native `SELECT` shares the same auto-flush behavior. If correctness depends on SQL just modified, call `flush()` explicitly or declare synchronization via the appropriate Hibernate mechanism.

## 7. Why might find() not issue SQL even if data is unflushed?

`EntityManager.find` usually prioritizes a managed entity already present in the persistence context.

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.confirm();

PurchaseOrder same =
    entityManager.find(PurchaseOrder.class, orderId);

System.out.println(order == same); // true
System.out.println(same.getStatus()); // CONFIRMED
```

This example may need neither a SQL UPDATE nor a second SELECT before flush. `same.getStatus()` returns data **inside the managed Java object**, not proof that the database has received the new state.

If you want to verify data after flush via a fresh load in the same transaction, you can do:

```java
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);
```

`clear()` detaches all managed entities from the context, so use it only intentionally. It **does not commit**, and if called before flush it can discard unsynchronized changes.

## 8. Flush when persisting a new entity

For a new entity, the application calls:

```java
PurchaseOrder order =
    new PurchaseOrder("Giao buổi chiều");

entityManager.persist(order);

// order is managed, but INSERT may wait.
entityManager.flush();
```

Hibernate needs to push the entity state into the database. However, **the ID generation strategy can cause SQL to run early**.

### 8.1. SEQUENCE can fetch an ID before INSERT

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "purchase_order_seq"
)
@SequenceGenerator(
    name = "purchase_order_seq",
    sequenceName = "purchase_order_seq",
    allocationSize = 1
)
private Long id;
```

Hibernate can request an ID from the sequence right at persist and wait until flush to emit `INSERT`. Thus:

```text
persist(order)
   ↓ may SELECT NEXTVAL(...) to get ID
order.id != null
   ↓ INSERT has not necessarily happened
flush()
   ↓ INSERT purchase_orders ...
```

Having an ID **does not prove** the row was inserted or the transaction committed. Sequences can also leave ID gaps when transactions roll back.

### 8.2. IDENTITY usually needs INSERT to know the ID

With:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

The database generates the ID upon executing `INSERT`. Because Hibernate needs the ID for the persistence context and relationships, it may have to issue the insert earlier than a regular flush. Exact behavior also depends on session/transaction and provider.

Therefore, the claim "all SQL runs only at flush" is **false**. SELECTs to load entities, fetch sequences, identity inserts, and direct queries can execute at other times.

### 8.3. Cascade PERSIST and insert ordering

Example of an order with multiple lines:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(String sku, int quantity) {
        OrderLine line = new OrderLine(this, sku, quantity);
        lines.add(line);
    }
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(PurchaseOrder order, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity <= 0");
        }
        this.order = java.util.Objects.requireNonNull(order);
        this.sku = java.util.Objects.requireNonNull(sku);
        this.quantity = quantity;
    }
}
```

These two class snippets illustrate a separate mapping, not a requirement to merge them with the earlier `PurchaseOrder` entity into the same file. When calling:

```java
PurchaseOrder order = new PurchaseOrder();
order.addLine("SKU-001", 2);
order.addLine("SKU-002", 3);

entityManager.persist(order);
entityManager.flush();
```

Hibernate must insert the order and its lines, resolving IDs/FKs per the mapping. Do not expect a single `persist` call to emit exactly one INSERT for the entire graph. Nor should you try to dictate SQL order by writing `persist(line)` before `persist(order)` when cascades/ownership apply.

## 9. Flush when UPDATING a managed entity

An update typically does not need `merge` or `save` again:

```java
@Transactional
public void changeNote(Long orderId, String note) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new NoSuchElementException("Order not found");
    }

    order.changeDeliveryNote(note);

    // Hibernate dirty checking will handle it at flush.
}
```

After `find` returns a managed entity:

1. The application modifies one or more valid fields.
2. Hibernate identifies dirty attributes per the mapping mechanism.
3. At flush, Hibernate generates and executes `UPDATE` if needed.
4. The DB checks constraints, triggers, and the optimistic version condition.
5. The transaction commits or rolls back afterward.

### 9.1. @Version and optimistic locking at flush

If the entity has `@Version`:

```java
@Version
@Column(name = "row_version", nullable = false)
private long version;
```

an UPDATE statement may contain `WHERE id = ? AND row_version = ?`. If another transaction modified the same record and incremented the version, the UPDATE may affect 0 rows and Hibernate reports a conflict, typically via `OptimisticLockException` or the corresponding framework exception.

The error can surface **at flush or commit**, not necessarily when calling `order.changeDeliveryNote(...)`. Do not increment `version++` manually in business code; Hibernate manages the version per the mapping.

### 9.2. @DynamicUpdate affects SQL at flush

By default, Hibernate may generate an UPDATE including many updatable columns to keep SQL shape stable. Hibernate's `@DynamicUpdate` annotation requests using an UPDATE statement tailored to the dirty field set when appropriate:

```java
@Entity
@DynamicUpdate
@Table(name = "purchase_orders")
public class PurchaseOrder {
    // Mapped fields...
}
```

With only `deliveryNote` changed, SQL can be shorter. However, `@DynamicUpdate` **does not enable dirty checking**; it changes the SQL representation based on available dirty information. Dynamic SQL can increase the number of statement variants and reduce prepared statement reuse in some workloads.

Use it when justified, such as wide tables, few updated columns, per-column triggers, or high write cost; measure performance on a real DB before applying broadly.

## 10. Flush with REMOVE and orphanRemoval

`EntityManager.remove` marks a managed entity for deletion, which does not mean SQL DELETE always runs immediately upon the call.

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

entityManager.remove(order);

// Hibernate schedules deletion per lifecycle.
entityManager.flush();
```

At flush, Hibernate can send `DELETE` and related operations according to cascade/orphanRemoval and FK constraints.

### 10.1. Cascade REMOVE

If the relationship owns the child lifecycle:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

deleting the order can propagate to its lines per configuration. Do not use cascade remove between entities with independent lifecycles, such as from Order to Customer, because that can cause unintended data deletion.

### 10.2. orphanRemoval when removing an element from a collection

```java
order.removeLine(line);
entityManager.flush();
```

If the method updates the collection and owning side properly, `orphanRemoval=true` can cause Hibernate to delete the `OrderLine` row in the DB, **not merely nullify the FK**. For collections without orphanRemoval, behavior depends on relationship ownership, nullable FK, and mapping.

### 10.3. Bulk DELETE differs from remove

```java
entityManager.createQuery(
        "delete from PurchaseOrder o where o.status = :status")
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

This is a **bulk JPQL mutation** executed directly via query, not calling `remove` on each managed entity. It does not fire per-entity JPA lifecycle callbacks/cascades like normal remove operations and can leave the persistence context holding stale state. Bulk SQL has its own execution timing and consequences, and should not be confused with per-entity `ActionQueue` flushes.

## 11. Flush with relationships, foreign keys, and join tables

### 11.1. The owning side determines the FK

Example:

```java
@Entity
public class Employee {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;

    public void moveTo(Department next) {
        department = next;
    }
}
```

When a managed `Employee` changes `department`, Hibernate can update `employees.department_id` at flush. If `Department` has `@OneToMany(mappedBy = "department")`, the inverse-side collection should also be kept in sync in the object graph via helpers, yet **the FK is still written from the owning side**.

### 11.2. Changing a collection is not necessarily an UPDATE

With `@ManyToMany`, adding/removing an element typically touches a join table. With `@ElementCollection`, there may be INSERT/DELETE statements on the collection table. With `@OneToMany` using a foreign key, the ORM may need to update an FK. Do not infer from a `list.add(...)` call that the SQL is an `UPDATE` on the parent table.

### 11.3. Replacing a collection reference arbitrarily can cause errors

With Hibernate persistent collection wrappers, code like:

```java
this.lines = new ArrayList<>(incomingLines);
```

can break collection tracking or cause errors under orphan removal when replacing the entire collection reference. Helpers that add/remove elements while maintaining proper ownership are usually clearer:

```java
public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.detachFromOrder();
    }
}
```

This example assumes `OrderLine.detachFromOrder()` is designed compatibly with nullable FK/orphan removal mapping; not every domain allows a line to exist without an order. The key is managing relationships through domain behavior and letting Hibernate synchronize at flush.

## 12. Flush and database-generated data

The database can populate values during INSERT/UPDATE:

- IDENTITY ID.
- `DEFAULT CURRENT_TIMESTAMP`.
- `updated_at` from a trigger.
- Generated/computed columns.
- Values normalized or calculated from other fields by the database.

`flush()` ensures the SQL that produces the value has executed, but **does not automatically guarantee every Java field is read back with the database-generated value**.

For example, if the database has a trigger updating `updated_at`, Hibernate needs to know which field is database-generated and after which events to synchronize it. You can declare the appropriate `@Generated` mechanism:

```java
@Generated(event = {
    EventType.INSERT,
    EventType.UPDATE
})
@Column(
    name = "updated_at",
    insertable = false,
    updatable = false
)
private Instant updatedAt;
```

In Hibernate 6, the example uses `org.hibernate.annotations.Generated` and `org.hibernate.generator.EventType`. The database must still have a real default/trigger; the annotation does not create a trigger on the production schema.

If the mapping does not instruct the ORM to read back the value, the application may need:

```java
entityManager.flush();
entityManager.refresh(order);
```

`refresh` reloads the managed entity's state from the DB, though it can cost an extra query and overwrite unflushed Java changes. When `@Generated` already handles synchronization properly, calling refresh again is not necessarily needed.

## 13. Why can a single flush produce multiple SQL statements?

Example of a business operation:

```java
PurchaseOrder order = new PurchaseOrder("Giao sáng");
order.addLine("SKU-01", 2);
order.addLine("SKU-02", 1);

entityManager.persist(order);

Customer customer =
    entityManager.find(Customer.class, customerId);
customer.rename("Công ty ABC");

entityManager.flush();
```

Depending on mapping and generators, flush can lead to:

```sql
-- Illustrative example, not an order guaranteed by Hibernate:
INSERT INTO purchase_orders (...) VALUES (...);

INSERT INTO order_lines (order_id, sku, quantity)
VALUES (?, 'SKU-01', 2);

INSERT INTO order_lines (order_id, sku, quantity)
VALUES (?, 'SKU-02', 1);

UPDATE customers SET name = ? WHERE id = ?;
```

Hibernate may have requested a sequence before flush or ordered statements by group. With JDBC batching, multiple statement executions can be sent in a batch; **a single flush call does not mean a single SQL statement or a single network round-trip**.

### 13.1. JDBC batching differs from flush

`hibernate.jdbc.batch_size` allows Hibernate to batch eligible statements per JDBC and driver. Illustrative configuration:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=30
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

The goal can be to reduce round-trips to the database when flushing many entities. However:

- Batching depends on SQL shape, identifier strategy, and JDBC driver.
- IDENTITY inserts can restrict insert batching.
- SQL differing in columns or conditions may not batch together.
- Batch size does not mean one transaction should hold unbounded managed entities.
- Do not enable ordering/batching without measuring throughput and verifying constraint semantics.

### 13.2. Do not let the persistence context grow too large

If persisting 100,000 entities in a single transaction without intermediate handling, the ORM can retain many objects/snapshots/actions in memory. A batch-processing strategy:

```java
final int batchSize = 50;

for (int i = 0; i < inputs.size(); i++) {
    PurchaseOrder order =
        createOrderFrom(inputs.get(i));

    entityManager.persist(order);

    if ((i + 1) % batchSize == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}

entityManager.flush();
entityManager.clear();
```

This pattern only illustrates the technique; you must ensure cleared/detached entities are no longer used, do not rely on unsynchronized relationships, and handle errors/rollback per proper transaction boundaries. A very large transaction still carries lock and rollback costs even with batched flush/clear.

**Batch flushing does not commit each batch.** If batches must commit independently, organize multiple deliberate transactions rather than merely adding `flush()`.

## 14. Auto-flush before queries and query spaces

A useful concept in Hibernate is **query spaces**: the ORM can know which tables a query depends on, comparing them against pending changes to decide whether an auto-flush is needed before the query.

Suppose an Order is modified, then Customer is queried:

```java
order.confirm();

List<Customer> customers =
    entityManager.createQuery(
        "select c from Customer c",
        Customer.class
    ).getResultList();
```

If Hibernate determines the Customer query does not involve the tables with pending Order changes, some query forms under `AUTO` may skip flushing before that SELECT. Conversely, a query counting `CONFIRMED` Orders is related and may trigger a flush so results reflect the changes.

Do not treat query-space rules as a guarantee for all native SQL: the provider may fail to infer full dependencies, especially with views, `@Subselect`, or specialized queries.

### 14.1. @Synchronize with @Subselect

With Hibernate-specific `@Subselect` mapping, you can declare underlying tables with `@Synchronize`:

```java
@Entity
@Immutable
@Subselect("""
    select customer_id, count(*) as order_count
    from purchase_orders
    group by customer_id
    """)
@Synchronize("purchase_orders")
public class CustomerOrderCounts {
    @Id
    @Column(name = "customer_id")
    private Long customerId;

    @Column(name = "order_count")
    private Long orderCount;
}
```

`@Synchronize` tells Hibernate that querying this entity involves the `purchase_orders` table so it can auto-flush when appropriate. However, it does not automatically refresh an already-managed `CustomerOrderCounts` instance or bypass transaction isolation/second-level cache.

### 14.2. Direct DML queries bypass dirty checking

A statement like:

```java
entityManager.createQuery(
        "update PurchaseOrder o set o.status = :status " +
        "where o.id = :id")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("id", orderId)
    .executeUpdate();
```

executes a bulk mutation directly in the database; it does not invoke `order.cancel()` on every loaded managed entity. Before the DML, pending ORM changes may need flushing depending on mode and query type; after the DML, managed entities may become **stale**.

If mixing the two mechanisms, design the sequence carefully:

```java
entityManager.flush();     // Synchronize pending ORM changes first.

int affected = entityManager.createQuery(
        "update PurchaseOrder o " +
        "set o.status = :status where o.id = :id")
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("id", orderId)
    .executeUpdate();

entityManager.clear();     // Detach potentially stale managed objects.
```

`clear` should only be used when no pending work needs to be kept and the impact of detaching all entities is understood. For a single specific entity, `refresh` may be more appropriate.

## 15. Distinguishing flush, clear, refresh, detach, and commit

| API / operation | Purpose | Sends pending DML to DB? | Removes entity's managed state? |
|---|---|---|---|
| `entityManager.flush()` | Synchronizes pending changes | **Yes**, when there is work to do | Does not auto-detach |
| `entityManager.clear()` | Empties the persistence context | **Does not auto-flush** | Yes, all managed entities become detached |
| `entityManager.detach(entity)` | Detaches a single entity | Does not auto-flush | Yes, for the specified entity |
| `entityManager.refresh(entity)` | Reloads state from DB | May run a SELECT query; not a "save" | No, entity remains managed if valid |
| Transaction `commit` | Confirms the transaction | May trigger flush before commit | Context lifecycle depends on EntityManager type |
| Transaction `rollback` | Discards uncommitted DB changes | Not a tool to synchronize Java state | Context/state after failure must be handled per framework |

### 15.1. clear before flush can discard changes

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, id);

order.confirm();
entityManager.clear(); // Does not automatically execute UPDATE.

// Unflushed changes may not be saved.
```

To save before clearing the persistence context:

```java
order.confirm();
entityManager.flush();
entityManager.clear();
```

After `clear`, `order` is detached; further edits to this object are not tracked automatically by the current context.

### 15.2. refresh before flush can overwrite Java changes

```java
order.changeDeliveryNote("Ghi chú mới");

entityManager.refresh(order);
// DB state can overwrite the unflushed note.
```

Use refresh when the goal is to **reload** data from the DB, not to push Java changes down to the DB.

### 15.3. merge is not flush

```java
PurchaseOrder managed =
    entityManager.merge(detachedOrder);
```

`merge` copies state into a managed instance (possibly with SELECT/cascade); it does not mean the transaction has committed or that all SQL in the context has been sent. After merge, use the returned instance and let flush/commit process pending inserts/updates per lifecycle.

## 16. Spring @Transactional and who calls flush?

In a Spring Boot application with Spring Data JPA, the transaction manager typically coordinates commit/rollback, while Hibernate decides flush timing per the flush mode.

```java
@Service
public class PurchaseOrderService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirm(Long id) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, id);

        if (order == null) {
            throw new NoSuchElementException("Order not found");
        }

        order.confirm();

        // At transaction commit, Hibernate normally flushes
        // if an appropriate flush mode is active.
    }
}
```

In this case, there is no need to call `repository.save(order)` just to "trigger" dirty checking because `order` is already managed.

### 16.1. saveAndFlush is not commit

Spring Data JPA provides `saveAndFlush(entity)`. Semantically, it performs the save operation per repository semantics and then flushes, yet **does not commit the transaction at that point**.

Distinguish between:

- `save`: depending on whether the entity is new or existing, Spring Data may call `persist` or `merge`.
- `saveAndFlush`: adds an immediate flush per the repository API.
- `EntityManager.flush`: synchronizes the current persistence context.
- `@Transactional`: defines a Spring-managed transaction boundary, committing/rolling back when the method finishes per transaction manager rules.

### 16.2. @Transactional(readOnly = true) can affect flush

```java
@Transactional(readOnly = true)
public void mistakenlyUpdate(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.confirm();
}
```

This is a contradictory design: the method needs to write, yet the transaction is declared read-only. Depending on integration, Spring/Hibernate may adjust the flush mode and read-only state so that changes are not synchronized like a read-write transaction.

`readOnly=true` is usually an **optimization hint/option**, not an absolute barrier against all DML across all DBMSs. Write use cases should use a read-write transaction and proper DB permissions; read-only use cases are better served by projections/DTOs or an appropriate read-only session.

### 16.3. Transaction propagation affects flush boundaries

If an application service calls multiple repository methods within the **same transaction**, they can share the same persistence context; a flush in one method can send pending changes from a preceding method.

Conversely, if a new transaction is opened per appropriate propagation or another context is used, the scope of managed entities/pending changes can differ. Therefore, `flush()` placement should be viewed in terms of the **overall transaction**, not just inside one helper method.

## 17. When should flush() be called explicitly?

In most simple CRUD transactions, letting Hibernate auto-flush at commit/relevant queries is sufficient. However, explicit flush has valid reasons.

### 17.1. Needing to detect constraint errors before the next step

For example, needing to create a record with a unique business key before executing additional steps in the same transaction:

```java
entityManager.persist(newOrder);
entityManager.flush(); // Can detect UNIQUE/NOT NULL early.
```

If the DB checks constraints immediately at SQL execution time, the error can surface at flush. However, some constraints are deferred until commit, so flush does not guarantee every constraint error is exposed.

After a flush failure, the transaction normally should not continue as usual. Roll back / let the framework roll back and handle the error at the proper transaction boundary.

### 17.2. Needing database-generated data for the next step

Example:

```java
entityManager.persist(order);
entityManager.flush();

// Required SQL has run.
// If DB-generated fields have proper readback mapping,
// the application can use them here.
```

If only a `SEQUENCE`-generated ID is needed, flush may not be necessary because the ID may already be allocated before insert. If defaults/triggers/generated columns are needed, examine `@Generated` mapping and when Hibernate reads values back.

### 17.3. Needing a query that depends on just-made changes

For queries with special semantics or native SQL where auto-flush may not recognize full dependencies:

```java
order.confirm();
entityManager.flush();

BigDecimal total = readAggregateUsingNativeSql(order.getId());
```

Flush explicitly expresses the intent "write SQL must run before the following query". However, transaction isolation and caching still affect result freshness, especially with materialized views or asynchronously updated sources.

### 17.4. Needing batched processing to manage memory

`flush` combined with `clear` in batches helps avoid holding too many managed entities. Remember that `clear` detaches everything and does not commit each batch.

### 17.5. Needing to control operation order to avoid constraints

In some cases of transferring a relationship with a UNIQUE FK, flushing after clearing the old link before attaching the new link can avoid a transient constraint violation. However, do not turn flush into a band-aid for flawed schema/transaction design.

## 18. When should flush() NOT be called?

### 18.1. After every setter

```java
order.changeDeliveryNote("A");
entityManager.flush();

order.changeDeliveryNote("B");
entityManager.flush();
```

This pattern can issue two UPDATEs instead of one UPDATE with the final state. It increases round-trips and reduces batching opportunities.

### 18.2. Inside getters or entity domain helpers

```java
public void confirm() {
    status = OrderStatus.CONFIRMED;
    // Should not call EntityManager.flush() directly here.
}
```

Entity domain methods should express business rules, not grab an `EntityManager` or arbitrarily control transactions. Flush boundaries belong to application services/transaction orchestration.

### 18.3. To "force a commit"

`flush` does not end a transaction. If data must be published to another system, use commit/outbox/after-commit mechanisms properly.

### 18.4. To fix a detached entity bug

If an object is detached, `entityManager.flush()` does not pull changes on that object into the persistence context. Load the managed entity and apply changes, or merge deliberately.

### 18.5. To compensate for broken dirty-checking mapping

If a mutable custom type has a faulty `MutabilityPlan`/equality or the wrong side of a relationship is updated, repeated flushes do not solve the root cause. Fix the mapping/tracking/ownership.

## 19. Observing SQL to understand flush timing

A useful way to learn Hibernate is to **enable SQL logging in development** and compare when the application calls methods against when SQL appears.

With Spring Boot and Hibernate 6, example loggers:

```properties
logging.level.org.hibernate.SQL=DEBUG

# Enable TRACE bind only when appropriate for debugging:
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

The bind parameters logger can expose personal/confidential data; do not enable TRACE indiscriminately in production.

Try a flow:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, id);

System.out.println("A - loaded");

order.changeDeliveryNote("Giao sau 17h");
System.out.println("B - changed in Java");

entityManager.flush();
System.out.println("C - flushed");
```

SQL logs can show `SELECT` at `find` and `UPDATE` at flush; an `UPDATE` does not necessarily appear right when marker B prints.

### 19.1. Using Hibernate Statistics when needed

You can enable:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Hibernate `Statistics` can provide metrics such as entity insert, update, delete, flush, and prepared statement counts per the corresponding release/API. Distinguish Hibernate counters from the **actual number of JDBC round-trips** when batching is enabled.

Statistics and SQL logging are performance observation tools; they do not replace understanding transaction semantics.

### 19.2. What causes an INSERT to appear before flush?

It could be `GenerationType.IDENTITY` or a SQL operation forced to execute early by the ORM. What causes a SELECT after persist? It could be sequence allocation, validation/query, or lazy loading. Hibernate does not promise to emit SQL only when flush is called.

## 20. Integration example: flush and clear to observe database state

Suppose a transaction is active and a record exists in DRAFT status.

```java
@Test
@Transactional
void flushSynchronizesManagedState() {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    assertNotNull(order);
    assertTrue(entityManager.contains(order));

    order.confirm();
    assertEquals(
        OrderStatus.CONFIRMED,
        order.getStatus()
    );

    entityManager.flush();
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertEquals(
        OrderStatus.CONFIRMED,
        reloaded.getStatus()
    );
}
```

This snippet is the core of an integration test, assuming fixtures, JUnit/JPA imports, and transactions are configured. If the test framework rolls back the transaction by default after the test, that does not contradict flush/reload observing the change inside the transaction.

### 20.1. Distinguishing flush from rollback

```java
// Pseudocode per the application's transaction manager:
beginTransaction();

PurchaseOrder order = findOrder(id);
order.confirm();

entityManager.flush(); // DB received UPDATE within the transaction.

rollbackTransaction();

// Next transaction reloads from DB:
// Uncommitted CONFIRMED status will not exist.
```

Do not expect a test that just rolled back to continue using the old managed object to determine database state.

### 20.2. Verifying no SQL UPDATE when entity is not dirty

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

order.changeDeliveryNote(order.getDeliveryNote());

entityManager.flush();
```

Observe SQL/Statistics rather than just comparing getters. Actual results depend on tracking and mapping, so verify on the exact Hibernate release/DBMS of the project.

### 20.3. Verifying UPDATE with @Version

Use two independent `EntityManager`s/transactions, load the same record with the old version, have the first transaction update+commit, and then have the second transaction update+flush. If optimistic locking is configured properly, the second updating transaction with the stale version will encounter a conflict per the corresponding semantics.

A test running everything in the **same persistence context** does not fully simulate conflicts across two transactions.

## 21. Common flush issues and how to reason about them

### "Modified the object and ran SELECT, but saw no UPDATE in the log"

The entity might not be managed, might be in a read-only session, might not have had an appropriate flush, might have `updatable=false` or `@Immutable`, or the value might actually not be dirty. If using `find` again in the same context, it might just be reading from RAM.

### "Didn't call save yet data still got updated"

That is normal behavior for managed entities and dirty checking. `persist` is for new entities, `merge` is for copying detached state; they are not mandatory calls after every setter.

### "Called flush yet the DB didn't commit"

By design: flush is not commit. Other transactions may still read old state; the current transaction can still roll back.

### "Constraint violation only occurs at the end of the method"

Hibernate can defer SQL until flush/commit. Constraint, optimistic locking, FK, or unique errors can surface at that time rather than at the setter call site.

### "Called flush repeatedly yet custom JSON still isn't saved"

If Hibernate does not recognize nested changes due to flawed mutability/equality mapping, flush will not magically detect what tracking misses. Inspect `JavaType`/`MutabilityPlan`, snapshots, and how values are updated.

### "Added element to inverse collection yet FK didn't change"

Editing the inverse collection without updating the owning side is insufficient to update the FK in a bidirectional relationship model. Use a helper that synchronizes both sides and then flush.

### "Deleted old record and added new one, and UNIQUE failed"

Hibernate may organize SQL order differently from code order, while the DB checks constraints per statement. Inspect SQL, dependencies, transaction, constraints, and relationship-changing strategy. An intentional intermediate flush or redesign may be needed.

### "Called clear before flush and changes vanished"

`clear` detaches all managed entities and does not auto-flush. To keep pending changes, synchronize before clearing.

### "After bulk UPDATE, Java object still has old values"

Bulk DML operates directly against the database and does not edit individual managed entity states row-by-row. Use refresh/clear appropriately or a new transaction.

### "Enabled batch_size yet still seeing many SQL statements"

JDBC batching groups compatible executions; it does not collapse different SQL statements into a single statement. IDENTITY, SQL shape, flush order, and drivers can restrict batching.

### "Flushed early and sent confirmation email, then transaction rolled back"

This is the mistake of placing external side effects before commit. Use a transaction-aware/outbox mechanism rather than treating flush as commit.

### "MANUAL flush mode caused the application to lose changes"

Without auto-flush at expected points, pending changes are not necessarily sent. Use a mode appropriate for write flows or call flush explicitly at the right points when intentionally choosing MANUAL.

## 22. Mental checklist before adding flush()

Before inserting `entityManager.flush()` into code, ask yourself:

1. **Is the entity managed?** Or is this a detached object/DTO where flush will not help?
2. **What other pending INSERT/UPDATE/DELETEs exist in the same context?** Will flush send more than one object?
3. **Why does SQL need to run right now?** Fetching generated values, checking constraints, dependent queries, FK ordering, or batch boundaries?
4. **Is a transaction active?** Who manages the unit of work, and when will it commit or roll back?
5. **Can AUTO flush handle it?** If not, is the explicit synchronization point clearly justifiable?
6. **Does SQL order affect constraints?** Have unique/FK constraints, cascades, and orphan removal been considered?
7. **Is there bulk/native SQL in the same transaction?** Is there a strategy for a stale persistence context?
8. **Is read-only mode or @Immutable active?** Are these fields genuinely allowed to be written?
9. **Do DB-generated values need refreshing?** Does the mapping support generated-value readback?
10. **Will extra flushes hurt batching/round-trips?** Have you checked SQL logs and actual workload?
11. **If flush fails, how is the failed transaction handled?** Does it roll back without continuing to use a corrupted context?
12. **Are there external side effects?** Do not send "committed" notifications before commit.

The goal is not to call flush as rarely as possible at all costs, nor to call it after every operation. The goal is to **place SQL boundaries exactly where the data and business logic genuinely require them**.

## 23. Practical conventions in an application service

A simple service structure:

```java
@Service
public class OrderCommandService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void confirm(Long orderId) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new NoSuchElementException("Order not found");
        }

        // Check permissions in the appropriate service/security layer.
        order.confirm();

        // For simple use cases, no explicit flush is needed.
        // Hibernate synchronizes when the transaction completes.
    }

    @Transactional
    public void confirmAndRunDatabaseCheck(Long orderId) {
        PurchaseOrder order =
            entityManager.find(PurchaseOrder.class, orderId);

        if (order == null) {
            throw new NoSuchElementException("Order not found");
        }

        order.confirm();

        // Call only when the next step genuinely requires
        // pending DML to have executed in the DB.
        entityManager.flush();

        checkDatabaseSideInvariant(orderId);
    }

    private void checkDatabaseSideInvariant(Long orderId) {
        // Illustrative example where a query/procedure needs fresh data.
        // Real implementation depends on use case and DBMS.
    }
}
```

The first method lets the framework manage flush at the transaction boundary. The second method explicitly demonstrates **why an early flush is needed** before an operation that depends on database state. Do not turn this illustration into a rule that every business validation must re-query the database after flush; many rules should be checked before writing and guarded by database constraints where needed.

## 24. Conclusion

**Flush is the bridge from Hibernate-managed Java state to SQL statements executed inside a database transaction.** When the application calls `persist`, modifies a managed entity, alters a collection, or calls `remove`, Hibernate can hold pending work. At the appropriate flush point, the ORM performs dirty checking, organizes the action queue, and sends `INSERT`, `UPDATE`, and `DELETE` statements according to mappings, keys, and constraints.

Three things to remember:

1. **Modifying an entity does not mean SQL has executed.** Managed state can change immediately in RAM, while SQL is sent at flush or at an earlier point required by Hibernate.
2. **Flush does not mean commit.** Data written in a transaction can still roll back, and other transactions only see it per isolation/commit.
3. **Flush cannot fix every mapping issue.** Detached entities, inverse sides of relationships, mutable values with flawed snapshots, bulk DML, and stale persistence contexts require dedicated handling.

In typical CRUD transactions, letting Hibernate flush automatically when needed is usually sufficient. Call `flush()` explicitly when you must synchronize before a step depending on DB data, check constraints early, resolve SQL ordering, or manage batched processing under control. When doing so, always consider the **entire persistence context** scope, performance, database constraints, and rollback possibility.

### References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — sections on flushing, persistence context, dirty checking, batch processing, locking, and entity lifecycle.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — contracts for `EntityManager.flush`, `FlushModeType`, managed entities, and transactions.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — `Session`, `FlushMode`, and Hibernate-specific annotations.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — transaction boundaries, read-only hint, and propagation.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — `saveAndFlush` and interaction with transactions/repositories.

When applying to a project, verify against the exact Hibernate release, Jakarta Persistence version, Spring transaction integration, and DBMS/Dialect in use: SQL ordering, batching capability, generated IDs, and flushing before native queries can differ by version and configuration.
