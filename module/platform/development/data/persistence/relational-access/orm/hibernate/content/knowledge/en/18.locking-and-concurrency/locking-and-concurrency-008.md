# Locking Entities, Relationships, and Actual Protection Scope

## 1. What does a lock command actually protect?

In Hibernate ORM, acquiring a lock on an entity often creates the impression that the entity's entire object graph is protected. Yet the database does not see a Java graph. The database sees **rows, locks, indexes, foreign key relationships, predicates, and transactions**.

Suppose an order has line items:

```text
Order #100
  ├── OrderLine #201 (SKU=JAVA, quantity=2)
  ├── OrderLine #202 (SKU=SQL,  quantity=1)
  └── OrderLine #203 (SKU=JPA,  quantity=3)
```

If the application locks `Order #100`, does that automatically lock all three `order_lines` rows? Can another request insert `OrderLine #204` while the lock is held? If a transaction modifies `OrderLine #201.quantity`, does Order's version increment?

You cannot answer those questions just by looking at:

```java
em.find(Order.class, 100L, LockModeType.PESSIMISTIC_WRITE);
```

You must know the **relationship mapping**, which side owns the foreign key, the lock type, the lock scope, the database dialect, and the transaction conventions across every write path.

The most important takeaway:

> Locking one entity does not mean recursively locking every entity and every row reachable from that entity.

A lock on a row normally protects the row locked by the database. To protect an invariant spanning multiple rows, the application must add versioning, lock related rows, add constraints, configure isolation levels, or enforce a uniform locking protocol.

## 2. Separating three concepts: entity, Java relationship, and database row

A relationship in Java:

```java
order.getLines()
```

can be mapped onto several different structures:

| Mapping | Where is relationship data stored? | Which row represents the association? |
|---|---|---|
| `@ManyToOne` | FK in the owning entity's table | Row of the entity owning the FK |
| `@OneToOne` | FK in one of the two tables | Row of the FK-owning side |
| `@OneToMany(mappedBy=...)` | FK in the child entity's table | Row of each child entity |
| `@ManyToMany` | Join table | Rows in the join table |
| `@ElementCollection` | Collection table | Rows in the collection table |
| `@Embedded` | Columns inside the owner's table | The owner's row itself |

Hibernate can create proxies and persistent collections to represent these associations in memory. Yet a proxy is not a database lock. Locking a Java object reference does not lock other rows automatically; Hibernate must emit appropriate SQL and the database must enforce the lock.

### 2.1. Order and OrderLine example

DDL:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE INDEX idx_order_lines_order_id
    ON order_lines(order_id);
```

Here:

- Row `orders(id=100)` stores Order's status and version.
- Each row `order_lines(id=201...)` stores one OrderLine and FK `order_id=100`.
- The Order–OrderLine association is not stored via a join table; the FK resides in the child table.
- Locking `orders.id=100` does not automatically mean `order_lines` rows are locked.

If using `@ManyToMany`, the association lives in a join table. If using `@ElementCollection`, it lives in a collection table. Protection scope varies with that structure.

## 3. Two primary lock families in JPA/Hibernate

JPA defines two commonly used lock families:

- **Optimistic locking:** lets multiple transactions read concurrently; on write, verifies data has not changed since read time. Usually uses `@Version`.
- **Pessimistic locking:** asks the database to hold locks within the transaction to block conflicting operations per database semantics.

| Criterion | Optimistic | Pessimistic |
|---|---|---|
| Protection method | Compares version/state at flush or commit | Database locks held inside transaction |
| Behavior under contention | A transaction may fail on write | Other transactions may wait or time out |
| Cost under low contention | Usually low | Additional lock acquisition/holding |
| Cost under high contention | May retry frequently | May block, deadlock, time out |
| Suitable for | Read-heavy, write-light; rare conflicts | Short critical sections, notable contention, or serialization needed |
| Protection scope | Checked entity/version | Physically locked rows/database resources |

Neither family automatically protects every invariant. An application can combine optimistic locking, pessimistic locking, and database constraints.

## 4. Optimistic locking with @Version

An entity can declare a version:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class InventoryItem {
    @Id
    private Long id;

    @Column(nullable = false)
    private int available;

    @Version
    private Long version;

    protected InventoryItem() {}

    public void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalArgumentException(
                    "Insufficient stock");
        }
        available -= quantity;
    }
}
```

When loading an item, Hibernate reads both `available` and `version`. When the entity is modified, the versioned UPDATE looks like:

```sql
UPDATE inventory_items
SET available = :new_available,
    version = :new_version
WHERE id = :id
  AND version = :old_version;
```

If another transaction updated the same row, the old version predicate no longer matches. Hibernate detects an unexpected updated row count and reports an optimistic locking failure (usually `OptimisticLockException` via JPA or the corresponding Hibernate exception).

### 4.1. Example of two transactions reading concurrently

```text
Database: InventoryItem #7
available=5, version=10

Transaction A                  Transaction B
-------------                  -------------
read (5, v10)                  read (5, v10)
reserve(4) → local 1           reserve(3) → local 2
UPDATE ... WHERE v=10          UPDATE ... WHERE v=10
row updated = 1                row updated = 0
commit                         optimistic lock failure
                               rollback

Database result: available=1, version=11
```

Version prevents transaction B from blindly overwriting A's result. However, it does not make retry code business-correct by itself. When retrying B, reload stock and re-check whether three units remain.

### 4.2. Which row does version protect?

`InventoryItem`'s `@Version` protects that entity's state per mapping and provider. It does not automatically protect other rows merely because they hold an FK to the item. If a `Reservation` entity is modified, `InventoryItem`'s version does not necessarily increment.

Example:

```text
InventoryItem(id=7, version=10)
    ├── Reservation(id=31, version=4)
    └── Reservation(id=32, version=8)

Update Reservation #31:
  - Reservation #31 version may increment to 5
  - InventoryItem #7 version does not automatically increment just because child changed
```

If an invariant requires all reservation edits to coordinate via `InventoryItem`'s version, design an explicit protocol: controlled parent updates, parent locking, force increment, or suitable database constraints/mechanisms. Never assume an FK propagates versions automatically.

## 5. LockModeType in Jakarta Persistence

JPA provides lock modes via `jakarta.persistence.LockModeType`:

| Lock mode | Meaning |
|---|---|
| `NONE` | No extra lock mode requested |
| `OPTIMISTIC` | Requests optimistic lock check for versioned entity |
| `OPTIMISTIC_FORCE_INCREMENT` | Optimistic lock and forces version increment |
| `PESSIMISTIC_READ` | Requests pessimistic read/shared lock per provider/database capability |
| `PESSIMISTIC_WRITE` | Requests pessimistic write/exclusive lock |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic write lock and increments version of versioned entity |

Older names `READ` and `WRITE` were aliases for optimistic lock modes; new code should use the explicit names `OPTIMISTIC` and `OPTIMISTIC_FORCE_INCREMENT`.

### 5.1. OPTIMISTIC

```java
em.lock(item, LockModeType.OPTIMISTIC);
```

This is not SQL `SELECT ... FOR UPDATE`. Hibernate/JPA ensures an appropriate optimistic version check for the versioned entity inside the transaction. It is useful when explicitly declaring that read values must remain valid through transaction completion.

### 5.2. OPTIMISTIC_FORCE_INCREMENT

```java
em.lock(item, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

Even when ordinary fields on the entity do not change, the provider must perform an optimistic lock check and increment the version per this mode's semantics. It can be used to signal that a change in a related component/aggregate must alter the root's version, though it is only effective if **every write path capable of violating the invariant follows the same protocol**.

### 5.3. PESSIMISTIC_READ

```java
em.lock(item, LockModeType.PESSIMISTIC_READ);
```

Requests a shared/read lock per database capability. Some databases/providers may implement locking via another mechanism or escalate to a write lock if no suitable shared lock exists. Do not assume all other transactions are permitted to write while this lock is held; exact semantics depend on the database.

### 5.4. PESSIMISTIC_WRITE

```java
em.lock(item, LockModeType.PESSIMISTIC_WRITE);
```

Requests a write/exclusive lock on the entity state. On databases supporting row-level locking, Hibernate usually emits SQL similar to:

```sql
SELECT id, available, version
FROM inventory_items
WHERE id = ?
FOR UPDATE;
```

This is a common PostgreSQL example; SQL syntax and provider execution depend on dialect. The lock is normally held until the transaction commits or rolls back.

### 5.5. PESSIMISTIC_FORCE_INCREMENT

```java
em.lock(item, LockModeType.PESSIMISTIC_FORCE_INCREMENT);
```

Requests a pessimistic write lock and increments the version of a versioned entity. It combines database-level serialization with a version signal so other optimistic transactions recognize the entity changed.

### 5.6. Lock modes require an appropriate transaction

Pessimistic locks require an active transaction. Calling lock without a proper transaction can lead to `TransactionRequiredException`. With optimistic locking, operations also need a consistent transaction lifecycle for version checks to be meaningful.

Never hold pessimistic locks across user think time, HTTP service calls, or waiting on input. Long lock durations raise blocking and deadlock risks.

## 6. Locking when loading an entity

JPA allows requesting a lock directly inside `find()`:

```java
InventoryItem item = em.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE);
```

Extra hints can be passed:

```java
import jakarta.persistence.LockModeType;
import jakarta.persistence.PessimisticLockScope;
import java.util.HashMap;
import java.util.Map;

Map<String, Object> hints = new HashMap<>();
hints.put("jakarta.persistence.lock.timeout", 3000);
hints.put("jakarta.persistence.lock.scope",
        PessimisticLockScope.NORMAL);

InventoryItem item = em.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE,
        hints);
```

In this example, timeout is 3,000 milliseconds per JPA hint. Providers/databases may have limits or lack exact support for every value; hints may be ignored per implementation capability. Do not treat this number as a portable guarantee that requests will always wait exactly three seconds.

### 6.1. Locking an already-managed entity

If the entity was already loaded:

```java
InventoryItem item = em.find(InventoryItem.class, itemId);
em.lock(item, LockModeType.PESSIMISTIC_WRITE);
```

Hibernate must execute the appropriate lock for the entity's row. If the entity is detached, first obtain a managed instance in the current persistence context; never treat an arbitrary Java object with a valid ID as directly lockable.

### 6.2. Locking via query

```java
List<InventoryItem> items = em.createQuery(
        "select i from InventoryItem i " +
        "where i.id in :ids order by i.id",
        InventoryItem.class)
        .setParameter("ids", itemIds)
        .setLockMode(LockModeType.PESSIMISTIC_WRITE)
        .getResultList();
```

Query lock mode requests locking selected entities per provider capabilities. `ORDER BY` orders results, yet not every database/provider guarantees lock acquisition happens in exact result order. If deadlocks are a major risk, inspect actual SQL and consider locking rows individually in deterministic order within the same transaction.

### 6.3. Spring Data JPA

With Spring Data JPA repositories, you can attach a lock mode:

```java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from InventoryItem i where i.id = :id")
    Optional<InventoryItem> findForUpdate(@Param("id") Long id);
}
```

The repository method must be called inside an appropriate transaction. `@Lock` configures the lock mode for the query; it does not keep an outer transaction open if the outer transaction boundary is misconfigured.

## 7. Locking an entity does not lock the entire object graph

Consider:

```java
Order order = em.find(
        Order.class, orderId, LockModeType.PESSIMISTIC_WRITE);
```

You cannot conclude any of the following are true:

- Every `OrderLine` of the order is locked.
- Every `Product` referenced by an OrderLine is locked.
- Every row in related join tables is locked.
- No transaction can insert a new OrderLine for this Order.
- Order's version will increment when an OrderLine is edited.

JPA separates locking on **the entity's state** from extended scope over association rows. A lock request does not automatically cascade through the whole entity graph like `CascadeType.PERSIST` or `CascadeType.REMOVE`.

### 7.1. `@ManyToOne` relationship

For example, OrderLine owns the FK:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private Order order;
```

The `order_id` FK sits on the `order_lines` row. Locking Order locks the row in `orders` per the lock request. OrderLine rows do not automatically become locked rows merely because their FK points to Order.

Conversely, locking an OrderLine with `PESSIMISTIC_WRITE` locks the OrderLine row; the referenced Order row is not automatically locked merely because the association is initialized.

### 7.2. `@OneToMany(mappedBy=...)` relationship

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

The `Order.lines` side is the inverse side; the FK sits on `OrderLine.order`. Locking Order does not mean Hibernate locked every child row. If an invariant requires nobody to edit any line while Order is submitted, the application must design a protocol:

1. Every command editing lines must lock Order first.
2. The submit command must also lock the same Order before checking state.
3. Child operations verify parent status within the same transaction.
4. Add constraints or extra mechanisms if non-protocol write paths must also be guarded.

If only one of the write paths locks the parent, the protocol breaks.

### 7.3. `@ManyToMany` relationship

Many-to-many relationships are stored via a join table:

```text
users
  id=1
     │
     ▼
user_roles(user_id, role_id)
     │
     ▼
roles
  id=10
```

Locking User does not automatically lock Role rows; nor does it by default lock every row in `user_roles`. JPA provides `PessimisticLockScope.EXTENDED` to extend lock scope to join-table/collection-table rows matching the mapping, yet it **does not lock referenced target entities**. Exact behavior also depends on provider, dialect, and database.

### 7.4. `@ElementCollection`

Collection table:

```sql
CREATE TABLE account_permissions (
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    permission_code VARCHAR(80) NOT NULL,
    PRIMARY KEY (account_id, permission_code)
);
```

Collection values are not independent entities with their own `@Version`. Lock scope EXTENDED can request locking collection-table rows per JPA/provider semantics. Still, that does not turn a large collection into a recursively locked zone and does not by default block newly inserted rows by every transaction across all databases.

### 7.5. `@OneToOne`

If an entity owns a one-to-one FK, that entity's row holds the FK and locking it protects changing the FK on that row. Yet the target entity remains a separate row. If both entities must be protected, lock both or use another protocol.

## 8. PessimisticLockScope.NORMAL and EXTENDED

JPA defines scopes for pessimistic locks:

| Scope | Conceptual scope |
|---|---|
| `PessimisticLockScope.NORMAL` | Rows representing the locked entity's state, including appropriate secondary tables |
| `PessimisticLockScope.EXTENDED` | Extends locks to rows in join tables/collection tables belonging to appropriate relationships |

Key points:

- EXTENDED does **not** mean locking all referenced entities.
- With `@OneToMany(mappedBy=...)` where the FK is in the child table, child rows are separate entity rows; never assume EXTENDED recursively locks all child rows.
- With `@ManyToMany` or `@ElementCollection`, join/collection-table rows store the associations/values; EXTENDED can extend scope to them per mapping.
- Scope is not a general predicate/range lock protecting all future inserted rows.
- Providers/databases may emit custom SQL or lack full support for expected semantics; verify the real implementation.

Setting scope:

```java
Map<String, Object> hints = Map.of(
        "jakarta.persistence.lock.scope",
        PessimisticLockScope.EXTENDED);

Account account = em.find(
        Account.class,
        accountId,
        LockModeType.PESSIMISTIC_WRITE,
        hints);
```

If you only need to lock the entity row, use NORMAL (typically the default). EXTENDED can increase locked row counts, lock hold duration, and contention. Enable it only when invariants truly require protecting relationship rows stored in join/collection tables.

### 8.1. Lock scope does not replace locking target entities

Suppose User has many Roles via a join table. EXTENDED can protect link rows per provider semantics, yet does not automatically lock rows in the `roles` table. If a Role can change status or be deleted while being granted to a User, lock Role or enforce suitable constraints/FKs.

### 8.2. Lock scope does not automatically prevent phantom rows

Suppose a query read all OrderLines belonging to Order #100. Another transaction inserts a new line after the existing rows are locked. If the database only locks existing rows, the new row may remain unlocked by those locks.

To uphold "no new lines added during submission," you can:

- Require all writers to lock the same parent row before inserting children.
- Use appropriate database isolation/predicate or range locking.
- Use constraints or conditional state transitions.
- Design commands to verify parent state in the same transaction as child inserts.

Locking existing rows and protecting a predicate over a **set of rows** are two distinct problems.

## 9. Locking the parent as a business mutex

A common technique is locking the root/parent row to serialize related changes. For example, all commands adding/removing/editing OrderLines must lock Order:

```java
@Transactional
public void addLine(Long orderId, String sku, int quantity) {
    Order order = em.find(
            Order.class, orderId, LockModeType.PESSIMISTIC_WRITE);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }
    if (!"DRAFT".equals(order.getStatus())) {
        throw new IllegalStateException(
                "Cannot add lines to a submitted order");
    }

    OrderLine line = new OrderLine(order, sku, quantity);
    em.persist(line);
}
```

The submit command must also lock the same row:

```java
@Transactional
public void submit(Long orderId) {
    Order order = em.find(
            Order.class, orderId, LockModeType.PESSIMISTIC_WRITE);
    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }
    if (!"DRAFT".equals(order.getStatus())) {
        throw new IllegalStateException("Order is no longer in draft state");
    }

    order.markSubmitted();
}
```

Because both commands lock the same Order row, one must wait for the other to finish. When submit acquires the lock, it checks the latest state inside the transaction and transitions status. A writer adding a line afterward acquires the lock, sees Order is SUBMITTED, and rejects.

### 9.1. This is a cooperative protocol

Locking the parent as a mutex protects invariants only if **every relevant write path obeys it**:

- Add OrderLine API.
- Edit or delete OrderLine API.
- Import/batch jobs.
- Admin tools.
- Native SQL or other services.
- Triggers/procedures if relevant changes exist.

If any write path skips locking the parent, the application-level mutex cannot guard against it. Database constraints remain necessary for invariants expressible via unique/check/FK rules.

### 9.2. Locking the parent does not automatically lock every child row

In the example, the parent lock **serializes commands by convention**, not because the database recursively locks all OrderLines. That is an important difference between:

- "I lock every child row."
- "Every writer must acquire the same parent lock before modifying children."

The second approach usually reduces the number of locks acquired and also covers the case where no child rows exist yet. However, it demands cooperation from all writers.

### 9.3. Should `@Version` be combined with parent locking?

Yes. `@Version` helps detect stale updates on optimistic paths; pessimistic parent locking serializes commands needing coordination. If child edits do not bump the parent's version, you may need `OPTIMISTIC_FORCE_INCREMENT` or a protocol updating parent version when children change.

Do not mix mechanisms haphazardly. Define one clear rule:

1. Every child command pessimistically locks the parent; or
2. Every child command force-increments the parent version; or
3. Use per-child versions and database constraints without requiring parent version to cover the child graph.

The choice depends on actual contention and invariants.

## 10. Locking an association entity when the link has its own lifecycle

If each relationship row needs an ID, version, status, and audit fields, model it as an association entity:

```text
Project
  └── ProjectMembership
         ├── id
         ├── project_id
         ├── user_id
         ├── role
         ├── status
         └── version
```

Then you can lock the association entity itself:

```java
ProjectMembership membership = em.find(
        ProjectMembership.class,
        membershipId,
        LockModeType.PESSIMISTIC_WRITE);
```

Or use optimistic locking:

```java
@Entity
public class ProjectMembership {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Project project;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private User user;

    @Enumerated(EnumType.STRING)
    private MembershipRole role;

    @Version
    private Long version;
}
```

This protects a specific membership assignment. Yet if the invariant is "each project has at most 10 members," locking one membership is insufficient; you must protect the project/collection overall, e.g., by locking the Project root, using an atomically updated counter, constraints, or suitable isolation.

### 10.1. Unique constraints remain essential

If a user may hold at most one membership per project:

```sql
ALTER TABLE project_memberships
ADD CONSTRAINT uq_project_user
UNIQUE (project_id, user_id);
```

Two transactions can both read and see no membership yet, then both insert. Locking a nonexistent membership has no row to lock. The unique constraint protects the final invariant even if the Java check races.

## 11. Locking existing rows vs. protecting rows about to be created

A query:

```sql
SELECT id
FROM reservations
WHERE room_id = :room_id
  AND booking_date = :booking_date
FOR UPDATE;
```

locks matching existing rows per database semantics. If no reservations exist yet, the query returns 0 rows and there are no rows to lock. Two transactions can both receive 0 rows and both insert.

This is the **insert race / phantom problem**. The fix is not merely adding `PESSIMISTIC_WRITE` to the query.

Options:

- Unique constraint on `(room_id, booking_date, slot)` if the domain requires uniqueness.
- Lock an existing Room/Resource row before checking and inserting reservations; all writers must follow that protocol.
- `SERIALIZABLE` isolation or database-supported range/predicate locking, paired with serialization-failure retry logic.
- A slot/inventory row table with stable identity to lock before booking.

Unique constraint example:

```sql
CREATE TABLE reservations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    booking_date DATE NOT NULL,
    slot_code VARCHAR(20) NOT NULL,
    CONSTRAINT uq_room_date_slot
        UNIQUE (room_id, booking_date, slot_code)
);
```

The database is the final enforcer of uniqueness when transactions contend. Services must catch appropriate constraint errors and translate them into business responses instead of treating every race as an unhandled system failure.

## 12. Locking and specific relationship mappings

### 12.1. `@ManyToOne`: locking the FK-owning row

Suppose:

```java
@Entity
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private Order order;
}
```

Locking OrderLine locks the `order_lines` row; changing `order` updates the FK on that child row inside the transaction. Locking the target Order does not automatically protect edits on all OrderLines.

### 12.2. `@OneToMany` mappedBy: parent is inverse, child owns FK

In:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

adding/removing on the inverse collection must synchronize `OrderLine.order` to write the FK properly. Locking the parent does not automatically lock every child row, so to prevent child edits when parent is closed, use a root-lock protocol or lock specific child rows.

### 12.3. `@ManyToMany`: join table

When adding User to Role:

```sql
INSERT INTO user_roles(user_id, role_id)
VALUES (:user_id, :role_id);
```

The new row does not exist before insert, so locking User and Role rows does not automatically lock an uncreated join-table row. A unique constraint `(user_id, role_id)` prevents duplicates. To serialize membership changes per User, lock the User root before inserting/deleting join rows.

### 12.4. `@ElementCollection`: collection table

For account permissions or article tags, value elements lack their own entity versions. If an invariant like "cannot add permissions while account is locked" is needed, lock Account and verify state in the same transaction, while requiring all writers to follow the protocol.

### 12.5. `@Embedded`: no separate row

Embeddable values are stored in columns of the owner. Locking the owner row covers the embedded columns in that same row. There is no separate child entity to lock by identifier. If a value needs to be referenced/locked independently, consider modeling it as an entity.

## 13. Locking multiple entities: acquisition order and deadlocks

Deadlocks can occur when two transactions lock multiple shared rows in reverse order:

```text
Transaction A                 Transaction B
-------------                 -------------
lock Account #1               lock Account #2
wait for Account #2           wait for Account #1
       │                             │
       └──────── DEADLOCK ───────────┘
```

For example, two accounts transferring money to each other simultaneously. A common safeguard is locking in ascending ID order:

```java
List<Long> ids = Stream.of(fromId, toId)
        .sorted()
        .toList();

Map<Long, WalletAccount> locked = new HashMap<>();
for (Long id : ids) {
    WalletAccount account = em.find(
            WalletAccount.class,
            id,
            LockModeType.PESSIMISTIC_WRITE);
    if (account == null) {
        throw new IllegalArgumentException("Account does not exist");
    }
    locked.put(id, account);
}

WalletAccount from = locked.get(fromId);
WalletAccount to = locked.get(toId);
```

This snippet assumes Java 16+ for `Stream.toList()` and imported collections/streams. Consistent lock ordering eliminates one class of deadlocks caused by reversed lock order, though it does not eliminate all deadlocks from foreign keys, indexes, triggers, or other tables.

If the database reports a deadlock victim, the aborted transaction must roll back. You can retry the **entire transaction** with bounded backoff if the command is idempotent and the error is classified as retryable.

## 14. Lock timeouts and JPA exceptions

JPA provides a timeout hint:

```java
Map<String, Object> hints = Map.of(
        "jakarta.persistence.lock.timeout", 0);

InventoryItem item = em.find(
        InventoryItem.class, id,
        LockModeType.PESSIMISTIC_WRITE, hints);
```

A value of 0 usually requests no waiting if the provider/database supports NOWAIT; positive values usually denote milliseconds per hint. Negative values may leave provider defaults in effect. The hint is a request to the provider, not a portable wait-time SLA.

Possible errors include:

- `PessimisticLockException`: lock failure rolling back the transaction per JPA semantics.
- `LockTimeoutException`: statement-level timeout; transaction is not necessarily rollback-only.
- `OptimisticLockException`: version/state mismatch.
- Database deadlock/serialization errors mapped by the provider to specific exceptions.
- `TransactionRequiredException` if no transaction is active.

Whether a transaction stays active after `LockTimeoutException` and how the driver/provider maps specific errors must be verified in your environment. If a SQL error puts the database transaction into an aborted state, the application must roll back before continuing.

### 14.1. Catching errors at the right boundary

Pessimistic locks can fail immediately on acquisition; optimistic locks may only fail at flush/commit. Therefore:

```java
try {
    tx.begin();
    performOperation();
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
```

Do not wrap `try/catch` only around `em.find()` or `em.lock()`. You must cover both flush and commit. In Spring/JTA, let the transaction manager roll back per rollback rules; do not manually commit/roll back when an interceptor owns the transaction.

## 15. Do bulk DML and native SQL bypass optimistic version?

JPQL bulk update:

```java
int changed = em.createQuery(
        "update InventoryItem i " +
        "set i.available = i.available - :quantity " +
        "where i.id = :id and i.available >= :quantity")
        .setParameter("quantity", quantity)
        .setParameter("id", itemId)
        .executeUpdate();
```

Bulk DML executes directly against the database and bypasses per-managed-entity dirty checking/lifecycle. It does not automatically apply full optimistic versioning as normal managed-entity edits do. If version must increment, explicitly include the version field in the query or use another mechanism:

```java
int changed = em.createQuery(
        "update InventoryItem i " +
        "set i.available = i.available - :quantity, " +
        "    i.version = i.version + 1 " +
        "where i.id = :id " +
        "  and i.version = :expectedVersion " +
        "  and i.available >= :quantity")
        .setParameter("quantity", quantity)
        .setParameter("id", itemId)
        .setParameter("expectedVersion", expectedVersion)
        .executeUpdate();

if (changed != 1) {
    throw new IllegalStateException(
            "Stock changed or insufficient quantity");
}
```

This is a compare-and-set in the database: ID, version, and availability predicates must all hold simultaneously. After bulk DML, corresponding managed instances in the persistence context may still hold stale state; `clear()`, `refresh()`, or use a fresh persistence context per design.

Bulk DML is useful for simple atomic operations, yet you must manage versioning, validation, auditing, and cache invalidation yourself if needed.

## 16. Locking and isolation levels: two complementary mechanisms

Isolation levels define which read/write effects a transaction may observe; row locks control contention on specific resources. Neither replaces all use cases of the other.

| Isolation | Common characteristics | Issues still needing attention |
|---|---|---|
| `READ UNCOMMITTED` | May allow dirty reads depending on database | Unsuitable for many business workflows |
| `READ COMMITTED` | Never reads uncommitted data; each statement can see a different snapshot | Non-repeatable reads, phantoms depending on database |
| `REPEATABLE READ` | Preserves repeatability of certain reads inside transaction | Phantom/locking semantics differ by DB |
| `SERIALIZABLE` | Aims for results equivalent to serial execution | May abort transactions on serialization conflict; requires retry |

PostgreSQL, MySQL/InnoDB, and other databases have differing isolation/locking semantics. Never copy conclusions about gap locks, next-key locks, or predicate locks from one database to another.

### 16.1. When is SERIALIZABLE needed?

If an invariant relies on a complex predicate such as "total reservations within a time window must not exceed 20" and cannot be protected by a simple row/counter/constraint, SERIALIZABLE may be an option. However, transactions may be aborted due to serialization failures; the application must safely retry the entire unit of work.

### 16.2. Locking a row does not create a business snapshot

A pessimistic lock on one row does not turn all queries in the transaction into an immutable snapshot. The transaction still operates under its isolation level and locked rows. If business logic must protect a set or aggregate, a counter/constraint/aggregate row design can be clearer and faster.

## 17. Does a parent's `@Version` protect child collections?

This is a key question when using aggregate roots.

Suppose:

```java
@Entity
public class Order {
    @Id
    private Long id;

    @Version
    private Long version;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
```

and `OrderLine.order` owns the FK. When a transaction updates:

```java
line.changeQuantity(4);
```

Hibernate updates the `OrderLine` row. If `OrderLine` has its own `@Version`, the child's version is protected. Never assume parent `Order`'s version always increments just because a child changed. With an inverse `mappedBy` mapping, the FK relationship belongs to the child; modifying child state does not necessarily modify the parent's persistent state in a way that increments parent version.

For collections managed directly by the owner such as join/collection tables, collection edits may affect the owner's version depending on mapping/provider. Distinguish that case from child entities with an FK in a separate table.

### 17.1. When the parent version must represent the entire aggregate

You can request a force increment:

```java
Order order = em.find(Order.class, orderId);
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);

OrderLine line = em.find(OrderLine.class, lineId);
line.changeQuantity(4);
```

Or pessimistically lock the parent:

```java
Order order = em.find(
        Order.class, orderId, LockModeType.PESSIMISTIC_WRITE);
```

However, these patterns only form a reliable protocol if **every command** editing a child and every command checking Order invariants follow the exact same rule. If a batch job updates `OrderLine` directly without force-incrementing or locking the parent, parent version cannot reflect that change.

### 17.2. Per-child version or root version?

| Model | Advantage | Trade-off |
|---|---|---|
| Each child has its own `@Version` | Independent lines can update concurrently | Misses cross-line conflicts inside the same aggregate |
| Parent version force-incremented per child command | Single token representing aggregate state | Multiple child updates contend on the same parent version |
| Pessimistic lock parent for every child command | Serializes edits by root | Blocking, lower throughput with many child writes |
| DB constraint/counter row | Enforces specific invariant where data is written | Needs explicit SQL and error-mapping design |

Choose based on actual invariants. Not every aggregate needs one single version covering all children.

## 18. Locking in a reservation workflow

Suppose there are `rooms` and `reservations` tables:

```sql
CREATE TABLE rooms (
    id BIGINT PRIMARY KEY,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL REFERENCES rooms(id),
    slot_start TIMESTAMP NOT NULL,
    slot_end TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT ck_reservation_range
        CHECK (slot_end > slot_start)
);
```

If each room has a fixed number of slots, you can create slot rows and lock those rows. If bookings span arbitrary time intervals, a simple unique constraint cannot prevent overlaps; database-specific exclusion constraints, serializable transactions, or a suitable slot model may be required.

Example locking the Room root:

```java
@Transactional
public Long reserve(Long roomId, LocalDateTime start,
                    LocalDateTime end) {
    Room room = em.find(
            Room.class, roomId, LockModeType.PESSIMISTIC_WRITE);
    if (room == null || !room.isActive()) {
        throw new IllegalStateException("Room is unavailable");
    }

    boolean overlaps = !em.createQuery(
            "select r.id from Reservation r " +
            "where r.room.id = :roomId " +
            "and r.status = :status " +
            "and r.slotStart < :end " +
            "and r.slotEnd > :start",
            Long.class)
            .setParameter("roomId", roomId)
            .setParameter("status", ReservationStatus.CONFIRMED)
            .setParameter("start", start)
            .setParameter("end", end)
            .setMaxResults(1)
            .getResultList()
            .isEmpty();

    if (overlaps) {
        throw new IllegalStateException("Time slot already booked");
    }

    Reservation reservation = new Reservation(room, start, end);
    em.persist(reservation);
    return reservation.getId();
}
```

This example assumes entities/enums/constructors are defined and a transaction manager is active. Locking the Room row serializes requests for the same room **if all paths creating/canceling reservations lock Room first**. If any write path skips locking Room, the overlap query still races. For time ranges, add an appropriate database mechanism to enforce non-overlap if it is a strict invariant.

## 19. Locking queried entities: follow-on locking

Some complex query shapes (e.g., DISTINCT, pagination, outer joins, or queries incompatible with direct `FOR UPDATE`) can cause Hibernate to use **follow-on locking**:

1. Run the query fetching entities/IDs.
2. Then emit extra queries locking individual entities or batches of entities.

Consequences can include more SQL than expected, lock ordering differing from query ordering, and a race window between reading and acquiring locks. How Hibernate handles this depends on dialect/version/query shape.

When a locking query is critical to correctness/performance:

- Enable SQL logging in dev/test.
- Inspect the actual queries and lock clauses.
- Watch for follow-on locking or related warnings.
- Avoid complex pagination on locking queries unless verified.
- If locking a set of IDs, consider loading and locking in batches with deterministic ordering.

Never rely solely on `@Lock` or `setLockMode()` to assume the database locked the exact intended row set.

## 20. Lock timeouts and error handling

JPA supports the timeout hint:

```java
Map<String, Object> hints = Map.of(
        "jakarta.persistence.lock.timeout", 0);

InventoryItem item = em.find(
        InventoryItem.class, id,
        LockModeType.PESSIMISTIC_WRITE, hints);
```

A value of 0 usually asks not to wait if the provider/database supports NOWAIT. Positive values usually indicate milliseconds; providers may lack support or map differently. Verify dialect and database behavior.

Possible errors:

- `PessimisticLockException`: lock failure rolling back the transaction per JPA semantics.
- `LockTimeoutException`: statement-level timeout; transaction is not necessarily rollback-only.
- `OptimisticLockException`: version/state mismatch.
- Database deadlock/serialization errors mapped by the provider to specific exceptions.
- `TransactionRequiredException` if outside a transaction.

Do not catch any `PersistenceException` and immediately retry inside the same transaction. Once the DB marks a transaction aborted, subsequent SQL keeps failing. Roll back, open a new transaction, and retry only confirmed transient errors.

### 20.1. Retries require idempotency

If a reservation request times out after the database committed yet the response was lost, a retry can create a second reservation. Use a unique request key / business key:

```sql
ALTER TABLE reservations
ADD COLUMN request_key VARCHAR(80) NOT NULL;

ALTER TABLE reservations
ADD CONSTRAINT uq_reservation_request_key UNIQUE (request_key);
```

In the application, retrying with the same request key finds or handles the existing record rather than duplicating side effects. The unique constraint is the final safeguard for idempotent creation.

## 21. Transaction boundaries dictate lock hold duration

Pessimistic locks are normally held until the transaction ends. Hence code like:

```java
@Transactional
public void process(Long id) {
    Item item = em.find(
            Item.class, id, LockModeType.PESSIMISTIC_WRITE);

    callRemotePricingService(); // Never hold DB locks across network waits.

    item.updatePrice(...);
}
```

can hold locks for the entire slow remote call. This increases lock waits, deadlocks, and connection pool pressure.

A better structure is usually:

1. Read needed data and call external services before opening the critical transaction, if semantics allow.
2. Open a short transaction.
3. Acquire lock, verify current state/version.
4. Apply database mutations.
5. Commit early.
6. Dispatch events/notifications via an outbox or suitable post-commit mechanism.

You cannot always move network calls outside the transaction if external results decide what to write; in those cases use sagas, idempotency, or compensating protocols instead of holding locks indefinitely.

## 22. Locking across multiple tables and lock ordering

An entity may use secondary tables or multiple associations. Pessimistic lock scope NORMAL can request locking rows representing entity state, including secondary table rows per JPA/provider semantics. That still differs from locking all related entities.

If a transaction must lock:

```text
Order
  ├── Customer
  ├── OrderLine A
  └── OrderLine B
```

define a consistent order, e.g.:

1. Lock Order.
2. Lock Customer.
3. Lock OrderLines in ascending ID order.

All related commands should follow the same order. Another transaction locking Customer before Order can cause a deadlock. Lock ordering is part of architectural protocol, not merely an optimization detail.

## 23. `@Lock` in Spring Data and transaction boundaries

Repository example:

```java
public interface OrderRepository
        extends JpaRepository<Order, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select o from Order o where o.id = :id")
    Optional<Order> findForUpdate(@Param("id") Long id);
}
```

Service:

```java
@Service
public class OrderCommandService {
    private final OrderRepository orders;

    public OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void submit(Long id) {
        Order order = orders.findForUpdate(id)
                .orElseThrow(() ->
                        new IllegalArgumentException("Order not found"));
        order.markSubmitted();
    }
}
```

The repository method can be invoked inside the service transaction. If a locking query is called without a transaction spanning long enough, the database lock may be released as soon as an implicit transaction finishes or the provider may throw a transaction-required error. Wrap the transaction boundary around the entire read-check-write, not just around the locking query.

In Spring, `@Transactional` must be invoked through a proxy/interceptor. Self-invocation or multiple transaction-manager setups can cause a method not to participate in the transaction as expected.

## 24. Database constraints and locking must work together

Locks usually protect an active execution flow while a transaction runs. Constraints protect **eventual** data integrity whether writes arrive from Hibernate, SQL scripts, or another service.

| Invariant | Appropriate tool |
|---|---|
| A user has at most one membership per project | `UNIQUE(project_id, user_id)` |
| Quantity must be positive | `CHECK(quantity > 0)` |
| Child must belong to existing parent | `FOREIGN KEY` |
| Negative balances forbidden | `CHECK(balance >= 0)` paired with appropriate atomic update/locking |
| No two reservations for the same slot | `UNIQUE` key / slot model |
| Parent must still be DRAFT when adding child | Parent lock protocol + in-transaction state check; optionally DB procedure/conditional write |
| Total children within limit | Root lock / atomic counter / serializable or slot model, depending on domain |

Not every invariant can be expressed as a simple constraint. Yet whenever the database can enforce it, let the database act as the final defense rather than only checking in Java before writing.

## 25. `@Version` and unique constraints solve two different races

Suppose two transactions add the same email to a subscriber list:

```text
T1: SELECT → email absent
T2: SELECT → email absent
T1: INSERT
T2: INSERT
```

If parent version does not increment when two transactions both add children, optimistic locking on the parent will not stop this race. A unique constraint:

```sql
ALTER TABLE subscribers
ADD CONSTRAINT uq_subscriber_email UNIQUE (email);
```

directly enforces uniqueness. Conversely, if two transactions edit a mutable field on the same existing entity, `@Version` is the appropriate mechanism to detect stale writes.

Choose the mechanism by **the exact condition needing protection**, not by the generic label "concurrency control."

## 26. Testing protection scope rather than just testing annotations

A unit test asserting code calls:

```java
em.find(Order.class, id, LockModeType.PESSIMISTIC_WRITE);
```

does not prove the database actually protects the invariant. You need integration tests against a production-like database engine with two independent transactions.

### 26.1. Testing basic row locks

Scenario:

1. Transaction A opens and locks InventoryItem row with `PESSIMISTIC_WRITE`.
2. A holds transaction uncommitted.
3. Transaction B tries to lock/update the same row.
4. Verify B blocks or times out per database/hint.
5. A commits/rolls back.
6. Verify B proceeds or receives the expected error.

Use two distinct EntityManagers/Sessions and two genuinely independent connections. Never run two operations in the same persistence context and infer concurrency behavior.

### 26.2. Testing root-lock protocols

Verify:

- Request A locks Order and prepares to submit.
- Request B adds OrderLine while also locking Order.
- Verify B waits for A; once A commits, B reads the new state and rejects.
- Create an experimental write path skipping the root lock to confirm the protocol does not guard uncooperative paths; if external writers exist, add DB constraints/enforcement.

### 26.3. Testing phantom/unique races

Two transactions both query "does not exist," then both insert. Verify the unique constraint allows only one transaction to succeed. If the design relies on SERIALIZABLE, test serialization failures and retries.

### 26.4. Testing versions

Two EntityManagers load the same entity/version. Transaction A commits an update; transaction B edits the stale instance and commits. Verify B receives an optimistic lock exception and A's data stays intact.

### 26.5. Monitoring SQL and locks in the database

In test environments:

- Enable SQL logging to verify `FOR UPDATE` or equivalent lock clauses.
- Inspect bind parameters and query ordering.
- Use database tools to observe lock waits/blocked sessions.
- Check indexes on query predicates.
- Never substitute H2 completely for PostgreSQL/MySQL when testing dialect-dependent lock semantics.

## 27. Choosing a strategy by invariant

| Business need | Strategy often considered |
|---|---|
| Multiple users independently edit fields on the same entity | `@Version` on the entity |
| Two requests update stock and must keep it non-negative | Optimistic version or atomic conditional UPDATE, paired with CHECK |
| All operations on an Order must serialize | Pessimistic lock on Order root, obeyed by all writers |
| Updating an independent OrderLine | Version/lock on OrderLine; verify parent status per protocol |
| Modifying membership via join table | Lock owner/association per invariant, unique constraint |
| Protecting only existing association rows | Pessimistic lock scope EXTENDED if mapping/provider fits |
| Blocking duplicate nonexistent associations | Unique constraint, not just row locks |
| Protecting complex predicates/ranges | `SERIALIZABLE` isolation or database-specific range/predicate mechanisms |
| Multiple rows always locked together | Acquire in stable order; keep transactions short |
| Multiple resources must commit atomically | JTA/XA if all resources support it; otherwise consider outbox/saga |

## 28. Workflow for designing locks for an aggregate

When starting a feature, follow these steps:

**1. State invariants in business terms.** E.g., "A SUBMITTED Order must not have lines added, edited, or deleted."

**2. Identify all rows participating in the invariant.** Order, OrderLine, join tables, inventory, reservations, or counters.

**3. Check where the mapping stores relationships.** Does the FK live on owner or child? Is there a join table? Does a collection have its own table?

**4. Choose contention mechanisms.** Per-entity version, specific row lock, root lock, unique/check/FK constraints, or isolation level.

**5. Define one protocol for all writers.** APIs, batches, schedulers, admin tools, native SQL, and other services must all comply if the invariant relies on cooperative locking.

**6. Keep transactions short.** Acquire locks, check state, write, and commit; avoid network calls and slow work inside critical sections.

**7. Handle failures purposefully.** Optimistic conflicts, lock timeouts, deadlocks, and serialization failures each need distinct retry policies; commands need idempotency if retryable.

**8. Test against the real database.** Two independent transactions, lock waits, insert races, version conflicts, and actual SQL.

## 29. Diagram for choosing lock scope

```text
               Need to protect an invariant
                            │
                Where does the invariant live?
                            │
          ┌─────────────────┼─────────────────┐
          │                 │                 │
      One entity     Multiple entities   Set / Predicate
          │                 │                 │
          ▼                 ▼                 ▼
       @Version       Stable root exists?  Can a constraint express
          │                 │              the invariant?
          │           ┌─────┴─────┐           │
          │          YES         NO       ┌───┴────┐
          │           │           │      YES      NO
          │           ▼           ▼       │        │
          │      Lock root +   Lock each  ▼        ▼
          │      protocol      specific  UNIQUE / CHECK /
          │      for all       row/assoc  FK     SERIALIZABLE /
          │      writers       entity            range/predicate lock
          └─────────────────┬──────────────────────┘
                            ▼
                Clear transaction boundaries
                timeout, deadlock, retry, idempotency
                            │
                            ▼
                Integration tests with real DB
```

## 30. Key conclusions to remember

`@Version` protects the state of the versioned entity; it does not automatically propagate across all related entities. `PESSIMISTIC_WRITE` typically locks the row representing the entity, without recursively locking the object graph. `PessimisticLockScope.EXTENDED` can extend to appropriate join/collection-table rows, yet does not lock referenced entities and is not a mechanism blocking all phantom inserts.

With `@ManyToOne` and `@OneToMany(mappedBy=...)`, the FK usually resides in the child table; locking the parent does not automatically lock all child rows. With `@ManyToMany` and `@ElementCollection`, the association lives in a join/collection table; extended scope can cover those rows, though provider and database behavior must be verified. When protecting an aggregate-wide invariant, a root-lock protocol only works if every write path obeys it.

Finally, **row locks, version checks, constraints, and isolation levels solve different classes of races**. Sound design begins with the invariant, pinpoints the exact rows/predicates to protect, and selects matching mechanisms. Only inspecting SQL and testing with multiple independent transactions on the real database reveals the true scope of protection.
