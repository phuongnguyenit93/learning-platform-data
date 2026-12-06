# Distinguishing PESSIMISTIC_READ, WRITE, and FORCE_INCREMENT

In a JPA application, multiple transactions may read and modify the same database record. Relying solely on loading an entity, mutating fields, and committing exposes the application to risks where two operations act on stale state, book the same resource, or produce overlapping updates.

**Pessimistic locking** allows a transaction to ask the database to protect data while executing a unit of work. Rather than waiting until a write-time conflict occurs, the transaction proactively acquires a lock when reading or operating on an entity.

Jakarta Persistence defines three common pessimistic lock modes:

- `LockModeType.PESSIMISTIC_READ`: requests protection for read operations, with semantics preventing dirty reads and non-repeatable reads on the locked entity.
- `LockModeType.PESSIMISTIC_WRITE`: requests stronger protection for read-then-write scenarios, aimed at preventing other transactions from concurrently modifying the locked data while the current transaction holds the lock.
- `LockModeType.PESSIMISTIC_FORCE_INCREMENT`: has strong pessimistic locking semantics similar to WRITE and **requires incrementing the version of an entity with `@Version`**, even if the application modifies no persistent attributes of that entity.

Example invocations:

```java
Book readLocked = em.find(
    Book.class,
    42L,
    LockModeType.PESSIMISTIC_READ
);

Book writeLocked = em.find(
    Book.class,
    42L,
    LockModeType.PESSIMISTIC_WRITE
);

Book writeLockedAndVersioned = em.find(
    Book.class,
    42L,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

These calls require an **active transaction and a persistence context joined to that transaction**, as well as database/provider support for the appropriate mechanism. Do not call them on an `EntityManager` outside a transaction and expect locks to remain held.

Key takeaway of this lesson: **the three modes express three different protection intents, not three fixed SQL syntaxes**. `PESSIMISTIC_READ` is not required to be implemented via a shared lock on every database; `PESSIMISTIC_WRITE` does not guarantee blocking plain SELECTs in MVCC systems; and `PESSIMISTIC_FORCE_INCREMENT` is not merely an alias for WRITE because it also affects the version.

The lesson **"Distinguishing PESSIMISTIC_READ, WRITE, and FORCE_INCREMENT"** belongs to the **Pessimistic Locking** chapter of the **Data Persistence Relational Access ORM JPA** topic. It progresses from the JPA contract, database mechanisms, and contention timelines to business examples, timeouts, deadlocks, exceptions, transactions, Spring Data JPA, integration tests, and exercises.

Examples use `jakarta.persistence` and Java 17+. For older JPA versions using the `javax.persistence` package, replace imports and hint namespaces accordingly. When referring to Hibernate or Spring, the lesson explicitly distinguishes them as additional APIs/frameworks rather than the portable JPA specification.

---

## 1. Why is pessimistic locking needed?

Suppose a ticketing system has only one seat left:

```text
InventoryItem #42
availableQuantity = 1
```

Two requests arrive nearly simultaneously:

```text
Transaction A                          Transaction B
      │                                      │
  SELECT quantity=1                     SELECT quantity=1
      │                                      │
  Compute 1 - 1 = 0                     Compute 1 - 1 = 0
      │                                      │
  UPDATE quantity=0                     UPDATE quantity=0
      │                                      │
    COMMIT                               COMMIT
```

Without proper concurrency control, both requests can report successful booking even though only one seat remained. This is a **lost update** or business-invariant violation depending on how SQL statements are executed.

There are several strategies to handle this:

1. **Optimistic locking with `@Version`:** allows transactions to proceed concurrently, but checks the version on update; a transaction using a stale version is rejected.
2. **Pessimistic locking:** acquires a database lock before checking and modifying state, forcing competing operations to wait, fail on timeout, or run sequentially.
3. **Atomic conditional UPDATE statement:** e.g., `UPDATE inventory SET quantity = quantity - 1 WHERE id = ? AND quantity > 0`; check the affected row count.
4. **Other mechanisms:** uniqueness constraints, isolation levels, queues, distributed coordination, or domain-specific reservations.

Pessimistic locking is useful when:

- Contention likelihood is high.
- After reading a row, the transaction must decide what to write based on the value just read.
- You want to avoid doing extensive computation only to fail late due to an optimistic conflict.
- You need consistent protection for a short, well-defined unit of work.
- Many concurrent operations contend for a small set of resources.

In return, it can increase wait times, contention, deadlocks, and connection usage. Therefore, pessimistic locking should not be the default for every SELECT.

## 2. Where does pessimistic locking happen?

In a JPA application, the API call expresses the lock request:

```java
em.find(Book.class, id, LockModeType.PESSIMISTIC_WRITE);
```

The provider translates this request into the corresponding database/dialect mechanism, typically via SQL with a locking clause or an additional lock statement. Illustrative example on some databases:

```sql
SELECT id, version, title, price
FROM books
WHERE id = ?
FOR UPDATE;
```

However, **`FOR UPDATE` is not a single standard SQL clause that all providers must generate**. One database has shared row locks, another uses locking hints, another uses MVCC combined with row-level locks, and some capabilities may not be supported identically.

Three layers must be distinguished:

| Layer | Responsibility |
| --- | --- |
| JPA `LockModeType` | Expresses the locking semantics requested by the application |
| JPA provider/dialect | Maps the request to appropriate SQL/driver/database mechanisms |
| Database transaction | Grants, maintains, waits on, or rejects locks; determines visibility per isolation |

**Mode semantics belong to the application contract; SQL syntax and contention details are DB/provider-specific.**

## 3. Comparison table of the three lock modes

| Criterion | `PESSIMISTIC_READ` | `PESSIMISTIC_WRITE` | `PESSIMISTIC_FORCE_INCREMENT` |
| --- | --- | --- | --- |
| Primary purpose | Protect stable reads | Protect read–modify–write | Protect like WRITE and force version change |
| Prevents dirty/non-repeatable reads per JPA requirement | Yes | Yes | Yes |
| Blocks competing updates on the locked row | Per read-lock semantics guaranteed by provider | Primary goal is corresponding exclusive write lock | Same as WRITE |
| Are multiple concurrent READ locks always compatible? | **No portable guarantee**; depends on DB/implementation | Not applicable as a shared-read intent | No |
| Can it block another transaction from taking WRITE? | Possibly | Yes | Yes |
| Requires entity `@Version` for valid use? | Not necessarily | Not necessarily | **Yes**, mode carries version-increment semantics |
| Requires incrementing version even if no field is modified? | No | No | **Yes** |
| Best suited for | Reads requiring protection within a transaction | Checking balance/stock before updating | Modifying aggregates/associations while signaling change via root version |
| Can cause waits/timeouts/deadlocks? | Yes | Yes | Yes |
| Replaces a transaction? | No | No | No |
| Guarantees locking the entire table/related graph? | No | No | No |
| Guarantees all other plain SELECTs are blocked? | No | No, especially under MVCC | No, especially under MVCC |

This table describes **intent and guarantees at the JPA level**. It is not a fixed shared/exclusive lock compatibility matrix for every database. When a database lacks shared locks or cannot support `PESSIMISTIC_READ` distinctly, the provider may use a stronger lock to meet the minimum requirement.

## 4. `PESSIMISTIC_READ`: locking for stable reads

Suppose a transaction needs to read Book attributes and use the result for an important decision:

```java
em.getTransaction().begin();

Book book = em.find(
    Book.class,
    bookId,
    LockModeType.PESSIMISTIC_READ
);

validateBookState(book);

// Consistent reads/checks remain
// inside the protected transaction.

em.getTransaction().commit();
```

According to JPA, `PESSIMISTIC_READ` is used to prevent **dirty reads** and **non-repeatable reads** for the locked entity data. Recall:

- **Dirty read:** a transaction reads uncommitted changes from another transaction.
- **Non-repeatable read:** the same transaction re-reads a row and sees a changed value because another transaction committed in between.

A common implementation is a shared lock, but **you should not infer that every database always uses a shared lock**. The provider may request a stronger lock if the DB lacks a suitable shared-lock primitive.

### Does READ lock mean all READ transactions run in parallel?

There is no such guarantee across all combinations of database, isolation, and provider.

Example of a **possibility** on a DB with shared locks:

```text
Transaction A: shared/read lock Book #42
Transaction B: shared/read lock Book #42  → may both be granted
Transaction C: exclusive/write lock #42   → may have to wait
```

However, on a DB/provider that uses an exclusive lock to implement `PESSIMISTIC_READ`, B may also wait for A. Thus **`PESSIMISTIC_READ` is not a promise that "READ never blocks READ."**

### When is READ not worth using?

A pure display listing page likely only needs a snapshot matching database isolation. Using READ locks on every row of a large page makes transactions hold many locks, causing unnecessary contention.

READ locks should be reserved for use cases that genuinely require protection during the transaction, not for every read just to "be sure it's the latest."

## 5. `PESSIMISTIC_WRITE`: locking for read-then-modify

This is the most common mode for inventory, booking, balance, or highly contended state workflows.

```java
em.getTransaction().begin();

Book book = em.find(
    Book.class,
    bookId,
    LockModeType.PESSIMISTIC_WRITE
);

book.changePrice(new BigDecimal("220000"));

em.getTransaction().commit();
```

Meaning: the transaction wants an appropriate exclusive write lock in the database to prevent other transactions from updating the same data while the current unit of work operates.

A typical timeline:

```text
Transaction A                            Transaction B
      │                                        │
SELECT ... FOR UPDATE Book #42                 │
      │                                        │
  Lock granted                                 │
      │                              Attempt PESSIMISTIC_WRITE #42
      │                                        │
  Change price                              Wait for lock
      │                                        │
  Flush / COMMIT                            Wait for lock
      │                                        │
  Lock released                                ▼
                                      B gets lock or
                                      fails due to timeout
```

Whether "B waits and proceeds" or "B errors out" depends on lock timeout, isolation, database policy, and transaction scheduling.

### WRITE does not mean blocking all plain SELECTs

In MVCC databases, another transaction running an unlocked `SELECT` can read the **previously committed version**, even while transaction A holds a write lock. This can be completely valid behavior.

Example:

```text
A holds PESSIMISTIC_WRITE and has executed UPDATE, not yet committed.
B runs plain SELECT.
B may see the old committed value under MVCC.
```

Do not write tests assuming every `SELECT` must be blocked by `PESSIMISTIC_WRITE`. Distinguish between:

- Plain SELECT under isolation policy.
- SELECT with an explicit pessimistic lock.
- UPDATE/DELETE on the same row.
- Snapshot reads.
- Specific database and lock granularity.

WRITE primarily protects competing operations controllable via DB row locks; it does not replace all freshness guarantees for every reader.

## 6. `PESSIMISTIC_FORCE_INCREMENT`: WRITE plus version increment

Suppose Book has:

```java
@Id
private Long id;

@Version
private Long version;
```

When using:

```java
Book book = em.find(
    Book.class,
    id,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

JPA is asked to lock according to `PESSIMISTIC_WRITE` semantics **and increment the version** of Book, even when no ordinary fields of Book are modified.

Meaning:

- The transaction wants to protect Book with a pessimistic lock.
- When the transaction completes and commits successfully, the version reflects that Book underwent a logical change that must be detectable.
- Another transaction holding an older version that attempts an optimistic update can be detected as stale.

### Can FORCE_INCREMENT be used without `@Version`?

`PESSIMISTIC_FORCE_INCREMENT` carries a version-increment requirement. On an unversioned entity, there is no portable JPA version mechanism to fulfill this requirement. Use this mode only for **entities with a valid `@Version`** and verify provider support. Do not treat it as automatically adding a "virtual version" to an entity lacking a version column.

### When does the version increment?

Do not write:

```java
Book b = em.find(
    Book.class,
    id,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);

assertEquals(oldVersion + 1, b.getVersion());
```

and treat the assertion right after `find` as portable. The provider may handle incrementing the version at an appropriate time during lock, flush, or commit; specifics must be checked per JPA/provider. Version types are also not required to be numbers incrementing by strictly one in every mapping.

To verify the persisted version changed, **commit** and then read using a new EntityManager in an integration test.

## 7. How does FORCE_INCREMENT differ from WRITE?

Compare a transaction that only locks Book without modifying fields.

With WRITE:

```java
em.getTransaction().begin();

Book book = em.find(
    Book.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

// Do not modify persistent attributes.

em.getTransaction().commit();
```

Without dirty changes or another mechanism, **WRITE does not automatically force a version increment** solely because the lock was acquired.

With FORCE_INCREMENT:

```java
em.getTransaction().begin();

Book book = em.find(
    Book.class,
    id,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);

// Do not modify persistent attributes.

em.getTransaction().commit();
```

**FORCE_INCREMENT requires a version increment**, provided the transaction succeeds and the entity is versioned per the contract.

This matters in domain-driven design: many operations update child entities or relationships that the application considers a change to the aggregate root. `FORCE_INCREMENT` can signal that the root changed logically, even though columns of the root row did not change.

## 8. Difference from `OPTIMISTIC_FORCE_INCREMENT`

JPA also has:

```java
LockModeType.OPTIMISTIC_FORCE_INCREMENT
```

Do not confuse it with:

```java
LockModeType.PESSIMISTIC_FORCE_INCREMENT
```

| Characteristic | OPTIMISTIC_FORCE_INCREMENT | PESSIMISTIC_FORCE_INCREMENT |
| --- | --- | --- |
| Lock family | Optimistic | Pessimistic |
| Requires version increment | Yes | Yes |
| Requests database pessimistic write lock | No, by mode definition | Yes |
| Concurrent read/modify | Relies on optimistic version verification and increment | Combines row locking with version increment |
| Can cause lock wait | Possible due to SQL version update/isolation, but not intended for immediate pessimistic locking | Yes, this is a core part |
| Use when | Wanting to signal a version change without pessimistic locking | Wanting to exclude contention within the transaction **and** signal change via version |

Both modes can cause an older optimistic transaction to fail, but **the contention mechanism and lock level requested by the application are different**.

## 9. Sample entity: inventory and version

A business-oriented example:

```java
import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "inventory_items")
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private int availableQuantity;

    protected InventoryItem() {}

    public InventoryItem(String sku, int availableQuantity) {
        this.sku = Objects.requireNonNull(sku);
        if (availableQuantity < 0) {
            throw new IllegalArgumentException("Quantity must be >= 0");
        }
        this.availableQuantity = availableQuantity;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public int getAvailableQuantity() { return availableQuantity; }

    public void reserve(int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException("requested must be positive");
        }
        if (availableQuantity < requested) {
            throw new IllegalStateException("Insufficient stock");
        }
        availableQuantity -= requested;
    }

    public void restock(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        availableQuantity = Math.addExact(
            availableQuantity, amount
        );
    }
}
```

Conceptual DDL:

```sql
CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    sku VARCHAR(120) NOT NULL UNIQUE,
    available_quantity INTEGER NOT NULL,
    CONSTRAINT ck_available_nonnegative
        CHECK (available_quantity >= 0)
);
```

Key generation syntax and CHECK constraint support depend on the DB. `@Version` supports optimistic locking when using managed entities, whereas row-level locks are requested via pessimistic lock modes.

### Why are constraints still needed?

Even when pessimistic locking is implemented properly, data can be modified by batch SQL, other applications, or mapping bugs. Database constraints protect minimal invariants such as non-negative quantities; application code and locking still enforce business checks, yet should not be the sole defense layer.

## 10. WRITE example: safe inventory reservation

A resource-local service:

```java
public void reserveStock(
        EntityManagerFactory emf,
        Long itemId,
        int quantity) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item = em.find(
            InventoryItem.class,
            itemId,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (item == null) {
            throw new IllegalArgumentException(
                "Inventory item not found"
            );
        }

        item.reserve(quantity);

        em.getTransaction().commit();
    } catch (RuntimeException failure) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
```

Flow:

1. Start transaction.
2. Load `InventoryItem` requesting a WRITE lock.
3. Check `availableQuantity` within the transaction protecting the row.
4. Decrement quantity via the domain method.
5. Commit; managed changes are flushed by JPA.
6. Lock is released when the transaction finishes.

If another transaction calls this method on the same row concurrently, it will normally wait or fail on timeout rather than both reading inventory and deciding on the same stale value.

**The final guarantee also depends on all other write paths to the same inventory row respecting row locking/constraints.** If another application modifies data via an incompatible process, verify transaction and DB semantics rather than assuming one JPA call protects an entire distributed system.

## 11. Why is READ insufficient for reservation operations?

Suppose the code does:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_READ
);

item.reserve(quantity);
```

The application actually **intends to write**, yet requested a read lock. If the database permits multiple concurrent shared read locks, two transactions can both hold read locks and then both try to upgrade to write locks at flush time.

Illustrative timeline:

```text
Transaction A                          Transaction B
READ lock item #42                     READ lock item #42
      │                                      │
Both see quantity=1                    Both see quantity=1
      │                                      │
A needs upgrade to WRITE               B needs upgrade to WRITE
      │                                      │
May cause lock-conversion deadlock or wait
```

You cannot conclude a deadlock always happens; outcomes depend on the engine. However, this is why **if the goal is definitely to modify the row, you should usually request `PESSIMISTIC_WRITE` from the start**, rather than trying to start with READ and upgrade later.

### Does READ make business logic immune to races?

No. READ protects per JPA/DB read semantics. An eventual update still needs write-lock conditions, and lock compatibility/upgrades across different transactions can cause waits or deadlocks.

## 12. READ example: reading state that must stay stable in a transaction

Suppose a workflow validates conditions from a Book:

```java
public ValidationResult checkBookStatus(
        EntityManager em, Long bookId) {

    Book book = em.find(
        Book.class,
        bookId,
        LockModeType.PESSIMISTIC_READ
    );

    if (book == null) {
        return ValidationResult.notFound();
    }

    boolean valid = book.isPublished()
        && book.getPrice().signum() > 0;

    return valid
        ? ValidationResult.allowed()
        : ValidationResult.denied();
}
```

The snippet assumes the caller is in an **active joined transaction**, `Book` has the corresponding mapping, and `ValidationResult` is a separate DTO/domain result. Do not call this method outside a transaction expecting the READ lock to take effect.

READ is suitable when:

- Reading an entity whose consistency matters across steps in a transaction.
- Needing to prevent competing changes that cause non-repeatable reads of the same entity.
- Having no intention to update the row within that unit of work.
- Having weighed lock overhead against database isolation/snapshots.

However, if the validation result is used to **decide a write to the same row or a dependent resource**, WRITE or locking a different set of rows may be necessary to preserve the invariant.

## 13. Force increment for an aggregate root

Suppose there is a `PurchaseOrder` root and `OrderLine` entities. Transactions modify lines, yet conflicts must be detected at the Order level.

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    private Long version;

    private String status;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Long getVersion() { return version; }
}
```

`OrderLine` is another entity with an FK to `PurchaseOrder`.

A service wants to change a line and force the root version to advance:

```java
em.getTransaction().begin();

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);

if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

OrderLine line = em.find(OrderLine.class, lineId);

if (line == null ||
    !line.getOrder().getId().equals(orderId)) {
    throw new IllegalArgumentException(
        "Order line does not belong to order"
    );
}

line.changeQuantity(newQuantity);

em.getTransaction().commit();
```

Goals:

- The Order root is protected with pessimistic write semantics.
- The root version is requested to increment even though the `status` field did not change.
- Another workflow relying on an old `PurchaseOrder` version can detect a conflict when performing an optimistic update/check.

**Do not infer that `FORCE_INCREMENT` automatically locks every `OrderLine` row or turns child changes into an aggregate-safe transaction.** If other workflows edit lines without following the root-locking/versioning rule, they can still contend on child rows. All write paths must align with the aggregate locking policy.

### Choosing FORCE_INCREMENT vs WRITE?

- Only need to protect the Order row in a short transaction without signaling a version change when the row doesn't change → WRITE may suffice.
- Need to protect the Order row **and** indicate that the aggregate changed so optimistic clients detect stale state → consider FORCE_INCREMENT.
- Do not need an exclusive pessimistic lock, yet want the root version incremented → consider `OPTIMISTIC_FORCE_INCREMENT`, with different trade-offs.

## 14. When modifying fields normally, WRITE can already bump version

For an entity with `@Version`:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

item.reserve(1);
```

When the entity is dirty and the managed update is flushed/committed, `@Version` is normally incremented per optimistic versioning semantics.

Thus, in this situation using `PESSIMISTIC_FORCE_INCREMENT` **does not necessarily provide a significant extra versioning benefit** if the root is already guaranteed to have a managed update.

`FORCE_INCREMENT` is especially meaningful when:

- No persistent fields of the root change.
- You want to protect a business operation belonging to the aggregate by bumping the root version.
- You need to signal to optimistic readers/clients that logical state changed.

Do not turn on `FORCE_INCREMENT` for every read operation because it can emit extra UPDATEs, causing write amplification and increased contention.

## 15. Comparing timelines on the same resource

Consider two transactions A and B accessing `InventoryItem #42`.

### Case where both A and B use READ

```text
A: PESSIMISTIC_READ #42 ──── holds lock ───── COMMIT
B: PESSIMISTIC_READ #42 ──── ?
```

If the DB supports compatible shared locks, B may also be granted a read lock. If not, B may wait. There is no portable global ordering to assert.

### A WRITE, B WRITE

```text
A: PESSIMISTIC_WRITE #42 ─── holds lock ──── COMMIT
B: tries PESSIMISTIC_WRITE #42 ────────────► wait/timeout
                                       after A finishes:
                                       acquires lock or fails
```

In typical DBs with row-level locking, two write operations on the same row cannot hold an exclusive row lock simultaneously.

### A FORCE_INCREMENT, B optimistic reader

```text
B: Reads PurchaseOrder version=7
A: FORCE_INCREMENT Order, commits new version
B: Uses version=7 to update/check
   → may encounter OptimisticLockException on version check
```

The benefit here is bridging **pessimistic coordination in transaction A** with **optimistic version checking in workflow B**.

### A WRITE, B plain SELECT

In MVCC systems, B can read the previously committed version. Do not treat plain SELECT results as proof that A is not holding a WRITE lock.

---

## 16. The transaction is the lifespan of a pessimistic lock

A pessimistic lock request **is not a lock permanently attached to the entity object**. It applies within the transaction in which the provider/database executes the request.

Example:

```java
em.getTransaction().begin();

Book book = em.find(
    Book.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

// Brief business processing.

em.getTransaction().commit(); // Transaction ends.
```

When database locks are released is governed by DB transaction completion/rollback semantics. Do not assume closing an EntityManager while arbitrarily leaving an active transaction is a valid way to hold or release locks.

### Why is a transaction needed?

Pessimistic locks must live long enough to protect the business decision. If each SELECT runs in its own transaction and commits immediately, the lock may be released before the subsequent UPDATE runs.

Structurally wrong:

```java
// Transaction A: only reads with lock then ends.
Book book = readWithPessimisticWrite(id);

// Separate Transaction B updates later.
updateBook(id, newTitle);
```

If `readWithPessimisticWrite` committed before `updateBook` started, the gap between them is no longer protected by the old lock.

Correct intent:

```text
Begin transaction
  ├─ Acquire lock
  ├─ Read state
  ├─ Validate business rules
  ├─ Apply managed changes
  └─ Commit/Rollback
End transaction
```

**Do not prolong a transaction just to wait for user input or call a slow external system.** In those cases, choose a different workflow/coordination mechanism.

## 17. `EntityManager.find` with a lock mode

JPA provides the overload:

```java
T entity = em.find(
    EntityClass.class,
    id,
    lockMode
);
```

Example:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Advantages:

- Clearly states the transaction needs a row lock immediately when loading the entity by ID.
- Well-suited for operations on a single known ID.
- No JPQL needed when looking up just one entity.

### What if the entity is already in the persistence context?

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id
);

// ... item is already managed ...

InventoryItem locked = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

The provider must still satisfy the appropriate lock mode request. However, calling `find` again does not mean it creates a new Java object or refreshes all fields. The identity map may keep the same representative.

When the entity was loaded before another transaction modified the DB, requesting a pessimistic lock on a versioned entity may trigger a version consistency check and throw an error rather than silently accepting stale state.

If the goal is to **re-read state** along with locking, consider `refresh(entity, lockMode)` per JPA semantics rather than assuming a second `find` always discards stale state.

## 18. `EntityManager.lock`: upgrading a lock request on a managed entity

When you already have a managed instance:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId
);

// After determining an update is needed:
em.lock(item, LockModeType.PESSIMISTIC_WRITE);
```

`lock()` asks the provider to apply the lock mode to the appropriate managed entity.

However, consider the window **before** the lock call: if the application already read state and made an important decision before locking, the decision may rest on stale data.

Questionable example:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id
);

boolean available =
    item.getAvailableQuantity() >= requested;

// Another transaction may change the data before lock.

em.lock(item, LockModeType.PESSIMISTIC_WRITE);

if (available) {
    item.reserve(requested);
}
```

This is a **check-then-lock** bug: `available` was computed from unprotected state. For a versioned entity, the provider might catch the stale version; still, do not rely on that instead of proper business ordering.

Better to lock before reading/validating, or refresh data under the lock when needed:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

if (item == null) {
    throw new IllegalArgumentException("Not found");
}

item.reserve(requested);
```

## 19. `refresh(entity, lockMode)`: re-reading state under lock

`EntityManager.refresh` has an overload accepting a lock mode:

```java
em.refresh(
    item,
    LockModeType.PESSIMISTIC_WRITE
);
```

When the entity is managed and the transaction is valid, this call expresses the intent to **reload state** and apply the appropriate lock mode.

Notes:

- `refresh()` can **overwrite unflushed local changes** on the entity.
- Do not call `refresh()` to "rescue" a transaction already marked rollback-only or after an exception.
- If the row was deleted, refresh can fail.
- Associations/cascade `REFRESH` may affect scope.
- Database isolation/cache policy still affects data visibility.

Careful example:

```java
em.getTransaction().begin();

InventoryItem item = em.find(
    InventoryItem.class, id
);

// Local state not yet modified.
em.refresh(item, LockModeType.PESSIMISTIC_WRITE);

// Now validate and apply business command.
item.reserve(requested);

em.getTransaction().commit();
```

If there is no reason to load beforehand, calling `find(..., PESSIMISTIC_WRITE)` from the start is usually simpler.

## 20. Queries with `setLockMode`

Not every use case looks up by ID. Entities returned by JPQL can be locked:

```java
TypedQuery<InventoryItem> query = em.createQuery(
    "SELECT i FROM InventoryItem i " +
    "WHERE i.sku = :sku",
    InventoryItem.class
);

query.setParameter("sku", sku);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);

InventoryItem item = query.getSingleResult();
```

Meaning:

- The query selects entities by condition.
- The provider must apply the lock mode to the resulting entities per appropriate semantics.
- SQL may include a locking clause or additional statements.

### What about scalar-only queries?

```java
TypedQuery<Long> query = em.createQuery(
    "SELECT COUNT(i) FROM InventoryItem i",
    Long.class
);
```

A scalar aggregate is not a managed entity result lockable via JPA `setLockMode`. Do not arbitrarily apply lock modes to any query expecting it to "lock the counted rows."

Per the JPA contract, improper lock mode usage on a query can throw `IllegalStateException` or another exception. If an invariant spans multiple rows, design locking/queries/constraints appropriate to the dataset actually needing protection.

## 21. Criteria API and pessimistic locking

You can build a SELECT with Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<InventoryItem> cq =
    cb.createQuery(InventoryItem.class);

Root<InventoryItem> root =
    cq.from(InventoryItem.class);

cq.select(root)
  .where(cb.equal(root.get("sku"), sku));

TypedQuery<InventoryItem> query =
    em.createQuery(cq);

query.setLockMode(
    LockModeType.PESSIMISTIC_WRITE
);

InventoryItem item = query.getSingleResult();
```

Division of responsibilities:

- `CriteriaBuilder` builds expressions.
- `CriteriaQuery` describes the SELECT.
- `Root` identifies the source entity.
- `TypedQuery.setLockMode` requests locking upon query execution.

**Criteria API does not make transactions or locks stronger than JPQL.** Locks only take effect according to the mode, database, and transaction.

## 22. Native SQL `FOR UPDATE` and JPA LockModeType

You can write native SQL carrying a specific locking clause:

```java
Query q = em.createNativeQuery(
    "SELECT id, version, sku, available_quantity " +
    "FROM inventory_items WHERE id = ? FOR UPDATE",
    InventoryItem.class
);
```

This example follows a dialect supporting `FOR UPDATE`. It is not automatically portable across all databases; SQL Server, PostgreSQL, MySQL, Oracle, and others differ in locking clauses and options.

Specifically:

- Hand-written native SQL bypasses the JPA `LockModeType` abstraction.
- Using `FOR UPDATE` on a query without an active transaction may release the lock immediately or be invalid depending on DB/transaction setup.
- If the query returns already-managed entities, the context may hold stale state requiring consistency/refresh attention.
- `NOWAIT`, `SKIP LOCKED`, and vendor-specific hints are not portable native syntax in JPA.

If the application primarily uses JPA, prefer `find(..., lockMode)` or `query.setLockMode(...)` when they accurately express the need and the provider supports them. Only use custom native syntax when consciously accepting dialect coupling and testing it.

## 23. Controlling wait time with the lock timeout hint

If one transaction holds a WRITE lock too long, another transaction may wait. JPA defines the common hint:

```java
"jakarta.persistence.lock.timeout"
```

Example:

```java
Map<String, Object> hints = new HashMap<>();

hints.put(
    "jakarta.persistence.lock.timeout",
    3000
);

InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
```

The value is expressed in **milliseconds** per the API/hint. In older JPA applications, the name may be `javax.persistence.lock.timeout`.

Or on a query:

```java
TypedQuery<InventoryItem> query = em.createQuery(
    "SELECT i FROM InventoryItem i WHERE i.id = :id",
    InventoryItem.class
);

query.setParameter("id", id);
query.setLockMode(
    LockModeType.PESSIMISTIC_WRITE
);

query.setHint(
    "jakarta.persistence.lock.timeout",
    3000
);

InventoryItem item = query.getSingleResult();
```

### A hint is not a guarantee every database complies exactly

- Not every provider/database supports the lock timeout hint in all situations.
- Some databases only support statement/session-level timeouts or have coarser granularity.
- Value `0` is commonly used to express no-wait intent; verify provider/dialect.
- Actual timing may be affected by transaction, statement, driver, or database timeouts.
- Unsupported hints may be ignored per contract.

Do not pick a small number and assume a transaction is **guaranteed** to terminate after exactly that many milliseconds across every DB.

## 24. Two exception types for lock failures

JPA distinguishes important failure scenarios:

### `LockTimeoutException`

Typically indicates a lock acquisition failure that only **rolls back the statement** (not necessarily marking the entire transaction rollback-only).

```java
catch (LockTimeoutException ex) {
    // A lock request timed out.
}
```

### `PessimisticLockException`

Typically indicates a lock acquisition failure leading to a **transaction-level rollback**.

```java
catch (PessimisticLockException ex) {
    // Lock failure affects the transaction.
}
```

However, real systems can also encounter:

- `PersistenceException` or `RollbackException` wrapping the cause.
- Database deadlock/serialization errors.
- Driver-specific SQL exceptions.
- Spring `PessimisticLockingFailureException` or `CannotAcquireLockException`.
- Transaction timeouts separate from lock timeouts.
- `OptimisticLockException` when a versioned entity is stale at lock time.

### Can you continue the transaction after LockTimeoutException?

The specification distinguishes statement-level and transaction-level failures, but deciding whether to retry within the same transaction requires checking the **actual transaction status**, database, provider, and business logic. Many systems choose to roll back the entire unit of work and retry in a new transaction for simplicity and safety.

Do not assume a `LockTimeoutException` always allows continuing remaining steps without harming invariants; nor should you lump every lock error into "someone modified the data."

## 25. `OptimisticLockException` can still occur with pessimistic locks

It may seem contradictory: if you requested `PESSIMISTIC_WRITE`, why would an optimistic conflict occur?

With a `@Version` entity, the JPA provider may verify consistency between the version of the entity already managed in the persistence context and the database version when applying a pessimistic lock. If the instance is stale because another transaction updated it, the provider may detect a version mismatch.

Example:

```java
Book book = em.find(Book.class, id);

// Another transaction updates Book and commits.

em.lock(
    book,
    LockModeType.PESSIMISTIC_WRITE
);
```

If `book` holds an older version, acquiring a pessimistic lock does not necessarily permit ignoring the stale version and overwriting it. `OptimisticLockException` may occur.

Distinguish between:

- **Lock wait failure:** contention prevented acquiring the database lock in time.
- **Optimistic version mismatch:** the entity carries a version no longer matching the DB.
- **Serialization/deadlock failure:** database rejected a transaction schedule.
- **Not found:** row does not exist during lookup, returning null or an error per API.

A method using pessimistic locking can fail for several reasons, not just `PessimisticLockException`.

## 26. Why does a READ lock not protect against phantom reads?

A **non-repeatable read** occurs when a row already read changes value between two reads.

A **phantom read** occurs when re-running a conditional query yields a different set of matching rows because another transaction inserted or deleted rows.

Example:

```sql
SELECT *
FROM reservations
WHERE room_id = 42
  AND reserved_date = '2026-11-20';
```

If the result is empty, the transaction has no **existing row** to lock in the usual sense. Another transaction can INSERT a new reservation matching that predicate, depending on DB isolation and lock strategy.

`PESSIMISTIC_READ` or `PESSIMISTIC_WRITE` on a specific entity **does not automatically prevent phantom rows in every query**.

### How to protect a "no row exists" condition

You may need:

- A database unique constraint, e.g. `UNIQUE(room_id, reserved_date)`.
- Locking an existing parent/guard row.
- Serializable isolation or range/predicate locks when supported by the DB.
- Atomic conditional INSERT/UPDATE.
- Resource-based transaction scheduling/queueing.

**Do not lock an arbitrary row and believe every row matching a query predicate is locked.**

## 27. Locking an entity does not mean locking the whole object graph

Example:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE
);
```

An Order may reference:

- `OrderLines`.
- `Customer`.
- `Payments`.
- `Addresses`.

Do not deduce that rows of all those entities are locked with the same mode.

JPA has rules on locking scopes and provider mappings; by default many cases focus on the locked entity's row and certain tables composing that entity's state, without automatically locking every relationship to other entities.

If a business invariant depends on multiple rows, identify **which rows need protection** and choose an appropriate lock ordering, constraints, or aggregate root coordination.

In particular, `PESSIMISTIC_FORCE_INCREMENT` on an Order root intends to bump the root version; it **does not automatically grant exclusive locks on each `OrderLine` row**.

## 28. `PessimisticLockScope.NORMAL` and `EXTENDED`

JPA has the concept of locking scope:

```java
PessimisticLockScope.NORMAL
PessimisticLockScope.EXTENDED
```

Which can be passed via hint:

```java
Map<String, Object> hints = new HashMap<>();

hints.put(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
```

This requests an extended scope per JPA semantics for cases involving association tables or element collections.

However:

- `EXTENDED` does not recursively lock the entire entity graph.
- Rows of related entities are not automatically locked merely because an object association exists in the Java graph.
- Some providers/databases have limited support or ignore parts of the hint.
- Locking a join table can differ from locking target entity rows.
- If business logic relies on exact behavior, integration tests are required.

### Does NORMAL mean secondary tables are not locked?

Do not oversimplify. An entity can be mapped across joined inheritance or secondary tables; the spec defines which parts of entity state must be protected under NORMAL scope. SQL execution may span multiple tables. What must not be inferred is that all related entities are automatically locked.

## 29. Pessimistic locking and database isolation levels

Lock mode and isolation level are two separate dimensions:

| Concept | What it controls |
| --- | --- |
| `LockModeType.PESSIMISTIC_*` | Lock request on an entity/query inside a transaction |
| READ COMMITTED | Rules for reading committed data |
| REPEATABLE READ | Database repeatable-read guarantees per implementation |
| SERIALIZABLE | Strongest isolation level per DB semantics |
| MVCC | How the DB maintains and serves snapshot versions |
| DB constraints | Enforcing certain invariants independently of application code |

Some databases implement READ COMMITTED via snapshots/MVCC, while others rely more on shared locks. Therefore:

- With `PESSIMISTIC_WRITE`, plain SELECTs can still read committed snapshots.
- With `PESSIMISTIC_READ`, the provider must uphold JPA semantics even if the DB lacks a shared-lock primitive.
- Lock modes do not automatically turn the whole transaction into SERIALIZABLE.
- Do not assume row locks prevent phantom reads across all predicates.
- To verify correctness, know the actual isolation level, DB engine, and transaction schedule.

Do not take a PostgreSQL example and apply it verbatim to MySQL/InnoDB, SQL Server, or Oracle without checking the dialect.

## 30. Deadlock: locking with the right mode can still fail

Suppose A and B need to modify two `InventoryItem`s #1 and #2.

```text
Transaction A                            Transaction B
WRITE lock Item 1                        WRITE lock Item 2
      │                                        │
Tries WRITE lock Item 2                  Tries WRITE lock Item 1
      │                                        │
A waits for B                            B waits for A
      └────────────── deadlock ────────────────┘
```

Databases usually detect deadlocks and pick one transaction as a victim to roll back. The specific exception can be a lock, transaction, or database error.

### Prevention

1. **Lock in a consistent order**, e.g., always ascending ID.
2. Keep transactions short.
3. Avoid slow network API calls while holding locks when avoidable.
4. Avoid bulk-locking rows via queries without a clear plan.
5. Use reasonable timeouts and error handling.
6. Use indexes on locking conditions to minimize scanned/locked rows.
7. Ensure all code paths contending on the same resources obey the ordering rule.

Example:

```java
List<Long> sortedIds = requestedIds.stream()
    .distinct()
    .sorted()
    .toList();

for (Long id : sortedIds) {
    InventoryItem item = em.find(
        InventoryItem.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (item == null) {
        throw new IllegalArgumentException("Missing item " + id);
    }
}
```

This is a deadlock-reduction strategy; it does not eliminate all deadlocks caused by indexes, foreign keys, triggers, or other transactions using a different order.

## 31. Do not hold locks while waiting on external operations

An anti-pattern:

```java
@Transactional
public void checkout(Long itemId) {
    InventoryItem item = em.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );

    paymentProvider.chargeCard(); // May take several seconds.

    item.reserve(1);
}
```

Problems:

- The row lock waits on an external network call.
- Other requests are blocked.
- The transaction holds a connection for a long time.
- Timeouts, deadlocks, and pool exhaustion easily occur.
- If payment succeeds and the DB rolls back, the external side effect is not automatically undone.

### Alternative designs

Depending on business requirements:

- Short reservation in a database transaction with an expiry.
- Idempotent payment workflow.
- Transactional outbox to send events after commit.
- Saga/compensation when multiple systems are involved.
- Conditional `PENDING`/`CONFIRMED` states.
- Per-resource queueing in high-contention systems.

Pessimistic locking solves part of **DB concurrency**; it cannot turn a transaction spanning multiple external services into an atomic operation.

## 32. Spring `@Transactional` with pessimistic locks

In Spring, transactions are typically framework-managed:

```java
@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserve(Long id, int quantity) {
        InventoryItem item = em.find(
            InventoryItem.class,
            id,
            LockModeType.PESSIMISTIC_WRITE
        );

        if (item == null) {
            throw new IllegalArgumentException("Not found");
        }

        item.reserve(quantity);
    }
}
```

Here the Spring transaction interceptor commits/rolls back after the method completes. Do not manually call `em.getTransaction().begin()` or `commit()` on a container-managed JTA/transaction-scoped EntityManager when the framework owns the transaction.

### Self-invocation can bypass the transaction

In proxy-based Spring `@Transactional`, calling an annotated method on the **same instance** via `this.method()` may bypass the proxy, meaning the expected transaction boundary may not exist.

Calling a pessimistic lock without an active/joined transaction can cause JPA to throw `TransactionRequiredException`.

Place transactions on service entrypoints invoked through a Spring proxy or use explicit programmatic transactions where appropriate.

### `readOnly = true` does not replace a READ lock

Spring's `@Transactional(readOnly = true)` describes transaction intent and can affect provider flush behavior. It **does not automatically request `PESSIMISTIC_READ` on every query**.

Likewise, `PESSIMISTIC_READ` does not mean the transaction must be declared `readOnly = true`. They are two distinct concepts.

## 33. Spring Data JPA `@Lock`

A repository can declare a lock mode:

```java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query(
        "SELECT i FROM InventoryItem i " +
        "WHERE i.sku = :sku"
    )
    Optional<InventoryItem> findBySkuForUpdate(
        @Param("sku") String sku
    );
}
```

Spring Data JPA's `@Lock` sets a JPA lock mode on a repository query. It is not a standard Jakarta Persistence annotation for arbitrary repository methods.

The caller needs a transaction:

```java
@Transactional
public void reserveBySku(String sku, int quantity) {
    InventoryItem item = repository.findBySkuForUpdate(sku)
        .orElseThrow();

    item.reserve(quantity);
}
```

If a repository query is called outside a transaction, it may fail or release the lock prematurely depending on transaction setup. Do not assume a repository annotation creates an entire business transaction protecting read–write.

### Query hints for timeouts

Spring Data can apply `@QueryHints` to pass provider/JPA query hints. Still, the hint namespace and whether the DB enforces the timeout must be verified.

## 34. Unexpected transaction propagation cases

In Spring, a service may do:

```java
@Transactional
public void outer() {
    innerService.lockAndUpdate();
}
```

If `innerService.lockAndUpdate` joins the same transaction (`REQUIRED` by default), locks generally live until the **outer transaction** finishes, not when the inner method returns.

With `REQUIRES_NEW`, an independent transaction may exist, changing lock hold/release timing and visibility. If the outer transaction holds a row lock that the inner transaction tries to lock, there is a risk of waiting/timeout within the very same business flow.

Thus, when debugging "why is the lock held so long?", examine:

- The actual transaction boundary.
- Propagation of parent/child methods.
- Call paths through the Spring proxy.
- Transaction timeout.
- When commit/rollback actually executes.
- Whether external calls sit between locking and commit.

**Lock lifetime follows the transaction**, not the repository method name.

## 35. How does pessimistic locking differ from flush?

`em.flush()` synchronizes pending changes from the persistence context to the DB.

`em.lock(item, PESSIMISTIC_WRITE)` requests database locking semantics.

The two operations do not replace each other.

Example:

```java
em.getTransaction().begin();

InventoryItem item = em.find(
    InventoryItem.class, id
);

item.reserve(1);

em.flush(); // Writes UPDATE, but was not an explicit
            // pessimistic lock request from read time.

em.getTransaction().commit();
```

If another transaction already read the quantity earlier, merely flushing at the end can still result in conflict depending on versioning and SQL. To protect read-modify-write with a pessimistic lock, acquire the lock **before checking and deciding**.

Conversely:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

does not automatically commit pending changes on other entities. Locking coordinates concurrency; flush/commit manage writing and confirming the transaction.

## 36. FORCE_INCREMENT is not commit

With:

```java
em.getTransaction().begin();

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);

em.getTransaction().rollback();
```

If the transaction rolls back cleanly, version increments made in that transaction are not durably committed. However, the Java object `order` may hold in-memory state/version no longer matching the database after rollback.

**Database rollback does not automatically revert all mutations on Java objects.** After a rollback, do not reuse managed/detached objects from the failed transaction as the source of saved state. Use a fresh transaction/context when re-reading.

This also explains why calling `FORCE_INCREMENT` and printing `order.getVersion()` before commit does not prove the new version has been persisted.

## 37. FORCE_INCREMENT and an entity with no field modifications

An important test:

1. Read committed version `V` of a `PurchaseOrder`.
2. Transaction A acquires `PESSIMISTIC_WRITE` and commits without modifying fields.
3. Read version after A; **WRITE does not force a version bump**.
4. Transaction B acquires `PESSIMISTIC_FORCE_INCREMENT` and commits without modifying fields.
5. Read version after B; the version must reflect an increment per supported semantics.

This demonstrates the real difference between WRITE and FORCE_INCREMENT.

Do not assert strictly that version equals `V+1` if the provider uses timestamps or a different versioning strategy. For a numeric `Long` on a supporting provider, you can assert the new value is greater than or different from before per the test contract.

## 38. Pessimistic locks on multi-entity queries

Example:

```java
List<InventoryItem> items = em.createQuery(
    "SELECT i FROM InventoryItem i " +
    "WHERE i.availableQuantity > 0 " +
    "ORDER BY i.id",
    InventoryItem.class
).setLockMode(LockModeType.PESSIMISTIC_WRITE)
 .setMaxResults(20)
 .getResultList();
```

Things to examine:

- Which rows are actually locked?
- Does the database lock rows during scanning before applying LIMIT?
- Is there an appropriate index?
- Does the provider emit follow-on locking SQL due to dialect/joins/pagination?
- Is lock ordering stable across workers?
- Could one transaction accidentally lock too many rows?
- Does the query behavior change when rows are locked by another transaction?

**Do not assume `setMaxResults(20)` guarantees the database ever locks strictly 20 rows under every query plan.**

If the use case is a worker queue, many DBs have `SKIP LOCKED`/`NOWAIT` extensions, though JPA provider support varies and is not portable. Do not describe ordinary `PESSIMISTIC_WRITE` as though it always "automatically skips locked rows."

## 39. Pessimistic locking and pagination

A listing screen might only need to view one page of data. Using pessimistic locks on a page query:

```java
query.setFirstResult(page * size);
query.setMaxResults(size);
query.setLockMode(LockModeType.PESSIMISTIC_READ);
```

can lock many rows during processing and create contention with writers. If the goal is merely rendering a list, prefer suitable transactions/isolation and DTO projections instead of holding row locks.

If the goal is "claiming jobs" from a queue, ordered locking + pagination is a separate workflow requiring attention to:

- Multiple workers.
- Ordering and fairness.
- Lock timeouts.
- `SKIP LOCKED` vendor behavior.
- Transaction length.
- Retries and idempotency.
- Unique claim status/lease.

A UI page read and a job-claim operation should not default to the same fetch/lock strategy.

## 40. Locking multiple entity types or instances

Suppose transferring money between two Accounts:

```java
Account source = em.find(
    Account.class, sourceId, LockModeType.PESSIMISTIC_WRITE
);

Account target = em.find(
    Account.class, targetId, LockModeType.PESSIMISTIC_WRITE
);
```

If another transaction transfers in the opposite direction, it may lock target before source and lead to a deadlock.

One way to enforce ordering:

```java
Long firstId = Math.min(sourceId, targetId);
Long secondId = Math.max(sourceId, targetId);

Account first = em.find(
    Account.class, firstId, LockModeType.PESSIMISTIC_WRITE
);

Account second = firstId.equals(secondId)
    ? first
    : em.find(
        Account.class, secondId, LockModeType.PESSIMISTIC_WRITE
    );
```

Afterward, resolve source/target roles by IDs, check balances, and update within the same transaction.

**Avoid mixing lock order based on request argument order**, because A→B and B→A invert each other. With multiple row types, agree on an ordering convention across entity types, not just sorting IDs within a single table.

## 41. Other write paths must also respect the invariant

Suppose service A uses pessimistic WRITE to reserve stock:

```java
InventoryItem item = em.find(
    InventoryItem.class, id, LockModeType.PESSIMISTIC_WRITE
);
item.reserve(1);
```

Meanwhile service B executes native SQL:

```sql
UPDATE inventory_items
SET available_quantity = available_quantity - 1
WHERE id = ?;
```

A standard DB still coordinates row locks for UPDATEs on the same row, yet B's SQL might **skip checking `quantity > 0`**, bypass domain methods, fail to increment `@Version` per JPA, and skip audit policies.

Therefore, pessimistic locking in one code path **does not by itself prove all invariants hold**. You need:

- DB constraints.
- Appropriate SQL conditional updates.
- Consistent transaction boundaries.
- Versioning if optimistic consumers exist.
- Domain validations.
- Audits/integration tests.
- Control over batch jobs and external writers.

Similarly, `FORCE_INCREMENT` on the root does not automatically protect child rows if another service edits children while ignoring the aggregate rule.

## 42. Locking and the first-level cache

`EntityManager` maintains a single representative for the same persistent identity in the persistence context.

```java
InventoryItem a = em.find(
    InventoryItem.class, id
);

InventoryItem b = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

Normally `a == b` for the same managed entity identity. The provider can execute SQL to satisfy the lock requirement while returning the same Java object.

Do not think `find(..., lockMode)` is a "SELECT that always fetches fresh state" bypassing the identity map entirely.

If the entity is already stale:

- The provider may check the version on lock and throw `OptimisticLockException`.
- If you need to reload state per contract, consider `refresh(entity, lockMode)` when transaction/entity state is valid.
- Do not keep using a context that experienced a concurrency exception or rollback-only state.

Locking a row in the database does not automatically fix previously created detached Java objects or DTOs.

## 43. Locking and the second-level cache

If the provider has a second-level cache, regular reads may serve from cache. However, pessimistic locking requires coordination with database locking/consistency; the provider must handle it appropriately and may need to hit the DB to acquire the lock.

Do not assume:

- An entity sitting in the second-level cache means a lock has been granted.
- `em.clear()` clears the entire second-level cache.
- Locking in one transaction automatically invalidates an application's DTO cache.
- The query cache always coordinates properly with native SQL run by another application.

If a batch job outside the ORM updates rows, cache invalidation and versioning must be designed separately. When testing concurrency, check whether the second-level cache is enabled and masking read SQL.

## 44. TransactionRequiredException and misuse errors

Pessimistic locking operations usually require an active transaction that the persistence context is joined to.

Wrong example:

```java
EntityManager em = emf.createEntityManager();

InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

// Did not begin a transaction.
```

Depending on API/provider, this may throw `TransactionRequiredException`.

Other mistakes:

- Calling `em.lock` on a detached entity → may throw `IllegalArgumentException`.
- Calling an inappropriate lock mode on a scalar query → `IllegalStateException` per applicable contract.
- Provider/database does not support the locking request → exception or fallback per semantics.
- Row does not exist → `find` returns null (no row to lock).
- Lock timeout/deadlock → exceptions per transaction-level failure.
- Stale versioned entity → may throw `OptimisticLockException`.
- Transaction already rollback-only → subsequent operations may fail.

Do not catch everything and return "item not found," because a lock failure differs from a missing entity in business terms.

## 45. Exception handling and rollback

A resource-local transaction template:

```java
EntityManager em = emf.createEntityManager();

try {
    em.getTransaction().begin();

    InventoryItem item = em.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (item == null) {
        throw new IllegalArgumentException("Item not found");
    }

    item.reserve(quantity);

    em.getTransaction().commit();
} catch (RuntimeException failure) {
    if (em.getTransaction().isActive()) {
        try {
            em.getTransaction().rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }

    throw failure;
} finally {
    em.close();
}
```

This pattern rolls back if the transaction is active and ensures `EntityManager` is closed. It does not by itself classify lock timeouts, deadlocks, optimistic mismatches, or constraint failures. At an outer layer, an exception translator or service policy can map errors to:

- Conflict/Retryable error (per contract).
- "Resource is currently busy, try again" on lock wait timeout.
- Concurrency conflict on version mismatch.
- Validation error on insufficient stock.
- Internal error if the provider/database does not support the configuration.

Do not automatically retry every lock error. If the transaction already caused external side effects, retrying can duplicate them; idempotency is required.

## 46. Is retrying after a lock timeout different from retrying after an optimistic conflict?

Yes.

### Lock timeout

Usually means the lock could not be acquired within the supported time/scope. Retrying after backoff in a **new transaction** may succeed once the other transaction finishes.

You must still check the new state because inventory/reservations may have changed.

### Optimistic conflict

Usually means the transaction used a stale version. You must re-read the new version and determine whether the business intent is still valid. Blindly retrying to write an old value can cause a business-level lost update.

### Deadlock

The database chose to roll back one transaction. Retrying may be appropriate if the operation is idempotent and lock order/transaction size are improved. Do not just loop infinitely without addressing the root contention.

### Do not retry with the same failed EntityManager

After a transaction has rolled back or been marked rollback-only, do not reuse the managed graph from the failed attempt to make business decisions. Create a new transaction/context and re-read state.

## 47. A bounded retry strategy

Conceptual example:

```java
public void reserveWithRetry(
        EntityManagerFactory emf,
        Long itemId,
        int quantity,
        int maxAttempts) {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException("Invalid maxAttempts");
    }

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            InventoryItem item = em.find(
                InventoryItem.class,
                itemId,
                LockModeType.PESSIMISTIC_WRITE
            );

            if (item == null) {
                throw new IllegalArgumentException("Not found");
            }

            item.reserve(quantity);
            em.getTransaction().commit();
            return;
        } catch (RuntimeException failure) {
            if (em.getTransaction().isActive()) {
                try {
                    em.getTransaction().rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }

            if (!isRetryableLockFailure(failure)
                    || attempt == maxAttempts) {
                throw failure;
            }

            // Can apply backoff/jitter in the retry layer outside the transaction.
        } finally {
            em.close();
        }
    }
}
```

`isRetryableLockFailure` is an application helper that must inspect the exception chain and provider-specific translation. The code only illustrates **a new transaction per attempt**.

In a real system, add:

- Idempotency key for the reservation command.
- Total retry time cap.
- Backoff/jitter outside the transaction.
- Contention logging/metrics.
- Do not retry business validations like insufficient stock.
- Do not produce external DB-external side effects before commit.
- Distinguish optimistic version conflicts from lock acquisition failures.

## 48. Basic test: locking in a valid transaction

An integration test using `EntityManagerFactory`:

```java
@Test
void canAcquireWriteLockOnExistingItem() {
    Long id = seededItemId;

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        InventoryItem item = em.find(
            InventoryItem.class,
            id,
            LockModeType.PESSIMISTIC_WRITE
        );

        assertNotNull(item);
        assertEquals(id, item.getId());

        item.reserve(1);

        em.getTransaction().commit();
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }
}
```

Fixture `seededItemId` must be created in an already-committed transaction. This test confirms the API is supported at a basic level by the provider/database. It **does not yet test contention** between two transactions.

After commit, re-read using a fresh `EntityManager` to assert quantity and version if needed.

## 49. Concurrency test: two transactions contending for a WRITE lock

A properly targeted test requires **two independent database transactions**. Implementation can use two Java threads, each with its own `EntityManager`. Do not share one `EntityManager` across threads because `EntityManager` is not thread-safe.

Model:

```text
Main/test thread                    Worker thread
       │                                 │
Begin Tx A                               │
Get PESSIMISTIC_WRITE #42                │
Signal A_HAS_LOCK                        │
       │                           Begin Tx B
       │                           Attempt PESSIMISTIC_WRITE #42
       │                                 │
       │                           Block / timeout (per DB)
Commit Tx A                              │
       │                           Acquire or fail
       │                           Commit/Rollback Tx B
       ▼                                 ▼
Verify final DB state with fresh EntityManager
```

A harness can use `ExecutorService` and `CountDownLatch`, but **do not use a latch that makes A wait for B to finish while B is waiting on A's lock**, because the test itself would deadlock.

### Harness pseudocode

```java
EntityManager emA = emf.createEntityManager();

ExecutorService pool =
    Executors.newSingleThreadExecutor();

CountDownLatch workerStarted =
    new CountDownLatch(1);

try {
    emA.getTransaction().begin();

    emA.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );

    Future<String> future = pool.submit(() -> {
        EntityManager emB = emf.createEntityManager();

        try {
            emB.getTransaction().begin();

            workerStarted.countDown();

            emB.find(
                InventoryItem.class,
                itemId,
                LockModeType.PESSIMISTIC_WRITE
            );

            emB.getTransaction().commit();
            return "acquired";
        } catch (RuntimeException failure) {
            if (emB.getTransaction().isActive()) {
                emB.getTransaction().rollback();
            }
            return "failed: " + failure.getClass().getName();
        } finally {
            emB.close();
        }
    });

    assertTrue(workerStarted.await(5, TimeUnit.SECONDS));

    // Do not wait for future to complete while holding A's lock.
    emA.getTransaction().commit();

    String outcome = future.get(10, TimeUnit.SECONDS);

    assertNotNull(outcome);
    // Specific assertions on blocking/timeout must align
    // with DB isolation, provider, and lock-timeout config.
} finally {
    if (emA.getTransaction().isActive()) {
        emA.getTransaction().rollback();
    }

    emA.close();
    pool.shutdownNow();
}
```

This example exercises two transactions accessing the same row with locking modes, yet **does not prove exactly how many milliseconds B blocked**. For strict timing tests, add a signal after acquisition, a specific timeout contract, isolation control, and a real DB supporting locking semantics.

Do not run concurrency tests on an in-memory/single-connection mock database if it does not reflect how production handles row locks.

## 50. Testing READ and WRITE must fit the objective

If you want to verify multiple `PESSIMISTIC_READ`s can run concurrently:

- Assert this only when the real DB/provider has documented **shared-lock compatibility**.
- Do not treat it as a portable JPA requirement across all DBs.
- If the provider must use an exclusive lock to guarantee READ semantics, two READs may contend.

If the goal is to verify WRITE protects updates:

1. Seed an `InventoryItem` with `quantity=1`.
2. Run two `reserve(1)` transactions on a controlled timeline.
3. Both code paths acquire a WRITE lock before checking quantity.
4. Only one transaction is allowed to reserve successfully; the later one observes `quantity=0` and gets a business validation failure, or fails on timeout.
5. Check that database quantity is non-negative and committed reservations match.

**That is a more valuable business integration test than simply asserting SQL `FOR UPDATE` appears in logs.** SQL syntax and scheduling can differ, while the inventory invariant must hold.

## 51. Testing FORCE_INCREMENT: lock only, no field mutation

A characteristic test:

```java
@Test
void forceIncrementChangesVersionWithoutFieldMutation() {
    Long id = seededVersionedOrderId;

    Long before = readCommittedVersion(id);

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        PurchaseOrder order = em.find(
            PurchaseOrder.class,
            id,
            LockModeType.PESSIMISTIC_FORCE_INCREMENT
        );

        assertNotNull(order);

        // Do not change status or any field.

        em.getTransaction().commit();
    } finally {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
        em.close();
    }

    Long after = readCommittedVersion(id);

    assertNotNull(after);
    assertNotEquals(before, after);
}
```

`readCommittedVersion` is a helper using a **new EntityManager after the transaction** to read the version, rather than reading from the old managed object. With a numeric `Long` version, you can normally assert `after > before`; the exact test contract depends on provider/version strategy.

### Comparison with WRITE

Write a similar test using only `PESSIMISTIC_WRITE` without modifying fields. In that case, **a version increment is not required**. The goal of the test is to prove the difference in version-semantics requirements.

## 52. Testing timeouts and exception classification

A dedicated test:

1. Transaction A holds a WRITE lock.
2. Transaction B requests a WRITE lock with a timeout hint.
3. B may throw a lock timeout/pessimistic exception depending on provider/DB.
4. B rolls back/cleans up.
5. A commits or rolls back.
6. Re-read with a fresh EntityManager to verify DB consistency.

Do not use:

```java
assertThrows(
    LockTimeoutException.class,
    () -> acquireWithTimeout()
);
```

as an absolute portable assertion across all databases. The provider may not support exact timeout hints or the DB may classify it as a transaction-level failure. For tests tied to a production stack, assert against the exception translator and bounded duration per the verified contract.

### Why avoid fixed sleeps?

`Thread.sleep(100)` to "make sure B is locked" causes flaky tests under CI load. Use latches/barriers and an explicit schedule to coordinate when A has locked before B starts trying, then measure behavior against DB expectations.

## 53. Does WRITE lock guarantee inventory count is always right?

Not if another write path violates business rules.

Example:

```sql
UPDATE inventory_items
SET available_quantity = -100
WHERE id = 42;
```

Another transaction holding a lock cannot prevent buggy code run after the lock is released. So in addition to locking:

- Domain methods must validate requested amounts.
- Database CHECK constraints must protect minimum values.
- Other workers must use proper transactions.
- If reservation records exist, constraints/idempotency keys are required.
- If optimistic clients exist, versions must be updated properly.
- Atomic conditional UPDATEs can be used for high throughput.

Pessimistic locking is a concurrency coordination tool; **it does not replace schema constraints and business rules**.

## 54. Do you need to lock every important data read?

No. A statistics dashboard does not need WRITE locks on 10,000 records just to display counts. An ordinary GET API also generally does not need READ locks on every entity.

Choose a strategy by asking:

| Question | Direction |
| --- | --- |
| Only displaying committed data, tolerating changes between requests? | Regular query + DB isolation/DTO |
| Need to read a stable entity within a transaction, no intent to modify the row? | Consider `PESSIMISTIC_READ` |
| Reading a row then checking and updating in the same transaction, high contention? | Consider `PESSIMISTIC_WRITE` |
| Need WRITE lock and must signal change via root version even if root is not dirty? | `PESSIMISTIC_FORCE_INCREMENT` |
| Low contention, retries after conflicts are acceptable? | `@Version`/optimistic locking may be better |
| Only need to atomically decrement a quantity? | Conditional UPDATE may be simpler |
| Need to prevent duplicate booking when row doesn't exist yet? | Unique constraint/guard row/serializable policy |
| Multi-worker queue needing to claim jobs? | DB-specific `SKIP LOCKED`/lease strategy when appropriate |

No single mode fits every situation; the choice depends on the business invariant and workload.

## 55. An important rule: the "lock → read → decide → write" order

Dangerous pattern:

```text
Read state
Perform expensive calculations
Acquire lock
Write based on old state
Commit
```

Even though a lock is eventually acquired, the decision relied on pre-lock data.

Easier-to-reason-about pattern:

```text
Begin transaction
Acquire appropriate lock
Read/refresh authoritative state
Validate against current state
Apply domain change
Commit
Release lock
```

If a workflow has expensive computations, precompute the parts **independent of mutable state**, then acquire the lock, re-read, and verify prerequisites before committing.

Do not hold locks throughout long computations if you can shrink the critical section while preserving business correctness.

## 56. Multiple transactions using FORCE_INCREMENT can cause contention

Suppose a dashboard queries Order using `FORCE_INCREMENT` "to be sure it's the latest":

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
```

If thousands of GET calls do this simultaneously, it can:

- Acquire exclusive locks.
- Increment versions despite no business change.
- Cause transaction contention.
- Cause optimistic clients to hit false business conflicts frequently.
- Increase SQL writes/WAL/replication traffic.
- Trigger more frequent cache invalidations.

**`FORCE_INCREMENT` is an operation with a side effect on the version**, not a free "highest-reliability read" mode.

For GET requests, use appropriate queries/isolation/ETag policies instead of always bumping versions.

## 57. Locking on graphs and ordering child operations

Suppose two services edit the same Order:

```text
Service A:
  lock Order
  update OrderLine A

Service B:
  update OrderLine B
  lock Order
```

Even though both eventually lock Order, differing order can cause deadlocks or let one service alter a child before protecting the root.

If an aggregate invariant requires a root lock:

1. Always acquire the root lock before child changes.
2. Define a common lock order.
3. Verify the child belongs to the right root.
4. Check versions/constraints.
5. Keep transactions short.
6. If using `FORCE_INCREMENT`, do not ignore optimistic policies on clients.
7. Do not allow direct child write paths to bypass the coordinator arbitrarily.

That is an **application convention**, not a JPA rule automatically enforced across mapped associations.

## 58. Common misconceptions

### Misconception 1: READ means all other transactions still read in parallel

Not portable. Providers may use a stronger lock than a shared lock on DBs lacking suitable shared locking.

### Misconception 2: WRITE blocks all other SELECTs

False in many MVCC DBs. Plain SELECTs can read committed snapshots.

### Misconception 3: FORCE_INCREMENT is just an alias for WRITE

No. `FORCE_INCREMENT` also requires incrementing the version of a `@Version` entity.

### Misconception 4: Using FORCE_INCREMENT on an unversioned entity still bumps a "virtual version"

No portable JPA mechanism exists for this. Use a versioned entity.

### Misconception 5: Acquire WRITE lock and commit in method A, then method B's update is still protected

The lock lives inside transaction A. After commit, the lock has generally been released.

### Misconception 6: `flush()` is equivalent to `lock()`

Flush synchronizes pending changes; lock requests concurrency protection. The two APIs serve different purposes.

### Misconception 7: Locking the root automatically locks all collections/child entities

No. Lock scope and association mappings must be analyzed; `EXTENDED` does not mean recursive whole-graph locking either.

### Misconception 8: Locking one row prevents others from INSERTing new rows matching the predicate

Does not guarantee phantom prevention. Appropriate constraints, guard rows, or isolation/locking strategies are needed.

### Misconception 9: `@Transactional(readOnly = true)` means PESSIMISTIC_READ

No. That is a Spring transaction hint; it does not set a JPA `LockModeType`.

### Misconception 10: `PESSIMISTIC_READ` is always enough for read-modify-write

Not ideal. Shared lock upgrades can cause deadlocks and still require an exclusive write. Usually choose WRITE from the start when intending to update.

### Misconception 11: Lock timeout hints are enforced precisely by every DB

No. Providers/dialects may ignore or apply them differently.

### Misconception 12: Every lock failure is `PessimisticLockException`

No. There are `LockTimeoutException`, optimistic version mismatches, and deadlock/serialization/provider exceptions.

### Misconception 13: FORCE_INCREMENT bumps the version immediately at the Java getter

Increment/sync timing depends on the provider; check after commit with a fresh context.

### Misconception 14: Native SQL UPDATE automatically respects `@Version`

No. Native DML must explicitly include version predicates/increments if required by the domain.

### Misconception 15: A lock acquired once can be held across the next HTTP request

Should not be attempted; locks belong to database transactions, not DTO objects or HTTP sessions.

### Misconception 16: Using WRITE locks guarantees zero deadlocks

False. Two transactions locking multiple rows in different orders can still deadlock.

### Misconception 17: Once concurrency locking is in place, constraints aren't needed

No. DB constraints and invariants remain an important layer of data protection.

### Misconception 18: An EntityManager can be shared between two threads to test locking

No. `EntityManager` is not thread-safe; each transaction/thread uses its own context.

### Misconception 19: A scalar COUNT query can take a WRITE lock and count as locking all rows

Not appropriate semantics for scalar queries. Locking must be designed on entities/rows or via another DB strategy.

### Misconception 20: Retrying after a lock error using the same persistence context

Unsafe when the transaction has failed or is rollback-only. Use a fresh transaction and context.

## 59. Practice exercises

### Exercise 1: Choosing a mode for stable reads

A transaction needs to check Book status while running validation, without intending to modify Book.

**Suggested answer:** `PESSIMISTIC_READ` if preventing entity-level dirty/non-repeatable reads is truly needed and locking cost is acceptable. If it is just a normal GET, querying under DB isolation may suffice.

### Exercise 2: Choosing a mode for inventory

Two checkout requests both try to buy the last item.

**Suggested answer:** `PESSIMISTIC_WRITE` when loading `InventoryItem` before reading quantity and reserving, inside a short transaction. Combine with CHECK constraints/idempotency.

### Exercise 3: Choosing a mode for an aggregate root

A transaction modifies `OrderLine` without modifying fields on the `Order` root. Other clients use the root version for conflict checking.

**Suggested answer:** `PESSIMISTIC_FORCE_INCREMENT` on the versioned `Order` root if both an exclusive pessimistic lock and a version bump are needed. All child write paths must follow the aggregate convention.

### Exercise 4: READ locks across two transactions

A holds a READ lock; B wants a READ lock on the same row.

**Question:** Is B guaranteed not to wait?

**Answer:** No. Compatibility depends on the database/provider; JPA allows implementations to choose a stronger lock when needed.

### Exercise 5: WRITE and plain SELECT

A holds a WRITE lock; B runs a plain SELECT.

**Question:** Must B block?

**Answer:** No. B can read an older committed snapshot on MVCC DBs, depending on isolation.

### Exercise 6: No transaction

`em.find(Book.class, id, PESSIMISTIC_WRITE)` is called on a resource-local `EntityManager` before `begin`.

**Question:** What is the issue?

**Answer:** Pessimistic locking requires an active joined transaction; may receive `TransactionRequiredException`.

### Exercise 7: FORCE_INCREMENT with no field changes

A acquires `FORCE_INCREMENT` on Book version 5, calls no setters, and commits successfully.

**Question:** Must the version change?

**Answer:** A version increment is required by the mode for a versioned entity; exact timing/value depends on provider/version strategy.

### Exercise 8: WRITE with no field changes

A acquires `WRITE` on Book version 5, modifies no fields, and commits.

**Question:** Must the version increment?

**Answer:** No. `WRITE` has no force-increment requirement.

### Exercise 9: Comparing optimistic force increment

**Question:** How does `OPTIMISTIC_FORCE_INCREMENT` differ from `PESSIMISTIC_FORCE_INCREMENT`?

**Answer:** Both request a version bump, but only the `PESSIMISTIC` variant requests pessimistic write locking semantics.

### Exercise 10: Lock timeout

B fails to acquire A's lock before timeout.

**Question:** Is it guaranteed to throw `LockTimeoutException`?

**Answer:** No. It can vary between statement-level and transaction-level failures, driver/provider/DB, and hint support. Classify the exception chain properly.

### Exercise 11: Shared-to-exclusive upgrade

A and B both acquire READ, then both update the same row.

**Question:** What is the risk?

**Answer:** Can cause lock-conversion waits/deadlocks on DBs with shared locks. If you know in advance you will write, use a WRITE lock earlier.

### Exercise 12: Phantom

A query sees no reservation for date D. A locks a different Booking and INSERTs a reservation.

**Question:** Are duplicate reservations prevented?

**Answer:** Not yet. A `UNIQUE(room_id,date)` constraint or an appropriate guard-row/serializable policy is needed.

### Exercise 13: Collections

Order is locked with `FORCE_INCREMENT`; another transaction directly updates an `OrderLine` without locking Order.

**Question:** Is it guaranteed to be blocked?

**Answer:** No. Root locking/versioning only coordinates with workflows that respect the locking convention and the rows actually locked.

### Exercise 14: Transaction propagation

`@Transactional(REQUIRES_NEW)` on an inner method tries to lock a row still held by the outer transaction.

**Question:** What can happen?

**Answer:** The inner transaction may wait/time out on the row lock still held by the outer transaction. Examine propagation and transaction ordering.

### Exercise 15: Native SQL

A bulk native UPDATE modifies quantity without incrementing version.

**Question:** Is `FORCE_INCREMENT` from another workflow enough to protect every write?

**Answer:** No. Native SQL must have appropriate conditions/constraints/version strategies; it does not automatically inherit per-entity optimistic semantics.

### Exercise 16: Concurrency test

**Requirement:** Verify two requests cannot both reserve an item with `quantity=1`.

**Hint:** Seed/commit the item, run two transactions across two EntityManagers, both acquire WRITE lock before reading, ensure only one succeeds and final quantity is non-negative. Use latches to coordinate schedule; do not share `EntityManager`.

### Exercise 17: Deadlock

A locks item 1 then 2; B locks item 2 then 1.

**Question:** How do you reduce the risk?

**Answer:** Standardize lock order by ID/resource, shorten lock hold times, and bound transaction scope.

### Exercise 18: External API

A transaction holds a WRITE lock and waits 8 seconds for a payment API.

**Question:** Why is this inappropriate?

**Answer:** Causes lock contention and holds DB connections long; payment side effects do not roll back automatically. Use appropriate reservation/outbox/idempotent workflows.

### Exercise 19: READ on a GET endpoint

A GET API fetches 1,000 Books, needing only a list DTO.

**Question:** Should all Books be READ-locked?

**Answer:** Usually unnecessary; can cause heavy contention. Use projections/isolation and an appropriate consistency policy.

### Exercise 20: Lock scope EXTENDED

**Question:** Does `EXTENDED` automatically lock all `Customer`, `OrderLine`, and `Payment` entities referenced by `Order`?

**Answer:** No. `EXTENDED` has specific semantics for association/collection tables; it is not recursive graph locking.

## 60. Production lock selection checklist

Before adding a `PESSIMISTIC_*` lock:

1. **Which business invariant** needs protection?
2. Are you protecting **one row, multiple rows, or a no-row condition**?
3. Is a pessimistic lock really needed, or do `@Version`/conditional UPDATE suffice?
4. Has the transaction started before acquiring the lock?
5. Is the persistence context joined to the transaction?
6. Did you choose the lock mode **before reading state to decide**?
7. For reads, is a READ lock really needed over DB isolation/snapshots?
8. For writes, is WRITE better suited than READ to avoid lock upgrades?
9. If a root version bump is needed even when the root isn't dirty, is `FORCE_INCREMENT` used on a versioned entity?
10. Have you distinguished `FORCE_INCREMENT` from `OPTIMISTIC_FORCE_INCREMENT`?
11. Are version type/mapping and optimistic conflicts accounted for?
12. Might the lock block plain SELECTs on this DB, or does MVCC serve snapshots?
13. Are there sufficient indexes so the DB avoids scanning too many rows?
14. Is lock order consistent across all transactions?
15. Are there external calls or long computations inside the critical section?
16. Does the query have pagination/fetch joins/collections that alter lock scope?
17. Are there phantoms/invariants needing unique constraints or guard rows?
18. Is lock scope `EXTENDED` genuinely needed and supported by the provider?
19. Have timeout hints been verified on the production database/dialect?
20. Does exception mapping distinguish timeouts, deadlocks, optimistic conflicts, and not-found?
21. After failures, are rollback and context closure handled properly?
22. Do retries use a fresh transaction/context and check fresh state?
23. If using Spring, does `@Transactional` go through the proxy with the right propagation?
24. Do any native SQL/batch paths bypass version/domain rules?
25. Do any other transactions violate the root locking convention when modifying children?
26. Have you avoided `FORCE_INCREMENT` on read-only GETs?
27. Are there integration tests with two independent EntityManagers?
28. Are invariants tested against committed data in a fresh context?
29. Have SQL statement counts, wait times, deadlocks, and throughput been tested under load?
30. Is there observability for lock waits/timeouts/deadlocks in both DB and application?

This checklist does not require every service to use locks. The goal is that every lock **has a business justification**, a clear transaction lifetime, and verification on the specific database/provider.

## Conclusion

**`PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, and `PESSIMISTIC_FORCE_INCREMENT` differ primarily in protection intent and their effect on the version.**

- **`PESSIMISTIC_READ`** is for read operations needing protection under semantics preventing dirty/non-repeatable reads. It may use a shared lock if the database supports it, though JPA does not guarantee all READ locks are always granted concurrently.
- **`PESSIMISTIC_WRITE`** is for read–check–write operations within a transaction, typically using an appropriate exclusive lock to coordinate writers. It does not mean all other plain SELECTs must wait in MVCC databases.
- **`PESSIMISTIC_FORCE_INCREMENT`** has WRITE semantics and also requires incrementing the version of an **entity with `@Version`**, even when no field updates occur on the root entity. It is useful when protecting an aggregate operation and signaling change via optimistic version to other workflows.

All three modes must be used within an **active joined transaction**, can cause lock waits/timeouts/deadlocks or optimistic version conflicts, and do not automatically lock every row in a graph or prevent phantom inserts. Specific lock scope, timeouts, and SQL depend on the DB/provider; do not rely on a `SELECT ... FOR UPDATE` string as a portability contract.

When implementing, choose locking **before reading state to decide**, keep transactions short, standardize lock ordering, combine with database constraints, and test concurrency using independent EntityManagers. For merely displaying data, projections/transaction isolation are usually preferable to long locks. For side effects outside the DB, use idempotent/outbox/reservation workflows rather than holding row locks during network waits.

Always ask four questions: **"Do I only need a stable read or am I preparing to update? Which row am I locking and inside which transaction? Do I need to increment the version even if the row isn't dirty? Have I tested contention/timeouts on the real database?"** Answering clearly helps pick the right `PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, or `PESSIMISTIC_FORCE_INCREMENT` without turning concurrency control into a performance burden.
