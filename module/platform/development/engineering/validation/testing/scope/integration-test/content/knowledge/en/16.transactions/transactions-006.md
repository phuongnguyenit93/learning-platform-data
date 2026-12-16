# Isolation Levels and Read Phenomena Under Concurrent Transactions

> **Chapter:** Transactions  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Context:** Designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a test suite stable in CI.

## Learning Objectives

After studying this lesson, you will be able to:

1. Explain **transaction isolation** and distinguish **dirty reads**, **non-repeatable reads**, **phantom reads**, and **read skew** using two-transaction execution schedules.
2. Read the SQL standard isolation table without confusing it with PostgreSQL's concrete guarantees; understand how `READ UNCOMMITTED` and `REPEATABLE READ` on PostgreSQL differ from intuition built on some other DBMSs.
3. Construct scenarios with two **concurrently open** transactions on separate JDBC connections to observe snapshots/commits deterministically.
4. Write JUnit tests using **PostgreSQL Testcontainers** to contrast `READ COMMITTED` and `REPEATABLE READ` behavior.
5. Recognize `lost update`, `write skew`, locks, and `serialization failure`; choose `SERIALIZABLE`, atomic updates, optimistic locking, or constraints matching the business invariant.
6. Understand the effects of Spring `@Transactional`, propagation, proxies, the persistence context, and HTTP tests running on a different thread from the test transaction.
7. Design fixtures, synchronization, timeouts, cleanup, and oracles so concurrency tests are reproducible in CI.

## 1. Why Must Integration Tests Check Isolation?

An ordering API may work fine when only one user sends a request. Yet when two requests arrive almost simultaneously, each transaction can read a different state, decide on stale information, or wait on each other while updating the database. Bugs do not necessarily surface in unit tests because mocked repositories return pre-programmed data immediately, without snapshots, row locks, commits, or real isolation semantics.

Suppose an inventory service has `stock = 1`. Both requests execute:

```text
Read stock
If stock >= 1 then record order
Decrement stock
Commit
```

If the logic does not guard concurrent transactions, both can infer "in stock" from unsynchronized reads. The outcome can be overselling or creating two orders when only one is allowed. Raising isolation can help in certain schedules, yet **isolation levels do not replace invariant design, locking, and atomic writes**.

Isolation answers: **which changes from other transactions is a transaction allowed to observe, and how does the database handle concurrent execution schedules?**

### Distinguishing Three Commonly Confused Properties

| Property | Primary question | What cannot be inferred from it |
|---|---|---|
| **Atomicity** | Do updates inside one transaction commit/roll back together? | Two transactions will not observe data changing between reads |
| **Isolation** | Do concurrent transactions interact like an allowed serial order? | An async HTTP request was processed by a Kafka consumer |
| **Durability** | After commit, is data retained per promised persistence guarantees? | Business invariants are safe if code checks/updates incorrectly |

In integration testing, we typically verify **real transactions on PostgreSQL**: choosing isolation, opening multiple connections, ordering reads/writes/commits, and asserting evidence. These tests differ from merely checking that `@Transactional` is present on a method.

## 2. Concurrent Transactions and Execution Schedules

Suppose two transactions `T1` and `T2` are interleaved by the database:

```text
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id = 'A';   -- 100
T2: BEGIN
T2: UPDATE accounts SET balance = 150 WHERE id='A';
T2: COMMIT
T1: SELECT balance FROM accounts WHERE id = 'A';   -- ?
T1: COMMIT
```

The answer to the question mark depends on the **isolation level**, database engine, and additional conditions:

- Under PostgreSQL `READ COMMITTED`, the second `SELECT` **can see 150** because each statement reads a fresh snapshot.
- Under PostgreSQL `REPEATABLE READ`, both `SELECT`s typically **see 100** once the first transaction has established its snapshot.
- Under PostgreSQL `SERIALIZABLE`, certain schedules with interdependent reads/writes can cause **one transaction to abort with a serialization failure**, requiring a retry of **the entire transaction**.

Never glance at two `SELECT` lines and conclude `SERIALIZABLE` always returns the same value and never fails. It guarantees outcomes of **committed** transactions match a valid serial schedule, and it may reject unsafe schedules.

### Core Vocabulary

- **Committed change:** a change already committed and eligible to be exposed to other transactions per isolation rules.
- **Uncommitted change:** a change inside an uncommitted transaction that can still roll back.
- **Snapshot:** a logical point-in-time view of row versions a statement or transaction is allowed to see.
- **MVCC:** *Multi-Version Concurrency Control*; PostgreSQL retains row versions and uses transaction/snapshot metadata to determine visibility.
- **Row lock / predicate lock:** mechanisms coordinating conflicts; do not assume a regular `SELECT` automatically locks rows across all isolation levels.
- **Serialization failure:** the database actively aborts a transaction that cannot complete safely under the chosen schedule.

## 3. Dirty Read: Reading Uncommitted Data

A **dirty read** occurs when `T1` reads a value written by `T2` while `T2` **has not yet committed**, and `T2` may later roll back. `T1` acted on data that never existed in any committed state.

```text
T2: BEGIN
T2: UPDATE accounts SET balance = 999 WHERE id = 'A';
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id = 'A';  -- 999 (if dirty reads allowed)
T2: ROLLBACK
T1: ... decides based on 999 which was never committed
```

**Business impact:** a system might send notifications or approve transactions based on a balance that was never persisted.

**PostgreSQL note:** `READ UNCOMMITTED` is treated by PostgreSQL identically to `READ COMMITTED`, so a normal `SELECT` **will not read dirty rows** merely by setting `READ UNCOMMITTED` isolation. Do not write a PostgreSQL test expecting dirty reads at this level; if a test must demonstrate dirty reads on another DBMS, consult that engine's documentation and semantics.

## 4. Non-Repeatable Read: Same Row, Two Different Reads

A **non-repeatable read** occurs when `T1` reads a row, `T2` updates or deletes that row and commits, and `T1` re-reads the row in **the same transaction**, seeing a different value or a missing row.

```text
T1: BEGIN
T1: SELECT balance ... WHERE id='A';   -- 100
T2: BEGIN
T2: UPDATE accounts SET balance=150 WHERE id='A';
T2: COMMIT
T1: SELECT balance ... WHERE id='A';   -- 150 (READ COMMITTED)
T1: COMMIT
```

This can occur under PostgreSQL `READ COMMITTED`. It does not mean the database read dirty data: the second read observes a **committed value**. Under PostgreSQL `REPEATABLE READ`, the transaction snapshot keeps the second read on the earlier version (for standard queries).

### Impact on APIs/Services

A service reads an order's status twice in the same transaction: first seeing `PENDING` to make a decision, then seeing `CANCELLED` after another request updated it. If logic requires a stable status throughout the transaction, choose an appropriate control strategy (snapshot isolation, locking, or atomic conditions), rather than assuming "wrapping code in `@Transactional` is enough."

## 5. Phantom Read: Same Filter Predicate, Changing Row Set

A **phantom read** happens when a transaction repeats a query by **predicate** (e.g., `WHERE status='PENDING'`) and sees added/removed matching rows because another transaction inserted, deleted, or updated rows and committed.

```text
T1: BEGIN
T1: SELECT COUNT(*) FROM orders WHERE status='PENDING'; -- 3
T2: BEGIN
T2: INSERT INTO orders(id,status) VALUES ('N','PENDING');
T2: COMMIT
T1: SELECT COUNT(*) FROM orders WHERE status='PENDING'; -- 4 (READ COMMITTED)
T1: COMMIT
```

**Difference from non-repeatable read:** non-repeatable read typically describes **the same row** changing value, whereas phantom read describes **the set of rows matching a predicate** changing. An update can simultaneously alter a row's value and move it in or out of a result set; terminology boundaries do not turn them into completely unrelated bugs in every query.

**PostgreSQL `REPEATABLE READ`** maintains a stable snapshot across the transaction and therefore **also prevents phantom reads in standard queries**: results after T2's insert still reflect T1's snapshot. This **differs from the minimum guarantee in the SQL standard phenomenon table**, which traditionally promises only no non-repeatable reads at Repeatable Read while phantoms *may* still occur on some engines.

## 6. Read Skew: Observing Data from Two Different Points in Time

**Read skew** commonly refers to a transaction reading **multiple related rows/objects** at different points in time, producing a combination of values that never existed in any consistent business state.

Suppose total balance across accounts A and B must always be 200. T2 transfers 50 from A to B in **one transaction**.

```text
Initially: A = 100, B = 100

T1: BEGIN
T1: SELECT balance FROM accounts WHERE id='A'; -- 100

T2: BEGIN
T2: UPDATE accounts SET balance=50  WHERE id='A';
T2: UPDATE accounts SET balance=150 WHERE id='B';
T2: COMMIT

T1: SELECT balance FROM accounts WHERE id='B'; -- 150 (READ COMMITTED)
T1: sum A+B = 250 (not a consistent snapshot)
```

Under PostgreSQL `READ COMMITTED`, the two `SELECT`s are **two separate statements** and can therefore see different snapshots. A **single statement** querying both balances uses one snapshot as of that statement, avoiding this read skew variant within one query. If business logic requires multiple statements to share one snapshot, `REPEATABLE READ` may fit.

Read skew is not always listed among the **three classic SQL read phenomena**; it helps describe multi-record read consistency problems in real systems.

## 7. Isolation Levels Table: SQL Standard vs. Real PostgreSQL

### 7.1. Phenomenon Possibility Under the Traditional SQL Classification Table

In the table below, **"Possible"** means the isolation level **is not barred by the standard from exhibiting** that phenomenon; not every DBMS actually exhibits it.

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` | No | Possible | Possible |
| `REPEATABLE READ` | No | No | Possible under traditional guarantees |
| `SERIALIZABLE` | No | No | No |

### 7.2. How PostgreSQL Implements Them

| PostgreSQL level | Typical snapshot | Key takeaways |
|---|---|---|
| `READ UNCOMMITTED` | Effectively identical to `READ COMMITTED` | Does not perform dirty reads even when requested |
| `READ COMMITTED` (default) | Fresh snapshot for each statement | Can observe non-repeatable/phantom/read skew across multiple statements |
| `REPEATABLE READ` | Transaction snapshot (established on first suitable statement) | No non-repeatable/phantom reads from other transactions; **write skew** can still happen |
| `SERIALIZABLE` | Snapshot + serialization dependency detection (SSI) | Committed transactions must be equivalent to a serial schedule; can throw SQLSTATE `40001` |

**There is no single "best" isolation level for every use case.** Higher levels can increase conflicts, retries, and resource overhead; lower levels require applications to guard invariants carefully. Choose based on **risky schedules and business invariants** rather than assuming "highest level is always safe with no testing needed."

### Sample SQL Statements

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT balance FROM accounts WHERE id = 'A';
COMMIT;

BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SELECT balance FROM accounts WHERE id = 'A';
COMMIT;

BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;
SELECT balance FROM accounts WHERE id = 'A';
COMMIT;
```

This is sample PostgreSQL syntax. Never change isolation *mid-stream* after a transaction has begun executing queries expecting the snapshot to reset. Configure isolation **before starting any relevant SQL operations**.

## 8. JUnit + PostgreSQL Testcontainers: Reading Twice Under Two Isolation Levels

We need a test that **observes the difference directly**, rather than just calling `getTransactionIsolation()` and checking an enum value. Design:

1. Create an account with balance = 100 and **commit the fixture data**.
2. Open **two independent JDBC connections**, representing two backend transactions `T1` and `T2`.
3. `T1` at the chosen isolation level reads balance the first time.
4. `T2` updates balance = 150 and commits.
5. While `T1` is still open, read balance a second time.
6. Assert `READ COMMITTED` sees 150; `REPEATABLE READ` still sees 100 on PostgreSQL.

To enforce exact ordering, the test **orchestrates operations sequentially across two open connections**. These are still **two concurrent transactions in the sense of overlapping in time**, even without spawning extra Java threads. This beats using `Thread.sleep` and hoping two threads interleave in the right order.

```java
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class PostgreSqlIsolationReadIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("isolation_it")
            .withUsername("it")
            .withPassword("it");

    static Connection openConnection() throws SQLException {
        return DriverManager.getConnection(
            postgres.getJdbcUrl(),
            postgres.getUsername(),
            postgres.getPassword()
        );
    }

    @BeforeAll
    static void prepareTable() throws SQLException {
        try (Connection c = openConnection();
             Statement ddl = c.createStatement()) {
            ddl.execute("""
                CREATE TABLE isolation_accounts (
                    id VARCHAR(80) PRIMARY KEY,
                    balance INTEGER NOT NULL
                )
                """);
        }
    }

    static int balance(Connection c, String id) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "SELECT balance FROM isolation_accounts WHERE id = ?")) {
            ps.setString(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalStateException("No account: " + id);
                }
                return rs.getInt(1);
            }
        }
    }

    static int[] readTwice(int isolation) throws SQLException {
        String id = "account-" + UUID.randomUUID();

        // Fixture is committed before transactions begin.
        try (Connection setup = openConnection();
             PreparedStatement ps = setup.prepareStatement(
                 "INSERT INTO isolation_accounts(id, balance) VALUES (?, ?)")) {
            ps.setString(1, id);
            ps.setInt(2, 100);
            ps.executeUpdate();
        }

        try (Connection reader = openConnection();
             Connection writer = openConnection()) {
            reader.setTransactionIsolation(isolation);
            reader.setAutoCommit(false);
            writer.setAutoCommit(false);

            try {
                int first = balance(reader, id);  // T1 starts reading

                try (PreparedStatement ps = writer.prepareStatement(
                        "UPDATE isolation_accounts SET balance = ? WHERE id = ?")) {
                    ps.setInt(1, 150);
                    ps.setString(2, id);
                    assertThat(ps.executeUpdate()).isEqualTo(1);
                }
                writer.commit();                 // T2 commits

                int second = balance(reader, id); // T1 is still open
                return new int[] { first, second };
            } finally {
                // Close T1 after observing; rollback is safe because T1 is read-only.
                reader.rollback();
                writer.rollback(); // No-op after commit; safe if an earlier error occurred.
            }
        }
    }

    @Test
    void readCommitted_canObserveUpdatedCommittedValue() throws SQLException {
        assertThat(readTwice(Connection.TRANSACTION_READ_COMMITTED))
            .containsExactly(100, 150);
    }

    @Test
    void repeatableRead_keepsTheOriginalSnapshot() throws SQLException {
        assertThat(readTwice(Connection.TRANSACTION_REPEATABLE_READ))
            .containsExactly(100, 100);
    }
}
```

### Why Is This Test Valuable?

- **Real PostgreSQL**, not a mocked repository or H2; this is where the evaluated semantics are defined.
- **Two connections** carry two real transactions. A `SELECT` in `T1` does not force `T2` to wait to commit under standard MVCC reads.
- **No sleep/races**, because `T2.commit()` occurs between `T1`'s two reads deterministically per test instructions.
- Fixtures have unique IDs so different runs do not collide on keys.
- Outcomes `[100, 150]` vs. `[100, 100]` assert **visible state**, not just the configured isolation setting.

**Run prerequisites:** requires a Java version supporting text blocks (Java 15+), JUnit Jupiter, AssertJ, PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter modules, and a container runtime. In projects on older Java, replace text blocks with regular SQL strings. This example is a standalone illustrative class; no build commands were run here to verify it.

### Why Not Put `@Transactional` on the Test Itself?

The JUnit method in the example directly controls two JDBC connections with `setAutoCommit(false)`. Wrapping the entire method in a Spring test-managed transaction and calling a single `JdbcTemplate` without managing sessions makes it very hard to prove two independent transactions existed. This test **exercises PostgreSQL MVCC directly**, so direct JDBC makes boundaries explicit and outcomes clear.

### Variant: Testing Phantom Reads

Create `order_queue(id, status)`, initially holding one `PENDING` row. `T1` opens a transaction and counts `WHERE status='PENDING'`; `T2` inserts another `PENDING` row and commits; `T1` counts again. On PostgreSQL:

| T1 isolation | First count | Count after T2 commits |
|---|---:|---:|
| `READ COMMITTED` | 1 | 2 |
| `REPEATABLE READ` | 1 | 1 |

This test design verifies **predicate result sets**. Without controlled fixtures once `T2` commits, a whole-table count assertion could pick up rows from another test and mislead conclusions. Filter by a `scenario_id` column or use a dedicated database.

## 9. Lost Update: Reading Committed Data Can Still Cause Incorrect Updates

**Lost update** is not just a read phenomenon: two transactions both compute from the same old value, and one overwrites the other's update.

Suppose `balance = 100` and the logic is:

```text
T1: READ balance = 100
T2: READ balance = 100
T1: computes balance + 10 = 110
T2: computes balance + 20 = 120
T1: UPDATE accounts SET balance=110; COMMIT
T2: UPDATE accounts SET balance=120; COMMIT
Result: 120, whereas applying both changes should give 130
```

Under PostgreSQL `READ COMMITTED`, **reading in the application and then issuing an `UPDATE` with a precomputed value** can lose an update without protection. Row-level locking may make writes wait on each other, yet waiting **does not recompute** values the application already calculated before waiting.

### Solution A: Atomic Update

When the calculation can be expressed in a single SQL statement:

```sql
UPDATE accounts
SET balance = balance + 10
WHERE id = 'A'
RETURNING balance;
```

With `balance = balance + ?`, PostgreSQL applies the update against the current row version after resolving lock contention under `READ COMMITTED`, instead of the client overwriting with a value derived from a stale read. For stock, combine the check and decrement in one statement:

```sql
UPDATE inventory
SET stock = stock - 1
WHERE sku = 'BOOK-001' AND stock >= 1
RETURNING stock;
```

**Oracle:** if only one unit remains, two requests decrementing stock simultaneously will yield **at most one request receiving a row from RETURNING**; the other leaves stock unchanged. Also inspect order/outbox outcomes per contract to catch "did not decrement stock, yet still created two orders."

### Solution B: Optimistic Locking

Read the row with `version = 7` and write only if the version is still 7:

```sql
UPDATE inventory
SET stock = ?, version = version + 1
WHERE sku = ? AND version = ?;
```

If the update count is 0, the version changed or the row disappeared: the application must handle the conflict per contract (return an error or **retry the entire read–compute–write cycle** with a bound). JPA `@Version` is also a widely used optimistic locking mechanism when entities are properly managed.

### Solution C: Row Locking

```sql
BEGIN;
SELECT stock FROM inventory WHERE sku = 'BOOK-001' FOR UPDATE;
-- Check stock, write order, and update inventory within the transaction.
COMMIT;
```

`SELECT ... FOR UPDATE` locks the read row so other transactions cannot update it concurrently in conflicting ways before the transaction completes. Yet locking the wrong row or missing a predicate can still leave multi-row business invariants exposed. `SKIP LOCKED` fits certain work queues, **not** as a general fix for protecting inventory.

## 10. Write Skew: Stable Reads Are Not Enough to Protect Invariants

A critical bug under **snapshot isolation** is **write skew**. Two transactions read the same overall state yet update **two different rows**, avoiding direct write-write collisions on the same row.

For example, doctors A and B are both on call, with the business rule **at least one doctor must stay on call**.

```text
Initially: A.on_call=true; B.on_call=true

T1 (REPEATABLE READ): SELECT COUNT(*) WHERE on_call=true; -- 2
T2 (REPEATABLE READ): SELECT COUNT(*) WHERE on_call=true; -- 2

T1: UPDATE doctors SET on_call=false WHERE id='A';
T2: UPDATE doctors SET on_call=false WHERE id='B';

T1: COMMIT
T2: COMMIT
Final: A=false; B=false -> invariant violated
```

Because each transaction updates a **different row**, PostgreSQL `REPEATABLE READ` allows both to commit. There are no dirty reads, non-repeatable reads, or phantom reads in either transaction; **yet the business invariant is broken**.

Under PostgreSQL `SERIALIZABLE`, SSI (*Serializable Snapshot Isolation*) tracks dangerous read–write dependencies; for schedules producing write skew, **one transaction can be aborted with SQLSTATE `40001`** to prevent both from committing invalid state. Applications must retry properly; never dismiss `40001` as a "random CI flake" and disable the test.

Other protections include locking a shared row representing the invariant, explicit locking with a consistent lock acquisition order, database-enforced constraints, or structuring writes so they genuinely conflict. Choose per domain rather than merely adding `@Transactional` to a method.

### Serializable Does Not Mean Errors Never Happen

`SERIALIZABLE` can **fail one transaction** so that **committed** transactions remain equivalent to a serial schedule. This is an intended part of the concurrency contract, not proof the DB is unstable. When handling `40001`, retry **the entire transaction** (including re-reading state and re-evaluating decisions) instead of repeating just the final `UPDATE`.

## 11. Spring `@Transactional`: Choosing Isolation at the Right Entry Point

In Spring, isolation is typically specified at the **public application-service boundary** where the service opens the transaction. Example:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockReservationService {

    private final InventoryRepository inventory;
    private final ReservationRepository reservations;

    public StockReservationService(
        InventoryRepository inventory,
        ReservationRepository reservations
    ) {
        this.inventory = inventory;
        this.reservations = reservations;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public ReservationResult reserve(ReserveCommand command) {
        // Illustrative code: real business logic must use conditional updates,
        // locks, or equivalent safeguards to prevent overselling.
        int updated = inventory.decrementIfAvailable(
            command.sku(), command.quantity()
        );
        if (updated != 1) {
            return ReservationResult.outOfStock();
        }
        return reservations.create(command);
    }
}
```

This is a **design pattern**, not source code from a specific project. It illustrates a service boundary owning the transaction; safety resides in `decrementIfAvailable`, not in the annotation alone.

### Four Points to Verify

1. **Proxies:** with proxy-based Spring transaction management, calls from **outside** into the Spring bean pass through the proxy so advice applies per configuration. `new StockReservationService(...)` bypasses wiring/advice; self-invocation via `this.otherTransactionalMethod()` normally bypasses the proxy.
2. **Propagation:** `@Transactional(isolation = ...)` sets isolation only when Spring **starts a new transaction**. If a `REQUIRED` method **joins an existing transaction**, it normally keeps the existing transaction's attributes rather than switching isolation. Some transaction managers check for mismatches when `validateExistingTransactions` is enabled.
3. **Threads:** Spring-managed transactions are normally bound to the current thread. `@Async`, listener threads, or HTTP server threads have their own transaction contexts and do not automatically "inherit" the test caller's transaction.
4. **Persistence context:** in JPA, an already-managed entity can be returned from the **first-level cache** on repeat reads. Seeing the same value via `EntityManager.find(...)` **does not prove** the database prevented a non-repeatable read.

To test real isolation, use **two independent transactions** and a DB-level oracle (JDBC queries on separate connections, or refreshing/`clear`ing the persistence context appropriately). Never conclude "PostgreSQL preserved the snapshot" simply because Hibernate returned a cached object.

### `readOnly` Is Not an Isolation Level

`@Transactional(readOnly = true)` is usually an optimization hint or persistence-layer configuration; it **does not guarantee repeatable snapshots** and is not equivalent to `Isolation.REPEATABLE_READ`. Depending on transaction manager, driver, and DBMS, enforcement against writes inside read-only transactions varies. When multi-statement read consistency is required, select the right isolation level and read scenario.

### Spring-Managed Tests vs. HTTP Tests

```text
JUnit test thread
  |
  +-- @Transactional on test method
      |
      +-- same-thread JDBC/repository -> may run in test-managed transaction

TestRestTemplate -- HTTP --> server thread
                             |
                             +-- Controller/Service @Transactional
                                 -> separate transaction
```

With `@SpringBootTest(RANDOM_PORT)`, requests enter the real server on a separate thread and can **commit independently**. Automatic rollback of `@Transactional` on the **test method** does not revert server-committed data. Use unique request IDs/fixtures and explicit cleanup; never assume an annotated test method rolls back HTTP side effects.

## 12. Designing Real Concurrency Tests: Event Ordering Beats `sleep`

For two connections and two reads, the test thread can orchestrate everything directly as in section 8. However, to test two requests or service calls **running truly in parallel**, guide two workers into a controlled schedule.

Useful Java primitives:

- `CountDownLatch`: one worker signals it reached a read/write point; another waits on that point.
- `CyclicBarrier` or `Phaser`: forces workers to meet at a synchronization point before proceeding together.
- `ExecutorService` and `Future.get(timeout, unit)`: launches workers and **bounds wait time** so tests never hang forever.
- Separate JDBC connections or separate HTTP service calls per worker: never share a mutable `Connection` across threads.

### Controlled Write-Skew Schedule

Suppose `withdrawOnCall(doctorId)` reads `COUNT(*) WHERE on_call` and then updates the named doctor's row. To build an observable schedule, instrument the test **between the read and write steps** or coordinate two JDBC transactions directly in the test:

```text
Given: A.on_call=true; B.on_call=true

Thread 1 / T1:
  BEGIN isolation REPEATABLE READ
  SELECT COUNT(*) on_call -> 2
  BARRIER: both have read
  UPDATE A.on_call=false
  COMMIT

Thread 2 / T2:
  BEGIN isolation REPEATABLE READ
  SELECT COUNT(*) on_call -> 2
  BARRIER: both have read
  UPDATE B.on_call=false
  COMMIT

Then: if both commit, COUNT(*) on_call = 0 -> invariant violated
```

When switched to `SERIALIZABLE`, repeat the schedule and expect **it is impossible for both to commit leaving 0 doctors on call**. One transaction may roll back with SQLSTATE `40001`; the test must catch and classify that result rather than letting the exception look like a "broken concurrency test."

### Bounded Execution Harness

```java
ExecutorService workers = Executors.newFixedThreadPool(2);
CyclicBarrier bothRead = new CyclicBarrier(2);

try {
    Future<AttemptResult> first = workers.submit(() ->
        attemptOffCall("A", bothRead));
    Future<AttemptResult> second = workers.submit(() ->
        attemptOffCall("B", bothRead));

    AttemptResult a = first.get(20, TimeUnit.SECONDS);
    AttemptResult b = second.get(20, TimeUnit.SECONDS);

    // Assert count of committed transactions / serialization failures.
    // Query final state via another connection.
} finally {
    workers.shutdownNow();
}
```

**This is an illustrative skeleton**, not standalone runnable code: `AttemptResult` and `attemptOffCall` must be defined around your application's actual schema/JDBC/transactions. Inside both methods, `bothRead.await(timeout, unit)` must sit **after SELECT and before UPDATE** with a finite timeout, and roll back in `finally` on error. Never embed test barriers inside production services just to test: build a JDBC concurrency harness or a scoped test-only hook that does not affect runtime code.

### Rules Against Flakiness During Synchronization

| Risk | Recommended design |
|---|---|
| Using `Thread.sleep(100)` hoping T2 commits before T1 | Signals/latches, barriers, or direct coordination of two connections |
| One worker fails before reaching the barrier, hanging the other | Barrier with timeout and cancel all workers on failure |
| Two threads sharing one JDBC connection | Give each transaction its own connection |
| Hikari pool has only one connection | Size pool for the test schedule; otherwise workers serialize instead of running concurrently |
| Other tests concurrently mutate the same table/rows | Dedicated containers/schemas or unique IDs; share rows **intentionally only within the same scenario** |
| Unclassified failures | Record SQLSTATE, statement, and commit/rollback phase |
| Second test polluted by previous scenario's data | Fresh fixtures and guaranteed cleanup, even after assertion failures |

**Difference between "parallel tests" and "two concurrent transactions":** one test method can execute two concurrent transactions even when JUnit runs test methods sequentially. Conversely, turning on JUnit test parallelism does not guarantee two requests hit the exact conflict schedule you want. Design test schedules with **controlled rendezvous points**.

## 13. Retrying Serialization Failures and Side-Effect Boundaries

When PostgreSQL returns SQLSTATE `40001`, the current transaction must be aborted. A common strategy is **retrying the entire transactional unit** after rollback for a bounded number of attempts with short backoff (often with jitter), then failing clearly if it still fails.

```text
for attempt in 1..MAX_ATTEMPTS:
    begin new transaction
    try:
        read current rows
        validate business invariant
        update rows + outbox
        commit
        return success
    catch SQLSTATE 40001:
        rollback
        if last attempt: fail
        else: wait bounded backoff, retry from first read
```

**Do not retry only the last statement.** Values read before the conflict may now be stale; business decisions must be recomputed inside the fresh transaction.

### External Side Effects Require Separate Design

Suppose a service sends an email or publishes to Kafka **before the DB commits**, and the transaction then hits `40001`. A retry could send the email/event a second time even though the first DB attempt rolled back. Therefore retries must pair with:

- **Transactional outbox:** write state/order/outbox in the same DB transaction; publish independently after commit.
- **Idempotency key/event ID:** consumers and external adapters handle redelivery safely per contract.
- **Retry bounds and error classification:** never treat every exception as a serialization failure, and never retry infinitely.
- **Observable outcome:** post-commit order/outbox counts are exact; logical side effects are not duplicated even under at-least-once transport delivery.

In Spring, JDBC error `40001` may be wrapped in a `DataAccessException` or transaction manager exception. When testing retries, inspect the **SQLSTATE in the exception cause chain** or matching exception types for your stack rather than brittle error message strings. Alongside `40001`, PostgreSQL uses SQLSTATE `40P01` for deadlocks; retry policies should reflect error class and business safety.

### `@Retryable` and `@Transactional` Cannot Be Combined Arbitrarily

When using Spring Retry, advice ordering and transaction boundaries matter: retries must open a **fresh transaction** for each attempt after rollback. Retrying **inside an already broken transaction** just repeats work in an invalid state. Order retry/transaction boundaries properly for your architecture and verify by forcing conflicts against real PostgreSQL.

## 14. Isolation and Data Observed Across Multiple Systems

A PostgreSQL transaction does not automatically isolate HTTP stubs, Kafka brokers, or external systems. Take the Orders API:

```mermaid
flowchart LR
    HTTP["POST /orders"] --> SERVICE["OrderService @Transactional"]
    SERVICE --> DB[("PostgreSQL orders")]
    SERVICE --> OUT[("PostgreSQL outbox")]
    OUT -.->|"after commit"| PUB["Outbox publisher"]
    PUB --> K[("Kafka")]
    K --> CONSUMER["Consumer"]
```

In a test proving isolation and atomicity of **orders + outbox**, inspect rows post-commit/rollback on PostgreSQL Testcontainers. In another test proving events are published and consumed, use Kafka Testcontainers, real schemas/serializers, and waits for consumer side effects. Reading an order row under `REPEATABLE READ` does not pull Kafka messages into that same snapshot.

### Is Read-After-Write on an API Necessarily Consistent?

If an application writes to a primary database yet reads from a **read replica**, the replica can lag even after the primary transaction commits. That is a **replication/consistency topology** issue, not just a single connection's isolation level. Likewise, a cache may serve stale values after a DB commit. When testing end-to-end API read-after-write, account for read routing, cache invalidation, and the product's consistency guarantees.

Never claim a distributed system is "serializable" just because its primary database runs at `SERIALIZABLE` isolation.

## 15. Designing an Isolation Integration Test Matrix by Risk

Before writing a test, state the exact **invariant or observable behavior** the business needs. You do not have to force a DBMS to exhibit every textbook anomaly; on PostgreSQL, some anomalies are prevented by the chosen isolation level's implementation.

| Goal | Transactions and data | Coordination | Oracle |
|---|---|---|---|
| Dirty reads prevented | T2 updates **uncommitted**; T1 reads | Keep T2 open while T1 SELECTs | T1 **does not see** dirty row on PostgreSQL, even with `READ UNCOMMITTED` |
| Non-repeatable read in RC | T1 reads row, T2 updates/commits, T1 reads again | Two connections open concurrently | Value can change 100 → 150 in RC |
| Repeatable read preserves snapshot | Same read/update/read schedule | T1 sets `REPEATABLE READ` before queries | Both reads match, even after T2 commits |
| Phantoms in RC | T1 counts by predicate, T2 inserts/commits | Repeat `COUNT(*) WHERE ...` twice | Row set grows under fresh snapshot |
| No phantoms on PG RR | Same phantom case | T1 holds `REPEATABLE READ` snapshot | Row count does not grow inside T1 |
| Read skew | T1 reads A, T2 transfers A→B/commits, T1 reads B | Order T1's two SELECTs around T2 | RC can see inconsistent sum; RR keeps snapshot |
| Lost update | Two read–modify–write cycles on same row | Two workers read before writing | Detected / no lost update via atomic/locking mechanism |
| Write skew | Two transactions read same predicate, update two different rows | Barrier after reads | RR can violate invariant; SERIALIZABLE must prevent bad final state |
| Serializable retry | Induce conflict so one transaction gets `40001` | Two concurrent transactions, retry fresh transaction | Invariant holds, attempts bounded |
| HTTP → DB isolation | Two requests calling Spring-managed services | Two clients/threads and isolated fixtures | Responses, DB commits, and business invariants all hold |

### Do Not Turn a "Possible" Phenomenon Into an Absolute Assertion

For example, `READ COMMITTED` permits non-repeatable reads, yet if `T2` has not committed before the second read, `T1` still sees the same value. Never assert "the second read is always different" **without coordinating the commit**.

Similarly, when verifying that `SERIALIZABLE` prevents write skew, the key requirement is not "the first transaction always fails," but that **both transactions cannot commit into an invariant-violating final state**. PostgreSQL can choose either one to abort; the winner and order are not necessarily deterministic.

### Negative Tests Must Check for Absence of Side Effects

When stock reservation fails due to conflict, beyond HTTP status/exceptions verify:

- Stock is non-negative and decremented accurately.
- Never two successful orders for one unit of stock.
- Failed transactions leave no partially committed order/outbox rows.
- With retries, the request ID/idempotency key creates no duplicate logical orders or events.

A test asserting only "one request threw an exception" can miss that the final DB state ended up wrong.

## 16. Fixtures, Transactions, and CI: Keeping Concurrency Tests Trustworthy

### Commit Fixtures Before Measuring Isolation

Fixtures must be committed before the first reader transaction begins, unless **reading uncommitted data itself** is the scenario under test. With Testcontainers, use a PostgreSQL image/version matching production and controlled migrations/schemas. Mock repositories or different in-memory databases cannot prove PostgreSQL MVCC/locking behavior.

Use request IDs or account IDs with UUID suffixes for **each scenario**; yet within the same scenario, both transactions must intentionally touch **the same row/predicate** when testing conflicts. If each worker uses a different account in a lost-update test, no conflict is produced to observe.

### Minimizing False Positives and False Negatives

| CI risk | Prevention |
|---|---|
| Two isolation tests share tables/rows | Unique IDs per scenario; destructive schema tests use dedicated containers/schemas |
| Background listeners/publishers mutate measured state | Scope dependencies to goal; enable background workers only when testing them |
| Uncommitted fixtures | Separate setup from observed transactions; ensure setup commits |
| Pool lacks connections | Provision enough JDBC connections for both workers; check pooling and timeouts |
| Sleep timing depends on CI CPU | Use latches/barriers or direct two-connection orchestration |
| Java/JPA session cache hides real snapshots | Read via JDBC or clear/manage EntityManager to hit the DB |
| Test-managed transaction rollback has wrong scope | Avoid `@Transactional` wrapping whole concurrency tests; verify server transactions separately |
| Hung transactions from locks/deadlocks | Timeouts on barriers, Futures, DB statements/locks, and cleanup in `finally` |
| Retry loop creates false green | Bound retries, record attempts/SQLSTATE, and assert final state |
| Relying on implicit default isolation | Set isolation explicitly and verify the active DB engine |
| Container/context cache lifecycle mismatch | Keep containers and Spring contexts aligned; never hit stopped DB endpoints |

**Log diagnostics on failure:** log isolation level, transaction/correlation IDs via safe mechanisms, barrier timestamps, awaiting statements, SQLSTATE, and final row state. Never log tokens or passwords. PostgreSQL error `40P01` indicates deadlock; `40001` indicates serialization failure; both differ from assertion failures due to faulty application math.

### Test Parallelism and Resource Ownership

JUnit can execute multiple methods concurrently, yet that does not replace an in-method concurrency harness inside **one method**. You can run the full suite in parallel if scenarios isolate their own data. When a scenario intentionally tests contention on one row, create a row dedicated to that scenario and share it only between that scenario's two workers.

Never `TRUNCATE` tables used by other tests; for complex transaction/locking cases, a per-class database/container is often simpler. In REST tests, test-thread rollbacks do not clean up data committed by server threads.

## 17. Practice Exercises: Analyzing Schedules and Writing Tests

**Context:** An Inventory service on PostgreSQL has `inventory(sku, stock, version)` and `POST /reservations` taking `requestId`, `sku`, and `quantity`. On success, the service decrements stock and creates a `reservations` row plus an `outbox_events` row in the transaction. A publisher later sends `ReservationCreated` to Kafka.

### Exercise 1 — Classify the Read Phenomenon

Given schedule:

```text
Initially: stock=5, committed.
T1: BEGIN; SELECT stock -> 5
T2: BEGIN; UPDATE inventory SET stock=4; COMMIT
T1: SELECT stock -> ?
T1: COMMIT
```

Answer:

1. What is the value at the question mark when T1 runs under PostgreSQL `READ COMMITTED` vs. `REPEATABLE READ`?
2. Is this schedule a dirty read or a non-repeatable read? Why?
3. If T2 updates **without committing** before the second read, does PostgreSQL show 4 to T1 under `READ UNCOMMITTED`?

**Guided answer:** Because T2 committed, RC can see 4 while RR sees 5; under RC this is a non-repeatable read, not a dirty read. PostgreSQL prevents dirty reads even when `READ UNCOMMITTED` is requested.

### Exercise 2 — Predicates and Phantoms

Suppose `orders(status='PENDING')` has 3 rows. T1 counts, T2 inserts a `PENDING` row and commits, and T1 counts again. Design a test on real PostgreSQL such that:

- Both `SELECT COUNT(*)` queries run in **the same transaction T1**.
- T2 uses a separate connection and **commits** before the second count.
- Each scenario filters by its own `scenario_id` so it never counts rows from other tests.
- Assertions under `READ COMMITTED` and `REPEATABLE READ` reflect the true snapshots.

**Guided answer:** RC sees 3 then 4; PostgreSQL RR sees 3 then 3 if the snapshot was established before T2 committed.

### Exercise 3 — Concurrent Ordering and Stock Invariant

Initially `stock = 1`. Two requests simultaneously try to reserve one item. Compare:

1. Service reads `stock`, computes `stock - 1` in Java, and runs `UPDATE stock = ?` without version checks.
2. Service uses atomic SQL `UPDATE ... SET stock = stock - 1 WHERE stock >= 1 RETURNING stock`.
3. Service uses optimistic locking `version` or `SELECT ... FOR UPDATE` inside a transaction.

Write **two parallel requests** and assert **at most one reservation succeeds**, final stock is 0, and one valid order/outbox exists for the single item. Failures must leave no partial side effects.

**Guided answer:** design 1 suffers races/lost updates without other guards; design 2 checks and decrements in one atomic step; design 3 requires proper conflict/locking handling and possibly contract-defined retries/responses.

### Exercise 4 — Write Skew and `SERIALIZABLE`

Create `doctors(id, on_call)` with two doctors on call. Two concurrent transactions read "2 doctors on call" and try to remove themselves from duty:

- Run under `REPEATABLE READ`; orchestrate both reading before either writes. Explain how 0 on-call doctors can be committed.
- Re-run under `SERIALIZABLE`; prove **two commits cannot both violate the invariant**. Catch SQLSTATE `40001` when PostgreSQL detects the conflict and propose full-transaction retry.
- Evaluate why simply annotating `@Transactional` with default isolation is insufficient.

**Guided answer:** a stable snapshot does not prevent write skew across two distinct rows; PostgreSQL `SERIALIZABLE` uses SSI to abort one transaction and prevent outcomes non-equivalent to any serial schedule.

### Exercise 5 — Analyzing Spring and Kafka Boundaries

A `@Transactional` integration test sends `POST /reservations` via `TestRestTemplate` and then finds the reservation row still exists after the test finishes. Explain why test rollback did not clean up the row, and redesign cleanup and fixtures. In a second test, the publisher sends `ReservationCreated` to Kafka; design assertions proving **the consumer processed the event** rather than merely confirming the outbox row exists.

**Guided answer:** the HTTP server runs on its own thread/transaction; clean up using unique request IDs or dedicated DBs. Testing the consumer requires a real broker, serialization, and awaiting side effects keyed by event ID.

## 18. Review Checklist for an Isolation Integration Test

- [ ] Stated the exact **business invariant** or read phenomenon to prove.
- [ ] Distinguished the SQL standard from **PostgreSQL**'s real semantics, especially `READ UNCOMMITTED` and `REPEATABLE READ`.
- [ ] Both transactions use **two truly independent connections/transaction contexts**.
- [ ] Isolation is configured before snapshot-establishing SQL statements execute.
- [ ] Fixtures are committed before the experiment, except for intentional dirty-read scenarios.
- [ ] Read/write/commit schedules are coordinated via explicit ordering or bounded barriers.
- [ ] Did not rely on arbitrary `Thread.sleep` to claim concurrency occurred.
- [ ] Oracle observes **read values and final state**, not merely annotations or exceptions.
- [ ] When using JPA, excluded first-level cache interference where DB snapshots must be observed.
- [ ] Tested business invariants for `lost update`/`write skew` when those risks apply.
- [ ] When using `SERIALIZABLE`, handled `40001` with rollback and bounded **full-transaction** retries.
- [ ] Did not emit external non-DB side effects multiple times across retry attempts without outbox/idempotency.
- [ ] Accounted properly for Spring proxies, propagation, and thread boundaries when using `@Transactional`.
- [ ] HTTP tests never confuse test-thread rollback with server-transaction rollback.
- [ ] Testcontainers uses the right DB engine/schema, isolated data, and Spring context-compatible lifecycles.
- [ ] Cleanup and timeouts remain safe when workers, SQL statements, or containers fail.
- [ ] PASS/FAIL results are independent of other tests' execution order and include SQLSTATE/correlation logs for diagnosis.

**Conclusion:** Isolation levels determine how concurrent transactions **observe and affect** database state, yet no isolation level replaces business invariant design. In PostgreSQL, `READ COMMITTED` can see different snapshots across two statements, `REPEATABLE READ` preserves a snapshot yet still permits write skew, and `SERIALIZABLE` can abort transactions with serialization failures. Good integration tests create **two real transactions, a controlled execution schedule, and an oracle grounded in committed data**. Combined with proper Spring transaction boundaries, Testcontainers, isolated fixtures, and cleanup, concurrency bugs that only appear under load become reliably detectable in CI.
