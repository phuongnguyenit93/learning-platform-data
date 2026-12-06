# Pessimistic Locking When Loading or Querying Entities in Hibernate

In multi-user applications, two transactions can read the same record and simultaneously want to modify it. For instance, an inventory item has only **one** unit left, yet two purchase requests both see a quantity of `1`. If both check and then deduct stock without an appropriate concurrency mechanism, the system can oversell stock or overwrite each other's changes.

Hibernate supports **pessimistic locking**: when loading an entity or running a query, the application asks the database to place locks on the relevant data rows. Contending transactions must wait, fail, or skip locked rows (when an appropriate mechanism is used), instead of modifying concurrently based on a stale snapshot.

Core example:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

This call is not merely "load the entity with ID `itemId`": Hibernate also requests a **database lock** according to the lock mode and dialect. A typical SQL statement in PostgreSQL is:

~~~sql
SELECT id, sku, available_quantity, version
FROM inventory_item
WHERE id = ?
FOR UPDATE;
~~~

However, pessimistic locking **does not create a transaction by itself, does not commit automatically, is not Java `synchronized`, does not replace database constraints, and does not guarantee every query uses exact `FOR UPDATE` syntax**. To apply it properly, you must understand lock acquisition timing, lock duration, lock modes, SQL limitations, and conflict handling.

> **Scope:** Examples use Jakarta Persistence (`jakarta.persistence`), Hibernate ORM 6.x, PostgreSQL for SQL illustrations, and some comparisons with MySQL/Oracle/SQL Server. Hibernate 5 uses `javax.persistence`. Actual locking syntax and strength are determined by the Hibernate dialect, database version, transaction isolation, mappings, and query shape. SQL samples are explanatory models, not a guarantee of exact statements on every system.

## 1. Why is pessimistic locking needed?

Consider the inventory table:

~~~text
inventory_item
+----+----------+--------------------+---------+
| id | sku      | available_quantity | version |
+----+----------+--------------------+---------+
| 42 | BOOK-001 |                  1 |       0 |
+----+----------+--------------------+---------+
~~~

Two requests start almost simultaneously:

~~~text
Transaction A                        Transaction B
---------------------------          ---------------------------
SELECT quantity -> 1                 SELECT quantity -> 1
Check enough stock                   Check enough stock
quantity = 0                         quantity = 0
UPDATE quantity=0                    UPDATE quantity=0
COMMIT                               COMMIT

Result: both requests are told the order succeeded,
even though only one unit actually existed.
~~~

This is an example of a **check-then-act race**: the check condition and the update operation are not consistently protected within the same transaction. Relying solely on the read value lets two requests decide from data that is no longer valid.

One solution is requiring a transaction that wants to modify stock to **lock the row before checking and deducting**:

~~~text
Transaction A                        Transaction B
---------------------------          ---------------------------
SELECT ... FOR UPDATE
  -> locks item #42
                                      SELECT ... FOR UPDATE
                                      -> waits for A to release lock
Reads quantity=1
Deducts to 0
UPDATE + COMMIT
  -> releases lock
                                      Proceeds to read item #42
                                      -> quantity=0
                                      Rejects order
                                      ROLLBACK/COMMIT unchanged
~~~

With appropriate isolation and mappings, transaction B does not decide based on stale quantity before acquiring the lock. That is the benefit of pessimistic locking: **converting contention into waiting or failing to acquire the lock at a deterministic point**, rather than letting both sides decide from unprotected state.

### Yet it is not the only solution

An atomic conditional SQL update:

~~~sql
UPDATE inventory_item
SET available_quantity = available_quantity - 1
WHERE id = 42
  AND available_quantity >= 1;
~~~

can also solve the stock deduction problem if the application checks the **affected row count** and designs transactions properly. For this case, conditional atomic SQL can be cleaner than loading and locking an entity. Pessimistic locking shines when you need to **read multiple attributes, check multiple conditions, and operate per business rules** within a transaction boundary.

## 2. What does pessimistic locking lock?

The term "locking an entity" in JPA/Hibernate should be understood as **asking the database to lock the data rows representing the entity** according to the lock mode and SQL supported by the dialect. It does not mean the JVM puts a mutex on a Java object.

~~~text
Java Thread A -> EntityManager A -> Hibernate SQL -> DB Transaction A
                                                     |
                                                     +-- lock row inventory_item/42
                                                     |
Java Thread B -> EntityManager B -> Hibernate SQL -> DB Transaction B
                                                     |
                                                     +-- wait / reject / skip
~~~

Consequences:

- Two `Session`s in **two different application processes** can still contend on the same DB row.
- Java `synchronized(item)` only coordinates threads sharing **one JVM monitor**; it does not protect rows across other instances.
- The database decides lock compatibility, wait queues, deadlock detection, lock timeouts, and lock release timing.
- On an MVCC DB, a transaction holding `FOR UPDATE` usually **does not block plain SELECTs** reading a committed version; it primarily blocks operations that **conflict on locks/writes**. Do not interpret "WRITE lock" as "nobody else can read."
- Locks are held by the **database transaction** until commit/rollback per DB semantics, not released immediately when the Java `find()` method returns.

### Row locks differ from table locks

`SELECT ... FOR UPDATE` usually acquires **row-level locks** on selected rows, though the DB may also hold necessary table-level intention/relation locks to execute the statement. Do not say "Hibernate only locks one exact row and absolutely no other locks exist." With joins, filter predicates, indexes, and differing dialects, the set of locked rows can be broader than what Java code intends.

## 3. Jakarta Persistence pessimistic lock modes

JPA provides three main values:

| `LockModeType` | Goal | Typical meaning |
|---|---|---|
| `PESSIMISTIC_READ` | Read rows under a suitable lock mode, restricting conflicting writers during the transaction. | Usually targets a **shared/read lock** when DB supports it; provider may use a stronger lock when needed. |
| `PESSIMISTIC_WRITE` | Intend to update or protect row-based decisions against competing writers. | Usually corresponds to an **exclusive row lock** such as `SELECT ... FOR UPDATE`. |
| `PESSIMISTIC_FORCE_INCREMENT` | Acquire a pessimistic lock and request incrementing the version of a versioned entity. | Used when a logical change must be recorded via `@Version`, even without editing regular fields. |

Do not confuse with the other two groups:

| `LockModeType` | Group | Difference |
|---|---|---|
| `NONE` | No specific entity lock requested via this API | Does not guarantee the database takes zero locks during reads/writes. |
| `OPTIMISTIC` | Optimistic locking | Typically relies on version checks rather than holding row locks from load time. |
| `OPTIMISTIC_FORCE_INCREMENT` | Optimistic locking with version increment | Not equivalent to requesting a pessimistic database row lock from load time. |

JPA defines semantics at the API level; dialects may use different SQL syntax or fallback locking mechanisms. If a database lacks a suitable shared lock, `PESSIMISTIC_READ` may be implemented with a write/exclusive-equivalent lock. **Do not assume PESSIMISTIC_READ is always mutually compatible across two transactions on every DBMS.**

## 4. Preparing the entity and schema for examples

Inventory entity:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_item")
@SequenceGenerator(
    name = "inventory_gen",
    sequenceName = "inventory_item_seq",
    allocationSize = 1
)
public class InventoryItem {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "inventory_gen"
    )
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 80)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected InventoryItem() {}

    public InventoryItem(String sku, int initialQuantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
        this.sku = sku;
        this.availableQuantity = initialQuantity;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getAvailableQuantity() { return availableQuantity; }

    public void reserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (availableQuantity < units) {
            throw new IllegalStateException("Not enough stock");
        }
        availableQuantity -= units;
    }
}
~~~

Corresponding PostgreSQL DDL:

~~~sql
CREATE SEQUENCE inventory_item_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    available_quantity INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_inventory_quantity
        CHECK (available_quantity >= 0)
);
~~~

Suppose item `id=42` already exists. Database `CHECK` prevents negative quantities, but **does not prevent two transactions from both announcing successful reservations** if both rely on uncoordinated read-check-update. Thus, you must design both **transactional decisions** and **DB constraints**.

### Why keep `@Version` as well?

Pessimistic locking and optimistic locking **can coexist**. `@Version` helps detect some concurrent updates arriving via other ORM paths or checks stale versions when appropriate. It does not remove the need for all writers to follow the transaction protocol, and `PESSIMISTIC_WRITE` does not automatically require incrementing version merely because a lock was acquired without an update. A later section compares the two mechanisms.

## 5. Locking immediately upon `find()`

The JPA API is clearest when the primary key is known:

~~~java
import jakarta.persistence.LockModeType;

InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

This must be called **inside an active transaction**. A Spring-managed service flow:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final EntityManager entityManager;

    public InventoryService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public void reserve(long itemId, int units) {
        InventoryItem item = entityManager.find(
            InventoryItem.class,
            itemId,
            LockModeType.PESSIMISTIC_WRITE
        );
        if (item == null) {
            throw new IllegalArgumentException("Item not found");
        }

        item.reserve(units);
        // No need to call update() after a managed entity setter.
        // Hibernate dirty checking flushes changes when the transaction commits.
    }
}
~~~

Logical order:

1. Transaction begins when the service method is invoked properly via Spring's transaction proxy.
2. Hibernate loads `InventoryItem` and requests a DB lock.
3. Once locked, the application checks stock and decrements quantity.
4. Hibernate flushes the update as needed; the database checks constraints/version.
5. Commit releases the lock and persists data. If an exception causes rollback, the lock is also released per DB transaction semantics.

### Why is `flush()` not needed right after `reserve()`?

The lock is held in the database throughout the transaction; dirty checking and flush/commit synchronize modified fields per JPA/Hibernate. Calling flush early does not make the lock "stronger" or release it earlier. As long as the transaction remains open, the lock generally stays held even after flushing.

### What if not using Spring?

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
try {
    InventoryItem item = entityManager.find(
        InventoryItem.class,
        42L,
        LockModeType.PESSIMISTIC_WRITE
    );
    if (item == null) {
        throw new IllegalArgumentException("Missing inventory item");
    }
    item.reserve(1);
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
~~~

This example uses application-managed `RESOURCE_LOCAL` transactions. With JTA/container-managed transactions or Spring, do not manually call `getTransaction().begin()/commit()` like this.

## 6. Two competing transactions using PESSIMISTIC_WRITE

Suppose stock is `1`, and two requests both call `reserve(42, 1)`. In PostgreSQL under common `READ COMMITTED` isolation:

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT item 42 FOR UPDATE
    DB-->>A: row + lock granted (qty=1)
    B->>DB: SELECT item 42 FOR UPDATE
    Note over B,DB: B waits on A's row lock
    A->>A: reserve(1) -> qty=0
    A->>DB: UPDATE item 42
    A->>DB: COMMIT
    Note over DB: A's lock is released
    DB-->>B: Lock granted; reads consistent state
    B->>B: Checks qty=0
    B-->>DB: ROLLBACK or COMMIT unchanged
~~~

The core meaning is that **B cannot pass the stock-check step while another writer holds a conflicting lock on that row**.

Important conditions:

- Both transactions must actually use a compatible locking protocol. If one writer skips checks and writes directly via flawed logic, transaction A's pessimistic lock does not turn the business rule into a universal invariant.
- Post-wait read behavior also depends on isolation (e.g., `REPEATABLE READ`/`SERIALIZABLE` may throw a serialization failure rather than seeing the new version as in `READ COMMITTED`).
- If A rolls back, B can proceed with the state prior to A's update.
- Plain `SELECT` statements in an MVCC DB may still read old committed data while A holds `FOR UPDATE`. Do not infer all readers are blocked.

### Is the lock held after the method finishes?

If the transaction also ends at the end of the method, the lock is usually released on commit/rollback. If the method participates in a larger **outer** transaction, the lock can persist until the outer transaction finishes. That is why transaction boundaries matter more than where the `find()` line sits in code.

## 7. Locking when querying with JPQL/HQL

Applications do not always know the ID. You may need to look up an entity by SKU or business criteria and acquire a lock during the query:

~~~java
InventoryItem item = entityManager.createQuery(
    """
    select i
    from InventoryItem i
    where i.sku = :sku
    """,
    InventoryItem.class
)
.setParameter("sku", "BOOK-001")
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getSingleResult();
~~~

Hibernate may translate this into:

~~~sql
SELECT i.id, i.sku, i.available_quantity, i.version
FROM inventory_item i
WHERE i.sku = ?
FOR UPDATE;
~~~

`setLockMode()` attaches the lock request to a query **returning entities**. When multiple rows match, which rows are locked depends on the query, SQL dialect, and execution plan. Do not apply row-lock modes to scalar-only projections expecting JPA to "lock a `count(*)` value" like an entity.

### Fetching a list by condition

~~~java
List<InventoryItem> items = entityManager.createQuery(
    """
    select i from InventoryItem i
    where i.availableQuantity > 0
    order by i.id
    """,
    InventoryItem.class
)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
~~~

The query can lock **many rows**. On a table with millions of items, running a wide locking query just to pick one item is expensive, forces many transactions to wait, and raises deadlock risk. Restrict predicates and row counts to match actual needs.

### `setLockMode()` is not `setMaxResults()`

`setMaxResults(1)` only limits returned entities per query semantics and dialect; it does not tell you exactly which DB rows were inspected/locked across every execution plan. Especially with joins, pagination, and follow-on locking, inspect the real SQL and plan.

## 8. Locking an already-managed entity with `entityManager.lock()`

If the entity was loaded earlier without requesting a lock:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class, itemId
);

entityManager.lock(
    item,
    LockModeType.PESSIMISTIC_WRITE
);

item.reserve(1);
~~~

`lock(entity, mode)` asks the provider to apply the lock mode to a **managed entity** in the current persistence context. It may emit additional SQL, such as a `SELECT ... FOR UPDATE` or DB-appropriate statement.

### Error if the entity is detached

~~~java
InventoryItem detached = loadInOldSession(itemId);

entityManager.lock(
    detached,
    LockModeType.PESSIMISTIC_WRITE
);
// Invalid if detached is not managed in the current context.
~~~

JPA `lock()` requires a managed entity; passing a detached entity may throw `IllegalArgumentException` or an equivalent exception. Find the managed entity inside the transaction before locking, or restructure the service to load with the lock upfront.

### Locking after reading leaves a time gap

~~~text
T1: find() unlocked -> reads quantity=1
T2: another transaction updates quantity=0 and commits
T1: lock() and then uses the value read earlier
~~~

If T1 does not refresh/re-validate state after acquiring the lock, business decisions can rely on stale data. Therefore, for **check-then-act**, it is usually clearer to call `find(..., PESSIMISTIC_WRITE)` or a query with `setLockMode()` **right when fetching the data to check**, rather than reading unlocked first and locking later.

When you must upgrade a lock on an already-managed entity, understand whether Hibernate re-reads via SQL, checks version, or keeps existing state, and consider `refresh(entity, lockMode)` or redesigning data-loading boundaries as needed.

## 9. `refresh()` with lock when state must be reloaded

JPA supports refreshing a managed entity with a lock mode:

~~~java
entityManager.refresh(
    item,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Conceptually, this asks the provider to **reload state from the database** for the managed entity while acquiring the appropriate lock. It differs from plain `lock(item, mode)`, because `refresh()` overwrites current state with the loaded data.

### Critical warning

~~~java
item.reserve(1); // pending local edit
entityManager.refresh(
    item,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

`refresh()` can **overwrite unflushed edits on the entity**. Thus, do not treat refresh+lock as a "safer" operation if you want to preserve local edits. First decide what you need:

- **Load and lock immediately**: `find(..., lockMode)`.
- **Lock an existing managed object**: `lock(entity, lockMode)`, watching out for stale state.
- **Reload and lock the row**: `refresh(entity, lockMode)` when replacing local state is acceptable.

`refresh` is not "commit" and does not guarantee seeing another uncommitted transaction; DB isolation still applies.

## 10. Hibernate native Session API

Besides standard `EntityManager`, Hibernate's native `Session` can request locks directly in load operations:

~~~java
import org.hibernate.LockMode;
import org.hibernate.Session;

try (Session session = sessionFactory.openSession()) {
    var tx = session.beginTransaction();
    try {
        InventoryItem item = session.get(
            InventoryItem.class,
            42L,
            LockMode.PESSIMISTIC_WRITE
        );

        if (item == null) {
            throw new IllegalArgumentException("Missing item");
        }
        item.reserve(1);
        tx.commit();
    } catch (RuntimeException failure) {
        tx.rollback();
        throw failure;
    }
}
~~~

Method names/overloads and `LockOptions` parameters on native Hibernate can vary by version. JPA `LockModeType` is a good choice if the project wants provider portability; use Hibernate-specific APIs when needing capabilities like timeout/skip-locked not yet portably expressible in JPA.

### Can HQL queries use Hibernate lock options?

Yes, Hibernate provides dedicated methods/hints on corresponding query types. However, do not depend on native APIs if you only need `PESSIMISTIC_READ`/`PESSIMISTIC_WRITE`: JPA's `TypedQuery.setLockMode()` already expresses the core requirement.

## 11. PESSIMISTIC_READ: reading with a shared lock when DB supports it

For instance, a transaction wants to read a confirmed price and prevent competing writers from changing the row during a dependent step:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_READ
);
~~~

On PostgreSQL, an equivalent SQL form for certain mappings/dialects might be:

~~~sql
SELECT id, sku, available_quantity, version
FROM inventory_item
WHERE id = 42
FOR SHARE;
~~~

**General semantics:** requests a read lock to protect the row per DB capabilities. In systems with shared/exclusive row locks:

| Two transactions on same row | Typical outcome |
|---|---|
| READ lock and READ lock | Can hold shared locks concurrently if DB supports it. |
| READ lock and WRITE lock | Usually conflict; one waits/fails. |
| WRITE lock and WRITE lock | Usually conflict; one waits/fails. |

This table is a conceptual model. PostgreSQL has multiple row-lock levels (`FOR KEY SHARE`, `FOR SHARE`, `FOR NO KEY UPDATE`, `FOR UPDATE`), and MySQL/Oracle/SQL Server have their own locking systems. Hibernate dialects may use a different lock strength, especially if the DB does not support shared locks the way JPA anticipates.

### When should READ be used?

When multiple readers must read with appropriate protection without grabbing an exclusive lock, provided the DB truly supports shared locks. However, if the operation **is going to update the row**, consider `PESSIMISTIC_WRITE` upfront to avoid lock upgrades and potential deadlocks when two readers simultaneously attempt to upgrade to writers.

## 12. PESSIMISTIC_WRITE: locking before check-then-update

`PESSIMISTIC_WRITE` is commonly used when a service must ensure an update decision relies on a locked row:

~~~java
@Transactional
public void withdraw(long accountId, BigDecimal amount) {
    Account account = entityManager.find(
        Account.class,
        accountId,
        LockModeType.PESSIMISTIC_WRITE
    );
    account.withdraw(amount);
}
~~~

This example assumes `Account.withdraw()` validates non-negative balance, valid amount, and domain invariants. Hibernate can acquire the row lock, load balance, and dirty-check the update on flush. This protects against certain races among **transactions following the same protocol**.

### WRITE lock does not mean system-wide read lock

In MVCC databases like PostgreSQL, another transaction can still run `SELECT balance FROM account WHERE id=?` and see the previously committed version, even while A holds a `FOR UPDATE` row lock. If the UI displays an older balance for a few dozen milliseconds, that can be normal isolation behavior. To prevent transactional decisions from using stale data, **write-deciding operations** must follow the appropriate protocol — not try to block every reader with row locks.

### Which rows does a WRITE lock protect?

If withdrawal also depends on other aggregate rows (daily limit, transaction sum, ledger...), locking only the Account row may be insufficient. Multi-row invariants may need atomic SQL, a summary row, unique/check constraints, serializable isolation, or locking a suitable "serialization point."

## 13. PESSIMISTIC_FORCE_INCREMENT and `@Version`

`PESSIMISTIC_FORCE_INCREMENT` combines a pessimistic lock request with **forcing a version increment** on entities having `@Version`:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
~~~

Example:

~~~java
@Version
private long version;
~~~

If the application wants to signal a logical change on an aggregate root without actually editing a root field, the version increment causes optimistic transactions using the old version to detect a conflict. The provider can emit version-increment SQL appropriate to the generator/DB.

### How does it differ from PESSIMISTIC_WRITE?

`PESSIMISTIC_WRITE` protects the row from conflicting locks/writes in the transaction, but **does not necessarily increment `version` on every call** if the entity is not dirty. `PESSIMISTIC_FORCE_INCREMENT` additionally requests incrementing the version of a versioned entity.

### Notes

- This mode is primarily for versioned entities; do not use it expecting portable version increments on an unversioned entity.
- Version update execution timing may depend on Hibernate version and flush/lock semantics; observe the actual SQL.
- Force increment can generate extra writes, contention, and optimistic conflicts in other transactions; do not use it after every query just thinking "incrementing version more often is safer."
- For a multi-table invariant, incrementing the root version only helps if all relevant writers follow the corresponding versioning protocol.

## 14. Optimistic vs. pessimistic locking: choose by contention

| Criterion | Optimistic locking | Pessimistic locking |
|---|---|---|
| Typical mechanism | `@Version`, comparing version at UPDATE/flush or requesting optimistic lock. | Requesting DB row locks before/during read or processing. |
| When conflict is detected | Usually at flush/commit on version mismatch. | Usually when attempting to acquire lock or when held by another transaction. |
| Blocking other transactions | Usually does not hold row locks from load time to block writers. | May wait, time out, deadlock, or fail fast. |
| Best suited for | Low contention, mostly independent ops, retries acceptable. | Higher contention on hot rows, check-then-act needing serialization. |
| Cost | Version checks and retries on conflict. | Lock waits, lower concurrency, higher deadlock risk. |
| Full invariant protection | Not automatic; depends on rows/version protocol. | Not automatic; only suitably locked rows/ranges. |

Optimistic example:

~~~java
@Version
private long version;
~~~

SQL update may be:

~~~sql
UPDATE inventory_item
SET available_quantity = ?, version = ?
WHERE id = ? AND version = ?;
~~~

Two transactions both load version 0; the winning transaction updates to version 1; the other is rejected when trying to update version 0. This **detects** conflicts rather than waiting on a lock at read time.

### Can both be combined?

Yes. A versioned entity can still be loaded with `PESSIMISTIC_WRITE`. Pessimistic locking coordinates transactions following the row-lock protocol; versioning helps detect stale updates on other paths. Having both does not magically eliminate all races; proper data design and domain invariants are still required.

### For long transactions, is pessimistic always better?

No. Long transactions keep locks held longer, increasing wait times/deadlocks and lowering throughput. For UI flows where users spend several minutes filling out forms, you usually should not hold row locks while typing; optimistic versioning at save time is typically better.

## 15. An active transaction is mandatory for pessimistic locks to work

JPA `PESSIMISTIC_*` locks require an active transaction for lock operations. Calling `find(..., PESSIMISTIC_WRITE)` or `query.setLockMode(...)` outside a transaction can make the provider throw `TransactionRequiredException` or an equivalent exception.

~~~java
// Missing transaction:
InventoryItem item = entityManager.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE
);
// May throw TransactionRequiredException.
~~~

Lock scope is normally the database transaction, so avoid:

~~~text
BEGIN
  SELECT ... FOR UPDATE   -- lock acquired
  call external HTTP API
  sleep / wait for user
  process large file
  send slow email
  UPDATE
COMMIT                    -- lock finally released
~~~

Because non-DB I/O stretches the transaction, locked rows block many other requests. A good design splits the workflow:

1. Prepare data/validation that does not require DB locks outside the transaction.
2. Open a **short** transaction.
3. Acquire row locks when needed.
4. Read/check mutable data and write required mutations.
5. Commit/roll back early.
6. Execute external notifications post-commit via a reliable mechanism like an outbox if required by business rules.

### Flush does not release locks

~~~java
entityManager.flush();
// Transaction is still open; locks usually remain held.
~~~

Do not use `flush()` in place of `commit()` to let other transactions proceed. To release locks, you must end the transaction per DB semantics. `clear()` does not release database locks either; it only detaches managed objects in Java.

## 16. Timeouts: never wait on locks forever

When another transaction holds a row lock, `find()`/query calls can block. A service with a clear SLA must define how to handle exceeding wait limits.

JPA supports a standard query hint:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE,
    java.util.Map.of(
        "jakarta.persistence.lock.timeout", 1_000
    )
);
~~~

The value `1_000` is a **millisecond hint** requesting roughly a 1-second lock wait limit. It can be set on a query:

~~~java
InventoryItem item = entityManager.createQuery(
    "select i from InventoryItem i where i.id = :id",
    InventoryItem.class
)
.setParameter("id", 42L)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.setHint("jakarta.persistence.lock.timeout", 1_000)
.getSingleResult();
~~~

**Important:** This is a *hint*, not a guarantee that every provider/dialect will enforce exactly 1,000 ms. Some databases apply timeouts at the transaction/session level, some lack portable `FOR UPDATE WAIT n`, and Hibernate may ignore or map the hint according to dialect capabilities. Verify the actual SQL, exceptions, and timings on your DBMS.

### Query timeout differs from lock timeout

| Hint/parameter | Target |
|---|---|
| `jakarta.persistence.lock.timeout` | Desired wait time to acquire a pessimistic lock. |
| `jakarta.persistence.query.timeout` | Desired total query execution time, not just lock waits. |
| Spring `@Transactional(timeout = ...)` | Transaction limit enforced by the transaction manager, usually in seconds; not synonymous with `FOR UPDATE NOWAIT`. |
| DB statement/lock timeout | Database-native controls; enforced per corresponding SQL/session/transaction scope. |

They can interact, so do not substitute one name for another arbitrarily.

## 17. NOWAIT and SKIP LOCKED

Beyond default lock waiting, many databases support two special behaviors:

**NOWAIT:** If the lock cannot be acquired immediately, fail instead of waiting.

~~~sql
-- PostgreSQL illustration:
SELECT *
FROM inventory_item
WHERE id = 42
FOR UPDATE NOWAIT;
~~~

**SKIP LOCKED:** Skip rows currently holding conflicting locks from other transactions; commonly used so multiple workers pick unclaimed work.

~~~sql
-- PostgreSQL illustration:
SELECT id, status
FROM job_queue
WHERE status = 'READY'
ORDER BY id
FOR UPDATE SKIP LOCKED
LIMIT 10;
~~~

### Differences

| Behavior | When row has conflicting lock | Suitable for |
|---|---|---|
| Wait (typical default) | Waits until acquired or timeout/deadlock | Must process the exact specified row. |
| NOWAIT | Fails immediately | Low-latency requests where app returns "busy" or retries later. |
| SKIP LOCKED | Excludes locked rows from result set | Worker queues, picking other available work. |

**Do not use SKIP LOCKED for business data where "row not returned" would be mistaken for "row does not exist."** Being skipped due to a lock is not the same as a row missing from the DB. A `SKIP LOCKED` query intentionally returns a **partially inconsistent view** of all rows matching the predicate at that moment; that is an accepted trade-off in work-distribution workloads.

### How well does the Hibernate API support them?

Hibernate provides lock options and timeout constants for `NOWAIT`/`SKIP_LOCKED` on supported versions/dialects. They are not completely portable as standalone JPA `LockModeType` values; native SQL or provider-specific hints/options may be needed. Exact calls change across Hibernate releases, so only use them on your verified project version with integration tests on the real DB.

## 18. Handling lock acquisition failures

Failing to acquire a lock due to timeout, deadlock, or serialization conflict is a **normal outcome in concurrent systems**, not necessarily a Hibernate logic bug.

In JPA, two exception types to know:

| Exception | Primary standard semantics |
|---|---|
| `LockTimeoutException` | Lock could not be granted and only the statement rolled back (per provider/DB reporting capabilities); transaction is not necessarily marked rollback-only. |
| `PessimisticLockException` | Lock failure caused the transaction to roll back or be marked rollback-only per JPA semantics. |

In practice, you also encounter:

- `PersistenceException`/Hibernate exceptions wrapping DB `SQLException`s.
- Deadlock victims, serialization failures, or lock wait timeouts with specific SQLSTATE/error codes.
- Spring `DataAccessException`s translated from persistence exceptions, such as lock-acquisition/optimistic-locking exceptions.

Do not write code catching only one exact exception and claim all lock conflicts are handled. Inspect SQLSTATE, transaction manager rollback status, and dialect to classify retryable vs. non-retryable failures.

### After an error, can you call clear and continue?

No. `entityManager.clear()` only detaches managed entities; it **does not release a database transaction already marked rollback-only** and does not fix row conflicts. After serious SQL/flush errors, you normally must roll back, end the unit of work, and retry in a fresh transaction/context.

### Bounded retries

With NOWAIT/lock timeout/deadlock, the application can perform bounded retries:

~~~text
attempt #1 -> lock timeout
  roll back transaction
  backoff + jitter
attempt #2 -> retry full business logic in new transaction
  acquire lock
  check new state
  update
  commit
~~~

**Do not retry blindly** if the operation has external side effects (sending email, calling a payment provider, publishing events) without idempotency/outbox. Full-transaction retries must **re-read data** because state may have changed between attempts.

## 19. Deadlocks: when multiple transactions lock rows in different orders

Suppose transferring money between two accounts:

~~~text
Transaction A                       Transaction B
------------------------------      ------------------------------
LOCK account #1                    LOCK account #2
LOCK account #2 (waits on B)       LOCK account #1 (waits on A)
           \                       /
            +---- DEADLOCK -------+
~~~

Databases typically have deadlock detection and pick a victim transaction to roll back, though detection speed and exceptions vary by DBMS.

### Consistent lock ordering

When locking multiple entities, a simple approach is locking in identifier order:

~~~java
long firstId = Math.min(fromAccountId, toAccountId);
long secondId = Math.max(fromAccountId, toAccountId);

Account first = entityManager.find(
    Account.class, firstId, LockModeType.PESSIMISTIC_WRITE
);

Account second = entityManager.find(
    Account.class, secondId, LockModeType.PESSIMISTIC_WRITE
);
~~~

After locking, the code uses `fromAccountId`/`toAccountId` to identify debit/credit sides and execute the domain operation. The snippet must also handle equal IDs, missing accounts, and amount validation before transferring.

**Consistent lock ordering** reduces the chance of two transactions forming a wait cycle, though it does not eliminate all deadlocks if other tables/rows/triggers/unique indexes/foreign-key checks are involved.

### Do not blindly trust `ORDER BY` to lock in exact desired order

A query `WHERE id IN (...) ORDER BY id FOR UPDATE` can be executed by the database optimizer using its own plan, especially with joins/CTEs/limits. When deterministic lock order is critical for a very small set, fetching sorted IDs sequentially in the application is clearer. For large sets, measure concurrency and design SQL/DB-specific locking carefully.

## 20. You cannot lock a row that does not exist yet

A common misconception:

~~~java
List<Coupon> coupons = entityManager.createQuery(
    "select c from Coupon c where c.code = :code",
    Coupon.class
)
.setParameter("code", "PROMO-NEW")
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
~~~

If no coupon has that code, the query can return an empty list. **There is no row to lock** under standard row locking.

Then two transactions can both decide "no coupon yet, so create one":

~~~text
T1: SELECT FOR UPDATE WHERE code='PROMO-NEW' -> empty
T2: SELECT FOR UPDATE WHERE code='PROMO-NEW' -> empty
T1: INSERT coupon('PROMO-NEW')
T2: INSERT coupon('PROMO-NEW')
~~~

Mandatory solutions typically include a **UNIQUE constraint on code**, handling conflicts at insert/commit, or using a serialization row/range/isolation strategy appropriate to the business rule. Some DBs/isolation levels use gap/next-key locks in certain queries, but that is **not a portable guarantee of JPA `PESSIMISTIC_WRITE`**.

### Protecting set-based invariants

If the rule is "a person may hold at most 3 active tickets," locking one existing ticket will not protect `count(tickets) < 3` from another transaction inserting a new ticket. You need:

- Lock an owner/aggregate row as a serialization point and require all writers to use it.
- A unique/partial unique constraint or a quota table with atomic conditional updates.
- Serializable isolation with retries where appropriate.
- Another DB-enforced invariant mechanism.

**Row locks protect already-locked rows**, not automatically all predicates, gaps, or dataset counts.

## 21. Lock scope when queries use JOINs

HQL query:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select o
    from PurchaseOrder o
    join o.customer c
    where c.id = :customerId
    """,
    PurchaseOrder.class
)
.setParameter("customerId", customerId)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
~~~

In SQL, Hibernate may join `purchase_order -> customer` and attach a corresponding lock clause. However, **which rows are actually locked** depends on dialect, join semantics, aliases/lock scope, and database SQL.

Do not assume:

- Only root entity `PurchaseOrder` is locked and no joined table is locked.
- Every `Customer` and every child collection is guaranteed to be locked too.
- The Java object graph matches the exact set of DB-locked rows.

Specifically, PostgreSQL restricts `FOR UPDATE` on the nullable side of outer joins in certain structures; Hibernate may alter the SQL or use **follow-on locking**.

### Filtering joins differ from join fetch

`join o.customer c` filters by Customer, whereas `join fetch o.lines` requests loading a collection. If a collection fetch join multiplies SQL rows, combining it with locking can become very expensive or require auxiliary SQL depending on dialect. Do not add `join fetch` to a locking query just to "avoid lazy loading"; understand the dataset and locks actually required.

## 22. PessimisticLockScope.NORMAL and EXTENDED

Jakarta Persistence also defines **pessimistic lock scope**, controlling lock extent in appropriate mappings:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.scope",
    jakarta.persistence.PessimisticLockScope.EXTENDED
);

InventoryItem item = entityManager.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
~~~

Two concepts:

- `PessimisticLockScope.NORMAL`: default scope covering the entity and tables belonging directly to it per inheritance/secondary-table mappings.
- `PessimisticLockScope.EXTENDED`: asks the provider to extend lock scope to rows in certain collection/join tables or relationships lacking a separate owner row per JPA semantics. This is **not a recursive lock over all related entities**.

If an entity has `@ElementCollection`, a join table, or a unidirectional `@OneToMany` using a join table, EXTENDED may include tables holding association rows. Actual behavior depends on the JPA provider and DBMS, and may make no difference if the dialect cannot implement it as requested.

**Do not abuse EXTENDED** to protect every business invariant. To lock a specific child entity, lock the child inside a transaction per actual mapping, and verify which DB rows are locked.

## 23. JOINED inheritance and @SecondaryTable

Not every entity maps to a single table. For example, a `Payment` using `JOINED` inheritance has a root table and subtype tables; or an entity has `@SecondaryTable` for extra columns.

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
abstract class Payment {
    @Id
    Long id;
}
~~~

A concrete `CardPayment` may have:

~~~text
payment(id=100)
card_payment(payment_id=100)
~~~

When Hibernate locks `CardPayment#100` with `PESSIMISTIC_WRITE`, developers must understand that SQL may touch **multiple physical tables** of the same entity. Lock scope NORMAL does not simply mean "lock only the root row and ignore subtype tables." How Hibernate builds lock SQL, lock clauses on joined tables, or follow-on locks depends on dialect and mapping.

### Why inspect the SQL?

If one transaction locks only the root table while another write path directly updates the subtype table, the business protocol may not prevent conflicts as expected. Inspect actual locks and ensure all writers go through compatible transactions/mappings, especially when native SQL or other apps touch the schema.

## 24. Pagination with locking queries

For example, a worker wants to pick 10 eligible items:

~~~java
List<InventoryItem> candidates = entityManager.createQuery(
    """
    select i
    from InventoryItem i
    where i.availableQuantity > 0
    order by i.id
    """,
    InventoryItem.class
)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.setMaxResults(10)
.getResultList();
~~~

Depending on dialect, Hibernate may generate SQL with `LIMIT/FETCH FIRST` and `FOR UPDATE`, or fall back to **follow-on locking**: fetching IDs/entities and issuing locks in an extra statement to respect database SQL constraints.

### What is follow-on locking?

One pattern:

~~~text
Main query:
  SELECT ... FROM inventory_item
  WHERE ... ORDER BY ... FETCH FIRST 10 ROWS ONLY

Locking query on results:
  SELECT ... FROM inventory_item
  WHERE id IN (...)
  FOR UPDATE
~~~

This is only an **illustrative shape**. Hibernate may apply different mechanisms by version/dialect, or throw an error if the query shape cannot be locked as requested. Between the main query and the lock query lies a time window; understand isolation semantics/row rechecks if absolute consistency is required.

### Pagination does not guarantee fairness

If all workers run `ORDER BY id LIMIT 10 FOR UPDATE`, low-ID rows can become hotspots. `SKIP LOCKED` lets workers pick other jobs, yet can skip long-locked rows and cause starvation. Design leases/retries/monitoring rather than assuming a paginated query is a complete scheduler.

## 25. Locking queries with aggregates, DISTINCT, and GROUP BY

JPA query:

~~~java
Long count = entityManager.createQuery(
    "select count(i) from InventoryItem i where i.availableQuantity > 0",
    Long.class
).getSingleResult();
~~~

The result is a **scalar**, not a managed entity. You cannot just add `setLockMode(PESSIMISTIC_WRITE)` and expect the database to "lock the COUNT value." Some DBs even forbid `FOR UPDATE` combined with aggregates/`GROUP BY`/`DISTINCT` in certain SQL shapes.

If business logic relies on `COUNT` to decide an insert/update, design a **serialization point, atomic conditional SQL, constraints, or isolation** matching the predicate. Locking a set of entities and then counting via another query does not protect against phantom rows.

### DTO projections are not managed entity locks either

~~~java
List<InventorySummary> summaries = entityManager.createQuery(
    """
    select new com.example.InventorySummary(
        i.id, i.availableQuantity
    )
    from InventoryItem i
    """,
    InventorySummary.class
).getResultList();
~~~

This is a DTO projection (assuming matching constructor), not a list of managed `InventoryItem` entities. If entity locking is required, write an appropriate entity-select query or verified locking native SQL, rather than assuming DTOs acquire pessimistic locks.

## 26. Job queue example with SKIP LOCKED

A classic use case is multiple workers claiming pending jobs:

~~~sql
CREATE TABLE job_queue (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    claimed_at TIMESTAMPTZ
);

CREATE INDEX ix_job_ready
    ON job_queue(status, created_at, id);
~~~

In PostgreSQL:

~~~sql
BEGIN;

SELECT id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- Within the same transaction, mark the selected row:
UPDATE job_queue
SET status = 'CLAIMED',
    claimed_at = CURRENT_TIMESTAMP
WHERE id = :selected_id;

COMMIT;
~~~

Two workers can run the query concurrently without waiting on the exact row locked by another worker; the second worker skips the locked row and receives another row.

### How should claiming and long processing be separated?

Never hold a `FOR UPDATE SKIP LOCKED` transaction open for a 20-minute external job. One pattern:

1. Short transaction: pick an unclaimed row, acquire lock, mark `CLAIMED`/owner/lease expiry, and commit.
2. Perform long work outside the locking transaction.
3. Another transaction: confirm result and transition to `DONE` or `FAILED`, verifying lease/owner/version.

**Recovery requirements:** if a worker crashes after claiming, lease timeouts/retry logic are needed; if the job has side effects, idempotency is needed. `SKIP LOCKED` does not by itself guarantee exactly-once processing, fairness, or automatic recovery of stuck jobs.

### Comparison with inventory reservation

For a specific inventory item, skipping a locked row is usually **not** the right behavior: the user needs to know the state of that exact item. For a queue of interchangeable jobs, skipping a busy row is useful. Choosing NOWAIT/WAIT/SKIP LOCKED must follow business semantics.

## 27. When should pessimistic locking NOT be used?

Pessimistic locking has costs:

- Other transactions may block and hold connections in the pool.
- Response times vary with contention.
- Lock wait timeouts/deadlocks can drive up retries and rollbacks.
- Hot rows become serialization bottlenecks, capping throughput.
- Queries locking many rows drastically reduce concurrency.
- Holding locks across HTTP calls or heavy processing worsens everything.

Workloads where alternatives should be considered:

| Need | Candidate |
|---|---|
| Update a simple counter if stock suffices | Atomic conditional `UPDATE ... WHERE available_quantity >= ?` checking row count. |
| Long UI form edits | Optimistic `@Version`, intentional retry/merge-conflict handling on save. |
| Prevent duplicate email/code | DB unique constraint; handle collisions, not just row locks. |
| Conditional count across multiple rows | Serializable isolation, serialization guard row lock, aggregate counter, or suitable constraint. |
| Distribute jobs across workers | Short claim transaction + `SKIP LOCKED`/lease/idempotency if DB supports it. |
| Catalog/report reads | Usually no pessimistic lock needed; consider read consistency/isolation and caching. |
| Extreme hotspots | Design to reduce contention, partitioned/sharded counters, queueing, or appropriate data model. |

Pessimistic locking is not "highest safety level to apply everywhere." It is a tool with **throughput and latency costs**.

## 28. Isolation level still matters

Even with row locks, **transaction isolation** governs what data a transaction sees:

| Isolation (conceptual description) | Things to note when using row locking |
|---|---|
| `READ COMMITTED` | Each statement generally sees committed state per DB; a transaction resuming after a lock wait may see updated rows. |
| `REPEATABLE READ` | Has DB-specific snapshot/locking semantics; some engines report serialization/concurrent update errors on modified rows. |
| `SERIALIZABLE` | Protects against more anomalies per DB implementation, though it can raise serialization failures needing retries. |

Do not look only at isolation names and assume all DBs behave identically. PostgreSQL, MySQL InnoDB, Oracle, and SQL Server differ in MVCC details, range locks, snapshot isolation, and deadlock behaviors.

### Pessimistic locks do not automatically prevent phantoms

For example, a transaction checks:

~~~sql
SELECT COUNT(*) FROM reservation WHERE resource_id = 10;
~~~

Then locks `Resource#10`, yet **another writer that skips locking the resource row** can still insert a new reservation. Achieving serializable business decisions requires all writers to follow a shared protocol, or using appropriate DB constraints/isolation/atomic updates.

## 29. Comparing SQL across databases

| DB engine | Typical mechanisms | Notes |
|---|---|---|
| PostgreSQL | `SELECT ... FOR UPDATE`; `FOR SHARE`; `NOWAIT`; `SKIP LOCKED` | Multiple row-lock strengths; MVCC readers are usually not blocked by writer row locks. |
| MySQL (InnoDB) | `SELECT ... FOR UPDATE`; shared-lock syntax by version; NOWAIT/SKIP LOCKED on supported versions | Isolation/index/range scans can create next-key/gap locks; autocommit/transaction scope is critical. |
| Oracle | `SELECT ... FOR UPDATE`; NOWAIT/WAIT/SKIP LOCKED with specific syntax and limits | Does not share identical shared-row-lock syntax/semantics with PostgreSQL in all cases. |
| SQL Server | Lock hints like `UPDLOCK`, `HOLDLOCK`, `ROWLOCK`, or equivalents | Does not use PostgreSQL's `FOR UPDATE` as portable syntax; isolation and row-versioning configuration affect behavior. |

Syntax and capabilities vary by version/edition. Hibernate dialects translate `LockModeType` into supported mechanisms, potentially using follow-on locking, yet **cannot turn a DB lacking requested semantics into an identical clone of another DB**.

### Watch out for MySQL autocommit

A raw `SELECT ... FOR UPDATE` outside a properly held transaction may offer no real protection because the statement finishes and releases the lock immediately under autocommit mode. In JPA, requiring transactions for pessimistic locks helps prevent this misuse; when writing native SQL/JDBC, check connection autocommit and transaction boundaries.

## 30. EntityManager cache and stale data

Suppose `InventoryItem#42` became managed before code requested a lock:

~~~java
InventoryItem item = entityManager.find(
    InventoryItem.class, 42L
);
// State is now stored in the persistence context.
~~~

If another transaction updates the DB and commits, and the current context keeps using the old object, calling `lock(item, PESSIMISTIC_WRITE)` must not be assumed to **guarantee Java fields were refreshed the way `refresh()` does** across all provider paths.

Reason: the persistence context has an **identity map and loaded-state metadata**. Hibernate generally preserves the managed instance for that ID rather than overwriting all fields merely because a new SQL query ran. Determine:

- Was the entity already loaded earlier?
- Could another transaction have changed the row since then?
- Do you need to see the latest state under current isolation?
- Should you lock on the initial load, or refresh with a lock?

In a check-then-update workflow, the clearest pattern remains **loading with a lock at the start of the decision step** inside a short transaction, avoiding stale objects carried from earlier steps.

### Does second-level cache protect concurrency?

It does not replace row locks. Second-level caches have their own concurrency strategies, yet do not protect check-then-act logic across multiple writers/database clients. When a DB lock is needed, request an appropriate lock and keep proper transaction boundaries; loading from cache/identity map does not prove a DB lock is held.

## 31. Locks and transaction propagation in Spring

Example:

~~~java
@Transactional
public void reserve(long itemId) {
    InventoryItem item = entityManager.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );
    item.reserve(1);
}
~~~

If this method is called from an outer transaction under default `REQUIRED` propagation, it normally **joins the outer transaction**, so the lock may remain held much longer than the inner method's runtime.

~~~java
@Transactional
public void placeOrder(long itemId) {
    inventoryService.reserve(itemId);
    callSlowExternalApi(); // lock may stay held until placeOrder commits!
}
~~~

Do not automatically add `REQUIRES_NEW` to shorten lock duration without understanding business atomicity: committing a reservation in an inner transaction and then failing the external API can leave stock deducted. Consider state machines, outbox/sagas, idempotency, or restructured transaction boundaries to meet system goals.

### Self-invocation

With Spring proxy-based transaction management, calling a `@Transactional` method from another method **in the same instance** via `this.method()` can bypass the transaction proxy. If `PESSIMISTIC_WRITE` runs without an active transaction as intended, it can fail. Verify transaction configuration and actual call paths rather than assuming annotations always open transactions in every situation.

## 32. Observing SQL, lock waits, and deadlocks

In Spring Boot + Hibernate 6 test environments:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
hibernate.generate_statistics=true
~~~

What to inspect:

- Does actual SQL contain `FOR UPDATE`, `FOR SHARE`, lock hints, or follow-on `SELECT`s?
- Is the lock requested **before** business code checks state?
- Where do transactions begin/end? Is there slow I/O while holding locks?
- What are lock wait durations, deadlock counts, timeouts, and transaction rollbacks?
- How many rows does the query lock (is the actual lock set broader than the business result)?
- With NOWAIT/SKIP LOCKED, does the dialect generate supported syntax?
- After an exception, is the transaction still valid or must it roll back?

Bind value logs can expose sensitive information; only enable TRACE in suitable environments. Hibernate statistics do not always reveal wait graphs/row lock owners; pair them with **database monitoring**, such as PostgreSQL `pg_stat_activity` and `pg_locks` or DBMS equivalents.

### PostgreSQL: observing waits during testing

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE datname = current_database();
~~~

This is an overview monitoring query; permissions and visibility depend on role/version. Do not run intrusive queries or collect full SQL containing sensitive data in production without authorization.

## 33. Hands-on A: two transactions locking the same row

Open **two independent sessions/transactions** on the same database; never share a Hibernate `Session` across threads.

**Transaction A:**

~~~sql
BEGIN;
SELECT * FROM inventory_item WHERE id = 42 FOR UPDATE;
-- Keep transaction open a few seconds to observe (test DB only).
UPDATE inventory_item
SET available_quantity = 0
WHERE id = 42;
COMMIT;
~~~

**Transaction B (started after A acquires lock, before A commits):**

~~~sql
BEGIN;
SELECT * FROM inventory_item WHERE id = 42 FOR UPDATE;
-- Usually waits for A to finish, or fails if timeout/NOWAIT is set.
ROLLBACK;
~~~

Observe B's wait time, DB monitoring, and the state B sees after continuing. Repeat with B running a plain `SELECT` under PostgreSQL MVCC to observe that readers are typically not blocked like writers; note the isolation level.

### Verifying in a JPA application

In services A and B, invoke:

~~~java
entityManager.find(
    InventoryItem.class, 42L,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Never share one `EntityManager` across two threads to simulate concurrent transactions: `EntityManager`/`Session` is not thread-safe. Each worker must have its own transaction/context properly created by the transaction manager.

## 34. Hands-on B: NOWAIT and lock timeout

Keep row `42` locked by A. In B:

~~~sql
BEGIN;
SELECT * FROM inventory_item
WHERE id = 42
FOR UPDATE NOWAIT;
-- PostgreSQL returns an error because the lock cannot be acquired immediately.
ROLLBACK;
~~~

Compare with:

~~~java
entityManager.find(
    InventoryItem.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 500)
);
~~~

Verify whether the timeout hint is supported by the dialect and enforced as expected. Do not guess that all cases throw the exact same exception class; record SQLSTATE and transaction state.

## 35. Hands-on C: concurrent READ locks then upgrading to WRITE

On a DB supporting shared row locks:

~~~text
T1: PESSIMISTIC_READ item/42
T2: PESSIMISTIC_READ item/42
T1: requests PESSIMISTIC_WRITE item/42
T2: requests PESSIMISTIC_WRITE item/42
~~~

Both transactions can form an upgrade conflict/deadlock depending on DB lock compatibility. Observe DB behavior and explain why **if you know you will modify the row**, it is usually better to take `PESSIMISTIC_WRITE` upfront instead of both acquiring shared locks and fighting to upgrade.

Never run experiments against hot production tables; use a test DB with explicit transaction timeouts so locks are not held indefinitely.

## 36. Hands-on D: locking and checking stock in a service

Suppose item#42 has `1` remaining; run two independent requests calling:

~~~java
@Transactional
public boolean tryReserve(long itemId) {
    InventoryItem item = entityManager.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );
    if (item == null) return false;
    if (item.getAvailableQuantity() < 1) return false;

    item.reserve(1);
    return true;
}
~~~

Note the method returns `true` before the transaction interceptor commits. If commit subsequently fails, the service caller must receive a failure (exception) and not report permanent success to the client. In real API designs, ensure business completion is confirmed only after the transaction commits successfully.

Expected behavior when both transactions use proper protocol and isolation: only one request succeeds in deducting stock; the other sees insufficient stock or handles a concurrency error. Check the DB constraint `available_quantity >= 0` and created reservation row counts, not just Java return messages.

## 37. Hands-on E: deadlock from reverse lock ordering

Create two account rows `1` and `2`, two transactions:

~~~text
T1:
  lock account 1
  lock account 2

T2:
  lock account 2
  lock account 1
~~~

Observe the DB's deadlock detector/timeout. Then fix both code paths to always lock in `min(id)` then `max(id)` order. Repeat and observe deadlock likelihood drop. Note that this **does not eliminate** deadlocks involving other tables/locks, yet is a key design safeguard.

## 38. Hands-on F: predicate matching zero rows

Create a `coupon(code UNIQUE)` table and open two transactions:

~~~sql
BEGIN;
SELECT * FROM coupon
WHERE code = 'NEW-2026'
FOR UPDATE;
-- returns 0 rows if the code does not exist yet
~~~

In another transaction, do the same. Then both try to insert the same code. Observe the unique constraint resolving the contention: an empty row-lock query does not protect code non-existence. This experiment shows why locking queries do not replace **unique DB constraints**.

## 39. Common errors and fixes

| Symptom | Common cause | Resolution |
|---|---|---|
| `TransactionRequiredException` on lock | Calling pessimistic lock outside an active transaction. | Set proper transaction boundaries, check Spring proxy/self-invocation. |
| Locking query waits too long | Hot row, long lock-holding transaction, external I/O in transaction. | Shorten transactions, inspect waits, apply timeout/NOWAIT properly. |
| Frequent deadlocks | Locking multiple rows in differing orders or trigger/FK/index locks. | Consistent lock order, narrower scope, bounded retries. |
| PESSIMISTIC_READ blocks other readers too | Dialect falls back to stronger lock or DB lock semantics differ from expectation. | Check SQL/DB docs; never assume READ is always shared. |
| `SKIP LOCKED` returns missing rows | Locked rows skipped by design. | Only use for use cases tolerating skips; avoid for complete reads. |
| Locked one row yet still oversold | Invariant depends on other rows or writers bypass protocol. | Guard serialization row, atomic conditional SQL, constraints/isolation. |
| `lock()` on detached throws error | `EntityManager.lock` requires a managed entity. | Load managed entity in transaction before locking. |
| Row loaded earlier, locked later, stale state | Identity map holds managed snapshot; lock is not refresh. | Load with lock upfront or explicitly refresh+lock. |
| After `flush()`, other requests still wait | Lock is held until commit/rollback. | End transaction early; never treat flush as unlock. |
| Calling `clear()` thinking lock was released | Clear only detaches managed objects. | Commit/roll back DB transaction. |
| JOIN lock query locks too many rows | Wide row set/joins, lock scope/follow-on locking. | Narrow query, lock only target rows, inspect SQL/plan. |
| `PESSIMISTIC_FORCE_INCREMENT` bumps version | Expected force increment semantics. | Use only when actually needing to invalidate optimistic readers/writers. |
| Timeout hint ignored | Dialect/provider lacks exact support. | Verify DB-specific behavior or configure DB timeouts directly. |
| Lock mode fails on DTO/aggregate query | Query does not return managed entities or SQL shape is non-lockable. | Entity-select query or native SQL/alternative invariant model. |
| Caught lock exception, cleared, and retried in same tx | Transaction already rollback-only/aborted. | Roll back and retry in a new transaction/context. |

### Two rules to avoid subtle bugs

**Rule one:** Business decisions must happen **after protecting underlying data**, never reading stale values first and then "locking to legitimize" a decision already made.

**Rule two:** Locks protect **the rows/ranges the DB actually locks and writers that follow the protocol**. They do not automatically protect all business rules, Java objects, or systems outside the database.

## 40. Decision checklist for using pessimistic locking

Before adding `PESSIMISTIC_WRITE` to a repository, answer:

1. **Which invariant are you protecting?** Inventory count, balance, job state, quota, or uniqueness?
2. **Which rows does the invariant depend on?** Is one row enough to serialize the decision or are multiple rows/ranges involved?
3. **Do other writers follow the same protocol?** Are there native SQL, batch jobs, or other apps writing directly?
4. **Would a simpler atomic conditional UPDATE or unique constraint work?**
5. **Is the transaction short with clean boundaries?** Are external APIs/sleeps/user waits occurring while holding locks?
6. **Which lock mode is right?** READ if shared protection is needed and DB supports it; WRITE for check-then-update; FORCE_INCREMENT for explicit version signaling.
7. **If the lock cannot be acquired, what should the app do?** Wait, fail fast, bounded retry, or pick other work?
8. **Does the query have JOINs/fetch/pagination/aggregates?** Do lock targets and SQL match expectations?
9. **Do DB isolation/dialect differ from localhost assumptions?**
10. **Are there integration tests with two real transactions?** A unit test mocking repositories does not prove DB locking works.

### Quick selection guide

| Scenario | Suggestion |
|---|---|
| Ordering a specific inventory item under multiple competing writers | `find(..., PESSIMISTIC_WRITE)` in a short transaction or atomic conditional update. |
| Browsing product catalog | Usually no pessimistic lock; use appropriate read-only/projections. |
| Long form editing before saving | Optimistic `@Version` usually fits better than holding locks while user types. |
| Picking any READY job among multiple workers | Short claim transaction + `SKIP LOCKED` and lease/idempotency if DB supports it. |
| Querying multiple accounts to transfer funds | Lock accounts in consistent ID order; validate whole transaction. |
| Must fail immediately if row is locked | NOWAIT or dialect-appropriate lock timeout, intentional retry/fallback. |
| Prevent two transactions creating the same nonexistent code | Unique constraint/atomic insert conflict handling, not empty `SELECT FOR UPDATE`. |
| Child aggregate edit must intentionally bump root version | Consider `PESSIMISTIC_FORCE_INCREMENT` on versioned root and ensure writers share protocol. |

## 41. End-of-lesson mental model

~~~mermaid
flowchart TD
    A["Need to handle data subject to concurrent edits"] --> B{"Need to block other writers right at read time?"}
    B -- "No, conflicts/retries acceptable" --> C["Optimistic @Version or atomic SQL"]
    B -- "Yes" --> D["Open short transaction"]
    D --> E{"Entity ID known?"}
    E -- "Yes" --> F["find(Entity, id, PESSIMISTIC_WRITE)"]
    E -- "No" --> G["JPQL entity query + setLockMode"]
    F --> H["Database grants row lock or waits/fails"]
    G --> H
    H --> I{"Lock acquired?"}
    I -- "No" --> J["Rollback / timeout policy / bounded retry"]
    I -- "Yes" --> K["Read and re-verify state/invariants"]
    K --> L["Modify managed entity"]
    L --> M["Flush as needed, commit to persist and release lock"]
    M --> N["Monitor latency, waits, deadlocks"]
~~~

**Pessimistic locking when loading or querying entities** instructs Hibernate to send the database a read operation with lock semantics, typically via `find(..., LockModeType.PESSIMISTIC_WRITE)`, `entityManager.lock()`, or JPQL `setLockMode()`. Locking coordinates contending transactions on relevant data rows, yet **is only as effective as the transaction, SQL, and DBMS execution**.

A solid design starts from **business invariants**, selects rows to protect, keeps transactions short, applies the right lock mode, and defines wait/timeout/deadlock behavior. Never treat `PESSIMISTIC_WRITE` as an annotation that "enables system-wide safety," never confuse `flush()` with unlock/commit, and never expect a row-locking query to guard nonexistent future rows. When you know exactly **when locks are acquired, which rows are locked, when locks are released, and how conflicts are handled**, Hibernate pessimistic locking becomes a reliable tool for building highly consistent concurrent operations.
