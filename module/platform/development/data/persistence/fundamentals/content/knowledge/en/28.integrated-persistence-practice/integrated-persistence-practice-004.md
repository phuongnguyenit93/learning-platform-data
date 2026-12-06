# Verifying Unique Constraints Under Concurrent Requests

## 1. Practice Problem: Two Registration Requests with the Same Email

A Java system manages accounts across multiple organizations (*tenants*). A business rule states that **within the same tenant, two accounts cannot share the same normalized email address**. Different tenants are still permitted to use the same email because identity is scoped per organization.

When a user submits a registration form, the service typically executes:

1. Check whether the email is already in use.
2. If not, create the new account.
3. Return success.

That flow looks safe when tested sequentially. But what happens when **two requests arrive concurrently** and both read that the email does not exist yet?

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant D as PostgreSQL
    A->>D: SELECT email exists?
    D-->>A: No
    B->>D: SELECT email exists?
    D-->>B: No
    A->>D: INSERT email
    B->>D: INSERT same email
    Note over A,B: Both pass the pre-check
```

If you rely solely on a pre-check `SELECT` and Java-side validation, both requests can conclude they are allowed to create the account. **Uniqueness rules must be enforced at the authoritative write store**, typically via a database unique constraint or unique index, with the application handling conflicts as an expected business outcome.

This lesson belongs to the **Integrated Persistence Practice** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners combine schema design, SQL, transactions, isolation levels, JDBC/Spring, concurrency testing, idempotency, multi-tenant security, migrations, observability, and recovery. The goal is not just seeing PostgreSQL throw an error, but **proving an invariant holds after requests genuinely contend**.

> **Invariant to verify:** For every `(tenant_id, normalized_email)` pair, in every committed database state, there is **at most one corresponding account**. Two requests attempting to create that pair concurrently must never produce two valid rows.

## 2. Practice Completion Criteria

After this lesson, you must be able to build a repeatable test and clearly explain:

| Criterion | Required Result |
| --- | --- |
| Data rules | Emails are normalized per chosen policy; uniqueness is tenant-scoped |
| Schema | Database has an actual unique index/constraint protecting the business key |
| Contention | Two independent transactions both observe “absent” before attempting to write |
| Contention outcome | Only **one** request creates the account; the other encounters conflict per chosen mechanism |
| Final state | Querying from a new connection finds exactly **one** row for the business key |
| Tenant isolation | The same email in **two different tenants** can coexist |
| Transactions | The failing request rolls back cleanly without leaving the connection in an aborted transaction state |
| Application errors | Distinguish `23505` from connection errors, data errors, or serialization failures |
| Retry handling | Prevent duplicate requests from becoming duplicate accounts; distinguish idempotency from uniqueness |
| Repeatability | Tests are independent of prior data, enforce timeouts, and never hang indefinitely |

**Example scope:** PostgreSQL and Java 17+, JDBC with JUnit 5/Testcontainers. SQL and PostgreSQL features may differ in MySQL, SQL Server, or embedded databases. All schema creation/deletion steps in this lesson run solely on an **isolated practice database**, never against production.

## 3. Exact Definition of “Unique”

Before writing SQL, answer seemingly small questions that define the **actual business key**:

- Are `Alice@example.test` and `alice@example.test` considered the same?
- Are leading and trailing spaces stripped?
- Are empty strings or `NULL` emails allowed?
- Is uniqueness global across the system or per tenant?
- Does a deactivated account continue to hold its email?
- Can one person have multiple accounts or email aliases?
- Are Unicode, collation, and normalization rules stable across software versions?

In this practice, we **explicitly choose a simple policy**:

1. Every record requires non-null, non-whitespace-only `tenant_id` and `email`.
2. Normalize using `lower(btrim(email))` in PostgreSQL.
3. Enforce uniqueness on `(tenant_id, lower(btrim(email)))`.
4. Assigned emails remain reserved even if the account is not yet activated; there is no email-reuse mechanism for soft-deleted accounts in this example.

Here `lower(btrim(...))` is the **chosen practice rule**, not universal email normalization. Real policies must consider Unicode, collations, email ownership verification, provider rules, and alias edge cases; never blindly merge accounts just because two normalized strings match.

## 4. Designing the Schema and Unique Index in PostgreSQL

On a **dedicated PostgreSQL test instance**, create the table:

```sql
CREATE TABLE practice_accounts (
    tenant_id UUID NOT NULL,
    account_id UUID NOT NULL,
    email TEXT NOT NULL CHECK (btrim(email) <> ''),
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE UNIQUE INDEX uq_practice_accounts_tenant_email_normalized
ON practice_accounts (tenant_id, lower(btrim(email)));
```

We use a **unique expression index** because the key compares by `lower(btrim(email))` rather than raw `email`. A unique index enforces the invariant on every `INSERT` or `UPDATE email`, including writes from JDBC, ORMs, import jobs, or older application versions.

Key distinctions:

- `PRIMARY KEY (tenant_id, account_id)` protects record identity, which is **different** from the email business key.
- `UNIQUE (tenant_id, email)` on raw email has different semantics if the DB is case-sensitive; it does not replace the expression index above.
- `CHECK (btrim(email) <> '')` rejects empty/whitespace-only strings; `NOT NULL` forbids null. `CHECK` alone does not reject null in PostgreSQL because an expression evaluating to `UNKNOWN` is not treated as a violation.
- Different tenants are allowed to share a normalized email because `tenant_id` is part of the unique key.
- An expression unique index enforces uniqueness, yet it is **not automatically a table-level `UNIQUE` constraint attachable via `ADD CONSTRAINT ... USING INDEX`**. When inspecting metadata, check `pg_index` as well as `pg_constraint`.

### Verifying the Index Is Actually Valid

```sql
SELECT idx.indexrelid::regclass AS index_name,
       idx.indisunique,
       idx.indisvalid,
       idx.indisready,
       pg_get_indexdef(idx.indexrelid) AS index_definition
FROM pg_index AS idx
WHERE idx.indrelid = 'practice_accounts'::regclass
ORDER BY idx.indexrelid::regclass::text;
```

The output should list `uq_practice_accounts_tenant_email_normalized` with `indisunique = true`, `indisvalid = true`, and ready status. A failed `CONCURRENTLY` index build can leave an **invalid** catalog entry; merely seeing an index name does not prove it is enforcing uniqueness.

## 5. Sequential Test to Verify Normalization and Scope

Run the following commands **only in the practice DB**:

```sql
-- Tenant A first registration: succeeds.
INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('11111111-1111-4111-8111-111111111111',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1',
     ' Alice@Example.test ', 'Alice A');

-- Same tenant, duplicate normalized email: must be rejected.
INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('11111111-1111-4111-8111-111111111111',
     'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2',
     'alice@example.test', 'Duplicate Alice');
```

The second statement must fail with a unique violation (`SQLSTATE 23505`). Inside an explicit transaction, the PostgreSQL transaction containing the failed statement is marked aborted and requires `ROLLBACK`; in per-statement auto-commit mode, transaction handling depends on the client.

Inserting the same email in a different tenant is allowed:

```sql
INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('22222222-2222-4222-8222-222222222222',
     'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1',
     'ALICE@example.test', 'Alice B');

SELECT tenant_id, lower(btrim(email)) AS normalized_email,
       COUNT(*) AS account_count
FROM practice_accounts
GROUP BY tenant_id, lower(btrim(email))
ORDER BY tenant_id, normalized_email;
```

The valid result is a count of 1 for each `(tenant_id, normalized_email)` pair, even when the same email appears across different tenants.

**Operational note:** After the sequential test, use a **fresh database or separate test keys** for the concurrency test; if the email already exists beforehand, both requests will fail and you will not observe the “both saw absent” state.

## 6. Why `SELECT` Then `INSERT` Fails to Hold the Invariant

A common implementation:

```java
// PSEUDOCODE — contains a race condition.
if (!accountRepository.existsByTenantAndNormalizedEmail(
        tenantId, normalizedEmail)) {
    accountRepository.insert(tenantId, email);
    return "CREATED";
}
return "ALREADY_EXISTS";
```

Each individual call is logically sound, yet **the gap between `SELECT` and `INSERT`** is not locked by an atomic invariant. Two transactions can both observe no existing row and both proceed to write.

Under PostgreSQL `READ COMMITTED`, a typical schedule looks like:

| Time | Transaction A | Transaction B | State |
| --- | --- | --- | --- |
| T1 | `BEGIN` | `BEGIN` | Email absent |
| T2 | `SELECT` → 0 | | A sees absent |
| T3 | | `SELECT` → 0 | B also sees absent |
| T4 | `INSERT` → creates uncommitted tuple | | Contended key in unique index |
| T5 | | `INSERT` same unique key → may **wait** | B waits for A's outcome |
| T6 | `COMMIT` | | A's row becomes committed |
| T7 | | `INSERT` rejected with `23505` | B must roll back |
| T8 | | `ROLLBACK` | Only one row remains |

If A **rolls back** instead of committing, B can proceed and insert successfully. Never treat which request wins as predetermined by connection open order, thread ID, or Java call timing.

**Bottom line:** a pre-write `SELECT` is useful for early user-friendly messages and permission/workflow checks, but it is **never the final line of defense**. The unique index arbitrates contention at the authoritative write step.

## 7. Manual Practice: Two Sessions and the Same Key

Open **two separate `psql`/SQL client windows**, both connected to the test database with the table created. Ensure no row exists yet for the scenario's tenant and email:

```sql
-- Check in a separate session before starting the two transactions.
SELECT COUNT(*)
FROM practice_accounts
WHERE tenant_id = '33333333-3333-4333-8333-333333333333'
  AND lower(btrim(email)) = 'race@example.test';
-- Expected: 0.
```

### Session A

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*)
FROM practice_accounts
WHERE tenant_id = '33333333-3333-4333-8333-333333333333'
  AND lower(btrim(email)) = 'race@example.test';
-- Expected: 0.

INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('33333333-3333-4333-8333-333333333333',
     'cccccccc-cccc-4ccc-8ccc-ccccccccccc1',
     'Race@Example.test', 'Request A');

-- DO NOT COMMIT until Session B has attempted INSERT.
```

### Session B

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*)
FROM practice_accounts
WHERE tenant_id = '33333333-3333-4333-8333-333333333333'
  AND lower(btrim(email)) = 'race@example.test';
-- Expected: 0, because A has not committed yet.

INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('33333333-3333-4333-8333-333333333333',
     'cccccccc-cccc-4ccc-8ccc-ccccccccccc2',
     ' race@example.test ', 'Request B');
-- May BLOCK waiting for A to COMMIT or ROLLBACK.
```

### Returning to Session A, Then Finishing Session B

While `INSERT` in B is waiting, run in Session A:

```sql
COMMIT;
```

After A commits, Session B will normally return a unique index violation with `SQLSTATE 23505`. In Session B, run:

```sql
ROLLBACK;
```

Read the final result from a new connection:

```sql
SELECT account_id, tenant_id, email
FROM practice_accounts
WHERE tenant_id = '33333333-3333-4333-8333-333333333333'
  AND lower(btrim(email)) = 'race@example.test';
-- Expected: exactly one row from A.
```

**Never run this sequence against production tables:** Session A deliberately holds an open transaction and can block Session B on locks. In a sandbox, set timeouts/time limits; if Session B waits too long, inspect transaction states and roll back cleanly rather than leaving hanging sessions.

## 8. Why Is Real Concurrency Testing Necessary?

A sequential test like this **is not enough**:

```java
register("alice@example.test"); // success
register("alice@example.test"); // duplicate
```

It only checks that **once a row is already committed**, a subsequent insert is rejected. It does not reproduce the case where two requests **both pass the pre-check**.

A proper concurrency test must control:

- **Two independent connections/transactions**, not two statements in a single JUnit transaction.
- **Same tenant, same normalized email**, but distinct record IDs.
- **A synchronization point** so both observe “not present” before inserting.
- **Timeouts** so the test does not hang if a transaction waits on locks.
- **Committed outcomes**, not just exceptions thrown during repository calls.
- **Post-check queries via a fresh connection** to verify uniqueness in externally observable state.
- **Clean environment** before each test, independent of execution order or reruns.

`Thread.sleep(...)` does not guarantee two threads reach the same state. Use `CountDownLatch` or `CyclicBarrier` to create a controlled test schedule. In a real test, still allow the database to decide which transaction wins; the goal is the invariant, **not forcing A to beat B**.

## 9. Java 17 + JUnit 5 + Testcontainers Integration Test

This test can be placed in a Java project configured with **JUnit Jupiter, Testcontainers PostgreSQL, and the PostgreSQL JDBC driver**. It uses real PostgreSQL rather than relying on H2 to infer unique index or locking behavior.

### 9.1. Test Setup and Schema

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class AccountUniqueConcurrencyIT {
    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16")
                    .withDatabaseName("unique_practice")
                    .withUsername("practice")
                    .withPassword("test_password_only");

    private static Connection openConnection() throws SQLException {
        return DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
    }

    @BeforeAll
    static void createSchema() throws SQLException {
        try (Connection c = openConnection();
             Statement st = c.createStatement()) {
            st.execute("""
                CREATE TABLE practice_accounts (
                    tenant_id UUID NOT NULL,
                    account_id UUID NOT NULL,
                    email TEXT NOT NULL CHECK (btrim(email) <> ''),
                    display_name TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    PRIMARY KEY (tenant_id, account_id)
                )
                """);
            st.execute("""
                CREATE UNIQUE INDEX
                    uq_practice_accounts_tenant_email_normalized
                ON practice_accounts
                    (tenant_id, lower(btrim(email)))
                """);
        }
    }

    private record Attempt(
            boolean sawNoExisting, boolean committed, String sqlState) {}

    // Remaining methods belong in the same class; see sections 9.2 and 9.3.
}
```

The `static` container is created for the test class per Testcontainers lifecycle; the example assumes a **fresh test database** without container reuse hitting an existing table of the same name. When running multiple tests against one container/schema, reset intentionally or isolate by namespace to avoid data collisions. This is a single illustrative test class; never create or drop tables on a shared database.

### 9.2. Two Transactions Both Checking Then Attempting Insert

Add the following methods **inside `AccountUniqueConcurrencyIT`**:

```java
private static boolean accountAbsent(
        Connection c, UUID tenant, String email) throws SQLException {
    try (PreparedStatement st = c.prepareStatement(
            """
            SELECT NOT EXISTS (
                SELECT 1 FROM practice_accounts
                WHERE tenant_id = ?
                  AND lower(btrim(email)) = lower(btrim(?))
            )
            """)) {
        st.setObject(1, tenant);
        st.setString(2, email);
        try (ResultSet rs = st.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("Expected one boolean result");
            }
            return rs.getBoolean(1);
        }
    }
}

private static Attempt tryCreate(
        UUID tenant, String email,
        CountDownLatch bothInspected, CountDownLatch startInsert)
        throws Exception {
    try (Connection c = openConnection()) {
        c.setAutoCommit(false);
        c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);

        boolean absent = accountAbsent(c, tenant, email);
        bothInspected.countDown();
        if (!startInsert.await(10, TimeUnit.SECONDS)) {
            c.rollback();
            throw new IllegalStateException("Insert barrier timeout");
        }

        try (PreparedStatement st = c.prepareStatement(
                """
                INSERT INTO practice_accounts
                    (tenant_id, account_id, email, display_name)
                VALUES (?, ?, ?, ?)
                """)) {
            st.setObject(1, tenant);
            st.setObject(2, UUID.randomUUID());
            st.setString(3, email);
            st.setString(4, "Concurrent signup");
            st.executeUpdate();
            c.commit();
            return new Attempt(absent, true, null);
        } catch (SQLException failure) {
            try {
                c.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            return new Attempt(absent, false, failure.getSQLState());
        }
    }
}
```

Key details:

- Each worker uses `openConnection()`, ensuring **separate transactions and connections**.
- `accountAbsent` runs `SELECT NOT EXISTS` using the exact normalized tenant/email pair.
- `bothInspected` signals that **both `SELECT`s have finished**, and `startInsert` releases both requests past that point.
- Distinct `account_id`s ensure contention comes from the **email unique index**, not the primary key.
- `commit()` runs only after `INSERT` succeeds; the losing transaction must `rollback()` because PostgreSQL marks the transaction aborted after a constraint failure.
- `SQLSTATE 23505` is treated as an **expected outcome of this controlled test**, not a license to swallow all `SQLException`s in production.

### 9.3. Asserting Contention Outcomes and Postconditions

Continue adding this method to the same class:

```java
@Test
@Timeout(value = 30, unit = TimeUnit.SECONDS)
void onlyOneSignupCommitsWhenRequestsRace() throws Exception {
    UUID tenant = UUID.randomUUID();
    String firstEmail = " Alice@Example.test ";
    String secondEmail = "alice@example.test";
    CountDownLatch inspected = new CountDownLatch(2);
    CountDownLatch startInsert = new CountDownLatch(1);
    ExecutorService workers = Executors.newFixedThreadPool(2);

    try {
        Future<Attempt> first = workers.submit(() ->
                tryCreate(tenant, firstEmail, inspected, startInsert));
        Future<Attempt> second = workers.submit(() ->
                tryCreate(tenant, secondEmail, inspected, startInsert));

        assertTrue(inspected.await(10, TimeUnit.SECONDS),
                "Both requests must finish the precheck");
        startInsert.countDown();

        Attempt a = first.get(10, TimeUnit.SECONDS);
        Attempt b = second.get(10, TimeUnit.SECONDS);

        assertTrue(a.sawNoExisting());
        assertTrue(b.sawNoExisting());
        assertEquals(1L,
                Stream.of(a, b).filter(Attempt::committed).count());
        assertEquals(1L,
                Stream.of(a, b)
                        .filter(x -> "23505".equals(x.sqlState()))
                        .count());

        try (Connection c = openConnection();
             PreparedStatement st = c.prepareStatement(
                     """
                     SELECT COUNT(*) FROM practice_accounts
                     WHERE tenant_id = ?
                       AND lower(btrim(email)) = ?
                     """)) {
            st.setObject(1, tenant);
            st.setString(2, "alice@example.test");
            try (ResultSet rs = st.executeQuery()) {
                assertTrue(rs.next());
                assertEquals(1L, rs.getLong(1));
            }
        }
    } finally {
        startInsert.countDown(); // Prevent workers from blocking if an assert fails early.
        workers.shutdownNow();
    }
}
```

**What this test proves:** even when both transactions **observed the key was absent**, the database allows only **one** transaction to insert and commit; the other receives unique violation `23505` and rolls back. The test does not depend on whether A or B wins.

**Limitations:** this test does not by itself prove full HTTP behavior, ORM exception translation, or server-crash durability. It verifies one invariant on real PostgreSQL under a controlled contention schedule. On network errors during commit, the outcome can be **unknown** to the caller; never assume every `SQLException` means the transaction rolled back on the server.

## 10. Scheduling Tests Without Hanging or False Conclusions

Latch synchronization exposes races, yet you must still control failure modes:

| Situation | What Can Happen | How to Design the Test |
| --- | --- | --- |
| Worker fails to open connection | One `SELECT` never finishes; latch keeps waiting | `await(timeout)` then fail descriptively, shut down executor |
| Two requests block on locks | `INSERT` never returns | Timeouts on futures/test, roll back/close connections |
| Connection pool too small | Two workers cannot hold two real connections | Use dedicated `DriverManager` or pool sized at least for worker count |
| Email left over from old fixture | Both pre-checks see an existing row | Disposable DB or fresh tenant/key per test |
| Test assumes A must win | Flaky failures depending on scheduler | Assert only **one success + one conflict** |
| Worker throws non-`23505` error | Possible network, permission, deadlock, or bad schema | Do not swallow errors; fail the test |
| Exception thrown at ORM `flush/commit` | Pre-commit assertions falsely pass | Verify committed transaction and postcondition from a new connection |
| Test cleanup deletes wrong rows | Affects other tests | Use only DBs/test tenants owned by the test |

For detailed analysis, test logs can record **timestamps when A/B passed precheck, started `INSERT`, and finished commit/rollback**, without relying on thread log order to determine which transaction wins.

## 11. Same Email Across Different Tenants: Must Not Block Legitimate Inserts

A good test suite proves not only that duplicates are blocked, but also that **valid cases are not rejected**.

```sql
-- Two tenants, same email: both INSERTs must succeed.
INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('44444444-4444-4444-8444-444444444444',
     'dddddddd-dddd-4ddd-8ddd-ddddddddddd1',
     'shared@example.test', 'Tenant A');

INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    ('55555555-5555-4555-8555-555555555555',
     'dddddddd-dddd-4ddd-8ddd-ddddddddddd2',
     'SHARED@example.test', 'Tenant B');
```

If the index were `UNIQUE (lower(btrim(email)))` without `tenant_id`, tenant B's request would be rejected even though the contract permits it. Conversely, if code checks email via a `SELECT` **without filtering by tenant**, it can falsely return `409 Conflict` while leaking that an email exists in another organization.

**Security:** in multi-tenant systems, never accept `tenant_id` straight from the payload and trust it is authorized. The API layer resolves the tenant from verified identity/permissions; a unique index enforces data invariants and **does not replace authorization or Row-Level Security** where required by the architecture.

## 12. `UNIQUE` on `INSERT` and `UPDATE`: Both Must Be Verified

The rule applies not only to new signups. A user can edit their email after the account exists:

```sql
-- In practice DB, with two existing accounts in the same tenant.
-- If the new normalized email already belongs to another account, UPDATE is rejected.
UPDATE practice_accounts
SET email = 'occupied@example.test'
WHERE tenant_id = :tenant_id
  AND account_id = :account_to_change;
```

Contention scenario:

1. Accounts A and B currently have two distinct emails.
2. Two concurrent requests change A's and B's emails to the same normalized email `X`.
3. Both pre-check `SELECT`s may observe `X` is available.
4. The unique index permits only one transaction to update successfully in the committed state.

**Extended test:** create two accounts in the same tenant, open two separate transactions, place a barrier after the pre-check, and run both `UPDATE` statements. Assert one commit succeeds and one fails with `23505`; check the final rows and confirm the losing account still keeps its original email due to transaction rollback.

A **partial** constraint like “email unique only among `ACTIVE` accounts” has different semantics: you must define the predicate and handle `INACTIVE → ACTIVE` transitions, soft deletes, and restores. This lesson intentionally avoids a partial index because uniqueness is required regardless of account status.

## 13. Do Not Confuse Uniqueness, Idempotency, and “Same Intent”

Two requests with the same email **can represent two very different situations**:

- Two people or two browsers attempt to register the same account: one succeeds; the other must receive a **business conflict**.
- A client sends a request that succeeds, loses the response, and resends the **same intent**: the system should return the corresponding result instead of creating a second account or returning a confusing error.

**Unique email** answers “is there at most one account for this key?” **Idempotency key** answers “was this exact operation already processed previously?” Never use one concept as a substitute for the other.

An illustrative companion schema:

```sql
CREATE TABLE practice_signup_requests (
    tenant_id UUID NOT NULL,
    request_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    account_id UUID,
    state TEXT NOT NULL
        CHECK (state IN ('PROCESSING', 'SUCCEEDED', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, request_id)
);
```

A practical idempotency design must:

1. Attach a stable `request_id` to the **same intent**, never generating a new key on retry.
2. Compare `payload_hash` to catch reusing a key with a different payload rather than treating every duplicate key as a success.
3. Write the idempotency record and the account **in the same transaction** to avoid committing an account without committing its result record.
4. For `PROCESSING`, define a timeout/lease and recovery protocol deciding which request proceeds instead of waiting forever.
5. When the connection drops around commit, query the **authoritative** data source rather than a lagging read replica before retrying.
6. Maintain the database unique email index regardless of bugs or missing idempotency checks on any write path.

This schema snippet only illustrates components, **not an exactly-once algorithm**. If a request triggers side effects outside the database (emails, payments, message brokers), you also need an outbox/inbox or downstream deduplication and recovery aligned with business semantics.

## 14. Translating PostgreSQL Errors into Sensible HTTP Responses

In JDBC, when an `INSERT` violates a PostgreSQL unique index, the driver typically throws a `SQLException` with `SQLSTATE = 23505`.

```java
try {
    accountService.register(command);
    return ResponseEntity.status(201).build();
} catch (DuplicateAccountEmailException conflict) {
    return ResponseEntity.status(409)
            .body(Map.of("code", "EMAIL_ALREADY_IN_USE"));
}
```

The snippet above illustrates a **controller boundary**, not a standalone runnable class; `ResponseEntity` and `Map` come from Spring/Java, and `DuplicateAccountEmailException` is an application-defined domain exception. Detailed exception translation may live in a service or exception handler.

A mapping guide:

| DB Outcome | Typical Meaning | Appropriate Response/Action |
| --- | --- | --- |
| Insert committed | Account created | `201 Created` with safe ID/identifier |
| `23505` from email index | Email key already taken in tenant | `409 Conflict`, or another defined business contract |
| `23505` from PK/request ID | Possible duplicate operation/idempotency | Look up stored result and payload; do not blindly label “email in use” |
| `23502` | Missing required value | Fix validation/mapping; return input or internal error depending on source |
| `23514` | `CHECK` violation | Identify constraint and invariant; do not blindly retry same payload |
| `40001` | Serialization failure | Can retry **entire transaction** with bounded backoff |
| `40P01` | Deadlock | Controlled retry of the rolled-back transaction |
| `SQLSTATE` class `08` | Connection/transport error | Commit outcome may be unknown; route/failover/retry safely |

Do not catch **every** `DataIntegrityViolationException` and return “duplicate email.” A service has multiple constraints—errors can come from foreign keys, PKs, or `CHECK`s. Inspect **`SQLSTATE` and constraint/index name when available**, respecting security boundaries on what is exposed to clients.

**Do not leak sensitive information:** for some products, a message saying “this email already exists” enables account enumeration. Response policies may use neutral messages or email-verification flows, while the **database still enforces uniqueness**.

## 15. In Spring/JPA, Exceptions Can Surface at `flush()` or `commit`

With JPA, `save(entity)` does not necessarily issue SQL `INSERT` immediately. Hibernate can defer it until `flush` or transaction commit:

```java
@org.springframework.transaction.annotation.Transactional
public UUID registerAccount(RegisterAccountCommand command) {
    AccountEntity entity = mapper.toEntity(command);
    entityManager.persist(entity);
    entityManager.flush(); // Unique violation may be raised here.
    return entity.getId();
}
```

This is illustrative code inside a Spring service. `flush` can surface errors earlier **within the transaction**, yet it **does not mean the transaction committed**. When the transaction rolls back, flushed objects are not durable results either.

If an exception happens at `commit` outside the method body, a `try/catch` wrapping only `persist` will miss it. Place error mapping at the **transaction and controller boundaries**, understand Spring's exception translation, and never swallow exceptions such that Spring attempts to commit a failed transaction.

### Why Doesn't `@Transactional` Magically Solve Races?

`@Transactional` defines transaction boundaries; it does not turn two transactions executing `SELECT` before `INSERT` into a single atomic check-and-write. Under `READ COMMITTED`, both can still see “absent.”

Raising isolation to `SERIALIZABLE` detects non-serializable schedules and requires retrying the whole transaction, yet it **does not replace a unique constraint for a business key**. PostgreSQL can still raise `23505` in some schedules, so applications must handle database-enforced data conflicts.

## 16. `ON CONFLICT`: Turning Contention into a Deliberate Outcome

In PostgreSQL, an alternative is letting the database **attempt the insert atomically** and handle conflicts directly in SQL.

```sql
INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    (:tenant_id, :account_id, :email, :display_name)
ON CONFLICT DO NOTHING
RETURNING account_id;
```

- One row in `RETURNING`: the statement **inserted** that row (the transaction must still commit successfully).
- Zero rows in `RETURNING`: the insert was skipped due to a conflict handled by `DO NOTHING`.
- Another record may have been created concurrently; PostgreSQL coordinates conflict detection inside the database.

**Be careful:** `ON CONFLICT DO NOTHING` **without a conflict target** suppresses conflicts on **any eligible unique/exclusion constraint**, not just email. To map safely to `EMAIL_ALREADY_IN_USE`, verify the conflict pertains to email or specify an explicit conflict target.

With the example's expression index, PostgreSQL can infer the arbiter from the key expression when the conflict target matches:

```sql
INSERT INTO practice_accounts
    (tenant_id, account_id, email, display_name)
VALUES
    (:tenant_id, :account_id, :email, :display_name)
ON CONFLICT (tenant_id, (lower(btrim(email))))
DO NOTHING
RETURNING account_id;
```

`:...` placeholders denote library-style named bindings; in `psql` use literals for demos or client variables; in JDBC use `?`. The conflict target must match the index definition, including expressions, collations, and any partial predicates. Test the actual SQL on your target PostgreSQL version rather than guessing from an example.

**Do not use `DO UPDATE` by default just to fetch an existing account's ID.** Updating another account merely to avoid a duplicate error can fire audits/triggers, mutate fields, or grant wrong access. To return the prior result of the **same request**, use a verified idempotency protocol.

## 17. Does Manual Locking Replace a Unique Index?

A common attempt is locking the email row before inserting:

```sql
SELECT account_id
FROM practice_accounts
WHERE tenant_id = :tenant_id
  AND lower(btrim(email)) = lower(btrim(:email))
FOR UPDATE;
```

However, when **no row exists yet**, `SELECT ... FOR UPDATE` cannot lock a nonexistent row. Two transactions can still both see “no rows” and attempt to `INSERT`. Depending on DBMS and isolation, range/predicate locks behave differently, but never replace a unique index with vague locking assumptions.

Some systems use **advisory locks**, parent-row locks, or serialized command processors to coordinate complex workflows. Those techniques can guard multi-table business rules, yet:

- Every writer must follow the exact same locking protocol; one uncoordinated writer breaks the assumption.
- They increase lock contention, timeout/deadlock risks, and failover complexity.
- They do not replace a constraint that can be declared cleanly in the DB.

**Priority order:** express the invariant via a unique constraint/index; add explicit locking only for specific, verified transactional or business needs.

## 18. Pitfalls with `NULL`, Collations, and Soft-Deleted Data

### Multiple `NULL` Values Can Bypass `UNIQUE`

In PostgreSQL under default unique index semantics, multiple rows with `NULL` in a key column can coexist because `NULL` values are not considered equal by default. The practice table declares `email NOT NULL` to avoid ambiguity.

PostgreSQL 15+ supports `NULLS NOT DISTINCT` on certain unique constraints/indexes, which is a **different policy choice**. Never rely on `UNIQUE` to forbid nulls without defining semantics explicitly.

### Email Normalization Is Not Always Simple

The `lower(btrim(email))` index reflects PostgreSQL's specific collation/expression rules. If Java normalizes with a different library before `SELECT` while the DB applies a different normalization on `INSERT`, the application may report “available” and then hit a unique violation. Data remains safe thanks to the index, yet UX and tests must account for the mismatch.

For Unicode, case folding, and locales, choose an approved normalization rule and plan migrations if policies change. Never assume arbitrary case-folding merges across emails are always safe.

### Soft Delete Changes Key Meaning

If the business wants emails reusable after an account transitions to `DELETED`, you might consider a **partial unique index** over active accounts. However, on state transitions, `RESTORE` of an old account can conflict with a newer account. You must test concurrency across `INSERT`, `UPDATE email`, and status transitions; that is a **different invariant** from the one in this lesson.

## 19. Adding a Unique Index to a Table with Existing Data

In production, a table may already contain duplicate emails before the new policy arrives. You cannot simply add an index and expect legacy data to “clean itself.”

### 19.1. Auditing Duplicates

```sql
SELECT tenant_id,
       lower(btrim(email)) AS normalized_email,
       COUNT(*) AS duplicates,
       array_agg(account_id ORDER BY account_id) AS account_ids
FROM practice_accounts
GROUP BY tenant_id, lower(btrim(email))
HAVING COUNT(*) > 1
ORDER BY duplicates DESC, tenant_id, normalized_email;
```

If duplicates appear, **verify ownership and resolution policy**—never automatically delete or merge accounts just to make a unique index succeed. Records may tie to ownership, billing, audits, and business history.

### 19.2. A Zero-Duplicate Scan Does Not Guarantee a Safe Window

After scanning, an old writer can still insert a duplicate **before the index finishes building**. A safe rollout requires:

1. Tested normalization rules and schema.
2. Write paths migrated to compatible behavior.
3. Historical duplicates resolved with reconciliation.
4. Index creation at an appropriate time and mode.
5. Catalog verification and concurrency testing after the index becomes valid.

On large PostgreSQL tables, you can create it with:

```sql
-- Run outside an explicit transaction block.
CREATE UNIQUE INDEX CONCURRENTLY uq_practice_accounts_tenant_email_normalized
ON practice_accounts(tenant_id, lower(btrim(email)));
```

This command **cannot be re-run if the index already exists**; it illustrates adding the index for the first time in a live environment, not a follow-up step after the `CREATE UNIQUE INDEX` in section 4.

`CREATE UNIQUE INDEX CONCURRENTLY` avoids holding long DML-blocking locks typical of standard index builds, yet it still consumes I/O/CPU and waits on transactions; it is **not** zero-impact. If duplicates already exist or arrive during the build, creation can fail and leave an **invalid index**. Never proceed with rollout without checking `indisvalid`/`indisready` and handling invalid indexes per runbook.

**There is no `UNIQUE NOT VALID` syntax analogous to `CHECK`/`FK NOT VALID`** to skip old duplicates and validate later. Unique migrations require a dedicated data-cleanup strategy.

## 20. Measuring Load Tolerance and Transaction Bounds

As concurrent requests contending on one email grow, a unique index preserves the invariant but does not keep every request fast. Many transactions can queue on the same lock, consume pool connections, and increase API latency.

A sandbox load profile:

| Test | Goal | Observation |
| --- | --- | --- |
| 2 requests same key | Prove conflict handling | 1 commit, 1 conflict, 1 final row |
| 20 requests same key | Prove under heavy contention | 1 commit; 19 conflicts in a clean test environment if all hit same key |
| 20 requests different emails | Verify no false lock hotspot | 20 commits assuming no other errors |
| Same email, 10 different tenants | Prove tenant scoping | At most 1 row per tenant, no false blocking |
| Contending `UPDATE email` | Uniqueness on updates, not just `INSERT` | 1 update succeeds, losing transaction rolls back |
| Crash/commit error | Check unknown outcome | Lookup workflow before retry, no duplicate business intent |

**Not every losing request necessarily returns `23505` immediately in every setup.** With `ON CONFLICT DO NOTHING`, losers may return 0 rows; with timeouts, deadlocks, or network errors, results vary. The table describes expectations for **standard `INSERT`** with no secondary errors.

Metrics to monitor: p95/p99 latency, connection wait time, `pg_stat_activity`, `SQLSTATE 23505` by endpoint/constraint, active/pending pool counts, transaction age, deadlocks, committed row counts, and retry counts. Never attach raw emails as metric labels due to PII sensitivity and high cardinality.

### Do Not Hold Transactions Open During External Calls

```java
// ANTI-PATTERN: holding transaction/connection while waiting on email/HTTP.
beginTransaction();
insertAccount();
emailService.sendWelcomeEmail(); // Can be slow or fail.
commitTransaction();
```

Commit the account and an outbox record in one transaction, then have a worker send the email **after commit** with appropriate idempotency. When two requests contend, only the successfully created account should emit a valid welcome event. Never send an email first and hope a DB rollback will unsend it.

## 21. Verifying via Postconditions, Not Just `23505` Counts

A comprehensive suite can document proof as follows:

| Invariant / Postcondition | How to Measure |
| --- | --- |
| No duplicate email keys per tenant | `GROUP BY tenant_id, lower(btrim(email)) HAVING COUNT(*) > 1` returns 0 |
| Both racing requests saw key absent | Latch and each worker's pre-check result |
| Exactly one transaction succeeds | Commit outcomes from both workers, not just `executeUpdate` counts |
| Losing request rolled back | New connection sees 1 row; no outbox side effects from loser |
| Different tenants stay independent | Same normalized email allowed across two tenants |
| `UPDATE email` also protected | Two updates targeting the same key |
| Retrying same operation creates no second account | Unique key + corresponding idempotency record/flow |
| Errors are not mistranslated | Specific `SQLSTATE`/index maps to the defined business response |
| Repeatable | Runs on disposable DB or fresh test tenant/namespace |

General post-check query:

```sql
SELECT tenant_id,
       lower(btrim(email)) AS email_key,
       COUNT(*) AS row_count
FROM practice_accounts
GROUP BY tenant_id, lower(btrim(email))
HAVING COUNT(*) > 1;
-- Expected: zero rows.
```

On a multi-million-row accounts table, this query scans/aggregates large volumes; run it in **sandboxes, migration validations, or scheduled audit jobs**, not continuously on a production primary without need. For new writes, the unique index enforces atomic per-key checks.

### Checking for “False Passes”

- Both workers **share a connection/transaction**, so the test never exercises independent concurrency.
- Both workers use **different normalized emails**, so they never contend on the same key.
- A row already existed beforehand, causing **both requests to fail**, while assertions only check for absence of duplicates.
- Assertions run before `commit` when an insert succeeded locally but the transaction later rolls back.
- Counting rows in a cache or lagging read replica rather than the authoritative primary.
- Tests call a service backed by a mocked repository, so the DB unique constraint never executes.
- The table lacks the unique index because test migrations were skipped, yet sequential app logic makes tests pass.
- Any `SQLException` is treated as `23505`, masking network, permission, or DDL failures.

## 22. Milestone-by-Milestone Practice Workflow

### Milestone A — Confirm the Model

Explicitly document the business key `(tenant_id, lower(btrim(email)))` and non-null/non-blank rules. Choose sandbox data, PostgreSQL version, and schema creation via migrations/test harness.

### Milestone B — Write Sequential Tests

Test varying case/whitespace within one tenant, then the same email across two tenants. Verify the second insert raises `23505` and the index shows valid in the catalog.

### Milestone C — Prove the Race Exists

First run two transactions executing only `SELECT NOT EXISTS` with a latch; observe **both see absent**. This proves pre-checks are insufficient for synchronization.

### Milestone D — Enable Writes Under the Unique Index

Let both execute `INSERT` with the same normalized email. Assert one commit and one `23505`, and post-check from a new connection finds exactly one row.

### Milestone E — Integrate into Service/HTTP

Translate `23505` from the email index into a domain conflict/HTTP response without lumping all integrity errors together. Test Spring `flush`/`commit` and confirm losing transactions emit no outbox side effects.

### Milestone F — Test Retries, Updates, and Tenants

Test stable request IDs, retries after lost responses in the sandbox, two competing `UPDATE`s on email, two tenants sharing an email, and normalization edge cases.

### Milestone G — Measure and Document

Record query counts, lock wait times, `SQLSTATE`, final row counts, timeouts, and test lifecycles. Document limitations and edge cases, and clean up the environment afterward.

## 23. Self-Check Questions

**Q1.** Two transactions both run `SELECT NOT EXISTS` and receive true, then both `INSERT` the same email. Why does `SELECT` not prove both have the right to create it?

**Q2.** A unique index covers only `lower(btrim(email))` without `tenant_id`. Someone in tenant B cannot register an email already used by tenant A. Where is the design flaw?

**Q3.** PostgreSQL returns `SQLSTATE 23505` when two requests insert the same key. Should the losing transaction continue executing other SQL statements in that same transaction?

**Q4.** If transaction A inserts the same email and then rolls back, must transaction B—which was waiting on the unique key—necessarily fail?

**Q5.** A test spawns two threads sharing the same `EntityManager`/connection. Why does it fail to prove two truly competing transactions?

**Q6.** Two requests submit `ALICE@example.test` and ` alice@example.test ` in the same tenant. With `lower(btrim(email))`, can two accounts be created?

**Q7.** Two different tenants have the same email. Does the lesson's invariant allow or forbid this, and why?

**Q8.** A test asserts only “the database still has 1 account” after two requests. Is that enough to prove both requests passed the pre-check simultaneously?

**Q9.** A service returns `201 Created` after `entityManager.persist`, yet the transaction commit later hits `23505`. How should the boundary be fixed?

**Q10.** When using `ON CONFLICT DO NOTHING RETURNING`, does zero returned rows always mean duplicate email?

**Q11.** A client resends the **same request** after a lost commit ACK. Is a unique email constraint enough to confirm the earlier request succeeded with the same payload?

**Q12.** An existing account updates its email to match another account. Does the unique index apply to `UPDATE`?

**Q13.** `SELECT ... FOR UPDATE` returns zero rows because the email does not exist yet. Does it lock the “empty” email key until insert?

**Q14.** Before building a unique index on a table with existing data, an audit query finds zero duplicates. Why can index creation still fail when writers are active?

**Q15.** `CREATE UNIQUE INDEX CONCURRENTLY` fails, yet the catalog still shows an index with the expected name. Can you claim the schema enforces uniqueness?

**Q16.** Does raising isolation to `SERIALIZABLE` make a unique index unnecessary?

**Q17.** A request loses due to duplicate email, yet a worker already sent the welcome email before commit. Can PostgreSQL `ROLLBACK` unsend that email?

**Q18.** An integration test occasionally hangs when two transactions contend. What synchronization, timeout, and cleanup safeguards are needed?

**Q19.** Why shouldn't every `23505` be mapped to `EMAIL_ALREADY_IN_USE` when the table also has a PK and idempotency keys?

**Q20.** Design three postconditions stronger than “no duplicates” to prove a concurrency test genuinely exercised the intended behavior.

**Suggested Answers:**

1. `SELECT` only reads a snapshot; another request can write between the read and the insert. Uniqueness must be enforced atomically in the DB.
2. `tenant_id` is missing from the unique key; an unintended global uniqueness policy is being applied.
3. **No.** After a constraint error, a PostgreSQL transaction is aborted and must roll back before proceeding.
4. **No.** If A rolls back, B can insert and commit successfully once A no longer holds the key.
5. A shared transaction/session does not model two independent competing units; two connections/transactions are required.
6. **No.** Both emails normalize to the same key, so only one row can commit.
7. **Allowed.** The invariant is tenant-scoped; the `(tenant_id, email_key)` pairs differ.
8. **Insufficient.** One request might have run after the row already existed; a barrier is needed to prove both pre-checks returned “absent.”
9. Return success only after the transaction truly commits; errors can surface at `flush` or `commit`, so mapping must live at the proper boundary.
10. **Not necessarily.** Without a conflict target, `DO NOTHING` can suppress conflicts on other constraints; inspect the cause.
11. **Not yet.** You need a stable operation/request ID, payload comparison, and lookup against an authoritative transaction outcome.
12. **Yes.** Unique indexes apply to both `INSERT` and `UPDATE` operations that modify the indexed key.
13. **No.** `FOR UPDATE` locks existing selected rows; it does not lock nonexistent rows by default.
14. Writers can introduce duplicates after the scan or during index build; write paths must be controlled and the build verified.
15. **No.** Check `indisvalid`/`indisready` and resolve invalid indexes per runbook.
16. **No.** Serializable may trigger transaction retries, yet a unique index still declaratively enforces the business invariant.
17. **No.** External side effects are not rolled back automatically; use an outbox and idempotency.
18. Two connections, a latch/barrier before insert, `Future.get(timeout)`, overall test timeout, rollback/close, and executor shutdown in `finally`.
19. `23505` can stem from multiple constraints/indexes; identify which constraint failed before translating to a domain error.
20. Example: **both pre-checks observed absent**, **exactly one commit + one `23505` error**, **one final row read from a new connection**, plus outbox/tenant checks where applicable.

## Conclusion

Unique constraints are not adequately verified by sequential tests. When two concurrent requests both check “does not exist,” both can pass Java validation; **a database unique index/constraint** is the atomic safeguard for the business key, while the application treats conflicts and rollbacks as valid outcomes of contention.

Within **DATA_PERSISTENCE_FUNDAMENTALS**, this practice ties together **tenant-scoped schemas, key normalization, independent transactions, PostgreSQL `23505`, latch-based Testcontainers tests, API error mapping, idempotency, and post-commit verification**. When deploying, audit existing duplicates, build unique indexes safely, monitor locks/timeouts, and verify every writer respects the invariant. Only when **the contention schedule is reproduced, exactly one change commits, and final data remains valid** do we have reliable technical evidence that the system preserves uniqueness under concurrent requests.
