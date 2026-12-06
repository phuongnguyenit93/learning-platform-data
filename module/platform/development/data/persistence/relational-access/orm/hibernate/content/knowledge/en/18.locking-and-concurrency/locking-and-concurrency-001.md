# Lost Updates, Stale Reads, and Race Conditions

When multiple requests access a database concurrently, running each request inside a transaction **does not by itself guarantee data correctness**. Two transactions can read the same value and then both write back based on the stale value; an `EntityManager` can continue returning a previously loaded entity even though another transaction just committed; or two requests can both check "record does not exist yet" and then both create a new record.

These are common manifestations of **concurrency anomalies** in Hibernate/Jakarta Persistence:

- **Lost update:** one write result is overwritten by another.
- **Stale read:** a decision is made from state that no longer reflects the latest data or the valid version required.
- **Race condition:** the outcome depends on the interleaved ordering of operations across multiple transactions/threads, especially in *check-then-act* (TOCTOU) sequences.

Hibernate provides `@Version`, optimistic/pessimistic locking, the persistence context, and flush/refresh/lock APIs. The database provides isolation, row locks, constraints, atomic SQL, and concurrency control mechanisms. **No single tool fixes every contention scenario.** You need to know the business invariants, the contended rows, the transaction boundaries, and the actual write paths.

This lesson uses an inventory example (`InventoryItem`) and booking/unique-name reservation examples to clearly explain the mechanisms, solutions, and how to test them.

## 1. Foundational scenario: two requests decrementing stock concurrently

Suppose product `SKU-A` has **10 available units**. Two customers concurrently request to purchase 1 unit.

Seemingly reasonable logic:

```java
InventoryItem item = em.find(InventoryItem.class, id);

if (item.getAvailable() < 1) {
    throw new OutOfStockException();
}

item.reserve(1);
```

If executed sequentially:

```text
Initial: 10
Request A reads 10, subtracts 1, writes 9
Request B reads 9,  subtracts 1, writes 8

Correct result: 8
```

But when two transactions both read before either commits:

```text
Time             Transaction A                 Transaction B
-----------      ---------------------------   ---------------------------
T0               SELECT available → 10         -
T1               -                             SELECT available → 10
T2               Compute 10 - 1 = 9            -
T3               -                             Compute 10 - 1 = 9
T4               UPDATE available = 9          -
T5               COMMIT                        -
T6               -                             UPDATE available = 9
T7               -                             COMMIT

Wrong result: 9, even though two purchase requests succeeded.
```

This is a **lost update**: both operations believed they deducted stock, yet one deduction was overwritten. According to the business rule, the correct data must be **8**, not 9.

**Database note:** the execution schedule above describes a case that can happen, typically under `READ COMMITTED` with read–modify–write lacking a version check. Under another isolation level or DBMS, the second transaction might be blocked or fail with a serialization/concurrent update error instead of committing successfully. Do not assume every database always allows this schedule.

## 2. Read, compute, write: why a single transaction is not enough?

In Hibernate, the processing flow typically goes through three phases:

```text
READ
  em.find(InventoryItem.class, id)
       ↓
Persistence Context holds managed entity
       ↓
COMPUTE
  item.reserve(quantity)
       ↓
Dirty checking
       ↓
FLUSH / COMMIT
  UPDATE inventory_items SET available = ? WHERE id = ?
```

Without a conflict detection mechanism, the SQL may rely only on the primary key:

```sql
UPDATE inventory_items
SET available = 9
WHERE id = 100;
```

The database may lock the row during UPDATE execution, but **an UPDATE's individual lock does not fix a decision already computed from stale data**. Transaction B can wait for A to finish, and still send `SET available = 9`.

It is important to distinguish:

- **Atomicity:** a transaction either completes or rolls back.
- **Isolation:** how concurrent transactions are allowed to observe/interact with one another.
- **Application preventing lost updates:** requires a version check, appropriate row lock/atomic update, or an isolation level/transaction retry strategy that meets requirements.
- **Business constraints:** non-negative stock, no overselling, no assigning two seats to the same person.

`@Transactional` ensures transaction boundaries according to the framework; it **does not automatically add a `version` condition to every UPDATE** if the entity does not use optimistic versioning, nor does it automatically make an entire check-then-act sequence atomic.

## 3. An illustrative entity with `@Version`

Using the `InventoryItem` entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.Objects;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 60)
    private String sku;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, int available) {
        this.sku = Objects.requireNonNull(sku);
        if (available < 0) {
            throw new IllegalArgumentException("available must be >= 0");
        }
        this.available = available;
    }

    public Long getId() {
        return id;
    }

    public int getAvailable() {
        return available;
    }

    public long getVersion() {
        return version;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }
        if (available < quantity) {
            throw new IllegalStateException("Not enough stock");
        }
        available -= quantity;
    }
}
```

An illustrative schema:

```sql
CREATE TABLE inventory_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_inventory_available CHECK (available >= 0)
);
```

Key points:

1. `available` is the **business state** under contention.
2. `version` is the **version number** managed by Hibernate via `@Version`.
3. `CHECK (available >= 0)` protects the basic invariant at the **database**, even for writes outside Hibernate.
4. `sku UNIQUE` protects the uniqueness of the product code.
5. There is no arbitrary public setter for `version`; the application does not manually increment the version when modifying a managed entity.

The `GENERATED BY DEFAULT AS IDENTITY` syntax suits some DBMSs such as PostgreSQL; other database engines have their own key-generation syntax. The SQL snippets in this lesson are illustrative; always verify the actual dialect/DDL of your system.

### 3.1. How would an entity without version differ?

If you omit the `@Version` field from the mapping and **do not add another mechanism** to detect conflicts, Hibernate typically issues an UPDATE by ID and the object's final state. That is the case where lost updates easily occur across many workloads.

**Do not simultaneously create two entity classes mapped to the same table just to "toggle version on/off" in production.** When experimenting, use two separate test configurations/schemas or a separate sample project; this lesson is comparing the mechanisms conceptually.

## 4. `@Version`: optimistic locking prevents overwriting based on a stale version

With:

```java
@Version
private long version;
```

Hibernate records the entity's version upon loading. Suppose:

```text
inventory_items:
    id        = 100
    available = 10
    version   = 0
```

Both transactions read `version=0`. When A modifies and flushes, the conceptual SQL is:

```sql
UPDATE inventory_items
SET available = 9, version = 1
WHERE id = 100 AND version = 0;
```

A updates **one row** successfully.

B still holds the old snapshot `available=10`, `version=0`, and wants to write `available=9`. Hibernate sends an UPDATE with the old version predicate:

```sql
UPDATE inventory_items
SET available = 9, version = 1
WHERE id = 100 AND version = 0;
```

However, the database now has `version=1`, so **no matching row remains**. Hibernate detects that the update count does not match expectations and reports an optimistic locking conflict.

Timeline:

```text
T0  DB: available=10, version=0

T1  TX A load (10, v0)           TX B load (10, v0)

T2  A.reserve(1) → 9            B.reserve(1) → 9

T3  A flush:
      UPDATE ... WHERE version=0
      1 row updated
      DB: (9, v1)

T4  A COMMIT

T5  B flush/commit:
      UPDATE ... WHERE version=0
      0 rows updated
      Optimistic locking conflict → B rollback

T6  Application handles B:
      starts a new transaction
      loads (9, v1)
      reserve(1) → 8
      UPDATE ... WHERE version=1
      COMMIT succeeds → DB: (8, v2)
```

**Benefit:** prevents B from silently overwriting A's result. B must **handle the conflict**, for example by retrying after re-reading or notifying the user.

### 4.1. When does Hibernate report the error?

It can occur during:

- `em.flush()`;
- automatic flush before a query;
- `tx.commit()`/transaction completion;
- a locking operation that checks the version.

Depending on the API/framework, the error may be `jakarta.persistence.OptimisticLockException`, a Hibernate exception such as `StaleObjectStateException`, or a wrapper from Spring/the transaction manager. **Do not hardcode the assumption that every conflict throws the exact same exception class on the exact same Java line.**

### 4.2. When does version increment?

For an entity that **actually has an update managed by Hibernate**, the version typically increments according to optimistic versioning rules. Simply loading an entity without modifying it usually **does not increment the version**. Force increment operations and certain association changes have their own semantics.

Do not write:

```java
item.version++;
```

instead of `@Version`. The provider must manage the version predicate on write to protect data against conflicts.

## 5. Optimistic locking does not lock the row at read time

The name "optimistic" reflects the assumption that **contention is infrequent**. Transactions are allowed to read and work on data; conflicts are typically only detected **when the version is checked**.

Comparison:

```text
OPTIMISTIC
  A reads v0  ────────────────────────── A writes v1, commits
  B reads v0  ────────────────────────── B writes with v0 → conflict

PESSIMISTIC
  A locks row ─── read/modify ─── commit, release lock
  B requests lock ── wait ───── read new value ─── modify/commit
```

Optimistic locking is suitable when:

- Readers outnumber writers, and write conflicts are relatively rare.
- Transactions are short or data is loaded and edited in separate steps.
- The application has a retry policy or reports conflict errors.
- You do not want to hold database locks while the user is interacting.

However, optimistic locking **does not guarantee that a request always succeeds**. Under heavy contention, continuous retries can increase load and degrade user experience.

### 5.1. Do read-only transactions need a version check?

If you only do:

```java
InventoryItem item = em.find(InventoryItem.class, 100L);
```

and do not modify the entity, `@Version` **does not mean Hibernate automatically verifies by the end of the transaction that the data was not changed**. If a business decision depends on the record *not changing throughout the transaction*, you can request an **explicit optimistic lock**:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    100L,
    jakarta.persistence.LockModeType.OPTIMISTIC
);
```

For a versioned entity, this mode requests a version check according to provider/transaction rules. It is not synonymous with a database lock like `SELECT FOR UPDATE`.

## 6. Important optimistic locking modes

Jakarta Persistence defines the lock modes:

| Mode | Meaning |
| --- | --- |
| `NONE` | No explicit lock requested |
| `OPTIMISTIC` | Checks the entity's version appropriately to detect conflicting changes |
| `OPTIMISTIC_FORCE_INCREMENT` | Checks and **increments the version** even when there are no ordinary field changes |
| `READ` | Historical alias for `OPTIMISTIC`; prefer the explicit name |
| `WRITE` | Historical alias for `OPTIMISTIC_FORCE_INCREMENT` |
| `PESSIMISTIC_READ` | Requests a read/shared protection lock, depending on the database |
| `PESSIMISTIC_WRITE` | Requests a write/exclusive protection lock |
| `PESSIMISTIC_FORCE_INCREMENT` | Write lock while also incrementing the version of a versioned entity |

Example:

```java
InventoryItem item = em.find(InventoryItem.class, 100L);
em.lock(item, LockModeType.OPTIMISTIC);
```

Or when you need to signal that **an aggregate root has changed logically** even without modifying a scalar field on the root:

```java
em.lock(order, LockModeType.OPTIMISTIC_FORCE_INCREMENT);
```

The second scenario can be useful when updating a child/association and wanting the root version to reflect the change and participate in conflict detection. This is an **aggregate design decision**, not a requirement that every collection change always needs a force increment.

**Do not mix up JPA's `LockModeType.READ` alias with internal Hibernate modes that have similar names.** Use `OPTIMISTIC`/`OPTIMISTIC_FORCE_INCREMENT` so the code's intent is clear.

## 7. Stale reads: the persistence context (L1) is a very common cause

Hibernate's `Session`/`EntityManager` uses a **first-level cache (L1)** and an identity map.

```java
InventoryItem first = em.find(InventoryItem.class, 100L);
InventoryItem second = em.find(InventoryItem.class, 100L);

System.out.println(first == second); // Usually true within the same context.
```

Once an entity is managed, a second `find()` call can return the **same Java object**, without necessarily re-executing a SELECT against the database.

This optimizes access and preserves consistent identity within a unit of work, but it also means data can become **stale**.

### 7.1. Two transactions and a context already holding old state

```text
Time        EntityManager A             Database              EntityManager B
---------   -------------------------   -------------------   -----------------------
T0          find Item#100 → 10, v0       10, v0                -
T1          still holds managed instance 10, v0                load 10, v0
T2          -                           9, v1                 modify and COMMIT
T3          find Item#100 again         9, v1                 -
            → still same object 10, v0
```

**A does not read fresh data**, because `find()` prioritizes the managed entity already in the persistence context. From the ORM's perspective, it is not broken: reusing managed state is designed behavior.

A getter:

```java
item.getAvailable();
```

only reads a field in a Java object, not a query for the latest data from the database.

### 7.2. Why are stale reads dangerous?

If A uses the stale `available=10` to:

- allow order creation;
- promise stock availability;
- decide pricing/credit limits;
- check an order's "unpaid" status;
- present final information to a customer;

then the decision may no longer be accurate. **A stale read does not necessarily cause a lost update**, but it can be a precondition leading to a lost update or another rule violation if not re-checked before writing.

## 8. `refresh()`, `clear()`, `detach()`, and transaction scope

If you need to ask Hibernate to reload the state of a managed entity:

```java
InventoryItem item = em.find(InventoryItem.class, 100L);

// Within an appropriate transaction/persistence context:
em.refresh(item);
```

According to Jakarta Persistence, `refresh()` reloads state from the database and can **overwrite unflushed changes** on that entity.

Distinction:

| API | Effect | Note |
| --- | --- | --- |
| `em.find(type, id)` | May return from L1 | Does not guarantee a reload |
| `em.refresh(managed)` | Reloads state from DB | Overwrites unflushed changes |
| `em.clear()` | Detaches all entities from context | Unflushed changes may be lost |
| `em.detach(entity)` | Detaches one entity | Object is no longer automatically dirty-checked |
| `em.close()` | Closes an application-managed context | Loaded objects become detached |
| `em.merge(detached)` | Copies detached state into a managed instance | **Not** a refresh command; risks merging stale state |
| `em.lock(entity, mode)` | Requests lock/version check per mode | SQL and check scope vary by mode |

Example:

```java
InventoryItem item = em.find(InventoryItem.class, 100L);
item.reserve(1);

em.refresh(item); // Can discard the pending unflushed deduction.
```

Do not call `refresh()` out of habit to "ensure fresh data" when there are unsaved changes; you must know whether you want to **keep or discard** the current Java state.

### 8.1. Refresh does not bypass database isolation

If a transaction is running under a snapshot/repeatable-read style isolation mechanism, a new `SELECT` or `refresh()` **does not necessarily see new commits from other transactions** within that same transaction.

Therefore:

```text
refresh()        ≠ always the latest system-wide data
clear() + find() ≠ automatically bypassing every transaction snapshot
```

You need to examine **transaction boundaries, isolation levels, and freshness requirements** before choosing an API.

## 9. Distinguishing stale reads from isolation phenomena

Even though people loosely call it "reading wrong data," there are distinct phenomena:

| Phenomenon | Description | Illustration |
| --- | --- | --- |
| **L1-induced stale read** | EntityManager returns already-managed state without reloading DB | A holds Item v0 even though B committed v1 |
| **Dirty read** | Reading **uncommitted** data from another transaction | A sees a value B is modifying, but B will roll back |
| **Non-repeatable read** | Within one transaction, two SQL reads of the same row see different values | A reads 10, B commits 9, A reads 9 |
| **Phantom read** | With the same query predicate, the result row set changes due to inserts/deletes | Querying available seats returns added/removed rows |
| **Read skew** | Reading rows from inconsistent points in time | Reading balance A before transfer, B after transfer |
| **Lost update** | Two operations both write based on old state, one write result is overwritten | Two requests both compute 10-1 and write 9 |
| **Write skew** | Two transactions update **two different rows** based on a shared invariant | Two doctors both leave on-call duty, each seeing the other still on duty |

**L1-induced stale read** is not the same concept as **database-level non-repeatable read**. A context can retain an old object even when DB isolation allows a new query to see another transaction's commit.

Re-executing a JPQL query may send a new SELECT, but if the returned row corresponds to an entity that is already managed, Hibernate usually **reuses the instance** in the persistence context rather than automatically overwriting every field. To inspect DB data, choose the appropriate reading/mapping/refresh approach.

## 10. Isolation levels are not a blanket promise preventing every race

Database management systems typically support isolation levels named:

- `READ UNCOMMITTED`
- `READ COMMITTED`
- `REPEATABLE READ`
- `SERIALIZABLE`

However, **how MVCC, snapshots, row locks, and concurrent writers are implemented differs across DBMSs**. Level names alone are insufficient to deduce that every anomaly is blocked on every engine.

### 10.1. Reference table

| Isolation | What is typically expected | Limits to verify |
| --- | --- | --- |
| READ UNCOMMITTED | Least restrictive | Some DBMSs still disallow dirty reads due to MVCC implementation |
| READ COMMITTED | Does not read uncommitted data | Read-modify-write without a version check can lose updates; subsequent queries may see a new snapshot |
| REPEATABLE READ | Restricts the same transaction from re-reading changed rows | Engines vary in how they protect concurrent updates; write skew remains a risk in some systems |
| SERIALIZABLE | Behavior equivalent to a valid serial schedule | May have to **retry the entire transaction** when DB reports serialization failure; higher cost/contention |

Do not conclude "setting REPEATABLE READ guarantees lost updates can never happen" or "SERIALIZABLE makes every request succeed automatically." Some databases will **abort one of the two transactions**, requiring the application to retry.

### 10.2. Isolation is a transaction/database property

Hibernate's `@Version` and database isolation **complement each other**:

- `@Version` checks changes to the **same entity row** when Hibernate executes a managed update/delete.
- Isolation controls how **transactions** interact and which execution schedules are accepted.
- DB constraints protect invariants that a single version field cannot cover.
- Business logic decides whether to retry, coalesce requests, reject, or lock immediately.

## 11. "Check-then-create" race conditions (TOCTOU)

Suppose the system requires **at most one account per email**:

```java
if (!accountRepository.existsByEmail(email)) {
    accountRepository.save(new Account(email));
}
```

Two concurrent requests:

```text
T0  Request A: existsByEmail("a@example.org") → false
T1  Request B: existsByEmail("a@example.org") → false
T2  Request A: INSERT account
T3  Request B: INSERT account
```

If the database **lacks `UNIQUE(email)`**, **two duplicate email rows** can appear.

If the database has `UNIQUE(email)`, at least one request may hit a constraint violation. That outcome is **correct for data integrity**; the code must handle it as a legitimate race rather than assuming the initial check guarantees the insert will succeed.

Schema:

```sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(200) NOT NULL,
    CONSTRAINT uq_accounts_email UNIQUE (email)
);
```

Rule:

> **`existsBy...()` before `save()` is not an atomic operation.** A database constraint is the barrier protecting uniqueness; the application check is mainly to improve error messages when there is no contention.

### 11.1. Why doesn't `@Version` solve the new-row creation race?

Both requests are creating **two new entities**, with no existing shared persistent row/version to compare against. Optimistic locking on each new entity does not replace `UNIQUE(email)`.

When you need "create if not exists" under high contention, consider a **database upsert** (`INSERT ... ON CONFLICT`/`MERGE` depending on the DBMS) with confirmed semantics, or use a transaction/lock on a stable resource. Do not assume every upsert behaves identically across all databases.

### 11.2. "Count-then-insert" also races

For example, an event allows at most 20 registrants:

```java
long count = enrollmentRepository.countByEventId(eventId);

if (count < 20) {
    enrollmentRepository.save(new Enrollment(eventId, userId));
}
```

Two requests can both see `count=19`, and both insert, resulting in 21. **A unique constraint on `(event_id, user_id)` only prevents the same user from registering twice**; it does not enforce the total limit of 20.

To uphold a capacity invariant, you need a **counter/row representing the event** that is updated atomically or locked, constraints combined with an appropriate transaction/serialization strategy, or a tested reservation allocation mechanism.

## 12. Atomic conditional UPDATE: handling inventory with a single SQL statement

For the rule "stock must not go negative," you do not necessarily have to do:

```text
SELECT available
→ check in Java
→ UPDATE available = computed value
```

You can use a **conditional update** SQL statement so the database performs the check and decrement as a single operation:

```sql
UPDATE inventory_items
SET available = available - :quantity,
    version = version + 1
WHERE id = :id
  AND available >= :quantity;
```

After executing, read the **updated row count**:

- `1`: stock deducted successfully.
- `0`: row does not exist or current stock does not satisfy the condition; determine how to report the business error.

Two transactions contending on the same row will be handled by the DBMS's update/lock/concurrency mechanism. The predicate is evaluated at update time according to the corresponding semantics; the result is not two reads of 10 in Java blindly writing 9.

### 12.1. Native SQL example via EntityManager

```java
public boolean reserveAtomically(
        EntityManager em,
        long itemId,
        int quantity) {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    int updated = em.createNativeQuery("""
            UPDATE inventory_items
            SET available = available - :quantity,
                version = version + 1
            WHERE id = :id
              AND available >= :quantity
            """)
        .setParameter("quantity", quantity)
        .setParameter("id", itemId)
        .executeUpdate();

    return updated == 1;
}
```

This code must run in an appropriate transaction. The `version` column here uses an integer type like `BIGINT`; SQL increments the version manually so it **does not defeat** Hibernate's version checks in flows using managed entities.

**Warning:** Native/bulk SQL bypasses per-managed-entity dirty checking. If the same `EntityManager` loaded `InventoryItem` earlier, the object in L1 may **become stale** after the UPDATE; avoid mixing two write paths on the same entity in a single transaction, or deliberately `refresh()`/`clear()` after handling pending changes.

### 12.2. Why is manual version increment needed in bulk SQL?

JPQL/native bulk updates **do not automatically increment `@Version` the way Hibernate does when flushing a managed entity**. If a bulk code path modifies `available` without changing version, another transaction holding an already-loaded entity might overwrite it or fail to detect a conflict via the version predicate.

If you use a native conditional update on a table with `@Version`, you must design **consistency across all write paths**. Doing `version = version + 1` here is intentional specifically for integer version types; do not apply it mechanically to timestamps or custom version types.

### 12.3. Affected row count is not the entire business result

`0` can mean:

- The item ID does not exist;
- Less than `quantity` remains;
- A database/system mechanism rejected the update;
- Another predicate added later failed.

If the API needs distinct error messages, you can issue a follow-up query inside the transaction to return a friendly error, but **do not use that follow-up query as the sole safety check**. The race barrier remains the UPDATE statement/constraint.

## 13. Pessimistic locking: lock before deciding

When multiple transactions frequently contend on a row, you can acquire a **database lock at read time**:

```java
import jakarta.persistence.LockModeType;

InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);

item.reserve(quantity);
```

This code must run inside an **active transaction**.

With a DBMS like PostgreSQL and an appropriate query, the SQL can take the form:

```sql
SELECT id, sku, available, version
FROM inventory_items
WHERE id = ?
FOR UPDATE;
```

The row lock is held until the transaction commits or rolls back according to database semantics. Another transaction requesting a write lock on the **same row** usually waits or fails per timeout/no-wait policy.

### 13.1. Timeline

```text
TX A                                 TX B
----------------------------------   ---------------------------------
BEGIN                                BEGIN
SELECT ... FOR UPDATE Item#100
lock acquired, available=10          SELECT ... FOR UPDATE Item#100
reserve(1) → 9                       must wait for compatible lock
UPDATE / COMMIT                      ...
release lock                         proceeds, reads state per DB
                                     reserve(1) → 8
                                     UPDATE / COMMIT
```

When used properly, pessimistic locking can **serialize writers contending on that row** and base decisions on protected state.

Note, however:

- `PESSIMISTIC_WRITE` does not guarantee that **every ordinary SELECT across every DBMS is blocked**. With MVCC, snapshot reads may still run and see a version appropriate to the isolation level.
- The lock protects **the locked rows**, not automatically preventing inserts that create *phantoms* or changes to other rows.
- Locking only works if **all relevant writers** follow a compatible protocol.
- Holding long transactions forces other requests to wait, potentially increasing timeouts, deadlocks, and contention.
- Locking only after already reading and deciding based on stale state can be **too late**; you must lock **before checking invariants**.

### 13.2. Pessimistic READ and WRITE

| Mode | Concept | Limitation |
| --- | --- | --- |
| `PESSIMISTIC_READ` | Shared protection when supported by DB | Some dialects may escalate to a stronger lock |
| `PESSIMISTIC_WRITE` | Exclusive protection against conflicting writers/lockers | Not guaranteed to block every non-locking reader |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock and increment version | Only suitable for versioned entities; has write impact |

When the database cannot grant the requested lock, JPA may throw `PessimisticLockException`, `LockTimeoutException`, or a framework-wrapped exception. Distinguish **retryable timeouts/deadlocks** from **logic/constraint errors that should not be blindly retried**.

### 13.3. Timeout hint is not completely portable

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE,
    java.util.Map.of("jakarta.persistence.lock.timeout", 2000)
);
```

The intent is to limit the lock wait time in milliseconds. However, Jakarta Persistence warns that applications **should not depend completely on the timeout hint always being honored**: databases, drivers, and providers can differ. In real applications, configure timeouts at the DB/transaction level and test failure behavior.

## 14. Optimistic vs. pessimistic: choose by contention frequency

| Criterion | Optimistic (`@Version`) | Pessimistic (`PESSIMISTIC_WRITE`) |
| --- | --- | --- |
| Approach | Allow work, check conflicts at write time | Lock row before modifying/deciding |
| Source of protection | Version check in SQL UPDATE/DELETE | Database locking protocol |
| Cost under low contention | Usually low | Additional lock operation/overhead |
| Cost under high contention | Many conflicts, retries, rollbacks | Lock waits, timeouts, deadlocks |
| Long transactions | Does not hold row lock from read time, but risks stale state | Should not hold locks for long |
| Post-conflict handling | Catch error and decide to retry/report conflict | Timeout/deadlock handling, retry when appropriate |
| Scope | Usually versioned entity row | Locked rows; limited lock scope |
| Guarantees uniqueness across new rows | No | Not sufficient alone; still need UNIQUE |
| Guarantees total row-count cap | Not sufficient alone | Needs guard row lock/serializable/other invariant |

A pragmatic strategy:

- Profile updates, low-contention order edits: start with **`@Version`**.
- A "hot" counter/row frequently incremented/decremented: consider **atomic conditional UPDATE** or pessimistic locking.
- Multi-row invariants: design **constraints/locking/isolation at the right scope**, not just a version on an arbitrary entity.
- If a user keeps a form open for a long time before clicking save: use optimistic version checks, **do not hold a row lock while the user is typing**.

## 15. Retrying must redo the *entire decision*, not just resend old SQL

Suppose two purchase requests both read 10. One hits an optimistic conflict.

Wrong approach:

```java
// Repeatedly trying to write available=9 from old state,
// without reloading or re-checking stock.
```

Better approach:

```text
1. Roll back the failed transaction.
2. Close/discard the tainted EntityManager or persistence context.
3. Start a new transaction.
4. Reload the latest item/version.
5. Re-check quantity and business invariants.
6. Compute and persist changes.
7. Commit.
8. Stop after a bounded number of retries; if still conflicting, report an appropriate error.
```

Pseudo-service example:

```java
public ReservationResult reserveWithRetry(long itemId, int quantity) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            // Each call must start a NEW transaction/persistence context.
            return reservationTransactionalService.reserveOnce(
                itemId, quantity
            );
        } catch (OptimisticLockingFailureException ex) {
            if (attempt == 3) {
                throw ex;
            }
            // Apply appropriate backoff+jitter before retrying.
        }
    }
    throw new IllegalStateException("Unreachable");
}
```

This is an **illustrative Spring structure**. `OptimisticLockingFailureException` belongs to Spring's DAO abstraction, not standard JPA; the name `reservationTransactionalService` represents **another bean** with an actual `@Transactional` method. Do not put `@Transactional` on a method and call `this.reserveOnce()` inside the same class assuming Spring's proxy will open a new transaction.

### 15.1. Necessary conditions for safe retries

- Retry the **entire transaction**, do not reuse old entities/versions.
- Do not continue using a transaction after `OptimisticLockException`/constraint/deadlock failure; roll back.
- Bound the number of attempts and add backoff/jitter where appropriate.
- **Idempotency:** a single user click on "Place Order" must not create two orders or deduct stock twice when the request/commit response is lost.
- Side effects such as sending emails, calling payment providers, or publishing messages must be designed **after commit** or via an outbox/idempotent mechanism; do not repeat them uncontrollably during retries.
- Do not retry every `UNIQUE` violation: in many cases it is a real business error such as an email already in use.

### 15.2. When to return 409 Conflict?

In a REST API, an optimistic conflict caused by a user editing an old version can be represented with **HTTP 409 Conflict** or another API policy such as `412 Precondition Failed` when using `If-Match`/ETag. Not every conflict has to auto-retry: when the user needs to see the updated content before deciding, **reporting the conflict and asking them to reload** may be more appropriate.

## 16. `merge()` on a stale detached entity easily causes lost updates without a version

In a web application:

```text
T0  User A loads Order to edit → old DTO/version
T1  User B updates Order and commits
T2  User A submits old form
T3  Backend merges A's detached state
```

If the entity lacks `@Version` or an equivalent check, `merge()` can **overwrite** fields changed by B, especially when the request sends a full object snapshot rather than only the fields the user actually edited.

With a `@Version` entity, when merging a detached instance with an old version, Hibernate can detect the mismatch at merge or flush time and report a conflict. Still, you must verify:

- Does the DTO send the version?
- Is the DTO mapped to a new entity with an ID **without preserving the right version**?
- Does the controller set every field, including fields the user is not authorized to edit?
- Does bulk SQL or another service modify the DB **without incrementing the version**?

### 16.1. Intentional patch updates

A common pattern:

```java
@Transactional
public void renameCustomer(
        long id,
        String newName,
        long expectedVersion) {

    Customer customer = repository.findById(id)
        .orElseThrow();

    if (customer.getVersion() != expectedVersion) {
        throw new ConflictException("Customer was modified");
    }

    customer.rename(newName);
    // Hibernate @Version will check again at flush/commit.
}
```

`Customer`, repository, and exception are hypothetical application components. This is a Spring-style example; the **Java version check reports errors early**, while `@Version` in the UPDATE protects against races occurring **after the check**. Do not replace the SQL version check with a plain `if` statement.

## 17. Why can "re-reading right before writing" still race?

Some code attempts to fix lost updates by calling `refresh()` or re-querying right before commit:

```java
InventoryItem item = em.find(InventoryItem.class, itemId);
em.refresh(item);

if (item.getAvailable() >= quantity) {
    item.reserve(quantity);
}
```

Without a version check, lock, or atomic SQL, another transaction **can still modify the row right after `refresh()` and before UPDATE**.

Timeline:

```text
A refresh → sees 10
B refresh → sees 10
A update → 9, commit
B update → 9, commit
```

Therefore:

> **A short window between check and act does not make the sequence atomic.**

A "fresher" read does not replace concurrency control. To protect the operation, check the condition at **write time** (version/conditional update), or lock the resource before reading and deciding.

## 18. Write skew: per-row `@Version` is still not enough

Suppose an on-call shift system has two doctors A and B. Business rule: **at least one doctor must be on call**.

Table:

```text
doctor_shifts
+-----------+---------+---------+
| doctor_id | on_call | version |
+-----------+---------+---------+
| A         | true    | 0       |
| B         | true    | 0       |
+-----------+---------+---------+
```

Two concurrent transactions:

```text
TX 1: sees A=true, B=true → marks A off duty → UPDATE row A
TX 2: sees A=true, B=true → marks B off duty → UPDATE row B
```

Because the two transactions update **two different rows**, each row has its own version and both UPDATEs can succeed:

```text
Result: A=false, B=false
Invariant "at least one person on call" is broken.
```

This is **write skew**. Per-row `@Version` detects conflicting updates to the **same row**, but does not automatically detect a constraint spanning **multiple rows**.

Solutions depending on DB/domain:

- Lock a **row representing the shift schedule** before reading the set of doctors.
- Update a shared **aggregate version** when changing membership, possibly using `OPTIMISTIC_FORCE_INCREMENT` on an appropriate root.
- Use `SERIALIZABLE` and retry when the database reports a serialization failure.
- Design database constraints if the invariant can be expressed in the schema.
- Use a table/counter updated atomically to protect the invariant.

**Do not lock a single doctor row and conclude the entire on-call schedule is locked.**

## 19. Phantoms and races when changing member counts

Another example: allow **at most 5 members** in a group.

```java
long members = em.createQuery(
    "select count(m) from Membership m where m.group.id = :id",
    Long.class
).setParameter("id", groupId).getSingleResult();

if (members < 5) {
    em.persist(new Membership(group, user));
}
```

Both A and B count `4`, and then both add a member, resulting in `6`. The two new `Membership` entities are distinct, so versioning individual memberships does not detect a same-row conflict.

One approach is to maintain `memberCount` in a `Group` entity with `@Version`:

```java
Group group = em.find(Group.class, groupId);

if (group.getMemberCount() >= 5) {
    throw new IllegalStateException("Group full");
}

group.incrementMemberCount();
em.persist(new Membership(group, user));
```

If every flow changing membership **updates the same Group row/version** inside the transaction, conflicts will be detected. However, you must handle external write paths, bulk SQL, member removals, duplicate users, and rollbacks consistently.

Another option is to lock `Group` with `PESSIMISTIC_WRITE` before counting and inserting, provided **all writers follow the Group locking protocol**.

`@Version` **does not automatically lock the result set of a count query**.

## 20. Cases `@Version` does not automatically protect

| Case | Why version may not be enough? |
| --- | --- |
| Two new entities with same email | No shared row/version yet; need UNIQUE |
| Bulk JPQL/HQL UPDATE | Does not by default apply per-managed-entity version check/increment |
| Native SQL UPDATE | Bypasses ORM dirty checking unless written with explicit predicate/version |
| Writes from another service | Services outside Hibernate may not increment version |
| Multi-row invariant | Each row's individual version may be valid while combined state is invalid |
| `@ElementCollection`/associations | Owner version increment depends on mapping/ownership and operation |
| Read-only without modifying | `@Version` does not automatically verify all reads at transaction end |
| Data cached long-term outside session | DTO/Redis/HTTP caches are not automatically refreshed just by `@Version` |
| Long-running business workflow | Between transactions, data can change; need version/ETag/revalidation |

Thus, `@Version` is a solid foundation for entity updates, but it should not be described as a **system-wide master lock**.

### 20.1. Hibernate versionless optimistic locking

Hibernate supports specific configurations such as `@OptimisticLocking(type = OptimisticLockType.ALL)` or `DIRTY` for legacy mappings without a version column. Hibernate can compare old column values in the UPDATE predicate to detect conflicts.

These mechanisms have limitations with detached state, mutable mappings, nullable columns, `@DynamicUpdate`, and how the ORM tracks snapshots. They are **not portable across Jakarta Persistence** and are more complex than an explicit `@Version` column.

When the schema allows adding a version column, **prefer `@Version`** before choosing a versionless strategy, unless there is a specific design or migration reason.

## 21. Optimistic lock errors and constraint errors are two different categories

Some error types are easily confused:

| Error | Usually means | Handling |
| --- | --- | --- |
| `OptimisticLockException` | Entity/version changed or row no longer matches | Roll back; reload and conditionally retry/409 |
| `StaleObjectStateException` (Hibernate) | Provider detected stale state/version | Often wrapped by JPA/Spring exceptions |
| `PessimisticLockException` | Failed to acquire lock and transaction is affected | Roll back, evaluate retry |
| `LockTimeoutException` | Lock timeout per provider/DB semantics | Handle timeout, check transaction state |
| SQL unique constraint violation | Two operations want the same key or duplicate data | Depends on invariant; usually report duplicate, do not blindly retry |
| FK constraint violation | Invalid parent/child reference at SQL time | Fix lifecycle/order/schema, do not mask with infinite retries |
| Serialization failure/deadlock | DB aborted transaction to protect concurrency | Bounded retry of whole transaction if safe |

**Do not catch every `RuntimeException` and retry**. A mapping error, null constraint, or invalid data would simply repeat and add load.

### 21.1. Rollback after an error during flush/commit

When Hibernate/JPA reports a concurrency or SQL error during flush/commit, the transaction usually must roll back. The persistence context may no longer be fit to continue operations. With resource-local transactions, roll back and close the `EntityManager`; with Spring, let the transaction manager roll back and re-invoke the method in a **new transaction** if a retry is valid.

## 22. Spring `@Transactional` and persistence context scope

In Spring Boot/Spring Data JPA, services are commonly written as:

```java
@Service
public class InventoryService {

    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(long itemId, int quantity) {
        InventoryItem item = repository.findById(itemId)
            .orElseThrow();

        item.reserve(quantity);
        // Dirty checking + @Version on flush/commit.
    }
}
```

This snippet assumes `InventoryRepository` exists for `InventoryItem`, along with `@Service`, `@Transactional` imports, and proper framework configuration. When Hibernate flushes/commits, the versioned update protects against silent lost updates.

However, **do not assume**:

```java
@Transactional
```

tells the database to always run at `SERIALIZABLE`, always issue `SELECT FOR UPDATE`, or automatically retry optimistic exceptions. Default isolation usually inherits the transaction/database configuration. To set a specific isolation level:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
```

is a Spring option, and you still must handle serialization errors/retries. Higher isolation levels can impact throughput; do not use them as the default for every endpoint just because invariants have not been analyzed.

### 22.1. Do not share the same EntityManager across two threads

`EntityManager`/Hibernate's stateful `Session` is not designed to be shared arbitrarily across threads. **Race tests** must create **two independent persistence contexts/transactions**, not run two threads modifying the same managed instance and call it a "database concurrency test."

Two independent requests in a typical server have separate unit-of-work scopes. If an application keeps an `EntityManager` open too long, stale state in L1 can even span beyond a single transaction depending on configuration.

## 23. Testing lost updates with two EntityManagers

To deterministically reproduce a stale-write scenario, you do not immediately need threads. You can open two separate `EntityManager`s, have both **load before either updates**, and then commit sequentially.

### 23.1. Scenario using `@Version`

Suppose the test fixture seeded `InventoryItem#100`:

```text
available = 10
version   = 0
```

JUnit 5 test using a configured `EntityManagerFactory emf`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

@Test
void staleWriterFailsInsteadOfOverwriting() {
    EntityManager emA = emf.createEntityManager();
    EntityManager emB = emf.createEntityManager();

    EntityTransaction txA = emA.getTransaction();
    EntityTransaction txB = emB.getTransaction();

    try {
        txA.begin();
        txB.begin();

        InventoryItem a = emA.find(InventoryItem.class, 100L);
        InventoryItem b = emB.find(InventoryItem.class, 100L);

        assertNotNull(a);
        assertNotNull(b);
        assertEquals(10, a.getAvailable());
        assertEquals(10, b.getAvailable());

        a.reserve(1);
        emA.flush();
        txA.commit();

        b.reserve(1);

        // Wrapper exception type and throw timing depend on provider;
        // real tests should inspect the exception chain/root cause.
        assertThrows(RuntimeException.class, emB::flush);

        if (txB.isActive()) {
            txB.rollback();
        }
    } finally {
        if (txA.isActive()) txA.rollback();
        if (txB.isActive()) txB.rollback();
        emA.close();
        emB.close();
    }
}
```

This is an **illustrative test body**, excluding `emf` setup and seed/cleanup. Tests on PostgreSQL or DBMSs with different transaction snapshots may observe different exception classes; under some isolation levels, transaction B is rejected by the DB with a serialization error before Hibernate can conclude a version mismatch.

Checklist:

1. `emA` and `emB` are **two separate contexts**.
2. Both A and B load **before** A commits.
3. A updates successfully and changes the version.
4. B must not silently overwrite A's state.
5. After the failure, transaction B must be rolled back.
6. Upon re-reading in a new transaction, `available` must accurately reflect the successful update.

### 23.2. Do not claim this test represents real concurrent contention on every DB

The example above intentionally creates a **stale writer** across two transactions; it tests version-based conflict without needing two threads running simultaneously. A DBMS under `REPEATABLE READ` may report a serialization conflict in its own way. To test lock waits/deadlocks/real-time contention, a separate test with two threads and latches is needed.

### 23.3. Testing without version

With a mapping/schema **lacking optimistic locking**, the same scenario under `READ COMMITTED` can lead to:

```text
A UPDATE available=9, COMMIT
B UPDATE available=9, COMMIT
Final available=9
```

This is the lost update result to illustrate. However, do not hardcode this expectation across all DBMSs/isolation levels; some engines will reject transaction B. It is better to **observe the SQL and final state** in the chosen test environment.

## 24. Testing real races with multiple transactions and latches

When you need to create contention between two threads, use `CountDownLatch` or `CyclicBarrier` to coordinate when the two transactions read and write.

Pseudo-test:

```java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch allowWrite = new CountDownLatch(1);

Runnable worker = () -> {
    // EACH worker creates its OWN EntityManager and transaction.
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        InventoryItem item = em.find(InventoryItem.class, itemId);

        bothRead.countDown();
        if (!allowWrite.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timed out");
        }

        item.reserve(1);
        tx.commit(); // May succeed or report a conflict.
    } catch (Exception ex) {
        if (tx.isActive()) tx.rollback();
        // Record the exception in the test's result holder.
    } finally {
        em.close();
    }
};

// Submit 2 workers to ExecutorService;
// test thread waits on bothRead.await(...), then calls allowWrite.countDown();
```

This is **sketch code**; you must declare/import `emf`, `itemId`, `ExecutorService`, latches, timeouts, result holders, and lifecycle cleanup in real tests. Do not use `Thread.sleep()` to "guess" execution ordering: it easily creates flaky tests.

A solid concurrency test should have:

- Finite timeouts so CI does not hang.
- A latch ensuring **both have read** before either writes.
- Two separate `EntityManager`s and two separate transactions.
- Recorded outcomes for both transactions.
- Verification of total successful counts and final stock.
- Test data cleanup after rollback/commit.
- Dedicated scenarios for `@Version`, atomic SQL, and pessimistic locking.
- A production-like test database (e.g., Testcontainers), because H2 and PostgreSQL can differ in lock/isolation behavior.

### 24.1. Pessimistic locking may need a different test structure

If both workers acquire `PESSIMISTIC_WRITE` **right at read time**, a latch that "waits for both to finish reading before allowing writes" will cause a logical deadlock right in the test: the second worker cannot lock/read while the first worker holds the lock and waits on the latch.

For pessimistic lock tests, have A acquire the lock and hold it until a checkpoint; have B attempt to acquire the lock; then let A commit; verify that B proceeds only **after A releases the lock**. Do not reuse the same barrier design meant for optimistic loading.

## 25. Testing stale reads and `refresh()`

Scenario:

```text
1. EntityManager A loads Item#100 → (10, version 0).
2. EntityManager B starts a transaction, reserve(1), commits → (9, version 1).
3. A calls find(Item#100) again:
       may still return object (10, version 0) from L1.
4. A calls refresh(item):
       requests a DB read, though the observed value depends on isolation/snapshot.
```

If A is not holding a long transaction and the DB allows seeing new commits, `refresh()` can update the object to `(9, v1)`. Inside an open transaction under snapshot isolation, check the DB's semantics before asserting it must see v1.

This test should distinguish:

- **L1 identity:** `assertSame(first, second)` within one context.
- **Stale state:** `first.getAvailable()` does not automatically change when B commits.
- **Freshness:** `refresh()`/new context and appropriate isolation.
- **Conflict protection:** if A modifies stale state and flushes, `@Version` blocks the stale write.

Do not turn a stale-read experiment into proof that `refresh()` replaces locking.

## 26. Enforce invariants in the database whenever possible

Hibernate mappings help work with objects, but data can be written through:

- Native SQL or bulk HQL/JPQL;
- Direct JDBC jobs;
- Other services sharing the same database;
- Migration, ETL, or data-repair scripts;
- Admin consoles.

Therefore, the database must protect conditions **expressible as constraints**, for example:

```sql
ALTER TABLE inventory_items
ADD CONSTRAINT ck_inventory_available CHECK (available >= 0);
```

```sql
ALTER TABLE accounts
ADD CONSTRAINT uq_accounts_email UNIQUE (email);
```

```sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_lines_order
FOREIGN KEY (order_id) REFERENCES purchase_orders(id);
```

However, `CHECK (available >= 0)` **does not guarantee no lost updates** if two deductions both write `9`: the value 9 is still non-negative, just wrong regarding how many deductions were accepted.

To preserve invariants properly, combine **constraints + concurrency control + transactions**. Do not treat JPA annotations as replacements for deployed database constraints.

## 27. Idempotency: preventing double execution on retry or lost response

Suppose a client sends a purchase command for 1 item, the server commits successfully, but the network drops before the client receives the response. The client retries:

```text
Request #1 → deduct 1 stock → COMMIT → response lost
Request #2 → deduct 1 stock → COMMIT → client receives success
```

Even if each transaction is locked properly, the application can still **deduct twice for a single purchase intent**. This is an **idempotency** problem, distinct from a lost update.

You can issue an `idempotencyKey` per purchase action:

```sql
CREATE TABLE reservation_requests (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    request_key VARCHAR(100) NOT NULL UNIQUE,
    item_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL
);
```

Within the same transaction, a workflow records the unique `request_key` and updates the corresponding stock/booking; on a duplicate request, the system returns the recorded outcome **instead of performing the action a second time**.

Merely running `SELECT request_key` and deciding to create **still races**; a unique constraint and transaction must be the source of protection. If side effects go through payment/message brokers, additional idempotency/outbox/deduplication mechanisms are needed.

## 28. An end-to-end strategy for an ordering workflow

Rather than just adding `@Version` and calling it done, design from the ground up in steps:

**Step 1 — Identify invariants.**

For example: `available >= 0`, each idempotency request has at most one reservation, a seat cannot be assigned to two bookings, total members do not exceed capacity.

**Step 2 — Identify which rows are contended together.**

Do all requests edit one `InventoryItem`? Is there an invariant across multiple `Membership` rows? Is there an aggregate root row to lock?

**Step 3 — Choose the atomic enforcement point.**

For inventory: conditional UPDATE or `@Version` + retry. For max N registrations: shared version/counter, pessimistic lock on the group, or serializable logic.

**Step 4 — Harden the schema.**

`UNIQUE`, `FK`, `CHECK`, appropriate indexes, and DBMS-correct constraints. Author DB migrations instead of just changing annotations and hoping DDL matches.

**Step 5 — Set transaction boundaries.**

Do not send emails, wait for user input, make slow HTTP calls, or hold pessimistic locks for long inside a transaction if avoidable.

**Step 6 — Define conflict handling.**

Optimistic conflict → roll back, bounded full-transaction retry or return 409. Genuine duplicate unique key → return business error. Serialization/deadlock → controlled retry.

**Step 7 — Guarantee idempotency.**

Requests can be resent. Retries must not create two orders or deduct stock twice.

**Step 8 — Define freshness requirements.**

Display data can be slightly stale; data used for final decisions must be validated by updates/locks/constraints at write time.

**Step 9 — Test across multiple contexts/transactions.**

Create intentional contention schedules; do not rely on single-threaded mock-repository unit tests to prove concurrency safety.

**Step 10 — Monitor in production.**

Track optimistic-conflict rates, lock waits, deadlocks, transaction latency, retry counts, constraint violations, and any inventory discrepancies.

## 29. Common misconceptions

### "Having `@Transactional` prevents lost updates"

False. Transaction atomicity does not automatically add version checks to read-modify-write. Isolation and conflict detection determine which execution schedules are allowed.

### "`@Version` prevents every race condition"

False. It primarily protects updates/deletes on an entity row via optimistic versioning. Two new entities, count-then-insert, and multi-row invariants need other solutions.

### "Calling `find()` a second time will see another transaction's recent commit"

Not necessarily. The persistence context can return the exact same old managed instance without sending a new SELECT.

### "Calling `refresh()` locks the data"

No. `refresh()` requests reloading state; another transaction can still modify it immediately afterward, and what is read still depends on isolation.

### "Pessimistic locking forces all SELECT requests to wait"

No. On MVCC databases, ordinary snapshot SELECTs typically still run; locks block conflicting operations according to database semantics.

### "Counting 1 spot left and then doing INSERT is always safe"

No. Two transactions can both see one free spot before both inserting a member. Atomic capacity control is required.

### "`UNIQUE(email)` makes two duplicate-email creation requests both succeed while keeping one row"

No. Usually one succeeds and the other receives a conflict/constraint error; if you want upsert/idempotent behavior, design it explicitly.

### "Retrying the pre-computed UPDATE statement is enough"

No. A retry must reload and re-verify invariants in a new transaction, or use an atomic statement with proper semantics.

### "Pessimistically locking one row protects all related rows"

No. Lock scope is determined by the database/provider. Phantom inserts and multi-row invariants require dedicated protocols/constraints.

### "Bulk JPQL updates automatically increment version like entity dirty checking"

Not by default. If consistency with `@Version` is needed, you must explicitly update the version and handle L1 state.

### "Sharing one `EntityManager` across two threads is a good concurrency test"

No. Stateful `EntityManager`/`Session` is not thread-safe; you need two independent contexts/transactions.

### "Setting isolation to SERIALIZABLE is enough, no error handling needed"

No. The database can abort a transaction and report a serialization failure. The application still needs rollback/bounded retry, idempotency, and data checks.

## 30. Case exercises

### Exercise A — Two stock deductions

Stock is 10. Two transactions both read 10, then both write 9, leaving 9. What is the bug called?

**Answer:** *Lost update*. One deduction was overwritten. You can use `@Version` to detect stale writes or a conditional UPDATE to decrement atomically.

### Exercise B — `find()` returns old value

EntityManager A loaded `Item#100` with `available=10`. Transaction B commits 9. A calls `find()` with the same ID and still gets 10. Is Hibernate broken?

**Answer:** No. A has a first-level cache/managed instance. `find()` does not reload by default. Use an appropriate context/refresh to reload; use version/locks/conditional SQL to protect writes.

### Exercise C — `refresh()` before update

A calls `refresh()`, sees 10 left, then B deducts to 9 before A saves. Is A protected just by calling refresh?

**Answer:** No. This is still a check-then-act race. You need an update with a version/atomic predicate or a lock before deciding.

### Exercise D — Two users create the same email

Both `existsByEmail()` calls return false. What is needed in the database?

**Answer:** `UNIQUE(email)`, along with business handling for conflict/UPSERT/idempotency. `@Version` on a new account does not replace uniqueness.

### Exercise E — One doctor always on call

Two doctors A and B are both on call. Each sees the other on call and simultaneously marks themselves off duty, leaving nobody on call. Is a per-row `@Version` sufficient?

**Answer:** No. This is *write skew* on a multi-row invariant; it requires a shared guard row lock, serializable + retry, or an appropriate constraint/protocol structure.

### Exercise F — Retrying after optimistic exception

Transaction B receives an optimistic conflict. Should you keep calling `em.flush()` on the same EntityManager until it succeeds?

**Answer:** No. Roll back the failed transaction, discard that context, and start a new transaction; reload data, re-check business rules, and perform a bounded retry if safe.

### Exercise G — Pessimistic lock and plain reads

A uses `PESSIMISTIC_WRITE` on Item#100. B runs an ordinary SELECT on an MVCC DB. Is B guaranteed to always wait?

**Answer:** No. Nonlocking snapshot reads can run and see a version appropriate to the isolation level; locks primarily serialize conflicting writers/locking requests.

### Exercise H — Bulk SQL not incrementing version

One service uses native SQL to deduct `available` without incrementing `version`. Another service uses Hibernate entities with `@Version`. What is the risk?

**Answer:** Changes outside the ORM may go undetected by Hibernate's optimistic checks. All write paths must be standardized; for integer versions, atomic native updates can explicitly increment version.

### Exercise I — Out of stock on retry

A and B both order 1 unit when stock is 1. A succeeds; B hits an optimistic conflict and on retry reads stock as 0. What should B do?

**Answer:** Fail with the business error "out of stock," do not force another deduction. Retrying is for re-evaluating invariants, not guaranteeing every request eventually succeeds.

### Exercise J — Resent request

The client misses the response and resends the same purchase command. Is `@Version` enough to prevent deducting stock twice?

**Answer:** No. Two transactions can run sequentially and both succeed legitimately. You need an idempotency key tied to the purchase intent, a unique constraint, and logic to return the already-processed outcome.

### Exercise K — Updating two tables

Registration increments `Group.memberCount` and inserts a `Membership`. Does `@Version` on `Membership` alone enforce capacity?

**Answer:** No. Have all capacity operations contend on the same Group row/version, or apply a row lock/transaction protocol alongside DB constraints.

### Exercise L — Thread safety

Two workers share one EntityManager and each modifies a field. Does that simulate two concurrent transactions?

**Answer:** No. EntityManager is not thread-safe and sharing a context does not represent two transactions. Create a separate context/transaction for each worker.

## 31. Official references

- [Hibernate ORM User Guide — Locking](https://docs.hibernate.org/stable/core/userguide/html_single/#locking): optimistic/pessimistic locking, versioned entities, lock modes, and conflict behavior.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/stable/core/userguide/html_single/#pc): managed/detached state, dirty checking, merge, refresh, first-level cache.
- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/stable/core/userguide/html_single/#flushing): when SQL is synchronized, flush modes, and transaction boundaries.
- [Hibernate ORM Javadoc — `OptimisticLocking`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/annotations/OptimisticLocking.html): optimistic locking by old state for mappings without a version column.
- [Jakarta Persistence 3.2 — `EntityManager`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html): `find()`, `refresh()`, `lock()`, `merge()`, `flush()`, concurrency exceptions.
- [Jakarta Persistence 3.2 — `LockModeType`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/LockModeType.html): list of standard lock modes.
- [Jakarta Persistence 3.2 — Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): transactions, locking, optimistic version checks, and persistence context.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): MVCC, isolation levels, and anomalies in PostgreSQL.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row/table locks and `FOR UPDATE` behavior.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): `CHECK`, `UNIQUE`, foreign keys, and invariant protection.

Always consult documentation matching the **exact Hibernate/Jakarta Persistence and DBMS versions** you use. The SQL timelines in this lesson are illustrative; execution schedules may produce optimistic conflicts, serialization errors, deadlocks, or other outcomes depending on database isolation and locking capabilities.

## Conclusion

**Lost updates, stale reads, and race conditions are three distinct phenomena that often surface in the same business flow.** A persistence context can retain stale state; two transactions can compute from the same snapshot; two requests can pass a check before the database records any change.

In Hibernate, `@Version` is a key tool to **detect stale writes on the same entity**, `PESSIMISTIC_WRITE` helps **serialize writers contending on locked rows**, and **atomic conditional UPDATEs** check and mutate state at the database in a single operation. `refresh()` only reloads state according to the transaction's visibility, without solving races on its own. Invariants such as unique emails, capacity limits, non-negative stock, and multi-row constraints also require database constraints, transaction isolation, and consistent update protocols.

To handle concurrency safely, **identify invariants first**, choose the right row scope to protect, test with **two independent persistence contexts/transactions**, handle rollback/retry/idempotency properly, and inspect real SQL on the target DBMS. Never treat a single annotation or `@Transactional` call as enough to eliminate all race conditions.
