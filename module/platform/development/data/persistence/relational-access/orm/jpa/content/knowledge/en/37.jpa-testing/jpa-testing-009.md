# Concurrency Testing With Multiple Independent EntityManagers

A JPA application may work fine when one user interacts with it, yet fail when two requests arrive almost simultaneously. Two transactions can read the same inventory count, both see that an order code does not exist yet, both try to mutate an entity's state, or contend for a lock on the same row. Bugs such as **lost updates**, **duplicate business keys**, **deadlocks**, **lock timeouts**, or **write skew** rarely surface in single-threaded unit tests.

Consider this scenario:

```text
Warehouse has 10 items in stock

Request A: buy 7
Request B: buy 6

A reads 10 -> allows buying 7
B reads 10 -> allows buying 6

If the system overwrites state unchecked,
both orders are accepted even though total demand is 13.
```

To test this phenomenon properly, you need **two independent persistence contexts**, **two real transactions**, and, for cases requiring exact races, **two threads with a clear synchronization schedule**. Two separate Java variables pointing to the same entity inside *one* `EntityManager` cannot reproduce the behavior of two independent transactions.

The lesson **“Concurrency Testing With Multiple Independent EntityManagers”** belongs to the **JPA Testing** chapter in **Data Persistence Relational Access ORM JPA**. It focuses on designing, coding, and interpreting concurrency tests: from `@Version` and optimistic locking, `PESSIMISTIC_WRITE`, transaction isolation, and UNIQUE constraints to multi-threaded tests with JUnit/Testcontainers, avoiding flaky tests, and observing committed state.

## 1. Goals of Concurrency Testing

After practicing these techniques, you should be able to distinguish:

1. How `EntityManagerFactory` and `EntityManager` differ in thread shareability.
2. Why two independent `EntityManager` instances create two persistence contexts, yet only become two independent transactions when boundaries are structured correctly.
3. How to reproduce the case where both sides read the same version, and one commits before the other.
4. The difference between `flush()` succeeding and `commit()` succeeding.
5. How to prove that an optimistic conflict actually rolls back the losing change.
6. How to test `PESSIMISTIC_WRITE` without relying on `Thread.sleep()` to dictate ordering.
7. Why a pre-check like `existsBy...` does not replace a database `UNIQUE` constraint.
8. How to use `CountDownLatch`/`CyclicBarrier`/`ExecutorService` with timeouts so tests never hang indefinitely.
9. Factors that make results differ between H2 and PostgreSQL/MySQL/Oracle.
10. How to define correctness invariants, test against a real database, and measure stability across repeated runs.

### 1.1. Do Not Only Check “An Exception Was Thrown”

A good test must verify the **final persisted outcome**:

- If two transactions both update a versioned record, did the losing transaction leave any partial state behind?
- If two clients simultaneously create a business key, does the database contain strictly **one row**?
- If two orders simultaneously reserve stock, does total reserved/sold quantity stay within stock?
- If a transaction hits a lock timeout, were the failed transaction rolled back and its resources closed?
- If an API retries, does it create duplicate events/orders or deduct inventory twice?

To observe the answer, reload in a **new EntityManager** or query in an independent transaction/connection after all transactions have completed.

## 2. Four Components of a Concurrency Experiment

| Component | Role | Common Mistake |
|---|---|---|
| `EntityManagerFactory` | Creates `EntityManager`s, typically shared across the application | Unnecessarily creating one factory per thread |
| `EntityManager` | Persistence context / identity map for one unit of work | Sharing one instance across multiple worker threads |
| `Transaction` | Atomic DB commit/rollback unit | Assuming each repository method runs in its own transaction |
| `Connection` / DB transaction | Real resource executing SQL and holding locks | Connection pool of size 1 serializing the test or deadlocking on the client side |

### 2.1. `EntityManagerFactory` Can Be Shared

`EntityManagerFactory` is designed to create multiple `EntityManager` instances and is typically shared across the application. Tests can share one initialized factory across the suite:

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();
```

### 2.2. `EntityManager` Is Not Thread-Safe

**Do not** pass the same `emA` into two threads to invoke `find`/`persist`/`flush` concurrently. `EntityManager` holds the identity map, dirty-checking state, and lifecycle bookkeeping, and is not meant for arbitrary concurrent use across threads.

Instead:

```text
Thread A
  -> EntityManager A
  -> Transaction A
  -> Database

Thread B
  -> EntityManager B
  -> Transaction B
  -> Database
```

### 2.3. Two EntityManagers Do Not Always Guarantee Two Independent Transactions

In JTA or Spring-managed persistence contexts, a `@PersistenceContext` proxy may look up the EntityManager bound to the current transaction. Two separate reference/proxy variables do not necessarily represent two independent units of work.

To test **two independent transactions**, inspect transaction boundaries and propagation, how the EntityManager is bound, and verify that each worker connects to the database in its own transaction.

### 2.4. One EntityManager Cannot Simulate Concurrent Updates

```java
UserAccount a = em.find(UserAccount.class, 10L);
UserAccount b = em.find(UserAccount.class, 10L);

assertSame(a, b); // Same persistent identity within one context.
```

With the same managed entity instance, when one thread mutates state, the other thread has no “independent stale snapshot” like two real requests would.

### 2.5. Two EMs Can Read Two Separate Java Objects

```java
UserAccount a = emA.find(UserAccount.class, 10L);
UserAccount b = emB.find(UserAccount.class, 10L);

assertNotSame(a, b);
```

When both are non-null and share the same PK, they are two Java entity instances managed by two contexts. This alone **does not** guarantee that two transactions have started or read the same version; set up explicit transactions and a read schedule as well.

## 3. Running Example Model: Versioned Inventory

Assume a simple warehouse tracking remaining stock. Business invariant:

> `availableQuantity` must never be negative; two transactions must not collectively sell more stock than remains.

### 3.1. `InventoryItem` Entity

```java
package example.inventory;

import jakarta.persistence.*;

@Entity
@Table(
    name = "inventory_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_inventory_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false,
            updatable = false, length = 64)
    private String tenantId;

    @Column(name = "sku", nullable = false,
            updatable = false, length = 64)
    private String sku;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected InventoryItem() {}

    public InventoryItem(
            String tenantId, String sku, int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException(
                "Quantity must be non-negative");
        }
        this.tenantId = tenantId;
        this.sku = sku;
        this.availableQuantity = initialQuantity;
    }

    public void reserve(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Reservation must be positive");
        }
        if (amount > availableQuantity) {
            throw new IllegalStateException(
                "Insufficient inventory");
        }
        availableQuantity -= amount;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public int getAvailableQuantity() {
        return availableQuantity;
    }
    public long getVersion() { return version; }
}
```

### 3.2. `@Version` Mechanism

When updating a managed entity, the provider typically emits SQL with a version predicate, conceptually like:

```sql
UPDATE inventory_items
SET available_quantity = 3,
    version = 8
WHERE id = 100
  AND version = 7;
```

If another transaction already updated the version to 8, the stale copy's UPDATE affects **0 rows**, leading to an optimistic locking conflict. Exact SQL ordering and execution depend on dialect and provider version, but the **database-side version check** is central.

### 3.3. A Database Constraint Adds Another Line of Defense

On PostgreSQL:

```sql
ALTER TABLE inventory_items
ADD CONSTRAINT ck_inventory_nonnegative
CHECK (available_quantity >= 0);
```

The domain method checks quantity before deducting. The DB CHECK protects against other writers or bugs bypassing the method. However, a DB CHECK alone **does not prevent lost updates** when both write a non-negative amount; proper concurrency control is still required.

### 3.4. Initial Data Example

```text
id = 100
tenant_id = TENANT_A
sku = SKU-RED
available_quantity = 10
version = 7
```

Two transactions want to reserve 7 and 6, respectively. The test must ensure there cannot be two successful bookings totaling 13 when inventory is only 10.

## 4. Three Frequently Confused Test Layers

### 4.1. Domain Method Unit Test

```java
InventoryItem item =
    new InventoryItem("TENANT_A", "SKU-RED", 10);

item.reserve(7);
assertEquals(3, item.getAvailableQuantity());
```

This tests single-threaded logic. It does not test SQL UPDATEs, transaction isolation, optimistic conflicts, or unique constraints.

### 4.2. Single-Transaction JPA Integration Test

```java
em.getTransaction().begin();
InventoryItem item = em.find(InventoryItem.class, id);
item.reserve(7);
em.getTransaction().commit();
```

This tests mapping and basic persistence lifecycle, but does not prove two users cannot race.

### 4.3. Concurrency Integration Test

```text
EM A + Tx A: READ version 7
EM B + Tx B: READ version 7
EM A + Tx A: UPDATE + COMMIT
EM B + Tx B: UPDATE + COMMIT -> conflict
```

This test creates **two persistence snapshots** and a **controlled interaction point**.

### 4.4. Do Not Mock EntityManager to Prove Locking

Mockito or a fake repository can simulate exceptions, but cannot verify the database lock manager, SQL row-count detection, JDBC isolation, or commit-time conflicts. Use mocks for application error handling; use a **real/production-equivalent database** for concurrency correctness.

## 5. Preparing an Independent Test Environment

A typical setup includes:

- JUnit Jupiter (JUnit 5).
- Jakarta Persistence / Hibernate provider matching the application's major version.
- DataSource / connection pool.
- Real PostgreSQL/MySQL/Oracle or a production-equivalent test container.
- Migrations creating the same schema and constraints as production.
- Dedicated fixture data per test with controlled cleanup.

### 5.1. You Do Not Need `ddl-auto=create-drop`

If production uses Flyway/Liquibase, running **those exact migrations** on the fresh test database avoids situations where JPA auto-generates unique/version columns that production migrations lack. Afterward, enable appropriate Hibernate schema validation.

### 5.2. Using Testcontainers

Example skeleton:

```java
@Testcontainers
class InventoryConcurrencyIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    // Setup DataSource and EntityManagerFactory
    // from postgres.getJdbcUrl()/username/password.
    // Apply migrations before tests.
}
```

The image version is illustrative; choose the PostgreSQL version matching your system. Testcontainers only supplies an isolated database; you still need to bootstrap JPA/migrations and manage connections.

### 5.3. Connection Pool Must Be Large Enough for Concurrent Transactions

If a test wants 2 transactions holding connections simultaneously while the pool has only 1 connection:

```text
Thread A holds connection
Thread B waits for connection from pool
Thread A waits for Thread B to reach barrier
=> Test deadlocks at the application level
```

Typically set pool capacity to at least the number of concurrent workers actively needing connections plus reasonable overhead. Avoid overly small pools that create fake “lock waits” unrelated to database rows.

### 5.4. Set Timeouts at Multiple Layers

- Timeout on latch/barrier waits.
- Timeout on `Future.get`.
- JDBC query/lock timeout if needed.
- Test framework / global suite timeout.
- Cleanup of executor and EntityManagers in `finally`.

A concurrency test must never hang indefinitely when code has a bug.

### 5.5. Creating a Committed Fixture

Create the `InventoryItem` row in a transaction that **commits before** the two workers start:

```java
Long seedStock(int quantity) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();
        InventoryItem item = new InventoryItem(
            "TENANT_A", "SKU-RED", quantity);
        em.persist(item);
        tx.commit();
        return item.getId();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    } finally {
        em.close();
    }
}
```

If a fixture is only `flush()`ed without committing, another EM may not see the row depending on isolation. Never start a race against uncommitted data.

## 6. First Test: Two EntityManagers Read the Same Version

This is a **deterministic sequencing** test: you do not necessarily need two threads to prove optimistic concurrency. You explicitly keep two transactions/contexts open and commit A before B.

### 6.1. Scenario

```text
Step 1: Seed row stock=10, version=7
Step 2: A.begin(), A.find() -> stock=10, version=7
Step 3: B.begin(), B.find() -> stock=10, version=7
Step 4: A.reserve(7), A.commit() -> stock=3, version=8
Step 5: B.reserve(6), B.commit() -> optimistic conflict
Step 6: B rollback/close
Step 7: New EntityManager reads stock=3
```

### 6.2. Java/JUnit Skeleton

```java
@Test
void staleTransactionCannotOverwriteCommittedStock() {
    Long itemId = seedStock(10);

    EntityManager emA = emf.createEntityManager();
    EntityManager emB = emf.createEntityManager();

    EntityTransaction txA = emA.getTransaction();
    EntityTransaction txB = emB.getTransaction();

    try {
        txA.begin();
        txB.begin();

        InventoryItem a = emA.find(
            InventoryItem.class, itemId);
        InventoryItem b = emB.find(
            InventoryItem.class, itemId);

        assertEquals(10, a.getAvailableQuantity());
        assertEquals(10, b.getAvailableQuantity());
        assertEquals(a.getVersion(), b.getVersion());
        assertNotSame(a, b);

        a.reserve(7);
        txA.commit();

        b.reserve(6); // B still sees snapshot quantity=10.

        assertThrows(RuntimeException.class, txB::commit);
        // Check nested cause/error category matches an
        // optimistic conflict for the chosen provider.

    } finally {
        if (txA.isActive()) txA.rollback();
        if (txB.isActive()) txB.rollback();
        emA.close();
        emB.close();
    }

    try (EntityManager verification =
            emf.createEntityManager()) {
        InventoryItem current = verification.find(
            InventoryItem.class, itemId);
        assertEquals(3, current.getAvailableQuantity());
    }
}
```

Across JPA API versions, `EntityManager` may or may not implement `AutoCloseable`; for portability, replace the try-with-resources in verification with `try/finally { verification.close(); }` if your API version does not support it. This snippet is a skeletal illustration; adapt imports and exception assertions to your stack. Some dialect/isolation combinations may surface a serialization/lock conflict rather than one specific exception class, so tests should identify the **expected conflict class** on the target DB.

### 6.3. State After the Test

Do not simply write:

```java
assertThrows(RuntimeException.class, txB::commit);
```

and conclude everything works. Transaction B could have failed due to a connection outage or SQL syntax error. Classify the cause (optimistic lock row count, version conflict, or serialization error as designed) and assert **DB stock=3**, not modified to 4.

### 6.4. Do Not Try to Continue Transaction B After Failure

If `commit`/`flush` throws a persistence exception, the context/transaction may be rollback-only. Roll back if active and close the EM; do not mutate `b` and commit again in the same context. Retry the business command in a new transaction after reading fresh state.

### 6.5. Initial Version May Start at 0 or 1

The initial value of `@Version` depends on provider/strategy. Assert `b.getVersion() == a.getVersion()` before updating and **changed after commit** if needed, rather than hardcoding every test to start at `version=7`.

### 6.6. Do Not Measure UPDATE Counts Instead of Correctness Invariants

Hibernate `@DynamicUpdate`, JDBC batching, or provider settings can alter the number of SQL statements. What matters is that only one optimistic write from the same base version commits, and stale writes do not overwrite.

## 7. When Are Two Real Threads Required?

Two `EntityManager` instances in one test thread suffice for ordering like:

```text
A read -> B read -> A commit -> B commit
```

for many optimistic-locking tests. However, for **blocking locks, simultaneous INSERTs, deadlocks, transaction isolation visibility, and lock timeouts**, at least two worker threads are required so one transaction can block in the DB while another continues executing.

### 7.1. Distinguishing Interleaving From Parallel Execution

- **Deliberate interleaving**: explicitly ordering database steps before/after one another to trigger a race deterministically.
- **Parallel execution**: two threads genuinely entering/waiting on JDBC operations simultaneously.
- **Stress test**: many threads running repeatedly under contention and nondeterministic scheduling.

You do not need stress tests for every correctness case; controlled interleaving is typically easier to debug and more stable.

### 7.2. Most Races Require “Transaction Concurrency” Rather Than “Same-Nanosecond Execution”

Two transactions can overlap for hundreds of milliseconds, both read version N, and update sequentially; optimistic conflict still triggers. Synchronizing with barriers/latches guarantees the input states, rather than forcing CPUs onto the exact same clock cycle.

### 7.3. Do Not Guess Ordering With Sleep

Wrong:

```java
Thread.sleep(100);
// Hope thread B has already read the row.
```

Sleep durations do not prove thread B completed SQL; they depend on OS scheduling, CI load, network, and database locks. Use an explicit handshake signal after the event actually happens.

### 7.4. Can Independent Transactions Run Without Separate Threads?

With resource-local `EntityManager`, two EMs and two transaction objects can be driven sequentially in one thread while remaining independent. With thread-bound transaction frameworks like Spring, you must check transaction propagation/manager behavior and typically use two threads to avoid accidentally running everything in one transaction.

## 8. Thread Coordination Primitives in JUnit

Common primitives:

| Primitive | Purpose |
|---|---|
| `CountDownLatch` | One or more threads wait for an event milestone to occur |
| `CyclicBarrier` | Multiple threads wait for each other before entering the next phase |
| `Phaser` | Multi-phase synchronization with dynamic party counts |
| `ExecutorService` | Manages worker threads and futures |
| `Future.get(timeout)` | Waits for a result with a bounded time limit |
| `CompletableFuture` | Composes async tasks, though it does not create transactions by itself |
| `AtomicReference` | Transfers results/exceptions across threads when needed |

### 8.1. Using a Latch to Confirm SQL READ Has Completed

```java
CountDownLatch bothRead = new CountDownLatch(2);
CountDownLatch mayWrite = new CountDownLatch(1);
```

Inside the worker:

```java
InventoryItem item = em.find(
    InventoryItem.class, itemId);

bothRead.countDown();
if (!mayWrite.await(5, TimeUnit.SECONDS)) {
    throw new TimeoutException(
        "Timed out waiting to write");
}

item.reserve(amount);
```

Test coordinator:

```java
assertTrue(bothRead.await(5, TimeUnit.SECONDS));
mayWrite.countDown();
```

This guarantees **both reads have completed** before allowing writes, provided `countDown` is placed right after `find` and exceptions are not swallowed.

### 8.2. Barrier Letting Both Workers Enter a Phase Together

```java
CyclicBarrier beforeWrite = new CyclicBarrier(2);
```

Each worker loads the entity and then runs:

```java
beforeWrite.await(5, TimeUnit.SECONDS);
item.reserve(amount);
```

Workers cannot write until both reach the barrier. However, **who commits first** still depends on the scheduler/database and can vary. If the test only requires “one succeeds, one fails,” this is valid.

### 8.3. Do Not Place a Barrier After a Potentially DB-Locked Operation

Dangerous example:

```text
T1: lock row X -> wait at barrier
T2: try lock row X -> blocked by DB
T2: never reaches barrier
T1: waits forever without timeout
```

Place barriers **before** potentially blocking operations, or use a coordinator design that expects transaction B to wait on the lock.

### 8.4. When One Thread Throws Before the Latch

If a worker fails during `em.find`, it will not call `countDown`; the other thread could wait until timeout. Always use timed awaits and propagate worker exceptions through `Future.get`; in teardown, release latches and shut down the executor to prevent hangs.

### 8.5. Timeouts Should Not Be Too Short

`await(100, MILLISECONDS)` might pass on a laptop yet flake on shared CI. Pick a timeout generous enough for real environments while still finite, and emit logs/diagnostics on timeout. Never treat timeout alone as sole proof of a database lock.

### 8.6. Thread Interruption Is a Signal That Must Be Handled

When catching `InterruptedException`, typically restore the interrupted flag via `Thread.currentThread().interrupt()` when converting to an unchecked error or propagating. Never swallow interruption and continue a transaction as if nothing happened.

## 9. Worker Pattern: One EntityManager, One Transaction, One Task

To avoid sharing `EntityManager` across threads, organize a callback helper:

```java
@FunctionalInterface
interface TransactionWork<T> {
    T run(EntityManager em) throws Exception;
}

<T> T inNewEntityManager(TransactionWork<T> work)
        throws Exception {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();
        T result = work.run(em);
        tx.commit();
        return result;
    } catch (Exception | Error failure) {
        if (tx.isActive()) {
            try {
                tx.rollback();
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

This is a **resource-local JPA** helper, not suitable verbatim for application-managed JTA transactions. In JTA, use `UserTransaction`/the transaction manager or Spring `TransactionTemplate` with appropriate persistence-context binding.

### 9.1. Return Only DTOs/IDs From Workers

```java
record ReservationOutcome(
    boolean committed,
    Long itemId,
    String errorType
) {}
```

Do not hand a **managed entity** from worker A to thread B and mutate it directly; after the EM closes, entities are detached and may contain lazy associations.

### 9.2. Structured Exception Recording

When running multiple futures, include job names or transaction labels in diagnostic output to distinguish them:

```text
worker-A read version 1
worker-B read version 1
worker-A commit success
worker-B optimistic conflict
```

Avoid logging sensitive data if tests use production-like fixtures; log synthetic IDs, timestamps, or event phases.

### 9.3. Do Not Convert Exceptions Into “success=false” Too Early

If the test must distinguish an optimistic conflict from a connection failure, workers must not catch every `Exception` and treat all of them as expected conflicts. Return a result carrying the `exception` or propagate through the Future so the main test inspects the exception category.

### 9.4. Safe Teardown

After the test, shut down the executor:

```java
executor.shutdownNow();
if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    // Log diagnostic for leaked workers.
}
```

If a worker already holds a DB lock, `shutdownNow`/interruption may not cancel the JDBC statement immediately; configure DB statement/lock timeouts and close connections/EntityManagers in workers' `finally` blocks.

## 10. Two-Thread Experiment: Read Together, Then Compete to Commit

To prove an optimistic writer wins, you do not need to force A or B to win. You only need:

1. Both genuinely read the same base version.
2. Each worker modifies the entity in its **own EntityManager**.
3. Transactions are allowed to commit concurrently.
4. One commit succeeds and the other conflicts because both modified the same row.
5. Final state equals one valid outcome, not an invalid combined sum.

### 10.1. Code Skeleton Using a Barrier

```java
@Test
void competingReservationsCannotBothCommit()
        throws Exception {

    Long itemId = seedStock(10);
    CyclicBarrier bothLoaded = new CyclicBarrier(2);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<Boolean> reserveSeven = () ->
        tryReserve(itemId, 7, bothLoaded);
    Callable<Boolean> reserveSix = () ->
        tryReserve(itemId, 6, bothLoaded);

    try {
        Future<Boolean> a = pool.submit(reserveSeven);
        Future<Boolean> b = pool.submit(reserveSix);

        boolean aCommitted = a.get(15, TimeUnit.SECONDS);
        boolean bCommitted = b.get(15, TimeUnit.SECONDS);

        assertNotEquals(aCommitted, bCommitted);

        EntityManager verify = emf.createEntityManager();
        try {
            InventoryItem after = verify.find(
                InventoryItem.class, itemId);
            int quantity = after.getAvailableQuantity();
            assertTrue(quantity == 3 || quantity == 4);
        } finally {
            verify.close();
        }
    } finally {
        pool.shutdownNow();
        pool.awaitTermination(10, TimeUnit.SECONDS);
    }
}
```

### 10.2. Worker Code and Handling Optimistic Conflict

```java
boolean tryReserve(
        Long itemId, int amount, CyclicBarrier barrier)
        throws Exception {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();
        InventoryItem item = em.find(
            InventoryItem.class, itemId);

        // Both must read the same committed initial state.
        assertEquals(10, item.getAvailableQuantity());
        barrier.await(10, TimeUnit.SECONDS);

        item.reserve(amount);
        tx.commit();
        return true;
    } catch (RuntimeException failure) {
        if (tx.isActive()) tx.rollback();

        if (isExpectedOptimisticConflict(failure)) {
            return false;
        }
        throw failure;
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

`isExpectedOptimisticConflict` is a stack-specific test helper that inspects JPA `OptimisticLockException`/Spring wrappers/provider cause chains and/or allowed serialization conflicts. If `barrier.await` throws `TimeoutException`/`BrokenBarrierException`, propagate it rather than treating it as an optimistic failure.

### 10.3. Why Doesn't the Code Assert A Always Wins?

Scheduling, DB locking, and thread startup can let either A or B commit first. The business invariant is order-independent: if A wins, stock=3; if B wins, stock=4; **both must never report committed** from the same version.

### 10.4. Do Not Treat Every Error as Expected

`ExecutionException`/`TimeoutException` from `Future.get` indicates a test or infrastructure failure. Nor are `SQLGrammarException` or `ConnectionException` optimistic conflicts. A “one true, one false” result is meaningful only when false occurred **specifically due to the expected conflict**.

### 10.5. Conflicts Can Occur Before Commit

Some providers, dialects, or strategies may flush earlier or check locks when `em.flush` is called. Tests must not hardcode “exceptions only happen at commit”; cover the entire operation from write through transaction completion.

### 10.6. Why Do Both Requests Read `quantity=10`?

The barrier sits after `find` and before `reserve`. Both perform READ before either is allowed to write. If strong isolation or eager locking triggers during `find`, adjust the schedule to match requirements.

## 11. `flush()` Differs From `commit()` in Concurrency Tests

`flush()` synchronizes pending changes from the persistence context into SQL **within the current transaction**. `commit()` completes the transaction if successful.

### 11.1. Do Not Call `flush` and Declare the Write Succeeded

```java
em.persist(order);
em.flush();
// Not yet guaranteed visible to other transactions;
// not yet guaranteed the transaction will commit.
```

If the DB uses deferred constraints, UNIQUE/FK errors can appear at commit. Under normal isolation, another transaction cannot see an uncommitted row.

### 11.2. SQL Can Execute Before Explicit Flush

`GenerationType.IDENTITY` may require an early INSERT to obtain the ID; auto-flush may occur before a JPQL query; provider/JDBC batching also affects when SQL is emitted. Do not write tests assuming every `persist` stays purely in RAM until the end.

### 11.3. Assert After Commit

To know the final value, open a new EntityManager after all futures/transactions finish:

```java
EntityManager verify = emf.createEntityManager();
try {
    InventoryItem current =
        verify.find(InventoryItem.class, itemId);
    assertEquals(expected, current.getAvailableQuantity());
} finally {
    verify.close();
}
```

Do not re-read with EM B that loaded a stale entity, as it may return the cached instance from L1 rather than querying the DB.

### 11.4. Do Not Roll Back an Already Committed Transaction

`EntityTransaction.isActive()` helps roll back only while active, though rollback exceptions should still be handled cleanly; once commit succeeds, rollback no longer applies.

### 11.5. Resource Leaks Can Break Later Tests

Always `close` EMs and return JDBC connections to the pool. One short test may pass, yet if closing is forgotten, a larger suite will exhaust the pool after a few tests.

## 12. Optimistic Locking Does Not Replace Business Logic Checks

`@Version` solves two transactions updating **the same version of an entity**, but does not automatically enforce every business invariant.

### 12.1. What If Only One Transaction Should Succeed?

With stock=10, A reserves 7 and B reserves 6:

```text
A succeeds -> available=3
B conflicts -> B retries on new version
B sees 3 < 6 -> domain rejects reservation
```

If a retry re-runs the same business action, it must **reload current stock** and re-run the `amount <= availableQuantity` check.

### 12.2. Do Not Retry by Blindly Merging a Detached Entity

When B encounters a conflict, running:

```java
em.merge(staleInventoryItem);
```

in a new transaction without reloading and revalidating can cause business logic errors or stale overwrites depending on graph/version state. Safe retry means **re-executing the command against fresh state**, not forcing a stale object onto the DB.

### 12.3. Each Retry Is an Independent Transaction

After an optimistic exception, the affected transaction normally cannot continue safely. Close the EM or discard the context, start a new transaction, reload fresh entities, and retry within configured bounds and backoff policies.

### 12.4. Do Not Retry Every Conflict Infinitely

Under high load, hundreds of writers retrying simultaneously increases contention. Use bounded retries, jitter/backoff, or switch to pessimistic locking / atomic SQL strategies when real workload demands it.

### 12.5. Return Proper API Semantics

If “reserve 6” no longer has enough stock after retry, return an out-of-stock/domain conflict rather than conflating it with “500 database unavailable.” If only an optimistic conflict occurred without automatic retry, the API can return 409/412 per contract so the client refreshes.

## 13. Testing UNIQUE Constraints When Two Transactions Insert Simultaneously

Another race unrelated to `@Version`: two transactions both verify a business key does not exist yet and then both attempt to insert it.

### 13.1. `CustomerAccount` Entity

```java
@Entity
@Table(
    name = "customer_accounts",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_accounts_tenant_email",
        columnNames = {"tenant_id", "email"}
    )
)
public class CustomerAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "email", nullable = false)
    private String email;

    protected CustomerAccount() {}

    public CustomerAccount(String tenantId, String email) {
        this.tenantId = tenantId;
        this.email = email;
    }
}
```

The real UNIQUE constraint must exist in actual database migrations/schema; the annotation merely expresses metadata/schema-generation intent.

### 13.2. Pre-Check Race Scenario

```text
T1: SELECT EXISTS(tenant=A,email=x) -> false
T2: SELECT EXISTS(tenant=A,email=x) -> false
T1: INSERT account A/x -> COMMIT success
T2: INSERT account A/x -> unique violation
```

An `existsByTenantIdAndEmail` check before `save` helps return early validation errors, but **does not guarantee uniqueness** when two transactions execute concurrently.

### 13.3. Deterministic Single-Winner Test Using Two EntityManagers

A stable test schedule can:

1. Create two EMs + two transactions.
2. Ensure both pre-checks return false before any INSERT.
3. Commit T1's INSERT.
4. Have T2 attempt INSERT and commit inside the transaction that performed its earlier pre-check.
5. Assert T2 receives a database UNIQUE violation.
6. Query in a third EM and assert strictly one row for `(tenant,email)`.

This schedule demonstrates the race logic deterministically even when the two INSERTs do not race down to the microsecond.

### 13.4. Why Not Have Both INSERT While T1 Is Uncommitted Without Coordination?

In many RDBMSs, T2 inserting a duplicate unique key can **block waiting for the outcome of T1's transaction**. If T1 is simultaneously waiting on a barrier expecting T2 to finish its INSERT, the test deadlocks itself. Place synchronization points before potentially blocking operations.

### 13.5. Outcome on a Database Without UNIQUE

If the production schema lacks the physical constraint, both transactions can commit and store two rows. Hence tests must verify the **physical database constraint**, not merely `@Table(uniqueConstraints=...)` in source code.

### 13.6. Nulls and Collation

`UNIQUE(tenant_id,email)` may allow multiple NULLs depending on the DB. `email` should be `NOT NULL` if required by business rules. If case-insensitive uniqueness is required, normalization, DB functional indexes, or collations must be tested explicitly; `A@example.com` and `a@example.com` may collide or differ depending on policy and schema.

### 13.7. Do Not Classify Every `DataIntegrityViolationException` as Duplicate Email

An application might violate NOT NULL, FK, or CHECK constraints. Inspect SQLState, constraint name, and root cause according to the DB/provider to accurately map to “email already in use.” After a transaction exception, roll back before continuing.

## 14. UNIQUE Test With Two Threads and a Barrier

One way to organize it:

```text
Worker A                       Worker B
--------                       --------
Tx A begin                     Tx B begin
SELECT exists -> false         SELECT exists -> false
signal checked A               signal checked B
wait ready                     wait ready
                |
         both checked
                |
allow INSERT A                 allow INSERT B
INSERT/commit A                INSERT/commit B
                |
         one winner
                |
      query committed rows
```

### 14.1. An Appropriate Test Outcome

When both attempts share the same key and the DB constraint is enforced, the expected outcome is:

```text
successful commits = 1
duplicate-key failures = 1
rows(tenant,email) = 1
```

A does not have to win. The database may report the conflict right at INSERT/flush or at commit, depending on ID generator, batching, and constraint deferrability.

### 14.2. Count Commit Status, Not `persist` Return

```java
em.persist(account);
// persist() returning does not mean committed.
```

Only mark `committed=true` **after `tx.commit()` completes successfully**.

### 14.3. If One Worker Fails Before the Barrier

The coordinator should time out and propagate the exception rather than waiting forever for “two successful pre-checks.” Log clear failure phases: begin, query, barrier, insert, flush, or commit.

### 14.4. Do Not Use a Global Static Email Fixture

Another test running in parallel might use the same `"test@example.com"` and trigger an unrelated unique violation. Use per-test namespaces/tenant fixtures, controlled schema resets, or randomized values **strictly for generating distinct identities**, and record them in diagnostics.

### 14.5. Cleanup Must Avoid Racing Unfinished Threads

Do not delete fixtures right after a `Future.get` timeout while a worker is still running and holding a connection. Cancel/request termination, await worker completion, roll back/close inside workers, and then clean up in a separate transaction.

## 15. Pessimistic Locking: Locking Rows Before Modifying

Optimistic locking allows concurrent reads and detects conflicts at write time. Under high contention or when an invariant requires making decisions against the latest state, **pessimistic locking** can be used.

### 15.1. `PESSIMISTIC_WRITE`

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();

    InventoryItem item = em.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE);

    item.reserve(7);
    tx.commit();
} finally {
    if (tx.isActive()) tx.rollback();
    em.close();
}
```

The provider normally translates this into corresponding SQL locking—for example, PostgreSQL may issue `SELECT ... FOR UPDATE`. Exact mechanics depend on DB/dialect and lock support.

### 15.2. Purpose of the Test

```text
T1 locks row item #100
T2 tries to lock same row -> waits or times out
T1 commits/rolls back -> releases lock
T2 acquires lock -> reads current state -> validates
```

Unlike optimistic mode, T2 may **wait before reading/modifying** or receive a lock acquisition error, depending on lock mode, query, isolation, and timeouts.

### 15.3. Do Not Expect Two Transactions to Immediately Acquire `PESSIMISTIC_WRITE` on the Same Row

If the DB enforces exclusive row locks, T2 cannot hold a conflicting exclusive lock alongside T1 before T1 releases. A test where both workers call `find(... PESSIMISTIC_WRITE)` and wait for each other at a barrier **after** `find` will almost certainly hang.

### 15.4. Synchronization Pattern for Lock Tests

- T1 starts a transaction, acquires the lock, and signals `lockHeld.countDown()`.
- T2 waits for `lockHeld`, then signals `aboutToAcquire.countDown()` and executes the locking find.
- The coordinator does **not** wait for T2 to signal `lockAcquired` before letting T1 release; it may verify T2 has not finished within a bounded window, though that is only supplementary blocking evidence.
- T1 commits and releases.
- T2 proceeds, reads the new state, and processes.
- Both transactions close resources.

### 15.5. Code Skeleton

```java
CountDownLatch lockHeld = new CountDownLatch(1);
CountDownLatch aboutToLock = new CountDownLatch(1);
CountDownLatch releaseFirst = new CountDownLatch(1);

Callable<Void> first = () -> {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();
        em.find(
            InventoryItem.class,
            itemId,
            LockModeType.PESSIMISTIC_WRITE);
        lockHeld.countDown();

        if (!releaseFirst.await(10, TimeUnit.SECONDS)) {
            throw new TimeoutException("Release not received");
        }
        tx.commit();
        return null;
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
};

Callable<Void> second = () -> {
    if (!lockHeld.await(10, TimeUnit.SECONDS)) {
        throw new TimeoutException("First lock not acquired");
    }

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    try {
        tx.begin();
        aboutToLock.countDown();
        InventoryItem item = em.find(
            InventoryItem.class,
            itemId,
            LockModeType.PESSIMISTIC_WRITE);

        // T1 already released before T2's lock succeeds
        // if the DB uses exclusive row-lock semantics.
        item.reserve(6);
        tx.commit();
        return null;
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
};
```

Coordinator (skeleton):

```java
Future<Void> a = pool.submit(first);
Future<Void> b = pool.submit(second);

assertTrue(aboutToLock.await(10, TimeUnit.SECONDS));
releaseFirst.countDown();

a.get(15, TimeUnit.SECONDS);
b.get(15, TimeUnit.SECONDS);
```

In this snippet, T1 only locks without mutating, so T2 can still reserve successfully after T1 commits. To verify **updated state after lock**, have T1 call `reserve(7)` before commit and T2 attempt `reserve(6)`; T2 must see `stock=3` and reject. Release `releaseFirst` in the coordinator's `finally` block so the test does not hang if an assertion or worker fails.

### 15.6. Do Not Use Elapsed Time as the Sole Correctness Assertion

If `b.get(100ms)` times out while T1 holds the lock, it could simply be because T2 hasn't been scheduled yet or is waiting for a JDBC connection. Combine phase markers, DB lock diagnostics if needed, outcome/data assertions, and sufficient pool capacity.

## 16. Lock Timeouts and Lock Acquisition Errors

When you don't want T2 waiting too long, JPA offers a lock timeout hint:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.timeout", 500
);

InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE,
    hints);
```

The hint value typically represents milliseconds under the Jakarta Persistence contract, but support level and exact enforcement depend on provider, dialect, JDBC, and database. Tests must verify behavior on the real DB.

### 16.1. Distinguishing Failures

- `LockTimeoutException`: JPA lock timeout in some scenarios; may cause only statement rollback.
- `PessimisticLockException`: pessimistic lock failure that can trigger transaction rollback.
- `QueryTimeoutException`: statement timeout tied to query execution, not necessarily just row locks.
- `SQLTransientException`/vendor SQLState: DB-specific lock/deadlock failure.

Do not assume every database throws the exact same subclass or at the exact same moment.

### 16.2. Timeout From `Future.get` Is Not a DB Timeout

`future.get(5, SECONDS)` may time out due to scheduling, pool starvation, lock waiting, or deadlock; it only states **the test has not received a result yet**. To conclude a DB lock timeout, inspect the thrown DB/JPA exception and SQLState/diagnostics.

### 16.3. `NOWAIT` and `SKIP LOCKED`

Some DBs/providers support non-blocking locks or skipping locked rows. These are typically dialect/provider-specific features rather than strictly portable defaults. Write dedicated tests when job queues or worker allocation rely on `SKIP LOCKED`; seeing different rows returned is not necessarily a bug.

### 16.4. Lock Release on Rollback

If T1 rolls back, row-level locks held by the transaction are normally released according to DB semantics, allowing T2 to proceed. Test both holder commit and holder rollback cases when relevant.

### 16.5. Do Not Use Locks as Application-Wide Mutexes

Pessimistic DB locks guard rows/keys managed by the DB lock manager; they do not automatically lock cache entries, external services, or logical invariants untied to locked rows.

## 17. Optimistic vs. Pessimistic Locking: Choosing Tests by Design Decision

| Criterion | Optimistic `@Version` | Pessimistic `PESSIMISTIC_WRITE` |
|---|---|---|
| On read | Normally does not write-lock the row immediately | Requests a DB lock on read / query |
| Conflict | Detected at update/flush/commit | Waits/times out/deadlocks on lock contention |
| Best fit | Low contention, read-heavy | High contention, serialization needed at row level |
| Failures | Optimistic conflict | Lock timeout / deadlock / transaction abort |
| Primary test | Both read version N, only one commits | Holder locks, waiter waits/proceeds after release |
| Overhead | Retry logic | DB locks / connection wait |
| Risk | Stale writes if version missing or bulk bypass | Deadlocks, long waits, reduced throughput |

### 17.1. Multiple Solutions Exist for the Same Invariant

Reserving stock can be protected using:

- Managed entity `@Version` with retry.
- `PESSIMISTIC_WRITE` before deducting.
- Atomic conditional SQL update.

Each strategy requires its own concurrency test; no single approach is universally “right” for every workload.

### 17.2. Tests Must Mirror the Production Strategy

If production uses atomic SQL decrement, a test checking only `@Version` on the entity does not prove the endpoint works. Tests must exercise the deployed service/repository path.

## 18. Atomic Conditional UPDATE: Testing Against Overselling

For some workloads, rather than loading the entity and subtracting in memory, a conditional SQL UPDATE can be used:

```sql
UPDATE inventory_items
SET available_quantity = available_quantity - :requested,
    version = version + 1
WHERE id = :item_id
  AND tenant_id = :tenant_id
  AND available_quantity >= :requested;
```

Then inspect the affected row count.

### 18.1. Why Is an Atomic Statement Useful?

The `available_quantity >= :requested` predicate is evaluated by the database inside an UPDATE operation under the DB's atomicity/locking semantics. Under appropriate isolation and statement semantics, two concurrent updates cannot both deduct from stale stock when the balance is insufficient for both; one update typically waits and evaluates against current committed state, or fails/retries due to serialization.

### 18.2. JPQL Bulk Update

```java
int updated = em.createQuery(
        "update InventoryItem i " +
        "set i.availableQuantity = " +
        "    i.availableQuantity - :requested, " +
        "    i.version = i.version + 1 " +
        "where i.id = :id " +
        "and i.tenantId = :tenant " +
        "and i.availableQuantity >= :requested")
    .setParameter("requested", amount)
    .setParameter("id", itemId)
    .setParameter("tenant", tenantId)
    .executeUpdate();
```

If numeric `@Version` is incremented explicitly as shown, bulk SQL can preserve version semantics for other managed-entity writers. However, JPQL bulk DML **does not apply per-entity lifecycle callbacks/validation automatically**, and a persistence context that already loaded `InventoryItem` becomes stale. Pick clean transaction boundaries, or clear/refresh as needed.

### 18.3. Concurrency Testing

Fixture: `stock=10`.

```text
Worker A: requests reserve 7
Worker B: requests reserve 6

Expected:
    affected rows A/B = (1,0) or (0,1)
    committed stock = 3 or 4
    never negative
    no oversold orders committed
```

Under stricter DB isolation, one worker might receive a serialization error instead of `affected rows = 0`. The test must define the policy: retry serialized operations in a new transaction, then assert the business invariant.

### 18.4. Row Count Is Only Part of Transaction Result

`executeUpdate() == 1` does not mean the transaction committed successfully. When the application must also insert an `Order`/`Reservation` in the same transaction, only mark the reservation successful after the entire unit of work commits. If order insertion fails and the transaction rolls back, the stock decrement must roll back too.

### 18.5. Idempotency

A client may retry the same HTTP request after a network timeout. If the reserve action lacks an idempotency key / unique request ID, even if each atomic UPDATE is correct, retrying can deduct stock **twice** while inventory remains sufficient.

This is distinct from races over quantity. Test “two requests with the same `requestId`” to guarantee only one business reservation is persisted when the API promises idempotency.

### 18.6. Do Not Assume Every Bulk UPDATE Portably Supports `RETURNING`

PostgreSQL `UPDATE ... RETURNING` can return the new row/version, yet it is not portable JPQL bulk update syntax; using it requires native SQL/driver support and dedicated integration tests.

## 19. Isolation Levels: How Do Two Transactions See Data?

Locking and isolation are related axes, not identical concepts.

### 19.1. Common Levels

| Isolation | Visibility and Protection Under the SQL Model |
|---|---|
| READ UNCOMMITTED | May permit dirty reads depending on DB; many DBs promote actual behavior to READ COMMITTED |
| READ COMMITTED | Prevents dirty reads; repeated reads can see newer committed data |
| REPEATABLE READ | Protects against certain non-repeatable reads; phantom/write-skew behavior varies by DB |
| SERIALIZABLE | Outcome equivalent to some serial execution order if transactions commit; may abort/require retry |

These rows describe a **generalized model**; implementations differ across PostgreSQL snapshot isolation, MySQL InnoDB, SQL Server row-versioning, and Oracle. Never infer every lock/collision outcome from the isolation level name without testing the target RDBMS.

### 19.2. JPA Has No Single Portable Property for All Isolation Settings

JPA handles transactions, lifecycle, and locking. Isolation is usually configured via DataSource/JDBC, the transaction manager, or DB session defaults. Spring example:

```java
@Transactional(
    isolation = Isolation.REPEATABLE_READ
)
public void operation() { /* ... */ }
```

Behavior depends on transaction manager, connection, datasource, and DB support. Do not arbitrarily invoke `setTransactionIsolation` mid-transaction on a connection without understanding framework rules.

### 19.3. Verify Effective Isolation

On PostgreSQL:

```sql
SHOW transaction_isolation;
```

or inspect `java.sql.Connection.getTransactionIsolation()` inside the active transaction/connection. Do not assume a Spring annotation changed isolation if the method was self-invoked or joined an active transaction with `REQUIRED` propagation.

### 19.4. Isolation Tests Must Ask Specific Questions

For example: “T1 SELECTs order count; T2 INSERTs/COMMITs; T1 SELECTs again” to observe non-repeatable or phantom behavior. This differs from “two transactions concurrently updating one entity version.”

### 19.5. READ COMMITTED Does Not Prevent Lost Updates

In many DBs, a read-modify-write implementation lacking version/lock/atomic predicates can overwrite state just committed by another transaction. Proper locking, versioning, or conditional SQL remains essential.

## 20. Non-Repeatable Read: Two Queries in One EM Can Differ From DB Snapshot

Hypothetical test:

```text
T1 begins, SELECT item.quantity -> 10
T2 begins, UPDATE item.quantity -> 8, COMMIT
T1 SELECT item.quantity again -> ?
```

Under READ COMMITTED, the second query could see 8 in the DB. However, **EntityManager L1 cache** can cause a second `em.find(Item, id)` to return the same old managed instance with 10 without even querying SQL.

### 20.1. Do Not Confuse Persistence Context Caching With Isolation

```java
InventoryItem first = emA.find(
    InventoryItem.class, itemId);
InventoryItem second = emA.find(
    InventoryItem.class, itemId);

assertSame(first, second);
```

JPA may skip hitting the database on the second `find`, even if transaction isolation allows seeing newer committed data.

### 20.2. Use `refresh` Deliberately

```java
emA.refresh(first);
```

`refresh` asks the provider to reload state (under current transaction isolation), helping tests observe DB changes. However, it can overwrite local unflushed entity mutations and should not be used casually in business logic.

### 20.3. `clear` and Independent Queries

`emA.clear()` detaches all managed entities so a subsequent `find` queries again, yet the transaction snapshot may still hide T2's commit under REPEATABLE READ. Thus:

```text
clear != change transaction isolation
refresh != bypass database snapshot rules
```

### 20.4. Design Tests Carefully

If the goal is measuring **database READ COMMITTED repeat-read behavior**, run a scalar JDBC SELECT in transaction A, or deliberately clear/refresh and verify real SQL. If the goal is **JPA persistence context stale views**, calling `find` on the same EM is a separate test.

### 20.5. Distinguish Snapshot Lifetime From Context Lifetime

An EntityManager can outlive one transaction; how L1 cache retention interacts with transaction begin/end can make observed values differ from a JDBC-only test. Concurrency tests must specify both **context lifetime** and **transaction lifetime**.

## 21. Phantom Reads: Testing Newly Appearing Rows

Scenario:

```text
T1: SELECT COUNT(*) FROM orders WHERE status='PENDING' -> 5
T2: INSERT new PENDING order, COMMIT
T1: SELECT COUNT(*) same predicate -> ?
```

### 21.1. READ COMMITTED

T1 may see `count=6` on the second query because each statement sees newly committed data according to DB behavior.

### 21.2. REPEATABLE READ

Depending on the DB, T1 may retain its snapshot and return `count=5`. Never assign one universal behavior to all RDBMSs based solely on the name REPEATABLE READ.

### 21.3. Aggregate Queries Do Not Hit L1 the Same Way `find` Does

`COUNT`/JPQL queries normally execute SQL; EntityManager does not synthesize full aggregate query results purely from managed entities. Still, auto-flush, query cache (if enabled), and transaction snapshots influence results. Keep test setups transparent.

### 21.4. Do Not Use Phantom Tests to Prove Single-Row Update Locking

Phantom/range predicates behave differently from single-row lost updates. If the business invariant is “at most 100 active bookings,” examine predicate/range locking, SERIALIZABLE isolation, or aggregate counter DB constraint strategies—not just `@Version` on individual booking entities.

### 21.5. Keep Transaction A Genuinely Open

If the test runs A's two queries in two separate transactions, that is not a repeat-read within one transaction. Clearly log begin/end boundaries in logs and tests.

## 22. Write Skew: Two Different Rows Violating a Shared Invariant

`@Version` on one row protects when two transactions update **that same row**. Yet a business invariant can span multiple rows.

### 22.1. On-Call Doctors Example

```text
on_call_doctors
    Alice: on_call=true, version=1
    Bob:   on_call=true, version=1

Invariant: at least one doctor must be on_call.
```

Two transactions:

```text
T1 reads: Bob still on_call -> allows Alice off
T2 reads: Alice still on_call -> allows Bob off

T1 updates Alice.on_call=false, version=2
T2 updates Bob.on_call=false, version=2

Each transaction modifies a different row.
```

Outcome if both commit:

```text
Alice off
Bob off
Invariant broken
```

Each row's version check still passes because no two writers touched the same row.

### 22.2. Why Is This Not a Simple Lost Update?

Neither row was overwritten by the other transaction's update. The bug occurs because both transactions read a **collective condition** and then wrote to disjoint rows, yielding a forbidden combined state.

### 22.3. How to Test

1. Seed two rows with `on_call=true`, commit.
2. Start T1 and T2 under the isolation level under evaluation.
3. T1 queries all on-call doctors, sees `count=2`.
4. T2 also sees `count=2` before either writes.
5. T1 sets Alice off; T2 sets Bob off.
6. Both attempt to commit.
7. Reload in a third EM, asserting either the invariant holds or—in a reproduction test—demonstrating the current configuration fails to preserve it.

### 22.4. Remedies

- SERIALIZABLE isolation combined with retrying on serialization abort.
- Locking a shared “guard”/parent shift row or locking all relevant rows in deterministic order.
- Modeling the invariant via a counter or DB constraint strategy.
- Designing an aggregate root carrying a shared version whenever writers update the guard row.

Do not assume `@Version` on Alice and Bob independently protects “at least one doctor on call.”

### 22.5. PostgreSQL Snapshot Isolation

PostgreSQL REPEATABLE READ uses snapshot isolation and can allow write skew in certain patterns; SERIALIZABLE can abort a transaction to preserve serializability. Test on the target RDBMS and version rather than extrapolating from H2.

## 23. Serializable Transactions and Retries

SERIALIZABLE does not mean concurrent operations simply “wait their turn” and all commit.

### 23.1. Serialization Failures Can Occur

The database may detect that concurrent execution cannot be ordered into a valid serial schedule and abort one transaction. PostgreSQL commonly uses SQLSTATE `40001` for serialization failures; other DBs use different codes/exceptions.

### 23.2. Retry the **Entire** Transaction

If a transaction fails due to a serialization conflict:

```text
begin new transaction
  -> reload source rows
  -> re-evaluate business invariant
  -> make updates
commit
```

Never retry only the last SQL statement against stale cached entity state, and never continue a context marked rollback-only.

### 23.3. Testing Retry Policies

Tests should verify:

- Conflicts are identified accurately.
- Retries are bounded.
- Each retry uses a new transaction/EntityManager context.
- Business validation is re-executed.
- External side effects are not emitted twice.
- Final outcome preserves the invariant.

### 23.4. Retries Differ From Idempotency

Transaction retry on serialization failure handles transient DB concurrency aborts; idempotency protects business actions when a client/message redelivers a request. The two concepts relate, yet neither replaces the other.

### 23.5. Do Not Turn Every Error Into a Serialization Retry

UNIQUE violations on an already-existing business key, permission denied, invalid input, and SQL syntax errors should normally not be retried blindly. Classify failures cleanly.

## 24. Deadlocks: Two Transactions Locking Resources in Opposite Order

Example:

```text
T1: LOCK row A
T2: LOCK row B
T1: try LOCK row B -> wait for T2
T2: try LOCK row A -> wait for T1
```

The two transactions form a **wait cycle**. The database deadlock detector typically selects a victim to roll back or reject.

### 24.1. How to Construct the Test

- Seed committed rows A and B.
- T1 takes `PESSIMISTIC_WRITE` on row A, signals `lockedA`.
- T2 takes `PESSIMISTIC_WRITE` on row B, signals `lockedB`.
- Once both signals arrive, T1 attempts to lock B and T2 attempts to lock A.
- Await results with a timeout.
- Assert at least one transaction aborts due to deadlock per DB semantics; the other can then proceed after the victim rolls back.
- Clean up and read final state.

### 24.2. Do Not Place a Barrier After the Second Lock

If each thread waits to acquire its second lock before hitting a barrier, both block before reaching it. Place the barrier **after the first locks, before the second locks**.

### 24.3. Deadlock Victim Choice Is Nondeterministic

Do not hardcode “T2 always dies”; the database can choose either T1 or T2 as the deadlock victim. If production handlers retry deadlock victims, assert the final invariant and retry bounds.

### 24.4. Reducing Deadlocks via Consistent Lock Ordering

If all business operations lock A before B in ascending ID order, cycles become far less likely. A test can run two requests with opposite business directions while code locks in sorted ID order, asserting both complete without deadlock in that scenario.

### 24.5. Database Deadlocks Differ From Application-Level Barrier Deadlocks

A DB deadlock produces a SQLState or lock diagnostic, whereas a test stuck on a misplaced `CountDownLatch` is not a DB bug. Distinguish them using logs, thread dumps, DB wait views, and phase markers.

### 24.6. Never Run Deadlock Tests Against Production

Deadlock experiments belong on isolated test databases; they hold locks and force rollbacks that disrupt live workloads.

## 25. Spring `@Transactional` in Tests: Dangerous Misconceptions

In Spring Data JPA, repository/service methods typically run under Spring-managed transactions. Concurrency tests must ensure **operations are not accidentally collapsed into a single transaction**.

### 25.1. `@Transactional` on the Test Method

```java
@SpringBootTest
@Transactional
class InventoryServiceTest {

    @Test
    void test() {
        // ...
    }
}
```

Many Spring test setups roll back the test method's transaction automatically upon completion. While convenient for simple integration tests, it is **unsuitable for testing commit/visibility across transactions** without explicit boundary management.

### 25.2. Uncommitted Fixtures Are Invisible to Other Threads

If a test creates an `InventoryItem` inside an uncommitted test transaction and then spawns a worker thread calling a `@Transactional` service:

```text
Test thread Tx A: persist item, flush, not commit
Worker thread Tx B: find item -> may not see item
```

The new thread does not inherit the Spring test transaction bound to the original thread. The test can fail because the fixture is invisible, not because of version locking.

### 25.3. Worker Threads Do Not Automatically Join the Test Thread's Transaction

Spring's standard transaction context is thread-bound. Calling a `@Transactional` service on a worker executor creates a separate transaction. That helps test concurrency, provided setup/cleanup fixtures are committed and managed separately.

### 25.4. Avoid Defaulting to Class-Level `@Transactional` on Concurrency Tests

For tests needing two independent commits, omit the wrapping test transaction on the test method, or use Spring Test `TestTransaction`/`TransactionTemplate`/`@Transactional(propagation=NOT_SUPPORTED)` as appropriate to make fixture setup and worker transactions explicit.

### 25.5. Limitations of `REQUIRES_NEW`

`Propagation.REQUIRES_NEW` suspends the current transaction and starts a new one when invoked properly through a Spring proxy. However, internal calls via `this` (self-invocation) in proxy mode bypass the proxy and render the annotation ineffective.

### 25.6. Two Service Beans Do Not Necessarily Mean Two Transactions

Two repository or service calls in the same thread within an active transaction using `REQUIRED` propagation join **the same transaction**, even across different beans. Never equate `@Transactional` call count with actual DB transaction count.

### 25.7. OpenEntityManagerInView Does Not Fix Concurrency Tests

Open Session/EntityManager in View extends the persistence context across a web request, yet creates no concurrent transaction schedule. Correctness tests should establish clean, independent service transaction boundaries.

## 26. Using `TransactionTemplate` for Independent Transactions

When you don't want to manage resource-local `EntityTransaction` manually, Spring's `TransactionTemplate` structures transactions cleanly.

### 26.1. Sample Setup

```java
@Autowired
PlatformTransactionManager transactionManager;

@PersistenceContext
EntityManager em;

TransactionTemplate newTx() {
    TransactionTemplate template =
        new TransactionTemplate(transactionManager);
    template.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    return template;
}
```

### 26.2. Two Threads Each Calling `TransactionTemplate`

```java
Callable<Integer> reserveWork(
        Long itemId,
        int amount,
        CyclicBarrier loadedBarrier) {

    return () -> newTx().execute(status -> {
        InventoryItem item =
            em.find(InventoryItem.class, itemId);
        try {
            loadedBarrier.await(
                10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        } catch (BrokenBarrierException
                 | TimeoutException e) {
            throw new IllegalStateException(e);
        }
        item.reserve(amount);
        return item.getAvailableQuantity();
    });
}
```

Here `em` is a Spring `@PersistenceContext` proxy resolving the EntityManager bound to **each worker thread's transaction**, rather than sharing a raw application-managed EntityManager across threads. This requires Spring JPA transaction integration to be configured properly.

### 26.3. Propagation Caution With Test Transactions

Even `REQUIRES_NEW` needs a sufficiently sized connection pool and requires that a parent test transaction not hold fixture locks/resources. If the test thread holds an uncommitted fixture, `REQUIRES_NEW` workers cannot read it.

### 26.4. Callback Return Value Precedes Caller Return Only After Commit Handling

`TransactionTemplate.execute(...)` normally handles commit/rollback before returning to the caller. An exception during commit propagates out of `execute`; tests must catch the proper conflict type rather than trusting callback logic alone.

### 26.5. Testing the Real Service

If production business logic resides in an `@Transactional` `InventoryService.reserve(...)`, prefer calling the **real service** from both worker threads (rather than writing ad-hoc SQL bypassing the service) so tests verify authorization, retries, and deployed transaction rules.

### 26.6. When to Use Resource-Local Helpers

Resource-local EMs demonstrate persistence contexts and transactions transparently for pure JPA tests. In Spring-managed/JTA stacks, `TransactionTemplate` or service proxies are safer than calling `em.getTransaction()` on a container-managed EntityManager.

## 27. Spring Test `TestTransaction` and Fixture Lifecycle

Spring Test provides `TestTransaction` to manage test-managed transactions where supported.

### 27.1. Separating Fixture Setup From the Race

One workflow:

```text
Test-managed Tx:
    persist fixtures
    flagForCommit + end

Start worker transactions A/B:
    simulate race

Independent verification:
    query committed state

Cleanup:
    explicit transaction
```

### 27.2. Do Not Roll Back the Test Transaction Expecting Worker Commits to Undo

`REQUIRES_NEW` workers or separate thread-bound transactions **genuinely commit**; rolling back the wrapping test transaction will not undo those commits. Teardown must clean up data written by worker transactions or use an ephemeral database/schema per test.

### 27.3. Log Transaction Boundaries as Part of Test Output

Example:

```text
seed tx committed id=100
worker-A tx begin
worker-B tx begin
worker-A read version=0
worker-B read version=0
worker-A tx committed
worker-B tx rollback optimistic conflict
verify tx read quantity=3
```

Phase labels quickly separate failures in data setup, barriers, transaction annotations, or SQL.

## 28. Transaction Propagation and Self-Invocation

### 28.1. An Annotation Alone Does Not Create a Boundary

```java
@Service
class InventoryService {

    public void run() {
        reserveInNewTransaction(); // this-call, no proxy dispatch.
    }

    @Transactional(
        propagation = Propagation.REQUIRES_NEW)
    public void reserveInNewTransaction() {
        // ...
    }
}
```

With Spring proxy-based transactions, calling a method on `this` bypasses the interceptor and **does not** start a new transaction as intended.

### 28.2. How to Fix

- Call the method on another Spring bean proxy.
- Use `TransactionTemplate` / programmatic transaction boundaries.
- Use AspectJ transaction weaving if deliberately configured and tested.

### 28.3. Test Actual Outcomes, Not Method Invocation Counts

Verifying that `reserveInNewTransaction` was invoked is insufficient. Inspect transaction status, connection binding, and committed DB outcomes; calling a method does not prove transaction advice ran.

### 28.4. Transaction Synchronization Callbacks

If a service uses `TransactionSynchronizationManager.registerSynchronization(...)` to publish post-commit events, each independent worker transaction must genuinely have synchronization active. Concurrency tests may need to assert not just DB rows, but also exact-once outbox/event behavior.

## 29. Connection Pool Starvation and “Fake Deadlocks”

Suppose pool size=1 while two transactions both need a connection:

```text
T1: get connection -> success
T1: wait for T2 read complete

T2: get connection -> blocked on pool
T2: never reads, never signals
```

The test times out, yet it is **not** a database deadlock or lock conflict.

### 29.1. Inspect Pool Metrics

HikariCP and similar pools expose active/idle/pending counts. For a two-concurrent-DB-transaction test, confirm:

- Pool max size is sufficient.
- The coordinator is not accidentally holding a connection.
- Migrations or health checks are not exhausting connections.
- Transaction B actually dispatched SQL to the DB before concluding a lock wait.

### 29.2. Separate Pool Wait From DB Lock Wait

Pool waits happen before obtaining a JDBC connection. DB lock waits happen after SQL reaches the DB while waiting on a row or table lock. Metrics, stack traces, and DB catalog views differentiate the two.

### 29.3. Do Not Increase Pool Size to Mask Every Bug

If a test places a barrier wrongly after a locking statement, even `pool size = 100` will hang. Audit choreography before tweaking pool settings.

### 29.4. Parallel Test Execution Can Exhaust the Pool

Running multiple JUnit test classes in parallel—each spawning multiple workers—can exceed pool capacity. Configure appropriate isolation/resource limits or disable parallelization for high-contention test groups lacking dedicated DB instances.

### 29.5. One Worker Holding a Connection Too Long

Long-running streams/transactions or debugger breakpoints can hold DB locks. Put resource teardown and bounded awaits in place so one failing test never poisons subsequent tests.

## 30. Thread Safety and Transaction Context

### 30.1. Never Share a Raw EntityManager

`EntityManager` is not thread-safe. Each task creates and closes its own EM, or uses a Spring proxy routing to the current transaction/thread.

### 30.2. `EntityManagerFactory` Can Be Shared

`EntityManagerFactory` is designed for sharing and producing multiple EMs. Tests normally bootstrap one factory per persistence unit configuration.

### 30.3. Never Pass Managed Entities Across Threads

A managed entity holds references tied to its persistence context graph. Passing it to another thread without proper lifecycle handling risks stale reads, context errors on lazy loading, or unintended overwrites.

### 30.4. JPA Thread-Safety Semantics Differ From Java Object Thread Safety

Even when an entity has `@Version`, the Java object itself is not thread-safe. Two threads mutating fields on **the same Java object** trigger a Java Memory Model data race before JPA or the DB ever sees it.

### 30.5. Transaction Contexts Do Not Propagate Automatically Across Executors

In standard Spring setups, `@Transactional` does not propagate into `CompletableFuture.supplyAsync` or raw `ExecutorService` threads. If a worker needs a transaction, establish the boundary inside the worker using a proxied bean or transaction manager. Do not attempt to clone ThreadLocal transaction state.

### 30.6. Security Contexts Do Not Propagate Automatically Either

If concurrency tests call services requiring a principal or tenant, initialize valid security context inside each worker per framework conventions, or pass explicit, validated command contexts. Avoid mutable global actor state.

### 30.7. ThreadLocal Cleanup

If tests manually set tenant/security contexts, clear them in `finally` after each task so pooled thread reuse does not leak one task's tenant into the next.

## 31. L1 Cache, L2 Cache, and Observing Stale State

JPA's L1 cache belongs to each EntityManager. L2 cache (when enabled) can be shared at the `EntityManagerFactory` scope.

### 31.1. L1 Cache Is Not Shared Between EM A and EM B

`emA.find(id)` and `emB.find(id)` return separate managed instances; mutations in A do not update Java objects in B.

### 31.2. L2 Cache Can Change Where SELECTs Read From

Providers may hydrate entities from a shared L2 cache within a transaction. Concurrency, invalidation, and locking depend on cache provider and strategy. When testing **exact DB isolation**, check whether L2 cache is active and observe real SQL.

### 31.3. `em.clear()` Does Not Clear Shared L2 Cache

`em.clear()` clears L1 context state. L2 cache has its own eviction APIs such as `emf.getCache().evict(...)` when supported. Tests must clarify whether they are testing JPA cache consistency or database transaction behavior.

### 31.4. Even a Fresh Verification Context Must Account for Caching

If the goal is verifying persisted DB values, a new EntityManager **might** still read from L2 cache. For pure DB-outcome checks, use direct JDBC queries or cache eviction/bypass hints per provider configuration to confirm physical rows.

### 31.5. Do Not Unconditionally Disable Caching Everywhere

If production uses L2 cache, keep at least one integration test group verifying cache invalidation under concurrency. However, tests specifically isolating DB isolation mechanics should disable or bypass cache to avoid confounding variables.

### 31.6. Bulk Updates and L2 Consistency

Bulk JPQL/native SQL can bypass managed entity lifecycles and affect cache synchronization depending on provider. Tests after bulk writers should confirm reloaded or cached readers do not serve stale state outside policy.

## 32. Test Fixtures and Per-Test Data Independence

### 32.1. Never Share Unreset Business Keys

If two test cases reuse `(TENANT_A, SKU-RED)`, one can corrupt the other's fixture. Generate distinct IDs/business keys or reset DB/schema cleanly before each test.

### 32.2. Seed Data Must Be Committed

Do not rely on an auto-rolled-back Spring test-managed transaction to make fixtures visible to workers; commit setup separately before launching the concurrency scenario.

### 32.3. Cleanup Must Happen After Workers Exit

Delete rows only when:

- All futures have completed or been canceled.
- Workers have rolled back and closed.
- No active transaction still holds needed locks.

### 32.4. Parallel JUnit Tests

When running tests in parallel, isolate by schema, tenant, or test prefix rather than truncating shared tables. One test truncating a shared table can wipe another running test's fixtures, creating flaky failures.

### 32.5. Identity/Sequences Do Not Have to Reset to 1

Tests should capture DB-assigned `Long id` values rather than hardcoding `ID=1` unless explicitly assigned by the fixture. Sequence gaps after failed transactions are normal.

### 32.6. Unique Fixtures vs. Stress Randomness

Randomized IDs prevent collisions across tests, yet business outcome assertions must remain predictable. Use fixed seeds when reproducing schedules, and log random seeds during stress testing.

## 33. `OPTIMISTIC_FORCE_INCREMENT` and `PESSIMISTIC_FORCE_INCREMENT`

JPA defines lock modes that request incrementing an entity's version even when a transaction does not alter its regular scalar fields.

### 33.1. Why Use Force Increment?

An aggregate root `PurchaseOrder` has version N, yet a business operation only adds an `OrderItem` in a child table. If the parent's version doesn't advance under the mapping/provider, a concurrent command inspecting only `PurchaseOrder.version` might miss the collection mutation.

One design approach explicitly requests an aggregate-root lock/version increment:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId);

em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT);

// Validate and modify aggregate children.
```

Exact semantics and timing of the version increment depend on provider/JPA lifecycle; verify in real tests that concurrent operations reading the same aggregate root version cannot both commit on top of the stale version.

### 33.2. `PESSIMISTIC_FORCE_INCREMENT`

```java
em.lock(
    order,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT);
```

Combines a pessimistic lock request with a version increment per JPA rules when supported by entity/version configuration. It is unnecessary for ordinary updates; use it when aggregate concurrency contracts require it.

### 33.3. Force Increment Does Not Lock All Child Tables Automatically

The parent's version acts as a concurrency guard only when **all writers follow the protocol**. A JDBC job inserting child items without checking/updating the parent version breaks that invariant. Test non-standard write paths as well.

### 33.4. Testing It

Have two transactions read the same parent version; each adds a different child and requests force increment on the parent. Assert both cannot succeed if the business requires exclusive aggregate edits. After conflict, reload and verify child row count.

### 33.5. Lock Modes Are Not Supported on Every Mapping

Versionless entities, provider features, DB dialects, and lock mode rules differ. Unsupported combinations can throw `PersistenceException`/`UnsupportedOperationException` or equivalent errors. Test against properly versioned mappings rather than forcing versions blindly on versionless entities.

## 34. Pessimistic Lock Scope and Association Graphs

`PESSIMISTIC_WRITE` on a parent does not always cause the database to lock **every child row**.

### 34.1. The Goal of “Locking the Aggregate”

Given:

```text
PurchaseOrder(id=10, version=3)
  |- OrderItem(id=101)
  |- OrderItem(id=102)
```

If transaction A locks `PurchaseOrder`, transaction B might still update `OrderItem#101` via direct SQL unless DB lock conflicts or an explicit protocol prevents it.

### 34.2. `jakarta.persistence.lock.scope`

JPA defines `PessimisticLockScope`/lock scope hints describing pessimistic locks across certain relationships per spec/provider. Physical scope, join tables/owned collections, and DB support vary; do not assume `EXTENDED` locks an arbitrary object graph.

### 34.3. Testing the Actual Invariant

If the application promises “only one transaction may edit any child in Order #10,” test:

1. A locks the parent.
2. B attempts to edit a child through the real service.
3. Confirm B waits, aborts, or hits the concurrency guard per contract.
4. Reload parent and children after commit.

### 34.4. Adopt a Consistent Concurrency Protocol

One viable protocol:

```text
Every command modifying aggregate children:
    lock parent first
    validate parent state
    modify children
    commit
```

Any write path skipping the parent lock can bypass the policy. Test APIs, scheduled jobs, and bulk updates under the same protocol.

### 34.5. Lock Ordering

If a command must lock multiple parent rows, lock them in deterministic ID order to reduce deadlocks. Test two requests operating A→B and B→A while locking in sorted order.

## 35. Flush Mode Can Shift When Conflicts Occur

### 35.1. `FlushModeType.AUTO`

JPA may flush before a query to maintain query consistency. If a test expects an optimistic error at commit yet executes a JPQL query midway, the exception can surface earlier.

### 35.2. `FlushModeType.COMMIT`

Providers may defer synchronization until commit. Still, do not rely on “zero SQL before commit in every situation” due to identity generation, callbacks, and provider behaviors.

### 35.3. Tests Should Span the Full Operation Phase

A helper:

```java
try {
    item.reserve(amount);
    em.flush();
    tx.commit();
} catch (RuntimeException failure) {
    // Classify and rollback.
}
```

The exception site may be either `flush` or `commit`. Never wrap only `em.flush()` in `assertThrows` if deferred DB constraints fail at commit.

### 35.4. Auto-Flush Before a Pre-Check

If a test already mutated pending state in the same EM and then calls `existsBy...`, JPA may auto-flush, altering the lock/visibility schedule. In race tests, clearly control **when entities are mutated** vs. **when queries that may auto-flush run**.

### 35.5. Never Change Flush Mode to “Hide” Bugs

Changing flush mode just to make a test pass does not fix a broken concurrency contract. Choose the flush mode matching the use case and handle exception timing flexibly per spec/provider.

## 36. Testing Races With Business Side Effects

An ordering transaction might perform:

```text
reserve stock
insert order
insert order items
insert payment intent
insert outbox event
commit
```

### 36.1. A Failed Transaction Must Roll Back All DB State

When transaction B fails to reserve due to a version conflict or insufficient stock, assert:

- No committed order from B.
- No order item rows from B.
- No “OrderConfirmed” outbox event from B.
- No stock decrement from B.

### 36.2. External Side Effects Sit Outside the DB Transaction

If a service sends an email, webhook, or payment gateway request before the DB commits, an optimistic conflict at commit leaves an invalid email or charge behind. Tests must verify external side effects occur strictly according to transaction outcome via transactional outbox/after-commit hooks and idempotency.

### 36.3. Event Retries Require Idempotency

An event consumer can receive the same `OrderConfirmed` twice. Database `UNIQUE` request keys / event IDs prevent deducting stock twice. Test concurrent retries and duplicates, not only single-delivery execution.

### 36.4. Cross-Row Constraints

When a transaction updates `InventoryItem` and creates a separate `Reservation`, a unique constraint on `reservation_request_id` enforces an exactly-once business action on client retry. Assert affected row counts and record counts.

### 36.5. Do Not Assert Quantity Alone

In a duplicate-order failure, stock might remain non-negative while the customer gets charged twice. Tests must validate the **full business invariant**, not a single column.

## 37. Concurrency and Many-to-Many Associations

Two EntityManagers modifying `@ManyToMany` associations concurrently can cause duplicate links, lost updates, or constraint errors.

### 37.1. Example

```text
T1: load User.roles -> [USER]
T2: load User.roles -> [USER]

T1: add SUPPORT
T2: add AUDITOR
```

The domain might want `[USER,SUPPORT,AUDITOR]`, yet join-table storage, collection ownership, versioning, and concurrency protocol decide the true outcome.

### 37.2. Parent Version Does Not Protect All Collection Updates by Default

JPA providers may increment version when owning collections change per mapping rules, but behavior for inverse sides, join tables, and native updates must be verified. If concurrent membership changes must merge safely, define an explicit protocol (parent version/locking/atomic insert constraints).

### 37.3. Unique Pair in the Join Table

```sql
UNIQUE (user_id, role_id)
```

prevents exact duplicate membership rows, yet does not stop one transaction from deleting a role another transaction just added if the application replaces the whole collection snapshot without concurrency control.

### 37.4. Orphan Removal Under Concurrency

Two writers modifying child collections with `orphanRemoval=true` can accidentally delete a newly inserted child if merging stale detached graphs. Test with two independent EMs, verify child rows after commit/retry, and avoid merging whole graphs blindly from clients.

### 37.5. Assert Membership Updates Against DB State

Do not assert only Java `Set.size()` in each EM; one EM may hold a stale collection snapshot. Reload the join table or entity graph in a fresh context after transactions finish.

## 38. Soft Deletes, Uniqueness, and Concurrent Restores

A business key may only be unique among active rows:

```text
tenant_id, sku, deleted_at
```

### 38.1. Partial Unique Index

PostgreSQL:

```sql
CREATE UNIQUE INDEX ux_products_active_sku
ON products (tenant_id, sku)
WHERE deleted_at IS NULL;
```

When two transactions concurrently restore two archived rows sharing the same tenant+SKU: only one should succeed if policy enforces active uniqueness.

### 38.2. Test Design

1. Create two archived rows sharing the same key, commit.
2. A and B in two independent EMs each load one archived row.
3. Barriers ensure both decide to restore before writing.
4. Both set `deletedAt=null` and compete to commit.
5. Assert one commits and active row count for the key is `1`.

### 38.3. Do Not Mechanically Substitute `UNIQUE(tenant,sku,deleted_at)` for a Partial Index

NULL semantics may permit multiple active rows (`deleted_at=NULL`) without conflict in databases treating NULLs as distinct. This is DB-specific uniqueness behavior that must be tested.

### 38.4. Temporal Uniqueness Is a Domain Requirement

If business rules allow reusing SKUs of deleted records, schema constraints and restore/create policies must jointly protect the race. Never rely on pre-check counts before restore.

## 39. Testing Multiple Tenants Sharing Business Keys

`UNIQUE(tenant_id,sku)` serves two requirements:

- **Disallow** two records with the same key inside one tenant.
- **Allow** two different tenants to use the same SKU when uniqueness is tenant-scoped.

### 39.1. Two Separate Concurrency Tests

**Same tenant**:

```text
A inserts (TENANT_A, SKU-RED)
B inserts (TENANT_A, SKU-RED)
Expected: one committed
```

**Different tenants**:

```text
A inserts (TENANT_A, SKU-RED)
B inserts (TENANT_B, SKU-RED)
Expected: both committed
```

### 39.2. Concurrency Does Not Replace Authorization

Tenant isolation must be enforced on resource queries and references. Passing a cross-tenant duplicate-key test does not prove user A cannot update tenant B's item.

### 39.3. Case Normalization

If SKU uniqueness is case-insensitive, concurrent inserts of `sku-red` and `SKU-RED` must collide according to business policy. DB collations/normalized indexes and tests must agree.

## 40. JPA Bulk UPDATE and Optimistic Versioning

JPQL bulk updates:

```java
em.createQuery(
    "update InventoryItem i " +
    "set i.availableQuantity = :qty " +
    "where i.id = :id")
  .setParameter("qty", 5)
  .setParameter("id", itemId)
  .executeUpdate();
```

do not manage entity versions or lifecycle like managed-entity updates.

### 40.1. Risk

If another EM already loaded `InventoryItem` with `version=3`, a bulk update that omits incrementing version can change DB quantity to 5 while leaving `version=3`. The older EM can subsequently update, pass the version check, and overwrite.

### 40.2. Illustrative Test

```text
T1 loads item version=3
T2 bulk UPDATEs quantity=5 (version remains 3), COMMITs
T1 updates quantity=7 and COMMITs

Expected if protocol is broken:
T1 may overwrite T2 because version is unchanged.
```

This test **catches an architectural flaw**, not desired behavior. Specify the invariant/expected failure according to project policy and test on the real provider.

### 40.3. Fixing With Versioned Conditional Bulk Update

```java
int affected = em.createQuery(
    "update InventoryItem i " +
    "set i.availableQuantity = :qty, " +
    "    i.version = i.version + 1 " +
    "where i.id = :id " +
    "and i.version = :expectedVersion")
  .setParameter("qty", 5)
  .setParameter("id", itemId)
  .setParameter("expectedVersion", version)
  .executeUpdate();
```

Treat `0` affected rows as a conflict/stale state; clear/refresh contexts per transaction design.

### 40.4. Native SQL and Database Triggers

External JDBC/native writers must obey the same protocol or rely on DB-level guards to protect the invariant. Java `@Version` does not automatically apply to SQL writers outside JPA.

### 40.5. Never Assume Bulk DML Is “Faster Therefore Safer”

Bulk SQL reduces round trips yet bypasses callbacks, dirty checking, entity cache sync, and domain methods. Concurrency tests must traverse the real write path and inspect consequences.

## 41. Diagnosing a Failed Concurrency Test

A `TimeoutException` alone does not prove a database deadlock. You need to know which phase the test reached.

### 41.1. Phase Tracing

```text
[A] transaction begin
[A] before SELECT
[A] after SELECT: quantity=10 version=1
[A] ready at barrier
[B] transaction begin
[B] after SELECT: quantity=10 version=1
[B] ready at barrier
[A] before UPDATE/commit
[B] before UPDATE/commit
[A] transaction committed
[B] optimistic conflict, rollback completed
[TEST] verified quantity=3 version=2
```

From this timeline, you can tell whether both read the same state, which side blocked, and which step threw.

### 41.2. Log Transaction/Resource Identity

Log worker labels, Java thread names, and DB transaction/session IDs when supported and permitted. Never use Java `Thread.currentThread().getId()` as proof that two SQL statements belong to two distinct DB transactions.

### 41.3. Controlled SQL and Parameter Logging

Log UPDATE SQL with version predicates and timing to separate optimistic zero-row updates from DB locks. Avoid logging PII, passwords, or tokens. In high-volume tests, throttle log volume so root causes stay visible.

### 41.4. Distinguishing Wait Causes

| Symptom | Wait Source | How to Verify |
|---|---|---|
| Worker waiting on barrier | Java synchronization | Thread dump / phase labels |
| Worker waiting for connection | JDBC pool | Pool pending/active metrics |
| SQL waiting on row lock | Database | DB session wait/lock views |
| Slow SQL scan | Database execution | EXPLAIN / statement stats |
| Transaction waiting to commit | Flush / deferred constraints / DB | Transaction logs / SQLState |
| Future timed out | Test coordinator | Worker phase / exception context |

### 41.5. PostgreSQL: Inspecting Active Sessions

On a **test database**:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blockers,
    query
FROM pg_stat_activity
WHERE datname = current_database();
```

`pg_blocking_pids` and these fields reveal DB blocking relationships, though visibility into query text/session details depends on DB role permissions. Never kill sessions recklessly, and never leak sensitive SQL text into public logs.

### 41.6. PostgreSQL: Viewing Locks

```sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name
FROM pg_locks
WHERE database = (
    SELECT oid
    FROM pg_database
    WHERE datname = current_database()
)
ORDER BY pid, granted, relation_name;
```

This view shows locks and sessions, though row-level lock waits do not always appear as intuitive `tuple` locks—they frequently wait on transaction ID locks. Combine `pg_blocking_pids`, query progress, and provider SQL.

### 41.7. MySQL / SQL Server / Oracle

Each database has its own catalog/session views and deadlock tracing. Do not run PostgreSQL catalog SQL verbatim on MySQL/InnoDB, SQL Server, or Oracle; even the same JPA mapping can exhibit different lock timings.

### 41.8. Preserve the Root Exception

When a worker throws a SQL exception, preserve the cause chain in `ExecutionException.getCause()` or the propagated exception. Do not catch and return `false` without details, or the test cannot tell an optimistic conflict apart from a network timeout.

### 41.9. Be Careful With Interactive Debuggers

A breakpoint in a thread holding a lock can cause the other worker to time out or deadlock, altering execution behavior. Prefer trace logs/phase markers and generously scaled timeouts during manual debugging on a test DB.

## 42. Designing Flake-Resistant Tests

Concurrency tests are inherently sensitive to scheduler and DB timing, yet can still be engineered to be **stable, diagnostic, and reproducible**.

### 42.1. Synchronize on Real Events

Never sleep a fixed time “waiting for transaction A.” Trigger latches immediately **after** event A actually completes: row loaded, lock acquired, or transaction committed.

### 42.2. Enforce Only the Minimum Schedule Needed

Testing lost updates? You only need both to read the base version before writes—not A strictly running before B. Testing lock blocking? You need A holding the lock before B attempts it.

### 42.3. Do Not Demand an Arbitrary Winner Order

When two concurrent actions are symmetric, assert:

```text
committedCount == 1
failedCount == 1
persistedInvariant holds
```

rather than hardcoding “A must win.”

### 42.4. Bound Every Wait With a Timeout

`CountDownLatch.await`, `CyclicBarrier.await`, `Future.get`, and connection/statement lock waits need appropriate bounded timeouts. Any unbounded wait risks hanging CI indefinitely.

### 42.5. Release Latches in the Coordinator's `finally`

If an assertion fails before `release.countDown()`, a worker holding a lock can get stuck. Put latch release and executor shutdown in cleanup regardless of pass/fail.

### 42.6. Do Not End the Test While Futures Are Still Writing to the DB

After a timeout, request cancellation/interruption, wait for worker cleanup, and close resources; JDBC cancellation is not always instantaneous. Where waiting safely isn't possible, isolated DB containers prevent cross-suite leakage.

### 42.7. Use a Consistent Test Database

In-memory H2 or SQLite can serialize writes differently from production PostgreSQL. Use a deployment-equivalent database for correctness tests covering locks, unique constraints, and isolation.

### 42.8. Do Not Abuse `SERIALIZABLE` Isolation Just to Make Tests Pass

If production runs `READ COMMITTED`, running tests only under `SERIALIZABLE` hides lost updates that deployment would experience. Configure tests to mirror production, or write explicit tests for isolation upgrades.

### 42.9. CI Load Is Not a Business Bug

Pool/CPU contention timeouts on CI can fail a test without indicating a database concurrency bug. Report timeout types clearly, track worker phases, tune reasonable timeouts and resources, and never fix flakiness by deleting correctness assertions.

### 42.10. Stress Tests Are Complementary

A stress test with 100 threads and 10,000 operations raises the odds of hitting rare races, yet random failures can be hard to reproduce without seeds, schedules, and logs. Use deterministic tests for known interleavings and stress tests for broader schedule coverage.

### 42.11. Ensure Assertions Read Committed State

Verify from a fresh EM or JDBC connection after completion. Reading from EM B while it caches stale state may report `quantity=10` when DB quantity is `3`.

### 42.12. Do Not Mask DB Races With Local JVM Locks

Putting `synchronized` on a service instance in tests can serialize requests and make races “pass,” yet production across multiple JVMs/pods does not share that lock. Use a DB-level concurrency protocol whenever invariants span a shared database.

## 43. A Reproducible Outcome Summary

Instead of 1,000 raw log lines, summarize outcomes clearly:

```yaml
scenario: optimistic_reservation
database: postgres-test
baseQuantity: 10
requested:
  workerA: 7
  workerB: 6
bothReadInitialState: true
attempts:
  workerA: committed
  workerB: optimistic_conflict
finalQuantity: 3
finalVersionIncremented: true
invariantPreserved: true
transactionResourcesClosed: true
```

This is an **illustrative format**, not a required project output file. You don't need to know which thread won every millisecond race; you need to know the verified behavior.

### 43.1. Classifying Test Statuses

| Status | Meaning |
|---|---|
| PASSED | Business invariant and expected conflict/success pattern held |
| FAILED_CORRECTNESS | Two commits produced an invalid state |
| FAILED_UNEXPECTED_EXCEPTION | SQL/transaction error outside expected contract |
| FAILED_TIMEOUT | Did not finish within bounded time; root cause unknown |
| FAILED_SETUP | Fixture invisible, schema/connection misconfigured |
| INCONCLUSIVE | Failed to achieve required concurrency interleaving |

Never turn `FAILED_TIMEOUT` into `PASSED` merely because a worker “seemed blocked”; gather concrete evidence.

### 43.2. Capturing Version and Row-Count Outcomes

In optimistic tests, record `baseVersion`, `committedVersion`, final quantity, and conflict category. In unique tests, record commit counts, DB row count, and constraint name. In pessimistic tests, record lock acquisition/release phases.

### 43.3. Test DB/Provider Version Metadata

Upgrading JDBC drivers, Hibernate, or DB versions can alter timing, exceptions, or locking strategies. Record version metadata in test reports to diagnose regressions rather than hardcoding fragile exception strings.

## 44. Common Pitfalls and How to Recognize Them

| Symptom | Wrong Conclusion | Root Cause to Check |
|---|---|---|
| Two EntityManagers read an object | “Definitely two independent transactions” | Transaction boundaries not set up |
| `emA.find` and `emA.find` return same object | “JPA caching bug” | Expected L1 identity map behavior |
| Thread B does not see fixture | “Isolation is too strong” | Fixture not committed in test thread |
| Test hangs at barrier | “DB deadlock” | One thread blocked before reaching barrier |
| Test hangs at `getConnection` | “`PESSIMISTIC_WRITE` blocked” | Connection pool starvation |
| `persist` throws no error | “INSERT committed” | SQL/constraints checked at flush/commit |
| `flush` succeeds | “Transaction succeeded” | Deferred checks/commit can still fail |
| Optimistic test fails with wrong type | “JPA lacks `@Version` support” | Provider wrapper or DB serialization conflict |
| Both writes succeed | “`@Version` is broken” | Transactions didn't read same version or hit different rows |
| Bulk UPDATE didn't bump version | “Safe default behavior” | Bulk DML bypasses version management |
| Holder releases yet waiter fails | “Lock didn't work” | Waiter timeout, aborted transaction, or pool issue |
| UNIQUE race passes locally | “Production is safe too” | Local auto-generated schema differs from prod migrations |
| Post-update query returns old value | “DB commit didn't stick” | L1/L2 cache or stale transaction snapshot |
| Concurrent child edits don't conflict | “Parent `@Version` protects everything” | Child writes didn't bump parent version |
| Hardcoded deadlock victim in test | “T2 always rolls back” | DB chooses victim nondeterministically |
| JUnit `@Transactional` auto-rolls back | “Worker commits also rolled back” | Independent worker transactions still committed |
| Wrong ThreadLocal actor/tenant | “Repository knows tenant automatically” | Security context didn't propagate or clean up |
| Stress test passes 1,000 times | “Zero races remain” | Other interleavings weren't hit |
| Unique violation yet 2 rows exist | “Constraint enforced” | Constraint missing on right scope/DB |
| Stock non-negative yet 2 orders charged | “Business transaction is safe” | Missing idempotency or transaction atomicity |

## 45. Recommended Concurrency Test Suite for a JPA Project

| ID | Scenario | Setup | Expected Invariant |
|---|---|---|---|
| C01 | Two independent EMs | Same PK/version | Two Java instances, two contexts |
| C02 | Optimistic conflict | Two reads at version N | One commits, stale write rolls back |
| C03 | Retry after optimistic | Stock 10; reserve 7 and 6 | Retry re-evaluates insufficient stock |
| C04 | Pessimistic wait | T1 locks row | T2 does not pass lock before release |
| C05 | Lock timeout | T1 holds lock long enough within bounds | T2 gets expected lock error |
| C06 | UNIQUE race | Two inserts same tenant/email | One row committed |
| C07 | Cross-tenant unique | Same SKU, different tenants | Both rows valid |
| C08 | Soft delete restore | Two archived with same SKU | Active count at most one |
| C09 | Read committed visibility | T2 commits between two reads | Matches DB snapshot contract |
| C10 | Write skew | Two rows guarding shared invariant | Invariant preserved via serializable/guard |
| C11 | Deadlock | Lock A→B and B→A | Victim rolls back, no partial write |
| C12 | Lock ordering | Both ops lock sorted IDs | No deadlock in scenario |
| C13 | Atomic decrement | Two quantities > stock combined | No oversell |
| C14 | Duplicate client request | Same request ID | One business reservation |
| C15 | Bulk update versioning | External writer and managed entity | Version protocol not bypassed |
| C16 | Collection edits | Two users add/remove children | No lost intended membership |
| C17 | Audit/outbox rollback | One transaction conflicts | No false success event |
| C18 | Test fixture isolation | Tests run in parallel | No cross-test interference |
| C19 | L2 cache invalidation | Writer commits, reader reloads | Cache policy respected |
| C20 | Pool pressure | 2 concurrent Tx | No fake deadlock from pool |

### 45.1. Prioritize by Risk

A small CRUD app does not need all 20 cases. Focus on high-impact invariants: money, inventory, permissions, bookings, unique number issuance, and order state transitions. One solid test on a unique constraint or stock reservation is worth more than many stress tests that fail to assert business invariants.

### 45.2. Test the Real API Path

Repository-level tests guard DB semantics. Service/API integration tests also verify transaction annotations, authorization, retries, idempotency, and error mapping. For concurrency bugs seen in production, prioritize reproducing that exact write path.

### 45.3. Test Deletion/Cascade Concurrency When Applicable

If one thread deletes a parent while another adds a child, examine FKs, `CascadeType.REMOVE`, `orphanRemoval`, and transaction outcomes. The invariant may be “no orphan child” or “cannot create child under deleted parent.” Test on a DB with real foreign keys.

## 46. Hands-On Exercises

### Exercise 1 — Two Persistence Contexts

Create two EntityManagers from the same `EntityManagerFactory` and use both to find the same `InventoryItem#100`. Assert the two Java objects are not the same reference yet share the same ID and version. Explain why two EMs are needed to simulate two clients.

### Exercise 2 — Committed Seed Fixture

Write a helper that creates an `InventoryItem` with `stock=10` in a separate transaction, commits, and closes the EM. Then open another EM to read it back. Try replacing `commit` with `flush` without committing; describe how visibility depends on isolation and the DB.

### Exercise 3 — Deterministic Optimistic Conflict

Have two EMs read version N before writes; A reserves 7 and commits; B reserves 6 from its stale snapshot. Assert B conflicts and final DB stock is 3. Do not hardcode initial version=0.

### Exercise 4 — Deliberate Test Without `@Version`

Temporarily remove version mapping in an isolated test setup and reproduce read-modify-write. Observe lost updates on your current DB/isolation and explain why outcomes may differ if the DB enforces serialization/retry.

### Exercise 5 — Barrier After Load

Use `CyclicBarrier(2)` to ensure both A and B load `stock=10` before reserving. Assert one commits and one hits an optimistic conflict; do not hardcode which worker wins.

### Exercise 6 — Eliminating `Thread.sleep`

Replace a test using `Thread.sleep(200)` to guess T2 has read with a `CountDownLatch` signaling `afterRead`. Add bounded timeouts and propagate exceptions.

### Exercise 7 — Avoiding False Positives

A worker catches any `RuntimeException` and returns `false`. Design a helper distinguishing `OptimisticLockException`/provider wrappers from `ConnectionException`/SQL errors. Return `false` only on the expected conflict.

### Exercise 8 — Verifying DB State With a New Context

After A commits, B still holds `stock=10` in its L1 cache. Compare `emB.find` against a third EM. If L2 cache is enabled, add direct JDBC verification or cache bypass to inspect the physical row.

### Exercise 9 — UNIQUE Race

Create `CustomerAccount` with `UNIQUE(tenant_id,email)`. Have two transactions both pre-check that the email does not exist, then both insert. Assert one commits, one fails with a duplicate-key violation, and the DB holds one row.

### Exercise 10 — Unique Missing From Production Schema

Leave `@UniqueConstraint` on the entity while deliberately omitting the DB constraint in an isolated test DB. Run the same-key insert test and observe why both can commit; explain the limits of the annotation.

### Exercise 11 — Case-Insensitive Email

Two concurrent requests create `User@Example.com` and `user@example.com`. Under case-insensitive business rules, pick a normalized column or DB expression unique index and test the exact semantics on your target DB.

### Exercise 12 — Pessimistic Write Lock

T1 locks an item with `PESSIMISTIC_WRITE`, and T2 on another thread tries to lock the same row. Design latches so T1 releases after T2 begins its lock attempt; verify T2 proceeds only per lock contract.

### Exercise 13 — Never Place a Barrier After a Blocking Call

Given T1 locking a row and waiting at a barrier while T2 tries to lock the row before the barrier, explain why the test hangs and rewrite the choreography safely.

### Exercise 14 — Lock Timeout

T1 holds a lock with bounded release. T2 uses `jakarta.persistence.lock.timeout` or an appropriate DB statement timeout. Identify the expected SQLState/provider exception category, roll back, and assert the row was not invalidly updated.

### Exercise 15 — Lock Release on Rollback

T1 locks a row and rolls back while T2 awaits the lock. Test that T2 proceeds after rollback and observes state per transaction semantics.

### Exercise 16 — Atomic Conditional UPDATE

Write a bulk JPQL update `quantity=quantity-:n` with `WHERE quantity>=:n` and tenant scope. Two requests for 7 and 6 on `stock=10` must not oversell; assert affected row counts / serialization retry semantics.

### Exercise 17 — Idempotent Reservation

Two concurrent requests carry the same `requestId` while stock suffices for two orders. Design a `reservations(request_id UNIQUE, item_id, amount)` table and transaction logic ensuring only one business reservation commits.

### Exercise 18 — `TransactionTemplate`

Write a Spring integration test where two executor workers invoke `TransactionTemplate` with `REQUIRES_NEW`, each creating an independent transaction and reading version N. Verify no raw EntityManager is shared.

### Exercise 19 — Spring Test `@Transactional` Rollback Trap

In an `@Transactional` test method, create a fixture and spawn a worker thread. Why might the worker not see the fixture? Fix it using a committed setup transaction and independent cleanup.

### Exercise 20 — Spring Self-Invocation

A bean calls `this.reserveInNewTransaction()` annotated with `@Transactional(REQUIRES_NEW)`. Write a test demonstrating when the transaction boundary applies or fails in proxy mode, then refactor to a proxied bean or `TransactionTemplate`.

### Exercise 21 — Connection Pool Capacity

Launch 2 workers with pool max size=1 and place a barrier after both queries finish. Explain why the test hangs before DB row locking even starts. Propose appropriate pool sizing and stage diagnostics.

### Exercise 22 — Phantom Reads

T1 counts `PENDING` orders, T2 inserts/commits a `PENDING` order, and T1 counts again in the same transaction. Run on the DB under `READ COMMITTED` and `REPEATABLE READ` and record actual behavior.

### Exercise 23 — Non-Repeatable Read and L1 Cache

T1 finds `inventory=10`; T2 commits `inventory=8`. What does T1's second `find` see? Try `refresh` or a direct JDBC query to contrast persistence context caching with isolation snapshots.

### Exercise 24 — Write Skew

Two doctors are on call; each transaction checks another is still on call and sets itself off. Write a test proving failure under permissive isolation, then switch to `SERIALIZABLE` or guard-row locking to preserve the invariant.

### Exercise 25 — Deadlock A/B

T1 locks row A then B; T2 locks B then A. Synchronize after the first locks; assert deadlock victim/rollback and resource cleanup without depending on which thread survives.

### Exercise 26 — Lock Ordering

Write a helper locking two inventory IDs in ascending order. Run concurrent transfers A→B and B→A; compare deadlock risk against locking in input order.

### Exercise 27 — Bulk UPDATE Bypassing Version

T1 loads `InventoryItem` `version=3`. T2 bulk-UPDATEs quantity without bumping version and commits. T1 UPDATEs with `version=3`. Write a regression test for the lost overwrite and fix the bulk query with an explicit numeric version increment.

### Exercise 28 — Force Increment on Parent

Two transactions concurrently modify different `OrderItem`s under the same `PurchaseOrder`. Use `OPTIMISTIC_FORCE_INCREMENT` or a shared version protocol; assert both cannot write on top of a stale aggregate version.

### Exercise 29 — Concurrent Role Membership

T1/T2 load the same `User.roles`; T1 adds `SUPPORT`, T2 adds `AUDITOR`. Define the desired invariant, parent version/locking strategy, and reload the join table after commits.

### Exercise 30 — Soft-Delete Restore Race

Create two archived product rows sharing tenant/SKU. Concurrently restore both under a PostgreSQL partial unique index. Assert only one active row exists after transactions finish.

### Exercise 31 — Cross-Tenant Business Key

Run two pairs of concurrent inserts: same tenant/SKU and different tenants/same SKU. Assert strictly one commit and two commits, respectively, under `UNIQUE(tenant_id,sku)`.

### Exercise 32 — Retry With Business Invariants

Stock=10; requests reserve 7 and 6. When B hits an optimistic conflict, retry B in a new transaction. Assert B reads `stock=3` and rejects for insufficient stock rather than writing `stock=4` from stale state.

### Exercise 33 — Outbox Rollback

A service reserves stock, creates an Order, and writes an outbox event in the same transaction; worker B conflicts. Assert neither B's order nor success event exists, even though objects were instantiated in Java before commit.

### Exercise 34 — Repeat-Run Diagnostics

Run a deterministic concurrency test repeatedly in an isolated CI test environment; log worker phases, DB/provider versions, transaction outcomes, and final row counts. If a run fails, classify correctness vs. timeout/infra.

### Exercise 35 — Complete Order Protection Scenario

Simulate this schema:

```text
InventoryItem(tenant, sku, quantity, version)
SalesOrder(id, tenant, requestId, status)
Reservation(orderId, itemId, quantity)
OutboxEvent(requestId, type, payload)
```

Design concurrency tests for: two requests competing for stock, duplicate `requestId`, cross-tenant identity, optimistic retry, transaction rollback, outbox exact-once logical effect, and DB constraints. Specify assertions checked post-commit with an independent connection/EntityManager.

## 47. Self-Check Questions

**1. Why are multiple EntityManagers required to test concurrent updates?**

Because each EntityManager has its own persistence context and identity map. Multiple contexts simulate independent clients/units of work reading and mutating separately.

**2. Is EntityManager thread-safe?**

No. Never share one raw EntityManager concurrently across threads.

**3. Can EntityManagerFactory be shared?**

Yes. One EntityManagerFactory can normally create multiple EMs and be shared across the application.

**4. Do two EntityManagers automatically guarantee two independent transactions?**

Not strictly. You must establish clear transaction boundaries, especially when Spring/JTA proxies or transaction context binding are involved.

**5. What does calling `find` twice with the same PK on the same EM normally return?**

The same managed entity instance in that persistence context while the entity remains managed.

**6. Do two EMs looking up the same PK return the same Java object?**

Usually not; each context manages its own instance, even though both represent the same database row.

**7. Does a unit test of `reserve` prove oversell protection?**

No. It lacks concurrent transactions and SQL locking.

**8. Is a single-transaction integration test enough to prevent lost updates?**

No. It does not produce a stale snapshot from a second transaction.

**9. How does `@Version` help when two transactions edit the same row?**

The provider checks version to detect updates based on stale state, rejecting one writer under optimistic locking semantics.

**10. Does an optimistic conflict necessarily occur when calling setters?**

No. It is normally detected when SQL UPDATE executes at flush/commit or the corresponding provider checkpoint.

**11. What must be asserted after an optimistic conflict?**

Expected conflict category, transaction rollback, and final DB state reflecting only the winning change.

**12. Why not hardcode initial version as always 0?**

Provider/version generation can vary. Compare base versions between the two EMs and expected increments according to actual behavior.

**13. Does `flush()` mean the transaction has committed?**

No. It synchronizes SQL inside the transaction, whereas commit can still fail.

**14. Does `persist()` returning mean the INSERT committed?**

No. SQL may run later and the transaction may roll back.

**15. Why should verification use a fresh EM?**

To avoid stale state from the earlier EM's L1 cache and inspect data after transaction completion.

**16. Can a fresh EM still be affected by L2 cache?**

Yes, if the provider enables L2 cache; you may need bypass/eviction or direct JDBC for DB-level verification.

**17. When are two EMs on one thread sufficient?**

When deterministic interleaving suffices: A reads, B reads, A commits, B commits.

**18. When are two worker threads needed?**

When testing blocking locks, simultaneous operations, deadlocks, lock timeouts, or concurrent DB execution overlap.

**19. Why not use `Thread.sleep` for synchronization?**

Sleep does not prove a SQL event occurred and depends on OS scheduling and CI load.

**20. What is `CountDownLatch` used for?**

Signaling that a phase completed or holding workers until the coordinator lets them proceed.

**21. How is `CyclicBarrier` useful?**

It holds multiple workers at the same phase until all participants arrive, then releases them together into the next stage.

**22. Why does a barrier after a blocking lock easily hang?**

One worker holds the lock and waits at the barrier while the other blocks before reaching the barrier.

**23. Does a `Future.get(timeout)` timeout prove a DB lock timeout?**

No. It only proves the worker hasn't finished yet; the cause could be pool starvation, a barrier, or scheduling.

**24. Why must every await have a timeout?**

To prevent tests from hanging forever if a worker fails or a lock never releases.

**25. In competing optimistic writes A/B, must A always win?**

No; assert the invariant outcome: one winner, one conflict, and correct DB state.

**26. Does `@Version` prevent duplicate email inserts?**

No. Unique business keys require a DB UNIQUE constraint, even when pre-checks exist.

**27. What can happen when two `existsByEmail` pre-checks both return false?**

Both attempt to insert; the DB UNIQUE constraint must reject one commit if the key is truly unique.

**28. Does an `@UniqueConstraint` annotation guarantee production DB enforcement?**

No. The constraint must exist in the physical schema via migrations/DDL.

**29. When can a UNIQUE failure happen?**

At INSERT/flush or at commit (especially with deferred constraints), depending on DB and provider.

**30. Beyond the exception, what should a duplicate race test verify?**

Strictly one committed row for the business key and no partial side effects from the losing transaction.

**31. What does `PESSIMISTIC_WRITE` mean?**

Requests a pessimistic write lock on the entity per DB/provider semantics, typically causing competing transactions to wait or fail.

**32. Does a pessimistic lock automatically lock all children of an entity?**

Not by default; scope depends on mapping, provider, DB, and chosen locking protocol.

**33. Is the JPA lock timeout hint always enforced accurately by every DB?**

No. Support and granularity depend on provider, dialect, and database.

**34. Is `LockTimeoutException` identical to `PessimisticLockException`?**

Not strictly; they represent different lock failure categories and rollback semantics under the JPA contract.

**35. Is optimistic or pessimistic locking always better?**

There is no universal answer. Choose based on contention, throughput, latency, retry policy, and invariants.

**36. Can overselling be prevented with an atomic conditional UPDATE?**

Yes, under appropriate DB/isolation semantics, when the UPDATE includes `WHERE available >= requested`, checks affected rows, and commits cleanly.

**37. Does `executeUpdate() == 1` mean the order committed?**

No. Other DB writes or transaction commit itself can still fail.

**38. Why must an optimistic retry reload state?**

Prior state changed; business preconditions may no longer hold.

**39. Is retrying by immediately merging a stale detached entity safe?**

No, unless version, business invariants, and graph state are revalidated.

**40. What does `READ COMMITTED` normally protect against?**

Reading uncommitted data; non-repeatable observations can still occur depending on the DB.

**41. Does `REPEATABLE READ` eliminate all write skew?**

Not on all DBs; snapshot isolation can still allow write skew.

**42. Does `SERIALIZABLE` guarantee all concurrent transactions commit?**

No. The DB may abort a transaction for a serialization conflict, requiring the application to retry properly.

**43. How does write skew differ from lost update?**

Two transactions edit different rows yet collectively violate a multi-row invariant; neither writer directly overwrites the other's row.

**44. Does `@Version` on each doctor row protect “at least one doctor on call”?**

Not by default, because T1 and T2 modify different doctor rows.

**45. When does a deadlock occur?**

When a lock-wait cycle forms—e.g., T1 holds A waiting for B while T2 holds B waiting for A.

**46. Does the database always pick T2 as the deadlock victim?**

No. Victim selection varies by DB and timing.

**47. How do you reduce deadlocks?**

Acquire resource locks in a consistent order, keep transactions short, and retry properly classified failures.

**48. What trouble can `@Transactional` on a Spring test class cause in concurrency tests?**

Uncommitted fixtures remain invisible to worker transactions, and test rollback will not automatically undo worker commits.

**49. Does Spring transaction context propagate automatically across a raw `ExecutorService`?**

Not in standard thread-bound setups; each worker needs its own transaction boundary.

**50. How can Spring self-invocation break `REQUIRES_NEW`?**

Calling `this.method()` bypasses the proxy so transaction advice does not run.

**51. What is `TransactionTemplate` used for?**

Programmatically defining transaction boundaries, including launching `REQUIRES_NEW` inside workers.

**52. Why can `pool size = 1` hang a two-worker test?**

T1 holds the connection waiting for T2, while T2 cannot obtain a connection to reach the barrier.

**53. Why avoid sharing a raw EntityManager across threads?**

It is not thread-safe, causing races in the persistence context/identity map and lifecycle state.

**54. Why clear ThreadLocal security contexts after a worker finishes?**

Thread pools reuse threads; a previous task's actor/tenant can leak into the next task.

**55. Does bulk JPQL UPDATE automatically increment `@Version` like entity updates?**

Not by default; the application must implement explicit version/row-count handling.

**56. Can bulk JPQL UPDATE make managed entities stale?**

Yes. The persistence context does not automatically synchronize with bulk DML.

**57. What is `OPTIMISTIC_FORCE_INCREMENT` for?**

Requesting a version increment as an optimistic concurrency guard, useful for protecting aggregates changed outside scalar parent fields.

**58. Does parent `@Version` automatically protect native child updates?**

No. All writers must follow the shared version/locking protocol.

**59. What may soft-delete active uniqueness require?**

A partial unique index or DB-specific design restricting uniqueness to active rows, especially given NULL semantics.

**60. How do you prevent false positives in tests?**

Classify expected failures, confirm the actual read/write schedule, verify committed DB state, and distinguish DB locks from barrier/pool timeouts.

**61. When a concurrent request fails, should you check the outbox?**

Yes, if the operation emits events; never let a success event from a rolled-back transaction leak out.

**62. Why doesn't a stress test passing many times prove zero races exist?**

It only exercises a subset of scheduler/DB timings; other failing interleavings may remain unhit.

**63. Why run tests on a production-equivalent RDBMS?**

Locking, isolation, SQLState, unique/deferrable constraints, and driver behavior vary across DBs.

**64. Should a single JVM `synchronized` lock guard stock across multiple application instances?**

No; JVM locks are not shared across JVMs/pods. Use DB/distributed coordination as designed.

**65. What is the single most important takeaway when testing JPA concurrency?**

**Use independent persistence contexts and transactions, control interleaving, classify conflicts accurately, and verify business invariants against committed data.**

## 48. Pre-CI Concurrency Test Checklist

### 48.1. Environment

1. Use an RDBMS and JDBC/provider stack sufficiently close to production.
2. Build schema via a migration chain matching production.
3. Physical constraints, indexes, and version columns truly exist.
4. DataSource/pool size is large enough for concurrent active transactions.
5. Isolation/locking settings are verified on real connections.
6. Never use production databases or shared user data for race experiments.
7. Each test uses isolated fixtures and non-interfering cleanup.
8. Fixture data is committed before workers start.
9. Account for whether L2 cache/query cache is enabled or bypassed.
10. Restrict JUnit parallel execution if tests share schemas or connection pools.

### 48.2. Persistence Context and Transaction Boundaries

11. Each worker uses its own raw EntityManager or a Spring transaction-bound EntityManager proxy.
12. Never share raw EntityManagers or managed entities across worker threads.
13. Each worker runs in a genuinely independent DB transaction.
14. Spring `@Transactional`/`REQUIRES_NEW` are invoked through proxies or `TransactionTemplate`.
15. Prevent uncommitted test-managed transactions from hiding fixtures.
16. Structure begin, commit/rollback, and close inside `try/finally`.
17. Workers report `committed` only after transaction commit succeeds.
18. Persistence exceptions are classified; never catch-all and assume success.
19. Failed transactions are never reused for retries.
20. Retries start a fresh context/transaction and re-evaluate business rules.

### 48.3. Concurrency Coordination

21. Required interleaving is explicitly defined (both reads before writes, lock holder before waiter, etc.).
22. `CountDownLatch`/`CyclicBarrier` sit **after completed events or before blocking operations** as appropriate.
23. Never use `Thread.sleep` as proof of test timing.
24. Every latch/barrier/future wait uses bounded timeouts.
25. Coordinator releases latches in `finally` if assertions fail.
26. Worker exceptions and timeouts propagate back to the test thread.
27. Do not assume thread A always wins unless business rules require it.
28. Never place a barrier where a transaction cannot reach it due to DB locks.
29. Connection-pool starvation is separated from row lock waits.
30. Cleanup runs only after worker transactions have stopped/closed.

### 48.4. Correctness Assertions

31. Assert both transactions read the same base state when required.
32. Optimistic conflicts are verified by exact exception category/cause.
33. Unique conflicts are verified by constraint/SQLState where relevant.
34. Do not assert exceptions alone; reload DB state in a fresh context/connection.
35. Stock stays non-negative and no oversold business actions commit.
36. Duplicate-key scenarios leave strictly one row committed.
37. Cross-tenant business keys are not overly constrained if tenant-local uniqueness is required.
38. Failed transactions leave no partial rows, orders, or outbox events.
39. Lock timeouts/deadlocks are not confused with future/barrier/pool timeouts.
40. Retries do not turn one client request into multiple business actions.
41. Bulk SQL writers honor version and tenant predicates when required.
42. Parent/child collection invariants are checked after concurrent edits.
43. Multi-row write-skew invariants are tested under realistic isolation.
44. Cache invalidation is tested explicitly if L2 cache is active in production.

### 48.5. Operations and Diagnostics

45. Log worker phases, transaction outcomes, version IDs, and DB/provider versions.
46. Timeouts are bounded yet generous enough for shared CI.
47. SQL/DB diagnostic logs redact sensitive data.
48. Distinguish `FAILED_SETUP`, `FAILED_TIMEOUT`, and `FAILED_CORRECTNESS`.
49. For randomized stress tests, log seeds for reproducibility.
50. Critical concurrency tests run periodically on production-like environments.

## 49. Summary

**Concurrency testing with multiple independent EntityManagers** turns timing-sensitive bugs from “occasionally happens in production” into observable, verifiable scenarios.

Key points:

1. **`EntityManagerFactory` can be shared; `EntityManager` is not thread-safe.** Give each concurrent worker its own persistence context; never pass the same raw EM to two threads.
2. **Two EMs and two transactions are separate conditions.** Understand resource-local vs. Spring/JTA binding and confirm each worker owns a truly independent transaction.
3. **Prefer deterministic interleaving before stress tests.** To test optimistic conflicts, let both EMs read the same version and commit sequentially or gate writes with a barrier.
4. **`@Version` prevents stale writes on versioned entities.** A writer must conflict when updating a version already modified elsewhere; after conflict, roll back and reload before retrying.
5. **`persist`/`flush` do not prove commit.** Business success is confirmed only after transaction completion; SQL/constraint conflicts can appear late.
6. **UNIQUE is the database's responsibility.** Two pre-checks can both return false; only a physical DB constraint blocks duplicate business keys across concurrent transactions.
7. **Pessimistic locking needs tailored choreography.** While one thread holds a lock, another may wait or time out; never put a barrier behind a DB-blocked operation.
8. **Isolation levels differ by RDBMS.** Test `READ COMMITTED`/`REPEATABLE READ`/`SERIALIZABLE` on your target DB and understand non-repeatable reads, phantoms, and write skew.
9. **`@Version` does not protect all multi-row invariants.** Write skew may require serializable transactions, guard-row locking, or schema redesign.
10. **Bulk DML/native SQL can bypass versioning and callbacks.** Use atomic scoped predicates, row-count checks, and explicit version management where appropriate.
11. **Spring test transactions easily hide or create misleading failures.** Handle `@Transactional` test rollback, thread-bound transactions, `REQUIRES_NEW` self-invocation, and uncommitted fixtures explicitly.
12. **Connection pools, Java barriers, and database locks are three distinct wait sources.** Timeouts alone do not prove DB deadlocks; inspect phase traces and diagnostics.
13. **Verify committed state from an independent context.** L1/L2 caches can mask fresh DB writes; direct JDBC confirms physical rows when needed.
14. **Business invariants matter more than exception counts.** Test inventory, orders, unique keys, audit/outbox writes, retries, and tenant scoping end-to-end against real service behavior.
15. **Never rely on sleep or random races as pass criteria.** Use bounded latches/barriers, typed error checks, deterministic schedules, resource cleanup, and representative DB fixtures.

### 49.1. Reference Diagram

```text
             Business invariant
                     |
                     v
           Seed committed fixture
                     |
            +--------+--------+
            |                 |
            v                 v
      EntityManager A    EntityManager B
      Transaction A      Transaction B
            |                 |
      Read base state    Read base state
            |                 |
            +----- BARRIER ---+
            |                 |
         Modify             Modify
            |                 |
           Commit / Flush / Lock
            |                 |
            +--------+--------+
                     |
              classify outcome
                     |
         +-----------+------------+
         |                        |
       winner                  loser
      committed           conflict/rollback
         |                        |
         +-----------+------------+
                     |
          Fresh EntityManager/JDBC
                     |
                     v
          Verify committed invariant
```

### 49.2. Three Questions to Self-Review Your Test Design

**Question 1 — Are there truly two independent transactions?** If not, the test is not simulating concurrent requests.

**Question 2 — Is the necessary interleaving actually forced?** If not, passing might just mean the two workers happened to run sequentially rather than proving proper locking.

**Question 3 — Does the test prove the post-commit database still holds the business invariant?** Looking solely at exceptions or Java objects in an old context is not enough.

> **Rule of thumb:** *JPA concurrency testing isn't about “running two threads really fast.” It is about placing two persistence contexts into true contention, controlling decision points, and observing committed outcomes on a real database.*
