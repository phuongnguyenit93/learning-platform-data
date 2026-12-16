# Rollback When an Error Occurs After Partial Data Modifications

## 1. Problem: Early Operations Succeed, a Later Operation Fails

A business transaction often performs multiple writes. For example, when transferring 100 balance units from account A to account B, the system may:

1. Subtract 100 from account A.
2. Add 100 to account B.
3. Insert a ledger record with `requestId` for auditing and duplicate prevention.
4. Complete the transaction and return the result.

If step 3 hits a `UNIQUE` constraint error, **are the two prior balance changes undone?** An HTTP error response or an exception in JUnit does not answer this question by itself. To prove rollback, you must read persistence state **after the transaction has finished**, compare against the initial snapshot, and confirm no partial data was persisted.

In the **Transactions** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we use integration testing to verify real interactions across **APIs, services, databases, messaging, and external dependencies**. Our practical toolkit includes **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**, aiming for tests stable and repeatable in CI.

This test type matters because many tests only verify the happy path: "record was written." Rollback testing goes further: **when an error occurs after partial writes, changes belonging to the same transaction must no longer appear in committed state**.

### After This Lesson, Learners Will Be Able To

- Explain *atomicity* and the limits of rollback within a single resource/transaction.
- Identify a **fault injection point** after at least one write operation has executed.
- Design Given–When–Then tests with pre-transaction snapshots and post-rollback assertions.
- Use Spring `@Transactional`, real JDBC/PostgreSQL, and Testcontainers to verify rollback.
- Distinguish rollback behavior for runtime exceptions, checked exceptions, caught exceptions, and `rollback-only` state.
- Analyze the impact of `REQUIRES_NEW`, `NESTED`, JPA `flush`, self-invocation, and separate transactions.
- Understand why a database rollback does not automatically undo an HTTP call or Kafka message already sent.
- Organize fixtures, cleanup, and logs so regression tests are order-independent in CI.

## 2. Atomicity: "UPDATED" Differs from "COMMITTED"

**Atomicity** in ACID requires that changes within a transaction either commit as a single unit or do not commit at all. An `UPDATE` statement succeeding inside a transaction does not mean the data has been committed.

Suppose A starts with 1,000 and B starts with 200:

| Moment | A inside transaction | B inside transaction | External state after completion |
|---|---:|---:|---|
| Before transaction | 1,000 | 200 | A=1,000, B=200 |
| After `UPDATE A -100` | 900 | 200 | Cannot conclude yet; transaction still open |
| After `UPDATE B +100` | 900 | 300 | Still uncommitted |
| `INSERT ledger` hits `UNIQUE` error | Transaction must handle failure | Transaction must handle failure | Inconclusive until rollback/commit finishes |
| After successful rollback | — | — | **A=1,000, B=200** |

At the PostgreSQL level, once an SQL statement fails inside a transaction, the transaction enters an aborted state; querying again inside the same transaction before rollback can fail with "current transaction is aborted." In tests, **wait for the transactional service call to return with an exception** so the transaction interceptor completes rollback, then query the database from a clean read context.

A test checking only `assertThrows(...)` can pass even if logic leaks a change into another transaction. A test checking only account A's balance afterward is insufficient if B or the ledger was written inconsistently. We must verify the **full set of business invariants**.

### Do Not Conflate Three Concepts

- **SQL sent:** the update statement ran, rows may be locked, and temporary changes exist inside the transaction.
- **Flush:** JPA/Hibernate synchronizes pending SQL to the database; **does not mean commit**.
- **Commit:** the transaction completes successfully, making changes durable per database guarantees.

Rollback undoes **uncommitted changes that actually belong to that transaction**. It does not turn back time or automatically revert operations committed in an independent transaction.

## 3. Identify the Transaction Boundary Before Designing the Test

A helpful transaction diagram:

```mermaid
sequenceDiagram
    participant T as JUnit Test
    participant P as Spring Transaction Proxy
    participant S as TransferService
    participant D as PostgreSQL
    T->>P: transfer(A, B, 100, requestId)
    P->>D: BEGIN transaction
    P->>S: Execute business method
    S->>D: UPDATE A: balance -= 100
    D-->>S: affected rows = 1
    S->>D: UPDATE B: balance += 100
    D-->>S: affected rows = 1
    S->>D: INSERT ledger(requestId)
    D--xS: Duplicate key / UNIQUE violation
    S--xP: Unchecked DataIntegrityViolationException
    P->>D: ROLLBACK transaction
    P--xT: Propagate exception
    T->>D: SELECT balances + ledger after rollback
    D-->>T: Original committed state
    T->>T: Assert all invariants
```

Key preconditions here:

1. `TransferService.transfer(...)` is called **through a Spring transactional proxy**, not internally via `this` in the same bean.
2. Both `UPDATE`s and the `INSERT` share **the same transaction manager and datasource**.
3. The final error causes Spring to trigger rollback per matching rules.
4. No other transaction has committed partial changes, and no external side effects need separate compensation.
5. The test does not wrap the service call inside an open JUnit transaction and rely on test rollback as fake evidence.

**The goal of the test is not merely seeing ROLLBACK in logs**, but observing that post-failure state matches pre-Act state across all defined invariants.

## 4. Designing a Tight Given–When–Then Scenario

### Given — Create Preconditions and a *Late* Failure

- Create accounts A and B with unique IDs, balances A=1,000 and B=200.
- Pre-seed a `transfer_ledger` record with a specific `requestId` to intentionally trigger a key collision when the service inserts.
- Ensure that record matches the schema, is committed, and does not belong to another test.
- Capture a pre-Act snapshot: both balances, plus the count and data of ledger rows for `requestId`.
- Ensure PostgreSQL Testcontainers and migrations/schemas are ready.

### When — Force Failure After Two Real Writes

- Call `TransferService.transfer(A, B, 100, requestId)`.
- The service executes both `UPDATE` statements via JDBC against PostgreSQL.
- The `INSERT transfer_ledger` step violates the primary key/unique constraint and throws `DataIntegrityViolationException`, an unchecked exception.
- The Spring transaction interceptor rolls back the transaction.

### Then — Verify Business Consequences

- Confirm the service call **throws the expected exception type** (not just "any error").
- Re-read A and B via JDBC after the transaction completes.
- Assert A=1,000 and B=200—no trace remains of either `UPDATE`.
- Assert only the pre-existing ledger record for that `requestId` exists, with no new row.
- Assert fixtures and other records were not altered unexpectedly.
- Clean up fixtures in proper relational order after the test.

A concise Gherkin scenario:

```gherkin
Feature: Balance transfer atomicity

  Scenario: Final ledger insert failure rolls back both balance updates
    Given account A has balance 1000
    And account B has balance 200
    And transfer_ledger already has a record with requestId R
    When transferring 100 from A to B with requestId R
    Then the operation fails due to duplicate requestId key
    And account A still has balance 1000
    And account B still has balance 200
    And no new ledger record is committed
```

Note: in a polished product, the service might check idempotency **before** modifying balances. This test deliberately places the constraint failure at the last operation to verify the **transaction boundary** guarantee; it does not recommend deferring ledger insertion after balance updates if the business contract requires checking duplicates upfront.

## 5. PostgreSQL Schema Highlighting the Tested Properties

A minimal schema created in the test environment by the application's migrations:

```sql
CREATE TABLE account (
    id UUID PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfer_ledger (
    request_id UUID PRIMARY KEY,
    from_account UUID NOT NULL REFERENCES account(id),
    to_account UUID NOT NULL REFERENCES account(id),
    amount BIGINT NOT NULL CHECK (amount > 0)
);
```

Notable characteristics:

- `account.id` and `transfer_ledger.request_id` are unique keys.
- `CHECK (balance >= 0)` enforces valid balances at the DB level.
- `FOREIGN KEY` requires ledger entries to reference real accounts.
- When the test attempts to INSERT an existing `request_id`, PostgreSQL raises a unique constraint error; Spring JDBC translates it to `DataIntegrityViolationException` under standard exception translation settings.

**Why real PostgreSQL?** A different in-memory database engine can handle transactions, locks, constraints, SQL dialects, and exception mapping differently. When verifying PostgreSQL production compatibility, Testcontainers bridges the gap between dev and CI.

Tests should not rewrite migrations or build schemas outside the product lifecycle; examples assume tables are created by the application's existing migrations. Hands-on exercises can add corresponding migrations to a real project.

## 6. Illustrative Production Code: Service Sharing One Transaction

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(
            UUID fromId, UUID toId, long amount, UUID requestId) {

        if (amount <= 0 || fromId.equals(toId)) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        int debited = jdbc.update(
            """
            UPDATE account
            SET balance = balance - ?
            WHERE id = ? AND balance >= ?
            """,
            amount, fromId, amount
        );
        if (debited != 1) {
            throw new IllegalStateException(
                "Source account absent or insufficient balance"
            );
        }

        int credited = jdbc.update(
            """
            UPDATE account
            SET balance = balance + ?
            WHERE id = ?
            """,
            amount, toId
        );
        if (credited != 1) {
            throw new IllegalStateException(
                "Destination account not found"
            );
        }

        // Deliberately placed AFTER both UPDATEs to test late rollback.
        jdbc.update(
            """
            INSERT INTO transfer_ledger
                (request_id, from_account, to_account, amount)
            VALUES (?, ?, ?, ?)
            """,
            requestId, fromId, toId, amount
        );
    }
}
```

Within the example's scope:

- `JdbcTemplate` uses the application's DataSource.
- Spring's transaction manager manages JDBC transactions on that DataSource.
- The `UPDATE` and `INSERT` statements run in the same transaction opened by `@Transactional`.
- The `UNIQUE` constraint triggers the failure without adding `if (testMode) throw ...` to production code.
- `DataIntegrityViolationException` is unchecked; Spring's default rule rolls back when it escapes the transactional method.

**Design scope limitation:** this example focuses on atomicity on failure. A real money transfer system also needs idempotency, concurrency control, locking/isolation, auditing, security, and reconciliation. This transaction test does not prove all of those properties.

## 7. Complete Integration Test with JUnit 5 and Testcontainers

The following example tests a real service bean rather than mocked repositories. It assumes the Spring Boot application includes `TransferService`, the schema migrations from section 5, Spring JDBC, JUnit Jupiter, AssertJ, Testcontainers PostgreSQL, and Docker. Setting `webEnvironment = NONE` is deliberate: the direct goal is **service transaction → PostgreSQL**, without needing the HTTP layer yet.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class TransferRollbackIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("transfer_it");

    @DynamicPropertySource
    static void postgresConnection(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TransferService transfers;

    private UUID sourceId;
    private UUID targetId;
    private UUID duplicateRequestId;

    @BeforeEach
    void seedCommittedFixture() {
        sourceId = UUID.randomUUID();
        targetId = UUID.randomUUID();
        duplicateRequestId = UUID.randomUUID();

        // Test method has no @Transactional:
        // each JDBC seed statement commits before the service is invoked.
        jdbc.update(
            "INSERT INTO account(id, balance) VALUES (?, ?)",
            sourceId, 1000L
        );
        jdbc.update(
            "INSERT INTO account(id, balance) VALUES (?, ?)",
            targetId, 200L
        );

        // Pre-existing valid record: the service's final INSERT
        // will violate the request_id PRIMARY KEY.
        jdbc.update(
            """
            INSERT INTO transfer_ledger
                (request_id, from_account, to_account, amount)
            VALUES (?, ?, ?, ?)
            """,
            duplicateRequestId, sourceId, targetId, 25L
        );
    }

    @Test
    void duplicateLedgerInsert_rollsBackBothBalanceChanges() {
        // GIVEN: pre-Act snapshot.
        assertThat(balance(sourceId)).isEqualTo(1000L);
        assertThat(balance(targetId)).isEqualTo(200L);
        assertThat(ledgerCount(duplicateRequestId)).isEqualTo(1L);

        // WHEN: two UPDATEs execute before the failing INSERT.
        assertThatThrownBy(() ->
            transfers.transfer(
                sourceId, targetId, 100L, duplicateRequestId
            )
        ).isInstanceOf(DataIntegrityViolationException.class);

        // THEN: observe AFTER the transactional proxy has rolled back.
        assertThat(balance(sourceId)).isEqualTo(1000L);
        assertThat(balance(targetId)).isEqualTo(200L);

        // Original ledger remains; no new insert committed.
        assertThat(ledgerCount(duplicateRequestId)).isEqualTo(1L);
        Long originalAmount = jdbc.queryForObject(
            "SELECT amount FROM transfer_ledger WHERE request_id = ?",
            Long.class, duplicateRequestId
        );
        assertThat(originalAmount).isEqualTo(25L);
    }

    private Long balance(UUID accountId) {
        return jdbc.queryForObject(
            "SELECT balance FROM account WHERE id = ?",
            Long.class, accountId
        );
    }

    private Long ledgerCount(UUID requestId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM transfer_ledger WHERE request_id = ?",
            Long.class, requestId
        );
    }

    @AfterEach
    void cleanup() {
        // Clean child records (FK) before cleaning accounts.
        if (duplicateRequestId != null) {
            jdbc.update(
                "DELETE FROM transfer_ledger WHERE request_id = ?",
                duplicateRequestId
            );
        }
        if (sourceId != null) {
            jdbc.update(
                "DELETE FROM account WHERE id = ?", sourceId
            );
        }
        if (targetId != null) {
            jdbc.update(
                "DELETE FROM account WHERE id = ?", targetId
            );
        }
    }
}
```

### 7.1. The Test Verifies Both the Error and Zero Partial Commit

There are four pieces of evidence:

| Evidence | How it is collected | Meaning |
|---|---|---|
| Failure occurs on expected path | `assertThatThrownBy(...).isInstanceOf(DataIntegrityViolationException.class)` | Constraint violation translated into an unchecked exception. |
| Account A not partially debited | Query `balance(sourceId)` after service throws | The debit before failure did not commit. |
| Account B not partially credited | Query `balance(targetId)` after failure | The credit before failure did not commit. |
| Ledger unchanged | Count by `requestId` and verify seeded `amount` | No partial ledger inserted; pre-existing row intact. |

Fixtures use unique random IDs per test; queries filter by those exact IDs rather than relying on total table row counts. `@AfterEach` cleans up rows by ID after assertions complete, enabling isolated or repeated runs.

### 7.2. Why Omit `@Transactional` on the Test Method?

Spring TestContext opens a **test-managed transaction** for test methods annotated with `@Transactional` and rolls it back by default when the test ends. Calling the service on the same thread lets it **join the test-opened transaction**. Then:

- After the service fails, the transaction may not have completed yet when assertions run.
- Data rolls back at test teardown, creating the illusion the product rolled back properly even if the use case's transaction boundary is broken.
- Some constraint errors put the JDBC/PostgreSQL transaction into an aborted state, rejecting further queries inside that transaction before rollback.

In this test, **omit `@Transactional` on the test class/method**. Call the service through its proxy so it manages its own transaction, let the exception escape and the transaction finish, and then inspect committed state via JDBC queries.

### 7.3. Why Trigger a Real Database Error?

An injected `throw new RuntimeException(...)` inside the method can also test rollback, yet if thrown **before any write occurs**, the test fails to prove prior modifications are undone. A `UNIQUE` error on the final INSERT has clear advantages:

- Both `UPDATE`s already executed earlier in the sample method.
- Real PostgreSQL detects the error.
- We can catch the Spring JDBC exception type and inspect full state after rollback.

However, the test depends on the sample service's SQL order. If refactored to check `requestId` duplicates upfront, the scenario no longer exercises "failure after two UPDATEs." You must then design a **different fault injection seam** to test rollback at the right point, rather than forcing production code into unnatural orderings.

## 8. Failure After *One* UPDATE: Testing Missing Destination Account

Beyond a final constraint failure, you can test the case where the source account was debited yet the destination account does not exist:

```java
@Test
void missingDestination_rollsBackDebit() {
    UUID absentTarget = UUID.randomUUID();
    UUID newRequest = UUID.randomUUID();

    assertThatThrownBy(() ->
        transfers.transfer(sourceId, absentTarget, 100L, newRequest)
    ).isInstanceOf(IllegalStateException.class)
     .hasMessageContaining("Destination account not found");

    assertThat(balance(sourceId)).isEqualTo(1000L);
    assertThat(balance(targetId)).isEqualTo(200L);
    assertThat(ledgerCount(newRequest)).isZero();
}
```

This snippet assumes placement inside `TransferRollbackIT` from section 7, reusing the `@BeforeEach` fixture. In the sample service, `UPDATE account SET balance... WHERE id=?` for the target affects 0 rows and throws an exception. If the transaction were missing or split into smaller transactions, the initial debit could commit partially and the source balance assertion would fail.

**Review note:** assertions check more than the exception type; they verify balances, the ledger, and data integrity.

## 9. Spring `@Transactional`: When Is Rollback Triggered?

### 9.1. Default Rollback Rules

In standard Spring declarative transactions, by default:

- `RuntimeException` and `Error` trigger rollback.
- Checked exceptions (such as `IOException`) **do not roll back by default** without explicit rules.
- `rollbackFor`, `noRollbackFor`, and application transaction policy settings can alter behavior.

Example configuring rollback on a checked exception:

```java
@Transactional(rollbackFor = IOException.class)
public void importOrder() throws IOException {
    repository.save(order);
    externalImporter.readAndValidate(); // may throw IOException
}
```

If `IOException` escapes the method and reaches Spring's transaction interceptor, this annotation instructs rollback. Do not scatter `rollbackFor = Exception.class` blindly everywhere: understand which error contracts must abort the transaction and which can return a business outcome after committing valid data.

Projects that override default rollback policies in framework configuration may differ from the standard defaults above. Check active transaction manager/annotation configurations before writing assertions for checked exceptions.

### 9.2. Catching an Exception and Returning Normally Can Commit

Counter-example:

```java
@Transactional
public TransferResult transferAndIgnoreFailure(...) {
    debitSource();
    creditTarget();
    try {
        notificationClient.notifyTransfer();
    } catch (IOException ex) {
        log.warn("notification failed", ex);
    }
    return TransferResult.SUCCESS;
}
```

If the exception is caught and the method returns normally, Spring's transaction interceptor **never sees that exception** to apply rollback rules. The transaction can commit; this may be completely valid if notification is non-essential, yet **wrong** if the contract requires cancelling the entire transfer on notification failure.

To roll back deliberately, rethrow an appropriate exception, configure `rollbackFor`, or mark the active managed transaction rollback-only. **Do not treat every logging/notification error as a reason to roll back business state**: the decision depends on the domain.

### 9.3. `rollback-only` and `UnexpectedRollbackException`

A method sharing a transaction may mark it rollback-only, while an outer method catches the exception and tries to return normally. At commit time, the transaction manager detects rollback-only and throws `UnexpectedRollbackException`. This signals that the outer caller expected a commit while an inner participant marked the transaction uncommittable.

In tests, never fix this by catching and ignoring `UnexpectedRollbackException`; identify which component marked rollback-only, which boundary intends to commit, and what error the contract requires returning to clients.

## 10. Propagation: Child Transactions Can Break "Everything Rolls Back"

This is easy to misunderstand in tests involving multiple repositories or services.

| Propagation | Common meaning | Impact on rollback testing |
|---|---|---|
| `REQUIRED` (default) | Joins current transaction, or creates a new one if none exists. | Operations in the same transaction roll back together. |
| `REQUIRES_NEW` | Suspends current transaction and creates an independent one. | The new transaction **can commit on its own**; outer rollback does not undo it. |
| `NESTED` | Creates a savepoint inside one physical transaction if supported by manager/resource. | Rollback to savepoint can preserve earlier work; not an independent DB commit. |
| `NOT_SUPPORTED` | Executes outside the current transaction (suspends it). | Writes may autocommit depending on API/connection; not guaranteed to roll back with outer. |
| `SUPPORTS` | Joins transaction if present; otherwise runs without one. | Behavior depends on caller and actual configuration. |

### 10.1. `REQUIRES_NEW` Makes Partial Commits Technically "Valid"

Example:

```java
@Service
class TransferService {
    private final AuditService audit;

    @Transactional
    public void transfer() {
        updateBalances();
        audit.writeAuditInNewTransaction();
        throw new IllegalStateException("Late failure");
    }
}

@Service
class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAuditInNewTransaction() {
        // INSERT audit, commits its own transaction.
    }
}
```

This illustrates a call going **through the `AuditService` bean proxy**. If the audit committed under `REQUIRES_NEW`, the outer transaction rolling back balances **does not delete the audit row**. That can be intentional (e.g., auditing failed attempts), or a bug if the system requires leaving zero trace. Tests must state the contract clearly:

- If all rows must be atomic: do not place that write in an independently committing transaction.
- If failed audits must persist: assert the audit row **still exists** while balances rolled back.
- If the independent audit records only "attempted" rather than "succeeded," verify the audit status to prevent misleading signals.

### 10.2. `NESTED` Is Not Always Available

`NESTED` depends on savepoint support in the transaction manager and driver/resource. With JDBC and a compatible manager, partial rollback to a savepoint works; with JPA or other stacks, nested semantics may not behave as expected. Never assume `@Transactional(propagation=NESTED)` works uniformly across every stack or handles distributed transactions.

### 10.3. Self-Invocation Bypasses Proxies

By default in Spring proxy mode, `@Transactional` does not apply to internal `this.innerMethod()` calls. If a non-transactional outer method calls an annotated internal method on the same instance, no transaction may open as expected.

Always test through **Spring-managed beans/proxies**, and extract methods into separate beans or use explicit transaction management when independent boundaries are needed. Never instantiate `new TransferService(...)` and expect annotations to activate.

## 11. JPA `flush`, Persistence Context, and Inspecting Real State

With Spring Data JPA/Hibernate, code like:

```java
@Transactional
public void createOrderAndFail() {
    Order order = repository.save(new Order(...));
    entityManager.flush();
    throw new IllegalStateException("late failure");
}
```

can send a real `INSERT` to the database on `flush()`, yet the transaction **has not committed**. When the unchecked exception exits the transaction proxy, all changes in the transaction roll back.

Distinguish:

- `repository.save()` may only register the entity in the persistence context, depending on ID strategy and flush mode.
- `entityManager.flush()` forces pending SQL out, useful for ensuring constraint errors trigger **before the method exits**, yet **does not commit**.
- `entityManager.clear()` or reading via JDBC/a new transaction avoids relying on cached entities.
- Transactions can throw errors at commit if flush did not run earlier; `assertThrows` wrapping the **proxied** call catches commit-time errors too.
- Once a PostgreSQL transaction has failed due to an SQL error, additional queries inside that same transaction before rollback may be rejected.

**How to observe:** wait for the transactional method to complete/throw, query using a reader outside the failed transaction, and verify committed state. With JPA, avoid reading back the object just passed to `save()` and claiming DB rollback worked.

## 12. Over HTTP: Returning an Error Does Not Prove the DB Rolled Back

To test the web layer too, extend the test to:

```text
JUnit TestRestTemplate
   POST /api/transfers
        |
        v
Spring Controller
        |
        v
TransferService @Transactional
        |
        v
PostgreSQL Testcontainers
        |
        v
ControllerAdvice translates exception to HTTP response
```

The test sends real HTTP via `@SpringBootTest(webEnvironment = RANDOM_PORT)`, then:

1. Asserts response status per the **defined API contract** (e.g., HTTP `409 Conflict` for duplicate `requestId`).
2. Queries accounts and ledger via JDBC after the HTTP request ends.
3. Asserts A and B remain unchanged and the ledger has no new row.
4. If idempotent, checks the specific error code/body rather than just generic 4xx/5xx.

Pseudocode example for the Then step:

```java
ResponseEntity<ApiError> response = http.postForEntity(
    "/api/transfers", request, ApiError.class
);
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CONFLICT);

assertThat(jdbc.queryForObject(
    "SELECT balance FROM account WHERE id = ?",
    Long.class, sourceId
)).isEqualTo(1000L);
assertThat(jdbc.queryForObject(
    "SELECT balance FROM account WHERE id = ?",
    Long.class, targetId
)).isEqualTo(200L);
```

This test assumes the controller maps `DataIntegrityViolationException` or a domain exception to `409`; Spring Boot **does not automatically guarantee** every duplicate key maps to 409. Assert according to your application's real contract.

### HTTP Test Transaction Trap

`@Transactional` on a JUnit method with `RANDOM_PORT` manages only the **test thread's** transaction. The HTTP server processes requests on **another thread** and commits/rolls back its own transaction. A test-managed rollback at the end of the method **does not delete** server-committed data. Therefore:

- Seed committed fixtures before HTTP requests.
- Never use JUnit's rollback as proof of service rollback.
- Clean up created/seeded rows by `requestId` or use an isolated database/schema.
- With async consumers, await necessary completion before cleanup or destroy isolated per-suite environments.

## 13. DB Rollback Does Not Undo Kafka, HTTP, or External Systems

A local Spring transaction on PostgreSQL **does not cover** every network call made by the application.

```mermaid
flowchart TD
    R["HTTP request"] --> S["OrderService @Transactional"]
    S -->|"INSERT orders"| DB[("PostgreSQL transaction")]
    S -->|"Send event"| K[("Kafka broker")]
    S -->|"Call provider"| E["External HTTP API"]
    S --> F{"Error occurs afterward?"}
    F -->|"Yes"| RB["DB transaction ROLLBACK"]
    RB -.->|"Does not delete event"| K
    RB -.->|"Does not revert side effect"| E
```

Suppose a service:

1. Writes an order in PostgreSQL (uncommitted).
2. Sends an email or payment charge to an external API.
3. Hits an error and rolls back the database.

The DB rollback **does not cancel the sent email or the payment already recorded by the external provider**. If a Kafka event was published and accepted by the broker before rollback, that message does not vanish either just because the DB rolled back. Producer/broker transactions are a separate mechanism and should not be assumed atomic with the DB by default.

### 13.1. Transactional Outbox Reduces Lost-Event Risk

A solution for workflows needing post-commit events:

- Inside **one DB transaction**, write the business row and the `outbox` row.
- If an error occurs inside the transaction: **both rows roll back**.
- After commit, an independent relay reads the outbox and publishes to Kafka.
- Because the relay can retry and produce duplicates, consumers must be idempotent per contract.

An outbox rollback test must assert that **neither a new business row nor a new outbox row appears** when the transaction fails. A happy-path test must separately verify the relay/consumer; a rollback test alone does not prove at-least-once delivery, retries, or duplicate handling.

### 13.2. Sagas and Compensating Actions

When a workflow spans multiple independent services/databases, *sagas/compensations* may be needed rather than hoping for a single local rollback across all of them. For instance, if payment succeeded yet shipping creation failed, the workflow can issue a refund command and update state via compensation.

**Compensation is not ACID rollback**: it is a new business action that can itself fail, retry, or be duplicated. Tests must observe final state, idempotency, and eventual consistency timing, not merely assert the transaction manager issued a ROLLBACK.

## 14. Mistakes That Make Rollback Tests Pass Falsely

### 14.1. Error Occurs Before the First Write

If the service validates input upfront and throws `IllegalArgumentException`, balances remain untouched. A test named "rolls back after update" can pass even though zero SQL writes ran.

**Fix:** pick a failure point guaranteed to execute **after** the writes under test—such as a duplicate key on the sample service's final INSERT, or a controlled fault-injection seam after repository/DB writes occur.

### 14.2. Asserting Only the Exception

`assertThrows(Exception.class, ...)` without reading the DB only proves an error occurred. Replace with the exact exception type plus before/after snapshots of all relevant rows.

### 14.3. Mocking Repositories Carrying the Core Risk

If the goal is PostgreSQL atomicity, mocking `JdbcTemplate` or `OrderRepository` fails to test real transactions. Keep real DataSource and DB engines; mock only **out-of-scope** dependencies and explicitly state the scope of evidence.

### 14.4. Annotating the Test with `@Transactional` and Relying on Teardown Rollback

A test can pass because JUnit itself rolled back all fixtures and service writes together, not because the service managed transactions properly. Avoid test-managed transactions when verifying that a service rolls itself back on failure.

### 14.5. Catching Exceptions Inside the Service and Returning Normally

If the service swallows an unchecked exception before the transaction interceptor sees it, the transaction can commit partial writes. Define explicit error and rollback policies; never fix failing tests by removing balance assertions.

### 14.6. `REQUIRES_NEW` Commits Partially

A helper/audit method running in its own transaction can commit before the outer transaction fails. If invariants forbid any partial write, this is a design bug. If the audit must persist, tests must assert the intended state explicitly.

### 14.7. Confusing Flush with Commit or Reading from Cache

`saveAndFlush()` is not commit. Queries hitting cached entities can misreport post-rollback state. Use JDBC or a fresh persistence context after transaction completion.

### 14.8. Reading the Wrong Database/Schema

The app may connect to PostgreSQL container A while the test probe queries database B or another schema. Both balances appearing "unchanged" proves nothing. Share the Testcontainers-configured endpoint and verify fixtures write to and read from the same datasource.

### 14.9. Unisolated Fixtures or Cleanup Corrupting Results

If an earlier test left behind a `requestId`, the constraint may fail earlier or hit an unintended branch. Use unique UUIDs, deliberate seeding, and per-ID cleanup. Never assert "zero rows across all accounts" on a shared database.

### 14.10. Mistaking External Side Effects for Successful Rollback

A Kafka event or HTTP call can still produce side effects even if DB rows reverted. Never claim "the whole system rolled back" when observing only PostgreSQL. State tested boundaries clearly.

## 15. Designing Fixtures, Timeouts, and Logs for CI Stability

| Factor | Recommended practice | Risk avoided |
|---|---|---|
| Database engine | PostgreSQL Testcontainers with explicit image/tag | SQL/constraint mismatches between H2 and PostgreSQL. |
| Schema | Real application migrations on test DB | Tests assuming stale/wrong table structures. |
| Fixtures | Unique account IDs and `requestId`; fixed balance snapshots | Cross-test data causing flaky pass/fail. |
| Transaction boundary | Invoke service bean via proxy; test method has no `@Transactional` | False greens from test rollback substituting for product rollback. |
| Failure point | DB constraint failure after intended writes | Tests passing without real partial writes occurring. |
| Observation | JDBC queries after service proxy finishes exception handling | Reading unfinished transactions or JPA caches. |
| Cleanup | Delete ledger before accounts, scoped to test IDs | FK violations or data leaks across runs. |
| Diagnostics | Log `requestId`, SQLSTATE, before/after balances, failure phase | Distinguishing rollback bugs from fixture issues. |
| Parallelism | Isolated databases/schemas or conflict-free IDs/cleanup | Key collisions, lock races, order dependence. |
| Scope | Separate DB tx from Kafka/HTTP side effects | Over-claiming beyond collected evidence. |

### Do Not Edit Assertions to Cure CI Failures

If a test flakes in CI, first check:

- Is the PostgreSQL container ready and have migrations completed?
- Did Spring TestContext create the expected transaction manager, datasource, and proxy?
- Did fixtures commit before Act, or are they still inside a test transaction?
- Are parallel tests sharing rows/keys?
- Is a background consumer/scheduler modifying balances after rollback?
- Did the exception trigger on the final INSERT or earlier?
- Which connection/schema did assertions read from, and had the transaction finished?

Raise timeouts only when evidence shows a genuine timing wait is required. For synchronous service rollbacks, DB state is readable immediately **after the transactional proxy throws**; no fixed `Thread.sleep` is needed.

### Preserving Traces on Failure

```text
TEST: TransferRollbackIT.duplicateLedgerInsert_rollsBackBothBalanceChanges
RUN_ID: it-<uuid>
DATABASE: PostgreSQL Testcontainers, schema version <migration-id>
BEFORE: source=1000, target=200, ledgerCount(requestId)=1
ACT: transfer(sourceId, targetId, amount=100, requestId=existing)
ERROR: DataIntegrityViolationException / PostgreSQL unique constraint
AFTER: source=?, target=?, ledgerCount(requestId)=?
EXPECTED: source=1000, target=200, ledgerCount=1
TRANSACTION: service @Transactional, no test-managed transaction
```

Replace placeholders with **real** values from a failed run when assembling a reproduction bundle; never fabricate logs or state. Never store passwords, tokens, or sensitive data. If AFTER queries fail due to lost connectivity, report the observation failure rather than claiming rollback passed.

## 16. Practice Exercise: Extending Rollback Testing

Suppose an ordering app has `orders`, `order_items`, and `outbox` tables. Order creation performs:

1. INSERT `orders` with status `NEW`.
2. INSERT two `order_items`.
3. INSERT `outbox` with event `OrderCreated`.
4. Commit transaction.

### Task A — Failure After Writing the First Item

Inject an intentional constraint error on the second item **after** the first item is inserted. Using real PostgreSQL and invoking the service via its transactional proxy, assert zero `orders`, `order_items`, or `outbox` rows exist for `requestId`.

**Note:** if JPA defers SQL, call `flush` at the appropriate point so the error lands at the intended step; flush is not commit.

### Task B — Distinguishing Runtime and Checked Exceptions

Propose two tests:

- When `IllegalStateException` escapes the transactional method: all writes roll back.
- When a checked exception escapes: compare behavior against the configured `rollbackFor`. Never assume all projects share the same policy; document the exact rule tested.

### Task C — Independently Committed Transaction

Have `AuditService.writeAttempt()` run with `REQUIRES_NEW` to record "attempted" before the use case fails. Determine:

- `orders`/`order_items` must roll back.
- Should `audit_attempt` persist per business rules?
- How must assertions change when audit is designed to commit independently?

"Every table must be empty" is not always right; **per-transaction invariants** determine expected state.

### Task D — Events Sent to a Broker

Instead of sending to Kafka before commit, use an outbox. Design one rollback test verifying neither `orders` nor `outbox` gains a row. Design a separate happy-path test verifying the real relay and consumer work after commit. Explain why checking PostgreSQL rollback alone is not enough to claim an external broker event was revoked.

### Assertion Table Template

| Component | Before Act | Expected after error | How to observe |
|---|---|---|---|
| `orders` by `requestId` | 0 | 0 | JDBC query with exact `requestId`. |
| `order_items` by `orderId`/`requestId` | 0 | 0 | Join/query matching schema. |
| `outbox` by `eventId`/`requestId` | 0 | 0 | Query DB after transaction rollback. |
| `audit_attempt` under `REQUIRES_NEW` | 0 | Per contract: 0 or 1 | Independent query, explaining why. |
| Kafka topic | No record for `requestId` | Should have no event for failed tx per outbox contract | Separate Kafka probe if verifying producer path. |
| HTTP response | — | 4xx/5xx per API contract | `TestRestTemplate` and matching controller mapping. |

**Passing criteria:** failure occurs after at least one real write; transaction scope is explicitly stated; all assertions inspect the right datasource after transaction completion; results are independent of prior tests and never imply DB rollback reverts external side effects.

## 17. Pre-Merge Review Checklist

- [ ] Identified clearly which operations belong to the same transaction?
- [ ] Created valid, unique fixtures committed before Act?
- [ ] Failure point sits **after at least one executed write**, not before all operations?
- [ ] Test invokes Spring bean via transactional proxy without self-invocation bypass?
- [ ] DataSource and transaction manager cover all repositories/JDBC operations needing rollback?
- [ ] Asserted the matching exception and compared **before/after snapshots** of all key data?
- [ ] Test avoids relying on teardown rollback to produce false-green results?
- [ ] Post-exception queries run outside the failed transaction and avoid the JPA first-level cache?
- [ ] Unchecked/checked rules, `rollbackFor`, and caught exceptions tested?
- [ ] `REQUIRES_NEW`/`NESTED` and savepoints accounted for if used?
- [ ] DB constraints, isolation, and migrations tested on a real engine via Testcontainers?
- [ ] Never claimed DB rollback revokes Kafka events or HTTP calls?
- [ ] When using an outbox, asserted rollback of both business and outbox rows?
- [ ] Cleanup never masks root errors and never interferes with parallel tests?
- [ ] Test goals, evidence limits, and reproduction logs clearly documented?
- [ ] Build/CI actually discovers and runs this integration test without skipping?

## 18. Self-Check Questions

**1. Do two successful `UPDATE`s before a failing `INSERT` mean the `UPDATE`s committed?** No. Inside a transaction they may have executed, yet roll back when the final error aborts all uncommitted changes.

**2. Why check both A and B balances after the exception?** Seeing only an exception does not prove no partial commit occurred. You must observe committed state in a real DB against the initial values.

**3. Does JPA `saveAndFlush()` prevent rollback?** No. Flush sends SQL to the DB without committing; when the transaction rolls back, its changes are still undone.

**4. Why can placing `@Transactional` on the JUnit method make a rollback test falsely green?** The test-managed transaction can wrap the service call and roll back at teardown, hiding a service that lacks proper transaction boundaries of its own.

**5. Do checked exceptions roll back by default in Spring?** Not under standard default rules; `rollbackFor` or custom policy is required. `RuntimeException`/`Error` roll back by default.

**6. If a service catches an exception and returns normally, does the transaction roll back automatically?** Never assume so. Without rollback-only marking or an exception reaching the interceptor, the transaction may commit; verify error policies and expectations.

**7. Does an outer transaction rollback delete rows committed by `REQUIRES_NEW`?** No. `REQUIRES_NEW` uses an independent transaction and commits separately.

**8. Does a PostgreSQL rollback undo an HTTP charge already made at an external provider?** No. Business compensation/orchestration is required; local DB transactions do not cover side effects committed by external providers.

**9. If a rollback test passes using Mockito-mocked repositories, does it prove PostgreSQL atomicity?** No. It tests only mock behavior; a real DB engine and transaction manager are needed to guard persistence boundaries.

**10. Why is an outbox helpful for rollback testing with Kafka?** Because business rows and outbox rows are written in the same DB transaction, pre-commit failures roll back both, while the relay publishes only after commit by design.

**Conclusion:** Testing rollback when an error occurs after partial writes must prove **atomicity through committed state**, rather than stopping at exceptions or HTTP statuses. Induce failure at a controlled late point, run real repositories and transaction managers on PostgreSQL Testcontainers, re-read all relevant rows after transaction rollback, and distinguish independent transactions from external side effects. That turns rollback from an assumption about `@Transactional` into repeatable integration evidence in CI.
