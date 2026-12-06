# Protecting Concurrent Updates with Versioning and Database Constraints

## 1. Problem: two users updating the same data simultaneously

A sales application has a product with an inventory quantity of 10. Two nearly simultaneous requests both read this value:

```text
Request A reads available = 10
Request B reads available = 10

A orders 7 items
B orders 6 items

A writes available = 3
B writes available = 4
```

If both operations are accepted, the application has sold a total of 13 items when only 10 existed initially. One write overwrote the result of the other write. This is a form of **lost update**.

Another issue: two requests register the same email or generate the same order number simultaneously. Both check "does not exist yet", then both insert. If checks exist only in Java without database constraints, duplicate data can still appear.

To protect data under concurrent transactions, you need a combination of:

- **Optimistic locking:** detects that a transaction is attempting to write based on a stale version.
- **Pessimistic locking:** locks the appropriate row while the transaction processes.
- **Database constraints:** forces data invariants to be enforced directly in the database.
- **Atomic conditional updates:** evaluates the condition and applies the change in a single SQL statement.
- **Controlled transaction boundaries and retries:** ensures operations commit or roll back as a unit.

This practice uses Hibernate/JPA and Spring to model these scenarios, showing when `@Version` is sufficient, when constraints or locks are needed, and how to test with two real transactions.

## 2. Why can individual transactions still cause errors under concurrency?

Transactions group operations into a commit/rollback unit. They do not automatically serialize all transactions.

Example:

```text
Transaction A                  Transaction B
--------------                 --------------
SELECT stock = 10
                               SELECT stock = 10
UPDATE stock = 3
COMMIT
                               UPDATE stock = 4
                               COMMIT
```

Both transactions may be valid according to how the database processes individual statements, yet the business result is wrong.

Common concurrency anomalies:

| Issue | Scenario |
|---|---|
| Lost update | A newer write overwrites another transaction's change |
| Dirty write | One transaction overwrites uncommitted data from another; databases typically prevent this |
| Non-repeatable read | Rereading the same row in a transaction sees a different value |
| Phantom read | Re-running a predicate query sees the set of rows changed |
| Write skew | Two transactions update different rows while violating a shared invariant |
| Duplicate insert | Two transactions create the same business key concurrently |
| Overselling/overbooking | Two transactions consume the same finite resource concurrently |
| Stale command | An old request overwrites newer state after long processing |

Not all anomalies are solved by a single annotation. First write down explicitly which invariants must hold.

## 3. Identify invariants before choosing locking mechanisms

Example invariants:

- Email must be unique system-wide.
- SKU must be unique within a tenant.
- Ordered quantity must be greater than 0.
- Inventory must never be negative.
- Each order number appears at most once.
- An account must never have a negative balance.
- A room can have only one active booking at a time.
- An aggregate must not exceed its quota.

Each invariant needs an appropriate mechanism:

| Invariant | Commonly appropriate protection |
|---|---|
| A column is non-null | `NOT NULL` |
| A unique business key | `UNIQUE` |
| Foreign key must exist | `FOREIGN KEY` |
| Value within valid domain | `CHECK` |
| Updating the same row without overwriting newer state | `@Version` or row lock |
| Decrementing stock without exceeding available quantity | Conditional `UPDATE` or row lock + validation |
| Constraint spanning multiple rows | Unique/exclusion constraint, locks, triggers, or `SERIALIZABLE` depending on model |
| Client command must not apply twice | Idempotency key/unique constraint |

A service-level check provides early errors, but does not replace database invariants when multiple transactions or multiple writers can exist.

## 4. Lost update without @Version

Inventory entity:

```java
@Entity
@Table(name = "inventory")
public class Inventory {

    @Id
    private Long id;

    @Column(nullable = false)
    private int available;

    protected Inventory() {
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientStockException();
        }
        available -= quantity;
    }
}
```

Two transactions load the entity, each calls `reserve()`, and Hibernate emits UPDATEs. If the UPDATE uses only the primary key in WHERE, the second transaction can write a value computed from a stale snapshot.

Conceptual SQL:

```sql
UPDATE inventory
SET available = ?
WHERE id = ?;
```

The database serializes physical row writes, yet the second UPDATE can still write a value computed from the earlier SELECT. A row lock during UPDATE does not automatically detect that the read-modify-write logic relied on a stale snapshot.

## 5. What is optimistic locking?

Optimistic locking assumes conflicts are infrequent. A transaction reads a version, works in the application, and is only allowed to write if the version in the database still equals the version read.

If another transaction has modified the row and incremented the version, the old UPDATE does not match. Hibernate sees zero rows updated and reports an optimistic locking conflict.

Diagram:

```text
Database: id=42, available=10, version=5

Transaction A reads version=5
Transaction B reads version=5

A updates WHERE id=42 AND version=5
  -> row updated, version becomes 6
  -> COMMIT

B updates WHERE id=42 AND version=5
  -> zero rows match
  -> optimistic lock conflict
  -> ROLLBACK
```

Transaction B must reload the new state and re-evaluate the business decision. It must not silently overwrite.

## 6. Mapping @Version in JPA

Add a version field to the entity:

```java
@Entity
@Table(name = "inventory")
public class Inventory {

    @Id
    private Long id;

    @Column(nullable = false)
    private int available;

    @Version
    @Column(nullable = false)
    private long version;

    protected Inventory() {
    }

    public int getAvailable() {
        return available;
    }

    public long getVersion() {
        return version;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (available < quantity) {
            throw new InsufficientStockException();
        }
        available -= quantity;
    }
}
```

Hibernate manages the version. When the entity is dirty and flushed, the provider generates a conditional UPDATE using the ID and current version while incrementing the version.

Conceptual SQL example:

```sql
UPDATE inventory
SET available = ?,
    version = ?
WHERE id = ?
  AND version = ?;
```

If the row count is 0 because the version changed or the row no longer exists, the provider detects a stale update and throws an optimistic locking exception.

Actual SQL depends on dialect, mapping, dynamic update, and Hibernate version. Do not rely on exact SQL strings unless that is specifically what the test verifies.

## 7. Supported version types

Jakarta Persistence supports version fields of types:

- `int` / `Integer`
- `short` / `Short`
- `long` / `Long`
- `java.sql.Timestamp`

Hibernate may support additional temporal/provider-specific types depending on version. When aiming for portable JPA mappings, use one of the standard types.

A version field must:

- Reside on the root entity per JPA mapping rules.
- Be managed by the provider.
- Have an appropriate non-null database column.
- Not be arbitrarily incremented or overwritten by application code.

Do not use version as a business sequence number, login count, or display sequence. It is concurrency metadata.

### Why not set version manually?

Code like:

```java
inventory.setVersion(inventory.getVersion() + 1);
```

can break provider semantics, making stale detection unreliable. Let Hibernate/JPA manage the version.

## 8. Where does version start and when does it increment?

When a new entity is persisted, the provider initializes the version according to mapping/provider semantics. Application code does not need to set the initial version manually.

When the entity has persistent state changes and is flushed, the provider increments the version. If the transaction rolls back, the version value written in the database also rolls back with the transaction.

Operations that do not make the entity dirty may not generate an UPDATE and will not increment the version. Do not assume every call to `repository.save()` increments the version.

### Checking version after flush

```java
Inventory inventory = entityManager.find(Inventory.class, id);
long before = inventory.getVersion();

inventory.reserve(2);
entityManager.flush();

assertThat(inventory.getVersion()).isGreaterThan(before);
```

Specific assertions must match the provider and actual dirty changes. Do not manually increment the version to make a test pass.

## 9. OptimisticLockException and StaleObjectStateException

In JPA, the standard exception is:

```java
jakarta.persistence.OptimisticLockException
```

Spring may translate the error into:

```java
org.springframework.orm.ObjectOptimisticLockingFailureException
```

Hibernate native API has exceptions such as `StaleObjectStateException` or `StaleStateException` depending on case and version.

The exception can occur at:

- `merge()` if the provider detects a conflict during merge.
- `flush()` when an UPDATE/DELETE with a version predicate returns zero rows.
- commit/transaction completion when flush runs automatically at the end of a transaction.

Therefore, do not wrap try/catch only around a setter or `repository.save()`. Place exception handling around the proper transaction boundary.

## 10. Transaction boundaries determine where conflicts are caught

Spring example:

```java
@Transactional
public void reserve(Long inventoryId, int quantity) {
    Inventory inventory = entityManager.find(
        Inventory.class, inventoryId
    );
    if (inventory == null) {
        throw new InventoryNotFoundException(inventoryId);
    }
    inventory.reserve(quantity);
}
```

Hibernate may flush when the transaction commits after the method finishes running. The exception can be thrown outside the transaction proxy when the caller receives control.

If you need to detect the conflict immediately inside the service:

```java
@Transactional
public void reserve(Long inventoryId, int quantity) {
    Inventory inventory = entityManager.find(
        Inventory.class, inventoryId
    );
    inventory.reserve(quantity);
    entityManager.flush();
}
```

Explicit flush makes the conflict appear at a clearer point, though it does not commit the transaction. Only use it when an early error point is needed or subsequent steps depend on synchronized SQL.

## 11. Do not catch an optimistic conflict and keep using the old transaction

After a persistence exception occurs, the transaction is usually already marked rollback-only. The Persistence Context may also no longer be in a suitable state to continue work.

Avoid:

```java
try {
    entityManager.flush();
} catch (OptimisticLockException ex) {
    // Edit entity and continue in the same transaction.
}
```

Roll back the current transaction, start a new transaction, load fresh state, and re-evaluate the business decision if policy permits.

## 12. Optimistic locking retries must run the entire use case in a new transaction

Retrying is only reasonable when:

- The conflict can be resolved by reading fresh state and recalculating.
- The operation can be re-executed safely.
- There is a cap on retry attempts.
- Backoff/jitter is used under high contention.
- Each retry uses a fresh Persistence Context/transaction.

Do not retry an old UPDATE statement with the same stale version and stale data.

### Separating the transaction worker

One organization pattern:

```java
@Service
public class InventoryReservationService {

    private final InventoryReservationAttempt attempt;

    public InventoryReservationService(InventoryReservationAttempt attempt) {
        this.attempt = attempt;
    }

    public void reserve(Long inventoryId, int quantity) {
        int maxAttempts = 3;

        for (int i = 1; i <= maxAttempts; i++) {
            try {
                attempt.reserveOnce(inventoryId, quantity);
                return;
            } catch (ObjectOptimisticLockingFailureException ex) {
                if (i == maxAttempts) {
                    throw new ReservationConflictException(ex);
                }
                // Next iteration runs in a new transaction.
            }
        }
    }
}
```

Bean executing one attempt:

```java
@Service
public class InventoryReservationAttempt {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserveOnce(Long inventoryId, int quantity) {
        Inventory inventory = entityManager.find(
            Inventory.class, inventoryId
        );
        if (inventory == null) {
            throw new InventoryNotFoundException(inventoryId);
        }
        inventory.reserve(quantity);
        entityManager.flush();
    }
}
```

Two classes are separated so calls go through the Spring proxy to apply the transaction boundary. Putting both methods in the same class and calling `this.reserveOnce()` via self-invocation usually bypasses the transaction proxy.

In real systems, Spring Retry or custom retry orchestration can be used. Ensure each attempt opens a new transaction; retry and transaction interceptor ordering must be configured properly.

### Do not retry every exception

Only retry resolvable conflicts. Do not retry:

- Invalid quantity.
- Insufficient stock after reading fresh state.
- Foreign key/unique violations representing business conflicts that should fail.
- Validation errors.
- Prolonged database unavailability without a policy.
- Programming bugs.

## 13. Retries must be idempotent

Suppose a client sends a payment command. The server updates state, then the response is lost. The client resends. If you only retry optimistic locks, the command could be applied a second time.

Distinguish between:

- Retries due to internal transaction conflicts.
- Retries from the client/network unsure of the previous request's outcome.

For client retries, use an idempotency key:

```sql
CREATE TABLE idempotency_records (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    response_body JSONB,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uk_idempotency_tenant_key
        UNIQUE (tenant_id, idempotency_key)
);
```

Inside the transaction:

1. Receive the idempotency key.
2. Write a record with the unique key.
3. If the key already exists, check the request hash and return the stored result.
4. If a different request reuses the key, return a conflict.
5. Write business changes and the response result in the same transaction.

The unique constraint prevents two requests with the same key from both processing as two new commands.

## 14. @Version does not replace database constraints

`@Version` solves stale updates on versioned entities. It does not automatically enforce:

- Unique SKUs.
- Unique emails.
- Valid foreign keys.
- Positive quantities.
- Non-negative balances.
- Non-overlapping bookings.
- Total allocations not exceeding a quota.

Example of two transactions creating the same email:

```text
A: SELECT email -> not found
B: SELECT email -> not found
A: INSERT email
B: INSERT email
```

There is no existing entity row to version-check. Both can insert unless the database has a `UNIQUE` constraint.

## 15. UNIQUE constraints protect business keys

Mapping:

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customers_email",
        columnNames = "email"
    )
)
public class Customer {
    // fields
}
```

Production migration:

```sql
ALTER TABLE customers
ADD CONSTRAINT uk_customers_email UNIQUE (email);
```

The two declarations serve different roles:

- Annotations describe mappings/schema generation.
- Migrations create actual constraints in deployed databases.

Do not assume changing an annotation automatically updates the production schema.

### Tenant-scoped uniqueness

If SKU is only unique within a tenant:

```sql
ALTER TABLE products
ADD CONSTRAINT uk_products_tenant_sku
UNIQUE (tenant_id, sku);
```

Application pre-checks must also look up by both `tenant_id` and `sku`. Do not use a global unique constraint if the domain only requires uniqueness per tenant.

## 16. NULL and UNIQUE have database-dependent semantics

Many databases allow multiple NULLs in a unique index/constraint because NULL is not considered equal to NULL under standard SQL semantics. Details vary by database and index type.

If a business key is required to have a value:

```sql
email VARCHAR(254) NOT NULL,
CONSTRAINT uk_customers_email UNIQUE(email)
```

Combine `NOT NULL` with `UNIQUE` to guarantee both conditions.

For partial unique indexes, filtered indexes, or `NULLS NOT DISTINCT`, use DB-specific DDL when business rules require it. Do not infer semantics solely from annotations.

## 17. Foreign keys protect valid references

Mapping:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

Database:

```sql
ALTER TABLE purchase_orders
ADD CONSTRAINT fk_purchase_orders_customer
FOREIGN KEY (customer_id) REFERENCES customers(id);
```

Foreign keys prevent an order from referencing a nonexistent customer, even when a writer does not use Hibernate.

The application should still return a clear business error when a customer does not exist. However, between the check and the INSERT, the customer could be deleted by another transaction. The FK is the final guard.

### ON DELETE behavior

The database can use `RESTRICT`/`NO ACTION`, `CASCADE`, or `SET NULL` per domain rules. Decide explicitly:

- Is deleting a Customer allowed while Orders exist?
- Must order history be preserved?
- Is soft delete needed?
- If `SET NULL`, is the association genuinely optional?

Do not choose `ON DELETE CASCADE` merely to avoid handling lifecycles in the application.

## 18. CHECK constraints protect row-level invariants

Example:

```sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_available_nonnegative
CHECK (available >= 0);

ALTER TABLE order_lines
ADD CONSTRAINT ck_order_lines_quantity_positive
CHECK (quantity > 0);
```

CHECK constraints are useful for blocking invalid values even when SQL comes from batch jobs, admin scripts, or another service.

### Limitations of CHECK

CHECK usually validates values on the current row. It is not a general mechanism for:

- Summing quantities across multiple rows.
- Ensuring no booking overlaps across rows.
- Comparing balances across multiple accounts.
- Ensuring total tenant allocations do not exceed a quota.

Multi-row invariants require unique/exclusion constraints, locks, triggers, or appropriate isolation.

## 19. Conditional UPDATE: checking and changing in one statement

For inventory, an atomic SQL statement can be used:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE id = :inventoryId
  AND available >= :quantity;
```

If the affected row count equals 1, the reservation applied. If 0, the row does not exist or stock is insufficient.

This is a very effective technique because the condition and mutation are evaluated together by the database in one statement.

Spring Data repository example:

```java
public interface InventoryRepository
        extends JpaRepository<Inventory, Long> {

    @Modifying
    @Query("""
        update Inventory i
        set i.available = i.available - :quantity
        where i.id = :inventoryId
          and i.available >= :quantity
        """)
    int reserveIfAvailable(
        @Param("inventoryId") Long inventoryId,
        @Param("quantity") int quantity
    );
}
```

Service:

```java
@Transactional
public void reserve(Long inventoryId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    int changed = inventoryRepository.reserveIfAvailable(
        inventoryId, quantity
    );

    if (changed == 0) {
        throw new InsufficientStockException();
    }
}
```

The query above is a JPQL bulk update. It does not run dirty checking on individual `Inventory` entities and can leave the Persistence Context holding stale state. Do not load `Inventory` beforehand and continue using the managed object without clearing/refreshing.

If used in a transaction that has managed `Inventory`:

- Flush pending ORM changes before bulk DML if ordering matters.
- Run the bulk update.
- Clear or refresh affected entities.
- Do not continue reading stale state from managed objects.

## 20. Conditional UPDATE and @Version can work together

If a bulk update must preserve optimistic version semantics, include version in the predicate and increment version in the same statement:

```sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE id = :inventoryId
  AND version = :expectedVersion
  AND available >= :quantity;
```

Affected rows:

- 1: row still had the expected version and sufficient stock.
- 0: row does not exist, version is stale, or insufficient stock.

The application must distinguish the cause if the API needs different error messages. State can be reread in a new transaction or via a suitable query, without turning read-then-write into the sole invariant.

Because bulk JPQL/native updates bypass normal managed-entity lifecycle updates, manage the version predicate/increment explicitly when needed. Do not expect `@Version` to be injected into every bulk query automatically.

## 21. What is pessimistic locking?

Optimistic locking detects conflicts on write. Pessimistic locking asks the database to lock the row so other transactions cannot acquire conflicting write locks while the current transaction processes.

JPA has lock modes:

- `PESSIMISTIC_READ`
- `PESSIMISTIC_WRITE`
- `PESSIMISTIC_FORCE_INCREMENT`
- `OPTIMISTIC`
- `OPTIMISTIC_FORCE_INCREMENT`
- `READ`/`WRITE` legacy aliases in some APIs

Example:

```java
Inventory inventory = entityManager.find(
    Inventory.class,
    inventoryId,
    LockModeType.PESSIMISTIC_WRITE
);
```

The database usually executes a form of `SELECT ... FOR UPDATE`, depending on dialect.

### When to choose pessimistic locking?

- High contention where optimistic retries occur frequently.
- Need to serialize operations on a row.
- Short transactions with small lock scope.
- Business logic needs to read state and perform multiple state-dependent steps.

Do not hold locks while calling HTTP services, sending emails, waiting on users, or doing long-running work.

## 22. @Lock in Spring Data JPA

A repository method can declare a lock mode:

```java
public interface InventoryRepository
        extends JpaRepository<Inventory, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.id = :id")
    Optional<Inventory> findForUpdate(@Param("id") Long id);
}
```

Service:

```java
@Transactional
public void reserveWithLock(Long id, int quantity) {
    Inventory inventory = inventoryRepository.findForUpdate(id)
        .orElseThrow(() -> new InventoryNotFoundException(id));

    inventory.reserve(quantity);
}
```

The transaction must remain open for the entire duration the lock is needed. When the transaction commits/rolls back, the database releases the lock.

## 23. Lock timeouts and deadlocks

Pessimistic locking has costs:

- Other transactions must wait.
- Lock timeouts can occur.
- Deadlocks can happen when transactions lock rows in different orders.
- Throughput drops if locks are held long.

Deadlock example:

```text
Transaction A                  Transaction B
--------------                 --------------
LOCK account 1
                               LOCK account 2
LOCK account 2 (wait)
                               LOCK account 1 (wait)

Database detects deadlock
One transaction is aborted
```

Mitigation:

1. Lock rows in a global canonical order, e.g., ascending by ID.
2. Keep transactions short.
3. Make no network calls while holding locks.
4. Choose minimal lock scope.
5. Configure reasonable timeouts.
6. Have a retry policy for deadlock victims if the operation is idempotent.

Do not catch a deadlock and continue using a transaction that has been rolled back.

## 24. Optimistic vs pessimistic: choose by workload

| Criterion | Optimistic (`@Version`) | Pessimistic |
|---|---|---|
| Assumption | Conflicts are rare | Locking needed to serialize |
| On conflict | Detected at write/flush/commit | Other transaction waits or times out |
| Throughput under low contention | Usually good | Has locking overhead |
| Under high contention | Retries can spike | May fit better if locks are short |
| Deadlocks | Unlikely from version checks alone | Can occur |
| Scope | Versioned entity/row | Locked rows/query |
| Fit | CRUD, profiles, catalog, aggregate updates | Hot inventory rows, accounts, resource allocation |

There is no rule that "optimistic is always better". Measure contention and lock hold times on real workloads.

## 25. @Version only protects the versioned entity row

Suppose an Order has:

- Row `purchase_orders` with `version = 8`.
- Multiple `order_lines` rows.

Two transactions edit only different `OrderLine`s. If nothing marks the parent Order dirty or increments its version, both might not conflict on `PurchaseOrder`'s version.

If the invariant sits at the aggregate level—such as total line count or total order value—protect the aggregate root:

- Update a root field/version in the same transaction.
- Use `OPTIMISTIC_FORCE_INCREMENT` when the root version must increment.
- Use `PESSIMISTIC_WRITE` on the root.
- Use DB constraints/triggers or a different schema design when the invariant can be expressed in the database.

JPA example:

```java
entityManager.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
```

The provider enforces an optimistic lock check and increments the version per lock mode semantics. Use this when child changes alter an aggregate root invariant even though root fields did not change.

## 26. Write skew: different rows, shared invariant broken

Example of an on-call schedule with two doctors A and B. Rule: every shift must have at least one doctor on call.

Initially both are on call:

```text
Doctor A on_call = true
Doctor B on_call = true
```

Transaction A reads both, sees B is on call, and turns A off.
Transaction B reads both, sees A is on call, and turns B off.

Both transactions update two different rows. Even if each row has `@Version`, both version checks can succeed because neither row was updated by the other transaction.

Result:

```text
Doctor A on_call = false
Doctor B on_call = false
```

The "at least one person on call" invariant is broken. This is write skew.

### How to protect

- Lock an aggregate/root row representing the shift.
- Use `SERIALIZABLE` isolation if appropriate for the DB and workload, handling serialization failures.
- Redesign data so the invariant becomes an enforceable constraint.
- Use a counter/guard row updated conditionally.

Simply adding `@Version` to each Doctor does not solve this cross-row invariant.

## 27. CHECK constraints do not validate sums across multiple rows

A CHECK:

```sql
CHECK (available >= 0)
```

can protect a single `Inventory` row. However, the invariant "sum of active reservations <= capacity" is not a typical row-level CHECK.

When multiple rows consume a shared capacity:

- Use a capacity/counter row updated atomically.
- Use unique/exclusion constraints if the rule can be expressed as an index.
- Use triggers with clear locking semantics.
- Use `SERIALIZABLE` and retry serialization failures.

Do not run a `SELECT SUM()` in Java and then `INSERT` a reservation as if those two steps were atomic.

## 28. Quota example via conditional UPDATE

Quota table:

```sql
CREATE TABLE tenant_quota (
    tenant_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL,
    used INTEGER NOT NULL,
    CONSTRAINT ck_quota_capacity CHECK (capacity >= 0),
    CONSTRAINT ck_quota_used CHECK (used >= 0),
    CONSTRAINT ck_quota_within_capacity CHECK (used <= capacity)
);
```

Reserve units:

```sql
UPDATE tenant_quota
SET used = used + :amount
WHERE tenant_id = :tenantId
  AND used + :amount <= capacity;
```

Row count 1 means the quota was reserved. Row count 0 means the tenant does not exist or has insufficient quota.

The CHECK constraint enforces `used <= capacity` even if another writer bypasses the service. Conditional UPDATE makes checking and incrementing `used` a single atomic operation.

## 29. Unique/exclusion constraints for booking intervals

Suppose a resource must not have two overlapping bookings. `UNIQUE(resource_id, start_time)` is insufficient because two ranges with different start times can still overlap.

In PostgreSQL, an exclusion constraint with ranges can be used:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE bookings
ADD CONSTRAINT ex_booking_no_overlap
EXCLUDE USING gist (
    resource_id WITH =,
    tstzrange(starts_at, ends_at, '[)') WITH &&
)
WHERE (status IN ('HELD', 'CONFIRMED'));
```

Exclusion constraints are PostgreSQL-specific. With other DBs, row locking by resource, triggers, or appropriate transaction isolation may be needed.

Do not replace constraints with an overlap SELECT followed by an insert without locking. Two transactions can both observe `count = 0`.

## 30. What role does isolation level play?

Isolation levels determine how much one transaction sees changes made by other transactions and how the database handles anomalies.

| Isolation | Overview |
|---|---|
| `READ UNCOMMITTED` | May allow dirty reads; many DBs do not implement this literally |
| `READ COMMITTED` | Each statement reads data committed as of statement start per DB semantics |
| `REPEATABLE READ` | Stabilizes read rows per DB semantics; phantom/write-skew behavior depends on engine |
| `SERIALIZABLE` | Database ensures outcomes equivalent to a serial order; may abort transactions to preserve correctness |

JPA/Spring can configure isolation via the transaction manager:

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public void updateProfile() {
    // ...
}
```

Isolation does not replace unique/FK/check constraints. Nor should you assume the same isolation name behaves identically across PostgreSQL, MySQL, SQL Server, and Oracle.

## 31. Does SERIALIZABLE mean no errors need handling?

No. The database can abort a transaction when it detects a serialization anomaly. The application must still:

- Catch serialization failures at the right boundary.
- Roll back the aborted transaction.
- Retry the entire transaction with a fresh snapshot if the operation is safe.
- Cap retries.
- Ensure external side effects are not duplicated.

`SERIALIZABLE` usually has higher overhead and can increase retries under contention. Use it for invariants that truly require it, after understanding DB vendor behavior.

## 32. Pessimistic locking across multiple rows

If a use case updates two accounts, lock both in ID order:

```java
List<Long> ids = Stream.of(fromId, toId)
    .sorted()
    .toList();

List<Account> locked = entityManager.createQuery("""
    select a
    from Account a
    where a.id in :ids
    order by a.id
    """, Account.class)
    .setParameter("ids", ids)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getResultList();
```

In real applications, confirm the database/provider locks the intended rows in the expected order. If strict row-by-row ID lock order is required, load sequentially by ID in sorted order.

Transfer:

```java
@Transactional
public void transfer(long fromId, long toId, BigDecimal amount) {
    if (fromId == toId || amount.signum() <= 0) {
        throw new IllegalArgumentException("Invalid transfer");
    }

    List<Long> ids = Stream.of(fromId, toId).sorted().toList();
    Map<Long, Account> accounts = new HashMap<>();

    for (Long id : ids) {
        Account account = entityManager.find(
            Account.class,
            id,
            LockModeType.PESSIMISTIC_WRITE
        );
        if (account == null) {
            throw new AccountNotFoundException(id);
        }
        accounts.put(id, account);
    }

    accounts.get(fromId).debit(amount);
    accounts.get(toId).credit(amount);
}
```

Consistent lock order reduces deadlocks between opposite-direction transfers. `Account` should still have `CHECK balance >= 0` so the database protects row-level invariants.

## 33. Concurrent updates over HTTP: optimistic version in APIs

A REST API can return a version/ETag:

```http
GET /api/orders/100

HTTP/1.1 200 OK
ETag: "8"
```

Client sends an update with:

```http
PUT /api/orders/100
If-Match: "8"
Content-Type: application/json

{"shippingAddress": "..."}
```

If state has already moved to version 9, the server returns a precondition/conflict error per API contract—typically `412 Precondition Failed` with `If-Match` or `409 Conflict` depending on API semantics.

### Checking version

```java
@Transactional
public void changeShippingAddress(
        long orderId,
        long expectedVersion,
        Address address) {

    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, orderId
    );
    if (order == null) {
        throw new OrderNotFoundException(orderId);
    }

    if (order.getVersion() != expectedVersion) {
        throw new StaleOrderCommandException();
    }

    order.changeShippingAddress(address);
}
```

Comparing versions in Java improves feedback, yet a race still exists between the check and the UPDATE. `@Version` on the entity is still needed so the database update carries a version predicate.

If the client version is stale yet the entity is not dirty, Hibernate may not emit an UPDATE and thus will not automatically detect the stale version. If the endpoint must verify the precondition even when content is unchanged, explicitly check the expected version and/or use an appropriate lock mode.

## 34. Bulk JPQL updates bypass automatic optimistic locking

Example:

```java
entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("id", id)
    .executeUpdate();
```

Bulk updates do not work like loading an entity and mutating a field. They do not automatically apply dirty checking and version updates like standard managed entity updates.

If optimistic checks are required, write the predicate and version increment explicitly:

```java
int changed = entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status,
        o.version = o.version + 1
    where o.id = :id
      and o.version = :expectedVersion
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .setParameter("id", id)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (changed == 0) {
    throw new StaleOrderCommandException();
}
```

The version property name can be used in JPQL like any mapped field. After bulk DML, clear/refresh affected managed state. If a bulk operation touches many rows, consider which entities are currently held in the persistence context.

## 35. Delete also uses optimistic locking

If an entity has `@Version`, the provider can include a version predicate on DELETE to detect that a row was modified or deleted by another transaction.

Conceptual SQL:

```sql
DELETE FROM purchase_orders
WHERE id = ?
  AND version = ?;
```

If the row count is 0, the operation can report an optimistic locking conflict/stale state.

For bulk JPQL DELETE, version checking does not apply automatically as it does when removing individual managed entities. If version semantics are needed, write the appropriate predicate or use the entity lifecycle.

## 36. Soft delete and concurrent updates

Soft delete typically updates a column:

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = ?;
```

If soft delete is an entity state change, use `@Version` to protect it against stale updates. Business queries need to filter out deleted rows.

Regarding uniqueness, a key question is whether a business key can be reused after soft delete:

- Global unique across all rows: soft-deleted emails still hold the key.
- Partial unique index on active rows: only active customers must be unique (PostgreSQL-specific).
- Key reuse requires explicit restore/conflict rules.

PostgreSQL example:

```sql
CREATE UNIQUE INDEX uk_active_customer_email
ON customers(email)
WHERE deleted_at IS NULL;
```

Standard JPA `@UniqueConstraint` cannot express this partial index; use migration DDL.

## 37. Database constraints must be deployed via migrations

Annotation:

```java
@Column(nullable = false)
private int available;
```

does not guarantee the existing production schema has `NOT NULL`. Migration:

```sql
ALTER TABLE inventory
ALTER COLUMN available SET NOT NULL;

ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_available_nonnegative
CHECK (available >= 0);
```

Before adding constraints on a table with existing data:

1. Find violating rows.
2. Decide whether to fix/backfill or remove invalid data.
3. Deploy the migration.
4. Verify the constraint was created.
5. Update application behavior to return understandable errors.

Do not use `ddl-auto=update` as a strategy for managing production constraints.

## 38. Handling constraint violations in Spring

Unique/FK/check violations can be translated into exceptions in Spring's `DataAccessException` hierarchy, such as `DataIntegrityViolationException`.

```java
try {
    customerRepository.saveAndFlush(customer);
} catch (DataIntegrityViolationException ex) {
    throw new DuplicateCustomerEmailException(customer.getEmail(), ex);
}
```

Place handling at the appropriate transaction boundary. If the transaction has already been marked rollback-only, do not catch the error and continue writing in the same transaction.

Do not rely on constraint names inside database error messages if SQLState/vendor error codes or structured exception translation can be used. Messages can change across DB drivers/versions.

## 39. Optimistic locking and transaction propagation

A common mistake is calling a retry method inside an outer transaction:

```java
@Transactional
public void reserveWithRetry(...) {
    for (...) {
        try {
            reserveOnce(...);
        } catch (OptimisticLockException ex) {
            // Retry?
        }
    }
}
```

If `reserveOnce` joins the same default `REQUIRED` transaction, subsequent calls may remain inside an already rollback-only transaction. Retrying does not create a fresh snapshot.

To retry independently:

- The orchestrator runs outside the write transaction.
- Each attempt calls another bean with `REQUIRES_NEW` or a transaction template.
- Each attempt loads a fresh entity.
- Conflicts are handled after the attempt transaction rolls back.

Verify proxy/self-invocation and the ordering of retry/transaction interceptors in your actual Spring configuration.

## 40. Testing optimistic locking with two EntityManagers

Tests must prove two Persistence Contexts read the same version and only one write succeeds.

Pseudocode:

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

EntityTransaction txA = emA.getTransaction();
EntityTransaction txB = emB.getTransaction();

txA.begin();
txB.begin();

Inventory a = emA.find(Inventory.class, id);
Inventory b = emB.find(Inventory.class, id);

a.reserve(7);
b.reserve(6);

txA.commit();

assertThatThrownBy(txB::commit)
    .isInstanceOf(RollbackException.class);

emA.close();
emB.close();
```

The outer exception may be `RollbackException`, with a cause of `OptimisticLockException` or a provider exception. Details depend on transaction manager/test setup.

In real tests:

- Use a real database or Testcontainers.
- Use two independent EntityManagers/transactions.
- Use latches/barriers to control ordering.
- Do not use `Thread.sleep` for synchronization.
- Confirm the final row has the expected `version` and `available`.

## 41. Testing race conditions with a barrier

A concurrency test can use `CyclicBarrier`:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
CyclicBarrier barrier = new CyclicBarrier(2);

Callable<Void> task = () -> {
    transactionTemplate.executeWithoutResult(status -> {
        Inventory inventory = repository.findById(id).orElseThrow();
        await(barrier);
        inventory.reserve(7);
        entityManager.flush();
    });
    return null;
};

Future<Void> first = pool.submit(task);
Future<Void> second = pool.submit(task);
```

This is only an illustrative skeleton. The test must ensure both transactions read before either flushes, and use two genuinely independent persistence contexts. Never share one `EntityManager` across threads.

## 42. Testing conditional updates for inventory

Run two concurrent transactions reserving an amount exceeding total stock. Conditional UPDATE:

```sql
UPDATE inventory
SET available = available - 7
WHERE id = 1
  AND available >= 7;
```

If `available` starts at 10 and two requests both reserve 7:

- One UPDATE succeeds, leaving `available = 3`.
- The other UPDATE evaluates the predicate against the updated row and affects 0 rows.

Assertions:

- Total successful reservations is one.
- Final `available` equals 3.
- No negative values.

Test on the production DB vendor because locking/statement semantics must be confirmed on the target engine.

## 43. Testing UNIQUE constraints under concurrency

A test that merely calls `existsByEmail()` sequentially does not prove race safety.

A proper test must:

1. Have two independent transactions both check that the email does not exist yet.
2. Use a barrier so both pass the pre-check simultaneously.
3. Have both perform INSERT.
4. Database unique constraint allows only one transaction to commit.
5. Application converts the other transaction's failure into a clear duplicate error.

Final check:

```sql
SELECT COUNT(*)
FROM customers
WHERE email = 'same@example.test';
```

Expected count is 1.

## 44. Testing transaction rollback after conflict

When transaction B encounters an optimistic lock failure:

- B's changes in the transaction must roll back.
- Other DB operations in the same transaction must also roll back.
- Never allow partial business state to commit.

If the transaction also sends a message/email before commit, external side effects are not rolled back by the database. Use after-commit events or a transactional outbox to avoid emitting side effects before a transaction succeeds.

## 45. Transactional outbox and side effects

Order placement example:

1. Deduct inventory.
2. Create order.
3. Write outbox event.
4. Commit single transaction.
5. Worker reads outbox and publishes message.

The outbox row shares the same transaction as business changes. If the transaction rolls back, the outbox row also rolls back.

Consumers need idempotency/deduplication because message brokers can redeliver messages. Optimistic locking protects entity updates; outbox protects consistency between database commits and event publishing. The two techniques solve different problems.

## 46. How do transaction isolation and @Version work together?

`@Version` is an entity-level optimistic concurrency check. Isolation level is the database transaction's visibility/anomaly policy.

They can coexist:

- `READ COMMITTED` + `@Version`: usually suits many CRUD workloads.
- `REPEATABLE READ` + `@Version`: provider can still use the version predicate; the DB may raise different serialization/lock errors.
- `SERIALIZABLE` + `@Version`: two layers can complement each other, at higher cost.

Do not raise isolation to `SERIALIZABLE` just to mask a broken version mapping. Nor should you drop `@Version` just because the database uses `REPEATABLE READ`; exact semantics depend on the DB.

## 47. Choosing mechanisms by scenario

| Scenario | Preferred direction |
|---|---|
| Low-contention profile/catalog updates | `@Version` |
| Long form edit, client sends old state | `@Version` + ETag/expected version |
| Hot inventory row | Conditional UPDATE or `PESSIMISTIC_WRITE` |
| Unique email/SKU | `UNIQUE` + pre-check for UX |
| Valid FK required | `FOREIGN KEY` |
| Non-negative quantity/balance | `CHECK` + atomic conditional update |
| Non-overlapping bookings | Exclusion constraint or DB-appropriate locking/serializable |
| Multi-account transfer | Lock in stable order or conditional updates |
| Shared tenant quota | Guard/counter row + conditional UPDATE |
| Requests that can be resent | Idempotency key + `UNIQUE` |
| Detached entity graph updates | `@Version` + proper merge or load managed |
| Updating many rows via JPQL bulk | Explicit version predicate/increment + clear context |

## 48. Common implementation mistakes

| Mistake | Consequence |
|---|---|
| Missing `@Version` when stale update detection is needed | Lost update |
| Setting version manually | Breaks concurrency metadata |
| Only checking `exists` before insert | Race condition creates duplicates |
| Only validating in Java | Other writers can write invalid data |
| Expecting CHECK to validate across multiple rows | Cross-row invariants remain unprotected |
| Retrying inside a rollback-only transaction | Retry lacks a fresh transaction/snapshot |
| Unbounded retries | Increases load and prolongs contention |
| Retrying non-idempotent operations | Duplicated side effects/commands |
| Holding pessimistic locks too long | Blocking, timeouts, deadlocks |
| Locking rows in arbitrary order | Deadlocks become likely |
| Bulk updates without incrementing version | Bypasses optimistic semantics |
| Bulk updates without clearing context | Managed entities become stale |
| Adding `@Version` only on child | Does not protect aggregate root invariants |
| Pre-checking version in Java without `@Version` | Race between check and write |
| Sharing `EntityManager` across threads | Persistence Context is not thread-safe |
| Testing concurrency with `sleep` | Flaky and fails to control interleaving |
| Treating flush as commit | Misunderstands visibility and durability |

## 49. Workflow for handling a concurrent update

```mermaid
flowchart TD
    A["Receive command"] --> B["Open transaction"]
    B --> C["Load entity and version"]
    C --> D["Validate domain invariants"]
    D --> E["Modify managed state"]
    E --> F["Flush/commit"]
    F --> G{"Conflict?"}
    G -->|"No"| H["Commit succeeded"]
    G -->|"Yes"| I["Rollback transaction"]
    I --> J{"Safe to retry?"}
    J -->|"No"| K["Return conflict to caller"]
    J -->|"Yes"| L["Open new transaction"]
    L --> M["Load fresh state and recalculate"]
    M --> D
```

Constraint violations and insufficient stock are different business outcomes from an optimistic stale state. Do not retry unconditionally when a new transaction reads state and confirms the operation is no longer valid.

## 50. Lab 1: lost update and @Version

1. Create an `Inventory` entity with `id`, `available`.
2. Write a test without `@Version`.
3. Use two EntityManagers to load the same row.
4. Update from both transactions.
5. Observe the lost update.
6. Add `@Version`.
7. Repeat and confirm one transaction receives a conflict.
8. Assert the final state was not silently overwritten.

## 51. Lab 2: optimistic retry

1. Create a `reserveOnce` method with `REQUIRES_NEW`.
2. Create an orchestrator retrying up to three times.
3. Catch the right optimistic locking exception after rollback.
4. Load a fresh entity on each attempt.
5. Do not retry `InsufficientStockException`.
6. Record conflict/retry metrics.
7. Test both a successful retry and exhausting the retry limit.

## 52. Lab 3: unique key race

1. Add a unique constraint on customer email.
2. Write two transactions that both pre-check email.
3. Synchronize with a barrier.
4. Let both insert.
5. Assert one commits successfully and the other fails as a duplicate.
6. Assert the database contains only one row.

## 53. Lab 4: conditional inventory update

1. Create inventory with `available = 10`.
2. Write a JPQL bulk update or native SQL conditional update.
3. Concurrently run two requests reserving 7.
4. Check affected row counts.
5. Assert only one reservation succeeds.
6. Assert `available = 3`.
7. Verify the persistence context does not hold a stale `Inventory` object.

## 54. Lab 5: pessimistic locking

1. Create a repository method using `PESSIMISTIC_WRITE`.
2. Open two transactions.
3. Transaction A acquires the lock and holds it briefly.
4. Transaction B attempts to acquire the lock.
5. Observe wait/timeout.
6. Commit A.
7. Confirm B reads the new state.
8. Try locking two accounts in opposite orders to study deadlocks.

## 55. Lab 6: write skew

1. Create a `shift_doctors` table with two doctors currently `on_call`.
2. Write two transactions reading both rows.
3. Each transaction switches a different doctor off.
4. Observe that both committing can break the invariant.
5. Add a guard row/lock or `SERIALIZABLE`.
6. Repeat and confirm the invariant holds.

## 56. Lab 7: booking overlap

1. Create a `bookings` table.
2. Write an overlap pre-check.
3. Run two transactions both passing the pre-check and inserting overlapping intervals.
4. Observe the race.
5. Add an exclusion constraint if using PostgreSQL.
6. Or lock the resource row inside the transaction.
7. Assert only one active booking is accepted.

## 57. Lab 8: API ETag and stale commands

1. GET Order and return ETag from version.
2. Clients A and B both read version 5.
3. A updates with `If-Match` version 5.
4. B updates with `If-Match` version 5 after A commits.
5. Return 412 or 409 per API contract.
6. Verify `@Version` still protects races after the comparison step.
7. Test the case where a request does not dirty the entity.

## 58. Lab 9: idempotency and retries

1. Create `idempotency_records` with unique tenant/key.
2. Send the same request twice.
3. Send two requests concurrently.
4. Only one business operation is executed.
5. Repeated requests return the stored result.
6. Reusing the key with a different request hash must be rejected.
7. Test that a transaction rollback does not leave a bogus idempotency record.

## 59. Self-check questions

1. Why don't individual transactions automatically prevent lost updates?
2. What information does optimistic locking rely on?
3. Where is `@Version` declared?
4. Which version types are portable under Jakarta Persistence?
5. Why should you not set version manually?
6. How does Hibernate detect stale updates?
7. At what points can a conflict surface?
8. Why should you not continue using a transaction after a persistence exception?
9. What transaction boundary does optimistic locking retry require?
10. Why must a retry load a fresh entity?
11. When should you not retry?
12. What problem does an idempotency key solve?
13. Does `@Version` replace `UNIQUE`?
14. Why does `existsByEmail` followed by save still race?
15. What invariant does a foreign key protect?
16. Which kind of invariants can a row-level `CHECK` not solve?
17. How does a conditional `UPDATE` protect inventory?
18. Why don't bulk JPQL updates automatically apply `@Version`?
19. What DB operation does `PESSIMISTIC_WRITE` typically correspond to?
20. Why is holding a lock during an HTTP call dangerous?
21. How can deadlocks be reduced?
22. Does `@Version` on a child protect an aggregate root invariant?
23. What is write skew?
24. When is `SERIALIZABLE` needed?
25. Why does `SERIALIZABLE` still need retries?
26. How do you protect a quota across multiple requests?
27. Does a simple unique constraint handle booking overlap across two timestamps?
28. Why must `@Lock` run inside a transaction?
29. How do `ETag`/`If-Match` relate to `@Version`?
30. Why is pre-checking `expectedVersion` in Java insufficient?
31. Why must `EntityManager` not be shared across threads?
32. How do you test concurrency reliably?

**Hints:** (1) transactions can both read an old snapshot; (2) the version read; (3) the entity's version property; (4) `int`/`Integer`, `short`/`Short`, `long`/`Long`, `Timestamp`; (5) the provider manages the metadata; (6) `UPDATE`/`DELETE` with ID and version predicate; (7) merge, flush, or commit; (8) transaction may be rollback-only; (9) a new transaction per attempt; (10) needs a fresh snapshot; (11) validation/business/non-idempotent errors; (12) repeated requests; (13) no; (14) race between `SELECT` and `INSERT`; (15) reference to an existing row; (16) cross-row sums/overlaps; (17) predicate and decrement in one statement; (18) bulk DML bypasses managed lifecycle; (19) `SELECT FOR UPDATE` depending on DB; (20) holds locks long; (21) stable lock ordering and short transactions; (22) no if root version does not change; (23) updating different rows breaks a shared invariant; (24) serializable semantics needed; (25) DB can abort transactions; (26) guard row/conditional update; (27) no; (28) locks live within a transaction; (29) version acts as precondition token; (30) race after compare; (31) Persistence Context is not thread-safe; (32) two independent transactions/contexts, barriers, and a real DB.

## 60. Principles to remember

1. **Transactions alone do not solve every race condition.** Two transactions can still read the same snapshot and overwrite each other.
2. **`@Version` detects stale updates on versioned entities.** Hibernate uses ID and version predicates when synchronizing state.
3. **Version is provider-managed metadata.** Never increment it manually or use it as a business counter.
4. **Optimistic conflicts can appear at merge, flush, or commit.** Catch errors at the appropriate transaction boundary.
5. **After a persistence exception, roll back the transaction and discard that attempt's Persistence Context.**
6. **Retries must execute the entire use case in a new transaction**, load fresh state, and recalculate business decisions.
7. **Only retry safely resolvable errors.** Cap attempts and ensure idempotency.
8. **`@Version` does not replace `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, or `CHECK`.** Each constraint protects a different kind of invariant.
9. **Application pre-checks do not replace database constraints** because a race exists between checking and writing.
10. **Conditional UPDATE protects check-and-modify operations in one statement**, fitting inventory/quotas.
11. **Bulk JPQL/native DML does not automatically run dirty checking/version semantics like managed entity updates.** Write explicit version predicates/increments and synchronize the Persistence Context.
12. **`PESSIMISTIC_WRITE` locks rows inside a transaction.** Keep transactions short, lock in a stable order, and handle timeouts/deadlocks.
13. **`@Version` only protects the row/version being updated.** Multi-row invariants require guard rows, constraints, locking, or suitable isolation.
14. **`SERIALIZABLE` can abort transactions.** The application must still handle serialization failures and retry with limits.
15. **Idempotency keys protect against repeated client requests.** Use unique constraints and save results in the same transaction as business changes.
16. **Concurrency tests need two independent transactions/Persistence Contexts**, barriers/latches, and an appropriate database vendor.
17. **Mapping annotations do not deploy production schemas.** Use versioned migrations and verify constraints actually exist.

Good concurrency design starts by identifying invariants and where those invariants are enforced. `@Version` fits when multiple actors edit the same entity and stale state must be detected. `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` protect data regardless of which writer accesses it. Conditional `UPDATE` atomically handles operations like deducting inventory; pessimistic locks and `SERIALIZABLE` suit more complex invariants when tightly scoped. Test with independent transactions on the target database to prove final data remains valid under concurrent load.

### Official References

- [Hibernate ORM User Guide — Locking](https://docs.hibernate.org/orm/current/userguide/html_single/)
- [Hibernate ORM User Guide — Transactions and concurrency](https://docs.hibernate.org/orm/current/userguide/html_single/)
- [Hibernate ORM Javadocs — LockModeType](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/LockMode.html)
- [Jakarta Persistence API — Version](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/version)
- [Jakarta Persistence API — LockModeType](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/lockmodetype)
- [Spring Data JPA Reference — Locking](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)
- [Spring Framework Reference — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [PostgreSQL Documentation — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html)
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [Testcontainers for Java](https://java.testcontainers.org/)
