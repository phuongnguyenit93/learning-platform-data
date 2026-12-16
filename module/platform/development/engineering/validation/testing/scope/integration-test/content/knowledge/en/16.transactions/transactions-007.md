# Optimistic Locking, Pessimistic Locking, and Update Conflicts

> **Chapter:** Transactions  
> **Module scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson combines JUnit Jupiter, Spring TestContext, PostgreSQL Testcontainers, fixtures, transactions, and data isolation to create a test suite stable in CI.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe **lost updates**, conflicts when two transactions update the same resource concurrently, and the difference between data correctness and a request returning HTTP success.
2. Explain **optimistic locking** via `@Version` or compare-and-set conditions; recognize conflict detection at `flush`/`commit`, rollback behavior, and translating failures into business outcomes.
3. Explain **pessimistic locking** via `PESSIMISTIC_WRITE`/`SELECT ... FOR UPDATE`; recognize lock wait times, deadlocks, and lock timeouts.
4. Choose among version checks, row locks, conditional SQL update statements, and isolation levels based on the invariant being protected.
5. Design integration tests with **two real concurrent transactions** on PostgreSQL via Testcontainers, using barriers and post-commit assertions rather than mocks or `Thread.sleep` to guess at race conditions.
6. Combine transactions, fixtures, idempotency, outboxes, and retries to keep data consistent under parallel CI execution.

## 2. Problem: Two Requests Competing for the Last Item

Suppose the `inventory` table has SKU `BOOK-123` with `available = 1`. Two customers A and B simultaneously submit orders for one book. Initial logic:

~~~text
1. Read inventory.available.
2. If available >= 1, compute available - 1.
3. Write new inventory.available.
4. Create order and write OrderCreated to outbox.
5. Commit transaction.
~~~

If both transactions read `1`, both conclude there is enough stock. With read–modify–write lacking conflict guards, both write `available = 0` and both create orders. The database still ends up with `available = 0`, yet **two orders sold two items in total when only one existed**.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Inventory DB
    participant B as Transaction B
    A->>DB: SELECT available = 1
    B->>DB: SELECT available = 1
    A->>DB: UPDATE available = 0
    A->>DB: INSERT order A
    B->>DB: UPDATE available = 0
    B->>DB: INSERT order B
    Note over DB: 2 orders succeed, stock = 0: invariant violated
~~~

This bug is a form of **lost update**: a write based on stale state erases the effect of a competing update. PostgreSQL still locks the row during each individual `UPDATE`, yet if the statement writes a value precomputed from a stale read, waiting for the lock at write time **does not protect application-side read–compute–write logic**.

### 2.1. Invariants Matter More Than HTTP Status Codes

With `initialStock = 1` and two distinct requests, the test must verify:

- Total quantity reserved across **successfully committed** orders never exceeds `1`.
- Final stock is non-negative.
- Sum of successful order quantities plus final stock equals initial stock, assuming no other stock adjustments occur in the scenario.
- Failed requests leave behind no bogus orders or outbox events.
- If the service uses an idempotency key, retrying the same operation never creates an extra order or decrements stock a second time.

Asserting only that two requests returned `200`/`201` or only that `available == 0` **is insufficient** to prove correctness.

## 3. Terminology and Transaction Boundaries

| Term | Practical meaning | What to verify |
|---|---|---|
| Transaction | Group of operations sharing commit/rollback in the database | Which rows commit together |
| Lost update | A write based on stale data overwrites a competing update | Outcomes and final invariants of both transactions |
| Optimistic locking | Allows concurrent reads/processing, then **detects** version changes at write time | One transaction fails or retries per policy |
| Pessimistic locking | Holds a database lock so other transactions wait or fail on contention | Two transactions cannot enter the protected region improperly |
| Isolation level | Visibility rules for changes across transactions | Snapshots, row locks, and serialization failure possibilities |
| Lock timeout | Bound on lock wait time | Error reported/mapped cleanly instead of hanging indefinitely |
| Deadlock | Transactions wait on each other's locks in a cycle | Database aborts one transaction; app handles the error |
| Commit conflict | Error that may surface only at flush/commit after business code ran | Catch errors **outside** the transaction boundary when appropriate |

**Transaction limits:** `@Transactional` with PostgreSQL does not automatically roll back an HTTP call, a Kafka message, or a transaction in another Payment Service. This lesson focuses on database data conflicts; when outboxes or messaging are involved, tests must define separate observation milestones.

## 4. Three Ways to Guard Concurrent Updates

| Technique | Core idea | Best suited when | Primary trade-off |
|---|---|---|---|
| **Optimistic locking** | Read concurrently; require unchanged version on write | Conflicts are rare, reads dominate, transactions are short | Contention causes transactions to retry or fail |
| **Pessimistic locking** | Lock row before checking and modifying | Contention is frequent or operations must guard a specific slice of data | Lock waits, deadlocks, reduced concurrency if locks are held long |
| **Atomic conditional UPDATE** | Combine check and update in one SQL `WHERE` statement | Simple single-row invariants such as decrementing stock | Requires SQL/row-count design; hard to express cross-aggregate conditions |

No single technique is always best. Real systems often combine **unique constraints** for idempotency, **row locking** for hot inventory rows, and **versioning** for other aggregates. Integration tests must verify **behavior occurring in the real database**, not merely check whether a service called a method named `lock`.

## 5. Optimistic Locking with JPA `@Version`

### 5.1. Mechanism

Suppose an `Inventory` entity has `available` and `version`. Initial read:

~~~text
sku = BOOK-123
available = 1
version = 7
~~~

Both transactions A and B observe version `7`. When flushing a versioned change, the provider conceptually emits SQL like:

~~~sql
update inventory
set available = 0, version = 8
where sku = 'BOOK-123' and version = 7;
~~~

The transaction that writes first updates the row from version `7` to `8`. The other transaction tries to update matching `version = 7` and gets `0` affected rows; the ORM detects an **optimistic lock conflict** instead of silently overwriting. This SQL **illustrates the principle**, not a guarantee of byte-for-byte identical SQL across every Hibernate/JPA version.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: Read (available=1, version=7)
    B->>DB: Read (available=1, version=7)
    A->>DB: UPDATE ... WHERE version=7
    DB-->>A: 1 row updated; version=8
    A->>DB: COMMIT
    B->>DB: UPDATE ... WHERE version=7
    DB-->>B: 0 rows updated
    Note over B: Optimistic locking failure, rollback
~~~

### 5.2. Illustrative Entity and Repository

Assume a migration creates the table:

~~~sql
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0),
    version bigint not null default 0
);
~~~

Java entity with Spring Boot 3.x and Jakarta Persistence:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory")
public class Inventory {
    @Id
    private String sku;

    private int available;

    @Version
    private Long version;

    protected Inventory() {} // For JPA

    public String getSku() { return sku; }
    public int getAvailable() { return available; }
    public Long getVersion() { return version; }

    public void reserveOne() {
        if (available < 1) {
            throw new IllegalStateException("INSUFFICIENT_STOCK");
        }
        available--;
    }
}
~~~

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository
        extends JpaRepository<Inventory, String> {}
~~~

Versions are managed by the JPA provider when entities are updated through version-aware mechanisms. Never increment `version` manually in the entity, and never let clients submit arbitrary version numbers to overwrite persisted state. Bulk JPQL/SQL updates or raw JDBC **can bypass** `@Version` unless the statement explicitly checks and increments `version`.

### 5.3. How Should Transactions Handle Conflicts?

A service can read inventory, reserve stock, create an order, and write an outbox record in **the same transaction**:

~~~java
@Service
public class ReservationWorker {
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public ReservationWorker(
            InventoryRepository inventory,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void reserveOnce(String sku, String requestKey) {
        Inventory stock = inventory.findById(sku).orElseThrow();
        stock.reserveOne();

        // These repositories represent hypothetical application APIs.
        var order = orders.insertPending(requestKey, sku, 1);
        outbox.insertOrderCreated(order.id(), requestKey);
        // Hibernate will flush; optimistic conflicts can appear
        // at flush or when the transaction commits.
    }
}
~~~

This is a **logic sketch**: `OrderRepository`/`OutboxRepository` and `insertPending`/`insertOrderCreated` are not default Spring Data APIs; substitute your application's actual entities/repositories. What matters is that **stock, order, and outbox share the same transaction**; on a version conflict, the losing transaction must roll back both its order and its outbox row.

Depending on Hibernate/JPA and Spring exception translation, you may encounter `OptimisticLockException`, `OptimisticLockingFailureException`, or subclasses such as `ObjectOptimisticLockingFailureException`. The error can appear at `flush` or **when the proxy completes transaction commit**, not necessarily at the `stock.reserveOne()` line.

**Do not** catch optimistic conflicts inside the `@Transactional` method itself and return "success" without rolling back: the transaction may already be marked rollback-only or the exception may throw at commit outside the method body. When retries or HTTP `409` mapping are needed, place handling at a **boundary outside the transaction**, ensuring each retry starts a **fresh transaction** and re-reads data and versions.

### 5.4. Optimistic Locking Does Not Replace All Constraints

`@Version` protects updates that actually modify **the versioned row**. By default it does not:

- Prevent two requests from inserting duplicate business keys without a unique constraint.
- Protect a multi-row invariant when competing transactions do not update a shared versioned row.
- Solve **write skew** automatically when two transactions update different rows under a shared aggregate rule.
- Prevent duplicate Kafka events if retries lack outboxes/idempotency.

For instance, "each shift must have at least one on-call doctor" can suffer write skew if two transactions read the count and update different rows. Choose locks on a shared resource, suitable constraints, or isolation like `SERIALIZABLE` with a retry policy. Row-level versions alone **do not suffice** for every cross-row invariant.

## 6. Pessimistic Locking: Acquiring Locks Before Deciding

### 6.1. `SELECT ... FOR UPDATE`

In PostgreSQL, a transaction can lock a row:

~~~sql
begin;
select available
from inventory
where sku = 'BOOK-123'
for update;

-- After holding the row lock, check and update.
update inventory
set available = available - 1
where sku = 'BOOK-123';
commit;
~~~

In **another transaction**, a `SELECT ... FOR UPDATE` targeting the same row typically **waits** for the first transaction to release the lock (via commit or rollback), unless non-waiting or timeout options are used. Afterward, the second transaction reads/re-evaluates the value under PostgreSQL's isolation behavior; under `READ COMMITTED`, it must not assume stock is still `1`.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: BEGIN; SELECT ... FOR UPDATE
    DB-->>A: Row locked, available=1
    B->>DB: BEGIN; SELECT ... FOR UPDATE
    Note over B: Waits for A to release lock
    A->>DB: UPDATE available=0; COMMIT
    DB-->>B: Lock released
    DB-->>B: Reads updated state available=0
    Note over B: Rejects order, does not decrement further
~~~

**Critical invariant:** reading, checking, and updating must occur **inside the same transaction holding the lock**. If the locking method exits before the caller checks and updates in another transaction, the lock is already released and no longer guards the business decision.

### 6.2. JPA Repository with `PESSIMISTIC_WRITE`

~~~java
import jakarta.persistence.LockModeType;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface InventoryRepository
        extends JpaRepository<Inventory, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.sku = :sku")
    Optional<Inventory> findBySkuForUpdate(@Param("sku") String sku);
}
~~~

~~~java
@Service
public class PessimisticReservationService {
    private final InventoryRepository inventory;

    public PessimisticReservationService(InventoryRepository inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void reserveOne(String sku) {
        Inventory stock = inventory.findBySkuForUpdate(sku)
                .orElseThrow();
        stock.reserveOne();
        // JPA dirty checking updates on flush/commit.
        // In a real app, order/outbox must be written in the same transaction.
    }
}
~~~

`@Lock` requires the provider and database to enforce real row locking; generated SQL depends on dialect. Pessimistic lock queries must run inside a suitable transaction. Spring-managed beans must be invoked via proxy if `@Transactional` relies on Spring AOP; calling with `new` or self-invocation bypasses advice.

### 6.3. Drawbacks and Ways to Bound Lock Waits

- **Long lock holds:** holding a row lock while waiting on an HTTP payment gateway blocks other transactions, raising latency and risking connection pool exhaustion.
- **Deadlocks:** A holds row X and wants Y while B holds Y and wants X; PostgreSQL detects the deadlock and aborts one transaction.
- **Lock timeouts:** requests should not wait forever when SLAs forbid it.
- **Overly broad locks:** queries/transactions touching many rows, missing indexes, or staying open too long degrade throughput.

PostgreSQL supports variants:

~~~sql
-- Fail immediately if the row lock cannot be acquired.
select * from inventory where sku = :sku for update nowait;

-- Skip already-locked rows: useful for some work queues,
-- NOT a direct replacement for competing on the last SKU.
select * from jobs where status = 'READY'
order by id for update skip locked;

-- Example bounding lock wait time in the current transaction.
begin;
set local lock_timeout = '2s';
select * from inventory where sku = :sku for update;
commit;
~~~

`NOWAIT`/`SKIP LOCKED` are not general "anti-overselling fixes." `SKIP LOCKED` skips locked rows temporarily; it works well for certain worker queues, yet when ordering one specific SKU, skipping a locked row does not mean the item is out of stock. Timeout values shown here are illustrative, not universal SLA recommendations.

### 6.4. Lock Ordering to Reduce Deadlocks

When an order reserves multiple SKUs, two transactions can acquire locks in opposite orders:

~~~text
A: lock SKU-1 → wait for SKU-2
B: lock SKU-2 → wait for SKU-1
~~~

Reduce risk by sorting lock targets in a **canonical order**, such as ascending SKU/ID, and ensuring every relevant code path uses the same order. This reduces deadlock frequency without proving deadlocks are impossible; applications must still handle errors and retry whole transactions per policy when appropriate.

## 7. Another Option: Conditional Atomic SQL Updates

For the simple invariant "decrement `qty` only if enough stock exists," one SQL statement can merge the conditional check and the write:

~~~sql
update inventory
set available = available - :qty
where sku = :sku
  and available >= :qty;
~~~

In PostgreSQL `READ COMMITTED`, concurrent updates to the same row are serialized by a row lock; the waiting statement re-evaluates the `WHERE` predicate against the updated row version before deciding whether to apply. If two requests compete for the last unit, **only one update can succeed with 1 affected row**; the other returns `0` affected rows once state has changed.

~~~java
int changed = jdbc.update(
    "update inventory set available = available - ? " +
    "where sku = ? and available >= ?",
    quantity, sku, quantity);

if (changed != 1) {
    throw new InsufficientStockException(sku);
}
// Order/outbox creation must belong to the same transaction.
~~~

This avoids an application-level read–compute–write cycle for single-row invariants. Still, understand the trade-offs:

1. **Row count = 0** can mean either the SKU does not exist or stock is insufficient; if the API distinguishes `404` from `409`, design appropriate follow-up queries or contract logic.
2. If the application also uses a JPA `@Version` entity, raw SQL updates can **bypass version increments**. Keep updates consistent—for instance by incrementing version in SQL or avoiding uncontrolled mixing of write paths.
3. A successful update followed by a failed order insert must roll back together in the same transaction; you cannot run separate autocommit statements and claim atomicity.
4. For invariants spanning multiple rows, a single update may not suffice; use constraints, broader locks, or appropriate isolation.

### Comparison Table for Concrete Requirements

| Criterion | `@Version` | `PESSIMISTIC_WRITE` | Conditional `UPDATE` |
|---|---|---|---|
| When conflict is checked | At flush/commit on stale version | When acquiring/holding lock and reading state | Immediately on update via affected row count |
| Concurrent reads allowed? | Yes | Calls locking the same row wait or fail per policy | No prior read needed for simple invariants |
| Retries | May re-read version and run a new transaction | May retry after deadlock/timeout | May retry carefully on transient errors |
| Best fit | Versioned aggregates with rare conflicts | Hot rows, multi-step read–decide–write flows | Single-row stock/quota decrements |
| Risks | High conflicts under heavy contention | Waits, deadlocks, lock timeouts | Bypasses ORM/version logic; hard for multi-row rules |

## 8. Isolation Levels Do Not Replace Invariant Design

PostgreSQL defaults to `READ COMMITTED` isolation. Isolation does not automatically supply optimistic/pessimistic locking semantics for all application logic.

| PostgreSQL isolation | Notable behavior | What tests must watch for |
|---|---|---|
| `READ COMMITTED` | Statement-level snapshots; updates/row locks serialize competing rows | Read–compute–write using stale values breaks invariants without guards |
| `REPEATABLE READ` | Transaction-level snapshot; concurrent update conflicts trigger serialization failures | Transactions can abort; do not treat DB errors as arbitrary HTTP failures |
| `SERIALIZABLE` | Database enforces serial-equivalent outcomes, aborting conflicting transactions | Must retry the entire transaction on `40001` |

In PostgreSQL, `READ UNCOMMITTED` behaves like `READ COMMITTED`. Never assume every RDBMS shares PostgreSQL's semantics; that is why integration tests need a production-like engine when testing concurrency and locking.

**Versioning does not prevent cross-row write skew.** If an invariant checks row totals or cross-aggregate dependencies, do not stop at `@Version` on one entity and assume system-wide safety.

## 9. Designing Reproducible Concurrency Tests

A trustworthy test needs at least **two real transactions** hitting the same row. Calling a service twice sequentially lets the second request read fresh data and never creates a race.

### 9.1. Mandatory Conditions

- Use PostgreSQL Testcontainers and real migrations; H2 differs in isolation, locking, and SQLSTATEs.
- Each test owns its own SKU, request keys, and fixtures; **the two branches inside one scenario** intentionally contend on **the same SKU**.
- Do not annotate the test method with `@Transactional` when two threads must run independent transactions and test commits.
- Use `CountDownLatch`/`CyclicBarrier` to create deterministic contention points; **never** treat `Thread.sleep` as proof two transactions read the same version.
- Each branch invokes Spring-managed beans/`TransactionTemplate` on its own thread.
- Inspect state after both transactions complete, never reading uncommitted data.

### 9.2. Distinguishing Synchronization Levels

~~~text
Barrier placed BEFORE reading DB:
    Increases probability of running simultaneously, yet does not guarantee both read the same version.

Barrier placed AFTER both have read the same row:
    Guarantees both hold the same initial value (before either updates),
    ideal for testing optimistic conflict detection.

Barrier placed AFTER branch A acquires PESSIMISTIC_WRITE lock:
    Branch B may already be blocked waiting for the lock; never wait for B to "finish reading"
    before letting A commit, as that creates a test-induced deadlock.
~~~

Choosing barrier placement is part of test design, not a harmless implementation detail.

## 10. Integration Test: Forcing Two Transactions to Read the Same Version

The following example verifies **JPA optimistic locking against real PostgreSQL**, independent of HTTP controllers. Assume the `inventory` table and entity/repository from section 5 exist in the Spring Boot application. Illustrative classes belong in Spring-scanned packages with proper project imports; they do not form a standalone project without migrations and configuration.

### 10.1. Container Configuration

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PgIntegrationConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot 3.1+ supports `@ServiceConnection` with the matching dependency, providing datasource connection details without hardcoding host port `5432`. Spring TestContext may cache contexts, yet fixtures must remain isolated.

### 10.2. Test with `ExecutorService` and `CountDownLatch`

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import jakarta.persistence.OptimisticLockException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(PgIntegrationConfig.class)
class OptimisticInventoryConflictIT {

    @Autowired InventoryRepository inventory;
    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    private enum Outcome { COMMITTED, CONFLICT }

    @Test
    void oneOfTwoConcurrentReservationsMustLose() throws Exception {
        String sku = "it-" + UUID.randomUUID();

        // Given: test-owned data, committed before both transactions.
        jdbc.update(
            "insert into inventory(sku, available, version) " +
            "values (?, 1, 0)", sku);

        CountDownLatch bothHaveRead = new CountDownLatch(2);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<Outcome> a = workers.submit(
                () -> reserveAfterBothRead(sku, bothHaveRead));
            Future<Outcome> b = workers.submit(
                () -> reserveAfterBothRead(sku, bothHaveRead));

            // When: both transactions read the same version before updating.
            List<Outcome> outcomes = List.of(
                a.get(15, TimeUnit.SECONDS),
                b.get(15, TimeUnit.SECONDS));

            // Then: exactly one commit and one optimistic conflict.
            assertThat(outcomes).containsExactlyInAnyOrder(
                Outcome.COMMITTED, Outcome.CONFLICT);

            Integer stock = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
            Long version = jdbc.queryForObject(
                "select version from inventory where sku = ?",
                Long.class, sku);

            assertThat(stock).isZero();
            assertThat(version).isEqualTo(1L);
        } finally {
            workers.shutdownNow();
            // Do not delete row while another transaction still touches it.
            if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Worker threads did not terminate");
            }
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }

    private Outcome reserveAfterBothRead(
            String sku, CountDownLatch bothHaveRead) {
        try {
            // Each thread starts and ends its own transaction.
            new TransactionTemplate(transactionManager)
                .executeWithoutResult(status -> {
                    Inventory row = inventory.findById(sku).orElseThrow();

                    // Synchronize AFTER reading, BEFORE updating.
                    bothHaveRead.countDown();
                    try {
                        if (!bothHaveRead.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "Concurrency barrier timed out");
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                            "Interrupted during barrier", ex);
                    }

                    row.reserveOne();
                    inventory.flush(); // force version check on write
                });

            return Outcome.COMMITTED;
        } catch (RuntimeException ex) {
            if (causedByOptimisticConflict(ex)) {
                return Outcome.CONFLICT;
            }
            throw ex; // infrastructure/other errors must FAIL the test
        }
    }

    private static boolean causedByOptimisticConflict(Throwable error) {
        for (Throwable x = error; x != null; x = x.getCause()) {
            if (x instanceof OptimisticLockingFailureException ||
                x instanceof OptimisticLockException) {
                return true;
            }
        }
        return false;
    }
}
~~~

**Meaning of the test:** both branches load the entity with `version = 0` before writing and both attempt to decrement by `1`. Under expected JPA configuration/versioning, only one branch updates the version to `1` and commits; the other hits an optimistic conflict and rolls back. Once both finish, final stock is `0` and the version incremented exactly once.

If a library translates the exception differently, **never catch all `RuntimeException`s and label them conflicts**; inspect the cause/SQLSTATE per provider and fail the test on unexpected errors. This test also does not verify order/outbox rows or HTTP status because they lie outside the example's boundary; a separate API–service–DB test must verify those effects.

**On determinism:** placing the barrier after the read eliminates many race-test instabilities. Still, CI runners can face heavy load; the `5`/`15`-second timeouts are illustrative values to tune to available resources and test SLAs. Always use finite timeouts and diagnostic logging rather than looping indefinitely until green.

## 11. Testing Pessimistic Locking Without Self-Deadlocking the Test

To prove transaction B **waits** while transaction A holds a row lock, coordinate **the point right after A acquires the lock**:

1. A begins a transaction, calls `findBySkuForUpdate`, and signals `lockAcquired`.
2. A waits on a `releaseA` signal (with a finite timeout), keeping its transaction open.
3. After `lockAcquired`, B starts its transaction and attempts to acquire `PESSIMISTIC_WRITE` on the same SKU.
4. Use an observable signal to prove B **has not passed the lock-acquisition point** before A releases; do not treat the mere fact that B's thread is running as proof of locking.
5. Let A commit; B resumes, reads the updated stock, and rejects the order due to insufficient stock; finally verify only one valid order exists.

~~~text
Thread A: BEGIN → SELECT FOR UPDATE → lockAcquired → [wait] → COMMIT
Thread B:                           BEGIN → SELECT FOR UPDATE [waits]
                                    enters update region only after A COMMITs
~~~

**Never** make A wait on "B acquired the lock" before committing, because B cannot acquire the lock until A releases it—the test would deadlock itself. You can introduce a test-only hook/barrier right behind the repository call or use explicit synchronization around the API; avoid leaking test-only hooks into production logic unnecessarily.

When testing timeouts, configure a short lock timeout **for that test transaction** and assert the matching error type. Never sleep a few hundred milliseconds and assume the database is definitely blocking: CI schedulers and CPU load offer no such guarantee.

## 12. Retries, Idempotency, and API Error Reporting

### 12.1. Conflicts Are Not Necessarily `500` System Errors

Distinguish two conflict types:

- **Business conflict:** once someone has ordered the last item, a subsequent request lacks stock; per contract this may return HTTP `409` or a dedicated error code.
- **Transient concurrency conflict:** a transaction aborted due to a stale version, deadlock, or serialization failure; the app may retry a bounded number of times, **re-read data**, and then decide success or out-of-stock.

Do not return `409` for every database exception without classifying it. Connection failures, missing schemas, or unrelated constraints require investigation; blind retries amplify load and risk duplicate side effects.

### 12.2. Retries Must Wrap the Entire Transaction

A sound implementation separates the transactional worker from the retry coordinator:

~~~java
@Service
public class ReservationFacade {
    private final ReservationWorker worker;

    public ReservationFacade(ReservationWorker worker) {
        this.worker = worker;
    }

    public ReserveResult reserve(String sku, String requestKey) {
        // Illustrative skeleton; retry policy belongs to the application.
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                worker.reserveOnce(sku, requestKey);
                return ReserveResult.success();
            } catch (OptimisticLockingFailureException ex) {
                if (attempt == 3) {
                    return ReserveResult.conflict("CONCURRENT_UPDATE");
                }
                // Next iteration calls @Transactional bean, opening a NEW transaction.
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

`ReserveResult` is a **hypothetical** application result type. The skeleton omits backoff policies, retry budgets, and optimistic exceptions not translated to the caught type; add those in real projects. Specifically, **never place a retry loop inside a transaction already marked rollback-only**.

When optimistic exceptions surface at commit, calling `worker.reserveOnce(...)` through a **Spring proxy** lets the façade catch the exception at the transaction boundary. If the façade calls a transactional method on the same class via `this`, advice is bypassed by self-invocation.

### 12.3. Idempotency Is Mandatory When Retries Have Side Effects

When a client gets no response, a timeout does not prove the transaction rolled back. The client may retry after the server already committed. If two requests carry the same `requestKey`, the database needs a unique constraint and code must return the matching result or enforce the published conflict policy.

In the order creation example:

- `orders.request_key` is unique in the database.
- Inventory, order, and outbox are written in one transaction.
- Events carry an `eventId` and/or correlation ID so consumers handle duplicates safely.
- Retrying after an optimistic conflict must open a **fresh transaction**; retrying after a timeout must check whether **the operation already committed**.

A subtle bug is "retrying an order three times" while each attempt sends an event to Kafka **before commit**. Database rollback does not recall those messages; a transactional outbox or equivalent architecture is required.

## 13. Database Errors, Timeouts, and Deadlocks: Classifying for Verification

| PostgreSQL signal | Common meaning | What to verify |
|---|---|---|
| `40001` | Serialization failure | Rollback, bounded transaction retry, consistent final data |
| `40P01` | Deadlock detected | Transaction aborted, no partial commit; proper lock ordering/retries |
| `55P03` | Lock not available (e.g., `NOWAIT`/`lock_timeout`) | Client gets policy-defined outcome; never hangs forever |
| `23505` | Unique violation | Duplicate idempotency/request keys handled per contract |
| JPA/Spring optimistic lock exception | Update against stale version, typically 0 rows matched | Losing transaction's order/outbox effects are not committed |

SQLSTATE `57014` (query canceled) can also appear on statement timeouts; inspect root causes and real SQLSTATEs before classifying. Drivers/providers wrap errors in varying Spring/Hibernate exceptions, so tests should walk the cause chain properly rather than matching fragile message strings.

### 13.1. Diagnosing Deadlocks

If the suite hits deadlocks frequently:

1. Identify which rows transactions lock and in **what order**.
2. Inspect query plans and indexes: avoid scanning unnecessarily wide row ranges.
3. Keep transactions short; avoid waiting on HTTP gateways or Kafka network calls while holding locks whenever redesign is possible.
4. Set lock timeouts and statement timeouts consistent with latency budgets.
5. For retryable deadlocks, retry **the entire transaction**, guarded by idempotency and an attempt cap.

Increasing timeouts does not fix deadlocks caused by bad lock ordering; it only makes requests wait longer.

## 14. From Database Tests to API, Outbox, and Kafka Tests

The test in section 10 verifies only the database/JPA `@Version` mechanism. To verify the full business rule "never oversell stock," test across a broader boundary:

~~~gherkin
Scenario: Two customers compete for the last item
  Given an SKU with available = 1
    And two unused request keys A and B
  When two clients simultaneously POST /orders, each requesting quantity = 1
  Then total committed successful orders have quantity = 1
    And remaining stock is 0 and non-negative
    And only the committed order has an outbox event
    And the losing request receives the contract-defined conflict/retry response
    And retrying with the same request key produces no second business effect
~~~

If using `MockMvc` across two threads, understand which thread owns each request's transaction and ensure fixtures **committed before** both calls. With `@SpringBootTest(RANDOM_PORT)`, requests execute on server threads; the client thread's test-managed transaction does not roll back requests. Do not mark this test `@Transactional` expecting it to clean up every side effect.

### Minimal Test Matrix

| ID | Technique / input | Reliable oracle | Boundary |
|---|---|---|---|
| TX-01 | Two transactions read the same stale version | One commit, one optimistic conflict, version incremented once | JPA + PostgreSQL |
| TX-02 | Two transactions compete for row lock | B waits/times out per policy; no overselling | JPA pessimistic lock + DB |
| TX-03 | Two conditional updates compete for `stock=1` | One returns 1 affected row, the other 0 | JDBC + PostgreSQL |
| TX-04 | Failure after decrementing stock, before writing outbox | No partial inventory/order change committed | Service transaction + PostgreSQL |
| TX-05 | Two requests with same idempotency key | One logical order; stock not decremented nor event emitted twice | API + service + DB |
| TX-06 | Publisher retries after commit | Durable outbox/event delivered per policy | Publisher + Kafka Testcontainers |
| TX-07 | Consumer receives same `eventId` twice | Exactly one business side effect | Kafka consumer + downstream DB |

**Do not cram every row into one giant E2E test.** Each test has its own observation goal. A lost broker event does not mean row locking is broken, just as working row locking does not prove consumer idempotency.

## 15. Data and CI: Avoiding False Positives and Flaky Tests

### 15.1. Fixtures and Environment

- Generate unique SKUs and request keys **per scenario**, yet make the two competing branches inside the same scenario share **one SKU row**.
- Seed fixtures in a committed transaction before starting threads/requests.
- Query state after all transactions finish using an independent connection/transaction.
- Clean up by owner in FK order; avoid `TRUNCATE` on shared tables in parallel suites.
- Use PostgreSQL Testcontainers matching production's dialect and constraints; pin image versions per policy and run real migrations.
- Never expect `@Transactional` on the test to roll back requests on HTTP threads or Kafka side effects.

### 15.2. Synchronization and Resources

- Meaningful barriers: read same version before update for optimistic locking; let A acquire the lock before letting B contend for pessimistic locking.
- Finite timeouts for latches, `Future.get`, lock waits, and async probes; log timestamps and keys on timeout.
- Shut down `ExecutorService` in `finally`, leaving no stray threads to slow subsequent tests.
- Avoid launching too many concurrent Kafka/PostgreSQL tests on runners constrained by RAM or connection pools.
- Never "fix flakiness" by blindly retrying failing tests until green, which masks real race bugs.

### 15.3. Misleading Assertions to Avoid

| Seemingly right assertion | Why it is insufficient | Better assertion to add |
|---|---|---|
| `available == 0` | Two orders could both have been created from `stock=1` | Total committed orders and total reserved quantity |
| `verify(repo).save(...)` | Only proves a mock call | Query DB after commit plus version/row counts |
| `Thread.sleep(100)` | Does not prove transactions overlapped | Barrier or hook at the exact contention point |
| `AopUtils.isAopProxy(service)` | Having a proxy does not prove rollback occurred | Induce a real failure and query real DB |
| `count(orders) == 1` across entire DB | Data from other tests can interfere | Query scoped to test SKU and keys |
| `producer.send() returned` | Does not prove consumer processed it | Consumer/probe and side effect keyed by event ID |
| "No payment right after failure" | Consumer may write later | Wait for terminal processing state and verify per contract |

## 16. Practice Exercises

### Exercise A — Choosing a Locking Technique

Select an approach and explain why:

1. **Low-traffic items:** infrequent inventory updates, need to prevent lost updates.
2. **Scarce event tickets:** high contention on the same row, short read–decide–write transactions.
3. **E-wallet balance on a single row:** deduct money only if balance suffices; want atomic update.
4. **Multiple booking rows forming a total invariant:** each transaction updates different rows.
5. **Workers pulling jobs from a queue:** workers should skip jobs locked by other workers.

**Hints:**

- (1) `@Version` is usually convenient; test conflicts and retry policies.
- (2) `PESSIMISTIC_WRITE` or conditional `UPDATE` may fit; weigh lock waits and throughput.
- (3) Conditional `UPDATE ... WHERE balance >= amount`, checking affected rows inside the same transaction that writes the ledger.
- (4) Per-row `@Version` may be insufficient; consider constraints, locking a shared resource, or `SERIALIZABLE` with retries.
- (5) `FOR UPDATE SKIP LOCKED` fits queue workers, yet test fairness, starvation, and job retries; do not treat it as a general inventory solution.

### Exercise B — Fixing a Broken Concurrency Test

Given test:

~~~java
service.reserveOne("BOOK-123");
service.reserveOne("BOOK-123");
assertThat(inventory.available("BOOK-123")).isEqualTo(0);
~~~

Identify at least three flaws if the goal is checking overselling: the two calls are **sequential**, no clear stock/owner fixture exists, order/outbox counts or winning request counts are unverified, conflict/rollback behavior is untested, and the assertion may read uncommitted state.

Rewrite with `Given stock=1`, spawn two real transactions with an appropriate barrier, and assert total invariants. When testing repository optimistic locking, place the barrier **after both reads**. When testing pessimistic locks, coordinate **after A acquires the lock**, without waiting for B to acquire it before releasing A.

### Exercise C — Defining Retry Boundaries

A client receives a timeout after `POST /orders` and resends the same `requestKey`. On the server, the first transaction may have already committed order/outbox. Design:

1. Unique constraint on `requestKey`.
2. Server policy for returning results when the request key already exists with the same vs. different payload.
3. Safeguard ensuring inventory is not decremented a second time.
4. Event/correlation IDs for idempotent consumers.
5. Test awaiting commit completion and verifying **one business effect**, not merely HTTP call counts.

### Self-Assessment Checklist

- [ ] I can state the invariant to protect, not just a single row's state.
- [ ] I distinguish `@Version` from `FOR UPDATE` and conditional `UPDATE`.
- [ ] I know optimistic conflicts can surface at flush or commit.
- [ ] I never retry inside a transaction already marked rollback-only.
- [ ] I handle deadlocks/lock timeouts with retry budgets and appropriate error outcomes.
- [ ] I use real PostgreSQL and two independent transactions for concurrency tests.
- [ ] I place barriers at meaningful points rather than relying on `Thread.sleep`.
- [ ] I assert state **after commit**, checking orders, inventory, and outboxes per scope.
- [ ] Fixtures have unique keys and owner-scoped cleanup without polluting CI.
- [ ] I never equate DB commits with Kafka publishing or processing.

## 17. Summary

**Optimistic locking** detects updates against stale versions and forces losing transactions to roll back or retry cleanly. **Pessimistic locking** holds row locks across read–decide–write, trading conflicts for wait times, timeouts, or potential deadlocks that must be handled. For simple single-row invariants, **conditional SQL updates** are concise and robust; for cross-row invariants, also evaluate constraints and isolation levels. In integration tests, what counts is not invoking a method named "lock," but **proving with two real transactions and committed state** that no lost updates occur, no stock is oversold, order/outbox writes roll back atomically, and retries never duplicate effects. Combining Spring TestContext, JUnit, PostgreSQL Testcontainers, and isolated fixtures makes that evidence reproducible in CI.
