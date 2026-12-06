# Distinguishing persist, merge, and Direct Query Updates in Hibernate

In Java applications using Jakarta Persistence and Hibernate, three operations are often lumped together as "saving data", yet they have **distinct mechanisms and meanings**:

1. **`EntityManager.persist(entity)`** brings a **new entity** into the *managed* state and schedules record insertion.
2. **`EntityManager.merge(entity)`** copies the state of a new or detached entity into **a managed instance** and returns that managed instance.
3. **Direct update statements**, such as `UPDATE` via JPQL/HQL or native SQL, operate on database rows matching query conditions **without going through per-entity dirty checking**.

Beyond those three approaches, another case is often more important: **when an entity is already managed, you simply modify its properties via business methods**. On flush, Hibernate can automatically generate SQL via dirty checking. There is no need to call `persist` or `merge` every time a field changes.

Example:

```java
// 1. New entity: persist
PurchaseOrder fresh = new PurchaseOrder(customer, "NEW-001");
entityManager.persist(fresh);

// 2. Managed entity: change state and let Hibernate dirty-check
PurchaseOrder managed =
    entityManager.find(PurchaseOrder.class, orderId);
managed.confirm();

// 3. Detached entity: merge returns a managed instance
PurchaseOrder managedCopy = entityManager.merge(detachedOrder);

// 4. Direct UPDATE query: no need to load each entity
int affected = entityManager.createQuery(
        "update PurchaseOrder o set o.archived = true " +
        "where o.status = :status")
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

This snippet merely illustrates the four mechanisms; it does not advise performing all of them in the same transaction. Specifically, **bulk updates can leave previously loaded managed entities stale**; clear read/write boundaries must be maintained.

The lesson goal is to accurately understand the entity lifecycle, when SQL is sent to the database, Java object state after operations, and risks involving transactions, versions, callbacks, cascades, and stale data in the persistence context.

## 1. The Four Entity States to Remember

Jakarta Persistence manages entity objects according to a lifecycle that can be summarized as:

| State | Meaning | Does Hibernate Automatically Track Changes on This Object? |
|---|---|---|
| **New / transient** | New Java object, not yet attached to a persistence context | Not yet; must call `persist` or use an appropriate merge flow |
| **Managed / persistent** | Object belonging to a persistence context, with ORM-managed identity | Yes, per mapping/dirty checking and read-only state |
| **Detached** | Object previously managed, no longer belonging to the current persistence context | No; editing the object does not auto-emit SQL |
| **Removed** | Managed object marked for deletion | Hibernate schedules deletion per lifecycle; do not treat as a normal update target |

```mermaid
stateDiagram-v2
    [*] --> New: new Entity()
    New --> Managed: persist(newEntity)
    New --> Managed: merge(newEntity) returns managed copy
    Managed --> Detached: detach / clear / close
    Detached --> Managed: merge(detached) returns managed copy
    Managed --> Removed: remove(managed)
    Removed --> [*]: flush and commit
    Managed --> Managed: edit fields + dirty checking
```

The diagram depicts the concept; not every `merge` case is as simple as a single arrow: the provider may look up an existing instance, load data, allocate an ID, check versions, and apply cascades. For removed entities, subsequent operations also depend on the JPA contract and flush/rollback timing.

A persistence context is typically accessed by the application through `EntityManager`, while Hibernate `Session` is the underlying API with additional features.

### 1.1. Managed Objects Have Identity Within the Persistence Context

Within a single persistence context, Hibernate tends to maintain **one managed instance per entity type + primary key**:

```java
PurchaseOrder first =
    entityManager.find(PurchaseOrder.class, orderId);

PurchaseOrder again =
    entityManager.find(PurchaseOrder.class, orderId);

System.out.println(first == again); // true within the same context
```

This lets Hibernate know which object represents which record and track state to emit `UPDATE` on flush. However, an object having an ID is not automatically managed:

```java
boolean managed = entityManager.contains(first);
```

`contains` checks only that specific object inside the current persistence context; it does not look up by ID to conclude every object with the same ID is managed.

### 1.2. Persist, Merge, and Bulk Update Act at Different Layers

```mermaid
flowchart TD
    A["Java Object"] --> B{"Which state is it in?"}
    B -- "New" --> C["persist"]
    B -- "Managed" --> D["Modify properties"]
    B -- "Detached" --> E["merge"]
    C --> F["Managed state in Persistence Context"]
    D --> F
    E --> G["Managed copy returned"]
    G --> F
    F --> H["Dirty checking / insert scheduling"]
    H --> I["flush → SQL INSERT / UPDATE"]
    J["Bulk JPQL/HQL or native SQL"] --> K["executeUpdate"]
    K --> L[("Database directly")]
    I --> L
    M["Managed entity loaded before bulk"] -. "can become stale" .-> J
```

Bulk `UPDATE` and `DELETE` statements take a different path: the application expresses a transformation over a set of database rows instead of invoking methods on individual managed entities.

## 2. Quick Comparison Table: persist, merge, Dirty Checking, and Bulk Update

| Criterion | `persist` | `merge` | Modifying Managed Entity | Direct JPQL/HQL or SQL Update |
|---|---|---|---|---|
| Primary purpose | Create a new entity | Merge state from another object into a managed instance | Edit an already-managed entity | Modify rows matching SQL/query conditions |
| Input | Suitable new entity | New or detached, occasionally managed | Managed entity | Conditions, parameters, entity/table names |
| Java result | Input entity becomes managed | **Returns managed instance**, potentially distinct from input | Remains that same managed object | Returns affected count (meaning per API/query) |
| SQL timing | Can defer to flush; IDENTITY may insert early | May SELECT first; insert/update as needed | Typically at flush | `executeUpdate()` executes bulk statement |
| Dirty checking | After persist, object is managed | On target managed instance | Yes | **Does not** dirty-check individual updated rows |
| Cascades | `CascadeType.PERSIST` when mapping permits | `CascadeType.MERGE` when mapping permits | Relationships/lifecycle per mapping | Does not execute per-entity JPA lifecycle cascades |
| Callbacks | Normal insert lifecycle | Depends on which entities actually insert/update | Normal update lifecycle | Does not run lifecycle callbacks for each affected row |
| `@Version` | Initializes version per ORM | Can check version on merge/update | Normal optimistic locking | **Does not automatically match** normal versioned entity updates |
| Persistence context | Manages the input | Manages the returned object | Manages the edited object | Can leave already-managed objects **stale** |
| Suitable problem | Creating records | Intentionally processing detached graphs | Per-entity business operations | Mass updates/deletes, conditional mutations |

**Note on counts from `executeUpdate()`:** in JPQL/HQL, it is the number of affected entities per the query provider's semantics; with inheritance mappings, a single bulk mutation can generate multiple SQL statements/physical rows. Do not assume this is always the physical row count in one table. With native JDBC/SQL, row counts also depend on driver and DBMS.

## 3. persist(): Bringing a New Entity into the Managed State

### 3.1. Basic Usage

Consider an order entity:

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "archived", nullable = false)
    private boolean archived;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderCode) {
        this.orderCode = Objects.requireNonNull(orderCode);
        this.status = OrderStatus.DRAFT;
        this.createdAt = Instant.now();
    }

    public Long getId() { return id; }
    public long getVersion() { return version; }
    public OrderStatus getStatus() { return status; }
    public boolean isArchived() { return archived; }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void archive() {
        if (status != OrderStatus.CANCELLED) {
            throw new IllegalStateException(
                "Only cancelled orders can be archived");
        }
        archived = true;
    }
}
```

```java
public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
```

Creating a new entity in a transaction:

```java
@Transactional
public Long createOrder(String orderCode) {
    PurchaseOrder order = new PurchaseOrder(orderCode);

    entityManager.persist(order);

    // The exact object just transitioned to managed state.
    assert entityManager.contains(order);

    return order.getId();
}
```

`GenerationType.IDENTITY` is used here. Hibernate typically needs to execute the insert to obtain the generated ID, though exact SQL timing depends on provider, flush mode, transaction, and ID settings. With `SEQUENCE`, Hibernate can allocate an ID before `INSERT`. Therefore, do not treat `id != null` as definitive proof the transaction has committed.

### 3.2. persist Does Not Necessarily Execute INSERT Immediately

```java
PurchaseOrder order = new PurchaseOrder("PO-2026-01");

entityManager.persist(order);

// Hibernate may have already inserted to get an IDENTITY key,
// or may still have SQL pending to push to the DB.

entityManager.flush(); // Synchronize pending SQL.
```

`flush()` tells Hibernate to send the required SQL, yet **is not commit**. The database can still roll back the transaction after flush due to errors, exceptions, or application decisions.

```text
new Java object
       ↓ persist
managed entity in persistence context
       ↓ flush / SQL INSERT
row inside DB transaction
       ↓ successful commit
changes confirmed
```

When IDs come from a sequence or identity, "ID gaps" after rollback are not proof the system lost records; allocation mechanisms in many DBMSs do not rewind every issued value.

### 3.3. What Happens If You Call persist on a Non-New Entity?

`persist` is meant to bring a **new entity** into the persistence context. Passing a detached entity or an object carrying an already-existing identity improperly can make Hibernate/JPA report errors such as entity exists, detached entity passed to persist, identifier conflict, or constraint violation, depending on the scenario and flush timing.

Avoid:

```java
PurchaseOrder detached = loadOrderInPreviousRequest();

// Not the way to update a detached entity:
entityManager.persist(detached);
```

Nor should you "fix" it by setting `id = null` on a detached entity and calling `persist`: that can create duplicate records and break identity/relationship semantics.

### 3.4. Cascade PERSIST

When a parent contains child entities sharing its lifecycle, you can configure:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines = new ArrayList<>();
```

When persisting the parent, the persist operation can propagate to appropriate children. However, **cascade does not auto-synchronize both sides of a relationship**. The parent must have a helper assigning the owning side:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}
```

Do not blindly apply `CascadeType.ALL` between entities with independent lifecycles (like Order and Customer), because a remove operation from one entity could propagate to an entity that must not be deleted.

## 4. Modifying a Managed Entity: Often No Need to Call persist or merge

This is the most common case when updating a record in business logic.

```java
@Transactional
public void confirm(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new NoSuchElementException("Order not found");
    }

    order.confirm();

    // No need for entityManager.persist(order);
    // No need for entityManager.merge(order).
}
```

An entity loaded from `find` is managed. Hibernate compares state via dirty checking or enhancement tracking, then generates update SQL at the appropriate flush.

```mermaid
sequenceDiagram
    participant App as Application service
    participant PC as Persistence context
    participant ORM as Hibernate
    participant DB as Database

    App->>ORM: find(Order, id)
    ORM->>DB: SELECT ...
    DB-->>ORM: status=DRAFT, version=4
    ORM->>PC: Managed entity + original state
    ORM-->>App: order
    App->>App: order.confirm()
    Note over App,PC: status in object = CONFIRMED
    App->>ORM: flush / transaction commit
    ORM->>PC: Dirty checking
    ORM->>DB: UPDATE ... WHERE id=? AND version=4
    DB-->>ORM: affected rows
    Note over ORM,DB: Commit still depends on transaction
```

Do not equate "called setter" with "database updated". On the same Java object, getters can return the new value immediately even though SQL has not been sent yet. Calling `flush` to synchronize also does not prove commit succeeded.

### 4.1. Why Should You Not Call merge on Every Managed Entity?

`merge` is fundamentally an operation to **copy state into a managed representation**. For a normal managed entity, Hibernate already knows its state; calling merge again only confuses API intent, can trigger cascade processing, and misleads readers into thinking updates wouldn't save without merge.

Usually this is sufficient:

```java
Order order = entityManager.find(Order.class, id);
order.changeShippingAddress(newAddress);
// Let Hibernate flush.
```

If a project's repository/service convention mandates calling `save`, understand the framework's `save` mechanics rather than inferring JPA requires a "save" call for every update.

### 4.2. Not Only Scalar Fields Are Tracked

A managed entity can have changes on:

- `String`, `BigDecimal`, `LocalDate`, and basic values.
- `@Embedded` value objects.
- `@ManyToOne`/`@OneToOne` relationships on the owning side.
- `@OneToMany`/`@ManyToMany`/`@ElementCollection` per collection mapping.
- Mutable values like `Date` or JSON custom types per mutability metadata.

For bidirectional relationships, synchronize both sides using appropriate helpers; the owning side governs the FK. For mutable JSON/custom basic values, ensure accurate deep copy/equality/`MutabilityPlan` so Hibernate does not miss in-place mutations.

## 5. merge(): Merging State, Not "Saving the Input Object Itself"

The easiest thing to get wrong with `merge` is that **the passed-in object and the returned object are not necessarily the same instance**.

### 5.1. Detached Entity Example

Suppose an entity was loaded in a previous request and the old persistence context has closed:

```java
PurchaseOrder detached = loadFromEarlierContext();

detached.confirm(); // Modifies only the detached object in RAM.
```

Upon entering a new transaction:

```java
@Transactional
public void mergeDetached(PurchaseOrder detached) {
    PurchaseOrder managed =
        entityManager.merge(detached);

    System.out.println(entityManager.contains(detached));
    // Usually false if detached truly differs from the managed instance.

    System.out.println(entityManager.contains(managed));
    // true if merge succeeds and context remains active.

    // Subsequent changes should be performed on managed.
}
```

**Core rule: use the instance returned by `merge`.** For a detached input, JPA copies its state onto an existing or newly established managed instance for that identity. The detached input does not become managed just by being passed to the method.

```mermaid
flowchart LR
    A["Detached object D<br/>id=42, status=CONFIRMED"] --> B["merge(D)"]
    B --> C["Managed object M<br/>id=42, status=CONFIRMED"]
    C --> D["Flush SQL if dirty"]
    A -. "D stays detached" .-> A
```

Follow-up mutations after merge on the old object:

```java
PurchaseOrder managed = entityManager.merge(detached);

detached.setSomeValue("newer");

// Do not assume post-merge edits on detached
// will be copied onto managed.
```

must be avoided. If you want to continue editing after merge:

```java
PurchaseOrder managed = entityManager.merge(detached);
managed.changeDeliveryNote("newer");
```

The example calls a method matching an entity with that API, without requiring public setters.

### 5.2. Where Does Hibernate Get the Managed Instance?

If the persistence context already holds a managed entity with the same identity, merge can copy state into that instance. If not, the provider can load the record from the DB or create an appropriate managed representation. For detached entities with `@Version`, merging/updating can detect optimistic locking conflicts when the version is stale.

Do not assume `merge` always produces an `UPDATE` at the call line, or always requires a single SELECT. Actual SQL depends on state, identity, version, cascades, configuration, and Hibernate version.

### 5.3. Merge Can Handle New Entities

`merge` is not used exclusively for detached entities. Under the JPA contract, when passing a **new entity**, state can be copied into a **new managed entity**; the provider can schedule an insert.

```java
PurchaseOrder transientOrder =
    new PurchaseOrder("PO-NEW");

PurchaseOrder managedCopy =
    entityManager.merge(transientOrder);
```

However, if the goal is creating a new domain entity, **`persist` usually expresses intent more clearly**: it manages the new input entity itself. Do not pick `merge` just to have one API for all creates/updates while ignoring lifecycle differences.

### 5.4. Cascade MERGE Is Not the Same as Cascade PERSIST

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.MERGE
)
private List<OrderLine> lines;
```

When merging the parent, the merge operation can propagate to children per the mapping. However:

- Cascade MERGE **does not mean** new children are handled identically to cascade PERSIST in all scenarios.
- Each child has an identity and lifecycle that must be well-defined.
- A detached object graph can have deleted children, new children, or children transferred across owners; semantics with orphanRemoval, equality, and cascades must be designed carefully.
- Multiple distinct detached object instances sharing the same identity in one graph can cause entity-copy/duplicate-representation conflicts depending on Hibernate config.
- Merging a large graph can trigger many queries and overwrite data you did not intend to modify.

Therefore, do not pass an object graph received directly from an API into `merge` just because a DTO resembles an entity.

## 6. Risk of "Full-State Overwrite" When Merging Incomplete Data

Suppose an order has `status`, `deliveryNote`, and `shippingAddress`. A client only wants to change the delivery note and sends:

```json
{
  "id": 42,
  "deliveryNote": "Call before delivery"
}
```

If deserializing JSON straight into `PurchaseOrder` and calling `merge`, fields absent from the request can become `null`/defaults in the input object. Merge copies **object state**, without knowing which fields were "omitted by the client" in PATCH semantics.

```java
// Data-loss-prone pattern:
PurchaseOrder detached = deserializeRequestAsEntity(body);
entityManager.merge(detached);
```

Risks:

1. Fields omitted from JSON are overwritten with `null`.
2. Relationships are replaced with empty collections or fake detached objects.
3. Business statuses are set arbitrarily by the client without going through domain methods.
4. Version/ID are supplied inaccurately or tampered with by the client.
5. Security fields such as `owner`/`tenant`/`approvedBy` are manipulated if binding is unrestricted.

### 6.1. Safer Pattern for Partial Updates

Use a dedicated request DTO and load the managed entity by ID:

```java
public record ChangeDeliveryNoteRequest(String note) {}

@Transactional
public void changeDeliveryNote(
        Long orderId,
        ChangeDeliveryNoteRequest request) {

    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    if (order == null) {
        throw new NoSuchElementException("Order not found");
    }

    // Verify user has permission to edit order.
    order.changeDeliveryNote(request.note());
}
```

Here, a small targeted change is performed deliberately, applied only to the property permitted by the endpoint, and dirty checking records it on the managed entity.

If a use case genuinely requires replacing an entire entity graph from a detached snapshot, merge still has value, provided you explicitly define **field ownership**, versions, cascades, orphanRemoval, and conflict policies.

## 7. Optimistic Locking with persist, merge, and Managed Updates

`@Version` lets Hibernate detect concurrent update conflicts in normal managed entity workflows:

```java
@Version
@Column(name = "row_version")
private long version;
```

An illustrative UPDATE statement when changing status:

```sql
UPDATE purchase_orders
SET status = ?, row_version = ?
WHERE id = ?
  AND row_version = ?;
```

Two transactions both read version 5:

```text
T1: reads order id=42, version=5
T2: reads order id=42, version=5
T1: confirm, UPDATE with version=5 -> becomes 6
T2: confirm, UPDATE with version=5 -> no matching row
T2: receives optimistic locking error per provider/framework
```

With `merge` of a detached entity, if data carries an old version, Hibernate can detect the conflict at merge, flush, or commit depending on the case. Do not assume the error always occurs right at the `merge` call itself.

To resolve conflicts, the application can return an error for the user to re-edit, or retry **the entire business transaction** when the operation is safe to retry. Do not manually increment version or ignore old versions just to force a write.

### 7.1. Version Does Not Protect All Invariants

A rule like "each seat can only be booked by one person" needs a DB unique constraint or appropriate locking, because two transactions may be modifying **two different entities**. `@Version` on each entity does not automatically guard cross-row or cross-table invariants.

### 7.2. Merging Stale State Is a Business Problem, Not Only Technical

A detached entity built from two-day-old data can overwrite fresh state if there is no version or conflict policy. Hibernate cannot guess which data takes domain priority. For update requests, carry a version/ETag whenever preventing "overwriting someone else's changes" is required.

## 8. Direct Updates via JPQL/HQL: Bulk UPDATE

A **bulk update** modifies many rows based on conditions without calling `find` on every entity.

Example data-cleanup task marking cancelled orders as archived:

```java
@Transactional
public int archiveCancelledOrders() {
    return entityManager.createQuery(
        """
        update PurchaseOrder o
        set o.archived = true
        where o.status = :status
          and o.archived = false
        """
    )
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
}
```

JPQL uses **Java entity names and property names**, not SQL table/column names:

```text
JPQL:  update PurchaseOrder o set o.archived = true
SQL:   UPDATE purchase_orders SET archived = true
```

Hibernate determines the real SQL matching the mapping and Dialect. `executeUpdate()` executes the mutation query and returns the affected count per JPA/Hibernate semantics.

### 8.1. Why Is Bulk Update Faster for Large Sets?

Editing entities one by one might do:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
        """
        select o from PurchaseOrder o
        where o.status = :status and o.archived = false
        """,
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.CANCELLED)
    .getResultList();

for (PurchaseOrder order : orders) {
    order.archive();
}
```

This approach may load many objects into the persistence context, check dirty state, run callbacks, and issue many SQL updates, even if Hibernate batches them.

Bulk update turns the transformation into **one data-level query** (or a few SQL statements depending on mapping), without hydrating full entities. It suits cases where the operation is uniform across many rows and per-record domain methods/callbacks are unnecessary.

In return, bulk update bypasses the entity-level mechanisms that are often why we use an ORM.

### 8.2. Bulk Updates Do Not Run Per-Record Domain Methods

```java
// Bulk query does not invoke order.archive() for each PurchaseOrder.
update PurchaseOrder o
set o.archived = true
where o.status = :status
```

If `archive()` checks conditions beyond status, emits events, or writes audit logs, the JPQL above **will not automatically run those behaviors**. To use bulk safely, verify whether the transformation is fully expressible via query predicates and database constraints.

If each order has differing policies by timestamp, line item count, tenant, permissions, and related state, a bulk update may no longer be simple or safe.

## 9. Bulk JPQL/HQL Bypasses Already-Loaded Managed Entity State

Suppose within the same persistence context:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);

System.out.println(order.isArchived()); // false

entityManager.createQuery(
        "update PurchaseOrder o " +
        "set o.archived = true where o.id = :id")
    .setParameter("id", orderId)
    .executeUpdate();

System.out.println(order.isArchived());
// May still be false: the managed object became stale.
```

Hibernate sent the bulk UPDATE to the database, yet **does not automatically walk every matching managed object to update its fields in RAM**. `@Version`/snapshots and caches holding state may also fail to reflect that change.

```mermaid
sequenceDiagram
    participant App as Application
    participant PC as Persistence context
    participant DB as Database

    App->>PC: find(id=42)
    PC->>DB: SELECT archived=false
    DB-->>PC: archived=false
    PC-->>App: managed order (false)
    App->>DB: bulk UPDATE archived=true
    DB-->>App: affected=1
    Note over PC: order in RAM is still false
    App->>App: order.isArchived()
    Note over App: Can read false even though DB is true
```

This is a key reason to **avoid mixing bulk updates with code that continues using managed entities for the same rows** without a synchronization strategy.

### 9.1. Refreshing One Entity with refresh

```java
entityManager.refresh(order);

System.out.println(order.isArchived());
// Can see true after reloading from DB per transaction isolation.
```

`refresh` requests reloading the managed object's state. However, if the object still has **unflushed changes**, refresh can overwrite those changes. Therefore, decide operation order carefully instead of calling refresh arbitrarily.

### 9.2. Clearing the Entire Persistence Context

After a bulk update, if there is no need to retain current managed instances:

```java
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);
```

`clear()` detaches **all** managed entities. Unflushed changes risk being discarded, so you typically need to flush intended changes **before** the bulk statement or before clearing per an explicit plan.

### 9.3. Why Calling find Again Is Not Enough

```java
PurchaseOrder again =
    entityManager.find(PurchaseOrder.class, orderId);
```

Within the same persistence context, `find` typically returns the existing managed instance. If that instance is stale, calling `find` again does not guarantee loading fresh data. You need `refresh`, `clear` then `find`, or a new appropriate persistence context/transaction.

## 10. Safe Ordering When Combining ORM Updates with Bulk Mutations

A clear pattern when a transaction already has pending dirty entities and needs to run a bulk query:

```java
@Transactional
public int updateAndArchive(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    order.changeDeliveryNote("Checked");

    // If you want to ensure tracked changes are sent to DB
    // before executing bulk:
    entityManager.flush();

    int affected = entityManager.createQuery(
            """
            update PurchaseOrder o
            set o.archived = true
            where o.status = :status
              and o.archived = false
            """
        )
        .setParameter("status", OrderStatus.CANCELLED)
        .executeUpdate();

    // If current objects are no longer needed and no pending work remains:
    entityManager.clear();

    return affected;
}
```

In a transaction with AUTO flush mode, Hibernate may auto-flush appropriately before queries, yet when correctness depends on order, an explicit `flush()` clarifies the boundary. Do not use `clear` if you still need to edit those managed entities or do not want to detach the whole graph.

**Important:** `flush()` before bulk does not automatically resolve all optimistic locking concerns. Bulk updates can skip versions and leave another transaction or managed entity holding an old version with behavior that needs separate handling.

### 10.1. Separating Commands by Transaction Is Usually Easier to Reason About

If a bulk update is a data administration job, place it in its **own transaction**, without loading the same managed entities beforehand and reusing them afterward. This separation reduces aliasing and stale state in the persistence context.

For mixed use cases that must run in a single transaction, evaluate isolation, flush, cache, and exception handling carefully.

## 11. Do Bulk Updates Automatically Check @Version?

Normally, bulk JPQL/HQL updates **do not automatically apply @Version and per-record dirty checking like managed entity operations**. That is a major difference.

Suppose each `PurchaseOrder` has a `row_version` column. A bulk query:

```java
entityManager.createQuery(
        "update PurchaseOrder o " +
        "set o.archived = true where o.status = :status")
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

should not be assumed to auto-increment each order's version like a normal lifecycle update. This can prevent a managed entity in another transaction holding an older version from noticing that `archived` changed according to expected rules.

### 11.1. Explicit Version Condition for a Single Row

With numeric versions, when updating a single row directly and accepting the update only if the version still matches what the client read, you can write:

```java
@Transactional
public boolean archiveIfVersionMatches(
        Long orderId,
        long expectedVersion) {

    int affected = entityManager.createQuery(
            """
            update PurchaseOrder o
               set o.archived = true,
                   o.version = o.version + 1
             where o.id = :id
               and o.version = :expectedVersion
               and o.status = :status
               and o.archived = false
            """
        )
        .setParameter("id", orderId)
        .setParameter("expectedVersion", expectedVersion)
        .setParameter("status", OrderStatus.CANCELLED)
        .executeUpdate();

    return affected == 1;
}
```

This is a **conditional update**, performing both an explicit version check and a version increment for a numeric field. Result meaning:

- `affected == 1`: the statement updated one entity matching the conditions.
- `affected == 0`: no row matched; the cause could be non-existent ID, changed version, status no longer CANCELLED, or already archived. The application must distinguish these cases if the API requires it.
- With inheritance or complex bulk mappings, checking affected count must follow query/provider semantics rather than assuming every mutation corresponds to exactly one physical row.
- If the version is managed via timestamp, user type, or another mechanism, you cannot mechanically apply `version + 1`.

**Do not mix this approach with a managed instance of the same order holding pending state** expecting Hibernate to auto-adjust the version in RAM. Separate transactions/contexts or refresh state intentionally.

### 11.2. Hibernate-Specific HQL Versioned Update

Some Hibernate lines support Hibernate-specific HQL syntax for versioned bulk updates, commonly known as `update versioned ...`. This is **not portable JPQL** and has limitations regarding version types and custom user types. Do not put this syntax into code merely because you saw it in another Hibernate release; verify against your exact current release.

Even with HQL versioned mutations, bulk queries still do not invoke domain methods, lifecycle cascades, or per-entity callbacks like managed dirty checking.

### 11.3. An Affected Count Does Not Replace Concurrency Handling

If a statement has only `WHERE id=:id` without checking version/status, a stale request can overwrite fresh data. When using conditional updates and seeing `affected=0`, return an appropriate business outcome instead of blindly retrying indefinitely or ignoring the conflict.

## 12. How Do Bulk DELETE and EntityManager.remove() Differ?

To fully understand "direct data updates", we should also consider deletes.

### 12.1. Deleting a Managed Entity

```java
@Transactional
public void deleteOrder(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    if (order == null) {
        return;
    }

    entityManager.remove(order);
}
```

This is an entity lifecycle operation. Hibernate can apply:

- `CascadeType.REMOVE` to configured associations.
- `orphanRemoval` and related lifecycle rules.
- Lifecycle callbacks such as `@PreRemove`, `@PostRemove`.
- Optimistic locking/version on delete, depending on mapping.
- Handling dependent entities per mapping.

This does not mean every delete executes a single SQL statement; relationships and cascades can generate extra statements.

### 12.2. Bulk DELETE via JPQL

```java
@Transactional
public int purgeOldCancelledOrders(Instant cutoff) {
    return entityManager.createQuery(
            """
            delete from PurchaseOrder o
            where o.status = :status
              and o.createdAt < :cutoff
            """
        )
        .setParameter("status", OrderStatus.CANCELLED)
        .setParameter("cutoff", cutoff)
        .executeUpdate();
}
```

This is a direct mutation against database rows. It **does not call `entityManager.remove` for each entity**, so it does not automatically propagate JPA cascade remove or callbacks like normal lifecycle operations. If child rows with FKs still exist, the DB may reject the delete or execute `ON DELETE CASCADE` if configured in the schema.

**Database cascade** (`ON DELETE CASCADE`) differs from **JPA cascade** (`CascadeType.REMOVE`): one is executed by the database, the other is applied by the ORM within the entity lifecycle.

Bulk delete is especially hazardous when data involves audit/history, soft delete, events to emit, or complex deletion rules. Assess side effects before optimizing into a single SQL statement.

### 12.3. Soft Delete Also Needs a Consistent Strategy

If the system uses a `deleted`/`deletedAt` field instead of physical deletion, a bulk `DELETE` can violate the soft-delete policy. A bulk UPDATE on the status field can be used, while still accounting for versions, callbacks, auditing, and query filters.

Do not pick bulk delete merely because the service is named `deleteOldOrders()`; check the application's data retention and legal requirements.

## 13. Direct Updates Using Native SQL

JPQL/HQL expresses operations in terms of the entity model. Native SQL operates directly on **actual DBMS table and column names**:

```java
@Transactional
public int archiveBySql(Instant cutoff) {
    return entityManager.createNativeQuery(
            """
            UPDATE purchase_orders
               SET archived = true
             WHERE status = :status
               AND created_at < :cutoff
               AND archived = false
            """
        )
        .setParameter("status", "CANCELLED")
        .setParameter("cutoff", cutoff)
        .executeUpdate();
}
```

This example targets a DBMS supporting `true/false` boolean literals. The `OrderStatus` mapping must match how the database stores the enum (in the example, `EnumType.STRING`). Across other dialects, table names, columns, boolean types, and timestamp binding may differ.

### 13.1. When Does Native SQL Fit?

- Need vendor-specific SQL features such as complex CTEs, window functions, `RETURNING`/`OUTPUT`, JSON operators, or UPSERT.
- Need to optimize bulk operations over many rows where JPQL/HQL is not expressive enough.
- Need to update a legacy table lacking a matching entity mapping.
- Need strongly conditional DML directly inside the database to minimize races.

In exchange, code becomes less portable and you take responsibility for real SQL syntax, DB permissions, isolation, indexes, constraints, and effects on caches/managed state.

### 13.2. Use Bind Parameters, Never Concatenate User Input into SQL

Avoid:

```java
String sql =
    "UPDATE purchase_orders SET status = '" + requestStatus +
    "' WHERE id = " + requestId;
```

Concatenating untrusted values into SQL risks injection and escaping bugs. Use parameter binding:

```java
entityManager.createNativeQuery(
        "UPDATE purchase_orders SET status = :status WHERE id = :id")
    .setParameter("status", validatedStatus)
    .setParameter("id", orderId)
    .executeUpdate();
```

Identifiers such as column/table names or `ORDER BY` direction generally cannot be passed as regular bind parameters. If dynamic SQL is truly needed, use an allowlist of valid identifiers and safe rendering, never accepting raw SQL strings from requests.

### 13.3. Native UPDATE Does Not Auto-Synchronize Managed Entities

Like bulk JPQL, direct native UPDATE can leave persistence context state stale. If Hibernate later flushes a managed entity holding stale values, unintended overwrites can occur, especially without appropriate version/conditional updates.

After native DML, decide when to `flush`, `refresh`, `clear`, or use a fresh read transaction. Do not call `find` again on the same ID in the same context expecting a guaranteed refresh.

### 13.4. DDL, Procedures, and RETURNING Differ from Ordinary executeUpdate

A query needing to return values after update (such as PostgreSQL `UPDATE ... RETURNING`) may require native query APIs handling result sets rather than treating every case as `executeUpdate()`. Exact handling depends on JDBC/provider/database.

When using stored procedures or native SQL with side effects, analyze transactions, row-count semantics, and cache synchronization separately; do not assume JPA lifecycle callbacks will run.

## 14. Spring Data JPA: save, saveAndFlush, and @Modifying

In Spring Boot projects, developers encounter `repository.save` or `@Modifying` and confuse them with raw JPA APIs.

### 14.1. save Is Not Always the Same as persist

Spring Data JPA's `JpaRepository.save(entity)` typically determines whether an entity is new to call `EntityManager.persist` or `EntityManager.merge` accordingly. Determining "newness" depends on version/ID and interfaces/settings such as `Persistable`.

```java
PurchaseOrder order = new PurchaseOrder("PO-101");
PurchaseOrder saved = orderRepository.save(order);
```

Do not treat `save` as the exact same physical call regardless of entity state. For managed entities loaded in a transaction, calling `save` after every modification is usually not required for Hibernate to flush changes.

### 14.2. saveAndFlush Affects SQL Timing

`saveAndFlush(entity)` is a repository API that saves per Spring Data semantics and immediately flushes. It **does not immediately commit the transaction**. If the transaction rolls back afterward, the flushed SQL can still be undone.

Use early flush only with good reason: needing constraint exceptions early, reading generated values, or synchronizing before a query depending on new data.

### 14.3. @Modifying for JPQL Bulk Updates

A Spring Data repository can declare:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Modifying
    @Query("""
        update PurchaseOrder o
           set o.archived = true
         where o.status = :status
           and o.archived = false
        """)
    int archiveCancelled(@Param("status") OrderStatus status);
}
```

Called inside a transactional service:

```java
@Transactional
public int archiveCancelled() {
    return orderRepository.archiveCancelled(
        OrderStatus.CANCELLED);
}
```

`@Modifying` informs Spring Data that the `@Query` method is a mutation query rather than a select query. It **does not turn** a bulk update into a loop updating managed entities; therefore, implications for callbacks, versions, and stale persistence contexts still apply.

### 14.4. flushAutomatically and clearAutomatically

Spring Data `@Modifying` has commonly used options:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    update PurchaseOrder o
       set o.archived = true
     where o.status = :status
""")
int archiveCancelled(@Param("status") OrderStatus status);
```

- `flushAutomatically=true`: requests flushing the context before the mutation query runs, preventing pending managed changes from being bypassed when combined with bulk.
- `clearAutomatically=true`: clears the context after the mutation to avoid continuing with stale managed entities.
- Clear is a **context-wide** action that can discard unflushed changes if not previously saved; therefore, do not enable auto-clear blindly on every repository method.

There is no need to enable both options on every `@Modifying`. Evaluate based on transaction boundaries and whether managed entities are still used after the bulk call.

## 15. Choosing Between merge and Updating a Single Row via Query

A use case like "change status of an order given ID and version" can be implemented in two ways.

### 15.1. Approach A: Load Managed Entity, Call Domain Method

```java
@Transactional
public void confirmOrder(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    if (order == null) {
        throw new NoSuchElementException("Not found");
    }

    // Business logic can inspect multiple fields.
    order.confirm();
}
```

Pros:

- Business invariants live in domain methods.
- Standard `@Version` optimistic locking works normally.
- Corresponding lifecycle callbacks/cascades apply per entity mapping.
- Easy to coordinate with relationships, collections, and complex domain logic.

Cons:

- Requires loading the entity (may add a SELECT).
- Entity management/dirty checking overhead.
- Across millions of records, loading every entity individually can be too expensive.

### 15.2. Approach B: Single-Row Conditional UPDATE

```java
@Transactional
public boolean confirmIfDraft(Long id, long expectedVersion) {
    int affected = entityManager.createQuery(
            """
            update PurchaseOrder o
               set o.status = :confirmed,
                   o.version = o.version + 1
             where o.id = :id
               and o.status = :draft
               and o.version = :version
            """
        )
        .setParameter("confirmed", OrderStatus.CONFIRMED)
        .setParameter("draft", OrderStatus.DRAFT)
        .setParameter("id", id)
        .setParameter("version", expectedVersion)
        .executeUpdate();

    return affected == 1;
}
```

Pros:

- Does not necessarily load the entity.
- Can validate conditions and update atomically in the database.
- Reduces round-trips when business conditions fit cleanly in one query.

Limitations:

- Domain method `confirm()` and per-entity callbacks do not run.
- Must express all relevant business conditions directly in the query or transaction.
- `@Version` is not handled automatically like a managed update; this example must increment the numeric version manually.
- Persistence context can become stale if the order was loaded earlier.
- If domain events/outbox records are needed, design events and transactions separately, as there are no automatic per-row callbacks.

**Neither approach is universally "best".** When behavior is rich and validation/cascades are needed, managed entities are usually clearer. When the transformation depends purely on clear SQL predicates and needs high throughput, conditional updates may fit better.

### 15.3. Is Merge a Better Third Option?

For requests sending only a few fields to update, merging a detached entity is usually **not** a safe default. Loading the managed entity and invoking domain methods avoids copying unintended fields. Merge fits better with a controlled **complete detached snapshot**, such as a graph-sync workflow explicitly designed for merge with clear versions and cascades.

## 16. Applications Must Pay Attention to Transactions and Flush in All Approaches

### 16.1. Transactions Do Not Appear Automatically Just from Calling persist

JPA/Hibernate supports multiple bootstrap and integration modes; in standard resource-local or Spring transactional applications, database-modifying operations need an appropriate transaction.

```java
@Transactional
public void createAndConfirm(String code) {
    PurchaseOrder order = new PurchaseOrder(code);

    entityManager.persist(order);
    order.confirm();
}
```

Without a transaction or when the persistence context is closed, behavior can differ or throw exceptions. Do not rely on calling a method named `save` as sufficient to guarantee a successful commit.

### 16.2. Flush Is Part of a Transaction, Not a Replacement for Commit

```java
entityManager.persist(order);
entityManager.flush();

// SQL has been pushed as requested,
// yet the transaction can still roll back.
```

`flush` can surface constraint violations earlier, though it also triggers I/O. With bulk `executeUpdate`, mutation SQL executes at call time, yet its outcome **still belongs to the transaction** and can roll back.

### 16.3. AUTO Flush Mode and Queries

In AUTO flush mode, the ORM may flush relevant changes before running queries to uphold consistency per the JPA/Hibernate contract. In other modes, such as COMMIT or Hibernate Session-specific modes, flush timing differs.

Do not assume every JPQL bulk query automatically flushes all pending state in all configurations. If order determines correctness, flush intentionally and keep transactions easy to follow.

### 16.4. Read-Only Transactions Are Not the Way to Perform Mutations

```java
@Transactional(readOnly = true)
public int archiveCancelled() {
    // Do not perform mutations inside a read-only service.
    return orderRepository.archiveCancelled(OrderStatus.CANCELLED);
}
```

Spring's `readOnly=true` is a hint/optimization via transaction manager/Hibernate/driver that can affect flush behavior and write capability depending on the environment. It is not an absolute security lock preventing all DML. Write services should open read-write transactions with appropriate permissions.

## 17. Consequences of Bulk Updates for Versions, Caches, and Auditing

### 17.1. First-Level Cache in the Persistence Context

Managed objects loaded before a bulk operation can become stale. Coordinate `refresh`, `clear`, or ending the transaction as needed. Do not call `find` again in the same context assuming Hibernate always refreshes.

### 17.2. Second-Level Cache and Query Cache

Hibernate has cache invalidation/cleanup mechanisms tied to executing HQL/JPQL bulk operations within framework capabilities, yet with native SQL, external writers, custom caches, or specialized queries, do not assume every cache entry stays synchronized with business semantics.

Cache design should explicitly account for affected tables/query spaces, transaction boundaries, and eviction/TTL/invalidation mechanisms whenever writes occur outside the ORM. `@Cache` does not automatically solve all stale state.

### 17.3. @PreUpdate and @PostUpdate

Bulk updates do not invoke per-row entity callbacks like dirty-checking managed updates do. If the system depends on callbacks to set `updatedAt`, bulk JPQL can miss that field unless the query updates it itself or a DB trigger handles it.

Example:

```java
@PreUpdate
void beforeUpdate() {
    updatedAt = Instant.now();
}
```

When issuing bulk JPQL updates, do not expect this callback to run for every order. If you want a timestamp, update it directly in the query using your chosen time source:

```java
entityManager.createQuery(
        """
        update PurchaseOrder o
        set o.archived = true,
            o.updatedAt = :now
        where o.status = :status
        """
    )
    .setParameter("now", Instant.now())
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

This snippet assumes the entity has an updatable mapped `updatedAt` matching the DB type. If a DB trigger populates timestamps, follow a single consistent DB policy rather than overlapping two uncontrolled time sources.

### 17.4. Domain Events and Outbox

If the entity method `confirm()` creates a domain event or the application service writes to an outbox, a bulk update bypassing that method will not automatically emit events per order. Do not use bulk updates for business workflows requiring per-record side effects unless you build a mechanism ensuring consistent events/auditing.

One design uses a transaction saving both the source table and an outbox table with an event-processing job, or splits the business batch into small controlled units.

### 17.5. Database Triggers and Constraints Still Run

Bulk queries do not fire JPA callbacks, **yet the database still executes triggers and constraints tied to the SQL statement itself**. If there is a `BEFORE UPDATE` trigger, the DB runs it per engine rules. Distinguish JPA lifecycle callbacks from database triggers clearly.

## 18. When to Avoid Bulk Updates Even If They Are "Faster"

Some changes belong to complex business scopes where bypassing the entity lifecycle is unwise:

- Confirming an order requires checking inventory, payment status, and credit limits.
- Transitioning contract status requires writing history, emitting events, and updating related objects.
- Changing an aggregate owner requires synchronizing multiple relationships and permissions.
- Deleting child entities requires respecting domain orphan removal and cascades.
- Operations whose rules vary per record based on loaded related data.
- Requiring optimistic locking and precise per-entity conflict reporting.

For these cases, loading managed entities, calling domain methods, and using clear transactions preserve business meaning far better than hard-to-verify bulk SQL.

Do not make "a single SQL statement" the sole criterion. Performance matters, yet **a business-wrong bulk update can corrupt data at scale**.

## 19. Practical Scenarios: Data Import, Single-Order Edits, and Old-Data Cleanup

### Scenario A — Creating a New Order via API

Input is a valid order-creation request. The service constructs a new entity, runs domain validation, and calls `persist`:

```java
@Transactional
public Long create(CreateOrderCommand cmd) {
    validateCreatePermission(cmd);

    PurchaseOrder order =
        new PurchaseOrder(cmd.orderCode());

    entityManager.persist(order);

    return order.getId();
}
```

If business logic must return the ID after insert, understand the ID strategy. IDENTITY may require insert to know the ID; SEQUENCE can allocate before insert. Do not treat having an ID as proof of commit.

### Scenario B — Customer Changes Delivery Note

A PATCH endpoint edits only one field. The service loads the managed entity and calls the method:

```java
@Transactional
public void updateNote(Long id, String note) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    if (order == null) {
        throw new NoSuchElementException("Order not found");
    }

    checkCanEdit(order);
    order.changeDeliveryNote(note);
}
```

No need to merge a deserialized entity missing other fields.

### Scenario C — Synchronizing a Detached Snapshot from an Internal System

If a system is designed to pass **a full entity graph** across a persistence context boundary with versions and a merge policy, `merge` can be called:

```java
@Transactional
public PurchaseOrder mergeControlledSnapshot(
        PurchaseOrder trustedDetachedSnapshot) {

    verifySnapshotOrigin(trustedDetachedSnapshot);

    PurchaseOrder managed =
        entityManager.merge(trustedDetachedSnapshot);

    return managed;
}
```

This is an advanced option, **not safe by default for untrusted client data**. You must handle cascades, versions, collection ownership, missing fields, graph merging, and side effects.

### Scenario D — Marking Hundreds of Thousands of Cancelled Orders as Archived

If the rule is "orders already CANCELLED and not archived are marked archived", without needing per-order callbacks/domain side effects, a bulk update fits well:

```java
@Transactional
public int archiveCancelled() {
    return entityManager.createQuery(
            """
            update PurchaseOrder o
            set o.archived = true
            where o.status = :status
              and o.archived = false
            """
        )
        .setParameter("status", OrderStatus.CANCELLED)
        .executeUpdate();
}
```

Define how timestamps/versions, transactions, caches, and aggregate auditing are updated if required. If the use case runs in a context that has already loaded orders, handle stale state.

### Scenario E — Updating One Row Only If Unmodified by Others

A conditional bulk JPQL update with `WHERE version = :expectedVersion` and incrementing numeric version can avoid a SELECT in a streamlined workflow. This is not fully equivalent to a managed entity update: you must enforce invariants yourself, handle `affected=0`, and keep caches/contexts synchronized.

### Scenario F — Cleaning Up Data Tied to Multiple Child Tables

Direct bulk `DELETE` can hit foreign keys and bypass JPA cascade/orphan lifecycles. If domain-cascaded deletion is needed, use the entity lifecycle or a database SQL deletion plan with clear transactions and constraints, rather than picking bulk delete automatically.

## 20. Designing Integration Tests for Each Mechanism

The snippets below illustrate what to observe. Assume transactions, fixtures, repository/EntityManager, JUnit imports, and schema are set up.

### 20.1. persist Creates a New Entity

```java
PurchaseOrder order = new PurchaseOrder("PO-PERSIST-1");

entityManager.persist(order);
assertTrue(entityManager.contains(order));

entityManager.flush();
assertNotNull(order.getId());

entityManager.clear();

PurchaseOrder loaded =
    entityManager.find(PurchaseOrder.class, order.getId());

assertNotNull(loaded);
```

This proves the insert synchronized inside the transaction on flush/clear/reload; if the test transaction rolls back by default, it does not mean the record committed permanently.

### 20.2. Managed Updates Are Dirty-Checked

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, id);

order.confirm();
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, id);

assertEquals(OrderStatus.CONFIRMED, reloaded.getStatus());
```

No `persist`/`merge` needed in between.

### 20.3. Merge Copies State into Another Instance

```java
PurchaseOrder detached =
    entityManager.find(PurchaseOrder.class, id);

entityManager.detach(detached);
assertFalse(entityManager.contains(detached));

detached.confirm();

PurchaseOrder managed =
    entityManager.merge(detached);

assertTrue(entityManager.contains(managed));
assertFalse(entityManager.contains(detached));

entityManager.flush();
entityManager.clear();
```

To test semantics clearly, use a controlled fixture where the order starts in DRAFT status; `confirm` can only be called once per domain rules.

### 20.4. Bulk Update Does Not Modify Managed Entities

```java
PurchaseOrder loaded =
    entityManager.find(PurchaseOrder.class, id);

entityManager.createQuery(
        "update PurchaseOrder o set o.archived = true " +
        "where o.id = :id")
    .setParameter("id", id)
    .executeUpdate();

// May still be false in the loaded object:
boolean memoryValue = loaded.isArchived();

entityManager.refresh(loaded);

assertTrue(loaded.isArchived());
```

The `memoryValue` variable illustrates staleness; do not infer bulk queries automatically update managed object state. When reading the result immediately is required, `refresh` is one deliberate approach.

### 20.5. Checking Version Across Two Transactions

An optimistic locking test should use two independent persistence contexts/transactions loading the initial version and updating in controlled order. Expect the later transaction updating against the stale version to report a conflict, rather than merely comparing fields inside one context.

### 20.6. Direct Queries Do Not Fire Lifecycle Callbacks

If the system relies on `@PreUpdate` to count events or set timestamps, tests should compare managed updates against bulk JPQL; bulk does not run per-row callbacks. Set expectations per real semantics, never writing tests assuming all UPDATE operations go through callbacks.

**Do not test only on H2 if production runs PostgreSQL, MySQL, Oracle, or SQL Server** when version, locking, generated keys, and specific SQL behavior can differ. Integration tests against the target DBMS verify mappings and transaction semantics.

## 21. Common Misconceptions

### "persist and merge just have different names for save"

False. `persist` manages **the new entity passed in itself**. `merge` copies state into a managed representation and **returns the managed instance**; detached inputs are not reattached.

### "merge returns the exact same input object"

Not guaranteed; for detached inputs it is typically a different managed object. Use the returned instance when continuing operations.

### "merge is a safe way to PATCH a single field"

Not automatically. Merge processes the entire state of the passed-in object; absent/null fields can overwrite unintentionally. Use a command DTO and a managed entity for selective updates.

### "Managed entities must call save at the end"

Not required. Dirty checking and flush handle changes. Spring Data's `save` is an abstraction with state-dependent persist/merge semantics.

### "persist always runs INSERT immediately"

False across all generators and states. IDENTITY typically needs INSERT to get the ID; SEQUENCE can allocate IDs before SQL insert. `flush` and commit are distinct points in time.

### "Calling executeUpdate() synchronizes Java objects too"

No. Bulk mutations act on the DB; already-loaded managed instances can keep stale state. Use refresh/clear or a new transaction.

### "Bulk updates auto-increment @Version like managed entities"

Not by default. If a query needs optimistic version checks/increments, express it explicitly or use a version-supported Hibernate-specific feature verified carefully.

### "Bulk updates run @PreUpdate for every row"

No. They do not run lifecycle callbacks or domain methods on individual entities. DB triggers still run if the DB configures them for SQL updates.

### "Bulk DELETE is the same as calling remove on every entity"

No. Bulk delete lacks JPA cascade/orphan removal callbacks like the entity lifecycle. Foreign keys, DB ON DELETE actions, and application cleanup must be handled.

### "executeUpdate returns exact physical row counts in all mappings"

Not necessarily. JPQL/HQL has entity-count semantics; with inheritance, a mutation can emit multiple SQL statements, so the result is not simply one table's row count.

### "flush is also commit"

No. Flush sends SQL within the transaction, yet it can still roll back.

### "@Transactional(readOnly=true) strictly protects against SQL UPDATE"

No. It is an optimization hint depending on integration, not a DB user permission policy. Write services need read-write transactions.

### "Native SQL does not affect managed entities because Hibernate doesn't know"

Native SQL **can alter the database**, yet does not auto-sync managed Java objects. If the ORM flushes afterward, stale state risks overwrites or conflicts.

### "Having Version is enough to prevent all races"

`@Version` aids per-entity optimistic locking, yet does not automatically enforce multi-row constraints, unique business keys, or arbitrary bulk/native updates.

### "Calling clear after bulk is always safe"

`clear` can lose unflushed pending changes and detaches all managed entities. Verify what changes exist in the transaction before clearing.

## 22. Decision Workflow

When faced with a requirement to "write data to the database", follow this sequence.

### Step 1: Are We Creating a New Entity?

- **Yes:** construct a valid object, check permissions/validation, call `persist`; handle cascades if lifecycles belong to the same aggregate.
- **No:** proceed to the next step.

### Step 2: Do We Already Have a Managed Entity in the Transaction?

- **Yes:** invoke business methods modifying fields/relationships; let Hibernate dirty-check/flush.
- **No:** check whether a managed entity should be loaded or whether detached state is being held.

### Step 3: Is the Input a Trusted Detached Snapshot or a PATCH DTO?

- **PATCH/partial update from API:** load the managed entity, apply permitted fields.
- **Complete detached snapshot with controlled version and cascades:** consider `merge`, and use the returned result.
- **Uncertain:** do not merge objects of unclear provenance to prevent data loss.

### Step 4: Need to Update a Very Large Set with the Same Transformation?

- **Yes:** consider bulk JPQL/HQL or native SQL to save loading objects.
- **However,** verify domain invariants, auditing, versions, caches, callbacks, FKs, cascades, and stale managed state.
- If those requirements must run per entity, consider processing entities in appropriate batches/transactions.

### Step 5: Are There Concurrency Requirements or Specific Error Feedback?

- Use `@Version` with managed updates.
- Or use a conditional SQL update with `WHERE` matching state/version, checking affected count and updating version intentionally.
- Database unique/FK/check constraints must still guard data integrity.

### Step 6: Need to Read Back Immediately After Writing?

- Verify whether flush has occurred, transaction isolation, generated fields, and caches.
- With bulk/native SQL, refresh managed entities or use a new context as appropriate.
- Do not treat a populated ID or Java getter returning new state as proof of commit.

```mermaid
flowchart TD
    A["Need to modify data"] --> B{"Creating a new entity?"}
    B -- "Yes" --> C["persist(new entity)"]
    B -- "No" --> D{"Have a managed entity?"}
    D -- "Yes" --> E["Domain method + dirty checking"]
    D -- "No" --> F{"Complete, controlled<br/>detached snapshot?"}
    F -- "Yes" --> G["merge → use managed result"]
    F -- "No" --> H{"Conditional update<br/>across many rows?"}
    H -- "Yes" --> I["Bulk JPQL/HQL or native SQL"]
    H -- "No" --> J["find managed + domain method"]
    C --> K["Transaction / flush / commit"]
    E --> K
    G --> K
    I --> L["Check version, callbacks,<br/>cache, and stale state"]
    L --> K
    J --> K
```

## 23. Conclusion

**`persist`, `merge`, and direct `UPDATE` are three different mechanisms, not three names for the same save operation.** `persist` targets new entities, `merge` copies detached/new state into a managed instance and returns that instance, while bulk JPQL/HQL/native SQL mutates database rows per query conditions without passing through individual managed entity lifecycles.

Once an entity is **managed**, the natural approach in Hibernate is **calling domain methods and letting dirty checking/flush handle SQL**. This honors standard mapping rules, versions, and lifecycles. Conversely, bulk mutations can be fast and atomic at the database level, yet the application takes responsibility for domain invariants, versions, callbacks, cascades, stale state in the persistence context, caches, and transaction semantics.

Remember three questions before picking an API:

- **Is the current object new, managed, or detached?**
- **Is the goal modifying one entity per business rules, or transforming many rows by SQL condition?**
- **After the operation, at what point must state in RAM, the database, and other transactions be consistent?**

Answering these three questions clearly helps avoid data overwrites on merge, missed updates from misunderstanding managed state, and dangerous concurrency bugs from careless bulk updates.

### Versioned References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — contracts of `EntityManager.persist`, `merge`, `flush`, `remove`, `Query.executeUpdate`, and lifecycle.
- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — persistence context, flushing, dirty checking, JPQL/HQL DML, bulk mutations, optimistic locking, and caching.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — Hibernate Session API and version-specific HQL features.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — `save`, `@Modifying`, `flushAutomatically`, and `clearAutomatically`.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — transaction boundaries, commit/rollback, and read-only semantics.

When implementing in a project, cross-check against the **exact Hibernate, Jakarta Persistence, Spring Data JPA, and DBMS/Dialect versions** in use. Native SQL and certain HQL syntax are not portable across every framework or database engine.
