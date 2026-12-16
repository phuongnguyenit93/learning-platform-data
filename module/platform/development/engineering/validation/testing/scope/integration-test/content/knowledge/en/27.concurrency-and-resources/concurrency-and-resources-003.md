# Testing Lost Updates, Lock Contention, and Atomic Updates

## 1. Context: Sequential Tests Pass While Parallel Execution Corrupts Data

In the **Concurrency and Resources** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we design integration tests to verify real interactions across API, service, database, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a reliable CI test suite.

Suppose a service manages loyalty points. Initially Alice's account has 100 points. Two concurrent requests both add 10 points:

```text
Alice's account: 100
Request A: +10
Request B: +10
Final expectation: 120
```

An implementation that reads the value and computes in Java can lead to:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    participant DB as PostgreSQL
    A->>DB: SELECT balance -> 100
    B->>DB: SELECT balance -> 100
    A->>A: newBalance = 110
    B->>B: newBalance = 110
    A->>DB: UPDATE balance = 110; COMMIT
    B->>DB: UPDATE balance = 110; COMMIT
    Note over DB: Final = 110 instead of 120
```

This is a **lost update**: two valid business changes occur, yet one overwrites the other. If a test simply calls `addPoints(10)` sequentially twice, the result is usually 120 and the bug goes undetected.

Beyond lost updates, a system can encounter:

- Two transactions buying the last unit of inventory simultaneously, resulting in overselling.
- One transaction holding a row lock too long, causing another transaction to time out.
- Two transactions locking rows in opposite orders, creating a **deadlock**.
- A transaction failing mid-way through multiple UPDATEs while earlier changes still commit due to a broken transaction boundary.
- Optimistic locking detecting a conflict, yet the exception is swallowed and HTTP 200 is returned.
- Retrying the entire operation after `40001`/`40P01` sends an email or payment twice when external side effects are not idempotent.
- Tests sharing a transaction/connection or failing to coordinate transaction timing, mistaking sequential execution for a concurrency test.

**Learning objective:** deterministically reproduce races, explain PostgreSQL MVCC/isolation effects, compare atomic SQL updates with optimistic/pessimistic locking, test lock waits/timeouts/deadlocks and rollbacks, and design a stable JUnit + Spring TestContext + PostgreSQL Testcontainers suite.

> **Principle:** concurrency testing must force **real operations to contend on the same resource**, observe **committed** state, and prove the business invariant. Never infer that two transactions actually overlapped merely because two threads were created.

## 2. Distinguishing Concurrency Phenomena

| Phenomenon | Short Description | Key Invariant |
| --- | --- | --- |
| **Lost update** | Two transactions read the same old value and write computed results; the later write overwrites the earlier | No accepted update is lost. |
| **Dirty read** | Reading uncommitted data from another transaction | Never trust data that may roll back; PostgreSQL never exhibits dirty reads even under READ UNCOMMITTED. |
| **Non-repeatable read** | Reading the same row twice in one transaction yields different values after another transaction commits | Snapshot/read semantics must match the contract. |
| **Phantom/read anomaly** | Query results matching a predicate change due to inserted/modified/deleted rows | Guard aggregate conditions when needed, e.g., quota or seat count. |
| **Write skew** | Two transactions read the same aggregate rule and then update different rows, breaking the invariant | Appropriate locks/check constraints/serialization required. |
| **Lock contention** | Two transactions contend for the same row/table lock; one must wait | Finite timeout; do not hold locks too long. |
| **Deadlock** | Transactions wait in a cycle for each other's resources | One transaction aborts; safe/bounded retry. |
| **Atomicity violation** | A business operation comprises multiple updates but only part commits | Either all DB changes commit together or all roll back. |
| **Duplicate side effect** | Retrying a transaction sends notifications/payments multiple times | Outbox/idempotency needed at external-to-DB boundaries. |

Different phenomena require different **test oracles**. A test ending with the right balance does not prove deadlocks cannot occur; a test receiving a lock timeout does not prove updates aren't lost when both requests succeed.

### 2.1. Separating Safety and Liveness

**Safety** is what must never happen: negative stock, lost points, a transfer that debits without crediting, or two people booking the same unique seat.

**Liveness** is what the system must make progress toward: requests do not hang indefinitely, transaction timeouts return reasonable responses, and retries after deadlocks eventually finish or return a deterministic error.

To verify safety, assert **the final data invariant** and the outcome of **each operation**, not just thread counts. To verify liveness, put finite deadlines on futures, locks, and tests; a test timeout alone does not prove the system deadlocked permanently.

## 3. How Do PostgreSQL MVCC and Isolation Levels Affect Outcomes?

PostgreSQL uses **MVCC – Multi-Version Concurrency Control**. Ordinary reads and writes follow different visibility/locking rules; you cannot glance at `@Transactional` and conclude lost updates are prevented.

### 3.1. READ COMMITTED – The Common Default

In PostgreSQL `READ COMMITTED`:

- Each ordinary statement reads committed data from a snapshot taken when the statement starts.
- Two transactions can both `SELECT balance` and see 100.
- When both execute `UPDATE account SET balance = 110`, the second transaction may have to **wait on the row lock** until the first commits.
- After waiting, if the UPDATE still sets a **precomputed value** of 110, the final result can be **110**—a lost update.
- Conversely, `UPDATE account SET balance = balance + 10` evaluates using the row value after locking/rechecking, so both additions can produce 120.

This is the decisive distinction: **PostgreSQL prevents two UPDATEs from modifying the same row truly simultaneously, but does not automatically fix stale read–modify–write logic in the application**.

### 3.2. REPEATABLE READ and SERIALIZABLE Are Not “Just Retry and Done”

In PostgreSQL, `REPEATABLE READ` uses a transaction-wide snapshot and rejects updating a row modified by another transaction since the snapshot, returning a serialization error such as `SQLSTATE 40001`. `SERIALIZABLE` additionally detects schedules that cannot be validly serialized, aborting a transaction with `40001`.

**Consequence:** a lost-update test designed to show **both committing with a wrong final value** must explicitly use `READ COMMITTED` to reproduce that bug on PostgreSQL; switching to `REPEATABLE READ` or `SERIALIZABLE` may make one side fail instead of silently overwriting. That does not mean the business flow is right: the application must decide whether to retry or return a conflict, and ensure retries do not duplicate side effects.

### 3.3. Comparison Table by Testing Objective

| Update Style | READ COMMITTED (PostgreSQL) | REPEATABLE READ/SERIALIZABLE (PostgreSQL) | Test Should Assert |
| --- | --- | --- | --- |
| `SELECT` then `UPDATE balance = staleValue` | Can lose update if both commit | One transaction may abort on conflict | Final balance and count of successful operations. |
| `UPDATE balance = balance + delta` | Two updates on same row serialized via row lock | May require retry on snapshot conflict | Sum of deltas from committed updates is preserved. |
| `UPDATE ... WHERE version = expected` | One updates 1 row, other updates 0 rows | May raise serialization failure instead of 0 rows on certain schedules | No overwrite; explicit conflict. |
| `SELECT ... FOR UPDATE` then compute | Second waits/times out and reads post-lock value | May raise serialization error depending on snapshot/isolation | Mutual exclusion and no unbounded lock hold. |
| Two updates on two rows sharing predicate | Can cause write skew | SERIALIZABLE can abort invalid schedule | Aggregate invariant protected. |

**Do not equate isolation level names across DBMSs.** PostgreSQL and MySQL/InnoDB differ in details; H2/in-memory DBs are not reliable substitutes for PostgreSQL lock semantics. If production runs PostgreSQL, PostgreSQL Testcontainers adds major value.

## 4. Choosing the Right Evidence: Statement, Transaction, or API Result?

```mermaid
flowchart LR
    API["HTTP request / JUnit caller"] --> S["Spring service"]
    S --> TX["Transaction boundary"]
    TX --> JDBC["JPA / JDBC"]
    JDBC --> PG[("PostgreSQL Testcontainers")]
    PG --> OBS["New connection/transaction observes commit"]
    OBS --> ASSERT["Invariant + operation result + SQLState"]
```

| Observation Target | Proves | Does Not Prove |
| --- | --- | --- |
| Row count of `UPDATE` | A SQL statement modified/didn't modify expected rows | Entire transaction committed, or API responded properly. |
| `OptimisticLockingFailureException` | Conflict was recognized by framework | Post-rollback data is clean if not queried outside transaction. |
| Query on new connection after both futures finish | Committed DB state of transactions | HTTP mapping, outbox/messaging correctness. |
| MockMvc/real HTTP 409 Conflict | API detects and maps conflicts | Production SQL locks/constraints work if repository is mocked. |
| Query outbox/event ledger | DB recorded event intent in transaction | Broker/external consumer processed it. |
| Query resource pool metrics | Connections/threads leaked or not within test window | All future schedules are safe. |

If the requirement is to prove lost updates in the service and PostgreSQL, **do not mock the repository**. If the requirement is solely mapping `DataIntegrityViolationException` to HTTP 409, a web-layer test may suffice; not every test case needs a container.

### 4.1. Baseline Conditions for Genuine Parallel Execution

1. At least two independent **threads or requests** running concurrently.
2. Each thread uses its **own transaction/connection**, never sharing an `EntityManager` or `Connection`.
3. Fixture data is **committed before both workers start**.
4. Use `CountDownLatch`/`CyclicBarrier` to pinpoint the read/lock/update step.
5. Each operation has a deadline; `finally` releases latches/worker pools.
6. After both transactions finish, query from a fresh transaction to verify final state.

Never spawn two threads and invoke a helper that is `synchronized` on the same instance before hitting the DB: the test can accidentally serialize the exact concurrency under test.

## 5. Anti-Pattern: Putting `@Transactional` Directly on the JUnit Test Method

A misleading example:

```java
@Transactional
@Test
void supposedlyConcurrentTest() {
    jdbc.update(
        "INSERT INTO wallets(id, balance, version) VALUES (?, 100, 0)",
        walletId);
    // Run two threads to update walletId ...
}
```

Spring TestContext opens a transaction bound to the test-runner thread. Rows inserted inside that test transaction may **remain uncommitted**, so other threads on separate connections **cannot see the row**. After the test ends, the default rollback can also mask whether a worker actually committed.

**Proper practice for cross-thread concurrency tests:** omit outer `@Transactional` on the test method; seed fixtures via JDBC auto-commit or a short committed transaction; give each worker an independent transaction via a Spring bean/`TransactionTemplate`; verify post-commit state; clean up by owned IDs.

If testing code that manages transactions explicitly with `TestTransaction`, call `flagForCommit`/`end` before starting threads, understanding that committed data will **not** auto-roll back at teardown.

## 6. Test Schema: Wallet, Stock, and Transfer

Three business scenarios:

- **Wallet:** two +10 point additions must not lose one addition.
- **Stock:** two buyers of the last unit cannot both succeed when stock is 1.
- **Transfer:** moving points from wallet A to B must debit and credit within **one transaction**; never half-commit.

PostgreSQL schema for this lesson:

```sql
CREATE TABLE wallets (
    id UUID PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE stock_items (
    sku VARCHAR(100) PRIMARY KEY,
    quantity BIGINT NOT NULL CHECK (quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE transfers (
    transfer_id UUID PRIMARY KEY,
    source_wallet UUID NOT NULL REFERENCES wallets(id),
    target_wallet UUID NOT NULL REFERENCES wallets(id),
    amount BIGINT NOT NULL CHECK (amount > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('COMPLETED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Constraints are **DB safety nets**, not replacements for transactional algorithms. `CHECK(balance >= 0)` blocks negative balances from being persisted, yet does not stop a lost update leaving `balance = 110` instead of `120`; wrong data is still non-negative. `UNIQUE transfer_id` prevents reprocessing the same transfer identity, yet if a retry generates a new transfer ID it can still debit twice.

### 6.1. Fixtures Must Differ per Test

```text
Test 1: walletId = UUID.randomUUID()
Test 2: walletId = UUID.randomUUID()
Test 3: sku = "sku-" + UUID.randomUUID()
Test 4: transferId = UUID.randomUUID()
```

Never hardcode `wallet-1` when tests run in parallel against a shared container; an earlier test's transaction may still hold a lock or leave state behind. Each test owns only the IDs it created and cleans up cleanly after all worker futures finish.

### 6.2. Why Use `BIGINT` Instead of `double`?

Money/points can be represented in smallest integer units (`minor units`). `double` introduces floating-point rounding errors unrelated to concurrency; a lost-update test needs a deterministic expected result. For real monetary amounts, consider `NUMERIC/BigDecimal` and explicit rounding rules. Do not pick data types that obscure the bug's source.

## 7. Spring Boot + PostgreSQL Testcontainers Test Harness

Code examples in Sections 7–12 use JUnit Jupiter, Spring Boot Test, Spring JDBC, TransactionTemplate, AssertJ, and PostgreSQL Testcontainers. The project must have the Section 6 migrations/schema (Flyway/Liquibase or equivalent test setup) and compatible dependencies. Java snippets can be organized into classes/source files per standard Java conventions.

### 7.1. Container and Real DataSource

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest(properties =
        "spring.datasource.hikari.maximum-pool-size=6")
@Testcontainers
class WalletConcurrencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager txManager;

    TransactionTemplate readCommittedTransaction() {
        TransactionTemplate template =
                new TransactionTemplate(txManager);
        template.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        template.setIsolationLevel(
                TransactionDefinition.ISOLATION_READ_COMMITTED);
        return template;
    }

    UUID newWallet(long balance) {
        UUID id = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO wallets(id, balance, version)
                VALUES (?, ?, 0)
                """, id, balance);
        return id;
    }

    long balance(UUID id) {
        Long value = jdbc.queryForObject(
                "SELECT balance FROM wallets WHERE id = ?",
                Long.class, id);
        return java.util.Objects.requireNonNull(value);
    }

    long version(UUID id) {
        Long value = jdbc.queryForObject(
                "SELECT version FROM wallets WHERE id = ?",
                Long.class, id);
        return java.util.Objects.requireNonNull(value);
    }

    // The @Test methods below can be placed in this class.
}
```

**Assumption:** the Spring Boot application loads the datasource/transaction manager and schema via real migrations. If the project enables background jobs at startup, test config must isolate them so schedulers/consumers do not mutate the same tables. Never annotate `WalletConcurrencyIT` with `@Transactional`.

### 7.2. Do Not Drag the Entire Kafka/API Stack Into a Simple Wallet Test

For lost updates, the key boundary is **JDBC/transaction/PostgreSQL**; adding Kafka, Redis, and HTTP stubs slows CI without helping prove two SQL updates contend. When the API must map conflicts to HTTP 409 or a transfer requires an outbox, write broader tests specifically at those boundaries.

### 7.3. Use Defined Isolation and Database Clocks

PostgreSQL `READ COMMITTED` is commonly the default, yet integration tests should declare it explicitly when outcomes depend on isolation. In `TransactionTemplate` we set `ISOLATION_READ_COMMITTED`. When executed on the same thread without an active outer transaction, each `execute(...)` starts a new transaction; when executed on different threads, Spring transaction contexts are thread-managed and never shared automatically.

## 8. Deterministically Reproducing Lost Updates

First, we **deliberately test a buggy implementation** to observe the race. A bug-discovery exercise can assert final = 110 and explicitly label it a **bug demonstration**, not a production expectation. Once fixed, the acceptance test must require final = 120.

### 8.1. Helper Running Two Workers on Independent Threads

Place the following helper in `WalletConcurrencyIT`:

```java
import java.util.List;
import java.util.concurrent.*;

private <T> List<T> runTwo(
        Callable<T> first,
        Callable<T> second) throws Exception {

    ExecutorService pool = Executors.newFixedThreadPool(2);
    try {
        Future<T> a = pool.submit(first);
        Future<T> b = pool.submit(second);

        T resultA = a.get(30, TimeUnit.SECONDS);
        T resultB = b.get(30, TimeUnit.SECONDS);
        return List.of(resultA, resultB);
    } finally {
        pool.shutdownNow();
        if (!pool.awaitTermination(
                10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Worker threads did not stop");
        }
    }
}
```

Both `Callable`s are submitted before the test thread calls `Future#get`, so sequential `get` calls **do not** force the two threads' work to run sequentially. Each future has a timeout; `finally` cleans up the executor. If a worker hangs inside a JDBC driver that ignores interrupts, add **database statement/lock timeouts** and test-framework timeouts rather than expecting `shutdownNow` to reliably stop DB commands.

### 8.2. Two Transactions Read the Same Snapshot and Overwrite with Stale Values

```java
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.TimeUnit;

@Test
void demonstratesLostUpdateWhenWritingStaleValue()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier bothHaveRead = new CyclicBarrier(2);

    Callable<Long> unsafeAddTen = () ->
            readCommittedTransaction().execute(status -> {
                long oldBalance = balance(wallet);

                // Every worker has executed SELECT = 100 before
                // any worker is allowed to UPDATE.
                try {
                    bothHaveRead.await(
                            10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                long computed = oldBalance + 10L;
                jdbc.update("""
                        UPDATE wallets
                        SET balance = ?
                        WHERE id = ?
                        """, computed, wallet);
                return oldBalance;
            });

    var reads = runTwo(unsafeAddTen, unsafeAddTen);

    assertThat(reads)
            .containsExactlyInAnyOrder(100L, 100L);
    assertThat(balance(wallet))
            .isEqualTo(110L); // BUG DEMO: should be 120!
}
```

**Why does this test reproduce the bug?**

1. The fixture `balance = 100` is already committed.
2. Transactions A and B both `SELECT` before `bothHaveRead.await`.
3. The barrier requires both reads to complete before either UPDATE begins.
4. Each transaction computes `oldBalance + 10` from the **same value 100**.
5. Under `READ COMMITTED`, two `UPDATE`s on the same row contend for the lock; the second transaction waits for the first to commit, yet still passes the **literal 110**.
6. Both commits succeed, final = 110: one addition is lost.

**This is a regression demonstration for buggy code.** Never keep a production acceptance test asserting “final 110” as a sign of correctness. After fixing, change the oracle to 120 and run against real service logic.

### 8.3. Why Is `Thread.sleep(100)` Not the Way to Reproduce a Race?

If you only write:

```java
Thread a = new Thread(() -> unsafeAddTen(wallet));
Thread b = new Thread(() -> unsafeAddTen(wallet));
a.start();
Thread.sleep(100);
b.start();
```

scheduling can let A commit before B reads, yielding final = 120 and hiding the bug. `CyclicBarrier` pins **the exact overlap point**: both already read the old value before updating. This is **controlled interleaving**, not “trying to generate load pressure” with lots of threads.

### 8.4. Two Successful Commits with a Wrong Final Value Is a Stronger Signal Than an Exception

Lost updates under this read–modify–write pattern do not necessarily throw an exception. A test asserting only “neither future throws” will stay green even when the final value is wrong. Assert:

```text
Initial = 100
Accepted operations = [+10, +10]
Committed expected = 100 + 10 + 10 = 120
Actual = 110 -> lost update
```

In workflows with deposits and withdrawals, also inspect ledger totals and individual operation IDs to distinguish a validly rejected operation from one that reported success yet got overwritten.

## 9. Fix 1: Atomic SQL Update

For simple quantity additions/subtractions, an often effective approach is **pushing the calculation into a single UPDATE statement on the database itself**:

```sql
UPDATE wallets
SET balance = balance + :delta,
    version = version + 1
WHERE id = :walletId;
```

Under PostgreSQL `READ COMMITTED`, updates to the same row are coordinated by row locks. When the second transaction updates, the expression `balance + delta` evaluates against the appropriate updated row value rather than a stale `oldBalance` literal in Java.

### 9.1. Integration Test: Both Point Additions Preserved

```java
@Test
void atomicSqlIncrementPreservesBothUpdates()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier startUpdates = new CyclicBarrier(2);

    Callable<Integer> increment = () ->
            readCommittedTransaction().execute(status -> {
                try {
                    startUpdates.await(
                            10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                return jdbc.update("""
                        UPDATE wallets
                        SET balance = balance + 10,
                            version = version + 1
                        WHERE id = ?
                        """, wallet);
            });

    assertThat(runTwo(increment, increment))
            .containsExactlyInAnyOrder(1, 1);

    assertThat(balance(wallet)).isEqualTo(120L);
    assertThat(version(wallet)).isEqualTo(2L);
}
```

**Three-part oracle:** each operation has affected row count = 1, final balance = 120, and version = 2. Checking only balance can miss a retried failure or an out-of-sync version update.

### 9.2. For Subtraction, Use Conditional Atomic Update

Suppose stock is 1 and two requests buy one unit each. Do not read `quantity`, check in Java, and write the result:

```java
if (readQuantity(sku) >= 1) {
    setQuantity(sku, readQuantity(sku) - 1);
}
```

Two requests reading 1 both believe stock exists. Safer SQL:

```sql
UPDATE stock_items
SET quantity = quantity - 1,
    version = version + 1
WHERE sku = :sku
  AND quantity >= 1;
```

**Interpreting affected rows:**

- `1` means one transaction successfully deducted stock.
- `0` means insufficient stock or missing SKU; the service must distinguish them per contract if needed.
- Every response reporting a successful purchase must correspond to **a committed successful update**, not merely a prior inventory check.

### 9.3. Integration Test: Only One Buyer Gets the Last Unit

In `WalletConcurrencyIT` or an equivalent test class:

```java
@Test
void lastStockUnitCanBeBoughtOnlyOnce()
        throws Exception {

    String sku = "sku-" + UUID.randomUUID();
    jdbc.update("""
            INSERT INTO stock_items(sku, quantity, version)
            VALUES (?, 1, 0)
            """, sku);

    CyclicBarrier start = new CyclicBarrier(2);

    Callable<Integer> purchaseOne = () ->
            readCommittedTransaction().execute(status -> {
                try {
                    start.await(10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                return jdbc.update("""
                        UPDATE stock_items
                        SET quantity = quantity - 1,
                            version = version + 1
                        WHERE sku = ? AND quantity >= 1
                        """, sku);
            });

    assertThat(runTwo(purchaseOne, purchaseOne))
            .containsExactlyInAnyOrder(1, 0);

    Long finalStock = jdbc.queryForObject(
            "SELECT quantity FROM stock_items WHERE sku = ?",
            Long.class, sku);
    assertThat(finalStock).isZero();
}
```

In PostgreSQL `READ COMMITTED`, when the second transaction resumes after the row lock, it re-evaluates the condition against the updated row; `quantity >= 1` evaluates to false once quantity is 0, so it updates 0 rows. The invariant is **no oversell**, not necessarily **both requests succeed**.

### 9.4. Atomic SQL Is Not Magic for Every Business Rule

`UPDATE balance = balance + delta` fits independent increments. For complex decisions spanning multiple rows (e.g., “only allow withdrawal if total across grouped accounts exceeds a limit”), a single-row UPDATE may **not protect the cross-row invariant**. You need DB constraints, ordered locks, or SERIALIZABLE/retry matching the real transaction model.

**Conclusion:** atomic updates eliminate lost updates on the modified row, but do not automatically solve write skew, request idempotency, multi-resource atomicity, or HTTP side effects.

## 10. Fix 2: Compare-and-Swap Using Version

When the business must fetch an object, compute multiple fields, or update by version, use **optimistic concurrency control (OCC)** with `version`.

```text
Read: (balance=100, version=0)
Decide: new balance=110
Write:
    UPDATE ... SET balance=110, version=1
    WHERE id=? AND version=0
```

If another transaction already incremented version from 0 to 1, the UPDATE returns **0 affected rows**. The application must **detect** this and decide whether to return a conflict or retry **the entire operation on a fresh snapshot**.

### 10.1. Compare-and-Swap SQL

```sql
UPDATE wallets
SET balance = :newBalance,
    version = version + 1
WHERE id = :walletId
  AND version = :expectedVersion;
```

Under `READ COMMITTED`, two transactions passing `expectedVersion = 0` contend for the row lock. One update succeeds and bumps version; the other resumes, sees the version predicate fail, and updates 0 rows. There is no silent lost update; **one request may receive a conflict**.

### 10.2. Integration Test: Two Writers on the Same Version, One Wins

```java
record WalletSnapshot(long balance, long version) {}

WalletSnapshot snapshot(UUID wallet) {
    return jdbc.queryForObject("""
            SELECT balance, version
            FROM wallets
            WHERE id = ?
            """,
            (rs, rowNum) -> new WalletSnapshot(
                    rs.getLong("balance"),
                    rs.getLong("version")),
            wallet);
}

@Test
void compareAndSwapRejectsStaleWriter()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier bothRead = new CyclicBarrier(2);

    Callable<Integer> casAddTen = () ->
            readCommittedTransaction().execute(status -> {
                WalletSnapshot original = snapshot(wallet);

                try {
                    bothRead.await(10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }

                return jdbc.update("""
                        UPDATE wallets
                        SET balance = ?,
                            version = version + 1
                        WHERE id = ? AND version = ?
                        """,
                        original.balance() + 10,
                        wallet,
                        original.version());
            });

    assertThat(runTwo(casAddTen, casAddTen))
            .containsExactlyInAnyOrder(1, 0);

    assertThat(balance(wallet)).isEqualTo(110L);
    assertThat(version(wallet)).isEqualTo(1L);
}
```

**Why is final = 110 not a lost-update bug here?** Because only **one** operation was accepted, and the second operation was **explicitly rejected** via affected rows = 0. If the service reported both requests succeeded even though one CAS returned 0, *that* would be a bug. If the business requires both additions to succeed, the service must retry the losing operation on the new version or use an atomic increment.

### 10.3. Return Conflict or Retry?

| Operation Type | Appropriate Strategy | What to Test |
| --- | --- | --- |
| User form update based on snapshot | HTTP 409/412 + current version | Client knows change wasn't applied; no fake 200. |
| Independent point addition | Atomic SQL or bounded CAS retry | Both accepted operations are ultimately applied. |
| Multi-field document edit | OCC and report conflict for user merge | Never overwrite another user's edits. |
| Payment / external-to-DB side effect | Retry with clear idempotency/outbox | Never send a second payment request due to transaction retry. |

Do not retry by repeatedly submitting the same `newBalance=110` and `expectedVersion=0`; it will always fail once version changes. Proper retry requires **re-reading the snapshot, recomputing the business decision, and retrying CAS** with bounded attempts and backoff.

### 10.4. Do Not Swallow a 0-Row CAS Result

```java
int updated = jdbc.update(casSql, ...);
if (updated != 1) {
    throw new OptimisticLockingFailureException(
            "Wallet was modified concurrently");
}
```

This Spring DAO exception can be mapped to HTTP 409 or a domain conflict per contract. In a JPA transaction, optimistic conflicts are often thrown at `flush`/commit; the service must handle them outside a rollback-only transaction rather than trying to “fix it up” inside the failed persistence context.

## 11. Optimistic Locking in Spring Data JPA with `@Version`

JPA provides built-in optimistic locking when an entity declares `@Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.UUID;

@Entity
@Table(name = "wallets")
public class WalletEntity {

    @Id
    private UUID id;

    private long balance;

    @Version
    private long version;

    protected WalletEntity() {
    }

    public long getBalance() {
        return balance;
    }

    public long getVersion() {
        return version;
    }

    public void addPoints(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                    "amount must be positive");
        }
        balance = Math.addExact(balance, amount);
    }
}
```

In this example:

- The entity maps to table `wallets` with `id`, `balance`, `version`; if using Spring Data JPA, declare a corresponding repository.
- When the entity is updated during JPA flush, the provider generates SQL checking the current version and incrementing it; exact SQL depends on provider/version.
- When the version has been changed by another transaction, JPA/Hibernate detects an optimistic conflict and throws an appropriate exception, typically translated by Spring into `OptimisticLockingFailureException` or `ObjectOptimisticLockingFailureException`.
- **Do not** use `@Version` and then write native bulk updates ignoring the version if you still want OCC. Bulk JPQL/SQL updates can bypass JPA entity version checking unless handled manually.

A repository:

```java
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface WalletJpaRepository
        extends JpaRepository<WalletEntity, UUID> {
}
```

Service:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WalletJpaService {

    private final WalletJpaRepository wallets;

    public WalletJpaService(WalletJpaRepository wallets) {
        this.wallets = wallets;
    }

    @Transactional
    public void addPoints(UUID id, long amount) {
        WalletEntity wallet = wallets.findById(id)
                .orElseThrow();
        wallet.addPoints(amount);
        // Hibernate dirty checking + @Version on flush/commit.
    }
}
```

### 11.1. When Does the Exception Surface?

JPA mutates entities in the persistence context; SQL UPDATE may **not be sent immediately** when a setter runs. Optimistic conflicts may appear upon:

- `EntityManager.flush()` or `repository.flush()`;
- a query requiring a pre-flush;
- transaction commit at the end of the `@Transactional` method.

Therefore:

```java
wallet.addPoints(10);
assertThat(wallet.getBalance()).isEqualTo(110);
```

proves neither that UPDATE committed nor that another writer didn't overwrite it. The test must end the transaction, catch failures from the transaction boundary, and re-query with a fresh persistence context/connection to avoid first-level cache returning uncommitted state.

### 11.2. Designing a JPA `@Version` Integration Test

A proper test must force both transactions to load the entity at version 0 **before** either flushes:

```text
Given: Wallet(id=X, balance=100, version=0)
T1:     JpaRepository.findById(X) -> entity(version=0)
T2:     JpaRepository.findById(X) -> entity(version=0)
Gate:   release both transactions after successful reads
T1/T2: entity.addPoints(10); EntityManager.flush(); commit
Then:  one transaction succeeds;
       the other reports optimistic conflict
       (or serialization failure depending on isolation);
       final balance=110, version=1
       if only one operation is accepted.
```

For controlled reproduction, use a **test-only hook after `findById`** or two independent `TransactionTemplate`/`EntityManager` instances; avoid putting `CountDownLatch` in a production domain service. **Never share the same `EntityManager` across two threads**, as JPA EntityManager is not thread-safe.

When integrating JPA, verify:

1. The exception is translated into `409 Conflict` or an appropriate domain error; never report success.
2. The losing transaction rolled back without writing partial audit/outbox rows in the same DB transaction.
3. On retry, the next attempt **loads a fresh entity** in a new transaction/context rather than reusing a stale managed entity.
4. For external side effects, emit them only post-commit via outbox or guard with idempotency; never send before knowing JPA flush/commit succeeded.

### 11.3. Why Not Just Use `saveAndFlush` to “Fix” Lost Updates?

`saveAndFlush` forces an earlier flush, but does not establish a business-version policy. Without `@Version`, a stale entity can still overwrite changed fields; with `@Version`, flushing may surface conflicts earlier yet **does not automatically retry properly**. Never reorder `save`/`flush` calls and claim concurrency safety without a parallel integration test.

## 12. Fix 3: Pessimistic Locking – `SELECT ... FOR UPDATE`

For read–modify–write operations needing a row locked before calculation:

```sql
BEGIN;

SELECT balance
FROM wallets
WHERE id = :walletId
FOR UPDATE;

-- Compute in application after owning the row lock.
UPDATE wallets
SET balance = :newBalance,
    version = version + 1
WHERE id = :walletId;

COMMIT;
```

Under `READ COMMITTED`, transaction B requesting `SELECT ... FOR UPDATE` on a row locked by A will **wait until A commits/rolls back** (absent NOWAIT/SKIP LOCKED/timeout policies). After acquiring the lock, B reads the updated state and computes from the new balance, so two additions can reach 120.

**Critical condition:** `SELECT FOR UPDATE` and `UPDATE` must be inside the **same transaction/connection**. If `SELECT FOR UPDATE` runs in a transaction that commits before Java finishes computing, the lock is released and no longer protects the update.

### 12.1. Service with `TransactionTemplate`

```java
long lockAndAdd(UUID walletId, long delta) {
    return readCommittedTransaction().execute(status -> {
        Long current = jdbc.queryForObject("""
                SELECT balance
                FROM wallets
                WHERE id = ?
                FOR UPDATE
                """, Long.class, walletId);
        if (current == null) {
            throw new IllegalArgumentException("Wallet missing");
        }

        long updated = Math.addExact(current, delta);
        jdbc.update("""
                UPDATE wallets
                SET balance = ?,
                    version = version + 1
                WHERE id = ?
                """, updated, walletId);
        return updated;
    });
}
```

This illustrative method belongs in `WalletConcurrencyIT`/a test service that already has `jdbc` and `readCommittedTransaction`; it **should not** be used for every read, since row locks reduce concurrency. With multiple rows, lock in a stable order to reduce deadlocks.

### 12.2. JPA Pessimistic Lock

If using Spring Data JPA:

```java
import java.util.Optional;
import java.util.UUID;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface WalletJpaRepository
        extends JpaRepository<WalletEntity, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select w from WalletEntity w where w.id = :id")
    Optional<WalletEntity> findForUpdate(
            @Param("id") UUID id);
}
```

This **extends** the repository from Section 11 (do not create duplicate interfaces in source). Inside a `@Transactional` service, call `findForUpdate`, compute, and flush. Exact SQL/lock hints depend on the JPA provider; to confirm PostgreSQL actually uses `FOR UPDATE` in the right place, test behavior with **two competing transactions**, rather than just reading the `@Lock` annotation.

### 12.3. Pessimistic Locking: Pros and Cons

Pros:

- Prevents stale read–modify–write if the row is locked prior to computation.
- Easy to express rules needing exclusive modification of a row within a transaction.
- Can avoid frequent retry conflicts on hot rows under some workloads.

Cons:

- Other transactions must wait, increasing latency and risk of connection pool exhaustion.
- Locking multiple rows in inconsistent order causes deadlocks.
- Long locks hurt throughput; never hold locks across HTTP/Kafka/network calls.
- A `SELECT FOR UPDATE` on a non-existent row **does not** lock “a gap” like an insert mutex in PostgreSQL `READ COMMITTED`; a unique constraint or predicate-appropriate lock is needed.

For simple additions, `UPDATE balance=balance+10` typically uses less code and holds locks shorter than lock-read-compute-update. **Choose the solution to fit the invariant** instead of assuming pessimistic is always better than optimistic.

## 13. Testing Row Lock Conflicts with `NOWAIT`

Suppose transaction A holds a lock on wallet X. Transaction B requests `FOR UPDATE NOWAIT`: PostgreSQL **fails immediately** rather than waiting for lock release.

The error typically has `SQLSTATE 55P03 (lock_not_available)`. Spring may translate it into a `DataAccessException` subtype; do not write assertions depending on an exact English driver message.

### 13.1. Helper to Find SQLSTATE in Exception Chains

```java
import java.sql.SQLException;

static boolean hasSqlState(
        Throwable failure, String expected) {
    for (Throwable current = failure;
         current != null;
         current = current.getCause()) {
        if (current instanceof SQLException sql
                && expected.equals(sql.getSQLState())) {
            return true;
        }
    }
    return false;
}
```

SQLSTATE values useful when testing PostgreSQL-specific behavior:

| SQLSTATE | Error Category |
| --- | --- |
| `55P03` | Lock not available: NOWAIT/lock_timeout on PostgreSQL. |
| `40P01` | Deadlock detected. |
| `40001` | Serialization failure; check isolation/retry. |
| `23505` | Unique constraint violation (key collision). |
| `23514` | Check constraint violation. |
| `57014` | Query canceled, e.g., statement timeout. |

When mapping to domain exceptions, never expose SQLSTATE/SQL queries/DB details in public responses; retain root causes and correlation IDs in controlled internal logs.

### 13.2. Test: One Transaction Holds Lock, Other Rejected by NOWAIT

```java
import java.util.concurrent.CountDownLatch;
import org.springframework.dao.DataAccessException;

@Test
void nowaitReportsLockConflictInsteadOfHanging()
        throws Exception {

    UUID wallet = newWallet(100L);
    CountDownLatch lockHeld = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Future<Void> holder = pool.submit(() -> {
            readCommittedTransaction().execute(status -> {
                jdbc.queryForObject("""
                        SELECT balance FROM wallets
                        WHERE id = ? FOR UPDATE
                        """, Long.class, wallet);
                lockHeld.countDown();
                try {
                    if (!release.await(
                            20, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Test lock gate expired");
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
                return null;
            });
            return null;
        });

        assertThat(lockHeld.await(10, TimeUnit.SECONDS))
                .isTrue();

        Future<String> contender = pool.submit(() -> {
            try {
                readCommittedTransaction().execute(status -> {
                    jdbc.queryForObject("""
                            SELECT balance FROM wallets
                            WHERE id = ? FOR UPDATE NOWAIT
                            """, Long.class, wallet);
                    return null;
                });
                return "LOCK_ACQUIRED";
            } catch (DataAccessException error) {
                if (!hasSqlState(error, "55P03")) {
                    throw error;
                }
                return "LOCK_CONFLICT";
            }
        });

        assertThat(contender.get(15, TimeUnit.SECONDS))
                .isEqualTo("LOCK_CONFLICT");
        release.countDown();
        holder.get(15, TimeUnit.SECONDS);

        assertThat(balance(wallet)).isEqualTo(100L);
    } finally {
        release.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                10, TimeUnit.SECONDS)).isTrue();
    }
}
```

**What is proven:** A acquired a real row lock in a separate transaction, B using `FOR UPDATE NOWAIT` hit PostgreSQL error `55P03`, and A released the lock when its transaction finished. Both futures have timeouts; `finally` releases the latch if assertions fail.

**What is not proven:** the full API responds within a specific SLA under normal `FOR UPDATE`; NOWAIT behaves **differently** from blocking waits. Separate tests must cover lock timeout/HTTP mapping.

### 13.3. `SKIP LOCKED` Is Not NOWAIT

`FOR UPDATE SKIP LOCKED` when hitting a locked row typically **skips the row** and may return 0 rows, fitting job-queue patterns. `NOWAIT`, rather than skipping, **errors out** when it cannot acquire the lock.

Example:

```sql
SELECT id FROM wallets
WHERE id = :id
FOR UPDATE SKIP LOCKED;
```

While A holds the lock, B may receive an empty result, **which does not mean the row does not exist**. Never use `SKIP LOCKED` to read a user's balance and conclude “wallet missing” when it's merely lock contention. It fits workers claiming jobs, not every business read.

### 13.4. `lock_timeout`: Bounded Wait Instead of NOWAIT

To cap lock wait duration in PostgreSQL:

```sql
BEGIN;
SET LOCAL lock_timeout = '400ms';
SELECT balance FROM wallets
WHERE id = :id
FOR UPDATE;
COMMIT;
```

`SET LOCAL` applies to the **current transaction** and resets automatically when the transaction ends, preventing settings from leaking to other tests via the connection pool. A test can hold the lock via a latch as in Section 13.2 while B runs `SET LOCAL lock_timeout ...` then `FOR UPDATE`. On lock timeout, PostgreSQL typically returns `55P03`; other errors like statement timeout have different SQLSTATEs, so do not treat every exception as “verified lock timeout”.

Avoid replacing `lock_timeout` with `Thread.sleep(400)`: sleep does not tell the database to cancel the lock wait, so the worker may stay blocked after the test moves on.

## 14. Deadlock: Two Transactions Locking Two Resources in Opposite Order

A **deadlock** occurs when:

```text
T1 holds lock on wallet A, waits for wallet B.
T2 holds lock on wallet B, waits for wallet A.
Neither can proceed unless DB detects the wait cycle.
```

```mermaid
flowchart LR
    T1["Transaction T1"] -->|holding| L1["Row lock A"]
    T1 -->|waiting for| L2["Row lock B"]
    T2["Transaction T2"] -->|holding| L2
    T2 -->|waiting for| L1
```

PostgreSQL includes deadlock detection. When detected, the DB aborts one transaction (typically `SQLSTATE 40P01`) so the other can proceed. **This is the database's recovery mechanism**, not “both operations succeed”. The application must handle retries and transaction rollbacks.

### 14.1. Reproducing a Deadlock with Two Rows and a Barrier

In `WalletConcurrencyIT`, add helper:

```java
private String lockInOrderAndTransfer(
        UUID first,
        UUID second,
        CyclicBarrier afterFirstLock) {

    try {
        return readCommittedTransaction().execute(status -> {
            // Finite safeguard if environment fails to detect/resolve
            // lock as expected; applies only to this transaction.
            jdbc.execute(
                    "SET LOCAL statement_timeout = '12s'");

            jdbc.queryForObject("""
                    SELECT balance FROM wallets
                    WHERE id = ? FOR UPDATE
                    """, Long.class, first);

            try {
                afterFirstLock.await(
                        10, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(e);
            } catch (Exception e) {
                throw new IllegalStateException(e);
            }

            jdbc.queryForObject("""
                    SELECT balance FROM wallets
                    WHERE id = ? FOR UPDATE
                    """, Long.class, second);

            jdbc.update("""
                    UPDATE wallets
                    SET balance = balance - 10
                    WHERE id = ?
                    """, first);
            jdbc.update("""
                    UPDATE wallets
                    SET balance = balance + 10
                    WHERE id = ?
                    """, second);
            return "COMMITTED";
        });
    } catch (org.springframework.dao.DataAccessException error) {
        if (hasSqlState(error, "40P01")) {
            return "DEADLOCK_ABORTED";
        }
        throw error;
    }
}

@Test
void opposingLockOrderCausesOneDeadlockAbort()
        throws Exception {

    UUID a = newWallet(100);
    UUID b = newWallet(100);
    CyclicBarrier bothHoldFirstLock =
            new CyclicBarrier(2);

    var outcomes = runTwo(
            () -> lockInOrderAndTransfer(
                    a, b, bothHoldFirstLock),
            () -> lockInOrderAndTransfer(
                    b, a, bothHoldFirstLock));

    assertThat(outcomes)
            .containsExactlyInAnyOrder(
                    "COMMITTED",
                    "DEADLOCK_ABORTED");

    // Aborted transaction must not leave a half-applied transfer.
    assertThat(balance(a) + balance(b))
            .isEqualTo(200L);
}
```

**Why does the barrier help reproduce it?**

1. T1 locks row A; T2 locks row B.
2. Both report holding their first lock at `bothHoldFirstLock`.
3. Past the barrier, T1 requests B while T2 requests A.
4. PostgreSQL detects the wait cycle and aborts one transaction.
5. The surviving transaction acquires the second lock and commits; the aborted transaction rolls back all its updates.

`statement_timeout` in the test is a **finite safeguard**, not the deadlock trigger. PostgreSQL usually detects deadlocks before the timeout according to `deadlock_timeout`. If the test receives `57014` from statement timeout instead of `40P01`, inspect DB configuration/scheduling and barrier determinism, **never** treating any arbitrary timeout as a proven deadlock.

### 14.2. Reducing Deadlocks: Consistent Lock Ordering

For two wallet IDs, the application can do:

```java
UUID first = a.compareTo(b) <= 0 ? a : b;
UUID second = a.compareTo(b) <= 0 ? b : a;

// Within the same transaction:
// SELECT wallet first FOR UPDATE;
// SELECT wallet second FOR UPDATE;
// Then debit/credit per the actual transfer direction.
```

If **all** transfers lock wallet rows in the same stable order, the A→B / B→A cycle is generally prevented in this two-row pattern. That does not eliminate all deadlocks across indexes, foreign keys, other rows, or other queries; a bounded retry policy is still needed.

**Supplementary test:** run two workers transferring in opposite directions using the same canonical lock order; assert both operations can commit sequentially and total balance is conserved. Do not just fix SQL lock ordering and delete the deadlock test.

### 14.3. Lock Wait vs Deadlock

| State | Wait Topology | Typical Result |
| --- | --- | --- |
| Normal contention | B waits on A for same row; A does not wait on B | B resumes after A commits/rolls back. |
| NOWAIT | B refuses to wait for row held by A | Early `55P03`. |
| Lock timeout | B waits beyond its budget | `55P03` on PostgreSQL. |
| Deadlock | A waits on B and B waits on A | PostgreSQL aborts one side, `40P01`. |
| Statement timeout | SQL statement runs/waits past limit | `57014`; does not automatically mean deadlock. |

In tests/monitoring, distinguishing SQLSTATEs helps fix the real problem: increasing lock timeout does not fix reverse lock ordering; turning a deadlock into random sleeps is not a fix either.

## 15. Atomicity of Multi-Row Transfers

Suppose transferring 30 points from wallet A to wallet B. **Invariant:** total points A+B stays constant if the transaction succeeds; if it fails, both wallets remain at their pre-transaction values.

### 15.1. Service Using One Local Transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WalletTransferService {

    private final JdbcTemplate jdbc;

    public WalletTransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(UUID transferId,
                         UUID source,
                         UUID target,
                         long amount) {
        if (source.equals(target) || amount <= 0) {
            throw new IllegalArgumentException(
                    "Invalid transfer");
        }

        int debited = jdbc.update("""
                UPDATE wallets
                SET balance = balance - ?,
                    version = version + 1
                WHERE id = ? AND balance >= ?
                """, amount, source, amount);
        if (debited != 1) {
            throw new IllegalStateException(
                    "Insufficient funds or missing source");
        }

        int credited = jdbc.update("""
                UPDATE wallets
                SET balance = balance + ?,
                    version = version + 1
                WHERE id = ?
                """, amount, target);
        if (credited != 1) {
            throw new IllegalStateException(
                    "Missing target");
        }

        jdbc.update("""
                INSERT INTO transfers(
                    transfer_id, source_wallet, target_wallet,
                    amount, status)
                VALUES (?, ?, ?, ?, 'COMPLETED')
                """, transferId, source, target, amount);
    }
}
```

This illustrates **atomicity within a single PostgreSQL database**. `RuntimeException`s trigger Spring transaction rollback by default. All three writes must share the same datasource/transaction manager and the service must be called **through the Spring proxy** for `@Transactional` to take effect.

**Limitation of sample code:** a duplicate `transferId` causes a unique conflict at the final INSERT and rolls back the losing attempt's wallet changes, yet the API still needs to map duplicates per contract/idempotency: “returning the prior result for the same command” is not built in. For payments with external-to-DB side effects, a ledger/idempotency/outbox is needed; a local DB transaction does not protect an HTTP bank provider.

### 15.2. Testing Rollback After Debit

Create a valid source and a non-existent target:

```java
@Autowired WalletTransferService transfers;

@Test
void failedCreditRollsBackDebit()
        throws Exception {

    UUID source = newWallet(100L);
    UUID missingTarget = UUID.randomUUID();
    UUID operation = UUID.randomUUID();

    assertThatThrownBy(() ->
            transfers.transfer(
                    operation, source, missingTarget, 30L))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("Missing target");

    assertThat(balance(source)).isEqualTo(100L);

    Long transferRows = jdbc.queryForObject("""
            SELECT count(*) FROM transfers
            WHERE transfer_id = ?
            """, Long.class, operation);
    assertThat(transferRows).isZero();
}
```

Here the source debit ran inside the transaction, then crediting the target updated 0 rows and threw an exception. After rollback, source balance returns to 100. **Do not** place an outer `@Transactional` on the test: if present, the test's end-of-method rollback can make the test pass even when `transfer` lacks a proper transaction in production.

### 15.3. Testing Successful Transfer

```java
@Test
void successfulTransferCommitsBothWalletsAndLedger()
        throws Exception {

    UUID source = newWallet(100L);
    UUID target = newWallet(50L);
    UUID operation = UUID.randomUUID();

    transfers.transfer(operation, source, target, 30L);

    assertThat(balance(source)).isEqualTo(70L);
    assertThat(balance(target)).isEqualTo(80L);
    assertThat(balance(source) + balance(target))
            .isEqualTo(150L);

    Long ledgerRows = jdbc.queryForObject("""
            SELECT count(*) FROM transfers
            WHERE transfer_id = ?
              AND status = 'COMPLETED'
              AND amount = 30
            """, Long.class, operation);
    assertThat(ledgerRows).isEqualTo(1L);
}
```

The result includes **two committed rows** and one ledger record. Transaction completion does not guarantee a Kafka consumer/email notification has processed yet; if events must be sent, add a **transactional outbox** in the same DB transaction and test publishing/retries separately.

### 15.4. Avoiding Duplicate Operation IDs on Retry

If a client times out after a committed transfer and retries with a **new** `transferId`, it will debit again. The A+B sum invariant still holds, so a total-balance test **will not detect the duplicate transfer**.

Operation idempotency must be defined:

```text
business operation ID = fixed transferId assigned by authenticated request
duplicate same ID + same payload -> return prior result per contract
duplicate same ID + different payload -> conflict/security signal
```

One strategy is **reserving an idempotency record via unique key inside the same transaction** before debiting; the transaction losing the key must not debit. If using `ON CONFLICT DO NOTHING`, check for payload conflicts and read the committed state of the prior operation. Concurrent duplicate request tests must assert a single ledger row and a single debit, not just total points.

## 16. Write Skew: Two Transactions Modify Different Rows Yet Break the Same Rule

Not every concurrency bug involves two writers updating **one row**. Example: hospital on-call roster—there must always be **at least one doctor on call**.

```sql
CREATE TABLE on_call_doctors (
    doctor_id UUID PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);
```

Initially both A and B are on call. Two transactions:

```text
T1: SELECT count(*) WHERE on_call=true -> 2
T2: SELECT count(*) WHERE on_call=true -> 2
T1: UPDATE doctor A SET on_call=false
T2: UPDATE doctor B SET on_call=false
T1/T2 COMMIT
Final: count(on_call=true) = 0
```

Under `READ COMMITTED`, the two UPDATEs touch **two different rows**, so there is no row lock conflict. A `@Version` on each doctor row may also fail to detect a conflict on the **aggregate invariant**.

### 16.1. Reproducing with Latch/Barrier

In the test class with `TransactionTemplate`:

```java
@Test
void demonstratesWriteSkewAcrossDifferentRows()
        throws Exception {

    UUID doctorA = UUID.randomUUID();
    UUID doctorB = UUID.randomUUID();
    jdbc.update("""
            INSERT INTO on_call_doctors(doctor_id, on_call)
            VALUES (?, true), (?, true)
            """, doctorA, doctorB);

    CyclicBarrier bothCheckedCoverage =
            new CyclicBarrier(2);

    java.util.function.Function<UUID, Callable<Integer>>
            goOffCall = doctorId -> () ->
                    readCommittedTransaction().execute(status -> {
                        Integer active = jdbc.queryForObject("""
                                SELECT count(*)
                                FROM on_call_doctors
                                WHERE doctor_id IN (?, ?)
                                  AND on_call = true
                                """, Integer.class,
                                doctorA, doctorB);

                        assertThat(active).isEqualTo(2);
                        try {
                            bothCheckedCoverage.await(
                                    10, TimeUnit.SECONDS);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new IllegalStateException(e);
                        } catch (Exception e) {
                            throw new IllegalStateException(e);
                        }

                        return jdbc.update("""
                                UPDATE on_call_doctors
                                SET on_call = false
                                WHERE doctor_id = ?
                                """, doctorId);
                    });

    assertThat(runTwo(
            goOffCall.apply(doctorA),
            goOffCall.apply(doctorB)))
            .containsExactlyInAnyOrder(1, 1);

    Integer stillOnCall = jdbc.queryForObject("""
            SELECT count(*) FROM on_call_doctors
            WHERE doctor_id IN (?, ?) AND on_call
            """, Integer.class, doctorA, doctorB);

    assertThat(stillOnCall).isZero(); // BUG DEMO!
}
```

This is a **bug reproduction**, not an expected production invariant. To fix it, you can:

- Lock a representative row for the shift/unit before modifying, with all transactions following the same protocol;
- Use `SERIALIZABLE` and retry transactions aborted with `40001`, then recheck the rule against the new snapshot;
- Design schema/constraints or centralized updates enforcing the invariant;
- Change the business flow so serialized coordination happens on a single aggregate resource.

Do not assume `UPDATE...WHERE version` on individual doctor rows protects the “at least one on call” rule: the invariant belongs to **a set of multiple rows**.

### 16.2. SERIALIZABLE Must Handle Aborts Properly

If the same schedule runs under PostgreSQL `SERIALIZABLE`, one transaction can be rejected with `40001` instead of both committing and violating the invariant. However, if the application **swallows the exception** and replies “shift cancelled”, the system still breaks its contract. Tests must assert the count of successful business operations and retry/409 mapping, not only the final row count.

## 17. Retrying After `40001`/`40P01` Must Start a New Transaction

PostgreSQL can abort a transaction due to:

- `40001`: serialization failure.
- `40P01`: deadlock detected.

Once a transaction is aborted, normal queries/updates cannot continue within that same transaction; Spring's transaction manager must roll it back. Retrying must execute **the entire business unit of work in a new transaction**, including re-reading current data, rechecking invariants, and rewriting.

### 17.1. Retry Outside the `@Transactional` Boundary

Correct shape:

```text
Retry coordinator
   ├── Attempt 1: begin TX -> read -> decide -> write -> COMMIT/ROLLBACK
   ├── (if 40001/40P01: bounded backoff)
   ├── Attempt 2: NEW TX -> re-read -> re-decide -> write -> COMMIT
   └── Return success or justified conflict
```

Incorrect shape:

```text
@Transactional method
   try UPDATE -> DB returns 40001/40P01
   catch exception
   try UPDATE again in same aborted transaction
```

Retrying inside an already-failed transaction usually triggers “current transaction is aborted” errors in PostgreSQL; swallowing exceptions can cause `UnexpectedRollbackException` when Spring tries to commit.

### 17.2. Coordinator Pattern with `TransactionTemplate`

Example of bounded retry logic:

```java
import java.sql.SQLException;
import java.util.function.Supplier;
import org.springframework.dao.OptimisticLockingFailureException;

public final class TransactionRetry {

    private final TransactionTemplate transaction;
    private final RetryBackoff backoff;

    public interface RetryBackoff {
        void beforeRetry(int failedAttempt);
    }

    public TransactionRetry(
            TransactionTemplate transaction,
            RetryBackoff backoff) {
        this.transaction = transaction;
        this.backoff = backoff;
    }

    public <T> T execute(Supplier<T> transactionalWork) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                return transaction.execute(
                        status -> transactionalWork.get());
            } catch (RuntimeException failure) {
                boolean conflict =
                        hasSqlState(failure, "40001")
                        || hasSqlState(failure, "40P01")
                        || failure instanceof
                            OptimisticLockingFailureException;

                if (!conflict || attempt == 3) {
                    throw failure;
                }

                // Runs AFTER the transaction has rolled back.
                backoff.beforeRetry(attempt);
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean hasSqlState(
            Throwable failure, String expected) {
        for (Throwable cause = failure;
             cause != null;
             cause = cause.getCause()) {
            if (cause instanceof SQLException sql
                    && expected.equals(sql.getSQLState())) {
                return true;
            }
        }
        return false;
    }
}
```

The snippet integrates SQLSTATE reading like Section 13.1's helper; the `RetryBackoff` interface lets production use exponential backoff + jitter while tests inject a non-sleeping backoff. `TransactionTemplate` must be configured with the actual isolation/propagation, transaction manager, and datasource. This code **only retries `40001`, `40P01`, and Spring-translated optimistic conflicts** when allowed by business policy—never all exceptions. Some environments translate exceptions differently or omit `SQLException` from the cause chain; verify your stack's actual exception translation.

**Never place HTTP POSTs, money transfers, or emails inside `transactionalWork.get()`** if retries can re-trigger those effects. Use an outbox in the same local DB transaction, or a stable idempotency key at the external provider paired with reconciliation per contract.

### 17.3. Backoff Is a Throttling Policy, Not a Race Test Condition

In production, immediate retries from many clients cause contention and “thundering herds”. Exponential backoff, jitter, and max attempts help. In tests verifying retry decisions, inject a fake `RetryBackoff` that records attempts without making the suite sleep unnecessarily.

**Distinction:**

- Do not use `Thread.sleep` to **force a race to occur** in integration tests.
- Production retries can use real delays/backoff, configured and tested deliberately.
- If measuring real latency/backoff, use a dedicated test with an appropriate clock/scheduler rather than adding long sleeps across the correctness suite.

### 17.4. Is Retrying `55P03` Always Appropriate?

`55P03` indicates lock acquisition failed under NOWAIT or lock timeout. Whether retrying makes sense depends on the contract:

- Background jobs may retry after backoff if the resource is busy.
- A document editing API may return `409 Conflict` or `423 Locked` per contract.
- Low-latency endpoints may return `503 Service Unavailable` with retry hints.

Never lump `55P03`, `23505`, and every `DataAccessException` into one “transient retry” bucket: unique violations can represent duplicate business operations, and blind retries easily duplicate side effects.

## 18. Spring `@Transactional`: Proxy, Propagation, and Isolation

### 18.1. Self-Invocation Can Drop the Transaction Boundary

```java
@Service
class WalletService {

    void handle() {
        updateInTransaction(); // Internal call on same instance.
    }

    @Transactional
    void updateInTransaction() {
        // JDBC writes
    }
}
```

Under Spring's proxy-based transaction model, self-invocation bypasses the proxy so the annotation may **not be applied as intended**. Additionally, visibility/proxy mode/class configuration can affect which methods are intercepted. If a test calls a method directly within the same class and assumes `@Transactional` opened a transaction, atomicity conclusions may be wrong.

**More reliable approach:** inject the service as a Spring bean and invoke it from another bean/test via the proxy, or use `TransactionTemplate` when explicit boundaries are needed. Verify DB rollback using fault injection as in Section 15, rather than trusting the mere presence of the annotation.

### 18.2. `REQUIRES_NEW` Propagation Can Break Atomicity if Misused

Suppose a workflow needs debit and credit in one transaction, yet debit is placed in a `@Transactional(propagation = REQUIRES_NEW)` method—that method can commit independently **before** credit fails. When the outer transaction rolls back, the separate debit transaction remains committed.

```text
Outer TX BEGIN
  debit() REQUIRES_NEW -> separate TX COMMIT
  credit() throws -> outer TX ROLLBACK
Final: source debited, target not credited (BUG)
```

The rollback test in Section 15 catches this if post-error DB queries reveal source balance dropped. Never use `REQUIRES_NEW` just to “make sure it saves right away”, unless independent commit is explicitly the contract (e.g., an audit log recording a failed business attempt that rolled back, purposefully designed).

### 18.3. `readOnly=true` Does Not Replace Locks or Constraints

`@Transactional(readOnly = true)` can provide hints/optimizations and affect flush behavior, but it is not a consistency mechanism that automatically protects read–modify–write. To protect updates, use isolation, atomic SQL updates, `@Version`, locks/constraints, and explicit transactions.

### 18.4. Multiple Transaction Managers/DataSources

If a service uses two `DataSource`s yet `@Transactional` only applies to one transaction manager, writes to the other datasource can commit independently. A “roll back both” test cannot pass reliably by inspecting only one DB. Across PostgreSQL and Kafka/HTTP, local transactions do not cover Kafka/providers; use outbox/reconciliation under a distributed model.

### 18.5. JPA Persistence Context and Stale Reads

After transaction A commits, transaction B may still hold an entity loaded/cached in its persistence context. `findById` may return the stale managed entity even though the database changed. Post-commit tests should:

- Finish the transaction before observing final state;
- Use an independent JDBC query/transaction or `EntityManager.clear()/refresh` in the right context;
- Never read from the same first-level cache and conclude the DB hasn't committed;
- Account for second-level/query caches if enabled.

In concurrency tests, each worker needs its own persistence context. `EntityManager` instances are not thread-safe; never share managed entities across threads and mutate the same Java object.

## 19. Concurrency Testing Across HTTP/API

If the API contract is:

```http
PATCH /api/wallets/{id}
If-Match: "version-0"
Content-Type: application/json

{"newBalance":110}
```

and the service uses compare-and-swap, two requests with version 0 can yield:

```text
Request A: HTTP 200/204, commits version 1.
Request B: HTTP 409 Conflict or 412 Precondition Failed,
           DOES NOT overwrite version 1.
```

`409` vs `412` is **contract-dependent**: `412` fits well when an `If-Match` precondition fails. Do not assert a fixed code across frameworks without defining the API contract first.

### 19.1. Mapping Optimistic Conflicts at the API

Spring MVC example:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.dao.OptimisticLockingFailureException;

@RestControllerAdvice
class ApiConflictAdvice {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    ProblemDetail concurrentModification(
            OptimisticLockingFailureException failure) {
        return ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Resource was modified by another request");
    }
}
```

This handler avoids leaking SQL queries, stack traces, or row contents. In a real app, conditional `If-Match` requests might return `412` instead of 409. Some conflicts originate from JPA's `OptimisticLockException`, requiring proper exception translation rather than assuming one exception class covers every database operation.

### 19.2. HTTP Integration Tests Must Still Run the Real Repository

A web test using `@MockitoBean WalletJpaRepository` to throw a conflict only verifies mapping. To prove **two concurrent API requests** genuinely contend on a version:

1. Run `@SpringBootTest` with PostgreSQL Testcontainers and appropriate security configuration.
2. Create a committed wallet fixture.
3. Send two HTTP requests with the same `If-Match`/version, with a latch/hook right after the service reads the entity.
4. Assert exactly one success response and one conflict/precondition-failure response.
5. Query the committed DB: balance/version reflect **one** successful update.
6. If an event/audit row must be written in the same transaction, verify only one event/audit row exists.

`MockMvc` with the real Spring filter chain tests HTTP/Servlet logic inside the same JVM; it does not open a real HTTP socket. When verifying embedded servers, connection handling, or proxies, run `RANDOM_PORT` and call with a real HTTP client. Either way, never let two requests share a persistence context or a test-managed outer transaction.

### 19.3. Do Not Let Authorization Failures Mask Concurrency Outcomes

When an HTTP request returns `401`/`403` due to a missing token or scope, that **does not** prove a version conflict. Tests must supply valid identity/credentials for both requests so both actually reach the update layer. When testing security separately, you can mock principals; when verifying JWT verification, send signed Bearer tokens through the real filter/decoder. Keep goals targeted and avoid mistaking a security failure for lock contention.

## 20. Connection Pools and Thread Pools Decide Whether a Test Truly Contends

### 20.1. Pool Size 1 Can Force All Concurrency Tests to Run Sequentially

```text
Executor: 2 threads
HikariCP maximumPoolSize: 1

Thread A: opens TX, takes connection 1, waits at barrier.
Thread B: waits for connection from pool, cannot SELECT yet.
Thread A: waits for B at barrier.
=> Test times out because the harness itself lacks connections.
```

Or without a barrier, a single connection can serialize two requests and **hide** a lost update. In the harness, `spring.datasource.hikari.maximum-pool-size=6` ensures both worker transactions can hold connections concurrently. Size bounds per environment according to concurrent workers plus Flyway/monitoring overhead; do not inflate connection pools endlessly.

### 20.2. Proving Two Transactions Use Distinct PostgreSQL Sessions

A sanity test:

```java
@Test
void concurrentTransactionsUseDistinctPgSessions()
        throws Exception {

    CyclicBarrier bothInTransaction =
            new CyclicBarrier(2);

    Callable<Integer> sessionId = () ->
            readCommittedTransaction().execute(status -> {
                Integer backendPid = jdbc.queryForObject(
                        "SELECT pg_backend_pid()",
                        Integer.class);
                try {
                    bothInTransaction.await(
                            10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }
                return backendPid;
            });

    var sessions = runTwo(sessionId, sessionId);
    assertThat(sessions)
            .hasSize(2)
            .doesNotHaveDuplicates();
}
```

Both sessions are held simultaneously up to the barrier, so they cannot be the same physical PostgreSQL connection. Useful when odd DataSource configs cause concurrency tests to stall at barriers.

### 20.3. Resource Cleanup Must Accompany Concurrency Tests

- `ExecutorService` must call `shutdownNow`/`awaitTermination` in `finally`, or use a managed executor lifecycle.
- `CountDownLatch` must be released in `finally` if a test fails.
- Transactions must roll back on exceptions, leaving no “idle in transaction” sessions holding row locks.
- Manually acquired JDBC `ResultSet`/`Connection` instances must close in `try-with-resources`.
- Spring `JdbcTemplate`/`TransactionTemplate` manage connection lifecycles, yet **do not** fix holding network calls inside transactions.
- Testcontainers lifecycles must be explicit; never stop a PostgreSQL container while a test thread still uses it.
- Clean up fixtures only after all workers finish; deleting rows while another transaction holds locks makes later tests flaky.

### 20.4. Connection Starvation Differs from Database Deadlock

If thread B waits for a connection from the pool, it has no DB session yet to enter PostgreSQL's deadlock graph. It may hit a Hikari timeout without `40P01`. Distinguish:

```text
Hikari connection acquisition timeout != PostgreSQL deadlock
PostgreSQL lock_timeout 55P03 != connection pool exhausted
PostgreSQL statement_timeout 57014 != deadlock 40P01
```

Never lump all timeouts into one bucket to make a test pass; inspect root causes/SQLSTATEs and pool metrics.

## 21. Principles for Measuring and Observing Lock Contention

In local PostgreSQL tests, diagnose with:

```sql
SELECT pid, state, wait_event_type, wait_event,
       xact_start, query_start
FROM pg_stat_activity
WHERE datname = current_database();
```

When inspecting locks:

```sql
SELECT pid, locktype, mode, granted,
       relation::regclass AS relation
FROM pg_locks
WHERE pid IN (:pidA, :pidB);
```

These are **diagnostic queries**, not stable assertions to copy into all CI tests: lock graphs vary across PostgreSQL versions and snapshot timings. For deterministic NOWAIT/deadlock tests, **SQLSTATE + row effects** are usually better oracles than expecting a specific `pg_locks` row at an exact millisecond.

### 21.1. Lock Timeout Should Be Shorter Than Overall Test Deadline

A layered timeout design:

| Limit | Illustrative Example | Purpose |
| --- | --- | --- |
| `lock_timeout` per transaction | 400 ms | Prevent long waits on row locks. |
| `statement_timeout` per transaction | 5–12 s | Cap abnormally stuck SQL statements. |
| `Future#get` timeout | 15–30 s | Stop JUnit from waiting forever on workers. |
| JUnit `@Timeout`/CI task | Longer than reasonable combined budget | Guard the whole test/task if code hangs. |

These numbers are **examples**, not production SLOs. Avoid setting `Future#get` shorter than the time PostgreSQL is allowed to take and then concluding the database deadlocked: the test thread simply timed out first.

### 21.2. Never Run Global `SET lock_timeout` on Pooled Connections

`SET lock_timeout` (without LOCAL) persists across the session and “leaks” through the connection pool if not reset. In tests, use `SET LOCAL` inside a transaction so it affects only one case. Never run `ALTER SYSTEM` or tweak global DB parameters just to make one integration test easier to trigger.

## 22. Additional Tests: Pessimistic Locks and Retrying After CAS Conflicts

### 22.1. Two Updates Under `FOR UPDATE` Do Not Lose Data

```java
@Test
void pessimisticLockSerializesReadModifyWrite()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier start = new CyclicBarrier(2);

    Callable<Long> add = () -> {
        try {
            start.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        // lockAndAdd opens tx, SELECT FOR UPDATE,
        // computes new value from locked row, updates + commits.
        return lockAndAdd(wallet, 10L);
    };

    runTwo(add, add);

    assertThat(balance(wallet)).isEqualTo(120L);
    assertThat(version(wallet)).isEqualTo(2L);
}
```

The barrier sits **before** `SELECT FOR UPDATE` because placing it **after A has locked the row** blocks B at SELECT so B never reaches the barrier, deadlocking the test itself. This is one of the most common concurrency test design mistakes.

### 22.2. Retrying CAS Conflicts from a Fresh Snapshot So Both Additions Succeed

If the business wants every +10 addition to eventually succeed, use CAS with bounded retries. This test uses the `TransactionRetry` coordinator from Section 17, a non-sleeping fake backoff, and applies the barrier only on each worker's **first attempt**:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.dao.OptimisticLockingFailureException;

@Test
void retryingCasWithFreshSnapshotPreservesBothAdds()
        throws Exception {

    UUID wallet = newWallet(100L);
    CyclicBarrier firstReadDone = new CyclicBarrier(2);

    Callable<Boolean> add = () -> {
        AtomicBoolean firstAttempt = new AtomicBoolean(true);

        TransactionRetry retry = new TransactionRetry(
                readCommittedTransaction(),
                failedAttempt -> {
                    // Fake test backoff; no wall-clock wait.
                });

        return retry.execute(() -> {
            WalletSnapshot current = snapshot(wallet);

            // Both workers read version 0 on attempt 1.
            // Retries do not wait at the barrier again.
            if (firstAttempt.getAndSet(false)) {
                try {
                    firstReadDone.await(10, TimeUnit.SECONDS);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                } catch (Exception e) {
                    throw new IllegalStateException(e);
                }
            }

            int changed = jdbc.update("""
                    UPDATE wallets
                    SET balance = ?,
                        version = version + 1
                    WHERE id = ?
                      AND version = ?
                    """,
                    current.balance() + 10L,
                    wallet,
                    current.version());

            if (changed != 1) {
                throw new OptimisticLockingFailureException(
                        "stale version");
            }
            return true;
        });
    };

    assertThat(runTwo(add, add))
            .containsExactly(true, true);
    assertThat(balance(wallet)).isEqualTo(120L);
    assertThat(version(wallet)).isEqualTo(2L);
}
```

**What needs proving:** not “CAS always lets both writes succeed immediately”, rather:

- On attempt 1, both workers read version 0.
- One CAS commits; the other CAS detects the stale version and rolls back.
- The losing attempt **opens a new transaction**, re-reads version 1, recomputes balance, and commits version 2.
- Final state = 120 and both logical add operations are accepted.

**Do not retry if the business prohibits automatic merging.** For “user edits an entire profile”, auto-updating on fresh data can overwrite another user's intent. In that case, return a conflict so the client can decide.

### 22.3. Database Constraints Are a Final Line of Defense

```java
@Test
void databaseRejectsNegativeStockEvenFromRawSql() {
    String sku = "sku-" + UUID.randomUUID();
    jdbc.update("""
            INSERT INTO stock_items(sku, quantity, version)
            VALUES (?, 1, 0)
            """, sku);

    assertThatThrownBy(() ->
            jdbc.update("""
                    UPDATE stock_items
                    SET quantity = -1
                    WHERE sku = ?
                    """, sku))
            .satisfies(failure ->
                    assertThat(hasSqlState(
                            failure, "23514")).isTrue());
}
```

This test proves PostgreSQL `CHECK(quantity >= 0)` exists and is enforced. It **does not replace** testing the `quantity >= 1` conditional update: the constraint only stops negative commits, while returning “sold” to both buyers can still be wrong if the application ignores row counts and business outcomes.

### 22.4. Test Real Retry Limits Without Infinite Loops

A test can use a fake `transactionalWork` always throwing `OptimisticLockingFailureException`, with `RetryBackoff` counting callbacks and asserting at most three attempts before the exception propagates. That is a **unit test for the retry coordinator**; it needs no Docker. Separately, the `retryingCasWithFreshSnapshotPreservesBothAdds` integration test verifies CAS conflicts generated by real PostgreSQL.

Do not force every retry test through a real deadlock scenario taking a second or more; separate fast retry-strategy tests from real PostgreSQL error-classification tests.

## 23. Common Mistakes When Staging Interleaving

| Bad Staging | Consequence | Better Approach |
| --- | --- | --- |
| `Thread.sleep(100)` waiting for A to read first | Unreliable scheduling, flaky test | `CountDownLatch` signaling A read or `CyclicBarrier` after both reads. |
| Barrier after `SELECT FOR UPDATE` for both workers on **same row** | Worker B waits on lock, never reaches barrier → test hangs | Place barrier before lock, or lock distinct rows when testing deadlocks. |
| Test transaction keeps fixture uncommitted | Workers don't see the row | Commit fixture before threads start. |
| Pool size = 1 | Workers cannot hold two simultaneous DB sessions | Size pool properly, sanity test `pg_backend_pid()`. |
| Sharing `EntityManager` across threads | Undefined/thread-unsafe behavior | Separate context per transaction/thread. |
| Asserting right when thread A completes | Worker B may still write afterward | Await/get both futures, then query committed final state. |
| Catching all exceptions and returning `false` | DB deadlocks, SQL syntax, pool failures become “expected conflicts” | Verify exact SQLSTATE/exception category. |
| Not releasing latches in `finally` | Failed test leaves threads/locks stuck | Deadlines + `finally` release + executor shutdown. |
| Making network calls inside lock-holding transactions | Long locks, timeouts/deadlocks | Commit local DB state/outbox first; handle external effects separately. |
| Spawning 1,000 threads to “test race” without gates | Stresses the pool more than testing lost updates | Use controlled schedules for correctness; separate load tests for throughput. |

### 23.1. `Future#get` Timeout Does Not Guarantee the JDBC Statement Was Cancelled

A test may time out waiting on a future, call `shutdownNow()`, and exit, while the JDBC driver/connection pool still has a command waiting in the background if thread interruption is unsupported there. Combine:

- Transaction-local `SET LOCAL lock_timeout`/`statement_timeout`.
- `Future#get`/latch deadlines.
- Reasonable pool acquisition timeouts.
- Cleanup verifying worker threads terminated.
- Testcontainers lifecycles that never stop the DB while tasks still run.

**Never equate** “JUnit timed out” with “the transaction definitely rolled back and released its locks”. On test failures, keep logs/traces to diagnose stuck connections.

### 23.2. Stress Tests and Deterministic Tests Complement Each Other

Controlled interleaving reliably reproduces an adverse execution schedule. Stress tests with many threads/iterations can uncover rare schedules the author didn't anticipate, yet:

- They do not replace gated race tests.
- High iteration counts do not prove absence of races.
- Too many threads can saturate the pool and produce “resource exhausted” errors instead of lost updates.
- Stress CI suites should have their own budgets/cadences, seeds/correlation IDs, and failure artifacts.

A sensible quality gate combines mandatory deterministic regression tests on every PR with controlled stress/fault-injection tests in deeper pipelines.

## 24. Protecting Atomicity Across API, Database, and Events

Suppose a point transfer must simultaneously:

1. Debit wallet A.
2. Credit wallet B.
3. Save the `transfers` ledger row.
4. Emit a `PointsTransferred` event for other services.

A PostgreSQL transaction can cover the **first three steps** if they share the datasource. Sending via a Kafka producer outside that transaction is not automatically atomic with PostgreSQL.

### 24.1. Transactional Outbox

```mermaid
sequenceDiagram
    participant API as Transfer API
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka
    API->>DB: BEGIN; debit + credit + ledger + outbox
    API->>DB: COMMIT
    DB-->>API: Transaction committed
    API-->>API: Return success
    PUB->>DB: Load committed outbox
    PUB->>K: Publish event (may retry)
    K-->>PUB: Ack
    PUB->>DB: Mark outbox published
```

The outbox guarantees **the intent to emit an event** commits alongside the DB business changes. If the DB rolls back due to `40001`/`40P01`/constraints, no outbox event exists for the failed transaction. If the publisher crashes after Kafka ACK but before setting the marker, the event can be published **again**, so consumers need idempotency.

### 24.2. Additional Tests for Concurrency + Outbox

```text
Given: source=100, target=50, transferId=K, eventId=E.
When: two duplicate transfer requests with K contend.
Then:
  - One logical transfer accepted per idempotency policy.
  - Source=70, target=80 (not debited twice).
  - Exactly one ledger record for transferId K.
  - One outbox business intent E per contract.
  - If publisher redelivers, consumer applies effect idempotently by E/K.
```

**Do not assert Kafka message count = 1 across all failure modes** when at-least-once delivery permits redelivery; assert that business consumer effects do not duplicate and event identity stays stable.

### 24.3. Watch Out for Retries at Boundaries with HTTP Providers

If a transaction deadlocks after code has already sent a payment request, retrying the transaction sends the payment request again unless the provider supports idempotency or an appropriate protocol. To avoid this, move external effects **after commit** via outbox, or maintain a stable operation key and reconcile unknown outcomes.

No `@Transactional` annotation makes PostgreSQL and a remote HTTP provider commit/roll back atomically together. Wallet DB concurrency tests alone are not complete proof of exactly-once payments.

## 25. Diagnosing Failed Concurrency Integration Tests

### 25.1. Symptom → Likely Cause Matrix

| Observed Phenomenon | Likely Cause | Evidence to Inspect |
| --- | --- | --- |
| Two add requests report success, final = 110 instead of 120 | Stale read–modify–write lost update | Two initial snapshots, SQL UPDATE literal, commit sequence. |
| Two add requests: one success, one conflict, final = 110 | OCC/CAS working if contract permits conflicts | Affected row counts, expected/current version, HTTP responses. |
| Both add requests retried validly, final = 120 | Atomic increment or proper OCC retry | Transaction attempts/versions, ledger IDs. |
| Two buyers buy last item and both get 200 | Unchecked row count, check-then-update race | SQL conditional update, business response vs commits. |
| Negative stock | Missing `quantity>=amount` predicate and/or DB constraint | SQLState, schema CHECK, final quantity. |
| Transaction B hangs at `FOR UPDATE` | A holds lock, missing timeout/commit | `pg_stat_activity`, row lock holder, transaction duration. |
| NOWAIT throws error | Lock conflict by design | Root SQLSTATE `55P03`; do not map to “row missing”. |
| Database reports deadlock | Locks acquired in reverse order | SQLSTATE `40P01` and transaction/lock timeline. |
| Test gets `57014` and calls it a deadlock | Statement timeout, not necessarily deadlock | Root SQLSTATE and `deadlock_timeout`/timeouts config. |
| JUnit barrier times out despite only two threads | Connection pool size 1 or barrier placed after lock on same row | `pg_backend_pid()`, Hikari pool, barrier placement. |
| Worker doesn't see fixture | Test `@Transactional` uncommitted | Transaction boundary, row visibility from other connection. |
| DB valid yet HTTP returns 200 on CAS failure | Controller swallowed result/exception | HTTP mapping, exception handler, row count. |
| After transfer error source is still debited | Missing transaction, wrong REQUIRES_NEW, swallowed exception | Transaction manager, rollback behavior, final balances. |
| Two-row invariant broken despite per-row versions | Write skew | Predicate read, row-level vs aggregate-level locking. |
| Post-commit query still sees old state | JPA persistence context/cache or replica lag | Fresh JDBC connection, entity clear/refresh, read endpoint. |
| Fails only when CI runs in parallel | Shared fixture IDs, test ordering, background scheduler, resource contention | IDs, connection pool, container lifecycle, scheduler logs. |
| Transaction retry creates duplicate external effect | HTTP call inside transaction or key changed | Outbox records, provider request journal, idempotency key. |

### 25.2. Seven-Step Investigation Sequence

1. **Check the contract:** must both operations succeed, or is one permitted to conflict? The expected final state depends on it.
2. **Check the fixture:** were initial balances/versions/IDs committed, untouched by other tests before running?
3. **Check real concurrency:** do both workers have distinct sessions, proper barriers/latches, and avoid Hikari pool serialization?
4. **Check transactions:** are isolation level, propagation, proxy, commit/rollback points, and lock ordering correct?
5. **Check SQL statements:** literal update vs `col=col+delta`, version predicate/quantity guard, row counts checked?
6. **Check errors:** root SQLSTATE `55P03`, `40P01`, `40001`, `23505`, `23514`, `57014`, or connection acquisition timeout?
7. **Check committed state:** use an independent query, inspect ledger/outbox and API responses; do not rely solely on entity caches or thrown exceptions.

### 25.3. Failure Reports Without Exposing Sensitive Data

```text
Test:     WalletConcurrencyIT.atomicSqlIncrementPreservesBothUpdates
Resource: walletId=<test UUID>
Threads:  worker-1, worker-2
DB:      PostgreSQL Testcontainers (test-only instance)
Isolation: READ_COMMITTED
Expected: final balance=120, version=2
Actual:   final balance=<observed>, version=<observed>
T1:       SELECT=<value>, UPDATE affected rows=<n>, outcome=<commit/error>
T2:       SELECT=<value>, UPDATE affected rows=<n>, outcome=<commit/error>
SQLState: <state or absent>
Waits:    barrier reached=<n>; connection pool active=<n>
Elapsed:  <monotonic duration>
```

This is a **report template**, not actual test execution output from this lesson. With production data, IDs/balances may be sensitive; log only synthetic fixtures or mask/hash per policy. Never output passwords, DB connection secrets, SQL parameters containing PII, or JWT/bearer tokens into CI artifacts.

## 26. Scenario-Based Exercises and Solution Guides

### Scenario A — Two Point Additions, One Lost

Two requests both read `balance=100` and write `110`. Sequential tests pass; real load fails.

**Guidance:** create two separate transactions with a post-SELECT, pre-UPDATE barrier, reproducing final 110 under `READ COMMITTED`. Fix with `UPDATE balance=balance+10` or CAS + retry, switching the acceptance oracle to final 120 when both operations are accepted.

### Scenario B — `@Version` Added Yet Updates Still Lost

A developer puts `@Version` on the entity and then uses a native bulk SQL update `UPDATE wallets SET balance=? WHERE id=?` ignoring version.

**Guidance:** bulk/native updates do not automatically apply the JPA entity's optimistic version predicate. Test both the JPA service and the real native repository path; add `WHERE version=?` and check affected row counts, or move to managed entity updates/proper flushes. Never assume an annotation protects every write path.

### Scenario C — Only One Item Left in Stock

Two requests check `SELECT quantity FROM stock_items`, see 1, then create two orders, deduct stock, and return 200.

**Guidance:** conditional atomic decrement `WHERE quantity>=1` and create orders/commit success only when affected rows=1 in the proper transaction. Test two concurrent requests: exactly one succeeds, one out-of-stock, final quantity=0, only one order commits.

### Scenario D — Optimistic Locking Test Throws Exception Yet HTTP Returns 200

JPA throws an optimistic conflict at flush/commit; the controller catches the exception and returns success so the frontend hides errors.

**Guidance:** API must map conflicts to 409/412 per contract and write no audit/outbox rows for failed transactions. Test via MockMvc/real HTTP with a real repository, asserting every request's response and DB state.

### Scenario E — `SELECT FOR UPDATE` Called Before `@Transactional`

The service uses an auto-commit connection to query `FOR UPDATE`, returns the connection to the pool, and then updates in another transaction.

**Guidance:** row locks are typically released when the SELECT's transaction ends, so they do not protect subsequent calculations. Combine SELECT + business decision + UPDATE in the same transaction, invoked via Spring proxy/`TransactionTemplate`. Verify with two competing workers.

### Scenario F — Deadlock Transferring Between Two Wallets

T1 locks wallet A then B; T2 locks B then A; one receives `40P01`.

**Guidance:** create two-row lock contention with a barrier after the first lock; assert one transaction aborts, the other commits, and total balance is conserved. Fix with canonical lock ordering and bounded retry after rollback; keep the deadlock regression test.

### Scenario G — Test Reports Transaction Failed Yet Balance Is Still Wrong

A transfer debits A in `REQUIRES_NEW` and credits B in the outer transaction; credit throws, outer rolls back.

**Guidance:** the debit transaction committed independently. Put both debit and credit in a single PostgreSQL transaction, test fault injection after debit, and query committed source/target balances without letting an outer test transaction rollback mask the bug.

### Scenario H — Two Doctors Cancel Their On-Call Shift Simultaneously

Both doctors see two doctors on call, each sets one row to false; nobody remains on call.

**Guidance:** this is write skew on a shared predicate, not a single-row lost update. `@Version` on two separate rows may miss it. Use SERIALIZABLE/retry or an aggregate lock/constraint; test the invariant `on-call count >= 1`.

### Scenario I — Test Deadlock Timeout Whose Root Cause Is Pool Size 1

Two threads use `TransactionTemplate` and a barrier, yet the connection pool has only one connection.

**Guidance:** A holds the connection waiting at the barrier; B waits on the pool and never reaches the barrier. Size the pool sufficiently for concurrent transactions, add a test for distinct `pg_backend_pid`s, and only then interpret DB lock errors.

### Scenario J — Using `Thread.sleep` to Create Lock Contention

A test spawns worker A, sleeps 100 ms, then spawns B; sometimes A has committed, sometimes not.

**Guidance:** have a latch signal that A actually holds the `SELECT FOR UPDATE` lock before B requests `NOWAIT`; use `55P03` as the oracle. Do not rely on CI machine timing.

### Scenario K — Retrying Inside an Aborted Transaction

After `40001`, the service catches the exception and re-runs the UPDATE inside the same `@Transactional` method.

**Guidance:** PostgreSQL marked the transaction aborted; it must roll back and start a new transaction to re-read/re-check/recompute. Use an outer retry coordinator with one transaction per attempt, bounded attempts/backoff, and test the retry path.

### Scenario L — Transfer Retried Twice on HTTP Timeout

The client sends a successful transfer whose response is lost, then resends the command with a new transfer ID; system total balance stays conserved, yet money moved twice.

**Guidance:** stable operation IDs/idempotency records and duplicate-request tests are needed. Total A+B balance is insufficient; assert ledger row count, source/target balances, and conflict/duplicate response semantics. If an HTTP payment provider is involved, provider idempotency is required.

### Scenario M — `FOR UPDATE SKIP LOCKED` Returns Empty

A balance-check API calls `SELECT ... FOR UPDATE SKIP LOCKED`; because another worker holds a lock on the row, the API returns 404 “account not found”.

**Guidance:** `SKIP LOCKED` fits queue claims, not checking wallet existence. Use appropriate read semantics or wait/timeout per contract; tests must distinguish missing rows from locked rows.

### Scenario N — JPA Test Sees Stale Balance After Database Commit

The test keeps the same EntityManager and calls `repository.findById` after another worker updates; it still returns the old managed entity.

**Guidance:** first-level cache is not committed DB state; end/clear the persistence context and query via independent JDBC/transaction. Do not tweak isolation or add sleeps before checking caching.

### Scenario O — DB Transaction Succeeds, Kafka Event Never Arrives

The transfer DB update commits, then sending to Kafka fails. The UI shows the new balance, while downstream auditing never receives the event.

**Guidance:** this is distributed atomicity, distinct from lost updates. Add a transactional outbox in the same DB transaction; test post-commit failures, publisher retries, and idempotent consumers. Do not expect a single transaction annotation to span both DB and Kafka.

### Capstone Exercise: Comprehensive Boundary Test Suite

Build a suite for a wallet API:

1. **Bug demonstration:** use a post-SELECT barrier on the same row to prove stale read–modify–write loses an update under `READ COMMITTED`.
2. **Atomic increment:** two `balance=balance+10` updates, final 120/version 2 and both row counts = 1.
3. **CAS:** two requests on version 0, one updates=1, one updates=0; never report both succeeded.
4. **CAS retry:** retry with a new transaction/fresh snapshot, both +10 accepted, final 120.
5. **Stock:** two buyers for the last item, exactly one succeeds and stock never goes negative.
6. **Pessimistic:** `FOR UPDATE` guards read–modify–write, final balance valid.
7. **Lock conflict:** A holds lock, B `NOWAIT` gets `55P03`; reliable release and cleanup.
8. **Lock timeout:** `SET LOCAL lock_timeout`, verify exact error category, no global state leak.
9. **Deadlock:** two transactions lock two rows in opposite orders, one `40P01` rolls back, total balance unchanged.
10. **Transfer rollback:** credit fails after debit, both balances and ledger roll back.
11. **Write skew:** reproduce two on-call doctors across two rows; fix invariant with proper isolation/coordination.
12. **HTTP mapping:** conflict 409/412 per contract, success rows match DB commits.
13. **Connection sessions:** pool has at least two connections, distinct `pg_backend_pid` across two overlapping transactions.
14. **Resource cleanup:** futures have deadlines, latches release, no leaked DB locks/sessions post-test.
15. **Outbox/idempotency:** when transactions retry or requests duplicate, never duplicate transfer ledger rows or external effects.
16. **CI:** isolated fixture IDs, real Postgres schema/migrations, executed JUnit test count > 0, and failure diagnostics include SQLSTATE.

For each case, document **Given – When – Then**, isolation/propagation, snapshot/lock point, expected operation outcomes, final committed state, deadline, and **what remains unproven**. A test with two threads lacking real overlaps/sessions is insufficient to claim concurrency safety.

## 27. Checklist Before Adding Concurrency Integration Tests to CI

- [ ] Every test identifies the target bug class: lost update, lock contention, deadlock, write skew, or partial commit.
- [ ] Specific business invariants exist, not just asserting “no exception thrown”.
- [ ] Expected outcomes distinguish **both operations succeeding** from **one success / one conflict**.
- [ ] Fixture rows commit before worker threads run; test has no outer transaction hiding visibility.
- [ ] PostgreSQL Testcontainers runs real schema/migrations; mocks/H2 are not used to claim PostgreSQL locks are tested.
- [ ] Each worker gets its own transaction/connection, pool size is sufficient, and sanity checks verify distinct `pg_backend_pid` when needed.
- [ ] `CyclicBarrier`/`CountDownLatch` coordinates exact read/lock/update points; `Thread.sleep` is never used to force races.
- [ ] Barriers are never placed where row locks prevent both workers from arriving.
- [ ] `Future#get`, latches, and SQL lock/statement timeouts are all finite and consistently budgeted.
- [ ] `ExecutorService` and JDBC resources are released in `finally`, preventing stale workers from interfering with later tests.
- [ ] Final state is read after **all futures** finish and transactions have committed/rolled back.
- [ ] Lost-update regressions reproduce the stale snapshot; acceptance tests require no accepted updates be lost.
- [ ] For simple additions/subtractions, verify atomic SQL `col = col + delta` and affected row counts.
- [ ] For conditional stock decrements, check `quantity>=amount`, allowing only one buyer when at the last unit.
- [ ] For CAS/OCC, queries include `version=?`, checking `update=0` or `@Version` exceptions without reporting false successes.
- [ ] JPA `@Version` is not bypassed by native bulk updates; optimistic exceptions at flush/commit are handled properly.
- [ ] Conflict retries open a **new transaction**, re-read state, bound attempts/backoff, and do not duplicate effects.
- [ ] With `SELECT FOR UPDATE`, lock and update share the **same transaction**, avoiding holding locks across HTTP/network calls.
- [ ] NOWAIT and `lock_timeout` are distinguished via SQLSTATE `55P03`; `SKIP LOCKED` is not mistaken for missing rows.
- [ ] Deadlock cases prove `40P01` and one transaction rolling back, not conflated with `57014` timeouts.
- [ ] Multi-row transfers combine debit + credit + ledger in one DB transaction, rolling back everything on mid-way failure.
- [ ] Write-skew tests exist when invariants span **multiple rows**, not just per-row entity versions.
- [ ] `@Transactional` services are genuinely invoked through the Spring proxy/right transaction manager, avoiding self-invocation and wrong `REQUIRES_NEW`.
- [ ] HTTP API maps optimistic conflicts/lock errors per contract without leaking SQL details.
- [ ] Database unique/check constraints are tested for real, without replacing all business rules with constraints.
- [ ] For Kafka/HTTP side effects, use outbox/idempotency/reconciliation; local DB commit is not conflated with external effects.
- [ ] Fixture IDs/schemas/resources have clear ownership; cleanup runs only after workers finish and is test-order independent.
- [ ] Timeouts are diagnosed via SQLSTATE, pool metrics, transaction boundaries, and last observed state.
- [ ] Stress/performance tests are separated from deterministic concurrency correctness tests.
- [ ] CI confirms **JUnit actually executed `*IT` tests** per task/build config; a green build running 0 tests is not evidence.
- [ ] Conclusions do not claim all schedules are safe from a handful of scenarios; explicitly state PostgreSQL version/isolation and tested boundaries.

## Conclusion

Lost updates, lock contention, deadlocks, and atomic updates are **distinct problems** in concurrent systems. To test reliably, run two or more **real transactions** contending on PostgreSQL data, synchronize at exact points with latches/barriers, and inspect committed state. A stale read–compute–write implementation can lose updates under `READ COMMITTED`; `UPDATE col = col + delta`, compare-and-swap with `version`, and `SELECT FOR UPDATE` are different protections, each with its own costs, trade-offs, and expected outcomes.

With **JUnit 5 + Spring TestContext + PostgreSQL Testcontainers**, we can prove lost updates, fix them with atomic SQL, verify optimistic/pessimistic locks, check SQLSTATE `55P03`/`40P01`/`40001`, verify multi-row rollback, and handle write skew. However, retrying in a new transaction or adding `@Transactional` does not automatically guard external-to-database side effects; Kafka and HTTP providers still need outboxes, idempotency, and reconciliation where appropriate. Ultimately, concurrency test quality lies not in thread counts or sleep durations, but in **controlled contention, measurable business outcomes, real transaction boundaries, finite deadlines, and diagnostic evidence sufficient to reproduce failures**.
