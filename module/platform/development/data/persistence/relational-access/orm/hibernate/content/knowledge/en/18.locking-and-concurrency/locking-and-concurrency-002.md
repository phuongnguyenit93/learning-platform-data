# @Version for Optimistic Lock Control

In Hibernate/JPA, multiple users or requests can concurrently load and update an entity. If two transactions both read an old version of data and sequentially write changes, **the later writer can unintentionally overwrite the earlier writer's result**. This phenomenon is called a **lost update**.

Jakarta Persistence's **`@Version`** annotation enables Hibernate to apply **optimistic locking**. Instead of holding a database lock from read time until write time, Hibernate checks whether the record's version has changed since it was read. If another transaction has modified the data, the write operation does not silently proceed as if the data were still fresh.

The mechanism is typically represented in SQL as:

~~~sql
UPDATE inventory_items
SET quantity = ?, version = ?
WHERE id = ? AND version = ?;
~~~

The `WHERE version = ?` condition checks the version that was read. An UPDATE expected to affect exactly one row that returns 0 affected rows can signal stale data, a deleted row, or a version mismatch.

This lesson covers how to use `@Version`, the SQL mechanism, transactions and flushing, conflict handling, REST communication, usage in Spring Data JPA, and caveats with bulk SQL or multiple entities.

## 1. The lost update problem

Suppose the `inventory_items` table contains:

| id | sku | quantity |
| ---: | --- | ---: |
| 10 | LAPTOP-01 | 10 |

Two transactions both want to ship stock:

- Transaction A ships 3 units.
- Transaction B ships 4 units.
- Both read the initial quantity of 10.

Without a conflict detection mechanism:

~~~text
Time        Transaction A                    Transaction B
----------  -------------------------------  ----------------------------
T1          SELECT quantity → 10
T2                                           SELECT quantity → 10
T3          Compute 10 - 3 = 7
T4                                           Compute 10 - 4 = 6
T5          UPDATE quantity = 7
T6          COMMIT
T7                                           UPDATE quantity = 6
T8                                           COMMIT

Final result is quantity = 6, instead of 3.
~~~

When B computes from a stale snapshot and writes 6, A's shipment of 3 units is lost from the final quantity. This is a lost update.

Do not assume an ordinary transaction always prevents this case. Concurrent behavior also depends on database isolation, SQL structure, locks, and when transactions read/write. `@Version` establishes an **explicit version-checking contract** for Hibernate-managed entities.

### 1.1. Does optimistic locking lock from SELECT time?

No. With optimistic locking, two transactions can read the row concurrently and process in Java. When sending the UPDATE, each transaction attempts to write with the version it read; one transaction succeeds, while the other may receive an error due to a stale version.

This differs from pessimistic locking: a pessimistic lock actively asks the database to lock the row or related resources during read/write according to the lock mode, which can cause other transactions to wait.

### 1.2. When is it appropriate?

Optimistic locking is generally suitable if:

- Write conflicts are relatively rare.
- Transactions are read-heavy and do not continuously write to the same row.
- Conflicts can be reported to the user or retried in a controlled manner.
- You want to avoid holding long database locks from read time until write time.

If a row is too "hot," with many transactions constantly contending, retry counts can spike. In that case, consider another update model or concurrency strategy.

## 2. Declaring @Version

Standard Jakarta Persistence import:

~~~java
import jakarta.persistence.Version;
~~~

Common usage:

~~~java
@Version
private Long version;
~~~

Or:

~~~java
@Version
private long version;
~~~

Hibernate manages the version value when the entity is persisted and modified. The application **must not manually increment or arbitrarily assign version** via business setters.

Example:

~~~java
@Version
@Column(nullable = false)
private Long version;

public Long getVersion() {
    return version;
}
~~~

Do not expose a public setter just for clients to push a new version into the object:

~~~java
// Not recommended:
// public void setVersion(Long value) { this.version = value; }
~~~

Version is persistent metadata used for concurrency detection. If a client needs to pass an expected version, receive it via a DTO/HTTP precondition and compare per the API contract; do not treat a client-assigned field directly on the entity as authoritative.

### 2.1. Version types

JPA supports integer types and timestamps per the specification. Hibernate may support additional version formats/strategies depending on version. For new systems, `Long` or `long` is usually simpler, easier to observe, and less risky to compare than timestamps.

Wrapper `Long` is beneficial in certain mechanisms that distinguish new/detached entities when an unassigned value is `null`. Do not rely on assuming every new entity always starts at version 0 or 1: the seed/increment value depends on the provider, data type, and mapping.

### 2.2. Place the annotation on the field or getter?

If `@Id` is on a field, the entity defaults to field access; place `@Version` on the corresponding field:

~~~java
@Id
private Long id;

@Version
private Long version;
~~~

If `@Id` is on a getter and the entity uses property access, place `@Version` on the getter:

~~~java
@Id
public Long getId() {
    return id;
}

@Version
public Long getVersion() {
    return version;
}
~~~

Do not mix field/getter annotations arbitrarily without specifying `@Access`; Hibernate may not map as intended.

## 3. Sample entity: InventoryItem

~~~java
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

    @Column(nullable = false, unique = true, length = 100)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @Version
    @Column(nullable = false)
    private Long version;

    protected InventoryItem() {
        // JPA constructor.
    }

    public InventoryItem(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("Negative stock");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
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
        if (amount <= 0 || amount > quantity) {
            throw new IllegalArgumentException("Insufficient stock");
        }
        quantity -= amount;
    }

    public void increase(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        quantity += amount;
    }
}
~~~

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(100) NOT NULL UNIQUE,
    quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_quantity_non_negative CHECK (quantity >= 0)
);
~~~

This is an example SQL structure, not identical DDL generated across all databases. Real migrations must match the dialect and existing data.

The `CHECK (quantity >= 0)` constraint protects non-negativity. `@Version` protects against certain conflicts between transactions updating the same entity. **The two mechanisms solve different problems.**

## 4. How does Hibernate use @Version in SQL?

Suppose an entity has version 5:

~~~java
InventoryItem item = em.find(InventoryItem.class, 10L);
item.decrease(3);
~~~

When Hibernate dirty-checks and flushes, it may emit SQL equivalent to:

~~~sql
UPDATE inventory_items
SET quantity = 7,
    version = 6
WHERE id = 10
  AND version = 5;
~~~

In actual JDBC, Hibernate uses `?` placeholders and binds values rather than necessarily embedding literals as illustrated. The crux is:

- `id = 10` selects the row to modify.
- `version = 5` selects the exact **version** the application read.
- If successful, persistent state transitions to the new version per the versioning mechanism.
- If the row no longer has version 5, the UPDATE does not match and Hibernate can report a stale state error.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as Database
    A->>DB: SELECT item version=5, quantity=10
    B->>DB: SELECT item version=5, quantity=10
    A->>DB: UPDATE quantity=7, version=6 WHERE version=5
    DB-->>A: 1 row updated
    A->>DB: COMMIT
    B->>DB: UPDATE quantity=6, version=6 WHERE version=5
    DB-->>B: 0 rows / conflict
    B-->>B: Rollback or error handling
~~~

The result is not that B automatically "recomputes quantity=3." Optimistic locking **detects conflicts; it does not automatically reconcile state**.

### 4.1. Version does not necessarily increment when state does not change

~~~java
InventoryItem item = em.find(InventoryItem.class, 10L);
em.flush();
~~~

If there are no persistent changes and no force increment is requested, Hibernate typically does not emit an UPDATE merely because flush was called, so the version does not automatically increment on every read API call.

Version is not a counter of SELECT calls or how many times a user clicked a button.

### 4.2. When deleting an entity

For a versioned entity, a DELETE executed by the ORM can include the version:

~~~sql
DELETE FROM inventory_items
WHERE id = ?
  AND version = ?;
~~~

If the row was updated/deleted by another transaction, the DELETE using the old snapshot may no longer match and will trigger an optimistic locking conflict.

Do not apply this conclusion to all bulk SQL/native DELETEs; bulk operations have their own semantics, covered later.

## 5. When can a conflict error occur?

A setter on a managed entity usually only changes Java state:

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.decrease(2);
// Not guaranteed that UPDATE has run yet.
~~~

Hibernate usually sends the UPDATE at flush or commit. Thus, a version error can arise at:

~~~java
em.flush();
~~~

or at transaction commit if SQL is only executed/checked then.

### 5.1. Resource-local transaction

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    InventoryItem item = em.find(
        InventoryItem.class, itemId
    );

    item.decrease(2);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

This example uses JPA resource-local transactions; if the application uses Spring-managed transactions or JTA, do not manually call `em.getTransaction()` on a framework-managed shared EntityManager.

If another transaction already updated the entity and the version no longer matches, the current transaction may fail. When a persistence error occurs, you generally need to **roll back and close the untrusted persistence context**, rather than trying to fix the object and commit in the same transaction.

### 5.2. Exception types

The JPA API typically uses:

~~~java
jakarta.persistence.OptimisticLockException
~~~

Hibernate may throw internal exceptions for stale object state. Spring Data JPA/Spring ORM may translate them to `OptimisticLockingFailureException` or `ObjectOptimisticLockingFailureException` depending on the case.

The exact exception handling point depends on the transaction manager, provider, and abstraction layer. Do not assume an exception always appears right at a setter call or right at `save()`.

### 5.3. Flush is not commit

~~~java
item.decrease(2);
em.flush(); // May send UPDATE and check version.

// If the transaction rolls back afterward,
// the uncommitted data/new version will be undone.
~~~

The new version may already appear in the managed object and SQL may have been sent, but the transaction is not yet durably confirmed. After a rollback, do not treat the old Java object as a reliable representation of the database; re-read in a new transaction.

## 6. How to handle OptimisticLockException?

When encountering a conflict, do not disable `@Version` or drop the version predicate to "let the update pass." A business decision is needed regarding the fact that state changed during processing.

Typical flow:

1. Let the failed transaction roll back.
2. End the associated `EntityManager`/`Session` scope.
3. Start a new transaction if re-reading data is needed.
4. Compare the new state against the operation the request intended to perform.
5. Choose to notify the user, ask for confirmation, or perform a bounded retry.
6. If retrying, **recompute the decision on the new state**; do not replay the exact old snapshot.
7. Handle external side effects outside the database to prevent duplicate execution.

### 6.1. Business-correct retry example

Initial stock=10:

- A ships 7 units, commits stock=3.
- B also read stock=10 and intends to ship 5 units.
- B gets an optimistic locking exception when trying to write stock=5.
- Correct retry by B: reloads stock=3, sees 5 units are not available, returns a business error.
- Wrong retry by B: reuses the old detached state and forces writing quantity=5.

Optimistic locking only indicates that the old operation is no longer valid. It does not inherently know how to deduct stock, credit money, or adjust a booking schedule.

### 6.2. Retrying in a new transaction

If a service uses Spring `@Transactional` and flush fails, do not catch the exception and re-run the operation inside the **same rollback-only transaction**. Retries should be placed in a layer wrapping each transaction attempt, such as an orchestration layer calling the transactional service again with fresh data.

A retry policy needs bounds, potentially backoff and metrics. For UI edits modifying content, it is often better to return a conflict so the user can decide rather than auto-retrying and overwriting.

### 6.3. Side effects outside the DB

If a service sends an email or calls a payment API before commit fails, a DB rollback does not undo that side effect. On retry, the email/call may be duplicated.

For operations requiring high reliability, consider idempotency keys, transactional outbox, post-commit events, and properly scoped resilience design; `@Version` does not replace these mechanisms.

## 7. Spring Data JPA and @Transactional

Repository:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {
}
~~~

Service:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void ship(Long itemId, int amount) {
        InventoryItem item = repository.findById(itemId)
            .orElseThrow(() ->
                new IllegalArgumentException("Item not found"));

        item.decrease(amount);

        // Dirty checking + @Version handled at flush/commit.
    }
}
~~~

If the loaded entity is managed in the same transaction, calling `repository.save(item)` is not strictly necessary. Hibernate tracks changes via dirty checking.

### 7.1. Do not catch the error and continue the old transaction

~~~java
@Transactional
public void unsafe(Long itemId) {
    try {
        InventoryItem item = repository.findById(itemId)
            .orElseThrow();
        item.decrease(1);
        repository.flush();
    } catch (RuntimeException ex) {
        // Do not ignore and treat the transaction as still valid.
    }
}
~~~

After a flush failure, the transaction may be marked rollback-only or the persistence context may hold inconsistent state. The usual approach is to roll back, start a new transaction/context, and only then retry if the business rules allow.

### 7.2. saveAndFlush is not commit

~~~java
InventoryItem saved = repository.saveAndFlush(item);
~~~

`saveAndFlush()` can trigger the UPDATE and version check earlier in the transaction, but **it does not commit an enclosing transaction**. The transaction can still roll back in a subsequent step.

### 7.3. @Transactional does not replace version

`@Transactional` defines transaction boundaries. `@Version` adds optimistic concurrency checking for ORM-written entities. The two mechanisms complement each other; they are not different names for the same feature.

## 8. Detached entities, merge, and version

When an entity leaves the persistence context, it becomes **detached** while still potentially retaining its ID, version, and previously read fields.

~~~java
InventoryItem detached = loadFromOldContext();

InventoryItem managed = em.merge(detached);
~~~

`merge()` copies the persistent state of the detached source into a managed counterpart and returns the managed instance. For a versioned entity, if the detached source carries an old version, Hibernate can detect the conflict at merge, flush, or commit.

**Note:** Merge does not turn the passed-in detached object itself into a managed instance.

~~~java
InventoryItem managed = em.merge(detached);
managed.decrease(1);
~~~

Modify the returned managed result and understand that a detached source may contain the entire stale persistent state, not just the fields the user edited.

### 8.1. Do not treat JSON with an ID as a safe detached entity

Suppose a client sends:

~~~json
{
  "id": 10,
  "quantity": 7,
  "version": 3
}
~~~

If the server constructs an entity from JSON and calls merge, unsent fields may hold `null`/default values and inadvertently overwrite other state, depending on mapping and deserialization. A client could also supply arbitrary IDs or versions.

For update APIs, a common approach is:

- Use a DTO containing only the fields allowed to change.
- Authorize the user's permissions.
- Load the managed entity within the transaction.
- Check the client's expected version if preventing edits from stale forms.
- Execute domain methods for allowed fields.
- Let Hibernate `@Version` detect races during flush/commit.

### 8.2. Why might @Version alone fail to detect a stale form?

This is very important for REST/web apps.

1. Client A GETs the item when version=3.
2. Client B edits the item and commits; DB advances to version=4.
3. Client A submits the stale form to the server.
4. A's service **neither receives nor checks version=3**, and `find()` loads the managed item at version=4.
5. The service updates a few fields and commits from version=4 to 5 successfully.

Hibernate has no idea A viewed version=3 because A's transaction **started after B committed** and loaded version 4. `@Version` protects against races occurring after A loads version 4; it does not automatically know about earlier form views.

If you want **optimistic concurrency across multiple HTTP requests**, the API must carry the version/ETag the client viewed and compare it on the server.

## 9. REST API: expectedVersion and If-Match

A response can include the version:

~~~http
HTTP/1.1 200 OK
ETag: "item-10-v5"
Content-Type: application/json

{
  "id": 10,
  "sku": "LAPTOP-01",
  "quantity": 10,
  "version": 5
}
~~~

When updating:

~~~http
PATCH /inventory-items/10
If-Match: "item-10-v5"
Content-Type: application/json

{
  "decreaseBy": 3
}
~~~

The server must verify authorization, check the ETag or expected version, perform the operation on the managed entity, and let Hibernate check the version at write time.

For HTTP conditional requests, when `If-Match` no longer matches, the standard response is **412 Precondition Failed**. Systems may also use **409 Conflict** for business-level conflicts per the API contract. Never replace authorization with an ETag.

### 9.1. expectedVersion DTO

~~~java
public record DecreaseStockRequest(
    long expectedVersion,
    int amount
) {}
~~~

Service:

~~~java
@Transactional
public void decreaseWithVersion(
        Long itemId,
        DecreaseStockRequest request) {

    InventoryItem item = repository.findById(itemId)
        .orElseThrow(() ->
            new IllegalArgumentException("Item not found"));

    if (!Long.valueOf(request.expectedVersion())
            .equals(item.getVersion())) {
        throw new StaleClientVersionException(
            "Data has changed, please reload");
    }

    item.decrease(request.amount());

    // @Version still checks conflicts occurring after SELECT.
}
~~~

`StaleClientVersionException` is a hypothetical application business exception class.

Checking `expectedVersion` in Java **does not replace `@Version`**. Two transactions can both pass the Java comparison when reading the same version. Only the version condition in the SQL UPDATE detects races between the check and the write.

### 9.2. ETag must accurately represent the resource

If a response aggregates multiple entities or data outside the item table, InventoryItem's version alone may not represent the entire representation. ETag design must match the API contract, rather than arbitrarily concatenating an ID and version and assuming it covers all data.

## 10. JPA optimistic lock modes

JPA provides additional lock modes for specific cases:

~~~java
em.lock(item, LockModeType.OPTIMISTIC);
~~~

~~~java
em.lock(item, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

| Lock mode | Purpose | Points to remember |
| --- | --- | --- |
| `OPTIMISTIC` | Requests appropriate optimistic version verification | Does not necessarily increment version when unchanged |
| `OPTIMISTIC_FORCE_INCREMENT` | Checks and forces version increment per JPA semantics | May issue a version update even without domain field edits |
| `PESSIMISTIC_READ` / `PESSIMISTIC_WRITE` | Requests appropriate DB lock | May wait/timeout/deadlock depending on DB |

Example:

~~~java
Order order = em.find(Order.class, orderId);
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
~~~

This can be used when the root's version needs to change due to a business operation affecting the aggregate even without directly editing persistent fields on the root.

Do not overuse FORCE_INCREMENT "just to be safe" in every read flow. Unnecessary version increments generate extra conflicts and UPDATEs.

## 11. @Version on aggregate roots and child entities

A root entity:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @Version
    private long version;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

`@Version` on Order protects updates to **Order**'s persistent state. It **does not guarantee** that every add/edit/remove of `OrderLine` will always increment Order's version.

Version-increment behavior from collection/association changes can depend on Hibernate mapping, ownership, and operation type. Therefore, if a business invariant requires every line-item change to coordinate with Order state, design explicit consistency boundaries.

### 11.1. Example race between confirming and adding a line item

- Transaction A loads Order in DRAFT.
- Transaction B confirms Order to CONFIRMED and commits.
- Transaction A adds an OrderLine based on the stale DRAFT state.
- If A's operation only INSERTs a child without properly checking/incrementing the root version, `@Version` on the root may not detect the conflict against the business condition.

You may need root updates, root force increment, root locking, predicates, or another transaction strategy. The choice depends on aggregate design and the database.

### 11.2. Each entity can have its own version

OrderLine can have its own `@Version` when protecting concurrent updates to a single line item. A child's version is not necessarily the root's version. Do not treat all cascaded entities as a single SQL row.

### 11.3. References to independent aggregates

If Invoice references Customer, editing Invoice does not need to increment Customer's version by default. Aggregates with independent lifecycles should have matching concurrency policies rather than unnecessarily incrementing versions on every related entity.

## 12. Bulk JPQL/HQL updates do not apply @Version like dirty checking

An important limitation: **bulk JPQL updates** operate on sets of rows and bypass the per-managed-entity update lifecycle.

Example:

~~~java
int changed = em.createQuery("""
    UPDATE InventoryItem i
    SET i.quantity = i.quantity - :amount
    WHERE i.id = :id
    """)
    .setParameter("amount", 3)
    .setParameter("id", itemId)
    .executeUpdate();
~~~

This statement does not automatically apply version checking/incrementing the way Hibernate dirty-checking updates on an entity do. It can also leave already-managed entities in the persistence context stale.

### 12.1. Bulk update with a version predicate

For integer versions, you can design an explicit command:

~~~java
int changed = em.createQuery("""
    UPDATE InventoryItem i
    SET i.quantity = i.quantity - :amount,
        i.version = i.version + 1
    WHERE i.id = :id
      AND i.version = :expectedVersion
      AND i.quantity >= :amount
    """)
    .setParameter("amount", amount)
    .setParameter("id", itemId)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (changed != 1) {
    throw new ConcurrentUpdateException(
        "Data changed, insufficient stock, or not found");
}
~~~

`ConcurrentUpdateException` is a hypothetical business exception. Note:

- `WHERE version = expectedVersion` rejects stale versions.
- `quantity >= amount` enforces non-negativity inside the UPDATE itself.
- Incrementing version lets other ORM transactions notice the change.
- An affected row count of 0 does not distinguish the reason: stale version, insufficient stock, or missing record.
- Bulk SQL bypasses callbacks and normal domain method rules.
- Existing managed entities can become stale; handle `flush()`/`clear()` or use an independent transaction as appropriate.

This is a purposeful set-based command, not advice to turn every repository save into a bulk UPDATE.

### 12.2. Native SQL and batch jobs

If a script outside Hibernate runs:

~~~sql
UPDATE inventory_items
SET quantity = 5
WHERE id = 10;
~~~

without incrementing version, an ORM transaction that already read the entity with the old version may fail to detect that quantity changed.

All write paths — JPA entity operations, JPQL bulk, native SQL, ETL, background jobs, stored procedures, or triggers — must honor the same version contract, or have another mechanism ensuring concurrency.

### 12.3. Do not mix triggers and ORM version without design

Database-generated versions can be used in certain Hibernate mappings, but then the provider must be configured to read the generated version. If both a trigger and Hibernate increment version inconsistently, WHERE clauses and Java state can break.

For typical problems, using a numeric version managed by Hibernate is simpler.

## 13. Optimistic vs. pessimistic locking

| Criterion | Optimistic `@Version` | Pessimistic lock |
| --- | --- | --- |
| Approach | Read first, check version on write | Hold requested database lock during transaction |
| Conflict | Raises conflict, rollback/retry | May wait, timeout, or deadlock |
| Lock at read time | Not by default | Possible depending on lock mode |
| Best suited for | Rare conflicts | High contention or serialized work |
| Risk | Expensive retries, continuous conflicts | Bottlenecks, prolonged lock hold time |
| Multi-row invariant protection | Not automatic | Also requires selecting the right rows/ranges and isolation |

Example:

~~~java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Pessimistic write may cause the DB to execute a locking query depending on dialect and driver capabilities. Do not use it for every read because it can reduce throughput.

### 13.1. Optimistic does not mean the DB uses no locks

When an UPDATE runs, the database may acquire row locks or apply MVCC/write conflict detection. "Optimistic" here means the application does not actively hold locks from read time throughout processing, instead detecting conflicts via version at write time.

### 13.2. Hot rows and atomic updates

A counter row updated by thousands of requests per second can suffer constant conflicts under `@Version`. An atomic SQL increment, command queue, or data partitioning may fit better depending on invariants. Measure conflict rates before changing strategies.

## 14. @Version does not replace multi-row business constraints

Suppose a system caps active bookings per resource at 100:

- Transaction A counts 99 bookings.
- Transaction B also counts 99 bookings.
- A INSERTs a new booking.
- B INSERTs a new booking.
- Each new booking is a distinct entity with its own version.

`@Version` on individual Bookings **does not prevent total bookings from reaching 101**. No shared versioned row is updated by both transactions.

This is an example of a multi-row invariant/write skew depending on isolation. A mechanism protecting the shared condition is required, such as:

- A row representing capacity/counter updated conditionally.
- A pessimistic lock on the shared resource.
- An appropriate database constraint.
- Higher isolation or transaction serialization.
- Redesigning the aggregate/invariant differently.

Optimistic locking on a single entity does not turn every multi-row workflow into a serializable transaction.

## 15. Timestamp versions and precision

A timestamp version mapping can be used when schema compatibility requires it:

~~~java
@Version
private java.sql.Timestamp version;
~~~

However, timestamps can suffer from resolution issues, clock sources, timezone/precision conversions, and inability to distinguish very close updates. Behavior also depends on the database and Hibernate version.

When there is no special reason, numeric versions are usually easier to understand and test. Do not treat an ordinary `updated_at` column as equivalent to an optimistic version without ensuring exact comparison and increment semantics.

## 16. Adding version to a running production table

If a table lacks a version column, data migration is required. PostgreSQL example:

~~~sql
ALTER TABLE inventory_items
ADD COLUMN version BIGINT;

UPDATE inventory_items
SET version = 0
WHERE version IS NULL;

ALTER TABLE inventory_items
ALTER COLUMN version SET NOT NULL;
~~~

This is only an illustrative backfill sequence. For large tables, consider online migrations, batching, locks, downtime, and application rollout order.

### 16.1. Mixed old and new code during rollout

During rollout, a new service uses `@Version` while an old service still UPDATEs the same row **without incrementing the version column**. In that window, the new service may fail to detect edits made by the old service.

All write paths must be audited and transitioned before considering version protection complete.

### 16.2. Schema validation is not enough

Hibernate validate can check column metadata, but it does not prove all native SQL/jobs honor version. A write contract and concurrent workflow tests are required.

## 17. Testing conflicts with two transactions

You cannot test concurrency properly with two variables pointing to the same entity inside one `EntityManager`. You need **two independent persistence contexts/transactions**.

An integration test scenario:

1. Persist InventoryItem quantity=10, commit.
2. Transaction A opens EntityManager A, loads item and version.
3. Transaction B opens EntityManager B, loads the same item and version.
4. A decreases by 3, flushes/commits successfully.
5. B decreases by 4 on its previously read object.
6. B flushes/commits and receives an optimistic lock conflict.
7. A new transaction reads the item, confirms quantity is 7 (if A was the only committed transaction) and version incremented properly.
8. Verify transaction B rolled back and emitted no duplicate side effects.

With Spring, ensure the test does not accidentally run all steps inside a single default outer test transaction that prevents commits or shares the persistence context. Use `TransactionTemplate` or controlled transaction boundaries to create a real race.

### 17.1. Testing detached merge

Another test:

1. Load entity, end transaction so the object becomes detached.
2. A second transaction updates the entity and commits a new version.
3. A third transaction tries to merge the old detached object.
4. Verify conflict and rollback; new data is not overwritten.

### 17.2. Testing bulk/native updates

If the application has custom SQL updating the same table, test that it coordinates with version or follows another concurrency policy. This area is easily missed when only testing `repository.save()`.

### 17.3. Testing HTTP preconditions

GET returns ETag/version, another client updates, and then the stale request sends the old If-Match/expectedVersion. The API must reject before overwriting; do not only test `@Version` within a single transaction.

## 18. Observability and performance tuning

Optimistic locking overhead typically consists of one version column, one WHERE condition, version updates, and exception handling on conflicts. When conflicts are rare, this cost is generally reasonable compared to holding long pessimistic locks.

On hot write paths, however, measure:

- Rate of `OptimisticLockException`/stale state.
- Retry counts and retry duration.
- Latency, transaction duration, and lock waits.
- Number of UPDATEs on root/child.
- Rate of conflicts caused by actual same-field edits vs. merely touching the same row.
- Impact of batch jobs/native SQL outside the ORM.

If independent business operations all increment the version of one large entity, consider narrowing aggregate boundaries or reshaping the model, provided invariants remain protected.

### 18.1. Retries must be bounded

Never use an infinite retry loop. For safely recomputable operations, consider a small retry count, backoff, and metrics. If conflicts persist, return conflict/try-again rather than overloading the DB.

### 18.2. Do not treat conflicts as system errors that must always be hidden

Many conflicts are normal contention behavior in a multi-user system. Clearly informing the user "data has changed, please reload" can be more accurate than auto-retrying and overwriting someone else's changes.

## 19. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "`@Version` locks the row from SELECT time." | It primarily detects conflicts at write/version-check time. |
| "`@Transactional` automatically prevents all lost updates." | Appropriate versions, locks, isolation, and SQL are needed. |
| "Version increments every time find/flush is called." | Typically increments only when persistent changes or force increment occur. |
| "Clients can edit version to bypass conflicts." | Version is managed by the provider; client version is only expected metadata. |
| "Optimistic locking exception always appears at save()." | Can appear at flush, merge, or commit depending on context. |
| "After the exception, you can still continue the current transaction." | Normally roll back and start a new transaction/context. |
| "Bulk JPQL automatically checks `@Version`." | Bulk DML does not automatically use dirty-checking/version-increment like entity UPDATEs. |
| "Native SQL changing data automatically increments version." | No, unless the SQL/trigger is designed to increment version. |
| "Root version always increments when a child is edited." | Depends on mapping and update style; never assume generally. |
| "Version automatically protects all multi-row invariants." | It does not automatically prevent write skew or multi-row constraints. |
| "With `@Version`, stale forms are automatically rejected." | Client must send the viewed version/ETag to prevent cross-request stale forms. |
| "Successful flush means successful commit." | Flush and commit are two distinct stages. |
| "Timestamp version and numeric version are always the same." | Timestamps have precision/clock concerns; numeric is usually simpler. |
| "Optimistic lock automatically picks the right state on conflict." | It detects conflicts; the domain decides reconciliation/retry. |

## 20. Workflow for adopting @Version

1. **Identify entities prone to concurrent writers.** Assess the impact of lost updates.
2. **Choose an appropriate version type.** Numeric `Long`/`long` is usually easy to manage.
3. **Add `@Version` matching the access strategy** and keep version Hibernate-managed.
4. **Migrate schema and existing data** to have a proper version column.
5. **Load managed entities in a transaction**, apply domain methods/validations.
6. **Let Hibernate flush/commit** and verify the version in SQL.
7. **Roll back on conflict**; do not reuse a tainted context.
8. **Design conflict response/retry** per business rules, avoiding duplicate side effects.
9. **Include expectedVersion/ETag in APIs** if stale forms must be rejected.
10. **Audit bulk/native SQL, jobs, and triggers** so they increment/check version consistently.
11. **Define aggregate/concurrency boundaries**: root, child, multi-row invariants.
12. **Integration test with two real transactions** and monitor conflict rates in production.

## 21. Practice exercises

### Exercise 1: Lost update

Two transactions read stock=10. A subtracts 3 and writes 7; B subtracts 4 from the stale snapshot and writes 6. Explain why the final stock is wrong. How does `WHERE version = oldVersion` change the scenario?

### Exercise 2: SQL version predicate

~~~sql
UPDATE inventory_items
SET quantity = 7, version = 6
WHERE id = 10 AND version = 5;
~~~

If the row currently has version=6, how many rows does the UPDATE affect? When Hibernate expects one row and receives 0, what should the application do?

### Exercise 3: Flush vs. commit

~~~java
InventoryItem item = em.find(InventoryItem.class, id);
item.decrease(1);
em.flush();
// Transaction rolls back afterward.
~~~

Have the new version/quantity been committed? Should the old Java object be trusted as the DB state after rollback?

### Exercise 4: Detached merge

A detached entity holds version=2, while the DB has advanced to version=3. When calling `em.merge(detached)`, what can happen? Does the detached object get reattached into a managed state?

### Exercise 5: HTTP stale form

Client A GETs item version=4; client B updates it to version=5; A PATCHes from the old form, and the server just calls find() and edits managed version=5. Why might `@Version` alone fail to reject A? Propose expectedVersion or If-Match.

### Exercise 6: Bulk JPQL

~~~java
em.createQuery("""
    UPDATE InventoryItem i
    SET i.quantity = i.quantity - 2
    WHERE i.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
~~~

Does bulk DML automatically increment/check version like entity updates? How do you add version, quantity predicates, and row-count checking?

### Exercise 7: Root and child

Order has `@Version`, but one transaction only adds an OrderLine. Another transaction confirms the Order. Is the root version guaranteed to detect a conflict? If an invariant forbids adding lines after confirmation, what additional mechanism might be needed?

### Exercise 8: Retry and email

A transaction sends an email before commit and then hits an optimistic locking conflict. The service retries and sends the email a second time. Why didn't version prevent the duplicate email? Describe using outbox/idempotency/after-commit.

### Hints

- **Exercise 1:** B uses a stale snapshot, losing A's change; the version predicate causes B's UPDATE to match 0 rows once the version changed.
- **Exercise 2:** 0 rows; roll back, reload data, and handle the conflict per business rules.
- **Exercise 3:** Flush does not commit; rollback undoes transactional changes, so re-read in a new context.
- **Exercise 4:** May receive an optimistic locking exception; merge creates/finds a managed counterpart and does not turn the detached source itself into managed.
- **Exercise 5:** The new transaction only knows version=5; the request must carry version=4 and compare it against the latest state.
- **Exercise 6:** Bulk DML requires explicit version checking/incrementing to get similar semantics; use appropriate predicates and row count checks.
- **Exercise 7:** Not guaranteed; consider root update/force increment, locking, or transaction design per invariant.
- **Exercise 8:** External side effects do not roll back automatically; use post-commit sending, outbox, and idempotency.

---

**Takeaway:** `@Version` enables Hibernate to implement **optimistic locking**: on write, the provider checks the entity version that was read and rejects silent updates over a modified version. It protects against certain lost updates, yet **does not reconcile conflicts automatically, replace transactions, cover all bulk SQL, enforce multi-row invariants, or detect stale client forms** unless the API carries version/ETag metadata.
