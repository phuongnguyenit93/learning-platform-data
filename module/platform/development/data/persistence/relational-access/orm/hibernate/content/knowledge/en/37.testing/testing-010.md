# Testing Optimistic Locking, Pessimistic Locking, and Concurrent Transactions

When multiple requests read and modify the same record concurrently, the final outcome depends on how the application and database coordinate transactions. Two people editing an order simultaneously, two requests deducting inventory together, or two workers claiming the same job can all cause conflicts. Without proper control, one write can silently overwrite another, or a business invariant can break even though each individual transaction succeeded.

Hibernate and Jakarta Persistence support two common mechanisms:

- **Optimistic locking:** lets multiple transactions read and work independently; when writing, checks whether data was modified by another transaction since being read. The standard approach uses a `@Version` attribute.
- **Pessimistic locking:** instructs the database to lock a row or set of rows during a transaction. Another transaction needing a conflicting lock must wait or fail per timeout/deadlock policy.

Testing these two mechanisms cannot simply call a repository twice sequentially. You must create **genuinely independent transactions**, each with its own Persistence Context/EntityManager, and coordinate when reads, locks, writes, and commits happen. If a test fails to reproduce real contention, it can pass even while production suffers lost updates.

This lesson belongs to the **Testing** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Examples use Hibernate ORM 6.x, Jakarta Persistence, JUnit 5, and Spring transaction infrastructure. Lock timeouts, SQL locking, and isolation behaviors must be verified on your real DBMS/driver because differences exist across management systems.

## 1. The Problem to Test

Suppose an `accounts` table:

~~~text
accounts
id | balance | version
7  | 1000    | 0
~~~

Two transactions both read balance 1000:

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: Read balance 1000
    B->>DB: Read balance 1000
    A->>DB: Write balance 900
    DB-->>A: Commit
    B->>DB: Write value calculated from old state
    DB-->>B: Commit or conflict
~~~

If B writes a value computed from the stale snapshot without detecting that A already committed, the result can be a **lost update**. Two withdrawals of 100 must yield a balance of 800; if both calculate from 1000 and write 900, one withdrawal is lost.

A concurrency test must answer:

1. Did both transactions genuinely read the same version/state?
2. Which transaction is allowed to commit?
3. Should the other transaction wait, fail, or retry?
4. Does the final data preserve the invariant?
5. Does the failed transaction roll back cleanly?
6. Does the outcome match the production DBMS?

## 2. Distinguish Isolation Levels and Locking

| Mechanism | Role |
| --- | --- |
| Transaction isolation | Governs how much a transaction observes changes from other transactions |
| Optimistic locking | Detects whether an entity changed relative to the version read |
| Pessimistic locking | Holds a database lock on resources during a transaction |
| Database constraints | Blocks invariant-violating states even across competing writers |
| Atomic SQL update | Combines condition check and mutation into a single statement |

Common isolation levels are READ UNCOMMITTED, READ COMMITTED, REPEATABLE READ, and SERIALIZABLE. Permitted anomalies differ by DBMS. Higher isolation levels do not automatically protect every business invariant.

### 2.1. Anomalies to Understand

- **Lost update:** two transactions write based on the same stale state and one write overwrites the other.
- **Non-repeatable read:** the same transaction reads a row twice and receives two different values after another transaction commits.
- **Phantom rows:** a predicate query re-runs and sees new or deleted rows committed by another transaction.
- **Write skew:** two transactions read multiple rows and modify different rows, yet the combined result violates a shared invariant. Per-row versions may miss this because neither row is modified by both.

For write skew, you may need to lock an aggregate/root row, add a database constraint, or use SERIALIZABLE isolation rather than merely adding `@Version` to every entity.

## 3. Optimistic Locking with @Version

Jakarta Persistence supports a version attribute to detect conflicts when updating/deleting an entity.

~~~java
@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() {}

    public BigDecimal getPrice() {
        return price;
    }

    public long getVersion() {
        return version;
    }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
~~~

Hibernate manages the version when writing the entity. Conceptual SQL shape:

~~~sql
update products
set price = :newPrice,
    version = :nextVersion
where id = :id
  and version = :versionReadEarlier;
~~~

If the row already has a newer version, the predicate matches nothing. Hibernate sees no row updated as expected and reports an optimistic locking conflict, typically via `OptimisticLockException` or its corresponding Spring-translated exception.

### 3.1. The Version Attribute

JPA supports numeric and temporal version types per specification/provider. Numeric versions are usually easier to test and less sensitive to DB/driver timestamp precision.

Never increment versions manually via business setters. Hibernate owns the version of versioned entities; manual overwrites corrupt semantics.

### 3.2. Where Do Exceptions Surface?

Conflicts can be detected at:

- `EntityManager.merge()` or synchronization of detached state.
- `flush()` when Hibernate executes UPDATE/DELETE.
- `commit()` because commit can trigger flush.

A setter only changes Java state; SQL normally does not execute until flush/commit. Tests should not assert exceptions right on the setter line.

### 3.3. Detached Entities and Merge

`merge(detached)` copies the detached object's state into a managed instance and returns that managed instance. Never keep using the detached object as if it were attached.

If the detached instance carries an old version, conflict detection can occur at merge/flush/commit. Tests must create two snapshots in separate persistence contexts to reproduce this scenario.

## 4. Testing Optimistic Conflicts with Two EntityManagers

A trustworthy test must use two independent EntityManagers and two independent transactions. Never share an EntityManager across threads because EntityManager/Hibernate Session are not thread-safe.

Suppose Product 42 starts with price 100 and version 0:

~~~text
Transaction A reads price=100, version=0
Transaction B reads price=100, version=0
Transaction A changes price=120 and commits
Transaction B changes price=110 then flushes/commits
Expected outcome: B receives optimistic conflict
Final database state: price=120
~~~

### 4.1. Coordinating with CountDownLatch

The JUnit 5 example below demonstrates creating a controlled race. Fixture Product 42 must be committed before the test runs. Each worker opens its own EntityManager:

~~~java
@Test
void staleWriterMustFailWithOptimisticLocking() throws Exception {
    CountDownLatch staleReadCompleted = new CountDownLatch(1);
    CountDownLatch winnerCommitted = new CountDownLatch(1);

    ExecutorService pool = Executors.newSingleThreadExecutor();

    try {
        Future<Boolean> staleWriter = pool.submit(() -> {
            try (EntityManager em =
                    entityManagerFactory.createEntityManager()) {

                EntityTransaction tx = em.getTransaction();
                tx.begin();

                try {
                    Product product = em.find(Product.class, 42L);

                    assertEquals(
                            new BigDecimal("100.00"),
                            product.getPrice()
                    );

                    staleReadCompleted.countDown();
                    await(winnerCommitted);

                    product.changePrice(
                            new BigDecimal("110.00")
                    );

                    em.flush();
                    tx.commit();

                    return false;
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    return containsOptimisticLockFailure(ex);
                }
            }
        });

        assertTrue(
                staleReadCompleted.await(10, TimeUnit.SECONDS)
        );

        try (EntityManager em =
                entityManagerFactory.createEntityManager()) {

            EntityTransaction tx = em.getTransaction();
            tx.begin();

            try {
                Product product = em.find(Product.class, 42L);
                product.changePrice(new BigDecimal("120.00"));
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            winnerCommitted.countDown();
        }

        assertTrue(staleWriter.get(10, TimeUnit.SECONDS));

        try (EntityManager verify =
                entityManagerFactory.createEntityManager()) {
            Product current = verify.find(Product.class, 42L);

            assertEquals(
                    new BigDecimal("120.00"),
                    current.getPrice()
            );
            assertEquals(1L, current.getVersion());
        }
    } finally {
        pool.shutdownNow();
    }
}
~~~

Helpers `await` and `containsOptimisticLockFailure` must be implemented in the test fixture. The exception helper should walk the cause chain looking for `OptimisticLockException` or the corresponding provider/Spring exception; never treat every `RuntimeException` as a conflict.

Bounded wait helper example:

~~~java
private static void await(CountDownLatch latch) {
    try {
        if (!latch.await(10, TimeUnit.SECONDS)) {
            throw new AssertionError(
                    "Timed out waiting for transaction"
            );
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(ex);
    }
}
~~~

### 4.2. Why Is This Test Meaningful?

- The stale writer finishes reading before the newer writer commits.
- The newer writer commits on a different EntityManager.
- The stale writer proceeds only after the newer writer commits.
- The two transactions do not share a Persistence Context.
- The conflict is observed at the flush/commit boundary, where the version check actually happens.
- A fresh EntityManager verifies the final database state.

The fixture must commit before both workers start. If the test uses Spring's default transaction that rolls back at test end, the uncommitted fixture may be invisible to other connections/threads.

### 4.3. Avoid Fake Tests

- Do not use the same EntityManager for two "transactions."
- Do not run two updates sequentially inside the same Persistence Context.
- Do not catch any `RuntimeException` and treat it as an optimistic conflict.
- Do not assert only the exception while ignoring the final database state.
- Do not verify outcomes through an object still sitting in the old L1 cache.

## 5. Testing Optimistic Locking with Spring TransactionTemplate

In Spring, `TransactionTemplate` creates explicit transactions per task. A shared EntityManager proxy injected via `@PersistenceContext` resolves to the target EntityManager bound to the active transaction/thread when the transaction manager is configured properly.

Example skeleton:

~~~java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

Future<?> writer = executor.submit(() ->
    tx.execute(status -> {
        Product product =
                entityManager.find(Product.class, 42L);

        // Read, coordinate barrier, and mutate entity.
        product.changePrice(new BigDecimal("120.00"));
        entityManager.flush();

        return null;
    })
);
~~~

This is only a skeleton; a full test requires two tasks, barriers, and exception assertions as shown earlier. Never pass a raw EntityManager opened on the test thread to a worker. For complex concurrency tests, calling `EntityManagerFactory.createEntityManager()` inside each task clarifies lifecycle ownership.

## 6. Testing Lost Updates with a Counter

~~~java
@Entity
public class DownloadCounter {

    @Id
    private Long id;

    private long count;

    @Version
    private long version;

    protected DownloadCounter() {}

    public void increment() {
        count++;
    }

    public long getCount() {
        return count;
    }
}
~~~

Suppose the initial count is 0. Two transactions both read 0 and both increment.

Without optimistic locking, both can write 1; one increment is lost. With `@Version`, one transaction commits and the stale transaction receives a conflict.

Assertions should confirm:

- At least one transaction succeeds.
- The stale writer receives an optimistic failure.
- Final count is 1 without retries.
- Version increments with the number of committed updates.
- No write silently overwrites the other transaction's state.

### 6.1. Retries Can Make Final Count Equal 2

If the business permits retries, the failed transaction must **re-read fresh state and recompute the command** in a new transaction. After a successful retry, count can equal 2.

Never retry by re-flushing the old detached snapshot. For inventory decrements, retries must re-check available quantity; if insufficient, the right outcome is a business rejection. Side effects like sending email, transferring funds, or publishing messages require idempotency/outbox to avoid duplicates on retry.

### 6.2. Retry Only Retryable Errors

Optimistic conflicts, deadlocks, lost connections, constraint violations, and business validation failures have different policies. Classify exceptions, cap retry attempts, and apply appropriate backoff; never retry infinitely or retry every `RuntimeException`.

## 7. Pessimistic Locking with LockModeType

Jakarta Persistence provides lock modes:

| Lock mode | General meaning |
| --- | --- |
| `PESSIMISTIC_READ` | Requests a read lock to prevent conflicting writes per DB/provider capability |
| `PESSIMISTIC_WRITE` | Requests a write lock, typically used before modifying a row |
| `PESSIMISTIC_FORCE_INCREMENT` | Acquires a pessimistic lock and forces version increment on versioned entities |
| `OPTIMISTIC` | Requests an optimistic version check |
| `OPTIMISTIC_FORCE_INCREMENT` | Optimistic check plus forced version increment |
| `READ` / `WRITE` | Legacy aliases for optimistic lock modes |

Example locking Inventory before reserving:

~~~java
@Transactional
public void reserve(Long inventoryId, int quantity) {
    Inventory inventory = entityManager.find(
            Inventory.class,
            inventoryId,
            LockModeType.PESSIMISTIC_WRITE
    );

    if (inventory == null) {
        throw new EntityNotFoundException();
    }

    inventory.reserve(quantity);
}
~~~

Hibernate normally requests the matching database lock, such as SQL `FOR UPDATE` on supporting DBMSs. The lock is normally held until transaction commit/rollback.

### 7.1. Locking via Queries

~~~java
List<Inventory> rows = entityManager.createQuery(
        """
        select i from Inventory i
        where i.warehouseId = :warehouseId
        order by i.id
        """,
        Inventory.class
    )
    .setParameter("warehouseId", warehouseId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getResultList();
~~~

If the query returns many rows, the lock footprint can be large. Stable ordering makes processing order consistent across code paths, though database execution plans and lock behavior still depend on the DBMS.

### 7.2. PESSIMISTIC_READ Is Not Always a Shared Lock

Some DBMSs/providers do not support shared row locks with identical semantics; Hibernate may choose another strategy or escalate to a stronger lock. Inspect actual SQL and behavior rather than inferring solely from the enum name.

### 7.3. Lock Timeout

JPA defines the `jakarta.persistence.lock.timeout` hint, typically expressed in milliseconds:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.timeout",
    1000
);

Inventory inventory = entityManager.find(
        Inventory.class,
        inventoryId,
        LockModeType.PESSIMISTIC_WRITE,
        hints
);
~~~

Databases/drivers/providers may not support or strictly honor the hint. Tests must run on a production-equivalent DBMS.

JPA can throw `LockTimeoutException` or `PessimisticLockException` depending on whether the transaction rolls back. Spring may translate exceptions into specific locking failure types. Assert per the layer under test and the target provider/DBMS.

## 8. Testing Pessimistic Locking with Two Transactions

A test must prove transaction B proceeds only after A releases the lock, or B fails on timeout.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: Acquire PESSIMISTIC_WRITE
    DB-->>A: Lock acquired
    B->>DB: Request conflicting lock
    Note over B,DB: B waits or times out
    A->>DB: Update row
    A->>DB: Commit
    DB-->>B: Lock granted
    B->>DB: Read current row state
    B->>DB: Update row
    B->>DB: Commit
~~~

Test skeleton using separate EntityManagers:

~~~java
CountDownLatch firstHasLock = new CountDownLatch(1);
CountDownLatch releaseFirst = new CountDownLatch(1);
CountDownLatch secondStarted = new CountDownLatch(1);

Future<?> first = pool.submit(() -> {
    try (EntityManager em = emf.createEntityManager()) {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        try {
            Inventory row = em.find(
                    Inventory.class,
                    5L,
                    LockModeType.PESSIMISTIC_WRITE
            );

            firstHasLock.countDown();
            await(releaseFirst);

            row.reserve(1);
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) tx.rollback();
            throw ex;
        }
    }
});

assertTrue(firstHasLock.await(10, TimeUnit.SECONDS));

Future<?> second = pool.submit(() -> {
    try (EntityManager em = emf.createEntityManager()) {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        try {
            secondStarted.countDown();

            Inventory row = em.find(
                    Inventory.class,
                    5L,
                    LockModeType.PESSIMISTIC_WRITE
            );

            row.reserve(1);
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) tx.rollback();
            throw ex;
        }
    }
});

assertTrue(secondStarted.await(10, TimeUnit.SECONDS));
releaseFirst.countDown();

first.get(10, TimeUnit.SECONDS);
second.get(10, TimeUnit.SECONDS);
~~~

This is a skeleton demonstrating serialized access. To reliably prove blocking wait behavior, use a DB lock timeout or inspect database lock views. A latch signaling "thread B is about to call find" does not prove SQL has reached the DB. Never use arbitrary `Thread.sleep()` calls and assume B has definitely hit the lock.

### 8.1. Testing Lock Timeout per DBMS

A concrete test can:

1. Transaction A acquires `PESSIMISTIC_WRITE` and holds the transaction via a latch.
2. Transaction B on another connection requests the same lock with a short timeout.
3. B receives a timeout/locking failure per DBMS.
4. Confirm B rolls back or enters the expected contract state.
5. A commits/rolls back and releases the lock.
6. A new transaction verifies row state.

With PostgreSQL, `lock_timeout` can be set inside the transaction. This is DB-specific; do not treat it as a portable assumption across all providers.

### 8.2. Distinguishing Lock Wait from Connection Wait

If the pool has only one connection, worker B may be waiting for a connection from the pool rather than waiting on the row lock. Test pools must have enough connections for competing transactions. When diagnosing timeouts, inspect thread dumps, pool metrics, and DB sessions to distinguish the two waits.

## 9. Deadlocks When Locking Multiple Rows

~~~mermaid
flowchart TD
    A["A locks row 1"] --> B["A requests row 2"]
    C["B locks row 2"] --> D["B requests row 1"]
    B --> E["A waits for B"]
    D --> F["B waits for A"]
    E --> G["Deadlock cycle"]
    F --> G
    G --> H["Database aborts a transaction"]
~~~

For example, A locks Account 1 then requests Account 2; B locks Account 2 then requests Account 1. Each transaction waits on a lock held by the other. The database detects the cycle and aborts one transaction per its policy.

### 9.1. Reproducing Deadlocks in Tests

- A opens a transaction, locks row 1, and signals a latch.
- B opens a transaction, locks row 2, and signals a latch.
- Once both hold their first lock, open a barrier so A requests row 2 and B requests row 1.
- Confirm at least one transaction receives a deadlock/locking failure.
- Confirm the aborted transaction leaves no partial committed state.
- Use bounded timeouts and cleanup so the test never hangs.

Deadlock tests depend on the DBMS and scheduling. Latches establish initial state, while DB lock monitors/timeouts confirm the database actually received competing requests.

### 9.2. Reducing Deadlocks

- Lock rows in the same consistent order across every code path.
- Keep transactions short.
- Never make external HTTP/service calls while holding row locks.
- Create indexes matching lock predicates.
- Lock as few rows as possible.
- Set timeouts and retry policies for safely retryable transactions.

## 10. Multi-Row Invariants and Write Skew

Locking one entity does not necessarily protect invariants spanning multiple entities.

Example rule: a meeting room may have only one booking per time slot. Two transactions can both query "no conflicting bookings," then insert two separate Booking rows. Neither row is updated by both, so `@Version` on individual Bookings fails to detect the conflict.

Protections can include:

- Database exclusion/unique constraints if the DBMS can express the invariant.
- Locking a Room/aggregate root row before checking and inserting.
- Serializable isolation.
- A reservation/slot table with a unique key.

Root-row locking example:

~~~java
Room room = em.find(
        Room.class,
        roomId,
        LockModeType.PESSIMISTIC_WRITE
);

bookingService.assertAvailable(room, start, end);
em.persist(new Booking(room, start, end));
~~~

The second transaction must wait on the Room lock; after A commits, B re-reads bookings and sees the conflict. Every code path creating Bookings must follow this protocol; external writers could bypass it, so a DB constraint remains a strong safeguard when feasible.

## 11. Atomic SQL Can Replace Read-Then-Write

Not every counter/inventory update requires locking an entity separately. An atomic UPDATE statement may suffice:

~~~sql
update inventory
set available = available - :quantity
where tenant_id = :tenantId
  and sku = :sku
  and available >= :quantity;
~~~

Check affected row count:

- 1: update succeeded.
- 0: no matching row, insufficient stock, or outside the current tenant.

Concurrency tests can fire concurrent requests and confirm `available` never goes negative and total reserved never exceeds initial supply. A DB `CHECK(available >= 0)` constraint adds protection where suitable.

Atomic statements still use internal database locks while executing, yet differ from an application-managed multi-step `SELECT FOR UPDATE` protocol.

## 12. Spring @Transactional and Concurrency Tests

Spring transactions are normally bound to the current thread. Each worker needs its own transaction and Persistence Context.

### 12.1. Avoid Outer Test Transactions

Spring TestContext may open a transaction on the test thread and roll it back when the test ends. Worker threads do not automatically join that transaction. If fixtures were inserted in the uncommitted test transaction, other transactions may not see them.

A clean pattern:

1. Create and commit fixtures beforehand.
2. Run workers, each opening its own transaction.
3. Wait for workers to complete.
4. Open a fresh EntityManager to verify.
5. Clean up fixtures in a separate transaction.

### 12.2. Never Share an EntityManager Across Threads

Do not write:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();

executor.submit(() -> em.find(Product.class, 42L));
executor.submit(() -> em.find(Product.class, 42L));
~~~

EntityManager/Hibernate Session are not thread-safe. Each task needs its own EntityManager, its own transaction, and proper closing.

### 12.3. Shared EntityManager Proxy

A proxy injected via `@PersistenceContext` resolves to the target EntityManager bound to the active transaction on the current thread when Spring's transaction manager is properly configured. Still, never pass a raw target EntityManager across threads. For complex tests, creating an EntityManager directly from `EntityManagerFactory` in each worker makes ownership explicit.

## 13. Rollback and Exception Handling

After an optimistic/pessimistic lock failure:

- Never continue using the transaction as if still valid.
- Roll back or let the transaction manager complete rollback.
- Close the Persistence Context or clear per appropriate lifecycle.
- Retries, if permitted, must start a fresh transaction.
- Read fresh state before recomputing the command.

`OptimisticLockException` normally triggers transaction rollback. `PessimisticLockException` and `LockTimeoutException` differ in rollback scope across JPA/databases. Spring may translate exceptions at service boundaries.

Tests at the JPA layer can assert JPA exceptions; tests at the service layer can assert Spring-translated exceptions. Never catch any exception and assume it is a locking failure.

## 14. Retrying After an Optimistic Conflict

A safe retry must read fresh state and recompute the command:

~~~text
Attempt 1:
  Read version 4
  Compute new state
  Commit -> optimistic conflict

Attempt 2:
  Open a new transaction
  Read latest version 5
  Recompute from current state
  Commit -> success or another conflict
~~~

Never reuse the old snapshot/version. Cap retry attempts and use appropriate backoff. Retries are only safe when the command is idempotent or guarded by an operation ID/idempotency key.

For inventory decrements, retries must re-verify quantity. If insufficient, return a business rejection. For sending emails, processing payments, or emitting messages, use outbox/idempotency to prevent duplicate side effects.

## 15. Testing Against a Real Database

H2 is useful for fast tests, yet lock semantics, isolation, SQL dialects, and deadlock behavior can differ from PostgreSQL, MySQL, Oracle, or SQL Server.

For concurrency-critical code, prioritize integration tests on a production-equivalent DBMS, e.g., using Testcontainers.

Match:

- Database version.
- JDBC driver.
- Hibernate dialect/version.
- Transaction isolation.
- Connection pool.
- Schema, indexes, and constraints.
- Lock timeout configuration.
- Database roles/permissions.
- Cache provider if caches affect behavior.

JUnit 5 structure example:

~~~java
@Testcontainers
class InventoryConcurrencyIT {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16");

    // Create DataSource/EntityManagerFactory pointing to container.
    // Each worker opens its own EntityManager and transaction.
}
~~~

### 15.1. Pool Needs Enough Connections

If a test runs two concurrent transactions, a 1-connection pool forces the second transaction to wait for a connection before ever competing for the row lock. The test then measures pool starvation instead of database locking.

Size the test pool adequately for all concurrent transactions plus auxiliary connections. On timeouts, inspect thread dumps, pool metrics, and database sessions.

### 15.2. Testcontainers Does Not Create Concurrency by Itself

Testcontainers only provides the database instance. The test itself must open multiple physical connections/transactions and coordinate timing to create real contention.

## 16. Lock Timeout, Query Timeout, and Transaction Timeout

| Timeout | Scope |
| --- | --- |
| Lock timeout | Time spent waiting to acquire a lock |
| Query/statement timeout | Time spent executing a statement |
| Transaction timeout | Overall transaction time per framework/configuration |

Query timeouts are not necessarily lock timeouts. Spring transaction timeouts are not always propagated down to the database as the same setting either.

A good test:

1. Configures timeout at the right layer.
2. Holds lock A with a latch.
3. Has transaction B request the same lock.
4. Verifies exception and rollback per DBMS.
5. Verifies connections return cleanly to the pool and subsequent transactions succeed.
6. Uses bounded waits so the test never hangs.

## 17. Mistakes That Make Concurrency Tests Unreliable

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Sharing one EntityManager across threads | Persistence Context is not thread-safe | One EntityManager per worker |
| Calling two services sequentially | Creates no race window | Real concurrent transactions |
| Uncommitted fixtures | Workers cannot see data | Commit fixtures first |
| Using `Thread.sleep()` for scheduling | Non-deterministic timing | `CountDownLatch`/`CyclicBarrier` |
| Catching any `RuntimeException` | Hides SQL/connection/assertion bugs | Check cause chain and exception contract |
| Asserting only the exception | Unknown final DB state | Verify in a fresh context |
| Testing only on H2 | Differs from production behavior | Test on production-equivalent DBMS |
| Pool has only one connection | Worker waits on pool rather than lock | Increase pool capacity |
| Missing latch/thread cleanup | Tests can hang | `finally`, shutdown, and bounded `Future.get` |
| Retrying with same detached entity | Version/state remains stale | New transaction and reload |
| Outer rollback test transaction | Fixtures never committed | Explicit setup transaction |
| Ignoring multi-row invariants | Misses write skew | Constraint/root lock/serializable tests |

## 18. Testing Tenant Scope Alongside Concurrency

With shared-table tenancy, two tenants can share the same local SKU:

~~~text
inventory
tenant_id | sku | available | version
alpha     | X-1 | 10        | 0
beta      | X-1 | 20        | 0
~~~

Mutations must include the tenant predicate:

~~~sql
update inventory
set available = available - :amount,
    version = version + 1
where tenant_id = :tenantId
  and sku = :sku
  and available >= :amount;
~~~

Test alpha reserving 3 units and verify:

- Alpha has 7 left.
- Beta still has 20.
- Alpha's affected count is 1.
- Transaction holds no locks/EntityManagers for the other tenant.
- RLS/tenant context is properly set if applicable.

With database-per-tenant or schema-per-tenant, test connection routing rather than only predicates.

## 19. Observability When Concurrency Tests Fail

Useful diagnostics:

- SQL statements targeting the row.
- Hibernate SQL/bind logs in controlled test environments.
- Transaction begin/commit/rollback timestamps.
- Thread/task IDs.
- Entity ID and version read.
- Lock mode, timeout, and isolation level.
- Database lock/wait views.
- Connection pool active/idle/pending counts.
- Exception class and cause chain.
- Final row state after workers finish.

Do not log sensitive data or all bind values in production merely to debug locks. Log operation IDs and permitted identifiers.

## 20. Test Design Checklist

1. Are there at least two genuinely independent transactions?
2. Does each transaction have its own EntityManager/Session?
3. Did fixtures commit before workers read them?
4. Is read/lock timing synchronized via latches/barriers?
5. Do all latches and futures have timeouts?
6. Do optimistic tests prove both writers read the same version?
7. Are conflicts asserted at the proper flush/commit boundary?
8. Do pessimistic tests prove locks are held until transaction completion?
9. Are lock timeouts verified on the target DBMS?
10. Are deadlocks tested when locking multiple rows?
11. Is final state verified via a fresh EntityManager?
12. Do failed transactions roll back cleanly?
13. Do retries re-read state in a fresh transaction?
14. Are multi-row invariants/write skew considered?
15. Does bulk DML have dedicated version/cache behavior tests?
16. Does the pool have enough connections for concurrent transactions?
17. Is tenant scope checked when using shared tables?
18. Do tests run on a production-like DBMS/driver?
19. Is `Thread.sleep` avoided as synchronization?
20. Are logs diagnostic without exposing sensitive data?

## 21. Hands-On Exercises

### Exercise 1 — Optimistic Conflict

A Product has `price=100` and `version=0`. Two EntityManagers read the same row. A commits `price=120` first; B then attempts to write `110`. Describe the version predicate and expected exception.

### Exercise 2 — Lost Update

Write a test with two threads concurrently incrementing a `@Version`-annotated `DownloadCounter`. Which assertions prove no increment was lost?

### Exercise 3 — Flush or Commit?

Why is calling a setter and immediately asserting an exception wrong? At which points can optimistic exceptions surface?

### Exercise 4 — Detached Merge

Two detached copies of the same Product share the same version. A merges and commits; B merges afterward. Explain the managed instance returned by `merge` and when the conflict can occur.

### Exercise 5 — Pessimistic Write

Two transactions call `find(Product.class, id, PESSIMISTIC_WRITE)`. What happens while A holds the lock and B requests the same lock? Why is testing on a real DBMS required?

### Exercise 6 — Lock Timeout

Design a test where A holds a lock and B uses a short timeout. Which JPA/Spring exceptions can occur and why might classes differ across providers?

### Exercise 7 — Deadlock

A locks row 1 then row 2; B locks row 2 then row 1. Design the latch choreography and verify rollback.

### Exercise 8 — Write Skew

Two transactions both check that one slot remains and each inserts a separate booking. Why might per-Booking versions be insufficient? Propose a constraint or root lock.

### Exercise 9 — Spring Test Transaction

A `@Transactional` test method inserts an uncommitted fixture, then a worker thread reads. Why might the worker miss the fixture? Fix the transaction setup.

### Exercise 10 — Pool Starvation

A concurrency test has only one connection. Why might it fail to test row locking? How many connections are needed for two writers?

### Exercise 11 — Retry

After an optimistic conflict, why should you not retry with the same detached entity? Describe a new transaction reading fresh state and recomputing the command.

### Exercise 12 — Bulk SQL

A bulk UPDATE modifies a `@Version` entity. Write the expected-version SQL predicate and list assertions on affected count/version.

### Exercise 13 — Tenant Concurrency

Alpha and beta share a SKU. Alpha reserves inventory. What must the test verify to prove beta's stock and locks were unaffected?

### Exercise 14 — Isolation Levels

Distinguish non-repeatable reads, phantoms, and lost updates. Sketch the two-transaction choreography for each scenario.

### Exercise 15 — Production Parity

A test passes on H2 yet deadlocks on production PostgreSQL. Which DBMS/driver/lock-strategy differences should be brought into the test environment?

**Hints:** (1) version mismatch; (2) one commits and one conflicts; (3) SQL only runs at flush/commit; (4) merge returns a managed instance; (5) B waits or times out; (6) `LockTimeoutException`/`PessimisticLockException` depending on transaction rollback; (7) barriers after each lock; (8) root lock/constraint/serializable; (9) thread-bound test transaction uncommitted; (10) pool with enough connections; (11) stale state; (12) expected-version predicate; (13) tenant predicate and verifying beta unchanged; (14) simulate each anomaly; (15) real DBMS/driver.

## 22. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): locking, versioning, transactions, persistence context, and batching.
- [Hibernate ORM 6.6 Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/): Session lock APIs, `LockOptions`, and provider behavior.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): version attributes, optimistic/pessimistic lock modes, lock timeouts, and transaction semantics.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction propagation, rollback, and `TransactionTemplate`.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): assertions, lifecycle, and test execution.
- [Java Concurrency Utilities](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/package-summary.html): `ExecutorService`, `CountDownLatch`, `CyclicBarrier`, `Future`, and timeout coordination.
- [Testcontainers Documentation](https://java.testcontainers.org/): integration tests with real databases in containers.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks, deadlocks, and lock conflicts.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation levels and concurrent transaction behavior.

**Conclusion:** concurrency tests must reproduce multiple independent transactions against a real database. For optimistic locking, use `@Version` and confirm stale writers receive conflicts at flush/commit, then verify final state in a fresh context. For pessimistic locking, use `PESSIMISTIC_WRITE`/matching lock modes, hold transactions under controlled coordination, and confirm competing transactions wait or time out per DBMS. Latches/barriers control read and write ordering; bounded timeouts prevent hanging tests. Beyond exceptions, always check rollbacks, versions, final data, multi-row invariants, tenant scope, and retry behavior. Never share an EntityManager across threads, never use `Thread.sleep` to synchronize, and never treat H2 as a substitute for the production DBMS.
