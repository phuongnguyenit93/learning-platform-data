# Testing Commit, Rollback, and Mid-Transaction Failure Cases

> **Chapter:** Persistence Testing  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — verifying data durability and consistency in Java, from schemas, SQL statements, transactions, isolation, and concurrency control to connection failures, security, recovery, and performance.

## Learning Objectives

After this lesson, learners can:

1. Design tests proving multiple SQL statements in a business operation **commit together or roll back together**, rather than only checking Java method return values.
2. Distinguish **guaranteed committed**, **guaranteed rolled back**, and **unknown** transaction outcomes when connections drop right at commit time.
3. Inject faults mid-transaction, after JDBC operations, on constraint violations, and at commit; observe actual state via independent connections/transactions.
4. Use JUnit 5, Spring `@Transactional`, Spring JDBC, and PostgreSQL running in Testcontainers to test real database semantics.
5. Test concurrency, deadlocks, serialization failures, retries, idempotency, and external side effects without drawing false conclusions from auto-rolling-back tests or mocks.
6. Build a test matrix and acceptance criteria for persistence workflows in CI and operations.

## 1. Why Is Testing One Successful `INSERT` Not Enough?

Suppose a system transfers `30.00` from wallet A to wallet B. The operation consists of three mutations:

1. Debit A's balance.
2. Credit B's balance.
3. Insert a unique transfer record keyed by `request_id` for reconciliation and deduplication.

Checking only that the debit `UPDATE` runs tells us nothing about what happens if the credit or log insert fails. A sound transaction must uphold these invariants:

- **Atomicity:** no final state where wallet A is debited without crediting wallet B.
- **Consistency:** non-negative balances, foreign keys, and `request_id` uniqueness remain intact; in this fee-free example, the sum of both wallets stays constant.
- **Isolation:** concurrent transactions cannot read/write in ways that violate defined invariants.
- **Durability:** once commit is acknowledged and subject to the database's durability guarantees, data survives failures covered by that configuration.

ACID is a **behavioral requirement**, not something provable with mock repositories alone. Tests must observe **real state in PostgreSQL** across the Java application's exact transaction boundaries.

```mermaid
sequenceDiagram
    participant App as Java service
    participant DB as PostgreSQL
    App->>DB: BEGIN (via transaction manager)
    App->>DB: INSERT transfer_record
    App->>DB: UPDATE debit A
    App->>DB: UPDATE credit B
    alt All valid
        App->>DB: COMMIT
        DB-->>App: COMMIT succeeded
    else Error before commit
        App->>DB: ROLLBACK
        DB-->>App: No uncommitted changes remain
    end
```

The diagram shows outcomes while the client stays connected and the transaction manager receives an answer. It **does not cover** cases where the DB committed yet the connection dropped before Java received confirmation; that scenario must be tested separately.

## 2. Persistence Testing Levels

| Level | Common Tools | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| Unit test | JUnit 5 + fake/mock | Business branches, input conditions, expected port/repository calls | Real SQL, row locks, actual rollback and commit. |
| Repository integration test | Real PostgreSQL via Testcontainers | Mapping, SQL, constraints, data types, affected row counts | Full use-case transaction boundary if calling repositories individually. |
| Service transaction test | Spring context + PostgreSQL | Atomic commit/rollback across SQL statements, propagation, in-tx failures | Network drop right at COMMIT without connection-level fault injection. |
| Concurrency test | Multiple real connections/txs, coordination barriers | Locks, deadlocks, lost updates, optimistic conflicts, retries | Every possible race schedule if run only a few times. |
| Recovery/chaos test | Network proxy, controlled restart/failover, isolated DB | Unknown outcomes, connection recovery, key reconciliation, configured durability | All hardware failures and every production scenario. |

**Principle:** unit tests check logic fast; integration tests check the reality of the database engine. Never use simulated H2 to draw conclusions about PostgreSQL `FOR UPDATE`, SQLSTATE, transaction isolation, `ON CONFLICT`, WAL, or constraint semantics when functionality relies on PostgreSQL-specific behavior.

## 3. Building an Example with Measurable Invariants

PostgreSQL schema:

```sql
CREATE TABLE wallet_account (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_record (
    request_id UUID PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES wallet_account(id),
    to_account_id BIGINT NOT NULL REFERENCES wallet_account(id),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL CHECK (status = 'SUCCEEDED'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_account_id <> to_account_id)
);

INSERT INTO wallet_account(id, balance)
VALUES (1, 100.00), (2, 50.00);
```

This is a **pedagogical model** for fee-free internal transfers. Real financial systems need immutable ledgers, currency identifiers, authorization, reconciliation, and regulatory compliance; never use one balance table and one transfer record as a complete accounting design.

**Pre-test state:**

| Wallet | Balance |
| --- | ---: |
| A (`id = 1`) | 100.00 |
| B (`id = 2`) | 50.00 |
| **Total** | **150.00** |

After transferring `30.00` from `A → B`:

| Outcome | A | B | New `transfer_record` rows |
| --- | ---: | ---: | ---: |
| Successful commit | 70.00 | 80.00 | 1 |
| Rollback at any point pre-commit | 100.00 | 50.00 | 0 |

Do not assert only that the sum equals `150.00`: a “no-op” bug preserves the sum too. Assert **both balances, the transfer record, and the transaction outcome**.

## 4. Placing the Transaction at the Right Service Boundary

Spring JDBC example with `JdbcTemplate`. The service accepts a hook to inject failures in tests; the production implementation is a no-op.

```java
public interface TransferFaultHook {
    void checkpoint(String point);
}
```

```java
import org.springframework.stereotype.Component;

@Component
public class NoopTransferFaultHook implements TransferFaultHook {
    @Override
    public void checkpoint(String point) {
        // Production injects no faults.
    }
}
```

Business service:

```java
import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;
    private final TransferFaultHook faultHook;

    public TransferService(JdbcTemplate jdbc, TransferFaultHook faultHook) {
        this.jdbc = jdbc;
        this.faultHook = faultHook;
    }

    @Transactional
    public void transfer(
            UUID requestId, long fromId, long toId, BigDecimal amount) {

        if (requestId == null || fromId <= 0 || toId <= 0
                || fromId == toId || amount == null
                || amount.signum() <= 0 || amount.scale() > 2) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        // Final status record and balance changes share one transaction.
        // UNIQUE/PK on request_id blocks re-executing the same key.
        jdbc.update("""
            INSERT INTO transfer_record
                (request_id, from_account_id, to_account_id, amount, status)
            VALUES (?, ?, ?, ?, 'SUCCEEDED')
            """, requestId, fromId, toId, amount);

        // Lock both rows in consistent order to reduce deadlock risk.
        long first = Math.min(fromId, toId);
        long second = Math.max(fromId, toId);
        lockAccount(first);
        lockAccount(second);

        int debited = jdbc.update("""
            UPDATE wallet_account
            SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """, amount, fromId, amount);

        if (debited != 1) {
            throw new IllegalStateException("Insufficient funds");
        }
        faultHook.checkpoint("AFTER_DEBIT");

        int credited = jdbc.update("""
            UPDATE wallet_account
            SET balance = balance + ?
            WHERE id = ?
            """, amount, toId);

        if (credited != 1) {
            throw new IllegalStateException("Destination not found");
        }
        faultHook.checkpoint("AFTER_CREDIT");
    }

    private void lockAccount(long id) {
        // Missing row throws and rolls back the transaction.
        jdbc.queryForObject(
            "SELECT id FROM wallet_account WHERE id = ? FOR UPDATE",
            Long.class,
            id
        );
    }
}
```

**Conditions for this example to be correct:**

- `@Transactional` must be applied by Spring when called **through the bean proxy**, backed by a transaction manager sharing the same `DataSource` used by `JdbcTemplate`. Calling `this.transfer(...)` inside the same bean bypasses the proxy interceptor in standard proxy configurations.
- Both `UPDATE`s and the `INSERT` run in **the same transaction**. Uncaught unchecked exceptions mark rollback under default Spring settings.
- `SELECT ... FOR UPDATE` locks both wallets in a stable ID order to reduce mutual wait between opposite transfers; it does not eliminate deadlocks if other lock orderings exist elsewhere.
- `CHECK (balance >= 0)` and `UPDATE ... AND balance >= ?` provide database-level defense, not Java checks alone.
- This code **rejects duplicate requests via primary key**, yet does not implement returning the previous outcome. Retries/idempotency are covered separately.
- Fault hooks are **controlled strictly by tests**; never take checkpoint names from clients/APIs allowing users to abort transactions.

## 5. A Mid-Transaction Error Must Roll Back Everything

### 5.1. Failure right after debiting

Suppose the `AFTER_DEBIT` hook throws `RuntimeException`. At that point, the DB transaction has executed `INSERT transfer_record` and `UPDATE wallet_account` for wallet A. Yet Java must not report success because crediting B has not completed.

```mermaid
sequenceDiagram
    participant T as Integration Test
    participant S as TransferService
    participant DB as PostgreSQL
    T->>S: transfer(requestId, A, B, 30.00)
    S->>DB: INSERT transfer_record (uncommitted)
    S->>DB: UPDATE A = A - 30.00 (uncommitted)
    S--xS: InjectedFault AFTER_DEBIT
    S->>DB: ROLLBACK
    S-->>T: Exception
    T->>DB: SELECT via new transaction/connection
    DB-->>T: A=100.00; B=50.00; transfer does not exist
```

**This is real rollback evidence**, because the debit SQL was processed by the database, yet post-exception committed state holds none of those changes.

### 5.2. Failure after crediting B, before commit

Injecting a fault at `AFTER_CREDIT` checks that all three SQL operations ran yet still rolled back. Expected results remain `A=100.00`, `B=50.00`, and zero `transfer_record` rows.

Do not only assert `assertThrows`. The method might throw **before sending the first SQL**; the test would pass without verifying rollback of executed writes. Place checkpoints after SQL operations and assert **every invariant**.

### 5.3. Constraint failures

For instance, existing `request_id`, invalid `amount`, or a foreign key pointing to a non-existent wallet:

- PostgreSQL checks constraints and reports an error.
- Spring JDBC usually translates integrity errors into `DataIntegrityViolationException` or subtypes like `DuplicateKeyException`.
- Never catch and ignore exceptions while leaving the transaction in an errored state. Some SQL errors put PostgreSQL transactions into **aborted** state until rollback or savepoint rollback.
- At the service boundary, exceptions must never be masked as a “partial success”.

If an external side effect (sending email, HTTP call, publishing a message) happens **before commit**, rollback does not undo that external effect. To “notify only after transfer commits”, use a **transactional outbox**: write an outbox row in the same transaction, and let a post-commit worker send and retry idempotently.

## 6. Integration Testing with Real PostgreSQL

With Java 17+, JUnit 5, Spring Boot 3.x, Testcontainers, and PostgreSQL, tests can use a dedicated DB instance. Examples assume the schema from section 3 is applied via migrations or SQL initialization in the test profile.

Conceptual dependencies: `spring-boot-starter-test`, `spring-boot-starter-jdbc`, PostgreSQL driver, Testcontainers PostgreSQL/JUnit Jupiter, and Spring's transaction manager. Exact artifact names/configs depend on your Spring Boot/Testcontainers version; **never test against a production database**.

### 6.1. Test container and isolated environment

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@Testcontainers
@Import(TransferIntegrationTest.FaultConfig.class)
class TransferIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    static final class InjectedFault extends RuntimeException {
        InjectedFault(String point) {
            super(point);
        }
    }

    static final class SwitchableFaultHook implements TransferFaultHook {
        volatile String failAt;

        @Override
        public void checkpoint(String point) {
            if (point.equals(failAt)) {
                throw new InjectedFault(point);
            }
        }
    }

    @TestConfiguration
    static class FaultConfig {
        @Bean
        @Primary
        SwitchableFaultHook testFaultHook() {
            return new SwitchableFaultHook();
        }
    }

    @Autowired TransferService transferService;
    @Autowired JdbcTemplate jdbc;
    @Autowired SwitchableFaultHook faultHook;

    @BeforeEach
    void resetData() {
        // Test must not be annotated @Transactional at class/method level.
        // Schema must exist from migrations/test initialization.
        faultHook.failAt = null;
        jdbc.update("DELETE FROM transfer_record");
        jdbc.update("DELETE FROM wallet_account");
        jdbc.update("""
            INSERT INTO wallet_account (id, balance)
            VALUES (1, 100.00), (2, 50.00)
            """);
    }

    BigDecimal balanceOf(long id) {
        return jdbc.queryForObject(
                "SELECT balance FROM wallet_account WHERE id = ?",
                BigDecimal.class, id);
    }

    int countTransfer(UUID requestId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*) FROM transfer_record WHERE request_id = ?
            """, Integer.class, requestId);
    }

    // @Test methods are shown in sections 6.2 and 6.3.
}
```

**Notes for applying the code:**

- `@DynamicPropertySource` points the datasource to the PostgreSQL container, not a developer or production DB. `@Container` manages the test container lifecycle.
- `@TestConfiguration` provides the `@Primary` test hook replacing the no-op bean in context. Reset the fault flag before each test; do not run tests sharing the hook in parallel without isolating instances/contexts.
- Do not annotate the whole test class with `@Transactional`: in Spring Test, the test transaction **rolls back at test end** by default; a service with `REQUIRED` propagation merely joins the test transaction, preventing “commit tests” from verifying real commits.
- Test data is reset before each case; for large suites, consider isolated schemas/containers, explicit transaction control, and order independence.
- `@SpringBootTest` requires a Spring Boot application/configuration in the project; `TransferService`, `TransferFaultHook`, and the schema must reside in the test's proper package/context. This snippet is an integration template, not a standalone zero-project file.

### 6.2. Testing successful commit

Add the following method to `TransferIntegrationTest`:

```java
@Test
void commitsAllChangesTogether() {
    UUID requestId = UUID.randomUUID();

    transferService.transfer(
            requestId, 1L, 2L, new BigDecimal("30.00"));

    // Service call through Spring proxy returned after commit.
    // Query outside any test transaction observes committed state.
    assertEquals(new BigDecimal("70.00"), balanceOf(1L));
    assertEquals(new BigDecimal("80.00"), balanceOf(2L));
    assertEquals(1, countTransfer(requestId));
}
```

**Value of this test:** if the `@Transactional` method really commits when the proxy returns, subsequent queries via `JdbcTemplate` outside an enclosing test transaction observe the final state. If a query reads inside the same uncommitted transaction, it sees **uncommitted** changes and gives a false positive.

When explicit verification from an independent connection is needed, open a fresh read transaction via `TransactionTemplate` or a separate datasource/query client; check both isolation and the absence of an enclosing test transaction.

### 6.3. Two rollback tests after SQL execution

```java
@Test
void rollsBackWhenFailureOccursAfterDebit() {
    UUID requestId = UUID.randomUUID();
    faultHook.failAt = "AFTER_DEBIT";

    assertThrows(InjectedFault.class, () ->
        transferService.transfer(
            requestId, 1L, 2L, new BigDecimal("30.00")));

    assertEquals(new BigDecimal("100.00"), balanceOf(1L));
    assertEquals(new BigDecimal("50.00"), balanceOf(2L));
    assertEquals(0, countTransfer(requestId));
}

@Test
void rollsBackWhenFailureOccursAfterCredit() {
    UUID requestId = UUID.randomUUID();
    faultHook.failAt = "AFTER_CREDIT";

    assertThrows(InjectedFault.class, () ->
        transferService.transfer(
            requestId, 1L, 2L, new BigDecimal("30.00")));

    assertEquals(new BigDecimal("100.00"), balanceOf(1L));
    assertEquals(new BigDecimal("50.00"), balanceOf(2L));
    assertEquals(0, countTransfer(requestId));
}
```

These two tests do not depend on JPA dirty-checking timing because they use `JdbcTemplate`: SQL `UPDATE`s execute before the checkpoint while the transaction remains uncommitted. Under JPA, `EntityManager.flush()` may be needed before the checkpoint to ensure SQL/constraints run at the right point, keeping in mind **flush is not commit** and still rolls back.

### 6.4. Constraint and duplicate request tests

```java
import org.springframework.dao.DataIntegrityViolationException;

@Test
void duplicateRequestCannotDebitTwice() {
    UUID requestId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("30.00");

    transferService.transfer(requestId, 1L, 2L, amount);

    assertThrows(DataIntegrityViolationException.class, () ->
        transferService.transfer(requestId, 1L, 2L, amount));

    assertEquals(new BigDecimal("70.00"), balanceOf(1L));
    assertEquals(new BigDecimal("80.00"), balanceOf(2L));
    assertEquals(1, countTransfer(requestId));
}

@Test
void insufficientFundsRollsBackRecord() {
    UUID requestId = UUID.randomUUID();

    assertThrows(IllegalStateException.class, () ->
        transferService.transfer(
            requestId, 1L, 2L, new BigDecimal("200.00")));

    assertEquals(new BigDecimal("100.00"), balanceOf(1L));
    assertEquals(new BigDecimal("50.00"), balanceOf(2L));
    assertEquals(0, countTransfer(requestId));
}
```

Key takeaway of the duplicate test: the DB rejects the duplicate request before debiting twice; **it is not yet a complete idempotent API**, because the client receives an exception. To return the prior success outcome, a handler outside the failed transaction must open a fresh transaction to read `transfer_record` by `request_id`, compare `fromId/toId/amount`, and return the persisted outcome if payloads match; same key with a different payload must report a conflict.

If you merely mock `repository.save(...)` to throw an exception, the test fails to prove the real unique constraint exists, SQL mappings have no errors, or previously executed `UPDATE`s rolled back.

## 7. Pitfalls of `@Transactional` in Testing

### 7.1. Auto-rolling-back tests can trick you into thinking service rollback works

```java
// CAUTION: Spring Test's transaction rolls back at test end by default.
@Transactional
@Test
void misleadingCommitTest() {
    transferService.transfer(requestId, 1L, 2L, amount);
    assertEquals(new BigDecimal("70.00"), balanceOf(1L));
}
```

Here the test sees changes because the service's `@Transactional(propagation = REQUIRED)` joined the test's transaction. Yet at test end the transaction rolls back; **real commit was never proven**.

Right approach for commit tests:

1. Avoid an outer test transaction, or use explicit test transaction control like `TestTransaction` when truly necessary.
2. Call the service method through the Spring bean proxy so the transaction opens/commits as configured.
3. After the service returns, read from a separate transaction/connection.
4. Assert both balances and the transfer record. You can also restart the DB in a separate durability test if configuration permits.

### 7.2. `@Transactional` bypassed via self-invocation

If a method in the same bean calls `this.transfer(...)`, the proxy interceptor may not run. Each SQL statement then executes in its own transaction/autocommit, creating half-completed updates.

Tests should follow the production call path (controller → application service → repository), not call an internal helper and assume proxies apply. With special propagations (`REQUIRES_NEW`, `NESTED`), verify both the transaction manager and actual call mechanics; do not assume all setups support savepoints identically.

### 7.3. Catching exceptions and continuing

```java
@Transactional
public void flawedOperation() {
    try {
        jdbc.update("INSERT INTO ..."); // May throw.
    } catch (RuntimeException error) {
        // Wrong: swallows error and proceeds to return 'success'.
    }
}
```

Spring rolls back by default for unchecked exceptions **if the exception escapes the transaction interceptor**. Catching and swallowing the error can leave Spring without rollback-only set, while PostgreSQL may already have put the transaction into aborted state. This leads to late commit failures, unexpected rollbacks, or unintended behavior.

With nested transactions, an inner branch marked **rollback-only** while the outer scope tries to commit can throw `UnexpectedRollbackException`. Tests must assert final database state, not just error messages.

### 7.4. Checked exceptions and rollback rules

In traditional Spring setups, rollback defaults to `RuntimeException` and `Error`; checked exceptions may **not** trigger rollback unless `rollbackFor` or matching policies are configured. If a method throws a checked business exception after executing SQL, write explicit tests stating expected commit/rollback behavior and verify the configuration.

Never assume “any exception triggers rollback” without checking the system's transaction policy and when the exception is thrown.

## 8. Failures Before Commit vs. Connection Loss at Commit

### 8.1. Three outcome categories

| Situation | What Can Be Concluded | Application Action |
| --- | --- | --- |
| Transaction manager receives `COMMIT` confirmation from DB | Transaction committed per DB guarantees and durability config. | Return success, record metrics, continue. |
| Failure inside transaction and rollback is confirmed | Uncommitted changes belonging to the transaction rolled back. | Return failure, retry **semantically** when appropriate. |
| Connection loss/timeout around `COMMIT`, no final result received | **Unknown**: DB may have committed despite client exception. | Reconcile by durable request key on a new connection; do not mint a new request ID to blindly retry. |

A server-rejected SQL error before commit is clearer than a network timeout; yet whenever a connection drops without a final response, you must consider what the DB may have executed.

```mermaid
sequenceDiagram
    participant J as Java client
    participant P as PostgreSQL
    J->>P: COMMIT
    P->>P: Records commit
    P--xJ: COMMIT response lost
    Note over J: Exception does not prove rollback
    J->>P: New connection: SELECT by request_id
    P-->>J: Committed outcome if record is found
```

**Important:** throwing `RuntimeException` at `AFTER_CREDIT` in Java only simulates a **pre-commit failure**, not **COMMIT succeeding while ACK is lost**. Hence the rollback tests in section 6 cannot replace recovery tests for unknown commits.

### 8.2. Testing unknown commits with fault injection at the right layer

An advanced test can use a network proxy (e.g. Toxiproxy), driver-level fault injection, or an isolated database environment to:

1. Send a request with a fixed `request_id = K`.
2. Induce a situation where the client misses the final commit result; log the event and error type.
3. **Never assume rollback**; once connectivity recovers, open a new session and look up `transfer_record WHERE request_id = K` on the authoritative primary.
4. If record `K` exists, verify payload and matching balances/entries; return the old outcome without debiting/crediting again.
5. If the DB is temporarily unreachable, retain **UNKNOWN/PENDING_RECONCILIATION** status per application contract; do not declare definitive failure.
6. If record `K` is absent and retries are permitted, **retry only with the same key K**, letting the unique constraint block double execution if the prior attempt actually committed or is still in flight.

**Do not confuse two experiments:** killing a PostgreSQL backend **before commit** may only test session-loss rollback; it does not prove lost ACK *after* commit. Properly testing unknown commits requires controlling/observing the `COMMIT` send point and return path, or testing recovery from both committed and uncommitted states.

### 8.3. Reconciliation protocol with request ID

A post-failure reconciliation service should work with durable DB records:

```sql
SELECT request_id, from_account_id, to_account_id,
       amount, status
FROM transfer_record
WHERE request_id = :requestId;
```

| Read-back Result | Decision |
| --- | --- |
| `SUCCEEDED` with matching payload | Return recorded success; do not run transfer again. |
| `SUCCEEDED` with different payload | Report idempotency key conflict; do not modify data. |
| Not found yet | Do not immediately claim “previous attempt rolled back”; check if still in flight and retry with **same key** per policy. |
| Authoritative DB unreachable | Keep unknown status, retry reconciliation with bounds, and notify appropriately. |

Reconciliation is reliable only when querying **the authoritative data source**; a lagging replica may not yet show a committed transfer. If read replicas must be used, ensure a mechanism confirms they caught up to the required point.

## 9. Testing PostgreSQL Errors and Retry Decisions

Common PostgreSQL SQLSTATE codes:

| SQLSTATE / Error | Common Meaning | Test Expectation |
| --- | --- | --- |
| `23505` | Unique violation | Transaction rejected/rolled back, no duplicate transfer created. |
| `23503` | Foreign key violation | No record written referencing a non-existent wallet. |
| `23514` | Check violation | Negative balances or invalid amounts forbidden. |
| `40001` | Serialization failure | Roll back and optionally retry **entire transaction** on a new transaction. |
| `40P01` | Deadlock detected | One transaction chosen as victim; roll back, retry with backoff when safe. |
| `55P03` | Lock not available (e.g. NOWAIT) | Abort/wait or retry per policy; do not treat all lock errors like deadlocks. |
| `57014` | Query canceled, possibly statement timeout | Identify where timeout occurred, roll back if needed; do not assume every disconnect rolled back. |
| Connection loss during `COMMIT` | No reliable outcome received | Reconcile by durable key; do not retry with a new request ID. |

Do not classify solely by exception message text. JDBC provides `SQLException.getSQLState()`; Spring wraps exceptions yet you should still capture operation ID, SQLSTATE, and constraint name in sanitized logs.

**Retries must happen at the right scope:** on `40001`/`40P01`, a failed transaction generally must re-execute from scratch in a new session/transaction after re-reading state and re-checking invariants. Retrying only the failed `UPDATE` inside an aborted transaction normally fails.

### 9.1. Deadlock or concurrent contention tests

Do not spawn two random threads hoping for a race. Use barriers/latches or a test database with controllable lock timing:

```text
Transaction T1                     Transaction T2
BEGIN                              BEGIN
LOCK account 1                     LOCK account 2
barrier: both hold a lock          barrier: both hold a lock
attempt LOCK account 2             attempt LOCK account 1
=> wait cycle; DB detects deadlock and picks victim
=> test verifies at least one transaction fails appropriately,
   without hardcoding that T1 or T2 always rolls back
```

In practice, fixed lock ordering prevents this exact schedule. Tests serve to **expose bugs if two code paths lock in opposite orders**, and post-fix tests confirm no wait cycle occurs on the reproduced schedule.

When running concurrency tests:

- Each thread uses its own transaction/connection; never share an `EntityManager` or mutable `Connection` across threads.
- Use finite timeouts on latches/futures so CI never hangs indefinitely.
- Seed clean initial state and inspect balances and totals after both transactions finish.
- Do not infer from one passing run that deadlocks cannot occur under any schedule.

### 9.2. Testing isolation by invariant type

Another test running two concurrent read-then-write transactions at `READ COMMITTED` exposes lost updates if Java computes the new balance and executes an unconditional `UPDATE balance = ?`. In our example, `UPDATE balance = balance - ? WHERE balance >= ?` plus row locks protects single-row invariants.

For **multi-row** invariants, consider predicate locking, `SERIALIZABLE`, guard row locks, unique/exclusion constraints, or ledger models. Choosing isolation levels is a business decision, not a “safer” label applied without measuring throughput and retry failures.

## 10. Savepoints and Subtransactions Are Not Independent Commits

In PostgreSQL, `SAVEPOINT` creates a rollback point **within the current transaction**:

```sql
BEGIN;

UPDATE wallet_account
SET balance = balance - 10
WHERE id = 1;

SAVEPOINT before_optional_step;

-- Suppose the auxiliary step fails, we can:
ROLLBACK TO SAVEPOINT before_optional_step;

UPDATE wallet_account
SET balance = balance + 10
WHERE id = 2;

COMMIT;
```

`ROLLBACK TO SAVEPOINT` does not undo operations **before** the savepoint, nor does it independently commit the work before the savepoint. If the outer transaction rolls back, all uncommitted changes are discarded.

In Spring, `Propagation.NESTED` can rely on savepoints when supported by the transaction manager/resource. `REQUIRES_NEW` differs: it creates an independent transaction that can commit separately from the outer transaction. If an audit log or outbox row **must roll back together with the main transaction**, putting it in `REQUIRES_NEW` is usually wrong.

**Test propagation with the exact configuration:** two differently annotated `@Transactional` methods do not prove two transactions were created if called via `this` or if the transaction manager lacks expected propagation support.

## 11. Post-Commit Failures and External Side Effects

Snippet:

```java
@Transactional
public void transferThenEmail(...) {
    // Debit A, credit B, write transfer to database.
    emailClient.sendConfirmation(...); // Not inside the DB transaction.
}
```

If the email sends yet the transaction rolls back, the user gets a false confirmation. If the DB commits yet the app crashes before sending the email, the notification is lost. DB transaction testing **is not enough** to prove end-to-end reliability across two systems.

A common solution is the **transactional outbox**:

```sql
CREATE TABLE transfer_outbox (
    event_id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES transfer_record(request_id),
    event_type TEXT NOT NULL,
    delivered_at TIMESTAMPTZ
);
```

During the transfer, insert the outbox row in **the same transaction** as the balance updates; a worker later sends the message/email and records completion. Test that rollback leaves no outbox row and commit persists both transfer + outbox row. Since workers can redeliver after lost ACKs, consumers/providers must be idempotent by event ID or business key rather than promising system-wide “exactly once” from a DB transaction alone.

## 12. Crash and Durability Tests: Verifying Within Scope

**Successful commit** and **durability** are related, yet neither is identical to a Java call returning. Determine which PostgreSQL settings are active (`fsync`, `synchronous_commit`, WAL/storage, replication/failover).

Advanced tests:

| Simulated Failure | Objective | Scope Limit of Conclusion |
| --- | --- | --- |
| Kill Java process after DB commit | Re-read transfer via a new service | Verifies data remains in DB, does not necessarily test DB crash. |
| Kill client connection before sending COMMIT | DB rolls back uncommitted session normally | Does not prove commit-ACK-loss. |
| Lost response after COMMIT processed by DB | Reconcile by request ID, no double-apply | Requires fault injection/exact timing observation at network layer. |
| Restart PostgreSQL after acknowledged commit | Restart and check data post-recovery | Proves only within the tested restart style and configuration. |
| Controlled DB crash/failover | Verify RPO/RTO, timeline, acknowledged data | Does not generalize to every disk loss or storage corruption. |
| Restore backup to point in time | Reconcile transfers before/after target | Belongs to backup/PITR testing, does not replace runtime rollback tests. |

Never kill database processes, drop proxy packets, or alter `fsync` in production for a “quick test”. These scenarios require an **isolated environment**, time budgets, snapshots, and recovery procedures.

## 13. Minimum Pre-Release Test Matrix

| ID | Fault Injection Point or Action | Final Data Expectation |
| --- | --- | --- |
| T01 | Valid transaction, no faults | A down 30, B up 30, one committed transfer. |
| T02 | Exception right after `INSERT transfer_record` | Unchanged balances, no transfer. |
| T03 | Exception after debit `UPDATE` on A | A/B unchanged, transfer rolled back. |
| T04 | Exception after credit `UPDATE` on B | A/B unchanged, transfer rolled back. |
| T05 | Insufficient funds | No negative balance, transfer does not exist. |
| T06 | Duplicate request ID | Not debited/credited twice; API reconciles old outcome when payload matches. |
| T07 | Duplicate request ID with different payload | No new write; returns conflict. |
| T08 | FK/`CHECK`/`UNIQUE` violation | Error classified, transaction rolled back cleanly. |
| T09 | Two concurrent transfers on same wallet | No lost updates; total balance and invariants hold. |
| T10 | Deadlock or `40001` | Failed transaction rolls back, bounded full-transaction retry. |
| T11 | Statement timeout pre-commit | No partial transaction; session closed/rolled back cleanly. |
| T12 | Lost commit ACK, DB has record `K` | Reconcile returns committed outcome; no double-apply. |
| T13 | Lost commit ACK, DB lacks record `K` | Retry same key per policy, do not mint new key. |
| T14 | DB unavailable during reconcile | `UNKNOWN`/pending; do not assume rollback. |
| T15 | Outbox insert fails | Transfer rolls back together in same transaction. |
| T16 | Successful commit + worker sends duplicate notifications | Idempotent consumer/provider, no duplicate effect. |
| T17 | Test accidentally wrapped in outer test transaction | Catch and fix test; must truly check commit outside test transaction. |
| T18 | Restart/restore in isolated environment | Reconcile data, schema, recovery target, and RPO/RTO. |

**Recommended checks:** assert exceptions/SQLSTATEs where appropriate, assert **both source and destination state**, transfer/outbox row counts, `request_id` uniqueness, non-negative balance invariants, and readability from a new transaction. Never rely on a single `SELECT COUNT(*)` to conclude all financial invariants hold.

## 14. Designing Stable Tests in CI

1. **Environment isolation:** use Testcontainers PostgreSQL or a CI-dedicated test database; DB user must have least privilege and no production secrets.
2. **Controlled schemas:** run production-like migrations (Flyway/Liquibase if used); never mutate schemas arbitrarily across tests.
3. **Deterministic data:** build fixtures with explicit SQL/transactions and reset between tests; no order dependency.
4. **Test boundaries:** never wrap commit tests in default-rollback `@Transactional`; open a fresh transaction when checking committed state.
5. **Precise fault injection:** checkpoints after SQL, resettable hooks, never controllable from HTTP requests.
6. **Non-flaky concurrency:** barriers/latches, finite timeouts, event order logging; run multiple schedules while accepting nondeterminism in which transaction DB picks as deadlock victim.
7. **Retries without hiding bugs:** bounded attempts and backoff; preserve request ID, log attempts/outcomes, and check final invariants.
8. **Operational evidence:** collect transaction latency, deadlock counts, SQLSTATEs, rollbacks, unknown commit counts, and reconciliation progress.
9. **Tiered test separation:** unit/integration run frequently; chaos/restart/failover run in isolated environments with proper recovery capability.
10. **Safe cleanup:** use dedicated test DBs; never delete real data or retry a financial operation in production to “check”.

A passing test has a narrow meaning: **it verified a hypothesis under the generated conditions and schedule**. Persistence test quality comes from the right scenario set, post-commit/rollback observation, reliable fixtures, and failure reproducibility.

## 15. Practice Lab

**Context:** a Java application transfers funds between two wallets. The database is PostgreSQL; the access layer uses Spring JDBC. Both wallets start with `100.00` and `50.00` respectively. The operation transfers `30.00` and writes `transfer_record`.

**Tasks:**

1. Create schemas `wallet_account` and `transfer_record` as in section 3, ensuring `CHECK`/FK/PK and decimal types.
2. Build `TransferService` with `@Transactional` boundaries, ordered wallet locking, conditional debit, and credit in one transaction.
3. Set up PostgreSQL Testcontainers; connect Spring Boot tests via `@DynamicPropertySource`. Ensure migrations run before tests.
4. Write a successful commit test and read from a new transaction/connection; assert A, B, and transfer record.
5. Build fault hooks `AFTER_DEBIT` and `AFTER_CREDIT`, throw unchecked exceptions at each checkpoint, and prove full rollback.
6. Test duplicate request ID violation, insufficient funds, missing destination wallet, and invalid amounts. Distinguish input validation from DB constraints.
7. Intentionally add `@Transactional` on the test class and observe the difference between “seeing uncommitted data” and “real commit”; fix the test to remove the false positive.
8. Write concurrency tests with two opposing transfers; measure lock wait times, verify no negative balances, and verify constant totals. Add a deadlock test with opposing lock orders in a test environment if needed.
9. Design a lost commit ACK experiment; from both record-present and record-absent outcomes, implement a retry protocol using the same `request_id` and verify no double-apply.
10. If an outbox exists, test that rollback includes outbox rollback; test duplicate worker delivery is idempotent.

**Self-assessment questions**

1. Why does `assertThrows` after a failure right at the start of a method fail to prove SQL statements rolled back?
2. Why can a commit test with `@Transactional` on the test method be a false positive?
3. Does `JdbcTemplate.update` returning an updated row count mean the transaction committed?
4. In Spring, what is the difference between an unchecked exception escaping the proxy and a checked exception without configured rollback rules?
5. How do you verify a transfer record committed instead of reading uncommitted data inside the same context?
6. Why must a PostgreSQL unique constraint on `request_id` be paired with payload comparison on retry?
7. Should deadlocks and serialization failures normally be retried at the SQL statement level or the whole transaction level?
8. Why does throwing an error before `COMMIT` fail to test the case where the DB committed yet the ACK was lost?
9. If `request_id` is not found immediately after a timeout, is that sufficient proof the prior transaction rolled back?
10. Why can an email sent before commit not be “rolled back” alongside the DB transaction?
11. How does `SAVEPOINT` differ from `REQUIRES_NEW` regarding independent commits?
12. Which measurements are needed to evaluate crash/restore tests against durability settings and RPO/RTO?

## Key Takeaways

Transaction testing must measure **final durable state**, not only code execution paths. Across multiple writes, prove they commit together or roll back together after failures at each checkpoint, verify from an independent transaction, and check invariants on real PostgreSQL.

Confirmed pre-commit rollback errors differ sharply from connection loss around commit. When outcomes are **unknown**, query authoritative state by durable request key, perform bounded retries with **the same request ID**, and avoid repeating external side effects. Combine constraint, concurrency, transaction propagation, outbox, and isolated recovery tests to safeguard persistence correctness in Java.
