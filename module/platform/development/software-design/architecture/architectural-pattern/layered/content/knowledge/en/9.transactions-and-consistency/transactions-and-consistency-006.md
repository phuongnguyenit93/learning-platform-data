# Transactions and Consistency

## Evaluating Isolation Levels in Read-Check-Update Workflows

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning to organize software using layered architecture** — a use case often reads current data, checks a business condition, and then writes changes. Examples include reading remaining inventory, checking sufficient stock, and deducting inventory; reading a balance, verifying sufficient funds, and transferring money; or checking room availability before confirming a booking.

This workflow looks sequential within a single request, yet multiple requests can run concurrently. If two transactions both read the same stale state, both may pass the check and update based on assumptions that are no longer valid. The **isolation level** determines which concurrent changes a transaction can observe and how the database handles conflicts. Choosing an isolation level should be based on business invariants, query patterns, and the cost of locking or retrying.

This lesson uses an inventory reservation example in Java/Spring and relational databases. Isolation levels have standard SQL names, but implementation details and default levels may differ across PostgreSQL, MySQL/InnoDB, Oracle, and other DBMS engines.

## 1. Why Can Read-Check-Update Go Wrong?

Suppose a product has only one unit left. Two customers submit purchase requests nearly simultaneously. Each request runs in its own transaction:

```text
Time          Transaction A                 Transaction B
-----------   ----------------------------  ----------------------------
t1            BEGIN
t2            SELECT available -> 1
t3                                          BEGIN
t4                                          SELECT available -> 1
t5            Check: 1 >= 1, passes
t6                                          Check: 1 >= 1, passes
t7            UPDATE available = 0
t8            COMMIT
t9                                          UPDATE available = 0
t10                                         COMMIT
```

Both transactions rely on the value `1` they read. If each transaction writes the new value computed from its stale in-memory copy, both may complete even though only one unit existed. This is a form of **lost update**: the later transaction's change invalidates the earlier change. Depending on the SQL statements and the DBMS locking mechanism, exact symptoms vary; the core issue is that the check and the write are not protected as an atomic operation.

A transaction does not automatically make a `SELECT -> check in Java -> UPDATE` sequence uninterruptible. `@Transactional` defines the transaction scope, while isolation, locks, versions, or conditional update statements determine how concurrency between transactions is handled.

### The Invariant to Protect

Before choosing isolation, express the business condition as a verifiable invariant. For inventory:

\[
available \geq 0
\]

And a purchase request for quantity `q` may only be accepted if:

\[
available_{before} \geq q
\]

Once accepted, the remaining quantity must be:

\[
available_{after} = available_{before} - q
\]

If the invariant involves only a single row, a conditional update statement can protect it very effectively. If the condition depends on multiple rows or aggregates across records, stronger locking or isolation must be considered.

## 2. Read and Write Phenomena Under Concurrency

The following terms describe issues that can appear when multiple transactions access data concurrently:

| Phenomenon | Description | Example |
| --- | --- | --- |
| Dirty read | Reading uncommitted data written by another transaction | A reads a new balance updated by B; B later rolls back |
| Non-repeatable read | Re-reading the same row in one transaction and getting a different value because another transaction committed changes | A reads quantity 5; B updates it to 3 and commits; A reads again and sees 3 |
| Phantom read | Re-running a query with a predicate and seeing the set of matching rows change because another transaction inserted/deleted rows or caused rows to start/stop matching | A counts `PENDING` orders; B inserts a `PENDING` order; A recounts and sees more |
| Lost update | An update based on a stale value overwrites or invalidates a concurrent update | Two transactions both read 10, both compute 9, and sequentially write 9 |
| Write skew | Two transactions read the same overall state and then modify different rows; individual updates do not conflict directly, but the combined outcome violates an invariant | Two doctors are on call; each sees the other on call and drops off shift, leaving nobody on call |

Dirty read, non-repeatable read, and phantom read are the phenomena traditionally used to define isolation levels in the SQL standard. Lost update and write skew help analyze practical conflicts where looking only at those three read phenomena is insufficient. Not every DBMS classifies or prevents these phenomena using the same mechanism.

### Write Skew in Multi-Row Checks

Suppose a rule states that at least one staff member must always be on call. Two transactions both read both on-call rows and see both staff members on duty. Transaction A updates staff A to off-duty; transaction B updates staff B to off-duty. Because the two transactions write to different rows, some snapshot-based isolation mechanisms may allow both to commit, leaving zero staff on call.

This is not merely a lost update on a single row. To prevent write skew, you can lock a representative row for the schedule, use a data design with appropriate constraints, or use `SERIALIZABLE` and handle rejected transactions. Locking only the individual row each transaction modifies may not suffice when the business condition spans a set of rows.

## 3. Evaluating Isolation Levels

The SQL standard defines isolation levels by the read phenomena a transaction must prevent. The table below describes the general standard interpretation; do not infer exact locking mechanics or the behavior of every DBMS solely from the level name.

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read | Characteristics and Cost |
| --- | --- | --- | --- | --- |
| `READ UNCOMMITTED` | Possible | Possible | Possible | Weakest level; some DBMSs do not truly support it and treat it as `READ COMMITTED` |
| `READ COMMITTED` | Prevented | Possible | Possible | Each statement reads only committed data per DBMS rules; often a good balance for CRUD |
| `REPEATABLE READ` | Prevented | Prevented per standard definition | Standard allows phantoms | Keeps repeated reads more consistent; phantom and snapshot handling depend on DBMS |
| `SERIALIZABLE` | Prevented | Prevented | Prevented | Outcome is equivalent to a valid serial execution order; may lock, wait, or abort transactions to avoid unsafe schedules |

The three read-phenomenon columns in the table do not describe every kind of write conflict. In particular, you cannot look at the name `REPEATABLE READ` alone and conclude that lost updates or write skew are always prevented; examine the DBMS mechanism, how update statements are written, and how the application detects conflicts.

`SERIALIZABLE` does not mean transactions are forced to run strictly one after another. A DBMS may allow concurrent execution whenever the result is equivalent to a serial order; when it detects a conflict that cannot be safely ordered, it may reject one transaction. The application must be ready to retry transactions failing serialization when appropriate.

### The Same Level Name Does Not Guarantee Identical Behavior

An isolation level is a logical contract, while execution mechanics depend on the DBMS:

- PostgreSQL uses MVCC. `READ COMMITTED` creates a snapshot per statement; `REPEATABLE READ` keeps a stable snapshot for the transaction and prevents phantoms in PostgreSQL's implementation, though serialization anomalies/write skew can still occur. `SERIALIZABLE` uses Serializable Snapshot Isolation and may abort a transaction when risk is detected.
- MySQL/InnoDB defaults to `REPEATABLE READ`. Consistent reads, locking reads, and gap/next-key locks behave differently; locking reads like `SELECT ... FOR UPDATE` can lock key ranges to protect certain query conditions.
- Oracle commonly defaults to `READ COMMITTED` and provides `SERIALIZABLE` with semantics that must be understood from Oracle's documentation.

Therefore, inspect the documentation and configuration of the exact DBMS in use. Do not pick `REPEATABLE READ` just because the name sounds strong enough; confirm it protects the specific invariant given your data model and query types.

## 4. When Is READ COMMITTED Enough?

`READ COMMITTED` is usually appropriate when each statement can tolerate seeing the latest committed data at statement execution time and the business does not need a consistent snapshot across multiple reads. It prevents dirty reads but does not by itself stop two transactions from passing a check based on stale data.

For instance, if a screen displays product details and each query can reflect recent updates, `READ COMMITTED` is usually enough. However, if the application reads stock and checks it before deducting, an additional protection mechanism is needed for the update step.

Do not raise isolation for every transaction on gut instinct. Stronger isolation can increase wait times, lock contention, deadlocks, or transaction aborts requiring retries. Identify precisely what must always hold true after transactions complete.

## 5. Protecting the Read-Check-Update Workflow

There are several ways to protect this workflow. The choice depends on whether the invariant involves one row or multiple rows, contention levels, wait tolerance, and retry costs.

### Approach 1: Conditional Update in One Statement

If you only need to deduct quantity for a single product, combine the condition and update into a single SQL statement:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :productId
  AND available >= :quantity;
```

After execution, check the number of affected rows:

- `1` row updated: sufficient stock existed at write time; deduction succeeded.
- `0` rows updated: product not found or insufficient stock; the application handles per business contract.

Because checking and modifying occur in a single atomic database statement, two transactions cannot both succeed based on a stale value for that same update condition. The statement still needs to run in an appropriate transaction if it is part of a workflow writing multiple related pieces of data.

Spring Data JPA example:

```java
public interface InventoryJpaRepository
        extends JpaRepository<InventoryRow, UUID> {

    @Modifying
    @Query("""
        update InventoryRow i
           set i.available = i.available - :quantity
         where i.productId = :productId
           and i.available >= :quantity
        """)
    int reserveIfAvailable(
        @org.springframework.data.repository.query.Param("productId") UUID productId,
        @org.springframework.data.repository.query.Param("quantity") int quantity);
}
```

```java
@Service
class ReserveInventoryService {
    private final InventoryJpaRepository inventory;

    ReserveInventoryService(InventoryJpaRepository inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void reserve(UUID productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        int updated = inventory.reserveIfAvailable(productId, quantity);
        if (updated == 0) {
            throw new InsufficientInventoryException(productId);
        }
    }
}
```

This is a simplified example. Check how your ORM handles bulk updates, the persistence context, and synchronization with previously loaded entities. If the transaction continues using an already managed entity, refreshing or clearing may be required to avoid reading stale in-memory state. Additionally, add a database constraint enforcing `available >= 0` as an extra layer of defense.

### Approach 2: Pessimistic Locking on Read

When you must read multiple fields, evaluate rules, and then update the same row, you can lock the row before checking. Other transactions wanting to lock or update that row must wait or fail depending on timeouts and the DBMS.

```java
public interface InventoryJpaRepository
        extends JpaRepository<InventoryRow, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from InventoryRow i where i.productId = :productId")
    Optional<InventoryRow> findForUpdate(
        @org.springframework.data.repository.query.Param("productId") UUID productId);
}
```

```java
@Transactional
public void reserve(UUID productId, int quantity) {
    InventoryRow row = inventory.findForUpdate(productId)
        .orElseThrow(ProductNotFoundException::new);

    if (row.getAvailable() < quantity) {
        throw new InsufficientInventoryException(productId);
    }

    row.setAvailable(row.getAvailable() - quantity);
}
```

The lock must be acquired inside the transaction and held until the transaction ends. The second transaction reads and checks after acquiring the lock, so it sees the updated state per the DBMS mechanism. Pessimistic locking fits when conflicts are frequent and waiting is acceptable, though it reduces concurrency and introduces deadlock risk. Keep transactions short, acquire multiple locks in a consistent order, and configure appropriate timeouts.

Locking one row does not automatically protect conditions over non-existent rows or multi-row aggregations. When querying by ranges or predicates, understand row locks, gap locks, predicate locks, or the equivalent DBMS mechanism.

### Approach 3: Optimistic Locking with Version

When conflicts are infrequent, optimistic locking can be used. The entity has a version field; when updating, the ORM writes only if the database version still equals the read version. If another transaction updated first, the current transaction's update affects zero rows and raises a conflict error.

```java
@Entity
class InventoryRow {
    @Id
    private UUID productId;

    private int available;

    @Version
    private long version;
}
```

With JPA, errors typically surface as `OptimisticLockException` or a corresponding Spring wrapper such as `ObjectOptimisticLockingFailureException`. The application must treat this as a concurrency conflict, not a success. You can prompt the user to try again or perform a bounded retry if the operation is idempotent and permitted by the business.

Optimistic locking fits read-heavy workloads with rare conflicts. It protects concurrent updates on the versioned entity; it does not automatically protect an invariant depending on multiple independent rows unless those rows are versioned/checked within the same mechanism.

### Approach 4: SERIALIZABLE for Complex Invariants

If a condition depends on a set of rows — for example, total booked rooms not exceeding capacity, or always keeping at least one staff member on call — `SERIALIZABLE` may be needed if the invariant cannot be expressed via constraints, atomic updates, or targeted locks.

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void confirmBooking(BookingCommand command) {
    // Read used spots and limit.
    // Check business condition.
    // Write new booking.
}
```

At this level, the database may block, delay, or abort a transaction to guarantee an outcome equivalent to a serial order. Serialization errors or deadlocks can occur even without syntax or code bugs. When retrying, you must re-run **the entire transaction** from the start with fresh data, not merely repeat the final UPDATE statement.

`SERIALIZABLE` is a powerful tool, not a free one. Use it only when the invariant requires it and the team has designed retry, timeout, and side-effect handling. Do not send emails, call payment gateways, or publish irreversible messages before the transaction commits successfully; use a transactional outbox for messages that must be emitted post-commit.

## 6. Choosing a Strategy by Invariant Type

| Condition Type | Approach to Consider First | When Stronger Isolation/Locking Is Needed |
| --- | --- | --- |
| Single row with arithmetic condition, e.g., non-negative stock | `UPDATE ... WHERE available >= :q` and check affected row count | When other related changes must remain consistent simultaneously |
| Single entity edited by multiple users, rare conflicts | Optimistic locking with `@Version` | When conflicts are frequent or waiting to read latest state is required |
| Single row requiring multi-step read-then-decide, high contention | Pessimistic write lock | When row locks cannot protect conditions across a dataset |
| Invariant spanning multiple rows or predicates | Constraints, data design, appropriate range locking, or `SERIALIZABLE` | When weaker approaches cannot be proven to preserve the invariant |
| Display-only data where slight staleness is acceptable | `READ COMMITTED` or an appropriate read model | When data drives a write with business impact |

Choose the smallest mechanism that fully protects the invariant, then verify with concurrency tests against the real DBMS. One transaction may use the DBMS default isolation while another needs a stronger level. Raising isolation globally across the whole application is unnecessary.

## 7. Configuring Isolation in Spring

Spring lets you declare isolation on `@Transactional`:

```java
@Transactional(isolation = Isolation.READ_COMMITTED)
public OrderSummary getOrderSummary(OrderId id) {
    // Read data for query.
}
```

```java
@Transactional(isolation = Isolation.REPEATABLE_READ)
public ReportSnapshot buildReport(ReportFilter filter) {
    // Multiple reads needing a consistent snapshot per DB semantics.
}
```

`Isolation.DEFAULT` uses the default level of the transaction manager/database. Therefore, the exact same application config can behave differently when switching DBMS engines or changing server settings. `@Transactional` is also commonly applied via Spring proxies; calling another transactional method on the same object (self-invocation) bypasses the proxy by default. Place transaction boundaries on beans/methods invoked through proxies or configure transactions explicitly.

If a method joins an already active transaction, the isolation attribute of the nested call does not necessarily change the existing isolation level. Understand your application's propagation and transaction manager; do not assume an annotation on a child method upgrades the parent transaction's isolation.

## 8. Retries, Concurrency Errors, and Side Effects

When the database reports an optimistic conflict, serialization failure, or deadlock, the application must classify the error and decide whether to retry:

- Only retry recoverable errors, with bounded attempts, delays, or backoff.
- Retry the entire unit of work in a new transaction to read the freshest state.
- Ensure the operation is idempotent or uses an idempotency key so orders, payments, or records are not duplicated.
- Do not retry stable business failures such as out-of-stock or insufficient balance unless new data changes the condition.
- Avoid external side effects before commit; use an outbox or compensating workflows when coordinating across systems.

Do not put a retry loop inside a transaction already marked rollback-only and keep reusing that transaction. Retries must occur at a boundary capable of opening a new transaction, such as an outer orchestration layer or a retry mechanism configured cleanly with the transaction interceptor.

## 9. Testing Concurrent Workflows

Standard tests running a single transaction cannot prove a read-check-update workflow is safe. Real contention is required:

1. Use at least two independent connections/transactions against the same database type the application runs in production.
2. Use a latch or barrier so both transactions read before allowing updates, creating a controlled race condition.
3. Run multiple concurrent requests trying to reserve limited stock.
4. Verify quantity remains non-negative, successful requests never exceed initial quantity, and failed requests receive the proper business error.
5. With optimistic locking or `SERIALIZABLE`, verify conflict errors are detected and retries do not create duplicate side effects.

Do not rely solely on H2 or mock databases if locking, snapshot, and isolation semantics differ from the production DBMS. For critical rules, run integration tests on the matching engine or compatible configuration. Tests must verify both final outcomes and how the application handles concurrency errors.

## Self-Check

1. Why does `@Transactional` at the default level not automatically protect a read-check-update sequence?
2. What does `READ COMMITTED` prevent, and what issues does it still allow in a read-check-update workflow?
3. When can an `UPDATE ... WHERE available >= :quantity` statement protect an invariant better than reading and updating in Java?
4. How does optimistic locking with `@Version` detect conflicts, and what are its limitations?
5. Why can multi-row write skew still occur even when two transactions never update the same row?
6. When the database aborts a transaction due to a serialization failure, at what scope should the retry happen?
